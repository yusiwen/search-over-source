# 5. A chunk is not a unit of meaning

Chapter 3 left four misses that had nothing to do with ranking: the answering *file* was in the top
results, the answering *function* was not. This chapter is about the object those misses indict — the
chunk — and about the model that replaces a paragraph window.

## 5.1 What the window chunker actually produced

The M1 chunker split on blank lines and merged until roughly 1,200 characters. It was easy to justify:
no parser, no dependencies, deterministic, and it produced line-accurate spans. It also produced this:

```
q02  expected src/requests/sessions.py:76-84    got src/requests/sessions.py:505-515
q05  expected src/requests/sessions.py:186-194  got src/requests/sessions.py:817-824
q10  expected src/requests/adapters.py:239-247  got src/requests/adapters.py:483-508
q19  expected src/requests/models.py:257-265    got src/requests/models.py:272-275
```

Two ways to make this failure, and the window chunker manages both:

* **It merges across boundaries.** The end of one function and the start of the next become a single
  chunk whose "topic" is neither. A query about the first function retrieves a chunk that is half about
  something else.
* **It splits one unit into competitors.** An 80-line method becomes four chunks. The one holding the
  `def` line and the docstring competes against the one holding the body, and the body usually repeats
  the query's words more often — so the *worse* chunk wins.

## 5.2 Three questions a chunk has to answer

A chunk is only useful if it can answer all three:

| Question | Why it matters | Window chunker |
|---|---|---|
| **What code is this?** | The reader (or the model) must be able to name it | no |
| **Where does it start and end?** | It must map to a range a tool can open | yes, by line |
| **Does it belong to a definition?** | Ranking and citation want a symbol, not a slice of prose | no |

<figure class="book-figure">{{#include ../figures/05-window-vs-symbol.svg}}</figure>

*Figure 5.1 — the same region cut two ways: a fixed window puts the `except` clause in the next chunk, a symbol
chunk keeps the whole function and knows its name.*

The third question is the one that pays. A chunk that knows it is the body of `Session.send` can be
matched by its symbol path, cited as `Session.send`, expanded to its siblings, and deduplicated against
another chunk of the same symbol. A window chunk can do none of that, no matter how good the scorer. That splitting on syntax is worth measuring
rather than merely tidier is the claim {{cite:cast}} makes for retrieval over code; chapter 7 is where this book
tests it for search.

## 5.3 The model we settled on

```
file
├── module chunk            imports, constants, module docstring
├── function chunk          the whole function, including nested defs
├── class chunk             the class header: decorators, class line, docstring, class-level code
│   ├── method chunk        one per method (qualified name: Class.method)
│   └── class gap chunk     class-level statements/comments between methods
└── module chunk            anything after the last definition
```

Two decisions in that tree are worth defending, because both look like shortcuts:

**A class is not one chunk.** Chunking the whole class would also chunk every method inside it, so the
same lines would appear in the index twice — spending two of the five top-k slots on identical text.
Instead the class contributes its *header*, and each method is its own chunk.

**A function keeps its nested definitions.** A function with an inner `def` could be split around it,
but then the unit the reader came for is gone. The inner definition is *inside* the chunk, and that is
correct: nobody asks "show me the inner helper, not its closure".

## 5.4 What the new chunker had to preserve

The window chunker, for all its faults, had one property the new one had to keep: **nothing is
unreachable.** Every non-blank line of a parsed file must live in exactly one chunk. That is now a
machine check rather than an intention — and it is the check that caught two real defects in the first
version of this code (chapter 6).

## 5.5 The one thing to remember

> Chunking is not preprocessing, it is the definition of the retrieval unit. Change the unit and you
> change what "the right answer" even means — which is why it is measured with boundaries and coverage,
> not with a score.
