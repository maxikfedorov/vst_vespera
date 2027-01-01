# TODO — Дорожная карта VESPERA

## Релиз `v1.1.0` — опубликован

Все задачи `v1.1.0` (`7B + 7C + 7C.2 + 7C.3 + 7D + 7E`) закрыты:
- CI GitHub Actions run `53214973752`: **3/3 PASS** (`linux-gcc`, `windows-msvc`, `macos-universal`),
  `pluginval` lvl 10, `vst3validator` 47/47, `auval -v aumf Vspa Fedr` PASS; артефакты MSVC/macOS загружены.
- GitHub Release `v1.1.0` опубликован с 5 ассетами (`Win64_Setup.exe`, `Win64_Portable.zip`,
  `macOS_Universal.zip`, `Demo_Audio.zip`, `SHA256SUMS.txt`), аннотированный тег `v1.1.0` запушен.
- Финальные размеры/SHA-256 зафиксированы в `installer/RELEASE_NOTES_v1.1.0.md`; `validate_iter_7d.py` — 21 PASS.

## Открытые задачи

- [ ] SignPath Foundation code signing для Windows/macOS — запланировано на следующий релиз после `v1.1.0`.
