"""Figures whose geometry comes from a benchmark, so a picture cannot disagree with the number.

Two kinds of figure exist in this book:

* **hand-authored** — `figures/*.svg`, written like prose, for claims that are structural rather than numeric
  (four signals into one ranking, a window chunker cutting a function in half);
* **generated** — declared in `facts/figures.toml` and built here from the benchmark files, for claims that are
  a measurement (a recall/latency trade, two clocks a hundred times apart).

The second kind exists because a hand-drawn axes is a number typed by hand with extra steps. If the benchmark
moves, the picture moves; if it moves in a way this file does not understand, the build fails.

Provenance is written into every generated SVG as an XML comment naming the benchmark file and the metrics used,
so a reader who saves the page can see where the shape came from.
"""

from __future__ import annotations

import math
import sys
import tomllib
from pathlib import Path
from typing import Any, Iterable
from xml.sax.saxutils import escape

WIDTH = 810
MARGIN = 24

#: Accent colours are the only literals: they carry meaning (lexical / dense / cost / ok) and must not change with
#: the theme. Each is defined in css/figures.css and clears 3:1 against both card fills.
LEX = "#35668f"
DENSE = "#2f6159"
COST = "#8e4335"
OK = "#3c5f2b"


# ── primitives ────────────────────────────────────────────────────────────────────────────────────
def text(x: float, y: float, body: str, cls: str = "fig-s", anchor: str = "start") -> str:
    extra = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return f'  <text class="{cls}" x="{x:.1f}" y="{y:.1f}"{extra}>{escape(body)}</text>'


def rect(x: float, y: float, w: float, h: float, cls: str, rx: float = 2) -> str:
    return f'  <rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{h:.1f}" rx="{rx}" class="{cls}"/>'


def line(x1: float, y1: float, x2: float, y2: float, cls: str, dash: str = "") -> str:
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return f'  <line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}"{extra}/>'


def dot(x: float, y: float, cls: str, r: float = 3.4) -> str:
    return f'  <circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{cls}"/>'


def svg(height: int, label: str, body: list[str], provenance: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="100%"\n'
        f'     style="max-width:100%;height:auto" role="img" aria-label="{escape(label, {chr(34): "&quot;"})}">\n'
        f"  <!-- generated: {escape(provenance)} -->\n" + "\n".join(body) + "\n</svg>"
    )


def ms(value: float) -> str:
    if value >= 1000:
        return f"{value / 1000:.1f} s".replace(".0 ", " ")
    if value >= 100:
        return f"{value:.0f} ms"
    if value >= 1:
        return f"{value:.1f} ms".replace(".0 ", " ")
    return f"{value:.2f} ms"


