# Iteration 7A — Мастер-RFC релиза VESPERA v1.1.0

Статус: **Фаза A (read-only аудит, RFC утверждается перед 7B/7C/7D)**.
База: `main` @ `0a6cfa8`, релиз `v1.0.0` (Итерации `0..6`).
Границы 7A: код `src/`, `CMakeLists.txt`, `assets/`, `installer/`, `.github/` не изменяются; `user/` read-only.
Версия `1.1.0` вводится в фазе `7B/7D` при боевой реализации и подготовке релиза.

---

## 1. Подтверждённое состояние кода (аудит)

| № | Находка | Файл:строки | Статус |
|---|---|---|---|
| 1 | `getTailLengthSeconds()` жёстко возвращает `0.0` | `src/processor/plugin_processor.h:35` | ПОДТВЕРЖДЁННЫЙ БАГ |
| 2 | `isNonRealtime()` нигде не используется; hibernation работает и в offline bounce | `src/processor/plugin_processor.cpp:71-123`, `src/dsp/vespera_engine.cpp:426-540` | ПОДТВЕРЖДЁННЫЙ БАГ |
| 3 | `getBypassParameter()` не переопределён → `nullptr` (JUCE VST3 wrapper сам создаёт `AudioParameterBool("byps","Bypass",false)` и вызывает `processBlockBypassed`) | `src/processor/plugin_processor.h:15-50`; `external/JUCE/.../juce_audio_plugin_client_VST3.cpp:611-624,3699-3702` | ФАКТ, не баг |
| 4 | `isBusesLayoutSupported()` требует `in == out`: разрешены только `1→1` и `2→2`; `1→2` и `2→1` отклоняются | `src/processor/plugin_processor.cpp:80-87` | ОГРАНИЧЕНИЕ |
| 5 | При чтении 2-го канала краша нет: все обращения к `inputs[1]/outputs[1]` под `channels > 1` / `totalOut`; в `processBlock` лишние выходы чистятся | `src/processor/plugin_processor.cpp:93-96,112-117`; `src/dsp/vespera_engine.cpp:180,193,349,495-496` | ЗАКРЫТО |
| 6 | `processBlock` с `numSamples == 0` безопасен: ранний `return` после snapshot/MIDI, движок также guard-ит `numSamples <= 0`; все стадии guard-ят `n <= 0` | `plugin_processor.cpp:111-114`; `vespera_engine.cpp:385`; `warmth_stage.h:97,288`; `chamber_stage.h:89`; `strings_stage.h:84`; `aether_stage.h:271`; `ml_harmony_brain.h:151` | ЗАКРЫТО |
| 7 | Рваные блоки `1,7,13,197` не падают, НО control-rate счётчики сбрасываются на границе блока: `WarmthStage` `(i&7)==0` и `(i&15)==0`; `StringsStage` локальные `vibCounter=0`; `ChamberStage` `(i&15)==0`; `AetherStage` `(nidx&15)==0` | `warmth_stage.h:174,310`; `strings_stage.h:169-171,216`; `chamber_stage.h:226`; `aether_stage.h:414` | ПОДТВЕРЖДЁННЫЙ БАГ (block-size зависимость) |
| 8 | `WarmthStage::processOpto` при коротком блоке (`n<16`) всё равно добавляет `grSum_ += gr*16; grCount_ += 16` — искажение `meanOptoGrDb` | `warmth_stage.h:333-335` | ПОДТВЕРЖДЁННЫЙ БАГ (телеметрия) |
| 9 | `MidiCcRouter`: audio thread только пишет atomics + `triggerAsyncUpdate()`; APVTS меняется в `handleAsyncUpdate` на message thread (`setValueNotifyingHost` без `begin/endChangeGesture`, без `UndoManager` transaction) | `midi_cc_router.cpp:23-94` | ПОДТВЕРЖДЁННЫЙ БАГ (джиттер + Touch/Latch + offline) |
| 10 | `cancelPendingUpdate()` в деструкторах уже есть и у `MidiCcRouter`, и у `VesperaAudioProcessor` | `midi_cc_router.cpp:18-21`; `plugin_processor.cpp:53-58` | ЗАКРЫТО (для AsyncUpdater) |
| 11 | `AetherStage::designBank` троттлится `45 ms` (`0.045*sr`), внутри `pow` ×64, `exp` в 10-итерационном `mzLowShelf` ×16, 256 `sin/cos` + 4096 комплексных проверок пассивности | `aether_stage.h:201,297-326,1019-1025,1104-1236` | ПОДТВЕРЖДЁННАЯ ПРОБЛЕМА (ступеньки + CPU) |
| 12 | `CFWR-ADAA1` после `|x|` имеет только DC-block 120 Гц; пост-HPF ~420 Гц отсутствует | `aether_stage.h:129-132,624-638,763-770` | ПОДТВЕРЖДЁННАЯ ПРОБЛЕМА (интермодуляционные тоны) |
| 13 | `HarmonyBrain` сбрасывает VQT/HMM/chroma-историю при засыпании движка; пробуждение использует уже обнулённое состояние | `vespera_engine.cpp:529-533`; `ml_harmony_brain.h:79-125`; `vespera_engine.cpp:466-470` | ЗАКРЫТО (тест-регрессия добавится) |
| 14 | В `vespera_cli` есть только суммарный `knob-sweep RTF` и `p95_block_us`; `p99.9`/`max` для блоков 32/64 отсутствуют | `vespera_cli.cpp:1384-1485` | НЕДОСТАЮЩИЙ ИНСТРУМЕНТ |
| 15 | Кроссплатформенность: `<xmmintrin.h>/<pmmintrin.h>/<emmintrin.h>`, `__m128/__m128i`, 40+ `_mm_*`, жёсткие HIIR `*Sse`, GCC-флаги в CMake, `VST3_AUTO_MANIFEST FALSE` глобально, `FORMATS VST3 Standalone` без `AU` | `warmth_stage.h:9-11`; `chamber_stage.h:10`; `ml_harmony_brain.h:10`; `strings_stage.h:9`; `aether_stage.h:11-13`; `vespera_engine.h:16-52`; `vespera_console_ui.cpp:6,205-230`; `CMakeLists.txt:13-15,104-120,149-173` | НЕ ГОТОВО К MSVC/ARM64 |
| 16 | `external/hiir` v1.50 содержит `Upsampler2xSse/Neon/Fpu`, `Downsampler2xSse/Neon/Fpu`; Neon-варианты имеют идентичный `process_sample` API | `external/hiir/Upsampler2xNeon.h`, `Upsampler2xSse.h`, `Downsampler2xNeon.h`, `Downsampler2xFpu.h` | ГОТОВО К ИСПОЛЬЗОВАНИЮ |
| 17 | CI отсутствует (`.github` нет); `VST3_AUTO_MANIFEST FALSE` оправдан только для кросс-MinGW без Wine | `CMakeLists.txt:116`, `.gitignore` | НЕ ГОТОВО К 7D |
| 18 | Меню: 4 `PopupMenu` (`showParameterContextMenu`, `showPresetMenu`, `showSettingsMenu` + submenu, `showChannelMenu`); `VesperaLookAndFeel` стилизует только tooltip и 3 цвета | `plugin_editor.cpp:513-530,552-577,582-639`; `advanced_drawer.cpp:680-695`; `vespera_look_and_feel.cpp:16-38` | ПОДТВЕРЖДЕНО |
| 19 | Кнопка Save делает немедленный `saveCurrentAsUser()` без диалога/оверлея ввода имени | `plugin_editor.cpp:79,641-646`; `preset_manager.cpp:250-286` | ПОДТВЕРЖДЕНО (диалога сохранения нет) |
| 20 | Нет кнопки копирования `A↔B`; есть только тумблер `toggleAbSlot()` | `plugin_editor.cpp:623-640`; `vespera_console_ui.cpp:646-670` | ОТСУТСТВУЕТ |
| 21 | Тени корпуса и 7 ручек не рисуются отдельно: `PedalFaceplate` только блитит композиты, `PedalControls` только рисует hover-диск и спрайт ручки; в `AdvancedControlCell` есть только локальная контактная тень | `vespera_console_ui.cpp:796-875`; `sprite_mip_cache.cpp:224-280`; `advanced_drawer.cpp:474-480` | ПОДТВЕРЖДЕНО |
| 22 | Подсветка ручек — сплошной `fillEllipse` с `alpha=0.10` (жёсткая граница-ободок, не градиент): 6 ручек + VOICING + MIX/OUT | `vespera_console_ui.cpp:828-833,904-907,1470-1476` | ПОДТВЕРЖДЁННАЯ ПРИЧИНА |
| 23 | Подсветка `ADVANCED`: круговой radial gradient с радиусом `rx≈72`, наложенный на эллипс `ry=18.5` → на верхней/нижней кромке эллипса альфа ~0.16, жёсткий срез («кривой полукруг») | `vespera_console_ui.cpp:1510-1523`; `layout.json` `advanced_handle.text_rect=[447,694,67,13]` | ПОДТВЕРЖДЁННАЯ ПРИЧИНА |
| 24 | 27 рисок: `lit honey alpha 0.96/0.88/0.68`, `unlit brassDark 0.82/0.66/0.48`, ширины `1.6/1.15/0.8`; нет bloom | `advanced_drawer.cpp:482-505` | ПОДТВЕРЖДЕНО |
| 25 | Шеврон: `collapseHover_` bool, мгновенное переключение в `mouseMove/mouseExit`, отдельного fade нет; таймер `AdvancedDrawer` занят только slide | `advanced_drawer.cpp:1840-1927,1999-2022,1528-1565` | ПОДТВЕРЖДЕНО |

