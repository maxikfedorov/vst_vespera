# VESPERA — As-Is спецификация репозитория (v0.5.1, Итерация 5B1.5)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.5.1`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.5.1` — оптимизированная главная консоль `960×720` по калибровке `5A`/`5B1`
  (software renderer JUCE 7, точный 1:1 scale-кэш, dirty-rect изоляция, `0` transparency layers в hot paint);
  выдвижная шторка `ADVANCED` (5 вкладок, 36 контролов, `Chroma Astrolabe`, `MIDI CC Learn Map`)
  отсутствует и запланирована на `5B2`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`, `iter_2a/`, `iter_3a/`, `iter_4a/`, `iter_5a/`.
- Отчёты: `iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/`, `iter_2a3/`, `iter_2b/`,
  `iter_3a/`, `iter_3b/`, `iter_4a/`, `iter_4b/`, `iter_5a/`, `iter_5b1/`, `iter_5b1_5/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.5.1)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json`/`advanced_layout.json`),
  `sprite_mip_cache.h/.cpp` (синхронный кэш 20 изображений из BinaryData + viewport-кэш 1:1:
  `consolePlateScaled`, 5 непрозрачных RGB-композитов педали `console+underglow+plate`, knob mip `2×`),
  `preset_manager.h/.cpp` (15 заводских + `User`, A/B, Undo/Redo, Mix-Lock), `vespera_console_ui.h/.cpp`
  (`ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`, `TopConsoleBar`, `PedalControls`,
  `BottomConsoleBar`, `AboutOverlay`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--knob-sweep-bench`), `vespera_ui_snapshot.cpp`
  (3 состояния, scale 85/150%, idle-timer, self-test, `--perf-bench`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b1.py`,
  `validate_iter_5b1_5.py`, `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`,
  `render_max_audition_2a2.py`.
- `assets/` (27 файлов, `2 213 759 B` = `2.1112 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`,
  5 плит `pedal_plate_{1_v1,2_glow,3_glow_v2,4_glow_v3,5_glow_v4}.jpg`, `pedal_alpha_mask.png`,
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png` (3 aligned frames `256×256`),
  `voicing_labels_highlight.png` (3 frames `160×48`), `switch_ab_2pos.png`, `fs_button.png`,
  `icon_{undo,redo,save,gear,mixlock,lock_closed,lock_open}.png`, `layout.json`, `advanced_layout.json`,
  `presets_5a.json`.
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`, `docs/runbooks/*`;
  `build_linux/`, `build_win/`, `data/iter_*` — gitignored.
- `docs/iterations/iter_5b1_5/plots/`: `ui_5b1_5_{idle,active,about}_960x720.png`,
  `ui_5b1_5_scale_{85,150}.png`, `ui_5b1_5_snapshot.json`, `perf_before_after_5b1_5.json`,
  `perf_after_raw_5b1_5.json`, `validation_iter_5b1_5.json`.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone` (`v0.5.1`);
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.5.1` (`9 022 954 B`, MD5 `61fa6f150388baacf1fdf7f07d567032`): `0` MinGW DLL,
  3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубль отсутствует.
- `VesperaAssets`: BinaryData вшивает `assets/*.ttf`, `*.png`, `*.jpg`, `*.json`.

## 4. C++20 DSP-тракт `WARMTH + STRINGS + CHAMBER + ML + AETHER` и 48 параметров

- `parameter_registry.h`: 48 параметров (0..47), `kParamSpecs[48]`, `ParameterSnapshot`
  (`alignas(64)`, `std::array<float,48>`); `ParamType::Float/Choice/Bool`; 7 логарифмических осей.
- `VesperaEngine`: стерео/моно; `0` аллокаций/мьютексов/syscalls в `process`; scratch-буферы в `prepare()`;
  `ScopedNoDenormals` (MXCSR FTZ+DAZ); граф `Input Trim → ML sidechain (0 ms) → WARMTH Stage1
  → (Pre Opto) → STRINGS → CHAMBER → (Post Opto) → Routing → AETHER → SYS_MIX → SYS_OUTPUT → SafetyLimiter`.
  Hard-Bypass `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false`: 8 мс fade, побитовый `out == in`.
  Hibernation: 2.0 с тишины входа И выхода (< −120 dBFS), запрет в `LOCK`/`Momentary Freeze`,
  0-сэмпловое пробуждение. Lock-free телеметрия: `inputPeakDb/outputPeakDb`, по-канальные
  `inputPeakLdb/inputPeakRdb/outputPeakLdb/outputPeakRdb`, `EngineDiagnostics`, `HarmonyTelemetry`.
- `WarmthStage`: Hammer Felt, 2× HIIR<8> SSE2 + Class-A triode ADAA1, Opto-Sustain T4B Pre/Post.
- `ChamberStage`: 8 низких мод `2× __m128` TPT/ZDF SVF, voicing formant tilt, controlled semi-hollow
  feedback, mono excitation, Side HPF/Sub-anchor LR4+LR4; `CORE_CHAMBER=0` — no-op.
- `StringsStage`: 24 волновода `C2..B3` `6× __m128`, Thiran+dispersion, Bark-маска, режимы
  Piano/Cello/Drone, `CORE_STRINGS=0` — строгий нулевой выход.
- `HarmonyBrain`: VQT-фронтенд 48 резонаторов, `VesperaHarmNet` (9 222 `float32`), Temperley HMM,
  `RAW/ADAPT/LOCK`, chord-change/damper-огибающая; `g_str[12]`, `p_chg`, `damper_gate`.
- `AetherStage`: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice, N=16 FWHT FDN
  (`max|H_loop|<=0.9997`), CFWR-ADAA1, Smart Piano Damper, Freeze, ортогональный стерео-выход,
  Mid-anchor Side HPF 220 Гц, `CORE_PEDAL=0` — побитовый `0.0` wet. `designBank` защищён control-rate
  throttle (`45 ms`) с мягким slew (`0.55`) при непрерывном движении ручки; общий high-shelf и
  частотная сетка пассивности предвычисляются/оптимизированы, `0` аллокаций.

## 5. UI главной консоли `v0.5.1` (Итерация 5B1.5) и CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize` (`816×612` .. `1440×1080`), без `setTransform`.
- `ConsoleBackground` (`setOpaque(true)`): `console_plate.jpg` (`hall_blend=0.0`, запечённая рамка капсулы
  пресета сохранена), в viewport-режиме рисуется 1:1 `consolePlateScaled` без ресемплинга.
- `PedalFaceplate`: 5 предкомпозитов `console_plate + underglow + pedal_plate_i` (RGB, точный физический
  rect с дробным смещением, запечённым в пиксельную сетку) + SSE2-blend `v1↔glow` в `frameCache_`
  (RGB), без `beginTransparencyLayer`; dirty-rect свечения = видимая зона педали + underglow.
- ROI-фикс и polish `layout.json`: `Undo/Redo` (`91.0,106.0` / `126.0,105.5`, bbox `26×19.09`, ассет `128×94`),
  `A/B` (`108.5,135.5`, `42 px`, исходный тёмный цвет, без hover-подложки), `Save` (`667.0,64.5`, `21×21`,
  crisp `256×256`), `Gear` (`850.5,64.0`, `26×26`, crisp `256×256`), `Mix-Lock` (`147.5,661.0`, bbox `20×20`,
  opacity `0.60` (прозрачность 40%), нативный аспект `84×91`/`91×111`), стрелки `◀/▶`, 6 ручек педали `d=56`,
  `HARMONY` — 3 выровненных кадра `256×256` (hinge `(128,128)`), draw rect `103×103`.
- `PedalControls`: 6 ручек `d=56` (`knobPedalMip` + `mediumResamplingQuality` при повороте), компактный
  value-only readout, `HARMONY` — `55 ms` crossfade `RAW↔LOCK` через `ADAPT` (snap соседних), клик по
  трети/активной зоне, double-click reset, без hover/drag-подложки и тултипа; `VOICING` по углам
  `PIANO -38.559° / CELLO +2.930° / ORGAN +43.072°` с подсветкой активного слова (`voicing_labels_highlight.png`);
  2 футсвича (`press 0.955 / dy +1.1 / 0.84`), 2 процедурных LED. При drag/клике инвалидируется только
  прямоугольник ручки + readout (`dirty_area_ratio < 0.01`), paint пропускает элементы вне clip.
- `LedSegmentMeter`: `IN/OUT` стерео, 52 сегмента/канал, attack 4 мс / decay 120 мс, peak-hold 1.2 с,
  градиент янтарь→шампань, unlit `#231E18`; `updateLevelsAndDirty` возвращает узкие dirty-полосы
  изменившихся столбиков (`dirty_area_ratio ≈ 0.03`), paint рисует только пересекающие clip сегменты.
- `TopConsoleBar`: без программных рамок/фонов/обводок; имя пресета `14.5 px` + `*` + `◀/▶`; `setPresetName`
  и `setUndoRedoState`/`setAbSlot` перерисовывают только изменившуюся область и не инвалидируют bar без
  изменения состояния; иконки `Save/Undo/Redo/Gear`, `A/B` (`switch_ab_2pos.png`, `42 px`), клик `FEDOROV` → `AboutOverlay`.
- `BottomConsoleBar`: `MIX/OUT` латунные ручки `d=44` (`knobBrassMip` + fast rotate), value-only readout,
  `Mix-Lock` (`setOpacity(0.6)` + `drawImage`, без transparency layer), кликабельный `ADVANCED`; drag
  инвалидирует только ручку + readout (`dirty_area_ratio < 0.01`).
- `VesperaLookAndFeel::drawTooltip`: тёмный `obsidian` + латунная рамка + ivory текст.
- `PresetManager`: `Init` + 14 заводских + `User` в `AppData/Vespera/Presets`; меню, `A/B`, `Undo/Redo`,
  `Mix-Lock`; `handleAsyncUpdate` не делает широких repaint во время drag; `resized()` пересобирает
  viewport-кэш `SpriteMipCache::prepareViewport`.
- `AboutOverlay`: панель `[230,150,500,420]`, `VESPERA by FEDOROV`, версия `v0.5.1`, target `v1.0.0`,
  GPLv3; закрытие кликом/ESC.
- Энергобюджет: один `juce::Timer` 60 Гц; при тишине/покое таймер останавливается (`0` repaint),
  пробуждается через `AsyncUpdater` от аудио или взаимодействия мышью.
- `vespera_ui_snapshot`: `--out`, `--suite-dir`, `--prefix`, `--json`, `--perf-bench` (100%/150%:
  full frame idle/active, knob drag WARMTH/MIX, meter tick, glow crossfade, dirty_area_ratio).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset] [--param]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--dead-control-*`, `--feedback-stress-test`, `--triode-core`, `--ml-*`, `--strings-render`,
  `--aether-*`.

## 6. Валидация `validate_iter_5b1_5.py` и результаты

- `src/scripts/validate_iter_5b1_5.py` → `docs/iterations/iter_5b1_5/plots/validation_iter_5b1_5.json`:
  **20 PASS / 0 FAIL**: `assets_le_6mib` (`2.1112 MiB`), `ui_snapshots_5b1_5_suite`, `gui_idle_timer_stops_audit`
  (`idle_repaint_count=0`), `perf_bench_after_before_after_5b1_5` (`@150%`: drag WARMTH `0.25 ms` / MIX
  `0.19 ms` при `dirty_area_ratio 0.0097/0.0082`; meter `0.98 ms` / `0.0298`; glow `0.68 ms`;
  full frame idle `6.2 ms`, active `6.6 ms`), `zero_transparency_layers_in_hot_paint`,
  `visual_parity_vs_5b1` (idle/active/scale150 MAD `0.041..0.063`, PSNR `49.5..53.4`, SSIM `0.9988..0.9994`;
  about MAD `0.135`, SSIM `0.9964` — отличие только в строках версии `v0.5.1`),
  `dsp_knob_sweep_no_spike` (`sweep_rtf_48k ≈ 0.0140`, `0` NaN/Inf, `0` аллокаций),
  `regression_5b1_20_of_20`, `dsp_rt_alloc_zero`, `dsp_null_test_bitexact`, `dsp_silence_sweep_lt_minus120`,
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`, `dsp_hibernation_ge_3x`, `dsp_dead_control_48_of_48`,
  `registry_48_frozen`, `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`,
  `no_modal_loops_in_vst3`, `windows_vst3_v051_build_deploy`.
- `docs/iterations/iter_5b1_5/plots/perf_before_after_5b1_5.json`: baseline `5B1` (`d8823d3`) и AFTER `5B1.5`
  на `100%` и `150%`; ускорение drag `106×/129×`, meter `31×`, glow `64×`, full frame `3.9×/4.6×`;
  `knob-sweep` `RTF 0.0624 → 0.0140` (`4.3×`), max block `883 → ~290 мкс`.
- Регрессия `validate_iter_5b1.py`: **20/20 PASS**; `validate_iter_4b.py`: **19/19 PASS**.

## 7. Текущая граница: что отсутствует в репозитории

- Выдвижная шторка `ADVANCED` (`y=360..720`, 5 вкладок, 36 контролов, `SpotlightOverlay`,
  `ChromaAstrolabe`, `MidiCcLearnMap`, `MidiCcRouter`, 5 полотен) не реализована в боевом UI;
  в `v0.5.1` присутствует только кликабельный язычок `ADVANCED` с тултипом/подсветкой.
- Медиа-витрина, `README.md`, `LICENSE`, `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt` и релиз `v1.0.0`
  отсутствуют; `docs/SPEC.md` синхронизирован с фактическим состоянием `v0.5.1`.
