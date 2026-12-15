# VESPERA — Канонический реестр параметров APVTS (48 ID)

**Контракт:** ровно **48** параметров APVTS (`10 CORE_*` + `3 SYS_*` + `35 ADV_*`).
Запрещено добавлять, переименовывать или удалять ID после заморозки каркаса в `1B` без явного RFC и утверждения Архитектором.

**Non-APVTS состояние плагина** (хранится в `ValueTree` сессии / `PropertiesFile`, НЕ является параметрами APVTS):
- `MIDI_CC_MAP` (карта `CC 0..127 -> ParamID`, глобальная для инстанса),
- `mixLocked`, `reactiveArtwork`, `uiScale`, `tooltips`, слоты `A/B`, пользовательские пресеты `User`,
- `lockedChroma[12]` (сохранённый гармонический слепок при `CORE_HARMONY == LOCK`).

---

## 1. Лицевая панель — `CORE_*` (10 параметров)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `CORE_WARMTH` | Warmth | Float | `0.0 .. 100.0` | `35.0` | `%` / lin | Глубина Class-A триода, атаки молоточка и T4B сустейна |
| 2 | `CORE_CHAMBER` | Chamber | Float | `0.0 .. 100.0` | `50.0` | `%` / lin | Уровень параллельной деревянной деки (16 мод + f-holes) |
| 3 | `CORE_STRINGS` | Strings | Float | `0.0 .. 100.0` | `35.0` | `%` / lin | Уровень 24-голосной симпатической арфы (`0 ms`) |
| 4 | `CORE_STRETCH` | Stretch | Float | `0.5 .. 12.0` | `4.0` | `s` / log | Верхнее время растяжения волны $T_{60,\text{air}}$ в `AETHER` |
| 5 | `CORE_SHEEN` | Sheen | Float | `0.0 .. 100.0` | `45.0` | `%` / lin | Инвертированный воздушный баланс + CFWR-ADAA1 сияние |
| 6 | `CORE_PEDAL` | Pedal | Float | `0.0 .. 100.0` | `40.0` | `%` / lin | Посыл/баланс `AETHER` и активность Smart Piano Damper |
| 7 | `CORE_HARMONY` | Harmony | Choice | `RAW`, `ADAPT`, `LOCK` | `ADAPT` | 3-pos | Режим `ML Harmony Brain` (выкл / онлайн-адаптация / удержание аккорда) |
| 8 | `CORE_VOICING` | Voicing | Choice | `PIANO`, `CELLO`, `ORGAN` | `PIANO` | 3-pos | Акустическая модель корпуса и баланса формант |
| 9 | `CORE_CHAMBER_ON` | Chamber | Bool | `OFF`, `ON` | `ON` | switch | Левый футсвич (включает Полюс A: Warmth + Chamber + Strings) |
| 10 | `CORE_AETHER_ON` | Aether | Bool | `OFF`, `ON` | `ON` | switch | Правый футсвич (включает Полюс B: Aether; при Latch=Momentary — Freeze) |

*Правило Hard-Bypass:* при `CORE_CHAMBER_ON == false && CORE_AETHER_ON == false` после `8 ms` complementary crossfade движок переходит в побитовый bypass (`out[n] == in[n]`, `Null Test == 0.0`).

---

## 2. Системные параметры — `SYS_*` (3 параметра)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Место в UI |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 11 | `SYS_MIX` | Mix | Float | `0.0 .. 100.0` | `100.0` | `%` / lin | Top System Bar (+ Mix Lock) |
| 12 | `SYS_OUTPUT` | Output | Float | `-24.0 .. +12.0` | `0.0` | `dB` / lin | Top System Bar (перед SafetyLimiter) |
| 13 | `SYS_MIDI_CHANNEL` | MIDI Channel | Choice | `Omni`, `1` .. `16` | `Omni` | 17-pos | Advanced Tab V (`V. STAGE & MIDI`) |

---

## 3. Шторка `Advanced` — `ADV_*` (35 параметров; вместе с `SYS_MIDI_CHANNEL` = 36 контролов)

