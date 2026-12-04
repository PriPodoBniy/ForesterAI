# Аудит memory-точек и именованных селекций SUG_Forester (ветка `forester/points`, только отчёт)

Модель, config и скрипты не менялись. Источники: ванильные скрипты DayZ 1.30 (`BohemiaInteractive/DayZ-Script-Diff`,
скачаны целиком, 2845 файлов), p3d + config + model.cfg Land Rover Defender (LR, `Jordan447/LandRoverDayZSA`) и TrailTester (TT,
`Spurgurgle/trailbruiser`), configs Expansion (UAZ, Land Rover; только как образец структуры). Разбор p3d: `mlod.py` проекта через
`forester-mod/scripts/p3d_points.py` (коммитится вместе с отчётом). Скачанное лежало во временной папке сессии, в репу не попадало.

## 0. Коротко

Владелец сказал после первого прогона: «не все точки существуют». Проверка по списку из ванильных скриптов: **все memory-точки,
которые читают ванильные скрипты (`CarScript`, `Transport`, действия), в Forester есть** (LHD и RHD одинаково). Отсутствуют не
точки из скриптов, а вещи, которые есть у ОБОИХ рабочих модов и дают видимый или игровой эффект. Две реальные дыры из скриптового списка
(`seat_con_*`, `refill`) закрыты раньше (`CHANGELOG.md`, прогон 1 подтвердил). По важности:

| # | Чего нет | Что ломается в игре | Тип |
|---|---|---|---|
| 1 | прокси радиатора (`radiator`) в View и Fire Geometry и компонент `carradiator` в View Geometry | нельзя долить охлаждающую жидкость, масло и тормозную жидкость (действия ищут именно эти имена) | геймплей |
| 2 | руль не анимируется: нет селекции `drivewheel`, memory-оси `drivewheel_axis`, кости и анимации `steeringwheel` | руль не поворачивается вместе с колёсами | видимое |
| 3 | `selection=` у слотов дверей, капота и багажника в `CfgSlots`; свойство `doors[]` в классе машины | эффект в движке не проверить; есть у всех четырёх чужих модов (LR, TT, Expansion LR, Expansion UAZ) | неизвестно, правка дешёвая |
| 4 | memory-точки `light_1_1`, `light_2_1`, `light_1_2`, `light_2_2` (есть у LR и TT) | скрипты не читают; назначение неизвестно | неизвестно |
| 5 | визуальные селекции `dmgZone_lights_1_1/2_1` (+ секции model.cfg) | не меняется материал стекла фары при повреждении | косметика |
| 6 | прокси АКБ (`battery`) в View/Fire Geometry; `sparkplug` в View; Memory LOD у моделей дверей/капота/багажника | не наводится курсором на АКБ; превью в инвентаре | косметика/UX |
| 7 | именованные свойства `class=vehicle`, `autocenter=0` (Visual, Memory), `lodnoshadow=1` | не проверить | неизвестно |

Всё остальное из запрошенного списка (выхлоп, двигатель, охлаждающая жидкость, пыль, фары, задний свет, `pos_cargo*`,
`seat_*`, `seat_con_*`, `damper`, `wheel_X_Y_*`, `dmgZone_*`, `refill`, `drown_engine`, гудок) есть. Точек `pos_trunk`,
`pos_engine`, `cam_*`, `ConnectionPoint` нет ни в ванильных скриптах, ни у LR/TT, ни у Expansion: искать нечего.
`carcargoaccess` и `pos_fuel` есть только у Forester и нигде не читаются.

Важная оговорка по доказательной силе. LR и TT сделаны одним автором и, судя по комментариям `//*probably*` в model.cfg, из
дебинаризованной ванильной Нивы. Поэтому «есть в обоих» это сильный довод «есть в ванили», но не доказательство. Ванильных p3d
и config у меня нет, поэтому всё, что ваниль читает нативно (не из скриптов), помечено «не проверено оффлайн».

## 1. Условия

- Координаты p3d. В игре движок отдаёт memory-точки с x и z противоположного знака (`test-run-1.md`): p3d `(x; y; z)` -> игра
  `(-x; y; -z)`. Перёд у Forester, LR и TT в p3d на -Z, это та же раскладка (`orientation.md`).
- Имена в p3d, судя по LR и TT, ищутся без учёта регистра: у обоих `ptcexhaust_end` строчными при скриптовом `ptcExhaust_end`.
- Клиент и сервер: `ptcEnginePos` и т.п. читаются на клиенте; `CarScript.InitializeParticles` (`carscript.c:343-383`) на выделенном
  сервере выходит сразу, поэтому ванильные `m_DrownEnginePos`, `m_enginePos`, `m_frontPos`... заполняются только на клиенте.
  Это особенность ванили, мода не касается.

## 2. Что читают ванильные скрипты (файл:строка, жёстко или опционально)

### 2.1 Memory-точки

