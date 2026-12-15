# VESPERA — Мастер-RFC архитектуры DSP + ML + Tapers + 14 пресетов (Итерация 1A)

Статус: **Фаза A**, обязательный инженерный контракт для Фаз `1B .. 4B`.
Источники: `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md`, `docs/MANIFEST.md`,
`docs/PARAMETER_REGISTRY.md`, `docs/iterations/iter_0/iter_0_report.md`, `AGENTS.md`.
Документ устраняет противоречия между ресерчами и фиксирует 6 решений Архитектора.

---

## 0. Устранённые противоречия ресерчей

| # | Противоречие в источниках | Утверждённый контракт VESPERA |
| ---: | :--- | :--- |
| 1 | `RESEARCH_ACOUSTIC.md` задаёт классический зал `Bass Ratio 1.10–1.35`, что противоречит инвертированному $T_{60}(f)$ из `RESEARCH_DSP.md` (`T60_low 0.4–1.0 s`, `T60_air 3–12 s`) | **`AETHER`: `Bass Ratio < 0.70`, `Treble Ratio > 1.15`.** Теплота низа создаётся `CHAMBER + WARMTH` и контролируется Тристимулусом $T_2 \in [0.40, 0.65]$. |
| 2 | В `RESEARCH_ACOUSTIC.md` для виолончели $A_0$ указан как «около 65 Гц» (это открытая струна `C2`, не воздушный резонанс) | **$A_0$ виолончели = `82–104 Hz`** ($Q \approx 20\text{–}35$); для полуакустики баритона рабочая зона $A_0$ сдвигается в `74–125 Hz` (`ADV_FHOLE_AIR`). |
| 3 | «Растяжение атаки 10–30 мс» в `RESEARCH_ACOUSTIC.md` может читаться как задержка прямого тракта | Прямой тракт `WARMTH Stage 1` сохраняет **0-ms ощущение под пальцами**; 10–30 мс (`CHAMBER`) и 45–110 мс (`STRINGS/CELLO`) — строго параллельные резонансные слои. |
| 4 | `RESEARCH_ACOUSTIC.md` разрешает терции/септимы в арфе без точной границы | Регистровая маска `STRINGS`: в `C2–G2` (`65–98 Hz`) `ML Harmony Brain` подавляет терции (3), секунды (2) и септимы (7) **$\ge 12\text{ dB}$**; богатые надстройки (`add9`, `m9`, `maj7`) раскрываются выше `A2 (110 Hz)`. |
| 5 | Кривые ручек и 48 полей описаны качественно | Зафиксированы точные формулы tapers и таблица 48 полей `ParameterSnapshot` (раздел 4). |
| 6 | UI-бюджет `assets/ <= 5.0 MiB`, маска эф по `lum<22`, центр дуги `VOICING` от отверстия | Бюджет поднят до **`<= 6.0 MiB`**; маска полости эф в `5A` — по разности `glow_v4 - v1`; углы `VOICING` считаются от центра отверстия `(1532.0, 1024.5)` в порядке **`PIANO (левый) / CELLO (верхний центр) / ORGAN (правый)`** (`(1482.22, 962.05) = PIANO`, `(1536.38, 938.92) = CELLO`, `(1590.13, 962.32) = ORGAN`; конфликта с артом нет, в `audit_iter_0.py` были перепутаны имена переменных). |

---

## 1. Шесть решений Архитектора (обязательны к исполнению)

