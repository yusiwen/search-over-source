# 26. An approximate index, and the number it costs

Chapter 22 ended with a row that could only be projected: dense retrieval is an exact matmul, so cost is
linear in chunks, and at a million chunks the slope crosses the bar. This chapter is the fix, measured — and
the reason it took a milestone rather than a patch is that it is not a speed-up. It is a trade, and the trade
has a number that has to be printed.

## 26.1 What the trade is

An exact sweep compares the query against every vector: `N x 384` multiply-adds, no loss, no build step. An
approximate index — HNSW here {{cite:hnsw}} — builds a navigable graph and walks a small neighbourhood of it. Query cost
becomes *logarithmic* in `N` instead of linear, at the price of sometimes missing true neighbours.

Everything interesting follows from that "sometimes". At 4,046 chunks the measured difference is:

<!-- facts: corpus-comparison -->

**The approximate index is slower at this size.** That is not a bug and it is not embarrassing — it is the
whole reason the default stayed exact through three milestones. A graph query pays a fixed overhead that a
`1.5`-million-multiply-add matmul does not, and below some tens of thousands of chunks the matmul wins. Anyone
shipping an ANN index as a default at this scale is shipping overhead and calling it optimisation.

At a million vectors the ordering reverses, and it reverses by three orders of magnitude:

<!-- facts: ef-curve -->

<figure class="book-figure">{{#include ../figures/26-recall-latency.svg}}</figure>

*Figure 26.1 — the trade at both sizes: at four thousand chunks the graph index is slower and slightly less
accurate, which is why the default stayed exact; at a million vectors it answers in under half a millisecond with
recall above the gate's bar.*

Against a {{bench:M9#ann_p95_ms_1m}} ms measurement and a 300 ms bar. The row that chapter 22 could only
project as "somewhere between 350 and 550" is now a measurement two and a half orders of magnitude under it,
with the recall cost stated next to it.

## 26.2 Why the gate had to demand two numbers

A latency row alone is trivially satisfiable: return nothing, or return the first ten rows of the table. A
recall row alone is satisfied by the exact sweep. The pair is the only shape that says what an ANN index
actually is — `faster, and here is what it misses` — and the gate requires both, at 1M **and** on the real
corpus, plus a third check that is invisible in either: the golden set, scored both ways. The pairing itself is not our invention: reporting recall@k beside latency is
what ANN-benchmarks made the standard shape for this question {{cite:ann-benchmarks}}.

That third check is the one that decides whether the index may serve queries at all:

```
hit@5  {{bench:M9#hit_at_5_exact}} -> {{bench:M9#hit_at_5_ann}}
MRR    {{bench:M9#mrr_exact}} -> {{bench:M9#mrr_ann}}
```

Identical. Not because the ANN is exact — it misses one and a quarter percent of true neighbours — but because
the misses are not the ones the questions were about. That is the difference between a recall number and a
*product* number, and it is why both are in the benchmark.

## 26.3 The costs nobody puts in the table

Three, all measured, none of them latency:

1. **Build time.** {{bench:M9#ann_build_s}} seconds for a million vectors, against zero for the exact sweep.
   That is a step of its own — `stope ann --build` — not something to do inside a query.
2. **Memory.** A million 384-dimensional `float32` vectors are `1.5` GB before the graph, which adds roughly
   another. The exact sweep needs the same matrix in memory, so the *increment* is the graph, but a tool that
   quietly allocates 3 GB is a tool that gets OOM-killed on a laptop.
3. **A second thing that can be stale.** The sidecar is a file that must match the table it describes. The
   index refuses to load when the vector count disagrees and says so; a graph that has drifted from its table
   answers confidently about chunks that have moved. Chapter 21's lesson about instruments assuming a
   deployment applies here in its purest form: the sidecar is an instrument, and it must check.

## 26.4 Why opt-in, in one number

`find` uses the exact sweep unless you pass `--ann`. The reason is the table at the top of §26.1: on the
corpora this book measured — 1,734 and 4,046 chunks — the ANN is slower *and* less accurate. Defaulting to it
would be a lie in the direction that looks sophisticated.

The threshold is a judgement, not a measurement this project has pinned: somewhere in the tens of thousands of
chunks the graph starts to pay. What the book can say honestly is that the crossover exists, that it is
measurable, and that `doctor` reports the chunk count that decides it.

> An approximate index is not an optimisation. It is a different answer, delivered faster, and the only
> respectable way to ship one is with its recall printed next to its latency.

## 26.5 The one thing to remember

> Before making a structure approximate, measure what the exact version costs at *your* size. Twice in this
> book the answer was "less than the thing you were about to add" — and both times the cheaper structure was
> also the more accurate one.
