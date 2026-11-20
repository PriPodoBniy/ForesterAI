# Отчёт потока model (ветка `forester/model`)

Все изменения **не проверены в игре** (здесь Linux без DayZ и DayZ Tools). Проверено только то, что можно проверить
офлайн: пересборка моделей байт-в-байт, `check_mod.py` = `RESULT: OK`, сверка генератора `build_config.py` с
закоммиченным `model.cfg` (текст совпадает символ в символ), разбор уже собранного бинарного PBO 0.2.

## Коротко

| # | Что | Итог | Уверенность |
|---|-----|------|-------------|
| 1 | `PHYSICS (W): Proxy with name 'SUGForester_Wheel_x_x' was not found in FireGeometry` | Найдена вероятная причина в собранной модели. Исправлено в `model.cfg`, коммит `c3cefc7` | Доказательства есть, в игре не проверено |
| 1b | Не хватает `CfgNonAIVehicles` (связь «модель прокси → слот») | **Не исправлено**: это `config.cpp`, файл не мой. Готовый блок ниже | Есть во всех трёх рабочих модах-образцах |
| 2 | Амортизаторы (`damper_X_Y`) | Найден реальный дефект: binarize записал смещения 0, подвеска визуально стояла. Исправлено, коммит `5e3033b` | Доказано по собранному PBO |
| 2b | Пустые кости `damper_*` и `steering_hub_*` | Binarize их **сохраняет** вместе с иерархией. Геометрию не трогал | Структура проверена, поведение в игре нет |
| 3 | Shadow LOD | **Не строил**: не обосновано, риск артефактов. Объяснение ниже | — |
| 4 | Масштаб 1:1 | Только анализ и чек-лист, ничего не применено | — |
| + | Модель колеса | Набор LOD как у рабочих модов (Memory, View Geometry, масса 20 кг), коммит `c4b23a2` | Приведение к образцам, не исправление ошибки |
| + | `mlod_dump.py` | Умеет читать собранный PBO/ODOL и показывает, что реально записал binarize, коммит `ff773fe` | — |

Коммиты (ветка `forester/model`):
- `5e3033b` model: give damper animations a 1 m memory axis (binarize wrote zero offsets)
- `c4b23a2` model: wheel proxy LOD set like working community wheels (Memory, ViewGeo, mass)
- `c3cefc7` model.cfg: drop slot-named wheel bones so wheel proxies bind to wheel_X_Y
- `ff773fe` mlod_dump: read the built PBO/ODOL to show what binarize wrote
- плюс коммит с этим отчётом

## Источники и как я их использовал

- **Собранный PBO из репозитория** `forester-mod/build-0.2/SUG_Forester.pbo` (AddonBuilder + binarize, ODOL v56).
  Это главный источник: показывает, что binarize **на самом деле** сделал с нашим `model.cfg` и p3d.
  Разобрал его своим кодом, теперь это режим `mlod_dump.py`.
- **Два выпущенных мода с машинами для DayZ с исходными MLOD-моделями** (сравнивал структуру LOD и прокси, их config/model.cfg):
  - Land Rover Defender: https://github.com/Jordan447/LandRoverDayZSA (`Nehr_ChisPBacon/vehicle/land rover defender/`)
  - TrailTester / Bruiser: https://github.com/Spurgurgle/trailbruiser (`TrailTester/vehicles/trailtester/`)
  - Плюс config УАЗа из DayZ Expansion: https://github.com/salutesh/DayZ-Expansion-Scripts/blob/master/DayZExpansion/Vehicles/Ground/UAZ/config.cpp
- **PMC Editing Wiki, «How to animate a model»** (про `offset0`):
  https://pmc.editing.wiki/doku.php?id=arma:howto_animate_model. Цитата: «Distance is calculated by the
  distance of axis' vertices. If the have a distance of 1m and you are using offset0 = 1, the bone will be moved by 1m».
- **StarDZ DayZ Modding Wiki, 3D Models** (таблица LOD; Shadow для машин в колонке «рекомендуемые», не «обязательные»):
  https://stardz-team.github.io/DayZ-Modding-Wiki/en/04-file-formats/02-models
- **BI wiki DayZ:Vehicle_Configuration**: https://community.bistudio.com/wiki/DayZ:Vehicle_Configuration.
  Отсюда отдаёт 403 (Cloudflare), архив тоже недоступен. Фразу «Inside the fire geometry LOD there must be a proxy
  object placed with the correct name of the wheel slot so the simulation can attach a wheel and suspension to that
  position» видел только в выдаче поиска и в цитате в Knowledge Pack ниже. Сам текст страницы **не читал**.
