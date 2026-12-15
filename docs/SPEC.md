# VESPERA — As-Is спецификация репозитория (Итерация 0)

Статус: завершена Итерация `0` (инфраструктура, CV-аудит исходников, синтетический тестовый корпус).
Документ строго **As-Is**: описывает только то, что реально существует в репозитории сейчас.

## 1. Назначение и текущая граница продукта

- Продукт: **VESPERA by FEDOROV** — Luthier Resonator, ML Sympathetic Harp & Bright Stretch Reverb (Stereo VST3 & Standalone Windows x64, Linux headless CLI QA), лицензия GNU GPLv3.
- Проектные документы-источники существуют в `docs/`:
  - `docs/MANIFEST.md` — продуктовый и архитектурный манифест;
  - `docs/PARAMETER_REGISTRY.md` — канонический реестр 48 APVTS-параметров (10 `CORE_*` + 3 `SYS_*` + 35 `ADV_*`);
  - `docs/RESEARCH_DSP.md`, `docs/RESEARCH_ACOUSTIC.md` — DSP/акустические исследования.
- На Итерации 0 **нет** боевого C++-кода, `CMakeLists.txt`, целей `vespera_dsp` / `Vespera_VST3` / `vespera_cli` / `vespera_ui_snapshot`; созданы только инфраструктура, скрипты и артефакты аудита.

## 2. Структура репозитория (фактически существующие файлы)

- Корень: `.gitignore`, `AGENTS.md`, `requirements.txt`, `docs/`, `src/scripts/`, `cmake/`, `assets/`, `data/test_inputs/.gitkeep`, `user/` (read-only исходники Заказчика).
- `cmake/toolchain-mingw-w64-x86_64.cmake` — кросс-тулчейн MinGW-w64 `x86_64-w64-mingw32-gcc/g++-posix`, строго `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`, статическая линковка `-static`.
- `cmake/mingw_win_shim/Windows.h` — Linux case-shim для `<Windows.h>`.
- `assets/`: `EBGaramond12-Bold.ttf`, `EBGaramond12-Regular.ttf`, `UISans-Bold.ttf`, `UISans-Regular.ttf`, `icon_undo.png`, `icon_redo.png`, `icon_lock_closed.png`, `icon_lock_open.png`, `fs_button.png` (перенесены из проверенной инфраструктуры FEDOROV).
- `docs/runbooks/toolchain_wsl2_mingw.md`, `docs/runbooks/ui_juce7_hidpi_rules.md` — адаптированные runbooks под VESPERA (`Vespera.vst3`, HIIR, эфы, `TopSystemBar #151311`).
- `src/scripts/bootstrap_deps.sh`, `src/scripts/bootstrap_env.sh`, `src/scripts/deploy_vst3.sh`, `src/scripts/audit_iter_0.py`, `src/scripts/generate_test_inputs.py`.

## 3. Окружение, toolchain и пины зависимостей

- Проверено на Итерации 0: `cmake 3.22.1`, `ninja 1.10.1`, `g++ 11.4.0`, `x86_64-w64-mingw32-g++ 10-win32`, `makensis v3.08-2`, `windres 2.38`, Python `3.10.12` в `.venv`.
- `.venv` (gitignored) создаётся `bootstrap_env.sh`; установлены `numpy 2.0.2`, `scipy 1.14.1`, `matplotlib 3.9.4`, `soundfile 0.13.1`, `Pillow 11.3.0`, `fontTools 4.65.0`, `contourpy`.
- `external/` (gitignored) создаётся `bootstrap_deps.sh`:
  - JUCE `7.0.12` @ `4f43011b96eb0636104cb3e433894cda98243626`;
  - HIIR `v1.50` @ `51ec3c01a1762a42f37539f60d95f5ef515b0f4d` (2x SSE2 oversampling для `WARMTH`).
- NAM, Eigen, AudioDSPTools не подключаются: VESPERA — amp-less инструмент.
- `deploy_vst3.sh` нацелен на `C:\Program Files\Common Files\VST3\Vespera.vst3`, проверяет закрытый Ableton Live, сверяет MD5 и отсутствие per-user дубликата.

## 4. Результаты числового CV-аудита Итерации 0

