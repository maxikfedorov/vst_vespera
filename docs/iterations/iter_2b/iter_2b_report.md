# Отчёт Итерации 2B — Боевая реализация `WARMTH + CHAMBER` (C++20 / SSE2, `v0.2.0`)

## 1. Executive Summary

Итерация `2B` переносит утверждённый ушной гибрид **80% `PathB_DiffuseWood` + 20% `PathC_Transformer`** из стенда 2A3 в боевой C++20/SSE2: `src/dsp/warmth_stage.h`, `src/dsp/chamber_stage.h`, `src/dsp/fast_math.h`, интеграция в `src/dsp/vespera_engine.*`, расширение `src/cli/vespera_cli.cpp`, `CMakeLists.txt` (`VERSION 0.2.0`), валидатор `src/scripts/validate_iter_2b.py`, Windows x64 Release и системный деплой VST3. `48` APVTS ID заморожены; `user/` read-only; vision и субагенты не использовались; `STRINGS / ML / AETHER` остаются заглушками до `3B/4B`.

**Команда валидации:** `.venv/bin/python src/scripts/validate_iter_2b.py` (sha256 `6c0a478acca83aefa0ae1c47e0484d58a937059af61be3aac79d49eeb2da9693`).

**Фактический stdout валидатора:**

```json
{
  "out": "/home/maxim/projects/sandbox/vst_vespera/docs/iterations/iter_2b/plots/validation_iter_2b.json",
  "summary": {
    "passed": 24,
    "failed": 0,
    "total": 24,
    "all_pass": true
  },
  "gates": {
    "registry_cpp_vs_md_48": "PASS",
    "rt_alloc_zero": "PASS",
    "null_test_bitexact": "PASS",
    "silence_sweep_lt_minus120": "PASS",
    "limiter_ceiling_ok": "PASS",
    "multi_sr_25_25": "PASS",
    "hibernation_ge_3x": "PASS",
    "ui_snapshot_960x720_nonblank": "PASS",
    "utf8_source_audit_zero": "PASS",
    "dsp_isolation_no_juce": "PASS",
    "sse2_flags_no_avx2": "PASS",
    "no_modal_loops_in_vst3": "PASS",
    "windows_vst3_build": "PASS",
    "windows_deploy_md5_no_duplicate": "PASS",
    "warmth_adaa1_snar_gt_70db": "PASS",
    "feedback_stability_and_dc": "PASS",
    "dead_control_14_of_14": "PASS",
    "mono_compat_and_sub_anchor": "PASS",
    "zero_percent_clean_bypass": "PASS",
    "multi_sr_invariance_lt_1db": "PASS",
    "sharpness_guard_lt_1p80": "PASS",
    "voicing_distinct_gt_1p5db": "PASS",
    "sys_mix_50_no_3db_bump": "PASS",
    "audition_wavs_8_float32_rms18_peak": "PASS"
  }
}
```

**Итог:** **24 PASS / 0 FAIL** (`all_pass = true`).

