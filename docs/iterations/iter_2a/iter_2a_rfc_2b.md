# VESPERA — RFC Итерации 2B: боевая реализация `WARMTH` + `CHAMBER` (C++20 / SSE2)

Статус: **рекалибровано Итерацией 2A2 на живых DI G1/G2** (`src/scripts/proto_warmth_chamber_2a.py`,
`docs/iterations/iter_2a2/plots/validation_iter_2a2.json`; история 2A —
`docs/iterations/iter_2a/plots/validation_iter_2a.json`).
Область 2B: только `src/dsp/warmth_stage.h` и `src/dsp/chamber_stage.h` (+ подключение в
`VesperaEngine`), без изменения 48 APVTS ID и без `STRINGS / ML / AETHER`.
Все числа ниже — точные константы актуализированного Python-эталона (2A2); переносятся в `constexpr`/`prepare()` 1:1.

---

## 1. Точный сигнальный граф Полюса A ч.1

```text
input (L,R)
  -> ADV_INPUT_TRIM: g = 10^(dB/20)
  -> WARMTH Stage 1 (0 ms feel):
       Hammer Felt (mono-совместимый per-channel 1-pole matched-pole LPF +
                    micro-comp) -> 2x HIIR<10> 125 dB -> ADAA1 triode
                    -> HIIR down -> gain comp -> DC block 15 Hz
  -> if ADV_OPTO_POSITION == Pre-Chamber: Opto T4B
  -> CHAMBER BODY:
       mid = 0.5*(L+R); direct_m = pickup_formant(mid)
       x_exc = HPF1(55 Hz, mid)
       16 parallel TPT/ZDF SVF -> c_k = a_k/sqrt(Q_k) -> positive pan gL/gR
       y_pre = direct_m (L,R) + G_ch * modal (L,R)
       semi-hollow feedback -> Dynamic Anti-Boxiness Guard (180-400 Hz)
       -> LR-4/LR-4/LR-2 Side highpass at ADV_SUB_ANCHOR_HZ -> (L,R)
  -> if ADV_OPTO_POSITION == Post-Chamber (default): Opto T4B
  -> SYS_MIX: coherent linear crossfade (1-m)*trimmed + m*wet
  -> SYS_OUTPUT gain -> SafetyLimiter (knee 0.80, ceiling -0.1 dBFS)
```

Ключевое решение по стерео: `CHAMBER` — **monophonic excitation + true-stereo soundboard**.
Сухой Side входа в деку не проходит (mid = 0.5*(L+R)); ширина создаётся только
положительно-знаковым панорамированием мод (`gL=cos θ, gR=sin θ > 0`). Это гарантирует
`mono_compat < 1.5 dB` и `Side < 120 Hz <= -40 dB` даже для широкого стерео-входа
(в 2A худшее: coloration `0.0141 dB`, Side `-47.73 dB` на P1..P6 × Cm(add9)/Kasper 03).

---

## 2. Tapers и точные формулы `WARMTH`

Обозначения: `x_w = clip(CORE_WARMTH/100, 0, 1)`, `r_w = clip(x_w/0.05, 0, 1)`,
`ha = ADV_HAMMER_ATTACK/100`, `bias = ADV_TRIODE_BIAS/100`, `opto = ADV_OPTO_SUSTAIN/100`.

### 2.1. Hammer Felt (рекалибровано 2A2: открытая, дышащая атака)
- `w_felt = x_w^0.8 * r_w`;
- `f_min = max(2600, 3400 - 700*ha)`;
- `fc_top = max(4400, (12200 - 2800*w_felt) * (1 - 0.28*ha))`, `fc_top = min(fc_top, 0.45*sr)`;
- `f_min_eff = min(f_min, 0.6*fc_top)`;
- огибающая `env`: attack `tau_a = 1.5 ms`, release `tau_r = 35 ms` по `|x[n]|`
  (`k_a = 1 - exp(-1/(tau_a*sr))`, `k_r = 1 - exp(-1/(tau_r*sr))`);
- `fc(n) = f_min_eff + (fc_top - f_min_eff) * min(env,1)^0.5`;
- Смысл 2A2: на `pp` (малая `env`) полоса мягко опускается к `~2.6–3.4 кГц`
  (деликатное приглушение «проволочности»), на `ff` раскрывается выше `~9–11 кГц`;
  постоянного «одеяла» 1.8 кГц из 2A больше нет.
