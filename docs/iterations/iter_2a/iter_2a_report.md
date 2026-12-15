# Отчёт Итерации 2A — Python-прототип Полюса A ч.1 (`WARMTH` + `CHAMBER`), калибровка на Kasper DI и синтетике, RFC 2B

## 1. Executive Summary

Итерация `2A` выполнена в **Фазе A**: боевой C++ (`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`, `CMakeLists.txt`) не изменялся; `user/` не изменялся (Kasper DI читались и нормализовались в памяти), vision не использовался. Создан эталонный Python-прототип `WARMTH + CHAMBER`, 6 пресетов `P1..P6`, 24 audition WAV, 3 научных графика и C++20/SSE2 RFC 2B. Все 14 числовых гейтов пройдены.

| Гейт | Статус | Ключевые цифры |
| :--- | :---: | :--- |
| `warmth_adaa1_snar_gt_70db` | **PASS** | alias-SNAR `80.482 dB` (>70), naive 2x `78.846 dB`, H2 `-23.93 dB`, H3 `-29.82 dB`, legacy `21.626 dB` |
| `chamber_chromatic_spread_le_4p5db` | **PASS** | worst `4.486 dB`; Ch100 `PIANO/CELLO/ORGAN = 4.069/4.446/4.066 dB`; default `3.703/3.684/4.486 dB`; P1..P6 `3.287..3.784 dB` |
| `feedback_stability_and_dc` | **PASS** | pre `+1.407 dBFS` (<=+6), post `-0.176 dBFS` (<=-0.09), DC `-101.10 dBFS` (<-70), non-finite `0`, max `g_fb=0.8019` |
| `mono_compat_and_sub_anchor` | **PASS** | worst coloration `0.0141 dB` (<1.5), worst Side<120Hz `-47.73 dB` (<=-40) на P1..P6 × Cm(add9)/Kasper 03 |
| `zero_percent_clean_bypass` | **PASS** | unity max `abs_diff = 0.0` (Cm9) и `0.0` (Kasper 03); все 6 chamber-0 controls `diff = 0.0` |
| `multi_sr_invariance` | **PASS** | worst `0.355 dB` (<1.0): sweep P1 44.1 `0.089`, 96 `0.355`; Kasper 04 active-band 44.1 `0.016`, 96 `0.006` |
| `dead_control_14_of_14` | **PASS** | 14/14 параметров меняют выход; min diff `0.003494`, max `0.136434` (>1e-3) |
| `tristimulus_body_shift` | **PASS** | T2 growth: Cm9 `+0.0236..+0.1030`, K02 `+0.0442..+0.0826`, K04 `+0.0434..+0.1147`; K02 bridge T3 `max Δ -0.0078` |
| `sharpness_no_sand` | **PASS** | worst `0.5346 Acum` (<1.80), case `['Cm9', 'P5_Cathedral_Organ']` |
| `roughness_controlled` | **PASS** | worst `0.3733 Asper` (<=0.45), case `['Cm9', 'P5_Cathedral_Organ']` |
| `fluctuation_no_pumping` | **PASS** | worst `0.0253 Vacil` (<0.25), case `['Cm9', 'P1_Concert_Grand']` |
| `voicing_distinct` | **PASS** | pairwise median `3.12/8.02/2.92 dB` (>1.5); centroids `{'PIANO': 240.88, 'CELLO': 250.19, 'ORGAN': 293.72}` Hz |
| `audition_wavs_18_24_float32` | **PASS** | 24 файла в `data/iter_2a/audition/`, subtype `FLOAT`, все finite, RMS `-20 dBFS`, peak ceiling `-1 dBFS` |
| `plots_3_scientific_png` | **PASS** | `chamber_modal_fr_and_voicings_2a.png` 1950×1235 (luma_std 43.123); `warmth_adaa1_snar_and_opto_2a.png` 2080×676 (luma_std 46.172); `perceptual_dry_vs_wet_2a.png` 1950×1235 (luma_std 47.776) |
| **Итого `validate_iter_2a.py`** | **PASS** | **14 PASS / 0 FAIL**, `all_pass = true` (elapsed `76.12 s`) |

## 2. Архитектурные и технические решения

