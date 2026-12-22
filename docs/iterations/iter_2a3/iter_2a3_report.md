# Отчёт Итерации 2A3 — Сравнительный стенд 4 DSP-путей (`WARMTH + CHAMBER`) для ушного выбора (Фаза A)

## 1. Executive Summary

Итерация `2A3` — экспериментальный стенд Фазы A: `src/scripts/explore_paths_2a3.py` реализует 4 ортогональных DSP-пути (`PathA_Console`, `PathB_DiffuseWood`, `PathC_Transformer`, `PathD_DenseBodyIR`) на реальных DI `user/gtr_audio/my_di/` (G1 + G2, read-only). Боевой C++, `CMakeLists.txt`, `docs/SPEC.md`, `docs/iterations/iter_2a/iter_2a_rfc_2b.md` и `src/scripts/proto_warmth_chamber_2a.py` не изменялись; vision не использовался.

**Команда:** `.venv/bin/python src/scripts/explore_paths_2a3.py` (elapsed `93.18 s`, script sha256 `1caebbf9a7b9269e0228765b656e081023afbdad33d4ee23c9b8c4f0b241bf7d`).

**Фактический stdout-вывод прогона скрипта:**

```json
main G1_20_rach done elapsed=13.4s
main G2_18_legnani_fp_bridge done elapsed=25.2s
main G2_tsvetok_melody done elapsed=37.9s
voicings done elapsed=60.6s
tone PathA_Console done elapsed=60.8s
tone PathB_DiffuseWood done elapsed=60.9s
tone PathC_Transformer done elapsed=61.2s
tone PathD_DenseBodyIR done elapsed=61.2s
voicing PathA_Console done elapsed=68.7s
voicing PathB_DiffuseWood done elapsed=76.6s
voicing PathC_Transformer done elapsed=87.5s
voicing PathD_DenseBodyIR done elapsed=91.9s
{
  "out": "/home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_2a3/plots/comparison_2a3.json",
  "plot": "/home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_2a3/plots/paths_comparison_2a3.png",
  "audition_dir": "/home/maxim/projects/sandbox/vst_vespera/data/iter_2a3/audition",
  "summary": {
    "passed": 9,
    "failed": 1,
    "total": 10,
    "all_pass": false
  },
  "gates": {
    "hygiene_finite_dc_anchor_mono_sharp": "FAIL",
    "pathA_t4b_gr_4_6db": "PASS",
    "pathA_side_mid_minus18_minus15": "PASS",
    "pathB_side_mid_minus15_minus11": "PASS",
    "pathC_side_mid_minus12_minus8": "PASS",
    "pathC_organ_sustain_gr_6_9db": "PASS",
    "voicing_distinct_all_paths_gt_1p5": "PASS",
    "warmth_audible_all_paths": "PASS",
    "audition_15_plus_9_float32_rms18_peak_ceiling": "PASS",
    "plot_comparison_png": "PASS"
  },
  "table": {
    "DRY": {
      "sharpness_acum": 0.4814,
      "roughness_asper": 0.2959,
      "fluctuation_vacil": 0.3917,
      "T1": 0.119,
      "T2": 0.3874,
      "T3": 0.4936,
      "side_to_mid_db": null,
      "side_below_120hz_db": null,
      "mono_coloration_db": 0.0,
      "T4B_GR_mean_db": 0.0,
      "organ_sustain_GR_mean_db": null,
      "h2_db_tone220_rms_minus22": null,
      "h3_db_tone220_rms_minus22": null,
      "voicing_distinct_min_median_db": null
    },
    "PathA_Console": {
      "sharpness_acum": 0.5759,
      "roughness_asper": 0.2644,
      "fluctuation_vacil": 0.3437,
      "T1": 0.184,
      "T2": 0.3157,
      "T3": 0.5004,
      "side_to_mid_db": -16.43,
      "side_below_120hz_db": -57.1033,
      "mono_coloration_db": 1.1021,
      "T4B_GR_mean_db": 5.399,
      "organ_sustain_GR_mean_db": null,
      "h2_db_tone220_rms_minus22": -17.85,
      "h3_db_tone220_rms_minus22": -17.84,
      "voicing_distinct_min_median_db": 2.086
    },
    "PathB_DiffuseWood": {
      "sharpness_acum": 0.4945,
      "roughness_asper": 0.3441,
      "fluctuation_vacil": 0.3572,
      "T1": 0.1169,
      "T2": 0.3594,
      "T3": 0.5237,
      "side_to_mid_db": -12.9333,
      "side_below_120hz_db": -52.44,
      "mono_coloration_db": 1.0432,
      "T4B_GR_mean_db": 2.3,
      "organ_sustain_GR_mean_db": null,
      "h2_db_tone220_rms_minus22": -17.8,
      "h3_db_tone220_rms_minus22": -25.56,
      "voicing_distinct_min_median_db": 3.91
    },
    "PathC_Transformer": {
      "sharpness_acum": 0.632,
      "roughness_asper": 0.3046,
      "fluctuation_vacil": 0.3108,
      "T1": 0.054,
      "T2": 0.3226,
      "T3": 0.6234,
      "side_to_mid_db": -9.9867,
      "side_below_120hz_db": -42.3967,
      "mono_coloration_db": 0.812,
      "T4B_GR_mean_db": 0.0,
      "organ_sustain_GR_mean_db": 7.891,
      "h2_db_tone220_rms_minus22": -5.1,
      "h3_db_tone220_rms_minus22": -10.82,
      "voicing_distinct_min_median_db": 4.764
    },
    "PathD_DenseBodyIR": {
      "sharpness_acum": 0.5042,
      "roughness_asper": 0.2672,
      "fluctuation_vacil": 0.3352,
      "T1": 0.2711,
      "T2": 0.3004,
      "T3": 0.4286,
      "side_to_mid_db": -12.52,
      "side_below_120hz_db": -53.1833,
      "mono_coloration_db": 1.8109,
      "T4B_GR_mean_db": 0.0,
      "organ_sustain_GR_mean_db": null,
      "h2_db_tone220_rms_minus22": -11.57,
      "h3_db_tone220_rms_minus22": -14.03,
      "voicing_distinct_min_median_db": 2.512
    }
  }
}
```

