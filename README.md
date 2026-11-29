# Search over Source

**Building a code retrieval engine, decision by decision.**

Most material on code search explains how to embed a repository and query a vector store. That is one
option among several, and on code it is often not the best one. This book takes the opposite approach:
it documents *why* each part of a code retrieval engine is built the way it is — what was measured,
what broke, what the alternative would have cost — against a working engine you can read end to end.

The engine is **[stope](https://github.com/yusiwen/stope)**: offline, one SQLite file, incremental,
Apache-2.0. Every number in every chapter comes from a benchmark that the engine emits itself, over a
corpus you can clone.

## Status

The engine is at **M1** (BM25 retrieval, 32-query symbol-level golden set, 44 ms index over 94 files).
The chapters under `ch02`–`ch04` are first drafts and carry the measurements from that milestone. The
remaining chapters are written against the milestone that produces their numbers — this repository
contains no chapter whose claims the engine cannot yet support.

| Milestone | Engine state | Chapters |
|---|---|---|
| M0 | skeleton, instruments stubbed | ch01 |
| **M1** | **scan + chunk + SQLite + BM25, golden set, coverage, incremental equivalence** | **ch02–ch04** |
| M2 | tree-sitter chunking, coverage ≥ 95% | ch05–ch07 |
| M3 | dense retrieval + fusion | ch08–ch10 |
| M4 | chunk-level incremental + equivalence proof | ch11–ch13 |
| M5 | context expansion, rerank decision | ch14–ch15 |
| M6 | MCP server, agent workflow | ch16–ch18 |
| M7 | second language, multi-repo, SLO | ch19–ch21 |
| M8 | v1.0 | ch22–ch24 |

## How a chapter is built

Every chapter has the same six parts, in this order:

1. the failure scenario, with real output
2. the naive implementation (20–60 lines, runs)
3. the data on which it breaks
4. why it breaks (one diagram)
5. the better implementation, as a diff
6. the acceptance test, and the one thing to remember

Numbers are never typed into prose. They appear as `{{bench:M1#hit_at_5.bm25}}` and are injected from
the engine's benchmark output at build time, so a paragraph cannot drift away from the data it cites.
`scripts/lint_numbers.py` fails the build when a decimal appears outside a code fence without a
placeholder.

## Reading the code

Each chapter directory carries a `sync.toml` pinning the engine commit it describes:

```toml
tool_commit = "3b27842"
milestone = "M1"
number_keys = ["hit_at_5.bm25", "hit_at_5.rg", "mrr.bm25", "p95_ms"]
```

Check that commit out of `stope` and the chapter's claims are reproducible, including the numbers.

## License

Text: CC BY-SA 4.0 (see `LICENSE`). Code quoted from the engine: Apache-2.0.
