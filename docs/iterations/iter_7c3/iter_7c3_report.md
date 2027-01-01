# Iteration 7C.3 Report — 4 финальных UI-штриха

## 1. Executive Summary

Итерация `7C.3` выполнена по двухэтапному СТОП-ГЕЙТУ: Этап 1 — только Linux `vespera_ui_snapshot`
и 5 превью-коллажей; после подтверждения Заказчика (`65%` свечения и остальные правки ОК) выполнен
Этап 2 — финализация, полная валидация, пересборка Windows MinGW, системный деплой и SDD-синхронизация.
`src/dsp/`, раскладка главной консоли, тени, шторка `ADVANCED`, `PresetBrowserPopover`,
`SavePresetOverlay` и `A↔B Copy` не изменялись; 48 APVTS ID и версия `1.0.0` сохранены; `user/`
read-only; vision и субагенты не использовались; `git push`/теги не выполнялись.

| Гейт | Статус | Ключевые цифры/факты |
|---|---|---|
| `src/scripts/validate_iter_7c3.py` → `validation_iter_7c3.json` | **PASS** | **22 PASS / 0 FAIL** (`all_pass=true`) |
| `halo_visible_smooth_65_percent` | **PASS** | `halo_intensity_scale=0.65`, `layout_final_scale=0.65`; peaks `32.13/34.59/34.84 luma`, snapshot `32.08`, edge `≈0`, tail `0.0` |
| `harmony_no_scrim_active_highlight` | **PASS** | scrim в исходнике отсутствует; snapshot deltas `+46.6/+33.1/+33.2 luma`; selftest `+52.2/+30.6/+21.7` |
| `settings_scale_buttons_roomy` | **PASS** | rect `[632,92,282,376]` (right `914`); 5 кнопок `46×26 px`, gap `5`, radius `4.8`, font `11.8`; snapshot graphite `0.661`, brass `5187 px` |
| `about_larger_typography_no_jargon` | **PASS** | panel `[120,56,720,608]`; кегли `39/15.5/13.5/13.8/13.8/12.8/12.5`; 0 dev-терминов; preview `960×720` |
| `ui_snapshots_7c3_suite_and_regression` | **PASS** | 23/23 self-tests `ok`; `idle_repaint_count=0`, `idle_timer_stops=true` |
| Регрессия 7C.2/7C | **PASS** | тени/VOICING/halo-preview/FEDOROV/browser/context-меню/A↔B/Save/ADVANCED word+ticks+chevron без регрессий |
| Гигиена и бюджет | **PASS** | `assets 3.3414 MiB` / 37 файлов `<= 6.0 MiB`; `0` `beginTransparencyLayer`; `highResamplingQuality`; `utf8_source_audit==0`; `0` modal loops |
| DSP baseline | **PASS** | `rt-alloc 0`, silence `< -120 dBFS`, DC `0.0`, null `0.0` |
| Windows MinGW Release + deploy | **PASS** | `Vespera.vst3` `10 542 058 B` SHA-256 `cc577cec…` (MD5 `226949be…`), `Vespera.exe` `11 747 416 B`, `0` MinGW DLL, 3 экспорта, `0` modal loops; `Deploy OK`, MD5 совпал, per-user дубля нет |

### Фактический stdout `validate_iter_7c3.py`

```
[gate] build_linux_binaries: PASS
[gate] assets_le_6mib: PASS
[gate] ui_snapshots_7c3_suite_and_regression: PASS
[gate] gui_idle_zero_cpu: PASS
[gate] pedal_shadow_deeper_visible_unclipped: PASS
[gate] knob_shadows_stronger_and_voicing_scaled: PASS
[gate] halo_visible_smooth_65_percent: PASS
[gate] harmony_no_scrim_active_highlight: PASS
[gate] fedorov_hover_glow: PASS
[gate] preset_browser_popover: PASS
[gate] settings_scale_buttons_roomy: PASS
[gate] about_larger_typography_no_jargon: PASS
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
SUMMARY: 22 PASS / 0 FAIL -> /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_7c3/plots/validation_iter_7c3.json
```

