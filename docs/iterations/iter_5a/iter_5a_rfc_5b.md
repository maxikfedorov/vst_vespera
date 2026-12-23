# RFC 5B — Боевой интегрированный UI JUCE 7 для VESPERA `v0.5.0`

**Фаза:** B (перенос утверждённой калибровки `5A` в `src/processor/`, `src/ui/`, `src/cli/vespera_ui_snapshot.cpp`, `CMakeLists.txt`).
**Основа:** `assets/layout.json`, `assets/advanced_layout.json`, `assets/presets_5a.json`, `assets/console_plate.jpg`, 5 плит `assets/pedal_plate_*.jpg`, `assets/pedal_alpha_mask.png`, спрайты `assets/knob_*.png`, `assets/toggle_harmony_3pos.png`, `assets/switch_ab_2pos.png`, `assets/fs_button.png`, иконки `assets/icon_*.png`.
**Инварианты:** окно `960×720` (`4:3`) фиксированное (`setConstrainer(nullptr); setResizable(false,false)`), масштаб `85/100/115/130/150%` только через `setSize` (без `setTransform`); `0` аллокаций/мьютексов в `processBlock`; `assets/ <= 6.0 MiB`; `utf8_source_audit == 0`; `0%` GUI CPU в покое; vision не используется (все аудиты — числовые JSON `PASS/FAIL`).

## 1. Архитектура компонентов

