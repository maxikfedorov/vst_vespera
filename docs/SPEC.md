# VESPERA — As-Is спецификация репозитория (v1.0.0 + Итерация 7B)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb для
  баритона и гитары (Stereo VST3 & Standalone, Linux headless CLI QA; AU/VST3/Standalone macOS
  Universal в CMake-политике), GNU GPLv3, версия `1.0.0` (бамп на `1.1.0` — в `7D`).
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v1.0.0` — главная консоль `960×720` + выдвижная шторка `ADVANCED` (`y=360..720`,
  `170 ms` slide, 5 вкладок, 36 контролов) в полише `5B2.8`; в `7B` визуал/раскладка не менялись
  (только `#include <emmintrin.h>` заменён на `simd_compat.h` в `vespera_console_ui.cpp`).
- Документы: `README.md`, `DEPLOY.md`, `LICENSE` (GNU GPLv3), `docs/MANIFEST.md`,
  `docs/PARAMETER_REGISTRY.md`, `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  `docs/POSTMORTEM_BEST_PRACTICES.md`, RFC/отчёты `iter_1a/`..`iter_7a/`, `iter_7b/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 1.0.0)`), `README.md`, `DEPLOY.md`, `LICENSE`,
  `CHANGELOG.md`, `TODO.md`, `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/`,
  `cmake/`, `assets/`, `installer/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `installer/`: `vespera.rc` (`IDI_ICON1` + `VERSIONINFO 1.0.0.0`, `FEDOROV`, `VESPERA`),
  `vespera_setup.nsi` (NSIS MUI2 `v1.0.0`), фирменные 24-bit BMP, `RELEASE_NOTES_v1.0.0.md`.
- `src/dsp/`: `parameter_registry.h`, `fast_math.h` (+`exp2Approx`/`exp2ApproxVec`),
  `simd_compat.h` (кроссплатформенный слой SSE2/NEON, HIIR aliases, `u8` mix16, `ScopedNoDenormals`),
  `warmth_stage.h`, `chamber_stage.h`, `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B),
  `strings_stage.h`, `aether_stage.h`, `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp`, `sprite_mip_cache.h/.cpp`,
  `preset_manager.h/.cpp`, `vespera_console_ui.h/.cpp`, `advanced_drawer.h/.cpp` (визуал `5B2.8`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (все `--dump-params`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--feedback-stress-test`, `--dead-control-*`, `--triode-core`, `--ml-*`, `--strings-render`,
  `--aether-*` + новые `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`,
  `--hibernation-memory-test`, `--aether-zip-test`), `vespera_ui_snapshot.cpp` (snapshot suite
  `ui_1_0_0`, self-tests `advanced_controls/choice_geometry/midi_arrows/tooltip/click_outside/
  collapse_chevron/panel_geometry/slide_close_ghosting/midi_cc_router/daw_contract`, idle-аудит,
  `--perf-bench`, `--hidpi-parity-test`, `--slide-close-ghosting-test`, `--audio-wcet-bench`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `package_release.sh`,
  `build_iter_6_media.py`, `render_demo_audio.py`, `calibrate_ui_5a.py`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_6.py`,
  `validate_iter_7b.py` (Linux CLI + snapshot + MinGW hygiene, 28 гейтов), прототипы `proto_*`,
  `eda_*`, `train_harmnet_3a.py`.
- `assets/` (`28` файлов, `3 380 381 B` = `3.2238 MiB` при бюджете `6.0 MiB`): 4 TTF,
  `console_plate.jpg` (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`),
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png`,
  `voicing_labels_highlight.png`, `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `vespera.ico`
  (7-слойный DIB `16..256 px`, 32-bit BGRA, `372 526 B`), `layout.json`, `advanced_layout.json`,
  `presets_5a.json`.
- `docs/media/` (`8` файлов, `2 997 414 B` = `2.8586 MiB`): `vespera_hero.jpg`,
  `vespera_piano_editorial.jpg`, `vespera_macro_fholes.jpg`, `vespera_harmony_art.jpg`,
  `vespera_avatar_512.png`, `ui_main_console.png`, `ui_advanced_astrolabe.png`, `ui_advanced_midi.png`.
- `docs/iterations/iter_7b/plots/validation_iter_7b.json`; `docs/iterations/iter_7a/iter_7a_*.md`.

## 3. Сборка, toolchain и зависимости

