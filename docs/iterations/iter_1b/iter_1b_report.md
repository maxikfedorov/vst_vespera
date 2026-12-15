# Отчёт Итерации 1B — C++20 / JUCE 7 каркас VESPERA (`v0.1.0`), 48 APVTS ID, CLI, UI snapshot и Windows VST3

## 1. Executive Summary

Итерация `1B` выполнена в **Фазе B**: создан боевой каркас `v0.1.0` (без боевых DSP-модулей `2B–4B`),
заморожены 48 APVTS ID, собраны Linux CLI/снимок и Windows x64 VST3/Standalone, выполнен системный деплой
VST3 в `C:\Program Files\Common Files\VST3\Vespera.vst3`. Точечные правки 1A и EDA реальных DI Kasper
выполнены; `user/` не изменялся, vision не использовался.

| Гейт | Статус | Ключевые цифры |
| :--- | :---: | :--- |
| `registry_cpp_vs_md_48` | **PASS** | `48/48` ID; `0` пропусков/расхождений Display Name/тип/диапазон/default/skew/choices; `7` log-осей |
| `rt_alloc_zero` | **PASS** | `0` аллокаций за 64 блока (`32 768` сэмплов) активного `processBlock`, `0` NaN/Inf |
| `null_test_bitexact` | **PASS** | `max_abs_diff = 0.0` на 7 синтетических WAV и Kasper `01 Demo.wav` (`44.1 kHz`, stereo isolation `true`) |
| `silence_sweep_lt_minus120` | **PASS** | `worst_peak_db = -1000`, `max_abs_dc = 0`, `non_finite = 0` (48 параметров min/max на нуле) |
| `limiter_ceiling_ok` | **PASS** | вход `+12 dBFS` (`3.981`) → выход `-0.0999999 dBFS` (`<= -0.09`), `0` NaN/Inf |
| `multi_sr_25_25` | **PASS** | `25/25` комбинаций (`44.1/48/88.2/96/192 kHz` × `16/64/512/2048/4096`), `RTF 48k = 0.000544`, `96k = 0.001091` |
| `hibernation_ge_3x` | **PASS** | `sleep_transitions = 1`, `wake_transitions = 1`, `speedup = 6.46×` (`>=3`), `zero_sample_wake = true`, `denormal_tail_cpu_ratio = 1.001` (`<1.05`) |
| `ui_snapshot_960x720_nonblank` | **PASS** | `960×720`, `resizable = false`, `pixel_std = 24.53`, PNG `960×720` (`std 24.52`), 3 шрифта FEDOROV, `splash_screen = false` |
| `utf8_source_audit_zero` | **PASS** | `0` нарушений (не-ASCII отсутствует в исходниках либо используется `fromUTF8`) |
| `dsp_isolation_no_juce` | **PASS** | `src/dsp/` без JUCE/APVTS/файлового I/O/BinaryData; `vespera_dsp` не линкует JUCE |
| `sse2_flags_no_avx2` | **PASS** | Linux и MinGW: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`; `0` запрещённых `-mavx*/ -march=*` |
| `no_modal_loops_in_vst3` | **PASS** | `JUCE_MODAL_LOOPS_PERMITTED` — только в `vespera_ui_snapshot`; в Windows VST3 — `0` вхождений |
| `windows_vst3_build` | **PASS** | `Vespera.vst3` `6 713 834 B`, `0` MinGW DLL, ровно 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab |
| `windows_deploy_md5_no_duplicate` | **PASS** | MD5 source/dest = `64482f9b89c68233d39f3dab167c7094`; per-user дубль отсутствует |
| **Итого `validate_iter_1b.py`** | **PASS** | **15 PASS / 0 FAIL**, `all_pass = true` |

## 2. Архитектурные и технические решения

- **Единый источник правды параметров:** `src/dsp/parameter_registry.h` (чистый C++20) содержит `enum class Param : uint8_t`
  (0..47), `kParamSpecs[48]` с точными строками `docs/PARAMETER_REGISTRY.md` (включая `× / lin` и `Strings → Aether` в виде
  ASCII-escape UTF-8), 7 `logarithmic` осей, `ParameterSnapshot` (`alignas(64)`, `std::array<float,48>`) и `makeDefaultSnapshot()`.
  JUCE `parameter_layout.cpp` и `vespera_cli` используют этот же заголовок; парсинг меток выполняется через `fromUTF8`.
- **`vespera_dsp` изолирована:** только `src/dsp/vespera_engine.*` + header-only; нет JUCE/APVTS/файлового I/O; подключён
  include-only `external/hiir` для будущего `2×` оверсемплинга `WARMTH`.
- **RT-safety:** `VesperaEngine::process` не аллоцирует и не блокируется (проверено глобальным `operator new` hook —
  `0`), использует RAII `ScopedNoDenormals` (MXCSR bit 15 `FTZ` + bit 6 `DAZ`), `std::isfinite`-санитайзер каждого сэмпла,
  lock-free `alignas(64)` атомики для пиков и диагностики (`sleepTransitions`, `wakeTransitions`, `nonFiniteCount`, флаги).
- **Hard-Bypass:** при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` — 8-мс complementary crossfade (wetGain шаг
  `1/(0.008*sr)`), после чего `bypassLatched=true` и побитовое `memcpy` per-channel (`max_abs_diff = 0.0`). В защёлкнутом
  bypass `SafetyLimiter` и весь тракт отключены.
