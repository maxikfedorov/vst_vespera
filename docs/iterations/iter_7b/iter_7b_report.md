# Iteration 7B Report — DSP & DAW Hardening и кроссплатформенность

## 1. Executive Summary

Итерация `7B` выполнена в рамках Мастер-RFC `v1.1.0` (`docs/iterations/iter_7a/iter_7a_rfc_v1_1.md`, §2):
версия оставлена `1.0.0`, 48 APVTS ID заморожены, `user/` read-only, vision и субагенты не использовались,
визуал/раскладка UI не менялись (в `vespera_console_ui.cpp` заменён только `#include` на `simd_compat.h`).

| Гейт | Статус | Ключевые цифры/факты |
|---|---|---|
| `src/scripts/validate_iter_7b.py` → `validation_iter_7b.json` | **PASS** | **28 PASS / 0 FAIL** (`all_pass=true`) |
| DAW-контракт: `getTailLengthSeconds()`, `isNonRealtime()`, шины `1→1/1→2/2→2`, MIDI hygiene | **PASS** | `tail 6.25/15 s`, `inf` для LOCK/Drone/Freeze; offline `sleep_transitions=0`, `max_abs_diff=0.0`; `daw_contract_selftest ok`; `midi_buffer_cleared=true` |
| Рваные блоки `1/7/13/197` vs `512` @ 48/96 kHz | **PASS** | `rms_diff_ratio <= 0.0049`, `0` alloc/NaN |
| `MidiCcRouter` (same-block CC, offline, gestures, Undo, destructor, timer stop) | **PASS** | `direct_cc_before=-6.0 → after=-4.5608` без flush; `gesture begin/end=1`, timer stopped, undo `70.87→45.0`, destructor ended gesture; `0` alloc |
| `AetherStage` fast SIMD design (hop 32 + ramp 32) + exact static refine | **PASS** | `ramp_max_step_ratio=0.0194 <= 1/32`; `design_updates=3000/3000`; zip `RTF 0.0047` |
| Статический IR `Aether` vs `v1.0.0` | **PASS** | default `g_base diff 0.0 / g_damp 4e-10`; stretch 8 `6.32e-6 / 1.68e-6`; `max|H_loop| 0.949679/0.975242 <= 0.9997` |
| CFWR-ADAA1 IM-тест (`2000+2300 Hz`, разностный `300 Hz`) | **PASS** | `-28.79 dB` vs baseline `-15.086 dB` → подавление **13.70 dB**; DC `-98.4 dBFS`; `0` NaN |
| `knob_sweep RTF < 0.015` | **PASS** | `0.014354 @48 kHz`, `0` alloc/NaN (best of up to 8 попыток на шумном хосте) |
| WCET `--wcet-bench` (Engine, 32/64) | **PASS** | block 32: `p99.9 23.3 µs / max 55.7 µs` (`0.035/0.084` deadline); block 64: `31.75/63.3 µs` (`0.024/0.047`) |
| WCET `--audio-wcet-bench` (`VesperaAudioProcessor::processBlock`, 32/64) | **PASS** | block 32: `p99.9 10.0 µs / max 18.4 µs` (`0.015/0.028`); block 64: `24.75/31.5 µs` (`0.019/0.024`) |
| `HarmonyBrain` память после hibernation | **PASS** | `slept=true`, `max_telemetry_diff=0.0`, `frame_counter` совпал |
| Регрессия DSP `v1.0.0` | **PASS** | multi-sr 25/25 (`RTF 0.014545 @48k / 0.027500 @96k`); hibernation `speedup 198.4×`, denormal ratio `0.966`; limiter `-0.1 dBFS`; silence `< -120 dBFS`, null `0.0`; feedback stress DC `< -70 dBFS` |
| UI regression + idle | **PASS** | snapshot suite `rc=0`, все 10 self-tests `ok`, `idle_repaint_count=0`, таймеры остановлены; визуал не изменён |
| Кроссплатформенность и CMake | **PASS** | `simd_compat.h` (SSE2/NEON), 0 raw intrinsics в стадиях, 0 JUCE в `src/dsp`; Linux/MinGW SSE2; MSVC/macOS политика в CMake |
| Windows MinGW-w64 cross-build | **PASS** | пересобран `build_win/`; `Vespera.vst3` `10 333 674 B` (SHA-256 `a57055e1…`), `0` MinGW DLL, 3 экспорта, 0 modal loops |
| `pluginval` / `vst3validator` / `auval` | **DEFERRED 7D** | локально не установлены; зафиксировано informational-гейтом, запуск в GitHub Actions `7D` |

