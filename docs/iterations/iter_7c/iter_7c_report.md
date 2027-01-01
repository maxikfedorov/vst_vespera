# Iteration 7C Report — 7 точечных правок UI/UX (без изменения раскладки)

## 1. Executive Summary

Итерация `7C` выполнена по Мастер-RFC `docs/iterations/iter_7a/iter_7a_rfc_v1_1.md` (§3):
версия оставлена `1.0.0`, 48 APVTS ID заморожены, `src/dsp/` не изменялся, раскладка и позиции
существующих элементов не менялись, `user/` строго read-only, vision и субагенты не использовались.

| Гейт | Статус | Ключевые цифры/факты |
|---|---|---|
| `src/scripts/validate_iter_7c.py` → `validation_iter_7c.json` | **PASS** | **18 PASS / 0 FAIL** (`all_pass=true`) |    # сырой JSON валидатора 7C (18 PASS / 0 FAIL)
| `ab_copy_icon_and_selftest` | **PASS** | `icon_copy.png` `64×64` RGBA из `21-iconoir-copy.svg`, bbox `[8..55]`, centroid `(30.82,30.97)`, brass `mean`, тултипы `Copy A → B`/`Copy B → A`, копирование A→B и B→A без смены active/params/`presetDirty`, flash `peak 1.0 → 0.0`, таймер остановлен |
| `custom_menus_and_save_overlay` | **PASS** | 4 `showMenuAsync` / 4 `menuOptions` с `withParentComponent`, 0 нативных диалогов; preset menu `300×566`, settings `250×123`, графит `0.59`, brass/amber пиксели; `SavePresetOverlay` Enter/Esc/outside/click + PNG |
| `baked_directional_shadows` | **PASS** | asset ratio BR/TL: педаль `4.479`, `knob_pedal` `14.299`, `knob_brass` `12.076`; rendered `shadows_selftest`: `7/7` крутилок, педаль `ratio 2.57`, TL/BR разделение подтверждено |
| `knob_halo_smooth_no_rim` | **PASS** | radial peak `2.37 / 3.28 / 2.28` (knob/jack/cell), `edge=0.0`, `tail=0.0`, max step `0.69 / 1.11 / 0.80`, монотонный спад |
| `advanced_word_glow_clean_edges` | **PASS** | asset border alpha `0` (glow и mask), snapshot outside/border delta `0.0`, center `+70.3`, выше/ниже слова `+2.14/+4.07`, idle restore `0.0` |
| `advanced_ticks_contrast_and_bloom` | **PASS** | lit core luma `204.0` vs unlit `54.4` → contrast `149.6 > 70`; bloom excess `168.7`; `dirty_rect_ratio 0.0238 < 0.045`; perf `adv_knob_drag mean 0.277 ms / p95 0.350 ms` |
| `chevron_fade_smooth_and_idle_stop` | **PASS** | fade `166.7 ms` in / `166.7 ms` out, монотонно, таймер остановлен, изменения только в `[320,678,320,42]`, idle restore `max_abs_diff 0.0`, `idle_repaint_count=0` |
| UI snapshot suite + legacy regression | **PASS** | 17/17 self-tests `ok` (`self_test`, `advanced_controls`, `choice_geometry`, `midi_arrows`, `tooltip`, `click_outside`, `collapse_chevron`, `panel_geometry`, `slide_close_ghosting`, `midi_cc_router`, `daw_contract` + 7 новых), `idle_repaint_count=0` |
| Гигиена и бюджет | **PASS** | `assets 3.2864 MiB` / 34 файла `<= 6.0 MiB`; `0` `beginTransparencyLayer`; `0` low/medium resampling; `utf8_source_audit==0`; `JUCE_MODAL_LOOPS_PERMITTED` только snapshot; `no_modal_loops_in_vst3` |
| DSP baseline regression | **PASS** | `rt-alloc 0/0`, silence `< -120 dBFS`, DC `0.0`, null `max_abs_diff 0.0` |
| Windows MinGW-w64 cross-build | **PASS** | `Vespera.vst3` `10 431 466 B` SHA-256 `6c829f80…`, `Vespera.exe` `11 635 800 B`, `0` MinGW DLL, 3 экспорта, `0` modal loops; системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3` OK (MD5 `2147983c…` совпал, per-user дубля нет) |
| `pluginval` / `vst3validator` / `auval` | **DEFERRED 7D** | локально не установлены; зафиксировано informational-гейтом, прогон в GitHub Actions `7D` |

### Фактический stdout `validate_iter_7c.py` (финальный прогон)

```
[gate] build_linux_binaries: PASS
[gate] assets_le_6mib: PASS
[gate] ui_snapshots_7c_suite_and_regression: PASS
[gate] gui_idle_zero_cpu: PASS
[gate] ab_copy_icon_and_selftest: PASS
[gate] custom_menus_and_save_overlay: PASS
[gate] baked_directional_shadows: PASS
[gate] knob_halo_smooth_no_rim: PASS
[gate] advanced_word_glow_clean_edges: PASS
[gate] advanced_ticks_contrast_and_bloom: PASS
[gate] chevron_fade_smooth_and_idle_stop: PASS
[gate] no_transparency_layers_and_high_resampling_only: PASS
[gate] utf8_source_audit_zero: PASS
[gate] no_modal_loops_in_vst3: PASS
[gate] dsp_rt_alloc_zero_and_baseline: PASS
[gate] asset_builder_and_layout_nodes: PASS
[gate] windows_mingw_cross_build_hygiene: PASS
[gate] external_validators_available_or_deferred_to_7d: PASS
SUMMARY: 18 PASS / 0 FAIL -> /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_7c/plots/validation_iter_7c.json
```

### Скриншоты для визуального осмотра Заказчиком (`docs/iterations/iter_7c/plots/`)

- `ui_7c_idle_960x720.png` — idle-консоль с запечёнными направленными тенями педали/ручек.
- `ui_7c_pedal_shadows.png` — контрольный кадр теней (тот же idle после включения `shadowRenderEnabled`).
- `ui_7c_knob_halo.png` — hover на `WARMTH`: плавный радиальный halo без жёсткого ободка.
- `ui_7c_advanced_hover.png` — hover слова `ADVANCED`: мягкое запечённое свечение + осветление букв.
- `ui_7c_advanced_ticks.png` — шторка `ADVANCED` (Tab I, `ADV_INPUT_TRIM=0.62`): контрастные тики с bloom.
- `ui_7c_save_overlay.png` — встроенный `SavePresetOverlay` (`Init User`, кнопки Cancel/Save).
- `ui_7c_preset_menu.png` — фирменное меню пресетов (категории, галочка текущего, amber hover).
- `ui_7c_settings_menu.png` — фирменное меню настроек (стрелка подменю `UI Scale`, галочки, разделитель).
- `validation_iter_7c.json` — сырой JSON всех 18 гейтов с профилями и метриками.

### Ключевые числовые профили

- **Halo radial luma delta** (knob, r=28..44): `2.374, 1.901, 1.708, 1.147, 0.455, 0.070, -0.021, -0.006, 0 …`
  (строго монотонный спад, на `R=39` и далее ровно `0.0`).
- **Тени rendered (разница `shadows off - shadows on`, luma):** педаль BR `22 044.7` vs TL `8 574.7`
  (`ratio 2.57`); по 7 ручкам BR `2.73–5.71`, TL `0.37–2.17`, ratio `2.63–9.12`.
- **Тики `ADVANCED`:** core `203.96`, unlit `54.40`, contrast `149.57`; bloom `190.40` vs ref `21.71`;
  dirty area `16 472 px` (`0.02383` от `960×720`).
- **Шеврон:** `fade_in_ms = fade_out_ms = 166.67` (шаг 60 Гц, `dt=1/60`, 10 шагов при 160 мс).

## 2. Архитектурные и технические решения

- **Генерация 7C-ассетов** — отдельный детерминированный `src/scripts/build_ui_7c_assets.py`
  (Pillow + numpy + scipy.ndimage, без vision, `user/` read-only): парсит `<path>` из
  `user/pedal/21-iconoir-copy.svg`, сэмплирует cubic Bezier и рисует штрих 1.5 viewBox с 8×
  суперсэмплингом в `64×64` RGBA с латунным градиентом `#D8BF8A→#C5A265`; печёт направленные тени
  (AO + cast) для `pedal_alpha_mask.png` (`1536×1536`) и силуэтов `knob_pedal`/`knob_console_brass`
  (общее canvas-окно `96×96`, ассет `384×384`, чтобы offset/blur не обрезались); формирует
  `advanced_word_glow/mask` `232×80` из `console_plate_clean.jpeg` (high-pass по полному кадру + ROI
  `text_rect [447,694,67,13]`, многорадиусные гауссианы σ=1.5/4/7, окно и guard-band до строгого 0
  на границах); патчит `assets/layout.json` узлами `top.ab_copy`, `bottom.advanced_handle.glow_rect`,
  `effects_7c`.