| Имя | Где | Жёстко/опц. | Что ломается без неё | Forester |
|---|---|---|---|---|
| `refill` | `transport.c:112-115`, `472-475`; `actionfillfuel.c:54-64`; `actionfilloil.c:55` | опц. (иначе `0 0 0`) | заправка меряет расстояние до начала координат машины | есть (-1.416; 1.619; 2.691) |
| `ptcCoolantPos` | `carscript.c:276-277`, `311`, `379`; `actionfillcoolant.c:80` | опц. (иначе `0 0 0`) | пар из радиатора и дистанция долива считаются от начала координат | есть (0; 1.392; -2.76) |
| `ptcExhaust_start`, `ptcExhaust_end` | `carscript.c:351-363`, `380` | опц. | дым выхлопа идёт из начала координат, направление `1 1 1` | есть, обе (0.713; 0.5; 3.84 -> 3.99), конец трубы реален |
| `ptcEnginePos` | `carscript.c:366`, `378` | опц. | дым двигателя из начала координат | есть (0; 1.292; -2.46) |
| `ptcDustPos` | `carscript.c:377`, `716-722` | опц. | пыль из начала координат | есть, но на земле в центре (0; 0; 0.04) |
| `drown_engine` | `carscript.c:168-170` (имя), `304-306`, `368`, `475`, `1234` | опц. | утопление считается по началу координат | есть (0; 0.792; -2.16) |
| `dmgZone_engine/front/back/fender_1_1/1_2/2_1/2_2` | `carscript.c:369-375`; геттеры `311-340` в скриптах нигде не вызываются | опц. (нативно, не проверено) | точка зоны урона | есть все семь |
| `light_left`, `light_right`, `light_left_dir`, `light_right_dir` | `carscript.c:166-169`, `1884-1893` | жёстко для фар | фара в начале координат | есть все четыре |
| `light_reverse` | `carscript.c:165`, `1934` | жёстко для стоп/заднего света | свет в начале координат | есть |
| `seat_con_1_1`, `2_1`, `1_2`, `2_2` | `carscript.c:2141-2159`, `2177-2192` (через `MemoryPointExists`) | жёстко для посадки (`actiongetintransport.c:46-66`) | в машину нельзя сесть (так и было, исправлено) | есть все четыре |
| `pos_driver`, `pos_codriver`, `pos_cargo1`, `pos_cargo2` (+ `_dir`) | config `Crew.*.getInPos/getInDir` -> `Transport.CrewEntry` (`transport.c:197`, `853-896`, `1072`) | жёстко | проверка свободного места у двери, место выхода | есть, снаружи дверей (после `forester/model`) |
| `pos_carHorn` | `carscript.c:105` (константа; скриптами не читается) | не проверено (нативный гудок) | позиция звука гудка | есть (0; 1.242; -3.36) |
| оси `*_axis` | `model.cfg axis=` | жёстко для своей анимации | анимация не двигается | см. раздел 3 |

### 2.2 Селекции и компоненты (чьё имя ищется в LOD)

| Имя | LOD | Где | Жёстко/опц. | Forester |
|---|---|---|---|---|
| `seat_driver`, `seat_codriver`, `seat_cargo1`, `seat_cargo2` | View/Fire/Geometry | config `Crew.*.actionSel` -> `Transport.CrewPositionIndex` (`transport.c:182`; `actiongetintransport.c:46-66`); `GetDoorConditionPointFromSelection` `carscript.c:2141` | жёстко для посадки | есть во всех трёх LOD |
| `crewDriver`, `crewCoDriver`, `crewCargo1`, `crewCargo2` | Visual + прокси | config `Crew.*.proxyPos` | жёстко (положение сидящего) | есть, прокси есть в Visual/View/Fire |
| `refill` | View/Fire | `actionfillfuel.c:13`, `58`; `transport.c:462-464` | жёстко для заправки | есть в Geometry/View/Fire (копия компонента `dmgZone_fender_2_2`) |
| `radiator` | View/Fire (прокси радиатора) | `carscript.c:2260-2264` (`GetActionCompNameCoolant`), `actionfillcoolant.c:62-80`: цель действия это сама деталь радиатора (`target.GetParent()` это машина), имя `radiator` приходит из компонентов самой детали и достижимо, только если прокси стоит в View/Fire LOD машины (у LR и TT оно стоит и как селекция прокси; откуда именно берётся имя, оффлайн не проверить) | жёстко для долива охлаждающей жидкости | **нет** |
| `carradiator` | View | `carscript.c:2270-2287` (масло и тормозная жидкость), `actionfilloil.c:53`, `actionfillbrakes.c:55` | жёстко для долива масла и тормозной | **нет** |
| `doors_driver`, `doors_codriver`, `doors_cargo1`, `doors_cargo2`, `doors_hood`, `doors_trunk` | Visual, View/Fire; и в p3d самих дверей | `GetAnimSourceFromSelection` (скрипт Forester, `SUG_Forester.c`), действия двери `actioncardoorsoutside.c:37-60`, `actionanimatecarselection.c:36-53`; звук двери `transport.c:484-507`, `carscript.c:1458-1480` | жёстко (открыть дверь, звук по позиции селекции) | есть везде |
| `wheel_1_1`... `wheel_2_2` | Visual, View/Fire | `CfgSlots.selection`; `carscript.c:623-662` | жёстко для колёс | есть, плюс прокси колёс |
| имена `DamageZones.componentNames` | Geometry, View, Fire | `DamageSystem.GetDamageZoneFromComponentName`, ремонт `actionrepaircarengine.c:34-40`, `actionrepaircarchassis.c:42-55` («имена в Fire и View должны совпадать») | жёстко | есть все 14, раздел 5 |
| `hiddenSelections[0..8]` (индексы, не имена) | Visual + `sections[]` model.cfg | `carscript.c:174-182` (`SELECTION_ID_*`), `229-267` | жёстко для света фар, стоп/задний/габарит, подсветки щитка | есть, порядок верный: `light_left`, `light_right`, `light_brake_1_2/2_2`, `light_reverse_1_2/2_2`, `light_1_2/2_2`, `light_dashboard` |
| свойства материалов `dashboardMatOn/Off`, `frontReflectorMatOn/Off`, `brakeReflectorMatOn/Off`, `ReverseReflectorMatOn/Off`, `TailReflectorMatOn/Off` | config | `carscript.c:230-267` | жёстко для смены материала | есть, файлы rvmat на месте |
| слоты `CarBattery`, `CarRadiator`, `SparkPlug`, `Reflector_1_1/2_1` и зоны `Reflector_1_1`, `Reflector_2_1`, `Engine`, `FuelTank`, `WindowFront`, `WindowBack` | config | `carscript.c:488-590`, `2134-2138`, `2383-2401` | жёстко | есть |

## 3. Memory LOD: сравнение (все имена; регистр в таблице нижний)

Столбцы LR и TT: `Y` = точка есть (в скобках число точек в селекции, у осей их две), `-` = нет. Позиции Forester в p3d-координатах; `xN` = N точек в селекции, показан их центр (у осей две точки).
«В ванильных скриптах»: что читает скрипт, см. раздел 2.1; «не используется» = ни один ванильный скрипт не читает, нужна только model.cfg
или нативный код (не проверено).

