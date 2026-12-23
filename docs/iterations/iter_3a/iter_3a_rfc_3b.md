# RFC 3B — Боевая реализация `STRINGS` + `ML Harmony Brain` (C++20 / SSE2)

Статус: **Фаза A → контракт для Фазы B (`3B`)**. Источники: `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`
(§1.4, §2, §3.5, §3.6), `docs/PARAMETER_REGISTRY.md` (14 параметров: `CORE_STRINGS`, `CORE_HARMONY`,
8 `ADV_STR_*`, 6 `ADV_ML_*`), прототипы и валидация `3A`:
`src/scripts/train_harmnet_3a.py`, `src/scripts/proto_strings_ml_3a.py`,
`src/scripts/validate_iter_3a.py`, `docs/iterations/iter_3a/plots/validation_iter_3a.json`.
Границы: `48` APVTS ID не меняются; `src/dsp/` без JUCE/APVTS/IO; строгие SSE2-флаги
`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX2/native); ноль аллокаций,
мьютексов и syscalls в `processBlock`; `ScopedNoDenormals` (MXCSR FTZ+DAZ) на входе.

---

## 1. Архитектурная стыковка в `VesperaEngine`

Сигнальный граф `3B` (Полюс A, часть 2):

```text
Input Trim (stereo)
 ├─► Sidechain ML Harmony Brain (строго ДО обработки, 0 ms аудио-задержки)
 │     mid = 0.5*(L+R) → decimator (D=max(1,round(sr/6000))) → 48 complex VQT
 │     → 50 features @ 100 Hz → VesperaHarmNet (9222 params, header 50.7 KB)
 │     → Temperley 24-state HMM + Entropy Gate + Scale Bias
 │     → telemetry (alignas(64) HarmonyTelemetry) + g_str[12] + damper gate
 │
 ├─► [1] WARMTH Stage 1 (0 ms) → (Pre-Opto T4B)
 ├─► [3] STRINGS (0 ms, параллельно прямому тракту)
 │     вход: x_warm (моно-сумма 0.5*(L+R) после WARMTH) → pre-filter HPF 85 Hz + LPF 4.2 kHz
 │           + transient tame → 24 waveguides C2..B3, веса w_i(n) от g_str + Bark-маска
 │           + L2-нормировка + CORE_STRINGS x^1.8
 │     выход: (1 - chamber_send) напрямую в стерео-сумму +
 │             chamber_send → вход модального банка CHAMBER (аддитивно к x_warm)
 ├─► [2] CHAMBER BODY (x_exc = x_warm + strings_to_chamber) → (Post-Opto T4B)
 ├─► SYS_MIX (когерентный линейный кроссфейд) → SYS_OUTPUT → SafetyLimiter (-0.1 dBFS)
```

- `CORE_CHAMBER_ON=false` байпасит `WARMTH/CHAMBER/STRINGS/ML` целиком;
  при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` сохраняется 8 ms fade → побитовый
  `out[n] == in[n]` (Null Test `0.0`).
- `CORE_STRINGS=0` — строгий no-op слоя `STRINGS` (выход слоя побитово `0.0`; ML при этом
  продолжает питать телеметрию и (в 4B) Smart Piano Damper).
- `CORE_HARMONY`: `RAW` (только `c_hat`, без тональной подтяжки), `ADAPT` (онлайн HMM + энтропийный
  гейт), `LOCK` (заморозка гармонического слепка `lockedChroma[12]`; в `Drone` — петлевой RMS-AGC).
- `ADV_STR_CHAMBER_SEND` делит выход струн между прямым стерео-сумматором и входом `CHAMBER`.
- Телеметрия `alignas(64) HarmonyTelemetry` отдаётся в UI (`Chroma Astrolabe`, 5A) через
  lock-free snapshot (double-buffer + atomic sequence counter); в `processBlock` только запись
  в свой буфер, без аллокаций и блокировок.

---

## 2. `src/dsp/ml_harmony_brain.h` — точный контракт

### 2.1. Дециматор и VQT-фронтенд (12× `__m128`)

- Вход сайдчейна: `mid = 0.5f * (L + R)` (моно; стерео-информация для гармонии не нужна).
- Дециматор: 4-полюсный Butterworth LPF `fc = min(2200 Hz, 0.45*fs_dec)` (2 biquad TDF2, прямой Form I/II),
  затем прореживание `D = max(1, round(sr / 6000))`: `48 kHz → D=8, fs_dec=6000 Hz`;
  `44.1 kHz → D=7, fs_dec=6300 Hz`; `96 kHz → D=16, fs_dec=6000 Hz`; `192 kHz → D=32, fs_dec=6000 Hz`.
  Групповая задержка каузального фильтра мала (< 1 мс в звуковой полосе) и не влияет на гейт
  задержки `<= 25 ms`.
