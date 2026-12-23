# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 3B (`v0.3.0`: боевой C++20/SSE2 `ML Harmony Brain` +
`STRINGS` 24 волновода, доработки 2B: `WarmthStage` CPU, pre-drive, Hibernation, 37/37 гейтов).
Следующий этап — `4A`: Python-прототип `AETHER` (ревербератор Полюса B) и RFC 4B.

## Итерация 4A / 4B — Полюс B: `AETHER`

- [ ] **4A:** Python-прототип `AETHER`: 0-ms 2-band Transient Suppressor, 22 ms damper-aligned pre-delay, 4-stage energy-preserving normalized lattice allpass, 16-ch FWHT FDN с пассивностью `|H| <= 0.9997` и `||U^T U - I||_F < 1e-5`, инвертированный `T60(f)` (125 Hz 0.4–1.1 s, 4 kHz 7.2–8.8 s, 16 kHz <1.5 s), band-limited CFWR-ADAA1 shimmer (`450 Hz–4.2 kHz`, 1.85 Acum ceiling), Smart Piano Damper.
- [ ] **4A:** аудио-гейты: импульс 0 dBFS + 10 s white noise при max FEEDBACK/STRETCH/HARMONY LOCK (0 NaN/Inf, `<= +6 dBFS` до лимитера, DC `< -70 dBFS`), ADAA1 SNAR (>65 dB), Tail SFM <0.06, ISO 3382 EDT/C80/BR/IACC; RFC 4B.
- [ ] **4B:** боевая реализация `AETHER` C++20 SSE2, полный тракт `WARMTH -> STRINGS/CHAMBER -> AETHER -> SafetyLimiter(-0.1 dBFS)`, CPU `RTF < 0.015 @48k`, Hibernation `>= 3x`, Windows VST3 деплой.

## Итерация 5A / 5B — Боевой UI JUCE 7

- [ ] **5A:** миграция `vespera_frame_v1`, `vespera_frame_glow` (и вариантов v2..v4), `background_v1`, спрайтов ручек/тумблеров/футсвичей в `assets/` (`<= 6.0 MiB`), `SpriteMipCache` синхронно до первого `paint()`.
- [ ] **5A:** нормализация/унификация 2 негорящих линз LED под 5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4`.
- [ ] **5A:** реактивный ореховый корпус: кроссфейд `frame_v1 ↔ glow` + emissive bloom, процедурные вибрирующие золотые струны строго внутри маски полости эф, построенной по разности `glow_v4 - v1` (плюс сохранённые JSON-контуры), а не по `lum < 22`; ambient underglow, медово-янтарный/жемчужно-шампанский LEDs.
- [ ] **5A:** `TopSystemBar 960×48` (`#151311`), 6 ручек, `HARMONY` RAW/ADAPT/LOCK, `VOICING` PIANO/CELLO/ORGAN: физические точки арта — `PIANO (1482.22, 962.05)` (левая), `CELLO (1536.38, 938.92)` (верхний центр), `ORGAN (1590.13, 962.32)` (правая), конфликта с артом нет (в `audit_iter_0.py` были перепутаны имена переменных, исправлено в 1B); углы секторов считать от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO (левый) / CELLO (верхний центр) / ORGAN (правый)`; 2 футсвича, `AdvancedDrawer` (5 вкладок, 36 контролов + 5 полотен Рембрандта/Серебряного века), живая 12-нотная `Chroma Astrolabe`, `AboutOverlay`, RT-safe `MidiCcRouter`, 15 пресетов, масштаб 85–150%, фиксированное окно.
- [ ] **5B:** `utf8_source_audit == 0`, Legibility/Padding/Contrast audit, живая реактивность и 0% GUI CPU в покое, боевая сборка Windows VST3 + системный деплой `Vespera.vst3`.

## Итерация 6 — Медиа-витрина и релиз v1.0.0

- [ ] Медиа-витрина (демо-аудио, коллажи, README-скриншоты без vision-нарушений), полный `README.md`, `LICENSE` GNU GPLv3, 7-слойный DIB `.ico`.
- [ ] NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `dist/` (gitignored), финальные прогоны всех 11 DSP-инвариантов и UI-аудитов на релизных бинарниках.
- [ ] Релизный CHANGELOG `1.0.0`, финальный `SPEC.md`, коммит и (только по прямой команде Заказчика) `git tag` / `gh release create`.
