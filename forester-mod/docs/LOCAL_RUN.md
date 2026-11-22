# Запуск у себя на ПК (Windows 10) с репозиторием

Два способа. **А** — без репы, только набор (быстро). **Б** — склонировать репу и работать в ней, в том числе с Claude Code
локально (он сам прочитает `CLAUDE.md` и `docs/HANDOFF.md`).

Пути везде без пробелов и кириллицы (иначе PowerShell 5.1 ломает аргументы `-mod=` / `-mission=`).

## Что должно стоять
- DayZ и DayZ Tools (Steam). Скрипты сами находят их через Steam и реестр.
- Для способа Б: **Git for Windows** (https://git-scm.com/download/win) — нужен и для клона, и Claude Code на Windows.
- Python 3 НЕ обязателен. Если стоит, `run_cycle.ps1` попробует пересобрать модели из исходника; для теста это не нужно
  (ключи `-SkipAssets -SkipConfig` ниже берут закоммиченные модели и конфиг как есть).
- Claude работает из РФ только через VPN; GitHub обычно без него.

## А. Только набор (без репы)
1. Распаковать `SUG_Forester_Kit_6.zip` в `C:\SUGTest`.
2. `BUILD_PBO.bat` — только PBO: `C:\SUGTest\forester-mod\SUG_Forester_PBO_<дата>.zip` (один мод `@SUG_Forester`, в `Addons` три PBO: `SUG_Forester`, `SUG_Forester_Sounds`, `SUG_Forester_RHD`).
3. `RUN_TEST.bat` — сборка + автотест в DayZDiag, в конце zip с логами `SUG_test_results_<дата>.zip`.
4. Что проверить глазами — `TESTING.md`.

## Б. Репа + Claude Code локально
1. Клон (репа приватная: Git спросит вход в GitHub через браузер):
   ```
   mkdir C:\WORK
   cd C:\WORK
   git clone -b claude/new-session-ndt8t3 https://github.com/PriPodoBniy/ForesterAI.git
   cd ForesterAI
   ```
   Обновить потом: `git pull`.
2. Сборка и тест руками (PowerShell в `C:\WORK\ForesterAI`):
   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File forester-mod\scripts\convert_textures.ps1
   powershell -NoProfile -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -BuildOnly -SkipAssets -SkipConfig
   powershell -NoProfile -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -SkipAssets -SkipConfig
   ```
   Первая строка: PNG -> PAA (ImageToPAA из DayZ Tools) в `forester-mod\PBO\SUG_Forester\data\`. Вторая: только PBO + zip.
   Третья: сборка + автотест, zip с логами в `forester-mod\`. Сгенерённые `.paa` и папки `testmod\`, `build-*` не коммитить.
3. Claude Code локально:
   - установка (PowerShell): `irm https://claude.ai/install.ps1 | iex`, затем `claude` и вход в тот же аккаунт;
     или в Claude Desktop вкладка Code → выбрать локальную папку `C:\WORK\ForesterAI`;
   - в папке репы: `claude`. Первое сообщение, например:
     «Прочитай CLAUDE.md и forester-mod/docs/HANDOFF.md. Сконвертируй текстуры, собери PBO и прогони автотест
     (run_cycle.ps1 -SkipAssets -SkipConfig), разбери SUGTEST-строки и RPT, напиши что не так.»
   - Локальная сессия может коммитить и пушить в ветку `claude/new-session-ndt8t3`; облачная потом подтянет.
4. Чтобы облачная сессия видела ПК (по желанию): обновить Claude (`claude update` и Claude Desktop), в папке репы
   `claude remote-control`, либо в приложении Claude → Code → новая сессия в окружении ПК.

## Что прислать обратно
- `SUG_test_results_<дата>.zip` (весь), скрины по пунктам `TESTING.md` (багажник, колёса на прямом и вывернутом руле,
  чёрные колёса на третьей машине, карты дверей, долив жидкостей).