- **фильтр (Multi-SR решение):** 1-полюсный фильтр в TPT state-топологии с
  matched-pole коэффициентом `a = 1 - exp(-2π fc/sr)`, `s += a*(x - s); y = s`.
  Причина: билинейный `tan(π fc/sr)` давал расхождение АЧХ 48↔96 kHz до `2.05 dB`
  на 12.5 кГц; matched-pole укладывается в `0.355 dB` (sweep) и `0.016 dB` (Kasper 04).
- micro-comp: `env_pk` attack `0.3 ms`, release `12 ms`, `g_comp = 1/(1 + 0.60*ha*env_pk)`.
- На `x_w in (0, 0.05)` выход блендится `(1-r_w)*x + r_w*y_felt`; при `x_w == 0`
  весь `WARMTH` — точный bypass (unity).

### 2.2. Class-A Triode ADAA1 + 2x HIIR
- `g = 1 + 1.8*x_w^1.5*r_w`;
- `b = (0.15 + 0.13*bias^0.75) * r_w` (диапазон `[0.15, 0.28]`);
- `f(x) = tanh(g*x + b) - tanh(b)`, `F1(x) = (|z| + log1p(exp(-2|z|)) - ln2)/g - x*tanh(b)`,
  `z = g*x+b`; санитайзер `|x| <= 16`, `eps = 1e-5`;
- ADAA1: `y[n] = (F1(x[n]) - F1(x[n-1]))/(x[n]-x[n-1])`, иначе `f(0.5*(x[n]+x[n-1]))`;
  задержка 0.5 сэмпла на 2x-частоте;
- **2x HIIR** (`external/hiir` v1.50, 125 dB, 10 коэффициентов), точный список:
  `[0.026280277370383145, 0.099994562200117765, 0.20785425737827937, 0.33334081139102473, 0.46167004060691091, 0.58273462309510859, 0.69172302956824328, 0.78828933879250873, 0.87532862123185262, 0.9580617608216595]`;
  восходящий: even-поток `lfilter([c,1],[1,c])` по `c[0::2]`, odd-поток по `c[1::2]`,
  чередование `[even, odd]`; нисходящий: `odd=x[1::2]` по `c[0::2]`, `even=x[0::2]`
  по `c[1::2]`, выход `0.5*(odd+even)`; суммарная фазовая задержка 4.0 базовых сэмпла;
- `comp = RMS(x_ref)/RMS(f(x_ref))` для 512-точечной синусоиды `ref_amp = 0.20`;
- `y = (1-r_w)*felt + r_w*(HIIR_down(ADAA1(HIIR_up(felt)))*comp)`;
- DC blocker: `y[n] = x[n] - x[n-1] + R*y[n-1]`, `R = exp(-2π*15/sr)`.
- Калибровка (2A2, формулы шейпера не менялись): на 220 Гц `-12 dBFS` при `CORE_WARMTH=100`:
  `H2=-23.93 dB`, `H3=-29.82 dB`; alias-SNAR свипа (harmonic-subspace H1..H8):
  **`80.482 dB`** (>70), naive 2x без ADAA1 `78.846 dB`,
  legacy fundamental-fit `21.626 dB` (включает полезные H2/H3).

### 2.3. Opto-Sustain T4B (Stage 2)
- `depth_db = 6.0 * x_w^1.5 * r_w * opto`; при `depth_db <= 1e-9` bypass;
- linked-детектор stereo `le = max(|L|,|R|)`, attack 10 ms, release детектора 60 ms;
- `threshold = -24 dBFS`, `knee = 8 dB`; `u = clip((lvl_db - thr + knee/2)/knee, 0, 1)`;
  `target = depth_db * (u^2*(3-2u))`;
- два release-состояния `gr_fast (60 ms)`, `gr_slow (800 ms)`, attack обоих 10 ms;
  `hist = clip((gr_slow/depth_db - 0.35)/0.65, 0, 1)`, `gr = (1-hist)*gr_fast + hist*gr_slow`;