- **DayZ-Modding-Knowledge-Pack** (сторонний, во многом собран с помощью ИИ, поэтому только как подтверждение):
  https://github.com/willy92wins/DayZ-Modding-Knowledge-Pack. Файлы
  `skills/dayz-vehicles/references/vehicle-structural-parity.md` (там дословно разобрано наше же предупреждение для
  `CivSedanWheel_1_1`, с проверкой в игре) и `skills/dayz-model-pipeline/references/config-and-packing.md` (про
  `CfgNonAIVehicles`).

## Задача 1: предупреждение про прокси колёс в FireGeometry

### Что нашёл (доказательства)

1. **В MLOD прокси колёс во всех LOD устроены правильно**: треугольник `proxy:\SUG_Forester\vehicles\forester_wheel.00N`
   + выделение `wheel_X_Y` есть в LOD0/LOD1, View Geometry и Fire Geometry. Ориентация треугольника такая же, как в
   TrailTester. Путь без `.p3d`, как у рабочих модов. Строчные дубли `sugforester_wheel_x_y` ни при чём: у рабочих
   модов на прокси колеса **вообще нет** выделения с именем слота, только `wheel_X_Y`.
2. **Причина видна в собранном PBO.** Разбор ODOL `forester.p3d` из `build-0.2/SUG_Forester.pbo`: в скелете
   есть кости `sugforester_wheel_X_Y` (дочерние к `wheel_X_Y`). Их добавлял `model.cfg`:
   `"SUGForester_Wheel_1_1","wheel_1_1"`. Треугольник прокси колеса входит в две кости сразу, и binarize
   привязал его к дочерней. В итоге **все прокси колёс (визуальные LOD, View и Fire Geometry) сидят на кости
   `sugforester_wheel_X_Y`, а не на `wheel_X_Y`**:
   ```
   \sug_forester\vehicles\forester_wheel.001 at (1.228,0.589,-2.260) bone=sugforester_wheel_1_1
   \sug_forester\vehicles\forester_door_1_1.001 at (1.349,1.536,-0.423) bone=doors_driver
   ```
   Двери сидят на своих костях `doors_*`, и для них предупреждения нет. Слот колеса в `CfgSlots` указывает
   `selection="wheel_X_Y"`, а у слотов дверей `selection` нет.
3. В рабочих модах (Land Rover, TrailTester) прокси колёс в FireGeometry несут только `wheel_X_Y`, и отдельной кости
   с именем слота в скелете нет.
4. Knowledge Pack описывает ровно наше предупреждение (`PHYSICS (W): Proxy with name 'CivSedanWheel_1_1'..'2_2' was not
   found in FireGeometry of the shape`). Там оно ушло в игре после того, как прокси колеса привязали к кости `wheel_X_Y`.

### Что сделал (минимальная правка, коммит `c3cefc7`)

Убрал из `CfgSkeletons` четыре кости `"SUGForester_Wheel_X_Y","wheel_X_Y"`. Правка одинаковая в
`PBO/SUG_Forester/model.cfg` и в шаблоне `build_config.py`. Модели **не менялись**: выделения `SUGForester_Wheel_X_Y`
остались в p3d как обычные выделения без кости. У TrailTester в View Geometry тоже есть выделения
`TrailTesterWheel_X_Y`, а в его скелете таких костей нет. Их требует `check_mod.py`. Колесо после
правки сидит прямо на `wheel_X_Y`, а это та же кость, что была родителем, поэтому визуально ничего не меняется.

Предложенный эксперимент со строчными дублями в View/Fire Geometry **не применял**: доказательства указывают в
другую сторону. Добавлять ещё выделений с именем слота бессмысленно, у рабочих моделей их нет совсем.

**Гипотеза, не доказано:** движок ищет прокси для слота колеса по цепочке «слот → `CfgSlots.selection` (`wheel_X_Y`) →
прокси на кости `wheel_X_Y` в FireGeometry». Это вывод из пунктов 2–4, кода движка я не видел.

### Что осталось и не моё: `CfgNonAIVehicles` (важно)

В `config.cpp` (и в `config.bin` собранного PBO) **нет класса `CfgNonAIVehicles`**. Он есть во всех трёх модах-образцах
(Land Rover, TrailTester, УАЗ Expansion). Там класс `Proxy<имя файла модели>` связывает модель прокси со списком
слотов. По Knowledge Pack (правило 14 и `config-and-packing.md`): без этой записи вложение логически
присоединено, **но не рисуется на машине**, а имя класса должно быть `Proxy` + имя p3d без расширения. Если в игре колёса,
двери, капот или багажник висят в инвентаре, но не видны на кузове, причина почти наверняка здесь. Блок для владельца
`config.cpp` и генератора (поток gameplay/release или координатор). Я этот файл не трогал:

```cpp
class CfgNonAIVehicles
{
	class ProxyVehiclePart;   // в ванили объявлен (так делает Expansion); проверить: в P:\DZ\vehicles\wheeled\config.cpp есть "class ProxyVehiclePart"
	class ProxyForester_wheel: ProxyVehiclePart
	{
		model="\SUG_Forester\vehicles\forester_wheel.p3d";
		inventorySlot[]={"SUGForester_Wheel_1_1","SUGForester_Wheel_1_2","SUGForester_Wheel_2_1","SUGForester_Wheel_2_2"};
	};
	class ProxyForester_wheel_destroyed: ProxyVehiclePart
	{
		model="\SUG_Forester\vehicles\forester_wheel_destroyed.p3d";
		inventorySlot[]={"SUGForester_Wheel_1_1","SUGForester_Wheel_1_2","SUGForester_Wheel_2_1","SUGForester_Wheel_2_2"};
	};
	class ProxyForester_door_1_1: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_door_1_1.p3d"; inventorySlot="SUGForester_DriverDoors"; };
	class ProxyForester_door_2_1: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_door_2_1.p3d"; inventorySlot="SUGForester_CoDriverDoors"; };
	class ProxyForester_door_1_2: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_door_1_2.p3d"; inventorySlot="SUGForester_Cargo1Doors"; };
	class ProxyForester_door_2_2: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_door_2_2.p3d"; inventorySlot="SUGForester_Cargo2Doors"; };
	class ProxyForester_hood: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_hood.p3d"; inventorySlot="SUGForester_Hood"; };
	class ProxyForester_trunk: ProxyVehiclePart { model="\SUG_Forester\vehicles\forester_trunk.p3d"; inventorySlot="SUGForester_Trunk"; };
};
```
Если `ProxyVehiclePart` в ванили не окажется, можно сделать как Land Rover / TrailTester: `class ProxyAttachment;`
и свой `class ProxyVehiclePart: ProxyAttachment { scope=2; simulation="ProxyInventory"; autocenter=0; animated=0; shadow=1; reversed=0; };`.
Но тогда класс, возможно, переопределяется поверх ванильного: лучше дать ему своё имя (например `SUG_ProxyVehiclePart`).

### Модель колеса (коммит `c4b23a2`, приведение к образцам)

Было: `forester_wheel.p3d` = res 1, Geometry **без массы**, Fire Geometry. У колёс Land Rover и TrailTester:
Geometry с `#Mass#` 20 кг, Memory LOD (`wheel`, `ce_center`, `ce_radius`), View Geometry, Fire Geometry. Сделал так же
(константа `WHEEL_MASS = 20`), для целого и разбитого колеса. Это **не доказанное исправление**, а приведение к
работающим моделям. Knowledge Pack утверждает (не проверено мной), что при поставленном колесе масса берётся из модели
колеса, а `wheelHubMass` работает только без колеса. Если с колёсами станет хуже, откатывается одним `git revert c4b23a2`.

## Задача 2: амортизаторы и пустые кости

### Найденный дефект (доказано, коммит `5e3033b`)

В собранном PBO 0.2 анимации `damper_1_1..2_2` записаны так:
```
damper_1_1  translationY src=damper_1_1 offset0=0.0000 offset1=0.0000 bone=damper_1_1 axis pos(0,0,0) dir(0,0,0)
```
В `model.cfg` стоит `offset0=-0.108; offset1=0.115`, но binarize записал **нули**: у анимации не было `axis`.
Смещение `translation`-анимации считается в длинах оси (PMC wiki, цитата выше), а без оси длина 0. Поэтому
**подвеска визуально не двигала колёса вообще**, при любой фазе. Остальные анимации записаны верно: углы руля и
дверей совпадают с `model.cfg`, оси совпадают с memory-точками. Значит, PBO собран из текущего `model.cfg`.

Исправление сделано по образцу обоих рабочих модов: у них амортизаторы `type="translation"` с осью из memory-точек.
- `build_assets.py`: в Memory LOD добавлены `damper_X_Y_axis`, две точки от центра колеса вверх ровно на 1.0 м.
  Длина 1 м нужна, чтобы `offset0/offset1` остались в метрах. **Эту длину нельзя менять** и при масштабировании (см. задачу 4).
