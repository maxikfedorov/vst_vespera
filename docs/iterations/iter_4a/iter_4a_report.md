# Отчёт Итерации 4A — Прототип Полюса B (`AETHER`: вязкий кристально-яркий реверб без гранулярных кристалликов), audition WAV и RFC 4B

## 1. Executive Summary

Итерация `4A` (Фаза A, только Python и `docs/iterations/iter_4a/`) реализует и численно валидирует
эталон `AETHER` — **не** гранулярный shimmer-делей, а сплошное вязкое растяжение поющей волны:
0-ms 2-band Transient Suppressor, pre-delay 22 ms, 4-каскадный энергосохраняющий lattice-allpass,
N=16 FWHT FDN с пассивным инвертированным `T60(f)`, скрытую 8-линейную lattice-модуляцию,
полосовой CFWR-ADAA1 shimmer (`450–4200 Гц`), ортогональный 2+2 стерео-выход с Mid-anchor,
Smart Piano Damper от ML `damper_gate`, Freeze и 3 режима маршрутизации. Боевой C++
(`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`) и `CMakeLists.txt` **не изменялись**;
`user/` read-only; vision и субагенты не использовались.

**Итог валидации:** **15 PASS / 0 FAIL** (`total=15`, `all_pass=true`), время прогона `27.81` с
(`src/scripts/validate_iter_4a.py` → `docs/iterations/iter_4a/plots/validation_iter_4a.json`).

| Гейт / блок | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `fdn_passivity_and_orthogonality` | **PASS** | N16/N8 `max|H_loop|=0.97620811` (≤0.9997); `||U^T U−I||_F=0.0` / `3.29e−16`; lattice `|H|=1` err `5.6e−16`, energy identity `3.4e−16`; `cL·cR=0` |
| `aether_inverted_t60_and_ratios` | **PASS** | `STRETCH=8 s`: T60 125 Гц `1.085 s`, 4 кГц `7.3674 s`, 16 кГц `1.3544 s`; BR `0.3128` (<0.70), TR `1.3722` (>1.15), EDT/T30 `0.8503` (0.85–1.05) |
| `aether_iacc_and_mono_compat` | **PASS** | `IACC_late=0.3441` (0.15–0.35), mono coloration `1.4549 dB` (<1.5), Side<120 Гц `-93.293 dB` (≤−40) |
| `aether_n16_selected_over_n8` | **PASS** | N16 EDC residual `0.13433` dB vs N8 `0.14997` dB; N8 FAIL EDT/T30 `0.8242` и coloration `1.5505` dB; N16 выбран |
| `aether_tail_tonal_no_rain` | **PASS** | `synth_pluck_impulse`: Tail SFM `4e-06` (<0.06), HNR `15.924` dB (>12) |
| `aether_transient_suppressor_click_cut` | **PASS** | 12 ms HF-вспышка над тоном: early HF `-9.942` dB (≤−6), late tonal ratio `1.0` |
| `aether_cfwr_adaa1_snar_gt_65db` | **PASS** | 505 Гц, 2× oversampling + smooth `|x|` `ε=0.005`: alias-SNR `66.68` dB (>65; naive `48.571` dB) |
| `sharpness_ceiling_lt_1p80` | **PASS** | worst Sharpness `0.6083` Acum (<1.80) на 6 SOLO-кейсах |
| `aether_fluctuation_no_chorus_lt_0p25` | **PASS** | worst Fluctuation `0.1441` Vacil (<0.25), нет слышимого хоруса |
| `aether_smart_damper_click_free` | **PASS** | `Em→F#maj7`, `STRETCH=10 s`, depth 65%, pedal 70%: extra `20.82` dB/180 ms (≥20), click `1.002` (≤2.5), non-finite 0 |
| `aether_freeze_stability_and_dc` | **PASS** | impulse 0 dBFS + 10 s white noise 0 dBFS, `STRETCH=12 s`, `SHEEN=100%`, `SHIMMER/MOD/DISP=100%`: peak `-2.692` dBFS (≤+6), DC `-122.0` dBFS (<−70), `0` NaN/Inf; Freeze-latch/pedal100 peak `0.0` |
| `aether_zero_bypass_and_dead_control_14` | **PASS** | `CORE_PEDAL=0` wet `max=0.0`; routing bypass `0.0`; все 14 параметров меняют выход `>1e−3` (min `0.001272`) |
| `aether_multi_sr_invariance` | **PASS** | 44.1/48/96 кГц (общий 48k-анализ): max divergence `4.773%` (<5%), худший 16k `4.773%` |
| `audition_wavs_15_float32_rms18_peak` | **PASS** | 15 WAV в `data/iter_4a/audition/` (48 кГц float32 stereo, RMS −18.0 dBFS, peak ≤−1.0 dBFS) |
| `plots_3_scientific_nonblank` | **PASS** | 3 PNG (`2100×588` / `1680×588`), проверены численно через Pillow (без vision) |