- `makeup_db = 0.45*depth_db`; `gain = 10^((makeup_db - gr)/20)`.
- `ADV_OPTO_POSITION`: `0 = Pre-Chamber` (после Stage 1), `1 = Post-Chamber` (default,
  после CHAMBER).

---

## 3. `CHAMBER BODY` — точные таблицы и формулы

### 3.1. Direct path / voicing formant EQ (mono mid)
RBJ peaking EQ: `A=10^(G/40)`, `ω0=2π f0/sr`, `α=sin(ω0)/(2Q)`,
`b=[1+αA, -2cosω0, 1-αA]`, `a=[1+α/A, -2cosω0, 1-αA]` (нормировка на `a0`).
- `PIANO`: `(170, +1.5, 0.8)`, `(220, +1.2, 1.0)`, `(330, -2.0, 1.3)`, `(440, +1.8, 1.0)`,
  `(1500, +0.5, 0.8)`, `(3600, +2.2, 0.7)`
- `CELLO`: `(150, +1.0, 0.8)`, `(300, -2.0, 1.2)`, `(1600, +5.5, 0.9)`, `(4400, -1.0, 0.8)`
- `ORGAN`: `(170, +0.5, 0.8)`, `(300, -2.0, 1.2)`, `(900, +2.5, 0.8)`, `(2400, +5.0, 0.75)`,
  `(4500, +1.5, 0.8)`
- Смысл 2A2: убраны статические бусты коробочной зоны (`+2.0/+2.5 @300–320 Hz` из 2A)
  и «одеяло» `-3.5 @4500 Hz`; низко-средняя опора тела (`150–220 Hz`) отделена от
  узкой выемки коробочности (`300–330 Hz`, Q 1.2–1.3), верх открыт.

`direct = (1-r_c)*mid + r_c*pickup(mid)`, `r_c = clip(x_ch/0.05,0,1)`, `x_ch=CORE_CHAMBER/100`.
Модальный вход: `x_exc = HPF1(55 Hz, mid)` (Butterworth 1st order).

### 3.2. Таблицы 16 мод (f при `ADV_BODY_SIZE=1.0`; `f_eff = f / K`, `K∈[0.80,1.25]`)

Формулы `Q_DSP(f, d=ADV_BODY_DAMPING/100)` (2A2, готово к `constexpr` функции):
- мода 0 (`A0`): `Q = clip(6.0 - 2.0*d, 4.0, 6.0)`;
- `180 <= f <= 400`: `Q = clip(7.0 - 3.0*d, 3.8, 7.0)` (сильнее демпфирование коробочной зоны);
- `f < 180`: `Q = clip(8.5 - 3.5*d, 4.5, 8.5)`;
- `400 < f < 550`: `Q = clip(11.0 - 4.5*d, 6.5, 11.0)`;
- `f >= 550`: `Q = clip(16.0 - 8.0*d, 8.0, 16.0)` (открытый верх дерева/воздуха).

В таблицах: `Q@` — при `d=0.45` (default), `a_k` — базовые амплитуды,
`pan_deg` — отклонение при `ADV_SOUNDBOARD_WIDTH=100%`.
Панорама: `θ = clip(45° + width*pan_deg, 27°, 63°)`; для `f_eff < 220 Hz` всегда `θ=45°`;
`gL=cos θ`, `gR=sin θ`. Ниже для справки `θ70` — угол при default width 70%.

#### PIANO
| k | f, Hz | Q@ (range) | a_k | pan_deg | θ70 |
|---:|---:|---:|---:|---:|---:|
| 0 | 112.0 | 5.10 (4.0..6.0) | 0.760 | +0 | 45.0 |
| 1 | 138.0 | 6.92 (4.5..8.5) | 0.900 | +16 | 45.0 |
| 2 | 162.0 | 6.92 (4.5..8.5) | 0.850 | -14 | 45.0 |
| 3 | 188.0 | 5.65 (3.8..7.0) | 0.680 | +18 | 45.0 |
| 4 | 214.0 | 5.65 (3.8..7.0) | 0.700 | -18 | 45.0 |
| 5 | 248.0 | 5.65 (3.8..7.0) | 0.600 | +15 | 55.5 |
| 6 | 278.0 | 5.65 (3.8..7.0) | 0.500 | -12 | 36.6 |
| 7 | 310.0 | 5.65 (3.8..7.0) | 0.500 | +16 | 56.2 |
| 8 | 355.0 | 5.65 (3.8..7.0) | 0.500 | -15 | 34.5 |
| 9 | 405.0 | 8.97 (6.5..11.0) | 0.540 | +17 | 56.9 |
| 10 | 470.0 | 8.97 (6.5..11.0) | 0.620 | -13 | 35.9 |
| 11 | 560.0 | 12.40 (8.0..16.0) | 0.580 | +14 | 54.8 |
| 12 | 690.0 | 12.40 (8.0..16.0) | 0.620 | -16 | 33.8 |
| 13 | 880.0 | 12.40 (8.0..16.0) | 0.620 | +18 | 57.6 |
| 14 | 1180.0 | 12.40 (8.0..16.0) | 0.600 | -14 | 35.2 |
| 15 | 1620.0 | 12.40 (8.0..16.0) | 0.550 | +16 | 56.2 |