- VQT-резонаторы: `48` комплексных 1-полюсных резонаторов `C2 (65.41 Hz)..B5 (987.77 Hz)`:
  `f_k = 440*2^((m_k-69)/12), m_k = 36..83`;
  `B_k = f_k / 16.82 + 14.0 Hz`; `r_k = exp(-pi * B_k / fs_dec)`;
  `a_k = r_k * exp(j*2*pi*f_k/fs_dec)`;
  `z_k[n] = a_k z_k[n-1] + (1 - r_k) x_dec[n]`.
  SSE2-раскладка: 48 бинов = **12× `__m128`** для Re и 12× `__m128` для Im (по 4 бина на вектор);
  коэффициенты `a_k` хранятся как 12× `__m128` (Re, Im), обновление — `mulps/addps` (комплексное
  умножение 4-биновым вектором), начальные состояния обнуляются в `prepare()`.
- Признаки @ `100 Hz`: `hop = round(fs_dec / 100)` (`60` при 6 кГц, `63` при 6.3 кГц); для каждого
  кадра (в конце блока `hop` сэмплов, строго каузально):
  `u_k = ln(1 + 10*|z_k|)` (48 значений, `|z| = sqrt(re^2+im^2)`),
  `flux = min(20, 10 * mean_k(max(0, |z_k| - |z_k|_prev)))`,
  `rms = min(20, 5 * sqrt(mean(x_dec_block^2) + 1e-20))`.
  Итого `50` признаков. Вход первой свёртки масштабируется константой `u * 8.0` (зафиксировано в
  3A и обязательно к повторению в C++/NumPy/PyTorch).
- Буферы: кольцевые линии задержки дециматора и состояния VQT фиксированного размера,
  выделяются в `prepare()`; в `processBlock` — только арифметика SSE2 и запись в кольцо признаков.

### 2.2. `VesperaHarmNet` (9 222 float32 параметра, `< 60 KB` header)

Веса поставляются статическим C++20 header-файлом `src/dsp/vespera_harmnet_weights_3a.h`
(черновик в `docs/iterations/iter_3a/vespera_harmnet_weights_3a.h`): `base64` от 36 888 байт
little-endian float32; размер файла ~50.7 KB `< 60 KB`. Декодирование в плоский массив
`alignas(32) float g_weights[9222]` выполняется **однократно в `prepare()`** (не в `processBlock`);
декодер base64 — статическая функция без внешних зависимостей. Контрольная сумма SHA-256
в комментарии header проверяется в отладочной сборке.

Точная раскладка и число параметров (порядок заморожен для 3A/3B):

| Блок | Форма | Параметров | Примечание |
| :--- | :--- | ---: | :--- |
| `conv_w`, `conv_b` | `(12,1,13)`, `(12,)` | 168 | Pitch-Conv1D, pad=6, LeakyReLU(0.1) |
| `oct_w`, `oct_b` | `(16,12,4)`, `(16,)` | 784 | Octave-Folded Projection (4 октавы → 16 каналов на каждый pc), LeakyReLU(0.1) |
| `cir_w`, `cir_b` | `(8,16,5)`, `(8,)` | 648 | Pitch-Circular Conv1D k=5 (cyclic pad 2), LeakyReLU(0.1) |
| `dense_w`, `dense_b` | `(32,98)`, `(32,)` | 3 168 | вход `96` (8×12) + `flux,rms`; ReLU |
| GRU | `(3,24,32)`, `(3,24,24)`, `(3,24)` | 4 104 | каузальный Tiny GRU, порядок гейтов `[r,z,n]`, один общий bias |
| `head_w`, `head_b` | `(14,24)`, `(14,)` | 350 | 12 Chroma + 1 Chord-Change + 1 Voicing |
| **Итого** | | **9 222** | **36 888 байт ≈ 50.7 KB header** |

Детали инференса (обязательны к битовому паритету с 3A, допуск `< 1e-4`):
- Conv1D по оси 48 бинов на каждый кадр: `y[o,i] = b[o] + Σ_{k=0..12} W[o,0,k]*x[i+k-6]`,
  zero padding; затем усреднение 12 каналов → 48 бинов → reshape `(4 октавы, 12 pc)`.
- Octave-Folded Projection: `h[c_out, pc] = b_oct[c_out] + Σ_{oct=0..3} W_oct[c_out,pc,oct] * pooled[oct,pc]`.
- Циклическая свёртка по 12 pc: `out[o,pc] = b_cir[o] + Σ_{c=0..15} Σ_{k=-2..2} W_cir[o,c,k] * h[c,(pc+k) mod 12]`.
- Dense: `flatten(cir) (96) || flux,rms → 32`, ReLU.
- GRU: один кадр за шаг; `x_aug = [h_dense(32), 1]`; эквивалентно одному bias на все 3 гейта
  (`W_ih[:,32] = gru_b`): `r = σ(W_ir x + b_r + W_hr h)`, `z = σ(W_iz x + b_z + W_hz h)`,
  `n = tanh(W_in x + b_n + r * W_hn h)`, `h_t = (1-z)*n + z*h_{t-1}`; `h_0 = 0`.
- Head: 14 логитов; `c_hat[12] = σ(z[0..11])`, `p_chg = σ(z[12])`, `v_t = σ(z[13])`.
- SSE2: Conv/Oct/Cir/Dense векторизуются по 4 канала/4 pc (`__m128`, T не зависит); GRU — 24-мерные
  `__m128`-цепочки (6 векторов), `σ`/`tanh` — через `fast_math.h` (табличная Hermite/полином без libm).