- `model.cfg` и шаблон в `build_config.py`, одинаково: `type="translation"; axis="damper_X_Y_axis"; memory=1;`.
  Смещения прежние. Направление оси: первая точка → вторая, то есть +Y. Плюс значит колесо вверх
  относительно кузова (проверено на других осях этого же PBO: pos = первая точка, dir = вторая − первая).

### Пустые кости (вопрос задания)

Документации, которая прямо отвечает «двигает ли пустая кость своих детей», я не нашёл. BI wiki (Model Config)
отсюда недоступна. Зато собранный PBO показывает, что **binarize не выбрасывает пустые кости**: в скелете ODOL есть
`damper_1_1 → steering_hub_1_1 → wheel_1_1` с родителями, а анимации `damper_*` и `steering_hub_*` привязаны к этим
костям во всех 7 LOD (таблицы bones2anims/anims2bones). Руль (`steering_hub_*`, тоже пустая кость) записан
корректно, с осью и углами. Поэтому геометрию и выделения **не трогал**. Применяется ли родительская трансформация
к детям в рантайме, можно проверить только в игре (шаги ниже).

## Задача 3: shadow LOD: не строил

- В документации shadow LOD необязателен: StarDZ ставит Shadow для машин в «Recommended additional», Knowledge Pack
  пишет «optional».
- Оба рабочих мода-образца **без shadow LOD** (и с `lodnoshadow=1` на LOD0).
- Правило из тех же источников: shadow LOD должен быть *чуть меньше* визуальной модели, иначе модель выглядит «частично
  или полностью затенённой». Наш Geometry LOD этому не подходит: 23 коробки (2 корпусные + 13 зон урона + 4
  сиденья + 4 ступицы), часть торчит за поверхность кузова. Тень получилась бы квадратной и с артефактами
  самозатенения, а проверить это здесь нечем.
- Вывод: строить не обосновано. Если в игре окажется, что **машина не отбрасывает тень**, делать отдельный
  замкнутый, триангулированный и *ужатый* корпус (res 10000), а не копию Geometry. Это небольшая задача в
  `build_assets.py`.

## Задача 4: масштаб 1:1 (только анализ, ничего не применено)

Модель примерно в 1.79 раза больше реальной: колёсная база 4.52 м против 2.525 м у SF5, отсюда коэффициент
**S = 2.525 / 4.52 = 0.5586**. Проверка по габаритам: длина по bbox 7.84 м × S = 4.38 м (реальная около 4.45 м),
ширина 3.32 м × S = 1.85 м (с зеркалами). Масштаб равномерный, искажений нет.

Самый безопасный путь: **один коэффициент `SCALE` в `build_assets.py`, применяемый к точкам в самом конце**, рядом с
`translate` (шаг 10), ко всем LOD `forester.p3d`, к моделям дверей/капота/багажника и к мешу колеса. Почти все
константы ниже заданы в системе координат исходника и тогда масштабируются сами. Чек-лист:

**build_assets.py**
- [ ] `WHEEL_R 0.589 → 0.329`, `WHEEL_W 0.404 → 0.226`, `WHEEL_CY`, `WHEEL_X`, `WHEEL_Z_F/R` (через SCALE или пересчитать);
  `DY/DZ` выводятся из них. Реальная шина SF5 205/70R15: r ≈ 0.334, ширина 0.205.
- [ ] Меш колеса из FBX (`build_wheel`: `cx, cy, cz` и сами вершины) тоже × S, иначе колесо останется большим.
- [ ] Масштабировать **после** всех `mp(...)`, `add_box`, `ZONE_BOXES`, `SEATS`, прокси, а не до. Иначе придётся
  переписывать каждую жёсткую координату (`ZONE_BOXES`, точки `pos_fuel`, `ptcexhaust_*`, `light_*`, `pos_carhorn`,
  `ptcenginepos`, `drown_engine`, `dmgZone_*`; позиции прокси двигателя, АКБ, радиатора, свечи, фар; пороги `pick(...)`,
  поиск фонарей, граница стёкол `z<2.8`).
- [ ] **Исключение:** ось `damper_X_Y_axis` должна остаться длиной 1.0 м. Строить её после масштабирования или делить
  `offset0/1` на S. Остальные оси (`wheel_*_axis`, `steer_hub_*`, двери) от длины не зависят: это вращения.
- [ ] Коробки ступиц `±0.15`, сидений (`±0.25`, `-0.1..+0.55`), смещения `_removing 0.6`, `pos_*_dir 0.242/0.244`
  масштабируются вместе со всем. Сиденья проверить отдельно: у ванильных прокси экипажа (`crew_driver`, `crew_cargo`)
  размер человека реальный. Сейчас водитель сидит в 1.8-кратном салоне, после масштабирования посадка должна стать
  правильной, но точки `pos driver` и т.п. взяты из исходника, их проверять глазами.