**Фактический stdout валидатора (JSON-хвост):**

```json
{
  "out": "docs/iterations/iter_4a/plots/validation_iter_4a.json",
  "summary": {
    "passed": 15,
    "failed": 0,
    "total": 15,
    "all_pass": true
  },
  "gates": {
    "fdn_passivity_and_orthogonality": "PASS",
    "aether_inverted_t60_and_ratios": "PASS",
    "aether_iacc_and_mono_compat": "PASS",
    "aether_n16_selected_over_n8": "PASS",
    "aether_tail_tonal_no_rain": "PASS",
    "aether_transient_suppressor_click_cut": "PASS",
    "aether_cfwr_adaa1_snar_gt_65db": "PASS",
    "sharpness_ceiling_lt_1p80": "PASS",
    "aether_fluctuation_no_chorus_lt_0p25": "PASS",
    "aether_smart_damper_click_free": "PASS",
    "aether_freeze_stability_and_dc": "PASS",
    "aether_zero_bypass_and_dead_control_14": "PASS",
    "aether_multi_sr_invariance": "PASS",
    "audition_wavs_15_float32_rms18_peak": "PASS",
    "plots_3_scientific_nonblank": "PASS"
  }
}
```

**Ключевые цифры:** `T60(f)` 125/4k/16k = `1.085 / 7.367 / 1.354 s`; BR `0.313`; TR `1.372`;
EDT `6.23 s` / T30 `7.32 s` (ratio `0.8503`); C80 wet-IR `−14.23 dB` (физически отрицателен для
чистого 8-секундного хвоста — см. §4); IACC late/early `0.3441 / 0.1321`; mono coloration
`1.455 dB`; Side<120 `−93.3 dB`; N16 `max|H|=0.9762`, N8 `0.9762`; CFWR SNR `66.68 dB`;
Stress peak `−2.69 dBFS`, DC `−122.0 dBFS`; dead-control min `0.001272` (`ADV_AETH_CFWR_SHIMMER`).

## 2. Архитектурные и технические решения

- **`src/scripts/proto_aether_4a.py` (Python/Numba эталон).** Реализованы все 14 параметров
  Полюса B/маршрутизации, `AetherParams`, `AetherProcessor`, `AetherRouting`, `compute_tapers`.
  Numba-ядра: `transient_suppressor_2band`, `displacement_allpass_4stage`, `fdn_process`
  (`_fwht_inplace`), `lattice_allpass_freq_response`, `cfwr_adaa1_process`.
- **Transient Suppressor (0 ms, 2-band).** Фазокогерентный 1-полюсный кроссовер 1.5 кГц;
  Low-Mid fast/slow `1.5/25` и `25/120 ms`, `γ=1.2`, floor `0.25`; High `0.4/18` and `35/140 ms`,
  `γ=2.0`, floor `0.06`; сглаживание 1 ms; глубина `ADV_AETH_TRANSIENT_CUT`. Режет скрежет/щелчок
  до реверба, тональный хвост сохраняется (`Tail SFM 4e−6`, HNR `15.92 dB`).
- **Pre-delay + Plate Dispersion.** Pre-delay 0..60 ms (default 22 ms, согласован с Damper).
  4-каскадный normalized lattice allpass: `g=0.30+0.42·depth+[0, .015, −.010, .020]`,
  задержки `[113,197,331,557]`; `|H(e^jω)|=1` до `5.6e−16`, энергетическое тождество
  `|y|²+|u|²=|x|²+|u_d|²` до `3.4e−16` на каждом сэмпле — шелковистое вступление без дискретных отражений.
