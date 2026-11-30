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

import facts  # noqa: E402
import inject_output  # noqa: E402

#: The reader-facing arc. One part per milestone, because that is what the book's evidence is organised around:
#: each part is three chapters, one gate, one benchmark. ch01 is the scope statement rather than a milestone
#: chapter, so it opens Part I.
PARTS: list[tuple[str, list[str]]] = [
    ("Why grep is not enough", ["ch01", "ch02", "ch03", "ch04"]),
    ("What a unit of code is", ["ch05", "ch06", "ch07"]),
    ("One ranking out of several", ["ch08", "ch09", "ch10"]),
    ("What “changed” means", ["ch11", "ch12", "ch13"]),
    ("The top of the list", ["ch14", "ch15", "ch16"]),
    ("The tool as a surface", ["ch17", "ch18", "ch19"]),
    ("More code, more repositories", ["ch20", "ch21", "ch22"]),
    ("Into someone else's hands", ["ch23", "ch24", "ch25"]),
    ("A million vectors, and the ledger", ["ch26", "ch27", "ch28"]),
]


def heading(path: Path) -> str:
    """The chapter's own H1, without the leading hashes — the title the nav should show."""
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    raise SystemExit(f"{path}: no H1 — a chapter without a title cannot enter SUMMARY.md")


def roman(n: int) -> str:
    """Part numerals as the table of contents writes them: I … IX."""
    table = [(9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for value, glyph in table:
        while n >= value:
            out += glyph
            n -= value
    return out


def summary(root: Path) -> str:
    chapters = {path.parent.name: path for path in sorted(root.glob("ch*/index.md"))}
    listed = {name for _, names in PARTS for name in names}
    missing = sorted(set(chapters) - listed)
    unknown = sorted(listed - set(chapters))
    if missing:
        raise SystemExit(f"chapters present but not assigned to a part: {missing} — add them to PARTS")
    if unknown:
        raise SystemExit(f"PARTS names chapters that do not exist: {unknown}")

    lines = ["# Summary", ""]
    for index, (title, names) in enumerate(PARTS, start=1):
        lines.append(f"# Part {roman(index)} · {title}")
        lines.append("")
        for name in names:
            path = chapters[name]
            lines.append(f"- [{heading(path)}]({name}/index.md)")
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

    copied = 0
    for chapter in sorted(root.glob("ch*/index.md")):
        text = chapter.read_text(encoding="utf-8")
        text = inject_output.render(text, benchmarks, str(chapter))
        text = facts.render_text(text, tables, benchmarks, str(chapter))
        for asset in sorted(chapter.parent.glob("*")):
            if asset.is_file() and asset.suffix not in {".md", ".toml"}:
                shutil.copy2(asset, out / chapter.parent.name / asset.name)
        target = out / chapter.parent.name / "index.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        copied += 1

    (out / "SUMMARY.md").write_text(summary(root), encoding="utf-8")
    parts = len(PARTS)
    print(f"staged {copied} chapter(s) in {parts} part(s) -> {out}")
    print(f"benchmarks: {sorted(benchmarks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
