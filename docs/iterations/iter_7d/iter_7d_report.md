# Iteration 7D Report — релиз VESPERA v1.1.0, CI matrix, macOS Universal и локальный QA

## 1. Executive Summary

Итерация `7D` выполнена: версия поднята `1.0.0 → 1.1.0`, создан трёхплатформенный GitHub Actions CI
(`linux-gcc`, `windows-msvc`, `macos-universal`), macOS Universal упаковка, обновлён Windows-упаковщик
с поддержкой MSVC/`moduleinfo.json`, обновлён английский публичный фасад и витрина `docs/media/`,
пересобран и задеплоен Windows MinGW `v1.1.0`. `src/dsp/` и визуал `src/ui/` не менялись; 48 APVTS ID
заморожены; `user/` read-only; vision и субагенты не использовались; `git push`, `git tag` и
`gh release` **не выполнялись**.

| Гейт / проверка | Статус | Ключевые цифры/факты |
|---|---|---|
| `src/scripts/validate_iter_7d.py` → `validation_iter_7d.json` | **PASS** | **21 PASS / 0 FAIL** (`all_pass=true`) |
| Версия `1.1.0` | **PASS** | CMake, RC `1,1,0,0`/`1.1.0.0`, NSIS, layout/advanced JSON, скрипты, snapshot, пакетные скрипты |
| Витрина `docs/media/` | **PASS** | 3 скриншота точно совпадают со свежими `ui_1_1_0_*` (`active`/`tab4`/`tab5`), `960×720` |
| UI snapshot suite `v1.1.0` | **PASS** | 23/23 self-tests, статус `VESPERA v1.1.0 · 48 APVTS · Stereo`, `idle_repaint_count=0` |
| UI `7C.3` инварианты | **PASS** | halo `40%` pedal / `25%` brass, `HARMONY` без scrim, `SettingsPopover`, `AboutOverlay`, paint hygiene |
| DSP/CLI `7B` регрессия | **PASS** | 48 APVTS, RT-alloc 0, null 0.0, silence < -120 dBFS, limiter <= -0.09 dBFS, multi-SR `RTF 0.01482/0.02741`, hibernation `198.24×`, ragged 0 alloc/NaN, aether-zip, WCET |
| Портируемость MSVC/ARM64 | **PASS** | `GetThreadTimes`/`clock_gettime`/`steady_clock`; NEON/`FPCR.FZ`; `/MT`; `_USE_MATH_DEFINES`; нет `M_PI`/`ssize_t` |
| Английский фасад | **PASS** | 0 кириллицы в `README.md`, `DEPLOY.md`, `RELEASE_NOTES_v1.1.0.md`, `package_macos.sh`; 0 битых локальных ссылок |
| CI YAML | **PASS** | Валидный YAML, 3 jobs, триггеры push/PR/dispatch/tags `v*`, все обязательные инструменты, нет публикации |
| Скрипты упаковки | **PASS** | `bash -n` OK; `package_macos.sh` исполняемый, zip/`README_MACOS`/installer/xattr/lipo/SHA-256 |
| Локальные пакеты `v1.1.0` | **PASS** | Setup `11 620 481 B`, Portable `12 622 652 B`, Demo `11 874 074 B`; `SHA256SUMS.txt` голые имена, 3× OK |
| Windows MinGW `v1.1.0` | **PASS** | `Vespera.vst3` `10 542 570 B` SHA-256 `b546a1f3…` (MD5 `af84a66b…`), `Vespera.exe` `11 747 416 B`, `VERSIONINFO 1.1.0.0`, 0 MinGW DLL, 3 экспорта, 0 modal loops |
| Системный деплой `v1.1.0` | **PASS** | Source/dest MD5 `af84a66b023de68bdd52a587a7a0647e`, per-user дубль отсутствует |
| `pluginval` / `vst3validator` / `auval` | **CI** | Локально отсутствуют; выполняются в GitHub Actions jobs `linux-gcc`/`windows-msvc`/`macos-universal` |

### Фактический stdout `validate_iter_7d.py`