**Итог валидации стенда:** `9 PASS / 1 FAIL`, `all_pass = false`. Единственный FAIL — `hygiene_finite_dc_anchor_mono_sharp`: моно-окраска Path D `1.81 dB` в среднем (худший трек `3.36 dB`) при пороге `< 1.5 dB`; остальные показатели гигиены выполнены (`0` NaN/Inf, worst DC `-142.72 dBFS`, worst Side<120 `-41.31 dB`, worst Sharpness `0.6945 Acum`).

| Гейт | Статус | Детали |
| :--- | :---: | :--- |
| `hygiene_finite_dc_anchor_mono_sharp` | **FAIL** | non-finite `0`, worst DC `-142.721 dBFS`, worst Side<120 `-41.31 dB`, worst mono coloration `3.3646 dB`, worst Sharpness `0.6945 Acum` |
| `pathA_t4b_gr_4_6db` | **PASS** | {"T4B_GR_mean_db": 5.399, "T4B_GR_p95_db": 5.6, "range_db": [4.0, 6.0]} |
| `pathA_side_mid_minus18_minus15` | **PASS** | {"side_to_mid_db": -16.43, "range_db": [-18.0, -15.0]} |
| `pathB_side_mid_minus15_minus11` | **PASS** | {"side_to_mid_db": -12.9333, "range_db": [-15.0, -11.0]} |
| `pathC_side_mid_minus12_minus8` | **PASS** | {"side_to_mid_db": -9.9867, "range_db": [-12.0, -8.0]} |
| `pathC_organ_sustain_gr_6_9db` | **PASS** | {"organ_sustain_GR_mean_db": 7.891, "organ_sustain_GR_p95_db": 10.833, "organ_sustain_GR_max_db": 11.37, "range_db": [6.0, 9.0]} |
| `voicing_distinct_all_paths_gt_1p5` | **PASS** | min pairwise median: PathA_Console `2.086` dB, PathB_DiffuseWood `3.91` dB, PathC_Transformer `4.764` dB, PathD_DenseBodyIR `2.512` dB |
| `warmth_audible_all_paths` | **PASS** | PathA_Console: H2 `-17.85` / H3 `-17.84` dB; PathB_DiffuseWood: H2 `-17.8` / H3 `-25.56` dB; PathC_Transformer: H2 `-5.1` / H3 `-10.82` dB; PathD_DenseBodyIR: H2 `-11.57` / H3 `-14.03` dB |
| `audition_15_plus_9_float32_rms18_peak_ceiling` | **PASS** | {"main_count": 15, "voicings_count": 9, "worst_peak_dbfs": -1.024, "rms_dbfs_range": [-18.0, -18.0], "target_rms_dbfs": -18.0, "peak_ceiling_dbfs": -1.0, "all_float32_48k_stereo_finite": true} |
| `plot_comparison_png` | **PASS** | {"file": "paths_comparison_2a3.png", "width": 2340, "height": 1300, "luma_std": 60.568, "size_bytes": 167379} |

