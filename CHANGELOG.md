# Changelog

Все значимые изменения проекта VESPERA by FEDOROV документируются в этом файле.
Формат основан на Keep a Changelog; до релиза `1.0.0` изменения накапливаются в `[Unreleased]`.

## [Unreleased]

### Added — Итерация 0

- Инициализирован Git-репозиторий VESPERA на ветке `main`; добавлен `.gitignore` для `external/`, `build_*/`, `dist/`, `.venv/`, `.temp/`, `data/iter_*/`, `data/test_inputs/*.wav`, `user/media/`, `user/pedal/*` и всех аудиофайлов внутри `user/`.
- Перенесена и адаптирована под VESPERA проверенная инфраструктура FEDOROV:
  - `cmake/toolchain-mingw-w64-x86_64.cmake` (MinGW-w64 posix, строго SSE2 `-mfpmath=sse -msse2`, статическая линковка) и `cmake/mingw_win_shim/Windows.h`;
  - `docs/runbooks/toolchain_wsl2_mingw.md`, `docs/runbooks/ui_juce7_hidpi_rules.md`;
  - `src/scripts/bootstrap_deps.sh` (пины JUCE `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`, HIIR `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d`; NAM/Eigen/AudioDSPTools не подключаются);
  - `src/scripts/bootstrap_env.sh`, `requirements.txt` (Python 3.10+, numpy/scipy/matplotlib/soundfile/Pillow/fontTools);
  - `src/scripts/deploy_vst3.sh` (адаптирован под `Vespera.vst3`, проверка Ableton/MD5/per-user дубля).
- Скопированы общие ассеты бренда в `assets/`: `EBGaramond12-*.ttf`, `UISans-*.ttf`, `icon_undo.png`, `icon_redo.png`, `icon_lock_closed.png`, `icon_lock_open.png`, `fs_button.png`.
- Выполнены `bootstrap_deps.sh` и `bootstrap_env.sh`; проверены `cmake`, `ninja`, `g++`, `x86_64-w64-mingw32-g++`, `makensis`, `windres`, `.venv/bin/python`.
- Добавлен числовой CV-аудит `src/scripts/audit_iter_0.py` и артефакты `docs/iterations/iter_0/plots/cv_audit_iter_0.json`, `iter_0_cv_audit.png`, `fhole_left_mask.png`, `fhole_right_mask.png`: форматы, альфа-канал, 6 отверстий ручек, гайка `HARMONY`, `VOICING` + 3 белые точки с проверкой симметрии дуги, кольца футсвичей, LED-линзы, контуры обеих эф, субпиксельная регистрация `vespera_frame_glow` и аудит `background_v1` (19 PASS / 0 FAIL).
- Добавлен генератор детерминированного синтетического баритонового корпуса `src/scripts/generate_test_inputs.py` (7 WAV 48 kHz float32 в `data/test_inputs/`) и EDA-отчёт `docs/iterations/iter_0/plots/audio_eda_iter_0.json` (36 PASS / 0 FAIL; EDA пользовательских DI готова, папка `user/gtr_audio/` пуста).
- Добавлены SDD-документы: `docs/SPEC.md` (As-Is, 7 разделов), `TODO.md` (дорожная карта `1A..6`), `CHANGELOG.md`, отчёт `docs/iterations/iter_0/iter_0_report.md`.