- Порог `p_chg` (θ_chg) маппится из `ADV_ML_CHORD_SENS`:
  `θ_chg = clip(1.04 - 0.30*(sens/100), 0.50, 0.99)` (калибровка 3A: при `sens=60%`
  `θ_chg = 0.86` — совпадает с best-F1 порогом на чистой валидации; в метаданных header
  `chord_change_threshold: 0.86`, `chroma_eval_threshold: 0.56`).

### 2.3. Онлайн-байесовский Temperley HMM + энтропийный гейт

- 24 состояния: `0..11` — major (Temperley major profile), `12..23` — minor (Temperley minor profile);
  профили `p_k[12]` центрированы и L2-нормированы. `ADV_ML_SCALE_BIAS`:
  `Auto (ML)` — Temperley 24 профиля; `Major/Minor` — бинарные мажор/минор диатоники (2×12);
  `Dark Modal` — Phrygian/Aeolian-подобный тёмный профиль (b2) ×12 + натуральный минор ×12;
  `Chromatic` — плоские профили (тональная подтяжка выключена).
- Переходная матрица `A`: `p_mod = 0.002/кадр`, диагональ `1-p_mod`, по `0.5*p_mod/4` на
  квинту/параллель/относительную/параллельный мажор-минор и остаток равномерно.
- Забывание: `γ_mem = exp(-Δt / τ_key)`, `τ_key = ADV_ML_ADAPT_SPEED` (3..20 s, default 8 s),
  `Δt = 1/100 s`; `P_pred = A P_{t-1}`, `P_pred ← P_pred^γ / Σ`, затем байесовское обновление
  `P_t(k) ∝ P_pred(k) * exp(v_t * ℓ_t(k))`, где `ℓ_t(k)` — корреляция `c_hat` с профилем ключа
  и диатонической маской: `ℓ = 1.6*(corr-0.35) + 0.35*(mask_score-1)`, температурный множитель
  `LIKELIHOOD_GAIN = 0.35` (подобран в 3A для баланса Key Memory: при 1.0 `ADV_ML_ADAPT_SPEED`
  почти не влияет на выход, при 3.0 — подавлял обучение; 0.35 сохраняет ключевой трекинг и
  чувствительность к `τ_key`), `v_t` — выход Voicing.
- **Tonal-fit / полифонический гейт (обязательно для мгновенного отпускания)**: для каждого
  кадра считается доля одновременно активных звуковысотных классов
  `frac_active = mean(c_hat > 0.25)`, сглаженная one-pole (`flat_state += 0.35*(frac_active - flat_state)`,
  τ ≈ 25 ms); `flat_fit = clip((0.58 - flat_state)/0.10, 0, 1)`. При отсутствии корреляции
  хромы ни с одним профилем (кластер/шум/атональность) апостериор ключей подмешивается к
  равномерному: `fit = clip(max_corr / 0.45, 0, 1) * flat_fit`,
  `P_t ← fit * P_t + (1 - fit)/24` (в `Chromatic` `fit = 0`). Множитель `flat_fit` также входит
  в `w_inst`. Это даёт рост `H_t` и открытие энтропийного гейта за `< 100 ms` (в 3A: 40 ms,
  позднее `w_key = 0.0`) на хроматическом кластере, не убивая ключевой трекинг на плотных
  реальных DI (G1_20_rach: top-1 `C# minor`).
- Энтропия: `H_t = -Σ P ln P / ln 24`;
  `w_ent_raw = clip((0.65 - H_t)/0.40, 0, 1)`; `w_ent = 1 - guard*(1 - w_ent_raw)`,
  `guard = ADV_ML_ENTROPY_GUARD/100`; `w_inst = σ(6*(max_corr - 0.25))`;
  `w_key = clip(w_ent * w_inst, 0, 1)`.
- Целевой вектор: `g_str(t) = (1 - η*w_key) * c_hat + η*w_key * clip(Σ_k P_t(k) π_k, 0, 1)`,
  `η = ADV_ML_ADAPT_DEPTH/100`; `π_k` — бинарная диатоническая маска (учитывает `SCALE_BIAS`).
  `RAW`: `g_str = c_hat`; `LOCK`: `g_str = lockedChroma` (или усреднённый слепок первых 4 кадров
  при отсутствии сохранённого состояния; в UI/сессии `lockedChroma[12]` хранится в `ValueTree`).
- Детектор смены аккорда: `p_chg > θ_chg && v_t > 0.35`; рефрактер `180 ms`; Damper-envelope:
  attack `15 ms`, hold `ADV_ML_DAMPER_HOLD_MS` (60..240 ms, default 120 ms), release `100 ms`.
  Выход `damper_gate` идёт в `AETHER` Smart Piano Damper (4B) и (в 3B) в лёгкое демпфирование
  `STRINGS` (коэффициент `1 - 0.45*damper_gate` в петле; для `Drone` демпфер выключен).
- Телеметрия (POD, `alignas(64)`):

