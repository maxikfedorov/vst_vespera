# Iteration 7C.2 Report — финальная полировка UI по живому осмотру

## 1. Executive Summary

Итерация `7C.2` выполнена по заданию Заказчика: раскладка главной консоли и шторка `ADVANCED`
не изменялись, `src/dsp/` не трогался, 48 APVTS ID заморожены, версия оставлена `1.0.0`, `user/`
строго read-only, vision и субагенты не использовались, `git push`/теги не выполнялись.

| Гейт | Статус | Ключевые цифры/факты |
|---|---|---|
| `src/scripts/validate_iter_7c2.py` → `validation_iter_7c2.json` | **PASS** | **22 PASS / 0 FAIL** (`all_pass=true`) |
| `pedal_shadow_deeper_visible_unclipped` | **PASS** | asset max α `234`, border `0`, BR/TL `8.9`; rendered outside dark `3.29` (right) / `4.04` (bottom), BR/TL `4.41` |
| `knob_shadows_stronger_and_voicing_scaled` | **PASS** | knob max α `179`, ratio `14.18/11.95`; `VOICING` shadow `75.43 = 96×44/56`, rendered dark BR `2.98..5.66` (knobs) / `1.64` (VOICING) |
| `halo_visible_smooth_no_rim` | **PASS** | peak outside rim `50.61/53.74/54.04 luma` (knob/jack/cell), edge `-0.009/0.006/0.077`, max step `8.23/11.56/7.82`, snapshot edge `≈0` |
| `harmony_active_highlight` | **PASS** | 3 frame borders `0`, max α `252`; snapshot active-vs-inactive `+63.35/+52.43/+51.77 luma`; selftest `+71.9/+52.9/+43.3` |
| `fedorov_hover_glow` | **PASS** | glow/mask borders `0`; snapshot inside `+77.92`, border `0.0`, outside `0.0`; cursor `PointingHandCursor`, тултип `About VESPERA`, idle restore `0.0` |
| `preset_browser_popover` | **PASS** | rect `[260,92,440,340]`, left `148`, центрирован под капсулой (`x=260`, `y=92=82+10`); counts `4/3/3/2/2`; загрузка/вне/`Esc`/удаление `User`-файла и записи; PNG graphite `0.677`, brass `4032 px` |
| `settings_popover_right_anchored` | **PASS** | rect `[668,92,246,344]`, right `914`; все 4 переключателя, 5 пилюль масштаба, `Clear All MIDI CC (N)` (disabled при 0), `Open User Presets Folder`, `Reset to Init Preset`, `About VESPERA`; PNG graphite `0.652`, brass `4106 px` |
| `about_artistic_no_dev_jargon` | **PASS** | 0 dev-терминов в JSON/self-test, все required-фразы; panel `[160,118,640,484]`, footer `VESPERA v1.0.0 · FEDOROV · GNU GPLv3`; PNG scrim corner diff `41.67` |
| `context_menus_positioned` | **PASS** | 2 `showMenuAsync` / 2 `withTargetScreenArea(localAreaToGlobal(...))`, 0 нативных диалогов |
| `ui_snapshots_7c2_suite_and_regression` | **PASS** | 23/23 self-tests `ok`, `idle_repaint_count=0`, `idle_timer_stops=true` |
| `ab_copy_and_save_overlay_regression` | **PASS** | `A↔B copy` и `SavePresetOverlay` Enter/Esc/outside/click без регрессий |
| `advanced_word_ticks_chevron_regression` | **PASS** | contrast `149.6`, bloom `168.7`, dirty `0.0238`, drag `0.266 ms` p95 `0.282`, chevron `166.7 ms` |
| Гигиена и бюджет | **PASS** | `assets 3.3408 MiB` / 37 файлов `<= 6.0 MiB`; `0` `beginTransparencyLayer`; `highResamplingQuality`; `utf8_source_audit==0`; `0` modal loops в VST3 |
| DSP baseline | **PASS** | `rt-alloc 0`, silence `< -120 dBFS`, DC `0.0`, null `0.0` |
| Windows MinGW cross-build + deploy | **PASS** | `Vespera.vst3` `10 541 034 B` SHA-256 `46633685…` (MD5 `7155ea1e…`), `Vespera.exe` `11 746 392 B`, `0` MinGW DLL, 3 экспорта, `0` modal loops; системный деплой `Deploy OK`, MD5 совпал, per-user дубля нет |
| `pluginval` / `vst3validator` / `auval` | **DEFERRED 7D** | локально отсутствуют; прогон в CI `7D` |

