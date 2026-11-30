#!/usr/bin/env bash
# Copy the umbrella repository's benchmark files into facts/benchmarks/, where CI can read them.
#
# The benchmark files are the only place a number may live, and the umbrella repository is their source. It is
# private, so a checkout of this repository alone cannot build the site — hence the vendored copy, the same
# arrangement `contract/` already uses. A copy is only safe if something notices when it drifts, so
# scripts/verify_book.sh diffs the two whenever the umbrella repository is checked out beside this one.
set -euo pipefail
cd "$(dirname "$0")/.."

SOURCE="${1:-../code-retrieval-plan/benchmarks}"
if [ ! -d "$SOURCE" ]; then
  echo "no benchmark directory at $SOURCE" >&2
  exit 2
fi

mkdir -p facts/benchmarks
rm -f facts/benchmarks/*.json
cp "$SOURCE"/*.json facts/benchmarks/
echo "vendored $(ls facts/benchmarks/*.json | wc -l | tr -d ' ') benchmark file(s) from $SOURCE"
echo "next: python3 scripts/build_book.py && bash scripts/verify_book.sh"
