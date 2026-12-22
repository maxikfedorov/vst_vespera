# VESPERA — As-Is спецификация репозитория (v0.1.0, Итерация 2A2, Фаза A)

Статус: завершены Итерации `0`, `1A`, `1B` (C++20 / JUCE 7 каркас `v0.1.0`), `2A`
(Python-прототип `WARMTH + CHAMBER`, RFC 2B) и `2A2` (рекалибровка `WARMTH + CHAMBER`
на живых DI G1/G2, устранение мути, обновление RFC 2B). Боевой C++ в `2A/2A2` не менялся.
Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.1.0`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров),
  `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`,
  Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`,
  актуальный RFC 2B `docs/iterations/iter_2a/iter_2a_rfc_2b.md` (обновлён в 2A2).
- Боевой C++-каркас `v0.1.0`: 48 APVTS ID, `vespera_dsp` (реестр + `VesperaEngine` с
  unity-заглушкой активных DSP-полюсов), JUCE 7 процессор/редактор `960×720`, `vespera_cli`,
  `vespera_ui_snapshot`, Windows x64 VST3/Standalone.
- В Фазе `A` Итераций `2A/2A2` создан и откалиброван Python-эталон Полюса A ч.1 (`WARMTH + CHAMBER`),
  6 пресетов, числовые валидаторы, компактный audition WAV (gitignored) и научные графики; C++ не тронут.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.1.0)`), `.gitignore`, `AGENTS.md`,
  `requirements.txt`, `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`,
  `user/` (read-only; `gtr_audio/BaritoneGuitar_DI_Kasper/`, `gtr_audio/my_di/`).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`),
  `vespera_engine.h/.cpp` (без JUCE/файлового I/O; HIIR include-only).
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`,
  `plugin_editor.h/.cpp`; `src/ui/vespera_look_and_feel.h/.cpp`.
- `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`,
  `audit_iter_0.py`, `generate_test_inputs.py`, `vespera_eval.py`,
  `validate_iter_1a.py`, `validate_iter_1b.py`,
  `proto_warmth_chamber_2a.py` (эталон `WARMTH + CHAMBER`, рекалиброван в 2A2),
  `validate_iter_2a.py` (архив валидатора 2A),
  `eda_my_di_2a2.py` (EDA 20 файлов `my_di/`), `validate_iter_2a2.py` (валидатор 2A2, 19 гейтов), `render_max_audition_2a2.py` (гипертрофированный audition).
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`;
  `docs/runbooks/*`; `assets/` (4 TTF + 5 PNG, `VesperaAssets`).
- `docs/iterations/iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/` (отчёты, RFC,
  `plots/validation_iter_*.json`, `my_di_eda.json`, `delta_vs_2a_my_di.json`, PNG-графики);
  `data/iter_2a/audition/` (24 WAV), `data/iter_2a2/audition/` (15 WAV) и `data/iter_2a2/audition_max/` (15 WAV) — gitignored.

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

## 6. Валидация 1B и Python-прототип 2A / 2A2

- `validate_iter_1b.py`: **15 PASS / 0 FAIL** (`docs/iterations/iter_1b/plots/validation_iter_1b.json`):
  registry 48/48, `rt_alloc_zero` (0), `null_test_bitexact` (0.0), `silence_sweep` (-1000 dBFS),
  limiter `-0.1000 dBFS`, `multi_sr 25/25` (RTF 48k `0.000544`, 96k `0.001091`),
  hibernation `6.46×`, UI snapshot `960×720`, UTF-8/isolation/SSE2/modal guards, Windows build/deploy.
- `validate_iter_1a.py`: **17 PASS / 0 FAIL**; EDA Kasper DI в `docs/iterations/iter_0/plots/audio_eda_iter_0.json`.
- `proto_warmth_chamber_2a.py` (2A2): `PARAM_IDS`/`DEFAULTS` (48 полей), `process(x, sr, snapshot,
  mix_law='linear', return_debug=False)`, `warmth_stage1`, `warmth_adaa_core`, `chamber_body`,
  `opto_t4b`, `safety_limiter`, `modal_response`, `PRESETS_2A` (`P1..P6`, значения 2A не менялись).
  Hammer Felt 2A2: matched-pole 1-pole LPF `a=1-exp(-2π fc/sr)`, `f_min=max(2600,3400-700·ha)`,
  `fc_top=max(4400,(12200-2800·w_felt)·(1-0.28·ha))`, `fc(n)` c `env^0.5` + micro-comp; 2× HIIR 125 dB
  (10 коэф.) + Class-A triode ADAA1 + DC block 15 Hz; 16-mode TPT/ZDF SVF (`PIANO/CELLO/ORGAN`
  таблицы 2A2: низко-средняя опора 130–220 Hz, приглушённая/задемпфированная зона 250–430 Hz,
  открытый верх >=560 Hz; Q_DSP `A0 4..6`, `180-400 3.8..7`, `<180 4.5..8.5`, `400-550 6.5..11`, `>=550 8..16`),
  voicing formant EQ 2A2 (PIANO 6 полос, CELLO 4, ORGAN 5 — без статических бустов 300 Hz и срезов 4.5 кГц),
  feedback (BPF 220–1400 Hz, delay 5.5 ms, tanh ADAA1, RMS-limiter `G_loop<0.92`),
  Dynamic Anti-Boxiness Guard (180–400 Hz, stereo-linked, `-20 dBFS`, ratio 2, max 5 dB),
  Mono-excitation stereo soundboard + Mid anchor (LR4+LR4+LR2 Side HPF); Opto T4B
  (`attack 10 ms`, release `60/800 ms`, knee 8 dB); `SYS_MIX` linear/cos, `SYS_OUTPUT`, `SafetyLimiter`.
