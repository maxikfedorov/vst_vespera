# VESPERA — As-Is спецификация репозитория (v1.1.0, Итерации 7B/7C/7C.2/7C.3/7D)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  для баритона и гитары (Stereo VST3 & Standalone, Linux headless CLI QA; AU/VST3/Standalone macOS
  Universal, Windows x64 VST3/Standalone; CI Linux/Windows/macOS), GNU GPLv3, версия `1.1.0`.
- Боевой C++20/SSE2 DSP-тракт: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`; 48 APVTS ID
  заморожены; `src/dsp/` не включает JUCE/APVTS/IO.
- Боевой UI `v1.1.0` в полише `7C.3` — главная консоль `960×720` + выдвижная шторка `ADVANCED`
  (`y=360..720`, `170 ms` slide, 5 вкладок, 36 контролов); раскладка/позиции элементов не менялись,
  добавлены кнопка `A↔B copy`, встроенные `PresetBrowserPopover` (2 колонки, центрирован под
  капсулой) и `SettingsPopover` (справа под шестерёнкой), `SavePresetOverlay`, `AboutOverlay` с
  саунд/эстетическим описанием, усиленные направленные тени, масштабированная тень `VOICING`,
  видимые плавные halo на `40%` (педаль/`VOICING`) и `25%` (латунь) от уровня `7C.2`, подсветка активного режима `HARMONY` без scrim,
  hover-подсветка `FEDOROV`, запечённый glow `ADVANCED`, контрастные тики с bloom, fade шеврона,
  просторные кнопки `UI Scale` и крупная типографика `AboutOverlay`.
- Документы: `README.md`, `DEPLOY.md`, `LICENSE` (GNU GPLv3), `docs/MANIFEST.md`,
  `docs/PARAMETER_REGISTRY.md`, `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  `docs/POSTMORTEM_BEST_PRACTICES.md`, RFC/отчёты `iter_1a/`..`iter_7a/`, `iter_7b/`, `iter_7c/`,
  `iter_7c2/`, `iter_7c3/`, `iter_7d/`, `iter_7e/`; английские `README.md`, `DEPLOY.md`,
  `installer/RELEASE_NOTES_v1.1.0.md`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 1.1.0)`), `README.md`, `DEPLOY.md`, `LICENSE`,
  `CHANGELOG.md`, `TODO.md`, `.github/workflows/ci.yml`, `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `installer/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `installer/`: `vespera.rc` (`IDI_ICON1` + `VERSIONINFO 1.1.0.0`, `FEDOROV`, `VESPERA`),
  `vespera_setup.nsi` (NSIS MUI2 `v1.1.0`, `BUILD_DIR` define), фирменные 24-bit BMP,
  `RELEASE_NOTES_v1.0.0.md`, `RELEASE_NOTES_v1.1.0.md`.
- `src/dsp/`: `parameter_registry.h`, `fast_math.h` (+`exp2Approx`/`exp2ApproxVec`),
  `simd_compat.h` (кроссплатформенный слой SSE2/NEON, HIIR aliases, `mix16_u8`, `ScopedNoDenormals`),
  `warmth_stage.h`, `chamber_stage.h`, `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B),
  `strings_stage.h`, `aether_stage.h`, `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `midi_cc_router.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`.
- `src/ui/`: `vespera_look_and_feel.h/.cpp`, `ui_layout.h/.cpp`, `sprite_mip_cache.h/.cpp`,
  `preset_manager.h/.cpp` (`deleteUserPreset`, публичный `userPresetDirectory`),
  `vespera_console_ui.h/.cpp` (`PresetBrowserPopover`, `SettingsPopover`, `SavePresetOverlay`,
  `AboutOverlay`, `drawSoftKnobHalo`, `TopConsoleBar` copy/about hover, `PedalControls`/
  `BottomConsoleBar` halo/shadows), `advanced_drawer.h/.cpp`.
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp` (`--dump-params`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--knob-sweep-bench`, `--hibernation-test`, `--limiter-test`,
  `--feedback-stress-test`, `--dead-control-*`, `--triode-core`, `--ml-*`, `--strings-render`,
  `--aether-*`, `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`,
  `--hibernation-memory-test`, `--aether-zip-test`), `vespera_ui_snapshot.cpp` (snapshot suite,
  23 self-tests включая 7C.2 `fedorov_hover/harmony_highlight/preset_browser/settings_popover/
  about_text`, 7C `ab_copy/save_overlay/shadows/halo/advanced_word/advanced_ticks/chevron_fade`,
  idle-аудит, `--perf-bench`, `--hidpi-parity-test`, `--slide-close-ghosting-test`,
  `--audio-wcet-bench`).
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `package_release.sh`
  (Windows MSVC/MinGW, `moduleinfo.json`, `--skip-demo`, bare `SHA256SUMS`), `package_macos.sh`
  (Universal zip + `README_MACOS.txt` + `Install_VESPERA_macOS.command`), `build_iter_6_media.py`,
  `render_demo_audio.py`, `calibrate_ui_5a.py`, `build_ui_7c_assets.py`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_6.py`,
  `validate_iter_7b.py`, `validate_iter_7c.py`, `validate_iter_7c2.py`, `validate_iter_7c3.py`,
  `validate_iter_7d.py`, `render_7c3_previews.py`, прототипы `proto_*`, `eda_*`, `train_harmnet_3a.py`.
- `assets/` (`37` файлов, `3 503 717 B` = `3.3414 MiB` при бюджете `6.0 MiB`): 4 TTF,
  `console_plate.jpg` (`2304×1728`), 5 плит `pedal_plate_*.jpg` и `pedal_alpha_mask.png` (`1536×1536`),
  `knob_pedal.png`, `knob_console_brass.png`, `toggle_harmony_3pos.png`,
  `voicing_labels_highlight.png`, `switch_ab_2pos.png`, `fs_button.png`, 7 иконок + `icon_copy.png`
  (`64×64` из `21-iconoir-copy.svg`), `pedal_shadow.png` (`1536×1536`),
  `knob_pedal_shadow.png`, `knob_brass_shadow.png` (`384×384`), `advanced_word_glow.png`,
  `advanced_word_mask.png` (`232×80`), `fedorov_logo_glow.png`, `fedorov_logo_mask.png` (`314×90`),
  `harmony_labels_highlight.png` (`324×120`, 3 кадра `108×120`), `vespera.ico`
  (7-слойный DIB `16..256 px`), `layout.json` (+`top.ab_copy`, `bottom.advanced_handle.glow_rect`,
  `effects_7c`, `effects_7c2`, `top.about.hover_rect`, `controls.harmony.highlight_rect/word_rects`),
  `advanced_layout.json` (`about_overlay` с `typography` 7C.3), `presets_5a.json`.
- `docs/media/` (`8` файлов): hero/editorial/macro/avatar и 3 живых UI-снимка `v1.1.0` (`ui_main_console.png`, `ui_advanced_astrolabe.png`, `ui_advanced_midi.png`).
- `docs/iterations/iter_7b/plots/validation_iter_7b.json`;
  `docs/iterations/iter_7c/{iter_7c_report.md,plots/*.png,plots/validation_iter_7c.json}`;
  `docs/iterations/iter_7c2/{iter_7c2_report.md,plots/*.png,plots/validation_iter_7c2.json}`;
  `docs/iterations/iter_7c3/{iter_7c3_report.md,plots/*.png,plots/validation_iter_7c3.json}`;
  `docs/iterations/iter_7d/{iter_7d_report.md,plots/*.png,plots/validation_iter_7d.json}`.

## 3. Сборка, toolchain и зависимости

- Политика флагов (`CMakeLists.txt`): Linux GCC/Clang и MinGW-w64 — строго
  `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX/AVX2/native);
  MSVC x64 — `/O2 /fp:precise /EHsc /bigobj` (без `/arch:AVX*`), static CRT `/MT`
  (`CMAKE_MSVC_RUNTIME_LIBRARY`) + `_USE_MATH_DEFINES`; macOS Apple — `-O3 -fno-math-errno
  -ffp-contract=fast` без x86-only флагов, `arm64;x86_64`, `CMAKE_OSX_DEPLOYMENT_TARGET=11.0`.
  `CMAKE_CXX_STANDARD 20`; `vespera_cli` timing: `GetThreadTimes` (Windows) /
  `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` (Linux/macOS) / `steady_clock` fallback.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (внешние ML-рантаймы не подключены).
  Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь, только Linux),
  `Vespera_VST3`, `Vespera_Standalone`.
- Windows MinGW-w64 posix cross (`build_win/`, gitignored): `VST3_AUTO_MANIFEST FALSE`, `strip`,
  `installer/vespera.rc` для `WIN32`; сборка `1.1.0`: `Vespera.vst3` `10 542 570 B`
  (SHA-256 `b546a1f3…`, MD5 `af84a66b…`), `Vespera.exe` `11 747 416 B`, `VERSIONINFO 1.1.0.0`,
  `0` MinGW DLL, 3 экспорта (`ExitDll/GetPluginFactory/InitDll`), 0 modal loops; задеплоен в
  `C:\Program Files\Common Files\VST3\Vespera.vst3` (MD5 совпал, per-user дубль отсутствует).
- Windows MSVC: `VST3_AUTO_MANIFEST TRUE`, static CRT; macOS: `FORMATS AU VST3 Standalone`,
  `BUNDLE_ID com.fedorov.vespera`, `Fedr`/`Vspa`, AU `aumf` (`Needs MIDI Input`, MIDI CC),
  Xcode Universal `arm64;x86_64`.
- CI `.github/workflows/ci.yml`: jobs `linux-gcc` (GCC/Ninja, CLI, xvfb snapshot, pinned
  `pluginval v1.0.3` lvl 10, `vst3validator` из `vst3sdk v3.7.11_build_10`), `windows-msvc`
  (VS2022 x64, `moduleinfo.json`, `dumpbin` exports/static CRT, CLI, `pluginval`/`vst3validator`,
  Setup/Portable/SHA-256), `macos-universal` (Xcode, `lipo`, CLI arm64, ad-hoc codesign,
  `auval -v aumf Vspa Fedr`, `pluginval`/`vst3validator`, `package_macos.sh`).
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

## 5. UI главной консоли и шторки `ADVANCED` в полише `7C.3`, CLI-контракт

- Окно фиксированное `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), масштабы
  `85/100/115/130/150%` только через `setSize`; `highResamplingQuality` везде, `0` low/medium
  resampling, `0` `beginTransparencyLayer`; 5-ступенчатый кроссфейд `PedalFaceplate`
  (`simd::mix16_u8`), physical-DPI `SpriteMipCache`.