- [ ] Geometry: масса `#Mass#` 1350 остаётся, центр масс сдвинется вместе с геометрией (это правильно). Рекомендация
  «толщина Geometry ≥ 0.5 м» после × S выполняется для корпуса, но не для тонких зон.
- [ ] LandContact (`x*0.85`, `y - WHEEL_R`) пересчитается из констант.

**model.cfg / build_config.py (секция model.cfg)**
- [ ] `offset0/offset1` амортизаторов привести к новому ходу подвески (если ход × S: `-0.060/0.064` спереди, `-0.077/0.115` сзади) или к реальному ходу SF5.
- [ ] Углы дверей и руля не меняются.

**config.cpp (не мой файл, для потоков gameplay/release)**
- [ ] `SUG_Forester_Wheel`: `radius`, `width`, `radiusByDamage[]` (все радиусы × S); `SUG_Forester_Wheel_Ruined.radius 0.41 → ≈0.23`.
- [ ] `Axles.*.wheelHubRadius 0.25 → ≈0.14`; `Suspension.travelMaxUp/Down` (× S или реальные значения); жёсткость и демпфирование перенастроить.
- [ ] Трансмиссия: при радиусе колеса в 1.79 раза меньше та же частота оборотов даёт в 1.79 раза меньшую скорость.
  Передаточные числа или главную пару пересчитать (реальная главная пара SF5 4.444 при r ≈ 0.33).
- [ ] `Aerodynamics.frontalArea 2.4` уже близка к реальной (≈2.4 м²), то есть **сейчас** она занижена для
  модели 1.8×. После масштабирования станет правильной. `downforceOffset` × S.
- [ ] Свет, звук, точки посадки берутся из memory-точек и сдвинутся сами.

**Проверка после масштабирования:** `check_mod.py`, `mlod_dump.py build-0.2\SUG_Forester.pbo` (оси и прокси),
в игре посадка всех 4 мест, двери (оси петель), колёса не в арках, машина стоит на земле.

## Сравнение LOD до и после

`forester.p3d` (до: коммит `e0bc10a`, после: `HEAD`):
```
LOD 0 res=1      pts 23122 faces 22079 sels 80   без изменений
LOD 1 res=2      pts 23122 faces 22079 sels 80   без изменений
LOD 2 res=1e13   pts 184 faces 152 mass 1350    без изменений
LOD 3 res=1e15   pts 66 -> 74, sels 54 -> 58     + damper_1_1_axis, damper_2_1_axis, damper_1_2_axis, damper_2_2_axis
LOD 4 res=2e15   pts 8                          без изменений
LOD 5 res=6e15   pts 226 faces 166 sels 84      без изменений
LOD 6 res=7e15   pts 226 faces 166 sels 84      без изменений
```
`forester_wheel.p3d` и `forester_wheel_destroyed.p3d`: было 3 LOD (1, 1e13 без массы, 7e15), стало 5 LOD (1;
1e13 с `#Mass#` 20; 1e15: `wheel`, `ce_center`, `ce_radius`; 6e15; 7e15). Визуальный LOD не изменился.
Двери, капот, багажник: байт-в-байт как раньше. Пересборка `build_assets.py` воспроизводит закоммиченные модели
байт-в-байт. Копии в `PBO/SUG_Forester/vehicles` и `build-assets/assets` одинаковые.

**Внимание:** `build-0.2/SUG_Forester.pbo` и `release/@SUG_Forester/Addons/SUG_Forester.pbo` в репозитории **старые**
(собраны до этих правок). Пересобрать их здесь нельзя: нет AddonBuilder.

## Проверка в игре (Windows, у владельца)

1. `git fetch origin && git checkout forester/model`, затем `powershell -File forester-mod\scripts\run_cycle.ps1`
   (модели пересоберутся; `build_config.py` перегенерирует `model.cfg`, текст совпадёт с закоммиченным).
2. **Офлайн-проверка результата binarize (сразу после AddonBuilder, до запуска игры):**
   ```
   & 'D:\Steam\steamapps\common\Blender\5.2\python\bin\python.exe' -I forester-mod\scripts\mlod-tools\mlod_dump.py forester-mod\build-0.2\SUG_Forester.pbo
   ```
   Ожидается:
   - `damper_1_1  translation ... offset0=-0.1080 offset1=0.1150 bone=damper_1_1 axis pos(1.228,0.589,-2.260) dir(0.000,1.000,0.000)`,
     у `damper_X_2`: `-0.1380 / 0.2060`. Нигде нет `<-- ZERO OFFSETS`.
   - Все `forester_wheel.00N ... bone=wheel_X_Y`, нигде нет `<-- wheel proxy not on a wheel_X_Y bone`.
     Прокси выводятся тремя группами (View/Fire Geometry и визуальные LOD), подписей LOD нет.
   - Если появилась строка `layout not recognised`, читалка не узнала формат: пришлите вывод.
