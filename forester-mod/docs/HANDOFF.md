# Передача дел: SUG_Forester (Subaru Forester SF5 для DayZ) и mods-car

Документ для нового чата-координатора. Прочитай целиком, потом `docs/WORKSTREAMS.md`, `CHANGELOG.md`,
`docs/reports/test-run-1.md` и (в репе mods-car) `docs/LESSONS.md`.

## 1. Владелец и стиль
- Общение по-русски, по-свойски, мат допустим и ожидается (личные настройки владельца). По делу коротко, без воды.
- Если говорит «ты ошибся» — сначала перепроверить, потом честно сказать, прав он или нет.
- DayZ: Enforce Script и конфиги — **никаких выдуманных методов/классов**; всё сверять с зеркалом ванильных скриптов
  (`https://cdn.jsdelivr.net/gh/BohemiaInteractive/DayZ-Script-Diff@master/scripts/...`); помечать [S] сервер / [C] клиент / [S+C].
- В игре тестирует **друг владельца** (тех.админ и модер): Windows 10, PowerShell 5.1, DayZ в `Z:\SteamLibrary`, DayZ Tools в
  `C:\Program Files (x86)\Steam\...`, проект кладёт на диск P: (`P:\WORK\...`), Python у него нет. Он прислал логи и скрины.
- Своего DayZ у координатора нет (Linux-контейнер): всё «не проверено в игре», пока друг не прогнал.

## 2. Репозитории и ветки
| Репа | Что | Хаб |
|---|---|---|
| `PriPodoBniy/ForesterAI` (приватная) | Forester, доводим до конца первым | ветка `ccr-bf3f6dd8-df59kr` (интеграция всего). Открыт PR #1 хаб → `main` (открыл владелец; НЕ мержить до финального теста). `forester-mod` — исходный 0.2, не трогать |
| `PriPodoBniy/mods-car` (приватная) | все следующие машины: `tools/` (обобщённые инструменты, `car.json`, `new_car.py`), `cars/<имя>/`, `docs/WORKFLOW.md`, `docs/TZ_TEMPLATE.md`, `docs/LESSONS.md` | `main` |
Рабочие ветки потоков `forester/<поток>` (model, sounds, gameplay, textures, release, rhd, mass, scale, visual, points, review…)
стартуют от хаба, мержатся в хаб `--no-ff` после ревью координатора. Коллабораторов нет, всё видит только владелец.