| имя | в ванильных скриптах | LR | TT | Forester | заметка |
|---|---|---|---|---|---|
| `axis_doors_cargo1` | model.cfg axis= (не скрипт) | - | - | (1.589; 1.546; 0.451) x2 |  |
| `axis_doors_cargo2` | model.cfg axis= (не скрипт) | - | - | (-1.614; 1.546; 0.451) x2 |  |
| `axis_doors_codriver` | model.cfg axis= (не скрипт) | - | - | (-1.631; 1.536; -1.406) x2 |  |
| `axis_doors_driver` | model.cfg axis= (не скрипт) | - | - | (1.606; 1.536; -1.406) x2 |  |
| `axis_doors_hood` | model.cfg axis= (не скрипт) | - | - | (-0.013; 1.801; -1.305) x2 |  |
| `axis_doors_trunk` | model.cfg axis= (не скрипт) | - | - | (-0.013; 2.603; 3.026) x2 |  |
| `canistergasoline` | не используется | - | Y | - |  |
| `carcargoaccess` | не используется | - | - | (-0.001; 1.692; 3.072) | есть только у Forester, нигде не читается (ни скрипты, ни LR/TT/Expansion) |
| `damper_1_1_axis` | model.cfg axis= (не скрипт) | - | - | (1.228; 1.089; -2.260) x2 |  |
| `damper_1_2_axis` | model.cfg axis= (не скрипт) | - | - | (1.228; 1.089; 2.260) x2 |  |
| `damper_2_1_axis` | model.cfg axis= (не скрипт) | - | - | (-1.228; 1.089; -2.260) x2 |  |
| `damper_2_2_axis` | model.cfg axis= (не скрипт) | - | - | (-1.228; 1.089; 2.260) x2 |  |
| `dial_fuel_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (0.507; 1.717; -1.034) x2 |  |
| `dial_oil_axis` | не используется | - | Y (2 т.) | - | только TT (прибор масла) |
| `dial_rpm_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (0.842; 1.745; -1.041) x2 |  |
| `dial_speed_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (0.626; 1.745; -1.041) x2 |  |
| `dial_temp_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (0.961; 1.717; -1.034) x2 |  |
| `dial_voltage_axis` | не используется | - | Y (2 т.) | - | только TT (вольтметр) |
| `dmgzone_back` | carscript.c:371 | - | - | (0.000; 1.392; 3.940) |  |
| `dmgzone_engine` | carscript.c:369 (+ config DamageZones.memoryPoints) | Y | - | (0.000; 1.242; -2.460) |  |
| `dmgzone_fender_1_1` | carscript.c:372 | Y (3 т.) | - | (1.450; 1.242; -2.260) |  |
| `dmgzone_fender_1_2` | carscript.c:373 | - | - | (1.450; 1.242; 2.260) |  |
| `dmgzone_fender_2_1` | carscript.c:374 | - | - | (-1.400; 1.242; -2.260) |  |
| `dmgzone_fender_2_2` | carscript.c:375 | - | - | (-1.400; 1.242; 2.260) |  |
| `dmgzone_front` | carscript.c:370 | Y | Y | (0.000; 1.242; -3.660) |  |
| `dmgzone_fueltank` | не используется | - | Y (2 т.) | - | TT: точка зоны бака; у Forester config зона FuelTank без memoryPoints -- не нужна |
| `dmgzone_lights_1_1` | не используется | - | - | (1.112; 1.285; -3.525) |  |
| `dmgzone_lights_2_1` | не используется | - | - | (-1.078; 1.285; -3.525) |  |
| `dmgzone_roof` | не используется | - | - | (0.000; 2.642; 0.440) |  |
| `dmgzone_windowback` | не используется | - | - | (0.000; 2.142; 3.090) |  |
| `dmgzone_windowfront` | не используется | Y | Y | (0.000; 2.092; -1.060) |  |
| `dmgzone_windowleft` | не используется | - | Y | - | зоны боковых стёкол есть только у LR/TT |
| `dmgzone_windowright` | не используется | - | Y | - | то же |
| `doors_cargo1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `doors_cargo2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `doors_codriver_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `doors_driver_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `doors_hood_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `doors_trunk_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | - | у Forester то же самое названо axis_doors_*; model.cfg согласован, ошибки нет |
| `drivewheel_axis` | model.cfg axis= (не скрипт) | Y (4 т.) | Y (4 т.) | - | **нет у Forester**, есть у LR и TT: ось руля, нужна анимация `steeringwheel` |
| `drown_engine` | carscript.c:304-306, 368, 475, 1234 (опц.) | Y | Y | (0.000; 0.792; -2.160) | у Forester y=0.79 |
| `light_1_1` | не используется | Y | Y (3 т.) | - | нет у Forester; в скриптах не читается; LR копирует сюда light_left, TT кладёт на лампу |
| `light_1_2` | не используется | Y | Y | - | нет у Forester; в скриптах не читается; у LR копия переднего, у TT задний фонарь |
| `light_2_1` | не используется | Y | Y (3 т.) | - | см. light_1_1 |
| `light_2_2` | не используется | Y | Y | - | см. light_1_2 |
| `light_brake_1_2` | не используется | - | Y | - |  |
| `light_brake_2_2` | не используется | - | Y | - |  |
| `light_break` | не используется | - | Y (2 т.) | - |  |
| `light_left` | carscript.c:166, 1884-1893 (жёстко: фара) | Y | Y (3 т.) | (1.112; 1.285; -3.525) |  |
| `light_left_dir` | carscript.c:168, 1884 (жёстко: направление) | Y | Y (3 т.) | (1.112; 1.285; -4.025) |  |
| `light_reverse` | carscript.c:165, 1934 (жёстко: задний/стоп-свет) | - | Y | (0.000; 1.492; 3.940) | есть у TT, нет у LR; у Forester по центру заднего бампера |
| `light_reverse_1_2` | не используется | - | Y | - |  |
| `light_reverse_2_2` | не используется | - | Y | - |  |
| `light_right` | carscript.c:167, 1888-1893 (жёстко: фара) | Y | Y (3 т.) | (-1.078; 1.285; -3.525) |  |
| `light_right_dir` | carscript.c:169, 1888 (жёстко: направление) | Y | Y (3 т.) | (-1.078; 1.285; -4.025) |  |
| `pos_cargo1` | config Crew.getInPos (Cargo1) | - | Y | (1.989; 0.050; 1.301) |  |
| `pos_cargo1_dir` | config Crew.getInDir | - | Y | (1.689; 0.050; 1.301) |  |
| `pos_cargo2` | config Crew.getInPos (Cargo2) | - | Y | (-2.014; 0.050; 1.301) |  |
| `pos_cargo2_dir` | config Crew.getInDir | - | Y | (-1.714; 0.050; 1.301) |  |
| `pos_carhorn` | carscript.c:105 (константа, не читается скриптами; нативный гудок) | - | - | (0.000; 1.242; -3.360) | нет у LR и TT |
| `pos_codriver` | config Crew.getInPos (то же) | Y | Y | (-2.031; 0.050; -0.111) |  |
| `pos_codriver_dir` | config Crew.getInDir | Y | Y | (-1.731; 0.050; -0.111) |  |
| `pos_driver` | config Crew.getInPos -> Transport.CrewEntry (transport.c:197, 853-896, 1072) (жёстко) | Y | Y | (2.006; 0.050; -0.113) |  |
| `pos_driver_dir` | config Crew.getInDir (то же) | Y | Y | (1.706; 0.050; -0.113) |  |
| `pos_fuel` | не используется | - | - | (-1.416; 1.619; 2.691) | дубль refill, нигде не читается |
| `ptccoolantpos` | carscript.c:276-277, 311, 379; actionfillcoolant.c:80 (опц., иначе 0 0 0) | - | Y | (0.000; 1.392; -2.760) | у LR нет |
| `ptcdustpos` | carscript.c:377, 716-722 (опц.) | - | - | (0.000; 0.000; 0.040) | у Forester на земле в центре кузова (z 0.04); ванильное значение неизвестно |
| `ptcenginepos` | carscript.c:366, 378 (опц.) | Y | Y | (0.000; 1.292; -2.460) | есть у всех |
| `ptcexhaust0_end` | не используется | - | Y | - |  |
| `ptcexhaust0_start` | не используется | - | Y | - |  |
| `ptcexhaust1_end` | не используется | - | Y | - |  |
| `ptcexhaust1_start` | не используется | - | Y | - |  |
| `ptcexhaust2_end` | не используется | - | Y | - |  |
| `ptcexhaust2_start` | не используется | - | Y | - |  |
| `ptcexhaust3_end` | не используется | - | Y | - |  |
| `ptcexhaust3_start` | не используется | - | Y | - |  |
| `ptcexhaust_end` | carscript.c:351-363, 380 (опц.; без неё дым выхлопа в 0 0 0) | Y | Y | (0.713; 0.517; 3.986) | внутри трубы, до торца 6 см |
| `ptcexhaust_start` | carscript.c:351-363 (опц.; нужны оба) | Y | Y | (0.713; 0.497; 3.839) | у Forester конец трубы реален (рядом 204 грани хрома) |
| `refill` | transport.c:112-115, 472-475; actionfillfuel.c:54-60; actionfilloil.c:55 (опц., иначе 0 0 0) | Y | Y | (-1.416; 1.619; 2.691) | есть (и компонент в Geometry/View/Fire) |
| `seat_con_1_1` | carscript.c:2143-2147, 2177-2192 (жёстко: посадка) | Y | Y | (2.156; 0.000; -0.113) |  |
| `seat_con_1_2` | carscript.c:2151-2153, 2177-2192 (жёстко: посадка) | - | Y | (2.139; 0.000; 1.301) |  |
| `seat_con_2_1` | carscript.c:2148-2150, 2177-2192 (жёстко: посадка) | Y | Y | (-2.181; 0.000; -0.111) |  |
| `seat_con_2_2` | carscript.c:2154-2156, 2177-2192 (жёстко: посадка) | - | Y | (-2.164; 0.000; 1.301) |  |
| `shaft_back_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `shaft_back_b_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `shaft_front_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `shaft_front_b_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `steer_hub_1_1_axis` | model.cfg axis= (не скрипт) | - | - | (1.228; 0.589; -2.260) x2 |  |
| `steer_hub_2_1_axis` | model.cfg axis= (не скрипт) | - | - | (-1.228; 0.589; -2.260) x2 |  |
| `susp_arm_1_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_arm_1_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_arm_2_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_arm_2_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_back_1_2_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_back_2_2_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_damper_1_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_damper_1_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_damper_2_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_damper_2_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_hub_1_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_hub_1_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_hub_2_1_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_hub_2_2_axis` | model.cfg axis= (не скрипт) | - | Y (2 т.) | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_steer_1_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_steer_2_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_swivel_1_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `susp_swivel_2_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | - | - | анимация рычагов/валов у LR/TT; у Forester подвеска одной костью damper_* |
| `wheel_1_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (1.228; 0.589; -2.260) x2 |  |
| `wheel_1_1_damper_land` | config Axles.Wheels.wheelHub (по Expansion UAZ) -- компонент Geometry LOD | - | - | (1.228; 0.589; -2.260) |  |
| `wheel_1_1_removing` | не используется | - | Y | (1.828; 0.589; -2.260) | только TT и Forester; в скриптах не читается |
| `wheel_1_2` | не используется | - | Y | - | только TT (одиночные точки колёс); не нужны |
| `wheel_1_2_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (1.228; 0.589; 2.260) x2 |  |
| `wheel_1_2_damper_land` | config Axles.Wheels.wheelHub (по Expansion UAZ) -- компонент Geometry LOD | - | - | (1.228; 0.589; 2.260) |  |
| `wheel_1_2_removing` | не используется | - | Y | (1.828; 0.589; 2.260) |  |
| `wheel_2_1` | не используется | - | Y | - | только TT |
| `wheel_2_1_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (-1.228; 0.589; -2.260) x2 |  |
| `wheel_2_1_damper_land` | config Axles.Wheels.wheelHub (по Expansion UAZ) -- компонент Geometry LOD | - | - | (-1.228; 0.589; -2.260) |  |
| `wheel_2_1_removing` | не используется | - | Y | (-1.828; 0.589; -2.260) |  |
| `wheel_2_2` | не используется | - | Y | - | только TT |
| `wheel_2_2_axis` | model.cfg axis= (не скрипт) | Y (2 т.) | Y (2 т.) | (-1.228; 0.589; 2.260) x2 |  |
| `wheel_2_2_damper_land` | config Axles.Wheels.wheelHub (по Expansion UAZ) -- компонент Geometry LOD | - | - | (-1.228; 0.589; 2.260) |  |
| `wheel_2_2_removing` | не используется | - | Y | (-1.828; 0.589; 2.260) |  |