---

## 2. Фаза 7B — DSP / DAW / SIMD / кроссплатформенность

### 2.1 DAW-контракт (`src/processor/plugin_processor.*`, `src/dsp/vespera_engine.*`)

1. **`getTailLengthSeconds()`** (заменить `plugin_processor.h:35`):
   - Читать lock-free `rawParameters_` (atomic relaxed; сообщение/хост-поток безопасно): `CORE_HARMONY`, `ADV_STR_MODE`, `ADV_AETHER_LATCH`, `CORE_AETHER_ON`, `CORE_PEDAL`, `CORE_STRETCH`.
   - Возвращать `std::numeric_limits<double>::infinity()`, если:
     `CORE_HARMONY == 2 (LOCK)`, ИЛИ `ADV_STR_MODE == 2 (Drone)`, ИЛИ
     `ADV_AETHER_LATCH == 1 && CORE_AETHER_ON == 1 && CORE_PEDAL > 0` (Freeze).
   - Иначе: `std::max(2.0, stretchSeconds * 1.25)` (`stretch` уже в секундах, диапазон `0.5..12`).
   - Не менять 48 APVTS ID; не вводить новый параметр.
   - Приёмка: unit/CLI-тест проверяет значения `0.5..12` (`6.25..15.0`), `inf` для 3 режимов и смену на лету.

2. **Offline bounce / `isNonRealtime()`**:
   - В `VesperaAudioProcessor::processBlock` считывать `const bool offline = isNonRealtime();` и передавать в `VesperaEngine::process(..., bool offline)` (добавить параметр с default `false`, чтобы не ломать CLI/существующие вызовы) либо в новый `engine_.setOfflineRender(offline)`.
   - В `vespera_engine.cpp`: при `offline == true` запретить переход в `sleeping_` (условие `vespera_engine.cpp:521` дополнить `&& ! offline`), а если движок уже спал — немедленно разбудить (`sleeping_ = false; wakeTransitions++`) и не выполнять early return ветки сна (`vespera_engine.cpp:455-470`).
   - Полностью отключать `Zero-Idle Hibernation` в offline гарантирует бит-в-бит детерминизм bounce; входной/выходной тракт не меняется.
   - Приёмка: `--hibernation-test` + новый `--offline-hibernation-test`: `sleep_transitions == 0` в offline, выходной WAV совпадает с online-рендером без hibernation (`max_abs_diff == 0` при одинаковом блоке).

3. **`getBypassParameter()`**: оставить `nullptr` (не отменять, не добавлять 49-й параметр). Зафиксировать в `docs/SPEC.md` после 7B: JUCE VST3 wrapper экспортирует встроенный `byps`/Bypass (`kIsBypass`), AU использует `kAudioUnitProperty_BypassEffect`; `processBlockBypassed` по умолчанию passthrough, latency `0`, поэтому PDC-рассинхрона нет. При желании добавить `processBlockBypassed` override с 8-мс fade не требуется для 1.1.0; в 7D `vst3validator`/`pluginval` подтверждают bypass.

4. **`isBusesLayoutSupported()`**:
   - Разрешить `1→1`, `1→2`, `2→2` (вход mono/stereo, выход mono/stereo, запретить `2→1` и нестандартные наборы/disabled).
   - В `processBlock`: строить `const float* inPtrs[2]` / `float* outPtrs[2]`; для `1→2` подавать `inPtrs[0] = inPtrs[1] = buffer.getReadPointer(0)` и вызывать `engine_.process(..., channels=2, ...)`, чтобы правый канал был дублем моно (а не тишиной), а не полагаться на очистку `totalIn..totalOut`.
   - `prepareToPlay` уже берёт `clamp(getTotalNumOutputChannels(),1,2)` (`plugin_processor.cpp:73`); для `1→2` `numChannels_=2`.
   - Приёмка: `--max-block`/snapshot test с layout `1→1`, `1→2`, `2→2`, `numSamples=0,1,7,13,197`; `0` NaN/alloc; `1→2` L==R.

5. **Рваные буферы и `numSamples`**:
   - Заменить локальные `(i & k)`/локальные счётчики на постоянные члены стадий:
     - `WarmthStage`: `uint32_t ctrlPhase_`/`optoPhase_`; обновление каждые 8/16 сэмплов по непрерывному счётчику; в `processOpto` накапливать `grSum_ += gr * actualSamplesSinceUpdate; grCount_ += actualSamples` (или `min(16,...)` по фактическому интервалу); не зависеть от `n`.
     - `StringsStage`: вынести `vibCounter_` в член, инкрементировать без сброса в `process`; обновления строго каждые 8/32 сэмпла.
     - `ChamberStage`: `fbCtr_` member для `(i&15)` вместо локального `i`; `configureLoop`/коэффициенты по изменению параметров не трогать.
     - `AetherStage`: `modCtr_` member для `(nidx&15)`; `trCtr_` уже member; `frame_` глобальный.
   - Никаких предположений о кратности `maxBlockSize_`; `numSamples == 0` early return сохраняется.
   - Приёмка: новый `--ragged-block-test` прогоняет `1,7,13,197` при `48/96 kHz` с автоматизацией `STRETCH`; сравнение с блочным `512` по RMS/спектру `<= 5% / <= 1.0 dB` (инвариант 11), `0` NaN/alloc.

6. **MIDI buffer hygiene**: после `midiRouter_.handleMidiBuffer(...)` очищать/потреблять входной `midiMessages` (плагин `producesMidi() == false`, `plugin_processor.h:33`), чтобы CC не утекали как MIDI output в AU/Standalone/хостах. Проверять, что `getNumEvents` после `processBlock == 0`.

### 2.2 `MidiCcRouter` — аудио-путь без джиттера + DAW-жесты

Текущее состояние: `handleMidiBuffer` пишет `pendingNorm_`/`dirtyMask_` и вызывает `triggerAsyncUpdate()` (`midi_cc_router.cpp:58-71`); `handleAsyncUpdate` на message thread вызывает `setValueNotifyingHost` (`:75-94`). В offline-рендере message thread может не крутиться → CC не влияет на звук; в реальном времени задержка 15–50 мс + ступеньки.

Целевая архитектура:
- **(a) Прямой сглаженный путь в аудиопотоке:**
  - В `MidiCcRouter` добавить lock-free `std::array<std::atomic<float>, kParamCount> audioTargetNorm_` (init `-1.0f`), `std::atomic<uint32_t> audioDirtyMask_`; аудиопоток в `handleMidiBuffer` пишет `norm = value/127.0f` в `audioTargetNorm_[mapped]`, ставит бит; дополнительно сохраняет `lastCcNorm_` для message-потока.
  - В конструкторе (message thread) скопировать `NormalisableRange<float> ranges_[48]` из `apvts_.getParameter(id)->getNormalisableRange()`; никаких `juce::String`/аллокаций в audio path. Для Bool/Choice квантовать (`round`/`>=0.5`).
  - В `VesperaAudioProcessor::processBlock` после снятия APVTS snapshot и ДО `engine_.process` вызвать `midiRouter_.applyAudioTargets(snapshot_, numSamples, sampleRate)` (audio-thread-only метод): для каждого dirty param вычислять `targetActual = ranges_[i].convertFrom0to1(norm)`, вести однополюсное сглаживание с `tau ≈ 8 ms` на блок (`alpha = 1 - exp(-n/(tau*sr))`; при желании внутриблочная линейная рампа `SmoothedValue`-стиля без аллокаций), писать в `snapshot_.values[i]`. Для `Float`-параметров применяется немедленно в том же `processBlock`; для дизайна CC на log-осях (`CORE_STRETCH` и т.п.) используется именно `convertFrom0to1`, а не прямая нормализованная величина.
  - Флаг override снимать после того, как message-поток синхронизировал APVTS (или при внешнем изменении параметра хостом), чтобы host automation не конфликтовала с CC.
  - `triggerAsyncUpdate()` из audio thread оставить только для UI/APVTS-синхронизации (не для DSP).
  - Приёмка: `--midi-cc-offline-test`/snapshot: одиночный CC в `processBlock` меняет выход в том же блоке без `perfFlushAsync`; offline прогон с MIDI CC работает без message loop; `0` alloc/NaN; шаг параметра на блок 32 плавный (нет щелчка > -60 dBFS).

