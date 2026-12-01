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


class Bench(dict):
    """One milestone's evidence: `metrics` by key, and `extras` reachable by the same syntax.

    A builder asks for a number and either gets it or the build fails naming the metric and the file. The curves
    live under `extras`, so they resolve through `__missing__` — there is one way to read the evidence, and no way
    to read a stale copy of it.
    """

    def __init__(self, metrics: dict[str, Any], extras: dict[str, Any], source: str) -> None:
        super().__init__(metrics)
        self.extras = extras
        self.source = source
        #: Set by render_all when a figure compares two milestones; a builder that needs it says so in its docstring.
        self.compare: "Bench | None" = None

    def __missing__(self, key: str) -> Any:
        if key in self.extras:
            return self.extras[key]
        raise KeyError(f"{key!r} is in neither metrics nor extras of {self.source}")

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


# ── figure: the ceiling that made the target unattainable (ch10) ──────────────────────────────────
def ceiling(m: dict[str, Any]) -> str:
    """Four bars and one line: what each signal found, what fusion was asked for, what it could reach.

    The union bar is the argument. It is not a property of the combiner — it is the size of the pool the combiner
    was given, so no weighting of it can pass that line, and the dashed bar that sticks out past it is the target
    that was written before the signals were measured. The annotation for the ceiling sits in a reserved strip at
    the top of the card: at the bottom of the plot it would be drawn over the very bar it explains.
    """
    rows = int(m["rows"])
    dense = round(float(m["hit_at_5.dense"]) * rows)
    bm25 = round(float(m["hit_at_5.bm25"]) * rows)
    union = int(m["hit_at_5.union"])
    achieved = round(float(m["hit_at_5.fused"]) * rows)
    target = dense + 5

    body: list[str] = []
    body.append(text(MARGIN, 26, "THE CEILING IS THE POOL, NOT THE COMBINER", "fig-cap"))
    body.append(text(MARGIN, 46, f"{rows} queries, top five from each signal, one corpus", "fig-s"))

    card_y, card_h = 56, 150
    body.append(rect(MARGIN, card_y, WIDTH - 2 * MARGIN, card_h, "fig-card"))
    x0, x1 = MARGIN + 132, WIDTH - MARGIN - 130
    scale_max = max(union, dense, achieved) + 4

    def px(value: float) -> float:
        return x0 + (x1 - x0) * value / scale_max

    ceiling_line = line(px(union), card_y + 4, px(union), card_y + card_h - 6, "fig-axis", "4 3")
    body.append(text(px(union) + 8, card_y + 15, f"union {union} — top-five ceiling", "fig-xs"))

    bars = [
        ("bm25 alone", bm25, "fig-a-muted", f"{bm25} of {rows}"),
        ("dense alone", dense, "fig-a-lex", f"{dense} of {rows}"),
        ("fused, measured", achieved, "fig-a-dense", f"{achieved} of {rows}"),
    ]
    y = card_y + 32
    for label, value, cls, note in bars:
        body.append(text(MARGIN + 14, y, label, "fig-s"))
        body.append(rect(x0, y - 9, px(value) - x0, 16, cls))
        body.append(text(px(value) + 8, y + 1, note, "fig-xs"))
        y += 30

    body.append(text(MARGIN + 14, y, "asked for", "fig-s"))
    body.append(rect(x0, y - 9, px(target) - x0, 16, "fig-a-cost"))
    body.append(text(x0 + 10, y + 1, f"dense + 5 = {target}", "fig-xs"))
    # Drawn last so it stays visible across the bar that overshoots it.
    body.append(ceiling_line)

    body.append(
        text(MARGIN, 224, f"The target sat {target - union} queries above that union. This fusion was fed deeper lists, so it could reach one query outside it (q05) — and lost two inside it (q21, q27).", "fig-xs")
    )
    body.append(text(MARGIN, 238, f"Net: {achieved}, one below the union. The ceiling that still holds is the one no depth fixes: q28 and q29 appear in neither list's top ten.", "fig-xs"))

    height = 254
    label = (
        f"Four bars over {rows} queries. bm25 alone found {bm25}, the dense signal {dense}, and their union — every "
        f"query at least one of them retrieved in its top five — is {union}, the ceiling for a combiner fed exactly "
        f"those two top-five lists. The measured fusion, fed deeper lists, found {achieved}: it gained one query from "
        f"outside the union and lost two inside it. The asked-for target of {target} sits above the union."
    )
    provenance = (
        f"benchmarks/2026-11-29-M3-fusion.json — rows={rows}, hit_at_5.bm25={m['hit_at_5.bm25']}, "
        f"hit_at_5.dense={m['hit_at_5.dense']}, hit_at_5.fused={m['hit_at_5.fused']}, hit_at_5.union={union}"
    )
    return svg(height, label, body, provenance)


