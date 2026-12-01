# 9. Two lists, one ranking

A dense signal and a lexical signal produce two ranked lists with incompatible scores. This chapter is
about combining them without inventing a normalisation scheme that has to be re-tuned per corpus.

## 9.1 Why ranks, not scores

BM25 returns something like `12.4` for a good chunk and `3.1` for a mediocre one, with a scale that
depends on corpus size, term statistics and the number of chunks. Cosine similarity returns `0.81` and `0.43` on a completely different scale — bounded, but clustered. Any linear combination needs both
mapped into a common range, and the mapping is itself a parameter (min-max per query? per corpus?
percentile?) that has to be re-derived whenever the data changes.

Reciprocal rank fusion sidesteps the question by throwing the magnitudes away:

```
score(chunk) = Σ_signals  w_signal / (k + rank_signal)
```

with `k = 60` from the original TREC work — large enough that "appears in both lists" outweighs "rank 1
in one list", which is the property you actually want. `w` is the only knob: here `w_dense = α` and
`w_bm25 = 1 − α`.

The formula is checked by hand in `tests/test_fusion.py`: a chunk that is second in both lists must score
`α/(k+2) + (1−α)/(k+2)`, and the test asserts exactly that.

## 9.2 What the fusion actually did

| | hit@5 | MRR |
|---|---:|---:|
| BM25 | {{bench:M3#hit_at_5.bm25}} | {{bench:M3#mrr.bm25}} |
| dense | {{bench:M3#hit_at_5.dense}} | {{bench:M3#mrr.dense}} |
| fused (α = {{bench:M3#alpha.best}}) | {{bench:M3#hit_at_5.fused}} | {{bench:M3#mrr.fused}} |

Three points over the best single signal on hit@5 — and **seven points *worse* on MRR**. That second
number is the interesting one, and it is not a bug.

Fusion is a compromise by construction. When the two signals disagree about rank 1, the fused list often
promotes a chunk that both signals ranked *second or third*: agreement beats enthusiasm. That raises the
chance the answer is somewhere in the top five, and lowers the chance it is exactly first.

> **Fusion trades the top slot for coverage.** If the product only cares whether the answer is in the
> first five, take the fusion. If it cares that the first result is right — a completion menu, a
> "jump to definition" — take the dense signal alone and skip the fusion.

## 9.3 Who lost, who gained

Attribution, not aggregate, is what makes this decision legible:

<figure class="book-figure">{{#include ../figures/09-rank-decay.svg}}</figure>

*Figure 9.1 — what RRF pays for a rank: 1/(60 + rank) is almost flat, which is why being in both lists at
indifferent ranks beats leading one list.*

Attribution first, because an aggregate tells you nothing about which way a query moved. Of the two queries
fusion lost (`q21`, `q27`), the dense list had the answering chunk at rank 3 in both cases and the fused list
did not place it in its top five. Of the one it gained (`q05`), the dense list had it at rank 7 and the fused
list put it at 5. Two queries (`q28`, `q29`) appear in neither list's recorded top ten.

`q05` is the one worth staring at, and the reason is not agreement — the recorded detail shows no BM25 rank for
it at all, because a rank outside the top ten is stored as null, not as zero. Fusion still had a BM25
contribution to add: `0.4/(60 + that rank)` rather than zero, and the sum of it with the dense rank of seven
({{bench:M3#alpha.best}} of the fused score is dense) clears what a single first place on the weaker-weighted list
pays, because `1/61` and `1/67` are almost the same number. That is the mechanism working exactly as advertised — and the same arithmetic is why
`q21` lost, since chunks present in *both* lists collected two contributions each and pushed past its single
one.

`q21` and `q27` are the cost of the same mechanism: each was rank ≤ 5 in one list and absent from the
other, and the agreement bonus pushed two weaker-on-one-signal chunks above it. Fusion covered
{{bench:M3#hit_at_5.union}} of 32 in union terms and delivered {{bench:M3#hit_at_5.fused}} — 2 lost, 1
gained, `union_ratio` {{bench:M3#union_ratio}}.

## 9.4 Explainability is not decoration

`--explain` on a fused hit prints the two ranks that produced its score:

<!-- numbers: recorded — `stope find --explain` on the M3 index, verbatim; the rrf is printed by the tool, not computed here -->
```
2. src/requests/sessions.py:557-653  score=0.0159  [Session.request]
   bm25_rank=4 dense_rank=3 rrf=0.0159 weights(bm25=0.4, dense=0.6)
```

Without those two numbers, "why is this second" has no answer that a person can check — and a ranker
nobody can audit is a ranker nobody will trust with a regression.

## 9.5 The one thing to remember

> Rank fusion is the cheapest way to add a signal without inventing a normalisation scheme, and its price
> is precise: it optimises for agreement, so it improves coverage and can cost precision at the top.
> Decide which of those your product wants before you turn it on.
