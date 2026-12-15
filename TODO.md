# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 1A (Мастер-RFC + «Искусственное ухо»). Боевой C++/JUCE начинается с `1B`.

## Итерация 1B — каркас C++20 / JUCE 7

- [ ] **1B:** каркас CMake (`vespera_dsp` статическая библиотека, `Vespera_VST3`, `Vespera_Standalone`, `vespera_cli`, `vespera_ui_snapshot`), JUCE 7.0.12, строго SSE2 (`-mfpmath=sse -msse2`), `ScopedNoDenormals` в `processBlock`.
- [ ] **1B:** заморозка 48 APVTS-параметров строго по `docs/PARAMETER_REGISTRY.md`, Stereo/Mono-движок, Hard-Bypass за 8 ms (`Null Test == 0.0`) и `Silence Sweep < -120 dBFS`.
- [ ] **1B:** `vespera_cli` (оффлайн-рендер WAV) и `vespera_ui_snapshot` (headless PNG-снимки), первый Windows x64 SSE2 VST3 (`0` MinGW DLL, 3 экспорта `GetPluginFactory/InitDll/ExitDll`, `stripped`).

## Итерация 2A / 2B — Полюс A, часть 1: `WARMTH` + `CHAMBER`

- [ ] **2A:** Python-прототип `WARMTH`: Hammer Contact Dynamic LPF (1.8–9 kHz, attack 1.5 ms/release 35 ms), Class-A triode ADAA1 (`g∈[1.2,2.8]`, `b∈[0.15,0.28]`) с 2x SSE2 HIIR half-band oversampling, DC-blocker `fc=15 Hz`.
- [ ] **2A:** Python-прототип `CHAMBER`: 16-mode parallel TPT/ZDF SVF, `PIANO/CELLO/ORGAN` морфинг (`K`/форманты), резонанс эф `A_0`, контролируемый semi-hollow feedback (`220 Hz–1.4 kHz`, delay 4–8 ms, loop `G<0.92`), защита баритона от «волчьих» пиков (`180–400 Hz` разброс RMS `<= 4.5 dB`), нормировка энергии по `Q`.
- [ ] **2A:** аудио-гейты и графики (Тристимулус, АЧХ корпуса, перегрузка/DC, NaN/Inf); RFC 2B.
- [ ] **2B:** боевая реализация `WARMTH` + `CHAMBER` в `src/dsp/`, прогон `vespera_cli`, инварианты #2, #3, #4, #8, #11 в пределах Полюса A, Windows VST3 деплой.

## Итерация 3A / 3B — Полюс A, часть 2: `STRINGS` + ML Harmony Brain

- [ ] **3A:** прототип `STRINGS`: 24 digital waveguide (`C2..B3`), Thiran allpass fractional delay, loss LPF/DC-block/soft-clip, режимы `Piano/Cello/Drone`, L2-нормировка весов, micro-detune/несимметричная точка съёма; пассивность и отсутствие comb-фильтра.
- [ ] **3A:** ML Harmony Brain: 48-bin decimated VQT @ 6 kHz (`B_k=f_k/16.82+14 Hz`, 50 features @ 100 Hz), архитектура `VesperaHarmNet` (~9 222 параметра, pitch-axis Conv1D + GRU), обучение в PyTorch на синтетике (50k прогрессий + аугментации) и пользовательских DI (при наличии), экспорт весов в C++20 `.h < 60 KB`.
- [ ] **3A:** онлайн-байесовский трекер Temperley (24 состояния HMM) + энтропийный гейт; гейты: Chroma/Chord-Change `<= 25 ms` на Drop E без фундаментальной, `w_key < 0.15` за `< 100 ms` на кластере, Smart Piano Damper `>= 20 dB` за `180 ms` без щелчков.
- [ ] **3B:** боевая реализация `STRINGS` + `VesperaHarmNet` на чистом C++20 SSE2 (0 аллокаций в аудиопотоке), прогон всех аудио-инвариантов #1, #3, #8, #9, #10, #11, Windows VST3 деплой.

