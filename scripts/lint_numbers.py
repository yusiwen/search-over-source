"""Fail when a chapter quotes a number that is not a benchmark placeholder.

Chapter prose may not carry a decimal literal. Numbers come from `{{bench:Mx#key}}` and are rendered at
build time; a number typed by hand is a number that will be wrong within a month, and nobody will notice
because it *looks* like data.

Rules:

* fenced code blocks are exempt (they are output samples, regenerated separately);
* heading lines are exempt (section numbers such as `## 3.2` are not claims);
* a placeholder span (`{{bench:…}}`, `{{delta:…}}`) is exempt, a section reference such as `§7.3` is
  exempt, and so is anything inside an inline code span — `` `0.81` `` is an example, `0.81` is a claim;
* a figure's own number (`Figure 26.1`) is a reference, not a claim — the same exemption `§26.2` gets;
* a line may opt out with `<!-- fixed-number: reason -->` — for constants like "50% of the corpus".

Usage: python scripts/lint_numbers.py [--root .]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DECIMAL = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
INLINE_CODE = re.compile(r"`[^`]*`")
PLACEHOLDER = re.compile(r"\{\{(?:bench|delta):[^}]+\}\}")
SECTION_REF = re.compile(r"§\s*\d+(?:\.\d+)*")
#: A figure's own number is a reference, exactly like a section number: `*Figure 26.1 — …*` is not a claim.
FIGURE_REF = re.compile(r"\bFigure\s+\d+\.\d+")
ANNOTATION = re.compile(r"<!--\s*fixed-number:\s*.+?-->")
FENCE = re.compile(r"^\s*```")


def lint_file(path: Path) -> list[str]:
    problems: list[str] = []
    in_fence = False
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or line.lstrip().startswith("#") or ANNOTATION.search(line):
            continue
        # inline code is typesetting, not a claim: `12.4` as an example BM25 score is fine,
        # "hit@5 0.812" as prose is not. Placeholders and section refs are stripped for the same reason.
        stripped = PLACEHOLDER.sub("", FIGURE_REF.sub("", SECTION_REF.sub("", INLINE_CODE.sub("", line))))
        for match in DECIMAL.finditer(stripped):
            problems.append(f"{path}:{line_no}: bare decimal {match.group(0)!r} — use a {{bench:…}} placeholder")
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
        print(f"\n{len(problems)} bare number(s): a chapter may only cite numbers through a benchmark placeholder.")
        return 1
    print(f"ok — {len(chapters)} page(s), no bare decimals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