- Скрипт: `.venv/bin/python src/scripts/audit_iter_0.py` (только числовые `Pillow/NumPy/SciPy` измерения, `user/` read-only).
- Артефакты: `docs/iterations/iter_0/plots/cv_audit_iter_0.json`, `iter_0_cv_audit.png`, `fhole_left_mask.png`, `fhole_right_mask.png`.
- Инвентарь `user/pedal/`: 11 файлов; форматы определены через `PIL.Image.open().format` (10 PNG RGBA + `vespera_reference.jpeg` JPEG RGB; `background_v1.jpeg` JPEG RGB 2336×1752, аспект `4:3`).
- `vespera_frame_v1.png`: 2048×2048 RGBA; непрозрачный bbox `x 365..1682, y 418..1633`; шумовой альфа-канал `0 < alpha < 8` = 43 447 px (1.0359% кадра, порог `< 2%` — PASS); 5 верхних выступов силуэта (4 джека + центральный рельеф).
- 6 отверстий ручек (центр, диаметр px): `WARMTH (514.5, 715.0) 62`, `CHAMBER (709.5, 715.0) 63`, `STRINGS (904.5, 715.0) 62`, `STRETCH (1142.0, 714.5) 63`, `SHEEN (1336.5, 714.5) 63`, `PEDAL (1532.0, 714.5) 62`.
- `HARMONY`: гайка/безель `(507.5, 1024.5)`, внешний диаметр `111.0 px`, внутреннее отверстие `42.0 px`.
- `VOICING`: отверстие `(1532.0, 1024.5) d 62.0 px`; 3 белые точки `PIANO (1536.38, 938.92)`, `CELLO (1482.22, 962.05)`, `ORGAN (1590.13, 962.32)`; дуга через точки: центр `(1536.05, 1013.12)`, радиус `74.20 px`, углы `0° / +46.76° / -46.54°`, ошибка симметрии `0.22°`; центр дуги смещён относительно отверстия на `(+4.05, -11.38) px`.
- Футсвичи (кольца): `CHAMBER (702.5, 1449.0) d 118.0` (кнопка `81.0`, отношение `0.686`), `AETHER (1343.0, 1448.5) d 118.0` (кнопка `82.0`, отношение `0.695`).
- LED-линзы: `CHAMBER_LED (703.0, 1289.0) d 66.0`, `AETHER_LED (1344.5, 1289.0) d 67.0`.
- Эфы (маски по `lum<22 & alpha>250`, closing 2, компоненты >150 px): левая bbox `794..975 × 946..1326` (182×381), площадь `14 610 px`, периметр `1121 px`; правая bbox `1071..1251 × 947..1324` (181×378), площадь `11 189 px`, периметр `1268 px`; зеркальный IoU `0.6857`; контуры сохранены в JSON и PNG-масках.
- `vespera_frame_glow.png`: субпиксельная регистрация к `v1` — `dx=+0.0103 px`, `dy=-0.0179 px`, `residual_px=0.0100` (цель `< 0.15` — PASS); средняя яркость внутри эф `+46.47`, вне эф `-1.79` (|mean| `3.50`), на подписях `-1.78`; золотой сдвиг RGB `[+81.91, +42.54, +14.95]`. Дополнительно зарегистрированы варианты `glow_v2..v4` с усилением свечения внутри эф (`+102.1 / +137.6 / +156.0`).
- `background_v1.jpeg`: верхняя 1/5 полосы средний RGB `(15.31, 12.10, 7.88)`, яркость `11.76` (совместима с `TopSystemBar #151311`, контраст `1.052`), края не пустые/не обрезаны.
- Итог CV-гейтов: **19 PASS / 0 FAIL**.

## 5. Синтетический тестовый корпус и EDA (Итерация 0)

- Скрипт: `.venv/bin/python src/scripts/generate_test_inputs.py` (детерминированный, 48 kHz, 32-bit IEEE float WAV в `data/test_inputs/`, gitignored).
- Артефакт статистики: `docs/iterations/iter_0/plots/audio_eda_iter_0.json`.
- Сгенерировано 7 файлов:
  - `synth_baritone_E1_nofund_48k.wav` — mono 4.0 s, E1 41.2034 Hz через HPF 70 Hz (4-й порядок), подавление фундаментальной `-48.34 dB`, энергия <65 Hz `0.001%`;
  - `synth_chromatic_Csharp1_to_E2_48k.wav` — mono 8.0 s, 16 нот C#1 34.648 Hz .. E2 82.407 Hz по 0.5 s;
  - `synth_chord_rach_cm_add9_48k.wav` — stereo 6.0 s, `Cm(add9)` (`C2 G2 C3 Eb3 G3 D4`);
  - `synth_chord_change_Em_to_Fsharpmaj7_48k.wav` — stereo 5.0 s, `Em` 2.5 s → `F#maj7` 2.5 s (граница на 2.500 s);
  - `synth_chromatic_cluster_48k.wav` — mono 4.0 s, `Em` 2.0 s → 12-нотный хроматический кластер E2..D#3 2.0 s;
  - `synth_pluck_impulse_48k.wav` — mono 12.0 s, широкополосный транзиент 3 ms + тональный сустейн E2;
  - `synth_sine_sweep_100_18k_48k.wav` — mono 10.0 s, логарифмический свип 100 Hz–18 kHz, пик `-3.000 dBFS`.
- EDA пользовательских DI: проверены `user/gtr audio/` и `user/gtr_audio/`; на момент Итерации 0 файлов нет (`status: EMPTY_READ_ONLY`), пайплайн метрик (SR/битность/каналы/длительность/Peak/RMS/Crest/<65 Hz/180–400 Hz/слабость фундаментальной) реализован.
- Итог аудио-гейтов: **36 PASS / 0 FAIL**.

## 6. Документация, процесс и отчётность

- `TODO.md` — открытая поэтапная дорожная карта итераций `1A` .. `6`.
- `CHANGELOG.md` — накопленные изменения в секции `[Unreleased]`.
- `docs/iterations/iter_0/iter_0_report.md` — отчёт Итерации 0 строго по 5 секциям регламента `AGENTS.md`.
- Инварианты и регламент Фаз `A`/`B` зафиксированы в `AGENTS.md`; `user/` остаётся read-only; артефакты `data/iter_*` и `data/test_inputs/*.wav` в `.gitignore`.

## 7. Известные ограничения текущего состояния

- Отсутствуют C++20/JUCE 7 исходники, CMake-сборка, `vespera_cli`, `vespera_ui_snapshot` и Windows VST3-артефакты — их создание начинается с Итерации `1B`.
- В `user/gtr_audio/` нет пользовательских DI-записей; EDA выполнена только на синтетическом корпусе.
- Пороговая сегментация правой эфы по яркости даёт меньшую площадь (`11 189 px`) и зеркальный IoU `0.686` из-за более мягкого контраста тени справа; для UI-масок 5A/5B следует использовать сохранённые контурные маски/JSON.
- Центр дуги `VOICING` смещён относительно центра отверстия селектора на `(+4.05, -11.38) px` — это исходная геометрия арта, которую UI должен учитывать.
