![VESPERA by FEDOROV — Luthier Resonator](docs/media/vespera_hero.jpg)

# VESPERA by FEDOROV

**Luthier Resonator, Embedded ML Sympathetic Harp & Bright Stretch Reverb for Baritone & Guitar**

![Version](https://img.shields.io/badge/version-1.0.0-c9a15a)
![License](https://img.shields.io/badge/license-GNU%20GPLv3-8f6b3a)
![Platform](https://img.shields.io/badge/platform-Windows%20x64-2f2a24)
![Format](https://img.shields.io/badge/format-VST3%20%2F%20Standalone-4b3a26)
![CPU](https://img.shields.io/badge/CPU-strict%20SSE2-6b5534)

**VESPERA** is a pure C++20 / SSE2 hybrid resonator and stretch-reverb instrument for baritone and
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
  audio callback. No AVX2 requirement — strict SSE2 baseline, always.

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
| **WARMTH** | Hammer-felt transient shaping, 2× HIIR-8 SSE2 oversampling, Class-A triode `ADAA1` non-linearity and opto-sustain `T4B` compression at the pre or post position. Stage 1 direct path is 0 ms. |
| **CHAMBER** | A physical guitar/baritone body: 8 low modes built from `2× __m128` TPT/ZDF state-variable filters, voicing formant tilt, controlled semi-hollow feedback, mono excitation and side HPF / sub-anchor protection. |
| **STRINGS + ML Harmony Brain** | 24 waveguides `C2..B3` (`6× __m128`), Thiran + dispersion tuning, Bark-scale masking, Piano / Cello / Drone modes. The 0 ms sidechain drives `VesperaHarmNet` through a Temperley HMM (`RAW / ADAPT / LOCK`) with chord-change and damper envelopes. |
| **AETHER** | Bright stretch reverb: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice allpass, N=16 FWHT FDN with passivity `max|H_loop| <= 0.9997`, `CFWR-ADAA1` modulation, Smart Piano Damper, Freeze latch, orthogonal stereo output, Mid-anchor Side HPF at 220 Hz, and an inverted `T60(f)` target. |

![VESPERA f-hole macro](docs/media/vespera_macro_fholes.jpg)

### Embedded ML Harmony Brain

`VesperaHarmNet` is a small statically compiled C++20/SSE2 network whose weights live in a plain
header (`src/dsp/vespera_harmnet_weights.h`, ~50 KB). It was trained on a 100% clean royalty-free /
synthetic corpus, with zero proprietary user recordings. The network has 9,222 `float32` parameters
and runs in parallel with audio (sidechain, 0 ms latency). It detects:
- the tonal center and key weight (`w_key`), collapsing to neutral under dissonant clusters;
- chord changes with `<= 25 ms` detection latency on a Drop E baritone without fundamentals;
- damper gating for Smart Piano Damper and the `Chroma Astrolabe` telemetry.

![VESPERA harmony artwork](docs/media/vespera_harmony_art.jpg)

---

## Interface

VESPERA has a fixed `960×720` hardware-inspired console and an `ADVANCED` drawer with 5 tabs and
36 controls (29 knobs, 6 choice sliders and a `MIDI CHANNEL` capsule). The UI uses a physical-DPI
mip cache, high-quality resampling everywhere, no transparency layers in hot paint, and a **0% GUI
CPU idle** state (all timers stop when nothing changes).

### Main console — active `Rachmaninoff Concert Grand`

![VESPERA main console](docs/media/ui_main_console.png)

- 6 pedal/console knobs, `HARMONY` 3-position toggle (`RAW / ADAPT / LOCK`), `VOICING`, 2 footswitches,
  LED segment meters, `MIX / OUT`, `Mix-Lock`, `A/B`, `Save`, `Undo / Redo`, and the 2×2 patch browser.
- UI scaling `85% / 100% / 115% / 130% / 150%` via fixed-size layout (`816×612` … `1440×1080`), no
  visual transforms or resampling blur.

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
- RT-safe `MidiCcRouter`: atomic `ccToParam_[128]`, channel filter (`Omni` or `1..16`), and a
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

The preset system also provides `A/B` comparison, `Undo / Redo`, `Mix-Lock` and user presets with
state round-trip persistence.

---

## Technical specifications

| Area | Specification |
| :--- | :--- |
| **Parameters** | **48 APVTS parameters** (frozen IDs, see [`docs/PARAMETER_REGISTRY.md`](docs/PARAMETER_REGISTRY.md)) |
| **DSP runtime** | Pure **C++20 / strict SSE2**, `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`; no AVX2, no native CPU tuning |
| **ML runtime** | Embedded **`VesperaHarmNet`** (9,222 `float32` parameters), static header weights `< 60 KB`; **no ONNX Runtime, LibTorch or TensorFlow Lite** |
| **DSP isolation** | `vespera_dsp` library excludes JUCE, APVTS and file I/O; shared by the plugin and headless CLI |
| **Real-time safety** | **0 allocations**, 0 mutexes, 0 syscalls, 0 `juce::String` and 0 `setValueNotifyingHost` in `processBlock`; RAII MXCSR FTZ+DAZ guard (`ScopedNoDenormals`) |
| **Hard bypass & silence** | `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false`: bit-exact null test after 8 ms; silence sweep `< -120 dBFS`, DC `== 0.0` |
| **CPU budget** | Full 4-module stereo + ML brain: **RTF < 0.015 @ 48 kHz** and **< 0.030 @ 96 kHz** (measured `~0.0132` / `~0.0250`) |
| **Hibernation** | **Zero-Idle Hibernation** after 2 s of silence (`< -120 dBFS`) with lock-free wake; `> 3×` speedup (typically `> 200×`), 0-sample wake; never sleeps in `LOCK` or Freeze |
| **Limiter** | Final `SafetyLimiter` ceiling `-0.1 dBFS` (`<= -0.09 dBFS`), zero NaN/Inf under 0 dBFS impulse + 10 s white noise at max feedback |
| **AETHER acoustics** | Passivity `max|H_loop| <= 0.9997`, orthogonal `U^T U = I`, `Bass Ratio < 0.70`, `Treble Ratio > 1.15`, inverted `T60(f)` on an 8 s stretch |
| **Multi-SR** | Invariant across `44.1 / 48 / 88.2 / 96 / 192 kHz` and block sizes `16..4096` (`25/25` test matrix) |
| **UI details** | Fixed `960×720`, scales `85..150%` via `setSize`, physical-DPI cache, `highResamplingQuality`, `0` low/medium resampling, `0` `beginTransparencyLayer`, `0%` GUI CPU idle |
| **Platform** | Windows 10/11 x64: **VST3** + **Standalone**; static runtime (no MinGW runtime DLLs); Linux headless CLI for QA and rendering |

All 11 DSP invariants are checked numerically by the release validator
[`src/scripts/validate_iter_6.py`](src/scripts/validate_iter_6.py); the current repository state is
documented in [`docs/SPEC.md`](docs/SPEC.md).

---

## Installation

Prebuilt **Windows x64** release artifacts (`v1.0.0`) are produced locally in `dist/` (gitignored)
and published on the [GitHub Release v1.0.0](https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.0.0):

| Artifact | Contents |
| :--- | :--- |
| **`VESPERA_v1.0.0_Win64_Setup.exe`** | NSIS MUI2 installer with branded 24-bit BMP wizard/header banners: `VST3 Plugin (64-bit)` → `C:\Program Files\Common Files\VST3\Vespera.vst3`, `Standalone Application` → `C:\Program Files\FEDOROV\VESPERA\`, Start Menu / optional Desktop shortcut, `Uninstall.exe` + Windows `Uninstall` registry entry; removes legacy per-user duplicate |
| **`VESPERA_v1.0.0_Win64_Portable.zip`** | Portable bundle: `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`, `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt` |
| **`VESPERA_v1.0.0_Demo_Audio.zip`** | 5 loudness-matched A/B WAVs (24-bit / 48 kHz, `-20 LUFS`, peak `<= -1 dBFS`) + `README_DEMO.txt`: `Dry DI` vs `Rachmaninoff Concert Grand`, `Solo Cello Cantilena`, `Cathedral Principal 8'+4'`, `Crystal Halo (No Shimmer)` |
| **`SHA256SUMS.txt`** | Bare-name SHA-256 checksums for the 3 packages above — verify with `sha256sum -c SHA256SUMS.txt` from inside the download folder |

### System requirements

- **OS:** Windows 10 or 11 x64.
- **CPU:** x86-64 with **SSE2** (no AVX2 required).
- **Host:** any 64-bit VST3 host / DAW (tested with Ableton Live); Standalone app runs without a host.
- **Runtime:** none — the Windows binaries use the static runtime (`0` MinGW DLLs, `3` VST3 exports:
  `ExitDll`, `GetPluginFactory`, `InitDll`).
- **Graphics:** any GPU supporting the host's normal plugin window compositing; the UI itself is a
  software renderer and scales `85–150%`.

### Uninstall

Run **Settings → Apps → VESPERA 1.0.0 → Uninstall** or launch `Uninstall.exe` from
`C:\Program Files\FEDOROV\VESPERA\`. The uninstaller removes the VST3 bundle, Standalone app,
shortcuts and registry entries.

### Build from source

See [`DEPLOY.md`](DEPLOY.md) for the complete WSL2 / Linux + MinGW-w64 cross-compilation guide,
including dependency bootstrap, Linux/Windows Release builds, VST3 deployment, NSIS/Portable
packaging and QA validators.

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

- [`DEPLOY.md`](DEPLOY.md) — build, deploy and packaging runbook (WSL2, MinGW-w64, NSIS, QA).
- [`docs/SPEC.md`](docs/SPEC.md) — As-Is repository specification for `v1.0.0`.
- [`CHANGELOG.md`](CHANGELOG.md) — full iterative history up to `1.0.0`.
- [`docs/PARAMETER_REGISTRY.md`](docs/PARAMETER_REGISTRY.md) — all 48 APVTS parameters.
- [`docs/RESEARCH_DSP.md`](docs/RESEARCH_DSP.md), [`docs/RESEARCH_ACOUSTIC.md`](docs/RESEARCH_ACOUSTIC.md) — DSP and acoustic rationale.
- [`docs/MANIFEST.md`](docs/MANIFEST.md) — repository manifest.
- [`AGENTS.md`](AGENTS.md) — engineering rules and DSP/UI invariants.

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

**VESPERA v1.0.0** · [Luthier Resonator · Embedded ML Sympathetic Harp · Bright Stretch Reverb]
