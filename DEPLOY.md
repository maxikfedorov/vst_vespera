# DEPLOY — VESPERA v1.1.0 build, deployment and packaging guide

Practical runbook for **WSL2 Linux + MinGW-w64 cross builds**, **native Windows MSVC**, and
**macOS Universal (Xcode)** builds. All external dependencies (`external/JUCE`, `external/hiir`) and
build artifacts (`build_linux/`, `build_win/`, `build_msvc/`, `build_macos/`, `dist/`, `.venv/`) are
gitignored and never committed. The `user/` directory is strictly read-only.

## 1. Host requirements

- WSL2 Ubuntu 24.04 with Internet access for `bootstrap_deps.sh`.
- `cmake >= 3.22`, `ninja`, `g++` (C++20), `python3-venv`.
- MinGW-w64 **posix** flavour: `x86_64-w64-mingw32-g++-posix`, `x86_64-w64-mingw32-gcc-posix`,
  `x86_64-w64-mingw32-windres`, `x86_64-w64-mingw32-strip`, `x86_64-w64-mingw32-objdump`.
- Packaging tools: `makensis` (NSIS 3.x), `zip`, `unzip`, `sha256sum`, `md5sum`.
- Windows MSVC: Visual Studio 2022 with **Desktop development with C++** (x64 toolchain), NSIS.
- macOS: Xcode 15+ command-line tools with `lipo`, `codesign`, `auval`.
- Access to `/mnt/c/...` and `powershell.exe` for `deploy_vst3.sh --system` and the UAC prompt.

Toolchain check:

```bash
cmake --version && ninja --version
x86_64-w64-mingw32-g++-posix --version
makensis -VERSION
```

## 2. Dependencies and Python environment

```bash
bash src/scripts/bootstrap_deps.sh   # JUCE 7.0.12 @ pin + HIIR v1.50 @ pin into external/
bash src/scripts/bootstrap_env.sh    # isolated .venv (numpy/scipy/soundfile/Pillow/fonttools)
```

`bootstrap_deps.sh` verifies pinned commits; `bootstrap_env.sh` is idempotent. The system Python is
never modified.

## 3. Linux Release build (CLI QA + snapshot + Linux VST3/Standalone)

```bash
cmake -S . -B build_linux -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build_linux -j4
```

Artifacts: `build_linux/vespera_cli`, `build_linux/vespera_ui_snapshot`
(`JUCE_MODAL_LOOPS_PERMITTED=1` only on this target and only on Linux), plus Linux `Vespera.vst3`
and Standalone. Every target uses the strict SSE2 baseline:
`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (no AVX2, no `-march=native`).

## 4. Windows builds

### 4a. Native Windows MSVC x64 Release (preferred for CI / releases)

```powershell
cmake -S . -B build_msvc -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release
cmake --build build_msvc --config Release --target Vespera_VST3 Vespera_Standalone vespera_cli -j 2
```

- MSVC flags: `/O2 /fp:precise /EHsc /bigobj`, static CRT (`/MT` via
  `CMAKE_MSVC_RUNTIME_LIBRARY`), `_USE_MATH_DEFINES`, no `/arch:AVX*`.
- `VST3_AUTO_MANIFEST=TRUE`: the build generates
  `Vespera.vst3/Contents/Resources/moduleinfo.json`.
- Verify exports/dependents with `dumpbin` from a `vcvars64.bat` shell:

```bat
dumpbin /exports build_msvc\Vespera_artefacts\Release\VST3\Vespera.vst3\Contents\x86_64-win\Vespera.vst3
dumpbin /dependents build_msvc\Vespera_artefacts\Release\VST3\Vespera.vst3\Contents\x86_64-win\Vespera.vst3
```

Expected: exactly `ExitDll`, `GetPluginFactory`, `InitDll`; no `vcruntime`, `msvcp`,
`api-ms-win-crt` or MinGW runtime DLLs.

### 4b. MinGW-w64 posix cross build (WSL fallback)

```bash
cmake -S . -B build_win -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake
cmake --build build_win -j4
```

- The toolchain sets `-static` (no `libstdc++-6.dll`, `libgcc_s_*.dll` or `libwinpthread-1.dll`),
  `VST3_AUTO_MANIFEST=FALSE` (safe fallback without `moduleinfo.json`), `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  and no `JUCE_MODAL_LOOPS_PERMITTED`.
