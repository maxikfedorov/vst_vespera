# RFC 4B — Боевая реализация `AETHER` (C++20 / SSE2, Полюс B) + CPU-бюджет полного 4-модульного движка

Статус: **Фаза A → контракт для Фазы B (`4B`)**. Источники: `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`
(§1.1, §3.7, §4, §6), `docs/PARAMETER_REGISTRY.md` (14 параметров Полюса B/маршрутизации),
`src/scripts/proto_aether_4a.py`, `src/scripts/validate_iter_4a.py`,
`docs/iterations/iter_4a/plots/validation_iter_4a.json` (15 PASS / 0 FAIL).

Границы `4B`: `48` APVTS ID заморожены; `src/dsp/` без JUCE/APVTS/файлового I/O; строгие SSE2-флаги
`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX2/native); ноль аллокаций,
мьютексов и syscalls в `processBlock`; `ScopedNoDenormals` (MXCSR FTZ+DAZ) на входе.
В `4A` боевой C++ и `CMakeLists.txt` не изменялись.

---

## 1. Архитектурная стыковка в `VesperaEngine` и параметры

Сигнальный граф `4B` (полный 4-модульный тракт):

```text
Input Trim (stereo)
 ├─► ML Harmony Brain sidechain (0 ms) → g_str[12], damper_gate @100 Hz
 ├─► [1] WARMTH Stage 1 → (Pre Opto T4B)
 ├─► [3] STRINGS (direct + to_chamber)
 ├─► [2] CHAMBER BODY → (Post Opto T4B)
 ├─► Routing (ADV_ROUTING_MODE):
 │     Serial            : PoleA → AETHER, output = PoleA + send·wet(PoleA)
 │     Parallel          : AETHER receives raw Input Trim, output = PoleA + send·wet(dry)
 │     Strings → Aether  : AETHER receives STRINGS layer, output = PoleA + send·wet(strings)
 ├─► [4] AETHER
 │     transient suppressor (0 ms) → pre-delay → 4-stage lattice dispersion
 │     → N=16 FWHT FDN with passive 2-shelf T60(f), hidden 8-line modulation,
 │       CFWR-ADAA1 shimmer, Smart Piano Damper
 │     → orthogonal 2+2 output taps → Mid-anchor → DC block 20 Hz
 │     → output air tilt shelf (neutral at default sheen/shimmer/air)
 ├─► SYS_MIX (когерентный линейный кроссфейд) → SYS_OUTPUT → SafetyLimiter(-0.1 dBFS)