#### CELLO (A0 = 92 Hz, chest 138/176 Hz, dense wood modes 198..410)
| k | f, Hz | Q@ (range) | a_k | pan_deg | θ70 |
|---:|---:|---:|---:|---:|---:|
| 0 | 92.0 | 5.10 (4.0..6.0) | 0.950 | +0 | 45.0 |
| 1 | 138.0 | 6.92 (4.5..8.5) | 0.900 | +15 | 45.0 |
| 2 | 176.0 | 6.92 (4.5..8.5) | 0.850 | -13 | 45.0 |
| 3 | 198.0 | 5.65 (3.8..7.0) | 0.620 | +17 | 45.0 |
| 4 | 222.0 | 5.65 (3.8..7.0) | 0.600 | -16 | 33.8 |
| 5 | 250.0 | 5.65 (3.8..7.0) | 0.500 | +14 | 54.8 |
| 6 | 282.0 | 5.65 (3.8..7.0) | 0.450 | -12 | 36.6 |
| 7 | 318.0 | 5.65 (3.8..7.0) | 0.400 | +15 | 55.5 |
| 8 | 358.0 | 5.65 (3.8..7.0) | 0.380 | -17 | 33.1 |
| 9 | 410.0 | 8.97 (6.5..11.0) | 0.360 | +16 | 56.2 |
| 10 | 520.0 | 8.97 (6.5..11.0) | 0.550 | -14 | 35.2 |
| 11 | 660.0 | 12.40 (8.0..16.0) | 0.580 | +18 | 57.6 |
| 12 | 880.0 | 12.40 (8.0..16.0) | 0.600 | -15 | 34.5 |
| 13 | 1180.0 | 12.40 (8.0..16.0) | 0.600 | +13 | 54.1 |
| 14 | 1600.0 | 12.40 (8.0..16.0) | 0.580 | -16 | 33.8 |
| 15 | 2200.0 | 12.40 (8.0..16.0) | 0.520 | +14 | 54.8 |

#### ORGAN (quasi-harmonic pipe modes 96 Hz grid)
| k | f, Hz | Q@ (range) | a_k | pan_deg | θ70 |
|---:|---:|---:|---:|---:|---:|
| 0 | 96.0 | 5.10 (4.0..6.0) | 1.020 | +0 | 45.0 |
| 1 | 192.0 | 5.65 (3.8..7.0) | 0.750 | +14 | 45.0 |
| 2 | 216.0 | 5.65 (3.8..7.0) | 0.620 | -16 | 45.0 |
| 3 | 240.0 | 5.65 (3.8..7.0) | 0.520 | +16 | 56.2 |
| 4 | 264.0 | 5.65 (3.8..7.0) | 0.450 | -14 | 35.2 |
| 5 | 288.0 | 5.65 (3.8..7.0) | 0.400 | +17 | 56.9 |
| 6 | 312.0 | 5.65 (3.8..7.0) | 0.360 | -13 | 35.9 |
| 7 | 336.0 | 5.65 (3.8..7.0) | 0.340 | +15 | 55.5 |
| 8 | 360.0 | 5.65 (3.8..7.0) | 0.320 | -17 | 33.1 |
| 9 | 384.0 | 5.65 (3.8..7.0) | 0.300 | +14 | 54.8 |
| 10 | 432.0 | 8.97 (6.5..11.0) | 0.360 | -16 | 33.8 |
| 11 | 576.0 | 12.40 (8.0..16.0) | 0.580 | +18 | 57.6 |
| 12 | 768.0 | 12.40 (8.0..16.0) | 0.620 | -15 | 34.5 |
| 13 | 1152.0 | 12.40 (8.0..16.0) | 0.640 | +13 | 54.1 |
| 14 | 1536.0 | 12.40 (8.0..16.0) | 0.620 | -17 | 33.1 |
| 15 | 2304.0 | 12.40 (8.0..16.0) | 0.580 | +15 | 55.5 |

