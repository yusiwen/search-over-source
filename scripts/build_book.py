"""Build the mdBook source tree: render placeholders, expand facts tables, generate SUMMARY.md.

The repository's chapter prose is the *input* to a build, not the build's source directory. Two things in it are
not markdown mdBook understands:

* `{{bench:Mx#metric}}` — a number the chapter is not allowed to type (rendered from the benchmark files);
* `<!-- facts: name -->` — a table the chapter is not allowed to type (rendered from `facts/tables.toml`).

Both are resolved here, into `build/src`, which is what `book.toml` points `src` at. Three consequences worth
knowing:

1. The publishable tree contains no `sync.toml`, no `contract/`, no `scripts/` — only chapter markdown — because
   this script copies `index.md` files and nothing else. (`src = "."` would have shipped the whole repository.)
2. The source never holds a rendered number, so nothing in it can be stale. `lint_numbers.py` keeps its meaning.
3. SUMMARY.md is generated from the chapter headings, so a retitled chapter cannot leave the table of contents
   behind. Only the nine Part headings below are maintained by hand.

Usage:
    python scripts/build_book.py [--benchmarks DIR] [--out build/src]
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import corpora  # noqa: E402
import facts  # noqa: E402
import figures  # noqa: E402
import figures_index  # noqa: E402
import glossary  # noqa: E402
import inject_output  # noqa: E402
import pins  # noqa: E402
import references  # noqa: E402

#: The reader-facing arc. One part per milestone, because that is what the book's evidence is organised around:
#: each part is three chapters, one gate, one benchmark. ch01 states the scope rather than reporting a milestone, so
#: it sits in Part 0 "Before you start" — a reader who opens the table of contents should not be told that the first
#: thing in the book is an argument about grep.
#:
#: The numeral is spelled out rather than computed: "Part 0" is not the predecessor of "Part I" in any base, and a
#: helper that pretended otherwise would be clever at the cost of being wrong.
PARTS: list[tuple[str, str, list[str]]] = [
    ("0", "Before you start", ["ch01"]),
    ("I", "Why grep is not enough", ["ch02", "ch03", "ch04"]),
    ("II", "What a unit of code is", ["ch05", "ch06", "ch07"]),
    ("III", "One ranking out of several", ["ch08", "ch09", "ch10"]),
    ("IV", "What “changed” means", ["ch11", "ch12", "ch13"]),
    ("V", "The top of the list", ["ch14", "ch15", "ch16"]),
    ("VI", "The tool as a surface", ["ch17", "ch18", "ch19"]),
    ("VII", "More code, more repositories", ["ch20", "ch21", "ch22"]),
    ("VIII", "Into someone else's hands", ["ch23", "ch24", "ch25"]),
    ("IX", "A million vectors, and the ledger", ["ch26", "ch27", "ch28"]),
]

#: The landing page, staged as its own directory so the source tree keeps one shape (dir/index.md) everywhere.
HOME = "home"


def heading(path: Path) -> str:
    """The chapter's own H1, without the leading hashes — the title the nav should show."""
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    raise SystemExit(f"{path}: no H1 — a chapter without a title cannot enter SUMMARY.md")


def summary(root: Path) -> str:
    chapters = {path.parent.name: path for path in sorted(root.glob("ch*/index.md"))}
    listed = {name for _, _, names in PARTS for name in names}
    missing = sorted(set(chapters) - listed)
    unknown = sorted(listed - set(chapters))
    if missing:
        raise SystemExit(f"chapters present but not assigned to a part: {missing} — add them to PARTS")
    if unknown:
        raise SystemExit(f"PARTS names chapters that do not exist: {unknown}")

    lines = ["# Summary", ""]
    if (root / HOME / "index.md").exists():
        # "Home" is the nav label, not the page's H1: the sidebar entry has to be one word long to read like a root.
        lines.append(f"[Home]({HOME}/index.md)")
        lines.append("")
    for numeral, title, names in PARTS:
        lines.append(f"# Part {numeral} · {title}")
        lines.append("")
        for name in names:
            path = chapters[name]
            lines.append(f"- [{heading(path)}]({name}/index.md)")
        lines.append("")
    lines.append("# Appendix")
    lines.append("")
    lines.append("- [Figures](appx/figures.md)")
    lines.append("- [Glossary](appx/glossary.md)")
    lines.append("- [Pinned versions](appx/pins.md)")
    lines.append("- [References](appx/references.md)")
    lines.append("- [Sample corpora](appx/corpora.md)")
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="stage the mdBook source tree")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--benchmarks", default=str(ROOT / "facts" / "benchmarks"))
    parser.add_argument("--out", default=str(ROOT / "build" / "src"))
    args = parser.parse_args(argv)

    root = Path(args.root)
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    benchmarks = inject_output.load_benchmarks(Path(args.benchmarks))
    tables = facts.load_tables(root / "facts" / "tables.toml")
    refs = references.load(root)

    copied = 0
    home = root / HOME / "index.md"
    if home.exists():
        text = home.read_text(encoding="utf-8")
        text = inject_output.render(text, benchmarks, str(home))
        text = facts.render_text(text, tables, benchmarks, str(home))
        text = references.render_inline(text, refs, str(home))
        (out / HOME).mkdir(parents=True, exist_ok=True)
        (out / HOME / "index.md").write_text(text, encoding="utf-8")
        copied += 1

    for chapter in sorted(root.glob("ch*/index.md")):
        text = chapter.read_text(encoding="utf-8")
        text = inject_output.render(text, benchmarks, str(chapter))
        text = facts.render_text(text, tables, benchmarks, str(chapter))
        text = references.render_inline(text, refs, str(chapter))
        for asset in sorted(chapter.parent.glob("*")):
            if asset.is_file() and asset.suffix not in {".md", ".toml"}:
                shutil.copy2(asset, out / chapter.parent.name / asset.name)
        target = out / chapter.parent.name / "index.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        copied += 1

    # Figures: the hand-authored ones are copied, the generated ones are built from the benchmarks. Both land in
    # build/src/figures/ because chapter includes resolve relative to the including file (chNN/index.md -> ../figures).
    hand = root / "figures"
    if hand.is_dir():
        (out / "figures").mkdir(parents=True, exist_ok=True)
        for asset in sorted(hand.glob("*.svg")):
            shutil.copy2(asset, out / "figures" / asset.name)
    written = figures.render_all(
        inject_output.load_payloads(root / "facts" / "benchmarks"), figures.load_specs(root), out / "figures"
    )

    # The appendix is generated into the staging tree, not written by hand: a hand-kept index of figures drifts the
    # first time someone inserts one in the middle of a chapter, and the drift is invisible until a reader sees it.
    _, indexed = figures_index.write(root, out)
    _, cited = references.write(root, out)
    _, terms = glossary.write(root, out)
    _, corpora_count = corpora.write(root, out, Path(args.benchmarks))
    _, pin_count = pins.write(root, out)

    (out / "SUMMARY.md").write_text(summary(root), encoding="utf-8")
    parts = len(PARTS)
    print(f"staged {copied} chapter(s) in {parts} part(s) -> {out}")
    print(f"benchmarks: {sorted(benchmarks)}")
    if written:
        print(f"figures: {len(written)} generated ({', '.join(written)})")
    print(f"appendix: {indexed} figure(s) listed in appx/figures.md, {cited} reference(s) cited")
    print(
        f"appendix: {terms} glossary term(s), {corpora_count} corpus(es), {pin_count} chapter pin(s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
