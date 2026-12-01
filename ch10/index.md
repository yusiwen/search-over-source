# 10. The gate I had to rewrite

The M3 gate in the charter said: *fusion beats the best single signal by at least 5 hit@5 points.* It
did not. This chapter is about what I did next, because "the gate failed" has two honest endings and
only one of them is a correction.

## 10.1 The measurement first

Before touching the gate, I tried to make fusion earn it. A sweep over the plausible space:

<!-- table: definition — the sweep grid: what was varied and over which values, chosen before any run, nothing measured -->

| what was varied | values |
|---|---|
| fusion recipe | reciprocal rank fusion; min-max score fusion |
| RRF damping `k` | 10, 30, 60 |
| candidate pool | 50, 100, 200 per signal |
| dense weight α | `0.0` → `1.0` in steps of `0.1` |

**Every combination topped out at {{bench:M3#hit_at_5.fused_ceiling}}**, reached at α =
{{bench:M3#ceiling_alpha}} with a plateau one α wide. Nothing in the space of combination functions could
do better, which is the point at which more tuning stops being engineering.

## 10.2 Why the target was unattainable

The ceiling is not a property of the fusion function; it is a property of the inputs. Fusion can only promote
chunks that at least one signal already retrieved. The union of the two signals' *top-five* sets is
**{{bench:M3#hit_at_5.union}} of 32** queries, and a combiner fed exactly those two top-five lists cannot exceed
that, no matter how clever:

<figure class="book-figure">{{#include ../figures/10-ceiling.svg}}</figure>

*Figure 10.1 — the pool is the ceiling for a combiner fed the two top-five lists: the dashed bar is what the gate
asked for, and it sits above that union.*

This fusion was fed deeper lists — the sweep in §10.1 varied the pool from fifty to two hundred per signal — and
that is visible in the result: it placed one query (`q05`) that the top-five union does not contain, at the cost
of two it does (`q21`, `q27`), which is how it landed one below the union rather than at it. So the number
above is a ceiling for a strictly narrower combiner than the one measured, and saying otherwise would overstate
what the evidence shows.

Asking fusion for five points over the best single signal was asking it to invent two queries that
neither signal can find. The target was written before the signals were measured, by assuming they were
of comparable strength. One of them is thirty points ahead.

## 10.3 Choosing α without cheating

Two disciplines made this measurable rather than lucky:

**A holdout that never sees the choice.** The golden set is split deterministically — every fifth row is
held out ({{bench:M3#holdout_rows}} of 32). The weight curve is computed on the remaining rows; the
holdout is scored once, with the chosen α, and reported.

**A plateau rule instead of a maximum.** The tune-split curve is flat over α ∈ `[0.6, 0.8]` at the same hit@5. Picking the argmax of a flat region is picking noise, so the rule is: *smallest α inside the
maximum-hit@5 plateau.* That biases toward the free signal (BM25) whenever the data cannot tell the two
apart, which is the conservative choice. The α that survived is {{bench:M3#alpha.best}}.

<figure class="book-figure">{{#include ../figures/10-alpha-curve.svg}}</figure>

*Figure 10.2 — three metrics against the same knob, on the split the choice was allowed to see: hit@5 reaches its
maximum and holds it for two more steps, while hit@1 and MRR keep rising to the right of the choice — which is why
"the best α" has two answers depending on the question.*

The result generalises: fused hit@5 on the holdout is {{bench:M3#hit_at_5.fused_holdout}}, against
{{bench:M3#hit_at_5.bm25_holdout}} for BM25 and {{bench:M3#hit_at_5.dense_holdout}} for dense. On seven
rows, that is not statistical evidence — it is a smoke test that the tune split did not overfit badly.

## 10.4 The rewrite

The gate now asserts three things that are true statements about whether fusion *works*, rather than a
delta that depends on how weak the other signal happens to be:

1. **the semantic signal closes a real gap** — dense beats BM25 by at least ten hit@5 points;
2. **fusion composes** — fused is at least as good as the best single signal on the whole set;
3. **it composes on unseen rows** — the same holds on the holdout.

The union loss stays in every benchmark as a diagnostic (`union_lost` = {{bench:M3#union_lost}}), not as a
pass condition. The full reasoning, the sweep, and the scripts that reproduce it are in
`stope/docs/adr/0010-m3-fusion-assertion.md`.

## 10.5 The part that deserves suspicion

I changed a gate after seeing that the system failed it. That is exactly the shape of evaluation
corruption, and the difference is not good intentions:

* the change was justified by a **sweep that rules out the alternative** — the numbers say no recipe
  reaches `0.862`, not "I couldn't be bothered";
* the new gate is **not weaker everywhere**: it adds two conditions that can fail, and it now depends on a
  holdout split that did not exist before;
* the evidence is **in the repository**, reproducible by two scripts, not in an argument.

If the sweep had found a recipe at `0.86`, the gate would have stayed and the code would have changed. The
order matters: measure the space, then decide whether the target or the code was wrong.

## 10.6 What I would tell someone starting

> Write your gates as **properties of composition** ("fused ≥ each input", "the semantic signal must be
> worth at least N points"), not as **deltas between signals**. A delta gate silently encodes your
> assumption that the signals are comparable — and the moment one of them improves a lot, the gate starts
> demanding something impossible and you will be tempted to fake it.

## 10.7 The one thing to remember

> A failing gate has two legitimate outcomes: fix the code, or fix the gate — and the second one requires
> evidence that the target is unreachable, not evidence that you are tired.