- **`A↔B copy`**: иконка `assets/icon_copy.png` (`64×64`, растрирована из `user/pedal/21-iconoir-copy.svg`),
  bbox `[142,126.5,18,18]`, клик-зона `[138,122,26,27]`; клик копирует активный слот в неактивный
  без смены активного слота/параметров/`presetDirty`; тултип `Copy A → B` / `Copy B → A` через
  `fromUTF8`; hover-ореол и `180 ms` flash-таймер, останавливающийся при `0`.
- **PresetBrowserPopover**: встроенный компонент в окне (`0` modal loops), карточка
  `[260,92,440,340]` строго по центру под капсулой пресетов (`x=260`, `y=92`, `capsule bottom=82`),
  скругление 10, графит `#161310`, двойная латунная рамка `#C5A265`/`#8C6A3F`, мягкая тень; левая
  колонка `148 px` (`All`, 5 заводских фильтров `Grand Baritone`, `Cello & Vocal`, `Cathedral Organ`,
  `Bright Aether`, `Hybrid`, разделитель, `User` с бейджем числа); правая колонка `292 px` (11 строк
  по 28 px, колесо мыши, тонкий латунный скроллбар, hover, активный пресет amber-акцент + галочка,
  `×` при hover на `User` → `PresetManager::deleteUserPreset`); клик по пресету загружает и закрывает,
  вне карточки/`Esc`/повторный клик по капсуле закрывают.