3. **RPT / error.log после `Load entity type 'SUG_Forester'`:**
   - Строки `PHYSICS (W): Proxy with name 'SUGForester_Wheel_x_x' was not found in FireGeometry` быть **не должно**.
     Если осталась, следующий шаг — блок `CfgNonAIVehicles` выше.
   - Новых `PHYSICS (E)` (`Won't simulate`, `has no proper selection`, `not found in view geometry`) быть не должно.
   - Ошибок про `damper_X_Y_axis` / `unknown animation source` быть не должно.
4. **Лог скрипта, строки `SUGTEST`:**
   - Как читать `selpos`. `BEFORE` печатается в том же кадре, где вызван `SetAnimationPhase("damper_1_1", 1)`: модель
     ещё могла не пересчитаться. Кроме того, у машины с физикой фазу `damper_X_Y` каждый кадр перезаписывает
     симуляция подвески (`animDamper="damper_1_1"`), поэтому «1» не держится. Ориентироваться надо на **фактически
     напечатанные фазы** (`phases after: ... damper11 P`, `damper phases forest P11 P12`) и `selpos AFTER`.
   - Ожидаемая формула: колесо `wheel_1_1` по Y в координатах модели смещено на `Δy = -0.108 + 0.223·P` (перед) или
     `Δy = -0.138 + 0.344·P` (зад) относительно положения при `P = 0.4843` (перед) / `0.4012` (зад), где смещение 0.
     X и Z колеса меняться не должны (±0.001 при руле прямо).
   - **Pass:** при двух замерах с разной фазой разница Y у `wheel_1_1` ≈ `0.223·ΔP` (у `wheel_1_2` ≈ `0.344·ΔP`).
   - **Fail A:** фаза разная, Y одинаковый, а у `doors_driver` `selpos` BEFORE/AFTER при `DoorsDriver` = 1 **меняется**.
     Значит, `GetSelectionPositionMS` анимацию учитывает, а амортизатор колесо не двигает: либо пустая кость не
     передаёт движение детям, либо шаг 2 показал нулевые смещения. Тогда запасной вариант: повесить все три анимации
     (`damper`, руль, вращение) прямо на кость `wheel_X_Y`, они применяются по порядку.
   - **Не определено:** у `doors_driver` `selpos` тоже не меняется. Значит, функция не учитывает анимацию, и этот тест
     ничего не показывает. Тогда проверять глазами (п. 5).
   - Для чистого замера можно добавить в `init.c` (файл не мой, только предложение): на `m_Bare` (без колёс)
     `SetAnimationPhase("damper_1_1", 0)`, через 1–2 с печать `GetSelectionPositionMS("wheel_1_1")`,
     затем `SetAnimationPhase("damper_1_1", 1)`, через 1–2 с печать снова. Разница по Y должна быть +0.223 м.
5. **Глазами в DayZDiag:** колёса видны на машине; при раскачке и на неровностях колёса ходят вверх-вниз относительно
   арок; передние поворачиваются; при езде крутятся. В диаг-меню (Win+Alt) есть Game → Vehicles → Simulation: там
   видно сжатие подвески и контакт колёс (по описанию BI wiki в пересказе Knowledge Pack). Если колёса при сжатой
   подвеске уходят **вниз** (в землю), знак перепутан: поменять местами знаки `offset0/offset1` в `model.cfg`.
6. Тень: отбрасывает ли машина тень (для решения по задаче 3).

## Открытые вопросы владельцу

1. Пробовали ли сборку с `NIVA_WHEELS=1` (ванильные колёса Нивы, у которых в ванили есть свой `CfgNonAIVehicles`)? Было ли
   тогда предупреждение `Proxy ... not found in FireGeometry`? Это хороший способ отличить причину «кость» от причины
   «нет `CfgNonAIVehicles`».
2. Видны ли в игре колёса, двери, капот и багажник **на машине** (а не только в инвентаре)? Если нет, нужен блок
   `CfgNonAIVehicles` (кто его вносит в `config.cpp` и генератор?).