### 3.3. TPT/ZDF SVF (точна та же формула идёт в SSE2)
`g=tan(π f/sr)`, `r=1/Q`, `b1=1/(1+g(g+r))`, `b2=g*b1`, `b3=g*b2`;
`v=u-s2`, `y_bp=b1*s1+b2*v`, `y_lp=s2+b2*s1+b3*v`, `s1=2*y_bp-s1`, `s2=2*y_lp-s2`.
В Python-эталоне для скорости использован эквивалентный биквад:
`H_bp(z) = b2(z²-1)/(z² + 2(b3-b1) z + (-1+2b1+2b3))` (совпадает с SVF до машинной точности).

### 3.4. Модальный выход, A0, taper и anti-boxiness guard
- `a0_gain_db = -0.5 + 5*x_ch`; `a'_0 = a_0 * 10^(a0_gain_db/20) * (0.35 + 1.30*fhole)`;
- `c_k = a'_k / sqrt(Q_k)`; `G_ch = r_c * 10^((-30 + 30*x_ch)/20)` (на `[0,0.05]` fade-to-zero);
- `modal_L = G_ch Σ c_k gL_k y_bp,k`, `modal_R = G_ch Σ c_k gR_k y_bp,k`;
  `y_pre = direct + modal`; при `CORE_CHAMBER=0` вклад деки строго `0.0` (2A: `0.0`).
- **Dynamic Anti-Boxiness Guard** (`_anti_boxiness_guard`, обязательный элемент 2B):
  полоса Butterworth-2 BPF `180–400 Hz` (отдельно L/R), stereo-linked RMS-детектор
  `p=0.5*(bL²+bR²)`, attack `30 ms`, release `150 ms`; `threshold=-20 dBFS`, `ratio=2.0`,
  `slope=0.5`, `max_gr=5.0 dB`; `gr += k*(target-gr)`; `gain=10^(-gr/20)`;
  `out = y + band*(gain-1)` (при `gr=0` выход побитово равен `y`). Назначение: на реальном
  баритоне EDA уже `40–55%` энергии в 180–400 гц; guard срезает «волчьи» пики и обеспечивает
  хроматический разброс `<=4.5 dB` (2A2 худшее `4.437 dB`,
  Ch100 PIANO/CELLO/ORGAN = 4.246/4.307/4.123 dB).
- **Semi-hollow feedback:** `s(x)=x²(3-2x)`, `fb_db=-30+24*S(x_ch)`, `r_c=(x/0.05)` clip,
  `g_fb = min(r_c * 1.6 * 10^(fb_db/20) * bloom, 0.88)` (2A2 max `0.8019` при 100%).
  Ветвь: BPF Butterworth-2 `220–1400 Hz` (sos, состояние zi между блоками),
  задержка `D=round(0.0055*sr)` сэмплов (блочная обработка блоками длины D: `v = y_pre + prev_fb`),
  `tanh` через `adaa1_tanh(w, g=1, b=0)`, RMS-лимитер петли: при `rms > 10^(-14/20)=0.1995`
  `target_lim = min(1, 0.92/g_fb * 0.1995/rms)`, attack 4 ms / release 80 ms, линейная рампа
  внутри блока; `fb_block = g_fb * g_ramp * s`; `y_out = y_pre + fb_block`.
  Устойчивость 2A2: импульс 0 dBFS + 10 s white noise @ max: pre-peak `+1.807 dBFS` (<=+6),
  post `-0.144 dBFS` (<=-0.09), `0` NaN/Inf, DC `-83.78 dBFS` (<-70).
