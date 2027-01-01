# TODO — Дорожная карта VESPERA

## Релиз `v1.0.0` — выполнен

Все задачи Итераций `0..6` закрыты: DSP-тракт `WARMTH + CHAMBER + STRINGS + ML Harmony Brain + AETHER`,
UI главной консоли и шторки `ADVANCED`, медиа-витрина, `README.md`, `DEPLOY.md`, `LICENSE` GNU GPLv3,
7-слойная иконка `assets/vespera.ico`, Windows x64 `VST3`/`Standalone`, NSIS `Setup.exe`,
`Portable.zip`, `SHA256SUMS.txt` и сквозной QA `validate_iter_6.py` (**32 PASS / 0 FAIL**).
Релиз `v1.0.0` опубликован; открытых задач нет.

## Релиз `v1.1.0` — дорожная карта (Мастер-RFC: `docs/iterations/iter_7a/iter_7a_rfc_v1_1.md`)

Итерации `7B` (`validate_iter_7b.py`: 28 PASS / 0 FAIL), `7C` (`validate_iter_7c.py`: 18 PASS / 0 FAIL),
`7C.2` (`validate_iter_7c2.py`: 22 PASS / 0 FAIL) и `7C.3` (`validate_iter_7c3.py`: 22 PASS / 0 FAIL)
закрыты; следующий шаг — `7D` (CI + macOS Universal AU/VST3 + Windows MSVC + релиз `v1.1.0`).

### Итерация 7D — CI и релиз `v1.1.0`
- [ ] `.github/workflows/ci.yml`: Linux GCC/Ninja QA + `pluginval` lvl 10 + `vst3validator`; Windows MSVC (`moduleinfo.json`, NSIS, exports) + `pluginval`/`vst3validator`; macOS Universal (`AU` + `VST3` + `Standalone`, `lipo`, `auval -v <aumx|aufx> Vspa Fedr`, `pluginval`, `vst3validator`).
- [ ] Опционально SignPath Foundation для подписи Windows NSIS (при наличии секретов/одобрения), иначе unsigned-артефакты + SHA-256.
- [ ] Версия `1.1.0`, `validate_iter_7.py`, обновление `docs/SPEC.md`, `CHANGELOG.md`, `README.md`/`DEPLOY.md`/`RELEASE_NOTES_v1.1.0.md`; тег/GitHub Release — только по прямой команде Заказчика.
