param(
    [string]$ModRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$DayZTools = 'D:\Steam\steamapps\common\DayZ Tools',
    [string]$AddonsDir = '',
    [string]$Python = 'python',
    [switch]$SkipCheck
)
# Builds the second addon PBO SUG_Forester_Sounds.pbo (sounds workstream) with AddonBuilder, same tool paths as
# run_cycle.ps1, and copies it next to SUG_Forester.pbo into @SUG_Forester\Addons (default: testmod).
# Run run_cycle.ps1 afterwards (-SkipAssets is fine): it only replaces SUG_Forester.pbo, our PBO stays in Addons.
#   powershell -File forester-mod\scripts\build_sounds.ps1
#   powershell -File forester-mod\scripts\build_sounds.ps1 -AddonsDir D:\ForesterAI\forester-mod\release\@SUG_Forester\Addons
$ErrorActionPreference = 'Continue'
if (-not $AddonsDir) { $AddonsDir = Join-Path $ModRoot 'testmod\@SUG_Forester\Addons' }
$pbo = Join-Path $ModRoot 'PBO\SUG_Forester_Sounds'
$out = Join-Path $ModRoot 'build-temp\sounds-out'
$tmp = Join-Path $ModRoot 'build-temp\sounds-temp'
$lst = Join-Path $ModRoot 'scripts\sound-tools\include_sounds.lst'
$log = Join-Path $ModRoot 'build-temp\build-sounds-ab.log'
$ab = Join-Path $DayZTools 'Bin\AddonBuilder\AddonBuilder.exe'

if (-not $SkipCheck) {
    & $Python -I (Join-Path $ModRoot 'scripts\sound-tools\check_sounds.py') $pbo | Select-Object -Last 3
    if ($LASTEXITCODE -ne 0) { "static check failed (exit $LASTEXITCODE), not building. Use -SkipCheck to override."; return }
}
foreach ($d in $out, $tmp) {
    New-Item -ItemType Directory -Force $d | Out-Null
    Get-ChildItem $d -Force | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -Recurse }
}
# -include: only *.ogg is packed as-is (config.cpp is binarized to config.bin by AddonBuilder itself);
# stageB_draft.hpp.txt therefore never ends up in the PBO.
& $ab $pbo $out -prefix=SUG_Forester_Sounds -temp="$tmp" -toolsDirectory="$DayZTools" -include="$lst" -clear | Out-File $log -Encoding utf8
$ok = Select-String -Path $log -Pattern 'Build Successful' -Quiet
"build ok: $ok"
if (-not $ok) { Get-Content $log | Select-Object -Last 8; return }
New-Item -ItemType Directory -Force $AddonsDir | Out-Null
Copy-Item (Join-Path $out 'SUG_Forester_Sounds.pbo') $AddonsDir -Force
"copied SUG_Forester_Sounds.pbo -> $AddonsDir"
Get-ChildItem $AddonsDir -Filter *.pbo | ForEach-Object { '  {0,-28} {1,10:N0} bytes  {2}' -f $_.Name, $_.Length, $_.LastWriteTime }
"note: a server with signature checks also needs SUG_Forester_Sounds.pbo signed with the same key as SUG_Forester.pbo (release workstream)."
