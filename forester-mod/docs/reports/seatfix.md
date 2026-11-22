# Посадка в машину: «Сесть» не появляется (ветка `forester/seatfix`)

## Симптом
DayZDiag 1.30 офлайн, PBO с `forester/black-wheel-ruined`: у открытой передней двери прицел на подушку сиденья даёт только
«[+] ШАССИ», «Сесть» нет ни у одного места (LHD и RHD). Автотест при этом печатал `canReachSeatFromDoors(seat_*) 1`.

## Причина (доказано)
Курсор действий бьёт лучом по **View Geometry**, а место для посадки берётся из **компонента, в который попал луч**:
- `scripts/4_world/classes/useractionscomponent/actiontargets.c:248-255`: `new RaycastRVParams(...)` +
  `DayZPhysics.RaycastRVProxy`; тип пересечения не задан → по умолчанию `type = ObjIntersectView`
  (`scripts/3_game/global/dayzphysics.c:88`); компонент цели = `result.component` (`actiontargets.c:352`).
- `scripts/4_world/classes/useractionscomponent/actions/interact/actiongetintransport.c:46`:
  `crewIndex = transport.CrewPositionIndex(componentIndex)`, при `-1` действия нет; `:58-64` имена селекций того же компонента
  идут в `CanReachSeatFromDoors`.

В нашей View Geometry (`build_assets.py`, блок 9: VG = копия Geometry) коробки `seat_*` лежали **целиком внутри** нижнего короба
кузова (`body` + `dmgZone_chassis`, в игре y 0.39..1.00 м) и под коробом салона (`body`, y 0.94..1.42). Любой луч снаружи сначала
упирался в короб кузова → компонент «Шасси» (`$STR_CfgVehicleDmg_Chassis0`), `CrewPositionIndex = -1`, «Сесть» нет.
Офлайн-трассировка (`scripts/seat_ray_check.py`, 4 места × 4 точки взгляда × 5 точек сиденья): **до правки 0/80** лучей
попадают в сиденье (все в `body` / `body+dmgZone_chassis`), **после 80/80** на LHD и на RHD.
Автотест этого не ловил: он звал `CanReachSeatFromDoors("seat_driver", ...)` с именем напрямую, минуя компонент под курсором.
Для сравнения TrailTester (`Spurgurgle/trailbruiser`, View Geometry): салон пустой, днище ниже сидений (y 0.36..0.53), сиденья —
отдельные плоские коробки, к которым есть прямой луч.

## Что изменено
- `scripts/mlod-tools/build_assets.py`, сразу после создания VG/FG: **только во View Geometry** верх нижнего короба кузова опущен
  до низа коробок сидений (y 0.529 м в игре), низ короба салона поднят до низа крыши (1.361 м). Точки/грани/компоненты/селекции те же,
  двигаются 8 точек по y (у исходных коробок грани не горизонтальны, поэтому берутся 4 верхние / 4 нижние точки, проверяется, что это
  одна грань). Geometry (коллизия, масса) и Fire Geometry (пули, зоны урона) не тронуты. **Откат: `SUG_OLD_SEATVIEW=1`** (LHD с ним
  совпадает байт в байт с прежним генератором на той же машине; RHD совпадает с прежним закоммиченным файлом, кроме шума в 12
  нормалях, см. ниже).
- Пересобраны `PBO/SUG_Forester/vehicles/forester.p3d` и `PBO/SUG_Forester_RHD/vehicles/forester_rhd.p3d`; остальные 9 моделей
  не изменились. config.cpp / model.cfg / скрипты машины не менялись (цепочка `CrewCanGetThrough`, `GetSeatAnimationType`,
  `seat_con_*`, `IsAreaAtDoorFree` сверена с ванилью, ошибок не найдено).
- `scripts/seat_ray_check.py` — офлайн-проверка луча курсора к сиденьям (код выхода 1, если хоть один луч не в сиденье).
- Тестовая миссия `testmission/SUG_Test.ChernarusPlus/init.c`: проба `SeatRayProbe` (LHD, RHD, ванильный седан для сравнения).

## Проверки
- `check_mod.py` OK (0 ошибок, 3 предупреждения про .paa из PNG), `rhd_check.py` OK (0/1), `check_sounds.py` OK (0/0).
- `seat_ray_check.py`: LHD 80/80, RHD 80/80 (старая модель 0/80).
- Пересборка LHD и `--rhd` во временную папку: все 10 + 10 p3d совпадают с закоммиченными байт в байт.
- Замечание: сборка на Windows (Blender Python 3.13) и прежняя облачная (Linux) расходятся в 12 нормалях визуальных LOD на ~1e-17
  (точный 0 против шума libm). Закоммиченные p3d теперь собраны на Windows; при пересборке на Linux возможна та же разница
  в 12 нормалях — на игру не влияет.

## Что проверить в игре
1. Открыть каждую дверь (LHD и RHD), навести на сиденье: должно быть «Сесть» (`#get_in_vehicle`), посадка на все 4 места.
2. При закрытой двери «Сесть» быть не должно (дверь закрыта → `CrewCanGetThrough` false), только «Открыть дверь».
3. Автотест: строки `SUGTEST: seatray LHD|RHD seat k ... crew k ... OK` и `seatray ... RESULT 4 of 4`.
4. Побочный эффект, глянуть: во View Geometry салон теперь открыт, как у TrailTester; через заднюю боковину (между задней дверью и
   багажником, где нет прокси двери) курсор может «проходить» внутрь/насквозь. Пули и коллизия не меняются. Если мешает — добавить
   отдельные боковые коробки во View Geometry.
