# Pre-flight ревью перед разовым тестом у внешнего тестера

Ветка `forester/review`. Что проверено: Enforce-скрипты (`SUG_Forester.c`, `SUG_Forester_RHD.c`, `testmission/.../init.c`),
конфиги трёх PBO, оба `model.cfg`, `stringtable.csv`, перекрёстные ссылки модель ↔ конфиги, `run_cycle.ps1`,
`build_sounds.ps1`, `convert_textures.ps1`, `make_test_kit.py`.

Ванильные скрипты взяты из зеркала `BohemiaInteractive/DayZ-Script-Diff@master` (jsDelivr). Плоский список файлов на
`data.jsdelivr.com` устарел: в нём нет `4_world/entities/vehicles/components/*`. Поэтому полный список (3086 файлов)
собран обходом каталогов CDN, и все `.c` скачаны во временную папку сессии. В репозиторий они не попали.
Ссылки ниже вида `carscript.c:187` ведут в `scripts/` этого зеркала.

## Итог
- **Ошибок компиляции скриптов не найдено.** Все классы, методы, константы и enum из трёх файлов есть в зеркале с теми
  же сигнатурами. `override` стоит везде, где метод есть у родителя, и нигде больше. Имена переменных внутри функций
  не повторяются, `init.c` без конфликтов имён (подробности ниже).
- **Ошибок загрузки конфигов не найдено.** Скобки сбалансированы, внешние объявления на месте, `requiredAddons`
  настоящие, пути `CfgMods` совпадают с папками и префиксами, `CfgModels` совпадают с именами p3d. Число
  `hiddenSelections` = `Textures` = `Materials` = 17.
- **Два сценария, при которых тест срывался целиком, закрыты в `run_cycle.ps1`:** F1 и F2 в таблице.
- `check_mod.py`: `RESULT: OK (0 errors, 6 warnings)`; `rhd_check.py`: `RESULT: OK (0 errors, 1 warnings)`
  (это предупреждение про `forester_gauges_co.paa`, см. F1). Сгенерированные файлы не менялись. `build_config.py --rhd`
  выдаёт байт-в-байт закоммиченный `PBO/SUG_Forester_RHD/model.cfg`.

## Находки