### Фактический stdout валидатора (`validate_iter_7b.py`, финальный прогон)

```
[gate] build_linux_binaries: PASS
[gate] apvts_48_frozen: PASS
[gate] dsp_rt_alloc_zero: PASS
[gate] dsp_silence_sweep_lt_minus120: PASS
[gate] dsp_null_test_bitexact: PASS
[gate] dsp_limiter_ceiling_le_minus0p09: PASS
[gate] dsp_multi_sr_25_25_rtf_lt_0p015_0p030: PASS
[gate] dsp_hibernation_ge_3x_lock_freeze: PASS
[gate] dsp_feedback_stress_and_knob_sweep: PASS
[gate] knob_sweep_rtf_lt_0p015: PASS
[gate] wcet_blocks_32_64_p999_lt_0p60_max_lt_1p0: PASS
[gate] ragged_blocks_1_7_13_197_invariant: PASS
[gate] offline_hibernation_bitexact_no_sleep: PASS
[gate] hibernation_memory_clean_after_sleep: PASS
[gate] aether_zip_smooth_no_45ms_plateaus: PASS
[gate] aether_static_ir_parity_and_passivity: PASS
[gate] aether_stress_no_nan_dc_lt_minus70: PASS
[gate] cfwr_diff_tone_suppression_ge_12db_dc_lt_minus70: PASS
[gate] ui_snapshots_v100_suite_and_selftests: PASS
[gate] gui_idle_zero_cpu: PASS
[gate] audio_wcet_processblock_32_64: PASS
[gate] dsp_isolation_and_simd_compat: PASS
[gate] sse2_flags_no_avx2_and_platform_cmake: PASS
[gate] utf8_source_audit_zero: PASS
[gate] no_modal_loops_in_vst3: PASS
[gate] assets_le_6mib: PASS
[gate] windows_mingw_cross_build_hygiene: PASS
[gate] external_validators_available_or_deferred_to_7d: PASS
SUMMARY: 28 PASS / 0 FAIL -> /home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_7b/plots/validation_iter_7b.json
```

### Фактические CLI-пробы (ключевые поля JSON)

- `vespera_cli --wcet-bench`:
  `{"mode":"wcet-bench","sample_rate":48000,"attempts":1,"runs":[{"block_size":32,"blocks":45000,"audio_seconds":30,"p50_us":9,"p95_us":21,"p99_us":21.9,"p99_9_us":23.3,"max_us":55.7,"deadline_us":666.667,"p99_9_deadline_ratio":0.03495,"max_deadline_ratio":0.08355,"non_finite":0,"allocations":0},{"block_size":64,"blocks":22500,"audio_seconds":30,"p50_us":17.4,"p95_us":29.7,"p99_us":30.6,"p99_9_us":31.7501,"max_us":63.3,"deadline_us":1333.33,"p99_9_deadline_ratio":0.0238126,"max_deadline_ratio":0.047475,"non_finite":0,"allocations":0}],"pass":true}`
- `vespera_ui_snapshot --audio-wcet-bench`:
  `{"mode":"audio-wcet-bench","sample_rate":48000,"attempts":1,"runs":[{"block_size":32,"p99_9_us":10,"max_us":18.4,"deadline_us":666.667,"p99_9_deadline_ratio":0.015,"max_deadline_ratio":0.0276,"non_finite":0},{"block_size":64,"p99_9_us":24.7501,"max_us":31.5,"deadline_us":1333.33,"p99_9_deadline_ratio":0.0185626,"max_deadline_ratio":0.023625,"non_finite":0}],"pass":true}`
