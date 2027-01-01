# TODO — Дорожная карта VESPERA

## Релиз `v1.1.0` — локальная подготовка `7B + 7C + 7C.2 + 7C.3 + 7D` завершена

Все локальные задачи выполнены: `validate_iter_7b.py` (28 PASS), `validate_iter_7c.py` (18 PASS),
`validate_iter_7c2.py` (22 PASS), `validate_iter_7c3.py` (22 PASS), `validate_iter_7d.py` (20 PASS),
Linux/Windows MinGW `v1.1.0` пересобраны и задеплоены, публичный фасад и `.github/workflows/ci.yml`
подготовлены, атомарный коммит на `main` сделан. `git push`, тег `v1.1.0` и GitHub Release не
выполнялись.

## Осталось — только по прямой команде Заказчика

- [ ] Запушить `main` и тег `v1.1.0`, дождаться зелёных jobs `.github/workflows/ci.yml`
      (`linux-gcc`, `windows-msvc`, `macos-universal`: `pluginval`, `vst3validator`, `auval`, артефакты).
- [ ] Заполнить финальные SHA-256 и размеры в `installer/RELEASE_NOTES_v1.1.0.md` из CI-артефактов
      и опубликовать GitHub Release `v1.1.0` (Windows `Setup.exe`/`Portable.zip`, macOS
      `macOS_Universal.zip`, Demo_Audio, `SHA256SUMS.txt`).
