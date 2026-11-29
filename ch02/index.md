# 2. Three failures of grep

Every code search story starts with grep, because grep is almost perfect. It is fast, it is exact, it
has no index to go stale, and every engineer already knows it. Any tool that asks to replace it has to
answer a question grep cannot.

This chapter is not an argument that grep is bad. It is an argument, with measurements, that grep
answers a *different question* than the one people are usually asking.

## 2.1 What grep actually did on the corpus

The reference corpus for the whole book is `psf/requests` at `3c7baaa` — 130 tracked files, 94 of them
worth indexing after the scanner removes binaries, keys and vendored trees. Small enough to reason
about by hand, real enough that its structure is not a toy.

We wrote 32 questions a colleague would actually ask, and for each one noted the file and the line span
that answers it. Then we ran ripgrep, taking up to four content words per question:

| | measured |
|---|---|
| Questions whose answering file ripgrep lists at all | {{bench:M1#found_rate.rg}} |
| Files ripgrep lists per question, on average | {{bench:M1#mean_files_listed.rg}} |
| Rank of the answering file in ripgrep's own listing (hit@5) | {{bench:M1#hit_at_5.rg}} |

That first number is the honest tribute to grep: **it found the file every single time.** Nothing was
missing. The second number is the problem. Sixty-five files per question, in traversal order, with the
answering file somewhere inside — and the third number says it is usually not in the first five.

This is the first failure, and it is not about recall:

> **Failure 1 — grep has no ranking.** It answers "does this pattern occur", not "which of these places
> answers my question". When 65 files match, the human does the ranking, one file at a time.

## 2.2 The second failure: a file is not a unit of thought

When you open one of ripgrep's 65 hits, the screen shows a line. The question is about a *function* —
its signature, its docstring, the two branches that decide the behaviour — and those live 60 lines
apart. grep can show the line; it cannot show the unit.

> **Failure 2 — grep has no notion of a chunk.** Line matches are not addressable units that can be
> ranked, deduplicated or handed to a model. Everything downstream of grep has to re-parse what grep
> just split.

## 2.3 The third failure: the words are not in the code

The questions in the golden set are written the way people speak: *"how does requests decide whether to
strip the authorization header on a redirect"*. The function that answers it is called
`should_strip_auth`, in a mixin named `SessionRedirectMixin`. Three of the question's most
informative words — "decide", "authorization", "redirect" — appear in the docstring if you are lucky,
and nowhere at all if you are not.

> **Failure 3 — grep can only match what someone typed.** It has no way to bridge "how does it decide"
> and `should_strip_auth`.

The three failures are ordered by cost, and that order matters for the rest of the book: ranking can be
attacked with a lexical scorer (the rest of this milestone), units need a parser (part 2), and the
vocabulary gap needs either semantics or a smarter blend of signals (part 3).

## 2.4 The naive fix, and how far it gets

The obvious move is to keep grep's matching but add a ranking function over it. SQLite ships one: FTS5
with BM25, and it costs about forty lines to wire up.

```python
# docs/naive/ch02.py — the whole retrieval layer of M1
def search(conn, query, k=10):
    terms = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", query)
    match = " OR ".join(f'"{t}"' for t in terms)          # quoted OR, never AND
    return conn.execute(
        "SELECT c.path, c.start_line, c.end_line, bm25(chunks_fts) AS rank"
        " FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid"
        " WHERE chunks_fts MATCH ? ORDER BY rank LIMIT ?",
        (match, k),
    ).fetchall()
```

Two decisions in those four lines are worth more than the code:

* **OR, not AND.** BM25 already rewards documents that contain more of the query's terms. An `AND`
  throws away every result missing one word of a natural-language question — which is most of them.
* **Quote every term.** FTS5 has its own query grammar (`NEAR`, `*`, `^`, `-`). A user's question is not
  that grammar. Quoting turns arbitrary text into a safe expression, and turns an identifier like
  `get_session` into an adjacent-token phrase, which is exactly the precision an identifier deserves.

On the same 32 questions, this naive layer reaches hit@5 = {{bench:M1#hit_at_5.bm25}} and MRR =
{{bench:M1#mrr.bm25}}, at p95 = {{bench:M1#p95_ms}} ms per query over 2,187 chunks. Against ripgrep's
{{bench:M1#hit_at_5.rg}} that looks like a victory. It is not, yet — and chapter 3 is about what the
number hides.

## 2.5 The one thing to remember

> grep's weakness is not recall, it is ranking: it hands you every file and leaves the sorting to you.
> Anything that sorts is already worth building — and anything that sorts has to be measured against
> the same questions, or the argument never ends.
