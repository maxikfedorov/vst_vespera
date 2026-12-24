#!/usr/bin/env bash
# VESPERA v1.0.0 release packaging: NSIS Setup.exe, Portable.zip, SHA256SUMS.txt,
# raw binaries and loudness-matched demo audio in gitignored dist/.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="1.0.0"
DIST="$ROOT/dist"
VST3_BIN="$ROOT/build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
EXE_BIN="$ROOT/build_win/Vespera_artefacts/Release/Standalone/Vespera.exe"
SETUP="$DIST/VESPERA_v${VERSION}_Win64_Setup.exe"
PORTABLE="$DIST/VESPERA_v${VERSION}_Win64_Portable.zip"
STAGE="$ROOT/.temp/iter_6/portable_stage"

for f in "$VST3_BIN" "$EXE_BIN" "$ROOT/assets/vespera.ico" "$ROOT/LICENSE" \
         "$ROOT/installer/vespera_setup.nsi" "$ROOT/build_linux/vespera_cli"; do
  [[ -f "$f" ]] || { echo "ERROR: missing required file: $f" >&2; exit 1; }
done

mkdir -p "$DIST" "$STAGE/Vespera.vst3/Contents/x86_64-win"

# ---------------------------------------------------------------------------
# Portable bundle
# ---------------------------------------------------------------------------
cp "$VST3_BIN" "$STAGE/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
cp "$EXE_BIN" "$STAGE/Vespera.exe"
cp "$ROOT/LICENSE" "$STAGE/LICENSE"
cat > "$STAGE/README_PORTABLE.txt" <<'EOF'
VESPERA v1.0.0 by FEDOROV — Windows x64 Portable Bundle
=======================================================

Contents
--------
  Vespera.vst3/Contents/x86_64-win/Vespera.vst3  — 64-bit VST3 plugin (SSE2, static runtime)
  Vespera.exe                                    — 64-bit Standalone application
  LICENSE                                        — GNU General Public License v3.0

Quick start (no installer)
--------------------------
1. VST3 plugin: copy the whole "Vespera.vst3" folder into
   C:\Program Files\Common Files\VST3\  (or your DAW's user VST3 folder),
   then rescan plugins in your DAW (Ableton Live, Reaper, Cubase, etc.).
   Do not keep an old duplicate copy in
   %LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3.
2. Standalone application: run Vespera.exe directly from this folder.

System requirements
-------------------
  Windows 10/11 x64, SSE2 CPU (no AVX2 required), 64-bit VST3 host for the plugin.
  No MinGW runtime DLLs are needed: the runtime is statically linked.

License
-------
VESPERA is free software licensed under the GNU General Public License v3.0.
See LICENSE (full text) and https://www.gnu.org/licenses/gpl-3.0.html.
Copyright (C) FEDOROV.
EOF

rm -f "$PORTABLE"
( cd "$STAGE" && zip -r -9 -X "$PORTABLE" \
    "Vespera.vst3/Contents/x86_64-win/Vespera.vst3" \
    "Vespera.exe" "LICENSE" "README_PORTABLE.txt" ) > /dev/null

# ---------------------------------------------------------------------------
# NSIS Setup.exe
# ---------------------------------------------------------------------------
rm -f "$SETUP"
makensis -V2 -DROOT="$ROOT" -DOUTFILE="$SETUP" "$ROOT/installer/vespera_setup.nsi"

# ---------------------------------------------------------------------------
# Raw release binaries (for checksums / direct use)
# ---------------------------------------------------------------------------
cp "$VST3_BIN" "$DIST/Vespera.vst3"
cp "$EXE_BIN" "$DIST/Vespera.exe"

# ---------------------------------------------------------------------------
# Loudness-matched demo audio (dist/demo_audio/)
# ---------------------------------------------------------------------------
"$ROOT/.venv/bin/python" "$ROOT/src/scripts/render_demo_audio.py" > "$ROOT/.temp/iter_6/demo_audio.log"

# ---------------------------------------------------------------------------
# SHA-256 checksums (paths relative to repo root: `sha256sum -c dist/SHA256SUMS.txt`)
# ---------------------------------------------------------------------------
(
  cd "$ROOT"
  sha256sum \
    "dist/VESPERA_v${VERSION}_Win64_Setup.exe" \
    "dist/VESPERA_v${VERSION}_Win64_Portable.zip" \
    "dist/Vespera.vst3" \
    "dist/Vespera.exe" \
    > "$DIST/SHA256SUMS.txt"
)

echo "Packaged VESPERA v${VERSION}:"
ls -la "$DIST"
echo "--- SHA256SUMS.txt ---"
cat "$DIST/SHA256SUMS.txt"