### Фактический stdout `validate_iter_7c2.py`

```
[gate] build_linux_binaries: PASS
[gate] assets_le_6mib: PASS
[gate] ui_snapshots_7c2_suite_and_regression: PASS
[gate] gui_idle_zero_cpu: PASS
[gate] pedal_shadow_deeper_visible_unclipped: PASS
[gate] knob_shadows_stronger_and_voicing_scaled: PASS
[gate] halo_visible_smooth_no_rim: PASS
[gate] harmony_active_highlight: PASS
[gate] fedorov_hover_glow: PASS
[gate] preset_browser_popover: PASS
[gate] settings_popover_right_anchored: PASS
[gate] about_artistic_no_dev_jargon: PASS
[gate] context_menus_positioned: PASS
[gate] ab_copy_and_save_overlay_regression: PASS
[gate] advanced_word_ticks_chevron_regression: PASS
[gate] no_transparency_layers_and_high_resampling_only: PASS
[gate] utf8_source_audit_zero: PASS
[gate] no_modal_loops_in_vst3: PASS
[gate] dsp_rt_alloc_zero_and_baseline: PASS
[gate] asset_builder_and_layout_nodes: PASS
[gate] windows_mingw_cross_build_hygiene: PASS
[gate] external_validators_available_or_deferred_to_7d: PASS
SUMMARY: 22 PASS / 0 FAIL -> /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_7c2/plots/validation_iter_7c2.json
```

### Скриншоты для осмотра Заказчиком (`docs/iterations/iter_7c2/plots/`)

- `ui_7c2_idle_960x720.png` — idle-консоль: усиленная тень педали, тени 6 ручек и уменьшенная
  пропорциональная тень `VOICING`, активная подсветка `HARMONY` (по умолчанию `ADAPT`).
- `ui_7c2_knob_halo.png` — hover на `WARMTH`: видимый тёплый ореол, плавно уходящий в `0.0`.
- `ui_7c2_fedorov_hover.png` — hover на логотипе `FEDOROV`: мягкий янтарный glow + осветление букв.
- `ui_7c2_harmony_modes.png` — монтаж 2×-кропов трёх режимов `RAW / ADAPT / LOCK` (слева направо).
- `ui_7c2_preset_browser.png` — 2-колоночный `PresetBrowserPopover` строго по центру под капсулой.
- `ui_7c2_settings_popover.png` — `SettingsPopover` строго под шестерёнкой справа.
- `ui_7c2_about_overlay.png` — новая саунд/эстетическая карточка `AboutOverlay`.
- `validation_iter_7c2.json` — сырой JSON всех 22 гейтов с метриками.

## 2. Архитектурные и технические решения

- **Тени:** в `build_ui_7c_assets.py` исправлена конверсия координат canvas→plate
  (`PLATE_PER_CANVAS = 1536/810.087`), из-за которой в `7C` параметры `(+14,+18)` и `σ=12`
  фактически масштабировались в 0.527×; теперь `pedal_shadow.png` строится в истинных canvas-
  единицах (AO `(+2,+3)` α`0.78` σ`5` + cast `(+14,+18)` α`0.62` σ`12`, screen-blend), границы
  спрайта остаются нулевыми (запас плиты `144..164 px` canvas). Альфы теней ручек подняты
  `0.45/0.36 → 0.50/0.40`. В `PedalControls` тень `VOICING` рисуется через `voicingShadowDest()`:
  `scale = voicingDiameter/56`, размер `96×scale = 75.43 px`, центр совпадает с `voicingCenter`.
