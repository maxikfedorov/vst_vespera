# TODO — Дорожная карта VESPERA

Открытые задачи после завершения Итерации 2A2 и экспериментального стенда 2A3 (4 DSP-пути `WARMTH + CHAMBER` для ушного выбора). **Перед `2B` требуется ушной выбор Заказчика между `PathA_Console`, `PathB_DiffuseWood`, `PathC_Transformer`, `PathD_DenseBodyIR`** по `data/iter_2a3/audition/` и `docs/iterations/iter_2a3/iter_2a3_report.md`.

## Ожидание решения Заказчика — выбор DSP-пути 2A3 перед 2B

- [ ] Прослушать `data/iter_2a3/audition/` (15 основных A/B WAV: `00_DRY` vs `01_PathA_Console` vs `02_PathB_DiffuseWood` vs `03_PathC_Transformer` vs `04_PathD_DenseBodyIR`; 9 файлов `voicings/`: PIANO/CELLO/ORGAN для PathB/C/D) и выбрать путь (или гибрид) по `docs/iterations/iter_2a3/iter_2a3_report.md` и `comparison_2a3.json`.
- [ ] Зафиксировать выбранный путь в `docs/iterations/iter_2a/iter_2a_rfc_2b.md` (или новом RFC 2B) перед началом `2B`. Учесть: у `PathD_DenseBodyIR` в 2A3 единственный FAIL — `mono_coloration` `1.81 dB` mean / `3.36 dB` worst (>1.5); при выборе D заменить Side-ядро на allpass-диффузер или снизить `side_gain` `0.34 → ~0.22` и перепроверить.

## Итерация 2B — Боевой C++20 / SSE2 Полюс A ч.1: `WARMTH` + `CHAMBER`

