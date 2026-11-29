# 15. Features you can explain, and a constraint you cannot tune away

The first reranker in this project has no model. It has six features, each of which answers a question a
person would ask about a search result, and a weight vector tuned on the tune split. This chapter is
about what it bought, what it cost, and the one thing that had to be a constraint rather than a weight.

## 15.1 Six features

| feature | question | why it is in the model |
|---|---|---|
| `stage` | how high did stage 1 rank it? | keeps the first opinion in play — without it the reranker ignores retrieval |
| `symbol` | does the query name this chunk's symbol? | the failure fusion cannot see: `should_strip_auth` vs "when is the header dropped" |
| `path` | does the query name a path segment? | "in adapters" is a real, cheap filter |
| `definition` | is this a function or class rather than a paragraph of module code? | definitions answer questions; module glue rarely does |
| `doc` | is this prose while the query names a symbol? | an identifier query answered by a markdown page is the M1 failure mode |
| `length` | how long is the chunk? | a penalty on 200-line chunks that out-score tight ones |

Every contribution is written into the result: `hit.explain["rerank"]["contributions"]` lists
`weight × feature` per feature, so a ranking can be audited rather than trusted.

## 15.2 Six weights overfit; one parameter and a prior does not

The obvious procedure — coordinate ascent on all six weights, maximise MRR on the tune split — produced
`stage=0.5, symbol=2.0`. It looked fine on the tune split and then lost eleven MRR points on the holdout.
Cross-validation inside the tune split did not rescue it either: with hit@5 in the objective it settled on
`stage=0`, which means "ignore the first stage entirely and sort by name matching" — a degenerate model
that scored *worse than fusion*.

Twenty-six rows and six free parameters is not a fitting problem, it is a noise problem. So the model
shape became a **prior** and only one scalar is measured:

```
score = 1 / (1 + rank)  +  λ · ( symbol −0.3·doc +0.25·definition +0.2·path −0.1·length )
        └── stage 1 ──┘     └────────────── fixed shape ──────────────┘     └ λ ┘
```

The prior says only what is obvious about code: naming the symbol matters most, prose answering an
identifier query is wrong. `stage` is fixed at `1.0` so the reranker can never degenerate into ignoring
retrieval. The selection rule is the same one M3 used for the fusion weight:

> **hit@5 is the constraint** (stay on its best plateau), **MRR is the objective** (maximise inside it).

On the tune split that curve is smooth, and it picks λ = {{bench:M5#strength.chosen}} — the best MRR on
the best hit@5 plateau:

| λ | tune hit@5 | tune MRR |
|---:|---:|---:|
| `0.0` (fusion) | {{bench:M5#tune_hit_at_5.0_0}} | {{bench:M5#tune_mrr.0_0}} |
| `1.0` (chosen) | {{bench:M5#tune_hit_at_5.1_0}} | {{bench:M5#tune_mrr.1_0}} |
| `1.5` | {{bench:M5#tune_hit_at_5.1_5}} | {{bench:M5#tune_mrr.1_5}} |
| `2.0` | {{bench:M5#tune_hit_at_5.2_0}} | {{bench:M5#tune_mrr.2_0}} |

The bottom row is the warning: at λ = `2.0` MRR looks best on the tune split and hit@5 has already fallen.
Maximising MRR alone walks straight into that — which is why the rule is stated as a constraint and an
objective, not as a single number to maximise.

## 15.3 The floor: insurance whose premium is measurable

An earlier model in this milestone — the six-weight version from §15.2 — **lost a query out of the top
five** — exactly one question out of thirty-two. The cause is structural, and it is worth stating
because it does not go away when the weights change: a chunk can be the right answer *without naming the
symbol* — a helper that implements the behaviour, a test, a docstring — and any reranker that rewards
naming will demote it below something that merely names it.

No weight fixes that: lowering λ returns hit@5 and hands back the MRR gain with it, because the trade
lives on a line.

So the pipeline has a **constraint**, not a weight:

> The three best candidates of stage 1 keep a slot in the top five, in their original relative order.

Here is the uncomfortable part, and it belongs in the chapter rather than in a footnote: **with the
weights actually shipped, the constraint changes nothing.** The unfloored reranker keeps hit@5 by itself:

| | hit@1 | hit@5 | MRR |
|---|---:|---:|---:|
| fusion | — | {{bench:M5#hit_at_5.fused}} | {{bench:M5#mrr.fused}} |
| + structural, no floor | {{bench:M5#hit_at_1.structural_nofloor}} | {{bench:M5#hit_at_5.structural_nofloor}} | {{bench:M5#mrr.structural_nofloor}} |
| + structural, floor | {{bench:M5#hit_at_1.structural}} | {{bench:M5#hit_at_5.structural}} | {{bench:M5#mrr.structural}} |

The floor costs the difference between {{bench:M5#mrr.structural_nofloor}} and {{bench:M5#mrr.structural}} of MRR — eleven
ten-thousandths — and buys nothing measurable
*on this corpus with these weights*. Keeping it is a decision, and the honest way to state it is as
insurance rather than as a gain:

* the failure it prevents **has already happened once in this milestone** (the six-weight model), and the
  strength curve above shows hit@5 falling as the bonus grows — the mechanism belongs to the features, not
  to one weight vector;
* it costs about one thousandth of a metric point;
* it converts "hit@5 does not fall" from a *measurement* into a *guarantee* — a property of the output
  rather than a fact about today's numbers.

A reader who disagrees now has everything needed to disagree well: delete the `rerank_floor=True` default,
and the numbers above say what you get. What would be indefensible is shipping the constraint while
presenting it as the thing that produced the hit@5 figure.

`keep == within == 5` is the strongest form — it freezes the candidate set, making hit@5 invariant by
construction, at the cost of never promoting anything from outside the first stage's top five.

## 15.4 Why this is the reranker to ship by default

One number moves the wrong way and is worth naming: hit@1 for the floored reranker is
{{bench:M5#hit_at_1.structural}} while fusion's is higher. The floor is a promise about the top **five**,
not the top one — the reranker may still put a different candidate first, and on this corpus that swap
costs one question its rank-1 while raising MRR overall. A product that cares about rank 1 more than MRR
would set `keep == within == 5`, which freezes the candidate set entirely.

It is free, it is explainable, and it cannot bury what the first stage found. When a user asks "why is this
fifth", the answer is six numbers and the text of the chunk. That is a different kind of artefact from a
model's logit — and on this corpus it is also the better measurement, which is chapter 16's story.

## 15.5 The one thing to remember

> Optimise the metric your product needs, under the constraint your product cannot lose. When a trade-off
> is structural rather than a matter of degree, do not look for the weight that splits the difference —
> encode the guarantee.
