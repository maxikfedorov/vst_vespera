# VESPERA — RFC Итерации 2B: боевая реализация `WARMTH` + `CHAMBER` (C++20 / SSE2)

Статус: **актуализировано Итерацией 2B (`v0.2.0`)**: реализован гибрид по ушному
выбору Заказчика после 2A3 — **80% `PathB_DiffuseWood` + 20% `PathC_Transformer`**
с более чистым, неперегруженным рабочим гейн-стейджингом. Документ синхронизирован
с фактическим кодом `src/dsp/warmth_stage.h`, `src/dsp/chamber_stage.h`,
`src/dsp/fast_math.h`, `src/dsp/vespera_engine.*`, `src/cli/vespera_cli.cpp`.
Область: только `WARMTH + CHAMBER` Полюса A ч.1; 48 APVTS ID заморожены;
`STRINGS / ML / AETHER` остаются заглушками до `3B/4B`.

---

## 1. Точный сигнальный граф Полюса A ч.1

```text
input (L,R)
  -> finite sanitize + ADV_INPUT_TRIM (10 мс smooth, g = 10^(dB/20))
  -> WARMTH Stage 1:
       Hammer Felt (matched-pole 1-pole LPF + micro-comp)
       -> 2x HIIR<10> 125 dB (SSE2) -> Class-A triode ADAA1 -> HIIR down
       -> DC blocker 15 Hz -> blend with input on r_w [0..5%]
       -> 20% Path C: band-limited even bloom 120-1800 Hz (base-rate ADAA1)
  -> if ADV_OPTO_POSITION == Pre-Chamber: Opto T4B
  -> CHAMBER (80% Path B DiffuseWood):
       mid = 0.5*(L+R) (mono excitation, dry stereo side discarded)
       direct_m = voicing formant tilt (2A2 tables) -> HPF1(55 Hz)
       8 soft low wood modes 80-450 Hz Q 1.8-3.5 in 2x __m128 TPT/ZDF SVF
       midOut = direct_m + modalGain * lowM
       controlled semi-hollow feedback (BPF 220-1400, 5.5 ms, ADAA1 tanh,
                                      RMS loop limiter <0.92)
       Side = HPF6(400 Hz) -> 5x Schroeder allpass (5.3..33.7 ms, g=0.62)
              * sideGain(width) -> LR4+LR4 HPF at ADV_SUB_ANCHOR_HZ
       L = midOut + Side; R = midOut - Side
  -> if ADV_OPTO_POSITION == Post-Chamber (default): Opto T4B
  -> SYS_MIX: coherent linear crossfade (1-m)*trimmed + m*wet
  -> SYS_OUTPUT gain -> SafetyLimiter (knee 0.80, ceiling -0.1 dBFS)
```

Hard-bypass: `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` после 8 мс fade даёт
побитовый `out == in`; `CORE_CHAMBER_ON=false` полностью байпасит Полюс A ч.1.
Zero-Idle Hibernation: 2.0 с тихого входа → сон, пробуждение с 0-го сэмпла.
При `CORE_CHAMBER=0` стадия `CHAMBER` — строгий no-op (sterco сохраняется);
при `CORE_WARMTH=0 && CORE_CHAMBER=0` тракт — точный unity.

---

## 2. `WARMTH` — константы реализации

Обозначения: `x_w = clip(CORE_WARMTH/100, 0, 1)`, `r_w = clip(x_w/0.05, 0, 1)`,
`ha = ADV_HAMMER_ATTACK/100`, `bias = ADV_TRIODE_BIAS/100`,
`opto = ADV_OPTO_SUSTAIN/100`.

