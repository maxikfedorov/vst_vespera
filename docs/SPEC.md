# VESPERA — As-Is спецификация репозитория (v0.1.0, Итерация 1B)

Статус: завершены Итерации `0`, `1A` (Мастер-RFC + «Искусственное ухо») и `1B` (C++20 / JUCE 7 каркас `v0.1.0`).
Документ строго **As-Is**: описывает только то, что реально существует в репозитории и собрано сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.1.0`.
- Проектные документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (канонический реестр 48 параметров), `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`, Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`.
- Реализован **рабочий стерео-каркас**: 48 APVTS ID, `vespera_dsp` (реестр + `VesperaEngine`), минимальный JUCE 7 процессор/редактор `960×720`, `vespera_cli`, `vespera_ui_snapshot`, Windows x64 VST3/Standalone.
- Боевые DSP-модули `WARMTH`, `CHAMBER`, `STRINGS`, `ML Harmony Brain`, `AETHER` в `1B` представлены конечными заглушками активных полюсов; их реализация — в `2B–4B`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.1.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`), `vespera_engine.h/.cpp` (без JUCE/файлового I/O; подключает `external/hiir` include-only).
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`; `src/ui/vespera_look_and_feel.h/.cpp`.
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`, `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`, `validate_iter_1b.py`.
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`; `docs/runbooks/*`; `assets/` (4 TTF + 5 PNG, вшиваются через `juce_add_binary_data(VesperaAssets ...)`).
- `docs/iterations/iter_0/`, `docs/iterations/iter_1a/`, `docs/iterations/iter_1b/` (отчёты, RFC, JSON-валидации, PNG-снапшот/график).

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`; AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`.
- Зависимости: `external/JUCE` `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`, `external/hiir` `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d` (NAM/Eigen/AudioDSPTools не подключены).
- Linux Release (`build_linux/`, gitignored): `vespera_dsp` (STATIC), `vespera_wavio` (STATIC), `VesperaPlugin` (STATIC), `vespera_cli`, `vespera_ui_snapshot` (только этот таргет имеет `JUCE_MODAL_LOOPS_PERMITTED=1`), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, toolchain MinGW-w64 posix): `Vespera_VST3` и `Vespera_Standalone`; `-static`, пост-сборка `x86_64-w64-mingw32-strip --strip-unneeded`; `VST3_AUTO_MANIFEST FALSE`; `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_REPORT_APP_USAGE=0`, `JUCE_WEB_BROWSER=0`, `JUCE_USE_CURL=0`.
- Проверено: `Vespera.vst3` — `0` MinGW DLL (`libstdc++`, `libgcc_s`, `libwinpthread`), ровно 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), debug/symtab-секции отсутствуют; `Vespera.exe` также без MinGW DLL.
- Системный деплой: `C:\Program Files\Common Files\VST3\Vespera.vst3`; MD5 совпадает с `build_win/.../Vespera.vst3` (`64482f9b89c68233d39f3dab167c7094`), per-user дубль в `AppData\Local\Programs\Common\VST3\Vespera.vst3` отсутствует.

## 4. C++20 DSP-каркас и 48 параметров