- **(b) Жесты для Touch/Latch и UndoManager:**
  - В `MidiCcRouter` message-thread состояние: `std::array<bool,48> gestureActive_`, `std::array<double,48> lastCcMs_`, `juce::Timer gestureTimer_` (50–100 мс).
  - В `handleAsyncUpdate` (message thread): при первом CC для param — `undoManager->beginNewTransaction("MIDI CC")`, `param->beginChangeGesture()`, `gestureActive_[i]=true`; далее только `setValueNotifyingHost(norm)` и `lastCcMs_[i] = now`. По таймеру: если `now - lastCcMs_[i] >= 250 ms` → `param->endChangeGesture()`, `gestureActive_[i]=false`; когда активных жестов нет — остановить таймер (`stopTimer()`).
  - Деструктор: `stopTimer(); cancelPendingUpdate();` затем для всех `gestureActive_` вызвать `endChangeGesture()` (message thread при разрушении плагина) — исключить залипание Touch.
  - `UndoManager` доступен через `VesperaAudioProcessor` или передать указатель в `MidiCcRouter`; `beginNewTransaction` только при открытии жеста, не на каждый CC.
  - Приёмка: snapshot test с серией CC проверяет `asyncTriggerCount`, что `setValueNotifyingHost` происходит в message thread, gesture begin/end однократны (можно считать через test-хуки/историю параметра), `UndoManager` undo возвращает значение; деструктор при активном gesture не оставляет висящего gesture (тест через `AudioProcessorParameter` callback-счётчик).

### 2.3 DSP-улучшения

1. **`AetherStage::designBank` → быстрый SIMD + control-rate интерполяция:**
   - Убрать `45 ms` троттл `designIntervalSamples_ = 0.045*sr` (`aether_stage.h:201`) и `samplesSinceDesign_` ветку (`:297-326`); заменить на control-rate hop `kDesignHop = 32` сэмпла (допустимо 16–32, выбираем 32 для CPU-запаса) и полную отмену ступенек за счёт линейной рампы коэффициентов.
   - В `prepare()`/`prepareSharedDesign()` предвычислить: `kGain_i = -3·log2(10)·L_i/fs` для 16 линий; таблицы `cos/sin` и `z^1..z^4` для частотной сетки пассивности (256 точек); `highShelfShared_` уже предвычисляется (`:1085-1101`).
   - `designBankFast()`:
     - `gainFor(T) = exp2(kGain_i / T)` через новую `fastmath::exp2Approx` (полином 4–5 степени, относительная погрешность `< 1e-5`, векторизован 4×float / NEON); 4 набора (`T_air*0.92`, `T_low_eff`, `T_mid`, `0.180`) для 16 линий за 4 SIMD-итерации.
     - `mzLowShelf`: `exp(-g·wc)` через `exp2Approx`; итерации `air`-полки сократить до 4–5 (секущая/Ньютон в log-домене с допуском `1e-7`) с проверкой точности; убрать `std::pow` полностью.
     - Проверку пассивности выполнять по предвычисленным `z`-таблицам, векторизованно по 16 линиям (4×4 lane) на 256 точках (без `cos/sin` в аудио-вызове); при `max > 0.9997` масштабировать как сейчас; порог `<= 0.9997` сохраняется.
     - Сохранить точный текущий дизайн для статического состояния: при первом вызове/после успокоения параметров (нет изменений N блоков) допускается один точный расчёт/кэш; либо верифицировать fast-путь на совпадение `gBase/gDamp/fB/fA` в пределах `1e-5` и пассивности, чтобы не менять звук заводских пресетов.
   - Интерполяция коэффициентов: хранить `cur[9][16]` и `target[9][16]` для `fB0..4,fA1..4`, `gBase`, `gDamp`; на каждом hop обновлять target из `designBankFast` (только при изменении параметров > deadband), а на каждом сэмпле/малом шаге двигать `cur += (target-cur) * (1/32)` (векторно 4 lane, либо линейная рампа ровно 32 сэмпла). Это устраняет ступеньки автоматизации `STRETCH` при 32-sample control rate.
   - Приёмка: `--knob-sweep-bench` `RTF < 0.015 @48k`; `--aether-ir` g_base/g_damp/fA/fB соответствуют v1.0.0 в пределах `1e-5`, `max|H_loop| <= 0.9997`; новый `--aether-zip-test`/анализ выхода при ramp `STRETCH 0.5→12` — отсутствие скачков коэффициентов (максимальный шаг < 1/32 от целевого), `0` alloc/NaN; ступеньки `45 ms` отсутствуют (обновление каждые 32 сэмпла, ramp 32 сэмпла).

2. **`CFWR-ADAA1` пост-фильтр:**
   - Текущая цепь: sidechain 450–4200 Гц (`cfwrHpR_`, `cfwrLpA_`, `:128-132`) → HIIR 2× → `adaaStep` для `|x|` → HIIR down → **только DC-block 120 Гц** (`:630-634`) → clamp/интерполяция 16×. Разностные тона `|f1-f2|` могут попадать в 120–420 Гц и инжектироваться в FDN как сияние.
   - Добавить после `cfwrDown` 2-го порядка Butterworth HPF `~420 Гц` (`biquad` ×1, `Q=0.7071`, коэффициенты предвычислены в `prepareCoreFilters()`), сохраняя 120 Гц DC-block каскадом (или заменить 120 Гц на 2-й порядок 420 Гц + DC-блок; в RFC фиксируем каскад `HPF2 420 Hz` после DC-block для максимальной чистоты). То же в `processCfwrCore` (`:749-770`) для диагностического паритета. Состояние сбрасывать в `reset()/ResetCoreState()`, 0 аллокаций.
   - Приёмка: `--aether-cfwr-core` на двухтоновом входе (например `2000+2300 Гц`, разностный тон `300 Гц`): подавление разностного тона `>= 12 дБ` относительно v1.0.0 при сохранении `SNAR > 65 дБ` в CFWR-ветке и `> 70 дБ` в Warmth; DC `< -70 dBFS`; полоса сияния `450..4200 Гц` не деградирует (`<= 0.5 дБ` вставных потерь на 450 Гц); `--aether-stress`/`--aether-ir` без NaN/Inf и `max|H_loop| <= 0.9997`.

3. **`HarmonyBrain` WCET и CLI:**
   - Текущая нагрузка: на каждом сэмпле 2 double-биквада дециматора (`ml_harmony_brain.h:423-441`); `pushDecimated` на каждом 8-м сэмпле (48 double-резонаторов VQT + `sqrt`) (`:419-441`); `emitFrame` раз в `hop_=60` (≈10 мс @48k, 100 Гц) — 48 `std::log` + `runHarmNet` (9222 параметра) + Temperley HMM 24×24 + обновление `chromaHist` (`:443-500`, `:718-1006`). Пиковая нагрузка приходится на блок, попавший на `emitFrame`; на `blockSize=32` это каждый ~15-й блок, на `blockSize=64` — каждый ~7–8-й.
   - Добавить в `vespera_cli` режим `--wcet-bench` (или расширить `--knob-sweep-bench` флагом `--wcet`):
     - параметры: `--wcet-block 32,64` (или два прогона), `--sr 48000/96000`, длительность `>= 30 с` аудио, предварительный warm-up; сценарий с активными `CHAMBER/STRINGS/AETHER`, `CORE_HARMONY=ADAPT/LOCK`.
     - `steady_clock` вокруг каждого `engine.process(...)`, массив `double blockUs` предвыделен до цикла; после сортировки вывести JSON: `blocks`, `block_size`, `p50_us`, `p95_us`, `p99_us`, `p99_9_us`, `max_us`, `deadline_us` (`block/sr*1e6`), `p99_9_deadline_ratio`, `max_deadline_ratio`, `frame_emit_blocks` (считать по `engine` telemetry frame_counter или счётчику вызовов).
     - Для полного плагинного `VesperaAudioProcessor::processBlock` (APVTS snapshot + MIDI router) добавить аналогичный головной прогон `--audio-wcet-bench` в `vespera_ui_snapshot`/отдельный JUCE-free? `vespera_cli` не линкует JUCE; в snapshot target (Linux) добавить режим, замеряющий `processor.processBlock` на том же сценарии.
   - Приёмка: `p99_9` и `max` задокументированы для `32` и `64`; гейт локального 7B: на эталонной машине `p99_9_deadline_ratio < 0.60`, `max_deadline_ratio < 1.0` при 48 kHz block 32/64; в CI Linux/Windows/macOS — информационный JSON + отсутствие регрессии >15% от baseline-метки (без ложных падений от шумных раннеров).

4. **Hibernation и `HarmonyBrain`:** подтверждено: при входе в сон `vespera_engine.cpp:529-533` вызывает `brain_.reset()`, который обнуляет `vqtRe/Im`, `prevMag`, `chromaHist`, `post_`, `flatState_`, `lockedChroma`, `lastFeatures/logits`, `damperState`, `trigger` (`ml_harmony_brain.h:79-125`), пробуждение (`:466-470`) использует уже чистое состояние. В 7B добавить регрессионный тест `--hibernation-memory-test`: (1) аккорд 30 с, (2) тишина 2.2+ с до `sleeping`, (3) новая фраза; сравнить `HarmonyTelemetry`/`chroma/g_str` с чистым инстансом после того же времени (допуск `1e-4`) и убедиться, что `frame_counter`/история не содержат старого аккорда; offline-вариант — `sleep_transitions == 0`.

### 2.4 Портируемость x86_64 (MSVC/GCC/Clang) + macOS ARM64