### 2.1. Hammer Felt + micro-comp
- `w_felt = x_w^0.8 * r_w`;
- `f_min = max(2600, 3400 - 700*ha)`;
- `fc_top = min(max(4400, (12200 - 2800*w_felt)*(1 - 0.28*ha)), 0.45*sr)`;
- `f_min_eff = min(f_min, 0.6*fc_top)`;
- огибающая `env` по `|x|`: attack `1.5 мс`, release `35 мс`;
- `fc(n) = f_min_eff + (fc_top - f_min_eff) * sqrt(min(env,1))`;
- matched-pole 1-pole: `a = 1 - exp(-2π fc/sr)`, `s += a*(x - s)`, `y = s`
  (быстрый `expNeg` с точностью ~1e-5 для Multi-SR);
- micro-comp: `env_pk` attack `0.3 мс`, release `12 мс`,
  `g_comp = 1 / (1 + 0.60*ha*env_pk)`.

### 2.2. Class-A Triode ADAA1 + 2x HIIR (чистый рабочий гейн-стейджинг)
- `g = 1 + 2.2*x_w^1.5*r_w`;
- `b = (0.12 + 0.14*bias^0.75) * r_w`;
- pre-drive: `drive_dB = 8.0 + 10.0*x_w`, `drive = 10^(drive_dB/20)`;
- `f(x) = tanh(g*x + b) - tanh(b)`,
  `F1(x) = logcosh(g*x+b)/g - x*tanh(b)`; `logcosh` — точная быстрая
  аппроксимация (`fastmath::logCosh`, max error < 5e-7, без libm в сэмпловом цикле);
  clamp `|x| <= 16`, `eps = 1e-5`; ADAA1 `(F1(xn)-F1(prev))/(xn-prev)`, иначе `f(mid)`;
- `comp = 1 / (drive*g)` — прозрачная RMS-компенсация малого сигнала;
- 2x HIIR v1.50 `<10>` (125 дБ): `hiir::Upsampler2xSse<10>` /
  `hiir::Downsampler2xSse<10>`, коэффициенты:
  `[0.026280277370383145, 0.099994562200117765, 0.20785425737827937,
    0.33334081139102473, 0.46167004060691091, 0.58273462309510859,
    0.69172302956824328, 0.78828933879250873, 0.87532862123185262,
    0.9580617608216595]`;
- DC blocker: `y = x - x[n-1] + R*y[n-1]`, `R = exp(-2π*15/sr)`;
- blend: `(1-r_w)*input + r_w*triode`; при `CORE_WARMTH=0` — точный bypass.
- Диагностический `processTriodeCore` (CLI `--triode-core`) исключает Hammer Felt,
  pre-drive и bloom и служит для harmonic-subspace alias-SNAR теста (как 2A2
  `warmth_adaa_core`).

### 2.3. 20% Path C: band-limited even harmonic bloom
- полоса 120–1800 Hz: LP 120 Hz Q 0.707 → HP 1800 Hz Q 0.707 (RBJ biquad);
- `bloomMix = 0.065 * r_w * (0.45 + 0.55*x_w)`;
- шейпер: `g = 1.9`, `b = 0.16 + 0.12*bias`, `drive = 10^((9.0 + 5.0*x_w)/20)`,
  base-rate ADAA1 (отдельный моно-тракт; `logcosh` быстрый), `comp = 1/(drive*g)`,
  повторный bandpass 120–1800 Hz;
- bloom добавляется в оба канала (mono mid) — светлая музыкальная яркость без
  фузза; управляется `CORE_WARMTH` и `ADV_TRIODE_BIAS`.
- Калибровка полного Stage 1 на 220 Гц, RMS −22 dBFS, `CORE_WARMTH=50`:
  H2 ≈ −23.5 дБ, H3 < H2.

### 2.4. Opto-Sustain T4B (Stage 2)
- `depth_db = 11.0 * x_w^1.5 * r_w * opto`; при `depth_db <= 1e-6` bypass;
- linked-детектор `le = max(|L|,|R|)`, attack `10 мс`, release детектора `60 мс`;
- threshold `-30 dBFS`, knee `10 dB`, smoothstep `u`; два release-состояния
  `grFast (60 мс)`, `grSlow (800 мс)`; `hist = clamp((grSlow/depth-0.35)/0.65,0,1)`;