| # | Файл:строка | Серьёзность | Доказательство | Что сделано |
|---|---|---|---|---|
| F1 | `PBO/SUG_Forester/vehicles/forester.p3d`, `PBO/SUG_Forester_RHD/vehicles/forester_rhd.p3d` → `SUG_Forester\data\forester_gauges_co.paa` | **BLOCKER (вероятный)** | Из 101 ссылки на файлы мода (p3d, rvmat, config) нет только этого файла. В git лежит только `textures-src/forester_gauges_co.png`. `.paa` делает `convert_textures.ps1`, а он ищет ImageToPAA лишь в `D:\Steam`, `Program Files` и реестре. В Steam-библиотеках на других дисках и в пути, который тестер передаёт через `-DayZTools`, он не ищет. Если ImageToPAA не найден, AddonBuilder встречает отсутствующую текстуру: сборка падает (как с `\dz\...` без P:) или приборы остаются без текстуры. `TESTING.md:16` обещает «тест пойдёт со старыми текстурами», но старой версии этого файла нет. | **Исправлено:** `run_cycle.ps1:149-164`, новый шаг 2b. Перед AddonBuilder он находит PNG из `textures-src` без парного `.paa` и конвертирует их через `convert_textures.ps1 -ImageToPAA <найденные DayZ Tools>\Bin\ImageToPAA\ImageToPAA.exe -Only ... -NoBackup`, в `try/catch`. Без ImageToPAA печатает WARNING. Вызов (массив в `-Only`, `Write-Error` при `Stop`, `exit 1`) проверен в pwsh на заглушке. |
| F2 | `PBO/SUG_Forester_RHD/config.cpp:22` `requiredAddons[]={"SUG_Forester","SUG_Forester_Sounds"}` + `run_cycle.ps1` | **BLOCKER (при `-SkipSounds` или упавшей сборке звука)** | `run_cycle` подключал `@SUG_Forester_RHD`, как только находил его PBO, и не проверял, есть ли `SUG_Forester_Sounds.pbo`. При `-SkipSounds` (опция есть в справке скрипта) или при неудачном `build_sounds.ps1` DayZ останавливается на старте: «Addon 'SUG_Forester_RHD' requires addon 'SUG_Forester_Sounds'». Тест теряется целиком, основной мод тоже. | **Исправлено:** `run_cycle.ps1:220-228`. RHD подключается, только если `SUG_Forester_Sounds.pbo` лежит в `testmod\@SUG_Forester\Addons`. Иначе выводится строка `RHD add-on NOT loaded ...`, и тест идёт с основным модом. |
| R1 | `SUG_Forester.c:34-38` (`m_LightsComponent`, `m_HornComponent`, `VehicleLightData`, `VehicleHornMode`, `CivilianSedanLightProfileFront/Rear`) | runtime-risk (версия игры) | Всё это есть в зеркале: `carscript.c:187-188, 229, 273`, `vehicles/components/vehiclelightscomponent.c:13,41,61`, `vehiclehorncomponent.c:1,36`, `vehiclelightprofiles/civiliansedan.c:1,17`. Это API 1.30+: в `carscript.c:289` написано «obsolete handling (since 1.30)». Ванильный `CivilianSedan` (`inheritedcars/civiliansedan.c:20-24`) делает то же самое. На DayZ старше 1.30 будет ошибка компиляции. | Код не менялся, он совпадает с ванилью. **Тестеру: DayZ и DayZ Tools должны быть обновлены до текущей версии Steam (≥ 1.30).** |
| R2 | `PBO/SUG_Forester_RHD/vehicles/forester_rhd.p3d` → `\SUG_Forester\data\*` | runtime-risk (только RHD) | В RHD-PBO своих текстур нет. При binarize AddonBuilder ищет их на `P:\SUG_Forester`. У тестера с чистым P: этой папки нет, поэтому сборка RHD может упасть. `run_cycle` это переживает: печатает NOTE про `mklink /J`, и тест идёт без RHD. Но тогда строк `SUGTEST: rhd RHD ...` не будет. | Не исправлено: это изменение диска P: тестера, его без согласия не делаем. Предложение: заранее попросить тестера выполнить один раз `mklink /J P:\SUG_Forester <папка>\forester-mod\PBO\SUG_Forester` либо принять, что RHD может не собраться. |
| R3 | `testmission/.../init.c:248-251, 90-93` | minor | `Finish()` и `Report()` обращаются к `m_Niva`, `m_NivaFull`, `m_Bare` без проверки на null. `SetVelocity`/`dBodyGetMass` принимают `notnull IEntity` (`1_core/proto/enphysics.c:104-122`). Если ванильная машина не заспавнится, функция оборвётся до `SUGTEST: DONE`/`Quit()`, и игру закроет `run_cycle` через 420 с. Логи до этого места сохранятся. Код старый, был ещё в первой версии миссии. | Не менялось: вероятность низкая, менять тестовую миссию перед прогоном не стали. |
| R4 | `PBO/SUG_Forester/vehicles/forester.p3d`: селекция `radiator` только в LOD 1/2 (кость прокси) | minor (геймплей) | `ActionFillCoolant` берёт имена селекций компонента под прицелом (`actionfillcoolant.c:62`) и сравнивает их с `GetActionCompNameCoolant()` = `"radiator"` (`carscript.c:2260`). В Geometry/View/Fire LOD селекции `radiator` нет, поэтому долить охлаждайку, скорее всего, нельзя. Для теста это не важно: `OnDebugSpawn` → `FillUpCarFluids()` и так заливает жидкости. | Не исправлено (нужна правка модели). Проверить в игре. |
| R5 | `config.cpp:1337` (`Fender_2_2.inventorySlots` → `"SUGForester_Cargo1Doors"`) | minor | У правого заднего крыла урон передаётся левой задней двери. Блок копируется генератором из ванильного `CivilianSedan` (`build_config.py:59-128`, переименование `CivSedanCargo1Doors`), значит, так же сделано и в ванили. | Не менялось. Если чинить, то post-replace в `build_config.py` и перегенерация. |
| R6 | `SUG_Forester.c:434-441` (комментарий про отсутствие `refill`) | minor | В модели теперь есть memory point `refill` и селекция `refill` в LOD Geometry/View/Fire. Поэтому fallback на `pos_fuel`/`dmgZone_fender_2_2` не срабатывает, работает ванильная логика `Transport`. Комментарий устарел, код корректен. | Не менялось. |
| R7 | `model.cfg`: кости `damper_*`, `steering_hub_*` | minor | В p3d у этих костей нет селекций, это `WARN` в `check_mod.py`. Колёса двигаются через иерархию костей. | Проверить в игре (строки `SUGTEST: damperprobe`, `selpos`). |
| R8 | `model.cfg` `IndicatorRPM/Speed/Coolant/Fuel` (`rpm`, `speed`, `coolant`, `fuel`) | minor (визуально) | Это нативные источники, в `AnimationSources` они не объявлены, как и у модов-образцов (`docs/reports/needles-research.md`). Нормировка `rpm` и смысл `coolant` не подтверждены. На загрузку не влияют. | Проверить в игре (пункт 9 в `TESTING.md`). |

