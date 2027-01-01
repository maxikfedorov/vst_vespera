# Iteration 7A Report — Read-Only аудит v1.0.0 и Мастер-RFC v1.1.0

## 1. Executive Summary

Итерация `7A` выполнена строго в Фазе A: боевой код, CMake, `assets/`, `installer/` и `user/` не изменялись; vision не использовался; субагенты не запускались.

| Гейт | Статус | Ключевые цифры/факты |
|---|---|---|
| Аудит DAW-контракта (`src/processor`, `vespera_engine`) | **PASS** | Найдены 2 бага: `getTailLengthSeconds()==0.0` (`plugin_processor.h:35`), отсутствие `isNonRealtime()`; `numSamples==0` и чтение 2-го канала безопасны |
| Аудит DSP/рваных блоков | **PASS** | Подтверждены block-dependent control-rate счётчики (`Warmth/Strings/Chamber/Aether`) и искажение `grCount_+=16` при `n<16`; `HarmonyBrain` при hibernation обнуляется корректно |
| Аудит `AetherStage` (designBank/CFWR) | **PASS** | 45 ms throttle (`0.045*sr`, `aether_stage.h:201`); 64 `pow` + 160 `exp` + 256 `sin/cos` + 4096 проверок пассивности; CFWR пост-фильтр только DC 120 Гц |
| Аудит `MidiCcRouter` | **PASS** | CC применяется через `AsyncUpdater` на message thread; `begin/endChangeGesture` и Offline-путь отсутствуют; `cancelPendingUpdate()` уже есть в деструкторах |
| Аудит WCET-инструментов | **PASS** | В `vespera_cli` только общий RTF и `p95_block_us`; `p99.9`/`max` для блоков 32/64 отсутствуют |
| Аудит кроссплатформенности | **PASS** | 299 SSE-вхождений в `src/`; HIIR v1.50 содержит Sse/Neon/Fpu; CMake и `<emmintrin.h>` не готовы к MSVC/ARM64; `.github` отсутствует |
| Аудит 7 UI-пунктов | **PASS** | Подтверждены причины всех артефактов: сплошной `fillEllipse` у ручек, круглый градиент в плоском эллипсе у `ADVANCED`, дефолтный `PopupMenu` и отсутствие Save-диалога, отсутствие теней, мгновенный bool шеврона |
| Артефакты `7A` | **PASS** | `iter_7a_rfc_v1_1.md`, `iter_7a_report.md`, обновлён `TODO.md`; `docs/SPEC.md` и `CHANGELOG.md` не изменялись; атомарный коммит на `main` без push/тегов |

## 2. Архитектурные и технические решения

- **7B DAW:** динамический `getTailLengthSeconds()` по raw-параметрам (`STRETCH × 1.25`, `max 2.0`, `inf` для `LOCK`/`Drone`/`Freeze`); передача `isNonRealtime()` булевым аргументом в `VesperaEngine::process()` и полный запрет hibernation в offline; сохранение `getBypassParameter()==nullptr` (JUCE VST3 wrapper сам экспортирует `byps`/`kIsBypass`, AU — нативный bypass; 48 APVTS ID не трогаем); расширение `isBusesLayoutSupported()` до `1→1`, `1→2`, `2→2` с явным дублированием моно в правый канал.
- **7B MidiCcRouter:** lock-free `audioTargetNorm_[48]` + предвычисленные `NormalisableRange<float>`; сглаженное применение CC в `processBlock` до `engine_.process` (`tau≈8 ms`, `convertFrom0to1` для логарифмических осей); message thread — `beginChangeGesture`/`beginNewTransaction` один раз, `endChangeGesture` по таймауту `250 ms` (`Timer 50–100 ms`), остановка таймера и `endChangeGesture` для активных жестов в деструкторе.
- **7B Aether:** замена 45 ms throttle на `kDesignHop=32` с `fastmath::exp2Approx` (полином 4–5 ст., `<1e-5`), предвычисленными `z`-таблицами пассивности и векторным `designBankFast`; линейная рампа коэффициентов `fB0..4/fA1..4`, `gBase/gDamp` за 32 сэмпла; `HPF2 420 Hz` после DC-block 120 Гц в CFWR (основной и диагностический `processCfwrCore`); `--wcet-bench` в `vespera_cli` + `--audio-wcet-bench` в snapshot.
- **7B Portability:** `src/dsp/simd_compat.h` (`vespera::simd::f32x4` = `__m128`/`float32x4_t`, обёртки 30+ используемых операций, `u8x16` смешение для UI-кроссфейда), алиасы HIIR `Sse`/`Neon`/`Fpu`, ARM64 `ScopedNoDenormals` через `FPCR.FZ` (бит 24). CMake: Linux/MinGW строго сохраняют `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`; MSVC — `/O2 /fp:precise` без `/arch:AVX*`, `VST3_AUTO_MANIFEST TRUE`; macOS Xcode `CMAKE_OSX_ARCHITECTURES="arm64;x86_64"`, `FORMATS AU VST3 Standalone`. Для AU: текущая конфигурация `NEEDS_MIDI_INPUT TRUE` даёт `kAudioUnitType_MusicEffect` (`aumx`, `auval -v aumx Vspa Fedr`); если контракт требует `aufx`, явно задать `AU_MAIN_TYPE kAudioUnitType_Effect`.
- **7C UI:** единая политика `VesperaLookAndFeel` для всех `PopupMenu` + встроенный `SavePresetOverlay` (без modal loops/нативных окон); запечённые офлайн в `calibrate_ui_5a.py` направленные тени (свет 135°, AO + падающая тень, отдельные RGBA-ассеты в `SpriteMipCache`, статичная тень не ломает 5-ступенчатый кроссфейд); 16-стоповый гауссов radial halo ручек до строгого `alpha=0`; `ADVANCED` — глиф-маска/свечение из clean plate вместо эллипса; тики — 2-проходный bloom+core; шеврон — `chevronHoverAlpha_` smoothstep 160 ms с остановкой таймера.
- **7D CI:** три обязательных job (`linux-gcc`, `windows-msvc`, `macos-universal`), `pluginval` strictness 10, `vst3validator` из Steinberg VST3 SDK, `auval`, `lipo`, NSIS, проверка `moduleinfo.json`/экспортов; опциональная подпись SignPath.

