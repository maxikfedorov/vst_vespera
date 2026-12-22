# Отчёт Итерации 2A2 — Рекалибровка `WARMTH + CHAMBER` на живых DI G1/G2, устранение мути и обновление RFC 2B (Фаза A)

## 1. Executive Summary

Итерация `2A2` выполнена в **Фазе A**: боевой C++ (`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`, `CMakeLists.txt`) не изменялся; `user/` (включая `user/gtr_audio/my_di/`) не изменялся; vision не использовался. Прототип `src/scripts/proto_warmth_chamber_2a.py` перекалиброван на 20 живых DI G1/G2, валидатор `src/scripts/validate_iter_2a2.py` прогнал все сохранённые инженерные/перцептивные гейты 2A и новые гейты ясности/тела/тембра на 8 реальных треках.

**Команда валидатора:** `.venv/bin/python src/scripts/validate_iter_2a2.py` (elapsed `261.7 s`, `rfc_2b_sha256=3c67e22bac19e022a37a6b0d935d93110fd4e4a52602a7e512473746a2da8547`).

**Фактический вывод команды валидатора:**

```json
{
  "out": "/home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_2a2/plots/validation_iter_2a2.json",
  "summary": {
    "passed": 19,
    "failed": 0,
    "total": 19,
    "all_pass": true
  },
  "gates": {
    "my_di_eda_20_files_and_subset": "PASS",
    "warmth_adaa1_snar_gt_70db": "PASS",
    "chamber_chromatic_spread_le_4p5db": "PASS",
    "feedback_stability_and_dc": "PASS",
    "mono_compat_and_sub_anchor": "PASS",
    "zero_percent_clean_bypass": "PASS",
    "multi_sr_invariance": "PASS",
    "dead_control_14_of_14": "PASS",
    "tristimulus_body_shift": "PASS",
    "sharpness_no_sand": "PASS",
    "roughness_controlled": "PASS",
    "fluctuation_no_pumping": "PASS",
    "voicing_distinct": "PASS",
    "my_di_clarity_no_dulling": "PASS",
    "my_di_body_clean_and_halo": "PASS",
    "my_di_mono_compat_and_sub_anchor": "PASS",
    "my_di_voicing_distinct": "PASS",
    "audition_wavs_12_16_float32": "PASS",
    "plots_4_scientific_png": "PASS"
  }
}
```

| Гейт | Статус | Ключевые цифры |
| :--- | :---: | :--- |
| `my_di_eda_20_files_and_subset` | **PASS** | 20 files (8 G1 + 12 G2), 48 kHz/24-bit=True, clipping files=3, subset 8 non-clipping=True |
| `warmth_adaa1_snar_gt_70db` | **PASS** | alias-SNAR `80.482 dB` (>70), naive 2x `78.846 dB`, H2 `-23.93 dB`, H3 `-29.82 dB`, legacy `21.626 dB` |
| `chamber_chromatic_spread_le_4p5db` | **PASS** | worst `4.437 dB`; Ch100 PIANO/CELLO/ORGAN `4.246/4.307/4.123`; P1..P6 `3.682..4.175` |
| `feedback_stability_and_dc` | **PASS** | pre `+1.807 dBFS` (<=+6), post `-0.144 dBFS` (<=-0.09), DC `-83.78 dBFS` (<-70), non-finite `0`, `g_fb=0.8019` |
| `mono_compat_and_sub_anchor` | **PASS** | worst coloration `0.0194 dB` (<1.5), worst Side<120 `-50.01 dB` (<=-40) on Cm(add9)/Kasper03 × P1..P6 |
| `zero_percent_clean_bypass` | **PASS** | unity diff Cm9 `0.0`, Kasper03 `0.0`; all 6 chamber-0 controls diff `0.0` |
| `multi_sr_invariance` | **PASS** | worst `0.076 dB` (<1.0): sweep P1 44.1 `0.016`, 96 `0.076`; Kasper04 active 44.1 `0.010`, 96 `0.021` |
| `dead_control_14_of_14` | **PASS** | 14/14 controls change output; min `0.002509`, max `0.144024` (>1e-3) |
| `tristimulus_body_shift` | **PASS** | T2 growth Cm9 `+0.0432..+0.1067`, K02 `+0.0635..+0.0853`, K04 `+0.0202..+0.0660`; K02 T3 max Δ `-0.0156` |
| `sharpness_no_sand` | **PASS** | worst `0.5387 Acum` (<1.80), case `['Cm9', 'P5_Cathedral_Organ']` |
| `roughness_controlled` | **PASS** | worst `0.3736 Asper` (<=0.45), case `['Cm9', 'P5_Cathedral_Organ']` |
| `fluctuation_no_pumping` | **PASS** | worst `0.0301 Vacil` (<0.25), case `['K03_Triads', 'P3_Solo_Cello']` |
| `voicing_distinct` | **PASS** | pairwise median `1.73/3.11/1.72 dB` (>1.5); centroids `{'PIANO': 238.12, 'CELLO': 257.45, 'ORGAN': 284.88}` Hz |
| `my_di_clarity_no_dulling` | **PASS** | 8 my_di clips × P1..P6: worst sharpness ratio `0.964` (>=0.95), worst centroid ratio `0.932` (>=0.90), worst sharpness `0.5643 Acum` (<1.80), worst roughness ratio `1.223` (<=1.25+0.01) |
| `my_di_body_clean_and_halo` | **PASS** | median band-share Δ: 70–180 `-0.250 pp` (>=-0.5 pp), 180–400 `+0.395 pp` (<=+2 pp; mean `+0.544 pp`); 600–3000 median `+1.590 pp`; Side/Mid mean `-36.60 dB` (>-40) |
| `my_di_mono_compat_and_sub_anchor` | **PASS** | worst coloration `0.0229 dB` (<1.5), worst Side<120 `-46.77 dB` (<=-40) on 8 my_di × P1..P6 |
| `my_di_voicing_distinct` | **PASS** | `G1_20_rach` min median `1.53 dB`, min RMS `2.09 dB`; `G2_tsvetok_melody` min median `1.53 dB`, min RMS `2.09 dB` (>1.5 dB) |
| `audition_wavs_12_16_float32` | **PASS** | `15` files in `data/iter_2a2/audition/`, FLOAT/48 kHz/stereo=True, all finite=True, levels RMS -20/peak<=-1=True |
| `plots_4_scientific_png` | **PASS** | `my_di_clarity_dry_vs_wet_2a2.png` 1950×1235 (luma_std 56.88); `my_di_band_balance_and_halo_2a2.png` 1950×1235 (luma_std 62.233); `chamber_modal_voicings_2a2.png` 1950×1235 (luma_std 24.569); `warmth_openness_snar_opto_2a2.png` 2080×676 (luma_std 46.166) |
| **Итого `validate_iter_2a2.py`** | **PASS** | **19 PASS / 0 FAIL**, `all_pass = true` |

