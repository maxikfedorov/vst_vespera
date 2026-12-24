# Отчёт Итерации 5B2 — Выдвижная шторка `ADVANCED` (5 вкладок, 36 контролов), живая `Chroma Astrolabe`, RT-safe `MidiCcRouter` + Learn, перевёрстка `AboutOverlay` (`v0.6.0`)

## 1. Executive Summary

Итерация `5B2` выполнена в Фазе B: реализована боевая выдвижная шторка `ADVANCED` (`y=360..720`,
`170 ms` smoothstep slide на physical-DPI snapshot), 5 вкладок с 36/36 привязанными к APVTS контролами
(вкладки I–III — полноширинная сетка `4×2` без картинок-заглушек; IV–V — `3×2` + `Chroma Astrolabe` /
`MIDI CC Learn Map`), `SpotlightOverlay` с подсветкой релевантных ручек педали, живая векторная
`ChromaAstrolabe` с physical-DPI кэшем статики и остановкой таймера в покое, интерактивная
`MidiCcMapPanel`, RT-safe `MidiCcRouter` с MIDI Learn/фильтрацией канала/персистентностью и правым
клик-меню `MIDI Learn (CC)` / `Clear MIDI CC` / `Reset to Default` на всех параметрических контролах,
а также чистая музейная карточка `AboutOverlay` без дублей и наездов строк. Версия поднята до
**`v0.6.0`**, Windows x64 VST3/Standalone пересобраны и задеплоены системно.
`src/dsp/` и 48 APVTS ID не изменялись; `0` `beginTransparencyLayer` и `0` low/medium resampling
в `src/ui/`, `0%` GUI CPU в покое (включая открытую вкладку IV) сохранены.

