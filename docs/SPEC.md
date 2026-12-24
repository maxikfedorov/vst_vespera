# VESPERA — As-Is спецификация репозитория (v0.5.0, Итерация 5B1)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.5.0`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v0.5.0` — главная интегрированная консоль `960×720` по калибровке `5A` с ROI-фиксом `5B1`;
  выдвижная шторка `ADVANCED` (5 вкладок, 36 контролов, `Chroma Astrolabe`, `MIDI CC Learn Map`)
  в этой итерации отсутствует и запланирована на `5B2`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`,
  `docs/RESEARCH_ACOUSTIC.md`, RFC итераций `iter_1a/`, `iter_2a/`, `iter_3a/`, `iter_4a/`, `iter_5a/`.
- Отчёты: `iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/`, `iter_2a3/`, `iter_2b/`,
  `iter_3a/`, `iter_3b/`, `iter_4a/`, `iter_4b/`, `iter_5a/`, `iter_5b1/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.5.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json`/`advanced_layout.json`),
  `sprite_mip_cache.h/.cpp` (синхронный кэш 20 изображений из BinaryData), `preset_manager.h/.cpp`
  (15 заводских + `User`, A/B, Undo/Redo, Mix-Lock), `vespera_console_ui.h/.cpp`
  (`ConsoleBackground`, `PedalFaceplate`, `LedSegmentMeter`, `TopConsoleBar`, `PedalControls`,
  `BottomConsoleBar`, `AboutOverlay`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp` (3 состояния 5B1, тест
  масштабов `85/150%`, idle-timer аудит, self-test пресетов/A-B/Undo-Redo/Mix-Lock/User/состояния).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b1.py`,
  `calibrate_ui_5a.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`, `render_max_audition_2a2.py`.
- `assets/` (27 файлов, `2 213 753 B` = `2.1112 MiB` при бюджете `6.0 MiB`): 4 TTF, `console_plate.jpg`,
  5 плит `pedal_plate_{1_v1,2_glow,3_glow_v2,4_glow_v3,5_glow_v4}.jpg`, `pedal_alpha_mask.png`,
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png` (3 aligned frames `256×256`),
  `voicing_labels_highlight.png` (3 frames `160×48`), `switch_ab_2pos.png`,
  `fs_button.png`, `icon_{undo,redo,save,gear,mixlock,lock_closed,lock_open}.png`, `layout.json`,
  `advanced_layout.json`, `presets_5a.json`.
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`, `docs/runbooks/*`;
  `build_linux/`, `build_win/`, `data/iter_*` — gitignored.
- `docs/iterations/iter_5b1/plots/`: `ui_5b1_idle_960x720.png`, `ui_5b1_active_960x720.png`,
  `ui_5b1_about_960x720.png`, `ui_5b1_scale_85.png`, `ui_5b1_scale_150.png`,
  `ui_5b1_review_sheet.png`, `ui_5b1_snapshot.json`, `validation_iter_5b1.json`.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone` (`v0.5.0`);
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Windows VST3 `v0.5.0` (`8 995 306 B`, MD5 `d1f976556e6b7075ada1f4cf80b2bcdb`): `0` MinGW DLL,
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
  `inputPeakLdb/inputPeakRdb/outputPeakLdb/outputPeakRdb`, `EngineDiagnostics`, `HarmonyTelemetry`
  double-buffer (для UI-метров, LED, педали и будущей астролябии).
- `WarmthStage`: Hammer Felt, 2× HIIR<8> SSE2 + Class-A triode ADAA1, Opto-Sustain T4B Pre/Post.
- `ChamberStage`: 8 низких мод `2× __m128` TPT/ZDF SVF, voicing formant tilt, controlled semi-hollow
  feedback, mono excitation, Side HPF/Sub-anchor LR4+LR4; `CORE_CHAMBER=0` — no-op.
- `StringsStage`: 24 волновода `C2..B3` `6× __m128`, Thiran+dispersion, Bark-маска, режимы
  Piano/Cello/Drone, `CORE_STRINGS=0` — строгий нулевой выход.
- `HarmonyBrain`: VQT-фронтенд 48 резонаторов, `VesperaHarmNet` (9 222 `float32`), Temperley HMM,
  `RAW/ADAPT/LOCK`, chord-change/damper-огибающая; `g_str[12]`, `p_chg`, `damper_gate`.
- `AetherStage`: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice, N=16 FWHT FDN
  (`max|H_loop|<=0.9997`), CFWR-ADAA1, Smart Piano Damper, Freeze, ортогональный стерео-выход,
  Mid-anchor Side HPF 220 Гц, `CORE_PEDAL=0` — побитовый `0.0` wet.

## 5. UI главной консоли `v0.5.0` (Итерация 5B1) и CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize` (`816×612` .. `1440×1080`), без `setTransform`.
- `ConsoleBackground`: `console_plate.jpg` (`hall_blend=0.0`, запечённая рамка капсулы пресета сохранена
  на картинке; программные рамки/фоны в UI не рисуются), матовый графит; запечённые `FEDOROV`, `A`, `B`,
  `IN`, `OUT`, деления `+6..-48`, `MIX`, `OUT`, `ADVANCED` и подписи педали не перерисовываются.
- ROI-фикс и polish `layout.json`: `Undo/Redo` в левой колонке под `FEDOROV` (`91.0,106.0` / `126.0,105.5`,
  глифы TENEBRA/APHELION, antique brass, bbox `26×19.09`, ассет `128×94` — исходная пропорция
  `171×125` сохранена без сплющивания), `A/B` между запечёнными `A` и `B` (`108.5,135.5`, `draw_size_canvas=42`,
  исходный тёмный цвет), `Save` справа от капсулы (`667.0,64.5`, `21×21`, векторный high-res),
  `Settings Gear` справа вверху (`850.5,64.0`, `26×26`, векторный `256×256`), `Mix-Lock` справа от `MIX`
  (`147.5,661.0`, bbox `20×20`, opacity `0.60` (прозрачность 40%), centred-блит с нативным аспектом TENEBRA `84×91`/`91×111`);
  стрелки капсулы `◀` влево / `▶` вправо; 6 ручек педали `d=56`; `HARMONY` — 3 выровненных кадра
  `256×256` (общий hinge `(128,128)`, nut alignment error `1.0 px`) с латунно-медовым оттенком,
  draw rect `103×103` вокруг центра рычага.
- `PedalFaceplate`: плавный 5-ступенчатый кроссфейд плит `v1 → glow → glow_v2 → glow_v3 → glow_v4`
  по сглаженной энергии аудио и `CHAMBER/STRINGS/AETHER`; при `Reactive Artwork = off` — статичный `v1`;
  процедурные струны/полигоны эф не рисуются (используются плиты с золотыми струнами).
- `PedalControls`: 6 ручек (`knob_pedal.png`, `d=56`, `-135°..+135°`, double-click default, Shift/Ctrl fine),
  компактный value-only readout без повторения имени параметра; `HARMONY` — 3 полных кадра `256×256`
  с фиксированным центром, `55 ms` crossfade `RAW↔LOCK` через `ADAPT`, snap для соседних позиций,
  клик по верхней/средней/нижней трети выбирает позицию, клик по активной зоне циклит, double-click
  сбрасывает на `ADAPT`; без hover/drag-подложки и тултипа; `VOICING` по углам
  `PIANO -38.559° / CELLO +2.930° / ORGAN +43.072°` с подсветкой активного слова
  (`voicing_labels_highlight.png`, точные маски запечённых глифов `PIANO/CELLO/ORGAN`, honey/ivory glow);
  2 футсвича `fs_button.png` (press `0.955`, `dy +1.1 px`, `0.84`), 2 процедурных LED (`CHAMBER` янтарь,
  `AETHER` шампань).
- `LedSegmentMeter`: `IN/OUT` стерео, 52 сегмента на канал, `dB→y` по 6 делениям, attack 4 мс /
  decay 120 мс, peak-hold 1.2 с, градиент янтарь→шампань, unlit `#231E18`; питание от lock-free пиков.
- `TopConsoleBar`: селектор пресета без программных рамок/фонов/обводок (рамка остаётся запечённой на
  `console_plate.jpg`) — только имя (шрифт `14.5 px`, воздух до стрелок/краёв) + маркер `*` и стрелки
  `◀/▶`; иконки `Save` (векторный `256×256` из 1024 px supersampling), `Undo/Redo` (dimmed), `Gear`
  (векторный `256×256`), `A/B` (`switch_ab_2pos.png`, `42 px`, без hover-подложки), клик `FEDOROV` →
  `AboutOverlay`. Тултипы оформлены тёмным `obsidian` с латунной рамкой (`VesperaLookAndFeel::drawTooltip`).
- `BottomConsoleBar`: `MIX`/`OUT` латунные ручки d=44 в гнёздах d=53 без лишних колец/обводок,
  компактный value-only readout; `Mix-Lock` (closed/open, `20×20`), кликабельный язычок `ADVANCED`
  с тултипом/подсветкой (шторка не раскрывается).
- `PresetManager`: `Init` + 14 заводских из `presets_5a.json` + `User` в `AppData/Vespera/Presets`;
  выпадающее меню, `A/B` слоты всех 48 параметров, `Undo/Redo` через `UndoManager`, `Mix-Lock`
  сохраняет `SYS_MIX` при смене пресетов.
- `AboutOverlay`: панель `[230,150,500,420]`, `VESPERA by FEDOROV`, версия `v0.5.0`, target `v1.0.0`,
  GPLv3, технологии; закрытие по клику/ESC, блокирует ввод под собой.
- Энергобюджет: один `juce::Timer` 60 Гц; при тишине/покое таймер останавливается (`0` repaint),
  пробуждается через `AsyncUpdater` от аудио или взаимодействия мышью. Сохраняются `uiScale`,
  `tooltips`, `reactiveArtwork`, `mixLocked`, `A/B` слоты, имя пресета и `*`.
- `vespera_ui_snapshot`: `--out <png>` (idle `960×720` + JSON), `--suite-dir <dir> --prefix ui_5b1`
  (3 состояния + scale 85/150 + idle-аудит + self-test пресетов/A-B/Undo/Mix-Lock/User/состояния).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset P1..P6,P8,P10,P11,P12] [--param ID=VAL]`,
  `--null-test`, `--silence-test`, `--rt-alloc-test`, `--multi-sr-test`, `--hibernation-test`,
  `--limiter-test`, `--dead-control-2b/3b/4b/all`, `--feedback-stress-test`, `--triode-core`,
  `--ml-dump`, `--ml-parity-dump`, `--strings-render`, `--aether-ir`, `--aether-wet`,
  `--aether-cfwr-core`, `--aether-stress`, `--aether-smart-damper`.

## 6. Валидация `validate_iter_5b1.py` и результаты

- `src/scripts/validate_iter_5b1.py` → `docs/iterations/iter_5b1/plots/validation_iter_5b1.json`:
  **20 PASS / 0 FAIL**: `assets_le_6mib` (`2.1112 MiB`), `layout_roi_fixed` (ошибки ROI `<=3.54 px`, пропорции Undo/Redo `1.3617` vs `1.368`, рамка капсулы на месте, выравнивание кадров `HARMONY` `x_center 128.0/128.5/128.5`, подсветка `VOICING` `PIANO 129.5` vs `CELLO 91.3 / ORGAN 91.3`, value-only readout, тёмные тултипы, удалённые hover-подложки),
  `no_duplicate_baked_text_audit`, `ui_snapshots_3_states_nonblank` (`idle/active/about`, diff
  `0.0148 / 0.1184`, метры `32.3 → 82.2`), `ui_scale_85_150_fixed` (`816×612`/`1440×1080`,
  `resizable=false`), `gui_idle_timer_stops_audit` (`idle_repaint_count=0`), `presets_15_user_ab_undo_redo_mixlock`,
  `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`,
  `dsp_rt_alloc_zero`, `dsp_null_test_bitexact`, `dsp_silence_sweep_lt_minus120`,
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` (CPU `0.013650 @48k` / `0.025703 @96k`), `dsp_hibernation_ge_3x`,
  `dsp_dead_control_48_of_48`, `registry_48_frozen`, `windows_vst3_v050_build_deploy`, `review_sheet_built`.
- Регрессия `validate_iter_4b.py`: **19 PASS / 0 FAIL** (включая 3B 37/37, CPU `0.014462 @48k` /
  `0.027363 @96k`, Windows build/deploy, 9 audition WAV).
- `docs/iterations/iter_5b1/plots/ui_5b1_review_sheet.png` (`1920×1440`): 2×2 `idle`, `active`, `about`
  и 2× зумы верхних/нижних консольных контролов (перерендер после polish).

## 7. Текущая граница: что отсутствует в репозитории

- Выдвижная шторка `ADVANCED` (`y=360..720`, 5 вкладок, 36 контролов, `SpotlightOverlay`,
  `ChromaAstrolabe`, `MidiCcLearnMap`, `MidiCcRouter`, 5 полотен) не реализована в боевом UI;
  в `5B1` присутствует только кликабельный язычок `ADVANCED` с тултипом/подсветкой.
- Медиа-витрина, `README.md`, `LICENSE`, `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt` и релиз `v1.0.0`
  отсутствуют; `docs/SPEC.md` синхронизирован с фактическим состоянием `v0.5.0`.