```
[gate] build_linux_binaries: PASS
[gate] version_1_1_0_everywhere: PASS
[gate] assets_le_6mib: PASS
[gate] ui_snapshots_v110_suite_23_selftests: PASS
[gate] gui_idle_zero_cpu: PASS
[gate] ui_7c3_halo_40_25_and_harmony_no_scrim: PASS
[gate] ui_7c3_settings_about_and_paint_hygiene: PASS
[gate] docs_media_ui_screenshots_v110_fresh: PASS
[gate] dsp_cli_7b_v110_full_regression: PASS
[gate] dsp_isolation_and_strict_sse2_cfwr: PASS
[gate] portability_msvc_and_arm64_audit: PASS
[gate] utf8_source_audit_zero: PASS
[gate] no_modal_loops_in_vst3: PASS
[gate] english_public_facade_zero_cyrillic: PASS
[gate] github_actions_ci_yaml_valid: PASS
[gate] packaging_scripts_syntax_and_macos_zip_contract: PASS
[gate] local_v110_windows_packages_and_sha256sums: PASS
[gate] windows_mingw_v110_cross_build_hygiene: PASS
[gate] windows_system_deploy_v110_md5_no_duplicate: PASS
[gate] sdd_sync_spec_changelog_todo: PASS
[gate] external_validators_in_ci_or_local: PASS
SUMMARY: 21 PASS / 0 FAIL -> /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_7d/plots/validation_iter_7d.json
```

## 2. Архитектурные и технические решения

- **Версия `1.1.0`:** `project(Vespera VERSION 1.1.0)`, `VERSIONINFO 1,1,0,0`/`1.1.0.0`,
  NSIS `APP_VERSION 1.1.0`, `about_overlay` версии/футер `VESPERA v1.1.0`, snapshot status и
  about-тест, пакетные скрипты. 48 APVTS ID не менялись.
- **CI `.github/workflows/ci.yml`:** три обязательных job:
  - `linux-gcc` (`ubuntu-24.04`): кэш `external/JUCE` + `external/hiir`, apt-зависимости JUCE/X11/XVFB,
    Ninja Release SSE2, CLI-пробы (`--rt-alloc-test`, `--limiter-test`, `--multi-sr-test`,
    `--hibernation-test`, `--offline-hibernation-test`, `--hibernation-memory-test`, `--ragged-block-test`,
    `--aether-zip-test`, `--wcet-bench`, `--null-test`, `--silence-test`), `xvfb-run` snapshot 23/23 +
    idle 0, pinned Tracktion `pluginval v1.0.3` level 10 `--validate-in-process`, `vst3validator` из
    pinned `vst3sdk v3.7.11_build_10` (`7d92338…`) с кэшем исходников.
  - `windows-msvc` (`windows-latest`): VS2022 x64 Release (`-A x64`), цели `Vespera_VST3`,
    `Vespera_Standalone`, `vespera_cli`; проверка `moduleinfo.json`, `dumpbin /exports` (ровно
    `ExitDll`/`GetPluginFactory`/`InitDll`), `/dependents` (0 MinGW и 0 vcruntime/msvcp/api-ms-win-crt —
    static CRT `/MT`), нативные CLI-пробы, `pluginval` lvl 10, `vst3validator`, `package_release.sh
    --skip-demo` (Setup с `moduleinfo.json` + Portable), upload-artifact v4.
  - `macos-universal` (`macos-latest`): Xcode `-DCMAKE_OSX_ARCHITECTURES="arm64;x86_64"
    -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0`, цели `Vespera_AU`/`Vespera_VST3`/`Vespera_Standalone`/
    `vespera_cli`, `lipo -archs` (обязательно `x86_64` + `arm64`), нативные arm64 CLI-пробы,
    копирование в `~/Library/Audio/Plug-Ins/{Components,VST3}`, ad-hoc `codesign --force --deep --sign -`,
    `auval -v aumx Vspa Fedr` (`AU VALIDATION SUCCEEDED`), `pluginval` lvl 10 на `.vst3` и `.component`
    с fallback `--skip-gui-tests` только при отсутствии `WindowServer`, `vst3validator` +
    `moduleinfo.json`, `package_macos.sh`, upload-artifact v4.
