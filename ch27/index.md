# 27. Measuring recall honestly

The previous chapter's numbers have a soft spot, and it is the kind that makes a whole benchmark untrustworthy
if it goes unstated: **the million-vector index was not built from a million real chunks.** This chapter is
about that, and about the three ways a recall measurement can be quietly flattering.

The cost of embedding a million real chunks at the measured rate is about seventeen hours. A project can either
spend the night, or say what it did instead. This one says:

> The large index was built from the corpus's **own embedding distribution** — vectors sampled from real chunks
> with a small perturbation — so that neighbourhoods exist to be found. It is not a million real chunks, and the
> recall figure is a figure for that distribution.

## 27.1 Three ways to flatter a recall number

**Uniform noise is not a benchmark.** The tempting shortcut is a million random vectors, because it needs no
corpus. But a graph index exploits *local structure*, and uniform noise has none — so recall comes out terrible
and the number measures the worst case imaginable, not the product. The opposite shortcut, testing on
trivially clustered data, makes recall look perfect for the same reason in reverse. Both are lies with opposite
signs. Sampling real embeddings keeps the structure that the index is supposed to exploit, and the benchmark
records which distribution produced the number.

**Query vectors drawn from the index are easy.** A query equal to an indexed vector has *itself* as the nearest
neighbour — the recall test used fifty vectors sampled from the same set, which is the friendliest possible
query distribution. Real queries are new text embedded by the same model, landing *between* existing points.
The corpus-level check is the counterweight: the golden set's 32 real questions were embedded fresh and scored
both ways, and that is the number that says whether the answers changed.

**Self-reported recall is not recall.** The engine's own index is not the ground truth; the exact sweep is.
Every recall figure here is `|ANN top-10 ∩ exact top-10| / 10` against a full matmul, computed on the same
query vector in the same process. If the exact sweep is wrong, everything is wrong — but it is at least the same
definition the default path uses, which is the definition a user's answer comes from.

## 27.2 What the numbers look like when you pay attention

The recall curve is the interesting artefact, not the single value at the gate's `ef`:

| `ef` | recall@10 (1M) | p95 |
|---|---:|---:|
| 32 | {{bench:M9#recall_at_10_1m_ef32}} | {{bench:M9#p95_ms_1m_ef32}} ms |
| 64 | {{bench:M9#ann_recall_at_10_1m}} | {{bench:M9#ann_p95_ms_1m}} ms |
| 128 | {{bench:M9#recall_at_10_1m_ef128}} | {{bench:M9#p95_ms_1m_ef128}} ms |

Doubling `ef` from 64 to 128 buys the last two tenths of one percent of recall for a sixth of a millisecond.
At this scale the honest default is the cheap one, because the latency is so far under the bar that paying for
recall is nearly free — which is the opposite of the usual trade, and worth noticing: **when the performance
row is met by three orders of magnitude, the remaining knob is a quality knob, and it should be turned by
whoever cares about quality, not by whoever is chasing latency.**

The gate picks the row by `(recall, -p95)`: highest recall first, then the faster one among equals. That is the
window rule from chapter 15 applied to a different parameter — the bar is a constraint, the objective is
quality, and among candidates that satisfy the bar the cheaper one wins.

## 27.3 The check that actually matters

Recall is a property of the index. Whether the index may serve *queries* is a property of the product, and the
two are not the same question:

```
golden set, 32 real questions, scored through the fused + structural pipeline
  exact sweep   hit@5 {{bench:M9#hit_at_5_exact}}   MRR {{bench:M9#mrr_exact}}
  with ANN      hit@5 {{bench:M9#hit_at_5_ann}}   MRR {{bench:M9#mrr_ann}}
```

Identical. One and a quarter percent of true neighbours go missing and every question still gets the same
answer, because a reranker that sees the top fifty does not notice a tenth neighbour it never had. That is a
real result and it is also a fragile one: it holds *because* the pool is deep and the questions are few. A
hundred-question set, or a pipeline with a shallower pool, could show the loss. Which is why the check is in the
gate as a floor ("does not fall") rather than as a claim ("is identical"), and why the recall curve stays in the
benchmark where the next person can look at it.

## 27.4 What would make this measurement better

Three things, in order of cost:

1. **A larger real golden set.** Thirty-two questions is enough to catch a regression and not enough to detect a
   two-point loss with confidence. A hundred and twenty would be; so would a second corpus with different
   structure (a monorepo, a vendored tree).
2. **A million real chunks.** Seventeen hours of embedding, once, on a machine that can spare it — the recall
   figure would then be about real code instead of about a distribution derived from real code.
3. **Adversarial queries.** Identifiers that appear in a hundred places, near-duplicate functions, generated
   code. These are exactly the cases where a graph index's neighbourhood heuristic fails, and no query sampled
   from the corpus will surface them.

None of the three is done. They are recorded in `gaps.toml` rather than in a promise.

## 27.5 The one thing to remember

> A recall number is only as honest as the distribution behind it and the queries you asked. State the
> distribution, use the exact method as ground truth, and keep a product-level check next to the metric — because
> "the index misses two percent" and "the answers changed" are different sentences, and only the second one is
> about the user.
