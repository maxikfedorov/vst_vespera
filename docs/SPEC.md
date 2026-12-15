# VESPERA — As-Is спецификация репозитория (Итерация 1A)

Статус: завершены Итерация `0` (инфраструктура, CV-аудит, синтетический корпус) и Фаза `A` Итерации `1A`
(Мастер-RFC DSP/ML + калиброванное «Искусственное ухо»). Документ строго **As-Is**: только то, что
реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), лицензия GNU GPLv3.
- Проектные документы-источники в `docs/`:
  - `docs/MANIFEST.md` — продуктовый и архитектурный манифест;
  - `docs/PARAMETER_REGISTRY.md` — канонический реестр 48 APVTS-параметров (10 `CORE_*` + 3 `SYS_*` + 35 `ADV_*`);
  - `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md` — DSP/акустические исследования (не изменялись в 1A).
- На Итерации 1A по-прежнему **нет** боевого C++-кода, `CMakeLists.txt`, целей `vespera_dsp` / `Vespera_VST3` / `vespera_cli` / `vespera_ui_snapshot`; созданы инфраструктура, скрипты, RFC и артефакты аудита.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/scripts/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only исходники Заказчика).
- `cmake/toolchain-mingw-w64-x86_64.cmake` — кросс-тулчейн MinGW-w64 `x86_64-w64-mingw32-gcc/g++-posix`, строго `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`, статическая линковка `-static`; `cmake/mingw_win_shim/Windows.h` — case-shim.
- `assets/`: `EBGaramond12-*.ttf`, `UISans-*.ttf`, `icon_undo.png`, `icon_redo.png`, `icon_lock_closed.png`, `icon_lock_open.png`, `fs_button.png`.
- `docs/runbooks/toolchain_wsl2_mingw.md`, `docs/runbooks/ui_juce7_hidpi_rules.md`.
- `src/scripts/`: `bootstrap_deps.sh`, `bootstrap_env.sh`, `deploy_vst3.sh`, `audit_iter_0.py`, `generate_test_inputs.py`, `vespera_eval.py`, `validate_iter_1a.py`.
- `docs/iterations/iter_0/`: `iter_0_report.md`, `plots/cv_audit_iter_0.json`, `plots/audio_eda_iter_0.json`, `plots/iter_0_cv_audit.png`, `plots/fhole_left_mask.png`, `plots/fhole_right_mask.png`.
- `docs/iterations/iter_1a/`: `iter_1a_dsp_rfc.md`, `plots/validation_iter_1a.json`, `plots/iter_1a_eval_calibration.png`.

## 3. Окружение, toolchain и пины зависимостей

- Проверено: `cmake 3.22.1`, `ninja 1.10.1`, `g++ 11.4.0`, `x86_64-w64-mingw32-g++ 10-win32`, `makensis v3.08-2`, `windres 2.38`, Python `3.10.12` в `.venv`.
- `.venv` (gitignored) создаётся `bootstrap_env.sh`; установлены `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`, `Pillow 11.3.0`, `fontTools 4.65.0`.
- `external/` (gitignored) создаётся `bootstrap_deps.sh`:
  - JUCE `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`;
  - HIIR `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d`.
- NAM, Eigen, AudioDSPTools не подключаются; `mosqito 1.2.1` НЕ установлен в `.venv` (проверялся только в изолированном `/tmp`-каталоге на `numpy 2.0.2`).
- `deploy_vst3.sh` нацелен на `C:\Program Files\Common Files\VST3\Vespera.vst3`, проверяет закрытый Ableton Live, MD5 и отсутствие per-user дубликата.

## 4. Результаты числового CV-аудита Итерации 0 (без изменений)

