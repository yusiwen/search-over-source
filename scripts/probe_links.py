"""Check that every relative link in the staged chapters points at a file that exists.

mdBook does not fail on a broken internal link: it writes the anchor and the reader finds a 404. The staleness
that matters here is a chapter referring to `../ch08/index.md` after a renumbering, or to a table marker that was
moved — both render as links and only fail when clicked.

Redirects are resolved, not guessed: absolute paths (`/search-over-source/…`) are checked against the site root.

Usage: python scripts/probe_links.py --src build/src [--site-url /search-over-source/]
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

LINK = re.compile(r"\[[^\]]*\]\((?P<target>[^)\s]+)\)")
SKIP = ("http://", "https://", "mailto:", "#", "tel:")


def check(src: Path, site_url: str) -> list[str]:
    problems: list[str] = []
    files = sorted(src.rglob("*.md"))
    known = {path.relative_to(src).as_posix() for path in files}

    for path in files:
        rel = path.relative_to(src)
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for match in LINK.finditer(line):
                target = match.group("target").split("#", 1)[0]
                if not target or target.startswith(SKIP):
                    continue
                if target.startswith("/"):
                    # Site-absolute: must live under the published prefix and name a real page.
                    if site_url and not target.startswith(site_url):
                        problems.append(f"{rel}:{line_no}: absolute link {target} escapes {site_url}")
                        continue
                    target = target[len(site_url) :] if site_url else target.lstrip("/")
                    resolved = target
                else:
                    # Normalise: a page below the chapters (appx/figures.md) links up and over, and `appx/../ch13/x.md`
                    # is the same file as `ch13/x.md` — the probe compared the un-normalised string and called it
                    # broken. Every earlier page sat one level deep, so the case never came up.
                    resolved = posixpath.normpath((rel.parent / target).as_posix())
                resolved = resolved.replace("./", "")
                candidates = {resolved, resolved + ".md", resolved + "/index.md"}
                if Path(resolved).suffix == ".md":
                    candidates.add(resolved)
                if not (candidates & known):
                    problems.append(f"{rel}:{line_no}: link target {target} does not exist in the staged tree")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="probe internal links in the staged book")
    parser.add_argument("--src", default="build/src")
    parser.add_argument("--site-url", default="/search-over-source/")
    args = parser.parse_args(argv)

    problems = check(Path(args.src), args.site_url)
    for problem in problems:
        print(problem)
    if problems:
        print(f"\n{len(problems)} broken internal link(s)")
        return 1
    print("ok — every internal link resolves")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
