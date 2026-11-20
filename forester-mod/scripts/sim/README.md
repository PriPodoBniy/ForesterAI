# Офлайн-симуляция сборки и теста (Linux, без DayZ)

Подставные `AddonBuilder.exe` и `DayZDiag_x64.exe` (bash-скрипты), чтобы прогнать `run_cycle.ps1` / `BUILD_PBO` /
тестовый набор целиком на Linux: проверяет логику скриптов (поиск путей, шаги, упаковка логов), а не DayZ.

```
# PowerShell 7 (один раз в контейнере):
mkdir -p /tmp/pwsh && curl -sL https://github.com/PowerShell/PowerShell/releases/download/v7.4.6/powershell-7.4.6-linux-x64.tar.gz | tar -xz -C /tmp/pwsh && chmod +x /tmp/pwsh/pwsh
# прогон на КОПИИ репы (скрипт чистит build-* и testmod):
SIM=$PWD/forester-mod/scripts/sim
/tmp/pwsh/pwsh -NoProfile -File forester-mod/scripts/run_cycle.ps1 -DayZ $SIM/DayZ -DayZTools $SIM/DayZTools -MaxSeconds 20
/tmp/pwsh/pwsh -NoProfile -File forester-mod/scripts/run_cycle.ps1 -BuildOnly -DayZTools $SIM/DayZTools
```
Парс-проверка: `/tmp/pwsh/pwsh -NoProfile -Command "[System.Management.Automation.Language.Parser]::ParseFile(...)"`.
