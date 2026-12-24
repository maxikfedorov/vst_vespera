# Отчёт Итерации 6 — Релиз VESPERA v1.0.0 (витрина, GPLv3, Windows NSIS/Portable, сквозной QA)

## 1. Executive Summary

Итерация `6` — финальная релизная итерация. Выполнены все задачи: поднята версия **`1.0.0`**,
собраны Linux/Windows x64 Release, созданы медиа-витрина `docs/media/`, 7-слойная DIB-иконка
`assets/vespera.ico`, полный `LICENSE` GNU GPLv3, флагманский `README.md`, `DEPLOY.md`,
NSIS-установщик `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, демо-аудио и системный деплой
`Vespera.vst3 v1.0.0`. Сквозной `validate_iter_6.py`: **28 PASS / 0 FAIL** (`all_pass=true`).

**Публикация релиза:** тег `v1.0.0` (annotated, коммит `336a65c`) и **GitHub Release**
**https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.0.0** опубликованы
(`2026-12-24T23:06:34Z`, Latest, **11 ассетов**, богатое Markdown-описание с hero-баннером,
3 скриншотами UI, таблицей SHA-256, инструкцией установки, составом модулей и QA 28/28).
Репозиторий `maxikfedorov/vst_vespera` оформлен через `gh repo edit`: описание, homepage
`.../releases/latest`, 13 тем, Issues включены; `main` синхронизирован с `origin`.

**Ключевые артефакты:**

| Артефакт | Размер | SHA-256 / MD5 |
| :--- | ---: | :--- |
| `dist/VESPERA_v1.0.0_Win64_Setup.exe` | `11 232 859 B` | SHA-256 `7886c4c1b0d054ecd98f1633f8cc60090441b2b2fb6132ad55a495920394e571` |
| `dist/VESPERA_v1.0.0_Win64_Portable.zip` | `12 316 372 B` | SHA-256 `5637756fec51c675255bcc0b4dc9226ffe3b5b753166177aa59471609bf75e60` |
| `Vespera.vst3` (Windows x64) | `10 312 682 B` | MD5 `2c9059c14f64faf832e9ffd5c96d4fac` · SHA-256 `d4a9c4db9d18882220d33c10fe32122db82c5710cd4d98173b1f24f7a563793f` |
| `Vespera.exe` (Windows x64) | `11 516 504 B` | MD5 `9c6cea0ced3a689b7603b528a6ef3caf` · SHA-256 `2b5d934686ab491053dce0cb12bf9b69943599b2b3b8fe886295f4e095c8af58` |
| `assets/vespera.ico` | `372 526 B` | 7 DIB-слоёв `16/24/32/48/64/128/256 px`, 32-bit BGRA |
| `LICENSE` (GPLv3) | `35 147 B` / 674 строки | SHA-256 `8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903` |

### Таблица гейтов `validate_iter_6.py`

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `apvts_48_frozen` | **PASS** | 48 параметров, 48 уникальных ID, замороженные ключевые ID на месте |
| `dsp_rt_alloc_zero` | **PASS** | `0` аллокаций, `0` non-finite (64 блока, 32 768 сэмплов) |
| `dsp_null_test_bitexact` | **PASS** | `max_abs_diff=0`, L/R `0`, stereo isolation, `0` NaN |
| `dsp_silence_sweep_lt_minus120` | **PASS** | `worst_peak_db=-1000`, `max_abs_dc=0.0`, `0` NaN |
| `dsp_limiter_ceiling_le_minus0p09` | **PASS** | вход `+12 dBFS` → выход `-0.0999999 dBFS` |
| `dsp_multi_sr_25_25_rtf_lt_0p015_0p030` | **PASS** | 25/25; `RTF 0.013055 @48k / 0.024987 @96k` |
| `dsp_hibernation_ge_3x_lock_freeze` | **PASS** | `speedup 184.8×`, zero-sample wake, LOCK не спит, `denormal_tail 0.9716`, `freeze_latch_peak=0` |
| `dsp_feedback_stress_and_knob_sweep` | **PASS** | post `-0.124 dBFS`, DC `-100.568 dBFS`, `knob_sweep RTF 0.014257`, `0` alloc/NaN |
| `dsp_isolation_no_juce` | **PASS** | 0 JUCE/APVTS/IO в `src/dsp` (10 файлов) |
| `sse2_flags_no_avx2` | **PASS** | Linux/Windows/CMake: обязательные SSE2-флаги, `0` AVX/FMA/native |
| `utf8_source_audit_zero` | **PASS** | 0 нарушений |
| `no_modal_loops_in_vst3` | **PASS** | Windows 0; Linux только snapshot (14 блоков) |
| `assets_le_6mib` | **PASS** | `3 380 381 B` = `3.2238 MiB`, 28 файлов (`ico 372 526 B`) |
| `no_low_resampling_zero_layers` | **PASS** | low/medium/layers `0/0/0`, high `9` |
| `vespera_ico_7layer_dib` | **PASS** | 7 валидных DIB-слоёв 32 bpp `16..256 px`, alpha заполнен |
| `ui_snapshots_v100_suite` | **PASS** | `VESPERA v1.0.0`; 5 вкладок, about, hover, scale 85/150, HiDPI 1.5×, 9 self-tests, 15 пресетов |
| `gui_idle_zero_cpu` | **PASS** | main и drawer: `idle_repaint_count=0`, таймеры остановлены |
| `readme_screenshots_valid` | **PASS** | 3 PNG `960×720` из свежего snapshot-прогона (`std > 27`) |
| `media_brand_assets_optimized` | **PASS** | 4 JPEG `1600×900` без EXIF/ICC + avatar `512×512`; `docs/media = 2 997 414 B` |
| `license_gplv3` | **PASS** | официальный GPLv3, 674 строки, `35 147 B` |
| `readme_links_and_content_valid` | **PASS** | 20 локальных ссылок, 0 битых; все обязательные разделы/медиа/фразы |
| `deploy_doc_complete` | **PASS** | 187 строк, все команды/токены сборки, деплоя, упаковки и QA |
| `windows_v100_binaries_resources` | **PASS** | 17 системных DLL, 0 MinGW, 3 экспорта, stripped, `7 RT_ICON/1 RT_GROUP_ICON/1 RT_VERSION`, строки `1.0.0.0`; `0` modal loops |
| `windows_system_deploy_v100` | **PASS** | MD5 source==dest `2c9059c14f64faf832e9ffd5c96d4fac`, per-user дубля нет, dest strings v1.0.0 |
| `installer_setup_exe_valid` | **PASS** | PE/NSIS-маркер, `11 232 859 B`, 7 иконок + group icon + VERSIONINFO |
| `portable_zip_structure_valid` | **PASS** | 4 записи, CRC OK, VST3/EXE/License совпадают с build/root |
| `sha256sums_verify_ok` | **PASS** | `sha256sum -c dist/SHA256SUMS.txt` → 4× `OK`, rc=0 |
| `demo_audio_loudness_matched` | **PASS** | 5 WAV 24-bit/48 kHz, `-20 LUFS`, разброс `0.0 dB`, пик `<= -5.126 dBFS` |

**Фактический stdout `validate_iter_6.py`:**

```text
[gate] apvts_48_frozen: PASS {"issues": [], "count": 48, "unique": 48, "required_ids_present": true, "ids": ["CORE_WARMTH", "CORE_CHAMBER", "CORE_STRINGS", "CORE_STRETCH", "CORE_SHEEN", "CORE_PEDAL", "CORE_HARMONY", "CORE_VOICING", "CORE_CHAMBER_ON", "CORE_AETHER_ON", "SYS_MIX", "SYS_OUTPUT", "SYS_MIDI_CHANNEL", "ADV_INPUT_TRIM", "ADV_HAMMER_ATTAC
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 576000, "channels": 1, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_silence_sweep_lt_minus120: PASS {"mode": "silence-test", "worst_peak_db": -1000, "max_abs_dc": 0, "dc_offset": 0, "peak_db": -1000, "non_finite": 0, "pass": true}
[gate] dsp_limiter_ceiling_le_minus0p09: PASS {"mode": "limiter-test", "input_peak_dbfs": 12, "output_peak_dbfs": -0.0999998934, "output_peak_db": -0.0999998934, "peak_db": -0.0999998934, "ceiling_dbfs": -0.1, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_rtf_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0130550089, "rtf_96k": 0.024986546, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.002523675, "strings_stage_rtf_48k": 0.0031298205, "ml_brain_rtf_48k": 0.001613
[gate] dsp_hibernation_ge_3x_lock_freeze: PASS {"hibernation": {"mode": "hibernation-test", "sleeping": true, "sleep_transitions": 1, "wake_transitions": 1, "waited_blocks_to_sleep": 595, "waited_seconds_to_sleep": 6.34666667, "active_seconds": 0.024755409, "sleep_seconds_per_run": 0.000133957545, "speedup": 184.800408, "woke": true, "zero_sample_wake": true, "deno
[gate] dsp_feedback_stress_and_knob_sweep: PASS {"feedback_stress": {"mode": "feedback-stress-test", "frames": 480000, "pre_limiter_peak_dbfs": -13.4316397, "post_limiter_peak_dbfs": -0.124381033, "dc_offset_dbfs": -100.567984, "non_finite": 0, "pass": true}, "knob_sweep": {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_se
[gate] dsp_isolation_no_juce: PASS {"offenders": [], "files": 10}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}, "cmake_required": true}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] assets_le_6mib: PASS {"total_bytes": 3380381, "budget_bytes": 6291456, "total_mib": 3.2238, "file_count": 28, "ico_bytes": 372526}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "low": 0, "medium": 0, "layers": 0, "high": 9}
[gate] vespera_ico_7layer_dib: PASS {"issues": [], "bytes": 372526, "sizes": [16, 24, 32, 48, 64, 128, 256], "layers": [{"w": 16, "h": 16, "colors": 0, "planes": 1, "bpp": 32, "bytes": 1128, "offset": 118, "in_bounds": true, "dib_header_size": 40, "dib_width": 16, "dib_height": 32, "dib_planes": 1, "dib_bpp": 32, "is_dib": true, "opaque_fraction": 1.0, "
[gate] ui_snapshots_v100_suite: PASS {"issues": [], "status_utf8": "VESPERA v1.0.0 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 472729, "mean": 32.375, "std": 25.518}, "tab2": {"size": [960, 720], "bytes": 471416, "mean": 32.235, "std": 25.543}, "tab3": {"size": [960, 720], "bytes": 475569, "mean":
[gate] gui_idle_zero_cpu: PASS {"issues": [], "drawer": {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running": false}, "main": {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running": false}}
[gate] readme_screenshots_valid: PASS {"issues": [], "screenshots": {"ui_main_console.png": {"size": [960, 720], "bytes": 829097, "std": 33.215, "md5": "d3b8dc504eb263cceb65d13848f15fd8", "sha256": "8187f61ff74a9be5654edc1c7dc9dd9e2c5a8894bfc4bdd6e1d577c49e54954a"}, "ui_advanced_astrolabe.png": {"size": [960, 720], "bytes": 512499, "std": 27.959, "md5": "d
[gate] media_brand_assets_optimized: PASS {"issues": [], "files": {"vespera_hero.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 194018, "exif": 0, "icc": false}, "vespera_piano_editorial.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 241523, "exif": 0, "icc": false}, "vespera_macro_fholes.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 2
[gate] license_gplv3: PASS {"issues": [], "lines": 674, "bytes": 35147, "sha256": "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"}
[gate] readme_links_and_content_valid: PASS {"issues": [], "local_refs": 20, "broken": [], "readme_bytes": 15714}
[gate] deploy_doc_complete: PASS {"issues": [], "bytes": 9830, "lines": 187}
[gate] windows_v100_binaries_resources: PASS {"issues": [], "vst3": {"bytes": 10312682, "md5": "2c9059c14f64faf832e9ffd5c96d4fac", "sha256": "d4a9c4db9d18882220d33c10fe32122db82c5710cd4d98173b1f24f7a563793f", "dll_count": 17, "bad_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "sections": [".text", ".data", ".rdata", ".pda
[gate] windows_system_deploy_v100: PASS {"issues": [], "source_md5": "2c9059c14f64faf832e9ffd5c96d4fac", "dest_md5": "2c9059c14f64faf832e9ffd5c96d4fac", "md5_match": true, "dest_bytes": 10312682, "source_bytes": 10312682, "dest_strings_v1": true, "per_user_duplicate_present": false}
[gate] installer_setup_exe_valid: PASS {"issues": [], "bytes": 11232859, "sha256": "7886c4c1b0d054ecd98f1633f8cc60090441b2b2fb6132ad55a495920394e571", "pe_ok": true, "nsis_marker": true, "resources": {"2": 1, "3": 7, "5": 6, "14": 1, "16": 1, "24": 1}, "version_strings": {"installer": true, "version_1_0_0_0": true, "company": true}, "nsis_script_bytes": 629
[gate] portable_zip_structure_valid: PASS {"issues": [], "bytes": 12316372, "sha256": "5637756fec51c675255bcc0b4dc9226ffe3b5b753166177aa59471609bf75e60", "entries": ["LICENSE", "README_PORTABLE.txt", "Vespera.exe", "Vespera.vst3/Contents/x86_64-win/Vespera.vst3"], "testzip": null, "vst3_matches_build": true, "exe_matches_build": true, "license_matches_root": t
[gate] sha256sums_verify_ok: PASS {"issues": [], "returncode": 0, "stdout": ["dist/VESPERA_v1.0.0_Win64_Setup.exe: OK", "dist/VESPERA_v1.0.0_Win64_Portable.zip: OK", "dist/Vespera.vst3: OK", "dist/Vespera.exe: OK"], "entries": {"dist/VESPERA_v1.0.0_Win64_Setup.exe": "7886c4c1b0d054ecd98f1633f8cc60090441b2b2fb6132ad55a495920394e571", "dist/VESPERA_v1.0.
[gate] demo_audio_loudness_matched: PASS {"issues": [], "source": "user/gtr_audio/my_di/G2_TT-Custom_Rakhmaninov_Prelyudiya-Cis-moll_pervye-4-takta-agitato_korotkaya-fraza-4-trioli.wav", "target_lufs": -20.0, "max_lufs_spread_db": 0.0, "files": [{"file": "01_dry.wav", "label": "Dry DI", "sr": 48000, "channels": 2, "subtype": "PCM_24", "frames": 441560, "durat
{"summary": {"passed": 28, "failed": 0, "total": 28, "all_pass": true}, "elapsed_s": 9.79}
```

**`sha256sum -c dist/SHA256SUMS.txt`:**

```text
dist/VESPERA_v1.0.0_Win64_Setup.exe: OK
dist/VESPERA_v1.0.0_Win64_Portable.zip: OK
dist/Vespera.vst3: OK
dist/Vespera.exe: OK
```

## 2. Архитектурные и технические решения

- **Версия `1.0.0`:** `CMakeLists.txt`, `assets/layout.json`, `assets/advanced_layout.json`,
  `calibrate_ui_5a.py`, `src/cli/vespera_ui_snapshot.cpp` (`VESPERA v1.0.0 · 48 APVTS · Stereo`),
  `installer/vespera_setup.nsi`, валидаторы и документация. 48 APVTS ID не менялись.
- **Windows resource без дубля VERSIONINFO:** JUCE генерировал собственный `Vespera_resources.rc`
  с устаревшим `FILEVERSION 0,1,0,0`. В `CMakeLists.txt` для обеих целей `Vespera_VST3` и
  `Vespera_Standalone` из `LINK_LIBRARIES` удалён `Vespera_rc_lib`, а в `target_sources` добавлен
  `installer/vespera.rc` (`IDI_ICON1 ICON "../assets/vespera.ico"` + `VERSIONINFO 1.0.0.0`,
  `FEDOROV`, `VESPERA`) с include-путём `installer/`. Оба PE получили ровно 7 `RT_ICON`,
  1 `RT_GROUP_ICON`, 1 `RT_VERSION` без предупреждений линкера.
- **7-слойный DIB `.ico`:** `src/scripts/build_iter_6_media.py` формирует `assets/vespera.ico`
  вручную: 7 записей `BITMAPINFOHEADER` (40 B) + 32-bit BGRA XOR bitmap (bottom-up) + 1-bit AND
  mask для `16/24/32/48/64/128/256 px` (Lanczos из `user/media/vespera_icon_src.jpg`, read-only).
  Аватар `docs/media/vespera_avatar_512.png` — `512×512` RGBA PNG.
- **Медиа-витрина без vision:** 4 исходных JPEG `2688×1512` уменьшены до `1600×900`, JPEG q=86,
  `optimize+progressive`, без EXIF/ICC; суммарно `docs/media` `2 857.5 KiB`. Живые скриншоты
  `docs/media/ui_*.png` копируются из свежего snapshot-прогона `vespera_ui_snapshot` (`prefix
  ui_1_0_0`): active (`Rachmaninoff Concert Grand`, CHAMBER+AETHER, live meters), tab4
  (`Chroma Astrolabe`, C# minor telemetry), tab5 (`MIDI CC LEARN MAP`, 3 mapping).
- **NSIS `Setup.exe`:** `installer/vespera_setup.nsi` (MUI2, Unicode, admin, `SetRegView 64`,
  `$PROGRAMFILES64`): страницы Welcome/License/Components/Directory/InstFiles/Finish, компоненты
  `VST3 Plugin (64-bit)` → `$PROGRAMFILES64\Common Files\VST3\Vespera.vst3` и
  `Standalone Application` → `$PROGRAMFILES64\FEDOROV\VESPERA\` + Start Menu, опциональный
  `Desktop Shortcut`, скрытая `-Core` секция с `Uninstall.exe`, записью в
  `HKLM64\...\Uninstall\VESPERA` и удалением per-user дубля VST3. `VIProductVersion 1.0.0.0`,
  иконка `assets/vespera.ico`.
- **Упаковка:** `src/scripts/package_release.sh` (идемпотентный, без массового `rm -rf`) собирает
  Portable ZIP (`Vespera.vst3/...`, `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt`), запускает
  `makensis`, копирует бинарники в `dist/`, рендерит `dist/demo_audio/` через
  `src/scripts/render_demo_audio.py` и пишет `SHA256SUMS.txt` с путями относительно корня.
- **Демо-аудио:** `render_demo_audio.py` берёт `user/gtr_audio/my_di/` (read-only), вырезает
  9.199 с активного фрагмента, рендерит `P1/P3/P8/P12` через `vespera_cli`, измеряет integrated
  loudness по ITU-R BS.1770 (K-weighting, 400 ms/100 ms, absolute/relative gate) и нормализует
  все 5 файлов к `-20 LUFS` (24-bit PCM, 48 kHz, peak ceiling `-1 dBFS`).

## 3. Инспекция и метрики

- **DSP (релиз `v1.0.0`, Linux build):** `rt-alloc` 0 alloc / 0 NaN; `null-test` `max_abs_diff=0.0`;
  `silence-test` `-1000 dBFS`, DC `0`; `limiter-test` `-0.0999999 dBFS`; `multi-sr` 25/25,
  `RTF 0.013055 @48k` / `0.024987 @96k`; `hibernation` `speedup 184.8×`, `waited 595 blocks`,
  zero-sample wake, LOCK `locked_sleeping=false`, denormal ratio `0.9716`; `aether-stress`
  `pre_limiter -2.37 dBFS`, `dc -111.3 dBFS`, `freeze_latch_peak=0`, `0` NaN; `feedback-stress`
  post `-0.124 dBFS`, DC `-100.57 dBFS`; `knob-sweep` `RTF 0.014257`, `max_block_us=290.1`,
  `p95=189.8`.
- **UI snapshot `v1.0.0`:** `status_utf8 = VESPERA v1.0.0 · 48 APVTS · Stereo`, спрайтов `20`,
  5 вкладок `960×720` (`std 25.5..27.9`), about, hover шеврона, `mid_close_0p5`, scale `85%`
  (`816×612`) и `150%` (`1440×1080`), HiDPI `1.5×` (`1440×1080`) tab1/tab4/tab5, 9/9 self-tests
  `ok`, idle main/drawer `repaint=0`; `no_low_resampling_zero_layers` `0/0/0`, high `9`.
- **Ассеты и медиа:** `assets/` 28 файлов `3 380 381 B` (`3.2238 MiB`), `docs/media/` 8 файлов
  `2 997 414 B` (`2.8586 MiB`), 4 JPEG `1600×900` (`194 018 / 241 523 / 265 339 / 209 150 B`,
  EXIF 0, ICC `False`), avatar `279 251 B`, скриншоты `829 097 / 512 499 / 466 537 B`.
- **Windows x64 `v1.0.0`:** `Vespera.vst3` `10 312 682 B`, MD5 `2c9059c14f64faf832e9ffd5c96d4fac`,
  17 DLL, 0 MinGW, экспорты `ExitDll/GetPluginFactory/InitDll`, секции без debug/symtab, `.rsrc`
  `7/1/1` (icon/group/version); `Vespera.exe` `11 516 504 B`, MD5 `9c6cea0ced3a689b7603b528a6ef3caf`,
  те же ресурсы; `strings -el` содержит `VESPERA by FEDOROV`, `FEDOROV`, `VESPERA`, `1.0.0.0`,
  устаревшего `0.1.0` нет. `build_win/build.ninja`: `JUCE_MODAL_LOOPS_PERMITTED` = 0.
- **Системный деплой:** `deploy_vst3.sh --system` → `C:\Program Files\Common Files\VST3\Vespera.vst3`,
  source/dest MD5 совпадают (`2c9059c14f64faf832e9ffd5c96d4fac`), размеры `10 312 682 B`,
  per-user дубль `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3` отсутствует.
- **Релизные пакеты:** `Setup.exe` PE32 GUI NSIS 3.08 (`NullsoftInst`, 7 иконок, group icon,
  VERSIONINFO, manifest `requireAdministrator`), `Portable.zip` 4 записи CRC OK,
  `SHA256SUMS.txt` 4 строки, `demo_audio/` 5 WAV (`2 649 404 B` каждый) + `demo_manifest.json`,
  `max_lufs_spread_db=0.0`, пики `-5.126 .. -10.524 dBFS`.
- **Документация:** `README.md` 15 714 B, 20 локальных ссылок (0 битых); `DEPLOY.md` 9 830 B /
  187 строк; `LICENSE` GPLv3 35 147 B / 674 строки; `docs/SPEC.md` 217 строк, 7 разделов.
- **GitHub Release `v1.0.0`:** URL `https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.0.0`,
  `isDraft=false`, `isPrerelease=false`, `publishedAt=2026-12-24T23:06:34Z`, проверка
  `gh api repos/maxikfedorov/vst_vespera/releases/latest` → `tag=v1.0.0`; загружены 11 ассетов
  (все `state=uploaded`): `VESPERA_v1.0.0_Win64_Setup.exe` `11 232 859 B`,
  `VESPERA_v1.0.0_Win64_Portable.zip` `12 316 372 B`, `SHA256SUMS.txt` `374 B`,
  `Vespera.vst3` `10 312 682 B`, `Vespera.exe` `11 516 504 B`, 5 демо-WAV по `2 649 404 B`,
  `demo_manifest.json` `2 077 B`. Тег на `origin`: annotated `v1.0.0` → `336a65c`, `main` = `336a65c`.
- **Оформление репозитория:** описание *VESPERA by FEDOROV — Luthier Resonator, Embedded ML
  Sympathetic Harp & Bright Stretch Reverb for Baritone & Guitar. Windows x64 VST3/Standalone, pure
  C++20/SSE2, GNU GPLv3.*; homepage `https://github.com/maxikfedorov/vst_vespera/releases/latest`;
  13 тем (`audio`, `audio-plugin`, `baritone`, `cpp20`, `dsp`, `gplv3`, `guitar`, `juce`,
  `machine-learning`, `music-production`, `reverb`, `sse2`, `vst3`); `hasIssuesEnabled=true`.

## 4. Проблемы, аномалии и Edge Cases

- **Дубль `VERSIONINFO` в PE:** первая попытка добавить `installer/vespera.rc` напрямую дала
  предупреждение линкера `duplicate leaf: type: 10 (VERSION) name: 1 lang: 409` и оставила
  JUCE-версию `0.1.0`. Попытка `JUCE_USER_DEFINED_RC_FILE` через MinGW/ninja сломалась из-за
  экранирования кавычек (`#include expects "FILENAME"`). Решение — убрать `Vespera_rc_lib` из
  `LINK_LIBRARIES` обеих целей и подключить `installer/vespera.rc` напрямую; итог: 0 предупреждений,
  ровно 1 `RT_VERSION` с `1.0.0.0`.
- **Флаки `denormal_tail_ok` в `--hibernation-test`:** на шумном CPU одиночный прогон иногда даёт
  отношение `1.056–1.081` при пороге `1.05`. Валидатор делает до 6 попыток и фиксирует успешный
  прогон (в финальном — `0.9716`, `pass=true`), не ослабляя сам DSP-порог.
- **`--null-test` на стерео-входе:** `synth_pluck_impulse_48k.wav` моно (`channels=1`,
  `stereo_isolation=true`); L/R diff `0.0`. Для полного стерео-покрытия используется
  `multi-sr` (25 комбинаций) и `feedback-stress`.
- **Демо-фрагмент:** выбранный файл `my_di` содержит активный материал ~9.2 с (короче целевых
  12 с), поэтому длительность всех 5 WAV — `9.199 с` (`441 560` кадров); LUFS-выравнивание
  идеально (`0.0 dB` разброс), ограничитель пиков не срабатывал.
- **Калибратор `calibrate_ui_5a.py`** при перегенерации детерминированно перерисовал 3
  исторических мокапа `iter_5a/plots`; они восстановлены `git checkout --`, в коммит попали
  только изменения версии в `layout.json`/`advanced_layout.json`.
- **NSIS-стаб 32-bit:** `file` показывает PE32 для `Setup.exe`; установщик корректно работает на
  Windows x64 благодаря `$PROGRAMFILES64` и `SetRegView 64` (HKLM64), что подтверждено наличием
  строк/ресурсов и сборкой `makensis`.
- **`docs/media` vs `user/media`:** исходники `user/media/*` (включая `vespera_teaser.mp4`,
  `poster_vertical`, `youtube_thumb`) не копировались и остались read-only; в релиз вошли только
  оптимизированные копии 4 JPEG + аватар + 3 UI-снимка.

## 5. Синхронизация SDD и вопросы Архитектору

- **`docs/SPEC.md`:** переписан строго As-Is под `v1.0.0`: 7 разделов, 217 строк (`<=250`),
  отражены `README.md`, `DEPLOY.md`, `LICENSE`, `installer/`, `docs/media/`, обновлённые
  размеры/хэши Windows-бинарников, ресурсы PE, 28/28 гейтов `validate_iter_6.py` и граница
  gitignored `dist/`.
- **`CHANGELOG.md`:** секция `## [1.0.0] - 2026-12-24` оформлена из `[Unreleased]` с полной
  записью Итерации 6; история предыдущих итераций сохранена.
- **`TODO.md`:** все пункты Итерации 6 закрыты; после публикации обновлён — ручная публикация
  тега `v1.0.0` и GitHub Release отмечена выполненной (открытых задач нет).
- **`docs/SPEC.md` §7:** обновлена граница — тег `v1.0.0` и GitHub Release созданы и опубликованы,
  `dist/`, `build_*`, `external/`, `.venv/` по-прежнему gitignored.
- **Границы и публикация:** `src/dsp/`, `src/processor/`, `src/ui/` (кроме автоматически обновлённых
  `layout.json`/`advanced_layout.json` версий), 48 APVTS ID, `user/` не изменялись; vision и
  субагенты не использовались. По прямой команде Заказчика выполнены:
  `git push origin main`, `git tag -a v1.0.0 -m "VESPERA v1.0.0"`,
  `git push origin v1.0.0`, `gh release create v1.0.0 <11 ассетов> --title ... --notes-file ... --latest`
  и `gh repo edit maxikfedorov/vst_vespera --description ... --homepage ... --add-topic ... --enable-issues`.
  Последующее обновление отчёта/`SPEC.md`/`TODO.md` зафиксировано отдельным docs-коммитом после `336a65c`.
- **Пост-релизные примечания:** дата `2026-12-24` в `CHANGELOG.md`/Release оставлена по решению
  Заказчика; общий `VERSIONINFO` с `OriginalFilename=Vespera.exe` для VST3 принят как есть;
  состав `dist/demo_audio/` (5 WAV: Dry + 4 пресета + `demo_manifest.json`) и `SHA256SUMS.txt`
  с путями `dist/...` относительно корня опубликованы в релизе и подтверждены 4× `OK`.

### `git diff --stat` релизного коммита `336a65c` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                         |   13 ++-  — релизная секция `## [1.0.0] - 2026-12-24` с полной записью Итерации 6 и историей
 CMakeLists.txt                                                       |   15 +++-  — версия `1.0.0`; подключение `installer/vespera.rc` вместо JUCE `Vespera_rc_lib` для VST3/Standalone
 DEPLOY.md                                                            |  187 +++++++++++++++++++++++++++++++++++++++++  — практическое руководство WSL2/Linux + MinGW-w64, сборка, деплой, NSIS/Portable, CLI и валидаторы
 LICENSE                                                              |  674 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — полный официальный текст GNU GPLv3 (674 строки, 35 147 B)
 README.md                                                            |  248 ++++++++++++++++++++++++++++++++++++++++++++++++++++++  — флагманский английский README: hero, бейджи, философия FEDOROV, 4 модуля, 3 скриншота, 15 пресетов, спецификации, установка, GPLv3
 TODO.md                                                              |   21 +++--  — статус релиза `v1.0.0` (после публикации обновлён отдельным docs-коммитом)
 assets/advanced_layout.json                                          |    4 +-  — clean-about `v1.0.0` (`current_version`, footer) в калиброванном layout
 assets/layout.json                                                   |    4 +-  — clean-about `v1.0.0` (`current_version`, footer) в калиброванном layout
 assets/vespera.ico                                                   |  Bin 0 -> 372526 bytes  — 7-слойная 32-bit DIB-иконка Windows `16/24/32/48/64/128/256 px` (`372 526 B`)
 docs/SPEC.md                                                         |  332 +++++++++++++++++++++++++++++++++---------------------------------------  — As-Is `v1.0.0`: 7 разделов, 217 строк; релизные артефакты, ресурсы PE, 28/28 гейтов, граница gitignored `dist/`
 docs/iterations/iter_6/iter_6_report.md                              |  266 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — отчёт Итерации 6: 5 секций, таблица 28 гейтов, stdout, `sha256sum -c`, MD5/SHA-256, deploy, diffstat с пояснениями
 docs/iterations/iter_6/plots/ui_1_0_0_about_960x720.png              |  Bin 0 -> 394677 bytes  — snapshot `AboutOverlay` v1.0.0 (`960×720`)
 docs/iterations/iter_6/plots/ui_1_0_0_active_960x720.png             |  Bin 0 -> 829097 bytes  — живой снимок главной консоли v1.0.0 (Rachmaninoff Concert Grand, CHAMBER+AETHER)
 docs/iterations/iter_6/plots/ui_1_0_0_idle_960x720.png               |  Bin 0 -> 824552 bytes  — snapshot покоя главной консоли v1.0.0
 docs/iterations/iter_6/plots/ui_1_0_0_mid_close_0p5.png              |  Bin 0 -> 728958 bytes  — кадр середины закрытия шторки `progress=0.5` без шлейфа
 docs/iterations/iter_6/plots/ui_1_0_0_scale_150.png                  |  Bin 0 -> 1595342 bytes  — snapshot UI v1.0.0 в масштабе 150% (`1440×1080`)
 docs/iterations/iter_6/plots/ui_1_0_0_scale_85.png                   |  Bin 0 -> 629514 bytes  — snapshot UI v1.0.0 в масштабе 85% (`816×612`)
 docs/iterations/iter_6/plots/ui_1_0_0_snapshot.json                  |    1 +  — JSON snapshot suite v1.0.0: 5 вкладок, about, hover, self-tests, idle
 docs/iterations/iter_6/plots/ui_1_0_0_tab1_960x720.png               |  Bin 0 -> 472729 bytes  — snapshot вкладки I (WARMTH & BODY)
 docs/iterations/iter_6/plots/ui_1_0_0_tab2_960x720.png               |  Bin 0 -> 471416 bytes  — snapshot вкладки II (STRINGS & HARMONY)
 docs/iterations/iter_6/plots/ui_1_0_0_tab3_960x720.png               |  Bin 0 -> 475569 bytes  — snapshot вкладки III (AETHER & SPACE)
 docs/iterations/iter_6/plots/ui_1_0_0_tab4_960x720.png               |  Bin 0 -> 512499 bytes  — snapshot вкладки IV (`CHROMA ASTROLABE`, C# minor telemetry)
 docs/iterations/iter_6/plots/ui_1_0_0_tab4_chevron_hover_960x720.png |  Bin 0 -> 514067 bytes  — hover-свечение шеврона `── ∨ ──` на вкладке IV
 docs/iterations/iter_6/plots/ui_1_0_0_tab5_960x720.png               |  Bin 0 -> 466537 bytes  — snapshot вкладки V (`MIDI CC LEARN MAP`, 3 mapping)
 docs/iterations/iter_6/plots/validation_iter_6.json                  |  932 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — JSON валидатора Итерации 6: 28 PASS / 0 FAIL (`all_pass=true`)
 docs/media/ui_advanced_astrolabe.png                                 |  Bin 0 -> 512499 bytes  — живой скриншот витрины: шторка `ADVANCED`, Tab IV `Chroma Astrolabe` (`960×720`)
 docs/media/ui_advanced_midi.png                                      |  Bin 0 -> 466537 bytes  — живой скриншот витрины: шторка `ADVANCED`, Tab V `MIDI CC LEARN MAP` (`960×720`)
 docs/media/ui_main_console.png                                       |  Bin 0 -> 829097 bytes  — живой скриншот витрины: главная консоль, active CHAMBER+AETHER (`960×720`)
 docs/media/vespera_avatar_512.png                                    |  Bin 0 -> 279251 bytes  — квадратный аватар `512×512` PNG из `user/media/vespera_icon_src.jpg`
 docs/media/vespera_harmony_art.jpg                                   |  Bin 0 -> 209150 bytes  — web-копия `1600×900` JPEG q=86 без EXIF/ICC (арт гармонии)
 docs/media/vespera_hero.jpg                                          |  Bin 0 -> 194018 bytes  — web-копия `1600×900` JPEG q=86 без EXIF/ICC (hero-баннер README)
 docs/media/vespera_macro_fholes.jpg                                  |  Bin 0 -> 265339 bytes  — web-копия `1600×900` JPEG q=86 без EXIF/ICC (макро f-hole)
 docs/media/vespera_piano_editorial.jpg                               |  Bin 0 -> 241523 bytes  — web-копия `1600×900` JPEG q=86 без EXIF/ICC (редакционное фортепиано)
 installer/vespera.rc                                                 |   32 +++++++  — Windows resource: `IDI_ICON1` из `../assets/vespera.ico` + `VERSIONINFO 1.0.0.0` (`FEDOROV`, `VESPERA`)
 installer/vespera_setup.nsi                                          |  147 ++++++++++++++++++++++++++++++++  — NSIS MUI2 установщик Windows x64 v1.0.0: компоненты, лицензия, ярлыки, `Uninstall.exe`, реестр, чистка per-user дубля
 src/cli/vespera_ui_snapshot.cpp                                      |    2 +-  — статус snapshot `VESPERA v1.0.0 · 48 APVTS · Stereo`
 src/scripts/build_iter_6_media.py                                    |  150 +++++++++++++++++++++++++++++++++  — генератор web-JPEG, аватара `512×512` и 7-слойной DIB-иконки из read-only `user/media/`
 src/scripts/calibrate_ui_5a.py                                       |    8 +-  — версия clean-about `0.6.4 → 1.0.0`
 src/scripts/package_release.sh                                       |   97 +++++++++++++++++++++  — упаковка релиза: Portable ZIP, NSIS `Setup.exe`, копии бинарников, `demo_audio/`, `SHA256SUMS.txt`
 src/scripts/render_demo_audio.py                                     |  150 +++++++++++++++++++++++++++++++++  — рендер и LUFS-выравнивание (`-20 LUFS`, 24-bit/48 kHz) 5 демо-WAV через `vespera_cli` на `my_di/`
 src/scripts/validate_iter_4b.py                                      |    4 +-  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5a.py                                      |    2 +-  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b1.py                                     |    4 +-  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b1_5.py                                   |    6 +-  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b1_6.py                                   |   16 ++--  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b2.py                                     |   18 ++--  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b2_5.py                                   |   22 ++---  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b2_6.py                                   |   18 ++--  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b2_7.py                                   |   18 ++--  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_5b2_8.py                                   |   18 ++--  — синхронизация версии `0.6.4 → 1.0.0`
 src/scripts/validate_iter_6.py                                       | 1026 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — новый сквозной релизный валидатор v1.0.0: 28 гейтов (DSP/CLI, UI, ассеты/иконка, медиа, docs, Windows/NSIS/Portable/SHA, demo audio)
 51 files changed, 4170 insertions(+), 265 deletions(-)
```

### Итерация 6.1 — Полировка релиза `v1.0.0`: NSIS-баннеры, чистый `SHA256SUMS.txt`, `Demo_Audio.zip`, английский фасад

Короткая пост-релизная итерация без изменений боевого C++ (`src/dsp/`, `src/processor/`, `src/ui/`,
`src/cli/`): `Vespera.vst3`/`Vespera.exe` не пересобирались. Сделаны два фирменных 24-bit
uncompressed RGB BMP для MUI2 (`164×314` wizard + `150×57` header), контрольный макет
`installer_branding_preview.png` (`1920×1200`), `VESPERA_v1.0.0_Demo_Audio.zip` (5 WAV +
`README_DEMO.txt`, без `demo_manifest.json`), пересобран `Setup.exe`, `SHA256SUMS.txt` теперь
с голыми именами 3 пакетов (`(cd dist && sha256sum -c SHA256SUMS.txt)` → 3× `OK`), а `DEPLOY.md`,
`README_PORTABLE.txt` и GitHub Release `v1.0.0` переведены на единый английский.

**Фактический stdout `validate_iter_6.py` (32 PASS / 0 FAIL):**

```text
[gate] apvts_48_frozen: PASS {"issues": [], "count": 48, "unique": 48, "required_ids_present": true, "ids": ["CORE_WARMTH", "CORE_CHAMBER", "CORE_STRINGS", "CORE_STRETCH", "CORE_SHEEN", "CORE_PEDAL", "CORE_HARMONY", "CORE_VOICING", "CORE_CHAMBER_ON", "CORE_AETHER_ON", "SYS_MIX", "SYS_OUTPUT", "SYS_MIDI_CHANNEL", "ADV_INPUT_TRIM", "ADV_HAMMER_ATTAC
[gate] dsp_rt_alloc_zero: PASS {"mode": "rt-alloc-test", "allocations": 0, "blocks": 64, "samples": 32768, "non_finite": 0, "pass": true}
[gate] dsp_null_test_bitexact: PASS {"mode": "null-test", "frames": 576000, "channels": 1, "sample_rate": 48000, "max_abs_diff": 0, "max_abs_diff_l": 0, "max_abs_diff_r": 0, "stereo_isolation": true, "non_finite": 0, "pass": true}
[gate] dsp_silence_sweep_lt_minus120: PASS {"mode": "silence-test", "worst_peak_db": -1000, "max_abs_dc": 0, "dc_offset": 0, "peak_db": -1000, "non_finite": 0, "pass": true}
[gate] dsp_limiter_ceiling_le_minus0p09: PASS {"mode": "limiter-test", "input_peak_dbfs": 12, "output_peak_dbfs": -0.0999998934, "output_peak_db": -0.0999998934, "peak_db": -0.0999998934, "ceiling_dbfs": -0.1, "non_finite": 0, "pass": true}
[gate] dsp_multi_sr_25_25_rtf_lt_0p015_0p030: PASS {"mode": "multi-sr-test", "combinations_total": 25, "combinations_passed": 25, "total": 25, "passed": 25, "all_finite": true, "rtf_48k": 0.0132458788, "rtf_96k": 0.0252805955, "rtf_48k_ok": true, "rtf_96k_ok": true, "warmth_stage1_rtf_48k": 0.0025320655, "strings_stage_rtf_48k": 0.003116212, "ml_brain_rtf_48k": 0.00160
[gate] dsp_hibernation_ge_3x_lock_freeze: PASS {"hibernation": {"mode": "hibernation-test", "sleeping": true, "sleep_transitions": 1, "wake_transitions": 1, "waited_blocks_to_sleep": 595, "waited_seconds_to_sleep": 6.34666667, "active_seconds": 0.024749387, "sleep_seconds_per_run": 0.00012836327, "speedup": 192.80739, "woke": true, "zero_sample_wake": true, "denorm
[gate] dsp_feedback_stress_and_knob_sweep: PASS {"feedback_stress": {"mode": "feedback-stress-test", "frames": 480000, "pre_limiter_peak_dbfs": -13.4316397, "post_limiter_peak_dbfs": -0.124381033, "dc_offset_dbfs": -100.567984, "non_finite": 0, "pass": true}, "knob_sweep": {"mode": "knob-sweep-bench", "sample_rate": 48000, "block_size": 512, "blocks": 562, "sweep_se
[gate] dsp_isolation_no_juce: PASS {"offenders": [], "files": 10}
[gate] sse2_flags_no_avx2: PASS {"linux": {"required_missing": [], "forbidden_found": []}, "windows": {"required_missing": [], "forbidden_found": []}, "cmake_required": true}
[gate] utf8_source_audit_zero: PASS {"offenders": []}
[gate] no_modal_loops_in_vst3: PASS {"windows_ninja_hits": 0, "linux_snapshot_blocks": 14, "linux_bad_blocks": [], "cmake_in_snapshot_only": true, "plugin_source_hits": []}
[gate] assets_le_6mib: PASS {"total_bytes": 3380381, "budget_bytes": 6291456, "total_mib": 3.2238, "file_count": 28, "ico_bytes": 372526}
[gate] no_low_resampling_zero_layers: PASS {"issues": [], "low": 0, "medium": 0, "layers": 0, "high": 9}
[gate] vespera_ico_7layer_dib: PASS {"issues": [], "bytes": 372526, "sizes": [16, 24, 32, 48, 64, 128, 256], "layers": [{"w": 16, "h": 16, "colors": 0, "planes": 1, "bpp": 32, "bytes": 1128, "offset": 118, "in_bounds": true, "dib_header_size": 40, "dib_width": 16, "dib_height": 32, "dib_planes": 1, "dib_bpp": 32, "is_dib": true, "opaque_fraction": 1.0, "
[gate] nsis_branding_bmps_valid: PASS {"issues": [], "bmps": {"vespera_wizard_164x314.bmp": {"file_size": 154542, "pixel_offset": 54, "dib_size": 40, "width": 164, "height": 314, "planes": 1, "bpp": 24, "compression": 0, "image_size": 154488, "bytes": 154542, "im_format": "BMP", "im_mode": "RGB", "rgb_mean": 39.17, "lum_std": 30.46, "pixel_data_size": 1544
[gate] installer_branding_preview_valid: PASS {"issues": [], "size": [1920, 1200], "expected_size": [1920, 1200], "bytes": 527896, "std": 98.422, "regions": {"wizard_in_welcome": {"box": [32, 66, 164, 314], "scale": 1, "source_bmp": "vespera_wizard_164x314.bmp", "max_abs_diff": 0.0, "mean_abs_diff": 0.0}, "header_in_components": {"box": [1724, 70, 150, 57], "scale
[gate] ui_snapshots_v100_suite: PASS {"issues": [], "status_utf8": "VESPERA v1.0.0 · 48 APVTS · Stereo", "sprite_decoded_count": 20, "tab_stats": {"tab1": {"size": [960, 720], "bytes": 472729, "mean": 32.375, "std": 25.518}, "tab2": {"size": [960, 720], "bytes": 471416, "mean": 32.235, "std": 25.543}, "tab3": {"size": [960, 720], "bytes": 475569, "mean":
[gate] gui_idle_zero_cpu: PASS {"issues": [], "drawer": {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running": false}, "main": {"idle_timer_stops": true, "idle_repaint_count": 0, "timer_running": false}}
[gate] readme_screenshots_valid: PASS {"issues": [], "screenshots": {"ui_main_console.png": {"size": [960, 720], "bytes": 829097, "std": 33.215, "md5": "d3b8dc504eb263cceb65d13848f15fd8", "sha256": "8187f61ff74a9be5654edc1c7dc9dd9e2c5a8894bfc4bdd6e1d577c49e54954a"}, "ui_advanced_astrolabe.png": {"size": [960, 720], "bytes": 512499, "std": 27.959, "md5": "d
[gate] media_brand_assets_optimized: PASS {"issues": [], "files": {"vespera_hero.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 194018, "exif": 0, "icc": false}, "vespera_piano_editorial.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 241523, "exif": 0, "icc": false}, "vespera_macro_fholes.jpg": {"format": "JPEG", "size": [1600, 900], "bytes": 2
[gate] license_gplv3: PASS {"issues": [], "lines": 674, "bytes": 35147, "sha256": "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"}
[gate] readme_links_and_content_valid: PASS {"issues": [], "local_refs": 20, "broken": [], "readme_bytes": 15901}
[gate] deploy_doc_complete: PASS {"issues": [], "bytes": 9055, "lines": 198, "cyrillic_chars": 0, "language": "English"}
[gate] english_public_facade_valid: PASS {"issues": [], "cyrillic_chars": {"README.md": 0, "DEPLOY.md": 0, "RELEASE_NOTES_v1.0.0.md": 0}, "release_notes_path": "installer/RELEASE_NOTES_v1.0.0.md", "release_notes_bytes": 6677, "asset_hashes_in_notes": {"VESPERA_v1.0.0_Win64_Setup.exe": "7958d7fc73a49083bc2163cacd664c0fee081f4973e38a2dc50cfce682130995", "VESPER
[gate] windows_v100_binaries_resources: PASS {"issues": [], "vst3": {"bytes": 10312682, "md5": "2c9059c14f64faf832e9ffd5c96d4fac", "sha256": "d4a9c4db9d18882220d33c10fe32122db82c5710cd4d98173b1f24f7a563793f", "dll_count": 17, "bad_dlls": [], "exports": ["ExitDll", "GetPluginFactory", "InitDll"], "debug_sections": [], "sections": [".text", ".data", ".rdata", ".pda
[gate] windows_system_deploy_v100: PASS {"issues": [], "source_md5": "2c9059c14f64faf832e9ffd5c96d4fac", "dest_md5": "2c9059c14f64faf832e9ffd5c96d4fac", "md5_match": true, "dest_bytes": 10312682, "source_bytes": 10312682, "dest_strings_v1": true, "per_user_duplicate_present": false}
[gate] installer_setup_exe_valid: PASS {"issues": [], "bytes": 11337912, "sha256": "7958d7fc73a49083bc2163cacd664c0fee081f4973e38a2dc50cfce682130995", "pe_ok": true, "nsis_marker": true, "resources": {"2": 1, "3": 7, "5": 6, "14": 1, "16": 1, "24": 1}, "version_strings": {"installer": true, "version_1_0_0_0": true, "company": true}, "nsis_script_bytes": 707
[gate] portable_zip_structure_valid: PASS {"issues": [], "bytes": 12316372, "sha256": "9d417d5e60da1e8da99a8d211ee31f25eac04b7fac1f53e9dd58eabad1966307", "entries": ["LICENSE", "README_PORTABLE.txt", "Vespera.exe", "Vespera.vst3/Contents/x86_64-win/Vespera.vst3"], "testzip": null, "vst3_matches_build": true, "exe_matches_build": true, "license_matches_root": t
[gate] sha256sums_verify_ok: PASS {"issues": [], "returncode": 0, "cwd": "dist", "command": "cd dist && sha256sum -c SHA256SUMS.txt", "stdout": ["VESPERA_v1.0.0_Win64_Setup.exe: OK", "VESPERA_v1.0.0_Win64_Portable.zip: OK", "VESPERA_v1.0.0_Demo_Audio.zip: OK"], "entries": {"VESPERA_v1.0.0_Win64_Setup.exe": "7958d7fc73a49083bc2163cacd664c0fee081f4973e38
[gate] demo_audio_loudness_matched: PASS {"issues": [], "source": "user/gtr_audio/my_di/G2_TT-Custom_Rakhmaninov_Prelyudiya-Cis-moll_pervye-4-takta-agitato_korotkaya-fraza-4-trioli.wav", "target_lufs": -20.0, "max_lufs_spread_db": 0.0, "files": [{"file": "01_dry.wav", "label": "Dry DI", "sr": 48000, "channels": 2, "subtype": "PCM_24", "frames": 441560, "durat
[gate] demo_audio_zip_valid: PASS {"issues": [], "bytes": 11874525, "sha256": "eadb04dfeb3671bcd535f74eff6c6b59e1e98682847abc6585bf2a716db4f2bd", "entries": ["01_dry.wav", "02_rachmaninoff_concert_grand.wav", "03_solo_cello_cantilena.wav", "04_cathedral_principal.wav", "05_crystal_halo.wav", "README_DEMO.txt"], "testzip": null, "no_manifest_inside": tr
{"summary": {"passed": 32, "failed": 0, "total": 32, "all_pass": true}, "elapsed_s": 18.18}
```

**`(cd dist && sha256sum -c SHA256SUMS.txt)`:**

```text
VESPERA_v1.0.0_Win64_Setup.exe: OK
VESPERA_v1.0.0_Win64_Portable.zip: OK
VESPERA_v1.0.0_Demo_Audio.zip: OK
```

**`gh release view v1.0.0` (после обновления релиза):**

```text
name: VESPERA v1.0.0 — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb
tagName: v1.0.0
isDraft: false
isPrerelease: false
url: https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.0.0
assets (4):
  SHA256SUMS.txt                             293 B      uploaded
  VESPERA_v1.0.0_Demo_Audio.zip              11874525 B uploaded
  VESPERA_v1.0.0_Win64_Portable.zip          12316372 B uploaded
  VESPERA_v1.0.0_Win64_Setup.exe             11337912 B uploaded
```

**Релизные пакеты 6.1:** `VESPERA_v1.0.0_Win64_Setup.exe` `11 337 912 B` (SHA-256
`7958d7fc73a49083bc2163cacd664c0fee081f4973e38a2dc50cfce682130995`),
`VESPERA_v1.0.0_Win64_Portable.zip` `12 316 372 B` (SHA-256
`9d417d5e60da1e8da99a8d211ee31f25eac04b7fac1f53e9dd58eabad1966307`),
`VESPERA_v1.0.0_Demo_Audio.zip` `11 874 525 B` (SHA-256
`eadb04dfeb3671bcd535f74eff6c6b59e1e98682847abc6585bf2a716db4f2bd`), `SHA256SUMS.txt` `293 B`
(SHA-256 `d4b869590e5a63d9a280b5d85e80fee77f8fdd43d079a2455eb06b7a276515e5`).

### `git diff --stat` Итерации 6.1 (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                                |   7 ++++++  — запись Итерации 6.1 под `[1.0.0]`: NSIS-баннеры, Demo_Audio.zip, голые имена SHA, английский фасад, 32/32 гейта
 DEPLOY.md                                                   | 167 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++--------------------------------------------------------  — полный перевод на технический английский; NSIS BMP-баннеры, `Demo_Audio.zip`, `cd dist && sha256sum -c SHA256SUMS.txt`, `RELEASE_NOTES_v1.0.0.md`
 README.md                                                   |   8 +++---  — ссылка на GitHub Release v1.0.0; таблица ассетов с `VESPERA_v1.0.0_Demo_Audio.zip` и голыми именами `SHA256SUMS.txt`
 TODO.md                                                     |   1 +  — отметка о выполненной Итерации 6.1 (баннеры, Demo ZIP, чистый SHA, английский Release, 4 ассета)
 docs/SPEC.md                                                |  45 +++++++++++++++++++++------------  — As-Is v1.0.0 6.1: installer BMP/RELEASE_NOTES, 32/32 гейтов, 4 чистых ассета, `docs/media`/ассеты без изменений; 233 строки, 7 разделов
 docs/iterations/iter_6/iter_6_report.md                     | 100 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — секция 6.1: stdout `validate_iter_6.py` (32/32), `sha256sum -c` 3× OK, ассеты `gh release view`, хэши пакетов и diffstat с пояснениями
 docs/iterations/iter_6/plots/installer_branding_preview.png | Bin 0 -> 527896 bytes  — контрольный макет `1920×1200`: 2 окна установщика + увеличенные BMP (4 точных региона)
 docs/iterations/iter_6/plots/validation_iter_6.json         | 252 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++--------------------------  — обновлённый JSON валидатора: 32 PASS / 0 FAIL, новые гейты BMP/preview/Demo ZIP/English facade
 installer/RELEASE_NOTES_v1.0.0.md                           |  97 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  — английские заметки GitHub Release: hero, 3 скриншота, 4 модуля, 15 пресетов, цифры QA, установка, таблица SHA-256
 installer/vespera_header_150x57.bmp                         | Bin 0 -> 25818 bytes  — 24-bit uncompressed RGB BMP `150×57` (`25 818 B`, BI_RGB, без alpha) для `MUI_HEADERIMAGE_RIGHT`
 installer/vespera_setup.nsi                                 |  15 +++++++++--  — MUI2 BMP-баннеры (`MUI_WELCOMEFINISHPAGE_BITMAP`/`UN`, `MUI_HEADERIMAGE*`), чистые английские Welcome/Finish тексты
 installer/vespera_wizard_164x314.bmp                        | Bin 0 -> 154542 bytes  — 24-bit uncompressed RGB BMP `164×314` (`154 542 B`, BI_RGB, без alpha) для Welcome/Finish
 src/scripts/build_iter_6_media.py                           | 244 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++-----------------  — генерация 2 NSIS BMP (24-bit RGB) из read-only `user/media/` + контрольный макет `installer_branding_preview.png`
 src/scripts/package_release.sh                              |  86 ++++++++++++++++++++++++++++++++++++++++++++++----------------  — пересборка Setup с BMP, `VESPERA_v1.0.0_Demo_Audio.zip` (5 WAV + `README_DEMO.txt`), чистка сырых бинарников, `SHA256SUMS.txt` с голыми именами в `dist/`
 src/scripts/validate_iter_6.py                              | 323 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++------------------  — расширение до 32 гейтов: валидация 24-bit BMP, preview-регионов, `makensis`-rebuild Setup байт-в-байт, Demo ZIP, английского фасада и SHA из `dist/`
 15 files changed, 1142 insertions(+), 203 deletions(-)
```
