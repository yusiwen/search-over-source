# Search over Source

**A code retrieval engine, built decision by decision.**

Every other page in this book assumes this one. It says what the book is, what it refuses to be, and what you
need on disk before chapter one means anything.

## The claim

Most material on code search explains how to embed a repository and ask a vector store for neighbours. That is
one option among several, and on code it is often not the best one — but the only way to know is to measure, and
measurement is exactly what the genre leaves out.

This book documents the other half: for each part of the engine, what was tried first, what the numbers said, what
broke, and what the alternative would have cost. It is written against a working engine you can read end to end,
and every number in it was produced by that engine's own benchmark run over a corpus you can clone.

## The shape of it

Nine parts, three chapters each. A part is one question and one milestone: an engine state that exists, a gate
that judges it, a benchmark that records what it measured. No chapter describes a capability the engine does not
have, and no number appears in prose that a benchmark did not emit.

| Part | The question it answers |
|---|---|
| 0 · Before you start | Who this is for, and the two corpora |
| I | Why grep is not enough |
| II | What a unit of code is |
| III | One ranking out of several |
| IV | What "changed" means |
| V | The top of the list |
| VI | The tool as a surface |
| VII | More code, more repositories |
| VIII | Into someone else's hands |
| IX | A million vectors, and the ledger |

## The engine

[stope](https://github.com/yusiwen/stope) — offline, one SQLite file, incremental, Apache-2.0. It exposes a CLI,
an MCP server and a Python library, and it emits its own benchmarks. Install it and index a repository:

```bash
uv tool install --from git+https://github.com/yusiwen/stope stope
stope index ~/code/requests
stope find "where does a session retry on connection errors" -k 5 --explain
```

Each chapter directory carries a `sync.toml` pinning the engine commit it describes, so a claim in a chapter can
be reproduced against the exact code that produced it.

## How to read it

Read Part 0, then one part at a time. Each part ends with the acceptance table for its milestone — the rows that
passed, the rows that did not, and the reasoning behind both. If you only want the conclusions, the acceptance
tables and the final chapter's ledger are the shortest honest path; if you want to rebuild the engine, the
chapters are ordered so that each one's code depends only on the ones before it.

Two conventions are load-bearing and worth knowing before you notice them: a **number** in this book is always a
placeholder rendered from a benchmark at build time, and a **table** whose rows are data is generated the same
way. Where a row is an argument rather than a datum, it stays hand-written and says so.

## License

Text: CC BY-SA 4.0. Code quoted from the engine: Apache-2.0.