## 3. Инспекция и метрики

- Прочитаны и проиндексированы: `src/dsp/*` (9 файлов, ~4 400 строк), `src/processor/*` (~1 250 строк), `src/ui/*` (~6 000 строк), `src/cli/*`, `CMakeLists.txt`, `assets/layout.json`/`advanced_layout.json`, `external/hiir` (v1.50), `src/scripts/calibrate_ui_5a.py`, `docs/SPEC.md`, `docs/POSTMORTEM_BEST_PRACTICES.md`.
- SSE-инвентарь: `src/dsp/aether_stage.h` 67 вхождений, `strings_stage.h` 33, `warmth_stage.h` 25, `chamber_stage.h` 18, `vespera_console_ui.cpp` 12; 43 уникальных `_mm_*` (float + integer pack/unpack/`mullo_epi16` + `getcsr/setcsr`), `ml_harmony_brain.h` содержит неиспользуемый `<emmintrin.h>`.
- UI-геометрия: `A=[81,130,8,9]`, `B=[129,130,8,9]`, `ab_center=[108.5,135.5]`; свободная зона `x=139..218, y=115..185` однородна (mean RGB `~[60,60,58]`, std `~2.1`), alpha педали начинается `x≈218.27`; рекомендованная иконка `18×18` в `[142,126.5,18,18]`, клик-зона `[138,122,26,27]`.
- `ADVANCED`: `text_rect=[447,694,67,13]`, центр `(480.5,700.5)`, `rx≈71.65`, `ry=18.5`; на вертикальной кромке эллипса alpha `~0.14–0.16` → жёсткий дуговой срез.
- Ассеты: `assets/` 28 файлов, `3.380 MiB` при бюджете `6.0 MiB`; `console_plate.jpg 2304×1728`, `pedal_plate_* 1536×1536`, `knob_* 256×256`, `switch_ab_2pos 256×128`.

## 4. Проблемы, аномалии и Edge Cases

**Подтверждённые баги/проблемы (входят в 7B/7C/7D):**
1. `getTailLengthSeconds()` возвращает `0.0` → обрезка хвостов в Freeze/Export DAW.
2. Hibernation не отключается при `isNonRealtime()` → риск недетерминированного offline bounce.
3. Блочно-зависимые control-rate счётчики (`WarmthStage` `i&7`/`i&15`, `StringsStage` `vibCounter`, `ChamberStage` `i&15`, `AetherStage` `nidx&15`) → разное поведение на блоках `1/7/13/197`, искажение `meanOptoGrDb` (`grCount_+=16` на коротких блоках).
4. `MidiCcRouter`: message-thread джиттер 15–50 мс, нет `begin/endChangeGesture`, Undo-транзакций и offline-пути; MIDI-буфер не очищается после роутера.
5. `AetherStage::designBank`: 45 ms ступеньки автоматизации + тяжёлые `pow/exp/sin/cos` + 4096 проверок пассивности на каждый пересчёт.
6. `CFWR-ADAA1`: отсутствует пост-HPF ~420 Гц, разностные тона `|f1-f2|` попадают в FDN.
7. Нет `p99.9`/`max` WCET-метрик для блоков 32/64.
8. Код не компилируется под ARM64/частично под MSVC (SSE2 intrinsics, HIIR Sse, GCC-флаги, `VST3_AUTO_MANIFEST FALSE`, нет AU/CI).
9. UI: дефолтные `PopupMenu`, нет Save-диалога, нет кнопки `A↔B` и запечённых теней, жёсткий ободок halo, обрезанный «полукруг» `ADVANCED`, слабые тики, мгновенный hover шеврона.