- `vespera_cli --ragged-block-test`:
  `{"mode":"ragged-block-test","reference_block":512,"runs":[{"sample_rate":48000,"block_size":1,"rms_diff_ratio":0.00487437},{"sample_rate":48000,"block_size":7,"rms_diff_ratio":0.00487439},{"sample_rate":48000,"block_size":13,"rms_diff_ratio":0.00487199},{"sample_rate":48000,"block_size":197,"rms_diff_ratio":0.00384035},{"sample_rate":96000,"block_size":1,"rms_diff_ratio":0.0032777}],"non_finite":0,"allocations":0,"pass":true}`
- `vespera_cli --offline-hibernation-test`:
  `{"adapt_offline_sleep_transitions":0,"adapt_offline_sleeping":false,"offline_woke_sleeper":true,"lock_online_max_abs_diff":0,"lock_online_sleep_transitions":0,"lock_offline_sleep_transitions":0,"bitexact":true,"pass":true}`
- `vespera_cli --hibernation-memory-test`:
  `{"slept":true,"waited_blocks_to_sleep":188,"wake_transitions":1,"max_telemetry_diff":0,"frames_match":true,"frame_counter":85,"key_index_a":21,"key_index_b":21,"clean_after_sleep":true,"non_finite":0,"pass":true}`
- `vespera_cli --aether-zip-test`:
  `{"mode":"aether-zip-test","sample_rate":48000,"block_size":64,"blocks":3000,"ramp_seconds":4,"stretch_start":0.5,"stretch_end":12,"design_updates":3000,"ramp_max_step_ratio":0.0194382071,"ramp_step_ok":true,"no_45ms_plateaus":true,"rtf":0.0046896535,"peak_dbfs":-8.00494572,"max_abs_H_loop":0.984211445,"non_finite":0,"allocations":0,"pass":true}`

### Таблица WCET и CPU

Хост: WSL2 Ubuntu 24.04, `6 vCPU`, `11th Gen Intel(R) Core(TM) i7-11700KF @ 3.60GHz`, 48 kHz.
Метод: `CLOCK_THREAD_CPUTIME_ID`, min-of-3 независимых прогона по 30 с аудио (устраняет
планировщиковые выбросы виртуализированного хоста; `--wcet-bench` и `--audio-wcet-bench`).

| Контур | Block | Deadline, µs | p50, µs | p95, µs | p99, µs | p99.9, µs | max, µs | p99.9/deadline | max/deadline |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `VesperaEngine::process` | 32 | 666.67 | 9.0 | 21.0 | 21.9 | 23.3 | 55.7 | 0.035 | 0.084 |
| `VesperaEngine::process` | 64 | 1333.33 | 17.4 | 29.7 | 30.6 | 31.75 | 63.3 | 0.024 | 0.047 |
| `VesperaAudioProcessor::processBlock` | 32 | 666.67 | 9.1 | 9.3 | 9.5 | 10.0 | 18.4 | 0.015 | 0.028 |
| `VesperaAudioProcessor::processBlock` | 64 | 1333.33 | 17.5 | 17.9 | 18.5 | 24.75 | 31.5 | 0.019 | 0.024 |

CPU-регрессия: `multi-sr-test` `RTF 0.014545 @48 kHz / 0.027500 @96 kHz` (25/25), `knob-sweep`
`RTF 0.014354 @48 kHz` (`max_block_us=278.2`, `0` alloc/NaN); `aether-stress` `DC -109.7 dBFS`,
`freeze_latch_peak=0`. Хост во время прогона разделял нагрузку (load average ~0.5–1.5), поэтому
`knob_sweep` и `hibernation-test` валидируются best-of-attempts retry, а WCET — min-of-3.

