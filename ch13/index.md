# 13. The cost of a keystroke

Chapter 11 chose an identity; this chapter pays for it, in the only currency that matters — chunks
embedded and milliseconds spent.

## 13.1 The measurement

Twenty one-line edits, each inserted inside a function in a different file of the sandbox, re-indexed
after every edit. Both granularities run over the same edits, in their own copy of the tree:

| | chunk granularity | file granularity (M1–M3) |
|---|---:|---:|
| chunks in the files edited | {{bench:M4#chunks_in_touched.chunk}} | {{bench:M4#chunks_in_touched.chunk}} |
| chunks actually embedded | **{{bench:M4#chunks_embedded.chunk}}** | {{bench:M4#chunks_embedded.file}} |
| re-embedding ratio | **{{bench:M4#reembed_ratio.chunk}}** | {{bench:M4#reembed_ratio.file}} |
| mean time per edit | {{bench:M4#mean_ms.chunk}} ms | {{bench:M4#mean_ms.file}} ms |
| p95 time per edit | {{bench:M4#p95_ms.chunk}} ms | — |

{{bench:M4#ratio_speedup}} times fewer embeddings for the same edit. The p95 tells the honest tail: some
edits land in a module chunk as well as the function chunk, so the cost is not always exactly one.

Two representative rows from the run, taken as they came:

```
src/requests/models.py    73 chunks in file   1 embedded   112 ms
docs/conf.py              57 chunks in file   1 embedded    24 ms
```

A 73-chunk module changes one function; 72 chunks keep their vectors.

<figure class="book-figure">{{#include ../figures/13-keystroke-cost.svg}}</figure>

*Figure 13.1 — the same edit under two identities: a file-hash key pays for every chunk of a touched file, a
content-addressed key pays only for the chunks whose text changed.*

## 13.2 What costs nothing, and surprised me

An edit that only *shifts* lines — insert a line at the top, delete a blank line, re-indent a block —
embeds **zero** chunks. Every span below the edit changes; no chunk's content does. That is the whole
argument for content-addressed identity, and the test asserts it directly:

```python
stats = index_repo(repo, conn)
assert stats.chunks_embedded == 1             # only the edited function is new
for sha in survived:                          # everything that merely moved
    assert before[sha] == after[sha]          # kept its row id — and its vector
```

That is `tests/test_reuse.py::test_line_shift_keeps_ids`, verbatim.

Under the M1–M3 rule the same shift re-embedded the entire file, because the file hash changed and the
file hash was the only thing being consulted.

## 13.3 What still costs everything

Reuse is bounded by the identity chosen in chapter 11, and the boundaries are worth naming before a user
finds them:

| change | cost | why |
|---|---|---|
| edit inside a function | 1 chunk | content-addressed |
| pure line shift | 0 chunks | content unchanged |
| rename a function | 1 chunk | the symbol is in the embedded text |
| move/rename a file | whole file | the path is in the embedded text |
| change `max_chars` | whole index | the chunking itself changed |
| edit that pushes a chunk past `max_chars` | that chunk splits, so its parts are new | the split is a content change |

The last row is the one that bites in practice: a function that grows past the limit stops being one
chunk, and its successor pieces have no ancestors to reuse. The index is still correct — that is what the
equivalence property in chapter 12 guarantees — it is just expensive for that one edit.

## 13.4 Why not reuse harder

The obvious next optimisation is to reuse *tokens*: embed only the changed region of a chunk. It was not
done, and the reason is structural rather than lazy. An embedding is a function of the whole text; there
is no way to update it from a diff without a model that supports incremental state (a transformer whose
prefix states can be cached and replayed). That is a different architecture — the one `cocoindex` and
similar tools explore — and it trades a simple, verifiable rule ("same content, same vector") for a
complex one whose failures are invisible.

The honest summary: at chunk granularity the cost of a keystroke is *one embedding*, and the remaining
avenue is to make that embedding cheaper (a smaller model, a distilled one, a batched warm process),
not to avoid computing it.

## 13.5 The one thing to remember

> Incremental indexing is not about being fast; it is about invalidating as few things as possible. Once
> the invalidation set is one chunk, the speedup is a consequence — {{bench:M4#ratio_speedup}} times in
> this measurement — and the correctness argument is the same one you already had to write.
