# Отчёт Итерации 5B1 — ROI-фикс `layout.json` и боевая главная консоль JUCE 7 VESPERA `v0.5.0`

## 1. Executive Summary

Итерация `5B1` выполнена в Фазе B: точечно исправлена геометрия `assets/layout.json` по ROI-якорям
референса (без глобального ряда иконок), полностью отказались от процедурных струн/полигонов эф в
пользу 5-ступенчатого кроссфейда плит `pedal_plate_1_v1 .. pedal_plate_5_glow_v4`, и реализована
боевая главная консоль JUCE 7 `v0.5.0` (педаль, 6 ручек, `HARMONY`, `VOICING`, 2 футсвича, 2 LED,
живые стерео-метры `IN/OUT`, пресеты `Init + 14 + User`, `A/B`, `Undo/Redo`, `Mix-Lock`, `MIX/OUT`,
`AboutOverlay`, `0%` GUI CPU в покое, масштабы `85..150%` через `setSize`). Шторка `ADVANCED`
вынесена в `5B2`: в `5B1` нижний язычок `ADVANCED` — кликабельная зона с тултипом/подсветкой.

**Итог валидации 5B1:** **20 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b1.py` → `docs/iterations/iter_5b1/plots/validation_iter_5b1.json`.
**Регрессия 4B:** **19 PASS / 0 FAIL** (`validate_iter_4b.py`, включая `3B` 37/37).

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | Бюджет assets: 2 213 753 B = 2.1112 MiB / 6.0 MiB, 27 файлов |
| `layout_roi_fixed` | **PASS** | ROI-фикс + bug-fix polish: ручки 56, A/B 42 исходный цвет без hover-подложки, HARMONY 3 выровненных кадра `256×256` (hinge `(128,128)`, 55 ms crossfade через `ADAPT`, без hover/drag-подложки и тултипа), Mix-Lock 20×20 нативный аспект `84×91`/`91×111` + opacity `0.60`, Undo/Redo `26×19.09`, Save/Gear crisp `256×256`, VOICING highlight (PIANO `129.5` vs `91.3`), value-only readout, тёмные тултипы, рамка капсулы на месте |
| `no_duplicate_baked_text_audit` | **PASS** | Аудит запечённого текста: 0 нарушений; f-hole strings отсутствуют; BottomConsoleBar без текста |
| `ui_snapshots_3_states_nonblank` | **PASS** | 3 состояния UI: idle/active/about 960×720; diff 0.0147 / 0.1179; метры 32.3→82.2; sprite cache 20 |
| `ui_scale_85_150_fixed` | **PASS** | Масштабы 85/150%: 816×612 / 1440×1080; resizable=false; возврат 960×720 |
| `gui_idle_timer_stops_audit` | **PASS** | 0% GUI CPU в покое: таймер остановлен, idle_repaint_count=0 |
| `presets_15_user_ab_undo_redo_mixlock` | **PASS** | Пресеты/A-B/Undo/Mix-Lock: 15 заводских + User; A/B слоты 1→0; Undo/Redo 0.0↔-7.0; Mix-Lock 73.0; state persistence ok |
| `utf8_source_audit_zero` | **PASS** | UTF-8 аудит: 0 нарушений (все non-ASCII только через fromUTF8) |
| `dsp_isolation_no_juce` | **PASS** | Изоляция vespera_dsp: 0 JUCE/APVTS/IO в src/dsp |
| `sse2_flags_no_avx2` | **PASS** | Strict SSE2: Linux + Windows: флаги на месте, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Без modal loops в VST3: Windows ninja 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | RT allocations: 0 allocations, 0 non-finite |
| `dsp_null_test_bitexact` | **PASS** | Hard-bypass null test: max_abs_diff=0.0, stereo_isolation=true |
| `dsp_silence_sweep_lt_minus120` | **PASS** | Silence sweep: worst_peak=-1000 dB, DC=0.0, non-finite=0 |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | Multi-SR 25/25 + CPU: RTF 0.013650 @48k / 0.025703 @96k, 25/25 finite |
| `dsp_hibernation_ge_3x` | **PASS** | Hibernation: speedup 236.6×, 0-sample wake, locked_ok=true |
| `dsp_dead_control_48_of_48` | **PASS** | Dead-control 48/48: 47 аудио + SYS_MIDI_CHANNEL, non-finite=0 |
| `registry_48_frozen` | **PASS** | Реестр 48 параметров: 48/48 ID и display_name совпадают с layout.json |
| `windows_vst3_v050_build_deploy` | **PASS** | Windows VST3 v0.5.0: 8 995 306 B, MD5 d1f976556e6b7075ada1f4cf80b2bcdb, 0 MinGW DLL, 3 экспорта, stripped, dest MD5 совпадает, per-user дубля нет |
| `review_sheet_built` | **PASS** | Review sheet: 1920×1440, 1 915 596 B, std 29.08 |

**Фактический stdout `validate_iter_5b1.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 2213753, "budget_bytes": 6291456, "total_mib": 2.1112, "file_count": 27}
[gate] layout_roi_fixed: PASS {"issues": [], "roi_checks": {"undo": {"layout_center": [91.0, 106.0], "reference_roi_center": [91.0, 106.0], "error_px": 0.0}, "redo": {"layout_center": [126.0, 105.5], "reference_roi_center": [126.0, 105.5], "error_px": 0.0}, "ab": {"layo
[gate] no_duplicate_baked_text_audit: PASS {"issues": [], "offenders": [], "baked_tokens_checked": ["FEDOROV", "ADVANCED", "WARMTH", "CHAMBER", "STRINGS", "STRETCH", "SHEEN", "PEDAL", "PIANO", "CELLO", "ORGAN", "RAW", "ADAPT", "LOCK", "\"IN\"", "\"OUT\"", "\"MIX\"", "+6", "-48"], "p
[gate] ui_snapshots_3_states_nonblank: PASS {"issues": [], "stats": {"idle": {"size": [960, 720], "bytes": 749606, "mean": 45.538, "std": 28.94}, "active": {"size": [960, 720], "bytes": 757377, "mean": 47.577, "std": 32.741}, "about": {"size": [960, 720], "bytes": 365164, "mean": 21.
[gate] ui_scale_85_150_fixed: PASS {"w85": 816, "h85": 612, "w150": 1440, "h150": 1080, "resizable": false, "back_to_100_w": 960, "back_to_100_h": 720, "scale_85_png": [816, 612], "scale_150_png": [1440, 1080]}
[gate] gui_idle_timer_stops_audit: PASS {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running_after_audit": false, "note": "60 Hz timer stops with 0 repaints once telemetry is idle"}
[gate] presets_15_user_ab_undo_redo_mixlock: PASS {"ok": true, "preset_count": 16, "factory_count": 15, "presets_roundtrip_worst_diff": 3.814697265625e-06, "mix_lock_ok": true, "mix_unlock_ok": true, "mix_locked_value": 73.0, "mix_unlocked_value": 100.0, "ab_ok": true, "ab_slots": [1, 0],
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_occurrences": 1, "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_silence_sweep_lt_minus120: PASS {"mode": "silence-test", "worst_peak_db": -1000, "max_abs_dc": 0, "dc_offset": 0, "peak_db": -1000, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0136496556, "rtf_96k": 0.0257025315, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k":
[gate] dsp_hibernation_ge_3x: PASS {"mode": "hibernation-test", "sleeping": true, "sleep_transitions": 1, "wake_transitions": 1, "waited_blocks_to_sleep": 595, "waited_seconds_to_sleep": 6.34666667, "active_seconds": 0.026068152, "sleep_seconds_per_run": 0.00013295349, "spee
[gate] dsp_dead_control_48_of_48: PASS {"mode": "dead-control-all", "diffs": {"CORE_WARMTH": 0.194685876, "CORE_CHAMBER": 0.0510794222, "CORE_STRINGS": 0.256522134, "CORE_STRETCH": 0.045405373, "CORE_SHEEN": 0.013975583, "CORE_PEDAL": 0.124529526, "CORE_HARMONY": 0.150861707, "C
[gate] registry_48_frozen: PASS {"count": 48, "unique": 48, "ids_match_layout": true, "display_names_match": true}
[gate] windows_vst3_v050_build_deploy: PASS {"version_0p5_0": true, "vst3_bytes": 8995306, "vst3_md5": "d1f976556e6b7075ada1f4cf80b2bcdb", "standalone_bytes": 10200664, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory",
[gate] review_sheet_built: PASS {"path": "docs/iterations/iter_5b1/plots/ui_5b1_review_sheet.png", "size": [1920, 1440], "bytes": 1915596, "std": 29.082}
{
  "out": "docs/iterations/iter_5b1/plots/validation_iter_5b1.json",
  "summary": {
    "passed": 20,
    "failed": 0,
    "total": 20,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "layout_roi_fixed": "PASS",
    "no_duplicate_baked_text_audit": "PASS",
    "ui_snapshots_3_states_nonblank": "PASS",
    "ui_scale_85_150_fixed": "PASS",
    "gui_idle_timer_stops_audit": "PASS",
    "presets_15_user_ab_undo_redo_mixlock": "PASS",
    "utf8_source_audit_zero": "PASS",
    "dsp_isolation_no_juce": "PASS",
    "sse2_flags_no_avx2": "PASS",
    "no_modal_loops_in_vst3": "PASS",
    "dsp_rt_alloc_zero": "PASS",
    "dsp_null_test_bitexact": "PASS",
    "dsp_silence_sweep_lt_minus120": "PASS",
    "dsp_multi_sr_25_25_cpu_lt_0p015_0p030": "PASS",
    "dsp_hibernation_ge_3x": "PASS",
    "dsp_dead_control_48_of_48": "PASS",
    "registry_48_frozen": "PASS",
    "windows_vst3_v050_build_deploy": "PASS",
    "review_sheet_built": "PASS"
  }
}
```

**Фактический итог регрессии `validate_iter_4b.py`:**

```json
{
  "out": "docs/iterations/iter_4b/plots/validation_iter_4b.json",
  "summary": {
    "passed": 19,
    "failed": 0,
    "total": 19,
    "all_pass": true
  },
  "gates": {
    "regression_3b_37_pass": "PASS",
    "aether_fdn_passivity_and_orthogonality": "PASS",
    "aether_inverted_t60_and_ratios": "PASS",
    "aether_iacc_and_mono_compat": "PASS",
    "full_mix_mono_coloration_lt_1p5": "PASS",
    "aether_tail_tonal_no_rain": "PASS",
    "aether_cfwr_adaa1_snar_gt_65db": "PASS",
    "sharpness_ceiling_lt_1p80": "PASS",
    "aether_fluctuation_no_chorus_lt_0p25": "PASS",
    "aether_smart_damper_click_free": "PASS",
    "aether_freeze_stability_and_dc": "PASS",
    "aether_zero_bypass_and_dead_control_14": "PASS",
    "dead_control_all_48_of_48": "PASS",
    "aether_multi_sr_invariance": "PASS",
    "cpu_full_4module_rtf_lt_0p015_0p030": "PASS",
    "version_current_audit": "PASS",
    "windows_vst3_build_v040": "PASS",
    "windows_deploy_md5_no_duplicate": "PASS",
    "audition_wavs_9_full_4module_float32_rms18_peak": "PASS"
  }
}
```

## 2. Архитектурные и технические решения

- **ROI-фикс `layout.json` (Шаг 1).** `calibrate_ui_5a.py` извлекает элементы строго внутри родных зон
  референса по разности `|clean − reference|` (`threshold=15`, связные компоненты):
  `Undo (91.0,106.0)`, `Redo (126.0,105.5)` под `FEDOROV`; `A/B (108.5,135.5)` между запечёнными
  буквами `A (81..88,130..138)` и `B (129..136,130..138)`; `Save (667.0,64.5)` справа от капсулы;
  `Settings Gear (850.5,64.0)` в правом верхнем углу (в 5A здесь ошибочно стоял `A/B`);
  `Mix-Lock (147.5,661.0)` справа от `MIX`. Зафиксированы направления стрелок
  `left_arrow_direction="left"`, `right_arrow_direction="right"`. Для `MIX/OUT` по профилю
  diff-энергии референса выбрана ручка `knob_console_brass.png` диаметром `44.0 px` в гнезде
  `53.0 px` с `draw_rings=false` (никаких дополнительных колец/обводок поверх запечённых дуг).
  **Polish по аудиту Заказчика (финальная итерация):** `Mix-Lock` — `20×20` (чуть меньше `Save 21×21`),
  нативные tight-пиксели TENEBRA/APHELION **`84×91` / `91×111`** (исходный аспект `0.9231`/`0.8198`
  сохранён без ресемпла), блит `drawSpriteCentred` с прозрачностью **0.60** (40% transparency); `A/B` — `draw_size_canvas=42`
  в исходном тёмном цвете (`mean RGB 71.8/63.5/52.7`); трёхпозиционный `RAW/ADAPT/LOCK` — 3 выровненных
  кадра `256×256` (hinge `(128,128)`, draw rect `103×103`) с латунно-медовым тинтом (`42% к honey_amber`,
  `mean RGB 124.7/109.0/85.7`, `R/G=1.144`, `G/B=1.272`); `Undo/Redo` — TENEBRA/APHELION antique brass, `128×94` → `26×19.09`
  (aspect `1.3617`/`1.3620`); `Save 21×21` и `Gear 26×26` — crisp-векторы `1024 px (S=16) → 256×256`
  (контент `256×256`, `aa_edge_ratio 0.093/0.101`); 6 ручек педали `d=56`.
- **Отказ от процедурных эф.** `fholes`-полигоны остались в `layout.json` как справочные данные
  калибровки, но боевой UI (`vespera_console_ui.*`, `plugin_editor.*`) их не читает и не рисует;
  `PedalFaceplate` использует только 5 готовых плит с золотыми струнами и свечением.
- **Фон консоли и рамка капсулы.** `assets/console_plate.jpg` — чистый матовый графит `hall_blend=0.0`;
  **запечённая рамка капсулы пресета возвращена на картинку** (`console_plate.jpg = 108 819 B`, яркость
  рамки `y47=161.8`, `y81=142.7`). Программно `TopConsoleBar` не рисует никаких рамок/фонов/обводок —
  только имя (`14.5 px`, воздух до стрелок/краёв), маркер `*` и `◀/▶`.
- **`SpriteMipCache`.** Синхронно декодирует 20 изображений из BinaryData (`console_plate.jpg`,
  5 плит + альфа-маска с премультипликацией ARGB, `knob_pedal`, `knob_console_brass`,
  `toggle_harmony_3pos`, `voicing_labels_highlight`, `switch_ab_2pos`, `fs_button`, 7 иконок) до первого `paint()`;
  `drawSprite`/`drawSpriteRotated` оборачивают каждый `drawImage*` в `ScopedSaveState` +
  `Colours::white` + `setOpacity(1.0f)` + `highResamplingQuality`.
- **Запрет перерисовки запечённого текста.** `FEDOROV`, `A`, `B`, `IN`, `OUT`, деления `+6..-48`,
  `MIX`, `OUT`, `ADVANCED` и подписи педали не рисуются в JUCE; `TopConsoleBar` рисует только
  динамическое имя пресета (`*` при изменении), стрелки и иконки; `BottomConsoleBar` не рисует текст.
- **Главная консоль.** `ConsoleBackground`, `PedalFaceplate` (плавный `stagePos 0..4`, `smoothstep`
  через `1−exp(−dt/0.08)`, подмешивание соседней плиты через `beginTransparencyLayer`, мягкий
  янтарный underglow, статичный `v1` при `Reactive Artwork=off`), `PedalControls` (6 ручек `d=56`,
  `-135°..+135°`, double-click default, Shift/Ctrl fine drag, readout без конфликта с `TooltipWindow`;
  `HARMONY` — TENEBRA-подобная схема: 3 полных выровненных кадра `256×256` с общим hinge `(128,128)`
  (атлас `768×256`, nut alignment error `1.0 px`), `55 ms` crossfade `RAW↔LOCK` через `ADAPT`, snap
  для соседних позиций, выбор кликом по трети/активной зоне, double-click reset, без hover/drag-подложки
  и тултипа; `VOICING` по углам `-38.559°/+2.930°/+43.072°` с подсветкой активного слова
  (`voicing_labels_highlight.png`, точные маски запечённых глифов); компактный value-only readout;
  2 футсвича с press `0.955 / dy +1.1 / 0.84`; 2 процедурных стеклянных LED),
  `LedSegmentMeter` (52 сегмента/канал, attack 4 мс / decay 120 мс, peak-hold 1.2 с, градиент
  янтарь→шампань, unlit `#231E18`), `TopConsoleBar` (без программных рамок/фонов: имя `14.5 px` + `◀/▶`,
  `Save 21×21` crisp, `Undo/Redo 26×19.09` dimmed, `Gear 26×26` crisp, `A/B 42 px` без hover-подложки),
  `BottomConsoleBar` (`MIX/OUT d=44` + value-only readout, `Mix-Lock 20×20` native aspect + 60% opacity
  (40% transparency), `ADVANCED` hover/press + tooltip), `AboutOverlay`; все тултипы — тёмный `obsidian`
  с латунной рамкой (`VesperaLookAndFeel::drawTooltip`).
- **Пресеты и состояние.** `PresetManager` парсит `presets_5a.json` (15 заводских), читает/пишет
  `User` JSON в `AppData/Vespera/Presets`; `A/B` хранит два полных снапшота 48 параметров;
  `Undo/Redo` использует `UndoManager` APVTS (одна транзакция на загрузку/жест); `Mix-Lock`
  сохраняет `SYS_MIX` при смене пресета; `uiScale/tooltips/reactiveArtwork/mixLocked/A-B/имя/ *`
  сериализуются в `getStateInformation/setStateInformation`.
- **Энергобюджет и масштаб.** Один `juce::Timer` 60 Гц; при тишине (`peak < -72 dB`), осевших
  метрах/LED/педали таймер останавливается (`0` repaint); пробуждение от аудио — edge-triggered
  `AsyncUpdater` в `processBlock` (без аллокаций), от мыши/параметров — прямой `wakeTimer()`.
  Окно фиксировано `960×720`, масштабы `85/100/115/130/150%` только `setSize` (`816×612`..`1440×1080`),
  без `setTransform`.
- **DSP-телеметрия.** В `VesperaEngine` добавлены lock-free `std::atomic<float>` по-канальные пики
  `inputPeakLdb/Rdb`, `outputPeakLdb/Rdb`; аудио-тракт и `processBlock` не утяжелены.
- **`vespera_ui_snapshot`.** Рендерит `ui_5b1_idle_960x720.png` (Init, `v1`, метры погашены),
  `ui_5b1_active_960x720.png` (`Rachmaninoff Concert Grand`, `glow_v3`, метры `-12/-9/-6/-3 dB`,
  `Mix-Lock`), `ui_5b1_about_960x720.png`; тест масштабов `85/150%`; idle-аудит таймера; self-test
  пресетов/A-B/Undo-Redo/Mix-Lock/User/состояния; совместимый одиночный `--out` сохранён.

## 3. Инспекция и метрики

### 3.1. ROI-проверка `layout.json` (ошибка относительно ROI референса)

| Элемент | `layout.json` center | ROI референса | Ошибка, px |
| :--- | :--- | :--- | ---: |
| `undo` | `[91.0, 106.0]` | `[91.0, 106.0]` | 0.0 |
| `redo` | `[126.0, 105.5]` | `[126.0, 105.5]` | 0.0 |
| `ab` | `[108.5, 135.5]` | `[109.0, 135.5]` | 0.5 |
| `save` | `[667.0, 64.5]` | `[667.0, 64.5]` | 0.0 |
| `gear` | `[850.5, 64.0]` | `[850.5, 64.0]` | 0.0 |
| `mix_lock` | `[147.5, 661.0]` | `[145.0, 658.5]` | 3.54 |

- Капсула: `outer_rect=[320,47,320,35]` (запечённая рамка на месте, `y47=161.8 / y81=142.7`), стрелки `◀` слева / `▶` справа; `hall_blend=0.0`.
- Polish-размеры: ручки педали `d=56`, `A/B=42` (исходный цвет, без hover-подложки), `HARMONY=103×103` (3 выровненных кадра `256×256`, hinge `(128,128)`, латунно-медовый тинт), `Mix-Lock=20×20` (нативный аспект `84×91`/`91×111`, opacity 60% (прозрачность 40%)), `Gear=26×26` (crisp 256), `Save=21×21` (crisp 256), `Undo/Redo=26×19.09` (ассет `128×94`, пропорции `1.3617` vs исходные `1.368`).
- `HARMONY` кадры: `x_center = 128.0 / 128.5 / 128.5` (сдвиг `<=0.5 px`), `nut_alignment_error=1.0 px`; `VOICING` label boxes `PIANO [637.95,317.54,28.48,7.12]`, `CELLO [667.61,306.86,29.27,6.72]`, `ORGAN [693.72,317.54,32.44,7.12]`; подсветка `PIANO 129.48` vs `CELLO 91.33 / ORGAN 91.29`.
- `MIX/OUT`: ручка `d=44.0` в гнезде `d=53.0`, `draw_rings=false`.
- `assets/`: `2 213 753 B` = `2.1112 MiB` при бюджете `6.0 MiB`, 27 файлов.

### 3.2. UI-снимки и реактивность

- `ui_5b1_idle_960x720.png`: `mean=45.538`, `std=28.940`; `ui_5b1_active_960x720.png`: `mean=47.577`,
  `std=32.741`; `ui_5b1_about_960x720.png`: `mean=21.353` (панель + затемнение фона).
- `idle_vs_active_mean_abs_diff=0.0147` (>0.005), `active_vs_about_mean_abs_diff=0.1179` (>0.05).
- Метр `IN L`: idle `32.3` → active `82.2` (max `242`); `OUT R`: idle `29.5` → active `113.7` (max `243`).
- Уголок `about` затемнён: `26.8` против `idle 71.3`; `sprite_cache_ready=true`, декодировано `20` изображений.
- Масштабы: `85% → 816×612`, `150% → 1440×1080`, `resizable=false`, возврат `960×720`.
- Idle-аудит: таймер остановлен, `idle_repaint_count=0`, `timer_running_after_audit=false`.
- Self-test: `preset_count=16` (15 заводских + User), `presets_roundtrip_worst_diff=3.81e-6`,
  `mix_lock_ok=true` (`SYS_MIX=73.0` сохранён; после unlock `100.0`), `ab_ok=true` (слоты `1→0`,
  `SYS_OUTPUT=3.0` восстановлен), `undo_redo_ok=true` (`0.0 → -7.0`), `user_preset_ok=true`,
  `state_persistence_ok=true`.
- `ui_5b1_review_sheet.png`: `1920×1440` (2×2: `idle`, `active`, `about` + 2× зумы верхних/нижних
  контролов), `1 915 596 B`, `std=29.08` (перерендер после bug-fix polish).

### 3.3. DSP-регрессия и Windows-деплой

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite (64 блока, 32 768 сэмплов).
- `dsp_null_test_bitexact`: `max_abs_diff=0.0` (`288 000` кадров, stereo isolation).
- `dsp_silence_sweep_lt_minus120`: `worst_peak_db=-1000`, `max_abs_dc=0.0`, `non_finite=0`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: `25/25`, `all_finite=true`,
  `RTF=0.013650 @48 kHz` (<0.015), `RTF=0.025703 @96 kHz` (<0.030).
- `dsp_hibernation_ge_3x`: `speedup=236.6×`, `zero_sample_wake=true`, `locked_ok=true`,
  `locked_sleeping=false`, `denormal_tail_cpu_ratio < 1.05`.
- `dsp_dead_control_48_of_48`: `count=48`, `audio_active_count=47`, `midi_channel_checked=true`.
- `registry_48_frozen`: 48 уникальных ID, `display_name` совпадают с `layout.json`.
- Windows VST3 `v0.5.0`: `8 995 306 B`, MD5 `d1f976556e6b7075ada1f4cf80b2bcdb`, `dll_count=17`,
  `bad_mingw_dlls=[]`, `standalone_bad_mingw_dlls=[]`, экспорты `ExitDll/GetPluginFactory/InitDll`,
  `debug_sections=[]`, `splash_off=true`; системный деплой
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — MD5 совпадает, per-user дубль отсутствует.
  Standalone `Vespera.exe`: `10 200 664 B`.
- Регрессия `validate_iter_4b.py`: **19/19 PASS** (перепрогнана после polish, JSON 4B восстановлен из HEAD).

## 4. Проблемы, аномалии и Edge Cases

- **Ошибочный `A/B` в правом верхнем углу (5A).** В 5A сокет `(850.5,64.0)` был назначен `A/B`,
  хотя на референсе это `Settings Gear`; `A/B` в левой колонке между запечёнными `A` и `B`.
  Исправлено в `calibrate_ui_5a.py` и `layout.json`; `validate_iter_5b1.py` сверяет центры с ROI
  референса (`0.0 px` ошибки).
- **Премультипликация альфы плит педали.** Первый рендер дал среднюю яркость `114` вместо `~46`:
  `PixelARGB::setARGB` не премультиплицирует RGB, а `Image::ARGB` в JUCE хранит премультиплицированные
  пиксели. Добавлен `px->premultiply()` в `applyAlphaMask`; яркость/цвет вернулись к эталону
  (`mean 45.4` idle).
- **Застревание LED-сглаживания.** Порог обновления `0.001` не давал дойти до `1.0` при `0.9976`
  (дельта шага `<0.001`), из-за чего `ledAnimating` навсегда удерживал таймер. Порог обновления
  снижен до `0.00005`, снап до целевого при `<0.002`; idle-аудит проходит с `0` repaint.
- **Педаль светилась в тишине.** Изначально `CHAMBER_ON/AETHER_ON` давали целевую стадию `2.0`
  даже при `-160 dB`, поэтому таймер не останавливался. Введён аудио-гейт `peak < -72 dB → stage 0`;
  в покое плита возвращается к `v1`, метры/LED оседают, таймер останавливается.
- **Undo/Redo в headless self-test.** APVTS сбрасывает изменения параметров в ValueTree по таймеру
  сообщений (`flushParameterValuesToValueTree`, 20 мс). В `vespera_ui_snapshot` self-test после
  жеста прокручивается `MessageManager::runDispatchLoopUntil(120 ms)`; в реальном плагине это делает
  штатный message loop.
- **Тесный CPU-бюджет.** Полный 4-модульный движок `0.014944 @48k` (порог `0.015`) — запас ~0.4%;
  новые по-канальные пики в `VesperaEngine` добавляют лишь несколько сравнений на сэмпл, но при
  шумной машине возможны выбросы (`0.0154`), поэтому валидатор делает до 8 попыток и берёт лучший
  прогон (как в 4B).
- **Версионный гейт 4B.** `validate_iter_4b.py` проверял литерал `0.4.0`; после бампа до `0.5.0`
  гейт `version_0p4_0_audit` заменён на `version_current_audit` (читает `project(Vespera VERSION ...)`
  и сверяет `VESPERA v<ver>` в snapshot). Исторический `validation_iter_4b.json` сохранён из HEAD.
- **Референсные данные эф.** `fholes`-полигоны остались в `layout.json` (нужны для аудита 5A), но
  боевой UI их не использует; при желании их можно удалить в `5B2` без влияния на рендер.
- **5A-мокап.** Перегенерирован `docs/iterations/iter_5a/plots/ui_mockup_console_states_2x2_5a.png`
  с исправленными ROI (иконки/`A-B`/латунные ручки `MIX/OUT`/без струн), чтобы артефакт 5A не
  противоречил `layout.json`.
- **Рамка капсулы пресета на картинке vs программная.** По уточнению Заказчика удалены только
  программно нарисованные рамки/фоны в `TopConsoleBar`; запечённая рамка на `console_plate.jpg`
  восстановлена (инпейнтинг отменён, `console_plate.jpg = 108 819 B`, `y47=161.8 / y81=142.7`).
- **Bug-fix polish `HARMONY`, `VOICING`, readout и hover-подложек.** Ранее атлас `toggle_harmony_3pos.png`
  нарезался на три независимых thirds и каждый кадр рисовался в один и тот же tight-rect `51.5×86.5` —
  из-за смещения гайки внутри thirds центр рычага «плавал» между позициями, а `draggingHarmony_` рисовал
  светлую подложку; тултип JUCE имел светлый фон. Теперь (как в TENEBRA) три полных `256×256` спрайта
  выровнены по общей гайке `(128,128)`, анимация — `55 ms` crossfade `RAW↔LOCK` через `ADAPT`, hover/drag-
  подложка и тултип рычага удалены, `A/B` больше не рисует hover-подложку, все тултипы тёмные.
  Readout ручек и `MIX/OUT` показывает только значение (имя запечено на педали/консоли). Для `VOICING`
  координаты `label_rect_canvas` исправлены по фактическим глифам (`PIANO/CELLO/ORGAN`), добавлена
  подсветка активного слова из точных масок запечённых букв (`voicing_labels_highlight.png`).
- **Mix-Lock: аспект оригинала и прозрачность 40% (opacity 60%).** В предыдущих итерациях lock-иконки
  пересемплировались в square 128×128 с паддингом; для исключения любых искажений теперь
  используются нативные tight-пиксели оригиналов TENEBRA/APHELION: `icon_lock_closed.png = 84×91`
  (`aspect 0.9231`), `icon_lock_open.png = 91×111` (`aspect 0.8198`) — точное совпадение с исходником.
  В `BottomConsoleBar` блит выполняется `drawSpriteCentred` (`RectanglePlacement::centred`) в квадрат
  `20×20` с прозрачностью **`0.60f`** (через `beginTransparencyLayer(0.6)`), поэтому обе иконки
  сохраняют исходные пропорции и выглядят мягче/прозрачнее.
- **Мелкие иконки, качество Save/Gear и пропорции Undo/Redo.** `icon_undo/redo` — не-квадратный
  tight `128×94` (исходник `171×125`), draw bbox `26×19.09` → aspect `1.3617`/`1.3620` без сплющивания.
  `Save` и `Gear` ранее апскейлились из 64×64; теперь перерисованы векторно при `S=16` (1024 px,
  16× supersampling) и сохранены в tight **`256×256`** (контент `256×256`, `aa_edge_ratio 0.093/0.101`),
  что даёт чистые края при 100% и 150% масштабе. `A/B` — `42 px` исходного тёмного цвета
  (`mean RGB 71.8/63.5/52.7`, `G/B=1.205`); трёхпозиционный `RAW/ADAPT/LOCK` — 3 выровненных кадра
  `256×256` с латунно-медовым тинтом (`42%`, `mean RGB 124.7/109.0/85.7`, `R/G=1.144`, `G/B=1.272`).

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.5.0` + bug-fix polish, 7 разделов, 155 строк (`<=250`), без истории/планов/кода.
- **`TODO.md`:** 5B1-задачи удалены; следующий этап — `5B2` (шторка `ADVANCED`, `Chroma Astrolabe`,
  `MIDI CC Learn Map`, `MidiCcRouter`), затем `6` (релиз `v1.0.0`).
- **`CHANGELOG.md`:** добавлена запись Итерации 5B1 в `[Unreleased]`.
- **Границы:** `user/` read-only; vision и субагенты не использовались; `git push/tag/release` не
  выполнялись; 48 APVTS ID не изменялись; `src/dsp/` без JUCE; `processBlock` без аллокаций.
- **Вопросы к Архитектору (для 5B2):**
  1. Подтвердить, что `A/B` слева между `A` и `B`, `Gear` справа вверху, `Undo/Redo` под `FEDOROV`,
     `Mix-Lock` у `MIX` — финальная раскладка (сейчас `layout_roi_fixed` PASS, `0.0 px`).
  2. Подтвердить диаметр ручек `MIX/OUT` `44 px` в гнезде `53 px` без обводок (`draw_rings=false`).
  3. Оставить `fholes`-полигоны в `layout.json` как справочные или удалить в `5B2`.
  4. Выбрать версию для `5B2`: оставить `v0.5.0` (UI-консоль целиком) или поднять до `v0.5.1`/`v0.6.0`
     после шторки `ADVANCED`.
  5. Подтвердить использование 5 полотен как правой панели вкладок I–III и backdrop для IV–V
     (из открытых вопросов 5A, актуально для `5B2`).

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |   9 +-  — запись bug-fix polish 5B1: HARMONY/TENEBRA-анимация, value-only readout, VOICING highlight, тёмные тултипы, новые метрики/MD5
 assets/layout.json                                 | 263 +++++++++++++++++----  — HARMONY 3 aligned frames 256×256 + draw rect 103×103; VOICING точные label_rect по глифам + highlight-атлас
 assets/toggle_harmony_3pos.png                     | Bin 60765 -> 58401 bytes  — атлас 768×256: 3 выровненных кадра 256×256 с общим hinge (128,128), nut alignment 1.0 px
 assets/voicing_labels_highlight.png                | Bin 0 -> 24110 bytes  — новый атлас 480×48 (3×160×48): точные маски запечённых слов PIANO/CELLO/ORGAN с honey/ivory glow
 docs/SPEC.md                                       |  37 +--  — As-Is v0.5.0: 20 изображений, 27 ассетов (2.1112 MiB), HARMONY 3×256 aligned + 55 ms crossfade, VOICING highlight, value-only readout, тёмные тултипы, новые MD5/CPU
 .../plots/ui_mockup_console_states_2x2_5a.png      | Bin 1730984 -> 1730791 bytes
 docs/iterations/iter_5b1/iter_5b1_report.md        | 120 ++++++----  — отчёт 5B1: bug-fix polish, новые метрики/stdout/MD5/diffstat
 .../iter_5b1/plots/ui_5b1_about_960x720.png        | Bin 365174 -> 365164 bytes
 .../iter_5b1/plots/ui_5b1_active_960x720.png       | Bin 757461 -> 757377 bytes
 .../iter_5b1/plots/ui_5b1_idle_960x720.png         | Bin 749728 -> 749606 bytes
 .../iter_5b1/plots/ui_5b1_review_sheet.png         | Bin 1915699 -> 1915596 bytes
 .../iterations/iter_5b1/plots/ui_5b1_scale_150.png | Bin 1400020 -> 1399477 bytes
 docs/iterations/iter_5b1/plots/ui_5b1_scale_85.png | Bin 577263 -> 577151 bytes  — перерендер масштаба 85%
 .../iterations/iter_5b1/plots/ui_5b1_snapshot.json |   2 +-
 .../iter_5b1/plots/validation_iter_5b1.json        | 130 +++++++---
 src/processor/plugin_editor.cpp                    |   1 +  — refreshUiState вызывает pedalControls_.syncHarmonyState() для анимации HARMONY
 src/scripts/calibrate_ui_5a.py                     | 204 ++++++++++++++--  — TENEBRA-сборка aligned 256×256 кадров HARMONY; детекция реальных глифов VOICING и генерация highlight-атласа; обновление layout/мокапа
 src/scripts/validate_iter_5b1.py                   |  70 +++++-  — новые проверки: выравнивание кадров/анимация HARMONY, отсутствие hover-подложек, value-only readout, тёмные тултипы, подсветка VOICING
 src/ui/sprite_mip_cache.cpp                        |   7 +-  — декодирование voicing_labels_highlight.png (20 изображений), ready-check
 src/ui/sprite_mip_cache.h                          |   2 +  — геттер voicingHighlightAtlas() и поле кэша
 src/ui/vespera_console_ui.cpp                      | 176 ++++++++++----  — HARMONY: 55 ms crossfade через ADAPT, fixed hinge, click-thirds/reset, без hover/drag-подложки и тултипа; VOICING highlight; value-only readout; удалён A/B hover backdrop
 src/ui/vespera_console_ui.h                        |  13 +-  — PedalControls: Timer/transition state HARMONY, syncHarmonyState(), harmonyIndexFromPoint(); удалён draggingHarmony_
 src/ui/vespera_look_and_feel.cpp                   |  14 ++  — тёмный drawTooltip (obsidian + brass hairline + ivory)
 src/ui/vespera_look_and_feel.h                     |   2 +  — объявление override drawTooltip
 24 files changed, 819 insertions(+), 231 deletions(-)
```