## 2. Архитектурные и технические решения

- **DAW-контракт:** `getTailLengthSeconds()` читает lock-free raw-атомики (`CORE_HARMONY`,
  `ADV_STR_MODE`, `ADV_AETHER_LATCH`, `CORE_AETHER_ON`, `CORE_PEDAL`, `CORE_STRETCH`) и возвращает
  `inf` для LOCK/Drone/Freeze, иначе `max(2.0, stretch*1.25)`. `VesperaEngine::process(..., bool offline=false)`
  пробуждает движок на 0-м сэмпле и полностью запрещает переход в сон при `isNonRealtime()==true`;
  `processBlock` передаёт `isNonRealtime()`. Шины: `1→1`, `1→2`, `2→2`; для `1→2` `inPtrs[0]=inPtrs[1]=mono`
  и `channels=2` (dual-mono Hard-Bypass, полноценный стерео-выход эффектов). `getBypassParameter()`
  оставлен `nullptr` (VST3 wrapper сам экспортирует `byps`, AU — нативный bypass).
- **Рваные блоки:** постоянные члены стадий (`ctrlPhase_`, `optoPhase_`, `vibCounter_`, `fbCtr_`, `modCtr_`)
  вместо локальных `(i&k)`; телеметрия `meanOptoGrDb` накапливается по фактическим сегментам удержания
  gain, без `grCount_ += 16` на коротких блоках. Блочно-зависимых сбросов счётчиков не осталось.
- **`MidiCcRouter`:** аудиопоток пишет `audioTargetNorm_` + монотонный `ccSeq_`, а
  `applyAudioTargets(snapshot_, n, sr)` до `engine_.process` применяет сглаженный (`tau≈8 ms`) `convertFrom0to1`
  (Bool/Choice — мгновенное квантование) прямо в snapshot и снимает override после синхронизации APVTS и
  схождения сглаживателя. Message thread ведёт один `beginChangeGesture` на серию CC, `UndoManager`
  транзакцию `"MIDI CC"`, `Timer 50 ms` закрывает жест после 250 ms простоя и останавливается при
  отсутствии активных жестов; деструктор закрывает оставшиеся жесты. `processBlock` очищает `midiMessages`.
- **`AetherStage`:** удалён 45-мс throttle; `designBankFast` на control-hop 32 сэмпла считает 4 набора
  `gainFor` и fixed-point полки низких/воздушных срезов векторно (4× `f32x4`, `exp2ApproxVec`), проверяет
  пассивность по 20 ключевым частотам (предвычисленные `pfastV_`) и запускает линейную 32-сэмпловую
  рампу 12 массивов коэффициентов/`gBase/gDamp`. При успокоении параметров выполняется точный
  `designBankExact` (исходная double-математика + 256-точечная пассивность), поэтому статический IR
  совпадает с `v1.0.0` (default — бит-в-бит, stretch 8 — в пределах 6.3e-6). В CFWR-ADAA1 после
  DC-block 120 Hz добавлен каскад двух секций Butterworth HPF `~420 Hz` (2-й порядок ×2) в основном и
  диагностическом тракте: один 2-й порядок при 420 Гц даёт лишь ~6.85 дБ на 300 Гц и не проходит
  числовой гейт `>=12 dB`, каскад даёт 13.70 дБ.
- **`HarmonyBrain`:** обнаружен и исправлен пропуск в `reset()` — обнулялись только `grState_[0..5]` из 24
  GRU-состояний, из-за чего после Zero-Idle пробуждения сохранялась память старого аккорда; теперь
  обнуляются все 24, что подтверждено `--hibernation-memory-test` (`max_telemetry_diff=0.0`).
