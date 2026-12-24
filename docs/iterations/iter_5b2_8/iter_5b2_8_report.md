# Отчёт Итерации 5B2.8 — Заголовки над цельными рамками и ромбовидное свечение шеврона (`v0.6.4`)

## 1. Executive Summary

Итерация `5B2.8` выполнена в Фазе B: закрыты ровно 2 пункта живого осмотра `v0.6.3` в Ableton Live.

1. **Заголовки вынесены строго над цельными рамками без чёрной заплатки.** Из `drawPanelTitle`
   удалены тёмный `fillRect`-патч и разрыв верхней линии; обе правые панели получили цельную
   двойную латунную рамку `right_panel [598,432,336,252]` (`y=432..684`), а `CHROMA ASTROLABE` и
   `MIDI CC LEARN MAP` размещены снаружи на чистом фоне шторки `title_rect [598,408,336,16]`
   (центр `x=766`). `ChromaAstrolabe::cacheCanvasRect()` и clip/repaint `MidiCcMapPanel` покрывают
   зону `y=404..686`. Внутренности сдвинуты: Astrolabe — стекло `[614,442,304,186]`, центр
   `(766,535)`, `R=78/61`, ноты `R=69.5`, medallion `8.5`, hub `28`, телеметрия `y=636..676`;
   MIDI — `header_rect [610,444,314,16]` (`12 px` от верха рамки), разделитель `462`, строки с
   `464`, hint `[610,616,314,16]`, кнопки `Clear Selected / Clear All` на `y=640..666` (`18 px` до
   низа рамки).
2. **Грубый обрезанный овал заменён филигранным ромбовидным рассеянием.** При hover шеврона `── ∨ ──`
   без `beginTransparencyLayer` рисуются: горизонтальный световой шлейф `rx=115, ry=8`
   (`#F6D594`, `alpha 0.24→0.11→0.03→0`), центральный мягкий ореол `rx=26, ry=13`
   (`alpha 0.20→0.07→0.015→0`), латунные линии, разгорающиеся шампанским `#F6D594` (`0.78`) к
   центру и гаснущие в `0.0` на `±125 px`, и bloom шеврона (`3.4 px`, `#F6CE7E`, `alpha 0.20`) под
   чётким шампанским шевроном (`1.65 px`, `#FAE6BA`); в покое сохранён античный латунный вид.
   Dirty-rect расширен до `x=320..640, y=678..720`.

