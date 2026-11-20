# Отчёт потока gameplay (скрипт + SimulationModule)

> **Обновление 2026-11-20 (ветка `forester/scale`):** модель приведена к реальному размеру (×0.5586), колесо в игре
> 0.3537 м (215/70R16, подогнано к аркам). Числа «0.589», «7.88», ход подвески, `wheelHubRadius`, камера и дистанции
> заправки ниже относятся к модели 1.8×. Новые значения и таблица «было → стало»: `docs/reports/model.md`, раздел
> «Реальный размер, ступицы и колёса». Главная пара теперь 4.732 = 4.444 × 0.3537 / 0.3322: скорости по передачам те же.

Ветка `forester/gameplay`, 2026-11-19. **В игре ничего не проверено** (в контейнере нет DayZ / DayZ Tools).
`python3 -I forester-mod/scripts/check_mod.py` → `RESULT: OK (0 errors, 6 warnings)` (те же 6 предупреждений model.cfg, что и до правок).

Источник ванильных скриптов: BohemiaInteractive/DayZ-Script-Diff, ветка master (raw.githubusercontent.com), файлы:
`scripts/3_game/vehicles/car.c`, `scripts/3_game/vehicles/transport.c`, `scripts/3_game/entities/object.c`,
`scripts/3_game/entities/entityai.c`, `scripts/1_core/proto/enentity.c`, `scripts/4_world/entities/vehicles/carscript.c`,
`scripts/4_world/entities/vehicles/inheritedcars/{civiliansedan,offroadhatchback,sedan_02,hatchback_02,offroad_02,truck_01_base,van_01}.c`,
`scripts/4_world/entities/manbase/dayzplayer/dayzplayercameravehicles.c`,
`scripts/4_world/classes/useractionscomponent/actions/continuous/vehicles/actionfill{fuel,coolant,oil,brakes}.c`.
Ничего ванильного в репозиторий не скопировано.

## Что изменено

| # | Файл | Изменение | Почему (доказательство) |
|---|---|---|---|
| 1 | `SUG_Forester.c` | `SetEnginePos("0 1.0 -1.2")` → `"0 1.29 -2.46"` | = memory point `ptcenginepos` (см. раздел 1) |
| 2 | `SUG_Forester.c` | камера 3-го лица: `GetTransportCameraDistance` 5.5 → 8.1, новый `GetTransportCameraOffset` `"0 2.34 0"` (по умолчанию `"0 1.3 0"`) | раздел 2.3 |
| 3 | `SUG_Forester.c` | заправка: `GetRefillPointPosWS`, `GetActionCompNameFuel`, `GetActionDistanceFuel` 1.5 → 2.7, `GetActionDistanceCoolant` 2.0 → 3.6 | заправка была невозможна, раздел 2.2 |
| 4 | `SUG_Forester.c` | диагностика `SUGTEST: gameplay ...` в `EEInit` под `#ifdef DIAG_DEVELOPER`; комментарии [S]/[C]/[S+C] у каждого метода | для теста у владельца |
| 5 | `build_config.py` + `config.cpp` | КПП реальная SF5 5MT, задняя 3.416, `CentralDifferential ratio` 1.5 → 1.0, мосты 3.9 → 7.88 | раздел 3, `docs/physics-analysis.md` |
| 6 | `build_config.py` + `config.cpp` | `SUG_Forester_Wheel radiusByDamage[]` `{0,0.589,0.52,0.52,...}` → `{0,0.589,0.3,0.52,...}` | ошибка масштабирования, раздел 4 |
| 7 | `build_config.py` + `config.cpp` | `SUG_Forester_Wheel_Ruined descriptionShort="$STR_SUG_Forester_Wheel_Ruined1"` | задача 4 |

Синхронность генератора и `config.cpp` проверена скриптом: шаблон `sim = '''...'''` из `build_config.py` побайтно равен
блоку `SimulationModule` в `config.cpp` (после приведения CRLF→LF); фрагмент генератора для убитого колеса, выполненный на
«ванильном» варианте блока, даёт ровно закоммиченный блок; строка `radiusByDamage` из генератора есть в `config.cpp`.
Сам `build_config.py` целиком здесь не запускался (нет `P:\DZ\vehicles\wheeled\config.cpp`).

## 1. SetEnginePos (задача 1)

