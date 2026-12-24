#!/usr/bin/env bash
# VESPERA v1.0.0 release packaging:
#   dist/VESPERA_v1.0.0_Win64_Setup.exe    (NSIS MUI2 with branded BMP banners)
#   dist/VESPERA_v1.0.0_Win64_Portable.zip (VST3 + Standalone + LICENSE + README_PORTABLE.txt)
#   dist/VESPERA_v1.0.0_Demo_Audio.zip     (5 loudness-matched WAV + README_DEMO.txt)
#   dist/SHA256SUMS.txt                    (bare file names, run from inside dist/)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="1.0.0"
DIST="$ROOT/dist"
VST3_BIN="$ROOT/build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3"
EXE_BIN="$ROOT/build_win/Vespera_artefacts/Release/Standalone/Vespera.exe"

SETUP_NAME="VESPERA_v${VERSION}_Win64_Setup.exe"
PORTABLE_NAME="VESPERA_v${VERSION}_Win64_Portable.zip"
DEMO_NAME="VESPERA_v${VERSION}_Demo_Audio.zip"
SETUP="$DIST/$SETUP_NAME"
PORTABLE="$DIST/$PORTABLE_NAME"
DEMO_ZIP="$DIST/$DEMO_NAME"
STAGE="$ROOT/.temp/iter_6/portable_stage"
DEMO_STAGE="$ROOT/.temp/iter_6/demo_zip_stage"

for f in "$VST3_BIN" "$EXE_BIN" "$ROOT/assets/vespera.ico" "$ROOT/LICENSE" \
         "$ROOT/installer/vespera_setup.nsi" \
         "$ROOT/installer/vespera_wizard_164x314.bmp" \
         "$ROOT/installer/vespera_header_150x57.bmp" \
         "$ROOT/build_linux/vespera_cli"; do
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
# NSIS Setup.exe (branded MUI2 BMP banners)
# ---------------------------------------------------------------------------
rm -f "$SETUP"
makensis -V2 -DROOT="$ROOT" -DOUTFILE="$SETUP" "$ROOT/installer/vespera_setup.nsi"

# ---------------------------------------------------------------------------
# Loudness-matched demo audio (dist/demo_audio/) + clean Demo_Audio.zip
# ---------------------------------------------------------------------------
"$ROOT/.venv/bin/python" "$ROOT/src/scripts/render_demo_audio.py" > "$ROOT/.temp/iter_6/demo_audio.log"

mkdir -p "$DEMO_STAGE"
rm -f "$DEMO_STAGE"/*.wav "$DEMO_STAGE/README_DEMO.txt"
cp "$DIST/demo_audio/01_dry.wav" "$DEMO_STAGE/"
cp "$DIST/demo_audio/02_rachmaninoff_concert_grand.wav" "$DEMO_STAGE/"
cp "$DIST/demo_audio/03_solo_cello_cantilena.wav" "$DEMO_STAGE/"
cp "$DIST/demo_audio/04_cathedral_principal.wav" "$DEMO_STAGE/"
cp "$DIST/demo_audio/05_crystal_halo.wav" "$DEMO_STAGE/"
cat > "$DEMO_STAGE/README_DEMO.txt" <<'EOF'
VESPERA v1.0.0 by FEDOROV — Demo Audio
=======================================

Five loudness-matched WAV files (48 kHz / 24-bit stereo, -20 LUFS integrated,
peak ceiling -1 dBFS, 9.199 s each), rendered through the release vespera_cli
from a single Dry DI performance (read-only source in user/gtr_audio/my_di/).

Files
-----
  01_dry.wav                            — Dry DI reference
  02_rachmaninoff_concert_grand.wav     — Rachmaninoff Concert Grand
  03_solo_cello_cantilena.wav           — Solo Cello Cantilena
  04_cathedral_principal.wav            — Cathedral Principal 8'+4'
  05_crystal_halo.wav                   — Crystal Halo (No Shimmer)

All files share the same integrated loudness (spread 0.0 dB), so you can
A/B compare the presets directly in any audio player or DAW.

License: GNU General Public License v3.0 (see LICENSE in the release package).
Copyright (C) FEDOROV.
EOF

rm -f "$DEMO_ZIP"
( cd "$DEMO_STAGE" && zip -r -9 -X "$DEMO_ZIP" \
    "01_dry.wav" \
    "02_rachmaninoff_concert_grand.wav" \
    "03_solo_cello_cantilena.wav" \
    "04_cathedral_principal.wav" \
    "05_crystal_halo.wav" \
    "README_DEMO.txt" ) > /dev/null

# Remove legacy raw-binary copies from dist/ (release ships user-facing packages only).
rm -f "$DIST/Vespera.vst3" "$DIST/Vespera.exe"

# ---------------------------------------------------------------------------
# SHA-256 checksums: bare names, verified from inside dist/
# (cd dist && sha256sum -c SHA256SUMS.txt)
# ---------------------------------------------------------------------------
(
  cd "$DIST"
  sha256sum "$SETUP_NAME" "$PORTABLE_NAME" "$DEMO_NAME" > SHA256SUMS.txt
)

echo "Packaged VESPERA v${VERSION}:"
ls -la "$DIST"
echo "--- SHA256SUMS.txt ---"
cat "$DIST/SHA256SUMS.txt"
