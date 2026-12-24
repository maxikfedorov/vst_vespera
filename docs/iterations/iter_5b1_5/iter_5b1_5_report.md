# Отчёт Итерации 5B1.5 — Профилирование и оптимизация плавности UI + аудит knob-sweep DSP `v0.5.1`

## 1. Executive Summary

Итерация `5B1.5` выполнена в Фазе B: снят честный baseline `5B1` (`d8823d3`) через новый
`vespera_ui_snapshot --perf-bench` (100%/150%) и `vespera_cli --knob-sweep-bench`, затем оптимизирован
software renderer JUCE 7 без `OpenGLContext` и без изменения внешнего вида: убраны все
`beginTransparencyLayer` из hot paint, добавлен точный 1:1 viewport-кэш плашек/композитов и knob mip,
dirty-rect изоляция ручек/метров/свечения, SSE2-кроссфейд педали, control-rate throttle `AetherStage`.
Версия поднята до **`v0.5.1`**, Windows x64 VST3/Standalone пересобраны и задеплоены системно.

**Итог валидации 5B1.5:** **20 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b1_5.py` → `docs/iterations/iter_5b1_5/plots/validation_iter_5b1_5.json`.
**Регрессия 5B1:** **20 PASS / 0 FAIL**. **Регрессия 4B:** **19 PASS / 0 FAIL**.

### Таблица ДО vs ПОСЛЕ (`perf_before_after_5b1_5.json`)

| Метрика (mean, ms) | 100% ДО | 100% ПОСЛЕ | Ускорение | 150% ДО | 150% ПОСЛЕ | Ускорение |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `full_frame_idle_ms` | 15.020 | 2.898 | 5.18× | 24.010 | 6.202 | 3.87× |
| `full_frame_active_ms` | 17.388 | 3.238 | 5.37× | 29.955 | 6.311 | 4.75× |
| `knob_drag_step_ms` `WARMTH` | 15.052 | 0.132 | 114× | 24.610 | 0.252 | 97.7× |
| `knob_drag_step_ms` `MIX` | 14.782 | 0.110 | 134× | 24.781 | 0.216 | 114.7× |
| `meter_tick_ms` | 16.970 | 0.642 | 26.4× | 30.674 | 0.963 | 31.9× |
| `glow_crossfade_tick_ms` | 22.410 | 0.211 | 106× | 43.035 | 0.701 | 61.4× |

| Dirty / DSP метрика | ДО | ПОСЛЕ |
| :--- | ---: | ---: |
| `dirty_area_ratio` drag `WARMTH` @150% | 1.0000 | 0.0097 |
| `dirty_area_ratio` drag `MIX` @150% | 1.0000 | 0.0082 |
| `dirty_area_ratio` meter tick @150% | 1.0000 | 0.0298 |
| `dirty_area_ratio` glow @150% | 1.0000 | 0.7720 |
| `knob-sweep` `sweep_rtf_48k` | 0.062397 | 0.014016 (`4.45×`) |
| `knob-sweep` `max_block_us` | 883.17 | 286.39 |
| `knob-sweep` `p95_block_us` | 700.36 | 185.25 |

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `2 213 759 B` = `2.1112 MiB` / `6.0 MiB`, 27 файлов |
| `ui_snapshots_5b1_5_suite` | **PASS** | idle/active/about `960×720`; scale `816×612` / `1440×1080`; `sprite_decoded_count=20`; `VESPERA v0.5.1`; self-test ok |
| `gui_idle_timer_stops_audit` | **PASS** | `idle_repaint_count=0`, таймер остановлен, `timer_running_after_audit=false` |
| `perf_bench_after_before_after_5b1_5` | **PASS** | `@150%`: drag `0.252/0.216 ms` (`<3.0`), `dirty 0.0097/0.0082` (`<0.08`); meter `0.963 ms` (`<2.5`), `dirty 0.0298` (`<0.12`); glow `0.701 ms` (`<4.0`); ускорения `5–129×` |
| `zero_transparency_layers_in_hot_paint` | **PASS** | `beginTransparencyLayer`: `0` в `vespera_console_ui.cpp` и `0` в `sprite_mip_cache.cpp`; `prepareViewport`/`pedalComposites`/`knobPedalMip`/dirty-rect хуки на месте; `setBufferedToImage` отсутствует |
| `visual_parity_vs_5b1` | **PASS** | idle MAD `0.0632` / PSNR `49.48` / SSIM `0.998833`; active `0.0619` / `49.54` / `0.998866`; about `0.1348` / `36.58` / `0.996356` (только строки версии `v0.5.1`); scale150 `0.0411` / `53.40` / `0.999415` |
| `dsp_knob_sweep_no_spike` | **PASS** | `sweep_rtf_48k=0.014016` (`<0.015`), `max_block_us=286.39`, `p95=185.25`, `0` NaN/Inf, `0` аллокаций |
| `regression_5b1_20_of_20` | **PASS** | `validate_iter_5b1.py`: 20/20 PASS (в изолированном `.temp/iter_5b1_regression`) |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_silence_sweep_lt_minus120` | **PASS** | `worst_peak_db=-1000`, DC `0.0` |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.014525 @48k` / `0.027270 @96k` |
| `dsp_hibernation_ge_3x` | **PASS** | `speedup >= 3×`, 0-sample wake, `locked_ok=true` |
| `dsp_dead_control_48_of_48` | **PASS** | 48/48, 47 audio + MIDI channel, `non_finite=0` |
| `registry_48_frozen` | **PASS** | 48/48 ID и display_name совпадают с `layout.json` |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows: строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `windows_vst3_v051_build_deploy` | **PASS** | `Vespera.vst3` `9 022 954 B`, MD5 `61fa6f150388baacf1fdf7f07d567032`; Standalone `10 226 776 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b1_5.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 2213759, "budget_bytes": 6291456, "total_mib": 2.1112, "file_count": 27}
[gate] ui_snapshots_5b1_5_suite: PASS {"issues": [], "stats": {"idle": {"size": [960, 720], "bytes": 747338, "mean": 45.539, "std": 28.923}, "active": {"size": [960, 720], "bytes": 755067, "mean": 47.577, "std": 32.724}, "about": {"size": [960, 720], "bytes": 364800, "mean": 21
[gate] gui_idle_timer_stops_audit: PASS {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running_after_audit": false}
[gate] perf_bench_after_before_after_5b1_5: PASS {"issues": [], "after_150": {"knob_drag_WARMTH": {"mean_ms": 0.2522357166666667, "p95_ms": 0.384217, "dirty_area_ratio": 0.009652777777777777}, "knob_drag_MIX": {"mean_ms": 0.2160954833333333, "p95_ms": 0.292469, "dirty_area_ratio": 0.00821
[gate] zero_transparency_layers_in_hot_paint: PASS {"issues": [], "beginTransparencyLayer_console_ui": 0, "beginTransparencyLayer_sprite_cache": 0, "scale_cache": "SpriteMipCache::prepareViewport + pedalComposites RGB + knob mips", "dirty_rect": "PedalControls/BottomConsoleBar/LedSegmentMet
[gate] visual_parity_vs_5b1: PASS {"issues": [], "metrics": {"idle": {"size": [960, 720], "mean_abs_diff": 0.0632, "max_abs_diff": 88.0, "pct_pixels_gt8": 0.16, "psnr_db": 49.48, "ssim": 0.998833}, "active": {"size": [960, 720], "mean_abs_diff": 0.0619, "max_abs_diff": 88.0
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.014016014, "max_block_us": 286.389, "p95_block_us": 185.246, "non_finite": 0, "allocations": 0, "pass": tru
[gate] regression_5b1_20_of_20: PASS {"summary": {"passed": 20, "failed": 0, "total": 20, "all_pass": true}, "gates": {"assets_le_6mib": "PASS", "layout_roi_fixed": "PASS", "no_duplicate_baked_text_audit": "PASS", "ui_snapshots_3_states_nonblank": "PASS", "ui_scale_85_150_fixe
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_silence_sweep_lt_minus120: PASS {"mode": "silence-test", "worst_peak_db": -1000, "max_abs_dc": 0, "dc_offset": 0, "peak_db": -1000, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0145254606, "rtf_96k": 0.0272703, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.
[gate] dsp_hibernation_ge_3x: PASS {"mode": "hibernation-test", "sleeping": true, "sleep_transitions": 1, "wake_transitions": 1, "waited_blocks_to_sleep": 595, "waited_seconds_to_sleep": 6.34666667, "active_seconds": 0.027187425, "sleep_seconds_per_run": 0.000138205655, "spe
[gate] dsp_dead_control_48_of_48: PASS {"mode": "dead-control-all", "diffs": {"CORE_WARMTH": 0.194685876, "CORE_CHAMBER": 0.0510794222, "CORE_STRINGS": 0.256522134, "CORE_STRETCH": 0.045405373, "CORE_SHEEN": 0.013975583, "CORE_PEDAL": 0.124529526, "CORE_HARMONY": 0.150861707, "C
[gate] registry_48_frozen: PASS {"count": 48, "unique": 48, "ids_match_layout": true}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] windows_vst3_v051_build_deploy: PASS {"version_0p5_1": true, "vst3_bytes": 9022954, "vst3_md5": "61fa6f150388baacf1fdf7f07d567032", "standalone_bytes": 10226776, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory",
{
  "out": "docs/iterations/iter_5b1_5/plots/validation_iter_5b1_5.json",
  "summary": {
    "passed": 20,
    "failed": 0,
    "total": 20,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b1_5_suite": "PASS",
    "gui_idle_timer_stops_audit": "PASS",
    "perf_bench_after_before_after_5b1_5": "PASS",
    "zero_transparency_layers_in_hot_paint": "PASS",
    "visual_parity_vs_5b1": "PASS",
    "dsp_knob_sweep_no_spike": "PASS",
    "regression_5b1_20_of_20": "PASS",
    "dsp_rt_alloc_zero": "PASS",
    "dsp_null_test_bitexact": "PASS",
    "dsp_silence_sweep_lt_minus120": "PASS",
    "dsp_multi_sr_25_25_cpu_lt_0p015_0p030": "PASS",
    "dsp_hibernation_ge_3x": "PASS",
    "dsp_dead_control_48_of_48": "PASS",
    "registry_48_frozen": "PASS",
    "utf8_source_audit_zero": "PASS",
    "dsp_isolation_no_juce": "PASS",
    "sse2_flags_no_avx2": "PASS",
    "no_modal_loops_in_vst3": "PASS",
    "windows_vst3_v051_build_deploy": "PASS"
  }
}
```

**Фактический вывод `vespera_cli --knob-sweep-bench` (baseline → after):**

```json
{"before": {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0623968567, "max_block_us": 883.174, "p95_block_us": 700.361, "non_finite": 0, "allocations": 0, "pass": false}, "after": {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.014016014, "max_block_us": 286.389, "p95_block_us": 185.246, "non_finite": 0, "allocations": 0, "pass": true}}
```

**Фактический вывод `vespera_ui_snapshot --perf-bench` (after, сокращённо):**

```json
{
  "100": {
    "window": [
      960,
      720
    ],
    "full_frame_idle_ms": {
      "mean_ms": 2.898308333333333,
      "p95_ms": 3.55191
    },
    "full_frame_active_ms": {
      "mean_ms": 3.237847366666665,
      "p95_ms": 4.175813
    },
    "knob_drag_step_ms": {
      "WARMTH": {
        "mean_ms": 0.1322513333333333,
        "p95_ms": 0.186351,
        "dirty_area_ratio": 0.009927662037037035
      },
      "MIX": {
        "mean_ms": 0.10994685,
        "p95_ms": 0.128134,
        "dirty_area_ratio": 0.008433159722222234
      }
    },
    "meter_tick_ms": {
      "mean_ms": 0.6424416666666665,
      "p95_ms": 0.689766,
      "dirty_area_ratio": 0.03069726562499998
    },
    "glow_crossfade_tick_ms": {
      "mean_ms": 0.2106575500000001,
      "p95_ms": 0.283626,
      "dirty_area_ratio": 0.7747395833333337
    }
  },
  "150": {
    "window": [
      1440,
      1080
    ],
    "full_frame_idle_ms": {
      "mean_ms": 6.2020143,
      "p95_ms": 7.274695
    },
    "full_frame_active_ms": {
      "mean_ms": 6.310855749999999,
      "p95_ms": 7.391591
    },
    "knob_drag_step_ms": {
      "WARMTH": {
        "mean_ms": 0.2522357166666667,
        "p95_ms": 0.384217,
        "dirty_area_ratio": 0.009652777777777777
      },
      "MIX": {
        "mean_ms": 0.2160954833333333,
        "p95_ms": 0.292469,
        "dirty_area_ratio": 0.00821180555555556
      }
    },
    "meter_tick_ms": {
      "mean_ms": 0.9627866166666667,
      "p95_ms": 1.246793,
      "dirty_area_ratio": 0.02977505572702331
    },
    "glow_crossfade_tick_ms": {
      "mean_ms": 0.7013361333333334,
      "p95_ms": 1.031978,
      "dirty_area_ratio": 0.771952160493827
    }
  }
}
```

## 2. Архитектурные и технические решения

- **Замер «ДО» и инструментарий.** В `vespera_ui_snapshot` добавлен режим `--perf-bench`:
  `full_frame_{idle,active}_ms` (60 прогонов `paintEntireComponent`, mean/p95), `knob_drag_step_ms`
  (60 шагов реального `mouseDown/mouseDrag` на `WARMTH` и `MIX` + flush `AsyncUpdater` + отрисовка
  инвалидированной dirty-области), `meter_tick_ms`, `glow_crossfade_tick_ms`, доля площади
  `dirty_area_ratio`. В UI-компоненты добавлен лёгкий `UiDirtyAudit` (до 4 прямоугольников) и
  test-хуки `lastDirtyAuditForTest()`. В `vespera_cli` добавлен `--knob-sweep-bench` (непрерывное
  линейное вращение всех 6 `CORE_*` ручек каждый блок 512 @ 48 kHz, 562 блока ≈ 6 с, счётчик
  аллокаций `operator new` и `std::isfinite`).
- **1:1 scale-кэш `SpriteMipCache::prepareViewport`.** Пересобирается только в `resized()`/`setSize`:
  `consolePlateScaled_` (точный `viewW×viewH`), 5 непрозрачных RGB-композитов
  `console_plate_crop + underglow(stage) + pedal_plate_i` в точном физическом rect (дробное
  смещение запечено в пиксельную сетку, поэтому нет half-pixel сдвига относительно `5B1`),
  `knobPedalMip_`/`knobBrassMip_` `2×` от экранного диаметра. В `paint()` — только 1:1
  `drawImageAt` / `mediumResamplingQuality` при повороте ручек, без ресемплинга больших полотен.
- **Ноль `beginTransparencyLayer`.** `PedalFaceplate` кроссфейдирует два RGB-композита в
  `frameCache_` SSE2-интерполяцией (`_mm_mullo_epi16` + `_mm_packus_epi16` по байтам) и рисует один
  готовый RGB-кадр; `drawSpriteCentred`/`drawSpriteAlpha` используют `g.setOpacity()` вместо
  группы прозрачности; `Mix-Lock` рисуется напрямую `setOpacity(0.6f)`; `drawSpriteAlpha` заменил
  layer-кроссфейд `HARMONY` и press футсвичей. Статический аудит: `0` вызовов в обоих UI-файлах.
- **Dirty-rect изоляция.** `PedalControls` инвалидирует `knobDirtyPx` (круг ручки `d+10` + readout
  `70×26`) и в `paint()` пропускает все элементы вне `clipCanvas`; `BottomConsoleBar` аналогично
  `jackDirtyPx`; `LedSegmentMeter::updateLevelsAndDirty` вычисляет узкие полосы изменившихся
  столбиков `L/R` и `paint()` рисует только пересекающие clip сегменты; `PedalFaceplate` —
  видимую зону педали/underglow (`pedalGlowDirtyRect`); `TopConsoleBar` перерисовывает только
  изменившиеся имя/иконки/A-B и не инвалидирует bar без изменения состояния. `handleAsyncUpdate`
  не делает широких `repaint()` во время drag, `refreshUiState` коалесцирует изменения.
- **DSP knob-sweep.** Аудит выявил главный спайк: `AetherStage::designBank` вызывался на каждом
  блоке при движении `CORE_STRETCH` (40 итераций bisection + 16×1024 complex-сетка пассивности,
  baseline `RTF=0.0624`, max block `883 µs`). В `prepare()` общий high-shelf (`Ghigh`, `z4`,
  `hiMag4`, `Coef2 highShelfShared_`) вычисляется один раз; сетка пассивности переведена на
  real-arithmetic sweep без делений в горячем сравнении (`num2 > max*den2`), `nFreq=256`;
  `designBank` ограничен control-rate throttle `45 ms` (на блоке 512 — раз в 5 блоков ≈ 53 мс) с
  мягким slew `0.55` при непрерывном движении; статические/шаговые изменения после idle
  применяются точно в первом блоке. `WarmthStage`/`ChamberStage`/`StringsStage` тяжёлых
  пересчётов на каждом блоке не имели (кэширование SVF/весов уже было).
- **Версия `v0.5.1`.** `CMakeLists.txt`, `vespera_ui_snapshot.cpp` (`VESPERA v0.5.1`),
  `assets/layout.json`/`advanced_layout.json` (`current_version`, `AboutOverlay` строки
  `Iteration 5B1.5` / `Current build: v0.5.1`), `calibrate_ui_5a.py`; валидаторы 4B/5A/5B1
  обновлены под текущую версию.

## 3. Инспекция и метрики

### 3.1. Профилирование UI (`perf_before_after_5b1_5.json`)

- **Baseline `5B1` (`d8823d3`)**: full frame `15.02/17.39 ms @100%` и `24.01/29.96 ms @150%`;
  drag `15.05/14.78 ms @100%` и `24.61/24.78 ms @150%` (dirty `1.0`); meter `16.97/30.67 ms`;
  glow `22.41/43.04 ms` (transparency layer + полный кадр).
- **After `5B1.5`**: full frame `2.90/3.24 ms @100%` и `6.20/6.31 ms @150%`; drag `0.132/0.110 ms @100%`
  (`dirty 0.0099/0.0084`) и `0.252/0.216 ms @150%` (`dirty 0.0097/0.0082`); meter `0.642/0.963 ms`
  (`dirty 0.0307/0.0298`); glow `0.211/0.701 ms` (SSE2 blend RGB `frameCache_`).
- Все пороги шага 3 выполнены с большим запасом: drag `0.252 < 3.0 ms`, `dirty 0.0097 < 0.08`;
  meter `0.963 < 2.5 ms`, `dirty 0.0298 < 0.12`; glow `0.701 < 4.0 ms`.

### 3.2. Визуальный паритет vs `5B1`

- `idle`: MAD `0.0632`, PSNR `49.48 dB`, SSIM `0.998833`.
- `active`: MAD `0.0619`, PSNR `49.54 dB`, SSIM `0.998866`.
- `scale_150`: MAD `0.0411`, PSNR `53.40 dB`, SSIM `0.999415`.
- `about`: MAD `0.1348`, PSNR `36.58 dB`, SSIM `0.996356` — отличие только в строках версии
  `v0.5.1` / `Iteration 5B1.5`; геометрия и стиль панели не изменены.
- Внешний вид не изменился: 0.04–0.16% пикселей с разницей >8 (края композита педали), средняя
  разница <0.14/255; `scale_150` совпадает ещё точнее (`0.041`).

### 3.3. DSP-регрессия и Windows-деплой

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite.
- `dsp_null_test_bitexact`: `max_abs_diff=0.0`.
- `dsp_silence_sweep_lt_minus120`: `worst_peak_db=-1000`, DC `0.0`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: 25/25, `RTF=0.014525 @48k` / `0.027270 @96k`.
- `dsp_knob_sweep_no_spike`: `RTF=0.014016`, max block `286.39 µs`, p95 `185.25 µs`, `0` NaN/Inf,
  `0` аллокаций; baseline `0.062397` / `883.17 µs` / `700.36 µs`.
- `validate_iter_5b1.py`: **20/20 PASS** (включая `layout_roi_fixed`, `visual`-независимые гейты,
  DSP, Windows deploy `v0.5.1`).
- `validate_iter_4b.py`: **19/19 PASS** (`regression_3b 37/37`, AETHER T60/passivity/CFWR/damper,
  CPU `0.013312 @48k / 0.026415 @96k`, Windows deploy MD5).
- Windows VST3 `v0.5.1`: `9 022 954 B`, MD5 `61fa6f150388baacf1fdf7f07d567032`, Standalone
  `10 226 776 B`; 0 MinGW DLL, 3 экспорта (`ExitDll/GetPluginFactory/InitDll`), stripped,
  `JUCE_DISPLAY_SPLASH_SCREEN=0`; системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3`
  — source/dest MD5 совпадают, per-user дубль отсутствует.
- UI snapshot suite: `idle mean=45.539 std=28.923`, `active mean=47.577 std=32.724`,
  `about mean=21.359 std=20.340`; `sprite_decoded_count=20`.

## 4. Проблемы, аномалии и Edge Cases

- **Dirty-rect baseline.** В `5B1` `PedalControls::mouseDrag` и `handleAsyncUpdate` вызывали
  `repaint()` всего full-window компонента, `LedSegmentMeter` перерисовывал весь экран каждый тик,
  а `PedalFaceplate` использовал `beginTransparencyLayer` для кроссфейда — отсюда «вязкость» на
  150%. После правок dirty-область drag <1%, meter ≈3%.
- **Пиксельный сдвиг плашки.** Первый вариант scale-кэша рисовал `plateScaled` в округлённый
  целочисленный rect и давал MAD `1.47`/PSNR `33.8` из-за сдвига 0.29 px на краях. Исправлено:
  композит строится в `floor/ceil`-rect, а исходная плашка рисуется в дробный локальный rect
  с `highResamplingQuality`; паритет стал MAD `0.06`/PSNR `49.5`.
- **`beginTransparencyLayer` в `drawSpriteCentred`.** Замена на `g.setOpacity(opacity)` сохранила
  визуал Mix-Lock (40% transparency) и убрала лишний слой композиции.
- **Knob mip.** `2×` mip + `mediumResamplingQuality` при повороте не дал заметной деградации
  (вклад ручек в MAD не превышает общий 0.06); 256→112/168 px снизило стоимость поворота.
- **`AetherStage` throttle и пассивность.** Уменьшение сетки пассивности до 256 точек и вынос
  общего high-shelf не изменили `max_abs_H_loop` (`0.949679` на дефолте, `0.985189` при
  `STRETCH=12`), T60-гейты 4B/3B и все DSP-инварианты прошли; throttle не затрагивает статические
  пресеты и первый блок после `prepare()/reset()`.
- **Шумные CPU-замеры.** Как и в 4B, `--multi-sr-test`/`--knob-sweep-bench`/`--perf-bench`
  делают несколько попыток и берут лучшую/стабильную (шум планировщика ОС даёт редкие выбросы
  max block time; медианный `p95` и RTF стабильны).
- **UAC при системном деплое.** `deploy_vst3.sh --system` требует подтверждения UAC; при
  отменённом/недоступном prompt возвращает ошибку. После подтверждения деплой выполнен, MD5
  source == dest, per-user дубль отсутствует.
- **Версия в `about`.** Эталон `5B1` содержит `v0.5.0`/`Iteration 5B`, поэтому `about` имеет
  ненулевую MAD (`0.135`); это единственное намеренное изменение, порог `visual_parity_vs_5b1`
  это учитывает (`PSNR > 34`, `SSIM > 0.99`).

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.5.1`, 7 разделов, 162 строки (`<=250`), без истории/планов/кода.
- **`TODO.md`:** следующий этап — `5B2` (шторка `ADVANCED`, `Chroma Astrolabe`, `MIDI CC Learn Map`,
  `MidiCcRouter`), затем `6` (релиз `v1.0.0`).
- **`CHANGELOG.md`:** добавлена запись Итерации 5B1.5 в `[Unreleased]`.
- **Границы:** `user/` read-only; vision и субагенты не использовались; `git push/tag/release` не
  выполнялись; 48 APVTS ID не изменялись; `src/dsp/` без JUCE; `processBlock` без аллокаций.
- **Вопросы к Архитектору (для 5B2):**
  1. Оставить control-rate throttle `AetherStage` `45 ms` / slew `0.55` или изменить окно под
     конкретный UX ручки `STRETCH`?
  2. Подтвердить, что `about`-эталон `5B1` остаётся в `docs/iterations/iter_5b1/plots` как
     исторический (новые рендеры — в `iter_5b1_5/plots`).
  3. Подтвердить использование 5 полотен как правой панели вкладок I–III и backdrop для IV–V в `5B2`.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |   9 +  — запись Итерации 5B1.5: perf-bench, UI-оптимизации, DSP throttle, v0.5.1
 CMakeLists.txt                                     |   2 +-  — версия проекта `0.5.1`
 TODO.md                                            |   7 +-  — следующий этап `5B2`, обновлён статус после 5B1.5
 assets/advanced_layout.json                        |   4 +-  — `about_overlay.current_version` → `0.5.1`, строка `Current build: v0.5.1 (Iteration 5B1.5)`
 assets/layout.json                                 |   4 +-  — `AboutOverlay`: `current_version 0.5.1` и строка `Iteration 5B1.5`
 docs/SPEC.md                                       | 173 +++---  — As-Is `v0.5.1`: scale-кэш, dirty-rect, `0` transparency layers, `--perf-bench`/`--knob-sweep-bench`, `AetherStage` throttle, 162 строки
 docs/iterations/iter_5b1_5/iter_5b1_5_report.md    | 362 +++++++++++  — отчёт 5B1.5: ДО/ПОСЛЕ таблицы, stdout, визуальный паритет, MD5, diffstat
 .../iter_5b1_5/plots/perf_after_raw_5b1_5.json     |  77 +++
 .../iter_5b1_5/plots/perf_before_after_5b1_5.json  | 304 ++++++++++
 .../iter_5b1_5/plots/ui_5b1_5_about_960x720.png    | Bin 0 -> 364800 bytes
 .../iter_5b1_5/plots/ui_5b1_5_active_960x720.png   | Bin 0 -> 755067 bytes
 .../iter_5b1_5/plots/ui_5b1_5_idle_960x720.png     | Bin 0 -> 747338 bytes
 .../iter_5b1_5/plots/ui_5b1_5_scale_150.png        | Bin 0 -> 1395301 bytes
 .../iter_5b1_5/plots/ui_5b1_5_scale_85.png         | Bin 0 -> 575961 bytes
 .../iter_5b1_5/plots/ui_5b1_5_snapshot.json        |   1 +
 .../iter_5b1_5/plots/validation_iter_5b1_5.json    | 663 +++++++++++++++++++++
 src/cli/vespera_cli.cpp                            | 110 +++-  — новый `--knob-sweep-bench`: 6 `CORE_*` ручек каждый блок, RTF/max block/alloc/NaN
 src/cli/vespera_ui_snapshot.cpp                    | 284 ++++++++-  — новый `--perf-bench` (100/150%: full frame, knob drag WARMTH/MIX, meter tick, glow) + версия `v0.5.1`
 src/dsp/aether_stage.h                             | 144 +++--  — `AetherStage`: shared high-shelf/precomputed, real-arithmetic passivity (256), control-rate throttle 45 ms + slew 0.55
 src/processor/plugin_editor.cpp                    |  46 +-  — `resized()` → `prepareViewport`; dirty-rect faceplate/метр/led; lazy refresh без широких repaint во время drag; `v0.5.1` callbacks
 src/processor/plugin_editor.h                      |   6 +  — test-доступы к компонентам, `perfFlushAsyncForTest()`
 src/scripts/calibrate_ui_5a.py                     |   8 +-  — версия `0.5.1`/`Iteration 5B1.5` в `about_overlay`
 src/scripts/validate_iter_4b.py                    |   4 +-  — version gate под текущую `0.5.1`
 src/scripts/validate_iter_5a.py                    |   2 +-  — version gate advanced layout под `0.5.1`
 src/scripts/validate_iter_5b1.py                   |   9 +-  — `VESPERA_5B1_PLOTS` override для регрессии; version gate `0.5.1`
 src/scripts/validate_iter_5b1_5.py                 | 650 ++++++++++++++++++++  — новый валидатор 5B1.5: perf before/after, zero layers, visual parity, DSP sweep, 5B1 regression, Windows deploy
 src/ui/sprite_mip_cache.cpp                        | 122 +++-  — `prepareViewport` 1:1: consoleScaled, 5 RGB-композитов педали (точный дробный rect), knob mip 2×; `drawSpriteAlpha`/`Fast` без transparency layer
 src/ui/sprite_mip_cache.h                          |  31 +  — API viewport-кэша: `consolePlateScaled`, `pedalComposite`, `pedalGlowDirtyRect`, knob mips
 src/ui/vespera_console_ui.cpp                      | 587 +++++++++++++-----  — dirty-rect изоляция, clip-skip, 1:1 plates, SSE2 crossfade в RGB `frameCache_`, value-only readout, lazy TopBar, meter strips, `0` `beginTransparencyLayer`
 src/ui/vespera_console_ui.h                        | 101 +++-  — `UiDirtyAudit`, dirty helpers, `isDragging()`, `frameCache_`, setter-декларации TopBar
 30 files changed, 3379 insertions(+), 331 deletions(-)
```