Инвентарь платформо-зависимого кода:
- `src/dsp/warmth_stage.h`: `#include <xmmintrin.h>` (:11), `hiir/Upsampler2xSse.h`/`Downsampler2xSse.h` (:9-10), `__m128` ×25, `_mm_rcp_ss/ss` и др.
- `src/dsp/chamber_stage.h`: `#include <emmintrin.h>` (:10), `__m128` ×18 (`_mm_setzero_ps`, `_mm_set1_ps`, `_mm_rcp_ss`, …).
- `src/dsp/strings_stage.h`: `#include <emmintrin.h>` (:9), `__m128` ×33 (только float-операции).
- `src/dsp/aether_stage.h`: `#include <emmintrin.h>` (:13), `hiir/*Sse` (:11-12), `__m128` ×67, включая integer/`_mm_castsi128_ps`, `_mm_set_epi32` (FWHT mask), `_mm_shuffle_ps`, `_mm_load_ps/store_ps`.
- `src/dsp/ml_harmony_brain.h`: `#include <emmintrin.h>` (:10) не используется (можно убрать/заменить).
- `src/dsp/vespera_engine.h`: `#include <xmmintrin.h>/<pmmintrin.h>` + `ScopedNoDenormals` MXCSR FTZ+DAZ только при `__SSE2__/_M_X64/_M_IX86` (:16-52); на ARM64 `VESPERA_HAS_MXCSR 0` → нет защиты от денормалов (нужен `FPCR.FZ`).
- `src/ui/vespera_console_ui.cpp`: `#include <emmintrin.h>` (:6), `__m128i` + 12 SSE2 integer intrinsics в кроссфейде `PedalFaceplate` (:205-230).
- HIIR: `external/hiir` v1.50 предоставляет `Upsampler2x{Sse,SseOld,Neon,NeonOld,Fpu}`, `Downsampler2x{Sse,SseOld,Neon,NeonOld,Fpu}`, `PhaseHalfPi*`, `StageData*`; Neon API `process_sample(float&,float&,float)` идентичен Sse (порядок выходов проверен: `out_0=lane1`, `out_1=lane0`).
- Windows-специфичное: `CMakeLists.txt:149-173` (`CMAKE_CROSSCOMPILING` → MinGW shim, `installer/vespera.rc`, `x86_64-w64-mingw32-strip`), `installer/vespera.rc`/`vespera_setup.nsi`, `JUCE_WEB_BROWSER=0`, `JUCE_USE_CURL=0`, `JUCE_DISPLAY_SPLASH_SCREEN=0`.

Проект `src/dsp/simd_compat.h` (заголовок без JUCE/аллокаций):
- Определить `namespace vespera::simd`:
  - x86_64 (GCC/Clang/MSVC): `using f32x4 = __m128; using u8x16 = __m128i;` и inline-обёртки `set1/load/loadu/store/storeu/add/sub/mul/div/rcp/rcp1/cmpgt/and/andnot/or/shuffle/setps/cvtss/setzero` поверх нативных `_mm_*` (MSVC использует `<immintrin.h>/<xmmintrin.h>/<emmintrin.h>/<pmmintrin.h>`).
  - ARM64 (`__aarch64__`/`_M_ARM64`): `#include <arm_neon.h>`, `using f32x4 = float32x4_t;` `using u8x16 = uint8x16_t;`; те же функции через `vdupq_n_f32`, `vld1q_f32`, `vst1q_f32`, `vaddq_f32`, `vsubq_f32`, `vmulq_f32`, `vrecpeq_f32` + 1 Newton-Raphson шаг (для `rcp`), `vcgtq_f32`, `vbslq_f32`/`vandq_u32`, `vgetq_lane_f32`; для `_mm_set_ps(a,b,c,d)` маппинг порядка lane `[a,b,c,d]` (проверить тестом `simd_compat_test`: все операции побитово/`1e-6` совпадают с SSE2 на x86 и эталоном).
  - `simd_mix16_u8(const uint8_t* a, const uint8_t* b, uint8_t* dst, int bytes, int t)` — integer blend `(a*(256-t)+b*t)>>8`; на x86 текущая SSE2 реализация, на ARM64 NEON `vld1q_u8/vzip/vmull` или скалярный fallback (хвост уже есть) — кроссфейд UI не hot (<1 мс).
- Заменить `#include <...intrin.h>`/`__m128` в `warmth/chamber/strings/aether` на `#include "simd_compat.h"` и `vespera::simd::f32x4` + обёртки; для `ml_harmony_brain.h` удалить неиспользуемый `<emmintrin.h>`.
- В `simd_compat.h` же (или `hiir_compat.h`) алиасы:
  ```cpp
  #if defined(__aarch64__) || defined(_M_ARM64)
  template<int N> using Upsampler2x = hiir::Upsampler2xNeon<N>;
  template<int N> using Downsampler2x = hiir::Downsampler2xNeon<N>;
  #elif defined(__SSE2__) || defined(_M_X64) || defined(_M_IX86)
  template<int N> using Upsampler2x = hiir::Upsampler2xSse<N>;
  template<int N> using Downsampler2x = hiir::Downsampler2xSse<N>;
  #else
  template<int N> using Upsampler2x = hiir::Upsampler2xFpu<N>;
  template<int N> using Downsampler2x = hiir::Downsampler2xFpu<N>;
  #endif
  ```
  (Если MSVC x64 выявит проблему `__m64` в `*Sse.hpp`, для MSVC использовать `SseOld`/`Fpu` только после прогона паритета/SNAR; на GCC/Clang x86_64 сохранить `Sse` — поведение v1.0.0 бит-в-бит.)
- `ScopedNoDenormals` (в `vespera_engine.h` или `simd_compat.h`): x86_64 — текущие MXCSR FTZ+DAZ; ARM64 — прочитать/сохранить `FPCR`, установить бит 24 `FZ` (`mrs %0, fpcr` / `orr` / `msr fpcr` inline asm GCC/Clang; сохранить/восстановить в RAII); fallback no-op. Проверить денорм-тест на macOS ARM64 (tail CPU ratio, `0` NaN).
- CMake-правки для 3 таргетов:
  1. **Linux GCC/Clang + Ninja**: сохранить строго `-O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2`; никаких `-march=native`/AVX; `vespera_cli`/`vespera_ui_snapshot` как сейчас; добавить `-pthread` при необходимости; `external/hiir` include path.
  2. **Windows MSVC** (`windows-latest`):
     - флаги: `if(MSVC)`: `/O2 /fp:precise /EHsc /bigobj` (x64 MSVC всегда SSE2; не задавать `/arch:AVX*`, `/arch:SSE2` на x64 не нужен); MinGW-флаги оставить только для `CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang"` и `NOT APPLE`; `CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>"` для static CRT если нужно для NSIS/portable; `target_compile_options` не передавать GCC-флаги MSVC.
     - `VST3_AUTO_MANIFEST TRUE` для native MSVC (генерирует `Contents/Resources/moduleinfo.json` через `moduleinfotool`), `FALSE` только для `CMAKE_CROSSCOMPILING` MinGW без Wine; `juce_add_plugin` в CI native Windows использует `VST3_AUTO_MANIFEST TRUE`.
     - `installer/vespera.rc`: подключать в `Vespera_VST3`/`Vespera_Standalone` для WIN32/MSVC (обновить `VERSIONINFO` до `1.1.0.0` в 7D, заменить JUCE `Vespera_rc_lib`); не входить в ветку `CMAKE_CROSSCOMPILING` strip (strip только MinGW).
     - NSIS на Windows: `choco install nsis` (или `makensis`), собрать `Setup.exe` из `installer/vespera_setup.nsi` с артефактами MSVC Release; если SignPath одобрен — отдельный job подписи, иначе unsigned + SHA-256.
     - `VST3_AUTO_MANIFEST` и NSIS-инсталлятор — проверить `moduleinfo.json` содержит `Vespera`/`Fedr`/`Vspa`/48 параметров; `dumpbin /exports` VST3 = `GetPluginFactory`, `InitDll`, `ExitDll` (3 экспорта), нет MinGW DLL.
  3. **macOS Universal (`arm64;x86_64`)** (`macos-latest`):
     - `-DCMAKE_OSX_ARCHITECTURES="arm64;x86_64" -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0`; использовать `-G Xcode` (или Ninja с per-arch flags); флаги на Apple: `-O3 -fno-math-errno -ffp-contract=fast` (без `-mfpmath=sse -msse2` для arm64; x86_64 slice получает SSE2 по умолчанию x86_64, проверить `lipo -archs`).
     - `FORMATS`: `if(APPLE) set(VESPERA_FORMATS AU VST3 Standalone) else() set(VESPERA_FORMATS VST3 Standalone) endif()`; `BUNDLE_ID "com.fedorov.vespera"`, `PLUGIN_MANUFACTURER_CODE Fedr`, `PLUGIN_CODE Vspa` (4-char уже есть).
     - `AU_MAIN_TYPE`: текущая конфигурация `NEEDS_MIDI_INPUT TRUE` + `IS_SYNTH FALSE` даёт JUCE `kAudioUnitType_MusicEffect` → компонент **`aumx`**, команда `auval -v aumx Vspa Fedr`. Если контракт требует именно `auval -v aufx Vspa Fedr`, явно задать `AU_MAIN_TYPE kAudioUnitType_Effect` в `juce_add_plugin` (тогда `aufx`) и добавить проверку MIDI CC в AU; выбрать один вариант до 7D, зафиксировать в `docs/SPEC.md` и CI. В RFC рекомендация: **сохранить `aumx` (MusicEffect) ради MIDI CC** и валидировать `auval -v aumx Vspa Fedr`, а в отчёте явно указать, что буквальная `aufx`-команда к текущему AU неприменима; если Архитектор настаивает на `aufx` — переключить `AU_MAIN_TYPE` и валидировать `aufx`.
     - `AU_COPY_DIR`/`VST3_COPY_DIR` в CI: копировать в `~/Library/Audio/Plug-Ins/Components` и `~/Library/Audio/Plug-Ins/VST3`, ad-hoc `codesign --force --deep --sign -`, затем `auval`.
     - `vespera_cli`/snapshot: CLI собирать на macOS; `vespera_ui_snapshot` включать только для Linux QA (или собирать без запуска), чтобы не тащить GUI-harness в Apple джоб.
     - Проверка `lipo -archs`: оба слайса `x86_64 arm64` для `Vespera.vst3/Contents/MacOS/Vespera`, `Vespera.component/Contents/MacOS/Vespera`, `Vespera.app/Contents/MacOS/Vespera`.