3. В Geometry LOD у 21 из 23 компонентов масса 0: ступицы `wheel_X_Y_damper_land`, сиденья, коробки зон урона. У обоих
   рабочих модов масса стоит на всех компонентах (на ступицах 16–20 кг). По пересказу BI wiki в поиске, у каждого компонента
   Geometry должен быть вес. Перераспределять не стал: это сдвинет центр масс и поменяет поведение, а проверить нельзя.
   Сделать (например, по 15 кг на ступицу, суммарно оставить 1350)?
4. У моделей дверей, капота и багажника нет `#Mass#` и Memory LOD (у двери Land Rover масса 20 кг, есть `ce_center`, `boundingbox_*`,
   `invView`). Приводить к образцу?
5. Масштаб 1:1 делать? Чек-лист выше; трогает и `config.cpp` (колёса, подвеска, трансмиссия), то есть нужна
   согласованная работа с потоком gameplay.

## Чего не удалось

- Прочитать BI wiki напрямую (403 Cloudflare, Wayback недоступен). Всё, что «по BI wiki», взято из пересказов.
- Проверить что-либо в игре и пересобрать PBO (нет DayZ Tools под Linux).

## Ветка model, второй заход: UV и refill

Обе правки сделаны только в `build_assets.py` (отдельные блоки с комментариями: «2b. UV fix» и строки `refill`); модели
пересобраны штатным скриптом. Поворотов нет.

### Задача A: UV set 0 у Chassis / Windows / Interior

**Раскладка `#UVSet#`** (проверено на реальном файле): `u32` номер набора, затем для каждой грани по каждой вершине
`float32 u, float32 v` (в порядке вершин грани, 3 или 4 на грань, без паддинга). Размер = `4 + 8 * сумма(nv)` = 529 900 байт
в обоих визуальных LOD, совпадает. В LOD есть пять тегов с номерами 0..4. Набор 0 в теге совпадает с UV в записях граней
побайтно (все 22 079 граней), то есть движок и тег согласованы, и править надо оба.

**Замеры** (LOD res 2, по граням материала; "distinct" = число различных пар (u,v); растеризация 1024^2, перекрытием
считался тексел, покрытый гранями с центрами дальше 0,3 м):

| Материал | Граней | set 0 | set 1 | set 2 | set 3 | set 4 |
|---|---|---|---|---|---|---|
| Chassis | 704 | 1 (вырожд.) | 526, в 0..1, покрытие 3,3 %, перекрытий 0 | 1 | 1 | 1 |
| Windows | 38 | 1 | 1 | 43, в 0..1, покрытие 30,3 %, перекрытий 0 | 1 | 7, покрытие 0,0 % |
| Interior | 14 261 | 1 | 1 | 1 | 4, покрытие 3,1 % | 8 808, в 0..1, покрытие 53,6 %, перекрытий 0 |

Выбор: **Chassis = set 1; Windows = set 2; Interior = set 4**. Set 4 у стекла и set 3 у салона содержат несколько
точек и почти ничего не покрывают, это не раскладки. У двух граней лобового стекла (7799, 7807, верх по центру) set 2
вырожден, а валиден set 4; у одной грани салона (7786) вырожден set 4, валиден set 3. Для них в скрипте включён
пограничный fallback на следующий набор (порядок кандидатов: Chassis `1`; Windows `2,4`; Interior `4,3`).
Paint: set 0 уже хороший, не менялся.

**Что изменилось:** выбранный набор копируется в set 0 (и в записи граней, и в тег `#UVSet#` 0) только для граней
этих трёх материалов, в обоих визуальных LODs. Остальные наборы (1..4) побайтно прежние (проверено). Paint-грани: 0
изменённых. Итог в `forester.p3d`: Chassis 704/704, Windows 38/38, Interior 14 261/14 261 граней получили
невырожденные UV (Chassis 526, Windows 48, Interior 8 810 различных UV).

**Отступление от задания:** изменились ещё модели дверей (`forester_door_*.p3d`), потому что в них попали грани
Windows (5, 5, 4, 4 грани): у них та же проблема, и они строятся из тех же LOD. Капот, колёса побайтно прежние.
`forester_trunk.p3d` тоже побайтно прежний по UV: 24 грани «стекла» багажника валидны только в set 1 (атлас Chassis),
set 2/4 у них вырождены. Скорее всего их материал определён эвристикой `nearest_material` неверно (это нижняя
часть крышки багажника по центру/краям, y -0,08..0,65 локально), в UV я не трогал, чтобы не подставлять UV чужого атласа.

Текстуры: `texgen.py` для этих материалов теперь можно развивать до нормальных (салон, днище, стекло), раскладка читается из p3d.