- **SettingsPopover**: встроенный компонент справа под шестерёнкой, карточка `[632,92,282,376]`
  (right `914`), тот же стиль; секция `INTERFACE`: `UI Scale` — отдельная полноширинная строка из
  5 скруглённых кнопок `85/100/115/130/150%` (`46×26 px`, зазор `5 px`, радиус `4.8 px`, шрифт
  `11.8 px bold`, подпись `11.5 px`), переключатели
  `Tooltips`, `Reactive Pedal Glow`, `Directional Shadows` (сохраняется в состоянии плагина как
  `shadowsEnabled`); `WORKFLOW & MIDI`: `Mix Lock`, `Clear All MIDI CC (N)` (неактивен при `0`),
  `Open User Presets Folder` (`revealToUser`); `UTILITY`: `Reset to Init Preset`, `About VESPERA`;
  закрывается кликом вне, `Esc`, повторным кликом по шестерёнке.
- **SavePresetOverlay**: scrim `0.58`, карточка `[260,220,440,180]`, `TextEditor` (max 64 символа,
  фон `#0F0D0B`, каретка honey), `Cancel/Save`, `Enter`=Save (`<current> User` по умолчанию),
  `Esc`/клик вне карточки=Cancel; сохраняет через `PresetManager::saveUserPreset`; без нативных окон.