```cpp
struct alignas(64) HarmonyTelemetry {
    float chroma[12];        // c_hat (raw ML) или g_str? в 3A хранится raw c_hat + g_str отдельно
    float g_str[12];         // итоговые веса струн (для отладки/UI)
    float key_major[12];     // Σ posterior для major-ключей по pc
    float key_minor[12];     // Σ posterior для minor-ключей по pc
    float entropy;           // H_t
    float w_key;             // w_key
    float p_chg;             // p_chg
    float damper_gate;       // 0..1
    int32_t key_index;       // 0..23
    uint32_t frame_counter;
    uint8_t harmony_mode;    // RAW/ADAPT/LOCK
    uint8_t scale_bias;      // 0..3
    uint8_t flags;           // bit0: trigger, bit1: valid
    uint8_t reserved;
    float pad[4];            // выравнивание до 64 байт
};
static_assert(sizeof(HarmonyTelemetry) % 64 == 0);
```

### 2.4. Бюджет CPU `ML Harmony Brain`

- 3A Python/NumPy замер (8 s реального DI): frontend `0.0108 RTF`, `VesperaHarmNet` forward
  `0.0047 RTF`, полный `HarmonyBrain.process` (включая Python-обвязку) `0.0282 RTF`;
  SSE2-версия 12× `__m128` на 48 резонаторах + 100 Hz кадрах — оценочно `0.002–0.003 RTF`,
  сеть + HMM `~0.001 RTF`.
- `VesperaHarmNet` 9 222 params на кадр: ~9k MAC × 2 (conv/oct/cir/dense/GRU) ≈ 0.02–0.04 MFLOP/кадр
  × 100 кадров/с ≈ 2–4 MFLOP/s → на SSE2 `< 0.001 RTF`; Temperley 24 состояния (24×24 матрица
  на кадр) `< 0.0005 RTF`.
- Итого `ML Harmony Brain` бюджет `<= 0.004 RTF` на 48 кГц, `<= 0.008 RTF` на 96 кГц
  (дециматор работает на полной SR, но 2 biquad; VQT/сеть на 100 Hz не зависят от SR).

---

## 3. `src/dsp/strings_stage.h` — 24 волновода, 6× `__m128`

### 3.1. Строй и дробная задержка

- Ноты `C2..B3` (`MIDI 36..59`), `f_i = 440*2^((m_i-69)/12)`, `R_i = sr / f_i`.
- Петля = целая линия задержки `N_int,i` + 1-полюсный Thiran allpass (`δ_i ∈ [0.25, 1.25]`,
  `a1=(1-δ)/(1+δ)`, `y[n]=a1*(x[n]-y[n-1])+x[n-1]`) + loss LPF (1-полюсный, `fc=ADV_STR_BRIGHTNESS
  1500..8000 Hz`, default 4500 Hz, `α=1-exp(-2πfc/sr)`) + DC-block 18 Hz
  (`H=(1-z^-1)/(1-R z^-1), R=exp(-2π*18/sr)`) + 1-полюсный dispersion allpass
  (`a_d=0.35*ADV_STR_INHARMONICITY`, default 25% → 0.0875) + loop soft-clip
  `tanh(κ x)/κ`, `κ=0.25`.
- **Калибровка строя**: `N_int,i` и `δ_i` решаются в `prepare()` из фазовой задержки всех
  фильтров петли на частоте `f_i`: `N_int + D_ap(δ) + D_lpf + D_dc + D_disp = sr/f_i`
  с `δ ∈ [0.25,1.25]` (DC-block даёт отрицательную фазовую задержку на низу до −31 сэмпла при
  C2; окно поиска центрируется по `sr/f_i - D_filters(0.75)`). В 3A прототипе ошибка строя после
  калибровки `|Δ cents| <= 0.25` для всех 24 струн.
- `ADV_STR_DETUNE` 0..10 ct (default 2.5): детерминированная микрорасстройка октавных пар
  `C2/C3 .. B2/B3` в противоположные стороны (`pair_pat[12]` из PRNG seed `0x444554`,
  `detune_pattern = [-pair_pat, +pair_pat]`, `cents_i = detune_pattern[i]*detune`); в C++ —
  статическая таблица `kDetunePattern[24]` (одинаковая для 3A/3B).
- `ADV_STR_DECAY` 0.5..8 s (default 2.8): `g_decay,i = min(10^(-3/(T60_i*f_i)), 0.9998)`;
  Piano: `T60_i` спадает от `3.5/2.8*decay` на C2 до `0.45` от него на B3; Cello/Drone: `T60_i=decay`
  (Drone не ниже 4 s). `T60` выше 3 кГц дополнительно сокращается LPF-петлёй (эффективная
  добротность верхних обертонов ограничена).
- Асимметричная точка съёма `p_i ∈ [0.18, 0.37]` — статическая таблица `kTapFraction[24]` (PRNG seed
  `0x535452`, как в 3A); выход снимается с задержки `round(p_i*(N_int+1))` внутри линии.
  Это вместе с микрорасстройкой разрушает металлическую гребёнку (comb-фильтр).