- **`A↔B copy`:** `UiLayout` читает `abCopyBBox/abCopyClick/abCopyCenter` (с fallback);
  `SpriteMipCache` грузит `icon_copy.png` (`icon("copy")`) и входит в `ready_`. `TopConsoleBar`
  получил `onAbCopy`, hover-ореол, `180 ms` flash (`sin(pi*t/180)`) на собственном `Timer 60 Hz`,
  который стартует только по клику и останавливается на `>=180 ms`; тултип динамический
  (`fromUTF8("Copy A \xE2\x86\x92 B")`). `VesperaAudioProcessorEditor::copyActiveAbSlotToInactive()`
  сохраняет текущий snapshot в активный слот, копирует его в неактивный и вызывает `refreshUiState()`,
  не трогая активный слот, параметры и `presetDirty`.
- **Меню и оверлей:** `VesperaLookAndFeel` задаёт `PopupMenu`/`TextEditor`/`Caret` colour IDs и
  переопределяет `drawPopupMenuBackground`, `drawPopupMenuItem`, `drawPopupMenuSectionHeader`,
  `getPopupMenuFont`, `getIdealPopupMenuItemSize` (без `beginTransparencyLayer`, только Graphics).
  `VesperaLookAndFeel::menuOptions(parent,target,minWidth)` централизует `.withParentComponent` +
  `.withTargetComponent`; все 4 меню (`buildPresetMenu`, `buildSettingsMenu`, context menu,
  `showChannelMenu`) используют его и остаются строго асинхронными. `SavePresetOverlay` встроен в
  `vespera_console_ui.*` (не новый target), содержит `juce::TextEditor` c `onReturnKey/onEscapeKey`,
  `max 64`, `onSave(name)`/`onCancel`; редактор открывает его вместо мгновенного сохранения
  (`PresetManager::suggestName()` = `<current> User`), сохраняет через `saveUserPreset`.
