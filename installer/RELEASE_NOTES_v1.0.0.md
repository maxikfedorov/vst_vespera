![VESPERA by FEDOROV — Luthier Resonator](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/vespera_hero.jpg)

# VESPERA v1.0.0 — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb

**VESPERA by FEDOROV** is a pure C++20 / SSE2 hybrid resonator and stretch-reverb instrument for
baritone and guitar. It turns a dry DI into a living wooden body with a sculpted tube warmth stage,
a physical chamber, a 24-string sympathetic harp guided by an embedded neural harmony brain, and a
bright `AETHER` stretch reverb with an inverted `T60(f)` spectrum. No external ML runtime, no AVX2
requirement, no cloud calls.

## Download

| Asset | Description | Size | SHA-256 |
| :--- | :--- | ---: | :--- |
| **`VESPERA_v1.0.0_Win64_Setup.exe`** | Windows x64 NSIS installer: `VST3 Plugin (64-bit)` + `Standalone Application`, branded MUI2 banners, Start Menu / optional Desktop shortcut, `Uninstall.exe`, Windows `Uninstall` registry entry | `11 337 912 B` | `7958d7fc73a49083bc2163cacd664c0fee081f4973e38a2dc50cfce682130995` |
| **`VESPERA_v1.0.0_Win64_Portable.zip`** | Portable bundle: `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`, `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt` | `12 316 372 B` | `9d417d5e60da1e8da99a8d211ee31f25eac04b7fac1f53e9dd58eabad1966307` |
| **`VESPERA_v1.0.0_Demo_Audio.zip`** | 5 loudness-matched WAV files (`-20 LUFS`, 24-bit / 48 kHz) + `README_DEMO.txt`: Dry DI, Rachmaninoff Concert Grand, Solo Cello Cantilena, Cathedral Principal 8'+4', Crystal Halo (No Shimmer) | `11 874 525 B` | `eadb04dfeb3671bcd535f74eff6c6b59e1e98682847abc6585bf2a716db4f2bd` |
| **`SHA256SUMS.txt`** | Checksums with bare file names for the 3 packages above (`cd dist && sha256sum -c SHA256SUMS.txt`) | `293 B` | `d4b869590e5a63d9a280b5d85e80fee77f8fdd43d079a2455eb06b7a276515e5` |

## Installation

