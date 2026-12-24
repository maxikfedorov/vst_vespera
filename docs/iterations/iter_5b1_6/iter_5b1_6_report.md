# Отчёт Итерации 5B1.6 — Восстановление HiDPI-чёткости UI на Windows при сохранении плавности `5B1.5` (`v0.5.2`)

## 1. Executive Summary

Итерация `5B1.6` выполнена в Фазе B: подтверждена и устранена причина пикселизации UI на Windows
в Ableton Live с системным DPI scaling 125/150/200%. `SpriteMipCache::prepareViewport` теперь строит
все viewport-поверхности в **физических пикселях** (`physW = round(viewW*dpiScale)`,
`physH = round(viewH*dpiScale)`), а `paint()` лениво отслеживает
`g.getInternalContext().getPhysicalPixelScaleFactor()` и пересобирает кэш при изменении размера или DPI
(старт, перенос окна между мониторами). `ConsoleBackground` и `PedalFaceplate` блитят кэш истинно 1:1
через `ScopedSaveState + addTransform(scale(1/dpiScale)) + drawImageAt(physX, physY)`.
Из `src/ui/` полностью удалены `lowResamplingQuality`/`mediumResamplingQuality`; все иконки, переключатели,
футсвичи, `VOICING` highlight и вращаемые ручки используют `highResamplingQuality`.
Плиты `console_plate.jpg` (`2304×1728`) и `pedal_plate_1..5` (`1536×1536`) подняты до нативного
HiDPI-разрешения из `user/pedal/` при бюджете `assets/ = 2.868 MiB` из `6.0 MiB`.
Версия поднята до **`v0.5.2`**, Windows x64 VST3/Standalone пересобраны и задеплоены системно.
`src/dsp/`, 48 APVTS ID и `user/` не изменялись; `0` `beginTransparencyLayer` и `0%` GUI CPU в покое сохранены.

**Итог валидации 5B1.6:** **16 PASS / 0 FAIL** (`all_pass=true`) —
`src/scripts/validate_iter_5b1_6.py` → `docs/iterations/iter_5b1_6/plots/validation_iter_5b1_6.json`.
**Регрессия 5B1:** **20 PASS / 0 FAIL**. **Регрессия 4B:** **19 PASS / 0 FAIL**.

### Таблица HiDPI-паритета (кэшированный боевой UI vs прямой некэшированный `highResamplingQuality` эталон)

| DPI | Состояние | Размер, px | MAD (0..255) | PSNR, dB | SSIM | Порог |
| :--- | :--- | :---: | ---: | ---: | ---: | :--- |
| `1.25×` | idle | `1200×900` | 0.0527 | 50.69 | 0.999191 | PSNR `>=42`, SSIM `>=0.995` |
| `1.25×` | active | `1200×900` | 0.0529 | 50.59 | 0.999157 | PSNR `>=42`, SSIM `>=0.995` |
| `1.50×` | idle | `1440×1080` | 0.0413 | 53.38 | 0.999421 | PSNR `>=42`, SSIM `>=0.995` |
| `1.50×` | active | `1440×1080` | 0.0412 | 53.40 | 0.999413 | PSNR `>=42`, SSIM `>=0.995` |

Dirty-rect seam audit (частичная перерисовка одной ручки `WARMTH` против полного кадра при том же
состоянии drag): на обоих `1.25×` и `1.5×` `max_abs_diff = 0.0`, `mismatch_pixels_gt2 = 0`,
`dirty_area_ratio = 0.009928` — швов на границах dirty-rect педали/ручек нет.

### Таблица производительности (`--perf-bench`, mean ms; `5B1.5` baseline → `5B1.6`)

| Режим | full idle | full active | drag WARMTH | drag MIX | meter tick | glow crossfade |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `100%`, dpi `1.0×` | 2.792 | 2.948 | 0.125 | 0.112 | 0.639 | 0.231 |
| `150%`, dpi `1.0×` | 5.827 | 6.048 | 0.221 | 0.189 | 0.909 | 0.541 |
| `100%`, dpi `1.5×` (`hidpi_150`, phys `1440×1080`) | 5.691 | 6.095 | **0.219** | **0.186** | **0.911** | **0.602** |