- **Mid anchor:** `mid=0.5*(L+R)`, `side=0.5*(L-R)`; Side пропускается через каскад
  LR-4 + LR-4 + LR-2 highpass (Butterworth-2 ×2 + Butterworth-1, суммарно 10-й порядок,
  60 дБ/окт) на частоте `ADV_SUB_ANCHOR_HZ` (клип 60..180). При `r_c=0` anchor bypass.
  (Для канала с уже mono-excitation боковой канал ниже 120 Гц дополнительно подавляется
  центрированием мод `<220 Hz`.)

---

## 4. Решение по `SYS_MIX` (когерентный линейный кроссфейд)

Измерено в 2A/2A2 при `SYS_MIX=50%` на активном `WARMTH+CHAMBER` (P1, `Cm(add9)`):

| Закон микса | RMS, dBFS | Δ к линейному | Вывод |
| :--- | ---: | ---: | :--- |
| Линейный `(1-m) dry + m wet` | `-23.347` | `0.000 dB` | **принят в 2B** |
| Равномощный `cos/sin` | `-20.337` | **`+3.010 dB`** | паразитный горб на 50% при коррелированных dry/wet (`corr=0.7663`) |

**Решение для 2B:** использовать когерентный линейный кроссфейд
`mixed = (1 - m)*trimmed + m*wet` (при `m=0` — dry, `m=1` — wet, без скачка громкости).
Опционально в 2B: задержать dry в миксе на 4 сэмпла (фазовая задержка HIIR up+down),
чтобы убрать высокочастотную гребёнку на промежуточных положениях ручки; при `m=1`
и в hard-bypass это не влияет.

---

## 5. Базовые пресеты 2A (готовые значения `ParameterSnapshot`)

Все неактивные параметры — default; `CORE_CHAMBER_ON=1`, `CORE_AETHER_ON=1` (в 2B
AETHER ещё stub, но контракт сохраняется), `SYS_MIX=100`, `SYS_OUTPUT=0`.

| Пресет | VOICING | WARMTH | CHAMBER | HAMMER | BIAS | OPTO | SIZE | DAMP | FHOLE | FB | WIDTH | ANCHOR | OPTO_POS |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| P1_Concert_Grand | PIANO | 55 | 45 | 30 | 45 | 35 | 1.00 | 45 | 55 | 10 | 70 | 110 | Post |
| P2_Intimate_Felt | PIANO | 65 | 25 | 80 | 40 | 25 | 0.96 | 55 | 40 | 5 | 50 | 110 | Post |
| P3_Solo_Cello | CELLO | 70 | 60 | 45 | 45 | 45 | 1.00 | 42 | 65 | 15 | 65 | 110 | Post |
| P4_Opera_Baritone | CELLO | 75 | 55 | 40 | 65 | 55 | 1.02 | 45 | 55 | 15 | 60 | 110 | Post |
| P5_Cathedral_Organ | ORGAN | 60 | 70 | 35 | 45 | 60 | 1.00 | 40 | 55 | 20 | 80 | 110 | Post |
| P6_Monolith_Bloom | CELLO | 65 | 70 | 40 | 55 | 45 | 1.05 | 40 | 55 | 45 | 100 | 110 | Post |

---

## 6. Раскладка C++20 / SSE2 для 2B

### 6.1. `src/dsp/warmth_stage.h`
```text
class WarmthStage {
  // stable 2-channel state
  float feltS_[2]; float env_[2]; float envPk_[2]; float dcX_[2], dcY_[2];
  hiir::Upsampler2xSse<10> up_[2];
  hiir::Downsampler2xSse<10> down_[2];
  float adaPrev_[2]; // per channel x[n-1] at 2x
  // opto (Stage 2): double/float grFast_, grSlow_, env_, depthDb_, coefficients
  void prepare(double sr); // set HIIR coefs 125 dB list, compute k_a/k_r/k_pk/DC R
  void reset() noexcept;   // clear all states
  void processStage1(float* L, float* R, int n, const ParameterSnapshot&, const WarmthTuning&) noexcept;
  void processOpto(float* L, float* R, int n, const ParameterSnapshot&) noexcept;
};
```
- Отдельные `Upsampler2xSse/Downsampler2xSse` на канал (или общий 2-канальный экземпляр с
  interleaved-обработкой); коэффициенты — `static constexpr double kHiir125dB[10]`.
