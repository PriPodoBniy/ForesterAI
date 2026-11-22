<#
.SYNOPSIS
  Starts DayZDiag offline with the built SUG_Forester mods and the play mission: you spawn on foot with a
  SUG_Forester in front of you (and the RHD one next to it when its PBO is built). The game stays open.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\play_local.ps1
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\play_local.ps1 -Window
#>
param(
    [string]$DayZ = 'D:\Steam\steamapps\common\DayZ',
    [switch]$Window
)
$mod     = Split-Path -Parent $PSScriptRoot
$main    = Join-Path $mod 'testmod\@SUG_Forester'
$rhd     = Join-Path $mod 'testmod\@SUG_Forester_RHD'
$mission = Join-Path $mod 'playmission\SUG_Play.ChernarusPlus'
$prof    = Join-Path $mod 'playprofile'
$diag    = Join-Path $DayZ 'DayZDiag_x64.exe'

if (-not (Test-Path $diag)) { "ERROR: $diag not found, pass -DayZ '<DayZ folder>'"; return }
if (-not (Test-Path (Join-Path $main 'Addons\SUG_Forester.pbo'))) { "ERROR: no built PBO, run run_cycle.ps1 -BuildOnly first"; return }

$mods = $main
if (Get-ChildItem (Join-Path $rhd 'Addons') -Filter *.pbo -ErrorAction SilentlyContinue) { $mods = "$main;$rhd" }
New-Item -ItemType Directory -Force $prof | Out-Null

$argList = @("-mod=$mods", "-mission=$mission", "-profiles=$prof", '-doLogs', '-nosplash', '-noPause', '-noBenchmark')
if ($Window) { $argList += '-window' }
Get-Process -Name DayZDiag_x64 -ErrorAction SilentlyContinue | Stop-Process -Force
$p = Start-Process -FilePath $diag -WorkingDirectory $DayZ -ArgumentList $argList -PassThru
"DayZDiag started (pid $($p.Id)), mods: $mods"
"logs: $prof"