- **Zero-Idle Hibernation:** при активных полюсах и `|x| < 1e-6` на входе и выходе в течение `2.0 s` выставляется
  `sleeping=true`; следующие тихие блоки пропускают DSP (нулевой выход). Любой блок с `|x| >= 1e-6` будит движок до
  обработки первого сэмпла блока (0-сэмпловая задержка) и инкрементит `wakeTransitions`.
- **Активный тракт `1B`:** сглаженный 1-полюсный `ADV_INPUT_TRIM` (10 ms) → unity-заглушка активных полюсов
  (`std::isfinite`) → равномощный `SYS_MIX` (`sin/cos` половинного угла) → `SYS_OUTPUT` (`10^(dB/20)`) → меморилесс
  `SafetyLimiter`: линейно до `0.80`, `tanh`-колено до жёсткого потолка `0.9885531` (`-0.1 dBFS`).
- **Правка limiter в переходном процессе:** при 8-мс fade-in из bypass сырой вход мог временно превысить потолок
  (`--limiter-test` изначально дал `+11.78 dBFS`); финальный `safetyLimiter` применён и к crossfade-ветке (в защёлкнутом
  bypass не применяется), после чего пик равен `-0.1000 dBFS`.
- **JUCE 7 каркас:** `VesperaAudioProcessor` наследует `AudioProcessor` (stereo bus, mono/stereo layout), `acceptsMidi()=true`,
  APVTS с 48 параметрами, один снимок на блок без `juce::String`/аллокаций, state через `ValueTree` XML. Редактор
  фиксированный `960×720` (`setConstrainer(nullptr); setResizable(false,false)`), палитра `#151311 / #261A13 / #C5A265 / #E8DCC8`,
  вшитые TTF через `VesperaAssets`, без таймеров. Все строки с `·`/`—`/`→` — через `fromUTF8` или UTF-8 escape.