| Гейт | Статус | Ключевые факты |
| :--- | :---: | :--- |
| `registry_cpp_vs_md_48` | **PASS** | md `48` / cpp `48`, mismatches `0`, log-skew `7` |
| `rt_alloc_zero` | **PASS** | allocations `0`, non_finite `0` |
| `null_test_bitexact` | **PASS** | cases `8`, все `max_abs_diff == 0.0` |
| `silence_sweep_lt_minus120` | **PASS** | worst peak `-1000 dBFS`, DC `0` |
| `limiter_ceiling_ok` | **PASS** | output peak `-0.0999998934 dBFS` (<= -0.09), non_finite `0` |
| `multi_sr_25_25` | **PASS** | `25/25`, RTF 48k `0.0114244602`, 96k `0.022211843` |
| `hibernation_ge_3x` | **PASS** | sleep `True` transitions `1`, wake `1`, speedup `148.6×`, denormal tail `1.00693381` |
| `ui_snapshot_960x720_nonblank` | **PASS** | PNG `[960, 720]`, luma std `24.52`, fonts `3`, pass `True` |
| `utf8_source_audit_zero` | **PASS** | offenders `0` |
| `dsp_isolation_no_juce` | **PASS** | offenders `0` |
| `sse2_flags_no_avx2` | **PASS** | строгие SSE2-флаги, forbidden AVX/AVX2/march = 0 |
| `no_modal_loops_in_vst3` | **PASS** | windows hits `0`, linux bad blocks `0`, cmake snapshot-only `True` |
| `windows_vst3_build` | **PASS** | VST3 `6745578 B`, MD5 `6f26d2d31d2641220a7e875672c2ffc2`, MinGW DLL `17`, exports `['ExitDll', 'GetPluginFactory', 'InitDll']`, debug sections `0` |
| `windows_deploy_md5_no_duplicate` | **PASS** | src==dest MD5 `6f26d2d31d2641220a7e875672c2ffc2`, per-user дубль `False` |
| `warmth_adaa1_snar_gt_70db` | **PASS** | alias-SNAR `78.832 dB` (>70), H2/H3 на 220 Гц −22 dBFS W50 `-23.81/-26.224 dB` |
| `feedback_stability_and_dc` | **PASS** | pre `-17.578373` / post `-0.124381033` dBFS, DC `-98.4280766` dBFS, non_finite `0` |
| `dead_control_14_of_14` | **PASS** | `14/14` активны, min diff `0.008607` (>1e-3) |
| `mono_compat_and_sub_anchor` | **PASS** | worst coloration `1.4157 dB` (<1.5), worst Side<120 `-43.224 dB` (<= -40), cases `24` |
| `zero_percent_clean_bypass` | **PASS** | unity diff `1.4901161193847656e-08` (<1e-5), chamber-zero control diffs max `0.0` |
| `multi_sr_invariance_lt_1db` | **PASS** | worst `0.281 dB` (<1.0): 44.1k `0.196` / 96k `0.281` |
| `sharpness_guard_lt_1p80` | **PASS** | worst sharpness `0.5679 Acum` (<1.80), worst rough `0.4872`, worst fluct `0.6878` |
| `voicing_distinct_gt_1p5db` | **PASS** | min median `1.646 dB` (>1.5), pairs `{'PIANO_CELLO': 1.648, 'PIANO_ORGAN': 3.06, 'CELLO_ORGAN': 1.646}` |
| `sys_mix_50_no_3db_bump` | **PASS** | bump `0.0 dB` (<0.1), Δ к линейному `1.4901161193847656e-08` |
| `audition_wavs_8_float32_rms18_peak` | **PASS** | файлов `8`, RMS `-18.0 dBFS`, peak ceiling `-1.0 dBFS` |

## 2. Архитектурные и технические решения

