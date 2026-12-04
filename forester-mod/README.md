# Subaru Forester DayZ mod (SUG_Forester 0.2)

Working copy of the owner's model. Original source files stay unchanged in `forester-source`.

## Layout
- `PBO/SUG_Forester/` - addon source: `config.cpp` + `model.cfg` + `scripts/4_World/SUG_Forester.c` are GENERATED / hand-maintained
  (see below), models in `vehicles/`, textures + rvmats in `data/`, `stringtable.csv`.
- `scripts/mlod-tools/` - build pipeline (run with Blender's python, no extra packages):
  - `mlod.py` MLOD reader/writer (byte-exact round trip) + helpers
  - `fbx_dump.py` + `fbx_data.json` - per-face materials and the wheel mesh taken from the two FBX files
  - `build_assets.py` - builds `forester.p3d`, door/hood/trunk item models, wheel models from `ForesterNoWhellBackUp.p3d`
  - `build_config.py` - generates `config.cpp` (from the vanilla CivilianSedan block), `model.cfg`, rvmats, stringtable
  - `texgen.py` - procedural textures (PNG; convert to PAA with DayZ Tools ImageToPAA)
- `scripts/run_cycle.ps1` - assets -> config -> AddonBuilder -> DayZDiag test mission (`testmission/`), prints SUGTEST lines + errors
- `release/@SUG_Forester` + `SUG_Forester_0.2.zip` (**NOT signed**: no .bisign/.bikey in the release; sign with `scripts/sign_release.ps1`
  before putting it on a server with signature verification), old prototype in `release/_old_0.1` and `SUG_Forester_Prototype_0.1.zip`
- `scripts/check_mod.py` - static checks (strings, file refs, slots, model.cfg axes vs Memory LOD, crew points, mass LOD, wheel proxies)
- `docs/WORKSTREAMS.md` - branch map and file ownership for parallel work
- `server-snippets/` - types.xml / cfgspawnabletypes.xml fragments

## Build (manual)
`python build_assets.py fbx_data.json <out>` -> copy `forester*.p3d` to `PBO/SUG_Forester/vehicles`; `python build_config.py PBO/SUG_Forester`;
AddonBuilder with `-include=include.lst` (`*.csv;*.c;*.rvmat;*.paa`, semicolon separated, one line).

## Findings worth remembering
- Vehicle front is -Z in DayZ models (hood at -Z, driver at +X = left-hand drive).
- Memory points need vanilla names (`pos_driver`, `wheel_1_1_axis`, `ptcexhaust_start`...). Wheel hubs (`wheel_X_Y_damper_land`)
  must be convex components in the Geometry LOD. Crew proxies need skeleton bones (crewDriver...) in model.cfg.
- Only the Geometry LOD may carry `#Mass#`; a second one (copy in View/Fire Geometry) makes binarize drop the mass (car mass = 5).
- Doors/hood/trunk are separate CarDoor items (attachment slots, own p3d); vanilla door actions work only for CarDoor entities.
- DayZDiag test harness: `-mission=testmission\SUG_Test.ChernarusPlus` spawns the car in `main()` (no menu needed), exits itself.
  The game window title "Compile error" means a script error in the mission/mod; logs are in `testprofile/` (flushed on exit).