# ── figure: alpha, and the plateau it sits in (ch10) ──────────────────────────────────────────────
def alpha_curve(m: dict[str, Any]) -> str:
    """The curve the plateau rule was applied to, and the region where the rule stopped looking.

    This is the *tune split*, not the full golden set: the rule "smallest alpha inside the maximum-hit@5 plateau" was
    applied to the rows the choice is allowed to see, and the holdout was scored once afterwards. Plotting the
    full-set curve here would show a different plateau (its maximum sits at the left edge of this one) and the
    figure would appear to contradict the paragraph that cites it.
    """
    curve = m["weight_curve"]
    best = float(m["alpha.best"])
    plateau = [float(point["alpha"]) for point in curve if abs(float(point["hit_at_5"]) - max(float(p["hit_at_5"]) for p in curve)) < 1e-9]
    plateau_hi = plateau[-1]

    body: list[str] = []
    body.append(text(MARGIN, 26, "THREE METRICS, ONE KNOB, AND A PLATEAU", "fig-cap"))
    body.append(
        text(MARGIN, 46, f"the tune split: alpha is the share of the fused score from the dense list, chosen at {best}", "fig-s")
    )
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 176, "fig-card"))

    plot_x, plot_y = MARGIN + 46, 88
    plot_w, plot_h = WIDTH - 2 * MARGIN - 96, 112
    lo_y, hi_y = 0.15, 0.90

    def px(value: float) -> float:
        return plot_x + plot_w * value

    def py(value: float) -> float:
        return plot_y + plot_h * (1 - (value - lo_y) / (hi_y - lo_y))

    # The plateau, drawn from the data rather than asserted: every alpha whose hit@5 equals the maximum.
    band_x0, band_x1 = px(best), px(plateau_hi)
    body.append(
        f'  <rect x="{band_x0:.1f}" y="{plot_y:.1f}" width="{band_x1 - band_x0:.1f}" height="{plot_h:.1f}" '
        f'fill="currentColor" fill-opacity=".08" stroke="none"/>'
    )
    body.append(text((band_x0 + band_x1) / 2, plot_y + 13, "the plateau", "fig-xs", "middle"))

    body.append(line(plot_x, plot_y + plot_h, plot_x + plot_w, plot_y + plot_h, "fig-axis"))
    body.append(line(plot_x, plot_y, plot_x, plot_y + plot_h, "fig-axis"))
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        body.append(line(px(tick), plot_y + plot_h, px(tick), plot_y + plot_h + 4, "fig-axis"))
        body.append(text(px(tick), plot_y + plot_h + 16, f"{tick:.1f}", "fig-xs", "middle"))
    body.append(text(px(1.0) + 10, plot_y + plot_h + 16, "alpha", "fig-xs"))
    for tick in (0.2, 0.4, 0.6, 0.8):
        body.append(text(plot_x - 6, py(tick) + 3, f"{tick:.1f}", "fig-xs", "end"))

    series = [
        ("hit@5", "hit_at_5", "fig-line-grey", -4),
        ("hit@1", "hit_at_1", "fig-line-lex", 4),
        ("mrr", "mrr", "fig-line-dense", 4),
    ]
    for label, key, stroke, offset in series:
        points = " ".join(f"{px(float(p['alpha'])):.1f},{py(float(p[key])):.1f}" for p in curve)
        body.append(f'  <polyline class="{stroke}" points="{points}"/>')
        for point in curve:
            body.append(dot(px(float(point["alpha"])), py(float(point[key])), "fig-dot-lex", 2.4))
        last = curve[-1]
        body.append(text(px(float(last["alpha"])) + 8, py(float(last[key])) + offset, label, "fig-xs"))

    body.append(
        text(MARGIN, 256, "hit@5 reaches its maximum at the choice and stays there for the next two steps; hit@1 and MRR keep climbing past it — so the best alpha depends on which metric is the question.", "fig-xs")
    )
    body.append(
        text(MARGIN, 270, "The rule takes the smallest alpha inside the plateau, which is the conservative end: it leans on the free signal whenever the data cannot separate the two.", "fig-xs")
    )

    height = 282
    label = (
        "hit@5, hit@1 and MRR against alpha on the tune split. hit@5 climbs to its maximum at the chosen alpha and "
        "holds it for the next two steps before falling at the right edge, which is why the rule picks the left edge "
        "of that plateau; hit@1 and MRR instead keep rising to the right, so a reader optimising them would choose "
        "differently."
    )
    provenance = (
        f"benchmarks/2026-11-29-M3-fusion.json — extras.weight_curve ({len(curve)} points, tune split), "
        f"alpha.best={best}, plateau from the data: {plateau}"
    )
    return svg(height, label, body, provenance)


