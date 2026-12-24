# Отчёт Итерации 5B2.7 — Точечный фикс 3 последних багов `ADVANCED` (`v0.6.3`)

## 1. Executive Summary

Итерация `5B2.7` выполнена в Фазе B: исправлены ровно 3 бага живого осмотра `v0.6.2` в Ableton Live.

1. **Шлейф при закрытии/открытии шторки устранён.** `AdvancedDrawer` отслеживает `prevSlideTopPx_` /
   `lastSlideTopPx_`, а `PluginEditor` на каждом шаге `170 ms` slide и на финальном кадре вызывает
   `repaint()` всего окна (`lastSlideDirtyRects_`) — освободившаяся полоса и изменённая вуаль
   `SpotlightOverlay` гарантированно перерисовываются на родителе, что математически исключает
   ghosting на Windows GDI. При закрытии таймер останавливается, шторка скрывается. Новый
   `vespera_ui_snapshot --slide-close-ghosting-test` на постоянном буфере кадра (эмуляция GDI
   framebuffer) с перерисовкой строго запрошенных dirty-регионов даёт `max_abs_diff == 0.0` на всех
   шагах `0.85 → 0.65 → 0.45 → 0.25 → 0.0`.
2. **Шторка закрывает окно полностью до `y=720`.** Срез `y=684` и `paintNativeTongueAccent` удалены;
   `paintChrome` и `buildSlideSnapshot` строят полный корпус `y=360..720` (снимок `960×720`), родная
   трапеция не видна (`bottom_row_max_lum=17`, зона трапеции вне хэндла `max_lum=17`). Внизу по
   центру — компактная кнопка сворачивания `── ∨ ──`: две затухающие латунные линии (`x=420..462` /
   `498..540`) и векторный шеврон `∨` (`juce::Path`, `strokeWidth 1.6 px`, rounded caps, `14×6 px`,
   центр `480,702`), hover — мягкое золотое свечение `#F2C46D` без рамок и transparency layers,
   тултип `Close Advanced Panel`; вся область `x=380..580, y=684..720` плавно закрывает шторку.
3. **Заголовки `CHROMA ASTROLABE` и `MIDI CC LEARN MAP` больше не обрезаются.** `right_panel` опущен
   до `[598,420,336,264]`, оба `title_rect` — `y=410, h=18`; `ChromaAstrolabe::cacheCanvasRect()`
   расширяет `staticCache_`/dirty/clip до `y=406` (`rightPanelRect ∪ titleRect.expanded(4)`) и
   заполняет фон градиентом корпуса. Внутренности сдвинуты вниз: Astrolabe — стекло
   `[616,434,300,192]`, компас `center (766,530)`, `R=80/Ri=63`, ноты `R=71.4`, hub `28.5`,
   телеметрия `y=636..676`; MIDI — `table_rect [610,446,314,168]`, `header_rect [610,446,314,16]`,
   строки с `y=465`, hint `[610,616,314,16]`, кнопки `y=644..670`. Пиксельный аудит: полоса
   `y=400..409` чиста (`max_lum=24`), глифы обоих заголовков `y=415..422` высотой `8 px` (разница
   `0 px`), зазор от линии вкладок `y=398` — `17 px`; до кольца компаса `22 px`, до шапки MIDI
   `18 px` по layout и `28 px` по глифам.

`src/dsp/`, `src/processor/midi_cc_router.*`, 48 APVTS ID, главная консоль/педаль, `AboutOverlay`
(кроме версии `v0.6.3`), луч вкладки, отцентрованные Choice, стрелки `◀/▶` и click-outside close
не изменялись; сохранены `0` `beginTransparencyLayer`, `0` low/medium resampling, physical-DPI кэши,
`0%` GUI CPU в покое, `0` аллокаций в `processBlock` и строгий SSE2.