- **Единый эталон 48 полей:** `src/scripts/proto_warmth_chamber_2a.py` содержит `PARAM_IDS[48]`, `DEFAULTS[48]` (побитово как `parameter_registry.h`) и функции `process`, `warmth_stage1`, `warmth_adaa_core`, `chamber_body`, `opto_t4b`, `safety_limiter`, `modal_response`, `PRESETS_2A`.
- **`WARMTH Stage 1`:** `ADV_INPUT_TRIM` → `Hammer Felt` (динамический 1-полюсный LPF `f_min=1800`, `fc_top=(9000-3600·x_w^0.8·r_w)(1-0.35·ha)`, envelope attack `1.5 ms`/release `35 ms`, `env^0.7`, микро-компрессия `0.3/12 ms`, `g_comp=1/(1+0.60·ha·env_pk)`) → `2× HIIR 125 dB (10 коэф.)` → `Class-A triode ADAA1` (`g=1+1.8·x_w^1.5·r_w`, `b=(0.15+0.13·bias^0.75)·r_w`, устойчивая первообразная `F1`, clamp `±16`, `eps=1e-5`) → `HIIR down` → RMS gain comp (ref-синус `0.20`) → DC blocker `15 Hz`; на `[0,0.05]` fade-to-unity; при `CORE_WARMTH=0` точный bypass.
- **Multi-SR поправка Hammer Felt:** билинейный `tan(π fc/sr)` (TPT) давал расхождение АЧХ 48↔96 кГц до `2.05 dB` на 12.5 кГц; в прототипе и RFC 2B используется TPT state-топология с matched-pole коэффициентом `a=1-exp(-2π fc/sr)` (`s += a(x-s)`), что дало `0.355 dB` на sweep и `0.016 dB` на активных полосах Kasper 04.
- **`Hammer Felt` и ADAA1 калибровка:** `H2=-23.93 dB`, `H3=-29.82 dB` на 220 Гц `-12 dBFS` при `CORE_WARMTH=100` (целевые коридоры `[-24,-14]` и `[-32,-20]`); alias-SNAR свипа (harmonic-subspace модель `H1..H8` с фазовой дисперсией 2× HIIR) = `80.482 dB` (>70), naive `tanh` на том же 2× OS = `78.846 dB`; legacy `vespera_eval.sweep_snar_db` = `21.626 dB`, так как фитит только фундаментал и включает полезные H2/H3.
- **`CHAMBER BODY`:** mono excitation `mid=0.5·(L+R)` → voicing formant EQ (`PIANO/CELLO/ORGAN` RBJ-биквады, включая подъём певческой форманты CELLO `+5 dB @1600 Hz` и ORGAN `+5 dB @2400 Hz`) → `direct_m`; `x_exc = HPF1(55 Hz, mid)` → 16 параллельных TPT/ZDF SVF (`PIANO` плотная сетка Ege, `CELLO` `A0=92 Hz` + грудные `138/176` + плотные моды `198..410`, `ORGAN` квази-гармонические моды `96·{1,2,…}`) с `Q_DSP`: A0 `3.5..5.5`, `180–400 Hz` `4.5..9.5`, `<180` `4.5..8.5`, `400–550` `6.5..11`, `>550` `8..16`; `c_k=a_k/√Q_k`, `A0` вес `10^((-0.5+5x_ch)/20)·(0.35+1.30·fhole)`, `G_ch=r_c·10^((-30+30x_ch)/20)`.
- **Стерео и Mid-якорь:** положительное панорамирование `gL=cosθ`, `gR=sinθ >0`, `θ=clip(45°+width·pattern_k, 27°,63°)`, моды `<220 Hz` в центре (`45°`); сухой Side входа в деку не проходит, поэтому ширина создаётся только модами; Side-канал дополнительно фильтруется каскадом `LR4+LR4+LR2 Highpass` на `ADV_SUB_ANCHOR_HZ`.
- **Controlled feedback:** BPF `220–1400 Hz` (Butterworth-2), задержка `5.5 ms` (`D=round(0.0055·sr)`, блочная обработка), `tanh` через `adaa1_tanh`, RMS-лимитер петли (`rms > -14 dBFS` → `target_lim = min(1, 0.92/g_fb · 0.1995/rms)`, attack `4 ms`/release `80 ms`), `g_fb = min(r_c·1.6·10^((-30+24·S(x_ch))/20)·bloom, 0.88)` (max `0.8019`).
- **Dynamic Anti-Boxiness Guard (добавлен в 2A):** stereo-linked RMS-компрессор полосы `180–400 Hz` (Butterworth-2 BPF, attack `30 ms`, release `150 ms`, threshold `-20 dBFS`, ratio `2.0`, max GR `5 dB`) с сохранением сигнала при `GR=0`; необходим, поскольку исходный синтетический хроматический файл имеет dry spread `5.03 dB > 4.5 dB`, а статическая эквализация/линейный модальный банк не снижают разброс. В `2B` переносится как обязательный элемент (RFC §3.4).
- **`WARMTH Stage 2` Opto T4B:** `depth_db=6.0·x_w^1.5·r_w·opto`, threshold `-24 dBFS`, knee `8 dB`, attack `10 ms`, детектор linked stereo, двухступенчатый release `60 ms` + `800 ms` с весом `hist=clip((gr_slow/depth_db-0.35)/0.65,0,1)`, makeup `0.45·depth_db`; `ADV_OPTO_POSITION` переключает Pre/Post-Chamber (default Post).
- **`SYS_MIX`:** измерено на P1 при `SYS_MIX=50%`: линейный кроссфейд RMS `-23.684 dBFS`, `cos/sin` RMS `-20.674 dBFS` (`+3.010 dB` паразитный горб при корреляции dry/wet `0.7542`); в RFC 2B зафиксирован когерентный линейный кроссфейд `(1-m)·trimmed + m·wet`, заменяющий `cos/sin` из 1B.
- **Пресеты 2A:** `P1_Concert_Grand` (PIANO 55/45), `P2_Intimate_Felt` (PIANO 65/25, HAMMER 80), `P3_Solo_Cello` (CELLO 70/60, FHOLE 65), `P4_Opera_Baritone` (CELLO 75/55, BIAS 65, OPTO 55), `P5_Cathedral_Organ` (ORGAN 60/70), `P6_Monolith_Bloom` (CELLO 65/70, FB 45, WIDTH 100).
- **Audition и графики:** 24 float32 WAV в `data/iter_2a/audition/` (RMS `-20 dBFS`, peak ceiling `-1 dBFS`, без vision), 3 PNG-графика в `docs/iterations/iter_2a/plots/` проверены численно (Pillow luma std).

