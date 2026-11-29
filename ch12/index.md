# 12. Reuse without lying

An incremental index is a cache of a computation, and every cache can be wrong. The only question that
matters is whether *wrongness is detectable*. This chapter is the property that makes it detectable, and
what changed when the vector table joined it.

## 12.1 The property, stated once

> After any sequence of edits, the incremental index contains exactly what a full rebuild would contain —
> same paths, same ordinals, same spans, same content hashes, same vectors.

Ids may differ between the two databases (a rebuild numbers rows in its own order); content may not. So
the comparison is over *identity, not row numbers*, which is why both fingerprints are keyed by
`(path, ord, content hash)`.

The second half — same vectors — is new at M4. It is also the half that could have been skipped, and
skipping it would have been a silent hole: reuse is precisely the code path that decides *not* to
recompute an embedding, so "the vectors are still right" is the claim under suspicion.

## 12.2 Why a tolerance and not equality

The check is `max |Δ| ≤ 1e-4`, not `==`. Two runs of the same ONNX model on the same machine produce
identical float32 output in practice, but the guarantee is not something the tool controls: a different
batch composition, a different thread count or a different onnxruntime build can move the last bits.
State the tolerance and defend the number:

> 1e-4 is far below any difference that changes a ranking (cosine gaps between candidates are orders of
> magnitude larger on this corpus) and far above float32 accumulate noise.

An equality assertion here would fail for reasons unrelated to the property, and a test that fails for
unrelated reasons gets deleted.

## 12.3 The mutation harness

The property is checked by doing damage, not by reasoning about code paths. Six mutation kinds, applied
in random order to a copy of the corpus:

| mutation | what it stresses |
|---|---|
| `create` | new file, new chunks, new vectors |
| `edit` | chunk reuse, span shifts |
| `rename` | file identity (path is in the embedded text) |
| `delete` | cascade: chunks, FTS rows, vectors |
| `empty` | a file with zero chunks |
| `newdir` | directory creation, `__init__.py` edge case |

After {{bench:M4#edits}} edits the incremental index and a fresh rebuild are compared on content and
vectors, and the incremental one is also run through `verify()` — because an index that matches content
while carrying orphan FTS rows is still broken.

The harness runs with the **hashing backend** in CI. That is not cheating: the property is about the
update *algorithm*, and a deterministic 384-dimensional stand-in exercises exactly the same branches
while taking milliseconds and needing no network. The real model is used where the question is quality
(M3) or cost (M4's benchmark), not where it is bookkeeping.

## 12.4 What the property has already caught

Three defects, all of the same family — *a counter that described the old code path*:

* reused chunks were counted as "written", making the benchmark claim file-granular behaviour was
  chunk-granular;
* dropped chunks were not counted when a file was deleted, so the removal path looked free;
* `stats.chunks_reused` did not exist because the field is called `reused_chunks` — caught instantly by
  a test, which is why the tests assert on counters rather than on timing.

None of these would have produced a wrong *answer* from `find`. All of them would have produced a wrong
*claim* in a benchmark, which in this project is the same thing.

## 12.5 The one thing to remember

> Incremental correctness is not something you reason your way to; it is something you assert, over a
> randomised mutation sequence, including the tables you did not write this week — especially those.