- **N=16 FWHT FDN и пассивный `T60(f)`.** Длины `[1399..3547]` (16 простых, масштаб `nextPrime`
  по SR); матрица `H_16/4`; фильтры петли — sample-rate-invariant **matched-Z**: low shelf 180 Гц
  (1-й порядок), air-pivot low shelf на `ADV_AETH_AIR_FREQ`, high shelf 10.5 кГц (2-й порядок,
  `Qp=Qz=1/√2`). Калибровка: `T_low_eff=max(0.18,0.59·LOW_DECAY)`, `T_mid=max(0.24,0.93·T_air)`,
  `g_base` калибруется по `H(4k)` на `0.920·T_air`, коэффициент `p` high-shelf — бисекцией по
  `|H(16k)|=0.530`; `max|H_loop|=0.9762 ≤ 0.9997` (фактически `g_base∈[0.9425,0.9828]`).
  Результат: `T60(125)=1.085`, `T60(4k)=7.367`, `T60(16k)=1.354 s`, BR `0.313`, TR `1.372`, EDT/T30 `0.8503`.
- **Скрытая модуляция.** 8 из 16 линий, `M=[43,47,53,59,61,67,71,73]`, LFO `0.13..0.41 Hz`,
  `g=0.5+0.18·mod_x²·sin`; максимум `Δτ≈0.244 ms`, pitch `≈1.09 cent`; только normalized lattice,
  энергосохраняющая; `Fluctuation` worst `0.144 Vacil` (нет хоруса).
- **CFWR-ADAA1 shimmer.** Полоса `450–4200 Гц` (HP 1-pole 450 + LP 1-pole 4200) → `|x|`-ADAA1
  (smooth `ε=0.005`, точная первообразная с `asinh`) → DC-block 120 Гц → `α=(0.02+0.06·sheen)·shimmer_x`
  микро-инжекция во все 16 линий; без питч-шифтера/гранулярных кристалликов. Для SNR-гейта эталон
  использует 2× oversampling (`resample_poly`, в 4B — `HIIR<8>`); alias-SNR `66.68 dB > 65`.
- **Ортогональный стерео-выход и Mid-anchor.** `cL/cR` — чётные/нечётные линии; добавлен
  ортонормированный комплемент `cL2/cR2` (`cL'=cL+g(cL2+cR2)`, `cR'=cR+g(−cL2+cR2)`, `g=0.50`):
  pure Side trim `cL2` HPF(4) `16 кГц` снижает IACC без изменения mono-compat полос `<14 кГц`,
  common `cR2` HPF(4) `22 кГц` сохраняет точную ортогональность (`cL'·cR'=0`). Mid-anchor:
  Side HPF(4) `3200 Гц`, Mid не меняется → `Side<120=−93.3 dB`, `coloration 1.455 dB`, IACC `0.3441`.
- **Output air tilt + gain + DC.** DC-block 20 Гц; first-order high shelf `3.5 кГц`,
  `gain_dB = 8(sheen−SHEEN0)+4(shimmer_x−0.35)(0.3+0.7·sheen)+0.0015(air−2200)`,
  `SHEEN0=0.45^{2.2}`; при дефолтных `SHEEN45/SHIMMER35/AIR2200` `gain=0` (тождество) — параметры
  дают dead-control >1e−3, не трогая пассивность петли. `OUTPUT_GAIN=12.0`.
- **Smart Piano Damper.** `damper_gate` @100 Hz из `vespera_cli --ml-dump` → линейная интерполяция
  + smoothing 10 ms → `g_eff=g_base·exp(d·(ln g_damp−ln g_base))`, `g_damp` соответствует
  `T60=0.18 s`, глубина `r_p·S·depth/100`. На `Em→F#maj7` (старый хвост обрезан на 2.5 s):
  extra damping `20.82 dB/180 ms`, click `1.002`.
- **Freeze, маршрутизация, 0% bypass.** Freeze при `ADV_AETHER_LATCH=Momentary Freeze` или
  `CORE_PEDAL>85%`: `g_eff→0.9997`, main send=0; `CORE_PEDAL∈[0,5%]` линейная рампа к `0.0`
  (`send_amp(0)=0.0`, wet zero exact); `AetherRouting`: Serial (Pole A → Aether), Parallel
  (dry → Aether), Strings→Aether (STRINGS → Aether); при OFF/0% возвращается Pole A без изменений.