- `parameter_registry.h`: `enum class Param : uint8_t` (0..47), `constexpr std::array<ParamSpec, 48> kParamSpecs` с ID, Display Name, типом, диапазоном/опциями, default, `logarithmic` (7 осей: `CORE_STRETCH`, `ADV_STR_DECAY`, `ADV_STR_BRIGHTNESS`, `ADV_AETH_LOW_DECAY`, `ADV_AETH_AIR_FREQ`, `ADV_ML_ADAPT_SPEED`, `ADV_SUB_ANCHOR_HZ`), `choiceLabels`, точными строками реестра; `struct alignas(64) ParameterSnapshot { std::array<float,48> values; }` + `makeDefaultSnapshot()`.
- `VesperaEngine` (`src/dsp/vespera_engine.*`): стерео/моно, `0` аллокаций/мьютексов/syscalls в `process`, `ScopedNoDenormals` (RAII MXCSR `FTZ+DAZ`), `0` JUCE-заголовков.
- Hard-Bypass: при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` выполняется `8 ms` complementary crossfade и побитовое `out[ch][n] == in[ch][n]`; `null-test` на 7 синтетических WAV и Kasper DI даёт `max_abs_diff == 0.0`.
- Zero-Idle Hibernation: после `2.0 s` тишины (`|x| < 1e-6` на входе и выходе) `sleeping = true`, пропуск DSP; пробуждение за `0` сэмплов при `|x| >= 1e-6`.
- Активный тракт `1B`: сглаженный `ADV_INPUT_TRIM` → конечная заглушка активных полюсов (`std::isfinite` санитайзер) → равномощный `SYS_MIX` (`cos/sin`) → `SYS_OUTPUT` (`-24..+12 dB`) → `SafetyLimiter` (колено `0.80`, потолок `-0.1 dBFS`, отключён в hard-bypass).
- Lock-free атомарная телеметрия: `inputPeakDb`, `outputPeakDb`, `sleepTransitions`, `wakeTransitions`, `nonFiniteCount`, флаги `sleeping/bypassLatched` (`alignas(64)`).
- APVTS: 48 параметров в `src/processor/parameter_layout.cpp` из `kParamSpecs` (log-skew через `setSkewForCentre(sqrt(min*max))`, choice-лейблы через `juce::String::fromUTF8`); `acceptsMidi() == true`; `processBlock` снимает `ParameterSnapshot` один раз за блок; состояние сохраняется через `APVTS ValueTree` XML.

## 5. UI и CLI контракт `v0.1.0`

- `VesperaAudioProcessorEditor`: фиксированный `960×720` (`setConstrainer(nullptr); setResizable(false,false); setSize(960,720); jassert(!isResizable())`), палитра обсидиан `#151311`, орех `#261A13`, латунь `#C5A265`, слоновая кость `#E8DCC8`; вшитые шрифты `EBGaramond12-Bold`, `UISans-Regular`, `UISans-Bold`; все не-ASCII строки через `fromUTF8`/UTF-8 escape-последовательности (`utf8_source_audit == 0`), без таймеров (0% GUI CPU в покое).
- `vespera_ui_snapshot --out <png>`: рендерит `docs/iterations/iter_1b/plots/ui_snapshot_1b.png` `960×720` и печатает JSON (`width`, `height`, `resizable=false`, `pixel_std=24.53`, `fonts`, `status_utf8`, `splash_screen=false`, `pass=true`).
- `vespera_cli`: `--dump-params` (48 записей с точными строками реестра), `--in/--out [--param ID=VAL]` (PCM16/24/32/float32/mono/stereo → float32 WAV; для choice/bool принимаются и числовые, и текстовые метки), `--null-test`, `--silence-test`, `--rt-alloc-test`, `--multi-sr-test`, `--hibernation-test`, `--limiter-test`.

## 6. Валидация Итерации 1B и обновлённые метрики

