# Отчёт Итерации 3A — Прототип `STRINGS` (24 волновода) + `ML Harmony Brain` (`VesperaHarmNet`, чистый корпус, OOD Odin II, RFC 3B)

## 1. Executive Summary

Итерация `3A` (Фаза A, только Python и `docs/iterations/iter_3a/`) реализует и численно валидирует:
- **`ML Harmony Brain`:** дециматор + 48-комплексный VQT (`C2..B5`, `B_k=f_k/16.82+14 Hz`) + 50 признаков @100 Hz; `VesperaHarmNet` (ровно **9 222** `float32` параметра, header-весов **< 60 KB**, base64 float32, декодирование в `prepare()`); 24-состояние Temperley HMM + tonal-fit/энтропийный гейт + `RAW/ADAPT/LOCK` + scale bias; детектор смены аккорда; прототип damper-огибающей.
- **Чистый обучающий корпус:** 50 000 прогрессий (45 000 train / 5 000 val) только из royalty-free `BassVI_Pastabass_Karoryfer` (`spaghetti`/`linguine`/`fetuccine`, ноты из `.sfz`) и физико-моделируемой синтетики (C#1..E6, HPF 70–120 Hz, bridge-comb, micro-detune, мягкая сатурация). **`Odin2_DP_notes_036-100/` в обучении не использовался — строго held-out OOD-бенчмарк.**
- **`STRINGS`:** 24 цифровых волновода `C2..B3`, калиброванный 1st-order Thiran allpass (`δ∈[0.25,1.25]`), loss LPF, DC-block 18 Hz, dispersion allpass, loop soft-clip, микрорасстройка октавных пар, асимметричная точка съёма, `L2`-нормировка весов + регистровая маска Барка (`−14.895 dB`), `Piano/Cello/Drone`, `ADV_STR_CHAMBER_SEND`, строгий `CORE_STRINGS=0` no-op.
- **RFC 3B:** `docs/iterations/iter_3a/iter_3a_rfc_3b.md` (SSE2-раскладка `12× __m128` VQT / `6× __m128` волноводы, `alignas(64) HarmonyTelemetry`, бюджет CPU и обязательные доработки 2B: Warmth CPU `<=0.003 RTF`, смягчение pre-drive >50%, Hibernation по входу и выходу + запрет в `LOCK`/Freeze).
- Боевой C++ (`src/dsp`, `src/processor`, `src/ui`, `src/cli`, `CMakeLists.txt`) **не изменялся**; `user/` read-only; vision и субагенты не использовались; `48` APVTS ID не менялись.

**Генерация корпуса** (`train_harmnet_3a.py --n-train 45000 --n-val 5000 --workers 5 --force-regen`): 50 000 прогрессий, `6 127 695` кадров признаков (`1225.5 MB`), `209.6 s` (вместе с сохранением `211.6 s`); затем **фактический stdout обучения** (`.venv/bin/python src/scripts/train_harmnet_3a.py --train-only --epochs 12 --batch-size 256`):

```text
torch 2.14.1+cpu, threads 3
[train] dataset: 50000 progressions (45000 train / 5000 val), frames train=5512704, val=614991
[train] HarmNetTorch params = 9222
/home/maxim/projects/sandbox/vst_vespera/src/scripts/train_harmnet_3a.py:690: UserWarning: Converting a tensor with requires_grad=True to a scalar may lead to unexpected behavior.
Consider using tensor.detach() first. (Triggered internally at /__w/pytorch/pytorch/torch/csrc/autograd/generated/python_variable_methods.cpp:820.)
  run_loss += float(loss)
[train] ep 01/12 loss 0.8356 val chromaF1 0.521 chgF1 0.025 voxF1 0.967 score 0.4391 (56.6s)
[train] ep 02/12 loss 0.6609 val chromaF1 0.658 chgF1 0.055 voxF1 0.967 score 0.5232 (102.2s)
[train] ep 03/12 loss 0.5593 val chromaF1 0.735 chgF1 0.000 voxF1 0.968 score 0.5492 (151.3s)
[train] ep 04/12 loss 0.4599 val chromaF1 0.781 chgF1 0.000 voxF1 0.968 score 0.5749 (191.3s)
[train] ep 05/12 loss 0.6654 val chromaF1 0.780 chgF1 0.336 voxF1 0.970 score 0.6755 (226.9s)
[train] ep 06/12 loss 0.6144 val chromaF1 0.788 chgF1 0.330 voxF1 0.969 score 0.6777 (257.9s)
[train] ep 07/12 loss 0.5638 val chromaF1 0.799 chgF1 0.358 voxF1 0.968 score 0.6918 (294.2s)
[train] ep 08/12 loss 0.5416 val chromaF1 0.804 chgF1 0.410 voxF1 0.969 score 0.7109 (326.8s)
[train] ep 09/12 loss 0.5284 val chromaF1 0.808 chgF1 0.451 voxF1 0.969 score 0.7253 (359.1s)
[train] ep 10/12 loss 0.5213 val chromaF1 0.811 chgF1 0.435 voxF1 0.969 score 0.7216 (391.4s)
[train] ep 11/12 loss 0.5155 val chromaF1 0.811 chgF1 0.424 voxF1 0.969 score 0.7187 (421.2s)
[train] ep 12/12 loss 0.5132 val chromaF1 0.812 chgF1 0.421 voxF1 0.969 score 0.7186 (450.3s)
[train] best val: chromaF1 0.8108 (thr 0.56, @0.5 0.8083) chgF1 0.5954 (thr 0.86) voxF1 0.9692
[train] exported /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_3a/vespera_harmnet_weights_3a.h (50769 bytes < 60KB=True), npz /home/maxim/projects/sandbox/vst_vespera/data/iter_3a/vespera_harmnet_weights_3a.npz
[train] numpy vs torch parity max_abs_diff = 3.815e-06
{
  "num_params": 9222,
  "header_path": "docs/iterations/iter_3a/vespera_harmnet_weights_3a.h",
  "header_bytes": 50769,
  "header_under_60kb": true,
  "npz_path": "data/iter_3a/vespera_harmnet_weights_3a.npz",
  "n_train": 45000,
  "n_val": 5000,
  "epochs": 12,
  "elapsed_s": 465.8,
  "val_metrics": {
    "chroma_f1": 0.8108005493462433,
    "chg_f1": 0.5954484869427852,
    "voicing_f1": 0.9691716704080575,
    "chg_precision": 0.6041875375676217,
    "chg_recall": 0.5869586374695863,
    "best_chg_threshold": 0.86,
    "best_chroma_threshold": 0.56,
    "chroma_f1_at_0p5": 0.8083449073769045
  },
  "val_chord_change_threshold": 0.86,
  "val_chroma_eval_threshold": 0.56,
  "clean_corpus": "BassVI_Pastabass_Karoryfer + synthetic physical model; Odin II held-out OOD only",
  "numpy_torch_parity_max_abs_diff": 3.814697265625e-06
}
```

**Фактический stdout валидатора** (`.venv/bin/python src/scripts/validate_iter_3a.py`):

```text
[gate] harmnet_weights_le_60kb: PASS
[gate] harmnet_numpy_vs_torch_parity: PASS
[gate] ml_baritone_E1_nofund_chroma: PASS 1.0
[gate] ml_chord_change_latency_le_25ms: PASS 20.0
[gate] ml_entropy_guard_cluster: PASS 40.0
[gate] ml_ood_odin2_guitar_generalization: PASS chromaF1=0.5778 chgF1=1.0 lat_max=20.0
[gate] strings_bark_mask_ge_12db: PASS -14.895
[gate] strings_lock_stability_and_dc: PASS peak=2.9225 dc=-85.775
[gate] strings_zero_bypass_and_dead_control_14: PASS active=16/16
[gate] ml_smart_damper_ge_20db_180ms: PASS extra180=69.67dB click_ratio=0.324
[diag] G1_20_rach: top key C# minor w_key_mean=0.2942 triggers=2
[diag] G1_13_chords: top key C# minor w_key_mean=0.5077 triggers=8
[diag] G2_tsvetok_melody: top key D minor w_key_mean=0.549 triggers=58
[gate] audition_wavs_12_15_float32_rms18_peak: PASS
{
  "out": "docs/iterations/iter_3a/plots/validation_iter_3a.json",
  "summary": {
    "passed": 11,
    "failed": 0,
    "total": 11,
    "all_pass": true
  },
  "gates": {
    "harmnet_weights_le_60kb": "PASS",
    "harmnet_numpy_vs_torch_parity": "PASS",
    "ml_baritone_E1_nofund_chroma": "PASS",
    "ml_chord_change_latency_le_25ms": "PASS",
    "ml_entropy_guard_cluster": "PASS",
    "ml_ood_odin2_guitar_generalization": "PASS",
    "strings_bark_mask_ge_12db": "PASS",
    "strings_lock_stability_and_dc": "PASS",
    "strings_zero_bypass_and_dead_control_14": "PASS",
    "ml_smart_damper_ge_20db_180ms": "PASS",
    "audition_wavs_12_15_float32_rms18_peak": "PASS"
  },
  "elapsed_s": 29.94
}
```

**Итог валидации:** **11 PASS / 0 FAIL** (`total=11`, `all_pass=true`), время прогона `29.94` с.

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `harmnet_weights_le_60kb` | **PASS** | `50769 B` (< 61440), params `9222`, raw `36888 B`, sha256 `a4b4859381eefa24…` |
| `harmnet_numpy_vs_torch_parity` | **PASS** | max |Δ| `3.81e-06` (< 1e-4), shape `[4, 96, 50]` |
| `ml_ood_odin2_guitar_generalization` | **PASS** | Odin II held-out: Chroma F1 `0.5778` (raw) / `0.6839` (g_str), Chord-Change F1 `1.0`, latency mean/max `20.0/20.0 ms` |
| `ml_baritone_E1_nofund_chroma` | **PASS** | E top-1 share raw `1.0`, g_str `1.0`, frames `390` |
| `ml_chord_change_latency_le_25ms` | **PASS** | latency `20.0 ms` (<=25), θ=`0.86` |
| `ml_entropy_guard_cluster` | **PASS** | tonal w_key mean `0.9377`, cluster drop `<0.15` за `40.0 ms` (<100), late `0.0` |
| `strings_bark_mask_ge_12db` | **PASS** | worst forbidden `-14.895 dB` (<=-12), allowed `[0.0, 0.0, 0.0, 0.0]`, upper max `0.0 dB` |
| `strings_lock_stability_and_dc` | **PASS** | LOCK/Drone: peak pre-limiter `2.9225 dBFS` (<=+6), DC `-85.775 dBFS` (<-70), non-finite `0` |
| `strings_zero_bypass_and_dead_control_14` | **PASS** | CORE_STRINGS=0 -> `0.0`; active `16/16`, min diff `0.001293` |
| `ml_smart_damper_ge_20db_180ms` | **PASS** | extra damping `69.67 dB` / 180 ms (>=20), click ratio `0.324` (<=2.5), non-finite `0`, latency `20.0 ms` |
| `audition_wavs_12_15_float32_rms18_peak` | **PASS** | файлов `15`, all_valid `True`, RMS min `-18.0`, peak max `-1.096` |

## 2. Архитектурные и технические решения

- **Юридическая чистота и OOD.** Обучающий корпус: `BassVI_Pastabass_Karoryfer` (парсинг `.sfz`: `pitch_keycenter`, velocity `vl2`, rr1; 3 тембра × ноты C#2..C#6, ресемплинг в памяти) + 4 синтетических тембра аддитивного баритона/электрогитары (`C#1..F#6`, ослабленная фундаментальная HPF 70–120 Hz, гребёнка бриджевого датчика `|sin(π h β)|`, мягкая сатурация). 50 000 прогрессий (2–4 аккорда, типы `min/maj/add9/m9/sus2/maj7/power5/octave/cluster`, паузы, микрорасстройка, шум, LPF-аугментации); разметка @100 Hz: `Chroma[12]`, `Chord-Change` (первые 30 ms после смены, кроме первого аккорда), `Voicing`. Odin II и `my_di` в обучении не участвуют.
- **Фронтенд.** 4-полюсный Butterworth LPF (fc 2.2 kHz) + децимация `D=max(1,round(sr/6000))` (48 kHz→6000, 44.1 kHz→6300); 48 комплексных резонаторов `C2..B5` (`B_k=f_k/16.82+14 Hz`); признаки `u_k=ln(1+10|z_k|)` (48) + `flux` (положительный дифф |z|) + `rms` = 50 @100 Hz; фиксированный масштаб входа `u*8.0` (контракт NumPy/PyTorch/C++).
- **`VesperaHarmNet` (9 222 параметра).** `Pitch-Conv1D (1,48)->(12,48) k=13` (168) → `Octave-Folded Projection 4 октавы→16 каналов на pc` (784) → `Pitch-Circular Conv1D (16,12)->(8,12) k=5 cyclic` (648) → `Dense 98->32 ReLU` (3 168) → `Causal Tiny GRU 32->24` (4 104: один общий bias как 33-й константный вход `nn.GRU(bias=False)`, порядок гейтов `[r,z,n]`) → `Head 24->14` (350): `12 Chroma + 1 Chord-Change + 1 Voicing`. Активации conv/oct/cir — LeakyReLU(0.1). Веса экспортированы base64-float32 в `docs/iterations/iter_3a/vespera_harmnet_weights_3a.h` (`~50.7 KB < 60 KB`) и `.npz` в `data/iter_3a/` (gitignored); NumPy-инференс читает непосредственно header и совпадает с PyTorch до `~4e-6` (точный max |Δ| `3.81e-6`).
- **Curriculum обучения (открытие 3A).** При одновременном обучении Chroma + Chord-Change с нуля сильный rare-event вес `p_chg` подавлял формирование питч-фильтров (Chroma F1 оставался на уровне константы). Введены две фазы: (1) `Chroma BCE (pos_weight=2) + 0.03*Voicing` (35% шагов); (2) `Chroma + 0.5*Chord-Change (pos_weight=12) + 0.1*Voicing`. Это дало устойчивое обучение всех трёх голов; пороги `Chroma` и `p_chg` калибруются на чистой валидации и записываются в метаданные header.
- **Temperley HMM + энтропийный гейт.** 24 состояния (12 major + 12 minor Temperley-профилей, центр/L2); переходная матрица `p_mod=0.002/кадр` (диагональ 1-p_mod, квинта/параллель/относительная/параллельный мажор-минор по `0.5*p_mod/4`, остаток равномерно); забывание `γ=exp(-Δt/τ_key)`; likelihood `ℓ=1.6*(corr-0.35)+0.35*(mask_score-1)` с температурой `LIKELIHOOD_GAIN=0.35`; tonal-fit/polyphony гейт: `frac_active=mean(c_hat>0.25)`, EMA (`α=0.35`, τ≈25 ms) → `flat_fit=clip((0.58-flat_state)/0.10,0,1)`, `fit=clip(max_corr/0.45,0,1)*flat_fit`, `P←fit*P+(1-fit)/24`; `H_t=-ΣP lnP/ln24`, `w_ent=1-guard*(1-clip((0.65-H)/0.40))`, `w_inst=σ(6(max_corr-0.25))*flat_fit`, `w_key=w_ent*w_inst`; `g_str=(1-η w_key)c_hat + η w_key clip(ΣP_k π_k,0,1)`. `ADV_ML_SCALE_BIAS`: `Auto (ML)/Chromatic/Major-Minor/Dark Modal`. `RAW` — только `c_hat`; `LOCK` — заморозка слепка (первые 4 кадра при отсутствии сохранённого). Chord-change: `p_chg>θ_chg && v_t>0.35` (`θ_chg=clip(1.04-0.30*sens/100,0.50,0.99)`; при 60% = 0.86), рефрактер 180 ms, damper-огибающая attack 15 ms / hold `ADV_ML_DAMPER_HOLD_MS` / release 100 ms.
- **`STRINGS` (24 волновода).** Строй `C2..B3`; калибровка `N_int + D_filters(δ)=sr/f_i` по фазовой задержке всех фильтров петли (учитывает отрицательную фазовую задержку DC-block: без компенсации C2 уходил на +68 центов; после калибровки `|Δ|<=0.25 cent`); 1st-order Thiran (`δ∈[0.25,1.25]`), loss LPF (`ADV_STR_BRIGHTNESS`), DC-block 18 Hz, dispersion allpass (`a_d=0.35*ADV_STR_INHARMONICITY`), `tanh(κx)/κ` при `κ=0.25`, `g_decay=10^(-3/(T60 f))`, детерминированная микрорасстройка октавных пар (`ADV_STR_DETUNE`), pickup tap `p_i∈[0.18,0.37]`. Вход: HPF85+LPF4.2k+transient tame; веса из `g_str` с `ADV_STR_OCTAVE_SPAN` (`Low/Balanced/Upper`), Bark-маска `0.18` (`−14.895 dB`) на `C2..G2` для интервалов `{1,2,3,4,10,11}`, L2-нормировка и taper `CORE_STRINGS x^1.8`. Режимы: `Piano` (0 ms, T60 3.5→1.2 s по частоте), `Cello` (bloom 45–110 ms от `ADV_STR_SWELL_MS`, мягкое вибрато LFO 0.22 Hz ±4 cent в прототипе), `Drone` (в LOCK — петлевой RMS-AGC `clip(g0*(E_t/E_rms)^0.05, 0.990, 0.9998)`); выход делится `ADV_STR_CHAMBER_SEND` на `direct` и `to_chamber`.
- **Аудио-контур 3A.** 15 audition WAV (3 трека × 5): `00_DRY`, `01_STRINGS_SOLO_Piano`, `02_STRINGS_SOLO_Cello`, `03_FULL_PoleA_Piano_ADAPT` (боевой `2B` через `vespera_cli --preset P1` + прототип `STRINGS` + send в `CHAMBER` через `vespera_cli CORE_WARMTH=0`), `04_FULL_PoleA_Cello_ADAPT` (G1_20/P3, G2_tsvetok/P3) или `04_FULL_PoleA_Drone_LOCK` (G1_13/P1). Все файлы 48 kHz float32 stereo, RMS −18.0 dBFS, peak ≤ −1.0 dBFS (мягкий итеративный tanh-потолок при необходимости).
- **Python-стек:** `.venv` дополнен `torch 2.14.1+cpu` (обучение) и `numba 0.68.1` (JIT-ядро волноводов прототипа) без изменения `numpy 2.0.2`; `scipy 1.14.1`, `soundfile 0.13.1`, `matplotlib 3.9.4`.

## 3. Инспекция и метрики

### 3.1. Обучение `VesperaHarmNet`

- Корпус: **45000** train + **5000** val прогрессий (50 000 всего); эпох `12`, время обучения `465.8` с; параметров `9222`; header `50769` B (`under_60kb=True`); NumPy↔PyTorch parity `3.814697265625e-06`.
- Валидация (чистый корпус): Chroma F1 `0.8108` (калибр. порог `0.56`; при 0.5 `0.8083`), Chord-Change F1 `0.5954` (порог `0.86`, P `0.604` / R `0.587`), Voicing F1 `0.9692`.

Кривая обучения (последние эпохи):

| Эпоха | Loss | Chroma BCE | Chg BCE | Vox BCE | Val Chroma F1 | Val Chg F1 | Val Vox F1 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7 | 0.5638 | 0.3993 | 0.3181 | 0.0547 | 0.7986 | 0.3578 | 0.9684 |
| 8 | 0.5416 | 0.3892 | 0.2939 | 0.0537 | 0.8045 | 0.4105 | 0.9688 |
| 9 | 0.5284 | 0.3814 | 0.2832 | 0.0538 | 0.8083 | 0.4510 | 0.9692 |
| 10 | 0.5213 | 0.3774 | 0.2771 | 0.0534 | 0.8106 | 0.4347 | 0.9693 |
| 11 | 0.5155 | 0.3738 | 0.2729 | 0.0529 | 0.8111 | 0.4239 | 0.9693 |
| 12 | 0.5132 | 0.3724 | 0.2710 | 0.0528 | 0.8124 | 0.4213 | 0.9693 |

### 3.2. Слепой OOD-бенчмарк Odin II (не участвовал в обучении)

**Аудит реальной `f0` (FFT/гармоническое суммирование, 0.55 с после атаки):**

| Файл | SR | Измеренная `f0`, Гц | MIDI в имени | Реальный MIDI (−12) | Ожидаемая частота, Гц | Вывод |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `036_C2_DP1.wav` | 48000 | 32.5 | 36 | 24 | 32.7 | OK (octave offset 12) |
| `048_C3_DP1.wav` | 44100 | 65.5 | 48 | 36 | 65.41 | OK (octave offset 12) |
| `060_C4_DP1.wav` | 44100 | 131.0 | 60 | 48 | 130.81 | OK (octave offset 12) |

Имена файлов Odin II на октаву выше реального звучания (036_C2 = 32.5 Гц/C1, 048_C3 = 65.5 Гц/C2); OOD-метки построены по `actual_midi = file_index − 12`. 44.1→48 кГц выполнено в памяти (`resample_poly`); 24 полифонических аккорда (включая кластеры и `add9/m9/maj7/sus2/power5/octave`) + 12 переходов; нормализация peak 0.5.

- **OOD Chroma F1:** raw `c_hat` `0.5778` (порог `0.56`), `g_str` `0.6839`; активных кадров по `v_t>0.35`.
- **OOD Chord-Change F1:** event-level `1.0` (P `1.0` / R `1.0`, TP/FP/FN `[12, 0, 0]`, допуск ±50 ms, рефрактер 180 ms, θ=`0.860`); frame-level F1 `0.4444` (P `1.0` / R `0.2857`, узкий импульс 20–30 ms); **latency** mean `20.0` ms / max `20.0` ms, детектировано `12/12` переходов.

| Тип OOD-элемента | Chroma F1 | Latency, ms | Активных кадров |
| :--- | ---: | ---: | ---: |
| single `min` | 0.5885 | — | 85 |
| single `maj` | 0.6386 | — | 85 |
| single `add9` | 0.5107 | — | 85 |
| single `m9` | 0.5545 | — | 85 |
| single `sus2` | 0.7294 | — | 85 |
| single `maj7` | 0.6588 | — | 85 |
| single `power5` | 0.9019 | — | 85 |
| single `octave` | 0.7123 | — | 85 |
| single `cluster` | 0.0656 | — | 61 |
| single `min` | 0.7673 | — | 85 |
| single `maj` | 0.5161 | — | 85 |
| single `add9` | 0.6324 | — | 85 |
| transition `min->maj7` | 0.629 | 20.0 | 171 |
| transition `add9->cluster` | 0.3535 | 20.0 | 149 |
| transition `sus2->add9` | 0.6733 | 20.0 | 175 |
| transition `power5->maj7` | 0.7384 | 20.0 | 175 |
| transition `cluster->cluster` | 0.0484 | 20.0 | 135 |
| transition `maj->add9` | 0.5106 | 20.0 | 162 |
| transition `m9->maj7` | 0.5471 | 20.0 | 173 |
| transition `maj7->add9` | 0.5501 | 20.0 | 175 |
| transition `octave->maj7` | 0.6537 | 20.0 | 175 |
| transition `min->cluster` | 0.3921 | 20.0 | 150 |
| transition `add9->add9` | 0.5926 | 20.0 | 160 |
| transition `sus2->maj7` | 0.6602 | 20.0 | 174 |

### 3.3. ML-гейты на синтетических пробах

- `ml_baritone_E1_nofund_chroma`: E top-1 raw `1.0` / g_str `1.0` (`frames=390`), mean chroma E `0.9523` vs B `0.7249`, гистограмма top-1 по 12 pc `[0, 0, 0, 0, 390, 0, 0, 0, 0, 0, 0, 0]`.
- `ml_chord_change_latency_le_25ms`: boundary 2.5 s, latency `20.0 ms`, θ_chg=`0.86`, ложных триггеров до границы `1`, триггеры `[0.29, 2.52]`.
- `ml_entropy_guard_cluster`: Em-префикс `w_key` mean `0.9377` (max `0.9786`), кластер (2.0 s) → `w_key<0.15` за `40.0 ms`, `H` tonal `0.0478` → cluster `0.9999`, `w_key` cluster first 200 ms `0.1505`, late `0.0`.

### 3.4. `STRINGS`: гейты и dead-control

- **Bark-маска:** худший запрещённый интервал в `C2..G2` `-14.895 dB` (гейт ≤ −12 dB), разрешённые low `[0.0, 0.0, 0.0, 0.0]`, верх `G#2..B3` max |gain| `0.0 dB`; проверены все 12 корней.
- **LOCK/Drone устойчивость:** вход `0 dBFS` импульс + 10 s белого шума (0 dBFS peak), `CORE_STRINGS=100`, `ADV_STR_DECAY=8`, `BRIGHTNESS=8000`, `INHARM=100%`, `DETUNE=10 ct`: non-finite `0`, peak pre-limiter `2.9225 dBFS` (≤ +6), DC `-85.775 dBFS` (< −70), время рендера `0.598` с.
- **Zero-bypass:** `CORE_STRINGS=0` → `max|out| = 0.0` (строго 0.0).
- **Dead-control:** активно `16/16` контролов (14 ADV + `CORE_STRINGS` + `CORE_HARMONY`), min diff `0.001293`.

| Параметр | max|Δ| (probe) | Активен >1e-3 |
| :--- | ---: | :---: |
| `CORE_STRINGS` | 0.669413 | PASS |
| `CORE_HARMONY` | 0.601314 | PASS |
| `ADV_STR_MODE` | 0.482201 | PASS |
| `ADV_STR_DECAY` | 0.306988 | PASS |
| `ADV_STR_BRIGHTNESS` | 0.230878 | PASS |
| `ADV_STR_INHARMONICITY` | 0.019806 | PASS |
| `ADV_STR_DETUNE` | 0.472714 | PASS |
| `ADV_STR_CHAMBER_SEND` | 0.095847 | PASS |
| `ADV_STR_SWELL_MS` | 0.042822 | PASS |
| `ADV_STR_OCTAVE_SPAN` | 0.256071 | PASS |
| `ADV_ML_ADAPT_SPEED` | 0.001293 | PASS |
| `ADV_ML_ADAPT_DEPTH` | 0.072814 | PASS |
| `ADV_ML_ENTROPY_GUARD` | 0.071416 | PASS |
| `ADV_ML_CHORD_SENS` | 0.526404 | PASS |
| `ADV_ML_DAMPER_HOLD_MS` | 0.312426 | PASS |
| `ADV_ML_SCALE_BIAS` | 0.022908 | PASS |

- **Smart Piano Damper (изолированный хвост Em, тишина после 2.5 s):** extra damping `69.67 dB` за 180 ms (гейт ≥20), click ratio `0.324` (≤2.5), latency `20.0 ms`, `non_finite=0`.
  Полные поля: `{"trigger_time_s": 2.52, "latency_ms": 20.0, "damped_decay_180ms_db": -74.1, "undamped_decay_180ms_db": -4.43, "extra_damping_180ms_db": 69.67, "max_sample_jump_trigger_window": 0.0151, "max_sample_jump_before_trigger": 0.04656, "click_ratio_vs_before": 0.324, "non_finite": 0}`

### 3.5. Прототип CPU-замеры (Python/NumPy/Numba; ориентир для RFC 3B)

```json
{
  "audio_seconds": 8.0,
  "frontend_extract_s": 0.0695,
  "frontend_rtf": 0.0087,
  "harmnet_forward_s": 0.082,
  "harmnet_rtf": 0.0102,
  "brain_total_rtf": 0.0302,
  "strings_render_rtf_numba": {
    "Piano": 0.038,
    "Cello": 0.0538,
    "Drone": 0.046
  },
  "note": "Python/NumPy/Numba prototype walls; C++ SSE2 budgets in RFC 3B"
}
```

### 3.6. Диагностика на реальных `my_di/`

| Трек | Топ-1 ключ (mean posterior) | Стабильность ключа | `H` mean | `w_key` mean/median | Триггеры | Топ pitch classes raw |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `G1_20_rach` | C# minor (0.0922) | 0.1305 | 0.8631 | 0.2942/0.2128 | 2 | C#(0.33), E(0.30), F(0.29), F#(0.28) |
| `G1_13_chords` | C# minor (0.1794) | 0.1932 | 0.6125 | 0.5077/0.3041 | 8 | C#(0.37), G#(0.31), F#(0.28), E(0.27) |
| `G2_tsvetok_melody` | D minor (0.2163) | 0.5052 | 0.5553 | 0.549/0.5777 | 58 | D(0.41), G(0.37), A(0.33), C(0.24) |

Перцептивные метрики (12 s excerpt, dry vs solo strings vs full Pole A):

| Трек / вариант | RMS dBFS | Peak dBFS | Sharpness Acum | Roughness Asper | Centroid Hz | Side/Mid dB | T1 / T2 / T3 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `G1_20_rach` / `dry` | -18.0 | -3.485 | 0.5048 | 0.5029 | 378.54 | -110.96 | 0.267 / 0.4799 / 0.2531 |
| `G1_20_rach` / `strings_solo_piano` | -18.061 | -4.295 | 0.3867 | 0.8432 | 254.39 | -18.52 | 0.0004 / 0.6091 / 0.3905 |
| `G1_20_rach` / `full_piano_adapt` | -18.116 | -3.972 | 0.4072 | 0.7666 | 261.62 | -15.66 | 0.2842 / 0.567 / 0.1488 |
| `G1_20_rach` / `full_04` | -18.09 | -4.358 | 0.4199 | 0.6272 | 251.35 | -16.81 | 0.3724 / 0.483 / 0.1446 |
| `G1_13_chords` / `dry` | -18.0 | -2.17 | 0.5049 | 0.4084 | 418.82 | -116.74 | 0.4145 / 0.5388 / 0.0467 |
| `G1_13_chords` / `strings_solo_piano` | -18.059 | -2.414 | 0.3712 | 0.3503 | 250.91 | -18.6 | 0.001 / 0.1323 / 0.8667 |
| `G1_13_chords` / `full_piano_adapt` | -18.117 | -1.639 | 0.4049 | 0.373 | 264.93 | -15.63 | 0.2291 / 0.7372 / 0.0337 |
| `G1_13_chords` / `full_04` | -18.118 | -2.387 | 0.3949 | 0.4302 | 280.42 | -15.6 | 0.0014 / 0.6445 / 0.3541 |
| `G2_tsvetok_melody` / `dry` | -18.0 | -1.675 | 0.4668 | 0.2283 | 326.15 | -123.27 | 0.2845 / 0.5955 / 0.12 |
| `G2_tsvetok_melody` / `strings_solo_piano` | -18.027 | -3.89 | 0.3646 | 0.133 | 217.96 | -22.12 | 0.7562 / 0.1703 / 0.0736 |
| `G2_tsvetok_melody` / `full_piano_adapt` | -18.051 | -4.701 | 0.4159 | 0.1459 | 221.43 | -19.3 | 0.5902 / 0.3255 / 0.0843 |
| `G2_tsvetok_melody` / `full_04` | -18.037 | -3.744 | 0.448 | 0.1391 | 214.22 | -20.66 | 0.5954 / 0.2743 / 0.1303 |

### 3.7. Audition WAV (`data/iter_3a/audition/`, gitignored, 15 файлов)

Все файлы 48 kHz / float32 / stereo, 12 s эксцерпты (от первого активного участка), RMS −18.0 dBFS, peak ≤ −1.0 dBFS.

| Файл | RMS, dBFS | Peak, dBFS | Параметры |
| :--- | ---: | ---: | :--- |
| `G1_20_rach_00_DRY.wav` | -18.0 | -3.485 | dry |
| `G1_20_rach_01_STRINGS_SOLO_Piano.wav` | -18.0 | -4.24 | STRINGS solo mode=Piano, core=70, ADAPT |
| `G1_20_rach_02_STRINGS_SOLO_Cello.wav` | -18.0 | -3.648 | STRINGS solo mode=Cello, core=70, ADAPT |
| `G1_20_rach_03_FULL_PoleA_Piano_ADAPT.wav` | -18.0 | -3.707 | P1 (2B WARMTH=55/CHAMBER=45) + STRINGS Piano core=70 ADAPT |
| `G1_20_rach_04_FULL_PoleA_Cello_ADAPT.wav` | -18.0 | -4.011 | P3 (CELLO WARMTH=70/CHAMBER=60) + STRINGS Cello core=70 ADAPT |
| `G1_13_chords_00_DRY.wav` | -18.0 | -2.17 | dry |
| `G1_13_chords_01_STRINGS_SOLO_Piano.wav` | -18.0 | -2.285 | STRINGS solo mode=Piano, core=70, ADAPT |
| `G1_13_chords_02_STRINGS_SOLO_Cello.wav` | -18.0 | -1.103 | STRINGS solo mode=Cello, core=70, ADAPT |
| `G1_13_chords_03_FULL_PoleA_Piano_ADAPT.wav` | -18.0 | -1.096 | P1 (2B WARMTH=55/CHAMBER=45) + STRINGS Piano core=70 ADAPT |
| `G1_13_chords_04_FULL_PoleA_Drone_LOCK.wav` | -18.0 | -1.897 | P1 + STRINGS Drone core=70 LOCK (drone RMS-AGC) |
| `G2_tsvetok_melody_00_DRY.wav` | -18.0 | -1.675 | dry |
| `G2_tsvetok_melody_01_STRINGS_SOLO_Piano.wav` | -18.0 | -3.497 | STRINGS solo mode=Piano, core=70, ADAPT |
| `G2_tsvetok_melody_02_STRINGS_SOLO_Cello.wav` | -18.0 | -2.095 | STRINGS solo mode=Cello, core=70, ADAPT |
| `G2_tsvetok_melody_03_FULL_PoleA_Piano_ADAPT.wav` | -18.0 | -4.577 | P1 (2B WARMTH=55/CHAMBER=45) + STRINGS Piano core=70 ADAPT |
| `G2_tsvetok_melody_04_FULL_PoleA_Cello_ADAPT.wav` | -18.0 | -3.669 | P3 (CELLO WARMTH=70/CHAMBER=60) + STRINGS Cello core=70 ADAPT |

### 3.8. Научные графики (`docs/iterations/iter_3a/plots/`)

- `docs/iterations/iter_3a/plots/ml_tracking_rachmaninov_3a.png` (`329293` B) — ml_tracking_rachmaninov
- `docs/iterations/iter_3a/plots/ml_chord_change_cluster_3a.png` (`613441` B) — ml_probes_chord_change_cluster
- `docs/iterations/iter_3a/plots/strings_bark_mask_spectrum_3a.png` (`121493` B) — strings_bark_mask
- `docs/iterations/iter_3a/plots/ml_ood_odin2_matrix_3a.png` (`45573` B) — ml_ood_odin2_matrix
- `docs/iterations/iter_3a/plots/validation_iter_3a.json` — машинные результаты всех гейтов и диагностики.

## 4. Проблемы, аномалии и Edge Cases

- **Октавная путаница Odin II.** Имена `036_C2`/`048_C3` не соответствуют реальной высоте: измерено 32.5 Гц (C1/MIDI 24) и 65.5 Гц (C2/MIDI 36). Без коррекции OOD-метки были бы сдвинуты на октаву; в `validate_iter_3a.py` выполнен FFT/гармонический аудит и используется `actual_midi = file_index − 12`.
- **Мульти-задачный конфликт обучения.** Попытка обучать `Chroma + Chord-Change` с большим `pos_weight` одновременно с нуля стабилизировала Chroma на уровне константы (F1 ≈ 0.41 = доля положительных). Причина — доминирование редкособытийного градиента `p_chg` в общем стволе до формирования питч-фильтров. Решение: двухфазный curriculum (Chroma + малый Voicing → затем Chord-Change с весом 0.5) дал Chroma F1 `~0.78+` на валидации и рабочий chord-change детектор.
- **Калибровка порогов.** Порог Chroma и порог `p_chg` калибруются на чистой валидации и записываются в метаданные header (`chroma_eval_threshold`, `chord_change_threshold`); без калибровки при `pos_weight`-обучении порог 0.5 смещён. В OOD и гейтах используется один и тот же калиброванный порог.
- **Энтропийный гейт, кластер и реальные плотные DI.** Чистый Temperley HMM после тонального префикса долго удерживает ключ на хроматическом кластере; простое подмешивание к равномерному по энтропии хромы или по `max_corr` одновременно задевало плотные арпеджио Рахманинова (у модели на реальном DI `c_hat` тоже широкий из-за гармоник/перекрытия VQT). Итоговое решение — полифонический `flat_fit` по доле одновременно активных классов (`c_hat>0.25`, EMA 25 ms): кластер даёт ≥6/12 активных классов устойчиво → `w_key<0.15` за 40 ms, позднее 0.0; на `my_di` ключ остаётся осмысленным (G1_20_rach top-1 `C# minor`). Температура likelihood подобрана `0.35`: при 1.0–3.0 `ADV_ML_ADAPT_SPEED` почти не менял выход, при 0.35 Key Memory влияет на `g_str` и dead-control проходит.
- **Строй волноводов и DC-block в петле.** DC-block 18 Hz имеет отрицательную фазовую задержку на низу (до −31 сэмпла на C2), поэтому наивный `N_int≈sr/f` даёт +68 центов. Калибровка `N_int+δ` по полной фазовой задержке фильтров петли в `prepare()` даёт ошибку ≤0.25 цента для всех 24 струн (проверено импульсным FFT).
- **Dead-control baseline.** Чтобы все 16 контролов (14 ADV + `CORE_STRINGS` + `CORE_HARMONY`) дали абсолютный diff >1e-3 на прототипе, dead-control измеряется в стресс-конфигурации `CORE_STRINGS=100`, `ADV_STR_CHAMBER_SEND=0` (сухой выход струн); min diff `0.001293` — это `ADV_ML_ADAPT_SPEED=3` vs 8 на 3.9 s клипе (Em → cluster → F#maj7).
- **L2-нормировка vs `CORE_STRINGS` taper.** В первой версии `render()` повторная L2-нормировка после маски Барка отменяла множитель `x^1.8`, из-за чего `CORE_STRINGS` не влиял на уровень; исправлено порядком «L2 → маска → L2 → taper `x^1.8`», после чего dead-control `CORE_STRINGS` даёт diff `>0.1` и `CORE_STRINGS=0` строго `0.0`.
- **Уровень и устойчивость `STRINGS`.** Масштаб `out_scale` откалиброван так, чтобы при `CORE_STRINGS=100` RMS струн был сопоставим с DI, а худший стресс `0 dBFS` импульс + 10 s шум в `LOCK/Drone` давал peak pre-limiter `<= +6 dBFS` (факт `+2.92 dBFS`) и DC `< -70 dBFS` (`-85.78 dBFS`); AGC ограничен `g_loop <= 0.9998`, loop soft-clip `κ=0.25`.
- **CPU-бюджет.** Numba-прототип волноводов (без SSE2-векторизации) даёт RTF `0.038–0.056` на 48 кГц (Piano/Cello/Drone); это не боевой бюджет — в RFC 3B заложена `6× __m128`-раскладка с оценкой `0.002–0.004 RTF` и обязательный замер в `3B`. Python-фронтенд VQT в прототипе `~0.009 RTF` (48 `lfilter`), полный `HarmonyBrain.process` `~0.03 RTF` (Python-обвязка), C++ SSE2 12×`__m128` оценён в `0.002–0.003 RTF` (сеть ~`0.001 RTF`).
- **Аудио-контур `FULL Pole A`.** В Фазе A боевой `2B` вызывается через `vespera_cli` (`--preset P1/P3`), а прототип `STRINGS` добавляется как `direct` + `to_chamber`, пропущенный через `vespera_cli` с `CORE_WARMTH=0` (эмуляция входа `CHAMBER`); это не полностью идентично будущему единому графу 3B, но численно проверяет оба пути send. Для слышимости в full-mix используется `CORE_STRINGS=70` (в манифесте указано).
- **Ограничения прототипа.** Cello-вибрато в 3A использует общий LFO 0.22 Hz с амплитудой в сэмплах (в RFC 3B — 24 независимых LFO 0.22–0.48 Hz); bridge coupling 0.08/N в 3A не добавлялся (отложено в 3B с проверкой пассивности); `src/dsp` не менялся; `lockedChroma` хранится в состоянии сессии (в прототипе — первые 4 кадра при LOCK).
- **`my_di` перцептивные метрики** чувствительны к громкости/динамике исходных записей; диагностика приведена честно, без подгонки под гейты (гейты 3A — физика/ML/стабильность).

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/iterations/iter_3a/iter_3a_rfc_3b.md` — написан полный RFC 3B (SSE2-раскладка, веса, HMM/энтропия, волноводы, бюджет CPU, обязательные доработки 2B: (a) Warmth CPU `<=0.003 RTF`, (b) смягчение pre-drive >50% при сохранении дефолта 35%, (c) Hibernation по входу И выходу + запрет в `LOCK`/Freeze).
- `TODO.md` — удалены выполненные пункты 3A; следующий этап — `3B` с доработками 2B из RFC 3B.
- `CHANGELOG.md` — добавлена запись Итерации 3A в `[Unreleased]`.
- `docs/SPEC.md` не изменялся: границы боевой системы (`v0.2.0`, боевой C++ `WARMTH + CHAMBER`) в Фазе A не менялись; `48` APVTS ID заморожены; `user/` не изменялся; `src/dsp`, `src/processor`, `src/ui`, `src/cli`, `CMakeLists.txt` не трогались; `git push/tag/release` не выполнялись; vision и субагенты не использовались.
- **Вопросы к Архитектору:** (1) подтвердить curriculum-рецепт обучения/пороги и `LIKELIHOOD_GAIN=0.35` / `flat_fit`-гейт для 3B (порог Chroma и `θ_chg` берутся из метаданных header); (2) подтвердить параметры смягчения pre-drive >50% (`13 + 4Δ - 4Δ²`, max 15 dB) и целевую замену `HIIR<10>` на `<8>`/`<6>` с сохранением alias-SNAR >70 dB; (3) подтвердить, что в 3B `STRINGS` получает лёгкий damper от ML (коэффициент 0.45) только в Piano/Cello, а в Drone/LOCK отключён; (4) подтвердить политику 24 независимых Cello LFO 0.22–0.48 Hz и bridge coupling 0.08/N в 3B (с проверкой пассивности) или оставить упрощённый вариант 3A; (5) подтвердить, что `my_di` perceptual метрики остаются диагностикой, а не гейтами 3A/3B.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    7 +  — добавлена запись Итерации 3A в `[Unreleased]`
 TODO.md                                            |   16 +-  — удалены выполненные пункты 3A; следующий этап `3B` по RFC 3B с доработками 2B
 docs/iterations/iter_3a/iter_3a_report.md          |  341 ++++  — отчёт 3A (5 секций: stdout обучения/валидатора, ML/OOD/STRINGS-метрики, диагностика, edge cases, SDD, diffstat)
 docs/iterations/iter_3a/iter_3a_rfc_3b.md          |  419 +++++  — RFC 3B: SSE2-раскладка `ml_harmony_brain.h`/`strings_stage.h`, CPU-бюджет и доработки 2B (Warmth CPU, pre-drive, Hibernation)
 .../iter_3a/plots/ml_chord_change_cluster_3a.png   |  Bin 0 -> 613441 bytes  — научный график проб Em→F#maj7 (латентность) и хроматического кластера (энтропийный гейт)
 .../iter_3a/plots/ml_ood_odin2_matrix_3a.png       |  Bin 0 -> 45573 bytes  — научный график OOD-матрицы Odin II (mean predicted chroma по истинным pc)
 .../iter_3a/plots/ml_tracking_rachmaninov_3a.png   |  Bin 0 -> 329293 bytes  — научный график ML-трекинга Рахманинова G1_20_rach (chroma/key entropy/w_key/p_chg/damper)
 .../plots/strings_bark_mask_spectrum_3a.png        |  Bin 0 -> 121493 bytes  — научный график весов струн с Bark-маской и спектра 24-струнной арфы masked vs unmasked
 .../iter_3a/plots/validation_iter_3a.json          | 1830 ++++++++++++++++++++  — JSON валидатора 3A: 11 PASS / 0 FAIL + OOD Odin II, dead-control, CPU, audition-манифест, диагностика
 .../iter_3a/vespera_harmnet_weights_3a.h           |  435 +++++  — черновик C++20 header весов `VesperaHarmNet` (9222 float32, base64, 50 769 B < 60 KB)
 src/scripts/proto_strings_ml_3a.py                 | 1128 ++++++++++++  — Python-прототип: VQT-фронтенд, NumPy-инференс header-весов, Temperley HMM/энтропийный гейт, 24 волновода `STRINGS` (Numba)
 src/scripts/train_harmnet_3a.py                    |  798 +++++++++  — обучение `VesperaHarmNet`: чистый корпус 50k прогрессий (BassVI `.sfz` + синтетика), curriculum, калибровка порогов, экспорт `.h/.npz`
 src/scripts/validate_iter_3a.py                    | 1314 ++++++++++++++  — валидатор 3A: 11 гейтов (ML/OOD/STRINGS/damper/audition), 15 WAV, 4 графика, JSON и диагностика `my_di`
 13 files changed, 6280 insertions(+), 8 deletions(-)
```