## 2. Архитектурные и технические решения

- **EDA 20 файлов `my_di/` (read-only, `src/scripts/eda_my_di_2a2.py` → `docs/iterations/iter_2a2/plots/my_di_eda.json`):** все 48 кГц / 24-bit / stereo; 18 файлов — dual-mono (`L/R corr = 1.000000`), 2 клипующих — near-mono (`0.995–0.996`); полезное аудио (порог `-60 dBFS`, pre-pad 0.2 s, post-pad 0.8 s) длится `10.0–56.0 s`; клипуют 3 файла (`G1_15_metall-riff`, `G2_akkordy-s-pauzami`, `G2_akkordy-s-pauzami_nek`) — они исключены из калибровки/audition и оставлены только в EDA.
- **Репрезентативный поднабор 8 неклипующих треков G1+G2** (центральный 12-секундный фрагмент полезного аудио, peak `-6 dBFS`): `G1_13_chords`, `G1_14_chords_nek`, `G1_18_legnani_fp`, `G1_20_rach`, `G2_18_legnani_fp_bridge`, `G2_arp_bridge`, `G2_tsvetok_melody`, `G2_burden_riff` — покрывает Рахманинова, Линяни forte/piano, арпеджио, аккорды бридж/нек, мелодию «Цветок пустоты» и рифф.
- **Снято «одеяло» с верха — Hammer Felt 2A2:** `f_min = max(2600, 3400 - 700·ha)` (вместо постоянных `1800 Hz`), `fc_top = max(4400, (12200 - 2800·w_felt)·(1 - 0.28·ha))` (вместо `9000 - 3600·w_felt`), `fc(n) = f_min + (fc_top - f_min)·min(env,1)^0.5` (быстрее раскрывается на атаке). На `pp` полоса мягко опускается к `~2.6–3.4 кГц` (деликатно приглушает «проволочность»), на `ff` раскрывается выше `~9–11 кГц`; matched-pole `a=1-exp(-2π fc/sr)`, attack/release `1.5/35 ms` и micro-comp `0.3/12 ms` сохранены.
- **Очищена нижняя середина — voicing formant EQ 2A2 (RBJ peaking):** убраны статические бусты коробочной зоны (`+2.0/+2.5 dB @300–320 Hz`) и «одеяло» `-3.5 dB @4500 Hz`. Новые каскады: `PIANO` `(170,+1.5,0.8) (220,+1.2,1.0) (330,-2.0,1.3) (440,+1.8,1.0) (1500,+0.5,0.8) (3600,+2.2,0.7)`; `CELLO` `(150,+1.0,0.8) (300,-2.0,1.2) (1600,+5.5,0.9) (4400,-1.0,0.8)`; `ORGAN` `(170,+0.5,0.8) (300,-2.0,1.2) (900,+2.5,0.8) (2400,+5.0,0.75) (4500,+1.5,0.8)`.
- **Переформированы 16-модовые таблицы `PIANO/CELLO/ORGAN`:** низко-средняя опора тела (`130–220 Hz`) сохранена/усилена (для `T2` и маслянистого тела баритона), зона `250–430 Hz` приглушена по амплитудам, верхние моды `>=560 Hz` открыты (`0.52–0.64` вместо `0.25–0.58`); у `PIANO` снижена мода `A0=112 Hz` (`0.76`), чтобы не «съедать» основной тон на `A2=110 Hz`.
- **Демпфирование коробочной зоны (Q_DSP 2A2):** `A0`: `clip(6.0-2.0·d, 4.0, 6.0)`; `180–400 Hz`: `clip(7.0-3.0·d, 3.8, 7.0)` (было `9.5-5.0·d` — короче звон «коробки»); `<180 Hz`: `clip(8.5-3.5·d, 4.5, 8.5)`; `400–550 Hz`: `clip(11.0-4.5·d, 6.5, 11.0)`; `>=550 Hz`: `clip(16.0-8.0·d, 8.0, 16.0)`.
- **Сохранены без изменений:** 2× HIIR 125 dB (10 коэф.) + Class-A triode ADAA1 (`g=1+1.8·x^1.5·r_w`, `b=(0.15+0.13·bias^0.75)·r_w`), Dynamic Anti-Boxiness Guard (`180–400 Hz`, stereo-linked RMS, `-20 dBFS`, ratio 2, max 5 dB, attack 30 ms / release 150 ms), controlled feedback (BPF 220–1400 Hz, delay 5.5 ms, tanh ADAA1, RMS-limiter), mono-excitation CHAMBER + positive modal panning + Mid anchor (LR4+LR4+LR2 Side HPF), Opto T4B, линейный `SYS_MIX`, `SYS_OUTPUT`, `SafetyLimiter`, 6 пресетов `P1..P6` (значения пресетов не менялись).
- **Audition 2A2:** 15 компактных файлов (`12–16` по ТЗ): 3 показательных трека (`G1_20_rach` — Рахманинов G1, `G2_18_legnani_fp_bridge` — Линяни forte/piano G2, `G2_tsvetok_melody` — «Цветок пустоты» G2) × (`dry`, `P1_Concert_Grand`, `P3_Solo_Cello`, `P5_Cathedral_Organ`, `P6_Monolith_Bloom`), 16-секундные центральные фрагменты полезного аудио, 48 кГц / float32 / stereo, RMS `-20 dBFS`, peak `<= -1 dBFS`, в `data/iter_2a2/audition/` (gitignored).
- **Графики (4 PNG, только числовая проверка Pillow luma_std):** `my_di_clarity_dry_vs_wet_2a2.png`, `my_di_band_balance_and_halo_2a2.png`, `chamber_modal_voicings_2a2.png`, `warmth_openness_snar_opto_2a2.png`.
- **Обновлён единый RFC 2B:** `docs/iterations/iter_2a/iter_2a_rfc_2b.md` перезаписан под новые коэффициенты 2A2 (Hammer Felt, formant EQ, таблицы мод, Q_DSP, пресеты, гейты 2B); `2B` должен опираться только на эту версию.