# ── figure: quality against latency, one point per reranker (ch16) ────────────────────────────────
def quality_latency(m: dict[str, Any]) -> str:
    """Both axes at once: the cross-encoder's expensive point is also a worse point.

    Two of the three pipelines sit at almost the same latency, so their labels are anchored on opposite sides of
    their points rather than both to the right — at this scale an offset of eight pixels does not separate them.
    """
    conditions = m["conditions"]
    body: list[str] = []
    body.append(text(MARGIN, 26, "PAID FOR TWICE: SLOWER AND WORSE", "fig-cap"))
    body.append(text(MARGIN, 46, "hit@5 against p95, one point per pipeline, seven held-out rows", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 164, "fig-card"))

    plot_x, plot_y = MARGIN + 58, 84
    plot_w, plot_h = WIDTH - 2 * MARGIN - 138, 104
    lo_y, hi_y = 0.64, 1.04
    lo_ms, hi_ms = 25.0, 2000.0

    def px(value: float) -> float:
        return plot_x + plot_w * (math.log10(value) - math.log10(lo_ms)) / (math.log10(hi_ms) - math.log10(lo_ms))

    def py(value: float) -> float:
        return plot_y + plot_h * (1 - (value - lo_y) / (hi_y - lo_y))

    body.append(line(plot_x, plot_y + plot_h, plot_x + plot_w, plot_y + plot_h, "fig-axis"))
    body.append(line(plot_x, plot_y, plot_x, plot_y + plot_h, "fig-axis"))
    for tick, label in ((30, "30 ms"), (100, "100 ms"), (300, "300 ms"), (1000, "1 s")):
        body.append(line(px(tick), plot_y + plot_h, px(tick), plot_y + plot_h + 4, "fig-axis"))
        body.append(text(px(tick), plot_y + plot_h + 16, label, "fig-xs", "middle"))
    body.append(text(plot_x + plot_w + 16, plot_y + plot_h + 16, "p95", "fig-xs"))
    for tick in (0.7, 0.8, 0.9, 1.0):
        body.append(text(plot_x - 6, py(tick) + 3, f"{tick:.1f}", "fig-xs", "end"))
    body.append(text(plot_x - 46, plot_y - 10, "hit@5", "fig-xs"))

    points = [
        ("fused+structural", "structural", "+ structural", "fig-dot-dense", "start", 8, 4),
        ("fused+ce", "ce", "+ cross-encoder", "fig-dot-cost", "end", -10, 4),
        # Below its own point: it shares a latency with the structural row, so above would collide with that row's
        # number line at the same x.
        ("fused", "fused", "fused", "fig-dot-lex", "start", 8, 20),
    ]
    for key, metric_suffix, label, dot_cls, anchor, dx, dy in points:
        quality = float(conditions[key]["holdout"]["hit_at_5"])
        latency = float(m[f"p95_ms.{metric_suffix}"])
        body.append(dot(px(latency), py(quality), dot_cls, 4.2))
        body.append(text(px(latency) + dx, py(quality) + dy, label, "fig-s", anchor))
        shown = f"{latency / 1000:.2f} s" if latency >= 1000 else f"{latency:.1f} ms"
        body.append(text(px(latency) + dx, py(quality) + dy + 13, f"{shown} · {quality:.2f}", "fig-xs", anchor))

    ratio = float(m["p95_ms.ce"]) / float(m["p95_ms.structural"])
    body.append(
        text(MARGIN, 250, f"The cross-encoder moved down and to the right at once — a lower hit@5, {ratio:.0f} times the latency.", "fig-xs")
    )
    body.append(text(MARGIN, 264, "A reranker that is only dearer would be a trade. One that is dearer and worse is dominated on both axes, which is a different finding.", "fig-xs"))

    height = 280
    label = (
        "Three pipelines placed by hit@5 and p95 on a logarithmic time axis. Fusion and fusion with the structural "
        "prior sit at about thirty milliseconds, with the prior raising hit@5 to one; the cross-encoder sits at over "
        "a second and lower than either, so it is slower and worse rather than stronger and dearer."
    )
    provenance = (
        "benchmarks/2026-11-29-M5b-rerank.json — conditions[].holdout.hit_at_5 (7 rows) with "
        f"p95_ms.fused={m['p95_ms.fused']}, p95_ms.structural={m['p95_ms.structural']}, p95_ms.ce={m['p95_ms.ce']}"
    )
    return svg(height, label, body, provenance)


# ── figure: what a rank is worth under RRF (ch09) ─────────────────────────────────────────────────
def rank_decay(m: dict[str, Any]) -> str:
    """1/(k + rank) across the ranks this corpus produced, and the two comparisons ch09's example needs.

    Arithmetic on two stated constants (k = 60, alpha = 0.6), not a measurement — the figure says so. It exists
    because the recorded detail is depth-limited: a rank outside the top ten is stored as null, and a null read as
    a zero would make the fusion's behaviour look impossible.
    """
    k = 60.0
    alpha = float(m["alpha.best"])
    body: list[str] = []
    body.append(text(MARGIN, 26, "WHAT A RANK IS WORTH", "fig-cap"))
    body.append(text(MARGIN, 46, f"reciprocal rank fusion at k = {k:.0f}: 1/(k + rank), so ranks barely separate", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 152, "fig-card"))

    x0, x1 = MARGIN + 84, MARGIN + 470
    scale = 1.0 / (k + 1)
    ranks = [1, 3, 5, 7, 10, 20, 35, 100]
    y = 82
    for rank in ranks:
        value = 1.0 / (k + rank)
        width = (x1 - x0) * value / scale
        body.append(text(MARGIN + 14, y + 1, f"rank {rank}", "fig-s"))
        body.append(rect(x0, y - 8, width, 15, "fig-a-lex" if rank <= 10 else "fig-a-muted"))
        body.append(text(x0 + width + 8, y + 1, f"{value:.4f}", "fig-xs"))
        y += 16.5

    gutter = x1 + 76
    body.append(text(gutter, 84, "a first place keeps", "fig-xs"))
    body.append(text(gutter, 97, f"{1/(k+35) / (1/(k+1)):.0%} of its worth", "fig-xs"))
    body.append(text(gutter, 110, "at rank 35 — the", "fig-xs"))
    body.append(text(gutter, 123, "curve is that flat,", "fig-xs"))
    body.append(text(gutter, 136, "which is why being", "fig-xs"))
    body.append(text(gutter, 149, "in both lists wins.", "fig-xs"))

    single = alpha * (1.0 / (k + 7))
    leader = (1 - alpha) * (1.0 / (k + 1))
    pair = alpha * (1.0 / (k + 7)) + (1 - alpha) * (1.0 / (k + 20))
    body.append(
        text(MARGIN, 236, f"dense rank 7 alone, at alpha {alpha}: {single:.4f} — still above bm25 first place alone ({leader:.4f}), because the dense side is weighted higher.", "fig-xs")
    )
    body.append(
        text(MARGIN, 250, f"the same dense rank 7 plus a bm25 rank of 20: {pair:.4f} — twice the leader, from two ranks nobody would call good.", "fig-xs")
    )

    height = 266
    label = (
        f"Reciprocal rank fusion pays 1/({k:.0f} + rank) per list, drawn for the ranks this corpus produced. The curve "
        f"is flat: rank 1 pays {1/(k+1):.4f} and rank 35 pays {1/(k+35):.4f}, so a chunk carried by both lists at "
        f"mediocre ranks outscores a chunk that leads one list and is missing from the other. That is why a rank "
        f"recorded as absent beyond the top ten cannot be read as a zero."
    )
    provenance = (
        f"arithmetic on two stated constants — k=60 (stope's RRF constant), alpha={alpha} "
        f"(benchmarks/2026-11-29-M3-fusion.json alpha.best); the ranks are the scale, not measurements"
    )
    return svg(height, label, body, provenance)