- Post-build `strip --strip-unneeded` runs for `Vespera_VST3` and `Vespera_Standalone`.
- `installer/vespera.rc` (7-layer DIB icon `assets/vespera.ico` + `VERSIONINFO 1.1.0.0`,
  `FEDOROV` / `VESPERA`) replaces the stale JUCE resource file: `CMakeLists.txt` removes
  `Vespera_rc_lib` from `Vespera_VST3`/`Vespera_Standalone` link libraries and adds
  `installer/vespera.rc` with the `installer/` include path.

Output:

```text
build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3
build_win/Vespera_artefacts/Release/Standalone/Vespera.exe
```

Verify the Windows binaries:

```bash
VST3=build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3
EXE=build_win/Vespera_artefacts/Release/Standalone/Vespera.exe
x86_64-w64-mingw32-objdump -p "$VST3" | grep "DLL Name:"      # 17 system DLLs, 0 MinGW DLLs
x86_64-w64-mingw32-objdump -p "$VST3" | sed -n '/Ordinal\/Name Pointer/,/^$/p'
                                                              # ExitDll, GetPluginFactory, InitDll
x86_64-w64-mingw32-objdump -h "$VST3" | grep -iE 'debug|symtab|rsrc'  # only .rsrc (icon/version)
strings -el "$EXE" | grep -E "VESPERA by FEDOROV|1\.1\.0\.0|ProductName"
```

## 5. macOS Universal build (Xcode, AU + VST3 + Standalone)

```bash
cmake -S . -B build_macos -G Xcode \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64" \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0
cmake --build build_macos --config Release \
  --target Vespera_AU Vespera_VST3 Vespera_Standalone vespera_cli -j 2
```

- Apple flags: `-O3 -fno-math-errno -ffp-contract=fast` (no x86-only flags).
- `simd_compat.h` selects ARM64 NEON + `FPCR.FZ` on Apple Silicon and SSE2 on Intel x86_64.
- AU is `aumf` (`kAudioUnitType_MusicEffect`, `Needs MIDI Input`) so MIDI CC Learn is preserved.
- Verify universal slices:

```bash
ART=build_macos/Vespera_artefacts/Release
lipo -archs "$ART/AU/Vespera.component/Contents/MacOS/Vespera"          # x86_64 arm64
lipo -archs "$ART/VST3/Vespera.vst3/Contents/MacOS/Vespera"             # x86_64 arm64
lipo -archs "$ART/Standalone/Vespera.app/Contents/MacOS/Vespera"        # x86_64 arm64
test -f "$ART/VST3/Vespera.vst3/Contents/Resources/moduleinfo.json"
```

Install into the user folders, ad-hoc sign and validate:

```bash
mkdir -p ~/Library/Audio/Plug-Ins/Components ~/Library/Audio/Plug-Ins/VST3
cp -R "$ART/AU/Vespera.component" ~/Library/Audio/Plug-Ins/Components/
cp -R "$ART/VST3/Vespera.vst3" ~/Library/Audio/Plug-Ins/VST3/
codesign --force --deep --sign - ~/Library/Audio/Plug-Ins/Components/Vespera.component
codesign --force --deep --sign - ~/Library/Audio/Plug-Ins/VST3/Vespera.vst3
auval -v aumf Vspa Fedr
```

Package the release archive:

```bash
bash src/scripts/package_macos.sh
# dist/VESPERA_v1.1.0_macOS_Universal.zip + .sha256
```

## 6. External validators (CI and local)

- **Tracktion pluginval** (pinned `v1.0.3`): download `pluginval_<Linux|Windows|macOS>.zip` from
  `https://github.com/Tracktion/pluginval/releases/download/v1.0.3/` and run level 10:

```bash
pluginval --strictness-level 10 --validate-in-process --timeout-ms 60000 build_linux/Vespera_artefacts/Release/VST3/Vespera.vst3
# Linux headless: prefix with xvfb-run -a
# macOS without WindowServer: add --skip-gui-tests as explicit fallback
```

- **Steinberg `vst3validator`** (pinned `vst3sdk` tag `v3.7.11_build_10`, commit `7d92338…`):