- `validate_iter_2a.py` (архив 2A) → `docs/iterations/iter_2a/plots/validation_iter_2a.json`: **14 PASS / 0 FAIL**
  (исторические цифры 2A: alias-SNAR `80.482 dB`, chromatic `4.486 dB`, feedback pre `+1.407 dBFS`,
  mono coloration `0.0141 dB` / Side `-47.73 dB`, Multi-SR `0.355 dB`, dead-control min `0.003494`).
- `eda_my_di_2a2.py` → `docs/iterations/iter_2a2/plots/my_di_eda.json`: 20 файлов `my_di/` (G1 8 + G2 12),
  48 кГц / 24-bit stereo; 18 dual-mono, 2 near-mono (клипующие), 3 клипующих файла; полезная длина `10.0–56.0 s`.
- `validate_iter_2a2.py` → `docs/iterations/iter_2a2/plots/validation_iter_2a2.json`:
  `audition_wavs_12_16_float32` PASS;
  `plots_4_scientific_png` PASS (4 PNG);
  **19 PASS / 0 FAIL**: alias-SNAR `80.482 dB`, H2 `-23.93`, H3 `-29.82`; chromatic `4.437 dB`;
  feedback pre `+1.807` / post `-0.144 dBFS`, DC `-83.78 dBFS`; mono coloration `0.0194 dB`, Side `-50.01 dB`;
  zero-bypass `0.0`; Multi-SR `0.076 dB`; dead-control min `0.002509`; T2 growth `+0.0432..+0.1067` (Cm9), K04 min `+0.0202`;
  sharpness `0.5387`, roughness `0.3736`, fluctuation `0.0301`, voicing pairs median `1.72..3.11 dB`;
  my_di clarity worst sharpness ratio `0.964`, centroid ratio `0.932`, roughness ratio `1.223`; band Δ 180–400 median `+0.395 pp` (mean `+0.544 pp`), Side/Mid `-36.60 dB`;
  my_di mono coloration `0.0229 dB` / Side `-46.77 dB`; my_di voicing distinct PASS; audition 15 WAV (float32 48 kHz stereo, RMS -20 dBFS, peak <= -1 dBFS); 4 PNG.
- `SYS_MIX=50%` на P1: линейный RMS `-23.347 dBFS`, cos/sin `-20.337 dBFS` (`+3.010 dB` горб),
  корреляция dry/wet `0.7663`; в RFC 2B принят линейный кроссфейд.

## 7. Известные ограничения текущего состояния

- Боевой C++ (`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`, `CMakeLists.txt`) не содержит
  `WARMTH/CHAMBER` (только Python-прототип 2A2); перенос в `2B` по RFC, `STRINGS/ML/AETHER` — `3B–4B`, UI — `5A/5B`.
- `SYS_MIX` в C++ `1B` пока равномощный `cos/sin`; в `2B` требуется замена на линейный кроссфейд по RFC 2B.
- `Hammer Felt` в Python использует matched-pole `1-exp(-2π fc/sr)` вместо `tan(π fc/sr)` ради Multi-SR `<1.0 dB`.
- `CHAMBER` отбрасывает сухой Side входа (mono excitation) и формирует стерео панорамированием мод;
  это гарантирует mono-compat/Sub-anchor на широком стерео-входе.
- Legacy `vespera_eval.sweep_snar_db` фитит только фундаментал и включает полезные H2/H3;
  гейт использует harmonic-subspace alias-SNAR (`H1..H8`) с фазовой дисперсией HIIR.
- Dynamic Anti-Boxiness Guard (`180–400 Hz`, `-20 dBFS`, ratio 2, max 5 dB) сохранён в 2A2 без изменений;
  исходный синтетический хроматический файл имеет dry spread `5.03 dB > 4.5 dB`.
- `Kasper 04 Scale` (тёмный DI) не имеет энергии в 12.5 кГц; переносимый АЧХ-тест использует активные полосы.
- `validate_iter_2a.py` — архивный валидатор; после рекалибровки прототипа на месте он не воспроизводит
  цифры 2A (они зафиксированы в `validation_iter_2a.json`, git `89691b8`); актуальный — `validate_iter_2a2.py`.
- `user/gtr_audio/` (Kasper DI, `my_di/`) — read-only, gitignored; `data/iter_2a*/audition/` — gitignored;
  `docs/iterations/iter_2a2/` содержит отчёт, JSON (`my_di_eda`, `validation_iter_2a2`, `delta_vs_2a_my_di`), 4 PNG.