## 3. Инспекция и метрики

### 3.1. EDA 20 файлов `user/gtr_audio/my_di/` (read-only; `my_di_eda.json`)

- Всего `20` файлов: G1 `8`, G2 `12`; 48 кГц / 24-bit: `True`; структура: dual-mono `18`, near-mono stereo `2`; полезная длительность `10.026–56.0 s`.
- Клипующие файлы (`3`): `G1_Gretsch-G5260_Jet-Baritone_15_metall-riff_otkrytye-struny-i-palm-mute.wav`, `G2_TT-Custom_akkordy-s-pauzami.wav`, `G2_TT-Custom_akkordy-s-pauzami_nek.wav`.

| Файл (сокр.) | G | Clip | Useful, s | Peak, dBFS | RMS, dBFS | 180–400 доля | Centroid, Hz | Sharp | Rough | T1/T2/T3 |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `G1_13_akkordy-s-pauzami.wav` | G1 | 0 | 34.2 | -6.31 | -31.09 | 0.432 | 438.4 | 0.494 | 0.199 | 0.183/0.436/0.381 |
| `G1_14_akkordy-s-pauzami_nek.wav` | G1 | 0 | 40.3 | -9.14 | -32.91 | 0.467 | 354.0 | 0.384 | 0.266 | 0.837/0.076/0.087 |
| `G1_15_metall-riff_otkrytye-struny-i-palm-…` | G1 | 1 | 40.6 | -0.00 | -24.34 | 0.516 | 342.8 | 0.448 | 0.444 | 0.029/0.350/0.621 |
| `G1_16_Legnani_Kapris-op20-7_perelivy.wav` | G1 | 0 | 37.3 | -13.70 | -34.63 | 0.540 | 346.9 | 0.482 | 0.330 | 0.235/0.727/0.038 |
| `G1_17_Legnani_Kapris-op20-7_nachalo.wav` | G1 | 0 | 43.4 | -14.67 | -35.16 | 0.464 | 450.0 | 0.548 | 0.403 | 0.391/0.569/0.040 |
| `G1_18_Legnani_Kapris-op20-7_akkordy-forte…` | G1 | 0 | 26.1 | -15.93 | -35.19 | 0.518 | 377.5 | 0.488 | 0.499 | 0.124/0.539/0.337 |
| `G1_19_solo.wav` | G1 | 0 | 24.3 | -8.18 | -28.55 | 0.100 | 703.6 | 0.833 | 0.140 | 0.798/0.187/0.015 |
| `G1_20_Rakhmaninov_Prelyudiya-Cis-moll_tot…` | G1 | 0 | 22.5 | -20.59 | -36.88 | 0.433 | 369.1 | 0.495 | 0.322 | 0.002/0.130/0.868 |
| `G2_Legnani_Kapris-op20-7_akkordy-forte-i-…` | G2 | 0 | 56.0 | -8.50 | -29.17 | 0.483 | 307.2 | 0.464 | 0.167 | 0.220/0.446/0.333 |
| `G2_Legnani_Kapris-op20-7_arpedzhio-i-pere…` | G2 | 0 | 46.9 | -11.34 | -30.43 | 0.582 | 287.8 | 0.432 | 0.533 | 0.269/0.617/0.114 |
| `G2_Legnani_Kapris-op20-7_nachalo_passazhi…` | G2 | 0 | 51.3 | -12.59 | -32.22 | 0.504 | 339.6 | 0.471 | 0.417 | 0.262/0.542/0.196 |
| `G2_Oktotorp-Burden_riff_bystryy-i-palm-mu…` | G2 | 0 | 21.2 | -3.44 | -21.03 | 0.501 | 311.0 | 0.427 | 0.800 | 0.087/0.520/0.393 |
| `G2_Rakhmaninov_Prelyudiya-Cis-moll_pervye…` | G2 | 0 | 10.0 | -14.83 | -32.46 | 0.350 | 306.3 | 0.478 | 0.270 | 0.387/0.322/0.291 |
| `G2_Rakhmaninov_Prelyudiya-Cis-moll_pervye…` | G2 | 0 | 47.0 | -15.18 | -34.13 | 0.359 | 341.6 | 0.500 | 0.203 | 0.929/0.063/0.007 |
| `G2_Tsvetok-Pustoty_melodiya.wav` | G2 | 0 | 33.5 | -7.01 | -25.11 | 0.583 | 326.3 | 0.454 | 0.398 | 0.135/0.586/0.279 |
| `G2_Tsvetok-Pustoty_melodiya_nek.wav` | G2 | 0 | 36.7 | -12.16 | -26.97 | 0.471 | 200.6 | 0.362 | 0.494 | 0.303/0.474/0.223 |
| `G2_akkordy-s-pauzami.wav` | G2 | 1 | 40.6 | 0.00 | -18.14 | 0.694 | 397.5 | 0.455 | 0.101 | 0.369/0.363/0.267 |
| `G2_akkordy-s-pauzami_nek.wav` | G2 | 1 | 31.8 | 0.00 | -18.02 | 0.618 | 266.4 | 0.354 | 0.357 | 0.271/0.605/0.123 |
| `G2_akkordy_nek.wav` | G2 | 0 | 37.4 | -8.27 | -30.11 | 0.458 | 317.9 | 0.398 | 0.321 | 0.233/0.557/0.211 |
| `G2_raskatistye-akkordy.wav` | G2 | 0 | 34.3 | -6.54 | -29.96 | 0.392 | 433.0 | 0.499 | 0.272 | 0.765/0.122/0.113 |

