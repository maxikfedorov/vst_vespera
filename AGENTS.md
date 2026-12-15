# AGENTS.md — Операционный регламент разработки VESPERA by FEDOROV

## 1. Железные запреты (нарушение = брак итерации)
1. **СТРОГИЙ ЗАПРЕТ НА VISION:** НИКОГДА не вызывай `read` / `view_image` на `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.ico` файлах. Вся проверка изображений, геометрии, контраста, шрифтов, АЧХ и рендеров выполняется строго числовыми Python-скриптами (`Pillow`, `numpy`, `scipy`) с выводом JSON (`PASS/FAIL`) и сборкой визуальных коллажей для глаз Заказчика.
2. **READ-ONLY `user/`:** Каталог `user/` категорически запрещено изменять, переименовывать или чистить. Формат файлов внутри `user/` всегда определять по сигнатуре через `PIL.Image.open(...).format`, а не по расширению.
3. **СТРОГИЙ SSE2 БЕЗ AVX2 И БЕЗ ВНЕШНИХ ML-РАНТАЙМОВ:** Флаги сборки Linux и MinGW-w64 — строго `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2` (НИКАКИХ `-march=native`, `-march=x86-64-v3`, `-mavx2`). Нейросеть `VesperaHarmNet` работает на чистом C++20 SSE2 из статического header-файла весов (`< 60 KB`), без ONNX Runtime, LibTorch и TensorFlow Lite.
4. **REAL-TIME SAFETY В `processBlock`:** Ноль аллокаций (`new`/`malloc`/`std::vector` resize), ноль мьютексов, ноль syscalls, ноль `juce::String`, ноль `setValueNotifyingHost()` в аудиопотоке (только lock-free atomics + `AsyncUpdater`). На входе `processBlock` обязательна RAII-защита MXCSR `FTZ + DAZ` от денормалов (`ScopedNoDenormals`).
5. **ИЗОЛЯЦИЯ `vespera_dsp`:** Библиотека `src/dsp/` НЕ включает JUCE, APVTS и файловый I/O; собирается автономно для `vespera_cli` и `Vespera_VST3`.
6. **ЗАПРЕТ НА АВТО-ПУШ И АВТО-РЕЛИЗ:** Никогда не выполнять `git push`, `git tag` и `gh release create` без прямой команды Заказчика.

---

## 2. Итерационный SDD-процесс (Фазы A и B)
- **Фаза `A` (Прототип / Калибровка / Обучение ML / RFC):** работа строго в Python (`.venv`) и `docs/iterations/iter_<ID>/`. Боевой C++ (`src/dsp/`, `src/processor/`, `src/ui/`, `src/cli/`) и `CMakeLists.txt` НЕ меняются. Выход — числовой JSON `PASS/FAIL`, audition WAV в `data/iter_<ID>/` (gitignored), графики/мокапы в `plots/` и C++20 RFC для Фазы `B`.
- **Фаза `B` (Боевая реализация C++20 / JUCE 7):** перенос утверждённого RFC в C++, прогон всех гейтов на боевых бинарниках (`vespera_cli`, `vespera_ui_snapshot`), кросс-сборка Windows x64 VST3/Standalone (0 MinGW DLL, 3 экспорта `GetPluginFactory/InitDll/ExitDll`, `stripped`, `JUCE_DISPLAY_SPLASH_SCREEN=0`, `JUCE_MODAL_LOOPS_PERMITTED` только в snapshot-таргете) и системный деплой в `C:\Program Files\Common Files\VST3\Vespera.vst3` (при закрытом Ableton Live, с проверкой MD5 и отсутствия per-user дубля).

### Правила документации (синхронизировать в конце КАЖДОЙ итерации)
- **`docs/SPEC.md`:** строго **As-Is** (только то, что реально существует в репозитории сейчас!), ровно **7 разделов**, строго **`<= 250` строк**, без истории, без планов, без фрагментов кода.
- **`TODO.md`:** только актуальные открытые задачи; выполненные блоки удалять полностью.
- **`CHANGELOG.md`:** перенос выполненных пунктов в `[Unreleased]` (до релиза `1.0.0`).
- **Отчёт `docs/iterations/iter_<ID>/iter_<ID>_report.md`:** строго 5 секций:
  1. `Executive Summary` (таблица гейтов `PASS/FAIL` с ключевыми цифрами),
  2. `Архитектурные и технические решения`,
  3. `Инспекция и метрики`,
  4. `Проблемы, аномалии и Edge Cases`,
  5. `Синхронизация SDD и вопросы к Архитектору`.
- **Атомарный коммит** на ветке `main` с чистым `git status`.

---

