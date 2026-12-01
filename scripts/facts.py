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

    def cell(text: str) -> str:
        def substitute(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in metrics:
                raise KeyError(f"{where}: table {table['name']!r} wants {milestone}#{key}, which is not in the benchmark")
            return str(metrics[key])

        return CELL.sub(substitute, text)

    lines = ["| " + " | ".join(table["header"]) + " |"]
    lines.append("|" + "|".join(table["align"]) + "|")
    for row in table["rows"]:
        lines.append("| " + " | ".join(cell(str(value)) for value in row) + " |")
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


#: A table whose shape *is* the argument declares itself. The promise is that its numerals are placeholders: the
#: prose in the cells is reasoning, which belongs in the page rather than in a data file.
ARGUMENT = re.compile(r"<!--\s*table:\s*argument\s*[—-]\s*(?P<reason>[^>]{16,})-->")
DECIMAL = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
PLACEHOLDER = re.compile(r"\{\{(?:bench|delta):[^}]+}}")


def check_argument_tables(root: Path) -> list[str]:
    """A declared argument table must keep its side of the bargain: no bare numeral, at least one placeholder.

    Undeclared inline tables are not errors here. Almost every chapter has one — a three-row table reads better where
    it is than in a spec file — and the thing that actually goes stale, the numbers, is already covered: the number
    lint refuses a bare decimal anywhere in the page, table or prose. What is not covered is the *rule* in the
    charter that tables live in facts/tables.toml; the umbrella repository records that gap rather than this script
    pretending otherwise.
    """
    problems: list[str] = []
    for chapter in sorted(root.glob("ch*/index.md")) + sorted(root.glob("appx/*.md")):
        lines = chapter.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            found = ARGUMENT.search(line)
            if not found:
                continue
            if not found.group("reason"):
                problems.append(f"{chapter}:{index + 1}: table:argument needs a reason after an em dash")
                continue
            rows: list[str] = []
            cursor = index + 1
            while cursor < len(lines) and not lines[cursor].startswith("|"):
                if lines[cursor].strip():
                    break
                cursor += 1
            while cursor < len(lines) and lines[cursor].startswith("|"):
                rows.append(lines[cursor])
                cursor += 1
            if not rows:
                problems.append(f"{chapter}:{index + 1}: table:argument declaration is not followed by a table")
                continue
            bare = [match.group(0) for row in rows for match in DECIMAL.finditer(PLACEHOLDER.sub("", row))]
            if bare:
                problems.append(
                    f"{chapter}:{index + 1}: declared an argument table but carries bare numerals {bare[:3]} — "
                    f"every number in it must be a {{{{bench:…}}}} placeholder"
                )
            if not any(PLACEHOLDER.search(row) for row in rows):
                problems.append(
                    f"{chapter}:{index + 1}: declared an argument table with no placeholders at all — "
                    f"if it carries no number, it is prose and does not need the declaration"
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
