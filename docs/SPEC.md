# VESPERA — As-Is спецификация репозитория (v1.0.0, релиз Итерации 6)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb для
  баритона и гитары (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3,
  релиз версии `1.0.0` (2026-12-24).
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v1.0.0` — главная консоль `960×720` по калибровке `5A`/`5B1`/`5B1.6` + выдвижная шторка
  `ADVANCED` (`y=360..720` на всю высоту окна, `170 ms` slide, 5 вкладок, 36 контролов) в финальном
  полише `5B2.8`: заголовки `CHROMA ASTROLABE` / `MIDI CC LEARN MAP` строго над цельными рамками
  правых панелей `right_panel [598,432,336,252]` (`title_rect [598,408,336,16]`, без чёрной заплатки
  и разрыва верхней линии), филигранное ромбовидное рассеянное свечение шеврона `── ∨ ──` при hover
  (`rx=115/ry=8` + ореол `26/13` + bloom `3.4/1.65 px`, dirty-rect `x=320..640, y=678..720`),
  полное покрытие окна до `y=720`, отсутствие шлейфа при закрытии/открытии, плоская латунная линия
  верха, луч-прожектор активной вкладки, отцентрованные Choice-композиты, стрелки `◀/▶`
  `MIDI CHANNEL`, радиальная подсветка закрытой кнопки `ADVANCED`, тултипы `Open/Close Advanced Panel`
  и закрытие кликом в пустую область выше `y=360`.
- Документы: `README.md` (английский флагман, 20 локальных ссылок, 0 битых), `DEPLOY.md`,
  `LICENSE` (полный GNU GPLv3, 674 строки, `35 147 B`), `docs/MANIFEST.md`,
  `docs/PARAMETER_REGISTRY.md` (48 параметров), `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  RFC итераций `iter_1a/`..`iter_5a/`.
- Отчёты: `iter_0/`..`iter_5a/`, `iter_5b1/`, `iter_5b1_5/`, `iter_5b1_6/`, `iter_5b2/`, `iter_5b2_5/`,
  `iter_5b2_6/`, `iter_5b2_7/`, `iter_5b2_8/`, `iter_6/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 1.0.0)`), `README.md`, `DEPLOY.md`, `LICENSE`,
  `CHANGELOG.md`, `TODO.md`, `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/`,
  `cmake/`, `assets/`, `installer/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `installer/`: `vespera.rc` (`IDI_ICON1 ICON "../assets/vespera.ico"` + `VERSIONINFO 1.0.0.0`,
  `FEDOROV`, `VESPERA`), `vespera_setup.nsi` (NSIS MUI2 `v1.0.0`: `VST3 Plugin (64-bit)`,
  `Standalone Application`, опциональный `Desktop Shortcut`, лицензия GPLv3, `Uninstall.exe` +
  HKLM64 `Uninstall`, очистка per-user дубля VST3, фирменные 24-bit BMP `MUI_WELCOMEFINISHPAGE_BITMAP`
  + `MUI_HEADERIMAGE_RIGHT`), `vespera_wizard_164x314.bmp` (`154 542 B`), `vespera_header_150x57.bmp`
  (`25 818 B`), `RELEASE_NOTES_v1.0.0.md` (английские заметки GitHub Release).
- `src/dsp/`: `parameter_registry.h`, `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`,
  `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B), `strings_stage.h`, `aether_stage.h`,
  `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp` (парсер `layout.json` и
  `advanced_layout.json`: 5 вкладок, 36 контролов, геометрия `ChromaAstrolabe`/`MidiCcMap`,
  `header_rect`, `advancedTextRect`, clean-about `v1.0.0`), `sprite_mip_cache.h/.cpp`,
  `preset_manager.h/.cpp`, `vespera_console_ui.h/.cpp` (`ConsoleBackground`, `PedalFaceplate`,
  `LedSegmentMeter`, `TopConsoleBar` с `onEmptyClick`, `PedalControls`, `BottomConsoleBar` с
  `advancedPanelOpen_`, `AboutOverlay`), `advanced_drawer.h/.cpp` (`AdvancedControlCell`,
  `AdvancedDrawer`, `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`, `formatAdvancedValue`).
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--dump-params`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--feedback-stress-test`, `--aether-stress`, `--dead-control-*`, `--triode-core`, `--ml-*`,
  `--strings-render`, `--aether-*`), `vespera_ui_snapshot.cpp` (snapshot suite `1.0.0`, префикс
  `ui_1_0_0`: 5 вкладок, about, hover-снимок шеврона, `mid_close_0p5`, масштабы 85/150%, 9 self-tests,
  idle-аудит, `--perf-bench`, `--hidpi-parity-test`, `--slide-close-ghosting-test`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `package_release.sh`,
  `build_iter_6_media.py` (web-JPEG, аватар, 7-слойный `.ico`, 2 NSIS BMP, preview-макет
  `installer_branding_preview.png`), `render_demo_audio.py`, `calibrate_ui_5a.py`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_5b2_8.py`,
  `validate_iter_6.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (`28` файлов, `3 380 381 B` = `3.2238 MiB` при бюджете `6.0 MiB`): 4 TTF,
  `console_plate.jpg` (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`),
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png`,
  `voicing_labels_highlight.png`, `switch_ab_2pos.png`, `fs_button.png`, 7 иконок, `vespera.ico`
  (7-слойный DIB `16/24/32/48/64/128/256 px`, 32-bit BGRA, `372 526 B`), `layout.json`,
  `advanced_layout.json` (5 вкладок; I–III full-width `4×2`, IV–V `3×2` + right panel
  `[598,432,336,252]`, 36 контролов, `paintings: []`, `title_rect [598,408,336,16]`, MIDI
  `table_rect [610,444,314,168]` / `header_rect [610,444,314,16]` / `hint_rect [610,616,314,16]`,
  clean-about `v1.0.0`), `presets_5a.json`.
- `docs/media/` (`8` файлов, `2 997 414 B` = `2.8586 MiB`): `vespera_hero.jpg`,
  `vespera_piano_editorial.jpg`, `vespera_macro_fholes.jpg`, `vespera_harmony_art.jpg`
  (`1600×900` JPEG q=86, EXIF/ICC пусты), `vespera_avatar_512.png` (`512×512`),
  `ui_main_console.png`, `ui_advanced_astrolabe.png`, `ui_advanced_midi.png` (`960×720`).
- `docs/iterations/iter_6/plots/`: `ui_1_0_0_{idle,active,about}_960x720.png`,
  `ui_1_0_0_tab1..tab5_960x720.png`, `ui_1_0_0_tab4_chevron_hover_960x720.png`,
  `ui_1_0_0_scale_{85,150}.png`, `ui_1_0_0_mid_close_0p5.png`, `ui_1_0_0_snapshot.json`,
  `validation_iter_6.json`, `iter_6_report.md` (в `docs/iterations/iter_6/`).

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; `include-путь external` для
  `hiir/...`; `cmake/toolchain-mingw-w64-x86_64.cmake` (MinGW-w64 posix, `-static`).
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; внешние ML-рантаймы
  ONNX Runtime/LibTorch/TFLite не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `fonttools`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`,
  `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone`
  (`v1.0.0`); `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  `JUCE_MODAL_LOOPS_PERMITTED` отсутствует. `installer/vespera.rc` подключается в
  `Vespera_VST3`/`Vespera_Standalone` вместо JUCE `Vespera_rc_lib` (оба PE: `7 RT_ICON`,
  `1 RT_GROUP_ICON`, `1 RT_VERSION`; строки `VESPERA by FEDOROV`, `FEDOROV`, `1.0.0.0`).
- Windows VST3 `v1.0.0` (`10 312 682 B`, MD5 `2c9059c14f64faf832e9ffd5c96d4fac`, SHA-256
  `d4a9c4db9d18882220d33c10fe32122db82c5710cd4d98173b1f24f7a563793f`): `0` MinGW DLL, 17 системных
  DLL, 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; Standalone
  `Vespera.exe` (`11 516 504 B`, MD5 `9c6cea0ced3a689b7603b528a6ef3caf`, SHA-256
  `2b5d934686ab491053dce0cb12bf9b69943599b2b3b8fe886295f4e095c8af58`); системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубля нет.
- `VesperaAssets`: BinaryData вшивает `assets/*.ttf`, `*.png`, `*.jpg`, `*.json` (`.ico` не вшивается).

## 4. C++20 DSP-тракт `WARMTH + STRINGS + CHAMBER + ML + AETHER` и 48 параметров

- `parameter_registry.h`: 48 параметров (0..47), `kParamSpecs[48]`, `ParameterSnapshot`
  (`alignas(64)`, `std::array<float,48>`); `ParamType::Float/Choice/Bool`; 7 логарифмических осей.
- `VesperaEngine`: стерео/моно; `0` аллокаций/мьютексов/syscalls в `process`; scratch-буферы в
  `prepare()`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); граф `Input Trim → ML sidechain (0 ms) → WARMTH
  Stage1 → (Pre Opto) → STRINGS → CHAMBER → (Post Opto) → Routing → AETHER → SYS_MIX → SYS_OUTPUT →
  SafetyLimiter`. Hard-Bypass `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false`: 8 мс fade, побитовый
  `out == in`. Hibernation: 2.0 с тишины входа И выхода (< −120 dBFS), запрет в `LOCK`/`Momentary
  Freeze`, 0-сэмпловое пробуждение. Lock-free телеметрия: `inputPeakDb/outputPeakDb`, по-канальные
  пики, `EngineDiagnostics`, `HarmonyTelemetry`.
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
  throttle; precomputed high-shelf/passivity grid, `0` аллокаций.

## 5. UI главной консоли и шторки `ADVANCED` `v1.0.0` и CLI-контракт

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
- **`AdvancedDrawer`**: `y=360..720`, `170 ms` smoothstep slide на physical-DPI snapshot, корпус
  `#1C1815 → #13100E`, плоская латунная линия верха `1.25 px`, плотное закрытие до `y=720`,
  встроенный шеврон `── ∨ ──` (`collision x=380..580, y=684..720`, центр `480,702`, `1.6 px`),
  hover — 3-слойное ромбовидное рассеяние `#F6D594/#F6CE7E/#FAE6BA` (`rx=115/ry=8`, ореол `26/13`,
  bloom `3.4/1.65 px`, dirty-rect `x=320..640, y=678..720`, без `beginTransparencyLayer`);
  на каждом шаге slide и финальном кадре `PluginEditor` вызывает `repaint()` всего окна; таймер
  останавливается при `progress==0.0`.
- **`SpotlightOverlay`**: ровная мягкая вуаль `y<360` (`black alpha 0.28→0.24`, без 48-px полосы),
  ореолы релевантных ручек педали по вкладке; `hitTest=false`.
- **Полоса 5 вкладок (`192×38`, `y=360..398`)**: 4 латунных разделителя; активная вкладка —
  эллиптический янтарно-золотой луч-прожектор вверх, текст `#F4E9D2` (`bold 12.3`); неактивные —
  `#9E9280` (`bold 12.0`).
- **36/36 контролов:** вкладки I–III — `4×2` (`x=132/364/596/828`, `rows=486/610`), IV–V — `3×2`
  (`x=116/297/478`) + right panel; 29 `Float` (`d=50 px`, 27 рисок, подпись `11.8`, значение `12.0`,
  зазоры `7/9 px`, dirty-rect `0.02383 < 0.045`); 6 малых `Choice` (`13.2 px`, шаг `23 px`, канавка
  `12 px`, бусина `9.5 px`, центрирование `offset=0.0`); `SYS_MIDI_CHANNEL` капсула `◀/▶`.
- **`ChromaAstrolabe`** (IV): рамка `[598,432,336,252]`, заголовок `CHROMA ASTROLABE` над рамкой
  `title_rect [598,408,336,16]` (`y=412..419`), стекло `[614,442,304,186]`, центр `(766,535)`,
  `R=78/Ri=61`, 60 рисок, 12 медальонов нот `R=69.5` (`r=8.5`), hub `28`, телеметрия
  `ENTROPY`/`KEY LOCK`/`DAMPER` в `y=636..676`; `cacheCanvasRect` покрывает `y=404..686`.
- **`MidiCcMapPanel`** (V): заголовок `MIDI CC LEARN MAP` тем же `drawPanelTitle` на
  `title_rect [598,408,336,16]`; `header_rect [610,444,314,16]`, разделитель `462`, строки с `464`,
  колонки `CC 52 / PARAMETER 196 / VALUE 66 px`, `table_rect [610,444,314,168]`, hint
  `[610,616,314,16]`, кнопки `[610,640,150,26]` / `[774,640,150,26]`.
- **Правый клик** на параметрических контролах: `MIDI Learn (CC)` / `Clear MIDI CC` / `Reset to
  Default`. **`MidiCcRouter`**: atomic `ccToParam_[128]`, `learnTargetParam_`, `pendingLearnedCc_`,
  `pendingNorm_[48]`, `dirtyMask_`; фильтр `SYS_MIDI_CHANNEL`, Learn, `AsyncUpdater`; `0` аллокаций/
  мьютексов/строк/`setValueNotifyingHost` в `processBlock`; `MIDI_CC_MAP` только в состоянии инстанса,
  пресетами не затирается.
- **Закрытие кликом в пустоту:** `TopConsoleBar::mouseDown` → `onEmptyClick` → `advancedDrawer_.close()`;
  клики по ручкам/футсвичам перехватывает `PedalControls`.
- **`AboutOverlay`**: карточка `[230,150,500,420]`, clean-строки, футер
  `v1.0.0 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`, кнопка `Close`.
- `PresetManager`: `Init` + 14 заводских + `User`, `A/B`, `Undo/Redo`, `Mix-Lock`; `Timer` 60 Гц
  останавливается в покое (`0%` GUI CPU).
- `vespera_ui_snapshot`: префикс `ui_1_0_0`, `VESPERA v1.0.0 · 48 APVTS · Stereo`; пишет 5 вкладок,
  about, hover шеврона, `mid_close_0p5`, масштабы 85/150%, HiDPI-снимки 1.5×, self-tests
  (`advanced_controls`, `choice_geometry`, `midi_arrows`, `tooltip`, `click_outside`,
  `collapse_chevron`, `panel_geometry`, `slide_close_ghosting`, `midi_cc_router`), idle-аудит.
- `vespera_cli`: см. режимы в §2; `--preset` поддерживает `P1..P6`, `P8`, `P10..P12`, `P1_*`..`P12_*`.

## 6. Валидация `validate_iter_6.py` и результаты

- `src/scripts/validate_iter_6.py` → `docs/iterations/iter_6/plots/validation_iter_6.json`:
  **32 PASS / 0 FAIL** (`all_pass=true`, версия `1.0.0`).
- DSP/CLI: `apvts_48_frozen` (48 уникальных ID), `dsp_rt_alloc_zero` (`0` alloc, `0` NaN),
  `dsp_null_test_bitexact` (`0.0`), `dsp_silence_sweep_lt_minus120` (`-1000 dBFS`, DC `0.0`),
  `dsp_limiter_ceiling_le_minus0p09` (`-0.0999999 dBFS`), `dsp_multi_sr_25_25_rtf_lt_0p015_0p030`
  (25/25, `RTF 0.013055 @48k / 0.024987 @96k`), `dsp_hibernation_ge_3x_lock_freeze`
  (`speedup 184.8×`, zero-sample wake, LOCK не спит, `denormal_tail_ratio 0.9716`,
  `freeze_latch_peak=0`, `0` NaN), `dsp_feedback_stress_and_knob_sweep` (`post -0.124 dBFS`,
  `DC -100.6 dBFS`, `knob_sweep RTF 0.014257`, `0` alloc/NaN).
- Гигиена: `dsp_isolation_no_juce` (0 нарушений), `sse2_flags_no_avx2` (Linux/Windows/CMake),
  `utf8_source_audit_zero`, `no_modal_loops_in_vst3` (Windows 0; Linux только snapshot).
- UI/ассеты: `assets_le_6mib` (`3 380 381 B` = `3.2238 MiB`, 28 файлов), `vespera_ico_7layer_dib`
  (7 DIB-слоёв `16..256 px`, 32 bpp, alpha заполнен), `ui_snapshots_v100_suite` (5 вкладок, about,
  hover, scale 85/150, HiDPI 1.5×, 9 self-tests, 15 пресетов), `gui_idle_zero_cpu`
  (`idle_repaint_count=0`, таймеры остановлены), `no_low_resampling_zero_layers` (`0/0/0`, high=9),
  `readme_screenshots_valid` (`960×720`, `ui_main_console.png` `829 097 B`, `ui_advanced_astrolabe.png`
  `512 499 B`, `ui_advanced_midi.png` `466 537 B`), `media_brand_assets_optimized`
  (`docs/media` 8 файлов, `2 997 414 B` = `2.8586 MiB`), `nsis_branding_bmps_valid` (2 BMP 24 bpp
  RI_RGB без alpha, 164×314 / 150×57), `installer_branding_preview_valid`
  (`installer_branding_preview.png` `1920×1200`, 4 точных региона BMP `max_abs_diff=0.0`).
- Документация (единый английский фасад): `license_gplv3` (`674` строки, `35 147 B`),
  `readme_links_and_content_valid` (20 локальных ссылок, 0 битых), `deploy_doc_complete`
  (`DEPLOY.md`, 0 кириллицы), `english_public_facade_valid` (`README.md`, `DEPLOY.md`,
  `installer/RELEASE_NOTES_v1.0.0.md` — 0 кириллицы, хэши 4 ассетов в заметках актуальны).
- Windows/релиз: `windows_v100_binaries_resources` (VST3/EXE: 17 DLL, 0 MinGW, 3 экспорта, stripped,
  7 `RT_ICON`/1 `RT_GROUP_ICON`/1 `RT_VERSION`, строки `1.0.0.0`), `windows_system_deploy_v100`
  (MD5 source==dest `2c9059c14f64faf832e9ffd5c96d4fac`, per-user дубля нет),
  `installer_setup_exe_valid` (`dist/VESPERA_v1.0.0_Win64_Setup.exe`, `11 337 912 B`, SHA-256
  `7958d7fc73a49083bc2163cacd664c0fee081f4973e38a2dc50cfce682130995`, 2 BMP-баннера, makensis-rebuild
  байт-в-байт), `portable_zip_structure_valid` (`12 316 372 B`, SHA-256
  `9d417d5e60da1e8da99a8d211ee31f25eac04b7fac1f53e9dd58eabad1966307`, 4 файла, CRC OK),
  `sha256sums_verify_ok` (`cd dist && sha256sum -c SHA256SUMS.txt` → 3× `OK`, голые имена),
  `demo_audio_loudness_matched` (5 WAV 24-bit/48 kHz, `-20 LUFS`, разброс `0.0 dB`, пик
  `<= -5.126 dBFS`), `demo_audio_zip_valid` (`VESPERA_v1.0.0_Demo_Audio.zip`, `11 874 525 B`,
  SHA-256 `eadb04dfeb3671bcd535f74eff6c6b59e1e98682847abc6585bf2a716db4f2bd`, 5 WAV + `README_DEMO.txt`,
  без `demo_manifest.json`).

## 7. Текущая граница: что отсутствует в git-репозитории

- `dist/` (`VESPERA_v1.0.0_Win64_Setup.exe`, `VESPERA_v1.0.0_Win64_Portable.zip`,
  `VESPERA_v1.0.0_Demo_Audio.zip`, `SHA256SUMS.txt` — голые имена для 3 пакетов; локальный
  `demo_audio/`), `build_linux/`, `build_win/`, `external/`, `.venv/` — gitignored и в git не входят;
  релизные артефакты воспроизводятся `src/scripts/package_release.sh`.
- `user/` — read-only материал Заказчика, исключён из git (`.gitignore`) и из релизных пакетов.
- Git-тег `v1.0.0` (annotated, финальный коммит Итерации 6.1) и GitHub Release
  `https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.0.0` опубликованы (Latest,
  4 чистых ассета: `VESPERA_v1.0.0_Win64_Setup.exe`, `VESPERA_v1.0.0_Win64_Portable.zip`,
  `VESPERA_v1.0.0_Demo_Audio.zip`, `SHA256SUMS.txt`, английские release notes); репозиторий
  `maxikfedorov/vst_vespera` оформлен (описание, homepage на `/releases/latest`, 13 тем, Issues
  включены), `main` синхронизирован с `origin`.