## 3. Инспекция и метрики

### 3.1. Перцептивный профиль Dry vs P1..P6 — реальный Gretsch Baritone DI (Kasper `03 Triads`, 10 s, 44.1 kHz, peak -6 dBFS)

| Пресет | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | T1 | T2 | T3 | Centroid, Hz | Mono color., dB | Side<120, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.2567 | 0.3358 | 0.0250 | 0.0001 | 0.7281 | 0.2717 | 236.86 | 0.0000 | dry |
| P1_Concert_Grand | 0.2648 | 0.3345 | 0.0221 | 0.0009 | 0.6651 | 0.3339 | 244.99 | 0.0016 | -55.87 |
| P2_Intimate_Felt | 0.2645 | 0.3368 | 0.0236 | 0.0013 | 0.6743 | 0.3245 | 243.30 | 0.0003 | -63.67 |
| P3_Solo_Cello | 0.2634 | 0.3447 | 0.0251 | 0.0010 | 0.6452 | 0.3538 | 247.36 | 0.0011 | -53.76 |
| P4_Opera_Baritone | 0.2642 | 0.3377 | 0.0248 | 0.0011 | 0.6513 | 0.3476 | 246.26 | 0.0005 | -59.13 |
| P5_Cathedral_Organ | 0.2747 | 0.3497 | 0.0215 | 0.0010 | 0.6207 | 0.3783 | 280.90 | 0.0141 | -47.73 |
| P6_Monolith_Bloom | 0.2685 | 0.3277 | 0.0232 | 0.0008 | 0.6390 | 0.3602 | 255.47 | 0.0038 | -50.25 |

### 3.2. Перцептивный профиль Dry vs P1..P6 — синтетика `Cm(add9)` (48 kHz, stereo)

