# 21. Two repositories, one index

A developer does not have "a repository"; they have six, and half the questions cross the boundary between
them. This chapter is about the schema decision that makes multi-repository search possible, and about the
two ways it quietly broke instruments that had been correct for single repositories.

## 21.1 The schema question

Every table so far assumed one root. `files.path` was `UNIQUE` — a decision that stops being true the moment
two repositories both contain `src/adapters.py`, which is not a hypothetical: it is what happens when a
project is split into services.

Schema v5:

```sql
CREATE TABLE repos (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,   -- "requests", "gin"
    root TEXT NOT NULL,
    indexed_at_ms INTEGER NOT NULL
);

files: repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
       UNIQUE (repo_id, path)      -- was UNIQUE (path)
```

Four consequences, each of which is a place the old code was wrong:

1. **A hit needs to say where it came from.** `Hit` gains `repo`, and the CLI prints `repo/path:span` only
   when the index holds more than one repository — so single-repo output stays greppable and unchanged.
2. **Incremental deletion must be scoped.** The old rule was "delete files not seen in this scan". With two
   repositories in one database, indexing repo B would delete every file of repo A. The scan is now scoped to
   the repo being indexed: another repo's files are not missing, they are simply not ours.
3. **Filters belong in the query.** `--repo` (repeatable) pushes into SQL for BM25 and into the post-filter
   for the dense sweep — the sweep has no concept of repos, so it over-fetches 4× and filters. Worth measuring
   rather than assuming; §21.3 does.
4. **`(repo, path)` is the identity.** Two repos sharing a path is normal, so anything keyed by path alone is
   a latent bug.

<figure class="book-figure">{{#include ../figures/21-repo-scoped-path.svg}}</figure>

*Figure 21.1 — the second repository added a column, not a case: once every row is keyed by `(repo, path)`, the query
can be scoped before ranking and each instrument can count one repository.*

## 21.2 The two instruments that were wrong

**Coverage said 134%.** `coverage_report(conn, root)` scanned one root but counted *all* indexed files, so
with two repos in the database the numerator included the other repo: `160/119 files chunked, i.e. 134%`. The
instrument was not sloppy; it was written when "the index" and "the root" were the same thing. It now resolves
the repo from the root (or the single repo in the database) and scopes every count.

**Boundary integrity merged two files.** `boundary_integrity` grouped spans by `f.path`. For two repos with a
common path it merged their spans and reported overlaps that did not exist — a false positive, which is worse
than a false negative because it makes the check untrustworthy. It now keys by `(repo, path)` and reads each
file from its own repository root.

Both fixes are visible in the numbers: coverage went from `134%` to `100%` on gin, and boundaries from
`ok=False, overlaps=1` to `ok=True`.

> Instruments built for one deployment quietly encode that deployment. The moment the shape changes, the
> numbers they produce are wrong in a direction that looks *better* (a ratio above one is impossible, and easy
> to skim past) or *worse* (an overlap that is not there). Both are reasons to run every instrument after every
> schema change, not just the suite.

## 21.3 What multi-repo costs, measured

Two repositories in one index — `requests` (Python, 94 files) and `gin` (Go, 119 files) — {{bench:M7#repos}}
repos, 4,046 chunks:

| scoring the Python golden set | hit@5 |
|---|---:|
| single-repo index (M5 baseline) | {{bench:M5#hit_at_5.structural}} |
| two repos, filtered with `--repo requests` | {{bench:M7#hit_at_5.requests_multirepo}} |
| two repos, no filter | {{bench:M7#hit_at_5.requests_unfiltered}} |

The unfiltered number is {{bench:M7#hit_at_5.requests_unfiltered}} for a Python question in an index that also
contains Go — Go chunks compete for the top slots and a few of them win. That is not a bug; it is what
"search everything" means. The filter restores within-a-question of the single-repo result, and the gap
between filtered and unfiltered *is* the value of the filter.

A one-question difference on {{bench:M7#go_rows}}–32 rows is inside the noise of this instrument, and saying
so is part of the measurement: the claim is "the filter matters and multi-repo costs almost nothing", not
"multi-repo is free".

## 21.4 Cross-language search, honestly

With both repos indexed, `find ServeHTTP` returns Go code and `find should_strip_auth` returns Python — the
retrieval machinery is language-agnostic, because it works on chunks and embeddings, not on syntax. What is
*not* language-agnostic is the query. A user who types a Go identifier into a mixed index gets Go results; a
user who types a vague English question gets a mix, and no amount of schema work fixes that. The fix is a
query-level choice (`--repo`, or a per-repo tool call in an agent), which is why the MCP server's `find` tool
takes no repo argument by default and the CLI's flag is explicit.

## 21.5 The one thing to remember

> Making one index serve many repositories is a schema change with three quiet obligations: every row needs a
> parent, every deletion needs a scope, and every instrument needs the same idea of "the files I am talking
> about". Miss one and the numbers get *more* plausible, not less.