- **Context-меню**: остались два `PopupMenu` (`MIDI Learn`) — правый клик параметра и
  `SYS_MIDI_CHANNEL`; оба стилизованы `VesperaLookAndFeel` и позиционируются через
  `withTargetScreenArea(localAreaToGlobal(...))`.
- **Тени**: `pedal_shadow.png` (`1536×1536`, AO `(+2,+3)` α`0.78` σ`5` + cast `(+14,+18)` α`0.62`
  σ`12` canvas, свет 135°, нулевые границы), `knob_pedal_shadow.png`/`knob_brass_shadow.png`
  (`384×384`, окно `96×96` canvas, α`0.50`/`0.40`); статичны; `PedalFaceplate` вклеивает тень в
  5 RGB-композитов под плитой; крутилки/MIX-OUT блитят до поворота; тень `VOICING` масштабируется
  `96 × voicingDiameter/56 = 75.43 px`; dirty-rect `knobDirtyPx/jackDirtyPx` (`pad=16`).
- **Halo**: `drawSoftKnobHalo()` — 16-стоповый радиальный градиент: плоское ядро до `spriteRadius`
  с `A = 0.34` hover / `0.42` drag (для `MIX/OUT` и `AdvancedControlCell` `0.30`/`0.38`), снаружи
  `A·exp(-3.4 u²)` с `u=(r-spriteRadius)/(R_outer-spriteRadius)`, `R_outer = spriteRadius+14`,
  строгий `0.0` при `u=1`; `gHaloIntensityScale = 0.40f` (педаль/`VOICING`, 40% от `7C.2`) и
  `gBrassHaloIntensityScale = 0.25f` (`MIX/OUT`/`ADVANCED`, 25%, `brass=true`), test-hooks
  `setHaloIntensityScale()`/`setBrassHaloIntensityScale()`; `VOICING` имеет hover-state; `snapshot peak =
  19.87/13.11/13.12 luma` (knob/jack/cell).
- **HARMONY highlight**: `assets/harmony_labels_highlight.png` (`324×120`, 3 кадра `108×120` для
  `RAW`/`ADAPT`/`LOCK`, нулевые границы) из `user/pedal/vespera_frame_v1.png`; в `PedalControls`
  только чистая текстура + кадр активного режима (тёмный scrim `0.28` удалён в `7C.3`); snapshot
  active-vs-inactive `+33.1..+46.6 luma`, selftest `+21.7..+52.2 luma`.
- **FEDOROV hover**: `fedorov_logo_glow.png`/`fedorov_logo_mask.png` (`314×90`, hover rect
  `[31,42,157,45]`, нулевые границы) из `console_plate_clean.jpeg`; в `TopConsoleBar` hover-курсор
  `PointingHandCursor`, тултип `About VESPERA`, мягкий glow `0.46` + mask `0.40`; idle рендер
  восстанавливается байт-в-байт.
- **ADVANCED word**: `advanced_word_glow.png`/`advanced_word_mask.png` (`232×80`, rect
  `[423,680,116,40]`), альфа строго `0` по всем 4 границам; `drawSpriteAlpha` glow `0.42/0.55`,
  mask `0.38/0.55`. **Тики**: 2-проходные bloom/core, контраст `149.6 luma`, dirty ratio `0.0238`.
  **Шеврон**: `160 ms` smoothstep, перерисовка `[320,678,320,42]`, idle-рендер байт-в-байт.
- **AboutOverlay**: карточка `[120,56,720,608]` с заголовком `VESPERA` (`39 px`), подзаголовком
  `LUTHIER RESONATOR & AETHER · by FEDOROV` (`15.5 px`), секциями `THE SOUND` (`WARMTH & CHAMBER`,
  `STRINGS & HARMONY`, `AETHER`) и `THE AESTHETIC` (`13.8 px`, заголовки секций `13.5 px`),
  футером `VESPERA v1.1.0 · FEDOROV · GNU GPLv3` (`12.8 px`) и кнопкой `Close` (`12.5 px`);
  developer-жаргон отсутствует.
- **`AdvancedDrawer`**: `y=360..720`, `170 ms` slide, 5 вкладок, 36/36 контролов (29 Float, 6 Choice,
  `SYS_MIDI_CHANNEL`), `SpotlightOverlay`, `ChromaAstrolabe`, `MidiCcMapPanel`.
