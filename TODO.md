# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 5A (калибровка UI-ассетов, `layout.json` /
`advanced_layout.json`, 15 пресетов, мокапы и RFC 5B; `11/11` гейтов 5A).
Следующий этап — `5B`: боевой UI JUCE 7 по `docs/iterations/iter_5a/iter_5a_rfc_5b.md`.

## Итерация 5B — Боевой UI JUCE 7 (`v0.5.0`)

- [ ] Реализовать компоненты `SpriteMipCache`, `ConsoleBackground`, `TopConsoleBar`, `LedSegmentMeter`, `PedalFaceplate` (5-ступенчатый кроссфейд `v1..glow_v4` + процедурные струны в эфах + LED), `PedalControls`, `AdvancedDrawer` (5 вкладок, 36 контролов, 170 ms slide, `SpotlightOverlay`), `ChromaAstrolabe`, `MidiCcLearnMap`, `AboutOverlay`, RT-safe `MidiCcRouter`, `PresetManager` (`Init` + 14 заводских + `User`, A/B, Undo/Redo, Mix-Lock).
- [ ] Обеспечить `0%` GUI CPU в покое, живую реактивность (энергия плит, LED, метры, струны, астролябия), фиксированное окно `960×720` и масштаб `85..150%` через `setSize`.
- [ ] Выполнить `utf8_source_audit == 0`, Legibility/Padding/Contrast audit, обновить `vespera_ui_snapshot` и написать `src/scripts/validate_iter_5b.py`.
- [ ] Собрать Windows x64 VST3/Standalone `v0.5.0` (strict SSE2, 0 MinGW DLL, 3 экспорта, stripped, `JUCE_DISPLAY_SPLASH_SCREEN=0`), задеплоить системно `Vespera.vst3`, прогнать регрессию 4B `19/19`, написать отчёт 5B и синхронизировать `SPEC.md` / `TODO.md` / `CHANGELOG.md`.

## Итерация 6 — Медиа-витрина и релиз v1.0.0

- [ ] Медиа-витрина (демо-аудио, коллажи, README-скриншоты без vision-нарушений), полный `README.md`, `LICENSE` GNU GPLv3, 7-слойный DIB `.ico`.
- [ ] NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `dist/` (gitignored), финальные прогоны всех 11 DSP-инвариантов и UI-аудитов на релизных бинарниках.
- [ ] Релизный CHANGELOG `1.0.0`, финальный `SPEC.md`, коммит и (только по прямой команде Заказчика) `git tag` / `gh release create`.