```

### 1.1. 14 параметров `4B` и таперы (точно как в `proto_aether_4a.py`)

| Параметр | Диапазон / default | Формула в прототипе |
| :--- | :--- | :--- |
| `CORE_STRETCH` | `0.5..12 s`, `4.0` | `T_air = value` (секунды; knob `%`: `0.5·24^x`) |
| `CORE_SHEEN` | `0..100`, `45` | `sheen = (x/100)^2.2`; `alpha = (0.02+0.06·sheen)·shimmer_x`; output air tilt |
| `CORE_PEDAL` | `0..100`, `40` | `r_p=clip(x/0.05,0,1)`, `S=x²(3−2x)`, `send_db=−24+24·S`, `send=r_p·10^(send_db/20)`, `damper_depth_eff=r_p·S·depth/100`, `freeze_pedal=r_p·S·clip((x−0.85)/0.15,0,1)` |
| `CORE_AETHER_ON` | `OFF/ON`, `ON` | OFF → wet = 0, routing returns Pole A без изменений |
| `ADV_AETH_TRANSIENT_CUT` | `0..100`, `75` | глубина 2-band suppressor `depth=cut/100` |
| `ADV_AETH_LOW_DECAY` | `0.3..2.0 s`, `0.7` | `T_low_eff=max(0.18, 0.59·low_decay)` (калибровка октавы 125 Гц) |
| `ADV_AETH_AIR_FREQ` | `1200..5000 Hz`, `2200` | перегиб low-shelf в петле + член `0.0015·(air−2200) dB` в output air tilt |
| `ADV_AETH_CFWR_SHIMMER` | `0..100`, `35` | `shimmer_x=x/100`; множитель `alpha` и output halo tilt |
| `ADV_AETH_DISPERSION` | `0..100`, `60` | `g_stage = 0.30+0.42·depth + [0, .015, −.010, .020]` |
| `ADV_AETH_PREDELAY_MS` | `0..60 ms`, `22` | целая задержка `round(ms·sr/1000)`, 0 ms при 0 |
| `ADV_AETH_DAMPER_DEPTH` | `0..100`, `65` | `damper_depth_eff = r_p·S·(depth/100)` |
| `ADV_AETH_MOD_DEPTH` | `0..100`, `35` | `g_mod = 0.5 + 0.18·mod_x²·sin(2π f_LFO t+φ)` (8 линий) |
| `ADV_AETHER_LATCH` | `Latch/Momentary Freeze` | `Momentary` + ON Aether → Freeze (вход FDN заглушён, `g_loop→0.9997`) |
| `ADV_ROUTING_MODE` | `Serial/Parallel/Strings→Aether` | выбор входного сигнала AETHER и базы dry |

`CORE_PEDAL ∈ [0,5%]` — линейная рампа `r_p` к точному нулю: при `0%` `send_amp==0`, wet-выход
побитово `0.0`; `SYS_MIX`/`SafetyLimiter` остаются в движке.

---

## 2. Точные формулы `src/dsp/aether_stage.h`

### 2.1. 0-ms 2-band Transient Suppressor

- Фазокогерентный 1-полюсный кроссовер `fc=1.5 kHz`: `lp[n]=lp[n−1]+α(x−lp)`,
  `hi=x−lp`, `α=1−exp(−2π·1500/sr)`; `lo+hi == x` побитово до округления.
- 2 независимых пиковых детектора на полосу (fast/slow attack/release):
  Low-Mid: fast `1.5/25 ms`, slow `25/120 ms`, `γ=1.2`, `floor=0.25`;
  High: fast `0.4/18 ms`, slow `35/140 ms`, `γ=2.0`, `floor=0.06`.
- `g_tr = clip((E_slow+ε)/(E_fast+ε))^γ`, сглаживание `1 ms`, `g_app = 1 − depth·(1−g_tr)`,
  `y = g_app,lo·lo + g_app,hi·hi`.
- Проверка 4A: 12 ms HF-вспышка над тоном 330 Гц при `cut=75%` → early HF `−9.942 dB`,
  late tonal ratio `1.000`; wet `synth_pluck_impulse` → Tail SFM `4e−6`, HNR `15.924 dB`.

### 2.2. Pre-delay, plate dispersion, hidden modulation — только lattice allpass

- Pre-delay: кольцевой буфер на `max 60 ms` (моно send после downmix `0.5(L+R)`).
- Plate dispersion: 4 каскада `[y;u]=[[g,√(1−g²)],[√(1−g²),−g]]·[x;u_{n−M}]`,
  задержки `[113,197,331,557]` (масштаб `sr/48000`), `|H(e^{jω})|=1` на сетке до `1e−15`.
- Hidden modulation: 8 из 16 линий, `M_i = [43,47,53,59,61,67,71,73]·sr/48000`,
  `f_LFO=[0.13,0.17,0.19,0.23,0.29,0.31,0.37,0.41] Hz`, фазы `k·2.399963`.
  `g_n=0.5+0.18·mod_x²·sin(...)`; максимум при `mod=100%`: `Δτ≈0.244 ms`,
  pitch deviation `≈1.09 cent` (`Δτ·2π·0.41`), при дефолте 35% — существенно мягче.
  Каждый сэмпл матрица ортогональна → энергосохраняющая модуляция, без хоруса
  (`Fluctuation` worst `0.144 Vacil < 0.25`).

### 2.3. N=16 FWHT FDN и пассивный инвертированный `T60(f)`

- Длины при 48 kHz: `[1399,1511,1627,1759,1901,2039,2179,2333,2477,2633,2791,2953,3119,3271,3413,3547]`
  (все простые, взаимно простые); для другого `sr` — `nextPrime(round(L_i·sr/48000))`.
- Матрица `U=H_16/4` (FWHT in-place, 4 стадии); `||U^T U−I||_F=0.0`.
- Три пассивных фильтра в петле каждой линии (sample-rate-invariant matched-Z):
  1. **Low shelf 180 Hz** (1-й порядок): `ωc=2π·180/sr`, `zp=e^{−ωc}`, `zz=e^{−G_lo·ωc}`,
     `k=G_lo(1−zp)/(1−zz)`, `H=(k−k·zz·z⁻¹)/(1−zp·z⁻¹)`;
     `G_lo = g(T_low_eff)/g_base`, `T_low_eff=max(0.18,0.59·ADV_AETH_LOW_DECAY)`.
  2. **Air pivot low shelf** на `ADV_AETH_AIR_FREQ`: тот же `mz_low_shelf` с
     `G_mid=g(T_mid)/g_base`, `T_mid=max(0.24,0.93·T_air)` (формирует инвертированный подъём
     `500/1k → 2k/4k`, `Treble Ratio >1.15`).
  3. **High shelf 10.5 kHz** (2-й порядок, matched-Z): аналоговый прототип
     `H(s)=(p·s²+√p·(ω0/Qz)s+ω0²)/(s²+(ω0/Qp)s+ω0²)`, `Qp=Qz=1/√2`, `ω0=2π·10500`;
     корни отображаются `z=exp(s/sr)`, цифровой biquad нормируется на DC=1.
     Коэффициент `p` находится бисекцией (40 итераций) из условия `|H_high(16 kHz)|=0.530`
     независимо от `sr`.
- Калибровка затухания: `g(T)=10^{−3·l_eff/(T·sr)}`, `l_eff = L_i + M_i/3` для 8
  модулируемых линий; целевой `g(T_air·0.920)` калибруется 10 итерациями по `|H_high(4k)·H_air(4k)|`,
  чтобы октавный `T60(4k)` попадал в `CORE_STRETCH` (`7.37 s` при `8 s`).
  `g_base ∈ [0.9425,0.9828]`; `g_damp = g(T60_DAMP=0.18 s)`.
  После расчёта проверяется `max_{ω,i}|g_base·H_low·H_air·H_high| ≤ 0.9997`
  (факт 4A: `0.976208`, worst line `0.976208`) и при превышении `g_base/g_damp` масштабируются.
- Smart Damper в петле: `d(n)=damper_gate[n]·damper_depth_eff`,
  `g_eff,i(n)=g_base,i·exp(d(n)·(ln g_damp,i − ln g_base,i))` (строго `≤ g_base < 1`).
  Freeze: `g_eff=0.9997` и main send = 0 (loop state продолжает циркулировать).

### 2.4. CFWR-ADAA1 shimmer (полосовой сайдчейн внутри петли)

- Сайдчейн: моно-проекция состояния `s_mid=Σ c_L,i·raw_i` → HP 1-полюс `450 Hz` →
  LP 1-полюс `4200 Hz` (граница полосы строго `450 Hz..4.2 kHz`).
- Мягкий rectifier `f(x)=√(x²+ε²)−ε`, `ε=0.005` (C1 в нуле, `|x|` с точностью 0.5% FS),
  ADAA1: `F(x)=0.5(x√(x²+ε²)+ε²·asinh(x/ε))−εx`,
  `y_adaa=(F(x_n)−F(x_{n−1}))/(x_n−x_{n−1})`, при `|Δx|<1e-12` — среднее `f`.
- DC-block `120 Hz`: `R=e^{−2π·120/sr}`, `y[n]=y_adaa[n]−y_adaa[n−1]+R·y[n−1]`.
- Микро-инжекция: `α=(0.02+0.06·sheen)·(ADV_AETH_CFWR_SHIMMER/100)`, `b_shim=α/√16`
  во все 16 линий (аддитивно main injection), без питч-шифтера и без гранулярных отражений.
- **Anti-alias:** прототипный эталон `cfwr_adaa1_process` использует 2× oversampling вокруг
  ADAA1 (эквивалент `HIIR<8>` half-band 2× из `WarmthStage`); alias-SNR на тоне 505 Гц
  `66.68 dB > 65 dB` (naive rectifier `48.57 dB`). В `4B` CFWR-ADAA1 выполняется на 2×
  частоте через `HIIR<8>` (см. CPU-бюджет §4.3).

### 2.5. Ортогональный стерео-выход, Mid-anchor, output tilt

- Базис `c_L` (чётные линии), `c_R` (нечётные), `||c_L||=||c_R||=1`, `c_L·c_R=0`.
  Дополнительный ортонормированный комплемент `c_L2` (чётные `+−+−…`), `c_R2` (нечётные `+−+−…`).
- Итоговые коэффициенты: `c_L' = c_L + g(c_L2+c_R2)`, `c_R' = c_R + g(−c_L2+c_R2)`,
  `g=0.50`; ортогональность `c_L'·c_R'=0` и равенство норм точные.
  `c_L2` фильтруется HPF 4-го порядка `16 kHz` (pure Side trim — снижает IACC, не меняя
  полосу mono-compat `<14 kHz`), `c_R2` — HPF 4-го порядка `22 kHz` (common trim у Nyquist).
- **Mid-anchor:** Side `S=0.5(L−R)` пропускается через 4-й порядок Butterworth HPF на
  `MID_ANCHOR_HZ=3200 Hz`, Mid не меняется, `L=M+S_hp, R=M−S_hp`.
  В 4A это даёт `Side<120 Hz = −93.3 dB` (при требовании `≤ −40 dB`) и
  `mono coloration = 1.455 dB < 1.5` при `IACC_late = 0.3441`. Усиленный (выше 120 Гц)
  anchor — сознательный компромисс против утечки LP4-метрики; см. вопрос Архитектору §6.
- Output DC-block 20 Hz (2-й порядок Butterworth) → `−120.9 dBFS` DC на stress-тесте.
- Output air tilt: 1-й порядок high shelf на `3.5 kHz`, `gain_dB = 8·(sheen−SHEEN0) +
  4·(shimmer_x−0.35)·(0.3+0.7·sheen) + 0.0015·(air_hz−2200)`, `SHEEN0=0.45^{2.2}`.
  При дефолтных `SHEEN=45`, `SHIMMER=35`, `AIR=2200` `gain_dB=0` → фильтр побитово
  тождественен; при этом `CORE_SHEEN / CFWR_SHIMMER / AIR_FREQ` дают dead-control > `1e-3`.
- Выходной gain `OUTPUT_GAIN=12.0` (баланс wet/dry и stress peak); `CORE_PEDAL=0`
  отключает wet до точного `0.0`.

### 2.6. Smart Piano Damper

- Вход: `damper_gate` из `ML Harmony Brain` @100 Hz; в `prepare`/`processBlock` —
  линейная интерполяция к audio-rate + скользящее среднее 10 мс (без ступенек кадров).
- Тест 4A `Em→F#maj7`, `STRETCH=10 s`, `PEDAL=70%`, `DAMPER_DEPTH=65%`, старый хвост
  обрезан на 2.5 s: damped `−21.96 dB` / 180 ms vs undamped `−1.14 dB` → **extra `20.82 dB`**;
  click ratio `1.002` (≤2.5), non-finite `0`, gate active `210 ms`.
