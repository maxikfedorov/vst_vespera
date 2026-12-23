# VESPERA — As-Is спецификация репозитория (v0.4.0, Итерация 4B)

Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
  (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), GNU GPLv3, версия `0.4.0`.
- Боевой C++20/SSE2 тракт Полюса A: `WARMTH + CHAMBER + STRINGS + ML Harmony Brain`
  (гибрид **80% `PathB_DiffuseWood` + 20% `PathC_Transformer`**); Полюс B: боевой `AETHER`
  (`aether_stage.h`); 48 APVTS ID заморожены; боевой UI остаётся `v0.3.0`-уровня до `5A/5B`.
- Документы: `docs/MANIFEST.md`, `docs/PARAMETER_REGISTRY.md` (48 параметров),
  `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`, Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`,
  RFC 2B `iter_2a/iter_2a_rfc_2b.md`, RFC 3B `iter_3a/iter_3a_rfc_3b.md`, RFC 4B `iter_4a/iter_4a_rfc_4b.md`.
- Отчёты итераций: `iter_0/`, `iter_1a/`, `iter_1b/`, `iter_2a/`, `iter_2a2/`, `iter_2a3/`, `iter_2b/`,
  `iter_3a/`, `iter_3b/`, `iter_4a/`, `iter_4b/`.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `CMakeLists.txt` (`project(Vespera VERSION 0.4.0)`), `.gitignore`, `AGENTS.md`, `requirements.txt`,
  `docs/`, `src/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only;
  `gtr_audio/BaritoneGuitar_DI_Kasper/`, `gtr_audio/my_di/`, `gtr_audio/Odin2_DP_notes_036-100/`).
- `src/dsp/`: `parameter_registry.h` (48 `Param`, `ParamSpec`, `ParameterSnapshot`), `fast_math.h`,
  `warmth_stage.h`, `chamber_stage.h`, `ml_harmony_brain.h`, `vespera_harmnet_weights.h` (50 745 B),
  `strings_stage.h`, `aether_stage.h`, `vespera_engine.h/.cpp`.
