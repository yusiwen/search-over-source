# 1. Reader, scope, and the two corpora

This chapter says who the book is for, what it refuses to cover, and — most unusually for a book — which
two repositories every number in it comes from.

## 1.1 Who this is for

You have built backend systems, read a stack trace to the bottom, and used `grep` for a decade. You have
probably added an embedding model to a document search once and found it either magical or useless, with
no way to tell which. You do not need an introduction to cosine similarity; you need to know when it
earns its cost on code.

You are not expected to have written a parser, a database, or an evaluation harness. You are expected to
care that the number went up for a reason.

## 1.2 What this book is not

- **Not an information-retrieval textbook.** The IR theory that matters is introduced where a decision
  needs it, with a citation, and not before.
- **Not a tour of vector databases.** The engine uses SQLite on purpose; alternatives are discussed as
  trades, not as catalogue entries.
- **Not a tutorial on prompting an LLM to search.** The agentic signal is chapter 16 onwards, and it is
  measured like everything else.

## 1.3 The engine this book is about

[`stope`](https://github.com/yusiwen/stope) — offline, one SQLite file {{cite:sqlite-fts5}}, incremental, Apache-2.0. It is
small enough to read in an afternoon and real enough that the numbers in these chapters came out of it.
Every chapter pins the commit it describes in `sync.toml`; every number is injected from the engine's own
benchmark output.

## 1.4 The two corpora

<!-- table: mixed — two corpora described in prose; the two sizes that come from a benchmark are placeholders and the repository's own file count is a fact you can check with git ls-files -->

| Corpus | Size | Role |
|---|---|---|
| `psf/requests` @`3c7baaa` | 130 tracked files, {{bench:M8#files}} indexed, {{bench:M1#chunks}} chunks | the reproducible baseline; small enough to check by hand |
| A private wiki export | ~2,400 markdown files, 577 MB, CJK paths, unbalanced parentheses in directory names | stress test; **never quoted, only aggregated** |

The first corpus is where every published number comes from — you can clone it and reproduce the run.
The second exists because a clean corpus is a liar: it never contains a directory named
`垃圾回收-(gc---garbage-collection` or a 26 MB PDF sitting next to a markdown file. Where the second
corpus changes a conclusion, the book says so and reports the aggregate, never the content.

## 1.5 How to read a chapter

Six parts, always in the same order: the failure, the naive implementation, the data that breaks it, the
mechanism, the better implementation as a diff, and the acceptance test. If you only have five minutes,
read parts 1 and 6.

## 1.6 The one thing to remember

> A book about retrieval is a book about measurements. If a chapter cannot show you a number, it is an
> opinion with a section heading.