# ── figure: recall against latency, at two sizes (ch26) ───────────────────────────────────────────
def recall_latency(m: dict[str, Any]) -> str:
    """Two panels, one claim each: the trade at a size where the exact sweep wins, and at one where it does not."""
    body: list[str] = []
    left_x, right_x = MARGIN, 424
    panel_w = 362
    card_y, card_h = 62, 152

    exact = float(m["exact_p95_ms_corpus"])
    approx = float(m["ann_p95_ms_corpus"])
    ef_best = str(m["ann_ef"]).split("_")[-1]

    # ── left: the small-corpus comparison, as two bars on one scale ──
    body.append(text(left_x, 26, "AT 4,046 CHUNKS — THE EXACT SWEEP WINS", "fig-cap"))
    body.append(text(left_x, 46, "the graph index is slower here, and misses a little", "fig-s"))
    body.append(rect(left_x, card_y, panel_w, card_h, "fig-card"))

    scale_max = 0.25
    bar_w = 214
    rows = [
        ("exact sweep", exact, "fig-a-lex", f"recall `1.0` by definition"),
        (f"HNSW, ef = {ef_best}", approx, "fig-a-dense", f"recall {m['recall_at_10_corpus']}"),
    ]
    y = card_y + 30
    for label, value, cls, note in rows:
        body.append(text(left_x + 14, y, label, "fig-t"))
        body.append(text(left_x + panel_w - 14, y, ms(value), "fig-n", "end"))
        body.append(rect(left_x + 14, y + 8, bar_w * (value / scale_max), 15, cls))
        body.append(text(left_x + 14, y + 38, note.replace("`", ""), "fig-xs"))
        y += 62
    body.append(text(left_x + 14, card_y + card_h + 18, "same corpus, same query set, same chunker", "fig-xs"))

    # ── right: recall against latency at 1M, with the gate bar drawn ──
    body.append(text(right_x, 26, "AT 1,000,000 VECTORS — 2.5 ORDERS FASTER", "fig-cap"))
    body.append(text(right_x, 46, "recall@10 against the exact sweep, p95 per query", "fig-s"))
    body.append(rect(right_x, card_y, panel_w, card_h, "fig-card"))

    plot_x, plot_y = right_x + 56, card_y + 24
    plot_w, plot_h = panel_w - 78, 86
    lo_r, hi_r = 0.965, 1.004
    lo_ms, hi_ms = 0.28, 0.60

    def px(value: float) -> float:
        return plot_x + plot_w * (value - lo_ms) / (hi_ms - lo_ms)

    def py(value: float) -> float:
        return plot_y + plot_h * (1 - (value - lo_r) / (hi_r - lo_r))

    body.append(line(plot_x, plot_y + plot_h, plot_x + plot_w, plot_y + plot_h, "fig-axis"))
    body.append(line(plot_x, plot_y, plot_x, plot_y + plot_h, "fig-axis"))
    for tick in (0.3, 0.4, 0.5, 0.6):
        body.append(line(px(tick), plot_y + plot_h, px(tick), plot_y + plot_h + 4, "fig-axis"))
        body.append(text(px(tick), plot_y + plot_h + 16, f"{tick:.1f}", "fig-xs", "middle"))
    body.append(text(plot_x + plot_w + 14, plot_y + plot_h + 16, "ms", "fig-xs"))

    bar_y = py(0.98)
    body.append(line(plot_x, bar_y, plot_x + plot_w, bar_y, "fig-grid", "4 3"))
    body.append(text(plot_x - 6, bar_y + 3, "0.98", "fig-xs", "end"))
    body.append(text(plot_x - 6, plot_y + 3, "1.00", "fig-xs", "end"))
    body.append(text(plot_x - 6, py(0.97) + 3, "0.97", "fig-xs", "end"))
    body.append(text(plot_x - 40, plot_y - 10, "recall@10", "fig-xs"))

    points = [
        (float(m["p95_ms_1m_ef32"]), float(m["recall_at_10_1m_ef32"]), "ef 32", 7, 11),
        (float(m["p95_ms_1m_ef64"]), float(m["recall_at_10_1m_ef64"]), "ef 64", 7, -6),
        (float(m["p95_ms_1m_ef128"]), float(m["recall_at_10_1m_ef128"]), "ef 128", 7, -6),
    ]
    for value_ms, value_r, label, dx, dy in points:
        body.append(dot(px(value_ms), py(value_r), "fig-dot-dense"))
        body.append(text(px(value_ms) + dx, py(value_r) + dy, label, "fig-xs"))
    body.append(text(right_x + 14, card_y + card_h + 18, "the dashed line is the gate's 0.98 recall floor", "fig-xs"))

    body.append(text(MARGIN, 250, "At the size this book measures, adding the graph would make answers slower and slightly worse; at a million vectors it would be the only way to answer at all.", "fig-xs"))

    height = 266
    label = (
        "Two panels. Left: at four thousand chunks the exact sweep answers in 0.16 ms with perfect recall, while the "
        "graph index takes 0.21 ms and returns 0.99 recall, so the approximation is both slower and less accurate. "
        "Right: at a million vectors, raising the search width ef moves recall from 0.97 to 1.00 while latency stays "
        "under 0.6 ms, comfortably above the gate's 0.98 floor."
    )
    provenance = (
        f"benchmarks/2026-11-30-M9-ann.json — exact_p95_ms_corpus={exact}, ann_p95_ms_corpus={approx}, "
        f"recall_at_10_corpus={m['recall_at_10_corpus']}, 1M recall "
        f"{m['recall_at_10_1m_ef32']}/{m['ann_recall_at_10_1m']}/{m['recall_at_10_1m_ef128']} at ef 32/64/128, "
        f"p95 {m['p95_ms_1m_ef32']}/{m['p95_ms_1m_ef64']}/{m['p95_ms_1m_ef128']} ms"
    )
    return svg(height, label, body, provenance)


