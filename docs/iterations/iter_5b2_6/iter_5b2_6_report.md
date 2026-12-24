# Отчёт Итерации 5B2.6 — Финальный UX и визуальный полиш `ADVANCED` по живому осмотру в Ableton Live (`v0.6.2`)

## 1. Executive Summary

Итерация `5B2.6` выполнена в Фазе B: устранены все 7 пунктов живого осмотра Заказчика в Ableton Live.
Закрытая кнопка `ADVANCED` больше не обводится угловатым полигоном — при наведении появляется только
мягкое тёплое радиальное свечение вокруг запечённого слова, а тултип заменён на `Open Advanced Panel` /
`Close Advanced Panel` без дев-жаргона. Из `SpotlightOverlay` удалена 48-px тёмная полоса-стык над
вкладками. Верх шторки стал прямой латунной линией во всю ширину без скруглений и угловых щелей;
низ шторки заканчивается на `y=684` и использует родную нижнюю полосу `consolePlateScaled_` с
запечённой скруглённой трапецией `ADVANCED` (самодельный полигон удалён, добавлен только мягкий
тёплый акцент вокруг слова). Активная вкладка подсвечена эллиптическим лучом-прожектором снизу вверх
с текстом `#F4E9D2`. Шесть малых `Choice`-селекторов укрупнены (`13.2 px`, шаг `23 px`, канавка
`12 px`, бусина `9.5 px`) и строго отцентрированы по фактической ширине самой длинной опции
(`offset=0.0 px`). Стрелки `MIDI CHANNEL` исправлены на `◀` слева и `▶` справа; заголовок
`MIDI CC LEARN MAP` выровнен по верхней линии рамки идентично `CHROMA ASTROLABE` с зазором до шапки
`19 px` (по глифам `30 px`). Клик в пустую область консоли выше `y=360` плавно закрывает шторку,
а клики по ручкам педали (включая `WARMTH`) продолжают работать штатно и шторку не закрывают.

`src/dsp/`, `src/processor/midi_cc_router.*`, 48 APVTS ID, `AboutOverlay` (кроме версии) и `user/`
не изменялись; сохранены `0` `beginTransparencyLayer`, `0` low/medium resampling, physical-DPI кэши,
`0` аллокаций в `processBlock`, остановка GUI-таймера в покое и строгий SSE2.