- `audit_iter_0.py`: **19 PASS / 0 FAIL**; форматы определены через `PIL.Image.open().format`.
- `vespera_frame_v1.png`: 2048×2048 RGBA; непрозрачный bbox `x 365..1682, y 418..1633`; шумовой альфа-канал `43 447 px` (1.0359%).
- 6 отверстий ручек: `WARMTH (514.5, 715.0) d62`, `CHAMBER (709.5, 715.0) d63`, `STRINGS (904.5, 715.0) d62`, `STRETCH (1142.0, 714.5) d63`, `SHEEN (1336.5, 714.5) d63`, `PEDAL (1532.0, 714.5) d62`.
- `HARMONY`: гайка/безель `(507.5, 1024.5) d111.0`, внутреннее отверстие `d42.0`.
- `VOICING`: отверстие `(1532.0, 1024.5) d62.0`; белые точки `PIANO (1536.38, 938.92)`, `CELLO (1482.22, 962.05)`, `ORGAN (1590.13, 962.32)`; описанная окружность центр `(1536.05, 1013.12)`, `R=74.20 px`, ошибка симметрии `0.22°`.
- Футсвичи: `CHAMBER (702.5, 1449.0) d118.0`, `AETHER (1343.0, 1448.5) d118.0`; LED `CHAMBER_LED (703.0, 1289.0) d66.0`, `AETHER_LED (1344.5, 1289.0) d67.0`.
- Эфы (маски `lum<22 & alpha>250`, closing 2): левая bbox `794..975 × 946..1326`, площадь `14 610 px`; правая `1071..1251 × 947..1324`, площадь `11 189 px`; зеркальный IoU `0.6857`; маски `fhole_left_mask.png`, `fhole_right_mask.png`.
- `vespera_frame_glow.png`: `dx=+0.0103`, `dy=-0.0179`, `residual_px=0.0100`; внутри эф `+46.47`, вне `-1.79`, подписи `-1.78`; RGB-сдвиг `[+81.91, +42.54, +14.95]`; варианты `glow_v2..v4` внутри `+102.08 / +137.63 / +156.01`.
- `background_v1.jpeg`: 2336×1752, `4:3`, верхняя 1/5 RGB `(15.31, 12.10, 7.88)`, яркость `11.76`.
- Синтетический корпус `generate_test_inputs.py`: **36 PASS / 0 FAIL**, 7 WAV 48 kHz float32 в `data/test_inputs/` (gitignored), статистика `audio_eda_iter_0.json`; на момент Итерации 0 `user/gtr_audio/` была пуста (`EMPTY_READ_ONLY`).

## 5. Мастер-RFC Итерации 1A (`iter_1a_dsp_rfc.md`)