- Freeze-latch и `CORE_PEDAL>85%`: main send = 0, loop gain `0.9997`; из тишины выход
  строго `0.0` (finite). В stress-тесте без Freeze при `PEDAL=40%`, `STRETCH=12 s`,
  `SHEEN=100%`, `SHIMMER=100%`, `MOD=100%`, `DISPERSION=100%`:
  impulse 0 dBFS + 10 s white noise 0 dBFS → peak `−2.69 dBFS ≤ +6`, DC `−122.0 dBFS`,
  `0` NaN/Inf.

---

## 3. Выбор `N=8` scattering vs `N=16` FWHT

| Метрика (STRETCH=8 s, 48 kHz) | N=16 FWHT | N=8 2-stage Velvet/Hadamard | Вывод |
| :--- | ---: | ---: | :--- |
| `max abs H_loop` | `0.976208` | `0.976208` | пассивны оба |
| `||U^T U−I||_F` | `0.0` | `3.29e−16` | оба ортогональны |
| EDC residual std (−5..−35 dB) | **`0.1343 dB`** | `0.1500 dB` | N16 глаже |
| `EDT/T30` | **`0.8503`** | `0.8242` (FAIL `<0.85`) | только N16 проходит |
| `mono coloration` | **`1.455 dB`** | `1.551 dB` (FAIL `≥1.5`) | только N16 проходит |
| `IACC_late` | `0.3441` | `0.3229` | оба в [0.15,0.35] |
| `T60(4k)` / `T60(16k)` | `7.367 / 1.356 s` | `7.392 / 1.276 s` | эквивалентно |
| Относительная стоимость петли (ops proxy) | `1.00` | `0.62` | N8 экономит ~38% |