Итог по таблице. Есть у LR и TT вместе и нет у Forester: `drivewheel_axis`, `light_1_1`, `light_1_2`, `light_2_1`, `light_2_2`
(плюс другое имя осей дверей `doors_*_axis` против нашего `axis_doors_*`; model.cfg Forester согласован с p3d, ошибки нет).
Есть только у Forester: `axis_doors_*`, `carcargoaccess`, `damper_*_axis`, `dmgZone_*` (полный набор из config), `pos_carhorn`,
`pos_fuel`, `ptcdustpos`, `steer_hub_*_axis`, `wheel_*_damper_land`. LR сам неполон: в его Memory LOD нет `dmgZone_back`, `dmgZone_roof`,
`dmgZone_lights_*`, трёх из четырёх `dmgZone_fender_*`, `light_reverse`, `ptcCoolantPos`, но config ссылается на них; игра работает
без них, поэтому «нет у LR» само по себе довода «нужно» не даёт.

## 4. Селекции по LOD: Forester против LR и TT

Пересечение LR и TT минус Forester (без прокси и `ComponentNN`):

| LOD | есть у обоих, нет у Forester |
|---|---|
| Visual (res 1) | `drivewheel`, `dmgZone_lights_1_1`, `dmgZone_lights_2_1`, `camo` (у них общая скрытая селекция кузова; у нас кузов красится `dmgZone_*`, не нужна), а также слоты багажа (`55galdrum`, `sea_chest`, `canistergasoline`, `wheel_spare_1`): у Forester нет таких слотов |
| Geometry | ничего |
| ViewGeometry | `radiator` (прокси), `battery` (прокси), `carradiator` (бокс), `carbattery` (бокс), багажные слоты |
| FireGeometry | `radiator` (прокси), `battery` (прокси), багажные слоты |