- `makeup_db = 0.45*depth_db`;
- обновление gain на control-rate 16 сэмплов (прозрачно для 10/60/800 мс,
  экономит log/pow в аудиопотоке);
- `ADV_OPTO_POSITION`: `0 = Pre-Chamber`, `1 = Post-Chamber` (default);
- телеметрия `opto_gr_mean_db` в `VesperaEngine` и JSON `vespera_cli`.

---

## 3. `CHAMBER` — 80% Path B DiffuseWood

### 3.1. Voicing formant tilt (mono direct, 2A2-калибровка)
RBJ peaking EQ, без подъёма 300–320 Hz и без «одеяла» верха:
- `PIANO`: `(170,+1.5,0.8) (220,+1.2,1.0) (330,-2.0,1.3) (440,+1.8,1.0)
  (1500,+0.5,0.8) (3600,+2.2,0.7)`;
- `CELLO`: `(150,+1.0,0.8) (300,-2.0,1.2) (1600,+5.5,0.9) (4400,-1.0,0.8)`;
- `ORGAN`: `(170,+0.5,0.8) (300,-2.0,1.2) (900,+2.5,0.8) (2400,+5.0,0.75)
  (4500,+1.5,0.8)`.

### 3.2. 8 мягких низких мод (`Path B`, 2x `__m128` TPT/ZDF SVF)
| Voicing | f, Гц | Q (base) | amp |
| :--- | :--- | :--- | :--- |
| PIANO | 82, 112, 148, 196, 250, 310, 372, 440 | 3.0, 2.9, 2.6, 2.4, 2.2, 2.0, 1.9, 1.8 | 0.95, 0.90, 0.78, 0.68, 0.60, 0.52, 0.45, 0.40 |
| CELLO | 82, 98, 132, 172, 222, 282, 352, 430 | 3.1, 2.9, 2.6, 2.4, 2.2, 2.0, 1.9, 1.8 | 1.00, 0.92, 0.80, 0.70, 0.60, 0.52, 0.44, 0.38 |
| ORGAN | 96, 144, 192, 240, 288, 336, 390, 450 | 3.0, 2.8, 2.6, 2.4, 2.2, 2.0, 1.9, 1.8 | 1.00, 0.88, 0.78, 0.66, 0.58, 0.50, 0.44, 0.40 |

- `Q = clamp(baseQ * (1.35 - 0.70*ADV_BODY_DAMPING/100), 1.8, 3.5)`;
- `f_eff = f / ADV_BODY_SIZE` (0.80..1.25);
- A0 (мода 0): `f *= 1 + 0.25*(fhole - 0.5)`, `amp *= 0.35 + 1.30*fhole`
  (`ADV_FHOLE_AIR`; у CELLO A0 ≈ 72..103 Гц, default 50% → 82 Гц);
- `x_exc = HPF1(55 Hz, mid)` (matched-pole);
- `chamberGain = r_c * (0.25 + 0.75*x_ch)`, `lowGain = 0.42*chamberGain`;
- `midOut = direct_m + lowGain * Σ_k amp_k * y_bp,k`;
- TPT/ZDF SVF: `g=tan(π f/sr)`, `r=1/Q`, `b1=1/(1+g(g+r))`, `b2=g*b1`,
  `b3=g*b2`; 4 моды на `__m128`, 2 группы; `c_k=amp_k*lowGain`.
- Dynamic Anti-Boxiness Guard из 2A2 **не переносится** (в Path B мягкие моды
  Q 1.8–3.5 не создают «волчьих» пиков); chromatic spread остаётся
  диагностической телеметрией.

### 3.3. Стерео-поле и Mid-anchor
- `width01 = ADV_SOUNDBOARD_WIDTH/100`, `sideGain = 0.64 * width01 * r_c`;
- `Side = midOut -> HPF6(400 Hz, 3 биквада Butterworth) -> 5 Schroeder allpass`
  с задержками `5.3, 9.7, 15.1, 23.3, 33.7 мс` (масштаб от `sr`, `g=0.62`,
  `|H|=1`, кольцевые буферы 8192 фиксированного размера, 0 аллокаций);