### 2.5 Стратегия CI-валидации (для 7D)

- **`pluginval` level 10** (Tracktion, pinned release): Linux `xvfb-run -a pluginval --strictness-level 10 --validate-in-process --timeout-ms 60000 <Vespera.vst3>`; Windows `pluginval.exe --strictness-level 10 --validate-in-process --timeout-ms 60000 <Vespera.vst3>`; macOS `pluginval --strictness-level 10 --validate-in-process --timeout-ms 60000 <Vespera.vst3>` (если headless Runner не даёт GUI — `--skip-gui-tests` только как fallback с фиксацией причины; AU отдельно `auval`). Проверяет `numSamples==0`, ragged blocks, bypass, state save/restore, параметры.
- **`vst3validator`**: в CI собрать из Steinberg VST3 SDK (pinned tag) `validator` (алиас `vst3validator`), запускать `validator -v <path-to-Vespera.vst3>` на Linux/Windows/macOS; отдельный gate — `moduleinfo.json` существует и валиден JSON5 (Windows/macOS native; MinGW-кросс допустимо отсутствие с явным флагом).
- **Apple `auval`**: после копирования `Vespera.component` в `~/Library/Audio/Plug-Ins/Components` и ad-hoc подписи: `auval -v <aumx|aufx> Vspa Fedr`; проверка component plist `AudioComponents` type/subtype/manufacturer (`aumx`/`aufx`, `Vspa`, `Fedr`), `lipo -archs`, `auval -a` видит компонент; `auval` должен дать PASS без warning о non-realtime/parameter tree.
- **GitHub Actions** (`.github/workflows/ci.yml`, создаётся в 7D):
  - `linux-gcc`: ubuntu-24.04, зависимости JUCE (ALSA/X11/freetype/fontconfig), bootstrap `external/JUCE 7.0.12`/`external/hiir v1.50`, Ninja Release, CLI-гейты + snapshot + `validate_iter_7.py`, `pluginval`, `vst3validator`.
  - `windows-msvc`: windows-latest, bootstrap, Visual Studio 2022 x64 Release (`VST3_AUTO_MANIFEST TRUE`), resource/export/lipo аналог (`dumpbin`), `pluginval`, `vst3validator`, `makensis` Setup, artifacts (VST3/Standalone/Setup.exe/SHA256SUMS), optional SignPath job (требует одобрения/секретов, не блокирует basic CI).
  - `macos-universal`: macos-latest, Xcode generator, `CMAKE_OSX_ARCHITECTURES="arm64;x86_64"`, `FORMATS AU VST3 Standalone`, bootstrap deps, build, `lipo`, copy+ad-hoc codesign, `auval`, `pluginval`, `vst3validator`, artifacts (AU/VST3/Standalone).
  - Кэш `external/` и build-кэшей; срок 7D — зелёный CI по всем 3 ОС, `pluginval lvl10 PASS`, `vst3validator PASS`, `auval PASS`, артефакты загружаются.

---

## 3. Фаза 7C — 7 точечных правок UI (без изменения раскладки)

Общий инвариант: окно `960×720`, `setConstrainer(nullptr)`, `setResizable(false,false)`, масштаб только `setSize`; `0` `beginTransparencyLayer`; `highResamplingQuality`; `0%` GUI CPU в покое (`idle_repaint_count == 0`, таймеры останавливаются); `assets/ <= 6.0 MiB` (текущие `3.2238 MiB`, запас `2.7762 MiB`); `utf8_source_audit == 0`; `JUCE_MODAL_LOOPS_PERMITTED` отсутствует в VST3/Standalone.

### 3.1 Кнопка копирования `A↔B` (справа от `B`)

Текущая геометрия (`assets/layout.json`):
- baked `A`: `[81,130,8,9]`; baked `B`: `[129,130,8,9]`; `ab_switch.socket_rect = [94,125,30,22]`, `ab_center=[108.5,135.5]`, `draw_size=42`; `IN` meter frame `[84,189,49,358]`; педаль alpha начинается на `x≈218.27, y≈115.15` (по `pedal_alpha_mask` bbox `273..1262` при `plate 1536`).
- Свободная зона справа от `B`: прямоугольник `x=139..218`, `y=115..185` однороден (по `console_plate.jpg`: mean RGB `~[60,60,58]`, std `~2.1`, без гравировки/линий); до педали и до `IN` meter (начинается `y=189`) безопасно.
- **Размещение:** иконка `18×18` canvas px, bbox `[142, 126.5, 18, 18]` (центр `(151,135.5)`, зазор `5 px` от `B` и `>= 8 px` до педали); кликабельная зона `[138,122,26,27]` (центр тот же, не перекрывает `B` `[129..137]` и `socket_rect`). Добавить в `layout.json` узел `top.ab_copy = {bbox, click_zone, center, asset:"assets/icon_copy.png"}` и загрузить в `UiLayout` (`UiRect abCopyBBox`, `abCopyClick`, `UiPoint abCopyCenter`).
- **Поведение:** клик по зоне → `copyActiveAbSlotToInactive()`: `cur = processor.activeAbSlot()`, `target = 1 - cur`; сохранить текущие значения в `cur` (`setAbSlotValues(cur, captureCurrentValues())`), скопировать их в `target` (`setAbSlotValues(target, abSlotValues(cur))`), активный слот **не переключать**, параметры/звук не менять, `presetDirty` не менять; `refreshUiState()`. Тултип динамический: `Copy A → B` при active=0, `Copy B → A` при active=1 (UTF-8 `→` через `juce::String::fromUTF8`). Краткая визуальная обратная связь: `copyFlash_` 0→1→0 за `180 ms` (honey `#E9B872`/champagne `#F2E3C2` обводка/подсветка иконки), таймер заводится только на время вспышки и останавливается при `0`; вне вспышки — статичная иконка `opacity 0.85`, hover — `1.0` + мягкий ореол (без 60 FPS в покое). `TopConsoleBar::mouseDown` обрабатывает `abCopyClick` до `onEmptyClick`; `mouseMove` обновляет тултип/`repaint` только при смене hover.
- **Иконка от Заказчика (`user/pedal/icon_copy.png`, до 7C):**
  - формат PNG RGBA 8-bit sRGB, прозрачный фон, **квадрат 64×64 px** (допустимо 96×96; не меньше 64, чтобы при 150% UI × 1.5 DPI = 27 px физических оставался запас 2.3×); глиф в safe-area `48×48` по центру (отступы 8 px), без текста/букв A/B, без встроенных теней, без рамки.
  - монохромный латунный глиф `#C5A265`/`#D8BF8A` с чистым альфа-каналом (два наложенных скруглённых листа/копии с небольшим смещением, толщина линии ~3–4 px при 64 px), alpha `>= 8` для антиалиасинга, центроид по центру.
  - в 7C `calibrate_ui_5a.py` (или `build_iter_6_media.py` → новый `build_iter_7_media.py`) читает `user/pedal/icon_copy.png` read-only, вписывает в `assets/icon_copy.png` 64×64 (premultiplied resize, обрезка прозрачных полей), `SpriteMipCache` грузит `BinaryData::icon_copy_png`, `icon("copy")`; fallback — процедурные два скруглённых прямоугольника, если файла нет (чтобы сборка не падала), но для релиза 7C иконка Заказчика обязательна и проверяется `validate_iter_7.py` (размер/альфа/центр).

### 3.2 Фирменные меню и `SavePresetOverlay`