- **macOS упаковка:** `package_macos.sh` проверяет `lipo -archs`, кладёт `Vespera.component`,
  `Vespera.vst3` (+`moduleinfo.json`), `Vespera.app`, `LICENSE`, `README_MACOS.txt` (0 кириллицы,
  `~/Library/Audio/Plug-Ins/{Components,VST3}`, `/Applications`, `xattr -cr`) и исполняемый
  `Install_VESPERA_macOS.command` (копирует и снимает `com.apple.quarantine`), пишет `.sha256`.
- **Windows упаковка:** `package_release.sh` использует `VESPERA_BUILD_DIR` (MSVC `build_msvc` или
  MinGW `build_win`), включает `Contents/Resources/moduleinfo.json` в `Portable.zip` и в NSIS
  (`File /r` всего бандла), поддерживает `--skip-demo` для CI, `cygpath` для `makensis` на Windows
  Git Bash, Python-fallback для zip, `SHA256SUMS.txt` строго с голыми именами.
- **Портируемость:** `vespera_cli.cpp` — `GetThreadTimes` на `_WIN32`, `clock_gettime(CLOCK_THREAD_CPUTIME_ID)`
  на Linux/macOS, `steady_clock` fallback; CMake MSVC — static CRT `/MT`, `_USE_MATH_DEFINES`;
  `simd_compat.h` — SSE2/NEON, `FPCR.FZ`; `aether_stage.h` — подтверждённый CFWR `2× HPF2 ~420 Hz`;
  `plugin_processor.cpp` — без `M_PI`/`ssize_t`.
- **Витрина:** свежий snapshot-прогон `v1.1.0` (`ui_1_1_0_*`) скопирован в `docs/media/ui_*.png`;
  валидатор сверяет SHA-256 медиа-файлов с исходными snapshot-кадрами.

## 3. Инспекция и метрики

- **Сборка Linux:** `cmake --build build_linux -j4` — без ошибок; `vespera_cli`, `vespera_ui_snapshot`,
  Linux VST3/Standalone собраны.
- **Snapshot `v1.1.0`:** `docs/iterations/iter_7d/plots/ui_1_1_0_snapshot.json`; 23/23 self-tests,
  `idle_repaint_count=0`, `idle_timer_stops=true`, `status_utf8=VESPERA v1.1.0 · 48 APVTS · Stereo`.
- **DSP/CLI `7B`:** multi-SR RTF `0.01482 @48k` / `0.02741 @96k`; hibernation speedup `198.24×`;
  ragged allocations `0`, non-finite `0`; WCET 2 прогона; `--aether-zip-test` ramp pass.
- **Локальные пакеты `v1.1.0`:** Setup `11 620 481 B` SHA-256
  `e8412b7a58ff2324dec78223b34a60d433232881bf7484cef4ff609688be6a5b`; Portable `12 622 652 B`
  SHA-256 `a1820751b45840f6da8283da916bacd10c3a1bf28e7fc0005372d7b897766a01`; Demo `11 874 074 B`
  SHA-256 `743259eb0c0578123623362e0b3eb7fd04a51c03e3fd1ff7d36762042cf2d72b`; `sha256sum -c` 3× OK.
- **Windows MinGW `v1.1.0`:** `Vespera.vst3` `10 542 570 B` SHA-256
  `b546a1f3220c8fc6eed5cb16f401daa9717ebc0de61a9464c259934fc7361baa`, `Vespera.exe` `11 747 416 B`,
  17 DLL, 0 MinGW DLL, 3 экспорта, `VERSIONINFO 1.1.0.0`, 0 modal loops.
- **Деплой:** `deploy_vst3.sh --system` → MD5 `af84a66b023de68bdd52a587a7a0647e` совпал, per-user дубля нет.
- **SDD:** `docs/SPEC.md` 237 строк, 7 разделов, As-Is `v1.1.0`; `CHANGELOG.md` раздел
  `[1.1.0] - 2027-01-01`; `TODO.md` — только запуск CI и публикация `v1.1.0` по команде Заказчика.

## 4. Проблемы, аномалии и Edge Cases