- `Side *= sideGain`;
- Mid-anchor: Side → каскад LR4+LR4 HPF (4 биквада, Q 0.7071) на частоте
  `ADV_SUB_ANCHOR_HZ` (60..180, default 110);
- `L = midOut + Side`, `R = midOut - Side`.

### 3.4. Controlled Semi-Hollow Feedback
- `bloom = ADV_FEEDBACK_BLOOM/100`;
- `g_fb = clamp(r_c * 1.45 * bloom, 0, 0.88)`;
- ветвь выполняется при `g_fb > 1e-6`: задержка `D = round(5.5 мс * sr)`
  (кольцевой буфер 4096), BPF 220–1400 Гц (HPF 220 + LPF 1400, Q 0.7071),
  `adaaTanh` (ADAA1 для `tanh(x)`, g=1,b=0), RMS-лимитер петли:
  `thr = 10^(-14/20) = 0.1995`, `target = min(1, 0.92*thr/(g_fb*rms))`,
  attack `4 мс` / release `80 мс`; `fb = g_fb*lim*delayed`;
  `v = midOut + fb`, `midOut = v`.
- `CORE_CHAMBER=0` → ранний выход без изменения L/R (все chamber-only
  параметры не влияют на выход).

---

## 4. `SYS_MIX` — когерентный линейный кроссфейд

Принят линейный закон `mixed = (1-m)*trimmed + m*wet` (`m = SYS_MIX/100`):
исключает паразитный `+3.01 dB` горб равномощного `cos/sin` на 50% при
коррелированных dry/wet. В hard-bypass — побитовый `memcpy`.
Опция задержки dry на 4 сэмпла HIIR не применялась (не требовалась для
прохождения гейта `sys_mix_50_no_3db_bump`: отклонение от линейного микса
< 1e-4, горб < 0.1 dB).

---

## 5. Пресеты `P1..P6` (без изменений значений 2A)

| Пресет | VOICING | WARMTH | CHAMBER | HAMMER | BIAS | OPTO | SIZE | DAMP | FHOLE | FB | WIDTH | ANCHOR | OPTO_POS |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| P1_Concert_Grand | PIANO | 55 | 45 | 30 | 45 | 35 | 1.00 | 45 | 55 | 10 | 70 | 110 | Post |
| P2_Intimate_Felt | PIANO | 65 | 25 | 80 | 40 | 25 | 0.96 | 55 | 40 | 5 | 50 | 110 | Post |
| P3_Solo_Cello | CELLO | 70 | 60 | 45 | 45 | 45 | 1.00 | 42 | 65 | 15 | 65 | 110 | Post |
| P4_Opera_Baritone | CELLO | 75 | 55 | 40 | 65 | 55 | 1.02 | 45 | 55 | 15 | 60 | 110 | Post |
| P5_Cathedral_Organ | ORGAN | 60 | 70 | 35 | 45 | 60 | 1.00 | 40 | 55 | 20 | 80 | 110 | Post |
| P6_Monolith_Bloom | CELLO | 65 | 70 | 40 | 55 | 45 | 1.05 | 40 | 55 | 45 | 100 | 110 | Post |

`vespera_cli --preset P1_Concert_Grand` (или `P1..P6`) применяет эти значения;
`--param ID=VAL` может переопределять их.

---

## 6. Раскладка C++20 / SSE2 (реализовано)

- `src/dsp/fast_math.h` — `expNeg`, `logCosh` (кубическая Hermite-таблица
  `log(cosh)` на `[0,8]`, 128 интервалов, max error < 2e-7, 0 libm в цикле);
- `src/dsp/warmth_stage.h` — `WarmthStage`: `prepare`, `reset`, `processStage1`,
  `processOpto`, `processTriodeCore`, `meanOptoGrDb`; состояния HIIR, ADAA,
  Hammer Felt, bloom bandpass, DC, opto; 0 аллокаций в process;