| Компонент | Ответственность | Ключевые контракты |
| :--- | :--- | :--- |
| `SpriteMipCache` | Синхронная загрузка всех PNG/JPEG ассетов до первого `paint()` | `juce::Image` RGB/RGBA + мип-уровни; `0` файловых операций в `paint()`; `assets/ <= 6.0 MiB`; кэш `knob`, `toggle`, `switch`, `fs`, 5 иконок, 5 плит педали, маска, `console_plate.jpg` |
| `ConsoleBackground` | Матово-графитовая латунная консоль `960×720` | Рисует `console_plate.jpg` (чистый вариант `hall_blend=0.0`, флаг `--hall-blend` для 10%/16%); геометрия `layout.json.background`; палитра `obsidian_graphite / antique_brass / aged_ivory / honey_amber` |
| `TopConsoleBar` | `FEDOROV` (About), капсула пресета, 5 иконок, `A/B` | Rects из `layout.json.top`; `FEDOROV` bbox `[47,48,125,33]`; капсула outer `[320,47,320,35]`, inner `[331,56,298,17]`; `◀/▶` — векторные полигоны; иконки 18×18 в центрах `save(667,64.5)`, `undo(699,64.5)`, `redo(731,64.5)`, `gear(763,64.5)`, `mix_lock(795,64.5)`; `A/B` сокет `(850.5,64.0) r=13.0`, кадры `switch_ab_2pos.png` |
| `LedSegmentMeter` | Стерео-счётчики `IN`/`OUT` с кусочно-линейным `dB→px` | Кадры `IN [84,189,49,358]`, `OUT [826,189,49,358]`; жёлоба `IN L[96,204,7,324] R[115,204,7,324]`, `OUT L[838,204,7,324] R[857,204,7,324]`; шкала `+6→218.0, 0→275.0, -6→332.0, -12→389.0, -24→465.25, -48→526.25`; 4 мс атака / 120 мс спад; кэш-bloom слоя (перерисовка только при изменении уровня >0.1 dB); в покое таймер остановлен |
| `PedalFaceplate` | 5-ступенчатый full-plate кроссфейд `v1 → glow → glow_v2 → glow_v3 → glow_v4` | Прямоугольник посадки `canvas_square_rect=[74.286,-49.928,810.087,810.087]`; 5 JPEG `1210×1210` + общая маска `pedal_alpha_mask.png` (шумовой альфа `0<α<8` очищен); LED-линзы уже унифицированы в ассетах, свечение LED рисуется только кодом (`CHAMBER` медовый янтарь, `AETHER` жемчужно-шампанский) поверх унифицированных линз; кроссфейд по энергии `CHAMBER/AETHER` (`energy = max(CHAMBER, AETHER)`), плавный `smoothstep`, без «прыжков» |
| `PedalStringsOverlay` | Процедурные вибрирующие золотые струны в эфах | Строго внутри полигонов `layout.json.pedal.fholes.{left,right}.polygons_canvas` (построены по `glow_v4 - v1`, не по `lum<22`); 6 струн на эфу; фаза/амплитуда от `STRINGS` и 12-тоновой хромы `HarmonyTelemetry`; толщина 1 px, цвет `meter_gold`; отключается при `STRINGS < 1%` и в покое |
| `PedalControls` | 6 ручек, `HARMONY`, `VOICING`, 2 футсвича, 2 LED | 6 ручек `knob_pedal.png` d=48 в центрах из `layout.json.controls.main_knobs`; `HARMONY` — 3 кадра `toggle_harmony_3pos.png` (RAW/ADAPT/LOCK); `VOICING` — `knob_pedal.png` d=44 в `(680.27,355.31)`, сектора и подписи по углам `PIANO -38.559° / CELLO +2.930° / ORGAN +43.072°` от верхней оси; футсвичи `fs_button.png` d=46.6; LED d≈26 в `(353.2,459.7)` и `(605.7,459.7)`; drag = `beginChangeGesture`/`setValueNotifyingHost`/`endChangeGesture` |
| `AdvancedDrawer` | Выдвижная шторка `y=360..720`, 5 вкладок, `36` контролов | `170 ms` буферизованный slide (рендер в offscreen `Image` до старта, затем blit); `tab_row y=368 h=26`, `separator y=399`; 5 вкладок `I..V` с центрами `110/294/480/664/850`; `I–III` сетка `4×2` (`x=105/245/385/525`, `y=478/612`, мини-ручки `knob_console_brass.png` r=18); `IV–V` сетка `3×2` (`x=116/297/478`); правая панель `[598,410,326,272]`; все 36 ID и `display_name` из `assets/advanced_layout.json`, 1:1 с `PARAMETER_REGISTRY.md`; выбор вкладки не аллоцирует в аудиопотоке |
| `SpotlightOverlay` | Последовательная мягкая подсветка верхней половины консоли/педали | Feathered-маска `48 px` над `y<360`; рисуется после шторки, но до её контента; `smoothstep`, 1 проход; в покое не перерисовывается |
| `ChromaAstrolabe` | Живая 12-нотная латунная астролябия (вкладка IV) | Векторная отрисовка: центр `(761,516)`, `R=84`, hub `r=32`, 12 нот `C..B` с шагом `30°` от верха; читает `HarmonyTelemetry` (`chroma[12]`, `key_index`, `entropy`, `key_lock`, `damper_armed`) из lock-free snapshot; текстовые поля `KEY`, `ENTROPY`, `KEY LOCK`, `DAMPER`; 30 FPS только при изменении телеметрии, иначе 0% CPU |
| `MidiCcLearnMap` | Таблица `MIDI CC LEARN MAP` (вкладка V) | Векторная таблица `[606,438,310,232]`, 10 видимых строк, колонки `CC/PARAMETER/LEARN/VALUE`; кнопка `LRN` запускает ожидание CC; данные читаются из `MidiCcRouter` |
| `AboutOverlay` | Информационное окно по клику `FEDOROV` | Rect `[230,150,500,420]`, `current_version=v0.5.0`, `target_version=v1.0.0`, строки из `advanced_layout.json.about_overlay`; закрытие по клику/ESC; блокирует ввод под собой |
| `MidiCcRouter` | RT-safe маршрутизация `CC 0..127 → ParamID` | Fixed `std::array<std::atomic<int>,128>` + `std::atomic<uint8_t> midiChannel`; `handleMidiMessage` только в message thread (или lock-free очередь в audio thread); `0` аллокаций/мьютексов; сохраняется в `ValueTree`/`PropertiesFile` (не APVTS) |
| `PresetManager` | `Init` + 14 заводских + `User`, `A/B`, Undo/Redo, Mix-Lock | Загружает `assets/presets_5a.json` (15 пресетов, 48 параметров, все в диапазонах); `User` — `PropertiesFile`; `A/B` — два слота полного снапшота; Undo/Redo — стек `ValueTree` (глубина 64, без аллокаций в аудиопотоке); `Mix-Lock` блокирует `SYS_MIX`; все изменения через `APVTS` в message thread |
| `VesperaAudioProcessorEditor` | Корневой контейнер `960×720` | `setConstrainer(nullptr); setResizable(false,false); setSize(960,720)`; масштабирование `85..150%` через `setSize` + пересчёт layout-координат из JSON (без `setTransform`); `LookAndFeel` только из `VesperaLookAndFeel`; `TooltipWindow` без дублей с readout |

## 2. Реактивность и энергобюджет