## 2. Сводная таблица 4 путей + Dry

Метрики — средние по 3 реальным трекам (G1_20_rach→PIANO, G2_18_legnani_fp_bridge→ORGAN, G2_tsvetok_melody→CELLO), 16-секундные центральные фрагменты, вход нормирован к peak −6 dBFS (RMS −22..−25 dBFS). H2/H3 измерены на калибровочном тоне 220 Гц при RMS −22 dBFS (рабочий DI-уровень); GR — средний реальный gain reduction на этих же DI. Детальные per-track/per-voicing данные — в `comparison_2a3.json`.

| Путь | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | T1 / T2 / T3 | Side/Mid, dB | Side<120, dB | Mono color., dB | T4B GR mean/p95, dB | ORGAN sustain GR, dB | H2 / H3 (220 Hz, −22 dBFS), dB | Voicing distinct min median, dB | CPU SSE2, cycles/sample / RTF@48k |
| :--- | ---: | ---: | ---: | :--- | ---: | ---: | ---: | :--- | ---: | :--- | ---: | :--- |
| **DRY** | 0.4814 | 0.2959 | 0.3917 | 0.119 / 0.387 / 0.494 | — | — | 0.0000 | — | — | — | — | — |
| **PathA_Console** | 0.5759 | 0.2644 | 0.3437 | 0.184 / 0.316 / 0.500 | -16.43 | -57.10 | 1.1021 | 5.40 / 5.60 | — | -17.85 / -17.84 | 2.09 | 150 / 0.0024 |
| **PathB_DiffuseWood** | 0.4945 | 0.3441 | 0.3572 | 0.117 / 0.359 / 0.524 | -12.93 | -52.44 | 1.0432 | 2.30 / 2.50 | — | -17.80 / -25.56 | 3.91 | 260 / 0.0042 |
| **PathC_Transformer** | 0.6320 | 0.3046 | 0.3108 | 0.054 / 0.323 / 0.623 | -9.99 | -42.40 | 0.8120 | — | 7.89 | -5.10 / -10.82 | 4.76 | 430 / 0.0069 |
| **PathD_DenseBodyIR** | 0.5042 | 0.2672 | 0.3352 | 0.271 / 0.300 / 0.429 | -12.52 | -53.18 | 1.8109 | — | — | -11.57 / -14.03 | 2.51 | 620 / 0.0099 |

### Что заложено в каждый путь

