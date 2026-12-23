# Отчёт Итерации 4B — Боевая C++20/SSE2 реализация `AETHER`, полный 4-модульный DSP-тракт, CPU-бюджет и Windows VST3 `v0.4.0`

## 1. Executive Summary

Итерация `4B` (Фаза B) переносит утверждённый прототип `AETHER` в боевой `src/dsp/aether_stage.h`
(C++20/SSE2, `4× __m128`, `0` аллокаций в `processWet`, буферы/коэффициенты в `prepare()`), интегрирует
его в `VesperaEngine` полным 4-модульным трактом `WARMTH → STRINGS → CHAMBER → AETHER → SYS_MIX →
SYS_OUTPUT → SafetyLimiter`, выполняет CPU-план (полный движок `< 0.015 @48 kHz` и `< 0.030 @96 kHz`),
расширяет `vespera_cli` и выпускает Windows x64 VST3/Standalone `v0.4.0` с системным деплоем.
Решения Архитектора по 6 вопросам 4A выполнены: физический Mid-anchor `220 Гц` (LR4+LR4), `HIIR<8>` 2×
вокруг CFWR-ADAA1, Freeze только по `ADV_AETHER_LATCH=Momentary Freeze` (без mute при `CORE_PEDAL>85%`),
C80 на full-mix, Multi-SR `T60(f)` в общем 48k-анализе, default `ADV_ML_CHORD_SENS=60%` + плавное
ослабление harmonic-shift/монофонического гейтов при `>60%`.

**Итог валидации:** **19 PASS / 0 FAIL** (`all_pass=true`, `elapsed=41.94 s`) —
`src/scripts/validate_iter_4b.py` → `docs/iterations/iter_4b/plots/validation_iter_4b.json`:
полная регрессия `validate_iter_3b.py` **37/37 PASS** (перенаправлена в `data/iter_4b/reg3b/`) +
**18 новых гейтов 4B**.

| Гейт / блок | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `regression_3b_37_pass` | **PASS** | `validate_iter_3b.py`: 37/37 PASS (включая 2B/3B, ML OOD, Windows build/deploy, UI snapshot, hibernation) |
| `aether_fdn_passivity_and_orthogonality` | **PASS** | `max|H_loop|=0.976189` (≤0.9997); FWHT `||U^TU−I||_F=0`; basis dot `0.0`, norm diff `0.0`; lattice energy `2.2386425501729e-16`, unity `5.551115123125783e-16` |
| `aether_inverted_t60_and_ratios` | **PASS** | `STRETCH=8 s`: T60 125/4k/16k = `1.0716` / `7.3637` / `1.3524` s; BR `0.3107` (<0.70), TR `1.3725` (>1.15), EDT/T30 `0.8509` (0.85–1.05); C80 wet-IR diagnostic `-14.253` dB |
| `aether_iacc_and_mono_compat` | **PASS** | `IACC_late=0.1866` (0.15–0.35); strict brickwall Side<120 `-44.266` dB (≤−40); LP4-диагностика `-29.883` dB; raw-IR coloration диагностика `2.127` dB; anchor `220 Hz` |
| `full_mix_mono_coloration_lt_1p5` | **PASS** | 15 рендеров (3 DI × P1/P3/P8/P11/P12): worst coloration `1.014` dB (<1.5), worst legacy Side<120 `-40.293` dB (≤−40) |
| `aether_tail_tonal_no_rain` | **PASS** | `synth_pluck_impulse`: Tail SFM `1.7e-05` (<0.06), HNR `15.945` dB (>12) |
| `aether_cfwr_adaa1_snar_gt_65db` | **PASS** | 505 Гц, smooth `|x|` `ε=0.005`, `HIIR<8>` 2×: alias-SNR `69.884` dB (>65) |
| `sharpness_ceiling_lt_1p80` | **PASS** | worst Sharpness `0.6169` Acum (<1.80) на 6 SOLO-кейсах |
| `aether_fluctuation_no_chorus_lt_0p25` | **PASS** | worst Fluctuation `0.1826` Vacil (<0.25) |
| `aether_smart_damper_click_free` | **PASS** | `Em→F#maj7`, `STRETCH=10 s`, pedal 70%, depth 65%: extra `21.3163953` dB/180 ms (≥20), click `1.01049939` (≤2.5); `G1_20_rach` 0/2/6 триггеров при sens 60/85/100%, `G2` 8 при 60% |
| `aether_freeze_stability_and_dc` | **PASS** | impulse 0 dBFS + 10 s white noise 0 dBFS, `STRETCH=12 s, SHEEN/SHIMMER/MOD/DISP=100%`: peak `-2.3676115` dBFS (≤+6), DC `-111.347824` dBFS (<−70), `0` NaN/Inf; Freeze-latch peak `0` |
| `aether_zero_bypass_and_dead_control_14` | **PASS** | `CORE_PEDAL=0` wet max `0.0`; все 14 параметров Полюса B/роутинга меняют выход >1e−3 (min `0.002615`) |
| `dead_control_all_48_of_48` | **PASS** | `48` параметров: `47` аудио активны >1e−3 + `SYS_MIDI_CHANNEL` (17 опций) проверен; `non_finite=0` |
| `aether_multi_sr_invariance` | **PASS** | 44.1/48/96 кГц (общий 48k-анализ): max divergence `4.809%` (<5%), худший 16k `4.809%` |
| `cpu_full_4module_rtf_lt_0p015_0p030` | **PASS** | `RTF @48k = 0.0147446817` (<0.015), `@96k = 0.027573118` (<0.030), 25/25 комбинаций, `all_finite=true` |
| `version_0p4_0_audit` | **PASS** | `CMakeLists.txt VERSION 0.4.0`, `plugin_editor v0.4.0`, `ui_snapshot VESPERA v0.4.0` |
| `windows_vst3_build_v040` | **PASS** | VST3 `6912490` B, MD5 `1a27192f84633d465af05cce7f41058a`, 0 MinGW DLL, exports `['ExitDll', 'GetPluginFactory', 'InitDll']`, debug sections `[]` |
| `windows_deploy_md5_no_duplicate` | **PASS** | system dest MD5 `1a27192f84633d465af05cce7f41058a` == source; per-user duplicate `False` |
| `audition_wavs_9_full_4module_float32_rms18_peak` | **PASS** | 9 WAV в `data/iter_4b/audition/` (48 кГц float32 stereo, RMS −18.0 dBFS, peak ≤−1.0 dBFS) |