- **CMake/сборка:** глобальные флаги SSE2, `VST3_AUTO_MANIFEST FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  `JUCE_REPORT_APP_USAGE=0`, `JUCE_WEB_BROWSER=0`, `JUCE_USE_CURL=0`; MinGW-линковка `-static` из toolchain и
  `strip --strip-unneeded` на `Vespera_VST3`/`Vespera_Standalone`. `JUCE_MODAL_LOOPS_PERMITTED=1` задан только
  `vespera_ui_snapshot`.
- **Правки 1A:**
  - `audit_iter_0.py` и `cv_audit_iter_0.json`: роли исправлены на `PIANO=(1482.22,962.05)`,
    `CELLO=(1536.38,938.92)`, `ORGAN=(1590.13,962.32)` (конфликта с артом нет);
  - Мастер-RFC §1.6/§4.1 и `TODO.md`: уточнены подписи `VOICING`, введены fade-to-zero `CORE_CHAMBER`/`CORE_PEDAL`
    на `x ∈ [0, 0.05]` и fade-to-unity для `CORE_WARMTH` (`g→1.0`, `b→0.0`, bypass войлока/опто);
  - `vespera_eval.mono_compat_1_3_oct`: сравнение `(L+R)` против `0.5*(P_L+P_R)` с вычитанием широкополосного
    fold-down сдвига; новые поля `spectral_coloration_max_db`, `folddown_mean_db`, `uncorr_norm_max_db`,
    `side_to_mid_below_120hz_db`; `validate_iter_1a.py` повторно — **17 PASS / 0 FAIL**.
- **EDA реальных DI Kasper:** `generate_test_inputs.py --di-only` дописывает `customer_di_eda` в существующий
  `audio_eda_iter_0.json` без перезаписи синтетики; добавлены `lr_correlation`, `lr_max_abs_diff`,
  `side_rms_db_rel_mid`, `dual_mono`, `stereo_layout`.

## 3. Инспекция и метрики

### 3.1. CLI-пробы (`vespera_cli`, Linux Release)

| Режим | Измерено | Условие |
| :--- | :--- | :--- |
| `--dump-params` | 48 параметров; `7` log-осей; 0 расхождений с MD | bit parity |
| `--rt-alloc-test` | `allocations = 0`, blocks `64`, samples `32768`, non-finite `0` | `== 0` |
| `--null-test` (7 synth + Kasper Demo) | `max_abs_diff = 0.0`, `stereo_isolation = true`, `non_finite = 0` | `== 0.0` |
| `--silence-test` | `worst_peak_db = -1000`, `max_abs_dc = 0`, `non_finite = 0` | `< -120 dBFS`, DC `== 0` |
| `--limiter-test` | вход `+12 dBFS` → выход `-0.0999999 dBFS`, `non_finite = 0` | `<= -0.09 dBFS` |
| `--multi-sr-test` | `25/25`, `all_finite = true`, `RTF 48k = 0.000544`, `RTF 96k = 0.001091` | `25/25`, `<0.015`, `<0.030` |
| `--hibernation-test` | `sleep_transitions = 1`, `wake_transitions = 1`, `speedup = 6.461×`, `denormal_tail_cpu_ratio = 1.0011` | `>=3×`, `<1.05` |
| `--in/--out` smoke | mono/stereo WAV → float32, `0` NaN/Inf, параметры `--param ID=VAL` и текстовые метки работают | — |

### 3.2. UI snapshot (`vespera_ui_snapshot`)

- `docs/iterations/iter_1b/plots/ui_snapshot_1b.png`: PNG `960×720`, `52 337` байт, luma `std = 24.52`, `min = 13.63`, `max = 221.11`.
- JSON: `width=960`, `height=720`, `resizable=false`, `pixel_std=24.53`, `fonts=["EBGaramond12-Bold","UISans-Regular","UISans-Bold"]`,
  `status_utf8="VESPERA v0.1.0 · 48 APVTS · Stereo"`, `splash_screen=false`, `pass=true`.

### 3.3. Windows x64 артефакты и деплой

- `Vespera.vst3` (`build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3`): `6 713 834 B`,
  MD5 `64482f9b89c68233d39f3dab167c7094`; DLL: только системные Windows (`KERNEL32`, `USER32`, `GDI32`, `ole32`, `WINHTTP/WININET` и т.п.),
  `0` MinGW DLL; экспорт-таблица ровно 3: `ExitDll`, `GetPluginFactory`, `InitDll`; `.debug*`/`.symtab` отсутствуют.
- `Vespera.exe` (`Standalone`): `7 919 192 B`, `0` MinGW DLL.
- Деплой `bash src/scripts/deploy_vst3.sh --system`: Ableton Live не запущен (проверка PowerShell), `source MD5 == dest MD5`,
  per-user дубль `AppData\Local\Programs\Common\VST3\Vespera.vst3` отсутствует.

### 3.4. EDA реальных DI Kasper (`customer_di_eda`, read-only)

| Файл | Длит., s | Peak, dBFS | RMS, dBFS | Crest, dB | `<65 Hz`, % | `180–400 Hz`, % | L/R corr | Layout |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `01 Demo.wav` | 69.333 | 0.00 | -18.71 | 18.71 | 1.674 | 23.37 | 0.924880 | true stereo |
| `02 Tones.wav` | 110.759 | -0.00 | -17.64 | 17.64 | 4.503 | 55.68 | 1.000000 | dual mono |
| `03 Triads.wav` | 89.525 | -0.00 | -19.90 | 19.90 | 2.305 | 47.80 | 1.000000 | dual mono |
| `04 Scale.wav` | 29.564 | -0.00 | -17.72 | 17.72 | 3.951 | 43.13 | 1.000000 | dual mono |
| `05 Doodle #1.wav` | 216.038 | 0.00 | -25.19 | 25.19 | 2.058 | 48.41 | 1.000000 | dual mono |
| `06 Doodle #2.wav` | 97.443 | 0.00 | -20.01 | 20.01 | 8.791 | 39.80 | 1.000000 | dual mono |
| `07 Doodle #3.wav` | 71.831 | 0.00 | -21.49 | 21.49 | 6.529 | 54.48 | 1.000000 | dual mono |

### 3.5. Правка `mono_compat_1_3_oct` (итерация 1A)

- Идентичный стерео-IR: `spectral_coloration_max_db = 0.0`, `folddown_mean_db = +6.0206 dB`, `uncorr_norm_max_db = 3.0103 dB`,
  `side_to_mid_below_120hz_db = -563.7 dB`.
- Некоррелированный стерео-IR: `spectral_coloration_max_db = 1.338 dB`, `folddown_mean_db = +3.068 dB`,
  `uncorr_norm_max_db = 1.395 dB` (порог окраски `< 1.5 dB` проходит, естественные `-3.01 dB` больше не ломают гейт).
- `validate_iter_1a.py`: `17 PASS / 0 FAIL`, baseline/sha пересчитаны.

