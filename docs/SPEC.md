# VESPERA — As-Is спецификация репозитория (v0.6.3, Итерация 5B2.7)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.6.3`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.6.3` — главная консоль `960×720` по калибровке `5A`/`5B1`/`5B1.6` + выдвижная шторка
  `ADVANCED` (`y=360..720` на всю высоту окна, `170 ms` slide, 5 вкладок, 36 контролов) в точечном
  фиксе `5B2.7`: полное покрытие окна до `y=720` с встроенным векторным шевроном сворачивания
  `── ∨ ──` (`x=380..580, y=684..720`), отсутствие шлейфа при закрытии/открытии (родительский
  `PluginEditor` инвалидирует всё окно на каждом шаге slide), плоская латунная линия верха во всю
  ширину, полный луч-прожектор активной вкладки, отцентрованные Choice-композиты (`13.2 px`,
  шаг `23 px`, канавка `12 px`, бусина `9.5 px`), стрелки `◀/▶` `MIDI CHANNEL`, необрезанные
  заголовки `CHROMA ASTROLABE` / `MIDI CC LEARN MAP` (`title_rect y=410..428`, `right_panel y=420..684`,
  `staticCache_` с `y=406`), мягкая радиальная подсветка закрытой кнопки `ADVANCED`, тултипы
  `Open/Close Advanced Panel` и закрытие кликом в пустую область консоли выше `y=360`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`..`iter_5a/`.
- Отчёты: `iter_0/`..`iter_5a/`, `iter_5b1/`, `iter_5b1_5/`, `iter_5b1_6/`, `iter_5b2/`, `iter_5b2_5/`,
  `iter_5b2_6/`, `iter_5b2_7/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.6.3)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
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
  (snapshot suite `5B2.7`, 5 открытых вкладок, about, self-test контролов, `choice_geometry_selftest`,
  `midi_arrows_selftest`, `tooltip_selftest`, `click_outside_selftest`, `collapse_chevron_selftest`,
  `panel_geometry_selftest`, `slide_close_ghosting_selftest`, `midi_cc_router_selftest`,
  idle-аудит с открытой вкладкой IV, `--perf-bench`, `--hidpi-parity-test`,
  `--slide-close-ghosting-test`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b2_6.py`,
  `validate_iter_5b2_7.py`, `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (27 файлов, `3 007 855 B` = `2.8685 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`
  (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`), `knob_pedal.png`,
  `knob_console_brass.png`, `toggle_harmony_3pos.png`, `voicing_labels_highlight.png`,
  `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `layout.json`, `advanced_layout.json`
  (5 вкладок; I–III full-width `4×2`, IV–V `3×2` + right panel `[598,420,336,264]`, 36 контролов,
  `paintings: []`, `title_rect` обоих заголовков `y=410,h=18`, MIDI `table_rect [610,446,314,168]` /
  `header_rect [610,446,314,16]`, clean-about `v0.6.3`), `presets_5a.json`.
- `docs/iterations/iter_5b2_7/plots/`: `ui_5b2_7_{idle,active,about}_960x720.png`,
  `ui_5b2_7_tab1..tab5_960x720.png`, `ui_5b2_7_scale_{85,150}.png`, `ui_5b2_7_mid_close_0p5.png`,
  `ui_5b2_7_snapshot.json`, `perf_5b2_7_raw.json`, `ui_5b2_7_fix_review.png` (`1920×2880`, 8 панелей),
  `validation_iter_5b2_7.json`.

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
  (`v0.6.3`); `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`,
  `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.6.3` (`9 937 898 B`, MD5 `f58624c02485394a0a331ec07ddaad5c`): `0` MinGW DLL,
  3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; Standalone `11 141 720 B`;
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

## 5. UI главной консоли и шторки `ADVANCED` `v0.6.3` и CLI-контракт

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
- **`AdvancedDrawer` (`src/ui/advanced_drawer.*`)**: `y=360..720` на всю высоту окна, `170 ms`
  smoothstep slide на physical-DPI snapshot (`buildSlideSnapshot` → `drawImageAt`, снимок `960×720`
  полной высоты), затем живые дочерние компоненты; корпус — тёплый обсидиан-графит
  `#1C1815 → #13100E` с боковой виньеткой; **верх** — ровная латунная линия `1.25 px` во всю ширину
  от `x=0` до `x=960`; **низ** — плотно закрывает окно до `y=720` (родная трапеция не видна);
  встроенная кнопка сворачивания `── ∨ ──` (`collision x=380..580, y=684..720`): две затухающие
  латунные линии по бокам (`x=420..462` / `498..540`) и векторный шеврон `∨` (`juce::Path`,
  `strokeWidth 1.6 px`, rounded caps, `14×6 px`, центр `480,702`), hover — мягкое золотое свечение
  `#F2C46D` вокруг шеврона без рамок и transparency layers, тултип `Close Advanced Panel`.
  `AdvancedDrawer` хранит `prevSlideTopPx_`/`lastSlideTopPx`; на каждом шаге slide и на финальном
  кадре `PluginEditor` вызывает `repaint()` всего окна (запись в `lastSlideDirtyRects_`), что
  исключает шлейф на Windows GDI; таймер останавливается и шторка скрывается при `progress==0.0`.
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
- **`ChromaAstrolabe`** (IV): панель `[598,420,336,264]`, общий заголовок `CHROMA ASTROLABE`
  `title_rect [646,410,240,18]` по центру верхней линии; `staticCache_` расширен вверх до `y=406`
  (`cacheCanvasRect = rightPanelRect ∪ astroTitleRect.expanded(4)`) с фоном-градиентом шторки,
  поэтому заголовок не обрезается; стекло `[616,434,300,192]`, кольцо `R=80/Ri=63`, 60 рисок,
  12 медальонов нот на `R=71.4`, hub `r=28.5`, нижняя телеметрия `ENTROPY`/`KEY LOCK`/`DAMPER` в
  `y=636..676` без дубля `KEY`; зазоры `22 px` от заголовка до кольца и `26 px` до телеметрии;
  пиксельные глифы заголовка `y=415..422` (высота `8 px`), чистый воздух `y=400..409` (`max lum 24`);
  physical-DPI `staticCache_` + живой слой; в покое `idle_repaint_count=0`.
- **`MidiCcMapPanel`** (V): заголовок `MIDI CC LEARN MAP` тем же `drawPanelTitle`
  (`bold 12.5`, `#DEC38B`); `title_rect [650,410,232,18]`, глифы `y=415..422` (высота `8 px`,
  совпадает с Astrolabe), зазор от линии вкладок `y=398` — `17 px`; `header_rect [610,446,314,16]`
  (шапка `CC/PARAMETER/VALUE`, глифы `y=451..456`, зазор от заголовка `18 px` по layout и `28 px`
  между глифами); 3 колонки `CC 52 / PARAMETER 196 / VALUE 66 px`, `table_rect [610,446,314,168]`,
  строки `18 px` от `y=465`, зебра и золотое выделение; статус `[610,616,314,16]` над кнопками
  `[610,644,150,26]` / `[774,644,150,26]` внутри рамки до `y=684`.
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
  `v0.6.3 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`, кнопка `Close`.
- `PresetManager`: `Init` + 14 заводских + `User`, `A/B`, `Undo/Redo`, `Mix-Lock`; `Timer` 60 Гц
  останавливается в покое.
- `vespera_ui_snapshot`: префикс `ui_5b2_7`; пишет `choice_geometry_selftest`, `midi_arrows_selftest`,
  `tooltip_selftest`, `click_outside_selftest`, `collapse_chevron_selftest` (hit-rect, hover, тултип,
  клик по центру и краю), `panel_geometry_selftest` (панель `y=420`, `title_rect y=410..428`,
  `cache_rect y=406`, зазоры `22/18 px`), `slide_close_ghosting_selftest` (постоянный буфер кадра,
  шаги `0.85/0.65/0.45/0.25/0.0`, попиксельная сверка с полным рендером), `mid_close_0p5.png`;
  `--slide-close-ghosting-test` запускает тот же тест отдельно; `advanced_hidpi_150` измеряет только
  snapshot-шаги slide (`timed_steps=10`).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset] [--param]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--dead-control-*`, `--feedback-stress-test`, `--triode-core`, `--ml-*`, `--strings-render`, `--aether-*`.

## 6. Валидация `validate_iter_5b2_7.py` и результаты

- `src/scripts/validate_iter_5b2_7.py` → `docs/iterations/iter_5b2_7/plots/validation_iter_5b2_7.json`:
  **28 PASS / 0 FAIL** (`all_pass=true`, версия `0.6.3`).
- Точечные гейты 3 фиксов:
  - `slide_close_no_ghosting_exact` — `--slide-close-ghosting-test` в постоянном буфере кадра
    (эмуляция Windows GDI) на шагах `progress 0.85/0.65/0.45/0.25/0.0`: `dirty_rects=1` полный
    экран, `max_abs_diff=0.0`, `mean_abs_diff=0.0` на каждом шаге; `prev_top/top` двигаются
    `360 → 381.87 → 461.43 → 566.91 → 663.75 → 720.0`; финальный таймер остановлен, шторка скрыта.
  - `drawer_full_bottom_720_and_chevron` — все 5 вкладок закрывают окно до `y=720`:
    `bottom_row_max_lum=17`, вне шеврона `max_lum=17`, `MAD` к idle в нижней полосе `15.665`;
    зона родной трапеции вне compact-хэндла `max_lum=17`; шеврон `∨` — 2 верхних сегмента
    `[472..473]` и `[486..487]`, нижний апекс `[479..480]`, `16×8 px`; боковые линии затухают
    (`left 71/28`, `right 72/29`, симметрия `<=8`); `collapse_chevron_selftest` OK (hover, тултип
    `Close Advanced Panel`, клики по центру и краю закрывают шторку).
  - `panel_titles_unclipped_and_clear` — для tab4/tab5: чистая полоса `y=400..409` `max_lum=24`;
    глифы `y=415..422` высотой `8 px` непрерывны и одинаковы (`diff=0`); зазор от линии вкладок
    `y=398` — `17 px`; строка над глифами `23`, под глифами `53`; заголовок внутри `title_rect`;
    `astro_cache_rect [598,406,336,278]`; зазор до кольца компаса `22 px`, до шапки MIDI `18 px`
    по layout и `28 px` по глифам (`header_glyph_rows 451..456`); `panel_geometry_selftest` OK.
- Сохранённые гейты `5B2.6`: `choice_composite_centered_and_scaled` (`max_centroid_offset=0.0`,
  `13.2/23/12/9.5`), `midi_channel_arrows_direction_ok` (`◀/▶` вершины и пиксели),
  `tab_spotlight_glow_upward` (`+7.30/+69.11`, `9.5×`), `click_outside_empty_closes_drawer`,
  `knob_geometry_and_astrolabe_preserved` (`d=50`, зазоры `7/9 px`; Astrolabe `22.1/26.0 px`,
  live MAD `2.5992`), `midi_cc_router_rt_safe_and_persist`, `about_overlay_clean_no_duplicate`
  (`v0.6.3`, MAD `29.33`), `advanced_hidpi_150_perf_smooth` (`dpi=1.5×`: drag `0.153 ms`/dirty
  `0.02383`, astrolabe `0.377 ms`, slide `0.053 ms`, `p95 0.091`, `timed_steps=10`, snapshot 1),
  `gui_idle_timer_stops_with_drawer_open` (`idle_repaint_count_drawer_tab4=0`),
  `no_low_resampling_zero_layers` (`0/0/0`, high=9), `utf8_source_audit_zero`, `dsp_isolation_no_juce`,
  `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`, `assets_le_6mib` (`3 007 855 B` = `2.8685 MiB`,
  27 файлов), `control_sheets_built` (`ui_5b2_7_fix_review.png` `1920×2880`, `1 441 092 B`, 8 панелей).
- DSP-регрессия: `dsp_rt_alloc_zero` (`0` alloc, `0` non-finite), `dsp_null_test_bitexact` (`0.0`),
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` (25/25, `RTF 0.014164 @48k / 0.026228 @96k`),
  `dsp_knob_sweep_no_spike` (`RTF 0.014684`, `0` NaN/Inf, `0` alloc).
- Windows: `windows_vst3_v063_build_deploy` (`Vespera.vst3` `9 937 898 B`, MD5
  `f58624c02485394a0a331ec07ddaad5c`, Standalone `11 141 720 B`, `0` MinGW DLL, 3 экспорта,
  stripped, splash off, dest MD5 совпадает, per-user дубля нет).
- Регрессии: `validate_iter_5b1.py` — 20/20 PASS, `validate_iter_4b.py` — 19/19 PASS,
  `validate_iter_5a.py` — 11/11 PASS.

## 7. Текущая граница: что отсутствует в репозитории

- Медиа-витрина, `README.md`, `LICENSE`, NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`
  и релиз `v1.0.0` отсутствуют — относятся к финальной Итерации `6`; `docs/SPEC.md` синхронизирован
  с `v0.6.3`.
