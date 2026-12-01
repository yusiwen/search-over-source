"""Fail when a page quotes a number that is not traceable to evidence.

A number typed by hand is a number that will be wrong within a month, and nobody will notice because it *looks* like
data. So chapter prose may not carry a decimal literal at all: numbers come from `{{bench:Mx#key}}` and are rendered
at build time.

Rules:

* a placeholder span (`{{bench:…}}`, `{{delta:…}}`) is exempt, a section reference such as `§7.3` is exempt, a
  figure's own number (`Figure 26.1`) is exempt, and so is anything inside an inline code span — `` `0.81` `` is an
  example, `0.81` is a claim;
* heading lines are exempt (section numbers are not claims);
* a line may opt out with `<!-- fixed-number: reason -->` — for constants like "50% of the corpus";
* **fenced blocks are scanned too.** They were exempt until a block of copied benchmark rows sat in ch10 for three
  milestones without anyone noticing, which is exactly the failure the rule exists to prevent. A block whose numbers
  are not placeholders must declare what they are, on the line before it opens:

      <!-- numbers: definition — the six structural weights, not a measurement -->
      ```
      score = 1/(1+rank) + lambda · ( symbol -0.6·test_path + … )
      ```

  Three kinds are accepted, and the reason is mandatory in all three:

  * `definition` — a constant of the model (a weight, a dimension, a window size);
  * `arithmetic` — computed from stated constants inside the block (a score from two ranks and a weight);
  * `recorded` — a quoted tool run. This is the weakest kind and the only one that keeps a measurement away from a
    benchmark, so it must name the command and the corpus; prefer regenerating the block with placeholders.

Usage: python scripts/lint_numbers.py [--root .]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DECIMAL = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
INLINE_CODE = re.compile(r"`[^`]*`")
PLACEHOLDER = re.compile(r"\{\{(?:bench|delta):[^}]+}\}")
SECTION_REF = re.compile(r"§\s*\d+(?:\.\d+)*")
#: A figure's own number is a reference, exactly like a section number: `*Figure 26.1 — …*` is not a claim.
FIGURE_REF = re.compile(r"\bFigure\s+\d+\.\d+")
ANNOTATION = re.compile(r"<!--\s*fixed-number:\s*.+?-->")
DECLARATION = re.compile(r"<!--\s*numbers:\s*(?P<kind>definition|arithmetic|recorded)\s*(?:[—:-]\s*(?P<reason>[^>]{8,}))?-->")
FENCE = re.compile(r"^\s*```")
#: How far above an opening fence a declaration may sit.
LOOKBACK = 3


def strip_exempt(line: str) -> str:
    """Remove everything that is typesetting rather than a claim."""
    return PLACEHOLDER.sub("", FIGURE_REF.sub("", SECTION_REF.sub("", INLINE_CODE.sub("", line))))


def lint_file(path: Path) -> list[str]:
    problems: list[str] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    in_fence = False
    fence_start = 0
    fence_kind: str | None = None

    for line_no, line in enumerate(lines, start=1):
        if FENCE.match(line):
            if not in_fence:
                in_fence = True
                fence_start = line_no
                # A declaration directly above the opening fence applies to the whole block.
                fence_kind = None
                for above in range(max(0, line_no - 1 - LOOKBACK), line_no - 1):
                    found = DECLARATION.search(lines[above])
                    if found:
                        fence_kind = found.group("kind")
                        if not found.group("reason"):
                            problems.append(
                                f"{path}:{above + 1}: numbers:{found.group('kind')} needs a reason after an em dash"
                            )
                            fence_kind = None
            else:
                in_fence = False
            continue

        # A declaration is metadata about the block below it, not prose: its own digits are not claims.
        if line.lstrip().startswith("#") or ANNOTATION.search(line) or DECLARATION.search(line):
            continue

        stripped = strip_exempt(line)
        if in_fence and fence_kind is not None:
            continue
        for match in DECIMAL.finditer(stripped):
            where = f"{path}:{line_no}"
            if in_fence:
                problems.append(
                    f"{where}: bare decimal {match.group(0)!r} inside the block opened at line {fence_start} — "
                    f"use a {{{{bench:…}}}} placeholder, or declare the block with "
                    f"<!-- numbers: definition|arithmetic|recorded — reason -->"
                )
            else:
                problems.append(f"{where}: bare decimal {match.group(0)!r} — use a {{{{bench:…}}}} placeholder")
    return problems


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path(".")
    chapters = (
        sorted(root.glob("home/index.md"))
        + sorted(root.glob("ch*/index.md"))
        + sorted(root.glob("appx/*.md"))
    )
    if not chapters:
        print(f"no chapters found under {root}", file=sys.stderr)
        return 2

    problems: list[str] = []
    for chapter in chapters:
        problems.extend(lint_file(chapter))

    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} number(s) without a traceable source.")
        return 1
    print(f"ok — {len(chapters)} page(s), every number is a placeholder or a declared literal")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
