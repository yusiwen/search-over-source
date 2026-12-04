#!/usr/bin/env bash
# The book's gate. Run before every "done", and by CI on every push:
#     bash scripts/verify_book.sh
#
# One script, because a gate that exists in two forms (local and CI) is two gates, and they drift.
set -euo pipefail
cd "$(dirname "$0")/.."

BENCHMARKS="${BENCHMARKS:-facts/benchmarks}"
# Every page the book publishes: the landing page plus the chapters. Counted from the source tree so a page that
# exists but never reaches SUMMARY.md shows up as a mismatch instead of disappearing quietly.
PAGES=$( { find ch* -maxdepth 1 -name index.md; [ -f home/index.md ] && echo home/index.md; } | wc -l | tr -d ' ')
CHAPTERS=$PAGES

echo "== 0. the vendored evidence matches the umbrella repository (when it is here) =="
# facts/benchmarks/ is a vendored copy because CI cannot read a private repository. A copy that silently drifts
# from its source is worse than no copy: the site would quote numbers the project no longer stands behind.
if [ -d ../code-retrieval-plan/benchmarks ]; then
  # Compare the JSON evidence only: the umbrella directory also holds a README that documents its own rules and has
  # no business being copied here.
  stale=0
  for source in ../code-retrieval-plan/benchmarks/*.json; do
    name=$(basename "$source")
    if [ ! -f "facts/benchmarks/$name" ]; then
      echo "missing: facts/benchmarks/$name" >&2
      stale=1
    elif ! cmp -s "$source" "facts/benchmarks/$name"; then
      echo "differs: facts/benchmarks/$name" >&2
      stale=1
    fi
  done
  for vendored in facts/benchmarks/*.json; do
    name=$(basename "$vendored")
    [ -f "../code-retrieval-plan/benchmarks/$name" ] || { echo "extra: facts/benchmarks/$name" >&2; stale=1; }
  done
  if [ "$stale" -ne 0 ]; then
    echo "FAIL: facts/benchmarks is stale — re-vendor with scripts/vendor_benchmarks.sh" >&2
    exit 1
  fi
  echo "clean ($(ls facts/benchmarks/*.json | wc -l | tr -d ' ') file(s) identical to the source)"
else
  echo "skipped (no ../code-retrieval-plan here) — the vendored copy is what CI builds"
fi

echo
echo "== 1. the source may not carry numbers, tables or citations by hand =="
python3 scripts/lint_numbers.py --root .
python3 scripts/facts.py --check --benchmarks "$BENCHMARKS"
# A citation is a pointer, so it has to point somewhere real — and a reference nothing points at is decoration.
python3 scripts/references.py --check
# Same rule for the generated appendices: a glossary entry must name a chapter that exists and a term that chapter
# uses; a corpus recipe must name a benchmark commit that exists; a pin must be a well-formed GitHub sha.
python3 scripts/glossary.py --check
python3 scripts/corpora.py --check --benchmarks "$BENCHMARKS"
python3 scripts/pins.py --check

echo
echo "== 2. stage and build (any WARN is a real defect) =="
python3 scripts/build_book.py --benchmarks "$BENCHMARKS" >/dev/null
log=$(mktemp -t book-build.XXXXXX.log)
bash scripts/mdbook.sh build 2>&1 | tee "$log" >/dev/null
if grep -q ' WARN ' "$log"; then
  echo "FAIL: mdbook printed a warning (missing page, bad config key, unbalanced markup)" >&2
  grep ' WARN ' "$log" >&2
  exit 1
fi
echo "clean ($(grep -c INFO "$log" || true) info line(s))"

# The pin is only a pin if it stops the download. A version comparison that never matches re-fetches the archive on
# every invocation, which is invisible in a green build and turned `mdbook serve` into a timeout.
if bash scripts/mdbook.sh --version 2>&1 | grep -q 'fetching'; then
  echo "FAIL: mdbook was downloaded again with build/bin/mdbook already present (.mdbook-version vs --version mismatch)" >&2
  exit 1
fi
echo "pin holds ($(bash scripts/mdbook.sh --version))"

echo
echo "== 3. every chapter is a real page, not a stub the build invented =="
pages=$(find book -name index.html -not -path 'book/index.html' | wc -l | tr -d ' ')
# Compare like with like: mdBook renders `x/index.md` as `x/index.html`, and the generated appendix as
# `appx/figures.html`. Counting every staged markdown against every index.html compared two different sets.
staged=$(find build/src -name 'index.md' | wc -l | tr -d ' ')
echo "pages built: $pages (staged markdown pages: $staged, source pages: $PAGES)"
if [ "$pages" -ne "$staged" ] || [ "$staged" -ne "$PAGES" ]; then
  echo "FAIL: page counts disagree (book / staged / source) — a page is missing from SUMMARY.md or from the stage" >&2
  exit 1
fi
small=$(find book -name index.html -not -path 'book/index.html' -size -1200c | wc -l | tr -d ' ')
if [ "$small" -ne 0 ]; then
  find book -name index.html -size -1200c >&2
  echo "FAIL: a page under 1.2 KB means SUMMARY.md points at a chapter with no real content" >&2
  exit 1
fi
echo "clean"

echo
echo "== 4. the site fetches nothing remote =="
remote_js=$( { grep -rho 'src="https\?://[^"]*"' book --include=*.html || true; } | wc -l | tr -d ' ')
remote_css=$( { grep -rho '<link[^>]*href="https\?://[^"]*"' book --include=*.html || true; } | wc -l | tr -d ' ')
echo "remote scripts: $remote_js, remote stylesheets: $remote_css"
if [ "$remote_js" -ne 0 ] || [ "$remote_css" -ne 0 ]; then
  echo "FAIL: the book must read offline; vendor the asset instead" >&2
  exit 1
fi

echo
echo "== 5. no number reached the page as a placeholder =="
if grep -rl '{{bench:\|{{delta:\|<!-- facts:' book --include=*.html >/dev/null 2>&1; then
  grep -rl '{{bench:\|<!-- facts:' book --include=*.html | head >&2
  echo "FAIL: a placeholder survived into the rendered site (staging step skipped a file)" >&2
  exit 1
fi
echo "clean"

echo
echo "== 6. internal links resolve =="
python3 scripts/probe_links.py --src build/src

echo
echo "== 7. chapter pins are well-formed =="
for f in ch*/sync.toml; do
  python3 - "$f" <<'PY'