**Решение: `N=16` FWHT.** N=16 даёт более гладкий хвост (на 11% ниже EDC residual), проходит
EDT/T30 и mono coloration; N=8 не проходит два обязательных гейта, поэтому экономия 38%
loop-операций не оправдана. В `4B` N=16 реализуется как 4×`__m128` (4 линии на вектор).

---

## 4. План CPU-бюджета `4B` (полный 4-модульный `VesperaEngine`)

### 4.1. Факт `3B` (точка отсчёта)

`--multi-sr-test` 3B (минимум 5 прогонов, block 512):

| Стадия | RTF @48 kHz | RTF @96 kHz | Бюджет 4B |
| :--- | ---: | ---: | ---: |
| `WarmthStage` Stage 1 | `0.00293` | ~`0.0059` | `≤0.00280` |
| `STRINGS` (24 волн.) | `0.00366` | ~`0.0073` | `≤0.00330` |
| `ML Harmony Brain` | `0.00185` | ~`0.0020` | `≤0.00170` |
| `CHAMBER + Opto + limiter + overhead` (остаток full) | `0.00407` | ~`0.0100` | `≤0.00300` |
| **AETHER (новый)** | — | — | **`≤0.00220`** |
| **Полный движок** | **`0.01251`** | **`0.02520`** | **`<0.0150 / <0.0300`** |