```bash
git clone --branch v3.7.11_build_10 --depth 1 --recurse-submodules --shallow-submodules \
  https://github.com/steinbergmedia/vst3sdk.git vst3sdk
cmake -S vst3sdk -B build-vst3sdk -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DSMTG_CREATE_PLUGIN_LINK=0 -DSMTG_ENABLE_VSTGUI_SUPPORT=OFF -DSMTG_RUN_VST_VALIDATOR=OFF
cmake --build build-vst3sdk --target validator -j2
build-vst3sdk/bin/Release/validator build_linux/Vespera_artefacts/Release/VST3/Vespera.vst3
```

- **Apple `auval`**: `auval -v aumf Vspa Fedr` must print `AU VALIDATION SUCCEEDED`.

## 7. System-wide VST3 deployment on Windows

Close **Ableton Live** (and any other host holding the VST3), then run:

```bash
bash src/scripts/deploy_vst3.sh --system
```

The script checks that Ableton Live is not running, copies the bundle to
`C:\Program Files\Common Files\VST3\Vespera.vst3` via UAC elevation, compares source and destination
`md5sum`, and verifies that no stale per-user duplicate exists at
`%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3`.

To remove the duplicate explicitly: `bash src/scripts/deploy_vst3.sh --system --purge-user`.
The per-user mode (`--user`) is for debugging only.

## 8. Release packaging (`dist/`, gitignored)

### Windows packages

```bash
bash src/scripts/package_release.sh
# CI minimal Windows-only: bash src/scripts/package_release.sh --skip-demo
# Custom build directory: VESPERA_BUILD_DIR=/path/to/build bash src/scripts/package_release.sh
```

The script creates/updates:

- `dist/VESPERA_v1.1.0_Win64_Setup.exe` — NSIS MUI2 installer (`installer/vespera_setup.nsi`) with
  `VST3 Plugin (64-bit)` (recursively copies the whole bundle including `Contents/Resources/moduleinfo.json`)
  and `Standalone Application` components, optional `Desktop Shortcut`, GPLv3 license page,
  `Uninstall.exe` + HKLM64 `Uninstall` entry, per-user VST3 duplicate cleanup, and branded 24-bit
  uncompressed RGB BMP banners:
  - `installer/vespera_wizard_164x314.bmp` — MUI2 Welcome/Finish side panel;
  - `installer/vespera_header_150x57.bmp` — right-aligned MUI2 header image.
- `dist/VESPERA_v1.1.0_Win64_Portable.zip` — `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`,
  `Vespera.vst3/Contents/Resources/moduleinfo.json` (when present in native MSVC builds),
  `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt`.
- `dist/VESPERA_v1.1.0_Demo_Audio.zip` — 5 loudness-matched WAV files (`-20 LUFS`, 24-bit / 48 kHz)
  plus `README_DEMO.txt` (skipped with `--skip-demo`).
- `dist/SHA256SUMS.txt` — **bare file names**, verified from inside `dist/`:

```bash
cd dist && sha256sum -c SHA256SUMS.txt
unzip -t VESPERA_v1.1.0_Win64_Portable.zip
```

### macOS package

`bash src/scripts/package_macos.sh` creates
`dist/VESPERA_v1.1.0_macOS_Universal.zip` with `Vespera.component`, `Vespera.vst3`
(+ `moduleinfo.json`), `Vespera.app`, `LICENSE`, `README_MACOS.txt` and the executable
`Install_VESPERA_macOS.command`, plus `dist/VESPERA_v1.1.0_macOS_Universal.sha256`.

## 9. GitHub Actions CI (`.github/workflows/ci.yml`)

Three required jobs run on `push`, `pull_request`, `workflow_dispatch` and `v*` tags:

| Job | Runner | What it checks |
| :--- | :--- | :--- |
| `linux-gcc` | `ubuntu-24.04` | Ninja Release build (strict SSE2), CLI DSP/7B probes, 23/23 UI snapshot self-tests + idle 0 repaint, pinned `pluginval` level 10, `vst3validator` built from pinned `vst3sdk` |
| `windows-msvc` | `windows-latest` | Visual Studio 2022 x64 Release, `moduleinfo.json` validity, `dumpbin` exports + static CRT, native CLI probes, `pluginval` level 10, `vst3validator`, `package_release.sh --skip-demo`, artifact upload |
| `macos-universal` | `macos-latest` | Xcode Universal `arm64;x86_64` AU/VST3/Standalone/CLI, `lipo -archs`, native arm64 CLI probes, ad-hoc codesign, `auval -v aumf Vspa Fedr`, `pluginval` level 10, `vst3validator`, `package_macos.sh`, artifact upload |

