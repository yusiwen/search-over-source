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

**Nine milestones closed, twenty-eight chapters written.** Each part of the book is three chapters, one gate
and one benchmark; a chapter may not describe an engine state that does not exist.

| Milestone | Engine state | Chapters | Part |
|---|---|---|---|
| — | the scope statement: who the book is for, the two corpora | ch01 | 0 |
| M1 | scan + chunk + SQLite + BM25, golden set, coverage, incremental equivalence | ch02–ch04 | I |
| M2 | tree-sitter chunking on the Query API, coverage ≥ 95% | ch05–ch07 | II |
| M3 | dense retrieval + hybrid fusion, and the gate it forced me to rewrite | ch08–ch10 | III |
| M4 | chunk-level incremental reuse + the equivalence proof | ch11–ch13 | IV |
| M5 | structural reranking, one parameter and a floor | ch14–ch16 | V |
| M6 | MCP server, the resident process, the friction test | ch17–ch19 | VI |
| M7 | a second language, multi-repo, the SLO table | ch20–ch22 | VII |
| M8 | installable, lazy dense indexing, `doctor` | ch23–ch25 | VIII |
| M9 | approximate retrieval, with its recall measured | ch26–ch28 | IX |

ch01 states the scope rather than reporting a milestone, so it sits in **Part 0 · Before you start**, behind a
landing page. Part I therefore opens on M1's three chapters.

What is still owed is written down rather than implied: four open gaps — dense indexing throughput, the size of
the Go golden set, performance figures from a single machine, and multi-repository behaviour verified on only two
repositories.

## Building the book

The source beside `book.toml` is the *input* to a build, not a directory mdBook can read directly: chapters carry
`{{bench:Mx#metric}}` placeholders and `<!-- facts: name -->` table markers, and mdBook understands neither.
`scripts/build_book.py` renders both into `build/src`, generates `SUMMARY.md` from the chapter headings, and
copies chapter markdown — and nothing else — so `sync.toml`, `contract/` and `scripts/` never reach the site.

```bash
bash scripts/verify_book.sh          # the gate: lint, facts, build, page count, offline assets, links, print
bash scripts/mdbook.sh serve --open  # live preview at http://localhost:3000
```

Citations work the same way as numbers and tables: a chapter writes `{{cite:key}}`, the build renders a short name
linking to the References page, and the gate refuses a citation whose entry does not exist — and refuses an entry no
chapter cites. `facts/references.toml` carries, for every entry, the sentence *what this book took from it*; a
citation that only names a topic is a way of not saying anything. The page itself is generated, so it cannot list a
paper the book stopped using.

Every figure is also listed, with the claim it carries and the benchmark it was built from, in the generated
appendix at `appx/figures.md` — produced by `scripts/figures_index.py` from the chapters themselves, so it cannot
disagree with them about how many figures there are. Three more appendices are generated and gated the same way:
the glossary, the sample-corpus recipe, and the per-chapter pin table.

Figures are inline SVG included from `figures/` (hand-authored) or generated into it from the benchmark files
(`facts/figures.toml` + `scripts/figures.py`), so a picture cannot quote a number the evidence does not have.
`FIGURES.md` carries the plan and the status — 22 figures, all drawn — and `figures/README.md` the conventions.

mdBook is pinned in `.mdbook-version` and fetched by `scripts/mdbook.sh`; `book/` and `build/` are untracked. CI
runs the same `verify_book.sh` before it publishes, so "green locally" and "green in CI" are one gate rather than
two that can drift apart.

The site publishes to GitHub Pages at <https://yusiwen.cn/search-over-source/>. `site-url` in `book.toml` must
equal the repository name, or the 404 page and its assets resolve against the wrong prefix.

### Numbers cannot be typed

Chapter prose may not carry a decimal literal. A number is either a `{{bench:…}}` placeholder resolved from
`facts/benchmarks/*.json`, or it lives inside a table generated from `facts/tables.toml`. Tables whose rows are
arguments rather than data — the acceptance table in ch22, the ledger in ch28 — stay hand-written: their numbers
are placeholders too, and moving the reasoning into a data file would only move it away from the reader.

`facts/benchmarks/` is a vendored copy of the umbrella repository's evidence, because CI cannot read a private
repository. `scripts/verify_book.sh` diffs the copy against the source whenever the source is checked out beside
this one, so a stale copy fails the gate instead of publishing numbers the project no longer stands behind.

## How a chapter is built

Every chapter has the same shape, in this order:

1. the failure scenario, with real output
2. the naive implementation (20–60 lines, runs)
3. the data on which it breaks
4. why it breaks (one diagram or one table)
5. the better implementation, as a diff
6. the acceptance test, and the one thing to remember

## Reading the code

Each chapter directory carries a `sync.toml` pinning the engine commit it describes:

```toml
tool_commit = "3e4b9cd"
milestone = "M9"
number_keys = ["ann_p95_ms_1m", "ann_recall_at_10_1m"]
```

Check that commit out of `stope` and the chapter's claims are reproducible, including the numbers.

## License

Text: CC BY-SA 4.0 (see `LICENSE`). Code quoted from the engine: Apache-2.0.