- **Halo:** `drawSoftKnobHalo()` теперь принимает `spriteRadius` и строит 16-стоповый градиент:
  до `r=spriteRadius` альфа постоянна (`intensity`), снаружи `u=(r-spriteRadius)/(R_outer-spriteRadius)`,
  `alpha = A·exp(-3.4u²)·smoothstep_tail(u)` с принудительным `0.0` на `t=1`; цвета champagne→honey.
  Вызовы: 6 ручек `A=0.34/0.42`, `R=28+14=42`; `VOICING` `R=22+14=36` + новый `voicingHover_`;
  `MIX/OUT` `A=0.30/0.38`, `R=36`; `AdvancedControlCell` `A=0.30/0.38`, `R=rKnob+14`; copy-иконка
  использует тот же API. Dirty-rect `knobDirtyPx`/`jackDirtyPx`/`voicingDirtyPx` расширены до `pad=16`.
- **HARMONY:** новый детерминированный `build_harmony_labels()`: читает `user/pedal/vespera_frame_v1.png`
  (read-only) по `pedal.canvas_square_rect`, для каждого слова (`RAW/ADAPT/LOCK`) извлекает мягкую
  глиф-маску по порогу яркости `115..190` в точном bbox, строит multi-radius glow (`σ=1.0/2.8/5.0` canvas)
  + core, компонует RGBA-кадр `108×120`, обнуляет 8 px по всем границам и склеивает 3 кадра в
  `harmony_labels_highlight.png` (`324×120`). В `PedalControls::paint` неактивные подписи
  приглушаются чёрным scrim `α=0.28` по `harmonyHighlightRect.reduced(4)`, затем рисуется кадр
  активного режима (во время 55-мс перехода — целевой кадр), что даёт active-vs-inactive `+51.8..+63.4 luma`.
- **FEDOROV hover:** `build_fedorov_logo()` по той же методике, что `advanced_word` (high-pass по
  полному кадру `console_plate_clean.jpeg`, ROI `text_bbox [55,56,109,17]`, ассет `314×90`,
  glow+mask с нулевыми границами). `TopConsoleBar` хранит `aboutHover_`, при hover выставляет
  `PointingHandCursor`, возвращает тултип `About VESPERA`, рисует glow `0.46` + mask `0.40` в
  `layout.aboutHoverRect [31,42,157,45]`; событийный hover без новых таймеров.
- **PresetBrowserPopover:** новый компонент `vespera_console_ui.*` (без `PopupMenu`/modal loops),
  карточка из `layout.effects_7c2.preset_browser.rect`, собственный рендер графита/двойной латунной
  рамки/мягкой тени (слои непрозрачных rounded rect, без transparency layers). Категории маппятся
  на `PresetManager` по подстрокам (`Grand Baritone`, `Cello & Vocal`, `Cathedral Organ`,
  `Bright Stretch Aether`, `Hybrid`; `Init` виден только в `All`); `User`-фильтр по `isUser`,
  бейдж показывает число пользовательских пресетов. Список — 11 строк по 28 px (ровно высота
  вьюпорта `308 px`), колесо мыши меняет `scrollRow_` на 3, скроллбар пропорционален. Для `User`
  при hover рисуется `×`, клик вызывает новый `PresetManager::deleteUserPreset()` (удаляет файл и
  запись, при удалении текущего — `loadPreset(0)`). Открытие/закрытие синхронизировано с
  `TopConsoleBar::onPresetMenu`; повторный клик по капсуле/вне/`Esc` закрывают.
- **SettingsPopover:** новый компонент с rect из `layout.effects_7c2.settings_popover.rect`;
  все пункты реальные: масштаб вызывает `applyUiScale`, переключатели — `processor_` сеттеры и
  редакторные побочные эффекты (TooltipWindow, остановка reactive-анимации, `applyShadowsEnabled`
  с `prepareViewport`), `Clear All MIDI CC` показывает `mappingCount()` и неактивен при 0,
  `Open User Presets Folder` создаёт директорию и вызывает `revealToUser()`, `Reset to Init`
  грузит пресет 0, `About VESPERA` закрывает popover и открывает `AboutOverlay`. Флаг
  `shadowsEnabled` добавлен в `VesperaAudioProcessor` и сохраняется в state XML. Контекстные
  `PopupMenu` (правый клик MIDI Learn в `plugin_editor.cpp` и `SYS_MIDI_CHANNEL` в
  `advanced_drawer.cpp`) получили точный `localRect` от контрола и `.withTargetScreenArea(localAreaToGlobal(...))`.