- `src/dsp/chamber_stage.h` — `ChamberStage`: `prepare`, `reset`, `process`
  (8 мод в `2x __m128`, tilt 6 биквадов, feedback, Side HPF+5 allpass,
  anchor HPF); фиксированные буферы (`apBuf_[5][8192]`, `fbBuf_[4096]`);
- `src/dsp/vespera_engine.*`: `WarmthStage+ChamberStage`, scratch-буферы
  выделяются в `prepare()`, 0 аллокаций в `processChunk`; телеметрия
  `preLimiterPeakDb`, `optoGrMeanDb`; `ScopedNoDenormals`; 0 блокировок;
- `src/cli/vespera_cli.cpp`: добавлены `--preset`, `--dead-control-2b
  [--in file.wav]`, `--feedback-stress-test`, `--triode-core --in --out`;
  `--process` JSON дополнен `pre_limiter_peak_db`, `opto_gr_mean_db`;
- `CMakeLists.txt`: `VERSION 0.2.0`, include-путь `${CMAKE_CURRENT_SOURCE_DIR}/external`
  для `hiir/...`; флаги строго `-O3 -fno-math-errno -ffp-contract=fast
  -mfpmath=sse -msse2` (без AVX2/AVX-512/native).

### CPU-бюджет (факт, Linux SSE2 Release, `--multi-sr-test`)
- 48 кГц: RTF ≈ `0.011–0.012` (бюджет `< 0.015`);
- 96 кГц: RTF ≈ `0.023–0.025` (бюджет `< 0.030`);
- 0 аллокаций в `processBlock` (`--rt-alloc-test`: `allocations=0`);
- Hibernation `>= 3x` (speedup >100×), denormal tail ratio `< 1.05`.

---

## 7. Гейты Итерации 2B (валидатор `src/scripts/validate_iter_2b.py`)

Регресс 1B: `registry_cpp_vs_md_48`, `rt_alloc_zero`, `null_test_bitexact`,
`silence_sweep_lt_minus120`, `limiter_ceiling_ok`, `multi_sr_25_25`,
`hibernation_ge_3x`, `ui_snapshot_960x720_nonblank`, `utf8_source_audit_zero`,
`dsp_isolation_no_juce`, `sse2_flags_no_avx2`, `no_modal_loops_in_vst3`,
`windows_vst3_build`, `windows_deploy_md5_no_duplicate`.

Новые 2B: `warmth_adaa1_snar_gt_70db` (isolated 2x HIIR+ADAA1 core),
`feedback_stability_and_dc` (0 NaN/Inf, pre `<= +6 dBFS`, post `<= -0.09 dBFS`,
DC `< -70 dBFS`), `mono_compat_and_sub_anchor` (coloration `<1.5 dB`, Side<120
`<= -40 dB`), `zero_percent_clean_bypass`, `multi_sr_invariance_lt_1db`
(44.1/48/96 кГц), `dead_control_14_of_14` (все 14 активных параметров >1e-3),
`sharpness_guard_lt_1p80`, `voicing_distinct_gt_1p5db`,
`sys_mix_50_no_3db_bump`, `audition_wavs_8_float32_rms18_peak`.

Диагностическая телеметрия (без искусственных порогов/костылей):
`H2/H3` на 220 Гц при RMS −22 dBFS и `CORE_WARMTH=50`, `opto_gr_mean_db`,
`side_to_mid_db`, `T1/T2/T3`, `sharpness_acum`, `roughness_asper`,
`fluctuation_vacil`, `chromatic_180_400_spread_db` на синтетике и реальных
`my_di/` G1/G2, `my_di` clarity-отношения. Результаты — в
`docs/iterations/iter_2b/plots/validation_iter_2b.json` и отчёте
`docs/iterations/iter_2b/iter_2b_report.md`.
