"""Render `<!-- facts: name -->` table markers from `facts/tables.toml` and the benchmark files.

The rule this enforces is the book's own: a number lives in a benchmark file or it does not exist. Chapter prose
already obeys that through `{{bench:…}}` placeholders; a *table* was the last place a row could be typed by hand,
and a row that is typed by hand is a row nobody notices is missing when the curve gains a point.

Unlike a render-into-the-source scheme, the marker stays in the source and the table exists only in the staging
tree (`build/src`). That is deliberately stronger: there is nothing in the repository that can be stale, because
the repository contains no rendered rows at all.

Usage:
    python scripts/facts.py --render --benchmarks facts/benchmarks --out build/src
    python scripts/facts.py --check  --benchmarks facts/benchmarks
"""

from __future__ import annotations

import re

import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

MARKER = re.compile(r"^<!-- facts: (?P<name>[A-Za-z0-9_.-]+) -->$", re.MULTILINE)
CELL = re.compile(r"\{([A-Za-z0-9_.]+)\}")
#: `{delta:key}` is the row's metric minus the same metric in the table's `compare` milestone — the table version of
#: `{{delta:A#k|B#k}}`, computed in one place so a difference can never be typed.
DELTA_CELL = re.compile(r"\{delta:([A-Za-z0-9_.]+)\}")
#: `{M7:key}` pins one cell to another milestone. ch25's projection column is M7's ten-thousand-file estimate next to
#: M8's measurement on this corpus; without this, a table that compares two milestones could not be injected at all.
QUALIFIED_CELL = re.compile(r"\{([A-Za-z]+[0-9]+):([A-Za-z0-9_.]+)\}")
ROOT = Path(__file__).resolve().parent.parent


def load_benchmarks(directory: Path) -> dict[str, dict[str, Any]]:
    """Latest benchmark per milestone wins; a milestone may be re-measured, never edited."""
    latest: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        milestone = payload.get("milestone")
        if not milestone:
            continue
        current = latest.get(milestone)
        if current is None or str(payload.get("date", "")) >= str(current.get("__date__", "")):
            metrics = dict(payload.get("metrics", {}))
            metrics["__date__"] = payload.get("date", "")
            latest[str(milestone)] = metrics
    return latest


def load_tables(path: Path) -> dict[str, dict[str, Any]]:
    payload = tomllib.loads(path.read_text(encoding="utf-8"))
    return {table["name"]: table for table in payload.get("table", [])}