### 3.2. Вход, веса, маска Барка и режимы

- Pre-filter: HPF 85 Hz (2-й порядок Butterworth, 12 dB/oct) + LPF 4.2 kHz (1-й порядок) +
  transient tame `tanh(1.6 x)/1.6` (защита от щелчка медиатора). Моно-вход `mid=0.5*(L+R)`.
- Веса: из `g_str(t)[12]` @100 Hz → `w_str[i] = g_str[pc_i] * span_i`,
  `ADV_STR_OCTAVE_SPAN`: `Low [1.25,0.75]`, `Balanced [1,1]`, `Upper [0.75,1.25]`
  (нижняя октава `C2..B2`, верхняя `C3..B3`).
- **Регистровая маска Барка**: для струн `C2..G2` (MIDI 36..43, индексы 0..7) относительно корня
  `root_pc = argmax(g_str)` интервалы `{1,2,3,4,10,11}` (секунды, терции, септимы) умножаются на
  `0.18` (**−14.89 dB ≤ −12 dB**); тоника (0), квинта (7) и остальные сохраняются; выше `A2`
  (MIDI 45, струны 9..23) маска — тождество. В 3A гейт `strings_bark_mask_ge_12db` PASS.
- После маски — L2-нормировка `w_i /= sqrt(Σ w_j^2 + 1e-12)` и taper `CORE_STRINGS x^1.8`
  (`x = CORE_STRINGS/100`; при `x=0` слой строго нулевой). Веса обновляются на control-rate
  `100 Hz` (каждые `sr/100` сэмплов) с линейной интерполяцией/onepole-сглаживанием (`0.002/сэмпл`
  как в 3A) против zipper-шума.
- **Выход**: сумма 24 струн с лёгким детерминированным панорамированием `pan=±0.30`
  (equal-power `cos/sin`; mono-compatible), масштаб `out_scale = 0.52` (калибровка 3A: при
  `CORE_STRINGS=100` RMS струн ≈ уровню сухого DI, при default 35% — примерно на 15 дБ ниже).
  Деление: `direct = (1 - send) * out`, `to_chamber = send * out`, `send = ADV_STR_CHAMBER_SEND/100`.
- Режимы `ADV_STR_MODE`:
  - `Piano` (0): прямое возбуждение (0 ms); `T60` зависит от частоты (см. выше); демпфер ML активен.
  - `Cello` (1): bloom-атака `att_ms = clip(45 + 0.433*ADV_STR_SWELL_MS, 45, 110)` ms
    (env follower по |x_pre|, attack/release 80 ms, форма `shape^0.7`, `amp_env = 0.15+0.85*shape`),
    мягкое вибрато LFO 0.22..0.48 Hz ±4 cent (в 3A — общий LFO 0.22 Hz с амплитудой в сэмплах
    `4 * D_mean * ln2/1200`; в 3B — 24 независимых LFO по таблице `kLfoRate[24]` 0.22–0.48 Hz,
    модуляция δ Thiran allpass с ограничением `[0.05, 2.4]` или каскадом 2× Thiran), bridge
    coupling `0.08/N` (мягкое подмешивание соседних струн в 3B допустимо только без нарушения
    пассивности — проверять `max|H|`; при сомнении оставить прямой сумматор 3A).
  - `Drone` (2): в `LOCK` включается петлевой RMS-AGC:
    `g_loop,i = clip(g_decay,i * (E_target/E_rms,i)^0.05, 0.990, 0.9998)` (обновление каждые 32
    сэмпла, `E_target = 0.03^2`, `E_rms` — one-pole оценка `fb^2` с `α=0.001`); демпфер ML отключён.
    Выход ограничен loop soft-clip + SafetyLimiter (гейт `<= +6 dBFS` до лимитера, DC < −70 dBFS).
- **SSE2-раскладка `6× __m128`**: 24 струны = 6 векторов по 4 струны; линии задержки —
  24 кольцевых буфера `alignas(32) float` длиной `max_i(N_int,i+8)` (`<= 800` сэмплов при 48 кГц,
  ~77 КБ, помещаются в L2); на каждом сэмпле: 6× (загрузка 4 значений из буферов по
  индивидуальным индексам — scalar gather, затем все фильтры/soft-clip/веса — `__m128`),
  запись обратно. Soft-clip `tanh(κx)/κ` — через быстрый `fast_math.h`/рациональную SSE2-аппроксимацию
  с ошибкой `< 1e-6` (сохранить alias-free свойства; проверить спектр). Веса/маска/L2 — только на
  control-rate 100 Hz (24 скаляра, не в горячем сэмпловом цикле).
- **Оценка CPU `STRINGS`**: 24 струны × ~15–20 FLOP/сэмпл ≈ 0.35–0.45 kFLOP/сэмпл =
  17–22 MFLOP/s @48 кГц → на SSE2 (6 векторов) оценочно `0.002–0.004 RTF`; узкое место —
  gather из 24 кольцевых буферов (L2-resident). В 3A Numba-прототип (не оптимизированный под SSE2,
  8 s реального DI) даёт `0.038 / 0.056 / 0.046 RTF` для `Piano / Cello / Drone`; C++ SSE2-реализация
  должна уложиться в `<= 0.004 RTF` (замер в `3B` обязателен).
