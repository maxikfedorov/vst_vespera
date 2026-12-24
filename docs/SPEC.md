# VESPERA — As-Is спецификация репозитория (v0.6.0, Итерация 5B2)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.6.0`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.6.0` — главная консоль `960×720` по калибровке `5A`/`5B1`/`5B1.6` + выдвижная шторка
  `ADVANCED` (`y=360..720`, `170 ms` slide, 5 вкладок, 36 контролов), `SpotlightOverlay`, живая
  `Chroma Astrolabe`, интерактивная `MIDI CC Learn Map`, RT-safe `MidiCcRouter` + MIDI Learn и
  чистая музейная карточка `AboutOverlay`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`..`iter_5a/`.
- Отчёты: `iter_0/`..`iter_5a/`, `iter_5b1/`, `iter_5b1_5/`, `iter_5b1_6/`, `iter_5b2/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.6.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json` и
  `advanced_layout.json`: 5 вкладок, 36 контролов, right-panel геометрия `ChromaAstrolabe`/`MidiCcMap`,
  clean-about), `sprite_mip_cache.h/.cpp`, `preset_manager.h/.cpp`, `vespera_console_ui.h/.cpp`
  (`ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`, `TopConsoleBar`, `PedalControls`,
  `BottomConsoleBar`, `AboutOverlay`), `advanced_drawer.h/.cpp` (`AdvancedControlCell`,
  `AdvancedDrawer`, `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`, `formatAdvancedValue`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--knob-sweep-bench`), `vespera_ui_snapshot.cpp`
  (snapshot suite, 5 открытых вкладок шторки, about, self-test контролов/MIDI, idle-аудит с открытой
  вкладкой IV, `--perf-bench` включая `hidpi_150` и `advanced_hidpi_150`, `--hidpi-parity-test`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b1_6.py`,
  `validate_iter_5b2.py`, `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (27 файлов, `3 008 187 B` = `2.8688 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`
  (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`), `knob_pedal.png`,
  `knob_console_brass.png`, `toggle_harmony_3pos.png`, `voicing_labels_highlight.png`,
  `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `layout.json`, `advanced_layout.json`
  (5 вкладок; I–III full-width `4×2` без картинок-заглушек, IV–V `3×2` + right panel, 36 контролов,
  `paintings: []`, clean-about), `presets_5a.json`.
- `docs/iterations/iter_5b2/plots/`: `ui_5b2_{idle,active,about}_960x720.png`,
  `ui_5b2_tab1..tab5_960x720.png`, `ui_5b2_scale_{85,150}.png`, `ui_5b2_snapshot.json`,
  `perf_5b2_raw.json`, `ui_5b2_advanced_tabs_review.png`, `ui_5b2_about_and_hidpi_review.png`,
  `validation_iter_5b2.json`.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`
  (включая `midi_cc_router.cpp`, `advanced_drawer.cpp`), `vespera_cli`, `vespera_ui_snapshot`
  (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone`
  (`v0.6.0`); `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`,
  `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.6.0` (`9 921 002 B`, MD5 `a9e14abbc5b3bd8501e587ae5d6893b7`): `0` MinGW DLL,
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
  0-сэмпловое пробуждение. Lock-free телеметрия: `inputPeakDb/outputPeakDb`, по-канальные пики,
  `EngineDiagnostics`, `HarmonyTelemetry`.
- `WarmthStage`: Hammer Felt, 2× HIIR<8> SSE2 + Class-A triode ADAA1, Opto-Sustain T4B Pre/Post.
- `ChamberStage`: 8 низких мод `2× __m128` TPT/ZDF SVF, voicing formant tilt, controlled semi-hollow
  feedback, mono excitation, Side HPF/Sub-anchor LR4+LR4; `CORE_CHAMBER=0` — no-op.
- `StringsStage`: 24 волновода `C2..B3` `6× __m128`, Thiran+dispersion, Bark-маска, режимы
  Piano/Cello/Drone, `CORE_STRINGS=0` — строгий нулевой выход.
- `HarmonyBrain`: VQT-фронтенд 48 резонаторов, `VesperaHarmNet` (9 222 `float32`), Temperley HMM,
  `RAW/ADAPT/LOCK`, chord-change/damper-огибающая; `g_str[12]`, `p_chg`, `damper_gate`.
- `AetherStage`: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice, N=16 FWHT FDN
  (`max|H_loop|<=0.9997`), CFWR-ADAA1, Smart Piano Damper, Freeze, ортогональный стерео-выход,
  Mid-anchor Side HPF 220 Гц, `CORE_PEDAL=0` — побитовый `0.0` wet; `designBank` — control-rate
  throttle `45 ms` / slew `0.55`; precomputed high-shelf/passivity grid, `0` аллокаций.

## 5. UI главной консоли и шторки `ADVANCED` `v0.6.0` и CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize` (`816×612` .. `1440×1080`), без `setTransform`.
- Physical-DPI viewport-кэш `SpriteMipCache::prepareViewport(..., dpiScale)` + ленивый
  `ensureViewport` в `paint()`; `highResamplingQuality` везде (в `src/ui/` `0` low/medium resampling,
  `0` `beginTransparencyLayer`); консоль `console_plate.jpg` `2304×1728`, плиты `1536×1536`.
- Главная консоль: `ConsoleBackground` (`setOpaque(true)`), `PedalFaceplate` (5 RGB-композитов +
  SSE2-кроссфейд), `LedSegmentMeter` (dirty-полосы), `TopConsoleBar`, `PedalControls` (6 ручек `d=56`,
  value-only readout, `HARMONY` 55 ms crossfade, `VOICING` highlight, 2 футсвича, 2 LED),
  `BottomConsoleBar` (`MIX/OUT` d=44, Mix-Lock 0.60 opacity, кликабельный `ADVANCED` язык).
- **`AdvancedDrawer` (`src/ui/advanced_drawer.*`)**: `y=360..720`, `170 ms` smoothstep slide, единый
  physical-DPI snapshot (`buildSlideSnapshot` → 1:1 `drawImageAt`), затем живые дочерние компоненты;
  5 вкладок (`I. WARMTH & CHAMBER`..`V. STAGE & MIDI`), тёмный обсидиан, латунные hairline, золотая
  активная линия; нижний язычок `ADVANCED ▼` закрывает шторку.
- **36/36 контролов:** вкладки I–III — полноширинная сетка `4×2` (`x=132/364/596/828`, без картинок),
  IV–V — `3×2` (`x=116/297/478`) + right panel; 29 `Float` (латунный мини-кноб `knob_console_brass.png`,
  12-рисковая шкала-дуга, заглавная подпись, форматированное значение `8.0 s`/`65%`/`4500 Hz`/`-3.0 dB`/`1.00×`,
  double-click default, Shift/Ctrl fine drag, dirty-rect только своей ячейки `<2%`), 7 `Choice`
  (6 утопленных вертикальных списков с точкой-индикатором + `SYS_MIDI_CHANNEL` капсула `◀ / ▶` с меню 17 опций).
- **`SpotlightOverlay`**: приглушает верхнюю консоль и подсвечивает релевантные ручки педали по вкладке
  (I `WARMTH,CHAMBER`; II `STRINGS,CHAMBER`; III `STRETCH,SHEEN,PEDAL`; IV `STRINGS,PEDAL`;
  V `CHAMBER,PEDAL`), синхронизирован со slide, не блокирует клики (`hitTest=false`).
- **`ChromaAstrolabe`** (вкладка IV): статический фон (рамка, виньетка, заголовок, 12-нотный компас
  `C..B`, кольца) кэшируется в physical-DPI `staticCache_` через `ensureStaticCache` и блитится 1:1;
  живой слой (узлы `chroma`/`g_str`, золотые хорды, central key `C#`/`MINOR`/`—`, `ENTROPY H`, `KEY LOCK`
  bar `w_key`, `DAMPER` линза) читает `copyHarmonyTelemetry()` в общем 60 Гц таймере; при тишине/покое
  таймер останавливается (`idle_repaint_count=0` даже на открытой IV вкладке).
- **`MidiCcMapPanel`** (вкладка V): таблица `CC # → Parameter → LEARN → VALUE` (до 8 строк), статус
  активного Learn, кнопки `Clear Selected` / `Clear All`, подсказка `Right-click any knob: MIDI Learn (CC)`.
- **Правый клик** на любом параметрическом контроле (6 ручек педали, `HARMONY`, `VOICING`, футсвичи,
  `MIX/OUT`, все 36 контролов шторки) открывает тёмное меню `MIDI Learn (CC)`, `Clear MIDI CC` (если
  назначен), `Reset to Default`.
- **`MidiCcRouter` (`src/processor/midi_cc_router.*`)**: `std::atomic<int8_t> ccToParam_[128]`,
  `learnTargetParam_`, `pendingLearnedCc_`, `std::atomic<float> pendingNorm_[48]`, `dirtyMask_`;
  `processBlock` фильтрует CC по `SYS_MIDI_CHANNEL` (`Omni`/1..16), захватывает Learn, пишет normalized
  `ccVal/127` и `triggerAsyncUpdate()` (`0` аллокаций/мьютексов/строк/`setValueNotifyingHost`);
  message thread применяет к APVTS; `MIDI_CC_MAP` хранится в состоянии инстанса и не затирается пресетами.
- **`AboutOverlay`**: музейная карточка `[230,150,500,420]` — `VESPERA`, `by FEDOROV`, латунная линия,
  описание, 2 спецификации, футер `v0.6.0 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`, кнопка `Close`
  (ровные отступы, без дублирования строк и дев-жаргона).
- `PresetManager`: `Init` + 14 заводских + `User`, `A/B`, `Undo/Redo`, `Mix-Lock`; `handleAsyncUpdate`
  не делает широких repaint во время drag; `Timer` 60 Гц останавливается в покое.
- `vespera_ui_snapshot`: `--out`, `--suite-dir`, `--prefix`, `--json`, `--hidpi-dir`, `--perf-bench`,
  `--hidpi-parity-test`; suite пишет `ui_5b2_tab1..5_960x720.png`, `ui_5b2_about_960x720.png`,
  self-test `advanced_controls_selftest`, `midi_cc_router_selftest`, idle-аудит с шторкой.
- `vespera_cli`: `--dump-params`, `--in/--out [--preset] [--param]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--dead-control-*`, `--feedback-stress-test`, `--triode-core`, `--ml-*`, `--strings-render`, `--aether-*`.

## 6. Валидация `validate_iter_5b2.py` и результаты

- `src/scripts/validate_iter_5b2.py` → `docs/iterations/iter_5b2/plots/validation_iter_5b2.json`:
  **21 PASS / 0 FAIL**:
  - `ui_snapshots_5b2_suite` (`VESPERA v0.6.0`, 5 open tabs `960×720`, about, self-test, 20 decoded images),
  - `advanced_36_controls_bound_no_overlap` (36/36 bound, `0` overlap, `29` Float + `7` Choice,
    I–III cols `132/364/596/828`, `paintings=0`),
  - `astrolabe_live_telemetry_diff` (override `C# MINOR`, `H=0.24`, `w_key=0.82`, `damper=0.65`;
    live-vs-zero panel MAD `2.6962`, `7064` changed px; tab3-vs-tab4 panel MAD `21.52`),
  - `midi_cc_router_rt_safe_and_persist` (Channel 3 filter, Omni, Learn CC55→Hammer, learned route,
    map survives preset, `MIDI_CC_MAP` state roundtrip, `0` alloc in `processBlock` with 64-block CC stream),
  - `about_overlay_clean_no_duplicate` (clean strings, rects disjoint, close centred, about-vs-idle MAD `29.33`),
  - `advanced_hidpi_150_perf_smooth` (dpi `1.5×`, physical `1440×1080`: adv knob drag `0.060 ms`,
    dirty `0.01746 < 0.02`; astrolabe tick `0.506 ms`; drawer slide `1.180 ms` p95 `2.333 ms`, snapshot 1),
  - `gui_idle_timer_stops_with_drawer_open` (`idle_repaint_count_drawer_tab4=0`, timer stopped),
  - `no_low_resampling_zero_layers` (`low/medium/beginTransparencyLayer = 0/0/0` в `src/ui`),
  - `control_sheets_built` (`ui_5b2_advanced_tabs_review.png` `1920×2160`,
    `ui_5b2_about_and_hidpi_review.png` `1920×1440`),
  - `assets_le_6mib` (`3 008 187 B` = `2.8688 MiB`, 27 файлов),
  - `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`,
  - `dsp_rt_alloc_zero`, `dsp_null_test_bitexact` (`0.0`), `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`
    (`RTF 0.013173 @48k / 0.027720 @96k`), `dsp_knob_sweep_no_spike` (`RTF 0.014465`, `0` NaN/Inf, `0` alloc),
    `dsp_hibernation_ge_3x`, `dsp_dead_control_48_of_48`,
  - `windows_vst3_v060_build_deploy` (`9 921 002 B`, MD5 `a9e14abbc5b3bd8501e587ae5d6893b7`,
    Standalone `11 125 848 B`, `0` MinGW DLL, 3 экспорта, stripped, splash off, dest MD5 совпадает,
    per-user дубля нет).
- Регрессия `validate_iter_5b1.py`: **20/20 PASS**; `validate_iter_4b.py`: **19/19 PASS**;
  `validate_iter_5a.py`: **11/11 PASS**.

## 7. Текущая граница: что отсутствует в репозитории

- Медиа-витрина, `README.md`, `LICENSE`, `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico` и релиз
  `v1.0.0` отсутствуют — относятся к финальной Итерации `6`; `docs/SPEC.md` синхронизирован с `v0.6.0`.