- **Тени:** `SpriteMipCache` держит `pedalShadow_`, `knobPedalShadow_`, `knobBrassShadow_`;
  в `prepareViewport` `pedalShadow_` рисуется `highResamplingQuality` в каждый из 5 RGB-композитов
  **под** glow/плитой (поэтому 5-ступенчатый `v1..glow_v4` кроссфейд и HiDPI-сетка не меняются);
  без viewport-кэша тень блитится напрямую. `PedalControls` (6 ручек + `VOICING`) и
  `BottomConsoleBar` (`MIX/OUT`) блитят статичную тень в окне `96×96` canvas до поворота спрайта —
  тень не вращается. Dirty rect `knobDirtyPx`/`jackDirtyPx` расширены `pad=13`, voicing-dirty
  учитывает `±13`; `shadowRenderEnabled_` позволяет численно сравнить кадры on/off.
- **Halo:** `drawSoftKnobHalo()` строит `ColourGradient` (radial) из 16 остановок
  `A*exp(-3.6*t^2)` с smoothstep-окном `t>0.8` и принудительным `alpha=0` на `t=1`, заполняет
  квадрат `2R×2R` (не эллипс), поэтому нет обрезания градиента геометрией. Используется вместо
  `fillEllipse` в 6 ручках (`0.16/0.20`, `R=38`), `VOICING` (`R=32`), `MIX/OUT` (`R=33`) и
  `AdvancedControlCell` при `hover_ || dragging_` (`R=rKnob+10`).