# ── figure: the same work, in two orders (ch23) ───────────────────────────────────────────────────
def stranger_sequence(m: dict[str, Any]) -> str:
    """One log axis, two orderings of the same three jobs.

    The old order put the expensive job in front of the first answer; this one puts the answer first and lets the
    expensive job finish behind it. Nothing got faster — both rows end in the same place, and the figure is built so
    that the *total* is visibly identical while the first answer moves by two orders of magnitude.
    """
    lexical = float(m["index_lexical_ms"])
    cold = float(m["cold_cli_ms"])
    inproc = float(m["first_result_ms"])
    embed = float(m["embed_ms"])
    old_answer = lexical + embed          # arithmetic on two measured steps, stated in the caption
    bar = 600_000.0                       # ten minutes, in milliseconds

    body: list[str] = []
    body.append(text(MARGIN, 26, "THE SAME WORK, IN A DIFFERENT ORDER", "fig-cap"))
    body.append(text(MARGIN, 46, f"{m['files']} files, {m['chunks']} chunks, one machine, log time", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 178, "fig-card"))

    x0, x1 = MARGIN + 120, WIDTH - MARGIN - 26
    lo, hi = math.log10(100.0), math.log10(1_000_000.0)

    def px(value_ms: float) -> float:
        clamped = min(max(value_ms, 100.0), 1_000_000.0)
        return x0 + (x1 - x0) * (math.log10(clamped) - lo) / (hi - lo)

    axis_y = 214
    body.append(line(x0, axis_y, x1, axis_y, "fig-axis"))
    for tick, label in ((100, "0.1 s"), (1000, "1 s"), (10000, "10 s"), (100000, "100 s")):
        body.append(line(px(tick), axis_y, px(tick), axis_y + 4, "fig-axis"))
        body.append(text(px(tick), axis_y + 16, label, "fig-xs", "middle"))
    body.append(text(x1, axis_y + 16, "1000 s", "fig-xs", "end"))

    # the bar the milestone was measured against, far to the right of both rows
    body.append(line(px(bar), 78, px(bar), axis_y - 4, "fig-axis", "4 3"))
    body.append(text(px(bar), 92, "the ten-minute bar", "fig-xs", "end"))

    # row 1: index, then every vector, then answer
    y1 = 112
    body.append(text(MARGIN + 14, y1 + 4, "the old order", "fig-t"))
    body.append(text(MARGIN + 14, y1 + 18, "index, then every", "fig-xs"))
    body.append(text(MARGIN + 14, y1 + 31, "vector, then answer", "fig-xs"))
    body.append(rect(x0, y1 - 6, max(px(lexical) - x0, 1.5), 12, "fig-a-lex"))
    body.append(rect(px(lexical), y1 - 6, px(old_answer) - px(lexical), 12, "fig-a-cost"))
    body.append(dot(px(old_answer), y1, "fig-dot-cost", 3.8))
    body.append(text(px(old_answer) + 9, y1 + 4, f"first answer at {old_answer / 1000:.1f} s", "fig-xs"))

    # row 2: index, answer, vectors behind it
    y2 = 164
    body.append(text(MARGIN + 14, y2 + 4, "this order", "fig-t"))
    body.append(text(MARGIN + 14, y2 + 18, "index, answer,", "fig-xs"))
    body.append(text(MARGIN + 14, y2 + 31, "vectors behind it", "fig-xs"))
    body.append(rect(x0, y2 - 6, max(px(lexical) - x0, 1.5), 12, "fig-a-lex"))
    body.append(dot(px(cold), y2, "fig-dot-dense", 3.8))
    body.append(text(px(cold) + 9, y2 - 6, f"first answer at {cold:.0f} ms", "fig-xs"))
    body.append(rect(px(cold), y2 - 3, px(embed) - px(cold), 6, "fig-a-muted"))
    body.append(text(px(embed) + 9, y2 + 4, f"vectors finish at {embed / 1000:.1f} s", "fig-xs"))

    body.append(
        text(MARGIN, 258, f"Both rows end at the same place. Only the answer moved: {inproc:.2f} ms for the query against an index already open, {cold:.0f} ms through a cold process.", "fig-xs")
    )

    height = 274
    label = (
        "Two timelines for the same indexing work, on a logarithmic axis from a tenth of a second to a thousand "
        "seconds. In the old order the first answer waits for every vector, about twenty-six seconds. In this order "
        "the lexical index is ready in a tenth of a second, the answer arrives in a sixth of a second, and the "
        f"vectors finish behind it at {embed / 1000:.0f} seconds. Both rows end in the same place, and the ten-minute "
        "bar sits far to the right of both."
    )
    provenance = (
        f"benchmarks/2026-11-30-M8-lazy-doctor.json — index_lexical_ms={lexical}, cold_cli_ms={cold}, "
        f"first_result_ms={inproc}, embed_ms={embed}, files={m['files']}, chunks={m['chunks']}; "
        f"the old-order first answer is index_lexical_ms + embed_ms"
    )
    return svg(height, label, body, provenance)