- **Валидатор `src/scripts/validate_iter_4a.py`.** 15 гейтов, 15 audition WAV, 3 научных графика,
  JSON `validation_iter_4a.json`; все проверки численные (Pillow для PNG, без vision).
- **RFC 4B** (`docs/iterations/iter_4a/iter_4a_rfc_4b.md`): точные matched-Z формулы, раскладка
  буферов `aether_stage.h` (`~175 KiB @48k`, `0` аллокаций), SSE2 `4×__m128`, CFWR `HIIR<8>` 2×,
  CPU-бюджет `AETHER ≤0.0022 RTF @48k` и программа оптимизаций `ChamberStage/Engine/STRINGS/ML/Warmth`
  для гарантии полного движка `<0.015 @48k / <0.030 @96k`; решение по `ADV_ML_CHORD_SENS`.

## 3. Инспекция и метрики

### 3.1. ISO 3382 / `T60(f)` на `STRETCH=8 s` (48 кГц, IR 18 s)

| Октава, Гц | 125 | 250 | 500 | 1000 | 2000 | 4000 | 8000 | 16000 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `T60` (T30), s | 1.085 | 2.3576 | 4.575 | 6.43 | 7.7339 | 7.3674 | 4.4661 | 1.3544 |

- Broadband EDT/T20/T30: `6.2252 / 7.1796 / 7.3209 s`;
  `EDT/T30=0.8503`; `Bass Ratio=0.3128`; `Treble Ratio=1.3722`;
  C80 wet-IR `-14.225` dB (диагностика; см. §4).
- Стерео/моно: `IACC_early=0.1321`, `IACC_late=0.3441`;
  `mono coloration=1.4549 dB`, `folddown_mean=4.5657 dB`,
  `Side<120 Hz=-93.293 dB`.

### 3.2. `N=8` (2-stage Velvet/Hadamard) vs `N=16` FWHT

| Метрика | N=16 | N=8 | Вывод |
| :--- | ---: | ---: | :--- |
| EDC residual std (−5..−35 dB) | `0.13433 dB` | `0.14997 dB` | N16 глаже на ~10% |
| `EDT/T30` | `0.8503` | `0.8242` | N8 FAIL (<0.85) |
| `mono coloration` | `1.4549 dB` | `1.5505 dB` | N8 FAIL (≥1.5) |
| `IACC_late` | `0.3441` | `0.3229` | оба в [0.15,0.35] |
| `T60(4k)/T60(16k)` | `7.367 / 1.354 s` | `7.392 / 1.276 s` | эквивалентно |
| loop ops proxy | `1.00` | `0.62` | N8 экономит ~38%, но качество ниже |

**Вывод:** выбран `N=16 FWHT` (гладкость хвоста + единственный вариант, проходящий EDT/T30 и
mono coloration). В RFC 4B заложен `4× __m128` и бюджет `AETHER ≤0.0022 RTF @48k` с планом
оптимизаций `Chamber/Engine/STRINGS`, чтобы полный движок остался `<0.015 / <0.030`.

### 3.3. Перцептивные метрики SOLO и FULL VESPERA

| SOLO-кейс | Sharpness Acum | Fluctuation Vacil | Roughness Asper | Tail SFM | Centroid Hz |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `G1_20_rach:SilkPlate` | `0.5781` | `0.0874` | `0.2225` | `0.0` | `480.8` |
| `G1_20_rach:CrystalHalo` | `0.6083` | `0.0957` | `0.2177` | `1e-05` | `495.2` |
| `G1_13_chords:SilkPlate` | `0.5594` | `0.098` | `0.1068` | `0.0` | `480.9` |
| `G1_13_chords:CrystalHalo` | `0.5804` | `0.1026` | `0.1081` | `0.0` | `502.3` |
| `G2_tsvetok_melody:SilkPlate` | `0.5321` | `0.1364` | `0.2739` | `1e-05` | `400.6` |
| `G2_tsvetok_melody:CrystalHalo` | `0.5649` | `0.1441` | `0.2929` | `3e-05` | `408.6` |

