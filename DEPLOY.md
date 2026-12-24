# DEPLOY — сборка, деплой и упаковка VESPERA v1.0.0

Практическое руководство для WSL2 (Ubuntu 24.04) + MinGW-w64 cross-compile. Все внешние
зависимости (`external/JUCE`, `external/hiir`) и артефакты сборки (`build_linux/`, `build_win/`,
`dist/`, `.venv/`) gitignored и не коммитятся. Каталог `user/` строго read-only.

## 1. Требования к хосту

- WSL2 Ubuntu 24.04, доступ в Интернет для `bootstrap_deps.sh`.
- `cmake >= 3.22`, `ninja`, `g++` (C++20), `python3-venv`.
- MinGW-w64 **posix**-вариант: `x86_64-w64-mingw32-g++-posix`, `x86_64-w64-mingw32-gcc-posix`,
  `x86_64-w64-mingw32-windres`, `x86_64-w64-mingw32-strip`, `x86_64-w64-mingw32-objdump`.
- Упаковка: `makensis` (NSIS 3.x), `zip`, `unzip`, `sha256sum`, `md5sum`.
- Доступ к `/mnt/c/...` и `powershell.exe` (для `deploy_vst3.sh --system` и UAC-подтверждения).

Проверка инструментов:

```bash
cmake --version && ninja --version
x86_64-w64-mingw32-g++-posix --version
makensis -VERSION
```

## 2. Зависимости и Python-окружение

```bash
bash src/scripts/bootstrap_deps.sh   # JUCE 7.0.12 @ pin + HIIR v1.50 @ pin в external/
bash src/scripts/bootstrap_env.sh    # изолированный .venv (numpy/scipy/soundfile/Pillow/fonttools)
```

`bootstrap_deps.sh` жёстко проверяет пины commit'ов; `bootstrap_env.sh` повторно идемпотентен.
Системный Python не изменяется.

## 3. Сборка Linux Release (CLI QA + snapshot + Linux VST3/Standalone)

```bash
cmake -S . -B build_linux -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build_linux -j4
```

Артефакты: `build_linux/vespera_cli`, `build_linux/vespera_ui_snapshot` (только здесь включён
`JUCE_MODAL_LOOPS_PERMITTED=1`), а также Linux `Vespera.vst3` и `Vespera` Standalone.
Все цели компилируются со строгими SSE2-флагами:
`-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (без AVX2 и `-march=native`).

## 4. Сборка Windows x64 Release (MinGW-w64 posix)

```bash
cmake -S . -B build_win -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=cmake/toolchain-mingw-w64-x86_64.cmake
cmake --build build_win -j4
```

- Toolchain задаёт `-static` (никаких `libstdc++-6.dll`/`libgcc_s_*.dll`/`libwinpthread-1.dll`),
  `VST3_AUTO_MANIFEST=FALSE`, `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` отсутствует.
- Post-build `strip --strip-unneeded` для `Vespera_VST3` и `Vespera_Standalone`.
- `installer/vespera.rc` (7-слойная DIB-иконка `assets/vespera.ico` + `VERSIONINFO 1.0.0.0`,
  `FEDOROV` / `VESPERA`) подключается вместо устаревшего JUCE resource file: в `CMakeLists.txt`
  из списка линковки `Vespera_VST3`/`Vespera_Standalone` удаляется `Vespera_rc_lib`, а в ресурсы
  добавляется `installer/vespera.rc` с include-путём `installer/`.

Результат:

```text
build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3
build_win/Vespera_artefacts/Release/Standalone/Vespera.exe
```

Проверка Windows-бинарников:

```bash
VST3=build_win/Vespera_artefacts/Release/VST3/Vespera.vst3/Contents/x86_64-win/Vespera.vst3
EXE=build_win/Vespera_artefacts/Release/Standalone/Vespera.exe
x86_64-w64-mingw32-objdump -p "$VST3" | grep "DLL Name:"      # 17 системных DLL, 0 MinGW DLL
x86_64-w64-mingw32-objdump -p "$VST3" | sed -n '/Ordinal\/Name Pointer/,/^$/p'
                                                              # ExitDll, GetPluginFactory, InitDll