**Итог валидации 5B2.8:** **29 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b2_8.py` → `docs/iterations/iter_5b2_8/plots/validation_iter_5b2_8.json`.

### Таблица гейтов 5B2.8

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 007 855 B` = `2.8685 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b2_8_suite` | **PASS** | `VESPERA v0.6.4`; 5 вкладок; about; hover-снимок шеврона; self-tests; HiDPI I/IV/V |
| `no_dev_jargon_in_tooltips` | **PASS** | `Open/Close Advanced Panel`; `0` dev-жаргона |
| `closed_advanced_button_soft_glow` | **PASS** | мягкое радиальное свечение вокруг слова, без полигона |
| `drawer_top_flat_no_dark_band` | **PASS** | `row360 min=151,max=152`; вуаль `0.750–0.758` |
| `slide_close_no_ghosting_exact` | **PASS** | 5 шагов `0.85..0.0`: `max_abs_diff=0.0`, `mean_abs_diff=0.0` |
| `drawer_full_bottom_720_and_chevron` | **PASS** | низ `y=720` `max_lum=17`; шеврон `16×8 px`, `2` верхних сегмента + апекс |
| `chevron_hover_diamond_soft_falloff` | **PASS** | bbox `243×18 px` (`13.5× > 2.5×`), edges `0.0`, вне dirty-rect `0.0`, монотонный спад крыльев |
| `choice_composite_centered_and_scaled` | **PASS** | 6/6 Choice `13.2/23/12/9.5`, `max_centroid_offset=0.0` |
| `midi_channel_arrows_direction_ok` | **PASS** | `◀` влево, `▶` вправо (вершины + пиксели) |
| `panel_titles_outside_above_intact_frame` | **PASS** | глифы `y=412..419` (`8 px`, diff `0`), зазор сверху `14 px`, снизу `12 px`; рамка `y=432 min=max=133`, `0` тёмных колонок; без патча |
| `tab_spotlight_glow_upward` | **PASS** | `+7.30 / +69.11` (`9.5×`), бок `+2.63/+23.66` |
| `click_outside_empty_closes_drawer` | **PASS** | `(480,340)` закрывает; `WARMTH` оставляет открытой |
| `knob_geometry_and_astrolabe_preserved` | **PASS** | `d=50`, зазоры `7/9 px`; Astrolabe `33.0/23.0 px`, live MAD `2.5992` |
| `midi_cc_router_rt_safe_and_persist` | **PASS** | ОК, `0` аллокаций в `processBlock` |
| `about_overlay_clean_no_duplicate` | **PASS** | clean `v0.6.4`, MAD `29.33` |
| `advanced_hidpi_150_perf_smooth` | **PASS** | drag `0.151 ms`/dirty `0.02383`, astrolabe `0.387 ms`, slide `0.056 ms`, `p95 0.107`, steps 10, snapshot 1 |
| `gui_idle_timer_stops_with_drawer_open` | **PASS** | `idle_repaint_count_drawer_tab4=0`, `timer_running=false` |
| `no_low_resampling_zero_layers` | **PASS** | `0/0/0`, highResampling `9` |
| `control_sheets_built` | **PASS** | `ui_5b2_8_final_polish_review.png` `1920×1440`, `91 010 B`, 4 панели 3× |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF 0.013101 @48k / 0.024551 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF 0.014115`, `max_block_us=269.87`, `0` NaN/Inf/alloc |
| `windows_vst3_v064_build_deploy` | **PASS** | `Vespera.vst3` `9 939 434 B`, MD5 `59046a4d8c9001bcd3319faae77215ef`; Standalone `11 143 256 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b2_8.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3007855, "budget_bytes": 6291456, "total_mib": 2.8685, "file_count": 27}
[gate] ui_snapshots_5b2_8_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.6.4 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 472729, "mean": 32.375, "std": 25.518}, "tab2": {"size": [960, 720], "bytes": 471416, "mean": 32.235, "std": 25.543}, "tab3": {"size
[gate] no_dev_jargon_in_tooltips: PASS {"issues": [], "tooltip_selftest": {"ok": true, "closed_tooltip": "Open Advanced Panel", "open_tooltip": "Close Advanced Panel", "dev_jargon_count": 0}, "ui_string_literal_dev_jargon_hits": [], "legacy_tooltip_removed": true}
[gate] closed_advanced_button_soft_glow: PASS {"issues": [], "angular_polygon_removed": true, "soft_radial_glow_around_word": true, "glow_centre": [480.5, 700.5]}
[gate] drawer_top_flat_no_dark_band: PASS {"issues": [], "top_row_360": {"tab1": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab2": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab3": {"row360_min": 151.0, "row360_max": 152.0, "row360_span": 1.0}, "tab4": {"row360_min": 151.0, "ro
[gate] slide_close_no_ghosting_exact: PASS {"issues": [], "steps": [{"target": 0.85, "progress": 0.85, "prev_top_px": 360.0, "top_px": 381.87, "dirty_rects": 1, "max_abs_diff": 0.0, "mean_abs_diff": 0.0, "ok": true}, {"target": 0.65, "progress": 0.65, "prev_top_px": 381.87, "top_px": 461.43, "dirty_rects": 1, "max_abs_dif
[gate] drawer_full_bottom_720_and_chevron: PASS {"issues": [], "per_tab": {"tab1": {"bottom_row_max_lum": 17.0, "bottom_outside_chevron_max_lum": 17.0, "bottom_vs_idle_mad": 15.665, "native_trapezoid_zone_outside_handle_max_lum": 17.0, "ok": true}, "tab2": {"bottom_row_max_lum": 17.0, "bottom_outside_chevron_max_lum": 17.0, "b
[gate] chevron_hover_diamond_soft_falloff: PASS {"issues": [], "delta_bbox_gt3": [359, 693, 601, 710], "width_delta_gt3": 243, "height_delta_gt3": 18, "aspect_ratio": 13.5, "max_positive_delta_lum": 88.04, "min_delta_lum": -0.787, "outside_dirty_max_abs_lum": 0.0, "outside_dirty_max_abs_rgb": 0.0, "edge_max_delta": 0.0, "edge_
[gate] choice_composite_centered_and_scaled: PASS {"issues": [], "small_choice_count": 6, "max_centroid_offset_px": 0.0, "per_choice": {"ADV_STR_MODE": {"display_name": "Harp Mode", "center_x": 132.0, "max_label_w": 34.14, "gap": 10.0, "groove_w": 12.0, "total_w": 56.14, "block_left": 103.93, "centroid_offset_px": 0.0, "font_px"
[gate] midi_channel_arrows_direction_ok: PASS {"issues": [], "left_vertices": [[427.2000122070312, 610.0], [434.7999877929688, 604.4000244140625], [434.7999877929688, 615.5999755859375]], "right_vertices": [[528.7999877929688, 610.0], [521.2000122070312, 604.4000244140625], [521.2000122070312, 615.5999755859375]], "left_apex
[gate] panel_titles_outside_above_intact_frame: PASS {"issues": [], "titles": {"CHROMA ASTROLABE": {"tab": "tab4", "title_rect": [598.0, 408.0, 336.0, 16.0], "glyph_top_row": 412, "glyph_bottom_row": 419, "glyph_height_px": 8, "rows_contiguous": true, "gap_from_tab_line_y398_px": 14, "gap_below_glyph_to_frame_y432_px": 12, "gap_max
[gate] tab_spotlight_glow_upward: PASS {"issues": [], "per_tab": {"tab1": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta": 2.63, "bottom_side60_delta": 23.66, "upward_ratio_bottom_over_top": 9.5, "ok": true}, "tab2": {"top_center_delta": 7.3, "bottom_center_delta": 69.11, "top_side60_delta":
[gate] click_outside_empty_closes_drawer: PASS {"issues": [], "selftest": {"ok": true, "empty_click_target_is_topbar": true, "empty_click_target": "topBar", "empty_click_closes_drawer": true, "warmth_click_target_is_pedal": true, "warmth_click_target": "pedalControls", "warmth_click_keeps_drawer_open": true, "empty_point": [4
[gate] knob_geometry_and_astrolabe_preserved: PASS {"issues": [], "float_count": 29, "knob_diameter_min_max": [50.0, 50.0], "label_to_arc_gap_min_px": 7.0, "value_to_arc_gap_min_px": 9.0, "overlap_pairs": [], "out_of_bounds": [], "astrolabe_title_to_medallion_gap_px": 33.0, "astrolabe_ring_to_telemetry_gap_px": 23.0, "astrolabe_l
[gate] midi_cc_router_rt_safe_and_persist: PASS {"issues": [], "selftest": {"ok": true, "wrong_channel_ignored": true, "wrong_channel_value_db": 0.0, "right_channel_applied": true, "right_channel_value_db": 12.0, "omni_applied": true, "omni_value_db": 0.09448814392089844, "learn_before": 14, "learn_captured_cc55_to_hammer": tr
[gate] about_overlay_clean_no_duplicate: PASS {"issues": [], "footer": "v0.6.4  ·  GNU GPLv3  ·  C++20 / JUCE 7 / SSE2", "about_vs_idle_mad_0_255": 29.33}
[gate] advanced_hidpi_150_perf_smooth: PASS {"issues": [], "dpi_scale": 1.5, "physical_window": [1440, 1080], "adv_knob_drag_ms": {"mean_ms": 0.1509261333333333, "p95_ms": 0.167933, "dirty_area_ratio": 0.0238310185185185}, "astrolabe_tick_ms": {"mean_ms": 0.3874933333333334, "p95_ms": 0.422125, "dirty_area_ratio": 0.143993
[gate] gui_idle_timer_stops_with_drawer_open: PASS {"idle_timer_stops_drawer_tab4": true, "idle_repaint_count_drawer_tab4": 0, "timer_running_after_audit_drawer_tab4": false, "idle_repaint_count_closed": 0}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "lowResamplingQuality_all_ui": 0, "mediumResamplingQuality_all_ui": 0, "beginTransparencyLayer_all_ui": 0, "highResamplingQuality_all_ui": 9}
[gate] control_sheets_built: PASS {"path": "docs/iterations/iter_5b2_8/plots/ui_5b2_8_final_polish_review.png", "size": [1920, 1440], "bytes": 91010, "std": 17.957, "panel_count": 4}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0131014236, "rtf_96k": 0.02455099, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002654621, "strings_stage_rtf_48k": 0.0
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0141151403, "max_block_us": 269.867, "p95_block_us": 185.9, "non_finite": 0, "allocations": 0, "pass": true}
[gate] windows_vst3_v064_build_deploy: PASS {"version_0p6_4": true, "vst3_bytes": 9939434, "vst3_md5": "59046a4d8c9001bcd3319faae77215ef", "standalone_bytes": 11143256, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "splas
{
  "out": "docs/iterations/iter_5b2_8/plots/validation_iter_5b2_8.json",
  "summary": {
    "passed": 29,
    "failed": 0,
    "total": 29,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b2_8_suite": "PASS",
    "no_dev_jargon_in_tooltips": "PASS",
    "closed_advanced_button_soft_glow": "PASS",
    "drawer_top_flat_no_dark_band": "PASS",
    "slide_close_no_ghosting_exact": "PASS",
    "drawer_full_bottom_720_and_chevron": "PASS",
    "chevron_hover_diamond_soft_falloff": "PASS",
    "choice_composite_centered_and_scaled": "PASS",
    "midi_channel_arrows_direction_ok": "PASS",
    "panel_titles_outside_above_intact_frame": "PASS",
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
    "windows_vst3_v064_build_deploy": "PASS"
  }
}
```

**Пиксельные проверки заголовков:**

```json
{
  "issues": [],
  "titles": {
    "CHROMA ASTROLABE": {
      "tab": "tab4",
      "title_rect": [
        598.0,
        408.0,
        336.0,
        16.0
      ],
      "glyph_top_row": 412,
      "glyph_bottom_row": 419,
      "glyph_height_px": 8,
      "rows_contiguous": true,
      "gap_from_tab_line_y398_px": 14,
      "gap_below_glyph_to_frame_y432_px": 12,
      "gap_max_lum": 49.0,
      "gap_min_lum": 23.0,
      "row_above_glyph_max_lum": 23.0,
      "frame_top_line_y432_min_lum": 133.0,
      "frame_top_line_y432_max_lum": 133.0,
      "frame_top_dark_columns_y430_434": 0,
      "frame_top_continuous": true,
      "ok": true
    },
    "MIDI CC LEARN MAP": {
      "tab": "tab5",
      "title_rect": [
        598.0,
        408.0,
        336.0,
        16.0
      ],
      "glyph_top_row": 412,
      "glyph_bottom_row": 419,
      "glyph_height_px": 8,
      "rows_contiguous": true,
      "gap_from_tab_line_y398_px": 14,
      "gap_below_glyph_to_frame_y432_px": 12,
      "gap_max_lum": 49.0,
      "gap_min_lum": 18.0,
      "row_above_glyph_max_lum": 23.0,
      "frame_top_line_y432_min_lum": 133.0,
      "frame_top_line_y432_max_lum": 133.0,
      "frame_top_dark_columns_y430_434": 0,
      "frame_top_continuous": true,
      "ok": true
    }
  },
  "heights_equal_within_1px": true,
  "astro_glass_ring_gaps_px": [
    15.0,
    15.0
  ],
  "astro_cache_rect": [
    594.0,
    404.0,
    344.0,
    282.0
  ],
  "midi_header_rect": [
    610.0,
    444.0,
    314.0,
    16.0
  ],
  "midi_hint_rect": [
    610.0,
    616.0,
    314.0,
    16.0
  ],
  "midi_clear_buttons": [
    [
      610.0,
      640.0,
      150.0,
      26.0
    ],
    [
      774.0,
      640.0,
      150.0,
      26.0
    ]
  ],
  "no_dark_patch_no_broken_top_line": true,
  "geometry_selftest": {
    "ok": true,
    "right_panel_rect": [
      598.0,
      432.0,
      336.0,
      252.0
    ],
    "astro_title_rect": [
      598.0,
      408.0,
      336.0,
      16.0
    ],
    "midi_title_rect": [
      598.0,
      408.0,
      336.0,
      16.0
    ],
    "astro_cache_rect": [
      594.0,
      404.0,
      344.0,
      282.0
    ],
    "astro_glass_rect": [
      614.0,
      442.0,
      304.0,
      186.0
    ],
    "title_to_compass_ring_gap_px": 33.0,
    "ring_top_to_glass_gap_px": 15.0,
    "ring_bottom_to_glass_gap_px": 15.0,
    "title_to_midi_header_gap_px": 20.0,
    "midi_header_top_margin_px": 12.0,
    "midi_buttons_bottom_margin_px": 18.0,
    "midi_header_rect": [
      610.0,
      444.0,
      314.0,
      16.0
    ],
    "midi_clear_selected_rect": [
      610.0,
      640.0,
      150.0,
      26.0
    ],
    "midi_clear_all_rect": [
      774.0,
      640.0,
      150.0,
      26.0
    ]
  }
}
```

**Пиксельные проверки ромбовидного свечения шеврона:**

```json
{
  "issues": [],
  "delta_bbox_gt3": [
    359,
    693,
    601,
    710
  ],
  "width_delta_gt3": 243,
  "height_delta_gt3": 18,
  "aspect_ratio": 13.5,
  "max_positive_delta_lum": 88.04,
  "min_delta_lum": -0.787,
  "outside_dirty_max_abs_lum": 0.0,
  "outside_dirty_max_abs_rgb": 0.0,
  "edge_max_delta": 0.0,
  "edge_deltas": {
    "left": 0.0,
    "right": 0.0,
    "top": 0.0,
    "bottom": 0.0
  },
  "horizontal_bins_20px_max_delta": [
    0.0,
    3.14,
    26.7,
    52.69,
    77.75,
    80.75,
    78.17,
    88.04,
    87.61,
    78.75,
    80.96,
    79.39,
    52.97,
    27.7,
    4.07,
    0.0
  ],
  "left_falloff_monotonic": true,
  "right_falloff_monotonic": true,
  "glow_dirty_rect": [
    320.0,
    678.0,
    320.0,
    42.0
  ],
  "layers": "horizontal trail rx115 ry8 + central halo rx26 ry13 + chevron bloom 3.4/1.65"
}
```

## 2. Архитектурные и технические решения

- **Цельные рамки и заголовки снаружи.** В `drawPanelTitle` удалён `fillRect`-патч (`0xFF17130F`),
  который перекрывал верхнюю линию рамки; функция теперь только рисует `drawTrackedText` в
  `titleRect` без разрыва контура. `right_panel` в `advanced_layout.json`/`calibrate_ui_5a.py` —
  `[598,432,336,252]`; оба `title_rect` — `[598,408,336,16]`, центрированы в панели `x=766`.
- **Кэш и clip.** `ChromaAstrolabe::cacheCanvasRect()` = `rightPanelRect ∪ titleRect.expanded(4)` ∪
  зона `y=404..686` → `[594,404,344,282]`; фон static cache — тот же градиент корпуса шторки.
  `MidiCcMapPanel::repaintPanel`/`paint` расширяют область так же (`y=404..686`).
- **Окна под новым верхом.** Astrolabe: `glass_rect [614,442,304,186]`, `compass_center [766,535]`,
  `compass_radius 78`, `compass_inner_radius 61`, `note_ring_radius 69.5`, `note_medallion_radius 8.5`,
  `hub_radius 28`; телеметрия `y=636..676`. MIDI: `table_rect [610,444,314,168]`,
  `header_rect [610,444,314,16]`, разделитель `header.bottom+2=462`, строки `header.bottom+4=464`
  (в `paint` и `mouseDown`), `hint_rect [610,616,314,16]`, кнопки `y=640..666`.
- **Ромбовидное свечение шеврона.** В `drawCollapseButton` удалён старый овал `rx=30`; реализованы
  три градиентных слоя без `beginTransparencyLayer`: горизонтальный шлейф `115×8` (`0.24/0.11/0.03/0`),
  центральный ореол `26×13` (`0.20/0.07/0.015/0`), линии на hover `#F6D594` от `0.78` у центра к
  `0.0` на `±125 px`; bloom `PathStrokeType(3.4f)` `#F6CE7E alpha 0.20` + шеврон `1.65 px` `#FAE6BA`.
  `chevronGlowDirtyRectForTest()` = `[320,678,320,42]`; `mouseMove`/`mouseExit` инвалидируют этот
  прямоугольник.
- **Snapshot hover.** В `vespera_ui_snapshot` добавлен блок Tab IV с той же симулированной
  телеметрией C# minor, что и основной `tab4`, вызовом `mouseMove(480,702)` и записью
  `ui_5b2_8_tab4_chevron_hover_960x720.png`; после снимка `mouseExit` и сброс телеметрии.

## 3. Инспекция и метрики

### 3.1. Заголовки над цельной рамкой

- `CHROMA ASTROLABE` (tab4) и `MIDI CC LEARN MAP` (tab5): `title_rect [598,408,336,16]`,
  глифы `y=412..419` (непрерывны, высота `8 px`, одинаково для обоих, diff `0`); зазор от линии
  вкладок `y=398` — `14 px` (>=10); зазор от низа глифов до верхней линии рамки `y=432` — `12 px`
  (>=6); `gap_min_lum = 23/18`, `gap_max_lum = 49` (антиалиас букв), фон без чёрной заплатки.
- Верхняя линия рамки `y=432` на `x=610..922`: `min=max=133.0`, `frame_top_dark_columns=0` —
  непрерывна по всей ширине, разрыва нет.
- `astro_cache_rect [594,404,344,282]`; стекло Astrolabe `[614,442,304,186]`, зазоры до кольца
  `15.0/15.0 px`; MIDI `header_rect [610,444,314,16]` (`12 px` от верха), кнопки `y=640..666`
  (`18 px` до низа `684`).

### 3.2. Hover-свечение шеврона

- Дельта `hover − idle` (яркость) в dirty-rect `x=320..640, y=678..720`: область `> 3 lum` —
  `x=359..601, y=693..710`, `243×18 px`, вытянутость `13.5×` (`> 2.5×`); `max positive delta = 88.04`,
  `min = −0.79`.
- Края dirty-rect: `left/right/top/bottom max abs delta = 0.0`; вне dirty-rect — `0.0` (и по
  яркости, и по RGB) — свечение полностью растворяется до границы.
- Профиль крыльев (20-px бины, max delta): слева `0.0, 3.14, 26.7, 52.69, 77.75, 80.75`, справа
  `79.39, 52.97, 27.7, 4.07, 0.0` — монотонный спад к краям без обрубленных границ.
- `collapse_chevron_selftest`: `chevron_glow_dirty_rect=[320,678,320,42]`, hover, тултип
  `Close Advanced Panel`, клики по центру/краю закрывают шторку; `0` `beginTransparencyLayer`.

### 3.3. Производительность, покой, DSP, Windows и регрессии

- HiDPI `1.5×` (`1440×1080`): drag `0.151 ms` (`p95 0.168`, dirty `0.02383`), astrolabe `0.387 ms`
  (`p95 0.422`), slide `0.056 ms` (`p95 0.107`, `timed_steps=10`, `snapshot_builds=1`).
- Покой: `idle_repaint_count_drawer_tab4=0`, `timer_running_after_audit_drawer_tab4=false`.
  `src/ui`: `low=0`, `medium=0`, `beginTransparencyLayer=0`, `high=9`.
- DSP: `rt_alloc_zero` `0/0`; `null_test` `0.0`; `multi_sr` 25/25
  (`RTF 0.013101 @48k / 0.024551 @96k`); `knob_sweep` `RTF 0.014115`, `max_block_us=269.87`,
  `0` NaN/Inf/alloc.
- Windows x64 `v0.6.4`: `Vespera.vst3` `9 939 434 B`, MD5 `59046a4d8c9001bcd3319faae77215ef`;
  Standalone `11 143 256 B`; `17` системных DLL (`0` MinGW), 3 экспорта (`ExitDll`,
  `GetPluginFactory`, `InitDll`), без debug/symtab, splash off, `0` modal loops; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — source/dest MD5 совпадают, per-user дубля нет.
- Контрольный зум-лист `ui_5b2_8_final_polish_review.png` (`1920×1440`, `91 010 B`, 4 панели 3×):
  `CHROMA ASTROLABE` над цельной рамкой, `MIDI CC LEARN MAP` над цельной рамкой, шеврон idle и
  шеврон hover с ромбовидным свечением.
- Регрессии: `validate_iter_5b1.py` 20/20 PASS, `validate_iter_4b.py` 19/19 PASS,
  `validate_iter_5a.py` 11/11 PASS; исторические JSON `iter_4b`/`iter_5a` восстановлены.

## 4. Проблемы, аномалии и Edge Cases

- **Чёрная заплатка и разрыв линии.** `drawPanelTitle` рисовал `fillRect` вокруг `pr.getY()-2.5`,
  что ломало верхнюю линию рамки и создавало тёмный прямоугольник под текстом. Патч удалён,
  заголовок перенесён выше рамки; проверка `frame_top_dark_columns_y430_434 == 0` гарантирует
  отсутствие разрыва, а `gap_min_lum >= 18` — отсутствие чёрной заплатки.
- **Hover-снимок и телеметрия.** При первом прогоне hover-снимок tab4 рендерился без C# minor
  телеметрии, из-за чего вне dirty-rect появлялась ложная дельта live-слоя Astrolabe. В блок
  hover-снимка добавлена та же симулированная телеметрия, после чего `outside_dirty_max_abs` стал
  строго `0.0`.
- **Монотонность свечения и центральный bloom.** В 20-px бинах около центра есть локальные
  колебания яркости из-за самого шеврона/линий; монотонность проверяется на крыльях (бины 0..5
  слева и 11..15 справа), где спад к краям строго монотонен (`0.0` на крайних бинах).
- **Совместимость геометрии.** `ChromaAstrolabe::paintLive` и `MidiCcMapPanel` уже читают все
  координаты из `layout_`, поэтому сдвиг геометрии в layout/калибраторе не потребовал дублирования
  констант; обновлены только `header.bottom+2/+4` для разделителя/строк MIDI.
- **Регрессионные валидаторы.** Версии `0.6.3 → 0.6.4` обновлены в старых валидаторах; исторические
  отчёты и закоммиченные `iter_5a/plots` не изменялись.
- **Windows UAC.** `deploy_vst3.sh --system` выполнил системный деплой; MD5
  `59046a4d8c9001bcd3319faae77215ef` совпал, per-user дубль отсутствует.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** строго As-Is `v0.6.4`, 7 разделов, 247 строк (`<=250`); отражены цельные
  рамки `y=432..684`, заголовки снаружи `[598,408,336,16]`, новая геометрия Astrolabe/MIDI,
  ромбовидное свечение шеврона, 29/29 гейтов и Windows MD5.
- **`TODO.md`:** верхний блок обновлён на `5B2.8` (`v0.6.4`, 29/29); открытой остаётся только
  Итерация `6`.
- **`CHANGELOG.md`:** добавлена запись Итерации `5B2.8` в `[Unreleased]`.
- **Границы:** `src/dsp/`, `MidiCcRouter`, 48 APVTS ID, главная консоль/педаль, `AboutOverlay`
  (кроме версии), slide без шлейфа, низ `y=720`, луч вкладки, Choice, стрелки, click-outside и
  `user/` не менялись; vision и субагенты не использовались; `git push/tag/release` не выполнялись.
- **Вопросы к Архитектору (перед Итерацией 6):** подтвердить состав медиа-витрины, список
  артефактов `v1.0.0` (`Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`), хранение
  `MIDI_CC_MAP` только в состоянии инстанса и финальную геометрию/цвета заголовков и hover-свечения.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                             |    6 +  — запись Итерации 5B2.8: заголовки над рамками + ромбовидное свечение, v0.6.4
 CMakeLists.txt                                                           |    2 +-  — версия проекта `0.6.4`
 TODO.md                                                                  |    7 +-  — верхний блок обновлён на 5B2.8 (`v0.6.4`, 29/29); открыта только Итерация 6
 assets/advanced_layout.json                                              |   50 ++++----  — `right_panel [598,432,336,252]`, `title_rect [598,408,336,16]`, новая геометрия Astrolabe/MIDI, clean-about `v0.6.4`
 assets/layout.json                                                       |    4 +-  — синхронизирован clean-about (`v0.6.4`)
 docs/SPEC.md                                                             |  187 +++++++++++++++--------------  — As-Is `v0.6.4`: 7 разделов, 247 строк; цельные рамки, заголовки снаружи, ромбовидное свечение, 29/29, Windows MD5
 docs/iterations/iter_5b2_8/iter_5b2_8_report.md                          |  489 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт 5B2.8: 5 секций, 29 гейтов, stdout, пиксельные JSON заголовков/свечения, MD5, diffstat с пояснениями
 docs/iterations/iter_5b2_8/plots/perf_5b2_8_raw.json                     |  145 +++++++++++++++++++++++  — сырой JSON `--perf-bench` 5B2.8 (`hidpi_150`, `advanced_hidpi_150`)
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_about_960x720.png              |  Bin 0 -> 394721 bytes  — snapshot `AboutOverlay` v0.6.4
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_active_960x720.png             |  Bin 0 -> 829097 bytes  — snapshot активного состояния главной консоли v0.6.4
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_final_polish_review.png        |  Bin 0 -> 91010 bytes  — контрольный зум-лист 4 панели 3×: заголовки над рамками, шеврон idle/hover (`1920×1440`)
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_idle_960x720.png               |  Bin 0 -> 824552 bytes  — snapshot покоя главной консоли v0.6.4
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_mid_close_0p5.png              |  Bin 0 -> 728958 bytes  — кадр середины закрытия `progress=0.5` без шлейфа
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_scale_150.png                  |  Bin 0 -> 1595342 bytes  — snapshot масштаба UI 150% (`1440×1080`)
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_scale_85.png                   |  Bin 0 -> 629514 bytes  — snapshot масштаба UI 85% (`816×612`)
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_snapshot.json                  |    1 +  — JSON snapshot suite v0.6.4: 5 вкладок, about, hover-снимок, self-tests, idle
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab1_960x720.png               |  Bin 0 -> 472729 bytes  — snapshot вкладки I: полный низ `y=720`, шеврон
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab2_960x720.png               |  Bin 0 -> 471416 bytes  — snapshot вкладки II: Choice и полный низ
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab3_960x720.png               |  Bin 0 -> 475569 bytes  — snapshot вкладки III: AETHER и полный низ
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab4_960x720.png               |  Bin 0 -> 512499 bytes  — snapshot вкладки IV: `CHROMA ASTROLABE` над цельной рамкой, сдвинутый Astrolabe
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab4_chevron_hover_960x720.png |  Bin 0 -> 514067 bytes  — hover-состояние вкладки IV: ромбовидное свечение шеврона `── ∨ ──`
 docs/iterations/iter_5b2_8/plots/ui_5b2_8_tab5_960x720.png               |  Bin 0 -> 466537 bytes  — snapshot вкладки V: `MIDI CC LEARN MAP` над цельной рамкой, шапка `y=444`, кнопки `y=640`
 docs/iterations/iter_5b2_8/plots/validation_iter_5b2_8.json              | 1092 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора 5B2.8: 29 PASS / 0 FAIL
 src/cli/vespera_ui_snapshot.cpp                                          |  102 +++++++++++++---  — версия v0.6.4; hover-снимок шеврона с C# minor телеметрией; `panel_geometry_selftest` и `collapse_chevron_selftest` под новую геометрию/glow dirty-rect
 src/scripts/calibrate_ui_5a.py                                           |   44 ++++---  — версия 0.6.4; новая геометрия рамок/заголовков/Astrolabe/MIDI в `advanced_layout.json`; убран mock-патч заголовка
 src/scripts/validate_iter_4b.py                                          |    4 +-  — version gate под `0.6.4`
 src/scripts/validate_iter_5a.py                                          |    2 +-  — clean-about version под `0.6.4`
 src/scripts/validate_iter_5b1.py                                         |    4 +-  — version gate под `0.6.4`
 src/scripts/validate_iter_5b1_5.py                                       |    6 +-  — version references под `0.6.4`
 src/scripts/validate_iter_5b1_6.py                                       |   16 +--  — version references под `0.6.4`
 src/scripts/validate_iter_5b2.py                                         |   18 +--  — version references под `0.6.4`
 src/scripts/validate_iter_5b2_5.py                                       |   22 ++--  — version references под `0.6.4`
 src/scripts/validate_iter_5b2_6.py                                       |   22 ++--  — version references под `0.6.4`
 src/scripts/validate_iter_5b2_7.py                                       |   22 ++--  — version references под `0.6.4`
 src/scripts/validate_iter_5b2_8.py                                       | 1409 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый валидатор 5B2.8: 29 гейтов (заголовки над цельной рамкой, ромбовидное свечение шеврона, сохранённые 5B2.7/perf/DSP/deploy, зум-лист)
 src/ui/advanced_drawer.cpp                                               |  114 ++++++++++++++----  — удалены чёрный патч/разрыв линии в `drawPanelTitle`; `cacheCanvasRect`/clip на `y=404..686`; MIDI `header.bottom+2/+4`; новый `drawCollapseButton` с 3-слойным ромбовидным свечением; `chevronGlowDirtyRectForTest`; hover dirty-rect `[320,678,320,42]`
 src/ui/advanced_drawer.h                                                 |    1 +  — объявление `chevronGlowDirtyRectForTest()`
 src/ui/ui_layout.h                                                       |    2 +-  — fallback `rightPanelRect {598,432,336,252}`
 38 files changed, 3534 insertions(+), 237 deletions(-)
```