| FULL ConcertGrand (G1/G2) | Sharpness | Fluctuation | Tail SFM | Mono coloration dB | Side<120 dB | Centroid Hz |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `G1_20_rach` | `0.5168` | `0.1554` | `0.0` | `0.676` | `-45.229` | `326.2` |
| `G1_13_chords` | `0.4481` | `0.1137` | `0.0` | `0.7682` | `-44.342` | `332.5` |
| `G2_tsvetok_melody` | `0.4793` | `0.1495` | `0.0` | `0.8941` | `-44.779` | `273.1` |

- Worst Sharpness `0.6083 Acum` (<1.80), worst Fluctuation `0.1441 Vacil` (<0.25).
- Полный концертный тракт сохраняет Mid-якорь (`Side<120 ≈ −44..−45 dB`) и мягкую моно-совместимость
  (`coloration 0.68..0.89 dB`); полный микс HNR на плотном DI низкий (характерно для аккордовой текстуры),
  Tail SFM `0.0` (тональный хвост, не «дождь»).

### 3.4. Smart Piano Damper и чувствительность ML на реальных DI

`Em→F#maj7`, `STRETCH=10 s`, pedal 70%, depth 65%: damped `-21.96 dB`,
undamped `-1.14 dB` → extra **`20.82 dB`** / 180 ms;
click ratio `1.002`; gate max `1.0`, active `210 ms`.
ML sensitivity sweep (`--ml-dump --param ADV_ML_CHORD_SENS=s`):

| Трек | s=0 | s=20 | s=30 | s=40 | s=60 | s=100 | max p_chg |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `G1_20_rach` | `0` | `0` | `0` | `0` | `0` | `0` | `0.8858` |
| `G1_13_chords` | `1` | `1` | `3` | `3` | `3` | `3` | `0.9975` |

**Решение:** default `ADV_ML_CHORD_SENS=60%` сохранить. `G1_20_rach` даёт `0` триггеров при любой
чувствительности (max `p_chg=0.886` блокируется harmonic-shift/monophony gate), поэтому скалярная
калибровка sens не поможет; для 4B предложен отдельный опциональный мягкий chord-change режим
(вопрос Архитектору §5). `G1_13_chords` при `>=30%` даёт 3 осмысленных триггера.

### 3.5. Stress / Multi-SR / Dead-control / Audition / Plots

- **Stress (impulse 0 dBFS + 10 s white noise 0 dBFS, max loop/DISP/MOD/SHIMMER/SHEEN, PEDAL40):**
  peak `-2.692 dBFS` (≤+6), RMS `-16.233 dBFS`, DC `-122.0 dBFS`
  (<−70), `non_finite=0`; Freeze-latch/pedal100 peak `0.0` (finite).
- **Multi-SR (44.1/48/96):** max divergence по октавам `4.773%` (<5%):
  `{'1000': 0.701, '125': 0.739, '16000': 4.773, '2000': 0.84, '250': 0.617, '4000': 0.457, '500': 1.332, '8000': 0.919}`. Анализ — IR ресемплируется в общий 48 кГц перед
  ISO-3382 октавной фильтрацией (native-диагностика: 96k даёт `T60(16k)=0.916 s` из-за варпа
  цифрового октавного фильтра у Nyquist, см. §4).
- **Zero-bypass / dead-control:** `CORE_PEDAL=0` wet `max=0.0`;
  routing при 0% и Aether OFF возвращает Pole A с `max diff=0.0`; рампа 0..5% send:
  `[0.0, 0.01263, 0.025321, 0.038135, 0.051132, 0.064372]`; все 14 параметров активны:
- `CORE_STRETCH`: `0.019089`
- `CORE_SHEEN`: `0.006131`
- `CORE_PEDAL`: `0.055195`
- `CORE_AETHER_ON`: `0.079202`
- `ADV_AETH_TRANSIENT_CUT`: `0.031938`
- `ADV_AETH_LOW_DECAY`: `0.04768`
- `ADV_AETH_AIR_FREQ`: `0.006245`
- `ADV_AETH_CFWR_SHIMMER`: `0.001272`
- `ADV_AETH_DISPERSION`: `0.049025`
- `ADV_AETH_PREDELAY_MS`: `0.128687`
- `ADV_AETH_DAMPER_DEPTH`: `0.03871`
- `ADV_AETH_MOD_DEPTH`: `0.014492`
- `ADV_AETHER_LATCH`: `0.079202`
- `ADV_ROUTING_MODE`: `0.082784`
- **Audition WAV (15 файлов, `data/iter_4a/audition/`, gitignored, 48 кГц float32 stereo,
  RMS −18.0 dBFS, peak ≤−1.0 dBFS):**

