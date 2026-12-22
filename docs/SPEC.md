# VESPERA — As-Is спецификация репозитория (v0.2.0, Итерация 2B)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.2.0`.
- Боевой C++20/SSE2 тракт Полюса A ч.1: `WARMTH + CHAMBER` (гибрид **80% `PathB_DiffuseWood` + 20% `PathC_Transformer`**
  с чистым рабочим гейн-стейджингом); 48 APVTS ID заморожены; `STRINGS / ML / AETHER` — заглушки до `3B/4B`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров),
  `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`, Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`,
  RFC 2B `docs/iterations/iter_2a/iter_2a_rfc_2b.md` (актуализирован в 2B под гибрид 80/20).
- Отчёты итераций: `iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/`, `iter_2a3/`, `iter_2b/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.2.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only;
  `gtr_audio/BaritoneGuitar_DI_Kasper/`, `gtr_audio/my_di/`).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`),
  `vespera_engine.h/.cpp` (интеграция и телеметрия), `warmth_stage.h`, `chamber_stage.h`, `fast_math.h`.
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`;
  `src/ui/vespera_look_and_feel.h/.cpp`; `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`, `validate_iter_1b.py`,
  `proto_warmth_chamber_2a.py` (эталон 2A2), `validate_iter_2a2.py`, `eda_my_di_2a2.py`,
  `render_max_audition_2a2.py`, `explore_paths_2a3.py` (стенд 4 путей), `validate_iter_2b.py` (валидатор 2B).
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`; `docs/runbooks/*`;
  `assets/` (4 TTF + 5 PNG, `VesperaAssets`); `build_linux/`, `build_win/`, `data/iter_*` — gitignored.
- `data/iter_2b/audition/` — 8 C++ audition WAV (gitignored); `docs/iterations/iter_2b/plots/` —
  `validation_iter_2b.json`, `ui_snapshot_2b.png`.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; NAM/Eigen/ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`, `Pillow 11.3.0`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone` (`v0.2.0`);
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, splash/report app usage off.
- Windows VST3: `6745578 B`, MD5 `6f26d2d31d2641220a7e875672c2ffc2`, `0` MinGW DLL, 3 экспорта
  (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубль отсутствует.

## 4. C++20 DSP-тракт `WARMTH + CHAMBER` и 48 параметров

- `parameter_registry.h`: 48 параметров (0..47), `kParamSpecs[48]` (ID, Display Name, тип, диапазон/опции,
  default, 7 `logarithmic` осей, `choiceLabels`); `ParameterSnapshot` (`alignas(64)`, `std::array<float,48>`).
- `VesperaEngine`: стерео/моно; `0` аллокаций/мьютексов/syscalls в `process`; scratch-буферы выделяются
  в `prepare()`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); `0` JUCE-заголовков в `vespera_dsp`.
- `WarmthStage` (`warmth_stage.h`): Hammer Felt (matched-pole 1-pole LPF + micro-comp), 2× HIIR<10> SSE2
  125 дБ + Class-A triode ADAA1 (`g=1+2.2*x^1.5*r`, `b=(0.12+0.14*bias^0.75)*r`, drive `8+10*x` дБ,
  `comp=1/(drive*g)`, DC-block 15 Гц), 20% band-limited even bloom 120–1800 Гц (base-rate ADAA1),
  Opto-Sustain T4B (`depth=11*x^1.5*r*opto` дБ, attack 10 мс, release 60/800 мс, knee 10 дБ, thr −30 dBFS,
  control-rate 16, Pre/Post-Chamber); `processTriodeCore` для диагностического alias-SNAR.
- `ChamberStage` (`chamber_stage.h`): mono excitation `mid=0.5*(L+R)`; voicing formant tilt (2A2 таблицы);
  8 мягких низких мод 80–450 Гц (`PathB`, Q 1.8–3.5, `ADV_BODY_SIZE/DAMPING/FHOLE_AIR`) в `2× __m128` TPT/ZDF SVF;
  `chamberGain=r_c*(0.25+0.75*x_ch)`, `lowGain=0.42*chamberGain`; controlled semi-hollow feedback (BPF 220–1400 Гц,
  задержка 5.5 мс, ADAA1 tanh, RMS-лимитер <0.92, `g_fb=clamp(r_c*1.45*bloom,0,0.88)`); Side = HPF6 400 Гц →
  5× Schroeder allpass (5.3/9.7/15.1/23.3/33.7 мс, g=0.62) × `sideGain=0.64*width*rc` → LR4+LR4 HPF `ADV_SUB_ANCHOR_HZ`.
  Dynamic Anti-Boxiness Guard из 2A2 отсутствует; `CORE_CHAMBER=0` — строгий no-op; `CORE_WARMTH=0 && CORE_CHAMBER=0` — unity.
- `fast_math.h`: `expNeg` и `logCosh` (кубическая Hermite-таблица `log(cosh)` на `[0,8]`, 128 интервалов,
  max error < 2e-7, без libm в сэмпловом цикле).
- `VesperaEngine` граф: `Input Trim → WARMTH Stage1 → (Pre Opto) → CHAMBER → (Post Opto) → SYS_MIX`
  (когерентный линейный кроссфейд `(1-m)*dry+m*wet`) `→ SYS_OUTPUT → SafetyLimiter` (knee 0.80, ceiling −0.1 dBFS).
- Hard-Bypass: при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` 8 мс fade и побитовый `out == in`;
  `CORE_CHAMBER_ON=false` байпасит `WARMTH/CHAMBER`; Zero-Idle Hibernation: 2.0 с тихого входа, 0-сэмпловое пробуждение.
- Lock-free `alignas(64)` телеметрия: `inputPeakDb`, `outputPeakDb`, `preLimiterPeakDb`, `optoGrMeanDb`,
  `sleepTransitions`, `wakeTransitions`, `nonFiniteCount`, флаги; APVTS 48 параметров без изменений.

## 5. UI и CLI контракт `v0.2.0`

- `VesperaAudioProcessorEditor`: фиксированный `960×720` (`setConstrainer(nullptr); setResizable(false,false)`),
  палитра `#151311 / #261A13 / #C5A265 / #E8DCC8`, шрифты `EBGaramond12-Bold`, `UISans-Regular`, `UISans-Bold`,
  не-ASCII только через `fromUTF8`, без таймеров (0% GUI CPU в покое); статус `v0.2.0`.
- `vespera_ui_snapshot --out <png>`: `960×720` PNG + JSON (`pixel_std=24.54`, 3 шрифта, `splash_screen=false`, `pass=true`).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset P1..P6] [--param ID=VAL]`, `--null-test`, `--silence-test`,
  `--rt-alloc-test`, `--multi-sr-test`, `--hibernation-test`, `--limiter-test`, `--dead-control-2b [--in]`,
  `--feedback-stress-test`, `--triode-core --in --out`; JSON `--process` содержит `peak_db`, `non_finite`,
  `pre_limiter_peak_db`, `opto_gr_mean_db`.

## 6. Валидация `validate_iter_2b.py` и Python-эталоны

- `src/scripts/validate_iter_2b.py` → `docs/iterations/iter_2b/plots/validation_iter_2b.json`: **24 PASS / 0 FAIL**.
- Инженерные 2B: alias-SNAR `78.832 dB` (>70), H2/H3 на 220 Гц RMS −22 dBFS W50
  `-23.81/-26.224 dB`; feedback pre/post
  `-17.578373/-0.124381033 dBFS`, DC `-98.4280766 dBFS`, 0 NaN/Inf;
  mono coloration `1.4157 dB` (<1.5), Side<120 `-43.224 dB` (<=-40);
  zero-bypass `1.4901161193847656e-08`, chamber-zero controls `0.0`;
  Multi-SR 44.1/48/96 worst `0.281 dB` (<1.0); dead-control 14/14 min `0.008607` (>1e-3);
  sharpness worst `0.5679 Acum` (<1.80); voicing distinct min median `1.646 dB` (>1.5);
  SYS_MIX 50% bump `0.0 dB`, Δ к линейному `1.4901161193847656e-08`.
- Регресс 1B: `rt_alloc_zero=0`, `null_test=0.0`, silence `−1000 dBFS`, limiter `-0.0999998934 dBFS`,
  Multi-SR 25/25, RTF 48k `0.0114244602` (<0.015) / 96k `0.022211843` (<0.030),
  hibernation `148.6×`, denormal tail `1.00693381` (<1.05), UI snapshot `960×720`.
- Диагностика 2B (`diagnostics` в JSON): H2/H3, `opto_gr_mean_db`, T1/T2/T3, Sharpness, Roughness, Fluctuation,
  Side/Mid, `my_di` clarity-отношения и `chromatic_180_400_spread_db` на синтетике и 3 реальных `my_di`;
  8 C++ audition WAV (float32 48 кГц stereo, RMS −18.0 dBFS, peak <= −1.0 dBFS) в `data/iter_2b/audition/` (gitignored).
- Архив Фазы A: `validate_iter_2a2.py` — 19 PASS / 0 FAIL (`validation_iter_2a2.json`); `explore_paths_2a3.py` —
  9 PASS / 1 FAIL (`comparison_2a3.json`, FAIL Path D mono coloration 1.81 dB mean / 3.36 dB worst);
  `validate_iter_1b.py` — 15 PASS / 0 FAIL (`validation_iter_1b.json`); `validate_iter_1a.py` — 17 PASS / 0 FAIL.
- Python-эталон `proto_warmth_chamber_2a.py` (2A2) сохранён как архив калибровки; боевые константы 2B — в RFC 2B и коде.

## 7. Известные ограничения текущего состояния

- `STRINGS`, `ML Harmony Brain`, `AETHER` в C++ отсутствуют (stub); их реализация — `3B/4B`, боевой UI — `5A/5B`.
- 48 APVTS ID заморожены; advanced-параметры STRINGS/AETHER/ML зарегистрированы, но в `process` пока не участвуют.
- Dynamic Anti-Boxiness Guard намеренно отсутствует (ТЗ 2B): `chromatic_180_400_spread_db` — диагностика;
  на синтетическом хроматическом файле dry spread `5.03 dB`, worst synth P6 `7.25 dB`; на динамичных `my_di`
  сегментный разброс до `24.0 dB` отражает музыкальную динамику, а не «волчьи» пики.
- Диагностика `my_di` clarity: worst `sharpness_ratio=0.896` и `centroid_ratio=0.794` на тёмном `G2_18` (P1);
  `roughness_asper` до `0.487` на G1; это не гейты 2B по ТЗ, но зафиксировано для калибровки 3B.
- `CORE_WARMTH/CHAMBER` dead-control min diff `0.0086` (ADV_TRIODE_BIAS) > 1e-3; `CORE_CHAMBER` влияет на low-mode
  gain `chamberGain` и feedback, поэтому 14/14 параметров активны.
- Hibernation считает 2.0 с тихого **входа**; resonant tail для всех валидированных путей уходит ниже −120 dBFS
  существенно раньше 2 с, поэтому сон не обрезает слышимый хвост.
- `user/gtr_audio/` (Kasper DI, `my_di/`) — read-only, gitignored; `data/iter_*` — gitignored; Windows VST3
  задеплоен системно (MD5 `6f26d2d31d2641220a7e875672c2ffc2`); per-user дубль отсутствует; push/tag/release не выполнялись.