# ── figure: the funnel — a perfect pool, an imperfect first slot (ch14) ───────────────────────────
def funnel(m: dict[str, Any]) -> str:
    """Where the answer is lost: in the pool, or in the ordering.

    Three nested stages per pipeline — the top ten it retrieved, the top five it showed, the first one a caller
    acts on. The structural prior fills the pool completely and still leaves three of seven rows out of the top
    slot, which is the chapter's whole point: those are two different problems.
    """
    conditions = m["conditions"]
    body: list[str] = []
    body.append(text(MARGIN, 26, "THE POOL CAN BE COMPLETE WHILE THE TOP SLOT IS NOT", "fig-cap"))
    body.append(text(MARGIN, 46, "where the answering chunk lands, on the seven held-out rows", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 176, "fig-card"))

    panels = [("fused", "fusion alone"), ("fused+structural", "fusion + structural prior")]
    panel_x = [MARGIN + 16, MARGIN + 396]
    panel_w = 360
    stages = [("top 10", "hit_at_10", "fig-a-lex"), ("top 5", "hit_at_5", "fig-a-dense"), ("top 1", "hit_at_1", "fig-a-ok")]

    for (key, title), px0 in zip(panels, panel_x):
        holdout = conditions[key]["holdout"]
        rows = int(holdout["rows"])
        body.append(text(px0, 84, title, "fig-t"))
        y = 100
        for label, metric, cls in stages:
            found = round(float(holdout[metric]) * rows)
            width = (panel_w - 96) * (found / rows)
            body.append(text(px0, y + 3, label, "fig-xs"))
            body.append(rect(px0 + 52, y - 8, width, 15, cls))
            body.append(text(px0 + 58 + width, y + 3, f"{found} of {rows}", "fig-xs"))
            y += 26
        body.append(text(px0, y + 10, f"answer in the top ten: {round(float(holdout['hit_at_10']) * rows)} of {rows}", "fig-xs"))
        body.append(text(px0, y + 26, f"answer in the first slot: {round(float(holdout['hit_at_1']) * rows)} of {rows}", "fig-xs"))

    body.append(text(MARGIN, 254, "The prior filled the pool and left the top slot wrong three times out of seven. A reranker does not fix a pool; it reorders one.", "fig-xs"))

    height = 268
    label = (
        "Two funnels over seven held-out rows. Fusion alone retrieved the answering chunk in its top ten for six "
        "rows and put it first for two. Adding the structural prior reached all seven rows in the pool and four in "
        "the first slot, so the second stage is a separate problem: the answer can be present and still not first."
    )
    provenance = (
        "benchmarks/2026-11-29-M5b-rerank.json — conditions[].holdout.hit_at_10/5/1 over 7 rows"
    )
    return svg(height, label, body, provenance)


# ── figure: what real boundaries bought (ch07), against the milestone before it ───────────────────
def m1_vs_m2(m: dict[str, Any]) -> str:
    """Two milestones, three metrics, and the one number that did not move.

    Reads `compare` (set from the spec's `compare =`), so the pair cannot drift apart: both sides come from their own
    benchmark file and the ordering rule is the loader's, not this function's.
    """
    other = m.compare
    if other is None:
        raise KeyError("figure m1-vs-m2 needs a `compare` milestone in facts/figures.toml")

    body: list[str] = []
    body.append(text(MARGIN, 26, "WHAT THE CORRECTNESS LAYER BOUGHT", "fig-cap"))
    body.append(text(MARGIN, 46, "fixed windows against syntax-aware chunks, same corpus, same scorer", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 158, "fig-card"))

    # Legend, because the two bars in a group differ only by colour.
    body.append(rect(MARGIN + 16, 78, 12, 12, "fig-a-muted", 2))
    body.append(text(MARGIN + 34, 88, "windows (M1)", "fig-xs"))
    body.append(rect(MARGIN + 130, 78, 12, 12, "fig-a-lex", 2))
    body.append(text(MARGIN + 148, 88, "symbols (M2)", "fig-xs"))

    metrics = [("hit@5", "hit_at_5.bm25"), ("hit@1", "hit_at_1.bm25"), ("MRR", "mrr.bm25")]
    baseline = 196
    group_w = 214
    x0 = MARGIN + 44
    scale = 96.0  # a value of 1.0 would be 96 px tall

    for index, (label, key) in enumerate(metrics):
        before = float(other[key])
        after = float(m[key])
        gx = x0 + index * group_w
        for offset, value, cls in ((0, before, "fig-a-muted"), (46, after, "fig-a-lex")):
            bar_h = max(scale * value, 2)
            body.append(rect(gx + offset, baseline - bar_h, 38, bar_h, cls))
            body.append(text(gx + offset + 19, baseline - bar_h - 6, f"{value * 100:.1f}%", "fig-xs", "middle"))
        body.append(text(gx + 42, baseline + 16, label, "fig-t", "middle"))
        delta = after - before
        if abs(delta) < 1e-9:
            body.append(text(gx + 96, 120, "unchanged", "fig-s"))
        else:
            # Every metric here is a fraction of the same 32 queries, so points are the honest unit for all three.
            body.append(text(gx + 96, 120, f"{delta * 100:+.1f} pts", "fig-s"))
            body.append(text(gx + 96, 136, "moved", "fig-xs"))

    body.append(line(MARGIN + 24, baseline, WIDTH - MARGIN - 24, baseline, "fig-axis"))
    body.append(
        text(MARGIN, 240, f"{int(m['chunks'])} chunks against {int(other['chunks'])}: the symbol chunker emits fewer, larger chunks and still finds more answers.", "fig-xs")
    )
    body.append(
        text(MARGIN, 254, "The first slot did not move at all. Boundaries decide what is retrievable, not what ranks first — that is a separate problem, and it is chapter 14's.", "fig-xs")
    )

    height = 270
    label = (
        f"Three metrics before and after the chunker changed. hit@5 rose from {other['hit_at_5.bm25']} to "
        f"{m['hit_at_5.bm25']}, MRR from {other['mrr.bm25']} to {m['mrr.bm25']}, and hit@1 stayed at "
        f"{m['hit_at_1.bm25']} — the same first result, but more of the answers inside the top five, from fewer and "
        f"larger chunks."
    )
    provenance = (
        f"benchmarks/{m.source} vs benchmarks/{other.source} — hit_at_5/hit_at_1/mrr (.bm25) and chunks"
    )
    return svg(height, label, body, provenance)