- **Источник энергии:** `VesperaEngine::diagnostics()` / lock-free `UiTelemetry` (RMS `CHAMBER`, `STRINGS`, `AETHER`, `IN/OUT` dB, `HarmonyTelemetry`) обновляется в `processBlock` без аллокаций.
- **GUI таймер:** один `juce::Timer` 30 FPS; при отсутствии изменения телеметрии и ввода таймер останавливается (`startTimer` только по изменению), в покое `0%` GUI CPU; `repaint()` только для изменившихся областей (метры, LED, струны, астролябия).
- **Кроссфейд плит:** 5 уровней `stage = clamp(round(4 * energy), 0..4)`; переход — линейный кроссфейд между соседними JPEG в течение `80 ms`; LED-линзы не участвуют в кроссфейде (унифицированы в ассетах).
- **Струны:** предрасчёт полилиний на `prepare()`/`resized()`; в `paint()` только `Path` + `strokePath`; при `STRINGS=0` слой не рисуется.

## 3. Инварианты и проверки 5B (числовые, без vision)

1. **`assets_budget_le_6mib`:** суммарный размер `assets/` `<= 6.0 MiB` (в 5A `2.05 MiB`).
2. **`utf8_source_audit == 0`:** все non-ASCII строки в `src/` — только через `juce::String::fromUTF8(...)`; аудит регулярным выражением по исходникам.
3. **`legibility_padding_contrast`:** все текстовые rects внутри контейнеров, padding `>= 2 px`, WCAG-контраст пар из `layout.json`/`advanced_layout.json` `>= 4.5` для основного текста.
4. **`idle_gui_cpu_zero`:** headless snapshot/замер: при неизменной телеметрии число `repaint()` за 2 с = `0`, таймер остановлен; `GUI CPU < 1%` в покое.
5. **`reactive_states`:** offscreen-рендер 4 состояний (`idle`, `chamber+aether`, `drawer IV`, `drawer I`) численно отличается (mean abs diff > порога) и совпадает с `5A`-мокапами по геометрии.
6. **`layout_json_parity`:** 48 APVTS ID, 36 контролов Advanced, `param_display_names` совпадают с `docs/PARAMETER_REGISTRY.md`.
7. **`presets_15_user_ab_undo_redo_mixlock`:** все 15 пресетов загружаются без ошибок, `A/B`, Undo/Redo, Mix-Lock и `User`-слоты проходят числовой тест состояния.
8. **`windows_vst3_v050_build_deploy`:** Windows x64 VST3/Standalone `v0.5.0`, 0 MinGW DLL, 3 экспорта (`GetPluginFactory/InitDll/ExitDll`), stripped, `JUCE_DISPLAY_SPLASH_SCREEN=0`, системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3` с проверкой MD5 и отсутствия per-user дубля (Ableton закрыт).
9. **`regression_4b_19_pass`:** полная регрессия `validate_iter_4b.py` 19/19 PASS (аудиопоток `processBlock` не утяжеляется: CPU `0.014745 @48k` / `0.027573 @96k`).

## 4. Порядок реализации 5B

1. `SpriteMipCache` + `ConsoleBackground` + `TopConsoleBar` + `LedSegmentMeter`.
2. `PedalFaceplate` (5 плит, LED, струны) + `PedalControls`.
3. `AdvancedDrawer` + `SpotlightOverlay` + `ChromaAstrolabe` + `MidiCcLearnMap`.
4. `AboutOverlay` + `MidiCcRouter` + `PresetManager` (15 пресетов, A/B, Undo/Redo, Mix-Lock).
5. `vespera_ui_snapshot` (offscreen 4 состояния + JSON-аудит), `validate_iter_5b.py`, Windows VST3 `v0.5.0`, системный деплой, отчёт и SDD-синхронизация (`SPEC.md`, `TODO.md`, `CHANGELOG.md`).

## 5. Риски и открытые вопросы

- **Геометрия `VOICING`:** углы считаются от центра отверстия `(1532.0,1024.5)` по точкам арта; в 5B подписи размещать по `label_rect_canvas` из `layout.json`.
- **Иконки:** в референсе виден один слот `Save`; остальные 4 иконки разложены с шагом `32 px` вправо (`layout.json.top.icons`); при утверждении иного порядка — поправить только JSON.
- **Зал консерватории:** `console_plate.jpg` в 5A — чистый (`hall_blend=0.0`); при выборе Заказчиком 10%/16% перегенерировать `calibrate_ui_5a.py --hall-blend 0.10|0.16` без изменения кода 5B.
- **CPU аудио:** новые UI-компоненты не должны добавлять работы в `processBlock`; телеметрия — только lock-free snapshot, обновляемый в конце блока.
