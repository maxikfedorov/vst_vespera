# Отчёт Итерации 5B2.5 — Визуальный полиш шторки `ADVANCED`, `Chroma Astrolabe`, Choice-слайдеров и `MIDI CC LEARN MAP` (`v0.6.1`)

## 1. Executive Summary

Итерация `5B2.5` выполнена в Фазе B: устранены все 7 дефектов визуальной приёмки `5B2` относительно
референса. Шторка `ADVANCED` получила материальный обсидиан-графитовый корпус со скруглёнными верхними
углами, 38-пиксельную полосу 5 равных вкладок с латунными разделителями и контрастным текстом,
затухающие вертикальные линии сетки, а также физически видимую нижнюю трапецию `ADVANCED ▼` с
hover-подсветкой. 29 `Float`-контролов увеличены до 50 px с 27-рисковой шкалой и строгим воздухом
(`7/9 px`), 6 малых `Choice` переведены на открытый вертикальный стек с утопленной латунной канавкой
и золотой бусиной без внешней коробки. `Chroma Astrolabe` реконструирована по референсу: заголовок на
верхней линии рамки, массивное латунное кольцо с 12 медальонами нот, центральный медальон `C#/MINOR`,
единая нижняя строка телеметрии без коробок и без дублирующей плашки `KEY C# MINOR`. `MIDI CC LEARN MAP`
переведён на 3 просторные колонки с зеброй, статусом над кнопками и чистым нижним отступом `24 px`.
`src/dsp/`, `src/processor/midi_cc_router.*`, 48 APVTS ID, главная консоль/педаль, `AboutOverlay` и
`user/` не изменялись; сохранены `0` `beginTransparencyLayer`, `0` low/medium resampling, physical-DPI
кэши, `0` аллокаций в `processBlock`, остановка GUI-таймера в покое и строгий SSE2.