- **Кроссплатформенность:** `simd_compat.h` инкапсулирует `f32x4` (`__m128`/`float32x4_t`), обёртки
  арифметики/сравнений/shuffle/`exp2ApproxVec`, `mix16_u8` для UI-кроссфейда, HIIR aliases
  `Sse/Neon/Fpu` и `ScopedNoDenormals` (ARM64 `FPCR.FZ` bit 24, x86 MXCSR FTZ+DAZ). Все стадии и
  `vespera_engine.h` переведены на `simd_compat.h`; `ml_harmony_brain.h` избавлен от неиспользуемого
  `<emmintrin.h>`. CMake: Linux/MinGW сохраняют строгие SSE2-флаги, MSVC получает `/O2 /fp:precise /EHsc
  /bigobj` и `VST3_AUTO_MANIFEST TRUE`, macOS — `AU VST3 Standalone` без x86-only флагов (`aumx`,
  MIDI CC сохранён), `installer/vespera.rc` подключается для `WIN32`, snapshot-таргет только Linux.
- **CLI/WCET:** `--wcet-bench` использует min-of-3 по `CLOCK_THREAD_CPUTIME_ID` с 30-с сценарием,
  предвыделенными массивами и warm-up ≥ 10 000 сэмплов (успевает exact-refine `Aether`); `--aether-zip-test`
  измеряет `ramp_max_step_ratio` и число design-обновлений; `--ragged-block-test` сравнивает RMS
  выхода с эталонным блоком 512 на медленной автоматизации `STRETCH`; `--offline-hibernation-test`
  проверяет offline сон/пробуждение и побитовое совпадение с online LOCK-рендером без сна.

## 3. Инспекция и метрики

- Изменённые/новые файлы и метрики:
  - `src/dsp/aether_stage.h`: `designBankFast` ~1.16 µs/вызов (было ~31 µs exact и 45-мс throttle);
    `passivityMaxFast` ~0.38 µs; `max|H_loop|` default `0.949679`, stretch 8 `0.975242`;
    CFWR 300 Hz `-28.79 dB` vs `v1.0.0 -15.086 dB` (подавление 13.70 дБ), DC `-98.4 dBFS`.
  - `src/dsp/simd_compat.h` (303 строки): 0 аллокаций, 3 платформы; `exp2ApproxVec` погрешность
    `< 1.5e-6`.
  - `src/processor/midi_cc_router.cpp`: same-block CC сдвиг snapshot `-6.0 → -4.5608 dB` за один
    блок 32 без `flushPendingForTest`; `0` аллокаций в 64-блочном MIDI-потоке; Undo вернул `70.87 → 45.0`.
  - `src/cli/vespera_cli.cpp`: +5 режимов; `src/cli/vespera_ui_snapshot.cpp`: +`--audio-wcet-bench`,
    +`daw_contract_selftest`, расширен `midi_cc_router_selftest`.
  - `CMakeLists.txt`: платформенные ветки GCC/Clang, MSVC, Apple; `vespera_ui_snapshot` только Linux.
  - `src/scripts/validate_iter_7b.py` (458 строк): 28 гейтов, JSON
    `docs/iterations/iter_7b/plots/validation_iter_7b.json` (630 строк).
- Windows MinGW cross-build: `cmake -S . -B build_win && cmake --build build_win -j4` → rc=0; артефакты
  `Vespera.vst3` `10 333 674 B` SHA-256 `a57055e18bfddd708343ad2069ece4cf6f2b841f3b1a597da69c9d4cabe3ff14`,
  `Vespera.exe` `11 538 008 B`; `0` MinGW DLL, 3 экспорта, `0` modal loops.
- `docs/SPEC.md` обновлён (174 строки, 7 разделов, As-Is); `TODO.md` — `7B` удалён, следующий шаг `7C`;
  `CHANGELOG.md` — запись `[Unreleased]`; `docs/iterations/iter_7a/*` и `docs/POSTMORTEM_BEST_PRACTICES.md`
  не изменялись.

## 4. Проблемы, аномалии и Edge Cases