import sys, tomllib
data = tomllib.load(open(sys.argv[1], "rb"))
assert data["tool_commit"], sys.argv[1]
assert data["milestone"], sys.argv[1]
PY
done
echo "clean ($(ls ch*/sync.toml | wc -l | tr -d ' ') pins)"

echo
echo "== 8. the print edition exists and carries every chapter =="
title_count=$(grep -c '<h1 id=' book/print.html || true)
echo "print.html: $(du -h book/print.html | cut -f1), ${title_count} h1 blocks"
if [ "$title_count" -lt "$PAGES" ]; then
  echo "FAIL: print.html has fewer chapters than the book" >&2
  exit 1
fi

echo
echo "== 9. figures: included, captioned, numbered in reading order, self-contained, numbers declared =="
python3 scripts/figures_check.py --root . --staged build/src

echo
echo "== 10. the landing page and the table of contents list the same parts =="
# The home page carries its own Part table, which is prose (the second column is the question each part answers, not
# the part title, so it cannot be generated from PARTS). Prose that duplicates a list drifts, so the numerals are
# compared: add a part in the summary and forget the landing page, and this fails instead of shipping a stale map.
python3 - <<'PY'
import re, pathlib, sys

summary = pathlib.Path("build/src/SUMMARY.md").read_text(encoding="utf-8")
home = pathlib.Path("build/src/home/index.md").read_text(encoding="utf-8")

in_summary = re.findall(r"^# Part (\S+) · ", summary, re.M)
in_home = []
for line in home.splitlines():
    cell = re.match(r"^\|\s*([^|]+?)\s*\|", line)
    if not cell:
        continue
    first = cell.group(1).strip()
    if first in ("Part", "---", ""):
        continue
    numeral = first.split("·")[0].strip()
    if re.fullmatch(r"[0-9IVX]+", numeral):
        in_home.append(numeral)

missing = [n for n in in_summary if n not in in_home]
extra = [n for n in in_home if n not in in_summary]
if missing or extra:
    print(f"landing page missing parts: {missing}; listing parts that do not exist: {extra}")
    sys.exit(1)
print(f"clean ({len(in_summary)} part(s) on both)")
PY

echo
echo "gate: pass"