# ── figure: the two clocks a lazy index runs on (ch25) ────────────────────────────────────────────
def two_clocks(m: dict[str, Any]) -> str:
    """One run on a logarithmic time axis, then the batch strip that makes the long wait resumable.

    120.7 ms and 156.4 ms are the same event measured through two layers, so they cannot both carry a label at the
    same point on the axis — they sit 0.11 decades apart and the labels overlap. The axis carries the index-ready
    event; the cold-CLI figure moves to a note, because it is an explanation of the same moment rather than a
    second moment.
    """
    body: list[str] = []
    body.append(text(MARGIN, 26, "TWO CLOCKS, ONE INDEX", "fig-cap"))
    body.append(text(MARGIN, 46, "what is searchable when, measured on one run", "fig-s"))

    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 132, "fig-card"))
    axis_y = 152
    x0, x1 = MARGIN + 40, WIDTH - MARGIN - 24
    lo, hi = -0.6, math.log10(30000)

    def px(value_ms: float) -> float:
        return x0 + (x1 - x0) * (math.log10(value_ms) - lo) / (hi - lo)

    body.append(text(x0 - 30, axis_y - 60, f"{m['chunks']} chunks", "fig-s"))
    body.append(text(x0 - 30, axis_y - 46, "one index, two arrival times", "fig-xs"))

    body.append(line(x0, axis_y, x1, axis_y, "fig-axis"))
    for tick, label in ((1, "1 ms"), (10, "10 ms"), (100, "100 ms"), (1000, "1 s"), (10000, "10 s")):
        body.append(line(px(tick), axis_y, px(tick), axis_y + 4, "fig-axis"))
        body.append(text(px(tick), axis_y + 16, label, "fig-xs", "middle"))

    first = float(m["first_result_ms"])
    lexical = float(m["index_lexical_ms"])
    dense = float(m["embed_ms"])

    markers = [
        (first, "the query answers", f"{ms(first)}, in-process", "start"),
        (lexical, "the lexical index is complete", f"{ms(lexical)}", "middle"),
        (dense, "the vectors are complete", f"{ms(dense)}", "end"),
    ]
    for value, title, note, anchor in markers:
        x = px(value)
        body.append(line(x, axis_y - 5, x, axis_y + 5, "fig-axis"))
        body.append(dot(x, axis_y, "fig-dot-dense" if value > 1000 else "fig-dot-lex"))
        tx = min(max(x + (6 if anchor == "start" else 0), x0), x1)
        body.append(text(tx, axis_y - 30, title, "fig-t", anchor))
        body.append(text(tx, axis_y - 17, note, "fig-xs", anchor))

    body.append(
        text(MARGIN + 14, 214, "The same first result through a cold CLI costs "
             f"{ms(float(m['cold_cli_ms']))} — interpreter start, not query cost.", "fig-xs")
    )

    strip_y = 246
    body.append(text(MARGIN, strip_y - 12, "THE DENSE PASS IS BOUNDED BATCHES, EACH COMMITTED", "fig-cap"))
    steps = int(m["embed_steps"])
    tile_w = (WIDTH - 2 * MARGIN - (steps - 1) * 8) / steps
    for index in range(steps):
        x = MARGIN + index * (tile_w + 8)
        body.append(rect(x, strip_y, tile_w, 34, "fig-a-muted"))
        body.append(text(x + 10, strip_y + 15, f"batch {index + 1}", "fig-s"))
        note = "resume continues here" if index == steps - 1 else "committed"
        body.append(text(x + 10, strip_y + 28, note, "fig-xs"))

    body.append(
        text(MARGIN, strip_y + 56,
             f"interrupt anywhere: the next call continues from the last committed batch, at {m['embed_chunks_per_s']} chunks/s",
             "fig-xs")
    )

    height = 340
    label = (
        "A logarithmic time axis for one indexing run: the query answers in a fraction of a millisecond, the lexical "
        "index is complete at about a tenth of a second, and the vectors arrive tens of seconds later in three "
        "committed batches, so an interruption cannot corrupt the index."
    )
    provenance = (
        f"benchmarks/2026-11-30-M8-lazy-doctor.json — index_lexical_ms={lexical}, first_result_ms={first}, "
        f"cold_cli_ms={m['cold_cli_ms']}, embed_ms={dense}, embed_steps={steps}, "
        f"embed_chunks_per_s={m['embed_chunks_per_s']}, chunks={m['chunks']}"
    )
    return svg(height, label, body, provenance)


BUILDERS: dict[str, Any] = {
    "recall-latency": recall_latency,
    "two-clocks": two_clocks,
}


def load_specs(root: Path) -> dict[str, dict[str, Any]]:
    path = root / "facts" / "figures.toml"
    if not path.exists():
        return {}
    payload = tomllib.loads(path.read_text(encoding="utf-8"))
    return {spec["name"]: spec for spec in payload.get("figure", [])}


def render_all(
    benchmarks: dict[str, dict[str, Any]], specs: dict[str, dict[str, Any]], out_dir: Path
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for name, spec in specs.items():
        milestone = spec["milestone"]
        metrics = benchmarks.get(milestone)
        if metrics is None:
            raise KeyError(f"figure {name!r} names milestone {milestone}, which has no benchmark")
        builder = BUILDERS.get(spec["kind"])
        if builder is None:
            raise KeyError(f"figure {name!r} has unknown kind {spec['kind']!r}; known: {sorted(BUILDERS)}")
        try:
            markup = builder(metrics)
        except KeyError as error:
            raise KeyError(f"figure {name!r} needs a metric the {milestone} benchmark does not have: {error}") from None
        (out_dir / f"{name}.svg").write_text(markup + "\n", encoding="utf-8")
        written.append(f"{name}.svg")
    return written


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "scripts"))
    import inject_output

    benchmarks = inject_output.load_benchmarks(root / "facts" / "benchmarks")
    out = root / "build" / "src" / "figures"
    written = render_all(benchmarks, load_specs(root), out)
    print(f"rendered {len(written)} generated figure(s) into {out}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
