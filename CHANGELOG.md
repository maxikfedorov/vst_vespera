# Changelog

Все значимые изменения проекта VESPERA by FEDOROV документируются в этом файле.
Формат основан на Keep a Changelog; до релиза `1.0.0` изменения накапливаются в `[Unreleased]`.

## [Unreleased]

### Added — Итерация 1A (Фаза A, без боевого C++)

- Написан Мастер-RFC `docs/iterations/iter_1a/iter_1a_dsp_rfc.md`, устраняющий противоречия `RESEARCH_DSP.md` и `RESEARCH_ACOUSTIC.md` и фиксирующий 6 решений Архитектора:
  - `AETHER`: `Bass Ratio < 0.70`, `Treble Ratio > 1.15` (теплота низа — `CHAMBER + WARMTH`, `T2 ∈ [0.40, 0.65]`);
  - $A_0$ виолончели `82–104 Hz`; 0-ms атака `WARMTH Stage 1` и параллельные слои `CHAMBER`/`STRINGS`;
  - регистровая маска Барка в `STRINGS`: в `C2–G2 (65–98 Hz)` терции/секунды/септимы подавляются `>= 12 dB`, надстройки раскрываются выше `A2 (110 Hz)`;
  - точные Weber–Fechner tapers 6 `CORE_*` ручек, таблица всех 48 полей `ParameterSnapshot` (`std::array<float,48>`, `enum class Param : uint8_t`, log-skew флаги), сквозной C++20-граф модулей `src/dsp/*` для `1B..4B` и черновой контракт 14 заводских пресетов по 5 категориям;
  - UI-фиксы Итерации 0: бюджет `assets/ <= 6.0 MiB`, маска эф по `glow_v4 - v1`, углы `VOICING` от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO/CELLO/ORGAN`.
- Создан оффлайн-модуль «Искусственное ухо» `src/scripts/vespera_eval.py` (чистый `numpy/scipy/soundfile`):
  - Домен A (ISO 3382-1): `schroeder_edc`, `iso3382_metrics` (EDT/T20/T30, EDT/T30, C80, Bass/Treble Ratio, IACC early/late), `mono_compat_1_3_oct`;
  - Домен B: `sharpness_din` (DIN 45692:2009, стационарная модель Zwicker), `roughness_plomp_levelt`, `fluctuation_strength`, `tristimulus` + Odd/Even, `spectral_centroid`, `tail_sfm`, `hnr_db`, `audio_stats`, `chromatic_180_400_spread_db`, `sweep_snar_db`.
- Проверена совместимость `mosqito 1.2.1` с `numpy 2.0.2` в изолированном `/tmp`-каталоге (импортируется и считает); в обязательный CI не включён, `.venv` не изменялся.
- Создан и прогнан `src/scripts/validate_iter_1a.py`: **17 PASS / 0 FAIL**; артефакты `docs/iterations/iter_1a/plots/validation_iter_1a.json`, `iter_1a_eval_calibration.png`; калибровка на экспоненциальном IR `T60=4.0 s` (`EDT 4.0046`, `T30 3.9897`, отношение `1.0037`), стерео-IACC/моно, Sharpness `×3.042`, Roughness `×6.279`, Тристимулус чёт/нечет, `registry_48_parity` (48/48, 0 расхождений) и baseline всех 7 синтетических WAV.
- Синхронизированы `AGENTS.md` и `docs/MANIFEST.md` (бюджет `assets/ <= 6.0 MiB`, `user/gtr_audio/`, контракт `Bass Ratio < 0.70` / `Treble Ratio > 1.15`), `docs/SPEC.md` (As-Is, 7 разделов, 81 строка), `TODO.md` (удалён `1A`, добавлены UI-фиксы в `5A`), `CHANGELOG.md`, отчёт `docs/iterations/iter_1a/iter_1a_report.md`.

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
