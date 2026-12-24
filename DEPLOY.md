# DEPLOY — VESPERA v1.0.0 build, deployment and packaging guide

Practical runbook for **WSL2 (Ubuntu 24.04) + MinGW-w64 cross-compilation**. All external dependencies
(`external/JUCE`, `external/hiir`) and build artifacts (`build_linux/`, `build_win/`, `dist/`, `.venv/`)
are gitignored and never committed. The `user/` directory is strictly read-only.

## 1. Host requirements

- WSL2 Ubuntu 24.04 with Internet access for `bootstrap_deps.sh`.
- `cmake >= 3.22`, `ninja`, `g++` (C++20), `python3-venv`.
- MinGW-w64 **posix** flavour: `x86_64-w64-mingw32-g++-posix`, `x86_64-w64-mingw32-gcc-posix`,
  `x86_64-w64-mingw32-windres`, `x86_64-w64-mingw32-strip`, `x86_64-w64-mingw32-objdump`.
- Packaging tools: `makensis` (NSIS 3.x), `zip`, `unzip`, `sha256sum`, `md5sum`.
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
(`JUCE_MODAL_LOOPS_PERMITTED=1` only on this target), plus Linux `Vespera.vst3` and Standalone.
Every target uses the strict SSE2 baseline:
`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (no AVX2, no `-march=native`).

## 4. Windows x64 Release build (MinGW-w64 posix)

```bash
cmake -S . -B build_win -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake
cmake --build build_win -j4
```

- The toolchain sets `-static` (no `libstdc++-6.dll`, `libgcc_s_*.dll` or `libwinpthread-1.dll`),
  `VST3_AUTO_MANIFEST=FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`, and no `JUCE_MODAL_LOOPS_PERMITTED`.
- Post-build `strip --strip-unneeded` runs for `Vespera_VST3` and `Vespera_Standalone`.
- `installer/vespera.rc` (7-layer DIB icon `assets/vespera.ico` + `VERSIONINFO 1.0.0.0`,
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
strings -el "$EXE" | grep -E "VESPERA by FEDOROV|1\.0\.0\.0|ProductName"
```

## 5. System-wide VST3 deployment on Windows

Close **Ableton Live** (and any other host holding the VST3), then run:

```bash
bash src/scripts/deploy_vst3.sh --system
```

The script:
1. checks that Ableton Live is not running;
2. copies the bundle to `C:\Program Files\Common Files\VST3\Vespera.vst3` via UAC elevation;
3. compares source and destination `md5sum`;
4. verifies that no stale per-user duplicate exists at
   `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3` (Ableton might otherwise load the old copy).

To remove the duplicate explicitly: `bash src/scripts/deploy_vst3.sh --system --purge-user`.
The per-user mode (`--user`) is for debugging only.

## 6. Release packaging (`dist/`, gitignored)

```bash
bash src/scripts/package_release.sh
```

The script creates/updates:

- `dist/VESPERA_v1.0.0_Win64_Setup.exe` — NSIS MUI2 installer (`installer/vespera_setup.nsi`) with
  `VST3 Plugin (64-bit)` and `Standalone Application` components, optional `Desktop Shortcut`, GPLv3
  license page, `Uninstall.exe` + HKLM64 `Uninstall` entry, per-user VST3 duplicate cleanup, and
  branded 24-bit uncompressed RGB BMP banners:
  - `installer/vespera_wizard_164x314.bmp` — MUI2 Welcome/Finish side panel (wizard + uninstaller);
  - `installer/vespera_header_150x57.bmp` — right-aligned MUI2 header image (installer + uninstaller).
- `dist/VESPERA_v1.0.0_Win64_Portable.zip` — `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`,
  `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt`.
- `dist/VESPERA_v1.0.0_Demo_Audio.zip` — 5 loudness-matched WAV files (`-20 LUFS`, 24-bit / 48 kHz)
  plus `README_DEMO.txt` (no manifest or service files): Dry DI, `Rachmaninoff Concert Grand`,
  `Solo Cello Cantilena`, `Cathedral Principal 8'+4'`, `Crystal Halo (No Shimmer)`.
  `src/scripts/render_demo_audio.py` renders them through `vespera_cli` from read-only
  `user/gtr_audio/my_di/` and writes `dist/demo_audio/demo_manifest.json` as a local build log.