## Скрипты: что именно сверено с зеркалом
- `SUG_Forester : CarScript`. Конструктор, деструктор, `EEInit`, `OnEngineStart/Stop`, `EOnPostSimulate` и прочие
  переопределения повторяют `inheritedcars/civiliansedan.c` строка в строку. Сигнатуры родителей:
  `transport.c:462-474` (fuel/refill), `transport.c:652-763` (камера, сиденья, двери, `GetSeatIndexFromDoor`),
  `transport.c:830-845` (электрика, `GetAnimSourceFromSelection`), `transport.c:412` (`IsVitalGlowPlug`),
  `car.c:224-254, 388-423` (`EngineGetRPMRedline`, `GetEnginePos`, `SetEnginePos`, `GetGearCount`, `OnEngine*`, `OnSound`),
  `carscript.c:638, 807, 2162-2177, 2243-2265, 2495-2561` (`CanReleaseAttachment`, `EOnPostSimulate`, двери, coolant,
  push, `Spawn*`/`FillUpCarFluids` = `protected`, вызываются из наследника, это допустимо),
  `entityai.c:905, 1512, 1817-1825, 1897, 3955`. Методы `object.c:382` `GetSelectionList(out TStringArray)`,
  `object.c:452-454` (`GetMemoryPointPos`, `MemoryPointExists`), `carbattery.c:3` `SLOT_ID`,
  `vehicleaniminstances.c:5` `SEDAN`, `dayzplayer.c:674-677` `VEHICLESEAT_*`, `carscript.c:1-6` `CarDoorState`,
  `constants.c:856, 909`.
- `SUG_Forester_RHD extends SUG_Forester`: пять `override` (`CrewCanGetThrough`, `GetDoorSelectionNameFromSeatPos`,
  `GetDoorInvSlotNameFromSeatPos`, `CanReachDoorsFromSeat`, `GetSeatIndexFromDoor`). У всех есть родитель, все
  публичные, у всех есть `return` на каждом пути. Вызывающие их ванильные экшены (`actiongetintransport.c:54`,
  `actioncardoors.c:36-44`, `actioncardoorsoutside.c:46-47`) получают согласованные пары «сиденье ↔ дверь».
- `init.c`: используются `world.c:46` `SetDate`, `game.c:449-703` (`ConfigGetText(out string)`, `ConfigGetFloat`,
  `ConfigIsExisting`, `ConfigGetTextArray`, `CreateObjectEx`), `enphysics.c:64-122`, `activestate.c` `ACTIVE`,
  `car.c:300-363` (`WheelGetPositionLS`, `WheelGetDirection`, `WheelCount`, `GetFluidFraction(CarFluid)`),
  `transport.c:178, 203` (`CrewSize`, `proto void CrewTransform(int, out vector mat[4])`), `object.c:864`
  `GetSelectionPositionMS`, `enconvert.c:284` `vector.Dot`, `missionserver.c:540` `StartingEquipSetup`.
  Конкатенация `string + bool` допустима: ваниль делает так же в `fence.c:321`.
  `string selbase[] = {...}` взят из первой версии миссии, `vector m[4]` используется ровно как ванильный `out vector mat[4]`.
- Конфликты имён в `init.c` после правок нескольких авторов: 12 методов с разными именами, 6 полей `m_*`. Локальные
  имена внутри каждой функции не повторяются: `Report` — `i/s/src/pt/q`, `ReportChecks` — `nn/ss/px`,
  `DirProbe` — `p/i/wd/m`, `SeatProbe` — `m/s/k`. Повторяющиеся `selbase`/`q` и `pts` живут в разных функциях.
  Дублирующихся хелперов нет: `DirProbe` и `SeatProbe` вызываются и для LHD, и для RHD.

