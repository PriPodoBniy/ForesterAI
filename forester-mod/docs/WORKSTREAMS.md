# SUG_Forester: ветки и потоки работ

Доска координации. Хаб видит всё: каждый поток живёт в своей ветке, готовое мержится в хаб.

## Карта веток

| Ветка | Что это | Кто пишет |
|---|---|---|
| `main` | исходный пустой коммит, не трогаем | — |
| `forester-mod` | твой оригинал мода 0.2, **не трогаем** (точка отсчёта) | — |
| `ccr-bf3f6dd8-df59kr` | **ХАБ**: интеграция всех потоков, здесь всё видно | только координатор (мержи) |
| `forester/model` | p3d-пайплайн: прокси колёс, подвеска/руль, LOD'ы | агент model |
| `forester/sounds` | звук: класс Sounds, свои soundset'ы, нарезка лупов | агент sounds |
| `forester/gameplay` | Enforce-скрипт + SimulationModule (физика, КПП, двигатель) | агент gameplay |
| `forester/textures` | процедурные текстуры (texgen), rvmat'ы, цвета SF5 | агент textures |
| `forester/release` | подпись, README, mod.cpp, types.xml, гигиена репы | координатор |

Каждая `forester/*` ветка стартует от хаба. Готовое ревьюится координатором и мержится в хаб (`--no-ff`).
Свою ветку можно в любой момент собрать и проверить в игре отдельно (см. ниже).

## Владение файлами (чтобы потоки не конфликтовали)

| Файлы | Владелец |
|---|---|
| `scripts/mlod-tools/build_assets.py`, `mlod.py`, `PBO/SUG_Forester/vehicles/*.p3d`, `build-assets/assets/*.p3d` | model |
| `build_config.py`: секция `model.cfg` (и только её) + `PBO/SUG_Forester/model.cfg` | model |
| новая папка `PBO/SUG_Forester_Sounds/`, `scripts/sound-tools/`, `docs/sounds-*.md` | sounds |
| `PBO/SUG_Forester/scripts/**`, `build_config.py`: секция `SimulationModule` + `config.cpp` (тот же кусок) | gameplay |
| `scripts/mlod-tools/texgen.py`, `textures-src/` (PNG), `build_config.py`: секция rvmat + `data/*.rvmat` | textures |
| `release/`, `server-snippets/`, `README*`, `mod.cpp`, `.gitignore`, `docs/WORKSTREAMS.md` | release / координатор |

`config.cpp` и `model.cfg` **генерируются** `build_config.py` (нужна ванильная `P:\DZ\vehicles\wheeled\config.cpp`,
её в репе нет и не будет). Правило: правка идёт **одновременно** в генератор и в закоммиченный выход, чтобы следующий
прогон генератора у тебя на Windows не стёр работу.

## Общие правила для всех потоков
- `python forester-mod/scripts/check_mod.py` должен давать `RESULT: OK` перед каждым коммитом.
- Модели пересобираются только через `build_assets.py` (воспроизводим байт-в-байт, проверено).
- Ничего ванильного (Bohemia) не коммитим. Звуки не скачиваем без явного согласия владельца.
- Enforce Script: никаких выдуманных методов. Если не уверен, что метод есть в ванили, ставим `// TODO verify`
  и пишем в отчёт. Помечаем, где код клиентский, где серверный.
- В игре здесь ничего не проверяется (нет DayZ/DayZ Tools под Linux). Любое изменение = «не проверено в игре»
  до прогона `scripts/run_cycle.ps1` у владельца.

## Как проверить ветку у себя (Windows)
```
git fetch origin
git checkout forester/model          # или любая другая forester/* или хаб
powershell -File forester-mod\scripts\run_cycle.ps1     # assets -> config -> AddonBuilder -> DayZDiag тест
```
`-SkipAssets`, если ветка не трогала модели. Для `forester/sounds` нужен ещё второй PBO, см. README в ветке.

## Статус
Обновляется координатором после каждого мержа. Подробные отчёты лежат в `docs/reports/<поток>.md` в ветке потока.

| Поток | Статус | В хабе | Нужно проверить в игре |
|---|---|---|---|
| model | в работе | — | — |
| sounds | Stage A готов, Stage B ждёт согласия на закачки | да (2bc8493) | собрать `build_sounds.ps1`, ехать: мотор Rpm0–5, шины, дождь; RPT без ошибок soundset; `verify_vanilla_soundsets.ps1` на P: |
| gameplay | в работе | — | — |
| textures | в работе | — | — |
| release | готово | да (8f3a747) | `scripts/sign_release.ps1` прогнать на Windows (путь к DsUtils) |