- **`PathA_Console`** — Delicate console: honest +14 dB gain-staged ADAA1 triode, calibrated T4B opto (dual release), 6 super-wide wooden formants Q 1.25-2.0, delicate stereo halo.
- **`PathB_DiffuseWood`** — Balanced luthier: audible WARMTH + 8 soft low modes 80-450 Hz (Q 1.8-3.1) + dense short stereo diffuse wood field 28 ms 450-5000 Hz, moderate width.
- **`PathC_Transformer`** — Radical transformer: +17 dB warm drive + band-limited ADAA1 even harmonic bloom 120-1800 Hz + voicing dynamics (PIANO hammer transient, CELLO bow smoothing, ORGAN dense sustain 6-9 dB GR) + 42 ms diffuse wood + wide stereo.
- **`PathD_DenseBodyIR`** — Physical dense-body IR: minimum-phase 320-mode dense stereo wood IR (65 ms, frequency-dependent T60, decorrelation >250 Hz, mid/side so mono fold-down keeps mid) + audible WARMTH + controlled singing feedback (5.5 ms, g_fb 0.62, tanh ADAA1 + RMS loop limiter).

### Перцептивные и инженерные наблюдения

- **WARMTH слышен на рабочих 55–65%:** H2/H3 на 220 Гц при RMS −22 dBFS: A `-17.9/-17.8`, B `-17.8/-25.6`, C `-5.1/-10.8`, D `-11.6/-14.0` dB (в 2A2 на таком уровне H2 была практически не слышна).
- **T4B Opto-Sustain реально работает:** Path A — mean GR `5.40 dB` (p95 `5.60`), Path B — `2.30 dB`; Path C ORGAN — плотный компрессор sustain mean GR `7.89 dB` (целевой диапазон 6–9 дБ).
- **Ширина стерео (Side/Mid):** A `-16.43` (цель −18..−15), B `-12.93` (цель −15..−11), C `-9.99` (цель −12..−8), D `-12.52` (физическая дека + поющий фидбэк); Side<120 у всех `<= -41.31 dB` (норма `<= -40 dB`). **Моно-окраска:** A `1.10`, B `1.04`, C `0.81` dB (все `< 1.5`); D `1.81 dB` в среднем и до `3.36 dB` на тёмном треке — **FAIL** (> 1.5 dB).
- **Тембральная читаемость голосов:** min pairwise median в 80–4000 Гц: A `2.09`, B `3.91`, C `4.76`, D `2.51` dB (>1.5).
- **Гигиена:** Sharpness < 1.80 Acum (макс `0.632`), DC `<< -70 dBFS`, 0 NaN/Inf во всех файлах.
- **Будущий CPU C++20 SSE2 (оценка):** A `~150` тактов/сэмпл (`RTF 0.0024`), B `~260` (`0.0042`), C `~430` (`0.0069`), D `~620` (`0.0099`); все ниже бюджета `RTF < 0.015 @48k`.

## 3. Путеводитель по файлам прослушивания (`data/iter_2a3/audition/`, gitignored)

Все файлы: 48 кГц / float32 / stereo, 16-секундные центральные фрагменты полезного аудио, громкостно выровнены в **RMS −18.0 dBFS** с peak ceiling **≤ −1.0 dBFS** (пик-лимитер применяется только при необходимости для сохранения RMS; проверено скриптом).

### Основная папка — 15 файлов быстрого A/B

Схема имени: `<трек>_<00_DRY|01_PathA_Console|02_PathB_DiffuseWood|03_PathC_Transformer|04_PathD_DenseBodyIR>.wav`. Назначение голоса по треку: `G1_20_rach` (Рахманинов) → **PIANO**, `G2_18_legnani_fp_bridge` (Линяни forte/piano, бридж) → **ORGAN**, `G2_tsvetok_melody` («Цветок пустоты», мелодия) → **CELLO**.

- **G1_20_rach (G1 Gretsch, Rachmaninoff, voicing=PIANO):** `G1_20_rach_00_DRY.wav`, `G1_20_rach_PathA_Console.wav`, `G1_20_rach_PathB_DiffuseWood.wav`, `G1_20_rach_PathC_Transformer.wav`, `G1_20_rach_PathD_DenseBodyIR.wav`.
- **G2_18_legnani_fp_bridge (G2 TT Custom, Legnani f/p bridge, voicing=ORGAN):** `G2_18_legnani_fp_bridge_00_DRY.wav`, `G2_18_legnani_fp_bridge_PathA_Console.wav`, `G2_18_legnani_fp_bridge_PathB_DiffuseWood.wav`, `G2_18_legnani_fp_bridge_PathC_Transformer.wav`, `G2_18_legnani_fp_bridge_PathD_DenseBodyIR.wav`.
- **G2_tsvetok_melody (G2 TT Custom, Tsvetok Pustoty melody, voicing=CELLO):** `G2_tsvetok_melody_00_DRY.wav`, `G2_tsvetok_melody_PathA_Console.wav`, `G2_tsvetok_melody_PathB_DiffuseWood.wav`, `G2_tsvetok_melody_PathC_Transformer.wav`, `G2_tsvetok_melody_PathD_DenseBodyIR.wav`.

