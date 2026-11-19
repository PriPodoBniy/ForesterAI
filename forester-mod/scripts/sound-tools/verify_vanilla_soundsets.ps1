param(
    [string]$DZ = 'P:\DZ',
    [string]$List = (Join-Path $PSScriptRoot 'vanilla_soundsets.txt')
)
# Read-only check on the owner's P: drive (DayZ Tools "extract game data"). Nothing is copied anywhere.
#  1. every name in vanilla_soundsets.txt: is there a "class <name>" in P:\DZ\sounds (or P:\DZ) configs?
#  2. "silent engine" hypothesis: where is the vanilla class Sounds / soundSetsFilter of CivilianSedan, and does
#     CarScript (or Car) get one anywhere?
#   powershell -File forester-mod\scripts\sound-tools\verify_vanilla_soundsets.ps1
$ErrorActionPreference = 'Continue'
$files = Get-ChildItem (Join-Path $DZ 'sounds') -Recurse -Include *.cpp, *.hpp -ErrorAction SilentlyContinue
if (-not $files) { "no configs under $DZ\sounds - is the P: drive mounted / game data extracted?"; return }
$wheeled = Join-Path $DZ 'vehicles\wheeled\config.cpp'
$all = @($files) + @(Get-Item $wheeled -ErrorAction SilentlyContinue)
"=== 1. soundset / class names ($($files.Count) config files under $DZ\sounds)"
$names = Get-Content $List | Where-Object { $_ -and -not $_.TrimStart().StartsWith('#') } | ForEach-Object { ($_ -split '\s+')[0] }
foreach ($n in $names) {
    $hit = $all | Select-String -Pattern ("^\s*class\s+" + [regex]::Escape($n) + "\b") -List | Select-Object -First 1
    if ($hit) { 'FOUND    {0,-56} {1}:{2}' -f $n, $hit.Path.Replace($DZ, ''), $hit.LineNumber }
    else { 'MISSING  {0,-56} (CfgPatches names show up as "class X" too; MISSING here = do not use)' -f $n }
}
"=== 2. where vanilla vehicle class Sounds live"
$all | Select-String -Pattern 'soundSetsFilter' -List | ForEach-Object { 'soundSetsFilter in ' + $_.Path }
$all | Select-String -Pattern '^\s*class\s+(CivilianSedan|CarScript|Car)\s*(:|$|\{)' | ForEach-Object { '{0}:{1}: {2}' -f $_.Path.Replace($DZ, ''), $_.LineNumber, $_.Line.Trim() }
"If 'class CivilianSedan' appears in a sounds config with soundSetsFilter, and CarScript/Car do not, then a class"
"that inherits CarScript directly (SUG_Forester) has no engine/tyre loops without SUG_Forester_Sounds."