## 3. 11 математических инвариантов DSP (обязательный CI-контракт VESPERA)
1. **Real-Time Safety:** `0` аллокаций и мьютексов в `processBlock`, строго SSE2.
2. **Hard-Bypass & Silence:** при `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` после `8 ms` побитовый `Null Test == 0.0`; `Silence Sweep` на всех 48 параметрах `< -120 dBFS`, DC `== 0.0`.
3. **CPU & Denormals:** полный стерео-тракт + ML Brain `RTF < 0.015 @ 48 kHz` и `< 0.030 @ 96 kHz`; рост CPU на хвосте тишины `< 5%`; `Hibernation >= 3×` (0-сэмпловое пробуждение).
4. **Устойчивость & DC:** импульс `0 dBFS` + 10 с белого шума при макс. `FEEDBACK`, `STRETCH = 12 s`, `HARMONY = LOCK` → `0` NaN/Inf, выход `<= +6 dBFS` до лимитера (`<= -0.1 dBFS` после `SafetyLimiter`), остаточный DC `< -70 dBFS`.
5. **Пассивность FDN (`AETHER`):** $\max_{\omega, i} |H_{\text{abs},i}(e^{j\omega})| \le 0.9997$; ортогональность матрицы $\|U^T U - I\|_F < 10^{-5}$; все модулируемые allpass — строго энергосохраняющие normalized lattice.
6. **Инвертированный $T_{60}(f)$:** на `STRETCH = 8 s` по кривым Шрёдера $T_{60}(125\text{ Гц}) \in [0.4, 1.1]\text{ s}$, $T_{60}(4\text{ кГц}) \in [7.2, 8.8]\text{ s}$, $T_{60}(16\text{ кГц}) < 1.5\text{ s}$.
7. **Антиалиасинг ADAA1:** свип `100 Hz – 18 kHz` (`-3 dBFS`) @ `48 kHz` → SNAR `> 70 dB` в `WARMTH` и `> 65 dB` в CFWR-ветке `AETHER`.
8. **Защита баритона от гула:** хроматический прогон `C#1 (34.6 Hz) .. E2 (82.4 Hz)` через `CHAMBER` → разброс RMS в `180–400 Hz` `<= 4.5 dB` (нет «волчьих» пиков).
9. **ML-задержка & Энтропия:** на Drop E без фундаментальной (`HPF 70 Hz`) детекция Chroma/Chord-Change `<= 25 ms`; на диссонансном кластере $w_{\text{key}} < 0.15$ за `< 100 ms`.
10. **Smart Piano Damper:** смена `Em → F#maj7` при `STRETCH = 10 s` → спад старого хвоста `>= 20 dB` за `180 ms`, `0` щелчков.
11. **Моно-совместимость & Multi-SR:** отклонение `(L+R)/sqrt(2)` по 1/3-октавным полосам `< 1.5 dB`, Side `< -40 dB` ниже `120 Hz`; инвариантность на `44.1 / 48 / 88.2 / 96 / 192 kHz` × `16..4096` сэмплов (`< 5%` / `< 1.0 dB`).

**Акустический контракт `AETHER` (Мастер-RFC 1A):** инвертированный `T60(f)` требует **`Bass Ratio < 0.70`**, **`Treble Ratio > 1.15`** (теплоту низа обеспечивают `CHAMBER + WARMTH`, Тристимулус $T_2 \in [0.40, 0.65]$); $A_0$ виолончели `82–104 Hz`; прямой тракт `WARMTH Stage 1` — 0 ms задержки. Пользовательские DI для EDA и обучения ML берутся из `user/gtr_audio/` (строго read-only; при отсутствии файлов — только синтетика).

---

## 4. UI-инварианты JUCE 7 (стандарт FEDOROV)
- Окно жёстко фиксировано (`setConstrainer(nullptr); setResizable(false, false);`), масштаб `85..150%` через `setSize`, без `setTransform`.
- Все спрайты декодируются синхронно в `SpriteMipCache` до первого `paint()`; перед каждым `drawImage*` — `ScopedSaveState` + `Colours::white` + `setOpacity(1.0f)` + `highResamplingQuality`.
- Все не-ASCII строки (`·`, `—`, `→`, `×`, `…`, `°`) — строго через `juce::String::fromUTF8(...)`; `utf8_source_audit == 0`.
- `addAndMakeVisible()` всегда до `setVisible(isActive)`; `TooltipWindow` с `setOpaque(false)` без дублирования с `KnobReadoutOverlay`.
- `0%` GUI CPU в тишине/покое (все 60 FPS таймеры останавливаются); бюджет `assets/ <= 6.0 MiB` (5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4` с унификацией 2 негорящих линз LED).
