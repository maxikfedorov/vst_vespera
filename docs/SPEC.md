# VESPERA — As-Is спецификация репозитория (v0.3.0, Итерация 3B)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.3.0`.
- Боевой C++20/SSE2 тракт Полюса A ч.1–2: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain`
  (гибрид **80% `PathB_DiffuseWood` + 20% `PathC_Transformer`**); 48 APVTS ID заморожены;
  `AETHER` остаётся заглушкой до `4A/4B`, боевой UI — до `5A/5B`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров),
  `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`, Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`,
  RFC 2B `docs/iterations/iter_2a/iter_2a_rfc_2b.md`, RFC 3B `docs/iterations/iter_3a/iter_3a_rfc_3b.md`.
- Отчёты итераций: `iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/`, `iter_2a3/`, `iter_2b/`,
  `iter_3a/`, `iter_3b/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.3.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only;
  `gtr_audio/BaritoneGuitar_DI_Kasper/`, `gtr_audio/my_di/`, `gtr_audio/Odin2_DP_notes_036-100/`).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`),
  `fast_math.h`, `warmth_stage.h`, `chamber_stage.h`, `ml_harmony_brain.h`,
  `vespera_harmnet_weights.h` (base64 float32, 50 745 B < 60 KB), `strings_stage.h`,
  `vespera_engine.h/.cpp` (интеграция, `HarmonyTelemetry`, телеметрия).
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`;
  `src/ui/vespera_look_and_feel.h/.cpp`; `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`, `validate_iter_1b.py`,
  `proto_warmth_chamber_2a.py`, `validate_iter_2a2.py`, `eda_my_di_2a2.py`, `render_max_audition_2a2.py`,
  `explore_paths_2a3.py`, `validate_iter_2b.py`, `train_harmnet_3a.py`, `proto_strings_ml_3a.py`,
  `validate_iter_3a.py`, `validate_iter_3b.py`.
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`; `docs/runbooks/*`;
  `assets/` (4 TTF + 5 PNG, `VesperaAssets`); `build_linux/`, `build_win/`, `data/iter_*` — gitignored.