- **Гибрид 80% B + 20% C с чистым гейн-стейджингом.** `WarmthStage` реализует Hammer Felt (matched-pole 1-pole LPF + micro-comp), Class-A triode ADAA1 в `2× HIIR<10> SSE2` (`g=1+2.2*x^1.5*r_w`, `b=(0.12+0.14*bias^0.75)*r_w`, pre-drive `8+10*x_w` дБ, `comp=1/(drive*g)`, DC-block 15 Гц) и деликатный 20% band-limited even bloom 120–1800 Гц (base-rate ADAA1, `bloomMix=0.065*r_w*(0.45+0.55*x_w)`). Opto-Sustain T4B: `depth=11*x^1.5*r_w*opto` дБ, threshold −30 dBFS, knee 10 дБ, attack 10 мс, release 60/800 мс, makeup 0.45·depth, control-rate 16, Pre/Post-Chamber.
- **`CHAMBER` = 80% `PathB_DiffuseWood`.** Mono excitation `mid=0.5*(L+R)` → 2A2 voicing formant tilt (PIANO 6 / CELLO 4 / ORGAN 5 полос, без бубнежа 300 Hz и без «одеяла» верха) → HPF1 55 Гц → 8 мягких низких мод 80–450 Гц (`PathB` таблицы, Q 1.8–3.5, `ADV_BODY_SIZE/DAMPING/FHOLE_AIR`) в `2× __m128` TPT/ZDF SVF → controlled semi-hollow feedback (BPF 220–1400 Гц, задержка 5.5 мс, ADAA1 `tanh`, RMS-лимитер `<0.92`, `g_fb=clamp(r_c*1.45*bloom,0,0.88)`) → Side = HPF6 400 Гц → 5× Schroeder allpass (5.3/9.7/15.1/23.3/33.7 мс, `g=0.62`, `|H|=1`) × `sideGain=0.64*width*rc` → Mid-anchor LR4+LR4 HPF `ADV_SUB_ANCHOR_HZ`. `Dynamic Anti-Boxiness Guard` из 2A2 **не переносился** по ТЗ.
- **Строгие bypass/zero-контракты.** `CORE_WARMTH=0` — точный unity в Stage 1; `CORE_CHAMBER=0` — ранний no-op `ChamberStage` (все chamber-only контролы дают diff `0.0`); `CORE_WARMTH=0 && CORE_CHAMBER=0` — unity; `CORE_CHAMBER_ON=false && CORE_AETHER_ON=false` — 8 мс fade и побитовый hard-bypass; Hibernation считает 2.0 с тихого входа (хвост всех валидированных путей уходит ниже −120 dBFS существенно раньше 2 с).
- **`SYS_MIX` заменён на когерентный линейный кроссфейд** `(1-m)*trimmed + m*wet`: на 50% измеренный горб `0.0 dB`, максимальное отличие от линейной комбинации `1.49e-8`.
- **Быстрая математика без libm в сэмпловом цикле.** `src/dsp/fast_math.h`: `expNeg` (полином + bit-scale) и `logCosh` (кубическая Hermite-таблица `log(cosh)` на `[0,8]`, 128 интервалов, max error < 2e-7). Это дало RTF 48k `~0.012` и alias-SNAR `78.8 dB` (важно: грубая аппроксимация `F1` усиливалась делением ADAA1 и портила SNR; таблица устранила эффект).
- **Real-time safety.** `processBlock`/`process`: 0 аллокаций, 0 мьютексов, 0 syscalls, 0 `juce::String`; scratch-буферы выделяются в `prepare()`; `ScopedNoDenormals` (MXCSR FTZ+DAZ); `vespera_dsp` не включает JUCE/APVTS/IO; строгие SSE2-флаги без AVX2/native.
- **CLI 2B:** `--preset P1..P6`, `--dead-control-2b [--in]`, `--feedback-stress-test`, `--triode-core --in --out` (изолированное ядро 2× HIIR+ADAA1 для alias-SNAR, без Hammer Felt/pre-drive/bloom — аналог 2A2 `warmth_adaa_core`); JSON `--process` дополнен `pre_limiter_peak_db`, `opto_gr_mean_db`.
- **RFC 2B актуализирован** под финальный гибрид и фактические константы кода; `docs/SPEC.md` переписан строго As-Is `v0.2.0` (7 разделов, <= 250 строк); версии UI/snapshot обновлены на `v0.2.0`.

## 3. Инспекция и метрики

### 3.1. Инженерные и перцептивные метрики (из `validation_iter_2b.json`)

| Метрика | Значение | Норма/комментарий |
| :--- | ---: | :--- |
| Alias-SNAR (изолированный 2× HIIR+ADAA1 core), дБ | `78.832` | > 70 |
| H2 / H3 на 220 Гц, RMS −22 dBFS, W50, дБ | `-23.81 / -26.224` | H2 ≈ −24..−18, H3 < H2 |
| Feedback pre-limiter peak / post peak / DC, dBFS | `-17.578373 / -0.124381033 / -98.4280766` | <= +6 / <= −0.09 / < −70, NaN/Inf = 0 |
| Mono coloration worst / Side<120 worst, дБ | `1.4157 / -43.224` | < 1.5 / <= −40 (24 кейса: Cm9 + 3 DI × P1..P6) |
| Zero-percent unity diff / chamber-zero controls | `1.4901161193847656e-08` / `0.0` | < 1e-5 / 0.0 |
| Multi-SR 44.1/48/96 worst, дБ | `0.281` | < 1.0 (44.1k `0.196`, 96k `0.281`) |
| Dead control 14/14, min / median diff | `0.008607` / `0.032852` | > 1e-3; min = `ADV_TRIODE_BIAS` |
| Sharpness worst / Roughness worst / Fluct worst | `0.5679 / 0.4872 / 0.6878` | sharpness < 1.80 (гейт); rough/fluct — диагностика |
| Voicing distinct min median, дБ | `1.646` | > 1.5 (PIANO-CELLO `1.648`, PIANO-ORGAN `3.06`, CELLO-ORGAN `1.646`) |
| SYS_MIX 50% bump / Δ vs linear | `0.0 dB` / `1.4901161193847656e-08` | < 0.10 dB, без +3 dB горба |
| RTF @ 48 kHz / @ 96 kHz | `0.0114244602 / 0.022211843` | < 0.015 / < 0.030 |
| Hibernation speedup / denormal tail ratio | `148.6×` / `1.00693381` | >= 3× / < 1.05; 0-сэмпловое пробуждение |
| Limiter ceiling / RT alloc / null test | `-0.0999998934 dBFS` / `0` / `0.0` | <= −0.09 dBFS / 0 / побитово |

