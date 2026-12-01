# 16. A reranker trained on the wrong domain

The chapter before this one shipped a six-feature model with no download and no per-candidate inference.
The obvious objection is that a real cross-encoder would do better. This chapter is the measurement, and
the measurement says no — for a reason worth more than the result.

## 16.1 The candidate

`Xenova/ms-marco-MiniLM-L-6-v2`: a cross-encoder trained on MS MARCO — web search queries against prose
passages — 80 MB of ONNX, ~4 ms per candidate on this CPU. It reads the query and the candidate together,
which is the thing stage 1 structurally cannot do.

The setup is deliberately identical to the structural reranker's: same stage-1 pool of
{{bench:M5#rerank_pool}} candidates, same {{bench:M5#rows}} queries, same weight chosen on the tune split,
same untouched holdout.

## 16.2 The result

| condition | hit@5 | MRR | p95 |
|---|---:|---:|---:|
| fusion | {{bench:M5#hit_at_5.fused}} | {{bench:M5#mrr.fused}} | {{bench:M5#p95_ms.fused}} ms |
| + structural (floor) | {{bench:M5#hit_at_5.structural}} | {{bench:M5#mrr.structural}} | {{bench:M5#p95_ms.structural}} ms |
| + cross-encoder | {{bench:M5#hit_at_5.ce}} | {{bench:M5#mrr.ce}} | {{bench:M5#p95_ms.ce}} ms |

The cross-encoder moves hit@5 by {{bench:M5#hit_at_5_delta.ce}} — the largest regression in this milestone —
and costs {{bench:M5#p95_ms.ce}} ms per
query — for comparison, fusion costs {{bench:M5#p95_ms.fused}} ms and the structural reranker
{{bench:M5#p95_ms.structural}} ms. Its misses are not a subtle reordering: chunks that *describe* the
behaviour outrank the code that *is* the behaviour, which is precisely the confusion the dense signal was
introduced to fix in chapter 8, reintroduced by a model trained to score passages for people asking
questions in English.

Note also that the stage-1 floor is applied to it like any other reranker — that is what keeps its damage
from being worse. Even with the floor, it is the only condition that makes the top five *worse*.

<figure class="book-figure">{{#include ../figures/16-quality-latency.svg}}</figure>

*Figure 16.1 — hit@5 against p95, one point per pipeline: the cross-encoder is not a more expensive version of the
same answer, it is a different and worse answer.*

## 16.3 Why: the domain, not the architecture

A cross-encoder is not better than a bag of features in the abstract; it is better *at the distribution it
was trained on*. MS MARCO's positives are encyclopedic and news passages. Code chunks are not passages:

* the expected answer is a definition, often short, often mostly syntax;
* identifier names are the strongest signal, and web prose almost never contains them;
* many good code answers contain no natural-language words at all — `return old_url.hostname !=
  new_url.hostname` answers "when is the header dropped" and reads like nothing.

The model, reading both texts, gives that chunk a low score. Not because it is a bad model — because
nothing in its training data taught it that this is an answer.

## 16.4 What would actually work, and why it is not in this milestone

Three ways out, in increasing cost:

1. **A code-trained cross-encoder.** The right fix, and a different project: it needs a code-retrieval
   training set (query ↔ function pairs), which is exactly the data this repository does not have.
2. **Reranking on a rendered representation** — the query against `path + symbol + docstring + signature`
   rather than the raw body. Cheap to try, and it would probably recover some of the loss, because it puts
   the identifier back in front of the model.
3. **Using the cross-encoder as a feature, not a decider** — feeding its score into the structural model at
   a small weight. The structural weights are tuned, so this is not a hack: it is one more feature whose
   weight has to earn its place.

All three are future work, and none of them change the decision this milestone made: **ship the free
reranker, publish the cross-encoder's cost and its failure, and let a future reader decide with the same
numbers.** A tool that quietly shipped the worse option because it was "a neural reranker" would be a
worse tool and a worse book.

## 16.5 The one thing to remember

> A reranker is only as good as the data it was trained on, and "cross-encoder" buys you nothing on a
> corpus the trainer never saw. Measure it on your corpus before you believe the label — preferably
> before you pay for the 80 MB and the second per query.
