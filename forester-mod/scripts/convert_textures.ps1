<#
.SYNOPSIS
  Converts the procedural textures (forester-mod\textures-src\*.png, made by scripts\mlod-tools\texgen.py)
  into PBO\SUG_Forester\data\*.paa with DayZ Tools ImageToPAA.

.DESCRIPTION
  - File names stay the same (forester_paint_co.png -> forester_paint_co.paa), so config.cpp / rvmats / p3d need no change.
  - ImageToPAA picks the PAA format from the name suffix (_co, _ca, _nohq, _smdi, _as ...), which is why the
    suffixes must not be renamed.
  - Existing .paa files are copied to forester-mod\build-temp\paa-backup-<timestamp>\ (git-ignored) before they
    are overwritten (skip with -NoBackup).
  - Only PNGs directly in textures-src are converted (textures-src\previews\ is for humans, not for the game).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\convert_textures.ps1
  powershell -File forester-mod\scripts\convert_textures.ps1 -Only forester_paint_co,forester_paint_smdi
  powershell -File forester-mod\scripts\convert_textures.ps1 -ImageToPAA 'E:\SteamLibrary\steamapps\common\DayZ Tools\Bin\ImageToPAA\ImageToPAA.exe'
  powershell -File forester-mod\scripts\convert_textures.ps1 -DryRun       # only list what would be converted
#>
param(
    [string]$ImageToPAA = '',
    [string]$Source = '',
    [string]$Dest = '',
    [string[]]$Only = @(),
    [switch]$NoBackup,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$mod = Split-Path -Parent $PSScriptRoot                     # ...\forester-mod
if (-not $Source) { $Source = Join-Path $mod 'textures-src' }
if (-not $Dest)   { $Dest   = Join-Path $mod 'PBO\SUG_Forester\data' }

# ---- locate ImageToPAA.exe (DayZ Tools: <DayZ Tools>\Bin\ImageToPAA\ImageToPAA.exe)
if (-not $ImageToPAA) {
    $cands = @(
        'D:\Steam\steamapps\common\DayZ Tools\Bin\ImageToPAA\ImageToPAA.exe',      # same root as run_cycle.ps1
        "${env:ProgramFiles(x86)}\Steam\steamapps\common\DayZ Tools\Bin\ImageToPAA\ImageToPAA.exe",
        "$env:ProgramFiles\Steam\steamapps\common\DayZ Tools\Bin\ImageToPAA\ImageToPAA.exe"
    )
    foreach ($k in 'HKCU:\Software\Bohemia Interactive\Dayz Tools', 'HKLM:\SOFTWARE\WOW6432Node\Bohemia Interactive\Dayz Tools') {
        try {
            $p = (Get-ItemProperty -Path $k -ErrorAction Stop).path
            if ($p) { $cands = @((Join-Path $p 'Bin\ImageToPAA\ImageToPAA.exe')) + $cands }
        } catch { }
    }
    foreach ($c in $cands) { if ($c -and (Test-Path $c)) { $ImageToPAA = $c; break } }
}
if (-not $ImageToPAA -or -not (Test-Path $ImageToPAA)) {
    Write-Error "ImageToPAA.exe not found. Pass it explicitly: -ImageToPAA '<DayZ Tools>\Bin\ImageToPAA\ImageToPAA.exe'"
}
"ImageToPAA : $ImageToPAA"
"source     : $Source"
"dest       : $Dest"

$pngs = @(Get-ChildItem -Path $Source -Filter '*.png' -File | Sort-Object Name)
if ($Only.Count -gt 0) { $pngs = @($pngs | Where-Object { $Only -contains $_.BaseName }) }
if ($pngs.Count -eq 0) { Write-Error "no PNG found in $Source (run: python forester-mod\scripts\mlod-tools\texgen.py)" }

if ($DryRun) {
    foreach ($f in $pngs) { "would convert {0} -> {1}" -f $f.Name, (Join-Path $Dest ($f.BaseName + '.paa')) }
    return
}

# ---- backup the PAAs that will be replaced
if (-not $NoBackup) {
    $bak = Join-Path $mod ('build-temp\paa-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    $n = 0
    foreach ($f in $pngs) {
        $old = Join-Path $Dest ($f.BaseName + '.paa')
        if (Test-Path $old) {
            if ($n -eq 0) { New-Item -ItemType Directory -Force $bak | Out-Null }
            Copy-Item $old $bak
            $n++
        }
    }
    if ($n) { "backup     : $n old .paa -> $bak" }
}

# ---- convert (ImageToPAA <source> <destination>)
$ok = 0
$fail = @()
foreach ($f in $pngs) {
    $dst = Join-Path $Dest ($f.BaseName + '.paa')
    $t0 = (Get-Date).AddSeconds(-2)
    & $ImageToPAA $f.FullName $dst | Out-Null
    # fallback: some versions ignore the 2nd argument and write <source>.paa next to the PNG
    $side = [IO.Path]::ChangeExtension($f.FullName, '.paa')
    if (-not ((Test-Path $dst) -and (Get-Item $dst).LastWriteTime -ge $t0) -and (Test-Path $side)) {
        Move-Item -Force $side $dst
    }
    if ((Test-Path $dst) -and ((Get-Item $dst).LastWriteTime -ge $t0)) {
        "  ok    {0,-36} {1,10:N0} bytes" -f ($f.BaseName + '.paa'), (Get-Item $dst).Length
        $ok++
    } else {
        "  FAIL  {0}" -f $f.Name
        $fail += $f.Name
    }
}
"converted $ok / $($pngs.Count)"
if ($fail.Count) { "failed: $($fail -join ', ')"; exit 1 }
"next: powershell -File forester-mod\scripts\run_cycle.ps1 -SkipAssets   (rebuilds the PBO and starts the test mission)"