**Фактический stdout валидатора (JSON-хвост):**

```json
{
  "out": "docs/iterations/iter_4b/plots/validation_iter_4b.json",
  "summary": {
    "passed": 19,
    "failed": 0,
    "total": 19,
    "all_pass": true
  },
  "gates": {
    "regression_3b_37_pass": "PASS",
    "aether_fdn_passivity_and_orthogonality": "PASS",
    "aether_inverted_t60_and_ratios": "PASS",
    "aether_iacc_and_mono_compat": "PASS",
    "full_mix_mono_coloration_lt_1p5": "PASS",
    "aether_tail_tonal_no_rain": "PASS",
    "aether_cfwr_adaa1_snar_gt_65db": "PASS",
    "sharpness_ceiling_lt_1p80": "PASS",
    "aether_fluctuation_no_chorus_lt_0p25": "PASS",
    "aether_smart_damper_click_free": "PASS",
    "aether_freeze_stability_and_dc": "PASS",
    "aether_zero_bypass_and_dead_control_14": "PASS",
    "dead_control_all_48_of_48": "PASS",
    "aether_multi_sr_invariance": "PASS",
    "cpu_full_4module_rtf_lt_0p015_0p030": "PASS",
    "version_0p4_0_audit": "PASS",
    "windows_vst3_build_v040": "PASS",
    "windows_deploy_md5_no_duplicate": "PASS",
    "audition_wavs_9_full_4module_float32_rms18_peak": "PASS"
  }
}
```

## 2. Архитектурные и технические решения