- [ ] **2B.1:** `src/dsp/warmth_stage.h`: перенести `Hammer Felt` 2A2 (matched-pole 1-pole LPF `a=1-exp(-2π fc/sr)`, `f_min=max(2600, 3400-700*ha)`, `fc_top=max(4400, (12200-2800*w_felt)*(1-0.28*ha))`, `fc=fc_top-(fc_top-f_min)*(1-e^0.5)`, attack/release 1.5/35 ms, micro-comp 0.3/12 ms, `g_comp=1/(1+0.60*ha*env_pk)`), 2× HIIR `<10>` 125 dB (`hiir::Upsampler2xSse` / `Downsampler2xSse`) + Class-A triode ADAA1 (`g=1+1.8*x^1.5*r_w`, `b=(0.15+0.13*bias^0.75)*r_w`, `F1` stable form, clamp ±16, eps 1e-5), RMS gain comp, DC blocker 15 Hz, fade-to-unity `r_w`; `Opto T4B` (depth `6*x^1.5*r_w*opto`, attack 10 ms, release 60/800 ms, knee 8 dB, makeup 0.45·depth, stereo link, `Pre/Post-Chamber`).
- [ ] **2B.2:** `src/dsp/chamber_stage.h`: 16 parallel TPT/ZDF SVF в `4×__m128` (`s1,s2,g,r,b1,b2,b3,cL,cR`), точные `constexpr` таблицы `PIANO/CELLO/ORGAN` 2A2 из RFC §3.2, `Q_DSP`-формулы 2A2 (`A0 4..6`, `180-400 3.8..7`, `<180 4.5..8.5`, `400-550 6.5..11`, `>=550 8..16`), `K=ADV_BODY_SIZE`, `a0_gain`/`ADV_FHOLE_AIR`, rotation `c_k=a_k/sqrt(Q_k)`, positive panning `gL=cosθ/gR=sinθ` (`θ∈[27°,63°]`, `<220 Hz` center), voicing formant EQ 2A2 (RBJ biquads: PIANO 170/220/330/440/1500/3600, CELLO 150/300/1600/4400, ORGAN 170/300/900/2400/4500), mono-mid direct + HPF 55 Hz, `CORE_CHAMBER` fade-to-zero `r_c`; feedback branch (`BPF 220–1400`, `D=round(0.0055*sr)`, block delay, tanh ADAA1, RMS limiter `G<0.92`, max nominal 0.88); Dynamic Anti-Boxiness Guard (`180–400 Hz`, `-20 dBFS`, ratio 2, max 5 dB, attack 30 ms/release 150 ms, stereo-linked); Mid anchor (LR4+LR4+LR2 Side HPF at `ADV_SUB_ANCHOR_HZ`).
- [ ] **2B.3:** Интеграция в `VesperaEngine`: `WARMTH Stage 1 → (Pre Opto) → CHAMBER → (Post Opto) → SYS_MIX linear crossfade (1-m)*dry + m*wet → SYS_OUTPUT → SafetyLimiter`; `prepare()` пересчёт всех коэффициентов от `sampleRate` (44.1/48/88.2/96/192 kHz); `ScopedNoDenormals`; 0 аллокаций/мьютексов в `processBlock`; hard-bypass/8 ms/hibernation/limiter не регрессировать; обновить `SYS_MIX` с `cos/sin` на линейный кроссфейд.
- [ ] **2B.4:** Расширить `vespera_cli` режимами/профилями 2B (P1..P6, JSON-метрики) и `validate_iter_2b.py`: все 14 гейтов 2A на боевых бинарниках (`warmth_adaa1_snar`, `chamber_chromatic_spread <=4.5`, feedback/DC, mono/sub-anchor, zero-bypass, multi-SR, dead-control 14/14, tristimulus/sharpness/roughness/fluctuation/voicing) + новые 2A2 гейты на живом поднаборе G1/G2 (`my_di_clarity_no_dulling`, `my_di_body_clean_and_halo`, `my_di_voicing_distinct`, `my_di_mono_compat_and_sub_anchor`) + регресс 1B (15 гейтов: rt-alloc 0, null-test 0.0, silence <-120, hibernation >=3×, RTF <0.015@48k/<0.030@96k, limiter -0.1 dBFS, UI snapshot, UTF-8/isolation/SSE2/modal guards).
- [ ] **2B.5:** Кросс-сборка Windows x64 Release (`Vespera_VST3`/`Vespera_Standalone`, `0` MinGW DLL, 3 экспорта, stripped), системный деплой `C:\Program Files\Common Files\VST3\Vespera.vst3` (Ableton закрыт, MD5 source==dest, per-user дубль отсутствует), синхронизация `SPEC.md`/`TODO.md`/`CHANGELOG.md`, отчёт `docs/iterations/iter_2b/iter_2b_report.md`, атомарный коммит на `main`.

## Итерация 3A / 3B — Полюс A, часть 2: `STRINGS` + ML Harmony Brain

- [ ] **3A:** прототип `STRINGS`: 24 digital waveguide (`C2..B3`), Thiran allpass fractional delay, loss LPF/DC-block/soft-clip, режимы `Piano/Cello/Drone`, L2-нормировка весов, micro-detune/несимметричная точка съёма; пассивность и отсутствие comb-фильтра.
- [ ] **3A:** ML Harmony Brain: 48-bin decimated VQT @ 6 kHz (`B_k=f_k/16.82+14 Hz`, 50 features @ 100 Hz), архитектура `VesperaHarmNet` (~9 222 параметра, pitch-axis Conv1D + GRU), обучение в PyTorch на синтетике (50k прогрессий + аугментации) и пользовательских DI (при наличии), экспорт весов в C++20 `.h < 60 KB`.
- [ ] **3A:** онлайн-байесовский трекер Temperley (24 состояния HMM) + энтропийный гейт; гейты: Chroma/Chord-Change `<= 25 ms` на Drop E без фундаментальной, `w_key < 0.15` за `< 100 ms` на кластере, Smart Piano Damper `>= 20 dB` за `180 ms` без щелчков.
- [ ] **3B:** боевая реализация `STRINGS` + `VesperaHarmNet` на чистом C++20 SSE2 (0 аллокаций в аудиопотоке), прогон всех аудио-инвариантов #1, #3, #8, #9, #10, #11, Windows VST3 деплой.

## Итерация 4A / 4B — Полюс B: `AETHER`