Цель `4B`: сумма `≤0.0130 @48k` / `≤0.0260 @96k` с запасом ≥`0.002` / ≥`0.004` до потолка.
`3B` уже почти у потолка (`0.01251` vs `0.015`), поэтому **без оптимизаций остальных стадий
новый модуль не помещается**: `0.01251+0.00220=0.01471` (запас 0.00029 — слишком мало для
джиттера контейнера/Windows). Обязательна программа удержания CPU ниже.

### 4.2. Раскладка `src/dsp/aether_stage.h` (0 аллокаций в `processBlock`)

```cpp
struct alignas(64) AetherStage {
    // prepare(sr): один раз выделяет/инициализирует, коэффициенты считаются здесь.
    // Буферы линий: ПАКОВАННЫЙ массив (не N×maxL), сумма L_i при 48k = 38 952 float = 152.2 KiB;
    // при 192k ~ 609 KiB (выделяется в prepare, не resizing в processBlock).
    std::vector<float> lineBuf_;          // [sum L_i], per-line offset_
    std::vector<float> lineState_;        // 3 filters ×16: состояния (float/__m128)
    std::vector<float> modBuf_;           // sum M_i = 474 float (48k) = 1.9 KiB
    std::vector<float> dispBuf_;          // [113+197+331+557] = 1198 float = 4.7 KiB
    std::vector<float> preBuf_;           // 2880 float @48k (60 ms) = 11.5 KiB
    // Пост-фильтры: Side HPF(4) 2 biquad, DC-block 1 biquad, air shelf 1 pole,
    // deco HPF(4) 2×2 biquad; transient env 4 пары attack/release ×2 канала.
    alignas(16) float ga[16], gd[16], gl[16], gmid[16];
    alignas(16) float lowB0[16], lowB1[16], lowA1[16];
    alignas(16) float airB0[16], airB1[16], airA1[16];
    alignas(16) float hiB0[16], hiB1[16], hiB2[16], hiA1[16], hiA2[16];
    alignas(16) float cL[16], cR[16], cL2[16], cR2[16];
    uint32_t frame_ = 0; double sr_ = 48000.0;
};
```

- **Память @48k:** линии `152 KiB` + модуляция `2 KiB` + дисперсия `5 KiB` + pre-delay `12 KiB`
  + состояния/коэффициенты `< 4 KiB` ≈ **175 KiB** (помещается в L2 256 KiB рабочей станции;
  при 96k ~330 KiB — streaming-friendly). В `processBlock` — только чтение/запись этих
  массивов, никаких `new/vector::resize`.
