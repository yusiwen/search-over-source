"""Cite what the book did not measure, and list it where a reader can find it.

Two directions, both generated:

* `{{cite:key}}` in a chapter becomes a short name linking to the References page. The author does not type the name
  twice, so a renamed entry cannot leave a stale citation behind — the same reason the tables and the figures are not
  written by hand.
* `appx/references.md` lists exactly the entries a chapter cites, with the chapters that cite them and the sentence
  that says what was taken. An uncited entry is an error, not a curiosity: a bibliography nobody uses is decoration,
  and this book is a decision log rather than a survey.

A citation is not a claim that the source says what the chapter says. It is a pointer to the thing a reader can check
if they doubt the chapter, which is why `use` has to name a *use* and not a topic.
"""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict
from pathlib import Path
from typing import Any

CITE = re.compile(r"\{\{cite:(?P<key>[a-z0-9][a-z0-9-]*)}}")
PAGE = "appx/references.md"


def load(root: Path) -> dict[str, dict[str, Any]]:
    payload = tomllib.loads((root / "facts" / "references.toml").read_text(encoding="utf-8"))
    return {entry["key"]: entry for entry in payload.get("reference", [])}


def render_inline(text: str, references: dict[str, dict[str, Any]], where: str) -> str:
    def substitute(match: re.Match[str]) -> str:
        key = match.group("key")
        if key not in references:
            raise KeyError(f"{where}: cites {key!r}, which facts/references.toml does not define")
        entry = references[key]
        return f"[{entry['short']}](../{PAGE}#{key})"

    return CITE.sub(substitute, text)


def cited_by(root: Path) -> dict[str, list[str]]:
    """Which chapters cite each key, in reading order."""
    found: dict[str, list[str]] = defaultdict(list)
    pages = sorted(root.glob("ch*/index.md"))
    for page in pages:
        for key in CITE.findall(page.read_text(encoding="utf-8")):
            chapter = page.parent.name
            if chapter not in found[key]:
                found[key].append(chapter)
    return found


def _entry(entry: dict[str, Any]) -> str:
    authors = entry["authors"]
    year = entry["year"]
    title = entry["title"]
    venue = f" {entry['venue']}." if entry.get("venue") else ""
    # No kind word: the venue already says "SIGIR '09" or "tool", and "2024-11-05. specification." read like a typo.
    return f"**{authors}** ({year}). *{title}*.{venue} <{entry['url']}>"


def render(root: Path, references: dict[str, dict[str, Any]]) -> str:
    used = cited_by(root)
    ordered = sorted((key for key in references if key in used), key=lambda k: (references[k]["authors"], references[k]["year"]))
    out = [
        "# References",
        "",
        "Everything the book leans on that it did not measure itself. Each entry says what *this* book took from it — a",
        "citation that only names a topic is a way of not saying anything — and the chapters that lean on it.",
        "",
        "The list is generated from `facts/references.toml` and the chapters: an entry no chapter cites fails the build,",
        "and a citation of an entry that does not exist fails it too. There are no orphan references because there is no",
        "way to add one.",
        "",
    ]
    for key in ordered:
        entry = references[key]
        chapters = ", ".join(f"[{chapter}](../{chapter}/index.md)" for chapter in used[key])
        out.append(f'<a id="{key}"></a>')
        out.append("")
        out.append(f"**{entry['short']}** — cited in {chapters}")
        out.append("")
        out.append(_entry(entry))
        out.append("")
        out.append(f"*Used for:* {entry['use']}")
        out.append("")
    return "\n".join(out)


def write(root: Path, out_dir: Path) -> tuple[Path, int]:
    references = load(root)
    target = out_dir / PAGE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(root, references), encoding="utf-8")
    return target, len(cited_by(root))


def check(root: Path) -> list[str]:
    problems: list[str] = []
    references = load(root)
    pages = sorted(root.glob("ch*/index.md")) + sorted(root.glob("home/index.md"))
    for page in pages:
        for key in CITE.findall(page.read_text(encoding="utf-8")):
            if key not in references:
                problems.append(f"{page}: cites {key!r}, which facts/references.toml does not define")
    used = cited_by(root)
    for key in sorted(set(references) - set(used)):
        problems.append(f"facts/references.toml: {key!r} is never cited by a chapter")
    return problems


if __name__ == "__main__":
    import sys

    root = Path(__file__).resolve().parent.parent
    if "--check" in sys.argv:
        found = check(root)
        for problem in found:
            print(problem)
        print(f"{len(found)} reference problem(s)")
        sys.exit(1 if found else 0)
    path, count = write(root, root / "build" / "src")
    print(f"wrote {path} — {count} cited reference(s)")
