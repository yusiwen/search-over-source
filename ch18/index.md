# 18. The resident process

Chapter 8 measured a number that did not fit the story: the query pipeline takes 48 ms, and a one-shot CLI
call takes 285 ms more than that, every time, because loading the embedding model is not free. The
measurement was right; the experience was worse than the measurement. This chapter is what fixes it —
and what a long-running process has to survive.

## 18.1 The measurement that justified a server

Same index, same queries, same machine:

| | p50 | p95 |
|---|---:|---:|
| resident MCP server, {{bench:M6#queries}} queries over pipes | {{bench:M6#mcp_p50_ms}} ms | {{bench:M6#mcp_p95_ms}} ms |
| one-shot CLI invocation per query | {{bench:M6#cli_p50_ms}} ms | {{bench:M6#cli_p95_ms}} ms |

{{bench:M6#resident_speedup}} times. The difference is not the search — it is the interpreter start plus
the 285 ms model load, paid again for every question because the process that knew the answer exited.

That is the whole argument for a server, and it is worth being precise about what it is *not*: it is not
that a server is faster at searching. A resident process does no retrieval work better than a short-lived
one. It simply stops paying a fixed cost per query that the CLI design made unavoidable.

> Latency work usually goes wrong by optimising the part you measured and ignoring the part the user feels.
> The fix here was not a faster model, a smaller model, or a cache. It was a process that stays alive.

<figure class="book-figure">{{#include ../figures/18-two-clocks.svg}}</figure>

*Figure 18.1 — the same queries through two process shapes: the cold path's floor is per call, the resident path's is
per query, and the search code is the same in both.*

## 18.2 What a long-running process has to survive

A function that runs for 50 ms can afford to crash. A process that an agent keeps open for an hour cannot,
and every failure mode below was found by trying:

**A bad frame.** A client sends malformed JSON. The loop must answer with `-32700` and keep serving, not
exit. (Tested: the server survives a garbage line and answers the next request.)

**A tool that raises.** `isError: true` with the message in `content`. An agent can read a failed tool; it
cannot read a dead socket.

**A payload that cannot be serialised.** This one cost an afternoon. `stat` returned the coverage report
verbatim, including `root` as a `PosixPath`. `json.dumps` raised *inside the write path*, the exception
propagated out of the loop, and the process exited with code 1 — so the `find` that followed got a closed
pipe, and the bench recorded "0 tools callable" with an empty stderr.

The lesson is not "stringify paths". It is:

> **Every test that talks to a server in-process is a test of a server that never serialises anything.**
> The class of bug is invisible until a real pipe is in the middle, which is why the transport test exists
> and why every tool result now has to survive `json.dumps` in a test of its own.

**A client that goes away.** Closing the pipe mid-write raises `BrokenPipeError`. That is not an error
condition to report; it is the end of the session. The loop stops quietly.

**stdout discipline.** The server writes one JSON object per line and nothing else. If it logs to stdout —
even once, even with a print statement left in — the client's parser sees garbage and the failure appears
on the *next* request. All diagnostics go to stderr, and the stderr tail is captured by the benchmark as
evidence.

## 18.3 What the number does not say

A {{bench:M6#mcp_p95_ms}} ms round trip is the *server's* latency on a warm process with the index mapped
from the OS cache. It
does not include:

* the first query after the model loads (~285 ms, once per process lifetime — still there, just amortised);
* index freshness: if the working tree changed, an agent that does not call `index` reads stale rows;
* the cost of a cold page cache after a reboot, which is real on a spinning disk and gone on this machine.

Those are in the chapter rather than in the table because a latency number without its conditions is a
marketing number.

## 18.4 The one thing to remember

> When the profile says "fixed cost per invocation", the cheapest fix is usually a process that stays up —
> and then the engineering is not performance at all, it is durability: bad frames, failed tools,
> unserialisable payloads and clients that hang up.
