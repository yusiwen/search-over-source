"""Build the glossary appendix from `facts/glossary.toml`.

The glossary is generated for the same reason the figures index and the references page are: a hand-kept list of
definitions drifts the first time a chapter renames a concept, and the drift is invisible until a reader trusts a
definition the book no longer uses.

Two rules, enforced by `scripts/glossary.py --check` (the gate calls it):

* every entry names a chapter the book actually has — a definition pointing at `ch99` is a build failure;
* every entry's term (or its `match` literal) appears in that chapter — a glossary is a list of words the book uses,
  not a dictionary of words it might have used.

A definition is a restatement, not an addition: it may only say what the chapter it points at already says.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PAGE = "appx/glossary.md"
CHAPTER = re.compile(r"^ch\d+$")


def load(root: Path) -> list[dict[str, Any]]:
    path = root / "facts" / "glossary.toml"
    payload = tomllib.loads(path.read_text(encoding="utf-8"))
    return list(payload.get("term", []))


def _chapter_text(root: Path, chapter: str) -> str | None:
    path = root / chapter / "index.md"
    if not CHAPTER.match(chapter) or not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def check(root: Path) -> list[str]:
    problems: list[str] = []
    terms = load(root)
    if not terms:
        return ["facts/glossary.toml: defines no terms — the appendix would be empty"]

    seen: dict[str, str] = {}
    for entry in terms:
        term = str(entry.get("term", "")).strip()
        definition = str(entry.get("definition", "")).strip()
        chapter = str(entry.get("chapter", "")).strip()
        if not term or not definition or not chapter:
            problems.append(f"facts/glossary.toml: entry {entry!r} needs `term`, `definition` and `chapter`")
            continue
        if "\n" in definition:
            problems.append(f"facts/glossary.toml: {term!r}'s definition spans lines — it must be one sentence")
        key = term.casefold()
        if key in seen:
            problems.append(f"facts/glossary.toml: {term!r} is defined twice ({seen[key]} and {chapter})")
            continue
        seen[key] = chapter
        text = _chapter_text(root, chapter)
        if text is None:
            problems.append(f"facts/glossary.toml: {term!r} names chapter {chapter!r}, which the book does not have")
            continue
        literal = str(entry.get("match", term))
        if literal.casefold() not in text.casefold():
            problems.append(
                f"facts/glossary.toml: {term!r} says it is introduced in {chapter}, but {literal!r} "
                f"does not appear there"
            )
    return problems


def render(terms: list[dict[str, Any]]) -> str:
    ordered = sorted(terms, key=lambda entry: str(entry["term"]).casefold())
    out = [
        "# Glossary",
        "",
        "The vocabulary the book uses, defined where it is introduced. Each entry restates the chapter's own",
        "definition rather than extending it: if a term is ambiguous in the book, the entry points at the chapter",
        "that uses it rather than settling the ambiguity here.",
        "",
        "The page is generated from `facts/glossary.toml`; an entry whose chapter does not exist, or whose term does",
        "not appear in the chapter it names, fails the build. A definition can therefore go stale in neither",
        "direction — it cannot describe a chapter that was removed, or a word the book stopped using.",
        "",
        "| term | definition | introduced in |",
        "|---|---|---|",
    ]
    for entry in ordered:
        chapter = str(entry["chapter"])
        out.append(
            f"| **{entry['term']}** | {entry['definition']} | [{chapter}](../{chapter}/index.md) |"
        )
    out.append("")
    return "\n".join(out)


def write(root: Path, out_dir: Path) -> tuple[Path, int]:
    problems = check(root)
    if problems:
        raise SystemExit("\n".join(problems))
    terms = load(root)
    target = out_dir / PAGE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(terms), encoding="utf-8")
    return target, len(terms)


if __name__ == "__main__":
    root = ROOT
    if "--check" in sys.argv:
        found = check(root)
        for problem in found:
            print(problem)
        print(f"{len(found)} glossary problem(s)")
        sys.exit(1 if found else 0)
    path, count = write(root, root / "build" / "src")
    print(f"wrote {path} — {count} term(s)")
