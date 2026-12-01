# 11. What does "changed" mean?

M1 through M3 made a decision at the granularity of a file: if the file's hash changed, every chunk of
it was rebuilt. For a 40-line function in a 600-line module, that decision is off by an order of
magnitude. This chapter is about the identity question underneath it.

## 11.1 Line numbers are the first thing an edit destroys

The obvious way to recognise a chunk is by where it sits: `sessions.py:154-178`. It is also the worst,
because insertion at the top of a file shifts every span below it. One comment line inside `alpha`
renumbers `beta` and `gamma`, and any positional identity declares all three stale.

That is not a corner case. It is what editing a file *is*: the line numbers are a consequence of the
text, not a property of it.

## 11.2 Three candidate identities

| identity | survives an edit above it? | survives a rename of the symbol? | distinct for duplicate bodies? |
|---|---|---|---|
| `(path, ord)` | no | yes | yes |
| `(path, body hash)` | yes | yes | **no** — two identical functions collide |
| `(path, body hash, symbol)` | yes | **no** | yes |

<figure class="book-figure">{{#include ../figures/11-identity-three-ways.svg}}</figure>

*Figure 11.1 — the same edit seen through each candidate key: a line-range identity re-issues most of the file for
an insertion nobody asked to re-embed, while a body hash holds every id still.*

The chosen key is the third. Each column is a real cost:

* **Body hash survives** a line shift, which is the whole point.
* **Symbol must be in the key** because it is in the *embedded text* (`embedding_text` is
  `"{path} {symbol}\n{body}"`). Reusing a vector after a function is renamed would keep an embedding
  that describes the old name — cheap, wrong, and invisible until a query uses the new one.
* **Duplicates** are matched in document order rather than by a set, so two identical functions keep
  their ids across runs instead of swapping them arbitrarily.

## 11.3 The bookkeeping nobody sees

Reuse means an existing row changes its `ord`: the chunk moved from position 4 to position 3 because a
function above it was deleted. `chunks` has an index on `(file_id, ord)` but no uniqueness constraint,
which is deliberate — a transaction may pass through a transient colliding state as long as it commits
clean. The integrity check asserts the committed state:

```
checks["duplicate_ord"] = 0
```

Three more things are easy to forget when a chunk is reused or dropped, and each one is a class of bug:

| what | reused chunk | new chunk | dropped chunk |
|---|---|---|---|
| `chunks` row | UPDATE position | INSERT | DELETE |
| `chunks_fts` row | untouched | INSERT | DELETE by rowid |
| `chunk_vectors` row | untouched | embed + INSERT | cascade from the row delete |

The FTS table is the one that goes wrong quietly: a stale row keeps matching a chunk that no longer
exists, and search returns a hit that cannot be rendered. `verify()` counts `missing_fts_rows` and
`orphan_chunks` for exactly this reason.

## 11.4 What still costs a full re-embed, on purpose

Reuse is not free everywhere, and pretending otherwise would be the lie this milestone is trying to
avoid:

* **Renaming a function** changes its symbol, so its embedding text changed. One chunk re-embeds.
* **Moving a file** changes its path, which is also in the embedded text, so the whole file re-embeds.
  The alternative — reusing vectors from the old path — would silently keep the old path in the
  semantics of every chunk.
* **Changing `max_chars`** changes the chunking itself. Nothing is reusable, and the index is rebuilt.
  That is why the parameter is stored in `meta` and not left to chance.

## 11.5 The one thing to remember

> Identity is the whole design. If a chunk is identified by *where* it is, every edit invalidates
> everything below it; if it is identified by *what it is* — content plus the fields that participate in
> its meaning — then an edit invalidates one chunk.
