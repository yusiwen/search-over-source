# 15. Features you can explain, and one you only found by looking

The reranker shipped here has no network and no download. It has six features, each of which answers a
question a person would ask about a search result, and **one** measured number that combines them. This
chapter is about the features, the one that was missing until a demo query exposed it, and a tuning
procedure that has now failed twice in instructive ways.

## 15.1 Six features

| feature | question | why it is in the model |
|---|---|---|
| `stage` | how high did stage 1 rank it? | keeps the first opinion in play — without it the reranker ignores retrieval |
| `symbol` | does the query name this chunk's symbol? | the failure fusion cannot see: `should_strip_auth` vs "when is the header dropped" |
| `definition` | is this a function or class rather than module glue? | definitions answer questions; a file's plumbing rarely does |
| `path` | does the query name a path segment? | "in adapters" is a real, cheap filter |
| `test_path` | is this test code? | a test *names* the behaviour, so it out-scores the function it tests on every name-based feature |
| `doc` | is this prose while the query names a symbol? | an identifier query answered by a markdown page is the M1 failure mode |
| `length` | how long is the chunk? | a penalty on 200-line chunks that out-score tight ones |

Every contribution is written into the result: `hit.explain["rerank"]["contributions"]` lists
`weight × feature` per feature, so a ranking can be audited rather than trusted.

## 15.2 `test_path` exists because a demo query was wrong

The first version of this chapter had five features and a respectable result. Then I ran the tool the way
a user would:

```
$ stope find should_strip_auth --signal fused --rerank structural
1. tests/test_requests.py:1950-1967  [TestRequests.test_should_strip_auth_https_upgrade]
2. tests/test_requests.py:1946-1948  [TestRequests.test_should_strip_auth_http_downgrade]
3. tests/test_requests.py:1940-1944  [TestRequests.test_should_strip_auth_host_change]
```

The definition — `SessionRedirectMixin.should_strip_auth` in `sessions.py` — is not in the top three.
Running the same query without the reranker gives the same order, so this was never a reranking defect; it
is what the features can *see*. `TestRequests.test_should_strip_auth_host_change` tokenises to
`test requests test should strip auth host change`, which contains every token of the query. The
definition tokenises to the same three meaningful tokens. Nothing in `symbol` distinguishes a function from
a test *of* that function.

The signal that does distinguish them is the path — the most obvious fact about a chunk, and the one the
model was ignoring. With `test_path` in the prior:

