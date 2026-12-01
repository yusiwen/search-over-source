# Writing a figure

Two files and one line of markdown:

```
figures/26-recall-latency.svg        # or facts/figures.toml + scripts/figures.py for a generated one
```

```markdown
<figure class="book-figure">{{#include ../figures/26-recall-latency.svg}}</figure>

*Figure 26.1 — what the reader should take away, in one sentence.*
```

`scripts/figures_check.py` enforces the rest; the conventions that it cannot check are here.

## What goes in the SVG

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 810 264" width="100%"
  style="max-width:100%;height:auto" role="img" aria-label="…one clause…">
  <!-- numbers: none — this figure carries structure, not measurement -->
  <text class="fig-cap" x="24" y="26">THE HEADER, LETTERSPACED</text>
  <text class="fig-s" x="24" y="46">one line of orientation</text>
  …
</svg>
```

- **810 × H**, never wider.
- **No blank lines anywhere** — the include is an HTML block, and a blank line ends it early. mdBook then reports
  `unclosed HTML tag <svg>` and the tail of the figure shows up as page text.
- **Colours come from the theme** (`var(--fg, #24292e)`, `var(--quote-bg, …)`, `var(--quote-border, …)`), so the
  same file reads correctly in light, dark, navy and rust. The accents in `css/figures.css` are the only literals,
  because they carry meaning: `fig-a-lex`, `fig-a-dense`, `fig-a-cost`, `fig-a-ok`.
- **`aria-label` is the takeaway**, one sentence, no hedging. If it needs two, the figure is doing two jobs.
- **No LaTeX** (an SVG cannot see MathJax), **no `<foreignObject>`** (the page's CSS cannot reach inside it), **no
  `<img>` and no remote font**. Figures are self-contained or they are not shipped.

## Numbers

A hand-authored figure may contain a number only if it is a **definition** (a 384-dimensional vector, two signals)
or **arithmetic on stated assumptions**, and it says which:

```svg
<!-- numbers: none -->
<!-- numbers: definition — 384 is the embedding width, not a measurement -->
```

Anything *measured* belongs in a generated figure, where the geometry comes from a benchmark file:

```toml
[[figure]]
name = "26-recall-latency"
kind = "recall-latency"
milestone = "M9"
chapter = "ch26"
```

and `scripts/figures.py` builds it (add a builder to `BUILDERS`, read the metrics by name, raise if one is
missing). The SVG it writes carries `<!-- generated: benchmarks/<file> — metric=value, … -->`, so a reader who
saves the page can see where the shape came from.

## Placement

Immediately after the paragraph or table the figure explains — never a gallery, never the top of a section as
decoration. The reference book's test is worth keeping: *a figure must be cheaper to author than the paragraph it
replaces, and must carry a claim the prose cannot make as quickly.*