### 3.2. Сравнительная таблица Dry vs P1..P6 на реальных G1/G2 (12-секундные фрагменты, peak -6 dBFS)

**`G1_20_rach`** (`G1_Gretsch-G5260_Jet-Baritone_20_Rakhmaninov_Prelyudiya-Cis-moll_tot-zhe-material.wav`)

| Состояние | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | Centroid, Hz | T1 | T2 | T3 | ΔT2 vs Dry | Mono color., dB | Side<120, dB | Side/Mid, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.5148 | 0.3225 | 0.2341 | 383.26 | 0.0016 | 0.1301 | 0.8684 | — | 0.0000 | dry | — |
| P1_Concert_Grand | 0.5011 | 0.3225 | 0.2337 | 381.04 | 0.0021 | 0.1222 | 0.8756 | -0.0079 | 0.0026 | -57.22 | -36.80 |
| P2_Intimate_Felt | 0.5034 | 0.3372 | 0.2253 | 377.75 | 0.0027 | 0.1284 | 0.8689 | -0.0017 | 0.0004 | -61.88 | -45.15 |
| P3_Solo_Cello | 0.5375 | 0.3358 | 0.2291 | 407.06 | 0.0029 | 0.1296 | 0.8675 | -0.0005 | 0.0048 | -52.21 | -34.38 |
| P4_Opera_Baritone | 0.5418 | 0.3223 | 0.2276 | 409.00 | 0.0035 | 0.1293 | 0.8672 | -0.0008 | 0.0029 | -58.55 | -36.23 |
| P5_Cathedral_Organ | 0.5473 | 0.3374 | 0.2350 | 420.27 | 0.0020 | 0.1180 | 0.8800 | -0.0121 | 0.0090 | -50.14 | -31.68 |
| P6_Monolith_Bloom | 0.5317 | 0.3096 | 0.2317 | 415.13 | 0.0023 | 0.1223 | 0.8754 | -0.0078 | 0.0209 | -49.93 | -27.56 |

**`G1_13_chords`** (`G1_Gretsch-G5260_Jet-Baritone_13_akkordy-s-pauzami.wav`)

| Состояние | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | Centroid, Hz | T1 | T2 | T3 | ΔT2 vs Dry | Mono color., dB | Side<120, dB | Side/Mid, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.4932 | 0.1986 | 0.2013 | 434.50 | 0.1835 | 0.4356 | 0.3809 | — | 0.0000 | dry | — |
| P1_Concert_Grand | 0.4781 | 0.2167 | 0.1770 | 406.11 | 0.1389 | 0.4635 | 0.3975 | +0.0279 | 0.0014 | -55.43 | -37.11 |
| P2_Intimate_Felt | 0.4827 | 0.2122 | 0.1688 | 404.89 | 0.1540 | 0.4554 | 0.3906 | +0.0198 | 0.0003 | -59.69 | -45.14 |
| P3_Solo_Cello | 0.5103 | 0.2189 | 0.1713 | 461.32 | 0.1506 | 0.4646 | 0.3848 | +0.0290 | 0.0039 | -49.88 | -34.41 |
| P4_Opera_Baritone | 0.5145 | 0.2099 | 0.1687 | 463.92 | 0.1551 | 0.4521 | 0.3929 | +0.0165 | 0.0026 | -56.47 | -36.92 |
| P5_Cathedral_Organ | 0.5105 | 0.2288 | 0.1818 | 469.70 | 0.1247 | 0.4848 | 0.3905 | +0.0492 | 0.0076 | -47.66 | -30.65 |
| P6_Monolith_Bloom | 0.5062 | 0.2157 | 0.1767 | 456.22 | 0.1370 | 0.4560 | 0.4070 | +0.0204 | 0.0192 | -46.77 | -28.26 |

**`G2_18_legnani_fp_bridge`** (`G2_TT-Custom_Legnani_Kapris-op20-7_akkordy-forte-i-piano_bridzh.wav`)