| | hit@5 | MRR |
|---|---:|---:|
| fusion | {{bench:M5#hit_at_5.fused}} | {{bench:M5#mrr.fused}} |
| **+ structural, six features** | **{{bench:M5#hit_at_5.structural}}** | **{{bench:M5#mrr.structural}}** |

One feature, and the case a user tries first stops being wrong. (The five-feature numbers are in the
superseded r1 benchmark, `2026-11-29-M5-rerank.json`, which stays in the repository for exactly this
comparison.) This is the argument for features a person
can name: the gap was invisible in the run's headline metrics and obvious in the explanation, because the
explanation printed `symbol=0.75` for a test and for its definition alike.

The trade is real and worth stating: the prior now assumes **definition-seeking queries**. Someone asking
"where is this tested" wants the opposite, and the honest answer is a query-type switch, not a weight.

## 15.3 Six weights overfit; one parameter and a prior does not

The obvious tuning procedure — coordinate ascent on all six weights, maximise MRR on the tune split —
produced `stage=0.5, symbol=2.0`. It looked fine on the tune split and then lost eleven MRR points on the
holdout. Cross-validation inside the tune split did not rescue it either: with hit@5 in the objective it
settled on `stage=0`, which means "ignore the first stage entirely and sort by name matching" — a
degenerate model that scored *worse than fusion*.

Twenty-six rows and six free parameters is not a fitting problem, it is a noise problem. So the model
shape became a **prior** and only one scalar is measured:

<!-- numbers: definition — the six structural weights the model was fitted with, not a measurement -->
```
score = 1/(1+rank) + λ · ( symbol −0.6·test_path +0.25·definition +0.2·path −0.3·doc −0.1·length )
        └─ stage 1 ─┘     └───────────────────── fixed shape ─────────────────────┘    └ λ ┘
```

The prior says only what is obvious about code: naming the symbol matters most, tests answer a different
question, prose answering an identifier query is wrong. `stage` is fixed at `1.0` so the reranker cannot
degenerate into ignoring retrieval. The selection rule is the same one M3 used for the fusion weight:

> **hit@5 is the constraint** (stay on its best plateau), **MRR is the objective** (maximise inside it).

| λ | tune hit@5 | tune MRR |
|---:|---:|---:|
| `0.0` (fusion) | {{bench:M5#tune_hit_at_5.0_0}} | {{bench:M5#tune_mrr.0_0}} |
| `0.5` | {{bench:M5#tune_hit_at_5.0_5}} | {{bench:M5#tune_mrr.0_5}} |
| `1.0` | {{bench:M5#tune_hit_at_5.1_0}} | {{bench:M5#tune_mrr.1_0}} |
| **`2.0` (chosen)** | {{bench:M5#tune_hit_at_5.2_0}} | {{bench:M5#tune_mrr.2_0}} |
| `3.0` | {{bench:M5#tune_hit_at_5.3_0}} | {{bench:M5#tune_mrr.3_0}} |

The choice sits on the **edge** of its plateau, and that deserves a sentence rather than a silent table:
at `3.0` the tune MRR is still rising while hit@5 has already fallen. "Maximise MRR" reads the same table
and picks `3.0`; the rule refuses, which is the entire reason the rule is written down.

<figure class="book-figure">{{#include ../figures/15-lambda-plateau.svg}}</figure>

*Figure 15.1 — the prior's weight swept across the range it was allowed: hit@5 rises once and then sits flat, MRR
keeps climbing, so the exact weight matters far less than being anywhere inside the band.*

## 15.4 The floor: what it actually bought

An earlier model in this milestone — the six-weight version — lost a query out of the top five, because a
chunk can be the right answer *without naming the symbol* (a helper, a test, a docstring) and any reranker
that rewards naming will demote it. Lowering λ returned hit@5 and handed back the MRR gain with it, so the
fix became a constraint rather than a weight:

> The three best candidates of stage 1 keep a slot in the top five, in their original relative order.

At the shipped strength the constraint is not decorative — it is worth one question:

| | hit@5 | MRR |
|---|---:|---:|
| + structural, no floor | {{bench:M5#hit_at_5.structural_nofloor}} | {{bench:M5#mrr.structural_nofloor}} |
| **+ structural, floor** | **{{bench:M5#hit_at_5.structural}}** | **{{bench:M5#mrr.structural}}** |

It costs the difference between {{bench:M5#mrr.structural_nofloor}} and {{bench:M5#mrr.structural}} of MRR
and protects exactly the case the features cannot see: a correct chunk that does not name what the user
typed. With `keep == within == 5` the candidate set is frozen entirely and hit@5 becomes invariant by
construction — at the price of never promoting anything from outside the first stage's top five.

## 15.5 Why this is the reranker to ship by default

It is free — {{bench:M5#p95_ms.structural}} ms per query against {{bench:M5#p95_ms.fused}} ms for fusion —
it is explainable, and it cannot bury what the first stage found.

Everything moves the right way at once: hit@5 {{bench:M5#hit_at_5.structural}} against fusion's
{{bench:M5#hit_at_5.fused}}, MRR {{bench:M5#mrr.structural}} against {{bench:M5#mrr.fused}}, and the same on
the holdout ({{bench:M5#hit_at_5_holdout.structural}} over {{bench:M5#holdout_rows}} rows, MRR
{{bench:M5#mrr_holdout.structural}}). That is worth pausing on, because it is unusual: most reranking gains
are a knife's edge. The honest reading is that the five-feature model was missing a fact about code — not
that the reranker is now excellent.

## 15.6 The one thing to remember

> Optimise the metric your product needs, under the constraint your product cannot lose. When a trade-off
> is structural rather than a matter of degree, encode the guarantee — and when a demo query looks wrong,
> read the explanation: the missing feature is usually the one everybody assumed was already there.