The workflow never publishes a GitHub Release; tags and releases are created only by explicit owner
instruction.

## 10. Branding icon, media showcase and NSIS banners

Regenerate web-optimized `docs/media/*.jpg` images, the `512×512` avatar, the 7-layer DIB icon
`assets/vespera.ico`, and both 24-bit uncompressed RGB NSIS BMPs from read-only `user/media/`:

```bash
.venv/bin/python src/scripts/build_iter_6_media.py
```

Live UI screenshots `docs/media/ui_*.png` are captured from the `v1.1.0` Linux build:

```bash
mkdir -p docs/iterations/iter_7d/plots .temp/iter_7d
build_linux/vespera_ui_snapshot \
  --out docs/iterations/iter_7d/plots/ui_1_1_0_idle_960x720.png \
  --suite-dir docs/iterations/iter_7d/plots --prefix ui_1_1_0 \
  --hidpi-dir .temp/iter_7d \
  --json docs/iterations/iter_7d/plots/ui_1_1_0_snapshot.json
cp docs/iterations/iter_7d/plots/ui_1_1_0_active_960x720.png docs/media/ui_main_console.png
cp docs/iterations/iter_7d/plots/ui_1_1_0_tab4_960x720.png docs/media/ui_advanced_astrolabe.png
cp docs/iterations/iter_7d/plots/ui_1_1_0_tab5_960x720.png docs/media/ui_advanced_midi.png
```

## 11. CLI probes and validators

Quick DSP probes on the release binary:

```bash
build_linux/vespera_cli --dump-params | head -c 200
build_linux/vespera_cli --rt-alloc-test
build_linux/vespera_cli --null-test --in data/test_inputs/synth_pluck_impulse_48k.wav
build_linux/vespera_cli --silence-test
build_linux/vespera_cli --limiter-test
build_linux/vespera_cli --multi-sr-test
build_linux/vespera_cli --hibernation-test
build_linux/vespera_cli --offline-hibernation-test
build_linux/vespera_cli --ragged-block-test
build_linux/vespera_cli --aether-zip-test
build_linux/vespera_cli --wcet-bench
```

Local release QA for `v1.1.0` (writes `docs/iterations/iter_7d/plots/validation_iter_7d.json`):

```bash
.venv/bin/python src/scripts/validate_iter_7d.py
```

Historical validators: `validate_iter_7b.py`, `validate_iter_7c.py`, `validate_iter_7c2.py`,
`validate_iter_7c3.py`, and earlier `validate_iter_4b.py` … `validate_iter_6.py`.

Release notes for GitHub are maintained in `installer/RELEASE_NOTES_v1.1.0.md`; publish/update the
GitHub Release only after `validate_iter_7d.py` passes and the owner approves.

## 12. Troubleshooting

- **`external/JUCE` or `external/hiir` missing** — run `bash src/scripts/bootstrap_deps.sh`.
- **Ableton Live still shows the old VST3** — close Live, verify the destination MD5, and remove the
  per-user duplicate `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3`.
- **`makensis` cannot find files** — always use `package_release.sh`: it passes absolute `ROOT`,
  `BUILD_DIR` and `OUTFILE` paths (converted with `cygpath` on Windows Git Bash).
- **`sha256sum -c` fails** — run it from inside `dist/`; `SHA256SUMS.txt` uses bare file names.
- **macOS Gatekeeper blocks the AU/VST3/app** — run `xattr -cr` on the installed bundles (see the
  macOS installation section in `README.md`).
- **`auval` cannot find the AU** — ensure `Vespera.component` is in
  `~/Library/Audio/Plug-Ins/Components/` and ad-hoc signed with `codesign --force --deep --sign -`.
- **`user/` modified or tracked** — contract violation; `user/` is excluded from git and releases and
  must stay read-only.
- **`git push/tag/release`** — publish only on explicit instruction from the project owner.
