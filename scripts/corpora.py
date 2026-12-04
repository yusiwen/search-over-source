"""Build the sample-corpora appendix from `facts/corpora.toml` and the benchmark `corpus` fields.

The page exists because "clone the corpus" is only reproducible if it names a commit, a file count and the index that
was built from it. Those are measurements, so they come from the benchmark files — not from this generator, and not
from the recipe file. `facts/corpora.toml` carries only what is not measured: the URL, the role of the corpus, and
the indexing command.

The one arithmetic the page performs is labelled as arithmetic: the benchmark records the combined file count of the
two repositories, not each repository separately, so the second corpus's file count is the combined total minus the
first corpus's. The page says that in a footnote instead of presenting a subtraction as a measurement.

`scripts/corpora.py --check` (called by the gate) fails when the recipe names a milestone the benchmarks do not have,
when a commit is missing from that benchmark, or when the remainder arithmetic goes negative.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PAGE = "appx/corpora.md"
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


def load_recipe(root: Path) -> dict[str, Any]:
    import tomllib

    return tomllib.loads((root / "facts" / "corpora.toml").read_text(encoding="utf-8"))


def load_payloads(directory: Path) -> dict[str, dict[str, Any]]:
    """Latest benchmark per milestone, keyed by milestone — the same rule `facts.load_benchmarks` uses."""
    latest: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        milestone = payload.get("milestone")
        if not milestone:
            continue
        current = latest.get(milestone)
        if current is None or str(payload.get("date", "")) >= str(current.get("date", "")):
            latest[str(milestone)] = payload
    return latest


def _files(entry: dict[str, Any], payloads: dict[str, dict[str, Any]], first: dict[str, Any] | None) -> int:
    payload = payloads[entry["milestone"]]
    corpus = payload.get("corpus", {})
    if entry.get("files") == "remainder":
        if first is None:
            raise KeyError(f"{entry['key']}: `files = \"remainder\"` needs an earlier corpus to subtract")
        combined = int(corpus["files"])
        index = payloads[first["milestone"]].get("corpus", {}).get("files")
        if index is None:
            raise KeyError(f"{entry['key']}: the combined benchmark has no file count to subtract from")
        return combined - int(index)
    if "files" not in corpus:
        raise KeyError(f"{entry['key']}: benchmark {entry['milestone']} has no corpus.files")
    return int(corpus["files"])


def resolve(root: Path, payloads: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    recipe = load_recipe(root)
    resolved: list[dict[str, Any]] = []
    first: dict[str, Any] | None = None
    for entry in recipe.get("corpus", []):
        payload = payloads.get(entry["milestone"])
        if payload is None:
            raise KeyError(f"{entry['key']}: no benchmark for milestone {entry['milestone']!r}")
        corpus = payload.get("corpus", {})
        field = entry.get("commit_field", "commit")
        commit = str(corpus.get(field, ""))
        if not COMMIT.match(commit):
            raise KeyError(
                f"{entry['key']}: benchmark {entry['milestone']} has no usable corpus.{field} "
                f"(found {corpus.get(field)!r})"
            )
        chunks = None
        if entry.get("chunks_milestone"):
            chunks = payloads[entry["chunks_milestone"]].get("metrics", {}).get("chunks")
        resolved.append(
            {
                **entry,
                "commit": commit,
                "files_count": _files(entry, payloads, first),
                "chunks": int(chunks) if chunks is not None else None,
            }
        )
        if first is None:
            first = entry
    return resolved


def combined(payloads: dict[str, dict[str, Any]], corpus_entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The multi-repository index, if any corpus was measured as part of one."""
    for entry in corpus_entries:
        if entry.get("commit_field"):
            payload = payloads[entry["milestone"]]
            corpus = payload.get("corpus", {})
            return {
                "files": int(corpus["files"]),
                "chunks": int(payload.get("metrics", {}).get("chunks", 0)),
                "repos": int(corpus.get("repos", len(corpus_entries))),
                "milestone": entry["milestone"],
            }
    return None


def check(root: Path, benchmarks: Path) -> list[str]:
    problems: list[str] = []
    try:
        recipe = load_recipe(root)
    except Exception as error:  # noqa: BLE001 - the gate wants a message, not a traceback
        return [f"facts/corpora.toml: cannot be read ({error})"]
    entries = recipe.get("corpus", [])
    if not entries or len(entries) < 2:
        problems.append("facts/corpora.toml: the page promises two reproducible corpora; fewer than two are defined")
    for entry in entries:
        for field in ("key", "title", "language", "url", "milestone", "role", "index_command"):
            if not str(entry.get(field, "")).strip():
                problems.append(f"facts/corpora.toml: corpus {entry.get('key', '?')!r} is missing `{field}`")
        if not str(entry.get("url", "")).startswith("https://github.com/"):
            problems.append(f"facts/corpora.toml: {entry.get('key')!r} has no GitHub URL to clone")
    if problems:
        return problems
    try:
        payloads = load_payloads(benchmarks)
        resolved = resolve(root, payloads)
        for row in resolved:
            if row["files_count"] < 0:
                problems.append(f"{row['key']}: the remainder file count is negative — the benchmarks disagree")
    except KeyError as error:
        problems.append(f"facts/corpora.toml: {error.args[0]}")
    return problems