**Итог валидации 5B2.6:** **27 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b2_6.py` → `docs/iterations/iter_5b2_6/plots/validation_iter_5b2_6.json`.

### Таблица гейтов 5B2.6

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 007 855 B` = `2.8685 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b2_6_suite` | **PASS** | `VESPERA v0.6.2`; 5 вкладок; about; self-tests 36/36, Choice, arrows, tooltip, click-outside, MIDI router; HiDPI I/IV/V |
| `no_dev_jargon_in_tooltips` | **PASS** | тултипы `Open Advanced Panel` / `Close Advanced Panel`; `0` литералов `iteration`/`5B` в `src/ui` и `src/processor` |
| `closed_advanced_button_soft_glow` | **PASS** | удалены `advancedPoly`/`strokePath`/`fillPath`; мягкий радиальный `ColourGradient` вокруг слова (центр `480.5,700.5`) |
| `drawer_top_flat_no_dark_band` | **PASS** | `row y=360`: `min=151`, `max=152`, разброс `1.0`; вуаль `0.750–0.758`, max шаг строки `0.0064`; 48-px полоса удалена |
| `bottom_native_trapezoid_flush` | **PASS** | срез `y=684`; вне акцента нижняя полоса побитово равна idle (`MAD=0.0`, `max=0.0`); акцент `MAD=10.154`, `max=45`, `R-B=+8.688`; самодельный полигон удалён |
| `choice_composite_centered_and_scaled` | **PASS** | 6/6: `13.2 px`, шаг `23`, канавка `12`, бусина `9.5`, `max_centroid_offset=0.0 px`, бусина `max lum=224` |
| `midi_channel_arrows_direction_ok` | **PASS** | `◀` вершина `427.2` левее базы `434.8`; `▶` вершина `528.8` правее базы `521.2`; пиксельно `428<433` и `527>522` |
| `midi_panel_title_clearance_ge_12px` | **PASS** | `title bottom=420`, `header top=439` (`gap=19 px`); глифы `406..413` и `444..449` (`pixel gap=30 px`); стиль и центрирование идентичны Astrolabe |
| `tab_spotlight_glow_upward` | **PASS** | все 5 вкладок: верх `+7.30`, низ `+69.11` (`9.5×`), бок 60 px `+2.63/+23.66`; текст `#F4E9D2`, контраст `14.79:1` |
| `click_outside_empty_closes_drawer` | **PASS** | клик `(480,340)` → `topBar` → закрыто; клик `WARMTH (277.8,232.9)` → `pedalControls` → осталась открытой |
| `knob_geometry_and_astrolabe_preserved` | **PASS** | 29 Float `d=50`, зазоры `7/9 px`, `0` перекрытий; Astrolabe `20/30 px`, live MAD `2.5992` (`6040` px) |
| `midi_cc_router_rt_safe_and_persist` | **PASS** | Channel 3/Omni/Learn CC55→Hammer/preset survival/state roundtrip, `0` аллокаций в `processBlock` с MIDI CC |
| `about_overlay_clean_no_duplicate` | **PASS** | clean-строки `v0.6.2`, about-vs-idle MAD `29.33` |
| `advanced_hidpi_150_perf_smooth` | **PASS** | dpi `1.5×` (`1440×1080`): drag `0.160 ms` (`p95 0.182`, dirty `0.02383`), astrolabe `0.397 ms` (`p95 0.430`), slide `0.104 ms` (`p95 0.143`, steps 10, snapshot 1) |
| `gui_idle_timer_stops_with_drawer_open` | **PASS** | `idle_repaint_count_drawer_tab4=0`, `timer_running=false`; закрытая шторка также `0` |
| `no_low_resampling_zero_layers` | **PASS** | low/medium/beginTransparencyLayer = `0/0/0`; highResampling `9`; physical-DPI кэши сохранены |
| `control_sheets_built` | **PASS** | `ui_5b2_6_polish_review.png` `1920×2880` (`1 256 648 B`, 8 панелей, std `24.077`) |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.013223 @48k` / `0.024745 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF=0.014235`, `max_block_us=410.58`, `p95=197.54`, `0` NaN/Inf, `0` alloc |
| `windows_vst3_v062_build_deploy` | **PASS** | `Vespera.vst3` `9 935 338 B`, MD5 `352632310f24f90dc1160c951c0ede73`; Standalone `11 139 672 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b2_6.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3007855, "budget_bytes": 6291456, "total_mib": 2.8685, "file_count": 27}
[gate] ui_snapshots_5b2_6_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.6.2 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 496199, "mean": 33.039, "std": 25.617}, "tab2": {"size": [960, 720], "bytes": 494712, "mean": 32.898, "std": 25.646}, "tab3": {"size
[gate] no_dev_jargon_in_tooltips: PASS {"issues": [], "tooltip_selftest": {"ok": true, "closed_tooltip": "Open Advanced Panel", "open_tooltip": "Close Advanced Panel", "dev_jargon_count": 0}, "ui_string_literal_dev_jargon_hits": [], "legacy_tooltip_removed": true}
[gate] closed_advanced_button_soft_glow: PASS {"issues": [], "angular_polygon_removed": true, "soft_radial_glow_around_word": true, "glow_centre": [480.5, 700.5]}
[gate] drawer_top_flat_no_dark_band: PASS {"issues": [], "top_row_360": {"tab1": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab2": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab3": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab4": {"row360_min": 151.0, "ro
[gate] bottom_native_trapezoid_flush: PASS {"issues": [], "per_tab": {"tab1": {"outside_mad": 0.0, "outside_max": 0.0, "accent_mad": 10.154, "accent_max": 45.0, "accent_warm_r_minus_b": 8.688, "ok": true}, "tab2": {"outside_mad": 0.0, "outside_max": 0.0, "accent_mad": 10.154, "accent_max": 45.0, "accent_warm_r_minus_b": 8
[gate] choice_composite_centered_and_scaled: PASS {"issues": [], "small_choice_count": 6, "max_centroid_offset_px": 0.0, "per_choice": {"ADV_STR_MODE": {"display_name": "Harp Mode", "center_x": 132.0, "max_label_w": 34.14, "gap": 10.0, "groove_w": 12.0, "total_w": 56.14, "block_left": 103.93, "centroid_offset_px": 0.0, "font_px"
[gate] midi_channel_arrows_direction_ok: PASS {"issues": [], "left_vertices": [[427.2000122070312, 610.0], [434.7999877929688, 604.4000244140625], [434.7999877929688, 615.5999755859375]], "right_vertices": [[528.7999877929688, 610.0], [521.2000122070312, 604.4000244140625], [521.2000122070312, 615.5999755859375]], "left_apex
[gate] midi_panel_title_clearance_ge_12px: PASS {"issues": [], "title_rect": [650.0, 400.0, 232.0, 20.0], "header_rect": [610.0, 439.0, 314.0, 16.0], "layout_gap_px": 19.0, "title_glyph_rows": [406, 413], "header_glyph_rows": [444, 449], "pixel_glyph_gap_px": 30, "header_line_y": 456.0, "rows_top_y": 458.0, "identical_title_st
[gate] tab_spotlight_glow_upward: PASS {"issues": [], "per_tab": {"tab1": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta": 2.63, "bottom_side60_delta": 23.66, "upward_ratio_bottom_over_top": 9.5, "ok": true}, "tab2": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta":
[gate] click_outside_empty_closes_drawer: PASS {"issues": [], "selftest": {"ok": true, "empty_click_target_is_topbar": true, "empty_click_target": "topBar", "empty_click_closes_drawer": true, "warmth_click_target_is_pedal": true, "warmth_click_target": "pedalControls", "warmth_click_keeps_drawer_open": true, "empty_point": [4
[gate] knob_geometry_and_astrolabe_preserved: PASS {"issues": [], "float_count": 29, "knob_diameter_min_max": [50.0, 50.0], "label_to_arc_gap_min_px": 7.0, "value_to_arc_gap_min_px": 9.0, "overlap_pairs": [], "out_of_bounds": [], "astrolabe_title_to_medallion_gap_px": 20.0, "astrolabe_ring_to_telemetry_gap_px": 30.0, "astrolabe_l
[gate] midi_cc_router_rt_safe_and_persist: PASS {"issues": [], "selftest": {"ok": true, "wrong_channel_ignored": true, "wrong_channel_value_db": 0.0, "right_channel_applied": true, "right_channel_value_db": 12.0, "omni_applied": true, "omni_value_db": 0.09448814392089844, "learn_before": 14, "learn_captured_cc55_to_hammer": tr
[gate] about_overlay_clean_no_duplicate: PASS {"issues": [], "footer": "v0.6.2  ·  GNU GPLv3  ·  C++20 / JUCE 7 / SSE2", "about_vs_idle_mad_0_255": 29.33}
[gate] advanced_hidpi_150_perf_smooth: PASS {"issues": [], "dpi_scale": 1.5, "physical_window": [1440, 1080], "adv_knob_drag_ms": {"mean_ms": 0.15951935, "p95_ms": 0.182287, "dirty_area_ratio": 0.0238310185185185}, "astrolabe_tick_ms": {"mean_ms": 0.3966232333333334, "p95_ms": 0.429755, "dirty_area_ratio": 0.13478009259259
[gate] gui_idle_timer_stops_with_drawer_open: PASS {"idle_timer_stops_drawer_tab4": true, "idle_repaint_count_drawer_tab4": 0, "timer_running_after_audit_drawer_tab4": false, "idle_repaint_count_closed": 0}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "lowResamplingQuality_all_ui": 0, "mediumResamplingQuality_all_ui": 0, "beginTransparencyLayer_all_ui": 0, "highResamplingQuality_all_ui": 9}
[gate] control_sheets_built: PASS {"path": "docs/iterations/iter_5b2_6/plots/ui_5b2_6_polish_review.png", "size": [1920, 2880], "bytes": 1256648, "std": 24.077, "panel_count": 8}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.01322307, "rtf_96k": 0.02474505, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002549204, "strings_stage_rtf_48k": 0.003
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0142350269, "max_block_us": 410.575, "p95_block_us": 197.541, "non_finite": 0, "allocations": 0, "pass": true}
[gate] windows_vst3_v062_build_deploy: PASS {"version_0p6_2": true, "vst3_bytes": 9935338, "vst3_md5": "352632310f24f90dc1160c951c0ede73", "standalone_bytes": 11139672, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "splas
{
  "out": "docs/iterations/iter_5b2_6/plots/validation_iter_5b2_6.json",
  "summary": {
    "passed": 27,
    "failed": 0,
    "total": 27,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b2_6_suite": "PASS",
    "no_dev_jargon_in_tooltips": "PASS",
    "closed_advanced_button_soft_glow": "PASS",
    "drawer_top_flat_no_dark_band": "PASS",
    "bottom_native_trapezoid_flush": "PASS",
    "choice_composite_centered_and_scaled": "PASS",
    "midi_channel_arrows_direction_ok": "PASS",
    "midi_panel_title_clearance_ge_12px": "PASS",
    "tab_spotlight_glow_upward": "PASS",
    "click_outside_empty_closes_drawer": "PASS",
    "knob_geometry_and_astrolabe_preserved": "PASS",
    "midi_cc_router_rt_safe_and_persist": "PASS",
    "about_overlay_clean_no_duplicate": "PASS",
    "advanced_hidpi_150_perf_smooth": "PASS",
    "gui_idle_timer_stops_with_drawer_open": "PASS",
    "no_low_resampling_zero_layers": "PASS",
    "control_sheets_built": "PASS",
    "utf8_source_audit_zero": "PASS",
    "dsp_isolation_no_juce": "PASS",
    "sse2_flags_no_avx2": "PASS",
    "no_modal_loops_in_vst3": "PASS",
    "dsp_rt_alloc_zero": "PASS",
    "dsp_null_test_bitexact": "PASS",
    "dsp_multi_sr_25_25_cpu_lt_0p015_0p030": "PASS",
    "dsp_knob_sweep_no_spike": "PASS",
    "windows_vst3_v062_build_deploy": "PASS"
  }
}
```

**Фактический `advanced_hidpi_150` из `perf_5b2_6_raw.json`:**

```json
{
  "dpi_scale": 1.5,
  "logical_window": [
    960,
    720
  ],
  "physical_window": [
    1440,
    1080
  ],
  "adv_knob_drag_ms": {
    "mean_ms": 0.15951935,
    "p95_ms": 0.182287,
    "dirty_area_ratio": 0.0238310185185185
  },
  "astrolabe_tick_ms": {
    "mean_ms": 0.3966232333333334,
    "p95_ms": 0.429755,
    "dirty_area_ratio": 0.1347800925925924
  },
  "drawer_slide_step_ms": {
    "mean_ms": 0.1036248,
    "p95_ms": 0.143252,
    "timed_steps": 10,
    "snapshot_builds": 1
  }
}
```

## 2. Архитектурные и технические решения

- **Закрытая кнопка `ADVANCED` (`BottomConsoleBar`).** В `paint` удалён полигональный `Path` с
  `fillPath`/`strokePath`; при `advancedHover_ || advancedPressed_` рисуется только радиальный
  `ColourGradient` вокруг `layout_.advancedTextRect` (центр `480.5,700.5`, `rx=clamp(0.95*textW+8,
  50..76)`, `ry=18.5`, alpha `0.22/0.34`, stops `0.55 → 0.32×`), `fillEllipse` без transparency
  layers. Dirty-rect расширен до `advancedBBox.expanded(8)`. `getTooltip()` возвращает
  `Open Advanced Panel` / `Close Advanced Panel` по состоянию `advancedPanelOpen_`, которое
  синхронизируется из редактора в `onAdvancedClicked` и `onSlideState`; `AdvancedDrawer` также
  наследует `SettableTooltipClient` и отдаёт `Close Advanced Panel` при hover по родной трапеции.
- **`SpotlightOverlay`.** Удалён блок `feather` (`y=topY-48..topY`, alpha `0.24→0.42`). Осталась
  ровная градиентная вуаль на `0..topY` (`black 0.28→0.24`), масштабируемая `progress_`, плюс
  прежние мягкие ореолы/кольца вокруг релевантных ручек педали; `hitTest=false`.
- **Плоский верх и родной низ (`AdvancedDrawer`).** `paintChrome` больше не строит `Path` со
  скруглёнными углами: тело — прямоугольник `[0, topY, W, bottomCut-topY]`, где
  `bottomCut = layout_.advancedBBox.y = 684`; фон `#1C1815 → #13100E`, боковые виньетки, полоса
  вкладок, сетка и луч рисуются внутри клипа `[0,topY,W,324]`; сверху — `fillRect(0, topY, W, 1.25)`
  латунью `alpha 0.88` от левого до правого края. Самодельная трапеция (`advancedPoly`, линия
  `707.5`, `tongue`) удалена полностью. Ниже `y=684` drawer прозрачен, поэтому сквозь него видна
  родная полоса `consolePlateScaled_` с запечённой скруглённой трапецией; `paintNativeTongueAccent`
  добавляет только мягкий тёплый радиальный акцент вокруг `advancedTextRect` (клип по `y>=684`,
  alpha `0.22/0.34`). Slide-снимок строится высотой `bottomCut-topY=324` и блитится с клипом до
  `y=684`, поэтому анимация выезжает из-за родной нижней полосы, не перекрывая её.
- **Луч-прожектор вкладки.** Для активной вкладки в `paintChrome` рисуется эллиптический радиальный
  градиент: локальные координаты масштабируются в `(rx=0.64*tabW, ry=1.18*tabH)` с центром в
  нижней середине вкладки; stops `#F2C46D alpha 0.50` → `0.40: #E8B55C alpha 0.20` → `0.72:
  #D9A44E alpha 0.06` → `1.0 alpha 0`. У нижнего края — тонкий горизонтальный акцент с alpha
  `0→0.30→0.96→0.30→0` и шириной `2.6 px`; текст `#F4E9D2` (`bold 12.3`). Плоская заливка
  прямоугольника удалена.
- **Choice-композиты (`AdvancedControlCell`).** `choiceMaxLabelWidth()` измеряет самую длинную
  опцию шрифтом `bold 13.2` через `Font::getStringWidthFloat`; `choiceTextRect()` вычисляет
  `totalW = maxLabelW + 10 + 12`, `blockLeft = center.x - totalW*0.5`, `top = center.y - n*23*0.5 + 15`;
  `choiceGrooveRect()` ставит канавку `12 px` на `blockLeft + maxLabelW + 10`. `drawChoice` рисует
  стек `13.2 px` (шаг `23 px`) право-выровненным в текстовом блоке, канавку pill-radius `6` и бусину
  `d=9.5` (тень/золото/блик); `choiceIndexAt`/`mouseDrag` используют ту же геометрию. Для аудита
  добавлен `choiceGeometryForTest()` (6 записей в `choice_geometry_selftest`).
- **Стрелки `MIDI CHANNEL`.** Введена функция `arrowTriangle(ax, ay, left)`: для `left=true` вершина
  `(ax-3.8, ay)`, база `(ax+3.8, ay±5.6)`; для `left=false` вершина `(ax+3.8, ay)`, база
  `(ax-3.8, ay±5.6)`. `drawMidiChannel` строит `Path` из этих вершин; `midiArrowVerticesForTest()`
  отдаёт 6 точек в `midi_arrows_selftest`.
- **Шапка `MIDI CC LEARN MAP`.** В `advanced_layout.json` добавлен `header_rect [610,439,314,16]`,
  `table_rect` стал `[610,432,314,170]`; `UiLayout` парсит `midiHeaderRect`. `MidiCcMapPanel::paint`
  рисует заголовки колонок в `header_rect`, линию на `header.bottom+1=456`, строки с
  `rowsTop=header.bottom+3=458`; `mouseDown` использует ту же формулу. Оба заголовка
  (`CHROMA ASTROLABE`, `MIDI CC LEARN MAP`) рисуются общим `drawPanelTitle` (`bold 12.5`, `#DEC38B`,
  `withExtraKerningFactor(0.10)`, разрыв верхней линии `5 px`), `title_rect` у обоих `y=400,h=20`
  и центрированы в панели `x=766`.
- **Click-outside close.** `TopConsoleBar` получил `std::function<void()> onEmptyClick`; в
  `mouseDown` после проверок `FEDOROV`/капсулы/иконок/`A/B` (с `return` после `A/B`) вызывается
  `onEmptyClick`. Редактор в `topBar_.onEmptyClick` закрывает шторку только если
  `advancedDrawer_.isOpen()`, вызывая `close()` (плавная анимация). Поскольку `PedalControls`
  перехватывает ручки/`HARMONY`/`VOICING`/футсвичи своим `hitTest`, клики по ним не доходят до
  `TopConsoleBar` и шторку не закрывают. Для теста добавлен `topBarForTest()` и helper
  `findMouseTarget` (обход прямых детей в z-порядке с `hitTest`), не зависящий от видимости окна.
- **Версия и layout.** `calibrate_ui_5a.py` обновлён на `0.6.2`, `header_rect`/`table_rect` и
  мок-рендер MIDI; `layout.json`/`advanced_layout.json` перегенерированы, clean-about `v0.6.2`.
  `UiLayout` расширен `advancedTextRect` (из `bottom.advanced_handle.text_rect`) и `midiHeaderRect`.
  `vespera_ui_snapshot` пишет префикс `ui_5b2_6` и новые self-тесты.

## 3. Инспекция и метрики

### 3.1. Пиксельные и геометрические аудиты 7 пунктов

- **Тултипы/строки:** `tooltip_selftest` — `Open Advanced Panel` / `Close Advanced Panel`,
  `dev_jargon_count=0`; сканирование всех строковых литералов `src/ui` и `src/processor` — `0`
  совпадений `iteration|5B`.
- **Закрытая кнопка:** `BottomConsoleBar::paint` без `advancedPoly`/`strokePath(p`/`fillPath(p`;
  радиальный `ColourGradient` по `advancedTextRect`, `fillEllipse`, dirty `expanded(8)`.
- **Верх шторки:** `row 360` во всех 5 вкладках `min=151`, `max=152`, span `1.0`; коэффициенты
  вуали (open/idle) по полосам: `288–296: 0.7524`, `312–320: 0.7500`, `336–344: 0.7576`,
  `350–358: 0.7576`, максимальный шаг между строками `0.0064` — ровное приглушение без бордюра.
- **Низ шторки:** срез `y=684`; во всех 5 вкладках нижняя полоса `y=684..720` вне зоны акцента
  `[406..553]` побитово равна idle (`MAD=0.0`, `max=0.0`); внутри акцента `MAD=10.154`,
  `max=45`, тёплый сдвиг `R-B=+8.688`; самодельный полигон отсутствует.
- **Choice:** 6/6 — `font_px=13.2`, `row_height=23.0`, `groove_w=12.0`, `bead_diameter=9.5`,
  `gap=10.0`; `total_w = max_label_w + 22.0`; `centroid_offset_px=0.0` у всех; пиксельно
  максимум бусины `224`; `max_label_w`: Harp Mode `34.14`, Register Span `52.53`, Harmonic Bias
  `66.95`, Opto Position `80.75`, Aether Switch `103.75`, Pole Routing `96.51` px.
- **Стрелки:** левая вершина `(427.2,610)`, база `x=434.8`; правая вершина `(528.8,610)`, база
  `x=521.2`; пиксельно `left center_min=428 < top_min=433`, `right center_max=527 > top_max=522`.
- **Заголовок MIDI:** `layout gap=19 px`, глифы заголовка `406..413`, глифы шапки `444..449`,
  `pixel gap=30 px`; `title_rect` обоих заголовков `y=400,h=20`, центры `766`; линия шапки `456`,
  строки с `458`.
- **Луч вкладки:** дельта active−inactive по всем 5 вкладкам: верх центра `+7.30`, низ центра
  `+69.11` (`9.5×`), верх на боковом смещении `60 px` `+2.63`, низ `+23.66`; текст `#F4E9D2`,
  WCAG контраст `14.79:1`.
- **Click-outside:** `empty_click_target=topBar`, `empty_click_closes_drawer=true`;
  `warmth_click_target=pedalControls`, `warmth_click_keeps_drawer_open=true`.

### 3.2. Производительность HiDPI `1.5×` и покой

| Бенч (`dpi=1.5`, physical `1440×1080`) | mean, ms | p95, ms | dirty / прочее | Порог |
| :--- | ---: | ---: | ---: | :--- |
| `adv_knob_drag_ms` (Float Tab I) | 0.160 | 0.182 | `dirty_area_ratio=0.02383` | `<1.5 ms`, dirty `<0.045` |
| `astrolabe_tick_ms` (живой слой IV) | 0.397 | 0.430 | panel dirty `0.13478` | `<2.0 ms` |
| `drawer_slide_step_ms` (snapshot slide) | 0.104 | 0.143 | `timed_steps=10`, `snapshot_builds=1` | `<3.0 ms` |

- В покое с открытой вкладкой IV: `idle_repaint_count_drawer_tab4=0`,
  `timer_running_after_audit_drawer_tab4=false`; без шторки также `0`.
- `src/ui`: `low=0`, `medium=0`, `beginTransparencyLayer=0`, `high=9`; physical-DPI кэши
  `ensureStaticCache` и slide-snapshot (1:1 `drawImageAt`) сохранены.

### 3.3. DSP-регрессия, Windows-деплой и контрольный лист

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite; `dsp_null_test_bitexact`: `max_abs_diff=0.0`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: 25/25, `RTF=0.013223 @48k` / `0.024745 @96k`.
- `dsp_knob_sweep_no_spike`: `RTF=0.014235`, `max_block_us=410.58`, `p95=197.54`, `0` NaN/Inf,
  `0` аллокаций. `midi_cc_router_rt_safe_and_persist`: `ok=true`, `0` аллокаций в `processBlock`
  при 64 блоках с потоком MIDI CC.
- Windows x64 VST3 `v0.6.2`: `9 935 338 B`, MD5 `352632310f24f90dc1160c951c0ede73`, Standalone
  `11 139 672 B`; `17` системных DLL (`0` MinGW), 3 экспорта (`ExitDll`, `GetPluginFactory`,
  `InitDll`), без debug/symtab, splash off, `0` modal loops; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — source/dest MD5 совпадают
  (`352632310f24f90dc1160c951c0ede73`), per-user дубль отсутствует.
- Контрольный лист `ui_5b2_6_polish_review.png` (`1920×2880`, `1 256 648 B`, 8 панелей):
  Tab II, Tab IV, Tab V + 2× зумы луча активной вкладки, отцентрованного `HARMONIC BIAS`,
  стрелок `MIDI CHANNEL`, шапки `MIDI CC LEARN MAP` и родной нижней трапеции `ADVANCED`.
- Регрессии: `validate_iter_5b1.py` — **20/20 PASS** (изолированный `VESPERA_5B1_PLOTS`),
  `validate_iter_4b.py` — **19/19 PASS**, `validate_iter_5a.py` — **11/11 PASS**; исторические
  `iter_4b/plots/validation_iter_4b.json` и `iter_5a/plots/validation_iter_5a.json` восстановлены.

## 4. Проблемы, аномалии и Edge Cases

- **Стрелки `MIDI CHANNEL`.** В `5B2.5` вершина треугольника была ошибочно поставлена справа для
  «левой» стрелки (и слева для «правой»), поэтому визуально отображалось `▶ Omni ◀`. В `5B2.6`
  вершины вынесены в `arrowTriangle(...)`, проверяются и по координатам (`midi_arrows_selftest`), и
  по пиксельному профилю строк (центр vs верх).
- **Родная нижняя полоса и slide.** При простом уменьшении высоты тела шторки слайд-снимок всё ещё
  имел высоту `360` и закрашивал нижнюю полосу. Поэтому `buildSlideSnapshot` строит снимок высотой
  `bottomCut-topY=324`, а `paint` при анимации клипует блит по `y=684`; акцент на родной трапеции
  рисуется отдельно после блита и плавно проявляется по `eased` прогрессу.
- **Прозрачность и hover.** Радиальный акцент не использует `beginTransparencyLayer`; для
  корректного исчезновения свечения dirty-rect hover расширен до `advancedBBox.expanded(8)`.
- **Click-outside и z-order.** В headless-снимке `editor.getComponentAt()` возвращал `nullptr`,
  потому что окно не показано на десктопе. Self-test использует `findMouseTarget` — обход прямых
  детей редактора в обратном z-порядке с проверкой `isVisible()`, `getBounds()` и `hitTest()`, что
  воспроизводит боевую маршрутизацию JUCE без зависимости от видимости окна.
- **Пустая точка для click-outside.** Выбрана `(480,340)`: выше `y=360`, вне ручек/капсулы/иконок/
  `A/B`/`FEDOROV`, поэтому попадает в `TopConsoleBar`. Клик по `WARMTH (277.8,232.9)` попадает в
  `PedalControls` и оставляет шторку открытой.
- **Совместимость старых валидаторов.** Версии в `validate_iter_4b/5a/5b1/5b1_5/5b1_6/5b2/5b2_5`
  синхронизированы с `0.6.2`; исторические `docs/iterations/iter_5a/plots` после перегенерации
  восстановлены из `HEAD`.
- **Windows UAC.** `deploy_vst3.sh --system` запросил UAC; после подтверждения деплой выполнен,
  source/dest MD5 `352632310f24f90dc1160c951c0ede73` совпал, per-user дубля нет.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.6.2`, 7 разделов, 222 строки (`<=250`), без истории,
  планов и кода; отражены все изменения `5B2.6`, 27/27 гейтов и Windows MD5.
- **`TODO.md`:** верхний блок обновлён на `5B2.6` (`v0.6.2`, `27/27`); открытой остаётся только
  Итерация `6` (медиа-витрина, `README.md`, `LICENSE`, `.ico`, NSIS `Setup.exe`, `Portable.zip`,
  `SHA256SUMS.txt`, релиз `v1.0.0`).
- **`CHANGELOG.md`:** добавлена запись Итерации 5B2.6 в `[Unreleased]`.
- **Границы:** `src/dsp/`, `src/processor/midi_cc_router.*`, 48 APVTS ID и `user/` не изменялись;
  `AboutOverlay` изменён только в части версии/футера `v0.6.2`; vision и субагенты не использовались;
  `git push/tag/release` не выполнялись.
- **Вопросы к Архитектору (перед Итерацией 6):**
  1. Подтвердить состав медиа-витрины (демо-аудио, коллажи, README-скриншоты) и финальный список
     артефактов `v1.0.0` (`Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`).
  2. Подтвердить, что `MIDI_CC_MAP` по-прежнему хранится только в состоянии инстанса и не входит
     в factory-пресеты.
  3. Подтвердить, что 8-строчная таблица `MidiCcMapPanel` и 3-колоночная сетка `52/196/66 px`
     достаточны для UX; при необходимости `table_rect` расширяется без изменения заголовка.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                 |   10 +++  — запись Итерации 5B2.6: финальный UX-полиш `ADVANCED`, v0.6.2
 CMakeLists.txt                                               |    2 +-  — версия проекта `0.6.2`
 TODO.md                                                      |    6 +-  — верхний блок обновлён на 5B2.6 (`v0.6.2`, 27/27); открыта только Итерация 6
 assets/advanced_layout.json                                  |   12 ++-  — `header_rect`/`table_rect` MIDI-панели, clean-about `v0.6.2`
 assets/layout.json                                           |    4 +-  — синхронизирован clean-about (`v0.6.2`); main-консоль/педаль не менялись
 docs/SPEC.md                                                 |  266 ++++++++++++++++++++++++++++++--------------------------  — As-Is `v0.6.2`: 7 разделов, 222 строки; все изменения 5B2.6, 27/27, Windows MD5
 docs/iterations/iter_5b2_6/iter_5b2_6_report.md              |  369 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт 5B2.6: таблица 27 гейтов, stdout, perf, MD5, diffstat с пояснениями
 docs/iterations/iter_5b2_6/plots/perf_5b2_6_raw.json         |  145 +++++++++++++++++++++++++++++++  — сырой JSON `--perf-bench` 5B2.6 (`hidpi_150`, `advanced_hidpi_150`)
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_about_960x720.png  |  Bin 0 -> 394740 bytes  — snapshot `AboutOverlay` v0.6.2
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_active_960x720.png |  Bin 0 -> 829097 bytes  — snapshot активного состояния главной консоли v0.6.2
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_idle_960x720.png   |  Bin 0 -> 824552 bytes  — snapshot покоя главной консоли v0.6.2 (эталон родной нижней полосы)
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_polish_review.png  |  Bin 0 -> 1256648 bytes  — контрольный лист 8 панелей: Tab II/IV/V + 2× зумы луча, Harmonic Bias, стрелок, шапки MIDI и родной трапеции (`1920×2880`)
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_scale_150.png      |  Bin 0 -> 1595342 bytes  — snapshot масштаба UI 150% (`1440×1080`)
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_scale_85.png       |  Bin 0 -> 629514 bytes  — snapshot масштаба UI 85% (`816×612`)
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_snapshot.json      |    1 +  — JSON snapshot suite v0.6.2: 5 вкладок, about, self-test контролов/Choice/стрелок/тултипов/click-outside/MIDI, idle
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_tab1_960x720.png   |  Bin 0 -> 496199 bytes  — snapshot вкладки I: плоский верх, луч активной вкладки, родная нижняя полоса
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_tab2_960x720.png   |  Bin 0 -> 494712 bytes  — snapshot вкладки II: отцентрованные Choice HARP MODE / REGISTER SPAN + луч вкладки
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_tab3_960x720.png   |  Bin 0 -> 499091 bytes  — snapshot вкладки III: AETHER и обновлённый каркас шторки
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_tab4_960x720.png   |  Bin 0 -> 537513 bytes  — snapshot вкладки IV: Chroma Astrolabe + отцентрованный HARMONIC BIAS
 docs/iterations/iter_5b2_6/plots/ui_5b2_6_tab5_960x720.png   |  Bin 0 -> 490124 bytes  — snapshot вкладки V: MIDI CC LEARN MAP с новым зазором шапки и стрелками ◀/▶
 docs/iterations/iter_5b2_6/plots/validation_iter_5b2_6.json  |  798 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора 5B2.6: 27 PASS / 0 FAIL
 src/cli/vespera_ui_snapshot.cpp                              |  218 +++++++++++++++++++++++++++++++++++++++++++++-  — версия v0.6.2; self-tests `choice_geometry_selftest`, `midi_arrows_selftest`, `tooltip_selftest`, `click_outside_selftest`
 src/processor/plugin_editor.cpp                              |   11 +++  — `topBar_.onEmptyClick` закрывает открытую шторку плавно; синхронизация `advancedPanelOpen_`; обновлён `topBarForTest`
 src/processor/plugin_editor.h                                |    1 +  — добавлен accessor `topBarForTest()` для click-outside self-test
 src/scripts/calibrate_ui_5a.py                               |   17 ++--  — версия 0.6.2; `header_rect`/`table_rect` MIDI и мок-рендер шапки
 src/scripts/validate_iter_4b.py                              |    4 +-  — version gate под `0.6.2`
 src/scripts/validate_iter_5a.py                              |    2 +-  — version gate clean-about под `0.6.2`
 src/scripts/validate_iter_5b1.py                             |    4 +-  — version gate под `0.6.2`
 src/scripts/validate_iter_5b1_5.py                           |    6 +-  — version references под `0.6.2`
 src/scripts/validate_iter_5b1_6.py                           |   16 ++--  — version references под `0.6.2`
 src/scripts/validate_iter_5b2.py                             |   18 ++--  — version refs под `0.6.2`
 src/scripts/validate_iter_5b2_5.py                           |   22 ++---  — version refs под `0.6.2`
 src/scripts/validate_iter_5b2_6.py                           | 1093 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый валидатор 5B2.6: 27 гейтов (7 пунктов живого осмотра, луч вкладки, click-outside, perf/idle/DSP, deploy, контрольный лист)
 src/ui/advanced_drawer.cpp                                   |  312 ++++++++++++++++++++++++++++++++++++++++--------------------------  — плоский верх и срез на y=684 с родной полосой и мягким акцентом; луч-прожектор вкладки; Choice-геометрия по `getStringWidthFloat`; исправленные стрелки `arrowTriangle`; `midiHeaderRect`; uniform `SpotlightOverlay`; `paintNativeTongueAccent`, slide-клип
 src/ui/advanced_drawer.h                                     |   26 +++++-  — `ChoiceGeometryAudit`, `choiceMaxLabelWidth/choiceTextRect`, тестовые хуки геометрии/стрелок; `AdvancedDrawer : SettableTooltipClient`, `paintNativeTongueAccent`, `getTooltip`
 src/ui/ui_layout.cpp                                         |    9 ++  — парсинг `advancedTextRect` и `midiHeaderRect` с fallback
 src/ui/ui_layout.h                                           |    2 +  — поля `advancedTextRect` и `midiHeaderRect`
 src/ui/vespera_console_ui.cpp                                |   51 +++++++----  — мягкое радиальное свечение кнопки `ADVANCED` вместо полигона; тултипы `Open/Close Advanced Panel`; `BottomConsoleBar::setAdvancedPanelOpen`; `TopConsoleBar::onEmptyClick`
 src/ui/vespera_console_ui.h                                  |    6 +-  — `onEmptyClick`, `setAdvancedPanelOpen`, `advancedPanelOpen_`, тестовые сеттеры BottomConsoleBar
 39 files changed, 3113 insertions(+), 318 deletions(-)
```
