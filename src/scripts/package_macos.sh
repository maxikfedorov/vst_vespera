#!/usr/bin/env bash
# VESPERA v1.1.0 macOS Universal packaging (run on macOS CI runner):
#   dist/VESPERA_v1.1.0_macOS_Universal.zip
# Contains AU (Vespera.component), VST3 (Vespera.vst3 + moduleinfo.json),
# Standalone (Vespera.app), LICENSE, README_MACOS.txt and Install_VESPERA_macOS.command.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="1.1.0"
DIST="$ROOT/dist"
BUILD_DIR="${VESPERA_BUILD_DIR:-$ROOT/build_macos}"
ART="$BUILD_DIR/Vespera_artefacts/Release"
AU_SRC="$ART/AU/Vespera.component"
VST3_SRC="$ART/VST3/Vespera.vst3"
APP_SRC="$ART/Standalone/Vespera.app"
MODULEINFO="$VST3_SRC/Contents/Resources/moduleinfo.json"
ZIP_NAME="VESPERA_v${VERSION}_macOS_Universal.zip"
ZIP_PATH="$DIST/$ZIP_NAME"
STAGE="$ROOT/.temp/iter_7d/macos_stage"

for p in "$AU_SRC" "$VST3_SRC" "$APP_SRC" "$ROOT/LICENSE"; do
  [[ -e "$p" ]] || { echo "ERROR: missing macOS artifact: $p" >&2; exit 1; }
done
[[ -f "$MODULEINFO" ]] || { echo "ERROR: missing $MODULEINFO" >&2; exit 1; }

# Universal binary audit: every bundle must contain both x86_64 and arm64.
check_universal() {
  local label="$1" binary="$2"
  [[ -f "$binary" ]] || { echo "ERROR: missing binary for $label: $binary" >&2; exit 1; }
  local archs
  archs="$(lipo -archs "$binary")"
  echo "$label lipo -archs: $archs"
  [[ "$archs" == *"x86_64"* && "$archs" == *"arm64"* ]] || {
    echo "ERROR: $label is not universal: $archs" >&2
    exit 1
  }
}
check_universal "AU" "$AU_SRC/Contents/MacOS/Vespera"
check_universal "VST3" "$VST3_SRC/Contents/MacOS/Vespera"
check_universal "Standalone" "$APP_SRC/Contents/MacOS/Vespera"

rm -rf "$STAGE"
mkdir -p "$STAGE" "$DIST"
cp -R "$AU_SRC" "$STAGE/Vespera.component"
cp -R "$VST3_SRC" "$STAGE/Vespera.vst3"
cp -R "$APP_SRC" "$STAGE/Vespera.app"
cp "$ROOT/LICENSE" "$STAGE/LICENSE"

cat > "$STAGE/README_MACOS.txt" <<'EOF'
VESPERA v1.1.0 by FEDOROV — macOS Universal (arm64 + x86_64)
=============================================================

Contents
--------
  Vespera.component            — Audio Unit (aumx / Music Effect) Universal binary
  Vespera.vst3                 — VST3 plugin Universal binary + moduleinfo.json
  Vespera.app                  — Standalone application Universal binary
  LICENSE                      — GNU General Public License v3.0
  Install_VESPERA_macOS.command — one-click local installer

Manual installation (no Terminal permissions required beyond your user folder)
------------------------------------------------------------------------------
1. Audio Unit:
   cp -R Vespera.component ~/Library/Audio/Plug-Ins/Components/
2. VST3:
   cp -R Vespera.vst3 ~/Library/Audio/Plug-Ins/VST3/
3. Standalone:
   cp -R Vespera.app /Applications/

Gatekeeper / unsigned GPLv3 build
---------------------------------
This build is unsigned and not notarized. After copying, clear the quarantine
attribute so your DAW and macOS can load it:

  xattr -cr ~/Library/Audio/Plug-Ins/Components/Vespera.component \
            ~/Library/Audio/Plug-Ins/VST3/Vespera.vst3 \
            /Applications/Vespera.app

Or run the bundled Install_VESPERA_macOS.command (double-click or run in Terminal),
which copies all three bundles into the user folders and applies xattr -cr.

System requirements
-------------------
  macOS 11.0 or newer, Apple Silicon (arm64) or Intel (x86_64), 64-bit AU/VST3 host
  for the plugins. No third-party runtime libraries are required.

License
-------
VESPERA is free software licensed under the GNU General Public License v3.0.
See LICENSE and https://www.gnu.org/licenses/gpl-3.0.html.
Copyright (C) FEDOROV.
EOF

cat > "$STAGE/Install_VESPERA_macOS.command" <<'EOF'
#!/bin/bash
# VESPERA v1.1.0 macOS Universal local installer
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
AU_DIR="$HOME/Library/Audio/Plug-Ins/Components"
VST3_DIR="$HOME/Library/Audio/Plug-Ins/VST3"
APP_DIR="/Applications"
if [[ ! -w "$APP_DIR" ]]; then APP_DIR="$HOME/Applications"; fi

mkdir -p "$AU_DIR" "$VST3_DIR" "$APP_DIR"
rm -rf "$AU_DIR/Vespera.component" "$VST3_DIR/Vespera.vst3" "$APP_DIR/Vespera.app"
cp -R "$HERE/Vespera.component" "$AU_DIR/"
cp -R "$HERE/Vespera.vst3" "$VST3_DIR/"
cp -R "$HERE/Vespera.app" "$APP_DIR/"

xattr -cr "$AU_DIR/Vespera.component" "$VST3_DIR/Vespera.vst3" "$APP_DIR/Vespera.app"
echo "VESPERA installed:"
echo "  AU:   $AU_DIR/Vespera.component"
echo "  VST3: $VST3_DIR/Vespera.vst3"
echo "  App:  $APP_DIR/Vespera.app"
EOF
chmod +x "$STAGE/Install_VESPERA_macOS.command"

rm -f "$ZIP_PATH"
if command -v ditto >/dev/null 2>&1; then
  ( cd "$STAGE" && ditto -c -k --keepParent . "$ZIP_PATH" )
else
  ( cd "$STAGE" && zip -r -9 -X "$ZIP_PATH" . ) > /dev/null
fi

HASH="$(shasum -a 256 "$ZIP_PATH" | awk '{print $1}')"
printf '%s  %s\n' "$HASH" "$ZIP_NAME" | tee "$DIST/${ZIP_NAME%.zip}.sha256"
echo "Packaged macOS Universal: $ZIP_PATH ($(du -h "$ZIP_PATH" | awk '{print $1}'))"