- `Car.SetEnginePos(vector pos)` — `proto native`, комментарий в `car.c`: «Override the position of engine (model space)»;
  `GetEnginePos()` — «Get actual position of engine (model space)».
- В скриптах `GetEnginePos()` используется в одном месте: `CarScript.HandleEngineSound()` (внутри `#ifndef SERVER` / `#ifndef NO_GUI`,
  т.е. **только клиент**): звуки запуска / неудачного запуска / остановки создаются `EffectSound` с `SetParent(this)` и
  `SetLocalPosition(GetEnginePos())`. Что ещё движок делает с этой позицией внутри (C++), из скриптов не видно — **не проверено**.
- Утопление двигателя считается НЕ по ней, а по memory point `drown_engine` (`GetEnginePosWS()` → `m_DrownEnginePos`), дым — по `ptcEnginePos`,
  урон зоны — `dmgZone_engine`. Все три точки в модели есть.
- Старое значение `0 1.0 -1.2` лежало за осью капота (z=-1.30), т.е. на уровне торпедо: звук запуска шёл из салона,
  на 1.26 м позади мотора. Новое = `ptcenginepos` (0, 1.29, -2.46), центр моторного отсека (передняя ось z=-2.26).
- Эффект: звук стартера/заглушения слышен от капота. На физику по скриптам не влияет.

### ВАЖНО: возможное расхождение направления «вперёд» (для потока model и владельца)
Ванильные значения: CivilianSedan `"0 0.7 1.6"`, OffroadHatchback (Нива) `"0 0.7 1.2"`, Sedan_02 (Шкода 120, **мотор сзади**)
`"0 0.7 -1.7"`. То есть у ванильных моделей перед = **+Z**. В нашей модели перед = **-Z** (фары, капот, `ptcenginepos` при z<0),
водитель +X. Это та же машина, повёрнутая на 180°. Если движок считает «вперёд» = +Z модели, то по W Forester поедет багажником
вперёд, а подруливать будут задние колёса. README утверждает обратное («Vehicle front is -Z in DayZ models»), но в
репозитории нет доказательства. Тестовая миссия уже печатает `SUGTEST: NIVA pos_driver ... light_left ...`:
**если у Нивы `light_left` с z > 0, то ваниль смотрит в +Z и модель Forester развёрнута.** Это вне моих файлов
(чинится в `build_assets.py` поворотом модели на 180° вокруг Y + все memory points), я ничего не менял. Значение
`SetEnginePos` верно в любом случае: оно описывает, где мотор у этой модели.

## 2. Ревью SUG_Forester.c против ванильных CivilianSedan.c и CarScript (задача 2)

### 2.1 Сверка
Скрипт был построчно сравнён с ванильным `civiliansedan.c` (после замены имён слотов/классов). Отличия до правок: только
`SetEnginePos`, дистанция камеры 5.5 (у седана 4.5), нет `CanManipulateSpareWheel`, одно запасное колесо в багажнике вместо двух.

- Все override существуют в ванили с теми же сигнатурами: `EEInit` (EntityAI), `NeedElectricitySourceDevice`,
  `GetElectricitySourceDevice`, `GetElectricitySourceDeviceType`, `GetAnimInstance`, `GetTransportCameraDistance`,
  `GetTransportCameraOffset`, `GetSeatAnimationType`, `CrewCanGetThrough`, `CanReachSeatFromSeat`, `CanReachDoorsFromSeat`,
  `GetAnimSourceFromSelection`, `IsVitalGlowPlug`, `GetActionCompNameFuel`, `GetActionDistanceFuel`, `GetRefillPointPosWS` (Transport);
  `OnEngineStart/Stop`, `EOnPostSimulate`, `CanReleaseAttachment`, `GetCarDoorsState`, `GetDoorSelectionNameFromSeatPos`,
  `GetDoorInvSlotNameFromSeatPos`, `OnSound`, `GetPushForceCoefficientMultiplier`, `GetActionDistanceCoolant` (CarScript);
  `CanDisplayAttachmentCategory`, `CanDisplayCargo`, `OnDebugSpawn` (EntityAI). Сменившихся сигнатур нет.
