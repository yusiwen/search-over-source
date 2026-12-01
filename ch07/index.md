# 7. What a correctness layer buys

M2 changed no scoring code. The BM25 query construction is byte-identical to M1, the ranking function is
the same, and no parameter was tuned. Only the chunker changed. This chapter is the measurement of that
change — and the two places where the measurement lies if you read it carelessly.

## 7.1 The numbers, side by side

| Metric | M1 (paragraph windows) | M2 (AST) | Δ |
|---|---:|---:|---:|
| hit@5 | {{bench:M1#hit_at_5.bm25}} | {{bench:M2#hit_at_5.bm25}} | {{delta:M2#hit_at_5.bm25|M1#hit_at_5.bm25}} |
| MRR | {{bench:M1#mrr.bm25}} | {{bench:M2#mrr.bm25}} | {{delta:M2#mrr.bm25|M1#mrr.bm25}} |
| chunks in the index | {{bench:M1#chunks}} | {{bench:M2#chunks}} | {{delta:M2#chunks|M1#chunks}} |
| query latency p95 | {{bench:M1#p95_ms}} ms | {{bench:M2#p95_ms}} ms | slightly faster |
| parse coverage | — | {{bench:M2#coverage.files}} | (see §7.3) |
| boundary integrity | not checked | {{bench:M2#boundary_ok}} | new gate |

A 9-point jump from an index that got *smaller*. That is the signature of a correctness fix rather than
a tuning fix: tuning usually buys points by spending something (more chunks, more latency, more money).
Removing duplicated and mis-bounded text buys points and gives something back.

<figure class="book-figure">{{#include ../figures/07-m1-vs-m2.svg}}</figure>

*Figure 7.1 — three metrics before and after the chunker changed: coverage and MRR moved, the first slot did not,
which is the first sign that "is it in the list" and "is it first" are different jobs.*

## 7.2 Which questions changed, and why

Five of the eighteen misses became hits, and nothing regressed:

```
newly hit   q02  merge_setting            q10  init_poolmanager
            q11  cert_verify              q16  HTTPAdapter.send
            q26  merge_cookies
```

Four of those five are exactly the pattern chapter 3 diagnosed: the answering *file* was already in the
top results, the answering *function* was not. Once the chunk boundary coincides with the function
boundary, the chunk that says "Verify a SSL certificate" is a single retrievable object — and it beats
the documentation page that discusses certificates in prose, because the doc page is now competing with
a unit that actually contains the answer.

The fifth, `q26`, is the interesting one: `merge_cookies` lives in `cookies.py`, a file that the window
chunker had split into 40-odd fragments where the function was a minority. Fewer, better chunks did not
just re-rank; they removed the noise that was crowding it out.

## 7.3 The trap: a metric whose denominator moved

`coverage.files` reads {{bench:M1#coverage.files}} at M1 and {{bench:M2#coverage.files}} at M2. It looks
like nothing happened. Something did:

| | M1 definition | M2 definition |
|---|---|---|
| numerator | files chunked | files that parsed cleanly |
| denominator | files scanned | files whose language has a grammar |

Under M1, a coverage of {{bench:M1#coverage.files}} meant *every file we look at gets indexed somehow*.
Under M2, the same figure means *every file we claim to parse parses*. The first is a statement about the scanner, the second about the parser.
Same label, same number, different claim.

This is the ordinary way metrics rot. The defence is not vigilance, it is structural: the definition
lives in the code that computes it, every benchmark records the value it measured under, and a definition
change is a reason to *name the new metric differently* the next time. `chunked_ratio` and
`coverage.files` are now two fields for exactly this reason.

## 7.4 What M2 did not fix

Thirteen misses remain, and the pattern from chapter 3 is intact:

* most are still "the manual answers the question in English" — documentation pages winning over code;
* the rest are identifier-shaped questions where the answer's chunk is dominated by a longer neighbour.

Neither is a chunking problem. Both are ranking problems, which is why M3 exists and why its gate is a
*quality* bar rather than a structural one. Adding a correctness layer first means M3 starts from a
baseline where every remaining miss is a genuine ranking failure — not a mis-bounded chunk wearing a
ranking costume.

## 7.5 The cost

Nothing is free, and the bill for M2 is paid in three places:

1. **A parser dependency.** tree-sitter plus a language pack is a real dependency with a real upgrade
   cadence; the language pack moves weekly.
2. **Index time.** Cold index went from {{bench:M1#p95_ms}} ms-scale work to a parse pass over every
   Python file — still under a tenth of a second on this corpus, but it scales with syntax, not bytes.
3. **A new class of bug.** Degraded parses, decorator spans, class-level gaps — every one needed the
   boundary check to be found. The check is now the gate, so the bug class is contained.

## 7.6 The one thing to remember

> Structural correctness compounds: it makes the next layer's failures mean what you think they mean.
> Spend it before you spend money on models.