- **AboutOverlay:** `advanced_layout.json` и `layout.json` обновлены структурированными полями
  `sound_heading`, `sound_entries[3]`, `aesthetic_heading`, `aesthetic_text`, новыми rect-ами;
  `UiLayout` парсит их, `AboutOverlay::paint` рисует заголовок, подзаголовок, разделитель,
  две секции и футер, кнопку `Close`; `textForTest()` отдаёт весь текст для numeric-аудита.
- **Тестирование:** `vespera_ui_snapshot` дополнен 5 self-тестами и 7C.2-снимками; обновлены
  пороги `runShadowsSelfTest` (видимость тени вне силуэта, масштаб `VOICING`) и `runHaloSelfTest`
  (новые профили/peak≥15/edge≈0), `validate_iter_7c2.py` независимо пересчитывает ассеты и PNG,
  запускает snapshot suite, `--perf-bench`, CLI baseline, MinGW hygiene и source-audit.

## 3. Инспекция и метрики

- **Сборка Linux:** `cmake --build build_linux -j4` — без ошибок; `vespera_ui_snapshot` 23/23 self-tests,
  `idle_repaint_count=0`.
- **Сборка Windows MinGW:** `cmake --build build_win -j4` пересобрала BinaryData (37 ассетов),
  `VesperaPlugin`, `Vespera.vst3` (`10 541 034 B`, SHA-256
  `46633685e04f0814995264bbdc2dd4283f5b1e3e91dcae339c5819ee25966bfa`, MD5 `7155ea1e93e1f2d7fa38535a7fbea730`),
  `Vespera.exe` (`11 746 392 B`); 17 DLL зависимостей, 0 MinGW DLL, 3 экспорта, 0 modal loops.
- **Деплой:** `bash src/scripts/deploy_vst3.sh --system` → `Deploy OK`, source/dest MD5 совпали,
  `per-user duplicate check: OK (absent)`.
- **Ассеты:** `assets/` 37 файлов `3 503 084 B = 3.3408 MiB` (лимит `6.0 MiB`); новые/обновлённые:
  `pedal_shadow.png` `50 510 B`, `knob_pedal_shadow.png` `12 330 B`, `knob_brass_shadow.png`
  `10 428 B`, `fedorov_logo_glow.png` `15 180 B`, `fedorov_logo_mask.png` `7 378 B`,
  `harmony_labels_highlight.png` `8 763 B`; `layout.json` `85 078 B`, `advanced_layout.json` `38 198 B`.
- **Perf bench:** `adv_knob_drag mean 0.266 ms, p95 0.282 ms, dirty_ratio 0.02383`; chevron fade
  `166.7 ms`; `gui_idle_zero_cpu` PASS.
- **SDD:** `docs/SPEC.md` 215 строк, 7 разделов, As-Is; `TODO.md` отмечает 7C.2 закрытой;
  `CHANGELOG.md` — запись 7C.2 в `[Unreleased]`; отчёт + 7 PNG + JSON в `docs/iterations/iter_7c2/plots/`.

## 4. Проблемы, аномалии и Edge Cases

- **Старый баг масштаба тени педали:** в `7C` `CANVAS_PER_PLATE` (0.5274) умножался на canvas-
  параметры вместо деления, поэтому тень фактически была в ~1.9× меньше и слабее; исправлено
  введением `PLATE_PER_CANVAS = 1536/810.087`, после чего тень стала реально видимой и не
  обрезается (border alpha `0`, запас плиты достаточен).