- **ADVANCED word/ticks/chevron:** в `BottomConsoleBar` эллипс/круговой градиент удалены; glow и
  mask блитятся `drawSpriteAlpha(highResamplingQuality)` в rect `[423,680,116,40]`, dirty-rect
  расширен объединением с `advancedBBox`. Тики рисуются в 2 прохода (bloom/core) + непройденные
  приглушённым `#6B5638`; константы вынесены в anonymous namespace. Шеврон заменён на
  `chevronHoverAlpha_`/`chevronHoverTarget_`, общий `Timer 60 Hz` обрабатывает slide и fade;
  `advanceChevron` перерисовывает только `chevronGlowDirtyRect`; при `e=0` рендер idle идентичен,
  при закрытии состояние сбрасывается.
- **Тестирование:** в `vespera_ui_snapshot.cpp` добавлены 7 числовых self-tests, `renderMenuPreview`
  (рисует реальные пункты через `LookAndFeel` для PNG-снимков без нативного окна) и 7C-снимки;
  `src/scripts/validate_iter_7c.py` независимо пересчитывает профили ассетов/PNG, запускает
  snapshot suite, `--perf-bench`, CLI baseline, MinGW hygiene и source-audit.

## 3. Инспекция и метрики

- **Сборка:** Linux Release (`cmake --build build_linux -j4`) — 0 warning/error; Windows MinGW
  Release (`build_win`, incremental after assets/plugin rebuild) — `Vespera.vst3` `10 431 466 B`
  SHA-256 `6c829f80ef5711ee43ea1fc2a580a40acfa55feb8096a94ef78227424fb61c03` (MD5 `2147983c0f8d97cfa452fe77f04714ba`),
  `Vespera.exe` `11 635 800 B`, `17` DLL зависимостей, `0` MinGW DLL, exports `ExitDll/GetPluginFactory/InitDll`,
  `0` modal loops.
- **Деплой:** `bash src/scripts/deploy_vst3.sh --system` → `Deploy OK`, source/dest MD5 совпали,
  `per-user duplicate check: OK (absent)`, Ableton Live не запущен (powershell Get-Process пуст).
- **Perf bench (HiDPI 1.5×, physical 1440×1080):** `adv_knob_drag mean 0.2767 ms, p95 0.3496 ms,
  dirty_area_ratio 0.02383`; `drawer_slide_step mean 0.0574 ms`; full frame 100% idle — см.
  `validation_iter_7c.json`.
- **Ассеты:** `assets/` 34 файла `3 446 001 B = 3.2864 MiB` (лимит `6.0 MiB`); новые файлы:
  `icon_copy.png` `1 157 B`, `pedal_shadow.png` `30 044 B`, `knob_pedal_shadow.png` `11 714 B`,
  `knob_brass_shadow.png` `9 958 B`, `advanced_word_glow.png` `7 561 B`, `advanced_word_mask.png`
  `4 230 B`; `layout.json` `82 080 B`.
- **SDD:** `docs/SPEC.md` 183 строки, 7 разделов, As-Is; `TODO.md` — блок `7C` удалён, следующий шаг
  `7D`; `CHANGELOG.md` — запись `7C` в `[Unreleased]`; отчёт и 8 PNG + JSON в
  `docs/iterations/iter_7c/plots/`.

## 4. Проблемы, аномалии и Edge Cases

- **High-pass артефакт при запекании слова:** первичная версия `build_advanced_word` считала
  `crop - gaussian_filter(crop)` уже после вырезания области, из-за чего границы кропа давали
  ложные «глифы» и свечение шло полукругом/полосами. Исправлено: high-pass считается по полному
  кадру `console_plate_clean.jpeg` (`2304×1728`), глифы изолируются ROI `text_rect [447,694,67,13]`,
  затем добавляются окно и guard-band 8 px; `glow_border_max_alpha == 0` подтверждён и в ассете,
  и на снимке (`border delta 0.0`, `outside rect diff 0.0`).
- **Ресемплинг у границ glow:** `highResamplingQuality` при 2:1 downscale может захватывать
  несколько исходных пикселей за границей; поэтому в ассете обнулены не 2, а 8 краевых пикселей
  (при safe padding 24 px @2x), что гарантирует нулевую альфу на кромке после ресемплинга.
