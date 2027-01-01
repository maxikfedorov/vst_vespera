![VESPERA by FEDOROV — Luthier Resonator](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/vespera_hero.jpg)

# VESPERA v1.1.0 — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb

**VESPERA v1.1.0** is a major quality and platform release for baritone and guitar:
DAW contract hardening, cross-platform Apple Silicon / Intel Universal support, UI polish from the
7C series, and a three-OS GitHub Actions validation matrix (`pluginval`, `vst3validator`, `auval`).

![VESPERA main console](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_main_console.png)

## Highlights

### DSP, DAW and real-time safety

- **DAW contract:** `getTailLengthSeconds()` reports `inf` for `LOCK`, Drone and Freeze; `1→2`
  mono-to-stereo bus support; offline-safe zero-idle hibernation with 0-sample wake.
- **Ragged-block continuity:** warp, string, chamber and AETHER phase counters are block-independent;
  telemetry is identical across 1/7/13/197/512-sample blocks at 48 and 96 kHz.
- **Sample-accurate MIDI CC:** lock-free audio-thread `MidiCcRouter` with smoothed parameter ramps,
  DAW touch/latch gestures via `AsyncUpdater` + `UndoManager`, and `MIDI_CC_MAP` state persistence.
- **AETHER automation:** `designBankFast` every 32 samples with SIMD `exp2ApproxVec`, linear 32-sample
  coefficient ramps and exact `designBankExact` passivity after settling.
- **CFWR anti-alias filter:** approved `2× HPF2 ~420 Hz` post-filter in the CFWR branch.
- **ML reset:** `HarmonyBrain::reset()` clears all 24 GRU states and history for bit-exact hibernation
  wake-up telemetry.
- **Portable SIMD layer:** `src/dsp/simd_compat.h` supports x86_64 SSE2 and ARM64 NEON with
  `ScopedNoDenormals` (MXCSR FTZ+DAZ on x86, `FPCR.FZ` on ARM64). No AVX2 requirement.

### UI polish (7C / 7C.2 / 7C.3)

- **`A↔B Copy`** button with brass icon, hover halo, dynamic tooltip and 180 ms flash.
- **2-column `PresetBrowserPopover`** centered under the preset capsule, with category filters,
  `User` badge, scrolling, and in-place deletion of user presets.
- **`SettingsPopover`** right-anchored under the gear: spacious rounded `UI Scale` buttons
  (`85/100/115/130/150%`), tooltips, reactive glow, directional shadows, Mix Lock, MIDI CC clear,
  user preset folder, reset to Init, and About.
- **`SavePresetOverlay`** and **`AboutOverlay`** with larger, comfortable typography and artistic
  English copy.
- **Directional 135° shadows**, deep unclipped pedal shadow, proportionally scaled `VOICING` shadow.
- **Smooth knob halos:** final calibrated `40%` for the six pedal knobs and `VOICING`, `25%` for
  brass `MIX/OUT` and `ADVANCED` cells.
- **`HARMONY` active-mode highlight** on clean wood texture (no dark scrim).
- **`FEDOROV` hover glow**, `ADVANCED` word glow, bright ticks with bloom, and chevron fade.

### macOS Universal (arm64 + x86_64)

- **AU `aumf`** (`kAudioUnitType_MusicEffect`, MIDI CC preserved), **VST3** with `moduleinfo.json`,
  and **Standalone `.app`**, all Universal binaries.
- `Install_VESPERA_macOS.command` copies the bundles to
  `~/Library/Audio/Plug-Ins/{Components,VST3}` and `/Applications`, and clears Gatekeeper quarantine
  with `xattr -cr`.

![VESPERA Advanced drawer — Chroma Astrolabe](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_advanced_astrolabe.png)

![VESPERA Advanced drawer — MIDI CC Learn Map](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_advanced_midi.png)

## Installation

### Windows x64