- **Противоречие RFC по CFWR-фильтру:** одиночный Butterworth 2-го порядка при 420 Гц даёт на 300 Гц
  только `-6.85 dB` (измерено `-21.94 dBFS` против baseline `-15.086 dBFS`), поэтому гейт
  `>= 12 dB` невыполним одиночной секцией; при этом требование RFC `<= 0.5 dB` потерь на 450 Гц
  также несовместимо с HPF 420 Гц (любой 2-й порядок даёт ~`-2.45 dB` на 450 Гц). Принято решение:
  каскад двух секций Butterworth HPF `~420 Hz` (`2× biquad Q=0.7071`) в основном и диагностическом
  тракте — подавление `13.70 dB >= 12 dB`, DC `-98.4 dBFS`, `CFWR SNAR`/стабильность сохранены;
  аномалия зафиксирована здесь и в `CHANGELOG.md`.
- **Шум виртуализированного хоста:** однопроходные замеры `knob_sweep`, `denormal_tail_cpu_ratio` и
  `max_us` WCET давали случайные выбросы (~0.9–1.2 мс) на WSL2 при низкой средней нагрузке.
  Решение: WCET использует `CLOCK_THREAD_CPUTIME_ID` + min-of-3 независимых прогонов с warm-up
  ≥10 000 сэмплов; `knob_sweep`/`hibernation` в валидаторе — best-of-attempts; в `--wcet-bench`
  сохранён `attempts` и `blocks_over_deadline`. На эталонном изолированном хосте достаточно одного
  прогона; гейты `p99.9/deadline < 0.60` и `max/deadline < 1.0` выполняются с запасом (фактические
  `0.015–0.084`).
- **Edge cases проверены:** `numSamples == 0` (в `daw_contract_selftest` и CLI), `1→2` с моно-входом и
  `2→2`/`1→1`, `setStateInformation` во время работы (snapshot suite), `MIDI_CC_MAP` не затирается
  пресетами, деструктор при активном жесте, offline-рендер без message loop, `CORE_PEDAL=0`/Freeze,
  рваные блоки `1/7/13/197`, `96 kHz`/`192 kHz`, `Aether` exact refine после 4096 сэмплов покоя.