- `src/scripts/validate_iter_1b.py` → `docs/iterations/iter_1b/plots/validation_iter_1b.json`: **15 PASS / 0 FAIL**:
  - `registry_cpp_vs_md_48`: 48/48 ID, 0 пропусков/расхождений (Display Name, тип, диапазон/опции, default, skew, log-флаги, choice labels), 7 log-осей;
  - `rt_alloc_zero`: `0` аллокаций за 64 блока / 32768 сэмплов активного тракта;
  - `null_test_bitexact`: `max_abs_diff = 0.0` на всех 7 синтетических WAV и `Kasper - 01 Demo.wav` (44.1 kHz, stereo isolation true);
  - `silence_sweep_lt_minus120`: `worst_peak_db = -1000`, `max_abs_dc = 0`, `non_finite = 0`;
  - `limiter_ceiling_ok`: вход `+12 dBFS` → выход `-0.1000 dBFS` (`<= -0.09`), `0` NaN/Inf;
  - `multi_sr_25_25`: `25/25` комбинаций (`44.1/48/88.2/96/192 kHz` × `16/64/512/2048/4096`) конечны; `RTF @ 48k = 0.00054` (`<0.015`), `@ 96k = 0.00109` (`<0.030`);
  - `hibernation_ge_3x`: `sleep_transitions = 1`, `wake_transitions = 1`, `speedup = 6.46×` (`>=3`), `zero_sample_wake = true`, `denormal_tail_cpu_ratio = 1.001` (`<1.05`);
  - `ui_snapshot_960x720_nonblank`: `960×720`, `resizable=false`, PNG `960×720` (`std 24.52`), 3 шрифта, `splash_screen=false`;
  - `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3` — PASS;
  - `windows_vst3_build` (0 MinGW DLL, 3 экспорта, stripped) и `windows_deploy_md5_no_duplicate` — PASS.
- Итерация 1A после правок: `vespera_eval.mono_compat_1_3_oct` теперь возвращает `spectral_coloration_max_db`, `folddown_mean_db`, `uncorr_norm_max_db`, `side_to_mid_below_120hz_db` (и legacy-алиасы); `validate_iter_1a.py` — **17 PASS / 0 FAIL** (идентичный IR: coloration `0.0 dB`, fold-down `+6.0206 dB`; некоррелированный: coloration `1.338 dB`, fold-down `3.068 dB`).
- EDA пользовательских DI (`docs/iterations/iter_0/plots/audio_eda_iter_0.json`, секция `customer_di_eda`, `status: ANALYSED`, 7 WAV Kasper 44.1 kHz/16-bit/stereo): длительности `29.6..216.0 s`; Peak `0.0 dBFS` у всех (клиппинг-риск в исходниках), RMS `-25.19..-17.64 dBFS`, Crest `17.64..25.19 dB`; `<65 Hz` `1.67..8.79%`, `180–400 Hz` `23.37..55.68%`; L/R корреляция `1.000000` у 6 файлов (`02 Tones`, `03 Triads`, `04 Scale`, `05–07 Doodle` — dual-mono) и `0.924880` у `01 Demo` (истинное стерео/обработка); `side_rms_db_rel_mid` сохранён.

## 7. Известные ограничения текущего состояния

- Активные DSP-модули `WARMTH/CHAMBER/STRINGS/ML Harmony Brain/AETHER` в `1B` пока не реализованы: активный тракт проходит через unity-заглушку с санитайзером, поэтому `vespera_cli --in/--out` на дефолтных параметрах даёт тракт `Input Trim → Mix → Output → SafetyLimiter`.
- `SafetyLimiter` меморилесс (без attack/release-огибающей), колено `0.80`, жёсткий потолок `-0.1 dBFS`; применяется также во время 8-мс перехода bypass, но не в защёлкнутом hard-bypass.
- `mono_compat_1_3_oct` использует нормировку `Mid_sum=(L+R)` к `0.5*(P_L+P_R)`; для `L==R` `folddown_mean_db = +6.02 dB`, для ортогонального стерео `+3.01 dB`; остаточная окраска измеряется после вычитания среднего сдвига.
- `user/gtr_audio/BaritoneGuitar_DI_Kasper/` содержит 7 пользовательских DI (read-only, gitignored); реальная EDA выполнена, но baseline/calibration `validation_iter_1a.json` по-прежнему построены на синтетике.
- Пресеты, `AdvancedDrawer`, `Chroma Astrolabe`, `MidiCcRouter`, `AETHER`-хвост и все боевые DSP-инварианты (#4-#10 на реальных модулях) появятся в итерациях `2A..5B`.
- `mosqito 1.2.1` не установлен в `.venv`; эталоны «Искусственного уха» — собственные реализации формул Zwicker/DIN 45692, Plomp–Levelt и Fluctuation Strength.
