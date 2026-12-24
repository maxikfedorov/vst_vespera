# VESPERA — As-Is спецификация репозитория (v0.6.1, Итерация 5B2.5)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.6.1`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.6.1` — главная консоль `960×720` по калибровке `5A`/`5B1`/`5B1.6` + выдвижная шторка
  `ADVANCED` (`y=360..720`, `170 ms` slide, 5 вкладок, 36 контролов) в визуальном полише `5B2.5`
  по референсу: материальный обсидиан-графит, 50 px латунные ручки с воздухом, открытые
  Choice-слайдеры с вертикальной канавкой и бусиной, реконструированная `Chroma Astrolabe` без
  дублирующей плашки `KEY`, чистый 3-колоночный `MIDI CC LEARN MAP`, видимый нижний язычок
  `ADVANCED ▼`, `SpotlightOverlay`, RT-safe `MidiCcRouter` + MIDI Learn и чистая карточка `AboutOverlay`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`..`iter_5a/`.
- Отчёты: `iter_0/`..`iter_5a/`, `iter_5b1/`, `iter_5b1_5/`, `iter_5b1_6/`, `iter_5b2/`, `iter_5b2_5/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.6.1)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json` и
  `advanced_layout.json`: 5 вкладок, 36 контролов, геометрия `ChromaAstrolabe`/`MidiCcMap`,
  clean-about), `sprite_mip_cache.h/.cpp`, `preset_manager.h/.cpp`, `vespera_console_ui.h/.cpp`
  (`ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`, `TopConsoleBar`, `PedalControls`,
  `BottomConsoleBar`, `AboutOverlay`), `advanced_drawer.h/.cpp` (`AdvancedControlCell`,
  `AdvancedDrawer`, `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`, `formatAdvancedValue`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--knob-sweep-bench`), `vespera_ui_snapshot.cpp`
  (snapshot suite `5B2.5`, 5 открытых вкладок шторки, about, self-test контролов/MIDI, idle-аудит с
  открытой вкладкой IV, `--perf-bench` включая `hidpi_150` и `advanced_hidpi_150`, `--hidpi-parity-test`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b2.py`,
  `validate_iter_5b2_5.py`, `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (27 файлов, `3 007 765 B` = `2.8684 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`
  (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`), `knob_pedal.png`,
  `knob_console_brass.png`, `toggle_harmony_3pos.png`, `voicing_labels_highlight.png`,
  `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `layout.json`, `advanced_layout.json`
  (5 вкладок; I–III full-width `4×2` без картинок-заглушек, IV–V `3×2` + right panel `[598,410,336,270]`,
  36 контролов, `paintings: []`, clean-about `v0.6.1`), `presets_5a.json`.
- `docs/iterations/iter_5b2_5/plots/`: `ui_5b2_5_{idle,active,about}_960x720.png`,
  `ui_5b2_5_tab1..tab5_960x720.png`, `ui_5b2_5_scale_{85,150}.png`, `ui_5b2_5_snapshot.json`,
  `perf_5b2_5_raw.json`, `ui_5b2_5_advanced_tabs_review.png` (`1920×3600`),
  `ui_5b2_5_hidpi_detail_review.png` (`1920×1440`), `validation_iter_5b2_5.json`.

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
  (`v0.6.1`); `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`,
  `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.6.1` (`9 931 754 B`, MD5 `c7faf4b4a2c76eb1f31bdfc62ccebc4a`): `0` MinGW DLL,
  3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; Standalone `11 136 600 B`;
  системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубля нет.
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

## 5. UI главной консоли и шторки `ADVANCED` `v0.6.1` и CLI-контракт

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
  корпус — тёплый обсидиан-графит `#1C1815 → #13100E` с мягкой боковой виньеткой, скруглёнными верхними
  углами `r=8 px` и латунным контуром; полоса 5 равных вкладок (`192×38`, `y=360..398`) с латунными
  разделителями, активным фоном `#241F1A`, золотой линией `#D8AE5E` и контрастом неактивных `6.16:1`;
  между колонками — затухающие латунные линии, перед right panel — усиленная; нижняя рамка `y≈708`
  изгибается в трапецию `ADVANCED ▼` (`x=406..553`, `y=684..709`, hover-подсветка, `fromUTF8`).
- **36/36 контролов:** вкладки I–III — полноширинная сетка `4×2` (`x=132/364/596/828`, `rows=486/610`),
  IV–V — `3×2` (`x=116/297/478`) + right panel; 29 `Float`: латунный кноб `d=50 px` (`r=25`), контактная
  тень, 27 рисок шкалы (`r=29..33`, активный сектор honey), подпись `UISans-Bold 11.8` `#E6DAC6`
  (зазор до дуги `7 px`), значение `UISans 12.0` `#D8CBB4` (зазор `9 px`), double-click default,
  Shift/Ctrl fine drag, dirty-rect ячейки `0.02383 < 0.045`; 6 `Choice` — открытый вертикальный стек
  опций (`UISans 12.0`, активная `#E8C170`, неактивные `#968A79`, шаг `20 px`) без внешней коробки +
  утопленная латунная канавка `10 px` с золотой бусиной `d=8` (клик и вертикальный drag);
  `SYS_MIDI_CHANNEL` — утопленная капсула `◀ / ▶` с меню 17 опций.
- **`SpotlightOverlay`**: приглушает верхнюю консоль и подсвечивает релевантные ручки педали по вкладке
  (I `WARMTH,CHAMBER`; II `STRINGS,CHAMBER`; III `STRETCH,SHEEN,PEDAL`; IV `STRINGS,PEDAL`;
  V `CHAMBER,PEDAL`), синхронизирован со slide, не блокирует клики (`hitTest=false`).
- **`ChromaAstrolabe`** (вкладка IV, панель `[598,410,336,270]`): заголовок `CHROMA ASTROLABE`
  по центру верхней латунной линии; стеклянное поле `[616,426,300,204]` с радиальным градиентом
  `#2A2016 → #120E0B`, гравировкой и перекрестием; массивное латунное кольцо `R_outer=84`, `R_inner=66`
  с 60 рисками и 12 медальонами нот на `R=75` (`C..B`, 12 часов по часовой); центральный медальон
  `r=30` с `EBGaramond12-Bold 22` и `MINOR/MAJOR`; нижняя строка без коробок: `H 0.24` / `ENTROPY`
  (`[616,638,64,36]`), pill-шкала с ползунком / `KEY LOCK` (`[700,638,132,36]`), LED-линза / `DAMPER`
  (`[852,638,64,36]`); дублирующая плашка `KEY C# MINOR` удалена. Статический слой кэшируется в
  physical-DPI `staticCache_` (`ensureStaticCache`), живой слой (узлы, хорды, тональность, `H`, `w_key`,
  `damper_gate`) читает `copyHarmonyTelemetry()`; в покое repaint не выполняется (`idle_repaint_count=0`).
- **`MidiCcMapPanel`** (вкладка V, та же панель): заголовок `MIDI CC LEARN MAP` на верхней линии;
  таблица `[610,432,314,166]` с 3 колонками `CC` (`52 px`) / `PARAMETER` (`196 px`) / `VALUE` (`66 px`),
  строки `18 px` (до 8), зебра и золотое выделение; строка статуса/подсказки `[610,606,314,16]` над
  двумя сбалансированными латунными кнопками `Clear Selected` / `Clear All` (`[610,630,150,26]` /
  `[774,630,150,26]`, нижний отступ `24 px`).
- **Правый клик** на любом параметрическом контроле (6 ручек педали, `HARMONY`, `VOICING`, футсвичи,
  `MIX/OUT`, все 36 контролов шторки) открывает тёмное меню `MIDI Learn (CC)`, `Clear MIDI CC` (если
  назначен), `Reset to Default`.
- **`MidiCcRouter` (`src/processor/midi_cc_router.*`)**: `std::atomic<int8_t> ccToParam_[128]`,
  `learnTargetParam_`, `pendingLearnedCc_`, `std::atomic<float> pendingNorm_[48]`, `dirtyMask_`;
  `processBlock` фильтрует CC по `SYS_MIDI_CHANNEL` (`Omni`/1..16), захватывает Learn, пишет normalized
  `ccVal/127` и `triggerAsyncUpdate()` (`0` аллокаций/мьютексов/строк/`setValueNotifyingHost`);
  message thread применяет к APVTS; `MIDI_CC_MAP` хранится в состоянии инстанса и не затирается пресетами.
- **`AboutOverlay`**: музейная карточка `[230,150,500,420]` — `VESPERA`, `by FEDOROV`, латунная линия,
  описание, 2 спецификации, футер `v0.6.1 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`, кнопка `Close`
  (ровные отступы, без дублирования строк и дев-жаргона).
- `PresetManager`: `Init` + 14 заводских + `User`, `A/B`, `Undo/Redo`, `Mix-Lock`; `handleAsyncUpdate`
  не делает широких repaint во время drag; `Timer` 60 Гц останавливается в покое.
- `vespera_ui_snapshot`: `--out`, `--suite-dir`, `--prefix`, `--json`, `--hidpi-dir`, `--perf-bench`,
  `--hidpi-parity-test`; suite с префиксом `ui_5b2_5` пишет 5 вкладок, about, self-test
  `advanced_controls_selftest`, `midi_cc_router_selftest`, idle-аудит с шторкой и HiDPI `1.5×`
  снимки вкладок I/IV/V; `advanced_hidpi_150.drawer_slide_step_ms` измеряет только snapshot-шаги
  анимации (`timed_steps=10`, финальный живой кадр исключён).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset] [--param]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--dead-control-*`, `--feedback-stress-test`, `--triode-core`, `--ml-*`, `--strings-render`, `--aether-*`.

## 6. Валидация `validate_iter_5b2_5.py` и результаты

- `src/scripts/validate_iter_5b2_5.py` → `docs/iterations/iter_5b2_5/plots/validation_iter_5b2_5.json`:
  **23 PASS / 0 FAIL** (`all_pass=true`, версия `0.6.1`).
- Геометрические и визуальные гейты:
  - `bottom_collapse_handle_visible` — трапеция `ADVANCED ▼` видна на всех 5 вкладках: средняя яркость
    внутри `42.95` против фона `17.0` (`Δ=25.95`), `p99=202`, `353` px ярче 100, контраст `p95/фон=8.17`,
    центроид текста в пределах трапеции; нижняя граница ячеек контролов `< 682`, верх трапеции `684`.
  - `knob_scale_and_label_clearance` — 29 Float: диаметр `50 px`, зазор подпись→дуга `7 px`,
    дуга→значение `9 px`, `0` перекрытий ячеек/панели/выходов за `y<682`; высота вкладок `38 px`.
  - `choice_slider_style_verified` — 6 малых Choice: исходник без коробочного списка, вертикальная
    канавка + бусина; пиксельно бусина `≥140–222` lum и `≥6` ярких px в каждой, неактивная канавка `≤4–40` lum.
  - `astrolabe_geometry_no_collision_no_dup_key` — зазор заголовок→медальон `20 px` (до центра `29 px`),
    кольцо→телеметрия `30 px`, `key_rect` и дублирующая плашка отсутствуют, пустая полоса под кольцом
    `max lum=18`; live-vs-zero panel MAD `2.5992`, `6040` px; tab3-vs-tab4 MAD `21.7494`.
  - `midi_panel_clean_layout` — 3 колонки `52/196/66 px`, статус `bottom=622` над кнопками `top=630`,
    кнопки `bottom=656` при панели до `680` (отступ `24 px`), подсказка/кнопки видимо отрисованы.
  - `drawer_shell_material_and_tabs` — градиент корпуса `18.69 → 13.31` lum, контраст вкладок
    `6.16:1` (неактивные) / `13.21:1` (активные), 4 разделителя с шагом `192 px`, линии сетки
    `Δlum 12.49`, подписи всех 5 вкладок читаемы.
  - `about_overlay_clean_no_duplicate` — clean-строки `v0.6.1`, rects не пересекаются, `Close` по центру,
    about-vs-idle MAD `29.329`.
- Производительность и покой: `advanced_hidpi_150_perf_smooth` (dpi `1.5×`, физический `1440×1080`):
  drag ячейки `0.156 ms` (`p95 0.209`, `dirty_area_ratio=0.02383 < 0.045`), тик астролябии `0.382 ms`
  (`p95 0.404`), slide `0.043 ms` (`p95 0.074`, `timed_steps=10`, `snapshot_builds=1`);
  `gui_idle_timer_stops_with_drawer_open` (`idle_repaint_count_drawer_tab4=0`, таймер остановлен);
  `no_low_resampling_zero_layers` (`low/medium/beginTransparencyLayer = 0/0/0` в `src/ui`, high=9).
- Гигиена и ассеты: `assets_le_6mib` (`3 007 765 B` = `2.8684 MiB`, 27 файлов); `utf8_source_audit_zero`,
  `dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`, `control_sheets_built`
  (`ui_5b2_5_advanced_tabs_review.png` `1920×3600`, `ui_5b2_5_hidpi_detail_review.png` `1920×1440`).
- MIDI/DSP регрессия: `midi_cc_router_rt_safe_and_persist` (Channel 3 / Omni / Learn CC55→Hammer /
  preset survival / state roundtrip / `0` аллокаций в `processBlock` с потоком CC);
  `dsp_rt_alloc_zero` (`0` alloc, `0` non-finite); `dsp_null_test_bitexact` (`0.0`);
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` (25/25, `RTF 0.013595 @48k / 0.025391 @96k`);
  `dsp_knob_sweep_no_spike` (`RTF 0.014084`, `0` NaN/Inf, `0` alloc).
- Windows: `windows_vst3_v061_build_deploy` (`Vespera.vst3` `9 931 754 B`, MD5
  `c7faf4b4a2c76eb1f31bdfc62ccebc4a`, Standalone `11 136 600 B`, `0` MinGW DLL, 3 экспорта, stripped,
  splash off, dest MD5 совпадает, per-user дубля нет).
- Регрессия: `validate_iter_4b.py` **19/19 PASS**, `validate_iter_5a.py` **11/11 PASS**,
  `validate_iter_5b1.py` **20/20 PASS** (изолированный каталог `VESPERA_5B1_PLOTS`).

## 7. Текущая граница: что отсутствует в репозитории

- Медиа-витрина, `README.md`, `LICENSE`, NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`
  и релиз `v1.0.0` отсутствуют — относятся к финальной Итерации `6`; `docs/SPEC.md` синхронизирован
  с `v0.6.1`.