- Буферы и таблицы (линии задержки, коэффициенты, `kDetunePattern`, `kTapFraction`, `kLfoRate`)
  инициализируются в `prepare()`; в `processBlock` — ноль аллокаций.

---

## 4. Обязательный блок доработок `2B` в рамках `3B`

### 4.1. (a) Оптимизация CPU `WarmthStage`: `0.0079 → <= 0.003 RTF`

Проблема: в 2B микробенч `WarmthStage Stage1` дал `~0.0079 RTF` (HIIR<10> ×2 на канал ×2 канала
+ Hammer Felt per-sample + bloom + opto); при добавлении `ML + STRINGS` полный тракт может выйти
за бюджет `RTF < 0.015 @48k / < 0.030 @96k`. Требуемые меры (все три обязательны):
1. **HIIR**: заменить `HIIR<10>` на `HIIR<8>` (или `<6>`), проверив alias-SNAR `> 70 dB` и
   H2/H3/SNAR на `--triode-core` (порог инварианта #7 не снижать). Ожидаемое ускорение ~1.4–2×.
2. **Векторизация L/R**: обрабатывать `[L,R]` одним `__m128` (2 lane) в triode-ядре/Hammer Felt/
   bloom/opto, вместо двух независимых скалярных проходов; либо SoA-проходы L и R в одном цикле
   с общими коэффициентами (уменьшение накладных расходов и повторных вычислений `tanh`/`logCosh`).
3. **Control-rate Hammer Felt**: обновлять `fc(n)`/коэффициент TPT LPF не каждый сэмпл, а каждые
   `8–16` сэмплов (блок 0.17–0.33 ms; огибающая attack 1.5 ms / release 35 ms сглаживается),
   интерполируя коэффициент линейно между control-шагами; micro-comp оставить на сэмпловом уровне
   (или также control-rate 8 сэмплов). `fast_math.h` (`expNeg`, Hermite `logCosh`) сохранить.
4. **Критерии приёмки**: микробенч Stage1 `<= 0.003 RTF`, полный `VesperaEngine`
   `RTF < 0.015 @48k` и `< 0.030 @96k` (с `ML + STRINGS + WARMTH + CHAMBER`), alias-SNAR `> 70 dB`,
   H2/H3 в допуске 2B, `rt_alloc_zero`, Multi-SR 25/25 и Hibernation `>= 3×` — все регресс-гейты 2B PASS.

### 4.2. (b) Смягчение верхнего `pre-drive` в `WARMTH` выше 50%

Проблема: формула 2B `drive_db = 8 + 10*x_w` даёт на 100% `18 dB` pre-drive; верхний регистр
становится перегруженным/резким при `CORE_WARMTH > 50%` (диагностика 2B: sharpness/roughness
на G1 растут). Требование: сохранить **точный дефолт `35%`** и всю кривую до `50%` без изменений,
выше `50%` — мягкое насыщение прироста:
- Для `x <= 0.5`: `drive_db(x) = 8 + 10*x` (при 35% = `11.5 dB`, при 50% = `13.0 dB` — без изменений).
- Для `x > 0.5`: `drive_db(x) = 13.0 + 4.0*(x - 0.5) - 4.0*(x - 0.5)^2`
  (гладкая, `C^1` в точке 0.5: производная слева 10, справа 4; при 100% = `15.0 dB` вместо `18 dB`).
- Компенсация `comp = 1/(drive*g)` и `b(TRIODE_BIAS)` не меняются; bloom/Opto не меняются.
- Приёмка: гейты 2B `warmth_adaa1_snar_gt_70db`, `feedback_stability_and_dc`, `dead_control_14_of_14`,
  `sharpness_guard_lt_1p80` остаются PASS; проверить, что `CORE_WARMTH=35%` даёт побитово/в допуске
  прежний тембр (Δ RMS/спектр в пределах шума), а выше 50% sharpness/roughness не растут
  относительно 2B (диагностика в отчёте 3B).

### 4.3. (c) Hibernation: тишина по входу И выходу + запрет сна в `LOCK`/`Freeze`

Проблема: в 2B сон включается по `2.0 s` тихого **входа**; с новыми резонансными стадиями
(`STRINGS` T60 до 8 с, `AETHER` в 4B) хвост может звучать при тихом входе; в `CORE_HARMONY=LOCK`
(`Drone`) и `AETHER Freeze` состояние должно продолжать эволюционировать/удерживаться, даже если
вход тихий. Требование:
- Условие сна: `silent_input` (|in| < 1e-20 / peak ниже порога) **И** `silent_output`
  (`|out|` и внутренние энергии/огибающие резонансных стадий ниже `-120 dBFS`-эквивалента, т.е.
  `|out| < 1e-20`) удерживаются непрерывно `2.0 s`. Счётчик сбрасывается при любом превышении
  по входу **или** выходу/внутреннему состоянию.
- Запрет сна: при `CORE_HARMONY == LOCK` (и `ADV_AETHER_LATCH == Momentary Freeze`/Freeze в 4B)
  Hibernation отключён (модули остаются активными; `Drone` RMS-AGC не должен «замерзать»).
- Пробуждение: 0 сэмплов (первый ненулевой вход обрабатывается немедленно, `ScopedNoDenormals`
  активен); сохранить `speedup >= 3×` на длинной тишине (1B/2B тесты обновить: тишина 2.0 s
  после затухания хвоста, а не сразу после сигнала), `denormal_tail_cpu_ratio < 1.05`.
- Приёмка 3B: `--hibernation-test` (сценарий с хвостом STRINGS: вход замолкает, выход должен
  затухнуть до порога, затем сон; и сценарий `LOCK`: сна нет, RMS-AGC держит Drone), `rt_alloc_zero`,
  hard-bypass Null Test `0.0`.

---

## 5. План валидации `3B` и CLI

- `src/scripts/validate_iter_3b.py` → `docs/iterations/iter_3b/plots/validation_iter_3b.json`:
  все гейты 2B (регресс 24/24) + новые гейты 3B:
  - `harmnet_weights_le_60kb` (header в `src/dsp/` `< 60 KB`, SHA-256),
  - `harmnet_numpy_vs_torch_parity < 1e-4` → в 3B `harmnet_cpp_vs_numpy_parity < 1e-4`
    (эталонный WAV/массив признаков из 3A или Python-эталон),
  - `ml_ood_odin2_guitar_generalization` (Chroma F1 / Chord-Change F1 / latency на Odin II,
    строго held-out),
  - `ml_baritone_E1_nofund_chroma` (класс E top-1, HPF 70 Hz без фундамента),
  - `ml_chord_change_latency_le_25ms` (`Em → F#maj7`),
  - `ml_entropy_guard_cluster` (`w_key < 0.15` за `< 100 ms` на хроматическом кластере,
    при этом `w_key` высок на тональном префиксе),
  - `strings_bark_mask_ge_12db` (C2..G2 секунды/терции/септимы `<= -12 dB`, выше A2 identity),
  - `strings_lock_stability_and_dc` (импульс 0 dBFS + 10 s шум в `LOCK/Drone`: 0 NaN/Inf,
    `<= +6 dBFS` до лимитера, DC `< -70 dBFS`),
  - `strings_zero_bypass_and_dead_control_14` (`CORE_STRINGS=0` → `0.0`; все 14/16 активных
    контролов дают diff `> 1e-3`),
  - `ml_smart_damper_ge_20db_180ms` (прототип/хук Smart Piano Damper: спад хвоста `>= 20 dB` за
    `180 ms`, 0 щелчков; в 3B — на `STRINGS`/`AETHER` хуке, в 4B — полный `AETHER` damper),
  - инварианты #1/#2/#3/#8/#9/#10/#11: `rt_alloc_zero`, `null_test_bitexact`,
    `silence_sweep_lt_minus120`, `limiter_ceiling_ok`, `multi_sr_25_25`, `hibernation_ge_3x`,
    `mono_compat_and_sub_anchor`, `multi_sr_invariance_lt_1db`, `chromatic_180_400_spread_db`;
  - Windows x64 Release VST3/Standalone: 0 MinGW DLL, 3 экспорта, stripped, MD5 source==dest,
    системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3` (Ableton закрыт).
- CLI `vespera_cli` дополняется: `--strings-render` / `--ml-dump` (телеметрия `chroma`, `key`,
  `entropy`, `w_key`, `p_chg`, `damper_gate`, `g_str` в JSON), `--ml-parity-dump` (признаки и
  логиты для C++/NumPy паритета), `--dead-control-3b` (14/16 контролов), `--preset P1..P6`
  дополняются полями `STRINGS/ML` (см. пресеты 1A §5: P1 STRINGS 40, Piano, ADAPT; P3 STRINGS 45,
  Cello; P10 Drone LOCK и т.д.).
- CPU/README: `RTF < 0.015 @48k`, `< 0.030 @96k`; Hibernation `>= 3×`; `assets/ <= 6.0 MiB`
  не меняется.

### 5.1. Фактические результаты 3A (для приёмки 3B как baseline)

- `validate_iter_3a.py`: **11 PASS / 0 FAIL** (`docs/iterations/iter_3a/plots/validation_iter_3a.json`).
- Веса: `vespera_harmnet_weights_3a.h` `50 769 B < 60 KB`, 9 222 float32 параметра (36 888 B),
  NumPy↔PyTorch parity `3.8e-6`; обучение: 50 000 прогрессий (45k/5k), val Chroma F1 `0.811`,
  Chord-Change F1 `0.595`, Voicing F1 `0.969`.
- OOD Odin II (held-out): Chroma F1 `0.578` (raw) / `0.684` (`g_str`), event-level Chord-Change F1
  `1.0` (12/12 переходов, 0 FP), frame-level F1 `0.444`, latency mean/max `20 / 20 ms`.
- `ml_baritone_E1_nofund_chroma`: E top-1 `1.0` (`raw` и `g_str`); `ml_chord_change_latency_le_25ms`:
  `20 ms`; `ml_entropy_guard_cluster`: tonal `w_key` mean `0.938`, drop `<0.15` за `40 ms`,
  cluster late `w_key = 0.0`; `ml_smart_damper_ge_20db_180ms`: extra damping `69.67 dB` за 180 ms,
  click ratio `0.324`, 0 NaN/Inf.
- `STRINGS`: Bark mask `−14.895 dB`; LOCK/Drone stress peak pre-limiter `+2.92 dBFS`, DC `−85.78 dBFS`;
  `CORE_STRINGS=0` → `0.0`; dead-control `16/16` active, min diff `0.001293` (baseline probe
  `CORE_STRINGS=100`, `CHAMBER_SEND=0`; `ADV_ML_ADAPT_SPEED=3` vs 8).
- `my_di` ML diagnostics: G1_20_rach top key **C# minor** (`w_key` mean `0.294`), G1_13_chords top
  **C# minor** (`0.508`), G2_tsvetok_melody top **D minor** (`0.549`); 15 audition WAV
  (`data/iter_3a/audition/`) + 4 научных графика (`docs/iterations/iter_3a/plots/`).

---

## 6. Риски, edge cases и открытые решения

1. **Октавная путаница Odin II**: файлы `036_C2_DP1.wav`/`048_C3_DP1.wav` названы на октаву выше
   реального звучания (FFT: `036` = 32.5 Гц = MIDI 24 C1; `048` = 65.5 Гц = MIDI 36 C2). OOD-метки
   строятся по `actual_midi = file_index - 12`; в отчёте и данных зафиксировано.
2. **Слабая фундаментальная и гармоники**: `synth_baritone_E1_nofund` и Drop E — VQT `C2..B5`
   не видит фундаментальную `E1 (41.2 Hz)`, класс E определяется по гармоникам 2/4/6/8;
   обучение включает синтетику с HPF 70–120 Hz и bridge comb.
3. **Мульти-задачный конфликт обучения**: в 3A обнаружено, что одновременное обучение Chroma +
   Chord-Change с большим весом с нуля подавляет формирование питч-фильтров; применён curriculum:
  фаза 1 — chroma (+ малый voicing), фаза 2 — добавление chord-change; зафиксировать веса в 3B
  (только инференс, обучение офлайн).
4. **Порог `p_chg` / `ADV_ML_CHORD_SENS`**: калиброванный на чистой валидации порог хранится в
  header-комментарии; в C++ маппинг `θ_chg = f(sens)` должен воспроизводить калибровку 3A;
   проверить OOD/латентность после интеграции.
5. **LOCK / LOCKedChroma**: при загрузке сессии `lockedChroma[12]` берётся из `ValueTree`;
   при первом включении LOCK без сохранённого слепка — усреднение первых 4 кадров `c_hat`
   (как в 3A), затем заморозка; Drone RMS-AGC не должен уходить в автоколебания (clamp
   `g_loop <= 0.9998`, soft-clip, SafetyLimiter).
6. **Строй волноводов**: DC-block 18 Hz в петле даёт отрицательную фазовую задержку на низу;
  без калибровки C2 уходит на +68 центов. Калибровка `N_int+δ` по фазовой задержке всех
  фильтров обязательна в `prepare()`.
7. **CPU**: после оптимизаций 4.1 запас по `RTF` должен быть не менее ~15–20% на 48k и 96k;
  при превышении — снижать HIIR до `<6>` и/или векторизовать `STRINGS` gather-цикл.
8. **Hibernation + резонансные хвосты**: сон только по тишине входа И выхода, 2.0 s; запрет в
  `LOCK`/Freeze; проверить, что хвост `STRINGS`/`CHAMBER` не обрезается.

---

## 7. Чек-лист готовности `3B`

- [ ] `src/dsp/ml_harmony_brain.h` + `src/dsp/vespera_harmnet_weights_3a.h` (`< 60 KB`, decode в `prepare()`).
- [ ] `src/dsp/strings_stage.h` (24 волновода, 6× `__m128`, калибровка строя, Bark-маска, режимы,
  send, `CORE_STRINGS=0` no-op).
- [ ] Интеграция в `VesperaEngine` (`WARMTH → Pre Opto → STRINGS → CHAMBER → Post Opto → SYS_MIX →
  SYS_OUTPUT → SafetyLimiter`), телеметрия `HarmonyTelemetry`, `ScopedNoDenormals`.
- [ ] Доработки 2B 4.1(a)/(b)/(c) с регресс-гейтами 2B 24/24 PASS.
- [ ] `vespera_cli` probe-режимы и `validate_iter_3b.py` (новые + регресс гейты, JSON, audition WAV).
- [ ] Windows x64 Release VST3/Standalone, 0 MinGW DLL, 3 экспорта, stripped, системный деплой,
  MD5 source==dest, per-user дубль отсутствует; `docs/SPEC.md` As-Is, `TODO.md`, `CHANGELOG.md`,
  отчёт `3B` (5 секций), атомарный коммит `feat(iter-3b): ...` (push/tag/release — только по команде).