- Hammer Felt: скалярный per-sample цикл (2 канала), `expf` для коэффициента `a` можно
  вычислять один раз на блок при постоянном `fc` или per-sample `expf` (2 канала ×3 exp —
  ~15 тактов/сэмпл; допустимо, но можно использовать приближение `a≈x/(1+x)` с ревизией
  точности); состояния `s`, `env`, `env_pk` — `float`/`double` по вкусу, без аллокаций.
- ADAA1: векторизуется по каналам (2 float в `__m128` или скалярно); `F1` через
  `std::abs`, `std::log1p(std::exp(-2*az))`, `eps=1e-5f`, clamp ±16.
- Opto T4B: скалярный linked-цикл по стерео; `10^` заменяется на `exp(x*0.11512925f)`.
- `WarmthStage` не знает о JUCE/APVTS, использует `ParameterSnapshot` и `ScopedNoDenormals`
  на уровне `VesperaEngine::process`.

### 6.2. `src/dsp/chamber_stage.h`
```text
struct alignas(16) ChamberVoicingTable {
  float freqs[16]; float amps[16]; float panDeg[16];
};
static constexpr ChamberVoicingTable kVoicings[3] = { /* таблицы §3.2 */ };

// 4 режима SVF упакованы по 4 моды в __m128:
struct ChamberModes {
  __m128 s1[4], s2[4];       // состояния
  __m128 g[4], r[4], b1[4], b2[4], b3[4]; // коэффициенты (пересчёт в prepare/при смене)
  __m128 cL[4], cR[4];       // c_k * cos(theta_k), c_k * sin(theta_k)
};
// per sample:
for (int v=0; v<4; ++v) {
  __m128 u = _mm_set1_ps(xExc);
  __m128 vv = _mm_sub_ps(u, s2[v]);
  __m128 ybp = _mm_add_ps(_mm_mul_ps(b1[v], s1[v]), _mm_mul_ps(b2[v], vv));
  __m128 ylp = _mm_add_ps(s2[v], _mm_add_ps(_mm_mul_ps(b2[v], s1[v]), _mm_mul_ps(b3[v], vv)));
  s1[v] = _mm_sub_ps(_mm_add_ps(ybp, ybp), s1[v]);
  s2[v] = _mm_sub_ps(_mm_add_ps(ylp, ylp), s2[v]);
  accL = _mm_add_ps(accL, _mm_mul_ps(cL[v], ybp));
  accR = _mm_add_ps(accR, _mm_mul_ps(cR[v], ybp));
}
// горизонтальное суммирование accL/accR -> modalL/modalR (2 скалярных суммы)
```
- 4×`__m128` на 16 мод; та же упаковка используется для обновления коэффициентов;
- Direct path formant EQ — 3–4 биквада на mono mid (скалярно SSE2 `__m128` по каналам не нужен);
- Dynamic Anti-Boxiness Guard — 2 BPF-биквада (L/R) + linked envelope; может быть скалярным
  (6–10 тактов/сэмпл); BPF `180–400 Hz` состояние `sosfilt` в `float`;
- Feedback: блочная обработка блоками `D = round(0.0055*sr)` (≤528 при 96k), BPF sos 220–1400,
  `adaa1` скалярный по каналам, `prevFb[2][MAX_D]` (`MAX_D=1024`), RMS-лимитер и рампа
  внутри блока; 0 аллокаций (буфер фиксированного размера);
- Mid anchor: Side-канал LR4+LR4+LR2 биквады (3×2 секции, хранить `float` состояния);
- Все коэффициенты пересчитываются из `sampleRate` в `prepare()`; никаких `tan`/`sin` в
  `processBlock`, кроме заранее посчитанных таблиц и плавных smoother'ов (5–15 ms).

