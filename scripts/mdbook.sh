#!/usr/bin/env bash
# Run mdbook at the version this repository pins (`MDbook.version`), downloading it once into build/bin.
#
# Pinned on purpose: mdbook's warning semantics and output layout change between minor versions, and the build
# gate treats a warning as a defect. "Whatever `cargo install mdbook` gives you today" is how a green build turns
# red on a machine nobody touched.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="$(tr -d '[:space:]' < .mdbook-version)"
case "$(uname -s)-$(uname -m)" in
  Linux-aarch64)  TARGET="aarch64-unknown-linux-musl" ;;
  Linux-x86_64)   TARGET="x86_64-unknown-linux-musl" ;;
  Darwin-arm64)   TARGET="aarch64-apple-darwin" ;;
  Darwin-x86_64)  TARGET="x86_64-apple-darwin" ;;
  *) echo "unsupported platform: $(uname -s)-$(uname -m)" >&2; exit 2 ;;
esac

BIN="build/bin/mdbook"
# `mdbook --version` prints "mdbook v0.5.4": strip the leading v before comparing, or this re-downloads on every
# invocation (which it did, silently, until `serve` started failing to come up in time).
have="$("$BIN" --version 2>/dev/null | awk '{print $2}' | sed 's/^v//')"
if [ ! -x "$BIN" ] || [ "$have" != "$VERSION" ]; then
  mkdir -p build/bin build/dl
  URL="https://github.com/rust-lang/mdBook/releases/download/v${VERSION}/mdbook-v${VERSION}-${TARGET}.tar.gz"
  echo "fetching mdbook v${VERSION} (${TARGET})" >&2
  curl -fsSL "$URL" -o "build/dl/mdbook.tar.gz"
  tar -xzf "build/dl/mdbook.tar.gz" -C build/bin
  chmod +x "$BIN"
fi

exec "$BIN" "$@"