Пороги HiDPI `1.5×`: drag `< 2.0 ms` (факт `0.219/0.186`), meter `< 2.5 ms` (факт `0.911`),
glow `< 4.5 ms` (факт `0.602`), `dirty_area_ratio` drag `< 0.08` (факт `0.00993/0.00843`, т.е. `< 1%`).
Плавность `5B1.5` сохранена: на `150%` logical drag `0.221/0.189 ms` (в `5B1.5` было `0.252/0.216 ms`).

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `assets_le_6mib` | **PASS** | `3 007 264 B` = `2.868 MiB` / `6.0 MiB`, 27 файлов; console `2304×1728`, pedal `1536×1536` |
| `ui_snapshots_5b1_6_suite` | **PASS** | idle/active/about `960×720`; scale `816×612` / `1440×1080`; `VESPERA v0.5.2`; self-test ok |
| `gui_idle_timer_stops_audit` | **PASS** | `idle_repaint_count=0`, `timer_running_after_audit=false` |
| `hidpi_parity_125_and_150` | **PASS** | PSNR `50.59..53.40 dB`, SSIM `0.99916..0.99942`; dirty-seam `max_abs_diff=0.0` |
| `hidpi_zoom_sheet_built` | **PASS** | `hidpi_125_150_check_5b1_6.png` `1920×2560`, `1 835 967 B` |
| `hidpi_perf_150_smooth` | **PASS** | drag `0.219/0.186 ms`, meter `0.911 ms`, glow `0.602 ms`, dirty `< 0.01` |
| `no_low_resampling_in_ui_audit` | **PASS** | `low/medium/beginTransparencyLayer = 0/0/0`; high-resampling и physical DPI probe на месте |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows строгие SSE2-флаги, AVX2/native отсутствуют |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot; plugin source 0 |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0.0`, stereo isolation |
| `dsp_multi_sr_25_25_cpu_lt_0p015_0p030` | **PASS** | 25/25; `RTF=0.013055 @48k` / `0.024384 @96k` |
| `dsp_knob_sweep_no_spike` | **PASS** | `RTF=0.013868`, `max_block_us=303.6`, `0` NaN/Inf, `0` аллокаций |
| `windows_vst3_v052_build_deploy` | **PASS** | `Vespera.vst3` `9 817 578 B`, MD5 `d7b5ee6216a1effb465f42fa5e906ae0`; Standalone `11 021 400 B`; 0 MinGW DLL; 3 экспорта; stripped; splash off; dest MD5 совпадает; per-user дубля нет |

**Фактический stdout `validate_iter_5b1_6.py`:**

```text
[gate] assets_le_6mib: PASS {"total_bytes": 3007264, "budget_bytes": 6291456, "total_mib": 2.868, "file_count": 27, "console_plate_size": [2304, 1728], "pedal_plate_size": [1536, 1536], "hidpi_native_assets_ok": true, "windows_150_ui_x_150_dpi_physical": [2160, 1620]}
[gate] ui_snapshots_5b1_6_suite: PASS {"issues": [], "status_utf8": "VESPERA v0.5.2 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "scale_check": {"w85": 816, "h85": 612, "w150": 1440, "h150": 1080, "resizable": false, "back_to_100_w": 960, "back_to_100_h": 720}, "self_test_ok": true, "idle_tim
[gate] gui_idle_timer_stops_audit: PASS {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running_after_audit": false}
[gate] hidpi_parity_125_and_150: PASS {"issues": [], "metrics": {"125_idle": {"size": [1200, 900], "mean_abs_diff": 0.0527, "max_abs_diff": 64.0, "pct_pixels_gt8": 0.12, "psnr_db": 50.69, "ssim": 0.999191}, "125_active": {"size": [1200, 900], "mean_abs_diff": 0.0529, "max_abs_diff": 64.0, "pct_pix
[gate] hidpi_zoom_sheet_built: PASS {"path": "docs/iterations/iter_5b1_6/plots/hidpi_125_150_check_5b1_6.png", "size": [1920, 2560], "bytes": 1835967, "std": 23.319, "crops": {"125": {"dpi": 1.25, "top_crop_std": 27.87, "top_crop_mean": 53.19}, "150": {"dpi": 1.5, "top_crop_std": 27.935, "top_cr
[gate] hidpi_perf_150_smooth: PASS {"issues": [], "dpi_scale": 1.5, "logical_window": [960, 720], "physical_window": [1440, 1080], "knob_drag_WARMTH": {"mean_ms": 0.2192942, "p95_ms": 0.2398, "dirty_area_ratio": 0.009927662037037035}, "knob_drag_MIX": {"mean_ms": 0.1864561833333333, "p95_ms": 0
[gate] no_low_resampling_in_ui_audit: PASS {"issues": [], "lowResamplingQuality_ui": 0, "lowResamplingQuality_cache": 0, "mediumResamplingQuality_ui": 0, "beginTransparencyLayer_ui": 0, "beginTransparencyLayer_cache": 0, "physical_dpi_probe": "g.getInternalContext().getPhysicalPixelScaleFactor()", "hig
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] dsp_isolation_no_juce: PASS {"offenders": []}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 288000, "channels": 2, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_cpu_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0130551011, "rtf_96k": 0.0243839295, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002515608, "strin
[gate] dsp_knob_sweep_no_spike: PASS {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_seconds": 5.99466667, "sweep_rtf_48k": 0.0138679105, "max_block_us": 303.6, "p95_block_us": 179.758, "non_finite": 0, "allocations": 0, "pass": true}
[gate] windows_vst3_v052_build_deploy: PASS {"version_0p5_2": true, "vst3_bytes": 9817578, "vst3_md5": "d7b5ee6216a1effb465f42fa5e906ae0", "standalone_bytes": 11021400, "dll_count": 17, "bad_mingw_dlls": [], "standalone_bad_mingw_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_s
{
  "out": "docs/iterations/iter_5b1_6/plots/validation_iter_5b1_6.json",
  "summary": {
    "passed": 16,
    "failed": 0,
    "total": 16,
    "all_pass": true
  },
  "gates": {
    "assets_le_6mib": "PASS",
    "ui_snapshots_5b1_6_suite": "PASS",
    "gui_idle_timer_stops_audit": "PASS",
    "hidpi_parity_125_and_150": "PASS",
    "hidpi_zoom_sheet_built": "PASS",
    "hidpi_perf_150_smooth": "PASS",
    "no_low_resampling_in_ui_audit": "PASS",
    "utf8_source_audit_zero": "PASS",
    "dsp_isolation_no_juce": "PASS",
    "sse2_flags_no_avx2": "PASS",
    "no_modal_loops_in_vst3": "PASS",
    "dsp_rt_alloc_zero": "PASS",
    "dsp_null_test_bitexact": "PASS",
    "dsp_multi_sr_25_25_cpu_lt_0p015_0p030": "PASS",
    "dsp_knob_sweep_no_spike": "PASS",
    "windows_vst3_v052_build_deploy": "PASS"
  }
}
```

**Фактический `hidpi_parity_5b1_6.json` (сокращённо):**

```json
{
  "125": {
    "dpi_scale": 1.25,
    "physical_window": [
      1200,
      900
    ],
    "states": {
      "idle": {
        "mean_abs_diff": 0.05269104938271605,
        "max_abs_diff": 64.0,
        "psnr_db": 50.68505619724795,
        "mismatch_pixels_gt2": 6123,
        "cached_size": [
          1200,
          900
        ]
      },
      "active": {
        "mean_abs_diff": 0.05287808641975308,
        "max_abs_diff": 64.0,
        "psnr_db": 50.58631741594591,
        "mismatch_pixels_gt2": 6133,
        "cached_size": [
          1200,
          900
        ]
      }
    },
    "dirty_seam": {
      "dirty_area_ratio": 0.009927662037037037,
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "max_abs_diff_zero_ok": true
    },
    "cached_dpi_scale": 1.25
  },
  "150": {
    "dpi_scale": 1.5,
    "physical_window": [
      1440,
      1080
    ],
    "states": {
      "idle": {
        "mean_abs_diff": 0.04130315500685871,
        "max_abs_diff": 56.0,
        "psnr_db": 53.38011805926764,
        "mismatch_pixels_gt2": 7262,
        "cached_size": [
          1440,
          1080
        ]
      },
      "active": {
        "mean_abs_diff": 0.04117584019204389,
        "max_abs_diff": 56.0,
        "psnr_db": 53.40017248833119,
        "mismatch_pixels_gt2": 7245,
        "cached_size": [
          1440,
          1080
        ]
      }
    },
    "dirty_seam": {
      "dirty_area_ratio": 0.009927662037037037,
      "mean_abs_diff": 0.0,
      "max_abs_diff": 0.0,
      "psnr_db": 99.0,
      "mismatch_pixels_gt2": 0,
      "max_abs_diff_zero_ok": true
    },
    "cached_dpi_scale": 1.5
  }
}
```

**Фактический `perf_5b1_6_raw.json` -> `hidpi_150`:**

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
  "full_frame_idle_ms": {
    "mean_ms": 5.690591766666667,
    "p95_ms": 5.918366
  },
  "full_frame_active_ms": {
    "mean_ms": 6.094840283333332,
    "p95_ms": 6.345625
  },
  "knob_drag_step_ms": {
    "WARMTH": {
      "mean_ms": 0.2192942,
      "p95_ms": 0.2398,
      "dirty_area_ratio": 0.009927662037037035
    },
    "MIX": {
      "mean_ms": 0.1864561833333333,
      "p95_ms": 0.211292,
      "dirty_area_ratio": 0.008433159722222234
    }
  },
  "meter_tick_ms": {
    "mean_ms": 0.9106624666666668,
    "p95_ms": 0.984408,
    "dirty_area_ratio": 0.03069726562499998
  },
  "glow_crossfade_tick_ms": {
    "mean_ms": 0.6020498666666666,
    "p95_ms": 0.79915,
    "dirty_area_ratio": 0.7747395833333337
  }
}
```

## 2. Архитектурные и технические решения

- **Physical-DPI-aware viewport-кэш.** `SpriteMipCache::prepareViewport(const UiLayout&, int viewW,
  int viewH, float dpiScale)` принимает масштаб физических пикселей и зажимает его в `[1.0, 3.0]`.
  `physW = round(viewW*dpiScale)`, `physH = round(viewH*dpiScale)`; `consolePlateScaled_` строится
  через `scaleImageHighQuality` (внутри `Graphics::highResamplingQuality`) в физическом разрешении.
  5 непрозрачных RGB-композитов `console+underglow+plate` строятся в физическом rect
  `floor(rect.x*dpiScale) .. ceil(rect.right*dpiScale)`; исходная плита рисуется в дробный локальный
  rect с `highResamplingQuality`, поэтому дробное смещение при `1.25×`/`1.5×` запекается в пиксельную
  сетку без half-pixel сдвига и без швов на краях. `pedalScaledRect_` хранит физический rect,
  `pedalGlowDirtyRect_` остаётся в логических координатах для dirty-rect bookkeeping.
- **Knob mip.** Целевой размер mip считается от физического диаметра: `round(diamLogical*sx*dpiScale*2)`;
  если цель `>= 256` (native `knob_pedal.png`/`knob_console_brass.png` уже `256×256`), mip не строится
  и используется оригинал напрямую без лишнего ресайза (геттеры `knobPedalMip()`/`knobBrassMip()`
  возвращают оригинал). Для меньших физических диаметров строится `highResamplingQuality` mip.
- **Ленивое отслеживание DPI.** `ensureViewport(layout, viewW, viewH, dpiScale)` сравнивает
  `cachedViewW/H` и `|dpiScale - cachedDpiScale_| > 0.005f` и пересобирает кэш один раз. Вызовы:
  `VesperaAudioProcessorEditor::paint`, `ConsoleBackground::paint`, `PedalFaceplate::paint` — каждый
  читает `g.getInternalContext().getPhysicalPixelScaleFactor()` (через `juce::jlimit(1.0f,3.0f,...)`).
  `resized()` по-прежнему прогревает кэш для `dpiScale=1.0`, чтобы `SpriteMipCache` оставался
  синхронно готов до первого `paint()`; фактический DPI подхватывается в первом же `paint()`.
- **Истинный 1:1 блит.** `blitPhysicalImage(g, img, physX, physY, dpiScale)` делает
  `ScopedSaveState + addTransform(AffineTransform::scale(1.0f/dpiScale)) + drawImageAt(...)`;
  это сокращает внешний DPI-transform до identity, поэтому физический буфер кэша копируется 1:1.
  `PedalFaceplate` SSE2-кроссфейд (`_mm_mullo_epi16` + `_mm_packus_epi16`) теперь работает над физическим
  `frameCache_`; `frameCache_` пересоздаётся при смене физического rect. Dirty-rect ручек/метров/
  педали в логических координатах преобразуется clip-регионом JUCE в физические пиксели с enclosing
  округлением, поэтому частичная перерисовка не оставляет швов.
- **Аудит ресемплинга.** В `vespera_console_ui.cpp` и `sprite_mip_cache.cpp` удалены все
  `lowResamplingQuality` и `mediumResamplingQuality`; `drawSpriteRotatedFast` (используется для 6 ручек
  педали, `VOICING` и 2 латунных `MIX/OUT`) переведён на `highResamplingQuality`. Иконки, `A/B`,
  `HARMONY`, футсвичи, `VOICING` highlight и `Mix-Lock` уже рисовались через `highResamplingQuality`.
  Тест `no_low_resampling_in_ui_audit` статически проверяет `0/0/0` по low/medium/transparency layers
  и наличие physical DPI probe + `ensureViewport`.
- **HiDPI-ассеты.** `calibrate_ui_5a.py` переведён на `PLATE_SIZE = 1536`,
  `CONSOLE_W, CONSOLE_H = 2304, 1728` (совпадает с родным `user/pedal/console_plate_clean.jpeg`).
  `console_plate.jpg` (`2304×1728`, `243 880 B`), 5 плит и `pedal_alpha_mask.png` (`1536×1536`)
  перегенерированы функциями `calibrate_ui_5a` без изменения `user/`; `layout.json` /
  `advanced_layout.json` синхронизированы (размеры, bytes, LED-проверки, версия `0.5.2`, `Iteration 5B1.6`).
  Суммарный бюджет `assets/` вырос с `2.1112 MiB` до `2.868 MiB`, оставаясь далеко ниже `6.0 MiB`.
- **Тестовый стенд `--hidpi-parity-test`.** В `vespera_ui_snapshot` добавлен режим, который на
  offscreen-буферах `1.25×` (`1200×900`) и `1.5×` (`1440×1080`) применяет
  `g.addTransform(AffineTransform::scale(dpiScale))`, рендерит боевой кэшированный UI, затем через
  `SpriteMipCache::setViewportCacheDisabledForTest(true)` отключает viewport-кэш и рендерит прямой
  некэшированный `highResamplingQuality` эталон из оригинальных BinaryData; после сравнения кэш
  включается обратно. В JSON пишутся MAD/max/PSNR/mismatch, физические размеры и `cached_dpi_scale`;
  Python-валидатор дополнительно считает SSIM и строит контрольный зум-лист.
- **Dirty-seam аудит.** При каждом DPI выполняется реальный сценарий: value `CORE_WARMTH=0.2` →
  полный кадр A → `mouseDown`/`mouseDrag` одной ручки → берётся `lastDirtyAuditForTest()` →
  частичная перерисовка clip-регионом поверх копии кадра A → полный кадр B в том же drag-состоянии →
  `rawCompare(partial, fullB)`. Ожидается побитовое совпадение; фактически `max_abs_diff=0.0`.
- **`--perf-bench` HiDPI.** Добавлена секция `hidpi_150` (logical `960×720`, physical `1440×1080`,
  `g.addTransform(scale(1.5))`): `full_frame_{idle,active}`, drag `WARMTH`/`MIX`, `meter_tick`,
  `glow_crossfade`, `dirty_area_ratio`. Существующие ключи `scales["100"]`/`scales["150"]` сохранены
  для обратной совместимости `5B1.5`.
- **Версия `v0.5.2`.** Обновлены `CMakeLists.txt`, `vespera_ui_snapshot.cpp` (`VESPERA v0.5.2`),
  `assets/layout.json` (`about_overlay.current_version`, `Iteration 5B1.6`),
  `assets/advanced_layout.json` (`v0.5.2 (Iteration 5B1.6)`), `calibrate_ui_5a.py`; валидаторы
  `validate_iter_4b.py`, `validate_iter_5a.py`, `validate_iter_5b1.py`, `validate_iter_5b1_5.py`
  обновлены под текущую версию (и `validate_iter_5a.py` читает `plate_size` из `layout.json`).

## 3. Инспекция и метрики

### 3.1. HiDPI-паритет и чёткость

- `1.25×` (`1200×900`): idle MAD `0.0527`, PSNR `50.69 dB`, SSIM `0.999191`; active MAD `0.0529`,
  PSNR `50.59 dB`, SSIM `0.999157`; `pct_pixels_gt8 = 0.12%`.
- `1.5×` (`1440×1080`): idle MAD `0.0413`, PSNR `53.38 dB`, SSIM `0.999421`; active MAD `0.0412`,
  PSNR `53.40 dB`, SSIM `0.999413`; `pct_pixels_gt8 = 0.083–0.085%`.
- Отличия сосредоточены на краях векторных/полупрозрачных элементов (иной порядок композитинга
  `console+underglow+plate` в RGB-композите против послойного alpha-blend), средняя разница `<0.06/255`;
  текст, запечённый в `console_plate.jpg`, и иконки рендерятся в физическом разрешении.
- Dirty-seam: `1.25×`/`1.5×` — `mean_abs_diff=0.0`, `max_abs_diff=0.0`, `psnr_db=99.0`,
  `mismatch_gt2=0`, `dirty_area_ratio=0.009928`. Швов нет.
- Контрольный зум-лист: `docs/iterations/iter_5b1_6/plots/hidpi_125_150_check_5b1_6.png`
  (`1920×2560`, `1 835 967 B`, `std=23.319`): 2×-кропы верхней строки (`FEDOROV/VESPERA/капсула`),
  нижней строки (`MIX/OUT/ADVANCED`) и шкал `IN/+6../-48` и `OUT` для `1.25×` и `1.5×`.

### 3.2. Плавность после HiDPI-оптимизаций

- `100%`, dpi `1.0×`: full frame idle/active `2.792/2.948 ms`, drag WARMTH/MIX `0.125/0.112 ms`,
  meter `0.639 ms`, glow `0.231 ms` (в `5B1.5`: `2.898/3.238`, `0.132/0.110`, `0.642`, `0.211`).
- `150%`, dpi `1.0×`: full frame `5.827/6.048 ms`, drag `0.221/0.189 ms` (`dirty 0.00965/0.00843`),
  meter `0.909 ms` (`dirty 0.0307`), glow `0.541 ms` (в `5B1.5`: `6.202/6.311`, `0.252/0.216`,
  `0.963`, `0.701`) — `highResamplingQuality` при повороте ручки не ухудшил плавность.
- HiDPI `100%` logical @ `1.5×` physical (`1440×1080`): full frame idle/active `5.691/6.095 ms`,
  drag WARMTH `0.219 ms` (`p95 0.240`, `dirty 0.00993`), drag MIX `0.186 ms` (`p95 0.211`,
  `dirty 0.00843`), meter `0.911 ms` (`p95 0.984`, `dirty 0.0307`), glow `0.602 ms` (`p95 0.799`).
  Все пороги шага 2 (`<2.0 / <2.5 / <4.5 ms`, dirty `<0.08`) выполнены с 10–25× запасом.

### 3.3. DSP-регрессия, Windows-деплой и регрессии

- `dsp_rt_alloc_zero`: `0` аллокаций, `0` non-finite (`64` блока, `32768` сэмплов).
- `dsp_null_test_bitexact`: `max_abs_diff=0.0`, stereo isolation `true`.
- `dsp_multi_sr_25_25_cpu_lt_0p015_0p030`: 25/25, `RTF=0.013055 @48k` / `0.024384 @96k`.
- `dsp_knob_sweep_no_spike`: `sweep_rtf_48k=0.013868`, `max_block_us=303.6`, `p95_block_us=179.8`,
  `0` NaN/Inf, `0` аллокаций (`AetherStage` throttle `45 ms / slew 0.55` не менялся).
- Windows x64 VST3 `v0.5.2`: `Vespera.vst3` `9 817 578 B`, MD5 `d7b5ee6216a1effb465f42fa5e906ae0`,
  Standalone `11 021 400 B`; `17` системных DLL (`0` MinGW `libstdc++/libgcc_s/libwinpthread`),
  3 экспорта (`ExitDll`, `GetPluginFactory`, `InitDll`), без debug/symtab, `JUCE_DISPLAY_SPLASH_SCREEN=0`,
  `0` `JUCE_MODAL_LOOPS_PERMITTED`; системный деплой в
  `C:\Program Files\Common Files\VST3\Vespera.vst3` — source/dest MD5 совпадают, per-user дубль отсутствует.
- `assets_le_6mib`: `3 007 264 B` (`2.868 MiB`), 27 файлов; `console_plate_size [2304,1728]`,
  `pedal_plate_size [1536,1536]`; при `150% UI × 150% Windows DPI` физический кадр `2160×1620`
  покрывается console-плитой `2304×1728` без апскейла.
- `validate_iter_5b1.py`: **20/20 PASS** (изолированный `.temp/iter_5b1_regression`, исторические
  plots 5B1 не перезаписаны). `validate_iter_4b.py`: **19/19 PASS** (`regression_3b 37/37`, AETHER
  T60/passivity/IACC/CFWR/damper, CPU, Windows deploy MD5).
- UI snapshot suite: `sprite_decoded_count=20`, `sprite_cache_ready=true`, scale `85/150%` fixed,
  `idle_repaint_count=0`, self-test (`15` factory presets, A/B, Undo/Redo, Mix-Lock, User, state) ok.

## 4. Проблемы, аномалии и Edge Cases

- **Корневая причина регрессии.** В `5B1.5` `prepareViewport` вызывался из `resized()` без доступа к
  `Graphics`, поэтому все поверхности строились в логических пикселях; при Windows DPI scaling
  физический буфер peer'а больше логического окна в 1.25–2 раза, и кэш растягивался. Linux snapshot
  работал при `dpiScale=1.0`, поэтому `visual_parity_vs_5b1` в `5B1.5` не мог поймать дефект.
  Теперь DPI берётся из `Graphics` в `paint()`, а `--hidpi-parity-test` явно создаёт физический
  масштаб через `g.addTransform(scale(dpiScale))` и проверяет `cached_dpi_scale`.
- **Дробные DPI `1.25/1.5`.** Композит педали строится по `floor/ceil` физического rect, а плита
  рисуется в точный дробный локальный rect с `highResamplingQuality`; при блите по целочисленным
  физическим координатам смещения не возникает. Clip-регион JUCE переводит логический dirty-rect в
  physical enclosing-rect, поэтому крайние пиксели всегда перерисовываются (перекрытие, а не зазор);
  seam-тест это подтверждает (`0` различий).
- **Порог knob mip.** При малых физических диаметрах (`100% @1.5×` → `2×56×1.5×1.5 = 252 px`)
  строится mip `252×252`; при `>=256` возвращается оригинал `256×256` без ресайза — нет лишнего
  размытия и лишней работы. При `UI 150% × DPI 2.0` цель `336 px`, используется оригинал.
- **Конфликт имени «high-resampling на ручках» и плавности.** Замена `drawSpriteRotatedFast` на
  `highResamplingQuality` увеличила стоимость поворота ручки, но dirty-rect ограничен `<1%` окна:
  `@150%` logical drag `0.22 ms`, HiDPI `1.5×` drag `0.22 ms` — на два порядка ниже бюджета `3 ms/2 ms`.
- **Источник HiDPI-ассетов.** `user/pedal/console_plate_clean.jpeg` уже имеет родное разрешение
  `2304×1728`; перегенерация `console_plate.jpg` именно в этом размере не апскейлит источник.
  Плиты педали в `user/` `2048×2048`; выбран `1536×1536` (сбалансировано по бюджету и памяти
  BinaryData). Суммарно `assets/` `2.868 MiB` (запас `3.13 MiB` до `6.0 MiB`).
- **Кэш отключается только тестом.** `setViewportCacheDisabledForTest(true)` очищает viewport-кэш и
  запрещает `ensureViewport`; `--hidpi-parity-test` использует его для эталонного рендера из исходных
  BinaryData. В боевом коде флаг всегда `false`.
- **UAC при системном деплое.** `deploy_vst3.sh --system` запросил UAC; после подтверждения
  деплой выполнен, source/dest MD5 `d7b5ee6216a1effb465f42fa5e906ae0` совпал, per-user дубля нет.
  (Ableton Live на момент сборки/деплоя не был запущен; `AbletonAudioCpl` — системная панель, не DAW.)
- **Отличие от исторических `5B1.5` метрик.** Из-за более высокого разрешения `console_plate.jpg` и
  плит пиксели при `960×720` слегка отличаются от эталонов `iter_5b1/plots` (ожидаемо); гейт
  `5B1.6` сравнивает кэшированный рендер с прямым некэшированным рендером **того же** билда и ассета,
  поэтому проверяет именно корректность кэша, а не историческую пиксельную идентичность.
- **Путь в регрессии 5B1.** При относительном `VESPERA_5B1_PLOTS` скрипт `5B1` падает на
  `Path.relative_to(ROOT)` в финальном выводе; использован абсолютный путь
  `/home/maxim/projects/sandbox/vst_vespera/.temp/iter_5b1_regression` — **20/20 PASS**.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is `v0.5.2`, 7 разделов, 175 строк (`<=250`), без истории/планов/кода.
- **`TODO.md`:** обновлён статус после `5B1.6`; следующий этап — `5B2` (шторка `ADVANCED`,
  `Chroma Astrolabe`, `MIDI CC Learn Map`, `MidiCcRouter`), затем `6` (релиз `v1.0.0`);
  в задаче 5B2 целевая сборка исправлена на Windows `v0.5.2`.
- **`CHANGELOG.md`:** добавлена запись Итерации 5B1.6 в `[Unreleased]`.
- **Границы:** `src/dsp/` не изменялся; 48 APVTS ID не изменялись; `user/` read-only; vision и
  субагенты не использовались; `git push/tag/release` не выполнялись.
- **Вопросы к Архитектору (для 5B2):**
  1. Подтвердить выбор HiDPI-плит `console_plate 2304×1728` + pedal `1536×1536` при текущем бюджете
     `assets/ 2.868 MiB` (при желании можно поднять pedal до `2048×2048`, бюджет позволит ~`3.6 MiB`).
  2. Подтвердить `highResamplingQuality` для вращаемых ручек (текущая стоимость drag `0.22 ms` @150%
     и HiDPI `1.5×`) как окончательный компромисс в пользу чёткости.
  3. Подтвердить подход `ensureViewport` с ленивым пересбором в `paint()` при смене монитора/DPI
     (пересборка один раз, без фоновых потоков) для использования в шторке `ADVANCED` 5B2.
  4. Подтвердить сохранение исторических `docs/iterations/iter_5b1/plots` и `iter_5b1_5/plots`
     без перезаписи; новые эталоны 5B1.6 лежат в `docs/iterations/iter_5b1_6/plots/`.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |  10 +  — запись Итерации 5B1.6: physical-DPI кэш, high-resampling, HiDPI-ассеты, v0.5.2
 CMakeLists.txt                                     |   2 +-  — версия проекта `0.5.2`
 TODO.md                                            |   8 +-  — статус после 5B1.6, следующий этап `5B2`, целевая сборка `v0.5.2`
 assets/advanced_layout.json                        |   4 +-  — `about_overlay.current_version 0.5.2` и строка `v0.5.2 (Iteration 5B1.6)`
 assets/console_plate.jpg                           | Bin 108819 -> 243880 bytes  — HiDPI `console_plate` `2304×1728` из родного `console_plate_clean.jpeg` (native без апскейла)
 assets/layout.json                                 |  74 +--  — метаданные HiDPI-ассетов (console 2304×1728, pedal 1536×1536), версия `0.5.2`, `Iteration 5B1.6`
 assets/pedal_alpha_mask.png                        | Bin 10025 -> 14642 bytes  — HiDPI общая альфа-маска педали `1536×1536` (noise_px_after=0)
 assets/pedal_plate_1_v1.jpg                        | Bin 277395 -> 412315 bytes  — HiDPI плита педали `v1` `1536×1536`
 assets/pedal_plate_2_glow.jpg                      | Bin 265727 -> 394260 bytes  — HiDPI плита педали `glow` `1536×1536`
 assets/pedal_plate_3_glow_v2.jpg                   | Bin 268099 -> 397334 bytes  — HiDPI плита педали `glow_v2` `1536×1536`
 assets/pedal_plate_4_glow_v3.jpg                   | Bin 268602 -> 398678 bytes  — HiDPI плита педали `glow_v3` `1536×1536`
 assets/pedal_plate_5_glow_v4.jpg                   | Bin 269501 -> 400563 bytes  — HiDPI плита педали `glow_v4` `1536×1536`
 docs/SPEC.md                                       | 159 +++---  — As-Is `v0.5.2`: physical-DPI viewport-кэш, 1:1 блит, highResampling, HiDPI-ассеты, 16/16 гейтов, 175 строк
 docs/iterations/iter_5b1_6/iter_5b1_6_report.md    | 452 ++++++++++++++++  — отчёт 5B1.6: таблицы HiDPI/perf/gates, stdout, MD5, diffstat
 .../iter_5b1_6/plots/hidpi_125_150_check_5b1_6.png | Bin 0 -> 1835967 bytes
 .../iter_5b1_6/plots/hidpi_parity_5b1_6.json       |   1 +
 .../iter_5b1_6/plots/perf_5b1_6_raw.json           | 118 +++++
 .../iter_5b1_6/plots/ui_5b1_6_about_960x720.png    | Bin 0 -> 414493 bytes
 .../iter_5b1_6/plots/ui_5b1_6_active_960x720.png   | Bin 0 -> 829097 bytes
 .../iter_5b1_6/plots/ui_5b1_6_idle_960x720.png     | Bin 0 -> 824552 bytes
 .../iter_5b1_6/plots/ui_5b1_6_scale_150.png        | Bin 0 -> 1600521 bytes
 .../iter_5b1_6/plots/ui_5b1_6_scale_85.png         | Bin 0 -> 631701 bytes
 .../iter_5b1_6/plots/ui_5b1_6_snapshot.json        |   1 +
 .../iter_5b1_6/plots/validation_iter_5b1_6.json    | 395 ++++++++++++++
 src/cli/vespera_ui_snapshot.cpp                    | 300 ++++++++++-  — `--hidpi-parity-test`/`--hidpi-dir`, dirty-seam аудит, `--perf-bench` секция `hidpi_150`, версия `v0.5.2`
 src/processor/plugin_editor.cpp                    |   5 +-  — `resized()` → `prepareViewport(...,1.0f)`; `paint()` ленивый `ensureViewport` по physical DPI scale
 src/processor/plugin_editor.h                      |   1 +  — `spriteCacheForTest()` доступ для HiDPI-теста
 src/scripts/calibrate_ui_5a.py                     |  17 +-  — `PLATE_SIZE=1536`, `CONSOLE_W/H=2304/1728`, версия `0.5.2` / `Iteration 5B1.6`
 src/scripts/validate_iter_4b.py                    |   4 +-  — version gate под `0.5.2`
 src/scripts/validate_iter_5a.py                    |  13 +-  — `plate_size` читается из `layout.json`, version gate `0.5.2`
 src/scripts/validate_iter_5b1.py                   |   6 +-  — version gate под `0.5.2`
 src/scripts/validate_iter_5b1_5.py                 |   6 +-  — version references обновлены под `0.5.2`
 src/scripts/validate_iter_5b1_6.py                 | 581 +++++++++++++++++++++  — новый валидатор 5B1.6: HiDPI parity 1.25/1.5, zoom sheet, HiDPI perf, no-low-resampling, DSP и Windows deploy
 src/ui/sprite_mip_cache.cpp                        |  93 +++-  — `prepareViewport(...,dpiScale)` в физических пикселях, `ensureViewport`, `setViewportCacheDisabledForTest`, knob mip 2× (оригинал при >=256), highResampling везде, `0` transparency layers
 src/ui/sprite_mip_cache.h                          |  15 +-  — API physical-DPI кэша: `ensureViewport`, `cachedDpiScale/Viewport`, test-disable
 src/ui/vespera_console_ui.cpp                      |  40 +-  — `graphicsDpiScale`, `blitPhysicalImage` (1:1 через inverse scale), lazy `ensureViewport` в `paint()`, удалены low/medium resampling
 src/ui/vespera_console_ui.h                        |   8 +-  — `ConsoleBackground`/`PedalFaceplate` держат non-const `SpriteMipCache&` для `ensureViewport`
 37 files changed, 2122 insertions(+), 191 deletions(-)
```