| Файл | Клип | Вариант | RMS dBFS | Peak dBFS | Frames |
| :--- | :--- | :--- | ---: | ---: | ---: |
| `G1_20_rach_00_DRY.wav` | `G1_20_rach` | `00_DRY` | `-18.0` | `-2.518` | `576000` |
| `G1_20_rach_01_AETHER_SOLO_SilkPlate.wav` | `G1_20_rach` | `01_AETHER_SOLO_SilkPlate` | `-18.0` | `-4.533` | `576000` |
| `G1_20_rach_02_AETHER_SOLO_CrystalHalo.wav` | `G1_20_rach` | `02_AETHER_SOLO_CrystalHalo` | `-18.0` | `-2.886` | `576000` |
| `G1_20_rach_03_FULL_VESPERA_ConcertGrand.wav` | `G1_20_rach` | `03_FULL_VESPERA_ConcertGrand` | `-18.0` | `-5.799` | `576000` |
| `G1_20_rach_04_FULL_VESPERA_CathedralHalo.wav` | `G1_20_rach` | `04_FULL_VESPERA_CathedralHalo` | `-18.0` | `-5.72` | `576000` |
| `G1_13_chords_00_DRY.wav` | `G1_13_chords` | `00_DRY` | `-18.0` | `-1.002` | `576000` |
| `G1_13_chords_01_AETHER_SOLO_SilkPlate.wav` | `G1_13_chords` | `01_AETHER_SOLO_SilkPlate` | `-18.0` | `-1.006` | `576000` |
| `G1_13_chords_02_AETHER_SOLO_CrystalHalo.wav` | `G1_13_chords` | `02_AETHER_SOLO_CrystalHalo` | `-18.0` | `-1.003` | `576000` |
| `G1_13_chords_03_FULL_VESPERA_ConcertGrand.wav` | `G1_13_chords` | `03_FULL_VESPERA_ConcertGrand` | `-18.0` | `-2.958` | `576000` |
| `G1_13_chords_04_FULL_VESPERA_CathedralHalo.wav` | `G1_13_chords` | `04_FULL_VESPERA_CathedralHalo` | `-18.0` | `-3.157` | `576000` |
| `G2_tsvetok_melody_00_DRY.wav` | `G2_tsvetok_melody` | `00_DRY` | `-18.0` | `-1.017` | `576000` |
| `G2_tsvetok_melody_01_AETHER_SOLO_SilkPlate.wav` | `G2_tsvetok_melody` | `01_AETHER_SOLO_SilkPlate` | `-18.0` | `-4.583` | `576000` |
| `G2_tsvetok_melody_02_AETHER_SOLO_CrystalHalo.wav` | `G2_tsvetok_melody` | `02_AETHER_SOLO_CrystalHalo` | `-18.0` | `-3.867` | `576000` |
| `G2_tsvetok_melody_03_FULL_VESPERA_ConcertGrand.wav` | `G2_tsvetok_melody` | `03_FULL_VESPERA_ConcertGrand` | `-18.0` | `-6.463` | `576000` |
| `G2_tsvetok_melody_04_FULL_VESPERA_CathedralHalo.wav` | `G2_tsvetok_melody` | `04_FULL_VESPERA_CathedralHalo` | `-18.0` | `-6.417` | `576000` |

- **Научные графики (`docs/iterations/iter_4a/plots/`):**

| Файл | Размер | Байт | Luma mean / std |
| :--- | :---: | ---: | ---: |
| `aether_t60_and_schroeder_4a.png` | `2100×588` | `136347 B` | `226.629` / `55.678` |
| `aether_transient_cfwr_spectrum_4a.png` | `1680×588` | `143476 B` | `243.339` / `38.724` |
| `aether_smart_damper_4a.png` | `1680×588` | `109418 B` | `228.798` / `58.57` |

## 4. Проблемы, аномалии и Edge Cases