- **`MidiCcRouter`**: lock-free `audioTargetNorm_/ccSeq_/syncedSeq_`, сглаженный (`tau≈8 ms`)
  `applyAudioTargets()` в `processBlock` (offline-safe), message-thread жесты/`UndoManager`/`Timer
  50 ms`, очистка `midiMessages` в `processBlock`.
- CLI: `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`,
  `--hibernation-memory-test`, `--aether-zip-test`; `vespera_ui_snapshot` — 23 self-tests,
  `--audio-wcet-bench`, `--perf-bench`, `--hidpi-parity-test`, `--slide-close-ghosting-test`,
  `--iter7c3-previews`.

## 6. Валидация `validate_iter_7d.py` и результаты

- `src/scripts/validate_iter_7d.py` → `docs/iterations/iter_7d/plots/validation_iter_7d.json`:
  **21 PASS / 0 FAIL** (`all_pass=true`, версия `1.1.0`): `version_1_1_0_everywhere`,
  `assets_le_6mib` (`3.3414 MiB`), `ui_snapshots_v110_suite_23_selftests` (23/23, статус
  `VESPERA v1.1.0 · 48 APVTS · Stereo`), `gui_idle_zero_cpu` (`0` repaint),
  `ui_7c3_halo_40_25_and_harmony_no_scrim`, `ui_7c3_settings_about_and_paint_hygiene`,
  `docs_media_ui_screenshots_v110_fresh`, `dsp_cli_7b_v110_full_regression` (48 APVTS, RT-alloc 0,
  null 0.0, silence < -120 dBFS, limiter <= -0.09 dBFS, multi-SR, hibernation/offline/memory,
  ragged, aether-zip, WCET), `dsp_isolation_and_strict_sse2_cfwr`, `portability_msvc_and_arm64_audit`,
  `utf8_source_audit_zero`, `no_modal_loops_in_vst3`, `english_public_facade_zero_cyrillic`,
  `github_actions_ci_yaml_valid`, `packaging_scripts_syntax_and_macos_zip_contract`,
  `local_v110_windows_packages_and_sha256sums`, `windows_mingw_v110_cross_build_hygiene`,
  `windows_system_deploy_v110_md5_no_duplicate`, `sdd_sync_spec_changelog_todo`.
- 7C.3 UI: halo `40%` pedal / `25%` brass (peaks `19.87/13.11/13.12 luma`), `HARMONY` без scrim,
  `SettingsPopover [632,92,282,376]` кнопки `46×26` radius `4.8`, `AboutOverlay [120,56,720,608]`
  кегли `39/15.5/13.5/13.8/12.8/12.5`; тени/VOICING/browser/context-меню без регрессий.
- Локальные пакеты `v1.1.0` в `dist/` (gitignored): Setup `11 620 481 B` SHA-256 `e8412b7a…`,
  Portable `12 622 652 B` SHA-256 `a1820751…`, Demo `11 874 074 B` SHA-256 `743259eb…`;
  `SHA256SUMS.txt` с голыми именами (3× `OK`); MinGW fallback без `moduleinfo.json`.

## 7. Текущая граница: что отсутствует в git-репозитории

- `dist/` (локальные пакеты `v1.1.0`), `build_linux/`, `build_win/`, `build_msvc/`, `build_macos/`,
  `external/`, `.venv/`, `.temp/` — gitignored; артефакты воспроизводятся `package_release.sh`,
  `package_macos.sh` и CMake.
- `user/` — read-only материал Заказчика, исключён из git (`.gitignore`) и из релизных пакетов.
- `docs/iterations/iter_7d/` содержит отчёт, JSON валидатора (21 PASS), `ui_1_1_0_snapshot.json` и
  свежие снимки `v1.1.0`; `docs/iterations/iter_7e/iter_7e_report.md` фиксирует CI run `53214973752`
  (3/3 PASS), фиксы 7E и публикацию релиза.
- GitHub Release `v1.1.0` опубликован (тег `v1.1.0`, `--latest`, 5 ассетов): `Win64_Setup.exe`
  `5 243 384 B` SHA-256 `56a495e8…`, `Win64_Portable.zip` `9 197 342 B` SHA-256 `7f8a6a5a…`,
  `macOS_Universal.zip` `34 572 630 B` SHA-256 `c805384e…`, `Demo_Audio.zip` `11 874 074 B`
  SHA-256 `743259eb…`, `SHA256SUMS.txt` (4× `OK`); MSVC/macOS артефакты собраны в CI
  (Linux/Windows/macOS 3/3 PASS: `pluginval` lvl 10, `vst3validator` 47/47, `auval -v aumf Vspa Fedr`).