### Превью и снимки в `docs/iterations/iter_7c3/plots/`

- `preview_halo_collage_10_to_60.png` — коллаж `WARMTH`/`OUT` при `10%..60%` уровня `7C.2`.
- `preview_halo_collage_50_to_100_step5.png` — дополнительный коллаж `50%..100%` с шагом `5%`
  (по запросу Заказчика; выбран и зафиксирован `65%`).
- `preview_harmony_no_scrim.png` — 2× кропы `RAW / ADAPT / LOCK` без тёмного прямоугольника.
- `preview_settings_scale_buttons.png` — полный `960×720` + 2× кроп блока `UI Scale`.
- `preview_about_larger_font.png` — полный `960×720` с увеличенной типографикой `AboutOverlay`.
- `ui_7c3_*.png` (10 файлов) — обновлённые снимки snapshot suite; `validation_iter_7c3.json` — 22 гейта.

## 2. Архитектурные и технические решения

- **Halo 65%:** в `src/ui/vespera_console_ui.cpp` введена централизованная переменная
  `gHaloIntensityScale = 0.65f`; `drawSoftKnobHalo()` умножает на неё входную `intensity`, поэтому
  одинаково масштабируются 6 ручек педали, `VOICING`, `MIX/OUT` и ячейки `ADVANCED` (в
  `src/ui/advanced_drawer.cpp` зафиксирован комментарий о централизованном масштабе). Добавлены
  `setHaloIntensityScale()`/`haloIntensityScale()` для превью-режима; `layout.json`
  `effects_7c.halo_final_scale = 0.65`. Форма градиента, радиус `+14` и строгий `0.0` на кромке
  не менялись.
- **HARMONY без scrim:** из `PedalControls::paint` полностью удалены `fillRoundedRectangle` и
  `Colours::black.withAlpha(0.28f)`; рисуется только кадр активного режима из
  `assets/harmony_labels_highlight.png` поверх исходной текстуры.
- **SettingsPopover:** карточка `[632,92,282,376]` (правая привязка `right=914`, высота `+32 px`);
  `scalePillRect(i)` — `x = card.x + 16 + i*51`, `y = card.y + 54`, `46×26 px`; отрисовка
  `fillRoundedRectangle(pr, 4.8f)` и `boldFont(11.8f)`; подпись `UI Scale` `11.5 px`; все
  последующие `toggleRowRect/actionRowRect/separator/heading` сдвинуты на `+32 px`; контракт
  кликов/`Esc`/вне/шестерёнки сохранён; `layout.json` содержит узел `scale_buttons`.
- **AboutOverlay:** геометрия вынесена в `advanced_layout.json.about_overlay` (карточка
  `[120,56,720,608]`, центр холста `480×360`), добавлен узел `typography`; `paint()` использует
  `displayFont(39.0f)`, `uiFont(15.5f)`, `boldFont(13.5f)`, `boldFont(13.8f)`, `uiFont(13.8f)`,
  `boldFont(12.8f)`, `boldFont(12.5f)`, `maxLines` `4` для тела саунда и `5` для эстетики; футер и
  `Close` не пересекаются с текстом.
- **QA/превью:** `vespera_ui_snapshot --iter7c3-previews <dir>` рендерит 2× кропы для halo/HARMONY
  и полные снимки Settings/About; `src/scripts/render_7c3_previews.py` собирает подписанные
  коллажи; `runHaloSelfTest` проверяет `halo_scale_ok` (`0.65 ± 0.01`), `peak >= 22`, `maxStep < 12`;
  `runHarmonyHighlightSelfTest` — `delta >= 18.0`; `runSettingsPopoverSelfTest` — новую геометрию и
  `scale_buttons_ok`. Новый `validate_iter_7c3.py` дополнительно проверяет исходники, layout-узлы,
  превью и регрессии.

## 3. Инспекция и метрики

