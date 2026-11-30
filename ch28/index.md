# 28. The costs we decided to pay, and the one we did not

Chapter 26 bought the latency row with a recall trade. The other row M7 left red — embedding throughput — is
still red, and this chapter is about why that is a decision rather than an unfinished task. It is also the
place where the book's own instruments get one last look, because two of them lied by a factor of sixty-six
during the writing, and the reason they lied is the reason this book exists.

## 28.1 The row we did not fix

Dense indexing runs at {{bench:M7#embed_chars_per_s}} characters per second on this CPU, which is
{{bench:M7#embed_time_10k_files_min}} minutes for a 10,000-file repository. Three fixes are available:

| fix | what it buys | what it costs |
|---|---|---|
| quantise the model (INT8) | typically two to four times the throughput | **new vectors** — every ranking in chapters 8–18 was measured on the old ones, so all of them need re-measuring before they may be quoted again |
| batch across cores / better scheduling | some throughput | engineering time, and the CPU is already saturated (`user` time was twenty times `wall` during the run) |
| a GPU | the actual answer if you have one | the constraint this engine was built under: offline, one file, no service |

None of the three is a code change one makes casually, and the first is the expensive one precisely because it
is the *cheap* one computationally. Quantised embeddings are different vectors. A retrieval engine whose quality
numbers were established on one embedding and then silently re-pointed at another is a project that no longer
knows what it measured — which is the failure mode that Part 4 spent four chapters on.

So the decision is: **do not quantise, and make the wait not matter.** M8 served the lexical index in
{{bench:M8#index_lexical_ms}} ms and let the vectors arrive afterwards, which turns a two-hour wall into a
background cost. The row stays red because it is still two hours; what changed is that no user is standing
behind it.

## 28.2 The row we did fix, and the shape of the fix

The latency row was fixed by *adding* a structure, not by making the existing one faster. That distinction is
the book's recurring theme, stated three times in different clothes:

- chapter 8: the vocabulary gap was not a BM25 tuning problem, it was a missing signal;
- chapter 25: two hours of embedding was not a slow embedder problem, it was a sequencing problem;
- chapter 26: linear query cost was not a slow matmul problem, it was a missing index.

Each time, the tempting fix was to optimise the thing in front of us (tune BM25, buy a faster model, vectorise
harder) and each time the measurement said the problem was *structural* — the wrong layer, the wrong order, the
wrong shape. The gate rows that looked red for two milestones were not asking for speed. They were asking for a
different arrangement.

## 28.3 The instrument that lied by sixty-six

During chapter 22 the dense-throughput figure was `355` chunks/s and "`112.6` seconds for 10,000 files". The real
number is {{bench:M7#embed_chars_per_s}} characters/s and {{bench:M7#embed_time_10k_files_min}} minutes. The
instrument embedded synthetic ten-line modules and projected **chunks** per second onto real code whose chunks
are five to ten times larger. Short inputs made the rate look enormous; the projection was of the wrong thing.

The same class of error appeared twice more before the project was done: a benchmark that ran its resumability
loop to completion and then timed an empty call (zero chunks per second, honestly reported, meaninglessly
produced), and a crash probe that slept a fixed `1.2` seconds and stopped landing mid-run the moment indexing got
faster. Three instruments, three ways of reporting a number for work that did not happen.

Common shape: **the instrument was never wrong about the formula, only about the world.** Chunks per second is
a valid rate; it was not the rate of the corpus. One point two seconds is a valid place to interrupt; it was not
inside the work. The defence that actually worked was not more careful arithmetic — it was reading the number
and asking *what work produced it*. Twice the answer was "less than I think", and the third time it was "none
at all".

> Numbers rot in a specific direction: they stay plausible after the thing they measure has changed. Every
> acceptance row in this book is judged by an instrument, and every instrument is a claim about the world that
> outlives the world.

## 28.4 What the engine is, at the end

Ten milestones, twenty-eight chapters, one SQLite file:

- **Lexical, structural, semantic, agentic** — four signals, one ranking path, each measured against the others
  and none of them shipped as a silent default.
- **Exact by default, approximate on request.** The sweep is the ground truth and the answer a user gets unless
  they ask for the graph; the graph carries its recall next to its latency
  ({{bench:M9#ann_recall_at_10_1m}} at {{bench:M9#ann_p95_ms_1m}} ms for {{bench:M9#ann_vectors}} vectors).
- **Searchable before it is finished.** The index answers in {{bench:M8#index_lexical_ms}} ms and the dense
  signal arrives later, with the coverage and the ETA printed.
- **A tool that measures its own machine.** `doctor` reports this box, this index, now — and refuses to quote a
  benchmark from somewhere else.
- **Gates that can fail.** Every claim in this book points at a benchmark that records the number, a gate that
  judges it, and a paragraph in `progress.md` explaining why the judgement went the way it did. Two of those
  gates were rewritten mid-project because the assertion was unreachable, and both rewrites are in the record.

## 28.5 What is still owed

Four things, all in `gaps.toml`, none of them hidden:

- dense indexing is still two hours for a large repository, and quantising it would invalidate published
  rankings until they were re-measured;
- the Go golden set is ten rows — a smoke test across a language boundary, not a benchmark;
- performance figures come from one machine that was often serving a language model at the same time, with the
  spread recorded rather than averaged away;
- multi-repository behaviour is verified on two repositories, which is not the same as many.

A book about measurement that ends with a "done" has usually stopped measuring. This one ends with a list.

## 28.6 The one thing to remember

> Every number in this book is a claim about a machine, a corpus and a day, and the ones that mattered most were
> the ones that turned out to be wrong. Keep the instrument in the repository next to the claim, keep the
> failures in the record next to the successes, and keep asking the question that caught all three of them:
> *what work produced this number?*
