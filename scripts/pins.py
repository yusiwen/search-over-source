"""Build the per-chapter pin appendix from every `ch*/sync.toml`.

Each chapter describes one engine revision. The pin is the chapter's reproducibility claim: check that commit out
of the engine repository and the chapter's claims, including the numbers it cites, can be produced again. The page
is generated from the pins themselves so it cannot list a commit the chapter does not pin, or keep a chapter that
was removed.

There is deliberately no tool-version column. `sync.toml` pins a commit, not a tag; the benchmarks carry a version
but it is per run and not per chapter, so a "version" column here would be a guess dressed as data.

`scripts/pins.py --check` (called by the gate) fails on a malformed pin: a missing or non-hex commit, an empty
milestone, a non-GitHub repository, or a chapter without a pin.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PAGE = "appx/pins.md"
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


def heading(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    raise SystemExit(f"{path}: no H1 — a chapter without a title cannot enter the pin table")


def load(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for chapter in sorted(root.glob("ch*/index.md")):
        pin_path = chapter.parent / "sync.toml"
        if not pin_path.exists():
            raise KeyError(f"{chapter.parent.name}: no sync.toml — the chapter pins no engine revision")
        pin = tomllib.loads(pin_path.read_text(encoding="utf-8"))
        rows.append(
            {
                "chapter": chapter.parent.name,
                "title": heading(chapter),
                "repo": str(pin.get("tool_repo", "")),
                "commit": str(pin.get("tool_commit", "")),
                "milestone": str(pin.get("milestone", "")),
                "keys": list(pin.get("number_keys", [])),
            }
        )
    return rows


def check(root: Path) -> list[str]:
    problems: list[str] = []
    chapters = sorted(path.parent.name for path in root.glob("ch*/index.md"))
    pins = sorted(path.parent.name for path in root.glob("ch*/sync.toml"))
    for missing in sorted(set(pins) - set(chapters)):
        problems.append(f"{missing}: has a sync.toml but no index.md")
    try:
        rows = load(root)
    except KeyError as error:
        return problems + [str(error.args[0])]
    if not rows:
        return problems + ["no chapters found — the pin appendix would be empty"]
    for row in rows:
        where = f"{row['chapter']}/sync.toml"
        if not row["repo"].startswith("https://github.com/"):
            problems.append(f"{where}: tool_repo {row['repo']!r} is not a GitHub repository URL")
        if not COMMIT.match(row["commit"]):
            problems.append(f"{where}: tool_commit {row['commit']!r} is not a 7–40 character hex sha")
        if not row["milestone"]:
            problems.append(f"{where}: milestone is empty")
        if any(not isinstance(key, str) or not key.strip() for key in row["keys"]):
            problems.append(f"{where}: number_keys contains an empty or non-string entry")
    return problems


def render(rows: list[dict[str, Any]]) -> str:
    out = [
        "# Pinned versions",
        "",
        "Each chapter describes one revision of the engine and records it in `sync.toml`. Check that commit out of",
        "the engine repository and the chapter's claims, including the numbers it cites, can be reproduced — the pin",
        "is what makes a chapter a record rather than a description of whatever the code does today (chapter 1).",
        "",
        "The page is generated from every `ch*/sync.toml`. A pin with a missing commit, an empty milestone or a",
        "repository that is not GitHub fails the gate, so the table cannot list a revision the book does not hold.",
        "There is no tool-version column: the pin is a commit, and the benchmarks carry versions per run rather than",
        "per chapter.",
        "",
        "| chapter | milestone | pinned commit | number keys cited |",
        "|---|---|---|---|",
    ]
    for row in rows:
        keys = "<br>".join(f"`{key}`" for key in row["keys"]) if row["keys"] else "—"
        out.append(
            f"| [{row['title']}](../{row['chapter']}/index.md) | {row['milestone']} | "
            f"[`{row['commit']}`]({row['repo']}/tree/{row['commit']}) | {keys} |"
        )
    out.append("")
    return "\n".join(out)


def write(root: Path, out_dir: Path) -> tuple[Path, int]:
    problems = check(root)
    if problems:
        raise SystemExit("\n".join(problems))
    rows = load(root)
    target = out_dir / PAGE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(rows), encoding="utf-8")
    return target, len(rows)


if __name__ == "__main__":
    root = ROOT
    if "--check" in sys.argv:
        found = check(root)
        for problem in found:
            print(problem)
        print(f"{len(found)} pin problem(s)")
        sys.exit(1 if found else 0)
    path, count = write(root, root / "build" / "src")
    print(f"wrote {path} — {count} chapter pin(s)")