- Политика флагов (`CMakeLists.txt`): Linux GCC/Clang и MinGW-w64 — строго
  `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX/AVX2/native);
  MSVC x64 — `/O2 /fp:precise /EHsc /bigobj` (без `/arch:AVX*`); macOS Apple — `-O3 -fno-math-errno
  -ffp-contract=fast` без x86-only флагов. `CMAKE_CXX_STANDARD 20`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы
  ONNX Runtime/LibTorch/TFLite не подключены). Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`,
  `matplotlib 3.9.4`, `soundfile 0.13.1`, `Pillow 11.3.0`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь, только Linux),
  `Vespera_VST3`, `Vespera_Standalone`.
- Windows MinGW-w64 posix cross (`build_win/`, gitignored): `VST3_AUTO_MANIFEST FALSE` (кросс без Wine),
  `strip --strip-unneeded`, `installer/vespera.rc` вместо `Vespera_rc_lib` для `WIN32`; локальная
  сборка `v1.0.0`: `Vespera.vst3` `10 333 674 B` (SHA-256 `a57055e1…`), `Vespera.exe` `11 538 008 B`
  (SHA-256 `badd17d7…`), `0` MinGW DLL, 3 экспорта (`ExitDll/GetPluginFactory/InitDll`), 0 modal loops.
- Windows MSVC: `VST3_AUTO_MANIFEST TRUE` (`moduleinfo.json`), `installer/vespera.rc` подключается в
  `WIN32` для `Vespera_VST3`/`Vespera_Standalone`. macOS: `FORMATS AU VST3 Standalone`,
  `BUNDLE_ID com.fedorov.vespera`, `Fedr`/`Vspa`, AU тип по умолчанию `aumx`
  (`kAudioUnitType_MusicEffect`, MIDI CC сохраняется); `vespera_ui_snapshot` только Linux.
- `VesperaAssets`: BinaryData вшивает `assets/*.ttf`, `*.png`, `*.jpg`, `*.json` (`.ico` не вшивается).

## 4. C++20 DSP-тракт `WARMTH + STRINGS + CHAMBER + ML + AETHER` и 48 параметров

- `parameter_registry.h`: 48 параметров, `kParamSpecs[48]`, `ParameterSnapshot` (`alignas(64)`),
  `ParamType::Float/Choice/Bool`, 7 логарифмических осей; 48 APVTS ID заморожены.
- `VesperaEngine`: стерео/моно `1→1`, `1→2`, `2→2`; `Process(..., bool offline=false)`; `isNonRealtime()`
  запрещает Zero-Idle Hibernation в offline и будит движок на 0-м сэмпле; `0` аллокаций/мьютексов/
  syscalls; `ScopedNoDenormals` (x86 MXCSR FTZ+DAZ, ARM64 FPCR.FZ bit 24); граф `Input Trim → ML
  sidechain (0 ms) → WARMTH Stage1 → (Pre Opto) → STRINGS → CHAMBER → (Post Opto) → Routing → AETHER →
  SYS_MIX → SYS_OUTPUT → SafetyLimiter`; Hard-Bypass 8 ms fade bit-exact; hibernation 2.0 с тишины
  входа+выхода, запрет в `LOCK`/`Drone`/`Momentary Freeze`, 0-sample wake; lock-free телеметрия.
- `WarmthStage`: Hammer Felt, 2× HIIR<8> + Class-A triode ADAA1, T4B Opto Pre/Post; непрерывные
  control-rate счётчики `ctrlPhase_`/`optoPhase_` и честная телеметрия `meanOptoGrDb` на рваных блоках.
- `ChamberStage`: 8 низких мод `2× f32x4` TPT/ZDF SVF, voicing tilt, semi-hollow feedback, Side HPF/
  Sub-anchor LR4+LR4, непрерывный `fbCtr_`; `CORE_CHAMBER=0` — no-op.
- `StringsStage`: 24 волновода `C2..B3` `6× f32x4`, Thiran+dispersion, Bark-маска, Piano/Cello/Drone,
  непрерывный `vibCounter_`; `CORE_STRINGS=0` — строгий нулевой выход.
- `HarmonyBrain`: VQT-фронтенд 48 резонаторов, `VesperaHarmNet` (9 222 `float32`), Temperley HMM,
  `RAW/ADAPT/LOCK`, chord-change/damper; `reset()` обнуляет все 24 GRU-состояния и историю (сон/пробуждение).