def render_table(table: dict[str, Any], benchmarks: dict[str, dict[str, Any]], where: str) -> str:
    milestone = table["milestone"]
    metrics = benchmarks.get(milestone)
    if metrics is None:
        raise KeyError(f"{where}: table {table['name']!r} names milestone {milestone}, which has no benchmark")
    compare = table.get("compare")
    before = benchmarks.get(compare) if compare else None
    if compare and before is None:
        raise KeyError(f"{where}: table {table['name']!r} compares against {compare}, which has no benchmark")

    def value(source: dict[str, Any], key: str, label: str) -> float:
        if key not in source:
            raise KeyError(f"{where}: table {table['name']!r} wants {label}#{key}, which is not in the benchmark")
        return float(source[key])

    def cell(text: str) -> str:
        def substitute(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in metrics:
                raise KeyError(f"{where}: table {table['name']!r} wants {milestone}#{key}, which is not in the benchmark")
            return str(metrics[key])

        def difference(match: re.Match[str]) -> str:
            """A difference between two benchmarks is still a claim — compute it, never type it."""
            if not compare:
                raise KeyError(
                    f"{where}: table {table['name']!r} uses a delta without naming `compare = \"<milestone>\"`"
                )
            key = match.group(1)
            change = value(metrics, key, milestone) - value(before, key, compare)
            sign = "+" if change >= 0 else "\u2212"
            return f"{sign}{abs(change):.3f}".rstrip("0").rstrip(".")

        def qualified(match: re.Match[str]) -> str:
            other, key = match.groups()
            source = benchmarks.get(other) or {}
            if key not in source:
                raise KeyError(f"{where}: table {table['name']!r} wants {other}#{key}, which is not in the benchmark")
            # Keep the benchmark's own rendering: `chunks` is an int there and 2187.0 in a table reads like a measurement
            # where 2187 reads like a count.
            return str(source[key])

        text = DELTA_CELL.sub(difference, text)
        text = QUALIFIED_CELL.sub(qualified, text)
        return CELL.sub(substitute, text)

    def line(cells: list[str]) -> str:
        # `|  |` for an empty leading cell reads as a typo in the source; the book's tables say `| |`.
        return ("| " + " | ".join(cells) + " |").replace("|  |", "| |")

    lines = [line(list(table["header"])), "|" + "|".join(table["align"]) + "|"]
    lines.extend(line([cell(str(item)) for item in row]) for row in table["rows"])
    return "\n".join(lines)


def render_text(text: str, tables: dict[str, dict[str, Any]], benchmarks: dict[str, dict[str, Any]], where: str) -> str:
    def substitute(match: re.Match[str]) -> str:
        name = match.group("name")
        table = tables.get(name)
        if table is None:
            raise KeyError(f"{where}: marker names table {name!r}, which facts/tables.toml does not define")
        return render_table(table, benchmarks, where)

    return MARKER.sub(substitute, text)


def chapters(root: Path) -> list[Path]:
    """Every page the book publishes: the landing page and the chapters."""
    return sorted(root.glob("home/index.md")) + sorted(root.glob("ch*/index.md"))


#: A table that cannot be injected declares itself, with a reason: `argument` when the cells argue, `mixed` when the
#: rows are questions rather than a series of one metric. Either way the promise is the same — every numeral in it is
#: a placeholder — and the gate holds the table to it.
DECLARED = re.compile(r"<!--\s*table:\s*(?P<kind>argument|mixed|definition)\s*[—-]\s*(?P<reason>[^>]{16,})-->")
DECIMAL = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
#: `84 ms` and `45 s` used to sit in a table of placeholders: the number lint only looks for decimals, so an integer
#: with a unit slipped past it for three milestones. In a table, a number attached to a unit is a measurement.
UNIT_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*\s?(?:ms|s|min|minutes|seconds|chunks|files|MB|%)")
PLACEHOLDER = re.compile(r"\{\{(?:bench|delta):[^}]+}}")
SECTION_REF = re.compile(r"§\d+(?:\.\d+)*")
FIGURE_REF = re.compile(r"\bFigure\s+\d+\.\d+")
TABLE_ROW = re.compile(r"^\|.*\|$")


def _tables(lines: list[str]) -> list[tuple[int, list[str]]]:
    """Every markdown table in a chapter, as (header line number, rows)."""
    found: list[tuple[int, list[str]]] = []
    index = 0
    while index < len(lines):
        if TABLE_ROW.match(lines[index]) and index + 1 < len(lines) and set(lines[index + 1].replace("|", "").strip()) <= set("-: "):
            start = index
            block: list[str] = []
            while index < len(lines) and TABLE_ROW.match(lines[index]):
                block.append(lines[index])
                index += 1
            found.append((start, block))
        else:
            index += 1
    return found


def _declared_above(lines: list[str], header: int) -> re.Match[str] | None:
    for back in range(header - 1, max(header - 4, -1), -1):
        found = DECLARED.search(lines[back])
        if found:
            return found
        if lines[back].strip():
            continue
    return None


def check_argument_tables(root: Path) -> list[str]:
    """Every table in the book is either injected from data, or declares itself and keeps its numerals as placeholders.

    This was the gap G9 named: seventeen tables carried their numbers inline through placeholders. The numbers could
    not drift — the lint refuses a bare decimal — but the charter's rule that a table is rendered from data was true of
    two tables out of nineteen. Eleven of them were pure data and moved into facts/tables.toml; the remaining four are
    a trace, an acceptance judgement, a timeline and a mixed-milestone comparison, and each now says so.
    """
    problems: list[str] = []
    for chapter in sorted(root.glob("ch*/index.md")) + sorted(root.glob("appx/*.md")):
        lines = chapter.read_text(encoding="utf-8").splitlines()
        for header, block in _tables(lines):
            text = "\n".join(block)
            # A section or figure reference is not a numeral: `§17.3` and `Figure 3.1` were being read as decimals.
            text = SECTION_REF.sub("", FIGURE_REF.sub("", text))
            declared = _declared_above(lines, header)
            has_number = bool(PLACEHOLDER.search(text) or DECIMAL.search(text) or UNIT_NUMBER.search(text))
            if not has_number:
                continue  # prose in a grid: nothing can go stale
            if declared is None:
                problems.append(
                    f"{chapter}:{header + 1}: table carries numbers but is neither injected "
                    f"(<!-- facts: name -->) nor declared (<!-- table: argument|mixed — reason -->)"
                )
                continue
            declared_bare = PLACEHOLDER.sub("", text)
            # Only decimals, and only when the table claims its numbers came from benchmarks: a `definition` table's
            # numerals are the grid or the threshold itself (`0.0` → `1.0` in steps of `0.1`), so there is nothing to
            # hold them to — the reason line is the reader's check that they were not lifted from a run.
            bare = DECIMAL.findall(declared_bare) if declared.group("kind") != "definition" else []
            if bare:
                problems.append(
                    f"{chapter}:{header + 1}: declared a hand-written table but carries bare numerals "
                    f"{sorted(set(bare))[:3]} — every number in it must be a benchmark placeholder"
                )
            if declared.group("kind") in ("argument", "mixed") and not PLACEHOLDER.search(text):
                problems.append(
                    f"{chapter}:{header + 1}: declared {declared.group('kind')} but carries no placeholder — "
                    f"a table of numbers that cannot be injected is declared `definition`, or the numbers move to data"
                )
    return problems


def check(tables: dict[str, dict[str, Any]], benchmarks: dict[str, dict[str, Any]], root: Path) -> list[str]:
    problems: list[str] = []
    used: set[str] = set()
    for chapter in chapters(root):
        text = chapter.read_text(encoding="utf-8")
        for match in MARKER.finditer(text):
            name = match.group("name")
            used.add(name)
            if name not in tables:
                problems.append(f"{chapter}: marker names undefined table {name!r}")
                continue
            try:
                render_table(tables[name], benchmarks, str(chapter))
            except KeyError as error:
                problems.append(str(error))
    for name in sorted(set(tables) - used):
        problems.append(f"facts/tables.toml: table {name!r} is defined but never used by a chapter")
    return problems


def main(argv: list[str]) -> int:
    def opt(flag: str, default: str) -> str:
        return argv[argv.index(flag) + 1] if flag in argv else default

    root = Path(opt("--root", str(ROOT)))
    benchmarks = load_benchmarks(Path(opt("--benchmarks", str(ROOT / "facts" / "benchmarks"))))
    tables = load_tables(root / "facts" / "tables.toml")

    if "--check" in argv:
        problems = check(tables, benchmarks, root) + check_argument_tables(root)
        for problem in problems:
            print(problem)
        if problems:
            print(f"\n{len(problems)} facts problem(s)")
            return 1
        print(f"ok — {len(tables)} table(s), every marker resolves")
        return 0

    if "--render" in argv:
        out = Path(opt("--out", str(ROOT / "build" / "src")))
        rendered = 0
        for chapter in chapters(root):
            text = chapter.read_text(encoding="utf-8")
            if not MARKER.search(text):
                continue
            target = out / chapter.parent.name / "index.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render_text(text, tables, benchmarks, str(chapter)), encoding="utf-8")
            rendered += 1
        print(f"rendered {rendered} chapter(s) with facts tables into {out}")
        return 0

    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