1. Download **`VESPERA_v1.0.0_Win64_Setup.exe`** and run it as Administrator.
2. Choose components:
   - `VST3 Plugin (64-bit)` → `C:\Program Files\Common Files\VST3\Vespera.vst3`;
   - `Standalone Application` → `C:\Program Files\FEDOROV\VESPERA\` + Start Menu shortcut
     (optionally a Desktop shortcut).
3. The installer removes any stale per-user duplicate at
   `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3` so Ableton Live cannot load an old copy.
4. Or use **`VESPERA_v1.0.0_Win64_Portable.zip`** without installation.

**System requirements:** Windows 10/11 x64, SSE2 CPU (AVX2 not required), 64-bit VST3 host for the
plugin. No runtime is needed: 0 MinGW DLLs, static runtime, exactly 3 VST3 exports (`ExitDll`,
`GetPluginFactory`, `InitDll`).

## Interface

![VESPERA main console](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_main_console.png)

![VESPERA Chroma Astrolabe](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_advanced_astrolabe.png)

![VESPERA MIDI CC Learn Map](https://raw.githubusercontent.com/maxikfedorov/vst_vespera/main/docs/media/ui_advanced_midi.png)

## Four orthogonal modules

- **`WARMTH`** — Hammer Felt transient shaping, 2× HIIR-8 SSE2 oversampling, Class-A triode `ADAA1`
  non-linearity, Opto-Sustain T4B compression (Pre/Post). Stage 1 direct path is 0 ms.
- **`CHAMBER`** — physical guitar/baritone body: 8 low modes from `2× __m128` TPT/ZDF SVF, voicing
  formant tilt, controlled semi-hollow feedback, mono excitation, Side HPF / Sub-anchor LR4+LR4.
- **`STRINGS + Embedded ML Harmony Brain`** — 24 waveguides `C2..B3` (`6× __m128`), Thiran +
  dispersion, Bark masking, Piano / Cello / Drone modes. The 0-ms sidechain drives a 48-resonator VQT
  and `VesperaHarmNet` (9,222 `float32` parameters, trained on a 100% clean royalty-free/synthetic
  corpus) with Temperley HMM `RAW / ADAPT / LOCK`, chord-change and damper envelopes.
- **`AETHER`** — bright stretch reverb: 0-ms transient suppressor, pre-delay, 4-cascade normalized
  lattice allpass, N=16 FWHT FDN (`max|H_loop| <= 0.9997`), `CFWR-ADAA1`, Smart Piano Damper, Freeze
  latch, orthogonal stereo output, Mid-anchor Side HPF at 220 Hz, inverted `T60(f)` with
  `Bass Ratio < 0.70` and `Treble Ratio > 1.15`.

## 15 presets (`Init` + 14 factory)

| Category | Presets |
| :--- | :--- |
| **Init** | `Init` |
| **Amp-less Grand Baritone** | `Rachmaninoff Concert Grand`, `Intimate Felt Upright`, `Iron Bell Bass`, `Romantic Nocturne` |
| **Cello & Vocal Cantilena** | `Solo Cello Cantilena`, `Opera Bass-Baritone`, `Chamber Strings Trio` |
| **Cathedral Organ & Drone** | `Cathedral Principal 8'+4'`, `Notre-Dame Mixture`, `Sub-Bass Liturgy Drone` |
| **Bright Stretch Aether** | `Silk Plate Bloom`, `Crystal Halo (No Shimmer)` |
| **TENEBRAE → VESPERA Hybrid** | `Dark Cathedral Lead`, `Monolith Baritone Wall` |

Plus `A/B`, `Undo/Redo`, `Mix-Lock`, user presets, a `Chroma Astrolabe` live harmony view, RT-safe
`MIDI CC Learn Map` (right-click any parameter), UI scaling `85–150%`, physical-DPI caching and
`0%` GUI CPU idle.

## Key engineering numbers

- **48 frozen APVTS parameters**, pure **C++20 / strict SSE2** (`-O3 -fno-math-errno
  -ffp-contract=fast -mfpmath=sse -msse2`), no AVX2, no ONNX Runtime / LibTorch / TFLite.
- **0 RT allocations**, 0 mutexes, 0 syscalls, 0 strings, 0 `setValueNotifyingHost` in
  `processBlock`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); bit-exact Hard-Bypass after 8 ms.
- **RTF `0.013055 @ 48 kHz`** and **`0.024987 @ 96 kHz`** (budget `< 0.015` / `< 0.030`);
  multi-SR matrix `25/25` (`44.1 / 48 / 88.2 / 96 / 192 kHz`).
- **Zero-Idle Hibernation** (`184.8×` measured, 0-sample wake, never sleeps in `LOCK` or Freeze);
  silence sweep `< -120 dBFS`, DC `== 0.0`; limiter ceiling `-0.0999999 dBFS`.
- **28/28 QA gates PASS** (`src/scripts/validate_iter_6.py`): DSP/CLI invariants, source/build
  hygiene, UI snapshot v1.0.0, assets budget, 7-layer DIB `.ico`, NSIS installer/Portable/ZIP
  integrity, SHA-256 verification and loudness-matched demo audio.
- **UI v1.0.0:** fixed `960×720`, scales `85/100/115/130/150%` via `setSize`, 5 `ADVANCED` tabs,
  36 controls, waveform/astrolabe/MIDI panels, `0` low/medium resampling, `0` transparency layers.

## Documentation & license

- [README.md](https://github.com/maxikfedorov/vst_vespera/blob/main/README.md)
- [DEPLOY.md](https://github.com/maxikfedorov/vst_vespera/blob/main/DEPLOY.md)
- [docs/SPEC.md](https://github.com/maxikfedorov/vst_vespera/blob/main/docs/SPEC.md)
- [CHANGELOG.md](https://github.com/maxikfedorov/vst_vespera/blob/main/CHANGELOG.md)
- [LICENSE](https://github.com/maxikfedorov/vst_vespera/blob/main/LICENSE) — GNU General Public License v3.0

Copyright © **FEDOROV**. VESPERA is free software licensed under **GNU GPLv3**.