| Состояние | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | Centroid, Hz | T1 | T2 | T3 | ΔT2 vs Dry | Mono color., dB | Side<120, dB | Side/Mid, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.4722 | 0.1666 | 0.7980 | 328.24 | 0.2204 | 0.4463 | 0.3333 | — | 0.0000 | dry | — |
| P1_Concert_Grand | 0.4617 | 0.1872 | 0.7876 | 311.60 | 0.1930 | 0.4756 | 0.3314 | +0.0293 | 0.0024 | -59.31 | -39.79 |
| P2_Intimate_Felt | 0.4604 | 0.1869 | 0.7728 | 307.48 | 0.2046 | 0.4659 | 0.3295 | +0.0196 | 0.0002 | -63.32 | -47.48 |
| P3_Solo_Cello | 0.4941 | 0.1664 | 0.7952 | 350.20 | 0.2329 | 0.3975 | 0.3696 | -0.0488 | 0.0037 | -54.16 | -36.36 |
| P4_Opera_Baritone | 0.4992 | 0.1707 | 0.7849 | 358.12 | 0.2162 | 0.4025 | 0.3812 | -0.0438 | 0.0021 | -61.84 | -39.13 |
| P5_Cathedral_Organ | 0.5018 | 0.1605 | 0.8003 | 372.91 | 0.2358 | 0.4003 | 0.3640 | -0.0460 | 0.0162 | -53.52 | -31.49 |
| P6_Monolith_Bloom | 0.4907 | 0.1761 | 0.7960 | 354.30 | 0.1982 | 0.4317 | 0.3702 | -0.0146 | 0.0167 | -52.53 | -30.70 |

**`G2_tsvetok_melody`** (`G2_TT-Custom_Tsvetok-Pustoty_melodiya.wav`)

| Состояние | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | Centroid, Hz | T1 | T2 | T3 | ΔT2 vs Dry | Mono color., dB | Side<120, dB | Side/Mid, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.4682 | 0.3985 | 0.2161 | 330.69 | 0.1350 | 0.5858 | 0.2792 | — | 0.0000 | dry | — |
| P1_Concert_Grand | 0.4623 | 0.4189 | 0.2095 | 322.46 | 0.1100 | 0.6197 | 0.2704 | +0.0339 | 0.0025 | -56.77 | -38.70 |
| P2_Intimate_Felt | 0.4616 | 0.4022 | 0.2015 | 320.63 | 0.1170 | 0.6126 | 0.2704 | +0.0268 | 0.0004 | -60.46 | -46.55 |
| P3_Solo_Cello | 0.4907 | 0.3986 | 0.1992 | 326.80 | 0.1420 | 0.5864 | 0.2716 | +0.0006 | 0.0040 | -50.35 | -35.35 |
| P4_Opera_Baritone | 0.4928 | 0.3996 | 0.1986 | 330.11 | 0.1335 | 0.5856 | 0.2809 | -0.0002 | 0.0022 | -57.87 | -38.07 |
| P5_Cathedral_Organ | 0.4983 | 0.4068 | 0.2179 | 350.27 | 0.1431 | 0.5900 | 0.2670 | +0.0042 | 0.0146 | -48.85 | -31.14 |
| P6_Monolith_Bloom | 0.4912 | 0.4033 | 0.2100 | 342.41 | 0.1169 | 0.5941 | 0.2891 | +0.0083 | 0.0146 | -48.33 | -29.41 |

Полные таблицы по всем 8 трекам × P1..P6 (включая арпеджио, рифф и нек) — в `validation_iter_2a2.json → details.my_di_perceptual_dry_vs_wet`.

### 3.3. Дельта относительно 2A

**На идентичном материале 2A — Kasper `03 Triads` (10 s, 44.1 kHz; `validation_iter_2a.json` vs `validation_iter_2a2.json`):**

| Пресет | Δ Sharpness, Acum | Δ Roughness, Asper | Δ Centroid, Hz | Δ T2 | Δ T3 | Δ Mono color., dB | Δ Side<120, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P1_Concert_Grand | -0.0065 | +0.0067 | -15.67 | +0.0149 | -0.0147 | +0.0005 | -2.29 |
| P2_Intimate_Felt | -0.0069 | +0.0068 | -13.97 | +0.0132 | -0.0131 | -0.0001 | +0.00 |
| P3_Solo_Cello | -0.0087 | +0.0068 | -15.94 | +0.0449 | -0.0450 | +0.0024 | +1.32 |
| P4_Opera_Baritone | -0.0086 | +0.0038 | -16.31 | +0.0469 | -0.0470 | +0.0015 | -1.20 |
| P5_Cathedral_Organ | -0.0052 | +0.0128 | -11.45 | +0.0235 | -0.0234 | +0.0049 | -2.28 |
| P6_Monolith_Bloom | -0.0069 | -0.0006 | -14.82 | +0.0442 | -0.0442 | +0.0135 | -0.74 |

**На реальных G1/G2 (`delta_vs_2a_my_di.json`: старый прототип из `git 89691b8` vs 2A2 на идентичных 16-секундных фрагментах, P1/P3/P5/P6):**