### Tab I — `I. WARMTH & CHAMBER` (8 карточек; Spotlight: `WARMTH`, `CHAMBER`)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 14 | `ADV_INPUT_TRIM` | Input Trim | Float | `-12.0 .. +12.0` | `0.0` | `dB` / lin | Входное согласование DI / преампа |
| 15 | `ADV_HAMMER_ATTACK` | Hammer Felt | Float | `0.0 .. 100.0` | `40.0` | `%` / lin | Динамический LPF контакта молоточка + упругость атаки |
| 16 | `ADV_TRIODE_BIAS` | Triode Bias | Float | `0.0 .. 100.0` | `45.0` | `%` / lin | Асимметрия Class-A триода (баланс 2-й и 3-й гармоник) |
| 17 | `ADV_OPTO_SUSTAIN` | Opto Sustain | Float | `0.0 .. 100.0` | `35.0` | `%` / lin | Глубина двухступенчатого опто-сустейна T4B |
| 18 | `ADV_BODY_SIZE` | Body Size | Float | `0.80 .. 1.25` | `1.00` | `×` / lin | Акустическое масштабирование частот мод деки $f_k / K$ |
| 19 | `ADV_BODY_DAMPING` | Wood Damping | Float | `0.0 .. 100.0` | `45.0` | `%` / lin | Затухание/добротность мод деки ($Q_{\text{DSP}}$) |
| 20 | `ADV_FHOLE_AIR` | F-Hole Air | Float | `0.0 .. 100.0` | `50.0` | `%` / lin | Вес воздушного резонанса Гельмгольца $A_0$ (`74–125 Hz`) |
| 21 | `ADV_FEEDBACK_BLOOM` | Acoustic Bloom | Float | `0.0 .. 100.0` | `20.0` | `%` / lin | Контролируемый поющий фидбэк полуакустической деки |

### Tab II — `II. SYMPATHETIC STRINGS` (8 карточек; Spotlight: `STRINGS`, `CHAMBER`)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 22 | `ADV_STR_MODE` | Harp Mode | Choice | `Piano`, `Cello`, `Drone` | `Piano` | 3-pos | Характер возбуждения (Overtones / Bowed Bloom / Organ Drone) |
| 23 | `ADV_STR_DECAY` | String Decay | Float | `0.5 .. 8.0` | `2.8` | `s` / log | Базовое время затухания $T_{60}$ симпатических струн |
| 24 | `ADV_STR_BRIGHTNESS` | String Tone | Float | `1500 .. 8000` | `4500` | `Hz` / log | Петлевой 1-полюсный LPF демпфирования струн |
| 25 | `ADV_STR_INHARMONICITY` | Dispersion | Float | `0.0 .. 100.0` | `25.0` | `%` / lin | Ингармоничность струны (1st-order allpass, стальной блеск) |
| 26 | `ADV_STR_DETUNE` | Micro Detune | Float | `0.0 .. 10.0` | `2.5` | `ct` / lin | Микрорасстройка октавных пар (разрушение гребёнки) |
| 27 | `ADV_STR_CHAMBER_SEND` | Bridge Coupling | Float | `0.0 .. 100.0` | `65.0` | `%` / lin | Доля сигнала струн, излучаемого через деревянную деку |
| 28 | `ADV_STR_SWELL_MS` | Bow Swell | Float | `0.0 .. 150.0` | `15.0` | `ms` / lin | Сглаживание атаки возбуждения (смычковый блум) |
| 29 | `ADV_STR_OCTAVE_SPAN` | Register Span | Choice | `Low`, `Balanced`, `Upper` | `Balanced` | 3-pos | Баланс нижней (`C2..B2`) и верхней (`C3..B3`) октав арфы |

