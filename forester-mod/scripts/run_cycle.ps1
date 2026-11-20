<#
.SYNOPSIS
  SUG_Forester test cycle: [assets] -> [config] -> AddonBuilder (mod + sound PBO [+ RHD add-on]) -> DayZDiag test mission -> results zip.

.DESCRIPTION
  Portable: finds DayZ, DayZ Tools and Python by itself (Steam libraries, registry), paths can be passed explicitly.
  Steps that need things a tester may not have are skipped automatically, using the committed files instead:
    - models   (build_assets.py) need Python + forester-source\ForesterNoWhellBackUp.p3d
    - config   (build_config.py) needs Python + the vanilla P:\DZ\vehicles\wheeled\config.cpp
  Right-hand-drive add-on: when forester-mod\PBO\SUG_Forester_RHD exists (and no -SkipRHD) its model (build_assets.py --rhd),
  model.cfg (build_config.py --rhd, Python only) and PBO are built too, into testmod\@SUG_Forester_RHD\Addons, and DayZDiag
  gets -mod=<main>;<rhd>. If that build fails the test still runs with the main mod.
  At the end all logs are packed into forester-mod\SUG_test_results_<date>.zip - send that file back.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -SkipAssets
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -SkipRHD          # main mod (+ sounds) only
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -NoBuild        # PBOs already in testmod\@SUG_Forester\Addons
  powershell -ExecutionPolicy Bypass -File forester-mod\scripts\run_cycle.ps1 -DayZ 'E:\SteamLibrary\steamapps\common\DayZ' -DayZTools 'E:\SteamLibrary\steamapps\common\DayZ Tools'
#>
param(
    [switch]$SkipAssets,
    [switch]$SkipConfig,
    [switch]$SkipSounds,
    [switch]$SkipRHD,
    [switch]$NoBuild,
    [switch]$BuildOnly,
    [int]$MaxSeconds = 420,
    [string]$DayZ = '',
    [string]$DayZTools = '',
    [string]$Python = ''
)
$ErrorActionPreference = 'Continue'

$mod      = Split-Path -Parent $PSScriptRoot                 # ...\forester-mod
$tools    = Join-Path $PSScriptRoot 'mlod-tools'
$pbo      = Join-Path $mod 'PBO\SUG_Forester'
$assets   = Join-Path $mod 'build-assets\assets'
$out      = Join-Path $mod 'build-0.2'
$tmp      = Join-Path $mod 'build-temp-0.2'
$include  = Join-Path $mod 'include.lst'
$abLog    = Join-Path $mod 'build-ab.log'
$testMod  = Join-Path $mod 'testmod\@SUG_Forester'
$addons   = Join-Path $testMod 'Addons'
$mission  = Join-Path $mod 'testmission\SUG_Test.ChernarusPlus'
$prof     = Join-Path $mod 'testprofile'
$srcP3d   = Join-Path (Split-Path -Parent $mod) 'forester-source\ForesterNoWhellBackUp.p3d'
$stamp    = Get-Date -Format 'yyyyMMdd-HHmmss'
$runLog   = Join-Path $mod "build-temp\run_cycle_$stamp.txt"
# right-hand-drive add-on (optional, see .DESCRIPTION)
$pboRhd     = Join-Path $mod 'PBO\SUG_Forester_RHD'
$assetsRhd  = Join-Path $mod 'build-assets\assets-rhd'
$outRhd     = Join-Path $mod 'build-rhd'
$tmpRhd     = Join-Path $mod 'build-temp-rhd'
$abLogRhd   = Join-Path $mod 'build-ab-rhd.log'
$testModRhd = Join-Path $mod 'testmod\@SUG_Forester_RHD'
$addonsRhd  = Join-Path $testModRhd 'Addons'
$doRhd      = (-not $SkipRHD) -and (Test-Path $pboRhd)

