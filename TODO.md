# TODO — Дорожная карта VESPERA

## Релиз `v1.0.0` — выполнен

Все задачи Итераций `0..6` закрыты: DSP-тракт `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`,
UI главной консоли и шторки `ADVANCED`, медиа-витрина, `README.md`, `DEPLOY.md`, `LICENSE` GNU GPLv3,
7-слойная иконка `assets/vespera.ico`, Windows x64 `VST3`/`Standalone`, NSIS `Setup.exe`,
`Portable.zip`, `SHA256SUMS.txt` и сквозной QA `validate_iter_6.py` (**32 PASS / 0 FAIL**).
Релиз `v1.0.0` опубликован; открытых задач нет.

## Релиз `v1.1.0` — дорожная карта (Мастер-RFC: `docs/iterations/iter_7a/iter_7a_rfc_v1_1.md`)

### Итерация 7B — DSP/DAW/SIMD hardening
- [ ] Динамический `getTailLengthSeconds()` (`STRETCH × 1.25`, `inf` для `LOCK`/`Drone`/`Freeze`) и отключение Zero-Idle Hibernation при `isNonRealtime() == true`.
- [ ] `isBusesLayoutSupported()` для `1→1`, `1→2`, `2→2`; исправление block-dependent control-rate счётчиков при рваных блоках (`1/7/13/197`) и телеметрии `WarmthStage::processOpto`; очистка MIDI-буфера после router.
- [ ] `MidiCcRouter`: прямой lock-free сглаженный путь CC в `processBlock` (offline-safe) + `begin/endChangeGesture` по таймауту ~250 ms с `UndoManager` и корректным деструктором.
- [ ] `AetherStage::designBank`: быстрый SIMD `exp2f` + control-rate (16–32 сэмпла) интерполяция коэффициентов вместо 45 ms throttle; пост-HPF ~420 Гц в CFWR-ADAA1; регрессия `knob_sweep RTF < 0.015`, `max|H_loop| <= 0.9997`.
- [ ] `vespera_cli`: `--wcet-bench` (`p99.9`/`max` на блоках 32 и 64), `--ragged-block-test`, `--offline-hibernation-test`, `--hibernation-memory-test`, `--aether-zip-test`, тест подавления разностного тона CFWR.
- [ ] Кроссплатформенный слой `src/dsp/simd_compat.h` (`__m128 ↔ NEON`, ARM64 `FPCR` FTZ, HIIR `Sse/Neon` алиасы, портируемый UI-кроссфейд); CMake для Linux GCC/Clang, Windows MSVC (`VST3_AUTO_MANIFEST TRUE`), macOS Universal (`arm64;x86_64`, `AU`+`VST3`+`Standalone`, 4-char коды `Fedr`/`Vspa`).

### Итерация 7C — 7 точечных правок UI
- [ ] Кнопка копирования `A↔B` справа от `B` (`icon_copy` от Заказчика `user/pedal/icon_copy.png`: PNG RGBA 64×64, латунный глиф в safe-area 48×48, прозрачный фон; bbox canvas `[142,126.5,18,18]`, клик-зона `[138,122,26,27]`, тултип `Copy A → B` / `Copy B → A`).
- [ ] Единая фирменная стилизация `PopupMenu` в `VesperaLookAndFeel` (матовый графит `#181512`, двойная латунная рамка `#C5A265`, `EBGaramond12`/`UISans`, янтарный hover) и встроенный `SavePresetOverlay` без `JUCE_MODAL_LOOPS_PERMITTED` и нативных окон.
- [ ] Запечённые направленные тени (свет сверху-слева, `+dx/+dy`) для корпуса педали и 7 ручек (AО + падающая тень) в `calibrate_ui_5a.py`/`SpriteMipCache`, совместимые с 5-ступенчатым кроссфейдом и HiDPI, `0` `beginTransparencyLayer`.
- [ ] Плавная многоступенчатая радиальная подсветка крутилок (16 стопов до строгого `alpha=0`, без жёсткого ободка) для 6 ручек, `VOICING`, `MIX/OUT` и `AdvancedControlCell` с расширенным dirty-rect.
- [ ] Подсветка слова `ADVANCED` через запечённую глиф-маску/мягкое свечение вместо обрезанного эллипса (без геометрических фигур, с лёгким осветлением букв).
- [ ] Яркие контрастные тики `ADVANCED` (27 рисок) с янтарным bloom и золотисто-слоновым core; плавный fade-in/out шеврона `── ∨ ──` (140–180 ms smoothstep) с гарантированной остановкой таймера и `idle_repaint_count == 0`.

### Итерация 7D — CI и релиз `v1.1.0`
- [ ] `.github/workflows/ci.yml`: Linux GCC/Ninja QA + `pluginval` lvl 10 + `vst3validator`; Windows MSVC (`moduleinfo.json`, NSIS, exports) + `pluginval`/`vst3validator`; macOS Universal (`AU` + `VST3` + `Standalone`, `lipo`, `auval -v <aumx|aufx> Vspa Fedr`, `pluginval`, `vst3validator`).
- [ ] Опционально SignPath Foundation для подписи Windows NSIS (при наличии секретов/одобрения), иначе unsigned-артефакты + SHA-256.
- [ ] Версия `1.1.0`, `validate_iter_7.py`, обновление `docs/SPEC.md`, `CHANGELOG.md`, `README.md`/`DEPLOY.md`/`RELEASE_NOTES_v1.1.0.md`; тег/GitHub Release — только по прямой команде Заказчика.