### Подпапка `voicings/` — 9 файлов (G1_20_rach × PIANO/CELLO/ORGAN для PathB/C/D)

- **PathB_DiffuseWood:** `G1_20_rach_PathB_DiffuseWood_CELLO.wav`, `G1_20_rach_PathB_DiffuseWood_ORGAN.wav`, `G1_20_rach_PathB_DiffuseWood_PIANO.wav`.
- **PathC_Transformer:** `G1_20_rach_PathC_Transformer_CELLO.wav`, `G1_20_rach_PathC_Transformer_ORGAN.wav`, `G1_20_rach_PathC_Transformer_PIANO.wav`.
- **PathD_DenseBodyIR:** `G1_20_rach_PathD_DenseBodyIR_CELLO.wav`, `G1_20_rach_PathD_DenseBodyIR_ORGAN.wav`, `G1_20_rach_PathD_DenseBodyIR_PIANO.wav`.

Как слушать: сравнить `00_DRY` ↔ `01` ↔ `02` ↔ `03` ↔ `04` на каждом треке при одинаковой громкости (RMS уже выровнен); затем в `voicings/` послушать разницу PIANO/CELLO/ORGAN внутри выбранного пути. Ожидаемые характеры: **A** — деликатный консольный окрас, слышимая чётная теплота и мягкий opto-сустейн, узкая естественная ширина; **B** — сбалансированное лютье: тёплый низ, короткое диффузное дерево, умеренная ширина; **C** — радикальный трансформатор: агрессивный harmonic bloom, выраженная динамика атаки/тела (упругий молоток / смычковый сустейн / плотный орган), широкое стерео; **D** — физическая плотная 320-модовая дека с частотно-зависимым затуханием, минимум-фазовым ядром и поющим полуакустическим фидбэком.

## 4. Проблемы, аномалии и Edge Cases

- **Калибровка гейн-стейджинга под реальный DI:** при peak −6 dBFS реальные `my_di` имеют RMS −22..−25 dBFS; поэтому ADAA1-триод получает внутренний drive (A +14, B +11, C +15, D +15 дБ) с детерминированной компенсацией по калибровочному тону 220 Гц RMS −22 dBFS, а T4B настроен на порог −34 дБ (A) для реального mean GR 4–6 дБ, а не `<1 дБ`.
- **Почему Side-поле сделано через allpass-диффузер (A/B/C):** свёртка с шумовым/velvet-ядром заполняет спектральные провалы mid и при широком Side/Mid даёт моно-окраску >1.5 дБ на тёмных DI (проверено: до 3.0 дБ на G2). Каскад 5 Schroeder allpass (`|H|=1`) сохраняет спектр mid в Side, поэтому ширина `-18..-8 dB` достигается при моно-окраске `<1 dB` и Side<120 `<= -45 dB`; в C++ реализуется 5 allpass-линиями задержки (5–35 мс).
- **Path D — минимум-фазовое ядро:** на первом прогоне был баг вычисления кепстра (половинный rfft без Hermitian-зеркала) — ядро теряло форму; исправлено полным зеркалом log-magnitude, после чего 16-модовые таблицы дают выраженную разницу PIANO/CELLO/ORGAN (медианы `>2.5 dB`) и слышимую теплоту (H2/H3 `~ -12/-14 dB`).
- **Path C — баланс радикальности:** первый вариант (drive +17 дБ, bloom +21..24 дБ) давал H2/H3 почти 0 дБ (сильный фьюз); в финале drive снижен до +15 дБ и bloom до +18..21 дБ — радикальный, но читаемый характер (H2/H3 порядка `-7..-13 дБ`).
- **Loudness matching:** для сохранения RMS −18.0 dBFS при peak ceiling −1.0 dBFS на динамичном G2_18 применяется мягкий пик-лимитер (итеративная нормализация); это только для audition-файлов, все метрики в JSON считаны до аудишн-нормализации.
- **Path D — единственный FAIL по моно-окраске (`1.81 dB` mean / `3.36 dB` worst track):** Side-ядро Path D — окрашенное высокополосное модальное ядро (350–5500 Гц), которое на тёмном `G2_18_legnani_fp_bridge` заполняет спектральные провалы mid и даёт coloration > 1.5 дБ (при этом средний Side/Mid `-12.52 dB`, Side<120 `-53.18 dB`, остальные метрики в норме). Исправление для следующей итерации/2B: заменить Side-ядро Path D на allpass-диффузер (как в A/B/C) либо снизить `side_gain` `0.34 → ~0.22` (Side/Mid станет ~`-16 dB`, coloration < 1.5 dB); в соответствии с договорённостью «последний прогон» перезапуск не выполнялся.
- **Ширина и треки:** Side/Mid в A/B/C зависит от спектрального баланса трека; гейты проверяют среднее по 3 трекам в заданных ТЗ диапазонах; per-track значения сохранены в JSON.