Есть только у Forester: `seat_*` и `refill` в Geometry/Fire, `dmgZone_*` во всех трёх геометриях, `wheel_*_damper_land` в View/Fire,
по десять пар селекций «`SUGForester_*` и `sugforester_*`» в Visual LOD (дубли, отличаются регистром; содержат одни и те же грани;
нормально ли это для binarize, оффлайн не проверить).

Прокси в View/Fire Geometry. У Forester их 14: колёса 4, двери 4, капот, багажник, экипаж 4. У LR/TT в тех же LOD дополнительно стоят
прокси `radiator_car` и `battery_car` (у TT ещё `engine`, `SparkPlug`). Комментарий в `build_assets.py:607` говорит, что движок ищет
прокси по имени селекции именно в этих LOD. То есть деталь радиатора у Forester в мире есть, но навестись на неё курсором нельзя.

Прочее по LOD (Memory у моделей предметов):

| модель | Memory LOD у LR | у TT | у Forester |
|---|---|---|---|
| колесо | `wheel`, `ce_center`, `ce_radius` | то же | то же (радиус 0.589; у `forester_wheel_destroyed` тоже 0.589 при config `radius=0.41`, косметика) |
| дверь | `boundingbox_min/max`, `ce_center`, `ce_radius`, `dmgzone_doors`, `dmgZone_window`, `doors_driver` (2 т.), `invView` | то же | **нет Memory LOD** (уже отмечено в `model.md`, список замечаний про предметы-двери, строка 292) |
| капот | `boundingbox_*`, `ce_center`, `ce_radius`, `dmgzone_doors`, `doors_hood`, `invView` | то же | нет Memory LOD |

Скрипты используют `ce_center` в `actiontargetscursor.c:485-500` (положение значка действия у предмета) и `invView2` только у
другого класса предметов; константы `CE_CENTER` в `actiontargets.c:857` и `vicinityitemmanager.c:11` объявлены, но не читаются.
Вывод: у предметов-дверей нет значка действия на `ce_center` и превью по `invView`; на ход игры не влияет.

## 5. DamageZones из config против LOD

Для каждой зоны: компонент в Geometry / View / Fire, memory-точка из `memoryPoints[]`, визуальная селекция с тем же именем и секция
в `model.cfg`, есть ли у зоны материалы (`healthLevels` с rvmat).

| зона | componentNames | Geometry | View | Fire | memoryPoints | Visual-селекция | секция model.cfg | материалы в зоне |
|---|---|---|---|---|---|---|---|---|
| Chassis | `dmgZone_chassis` | Y | Y | Y | - | Y | Y | нет |
| Front | `dmgZone_front` | Y | Y | Y | `dmgZone_front` Y | Y | Y | да |
| Reflector_1_1 | `dmgZone_lights_1_1` | Y | Y | Y | `dmgZone_lights_1_1` Y | **нет** | **нет** | да |
| Reflector_2_1 | `dmgZone_lights_2_1` | Y | Y | Y | `dmgZone_lights_2_1` Y | **нет** | **нет** | да (унаследована) |
| Back | `dmgZone_back` | Y | Y | Y | `dmgZone_back` Y | Y | Y | нет |
| Roof | `dmgZone_roof` | Y | Y | Y | `dmgZone_roof` Y | Y | Y | да |
| Fender_1_1 | `dmgZone_fender_1_1` | Y | Y | Y | Y | Y | Y | да |
| Fender_2_1 / 1_2 / 2_2 | `dmgZone_fender_2_1` / `1_2` / `2_2` | Y | Y | Y | Y | Y | Y | да (унаследованы) |
| WindowFront | `dmgZone_windowFront` | Y | Y | Y | Y | Y | Y | да |
| WindowBack | `dmgZone_windowBack` | Y | Y | Y | Y | Y | Y | да (унаследована) |
| Engine | `dmgZone_engine` | Y | Y | Y | Y | нет | нет | пустые списки, не нужно |
| FuelTank | `dmgZone_fuelTank` | Y | Y | Y | - | нет | нет | пустые списки, не нужно |

