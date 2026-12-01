# 3. What the score hides

Chapter 2 ended with a number that looked like a win: BM25 at {{bench:M1#hit_at_5.bm25}} against
ripgrep's {{bench:M1#hit_at_5.rg}}. This chapter is about why that comparison, on its own, would be a
lie — and about the diagnostic that turns a single score into a work queue. Benchmarks for this task exist and disagree
with each other {{cite:coir}}; importing a score from one of them would have measured that corpus rather than this
one.

## 3.1 The score is a rumour; the miss list is evidence

hit@5 = {{bench:M1#hit_at_5.bm25}} means 18 of the 32 questions did not have their answering span in
the first five results. That sentence is useless on its own. The useful version comes from reading the
18 misses and grouping them — which takes about fifteen minutes and decides the next two milestones. The two measures themselves are textbook
{{cite:manning-ir}}; the fifteen minutes are not.

| Group | Count | What it means |
|---|---:|---|
| The answering file was never in the top results | 12 | the retriever picked a different document entirely |
| The right file, the wrong region | 4 | retrieval worked, chunk boundaries did not |
| Right corpus, wrong file | 2 | ranking confusion inside the source tree |

## 3.2 The big group: the retriever is answering the manual

Of the 32 questions, **17 put a documentation page first** and one a test file: eighteen of thirty-two
top results were not source code at all. (The count is reproduced from the run's own miss list rather than
remembered — Figure 3.1 is built from the same rows.)

That is not a bug in BM25. It is BM25 doing exactly what it is told: count how often the query's words
appear in each chunk, weight by rarity, normalise by length. `docs/user/advanced.rst` discusses
sessions, settings, redirects and retries at length, in prose, with the words the *question* uses. The
function `Session.send` says "Send a given PreparedRequest" once.

The question was "where does a session actually send a prepared request". The documentation answers it
in English. It is not wrong — it is just not the code.

> **Diagnosis 1 — the corpus is heterogeneous and the scorer has no opinion about kinds.**
> Prose about code beats code, because prose repeats the question's vocabulary.

## 3.3 The subtler group: right file, wrong region

Four misses landed in exactly the right file and missed the function:

```
q02  expected src/requests/sessions.py:76-84    got src/requests/sessions.py:505-515
q05  expected src/requests/sessions.py:186-194  got src/requests/sessions.py:817-824
q10  expected src/requests/adapters.py:239-247  got src/requests/adapters.py:483-508
q19  expected src/requests/models.py:257-265    got src/requests/models.py:272-275
```

This is the failure the M1 chunker was always going to produce. Chunks are paragraph windows, so an
80-line method is cut into four or five chunks; the one that contains the `def` line and the docstring
competes with the one that contains the implementation body, and the body often repeats the query's
words more often than the header does.

It is tempting to call this "chunking is bad" and move on. The precise statement is more useful:

> **Diagnosis 2 — a chunk is not a unit of meaning.** Paragraph windows cross function boundaries in
> both directions: they merge the end of one function with the start of the next, and they split one
> function into pieces that then compete with each other.

Fixing it is not a tuning exercise. It requires knowing where functions begin and end, which is a
parser, which is milestone M2.

<figure class="book-figure">{{#include ../figures/03-miss-taxonomy.svg}}</figure>

*Figure 3.1 — the misses of the window engine, split by what actually went wrong: one score added three
different failures together, and each needs a different part of the system.*

## 3.4 Why not just score it better?

Three plausible quick fixes, and what each actually does:

| Fix | Effect | Why it is not the answer |
|---|---|---|
| Drop stopwords from the query | small gain on long questions | the misses are driven by *repetition* in docs, not by stopwords |
| Boost chunks from code files by a constant | would move several of the 17 doc-first results | a blind prior that also breaks legitimate doc questions; and it hides the real signal (structure) behind a fudge factor |
| Retrieve more chunks (`k = 50`) | raises hit@k mechanically | leaves the user with 50 results to read: it moves the ranking problem into the human again |

Each of them is a way of not building the next layer. That is the recurring hazard of retrieval work:
**every failure can be papered over by a bigger k, and every such fix makes the product worse while
making the metric better.**

## 3.5 The report that replaces the score

What the engine actually emits at M1, and what every later milestone is compared against:

```
golden set: {{bench:M1#rows}} rows, k=10
  bm25: hit@1 {{bench:M1#hit_at_1.bm25}}  hit@5 {{bench:M1#hit_at_5.bm25}}  mrr {{bench:M1#mrr.bm25}}
  rg  : found {{bench:M1#found_rate.rg}}  hit@5 {{bench:M1#hit_at_5.rg}}  mrr {{bench:M1#mrr.rg}}   (unranked: ~{{bench:M1#mean_files_listed.rg}} files per query)
  misses by group: see Figure 3.1 — the distribution is the second line of the report
```

Two lines instead of one, and the second is the one that names the next milestone — a score to compare, and a
distribution to decide. This is the
shape every chapter from here on uses: a score to compare, a distribution to decide.

## 3.6 The one thing to remember

> A single retrieval score tells you whether to keep working. Only a failure distribution tells you
> what to build next — and it is usually not the layer the complaint came from.