- **MSVC static CRT:** для выполнения требования «static CRT» в `CMakeLists.txt` добавлен
  `CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>"` (CMP0091 NEW при cmake 3.22),
  иначе MSVC по умолчанию линковал бы `vcruntime140`/UCRT; CI проверяет `/dependents` на их отсутствие.
- **Windows timing:** исходный `threadCpuSeconds()` использовал `clock_gettime` только под `__linux__`
  и `steady_clock` на остальных платформах; заменено на явные ветки `_WIN32` (`GetThreadTimes`),
  Linux/macOS (`clock_gettime`) и fallback `steady_clock`, поэтому `vespera_cli` компилируется на MSVC
  и macOS без `#ifdef`-дыр.
- **`moduleinfo.json` в MinGW:** cross-MinGW не может запустить `juce_vst3_helper`, поэтому
  `VST3_AUTO_MANIFEST FALSE`; упаковщик и валидатор корректно работают в fallback-режиме без файла,
  а локальный MinGW `Setup.exe`/`Portable.zip` не содержат `moduleinfo.json`, тогда как MSVC CI — содержит.
- **Локальные валидаторы `pluginval`/`vst3validator`/`auval`:** отсутствуют в WSL-окружении, поэтому
  их реальный прогон делегирован CI; локально проверены YAML-структура workflow, pinned-версии/теги,
  `bash -n` скриптов и сборка пакетов.
- **macOS Gatekeeper:** сборка unsigned GPLv3; в `README.md`, `RELEASE_NOTES_v1.1.0.md` и
  `README_MACOS.txt` добавлена однострочная команда `xattr -cr` и исполняемый установщик.
- **SHA-256 в release notes:** до публикации CI-артефактов размеры и хэши оставлены `TBD`-плейсхолдерами;
  локальные Windows-хэши зафиксированы в `CHANGELOG.md`/отчёте, но не подставляются вместо CI-хэшей.
- **Первый прогон `validate_iter_7d.py`:** гейт `english_public_facade_zero_cyrillic` упал из-за
  регистрозависимой проверки слова `Directional` в README (фактически было `directional`); проверка
  приведена к case-insensitive, повторный прогон — **21 PASS / 0 FAIL**.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` — As-Is `v1.1.0`, 237 строк, 7 разделов (`<=250`).
- `CHANGELOG.md` — `## [1.1.0] - 2027-01-01` с полной сводкой `7B + 7C + 7C.2 + 7C.3 + 7D`.
- `TODO.md` — только шаг запуска CI и публикации `v1.1.0` по прямой команде Заказчика.
- Коммит на `main`: `release(v1.1.0): bump to 1.1.0, add multi-OS GitHub Actions CI (MSVC + macOS Universal AU/VST3) and update docs`;
  `git push`, `git tag`, `gh release` **не выполнялись** (СТОП-ГЕЙТ публикации соблюдён).
- Решения Архитектора из ТЗ зафиксированы: AU `aumx`, CFWR `2× HPF2 ~420 Hz`, SignPath после `v1.1.0`
  (unsigned + SHA-256), `icon_copy.png` финальная. Открытых вопросов к Архитектору нет.

### `git diff --stat` (Итерация 7D)