- Устаревшее: `m_CarHornShortSoundName / m_CarHornLongSoundName` по-прежнему объявлены в CarScript (раздел «deprecated»),
  ванильный седан их тоже заполняет; оставлено как в ванили. `CivilianSedanLightProfileFront/Rear` используются ванильным
  седаном; по README скрипт компилируется в DayZDiag 1.30.
- `CanManipulateSpareWheel` не нужен: слот запаски удалён генератором, CarScript вызывает его только для `wheel_spare_1/2`.
- Двери / капот / багажник: имена слотов `SUGForester_*`, источники анимации `Doors*`, селекции `doors_*` согласованы
  между скриптом, `config.cpp` (CfgSlots, attachments, AnimationSources) и `model.cfg`.
- Места: 0 водитель (`pos_driver` x=+0.73, ось двери +1.61), 1 пассажир (x=-0.71, ось -1.63), 2 cargo1 зад-лево (x=+0.79, ось +1.59),
  3 cargo2 зад-право (x=-0.85, ось -1.61). `GetSeatAnimationType` 2→PASSENGER_L, 3→PASSENGER_R, `Crew Cargo1/2` в config
  ссылаются на `pos_cargo1/2`. Всё согласовано (при условии «перед = -Z, LHD», см. предупреждение выше).
- `OnSound` использует зоны `WindowFront` / `WindowBack` — такие `DamageZones` в config.cpp есть.
- `EOnPostSimulate` без `super`: в CarScript этот метод делает много (урон от столкновений `CheckContactCache`, утечки, остановку
  мотора без топлива, урон на отсечке). Но **все** ванильные машины (седан, Нива, Sedan_02, Hatchback_02, Offroad_02, Truck_01, Van_01)
  переопределяют его точно так же без `super`, а в IEntity метод объявлен как `event`. Как движок вызывает event-методы по иерархии,
  не задокументировано, поэтому оставлено идентично ванили (добавление `super` может удвоить логику). Отмечено в коде.

### 2.2 Найденная ошибка: заправка была невозможна
- `Transport()` берёт точку горловины из memory point **`refill`** (`m_fuelPos`), иначе `"0 0 0"`.
- `ActionFillFuel` требует, чтобы у компонента, на который смотрит игрок, была селекция `GetActionCompNameFuel()` = **`"refill"`**,
  и чтобы игрок был ближе `GetActionDistanceFuel()` = 1.5 м к этой точке.
- В forester.p3d нет ни memory point `refill`, ни селекции `refill` (горловина названа `pos_fuel`, её ни один ванильный скрипт не читает).
  Плюс `pos_fuel` на высоте 1.62 м: даже с правильным именем ноги игрока не бывают ближе 1.5 м.
- Исправление в скрипте (временное, до правки модели): если `refill` нет, точка = `pos_fuel`, компонент = селекция
  `dmgZone_fender_2_2` (правое заднее крыло, внутри него лежит `pos_fuel`; есть в View и Fire Geometry), дистанция 2.7 м (1.5 × 1.8).
  Как только в модели появится memory point `refill`, используется ванильное поведение.
  Регистр имени селекции после бинаризации неизвестен, поэтому имя берётся из `GetSelectionList()` без учёта регистра
  (`// TODO verify`).
- Охлаждающая жидкость: `ActionFillCoolant` мерит расстояние от `ptcCoolantPos` (0, 1.39, -2.76) до ног, лимит 2.0 м.
  Спереди по центру выходит ~1.8 м (на грани), сбоку 2.3 м (нельзя). Лимит увеличен до 3.6 (2.0 × 1.8).
- **Для потока model (правильное решение):** добавить memory point `refill` (на месте `pos_fuel`) и маленький выпуклый
  компонент с селекцией `refill` в View Geometry и Fire Geometry у лючка. Тогда скриптовый обходной путь отключится сам.
- Масло/тормозная жидкость (`carradiator`) — как у ванили, не трогал.

### 2.3 Камера 3-го лица
`DayZPlayerCamera3rdPersonVehicle` вращает камеру на расстоянии `GetTransportCameraDistance()` вокруг
`origin + GetTransportCameraOffset()` (по умолчанию `"0 1.3 0"`). У модели `autocenter=0` (build_assets.py), начало координат на земле,
крыша на y=2.64, длина ~7.4 м. При опоре 1.3 м камера смотрит в середину задней двери. Значения ванильного седана (4.5 / 1.3)
умножены на масштаб модели 1.8: 8.1 / 2.34. Это визуальная настройка: если не понравится, откат в таблице.