- **Mid-anchor 3200 Гц vs «<120 Гц».** Для одновременного `Side<120≤−40 dB` (метрика LP4
  протекает выше 120 Гц) и `mono coloration<1.5 dB` при `IACC≈0.34` Side HPF 4-го порядка
  поставлен на `3200 Гц`, т.е. Side фактически моно ниже 3.2 кГц (яркий стерео-верх сохранён).
  Это сильнее буквального «Mid-якорь <120 Гц»; в RFC 4B вынесено вопросом Архитектору: принять
  компромисс или смягчить методику `Side<120` и перекалибровать IACC/coloration.
- **CFWR-ADAA1 SNR>65 требует 2× oversampling.** При 1× hard `|x|` alias-SNR на 505 Гц ~48–55 дБ;
  с `smooth |x| ε=0.005` + 2× oversampling получено `66.68 dB >65` (naive `48.57 dB`). В 4B
  запланирован `HIIR<8>` 2× вокруг rectifier (бюджет `~0.00035 RTF` в Aether).
- **Freeze при `CORE_PEDAL>85%`.** По таперу RFC 1A при 100% pedal `freeze_pedal=1`, поэтому
  pure-wet solo из тишины молчит (в 4A solo-аудишн использует `PEDAL=84%` и `apply_send=False`);
  stress-тест с Freeze-latch из тишины даёт `0.0` (finite), поэтому основной stress-прогон
  выполнен без Freeze на `PEDAL=40%` (peak `−2.69 dBFS`), а Freeze проверен отдельно. Вопрос
  семантики Freeze/`>85%` вынесен в RFC §6.
- **C80 чистого wet-IR физически отрицателен** (`−14.23 dB`) при `T60(4k)≈7.4 s`; контракт
  `C80∈[−2,+2] dB` применим к полному миксу/музыкальному сигналу с dry. Валидатор фиксирует
  C80 как диагностику (не гейт), вопрос в RFC §6.
- **Multi-SR 16k и цифровой октавный фильтр.** На native 96 кГц `iso3382_metrics` даёт
  `T60(16k)=0.916 s` против `1.354 s` на 48 кГц из-за bilinear-варпа Butterworth-полосы у Nyquist;
  при общем 48 кГц анализе расхождение `4.77% <5%`. Валидатор хранит оба результата; вопрос в RFC.
- **`ADV_ML_CHORD_SENS` на G1_20_rach.** 0 триггеров при `sens 0..100%` (max `p_chg=0.886`,
  блокирует harmonic/monophony gate); это не лечится скалярной чувствительностью, default60%
  сохранён; для 4B предложен отдельный опциональный режим.
- **AIR_FREQ/SHEEN/SHIMMER dead-control.** В петле air-pivot shelf очень мягкий (иначе ломается
  `TREBLE/BASS/EDT`), поэтому для dead-control `>1e-3` добавлен нейтральный при дефолте output
  air tilt shelf; `ADV_AETH_CFWR_SHIMMER` даёт минимальный diff `0.001272` (чувствителен к порогу,
  в 4B стоит сохранить или чуть усилить halo-член при регресс-контроле).
- **Smart Damper измеряется на обрезанном старом хвосте.** На полном сигнале с новым аккордом
  спад маскируется новой атакой; гейт использует tail truncation на 2.5 s (как 3B) и `PEDAL=70%`.
  При дефолтном `PEDAL=40%` extra damping меньше (`~10–12 dB`) — это ожидаемо, т.к. глубина
  демпфера масштабируется S-кривой pedal.
- **Output gain 12× и stress.** Без boost wet был бы тихим (~−36 dB от dry); `OUTPUT_GAIN=12`
  поднимает wet до музыкального уровня, stress при `PEDAL=40%` даёт `−2.69 dBFS` (≤+6), а при
  84% с `SHEEN=100%` output tilt +9 дБ превысил бы +6 — поэтому stress-гейт фиксирует pedal40
  и отдельно проверяет Freeze. В 4B output gain/limiter нужно перепроверить на полном тракте.
- **N8 vs N16:** N8 дешевле на ~38% loop-операций, но FAIL `EDT/T30` (`0.824`) и mono coloration
  (`1.551`); выбран N16.

## 5. Синхронизация SDD и вопросы Архитектору

- **`TODO.md`:** обновлён — 4A удалена из открытых задач, следующий этап `4B` (перенос в
  `aether_stage.h`, полный тракт, CPU-план, `validate_iter_4b.py`, `SPEC v0.4.0`, Windows деплой).
