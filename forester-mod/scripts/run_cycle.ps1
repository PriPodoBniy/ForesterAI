param([switch]$SkipAssets, [switch]$SkipSounds, [int]$MaxSeconds = 420)
$ErrorActionPreference = 'Continue'
$tools = 'D:\ForesterAI\forester-mod\scripts\mlod-tools'
$sc = 'D:\ForesterAI\forester-mod\build-assets'; New-Item -ItemType Directory -Force $sc | Out-Null
$py = 'D:\Steam\steamapps\common\Blender\5.2\python\bin\python.exe'
$pbo = 'D:\ForesterAI\forester-mod\PBO\SUG_Forester'
if (-not $SkipAssets) {
    & $py -I "$tools\build_assets.py" "$tools\fbx_data.json" "$sc\assets" | Select-Object -Last 3
    Copy-Item "$sc\assets\forester*.p3d" "$pbo\vehicles" -Force
}
& $py -I "$tools\build_config.py" $pbo | Select-Object -Last 2
foreach ($d in 'D:\ForesterAI\forester-mod\build-0.2', 'D:\ForesterAI\forester-mod\build-temp-0.2') { Get-ChildItem $d -Force | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -Recurse } }
& 'D:\Steam\steamapps\common\DayZ Tools\Bin\AddonBuilder\AddonBuilder.exe' $pbo 'D:\ForesterAI\forester-mod\build-0.2' -prefix=SUG_Forester -temp='D:\ForesterAI\forester-mod\build-temp-0.2' -toolsDirectory='D:\Steam\steamapps\common\DayZ Tools' -include='D:\ForesterAI\forester-mod\include.lst' -clear | Out-File 'D:\ForesterAI\forester-mod\build-ab.log' -Encoding utf8
$ok = Select-String -Path 'D:\ForesterAI\forester-mod\build-ab.log' -Pattern 'Build Successful' -Quiet
"build ok: $ok"
if (-not $ok) { Get-Content 'D:\ForesterAI\forester-mod\build-ab.log' | Select-Object -Last 8; return }
Copy-Item 'D:\ForesterAI\forester-mod\build-0.2\SUG_Forester.pbo' 'D:\ForesterAI\forester-mod\testmod\@SUG_Forester\Addons\' -Force
# second addon: SUG_Forester_Sounds.pbo (engine/tyre loops), skip with -SkipSounds
if (-not $SkipSounds) { & (Join-Path $PSScriptRoot 'build_sounds.ps1') -Python $py | Select-Object -Last 4 }
Get-Process -Name DayZDiag_x64 -ErrorAction SilentlyContinue | Stop-Process -Force
$prof = 'D:\ForesterAI\forester-mod\testprofile'
Get-ChildItem $prof -File | ForEach-Object { Remove-Item $_.FullName -Force }
$p = Start-Process -FilePath 'D:\Steam\steamapps\common\DayZ\DayZDiag_x64.exe' -WorkingDirectory 'D:\Steam\steamapps\common\DayZ' -ArgumentList @('-mod=D:\ForesterAI\forester-mod\testmod\@SUG_Forester', '-mission=D:\ForesterAI\forester-mod\testmission\SUG_Test.ChernarusPlus', "-profiles=$prof", '-doLogs', '-nosplash', '-noPause', '-noBenchmark', '-window') -PassThru
$t = ''
for ($i = 0; $i -lt ($MaxSeconds / 10); $i++) {
    Start-Sleep 10
    $pr = Get-Process -Id $p.Id -ErrorAction SilentlyContinue
    if (-not $pr) { break }
    $t = $pr.MainWindowTitle
    if ($t -match 'ompile|rror') { break }
}
"game exited=$(-not $pr) title='$t' secs=$($i*10)"
Start-Sleep 3
Get-Process -Name DayZDiag_x64 -ErrorAction SilentlyContinue | Stop-Process -Force
$rpt = (Get-ChildItem $prof -Filter *.RPT | Select-Object -First 1).FullName
"=== SUGTEST / script errors"
Get-Content (Get-ChildItem $prof -Filter script_*.log | Select-Object -First 1).FullName | Select-String 'SUGTEST|SCRIPT\s+\(E\)|Can.t compile' | ForEach-Object Line
"=== error.log after car creation + RPT mentions"
$e = (Get-ChildItem $prof -Filter error_*.log | Select-Object -First 1).FullName
$l = Get-Content $e; $i = 0; for ($k = 0; $k -lt $l.Count; $k++) { if ($l[$k] -match "Load entity type 'SUG_Forester'") { $i = $k; break } }
$l[$i..($l.Count - 1)] | Where-Object { $_ -notmatch 'AUDIO|RESOURCES \(E\)|Leaked|Total Leaks|Destroying|Cleaning' } | Select-Object -First 60
Select-String -Path $rpt -Pattern 'sug_forester|SUG_Forester' -CaseSensitive:$false | Where-Object { $_.Line -notmatch 'PBO Load|FileSystem|=====|ANIMATION|^==|defines' } | Select-Object -First 30 | ForEach-Object Line