### 2.4 Где что выполняется (клиент / сервер)
| Код | Где |
|---|---|
| конструктор (звуки, свет, гудок, `SetEnginePos`) | оба |
| `EEInit`: создание источника тепла (печка) | сервер / оффлайн; сама функция вызывается на обоих |
| `OnEngineStart/Stop`: включение печки | сервер / оффлайн |
| `EOnPostSimulate`: обновление печки | сервер / оффлайн |
| `HandleEngineSound` (ваниль, использует `GetEnginePos`) | только клиент |
| `GetTransportCameraDistance/Offset` | только клиент |
| `OnSound` (контроллер дверей для звука) | только клиент |
| двери/места/инвентарь (`GetCarDoorsState`, `CrewCanGetThrough`, `CanRelease...`, `CanDisplay...`, `CanReach...`) | оба, должны совпадать |
| заправка (`GetRefillPointPosWS`, `GetActionCompNameFuel`, дистанции) | оба (условие действия проверяется на клиенте и сервере) |
| `OnDebugSpawn` | сервер / оффлайн (создаёт предметы) |
| `SUGTEST: gameplay ...` | там, где определён `DIAG_DEVELOPER` (DayZDiag) |

## 3. Физика (задача 3)
Подробно: `docs/physics-analysis.md` (таблицы для текущего конфига в двух трактовках, реального SF5 и нового конфига).

- Как DayZ складывает центральный и мостовой дифференциалы, **не найдено ни в одном доступном источнике** (ванильные скрипты: у `Car` нет
  API дифференциалов; stardz wiki: только старые `transmissionRatio`, единицы не подтверждены; BI wiki недоступна).
  Посчитаны обе трактовки: M (перемножение) и A (центральный только делит момент).
- Текущий конфиг: на 6800 об/мин 1-я 81 км/ч (M) или 121 км/ч (A); 6-я 323 / 484 км/ч. Реальный SF5: 55 / 98 / 140 / 197 / 260 км/ч.
  Колесо модели в 1.773 раза больше реального, передачи на это не пересчитаны.
- Применено: реальная 5MT, `CentralDifferential ratio=1.0` (итог = кпп × мост в обеих трактовках), мосты 7.88 = 4.444 × 0.589/0.3322.
  Скорости по передачам теперь равны реальному SF5. Тяга на колёсах на 29% выше реальной из-за `torqueCurve` (400 Нм против 309).
- Не применено (предложения B/B2/C/D/E в physics-analysis.md): реальная кривая момента, альтернативный мост, угол руля
  (нужен синхронный `model.cfg`), эксперимент для выяснения трактовки, другая дистанция камеры.

## 4. Конфиг колёс (задача 4 + найденное)
- `SUG_Forester_Wheel_Ruined` получил `descriptionShort="$STR_SUG_Forester_Wheel_Ruined1"` (ключ есть в stringtable.csv:
  «A ruined wheel.» / «Убитое колесо.»). Раньше наследовал описание целого колеса. В генераторе вставляется после `displayName`,
  только если в ванильном блоке нет своего `descriptionShort`.
- `radiusByDamage[]` — пары (урон, радиус). Ваниль: `{0,0.34, 0.3,0.3, 0.9998,0.25, 0.9999,0.2}`. Генератор при масштабировании
  радиусов умножил и **порог урона** 0.3 → 0.52. Исправлено на `{0,0.589, 0.3,0.52, 0.9998,0.43, 0.9999,0.35}`.
  (Трактовка «пары урон/радиус» выведена из ванильных чисел 0.9998/0.9999, документа нет.)

## 5. Что не проверено
1. Всё в игре.
2. Как движок использует `CentralDifferential ratio` (обойдено значением 1.0, но не проверено, что 1.0 допустимо: ожидаю, что да).
3. Единицы `torqueCurve` (Нм предполагается).
4. Нативное использование `SetEnginePos` кроме звука запуска.
5. Семантика `event`-метода `EOnPostSimulate` (оставлено как в ванили).
6. Регистр имён селекций, которые возвращает `GetActionComponentNameList` (`// TODO verify` в `GetActionCompNameFuel`).
7. Определён ли `DIAG_DEVELOPER` в DayZDiag (если строк `SUGTEST: gameplay` нет, это не ошибка, а отсутствие define).
8. Направление «вперёд» модели (раздел 1).
9. Камера (вкусовое).