- Документ `docs/iterations/iter_1a/iter_1a_dsp_rfc.md` сводит `RESEARCH_DSP.md` и `RESEARCH_ACOUSTIC.md` в контракт для Фаз `1B..4B`.
- Закреплены 6 решений Архитектора:
  1. `AETHER`: `Bass Ratio < 0.70`, `Treble Ratio > 1.15`; теплота низа — `CHAMBER + WARMTH` (`T2 ∈ [0.40, 0.65]`).
  2. $A_0$ виолончели `82–104 Hz`; `ADV_FHOLE_AIR` `74–125 Hz`.
  3. `WARMTH Stage 1` — 0-ms атака; `CHAMBER` (10–30 ms) и `STRINGS/Cello` (45–110 ms) — параллельные слои.
  4. Регистровая маска `STRINGS`: в `C2–G2 (65–98 Hz)` терции/секунды/септимы подавляются `>= 12 dB`; `add9/m9/maj7` выше `A2 (110 Hz)`.
  5. Точные tapers 6 `CORE_*` ручек и таблица всех 48 полей `ParameterSnapshot` (`std::array<float,48>`, `enum class Param : uint8_t`, log-skew флаги), побитово совпадающая с `PARAMETER_REGISTRY.md`; сквозной C++20-граф модулей `src/dsp/parameter_registry.h`, `vespera_engine.*`, `warmth_stage.h`, `chamber_stage.h`, `strings_stage.h`, `ml_harmony_brain.h`, `aether_stage.h`; черновой контракт 14 пресетов по 5 категориям.
  6. UI-решения Итерации 0: бюджет `assets/ <= 6.0 MiB`; маска полости эф в `5A` по разности `glow_v4 - v1`; углы `VOICING` от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO / CELLO / ORGAN`.
- `AGENTS.md` и `docs/MANIFEST.md` синхронизированы: бюджет `assets/ <= 6.0 MiB`, `user/gtr_audio/`, контракт `Bass Ratio < 0.70` / `Treble Ratio > 1.15`.

## 6. Оффлайн-модуль «Искусственное ухо» (`vespera_eval.py`) и его валидация

- `src/scripts/vespera_eval.py` — чистый `numpy/scipy/soundfile`, два домена:
  - Домен A (ISO 3382-1): `schroeder_edc`, `iso3382_metrics` (EDT/T20/T30, EDT/T30, C80, Bass/Treble Ratio, IACC early/late), `mono_compat_1_3_oct`;
  - Домен B: `sharpness_din` (DIN 45692:2009, стационарная модель Zwicker, 24 полосы Барка), `roughness_plomp_levelt`, `fluctuation_strength`, `tristimulus` (T1/T2/T3 + Odd/Even), `spectral_centroid`, `tail_sfm`, `hnr_db`, `audio_stats`, `chromatic_180_400_spread_db`, `sweep_snar_db`.
- `src/scripts/validate_iter_1a.py` — **17 PASS / 0 FAIL**; артефакты `docs/iterations/iter_1a/plots/validation_iter_1a.json` и `plots/iter_1a_eval_calibration.png`:
  - экспоненциальный IR `T60=4.0 s`: `EDT 4.0046 s`, `T30 3.9897 s`, `EDT/T30 1.0037`;
  - стерео: `IACC_late` идентичный `1.0`, некоррелированный `0.0155`, моно-ошибка идентичного `< 0.01 dB`;
  - Sharpness: синус 1 kHz `0.936 Acum`, шум 4–6 kHz `2.848 Acum` (отношение `3.042×`); Tail SFM синуса `1.9e-14`, белого шума `0.9487`;
  - Roughness: `100+119 Hz` `0.1787 Asper` vs `100+200 Hz` `0.0285 Asper` (отношение `6.279×`);
  - Тристимулус: `f0+2f0` → `T2=0.5`, `Odd/Even≈0`; `f0+3f0` → `Odd/Even` преобладают нечётные;
  - `registry_48_parity`: 48/48 ID, 0 пропусков, 0 расхождений ID/типа/диапазона/default/skew;
  - baseline-профили всех 7 синтетических WAV сохранены в `validation_iter_1a.json`.

## 7. Известные ограничения текущего состояния

- Отсутствуют C++20/JUCE 7 исходники, CMake-сборка, `vespera_cli`, `vespera_ui_snapshot` и Windows VST3-артефакты — их создание начинается с Итерации `1B`.
- В `user/gtr_audio/BaritoneGuitar_DI_Kasper/` присутствуют 7 пользовательских DI-записей (WAV 44.1 kHz 16-bit stereo, read-only, gitignored через `user/gtr_audio/*`); EDA/`validation_iter_1a.json` в Итерации 1A выполнены только на синтетическом корпусе, пользовательские DI не пересчитывались.
- Психоакустические эталоны в `vespera_eval.py` — собственные реализации формул Zwicker/DIN 45692, Plomp–Levelt, Fluctuation Strength; `mosqito 1.2.1` проверен в `/tmp` (импортируется и считает на `numpy 2.0.2`), но в обязательный CI не включён.
- `mono_compat_1_3_oct` использует нормировку `Mid=(L+R)/2` против RMS-эталона `sqrt((|L|^2+|R|^2)/2)`, чтобы идентичный стерео-IR давал строго `0 dB`; некоррелированные каналы дают потерю около `-3 dB` (плюс статистический разброс по полосам).
- `tail_sfm` на узкополосном шуме `4–6 kHz` при анализе полной полосы `50–16000 Hz` мал из-за пустых бинов; гейт `>0.70` проверяется на широкополосном белом шуме.