- `data/iter_3b/audition/` — 8 C++ audition WAV (gitignored); `docs/iterations/iter_3b/plots/` —
  `validation_iter_3b.json`, `ui_snapshot_3b.png`; `data/iter_3a/` — 50k датасет/веса `.npz` (gitignored).

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; NAM/Eigen/ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone` (`v0.3.0`);
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, splash/report app usage off.
- Windows VST3: `6851050 B`, MD5 `be0fa227ebe98008f25f838cef29caca`, `0` MinGW DLL, 3 экспорта
  (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубль отсутствует.

## 4. C++20 DSP-тракт `WARMTH + CHAMBER + STRINGS + ML` и 48 параметров

- `parameter_registry.h`: 48 параметров (0..47), `kParamSpecs[48]` (ID, Display Name, тип, диапазон/опции,
  default, 7 `logarithmic` осей, `choiceLabels`); `ParameterSnapshot` (`alignas(64)`, `std::array<float,48>`).
- `VesperaEngine`: стерео/моно; `0` аллокаций/мьютексов/syscalls в `process`; scratch-буферы выделяются
  в `prepare()`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); `0` JUCE-заголовков в `vespera_dsp`.
- `WarmthStage` (`warmth_stage.h`): Hammer Felt (control-rate 8 сэмплов, TPT LPF + micro-comp), 2× HIIR<8> SSE2
  94 дБ (8 коэффициентов) + Class-A triode ADAA1 (`g=1+2.2*x^1.5*r`, `b=(0.12+0.14*bias^0.75)*r`,
  `comp=1/(drive*g)`, DC-block 15 Гц). Pre-drive: `8+10*x` до 50%, выше — `13+4Δ-4Δ²` (`Δ=x-0.5`),
  дефолт 35% = `11.5 дБ` без изменений. 2B bloom-каскад (стопбэнд-перекрытие, вклад < −86 дБ) не
  обрабатывается по сэмплам; Opto-Sustain T4B (`depth=11*x^1.5*r*opto` дБ, attack 10 мс, release 60/800 мс,
  knee 10 дБ, thr −30 dBFS, control-rate 16, Pre/Post-Chamber); `processTriodeCore` для alias-SNAR.
- `ChamberStage` (`chamber_stage.h`): mono excitation `mid=0.5*(L+R)`; voicing formant tilt (2A2);
  8 мягких низких мод 80–450 Гц (`PathB`, Q 1.8–3.5) в `2× __m128` TPT/ZDF SVF; controlled semi-hollow
  feedback (BPF 220–1400 Гц, задержка 5.5 мс, ADAA1 tanh, RMS-лимитер <0.92);
  Side = HPF6 400 Гц → 5× Schroeder allpass → `sideGain=0.64*width*rc` → LR4+LR4 HPF `ADV_SUB_ANCHOR_HZ`;
  `CORE_CHAMBER=0` — строгий no-op.
- `HarmonyBrain` (`ml_harmony_brain.h`): сайдчейн `mid` → 4-полюсный Butterworth LPF + децимация
  `D=max(1,round(sr/6000))` → 48 комплексных VQT `C2..B5` (`B_k=f_k/16.82+14 Гц`, double-точность для
  C++↔NumPy паритета) → 50 признаков @ 100 Гц (48 `ln(1+10|z|)`, flux, rms); `VesperaHarmNet` 9 222
  `float32` параметра (base64 декодируется один раз в `prepare()`, `0` аллокаций в аудиопотоке);
  24-состояние Temperley HMM (`LIKELIHOOD_GAIN=0.35`, забывание `γ=exp(-Δt/τ_key)`, 4 режима `SCALE_BIAS`),
  `flat_fit`-гейт по доле активных pc (`c_hat>0.25`, EMA 0.35, `flat_fit`), энтропийный гейт, `RAW/ADAPT/LOCK`
  (LOCK: среднее первых 4 кадров или `setLockedChroma`); `g_str[12]`, chord-change `p_chg`,
  damper-огибающая (attack 15 мс / hold `ADV_ML_DAMPER_HOLD_MS` / release 100 мс). Триггер смены аккорда:
  `p_chg>θ_chg` (`θ=clip(1.04-0.30*sens/100,0.50,0.99)`), `voicing>0.35`, рефрактер 180 мс, проверка
  реального гармонического сдвига (`c_hat` L1/cos/доля активных pc) и монофонический ACF/YIN-гейт
  (подавляет мелодические ноты: G2 `58 → 8` триггеров, OOD latency `20 мс`).
  `alignas(64) HarmonyTelemetry` (raw chroma, g_str, key_major/minor, entropy, w_key, p_chg, damper_gate,
  key_index, frame_counter, mode/bias/flags); lock-free snapshot double-buffer в `VesperaEngine`.
- `StringsStage` (`strings_stage.h`): 24 волновода `C2..B3`, 6× `__m128` (4 струны/вектор), единый
  `writePos_`; калибровка `N_int+δ` по фазовой задержке всех фильтров петли в `prepare/configureLoop`
  (Thiran allpass `δ∈[0.25,1.25]` + dispersion allpass объединены в один 2-го порядка allpass; loss LPF;
  DC-block 18 Гц; loop soft-clip cubic Padé); детерминированные таблицы `kDetunePattern`, `kTapFraction`,
  `kLfoRate`; pre-filter HPF 145 Гц (12 дБ/окт) + LPF 4.2 кГц + `tanh(1.6x)/1.6`; Bark-маска `0.18`
  (`−14.895 дБ`) на `C2..G2` для секунд/терций/септим, L2-нормировка, taper `CORE_STRINGS^1.8`,
  `out_scale=0.29`, выходной HPF 140 Гц на шине (включая ветку `to_chamber`), панорама `±0.30` equal-power.
  Режимы: `Piano` (frequency-descending T60, демпфер ML `0.45` только в Piano), `Cello` (bloom-огибающая,
  независимые LFO 0.22–0.48 Гц ±4 cent на струну, демпфер выключен), `Drone` (T60>=4 с, в `LOCK` петлевой
  RMS-AGC `g_loop=clamp(g_decay*(0.03²/E)^0.05,0.990,0.9998)`, демпфер выключен). `CORE_STRINGS=0` — строгий
  нулевой выход; `ADV_STR_CHAMBER_SEND` делит выход между direct и входом `CHAMBER`.
- `VesperaEngine` граф: `Input Trim → ML sidechain (0 ms audio delay) → WARMTH Stage1 → (Pre Opto) →
  STRINGS (direct + to_chamber) → CHAMBER → (Post Opto) → +direct → SYS_MIX → SYS_OUTPUT → SafetyLimiter`.
  Hard-Bypass: `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` — 8 мс fade и побитовый `out == in`;
  `CORE_CHAMBER_ON=false` байпасит весь Полюс A. Hibernation: 2.0 с одновременной тишины входа И выхода
  (< −120 dBFS), запрет сна при `CORE_HARMONY=LOCK` (и `ADV_AETHER_LATCH=Momentary Freeze` при ON Aether),
  0-сэмпловое пробуждение. Lock-free телеметрия: peaks, `sleepTransitions`, `wakeTransitions`,
  `nonFiniteCount`, `optoGrMeanDb`, `HarmonyTelemetry` snapshot.

## 5. UI и CLI контракт `v0.3.0`

- `VesperaAudioProcessorEditor`: фиксированный `960×720` (`setConstrainer(nullptr); setResizable(false,false)`),
  палитра `#151311 / #261A13 / #C5A265 / #E8DCC8`, шрифты `EBGaramond12-Bold`, `UISans-Regular`, `UISans-Bold`,
  не-ASCII только через `fromUTF8`, без таймеров (0% GUI CPU в покое); статус `v0.3.0`.
