# VESPERA by FEDOROV — Продуктовый и архитектурный манифест

**Продукт:** VESPERA — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb  
**Формат:** Stereo VST3 & Standalone (Windows x64), Linux headless CLI QA  
**Лицензия:** GNU GPLv3  
**Целевая эстетика:** Поздний русский романтизм / Серебряный век (Рахманинов), светотень Рембрандта, камерная лютье-акустика тёмного ореха, латуни и Большого зала консерватории.

---

## 1. Миссия и место в линейке FEDOROV

Линейка FEDOROV строится как три ортогональных инструмента:
1. **Glitch Knight** (XV в., Богемия) — время, микро-лупинг и деконструкция.
2. **TENEBRAE** (XVII в., Караваджо) — нелинейность, преамп-скульптинг, лязг и синт-фузз перед хайгейн-усилителем.
3. **VESPERA** (рубеж XIX–XX вв., Рембрандт / Серебряный век) — физический резонанс дерева, адаптивная ML-гармония струн и сияющее растягивающее пространство.

**Главная задача VESPERA:** превратить сухой DI цельнокорпусной электрогитары или баритона (`29–30"`, Drop E `41.2 Hz` / Drop F `43.7 Hz` / C#1 `34.6 Hz` со слабой фундаментальной) — либо DI после лёгкого `CLANK` из TENEBRAE — в полноценный дышащий концертный инструмент (рояль / виолончель / орган) **без гитарного ампсима и кабинета 4×12**, сохраняя 100% моно-совместимость и ясность сложных аккордов (`add9`, `m9`, `sus2`, кластеры).

---

## 2. Четыре ортогональных DSP-модуля и сигнальный тракт

Модули физически разделены и не дублируют друг друга:

```text
Stereo / Mono DI Input
 │
 ├─► [Sidechain: ML Harmony Brain] (0 ms аудио-задержки; строго ДО обработки!)
 │      Decimated 6 kHz 48-bin VQT -> VesperaHarmNet (C++20 SSE2, ~9.2k params)
 │      -> 12-Chroma + Chord-Change + Voicing -> Online Bayesian Temperley Tracker + Entropy Gate
 │
 ▼
[1. WARMTH Stage 1] ──► Hammer Contact Dynamic LPF + Class-A Triode ADAA1 (2x HIIR SSE2) + DC Block
 │
 ├──(Parallel 0 ms)──► [3. SYMPATHETIC STRINGS] (24 Waveguides C2..B3, Thiran Allpass, ML weights)
 │                        │ (coupling into soundboard)
 ▼                        ▼
[2. CHAMBER BODY] ────► 16-Mode Parallel TPT/ZDF SVF (A0 f-holes + wood deck, PIANO/CELLO/ORGAN)
 │                        + Baritone <120 Hz Mono Anchor + Controlled Semi-Hollow Feedback
 ▼
[1b. WARMTH Stage 2] ─► Opto-Sustain T4B (Pre/Post switchable) + Soundboard Stereo Stage
 │
 ▼
[4. AETHER REVERB] ───► 0-ms 2-Band Transient Suppressor -> 22 ms Damper-Aligned Pre-Delay
                        -> 4-Stage Energy-Preserving Lattice Allpass Plate Dispersion
                        -> 16-Ch FWHT FDN (Inverted T60(f) + Band-Limited CFWR-ADAA1 Shimmer)
                        -> Smart Piano Damper (triggered by ML Chord-Change)
 │
 ▼
[SYS_MIX + SYS_OUTPUT + SafetyLimiter (-0.1 dBFS)]

```

1. **WARMTH (энергия и пение):** упругая «войлочная» атака молоточка, мягкая триодная Class-A сатурация (`ADAA1` в `2x HIIR`) с чётными гармониками и двухступенчатый опто-сустейн T4B.
2. **CHAMBER (дерево и эфы):** параллельный банк из 16 мод TPT/ZDF SVF (воздушный резонанс Гельмгольца $A_0$ + моды деки + форманта подставки), морфируемый между `PIANO / CELLO / ORGAN`, без «волчьих» пиков в `180–400 Hz` на баритоне, плюс контролируемая поющая заводка полуакустики.
3. **STRINGS (`0 ms` симпатическая арфа — НЕ реверб):** 24 цифровых волновода (`C2..B3`) с L2-нормировкой энергии, управляемые весами `ML Harmony Brain` (`RAW / ADAPT / LOCK`), работающие как живой акустический вокодер-арфа, излучающий через деревянную деку.
4. **AETHER (вязкий блестящий реверб без кристалликов):** отсечение щелчка медиатора до посыла, дисперсия стальной пластины, 16-канальный FWHT FDN с инвертированным $T_{60}(f)$ (низ `< 180 Hz` уходит за `0.4–1.0 s`, воздух `1.8–9 kHz` тянется `3–12 s`; **`Bass Ratio < 0.70`, `Treble Ratio > 1.15`** — теплота низа создаётся `CHAMBER + WARMTH`), полосовая микро-инжекция `CFWR-ADAA1` (`450 Hz–4.2 kHz`, DAFx 2026) для психоакустического сияния без питч-шифтера, и **Smart Piano Damper** на смену аккорда.

**Пользовательские DI:** `user/gtr_audio/` (read-only) — источник реальных баритоновых записей для EDA и дообучения `VesperaHarmNet`; при отсутствии файлов используется детерминированный синтетический корпус `data/test_inputs/`.

---

## 3. Интерфейс, эргономика и визуальный контракт

* **Форм-фактор:** единый стандарт FEDOROV (`960×720`, масштабирование `85 / 100 / 115 / 130 / 150%`, фиксированное окно, `TopSystemBar` `960×48`, выдвижная буферизованная шторка `AdvancedDrawer` `170 ms` + последовательный `SpotlightOverlay` на smoothstep, `AboutOverlay`, RT-safe `MidiCcRouter`).
* **Лицевая панель (6 ручек `3 + 3`, 2 селектора, 2 футсвича):**
* Левый полюс (`CHAMBER`): `WARMTH`, `CHAMBER`, `STRINGS` + тумблер `HARMONY` (`RAW / ADAPT / LOCK`) + футсвич `CHAMBER` (медово-янтарный LED).
* Правый полюс (`AETHER`): `STRETCH`, `SHEEN`, `PEDAL` + 3-позиционный галетник `VOICING` (`PIANO / CELLO / ORGAN`) + футсвич `AETHER` (жемчужно-шампанский LED; поддержка `Latch / Momentary Freeze`).


* **Живая реактивность корпуса:**
* Плавный кроссфейд `vespera_frame_v1` ↔ `vespera_frame_glow` + emissive bloom внутри вырезанных эф от энергии сигнала и `CHAMBER/AETHER`.
* Процедурная отрисовка тонких золотых симпатических струн внутри эф, мягко вибрирующих в реальном времени от энергии `STRINGS` и 12-тоновой хромы.
* Рассеянный Gaussian ambient underglow под корпусом (медово-янтарный / жемчужно-золотой).


* **Шторка `Advanced` (5 вкладок, `36` контролов + 5 полотен в стиле Рембрандта / Серебряного века):**
* `I. WARMTH & CHAMBER` (8 контролов)
* `II. SYMPATHETIC STRINGS` (8 контролов)
* `III. AETHER REVERB` (8 контролов)
* `IV. ML HARMONY BRAIN` (6 контролов + 2-ячеечная живая **12-нотная латунная астролябия `Chroma Astrolabe**`: ноты, тональность, энтропия $H_t$, индикатор смены аккорда)
* `V. STAGE & MIDI` (6 контролов + 2-ячеечная таблица `MIDI CC LEARN MAP`)


* **Пресеты:** `Init` + `14` заводских пресетов (покрывающих баритон без ампа, рояльный резонанс, виолончельную кантилену, соборный орган, бесконечный сияющий `AETHER`, `TENEBRAE → VESPERA` стек) + подменю `User`.

---

## 4. Жёсткие нефункциональные требования

* **Чистый C++20 / JUCE 7.0.12**, строго **SSE2** (`-mfpmath=sse -msse2`, без AVX2, без внешних ML-рантаймов ONNX/PyTorch в бинарнике, `0` MinGW DLL).
* **Real-time safety:** `0` аллокаций, мьютексов, syscalls и `juce::String` в `processBlock`; `FTZ+DAZ` защита от денормалов; `Zero-Idle Hibernation` (`>= 3×` ускорение в тишине, 0-сэмпловое пробуждение).
* **CPU-бюджет (полный стерео-тракт + ML Brain):** `RTF < 0.015 @ 48 kHz` и `RTF < 0.030 @ 96 kHz`.
* **UI-бюджет:** `0%` GUI CPU в тишине/покое; `assets/ <= 6.0 MiB` (5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4` с унификацией 2 негорящих линз LED); `0` нарушений UTF-8 (`fromUTF8`).
