# 4. Four signals, not one index

Chapter 3 left us with two diagnoses: the scorer cannot tell prose about code from code, and paragraph
windows are not units. Neither is repaired by a better embedding model — and that is the assumption this
chapter dismantles.

## 4.1 The four signals

Code retrieval draws on four independent kinds of evidence. Every serious tool in this space is a
combination of some subset; the arguments between them are arguments about which subset.

| Signal | Evidence | Strong at | Blind to |
|---|---|---|---|
| **Lexical** | BM25 / FTS5, exact identifiers | names you know, strings, error text | paraphrase, "how does it decide" |
| **Structural** | parser output: symbol names, kinds, call and import edges, nesting | "the method of this class", "who calls this", scoping | anything not in the syntax tree |
| **Semantic** | embeddings over natural-language descriptions of code | conceptual questions, cross-language recall | exact identifiers, rare tokens, freshness |
| **Agentic** | the model itself issuing more searches, reading files, following references | multi-hop questions, verification | cost, latency, non-determinism |

<figure class="book-figure">{{#include ../figures/04-four-signals.svg}}</figure>

*Figure 4.1 — four signals, one ranking: each answers a question the others cannot, and each is paid for at a
different time.*

The M1 engine has exactly one of the four. That is why its failure profile looks the way it does: the
alternatives to lexical matching were never available to it.

## 4.2 Where each signal would have helped

Going back to chapter 3's misses, each group maps to a signal that does not exist yet:

* *The manual outranked the code* — a **structural** prior (this chunk is a function in `src/`, that one
  is prose in `docs/`) plus a **semantic** view of the question would both have helped.
* *Right file, wrong region* — **structural**: if a chunk knew it was the header of `Session.send`, its
  symbol path would be a matchable field, not a string buried in text.
* *"How does it decide…"* — **semantic**: the vocabulary gap between the question and `should_strip_auth`
  is exactly what embeddings exist for.
* *Multi-document answers* — **agentic**: no single retrieval call will stitch three files together.

This is the reason the book is organised the way it is: signals are added one at a time, each with the
failure it repairs and the number that proves it.

## 4.3 The order is not arbitrary

The order in this project — lexical, then structural, then semantic, then agentic — is chosen by cost
and by diagnostic value, not by sophistication:

1. **Lexical first**, because it is free (no model calls), instant (milliseconds), and it is the
   baseline every later signal must beat. A dense retriever that cannot beat BM25 on identifier-shaped
   queries is not an improvement.
2. **Structural second**, because chunk boundaries are a *correctness* property, not a ranking one: a
   chunk that splits a function is wrong regardless of what scores it.
3. **Semantic third**, because it is the first layer that costs money per query and the first that can
   silently regress on identifiers — it needs the earlier two to be solid to be judged.
4. **Agentic last**, because an agent loop multiplies whatever the underlying retrieval does, including
   its defects.

## 4.4 What is deliberately not on the list

Not every technique deserves a chapter, and the ones left out are left out for a reason:

* **Rerankers** — a fifth signal that only pays once the first four are in place; chapter 15 decides it
  with a measured curve rather than a preference.
* **Query rewriting / HyDE** — useful, but each rewrite is a model call on the hot path; it belongs in
  the fusion chapter as an option, not as a foundation.
* **Graph databases** — the call graph is a signal; storing it in a graph database is an implementation
  detail that has cost implications discussed where it first matters (call-edge expansion, chapter 20).

## 4.5 The one thing to remember

> "Should I use embeddings for code search" is a badly posed question. The real one is: which of the
> four signals does my failure distribution point at, and in what order can I afford to add them?
