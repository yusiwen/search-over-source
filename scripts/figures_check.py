"""The figure gate: what a figure must be before it may appear in the book.

Six rules, each of which the build stays green through when it is broken:

1. **Every include resolves**, and every figure file is used. mdBook turns a missing include into a warning and a
   blank space; an unused figure is dead weight nobody notices.
2. **A caption follows, and the numbering is sequential per chapter.** `*Figure 26.1 — …*` is the promise that the
   figure carries a claim; a figure without one is decoration.
3. **`role="img"` and a non-empty `aria-label`.** If the takeaway cannot be said in one clause, the figure is not
   understood yet.
4. **`viewBox` at or under 810 wide.** The page scales the figure to the column, so a wider box shrinks the labels
   below the size they were designed at.
5. **Self-contained and offline**: no `<img>`, no `<script>`, no `<foreignObject>`, no remote reference. CSS custom
   properties do not cross an image boundary, so an `<img>` would also arrive unthemed.
6. **Numbers are declared.** A generated figure names the benchmark it was built from; a hand-authored one that
   contains digits says whether they are a definition or arithmetic. A figure is a claim, so it obeys the rule the
   prose does.

Usage: python scripts/figures_check.py --root . [--staged build/src]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

INCLUDE = re.compile(r"\{\{#include\s+(?P<path>[^}\s]+)\s*\}\}")
CAPTION = re.compile(r"^\*(?:Figure|Fig\.)\s*(?P<chapter>\d+)\.(?P<index>\d+)\s*[—–-]")
DIGIT = re.compile(r"\d")
FORBIDDEN = (
    ("<img", "an <img> tag (CSS variables do not cross the image boundary)"),
    ("<script", "a <script> tag (figures are static SVG)"),
    ("<foreignObject", "a <foreignObject> (mdBook's own CSS cannot reach inside it)"),
)
#: Only attribute references count: the `xmlns="http://www.w3.org/2000/svg"` declaration is not a fetch.
REMOTE = re.compile(r'(?:href|src)\s*=\s*"http|url\(\s*["\']?http')
SVG_WIDTH = re.compile(r'viewBox="0 0 (?P<width>[0-9.]+) [0-9.]+"')
ROLE = re.compile(r'role="img"')
LABEL = re.compile(r'aria-label="(?P<label>[^"]*)"')


def pages(root: Path) -> list[Path]:
    return sorted(root.glob("home/index.md")) + sorted(root.glob("ch*/index.md"))


def check_page(page: Path, staged_root: Path | None, problems: list[str], used: set[str]) -> None:
    text = page.read_text(encoding="utf-8")
    lines = text.splitlines()
    chapter = page.parent.name[2:] if page.parent.name.startswith("ch") else None
    expected = 1
    chapter_figures = 0

    for index, line in enumerate(lines):
        for match in INCLUDE.finditer(line):
            target = match.group("path")
            if "/figures/" not in target:
                continue
            # Generated figures exist only in the staged tree; hand-authored ones live in the source tree. Both are
            # checked where the build will look for them first.
            resolved = (staged_root / Path(target).name) if staged_root else (page.parent / target).resolve()
            used.add(Path(target).name)
            if not resolved.exists():
                problems.append(f"{page}:{index + 1}: include {target} does not resolve ({resolved})")
                continue
            if "<figure" not in line:
                problems.append(f"{page}:{index + 1}: include {target} is not wrapped in <figure class=\"book-figure\">")

            caption = next((l for l in lines[index + 1 : index + 4] if CAPTION.match(l.strip())), None)
            if caption is None:
                problems.append(f"{page}:{index + 1}: figure has no caption within three lines of the include")
                continue
            found = CAPTION.match(caption.strip())
            assert found is not None
            chapter_figures += 1
            if chapter is not None and found.group("chapter") != chapter.lstrip("0"):
                problems.append(
                    f"{page}:{index + 1}: caption says Figure {found.group('chapter')}.x inside ch{chapter}"
                )
            if int(found.group("index")) != expected:
                problems.append(
                    f"{page}:{index + 1}: caption is Figure x.{found.group('index')}, expected x.{expected} in reading order"
                )
            expected += 1

    if chapter_figures and not any("Figure" in l for l in lines):
        problems.append(f"{page}: has {chapter_figures} figure(s) but no caption at all")


def check_svg(path: Path, problems: list[str]) -> None:
    text = path.read_text(encoding="utf-8")

    if not ROLE.search(text):
        problems.append(f"{path}: no role=\"img\"")
    label = LABEL.search(text)
    if label is None or len(label.group("label").strip()) < 20:
        problems.append(f"{path}: aria-label missing or too short to state a takeaway")

    width = SVG_WIDTH.search(text)
    if width is None:
        problems.append(f"{path}: no viewBox")
    elif float(width.group("width")) > 810:
        problems.append(f"{path}: viewBox is {width.group('width')} wide; the column is designed for 810")

    for needle, reason in FORBIDDEN:
        if needle in text:
            problems.append(f"{path}: contains {reason}")
    if REMOTE.search(text):
        problems.append(f"{path}: references a remote asset")

    generated = "<!-- generated:" in text
    declared = "<!-- numbers:" in text
    if not generated and not declared and DIGIT.search(re.sub(r"<[^>]+>", " ", text)):
        problems.append(
            f"{path}: contains digits but declares neither <!-- generated: … --> nor <!-- numbers: … -->"
        )
    if not generated and any("\n\n" in chunk for chunk in [text]):
        # A blank line ends the HTML block mdBook is including, and the rest of the SVG leaks into the page as text.
        problems.append(f"{path}: contains a blank line (the include would end early)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="check the book's figures")
    parser.add_argument("--root", default=".")
    parser.add_argument("--staged", default="build/src")
    args = parser.parse_args(argv)

    root = Path(args.root)
    staged = Path(args.staged)
    problems: list[str] = []
    used: set[str] = set()

    staged_figures = staged / "figures"
    for page in pages(root):
        check_page(page, staged_figures if staged_figures.is_dir() else None, problems, used)

    # Two sets, both validated: the hand-authored SVGs in the source tree, and the generated ones that exist only in
    # the staged tree. Checking only the staged copy gives a stale verdict when the checker is run on its own (the
    # gate runs it right after a build, but a developer runs it first), and checking only the source misses every
    # generated figure.
    hand = sorted((root / "figures").glob("*.svg")) if (root / "figures").is_dir() else []
    hand_names = {path.name for path in hand}
    staged_dir = staged / "figures"
    generated = sorted(path for path in staged_dir.glob("*.svg") if path.name not in hand_names) if staged_dir.is_dir() else []

    for svg in hand + generated:
        check_svg(svg, problems)
        if svg.name not in used:
            problems.append(f"{svg}: exists but no chapter includes it")

    # The appendix lists every figure; if it lists a different number than the build produced, one of them is stale.
    index = staged / "appx" / "figures.md"
    if index.exists():
        listed = sum(1 for line in index.read_text(encoding="utf-8").splitlines() if line.startswith("| ") and not line.startswith("| # "))
        built = len(list(staged_dir.glob("*.svg"))) if staged_dir.is_dir() else 0
        if listed != built:
            problems.append(f"{index}: lists {listed} figure(s) but the build produced {built}")

    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} figure problem(s)")
        return 1
    print(f"ok — {len(used)} figure(s) included, captioned, self-contained and declared")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
