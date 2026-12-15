#!/usr/bin/env bash
# Pin-checked bootstrap for VESPERA external dependencies (Iteration 0).
# Everything lands in gitignored external/ and is never committed.
# VESPERA is strictly amp-less: only JUCE (7.0.12) and HIIR (v1.50) are fetched.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXTERNAL="$ROOT/external"
JUCE_PIN="4f43011b96eb0636104cb3e433894cda98243626"
HIIR_PIN="51ec3c01a1762a42f37539f60d95f5ef515b0f4d"

mkdir -p "$EXTERNAL"

ensure_repo() {
  local dir="$1" url="$2" pin="$3" ref="${4:-}"
  if [[ ! -d "$dir/.git" ]]; then
    echo "cloning $url"
    if [[ -n "$ref" ]]; then
      git clone --branch "$ref" --depth 1 "$url" "$dir"
    else
      git clone "$url" "$dir"
    fi
  fi
  if ! git -C "$dir" cat-file -e "$pin^{commit}" 2>/dev/null; then
    git -C "$dir" fetch --depth 1 origin "$pin"
  fi
  git -C "$dir" checkout --detach "$pin"
  local actual
  actual="$(git -C "$dir" rev-parse HEAD)"
  if [[ "$actual" != "$pin" ]]; then
    echo "ERROR: $dir is at $actual, expected $pin" >&2
    exit 1
  fi
  echo "OK $dir @ $actual"
}

# JUCE 7.0.12 (tag pinned by commit; JUCE 8 breaks MinGW cross-builds).
ensure_repo "$EXTERNAL/JUCE" https://github.com/juce-framework/JUCE.git "$JUCE_PIN" 7.0.12
# HIIR v1.50 — SSE2 half-band polyphase allpass for 2x oversampling of WARMTH.
ensure_repo "$EXTERNAL/hiir" https://github.com/LostRobotMusic/hiir.git "$HIIR_PIN"

echo "All pinned dependencies are ready (JUCE 7.0.12 + HIIR v1.50 only)."