### Задача B: точка и селекция `refill`

- Memory LOD: точка `refill` в точности в позиции `pos_fuel` (-1,416 / 1,619 / 2,691 после общего сдвига; до сдвига -1,416 / -0,073 / 5,051).
- Geometry (1e13), View Geometry (6e15), Fire Geometry (7e15): селекция `refill` = побайтно селекция `dmgZone_fender_2_2`
  (8 точек, 6 граней, это один выпуклый компонент `Component09`, коробка правого заднего крыла). Геометрия не менялась.
- Скрипт `SUG_Forester.c` не правился: его fallback (`pos_fuel` + `dmgZone_fender_2_2`) сам отключается, когда в модели появляется
  память `refill`, то есть после этой сборки он неактивен, но остаётся как страховка.

### Как проверить в игре
1. Салон, днище, стёкла: текстуры больше не «плоские» (раньше читался один тексел). Сейчас сами текстуры в основном однотонные, так
   что проверять надо по рендеру в Object Builder / по тому, что `forester_interior_co` в разных местах салона даёт разный цвет, когда texgen будет доработан.
2. Заправка: подойти с канистрой/бензином к правому заднему крылу (заливная горловина `pos_fuel`), должно появиться действие
   заправки. В логе скрипта: `SUGTEST: gameplay refill memPoint 1`.
3. `python3 -I forester-mod/scripts/mlod-tools/mlod_dump.py` по новому PBO: `refill` в четырёх LODs.

### Риски
- Не проверялось в игре и binarize (нет DayZ Tools под Linux).
- Движок берёт UV из набора 0 после binarize; если binarize складывает именно теги `#UVSet#`, они теперь согласованы с гранями.
- Трёхгранные грани окошек двери и т.п. скопированы как есть; перекрытий внутри выбранных наборов нет (замер выше).
- Грани «стекла» багажника (24) остаются с вырожденным set 0, пока не пересмотрена классификация материала.

## Стекло багажника

**Что это.** 24 грани с материалом Windows в `forester_trunk.p3d` (в `forester.p3d` их нет: багажник подвижная деталь и
лежит только в trunk). В исходном LOD res 1.0 это идущие подряд грани 23413..23436, все треугольники, нормали примерно
(0, -0,53, -0,85), локально x -1,05..1,03, y 0,08..0,80, z 5,56..5,94 (до общего сдвига), суммарно около 1,2 м2. Это
наклонное заднее стекло с тонкими полосками у рамки. Грани стоят на одной наклонной плоскости между верхней кромкой
крышки и основанием стекла, то есть это реально стекло, а не кузов или отделка.

**Доказательства, что материал назначен верно.**
- В `fbx_data.json` объект `trunk` сам содержит ровно 24 полигона Windows (1166 Paint); `nearest_material` берёт материал
  ближайшего FBX-полигона того же объекта, и все 24 грани попадают на эти же полигоны, ошибки привязки нет
  (в `trunk` нет Chassis/Interior, ближайший чужой материал не мог подмешаться).
- Полный пересчёт `build_assets.py` даёт побайтно те же 9 моделей, что лежат в репозитории.

**Почему у них нет UV стекла.** В исходнике у них вырождены set 0 (все (0,1)), 2, 3, 4 (все (0,0)); валиден только set 1
(26 различных точек, u 0,32..0,58, v 0,38..1,0). Set 1 в исходной модели вообще валиден лишь у 704 граней Chassis и у этих 24:
автор развернул заднее стекло в тот же набор, что выхлоп, а не в набор стекла (set 2, где 67 различных точек остальных стёкол).
Остров заднего стекла в set 1 по габариту пересекается с островом выхлопа (грубая оценка по ограничивающим прямоугольникам,
183 из 10 011 клеток сетки 256x256), так что подстановка set 1 в set 0 даст стеклу текстуру выхлопной системы
(`forester_chassis_co`, не `forester_glass_ca`).

**Что изменилось: ничего.** Назначение материала верное, подходящих UV стекла в модели нет, придумывать их нельзя, поэтому
`build_assets.py` и все p3d остаются как были (`fix_uv_set0` по-прежнему пропускает эти грани, и это задокументировано в
коде). Что осталось: у заднего стекла вырожденный set 0, оно выглядит как один тексел `forester_glass_ca` (в углу
(0,1)); визуально это однотонное прозрачное стекло без фритты. Чтобы это исправить, нужна развёртка заднего стекла в
Object Builder/Blender в атлас стекла (set 2) и повторный экспорт FBX/p3d, это работа с исходником, не со скриптом.