- **Сборка Linux Release:** `cmake --build build_linux -j4` — без ошибок.
- **Валидатор:** `validate_iter_7c3.py` — **22 PASS / 0 FAIL**; 23/23 self-tests; `idle_repaint_count=0`;
  `assets/` 37 файлов `3 503 688 B = 3.3414 MiB` (лимит `6.0 MiB`, вырос на 604 B из-за
  `layout.json`/`advanced_layout.json`).
- **Halo:** selftest peaks `32.129 / 34.587 / 34.842 luma` (knob/jack/cell), edges
  `-0.006 / -0.009 / -0.010`, max steps `5.12 / 7.69 / 5.02`; snapshot ring peak `32.075`,
  edge `-0.006`, tail `0.0`.
- **HARMONY:** selftest deltas `+52.17 / +30.58 / +21.73 luma`; snapshot deltas
  `+46.60 / +33.12 / +33.19 luma`; `scrim_present_in_source=false`.
- **SettingsPopover:** self-test `ok=true`, `geometry_ok=true`, `scale_buttons_ok=true`,
  `card_rect=[632,92,282,376]`; snapshot card graphite `0.661`, brass `5187 px`, amber `3919 px`.
- **AboutOverlay:** self-test `ok=true`, `geometry_ok=true`; snapshot scrim corner diff `41.67`,
  card mean `28.68`, std `29.39`.
- **Windows MinGW:** `Vespera.vst3` `10 542 058 B` SHA-256
  `cc577cec241d47e8b0b48a617ffcdbd2c3d4e6355ed9e9eadc53592cd79b4467`, `Vespera.exe` `11 747 416 B`,
  17 DLL зависимостей, `0` MinGW DLL, 3 экспорта, `0` modal loops.
- **Деплой:** `bash src/scripts/deploy_vst3.sh --system` → `Deploy OK`, source/dest MD5
  `226949be55e56734705828a1f4de12ca`, `per-user duplicate check: OK (absent)`.
- **SDD:** `docs/SPEC.md` 222 строки, 7 разделов, As-Is; `TODO.md` отмечает `7C.3` закрытой;
  `CHANGELOG.md` — запись `7C.3` в `[Unreleased]`; отчёт + 15 PNG + JSON в `iter_7c3/plots/`.

## 4. Проблемы, аномалии и Edge Cases

- **Выбор 65%:** Заказчик сначала запросил дополнительный коллаж `50..100%` с шагом `5%` и выбрал
  `65%`; итоговое свечение — `0.65×` от `7C.2`, при этом пики `32–35 luma` остаются заметно выше
  порога видимости и ниже прежних `50–54 luma`, без ободка (`edge≈0`).
- **Инерция порогов self-test:** после удаления scrim минимальная разница активного слова упала с
  `~43` до `21.7 luma`; порог `runHarmonyHighlightSelfTest` снижен с `12.0` до актуального `18.0`,
  а snapshot-порог в валидаторе — `25.0` (факт `33.1`).
- **Halo self-test и `VOICING`:** `VOICING`/золотые/ячейки `ADVANCED` используют тот же
  централизованный масштаб, поэтому отдельные дублирующие множители не добавлялись (иначе было бы
  двойное ослабление `0.65²`).
- **Типографика About:** увеличенные кегли потребовали расширить карточку до `720×608` и пересчитать
  все rect-ы; `maxLines` увеличены, чтобы длинные английские абзацы не обрезались; футер и кнопка
  `Close` разнесены по горизонтали и не пересекаются.
- **Кнопки `UI Scale`:** ширина карточки `282 px` даёт `contentW=250 px`, что точно вмещает
  `5×46 + 4×5 = 250 px`; клики и hover продолжают работать по новым `scalePillRect`.