### Tab III — `III. AETHER REVERB` (8 карточек; Spotlight: `STRETCH`, `SHEEN`, `PEDAL`)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 30 | `ADV_AETH_TRANSIENT_CUT` | Pluck Suppress | Float | `0.0 .. 100.0` | `75.0` | `%` / lin | Подавление щелчка медиатора до посыла в FDN (`0 ms`) |
| 31 | `ADV_AETH_LOW_DECAY` | Low Decay | Float | `0.3 .. 2.0` | `0.7` | `s` / log | Короткое $T_{60,\text{low}}$ ниже `180 Hz` (защита Drop E/F) |
| 32 | `ADV_AETH_AIR_FREQ` | Air Pivot | Float | `1200 .. 5000` | `2200` | `Hz` / log | Опорная частота инвертированного сияния верха |
| 33 | `ADV_AETH_CFWR_SHIMMER` | Harmonic Halo | Float | `0.0 .. 100.0` | `35.0` | `%` / lin | Глубина полосовой инжекции CFWR-ADAA1 (`450 Hz–4.2 kHz`) |
| 34 | `ADV_AETH_DISPERSION` | Plate Spread | Float | `0.0 .. 100.0` | `60.0` | `%` / lin | Глубина 4-каскадной lattice-allpass дисперсии плейта |
| 35 | `ADV_AETH_PREDELAY_MS` | Pre-Delay | Float | `0.0 .. 60.0` | `22.0` | `ms` / lin | Задержка посыла (по умолчанию `22 ms` — согласована с Damper) |
| 36 | `ADV_AETH_DAMPER_DEPTH` | Piano Damper | Float | `0.0 .. 100.0` | `65.0` | `%` / lin | Глубина очистки старого хвоста при смене аккорда |
| 37 | `ADV_AETH_MOD_DEPTH` | Silk Motion | Float | `0.0 .. 100.0` | `35.0` | `%` / lin | Скрытая модуляция линий (`<= 1.1 цента`, 0 слышимого хоруса) |

### Tab IV — `IV. ML HARMONY BRAIN` (6 карточек + 2-ячеечная `CHROMA ASTROLABE`; Spotlight: `STRINGS`, `PEDAL`)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 38 | `ADV_ML_ADAPT_SPEED` | Key Memory | Float | `3.0 .. 20.0` | `8.0` | `s` / log | Постоянная забывания байесовского трекера $\tau_{\text{key}}$ |
| 39 | `ADV_ML_ADAPT_DEPTH` | Key Pull | Float | `0.0 .. 100.0` | `65.0` | `%` / lin | Глубина подстройки добротности струн под лад $\eta_{\text{adapt}}$ |
| 40 | `ADV_ML_ENTROPY_GUARD` | Chromatic Guard | Float | `0.0 .. 100.0` | `70.0` | `%` / lin | Чувствительность энтропийного гейта к диссонансам |
| 41 | `ADV_ML_CHORD_SENS` | Damper Trigger | Float | `0.0 .. 100.0` | `60.0` | `%` / lin | Чувствительность детектора смены аккорда `VesperaHarmNet` |
| 42 | `ADV_ML_DAMPER_HOLD_MS` | Damper Wipe | Float | `60.0 .. 240.0` | `120.0` | `ms` / lin | Длительность удержания демпфера при смене гармонии |
| 43 | `ADV_ML_SCALE_BIAS` | Harmonic Bias | Choice | `Auto (ML)`, `Chromatic`, `Major/Minor`, `Dark Modal` | `Auto (ML)` | 4-pos | Приорный профиль тональности (Temperley / нейтральный / модальный) |

### Tab V — `V. STAGE & MIDI` (5 `ADV_*` + `SYS_MIDI_CHANNEL` + 2-ячеечная `MIDI CC LEARN MAP`; Spotlight: `CHAMBER`, `PEDAL`)

| # | Param ID | Display Name | Тип | Диапазон / Опции | Default | Ед. / Skew | Назначение |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 44 | `ADV_SOUNDBOARD_WIDTH` | Stereo Stage | Float | `0.0 .. 100.0` | `70.0` | `%` / lin | Ширина стерео-деки (положительно-знаковое панорамирование мод) |
| 45 | `ADV_SUB_ANCHOR_HZ` | Mono Anchor | Float | `60.0 .. 180.0` | `110.0` | `Hz` / log | Граница строгого Mid-якоря баса (100% моно-совместимость) |
| 46 | `ADV_OPTO_POSITION` | Opto Position | Choice | `Pre-Chamber`, `Post-Chamber` | `Post-Chamber` | 2-pos | Точка включения T4B сустейна (до или после деки/струн) |
| 47 | `ADV_AETHER_LATCH` | Aether Switch | Choice | `Latch`, `Momentary Freeze` | `Latch` | 2-pos | Поведение правого футсвича (вкл/выкл или удержание Freeze) |
| 48 | `ADV_ROUTING_MODE` | Pole Routing | Choice | `Serial`, `Parallel`, `Strings → Aether` | `Serial` | 3-pos | Топология стыковки Полюса A и Полюса B |