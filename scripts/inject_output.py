"""Render `{{bench:Mx#metric}}` placeholders from the engine's benchmark files.

The benchmark files are the only place a number is allowed to live (see the umbrella repository's
CHARTER §9.1). This script turns them into prose so that prose cannot drift.

Usage:

    python scripts/inject_output.py --benchmarks ../code-retrieval-plan/benchmarks [--in-place]

Without `--in-place` it prints the rendered chapters to stdout, which is what a build would consume.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"\{\{bench:([A-Za-z0-9_]+)#([A-Za-z0-9_.]+)\}\}")
DELTA = re.compile(r"\{\{delta:([A-Za-z0-9_]+)#([A-Za-z0-9_.]+)\|([A-Za-z0-9_]+)#([A-Za-z0-9_.]+)\}\}")


def load_benchmarks(directory: Path) -> dict[str, dict[str, float | int]]:
    """Latest benchmark per milestone wins; a milestone may be re-measured, never edited."""
    latest: dict[str, dict[str, float | int]] = {}
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        milestone = payload.get("milestone")
        date = payload.get("date", "")
        if not milestone:
            continue
        current = latest.get(milestone)
        if current is None or date >= str(current.get("__date__", "")):
            metrics = dict(payload.get("metrics", {}))
            metrics["__date__"] = date
            metrics["__file__"] = path.name
            latest[milestone] = metrics
    return latest


def load_payloads(directory: Path) -> dict[str, dict]:
    """The whole benchmark file per milestone, latest wins.

    Placeholders only need `metrics`; figures also need `extras`, where the curves live (a weight sweep, a set of
    conditions). Keeping one loader with one ordering rule means a figure and a sentence can never read two
    different runs.
    """
    latest: dict[str, dict] = {}
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        milestone = payload.get("milestone")
        if not milestone:
            continue
        date = str(payload.get("date", ""))
        current = latest.get(milestone)
        if current is None or date >= str(current.get("__date__", "")):
            payload["__date__"] = date
            payload["__file__"] = path.name
            latest[milestone] = payload
    return latest


def render(text: str, benchmarks: dict[str, dict[str, float | int]], where: str) -> str:
    def substitute(match: re.Match[str]) -> str:
        milestone, key = match.group(1), match.group(2)
        metrics = benchmarks.get(milestone)
        if metrics is None:
            raise KeyError(f"{where}: no benchmark for milestone {milestone}")
        if key not in metrics:
            raise KeyError(f"{where}: milestone {milestone} has no metric {key!r}")
        return str(metrics[key])

    def metric(milestone: str, key: str) -> float:
        metrics = benchmarks.get(milestone)
        if metrics is None or key not in metrics:
            raise KeyError(f"{where}: no {milestone}#{key} in the benchmark set")
        return float(metrics[key])

    def delta_substitute(match: re.Match[str]) -> str:
        """A difference between two benchmarks is still a claim — compute it, never type it."""
        a_ms, a_key, b_ms, b_key = match.groups()
        value = metric(a_ms, a_key) - metric(b_ms, b_key)
        sign = "+" if value >= 0 else "−"
        return f"{sign}{abs(value):.3f}".rstrip("0").rstrip(".")

    text = DELTA.sub(delta_substitute, text)
    return PLACEHOLDER.sub(substitute, text)


def main(argv: list[str]) -> int:
    if "--benchmarks" not in argv:
        print(__doc__, file=sys.stderr)
        return 2
    directory = Path(argv[argv.index("--benchmarks") + 1])
    in_place = "--in-place" in argv
    benchmarks = load_benchmarks(directory)

    rendered = 0
    for chapter in sorted(Path(".").glob("ch*/index.md")):
        text = chapter.read_text(encoding="utf-8")
        if not PLACEHOLDER.search(text):
            continue
        out = render(text, benchmarks, str(chapter))
        rendered += 1
        if in_place:
            chapter.write_text(out, encoding="utf-8")
        else:
            print(f"--- {chapter} ---")
            print(out)
    print(f"rendered {rendered} chapter(s) from {len(benchmarks)} milestone(s): {sorted(benchmarks)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
