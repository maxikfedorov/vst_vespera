# VESPERA — As-Is спецификация репозитория (v0.6.2, Итерация 5B2.6)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.6.2`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.6.2` — главная консоль `960×720` по калибровке `5A`/`5B1`/`5B1.6` + выдвижная шторка
  `ADVANCED` (`y=360..684`, `170 ms` slide, 5 вкладок, 36 контролов) в финальном UX-полише `5B2.6`:
  плоская латунная линия верха во всю ширину, родная нижняя полоса консоли с запечённой трапецией
  `ADVANCED`, мягкий луч-прожектор активной вкладки, крупные отцентрованные Choice-композиты
  (`13.2 px`, шаг `23 px`, канавка `12 px`, бусина `9.5 px`), исправленные стрелки `◀/▶` `MIDI CHANNEL`,
  заголовок `MIDI CC LEARN MAP` на верхней линии рамки с воздухом до шапки, мягкая радиальная
  подсветка закрытой кнопки `ADVANCED` без полигона, тултипы `Open/Close Advanced Panel` и плавное
  закрытие шторки кликом в пустую область консоли выше `y=360`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`..`iter_5a/`.
- Отчёты: `iter_0/`..`iter_5a/`, `iter_5b1/`, `iter_5b1_5/`, `iter_5b1_6/`, `iter_5b2/`, `iter_5b2_5/`,
  `iter_5b2_6/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.6.2)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json` и
  `advanced_layout.json`: 5 вкладок, 36 контролов, геометрия `ChromaAstrolabe`/`MidiCcMap`,
  `header_rect`, `advancedTextRect`, clean-about), `sprite_mip_cache.h/.cpp`, `preset_manager.h/.cpp`,
  `vespera_console_ui.h/.cpp` (`ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`,
  `TopConsoleBar` с `onEmptyClick`, `PedalControls`, `BottomConsoleBar` с состоянием
  `advancedPanelOpen_`, `AboutOverlay`), `advanced_drawer.h/.cpp` (`AdvancedControlCell`,
  `AdvancedDrawer`, `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`, `formatAdvancedValue`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--knob-sweep-bench`), `vespera_ui_snapshot.cpp`
  (snapshot suite `5B2.6`, 5 открытых вкладок, about, self-test контролов, `choice_geometry_selftest`,
  `midi_arrows_selftest`, `tooltip_selftest`, `click_outside_selftest`, `midi_cc_router_selftest`,
  idle-аудит с открытой вкладкой IV, `--perf-bench`, `--hidpi-parity-test`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b2_5.py`,
  `validate_iter_5b2_6.py`, `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (27 файлов, `3 007 855 B` = `2.8685 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`
  (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`), `knob_pedal.png`,
  `knob_console_brass.png`, `toggle_harmony_3pos.png`, `voicing_labels_highlight.png`,
  `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `layout.json`, `advanced_layout.json`
  (5 вкладок; I–III full-width `4×2`, IV–V `3×2` + right panel `[598,410,336,270]`, 36 контролов,
  `paintings: []`, MIDI `table_rect [610,432,314,170]` / `header_rect [610,439,314,16]`,
  clean-about `v0.6.2`), `presets_5a.json`.
- `docs/iterations/iter_5b2_6/plots/`: `ui_5b2_6_{idle,active,about}_960x720.png`,
  `ui_5b2_6_tab1..tab5_960x720.png`, `ui_5b2_6_scale_{85,150}.png`, `ui_5b2_6_snapshot.json`,
  `perf_5b2_6_raw.json`, `ui_5b2_6_polish_review.png` (`1920×2880`, 8 панелей),
  `validation_iter_5b2_6.json`.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`,
  `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone`
  (`v0.6.2`); `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`,
  `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.6.2` (`9 935 338 B`, MD5 `352632310f24f90dc1160c951c0ede73`): `0` MinGW DLL,
  3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; Standalone `11 139 672 B`;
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

## 5. UI главной консоли и шторки `ADVANCED` `v0.6.2` и CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize` (`816×612` .. `1440×1080`), без `setTransform`.
- Physical-DPI viewport-кэш `SpriteMipCache::prepareViewport(..., dpiScale)` + ленивый
  `ensureViewport` в `paint()`; `highResamplingQuality` везде (в `src/ui/` `0` low/medium resampling,
  `0` `beginTransparencyLayer`); консоль `console_plate.jpg` `2304×1728`, плиты `1536×1536`.
- Главная консоль: `ConsoleBackground`, `PedalFaceplate` (5 RGB-композитов + SSE2-кроссфейд),
  `LedSegmentMeter`, `TopConsoleBar` (`onEmptyClick`), `PedalControls` (6 ручек `d=56`, `HARMONY`
  55 ms crossfade, `VOICING`, 2 футсвича, 2 LED), `BottomConsoleBar` (`MIX/OUT` d=44, Mix-Lock 0.60,
  родная запечённая трапеция `ADVANCED`, мягкая радиальная подсветка слова при hover/press без
  полигона и обводки, тултипы `Open Advanced Panel` / `Close Advanced Panel`).
- **`AdvancedDrawer` (`src/ui/advanced_drawer.*`)**: `y=360..684`, `170 ms` smoothstep slide на
  physical-DPI snapshot (`buildSlideSnapshot` → `drawImageAt`, высота снимка `bottomCut-topY=324`),
  затем живые дочерние компоненты; корпус — тёплый обсидиан-графит `#1C1815 → #13100E` с боковой
  виньеткой; **верх** — ровная латунная линия `1.25 px` во всю ширину от `x=0` до `x=960` без
  скруглений и щелей; **низ** — шторка заканчивается на `y=684` (`layout_.advancedBBox.y`), ниже
  видна родная полоса `consolePlateScaled_` с запечённой скруглённой трапецией `ADVANCED`; при
  открытой шторке поверх неё рисуется только мягкий тёплый радиальный акцент вокруг
  `layout_.advancedTextRect` (`paintNativeTongueAccent`, без самодельного полигона).
- **`SpotlightOverlay`**: ровная мягкая вуаль на верхней зоне `y<360` (`black alpha 0.28→0.24`,
  без 48-px тёмной полосы-стыка), синхронизирована со slide, плюс деликатные светлые ореолы вокруг
  релевантных ручек педали по вкладке; `hitTest=false`.
- **Полоса 5 вкладок (`192×38`, `y=360..398`)**: 4 латунных разделителя; активная вкладка —
  эллиптический радиальный янтарно-золотой луч-прожектор, расходящийся вверх от тонкого золотого
  акцента у нижнего края (плавно затухающего к бокам), и текст `#F4E9D2` (`bold 12.3`, контраст
  `14.79:1`); неактивные — `#9E9280` (`bold 12.0`, `6.16:1`); между колонками — затухающие
  латунные линии, перед right panel — усиленная.
- **36/36 контролов:** вкладки I–III — `4×2` (`x=132/364/596/828`, `rows=486/610`), IV–V — `3×2`
  (`x=116/297/478`) + right panel; 29 `Float`: латунный кноб `d=50 px`, контактная тень, 27 рисок
  (`r=29..33`), подпись `bold 11.8` `#E6DAC6` (зазор до дуги `7 px`), значение `12.0` `#D8CBB4`
  (зазор `9 px`), dirty-rect `0.02383 < 0.045`.
- **6 малых `Choice`**: открытый вертикальный стек (`ui/bold 13.2 px`, шаг `23 px`, активная
  `#E8C170`, неактивные `#968A79`) + утопленная латунная канавка `12 px` с бусиной `d=9.5 px`;
  ширина блока вычисляется через `Font::getStringWidthFloat` по самой длинной опции:
  `totalW = maxLabelW + 10 + 12`, `blockLeft = center.x - totalW*0.5`, текст право-выровнен в
  `[blockLeft, blockLeft+maxLabelW]`, канавка на `blockLeft+maxLabelW+10` — центроид блока
  совпадает с `center.x` (`offset=0.0 px` для всех 6).
- **`SYS_MIDI_CHANNEL`**: утопленная капсула с меню 17 опций; стрелки исправлены: слева `◀`
  (вершина влево, вершины `(427.2,610),(434.8,604.4),(434.8,615.6)`), справа `▶` (вершина вправо,
  `(528.8,610),(521.2,604.4),(521.2,615.6)`).
- **`ChromaAstrolabe`** (IV): панель `[598,410,336,270]`, заголовок `CHROMA ASTROLABE` по центру
  верхней линии; стекло `[616,426,300,204]`, кольцо `R=84/Ri=66`, 60 рисок, 12 медальонов нот на
  `R=75`, hub `r=30`, нижняя телеметрия `ENTROPY`/`KEY LOCK`/`DAMPER` без дубля `KEY`; зазоры
  `20 px` до медальона и `30 px` до телеметрии; physical-DPI `staticCache_` + живой слой; в покое
  `idle_repaint_count=0`.
- **`MidiCcMapPanel`** (V): заголовок `MIDI CC LEARN MAP` на верхней линии тем же `drawPanelTitle`
  (`bold 12.5`, `#DEC38B`); `title_rect [650,400,232,20]`, `header_rect [610,439,314,16]` —
  зазор `19 px` по layout и `30 px` между глифами; 3 колонки `CC 52 / PARAMETER 196 / VALUE 66 px`,
  `table_rect [610,432,314,170]`, строки `18 px` от `y=458`, зебра и золотое выделение; статус
  `[610,606,314,16]` над кнопками `[610,630,150,26]` / `[774,630,150,26]` (нижний отступ `24 px`).
- **Правый клик** на параметрических контролах: `MIDI Learn (CC)` / `Clear MIDI CC` / `Reset to Default`.
- **`MidiCcRouter`**: atomic `ccToParam_[128]`, `learnTargetParam_`, `pendingLearnedCc_`,
  `pendingNorm_[48]`, `dirtyMask_`; фильтр `SYS_MIDI_CHANNEL`, Learn, AsyncUpdater на message thread;
  `0` аллокаций/мьютексов/строк/`setValueNotifyingHost` в `processBlock`; `MIDI_CC_MAP` в состоянии
  инстанса, пресетами не затирается.
- **Закрытие кликом в пустоту:** `TopConsoleBar::mouseDown` при промахе по `FEDOROV`, капсуле,
  `Save/Undo/Redo/Gear`, `A/B` вызывает `onEmptyClick`; редактор при открытой шторке вызывает
  `advancedDrawer_.close()` (плавно). Клики по ручкам/футсвичам перехватывает `PedalControls`, поэтому
  `WARMTH` и остальные контролы работают штатно и шторку не закрывают.
- **`AboutOverlay`**: карточка `[230,150,500,420]`, clean-строки, футер
  `v0.6.2 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`, кнопка `Close`.
- `PresetManager`: `Init` + 14 заводских + `User`, `A/B`, `Undo/Redo`, `Mix-Lock`; `Timer` 60 Гц
  останавливается в покое.
- `vespera_ui_snapshot`: префикс `ui_5b2_6`; кроме прежних полей пишет `choice_geometry_selftest`
  (6 Choice: `max_label_w`, `gap`, `groove_w`, `total_w`, `block_left`, `centroid_offset_px`,
  `font_px`, `row_height`, `bead_diameter`), `midi_arrows_selftest` (вершины треугольников),
  `tooltip_selftest`, `click_outside_selftest`; `advanced_hidpi_150` измеряет только snapshot-шаги
  slide (`timed_steps=10`).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset] [--param]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--dead-control-*`, `--feedback-stress-test`, `--triode-core`, `--ml-*`, `--strings-render`, `--aether-*`.

## 6. Валидация `validate_iter_5b2_6.py` и результаты

- `src/scripts/validate_iter_5b2_6.py` → `docs/iterations/iter_5b2_6/plots/validation_iter_5b2_6.json`:
  **27 PASS / 0 FAIL** (`all_pass=true`, версия `0.6.2`).
- Точечные проверки 7 пунктов живого осмотра:
  - `no_dev_jargon_in_tooltips` — `tooltip_selftest`: `Open Advanced Panel` / `Close Advanced Panel`;
    `0` строковых литералов с `iteration`/`5B` в `src/ui` и `src/processor`.
  - `closed_advanced_button_soft_glow` — в `BottomConsoleBar::paint` удалены `advancedPoly`/`strokePath`/
    `fillPath`, используется радиальный `ColourGradient` вокруг `advancedTextRect` (центр `480.5,700.5`).
  - `drawer_top_flat_no_dark_band` — строка `y=360` во всех 5 вкладках: `min lum=151`, `max=152`,
    разброс `1.0` (нет угловых щелей); коэффициент вуали над шторкой `0.750–0.758`, максимальный
    шаг между строками `0.0064` (нет 48-px тёмной полосы).
  - `bottom_native_trapezoid_flush` — `paintChrome` без `advancedPoly`/`707.5f`/`tongue`; срез на
    `y=684`; вне акцента нижняя полоса всех 5 вкладок побитово совпадает с idle (`MAD=0.0`,
    `max=0.0`); акцент мягкий (`MAD=10.154`, `max=45`, тёплый сдвиг `R-B=+8.688`).
  - `choice_composite_centered_and_scaled` — 6/6 Choice: шрифт `13.2`, шаг `23.0`, канавка `12.0`,
    бусина `9.5`, `max_centroid_offset_px=0.0`; пиксельно бусина `max lum=224`.
  - `midi_channel_arrows_direction_ok` — вершины: левая `(427.2,610)` левее базы `434.8`; правая
    `(528.8,610)` правее базы `521.2`; пиксельно `left center_min=428 < top_min=433`,
    `right center_max=527 > top_max=522`.
  - `midi_panel_title_clearance_ge_12px` — `title_rect bottom=420`, `header_rect top=439`
    (`gap=19 px`), глифы заголовка `406..413`, глифы шапки `444..449` (`pixel gap=30 px`);
    `Chroma Astrolabe` и `MIDI CC LEARN MAP` имеют одинаковый `y=400,h=20`, центрированы в панели.
  - `tab_spotlight_glow_upward` — для всех 5 вкладок дельта к неактивной: верх центра `+7.30`,
    низ центра `+69.11` (отношение `9.5×`), бок `60 px`: верх `+2.63`, низ `+23.66`; текст
    `#F4E9D2`, контраст `14.79:1`.
  - `click_outside_empty_closes_drawer` — self-test: клик `(480,340)` попадает в `topBar` и
    закрывает шторку; клик по центру `WARMTH (277.8,232.9)` попадает в `pedalControls` и оставляет
    шторку открытой.
- Прочие гейты: `ui_snapshots_5b2_6_suite`, `knob_geometry_and_astrolabe_preserved` (`d=50`,
  зазоры `7/9 px`, `0` перекрытий; Astrolabe `20/30 px`, live MAD `2.5992`, `6040` px),
  `midi_cc_router_rt_safe_and_persist`, `about_overlay_clean_no_duplicate` (`v0.6.2`, MAD `29.33`),
  `advanced_hidpi_150_perf_smooth` (`dpi=1.5×`: drag `0.160 ms`/dirty `0.02383`, astrolabe `0.397 ms`,
  slide `0.104 ms`, `p95 0.143`, `timed_steps=10`, snapshot 1), `gui_idle_timer_stops_with_drawer_open`
  (`idle_repaint_count_drawer_tab4=0`), `no_low_resampling_zero_layers` (`0/0/0`, high=9),
  `control_sheets_built` (`ui_5b2_6_polish_review.png` `1920×2880`, `1 256 648 B`, 8 панелей),
  `assets_le_6mib` (`3 007 855 B` = `2.8685 MiB`, 27 файлов), `utf8_source_audit_zero`,
  `dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`.
- DSP-регрессия: `dsp_rt_alloc_zero` (`0` alloc, `0` non-finite), `dsp_null_test_bitexact` (`0.0`),
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` (25/25, `RTF 0.013223 @48k / 0.024745 @96k`),
  `dsp_knob_sweep_no_spike` (`RTF 0.014235`, `0` NaN/Inf, `0` alloc).
- Windows: `windows_vst3_v062_build_deploy` (`Vespera.vst3` `9 935 338 B`, MD5
  `352632310f24f90dc1160c951c0ede73`, Standalone `11 139 672 B`, `0` MinGW DLL, 3 экспорта, stripped,
  splash off, dest MD5 совпадает, per-user дубля нет).

## 7. Текущая граница: что отсутствует в репозитории

- Медиа-витрина, `README.md`, `LICENSE`, NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`
  и релиз `v1.0.0` отсутствуют — относятся к финальной Итерации `6`; `docs/SPEC.md` синхронизирован
  с `v0.6.2`.
