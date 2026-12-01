# 25. Serving before it is finished

Chapter 22 ended with two red rows and one rule for what to do about them: a fix that changes *when* a number
is available belongs in the current milestone; a fix that changes *what* the number is gets its own. This
chapter is the first half of that rule in practice, and it turns out to be a design decision about the index
rather than about the embedder.

## 25.1 Two clocks

A repository has two readiness times, and a tool can only promise them separately:

| clock | `psf/requests` | projected, large repository |
|---|---|---|
| **searchable** (lexical index, chunk boundaries, FTS) | {{bench:M8#index_lexical_ms}} ms | seconds |
| **dense-ready** (every chunk has a vector) | {{bench:M8#embed_s}} s | {{bench:M7#embed_time_10k_files_min}} minutes |

<figure class="book-figure">{{#include ../figures/25-two-clocks.svg}}</figure>

*Figure 25.1 — one indexing run on a logarithmic time axis: the query answers in a fraction of a millisecond, the
lexical index is complete at about a tenth of a second, and the vectors arrive tens of seconds later in bounded
batches that an interruption cannot corrupt.*

Four orders of magnitude apart is not a tuning problem, it is a different kind of wait. A tool that reports a
single "index ready" flag has to choose which of those to lie about: either it blocks for the long one (and
looks broken), or it claims readiness after the short one (and silently degrades quality). This milestone
refuses the choice and reports both.

## 25.2 What "partly embedded" has to mean

Once the index can be used in a partial state, every consumer has to answer the question "is that a fault?".
The answer this project settled on is: **it is a state, and only some consumers care.**

* `verify` reports **corruption** (schema divergence, orphan chunks, FTS rows without chunks, duplicate
  ordinals) and **completeness** as separate findings. Folding them together — the obvious implementation —
  makes an unfinished index report "broken", and a tool that calls a normal intermediate state broken teaches
  its user to ignore the word.
* `stat` and `doctor` report the state with an ETA at the machine's measured rate: *one minute to finish this
  index*, not *incomplete*.
* `find --signal fused` answers against the vectors that exist, and says how many that is. An empty or partial
  dense list is a legitimate input to reciprocal rank fusion — it just contributes nothing — so the query
  degrades to BM25 and the note explains why the ranking looks lexical.
* `bench` refuses outright, naming the fix. A benchmark is a *record*: scoring one against partial vectors
  records a number nobody can reproduce, and the record outlives the reason it was taken.

Four consumers, four different correct answers to the same question. That differentiation is the design work;
the flag is trivial.

## 25.3 Resumable by construction, not by feature

`stope embed` commits every batch in its own transaction. That single choice gives resumability, interruptibility
and crash-safety at once: a `kill -9` loses the batch in flight and nothing else, and the next invocation
continues from the first chunk without a vector.

The benchmark experiments with this the way a user would hit it — {{bench:M8#embed_steps}} bounded steps of a
few hundred chunks each, checking coverage after every one, then a final call that finishes the rest. The
`limit` parameter exists so this is testable without killing a process; the crash probe in chapter 22 kills a
process, because the two questions ("does the loop work" and "does the transaction survive") are different.

There is a subtlety worth naming: the first version of the milestone's benchmark ran the resumability loop
*to completion* and then timed a "finishing" call that had nothing to finish, reporting a throughput of zero
chunks per second. A benchmark that measures an empty workload reports zero and calls it a measurement — the
same class of error as chapter 22's synthetic projection, caught the same way: by reading the number and asking
whether the work behind it actually happened.

## 25.4 The promise, stated precisely

What the tool now promises, in the order the user experiences it:

> Point it at a repository and you can search it in about as long as it takes to read this sentence. The dense
> signal arrives afterwards, in the background of your next few commands, and the tool tells you how much of it
> you have and how long the rest will take on *your* machine.

Two things that promise does **not** say, and they matter as much:

* it does not say the ranking is final — a BM25-only answer on a partially embedded index is a different
  ranking from the fused one, which is why the coverage note sits next to the hits;
* it does not say "background" means a daemon. `stope embed` is a command you run, or a script runs, or a cron
  job runs. Nothing is listening, nothing survives a logout, and the tool remains a tool rather than a service
  you did not ask for.

## 25.5 Why this is not a performance milestone

It would be reasonable to ask why "make indexing less painful" is a milestone rather than a patch. The answer
is that it changed the *interface of the index*: what `verify` means, what `find` promises, what `bench`
refuses, and how a stranger's first minute is spent. Those are the questions this book is about. The faster
embedder that M9 will still try to build is a patch, and will be judged as one — against the same rows, on the
same instrument.

## 25.6 The one thing to remember

> When a system has two readiness times four orders of magnitude apart, the interesting decision is not how to
> make them equal. It is which one the user is waiting for, what the other one promises in the meantime, and
> which component is allowed to call the intermediate state a fault.
