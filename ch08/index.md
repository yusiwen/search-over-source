# 8. The vocabulary gap was bigger than we thought

M1 and M2 spent two milestones making the lexical signal correct. This chapter is the measurement that
decides how much of the remaining failure is a *vocabulary* problem — and it turned out to be most of it.

## 8.1 What the gap looks like

Chapter 3's diagnosis was that seventeen of thirty-two top hits were documentation pages answering the
question in English. That is not a ranking defect, it is a *translation* defect: the question says
"how does it decide whether to strip the authorization header on a redirect" and the function is called
`should_strip_auth`. No amount of BM25 tuning bridges that, because BM25 matches strings {{cite:bm25-beyond}}.

<figure class="book-figure">{{#include ../figures/08-vocabulary-gap.svg}}</figure>

*Figure 8.1 — the question and the function that answers it share no word worth matching: the lexical index is not
wrong, it is answering a different question.*

The remedy is a signal that compares meaning rather than spelling {{cite:dpr}}:

<!-- facts: ch08-four-signals -->

Thirty-one hit@5 points from one added signal, with the lexical layer untouched underneath. The
thirteen misses of M2 became three: only `q16`, `q28`, `q29` survive.

## 8.2 What gets embedded matters more than which model

The model is `BAAI/bge-small-en-v1.5` {{cite:cpack}} — 33M parameters, 384 dimensions, 65 MB of ONNX weights, chosen
because it runs on a CPU without a GPU. A larger model would score better on a general embedding benchmark {{cite:mteb}}, where the tasks are not this
one; it would also make this chapter about model shopping instead of about code search.

The decision that mattered was not the model but the **text**:

```
{path} {symbol}
{chunk body}
```

Path and symbol are prepended before embedding, and the reason is structural. A small model that sees
only a function body has to infer that `Session.send` is about sending an HTTP request from the prose
inside it. A model that sees `src/requests/sessions.py Session.send` starts from the answer. This is
cheap (the header is a few tokens), it costs nothing at query time, and it explains why the dense signal
does not collapse on identifier-shaped queries the way embeddings usually do: the identifier is *in*
the embedded text.

## 8.3 The bill

<!-- table: mixed — a comparison whose rows are questions about the trade-off, not a series of one metric; the cold-index cells come from M8, the latency cells from M3 -->

| | BM25 only | with dense |
|---|---:|---:|
| cold index ({{bench:M8#chunks}} chunks) | {{bench:M8#index_lexical_ms}} ms | {{bench:M8#embed_s}} s |
| query latency p95 | {{bench:M3#p95_ms.bm25}} ms | {{bench:M3#p95_ms.dense}} ms |
| dependencies | none | ONNX runtime + a bundled model |
| works with no network ever? | yes | yes, once the weights are cached |

Two orders of magnitude on the index and roughly thirty times on the query. That is the honest price of
the semantic signal, and it is why the architecture keeps `--no-dense` as a first-class mode: a lexical
index that builds in 84 ms is a different product from one that takes 45 s, and some users want the
first one.

**Where those 65 MB land is part of the "offline" claim, and the default is wrong.** `fastembed` caches
under `tempfile.gettempdir()/fastembed_cache`. On a normal Linux box that is `/tmp`, which is wiped at
reboot; in a container, a CI runner, or a machine with a pruned scratch directory, it is wiped far more
often than that. The tool keeps working — it just re-downloads the model every time the directory is
cleaned, and nobody notices until the day they are on a plane. So the engine sets the path explicitly
(`$XDG_CACHE_HOME/stope/models`, ~65 MB) and `tests/test_embed.py` asserts it is not `TMPDIR`. This is a
one-line bug that only shows up in the situation it ruins.

There is one more number that the benchmark does not show and the user feels: **loading the model costs
about 285 ms**. In a benchmark that cost is amortised over hundreds of queries; in a shell one-shot it is
the difference between 48 ms and 250 ms, every single time. The measurement was right and the experience
was worse than the measurement — which is the ordinary way latency work goes wrong. The fix is not a
faster model, it is a resident process that keeps the weights warm (the MCP server, chapter 16).

## 8.4 Why brute force, and what it costs later

There is no approximate index here. `search_dense` loads the whole vector matrix and does one matmul:
1,734 × 384 floats is under 3 MB, and the sweep takes single-digit milliseconds. An ANN library would
add a dependency, a build-time parameter and a new class of "why did it miss" bug in exchange for speed
that this corpus cannot use.

The rule for when that changes is not a feeling: **when the query cost of the exact sweep exceeds the
p95 budget, or the matrix stops fitting in memory comfortably** — in practice somewhere around a few
hundred thousand chunks. `vectors.search_vectors` is the only function that would change.

## 8.5 The one thing to remember

> If one signal is thirty points ahead of another, that is not a tuning opportunity, it is a finding.
> Measure the signals separately before you build the machine that combines them — the combination's
> ceiling is set by how much the weak one uniquely knows.
