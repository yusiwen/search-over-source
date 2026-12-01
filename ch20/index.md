# 20. A second language is data, not a branch

Chapter 5 built the Python chunker around a rule from ADR-0009: matching happens in tree-sitter's Query API,
and Python never walks the tree. That rule was a promise about *extension* — and this chapter is where the
promise gets tested, because a second language is where "one language, carefully handled" turns into "one
language, and everything else falls back to paragraphs".

## 20.1 What had to change

The chunk *model* did not change: a function is a chunk, a class contributes a header and its members
separately, everything else becomes a module chunk so no line is unreachable. What changed is everything
that names a node. Those names became a `LanguageProfile`:

```python
GO = LanguageProfile(
    ts_name="go",
    def_query="""
(function_declaration) @def
(method_declaration)  @def
(type_declaration)    @def
""",
    function_nodes=frozenset({"function_declaration", "method_declaration"}),
    class_nodes=frozenset({"type_declaration"}),
    member_nodes=frozenset(),
    nested_containers=frozenset({"function_declaration", "method_declaration", "func_literal"}),
    receiver_field="receiver",
    leading_comments=True,
)
```

Six fields, and every one of them exists because of a difference that would otherwise be a bug:

| field | why Go needs it |
|---|---|
| `receiver_field` | Go's methods are top-level declarations with a receiver; `func (e *Engine) Serve()` must be symbolised `Engine.Serve` |
| `member_nodes` empty | there is no lexical nesting: a struct's methods are not inside it, so the class branch has no members to emit |
| `nested_containers` includes `func_literal` | an anonymous function in a test table can contain its own type declarations, and those were being indexed twice |
| `leading_comments` | Go's documentation is a `//` block **above** the declaration — outside the node — so the docstring and the function were becoming two chunks |
| `def_query` | different node names, same shape |
| `ts_name` | grammar lookup |

Adding Go touched the loop in exactly one place: the spans are now computed through the profile. The
algorithm — query captures, drop nested definitions, sort, emit gaps, split over-long chunks — is unchanged,
which is the claim this chapter is making.

<figure class="book-figure">{{#include ../figures/20-one-pipeline-two-profiles.svg}}</figure>

*Figure 20.1 — the loop asks the profile; it never learns what Go is. Every difference between the languages arrives
as a field, which is what makes the second language a table entry rather than a branch.*

## 20.2 The two bugs the instruments caught

Neither of these was found by a test I wrote for Go. Both were found by instruments built for Python in
chapter 6, pointed at a Go repository:

**An overlap.** `boundary_integrity` reported `context_test.go:3496/3473`: two chunks sharing a line. The
cause was a `type KeyStruct struct{}` declared *inside a function literal inside a table-driven test*. My
"drop definitions nested in a function" rule looked for `function_definition` — Python's node name — so a Go
`func_literal` slipped through and the type was emitted both inside the enclosing function chunk and on its
own. The fix was one set membership (`nested_containers`), and the instrument that found it took no
knowledge of Go at all.

**A separated docstring.** A query written in the words of a function's documentation returned the comment
instead of the function, or nothing at all. Golang convention puts the doc comment above the declaration,
where tree-sitter does not consider it part of the node. Extending the span upward over immediately
preceding `//` lines is four lines of code and it changes what is retrievable:

```
gin.go:690-704  [Engine.ServeHTTP]   # the // doc line + the function, as one chunk
```

That is why `Engine.ServeHTTP` — whose doc comment is one sentence — is findable by its documentation.

## 20.3 The instrument, reused

A second language is only usable if the *retrieval* instrument works on it, so the golden set was rebuilt the
same way: a script picks symbols a Go developer would search for, takes the span **from the chunker**, and
writes rows. Ten rows, no hand-typed line numbers, so the set survives a re-chunk:

| | hit@1 | hit@5 | MRR |
|---|---:|---:|---:|
| BM25 on {{bench:M7#go_rows}} Go queries | {{bench:M7#hit_at_1.go_bm25}} | {{bench:M7#hit_at_5.go_bm25}} | {{bench:M7#mrr.go_bm25}} |
| fused + structural | — | {{bench:M7#hit_at_5.go_fused}} | {{bench:M7#mrr.go_fused}} |

Parse coverage is {{bench:M7#go_chunked_ratio}} of gin's Go files with boundary integrity clean
({{bench:M7#go_boundary_ok}}), which is the same bar chapter 6 set for Python.

The honest caveat: ten rows is a smoke test, not a benchmark. It proves the pipeline works across a language
boundary; it does not prove Go retrieval is as good as Python retrieval, because that comparison would need a
set ten times this size built by someone who did not write the chunker.

## 20.4 Why profiles rather than per-language chunkers

The alternative is a `chunk_go.py` next to `chunk_python.py`, and it is tempting: Go's shape is different
enough that a specialist could do better. It was rejected for the reason chapter 5 gives for the chunk model
itself:

> Differences that live in *data* should be data. Differences that live in *structure* should be code.

Everything Go needs here is data — node names, a field name, a boolean about where documentation lives. The
moment a language needs a different *structure* (say, one that wants a chunk per `impl` block rather than per
method), that is when a second module earns its keep. Rust will be the test of that; Go was not.

## 20.5 The one thing to remember

> Extension is only data-driven if you actually test it with a second case. Adding Go changed six fields and
> one line of the algorithm — and it still produced two bugs, both of which the instruments from the first
> language caught for free. That is the return on building measurement before features.
