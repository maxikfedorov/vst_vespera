# Changelog

Все значимые изменения проекта VESPERA by FEDOROV документируются в этом файле.
Формат основан на Keep a Changelog; до релиза `1.0.0` изменения накапливаются в `[Unreleased]`.

## [Unreleased]

### Added — Итерация 2A (Фаза A: Python-прототип `WARMTH + CHAMBER`, RFC 2B)

- Добавлен эталонный Python-прототип `src/scripts/proto_warmth_chamber_2a.py` (48 полей `ParameterSnapshot`, 14 активных параметров Полюса A ч.1 + `SYS_MIX`/`SYS_OUTPUT`/`SafetyLimiter`): `WARMTH Stage 1` (Hammer Felt matched-pole LPF `a=1-exp(-2π fc/sr)`, микро-компрессия, 2× HIIR 125 dB 10 коэф. + Class-A triode ADAA1 `g=1+1.8x^1.5`, `b=0.15+0.13·bias^0.75`, RMS gain comp, DC block 15 Hz, fade-to-unity); `CHAMBER` (16 parallel TPT/ZDF SVF с точными таблицами `PIANO/CELLO/ORGAN`, `Q_DSP`-ограничения, A0/`ADV_FHOLE_AIR`, voicing formant EQ, mono-excitation + positive panning `cos/sin θ`, feedback BPF 220–1400 Hz с задержкой 5.5 ms, tanh ADAA1 и RMS-лимитером `G<0.92`, Dynamic Anti-Boxiness Guard 180–400 Hz, Mid anchor LR4+LR4+LR2); `Opto T4B` (attack 10 ms, release 60/800 ms, knee 8 dB, Pre/Post); 6 базовых пресетов `P1..P6`.
- Добавлен `src/scripts/validate_iter_2a.py` и артефакты `docs/iterations/iter_2a/plots/validation_iter_2a.json`, `chamber_modal_fr_and_voicings_2a.png`, `warmth_adaa1_snar_and_opto_2a.png`, `perceptual_dry_vs_wet_2a.png`: **14 PASS / 0 FAIL** — alias-SNAR `80.482 dB` (H2 `-23.93 dB`, H3 `-29.82 dB`), chromatic spread `4.486 dB`, feedback pre `+1.407 dBFS`/post `-0.176 dBFS`/DC `-101.1 dBFS`, mono coloration `0.0141 dB` / Side `-47.73 dB`, unity `0.0`, Multi-SR `0.355 dB`, dead-control 14/14 (min `0.003494`), T2 growth `+0.024..+0.115` / K02 T3 `-0.0078`, Sharpness `0.5346 Acum`, Roughness `0.3733 Asper`, Fluctuation `0.0253 Vacil`, voicing pairwise `2.92..8.02 dB` median.
- Сгенерировано 24 audition WAV (float32, RMS `-20 dBFS`, peak ceiling `-1 dBFS`) в `data/iter_2a/audition/` (gitignored): dry vs P1..P6 на Kasper `03 Triads`, `04 Scale`, `05 Doodle #1`, `Cm(add9)` dry/P1 и один `FeedbackBloom_sustain_E2.wav`; Kasper DI использованы строго read-only из памяти.
- Измерено сравнение `SYS_MIX=50%` на активном P1: линейный кроссфейд `-23.684 dBFS` против `cos/sin` `-20.674 dBFS` (`+3.010 dB` паразитный горб), correlation dry/wet `0.7542`; в RFC 2B принят когерентный линейный кроссфейд.
- Написан C++20/SSE2 RFC `docs/iterations/iter_2a/iter_2a_rfc_2b.md` с точными таблицами 16 мод, раскладкой `4×__m128` для `chamber_stage.h`, 2× HIIR `<10>` для `warmth_stage.h`, CPU-бюджетом и списком гейтов 2B; обновлены `docs/SPEC.md`, `TODO.md`, `CHANGELOG.md`, отчёт `docs/iterations/iter_2a/iter_2a_report.md`.