**Уже закрытые пункты (подтверждено кодом):**
- `numSamples == 0` безопасен во всех стадиях и `processBlock`.
- `1→1`/`2→2` не читают несуществующий 2-й канал без проверки; `1→2` сейчас отклоняется (не крашится).
- `getBypassParameter() == nullptr` корректен: JUCE VST3 wrapper сам создаёт `byps`/`kIsBypass`; AU использует нативный bypass.
- `cancelPendingUpdate()` присутствует в деструкторах `MidiCcRouter` и `VesperaAudioProcessor`.
- `HarmonyBrain` (VQT, chromaHist, HMM, `prevMag`, telemetry) обнуляется при входе в hibernation (`vespera_engine.cpp:529-533` → `brain_.reset()`), пробуждение не тянет старый аккорд; добавление регрессионного теста запланировано.

**Edge cases для 7B/7C/7D:** `setStateInformation` во время аудиопотока (pluginval); `numSamples==0` с MIDI; `1→2` дублирование моно; `STRETCH` ramp без zipper; AU type `aumx` vs `aufx`; MSVC `__m64` в HIIR `Sse` (fallback `SseOld`/`Fpu` только после проверки паритета/SNAR); macOS headless Runner для `pluginval` (fallback `--skip-gui-tests` с фиксацией); бюджет ассетов после добавления теней/масок; `idle_repaint_count == 0` при fade шеврона и flash иконки копирования.

**Требования к иконке `icon_copy` от Заказчика:** файл `user/pedal/icon_copy.png` (read-only до 7C), PNG RGBA 8-bit sRGB, прозрачный фон, квадрат **64×64 px** (допустимо 96×96, не меньше 64), глиф в safe-area `48×48` по центру, без текста A/B и без встроенных теней/рамки, монохромный латунный `#C5A265`/`#D8BF8A` с чистым alpha (`>=8` для антиалиасинга), два наложенных скруглённых листа/копии со смещением, толщина штриха ~3–4 px при 64 px, центроид в центре. Калибровочный скрипт 7C упакует её в `assets/icon_copy.png`; в коде предусмотреть процедурный fallback.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` и `CHANGELOG.md` в 7A не изменялись (границы боевого кода не менялись). `TODO.md` обновлён: добавлена дорожная карта `v1.1.0` (`7B`, `7C`, `7D`); выполненные задачи `v1.0.0` сохранены как закрытые.
- `docs/iterations/iter_7a/iter_7a_rfc_v1_1.md` — полный технический RFC с точными ссылками `файл:строки`, планом и критериями приёмки для `7B/7C/7D`.
- Вопросы к Архитектору:
  1. AU тип: принять `auval -v aumx Vspa Fedr` (MusicEffect, MIDI CC сохраняется) или явно переключить `AU_MAIN_TYPE kAudioUnitType_Effect` под `auval -v aufx Vspa Fedr` с проверкой MIDI в AU?
  2. Тени/маски `ADVANCED`/`icon_copy`: подтвердить офлайн-запекание в `assets/` (рост `+0.15–0.30 MiB`, в пределах `6 MiB`) и предоставить `user/pedal/icon_copy.png` до старта 7C.
  3. Приоритет `7B → 7C → 7D` и порог WCET-гейта (`p99.9_deadline_ratio < 0.60`, `max < 1.0` на эталонной машине; CI — информационный baseline).
  4. Нужна ли заявка в SignPath Foundation в рамках 7D или оставить Windows Setup.exe неподписанным с SHA-256 до одобрения?

### `git diff --stat` (коммит 7A)

```
 TODO.md                                     |  30 ++-    # дорожная карта v1.1.0 (7B/7C/7D), очищены закрытые задачи v1.0.0
 docs/POSTMORTEM_BEST_PRACTICES.md           | 182 ++++++++ # существовавший untracked документ аудита, включён без изменений
 docs/iterations/iter_7a/iter_7a_report.md   |  82 ++++++++ # отчёт 7A: баги, UI-причины, требования к icon_copy, diff stat
 docs/iterations/iter_7a/iter_7a_rfc_v1_1.md | 326 ++++++++ # Мастер-RFC v1.1.0: аудит + планы 7B/7C/7D и критерии приёмки
 4 files changed, 612 insertions(+), 8 deletions(-)
```

- `TODO.md` — дорожная карта `v1.1.0` (`7B`/`7C`/`7D`), закрытые задачи `v1.0.0`.
- `docs/iterations/iter_7a/iter_7a_rfc_v1_1.md` — Мастер-RFC релиза `v1.1.0` (аудит + планы + критерии приёмки).
- `docs/iterations/iter_7a/iter_7a_report.md` — данный отчёт с подтверждёнными багами, UI-причинами, иконкой и diff stat.
- `docs/POSTMORTEM_BEST_PRACTICES.md` — существовавший untracked документ аудита, включён в коммит без изменений для чистого `git status`.
