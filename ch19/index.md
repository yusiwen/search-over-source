# 19. The friction test

The milestone asked for something uncomfortable to measure directly: *an agent uses the tool to locate, edit
and pass tests on a real change.* This chapter is what that harness is, what it proved, and — precisely —
what it did not.

## 19.1 The task is small on purpose

```
In this repository, `SessionRedirectMixin.should_strip_auth` decides whether the Authorization header
is dropped on a redirect. Make the behaviour configurable: add a class attribute
`strips_auth_on_redirect = True` and return False early when it is set to False on the instance.
Prove it with tests.
```

One symbol to locate, one attribute, one early return, two tests. A bigger task would measure the model's
judgement; this one measures **the interface**: can an agent find the right code, edit it in place, and get
a verdict it can trust?

The sandbox is a copy of `psf/requests` ({{bench:M6#sandbox_files}} files indexed) so the workflow can be
destructive without consequence — an agent that edits your working tree is a bug, not a feature.

## 19.2 What happened

| | |
|---|---|
| located the target | rank {{bench:M6#located_rank}} of the `find` result |
| edited | yes, anchored on the span the index returned |
| tests | passed — the workflow writes its own test file and runs it against the sandbox source |
| turns | {{bench:M6#workflow_turns}} |
| wall clock | {{bench:M6#workflow_ms}} ms |

The edit is anchored on the **span from the index**, not on a line number the policy was told: the policy
gets a hit (path, start, end, symbol) and rewrites that text. That is the only thing an agent has, and a
harness that cheats by knowing the file layout would prove nothing.

## 19.3 Two policies, one loop

`workflow.py` is policy-agnostic, and this is the honest part of the chapter:

* **`scripted`** — a deterministic policy. It runs in CI with no model and no network, and it exercises the
  interface for real: it queries, reads the span, patches, writes tests, runs them. The benchmark in this
  chapter used this policy, because **no model endpoint was available on the machine that ran it.**
* **`llm`** — the same loop with an OpenAI-compatible chat endpoint choosing the tool calls (`find`,
  `read_file`, `write_file`, `run_tests`). Its failure mode is explicit: if the endpoint is unreachable the
  result carries `model endpoint unreachable: …` rather than a silent zero.

So what the numbers above prove is the *interface*, not the model: this index, behind this protocol, is
sufficient for a locate-edit-verify loop at rank 1, and the loop is bounded and reproducible. What they do
not prove is that a language model drives it well — that run needs an endpoint, and the harness is ready
for it:

```
stope workflow --corpus ~/.cache/stope/corpora/requests --policy llm \
               --base-url http://127.0.0.1:8000/v1 --model <model>
```

Reporting this as "an agent did it" without that run would be exactly the kind of claim this project's
whole apparatus exists to prevent.

## 19.4 What friction would look like

The point of a friction test is to fail informatively. The failure modes this harness can see, and what
each would mean:

| symptom | diagnosis |
|---|---|
| target not in the top ten hits | the ranking is wrong for the query an agent naturally writes — a chapter 3 problem |
| found, but the edit lands in the wrong place | the span is wrong, or the chunk boundary splits the thing being edited — a chapter 5 problem |
| tests fail after an edit that looks right | the index was stale, so the agent edited code that no longer exists |
| the agent never finds a file that exists | not indexed: excluded directory, too large, or treated as a secret — `stat` answers this |
| the agent runs `find`, gets nothing, and gives up | the query was prose; `find`'s description has to say so (§17.3) |

Two of those five are not retrieval problems at all, which is why `stat`, `verify` and `index` are part of
the tool surface rather than extra credit.

## 19.5 What is still missing for a real agent

Named honestly, because a milestone that reports success should say where the ceiling is:

* **No multi-repository search.** One index, one root. An agent working across services needs M7.
* **No symbol-level "go to definition".** `find` returns chunks, ranked; an exact-symbol lookup is a
  different, cheaper question and deserves its own tool.
* **No context assembly.** Ten chunks with paths is a list; an agent often wants "the function, its
  imports, and the two callers", which is a different query shape.
* **No cost accounting.** Tokens spent per tool call are not measured here, and for an agent that queries
  fifty times they matter more than the 25 ms.

## 19.6 The one thing to remember

> A harness that can only pass teaches nothing. Build the friction test so that each plausible failure has
> a name, run it honestly — including saying when the model in it is a script — and let the tool surface be
> shaped by the failures you actually saw.