def render(root: Path, payloads: dict[str, dict[str, Any]]) -> str:
    recipe = load_recipe(root)
    rows = resolve(root, payloads)
    both = combined(payloads, recipe.get("corpus", []))
    out = [
        "# Sample corpora",
        "",
        recipe["intro"],
        "",
        "| corpus | language | pinned commit | files indexed | chunks |",
        "|---|---|---|---:|---:|",
    ]
    for row in rows:
        files = str(row["files_count"]) + (" †" if row.get("files") == "remainder" else "")
        chunks = str(row["chunks"]) if row["chunks"] is not None else "—"
        out.append(
            f"| [`{row['title']}`]({row['url']}) | {row['language']} | "
            f"[`{row['commit']}`]({row['url']}/tree/{row['commit']}) | {files} | {chunks} |"
        )
    if both:
        out.append(
            f"| both repositories | — | — | {both['files']} | {both['chunks']} |"
        )
    out.append("")
    remainder = [row for row in rows if row.get("files") == "remainder"]
    if remainder:
        first = rows[0]
        out.append(
            f"† The benchmark's numeric corpus field covers the two repositories together, so the figure for "
            f"`{remainder[0]['title']}` is **arithmetic**: the combined {both['files'] if both else 'total'} files "
            f"minus the {first['files_count']} files of `{first['title']}`. The run that added the second language "
            f"records the same coverage for it in an SLO row, arrived at directly rather than by subtraction."
        )
        out.append("")
    out += [
        "A file count is files indexed, after the engine's own skip rules; it is not `git ls-files`. The recipe adds",
        "no ignore list of its own: an unindexed file was skipped as an excluded directory, as too large, or as",
        "secret-shaped, and `stope stat` names which (chapters 19 and 22).",
        "",
    ]
    for row in rows:
        out += [
            f"## {row['title']}",
            "",
            f"{row['language']}, pinned at [`{row['commit']}`]({row['url']}/tree/{row['commit']}). "
            f"Role: {row['role']}.",
            "",
            "```bash",
            f"git clone {row['url']}",
            f"cd {row['url'].rstrip('/').split('/')[-1]}",
            f"git checkout {row['commit']}",
            row["index_command"],
            "```",
            "",
        ]
        if row["chunks"] is not None:
            out.append(
                f"The benchmark records **{row['files_count']} files** and **{row['chunks']} chunks** for this index."
            )
        else:
            out.append(
                f"The benchmark records **{row['files_count']} files** for this repository inside the combined "
                f"index; it does not record this repository's chunk count separately."
            )
        out.append("")
    out += ["## Why two corpora", ""]
    out += [f"* {reason}" for reason in recipe.get("why", [])]
    out += ["", "## What is not used", "", recipe["typescript"], "", "## The combined index", ""]
    if both:
        out += [
            f"The two repositories are also measured in one index: **{both['files']} files**, "
            f"**{both['chunks']} chunks**, **{both['repos']} repositories** (benchmark {both['milestone']}).",
            "Chapter 21 is where those numbers are read; the point of repeating them here is that the recipe above",
            "produces each repository on its own, and the combined index is a separate measurement rather than the",
            "sum of two runs.",
        ]
    out.append("")
    return "\n".join(out)


def write(root: Path, out_dir: Path, benchmarks: Path | None = None) -> tuple[Path, int]:
    benchmarks = benchmarks or root / "facts" / "benchmarks"
    problems = check(root, benchmarks)
    if problems:
        raise SystemExit("\n".join(problems))
    payloads = load_payloads(benchmarks)
    target = out_dir / PAGE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(root, payloads), encoding="utf-8")
    return target, len(load_recipe(root).get("corpus", []))


if __name__ == "__main__":
    root = ROOT
    benchmarks = Path(sys.argv[sys.argv.index("--benchmarks") + 1]) if "--benchmarks" in sys.argv else root / "facts" / "benchmarks"
    if "--check" in sys.argv:
        found = check(root, benchmarks)
        for problem in found:
            print(problem)
        print(f"{len(found)} corpora problem(s)")
        sys.exit(1 if found else 0)
    path, count = write(root, root / "build" / "src", benchmarks)
    print(f"wrote {path} — {count} corpus(es)")