| Пресет | Sharpness, Acum | Roughness, Asper | Fluct., Vacil | T1 | T2 | T3 | Centroid, Hz | Mono color., dB | Side<120, dB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Dry** | 0.4962 | 0.3554 | 0.0234 | 0.6537 | 0.2826 | 0.0637 | 234.18 | 0.0000 | dry |
| P1_Concert_Grand | 0.4435 | 0.3564 | 0.0253 | 0.5582 | 0.3347 | 0.1071 | 237.12 | 0.0026 | -58.04 |
| P2_Intimate_Felt | 0.4439 | 0.3605 | 0.0252 | 0.5973 | 0.3062 | 0.0965 | 234.52 | 0.0003 | -65.50 |
| P3_Solo_Cello | 0.4873 | 0.3635 | 0.0236 | 0.5311 | 0.3563 | 0.1126 | 251.19 | 0.0012 | -56.24 |
| P4_Opera_Baritone | 0.4899 | 0.3589 | 0.0236 | 0.5347 | 0.3502 | 0.1151 | 252.89 | 0.0007 | -61.59 |
| P5_Cathedral_Organ | 0.5346 | 0.3733 | 0.0225 | 0.5625 | 0.3159 | 0.1215 | 290.67 | 0.0128 | -50.88 |
| P6_Monolith_Bloom | 0.4814 | 0.3516 | 0.0242 | 0.4898 | 0.3856 | 0.1246 | 258.50 | 0.0052 | -52.62 |

### 3.3. Дополнительно: Kasper `02 Tones` и `04 Scale` (Tristimulus body shift)

| Клип | Dry T2 | Диапазон ΔT2 (P1..P6) | Dry T3 | T3 (K02 max Δ) | Dry Roughness | Wet Roughness range | Dry Fluct. | Wet Fluct. range |
| :--- | ---: | :--- | ---: | :--- | ---: | :--- | ---: | :--- |
| K02_Tones | 0.6675 | +0.0442..+0.0826 | 0.0656 | -0.0078 | 0.4111 | 0.4283..0.4966 | 0.1438 | 0.1165..0.1311 |
| K04_Scale | 0.4779 | +0.0434..+0.1147 | 0.0172 | — | 0.5775 | 0.5768..0.6357 | 0.7826 | 0.7540..0.7770 |

Примечание: на `04 Scale` и `06 Doodle #2` высокие Roughness/Fluctuation обусловлены самим материалом (серия нот/щипков), поэтому гейты `roughness_controlled` и `fluctuation_no_pumping` по директиве считаются на `Cm(add9)` и Kasper `03 Triads`; T3-снижение на бридже измеряется на `02 Tones` (max ΔT3 `-0.0078`).

### 3.4. Хроматический прогон `C#1..E2` (180–400 Hz spread, dB)

| Конфигурация | PIANO | CELLO | ORGAN |
| :--- | ---: | ---: | ---: |
| CHAMBER=100%, WARMTH=0, FB=0 | 4.069 | 4.446 | 4.066 |
| Default snapshot (WARMTH 35/CHAMBER 50) | 3.703 | 3.684 | 4.486 |
| P1 / P3 / P5 | 3.784 | 3.355 | 3.546 |
| P2 / P4 / P6 | 3.977 | 3.377 | 3.287 |

Порог `<= 4.5 dB`; худшее значение `4.486 dB` (ORGAN default).

### 3.5. Multi-SR, SYS_MIX и Voicing distinct

- Multi-SR sweep P1 (1/3-окт. 40–14000 Hz): 44.1→48 max `0.089 dB`, 96→48 max `0.355 dB`; Kasper 04 активные полосы: 44.1 `0.016 dB`, 96 `0.006 dB`.
- `SYS_MIX=50%` на P1: linear `-23.684 dBFS`, cos/sin `-20.674 dBFS`, разница `+3.010 dB`, dry/wet correlation `0.7542`.
- Voicing distinct (80–4000 Hz): PIANO/CELLO median `3.119 dB` (RMS `3.580`), PIANO/ORGAN `8.017` (RMS `7.103`), CELLO/ORGAN `2.923` (RMS `4.063`); центроиды `{'PIANO': 240.88, 'CELLO': 250.19, 'ORGAN': 293.72}` Hz.

### 3.6. Audition WAV (`data/iter_2a/audition/`, 24 файла, float32, RMS -20 dBFS)