### 6.3. CPU-бюджет 2B (оценка, SSE2, без AVX2)
| Модуль | Векторные/скалярные операции | Такты/сэмпл (stereo @48k) | RTF@48k |
| :--- | :--- | ---: | ---: |
| Hammer Felt + micro-comp (2ch) | ~30 scalar + 3 exp | 55–70 | 0.0010–0.0012 |
| 2× HIIR up/down + ADAA1 (2ch) | 10 allpass ×2 paths ×2 + ADAA | 60–80 | 0.0010–0.0013 |
| Opto T4B linked | ~20 scalar | 15–20 | 0.0003 |
| 16-mode SVF (4×SSE2) + pan | 40 vector ops | 50–60 | 0.0009 |
| Direct EQ + HPF55 + Guard + Anchor | ~25 scalar | 25–35 | 0.0005 |
| Feedback branch (block) | амортизировано | 10–15 | 0.0002 |
| **Итого Полюс A ч.1** | — | **~220–280 тактов/сэмпл** | **~0.0035–0.0045** |
| @96 kHz (бюджет `RTF < 0.030`) | — | те же на сэмпл | **~0.004–0.006** |

Запас >3× до полного бюджета `RTF < 0.015 @48k` / `<0.030 @96k` (с учётом будущих
`STRINGS/ML/AETHER`). Hibernation/RT-alloc дадут `>=3×` и `0` аллокаций (как 1B).

---

## 7. Обязательные гейты Фазы 2B (перенос 2A2)

1. `warmth_adaa1_snar_gt_70db`: alias-SNAR `>70 dB` на свипе (2A2: `80.482 dB`), H2/H3 в коридорах (`-23.93/-29.82 dB`).
2. `chamber_chromatic_spread_le_4p5db`: все 3 voicing × chamber/default/P1..P6 `<=4.5 dB` (2A2: `4.437`).
3. `feedback_stability_and_dc`: импульс 0 dBFS + 10 s white noise @ max → 0 NaN/Inf, pre `<=+6`,
   post `<=-0.09 dBFS` (2A2 `+1.807` / `-0.144`), DC `< -70 dBFS` (2A2 `-83.78`).
4. `mono_compat_and_sub_anchor`: coloration `<1.5 dB`, Side `<120 Hz <= -40 dB` (2A2 `0.0194 dB`, `-50.01 dB`).
5. `zero_percent_clean_bypass`: `CORE_WARMTH=0 && CORE_CHAMBER=0` → unity `<1e-5` (2A2 `0.0`);
   `CORE_CHAMBER=0` → вклад деки `0.0`.
6. `multi_sr_invariance`: 44.1/48/96 kHz → 1/3-окт 40–14000 Hz `<1.0 dB` (2A2 sweep `0.016`/`0.076`,
   Kasper 04 active `0.010`/`0.021`).
7. `dead_control_14_of_14`: все 14 активных параметров меняют выход `>1e-3` (2A2 min `0.002509`).
8. Перцептивные гейты 2A: `sharpness <1.80`, `roughness <=0.45`, `fluctuation <0.25`,
   `voicing_distinct >1.5 dB`, `tristimulus_body_shift T2 рост` — сохранить на боевых бинарниках.
9. Регресс 1B: `rt_alloc_zero`, `null_test_bitexact`, `silence_sweep_lt_minus120`,
   `hibernation_ge_3x`, `limiter_ceiling_ok`, `ui_snapshot_960x720_nonblank`,
   `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`,
   `no_modal_loops_in_vst3`, Windows VST3 `0` MinGW DLL/3 экспорта/stripped + системный деплой.
10. `vespera_cli` должен поддержать профили 2A/2A2 (P1..P6 / пресеты) и выдать числовой JSON
    с теми же полями, что `validation_iter_2a2.json`, для аудита C++ vs Python.
11. `my_di_clarity_no_dulling`: на 8 реальных треках G1/G2 × P1..P6 `sharpness_wet >= 0.95*sharpness_dry`,
    `centroid_wet >= 0.90*centroid_dry`, `sharpness_wet < 1.80`, `roughness_wet <= 1.25*roughness_dry + 0.01`.
12. `my_di_body_clean_and_halo`: относительно 2A доля полосы `180–400 Hz` снижена (2A2 `-3.8..-11.6 п.п.`, среднее `-6.2 п.п.`), медиана vs dry `<= +2 п.п.`,
    `70–180 Hz` не падает, средний Side/Mid `> -30 dB`; `my_di_mono_compat_and_sub_anchor`:
    coloration `<1.5 dB`, Side `<120 Hz <= -40 dB`; `my_di_voicing_distinct`: медиана пар `>1.5 dB`.