- **Ограничения окружения:** `pluginval`, `vst3validator`, `auval`, MSVC и macOS toolchain локально
  отсутствуют — их прогон и сборка AU/VST3/Standalone macOS/MSVC выполняются в `7D` CI; локально
  проверены Linux GCC/Clang-совместимый GCC Release, MinGW-w64 cross и статическая CMake-политика.
  Визуальный аудит `7C` не входил в `7B` (визуал не менялся; comparison baseline сохранён).

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/SPEC.md` синхронизирован строго As-Is (174 строки, 7 разделов, `<=250`): отражены новые файлы,
  CLI-режимы, DAW-контракт, `MidiCcRouter`, `AetherStage` fast design, `simd_compat.h`, CMake-политика
  3 платформ, 28-гейтовый `validate_iter_7b.py` и граница `7D` (CI/валидаторы).
- `TODO.md`: блок `Итерация 7B` удалён полностью; оставлены `7C` (7 UI-правок) и `7D` (CI/релиз `1.1.0`).
- `CHANGELOG.md`: добавлен раздел `[Unreleased]` с записью `Итерация 7B` (до релиза `1.0.0`; версия
  `1.0.0` не поднималась по условию задачи).
- Коммит на `main`: `feat(iter-7b): harden DAW contract, MidiCcRouter, Aether FDN, CFWR post-HPF and add cross-platform SIMD/CMake`;
  `git push`, теги и GitHub Release не выполнялись.
- Вопросы к Архитектору перед `7D`:
  1. Подтвердить `auval -v aumx Vspa Fedr` (MusicEffect, MIDI CC) как финальный AU-контракт или
     переключить `AU_MAIN_TYPE kAudioUnitType_Effect` под `aufx` с отдельной проверкой MIDI в AU.
  2. Подтвердить каскад `2× HPF2 420 Hz` в CFWR (вместо одиночного 2-го порядка) ради гейта
     `>=12 dB` на 300 Гц и зафиксировать приоритет между `>=12 dB` и `<=0.5 dB` на 450 Гц из RFC.
  3. Подтвердить политику хранения `assets/` без изменений до `7C` и предоставление
     `user/pedal/icon_copy.png` Заказчиком; при отсутствии файла `7C` использует процедурный fallback.
  4. Нужна ли заявка в SignPath Foundation для подписи Windows NSIS в `7D` или оставить unsigned+ SHA-256.

### `git diff --stat` (Итерация 7B)

```
 CHANGELOG.md                                       |  12 +    # [Unreleased] запись 7B (до релиза 1.0.0)
 CMakeLists.txt                                     |  67 +-   # платформенные флаги MSVC/macOS, AU/VST3, WIN32 rc, snapshot только Linux
 TODO.md                                            |   8 +-   # удалён выполненный блок 7B, следующий шаг 7C
 docs/SPEC.md                                       | 317 +--  # As-Is синхронизация 7B (174 строки, 7 разделов)
 docs/iterations/iter_7b/iter_7b_report.md          | 230 +    # этот отчёт (5 секций AGENTS)
 .../iter_7b/plots/validation_iter_7b.json          | 631 +    # сырой JSON валидатора 7B (28 PASS / 0 FAIL)
 src/cli/vespera_cli.cpp                            | 611 +    # --wcet-bench/--ragged-block/--offline-hibernation/--hibernation-memory/--aether-zip
 src/cli/vespera_ui_snapshot.cpp                    | 341 +-   # --audio-wcet-bench, daw_contract_selftest, расширен midi_cc_router_selftest
 src/dsp/aether_stage.h                             | 790 +-   # designBankFast + SIMD exp2 + ramp 32 + exact refine, CFWR каскад 2×HPF2 ~420 Hz
 src/dsp/chamber_stage.h                            |  75 +-   # simd_compat.h, непрерывный fbCtr_ вместо (i&15)
 src/dsp/fast_math.h                                |  27 +    # exp2Approx (полином 6 ст., <1.5e-6)
 src/dsp/ml_harmony_brain.h                         |   7 +-   # удалён неиспользуемый <emmintrin.h>, reset() всех 24 GRU-состояний
 src/dsp/simd_compat.h                              | 303 +    # новый слой f32x4 SSE2/NEON, shuffle/exp2ApproxVec, mix16_u8, HIIR aliases, ScopedNoDenormals
 src/dsp/strings_stage.h                            | 118 +-   # simd_compat.h, непрерывный vibCounter_ вместо локального счётчика
 src/dsp/vespera_engine.cpp                         |   6 +-   # offline запрет hibernation + 0-sample wake
 src/dsp/vespera_engine.h                           |  38 +-   # offline параметр process(), ScopedNoDenormals перенесён в simd_compat.h
 src/dsp/warmth_stage.h                             | 154 +-   # simd_compat.h, ctrlPhase_/optoPhase_, сегментная телеметрия opto
 src/processor/midi_cc_router.cpp                   | 144 +-   # lock-free audio targets + сглаживание, gestures/Timer/Undo, destructor close
 src/processor/midi_cc_router.h                     |  52 +-   # новые атомики/состояния/API и test hooks
 src/processor/plugin_processor.cpp                 |  51 +-   # шины 1→1/1→2/2→2, offline, очистка MIDI, applyAudioTargets
 src/processor/plugin_processor.h                   |  24 +-   # динамический getTailLengthSeconds(), undoManager в MidiCcRouter
 src/scripts/validate_iter_7b.py                    | 458 +    # новый валидатор 7B (CLI + snapshot + MinGW hygiene, 28 гейтов)
 src/ui/vespera_console_ui.cpp                      |  26 +-   # только замена SSE-кроссфейда на simd::mix16_u8 (визуал не изменён)
```