Вывод: для урона и ремонта (`DamageSystem.GetDamageZoneFromComponentName`) все 14 зон есть в Geometry, View и Fire, так что
стрельба, столкновения и ремонт работают. Единственная дыра: у зон `Reflector_1_1/2_1` нет визуальной селекции и секции, значит
материалы `healthLevels` (стекло фары в трещинах) на модель не накладываются. У LR и TT эта селекция есть и в `sections[]` (`dmgzone_lights_1_1/2_1`),
причём у LR это отдельные грани корпуса (90 граней, с `light_left`/`light_right` по 110 граней не пересекаются); у TT всего 4 грани.

## 6. Находки, не относящиеся к точкам (при сверке model.cfg и config)

- `steering_hub_*`. У LR и TT `minValue/maxValue = ±pi/2` и `angle0/angle1 = ±pi/2`: поворот колеса равен источнику `turnFront*` в радианах
  1:1. У Forester `minValue/maxValue = ±1` и `angle = ±0.5236`: если `turnFrontLeft` в радианах, колёса визуально поворачиваются
  только на 52% от реального угла. Что это за единицы, оффлайн не проверить (нужна проба в игре: источник при полном повороте).
  Знак совпадает с LR/TT.
- Названия осей колёс. У Forester все четыре `wheel_*_axis` направлены в -X, угол анимации +2pi; у LR/TT все в +X, угол -2pi: итоговое
  вращение то же, проблемы нет.
- Капот и багажник в config (`SUG_Forester_Hood`, `SUG_Forester_Trunk`) объявляют `class DamageSystem` без наследования (`: DamageSystem`),
  то есть без зон `Doors`/`Window` из `CarDoor`; у моделей `sections[]` содержит `dmgZone_doors`, `dmgZone_window`, а в p3d капота
  селекции `dmgZone_window` нет. Как это влияет, оффлайн не проверить, вне задачи.
- Названные свойства LOD (named properties). У LR и TT: Geometry `class=vehicle`; Memory `class=vehicle`, `autocenter=0`,
  `lodnoshadow=1`; Visual `autocenter=0`, `lodnoshadow=1`. У Forester только `autocenter=0` в Geometry/View/Fire. Позиции точек в
  игре совпали с p3d (прогон 1), значит смещения по `autocenter` нет. Остальное не проверено.
- Свойства config класса машины: `doors[]` есть у TT и Expansion (UAZ, Sedan), нет у LR и Forester. Скрипты его не читают (нативно). Expansion UAZ
  явно пишет у колёс `animTurn`, `animRotation`, `wheelHub="wheel_1_1_damper_land"` (имена геометрии `wheel_X_Y_damper_land`, у Forester они
  есть); у Forester, LR и TT эти свойства наследуются от `CarScript`.

## 7. Вывод: чего нет у Forester и что с этим делать

Позиции даны в p3d-координатах (в игре x и z с обратным знаком). Все числа взяты из собранного `forester.p3d`; координаты при правке
в `build_assets.py` брать из тех же переменных, что и у соседних точек (там модель ещё до общего сдвига, шаг 10), а не набирать вручную.
RHD собирается из тех же шаблонов, отличия указаны там, где они есть.

### 7.1 Долив жидкостей: `radiator`, `carradiator` (важно, меняет игру)

Что в скриптах: `GetActionCompNameCoolant() = "radiator"` (`carscript.c:2260`), `GetActionCompNameOil() = GetActionCompNameBrakes() = "carradiator"`
(`2270`, `2280`). Действия `ActionFillCoolant` (`actionfillcoolant.c:62-80`), `ActionFillOil` (`actionfilloil.c:46-57`), `ActionFillBrakes` (`actionfillbrakes.c:45-55`) срабатывают,
только если в списке компонентов под курсором есть это имя. У LR и TT оба имени есть в View Geometry (`radiator` ещё в Fire), у Forester нет
ни в одном LOD. Без правки долить эти три жидкости нельзя, хотя класс `CarRadiator`, слот и жидкости в машине есть.

Что добавить (модель, `add_geom_proxies` в `build_assets.py:608`):
- `radiator`: в ViewGeometry и FireGeometry прокси `\dz\vehicles\parts\radiator_car.001` с селекцией `radiator`. Позиция та же, что в Visual
  LOD: точки (0.000; 1.142; -3.310), (0.000; 3.142; -3.310), (0.000; 1.142; -4.310).
- `battery`: тем же способом `\dz\vehicles\parts\battery_car.001`, точки (-0.750; 1.392; -1.960), (-0.750; 3.390; -2.030), (0.250; 1.392; -1.960),
  селекция `battery` (у LR/TT есть в View и Fire; нужна для наведения, на долив не влияет).
- `carradiator`: только в ViewGeometry, дать это имя уже существующему компоненту `dmgZone_engine` (бокс x -0.60..0.60, y 1.092..1.642,
  z -2.96..-1.56). У TT `carradiator` ровно совпадает с боксом `dmgzone_engine` (x ±0.3, y 0.74..1.12, z -2.27..-1.92 в его единицах),
  у LR это тонкая вертикальная пластина (0.06 м по z) у задней стороны радиатора.
- Радиатор: цель действия это сама деталь, поэтому прокси должно быть в обоих LOD, а не одна селекция-имя на компоненте.

Что должен учесть скрипт (`SUG_Forester.c`), иначе селекции сами долив не откроют (расстояния ванили рассчитаны на машину в 1.8 раза меньше):
- масло: `actionfilloil.c:55-57` меряет расстояние от `GetRefillPointPosWS()` (заправочная горловина у заднего правого крыла) до игрока, предел
  `GetActionDistanceOil()` = 2.0 (`carscript.c:2275`). Моторный отсек от горловины примерно в 5.1 м; нужно переопределить `GetActionDistanceOil()`
  на около 7.0.
- тормозная: `actionfillbrakes.c:45-48` меряет расстояние до начала координат машины с пределом `GetActionDistanceFuel()` (у нас 2.7). Игрок у капота
  стоит в 3-4.5 м от начала координат; `GetActionDistanceFuel()` придётся поднять примерно до 4.5 (заправку это не ослабит: она всё равно требует
  навести курсор на компонент `refill`).
- охлаждающая: расстояние от `ptcCoolantPos` с пределом `GetActionDistanceCoolant()` (у нас 3.6) уже подходит.
- Капот: геометрия предмета «капот» стоит перед двигателем, поэтому воспользоваться этими действиями можно при открытом капоте, как у ванили (не проверено).
config.cpp менять не нужно. Не проверено оффлайн: что именно под «геометрией по умолчанию» подразумевает `GetActionComponentNameList` без аргумента LOD
(по образцам `carradiator` стоит только в View, `radiator` в View и Fire, поэтому делаем так же).

