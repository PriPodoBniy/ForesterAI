# Signs every PBO in @SUG_Forester\Addons (SUG_Forester, SUG_Forester_Sounds, SUG_Forester_RHD: one mod, one key) and puts the public .bikey into @SUG_Forester\Keys.
# Runs on Windows with DayZ Tools installed. NOT tested by the author of this script (written without access to Windows):
# check the DsUtils path on your machine first.
#
#   powershell -File forester-mod\scripts\sign_release.ps1
#   powershell -File forester-mod\scripts\sign_release.ps1 -KeyDir D:\keys -KeyName SUG_Forester_v1
#
# The PRIVATE key (.biprivatekey) must never be inside the repository: the script refuses a KeyDir inside the repo
# (and .gitignore ignores *.biprivatekey anyway). Keep a backup of it: losing it means every server has to swap the key.
param(
    [string]$ModDir   = (Join-Path $PSScriptRoot '..\release\@SUG_Forester'),
    [string]$KeyDir   = 'D:\ForesterAI-keys',
    [string]$KeyName  = 'SUG_Forester',
    [string]$DsUtils  = 'D:\Steam\steamapps\common\DayZ Tools\Bin\DsUtils'
)
$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$ModDir = (Resolve-Path $ModDir).Path
New-Item -ItemType Directory -Force $KeyDir | Out-Null
$KeyDir = (Resolve-Path $KeyDir).Path
# compare with a trailing separator: 'D:\ForesterAI-keys' must NOT count as inside 'D:\ForesterAI'
$sep = [IO.Path]::DirectorySeparatorChar
if (($KeyDir.TrimEnd('\', '/') + $sep).StartsWith(($repo.TrimEnd('\', '/') + $sep), [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "KeyDir '$KeyDir' is inside the repository '$repo'. Put private keys outside the repo."
}

$create = Join-Path $DsUtils 'DSCreateKey.exe'
$sign   = Join-Path $DsUtils 'DSSignFile.exe'
foreach ($t in $create, $sign) { if (-not (Test-Path $t)) { throw "Not found: $t (set -DsUtils to your DayZ Tools\Bin\DsUtils)" } }

$priv = Join-Path $KeyDir "$KeyName.biprivatekey"
$pub  = Join-Path $KeyDir "$KeyName.bikey"
if (-not (Test-Path $priv)) {
    "Creating key pair $KeyName in $KeyDir"
    Push-Location $KeyDir
    try { & $create $KeyName } finally { Pop-Location }
    if (-not (Test-Path $priv)) { throw "DSCreateKey did not produce $priv" }
}

$addons = Join-Path $ModDir 'Addons'
Get-ChildItem $addons -Filter *.bisign -ErrorAction SilentlyContinue | Remove-Item -Force
$pbos = Get-ChildItem $addons -Filter *.pbo
if (-not $pbos) { throw "No .pbo in $addons" }
foreach ($p in $pbos) {
    "Signing $($p.Name)"
    & $sign $priv $p.FullName
}

$keys = Join-Path $ModDir 'Keys'
New-Item -ItemType Directory -Force $keys | Out-Null
Copy-Item $pub $keys -Force

"=== result"
Get-ChildItem $addons, $keys | Select-Object Directory, Name, Length | Format-Table -AutoSize
"Server: copy $KeyName.bikey into the server 'keys' folder. Clients need the same signed PBOs."