### Added — Итерация 1B (`v0.1.0`, C++20 / JUCE 7 каркас)

- Создан `CMakeLists.txt` (`project(Vespera VERSION 0.1.0)`): C++20, единые флаги SSE2 `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` без AVX2/native tuning; цели `vespera_dsp` (STATIC, без JUCE/файлового I/O, HIIR include-only), `vespera_wavio`, `VesperaAssets` (`juce_add_binary_data` для `assets/*.ttf` и `assets/*.png`), `VesperaPlugin`, `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3` / `Vespera_Standalone` (без modal loops, `VST3_AUTO_MANIFEST FALSE`, splash/report app usage off, MinGW `-static`, `strip --strip-unneeded`).
- Добавлен `src/dsp/parameter_registry.h`: `enum class Param : uint8_t` (48), `ParamSpec` с точными строками `PARAMETER_REGISTRY.md` (Display Name, тип, диапазон/опции, default, skew, choice labels), 7 log-osей, `ParameterSnapshot` (`alignas(64)`) и `makeDefaultSnapshot()`.
- Реализован `VesperaEngine` (`src/dsp/vespera_engine.*`): 0 аллокаций/мьютексов в `processBlock`, RAII `ScopedNoDenormals` (MXCSR FTZ+DAZ), Hard-Bypass с 8-мс complementary crossfade и побитовым копированием, Zero-Idle Hibernation (`2.0 s` тишины, 0-сэмпловое пробуждение), сглаженный `ADV_INPUT_TRIM`, заглушки активных полюсов с `std::isfinite`-санитайзером, равномощный `SYS_MIX`, `SYS_OUTPUT`, `SafetyLimiter` (колено `0.80`, потолок `-0.1 dBFS`), lock-free `alignas(64)` телеметрия.
- Добавлен JUCE 7 каркас: `src/processor/parameter_layout.*` (автоматическая регистрация 48 APVTS из `kParamSpecs`, log-skew для 7 осей), `plugin_processor.*` (`acceptsMidi() == true`, один снимок `ParameterSnapshot` на блок, state через APVTS `ValueTree`), `plugin_editor.*` (фиксированный `960×720`, палитра VESPERA, вшитые шрифты `EBGaramond12-Bold` / `UISans-Regular` / `UISans-Bold`, non-ASCII только через `fromUTF8`/UTF-8 escapes), `src/ui/vespera_look_and_feel.*`.
- Добавлены CLI: `vespera_cli` (`--dump-params`, `--in/--out [--param ID=VAL]` с числовыми и текстовыми метками, `--null-test`, `--silence-test`, `--rt-alloc-test` с глобальным `operator new` hook, `--multi-sr-test` 25 комбинаций + RTF, `--hibernation-test`, `--limiter-test`), `vespera_ui_snapshot` (`960×720` PNG + JSON).
- Собраны Linux Release (`build_linux/`) и Windows x64 Release (`build_win/`): `Vespera.vst3` 6.5 MiB и `Vespera.exe` 7.6 MiB; 0 MinGW DLL, ровно 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), stripped, без modal loops в VST3; задеплоено в `C:\Program Files\Common Files\VST3\Vespera.vst3` (MD5 `64482f9b89c68233d39f3dab167c7094`, per-user дубль отсутствует).
- Добавлен `src/scripts/validate_iter_1b.py` и артефакты `docs/iterations/iter_1b/plots/validation_iter_1b.json`, `ui_snapshot_1b.png`: **15 PASS / 0 FAIL** (registry 48/48, rt_alloc_zero, null_test_bitexact на 7 синтетических WAV + Kasper DI, silence_sweep -1000 dB, limiter -0.100 dBFS, multi-sr 25/25, hibernation speedup 6.46×, UI snapshot 960×720, utf8/dsp-isolation/sse2/modal guards, Windows build/deploy).
- Точечные правки 1A: исправлена путаница ролей `VOICING` в `audit_iter_0.py` и `cv_audit_iter_0.json` (`PIANO=(1482.22,962.05)`, `CELLO=(1536.38,938.92)`, `ORGAN=(1590.13,962.32)`), уточнены fade-to-zero/fade-to-unity tapers `CORE_CHAMBER`, `CORE_PEDAL`, `CORE_WARMTH` в Мастер-RFC и `TODO.md`; `vespera_eval.mono_compat_1_3_oct` дополнен `spectral_coloration_max_db`, `folddown_mean_db`, `uncorr_norm_max_db`, `side_to_mid_below_120hz_db` (калибровка 1A осталась 17/17 PASS).
- Выполнена EDA 7 пользовательских DI `user/gtr_audio/BaritoneGuitar_DI_Kasper/` (read-only) и дописана секция `customer_di_eda` в `docs/iterations/iter_0/plots/audio_eda_iter_0.json`: 6 файлов dual-mono (L/R corr `1.000000`), `01 Demo` — истинное стерео (`0.924880`), сохранены Peak/RMS/Crest и доли `<65 Hz` / `180–400 Hz`.
- Синхронизированы `docs/SPEC.md` (As-Is v0.1.0, 7 разделов, 71 строка), `TODO.md` (удалён `1B`, следующий шаг `2A`), `CHANGELOG.md`, отчёт `docs/iterations/iter_1b/iter_1b_report.md`.