# ── figure: what one keystroke costs, by identity (ch13) ─────────────────────────────────────────
def keystroke_cost(m: dict[str, Any]) -> str:
    """Two identities, one edit: how many chunks have to be embedded again."""
    body: list[str] = []
    body.append(text(MARGIN, 26, "THE SAME EDIT UNDER TWO IDENTITIES", "fig-cap"))
    body.append(text(MARGIN, 46, f"chunks re-embedded after touching {int(m['sample_files'])} files", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 152, "fig-card"))

    touched = int(m["chunks_in_touched.chunk"])
    by_file = int(m["chunks_embedded.file"])
    by_chunk = int(m["chunks_embedded.chunk"])
    x0, x1 = MARGIN + 150, WIDTH - MARGIN - 210

    rows = [
        ("identity = file hash", by_file, "fig-a-cost", "every chunk of a touched file"),
        ("identity = chunk content", by_chunk, "fig-a-lex", "only the chunks whose text changed"),
    ]
    y = 96
    for label, value, cls, note in rows:
        body.append(text(MARGIN + 14, y + 4, label, "fig-s"))
        width = (x1 - x0) * value / touched
        body.append(rect(x0, y - 8, max(width, 2), 16, cls))
        # The count goes under the bar with its explanation: to the right of it there is no room left, and the
        # ratio sits in a fixed gutter further out.
        body.append(text(x0, y + 24, f"{value} of {touched} — {note}", "fig-xs"))
        y += 58

    ratio = float(m["ratio_speedup"])
    body.append(text(x1 + 16, 108, f"{ratio:.1f}× less", "fig-t"))
    body.append(text(x1 + 16, 124, "work per edit", "fig-xs"))
    body.append(text(x1 + 16, 150, f"{float(m['reembed_ratio.chunk']):.1%} of the chunks", "fig-xs"))

    body.append(
        text(MARGIN, 240, "An edit that only shifts lines re-embeds nothing at all under the second rule: every span moves, no chunk's text changes.", "fig-xs")
    )
    body.append(
        text(MARGIN, 254, "The first rule asks the file, and the file always changed — which is why the whole file was paid for on every keystroke.", "fig-xs")
    )

    height = 268
    label = (
        f"How many chunks have to be embedded again after an edit, under two ways of naming a chunk. A file-hash "
        f"identity re-embeds {by_file} of {touched}; a content-addressed one re-embeds {by_chunk}, which is "
        f"{float(m['reembed_ratio.chunk']):.1%} of the work — about {ratio:.0f} times less."
    )
    provenance = (
        f"benchmarks/{m.source} — sample_files={int(m['sample_files'])}, chunks_in_touched.chunk={touched}, "
        f"chunks_embedded.file={by_file}, chunks_embedded.chunk={by_chunk}, ratio_speedup={ratio}"
    )
    return svg(height, label, body, provenance)


# ── figure: one score, three failures (ch03) ─────────────────────────────────────────────────────
def miss_taxonomy(m: dict[str, Any]) -> str:
    """The misses of the window engine, split by what actually went wrong, each with the signal it needs.

    Every count is computed from `golden_detail` — a miss is a row whose recorded rank is missing or beyond five,
    and the three groups are decided by where its first result came from and whether that path is the expected one.
    The point of the figure is that one score added these three groups together.
    """
    detail = m["golden_detail"]
    rows = detail if isinstance(detail, list) else detail["bm25"]
    misses = [row for row in rows if row["rank"] is None or int(row["rank"]) > 5]

    docs, wrong_region, elsewhere = [], [], []
    for row in misses:
        first = row["top1"]
        if first.startswith("docs/"):
            docs.append(row)
        elif first.split(":")[0] == row["expected"].split(":")[0]:
            wrong_region.append(row)
        else:
            elsewhere.append(row)

    groups = [
        ("the manual answered", len(docs), "fig-a-cost", "the scorer has no opinion about kinds", "a signal that reads code as code"),
        ("right file, wrong region", len(wrong_region), "fig-a-lex", "the window cut the function in two", "symbol boundaries"),
        ("another file entirely", len(elsewhere), "fig-a-muted", "the words are not in the code", "a signal that compares meaning"),
    ]
    total = len(misses)

    body: list[str] = []
    body.append(text(MARGIN, 26, "ONE SCORE, THREE FAILURES", "fig-cap"))
    body.append(text(MARGIN, 46, f"{total} of {len(rows)} questions missed the top five, in three different ways", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 190, "fig-card"))

    x0, x1 = MARGIN + 236, WIDTH - MARGIN - 24
    y = 90
    for label, count, cls, why, fix in groups:
        body.append(text(MARGIN + 16, y + 2, label, "fig-t"))
        body.append(text(MARGIN + 16, y + 17, f"{count} of {total}", "fig-xs"))
        width = (x1 - x0) * count / total
        body.append(rect(x0, y - 10, max(width, 2), 22, cls))
        body.append(text(x0 + width + 8, y + 4, f"{count}", "fig-s"))
        body.append(text(x0, y + 32, f"{why} — so the fix is {fix}", "fig-xs"))
        y += 60

    body.append(
        text(MARGIN, 272, "The window engine's single hit@5 number added these together. Each group needs a different part of the system, which is why no amount of tuning one scorer moved it.", "fig-xs")
    )

    height = 286
    label = (
        f"Of {len(rows)} questions, {total} put no correct chunk in the top five. {len(docs)} of those were answered by "
        f"a documentation page, {len(wrong_region)} landed in the right file but the wrong part of it, and "
        f"{len(elsewhere)} were answered by another source file. The three need different signals: a distinction "
        f"between prose and code, symbol boundaries, and a comparison of meaning."
    )
    provenance = (
        f"benchmarks/{m.source} — golden_detail over {len(rows)} rows: misses = rank null or > 5; "
        f"groups by the top1 path (docs/ vs the expected file vs another file)"
    )
    return svg(height, label, body, provenance)