- `vespera_ui_snapshot --out <png>`: `960×720` PNG + JSON (3 шрифта, `splash_screen=false`, `pass=true`).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset P1..P6,P10] [--param ID=VAL]`, `--null-test`,
  `--silence-test`, `--rt-alloc-test`, `--multi-sr-test` (25 комбинаций + RTF стадий/движка),
  `--hibernation-test` (хвост + LOCK), `--limiter-test`, `--dead-control-2b [--in]`, `--feedback-stress-test`,
  `--triode-core --in --out`, `--ml-dump --in [--out]`, `--ml-parity-dump --in [--out]`,
  `--strings-render --in --out [--ml-in] [--param]`, `--dead-control-3b [--in]`.

## 6. Валидация `validate_iter_3b.py` и результаты

- `src/scripts/validate_iter_3b.py` → `docs/iterations/iter_3b/plots/validation_iter_3b.json`: **37 PASS / 0 FAIL**
  (`~22 с`), включая регресс 2B 24/24 (в 2B-регресс-гейтах `CORE_STRINGS=0`) и 13 новых гейтов 3B.
- 3B ML: header `50 745 B` (<60 KB), C++↔NumPy max Δ feature `7.8e-8`, logit `5.58e-6`; E1 top-1 E `1.0`;
  Em→F#maj7 latency `20 мс`; entropy guard cluster drop `<0.15` за `40 мс`, tonal `w_key 0.94`;
  OOD Odin II (held-out): Chroma F1 raw `0.5778` / `g_str 0.6839`, event Chord-Change F1 `1.0` (12/12, 0 FP),
  frame F1 `0.5714`, latency mean/max `20/20 мс`; G2 melody triggers `8` (прототип 3A: `58`).
- 3B STRINGS: Bark mask `−14.895 дБ`; LOCK/Drone stress peak `−0.49 dBFS` pre-limiter, DC `−105.15 dBFS`,
  0 NaN/Inf; Smart Piano Damper на C++-хуке: extra damping `76.06 дБ` / 180 мс, click ratio `0.495`;
  `CORE_STRINGS=0` stage max `0.0`; dead-control 3B `16/16`, min diff `0.001357` (`ADV_STR_INHARMONICITY`).
- 2B доработки: Warmth alias-SNAR `73.58 дБ` (>70; модель HIIR<8>), H2/H3 на 220 Гц W50 `−27.63/−29.99 дБ`;
  Stage1 RTF `0.00293` (<=0.003), STRINGS `0.00366` (<=0.0045), ML Brain `0.00185` (<=0.004);
  полный движок RTF `0.01251 @48k` (<0.015), `0.02520 @96k` (<0.030); feedback stress pre/post
  `<=+6 / <=−0.09 dBFS`, DC `<−70 dBFS`; Hibernation `433` блока до сна (хвост+2 с), speedup `173×`,
  `locked_ok=true` (в LOCK сна нет), denormal ratio `0.974`; zero-bypass `0.0`; Multi-SR инвариантность `<1 dB`.
- 2B регресс: mono compat/Sub Anchor, Multi-SR 25/25, sharpness <1.80, voicing distinct >1.5 dB,
  SYS_MIX 50% без +3 дБ, registry 48/48, null-test `0.0`, silence `−1000 dBFS`, limiter `−0.10 dBFS`,
  rt-alloc `0`, utf8/dsp-isolation/SSE2/modal nuggets PASS.
- Диагностика 3B: G1_20_rach full P1 centroid `312.3 Hz` (dry `378.5 Hz`, prototype 3A `254 Hz`; ratio `0.825`);
  my_di ML: G1_20_rach top C# minor (`mean 0.092`, `w_key 0.294`, triggers 0), G2_tsvetok_melody top D minor
  (`mean 0.216`, `w_key 0.549`, triggers 8); 8 C++ audition WAV (float32 48 кГц stereo, RMS −18.0 dBFS,
  peak <= −1.0 dBFS) в `data/iter_3b/audition/` (gitignored); UI snapshot `docs/iterations/iter_3b/plots/ui_snapshot_3b.png`.
- Архив Фазы A: `validate_iter_3a.py` — 11 PASS / 0 FAIL; `validate_iter_2b.py` — 24 PASS / 0 FAIL
  (исторический прогон 2B); `validate_iter_2a2.py` — 19 PASS / 0 FAIL; `validate_iter_1b.py` — 15 PASS / 0 FAIL;
  `validate_iter_1a.py` — 17 PASS / 0 FAIL.

## 7. Известные ограничения текущего состояния

- `AETHER` в C++ отсутствует (stub, `CORE_AETHER_ON` участвует только в hard-bypass/freeze-логике);
  его реализация — `4A/4B`, боевой UI — `5A/5B`.
- 48 APVTS ID заморожены; advanced-параметры `AETHER` зарегистрированы, но в `process` пока не участвуют.
- VQT в C++ считается в `double` (точность/паритет), а не в 12×`__m128 float`; SSE2-векторизованы
  `WARMTH` (HIIR<8>, Hammer Felt L/R) и `STRINGS` (6×`__m128`).
- Anti-grum калибровка STRINGS: pre-HPF 145 Гц, output HPF 140 Гц, `out_scale=0.29` (core 100 ≈ dry по RMS,
  core 35 ≈ −16 дБ к dry), frequency-descending T60 Piano; полный P1 на G1_20_rach всё ещё темнее dry
  по centroid (`0.825` от dry), но провал 3A `254 Hz` устранён (+58 Гц); `band_100_250_share` растёт
  за счёт `CHAMBER` и является диагностикой, а не гейтом.
- Warmth 2B bloom-каскад фактически имеет перекрытые полосы (вклад < −86 дБ) и отключён как
  эквивалентная оптимизация; pre-drive выше 50% смягчён (`max 14 дБ` при 100% по точной формуле).
- Hibernation считает 2.0 с одновременной тишины входа И выхода; для хвостов требуется ~4.6 с до сна
  (2 с после затухания), сон не включается в `LOCK`/Freeze; 0-сэмпловое пробуждение сохранено.
- `user/gtr_audio/` (Kasper DI, `my_di/`, Odin II) — read-only, gitignored; `data/iter_*` — gitignored;
  Windows VST3 v0.3.0 задеплоен системно (MD5 `be0fa227ebe98008f25f838cef29caca`); per-user дубль отсутствует; push/tag/release
  не выполнялись.
