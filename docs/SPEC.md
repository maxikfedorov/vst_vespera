# VESPERA — As-Is спецификация репозитория (v0.1.0, Итерация 2A, Фаза A)

Статус: завершены Итерации `0`, `1A`, `1B` (C++20 / JUCE 7 каркас `v0.1.0`) и `2A`
(Python-прототип `WARMTH + CHAMBER`, RFC 2B, аудит 14/14 PASS). Боевой C++ в `2A` не менялся.
Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.1.0`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров),
  `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`,
  RFC 2B `docs/iterations/iter_2a/iter_2a_rfc_2b.md`.
- Боевой C++-каркас `v0.1.0`: 48 APVTS ID, `vespera_dsp` (реестр + `VesperaEngine` с
  unity-заглушкой активных DSP-полюсов), JUCE 7 процессор/редактор `960×720`, `vespera_cli`,
  `vespera_ui_snapshot`, Windows x64 VST3/Standalone.
- В Фазе `A` Итерации `2A` создан Python-эталон Полюса A ч.1 (`WARMTH + CHAMBER`), 6 пресетов,
  числовой валидатор, audition WAV (gitignored) и 3 научных графика; боевой C++ не тронут.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.1.0)`), `.gitignore`, `AGENTS.md`,
  `requirements.txt`, `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`,
  `user/` (read-only).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`),
  `vespera_engine.h/.cpp` (без JUCE/файлового I/O; HIIR include-only).
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`; `src/ui/vespera_look_and_feel.h/.cpp`.
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`,
  `audit_iter_0.py`, `generate_test_inputs.py`, `vespera_eval.py`,
  `validate_iter_1a.py`, `validate_iter_1b.py`,
  `proto_warmth_chamber_2a.py` (эталон `WARMTH + CHAMBER`),
  `validate_iter_2a.py` (14 гейтов 2A, audition, 3 графика).
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`;
  `docs/runbooks/*`; `assets/` (4 TTF + 5 PNG, `VesperaAssets`).
- `docs/iterations/iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/` (отчёты, RFC,
  `plots/validation_iter_*.json`, PNG-графики/снапшот); `data/iter_2a/audition/` (24 WAV, gitignored).

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`.
- Зависимости: `external/JUCE` `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`,
  `external/hiir` `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d` (NAM/Eigen/AudioDSPTools не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`,
  `soundfile 0.13.1`, `Pillow 11.3.0`; `mosqito` не установлен.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь),
  `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone`;
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, splash/report app usage off.
- Проверено в 1B: `Vespera.vst3` — `0` MinGW DLL, ровно 3 экспорта (`ExitDll`, `GetPluginFactory`,
  `InitDll`), без debug/symtab; системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3`,
  MD5 `64482f9b89c68233d39f3dab167c7094`, per-user дубль отсутствует.

## 4. C++20 DSP-каркас и 48 параметров (без изменений с 1B)

- `parameter_registry.h`: `enum class Param : uint8_t` (0..47), `kParamSpecs[48]` с ID,
  Display Name, типом, диапазоном/опциями, default, 7 `logarithmic` осями, `choiceLabels`;
  `ParameterSnapshot` (`alignas(64)`, `std::array<float,48>`) + `makeDefaultSnapshot()`.
- `VesperaEngine`: стерео/моно, `0` аллокаций/мьютексов/syscalls в `process`,
  `ScopedNoDenormals` (MXCSR FTZ+DAZ), `0` JUCE-заголовков.
- Hard-Bypass: при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` — 8-мс crossfade и
  побитовое `out == in`; Zero-Idle Hibernation (`2.0 s`, 0-сэмпловое пробуждение);
  активный тракт `1B`: `Input Trim → unity-заглушка → SYS_MIX (cos/sin) → SYS_OUTPUT → SafetyLimiter`.
- `SafetyLimiter`: колено `0.80`, потолок `-0.1 dBFS`, отключён в защёлкнутом hard-bypass.
- Lock-free `alignas(64)` атомарная телеметрия (`inputPeakDb`, `outputPeakDb`,
  `sleepTransitions`, `wakeTransitions`, `nonFiniteCount`, флаги).
- APVTS: 48 параметров из `kParamSpecs` (log-skew `setSkewForCentre(sqrt(min*max))`,
  choice-лейблы через `fromUTF8`); state через `APVTS ValueTree` XML.

## 5. UI и CLI контракт `v0.1.0`

- `VesperaAudioProcessorEditor`: фиксированный `960×720` (`setConstrainer(nullptr);
  setResizable(false,false)`), палитра `#151311 / #261A13 / #C5A265 / #E8DCC8`,
  вшитые шрифты `EBGaramond12-Bold`, `UISans-Regular`, `UISans-Bold`, не-ASCII только через
  `fromUTF8`, без таймеров (0% GUI CPU в покое).
- `vespera_ui_snapshot --out <png>`: `960×720` PNG + JSON (`pixel_std=24.53`, 3 шрифта,
  `splash_screen=false`, `pass=true`).
- `vespera_cli`: `--dump-params`, `--in/--out [--param ID=VAL]` (числа и текстовые метки),
  `--null-test`, `--silence-test`, `--rt-alloc-test`, `--multi-sr-test`,
  `--hibernation-test`, `--limiter-test`.

## 6. Валидация 1B и Python-прототип 2A