- `dist/SHA256SUMS.txt` — **bare file names** for the 3 user-facing packages, verified from inside
  `dist/`:

```bash
cd dist && sha256sum -c SHA256SUMS.txt
unzip -t VESPERA_v1.0.0_Win64_Portable.zip
unzip -t VESPERA_v1.0.0_Demo_Audio.zip
```

The release ships exactly 4 assets: `VESPERA_v1.0.0_Win64_Setup.exe`,
`VESPERA_v1.0.0_Win64_Portable.zip`, `VESPERA_v1.0.0_Demo_Audio.zip`, `SHA256SUMS.txt`.
Raw `Vespera.vst3` / `Vespera.exe` copies and individual WAV files are not uploaded separately.

## 7. Branding icon, media showcase and NSIS banners

Regenerate web-optimized `docs/media/*.jpg` images (max width 1600 px, JPEG q=86, no EXIF/ICC),
the `512×512` avatar `docs/media/vespera_avatar_512.png`, the 7-layer DIB icon `assets/vespera.ico`
(16/24/32/48/64/128/256 px, Lanczos) and both 24-bit uncompressed RGB NSIS BMPs plus the preview
sheet `docs/iterations/iter_6/plots/installer_branding_preview.png` from read-only `user/media/`:

```bash
.venv/bin/python src/scripts/build_iter_6_media.py
```

Live UI screenshots `docs/media/ui_*.png` are captured from the release Linux build:

```bash
mkdir -p docs/iterations/iter_6/plots .temp/iter_6
build_linux/vespera_ui_snapshot \
  --out docs/iterations/iter_6/plots/ui_1_0_0_idle_960x720.png \
  --suite-dir docs/iterations/iter_6/plots --prefix ui_1_0_0 \
  --hidpi-dir .temp/iter_6 \
  --json docs/iterations/iter_6/plots/ui_1_0_0_snapshot.json
cp docs/iterations/iter_6/plots/ui_1_0_0_active_960x720.png docs/media/ui_main_console.png
cp docs/iterations/iter_6/plots/ui_1_0_0_tab4_960x720.png docs/media/ui_advanced_astrolabe.png
cp docs/iterations/iter_6/plots/ui_1_0_0_tab5_960x720.png docs/media/ui_advanced_midi.png
```

## 8. CLI probes and validators

Quick DSP probes on the release binary:

```bash
build_linux/vespera_cli --dump-params | head -c 200
build_linux/vespera_cli --rt-alloc-test
build_linux/vespera_cli --null-test --in data/test_inputs/synth_pluck_impulse_48k.wav
build_linux/vespera_cli --silence-test
build_linux/vespera_cli --limiter-test
build_linux/vespera_cli --multi-sr-test
build_linux/vespera_cli --hibernation-test
build_linux/vespera_cli --knob-sweep-bench
```

End-to-end release QA (writes `docs/iterations/iter_6/plots/validation_iter_6.json`, expected
`all_pass=true`, **32 gates**):

```bash
.venv/bin/python src/scripts/validate_iter_6.py
```

Historical regression validators (version expectations updated to `1.0.0`):
`validate_iter_4b.py`, `validate_iter_5a.py`, `validate_iter_5b1.py`, `validate_iter_5b1_5.py`,
`validate_iter_5b1_6.py`, `validate_iter_5b2.py`, `validate_iter_5b2_5.py`, `validate_iter_5b2_6.py`,
`validate_iter_5b2_7.py`, `validate_iter_5b2_8.py`.

Release notes for GitHub are maintained in `installer/RELEASE_NOTES_v1.0.0.md`; publish/update the
GitHub Release only after `validate_iter_6.py` passes.

## 9. Troubleshooting

- **`external/JUCE` or `external/hiir` missing** — run `bash src/scripts/bootstrap_deps.sh`.
- **Ableton Live still shows the old VST3** — close Live, verify the destination MD5, and remove the
  per-user duplicate `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3`.
- **`makensis` cannot find files** — always use `package_release.sh`: it passes absolute `ROOT` and
  `OUTFILE` paths. Missing/invalid BMP banners fail the build via `verifyloadimage`.
- **`sha256sum -c` fails** — run it from inside `dist/`; `SHA256SUMS.txt` uses bare file names.
- **`user/` modified or tracked** — contract violation; `user/` is excluded from git and releases and
  must stay read-only.
- **`git push/tag/release`** — publish only on explicit instruction from the project owner.