Текущее состояние:
- `plugin_editor.cpp:513-530` — контекстное меню параметра (`MIDI Learn (CC)` / `Clear MIDI CC` / `Reset to Default`).
- `plugin_editor.cpp:552-577` — меню пресетов (категории через `addSectionHeader`, пункты `i+1`, checked current).
- `plugin_editor.cpp:582-639` — меню настроек (`UI Scale` submenu 85/100/115/130/150, `Tooltips`, `Reactive Artwork`, separator, `Reset to Init`).
- `advanced_drawer.cpp:680-695` — меню `SYS_MIDI_CHANNEL` (17 пунктов).
- `plugin_editor.cpp:79,641-646` — Save вызывает `saveCurrentAsUser()` сразу, без диалога; `PresetManager::saveUserPreset` (`preset_manager.cpp:250-286`) сохраняет `"<current> User"` в `AppData/Vespera/Presets`.
- `VesperaLookAndFeel` (`vespera_look_and_feel.cpp:16-54`) переопределяет только `drawTooltip`; popup-цвета/фон/шрифты/разделители не заданы, поэтому рисуется дефолтный JUCE LookAndFeel_V4.

План:
- **`VesperaLookAndFeel`**:
  - В конструкторе задать `PopupMenu::backgroundColourId = #181512`, `textColourId = #E8DCC8`, `headerTextColourId = #C5A265`, `highlightedBackgroundColourId = #E9B872` (или warm graphite `#2A241D` + янтарная полоса/подсветка), `highlightedTextColourId = #F4E9D2`, `highlightedBackgroundColourId` alpha ~0.18, `ColourIds::menuItemTextColourId`, `menuItemDimmedColourId = #7A6E5E`, `menuSeparatorColourId`.
  - Переопределить `drawPopupMenuBackground(g,w,h)` (и `WithOptions` при необходимости): матовый графит `#181512` (`0xFF181512`), скругление 8 px, внешняя тонкая латунная рамка `#C5A265` alpha `0.85` `1.2 px`, внутренняя `#8C6A3F` alpha `0.45` `0.8 px` reduced 4 px, лёгкий верхний внутренний sheen; без `beginTransparencyLayer`.
  - `drawPopupMenuItem`: фон/подсветка (hover warm amber `#E9B872` alpha 0.14–0.18 + левая 2 px янтарная риска), текст `VesperaSans/uiFont(12.5)`, секции/подменю/стрелки/галочки `#C5A265`; отключённые `#7A6E5E`; `drawPopupMenuSectionHeader`: `boldFont(10.5)`, uppercase tracking `0.08`, `#C5A265` alpha 0.9, линия-разделитель; `drawPopupMenuSeparator`: градиентная латунная линия alpha 0.35; `getPopupMenuFont()` → `uiFont(12.5f)`.
  - Все `PopupMenu::Options()` дополнить `.withParentComponent(this)` (или `withTargetComponent` + minimum width), чтобы меню было привязано к окну плагина, не создавало нативных диалогов; вызовы `showMenuAsync` остаются асинхронными (без modal loops).
  - Единый хелпер `VesperaLookAndFeel::configureMenu(juce::PopupMenu&)` / `makeMenuOptions`.
- **`SavePresetOverlay`** (новый встроенный компонент `src/ui/save_preset_overlay.h/.cpp` или в `vespera_console_ui.*`), по образцу `AboutOverlay`:
  - Полноэкранный scrim `black alpha 0.58`, карточка `[260,220,440,180]` (canvas), фон `#181512`, двойная латунная рамка `#C5A265` 1.5 px + `#8C6A3F` 0.8 px (reduced 6 px), заголовок `EBGaramond12` `SAVE PRESET`, подпись `UISans` `Preset name`, поле ввода — `juce::TextEditor` (или кастомный `TextEditor` subclass) в `[284,298,392,30]` с фоном `#0F0D0B`, рамкой `#8C6A3F`, каретом `#E9B872`, выделением `#E9B872` alpha 0.25, шрифтом `uiFont(13)`, максимальная длина 64, дефолт `presetManager_.current().name + " User"` (очистка по `sanitizeFileName`), кнопки `Cancel` / `Save` (`[430,352,104,28]` / `[546,352,104,28]`), hover/нажатие как в About; `Enter` = Save, `Esc` = Cancel, клик вне карточки = Cancel.
  - `Save` → `presetManager_.saveUserPreset(text)` (существующий API; добавить в `PresetManager` метод `suggestName()` и опционально защиту от пустого имени/перезаписи с confirm в том же оверлее), затем `refreshUiState()`, закрыть оверлей, `wakeTimer()`.
  - В редакторе `topBar_.onSave` открывает оверлей (не сохраняет сразу); поля `savePresetOverlay_`, `showSavePresetOverlay()/hide...`; `addAndMakeVisible`, `setVisible(false)`, `toFront(true)`, `grabKeyboardFocus()`; в `resized()` `setBounds(getLocalBounds())`; никаких `AlertWindow`/`FileChooser`/`JUCE_MODAL_LOOPS_PERMITTED`.
  - Приёмка: snapshot-снимки открытого SavePresetOverlay, меню пресетов/настроек/контекста/MIDI-канала; self-test: открытие/ввод/Отмена/Enter сохраняет файл в AppData и обновляет имя/индекс; `utf8_source_audit == 0`; `0` modal loops; `idle_repaint_count == 0`.

### 3.3 Запечённые направленные тени (свет сверху слева, ~135°)

Текущее: `PedalFaceplate::paint` (`vespera_console_ui.cpp:796-875`) только блитит `pedalComposite` (в `SpriteMipCache::prepareViewport` `sprite_mip_cache.cpp:224-280` заранее собирает `console crop + glow + plate` в RGB); тени корпуса нет. `PedalControls::paint` (`:828-840` 6 ручек, `:904-909` VOICING) рисует только спрайт `knobPedal` (вращается) и hover-диск; в `AdvancedControlCell::drawFloat` (`advanced_drawer.cpp:474-480`) есть только мягкая круглая контактная тень `black 0.58→0` под brass-кнопкой. В `SpriteMipCache` отдельного shadow-слоя/ассета нет.

Проект:
- Единая модель света: источник сверху-слева `135°` (направление тени `(+dx,+dy)` вправо-вниз, отношение `dx:dy ≈ 1:1.25`), два компонента:
  1. **Контактная ambient occlusion (мягкая, короткая):** для корпуса — узкая тёмная тень по контуру `alpha ~0.40`, blur `σ≈4–6 px` (в исходных 1536 px ~`10 px`), offset `(+1,+2)` canvas; для 7 крутилок — кольцевая/овальная AO под корпусом ручки `rx≈knob_r+1.5`, `ry≈knob_r+1.5`, `alpha~0.45`, blur `σ≈2.5 px`, center offset `(+0.8,+1.2)`.
  2. **Падающая тень на дерево/графит:** для корпуса педали — вытянутый силуэт alpha-маски педали, сдвинутый `(+dx,+dy) = (+10,+13)` canvas px (в 1536-plate: `(+19,+24.6)`), размытие `σ≈10 px` canvas (в plate `~19 px`), alpha `0.34`, цвет `#000000` (или холодный `#080604`), отсечение `y<=720`/края canvas; для ручек — овальная/силуэтная тень от `knob_pedal.png` (по alpha спрайта), сдвиг `(+3.0,+4.2)` canvas px, blur `σ≈2.0 px`, alpha `0.36`; тень **не вращается** вместе с ручкой (симметричный круг, но фиксированный offset).
- Запекание: предпочтительно **офлайн в `calibrate_ui_5a.py`** (детерминированно, `scipy.ndimage.gaussian_filter`/`distance_transform`, без изменения `user/`):
  - `assets/pedal_shadow.png` (RGBA `1536×1536`, 8-bit, белый/чёрный RGB + alpha; или готовая premultiplied `shadow+plate` на этапе `generate_pedal_assets`), из `pedal_alpha_mask.png` + Gaussian/offset; сохранить в `BinaryData`.
  - `assets/knob_pedal_shadow.png` (RGBA `256×256`) из alpha `knob_pedal.png` + offset/blur; либо универсальная функция `generate_directional_shadow(alpha, dx, dy, sigma_ao, sigma_cast, alpha_ao, alpha_cast)` в калибровочном скрипте (используется и для `knob_console_brass` при необходимости).
  - Проверить бюджет `assets/` (ожидаемо `+~0.15–0.30 MiB`, лимит `6.0 MiB`); обновить `docs/SPEC.md`/`validate_iter_7.py` (`assets <= 6 MiB`).
- Рендер:
  - В `SpriteMipCache` добавить `pedalShadow_`, `knobPedalShadow_`; в `prepareViewport` масштабировать их `highResamplingQuality` в физический 1:1 слой (или использовать отдельный `pedalComposite` с уже вклеенной тенью под plate — полностью соответствует 5-ступенчатому кроссфейду `v1..glow_v4`, т.к. тень статична и не зависит от stage; для ручек — отдельный `knobShadowMip`). `PedalFaceplate` блитит shadow на `console_plate` под активным `pedalComposite`; `PedalControls` перед каждой ручкой (6 шт. + VOICING) рисует `drawSpriteAlpha(knobShadowMip, dest с offset)`, затем вращает `knobPedal`; `BottomConsoleBar` — при желании `knobBrassShadow` для MIX/OUT (2 ручки) аналогично.
  - Никаких `beginTransparencyLayer`, фильтров/блуров в `paint()`, только 1–2 блита RGBA; HiDPI: отдельные физические mip-слои (как `knobPedalMip_`), 5-ступенчатый кроссфейд не затрагивается (shadow рисуется один раз, а не смешивается со stage); при `dpiScale`/resize `prepareViewport` пересобирает.
  - Обновить `pedalGlowDirtyRect`/`knobDirtyPx` с учётом вылета тени (расширить на `+dx+blur` ~`15 px`), чтобы dirty-rect не обрезал тень при анимации/наведении.