## Итерация 4A / 4B — Полюс B: `AETHER`

- [ ] **4A:** Python-прототип `AETHER`: 0-ms 2-band Transient Suppressor, 22 ms damper-aligned pre-delay, 4-stage energy-preserving normalized lattice allpass, 16-ch FWHT FDN с пассивностью `|H| <= 0.9997` и `||U^T U - I||_F < 1e-5`, инвертированный `T60(f)` (125 Hz 0.4–1.1 s, 4 kHz 7.2–8.8 s, 16 kHz <1.5 s), band-limited CFWR-ADAA1 shimmer (`450 Hz–4.2 kHz`, 1.85 Acum ceiling), Smart Piano Damper.
- [ ] **4A:** аудио-гейты: импульс 0 dBFS + 10 s white noise при max FEEDBACK/STRETCH/HARMONY LOCK (0 NaN/Inf, `<= +6 dBFS` до лимитера, DC `< -70 dBFS`), ADAA1 SNAR (>65 dB), Tail SFM <0.06, ISO 3382 EDT/C80/BR/IACC; RFC 4B.
- [ ] **4B:** боевая реализация `AETHER` C++20 SSE2, полный тракт `WARMTH -> STRINGS/CHAMBER -> AETHER -> SafetyLimiter(-0.1 dBFS)`, CPU `RTF < 0.015 @48k`, Hibernation `>= 3x`, Windows VST3 деплой.

## Итерация 5A / 5B — Боевой UI JUCE 7

- [ ] **5A:** миграция `vespera_frame_v1`, `vespera_frame_glow` (и вариантов v2..v4), `background_v1`, спрайтов ручек/тумблеров/футсвичей в `assets/` (`<= 6.0 MiB`), `SpriteMipCache` синхронно до первого `paint()`.
- [ ] **5A:** нормализация/унификация 2 негорящих линз LED под 5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4`.
- [ ] **5A:** реактивный ореховый корпус: кроссфейд `frame_v1 ↔ glow` + emissive bloom, процедурные вибрирующие золотые струны строго внутри маски полости эф, построенной по разности `glow_v4 - v1` (плюс сохранённые JSON-контуры), а не по `lum < 22`; ambient underglow, медово-янтарный/жемчужно-шампанский LEDs.
- [ ] **5A:** `TopSystemBar 960×48` (`#151311`), 6 ручек, `HARMONY` RAW/ADAPT/LOCK, `VOICING` PIANO/CELLO/ORGAN: углы секторов считать от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO (левый) / CELLO (центр) / ORGAN (правый)`, активные зоны привязать к контуру арта; 2 футсвича, `AdvancedDrawer` (5 вкладок, 36 контролов + 5 полотен Рембрандта/Серебряного века), живая 12-нотная `Chroma Astrolabe`, `AboutOverlay`, RT-safe `MidiCcRouter`, 15 пресетов, масштаб 85–150%, фиксированное окно.
- [ ] **5B:** `utf8_source_audit == 0`, Legibility/Padding/Contrast audit, живая реактивность и 0% GUI CPU в покое, боевая сборка Windows VST3 + системный деплой `Vespera.vst3`.

## Итерация 6 — Медиа-витрина и релиз v1.0.0

- [ ] Медиа-витрина (демо-аудио, коллажи, README-скриншоты без vision-нарушений), полный `README.md`, `LICENSE` GNU GPLv3, 7-слойный DIB `.ico`.
- [ ] NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `dist/` (gitignored), финальные прогоны всех 11 DSP-инвариантов и UI-аудитов на релизных бинарниках.
- [ ] Релизный CHANGELOG `1.0.0`, финальный `SPEC.md`, коммит и (только по прямой команде Заказчика) `git tag` / `gh release create`.