- **`VOICING` shadow:** устранено наложение 96×96-тени от 56-px ручки на 44-px галетник — размер
  масштабируется `voicingDiameter/56 = 0.7857` (`75.43 px`), центр совпадает; проверяется numeric
  self-test-ом `voicing_shadow_scaled_ok`.
- **Монотонность halo на текстуре:** luma-профиль вокруг `MIX` имеет локальный подъём `+3.7 luma`
  на `r=29` из-за фоновой латунной гравировки (альфа-профиль монотонен); в self-test допуск
  подъёма `<=5 luma`, при этом `edge≈0.006`, `tail=0`, `peak=53.7` — ободка нет.
- **HARMONY glyph alignment:** `word_rects` в `layout.json` исправлены с bbox `[x0,y0,x1,y1]` на
  `[x,y,w,h]`; иначе self-test усреднял весь блок подписей. Активная подсветка дополнительно
  приглушает неактивные подписи scrim `0.28`, чтобы активный режим читался однозначно.
- **`FEDOROV` и `ADVANCED` glow:** оба используют guard-band `8 px` по границам ассета, чтобы
  `highResamplingQuality` при 2:1 downscale не заносил альфу на кромку; snapshot border/outside
  delta ровно `0.0`.
- **Пользовательские пресеты в тестах:** self-test создаёт временный `Vespera7C2DeleteMe.json`,
  проверяет hover `×` и удаление файла/записи, затем гарантированно убирает файл и возвращает
  пресет 0; существующие пользовательские пресеты не затрагиваются.
