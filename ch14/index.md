# 14. The top slot is a different problem

Chapter 9 ended with a trade recorded rather than hidden: fusion raised hit@5 to {{bench:M3#hit_at_5.fused}}
and dropped MRR to {{bench:M3#mrr.fused}}, against {{bench:M3#mrr.dense}} for the dense signal alone. This
chapter is about why that is not a bug in the fusion, and what actually fixes it.

## 14.1 Two numbers, two different questions

| metric | the question it answers | who cares |
|---|---|---|
| hit@5 | is the answer somewhere in the five results I am looking at? | a human scanning a list |
| MRR | how far down did I have to look? | a tool that acts on the *first* result |

<figure class="book-figure">{{#include ../figures/14-two-stage-funnel.svg}}</figure>

*Figure 14.1 — where the answer is lost: the pool can be complete while the first slot is still wrong three times
in seven, which is why a reranker is a different stage and not a better combiner.*

Both matter, and they can move in opposite directions. Reciprocal rank fusion moves them that way by
construction: it rewards chunks that both rankers put in their top few, which is a proxy for "probably
relevant" and a poor proxy for "the one you meant". Agreement is not correctness.

## 14.2 Why more fusion cannot fix it

The M3 sweep already answered this, exhaustively: every fusion recipe — damping `k`, candidate pool,
weight, score fusion instead of rank fusion — tops out at the same place. Fusion is a *combination of two
opinions about the same kind of evidence*. If both opinions are wrong about which chunk is first, no
combining rule recovers the truth, because the information needed is not in either list.

What is missing is a judgement that reads the query and the candidate **together**. That is a second
stage, not a better first one.

## 14.3 The shape of a two-stage retriever

```
query ──▶ stage 1 (recall)   bm25 ∪ dense, fused      → 50 candidates
                │
                └──▶ stage 2 (precision)  rerank the 50  → 10 results
```

Two properties fall out of this shape, and both are worth stating before any measurement:

* **Stage 1 sets the ceiling.** A reranker can only reorder what it is given. If the answer is at rank
  51, no second stage will find it. This is why the pool size is a setting and why the gate checks hit@5
  as well as MRR: a reranker that improves MRR while lowering hit@5 has started trading away the recall
  the first stage paid for.
* **Stage 2 can only be justified by its cost.** It runs on every query, on every candidate. If it costs
  20 ms per candidate, a pool of 50 costs a second — which is fine for a nightly analysis and terrible for
  a keyboard-driven tool. The chapter that follows measures both.

A third branch of this design space keeps the two towers apart and compares them at fine grain instead of adding a
model that reads both: late interaction {{cite:colbert}}. It trades storage for the same kind of win, and it is the
branch this book did not take.

## 14.4 What "better" has to mean here

M5 was written down before it was run, with this bar: **MRR rises by at least five points over fusion,
hit@5 does not fall, and the same holds on the holdout.** That is deliberately not "the reranker is
better" — it is the specific recovery this project needs. A reranker that jumps to a different
trade-off (higher MRR, lower hit@5) is a different product decision, and would need its own milestone.

## 14.5 The one thing to remember

> Recall and precision-at-the-top are separate problems with separate fixes. Fusion improves the first and
> can cost the second; a reranker improves the second and can only work inside what the first handed it.