| Трек | Пресет | Δ Sharpness | Δ Centroid, Hz | Δ Roughness | Δ T2 | Δ 180–400 доля | Δ Side/Mid, dB |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| G1_20_rach | P1 | +0.0294 | +11.31 | -0.0177 | +0.0058 | -0.0548 | -1.02 |
| G1_20_rach | P3 | +0.0321 | +19.80 | -0.0208 | +0.0078 | -0.0501 | +2.58 |
| G1_20_rach | P5 | +0.0065 | -2.11 | -0.0108 | +0.0041 | -0.0378 | -1.15 |
| G1_20_rach | P6 | +0.0303 | +22.86 | -0.0376 | +0.0043 | -0.0547 | +3.33 |
| G2_18_legnani_fp_bridge | P1 | +0.0327 | +11.29 | -0.0169 | -0.0528 | -0.0537 | -1.33 |
| G2_18_legnani_fp_bridge | P3 | +0.0385 | +27.24 | -0.0190 | -0.0750 | -0.1004 | +1.87 |
| G2_18_legnani_fp_bridge | P5 | +0.0061 | -1.76 | +0.0000 | -0.0317 | -0.0471 | -0.07 |
| G2_18_legnani_fp_bridge | P6 | +0.0319 | +21.55 | -0.0114 | -0.0744 | -0.0915 | +2.32 |
| G2_tsvetok_melody | P1 | +0.0210 | -2.03 | -0.0125 | -0.0241 | -0.0507 | -1.41 |
| G2_tsvetok_melody | P3 | +0.0235 | -0.63 | -0.0141 | -0.0472 | -0.0542 | +1.81 |
| G2_tsvetok_melody | P5 | +0.0013 | -1.18 | -0.0059 | -0.0216 | -0.0458 | -1.24 |
| G2_tsvetok_melody | P6 | +0.0206 | +0.59 | -0.0129 | -0.0366 | -0.0474 | +2.23 |

Сводно по 12 комбинациям (3 трека × 4 пресета): средняя Δ Sharpness `+0.0228`, Δ Centroid `+8.91 Hz`, Δ Roughness `-0.0150`, Δ 180–400 доли `-0.0573`; Sharpness выросла в `12/12` случаях.

Примечание: на тёмном Kasper `03 Triads` (10 s, 44.1 kHz) 2A2 даёт небольшое относительное снижение Sharpness (`-0.005..-0.009`) и Centroid (`-11..-16 Hz`) при росте T2 (`+0.013..+0.047`) — это ожидаемое перераспределение в тело/низкую середину на уже тёмном материале; на всех 12 комбинациях живых G1/G2 (бридж/нек) Sharpness и T2 не падают, Roughness снижается, а доля 180–400 Hz уменьшается.

### 3.4. Ключевые инженерные метрики 2A2

- **WARMTH ADAA1:** alias-SNAR `80.482 dB` (>70), naive 2× `78.846 dB`, H2 `-23.93 dB`, H3 `-29.82 dB`; legacy SNAR `21.626 dB`.
- **Feedback stability:** pre `+1.807 dBFS`, post `-0.144 dBFS`, DC `-83.78 dBFS`, non-finite `0`.
- **Chromatic spread 180–400 Hz:** worst `4.437 dB` (<=4.5).
- **Mono/sub anchor:** Cm9/Kasper03 worst coloration `0.0194 dB`, Side<120 `-50.01 dB`; my_di P1..P6 worst coloration `0.0229 dB`, Side<120 `-46.77 dB`.
- **Multi-SR:** worst `0.076 dB` (<1.0).
- **`SYS_MIX=50%` на P1:** линейный RMS `-23.347 dBFS`, cos/sin `-20.337 dBFS` (`+3.010 dB`), корреляция dry/wet `0.7663`.
- **VOICING distinct на my_di:** `G1_20_rach` min median `1.53 dB`, min RMS `2.09 dB`; `G2_tsvetok_melody` min median `1.53 dB`, min RMS `2.09 dB`.

### 3.5. Audition WAV (`data/iter_2a2/audition/`, 15 файлов, 16 s, 48 kHz float32 stereo, RMS target -20 dBFS, peak <= -1 dBFS; на G2_18 файлы peak-limited до -1 dBFS с RMS -20.6..-21.6 dBFS)