- **Превью и финальный default:** превью-режим передаёт `setHaloIntensityScale(pct/100)`, поэтому
  коллажи остаются корректными относительно `7C.2`, а боевой default зафиксирован `0.65f`.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` — As-Is, 222 строки, 7 разделов (`<=250`), отражает `7C.3`.
- `CHANGELOG.md` — запись `Итерация 7C.3` в `[Unreleased]`.
- `TODO.md` — `7C.3` закрыта, следующий шаг `7D`.
- Коммит на `main`: `fix(iter-7c3): tune knob halo intensity, remove HARMONY scrim, widen UI Scale buttons and enlarge About typography`;
  `git push`, теги и GitHub Release не выполнялись.
- Вопросы к Архитектору перед `7D` без изменений: (1) AU-тип `aumx` vs `aufx` для `auval`;
  (2) подтверждение каскада `2× HPF2 420 Hz` в CFWR из `7B`; (3) нужна ли заявка в SignPath
  Foundation; (4) подтверждение растеризации `icon_copy.png`.

### `git diff --stat` (Итерация 7C.3)

```
 CHANGELOG.md                                       |   8 +
 TODO.md                                            |   6 +-
 assets/advanced_layout.json                        | 129 +--    # about_overlay: карточка [120,56,720,608], новые rect-ы и typography
 assets/layout.json                                 |  28 +-    # settings_popover [632,92,282,376] + scale_buttons, halo_final_scale 0.65
 docs/SPEC.md                                       |  89 ++-    # As-Is синхронизация 7C.3 (222 строки, 7 разделов)
 .../iter_7c3/plots/preview_about_larger_font.png   | Bin 0 -> 295922 bytes
 .../plots/preview_halo_collage_10_to_60.png        | Bin 0 -> 327815 bytes
 .../plots/preview_halo_collage_50_to_100_step5.png | Bin 0 -> 481487 bytes
 .../iter_7c3/plots/preview_harmony_no_scrim.png    | Bin 0 -> 169836 bytes
 .../plots/preview_settings_scale_buttons.png       | Bin 0 -> 794665 bytes
 .../iter_7c3/plots/ui_7c3_about_overlay.png        | Bin 0 -> 310204 bytes
 .../iter_7c3/plots/ui_7c3_fedorov_hover.png        | Bin 0 -> 828684 bytes
 .../iter_7c3/plots/ui_7c3_harmony_adapt.png        | Bin 0 -> 828733 bytes
 .../iter_7c3/plots/ui_7c3_harmony_lock.png         | Bin 0 -> 828829 bytes
 .../iter_7c3/plots/ui_7c3_harmony_modes.png        | Bin 0 -> 77146 bytes
 .../iter_7c3/plots/ui_7c3_harmony_raw.png          | Bin 0 -> 828809 bytes
 .../iter_7c3/plots/ui_7c3_idle_960x720.png         | Bin 0 -> 828551 bytes
 .../iterations/iter_7c3/plots/ui_7c3_knob_halo.png | Bin 0 -> 827696 bytes
 .../iter_7c3/plots/ui_7c3_preset_browser.png       | Bin 0 -> 587895 bytes
 .../iter_7c3/plots/ui_7c3_settings_popover.png     | Bin 0 -> 736477 bytes
 .../iter_7c3/plots/validation_iter_7c3.json        | 809 +++++++++++++++++++
 src/cli/vespera_ui_snapshot.cpp                    | 137 +++-    # --iter7c3-previews, halo_intensity_scale, пороги halo/harmony, geometry кнопок
 src/scripts/build_ui_7c_assets.py                  |  42 +-    # синхронизированы geometry About и SettingsPopover/scale_buttons
 src/scripts/render_7c3_previews.py                 | 180 +++++    # новый скрипт сборки 5 превью-файлов 7C.3
 src/scripts/validate_iter_7c3.py                   | 871 +++++++++++++++++++++    # новый валидатор 7C.3 (22 гейта)
 src/ui/advanced_drawer.cpp                         |   1 +    # комментарий: финальный 65% halo применяется в drawSoftKnobHalo
 src/ui/vespera_console_ui.cpp                      |  79 +-    # halo 0.65, HARMONY без scrim, SettingsPopover, About typography
 src/ui/vespera_console_ui.h                        |   2 +    # API setHaloIntensityScale/haloIntensityScale
 28 files changed, 2214 insertions(+), 167 deletions(-)
 docs/iterations/iter_7c3/iter_7c3_report.md          | +       # этот отчёт (5 секций AGENTS)
```