### 7.2 Руль: `drivewheel`, `drivewheel_axis` (видимое, не меняет физику)

У LR и TT: кость `drivewheel` без родителя, селекция `drivewheel` в Visual LOD, memory-ось `drivewheel_axis` (две точки в 4.6 см друг от друга,
дублированные), анимация (LR `model.cfg:172-183`, TT `model.cfg:206-216`):
`type="rotation"; source="steeringwheel"; selection="drivewheel"; axis="drivewheel_axis"; minValue=-1; maxValue=1; angle0=3.1415927; angle1=-3.1415927;`
У Forester руль есть в меше, но отдельной селекции и анимации нет (`rhd.md:153`).

Рассчитано по граням руля (тот же классификатор «steer», что `texgen.interior_classes`: компонент с `forester_interior`, ширина 0.6..0.9, глубина < 0.45,
> 500 граней; найден один, 940 граней, толщина 6 см, плоский диск): круг по МНК, радиус 0.337 м, нормаль к водителю (0.000; 0.415; 0.910), то есть наклон 24.5 градуса.

| вариант | `drivewheel_axis` точка 1 (центр) | точка 2 (на 2 см к щитку, против нормали) |
|---|---|---|
| LHD (`forester.p3d`) | (0.734; 1.624; -0.720) | (0.734; 1.616; -0.738) |
| RHD (`forester_rhd.p3d`) | (-0.760; 1.624; -0.720) | (-0.760; 1.616; -0.738) |

Остальное: селекция `drivewheel` = 940 граней этого компонента (как `dial_*` в блоке 10c `build_assets.py`: селекция внутри `body`, отдельный
меш не нужен); в `model.cfg` (шаблон в `build_config.py`, RHD из него же) кость `"drivewheel",""` в `skeletonBones` и анимация выше. Знак: ось у LR/TT
направлена к щитку, как здесь; положительное значение `steeringwheel` у них даёт -pi, то есть по часовой для водителя (то же правило, что в
`needles-research.md`, раздел 3). Если в игре руль крутится в обратную сторону, поменять знак углов. Не проверено: направление и что руки
персонажа следуют за рулём (руки анимирует персонаж, а не модель: это не точки).

### 7.3 `selection=` у слотов и `doors[]` (config; эффект не проверен)

У всех четырёх чужих модов слоты дверей, капота и багажника несут `selection` с именем селекции, в которой стоит прокси:
LR `config.cpp:2692-2713` (`doors_driver`, `Doors_codriver`, `doors_hood`, `doors_trunk`), TT `config.cpp:77-112`, Expansion LR и UAZ. У Forester `CfgSlots` для
шести слотов (`SUGForester_DriverDoors`... `SUGForester_Trunk`) `selection` нет, у четырёх слотов колёс есть. Ванильные скрипты читают `selection` слота
только для запасных колёс (`carscript.c:623-662`); остальное нативно. Предложение: добавить
`selection="doors_driver"`, `"doors_codriver"`, `"doors_cargo1"`, `"doors_cargo2"`, `"doors_hood"`, `"doors_trunk"` по слотам (все эти селекции в
p3d есть во всех LOD).
Свойство класса `doors[]` (TT `config.cpp:1373`, Expansion UAZ `:1144`, Expansion Sedan `:1190`): список слотов дверей/капота/багажника
(`SUGForester_DriverDoors`, `..CoDriverDoors`, `..Cargo1Doors`, `..Cargo2Doors`, `..Trunk`, `..Hood`). Скриптами не читается. Оба пункта безопасны
для ванильного поведения, но польза не доказана; на посадку и двери первый прогон уже работает без них.

### 7.4 Мелкие точки и селекции (косметика или неизвестно)

| что | позиция/действие | зачем | влияние |
|---|---|---|---|
| `light_1_1`, `light_2_1` (memory) | (1.112; 1.285; -3.525) и (-1.078; 1.285; -3.525) = `light_left`, `light_right` | есть у LR (копия `light_left`) и TT; скрипты не читают | неизвестно, вероятно наследие ванили |
| `light_1_2`, `light_2_2` (memory) | (1.274; 1.378; 3.541) и (-1.300; 1.378; 3.543) = центры селекций `light_1_2`, `light_2_2` | у TT на заднем фонаре; у LR копия переднего | то же |
| визуальные `dmgZone_lights_1_1/2_1` + секции в `model.cfg` | грани корпуса фары вне линзы `light_left`/`light_right` (выбирать по геометрии, не вычислял); у LR 90 граней на фару | материал `healthLevels` зоны `Reflector_*` | косметика |
| `ptcDustPos` | сейчас (0; 0; 0.04) в центре на земле; предложение (0.0; 0.05; 3.7) под задним бампером | пыль идёт «сзади» (`EVehicleVFXEffect.DUST_BEHIND`) | косметика, ванильное значение неизвестно |
| `light_left_dir`, `light_right_dir` | сейчас на 0.5 м вперёд горизонтально; у LR уклон вниз 5 градусов, у TT 13 градусов | направление луча | косметика/дальность света |
| Memory LOD для `forester_door_*`, `forester_hood`, `forester_trunk` | `ce_center` (0; 0; 0) (центр модели у всех шести в начале координат), `ce_radius` на расстоянии порядка половины большего размера модели (у двери LR 0.81 при габарите около 1.6 x 0.8), `boundingbox_min/max` по размерам модели (door_1_1: ±0.306, ±0.976, ±1.013), `invView` на внешней стороне | значок действия и превью предметов | UX |
| `class=vehicle` (Geometry, Memory), `autocenter=0` (Visual, Memory), `lodnoshadow=1` | как у LR/TT | неизвестно | не проверено |

### 7.5 Что менять НЕ нужно