- [ ] **4A:** Python-прототип `AETHER`: 0-ms 2-band Transient Suppressor, 22 ms damper-aligned pre-delay, 4-stage energy-preserving normalized lattice allpass, 16-ch FWHT FDN с пассивностью `|H| <= 0.9997` и `||U^T U - I||_F < 1e-5`, инвертированный `T60(f)` (125 Hz 0.4–1.1 s, 4 kHz 7.2–8.8 s, 16 kHz <1.5 s), band-limited CFWR-ADAA1 shimmer (`450 Hz–4.2 kHz`, 1.85 Acum ceiling), Smart Piano Damper.
- [ ] **4A:** аудио-гейты: импульс 0 dBFS + 10 s white noise при max FEEDBACK/STRETCH/HARMONY LOCK (0 NaN/Inf, `<= +6 dBFS` до лимитера, DC `< -70 dBFS`), ADAA1 SNAR (>65 dB), Tail SFM <0.06, ISO 3382 EDT/C80/BR/IACC; RFC 4B.
- [ ] **4B:** боевая реализация `AETHER` C++20 SSE2, полный тракт `WARMTH -> STRINGS/CHAMBER -> AETHER -> SafetyLimiter(-0.1 dBFS)`, CPU `RTF < 0.015 @48k`, Hibernation `>= 3x`, Windows VST3 деплой.

## Итерация 5A / 5B — Боевой UI JUCE 7

- [ ] **5A:** миграция `vespera_frame_v1`, `vespera_frame_glow` (и вариантов v2..v4), `background_v1`, спрайтов ручек/тумблеров/футсвичей в `assets/` (`<= 6.0 MiB`), `SpriteMipCache` синхронно до первого `paint()`.
- [ ] **5A:** нормализация/унификация 2 негорящих линз LED под 5-ступенчатый full-plate кроссфейд `v1` + `glow..glow_v4`.
- [ ] **5A:** реактивный ореховый корпус: кроссфейд `frame_v1 ↔ glow` + emissive bloom, процедурные вибрирующие золотые струны строго внутри маски полости эф, построенной по разности `glow_v4 - v1` (плюс сохранённые JSON-контуры), а не по `lum < 22`; ambient underglow, медово-янтарный/жемчужно-шампанский LEDs.
- [ ] **5A:** `TopSystemBar 960×48` (`#151311`), 6 ручек, `HARMONY` RAW/ADAPT/LOCK, `VOICING` PIANO/CELLO/ORGAN: физические точки арта — `PIANO (1482.22, 962.05)` (левая), `CELLO (1536.38, 938.92)` (верхний центр), `ORGAN (1590.13, 962.32)` (правая), конфликта с артом нет (в `audit_iter_0.py` были перепутаны имена переменных, исправлено в 1B); углы секторов считать от центра отверстия `(1532.0, 1024.5)` в порядке `PIANO (левый) / CELLO (верхний центр) / ORGAN (правый)`; 2 футсвича, `AdvancedDrawer` (5 вкладок, 36 контролов + 5 полотен Рембрандта/Серебряного века), живая 12-нотная `Chroma Astrolabe`, `AboutOverlay`, RT-safe `MidiCcRouter`, 15 пресетов, масштаб 85–150%, фиксированное окно.
- [ ] **5B:** `utf8_source_audit == 0`, Legibility/Padding/Contrast audit, живая реактивность и 0% GUI CPU в покое, боевая сборка Windows VST3 + системный деплой `Vespera.vst3`.

## Итерация 6 — Медиа-витрина и релиз v1.0.0

- [ ] Медиа-витрина (демо-аудио, коллажи, README-скриншоты без vision-нарушений), полный `README.md`, `LICENSE` GNU GPLv3, 7-слойный DIB `.ico`.
- [ ] NSIS `Setup.exe`, `Portable.zip`, `SHA256SUMS.txt`, `dist/` (gitignored), финальные прогоны всех 11 DSP-инвариантов и UI-аудитов на релизных бинарниках.
- [ ] Релизный CHANGELOG `1.0.0`, финальный `SPEC.md`, коммит и (только по прямой команде Заказчика) `git tag` / `gh release create`.