**Итог валидации 5B2.7:** **28 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b2_7.py` → `docs/iterations/iter_5b2_7/plots/validation_iter_5b2_7.json`.

### Таблица гейтов 5B2.7

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 007 855 B` = `2.8685 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b2_7_suite` | **PASS** | `VESPERA v0.6.3`; 5 вкладок; about; `mid_close_0p5.png`; self-tests 36/36, Choice, arrows, tooltip, click-outside, chevron, geometry, slide-ghosting, MIDI router; HiDPI I/IV/V |
| `no_dev_jargon_in_tooltips` | **PASS** | тултипы `Open Advanced Panel` / `Close Advanced Panel`; `0` литералов `iteration`/`5B` в `src/ui` и `src/processor` |
| `closed_advanced_button_soft_glow` | **PASS** | мягкий радиальный градиент вокруг слова (центр `480.5,700.5`), без полигона |
| `drawer_top_flat_no_dark_band` | **PASS** | `row y=360`: `min=151`, `max=152`, span `1.0`; вуаль `0.750–0.758`, шаг `0.0064` |
| `slide_close_no_ghosting_exact` | **PASS** | 5 шагов `0.85/0.65/0.45/0.25/0.0`: `dirty_rects=1`, `max_abs_diff=0.0`, `mean_abs_diff=0.0`; `top 360→381.87→461.43→566.91→663.75→720.0`; финальный таймер остановлен, шторка скрыта |
| `drawer_full_bottom_720_and_chevron` | **PASS** | все 5 вкладок: `bottom_row_max_lum=17`, вне шеврона `17`, `MAD` к idle `15.665`, зона трапеции `17`; шеврон `∨` 2 верхних сегмента `[472..473]/[486..487]`, апекс `[479..480]`, `16×8 px`; линии `L 71/28`, `R 72/29`; selftest hover/тултип/клики OK |
| `choice_composite_centered_and_scaled` | **PASS** | 6/6: `13.2 px`, шаг `23`, канавка `12`, бусина `9.5`, `max_centroid_offset=0.0 px` |
| `midi_channel_arrows_direction_ok` | **PASS** | `◀` вершина `427.2` левее базы `434.8`; `▶` вершина `528.8` правее `521.2` |
| `panel_titles_unclipped_and_clear` | **PASS** | оба заголовка: чистая полоса `y=400..409` `max_lum=24`, глифы `y=415..422` (`8 px`, `diff=0`), зазор от `y=398` `17 px`, над/под глифами `23/53`; до компаса `22 px`, до шапки MIDI `18 px` layout / `28 px` глифы; `cache_rect y=406` |
| `tab_spotlight_glow_upward` | **PASS** | все 5 вкладок: верх `+7.30`, низ `+69.11` (`9.5×`), бок `60 px` `+2.63/+23.66` |
| `click_outside_empty_closes_drawer` | **PASS** | `(480,340)` → `topBar` закрывает; `WARMTH` → `pedalControls`, остаётся открытой |
| `knob_geometry_and_astrolabe_preserved` | **PASS** | 29 Float `d=50`, зазоры `7/9 px`, `0` перекрытий; Astrolabe `22.1/26.0 px`, live MAD `2.5992` |
| `midi_cc_router_rt_safe_and_persist` | **PASS** | Channel 3/Omni/Learn, preset survival, state roundtrip, `0` аллокаций в `processBlock` |
| `about_overlay_clean_no_duplicate` | **PASS** | clean-строки `v0.6.3`, about-vs-idle MAD `29.33` |
| `advanced_hidpi_150_perf_smooth` | **PASS** | dpi `1.5×` (`1440×1080`): drag `0.153 ms`/dirty `0.02383`, astrolabe `0.377 ms`, slide `0.053 ms` (`p95 0.091`, steps 10, snapshot 1) |
| `gui_idle_timer_stops_with_drawer_open` | **PASS** | `idle_repaint_count_drawer_tab4=0`, `timer_running=false`; закрытая шторка `0` |
| `no_low_resampling_zero_layers` | **PASS** | low/medium/beginTransparencyLayer = `0/0/0`; highResampling `9`; physical-DPI кэши сохранены |
| `control_sheets_built` | **PASS** | `ui_5b2_7_fix_review.png` `1920×2880` (`1 441 092 B`, 8 панелей, std `24.113`) |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.014164 @48k` / `0.026228 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF=0.014684`, `max_block_us=318.36`, `p95=187.18`, `0` NaN/Inf, `0` alloc |
| `windows_vst3_v063_build_deploy` | **PASS** | `Vespera.vst3` `9 937 898 B`, MD5 `f58624c02485394a0a331ec07ddaad5c`; Standalone `11 141 720 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b2_7.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3007855, "budget_bytes": 6291456, "total_mib": 2.8685, "file_count": 27}
[gate] ui_snapshots_5b2_7_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.6.3 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 472729, "mean": 32.375, "std": 25.518}, "tab2": {"size": [960, 720], "bytes": 471416, "mean": 32.235, "std": 25.543}, "tab3": {"size
[gate] no_dev_jargon_in_tooltips: PASS {"issues": [], "tooltip_selftest": {"ok": true, "closed_tooltip": "Open Advanced Panel", "open_tooltip": "Close Advanced Panel", "dev_jargon_count": 0}, "ui_string_literal_dev_jargon_hits": [], "legacy_tooltip_removed": true}
[gate] closed_advanced_button_soft_glow: PASS {"issues": [], "angular_polygon_removed": true, "soft_radial_glow_around_word": true, "glow_centre": [480.5, 700.5]}
[gate] drawer_top_flat_no_dark_band: PASS {"issues": [], "top_row_360": {"tab1": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab2": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab3": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab4": {"row360_min": 151.0, "ro
[gate] slide_close_no_ghosting_exact: PASS {"issues": [], "steps": [{"target": 0.85, "progress": 0.85, "prev_top_px": 360.0, "top_px": 381.87, "dirty_rects": 1, "max_abs_diff": 0.0, "mean_abs_diff": 0.0, "ok": true}, {"target": 0.65, "progress": 0.65, "prev_top_px": 381.87, "top_px": 461.43, "dirty_rects": 1, "max_abs_dif
[gate] drawer_full_bottom_720_and_chevron: PASS {"issues": [], "per_tab": {"tab1": {"bottom_row_max_lum": 17.0, "bottom_outside_chevron_max_lum": 17.0, "bottom_vs_idle_mad": 15.665, "native_trapezoid_zone_outside_handle_max_lum": 17.0, "ok": true}, "tab2": {"bottom_row_max_lum": 17.0, "bottom_outside_chevron_max_lum": 17.0, "b
[gate] choice_composite_centered_and_scaled: PASS {"issues": [], "small_choice_count": 6, "max_centroid_offset_px": 0.0, "per_choice": {"ADV_STR_MODE": {"display_name": "Harp Mode", "center_x": 132.0, "max_label_w": 34.14, "gap": 10.0, "groove_w": 12.0, "total_w": 56.14, "block_left": 103.93, "centroid_offset_px": 0.0, "font_px"
[gate] midi_channel_arrows_direction_ok: PASS {"issues": [], "left_vertices": [[427.2000122070312, 610.0], [434.7999877929688, 604.4000244140625], [434.7999877929688, 615.5999755859375]], "right_vertices": [[528.7999877929688, 610.0], [521.2000122070312, 604.4000244140625], [521.2000122070312, 615.5999755859375]], "left_apex
[gate] panel_titles_unclipped_and_clear: PASS {"issues": [], "titles": {"CHROMA ASTROLABE": {"tab": "tab4", "title_rect": [646.0, 410.0, 240.0, 18.0], "clean_strip_400_409_max_lum": 24.0, "glyph_top_row": 415, "glyph_bottom_row": 422, "glyph_height_px": 8, "rows_contiguous": true, "gap_from_tab_line_y398_px": 17, "inside_tit
[gate] tab_spotlight_glow_upward: PASS {"issues": [], "per_tab": {"tab1": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta": 2.63, "bottom_side60_delta": 23.66, "upward_ratio_bottom_over_top": 9.5, "ok": true}, "tab2": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta":
[gate] click_outside_empty_closes_drawer: PASS {"issues": [], "selftest": {"ok": true, "empty_click_target_is_topbar": true, "empty_click_target": "topBar", "empty_click_closes_drawer": true, "warmth_click_target_is_pedal": true, "warmth_click_target": "pedalControls", "warmth_click_keeps_drawer_open": true, "empty_point": [4
[gate] knob_geometry_and_astrolabe_preserved: PASS {"issues": [], "float_count": 29, "knob_diameter_min_max": [50.0, 50.0], "label_to_arc_gap_min_px": 7.0, "value_to_arc_gap_min_px": 9.0, "overlap_pairs": [], "out_of_bounds": [], "astrolabe_title_to_medallion_gap_px": 22.1, "astrolabe_ring_to_telemetry_gap_px": 26.0, "astrolabe_l
[gate] midi_cc_router_rt_safe_and_persist: PASS {"issues": [], "selftest": {"ok": true, "wrong_channel_ignored": true, "wrong_channel_value_db": 0.0, "right_channel_applied": true, "right_channel_value_db": 12.0, "omni_applied": true, "omni_value_db": 0.09448814392089844, "learn_before": 14, "learn_captured_cc55_to_hammer": tr
[gate] about_overlay_clean_no_duplicate: PASS {"issues": [], "footer": "v0.6.3  ·  GNU GPLv3  ·  C++20 / JUCE 7 / SSE2", "about_vs_idle_mad_0_255": 29.33}
[gate] advanced_hidpi_150_perf_smooth: PASS {"issues": [], "dpi_scale": 1.5, "physical_window": [1440, 1080], "adv_knob_drag_ms": {"mean_ms": 0.1528206666666666, "p95_ms": 0.163442, "dirty_area_ratio": 0.0238310185185185}, "astrolabe_tick_ms": {"mean_ms": 0.3770447833333334, "p95_ms": 0.407275, "dirty_area_ratio": 0.138715
[gate] gui_idle_timer_stops_with_drawer_open: PASS {"idle_timer_stops_drawer_tab4": true, "idle_repaint_count_drawer_tab4": 0, "timer_running_after_audit_drawer_tab4": false, "idle_repaint_count_closed": 0}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "lowResamplingQuality_all_ui": 0, "mediumResamplingQuality_all_ui": 0, "beginTransparencyLayer_all_ui": 0, "highResamplingQuality_all_ui": 9}
[gate] control_sheets_built: PASS {"path": "docs/iterations/iter_5b2_7/plots/ui_5b2_7_fix_review.png", "size": [1920, 2880], "bytes": 1441092, "std": 24.113, "panel_count": 8}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0141643441, "rtf_96k": 0.0262280285, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.0027039075, "strings_stage_rtf_48k":
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0146837527, "max_block_us": 318.364, "p95_block_us": 187.175, "non_finite": 0, "allocations": 0, "pass": true}
[gate] windows_vst3_v063_build_deploy: PASS {"version_0p6_3": true, "vst3_bytes": 9937898, "vst3_md5": "f58624c02485394a0a331ec07ddaad5c", "standalone_bytes": 11141720, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "splas
{
  "out": "docs/iterations/iter_5b2_7/plots/validation_iter_5b2_7.json",
  "summary": {
    "passed": 28,
    "failed": 0,
    "total": 28,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b2_7_suite": "PASS",
    "no_dev_jargon_in_tooltips": "PASS",
    "closed_advanced_button_soft_glow": "PASS",
    "drawer_top_flat_no_dark_band": "PASS",
    "slide_close_no_ghosting_exact": "PASS",
    "drawer_full_bottom_720_and_chevron": "PASS",
    "choice_composite_centered_and_scaled": "PASS",
    "midi_channel_arrows_direction_ok": "PASS",
    "panel_titles_unclipped_and_clear": "PASS",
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
    "windows_vst3_v063_build_deploy": "PASS"
  }
}
```

**Результаты `--slide-close-ghosting-test` (постоянный буфер кадра, dirty-only repaint):**

```json
{
  "ok": true,
  "steps": [
    {
      "target_progress": 0.8500000238418579,
      "progress": 0.8500000238418579,
      "prev_top_px": 360.0,
      "top_px": 381.8699951171875,
      "dirty_rect_count": 1,
      "dirty_rects": [
        [
          0,
          0,
          960,
          720
        ]
      ],
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "exact_zero_diff": true
    },
    {
      "target_progress": 0.6499999761581421,
      "progress": 0.6499999761581421,
      "prev_top_px": 381.8699951171875,
      "top_px": 461.4300231933594,
      "dirty_rect_count": 1,
      "dirty_rects": [
        [
          0,
          0,
          960,
          720
        ]
      ],
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "exact_zero_diff": true
    },
    {
      "target_progress": 0.449999988079071,
      "progress": 0.449999988079071,
      "prev_top_px": 461.4300231933594,
      "top_px": 566.9100341796875,
      "dirty_rect_count": 1,
      "dirty_rects": [
        [
          0,
          0,
          960,
          720
        ]
      ],
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "exact_zero_diff": true
    },
    {
      "target_progress": 0.25,
      "progress": 0.25,
      "prev_top_px": 566.9100341796875,
      "top_px": 663.75,
      "dirty_rect_count": 1,
      "dirty_rects": [
        [
          0,
          0,
          960,
          720
        ]
      ],
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "exact_zero_diff": true
    },
    {
      "target_progress": 0.0,
      "progress": 0.0,
      "prev_top_px": 663.75,
      "top_px": 720.0,
      "dirty_rect_count": 1,
      "dirty_rects": [
        [
          0,
          0,
          960,
          720
        ]
      ],
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "exact_zero_diff": true
    }
  ],
  "step_count": 5,
  "worst_max_abs_diff": 0.0,
  "worst_mean_abs_diff": 0.0,
  "any_empty_dirty": false,
  "final_timer_stopped_and_hidden": true,
  "final_progress": 0.0,
  "final_is_animating": false,
  "final_is_visible": false,
  "persistent_buffer_emulation": "windows_gdi_dirty_rects_only"
}
```

**Анти-клиппинг заголовков (фактические пиксельные метрики):**

```json
{
  "issues": [],
  "titles": {
    "CHROMA ASTROLABE": {
      "tab": "tab4",
      "title_rect": [
        646.0,
        410.0,
        240.0,
        18.0
      ],
      "clean_strip_400_409_max_lum": 24.0,
      "glyph_top_row": 415,
      "glyph_bottom_row": 422,
      "glyph_height_px": 8,
      "rows_contiguous": true,
      "gap_from_tab_line_y398_px": 17,
      "inside_title_rect": true,
      "row_above_glyph_max_lum": 23.0,
      "row_below_glyph_max_lum": 53.0,
      "ok": true
    },
    "MIDI CC LEARN MAP": {
      "tab": "tab5",
      "title_rect": [
        650.0,
        410.0,
        232.0,
        18.0
      ],
      "clean_strip_400_409_max_lum": 24.0,
      "glyph_top_row": 415,
      "glyph_bottom_row": 422,
      "glyph_height_px": 8,
      "rows_contiguous": true,
      "gap_from_tab_line_y398_px": 17,
      "inside_title_rect": true,
      "row_above_glyph_max_lum": 23.0,
      "row_below_glyph_max_lum": 53.0,
      "ok": true
    }
  },
  "heights_equal_within_1px": true,
  "astro_title_to_compass_gap_px": 22.0,
  "midi_title_to_header_layout_gap_px": 18.0,
  "midi_title_to_header_pixel_gap_px": 28,
  "header_glyph_rows": [
    451,
    456
  ],
  "astro_cache_rect": [
    598.0,
    406.0,
    336.0,
    278.0
  ],
  "geometry_selftest": {
    "ok": true,
    "right_panel_rect": [
      598.0,
      420.0,
      336.0,
      264.0
    ],
    "astro_title_rect": [
      646.0,
      410.0,
      240.0,
      18.0
    ],
    "midi_title_rect": [
      650.0,
      410.0,
      232.0,
      18.0
    ],
    "astro_cache_rect": [
      598.0,
      406.0,
      336.0,
      278.0
    ],
    "title_overhang_above_panel_top_px": 10.0,
    "title_overhang_below_panel_top_px": 8.0,
    "title_to_compass_ring_gap_px": 22.0,
    "title_to_midi_header_gap_px": 18.0
  }
}
```

## 2. Архитектурные и технические решения

- **Устранение шлейфа на уровне родителя (`AdvancedDrawer` + `PluginEditor`).** В `AdvancedDrawer`
  добавлены `prevSlideTopPx_` и `lastSlideTopPx_`, обновляемые в `open()`/`close()`/`advanceAnimation()`.
  В `PluginEditor::onSlideState` введён флаг `slideSessionActive_`: пока идёт slide (`isAnimating()`)
  или это финальный кадр сессии, редактор вызывает `repaint()` всего окна и сохраняет
  `getLocalBounds()` в `lastSlideDirtyRects_`. Финальный вызов происходит после `setVisible(false)`
  в ветке завершения закрытия, поэтому освободившаяся область и `SpotlightOverlay` очищаются
  гарантированно. Оба компонента остаются `setOpaque(false)` и получают полные `setBounds` в
  `resized()`.
- **Полный корпус до `y=720` и векторный хэндл (`AdvancedDrawer`).** В `paintChrome` `bottomCut`
  заменён на `bottomY = layout_.canvasH` (`bodyH = 360`), `buildSlideSnapshot` создаёт снимок
  `viewW×viewH` полной высоты, `paint` блитит его без нижнего клипа и без `paintNativeTongueAccent`.
  Добавлен `drawCollapseButton`: при hover — радиальный `ColourGradient` `#F2C46D` (alpha `0.30`),
  две горизонтальные линии с градиентом alpha `0→0.62` (`420..462` и `498..540` на `y=701.5`) и
  `juce::Path`-шеврон `∨` шириной `14 px`, высотой `6 px`, `PathStrokeType(1.6f, curved,
  rounded)`; без `fillPath`/рамок и без transparency layers. Hit-rect `x=380..580, y=684..720`;
  `mouseMove`/`mouseExit` обновляют `collapseHover_` и dirty-rect вокруг хэндла; `getTooltip()`
  отдаёт `Close Advanced Panel`; `mouseDown` в hit-rect вызывает `close()`. В layout встроены
  тестовые аксессоры `collapseHitRectForTest()`, `chevronBoundsForTest()`, `prevSlideTopPxForTest()`.
- **Необрезанный заголовок Astrolabe и синхронный MIDI (`ChromaAstrolabe`, `MidiCcMapPanel`).**
  `ChromaAstrolabe::cacheCanvasRect()` возвращает `rightPanelRect.getUnion(astroTitleRect.expanded(4))`
  (`y=406..684`, `x=598..934`). `ensureStaticCache` использует эту область, заполняет фон тем же
  градиентом корпуса (`kDrawerTop → kDrawerBottom`, `y=360..720`) вместо `obsidian` и рисует
  `drawStatic` (панель + заголовок). `panelPxRect()` (dirty-регион телеметрии) также использует
  `cacheCanvasRect()`. `MidiCcMapPanel` расширяет `repaintPanel()` и ранний clip-check до
  `rightPanelRect ∪ midiTitleRect.expanded(4)`. Оба заголовка рисуются общим `drawPanelTitle`
  (`bold 12.5`, `#DEC38B`) в `title_rect y=410, h=18`.
- **Геометрия правых панелей (`assets/advanced_layout.json`, `calibrate_ui_5a.py`).**
  `right_panel [598,420,336,264]`; Astrolabe: `title_rect [646,410,240,18]`, `glass_rect
  [616,434,300,192]`, `compass_center [766,530]`, `compass_radius 80`, `compass_inner_radius 63`,
  `note_ring_radius 71.4`, `note_medallion_radius 8.5`, `hub_radius 28.5`, телеметрия
  `entropy/key_lock/damper_rect` `y=636,h=40`; MIDI: `title_rect [650,410,232,18]`, `table_rect
  [610,446,314,168]`, `header_rect [610,446,314,16]`, `hint_rect [610,616,314,16]`, кнопки
  `[610,644,150,26]` и `[774,644,150,26]`; clean-about `v0.6.3`.
- **Новые self-tests в `vespera_ui_snapshot`.** `runPanelGeometrySelfTest` (прямоугольники, кэш,
  зазоры), `runCollapseChevronSelfTest` (hit-rect, hover, тултип, клик по центру и краю),
  `runSlideCloseGhostingTest` (постоянный буфер, 5 шагов, сверка с чистым полным рендером), плюс
  отдельный CLI-флаг `--slide-close-ghosting-test`, возвращающий JSON и код `0/1`. В suite пишется
  кадр `ui_5b2_7_mid_close_0p5.png` для контрольного листа.

## 3. Инспекция и метрики

### 3.1. Шлейф при закрытии

| Шаг `progress` | `prev_top`, px | `top`, px | Dirty-регионы | `max_abs_diff` | `mean_abs_diff` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.85 | 360.00 | 381.87 | 1 (`0,0,960,720`) | 0.0 | 0.0 |
| 0.65 | 381.87 | 461.43 | 1 (`0,0,960,720`) | 0.0 | 0.0 |
| 0.45 | 461.43 | 566.91 | 1 (`0,0,960,720`) | 0.0 | 0.0 |
| 0.25 | 566.91 | 663.75 | 1 (`0,0,960,720`) | 0.0 | 0.0 |
| 0.00 | 663.75 | 720.00 | 1 (`0,0,960,720`) | 0.0 | 0.0 |

Финальное состояние: `final_progress=0.0`, `final_is_animating=false`, `final_is_visible=false`,
`final_timer_stopped_and_hidden=true`.

### 3.2. Полный низ до `y=720` и шеврон

- Все 5 вкладок: `bottom_row (y=719) max_lum=17.0`, вне хэндла `max_lum=17.0`,
  `bottom_vs_idle_mad=15.665`, зона родной трапеции вне compact-хэндла `max_lum=17.0` — родная
  гравировка полностью скрыта, корпус доходит до последней строки окна.
- Шеврон `∨`: `top_row=698`, `bottom_row=705`, два верхних сегмента `[472..473]`, `[486..487]`
  (разрыв `13 px`), нижний апекс `[479..480]` (центр `479.5`), габарит `16×8 px`.
- Боковые линии: `left_inner_max=71`, `left_outer_max=28`; `right_inner_max=72`,
  `right_outer_max=29`; симметрия `<= 8`.
- `collapse_chevron_selftest`: `collapse_hit_rect=[380,684,200,36]`, `hover_detected=true`,
  `tooltip="Close Advanced Panel"`, клики по центру `(480,702)` и краю `(386,688)` закрывают шторку.

### 3.3. Анти-клиппинг заголовков

- `CHROMA ASTROLABE` (tab4): `title_rect [646,410,240,18]`, чистая полоса `y=400..409`
  `max_lum=24.0`, глифы `y=415..422` (непрерывны, высота `8 px`, `inside_title_rect=true`),
  строка над глифами `max_lum=23.0`, под глифами `53.0`, зазор от линии вкладок `y=398` — `17 px`.
- `MIDI CC LEARN MAP` (tab5): `title_rect [650,410,232,18]`, те же `max_lum 24.0`, глифы
  `y=415..422` (высота `8 px`, совпадение с Astrolabe `0 px`), зазор от `y=398` — `17 px`.
- Зазоры вниз: до кольца компаса `22.0 px` (`R=80`, центр `y=530`), до шапки MIDI `18.0 px` по
  layout (`header_rect y=446`) и `28 px` между глифами (`header_glyph_rows 451..456`).
- `astro_cache_rect [598,406,336,278]` (`y=406 = titleRect.y - 4`), `panel_geometry_selftest OK`.

### 3.4. Производительность, покой, DSP и Windows-деплой

- HiDPI `1.5×` (`1440×1080`): `adv_knob_drag_ms` mean `0.153 ms`, p95 `0.163 ms`, dirty `0.02383`;
  `astrolabe_tick_ms` mean `0.377 ms`, p95 `0.407 ms`, dirty `0.13872`; `drawer_slide_step_ms` mean
  `0.053 ms`, p95 `0.091 ms`, `timed_steps=10`, `snapshot_builds=1`.
- В покое: `idle_repaint_count_drawer_tab4=0`, `timer_running_after_audit_drawer_tab4=false`;
  без шторки также `0`. `src/ui`: `low=0`, `medium=0`, `beginTransparencyLayer=0`, `high=9`.
- DSP: `dsp_rt_alloc_zero` `0` alloc/`0` non-finite; `dsp_null_test_bitexact` `0.0`;
  `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` 25/25 (`RTF 0.014164 @48k / 0.026228 @96k`);
  `dsp_knob_sweep_no_spike` `RTF 0.014684`, `max_block_us 318.36`, `0` NaN/Inf/alloc;
  `midi_cc_router_rt_safe_and_persist` OK, `0` аллокаций в `processBlock`.
- Windows x64 `v0.6.3`: `Vespera.vst3` `9 937 898 B`, MD5 `f58624c02485394a0a331ec07ddaad5c`;
  Standalone `11 141 720 B`; `17` системных DLL (`0` MinGW), 3 экспорта (`ExitDll`,
  `GetPluginFactory`, `InitDll`), без debug/symtab, splash off, `0` modal loops; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — source/dest MD5 совпадают, per-user дубля нет.
- Контрольный лист `ui_5b2_7_fix_review.png` (`1920×2880`, `1 441 092 B`, 8 панелей): Tab IV, Tab V,
  кадр середины закрытия `progress=0.5`, 3× зумы заголовков `CHROMA ASTROLABE` и
  `MIDI CC LEARN MAP`, 3× зум шеврона, 2× зум полного низа до `y=720`, 2× зум сохранённого
  отцентрованного Choice/Astrolabe.
- Регрессии: `validate_iter_5b1.py` — 20/20 PASS, `validate_iter_4b.py` — 19/19 PASS,
  `validate_iter_5a.py` — 11/11 PASS; исторические `iter_4b/plots/validation_iter_4b.json` и
  `iter_5a/plots/validation_iter_5a.json` восстановлены после прогонов.

## 4. Проблемы, аномалии и Edge Cases

- **Ghosting на Windows GDI.** Причина — при движении шторки вниз обновлялся только новый видимый
  прямоугольник `[0,newTop,W,H]`, а освободившаяся полоса и вуаль `SpotlightOverlay` выше `newTop`
  не инвалидировались на родителе. В `5B2.7` `PluginEditor` инвалидирует всё окно на каждом шаге
  slide и на финальном кадре; стоимость на 10 шагов `170 ms` минимальна (`~3–6 ms`/кадр), зато
  любой остаточный след исключён. Тест эмулирует Windows GDI постоянным буфером и перерисовкой
  только реально запрошенных dirty-регионов.
- **Совместимость `paintNativeTongueAccent`.** Функция и `tongueHover_` удалены вместе с нижним
  срезом; `mouseDown`/`mouseMove`/`getTooltip` переведены на `collapseHover_` и
  `collapseHitRectForTest()`. `advancedBBox` по-прежнему присутствует в layout как запечённая
  геометрия нижней полосы главной консоли, но шторка больше не использует его как срез.
- **Клиппинг заголовка Astrolabe.** `ChromaAstrolabe::staticCache_` ранее начинался на `y=410`
  (равно `rightPanelRect.y`), а `title_rect` был `y=400..420`, поэтому верх/низ букв обрезались
  краем кэша. Теперь кэш стартует с `y=406` с фоном-градиентом корпуса (без тёмной полосы), а
  `drawPanelTitle` рисует заголовок поверх панели; у MIDI-панели нет собственного кэша, его clip и
  repaint также расширены на `title_rect.expanded(4)`, чтобы исключить ранний выход по клипу.
- **Асимметрия/ширина шеврона.** Шеврон `14×6 px` при `strokeWidth 1.6` растеризуется в `16×8 px`
  (`x=472..487`, `y=698..705`): 2 верхних сегмента и 1 нижний апекс, симметрия `479.5` при центре
  `480`. Боковые линии затухают от `60 px` к краям (`71→28` слева, `72→29` справа).
- **Пустые/частичные dirty-регионы.** `runSlideCloseGhostingTest` помечает `any_empty_dirty` и
  `any_missing_rect`, если редактор не запросил ни одного региона; оба флага `false`.
- **Версии старых валидаторов.** Версии `0.6.2` обновлены на `0.6.3` в
  `validate_iter_4b/5a/5b1/5b1_5/5b1_6/5b2/5b2_5/5b2_6`; исторические отчёты/JSON не изменялись,
  кроме восстановленных после регрессий файлов `iter_4b` и `iter_5a`.
- **Windows UAC.** `deploy_vst3.sh --system` выполнил системный деплой; source/dest MD5
  `f58624c02485394a0a331ec07ddaad5c` совпал, per-user дубль отсутствует.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.6.3`, 7 разделов, 232 строки (`<=250`), без
  истории/планов/кода; отражены полный низ `y=720`, шеврон, отказ от среза `y=684`, расширение
  `staticCache_` до `y=406`, новые `title_rect`/`right_panel`, 28/28 гейтов и Windows MD5.
- **`TODO.md`:** верхний блок обновлён на `5B2.7` (`v0.6.3`, `28/28`); открытой остаётся только
  Итерация `6`.
- **`CHANGELOG.md`:** добавлена запись Итерации `5B2.7` в `[Unreleased]`.
- **Границы:** `src/dsp/`, `src/processor/midi_cc_router.*`, 48 APVTS ID, главная консоль/педаль,
  `AboutOverlay` (кроме версии), луч вкладки, Choice-слайдеры, стрелки и click-outside close не
  менялись; `user/` не изменялся; vision и субагенты не использовались; `git push/tag/release` не
  выполнялись.
- **Вопросы к Архитектору (перед Итерацией 6):**
  1. Подтвердить состав медиа-витрины (демо-аудио, коллажи, README-скриншоты) и финальный список
     артефактов `v1.0.0` (`Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`).
  2. Подтвердить, что `MIDI_CC_MAP` по-прежнему хранится только в состоянии инстанса и не входит в
     factory-пресеты.
  3. Подтвердить, что кнопка сворачивания `── ∨ ──` в зоне `x=380..580, y=684..720` и полное
     перекрытие нижней полосы шторкой до `y=720` — финальное поведение (родная трапеция `ADVANCED`
     остаётся видимой только при закрытой шторке).

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                 |    6 ++  — запись Итерации 5B2.7: 3 фикса `ADVANCED`, v0.6.3
 CMakeLists.txt                                               |    2 +-  — версия проекта `0.6.3`
 TODO.md                                                      |    7 +-  — верхний блок обновлён на 5B2.7 (`v0.6.3`, 28/28); открыта только Итерация 6
 assets/advanced_layout.json                                  |   56 +++++-----  — `right_panel [598,420,336,264]`, новые `title_rect`/Astrolabe/MIDI-геометрия, clean-about `v0.6.3`
 assets/layout.json                                           |    4 +-  — синхронизирован clean-about (`v0.6.3`); главная консоль не менялась
 docs/SPEC.md                                                 |  200 +++++++++++++++++++-----------------  — As-Is `v0.6.3`: 7 разделов, 232 строки; полный низ `y=720`, шеврон, заголовки, 28/28, Windows MD5
 docs/iterations/iter_5b2_7/iter_5b2_7_report.md              |  551 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт 5B2.7: 5 секций, 28 гейтов, stdout, slide/title JSON, MD5, diffstat с пояснениями
 docs/iterations/iter_5b2_7/plots/perf_5b2_7_raw.json         |  145 ++++++++++++++++++++++++++  — сырой JSON `--perf-bench` 5B2.7 (`hidpi_150`, `advanced_hidpi_150`)
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_about_960x720.png  |  Bin 0 -> 394763 bytes  — snapshot `AboutOverlay` v0.6.3
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_active_960x720.png |  Bin 0 -> 829097 bytes  — snapshot активного состояния главной консоли v0.6.3
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_fix_review.png     |  Bin 0 -> 1441092 bytes  — контрольный лист 8 панелей: Tab IV/V, mid-close 0.5, 3× зумы заголовков/шеврона, 2× низ `y=720` (`1920×2880`)
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_idle_960x720.png   |  Bin 0 -> 824552 bytes  — snapshot покоя главной консоли v0.6.3
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_mid_close_0p5.png  |  Bin 0 -> 730240 bytes  — кадр середины закрытия `progress=0.5` без шлейфа
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_scale_150.png      |  Bin 0 -> 1595342 bytes  — snapshot масштаба UI 150% (`1440×1080`)
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_scale_85.png       |  Bin 0 -> 629514 bytes  — snapshot масштаба UI 85% (`816×612`)
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_snapshot.json      |    1 +  — JSON snapshot suite v0.6.3: 5 вкладок, about, self-tests (включая chevron, geometry, slide-ghosting), idle
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_tab1_960x720.png   |  Bin 0 -> 472729 bytes  — snapshot вкладки I: полный низ до `y=720`, шеврон, без родной трапеции
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_tab2_960x720.png   |  Bin 0 -> 471416 bytes  — snapshot вкладки II: Choice и полный низ до `y=720`
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_tab3_960x720.png   |  Bin 0 -> 475569 bytes  — snapshot вкладки III: AETHER и полный низ до `y=720`
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_tab4_960x720.png   |  Bin 0 -> 512986 bytes  — snapshot вкладки IV: необрезанный `CHROMA ASTROLABE`, сдвинутый Astrolabe, полный низ
 docs/iterations/iter_5b2_7/plots/ui_5b2_7_tab5_960x720.png   |  Bin 0 -> 466667 bytes  — snapshot вкладки V: необрезанный `MIDI CC LEARN MAP`, шапка `y=446`, кнопки `y=644`
 docs/iterations/iter_5b2_7/plots/validation_iter_5b2_7.json  |  964 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора 5B2.7: 28 PASS / 0 FAIL
 src/cli/vespera_ui_snapshot.cpp                              |  226 +++++++++++++++++++++++++++++++++++++++-  — версия v0.6.3; `--slide-close-ghosting-test`; self-tests geometry/chevron/slide-ghosting; `mid_close_0p5.png`
 src/processor/plugin_editor.cpp                              |   12 +++  — `onSlideState`: полный `repaint()` редактора на шаге/финале slide, запись `lastSlideDirtyRects_`, `slideSessionActive_`
 src/processor/plugin_editor.h                                |    8 ++  — `lastSlideDirtyRects_`, `slideSessionActive_`, test-аксессоры slide dirty
 src/scripts/calibrate_ui_5a.py                               |   46 ++++-----  — версия 0.6.3; новая геометрия right panel/Astrolabe/MIDI в `advanced_layout.json`
 src/scripts/validate_iter_4b.py                              |    4 +-  — version gate под `0.6.3`
 src/scripts/validate_iter_5a.py                              |    2 +-  — clean-about version под `0.6.3`
 src/scripts/validate_iter_5b1.py                             |    4 +-  — version gate под `0.6.3`
 src/scripts/validate_iter_5b1_5.py                           |    6 +-  — version references под `0.6.3`
 src/scripts/validate_iter_5b1_6.py                           |   16 +--  — version references под `0.6.3`
 src/scripts/validate_iter_5b2.py                             |   18 ++--  — version references под `0.6.3`
 src/scripts/validate_iter_5b2_5.py                           |   22 ++--  — version references под `0.6.3`
 src/scripts/validate_iter_5b2_6.py                           |   22 ++--  — version references под `0.6.3`
 src/scripts/validate_iter_5b2_7.py                           | 1302 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый валидатор 5B2.7: 28 гейтов (slide ghosting, низ `y=720` + шеврон, заголовки, сохранённые 5B2.6/perf/DSP/deploy, контрольный лист)
 src/ui/advanced_drawer.cpp                                   |  167 +++++++++++++++++++-----------  — полный корпус `y=360..720`, `drawCollapseButton` (`── ∨ ──`, hover-свечение), удаление `paintNativeTongueAccent`; `cacheCanvasRect` до `y=406` и градиент фона кэша; расширение clip/repaint MIDI; `prevSlideTopPx_`
 src/ui/advanced_drawer.h                                     |   13 ++-  — `cacheCanvasRectForTest`, `collapseHitRectForTest`, `chevronBoundsForTest`, `prevSlideTopPxForTest`; `drawCollapseButton`/`collapseHover_` вместо `tongueHover_`
 src/ui/ui_layout.h                                           |    2 +-  — fallback `rightPanelRect {598,420,336,264}`
 38 files changed, 3542 insertions(+), 264 deletions(-)
```