x86_64-w64-mingw32-objdump -h "$VST3" | grep -iE 'debug|symtab|rsrc'  # только .rsrc (icon/version)
strings -el "$EXE" | grep -E "VESPERA by FEDOROV|1\.0\.0\.0|ProductName"
```

## 5. Системный деплой VST3 в Windows

Сначала закройте **Ableton Live** (и другие хосты, держащие VST3). Затем:

```bash
bash src/scripts/deploy_vst3.sh --system
```

Скрипт:
1. проверяет, что Ableton Live не запущен;
2. через UAC-повышение копирует бандл в
   `C:\Program Files\Common Files\VST3\Vespera.vst3`;
3. сравнивает `md5sum` источника и цели;
4. проверяет отсутствие устаревшего per-user дубля
   `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3` (Ableton иначе может загрузить старую копию).

При необходимости удалить дубль: `bash src/scripts/deploy_vst3.sh --system --purge-user`.
Отладочный per-user деплой (`--user`) только для диагностики.

## 6. Упаковка релиза (`dist/`, gitignored)

```bash
bash src/scripts/package_release.sh
```

Скрипт создаёт/обновляет:

- `dist/VESPERA_v1.0.0_Win64_Setup.exe` — NSIS MUI2 (`installer/vespera_setup.nsi`): компоненты
  `VST3 Plugin (64-bit)` и `Standalone Application`, опциональный `Desktop Shortcut`, экран
  лицензии GPLv3, `Uninstall.exe` + запись `Uninstall` в HKLM64, удаление per-user дубля VST3.
- `dist/VESPERA_v1.0.0_Win64_Portable.zip` — `Vespera.vst3/Contents/x86_64-win/Vespera.vst3`,
  `Vespera.exe`, `LICENSE`, `README_PORTABLE.txt`.
- `dist/Vespera.vst3`, `dist/Vespera.exe` — копии релизных бинарников для контрольных сумм.
- `dist/demo_audio/` — 5 громкостно-выровненных WAV (`-20 LUFS`, 24-bit/48 kHz): `01_dry.wav` и
  A/B-рендеры `Rachmaninoff Concert Grand`, `Solo Cello Cantilena`, `Cathedral Principal 8'+4'`,
  `Crystal Halo (No Shimmer)` через `vespera_cli` на `user/gtr_audio/my_di/` (read-only).
  `src/scripts/render_demo_audio.py` пишет `demo_manifest.json` с измеренными LUFS/пиками.
- `dist/SHA256SUMS.txt` — пути относительно корня репозитория; проверка:

```bash
sha256sum -c dist/SHA256SUMS.txt
unzip -t dist/VESPERA_v1.0.0_Win64_Portable.zip
```

## 7. Иконка, медиа-витрина и документация

Пересборка web-оптимизированных изображений `docs/media/*.jpg` (макс. ширина 1600 px, JPEG q=86,
без EXIF/ICC), аватара `docs/media/vespera_avatar_512.png` и 7-слойной DIB-иконки
`assets/vespera.ico` (16/24/32/48/64/128/256 px, Lanczos) из read-only `user/media/`:

```bash
.venv/bin/python src/scripts/build_iter_6_media.py
```

Живые скриншоты `docs/media/ui_*.png` снимаются на релизной Linux-сборке:

```bash
mkdir -p docs/iterations/iter_6/plots .temp/iter_6
build_linux/vespera_ui_snapshot \
  --out docs/iterations/iter_6/plots/ui_1_0_0_idle_960x720.png \
  --suite-dir docs/iterations/iter_6/plots --prefix ui_1_0_0 \
  --hidpi-dir .temp/iter_6 \
  --json docs/iterations/iter_6/plots/ui_1_0_0_snapshot.json
cp docs/iterations/iter_6/plots/ui_1_0_0_active_960x720.png docs/media/ui_main_console.png
cp docs/iterations/iter_6/plots/ui_1_0_0_tab4_960x720.png docs/media/ui_advanced_astrolabe.png
cp docs/iterations/iter_6/plots/ui_1_0_0_tab5_960x720.png docs/media/ui_advanced_midi.png
```

## 8. CLI-пробы и валидаторы

Быстрые DSP-пробы на релизном бинарнике:

```bash
build_linux/vespera_cli --dump-params | head -c 200
build_linux/vespera_cli --rt-alloc-test
build_linux/vespera_cli --null-test --in data/test_inputs/synth_pluck_impulse_48k.wav
build_linux/vespera_cli --silence-test
build_linux/vespera_cli --limiter-test
build_linux/vespera_cli --multi-sr-test
build_linux/vespera_cli --hibernation-test
build_linux/vespera_cli --knob-sweep-bench
```

Сквозной релизный QA (пишет `docs/iterations/iter_6/plots/validation_iter_6.json`, ожидается
`all_pass=true`):

```bash
.venv/bin/python src/scripts/validate_iter_6.py
```

Исторические регрессионные валидаторы (версии обновлены под текущий `1.0.0`):
`validate_iter_4b.py`, `validate_iter_5a.py`, `validate_iter_5b1.py`, `validate_iter_5b1_5.py`,
`validate_iter_5b1_6.py`, `validate_iter_5b2.py`, `validate_iter_5b2_5.py`, `validate_iter_5b2_6.py`,
`validate_iter_5b2_7.py`, `validate_iter_5b2_8.py`.

## 9. Частые проблемы

- **`external/JUCE` или `external/hiir` отсутствуют** — выполните `bash src/scripts/bootstrap_deps.sh`.
- **Windows VST3 не обновился в Ableton** — проверьте закрыт ли Live, совпадает ли MD5 цели, и
  удалите per-user дубль `%LOCALAPPDATA%\Programs\Common\VST3\Vespera.vst3`.
- **`makensis` не находит файлы** — запускайте `package_release.sh` из любого каталога: скрипт сам
  передаёт абсолютный `ROOT` и `OUTFILE`.
- **`sha256sum -c` не проходит** — запускайте проверку из корня репозитория: пути в
  `dist/SHA256SUMS.txt` относительные (`dist/...`).
- **`user/` изменён или попал в git** — это нарушение контракта; `user/` исключён из релиза и
  должен оставаться read-only.
- **`git push/tag/release`** — публикация выполняется только по прямой команде Заказчика.