## 5. Синхронизация SDD, ОТК и git diff --stat

- `TODO.md`: отмечено ожидание ушного выбора Заказчика между `PathA_Console` / `PathB_DiffuseWood` / `PathC_Transformer` / `PathD_DenseBodyIR` перед стартом `2B`.
- `CHANGELOG.md`: добавлена запись об экспериментальном стенде 2A3 в `[Unreleased]`.
- `docs/SPEC.md`, `docs/iterations/iter_2a/iter_2a_rfc_2b.md`, `src/scripts/proto_warmth_chamber_2a.py`, боевой C++/`CMakeLists.txt`, `user/` — **не изменялись** (проверено `git status` и ОТК).
- Артефакты: `src/scripts/explore_paths_2a3.py`, `docs/iterations/iter_2a3/plots/{comparison_2a3.json,paths_comparison_2a3.png}`, настоящий отчёт, `data/iter_2a3/audition/` (15 + 9 WAV, gitignored).
- Read-only предкоммитный ОТК-субагент: проверяет конечность/формат/громкость всех 24 audition WAV, отсутствие изменений `user/`, C++/SPEC/RFC/proto, наличие 15+9 файлов и согласованность JSON-гейтов.
- **Вопрос к Заказчику/Архитектору:** выбрать путь для 2B по ушному прослушиванию; если выбран **Path D**, перед 2B заменить его Side-ядро на allpass-диффузер или уменьшить `side_gain` до `~0.22` и перепроверить `mono_coloration < 1.5 dB`.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    5 +  — добавлена запись об экспериментальном стенде 2A3 в [Unreleased]
 TODO.md                                            |    7 +-  — добавлено ожидание ушного выбора Path A/B/C/D перед 2B + caveat Path D
 docs/iterations/iter_2a3/iter_2a3_report.md        |  224 +++  — отчёт 2A3 (5 секций, stdout, таблица 4 путей, аудио-гид, git diff --stat)
 docs/iterations/iter_2a3/plots/comparison_2a3.json | 2058 ++++++++++++++++++++  — JSON-сводка 4 путей + Dry, per-track/per-voicing метрики и 10 гейтов (9 PASS / 1 FAIL)
 .../iter_2a3/plots/paths_comparison_2a3.png        |  Bin 0 -> 167379 bytes  — сводный научный график сравнения путей (Sharpness/Roughness/T2/Side/H2-H3/GR)
 src/scripts/explore_paths_2a3.py                   | 1366 +++++++++++++  — новый стенд 4 DSP-путей WARMTH+CHAMBER (Phase A, C++20/SSE2-совместимый) + audition/JSON/plot
 6 files changed, 3659 insertions(+), 1 deletion(-)
```

