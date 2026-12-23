# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 4A (Фаза A: Python-прототип `AETHER`, 15/15 гейтов,
15 audition WAV, RFC 4B; боевой C++ `v0.3.0` пока без изменений).
Следующий этап — `4B`: боевая C++20/SSE2 реализация `AETHER` и полный 4-модульный движок.

## Итерация 4B — Полюс B: боевой `AETHER` (C++20 / SSE2)

- [ ] **4B:** перенести утверждённый прототип `src/scripts/proto_aether_4a.py` и RFC `docs/iterations/iter_4a/iter_4a_rfc_4b.md` в `src/dsp/aether_stage.h`: 0-ms 2-band Transient Suppressor, pre-delay, 4-stage normalized lattice dispersion, N=16 FWHT FDN (`4× __m128`) с пассивным инвертированным `T60(f)` (`max|H|<=0.9997`, `||U^T U-I||_F<1e-5`), CFWR-ADAA1 + `HIIR<8>` 2×, hidden 8-line modulation, orthogonal 2+2 output basis + Mid-anchor, output air tilt, Smart Piano Damper от ML `damper_gate`, Freeze, 3 режима `ADV_ROUTING_MODE`.
- [ ] **4B:** интегрировать полный тракт `WARMTH -> STRINGS/CHAMBER -> AETHER -> SYS_MIX -> SYS_OUTPUT -> SafetyLimiter`; `ScopedNoDenormals`, `0` аллокаций/мьютексов/syscalls, Hibernation `>= 3×`, `0%` bypass `== 0.0`, dead-control 14/14; CPU-план RFC: `Warmth <=0.0028`, `STRINGS <=0.0033`, `ML <=0.0017`, `Chamber+overhead <=0.0035`, `AETHER <=0.0024 @48k`; полный движок строго `< 0.015 @48k`, `< 0.030 @96k` (оптимизации `ChamberStage/Engine/STRINGS` при необходимости).
- [ ] **4B:** валидатор `validate_iter_4b.py` (все гейты 4A на боевом C++ + регресс 3B + CPU + Windows x64 VST3/Standalone с системным деплоем), `docs/SPEC.md` As-Is `v0.4.0` (7 разделов, `<=250` строк), `CHANGELOG.md`, отчёт 4B (5 секций).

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