- **SSE2-векторизация:** 16 линий = `4×__m128` для `low/air/high` фильтров и FWHT;
  FWHT 4 стадии на 4 векторах (`addps/subps`, без перестановок между векторами кроме
  финального масштаба `×0.25`); выходные 4 проекции `cL,cR,cL2,cR2` считаются как 4×4
  dot-products (`mulps/addps`, горизонтальная сумма `movhlps/addps`); pre-delay и линии —
  скалярные кольцевые индексы; LFO — таблица `sin` 1024 float (без `libm`), `sqrt` для
  `√(1−g²)` — `_mm_sqrt_ps` по 4 линии; transient suppressor — SSE2 по 4 полосам/каналам;
  CFWR — `HIIR<8>` 2× upsample → ADAA1 → 2× downsample (см. §4.3), DC-block scalar.
- **Порядок в `processBlock`:** `ScopedNoDenormals scoped;` → transient (0 ms) → pre-delay →
  dispersion → FDN loop (16 линий; `damper_gate` из ML, уже сглаженный) → combine → Mid-anchor →
  DC-block → output air shelf → `wet *= send_amp` (`0` при `CORE_PEDAL=0`) → `SYS_MIX` →
  `SYS_OUTPUT` → `SafetyLimiter`.
- `prepare(sr)`: пересчёт `delays=nextPrime(round(L_i·sr/48000))`, `coeff` matched-Z,
  бисекция `p` для `|H_high(16k)|=0.530`, 10 итераций калибровки `g_base` (см. §2.3),
  проверка пассивности `max|H|≤0.9997` (debug assert), заполнение `alignas(16)` таблиц.

### 4.3. Оценка стоимости AETHER и конкретные оптимизации для гарантии `<0.015 / <0.030`

**Бюджет AETHER @48k: `≤0.00220 RTF`** (≈ `105 000` тактов/сэмпл-эквивалент при 48k на
целевом CPU; @96k `≤0.00440`). Разбивка по операциям на сэмпл (SSE2 4-lane):

| Блок AETHER | Оценка (векторных/скалярных операций на sample) | Доля RTF @48k (оценка) |
| :--- | :--- | ---: |
| Transient suppressor 2-band (SSE2 4 env) | ~25 scalar/SSE2 | `0.00025` |
| Pre-delay + dispersion 4× lattice | ~20 scalar | `0.00020` |
| FDN: 16 lines × (low 1st + air 1st + high biquad) в 4×`__m128` | 44 vec MAC + 12 vec state | `0.00075` |
| FWHT 16 (4 стадии ×4 вектора) + injections | 16 vec add/sub + 8 vec | `0.00020` |
| Output 2+2 taps (4 dot16) + orthogonal combine | 28 vec MAC/add | `0.00015` |
| Hidden modulation 8 линий (LUT sin, sqrt, 2×`__m128`) | ~12 vec ops | `0.00010` |
| CFWR-ADAA1: bandpass 2 pole + 2× `HIIR<8>` + ADAA + DC | ~35 scalar/vec | `0.00035` |
| Post: Mid-anchor HPF(4) 2 biquad + deco HPF(4) 2×2 + DC + shelf | ~35 scalar | `0.00020` |
| **Итого AETHER** | ~200 ops | **`0.00220`** |

**Обязательные оптимизации `4B` (конкретно, чтобы полный движок гарантированно `<0.015 / <0.030`):**

1. **`ChamberStage` (сейчас в остатке `0.00407`):** перевести 8 низких мод и 5 allpass
   Side на `4×__m128` (если где-то скалярно), убрать пересчёт коэффициентов из сэмплового
   цикла (кэшировать по `voicing/width/anchor`, обновлять только при изменении `ParamSnapshot`
   > `1e-6`), заменить `std::tanh` в feedback на существующий cubic Padé ADAA1;
   цель `−0.0010 @48k` / `−0.0020 @96k`.
2. **`StringsStage`:** LFO 24 струн и bloom/T60-коэффициенты обновлять на control-rate
   (каждые 32/64 сэмпла) с линейной интерполяцией; 24 струны уже `6×__m128`; цель
   `0.00366 → ≤0.00330 @48k`.
3. **`ML Harmony Brain`:** VQT обновлять 100 Hz кадрами (уже), декодер весов один раз;
   в `processBlock` убрать резервные копии `float[50]`/`FrameView` в горячем цикле;
   цель `0.00185 → ≤0.00170 @48k`.
