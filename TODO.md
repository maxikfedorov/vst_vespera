# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 5B1.6 (physical-DPI-aware viewport-кэш и HiDPI-чёткость
на Windows при сохранении плавности 5B1.5, высокоразрешённые плиты console/pedal; `v0.5.2`,
`16/16` гейтов 5B1.6, регрессия 5B1 `20/20`, 4B `19/19`).
Следующий этап — `5B2`: выдвижная шторка `ADVANCED` по `docs/iterations/iter_5a/iter_5a_rfc_5b.md`.

## Итерация 5B2 — Шторка `ADVANCED`, `Chroma Astrolabe`, `MIDI CC Learn Map`

- [ ] Реализовать `AdvancedDrawer` (`y=360..720`, `170 ms` буферизованный slide, 5 вкладок, 36 контролов 1:1 с `advanced_layout.json`/`PARAMETER_REGISTRY.md`, сетки `4×2`/`3×2`, 5 полотен) и `SpotlightOverlay` (`48 px` feather над `y<360`).
- [ ] Реализовать `ChromaAstrolabe` (живая 12-нотная латунная астролябия по `HarmonyTelemetry`, 30 FPS только при изменении телеметрии), `MidiCcLearnMap` и RT-safe `MidiCcRouter` (fixed `std::array<std::atomic<int>,128>`, без аллокаций/мьютексов в аудиопотоке, сохранение в состоянии).
- [ ] Обновить `vespera_ui_snapshot` (состояния шторки IV/V + audit), написать `src/scripts/validate_iter_5b2.py`, выполнить `utf8_source_audit == 0`, Legibility/Padding/Contrast audit, `0%` GUI CPU в покое, собрать Windows x64 VST3/Standalone `v0.5.2` и задеплоить, написать отчёт 5B2 и синхронизировать `SPEC.md` / `TODO.md` / `CHANGELOG.md`.

## Итерация 6 — Медиа-витрина и релиз v1.0.0

- [ ] Медиа-витрина (демо-аудио, коллажи, README-скриншоты без vision-нарушений), полный `README.md`, `LICENSE` GNU GPLv3, 7-слойный DIB `.ico`.
- [ ] NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `dist/` (gitignored), финальные прогоны всех 11 DSP-инвариантов и UI-аудитов на релизных бинарниках.
- [ ] Релизный CHANGELOG `1.0.0`, финальный `SPEC.md`, коммит и (только по прямой команде Заказчика) `git tag` / `gh release create`.
