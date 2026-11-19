# Отчёт потока SOUNDS (ветка `forester/sounds`)

Дата: 2026-11-19. В игре ничего не проверено: здесь нет DayZ и DayZ Tools. Всё ниже «не проверено в игре»,
пока владелец не прогонит `build_sounds.ps1` + `run_cycle.ps1`.

## 1. Вердикт по гипотезе «мотор и шины молчат»

**Гипотеза почти наверняка верна** (по косвенным доказательствам; сам ванильный конфиг звуков я не видел).
Звучат только звуки, которые проигрывает скрипт: запуск/глушение, неудачный запуск, сигнал, двери.
Луп работающего мотора (Rpm0..Rpm5, Offload), шины, занос, дождь по крыше в 0.2, скорее всего, отсутствуют.

Доказательства:

1. **В нашем аддоне нет звукового конфига.** В `PBO/SUG_Forester/config.cpp` нет `class Sounds`,
   `soundSetsFilter[]`, `soundSetsInt[]`. Собранные PBO (`release/@SUG_Forester/Addons/SUG_Forester.pbo`, `build-0.2`,
   `testmod`) тоже: `grep -a` даёт 0 совпадений по `Sounds`/`soundSetsFilter`/`_Rpm`, а `SimulationModule` и
   `ObstacleGenerator` в тех же файлах находятся, то есть поиск по PBO работает. В PBO из звуков есть только 8 имён
   из скрипта (`CivilianSedan_engine_start_SoundSet`, `..._Horn_SoundSet` и т.д.).
2. **У ванильного CivilianSedan звука нет в `vehicles\wheeled\config.cpp`.** `build_config.py` дословно копирует
   блок `class CivilianSedan` из `P:\DZ\vehicles\wheeled\config.cpp` и ничего из него не вырезает (меняются только
   имена, материалы и `SimulationModule`). В результате `class Sounds` нет. Значит, у ванили он задаётся в другом аддоне.
3. **Этот аддон, скорее всего, `DZ_Sounds_Effects`** (`DZ\sounds\hpp\config.cpp`). По StarDZ wiki, его
   `requiredAddons[]={"DZ_Data","DZ_Vehicles_Wheeled","DZ_Vehicles_Water"}`. Звуковому аддону зависимость от машин
   нужна, только если он патчит классы машин.
   Источник: https://stardz-team.github.io/DayZ-Modding-Wiki/en/08-tutorials/10-vehicle-mod (раздел SimulationModule).
4. **Публичные моды патчат `class Sounds` именно так.** DayZ-Expansion (звуковой патч своей «Волги»,
   `DayZExpansion/Sounds/Vehicles/Ground/CivilianSedan/config.cpp`, requiredAddons `{"DZ_Sounds_Effects"}`) и
   viaguy/vehicle-rework (переопределяет `class CivilianSedan: CarScript { class Sounds {...} }`, requiredAddons
   `DZ_Sounds_Effects` + `DZ_Vehicles_Wheeled`). Оба только прочитаны ради структуры, текст не скопирован.
5. **Прямое утверждение в публичной базе знаний** (DayZ-n-Chill/Agentic-Z, `skills/_shared/vehicles/new-car-day-one.md`):
   «Inheriting the base class leaves the vehicle silent, with no engine sound sets in soundSetsFilter[] ... and no error in any log».
6. **История проекта.** Прототип 0.1 был `class SUG_Forester: OffroadHatchback` (`backups/config.cpp.0.1`) и
   наследовал звук Нивы. В 0.2 родителем стал `CarScript`, и наследованный звук пропал.
   Если владелец помнит, что 0.1 «рычал», а 0.2 после запуска молчит, это подтверждение.