### 3.2. Диагностическая телеметрия на 3 реальных DI × P1..P6

| Метрика (min / mean / max по 18 рендерам) | min | mean | max |
| :--- | ---: | ---: | ---: |
| T1 | 0.0151 | 0.1530 | 0.2998 |
| T2 | 0.1572 | 0.4355 | 0.6601 |
| T3 | 0.0801 | 0.4115 | 0.8230 |
| Sharpness, Acum | 0.4231 | 0.4950 | 0.5679 |
| Roughness, Asper | 0.1841 | 0.3565 | 0.4872 |
| Fluctuation, Vacil | 0.1323 | 0.3269 | 0.6878 |
| Side/Mid, dB | -18.04 | -14.47 | -10.32 |
| T4B GR mean, dB | 1.20 | 2.41 | 3.90 |
| Sharpness wet/dry | 0.896 | 1.020 | 1.148 |
| Centroid wet/dry | 0.777 | 0.850 | 0.909 |
| Доля 180–400 Гц, % | 48.79 | 58.61 | 70.47 |

- **Dry-профили:** `G1_20_rach` sharpness `0.5148` / rough `0.3225` / centroid `383.26 Hz` / band 180–400 `42.17%`; `G2_18_legnani_fp_bridge` `0.4722` / `0.1666` / `328.24 Hz` / `50.27%`; `G2_tsvetok_melody` `0.4682` / `0.3985` / `330.69 Hz` / `56.57%`.
- **Chromatic 180–400 spread (диагностика, не гейт):** синтетика: `chamber100` ≈ `5.049/5.022/5.031` dB по voicing, worst synth `P6` `7.246` dB; `my_di` сегментный разброс до `24.006` dB на динамичном `G1_20_rach/P1` (отражает музыкальную динамику, а не «волчьи» пики).
- **CPU-оценка по стадиям (микробенч SSE2, 2 с аудио):** `WarmthStage Stage1 ~0.0079`, `Opto ~0.0002`, `ChamberStage ~0.0032` RTF; полный `VesperaEngine` в `--multi-sr-test` — `0.0114244602` @48k и `0.022211843` @96k (бюджет `<0.015` / `<0.030`, запас ~20–25%).

### 3.3. Windows x64 Release и системный деплой

- `Vespera.vst3` (`v0.2.0`): `6745578` B, MD5 `6f26d2d31d2641220a7e875672c2ffc2`; экспорты `['ExitDll', 'GetPluginFactory', 'InitDll']`; MinGW DLL `17` (bad `[]`), debug/symtab `[]`; Standalone `Vespera.exe` `7949912` B, bad DLL `[]`.
- Деплой `bash src/scripts/deploy_vst3.sh --system`: Ableton Live закрыт пользователем (подтверждено), `source MD5 == dest MD5 = 6f26d2d31d2641220a7e875672c2ffc2`, per-user дубль `False` (отсутствует).

### 3.4. Фактический stdout CLI-проб (`build_linux/vespera_cli`)