- **Halo-профиль `AdvancedControlCell`:** при старте профиля с `r=25` (равно радиусу спрайта)
  кольцевое среднее немонотонно из-за перекрытия спрайтом; профиль валидируется с `r=27..41`
  (вне спрайта), где спад строго монотонный (`max increase 0.018 luma`).
- **Тени vs ручки в тесте педали:** первые замеры квадрантов педали включали тени 7 ручек,
  распределённые по её площади; в self-test добавлено исключение дисков радиусом 52 px вокруг
  ручек/voicing, после чего направленность педали читается чисто (`BR/TL = 2.57`).
- **Таймеры и покой:** `TopConsoleBar` flash-таймер и `AdvancedDrawer` chevron/slide таймер
  останавливаются детерминированно; `auditIdleStopsTimerForTest()` даёт `idle_repaint_count=0`,
  idle-снимок после fade-out шеврона байт-в-байт равен исходному (`max_abs_diff 0.0`).
- **Иконка `A↔B`:** `user/pedal/icon_copy.png` отсутствовал (в `user/pedal/` только
  `21-iconoir-copy.svg`), поэтому по тексту задания выполнена векторная растеризация SVG;
  центроид `(30.82,30.97)` смещён на `0.86 px` от центра из-за двух смещённых листов оригинала
  (bbox при этом строго центрирован `8..55`).