7. **Скриптовые звуки работают по другому пути.** Enum `CarSoundCtrl` в `scripts/3_game/vehicles/car.c` содержит только
   ENGINE, RPM, SPEED, DOORS, PLAYER (https://dayzexplorer.zeroy.com/car_8c.html), а сами лупы задаются в конфиге.
   Поэтому старт и сигнал из скрипта слышны, а лупа нет.

Не доказано: что у ванильного `CarScript`/`Car` нет своего `class Sounds` по умолчанию. Проверка на P: одной командой:
`powershell -File forester-mod\scripts\sound-tools\verify_vanilla_soundsets.ps1` (только чтение, раздел 2 вывода).

## 2. Что сделано (Stage A, без скачиваний)

- **`PBO/SUG_Forester_Sounds/`**: отдельный аддон, главный `config.cpp` не тронут.
  - `$PBOPREFIX$` = `SUG_Forester_Sounds`.
  - `config.cpp`: `CfgPatches SUG_Forester_Sounds`, `requiredAddons[]={"SUG_Forester","DZ_Sounds_Effects"}`;
    патч `class CfgVehicles { class CarScript; class SUG_Forester: CarScript { class Sounds {...} } }`:
    - `thrust=0.6; thrustTurbo=1; thrustGentle=0.3; thrustSmoothCoef=0.02; camposSmoothCoef=0.03`. Те же значения
      в Expansion (седан) и в базе знаний willy92wins (Landrover). Смысл параметров (сглаживание газа и положения
      камеры) — моя интерпретация, не проверена.
    - `soundSetsFilter[]` (снаружи): 26 ванильных soundset'ов Olga: Engine Ext Rpm0..5, Offload Ext Rpm1..5,
      Broken, шины rock/grass/gravel/gravel_dust/asphalt/water slow/fast, skid_dirt, dirt_turn, Rain_Ext.
    - `soundSetsInt[]` (в салоне): `CivilianSedan_Tires_asphalt_fast_general_INT_SoundSet`.
    - Закомментированы с `// TODO verify against P:\DZ\sounds\...` (только один публичный источник): шины ice/snow ×4,
      damper_left/right, `CivilianSedan_Wind_SoundSet`.
    - Своих `.ogg` активный конфиг **не** использует.
  - `stageB_draft.hpp.txt`: черновик Stage B (неактивен, см. §5).
- **`scripts/sound-tools/vanilla_soundsets.txt`**: каждое ванильное имя с источниками и статусом `ok` / `single`.
- **`scripts/sound-tools/check_sounds.py`**: статическая проверка второго PBO: префикс, скобки, `requiredAddons`
  содержит `SUG_Forester`; каждое имя в `soundSetsFilter/Int` определено у нас или есть в списке со статусом `ok`;
  `soundShaders` определены; все `samples[]` есть на диске. Негативные тесты: выдуманное имя, имя `single`,
  отсутствие `SUG_Forester` в requiredAddons и удалённый ogg дают ERROR.
- **`scripts/sound-tools/verify_vanilla_soundsets.ps1`**: проверка имён и гипотезы по P: (только чтение).
- **`scripts/build_sounds.ps1`**: AddonBuilder для второго PBO (те же пути DayZ Tools, что в `run_cycle.ps1`),
  перед сборкой запускает `check_sounds.py`. Пакует только `*.ogg;*.wss` (`include_sounds.lst`), поэтому черновик
  `.txt` в PBO не попадает. Промежуточные файлы лежат в `build-temp\` (уже в .gitignore). Результат копируется
  в `testmod\@SUG_Forester\Addons` (другая папка: `-AddonsDir`).
- **Stage B**: `docs/sounds-plan.md`, `scripts/sound-tools/make_loops.py`, `loops_manifest.json` (см. §5).

`python3 -I forester-mod/scripts/check_mod.py` → `RESULT: OK (0 errors, 6 warnings)` (те же 6 warnings, что и до меня).
`python3 -I forester-mod/scripts/sound-tools/check_sounds.py` → `RESULT: OK`.

Какие имена считаются подтверждёнными (подробно в `vanilla_soundsets.txt`):
- B = BastionMod `notconfig.cpp`: переобъявляет ванильные `CfgSoundSets` CivilianSedan, значит классы существуют.
- E = Expansion (experimental).
- V = viaguy/vehicle-rework.

Все `Engine_*`, `Tires_*` и `general_INT` подтверждены двумя-тремя источниками, включая B. skid_dirt, dirt_turn и
Rain_Ext подтверждены E+V. Регистр: B пишет `_EXT_`/`general_INT`, E пишет `_Ext_`/`General_Int`, и оба мода работают.
Значит, движок, судя по всему, не различает регистр в именах классов. Я взял написание B, раз B переобъявляет класс.

## 3. Как собрать и проверить в игре

```
git fetch origin && git checkout forester/sounds
powershell -File forester-mod\scripts\build_sounds.ps1          # -> testmod\@SUG_Forester\Addons\SUG_Forester_Sounds.pbo
powershell -File forester-mod\scripts\run_cycle.ps1 -SkipAssets  # заменяет только SUG_Forester.pbo, наш PBO остаётся
```

Тестовая миссия сама закрывается, поэтому слушать нужно в обычной сессии DayZDiag с тем же `-mod=...\testmod\@SUG_Forester`.

Что слушать:
- После запуска мотора ровный холостой (голос «Волги», не оппозитник: это ожидаемо для Stage A).
- Тон растёт с оборотами, слои переходят плавно. При сбросе газа другой тембр (Offload).
- Шины: шорох на асфальте, хруст на гравии, трава. Занос на грунте, дождь по крыше.
- В салоне с закрытыми дверями тише, слышен общий шум шин (`_INT`). С открытой дверью громче
  (наш `OnSound` DOORS уже есть в скрипте).
- Обороты Forester до 6800–7200, у ванильной Olga диапазон, скорее всего, ниже (не проверено). На самом верху
  тон может «задираться»: это лечит Stage B.

Ошибки в RPT / `error_*.log`, которые говорят о неправильном имени:
- `Addon 'SUG_Forester_Sounds' requires addon 'DZ_Sounds_Effects'` (или `'SUG_Forester'`): неверное имя в requiredAddons.
- Строки с `No entry` / `CfgSoundSets` / `SoundSet` и одним из наших имён: такого soundset нет. Точный текст сообщения
  я подтвердить не могу. По StarDZ, неизвестный soundset часто **молча** не играет, поэтому отсутствие ошибок ещё
  ничего не доказывает.
- Надёжная проверка в самой игре. API подтверждено: `ConfigGetTextArray` и `ConfigIsExisting` объявлены в
  `scripts/3_game/global/game.c` (DayZ-Script-Diff). Строки для тестовой миссии (`testmission/.../init.c`, не мой файл):

```c
TStringArray sets = new TStringArray;
GetGame().ConfigGetTextArray("CfgVehicles SUG_Forester Sounds soundSetsFilter", sets);
Print("SUGTEST: sounds filter " + sets.Count());          // ожидается 26; 0 = патч не применился
foreach (string s : sets)
{
	if (!GetGame().ConfigIsExisting("CfgSoundSets " + s))
		Print("SUGTEST: MISSING soundset " + s);
}
```

## 4. Вопрос владельцу (согласие на скачивание)

> **Разрешаешь скачать с freesound.org для звуков мода эти записи: 273334, 625702, 369797, 181240, 181235, 659544,
> 643122, 643124, 643125, 322922, 322923 (+ запасные 21764, 558146, 643123)?**
> Четыре из них (625702, 643122, 643124, 643125, и 21764 если понадобится) под CC-BY 4.0: в README и описании мода
> нужно будет указать авторов MilanKovanda, iainmccurdy, digifishmusic. Остальные CC0.
> Варианты ответа: **«да, все»** / **«только CC0»** (холостой из 273334, двери 558146; капот и сигнал останутся ванильными) / **«нет»**.
> Для скачивания оригиналов freesound требует вход в аккаунт, поэтому, скорее всего, скачать их придётся тебе
> (в папку вне репо, например `D:\ForesterAI\sound-src\`). Нарезку я сделаю инструментом.

## 5. Stage B (подготовлено, неактивно)

- `docs/sounds-plan.md`: файлы, лицензии, что во что превращается, целевые пути, как искать точки реза, активация.
- `scripts/sound-tools/loops_manifest.json`: 22 позиции (Rpm0..5, Offload1..5, спул, start, stop, BOV, двери,
  капот, багажник ×2, сигнал луп/короткий). `start`/`dur`/`src_rpm` = `null` до появления файлов.
- `scripts/sound-tools/make_loops.py`: только stdlib + ffmpeg. Рез, моно, 44.1 кГц, Vorbis q6, бесшовный луп
  (equal-power кроссфейд хвоста в голову, `--snap` к целому числу периодов вспышек), громкость простым усилением
  до −16 LUFS / ≤ −1 dBTP, смена тона к целевым оборотам, оценка оборотов, batch по манифесту.
  `python -I make_loops.py selftest`: 9/9 PASS на синтетике (стерео 48 кГц, гармоники вспышек 3000 об/мин + розовый шум):
  - оценка оборотов 3000;
  - ogg vorbis, 1 канал, 44100 Гц, ~30 КБ;
  - длина 2.448 с, ожидалось ≈ 2.45;
  - скачок на шве 0.0027 при 99-м перцентиле шага 0.0121 (у наивного реза 0.152 при 0.029);
  - −16.0 LUFS;
  - тон после сдвига 2500 об/мин;
  - стык при двойном проигрывании чистый;
  - one-shot с фейдами.

  Аудио не коммитится, selftest убирает за собой.
- `PBO/SUG_Forester_Sounds/stageB_draft.hpp.txt`:
  - `CfgSoundShaders`/`CfgSoundSets` для Rpm0..5, Offload1..5, спула и one-shot'ов;
  - перекрёстные фейды по `rpm factor` (окна стыкуются, сумма = 1), разделение нагрузка/сброс по `thrust`,
    салон по `doors`/`campos`;
  - базы наследуются от ванильных `baseEngineCivilianSedan_EXT_SoundSet` / `baseVehiclesCivilianSedan_SoundSet`,
    чтобы не выдумывать параметры 3D-обработки.

  Сквозная проверка на копии: 22 синтетических ogg через batch, черновик подключён `#include`,
  `check_sounds.py` → OK. Без любого ogg → ERROR.

## 6. Что владельцу проверить на P: (TODO verify)

Одной командой: `powershell -File forester-mod\scripts\sound-tools\verify_vanilla_soundsets.ps1`
1. Есть ли `class Sounds` у ванильных `CarScript`/`Car` (если есть, Stage A всё равно корректен, просто был не обязателен).
2. Имена со статусом `single`: шины ice/snow, `CivilianSedan_damper_left/right_SoundSet`, `CivilianSedan_Wind_SoundSet`.
   Если FOUND, раскомментировать в `config.cpp` и сменить статус в `vanilla_soundsets.txt` на `ok`.
3. Для Stage B:
   - что `campos` = 1 снаружи;
   - как ванильный `CivilianSedan_Horn_SoundSet` задаёт луп;
   - дальность (`range`) ванильных моторов.

## 7. Атрибуция

Для Stage A ничего не нужно: используются только ванильные звуки игры по имени, файлы в мод не входят.
Для Stage B (при «да, все»): MilanKovanda (625702), iainmccurdy (643122/643124/643125), digifishmusic (21764, если возьмём),
CC BY 4.0, с пометкой «изменено». Формат в `docs/sounds-plan.md` §6.

## 8. Заметки координатору

- `WORKSTREAMS.md` ссылается на «README в ветке» для второго PBO. README принадлежит release, поэтому инструкция здесь (§3).
  Для релиза: `SUG_Forester_Sounds.pbo` положить в `@SUG_Forester\Addons` и подписать тем же ключом.
- Для `.gitignore` правки не нужны: сборка пишет в `forester-mod/build-temp/`, он уже игнорируется.
- Сделать Stage B «по-Subaru» без скриптовой части не получится: start/stop/двери/сигнал задаются в `SUG_Forester.c`
  (gameplay). Список замен в конце `stageB_draft.hpp.txt`.

## 9. Что было недоступно

- community.bistudio.com (DayZ:Vehicle_Configuration) и freesound.org: 403 (Cloudflare).
  Лицензии звуков взяты из исследования и не перепроверены.
- Ванильные конфиги звуков (P:) отсюда недоступны: имена подтверждены только через публичные моды.
- Проверки в игре нет.
