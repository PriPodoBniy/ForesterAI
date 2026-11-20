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
`-SkipAssets`, если ветка не трогала модели. Звуковой PBO собирается тем же скриптом (выключить: `-SkipSounds`).
Текстуры из `textures-src/` перед этим перевести в PAA: `forester-mod\scripts\convert_textures.ps1`.

**Что прислать координатору после прогона:** весь вывод `run_cycle.ps1` (строки `SUGTEST`), `script_*.log`,
`error_*.log` и `*.RPT` из `forester-mod/testprofile/`. Тест печатает ответы на открытые вопросы сразу:
`SUGTEST: dir NIVA ...` (куда смотрит перед: знак Z у `wheel_1_1_axis` Нивы), `sounds filter` / `MISSING soundset`,
`nonai ...` (детали видны на кузове), `refill ...` (заправка), `damperprobe ...` (подвеска двигает колесо).

## Статус
Обновляется координатором после каждого мержа. Подробные отчёты лежат в `docs/reports/<поток>.md` в ветке потока.

| Поток | Статус | В хабе | Нужно проверить в игре |
|---|---|---|---|
| model | готово, 2-й заход (UV салона/днища/стёкол, `refill`) тоже | да (0e606d0, f1e60d9) + `CfgNonAIVehicles` от координатора | пересобрать PBO; RPT без `Proxy ... not found in FireGeometry`; колёса/двери/капот/багажник ВИДНЫ на кузове; подвеска двигает колёса (`SUGTEST selpos`) |
| sounds | Stage A готов, Stage B ждёт согласия на закачки | да (2bc8493) | собрать `build_sounds.ps1`, ехать: мотор Rpm0–5, шины, дождь; RPT без ошибок soundset; `verify_vanilla_soundsets.ps1` на P: |
| gameplay | готово | да (f7c180e) | **сначала: не едет ли задом** (перед у модели -Z, у ванили, похоже, +Z); заправка у правого заднего крыла; скорости по передачам 55/98/140/197 км/ч |
| textures | готово | да (d57e623) | `convert_textures.ps1` (PNG→PAA), пересобрать; кузов двухцветный 406/49B; блик краски (SMDI исправлены); превью в `textures-src/previews/` |
| release | готово | да (8f3a747) | `scripts/sign_release.ps1` прогнать на Windows (путь к DsUtils) |

## Открытые вопросы к владельцу (сводка)
1. **Куда смотрит перед машины.** Офлайн не решено (`docs/reports/orientation.md`): по рабочим модам и замеру ванильного седана скорее -Z как у нас (~75%), против — ванильные `SetEnginePos`. Модель НЕ разворачивали. Решает прогон теста: строки `SUGTEST: dir` / `dir2` (Forester vs Нива и ванильный седан) + 2 минуты руками (раздел 3.2 отчёта). README: «front is -Z». У ванильных машин `SetEnginePos` = `0 0.7 1.6` (седан), `0 0.7 1.2` (Нива),
   то есть мотор в +Z. Если перед в DayZ это +Z, Forester поедет багажником вперёд, а рулить будут задние колёса. Проверка: в старом
   логе теста строка `SUGTEST: NIVA ... light_left` — если Z у фары Нивы положительный, перед = +Z, и модель надо развернуть (поток model).
2. **Масштаб 1.8x.** Анализ и чек-лист рескейла в `docs/reports/model.md`, задача 4. Решение за тобой.
3. **Масса компонентов Geometry**: 21 из 23 компонентов без массы (`docs/reports/model.md`).
4. **Закачка звуков** для Stage B: вопрос и список в `docs/reports/sounds.md`.
5. **Крутящий момент** 400 Нм против 309 у настоящего SF5: предложения A/B в `docs/physics-analysis.md`.
6. **Текстуры салона/днища/стёкол**: сгенерированы ещё на вырожденных UV (однотонные). UV в хабе уже исправлены — можно перегенерировать нормальные.
7. **24 «стеклянные» грани багажника** с вырожденным UV, похоже, получили не тот материал при сборке (`docs/reports/model.md`).