- `src/processor/`: `parameter_layout.h/.cpp`, `plugin_processor.h/.cpp`, `plugin_editor.h/.cpp`;
  `src/ui/vespera_look_and_feel.h/.cpp`; `src/cli/`: `wav_io.h/.cpp`, `vespera_cli.cpp`, `vespera_ui_snapshot.cpp`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`,
  `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`..`validate_iter_4b.py`,
  `proto_warmth_chamber_2a.py`, `validate_iter_2a2.py`, `eda_my_di_2a2.py`, `render_max_audition_2a2.py`,
  `explore_paths_2a3.py`, `validate_iter_2b.py`, `train_harmnet_3a.py`, `proto_strings_ml_3a.py`,
  `validate_iter_3a.py`, `validate_iter_3b.py`, `proto_aether_4a.py`, `validate_iter_4a.py`, `validate_iter_4b.py`.
- `cmake/toolchain-mingw-w64-x86_64.cmake`, `cmake/mingw_win_shim/Windows.h`; `docs/runbooks/*`;
  `assets/` (4 TTF + 5 PNG, `VesperaAssets`); `build_linux/`, `build_win/`, `data/iter_*` — gitignored.
- `data/iter_4b/audition/` — 9 C++ audition WAV полного 4-модульного тракта (gitignored);
  `docs/iterations/iter_4b/plots/validation_iter_4b.json` — машинный отчёт 4B.

## 3. Сборка, toolchain и зависимости

- Единые флаги Linux и MinGW-w64: `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`;
  AVX2/AVX-512/native tuning отсутствуют; `CMAKE_CXX_STANDARD 20`; include-путь `external` для `hiir/...`.
- Зависимости: `external/JUCE` `7.0.12`, `external/hiir` `v1.50` (include-only; NAM/Eigen/ML-рантаймы не подключены).
- Python `.venv` 3.10.12: `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`,
  `Pillow 11.3.0`, `torch 2.14.1+cpu`, `numba 0.68.1`.
- Linux Release (`build_linux/`, gitignored): `vespera_dsp`, `vespera_wavio`, `VesperaPlugin`,
  `vespera_cli`, `vespera_ui_snapshot` (`JUCE_MODAL_LOOPS_PERMITTED=1` только здесь), `Vespera_VST3`, `Vespera_Standalone`.
- Windows Release (`build_win/`, gitignored, MinGW-w64 posix): `Vespera_VST3`, `Vespera_Standalone` (`v0.4.0`);
  `-static`, `strip --strip-unneeded`, `VST3_AUTO_MANIFEST FALSE`, splash/report app usage off.
- Windows VST3 `v0.4.0`: `0` MinGW DLL, 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab;
  системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3`, MD5 совпадает, per-user дубль отсутствует.

## 4. C++20 DSP-тракт `WARMTH + STRINGS + CHAMBER + ML + AETHER` и 48 параметров

- `parameter_registry.h`: 48 параметров (0..47), `kParamSpecs[48]` (ID, Display Name, тип, диапазон/опции,
  default, 7 `logarithmic` осей, `choiceLabels`); `ParameterSnapshot` (`alignas(64)`, `std::array<float,48>`).
- `VesperaEngine`: стерео/моно; `0` аллокаций/мьютексов/syscalls в `process`; scratch-буферы выделяются
  в `prepare()`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); `0` JUCE-заголовков в `vespera_dsp`.
  Граф: `Input Trim → ML sidechain (0 ms) → WARMTH Stage1 → (Pre Opto) → STRINGS (direct + to_chamber)
  → CHAMBER → (Post Opto) → +direct → Routing (Serial / Parallel / Strings→Aether) → AETHER
  → SYS_MIX → SYS_OUTPUT → SafetyLimiter`.
  Hard-Bypass: `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` — 8 мс fade и побитовый `out == in`.
  `CORE_CHAMBER_ON=false` байпасит Полюс A; `CORE_AETHER_ON=false` возвращает Pole A без изменений.
  Hibernation: 2.0 с одновременной тишины входа И выхода (< −120 dBFS), запрет сна в `LOCK` и при
  `ADV_AETHER_LATCH=Momentary Freeze` (ON Aether), 0-сэмпловое пробуждение, сброс `AETHER`.
- `WarmthStage`: Hammer Felt (control-rate 8 сэмплов, TPT LPF + micro-comp), 2× HIIR<8> SSE2 94 дБ
  + Class-A triode ADAA1, pre-drive, DC-block 15 Гц; Opto-Sustain T4B (`depth=11*x^1.5*r*opto` дБ,
  attack 10 мс, release 60/800 мс, knee 10 дБ, thr −30 dBFS, control-rate 16, Pre/Post-Chamber);
  `processTriodeCore` для alias-SNAR.
- `ChamberStage`: mono excitation `mid=0.5*(L+R)`; voicing formant tilt; 8 мягких низких мод 80–450 Гц
  в `2× __m128` TPT/ZDF SVF (коэффициенты кэшируются по параметрам); controlled semi-hollow feedback
  (BPF 220–1400 Гц, задержка 5.5 мс, ADAA1 tanh, RMS-лимитер <0.92, control-rate 16);
  Side = HPF6 400 Гц → 5× Schroeder allpass → `sideGain=0.64*width*rc` → LR4+LR4 HPF `ADV_SUB_ANCHOR_HZ`;
  `CORE_CHAMBER=0` — строгий no-op.
- `StringsStage`: 24 волновода `C2..B3`, 6× `__m128`; калибровка `N_int+δ` по фазовой задержке;
  Thiran + dispersion allpass, loss LPF, DC-block 18 Гц, loop soft-clip cubic Padé; pre-filter HPF 145 Гц
  + LPF 4.2 кГц + `tanh(1.6x)/1.6`; Bark-маска `0.18` на `C2..G2`; режимы Piano/Cello/Drone;
  `CORE_STRINGS=0` — строгий нулевой выход; `ADV_STR_CHAMBER_SEND` делит выход direct / to_chamber.
- `HarmonyBrain`: сайдчейн `mid` → 4-полюсный Butterworth LPF + децимация `D=max(1,round(sr/6000))`
  → 48 комплексных VQT `C2..B5` → 50 признаков @100 Гц → `VesperaHarmNet` (9 222 `float32`, base64
  декодируется один раз в `prepare()`) → 24-состояние Temperley HMM (`LIKELIHOOD_GAIN=0.35`, 4 режима
  `SCALE_BIAS`), `flat_fit`, энтропийный гейт, `RAW/ADAPT/LOCK`; `g_str[12]`, `p_chg`, damper-огибающая
  (attack 15 мс / hold `ADV_ML_DAMPER_HOLD_MS` / release 100 мс). Chord-change триггер:
  `p_chg>θ_chg` (`θ=clip(1.04-0.30*sens/100,0.50,0.99)`), `voicing>0.35`, рефрактер 180 мс,
  harmonic-shift и монофонический ACF/YIN гейты; при `ADV_ML_CHORD_SENS>60%` оба гейта плавно
  ослабляются (default 60% сохраняет поведение 3B; G2 melody <=10 триггеров, G1_20_rach ловится при 85–100%).
  `alignas(64) HarmonyTelemetry`; lock-free snapshot double-buffer в `VesperaEngine`.
- `AetherStage` (`aether_stage.h`, `0` аллокаций в `processWet`, `4× __m128`, буферы в `prepare()`):
  - 0-ms 2-band Transient Suppressor (кроссовер 1.5 кГц, dual-envelope fast/slow, control-rate 32),
    pre-delay 0..60 мс, 4-каскадный normalized lattice allpass (`|H|=1`), mono downmix;
  - N=16 FWHT FDN (`4× __m128`, длины `[1399..3547]` nextPrime по SR), пассивные matched-Z фильтры
    (low shelf 180 Гц + air pivot `ADV_AETH_AIR_FREQ` + high shelf 10.5 кГц, объединённые в 4th-order
    DF2T, `max|H_loop|<=0.9997`), 8-линейная скрытая lattice-модуляция (LUT sin, control-rate 16),
    CFWR-ADAA1 (smooth `|x|` `ε=0.005`, `HIIR<8>` 2× вокруг rectifier, DC-block 120 Гц, микро-инжекция),
    Smart Piano Damper от ML `damper_gate` (10 мс сглаживание, `g_eff` сжатие), Freeze
    (`ADV_AETHER_LATCH=Momentary Freeze`: mute main send, `g_loop→0.9997`);
  - ортогональный стерео-выход `cL/cR` + комплемент `cL2/cR2` (2-полосный HPF trim 16/22 кГц),
    физический Mid-anchor Side HPF LR4+LR4 на `220 Гц`, DC-block 20 Гц, output air tilt 3.5 кГц
    (нейтрален при дефолте), `OUTPUT_GAIN=12`;
  - `CORE_PEDAL=0` → строгий побитовый `0.0` wet; `ADV_ROUTING_MODE` Serial/Parallel/Strings→Aether;
  - `--aether-ir` (стерео-IR), `--aether-wet` (pure wet), `--aether-cfwr-core` (изолированный
    CFWR-ADAA1), `--aether-stress`, `--aether-smart-damper` — диагностические режимы CLI.

## 5. UI и CLI контракт `v0.4.0`

- `VesperaAudioProcessorEditor`: фиксированный `960×720` (`setConstrainer(nullptr); setResizable(false,false)`),
  палитра `#151311 / #261A13 / #C5A265 / #E8DCC8`, шрифты `EBGaramond12-Bold`, `UISans-Regular`, `UISans-Bold`,
  не-ASCII только через `fromUTF8`, без таймеров (0% GUI CPU в покое); статус `v0.4.0`.
- `vespera_ui_snapshot --out <png>`: `960×720` PNG + JSON (3 шрифта, `splash_screen=false`, `pass=true`).
- `vespera_cli`: `--dump-params`, `--in/--out [--preset P1..P6,P8,P10,P11,P12] [--param ID=VAL]`, `--null-test`,
  `--silence-test`, `--rt-alloc-test`, `--multi-sr-test` (25 комбинаций + RTF стадий/движка, включая
  `chamber_stage_rtf_48k` и `aether_stage_rtf_48k`), `--hibernation-test`, `--limiter-test`,
  `--dead-control-2b`, `--feedback-stress-test`, `--triode-core`, `--ml-dump`, `--ml-parity-dump`,
  `--strings-render`, `--dead-control-3b`, `--dead-control-4b`, `--dead-control-all`,
  `--aether-ir [--ir-seconds S] [--ir-sr HZ]`, `--aether-wet`, `--aether-cfwr-core`, `--aether-stress`,
  `--aether-smart-damper`.
- Пресеты: `P1_Concert_Grand`, `P2_Intimate_Felt`, `P3_Solo_Cello`, `P4_Opera_Baritone`,
  `P5_Cathedral_Organ`, `P6_Monolith_Bloom`, `P8_Cathedral_Principal`, `P10_Drone_Lock`,
  `P11_Silk_Plate`, `P12_Crystal_Halo` — базовые полные пресеты с активными обоими полюсами.

## 6. Валидация `validate_iter_4b.py` и результаты

- `src/scripts/validate_iter_4b.py` → `docs/iterations/iter_4b/plots/validation_iter_4b.json`:
  полная регрессия `validate_iter_3b.py` (37/37, перенаправленная в `data/iter_4b/reg3b/`) +
  18 новых гейтов 4B (итого 19/19 PASS): FDN passivity/orthogonality, инвертированный `T60(f)`,
  IACC + строгий `Side<120`, full-mix mono coloration, tail tonal, CFWR alias-SNR, Sharpness,
  Fluctuation, Smart Damper, Freeze/stress/DC, zero-bypass + dead-control 14/14 и 48/48,
  AETHER Multi-SR, CPU budget, version 0.4.0, Windows build/deploy, 9 audition WAV.
- CPU полного 4-модульного движка: `RTF < 0.015 @ 48 kHz` и `< 0.030 @ 96 kHz` (минимум 5 прогонов
  внутри `--multi-sr-test`, validator берёт лучший из повторов при шумной общей машине).
- `aether_stage.h`/`vespera_engine` — единственные новые боевые DSP-файлы 4B; `user/` read-only;
  vision и субагенты не использовались; `git push/tag/release` без прямой команды не выполнялись.

## 7. Границы следующего этапа (`5A/5B`)

- Боевой UI-консоль `v1..glow_v4`, спрайты, `SpriteMipCache`, `Chroma Astrolabe`, 5 вкладок `Advanced`
  (36 контролов + 5 полотен), `TopSystemBar 960×48`, 15 пресетов, `AboutOverlay`, `MidiCcRouter`,
  масштаб 85–150%, фиксированное окно; `utf8_source_audit == 0`, Legibility/Padding/Contrast audit,
  0% GUI CPU в покое, Windows VST3 деплой.