```
 .github/workflows/ci.yml                           | 479 ++++++++++++++    # новый CI: linux-gcc + windows-msvc + macos-universal (pluginval/vst3validator/auval)
 CHANGELOG.md                                       |  23 +-    # раздел [1.1.0] - 2027-01-01: сводка 7B+7C+7C.2+7C.3+7D
 CMakeLists.txt                                     |   9 +-    # VERSION 1.1.0, MSVC static CRT /MT, _USE_MATH_DEFINES
 DEPLOY.md                                          | 240 +++++--    # английский runbook: MSVC, macOS Xcode, pluginval/vst3validator/auval, CI, packaging
 README.md                                          | 146 +++--    # английский фасад v1.1.0: бейджи, macOS AU/VST3, Gatekeeper, фичи 7B..7D, 0 кириллицы
 TODO.md                                            |  27 +-    # оставлены только запуск CI и публикация v1.1.0 по команде Заказчика
 assets/advanced_layout.json                        |   6 +-    # about_overlay: current/target 1.1.0 + футер VESPERA v1.1.0
 assets/layout.json                                 |   6 +-    # about_overlay: current/target 1.1.0 + футер VESPERA v1.1.0
 docs/SPEC.md                                       | 117 ++--    # As-Is синхронизация v1.1.0 (237 строк, 7 разделов)
 .../iter_7d/plots/ui_1_1_0_about_960x720.png       | Bin 0 -> 314239 bytes
 .../iter_7d/plots/ui_1_1_0_active_960x720.png      | Bin 0 -> 832856 bytes
 .../iter_7d/plots/ui_1_1_0_idle_960x720.png        | Bin 0 -> 828551 bytes
 .../iter_7d/plots/ui_1_1_0_mid_close_0p5.png       | Bin 0 -> 732387 bytes
 .../iter_7d/plots/ui_1_1_0_scale_150.png           | Bin 0 -> 1606613 bytes
 .../iterations/iter_7d/plots/ui_1_1_0_scale_85.png | Bin 0 -> 632401 bytes
 .../iter_7d/plots/ui_1_1_0_snapshot.json           |   1 +
 .../iter_7d/plots/ui_1_1_0_tab1_960x720.png        | Bin 0 -> 475425 bytes
 .../iter_7d/plots/ui_1_1_0_tab2_960x720.png        | Bin 0 -> 474009 bytes
 .../iter_7d/plots/ui_1_1_0_tab3_960x720.png        | Bin 0 -> 479093 bytes
 .../iter_7d/plots/ui_1_1_0_tab4_960x720.png        | Bin 0 -> 515389 bytes
 .../plots/ui_1_1_0_tab4_chevron_hover_960x720.png  | Bin 0 -> 516998 bytes
 .../iter_7d/plots/ui_1_1_0_tab5_960x720.png        | Bin 0 -> 468632 bytes
 .../iter_7d/plots/validation_iter_7d.json          | 581 +++++++++++++++++
 docs/media/ui_advanced_astrolabe.png               | Bin 512499 -> 515389 bytes    # свежий скриншот v1.1.0 (ui_1_1_0_tab4)
 docs/media/ui_advanced_midi.png                    | Bin 466537 -> 468632 bytes    # свежий скриншот v1.1.0 (ui_1_1_0_tab5)
 docs/media/ui_main_console.png                     | Bin 829097 -> 832856 bytes    # свежий скриншот v1.1.0 (ui_1_1_0_active)
 installer/RELEASE_NOTES_v1.1.0.md                  | 116 ++++    # новый английский черновик release notes с TBD SHA-256
 installer/vespera.rc                               |   8 +-    # VERSIONINFO 1,1,0,0 / 1.1.0.0
 installer/vespera_setup.nsi                        |  17 +-    # v1.1.0 + BUILD_DIR define (MSVC/MinGW) + moduleinfo в бандле
 src/cli/vespera_cli.cpp                            |  29 +-    # кроссплатформенный threadCpuSeconds (GetThreadTimes/clock_gettime/steady_clock)
 src/cli/vespera_ui_snapshot.cpp                    |   4 +-    # status_utf8 и about-тест v1.1.0
 src/scripts/build_ui_7c_assets.py                  |  10 +-    # about_overlay footer/version 1.1.0
 src/scripts/calibrate_ui_5a.py                     |  12 +-    # about_overlay footer/version 1.1.0
 src/scripts/package_macos.sh                       | 127 ++++    # новый скрипт macOS Universal zip + Install_VESPERA_macOS.command + xattr -cr
 src/scripts/package_release.sh                     | 152 +++--    # v1.1.0, MSVC/MinGW build dir, moduleinfo.json, --skip-demo, cygpath, bare SHA256SUMS
 src/scripts/validate_iter_7d.py                    | 713 +++++++++++++++++++++    # новый валидатор 7D (21 гейт)
 36 files changed, 2567 insertions(+), 256 deletions(-)
 docs/iterations/iter_7d/iter_7d_report.md            | +       # этот отчёт (5 секций AGENTS)
```
