![VESPERA by FEDOROV — Luthier Resonator](docs/media/vespera_hero.jpg)

# VESPERA by FEDOROV

**Luthier Resonator, Embedded ML Sympathetic Harp & Bright Stretch Reverb for Baritone & Guitar**

![Version](https://img.shields.io/badge/version-1.1.0-c9a15a)
![License](https://img.shields.io/badge/license-GNU%20GPLv3-8f6b3a)
![Platform](https://img.shields.io/badge/platform-Windows%20x64%20%26%20macOS%20Universal-2f2a24)
![Format](https://img.shields.io/badge/format-VST3%20%2F%20AU%20%2F%20Standalone-4b3a26)
![CPU](https://img.shields.io/badge/CPU-strict%20SSE2%20%2F%20NEON-6b5534)

**VESPERA** is a pure C++20 hybrid resonator and stretch-reverb instrument for baritone and
guitar. It turns a dry DI into a living, resonant wooden body with a sculpted tube warmth stage, a
physical chamber, a 24-string sympathetic harp guided by an embedded neural harmony brain, and a
bright `AETHER` stretch reverb with an inverted `T60(f)` spectrum. Everything runs in a single
dependency-free plugin — no online ML runtime, no Avalon-style bloat, no hidden cloud calls.

---

## Philosophy

Most reverb plugins ask the same question: *"which preset is this?"* VESPERA asks a different one:
*"which instrument is this?"*

- **Acoustic honesty over effect stacking.** Four orthogonal DSP modules each have one physical job.
  `CORE_CHAMBER_ON = OFF` + `CORE_AETHER_ON = OFF` gives a bit-exact bypass in 8 ms.
- **Strings that sing with you.** The sympathetic harp follows your playing through a 48-resonator VQT
  front-end and a compact 9,222-parameter neural network (`VesperaHarmNet`), then locks to key,
  harmony mode or free-drones when you want it to.
- **A room that is bright, not dark.** `AETHER` deliberately inverts the classic decay curve:
  bass decays quickly (`Bass Ratio < 0.70`), air and upper harmonics linger (`Treble Ratio > 1.15`),
  so a baritone sounds luminous rather than muddy.
- **Real-time engineering as a feature.** Zero allocations, zero mutexes and zero syscalls in the
  audio callback. No AVX2 requirement — strict SSE2 on x86 and NEON on Apple Silicon, always.

### The FEDOROV lineage

VESPERA is the chamber-music voice in the FEDOROV instrument family:

| Instrument | Character |
| :--- | :--- |
| **Glitch Knight** | Deliberate glitch, fragment and bit-crushed texture tooling |
| **TENEBRAE** | The dark, dense, monolithic side of resonant amplification |
| **VESPERA** | Luthier resonator, sympathetic harp and bright stretch hall — the luminous evening counterpart |
| **APHELION** | The far-orbit counterpart: vast, distant, solar-wind spaces |

![VESPERA editorial piano artwork](docs/media/vespera_piano_editorial.jpg)

---

## Architecture

VESPERA routes a stereo guitar/baritone DI through four orthogonal modules and a strict final
headroom safety limiter. The ML sidechain is 0 ms latency and never touches the direct dry path.

```text
                         ┌──────────────────────────────────────────────────────────┐
Input DI ──► Input Trim ─► ML Harmony Sidechain (0 ms, listen-only)                   │
                         │   VQT 48 resonators ─► VesperaHarmNet (9,222) ─► HMM    │
                         └───────────────┬──────────────────────────────────────────┘
                                         │ key / chord / w_key / damper_gate
                                         ▼
  ┌─────────┐    ┌──────────┐    ┌──────────────────────┐    ┌──────────────────────┐
  │ WARMTH  │──► │ STRINGS  │──► │       CHAMBER        │──► │        AETHER        │
  │ Stage 1 │    │ 24 wave- │    │ 8 low modes 2×SVF    │    │ transient suppressor │
  │ triode  │    │ guides   │    │ voicing formant tilt │    │ 4× normalized lattice│
  │ ADAA1   │    │ C2..B3   │    │ semi-hollow feedback │    │ N=16 FWHT FDN        │
  │ Opto T4B│    │ + ML     │    │ mono excitation      │    │ CFWR-ADAA1           │
  │ Pre/Post│    │ Harmony  │    │ Side HPF + anchor    │    │ Smart Piano Damper   │
  └─────────┘    └──────────┘    └──────────────────────┘    │ Freeze + Mid-anchor  │
                                                              └──────────┬───────────┘
                                                                         ▼
                                             SYS_MIX ─► SYS_OUTPUT ─► SafetyLimiter
```

| Module | What it does |
| :--- | :--- |
| **WARMTH** | Hammer-felt transient shaping, 2× HIIR-8 oversampling, Class-A triode `ADAA1` non-linearity and opto-sustain `T4B` compression at the pre or post position. Stage 1 direct path is 0 ms. |
| **CHAMBER** | A physical guitar/baritone body: 8 low modes built from dual-vector TPT/ZDF state-variable filters, voicing formant tilt, controlled semi-hollow feedback, mono excitation and side HPF / sub-anchor protection. |
| **STRINGS + ML Harmony Brain** | 24 waveguides `C2..B3`, Thiran + dispersion tuning, Bark-scale masking, Piano / Cello / Drone modes. The 0 ms sidechain drives `VesperaHarmNet` through a Temperley HMM (`RAW / ADAPT / LOCK`) with chord-change and damper envelopes. |
| **AETHER** | Bright stretch reverb: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice allpass, N=16 FWHT FDN with passivity `max|H_loop| <= 0.9997`, `CFWR-ADAA1` modulation with `2× HPF2 ~420 Hz` post-filter, Smart Piano Damper, Freeze latch, orthogonal stereo output, Mid-anchor Side HPF at 220 Hz, and an inverted `T60(f)` target. |

![VESPERA f-hole macro](docs/media/vespera_macro_fholes.jpg)

### Embedded ML Harmony Brain

`VesperaHarmNet` is a small statically compiled C++20 network whose weights live in a plain
header (`src/dsp/vespera_harmnet_weights.h`, ~50 KB). It was trained on a 100% clean royalty-free /
synthetic corpus, with zero proprietary user recordings. The network has 9,222 `float32` parameters
and runs in parallel with audio (sidechain, 0 ms latency). It detects:
- the tonal center and key weight (`w_key`), collapsing to neutral under dissonant clusters;
- chord changes with `<= 25 ms` detection latency on a Drop E baritone without fundamentals;
- damper gating for Smart Piano Damper and the `Chroma Astrolabe` telemetry.

![VESPERA harmony artwork](docs/media/vespera_harmony_art.jpg)

---

## What's new in v1.1.0

- **DAW contract hardening:** `getTailLengthSeconds() = inf` for `LOCK` / Drone / Freeze, `1→2`
  mono-to-stereo bus support, offline-safe hibernation, ragged-block phase continuity, sample-accurate
  audio-thread MIDI CC (`MidiCcRouter`) with DAW touch/latch gestures and `UndoManager` integration.
- **DSP upgrades:** zero-ramp FDN coefficient automation (`designBankFast` every 32 samples +
  `designBankExact` exact passivity), `CFWR` anti-alias `2× HPF2 ~420 Hz` post-filter, full GRU reset
  for Zero-Idle wake, cross-platform `simd_compat.h` (`SSE2` + ARM64 `NEON`, `FPCR.FZ`).
- **UI polish (`7C` / `7C.2` / `7C.3`):** `A↔B Copy`, embedded 2-column `PresetBrowserPopover`,
  right-anchored `SettingsPopover` with spacious rounded `UI Scale` buttons, `SavePresetOverlay`,
  directional 135° shadows, deep pedal shadow, scaled `VOICING` shadow, smooth knob halos fixed at
  `40%` pedal / `25%` brass, `HARMONY` active-mode highlight without scrim, `FEDOROV` hover glow,
  larger `AboutOverlay` typography, bright `ADVANCED` ticks with bloom and chevron fade.
- **macOS Universal (arm64 + x86_64):** AU (`aumx` / Music Effect with MIDI CC), VST3 with
  `moduleinfo.json`, Standalone `.app`, Gatekeeper `xattr -cr` helper.
- **CI matrix:** GitHub Actions jobs `linux-gcc`, `windows-msvc`, `macos-universal` with
  `pluginval` level 10, Steinberg `vst3validator`, Apple `auval`, native CLI DSP probes, `lipo`
  universal checks and packaged artifacts.

---

## Interface

VESPERA has a fixed `960×720` hardware-inspired console and an `ADVANCED` drawer with 5 tabs and
36 controls (29 knobs, 6 choice sliders and a `MIDI CHANNEL` capsule). The UI uses a physical-DPI
mip cache, high-quality resampling everywhere, no transparency layers in hot paint, and a **0% GUI
CPU idle** state (all timers stop when nothing changes).

### Main console — active `Rachmaninoff Concert Grand`

![VESPERA main console](docs/media/ui_main_console.png)

- 6 pedal/console knobs, `HARMONY` 3-position toggle (`RAW / ADAPT / LOCK`), `VOICING`, 2 footswitches,
  LED segment meters, `MIX / OUT`, `Mix-Lock`, `A/B`, `A↔B Copy`, `Save`, `Undo / Redo`, and the
  embedded 2-column preset browser with user presets.
- Settings popover: `UI Scale` `85% / 100% / 115% / 130% / 150%` via fixed-size layout
  (`816×612` … `1440×1080`), tooltips, reactive glow, directional shadows, Mix Lock, MIDI CC clear,
  user preset folder, Reset to Init and About. No visual transforms or resampling blur.

### Advanced drawer — Tab IV: `ML HARMONY BRAIN`

![VESPERA Advanced drawer — Chroma Astrolabe](docs/media/ui_advanced_astrolabe.png)

- **`Chroma Astrolabe`**: a live circular harmony instrument showing the 12 pitch-class chroma ring,
  medallion of the current key (e.g. `C# minor`), entropy meter, `KEY LOCK` slider and `DAMPER` LED.
  Telemetry updates from the lock-free `HarmonyTelemetry` snapshot; the timer sleeps in idle.
- Tabs I–III provide full-width `4×2` grids: **WARMTH & BODY**, **STRINGS & HARMONY**,
  **AETHER & SPACE**; Tabs IV–V use `3×2` grids plus the right-hand panels.

### Advanced drawer — Tab V: `STAGE & MIDI`

![VESPERA Advanced drawer — MIDI CC Learn Map](docs/media/ui_advanced_midi.png)

- **MIDI CC Learn Map**: right-click any parameter (pedal, console or any of the 36 drawer controls)
  and choose `MIDI Learn (CC)`, `Clear MIDI CC` or `Reset to Default`.
- RT-safe `MidiCcRouter`: atomic mapping table, channel filter (`Omni` or `1..16`), and a
  lock-free `AsyncUpdater` handoff to the message thread — **0 allocations, 0 mutexes, 0 strings and
  0 `setValueNotifyingHost` calls in `processBlock`**.
- `MIDI_CC_MAP` is stored in the instance state and is not overwritten by preset changes.

### Factory presets — 15 total (`Init` + 14 factory)

| Category | Presets |
| :--- | :--- |
| **Init** | `Init` |
| **Amp-less Grand Baritone** | `Rachmaninoff Concert Grand`, `Intimate Felt Upright`, `Iron Bell Bass`, `Romantic Nocturne` |
| **Cello & Vocal Cantilena** | `Solo Cello Cantilena`, `Opera Bass-Baritone`, `Chamber Strings Trio` |
| **Cathedral Organ & Drone** | `Cathedral Principal 8'+4'`, `Notre-Dame Mixture`, `Sub-Bass Liturgy Drone` |
| **Bright Stretch Aether** | `Silk Plate Bloom`, `Crystal Halo (No Shimmer)` |
| **TENEBRAE → VESPERA Hybrid** | `Dark Cathedral Lead`, `Monolith Baritone Wall` |

The preset system also provides `A/B` comparison, `A↔B Copy`, `Undo / Redo`, `Mix-Lock` and user
presets with state round-trip persistence.

---

## Technical specifications

| Area | Specification |
| :--- | :--- |
| **Parameters** | **48 APVTS parameters** (frozen IDs, see [`docs/PARAMETER_REGISTRY.md`](docs/PARAMETER_REGISTRY.md)) |
| **DSP runtime** | Pure **C++20**, strict SSE2 on x86_64 (`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`) and portable NEON/FPCR on ARM64; no AVX2, no native CPU tuning |
| **ML runtime** | Embedded **`VesperaHarmNet`** (9,222 `float32` parameters), static header weights `< 60 KB`; **no ONNX Runtime, LibTorch or TensorFlow Lite** |
| **DSP isolation** | `vespera_dsp` library excludes JUCE, APVTS and file I/O; shared by the plugin and headless CLI |
| **Real-time safety** | **0 allocations**, 0 mutexes, 0 syscalls, 0 `juce::String` and 0 `setValueNotifyingHost` in `processBlock`; RAII MXCSR FTZ+DAZ / ARM64 `FPCR.FZ` guard (`ScopedNoDenormals`) |
| **Hard bypass & silence** | `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false`: bit-exact null test after 8 ms; silence sweep `< -120 dBFS`, DC `== 0.0` |
| **CPU budget** | Full 4-module stereo + ML brain: **RTF < 0.015 @ 48 kHz** and **< 0.030 @ 96 kHz** (measured `~0.0132` / `~0.0250`) |
| **Hibernation** | **Zero-Idle Hibernation** after 2 s of silence (`< -120 dBFS`) with lock-free wake; `> 3×` speedup (typically `> 200×`), 0-sample wake; never sleeps in `LOCK` or Freeze |
| **Limiter** | Final `SafetyLimiter` ceiling `-0.1 dBFS` (`<= -0.09 dBFS`), zero NaN/Inf under 0 dBFS impulse + 10 s white noise at max feedback |
| **AETHER acoustics** | Passivity `max|H_loop| <= 0.9997`, orthogonal `U^T U = I`, `Bass Ratio < 0.70`, `Treble Ratio > 1.15`, inverted `T60(f)` on an 8 s stretch |
| **Multi-SR** | Invariant across `44.1 / 48 / 88.2 / 96 / 192 kHz` and block sizes `16..4096` (`25/25` test matrix) |
| **UI details** | Fixed `960×720`, scales `85..150%` via `setSize`, physical-DPI cache, `highResamplingQuality`, `0` low/medium resampling, `0` `beginTransparencyLayer`, `0%` GUI CPU idle |
| **Platform** | Windows 10/11 x64: **VST3** + **Standalone** (static CRT); macOS 11+ Universal (`arm64;x86_64`): **AU** + **VST3** + **Standalone**; Linux headless CLI for QA and rendering |

All 11 DSP invariants are checked numerically by the release validators
[`src/scripts/validate_iter_7b.py`](src/scripts/validate_iter_7b.py),
[`src/scripts/validate_iter_7c3.py`](src/scripts/validate_iter_7c3.py) and
[`src/scripts/validate_iter_7d.py`](src/scripts/validate_iter_7d.py); the current repository state is
documented in [`docs/SPEC.md`](docs/SPEC.md).

---

## Installation

Prebuilt release artifacts (`v1.1.0`) are produced by
[`.github/workflows/ci.yml`](.github/workflows/ci.yml) and published on the
[GitHub Release v1.1.0](https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.1.0):

| Artifact | Contents |
| :--- | :--- |
| **`VESPERA_v1.1.0_Win64_Setup.exe`** | NSIS MUI2 installer with branded 24-bit BMP wizard/header banners: `VST3 Plugin (64-bit)` with `moduleinfo.json` → `C:\Program Files\Common Files\VST3\Vespera.vst3`, `Standalone Application` → `C:\Program Files\FEDOROV\VESPERA\`, Start Menu / optional Desktop shortcut, `Uninstall.exe` + Windows `Uninstall` registry entry; removes legacy per-user duplicate |
| **`VESPERA_v1.1.0_Win64_Portable.zip`** | Portable bundle: `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`, `Vespera.vst3/Contents/Resources/moduleinfo.json`, `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt` |
| **`VESPERA_v1.1.0_macOS_Universal.zip`** | Universal (arm64 + x86_64) `Vespera.component` (AU `aumx`), `Vespera.vst3` with `moduleinfo.json`, `Vespera.app`, `LICENSE`, `README_MACOS.txt`, `Install_VESPERA_macOS.command` |
| **`VESPERA_v1.1.0_Demo_Audio.zip`** | 5 loudness-matched A/B WAVs (24-bit / 48 kHz, `-20 LUFS`, peak `<= -1 dBFS`) + `README_DEMO.txt`: `Dry DI` vs `Rachmaninoff Concert Grand`, `Solo Cello Cantilena`, `Cathedral Principal 8'+4'`, `Crystal Halo (No Shimmer)` |
| **`SHA256SUMS.txt`** | Bare-name SHA-256 checksums — verify with `sha256sum -c SHA256SUMS.txt` from inside the download folder |

### Windows installation

1. Download and run **`VESPERA_v1.1.0_Win64_Setup.exe`** as Administrator.
2. Choose `VST3 Plugin (64-bit)` and/or `Standalone Application`.
3. Rescan plugins in your DAW. The installer removes stale per-user VST3 duplicates automatically.
4. Or unpack **`VESPERA_v1.1.0_Win64_Portable.zip`** and copy `Vespera.vst3` into
   `C:\Program Files\Common Files\VST3\`; run `Vespera.exe` directly.

### macOS installation (Universal AU / VST3 / Standalone)

1. Download and unpack **`VESPERA_v1.1.0_macOS_Universal.zip`**.
2. Double-click **`Install_VESPERA_macOS.command`**, or copy manually:

```bash
cp -R Vespera.component ~/Library/Audio/Plug-Ins/Components/
cp -R Vespera.vst3      ~/Library/Audio/Plug-Ins/VST3/
cp -R Vespera.app       /Applications/
```

3. The build is unsigned GPLv3 software, so clear the Gatekeeper quarantine once:

```bash
xattr -cr ~/Library/Audio/Plug-Ins/Components/Vespera.component \
          ~/Library/Audio/Plug-Ins/VST3/Vespera.vst3 \
          /Applications/Vespera.app
```

4. Rescan plugins in your AU or VST3 host. The package `Install_VESPERA_macOS.command` already
   performs both the copy and `xattr -cr`.

### System requirements

- **Windows:** Windows 10 or 11 x64, CPU with **SSE2** (no AVX2 required), any 64-bit VST3 host,
  static CRT (no MinGW/VCRUNTIME DLLs; 3 VST3 exports: `ExitDll`, `GetPluginFactory`, `InitDll`).
- **macOS:** macOS 11.0 or newer, Apple Silicon (`arm64`) or Intel (`x86_64`) Universal binary,
  64-bit AU/VST3 host or Standalone app.
- **Graphics:** software-rendered fixed `960×720` UI with `85–150%` scaling.

### Uninstall

- **Windows:** **Settings → Apps → VESPERA 1.1.0 → Uninstall** or run `Uninstall.exe` from
  `C:\Program Files\FEDOROV\VESPERA\`.
- **macOS:** remove `Vespera.component`, `Vespera.vst3` and `Vespera.app` from the user plugin and
  Applications folders.

### Build from source

See [`DEPLOY.md`](DEPLOY.md) for the complete WSL2 Linux + MinGW-w64, Windows MSVC, macOS Universal
Xcode, packaging and validator runbook.

```bash
bash src/scripts/bootstrap_deps.sh
bash src/scripts/bootstrap_env.sh
cmake -S . -B build_linux -G Ninja -DCMAKE_BUILD_TYPE=Release && cmake --build build_linux -j4
cmake -S . -B build_win -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake && cmake --build build_win -j4
bash src/scripts/package_release.sh
```

---

## Documentation

- [`DEPLOY.md`](DEPLOY.md) — build, deploy and packaging runbook (Linux, MinGW, MSVC, macOS, CI tools).
- [`docs/SPEC.md`](docs/SPEC.md) — As-Is repository specification for `v1.1.0`.
- [`CHANGELOG.md`](CHANGELOG.md) — full iterative history including `1.1.0`.
- [`docs/PARAMETER_REGISTRY.md`](docs/PARAMETER_REGISTRY.md) — all 48 APVTS parameters.
- [`docs/RESEARCH_DSP.md`](docs/RESEARCH_DSP.md), [`docs/RESEARCH_ACOUSTIC.md`](docs/RESEARCH_ACOUSTIC.md) — DSP and acoustic rationale.
- [`docs/MANIFEST.md`](docs/MANIFEST.md) — repository manifest.
- [`AGENTS.md`](AGENTS.md) — engineering rules and DSP/UI invariants.
- [`installer/RELEASE_NOTES_v1.1.0.md`](installer/RELEASE_NOTES_v1.1.0.md) — release notes draft.

---

## License

VESPERA by FEDOROV is free software: you can redistribute it and/or modify it under the terms of the
**GNU General Public License v3.0** as published by the Free Software Foundation. See the full
[`LICENSE`](LICENSE) file for the complete terms. This program is distributed in the hope that it
will be useful, but **WITHOUT ANY WARRANTY**; without even the implied warranty of MERCHANTABILITY or
FITNESS FOR A PARTICULAR PURPOSE.

Copyright © **FEDOROV**. VESPERA, Glitch Knight, TENEBRAE, APHELION and the FEDOROV wordmark are
project marks of their author. Bug reports, build notes and contributions are welcome through the
repository issue tracker.

---

**VESPERA v1.1.0** · [Luthier Resonator · Embedded ML Sympathetic Harp · Bright Stretch Reverb]
