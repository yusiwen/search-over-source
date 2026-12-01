# 23. What a stranger's first ten minutes actually cost

The charter has carried one bar for v1.0 since the first day: **a stranger installs this and gets a first
result in under ten minutes.** Not "the engine is fast" — a bar about a sequence: install, point it at a
repository, read an answer. This chapter is that sequence, timed, and the one design decision that turned it
from a lie into a formality.

## 23.1 The sequence

Measured on the development machine, on the `psf/requests` corpus, with the tool installed as a tool rather
than run from a checkout:

<!-- table: mixed — a timeline of one install-to-answer run: the steps are prose and only a few of the times are measurements this book recorded, so it is not a data series -->

| step | measured |
|---|---|
| `uv tool install` (wheel, dependencies cached) | {{bench:M8e#install_s}} s |
| `stope index requests` ({{bench:M8#files}} files, {{bench:M8#chunks}} chunks) | **{{bench:M8#index_lexical_ms}} ms** |
| `stope find "how are redirects followed"`, cold process | **{{bench:M8#cold_cli_ms}} ms** |
| the query itself | {{bench:M8#first_result_ms}} ms |

The install row is the median of three runs with a warm dependency cache, which is what its label says; a cold
cache took {{bench:M8e#install_cold_s}} s on the same machine, most of it building the wheel.

Against a six-hundred-second bar. The interesting part is not that it passes; it is *why* it passes, because
the same tool a milestone ago would have taken minutes for step two — and the milestone before that would
have spent most of its time loading a model to answer a query that needed no model at all.

<figure class="book-figure">{{#include ../figures/23-stranger-sequence.svg}}</figure>

*Figure 23.1 — the same three jobs in two orders, on a log axis: putting the answer before the vectors is the whole
milestone, and the ten-minute bar is not what either row is racing.*

## 23.2 The bar was never about speed

A first-result bar is a bar about **what you wait for**. Three things can happen between `index` and the first
answer:

1. the lexical index is built (fast: {{bench:M8#index_lexical_ms}} ms for a mid-sized library);
2. embeddings are built (slow: {{bench:M7#embed_time_10k_files_min}} minutes projected for a large repository —
   see chapter 22);
3. the model is loaded so a query can embed *the query* (a fixed cost, hundreds of milliseconds).

The M7 tool did all three in step two, in that order, before it would answer anything. The first ten minutes
were spent on work whose *result* nobody was waiting for yet. That is not a performance problem and no amount
of optimisation fixes it: it is a sequencing mistake, and the fix is to stop making the fast answer depend on
the slow one.

## 23.3 The default changed, and that is the milestone

`stope index` now defers embeddings by default. `--dense now` restores the blocking behaviour for anyone who
wants a finished index in one command, and `stope embed` finishes it later, in committed batches.

Two consequences worth stating plainly:

* **The default is now the honest one.** A tool that blocks for half an hour on a repository has taught its
  user that it is broken, whatever its README says about quality.
* **The quality is unchanged, later.** A deferred index and a direct one produce identical vectors — the same
  chunks, embedded with the same model (there is a test that compares the fingerprints). Deferring changes
  *when*, never *what*.

## 23.4 A model load you were paying for nothing

While measuring the sequence, one number stood out: a `--signal fused` query on an index with no vectors yet
took about six hundred milliseconds, while the same query with `--signal bm25` took under one. The fused path
was loading an 80-megabyte embedding model to embed the *query*, then fusing its result against **zero stored
vectors**.

The fix is two lines — if the vector table is empty, return an empty dense list before touching the embedder —
and it is not an optimisation of the answer, because an empty dense list contributes nothing to reciprocal
rank fusion by construction. The answer is identical, and the query now costs {{bench:M8#fused_empty_ms}} ms — no model load at all. This is the same lesson as chapter 22 in miniature: the cost was in work whose
result could not affect the output.

> A deferred index is the *normal* state of a repository's first minutes, not an edge case. Treating it as an
> edge case is how a tool ends up slow exactly when a new user is watching.

## 23.5 The install floor, verified rather than declared

`requires-python` said `>=3.13`, which quietly excluded most machines a stranger would be sitting in front of.
Lowering it is a claim, so it was tested: the full suite runs on CPython `3.11`, and `index`/`find` work
against the real corpora there. The blocker turned out to be a `numpy` pin, not the code — which is the usual shape of this kind of
mistake. Dropping the floor to `3.11` without running anything would have been a declaration; the
difference between the two is a test run.

## 23.6 The one thing to remember

> A "first result in ten minutes" bar is not a speed bar, it is an ordering bar. Ask what the user is waiting
> for, deliver that first, and the remaining work can happen while they read the answer — which is the whole
> subject of chapter 25.