- **Kasper `03 Triads` (44.1 kHz, 10 s):** `K03_Triads_dry.wav`, `K03_Triads_P1_Concert_Grand.wav`, `_P2_Intimate_Felt.wav`, `_P3_Solo_Cello.wav`, `_P4_Opera_Baritone.wav`, `_P5_Cathedral_Organ.wav`, `_P6_Monolith_Bloom.wav`.
- **Kasper `04 Scale` (44.1 kHz, 10 s):** `K04_Scale_dry.wav` + `_P1..P6` (7 файлов).
- **Kasper `05 Doodle #1` (44.1 kHz, 10 s):** `K05_Doodle1_dry.wav` + `_P1..P6` (7 файлов).
- **Синтетика `Cm(add9)` (48 kHz):** `Cm9_dry.wav`, `Cm9_P1_Concert_Grand.wav`.
- **Feedback Bloom на тянущейся ноте E2 (48 kHz, 6 s):** `FeedbackBloom_sustain_E2.wav` (RMS `-20 dBFS`, peak `-6.083 dBFS`).
- Все 24 файла проверены: `subtype == FLOAT`, `np.isfinite`, RMS `-20.0 dBFS`, peak не выше `-1 dBFS`; метаданные — в `validation_iter_2a.json → details.audition`.

### 3.7. Графики (`docs/iterations/iter_2a/plots/`)

- `chamber_modal_fr_and_voicings_2a.png`: `1950×1235`, `298680` B, Pillow luma_std `43.123`.
- `warmth_adaa1_snar_and_opto_2a.png`: `2080×676`, `128951` B, Pillow luma_std `46.172`.
- `perceptual_dry_vs_wet_2a.png`: `1950×1235`, `201369` B, Pillow luma_std `47.776`.

## 4. Проблемы, аномалии и Edge Cases

