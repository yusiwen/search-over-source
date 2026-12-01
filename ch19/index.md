# 19. The friction test

The milestone asked for something uncomfortable to measure directly: *an agent uses the tool to locate, edit
and pass tests on a real change.* This chapter is what that harness is, what it proved, and — precisely —
what it did not. The task shape is not ours: find the file, change the span, keep the tests green is how SWE-bench
poses it {{cite:swe-bench}}, and the interface an agent is handed has been shown to matter as much as the model
behind it {{cite:swe-agent}}.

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

Both policies run the same loop. The numbers below are from the model-driven run — a local SGLang endpoint
(Qwen3.8-27B, temperature `0`), not a scripted stand-in:

<!-- table: argument — a trace of one task, not a data series: each row answers a different question, and the answer is the shape of the workflow -->

| | |
|---|---|
| located the target | rank {{bench:M6#located_rank}} of the `find` result |
| edited | yes, anchored on the span the index returned |
| tests | passed |
| turns | {{bench:M6#workflow_turns}} |
| wall clock | {{bench:M6#workflow_ms}} ms |
| tokens | {{bench:M6#workflow_prompt_tokens}} prompt, {{bench:M6#workflow_completion_tokens}} completion |

The edit is anchored on the **span from the index**, not on a line number the policy was told: the policy
gets a hit (path, start, end, symbol) and rewrites that text. A harness that cheats by knowing the file
layout would prove nothing.

## 19.3 What the model actually did

A pass/fail flag is not evidence. The diff is:

```python
class SessionRedirectMixin:
    max_redirects: int
    trust_env: bool
    cookies: RequestsCookieJar
    strips_auth_on_redirect: bool = True          # <- added

    def should_strip_auth(self, old_url: str, new_url: str) -> bool:
        """Decide whether Authorization header should be removed when redirecting"""
        if not self.strips_auth_on_redirect:      # <- added
            return False
        old_parsed = urlparse(old_url)
```

and three tests in `tests/test_requests.py` — the default is True, a subclass can override it, an instance
can override it, and each case is exercised across host change, scheme downgrade and port change. That is
better than the task asked for: the required cases were two.

Three things about this are worth more than the score:

* **It extended the existing test file** instead of the harness's own. That was only possible because
  `run_tests` takes a pytest selector; a fixed file name would have forced the model into the harness's
  shape, and the harness would have measured its own scaffolding.
* **It read before it wrote.** The transcript is `find, find, read_file, read_file, find, read_file,
  write_file, write_file, write_file, run_tests` — three searches and three reads before the first edit.
  A model that writes first and reads after produces diffs that look plausible and are wrong.
* **It stopped at five turns**, because the loop ends when the change is in place and a test run says
  passed. Earlier versions kept going after proof and burned 8 and 12 turns; that is a harness bug, not
  model behaviour.

> The same task took 12, 8 and 5 turns across runs. A single run of an LLM workflow is an anecdote; the
> claim this chapter makes is about the *interface* being sufficient and the loop being bounded, not about
> the model being reliable.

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
* **Cost is measured coarsely.** The run above spent {{bench:M6#workflow_prompt_tokens}} prompt tokens for
  {{bench:M6#workflow_turns}} turns — the context grows with every `read_file`, and nothing here trims it.
  A production harness budgets context, not just calls.

## 19.6 The one thing to remember

> A harness that can only pass teaches nothing. Build the friction test so that each plausible failure has
> a name, run it honestly — including saying when the model in it is a script — and let the tool surface be
> shaped by the failures you actually saw.
