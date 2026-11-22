# Один мод вместо двух (22.11)

Было: `@SUG_Forester` (+ `SUG_Forester_Sounds.pbo`) и отдельный мод `@SUG_Forester_RHD`, запуск `-mod=A;B`.
Стало: ОДНА папка `@SUG_Forester`, в `Addons` три PBO: `SUG_Forester.pbo`, `SUG_Forester_Sounds.pbo`, `SUG_Forester_RHD.pbo`.
Запуск с одним `-mod=...\@SUG_Forester`. Содержимое PBO, префиксы и классы не менялись (`SUG_Forester_RHD` по-прежнему
требует `SUG_Forester` и `SUG_Forester_Sounds`, имена патчей в CfgPatches сверены).

## Что поменялось для тестера и админа сервера
- Тестер: ничего не делает руками. `RUN_TEST.bat` / `BUILD_PBO.bat` сами кладут все три PBO в `@SUG_Forester\Addons`,
  zip с PBO содержит одну папку `@SUG_Forester` (`mod.cpp` + `Addons\`).
- Сервер: один мод в `-mod=`, один ключ `.bikey`, `sign_release.ps1` подписывает все PBO из `Addons` одним ключом.
  В `types.xml` / `cfgspawnabletypes.xml` записи `SUG_Forester_RHD` те же (snippets).
- Если нет `SUG_Forester_Sounds.pbo` (`-SkipSounds` или упала сборка звука), `run_cycle.ps1` убирает `SUG_Forester_RHD.pbo`
  из `Addons` и пишет `RHD PBO REMOVED ... requires SUG_Forester_Sounds.pbo`: иначе DayZ не стартует. Тест идёт без RHD-машины.

## Правки при доделке
- Удалён забытый `testmod/@SUG_Forester_RHD/mod.cpp` (старая папка мода).
- Строка в тестовой миссии: `\A` в строке Enforce Script заменён на `/` ([S], только Print).

## Проверено (офлайн, Linux, подставные AddonBuilder/DayZDiag)
- Парс всех `.ps1`: 0 ошибок. `check_mod.py`, `rhd_check.py`, `check_sounds.py`: 0 ошибок.
- `-BuildOnly`: zip = `@SUG_Forester/mod.cpp` + `Addons/` с тремя PBO. Полный прогон: DayZDiag получил один `-mod=...\@SUG_Forester`.
- `-SkipSounds` на чистой папке: RHD PBO удалён с сообщением, в zip только `SUG_Forester.pbo`.
В игре не проверялось.

## Откат
Вернуть коммит `80e4784` (раскладка из двух модов: `@SUG_Forester` + `@SUG_Forester_RHD`, `-mod=main;rhd`).
