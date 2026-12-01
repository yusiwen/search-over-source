# Figure plan

> **Status**: 16 of 21 drawn — ch04, ch05, ch07, ch08, ch09, ch10 ×2, ch11, ch13, ch14, ch16, ch20, ch21, ch23, ch25, ch26. This file is repository material, not book content: it never
> appears in the built site.
>
> **Rule**: a figure must be cheaper to author than the paragraph it replaces, and must carry a claim the prose
> cannot make as quickly. A diagram nobody remembers is a table.

Two kinds, and the difference decides who writes it:

| kind | where it lives | for claims that are | gate |
|---|---|---|---|
| **hand-authored** | `figures/NN-slug.svg`, committed | structural (four signals, a chunker cutting a function in half) | `scripts/figures_check.py` |
| **generated** | `facts/figures.toml` + `scripts/figures.py`, built into `build/src/figures/` | measurements (a recall/latency trade, two clocks) | same, plus provenance comments |

A generated figure exists so that a picture cannot disagree with a number: the axes are computed from the
benchmark file, and a metric that disappears fails the build instead of drawing a zero.

## The twenty-one

**P0** — the chapter's argument does not stand without it. **P1** — added when the chapter is revised.

| # | Ch | File | Shape | Claim | Src | Pri | Status |
|---|---|---|---|---|---|---|---|
| 1 | ch04 | `04-four-signals.svg` | four cards → one bar | each signal answers a question the others cannot, and each is paid for at a different time | drawn | P0 | **done** |
| 2 | ch05 | `05-window-vs-symbol.svg` | two panels, same file | a fixed window cuts a function in half; a symbol-aligned span does not | drawn | P0 | **done** |
| 3 | ch08 | `08-vocabulary-gap.svg` | query and chunk side by side | the question describes behaviour and the code names mechanism, so no string is worth matching | drawn | P0 | **done** |
| 4 | ch09 | `09-rank-decay.svg` | 1/(k+rank) across ranks | RRF's curve is nearly flat, so agreement at mediocre ranks beats one first place — and a null rank is not a zero | arithmetic (k=60, α) | P0 | **done** |
| 5 | ch10 | `10-ceiling.svg` | four bars + a ceiling line | the target sat above the union of the two lists, so no combiner could reach it | gen M3 `union` | P0 | **done** |
| 5b | ch10 | `10-alpha-curve.svg` | three metrics against α | hit@5 plateaus and the rule takes its left edge; hit@1 and MRR disagree about the top | gen M3 `weight_curve` | P0 | **done** |
| 6 | ch11 | `11-identity-three-ways.svg` | insert 5 lines, three identities | a line-range identity re-issues most of the file for an edit nobody asked to re-embed | drawn | P0 | **done** |
| 7 | ch14 | `14-two-stage-funnel.svg` | three nested stages × 2 pipelines | the pool can be complete while the first slot is still wrong: a reranker reorders a pool, it does not fix one | gen M5b `holdout` | P0 | **done** |
| 8 | ch16 | `16-quality-latency.svg` | scatter, one point per reranker | the cross-encoder is slower *and* worse here, not "stronger but dearer" | gen M5b `conditions` | P0 | **done** |
| 9 | ch18 | `18-two-clocks.svg` | cold process vs resident | how much of the cold number is interpreter start rather than query cost | gen M6b | P0 | todo |
| 10 | ch23 | `23-stranger-sequence.svg` | two orderings on one log axis | the same work, in a different order: the first answer moves two orders of magnitude and the total does not | gen M8 | P0 | **done** |
| 11 | ch25 | `25-two-clocks.svg` | log time axis + batch strip | searchable at a tenth of a second, dense tens of seconds later, resumable | gen M8 | P0 | **done** |
| 12 | ch26 | `26-recall-latency.svg` | two panels: 4k bars, 1M curve | the graph index is slower at 4k and 3 orders faster at 1M, with its recall stated | gen M9 | P0 | **done** |
| 13 | ch03 | `03-miss-taxonomy.svg` | 32 queries by failure mode | the score hides three different failures, and each maps to a missing signal | gen `misses` | P1 | todo |
| 14 | ch06 | `06-boundary-holes.svg` | spans with a hole and an overlap | boundary integrity is a check, not an intention | drawn | P1 | todo |
| 15 | ch07 | `07-m1-vs-m2.svg` | paired bars, three metrics | boundaries bought coverage and MRR and left the first slot exactly where it was | gen M2 vs M1 | P1 | **done** |
| 16 | ch13 | `13-keystroke-cost.svg` | two bars, one edit | a file-hash identity pays for the whole file; a content-addressed one pays for what changed | gen M4 | P1 | **done** |
| 17 | ch15 | `15-lambda-plateau.svg` | 7-point λ sweep + floor | one parameter and a prior beat six fitted weights | gen `strength_curve` | P1 | todo |
| 18 | ch20 | `20-one-pipeline-two-profiles.svg` | loop + two profile cards | a second language arrives as a table row; the loop never learns its name | drawn | P1 | **done** |
| 19 | ch21 | `21-repo-scoped-path.svg` | repos → index → query, plus the two broken instruments | the second repository added a column, not a case — and the instruments encoded the old shape | drawn | P0 | **done** |
| 20 | ch24 | `24-doctor-report-card.svg` | four rows against their bars | a tool that measures this machine, including where the bar is noise | gen M8 | P1 | todo |

### Chapters that get no figure

ch01 (the sidebar is its map), ch02 (three sentences beat a drawing), ch12 (a property, stated once), ch17 (a
tool list), ch19 (a five-step list), ch22 (**the acceptance table is the deliverable** — a figure beside it is
decoration), ch27 (measurement hygiene, carried by the prose), ch28 (the ledger).

## Rules that are enforced, not requested

`scripts/figures_check.py`, run from `scripts/verify_book.sh` step 9:

1. every include resolves and every figure file is used;
2. a caption (`*Figure <ch>.<n> — …*`) follows within three lines, numbered sequentially per chapter;
3. `role="img"` and an `aria-label` long enough to state the takeaway;
4. `viewBox` at most 810 wide (the page scales to the column; a wider box shrinks the labels);
5. no `<img>`, `<script>`, `<foreignObject>` or remote reference inside the SVG;
6. digits are declared: generated figures name their benchmark, hand-authored ones say `<!-- numbers: definition -->`
   or `<!-- numbers: none -->` — a figure is a claim and obeys the rule the prose does.

Two more, learned while drawing these:

- **a hand-authored SVG may not contain a blank line.** The include is an HTML
block, and a blank line ends it — the rest of the SVG then leaks into the page as text, and mdBook reports it as
`unclosed HTML tag <svg>`. The gate checks for it because the failure is silent in a browser until you look.
- **a figure must not restate a claim the prose has already overstated.** Drawing ch09's "who lost, who gained" from
  the recorded ranks showed that the chapter's explanation did not survive contact with its own data: BM25's rank for
  the gained query is null (beyond the recorded ten), not "six to ten", and the union ceiling in ch10 is a ceiling
  only for a combiner fed the two top-five lists — this one was fed deeper pools and reached a query outside it. Both
  paragraphs were rewritten before the figures shipped.
- **a figure must plot the same split the paragraph cites.** The α curve exists twice in the M3 benchmark: the
  tune-split curve (flat 0.6–0.8) and the full-set curve (maximum at 0.6, flat to the right). Drawing the second
  beside a paragraph about the first makes the book look wrong. The figure now plots the tune split, which is the
  curve the plateau rule was applied to, and derives the band from the data rather than asserting its edges.
