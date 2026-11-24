"""Packs a self-contained test kit for someone who does not have the repository.

Usage:  python make_test_kit.py <out.zip>
Kit layout (unzip to e.g. C:\\SUGTest):
  RUN_TEST.bat              double-click: textures PNG->PAA, build the three PBOs (car, sound, RHD) into the one mod @SUG_Forester, run the DayZDiag test mission
  TESTING.md                instructions (Russian)
  forester-mod\\...         addon sources, test mission, textures, scripts
Models are NOT rebuilt by the kit (forester-source is not included): run_cycle.ps1 skips that step automatically and
uses the committed p3d. The config generator is skipped too (no vanilla P: config).
"""
import os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)                    # forester-mod

BAT = (
    '@echo off\r\n'
    'cd /d "%~dp0"\r\n'
    'echo === 1/2 textures PNG -^> PAA\r\n'
    'powershell -NoProfile -ExecutionPolicy Bypass -File "forester-mod\\scripts\\convert_textures.ps1"\r\n'
    'echo === 2/2 build + DayZDiag test\r\n'
    'powershell -NoProfile -ExecutionPolicy Bypass -File "forester-mod\\scripts\\run_cycle.ps1" %*\r\n'
    'pause\r\n'
)

BUILD_BAT = (
    '@echo off\r\n'
    'cd /d "%~dp0"\r\n'
    'echo === 1/2 textures PNG -^> PAA\r\n'
    'powershell -NoProfile -ExecutionPolicy Bypass -File "forester-mod\\scripts\\convert_textures.ps1"\r\n'
    'echo === 2/2 build PBOs only (no game)\r\n'
    'powershell -NoProfile -ExecutionPolicy Bypass -File "forester-mod\\scripts\\run_cycle.ps1" -BuildOnly %*\r\n'
    'pause\r\n'
)

INCLUDE_DIRS = ['PBO', 'testmission']
INCLUDE_FILES = [
    'include.lst', 'TESTING.md',
    'scripts/run_cycle.ps1', 'scripts/build_sounds.ps1', 'scripts/convert_textures.ps1', 'scripts/check_mod.py',
    'scripts/sound-tools/check_sounds.py', 'scripts/sound-tools/include_sounds.lst', 'scripts/sound-tools/vanilla_soundsets.txt',
    'scripts/mlod-tools/mlod.py', 'scripts/mlod-tools/build_assets.py', 'scripts/mlod-tools/build_config.py',
    'scripts/mlod-tools/texgen.py', 'scripts/mlod-tools/paint_gloss.py',
    'scripts/mlod-tools/interior_build.py', 'scripts/mlod-tools/doorcard_layout.py', 'scripts/mlod-tools/engine_build.py',
    'scripts/mlod-tools/headlight_build.py',
    'testmod/@SUG_Forester/mod.cpp',
    # right-hand-drive PBO (sources incl. forester_rhd.p3d come with PBO/SUG_Forester_RHD above; it ships inside @SUG_Forester)
    'scripts/rhd_check.py',
]


def main(out):
    files = []
    for d in INCLUDE_DIRS:
        for root, _, names in os.walk(os.path.join(MOD, d)):
            for n in names:
                files.append(os.path.relpath(os.path.join(root, n), MOD))
    files += INCLUDE_FILES
    src = os.path.join(MOD, 'textures-src')
    files += [os.path.join('textures-src', n) for n in sorted(os.listdir(src)) if n.endswith('.png')]  # no previews
    missing = [f for f in files if not os.path.isfile(os.path.join(MOD, f))]
    if missing:
        sys.exit('missing: %s' % missing)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr('RUN_TEST.bat', BAT)
        z.writestr('BUILD_PBO.bat', BUILD_BAT)
        z.write(os.path.join(MOD, 'TESTING.md'), 'TESTING.md')
        for f in sorted(set(files)):
            z.write(os.path.join(MOD, f), 'forester-mod/' + f.replace(os.sep, '/'))
    print('%s: %d files, %.1f MB' % (out, len(set(files)) + 2, os.path.getsize(out) / 1e6))


if __name__ == '__main__':
    main(sys.argv[1])