## Конфиги: что проверено
- `CfgPatches`: `SUG_Forester` ← `DZ_Data, DZ_Scripts, DZ_Vehicles_Wheeled, DZ_Vehicles_Parts`;
  `SUG_Forester_Sounds` ← `SUG_Forester, DZ_Sounds_Effects` (обоснование в `docs/reports/sounds.md`);
  `SUG_Forester_RHD` ← `SUG_Forester, SUG_Forester_Sounds` (см. F2).
- `CfgMods`: `SUG_Forester/scripts/4_World` и `SUG_Forester_RHD/scripts/4_World` совпадают с папками и `$PBOPREFIX$`.
  `dependencies[]={"World"}`. Имена классов `CfgMods` разные. Аддон звука скриптов не содержит.
- Наследование: `class CarScript: Car` (внешние `Crew`, `SimulationModule/Axles/.../Wheels`, `AnimationSources`),
  `CarWheel/CarDoor: Inventory_Base`, `ProxyVehiclePart`. Патч звука `class SUG_Forester: CarScript` указывает того же
  родителя. В RHD только `class SUG_Forester;` и новый класс, ничего чужого он не переопределяет.
- Модели: `model="\SUG_Forester_RHD\vehicles\forester_rhd.p3d"` ↔ `CfgModels forester_rhd`; `forester`, двери,
  капот, багажник, колёса ↔ классы `CfgModels` в основном `model.cfg`.
- Анимации ↔ источники: `damper_*` — user в config; `DoorsCargo1/2` — в config; `DoorsDriver/CoDriver/Hood/Trunk`
  наследуются от `CarScript` (как у ванильного седана, чей блок копирует генератор); `turnFront*`, `wheel*`, `rpm`,
  `speed`, `coolant`, `fuel` — движковые. Все оси `model.cfg` есть в Memory LOD обеих моделей. `hiddenSelections`
  (17) есть в LOD 0 и в `sections`. `componentNames` и `memoryPoints` зон урона есть в Fire Geometry / Memory.
  `seat_con_1_1..2_2` есть.
- Ключи `stringtable`: все `$STR_`/`#STR_` из обоих конфигов присутствуют (проверено `check_mod.py`, ключи RHD — вручную).

## run_cycle.ps1 / make_test_kit.py
- Все `.ps1` разбираются без ошибок (`Parser.ParseFile`, pwsh 7). Синтаксиса только для PS7 нет (`??`, `?.`, `&&`,
  тернарного оператора), так что подходит и Windows PowerShell 5.1 из `RUN_TEST.bat`. У `run_cycle.ps1` BOM и CRLF сохранены.
- `make_test_kit.py` собирает архив (105 файлов, 12.9 МБ), отсутствующих файлов нет.
- Если у тестера есть Python и `P:\DZ\vehicles\wheeled\config.cpp`, `run_cycle` перегенерирует `config.cpp`, rvmat
  и `stringtable` из его ванили. Без этого используется закоммиченный `config.cpp`.

## Что можно проверить только в игре
1. Версия DayZ / DayZ Tools ≥ 1.30 (R1). Заголовок окна «Compile error» или `SCRIPT (E)` в `script_*.log` говорит об обратном.
2. Собралась ли текстура приборов: строка `textures : ...` в выводе `run_cycle`, `build ok : True`, приборы в игре не белые (F1).
3. Собрался и подключился ли RHD: `build rhd : True`, `mods : ...;...@SUG_Forester_RHD`, строки `SUGTEST: rhd RHD ...` (R2, F2).
4. `SUGTEST: sounds filter N` > 0 и нет `MISSING soundset`.
5. `SUGTEST: cfg src user` (`DoorsDriver` наследуется от `CarScript`), фазы дверей и `doorstate`.
6. Подвеска: `damperprobe` даёт сдвиг Y около +0.223, `selpos` BEFORE/AFTER (R7).
7. Стрелки приборов: направление и нормировка `rpm`/`speed`/`coolant`/`fuel` (R8). Сейчас `GetAnimationPhase` при
   заглушенном моторе показывает 0.
8. Посадка: в RHD водитель садится через правую дверь (`canGetThrough seat0 1 seat1 0`), `IsAreaAtDoorFree` на
   машине масштаба 1.8.
9. Заправка у `refill` (дистанция 2.7 м) и долив охлаждающей жидкости (R4).
10. Фары: `light_left/right(_dir)` и `light_reverse` есть в модели. Включается ли свет и меняются ли материалы по
    индексам `SELECTION_ID_*` (0..8 = порядок `hiddenSelections`).