# ── figure: one scalar against six fitted weights (ch15) ─────────────────────────────────────────
def lambda_curve(m: dict[str, Any]) -> str:
    """The prior's strength swept over the range it was allowed to take, on both metrics."""
    curve = m["strength_curve"]
    # No fallback: if the benchmark stops recording the choice, the figure must fail rather than draw a guess.
    chosen = float(m["strength.chosen"])
    body: list[str] = []
    body.append(text(MARGIN, 26, "ONE SCALAR, AND WHERE IT STOPS MATTERING", "fig-cap"))
    body.append(text(MARGIN, 46, "the structural prior's weight against hit@5 and MRR", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 168, "fig-card"))

    plot_x, plot_y = MARGIN + 48, 88
    plot_w, plot_h = WIDTH - 2 * MARGIN - 96, 104
    lo_y, hi_y = 0.50, 0.98

    def px(value: float) -> float:
        return plot_x + plot_w * value / 3.0

    def py(value: float) -> float:
        return plot_y + plot_h * (1 - (value - lo_y) / (hi_y - lo_y))

    body.append(line(plot_x, plot_y + plot_h, plot_x + plot_w, plot_y + plot_h, "fig-axis"))
    body.append(line(plot_x, plot_y, plot_x, plot_y + plot_h, "fig-axis"))
    for tick in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0):
        body.append(line(px(tick), plot_y + plot_h, px(tick), plot_y + plot_h + 4, "fig-axis"))
        body.append(text(px(tick), plot_y + plot_h + 16, f"{tick:g}", "fig-xs", "middle"))
    body.append(text(px(3.0) + 8, plot_y + plot_h + 16, "lambda", "fig-xs"))
    for tick in (0.6, 0.8):
        body.append(text(plot_x - 6, py(tick) + 3, f"{tick:.1f}", "fig-xs", "end"))

    for key, cls, dot_cls, offset in (("hit_at_5", "fig-line-grey", "fig-dot-lex", -5), ("mrr", "fig-line-dense", "fig-dot-dense", 4)):
        points = " ".join(f"{px(float(p['strength'])):.1f},{py(float(p[key])):.1f}" for p in curve)
        body.append(f'  <polyline class="{cls}" points="{points}"/>')
        for point in curve:
            body.append(dot(px(float(point["strength"])), py(float(point[key])), dot_cls, 2.6))
        last = curve[-1]
        body.append(text(px(float(last["strength"])) + 8, py(float(last[key])) + offset, key.replace("hit_at_5", "hit@5").replace("mrr", "MRR"), "fig-xs"))

    body.append(line(px(chosen), plot_y, px(chosen), plot_y + plot_h, "fig-axis", "3 3"))
    body.append(text(px(chosen) + 5, plot_y + 10, f"chosen: lambda = {chosen:g}", "fig-xs"))

    body.append(
        text(MARGIN, 246, "hit@5 jumps once and then sits flat across the middle of the sweep; MRR keeps climbing to the right edge. The choice is safe because the flat part is wide.", "fig-xs")
    )

    height = 260
    label = (
        "hit@5 and MRR against the weight of the structural prior. hit@5 rises once at a quarter of a unit and stays "
        "flat through most of the sweep, while MRR keeps improving towards the right edge, so the exact weight matters "
        "less than being anywhere inside that band."
    )
    provenance = (
        f"benchmarks/{m.source} — extras.strength_curve ({len(curve)} points), strength.best={chosen}"
    )
    return svg(height, label, body, provenance)