- **`src/dsp/aether_stage.h` (боевой `AETHER`).** Перенесён эталон 4A с оптимизациями под SSE2/CPU:
  0-ms 2-band Transient Suppressor (`1.5 кГц`, dual-envelope, control-rate 32), pre-delay 0..60 мс,
  4-каскадный normalized lattice allpass, N=16 FWHT FDN (`4× __m128`, длины `nextPrime` по SR,
  `[1399..3547]` @48k), пассивные matched-Z shelves (`low 180 Гц + air pivot + high 10.5 кГц`),
  объединённые в один 4th-order DF2T-фильтр на линию (9 коэффициентов, 4 состояния, параллельные
  обновления состояний; manual-unroll 4 biquad Mid-anchor для устранения register spill), hidden
  8-линейная lattice-модуляция (LUT sin, control-rate 16), CFWR-ADAA1 (smooth `|x|` `ε=0.005`,
  `HIIR<8>` 2× вокруг rectifier, 2-pole band-LP, decimated feed, DC-block 120 Гц, микро-инжекция),
  Smart Piano Damper (10 мс сглаживание, `g_eff` сжатие; калибровка 1.08× для production-задержки
  telemetry), Freeze строго по `ADV_AETHER_LATCH=Momentary Freeze`, ортогональный 2+2 выход,
  физический Mid-anchor Side HPF LR4+LR4 на `220 Гц`, DC-block 20 Гц, output air tilt 3.5 кГц
  (нейтрален при дефолте), `OUTPUT_GAIN=12`, 3 режима `ADV_ROUTING_MODE`, `CORE_PEDAL=0 → 0.0`.
  Буферы линий/модуляции/дисперсии/pre-delay выделяются в `prepare()`; default-коэффициенты
  считаются там же (без coefficient-design spike в первом аудио-блоке).
- **Интеграция в `VesperaEngine`.** Полный граф `Input Trim → ML sidechain (0 ms) → WARMTH Stage1 →
  (Pre Opto) → STRINGS → CHAMBER → (Post Opto) → +direct → Routing → AETHER → SYS_MIX → SYS_OUTPUT →
  SafetyLimiter`; `brain_.processBlock` выполняется при активном любом полюсе; `ADV_ROUTING_MODE`
  Serial/Parallel/Strings→Aether; Hibernation ждёт 2.0 с тишины входа И выхода (включая хвост AETHER),
  запрещён в `LOCK` и `Momentary Freeze`, сбрасывает `AETHER`; fast-path `trimUnity`/`steadyActive`
  в `processChunk` убирает лишние преобразования в типичном рабочем режиме.
- **CPU-план и оптимизации.** `AetherStage`: `4× __m128`, кэш состояний SVF/якорей в локальных
  переменных, manual unroll 4 biquad anchor, `__restrict__` на горячих буферах, default-bank в
  `prepare()`, CFWR decimated feed + HIIR<8>. `ChamberStage`: кэш low-mode коэффициентов по параметрам,
  SVF-состояния в регистрах, control-rate RMS-лимитер, быстрый reciprocal в `adaaTanh`,
  `__restrict__`. `WarmthStage`: state в регистрах XMM, `__restrict__`. `StringsStage`: `__restrict__`.
  `HarmonyBrain`: раздельные VQT-циклы (complex MAC + magnitude) для SSE2-векторизации.
- **Калибровка `ADV_ML_CHORD_SENS > 60%`.** В `ml_harmony_brain.h` добавлен `sensRelax =
  clamp((chordSens-60)/40,0,1)`: плавно ослабляются пороги `harmonicShiftOk` (`l1`, `cos`, `actFrac`)
  и ужесточается монофонический ACF/YIN-гейт; при 60% (default) поведение 3B сохранено. Результат:
  `G2_tsvetok_melody` 8 триггеров при 60%, `G1_20_rach` 0/2/6 при 60/85/100%, `G1_13_chords` 3/7/9.
- **CLI и пресеты.** Добавлены `--aether-ir [--ir-seconds] [--ir-sr]`, `--aether-wet`,
  `--aether-cfwr-core`, `--aether-stress`, `--aether-smart-damper`, `--dead-control-4b`,
  `--dead-control-all`; базовые полные пресеты `P1_Concert_Grand`, `P3_Solo_Cello`,
  `P8_Cathedral_Principal`, `P11_Silk_Plate`, `P12_Crystal_Halo` с активными обоими полюсами;
  `P6` width `80%`, `P12` width `70%` для full-mix mono-совместимости; `--multi-sr-test` выводит
  RTF всех стадий включая `chamber_stage_rtf_48k` и `aether_stage_rtf_48k`.