## 4. Проблемы, аномалии и Edge Cases

- **Limiter на fade-in из bypass:** первичная реализация пропускала сырой вход через `1 - wetGain` во время 8-мс
  fade-in, что давало пик `+11.78 dBFS` в `--limiter-test`. Исправлено применением `SafetyLimiter` к crossfade-выходу
  (в защёлкнутом hard-bypass не применяется, побитовый Null Test сохранён).
- **`atomic<EngineDiagnostics>` не lock-free:** структура из 5 полей (40 байт) не помещается в нативные x86-64
  lock-free атомики; телеметрия разложена на отдельные `std::atomic` (`float` пики, `uint32_t` флаги, `int64_t`
  счётчики) с `alignas(64)` и `static_assert(is_always_lock_free)`.
- **Float-литералы реестра:** значения `1500f`, `4500f`, `8000f`, `1200f`, `5000f`, `2200f` требуют десятичной точки
  в C++ (`1500.0f`); генератор заголовка исправлен, реестр-паритет перепроверен `48/48`.
- **`src/dsp/` utf8/APVTS-аудит:** комментарии и `static_assert`-сообщения с «APVTS»/не-ASCII ловились самопроверкой
  изоляции; в `src/dsp/` оставлены только ASCII-комментарии без упоминания APVTS/JUCE-зависимостей.
- **Kasper DI — истинное стерео только `01 Demo`:** 6 из 7 файлов имеют `L/R correlation == 1.0` и `dual_mono = true`;
  `01 Demo` — `0.924880` (вероятно, встроенная стерео-обработка/реверб в демо). Все файлы имеют Peak `≈ 0 dBFS`
  (`clipped_samples` в JSON), что требует внимания при обучении `VesperaHarmNet` (нормализация/клиппинг-детект).
- **Реальные DI не входят в `validation_iter_1a.json`:** baseline и калибровка 1A остались на синтетическом корпусе;
  DI Kasper учтены в `audio_eda_iter_0.json` и используются в `2A`.
- **`--process` по умолчанию не окрашивает сигнал:** активный тракт `1B` — unity-заглушка (Input Trim → Mix → Output →
  SafetyLimiter), поэтому боевые тембральные метрики начнут меняться только после `2B`.
- **Безголовый UI:** `vespera_ui_snapshot` требует доступный X display (`DISPLAY=:0` в среде выполнен); при отсутствии
  X-сервера следует запускать через `xvfb-run -a`. Таймеров в редакторе нет — `0%` GUI CPU в покое гарантирован.
- **Правка подписей `VOICING`:** в Итерации 1A были ошибочно перепутаны имена переменных `PIANO`/`CELLO` в
  `audit_iter_0.py`; исправлено в скрипте и JSON без изменения геометрии (центры, радиус дуги `74.20 px`, симметрия `0.22°`).

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md`: строго As-Is `v0.1.0`, 7 разделов, 71 строка; описывает фактические файлы, CMake-цели, 48 параметров,
  поведение движка, CLI/UI-контракт, результаты `15/15 PASS`, EDA DI и ограничения.
- `TODO.md`: блок `1B` удалён; следующий шаг — `2A` (Python-прототип `WARMTH + CHAMBER` на синтетике, 7 DI Kasper и
  пользовательских DI); UI-фиксы `5A` сохранены с исправленными подписями `VOICING`.
- `CHANGELOG.md`: добавлена секция `Added — Итерация 1B (v0.1.0, C++20 / JUCE 7 каркас)` в `[Unreleased]`.
- `AGENTS.md` и `docs/MANIFEST.md` в 1B не менялись (бюджет `assets/ <= 6.0 MiB`, `user/gtr_audio/`, `Bass Ratio <0.70`
  уже синхронизированы в 1A).
- `user/` не изменялся; vision не использовался; `.venv` не изменялся; `build_linux/`, `build_win/`, `data/iter_1b/`
  остаются gitignored.
- Вопросы к Архитектору:
  1. Подтвердить, что в `1B` допустима unity-заглушка активных полюсов (тракт ограничен `Input Trim → SYS_MIX →
     SYS_OUTPUT → SafetyLimiter`), а боевые DSP-модули подключаются строго в `2B–4B` без изменения 48 APVTS ID.
  2. Подтвердить применение `SafetyLimiter` к 8-мс crossfade-переходу bypass (потолок `-0.1 dBFS` соблюдается и в
     переходном процессе; в защёлкнутом hard-bypass выход остаётся побитово равен входу).
  3. Уточнить, нужно ли в `2A` пересчитать `validation_iter_1a.json` baseline уже на реальных DI Kasper (сейчас
     baseline синтетический, а DI Kasper доступны в `user/gtr_audio/BaritoneGuitar_DI_Kasper/`).