4. **`WarmthStage`:** `HIIR<8>` уже 94 дБ; проверить, что Hammer Felt control-rate 8 сэмплов
   не делает лишних `exp` (таблица), цель `0.00293 → ≤0.00280 @48k`.
5. **`VesperaEngine` overhead:** один проход по блоку для `SYS_MIX/SYS_OUTPUT/SafetyLimiter`
   (слить 3 цикла в 1), `reset` только по флагу, телеметрия — один atomic store на блок;
   цель `−0.0005 @48k`.
6. **AETHER N=16:** не использовать `double` в сэмпловом цикле (кроме `prepare`), хранить
   линии `float`; проверять паритет по `T60(f)`/IACC с Python-прототипом `≤1%`; `HIIR<8>`
   для CFWR — один экземпляр на моно-сайдчейн (не на L/R).
7. **CI-гейт CPU 4B:** `rtf_48k < 0.0150` и `rtf_96k < 0.0300` (минимум 5 прогонов,
   как в 3B), плюс стадийные гейты `warmth<=0.0030`, `strings<=0.0035`, `ml<=0.0020`,
   `chamber+overhead<=0.0035`, `aether<=0.0024 @48k` (диагностика в `--multi-sr-test`).
   Если AETHER выходит за `0.0024`, сначала включать пункты 1–5; N=8 не использовать
   (провал качества §3).
8. **Hibernation:** `AetherStage::hibernate()` обнуляет состояния колец и `lineState_`,
   в сне `processBlock` не вызывает FDN; выход `0`; пробуждение 0 сэмплов; гейт
   `speedup>=3×` и `denormal_tail_cpu_ratio<1.05` сохраняется.

---

## 5. Калибровка `ADV_ML_CHORD_SENS` для реальных аккордов (G1_20_rach)

Диагностика 4A (`ml_dump_path` с `--param ADV_ML_CHORD_SENS=s`):

| Трек | s=0 | s=20 | s=30 | s=40 | s=60 | s=100 | max `p_chg` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `G1_20_rach` | 0 | 0 | 0 | 0 | 0 | 0 | `0.886` |
| `G1_13_chords` | 1 | 1 | 3 | 3 | 3 | 3 | `0.998` |
| `G2_tsvetok_melody` | 4 | 6 | 7 | 7 | 8 | 8 | `0.997` |

- **`G1_20_rach`:** `0` триггеров при любой чувствительности `0..100%`. Причина не в
  `ADV_ML_CHORD_SENS` (порог `θ_chg` опускается до `0.74` при 100%, `max p_chg=0.886`),
  а в upstream harmonic-shift + monophony gate (3B): на плотной арпеджированной фактуре
  Рахманинова ACF/YIN-гейт не пропускает смену аккорда. **Решение 4A:** оставить
  `ADV_ML_CHORD_SENS=60` по умолчанию; не «крутить» чувствительность вслепую.
  Для 4B рекомендуется **отдельный** мягкий режим (не менять scalar sens): при
  `p_chg>0.95` и `voicing>0.55` разрешать trigger с `hold=60 ms` и `damper_depth*0.5`
  (флаг в `HarmonyBrain::prepare`/параметр не APVTS, только если Архитектор подтвердит);
  по умолчанию — текущее консервативное поведение (0 ложных срабатываний на G1_20).
- **`G1_13_chords`:** при `sens>=30%` 3 триггера (`4.56, 9.19, 24.49 s`), при `<=20%` — 1;
  рабочий default `60%` даёт 3 осмысленных срабатывания.
- **`G2_tsvetok_melody`:** `8` при 60% (порог гейта 3B `<=10`), при 40% — 7, при 0% — 4.

---

## 6. Приёмка `4B`, синхронизация SDD и вопросы Архитектору

### 6.1. Обязательные гейты `4B` (боевой C++)

1. `registry_cpp_vs_md_48`, `rt_alloc_zero`, `null_test_bitexact`, `silence_sweep_lt_minus120`,
   `limiter_ceiling_ok`, `multi_sr_25_25`, `hibernation_ge_3x`, `ui_snapshot_960x720_nonblank`,
   `utf8_source_audit_zero`, `dsp_isolation_no_juce`, `sse2_flags_no_avx2`,
   `no_modal_loops_in_vst3`, `windows_vst3_build`, `windows_deploy_md5_no_duplicate` (регресс 3B).