- `validate_iter_1b.py`: **15 PASS / 0 FAIL** (`docs/iterations/iter_1b/plots/validation_iter_1b.json`):
  registry 48/48, `rt_alloc_zero` (0), `null_test_bitexact` (0.0), `silence_sweep` (-1000 dBFS),
  limiter `-0.1000 dBFS`, `multi_sr 25/25` (RTF 48k `0.000544`, 96k `0.001091`),
  hibernation `6.46×`, UI snapshot `960×720`, UTF-8/isolation/SSE2/modal guards, Windows build/deploy.
- `validate_iter_1a.py`: **17 PASS / 0 FAIL**; EDA Kasper DI в `docs/iterations/iter_0/plots/audio_eda_iter_0.json`.
- `proto_warmth_chamber_2a.py`: `PARAM_IDS`/`DEFAULTS` (48 полей), `process(x, sr, snapshot,
  mix_law='linear', return_debug=False)`, `warmth_stage1`, `warmth_adaa_core`, `chamber_body`,
  `opto_t4b`, `safety_limiter`, `modal_response`, `PRESETS_2A` (`P1..P6`).
  Реализованы Hammer Felt (matched-pole 1-pole LPF + micro-comp), 2× HIIR 125 dB (10 коэф.)
  + Class-A triode ADAA1 + DC block 15 Hz; 16-mode TPT/ZDF SVF (`PIANO/CELLO/ORGAN` таблицы),
  A0, feedback (BPF 220–1400 Hz, delay 5.5 ms, tanh ADAA1, RMS-limiter `G_loop<0.92`),
  Dynamic Anti-Boxiness Guard (180–400 Hz, stereo-linked, `-20 dBFS`, ratio 2, max 5 dB),
  Mono-excitation stereo soundboard + Mid anchor (LR4+LR4+LR2 Side HPF); Opto T4B
  (`attack 10 ms`, release `60/800 ms`, knee 8 dB); `SYS_MIX` linear/cos, `SYS_OUTPUT`, `SafetyLimiter`.
- `validate_iter_2a.py` → `docs/iterations/iter_2a/plots/validation_iter_2a.json`: **14 PASS / 0 FAIL**:
  `warmth_adaa1_snar_gt_70db` (alias-SNAR `80.482 dB`, naive 2x `78.846 dB`, H2 `-23.93 dB`,
  H3 `-29.82 dB`, legacy SNAR `21.626 dB`); `chamber_chromatic_spread_le_4p5db` (worst `4.486 dB`);
  `feedback_stability_and_dc` (pre `+1.407 dBFS`, post `-0.176 dBFS`, DC `-101.1 dBFS`, `0` NaN/Inf);
  `mono_compat_and_sub_anchor` (coloration `0.0141 dB`, Side `-47.73 dB`);
  `zero_percent_clean_bypass` (unity diff `0.0`, chamber=0 control diffs `0.0`);
  `multi_sr_invariance` (worst sweep `0.355 dB`, Kasper active `0.016 dB`);
  `dead_control_14_of_14` (min diff `0.003494`); `tristimulus_body_shift` (T2 growth `+0.024..+0.115`,
  K02 T3 change `-0.0078`); `sharpness_no_sand` (`0.5346 Acum`); `roughness_controlled` (`0.3733 Asper`);
  `fluctuation_no_pumping` (`0.0253 Vacil`); `voicing_distinct` (pairs median `2.92..8.02 dB`);
  `audition_wavs_18_24_float32` (24 файла, FLOAT, finite); `plots_3_scientific_png` (3 PNG).
- `SYS_MIX=50%` на P1: линейный RMS `-23.684 dBFS`, cos/sin `-20.674 dBFS` (`+3.010 dB` горб),
  корреляция dry/wet `0.7542`; в RFC 2B принят линейный кроссфейд.

## 7. Известные ограничения текущего состояния

- Боевой C++ (`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`, `CMakeLists.txt`) не содержит
  `WARMTH/CHAMBER` (они только в Python-прототипе 2A); `WARMTH/CHAMBER` переносятся в `2B` по RFC,
  `STRINGS/ML/AETHER` — в `3B–4B`, боевой UI/пресеты — в `5A/5B`.
- `SYS_MIX` в C++ `1B` пока равномощный `cos/sin`; в `2B` требуется замена на линейный кроссфейд по RFC 2B.
- `Hammer Felt` в Python использует matched-pole коэффициент `1-exp(-2π fc/sr)` вместо
  билинейного `tan(π fc/sr)` ради Multi-SR `<1.0 dB` на 12.5 кГц.
- `CHAMBER` в Python отбрасывает сухой Side входа (mono excitation) и формирует стерео только
  панорамированием мод; это гарантирует mono-compat/Sub-anchor на широком стерео-входе.
- Legacy `vespera_eval.sweep_snar_db` фитит только фундаментал и включает полезные H2/H3;
  гейт 2A использует harmonic-subspace alias-SNAR (`H1..H8`) с известной фазовой дисперсией HIIR.
- Dynamic Anti-Boxiness Guard (`180–400 Hz`) — дополнительная защита, введённая в `2A`
  (исходный синтетический хроматический файл имеет dry spread `5.03 dB > 4.5 dB`).
- `Kasper 04 Scale` (тёмный DI) не имеет энергии в полосе 12.5 кГц; переносимый АЧХ-тест
  использует активные полосы (`<= -45 dB` от максимума) и полнодиапазонный sweep.
- `user/gtr_audio/BaritoneGuitar_DI_Kasper/` — read-only, gitignored; аудио 2A в `data/iter_2a/`
  gitignored; `docs/iterations/iter_2a/` содержит отчёт, RFC 2B, JSON и 3 PNG-графика.