- **Context-меню:** оба оставшихся меню получают точный локальный rect от контрола (knob/lever/
  voicing/footswitch/jack/cell/channel capsule) и используют screen-area привязку JUCE; нативных
  диалогов и modal loops в плагине нет (`0` в MinGW `build.ninja`, CMake `JUCE_MODAL_LOOPS_PERMITTED`
  только в `vespera_ui_snapshot`).

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` обновлён строго As-Is (215 строк, 7 разделов, `<=250`): отражены `7C.2`-поповеры,
  тени/`VOICING`/halo/HARMONY/FEDOROV/About, новые ассеты и 22 гейта валидатора.
- `TODO.md`: строка статуса обновлена (`7B/7C/7C.2` закрыты, следующий шаг `7D`).
- `CHANGELOG.md`: добавлена запись `Итерация 7C.2` в `[Unreleased]`.
- Коммит на `main`: `feat(iter-7c2): refine shadows, knob halos, HARMONY/FEDOROV highlights, 2-column preset browser, right-anchored settings popover and artistic About`;
  `git push`, теги и GitHub Release не выполнялись.
- Вопросы к Архитектору перед `7D` остаются: (1) AU-тип `aumx` vs `aufx` для `auval`;
  (2) подтверждение каскада `2× HPF2 420 Hz` в CFWR из `7B`; (3) нужна ли заявка в SignPath
  Foundation для подписи Windows NSIS или оставить unsigned + SHA-256; (4) подтверждение
  растеризации `icon_copy.png` из `21-iconoir-copy.svg`.

### `git diff --stat` (Итерация 7C.2)

```
 CHANGELOG.md                                       |   11 +    # запись Итерации 7C.2 в [Unreleased]
 TODO.md                                            |    5 +-    # отметка 7C.2 закрытой, следующий шаг 7D
 assets/advanced_layout.json                        |  134 ++-    # новый художественный about_overlay (без dev-жаргона)
 assets/fedorov_logo_glow.png                       |  Bin 0 -> 15180 bytes    # мягкое свечение FEDOROV (314x90, нулевые кромки)
 assets/fedorov_logo_mask.png                       |  Bin 0 -> 7378 bytes    # глиф-маска FEDOROV (314x90, нулевые кромки)
 assets/harmony_labels_highlight.png                |  Bin 0 -> 8763 bytes    # атлас 3x108x120 подсветки RAW/ADAPT/LOCK
 assets/knob_brass_shadow.png                       |  Bin 9958 -> 10428 bytes    # усиленная тень MIX/OUT (alpha 0.50/0.40)
 assets/knob_pedal_shadow.png                       |  Bin 11714 -> 12330 bytes    # усиленная тень 7 ручек педали (alpha 0.50/0.40)
 assets/layout.json                                 |  155 ++-    # узлы 7C.2: hover_rect, highlight_rect, word_rects, effects_7c2
 assets/pedal_shadow.png                            |  Bin 30044 -> 50510 bytes    # глубокая тень педали (+14,+18), alpha 0.78/0.62, sigma 12
 docs/SPEC.md                                       |  166 +--    # As-Is синхронизация 7C.2 (215 строк, 7 разделов)
 .../iter_7c2/plots/ui_7c2_about_overlay.png        |  Bin 0 -> 354121 bytes
 .../iter_7c2/plots/ui_7c2_fedorov_hover.png        |  Bin 0 -> 828384 bytes
 .../iter_7c2/plots/ui_7c2_harmony_modes.png        |  Bin 0 -> 75884 bytes
 .../iter_7c2/plots/ui_7c2_idle_960x720.png         |  Bin 0 -> 828343 bytes
 .../iterations/iter_7c2/plots/ui_7c2_knob_halo.png |  Bin 0 -> 827401 bytes
 .../iter_7c2/plots/ui_7c2_preset_browser.png       |  Bin 0 -> 587895 bytes
 .../iter_7c2/plots/ui_7c2_settings_popover.png     |  Bin 0 -> 767231 bytes
 .../iter_7c2/plots/validation_iter_7c2.json        |  762 +++++++++++++
 src/cli/vespera_ui_snapshot.cpp                    |  693 ++++++++++--    # новые self-tests 7C.2, 7C.2-снимки, обновлённые пороги halo/shadows
 src/processor/plugin_editor.cpp                    |  291 +++--    # PresetBrowser/SettingsPopover wiring, withTargetScreenArea, shadows state
 src/processor/plugin_editor.h                      |   27 +-    # хуки поповеров, aboutTextForTest, новые приватные методы
 src/processor/plugin_processor.cpp                 |    2 +    # persistence shadowsEnabled в state
 src/processor/plugin_processor.h                   |    3 +    # shadowsEnabled getter/setter/field
 src/scripts/build_ui_7c_assets.py                  |  416 ++++++-    # генерация 7C.2 ассетов, исправлен PLATE_PER_CANVAS, about_overlay
 src/scripts/validate_iter_7c2.py                   |  799 +++++++++++++    # новый валидатор 7C.2 (22 гейта)
 src/ui/advanced_drawer.cpp                         |   19 +-    # halo cell 0.30/0.38 R=rKnob+14, withTargetScreenArea для SYS_MIDI_CHANNEL
 src/ui/advanced_drawer.h                           |    4 +-    # сигнатура onParamContextMenu с Rectangle<int>
 src/ui/preset_manager.cpp                          |   14 +    # deleteUserPreset + публичный userPresetDirectory
 src/ui/preset_manager.h                            |    3 +-    # объявления deleteUserPreset/userPresetDirectory
 src/ui/sprite_mip_cache.cpp                        |   12 +-    # загрузка fedorov_logo_glow/mask и harmony_labels_atlas
 src/ui/sprite_mip_cache.h                          |    6 +    # геттеры и поля новых спрайтов
 src/ui/ui_layout.cpp                               |   47 +    # парсинг hover_rect, highlight_rect/word_rects, effects_7c2, about_overlay
 src/ui/ui_layout.h                                 |   17 +    # новые поля UiLayout для 7C.2
 src/ui/vespera_console_ui.cpp                      | 1184 ++++++++++++++++++--    # halo-ядро, тени/VOICING, HARMONY/FEDOROV highlight, PresetBrowser/SettingsPopover, About
 src/ui/vespera_console_ui.h                        |  134 ++-    # объявления PresetBrowserPopover/SettingsPopover и 7C.2 хуков
 36 files changed, 4457 insertions(+), 447 deletions(-)
 docs/iterations/iter_7c2/iter_7c2_report.md          | +       # этот отчёт (5 секций AGENTS)
```
