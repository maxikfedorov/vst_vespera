# VESPERA — As-Is спецификация репозитория (v1.0.0 + Итерации 7B/7C)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  для баритона и гитары (Stereo VST3 & Standalone, Linux headless CLI QA; AU/VST3/Standalone macOS
  Universal в CMake-политике), GNU GPLv3, версия `1.0.0` (бамп на `1.1.0` — в `7D`).
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v1.0.0` в полише `7C` — главная консоль `960×720` + выдвижная шторка `ADVANCED`
  (`y=360..720`, `170 ms` slide, 5 вкладок, 36 контролов); раскладка/позиции элементов не менялись,
  добавлены кнопка `A↔B copy`, фирменные меню, `SavePresetOverlay`, запечённые тени, плавные halo,
  glyph glow слова `ADVANCED`, контрастные тики с bloom и fade шеврона.
- Документы: `README.md`, `DEPLOY.md`, `LICENSE` (GNU GPLv3), `docs/MANIFEST.md`,
  `docs/PARAMETER_REGISTRY.md`, `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  `docs/POSTMORTEM_BEST_PRACTICES.md`, RFC/отчёты `iter_1a/`..`iter_7a/`, `iter_7b/`, `iter_7c/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 1.0.0)`), `README.md`, `DEPLOY.md`, `LICENSE`,
  `CHANGELOG.md`, `TODO.md`, `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/`,
  `cmake/`, `assets/`, `installer/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `installer/`: `vespera.rc` (`IDI_ICON1` + `VERSIONINFO 1.0.0.0`, `FEDOROV`, `VESPERA`),
  `vespera_setup.nsi` (NSIS MUI2 `v1.0.0`), фирменные 24-bit BMP, `RELEASE_NOTES_v1.0.0.md`.
- `src/dsp/`: `parameter_registry.h`, `fast_math.h` (+`exp2Approx`/`exp2ApproxVec`),
  `simd_compat.h` (кроссплатформенный слой SSE2/NEON, HIIR aliases, `mix16_u8`, `ScopedNoDenormals`),
  `warmth_stage.h`, `chamber_stage.h`, `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B),
  `strings_stage.h`, `aether_stage.h`, `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp`, `sprite_mip_cache.h/.cpp`,
  `preset_manager.h/.cpp`, `vespera_console_ui.h/.cpp` (`SavePresetOverlay`, `drawSoftKnobHalo`,
  `TopConsoleBar` copy flash, `PedalControls`/`BottomConsoleBar` halo/shadows), `advanced_drawer.h/.cpp`.
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--dump-params`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--feedback-stress-test`, `--dead-control-*`, `--triode-core`, `--ml-*`, `--strings-render`,
  `--aether-*`, `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`,
  `--hibernation-memory-test`, `--aether-zip-test`), `vespera_ui_snapshot.cpp` (snapshot suite
  `ui_1_0_0`, 17 self-tests включая 7C `ab_copy/save_overlay/shadows/halo/advanced_word/
  advanced_ticks/chevron_fade`, idle-аудит, `--perf-bench`, `--hidpi-parity-test`,
  `--slide-close-ghosting-test`, `--audio-wcet-bench`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `package_release.sh`,
  `build_iter_6_media.py`, `render_demo_audio.py`, `calibrate_ui_5a.py`, `build_ui_7c_assets.py`,
  `audit_iter_0.py`, `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..
  `validate_iter_6.py`, `validate_iter_7b.py`, `validate_iter_7c.py`, прототипы `proto_*`, `eda_*`,
  `train_harmnet_3a.py`.
- `assets/` (`34` файла, `3 446 001 B` = `3.2864 MiB` при бюджете `6.0 MiB`): 4 TTF,
  `console_plate.jpg` (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`),
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png`,
  `voicing_labels_highlight.png`, `switch_ab_2pos.png`, `fs_button.png`, 7 иконок + `icon_copy.png`
  (`64×64` из `21-iconoir-copy.svg`), `pedal_shadow.png`, `knob_pedal_shadow.png`,
  `knob_brass_shadow.png`, `advanced_word_glow.png`, `advanced_word_mask.png`, `vespera.ico`
  (7-слойный DIB `16..256 px`), `layout.json` (+`top.ab_copy`, `bottom.advanced_handle.glow_rect`,
  `effects_7c`), `advanced_layout.json`, `presets_5a.json`.
- `docs/media/` (`8` файлов, `2 997 414 B`): hero/editorial/macro/avatar и 3 UI-снимка.
- `docs/iterations/iter_7b/plots/validation_iter_7b.json`;
  `docs/iterations/iter_7c/{iter_7c_report.md,plots/*.png,plots/validation_iter_7c.json}`.

## 3. Сборка, toolchain и зависимости

- Политика флагов (`CMakeLists.txt`): Linux GCC/Clang и MinGW-w64 — строго
  `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX/AVX2/native);
  MSVC x64 — `/O2 /fp:precise /EHsc /bigobj` (без `/arch:AVX*`); macOS Apple — `-O3 -fno-math-errno
  -ffp-contract=fast` без x86-only флагов. `CMAKE_CXX_STANDARD 20`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (внешние ML-рантаймы не подключены).
  Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь, только Linux),
  `Vespera_VST3`, `Vespera_Standalone`.
- Windows MinGW-w64 posix cross (`build_win/`, gitignored): `VST3_AUTO_MANIFEST FALSE`, `strip`,
  `installer/vespera.rc` для `WIN32`; сборка `7C`: `Vespera.vst3` `10 431 466 B`
  (SHA-256 `6c829f80…`, MD5 `2147983c…`), `Vespera.exe` `11 635 800 B`, `0` MinGW DLL,
  3 экспорта (`ExitDll/GetPluginFactory/InitDll`), 0 modal loops; задеплоен в
  `C:\Program Files\Common Files\VST3\Vespera.vst3` (MD5 совпал, per-user дубль отсутствует).
- Windows MSVC: `VST3_AUTO_MANIFEST TRUE`; macOS: `FORMATS AU VST3 Standalone`, `BUNDLE_ID
  com.fedorov.vespera`, `Fedr`/`Vspa`, AU по умолчанию `aumx` (`Needs MIDI Input`, MIDI CC).
- `VesperaAssets`: BinaryData вшивает `assets/*.ttf`, `*.png`, `*.jpg`, `*.json` (`.ico` не вшивается).

## 4. C++20 DSP-тракт `WARMTH + STRINGS + CHAMBER + ML + AETHER` и 48 параметров

- `parameter_registry.h`: 48 параметров, `kParamSpecs[48]`, `ParameterSnapshot` (`alignas(64)`),
  `ParamType::Float/Choice/Bool`, 7 логарифмических осей; 48 APVTS ID заморожены.
- `VesperaEngine`: стерео/моно `1→1`, `1→2`, `2→2`; `Process(..., bool offline=false)`; `isNonRealtime()`
  запрещает Zero-Idle Hibernation в offline и будит движок на 0-м сэмпле; `0` аллокаций/мьютексов/
  syscalls; `ScopedNoDenormals` (x86 MXCSR FTZ+DAZ, ARM64 FPCR.FZ bit 24); граф `Input Trim → ML
  sidechain (0 ms) → WARMTH Stage1 → Pre Opto → STRINGS → CHAMBER → Post Opto → Routing → AETHER →
  SYS_MIX → SYS_OUTPUT → SafetyLimiter`; Hard-Bypass 8 ms fade bit-exact; hibernation 2.0 с тишины
  входа+выхода, запрет в `LOCK`/`Drone`/`Momentary Freeze`, 0-sample wake; lock-free телеметрия.
- `WarmthStage`: Hammer Felt, 2× HIIR<8> + Class-A triode ADAA1, T4B Opto Pre/Post; непрерывные
  `ctrlPhase_`/`optoPhase_`, честная телеметрия `meanOptoGrDb` на рваных блоках.
- `ChamberStage`: 8 мод `2× f32x4` TPT/ZDF SVF, voicing tilt, semi-hollow feedback, Side HPF/
  Sub-anchor, непрерывный `fbCtr_`; `CORE_CHAMBER=0` — no-op.
- `StringsStage`: 24 волновода `C2..B3` `6× f32x4`, Thiran+dispersion, Bark-маска, Piano/Cello/Drone,
  непрерывный `vibCounter_`; `CORE_STRINGS=0` — строгий нулевой выход.
- `HarmonyBrain`: VQT-фронтенд 48 резонаторов, `VesperaHarmNet` (9 222 `float32`), Temperley HMM,
  `RAW/ADAPT/LOCK`, chord-change/damper; `reset()` обнуляет все 24 GRU-состояния и историю.
- `AetherStage`: 0-ms transient suppressor, pre-delay, 4-cascade normalized lattice, N=16 FWHT FDN
  (`max|H_loop| <= 0.9997`), CFWR-ADAA1 с DC-block 120 Hz и каскадом 2× HPF2 Butterworth ~420 Hz,
  Smart Piano Damper, Freeze, Mid-anchor 220 Hz, `CORE_PEDAL=0` — побитовый `0.0` wet;
  `designBankFast` hop 32 (SIMD `exp2ApproxVec`, 20-точечная fast-passivity, рампа 32 сэмпла) +
  `designBankExact` (256-точечная пассивность) после успокоения; `0` аллокаций.
- `simd_compat.h`: `vespera::simd::f32x4` (`__m128` x86_64 / `float32x4_t` ARM64 NEON), обёртки
  арифметики/сравнений/shuffle/`exp2ApproxVec`, `mix16_u8`, HIIR aliases `Sse/Neon/Fpu`,
  `ScopedNoDenormals`.

## 5. UI главной консоли и шторки `ADVANCED` в полише `7C`, CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize`; `highResamplingQuality` везде, `0` low/medium
  resampling, `0` `beginTransparencyLayer`; 5-ступенчатый кроссфейд `PedalFaceplate`
  (`simd::mix16_u8`), physical-DPI `SpriteMipCache`.
- **`A↔B copy`**: иконка `assets/icon_copy.png` (`64×64`, растрирована из `user/pedal/21-iconoir-copy.svg`),
  bbox `[142,126.5,18,18]`, клик-зона `[138,122,26,27]`; клик копирует активный слот в неактивный
  без смены активного слота/параметров/`presetDirty`; тултип `Copy A → B` / `Copy B → A` через
  `fromUTF8`; hover-ореол и `180 ms` flash-таймер, останавливающийся при `0`.
- **Меню и SavePresetOverlay**: `VesperaLookAndFeel` стилизует все `PopupMenu` (графит `#181512`,
  скругление 8, двойная латунная рамка, янтарный hover + 2 px акцент, галочки/стрелки подменю,
  uppercase заголовки, `UISans 12.5`); все 4 меню (preset, settings+`UI Scale`, parameter context,
  `SYS_MIDI_CHANNEL`) вызывают `showMenuAsync` с `menuOptions(...)`/`withParentComponent`.
  `SavePresetOverlay`: scrim `0.58`, карточка `[260,220,440,180]`, `TextEditor` (max 64 символа,
  фон `#0F0D0B`, каретка honey), `Cancel/Save`, `Enter`=Save (`<current> User` по умолчанию),
  `Esc`/клик вне карточки=Cancel; сохраняет через `PresetManager::saveUserPreset`; без нативных окон.
- **Тени**: `pedal_shadow.png` (`1536×1536`, AO `(+1,+2)` α`0.40` σ`5` + cast `(+10,+13)` α`0.34`
  σ`10` canvas, свет 135°), `knob_pedal_shadow.png` и `knob_brass_shadow.png` (`384×384`, окно
  `96×96` canvas, cast `(+3,+4.2)`); статичны, не вращаются; `PedalFaceplate` вклеивает тень в
  5 RGB-композитов под плитой (кроссфейд не изменён), крутилки/MIX-OUT получают RGBA-блит до
  поворота; dirty-rect `knobDirtyPx/jackDirtyPx` расширены (`pad=13`), `shadowRenderEnabled_` —
  тестовый переключатель.
- **Halo**: `drawSoftKnobHalo()` — 16-стоповый радиальный градиент `exp(-3.6 t²)` к строгому
  `alpha=0` с окном на границе; применяется к 6 ручкам (`R=38`), `VOICING` (`R=32`), `MIX/OUT`
  (`R=33`) и `AdvancedControlCell` (`R=rKnob+10`, hover/drag) вместо сплошных `fillEllipse`.
- **ADVANCED word**: `advanced_word_glow.png`/`advanced_word_mask.png` (`232×80`, rect
  `[423,680,116,40]`), альфа строго `0` по всем 4 границам; в `BottomConsoleBar` только
  `drawSpriteAlpha` (glow `0.42/0.55`, mask `0.38/0.55`), без `fillEllipse` и перерисовки шрифта.
- **Тики ADVANCED**: 2-проходный рендер пройденных рисок (bloom `#E9B872` α`0.22–0.34`, ширина
  `2.4–4.0`; core `#FCE7B8`/`#F4D28A` α`0.88–1.0`, ширина `1.1–2.0`), непройденные `#6B5638`
  α`0.38–0.60`; указатель значения также 2-проходный; `dirty_rect_ratio ≈ 0.0238 < 0.045`.
- **Шеврон**: `chevronHoverAlpha_`/`chevronHoverTarget_`, `160 ms` smoothstep, таймер 60 Гц
  перерисовывает только `[320,678,320,42]` и останавливается при `alpha==target && !animating_`;
  при `alpha==0` рендер байт-в-байт совпадает с idle.
- **`AdvancedDrawer`**: `y=360..720`, `170 ms` slide, 5 вкладок, 36/36 контролов (29 Float, 6 Choice,
  `SYS_MIDI_CHANNEL`), `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`.
- **`MidiCcRouter`**: lock-free `audioTargetNorm_/ccSeq_/syncedSeq_`, сглаженный (`tau≈8 ms`)
  `applyAudioTargets()` в `processBlock` (offline-safe), message-thread жесты/`UndoManager`/`Timer
  50 ms` (закрытие по 250 ms простоя, остановка), очистка `midiMessages` в `processBlock`.
- CLI: `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`,
  `--hibernation-memory-test`, `--aether-zip-test`; `vespera_ui_snapshot` — 17 self-tests,
  `--audio-wcet-bench`, `--perf-bench`, `--hidpi-parity-test`, `--slide-close-ghosting-test`.

## 6. Валидация `validate_iter_7c.py` и результаты

- `src/scripts/validate_iter_7c.py` → `docs/iterations/iter_7c/plots/validation_iter_7c.json`:
  **18 PASS / 0 FAIL** (`all_pass=true`, версия `1.0.0`).
- 7C-гейты: `ab_copy_icon_and_selftest` (icon `64×64`, bbox `[8..55]`, brass `mean`, tooltip A/B,
  copy без смены active/params/dirty, flash timer stop); `custom_menus_and_save_overlay` (4
  `showMenuAsync`/4 `menuOptions`, graphite ~0.59, brass/amber pixels, `SavePresetOverlay` Enter/Esc/
  outside/click + PNG); `baked_directional_shadows` (pedal asset ratio `4.479`, knob assets
  `14.299/12.076`, rendered `shadows_selftest ok`, 7/7 ручек); `knob_halo_smooth_no_rim`
  (knob/jack/cell peak `2.37/3.28/2.28`, edge `0.0`, tail `0.0`, max step `0.69/1.11/0.80`);
  `advanced_word_glow_clean_edges` (asset border alpha `0`, snapshot border/outside delta `0.0`,
  center `+70.3`, above/below `+2.14/+4.07`); `advanced_ticks_contrast_and_bloom` (lit `204.0` vs
  unlit `54.4` → contrast `149.6 > 70`, bloom excess `168.7`, dirty ratio `0.0238`, perf drag
  `0.277 ms` p95 `0.350`); `chevron_fade_smooth_and_idle_stop` (`166.7 ms` in/out, monotonic,
  timer stopped, outside diff `0.0`, idle restore diff `0.0`, `idle_repaint_count=0`).
- Регрессия: `ui_snapshots_7c_suite_and_regression` (17/17 self-tests, включая legacy
  `self_test`, `midi_cc_router`, `daw_contract`, `slide_close_ghosting`), `gui_idle_zero_cpu`,
  `no_transparency_layers_and_high_resampling_only`, `utf8_source_audit_zero`,
  `no_modal_loops_in_vst3`, `dsp_rt_alloc_zero_and_baseline` (`rt-alloc 0`, silence `< -120 dBFS`,
  null `0.0`), `assets_le_6mib` (`3.2864 MiB`, 34 файла), `asset_builder_and_layout_nodes`,
  `windows_mingw_cross_build_hygiene`, `external_validators_available_or_deferred_to_7d`.

## 7. Текущая граница: что отсутствует в git-репозитории

- `dist/` (релизные пакеты `v1.0.0`), `build_linux/`, `build_win/`, `external/`, `.venv/`, `.temp/` —
  gitignored; артефакты воспроизводятся `src/scripts/package_release.sh` и CMake.
- `user/` — read-only материал Заказчика, исключён из git (`.gitignore`) и из релизных пакетов.
- `docs/iterations/iter_7c/` содержит отчёт, JSON валидатора и скриншоты для осмотра; ветка `main`
  содержит коммиты `7A` (`e5b1a8e`), `7B` (`a53fc93`) и `7C`; `git push`, теги и GitHub Release в
  `7B/7C` не выполнялись (только по прямой команде Заказчика в `7D`). Опубликованный GitHub Release
  `v1.0.0` остаётся актуальным релизом.