Выхлоп (`ptcexhaust_start/end`: в радиусе 15 см от конца 204 грани хрома, ось почти горизонтальная назад (0; 0.02; 0.147), как у LR: оба смотрят назад),
двигатель, охлаждающая жидкость, `refill`, фары (положения внутри габарита линзы, `_dir` вперёд), задний свет, `pos_*`, `seat_con_*`, `damper`,
`wheel_X_Y_axis`, `steer_hub_*`, `drown_engine`, все `dmgZone_*`, `pos_carhorn`. Единственные чужие точки, которых нет и без которых игра обходится:
`ptcexhaust0..3` (TT: несколько выхлопов), `wheel_*` одиночные (TT), `dial_oil/voltage` (у нас нет таких приборов).

## 8. Не проверено оффлайн

- Что движок читает из memory/селекций нативно (не из скриптов): `pos_carHorn`, `dmgZone_*` memory, `wheel_*_removing`, `carcargoaccess`, `doors[]`,
  `selection=` слотов, `class=vehicle`, `autocenter` на LOD. Ванильных p3d и config у меня нет; всё про ваниль по этим пунктам выведено из LR/TT/Expansion.
- Регистронезависимость поиска имён по mixed-case в `MemoryPointExists`: по аналогии с LR/TT (`ptcexhaust_end` под `ptcExhaust_end`) работает.
- Откуда берётся имя `radiator` (геометрия самой детали или селекция прокси в LOD машины): у LR/TT есть оба, поэтому делаем оба.
- Что `GetActionComponentNameList` без аргумента берёт View LOD (вывод из расположения `carradiator`, только в View, у LR и TT).
- Как поведут себя бинарник и игра с селекциями-дублями по регистру (`SUGForester_*` и `sugforester_*`) в Visual LOD.
- Знак вращения руля и амплитуда поворота колёс (`turnFront*`: радианы или -1..1).
- Всё, что касается рантайма: аудио, частицы, свет (прогон 1 их не проверил).

## 9. Как повторить

```
python3 -I forester-mod/scripts/p3d_points.py <model.p3d> <out.json>   # LOD, Memory, селекции, свойства
```
Скрипты скачивались с `cdn.jsdelivr.net/gh/BohemiaInteractive/DayZ-Script-Diff@master/scripts/...`, p3d LR и TT с `raw.githubusercontent.com`
(`Nehr_ChisPBacon/vehicle/land rover defender/land_rover_defender.p3d`; `TrailTester/vehicles/trailtester/trailtester.p3d`, прокси в `.../proxy/`,
имена файлов строчными). Чужие файлы в репозиторий не коммитились.

## 10. Внедрено (ветка `forester/pointsfix`, [офлайн], в игре не проверено)

Координаты пересчитаны под реальный размер (`SCALE` 0.558591, кузов поднят на 0.0442): позиции берутся в `build_assets.py` из тех же
переменных, что у соседей (до масштаба), числа раздела 7 не набирались.

| пункт | что сделано | где |
|---|---|---|
| 7.1 радиатор/АКБ | прокси `radiator_car.001` (селекция `radiator`) и `battery_car.001` (`battery`) в View и Fire Geometry, позиция и ориентация как в Visual LOD (`RADIATOR_POS`, `BATTERY_POS`); `carradiator` в View Geometry копией компонента `dmgZone_engine` | `build_assets.py`, `add_geom_proxies`, после блока `refill` |
| 7.1 расстояния | замер в собранной модели: передний бампер z -2.09, `refill` (-0.79; 0.93; 1.50), `ptcCoolantPos` (0; 0.80; -1.54). Охлаждайка 1.3-1.75 м от точки: ванильных 2.0 хватает. Масло меряет от `refill` до игрока у капота 3.4-4.75 м: `GetActionDistanceOil()` = 5.0 (ваниль 2.0, `carscript.c:2275`). Тормозная меряет от начала координат (`actionfillbrakes.c:45-48`, через `GetActionDistanceFuel`, не `GetActionDistanceBrakes`) 2.8-3.1 м: `GetActionDistanceFuel()` 1.5 -> 3.2 | `SUG_Forester.c` [S+C]; в лог `SUGTEST: gameplay` добавлены oilDist и coolantDist |
| 7.2 руль | селекция `drivewheel` = 940 граней компонента классификатора «steer» в обоих визуальных LOD (внутри `body`); ось `drivewheel_axis` = центр МНК-круга и точка на 2 см к щитку (до масштаба). Центр LHD y 1.6685 до масштаба = отчёт 1.624 + подъём 0.0442; RHD x -0.760 | `build_assets.py`, блок 10d; `model.cfg` (шаблон `build_config.py`, оба закоммиченных) |
| 7.3 слоты | `selection=` у шести слотов дверей/капота/багажника; `doors[]` не добавлялся | `build_config.py`, `config.cpp` |
| 7.4 | `ptcDustPos` под задним бампером (z на 0.24 впереди `light_reverse`, на 0.05 над землёй); `light_left_dir`/`light_right_dir` на 5 градусов вниз; остальное из 7.4 пропущено | `build_assets.py` |
| раздел 6 | диапазон `steering_hub_*` не менялся; проба `SUGTEST: steerprobe` (`Car.SetSteering`/`GetSteering`, `GetAnimationPhase` для `turnFrontLeft/Right`, `steeringwheel`) | `testmission/.../init.c` |

Проверки: `check_mod.py` (добавлены `radiator`/`battery`/`carradiator` в View/Fire, `drivewheel`, `drivewheel_axis`, анимация `steeringwheel`, существование `selection=` слотов),
`rhd_check.py` (940 граней, ось к щитку, зеркало LHD/RHD), `check_sounds.py`; две пересборки LHD и `--rhd` побайтно равны.

Что проверить в игре:
1. Открыть капот, навестись на радиатор: появляются действия долива охлаждающей жидкости; на двигатель: масло и тормозная жидкость, стоя перед бампером на 0.7-1 м и сбоку у моторного отсека; наведение на АКБ.
2. Заправка по-прежнему только при наведении на `refill`.
3. Руль поворачивается вместе с колёсами (LHD и RHD); если в обратную сторону, поменять знак `angle0/angle1` анимации `drivewheel` в шаблоне.
4. Строка `steerprobe read` в RPT: `turnFront*` около +-1 значит нормированный источник; иначе поправить `steering_hub_*`.
5. Пыль идёт из-под заднего бампера, а не из центра; луч фар слегка вниз.
6. Слоты дверей, капота, багажника работают как раньше (`selection=` движок читает нативно).