2. AETHER: `fdn_passivity_and_orthogonality` (`max|H|≤0.9997`, `||U^TU−I||_F<1e-5`,
   lattice energy `≤1e-10`), `aether_inverted_t60_and_ratios` (`STRETCH=8`: 125 Гц `0.4–1.1 s`,
   4 кГц `7.2–8.8 s`, 16 кГц `<1.5 s`, BR `<0.70`, TR `>1.15`, EDT/T30 `0.85–1.05`),
   `aether_iacc_and_mono_compat` (`IACC 0.15–0.35`, coloration `<1.5 dB`, Side<120 `≤−40 dB`),
   `aether_tail_tonal_no_rain` (SFM `<0.06`, HNR `>12 dB`), `aether_cfwr_adaa1_snar_gt_65db`,
   `sharpness_ceiling_lt_1p80`, `aether_fluctuation_no_chorus_lt_0p25`,
   `aether_smart_damper_click_free` (`≥20 dB/180 ms`, click `≤2.5`),
   `aether_freeze_stability_and_dc` (0 NaN, peak `≤+6 dBFS`, DC `<−70 dBFS`),
   `aether_zero_bypass_and_dead_control_14` (0% `==0.0`, все 14 меняют выход `>1e-3`),
   `aether_multi_sr_invariance` (`<5%` по общему 48k-анализу).
3. CPU: `rtf_48k < 0.0150`, `rtf_96k < 0.0300`; Windows x64 Release VST3 + Standalone,
   `0` MinGW DLL, 3 экспорта, stripped, системный деплой с MD5/per-user проверкой;
   `docs/SPEC.md` As-Is (7 разделов, `≤250` строк), `TODO.md`, `CHANGELOG.md`, отчёт 4B (5 секций).

### 6.2. Вопросы к Архитектору (зафиксировать до/в 4B)

1. **Mid-anchor 3200 Hz vs 120 Hz:** для одновременного `Side<120≤−40 dB` (LP4-метрика
   протекает выше 120 Гц) и `mono coloration<1.5 dB` при `IACC_late≈0.34` в прототипе
   Side HPF 4-го порядка стоит на `3200 Hz` (фактически моно ниже 3.2 кГц), а не на 120 Гц.
   Подтвердить этот компромисс или разрешить изменить методику `Side<120` (идеальный
   кирпичный LP) и вернуть anchor к `120–180 Hz` с перекалибровкой IACC/coloration.
2. **CFWR anti-alias 2×:** эталон 4A для SNR>65 использует 2× oversampling (`resample_poly`,
   в 4B — `HIIR<8>`) вокруг `|x|`-ADAA1; при 1× hard `|x|` alias-SNR на 505 Гц ~48–55 дБ.
   Подтвердить `HIIR<8>` 2× в CFWR-ветке (бюджет учтён в §4.3) или принять иную метрику SNAR.
3. **Freeze при `CORE_PEDAL>85%`:** по таперу RFC 1A `freeze_pedal=1` уже при 100% pedal,
   из-за чего pure-wet аудишн на 100% из тишины молчит (в 4A solo-аудишн использует
   `PEDAL=84%`). Подтвердить: (a) freeze — только latch/моментальный, а `PEDAL>85%` лишь
   поднимает sustain к `0.9997` без mute входа; или (b) оставить как есть и в UI показывать
   состояние Freeze.
4. **C80 чистого wet-IR:** при `T60(4k)≈8 s` C80 wet-IR физически `≈−14.2 dB`; контракт
   RFC `C80 ∈ [−2,+2] dB` достигается только на полном миксе/музыкальном сигнале с dry.
   Подтвердить, что гейт C80 проверяется на full-mix, а не на чистом IR.
5. **Multi-SR 16k:** прямой `iso3382_metrics` на native 96k даёт `T60(16k)=0.92 s` против
   `1.36 s` на 48k из-за bilinear-варпа октавного фильтра у Nyquist; при общем 48k-анализе
   расхождение `4.77% <5%`. Подтвердить общий 48k-анализ (или допуск 16k для native).
6. **`ADV_ML_CHORD_SENS` на G1_20_rach:** `0` триггеров при любом `0..100%` (upstream
   harmonic/monophony gate). Подтвердить сохранение default `60%` и отдельный опциональный
   мягкий chord-change режим в 4B (не через scalar sens).