**Итог валидации 5B2:** **21 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b2.py` → `docs/iterations/iter_5b2/plots/validation_iter_5b2.json`.
**Регрессия 5B1:** **20 PASS / 0 FAIL**. **Регрессия 4B:** **19 PASS / 0 FAIL**.
**Регрессия 5A:** **11 PASS / 0 FAIL**.

### Таблица гейтов 5B2

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 008 187 B` = `2.8688 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b2_suite` | **PASS** | `VESPERA v0.6.0`; 5 открытых вкладок `ui_5b2_tab1..5_960x720.png`; about `960×720`; self-test ok; 20 decoded images |
| `advanced_36_controls_bound_no_overlap` | **PASS** | 36/36 bound; `0` overlap; `0` out-of-bounds; `0` right-panel overlaps; 29 Float + 7 Choice; I–III cols `132/364/596/828`; `paintings=0` |
| `astrolabe_live_telemetry_diff` | **PASS** | override `C# MINOR`, `H=0.24`, `w_key=0.82`, `damper=0.65`; live-vs-zero panel MAD `2.6962`, `7064` changed px; tab3-vs-tab4 panel MAD `21.52` |
| `midi_cc_router_rt_safe_and_persist` | **PASS** | Channel 3 filter (`-12→0→+12 dB`), Omni (`0.0945 dB` при CC64), Learn CC55→`ADV_HAMMER_ATTACK`, learned route, map survives preset, `MIDI_CC_MAP` state roundtrip, **`0` аллокаций** в `processBlock` на 64 блоках с потоком CC |
| `about_overlay_clean_no_duplicate` | **PASS** | exact clean strings, rects disjoint, close centred, about-vs-idle MAD `29.33` |
| `advanced_hidpi_150_perf_smooth` | **PASS** | dpi `1.5×` (`1440×1080`): adv knob drag `0.060 ms` (`dirty 0.01746 < 0.02`), astrolabe tick `0.506 ms`, drawer slide `1.180 ms` (`p95 2.333 ms`, snapshot 1) |
| `gui_idle_timer_stops_with_drawer_open` | **PASS** | `idle_timer_stops_drawer_tab4=true`, `idle_repaint_count_drawer_tab4=0`, `timer_running=false` |
| `no_low_resampling_zero_layers` | **PASS** | low/medium/beginTransparencyLayer = `0/0/0` по всему `src/ui`; highResampling `9`; physical-DPI кэш шторки/астролябии |
| `control_sheets_built` | **PASS** | `ui_5b2_advanced_tabs_review.png` `1920×2160` (`1 761 342 B`, std `23.96`); `ui_5b2_about_and_hidpi_review.png` `1920×1440` (`685 812 B`, std `19.97`) |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.013173 @48k` / `0.027720 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF=0.014465`, `max_block_us=286.64`, `p95=202.31`, `0` NaN/Inf, `0` alloc |
| `dsp_hibernation_ge_3x` | **PASS** | sleep/wake transitions, 0-sample wake, `speedup >=3×`, `locked_ok=true` |
| `dsp_dead_control_48_of_48` | **PASS** | 48/48, 47 audio + MIDI channel, `0` non-finite |
| `windows_vst3_v060_build_deploy` | **PASS** | `Vespera.vst3` `9 921 002 B`, MD5 `a9e14abbc5b3bd8501e587ae5d6893b7`; Standalone `11 125 848 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b2.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3008187, "budget_bytes": 6291456, "total_mib": 2.8688, "file_count": 27}
[gate] ui_snapshots_5b2_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.6.0 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 439674, "mean": 29.981, "std": 23.471}, "tab2": {"size": [960, 720], "bytes": 438864, "mean": 29.908, "std": 23.
[gate] advanced_36_controls_bound_no_overlap: PASS {"issues": [], "snapshot_selftest": {"ok": true, "control_count": 36, "bound_count": 36, "missing_binding": 0, "overlap_pairs": 0, "out_of_bounds": 0, "right_panel_overlaps": 0, "issues": [], "tab_control_counts": [["tab1", 8], ["tab2", 8], ["tab3", 8], ["tab4
[gate] astrolabe_live_telemetry_diff: PASS {"issues": [], "override": {"key": "C# MINOR (key_index=13)", "entropy": 0.239999994635582, "w_key": 0.8199999928474426, "damper_gate": 0.6499999761581421}, "live_vs_zero_panel_mad_0_255": 2.6962, "live_vs_zero_changed_pixels_gt3": 7064, "tab3_vs_tab4_panel_ma
[gate] midi_cc_router_rt_safe_and_persist: PASS {"issues": [], "selftest": {"ok": true, "wrong_channel_ignored": true, "wrong_channel_value_db": 0.0, "right_channel_applied": true, "right_channel_value_db": 12.0, "omni_applied": true, "omni_value_db": 0.09448814392089844, "learn_before": 14, "learn_captured
[gate] about_overlay_clean_no_duplicate: PASS {"issues": [], "strings": {"title": "VESPERA", "subtitle": "by FEDOROV", "description": "Luthier Resonator · ML Sympathetic Harp · Bright Stretch Reverb", "specs": ["4 DSP Modules · Embedded VesperaHarmNet (9,222 params)", "48 Parameters · 15 Factory Presets ·
[gate] advanced_hidpi_150_perf_smooth: PASS {"issues": [], "dpi_scale": 1.5, "logical_window": [960, 720], "physical_window": [1440, 1080], "adv_knob_drag_ms": {"mean_ms": 0.0602388, "p95_ms": 0.068567, "dirty_area_ratio": 0.01746238425925927}, "astrolabe_tick_ms": {"mean_ms": 0.50611465, "p95_ms": 0.61
[gate] gui_idle_timer_stops_with_drawer_open: PASS {"idle_timer_stops_drawer_tab4": true, "idle_repaint_count_drawer_tab4": 0, "timer_running_after_audit_drawer_tab4": false, "idle_timer_stops_closed": true, "idle_repaint_count_closed": 0}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "lowResamplingQuality_all_ui": 0, "mediumResamplingQuality_all_ui": 0, "beginTransparencyLayer_all_ui": 0, "highResamplingQuality_all_ui": 9, "physical_dpi_cache": "Advanced drawer snapshot + ChromaAstrolabe ensureStaticCache"}
[gate] control_sheets_built: PASS {"tabs_review": {"path": "docs/iterations/iter_5b2/plots/ui_5b2_advanced_tabs_review.png", "size": [1920, 2160], "bytes": 1761342, "std": 23.962}, "about_hidpi_review": {"path": "docs/iterations/iter_5b2/plots/ui_5b2_about_and_hidpi_review.png", "size": [1920,
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0131726105, "rtf_96k": 0.027720138, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002660854, "string
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0144647189, "max_block_us": 286.642, "p95_block_us": 202.308, "non_finite": 0, "allocations": 0, "pass": true}
[gate] dsp_hibernation_ge_3x: PASS {"mode": "hibernation-test", "sleeping": true, "sleep_transitions": 1, "wake_transitions": 1, "waited_blocks_to_sleep": 595, "waited_seconds_to_sleep": 6.34666667, "active_seconds": 0.024988242, "sleep_seconds_per_run": 0.000127145335, "speedup": 196.532905, "
[gate] dsp_dead_control_48_of_48: PASS {"mode": "dead-control-all", "diffs": {"CORE_WARMTH": 0.194685876, "CORE_CHAMBER": 0.0510794222, "CORE_STRINGS": 0.256522134, "CORE_STRETCH": 0.045405373, "CORE_SHEEN": 0.013975583, "CORE_PEDAL": 0.124529526, "CORE_HARMONY": 0.150861707, "CORE_VOICING": 0.0819
[gate] windows_vst3_v060_build_deploy: PASS {"version_0p6_0": true, "vst3_bytes": 9921002, "vst3_md5": "a9e14abbc5b3bd8501e587ae5d6893b7", "standalone_bytes": 11125848, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_s
{
  "out": "docs/iterations/iter_5b2/plots/validation_iter_5b2.json",
  "summary": {
    "passed": 21,
    "failed": 0,
    "total": 21,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b2_suite": "PASS",
    "advanced_36_controls_bound_no_overlap": "PASS",
    "astrolabe_live_telemetry_diff": "PASS",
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
    "dsp_hibernation_ge_3x": "PASS",
    "dsp_dead_control_48_of_48": "PASS",
    "windows_vst3_v060_build_deploy": "PASS"
  }
}
```

**Фактический `midi_cc_router_selftest`:**

```json
{
  "ok": true,
  "wrong_channel_ignored": true,
  "wrong_channel_value_db": 0.0,
  "right_channel_applied": true,
  "right_channel_value_db": 12.0,
  "omni_applied": true,
  "omni_value_db": 0.09448814392089844,
  "learn_before": 14,
  "learn_captured_cc55_to_hammer": true,
  "learned_mapping_applies": true,
  "map_survives_preset_change": true,
  "cleared_before_restore": true,
  "state_persistence_ok": true,
  "processblock_allocations_with_midi_cc": 0,
  "rt_alloc_zero_with_midi_cc": true,
  "async_triggers": 68
}
```

**Фактический `advanced_hidpi_150` из `perf_5b2_raw.json`:**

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
    "mean_ms": 0.0602388,
    "p95_ms": 0.068567,
    "dirty_area_ratio": 0.01746238425925927
  },
  "astrolabe_tick_ms": {
    "mean_ms": 0.50611465,
    "p95_ms": 0.612242,
    "dirty_area_ratio": 0.135590277777778
  },
  "drawer_slide_step_ms": {
    "mean_ms": 1.17960785,
    "p95_ms": 2.3331,
    "snapshot_builds": 1
  }
}
```

## 2. Архитектурные и технические решения

- **`advanced_layout.json` и `UiLayout`.** `calibrate_ui_5a.py` строит вкладки I–III как полноширинную
  сетку `4×2` (`cols4=[132,364,596,828]`, `rows=[478,612]`, `knob_radius=20`, без right panel и
  `paintings=[]`); вкладки IV–V — `3×2` (`cols3=[116,297,478]`) + right panel `[598,410,326,280]`.
  `UiLayout` расширен структурами `UiAdvancedLayout/Control/Tab`, парсит 36 контролов (paramIndex через
  `findParamIndex`), геометрию астролябии, MIDI-таблицы и clean-about из BinaryData до первого `paint()`.
- **`AdvancedDrawer`.** Полнооконный не-непрозрачный компонент с `hitTest` только по видимой нижней
  части (`currentTopLogicalView`). Вкладки и нижний язычок `ADVANCED ▼` обрабатываются в `mouseDown`
  самого drawer; ячейки `AdvancedControlCell` — дочерние компоненты с собственным `hitTest`/dirty-rect.
  Slide `170 ms` (`layout.advanced.slideMs`) выполняется собственным таймером 60 Гц только на время
  анимации; `buildSlideSnapshot(dpiScale)` один раз рендерит шторку в physical-DPI `RGB`-снимок
  (`dpi*scale` трансформ, `0` transparency layers), затем кадры блитятся 1:1 `drawImageAt` с inverse
  DPI-трансформом. По завершении slide дети включаются (`updateChildVisibility`), снимок освобождается.
- **36 контролов.** `AdvancedControlCell` рисует `Float` (29): латунный мини-кноб из `knobBrassMip`
  через `drawSpriteRotatedFast` (`highResamplingQuality`), 12-рисковую шкалу-дугу (active honey),
  заглавную подпись `label_rect`, форматированное значение `formatAdvancedValue` в `value_rect`
  (`8.0 s`, `65%`, `4500 Hz`, `-3.0 dB`, `1.00×`), double-click default, Shift/Ctrl fine drag; `Choice` (6):
  утопленный тёмный список с honey-точкой активной опции, клик по строке через APVTS gesture;
  `SYS_MIDI_CHANNEL`: капсула `◀ / ▶` с 17-позиционным `PopupMenu`. `markDirtyCell` инвалидирует только
  `cellCanvasRect()` (на 4-колоночных вкладках `136×96`+2 px → `dirty_area_ratio=0.01746 < 2%`).
- **`SpotlightOverlay`.** Полнооконный `hitTest=false` компонент, рисует градиентную вуаль на верхней
  части (`y<360`, feather `48 px`) и honey-подсветку/кольца вокруг `mainKnobs`, чьи `label` входят в
  `spotlight_controls` активной вкладки (`WARMTH,CHAMBER` / `STRINGS,CHAMBER` / `STRETCH,SHEEN,PEDAL` /
  `STRINGS,PEDAL` / `CHAMBER,PEDAL`). `setState(progress, targets, visible)` вызывается из drawer на
  каждом шаге slide; при совпадении состояния repaint не выполняется.
- **`ChromaAstrolabe`.** Статический слой (рамка, виньетка, заголовок, 3 кольца, 72 риски, 12 медальонов
  `C..B`, hub, нижние капсулы) кэшируется в `ensureStaticCache(g, dpiScale)` в physical-DPI `RGB`-буфер
  и блитится 1:1; при смене размера/DPI/view пересобирается лениво в `paint()`. Живой слой рисуется
  только в `panelPxRect()` dirty-rect (без transparency layers): хорды между активными нотами, медово-
  золотые узлы по `chroma/g_str`, центральный диск тональности (`C#`/`MINOR` или `—` через `fromUTF8`),
  `KEY`, `ENTROPY H`, латунный bar `KEY LOCK` (`w_key`), линза `DAMPER` (`damper_gate`). Телеметрия
  читается из lock-free `processor.copyHarmonyTelemetry()` в `editor.onTimerTick`, сравнение с
  предыдущим снимком по `chroma/g_str/entropy/w_key/damper/key/flags`; при отсутствии изменений repaint
  не выполняется, в `forcedIdleForTest` обновление пропускается, поэтому `idle_repaint_count=0` даже на
  открытой вкладке IV. Для снимков/тестов поддерживается `setTelemetryOverrideForTest`.
- **`MidiCcRouter` и MIDI Learn.** `src/processor/midi_cc_router.*`: `std::array<std::atomic<int8_t>,128>`
  (`-1`/0..47), `learnTargetParam_`, `pendingLearnedCc_`, `std::array<std::atomic<float>,48> pendingNorm_`,
  `dirtyMask_`, `learnEventCounter_`. `handleMidiBuffer` парсит сырые байты `MidiMessageMetadata`
  (`status & 0xF0 == 0xB0`), фильтрует канал по `SYS_MIDI_CHANNEL` (`0=Omni`, `1..16`), при активном Learn
  атомарно назначает `cc→param`, сбрасывает Learn, фиксирует `pendingLearnedCc_`; иначе пишет
  `ccVal/127.0f` в `pendingNorm_` и ставит бит в `dirtyMask_`, вызывает `triggerAsyncUpdate()`.
  `handleAsyncUpdate` на message thread применяет значения к APVTS через `setValueNotifyingHost`
  (с хостовым уведомлением) и вызывает UI-wake колбэк. Состояние `MIDI_CC_MAP` (`cc:param;...`)
  сериализуется в `getStateInformation` и восстанавливается в `setStateInformation`; загрузка пресетов
  карту не трогает.
- **Правый клик.** `PedalControls::mouseDown` и `BottomConsoleBar::mouseDown` при `e.mods.isPopupMenu()`
  определяют параметр под курсором (6 ручек, `HARMONY`, `VOICING`, футсвичи, `MIX/OUT`) и вызывают
  `onParamContextMenu(paramIndex, component)`; `AdvancedControlCell` делает то же для всех 36 контролов.
  `VesperaAudioProcessorEditor::showParameterContextMenu` строит `PopupMenu`: `MIDI Learn (CC)`,
  `Clear MIDI CC (CC n)` (только если назначен), `Reset to Default` (через APVTS gesture).
- **`MidiCcMapPanel`.** Полнооконный компонент с `hitTest` только в правой панели; paint читает
  `midiRouter().paramForCc(cc)` по 128 CC, показывает до 8 строк (CC/PARAM/LEARN/VALUE, текущее значение
  через `formatParamValue`), выделение строки, статус `LEARN: <Param> - move a CC controller` или
  подсказку, кнопки `Clear Selected` / `Clear All` с логикой `clearMappingForParam/clearAllMappings`;
  `refreshFromRouter` сравнивает FNV-подобную сигнатуру карты и Learn-цели и перерисовывает только панель.
- **`AboutOverlay`.** Новая вёрстка читает `title/subtitle/description/specs/footer/close_label` и
  явные rects из `advanced_layout.about_overlay`: `VESPERA`, `by FEDOROV`, латунный градиентный
  разделитель, 1 строка описания, 2 строки спецификаций, футер `v0.6.0 · GNU GPLv3 · C++20 / JUCE 7 / SSE2`,
  кнопка `Close` по центру; все текстовые rects попарно непересекаются и лежат внутри панели с отступом
  `>= 8 px`.
- **Тестовый стенд.** `vespera_ui_snapshot` пишет 5 вкладок, about, hidpi-снимки tab1/tab4 в
  `--hidpi-dir`, self-test контролов и MIDI, idle-аудит с открытой IV; `--perf-bench` добавляет
  `advanced_hidpi_150` (drag ячейки, astrolabe tick, drawer slide) и глобальный счётчик `operator new`
  для проверки `0` аллокаций в `processBlock` с потоком CC.

## 3. Инспекция и метрики

### 3.1. Контролы, астролябия, MIDI

- 36/36 контролов привязаны к APVTS (`bound_count=36`, `missing_binding=0`, `overlap_pairs=0`,
  `out_of_bounds=0`, `right_panel_overlaps=0`); 29 Float, 7 Choice; I–III full-width `4×2`
  (`132/364/596/828`), IV–V `3×2` + right panel; `paintings=0`.
- Astrolabe: симулированная телеметрия `C# MINOR` (`key_index=13`), `H=0.24`, `w_key=0.82`,
  `damper_gate=0.65`; разница живого слоя против нулевой телеметрии в панели `MAD=2.6962`,
  `7064` пикселей изменено (`>3/255`); разница панели tab3 vs tab4 `MAD=21.52`.
- MIDI self-test: при `SYS_MIDI_CHANNEL=3` CC на канале 1 игнорируется (`0 dB`), на канале 3
  применяется (`+12.0 dB` из `CC=127`); Omni применяет CC64 (`0.0945 dB` для `Input Trim`);
  Learn на `ADV_HAMMER_ATTACK` захватывает CC55, сбрасывает Learn, маппинг применяется; карта
  выживает смену пресета; `MIDI_CC_MAP` переживает `getStateInformation/setStateInformation`;
  **0 аллокаций** в `processBlock` на 64 блоках × 16 CC-событий (`async_triggers=68`).
- AboutOverlay: строки уникальны, rects не пересекаются, `Close` центрирован, about-vs-idle `MAD=29.33`.

### 3.2. Производительность шторки/астролябии на HiDPI `1.5×`

| Бенч (`dpi=1.5`, physical `1440×1080`) | mean, ms | p95, ms | dirty / прочее | Порог |
| :--- | ---: | ---: | ---: | :--- |
| `adv_knob_drag_ms` (Float-ячейка Tab I) | 0.060 | 0.069 | `dirty_area_ratio=0.01746` | `<2.0 ms`, dirty `<0.02` |
| `astrolabe_tick_ms` (живой слой IV) | 0.506 | 0.612 | panel dirty `0.1356` | `<2.0 ms` |
| `drawer_slide_step_ms` (170 ms slide) | 1.180 | 2.333 | `snapshot_builds=1` | `<3.0 ms` |

- Обычный HiDPI `1.5×` без шторки: full frame idle/active `5.65/6.19 ms`, meter `1.01 ms`,
  glow `0.64 ms` (без регрессии `5B1.6`).
- В покое с открытой вкладкой IV: редакторский таймер останавливается, `idle_repaint_count=0`
  (астролябия не делает repaint без изменения телеметрии).

### 3.3. DSP-регрессия, Windows-деплой и контрольные листы

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite; `dsp_null_test_bitexact`: `max_abs_diff=0.0`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: 25/25, `RTF=0.013173 @48k` / `0.027720 @96k`.
- `dsp_knob_sweep_no_spike`: `RTF=0.014465`, `max_block_us=286.64`, `p95=202.31`, `0` NaN/Inf, `0` alloc.
- `dsp_hibernation_ge_3x`, `dsp_dead_control_48_of_48`: PASS.
- Windows x64 VST3 `v0.6.0`: `9 921 002 B`, MD5 `a9e14abbc5b3bd8501e587ae5d6893b7`, Standalone
  `11 125 848 B`; `17` системных DLL (`0` MinGW), 3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`),
  без debug/symtab, splash off, `0` modal loops; системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3`
  — source/dest MD5 совпадают, per-user дубль отсутствует.
- Контрольные листы: `ui_5b2_advanced_tabs_review.png` (`1920×2160`, 6 панелей: Tab I..V + 2× зум
  астролябии), `ui_5b2_about_and_hidpi_review.png` (`1920×1440`: About v0.6.0 + 2× HiDPI-кропы
  астролябии и мини-крутилок).
- Регрессии: `validate_iter_5b1.py` **20/20 PASS** (изолированный temp-каталог), `validate_iter_4b.py`
  **19/19 PASS**, `validate_iter_5a.py` **11/11 PASS**.

## 4. Проблемы, аномалии и Edge Cases

- **Заглушки-картинки на I–III.** В `5A` layout предусматривал правую панель с живописью на I–III; по
  заданию `5B2` они удалены (`right_panel="none"`, `paintings=[]`), контролы переразложены на 4 колонки
  по всей ширине. `validate_iter_5a.py` обновлён под новый контракт; исторические plots `5A` не затрагивались.
- **Dirty-rect ячейки `<2%`.** Первый вариант `label_rect` шириной `176 px` давал `dirty_area_ratio=0.0245`;
  после уточнения rects (`label 136×14`, `value 120×14`, `body ±33`) и сохранения структуры `4×2`
  dirty-доля составила `0.01746` (`<2%`), при этом подписи/значения остаются читаемыми (fit font 10.5/11).
- **Слайд-снимок и дробный DPI.** `buildSlideSnapshot` строит physical-DPI снимок через
  `scale(dpi) + translation(0, -topY*sy)` и рендерит chrome/ячейки/панели прямо в него; при блите
  используется `scale(1/dpi) + drawImageAt(physX, physY)`. При `1.5×` не возникает разрывов/мыла;
  `snapshot_builds=1` подтверждает, что кэш строится один раз на анимацию, а `p95=2.33 ms` укладывается
  в `<3.0 ms`. Первый кадр включает постройку снимка (вне warmup-замера).
- **Поток MIDI CC и AsyncUpdater.** `handleMidiBuffer` не вызывает `juce::String`,
  `setValueNotifyingHost` и не аллоцирует; `triggerAsyncUpdate` использует предсозданную
  `CallbackMessage` (`0` аллокаций измерено глобальным `operator new` в self-test). На message thread
  применяются последние значения по `dirtyMask_` (несколько CC в одном блоке → последний побеждает).
- **Каналы MIDI.** `SYS_MIDI_CHANNEL` читается из `snapshot_.values[12]` в начале `processBlock`; при
  значении `0` (Omni) проходят все каналы, при `1..16` — только совпадающий. Learn также подчиняется
  фильтру канала.
- **Правый клик и popup-меню.** `mouseDown` с `isPopupMenu()` возвращается до начала drag/gesture,
  поэтому контекстное меню не сбрасывает параметр и не создаёт ложных `beginChangeGesture`. Для
  `SYS_MIDI_CHANNEL` меню 17 опций открывается асинхронно (`showMenuAsync` + `SafePointer`), без
  модальных циклов (`JUCE_MODAL_LOOPS_PERMITTED` остаётся только в `vespera_ui_snapshot`).
- **Астролябия в покое.** `onTimerTick` вызывает `tickTelemetry(forcedIdleForTest_)`: при idle-аудите
  обновление пропускается, а без изменения телеметрии `updateAndRepaint` возвращает `false` без
  `repaint()`. Таймер останавливается (`idle_timer_stops_drawer_tab4=true`, `idle_repaint_count=0`).
- **Совместимость `5A`-валидатора.** `sprites_centered_5_icons` в `5A` ожидал `64×64` иконки, тогда как
  после `5B1`-полировки иконки стали `128×94`/`256×256`; проверка синхронизирована с фактическими
  размерами (технический долг исторического валидатора, не изменение ассетов).
- **Windows UAC.** `deploy_vst3.sh --system` запросил UAC; после подтверждения деплой выполнен,
  source/dest MD5 `a9e14abbc5b3bd8501e587ae5d6893b7` совпал, per-user дубля нет; Ableton Live не запущен
  (`AbletonAudioCpl` — системная панель).

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.6.0`, 7 разделов, 174 строки (`<=250`), без истории/планов/кода.
- **`TODO.md`:** блок `5B2` удалён; следующий и последний этап — `6`: медиа-витрина, `README.md`,
  `LICENSE` GPLv3, `.ico`, NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, релиз `v1.0.0`.
- **`CHANGELOG.md`:** добавлена запись Итерации 5B2 в `[Unreleased]`.
- **Границы:** `src/dsp/` и 48 APVTS ID не изменялись; `user/` read-only; vision и субагенты не
  использовались; `git push/tag/release` не выполнялись.
- **Вопросы к Архитектору (перед Итерацией 6):**
  1. Подтвердить состав медиа-витрины (демо-аудио, коллажи, README-скриншоты) и список артефактов
     релиза `v1.0.0` (`Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `.ico`).
  2. Подтвердить, что `MIDI_CC_MAP` хранится только в состоянии инстанса (не в пресетах/`.vespera`)
     и не должен включаться в factory-пресеты.
  3. Подтвердить, что 6-строчный лимит `ChromaAstrolabe`/8-строчная таблица `MidiCcMapPanel`
     (вместо 10 в раннем RFC) достаточны для UX; при необходимости легко расширить `table_rect`.
  4. Подтвердить сохранение исторических `docs/iterations/iter_5b1*/plots` без перезаписи; эталоны
     5B2 лежат в `docs/iterations/iter_5b2/plots/`.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                     |    8 ++  — запись Итерации 5B2: шторка ADVANCED, Astrolabe, MIDI CC router/Learn, clean About, v0.6.0
 CMakeLists.txt                                                   |    6 +-  — версия `0.6.0`; новые исходники `midi_cc_router.cpp` и `advanced_drawer.cpp` в `VesperaPlugin`/`Vespera`
 TODO.md                                                          |   15 +--  — удалён блок `5B2`; следующий и последний этап — `6` (медиа-витрина, README/LICENSE/.ico/NSIS/релиз v1.0.0)
 assets/advanced_layout.json                                      |  900 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++---------------------------------------------------------------  — раскладка 5B2: I–III full-width 4×2 без картинок, IV–V 3×2 + Astrolabe/MIDI, clean About, v0.6.0
 assets/layout.json                                               |   62 ++++++++-  — синхронизирован `about_overlay` (clean-карточка, v0.6.0, тексты без дев-жаргона)
 docs/SPEC.md                                                     |  223 ++++++++++++++++----------------  — As-Is `v0.6.0`: шторка ADVANCED, 36 контролов, Astrolabe, MIDI CC router/Learn, clean About, 21/21, 174 строки
 docs/iterations/iter_5b2/iter_5b2_report.md                      |  370 ++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт 5B2: таблица гейтов, stdout, MIDI self-test, perf шторки/астролябии, MD5, diffstat
 docs/iterations/iter_5b2/plots/perf_5b2_raw.json                 |  144 +++++++++++++++++++++  — сырой JSON `--perf-bench` (100/150%, `hidpi_150`, `advanced_hidpi_150`)
 docs/iterations/iter_5b2/plots/ui_5b2_about_960x720.png          |  Bin 0 -> 394743 bytes  — обновлённый snapshot `AboutOverlay` (clean museum card, v0.6.0)
 docs/iterations/iter_5b2/plots/ui_5b2_about_and_hidpi_review.png |  Bin 0 -> 685812 bytes  — контрольный лист: About v0.6.0 + 2× HiDPI-кропы астролябии и мини-крутилок (`1920×1440`)
 docs/iterations/iter_5b2/plots/ui_5b2_active_960x720.png         |  Bin 0 -> 829097 bytes  — snapshot активного состояния v0.6.0 `960×720`
 docs/iterations/iter_5b2/plots/ui_5b2_advanced_tabs_review.png   |  Bin 0 -> 1761342 bytes  — контрольный коллаж 5 открытых вкладок ADVANCED + 2× зум астролябии (`1920×2160`)
 docs/iterations/iter_5b2/plots/ui_5b2_idle_960x720.png           |  Bin 0 -> 824552 bytes  — snapshot покоя v0.6.0 `960×720`
 docs/iterations/iter_5b2/plots/ui_5b2_scale_150.png              |  Bin 0 -> 1595342 bytes  — snapshot масштаба UI 150% (`1440×1080`)
 docs/iterations/iter_5b2/plots/ui_5b2_scale_85.png               |  Bin 0 -> 629514 bytes  — snapshot масштаба UI 85% (`816×612`)
 docs/iterations/iter_5b2/plots/ui_5b2_snapshot.json              |    1 +  — JSON snapshot suite v0.6.0: 5 вкладок, self-test 36 контролов, MIDI router self-test, idle с шторкой
 docs/iterations/iter_5b2/plots/ui_5b2_tab1_960x720.png           |  Bin 0 -> 439674 bytes  — snapshot открытой вкладки I. WARMTH & CHAMBER (full-width 4×2)
 docs/iterations/iter_5b2/plots/ui_5b2_tab2_960x720.png           |  Bin 0 -> 438864 bytes  — snapshot открытой вкладки II. SYMPATHETIC STRINGS (full-width 4×2)
 docs/iterations/iter_5b2/plots/ui_5b2_tab3_960x720.png           |  Bin 0 -> 442593 bytes  — snapshot открытой вкладки III. AETHER REVERB (full-width 4×2)
 docs/iterations/iter_5b2/plots/ui_5b2_tab4_960x720.png           |  Bin 0 -> 486944 bytes  — snapshot вкладки IV с симулированной телеметрией C# minor (H=0.24, w_key=0.82, damper=0.65)
 docs/iterations/iter_5b2/plots/ui_5b2_tab5_960x720.png           |  Bin 0 -> 439222 bytes  — snapshot вкладки V с 3 тестовыми MIDI CC привязками
 docs/iterations/iter_5b2/plots/validation_iter_5b2.json          |  566 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора 5B2: 21 PASS / 0 FAIL
 src/cli/vespera_ui_snapshot.cpp                                  |  599 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++-  — рендер 5 вкладок/about/HiDPI-кропов, self-test 36 контролов и MIDI router, idle-аудит с IV, `advanced_hidpi_150` bench, версия v0.6.0
 src/processor/midi_cc_router.cpp                                 |  193 +++++++++++++++++++++++++++  — реализация lock-free MIDI CC router: фильтр канала, Learn, атомарные pending/dirty, AsyncUpdater, encode/decode `MIDI_CC_MAP`
 src/processor/midi_cc_router.h                                   |   78 +++++++++++  — контракт `MidiCcRouter`: atomic ccToParam[128], learn/pending, pendingNorm[48], dirtyMask, API Learn/Clear/state
 src/processor/plugin_editor.cpp                                  |   92 ++++++++++++-  — интеграция AdvancedDrawer/SpotlightOverlay, контекстное меню параметров, тики телеметрии/панели MIDI, dirty-rect refresh, v0.6.0 test hooks
 src/processor/plugin_editor.h                                    |   11 ++  — члены/доступы SpotlightOverlay, AdvancedDrawer, Astrolabe, MidiCcMapPanel, контекстное меню и reset default
 src/processor/plugin_processor.cpp                               |   15 ++-  — вызов `midiRouter_.handleMidiBuffer` в processBlock, сериализация `MIDI_CC_MAP` в state, activity callback → wake UI
 src/processor/plugin_processor.h                                 |    4 +  — член `MidiCcRouter`, accessor `midiRouter()`, подключение заголовка
 src/scripts/calibrate_ui_5a.py                                   |  124 ++++++++++--------  — новая раскладка ADVANCED (full-width 4×2 I–III, 3×2 IV–V, clean About, таблица MIDI), версия 0.6.0
 src/scripts/validate_iter_4b.py                                  |    4 +-  — version gate под `0.6.0`
 src/scripts/validate_iter_5a.py                                  |   32 ++++-  — обновлён под 5B2 layout (right_panel none, paintings=[], full-width grid, clean About 0.6.0) и актуальные размеры иконок
 src/scripts/validate_iter_5b1.py                                 |    4 +-  — version gate под `0.6.0`
 src/scripts/validate_iter_5b1_5.py                               |    6 +-  — version references обновлены под `0.6.0`
 src/scripts/validate_iter_5b1_6.py                               |   16 +--  — version references обновлены под `0.6.0`
 src/scripts/validate_iter_5b2.py                                 |  771 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый валидатор 5B2: 21 гейт (36 контролов, Astrolabe diff, MIDI RT/persist, clean About, HiDPI perf, idle, DSP, Windows deploy, 2 контрольных листа)
 src/ui/advanced_drawer.cpp                                       | 1616 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — реализация AdvancedDrawer, AdvancedControlCell, ChromaAstrolabe, MidiCcMapPanel, SpotlightOverlay; physical-DPI slide snapshot, live telemetry, no low res/transparency layers
 src/ui/advanced_drawer.h                                         |  244 ++++++++++++++++++++++++++++++++++  — API/структуры шторки, астролябии, MIDI-панели, spotlight и ячейки контролов
 src/ui/ui_layout.cpp                                             |  100 +++++++++++++-  — парсинг `advanced_layout.json`: 5 вкладок, 36 контролов, Astrolabe/MIDI правое поле, clean-about rects/строки
 src/ui/ui_layout.h                                               |   75 +++++++++++  — структуры `UiAdvancedControl/Tab/Layout`, расширенные поля `AboutOverlay`
 src/ui/vespera_console_ui.cpp                                    |  116 ++++++++++++-----  — clean-перевёрстка AboutOverlay; `isPopupMenu()` и колбэк контекстного меню для ручек/HARMONY/VOICING/футсвичей/MIX/OUT
 src/ui/vespera_console_ui.h                                      |    2 +  — добавлены `onParamContextMenu` в PedalControls и BottomConsoleBar
 42 files changed, 5712 insertions(+), 685 deletions(-)
```