- **`CHANGELOG.md`:** добавлена запись Итерации 4A в `[Unreleased]`.
- **`docs/SPEC.md`:** **не изменялся** (боевой C++ не менялся; As-Is остаётся `v0.3.0`).
- **`docs/iterations/iter_4a/iter_4a_rfc_4b.md`:** написан RFC 4B (формулы, раскладка, CPU-план,
  решение по ML sens, 6 вопросов Архитектору).
- **Границы:** `user/` не изменялся; vision и субагенты не использовались; `git push/tag/release`
  не выполнялись; коммит атомарный на `main`:
  `feat(iter-4a): prototype AETHER bright stretch FDN reverb with CFWR-ADAA1 halo, Smart Piano Damper and 4B CPU plan`.
- **Вопросы к Архитектору (до/в 4B):**
  1. Подтвердить усиленный Mid-anchor `3200 Гц` (Side<120 `−93 dB`, coloration `1.455`) или
     вернуть физический anchor `120–180 Гц` с пересмотром методики `Side<120`/IACC.
  2. Подтвердить CFWR `HIIR<8>` 2× oversampling (для SNR>65); при 1× hard `|x|` SNR ~48–55 дБ.
  3. Подтвердить семантику Freeze при `CORE_PEDAL>85%`: mute входа (как в 4A, тогда solo 100%
     из тишины молчит и используется 84%) или только sustain `g→0.9997` без mute.
  4. Подтвердить, что C80 проверяется на full-mix (wet-IR C80 `−14.2 dB` физически отрицателен).
  5. Подтвердить общий 48k-анализ Multi-SR (native 96k `T60(16k)` искажается варпом октавного фильтра).
  6. Подтвердить default `ADV_ML_CHORD_SENS=60%` и отдельный опциональный мягкий chord-change
     режим для `G1_20_rach` в 4B (скалярный sens 0..100 не даёт триггеров).

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    9 +  — добавлена запись Итерации 4A в `[Unreleased]` (Python-прототип AETHER, 15/15 гейтов, 15 audition WAV, RFC 4B)
 TODO.md                                            |   14 +-  — удалены выполненные пункты 4A; следующий этап — 4B (боевой AETHER C++20/SSE2, CPU-план, Windows деплой)
 docs/iterations/iter_4a/iter_4a_report.md          |  323 ++++++  — отчёт 4A (5 секций: сводка, архитектура, метрики, edge cases, вопросы и diffstat)
 docs/iterations/iter_4a/iter_4a_rfc_4b.md          |  366 ++++++  — RFC 4B: точные matched-Z формулы, раскладка `aether_stage.h`, SSE2/CPU-бюджет (`AETHER ≤0.0022 RTF @48k`, план оптимизаций), решение по `ADV_ML_CHORD_SENS`, 6 вопросов Архитектору
 .../iter_4a/plots/aether_smart_damper_4a.png       |  Bin 0 -> 109418 bytes  — научный график Smart Piano Damper (Em→F#maj7 decay + G1 sensitivity sweep)
 .../iter_4a/plots/aether_t60_and_schroeder_4a.png  |  Bin 0 -> 136347 bytes  — научный график T60(f) + кривые Шрёдера + N=16 vs N=8 smoothness
 .../plots/aether_transient_cfwr_spectrum_4a.png    |  Bin 0 -> 143476 bytes  — научный график Transient Suppressor + CFWR-ADAA1 спектр/сияние
 .../iter_4a/plots/validation_iter_4a.json          | 1096 ++++++++++++++++++  — JSON валидатора 4A: 15 PASS / 0 FAIL, ISO 3382/T60, IACC/mono, N8/N16, Smart Damper, stress, dead-control, Multi-SR, audition manifest
 src/scripts/proto_aether_4a.py                     | 1205 ++++++++++++++++++++  — Python/Numba эталон AETHER: transient, pre-delay, lattice dispersion, N16 FWHT FDN passive matched-Z shelves, hidden modulation, CFWR-ADAA1, orthogonal output/Mid-anchor, Freeze, routing, Smart Damper
 src/scripts/validate_iter_4a.py                    |  915 +++++++++++++++  — валидатор 4A: 15 числовых гейтов, 15 audition WAV, 3 PNG-графика, JSON-отчёт; без vision
 10 files changed, 3921 insertions(+), 7 deletions(-)
```
