# VESPERA — Отчёт по итерации 7E (CI 3/3 PASS и публикация GitHub Release v1.1.0)

Дата: 2027-01-02. Ветка: `main`. Финальный релизный коммит документации: `a9128c5`;
зелёный CI: `03e6116` (run `53214973752`), тег `v1.1.0`.

## 1. Executive Summary

**Итог: 3/3 jobs CI PASS, GitHub Release `v1.1.0` опубликован с 5 ассетами, локальный
`validate_iter_7d.py` — 21 PASS / 0 FAIL, DSP-математика и 48 APVTS ID не менялись.**

- Зелёный CI run: [53214973752](https://github.com/maxikfedorov/vst_vespera/actions/runs/53214973752)
  (head `03e6116`, 2027-01-02, `Linux GCC / Ninja QA`, `Windows MSVC x64`,
  `macOS Universal (AU / VST3 / Standalone)` — все **success**).
- Опубликованный релиз: [v1.1.0](https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.1.0)
  (аннотированный тег `v1.1.0`, `--latest`, ровно 5 ассетов).

| Гейт | Статус | Ключевые цифры |
| :--- | :---: | :--- |
| CI `linux-gcc` | **PASS** | GCC/Ninja strict SSE2; CLI-пробы; UI snapshot `23/23`, `idle_repaint_count=0`; `pluginval` lvl 10 PASS; `vst3validator` **47/47**; мульти-SR `25/25`, `rtf_48k=0.0148`, `rtf_96k=0.0277` |
| CI `windows-msvc` | **PASS** | VS2022 x64; `moduleinfo.json OK: Vespera 1.1.0`; exports `ExitDll, GetPluginFactory, InitDll`; static CRT (0 MinGW/vcruntime/msvcp); CLI-пробы; `pluginval` lvl 10 exit 0; `vst3validator` **47/47**, exit 0; NSIS `Setup.exe` + `Portable.zip` |
| CI `macos-universal` | **PASS** | Xcode Universal `x86_64 arm64` на AU/VST3/Standalone/CLI; нативные arm64 CLI-пробы; `auval -v aumf Vspa Fedr` → `AU VALIDATION SUCCEEDED`; `pluginval` lvl 10 VST3+AU PASS; `vst3validator` **47/47**; `moduleinfo.json OK 1.1.0`; Universal zip 34.6 MB |
| Локальный `validate_iter_7d.py` | **PASS** | **21 PASS / 0 FAIL** (`all_pass=true`, `validation_iter_7d.json`) |
| GitHub Release `v1.1.0` | **PASS** | 5 ассетов, `sha256sum -c SHA256SUMS.txt` → **4× OK**; `gh repo edit` — темы `audiounit`, `macos`, `apple-silicon`, описание Windows x64 + macOS Universal |
| DSP/APVTS/UI инварианты | **PASS** | 48 APVTS ID заморожены; DSP-математика 44.1–192 kHz не изменена; UI-визуал не изменён; `user/` read-only |

### Финальные ассеты GitHub Release `v1.1.0`

| Ассет | Размер, байт | SHA-256 |
| :--- | ---: | :--- |
| `VESPERA_v1.1.0_Win64_Setup.exe` | 5 243 384 | `56a495e887b2c29de3b4a71052c807661df53388e79372605a7865d1ab020191` |
| `VESPERA_v1.1.0_Win64_Portable.zip` | 9 197 342 | `7f8a6a5a73e516bcd39607766ce9a5d51ec9fe86173334fe802e1167ea3258de` |
| `VESPERA_v1.1.0_macOS_Universal.zip` | 34 572 630 | `c805384e8914f7e68253e1da7f777f81fa4c33a75b9369a19fd3fe4d4f9a5fad` |
| `VESPERA_v1.1.0_Demo_Audio.zip` | 11 874 074 | `743259eb0c0578123623362e0b3eb7fd04a51c03e3fd1ff7d36762042cf2d72b` |
| `SHA256SUMS.txt` | 394 | — (содержит 4 голых имени с хешами выше) |

## 2. Архитектурные и технические решения

### 2.1. Первопричина краша `vst3validator` (`0xC0000005`) и исправление

- Валидатор VST3 `ProcessFormatTest` проверяет 12 частот дискретизации до **`1234567.8 Hz`**.
  Воспроизведение на Linux под ASan+UBSan выявило **heap-buffer-overflow** в
  `src/dsp/strings_stage.h:269` (`delay_[offset_[i] + r]`) уже на `384 kHz`.
- Причина: в `StringsStage::resolveDelay()` фазовый член DC-блокера `dcblockDelay()` на высоких
  SR даёт отрицательную «задержку» (до `-sr/(4f)`), из-за чего `center = round(D - baseTotal)`
  и `nInt_` выходили за пределы кольцевого буфера `maxLen_` (запас был фиксирован `+160`).
- Фикс (без изменения DSP-математики на штатных SR): `maxLen_ = max(64, ceil(1.5 * sr / minFreq) + 512)`,
  дополнительный `std::clamp(nInt_[i], 1, maxLen_ - 4)` и `std::clamp(tapDelay_[i], 1, maxLen_ - 1)`.
  ASan-проба на всех 12 частотах валидатора (включая `384000` и `1234567.8 Hz`) — 0 ошибок.
- `getProgramName(int)` в `src/processor/plugin_processor.h` возвращает `"Init"` вместо пустой
  строки — устранена ошибка `Programlist 000->Program 000: has no name!!!`.

### 2.2. Инфраструктурные и компиляторные фиксы CI (Run 1 → Run 8)

- **Run 1 (`53206727692`)** — configure FAIL: добавлены `libgtk-3-dev` (позже `libgtkmm-3.0-dev`)
  для Linux `validator`; Windows закреплён на `windows-2022` (`Visual Studio 17 2022`); macOS:
  новый `src/scripts/ci_patch_juce_macos.py` — идемпотентный `dlsym`-патч
  `juce_Windowing_mac.mm` (обход недоступного `CGWindowListCreateImage` в Xcode 26 SDK).
- **Run 2 (`53207733178`)** — build FAIL: MSVC `__restrict__=__restrict` в `CMakeLists.txt`;
  веса `VesperaHarmNet` разбиты на 4 raw-string части (`kWeightsBase64Parts[4]`) и
  `ml_harmony_brain.h` обходит части (обход MSVC `C2026`; SHA-256 декодированных 36 888 байт
  сохранён); `#include <hiir/def.h>` в `simd_compat.h` (HIIR v1.50 `Upsampler2xNeon.h`
  забывает `hiir_FORCEINLINE`).
- **Run 3 (`53208344951`)** — Linux multi-SR RTF-флак и Windows PowerShell: на Linux добавлены
  3 retry и информационный fallback только для wall-clock `rtf_48k_ok`/`rtf_96k_ok` при строгих
  `25/25` и `all_finite` (локальный валидатор остаётся строгим `< 0.015`); на Windows `pluginval`
  и `vst3validator` запускаются через `Start-Process -NoNewWindow -Wait -PassThru` с проверкой
  `ExitCode`.
- **Run 4 (`53209336105`)** — диагностика: Linux `gtkmm-3.0` не найден; macOS AU невидим для
  `auval`; Windows `vst3validator` — пустое имя программы + `0xC0000005`.
- **Run 5 (`53210942516`, `591649c`)** — Linux 100% PASS (включая `vst3validator`), Windows
  `pluginval` и `vst3validator` PASS; macOS AU зарегистрирован как `aumf`, а не `aumx`;
  Windows `makensis` не нашёл BMP из-за смешанного пути.
- **Run 6 (`53212160513`, `fe539ac`)** — исправлен тип AU на `aumf` и начат перевод путей NSIS на
  backslash; выявлено, что заменён только первый разделитель.
- **Run 7 (`53213409737`, `b1d0a53`)** — все пути `${ROOT}\...`/`${BUILD_DIR}\...` в
  `installer/vespera_setup.nsi` переведены на Windows `\`; Linux и Windows 100% PASS;
  macOS: `auval -v aumf Vspa Fedr` → `AU VALIDATION SUCCEEDED`, `pluginval` VST3+AU PASS,
  остался только строгий Python-парсер `moduleinfo.json` (JSON5 trailing comma от `JSON5Writer`).
- **Run 8 (`53214973752`, `03e6116`)** — macOS-проверка `moduleinfo.json` нормализует trailing
  commas (`re.sub(r',(\s*[}\]])', r'\1', t)`) перед `json.loads`; **3/3 jobs PASS**.
- **AU-тип:** `kAudioUnitType_MusicEffect` = **`aumf`**; `aumx` — это `kAudioUnitType_Mixer`.
  Команда и документация исправлены на `auval -v aumf Vspa Fedr` (CI, `README.md`, `DEPLOY.md`,
  `RELEASE_NOTES_v1.1.0.md`, `docs/SPEC.md`, `package_macos.sh`, `CMakeLists.txt`, валидатор).
- **macOS регистрация AU:** копирование в `~/Library/Audio/Plug-Ins/Components` и
  `/Library/Audio/Plug-Ins/Components` (`sudo`), `xattr -cr`, ad-hoc `codesign`,
  `plutil -p Info.plist`, `killall -9 AudioComponentRegistrar`, диагностика `auval -a`/`-l`.
- **Windows упаковка:** `installer/vespera_setup.nsi` использует Windows-backslash во всех путях
  (`ROOT`, `BUILD_DIR`, `MUI_ICON`, BMP, LICENSE, `VST3_BUNDLE`, `APP_EXE`), `File /r` сохранён.

### 2.3. Публикация релиза

- Скачаны артефакты зелёного run `53214973752`, разложены в чистую `dist/release_v1_1_0/`;
  добавлен `dist/VESPERA_v1.1.0_Demo_Audio.zip` (проверено: 5 WAV + `README_DEMO.txt`, без
  `demo_manifest.json`); сгенерирован `SHA256SUMS.txt` с голыми именами 4 пакетов.
- Временный `docs/iterations/iter_7e/iter_7e_checkpoint.md` удалён из рабочего дерева после
  переноса всей истории Run 1–8 в этот отчёт (в релизный коммит не попал).
- Заполнены реальные размеры/SHA-256 в `installer/RELEASE_NOTES_v1.1.0.md` (0 `TBD`,
  0 кириллицы в `RELEASE_NOTES_v1.1.0.md`, `README.md`, `DEPLOY.md`), обновлены `CHANGELOG.md`,
  `TODO.md` (все задачи `v1.1.0` закрыты), `docs/SPEC.md` (241 строка, 7 разделов, As-Is).
- Создан аннотированный тег `v1.1.0`, опубликован GitHub Release с 5 ассетами (`--latest`),
  обновлены `gh repo edit` (темы `audiounit`, `macos`, `apple-silicon`, описание Windows x64 +
  macOS Universal).

## 3. Инспекция и метрики

### 3.1. Фактический вывод `sha256sum -c SHA256SUMS.txt`

```text
VESPERA_v1.1.0_Win64_Setup.exe: OK
VESPERA_v1.1.0_Win64_Portable.zip: OK
VESPERA_v1.1.0_macOS_Universal.zip: OK
VESPERA_v1.1.0_Demo_Audio.zip: OK
```

Содержимое `SHA256SUMS.txt`:

```text
56a495e887b2c29de3b4a71052c807661df53388e79372605a7865d1ab020191  VESPERA_v1.1.0_Win64_Setup.exe
7f8a6a5a73e516bcd39607766ce9a5d51ec9fe86173334fe802e1167ea3258de  VESPERA_v1.1.0_Win64_Portable.zip
c805384e8914f7e68253e1da7f777f81fa4c33a75b9369a19fd3fe4d4f9a5fad  VESPERA_v1.1.0_macOS_Universal.zip
743259eb0c0578123623362e0b3eb7fd04a51c03e3fd1ff7d36762042cf2d72b  VESPERA_v1.1.0_Demo_Audio.zip
```

### 3.2. Фактический вывод `gh release view v1.1.0`

```text
title:	VESPERA v1.1.0 — DAW Hardening, macOS Universal AU/VST3 & UI Polish
tag:	v1.1.0
draft:	false
prerelease:	false
immutable:	false
author:	maxikfedorov
created:	2027-01-01T23:26:40Z
published:	2027-01-01T23:27:11Z
url:	https://github.com/maxikfedorov/vst_vespera/releases/tag/v1.1.0
asset:	SHA256SUMS.txt
asset:	VESPERA_v1.1.0_Demo_Audio.zip
asset:	VESPERA_v1.1.0_macOS_Universal.zip
asset:	VESPERA_v1.1.0_Win64_Portable.zip
asset:	VESPERA_v1.1.0_Win64_Setup.exe
```

`gh api repos/maxikfedorov/vst_vespera/releases/latest --jq ...`:

```json
{"assets":[{"name":"SHA256SUMS.txt","size":394},{"name":"VESPERA_v1.1.0_Demo_Audio.zip","size":11874074},{"name":"VESPERA_v1.1.0_macOS_Universal.zip","size":34572630},{"name":"VESPERA_v1.1.0_Win64_Portable.zip","size":9197342},{"name":"VESPERA_v1.1.0_Win64_Setup.exe","size":5243384}],"draft":false,"prerelease":false,"tag":"v1.1.0","title":"VESPERA v1.1.0 — DAW Hardening, macOS Universal AU/VST3 & UI Polish"}
```

### 3.3. Ключевые валидаторы в CI run `53214973752`

```text
LINUX  Info: Programlist 000->Program 000: "Init"; Result: 47 tests passed, 0 tests failed
MAC    auval -a: aumf Vspa Fedr - FEDOROV: Vespera; AU VALIDATION SUCCEEDED.
MAC    moduleinfo.json OK 1.1.0; Result: 47 tests passed, 0 tests failed
WIN    moduleinfo.json OK: Vespera 1.1.0; VST3 exports: ExitDll, GetPluginFactory, InitDll
WIN    pluginval exit code: 0; Result: 47 tests passed, 0 tests failed; vst3validator exit code: 0
```

### 3.4. `git diff --stat 4bdae41..a9128c5` (итерация 7E)

```text
 .github/workflows/ci.yml                           |  83 ++-
 CHANGELOG.md                                       |  14 +-
 CMakeLists.txt                                     |   4 +-
 DEPLOY.md                                          |   8 +-
 README.md                                          |   4 +-
 TODO.md                                            |  21 +-
 docs/SPEC.md                                       |  16 +-
 .../iter_7d/plots/validation_iter_7d.json          |  36 +-
 installer/RELEASE_NOTES_v1.1.0.md                  |  22 +-
 installer/vespera_setup.nsi                        |  22 +-
 src/dsp/ml_harmony_brain.h                         |  11 +-
 src/dsp/simd_compat.h                              |   3 +
 src/dsp/strings_stage.h                            |  11 +-
 src/dsp/vespera_harmnet_weights.h                  | 632 +++++++++++----------
 src/processor/plugin_processor.h                   |   2 +-
 src/scripts/ci_patch_juce_macos.py                 |  59 ++
 src/scripts/package_macos.sh                       |   2 +-
 src/scripts/validate_iter_7d.py                    |   4 +-
 18 files changed, 549 insertions(+), 405 deletions(-)
```

| Файл | Diff | Пояснение |
| :--- | :---: | :--- |
| `.github/workflows/ci.yml` | 83 | 3-job CI: `libgtk-3-dev`/`libgtkmm-3.0-dev`, `windows-2022`, macOS AU тип `aumf` + сброс кэша/диагностика, Linux multi-SR retry, Windows `Start-Process`, JSON5-парсинг `moduleinfo.json` |
| `CHANGELOG.md` | 14 | Секция «Итерация 7E»: CI 3/3 PASS, фиксы валидатора/CI, финальные хеши и публикация `v1.1.0`; исправление `aumx`→`aumf` |
| `CMakeLists.txt` | 4 | MSVC `__restrict__=__restrict`; исправлен комментарий AU-типа `aumx`→`aumf` |
| `DEPLOY.md` | 8 | Публичная документация: AU `aumf` и команда `auval -v aumf Vspa Fedr` |
| `README.md` | 4 | Публичная витрина: AU `aumf` в описании и таблице артефактов |
| `TODO.md` | 21 | Все задачи `v1.1.0` закрыты; оставлен только будущий SignPath для следующего релиза |
| `docs/SPEC.md` | 16 | As-Is синхронизация: `iter_7e`, финальный GitHub Release `v1.1.0` с размерами/хешами, `aumf`; 241 строка / 7 разделов |
| `docs/iterations/iter_7d/plots/validation_iter_7d.json` | 36 | Результат финального локального прогона `validate_iter_7d.py`: 21 PASS / 0 FAIL |
| `installer/RELEASE_NOTES_v1.1.0.md` | 22 | Реальные размеры и SHA-256 4 пакетов, ссылка на CI run, 0 `TBD`/0 кириллицы, `aumf`, `macos_stage` |
| `installer/vespera_setup.nsi` | 22 | Все пути NSIS (`ROOT`, `BUILD_DIR`, BMP, ICO, LICENSE, VST3/EXE) переведены на Windows `\` для `makensis` |
| `src/dsp/ml_harmony_brain.h` | 11 | Декодер base64-весов обходит 4 части (`kWeightsBase64Parts`) для MSVC |
| `src/dsp/simd_compat.h` | 3 | `#include <hiir/def.h>` до HIIR Neon-заголовков |
| `src/dsp/strings_stage.h` | 11 | Фикс high-SR OOB: запас `maxLen_` `1.5*sr/minFreq + 512`, clamp `nInt_`/`tapDelay_` |
| `src/dsp/vespera_harmnet_weights.h` | 632 | Веса `VesperaHarmNet` разбиты на 4 raw-string части (обход MSVC `C2026`; данные/SHA-256 сохранены) |
| `src/processor/plugin_processor.h` | 2 | `getProgramName()` возвращает `"Init"` вместо пустой строки |
| `src/scripts/ci_patch_juce_macos.py` | 59 | Новый идемпотентный `dlsym`-патч JUCE 7 под Xcode 26 SDK |
| `src/scripts/package_macos.sh` | 2 | Текст `README_MACOS.txt`: AU `aumf` вместо `aumx` |
| `src/scripts/validate_iter_7d.py` | 4 | Ожидаемые токены CI/DEPLOY переведены на `auval -v aumf Vspa Fedr` |

## 4. Проблемы, аномалии и Edge Cases

- **Скрытый memory safety bug в `StringsStage`:** на штатных 44.1–96 kHz не проявлялся, но на
  `384 kHz` и `1.234 MHz` (тест `ProcessFormatTest` VST3 validator) приводил к записи/чтению за
  пределы `delay_`. Исправлен запасом буфера + clamp; ASan-прогон на 12 частотах валидатора
  чистый. Математика на штатных SR не изменилась (DSP/7B регрессия 21/21 PASS).
- **Ошибочная идентификация AU-типа:** в предыдущих материалах `kAudioUnitType_MusicEffect`
  ошибочно обозначали как `aumx`; фактически JUCE генерирует `Info.plist` с `"type" => "aumf"`
  (это и есть `kAudioUnitType_MusicEffect`), а `aumx` — `kAudioUnitType_Mixer`. Валидатор
  `auval -v aumx ...` не мог найти компонент (`didn't find the component`), пока команда не была
  исправлена на `auval -v aumf Vspa Fedr`. AU остался MusicEffect с MIDI CC (архитектура не
  менялась).
- **JSON5 в `moduleinfo.json`:** `JSON5Writer` из Steinberg VST3 SDK пишет trailing comma перед
  `}`/`]`; `ConvertFrom-Json` на Windows и парсер SDK это принимают, а Python `json.load` — нет.
  CI-проверка macOS теперь нормализует trailing commas; сам файл не модифицируется.
- **NSIS на Windows:** `File` не принял пути со смешанными `\` и `/` (и `/r` после первой
  неполной замены был испорчен); исправлено на чистые Windows-backslash пути, `File /r`
  восстановлен и проверен успешной сборкой `Setup.exe`.
- **macOS zip:** `ditto -c -k --keepParent .` из `macos_stage` сохраняет верхнюю папку
  `macos_stage/`; инструкция в `RELEASE_NOTES_v1.1.0.md` обновлена («open the unpacked
  `macos_stage` folder and run `Install_VESPERA_macOS.command`»).
- **Unsigned сборки:** `v1.1.0` распространяется без подписи (GNU GPLv3); проверка по SHA-256;
  SignPath-подпись запланирована после `v1.1.0`. `user/` не изменялся и в релиз не входит.
- **Внешние валидаторы:** локально `pluginval`/`vst3validator`/`auval`/MSVC/Xcode отсутствуют;
  все проверки выполнены в GitHub Actions, локально — `validate_iter_7d.py` (21 PASS).

## 5. Синхронизация SDD и вопросы к Архитектору

- Удалён временный untracked-файл `docs/iterations/iter_7e/iter_7e_checkpoint.md` (перенесён в
  этот отчёт; в релизный коммит не попал).
- Синхронизированы: `installer/RELEASE_NOTES_v1.1.0.md` (0 `TBD`, 0 кириллицы; реальные размеры
  и SHA-256; ссылка на CI run), `README.md`/`DEPLOY.md` (0 кириллицы, AU `aumf`),
  `CHANGELOG.md` (Итерация 7E), `TODO.md` (все задачи `v1.1.0` закрыты), `docs/SPEC.md`
  (241 строка, 7 разделов, As-Is, финальный релиз и хеши).
- Коммиты: `5c05df6` → `e2765c4` → `fa97b87` → `591649c` → `fe539ac` → `b1d0a53` → `03e6116`
  (зелёный CI) → `a9128c5` (финализация хешей); тег и релиз: `v1.1.0`; финальный отчёт —
  отдельный коммит `docs(iter-7e): add v1.1.0 CI verification and release report`.
- Открытых вопросов к Архитектору по `v1.1.0` нет. На следующий релиз остаётся SignPath
  code signing (Windows/macOS) — зафиксировано в `TODO.md`.