### 1.1. Инвертированный `AETHER` и `Bass Ratio`
- Контракт `AETHER`: **`Bass Ratio < 0.70`**, **`Treble Ratio > 1.15`** (измеряются `vespera_eval.iso3382_metrics`).
- Инвертированный $T_{60}(f)$ при `STRETCH = 8 s` (инвариант #6):
  `T60(125 Hz) ∈ [0.4, 1.1] s`, `T60(4 kHz) ∈ [7.2, 8.8] s`, `T60(16 kHz) < 1.5 s`.
- Теплота низа — ответственность Полюса A (`CHAMBER + WARMTH`), а не хвоста `AETHER`.
- `ADV_AETH_LOW_DECAY` (`0.3..2.0 s`, default `0.7 s`) задаёт $T_{60,\text{low}}$ ниже `180 Hz`;
  `ADV_AETH_AIR_FREQ` (`1200..5000 Hz`, default `2200 Hz`) — точка перегиба к воздушному $T_{60,\text{air}}$.

### 1.2. Физика $A_0$ виолончели
- Воздушный резонанс Гельмгольца через эфы: **`A0 = 82–104 Hz`**, $Q \approx 20\text{–}35$ (в DSP-реализации $Q_{\text{DSP}} \in [3.5, 5.5]$).
- Морфинг `VOICING`:
  - `PIANO`: `A0 ≈ 105–126 Hz` (K≈1.08), плотная негармоническая сетка мод Ege et al.;
  - `CELLO`: `A0 ≈ 82–104 Hz` (базовый `A0 = 78–90 Hz` с `ADV_BODY_SIZE=1.0`), форманта подставки `1.1–1.6 kHz` (`+2.5 dB`);
  - `ORGAN`: квази-гармонизация мод вокруг `1, 2, 3, 4, 6×` базового резонанса, ослабление `200–350 Hz`, усиление `600–2400 Hz`.
- Воздушный резонанс управляется `ADV_FHOLE_AIR` (`74–125 Hz`, вес $A_0$), размер деки — `ADV_BODY_SIZE` (`0.80..1.25`, $f_k' = f_k / K$).

### 1.3. Нулевая воспринимаемая задержка атаки
- `WARMTH Stage 1` (прямой тракт): **0 ms** групповой задержки на ощущение атаки:
  - `Hammer Felt` — динамический 1-полюсный TPT LPF `fc(n) ∈ [1.8, 9.0] kHz`
    (`fc(n) = f_min + (f_max - f_min) * env_fast(n)^0.7`, attack `1.5 ms`, release `35 ms`);
  - мягкая микро-компрессия первых `5–12 ms` (асимметричная, без размытия фронта);
  - прямое включение в сумматор (dry-warmed) без задержки.
- `CHAMBER` (10–30 мс нарастание модальных огибающих) и `STRINGS` (`Bowed/Cello`: 45–110 мс;
  `Piano`: 0 ms возбуждение волноводов, но излучение через деку — параллельный слой) **не задерживают**
  прямой тракт: они складываются параллельно (см. раздел 2).

### 1.4. Защита критических полос Барка в `STRINGS`
- Регистровая маска для нижней октавы `C2–G2` (`65–98 Hz`, первые 8 струн `C2..G2`):
  - веса ступеней: тоника (1) и квинта (5) сохраняются;
  - терция (3), секунда (2) и септима (7) подавляются минимум на **`-12 dB`**
    (множитель $\le 0.251$ в векторе возбуждения $w_i$);
  - выше `A2 (110 Hz)` маска снимается: разрешены `add9`, `m9`, `maj7`, `sus2`.
- Порог шероховатости: Roughness аккордов `Cm(add9)`/`Em9` в Drop C# — `<= 0.45 Asper` (цель `0.35–0.45`).
- Дополнительно: спад $T_{60}$ струн выше `3 kHz` быстрее в 2 раза; добротность $Q$ верхних обертонов ограничена.

### 1.5. Кривые ручек и 48 полей `ParameterSnapshot`
- Все 48 параметров заморожены строго по `docs/PARAMETER_REGISTRY.md`; таблица в разделе 4
  проверяется автоматически (`registry_48_parity`, `validate_iter_1a.py`).
- `ParameterSnapshot` — POD: `struct alignas(64) ParameterSnapshot { std::array<float, 48> v; };`
  Индексы — `enum class Param : uint8_t { CORE_WARMTH = 0, ..., ADV_ROUTING_MODE = 47 };`
  Хранятся **raw-значения** в единицах реестра (не нормализованные), все Float — `float32`,
  Choice/Bool — индекс опции как float (`0..N-1`); нормализация в `0..1` выполняется в DSP
  (для log-осей — через `log(v/min)/log(max/min)`), чтобы APVTS и `vespera_cli` были идентичны.

### 1.6. UI-решения из Итерации 0
- Бюджет `assets/` — **`<= 6.0 MiB`** (5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4`,
  унификация 2 негорящих линз LED).
- Маска полости эф для процедурных струн в `5A`: `mask = (glow_v4 - v1) > threshold`
  (морфология + сохранённые контуры из `cv_audit_iter_0.json`), а не `lum < 22`.
- Углы `VOICING` считаются от центра отверстия `(1532.0, 1024.5)` в порядке
  **`PIANO` (левый) / `CELLO` (верхний центр) / `ORGAN` (правый)**.
- **Конфликта с артом нет:** физические точки `vespera_frame_v1.png` идут именно в нужном порядке:
  `(1482.22, 962.05) = PIANO` (левая), `(1536.38, 938.92) = CELLO` (верхний центр),
  `(1590.13, 962.32) = ORGAN` (правая). В `audit_iter_0.py` Итерации 0 были перепутаны имена
  переменных `PIANO` и `CELLO` при разметке ролей; в Итерации 1B скрипт и
  `cv_audit_iter_0.json` исправлены, геометрия (центры точек, описанная окружность,
  симметрия `0.22°`) не изменилась. В UI `5A` углы секторов считаются от центра отверстия
  `(1532.0, 1024.5)` и привязываются к этим трём точкам напрямую.

---

## 2. Сквозной сигнальный граф (Фазы `1B .. 4B`)

```text
Stereo / Mono DI Input (x_L, x_R)
 │
 ├─► [Sidechain] ML Harmony Brain (0 ms аудио-задержки, строго ДО обработки)
 │      ├─ Decimator D = max(1, round(sr/6000)) -> fs_dec ≈ 6000 Hz
 │      ├─ 48 complex VQT resonators (C2..B5), B_k = f_k/16.82 + 14 Hz
 │      ├─ 50 features @ 100 Hz -> VesperaHarmNet (9222 params, < 60 KB .h)
 │      ├─ Online Bayesian Temperley HMM (24 states) + Entropy Gate
 │      └─ Telemetry alignas(64): chroma[12], key, H_t, w_key, chord_change
 │
 ├─► [1] WARMTH Stage 1 (0 ms)
 │      ├─ ADV_INPUT_TRIM (dB)
 │      ├─ Hammer Felt: dynamic TPT LPF 1.8..9 kHz + soft transient comp
 │      ├─ 2x HIIR SSE2 half-band OS -> Class-A triode ADAA1 (g, b) -> DC-block 15 Hz
 │      └─ output: w_L, w_R (пофазно-когерентный стерео-тракт)
 │
 ├─► [3] SYMPATHETIC STRINGS (0 ms, параллельно прямому тракту)
 │      ├─ pre-filter: HPF 85 Hz (12 dB/oct) + LPF 4.2 kHz (6 dB/oct) + transient tame
 │      ├─ 24 waveguides C2..B3: Thiran allpass δ∈[0.25,1.25], loss LPF, DC 18 Hz,
 │      │   loop soft-clip, L2-нормировка весов w_i(n) от ML + регистровая маска Барка
 │      ├─ modes: Piano / Cello (45–110 ms bloom) / Drone + LOCK RMS-AGC
 │      └─ send: (1 - ADV_STR_CHAMBER_SEND) напрямую в стерео-сумму +
 │                ADV_STR_CHAMBER_SEND на вход CHAMBER
 │
 ├─► [2] CHAMBER BODY (parallel direct + modal admittance)
 │      ├─ x_exc = x_warm + strings_to_chamber (HPF 55 Hz на модальный банк)
 │      ├─ 16 parallel TPT/ZDF SVF (4× __m128), PIANO/CELLO/ORGAN морфинг
 │      ├─ энергонормировка c_k = a_k / sqrt(Q_k), Q_DSP 4.5..9.5 в 180–400 Hz
 │      ├─ A0 f-holes (74–125 Hz) + wood deck + bridge formant 1.1–1.6 kHz
 │      ├─ controlled semi-hollow feedback: BPF 220 Hz–1.4 kHz, delay 4–8 ms,
 │      │   tanh-ADAA1 + RMS limiter G_loop < 0.92
 │      ├─ stereo deck: постоянное-power панорамирование g_L=cosθ, g_R=sinθ > 0
 │      └─ bас < ADV_SUB_ANCHOR_HZ (default 110 Hz): строгий Mid-якорь (Side = 0)
 │
 ├─► [1b] WARMTH Stage 2 — Opto-Sustain T4B
 │      ├─ положение: ADV_OPTO_POSITION = Post-Chamber (default) | Pre-Chamber
 │      ├─ 2-stage release (60 ms + 800 ms adaptive), attack 10 ms, knee 8 dB
 │      └─ makeup gain, RMS-стабилизация посыла
 │
 ├─► Routing (ADV_ROUTING_MODE): Serial | Parallel | Strings → Aether
 │
 ├─► [4] AETHER REVERB
 │      ├─ 0-ms 2-band Dual-Envelope Transient Suppressor (crossover 1.5 kHz)
 │      ├─ Pre-Delay 0..60 ms (default 22 ms, damper-aligned)
 │      ├─ 4-stage normalized energy-preserving lattice allpass (plate dispersion)
 │      ├─ 16-ch FWHT FDN (4× __m128), mutually prime L_i, passive 2-shelf T60(f)
 │      ├─ band-limited CFWR-ADAA1 shimmer (450 Hz–4.2 kHz, DC 120 Hz, α 0.02..0.08)
 │      ├─ Smart Piano Damper (ML Chord-Change, pre-delay aligned, refractory 180 ms)
 │      ├─ hidden LFO modulation (8 lines, ≤0.25 ms, ≤1.1 cent)
 │      └─ orthogonal outputs c_L (even lines) / c_R (odd lines), c_L^T c_R = 0
 │
 ▼
[SYS_MIX (dry/wet) + SYS_OUTPUT (-24..+12 dB) + SafetyLimiter (knee 0.80, ceiling -0.1 dBFS)]
 │
 ▼
Output (L, R)

Hard-Bypass: CORE_CHAMBER_ON == false && CORE_AETHER_ON == false
  -> 8 ms complementary linear/cosine crossfade -> bit-exact out[n] == in[n] (Null Test == 0.0).
```

`CORE_CHAMBER_ON` = Мастер-вкл Полюса A (`WARMTH + CHAMBER + STRINGS`);
`CORE_AETHER_ON` = Мастер-вкл Полюса B (`AETHER`, при `ADV_AETHER_LATCH = Momentary Freeze` —
удержание Freeze). `CORE_HARMONY`: `RAW` (ML только хромa без адаптации), `ADAPT` (онлайн HMM),
`LOCK` (заморозка весов $\tilde{w}_i$ + RMS-AGC).

---

## 3. Спецификация C++20-графа модулей (`1B .. 4B`)

Требования ко всем файлам: C++20, без JUCE в `src/dsp/`, без динамических аллокаций и мьютексов в
`processBlock`, SSE2-only (`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`),
`ScopedNoDenormals` (MXCSR FTZ+DAZ) на входе `processBlock`, все коэффициенты пересчитываются из
`sampleRate` в `prepareToPlay` (инвариантность Multi-SR `44.1/48/88.2/96/192 kHz`).

### 3.1. `src/dsp/parameter_registry.h`
- Единый источник правды для 48 ID: `enum class Param : uint8_t`, `constexpr ParamSpec kRegistry[48]`
  (id string, min, max, default, type, choices, log-skew flag, mapping function pointer).
- Используется и `Vespera_VST3` (APVTS binding), и `vespera_cli` (парсер флагов).
- `ParameterSnapshot` POD + `normalize(Param, float raw)` / `denormalize` для tapers.

### 3.2. `src/dsp/vespera_engine.h/.cpp`
- Владеет подсистемами, `processBlock(const float* const* in, float* const* out, int n)`.
- Hard-bypass: `8 ms` complementary crossfade; при выключенных полюсах точное копирование
  `memcpy` (побитовый Null Test).
- `Zero-Idle Hibernation`: детектор тишины (`|x| < 1e-20` на шине + состояние), при простое
  переводит резонансные модули в zero-skip режим (ускорение `>= 3×`), пробуждение 0 сэмплов.
- `SYS_MIX`: равномощный dry/wet микс; `SYS_OUTPUT`: линейный gain в dB.
- `SafetyLimiter`: мягкое колено `knee = 0.80` (относительно FS), потолок `-0.1 dBFS`
  (`10^(-0.1/20) ≈ 0.98855`), 4-кратная SSL-подобная огибающая/предсказание, без клиппинга.
- Double-buffered/atomic обмен с UI (`std::atomic<float>` telemetry), `AsyncUpdater` только в
  processor-слое; `SYS_MIDI_CHANNEL` фильтрует MIDI-события; `PLAY`-безопасный reset.

### 3.3. `src/dsp/warmth_stage.h`
- `Hammer Felt`: 1-pole TPT LPF с динамическим `fc(n)` (`1.8..9 kHz`, attack 1.5 ms / release 35 ms),
  мягкая асимметричная микро-компрессия атаки `5–12 ms`.
- `Class-A Triode ADAA1`: `f(x) = tanh(g*x + b) - tanh(b)`,
  `F1(x) = log(cosh(g*x+b))/g - x*tanh(b)`, устойчивая форма
  `log(cosh(z)) = |z| + log1p(exp(-2|z|)) - ln 2`, порог `ε = 1e-5`, санитайзер `|x| <= 16`.
- `2× HIIR SSE2` half-band oversampling (HIIR v1.50) до/после шейпера.
- `DC-blocker`: `H(z) = (1 - z^-1)/(1 - R z^-1)`, `R = exp(-2π*15/sr)`.
- `Opto T4B` (`Stage 2`): attack 10 ms, двухступенчатый release (`60 ms` + `800 ms` weighted),
  knee 8 dB, `ADV_OPTO_SUSTAIN` глубина, `ADV_OPTO_POSITION` переключение Pre/Post.
- Выход: стерео-когерентный `w_L, w_R` с нулевой задержкой прямого пути.

### 3.4. `src/dsp/chamber_stage.h`
- 16-mode parallel TPT/ZDF SVF, упаковано в `4× __m128` (по 4 моды на регистр SSE2),
  формулы Zavalishin/Simper: `g=tan(πf/sr)`, `r=1/Q`, `b1=1/(1+g(g+r))`, `b2=g*b1`, `b3=g*b2`,
  `v=u-s2`, `y_bp=b1*s1+b2*v`, `y_lp=s2+b2*s1+b3*v`, обновление `s1,s2`.
- Морфинг `PIANO / CELLO / ORGAN`: таблицы 16 базовых частот и амплитуд, `K = ADV_BODY_SIZE`,
  сглаживание коэффициентов на сэмпл (smoother 5–15 ms против zipper/треска).
- `Q_DSP`: `A0` 3.5–5.5; `180–400 Hz` 4.5–9.5; `>550 Hz` 8–16 (масштабируются `ADV_BODY_DAMPING`).
- Нормировка энергии мод `c_k = a_k / sqrt(Q_k)`; `ADV_FHOLE_AIR` управляет весом $A_0$.
- Semi-hollow feedback: BPF `220 Hz–1.4 kHz`, delay `4–8 ms`, soft clip ADAA1, RMS-лимитер
  петли `G_loop < 0.92` при уровне выше `-14 dBFS`; глубина от `ADV_FEEDBACK_BLOOM`.
- Стерео-дека: `g_L = cos θ_k`, `g_R = sin θ_k > 0` (`θ_k ∈ [0.15π, 0.35π]`, чередование),
  `ADV_SOUNDBOARD_WIDTH`; Mid-якорь ниже `ADV_SUB_ANCHOR_HZ` (Side-канал обнуляется LR-4).

### 3.5. `src/dsp/strings_stage.h`
- 24 digital waveguide: ноты `C2..B3` (MIDI 36..59), `f_i = 440*2^((m_i-69)/12)`, `sr`-зависимые
  длины линий; дробная задержка — 1st-order Thiran allpass с `δ ∈ [0.25, 1.25]`
  (`a1 = (1-δ)/(1+δ)`), целая часть сдвигается на 1 сэмпл при `δ < 0.25`.
- Петля: loss LPF (`ADV_STR_BRIGHTNESS` 1.5–8 kHz, `ADV_STR_DECAY` 0.5–8 s), DC-block 18 Hz,
  loop soft-clip `y = tanh(κx)/κ` (`κ ≈ 0.25`), 1st-order dispersion allpass
  (`ADV_STR_INHARMONICITY`), micro-detune октавных пар (`ADV_STR_DETUNE` 0..10 ct) и
  асимметричная точка съёма `p_i ∈ [0.18, 0.37]`.
- Вход: HPF 85 Hz + LPF 4.2 kHz + transient tame; персональные веса `w_i(n)` от ML,
  L2-нормировка `w_i / sqrt(sum w_j^2 + eps)`; регистровая маска Барка (раздел 1.4).
- Режимы `ADV_STR_MODE`: `Piano` (прямое возбуждение, `T60` 3.5 s → 1.2 s по частоте),
  `Cello` (bloom attack 45–110 ms, `ADV_STR_SWELL_MS`, LFO 0.22–0.48 Hz ±4 cent, bridge coupling 0.08/N),
  `Drone` (LOCK) с петлевым RMS-AGC `g_loop = clip(g0*(E_target/E_rms)^0.05, 0.990, 0.9998)`.
- `ADV_STR_OCTAVE_SPAN` (`Low/Balanced/Upper`) перераспределяет веса между `C2..B2` и `C3..B3`.
- Выход: `1 - ADV_STR_CHAMBER_SEND` напрямую в сумму, `ADV_STR_CHAMBER_SEND` — на вход `CHAMBER`.

### 3.6. `src/dsp/ml_harmony_brain.h`
- Дециматор: 4-порядковый IIR Butterworth LPF `fc = 2.2 kHz`, `D = max(1, round(sr/6000))`,
  фактический `fs_dec = sr/D` (48 kHz → 6000, 96 kHz → 6000 при D=16, 44.1 kHz → 6300 при D=7).
- VQT: 48 комплексных 1-полюсных резонаторов `C2 (65.41 Hz) .. B5 (987.77 Hz)`,
  `B_k = f_k/16.82 + 14.0 Hz`, `r_k = exp(-π B_k / fs_dec)`,
  `z_k[m] = r_k e^{j2π f_k/fs_dec} z_k[m-1] + (1-r_k) x_dec[m]` (12 векторов `__m128` Re/Im).
- Признаки @ 100 Hz (hop = `round(fs_dec/100)`): `u_k = ln(1 + 10|z_k|)` (48) + spectral flux +
  RMS = 50 features.
- `VesperaHarmNet` (статический header весов `< 60 KB`, **9 222 параметра float32 ≈ 36.9 KB**):
  1. Pitch-Conv1D `(1,48)->(12,48)`, k=13 (168 params);
  2. Octave-Folded Projection 4 октавы ×12 → 12×16 (784);
  3. Pitch-Circular Conv1D `(16,12)->(8,12)` k=5 cyclic (648);
  4. Bottleneck Dense `98->32` ReLU (3168);
  5. Causal Tiny GRU `32->24` (4104);
  6. Multi-Head Dense `24->14` = 12 Chroma + 1 Chord-Change + 1 Voicing (350).
  Выходы: `c_hat[12] ∈ [0,1]` (sigmoid), `p_chg ∈ [0,1]`, `v_t ∈ [0,1]`.
- Онлайн-байесовский трекер Temperley: 24 состояния (12 major + 12 minor), профили Temperley,
  забывание `λ = exp(-Δt/τ_key)`, `τ_key = ADV_ML_ADAPT_SPEED` (3–20 s), переходная матрица
  `A` (diag 1-p_mod, p_mod≈0.002/фрейм, квинты/параллели 0.5 p_mod, пол 0.5 p_mod/20),
  `P_t(k) ∝ (P_pred(k))^γ_mem exp(v_t ℓ_t(k))`, `γ_mem = exp(-Δt/τ_key)`.
- Энтропийный гейт: `H_t = -Σ P ln P / ln 24`,
  `w_ent = clip((0.65 - H_t)/0.40, 0, 1)`, `w_inst = σ(6*(max_corr - 0.25))` (attack 30 ms),
  `w_key = w_ent * w_inst`; чувствительность `ADV_ML_ENTROPY_GUARD`.
- Целевой вектор: `g_str(t) = (1 - η_adapt w_key) c_hat + η_adapt w_key Σ_k P_t(k) π_k`,
  `η_adapt = ADV_ML_ADAPT_DEPTH`, `π_k` — бинарная диатоническая маска (с учётом `ADV_ML_SCALE_BIAS`:
  `Auto (ML)`, `Chromatic`, `Major/Minor`, `Dark Modal`).
- Детектор смены аккорда: `p_chg > θ_chg` (`ADV_ML_CHORD_SENS`), удержание `ADV_ML_DAMPER_HOLD_MS`
  (`60..240 ms`, default `120 ms`), рефрактерный таймер `180 ms`, гейт `v_t > 0.35`.
- Телеметрия для `Chroma Astrolabe`: `struct alignas(64) HarmonyTelemetry { float chroma[12];
  float key_major[12]; float key_minor[12]; float entropy; float w_key; float p_chg;
  int key_index; uint32_t frame_counter; ... };` — lock-free atomic snapshot для UI.
- Все буферы фиксированного размера; никаких аллокаций в `processBlock`.

### 3.7. `src/dsp/aether_stage.h`
- **Transient Suppressor (0 ms, 2-band)**: фазокогерентный кроссовер 1-го порядка `1.5 kHz`;
  Low-Mid `< 1.5 kHz`: fast `1.5/25 ms`, slow `25/120 ms`, `γ=1.2`, `g_floor=0.25`;
  High `> 1.5 kHz`: fast `0.4/18 ms`, slow `35/140 ms`, `γ=2.0`, `g_floor=0.06`;
  `g_tr = clip(((E_slow+ε)/(E_fast+ε))^γ, g_floor, 1)`, сглаживание 1 ms; глубина `ADV_AETH_TRANSIENT_CUT`.
- **Pre-Delay**: `ADV_AETH_PREDELAY_MS` (0..60 ms, default 22 ms, согласован с Damper).
- **Plate Dispersion**: 4-каскадный энергосохраняющий нормализованный lattice-allpass:
  `[y;u] = [[g, sqrt(1-g^2)],[sqrt(1-g^2), -g]] [x; u_{n-M}]`; глубина `ADV_AETH_DISPERSION`;
  модуляция `g_n` интерполируется на сэмпл (строго ортогонально на каждом сэмпле).
- **16-ch FWHT FDN** (`4× __m128`), взаимно простые длины при 48 kHz:
  `[1399, 1511, 1627, 1759, 1901, 2039, 2179, 2333, 2477, 2633, 2791, 2953, 3119, 3271, 3413, 3547]`
  (масштабируются `nextPrime(round(τ_i*sr))` для других SR); матрица `U = H_16 / 4`,
  строго ортогональна `||U^T U - I||_F < 1e-5`.
- **Пассивный инвертированный $T_{60}(f)$**:
  `g_base = min(10^(-3 L_i/(T60_air fs)), 0.9997)`;
  low-shelf 1-го порядка `f_lo = 180 Hz`, `G_lo = 10^(-3 L_i/(T60_low fs)) / g_base < 1`;
  high-shelf 1-го порядка `f_hi = 10.5 kHz`, `G_hi = 10^(-3 L_i/(T60_nyq fs)) / g_base < 1`,
  `T60_nyq ≈ 0.7 s`; `T60_air = CORE_STRETCH`; `max |H_abs,i| <= 0.9997`.
- **CFWR-ADAA1 Shimmer**: полосовой сайдчейн `450 Hz–4.2 kHz`, `|x|` через ADAA1
  (`(x|x| - x_prev|x_prev|)/(2(x-x_prev))`), DC-block `120 Hz`, микро-инжекция `α ∈ [0.02, 0.08]`
  (масштабируется `ADV_AETH_CFWR_SHIMMER` и taper `SHEEN`); без питч-шифтера.
- **Smart Piano Damper**: триггер от ML; attack `15 ms` до `T60_damp ∈ [120, 220] ms`,
  hold `ADV_ML_DAMPER_HOLD_MS` (60..240 ms), release `80–120 ms`, рефрактер 180 ms;
  `g_eff = g_base * (g_damp/g_base)^(1-d(n))`, `g_damp < g_base < 1` (строго сжимающий);
  глубина `ADV_AETH_DAMPER_DEPTH`; pre-delay 22 ms не даёт «откусить» новый аккорд.
- **Скрытая модуляция**: 8 из 16 линий, `f_LFO ∈ [0.13, 0.41] Hz`, `Δτ <= 0.25 ms`
  (`<= 1.1 cent`), глубина `ADV_AETH_MOD_DEPTH`; модулируемые allpass — только normalized lattice.
- **Стерео-выход**: `c_L` — чётные линии (0,2,..,14), `c_R` — нечётные (1,3,..,15),
  `c_L^T c_R = 0`, `||c_L+c_R||^2 = ||c_L||^2 + ||c_R||^2` (энергопаритет в моно ±0.5 dB).

---

## 4. Кривые ручек (Weber–Fechner tapers) и `ParameterSnapshot` (48 полей)

### 4.1. Формулы отображения `0..1` для 6 `CORE_*` ручек
Пусть `x ∈ [0,1]` — нормализованный ход ручки (для `CORE_STRETCH` `x = ln(T/0.5)/ln(24)`):

| Ручка | Закон | Формула DSP-таргета | Точка `x = 0.5` | `x = 1.0` |
| :--- | :--- | :--- | :--- | :--- |
| `CORE_WARMTH` | `x^1.5` (сатурация) + `x^0.8` (войлок) + fade-to-unity | `r_w = clip(x/0.05, 0, 1)`; `g = 1.0 + 1.8*x^1.5*r_w`; `b = (0.15 + 0.13*ADV_TRIODE_BIAS/100)*r_w`; `w_felt = x^0.8*r_w`; `fc_max = 9000 - 3600*w_felt` (Гц), `f_min = 1800`; T4B GR `3.0*x^1.5*r_w` дБ. При `x = 0%` движок выходит на чистый линейный unity (`g -> 1.0`, `b -> 0.0`, войлок и опто полностью bypass), без ступеньки на `[0, 0.05]` | `g=2.04`, `w=0.574`, `fc_max=6934 Hz`, GR `1.06 dB` | `g=2.80`, `fc_max=5400 Hz`, GR `3.0 dB` |
| `CORE_CHAMBER` | лог в дБ + S-кривая фидбэка + fade-to-zero | `r_c = clip(x/0.05, 0, 1)`; `G_ch_dB = -30 + 30*x`, ампл. `G_ch = r_c * 10^(G/20)`; `fb_dB = -30 + 24*S(x)`, `S(x)=x^2(3-2x)`, ампл. `fb = r_c * 10^(fb/20)`; `A0_gain_dB = -0.5 + 5*x`. На `[0, 0.05]` плавная линейная рампа к **точному `0.0`** (на `0%` дека и фидбэк выключены полностью, а не `-30 dB`) | `r=1`, `G=-15 dB`, `fb=-18 dB`, `A0=+2.0 dB` | `G=0 dB`, `fb=-6 dB`, `A0=+4.5 dB` |
| `CORE_STRINGS` | `x^1.8` | `A_str = x^1.8` (линейная ампл. посыла струн) | `0.287` (`-10.9 dB`) | `1.0` (`0 dB`) |
| `CORE_STRETCH` | экспонента `0.5..12 s` | `T_air = 0.5 * 24^x` (непосредственно `T60_air`; APVTS skew `log`) | `T_air=2.45 s` | `T_air=12.0 s` |
| `CORE_SHEEN` | `x^2.2` | `sheen = x^2.2`; CFWR gain `dB = -34 + 12*sheen`; `alpha = 0.02 + 0.06*sheen`; жёсткий потолок Sharpness `< 1.8 Acum` (гейт `vespera_eval.sharpness_din`) | `sheen=0.218` (`-31.4 dB`) | `sheen=1.0` (`-22 dB`, `α=0.08`) |
| `CORE_PEDAL` | S-кривая + fade-to-zero | `r_p = clip(x/0.05, 0, 1)`; `S(x)=x^2(3-2x)`; `send_dB = -24 + 24*S(x)`, ампл. `send = r_p * 10^(send_dB/20)`; `damper_depth_eff = r_p * S(x)*ADV_AETH_DAMPER_DEPTH/100`; `freeze = r_p * S(max(0,(x-0.85)/0.15))`. На `[0, 0.05]` плавная линейная рампа к **точному `0.0`** (на `0%` посыл и демпфер выключены полностью, а не `-24 dB`) | `r=1`, `S=0.5`, `send=-12 dB` | `S=1`, `send=0 dB` |

Дополнительно: `SYS_MIX` — равномощный `cos/sin` кроссфейд; `SYS_OUTPUT` — `10^(dB/20)`;
`ADV_INPUT_TRIM` — `10^(dB/20)`. Log-skew оси APVTS: `CORE_STRETCH`, `ADV_STR_DECAY`,
`ADV_STR_BRIGHTNESS`, `ADV_AETH_LOW_DECAY`, `ADV_AETH_AIR_FREQ`, `ADV_ML_ADAPT_SPEED`,
`ADV_SUB_ANCHOR_HZ`.

### 4.2. Полная таблица 48 параметров (`ParameterSnapshot`)

Индексы `Param` идут строго по номерам `#` (0..47). Тип `Float` — `float32` в единицах диапазона;
`Choice` — индекс опции `0..N-1`; `Bool` — `0.0`/`1.0`. Таблица побитово синхронизирована с
`docs/PARAMETER_REGISTRY.md` (проверяется `validate_iter_1a.py::registry_48_parity`).

| # | Param ID | Type | Range / Options | Default | Skew |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `CORE_WARMTH` | Float | `0.0 .. 100.0` | `35.0` | `%` / lin |
| 2 | `CORE_CHAMBER` | Float | `0.0 .. 100.0` | `50.0` | `%` / lin |
| 3 | `CORE_STRINGS` | Float | `0.0 .. 100.0` | `35.0` | `%` / lin |
| 4 | `CORE_STRETCH` | Float | `0.5 .. 12.0` | `4.0` | `s` / log |
| 5 | `CORE_SHEEN` | Float | `0.0 .. 100.0` | `45.0` | `%` / lin |
| 6 | `CORE_PEDAL` | Float | `0.0 .. 100.0` | `40.0` | `%` / lin |
| 7 | `CORE_HARMONY` | Choice | `RAW`, `ADAPT`, `LOCK` | `ADAPT` | 3-pos |
| 8 | `CORE_VOICING` | Choice | `PIANO`, `CELLO`, `ORGAN` | `PIANO` | 3-pos |
| 9 | `CORE_CHAMBER_ON` | Bool | `OFF`, `ON` | `ON` | switch |
| 10 | `CORE_AETHER_ON` | Bool | `OFF`, `ON` | `ON` | switch |
| 11 | `SYS_MIX` | Float | `0.0 .. 100.0` | `100.0` | `%` / lin |
| 12 | `SYS_OUTPUT` | Float | `-24.0 .. +12.0` | `0.0` | `dB` / lin |
| 13 | `SYS_MIDI_CHANNEL` | Choice | `Omni`, `1` .. `16` | `Omni` | 17-pos |
| 14 | `ADV_INPUT_TRIM` | Float | `-12.0 .. +12.0` | `0.0` | `dB` / lin |
| 15 | `ADV_HAMMER_ATTACK` | Float | `0.0 .. 100.0` | `40.0` | `%` / lin |
| 16 | `ADV_TRIODE_BIAS` | Float | `0.0 .. 100.0` | `45.0` | `%` / lin |
| 17 | `ADV_OPTO_SUSTAIN` | Float | `0.0 .. 100.0` | `35.0` | `%` / lin |
| 18 | `ADV_BODY_SIZE` | Float | `0.80 .. 1.25` | `1.00` | `×` / lin |
| 19 | `ADV_BODY_DAMPING` | Float | `0.0 .. 100.0` | `45.0` | `%` / lin |
| 20 | `ADV_FHOLE_AIR` | Float | `0.0 .. 100.0` | `50.0` | `%` / lin |
| 21 | `ADV_FEEDBACK_BLOOM` | Float | `0.0 .. 100.0` | `20.0` | `%` / lin |
| 22 | `ADV_STR_MODE` | Choice | `Piano`, `Cello`, `Drone` | `Piano` | 3-pos |
| 23 | `ADV_STR_DECAY` | Float | `0.5 .. 8.0` | `2.8` | `s` / log |
| 24 | `ADV_STR_BRIGHTNESS` | Float | `1500 .. 8000` | `4500` | `Hz` / log |
| 25 | `ADV_STR_INHARMONICITY` | Float | `0.0 .. 100.0` | `25.0` | `%` / lin |
| 26 | `ADV_STR_DETUNE` | Float | `0.0 .. 10.0` | `2.5` | `ct` / lin |
| 27 | `ADV_STR_CHAMBER_SEND` | Float | `0.0 .. 100.0` | `65.0` | `%` / lin |
| 28 | `ADV_STR_SWELL_MS` | Float | `0.0 .. 150.0` | `15.0` | `ms` / lin |
| 29 | `ADV_STR_OCTAVE_SPAN` | Choice | `Low`, `Balanced`, `Upper` | `Balanced` | 3-pos |
| 30 | `ADV_AETH_TRANSIENT_CUT` | Float | `0.0 .. 100.0` | `75.0` | `%` / lin |
| 31 | `ADV_AETH_LOW_DECAY` | Float | `0.3 .. 2.0` | `0.7` | `s` / log |
| 32 | `ADV_AETH_AIR_FREQ` | Float | `1200 .. 5000` | `2200` | `Hz` / log |
| 33 | `ADV_AETH_CFWR_SHIMMER` | Float | `0.0 .. 100.0` | `35.0` | `%` / lin |
| 34 | `ADV_AETH_DISPERSION` | Float | `0.0 .. 100.0` | `60.0` | `%` / lin |
| 35 | `ADV_AETH_PREDELAY_MS` | Float | `0.0 .. 60.0` | `22.0` | `ms` / lin |
| 36 | `ADV_AETH_DAMPER_DEPTH` | Float | `0.0 .. 100.0` | `65.0` | `%` / lin |
| 37 | `ADV_AETH_MOD_DEPTH` | Float | `0.0 .. 100.0` | `35.0` | `%` / lin |
| 38 | `ADV_ML_ADAPT_SPEED` | Float | `3.0 .. 20.0` | `8.0` | `s` / log |
| 39 | `ADV_ML_ADAPT_DEPTH` | Float | `0.0 .. 100.0` | `65.0` | `%` / lin |
| 40 | `ADV_ML_ENTROPY_GUARD` | Float | `0.0 .. 100.0` | `70.0` | `%` / lin |
| 41 | `ADV_ML_CHORD_SENS` | Float | `0.0 .. 100.0` | `60.0` | `%` / lin |
| 42 | `ADV_ML_DAMPER_HOLD_MS` | Float | `60.0 .. 240.0` | `120.0` | `ms` / lin |
| 43 | `ADV_ML_SCALE_BIAS` | Choice | `Auto (ML)`, `Chromatic`, `Major/Minor`, `Dark Modal` | `Auto (ML)` | 4-pos |
| 44 | `ADV_SOUNDBOARD_WIDTH` | Float | `0.0 .. 100.0` | `70.0` | `%` / lin |
| 45 | `ADV_SUB_ANCHOR_HZ` | Float | `60.0 .. 180.0` | `110.0` | `Hz` / log |
| 46 | `ADV_OPTO_POSITION` | Choice | `Pre-Chamber`, `Post-Chamber` | `Post-Chamber` | 2-pos |
| 47 | `ADV_AETHER_LATCH` | Choice | `Latch`, `Momentary Freeze` | `Latch` | 2-pos |
| 48 | `ADV_ROUTING_MODE` | Choice | `Serial`, `Parallel`, `Strings → Aether` | `Serial` | 3-pos |

---

## 5. Черновой контракт 14 заводских пресетов (5 категорий)

Числа — стартовые точки для калибровки в `2A–4A` на живых DI и синтетическом баритоновом корпусе;
основные CORE-значения задают тембр, ADV-значения уточняются на этапе реализации.

### 5.1. Amp-less Grand Baritone (4)

| # | Пресет | Роль / целевой характер | Стартовые параметры (CORE + ключевые ADV) | Целевые гейты |
| ---: | :--- | :--- | :--- | :--- |
| 01 | **Rachmaninoff Concert Grand** | Эталонный колокольный рояль в Drop C#/F | `VOICING PIANO`, `WARMTH 55`, `CHAMBER 45`, `STRINGS 40`, `STRETCH 45` (`≈2.7 s`), `SHEEN 35`, `PEDAL 45`, `HARMONY ADAPT`; `STR_MODE Piano`, `FHOLE_AIR 55`, `DAMPER_DEPTH 65` | `C80 ≈ 0 ± 2 dB`, `Sharpness 1.2–1.5 Acum`, `T2 0.45–0.62`, `BR < 0.70` |
| 02 | **Intimate Felt Upright** | Камерный тихий сустейн, мягкий войлок | `WARMTH 65`, `CHAMBER 25`, `STRINGS 20`, `STRETCH 22` (`≈1.0 s`), `SHEEN 10`, `PEDAL 25`; `HAMMER_ATTACK 80`, `OPTO_SUSTAIN 25` | `EDT 0.8–1.1 s`, `Sharpness 0.95–1.2`, `T3 < 0.25` |
| 03 | **Iron Bell Bass** | Монументальные октавные риффы, акцент `T2` и квинт `C2–G2` | `WARMTH 60`, `CHAMBER 55`, `STRINGS 50`, `STRETCH 30` (`≈1.3 s`), `SHEEN 30`, `PEDAL 35`; `TRIODE_BIAS 55`, `FEEDBACK_BLOOM 25`, `STR_OCTAVE_SPAN Low` | `T2 0.45–0.60`, `Roughness < 0.45 Asper`, `180–400 spread <= 4.5 dB` |
| 04 | **Romantic Nocturne** | Длинная волна, активная авто-педаль | `WARMTH 50`, `CHAMBER 50`, `STRINGS 55`, `STRETCH 62` (`≈3.6 s`), `SHEEN 45`, `PEDAL 70`; `DAMPER_DEPTH 75`, `HARMONY ADAPT` | `EDT/T30 0.85–1.05`, `Damper >= 20 dB/180 ms` |

### 5.2. Cello & Vocal Cantilena (3)

| # | Пресет | Роль / целевой характер | Стартовые параметры | Целевые гейты |
| ---: | :--- | :--- | :--- | :--- |
| 05 | **Solo Cello Cantilena** | Смычковая кантилена, `A0 82–104 Hz`, атака ~22 мс | `VOICING CELLO`, `WARMTH 70`, `CHAMBER 60`, `STRINGS 45`, `STRETCH 40` (`≈2.2 s`), `SHEEN 30`, `PEDAL 45`; `STR_MODE Cello`, `STR_SWELL_MS 45`, `FHOLE_AIR 65` | `A0` в `[82,104] Hz`, `T2 0.40–0.60`, `Odd/Even < 0.85`, форманта `1.5–2.5 kHz` |
| 06 | **Opera Bass-Baritone** | Грудной резонанс `~500 Hz` + певческая форманта `~2.8 kHz` | `VOICING CELLO`, `WARMTH 75`, `CHAMBER 55`, `STRINGS 40`, `STRETCH 35` (`≈1.7 s`), `SHEEN 45`, `PEDAL 35`; `TRIODE_BIAS 65`, `OPTO_SUSTAIN 55` | `T2 >= 0.45`, `Centroid 450–1200 Hz`, `Odd/Even < 0.85`, `Roughness < 0.45` |
| 07 | **Chamber Strings Trio** | Ансамбль виолончелей, фазовая декореляция | `VOICING CELLO`, `WARMTH 55`, `CHAMBER 65`, `STRINGS 60`, `STRETCH 45`, `SHEEN 35`, `PEDAL 50`; `SOUNDBOARD_WIDTH 85`, `STR_MODE Cello` | `IACC_late 0.15–0.35`, `mono_compat < 1.5 dB`, `Side < -40 dB < 120 Hz` |

### 5.3. Cathedral Organ & Drone (3)

| # | Пресет | Роль / целевой характер | Стартовые параметры | Целевые гейты |
| ---: | :--- | :--- | :--- | :--- |
| 08 | **Cathedral Principal 8'+4'** | Ровный органный сустейн, `EDT ~4.2 s` | `VOICING ORGAN`, `WARMTH 60`, `CHAMBER 55`, `STRINGS 40`, `STRETCH 72` (`≈5.0 s`), `SHEEN 35`, `PEDAL 55`; `OPTO_SUSTAIN 60` | `T1+T2 >= 0.65`, `EDT 3.8–4.8 s`, `Sharpness 1.0–1.4` |
| 09 | **Notre-Dame Mixture** | Яркое органное сияние, инвертированный `T60(f)` | `VOICING ORGAN`, `WARMTH 55`, `CHAMBER 50`, `STRINGS 45`, `STRETCH 78`, `SHEEN 75`, `PEDAL 50`; `AETH_CFWR_SHIMMER 60`, `AIR_FREQ 2400` | `Sharpness 1.45–1.70 Acum` (потолок `<1.8`), `Treble Ratio > 1.15` |
| 10 | **Sub-Bass Liturgy Drone** | Экстремальный дрон, чистый низ без гула | `VOICING ORGAN`, `WARMTH 55`, `CHAMBER 40`, `STRINGS 35`, `STRETCH 90` (`≈8.8 s`), `SHEEN 25`, `PEDAL 85`; `STR_MODE Drone`, `AETH_LOW_DECAY 0.55`, `ML_ENTROPY_GUARD 80` | `T60(125 Hz) < 1.1 s`, `Roughness < 0.35 Asper`, `BR < 0.70`, `DC < -70 dBFS` |

### 5.4. Bright Stretch Aether (2)

| # | Пресет | Роль / целевой характер | Стартовые параметры | Целевые гейты |
| ---: | :--- | :--- | :--- | :--- |
| 11 | **Silk Plate Bloom** | Максимальная дисперсия плейта, «вязкое растяжение» | `WARMTH 40`, `CHAMBER 40`, `STRINGS 35`, `STRETCH 65` (`≈4.0 s`), `SHEEN 55`, `PEDAL 65`; `AETH_DISPERSION 100`, `AETH_TRANSIENT_CUT 100`, `PREDELAY_MS 24` | `Tail SFM < 0.04`, `HNR > 12 dB`, `C80 -2..+2 dB` |
| 12 | **Crystal Halo (No Shimmer)** | Воздушное сияние через полосовой `CFWR-ADAA1`, без «кристалликов» | `WARMTH 35`, `CHAMBER 40`, `STRINGS 40`, `STRETCH 60`, `SHEEN 85`, `PEDAL 55`; `AETH_CFWR_SHIMMER 80`, `AIR_FREQ 2800`, `STR_MODE Piano` | `Sharpness 1.5–1.8 Acum` (потолок `<1.8`), `Treble Ratio > 1.15`, `Tail SFM < 0.06` |

### 5.5. TENEBRAE → VESPERA Hybrid (2)

| # | Пресет | Роль / целевой характер | Стартовые параметры | Целевые гейты |
| ---: | :--- | :--- | :--- | :--- |
| 13 | **Dark Cathedral Lead** | Плотный триодный драйв, читаемое соло поверх микса | `WARMTH 80`, `CHAMBER 45`, `STRINGS 30`, `STRETCH 45`, `SHEEN 40`, `PEDAL 45`; `TRIODE_BIAS 60`, `OPTO_SUSTAIN 45`, `AETH_DISPERSION 70` | `C80 +1.5 ± 1.5 dB`, `T3 0.30–0.45`, `SNAR > 70 dB (WARMTH)` |
| 14 | **Monolith Baritone Wall** | Монументальная стена, широкий стерео-разнос, поющий фидбэк | `WARMTH 65`, `CHAMBER 70`, `STRINGS 65`, `STRETCH 55`, `SHEEN 50`, `PEDAL 60`; `FEEDBACK_BLOOM 45`, `SOUNDBOARD_WIDTH 100`, `HARMONY LOCK` | `IACC_late < 0.25`, `mono_compat < 1.5 dB`, `180–400 spread <= 4.5 dB`, `0 NaN/Inf` |

---

## 6. Контракт «Искусственного уха» (`src/scripts/vespera_eval.py`)

Модуль чистый `numpy/scipy/soundfile` (без обязательного `mosqito`), два домена:

- **Домен A (ISO 3382-1):** `schroeder_edc`, `iso3382_metrics` (EDT/T20/T30, EDT/T30, C80,
  Bass Ratio, Treble Ratio, IACC_early/late), `mono_compat_1_3_oct`.
  Для `AETHER`: `Bass Ratio < 0.70`, `Treble Ratio > 1.15`, `EDT/T30 ∈ [0.85, 1.05]`,
  `C80 ∈ [-2, +2] dB`, `IACC_late ∈ [0.15, 0.35]`, моно-совместимость `< 1.5 dB`.
- **Домен B (музыкальный сигнал):** `sharpness_din` (DIN 45692:2009, стационарная модель Zwicker,
  24 критические полосы, `S = 0.11 ΣN'g(z)z / ΣN'`), `roughness_plomp_levelt` (Plomp–Levelt /
  Sethares, `d(x)=exp(-3.5x)-exp(-5.75x)`), `fluctuation_strength` (огибающая 1–16 Hz, пик 4 Hz),
  `tristimulus` (T1/T2/T3 + Odd/Even), `spectral_centroid`, `tail_sfm` (Welch power, окно
  `0.5..2.0 s`), `hnr_db`, `audio_stats` (DC/Peak/RMS/Crest/non-finite),
  `chromatic_180_400_spread_db` (инвариант #8), `sweep_snar_db` (инвариант #7, аналитическая
  демодуляция свипа + FIR-ФНЧ огибающей).
- **Калибровка** (`src/scripts/validate_iter_1a.py`): экспоненциальный IR `T60=4.0 s`,
  стерео-IACC/моно, Sharpness sine/5k-noise, Roughness `100+119` vs `100+200`, Тристимулус
  чёт/нечет, `registry_48_parity`, baseline-профили 7 синтетических WAV.
- **Сверка `mosqito 1.2.1`:** пакет импортируется и работает на `numpy 2.0.2` (проверено в
  изолированном `/tmp`-каталоге без изменения `.venv`); тем не менее в обязательный CI-контур
  он не включён (тянет `pyuff`, нестабильный API `sharpness_din_tv`), эталонные формулы
  реализованы напрямую.

---

## 7. Маппинг 11 инвариантов AGENTS.md на гейты будущих Фаз B

| # | Инвариант | Инструмент проверки |
| ---: | :--- | :--- |
| 1 | Real-Time Safety | статический аудит + `operator new` hook, `vespera_cli` |
| 2 | Hard-Bypass & Silence | `vespera_cli` Null Test / Silence Sweep, `audio_stats` |
| 3 | CPU & Denormals | `vespera_cli` timing, тишина 60 s, Hibernation ratio |
| 4 | Устойчивость & DC | `audio_stats`, `non_finite_count`, `SafetyLimiter` |
| 5 | Пассивность FDN | unit-тест FDN `max|H_abs| <= 0.9997`, `||U^T U - I||_F < 1e-5` |
| 6 | Инвертированный `T60(f)` | `iso3382_metrics` по октавам |
| 7 | Антиалиасинг ADAA1 | `sweep_snar_db` (`>70 dB WARMTH`, `>65 dB CFWR`) |
| 8 | Защита баритона от гула | `chromatic_180_400_spread_db` (`<=4.5 dB`) |
| 9 | ML-задержка & энтропия | протокол задержки Chroma/Chord-Change, `w_key < 0.15 < 100 ms` |
| 10 | Smart Piano Damper | спад хвоста `>=20 dB / 180 ms`, детектор щелчков |
| 11 | Моно-совместимость & Multi-SR | `mono_compat_1_3_oct`, прогон 44.1/48/88.2/96/192 kHz |