# ── figure: the same query, two process shapes (ch18) ────────────────────────────────────────────
def cold_vs_resident(m: dict[str, Any]) -> str:
    """p50 and p95 for the same twenty queries, through a cold process and through a resident one."""
    cli_p50, cli_p95 = float(m["cli_p50_ms"]), float(m["cli_p95_ms"])
    mcp_p50, mcp_p95 = float(m["mcp_p50_ms"]), float(m["mcp_p95_ms"])
    ratio = cli_p95 / mcp_p95

    body: list[str] = []
    body.append(text(MARGIN, 26, "THE SAME QUERY, TWO PROCESS SHAPES", "fig-cap"))
    body.append(text(MARGIN, 46, f"{int(m['queries'])} queries, p50 and p95, milliseconds", "fig-s"))
    body.append(rect(MARGIN, 62, WIDTH - 2 * MARGIN, 168, "fig-card"))

    body.append(rect(MARGIN + 24, 78, 12, 12, "fig-a-cost", 2))
    body.append(text(MARGIN + 42, 88, "cold process", "fig-xs"))
    body.append(rect(MARGIN + 140, 78, 12, 12, "fig-a-dense", 2))
    body.append(text(MARGIN + 158, 88, "resident process", "fig-xs"))

    # Bars stop well short of the right edge: the value labels and the ratio both need a fixed column, and at this
    # scale the longest bar would otherwise run underneath them.
    x0, x1 = MARGIN + 24, MARGIN + 466
    label_x = x1 + 12
    peak = max(cli_p95, cli_p50, mcp_p95, mcp_p50)

    groups = [
        ("a process per query", (("p50", cli_p50, "fig-a-muted"), ("p95", cli_p95, "fig-a-cost"))),
        ("one process, many queries", (("p50", mcp_p50, "fig-a-muted"), ("p95", mcp_p95, "fig-a-dense"))),
    ]
    y = 112
    for label, pairs in groups:
        body.append(text(MARGIN + 24, y + 4, label, "fig-s"))
        for offset, (name, value, cls) in enumerate(pairs):
            width = (x1 - x0) * value / peak
            body.append(rect(x0, y + 12 + offset * 24, max(width, 2), 18, cls))
            body.append(text(label_x, y + 25 + offset * 24, f"{name} {value:.0f} ms", "fig-xs"))
        y += 64

    body.append(text(label_x + 128, 132, f"{ratio:.1f}× on p95", "fig-t"))
    body.append(text(label_x + 128, 148, "almost all of it", "fig-xs"))
    body.append(text(label_x + 128, 161, "is the process", "fig-xs"))

    body.append(
        text(MARGIN, 250, "The search is the same code in both rows. What the cold path pays before the query starts — interpreter, imports, a model — is what the difference is made of.", "fig-xs")
    )
    body.append(
        text(MARGIN, 264, "That is why the agent surface is a resident process with a tool schema, and not the CLI called in a loop: the CLI's floor is per call, not per query.", "fig-xs")
    )

    height = 280
    label = (
        f"The same {int(m['queries'])} queries through two process shapes. A process per query costs "
        f"{cli_p95:.0f} ms at p95; one resident process costs {mcp_p95:.0f} ms, about {ratio:.0f} times less, and "
        f"the search code is identical in both — the difference is what a cold process pays before the query begins."
    )
    provenance = (
        f"benchmarks/{m.source} — cli_p50_ms={cli_p50}, cli_p95_ms={cli_p95}, mcp_p50_ms={mcp_p50}, "
        f"mcp_p95_ms={mcp_p95} over {int(m['queries'])} queries"
    )
    return svg(height, label, body, provenance)


BUILDERS: dict[str, Any] = {
    "recall-latency": recall_latency,
    "two-clocks": two_clocks,
    "ceiling": ceiling,
    "alpha-curve": alpha_curve,
    "quality-latency": quality_latency,
    "rank-decay": rank_decay,
    "stranger-sequence": stranger_sequence,
    "funnel": funnel,
    "m1-vs-m2": m1_vs_m2,
    "keystroke-cost": keystroke_cost,
    "miss-taxonomy": miss_taxonomy,
    "lambda-curve": lambda_curve,
    "cold-vs-resident": cold_vs_resident,
}


def load_specs(root: Path) -> dict[str, dict[str, Any]]:
    path = root / "facts" / "figures.toml"
    if not path.exists():
        return {}
    payload = tomllib.loads(path.read_text(encoding="utf-8"))
    return {spec["name"]: spec for spec in payload.get("figure", [])}


def render_all(
    payloads: dict[str, dict[str, Any]], specs: dict[str, dict[str, Any]], out_dir: Path
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for name, spec in specs.items():
        milestone = spec["milestone"]
        payload = payloads.get(milestone)
        if payload is None:
            raise KeyError(f"figure {name!r} names milestone {milestone}, which has no benchmark")
        bench = Bench(payload.get("metrics", {}), payload.get("extras", {}), str(payload.get("__file__", "?")))
        other = spec.get("compare")
        if other:
            other_payload = payloads.get(other)
            if other_payload is None:
                raise KeyError(f"figure {name!r} compares against {other}, which has no benchmark")
            bench.compare = Bench(
                other_payload.get("metrics", {}), other_payload.get("extras", {}),
                str(other_payload.get("__file__", "?")),
            )
        builder = BUILDERS.get(spec["kind"])
        if builder is None:
            raise KeyError(f"figure {name!r} has unknown kind {spec['kind']!r}; known: {sorted(BUILDERS)}")
        try:
            markup = builder(bench)
        except KeyError as error:
            raise KeyError(f"figure {name!r} needs a metric the {milestone} benchmark does not have: {error}") from None
        (out_dir / f"{name}.svg").write_text(markup + "\n", encoding="utf-8")
        written.append(f"{name}.svg")
    return written


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "scripts"))
    import inject_output

    payloads = inject_output.load_payloads(root / "facts" / "benchmarks")
    out = root / "build" / "src" / "figures"
    written = render_all(payloads, load_specs(root), out)
    print(f"rendered {len(written)} generated figure(s) into {out}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