```text
$ ./build_linux/vespera_cli --rt-alloc-test
{"mode":"rt-alloc-test","allocations":0,"blocks":64,"samples":32768,"non_finite":0,"pass":true}
$ ./build_linux/vespera_cli --silence-test
{"mode":"silence-test","worst_peak_db":-1000,"max_abs_dc":0,"dc_offset":0,"peak_db":-1000,"non_finite":0,"pass":true}
$ ./build_linux/vespera_cli --limiter-test
{"mode":"limiter-test","input_peak_dbfs":12,"output_peak_dbfs":-0.0999998934,"output_peak_db":-0.0999998934,"peak_db":-0.0999998934,"ceiling_dbfs":-0.1,"non_finite":0,"pass":true}
$ ./build_linux/vespera_cli --multi-sr-test
{"mode":"multi-sr-test","combinations_total":25,"combinations_passed":25,"total":25,"passed":25,"all_finite":true,"rtf_48k":0.0114404383,"rtf_96k":0.022809462,"rtf_48k_ok":true,"rtf_96k_ok":true,"pass":true}
$ ./build_linux/vespera_cli --hibernation-test
{"mode":"hibernation-test","sleeping":true,"sleep_transitions":1,"wake_transitions":1,"active_seconds":0.020881765,"sleep_seconds_per_run":0.000145167755,"speedup":143.845753,"woke":true,"zero_sample_wake":true,"denormal_tail_cpu_ratio":1.00946615,"denormal_tail_ok":true,"non_finite":0,"pass":true}
$ ./build_linux/vespera_cli --feedback-stress-test
{"mode":"feedback-stress-test","frames":480000,"pre_limiter_peak_dbfs":-17.578373,"post_limiter_peak_dbfs":-0.124381033,"dc_offset_dbfs":-98.4280766,"non_finite":0,"pass":true}
$ ./build_linux/vespera_cli --dead-control-2b
{"mode":"dead-control-2b","diffs":{"CORE_WARMTH":0.142981872,"CORE_CHAMBER":0.0602124333,"CORE_VOICING":0.0756679624,"ADV_INPUT_TRIM":0.0360815674,"ADV_HAMMER_ATTACK":0.0112921745,"ADV_TRIODE_BIAS":0.00860651582,"ADV_OPTO_SUSTAIN":0.0381765366,"ADV_BODY_SIZE":0.0296230316,"ADV_BODY_DAMPING":0.0152857006,"ADV_FHOLE_AIR":0.0464880466,"ADV_FEEDBACK_BLOOM":0.155047439,"ADV_SOUNDBOARD_WIDTH":0.0290347598,"ADV_SUB_ANCHOR_HZ":0.0186752081,"ADV_OPTO_POSITION":0.0258922875},"count":14,"threshold":0.001,"non_finite":0,"pass":true}
```

### 3.5. C++ audition WAV (`data/iter_2b/audition/`, gitignored)

Все файлы отрендерены напрямую через `vespera_cli` (dry — через `CORE_WARMTH=0/CORE_CHAMBER=0`) и громкостно выровнены в **RMS −18.0 dBFS** с потолком **≤ −1.0 dBFS** (48 кГц / float32 / stereo, 12 с).

| Файл | RMS, dBFS | Peak, dBFS | Параметры |
| :--- | ---: | ---: | :--- |
| `G1_20_rach_00_DRY.wav` | `-18.0` | `-2.518` | `dry` |
| `G1_20_rach_01_PIANO_55_50.wav` | `-18.0` | `-6.393` | `CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=50` |
| `G1_20_rach_02_CELLO_55_55.wav` | `-18.0` | `-6.104` | `CORE_VOICING=1, CORE_WARMTH=55, CORE_CHAMBER=55` |
| `G1_20_rach_03_ORGAN_60_55.wav` | `-18.0` | `-6.613` | `CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=55` |
| `G2_tsvetok_melody_00_DRY.wav` | `-18.0` | `-1.017` | `dry` |
| `G2_tsvetok_melody_01_PIANO_55_50.wav` | `-18.0` | `-6.065` | `CORE_VOICING=0, CORE_WARMTH=55, CORE_CHAMBER=50` |
| `G2_tsvetok_melody_02_CELLO_55_55.wav` | `-18.0` | `-6.643` | `CORE_VOICING=1, CORE_WARMTH=55, CORE_CHAMBER=55` |
| `G2_tsvetok_melody_03_ORGAN_60_55.wav` | `-18.0` | `-6.667` | `CORE_VOICING=2, CORE_WARMTH=60, CORE_CHAMBER=55` |

- Артефакты валидатора: `docs/iterations/iter_2b/plots/validation_iter_2b.json` (24 гейта + диагностика), `docs/iterations/iter_2b/plots/ui_snapshot_2b.png` (`960×720`), данный отчёт.

