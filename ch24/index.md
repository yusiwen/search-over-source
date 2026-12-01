# 24. A tool that measures this machine

Every number in this book came from a benchmark recorded on one machine, against two corpora, on one day. That
is the right way to build a retrieval engine and the wrong way to answer the question a user actually has when
they point the tool at their own repository: *will this be fast enough, here, for me?*

`stope doctor` exists to answer that one, and building it forced four rules that are worth more than the
command.

## 24.1 The question a benchmark cannot answer

My measurements live in `benchmarks/`, are written by the tool, and are judged by gates. They are also, by
construction, answers to questions that were already asked. A benchmark says: on 1,734 chunks of this corpus,
on this CPU, query p95 was a given number. It does not say what happens on nine thousand chunks of Go, on a
laptop, with a browser open.

The user's question has three parts a recorded benchmark cannot address: **their** corpus, **their** machine,
and **now**. Doctor measures all three. It reads nothing from `benchmarks/`; the only quoted numbers in its
output are the bars it judges against, and those come from the charter.

## 24.2 Four rules

**Measure, do not quote.** Latency is measured over a dozen queries sampled from the index's *own* symbols,
five repetitions each, and reported as p50 *and* p95 — because a single number hides exactly the variation that
makes a tool feel unreliable. Embedding throughput is measured by re-embedding a small sample of the index's own
chunks. That measurement has a property worth a test of its own: **it must not write.** Doctor embeds sixty-four
chunks to time them and stores none of the results, so running it on a live index never changes the index.

**Label projections as projections.** The row about a million chunks is an extrapolation of the measured slope,
and the cell says so. This is the same discipline as chapter 22: a projection is useful, an unlabelled
projection is a lie with a decimal point.

**Refuse to over-claim near a bar.** On this machine, identical runs of the same benchmark produced query p95
values between thirty-six and fifty-eight milliseconds — a spread of more than fifty percent, because the box
was also serving a language model. A row whose projection lands within twenty percent of its bar therefore
prints, next to the verdict, that **the verdict can flip between runs**. Reporting a threshold crossing as a
fact when the measurement cannot resolve it is the most respectable-looking way to lie.

**Say when a measurement is optimistic.** A latency figure taken while the dense signal is only half embedded is
measured honestly and means nothing, because the sweep it times is doing less work than it will once the vectors
arrive. Doctor flags the row: *measured with the dense signal incomplete, so the sweep is doing less work than
it will.* Without that caveat the tool would flatter the machine precisely when the index is least useful.

<figure class="book-figure">{{#include ../figures/24-doctor-report-card.svg}}</figure>

*Figure 24.1 — the report card: every row carries what it measured, the bar it is compared against, and a verdict;
the red row is a projection inside the band where runs disagree, and the tool says so rather than calling it a pass.*

## 24.3 What the output looks like

On a finished index of two repositories (213 files, 4,046 chunks):

<!-- numbers: recorded — `stope doctor` on the two-repository index, run of 2026-11-30. A re-run of the same command on the same corpus on 2026-12-01 read p95 56.05 ms, not 30.97; see benchmarks/2026-12-01-M8d-doctor.json -->
```
  index      213 files, 4046 chunks, repos gin, requests  schema 5
  on disk    14.4 MB  (3722 bytes/chunk)
  machine    Linux aarch64, python 3.13.18, sqlite 3.54.1 (fts5 True), embed bge-small-en-v1.5
  latency    p50 24.98 ms, p95 30.97 ms over 60 queries on 4046 chunks

  [ok ] index integrity            clean
  [ok ] dense signal               4046/4046 chunks (100%)
  [RED] query latency at 1M chunks p95 30.97 ms here -> 309.7 ms projected (bar: < 300 ms)
  [ok ] embedding throughput       17,174 chars/s
  -> exact dense sweep: cost is linear in chunks — an ANN index is M9 ·
     within 20% of the bar, so this can flip between runs
```

And on a freshly deferred index, the report is a *state*, not an error:

<!-- numbers: recorded — `stope doctor` on a deferred index of the same two repositories, run of 2026-11-30 -->
```
  [RED] dense signal               0/2312 chunks (0%) -> `stope embed` finishes 2312 pending chunk(s)
  [ok ] query latency at 1M chunks p95 8.69 ms here -> 86.9 ms projected
       -> measured with the dense signal incomplete, so the sweep is doing less work than it will
  [ok ] embedding throughput       16,257 chars/s, 1 min to finish this index
  verdict: attention
```

Both blocks are quoted from runs, not from memory. The same command on the same corpus, a day later, read
{{bench:M8d#p95_ms}} ms — nearly twice the number in the block above, and a spread larger than the whole margin to
the bar. That is gap G6 in the ledger, and it is why the latency row is an opinion about the machine at that minute
rather than a property of the tool.

The second report is the interesting one. It says the index is structurally clean, that the dense signal is
absent rather than broken, how long finishing it will take *at this machine's measured rate*, and that the
latency row is not to be trusted yet. Every line of that is a measurement, and together they answer the only
question that mattered: **do I wait, or do I search?**

## 24.4 Doctor as a gate

`doctor` exits non-zero when any row needs attention, which makes it usable wherever a check is needed: a
pre-commit hook ("did this change make the index incomplete?"), a CI step on a nightly rebuild, or the agent
workflow from chapter 19 deciding whether its index is worth querying.

That is also why it reports {{bench:M8#doctor_rows}} rows rather than one verdict. A single "ok / not ok" would
be a decision made on the user's behalf; the rows let whoever is reading decide which of them matter *for their
question*.

## 24.5 What it does not do

It does not measure retrieval *quality* on the user's corpus — that needs a golden set, and inventing one from
the index would be circular. It does not benchmark write paths. And it deliberately does not read the recorded
benchmarks to fill in gaps, because a local question answered with a remote measurement is the failure mode it
was built to remove.

## 24.6 The one thing to remember

> A benchmark answers a question someone already asked. A tool that ships has to answer the question its user
> is asking now — on their data, on their machine — and the most valuable part of that answer is often not the
> number but the sentence saying **how much that number is worth**.