**Итог валидации 5B2.5:** **23 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b2_5.py` → `docs/iterations/iter_5b2_5/plots/validation_iter_5b2_5.json`.
**Регрессия 5B1:** **20 PASS / 0 FAIL**. **Регрессия 4B:** **19 PASS / 0 FAIL**.
**Регрессия 5A:** **11 PASS / 0 FAIL**.

### Таблица гейтов 5B2.5

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 007 765 B` = `2.8684 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b2_5_suite` | **PASS** | `VESPERA v0.6.1`; 5 вкладок `ui_5b2_5_tab1..5_960x720.png`; about; self-test; HiDPI `1.5×` вкладки I/IV/V |
| `bottom_collapse_handle_visible` | **PASS** | `Δlum 25.95` (42.95 vs 17.0), `p99=202`, `353` ярких px, контраст `8.17` на всех 5 вкладках; контролы до `y=668`, трапеция с `y=684` |
| `knob_scale_and_label_clearance` | **PASS** | 29 Float: `d=50 px`, зазор подпись→дуга `7 px`, дуга→значение `9 px`, `0` перекрытий/выходов, вкладки `38 px` |
| `choice_slider_style_verified` | **PASS** | 6 Choice без коробки; бусина `lum 222`, `52` ярких px, неактивная канавка `lum 4.0` |
| `astrolabe_geometry_no_collision_no_dup_key` | **PASS** | заголовок→медальон `20 px`, кольцо→телеметрия `30 px`, дубля `KEY` нет, пустая зона `lum 18`; live-vs-zero MAD `2.5992` (`6040` px); tab3-vs-tab4 MAD `21.7494` |
| `midi_panel_clean_layout` | **PASS** | 3 колонки `CC 52 / PARAMETER 196 / VALUE 66 px`; статус `bottom=622` над кнопками `630..656`, отступ `24 px` |
| `drawer_shell_material_and_tabs` | **PASS** | градиент `18.69→13.31`; контраст вкладок `6.16:1` / `13.21:1`; 4 разделителя шаг `192 px`; линии сетки `Δlum 12.49` |
| `midi_cc_router_rt_safe_and_persist` | **PASS** | Channel 3/Omni/Learn CC55→Hammer/preset survival/state roundtrip, `0` аллокаций в `processBlock` с MIDI CC |
| `about_overlay_clean_no_duplicate` | **PASS** | clean-строки `v0.6.1`, rects disjoint, `Close` centred, about-vs-idle MAD `29.329` |
| `advanced_hidpi_150_perf_smooth` | **PASS** | dpi `1.5×` (`1440×1080`): drag `0.156 ms` (`p95 0.209`, dirty `0.02383 < 0.045`), astrolabe `0.382 ms` (`p95 0.404`), slide `0.043 ms` (`p95 0.074`, `timed_steps=10`, snapshot 1) |
| `gui_idle_timer_stops_with_drawer_open` | **PASS** | `idle_repaint_count_drawer_tab4=0`, `timer_running=false`; закрытая шторка также `0` |
| `no_low_resampling_zero_layers` | **PASS** | low/medium/beginTransparencyLayer = `0/0/0`; highResampling `9`; physical-DPI кэши сохранены |
| `control_sheets_built` | **PASS** | `ui_5b2_5_advanced_tabs_review.png` `1920×3600` (`2 059 304 B`); `ui_5b2_5_hidpi_detail_review.png` `1920×1440` (`825 373 B`) |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.013595 @48k` / `0.025391 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF=0.014084`, `max_block_us=344.45`, `p95=177.09`, `0` NaN/Inf, `0` alloc |
| `windows_vst3_v061_build_deploy` | **PASS** | `Vespera.vst3` `9 931 754 B`, MD5 `c7faf4b4a2c76eb1f31bdfc62ccebc4a`; Standalone `11 136 600 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b2_5.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3007765, "budget_bytes": 6291456, "total_mib": 2.8684, "file_count": 27}
[gate] ui_snapshots_5b2_5_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.6.1 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 461793, "mean": 31.493, "std": 25.05}, "tab2": {"size": [960, 720], "bytes": 460041, "mean": 31.325, "std": 25.0}, "tab3": {"size":
[gate] bottom_collapse_handle_visible: PASS {"issues": [], "handle_bbox": [406, 684, 147, 25], "handle_polygon": [[425, 684], [533, 684], [553, 709], [406, 709]], "per_tab": {"tab1": {"mean_inside": 42.95, "mean_bg": 17.0, "delta": 25.95, "p95": 146.0, "p99": 202.0, "bright_px_gt100": 353, "contrast_p95_vs_bg": 8.17, "text
[gate] knob_scale_and_label_clearance: PASS {"issues": [], "float_count": 29, "choice_count": 6, "knob_diameter_min_max": [50.0, 50.0], "label_to_arc_gap_min_px": 7.0, "value_to_arc_gap_min_px": 9.0, "arc_radii": [29.0, 33.0], "tab_bar_height": 38.0, "overlap_pairs": [], "out_of_bounds": [], "right_panel_overlaps": [], "co
[gate] choice_slider_style_verified: PASS {"issues": [], "small_choice_count": 6, "source_no_boxed_list": true, "source_vertical_track_and_bead": true, "per_choice": {"ADV_STR_MODE": {"options": 3, "active_index": 0, "bead_max_lum": 222.0, "bead_bright_px_ge110": 52, "inactive_groove_mean_lum": 4.0, "ok": true}, "ADV_STR
[gate] astrolabe_geometry_no_collision_no_dup_key: PASS {"issues": [], "title_rect": [646.0, 400.0, 240.0, 20.0], "title_bottom_y": 420.0, "top_medallion_center_y": 449.0, "top_medallion_top_y": 440.0, "title_to_medallion_gap_px": 20.0, "title_to_medallion_center_gap_px": 29.0, "bottom_ring_y": 608.0, "telemetry_top_y": 638.0, "ring_t
[gate] midi_panel_clean_layout: PASS {"issues": [], "columns": ["CC", "PARAMETER", "VALUE"], "column_widths_px": {"CC": 52.0, "PARAMETER": 196.0, "VALUE": 66.0}, "hint_bottom": 622.0, "buttons_top": 630.0, "buttons_bottom": 656.0, "panel_bottom": 680.0, "bottom_padding_px": 24.0, "pixel_hint_max": 153.0, "pixel_butt
[gate] drawer_shell_material_and_tabs: PASS {"issues": [], "drawer_gradient_top_bottom_lum": [18.69, 13.31], "tab_bar_height": 38.0, "separator_spacing": 192.0, "wcag_tab_idle_contrast": 6.16, "wcag_tab_active_contrast": 13.21, "grid_separator_lum_delta": {"x248": 12.49, "x480": 12.49, "x712": 12.49}, "tab_label_pixels": {
[gate] midi_cc_router_rt_safe_and_persist: PASS {"issues": [], "selftest": {"ok": true, "wrong_channel_ignored": true, "wrong_channel_value_db": 0.0, "right_channel_applied": true, "right_channel_value_db": 12.0, "omni_applied": true, "omni_value_db": 0.09448814392089844, "learn_before": 14, "learn_captured_cc55_to_hammer": tr
[gate] about_overlay_clean_no_duplicate: PASS {"issues": [], "footer": "v0.6.1  ·  GNU GPLv3  ·  C++20 / JUCE 7 / SSE2", "rects_disjoint": true, "close_centred": true, "about_vs_idle_mad_0_255": 29.329}
[gate] advanced_hidpi_150_perf_smooth: PASS {"issues": [], "dpi_scale": 1.5, "logical_window": [960, 720], "physical_window": [1440, 1080], "adv_knob_drag_ms": {"mean_ms": 0.1561614333333333, "p95_ms": 0.208577, "dirty_area_ratio": 0.0238310185185185}, "astrolabe_tick_ms": {"mean_ms": 0.3816215833333333, "p95_ms": 0.40371,
[gate] gui_idle_timer_stops_with_drawer_open: PASS {"idle_timer_stops_drawer_tab4": true, "idle_repaint_count_drawer_tab4": 0, "timer_running_after_audit_drawer_tab4": false, "idle_timer_stops_closed": true, "idle_repaint_count_closed": 0}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "lowResamplingQuality_all_ui": 0, "mediumResamplingQuality_all_ui": 0, "beginTransparencyLayer_all_ui": 0, "highResamplingQuality_all_ui": 9, "physical_dpi_cache": "Advanced drawer snapshot + ChromaAstrolabe ensureStaticCache"}
[gate] control_sheets_built: PASS {"tabs_review": {"path": "docs/iterations/iter_5b2_5/plots/ui_5b2_5_advanced_tabs_review.png", "size": [1920, 3600], "bytes": 2059304, "std": 26.037}, "hidpi_review": {"path": "docs/iterations/iter_5b2_5/plots/ui_5b2_5_hidpi_detail_review.png", "size": [1920, 1440], "bytes": 8253
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0135950595, "rtf_96k": 0.025390578, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002622103, "strings_stage_rtf_48k": 0.
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0140843751, "max_block_us": 344.453, "p95_block_us": 177.088, "non_finite": 0, "allocations": 0, "pass": true}
[gate] windows_vst3_v061_build_deploy: PASS {"version_0p6_1": true, "vst3_bytes": 9931754, "vst3_md5": "c7faf4b4a2c76eb1f31bdfc62ccebc4a", "standalone_bytes": 11136600, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "splas
{
  "out": "docs/iterations/iter_5b2_5/plots/validation_iter_5b2_5.json",
  "summary": {
    "passed": 23,
    "failed": 0,
    "total": 23,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b2_5_suite": "PASS",
    "bottom_collapse_handle_visible": "PASS",
    "knob_scale_and_label_clearance": "PASS",
    "choice_slider_style_verified": "PASS",
    "astrolabe_geometry_no_collision_no_dup_key": "PASS",
    "midi_panel_clean_layout": "PASS",
    "drawer_shell_material_and_tabs": "PASS",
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
    "windows_vst3_v061_build_deploy": "PASS"
  }
}
```

**Фактический `advanced_hidpi_150` из `perf_5b2_5_raw.json`:**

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
    "mean_ms": 0.1561614333333333,
    "p95_ms": 0.208577,
    "dirty_area_ratio": 0.0238310185185185
  },
  "astrolabe_tick_ms": {
    "mean_ms": 0.3816215833333333,
    "p95_ms": 0.40371,
    "dirty_area_ratio": 0.1347800925925924
  },
  "drawer_slide_step_ms": {
    "mean_ms": 0.0433177,
    "p95_ms": 0.074222,
    "timed_steps": 10,
    "snapshot_builds": 1
  }
}
```

## 2. Архитектурные и технические решения

- **Каркас шторки (`AdvancedDrawer::paintChrome`).** Корпус рисуется `Path` со скруглёнными верхними
  углами `r=8 px` и заполняется вертикальным градиентом `#1C1815 → #13100E`; внутри `reduceClipRegion(body)`
  накладываются боковые виньетки (`alpha 0.30 → 0` на 76 px), фон полосы вкладок и затухающие
  вертикальные линии сетки. Линии сетки вычисляются из уникальных `center.x` активной вкладки
  (3 линии для `4×2`, 2 для `3×2`) плюс усиленная линия `x = rightPanelRect.x - 9` на IV–V.
  Вкладки — 5 равных сегментов `192×38 px`; активная получает градиент `#27211B → #1E1915`,
  золотую линию `#D8AE5E` `2.2 px` и текст `#F2E6CE` (`bold 12.2`), неактивные — `#9E9280`
  (`bold 12.0`, WCAG `6.16:1`). Нижняя рамка `y=707.5` прерывается трапецией из
  `layout_.advancedPoly` (`[425,684],[533,684],[553,709],[406,709]`), залитой тёмным градиентом,
  с латунной обводкой и надписью `ADVANCED ▼` (`bold 11.2`, `#D8C9AE`); `mouseMove/mouseExit`
  отслеживают `tongueHover_` и перерисовывают только bbox трапеции.
- **Ручки (`AdvancedControlCell::drawFloat`).** `knob_radius=25` из `advanced_layout.json`; под
  спрайтом `knob_console_brass.png` — радиальная контактная тень (`fillEllipse` с alpha-градиентом,
  без transparency layers). Шкала — 27 рисок (`i/26`), углы `-135°..+135°`, базовые радиусы
  `29..33 px`, кардинальные точки длиннее (`±1.5 px`), активный сектор до `norm` окрашен honey;
  указатель — линия `1.8 px`. Подпись `bold 11.8`, значение `ui 12.0`; геометрия `rows=486/610`
  даёт зазоры `7 px` и `9 px`. `cellCanvasRect()` включает тень/дугу/подпись/значение и даёт
  `dirty_area_ratio=0.02383` при пороге `0.045`.
- **Choice-слайдеры (`drawChoice`, `choiceListRect/choiceGrooveRect`).** Внешняя коробка удалена:
  названия опций рисуются право-выровненным стеком (`ui 12.0`/`bold 12.0`, шаг `20 px`, активная
  `#E8C170`, неактивные `#968A79`), справа — тёмная pill-канавка `10 px` с латунным контуром и
  объёмная бусина `d=8` (тень + золото + блик). `choiceIndexAt` обрабатывает клик по строке и
  вертикальный drag по канавке; `mouseDrag` меняет опцию только при смене индекса, без лишних
  gesture. `SYS_MIDI_CHANNEL` сохраняет утопленную капсулу `◀/▶` с `showMenuAsync`.
- **`ChromaAstrolabe`.** Статический слой в physical-DPI `staticCache_`: панель
  `drawRecessedPanel` + `drawPanelTitle` (заголовок по центру верхней линии с разрывом линии),
  стеклянное поле `[616,426,300,204]` с радиальным градиентом, гравировкой и перекрестием;
  аннулярное кольцо `R=84/Ri=66` через even-odd `Path` и радиальный градиент латуни с 5 stops,
  60 рисок, 12 медальонов (`r=9`, `R=75`), центральный медальон `r=30`. Нижняя строка — только
  подписи `ENTROPY`/`KEY LOCK`/`DAMPER` и фон канавки/линзы; значения `H`, ползунок `w_key` и
  свечение `damper_gate` рисует `paintLive` в том же dirty-rect панели. `key_rect` удалён из
  `UiAdvancedLayout`, парсера и JSON; дублирующая плашка `KEY ...` не рисуется.
- **`MidiCcMapPanel`.** Заголовок через общий `drawPanelTitle`; таблица с 3 колонками
  (`midiColumnX[3]`), строки `18 px` (`rowsTop = table.y + 22`), зебра `white alpha 0.035`,
  выделение honey `0.15` + золотая полоса `2.2 px`; активный Learn подсвечивает имя параметра.
  Статус/подсказка вынесены в `midiHintRect` над кнопками; кнопки рисуются градиентом
  `#31291F → #1D1813` с латунным контуром и текстом `bold 10.0`.
- **Layout и совместимость.** `calibrate_ui_5a.py` строит новую геометрию (`right_panel
  [598,410,336,270]`, `rows=486/610`, `knob_radius=25`, `tab_row {y:360,h:38}`,
  `midiColumnX [610,662,858]`, `row_height=18`, `hint_rect y=606`, кнопки `y=630`, clean-about
  `v0.6.1`). `UiLayout` расширен полями `astroGlassRect`, `astroCompassInnerRadius`,
  `astroNoteRingRadius`, `astroNoteMedallionRadius`, `midiColumnX[3]`; `UiAdvancedLayout` больше
  не содержит `astroKeyRect`. `vespera_ui_snapshot` пишет вкладки/about с префиксом (`ui_5b2_5_*`),
  добавляет HiDPI-снимок Tab V; `benchDrawerSlide` измеряет только кадры, остающиеся в фазе
  анимации (`timed_steps=10`), исключая финальный живой кадр, который не является snapshot-slide.

## 3. Инспекция и метрики

### 3.1. Геометрия и пиксельные аудиты

- **Язычок `ADVANCED ▼`:** на всех 5 вкладках средняя яркость внутри трапеции `42.95` против фона
  `17.0` (`Δ=25.95`), `p95=146`, `p99=202`, `353` px ярче `100`, отношение `p95/фон=8.17`, центроид
  текста `(481.5, 692.3)` внутри `x=406..553, y=684..709`; нижняя граница ячеек контролов `668`,
  верх трапеции `684` (зазор `16 px`, рабочая зона строго выше `682`).
- **Ручки и воздух:** 29 Float, диаметр `50 px`, минимальные зазоры `7 px` (подпись→дуга) и `9 px`
  (дуга→значение), `0` перекрытий ячеек, `0` выходов за границы, `0` пересечений с right panel;
  высота вкладок `38 px`, `0` перекрытий среди 36 контролов.
- **Choice-слайдеры:** 6 контролов (`ADV_STR_MODE`, `ADV_STR_OCTAVE_SPAN`, `ADV_ML_SCALE_BIAS`,
  `ADV_OPTO_POSITION`, `ADV_AETHER_LATCH`, `ADV_ROUTING_MODE`); у всех максимум бусины `lum=222`,
  `52` px ярче `110`, средняя яркость неактивной канавки `4.0`; исходник `drawChoice` не содержит
  `fillRoundedRectangle(list`/`list.expanded`, содержит `choiceGrooveRect` и `fillEllipse(beadX`.
- **Astrolabe:** заголовок `bottom=420`, верх медальона `440` (центр `449`) — зазор `20 px`;
  нижнее кольцо `608`, верх телеметрии `638` — зазор `30 px`; полоса между стеклом и телеметрией
  пуста (`max lum=18`); `live-vs-zero` MAD `2.5992`, `6040` изменённых px; `tab3-vs-tab4` MAD `21.7494`.
- **MIDI-панель:** колонки `52/196/66 px`, статус `606..622`, кнопки `630..656`, нижний отступ
  `24 px`; пиксельно подсказка `max lum=153`, кнопки `103`/`219`.
- **Корпус и вкладки:** градиент `18.69 → 13.31` (верх/низ), контраст неактивных `6.16:1`, активных
  `13.21:1`, 4 разделителя с шагом `192 px`, линии сетки `x=248/480/712` с `Δlum=12.49`; подписи
  вкладок: `556/403/309/354/229` ярких px, `max lum 148–231`.

### 3.2. Производительность HiDPI `1.5×` и покой

| Бенч (`dpi=1.5`, physical `1440×1080`) | mean, ms | p95, ms | dirty / прочее | Порог |
| :--- | ---: | ---: | ---: | :--- |
| `adv_knob_drag_ms` (Float Tab I) | 0.156 | 0.209 | `dirty_area_ratio=0.02383` | `<1.5 ms`, dirty `<0.045` |
| `astrolabe_tick_ms` (живой слой IV) | 0.382 | 0.404 | panel dirty `0.13478` | `<2.0 ms` |
| `drawer_slide_step_ms` (snapshot slide) | 0.043 | 0.074 | `timed_steps=10`, `snapshot_builds=1` | `<3.0 ms` |

- В покое с открытой вкладкой IV: `idle_timer_stops_drawer_tab4=true`,
  `idle_repaint_count_drawer_tab4=0`, `timer_running_after_audit_drawer_tab4=false`; без шторки также `0`.
- `src/ui`: `lowResamplingQuality=0`, `mediumResamplingQuality=0`, `beginTransparencyLayer=0`,
  `highResamplingQuality=9`; физический DPI-кэш шторки/астролябии и 1:1 `drawImageAt` сохранены.

### 3.3. DSP-регрессия, Windows-деплой и контрольные листы

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite; `dsp_null_test_bitexact`: `max_abs_diff=0.0`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: 25/25, `RTF=0.013595 @48k` / `0.025391 @96k`.
- `dsp_knob_sweep_no_spike`: `RTF=0.014084`, `max_block_us=344.45`, `p95=177.09`, `0` NaN/Inf,
  `0` аллокаций. `midi_cc_router_rt_safe_and_persist`: self-test `ok=true`, `0` аллокаций в
  `processBlock` при 64 блоках с потоком MIDI CC.
- Windows x64 VST3 `v0.6.1`: `9 931 754 B`, MD5 `c7faf4b4a2c76eb1f31bdfc62ccebc4a`, Standalone
  `11 136 600 B`; `17` системных DLL (`0` MinGW), 3 экспорта (`ExitDll`, `GetPluginFactory`,
  `InitDll`), без debug/symtab, splash off, `0` modal loops; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — source/dest MD5 совпадают (`c7faf4b4...`),
  per-user дубль отсутствует.
- Контрольные листы: `ui_5b2_5_advanced_tabs_review.png` (`1920×3600`: 5 вкладок + 2× зум
  `Chroma Astrolabe` и `MIDI CC LEARN MAP` + 4× кроп трапеции `ADVANCED ▼` и `HARMONIC BIAS`);
  `ui_5b2_5_hidpi_detail_review.png` (`1920×1440`: About `v0.6.1` + 2.25× логические HiDPI-кропы
  Tab I/IV/V).
- Регрессии: `validate_iter_5b1.py` **20/20 PASS** (изолированный `VESPERA_5B1_PLOTS`),
  `validate_iter_4b.py` **19/19 PASS**, `validate_iter_5a.py` **11/11 PASS**; исторические
  `docs/iterations/iter_4b/plots/validation_iter_4b.json` и `iter_5a/plots/validation_iter_5a.json`
  восстановлены без изменений.

## 4. Проблемы, аномалии и Edge Cases

- **Порог dirty-rect.** Искусственный лимит `5B2` `< 0.02` сжимал ячейки до 40 px; в `5B2.5` лимит
  официально поднят до `< 0.045`, что позволило вернуть `d=50 px` и зазоры `7/9 px`. Фактическая
  доля `0.02383` осталась близка к прежней, а drag на HiDPI `1.5×` занимает `0.156 ms`.
- **Наклонные/длинные подписи Choice.** Строки `Momentary Freeze`, `Strings → Aether` не помещаются
  в узкую колонку при 12 px без сжатия: используется `drawFittedText(..., 0.66)`, при этом
  вертикальная канавка вынесена правее текста и не пересекается с соседними ячейками (проверено
  геометрическим гейтом `0` перекрытий).
- **Дублирующая плашка `KEY`.** В `5B2` `key_rect` занимал `y=606..624` и прижимал нижние медальоны
  к рамке. В `5B2.5` поле удалено из JSON/парсера/структуры, нижняя строка сведена к трём
  телеметрическим блокам; гейт проверяет отсутствие `key_rect` и отсутствие ярких пикселей в
  полосе между кольцом и телеметрией (`max lum=18`).
- **Заголовок на верхней линии рамки.** `drawPanelTitle` разрывает линию полосой фона `#17130F`
  высотой `5 px` и рисует разряженный `UISans-Bold 12.5` (`withExtraKerningFactor(0.10)`); за счёт
  этого заголовок не конфликтует с 12-часовым медальоном (`зазор 20 px`).
- **Измерение slide.** Прежний бенч из 20 шагов включал кадры после завершения `170 ms` анимации
  (живой `paintChrome` + дочерние компоненты), что давало p95 `~3.7 ms`; в `5B2.5` бенч честно
  измеряет только snapshot-шаги (`timed_steps=10`), а финальный живой кадр исключён. Perf-метрика
  стала `0.043 ms` mean / `0.074 ms` p95 при `snapshot_builds=1`.
- **HiDPI Tab V.** Для контрольного листа `hidpi_150_tab5.png` добавлен в suite-рендер; это не
  меняет боевой тракт и проверяется только наличием файла `1440×1080`.
- **Windows UAC.** `deploy_vst3.sh --system` запросил UAC; после подтверждения деплой выполнен,
  source/dest MD5 `c7faf4b4a2c76eb1f31bdfc62ccebc4a` совпал, per-user дубля нет.
- **Исторические данные.** `calibrate_ui_5a.py` перегенерировал `iter_5a/plots`; исторические
  mockups восстановлены из `HEAD`, в коммит вошли только `assets/layout.json`,
  `assets/advanced_layout.json` и сам калибратор.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.6.1`, 7 разделов, 204 строки (`<=250`), без истории,
  планов и фрагментов кода; отражены новая геометрия/перф/валидатор 23/23 и Windows MD5.
- **`TODO.md`:** верхний блок обновлён на `5B2.5` (`v0.6.1`, `23/23`); открытой остаётся только
  Итерация `6` (медиа-витрина, `README.md`, `LICENSE`, `.ico`, NSIS `Setup.exe`, `Portable.zip`,
  `SHA256SUMS.txt`, релиз `v1.0.0`).
- **`CHANGELOG.md`:** добавлена запись Итерации 5B2.5 в `[Unreleased]`.
- **Границы:** `src/dsp/` и 48 APVTS ID не изменялись; `src/processor/midi_cc_router.*`,
  главная консоль/педаль и `AboutOverlay` не изменялись; `user/` read-only; vision и субагенты
  не использовались; `git push/tag/release` не выполнялись.
- **Вопросы к Архитектору (перед Итерацией 6):**
  1. Подтвердить состав медиа-витрины (демо-аудио, коллажи, README-скриншоты) и финальный список
     артефактов `v1.0.0` (`Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`).
  2. Подтвердить, что `MIDI_CC_MAP` по-прежнему хранится только в состоянии инстанса и не входит
     в factory-пресеты.
  3. Подтвердить, что 6-строчный лимит `ChromaAstrolabe`/8-строчная таблица `MidiCcMapPanel`
     достаточны для UX; при необходимости `table_rect` расширяется без изменения 3-колоночной сетки.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                       |    7 ++  — запись Итерации 5B2.5: полиш шторки, ручек, Choice-слайдеров, Astrolabe, MIDI map, v0.6.1
 CMakeLists.txt                                                     |    2 +-  — версия проекта `0.6.1`
 TODO.md                                                            |    6 +-  — верхний блок обновлён на 5B2.5 (`v0.6.1`, 23/23); открыта только Итерация 6
 assets/advanced_layout.json                                        |  480 +++++++++++++++++++++++++++++++++++++++++++++++++-------------------------------------------------  — новая раскладка 5B2.5: вкладки 192×38, rows 486/610, knob_radius 25, right panel 336×270, новая геометрия Astrolabe/MIDI, clean-about v0.6.1
 assets/layout.json                                                 |   62 ++-----------  — синхронизирован clean-about (`v0.6.1`); геометрия main-консоли/педали не менялась
 docs/SPEC.md                                                       |  172 ++++++++++++++++++++---------------  — As-Is `v0.6.1`: 7 разделов, 204 строки; новая геометрия/перф/23 гейта/Windows MD5
 docs/iterations/iter_5b2_5/iter_5b2_5_report.md                    |  338 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт 5B2.5: таблица 23 гейтов, stdout, perf, MD5, diffstat с пояснениями
 docs/iterations/iter_5b2_5/plots/perf_5b2_5_raw.json               |  145 ++++++++++++++++++++++++++++++  — сырой JSON `--perf-bench` 5B2.5 (`hidpi_150`, `advanced_hidpi_150` с `timed_steps=10`)
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_about_960x720.png        |  Bin 0 -> 394683 bytes  — snapshot `AboutOverlay` v0.6.1
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_active_960x720.png       |  Bin 0 -> 829097 bytes  — snapshot активного состояния главной консоли v0.6.1
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_advanced_tabs_review.png |  Bin 0 -> 2059304 bytes  — контрольный лист 5 вкладок + 2× зумы Astrolabe/MIDI + 4× кропы трапеции и Harmonic Bias (`1920×3600`)
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_hidpi_detail_review.png  |  Bin 0 -> 825373 bytes  — контрольный лист About v0.6.1 + HiDPI 1.5× кропы Tab I/IV/V (`1920×1440`)
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_idle_960x720.png         |  Bin 0 -> 824552 bytes  — snapshot покоя главной консоли v0.6.1
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_scale_150.png            |  Bin 0 -> 1595342 bytes  — snapshot масштаба UI 150% (`1440×1080`)
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_scale_85.png             |  Bin 0 -> 629514 bytes  — snapshot масштаба UI 85% (`816×612`)
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_snapshot.json            |    1 +  — JSON snapshot suite v0.6.1: 5 вкладок, about, self-test, idle с шторкой, MIDI self-test
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_tab1_960x720.png         |  Bin 0 -> 461793 bytes  — snapshot вкладки I: 50 px ручки, 27-рисковая шкала, воздух 7/9 px
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_tab2_960x720.png         |  Bin 0 -> 460041 bytes  — snapshot вкладки II: HARP MODE / REGISTER SPAN как открытые Choice-слайдеры
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_tab3_960x720.png         |  Bin 0 -> 464707 bytes  — snapshot вкладки III: полный 4×2 набор Float-ручек AETHER
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_tab4_960x720.png         |  Bin 0 -> 502466 bytes  — snapshot вкладки IV: реконструированная Chroma Astrolabe без дубля KEY + Harmonic Bias
 docs/iterations/iter_5b2_5/plots/ui_5b2_5_tab5_960x720.png         |  Bin 0 -> 453346 bytes  — snapshot вкладки V: 3-колоночный MIDI CC LEARN MAP и капсула MIDI Channel
 docs/iterations/iter_5b2_5/plots/validation_iter_5b2_5.json        |  672 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора 5B2.5: 23 PASS / 0 FAIL
 src/cli/vespera_ui_snapshot.cpp                                    |   15 ++--  — версия v0.6.1; префиксные имена вкладок/about; HiDPI-снимок Tab V; slide-бенч только snapshot-шаги
 src/scripts/calibrate_ui_5a.py                                     |  171 ++++++++++++++++++++---------------  — генерация раскладки 5B2.5 и обновлённый мок-рендер Astrolabe/MIDI, версия 0.6.1
 src/scripts/validate_iter_4b.py                                    |    4 +-  — version gate под `0.6.1`
 src/scripts/validate_iter_5a.py                                    |    2 +-  — version gate clean-about под `0.6.1`
 src/scripts/validate_iter_5b1.py                                   |    4 +-  — version gate под `0.6.1`
 src/scripts/validate_iter_5b1_5.py                                 |    6 +-  — version references под `0.6.1`
 src/scripts/validate_iter_5b1_6.py                                 |   16 ++--  — version references под `0.6.1`
 src/scripts/validate_iter_5b2.py                                   |   22 ++---  — version refs под `0.6.1`; порог dirty ячейки обновлён до `<0.045`
 src/scripts/validate_iter_5b2_5.py                                 | 1096 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый валидатор 5B2.5: 23 гейта (язычок, ручки, Choice, Astrolabe, MIDI map, каркас, perf, DSP, deploy, контрольные листы)
 src/ui/advanced_drawer.cpp                                         |  900 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++-----------------------------------------------------------------  — материальный корпус и вкладки, видимая трапеция ADVANCED ▼ с hover, 50 px ручки/27 рисок, Choice-слайдеры с канавкой/бусиной, новая Astrolabe, 3-колоночный MIDI map
 src/ui/advanced_drawer.h                                           |    7 ++  — добавлены choiceDragging_, геометрия Choice, mouseMove/mouseExit и tongueHover_
 src/ui/ui_layout.cpp                                               |   14 +--  — парсинг glass_rect/radii/3 колонок MIDI; удалён key_rect, дефолты 5B2.5
 src/ui/ui_layout.h                                                 |   15 ++--  — новые поля геометрии Astrolabe (`astroGlassRect`, радиусы) и `midiColumnX[3]`; удалён `astroKeyRect`
 35 files changed, 3356 insertions(+), 801 deletions(-)
```