- `AetherStage`: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice, N=16 FWHT FDN
  (`max|H_loop| <= 0.9997`), CFWR-ADAA1 с DC-block 120 Hz и каскадом 2× HPF2 Butterworth ~420 Hz,
  Smart Piano Damper, Freeze, Mid-anchor 220 Hz, `CORE_PEDAL=0` — побитовый `0.0` wet;
  `designBankFast` на control-hop 32 сэмпла: SIMD `exp2ApproxVec`, 20-точечная fast-passivity,
  линейная рампа коэффициентов 32 сэмпла, статическое уточнение `designBankExact` (256-точечная
  пассивность) после успокоения; `0` аллокаций.
- `simd_compat.h`: `vespera::simd::f32x4` (`__m128` на x86_64 / `float32x4_t` на ARM64 NEON), обёртки
  арифметики/сравнений/shuffle/`exp2ApproxVec`, `mix16_u8`, HIIR aliases `Upsampler2x/Downsampler2x`
  (`Sse` на x86, `Neon` на ARM64, `Fpu` fallback), `ScopedNoDenormals`.

## 5. UI главной консоли и шторки `ADVANCED` `v1.0.0` и CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize`, без `setTransform`; `highResamplingQuality` везде,
  `0` low/medium resampling, `0` `beginTransparencyLayer`; 5-ступенчатый кроссфейд `PedalFaceplate`
  (`simd::mix16_u8`), 5 RGB-композитов, physical-DPI `SpriteMipCache`.
- Главная консоль: `ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`, `TopConsoleBar`,
  `PedalControls` (6 ручек `d=56`, `HARMONY` 55 ms crossfade, `VOICING`, 2 футсвича, 2 LED),
  `BottomConsoleBar` (`MIX/OUT` d=44, Mix-Lock, запечённая трапеция `ADVANCED`, мягкая радиальная
  подсветка слова), `AboutOverlay`, `PresetManager` (15 пресетов, A/B, Undo/Redo, Mix-Lock).
- **`AdvancedDrawer`**: `y=360..720`, `170 ms` smoothstep slide, 5 вкладок (`192×38`), 36/36 контролов
  (29 Float `d=50` с 27 рисками, 6 Choice, `SYS_MIDI_CHANNEL` капсула `◀/▶`), `SpotlightOverlay`,
  `ChromaAstrolabe` (live-телеметрия), `MidiCcMapPanel`, шеврон `── ∨ ──` с hover-рассеянием,
  dirty-rect `x=320..640, y=678..720`; таймер останавливается в покое.
- **`MidiCcRouter`**: lock-free `ccToParam_[128]`, `learnTargetParam_`, `pendingLearnedCc_`,
  `pendingNorm_[48]`, `audioTargetNorm_[48]`, `ccSeq_/syncedSeq_`, `dirtyMask_`; `applyAudioTargets()`
  в `processBlock` до `engine_.process` даёт сглаженный (`tau≈8 ms`, `convertFrom0to1`, Bool/Choice
  квантование) CC в том же блоке и в offline без message thread; message thread — `AsyncUpdater` +
  `beginChangeGesture`/`setValueNotifyingHost` с `UndoManager::beginNewTransaction("MIDI CC")`;
  `Timer 50 ms` закрывает жест по простою `>=250 ms` и останавливается при отсутствии жестов;
  деструктор закрывает активные жесты; `MIDI_CC_MAP` только в состоянии инстанса; `producesMidi()==false`
  → `processBlock` очищает `midiMessages` после роутера; `0` аллокаций в аудиопотоке.
- `vespera_ui_snapshot`: префикс `ui_1_0_0`, `VESPERA v1.0.0 · 48 APVTS · Stereo`; 5 вкладок, about,
  hover, `mid_close_0p5`, scale 85/150, HiDPI 1.5×, 10 self-tests (включая `midi_cc_router` и
  `daw_contract`: tail length/LOCK/Drone/Freeze `inf`, layouts `1→1/1→2/2→2`, `1→2` dual-mono bypass),
  idle-аудит, `--audio-wcet-bench` (processBlock 32/64 @48 kHz).
- `vespera_cli`: режимы §2; `--preset` поддерживает `P1..P6`, `P8`, `P10..P12`, `P1_*`..`P12_*`;
  `--aether-cfwr-core` — диагностический изолированный CFWR-ADAA1 core.

## 6. Валидация `validate_iter_7b.py` и результаты

- `src/scripts/validate_iter_7b.py` → `docs/iterations/iter_7b/plots/validation_iter_7b.json`:
  **28 PASS / 0 FAIL** (`all_pass=true`, версия `1.0.0`).