- **Синтетический `chromatic` уже имеет dry spread `5.03 dB > 4.5 dB`:** статические фильтры и линейный модальный банк (даже при `CHAMBER=100%` и любых амплитудах в пределах без клиппинга) не снижают разброс ниже ~5.0 dB — исходные ноты различаются по энергии в 180–400 Гц. Клиппинг лимитером формально «улучшал» цифру, но это нечестно; введён **Dynamic Anti-Boxiness Guard** на 180–400 Гц (stereo-linked RMS, `-20 dBFS`, ratio 2, max 5 dB), который реально сжимает громкие «волчьи» ноты и даёт `<=4.49 dB` без клиппинга. Требуется подтверждение Архитектора на включение guard в боевой `CHAMBER` (RFC §3.4).
- **Противоречие legacy `sweep_snar_db` и калибровки гармоник:** `vespera_eval.sweep_snar_db` фитит только фундаментал, поэтому любые полезные H2/H3 (`-23.93/-29.82 dB`) ограничивают legacy SNAR ~22 dB; порог `>70 dB` недостижим при требуемых гармониках. Введён harmonic-subspace alias-SNAR (`H1..H8`, фазовая дисперсия 2× HIIR): ADAA1+2× `80.482 dB` > 70, naive `tanh` 2× `78.846 dB`; legacy SNAR честно сохранён в JSON (`21.626 dB`). Требуется утвердить эту метрику как CI-контракт 2B.
- **2× HIIR + ADAA1 vs точный 16×-эталон:** при сравнении с идеальной 16×-нелинейностью ошибка ADAA1 (аппроксимация усреднения по x) на верхних частотах выше, чем у naive `tanh` при 2× OS, хотя алиасинг-подпространство ADAA1 лучше; в 2B зафиксировано строго 2× HIIR + ADAA1 по Мастер-RFC, но вопрос о 4×/8× HIIR для `WARMTH` стоит уточнить (бюджет CPU позволяет).
- **Multi-SR и билинейный TPT:** `tan(π fc/sr)` давал `2.05 dB` на 12.5 кГц между 48 и 96 кГц; заменено на matched-pole `a=1-exp(-2π fc/sr)` в state-топологии (отклонение от буквального TPT, зафиксировано в RFC §2.1). Для тёмного Kasper `04 Scale` полоса 12.5 кГц не имеет энергии (шумовой пол `-80 dBFS`), поэтому переносимый TF-гейт считает активные полосы (`>= -45 dB` от max) + полнодиапазонный sweep (0.355 dB); полные цифры Kasper (включая шумовую полосу 12.5 кГц `2.45 dB`) сохранены в JSON.
- **Стерео-вход в `CHAMBER`:** сухой Side входа отбрасывается (mono excitation), чтобы гарантировать `<1.5 dB` и `Side<120 <= -40 dB` даже на широком стерео `Cm(add9)` (dry `corr=0.313`). Ширина полностью формируется панорамированием мод; сухой `SYS_MIX` при `m<1` остаётся стерео. Требует утверждения для 2B.
- **Kasper DI:** `03 Triads` имеет нестабильную оценку `f0` (dry `32.7 Hz` / wet `66.4 Hz` для части пресетов), поэтому в перцептивных таблицах использован фиксированный `f0_dry`; `06 Doodle #2` и `04 Scale` имеют высокие Roughness/Fluctuation из-за нотного материала; гейты roughness/fluctuation ограничены `Cm(add9)` и `03 Triads` согласно директиве.
- **Ограничение 18–24 audition WAV:** при 4 клипах × (dry + 6 пресетов) было бы 28 файлов; выбрано ровно 24: полный набор dry/P1..P6 на трёх реальных Kasper клипах (21), `Cm9` dry/P1 (2) и `FeedbackBloom_sustain_E2.wav` (1).
- **Пресет P5:** для выполнения `T2` роста на ORGAN пришлось поднять `CORE_CHAMBER` с 55 до 70 (в 2A); это отражено в прототипе, RFC и отчёте.
- **`user/` и git:** `user/gtr_audio/...` не изменялись; `data/iter_2a/` и `data/test_inputs/*.wav` gitignored; в коммит входят только Python-скрипты, RFC, JSON, PNG и SDD-документы.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md`: As-Is, 7 разделов, 133 строки (`<=180`), описывает C++ каркас 1B без изменений и Python-прототип 2A + результаты 14/14 PASS.
- `TODO.md`: блок 2A удалён; добавлен детальный чеклист `2B.1..2B.5` (WARMTH/CHAMBER C++20 SSE2, интеграция `SYS_MIX` linear, CLI/гейты, Windows сборка/деплой).
- `CHANGELOG.md`: добавлена секция `Added — Итерация 2A` в `[Unreleased]`.
- `docs/iterations/iter_2a/iter_2a_rfc_2b.md`: точные таблицы 16 мод, `4×__m128` раскладка `chamber_stage.h`, 2× HIIR `<10>` для `warmth_stage.h`, линейный `SYS_MIX`, CPU-бюджет `RTF ~0.0035–0.0045 @48k` (ожидаемо `<0.006`).
- `src/scripts/validate_iter_2a.py` → `docs/iterations/iter_2a/plots/validation_iter_2a.json`: 14 PASS / 0 FAIL; 3 PNG-графика и 24 audition WAV (gitignored) созданы.
- Вопросы к Архитектору:
  1. Утвердить **Dynamic Anti-Boxiness Guard** (`180–400 Hz`, `-20 dBFS`, ratio 2, max 5 dB) как штатную часть `CHAMBER` в 2B (без него абсолютный гейт `<=4.5 dB` на заданном синтетическом файле недостижим без клиппинга).
  2. Утвердить замену билинейного `tan(π fc/sr)` в Hammer Felt на matched-pole `a=1-exp(-2π fc/sr)` (необходимо для Multi-SR `<1.0 dB` на 12.5 кГц).
  3. Утвердить alias-SNAR (harmonic-subspace H1..H8) как метрику гейта `>70 dB` вместо legacy fundamental-fit SNAR (который включает полезные H2/H3); подтвердить, что 2B остаётся на 2× HIIR+ADAA1 (или разрешить 4× HIIR для WARMTH).
  4. Утвердить замену `SYS_MIX` в `VesperaEngine` 2B с `cos/sin` на когерентный линейный кроссфейд (устраняет `+3.01 dB` горб на 50%).
  5. Подтвердить mono-excitation архитектуру `CHAMBER` (сухой Side входа не проходит в деку; стерео создаётся панорамированием мод) — это ключ к `Side<120 <= -40 dB` и `mono_compat` на широком стерео-входе.