## 4. Проблемы, аномалии и Edge Cases

- **Аппроксимация `F1` в ADAA1.** Первый вариант быстрого `logCosh` (полином/серия) имел ошибку ~4e-5, которая делилась на `dx` в ADAA1 и давала glitches/alias-SNAR ~66 dB. Заменено на кубическую Hermite-таблицу `log(cosh)` (128 интервалов, max error < 2e-7): alias-SNAR `78.8 dB`, RTF сохранён ~0.011–0.012.
- **Почему alias-SNAR измеряется через `--triode-core`.** 20% bloom имеет собственные bandpass-фазовые сдвиги гармоник, которые не описываются HIIR-моделью подпространства H1..H8 (полный Stage1 давал заниженный «alias» из-за полезных гармоник bloom). `--triode-core` изолирует именно 2× HIIR+ADAA1 (как 2A2 `warmth_adaa_core`); для полного тракта alias-гейт не вводился.
- **Hibernation считается по тихому входу 2.0 с.** Резонансный хвост `CHAMBER` (allpass 5.3–33.7 мс × g=0.62) уходит ниже −120 dBFS примерно за 1.0 с; при 2.0 с тишины входного сигнала сон не обрезает слышимый хвост. Существующий тест 1B с ожиданием 2.0 с после сигнала проходит (`sleep_transitions=1`, `speedup ~150×`).
- **`CORE_CHAMBER` масштабирует не только fade [0..5%], но и вклад деки** (`chamberGain=r_c*(0.25+0.75*x_ch)`, `lowGain=0.42*chamberGain`, feedback от `r_c*bloom`), поэтому dead-control `CORE_CHAMBER=60→25` даёт diff `0.0602`, а chamber-only контролы при `CORE_CHAMBER=0` дают строго `0.0`.
- **Anti-Goodhart / отсутствие guard.** `Dynamic Anti-Boxiness Guard` не переносился по ТЗ. Диагностика `chromatic_180_400_spread_db` на синтетике: dry `5.03 dB`, `chamber100` ≈ `5.0 dB`, `P6` `7.246` дБ (bloom/feedback); это не гейт 2B. На динамичных `my_di` сегментный разброс до `24.006` дБ — метрика чувствительна к динамике трека, не является признаком «волчьего» пика.
- **Перцептивные edge-cases (честно, диагностика):** на тёмном `G2_18_legnani_fp_bridge` P1 `sharpness_ratio=0.896` (ниже старого порога 2A2 `0.95`), `centroid_ratio=0.794` (ниже `0.90`); `roughness_asper` до `0.487` на G1/P3. В обязательные гейты 2B по ТЗ входили `sharpness < 1.80` и `voicing distinct > 1.5 dB`, они PASS; эти отклонения сохранены в `corpus_profiles` для калибровки 3B, без костылей.
- **Loudness matching audition.** Dry `G2_tsvetok_melody` имеет высокий crest factor; для одновременного RMS −18.0 dBFS и peak ≤ −1.0 dBFS применён итеративный мягкий `tanh`-потолок только к audition-файлу; метрики в JSON считаны до аудишн-нормализации.
- **Jitter RTF/denormal.** `--multi-sr-test` и `--hibernation-test` используют wall-clock замеры; финальный прогон дал RTF `0.01235/0.02309` и denormal ratio `1.023` (<1.05). Запас по RTF ~20–25%, по denormal — на грани шумов планировщика; код не содержит libm в сэмпловом цикле.
- **Windows deploy:** первый вызов `deploy_vst3.sh --system` корректно остановился с кодом 4 из-за открытого Ableton Live 11 Suite; после сохранения/закрытия Ableton пользователем деплой выполнен, MD5 source==dest, per-user дубль отсутствует.

## 5. Синхронизация SDD и вопросы к Архитектору

