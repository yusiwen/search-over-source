# 6. Parsing is a contract with the file

The chunk model of chapter 5 needs to know where functions begin and end. That is a parser, and a parser
is where a retrieval engine stops being a search engine and becomes a tool that touches every file in a
repository — including the ones it will mis-parse.

## 6.1 tree-sitter, and the rule about walking nodes

tree-sitter {{cite:tree-sitter}} gives incremental, error-tolerant parsing for hundreds of languages with prebuilt grammars,
and its Python bindings are what this engine uses. The temptation is to write:

```python
# do not do this
for node in tree.root_node.children:
    if node.type == "function_definition":
        ...
        for child in node.children:      # and then recurse
            ...
```

This is where a Python-based indexer dies. Walking a few million nodes in Python costs 10–50× what the
same walk costs in C, and the cost is invisible on a 30-file test corpus.

The rule this project adopted (ADR-0009, rule 1) is mechanical:

> Matching is done by tree-sitter's **Query API** in C. Python may inspect *captured* nodes only —
> `child_by_field_name`, span positions, and a bounded ancestor chain for names. No recursive traversal.

The query is four lines and finds every definition in the file:

```
(function_definition) @def
(class_definition) @def
```

Everything else — which nodes to keep, how to slice them, how to name them — is decided from the
capture list, not from a walk.

## 6.2 The awkward cases, and what each one costs

| Case | Naive handling | What the engine does |
|---|---|---|
| Decorated function | span starts at `def`, losing `@decorator` | span starts at the decorator (`decorated_definition`) |
| Method in a class | name is `send`, ambiguous | qualified name `Session.send` via bounded ancestor chain |
| Nested function | emitted twice, or lost | kept inside the enclosing function, not emitted separately |
| Class with methods | whole class chunk duplicates every method | header chunk + per-method chunks |
| Class-level comment between methods | belongs to no definition → **lost** | class-gap chunk, attributed to the class |
| File with a syntax error | skipped, or whole file dropped | chunked from what parsed, `status=degraded`, counted |
| Language without a grammar | skipped | paragraph fallback, `status=fallback`, counted |

The row in bold is not hypothetical. It is the defect the boundary check found in the first version of
this chunker: `# Copy is required`, a single comment sitting between two methods of
`CaseInsensitiveDict`, was in no chunk at all. A human searching for that comment would have found
nothing, and no score would have moved.

## 6.3 Boundary integrity: the check that replaces good intentions

"It lands on syntax nodes" is not testable. This is:

> For every parsed file, the chunks' line spans must not overlap, and every line not covered by a chunk
> must be blank.

<figure class="book-figure">{{#include ../figures/06-boundary-holes.svg}}</figure>

*Figure 6.1 — the two ways a span can be wrong, and why neither shows up in a query: a hole is unreachable text, an
overlap is text counted twice.*

Overlap means text is counted twice. A hole means text is unreachable. Running that check on the
reference corpus (36 Python files) produced exactly two holes, both real, both fixed:

```
src/requests/structures.py:88        a comment between two methods
tests/test_structures.py:16..70      module-level statements between decorated defs
```

After the fix: `boundary_ok` = {{bench:M2#boundary_ok}}, 0 overlaps, 0 holes, over all 36 parsed files.

## 6.4 Degraded, not dropped

A parser that silently drops the files it cannot handle is worse than no parser, because the index looks
complete. Every file therefore carries a status, and the status is part of the coverage report:

* `parsed` — clean tree
* `degraded` — tree-sitter reported errors; the file is chunked from whatever parsed
* `fallback` — no grammar for the language; paragraph windows

On the reference corpus: {{bench:M2#chunks_function}} function chunks, {{bench:M2#chunks_class}} class
chunks, and coverage of the languages we claim to parse at {{bench:M2#coverage.files}}.

## 6.5 The one thing to remember

> Error tolerance is not a feature, it is a budgeting decision: every file the parser cannot handle must
> still be indexed, and must still show up in a number somebody reads.