- Приёмка: числовой снимок без vision — проверить наличие тёмного ореола справа-снизу контура педали и под каждой из 7 ручек (`mean`/`alpha` профили по осям, градиент направленности `+dx>0, +dy>0`), отсутствие тени сверху-слева, `0` `beginTransparencyLayer`, `idle_repaint_count == 0`, идентичность 5 стадий/кроссфейда (разница вне тени `max_abs_diff == 0`), бюджет ассетов.

### 3.4 Плавная радиальная подсветка крутилок (убрать жёсткий ободок)

Причина подтверждена: в `PedalControls::paint` для hover/drag рисуется **сплошной** `g.fillEllipse(dest.expanded(4.0f))` с `honey.withAlpha(0.10f)` (`vespera_console_ui.cpp:828-833`), то же для `VOICING` (`:904-907`) и `BottomConsoleBar` MIX/OUT (`:1470-1476`, `dest.expanded(3.0f)`). Это не градиент и не клиппинг, а сплошной диск с резкой границей `alpha 0.10 → 0`; `knobDirtyPx` (`:690-700`) расширяет зону всего на `5 px`, поэтому будущий ореол нужно расширить.

Проект:
- Общий хелпер `drawSoftKnobHalo(Graphics&, Point<float> center, float spriteRadius, float intensity)` в `vespera_console_ui.cpp` (или общем `ui_effects.h`):
  - многоступенчатый радиальный градиент, аппроксимирующий гауссиан `A * exp(-(r / r0)^2)` с `r0 ≈ spriteRadius * 0.58`, внешний радиус `R_outer = spriteRadius + 13.0f` (для d=56: `R=41`? центры ручек `77 px` — выбрать `R_outer = spriteRadius + 11.0f = 39` и/или ограничить до `min(39, 0.49*spacing)`; для d=56 соседи 77 px, диаметр 78 px почти касание — взять `R_outer = spriteRadius + 10.0f = 38 px`, чтобы не перекрывать сосед; для MIX/OUT `spriteRadius=22`, `R=33`), и **строго `alpha=0.0`** на последнем стопе (и чуть раньше, запас 2 px внутри bounds).
  - 16 стопов (`addColour`) по `t = r/R_outer`: `alpha = A * exp(-k*t^2)` с `k≈3.2`, принудительно `alpha(1.0)=0`, `A=0.16` hover / `0.20` drag, цвет `layout_.honey` (`#E9B872`) с лёгким переходом к `champagne` в центре; заполнять **прямоугольник/квадрат** `bounds` (не `fillEllipse`), чтобы градиент не обрезался геометрией; центр совпадает с `k.center`, никаких жёстких краёв. Альтернатива без градиентных стопов — 2–3 концентрических `fillEllipse` с `alpha 0.04–0.05` и увеличивающимся радиусом до `R_outer`, но многостоповый градиент точнее.
  - Добавить `layout_.honey.withAlpha` fallback для `dragKnob_`/`hoverKnob_`; для `AdvancedControlCell::drawFloat` при hover/drag использовать тот же гало-проход (добавить `hover_`/`mouseEnter/mouseExit`, не заводить таймеров; repaint только по событию) поверх контактной тени, либо оставить контактную тень и добавить мягкий halo при `dragging_`/hover; обновить `cellCanvasRect`/dirty rect с учётом `R_outer` (сейчас `knobRadius+13` = 38 уже примерно покрывает, проверить `+R_outer+2`).
- Обновить dirty-rect: `PedalControls::knobDirtyPx` расширить с `d+10` до `d + 2*(10+2)` (или `radius = d/2 + 13`), `BottomConsoleBar::jackDirtyPx` аналогично; `hitTest` оставить по текущим радиусам (или слегка расширить, но не менять раскладку).
- Приёмка: числовой радиальный профиль яркости вокруг ручки при hover: монотонный спад, `delta` на границе `R_outer` равен `0` (нет скачка > 1 LSB), ширина/радиус не выходят за dirty rect; нет 60 FPS в покое; визуальный коллаж для Заказчика.

### 3.5 Чистая подсветка слова `ADVANCED`

Причина подтверждена: `BottomConsoleBar::paint` (`vespera_console_ui.cpp:1510-1523`) берёт `text_rect=[447,694,67,13]`, центр `(480.5,700.5)`, `rx=clamp(50,76,67*0.95+8)=71.65`, `ry=18.5`, и рисует `fillEllipse(c.x-rx,c.y-ry,2rx,2ry)` с **круговым** radial `ColourGradient` (радиус `rx=71.65`). Вдоль вертикальной кромки эллипса (`|dy|=18.5`) нормализованное расстояние `18.5/71.65≈0.26`, где alpha ещё `~0.14–0.16` (между stop `0.22` и `0.55` → `0.07`), поэтому заливка обрывается по дуге эллипса — видимый «кривой полукруг». Это не клиппинг окна `y=720` (эллипс `682..719`), а несоответствие круглого градиента плоскому эллипсу + геометрическая фигура.

Проект:
- Убрать геометрический эллипс. Сделать ассет-маску слова `ADVANCED` из `user/pedal/console_plate_clean.jpeg` (read-only) в `calibrate_ui_5a.py`: вырезать область вокруг `text_rect` с запасом (например canvas `[423,680,116,40]`, 2×/native для HiDPI), выделить глифы через high-pass/luminance (как `voicing_labels_highlight`), сформировать:
  - `advanced_word_glow.png` (RGBA, например `232×80` @2x): мягкое многорадиусное свечение `gaussian_filter(glyph, σ=1.5)+0.5*gaussian_filter(glyph, σ=4.0)+0.25*gaussian_filter(glyph, σ=7.0)`, цвет `honey #E9B872`/`champagne #F2E3C2`, alpha нормирован до 0 на границах прямоугольника (padding ≥ 12 px); 
  - `advanced_word_mask.png` (RGBA/L): сами глифы для лёгкого осветления `#F4DFB4` / `#FCE7B8` поверх/аддитивно.
  В `SpriteMipCache` загрузить оба (или один атлас), в `UiLayout` добавить `advancedGlowRect`/affine offset от `text_rect` (или canvas rect). В `BottomConsoleBar::paint` при `advancedHover_ || advancedPressed_` блитить glow под/над запечённым словом с `alpha = (pressed?0.55:0.42)` и mask с `alpha = (pressed?0.55:0.38)` (с `drawSpriteAlpha`, `highResamplingQuality`), полностью без `fillEllipse`/`fillRect`-фигур. Если маски нет — fallback: анизотропный градиент через `Graphics::addTransform(translation(c); scale(rx,ry))` и `ColourGradient` с радиусом `1.0`, 8 стопов до `alpha=0` (но основной путь — маска).
- Dirty-rect: расширить зону до `advancedGlowRect` (с запасом padding), `hitTest`/tooltip прежние; цвет букв — лёгкое осветление маской при hover, без перерисовки шрифта (сохраняем оригинальную запечённую типографику).
- Приёмка: числовой профиль `alpha` по границам glow-прямоугольника = 0 (нет обрыва), нет жёсткой границы/полукруга, центр слова ярче фона, `0` `beginTransparencyLayer`, `utf8_source_audit 0`, бюджет ассетов, snapshot hover/pressed.

### 3.6 Яркие/контрастные тики `ADVANCED` с мягким bloom

Текущий код (`advanced_drawer.cpp:482-505`): 27 рисок `i=0..26`, `frac=i/26`, `lit = frac <= norm + 0.02`, `cardinal = {0,13,26}`, `major = i%3==0`; `inner/outer` `kArcInner=29`, `kArcOuter=33` (±1.5/0.5); цвета `lit`: honey alpha `0.96/0.88/0.68`, `unlit`: brassDark alpha `0.82/0.66/0.48`; ширины `cardinal 1.6 / major 1.15 / minor 0.8`; в конце указатель текущего значения `honey 0.92` width `1.8`.

Проект (палитра + двойной проход):
- Ввести константы в `advanced_drawer.cpp`: `kTickLitCore #FCE7B8` (золотисто-слоновая), `kTickLitWarm #F4D28A`, `kTickBloom #E9B872`; `kTickUnlit #6B5638` (или `brassDark` с меньшей alpha).
- Для **пройденных** рисок (`lit`) два прохода:
  1. bloom: `g.setColour(kTickBloom.withAlpha(cardinal ? 0.34f : (major ? 0.28f : 0.22f)))`, ширина `cardinal 4.0f / major 3.1f / minor 2.4f`, та же геометрия (можно чуть укоротить на 0.3 px);
  2. core: `g.setColour((cardinal?kTickLitCore:kTickLitWarm).withAlpha(cardinal?1.0f:(major?0.95f:0.88f)))`, ширина `cardinal 2.0f / major 1.5f / minor 1.1f`.