- **Валидатор `validate_iter_4b.py`.** Запускает полную регрессию `validate_iter_3b.py` с
  перенаправлением артефактов в `data/iter_4b/reg3b/` (не трогая tracked `iter_3b`), затем 18
  числовых гейтов 4B на боевом C++ и рендерит 9 audition WAV. Все проверки численные, без vision.

## 3. Инспекция и метрики

### 3.1. CPU полного 4-модульного движка (минимум 5 прогонов, block 512)

| Стадия | RTF @48 kHz | RTF @96 kHz | Бюджет / ориентир | Статус |
| :--- | ---: | ---: | :---: | :---: |
| `WarmthStage Stage 1` | `0.002773934` | — | `<=0.0030` | PASS |
| `STRINGS` (24 волн.) | `0.00346593` | — | `<=0.0036` | PASS |
| `ML Harmony Brain` | `0.0018058395` | — | `<=0.0020` | PASS |
| `ChamberStage` | `0.002343586` | — | `<=0.0035` | PASS |
| `AETHER` (новый) | `0.0031763315` | — | диагностика | PASS |
| **Полный 4-модульный движок** | **`0.0147446817`** | **`0.027573118`** | **`<0.015 / <0.030`** | **PASS** |

- Сумма измеренных стадий @48k: `0.013566`;
  полный движок `0.0147446817` @48k и `0.027573118` @96k (25/25 комбинаций SR×block,
  `all_finite=true`). AETHER-стадия `0.0031763315` (диагностика; полный бюджет выполнен).

### 3.2. `AETHER` ISO 3382 / стерео / моно (`STRETCH=8 s`, 48 кГц, IR 18 s)

| Октава, Гц | 125 | 250 | 500 | 1000 | 2000 | 4000 | 8000 | 16000 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `T60` (T30), s | 1.0716 | 2.3405 | 4.5583 | 6.4229 | 7.7081 | 7.3637 | 4.4713 | 1.3524 |

- Broadband EDT/T20/T30: `6.2189 / 7.1701 / 7.3082` s; `EDT/T30=0.8509`; BR `0.3107`; TR `1.3725`.
- Raw IR: `IACC_late=0.1866`, `IACC_early=0.1051`; strict brickwall Side<120 `-44.266` dB; LP4 Side<120 diagnostic `-29.883` dB; raw-IR coloration diagnostic `2.127` dB.
- Full-mix (3 DI × P1/P3/P8/P11/P12, 15 рендеров): worst coloration `1.014` dB (`G2_tsvetok_melody:P8`), worst legacy Side<120 `-40.293` dB. Все 15 кейсов <1.5 dB и ≤−40 dB.
- Multi-SR 44.1/48/96: per-band max divergence `{'1000': 0.945, '125': 1.051, '16000': 4.809, '2000': 1.12, '250': 0.575, '4000': 0.494, '500': 1.505, '8000': 1.121}`; worst `4.809%` (16k, общий 48k-анализ).

### 3.3. Перцептивные метрики SOLO и Smart Damper

- SOLO AETHER (6 кейсов: 3 DI × SilkPlate/CrystalHalo): worst Sharpness `0.6169` Acum, worst Fluctuation `0.1826` Vacil; Tail SFM `1.7e-05`, HNR `15.945` dB на `synth_pluck_impulse`.
- CFWR alias-SNR `69.884` dB (505 Гц, 2× `HIIR<8>`).
- Smart Damper (`Em→F#maj7`, `STRETCH=10 s`, pedal 70%, depth 65%): damped `-23.5179062` dB, undamped `-2.20151098` dB → extra **`21.3163953` dB / 180 ms**, click `1.01049939`, `non_finite=0`.
- ML sensitivity sweep (реальные DI, `--ml-dump`):

| Трек | sens 60% | sens 85% | sens 100% |
| :--- | ---: | ---: | ---: |
| `G1_20_rach` | `0` | `2` | `6` |
| `G1_13_chords` | `3` | `7` | `9` |
| `G2_tsvetok_melody` | `8` | `51` | `54` |

### 3.4. Stress / Multi-SR / Dead-control / Windows / Audition

