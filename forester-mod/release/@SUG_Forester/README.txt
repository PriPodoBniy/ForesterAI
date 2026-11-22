SUG Forester 0.2  -  Subaru Forester SF5 Turbo for DayZ (1.30+)
================================================================

СОДЕРЖИМО / CONTENTS
  ОДИН мод, три PBO в Addons (запуск с одним -mod=@SUG_Forester, второго мода нет):
  @SUG_Forester\Addons\SUG_Forester.pbo           машина / the car
  @SUG_Forester\Addons\SUG_Forester_Sounds.pbo    звук / sounds (обязателен для правого руля)
  @SUG_Forester\Addons\SUG_Forester_RHD.pbo       правый руль / right-hand drive, класс SUG_Forester_RHD
  (в этой папке лежит только SUG_Forester.pbo; остальные два собирает scripts\run_cycle.ps1 -BuildOnly)
  ПОДПИСЬ: PBO НЕ ПОДПИСАНЫ. Подпишите все PBO из Addons\ своим ключом (DSSignFile.exe <ваш.biprivatekey> SUG_Forester.pbo),
  положите получившийся .bisign рядом с PBO, а ваш .bikey - в keys\ сервера.
  Автоматически (из репозитория): powershell -File forester-mod\scripts\sign_release.ps1  - создаст ключ ВНЕ репозитория,
  подпишет все PBO в Addons\ и положит .bikey в @SUG_Forester\Keys\.
  server-snippets (в репозитории: forester-mod\server-snippets): types.xml.snippet, cfgspawnabletypes.xml.snippet

УСТАНОВКА НА КЛИЕНТ / CLIENT
  1. Скопировать папку @SUG_Forester в папку игры (рядом с DayZ_x64.exe), например
     D:\Steam\steamapps\common\DayZ\@SUG_Forester
  2. Запуск: параметр  -mod=@SUG_Forester  (через лаунчер: Параметры -> "Добавить локальный мод" или
     ярлык DayZ_x64.exe -mod=@SUG_Forester). Одиночная/оффлайн-игра для проверки: DayZDiag или Community Offline Mode.

УСТАНОВКА НА СЕРВЕР / SERVER
  1. Скопировать @SUG_Forester в папку сервера (рядом с DayZServer_x64.exe).
  2. Подписать PBO своим ключом (см. выше) и скопировать ваш .bikey в папку  keys\  сервера.
  3. Добавить в параметры запуска сервера  -mod=@SUG_Forester  (если модов несколько: -mod=@A;@SUG_Forester).
  4. Клиенты должны иметь тот же мод (та же версия), иначе подпись/проверка не пройдёт.
  5. ОБЯЗАТЕЛЬНО добавить записи в economy, иначе экономика удалит машину и её детали при рестарте:
     - db\types.xml            <- содержимое server-snippets\types.xml.snippet
     - cfgspawnabletypes.xml   <- (по желанию) server-snippets\cfgspawnabletypes.xml.snippet - машина будет появляться
       сразу с колёсами, дверями, капотом и багажником (аккумулятор/радиатор/свечи/фары - с шансом 40%).

КЛАССЫ / CLASSNAMES
  Машина:   SUG_Forester
  Детали:   SUG_Forester_Wheel (колесо), SUG_Forester_Wheel_Ruined (убитое колесо),
            SUG_Forester_Door_1_1 (левая передняя), SUG_Forester_Door_2_1 (правая передняя),
            SUG_Forester_Door_1_2 (левая задняя),   SUG_Forester_Door_2_2 (правая задняя),
            SUG_Forester_Hood (капот), SUG_Forester_Trunk (задняя дверь/багажник)
  Слоты:    SUGForester_Wheel_1_1.._2_2, SUGForester_DriverDoors / CoDriverDoors / Cargo1Doors / Cargo2Doors,
            SUGForester_Hood, SUGForester_Trunk. Остальное (аккумулятор, радиатор, свечи, лампы фар) - ванильное.

КАК ПОЯВИТЬСЯ / SPAWN
  - Админ-инструменты (VPP, COT, Expansion и т.п.): создать объект SUG_Forester.
  - Скриптом (init.c миссии):  Object o = GetGame().CreateObjectEx("SUG_Forester", pos, ECE_PLACE_ON_SURFACE | ECE_CREATEPHYSICS);
    CarScript car; if (Class.CastTo(car, o)) car.OnDebugSpawn();   // добавит колёса, двери, детали и заправит
  - Машина имеет 4 места, 4 двери, капот и заднюю дверь (как CivilianSedan); двигатель - заводить аккумулятор/свечи/радиатор
    как у обычных машин (под капотом).

ЧТО ПРОВЕРЕНО / VERIFIED
  Собрано (AddonBuilder+binarize), скрипты и конфиг загружаются в DayZDiag 1.30 без ошибок скриптов, машина
  создаётся, все 15 вложений (4 колеса, 4 двери, капот, багажник, АКБ, радиатор, свеча, 2 фары) присоединяются,
  состояния дверей определяются, масса 1350 кг. Вождение, анимации, внешний вид в игре НЕ проверены (нет доступа к окну игры).

ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ / KNOWN LIMITATIONS
  * Текстуры процедурные (однотонные, без деталей), звуки - ванильные (Sedan/Offroad).
  * Размеры модели ~1.8x от реального Forester (так сделана исходная модель); колесо подогнано под неё (радиус 0.589 м).
  * Углы/направления открывания дверей, капота, багажника и поворот колёс подобраны расчётом - в игре могут быть
    зеркальными; правится в model.cfg (angle0/angle1), перезапись PBO не требуется для клиентов с сервером - нужно пересобрать мод.
  * Движок пишет предупреждение PHYSICS (W) "Proxy with name 'SUGForester_Wheel_x_x' was not found in FireGeometry" -
    причина не найдена; возможное влияние: колёса/подвеска. Если машина не едет/проваливается - сообщить, это первое, что смотреть.
  * Запасного колеса нет. Окна (стёкла) - часть модели, зоны урона стёкол грубые.