## 6. Тесты в игре
1. `powershell -File forester-mod\scripts\run_cycle.ps1 -SkipAssets`. Ожидаю:
   - нет `SCRIPT (E)` / `Can't compile`; в RPT нет `No entry ... SimulationModule` и ошибок про `SUG_Forester_Wheel_Ruined`;
   - `SUGTEST: gameplay enginePos <0, 1.29, -2.46> gears N redline 6800` (N = 5, или 7 если движок считает R и N);
   - `SUGTEST: gameplay refill memPoint 0 pos_fuel 1 fuelComp 'dmgZone_fender_2_2' fuelDist 2.7`
     (bool может печататься как 0/1 или false/true; регистр в `fuelComp` — то, что нужно для TODO 6);
   - старые строки `SUGTEST: NIVA ... light_left ...` и `SUGTEST: mem light_left ...`: сравнить знак Z (раздел 1).
2. Вождение (DayZDiag с игроком, машина через `OnDebugSpawn`): на ровной дороге разогнаться на каждой передаче до отсечки
   и записать спидометр. Ожидаемо ≈ 55 / 98 / 140 / 197 км/ч, на 5-й максималка ~210–225 км/ч (упор в воздух).
   При старте на 1-й в пол возможна пробуксовка (ожидаемо). Если цифры в ~1.5 раза меньше или больше — сообщить: значит
   центральный дифференциал/мост работают не так, как предполагалось.
3. Главное: едет ли машина капотом вперёд и поворачивают ли передние колёса.
4. Звук: стоя у капота, завести машину: звук стартера должен идти спереди, не из салона.
5. Камера: сесть водителем, 3-е лицо: дорога впереди видна поверх крыши, камера не внутри кузова.
6. Заправка: канистра бензина в руках, встать у правого заднего крыла (сторона пассажира, над задним колесом), смотреть на крыло:
   должно появиться действие заправки. Если нет — прислать строку `SUGTEST: gameplay refill ...`.
7. Охлаждающая жидкость: открыть капот, бутылка воды, смотреть на радиатор спереди и сбоку: действие должно быть.
8. Инвентарь: осмотреть `SUG_Forester_Wheel_Ruined` — описание «Убитое колесо.».

## 7. Откат
| Что | Новое | Старое |
|---|---|---|
| `SetEnginePos` | `"0 1.29 -2.46"` | `"0 1.0 -1.2"` |
| `GetTransportCameraDistance` | 8.1 | 5.5 |
| `GetTransportCameraOffset` | `"0 2.34 0"` | (не было, ваниль `"0 1.3 0"`): удалить метод |
| `GetActionDistanceFuel` | 2.7 | (не было, ваниль 1.5): удалить метод |
| `GetActionDistanceCoolant` | 3.6 | (не было, ваниль 2.0): удалить метод |
| `GetRefillPointPosWS`, `GetActionCompNameFuel` | fallback на `pos_fuel` / `dmgZone_fender_2_2` | (не было): удалить методы и `m_SUGFuelCompName` |
| `Gearbox reverse` | 3.416 | 3.526 |
| `Gearbox ratios[]` | {3.454,1.947,1.366,0.972,0.738} | {3.2,2.1,1.5,1.15,0.95,0.8} |
| `CentralDifferential ratio` | 1.0 | 1.5 |
| `Front/Rear Differential ratio` | 7.88 | 3.9 |
| `SUG_Forester_Wheel radiusByDamage[]` | {0,0.589,0.3,0.52,0.9998,0.43,0.9999,0.35} | {0,0.589,0.52,0.52,0.9998,0.43,0.9999,0.35} |
| `SUG_Forester_Wheel_Ruined descriptionShort` | `$STR_SUG_Forester_Wheel_Ruined1` | (не было) |

Конфиг откатывать одновременно в `build_config.py` и `config.cpp`.

## 8. Для других потоков
- **model:** memory point + селекция `refill` (раздел 2.2); проверить направление «вперёд» (раздел 1); при изменении угла руля
  (предложение C) синхронно `model.cfg steering_hub_*`.
- **sounds:** звуки запуска/остановки теперь позиционируются у капота (`GetEnginePos`).