## 3. Как устроен мод (forester-mod/)
- `PBO/SUG_Forester/` (машина: config.cpp, model.cfg, scripts/4_World/SUG_Forester.c, data/*.paa|rvmat, vehicles/*.p3d MLOD),
  `PBO/SUG_Forester_Sounds/` (патч `class Sounds` на ванильных soundset'ах седана), `PBO/SUG_Forester_RHD/` (праворульный
  аддон-мод, класс `SUG_Forester_RHD : SUG_Forester`, своя модель `forester_rhd.p3d`, зависит от основного и звукового).
- Модели генерирует `scripts/mlod-tools/build_assets.py` из исходника `forester-source/ForesterNoWhellBackUp.p3d` +
  `fbx_data.json` (pure python, детерминированно; `--rhd` даёт RHD). **Руками p3d не правим.**
- `config.cpp`, `model.cfg`, rvmat генерирует `build_config.py`, но он требует ванильный `P:\DZ\vehicles\wheeled\config.cpp`
  (у нас нет) → правило: **любая правка идёт одновременно в шаблон генератора и в закоммиченный файл**, сверять текстом.
- Текстуры: `scripts/mlod-tools/texgen.py` (stdlib, детерминированно, ~9 мин; флаги `--paint-only`, `--smdi-only`,
  `--gauges-only`, `--paint-gloss low|mid|high`) → PNG в `textures-src/`; в PAA конвертирует `scripts/convert_textures.ps1`
  (ImageToPAA, только Windows). Атлас приборов `forester_gauges_co`.
- Проверки (гнать перед каждым коммитом): `python3 -I forester-mod/scripts/check_mod.py`, `python3 -I forester-mod/scripts/rhd_check.py`,
  `python3 -I forester-mod/scripts/sound-tools/check_sounds.py`. Перепроверка ревьюером: пересобрать модели во временную папку и `cmp`
  с закоммиченными (LHD и `--rhd`).
- Сборка/тест у друга: `scripts/run_cycle.ps1` (портативный; `-BuildOnly` = только PBO + zip, `-SkipRHD`, `-SkipSounds`, `-NoBuild`),
  тестовая миссия `testmission/SUG_Test.ChernarusPlus/init.c` (печатает строки `SUGTEST:`; машины спавнит сама; закрывает игру).
- Набор для друга: `python3 -I forester-mod/scripts/make_test_kit.py <out.zip>` → `RUN_TEST.bat` (сборка + автотест) и
  `BUILD_PBO.bat` (только PBO в `SUG_Forester_PBO_<дата>.zip`) + `TESTING.md`. Перед отправкой прогнать в симуляции
  (`scripts/sim/README.md`: pwsh 7 + подставные AddonBuilder/DayZDiag). Распаковка у друга в путь без пробелов/кириллицы.
- Google Drive: коннектор не берёт файлы больше ~4 МБ → архив владелец заливает сам.
- Подпись: `scripts/sign_release.ps1` у владельца (приватный ключ никогда в чат/репу).

## 4. Что подтверждено в игре (прогон 1, DayZDiag 1.30, `docs/reports/test-run-1.md`)
Моды грузятся, скрипты компилируются, обе машины создаются, 15 вложений, посадка (`seat_con_*`), звук (26 soundset'ов),
`CfgNonAIVehicles`, заправка, подвеска двигает колёса, предупреждение про прокси колёс ушло.
**Координаты:** движок отдаёт memory-точки с x и z **с обратным знаком** относительно p3d (перёд машины в игре +Z,
водитель -X; у ванильных Нивы/седана так же). В p3d перёд -Z, водитель +X = левый руль.
По логам исправлено: знак `SetEnginePos`, шкала температуры (`coolant` = уровень жидкости), центр масс (был 1.63 м → 1.05 м).

## 5. Скрины друга (после прогона 1) и что сделано
| Проблема | Статус |
|---|---|
| белый куб под капотом | убран (forester/visual, в хабе) |
| линзы фар непрозрачные, лампа перед линзой | прозрачные линзы + чаша-отражатель, лампа за линзой (в хабе; риск: процедурный цвет с альфой может не стать прозрачным → план Б в textures.md) |
| цвет | владелец выбрал однотонную **чёрную** (47A, `texgen.py` по умолчанию `--scheme black`); краску запекать с модели без масштаба: `SUG_NO_SCALE=1 build_assets.py ... <tmp>` и `SUG_TEXGEN_VEH=<tmp> texgen.py <out> --paint-only` |
| краска пересвечена в белый | блеск снижен, пресеты low/mid/high (в хабе; первая оценка) |
| суппорт/диск вращаются с колесом; нужна неподвижная ступица+суппорт+стойка как у Приоры | сделано (forester/scale, в хабе): колесо = шина+обод+гайки; диск, суппорт, ступица, кулак, стойка, пружина, рычаг на кузове в `steering_hub_X_1`/`damper_X_Y`; откат `SUG_OLD_HUBS=1` |
| «радиус колеса неправильный», «вращение слишком быстрое» | сделано: радиус в игре 0.3537 (215/70R16, под арки); `wheelFrontLeft` в радианах → `maxValue=6.2831855` (было 1, крутилось в 6.28 раза быстрее); проба `wheelprobe` в миссии. Риск: знак вращения (+2π, у LR/TT −2π) |
| модель слишком большая (×1.8) | сделано: один масштаб 0.558591 в конце сборки (откат `SUG_NO_SCALE=1`); база 2.525 м, 4.38×1.855×1.51 м, ЦМ 0.614 м; пересчитаны конфиг (главная пара 4.732, ход подвески, радиусы), `SetEnginePos "0 0.75 1.37"`, камера 4.5, дистанции ванильные. Подробно `docs/reports/model.md` «Реальный размер, ступицы и колёса» |
| «дикие просветы», «добавь карты дверей» | сделано (forester/interior): двойники граней (двери/капот/багажник/кузов), карты дверей, моторный щит; проверка `scripts/seethrough_check.py`; откат `SUG_NO_INTERIOR=1`; отчёт `docs/reports/interior.md` |
| «точки не все есть» | аудит `docs/reports/points-audit.md` + внедрение (forester/pointsfix, в хабе) |

## 5а. Набор 4 (отправлен владельцу для друга)
`make_test_kit.py` → `SUG_Forester_Kit_4.zip` (16.9 МБ, хаб после мержа forester/interior): `RUN_TEST.bat`, `BUILD_PBO.bat`,
`TESTING.md` с разделом «Что поменялось с прошлого прогона». Оба сценария прогнаны в симуляции. Мини-промт для нового
чата: `docs/HANDOFF_PROMPT.md`.

## 6. Открытые задачи
1. Риски масштаба для прогона 2 (из `model.md`): ход подвески в 1.79 раза меньше при той же жёсткости (может бить в отбой — поток gameplay); стойка в подкрылке и зазор кулак/труба на полной выкрутке ~2 см; нормали колеса из FBX инвертированы (как и раньше); `texgen.py` теперь отказывается печь с уменьшенной модели и нормирует радиус шины (перепечка шины/обода совпала с закоммиченными); `build-0.2/` и `release/` содержат старые PBO.
2. Аудит точек внедрён (forester/pointsfix, в хабе; `points-audit.md` раздел 10): радиатор/аккумулятор/`carradiator` для долива,
   руль `drivewheel` с анимацией, `selection=` у слотов, пыль, наклон фар, проба `steerprobe`. Проверить в игре: долив всех трёх
   жидкостей, направление вращения руля, двери/капот/багажник на месте; дистанция заправки стала 3.2 м (компромисс с тормозной).
3. Ванильные референсы от друга (у него диск P:): попросить zip с `P:\DZ\vehicles\wheeled\config.cpp` и всеми `model.cfg` +
   `*.rvmat` из `civiliansedan`, `offroadhatchback`, `sedan_02` — для: краски/стекла/фар как у ванили, анимаций колёс и стрелок
   (нормировка rpm/speed), torqueCurve. Только для чтения, НЕ коммитить (контент Bohemia).
4. Момент мотора (400 Нм против реальных 309) — решить после сверки с ванильным torqueCurve; варианты в `docs/physics-analysis.md`.
5. Свои звуки Subaru (Stage B, `docs/sounds-plan.md`): нужно согласие владельца на скачивание; freesound отдаёт 403 и требует логин.
6. Второй прогон у друга: новые пробы `engineprobe`/`speedprobe` (нормировка стрелок), позиции колёс (центр масс), ручная езда.
7. Релиз 0.3: версия в mod.cpp, README, финальный CHANGELOG, мерж PR #1 владельцем, подпись у владельца.
8. Потом — следующие машины в mods-car по ТЗ владельца (`docs/TZ_TEMPLATE.md`), на граблях из `LESSONS.md`.

## 7. Как работать с агентами (опыт этой сессии)
- Модели: **Opus** — ресёрч/спорное/ревью/сложная модель; **Sonnet** — реализация по чёткому ТЗ; Haiku — механика.
  Несколько Opus параллельно быстро съедают 5-часовой лимит; агент, упавший на лимите, продолжается через SendMessage.
- Каждый агент: свой worktree (`isolation: worktree`, запускать, когда текущая папка = репа), своя ветка, push только её,
  в конце коммита строки атрибуции. **Без MCP-инструментов** (запрос разрешения вешает агента, когда владельца нет);
  веб только `curl` (cdn.jsdelivr.net, raw.githubusercontent.com работают; community.bistudio.com и freesound 403).
- Агент может переключить основную папку репы на свою ветку — проверять `git status -sb` перед своими коммитами в хаб.
- Агент, упавший до коммита: забрать работу из его worktree WIP-коммитом.
- Ревью координатора: дифф, пересборка байт-в-байт, обе проверки, только потом мерж и пуш.

## 8. Полезные места
`docs/reports/` (model, rhd, rhd-research, gameplay, physics-analysis, sounds, textures, needles-research, orientation,
preflight, points-audit, test-run-1), `docs/WORKSTREAMS.md` (доска и открытые вопросы), `CHANGELOG.md`, `TESTING.md`,
`scripts/sim/README.md`. В mods-car: `docs/LESSONS.md` (грабли), `tools/README.md`.