if ($mod -match '\s' -or $mod -match '[^\x20-\x7E]') {
    "ERROR: the folder path contains spaces or non-latin letters: $mod"
    "DayZ cannot take such a -mod / -mission path. Move the folder to e.g. C:\SUGTest and run again."
    return
}
New-Item -ItemType Directory -Force (Join-Path $mod 'build-temp') | Out-Null
Start-Transcript -Path $runLog | Out-Null

function Find-First([string[]]$cands) {
    foreach ($c in $cands) { if ($c -and (Test-Path -LiteralPath $c -ErrorAction SilentlyContinue)) { return $c } }
    return ''
}

# ---- Steam libraries (registry + libraryfolders.vdf + common places) ---------------------------------------
$libs = New-Object System.Collections.Generic.List[string]
foreach ($k in 'HKCU:\Software\Valve\Steam', 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam') {
    try {
        $p = Get-ItemProperty -Path $k -ErrorAction Stop
        foreach ($v in $p.SteamPath, $p.InstallPath) { if ($v) { $libs.Add(($v -replace '/', '\')) } }
    } catch { }
}
foreach ($v in 'D:\Steam', "${env:ProgramFiles(x86)}\Steam", 'C:\Program Files (x86)\Steam', 'D:\SteamLibrary', 'E:\SteamLibrary', 'F:\SteamLibrary') { $libs.Add($v) }
foreach ($root in @($libs)) {
    if (-not $root) { continue }
    $vdf = [IO.Path]::Combine($root, 'steamapps\libraryfolders.vdf')
    if (Test-Path -LiteralPath $vdf) {
        foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) { $libs.Add(($m.Groups[1].Value -replace '\\\\', '\')) }
    }
}
$libs = @($libs | Select-Object -Unique)

if (-not $DayZ) { $DayZ = Find-First ($libs | ForEach-Object { [IO.Path]::Combine($_, 'steamapps\common\DayZ') }) }
if (-not $DayZTools) {
    $cands = @()
    foreach ($k in 'HKCU:\Software\Bohemia Interactive\Dayz Tools', 'HKLM:\SOFTWARE\WOW6432Node\Bohemia Interactive\Dayz Tools') {
        try { $v = (Get-ItemProperty -Path $k -ErrorAction Stop).path; if ($v) { $cands += $v } } catch { }
    }
    $cands += ($libs | ForEach-Object { [IO.Path]::Combine($_, 'steamapps\common\DayZ Tools') })
    $DayZTools = Find-First $cands
}
if (-not $Python) {
    $Python = Find-First ($libs | ForEach-Object { [IO.Path]::Combine($_, 'steamapps\common\Blender\5.2\python\bin\python.exe') })
    if (-not $Python) {
        foreach ($n in 'python', 'py') {
            $c = Get-Command $n -ErrorAction SilentlyContinue
            if ($c -and $c.Source -notmatch 'WindowsApps') { $Python = $c.Source; break }
        }
    }
}
$diag = if ($DayZ) { [IO.Path]::Combine($DayZ, 'DayZDiag_x64.exe') } else { '' }
$ab   = if ($DayZTools) { [IO.Path]::Combine($DayZTools, 'Bin\AddonBuilder\AddonBuilder.exe') } else { '' }

"=== environment"
"mod        : $mod"
"DayZ       : $DayZ"
"DayZDiag   : $diag  exists=$([bool]($diag -and (Test-Path $diag)))"
"DayZ Tools : $DayZTools"
"AddonBuild : $ab  exists=$([bool]($ab -and (Test-Path $ab)))"
"Python     : $Python"
if (-not $BuildOnly -and -not ($diag -and (Test-Path $diag))) { "ERROR: DayZDiag_x64.exe not found. Pass -DayZ '<path to DayZ folder>'."; Stop-Transcript | Out-Null; return }

if (-not $NoBuild) {
    if (-not ($ab -and (Test-Path $ab))) { "ERROR: AddonBuilder not found. Install DayZ Tools (Steam) or pass -DayZTools, or use -NoBuild with ready PBOs."; Stop-Transcript | Out-Null; return }

    # ---- 1. models (optional) ---------------------------------------------------------------------------
    if ($SkipAssets) { "assets     : skipped (-SkipAssets), using committed p3d" }
    elseif (-not $Python) { "assets     : skipped (no Python), using committed p3d" }
    elseif (-not (Test-Path $srcP3d)) { "assets     : skipped (no $srcP3d), using committed p3d" }
    else {
        New-Item -ItemType Directory -Force $assets | Out-Null
        & $Python -I (Join-Path $tools 'build_assets.py') (Join-Path $tools 'fbx_data.json') $assets | Select-Object -Last 3
        Copy-Item (Join-Path $assets 'forester*.p3d') (Join-Path $pbo 'vehicles') -Force
        if ($doRhd) {
            # own output folder: forester_rhd.p3d must never land in the main PBO (the copy above takes forester*.p3d)
            New-Item -ItemType Directory -Force $assetsRhd | Out-Null
            & $Python -I (Join-Path $tools 'build_assets.py') (Join-Path $tools 'fbx_data.json') $assetsRhd --rhd | Select-Object -Last 2
            Copy-Item (Join-Path $assetsRhd 'forester_rhd.p3d') (Join-Path $pboRhd 'vehicles') -Force
        }
    }

    # ---- 2. config (optional, needs the vanilla config on P:) ------------------------------------------------
    $van = if ($env:SUG_DZ_WHEELED_CONFIG) { $env:SUG_DZ_WHEELED_CONFIG } else { 'P:\DZ\vehicles\wheeled\config.cpp' }
    if ($SkipConfig) { "config     : skipped (-SkipConfig), using committed config.cpp/model.cfg" }
    elseif (-not $Python) { "config     : skipped (no Python), using committed config.cpp/model.cfg" }
    elseif (-not (Test-Path $van)) { "config     : skipped (no $van), using committed config.cpp/model.cfg" }
    else { & $Python -I (Join-Path $tools 'build_config.py') $pbo | Select-Object -Last 2 }
    # RHD model.cfg: same template, needs Python only (no vanilla config)
    if ($doRhd -and -not $SkipConfig -and $Python) { & $Python -I (Join-Path $tools 'build_config.py') --rhd $pboRhd | Select-Object -Last 1 }

    # ---- 2b. textures without a committed .paa (forester_gauges_co: the models reference it, only its PNG is in git) ---
    # RUN_TEST.bat converts textures before this script, but convert_textures.ps1 looks for ImageToPAA only in the default
    # Steam folder / registry. Here the DayZ Tools found above (or passed with -DayZTools) are used for every missing .paa,
    # otherwise AddonBuilder/binarize would meet a missing texture.
    $i2p = [IO.Path]::Combine($DayZTools, 'Bin\ImageToPAA\ImageToPAA.exe')
    $noPaa = @(Get-ChildItem (Join-Path $mod 'textures-src') -Filter '*.png' -File -ErrorAction SilentlyContinue |
        Where-Object { -not (Test-Path (Join-Path $pbo ('data\' + $_.BaseName + '.paa'))) } | ForEach-Object { $_.BaseName })
    if ($noPaa.Count -gt 0) {
        if (Test-Path $i2p) {
            "textures   : no .paa yet for $($noPaa -join ', '), converting with $i2p"
            try { & (Join-Path $PSScriptRoot 'convert_textures.ps1') -ImageToPAA $i2p -Only $noPaa -NoBackup | Select-Object -Last 2 }
            catch { "textures   : conversion failed: $_" }
        } else {
            "WARNING: no .paa for $($noPaa -join ', ') and no ImageToPAA at $i2p : the build may fail or the texture is missing."
        }
    }

    # ---- 3. AddonBuilder: SUG_Forester.pbo ---------------------------------------------------------------
    foreach ($d in $out, $tmp) {
        New-Item -ItemType Directory -Force $d | Out-Null
        Get-ChildItem $d -Force | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -Recurse }
    }
    & $ab $pbo $out -prefix=SUG_Forester -temp="$tmp" -toolsDirectory="$DayZTools" -include="$include" -clear | Out-File $abLog -Encoding utf8
    $ok = Select-String -Path $abLog -Pattern 'Build Successful' -Quiet
    "build ok   : $ok"
    if (-not $ok) {
        Get-Content $abLog | Select-Object -Last 15
        "HINT: errors about missing \dz\... files usually mean the P: project drive is not mounted / game data not extracted (DayZ Tools launcher)."
        Stop-Transcript | Out-Null; return
    }
    New-Item -ItemType Directory -Force $addons | Out-Null
    Copy-Item (Join-Path $out 'SUG_Forester.pbo') $addons -Force

    # ---- 4. second addon: SUG_Forester_Sounds.pbo (engine/tyre loops), skip with -SkipSounds ------------------
    if (-not $SkipSounds) {
        $sArgs = @{ DayZTools = $DayZTools; AddonsDir = $addons }
        if ($Python) { $sArgs.Python = $Python } else { $sArgs.SkipCheck = $true }
        & (Join-Path $PSScriptRoot 'build_sounds.ps1') @sArgs | Select-Object -Last 4
    }

    # ---- 4b. RHD add-on: SUG_Forester_RHD.pbo (needs the two PBOs above at runtime), skip with -SkipRHD ---------------
    if ($doRhd) {
        foreach ($d in $outRhd, $tmpRhd) {
            New-Item -ItemType Directory -Force $d | Out-Null
            Get-ChildItem $d -Force | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -Recurse }
        }
        New-Item -ItemType Directory -Force $addonsRhd | Out-Null
        Get-ChildItem $addonsRhd -Filter *.pbo -ErrorAction SilentlyContinue | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }
        if (-not (Test-Path (Join-Path $testModRhd 'mod.cpp'))) {
            Set-Content -Path (Join-Path $testModRhd 'mod.cpp') -Value @('name = "SUG_Forester_RHD";', 'dir = "@SUG_Forester_RHD";') -Encoding ascii
        }
        if (-not (Test-Path 'P:\SUG_Forester')) {
            "NOTE: P:\SUG_Forester not found. forester_rhd.p3d uses \SUG_Forester\data\* (textures, rvmats); if the RHD build fails"
            "      or the RHD car is untextured, link the main mod into P: once:  mklink /J P:\SUG_Forester `"$pbo`""
        }
        & $ab $pboRhd $outRhd -prefix=SUG_Forester_RHD -temp="$tmpRhd" -toolsDirectory="$DayZTools" -include="$include" -clear | Out-File $abLogRhd -Encoding utf8
        $okRhd = Select-String -Path $abLogRhd -Pattern 'Build Successful' -Quiet
        "build rhd  : $okRhd"
        if ($okRhd) {
            Copy-Item (Join-Path $outRhd 'SUG_Forester_RHD.pbo') $addonsRhd -Force
        } else {
            Get-Content $abLogRhd | Select-Object -Last 15
            "RHD add-on not built: the test runs with the main mod only."
        }
    }
}
"=== PBOs used"
Get-ChildItem $addons -Filter *.pbo -ErrorAction SilentlyContinue | ForEach-Object { '  {0,-28} {1,10:N0} bytes  {2}' -f $_.Name, $_.Length, $_.LastWriteTime }
$modArg = $testMod
if (-not $SkipRHD -and (Get-ChildItem $addonsRhd -Filter *.pbo -ErrorAction SilentlyContinue)) {
    Get-ChildItem $addonsRhd -Filter *.pbo | ForEach-Object { '  {0,-28} {1,10:N0} bytes  {2}' -f $_.Name, $_.Length, $_.LastWriteTime }
    # SUG_Forester_RHD has requiredAddons {SUG_Forester, SUG_Forester_Sounds}: without the sound PBO (-SkipSounds or a failed
    # sound build) DayZ stops at start-up with "Addon 'SUG_Forester_RHD' requires addon 'SUG_Forester_Sounds'" and the whole
    # test is lost. Then run the main mod only.
    if (Test-Path (Join-Path $addons 'SUG_Forester_Sounds.pbo')) {
        $modArg = "$testMod;$testModRhd"
    } else {
        "RHD add-on NOT loaded: it requires SUG_Forester_Sounds.pbo, which is not in $addons (the test runs with the main mod only)."
    }
}
"mods       : $modArg"

# ---- -BuildOnly: stop here, pack the ready mod folders (PBOs + mod.cpp) into one zip, do not start the game ----------
if ($BuildOnly) {
    $pboZip = Join-Path $mod "SUG_Forester_PBO_$stamp.zip"
    $parts = @($testMod)
    if (Get-ChildItem $addonsRhd -Filter *.pbo -ErrorAction SilentlyContinue) { $parts += $testModRhd }
    Compress-Archive -Path $parts -DestinationPath $pboZip -Force
    Stop-Transcript | Out-Null
    ""
    "PBO READY: $pboZip"
    "  inside: @SUG_Forester\Addons (SUG_Forester.pbo, SUG_Forester_Sounds.pbo)" + $(if ($parts.Count -gt 1) { ", @SUG_Forester_RHD\Addons (SUG_Forester_RHD.pbo)" } else { "" })
    "  NOT signed: sign with forester-mod\scripts\sign_release.ps1 (or DSSignFile) before a server with signature checks."
    return
}

# ---- 5. DayZDiag test mission (spawns the cars itself, prints SUGTEST lines, exits) ---------------------------
Get-Process -Name DayZDiag_x64 -ErrorAction SilentlyContinue | Stop-Process -Force
New-Item -ItemType Directory -Force $prof | Out-Null
Get-ChildItem $prof -File | ForEach-Object { Remove-Item $_.FullName -Force }
$p = Start-Process -FilePath $diag -WorkingDirectory $DayZ -ArgumentList @("-mod=$modArg", "-mission=$mission", "-profiles=$prof", '-doLogs', '-nosplash', '-noPause', '-noBenchmark', '-window') -PassThru
$t = ''
$pr = $null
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

"=== SUGTEST / script errors"
$sl = Get-ChildItem $prof -Filter script_*.log | Select-Object -First 1
if ($sl) { Get-Content $sl.FullName | Select-String 'SUGTEST|SCRIPT\s+\(E\)|Can.t compile' | ForEach-Object Line } else { "no script log" }
"=== error.log after car creation"
$el = Get-ChildItem $prof -Filter error_*.log | Select-Object -First 1
if ($el) {
    $l = @(Get-Content $el.FullName); $s = 0
    for ($k = 0; $k -lt $l.Count; $k++) { if ($l[$k] -match "Load entity type 'SUG_Forester'") { $s = $k; break } }
    if ($l.Count) { $l[$s..($l.Count - 1)] | Where-Object { $_ -notmatch 'AUDIO|RESOURCES \(E\)|Leaked|Total Leaks|Destroying|Cleaning' } | Select-Object -First 60 }
} else { "no error log" }
"=== RPT mentions"
$rpt = Get-ChildItem $prof -Filter *.RPT | Select-Object -First 1
if ($rpt) {
    Select-String -Path $rpt.FullName -Pattern 'sug_forester|SUG_Forester' | Where-Object { $_.Line -notmatch 'PBO Load|FileSystem|=====|ANIMATION|^==|defines' } | Select-Object -First 30 | ForEach-Object Line
}

# ---- 6. results zip --------------------------------------------------------------------------------------
Stop-Transcript | Out-Null
$zip = Join-Path $mod "SUG_test_results_$stamp.zip"
$files = @(Get-ChildItem $prof -File | Where-Object { $_.Extension -in '.log', '.RPT', '.rpt', '.mdmp' -and $_.Length -lt 50MB }) + @(Get-Item $runLog)
if (Test-Path $abLog) { $files += Get-Item $abLog }
if (Test-Path $abLogRhd) { $files += Get-Item $abLogRhd }
Compress-Archive -Path ($files | ForEach-Object FullName) -DestinationPath $zip -Force
""
"RESULTS: $zip"
"Send this zip back."
