# 22. The acceptance table, honestly

The charter had an acceptance table from the first day: eight rows, v1.0 green on all of them. This chapter is
the milestone that finally measured them, and the two that came back red.

## 22.1 The table

| row | bar | measured | verdict |
|---|---|---|---|
| second language | parses and chunks with the same instrument | Go coverage {{bench:M7#go_chunked_ratio}}, boundaries clean, hit@5 {{bench:M7#hit_at_5.go_bm25}} | green |
| multi-repo | two repos, hits name their repo, filter works | {{bench:M7#repos}} repos, filtered {{bench:M7#hit_at_5.requests_multirepo}} vs unfiltered {{bench:M7#hit_at_5.requests_unfiltered}} | green |
| scale, lexical | 10k files cold < 60 s | **{{bench:M7#scale_cold_s}} s** for {{bench:M7#scale_files}} files / {{bench:M7#scale_chunks}} chunks | green |
| scale, with embeddings | same row, default configuration | {{bench:M7#embed_chunks_per_s}} chunks/s → **{{bench:M7#scale_10k_dense_projection_s}} s** | **red** |
| query latency | p95 < 300 ms at 1M chunks | {{bench:M7#p95_ms}} ms at {{bench:M7#query_chunks}} chunks → **{{bench:M7#p95_1m_projection_ms}} ms** projected | **red** |
| incremental | one edited file < 3 s | {{bench:M7#incremental_ms}} ms | green |
| crash safety | interruption never leaves a half-built index | SIGKILL mid-index → `verify` ok | green |
| interfaces | CLI + MCP + library | all three, 4 MCP tools | green |
| privacy | offline, secrets excluded | {{bench:M7#secret_files_indexed}} secret-shaped files indexed | green |
| stability | versioned JSON, documented exit codes | `schema_version` {{bench:M7#schema_version}}, codes 0/1/2 | green |

{{bench:M7#slo_green}} green, {{bench:M7#slo_red}} red.

## 22.2 The two reds, and why they are the right two

**Embedding throughput.** The lexical index of 10k files takes {{bench:M7#scale_cold_s}} seconds — three
orders of magnitude under the bar. The same corpus *with* embeddings takes
{{bench:M7#scale_10k_dense_projection_s}} s, because the CPU embedder manages
{{bench:M7#embed_chunks_per_s}} chunks per second. The row said "10k files cold index < 60 s" without
distinguishing the two paths, and the difference between them is the whole budget.

This is not the engine being slow. It is a component choice (a 33M-parameter ONNX model on CPU, chosen in
chapter 8 for being small and offline) meeting a bar written before anyone had measured it. The fixes are
known and boring: quantise the model, batch across cores, or build embeddings lazily after the lexical index
is already servable.

**Query latency at scale.** Dense retrieval is an *exact* sweep — a matmul over the whole vector matrix,
because chapter 8 decided an ANN index was unjustified at 1,734 chunks. Cost is therefore linear in chunks:
{{bench:M7#p95_ms}} ms at {{bench:M7#query_chunks}}, projected {{bench:M7#p95_1m_projection_ms}} ms at 1M
against a 300 ms bar. The projection is a slope, not a measurement, and it says only one thing: *the crossing
point is somewhere between here and a million chunks.*

That is exactly the evidence chapter 8 said would be needed before adding an ANN index. It is now in the
repository, with a number.

## 22.3 The row that is easier to fake

Scale is the row where a project lies to itself most easily, because the number improves if you stop counting
the slow part. Three ways this table could have looked better than it is:

* report the lexical cold index as "the cold index" and drop the word *lexical* — the dashboard goes green
  and the user's first experience is a file that takes two minutes to become searchable;
* project 1M latency from a 4k-chunk measurement and present the projection as a measurement;
* drop the two failing rows and note them in an issue nobody reads.

The table above does none of those: both paths are measured, the projection is labelled a projection, and the
reds stay in the same table as the greens. That is the entire difference between an acceptance table and
decoration.

## 22.4 What the crash-safety row actually required

The cheap version of this row is "SQLite is transactional, so we are fine". The measured version kills the
indexer with `SIGKILL` a second into a 10,000-file run and then opens the database and runs the integrity
check: no orphan chunks, no FTS row without its chunk, no vector gap. It passes — because every write happens
inside one `BEGIN IMMEDIATE`/`COMMIT`, which was a design decision in chapter 12, not an accident.

The test is five lines and it is the only one of the eight rows that would have caught a plausible future
regression, since a second write path added outside the transaction would fail it immediately.

## 22.5 What ships, and what is carried

The amendment (ADR-0014) is that v1.0 ships when the **structural** rows are green and the performance rows
are green *or carried with their measured numbers and a plan*. That is a weaker claim than "all green", made
in writing, with the evidence that forces it.

Carrying two rows is not one kind of debt, and which milestone owns each depends on a single question: **does
the fix change a number this book has already printed?**

* The **embedding** row does not have to. Its symptom is "I cannot search for two minutes after I start", and
  that is fixed by serving the lexical index first and streaming vectors in behind it — no quantisation, no
  different model, not one ranking number moves. That ride-along belongs to v1.0 (M8), because it changes
  *when* a result is available, not *what* the result is.
* The **1M latency** row cannot avoid it. Its fix is an approximate index, and approximate retrieval is a
  recall trade: every ranking measured in chapters 8 through 18 came from an exact sweep. That is a milestone
  with its own holdout and its own recall bar (M9), not a performance patch smuggled into a release.

Putting both in one milestone would have produced the worst of both: a v1.0 gate that has to answer "does a
stranger get a result in ten minutes" *and* "is recall within two points of exact", and chapters 8–16 quietly
becoming historical.

The alternative — declaring victory and quietly re-scoping the bars — would leave the next reader to
rediscover all of this with worse data.

## 22.6 The one thing to remember

> An acceptance table is only worth having if a failing row is loud. Measure both paths, label projections as
> projections, and put the reds in the same table as the greens — then amend the bar in writing if the design
> genuinely cannot meet it, because the measurement that forces the amendment is more valuable than the green
> it would have bought.