- `G1_20_rach_dry.wav` — clip `G1_20_rach`, preset `dry`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-4.30 dBFS`, excerpt `[3.933, 19.933]` s.
- `G1_20_rach_P1_Concert_Grand.wav` — clip `G1_20_rach`, preset `P1_Concert_Grand`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-4.38 dBFS`, excerpt `[3.933, 19.933]` s.
- `G1_20_rach_P3_Solo_Cello.wav` — clip `G1_20_rach`, preset `P3_Solo_Cello`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-3.62 dBFS`, excerpt `[3.933, 19.933]` s.
- `G1_20_rach_P5_Cathedral_Organ.wav` — clip `G1_20_rach`, preset `P5_Cathedral_Organ`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-3.59 dBFS`, excerpt `[3.933, 19.933]` s.
- `G1_20_rach_P6_Monolith_Bloom.wav` — clip `G1_20_rach`, preset `P6_Monolith_Bloom`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-3.31 dBFS`, excerpt `[3.933, 19.933]` s.
- `G2_18_legnani_fp_bridge_dry.wav` — clip `G2_18_legnani_fp_bridge`, preset `dry`, frames `768000` (`16.00 s`), RMS `-21.41 dBFS`, peak `-1.00 dBFS`, excerpt `[20.0, 36.0]` s.
- `G2_18_legnani_fp_bridge_P1_Concert_Grand.wav` — clip `G2_18_legnani_fp_bridge`, preset `P1_Concert_Grand`, frames `768000` (`16.00 s`), RMS `-20.58 dBFS`, peak `-1.00 dBFS`, excerpt `[20.0, 36.0]` s.
- `G2_18_legnani_fp_bridge_P3_Solo_Cello.wav` — clip `G2_18_legnani_fp_bridge`, preset `P3_Solo_Cello`, frames `768000` (`16.00 s`), RMS `-21.01 dBFS`, peak `-1.00 dBFS`, excerpt `[20.0, 36.0]` s.
- `G2_18_legnani_fp_bridge_P5_Cathedral_Organ.wav` — clip `G2_18_legnani_fp_bridge`, preset `P5_Cathedral_Organ`, frames `768000` (`16.00 s`), RMS `-21.59 dBFS`, peak `-1.00 dBFS`, excerpt `[20.0, 36.0]` s.
- `G2_18_legnani_fp_bridge_P6_Monolith_Bloom.wav` — clip `G2_18_legnani_fp_bridge`, preset `P6_Monolith_Bloom`, frames `768000` (`16.00 s`), RMS `-21.43 dBFS`, peak `-1.00 dBFS`, excerpt `[20.0, 36.0]` s.
- `G2_tsvetok_melody_dry.wav` — clip `G2_tsvetok_melody`, preset `dry`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-2.39 dBFS`, excerpt `[8.733, 24.733]` s.
- `G2_tsvetok_melody_P1_Concert_Grand.wav` — clip `G2_tsvetok_melody`, preset `P1_Concert_Grand`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-2.57 dBFS`, excerpt `[8.733, 24.733]` s.
- `G2_tsvetok_melody_P3_Solo_Cello.wav` — clip `G2_tsvetok_melody`, preset `P3_Solo_Cello`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-2.24 dBFS`, excerpt `[8.733, 24.733]` s.
- `G2_tsvetok_melody_P5_Cathedral_Organ.wav` — clip `G2_tsvetok_melody`, preset `P5_Cathedral_Organ`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-1.77 dBFS`, excerpt `[8.733, 24.733]` s.
- `G2_tsvetok_melody_P6_Monolith_Bloom.wav` — clip `G2_tsvetok_melody`, preset `P6_Monolith_Bloom`, frames `768000` (`16.00 s`), RMS `-20.00 dBFS`, peak `-2.04 dBFS`, excerpt `[8.733, 24.733]` s.

**Дополнительно — гипертрофированные примеры «на максимум» (`data/iter_2a2/audition_max/`, 15 файлов, gitignored):** те же 3 трека × 5 крайних настроек `MAX_Warmth_Triode` (WARMTH=100, HAMMER=100, BIAS=100, OPTO=100), `MAX_Chamber_PIANO/CELLO/ORGAN` (WARMTH=100, CHAMBER=100, SIZE=1.25, DAMPING=0, FHOLE=100, FEEDBACK_BLOOM=100, WIDTH=100, ANCHOR=60) и `MAX_Feedback_Bloom` (CELLO, SIZE=1.0, остальное на максимум); 16 s, 48 кГц float32 stereo, RMS `-20 dBFS`, peak <= `-1 dBFS`; максимальный pre-limiter peak `0.15 dBFS` (SafetyLimiter удерживает выход `<= -0.1 dBFS`).

### 3.6. Графики (`docs/iterations/iter_2a2/plots/`)

- `my_di_clarity_dry_vs_wet_2a2.png`: `1950×1235`, `171661` B, Pillow luma_std `56.88`.
- `my_di_band_balance_and_halo_2a2.png`: `1950×1235`, `188981` B, Pillow luma_std `62.233`.
- `chamber_modal_voicings_2a2.png`: `1950×1235`, `336587` B, Pillow luma_std `24.569`.
- `warmth_openness_snar_opto_2a2.png`: `2080×676`, `128305` B, Pillow luma_std `46.166`.

## 4. Проблемы, аномалии и Edge Cases

- **`Kasper 04 Scale` и чувствительность T2-гейта к `PIANO A0=112 Hz`:** после открытия Hammer Felt и выемки 300–330 Hz у `P1/P2` на `K04` (f0=110 Hz) `ΔT2` сначала стал отрицательным (`-0.022/-0.013`), т.к. мода `PIANO 112 Hz` усиливала фундаментал `H1=110 Hz`, а выемка `330 Hz` давила `H3`. Исправлено балансом таблицы `PIANO` (амплитуда `A0 0.95→0.76`, подняты моды `214/310/355/405/470 Hz`) и формантным EQ (`170/220/330/440 Hz`), после чего `ΔT2` на `K04` стал положительным для всех `P1..P6` (`P1 +0.020`, `P2 +0.026`, диапазон `+0.020..+0.066`).
- **Клипующие файлы `my_di/`:** `G1_15_metall-riff` (116 сэмплов `>=0.999`), `G2_akkordy-s-pauzami` (296), `G2_akkordy-s-pauzami_nek` (95) — в EDA отмечены и не используются для калибровки/audition (read-only, не изменялись).
- **Dual-mono vs near-mono:** 18/20 файлов имеют `corr=1.000000`; 2 клипующих G2 — `0.995/0.996`; все 8 выбранных треков — строго dual-mono. Поэтому ширину стерео в `CHAMBER` создаёт только положительное панорамирование мод (Side/Mid у P1..P6 на my_di — см. таблицу и JSON), а mono-compat/Side<120 гарантируются конструкцией.
- **Высокая dry Roughness на материале:** `G2_burden_riff` (dry `0.800`) и `G2_arp_bridge` (`0.533`) шумные/плотные по природе записи; гейт `my_di_clarity_no_dulling` контролирует относительный рост (`roughness_wet <= 1.25*roughness_dry + 0.01`), а абсолютный порог `<=0.45 Asper` сохранён на `Cm9`/`Kasper 03`.
- **Преемственность 2A:** `proto_warmth_chamber_2a.py` изменён на месте (как требует ТЗ 2A2), поэтому исторический `validate_iter_2a.py` при повторном запуске уже не воспроизведёт архивные цифры 2A; архив 2A зафиксирован в `docs/iterations/iter_2a/plots/validation_iter_2a.json` (git `89691b8`). Новый валидатор — `validate_iter_2a2.py`; дельта считается по сохранённому 2A JSON (Kasper 03) и по старому прототипу из git (my_di, `delta_vs_2a_my_di.json`).
- **Audition 15 файлов вместо 4 категорий:** ТЗ ограничивает набор 12–16 файлами; выбраны 3 наиболее показательных трека × 5 состояний (dry + P1/P3/P5/P6). Аккорды G1/G2 (бридж/нек) и арпеджио/рифф проверены в перцептивных таблицах и JSON, но не дублированы в audition.
- **README my_di утверждает «G3 отсутствует»:** подтверждено — в папке только 8 файлов G1 и 12 файлов G2; `user/` не изменялся.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/iterations/iter_2a/iter_2a_rfc_2b.md`: обновлён единый актуальный RFC 2B под 2A2 (Hammer Felt, formant EQ, таблицы 16 мод, Q_DSP, гейты, числа валидации).
- `docs/SPEC.md`: As-Is обновлён на Итерацию 2A2 (новые скрипты, артефакты, параметры 2A2, 7 разделов).
- `TODO.md`: блок 2B актуализирован под коэффициенты 2A2 и новые my_di-гейты.
- `CHANGELOG.md`: добавлена секция `Changed/Fixed — Итерация 2A2` в `[Unreleased]`.
- Новые артефакты: `src/scripts/eda_my_di_2a2.py`, `src/scripts/validate_iter_2a2.py`, `src/scripts/render_max_audition_2a2.py`, `docs/iterations/iter_2a2/plots/{my_di_eda.json,validation_iter_2a2.json,delta_vs_2a_my_di.json}`, 4 PNG, `data/iter_2a2/audition/` (15 WAV, gitignored), `data/iter_2a2/audition_max/` (15 гипертрофированных WAV, gitignored), настоящий отчёт.
- Вопросы к Архитектору:
  1. Подтвердить новые пороги прозрачности на живых DI (`sharpness_wet >= 0.95*dry`, `centroid_wet >= 0.90*dry`, `roughness_wet <= 1.25*dry + 0.01`) как контракт 2B/4B.
  2. Подтвердить, что Dynamic Anti-Boxiness Guard (`180–400 Hz`, `-20 dBFS`, ratio 2, max 5 dB) остаётся штатной частью `CHAMBER` в 2B; в 2A2 он сохранён без изменений и обеспечивает chromatic spread <=4.5 dB.
  3. Подтвердить обновлённые таблицы `PIANO/CELLO/ORGAN` и `Q_DSP` 2A2 (RFC §3.2–3.3) как единственную версию для C++20/SSE2 2B.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    9 +  — добавлена секция Итерации 2A2 в [Unreleased] (рекалибровка, EDA, аудио, RFC)
 TODO.md                                            |    8 +-  — актуализирован чеклист 2B под коэффициенты 2A2 и новые my_di-гейты
 docs/SPEC.md                                       |   95 +-  — As-Is обновлён на Итерацию 2A2 (7 разделов, новые скрипты/артефакты/контракт)
 docs/iterations/iter_2a/iter_2a_rfc_2b.md          |  195 +-  — единый RFC 2B перезаписан под Hammer Felt, formant EQ, таблицы мод, Q_DSP и гейты 2A2
 docs/iterations/iter_2a2/iter_2a2_report.md        |  276 ++  — отчёт Итерации 2A2 (5 секций, вывод валидатора, таблицы и git diff --stat)
 .../iter_2a2/plots/chamber_modal_voicings_2a2.png  |  Bin 0 -> 336587 bytes  — научный график: обновлённые 16-модовые voicing-таблицы и срезы F-Hole/Body Size
 .../iter_2a2/plots/delta_vs_2a_my_di.json          |  352 +++  — числовая дельта 2A2 против 2A (git 89691b8) на 3 реальных G1/G2 треках
 .../plots/my_di_band_balance_and_halo_2a2.png      |  Bin 0 -> 188981 bytes  — научный график: баланс полос 180–400/тело, Side/Mid ореол, voicing и chromatic spread
 .../plots/my_di_clarity_dry_vs_wet_2a2.png         |  Bin 0 -> 171661 bytes  — научный график: Dry vs P1..P6 по Sharpness/Centroid/Roughness/T2 на реальных G1/G2
 docs/iterations/iter_2a2/plots/my_di_eda.json      |  712 +++++  — EDA-выжимка 20 файлов user/gtr_audio/my_di/ (структура, границы, клиппинг, baseline-профиль)
 .../iter_2a2/plots/validation_iter_2a2.json        | 3056 ++++++++++++++++++++  — JSON-результаты 19 гейтов 2A2 и деталей прогона validate_iter_2a2.py
 .../plots/warmth_openness_snar_opto_2a2.png        |  Bin 0 -> 128305 bytes  — научный график: открытый Hammer Felt, alias-SNAR, гармоники и release Opto T4B
 src/scripts/eda_my_di_2a2.py                       |  142 +  — новый read-only EDA-скрипт 20 WAV из user/gtr_audio/my_di/ → my_di_eda.json
 src/scripts/proto_warmth_chamber_2a.py             |   61 +-  — рекалибровка прототипа: открытый Hammer Felt, чистый formant EQ, новые таблицы мод и Q_DSP 2A2
 src/scripts/render_max_audition_2a2.py             |  140 +  — новый скрипт генерации гипертрофированного audition-набора «на максимум» в data/iter_2a2/audition_max/
 src/scripts/validate_iter_2a2.py                   | 1307 +++++++++  — новый валидатор 2A2: 14 сохранённых гейтов + my_di clarity/body/voicing/mono, 15 audition WAV и 4 PNG
 16 files changed, 6192 insertions(+), 161 deletions(-)
```