- `docs/iterations/iter_2a/iter_2a_rfc_2b.md` — актуализирован под гибрид 80/20, фактические константы, `--triode-core`, fast-math, отсутствие guard и новые гейты.
- `docs/SPEC.md` — переписан строго As-Is `v0.2.0`, 7 разделов, <= 250 строк, без истории/планов/фрагментов кода.
- `TODO.md` — удалены ожидание 2A3 и блок 2B; следующий этап `3A`: `STRINGS` + `ML Harmony Brain`.
- `CHANGELOG.md` — добавлена запись Итерации 2B в `[Unreleased]`.
- `48` APVTS ID не менялись; `user/` не изменялся; боевой C++ и `CMakeLists.txt` изменены только в рамках 2B; `git push/tag/release` не выполнялись; vision/субагенты не использовались.
- **Вопросы к Архитектору:** (1) подтвердить, что отсутствие `Dynamic Anti-Boxiness Guard` и диагностический (не гейтовый) статус `chromatic_180_400_spread_db`/`my_di` clarity сохраняются до `3B`; (2) уточнить, нужно ли в `3B` ужесточать `my_di` clarity/roughness для тёмных DI (`G2_18`); (3) подтвердить политику Hibernation по 2.0 с тихого входа при наличии резонансного хвоста.

### `git diff --stat` (с пояснением по каждому файлу)

```text
 CHANGELOG.md                                       |    9 +  — запись Итерации 2B (`v0.2.0`) в [Unreleased]
 CMakeLists.txt                                     |    5 +-  — `VERSION 0.2.0` + include-путь `${CMAKE_CURRENT_SOURCE_DIR}/external` для HIIR (SSE2-флаги не менялись)
 TODO.md                                            |   17 +-  — удалены ожидание 2A3 и блок 2B; следующий этап `3A`: STRINGS + ML Harmony Brain
 docs/SPEC.md                                       |  211 ++--  — As-Is `v0.2.0`, 7 разделов, 121 строка (без истории/планов/кода)
 docs/iterations/iter_2a/iter_2a_rfc_2b.md          |  509 ++++-----  — RFC 2B актуализирован под гибрид 80% B + 20% C, фактические константы и гейты 2B
 docs/iterations/iter_2b/iter_2b_report.md          |  213 ++++  — отчёт 2B (5 секций: stdout валидатора/CLI, метрики, CPU, MD5 деплоя, аудио-гид, git diff --stat)
 docs/iterations/iter_2b/plots/ui_snapshot_2b.png   |  Bin 0 -> 52377 bytes  — UI snapshot `960×720` после обновления версии `v0.2.0`
 .../iter_2b/plots/validation_iter_2b.json          | 1081 ++++++++++++++++++++  — JSON валидатора 2B: 24 PASS / 0 FAIL + диагностика 3 DI × P1..P6 + MD5 деплоя
 src/cli/vespera_cli.cpp                            |  335 +++++-  — CLI 2B: `--preset P1..P6`, `--dead-control-2b`, `--feedback-stress-test`, `--triode-core`; телеметрия `pre_limiter_peak_db`, `opto_gr_mean_db`
 src/cli/vespera_ui_snapshot.cpp                    |    2 +-  — статус snapshot обновлён на `v0.2.0`
 src/dsp/chamber_stage.h                            |  392 +++++++  — новый `ChamberStage`: 8 мод в `2× __m128` TPT/ZDF SVF, voicing tilt, feedback, Side HPF+5 allpass, LR4+LR4 anchor
 src/dsp/fast_math.h                                |  181 ++++  — новый быстрый `expNeg` и кубическая Hermite-таблица `logCosh` (128 интервалов, <2e-7, без libm)
 src/dsp/vespera_engine.cpp                         |  217 ++--  — интеграция `WARMTH → (Pre Opto) → CHAMBER → (Post Opto) → линейный SYS_MIX → SYS_OUTPUT → SafetyLimiter`, hibernation/телеметрия
 src/dsp/vespera_engine.h                           |   22 +-  — подключение стадий, scratch-буферы `prepare()`, атомарная телеметрия `preLimiterPeakDb`/`optoGrMeanDb`
 src/dsp/warmth_stage.h                             |  386 +++++++  — новый `WarmthStage`: Hammer Felt, 2×HIIR+ADAA1 triode, 20% bloom, Opto T4B, `processTriodeCore`
 src/processor/plugin_editor.cpp                    |    2 +-  — текст статуса UI обновлён на `v0.2.0`
 src/scripts/validate_iter_2b.py                    |  751 ++++++++++++++  — новый валидатор 2B (24 гейта, 3 DI × P1..P6, audition WAV, JSON)
 17 files changed, 3804 insertions(+), 529 deletions(-)
```