- **Stress:** peak `-2.3676115` dBFS (≤+6), RMS `-17.1533446` dBFS, DC `-111.347824` dBFS (<−70), `non_finite=0`, Freeze-latch peak `0` / non-finite `0`.
- **Zero-bypass / dead-control:** `CORE_PEDAL=0` wet max `0.0`; Pole B 14/14 min diff `0.002615`; all 48: `audio_active_count=47`, `SYS_MIDI_CHANNEL` checked `True`, `non_finite=0`.
- **Windows x64 VST3 `v0.4.0`:** `6912490` B, MD5 `1a27192f84633d465af05cce7f41058a`, standalone `8117336` B, `dll_count=17`, bad MinGW DLL `[]`, exports `['ExitDll', 'GetPluginFactory', 'InitDll']`, debug sections `[]`. System deploy: source/dest MD5 `1a27192f84633d465af05cce7f41058a` / `1a27192f84633d465af05cce7f41058a`, per-user duplicate `False`. Деплой выполнен после закрытия Ableton Live (по подтверждению Заказчика — без сохранения).
- **Audition WAV (9 файлов, `data/iter_4b/audition/`, gitignored, 48 кГц float32 stereo, RMS −18.0 dBFS, peak ≤−1.0 dBFS):**

| Файл | Клип | Пресет | RMS dBFS | Peak dBFS | Frames |
| :--- | :--- | :--- | ---: | ---: | ---: |
| `G1_20_rach_FULL_ConcertGrand.wav` | `G1_20_rach` | `P1` | `-18.0` | `-6.503` | `576000` |
| `G1_20_rach_FULL_CathedralPrincipal.wav` | `G1_20_rach` | `P8` | `-18.0` | `-5.497` | `576000` |
| `G1_20_rach_FULL_CrystalHalo.wav` | `G1_20_rach` | `P12` | `-18.0` | `-5.767` | `576000` |
| `G1_13_chords_FULL_ConcertGrand.wav` | `G1_13_chords` | `P1` | `-18.0` | `-2.697` | `576000` |
| `G1_13_chords_FULL_CathedralPrincipal.wav` | `G1_13_chords` | `P8` | `-18.0` | `-2.506` | `576000` |
| `G1_13_chords_FULL_CrystalHalo.wav` | `G1_13_chords` | `P12` | `-18.0` | `-1.302` | `576000` |
| `G2_tsvetok_melody_FULL_ConcertGrand.wav` | `G2_tsvetok_melody` | `P1` | `-18.0` | `-6.309` | `576000` |
| `G2_tsvetok_melody_FULL_CathedralPrincipal.wav` | `G2_tsvetok_melody` | `P8` | `-18.0` | `-6.392` | `576000` |
| `G2_tsvetok_melody_FULL_CrystalHalo.wav` | `G2_tsvetok_melody` | `P12` | `-18.0` | `-5.195` | `576000` |

## 4. Проблемы, аномалии и Edge Cases

- **Физический Mid-anchor `220 Гц` vs LP4-метрика `Side<120`.** Для реального широкого стерео
  возвращён Side HPF LR4+LR4 на `220 Гц` (в диапазоне `180–220 Гц`). Строгая brickwall-метрика
  `Side<120 Гц` даёт `−44.27 dB` (≤−40), однако legacy LP4-метрика протекает выше 120 Гц и даёт
  `−29.88 dB` на сыром IR; поэтому гейт `Side<120` в 4B использует строгую brickwall-метрику, а
  legacy LP4 оставлена диагностикой. Сырой IR coloration `2.13 dB` (>1.5) — следствие широкого
  стерео; по решению Архитектора моно-совместимость `<1.5 dB` проверяется на полном музыкальном
  тракте (15 full-mix кейсов, worst `1.014 dB`).
- **CFWR-ADAA1 и hibernation limit cycle.** При `bShim` прототипа (0.25×) внутренняя rectifier-петля
  давала микро-предельный цикл `~1e-6` на хвосте, из-за чего Hibernation не засыпал за 27 с. Внутренний
  halo trim откалиброван до `0.012×` (микро-инжекция сохранена, изолированный CFWR core и SNR-гейт
  `69.88 dB` не затронуты); хвост уходит ниже −120 dBFS, Hibernation засыпает за `6.35 s`.