### Added — Итерация 1A (Фаза A, без боевого C++)

- Написан Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`, устраняющий противоречия `RESEARCH_DSP.md` и `RESEARCH_ACOUSTIC.md` и фиксирующий 6 решений Архитектора:
  - `AETHER`: `Bass Ratio < 0.70`, `Treble Ratio > 1.15` (теплота низа — `CHAMBER + WARMTH`, `T2 ∈ [0.40, 0.65]`);
  - $A_0$ виолончели `82–104 Hz`; 0-ms атака `WARMTH Stage 1` и параллельные слои `CHAMBER`/`STRINGS`;
  - регистровая маска Барка в `STRINGS`: в `C2–G2 (65–98 Hz)` терции/секунды/септимы подавляются `>= 12 dB`, надстройки раскрываются выше `A2 (110 Hz)`;
  - точные Weber–Fechner tapers 6 `CORE_*` ручек, таблица всех 48 полей `ParameterSnapshot` (`std::array<float,48>`, `enum class Param : uint8_t`, log-skew флаги), сквозной C++20-граф модулей `src/dsp/*` для `1B..4B` и черновой контракт 14 заводских пресетов по 5 категориям;
  - UI-фиксы Итерации 0: бюджет `assets/ <= 6.0 MiB`, маска эф по `glow_v4 - v1`, углы `VOICING` от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO/CELLO/ORGAN`.
- Создан оффлайн-модуль «Искусственное ухо» `src/scripts/vespera_eval.py` (чистый `numpy/scipy/soundfile`):
  - Домен A (ISO 3382-1): `schroeder_edc`, `iso3382_metrics` (EDT/T20/T30, EDT/T30, C80, Bass/Treble Ratio, IACC early/late), `mono_compat_1_3_oct`;
  - Домен B: `sharpness_din` (DIN 45692:2009, стационарная модель Zwicker), `roughness_plomp_levelt`, `fluctuation_strength`, `tristimulus` + Odd/Even, `spectral_centroid`, `tail_sfm`, `hnr_db`, `audio_stats`, `chromatic_180_400_spread_db`, `sweep_snar_db`.
- Проверена совместимость `mosqito 1.2.1` с `numpy 2.0.2` в изолированном `/tmp`-каталоге (импортируется и считает); в обязательный CI не включён, `.venv` не изменялся.
- Создан и прогнан `src/scripts/validate_iter_1a.py`: **17 PASS / 0 FAIL**; артефакты `docs/iterations/iter_1a/plots/validation_iter_1a.json`, `iter_1a_eval_calibration.png`; калибровка на экспоненциальном IR `T60=4.0 s` (`EDT 4.0046`, `T30 3.9897`, отношение `1.0037`), стерео-IACC/моно, Sharpness `×3.042`, Roughness `×6.279`, Тристимулус чёт/нечет, `registry_48_parity` (48/48, 0 расхождений) и baseline всех 7 синтетических WAV.
- Синхронизированы `AGENTS.md` и `docs/MANIFEST.md` (бюджет `assets/ <= 6.0 MiB`, `user/gtr_audio/`, контракт `Bass Ratio < 0.70` / `Treble Ratio > 1.15`), `docs/SPEC.md` (As-Is, 7 разделов, 81 строка), `TODO.md` (удалён `1A`, добавлены UI-фиксы в `5A`), `CHANGELOG.md`, отчёт `docs/iterations/iter_1a/iter_1a_report.md`.

### Added — Итерация 0

- Инициализирован Git-репозиторий VESPERA на ветке `main`; добавлен `.gitignore` для `external/`, `build_*/`, `dist/`, `.venv/`, `.temp/`, `data/iter_*/`, `data/test_inputs/*.wav`, `user/media/`, `user/pedal/*` и всех аудиофайлов внутри `user/`.
- Перенесена и адаптирована под VESPERA проверенная инфраструктура FEDOROV:
  - `cmake/toolchain-mingw-w64-x86_64.cmake` (MinGW-w64 posix, строго SSE2 `-mfpmath=sse -msse2`, статическая линковка) и `cmake/mingw_win_shim/Windows.h`;
  - `docs/runbooks/toolchain_wsl2_mingw.md`, `docs/runbooks/ui_juce7_hidpi_rules.md`;
  - `src/scripts/bootstrap_deps.sh` (пины JUCE `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`, HIIR `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d`; NAM/Eigen/AudioDSPTools не подключаются);
  - `src/scripts/bootstrap_env.sh`, `requirements.txt` (Python 3.10+, numpy/scipy/matplotlib/soundfile/Pillow/fontTools);
  - `src/scripts/deploy_vst3.sh` (адаптирован под `Vespera.vst3`, проверка Ableton/MD5/per-user дубля).
- Скопированы общие ассеты бренда в `assets/`: `EBGaramond12-*.ttf`, `UISans-*.ttf`, `icon_undo.png`, `icon_redo.png`, `icon_lock_closed.png`, `icon_lock_open.png`, `fs_button.png`.
- Выполнены `bootstrap_deps.sh` и `bootstrap_env.sh`; проверены `cmake`, `ninja`, `g++`, `x86_64-w64-mingw32-g++`, `makensis`, `windres`, `.venv/bin/python`.
- Добавлен числовой CV-аудит `src/scripts/audit_iter_0.py` и артефакты `docs/iterations/iter_0/plots/cv_audit_iter_0.json`, `iter_0_cv_audit.png`, `fhole_left_mask.png`, `fhole_right_mask.png`: форматы, альфа-канал, 6 отверстий ручек, гайка `HARMONY`, `VOICING` + 3 белые точки с проверкой симметрии дуги, кольца футсвичей, LED-линзы, контуры обеих эф, субпиксельная регистрация `vespera_frame_glow` и аудит `background_v1` (19 PASS / 0 FAIL).
- Добавлен генератор детерминированного синтетического баритонового корпуса `src/scripts/generate_test_inputs.py` (7 WAV 48 kHz float32 в `data/test_inputs/`) и EDA-отчёт `docs/iterations/iter_0/plots/audio_eda_iter_0.json` (36 PASS / 0 FAIL; EDA пользовательских DI готова, папка `user/gtr_audio/` пуста).
- Добавлены SDD-документы: `docs/SPEC.md` (As-Is, 7 разделов), `TODO.md` (дорожная карта `1A..6`), `CHANGELOG.md`, отчёт `docs/iterations/iter_0/iter_0_report.md`.