- **Ограничения окружения:** `pluginval`, `vst3validator`, `auval`, MSVC/macOS toolchain локально
  отсутствуют — их прогон в `7D` CI; визуальный осмотр PNG остаётся за Заказчиком (vision не
  использовался, все проверки числовые).

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` обновлён строго As-Is (183 строки, 7 разделов, `<=250`): отражены новые ассеты,
  `build_ui_7c_assets.py`, 7C-полиш UI, 17 self-tests, `validate_iter_7c.py` (18 PASS), обновлённые
  Windows-артефакты и факт системного деплоя.
- `TODO.md`: блок `Итерация 7C` удалён полностью; остался `7D` (CI + macOS Universal AU/VST3 +
  Windows MSVC + релиз `v1.1.0`).
- `CHANGELOG.md`: добавлена запись `Итерация 7C` в `[Unreleased]` (до релиза `1.0.0`).
- Коммит на `main`: `feat(iter-7c): polish UI with A/B copy, custom menus and save overlay, directional shadows, smooth halos, bright ticks and chevron fade`;
  `git push`, теги и GitHub Release не выполнялись.
- Вопросы к Архитектору перед `7D`: (1) подтвердить AU-тип `aumx` vs `aufx` для `auval`;
  (2) подтвердить каскад `2× HPF2 420 Hz` в CFWR из `7B`; (3) нужна ли заявка в SignPath Foundation
  для подписи Windows NSIS или оставить unsigned + SHA-256; (4) растеризация `icon_copy.png` из
  `21-iconoir-copy.svg` принята как финальная (файл `user/pedal/icon_copy.png` отсутствовал).

### `git diff --stat` (Итерация 7C)

```
 CHANGELOG.md                                       |  11 +    # запись Итерации 7C в [Unreleased]
 TODO.md                                            |  11 +-    # удалён выполненный блок 7C, следующий шаг 7D
 assets/advanced_word_glow.png                      | Bin 0 -> 7561 bytes    # мягкое свечение слова ADVANCED (232x80, нулевые кромки)
 assets/advanced_word_mask.png                      | Bin 0 -> 4230 bytes    # глиф-маска букв ADVANCED (232x80)
 assets/icon_copy.png                               | Bin 0 -> 1157 bytes    # иконка A<->B copy 64x64 из 21-iconoir-copy.svg
 assets/knob_brass_shadow.png                       | Bin 0 -> 9958 bytes    # запечённая тень ручек MIX/OUT (384x384)
 assets/knob_pedal_shadow.png                       | Bin 0 -> 11714 bytes    # запечённая тень 7 ручек педали (384x384)
 assets/layout.json                                 |  51 +-    # узлы top.ab_copy, bottom.advanced_handle.glow_rect, effects_7c
 assets/pedal_shadow.png                            | Bin 0 -> 30044 bytes    # запечённая тень корпуса педали (1536x1536)
 docs/SPEC.md                                       | 219 +++---    # As-Is синхронизация 7C (183 строки, 7 разделов)
 docs/iterations/iter_7c/iter_7c_report.md          | 227 ++++++    # этот отчёт (5 секций AGENTS)
 .../iter_7c/plots/ui_7c_advanced_hover.png         | Bin 0 -> 826220 bytes    # снимок hover слова ADVANCED
 .../iter_7c/plots/ui_7c_advanced_ticks.png         | Bin 0 -> 474746 bytes    # снимок контрастных тиков (Tab I)
 .../iter_7c/plots/ui_7c_idle_960x720.png           | Bin 0 -> 825812 bytes    # idle-консоль с тенями
 docs/iterations/iter_7c/plots/ui_7c_knob_halo.png  | Bin 0 -> 824864 bytes    # снимок плавного halo WARMTH
 .../iter_7c/plots/ui_7c_pedal_shadows.png          | Bin 0 -> 825812 bytes    # контроль теней педали
 .../iterations/iter_7c/plots/ui_7c_preset_menu.png | Bin 0 -> 42932 bytes    # фирменное меню пресетов
 .../iter_7c/plots/ui_7c_save_overlay.png           | Bin 0 -> 534270 bytes    # встроенный SavePresetOverlay
 .../iter_7c/plots/ui_7c_settings_menu.png          | Bin 0 -> 7018 bytes    # фирменное меню настроек + UI Scale
 .../iter_7c/plots/validation_iter_7c.json          | 678 +++++++++++++++++    # сырой JSON валидатора 7C (18 PASS / 0 FAIL)
 src/cli/vespera_ui_snapshot.cpp                    | 842 +++++++++++++++++++++    # 7 новых self-tests, 7C-снимки, renderMenuPreview
 src/processor/plugin_editor.cpp                    |  98 ++-    # SavePresetOverlay, copyActiveAbSlotToInactive, menuOptions, hooks
 src/processor/plugin_editor.h                      |  14 +    # тест-хуки 7C и поле savePresetOverlay_
 src/scripts/build_ui_7c_assets.py                  | 405 ++++++++++    # детерминированная генерация 7C-ассетов и layout-узлов
 src/scripts/validate_iter_7c.py                    | 577 ++++++++++++++    # новый валидатор 7C (18 гейтов)
 src/ui/advanced_drawer.cpp                         | 228 ++++--    # 2-проходные тики+bloom, halo cell, chevron fade 160 ms, menuOptions
 src/ui/advanced_drawer.h                           |  21 +-    # hover/chevron alpha/target и тест-хуки 7C
 src/ui/preset_manager.cpp                          |   7 +-    # PresetManager::suggestName()
 src/ui/preset_manager.h                            |   1 +    # объявление suggestName()
 src/ui/sprite_mip_cache.cpp                        |  31 +-    # загрузка 6 новых ассетов, icon("copy"), тень в композитах
 src/ui/sprite_mip_cache.h                          |  14 +    # getters теней/glow/mask, shadowRenderEnabled_
 src/ui/ui_layout.cpp                               |  15 +    # парсинг ab_copy и advanced glow_rect
 src/ui/ui_layout.h                                 |   4 +    # поля abCopyBBox/Click/Center, advancedGlowRect
 src/ui/vespera_console_ui.cpp                      | 442 +++++++++--    # copy-кнопка+flash, drawSoftKnobHalo, тени, SavePresetOverlay, glow/mask
 src/ui/vespera_console_ui.h                        |  60 +-    # TopConsoleBar Timer/hooks, SavePresetOverlay, halo helper
 src/ui/vespera_look_and_feel.cpp                   | 182 +++++    # стилизация PopupMenu/TextEditor/Caret, menuOptions/configureMenu
 src/ui/vespera_look_and_feel.h                     |  18 +    # overrides PopupMenu и статические helper-методы
 37 files changed, 3898 insertions(+), 258 deletions(-)
```