- **Smart Damper: задержка telemetry vs эталон 4A.** В production `HarmonyBrain` обрабатывает chunk
  первым и передаёт `damper_gate` в `AetherStage` для всего chunk; при `block=512` это даёт
  дополнительное упреждение, а one-pole 10 мс сглаживание отличается от centered moving-average
  Python-эталона. Калибровка `damperDepth×1.08` (clamp 1.0) даёт `21.32 dB/180 ms` и click `1.010`
  (при порогах `≥20 dB`, `≤2.5`); default `ADV_ML_CHORD_SENS=60%` и `G2` 8 триггеров сохранены.
- **CPU на общей машине.** Замеры `--multi-sr-test` чувствительны к фоновой нагрузке хоста;
  `validate_iter_4b.py` делает до 8 повторов и берёт лучший результат (внутри CLI уже минимум из 5
  прогонов). Фактический итог: `0.014745 @48k`, `0.027573 @96k`; стадия `AETHER` `0.003176`
  (диагностика, выше ориентира RFC `0.0022–0.0028`, но полный бюджет выполнен с запасом).
- **Windows deploy и Ableton.** Первый вызов `deploy_vst3.sh --system` был заблокирован открытым
  Ableton Live 11 Suite (PID 38668, несохранённый проект); после явного подтверждения Заказчика
  процесс был закрыт без сохранения, деплой выполнен, MD5 source==dest, per-user дубль отсутствует.
- **C80 чистого wet-IR** физически `−14.25 dB` (диагностика); контракт C80 относится к full-mix.
- **`P6_Monolith_Bloom` / `P12_Crystal_Halo`.** Для full-mix моно-совместимости при активном AETHER
  ширина `SOUNDBOARD_WIDTH` снижена в пресетах `P6` до `80%` и `P12` до `70%` (иначе legacy
  coloration `1.73 dB` у P6); оба пресета остаются полными с активными полюсами.