1. Download **`VESPERA_v1.1.0_Win64_Setup.exe`** and run it as Administrator.
2. Choose `VST3 Plugin (64-bit)` (includes `moduleinfo.json`) and/or `Standalone Application`.
3. Rescan plugins in your DAW. The installer removes stale per-user VST3 duplicates.
4. Or use **`VESPERA_v1.1.0_Win64_Portable.zip`** without installation: copy `Vespera.vst3` to
   `C:\Program Files\Common Files\VST3\` and run `Vespera.exe`.

### macOS Universal (macOS 11+, arm64 + x86_64)

1. Download and unpack **`VESPERA_v1.1.0_macOS_Universal.zip`**.
2. Open the unpacked `macos_stage` folder and run **`Install_VESPERA_macOS.command`**
   (double-click or from Terminal), or copy manually:
   - `Vespera.component` → `~/Library/Audio/Plug-Ins/Components/`
   - `Vespera.vst3` → `~/Library/Audio/Plug-Ins/VST3/`
   - `Vespera.app` → `/Applications/`
3. This is an unsigned GPLv3 build. Clear the quarantine attribute once:

```bash
xattr -cr ~/Library/Audio/Plug-Ins/Components/Vespera.component \
          ~/Library/Audio/Plug-Ins/VST3/Vespera.vst3 \
          /Applications/Vespera.app
```

4. Rescan plugins in your AU or VST3 host.

## Release artifacts and SHA-256

All artifacts are built and validated by GitHub Actions CI run
[`53214973752`](https://github.com/maxikfedorov/vst_vespera/actions/runs/53214973752) on all three
platforms (Linux, Windows MSVC, macOS Universal) and verified with SHA-256 checksums.

| Artifact | Contents | Size | SHA-256 |
| :--- | :--- | :---: | :--- |
| **`VESPERA_v1.1.0_Win64_Setup.exe`** | Windows x64 NSIS installer: VST3 with `moduleinfo.json` + Standalone + uninstaller | `5,243,384 B` | `56a495e887b2c29de3b4a71052c807661df53388e79372605a7865d1ab020191` |
| **`VESPERA_v1.1.0_Win64_Portable.zip`** | Portable VST3 bundle (with `moduleinfo.json`), `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt` | `9,197,342 B` | `7f8a6a5a73e516bcd39607766ce9a5d51ec9fe86173334fe802e1167ea3258de` |
| **`VESPERA_v1.1.0_macOS_Universal.zip`** | AU `aumf`, VST3 with `moduleinfo.json`, Standalone `.app`, `LICENSE`, `README_MACOS.txt`, `Install_VESPERA_macOS.command` | `34,572,630 B` | `c805384e8914f7e68253e1da7f777f81fa4c33a75b9369a19fd3fe4d4f9a5fad` |
| **`VESPERA_v1.1.0_Demo_Audio.zip`** | 5 loudness-matched WAV files (`-20 LUFS`, 24-bit / 48 kHz) + `README_DEMO.txt` | `11,874,074 B` | `743259eb0c0578123623362e0b3eb7fd04a51c03e3fd1ff7d36762042cf2d72b` |
| **`SHA256SUMS.txt`** | Bare-name checksums for all 4 packages | — | — |

> **Signing note:** Windows `Setup.exe` and the macOS Universal build are distributed unsigned for
> `v1.1.0` under GNU GPLv3; verify downloads with the published SHA-256 hashes. SignPath Foundation
> signing is planned for a later release.

## Verification and CI

- Linux: GCC/Ninja strict SSE2 build, full CLI DSP/7B probes, 23/23 UI snapshot self-tests with
  `idle_repaint_count == 0`, Tracktion `pluginval` strictness level 10, Steinberg `vst3validator`.
- Windows MSVC: `moduleinfo.json` validity, `dumpbin` exports (`ExitDll`, `GetPluginFactory`,
  `InitDll`) and static CRT, native CLI probes, `pluginval` level 10, `vst3validator`, NSIS and
  Portable packaging, `SHA256SUMS.txt`.
- macOS Universal: `lipo -archs` on AU/VST3/Standalone/CLI, native arm64 CLI probes (NEON + `FPCR.FZ`),
  ad-hoc codesign, `auval -v aumf Vspa Fedr`, `pluginval` level 10, `vst3validator`, Universal zip
  and `.sha256`.
- Local release QA: `src/scripts/validate_iter_7d.py` with all regression gates for `v1.1.0`.

Full details: [`docs/SPEC.md`](https://github.com/maxikfedorov/vst_vespera/blob/main/docs/SPEC.md),
[`CHANGELOG.md`](https://github.com/maxikfedorov/vst_vespera/blob/main/CHANGELOG.md),
[`DEPLOY.md`](https://github.com/maxikfedorov/vst_vespera/blob/main/DEPLOY.md).
License: GNU GPLv3 (see [`LICENSE`](https://github.com/maxikfedorov/vst_vespera/blob/main/LICENSE)).