- DSP/CLI: `apvts_48_frozen` (48 уникальных ID), `dsp_rt_alloc_zero` (`0` alloc/NaN),
  `dsp_null_test_bitexact` (`0.0`), `dsp_silence_sweep_lt_minus120` (< -120 dBFS, DC `0.0`),
  `dsp_limiter_ceiling_le_minus0p09` (`-0.0999999 dBFS`), `dsp_multi_sr_25_25_rtf_lt_0p015_0p030`
  (`RTF 0.014… @48k / 0.027… @96k`), `dsp_hibernation_ge_3x_lock_freeze` (`speedup ~217×`, zero-sample
  wake, LOCK не спит, denormal ratio `< 1.05`), `dsp_feedback_stress_and_knob_sweep` (DC `< -70 dBFS`,
  `knob_sweep RTF ~0.0148 < 0.015`, `0` alloc/NaN).
- 7B-гейты: `wcet_blocks_32_64_p999_lt_0p60_max_lt_1p0` (`p99.9 23.1/31.7 µs`, `max 55/64 µs`,
  ratios `0.035/0.024` и `0.083/0.048`), `audio_wcet_processblock_32_64` (`p99.9 14.0/25.5 µs`,
  `max 17.5/29.6 µs`, ratios `0.021/0.019` и `0.026/0.022`), `ragged_blocks_1_7_13_197_invariant`
  (`rms_diff_ratio <= 0.0049`, `0` alloc/NaN), `offline_hibernation_bitexact_no_sleep`
  (`sleep_transitions 0`, `max_abs_diff 0.0`, offline wake), `hibernation_memory_clean_after_sleep`
  (`max_telemetry_diff 0.0`), `aether_zip_smooth_no_45ms_plateaus` (`3000/3000` updates,
  `ramp_max_step_ratio 0.0194 <= 1/32`, `RTF 0.0047`), `aether_static_ir_parity_and_passivity`
  (`g_base/g_damp diff 0.0 default`, `6.3e-6/1.7e-6` stretch 8, `max|H_loop| 0.949679/0.975242 <= 0.9997`),
  `aether_stress_no_nan_dc_lt_minus70`, `cfwr_diff_tone_suppression_ge_12db_dc_lt_minus70`
  (`300 Hz: -28.79 dB`, подавление `13.70 dB` к `v1.0.0 -15.086 dB`, DC `-98.4 dBFS`).
- UI/self-tests: `ui_snapshots_v100_suite_and_selftests` (все 10 self-tests `ok`, включая
  `midi_cc_router`: same-block CC, очистка MIDI, gesture begin/end, таймер остановлен, Undo,
  деструктор; `daw_contract`: tail `6.25/15 s`, `inf` для LOCK/Drone/Freeze, layouts, 1→2 dual-mono),
  `gui_idle_zero_cpu` (`idle_repaint_count=0`, таймер остановлен).
- Гигиена/сборка: `dsp_isolation_and_simd_compat` (0 JUCE в `src/dsp`, 0 raw intrinsics в стадиях),
  `sse2_flags_no_avx2_and_platform_cmake` (Linux/MinGW SSE2, MSVC, macOS AU/VST3/Standalone),
  `utf8_source_audit_zero`, `no_modal_loops_in_vst3`, `assets_le_6mib` (`3.2238 MiB`, 28 файлов),
  `windows_mingw_cross_build_hygiene` (`0` MinGW DLL, 3 экспорта). `pluginval`/`vst3validator`/`auval`
  локально не установлены — прогон в `7D` CI (зафиксировано гейтом-информацией).

## 7. Текущая граница: что отсутствует в git-репозитории

- `dist/` (релизные пакеты `v1.0.0`), `build_linux/`, `build_win/`, `external/`, `.venv/`, `.temp/` —
  gitignored; артефакты воспроизводятся `src/scripts/package_release.sh` и CMake.
- `user/` — read-only материал Заказчика, исключён из git (`.gitignore`) и из релизных пакетов.
- `docs/iterations/iter_7b/` содержит отчёт и JSON валидатора; ветка `main` содержит коммиты `7A`
  (`e5b1a8e`) и `7B`; `git push`, теги и GitHub Release в `7B` не выполнялись (только по прямой
  команде Заказчика в `7D`). Опубликованный GitHub Release `v1.0.0` остаётся актуальным релизом.