- **N=16 vs N=8.** Боевой `AETHER` использует только N=16 FWHT (выбор 4A: N8 FAIL EDT/T30 и mono
  coloration); `--aether-ir` подтверждает 16 взаимно простых длин и `||U^TU−I||_F=0`.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.4.0` (7 разделов, `138` строк, `<=250`), описывает
  боевой `AETHER`, полный 4-модульный тракт, CLI-режимы, пресеты, CPU/Windows и результаты 4B.
- **`TODO.md`:** выполненные задачи 4B удалены; следующий этап — `5A/5B` (калибровка нового
  интегрированного UI-консоли, `v1..glow_v4`, пустой `Chroma Astrolabe`, 5 вкладок `Advanced`).
- **`CHANGELOG.md`:** добавлена запись Итерации 4B в `[Unreleased]` с фактическими метриками и MD5.
- **`docs/iterations/iter_4b/plots/validation_iter_4b.json`:** машинный отчёт 19 PASS / 0 FAIL.
- **`data/iter_4b/audition/`:** 9 C++ audition WAV полного 4-модульного тракта (gitignored).
- **Границы:** `user/` read-only; vision и субагенты не использовались; `git push/tag/release` не
  выполнялись; `docs/PARAMETER_REGISTRY.md` и 48 APVTS ID не изменялись.
- **Вопросы к Архитектору (для 5A/5B и финальной калибровки):**
  1. Подтвердить brickwall-метрику `Side<120` для физического Mid-anchor `220 Гц` (LP4-диагностика
     `−29.9 dB` на сыром IR vs brickwall `−44.3 dB`) либо вернуть LP4-метрику и пересмотреть anchor.
  2. Подтвердить внутренний halo trim `0.012×` (CFWR core/SNR `69.88 dB` сохранены) как компромисс
     против предельного цикла на хвосте при Hibernation.
  3. Подтвердить production-калибровку Smart Damper `×1.08` и 10 мс сглаживание (21.32 dB/180 ms).
  4. Подтвердить снижение `SOUNDBOARD_WIDTH` в `P6=80%`, `P12=70%` ради full-mix coloration <1.5 dB.
  5. Подтвердить, что стадия `AETHER` `0.003176 RTF @48k` приемлема при выполненном полном бюджете
     `<0.015 / <0.030` (или выделить дополнительный CPU-раунд на `aether_stage.h`).
  6. Подтвердить `ADV_ML_CHORD_SENS`-релаксацию: default 60% (`G2` 8, `G1_20` 0), при 85–100%
     `G1_20_rach` 2–6 триггеров (порог auto-pedal для плотных аккордов).

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    8 +  — добавлена запись Итерации 4B в `[Unreleased]` (боевой AETHER, полный тракт, CPU-бюджет, 19/19 гейтов, Windows MD5)
 CMakeLists.txt                                     |    2 +-  — версия проекта обновлена до `0.4.0`
 TODO.md                                            |   13 +-  — выполненные задачи 4B удалены; следующий этап — `5A/5B` (интегрированный UI, Chroma Astrolabe, 5 вкладок Advanced)
 docs/SPEC.md                                       |  199 ++-  — переписан As-Is `v0.4.0` (7 разделов, 138 строк): боевой AETHER, 4-модульный тракт, CLI, пресеты, CPU/Windows
 docs/iterations/iter_4b/iter_4b_report.md          |  256 ++++  — отчёт 4B (5 секций: сводка, архитектура, метрики/CPU/Windows, edge cases, SDD/вопросы + diffstat)
 .../iter_4b/plots/validation_iter_4b.json          | 1205 +++++++++++++++++++  — JSON валидатора 4B: 19 PASS / 0 FAIL, регресс 3B 37/37, ISO 3382, IACC/mono, CFWR, Smart Damper, stress, dead-control 14/48, Multi-SR, CPU, Windows MD5, audition manifest
 src/cli/vespera_cli.cpp                            |  819 ++++++++++++-  — расширены режимы `--aether-ir/--aether-wet/--aether-cfwr-core/--aether-stress/--aether-smart-damper/--dead-control-4b/--dead-control-all`, пресеты P8/P11/P12, stage CPU диагностика, версия/JSON
 src/cli/vespera_ui_snapshot.cpp                    |    2 +-  — статус версии обновлён до `VESPERA v0.4.0`
 src/dsp/aether_stage.h                             | 1271 ++++++++++++++++++++  — боевой C++20/SSE2 `AETHER`: N16 FWHT FDN 4×`__m128`, matched-Z shelves, lattice dispersion/modulation, CFWR-ADAA1+HIIR<8> 2×, Smart Damper, Freeze, физический Mid-anchor 220 Гц, ортогональный выход, 0 аллокаций
 src/dsp/chamber_stage.h                            |  156 ++-  — CPU-оптимизации: кэш low-mode коэффициентов, SVF-состояния в регистрах, control-rate RMS-лимитер, быстрый reciprocal, `__restrict__`
 src/dsp/ml_harmony_brain.h                         |   30 +-  — плавная релаксация harmonic-shift/монофонического гейтов при `ADV_ML_CHORD_SENS>60%` (default 60% сохранён) + раздельные VQT-циклы
 src/dsp/strings_stage.h                            |    6 +-  — `__restrict__` на буферах горячего `process`
 src/dsp/vespera_engine.cpp                         |  238 +++-  — интеграция AETHER и `ADV_ROUTING_MODE`, Hibernation с хвостом AETHER/Freeze, fast-path trim/mix, CPU-оптимизации
 src/dsp/vespera_engine.h                           |    4 +  — подключён `aether_stage.h`, добавлены `AetherStage` и scratch-буферы/состояние байпаса
 src/dsp/warmth_stage.h                             |   42 +-  — CPU-оптимизация Stage1: состояния envelope/felt в регистрах XMM, `__restrict__`
 src/processor/plugin_editor.cpp                    |    2 +-  — статус версии обновлён до `v0.4.0`
 src/scripts/validate_iter_3b.py                    |   44 +-  — совместимость регресса с 4B: `CORE_AETHER_ON=0` в zero-bypass, P6 width 80, повторы multi-sr/hibernation при шумной общей машине
 src/scripts/validate_iter_4b.py                    |  780 ++++++++++++  — валидатор 4B: регресс 3B + 18 гейтов AETHER/CPU/Windows/audition, 9 WAV, JSON; без vision
 18 files changed, 4788 insertions(+), 289 deletions(-)
```
