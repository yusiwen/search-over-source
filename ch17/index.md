# 17. A tool an agent can call

Everything so far has been a program a person runs. An agent does not run programs; it calls tools and
reads what comes back {{cite:sourcegraph-search}}. Those are different interfaces, and this chapter is about the difference — not the
protocol, which is small, but the surface, which is a design decision.

## 17.1 The protocol is the easy part

Model Context Protocol {{cite:mcp}} over stdio is: JSON-RPC messages (version `2.0`), one per line, over stdin/stdout. A client
sends `initialize`, hears back the version and the server's capabilities, sends `notifications/initialized`,
then `tools/list`, then `tools/call`. That is the whole path an agent needs, and it is a few hundred lines
to implement properly, including version negotiation and the error codes.

The parts that are *not* the easy part:

* **stdout is the transport.** A stray `print` — a debug line, a progress bar from a library — corrupts the
  stream, and the client reports a broken pipe on some later request. Diagnostics go to stderr, always.
* **A tool may not take the server down.** A tool that raises returns `isError: true` with the message in
  `content`, so the agent sees a failed tool rather than a dead process it has to reconnect.
* **A payload may not take the transport down.** Chapter 18 has a story about this one.

The number here is deliberately unremarkable: {{bench:M6#tools_listed}} tools, all callable, over a real
subprocess. A protocol implementation is judged on what happens when something goes wrong, which is why
the tests spend most of their lines on error paths.

## 17.2 Tools, not resources

MCP has two ways to expose things: **tools** (call with arguments, get a result) and **resources**
(addressable content, `scheme://path`). Every new MCP server faces this choice, and the tempting one for a
code index is resources — a resource per chunk looks natural.

It is the wrong shape here, for a reason that is about the data:

> A resource needs a URI that exists before the question is asked. The interesting thing about a code index
> is that *nothing* exists before the question: "the chunks that answer `should_strip_auth`" has no address
> until you search. And no model wants to browse 1,734 chunks; it wants ten answers to a question.

So the surface is four tools:

| tool | answers | why an agent needs it |
|---|---|---|
| `find` | ranked chunks for a query | the whole point |
| `stat` | what the index contains, coverage, skip reasons | "is this file even indexed?" is the most common failure |
| `verify` | integrity: orphan chunks, missing FTS rows, duplicate ordinals | a stale index must be distinguishable from missing code |
| `index` | bring the index up to date, incrementally | an agent that edits a file should be able to say so |

The last two exist because of an observed failure mode rather than a feature list. An agent whose index is
stale gets *wrong answers that look like right answers*: the code it just wrote is missing, so it concludes
the code is not there and writes it again. Giving the agent a way to check the index, and to fix it, is
worth more than another ranking feature.

## 17.3 Descriptions are prompts

A tool's `description` is not documentation for humans; it is the text the model reads when deciding what to
call. That changes what belongs in it:

```
find: Search the indexed repository for code chunks matching a query. Returns the best chunks
      with their file path, line span, symbol name, score and the evidence behind the ranking.
      Prefer identifiers (`Session.send`) or short behavioural phrases over long questions.
```

Every sentence is there because a model got it wrong without it. "Prefer identifiers over long questions"
is chapter 8's finding, written where the model will read it. "The evidence behind the ranking" tells the
model it can reason about *why* a hit is first, which is the only thing that makes a low-confidence result
recoverable.

The schemas are deliberately narrow: `k` is bounded at 50, `signal` is an enum, `offset` exists so a second
page does not mean a second query. A tool that accepts anything forces the model to guess.

## 17.4 What is not here

No `resources/*`, no `prompts/*`, no sampling, no progress notifications. Requests for them get
`-32601 method not found` — which is a correct protocol answer, not a hole. Each of those is a real
capability with a real use (a prompt template for "explain this function", a resource for "the file you just
asked about"), and none of them is needed to answer the question this milestone asked: can an agent locate,
edit and prove a change using this index?

## 17.5 The one thing to remember

> An agent interface is a design, not an adapter. Decide what shape the data has before you pick the
> protocol primitive — and write the tool descriptions for the model that will read them, in the words of
> the mistakes you have already seen.