- Непройденные: `kTickUnlit` alpha `0.60/0.50/0.38` (или `brassDark` `0.62/0.52/0.40`), ширины `1.35/1.0/0.75`, без bloom — контраст пройдено/не пройдено растёт за счёт яркости core + цветового сдвига + bloom.
- Указатель значения: bloom `kTickBloom` alpha `0.30`, ширина `4.6f`; core `kTickLitCore` alpha `1.0`, ширина `2.1f`; длина от `kArcInner-1.0` до `kArcOuter+2.0`.
- Dirty rect: `cellCanvasRect` уже `knobRadius+13=38` при `arcOuter+bloom/2≈35`, проверить `+2 px`; никаких таймеров/аллокаций.
- Приёмка: численный snapshot-тест на `norm=0.0/0.5/1.0`: luma контраст `lit_core - unlit > 70` (0..255), bloom виден как сияние `alpha<=0.35` шириной ~2× core, нет увеличения `dirty_rect_ratio > 0.045` (сейчас `0.02383`), rendering cost в `--perf-bench` не выше `+0.15 ms` на кадр.

### 3.7 Плавный fade-in/out подсветки шеврона `── ∨ ──`

Текущее: `collapseHover_` bool (`advanced_drawer.h:263`), `mouseMove/mouseExit` (`advanced_drawer.cpp:1999-2022`) мгновенно меняют bool и репаинтят `chevronGlowDirtyRect` `[320,678,320,42]`; `drawCollapseButton` (`:1840-1927`) рисует hover-слои только при bool, idle — без; `AdvancedDrawer` наследует `juce::Timer` (`advanced_drawer.h:223`) и использует его только для slide (`timerCallback` → `advanceAnimation`, `:1528-1565`); в покое таймер остановлен.

Проект:
- Заменить визуальный bool на `float chevronHoverAlpha_ = 0.0f;` и цель `bool chevronHoverTarget_ = false;` (сохранить `collapseHover_` как цель/для существующих `isCollapseHoverForTest()` или обновить тест на alpha/target).
- В `mouseMove/mouseExit` вызывать `setChevronHover(bool)`:
  - если `target != chevronHoverTarget_` → `chevronHoverTarget_=target`; если таймер не запущен — `lastTickMs_ = now; startTimerHz(60);`; если `target==false` и alpha уже 0 — ничего.
- В `timerCallback` обрабатывать и slide, и chevron: `dt = clamp((now-lastTickMs_)/1000, 0.001, 0.05)`; `advanceAnimation(dt)` (если `animating_`), затем `advanceChevronHover(dt)`:
  - длительность `kChevronFadeMs = 160 ms` (диапазон 140–180); `step = dt / 0.16`; `alpha += (target ? +step : -step)` с clamp `0..1`; визуальная кривая `eased = alpha*alpha*(3-2*alpha)` (smoothstep) или экспоненциальная `alpha += (target-alpha)*(1-exp(-dt/0.045))` с snap `|target-alpha|<0.001`; выбрать smoothstep по времени для предсказуемых 160 мс.
  - `if (eased/alpha changed)` → `repaint(canvasToPx(chevronGlowDirtyRectForTest()))` (только `x=320..640, y=678..720`, не весь экран); при достижении `alpha==target` (`0` или `1`) остановить таймер **только если `!animating_`** и `!chevronAnimating_`; `chevronHoverAlpha_=target`; таймер гарантированно останавливается.
- В `drawCollapseButton` все hover-цвета/альфы/ширины интерполировать по `e = smoothstep(chevronHoverAlpha_)`: trail/halo alpha `0.24/0.20 * e`, hairlines длина/альфа от idle `(420..462/498..540, 0.62)` к hover `(±125, 0.78)` (или плавный переход по `e`, при `e==0` рендер **байт-в-байт** совпадает с v1.0.0 idle), bloom/ширина шеврона `1.6→1.65` + bloom alpha `0.20*e`, цвет `brass→#FAE6BA`; hit-test/tooltip по-прежнему по `collapseHitRectForTest()`, `getTooltip` при `chevronHoverTarget_` (или `alpha>0.5`).
- При `open/close(instant)`/`closeInstantForTest` при закрытии сбрасывать `chevronHoverAlpha_=0`, `chevronHoverTarget_=false`; при slide-таймере комбинировать оба (если slide закончился, но chevron ещё анимируется — таймер не останавливать).
- Инвариант `0%` GUI CPU: `auditIdleStopsTimerForTest` и новый тест `chevron_fade_idle_stop`: навести/увести курсор, прогнать 60 тиков — через ~160 мс `AdvancedDrawer` timer stopped, `idle_repaint_count == 0`, `paint`/dirty только в ограниченном rect; idle snapshot `max_abs_diff == 0` против v1.0.0.
- Приёмка: численный тест времени (`t90`/время до `alpha=1` 150–190 мс), монотонность alpha, отсутствие переполнения dirty-rect, `0` idle repaint.

---

## 4. Фаза 7D — CI (GitHub Actions) и релизные гейты

1. **`.github/workflows/ci.yml`**: 3 обязательных job (`linux-gcc`, `windows-msvc`, `macos-universal`), `workflow_dispatch`, `push`/`pull_request`; шаги: checkout, bootstrap `external/JUCE 7.0.12` + `external/hiir v1.50` (`bootstrap_deps.sh` с pin), configure/build, unit/CLI QA, plugin validation, пакетирование/артефакты.
2. **Linux gate**: `vespera_cli` все существующие режимы + новые `--wcet-bench`, `--ragged-block-test`, `--offline-hibernation-test`, `--hibernation-memory-test`, `--aether-zip-test`; `vespera_ui_snapshot` suite + `--perf-bench` + idle audit; `validate_iter_7.py`; `pluginval` lvl 10 под `xvfb-run`; `vst3validator` из VST3 SDK.
3. **Windows MSVC gate**: CMake Visual Studio 17 2022 x64; `moduleinfo.json` presence/JSON5 fields; `dumpbin /exports` 3 экспорта (VST3), нет MinGW DLL; `pluginval` lvl 10; `vst3validator`; NSIS `Setup.exe` + `SHA256SUMS`; квоты/шаги без Wine; опционально SignPath Foundation (при наличии секретов/одобрения — подпись Setup.exe; до одобрения unsigned с хешами).
4. **macOS Universal gate**: Xcode generator, `CMAKE_OSX_ARCHITECTURES="arm64;x86_64"`, `FORMATS AU VST3 Standalone`; `lipo -archs` на всех трёх бинарях = `x86_64 arm64`; `auval -v aumx Vspa Fedr` (или `aufx` при выборе `AU_MAIN_TYPE kAudioUnitType_Effect`, см. §2.4) PASS; `pluginval` lvl 10 (с fallback `--skip-gui-tests` только если Runner не имеет WindowServer, с явным отчётом); `vst3validator` PASS; ad-hoc `codesign --force --deep --sign -` перед auval; артефакты `.component`, `.vst3`, `.app`.
5. **Документация релиза 7D**: `project(Vespera VERSION 1.1.0)`, `installer/vespera.rc` VERSIONINFO `1.1.0.0`, `installer/vespera_setup.nsi` версии/пути, `README.md`/`DEPLOY.md`/`RELEASE_NOTES_v1.1.0.md`; `validate_iter_7.py`; обновить `docs/SPEC.md`, `CHANGELOG.md [Unreleased]`/`[1.1.0]`, `TODO.md` (убрать выполненные пункты).

---

## 5. Критерии приёмки фаз (сводно)

- **7B**: все инварианты 1–11 сохранены/усилены; `pluginval lvl 10 PASS` в Linux/Windows/macOS; `vst3validator PASS`; `getTailLengthSeconds` тесты; offline hibernation `0` sleep; selected bus layouts; ragged blocks `1/7/13/197`; MIDI CC offline/direct + gestures timer; `knob_sweep RTF < 0.015`, `max|H_loop| <= 0.9997`, CFWR diff-tone `>= 12 dB`, WCET `p99.9/max` для 32/64; `0` alloc/NaN; Linux GCC + MSVC + macOS arm64/x86_64 сборки.
- **7C**: 7 пунктов реализованы и подтверждены числовыми snapshot-тестами; `idle_repaint_count == 0`, таймеры остановлены; `0` `beginTransparencyLayer`, `JUCE_MODAL_LOOPS_PERMITTED` только snapshot target; `utf8_source_audit == 0`; `assets <= 6.0 MiB`; иконка `icon_copy` принята от Заказчика или проверен fallback (для релиза — принята); `validate_iter_7.py` PASS.
- **7D**: зелёный CI на 3 платформах, артефакты приложены, `auval` PASS, `pluginval lvl10 PASS`, `vst3validator PASS`, `moduleinfo.json` на нативных сборках, Windows `Setup.exe`/Portable, macOS Universal `lipo` PASS, тег/релиз создаются только по прямой команде Заказчика.

---

## 6. Порядок работ

1. `7B` (DSP/DAW/portability/CMake) — сначала Linux тесты и parity, затем MSVC/macOS сборка; без изменения UI.
2. `7C` (UI polish) — после приёмки `icon_copy.png` и масок `ADVANCED`; snapshot-тесты и `validate_iter_7.py`.
3. `7D` (CI + release packaging) — workflow, `validate_iter_7.py`, NSIS/MSVC, AU/VST3, релизные документы; `git push`/теги/gh release — только по прямой команде Заказчика.
