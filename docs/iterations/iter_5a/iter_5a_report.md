# Отчёт Итерации 5A — Калибровка интегрированного консольного UI VESPERA, 5 плит педали, layout JSON, 15 пресетов и RFC 5B

## 1. Executive Summary

Итерация `5A` (Фаза A) выполнена без изменения боевого C++ (`src/dsp/`, `src/processor/`, `src/ui/`,
`src/cli/`, `CMakeLists.txt` не изменялись), `user/` оставался строго read-only, vision не использовался.
Числовым CV-скриптом `src/scripts/calibrate_ui_5a.py` откалиброваны ассеты нового интегрированного
консольного UI по референсам `vespera_plugin_reference.jpeg` и `vespera_plugin_advanced_reference.jpeg`,
созданы 5 плит педали с унифицированными LED-линзами, маски эф по `glow_v4 - v1`, `assets/layout.json`,
`assets/advanced_layout.json`, `assets/presets_5a.json` (Init + 14 заводских пресетов), 3 offscreen-мокапа
для Заказчика и лаконичный RFC `iter_5a_rfc_5b.md`.

**Итог валидации:** **11 PASS / 0 FAIL** (`all_pass=true`, `elapsed=11.95 s`) —
`src/scripts/validate_iter_5a.py` → `docs/iterations/iter_5a/plots/validation_iter_5a.json`.

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_budget_le_6mib` | **PASS** | `2 145 462 B` (`2.0461 MiB`) при бюджете `6.0 MiB`; 26 файлов |
| `registration_residual_lt_0p15px` | **PASS** | `residual=0.00025 px` (`dx=0.00025, dy=0.0`), оба входа — JPEG |
| `pedal_plates_5_led_unified` | **PASS** | 5 RGB JPEG `1210×1210`; общая альфа-маска `noise_px_after=0`; LED `max_abs_diff 0.106 (CHAMBER) / 0.117 (AETHER)` |
| `fhole_masks_from_glow_v4_minus_v1` | **PASS** | left `17001 px` bbox `795..975×946..1325`, right `18397 px` bbox `1071..1251×945..1326`; разность `>60`, не `lum<22` |
| `voicing_angles_correct` | **PASS** | `PIANO -38.559°`, `CELLO +2.930°`, `ORGAN +43.072°` от центра `(1532.0,1024.5)`; порядок лево/верх/право |
| `layout_json_contract` | **PASS** | `960×720`, 6 ручек, 5 иконок, 6 делений `dB→y`, 4 жёлоба, `MIX/OUT d=53`, трапеция `ADVANCED`, WCAG `min 8.089` |
| `advanced_layout_36_of_36` | **PASS** | 5 вкладок, `8/8/8/6/6`, 36/36 ID и `display_name` = реестру, `CHROMA ASTROLABE` (12 нот), `MIDI CC LEARN MAP`, 5 полотен, WCAG `min 7.482` |
| `presets_schema_15_unique_in_ranges` | **PASS** | `Init + 14` заводских, 5 категорий `1/4/3/3/2/2`, все 48 параметров в диапазонах, уникальность подтверждена |
| `presets_cli_15_on_2_tracks_all_gates` | **PASS** | 30 рендеров `G1_20_rach` × `G2_tsvetok_melody`: `0` NaN/Inf, worst peak `-5.633 dBFS`, DC `-98.377 dBFS`, Sharpness `0.5745 Acum`, coloration `0.869 dB`, `Side<120` `-40.456 dB` |
| `sprites_centered_5_icons` | **PASS** | оси вращения `0.0 px` (knob_pedal/knob_console_brass/fs_button), 3 кадра HARMONY, 2 кадра A/B, 5 иконок 64×64 RGBA |
| `mockups_3_png_numeric_checks` | **PASS** | 3 PNG (`1920×1440`, `1920×480`, `1600×700`); 3-way blend diff `10% vs 0% = 0.5157`, `16% vs 0% = 0.7121` |

**Фактический stdout валидатора `validate_iter_5a.py`:**

```text
[gate] assets_budget_le_6mib: PASS {"total_bytes": 2145462, "budget_bytes": 6291456, "budget_mib": 6.0, "total_mib": 2.0461, "file_count": 26, "files": {"assets/EBGaramond12-Bold.ttf": 31180, "assets/EBGaramond12-Regular.ttf": 63840, "assets/UISans-Bold.ttf": 27880, "assets/UISans-Regular.ttf":
[gate] registration_residual_lt_0p15px: PASS {"residual_px": 0.00025, "dx_px": 0.00025, "dy_px": 0.0, "threshold_px": 0.15, "clean_real_format": "JPEG", "reference_real_format": "JPEG", "loss_before": 1.53718, "loss_after": 1.53717}
[gate] pedal_plates_5_led_unified: PASS {"plates": [{"stage": "v1", "format": "JPEG", "size": [1210, 1210], "mode": "RGB", "bytes": 277395, "ok": true}, {"stage": "glow", "format": "JPEG", "size": [1210, 1210], "mode": "RGB", "bytes": 265727, "ok": true}, {"stage": "glow_v2", "format": "JPEG", "size
[gate] fhole_masks_from_glow_v4_minus_v1: PASS {"source": "glow_v4 - v1 RGB mean difference > 60", "checks": {"left": {"area_stored": 17001, "area_recomputed": 17001, "bbox_source": [795, 946, 181, 380], "centroid_source": [886.13, 1140.32], "polygon_count": 4, "ok": true}, "right": {"area_stored": 18397,
[gate] voicing_angles_correct: PASS {"center_source": [1532.0, 1024.5], "order": ["PIANO", "CELLO", "ORGAN"], "angles": {"PIANO": {"computed_deg": -38.559, "stored_deg": -38.559, "error_deg": 0.0, "label_rect_canvas": [614.62, 298.83, 54, 16]}, "CELLO": {"computed_deg": 2.93, "stored_deg": 2.93,
[gate] layout_json_contract: PASS {"issues": [], "canvas": {"width": 960, "height": 720, "aspect": "4:3", "scales_percent": [85, 100, 115, 130, 150], "fixed_window": true, "resizable": false, "transform_policy": "setSize only; no setTransform"}, "pedal_rect": [74.286, -49.928, 810.087, 810.087
[gate] advanced_layout_36_of_36: PASS {"issues": [], "tab_control_counts": {"tab1": 8, "tab2": 8, "tab3": 8, "tab4": 6, "tab5": 6}, "parity": {"expected_count": 36, "actual_count": 36, "unique_count": 36, "matched": true, "ids": ["ADV_INPUT_TRIM", "ADV_HAMMER_ATTACK", "ADV_TRIODE_BIAS", "ADV_OPTO_
[gate] presets_schema_15_unique_in_ranges: PASS {"issues": [], "count": 15, "factory_count": 14, "categories": {"Init": 1, "Amp-less Grand Baritone": 4, "Cello & Vocal Cantilena": 3, "Cathedral Organ & Drone": 3, "Bright Stretch Aether": 2, "TENEBRAE -> VESPERA Hybrid": 2}, "unique": true}
[gate] presets_cli_15_on_2_tracks_all_gates: PASS {"case_count": 30, "failed_count": 0, "failures": [], "thresholds": {"non_finite": 0, "peak_le_dbfs": -0.09, "dc_lt_dbfs": -70.0, "sharpness_lt": 1.8, "coloration_lt_db": 1.5, "side120_le_db": -40.0}, "worst": {"peak_dbfs": -5.6333, "dc_dbfs": -98.377, "sharpn
[gate] sprites_centered_5_icons: PASS {"issues": [], "axis_offsets_px": {"knob_pedal": 0.0, "knob_console_brass": 0.0, "fs_button": 0.0}, "toggle_frames": 3, "ab_frames": 2, "icons": ["icon_undo.png", "icon_redo.png", "icon_save.png", "icon_gear.png", "icon_mixlock.png"]}
[gate] mockups_3_png_numeric_checks: PASS {"issues": [], "files": {"ui_mockup_console_states_2x2_5a.png": {"size": [1920, 1440], "format": "PNG", "bytes": 1726620, "std": 37.65}, "console_hall_blend_3way_5a.png": {"size": [1920, 480], "format": "PNG", "bytes": 594533, "std": 16.74}, "pedal_5stage_led_
{"summary": {"passed": 11, "failed": 0, "total": 11, "all_pass": true}, "elapsed_s": 11.95}
```

## 2. Архитектурные и технические решения

- **Интегрированная консоль вместо `TopSystemBar`.** `console_plate_clean.jpeg` (JPEG 2304×1728)
  зарегистрирован с `vespera_plugin_reference.jpeg` (JPEG 2336×1752) в общем размере 2304×1728:
  `dx=0.00025 px`, `dy=0.0 px`, `residual=0.00025 px` (`<0.15 px`). Через карту разности и
  high-pass профили извлечены все верхние/боковые/нижние элементы в координатах холста `960×720`.
- **Педаль.** Трансформ `source→canvas`: `scale=0.39555`, `px=74.286`, `py=-49.928`,
  квадрат `[74.286,-49.928,810.087,810.087]`; 6 ручек детектированы circle-fit по градиенту
  (`fit_rms=0.931 px`, `fit_max=1.283 px`). Для 150% масштаба плиты сохранены в `1210×1210`.
- **5 плит педали + LED.** `vespera_frame_v1`, `glow`, `glow_v2`, `glow_v3`, `glow_v4` прошли
  унификацию 2 негорящих стеклянных линз LED (патч из `v1` с 3-px feather поверх всех 5 плит до
  ресайза), поэтому при кроссфейде `v1 ↔ glow_v4` линзы не меняют яркость (независимая проверка
  `0.106 / 0.117` на готовых JPEG). Общая альфа-маска `pedal_alpha_mask.png` очищена от шумового
  альфа `0<α<8` до (`43 447 → 0` пикселей) и после ресайза.
- **Эфы и `VOICING`.** Маски левой/правой полости построены по разности `glow_v4 - v1` (`>60`,
  opening/closing/fill holes): площади `17001 / 18397 px` (асимметрия `7.6%`), полигоны сохранены
  в `layout.json` в source/normalized/canvas-координатах для процедурных струн 5B. Углы `VOICING`
  посчитаны от центра отверстия `(1532.0,1024.5)` по точкам арта: `PIANO -38.559°` (левый),
  `CELLO +2.930°` (верхний центр), `ORGAN +43.072°` (правый); для каждой точки сохранён
  `label_rect_canvas`.
- **Спрайты.** `knob_pedal.png` и `knob_console_brass.png` (256×256) отцентрированы по alpha-bbox
  (порог `>32`, устранён шумовой альфа-хвост `knob_tenebrae_flat_v2` на пороге `>8`), `fs_button.png`
  перецентрирован subpixel-сдвигом; оси вращения всех трёх `0.0 px`. `toggle_harmony_3pos.png` —
  атлас `384×216` (3 кадра `128×216`), `switch_ab_2pos.png` — атлас `256×128` (2 кадра `128×128`).
  5 векторных иконок 64×64 RGBA отрисованы с 4× supersampling.
- **`layout.json`.** Полная геометрия `960×720`: верх (`FEDOROV` click zone `[47,48,125,33]`,
  капсула outer `[320,47,320,35]`, inner `[331,56,298,17]`, стрелки, 5 иконок, `A/B` сокет
  `(850.5,64.0) r=13`), метры (`IN [84,189,49,358]`, `OUT [826,189,49,358]`, жёлоба `L/R 7×324`,
  шкала `+6→218.0, 0→275.0, -6→332.0, -12→389.0, -24→465.25, -48→526.25`), низ (`MIX/OUT`
  центры `(108.25,626.25)/(850.5,626.25)`, socket d=53, hole d=19, трапеция `ADVANCED`
  `[[425,684],[533,684],[553,709],[406,709]]`), палитра и WCAG-пары.
- **`advanced_layout.json`.** Шторка `y=360..720` (`170 ms` буфер), 5 вкладок с центрами
  `110/294/480/664/850`, сетки `4×2` (I–III) и `3×2` (IV–V), правая панель `[598,410,326,272]`:
  `CHROMA ASTROLABE` (12 нот `C..B`, компас `R=84`, hub `r=32`, поля `KEY/ENTROPY/KEY LOCK/DAMPER`)
  и `MIDI CC LEARN MAP` (10 видимых строк, RT-safe fixed-таблица). `36/36` контролов совпадают с
  `PARAMETER_REGISTRY.md` по ID, `display_name` и типам; `AboutOverlay` содержит `v0.5.0 → v1.0.0`.
- **Пресеты.** `assets/presets_5a.json` содержит `Init` + 14 заводских пресетов по 5 категориям
  RFC 1A, каждый — все 48 параметров в допустимых диапазонах (choices — целые индексы). Для
  прохождения `Side<120 ≤ −40 dB` на обоих реальных DI у части пресетов снижены `CORE_PEDAL`
  (до 40) и `ADV_SOUNDBOARD_WIDTH` (60–72) относительно стартовых чисел RFC; тембровая роль
  (STRETCH/SHEEN/STRINGS/CHAMBER/ML) сохранена.
- **Мокапы и RFC.** `calibrate_ui_5a.py` строит 3 offscreen PNG (Pillow, без vision):
  2×2 состояния консоли, 3-вариантный blend зала (с «призрачной» педалью 22%, чтобы был виден
  фон за педалью), полоса 5 плит + маски эф + диаграмма углов `VOICING`. RFC 5B описывает
  компоненты JUCE 7, реактивность, энергобюджет и 9 числовых гейтов 5B.

## 3. Инспекция и метрики

### 3.1. Бюджет `assets/` (`2 145 462 B` / `6 291 456 B`, `2.0461 MiB`)

| Файл | Байт |
| :--- | ---: |
| `assets/EBGaramond12-Bold.ttf` | 31180 |
| `assets/EBGaramond12-Regular.ttf` | 63840 |
| `assets/UISans-Bold.ttf` | 27880 |
| `assets/UISans-Regular.ttf` | 27836 |
| `assets/advanced_layout.json` | 36680 |
| `assets/console_plate.jpg` | 108819 |
| `assets/fs_button.png` | 99293 |
| `assets/icon_gear.png` | 3788 |
| `assets/icon_lock_closed.png` | 5203 |
| `assets/icon_lock_open.png` | 5612 |
| `assets/icon_mixlock.png` | 2777 |
| `assets/icon_redo.png` | 1904 |
| `assets/icon_save.png` | 1451 |
| `assets/icon_undo.png` | 1924 |
| `assets/knob_console_brass.png` | 102450 |
| `assets/knob_pedal.png` | 80545 |
| `assets/layout.json` | 75802 |
| `assets/pedal_alpha_mask.png` | 10025 |
| `assets/pedal_plate_1_v1.jpg` | 277395 |
| `assets/pedal_plate_2_glow.jpg` | 265727 |
| `assets/pedal_plate_3_glow_v2.jpg` | 268099 |
| `assets/pedal_plate_4_glow_v3.jpg` | 268602 |
| `assets/pedal_plate_5_glow_v4.jpg` | 269501 |
| `assets/presets_5a.json` | 28428 |
| `assets/switch_ab_2pos.png` | 18794 |
| `assets/toggle_harmony_3pos.png` | 61907 |
| **Итого** | **2145462** |

### 3.2. Прогон 15 пресетов через `./build_linux/vespera_cli` (худшее из `G1_20_rach` и `G2_tsvetok_melody`)

| ID | Пресет | Категория | Peak dBFS | DC dBFS | Sharpness Acum | Coloration dB | Side<120 dB | Статус |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| `Init` | Init | Init | -5.633 | -98.477 | 0.4911 | 0.7739 | -42.141 | PASS |
| `P01_Rachmaninoff_Concert_Grand` | Rachmaninoff Concert Grand | Amp-less Grand Baritone | -8.913 | -101.626 | 0.5149 | 0.8690 | -40.621 | PASS |
| `P02_Intimate_Felt_Upright` | Intimate Felt Upright | Amp-less Grand Baritone | -12.248 | -104.171 | 0.5284 | 0.4362 | -44.676 | PASS |
| `P03_Iron_Bell_Bass` | Iron Bell Bass | Amp-less Grand Baritone | -8.907 | -99.664 | 0.5009 | 0.8378 | -41.052 | PASS |
| `P04_Romantic_Nocturne` | Romantic Nocturne | Amp-less Grand Baritone | -8.622 | -100.974 | 0.5056 | 0.6410 | -42.184 | PASS |
| `P05_Solo_Cello_Cantilena` | Solo Cello Cantilena | Cello & Vocal Cantilena | -10.995 | -100.484 | 0.5466 | 0.8376 | -40.456 | PASS |
| `P06_Opera_Bass_Baritone` | Opera Bass-Baritone | Cello & Vocal Cantilena | -12.616 | -100.012 | 0.5553 | 0.6712 | -42.138 | PASS |
| `P07_Chamber_Strings_Trio` | Chamber Strings Trio | Cello & Vocal Cantilena | -9.406 | -99.602 | 0.5297 | 0.6917 | -41.638 | PASS |
| `P08_Cathedral_Principal_8_4` | Cathedral Principal 8'+4' | Cathedral Organ & Drone | -10.019 | -101.241 | 0.5678 | 0.7042 | -41.267 | PASS |
| `P09_Notre_Dame_Mixture` | Notre-Dame Mixture | Cathedral Organ & Drone | -9.606 | -101.990 | 0.5660 | 0.6098 | -41.626 | PASS |
| `P10_Sub_Bass_Liturgy_Drone` | Sub-Bass Liturgy Drone | Cathedral Organ & Drone | -10.493 | -102.990 | 0.5745 | 0.4928 | -43.005 | PASS |
| `P11_Silk_Plate_Bloom` | Silk Plate Bloom | Bright Stretch Aether | -7.512 | -104.300 | 0.4962 | 0.6373 | -43.618 | PASS |
| `P12_Crystal_Halo_No_Shimmer` | Crystal Halo (No Shimmer) | Bright Stretch Aether | -6.243 | -101.056 | 0.5000 | 0.7834 | -41.557 | PASS |
| `P13_Dark_Cathedral_Lead` | Dark Cathedral Lead | TENEBRAE -> VESPERA Hybrid | -11.802 | -100.761 | 0.5457 | 0.7987 | -41.471 | PASS |
| `P14_Monolith_Baritone_Wall` | Monolith Baritone Wall | TENEBRAE -> VESPERA Hybrid | -7.808 | -98.377 | 0.5473 | 0.8598 | -42.149 | PASS |

- Все 30 рендеров: `non_finite=0`, `peak <= -5.633 dBFS` (лимит `<= -0.09`),
  `DC <= -98.377 dBFS` (`< -70`), `Sharpness <= 0.5745 Acum` (`< 1.80`),
  `coloration <= 0.869 dB` (`< 1.5`), `Side<120 <= -40.456 dB` (`<= -40`).
- Категории: `Init 1`, `Amp-less Grand Baritone 4`, `Cello & Vocal Cantilena 3`,
  `Cathedral Organ & Drone 3`, `Bright Stretch Aether 2`, `TENEBRAE -> VESPERA Hybrid 2`.

### 3.3. Геометрия и CV-метрики

- **Регистрация:** `residual=0.00025 px` (порог `<0.15`), `loss 1.53718 → 1.53717`.
- **Педаль:** `scale=0.39555`, `px=74.286`, `py=-49.928`, `size=810.087`; 6 ручек:
  `WARMTH (277.8,232.89)`, `CHAMBER (354.93,232.89)`, `STRINGS (432.06,232.89)`,
  `STRETCH (526.0,232.69)`, `SHEEN (602.94,232.69)`, `PEDAL (680.27,232.69)`.
- **Метры:** `IN` жёлоба `L[96,204,7,324] R[115,204,7,324]`, `OUT` `L[838,204,7,324] R[857,204,7,324]`;
  шкала `+6, 0, -6, -12, -24, -48` → `y = 218.0, 275.0, 332.0, 389.0, 465.25, 526.25`.
- **Низ:** `MIX (108.25,626.25)` и `OUT (850.5,626.25)`, `socket d=53.0`, `hole d=19.0`;
  трапеция `ADVANCED` bbox `[406,684,147,25]`, текст `[447,694,67,13]`.
- **Эфы:** left `17001 px` `bbox 795..975 × 946..1325`, right `18397 px` `bbox 1071..1251 × 945..1326`;
  полигоны `4` и `6` контуров соответственно.
- **WCAG:** основной `layout.json` `min 8.089`; `advanced_layout.json` `min 7.482` (все пары `>=4.5`).
- **Мокапы:** `ui_mockup_console_states_2x2_5a.png` (`1920×1440`, `1 726 620 B`),
  `console_hall_blend_3way_5a.png` (`1920×480`, `594 533 B`, диффы `0.5157 / 0.7121`),
  `pedal_5stage_led_and_fholes_5a.png` (`1600×700`, `536 798 B`).

## 4. Проблемы, аномалии и Edge Cases

- **Один видимый слот иконки в референсе.** В `vespera_plugin_reference.jpeg` присутствует только
  один векторный слот — `Save` (floppy disk) в центре `(667,64.5)` — и переключатель `A/B` в
  `(850.5,64.0)`. Остальные 4 иконки (`Undo`, `Redo`, `Gear`, `Mix-Lock`) разложены в
  `layout.json.top.icons` с шагом `32 px` вправо от `Save` (свободная зона до `A/B`); это
  зафиксировано в `note` и в RFC 5B как открытый вопрос порядка иконок.
- **Шумовой альфа-хвост `knob_tenebrae_flat_v2.png`.** На пороге `alpha>8` исходник имеет выбросы
  до `x=2047, y=1`; центрирование по `alpha>32` дало ровный bbox `307..1740 × 306..1741` и ось
  вращения `0.0 px` после ресайза. `fs_button.png` имел смещение bbox-центра `(128.5,128.0)` —
  перецентрирован subpixel-сдвигом.
- **Шумовой альфа после ресайза маски.** Очистка `0<α<8` до ресайза LANCZOS оставляла `3173 px`
  промежуточных значений на `1210×1210`; добавлена повторная очистка после ресайза
  (`noise_px_after=0`).
- **Зал консерватории в 3-way мокапе.** При полностью непрозрачной педали радиальная маска за
  педалью почти не видна (10% и 16% отличались на `0.006`). Для контактного листа педаль
  отрисована «призрачно» (22% alpha), чтобы Заказчик видел именно фон за педалью; итоговый
  `assets/console_plate.jpg` в 5A — чистый (`hall_blend=0.0`), флаг `--hall-blend 0.10|0.16`
  перегенерирует плиту без изменения кода.
- **`Side<120` и стартовые числа пресетов RFC.** Высокие `CORE_PEDAL` (55–85) и
  `ADV_SOUNDBOARD_WIDTH` (70–78) давали `Side<120` от `-34.9` до `-39.8 dB` на `G2_tsvetok_melody`.
  В `presets_5a.json` для P04/P07/P08/P09/P10/P11/P12/P14 `CORE_PEDAL=40`, `SOUNDBOARD_WIDTH`
  `55–72`, `STRINGS` `30–55`; все 30 рендеров проходят с запасом (`worst -40.456 dB`).
- **Правая эфа в `glow_v4 - v1`.** Разностная маска даёт площади `17001 / 18397 px` (правая больше
  на `7.6%`) — существенно симметричнее старой пороговой `lum<22` (`23.4%`), поэтому для 5B
  используются именно разностные полигоны.
- **`VOICING`.** Углы считаются от центра отверстия `(1532.0,1024.5)`, а не от описанной
  окружности трёх точек; в `layout.json` сохранены и `radius_px`, и `angle_deg_from_plus_x`, и
  `angle_deg_from_top_clockwise`, и `label_rect_canvas`.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** не изменялся (боевой C++ не менялся; As-Is `v0.4.0`).
- **`TODO.md`:** 5A-задачи удалены; следующий этап — `5B` (боевой UI JUCE 7 `v0.5.0` по
  `iter_5a_rfc_5b.md`), далее `6` (релиз `v1.0.0`).
- **`CHANGELOG.md`:** добавлена запись Итерации 5A в `[Unreleased]`.
- **Артефакты 5A:** `assets/` (26 файлов, `2.046 MiB`), `docs/iterations/iter_5a/iter_5a_rfc_5b.md`,
  `docs/iterations/iter_5a/iter_5a_report.md`,
  `docs/iterations/iter_5a/plots/validation_iter_5a.json`, 3 offscreen-мокапа в
  `docs/iterations/iter_5a/plots/`.
- **Границы:** `user/` read-only; vision и субагенты не использовались; `git push/tag/release` не
  выполнялись; `docs/PARAMETER_REGISTRY.md` и 48 APVTS ID не изменялись.
- **Вопросы к Архитектору (для 5B):**
  1. Подтвердить порядок 5 иконок в верхней панели: `Save` — в видимом слоте `(667,64.5)`,
     `Undo/Redo/Gear/Mix-Lock` — справа с шагом `32 px` (`699/731/763/795`), либо задать иной
     порядок/координаты.
  2. Выбрать уровень подмешивания зала консерватории: `0%` (текущий `console_plate.jpg`),
     `10%` или `16%` (контактный лист `console_hall_blend_3way_5a.png`; перегенерация флагом
     `calibrate_ui_5a.py --hall-blend`).
  3. Подтвердить корректировку `CORE_PEDAL=40` и `SOUNDBOARD_WIDTH=55–72` в P04/P07–P12/P14
     ради `Side<120 <= -40 dB` на обоих реальных DI (иначе ослабить гейт или изменить anchor).
  4. Подтвердить, что 5 полотен Рембрандта/Серебряного века используются как правая панель
     вкладок I–III и как backdrop для IV–V, а вкладки IV–V показывают `CHROMA ASTROLABE` и
     `MIDI CC LEARN MAP` поверх/вместо живописи.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |   10 +  — добавлена запись Итерации 5A в `[Unreleased]` (калибровка UI, 5 плит, layout JSON, 15 пресетов, 11/11 гейтов)
 TODO.md                                            |   18 +-  — 5A-задачи удалены; следующий этап — `5B` (боевой UI JUCE 7 `v0.5.0` по RFC 5B)
 assets/advanced_layout.json                        | 1863 +++++++++  — контракт шторки Advanced: 5 вкладок, 36/36 контролов, сетки 4×2/3×2, Chroma Astrolabe, MIDI CC Learn Map, 5 полотен, AboutOverlay, WCAG
 assets/console_plate.jpg                           |  Bin 0 -> 108819 bytes  — консольная плита 1440×1080 JPEG (чистый вариант `hall_blend=0.0`, флаг `--hall-blend`)
 assets/fs_button.png                               |  Bin 113688 -> 99293 bytes  — перецентрированный спрайт футсвича 256×256 (ось вращения 0.0 px, шумовой альфа очищен)
 assets/icon_gear.png                               |  Bin 0 -> 3788 bytes  — векторная иконка Gear 64×64 RGBA (4× supersampling)
 assets/icon_mixlock.png                            |  Bin 0 -> 2777 bytes  — векторная иконка Mix-Lock 64×64 RGBA (4× supersampling)
 assets/icon_redo.png                               |  Bin 4181 -> 1904 bytes  — векторная иконка Redo 64×64 RGBA (4× supersampling)
 assets/icon_save.png                               |  Bin 0 -> 1451 bytes  — векторная иконка Save 64×64 RGBA (4× supersampling)
 assets/icon_undo.png                               |  Bin 4207 -> 1924 bytes  — векторная иконка Undo 64×64 RGBA (4× supersampling)
 assets/knob_console_brass.png                      |  Bin 0 -> 102450 bytes  — спрайт латунной ручки 256×256 RGBA (ось вращения 0.0 px)
 assets/knob_pedal.png                              |  Bin 0 -> 80545 bytes  — спрайт ручки педали 256×256 RGBA (ось вращения 0.0 px, alpha-хвост очищен)
 assets/layout.json                                 | 4045 ++++++++++++++++++++  — полная геометрия консоли 960×720: регистрация, педаль, 5 плит, LED, эфы, VOICING, 6 ручек, метры dB→y, MIX/OUT, ADVANCED, палитра WCAG
 assets/pedal_alpha_mask.png                        |  Bin 0 -> 10025 bytes  — общая альфа-маска силуэта педали 1210×1210 (шумовой альфа `0<α<8` очищен до 0 px)
 assets/pedal_plate_1_v1.jpg                        |  Bin 0 -> 277395 bytes  — плита педали v1 1210×1210 RGB JPEG (унифицированные LED-линзы)
 assets/pedal_plate_2_glow.jpg                      |  Bin 0 -> 265727 bytes  — плита педали glow 1210×1210 RGB JPEG (унифицированные LED-линзы)
 assets/pedal_plate_3_glow_v2.jpg                   |  Bin 0 -> 268099 bytes  — плита педали glow_v2 1210×1210 RGB JPEG (унифицированные LED-линзы)
 assets/pedal_plate_4_glow_v3.jpg                   |  Bin 0 -> 268602 bytes  — плита педали glow_v3 1210×1210 RGB JPEG (унифицированные LED-линзы)
 assets/pedal_plate_5_glow_v4.jpg                   |  Bin 0 -> 269501 bytes  — плита педали glow_v4 1210×1210 RGB JPEG (унифицированные LED-линзы)
 assets/presets_5a.json                             |  873 +++++  — матрица Init + 14 заводских пресетов (5 категорий, все 48 параметров в диапазонах, уникальность)
 assets/switch_ab_2pos.png                          |  Bin 0 -> 18794 bytes  — атлас переключателя A/B 2 кадра 128×128 (256×128 RGBA)
 assets/toggle_harmony_3pos.png                     |  Bin 0 -> 61907 bytes  — атлас HARMONY RAW/ADAPT/LOCK 3 кадра 128×216 (384×216 RGBA)
 docs/iterations/iter_5a/iter_5a_report.md          |  259 ++  — отчёт 5A (5 секций, stdout, таблица ассетов, 15 пресетов, мокапы, вопросы, diffstat)
 docs/iterations/iter_5a/iter_5a_rfc_5b.md          |   59 +  — лаконичный RFC 5B: компоненты JUCE 7, реактивность, 0% GUI CPU, 9 числовых гейтов 5B
 .../iter_5a/plots/console_hall_blend_3way_5a.png   |  Bin 0 -> 594533 bytes
 .../plots/pedal_5stage_led_and_fholes_5a.png       |  Bin 0 -> 536798 bytes
 .../plots/ui_mockup_console_states_2x2_5a.png      |  Bin 0 -> 1726620 bytes
 .../iter_5a/plots/validation_iter_5a.json          |  880 +++++
 src/scripts/calibrate_ui_5a.py                     | 2052 ++++++++++  — CV-калибровка и генерация ассетов/JSON/мокапов (Pillow/NumPy/SciPy, без vision, user/ read-only)
 src/scripts/validate_iter_5a.py                    |  586 +++  — валидатор 5A: бюджет, регистрация, LED/маски/VOICING, layout/36/36, 15 пресетов на 2 DI, спрайты, мокапы
 30 files changed, 10635 insertions(+), 10 deletions(-)
```
