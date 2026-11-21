"""Static checks for the SUG_Forester addon (no game, no DayZ Tools needed).

Usage:  python check_mod.py [path\\to\\PBO\\SUG_Forester]      (default: ../PBO/SUG_Forester next to this script)
Exit code 0 = no errors (warnings allowed), 1 = errors.

What it checks:
  config.cpp  : brace balance; every #STR/$STR key exists in stringtable.csv (vanilla prefixes whitelisted);
                every SUG_Forester\\... file reference (config + rvmats) exists; every SUGForester_* slot used is declared
  model.cfg   : every animation axis exists in the Memory LOD of forester.p3d;
                every animation selection exists in the visual LOD 0 (WARNING only - may be fine via bone hierarchy)
  forester.p3d: crew points used in config exist; only the Geometry LOD carries #Mass#;
                wheel proxies + slot-named selections present in View/Fire Geometry
It cannot check what only the game/binarize can (physics, animations, sounds actually playing).
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'mlod-tools'))
import mlod  # noqa: E402

PBO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'PBO', 'SUG_Forester')
MOD = os.path.normpath(os.path.join(HERE, '..'))        # forester-mod (textures-src lives here)
VANILLA_STR = ('STR_CfgVehicleDmg_', 'STR_attachment_')
# Object Builder resolution codes
RES_GEOMETRY, RES_MEMORY, RES_VIEWGEO, RES_FIREGEO = 1e13, 1e15, 6e15, 7e15

errors, warnings = [], []
err = errors.append
warn = warnings.append


def rd(p, enc='utf-8'):
    return open(os.path.join(PBO, p), encoding=enc, errors='replace').read()


def res_is(L, r):
    return abs(L.res - r) <= r * 1e-6


cfg = rd('config.cpp')
mcfg = rd('model.cfg')

# ---- config.cpp ---------------------------------------------------------------------------------
if cfg.count('{') != cfg.count('}'):
    err('config.cpp: braces unbalanced %d/%d' % (cfg.count('{'), cfg.count('}')))
if mcfg.count('{') != mcfg.count('}'):
    err('model.cfg: braces unbalanced %d/%d' % (mcfg.count('{'), mcfg.count('}')))

keys = set()
with open(os.path.join(PBO, 'stringtable.csv'), encoding='utf-8-sig') as f:
    for row in csv.reader(f):
        if row:
            keys.add(row[0])
for k in sorted(set(re.findall(r'[#$](STR_\w+)', cfg))):
    if k not in keys and not k.startswith(VANILLA_STR):
        err('stringtable: key %s used in config.cpp but missing' % k)

texts = {'config.cpp': cfg}
data_dir = os.path.join(PBO, 'data')
for fn in sorted(os.listdir(data_dir)):
    if fn.endswith('.rvmat'):
        texts['data/' + fn] = open(os.path.join(data_dir, fn), encoding='utf-8', errors='replace').read()
nrefs = 0
for src, t in texts.items():
    for r in set(re.findall(r'"\\?(SUG_Forester\\[^"]+?\.(?:rvmat|paa|p3d|ogg|wss))"', t, re.I)):
        nrefs += 1
        rel = r.replace('\\', '/').split('/', 1)[1]
        if not os.path.exists(os.path.join(PBO, rel)):
            # a new texture has only its texgen PNG in the repo: convert_textures.ps1 (step 1 of RUN_TEST / BUILD_PBO,
            # Windows only) writes the PAA into data/ before the PBO is packed
            png = os.path.join(MOD, 'textures-src', os.path.splitext(os.path.basename(rel))[0] + '.png')
            if rel.lower().endswith('.paa') and os.path.exists(png):
                warn('%s not in data/ yet, made from textures-src PNG by convert_textures.ps1 (referenced in %s)' % (r, src))
            else:
                err('missing file %s (referenced in %s)' % (r, src))

# ---- textures / materials referenced INSIDE every p3d of the mod (face 'tex' / 'mat' strings) ----------
# rvmat must exist (error); paa must exist or have a same-named PNG in textures-src (warning, convert_textures.ps1 makes it);
# procedural '#(' textures and vanilla 'dz\' paths are skipped.
p3d_refs = set()
n_p3d = 0
veh_dir = os.path.join(PBO, 'vehicles')
for fn in sorted(os.listdir(veh_dir)):
    if not fn.lower().endswith('.p3d'):
        continue
    n_p3d += 1
    for L in mlod.parse(os.path.join(veh_dir, fn)):
        for f in L.faces:
            for s in (f['tex'], f['mat']):
                s = s.strip()
                if s and not s.startswith('#(') and s.lower().startswith('sug_forester\\'):
                    p3d_refs.add((fn, s))
n_p3d_missing = 0
for fn, s in sorted(p3d_refs):
    rel = s.replace('\\', '/').split('/', 1)[1]
    if os.path.exists(os.path.join(PBO, rel)):
        continue
    png = os.path.join(MOD, 'textures-src', os.path.splitext(os.path.basename(rel))[0] + '.png')
    if rel.lower().endswith('.paa') and os.path.exists(png):
        msg = '%s not in data/ yet, made from textures-src PNG by convert_textures.ps1 (referenced in vehicles/%s)' % (s, fn)
        if msg not in warnings:
            warn(msg)
    else:
        n_p3d_missing += 1
        err('missing file %s (referenced in vehicles/%s)' % (s, fn))
print('p3d texture/material refs: %d unique (%d p3d files), %d missing' % (len({s for _, s in p3d_refs}), n_p3d, n_p3d_missing))

declared = set(re.findall(r'name="(SUGForester_\w+)"', cfg))
for s in sorted(set(re.findall(r'"(SUGForester_\w+)"', cfg)) - declared):
    err('slot %s used but not declared in CfgSlots' % s)

# ---- forester.p3d -------------------------------------------------------------------------------
lods = mlod.parse(os.path.join(PBO, 'vehicles', 'forester.p3d'))


def sels(L):
    return {t[1].lower() for t in L.tags if mlod.is_selection(t[1])}


mem = [L for L in lods if res_is(L, RES_MEMORY)]
memsel = sels(mem[0]) if mem else set()
if not mem:
    err('forester.p3d: no Memory LOD')
vis0 = sels(lods[0])
allsel = set().union(*[sels(L) for L in lods])

for a in sorted(set(re.findall(r'axis="([^"]+)"', mcfg))):
    if a.lower() not in memsel:
        err('model.cfg axis %s not in Memory LOD' % a)
for s in sorted(set(re.findall(r'selection="([^"]+)"', mcfg))):
    if s.lower() not in vis0:
        warn('model.cfg animation selection %s not in visual LOD 0 (moves only via bone hierarchy, verify in game)' % s)

for c in sorted(set(re.findall(r'(?:getInPos|getInDir|proxyPos|actionSel)="([^"]+)"', cfg))):
    if c.lower() not in allsel:
        err('crew point/selection %s not found in any LOD' % c)

# vanilla CarScript.GetDoorConditionPointFromSelection / CanReachSeatFromDoors (carscript.c): without the seat_con_*
# memory point of a seat, ActionGetInTransport is never offered for it (nobody can get in)
SEAT_CON = {'seat_driver': 'seat_con_1_1', 'seat_codriver': 'seat_con_2_1',
            'seat_cargo1': 'seat_con_1_2', 'seat_cargo2': 'seat_con_2_2'}
for sel in sorted(set(re.findall(r'actionSel="([^"]+)"', cfg)) | ({'seat_driver', 'seat_codriver'} & allsel)):
    con = SEAT_CON.get(sel.lower())
    if con and con not in memsel:
        err('Memory LOD has no %s (door condition point for %s): players cannot get into this seat' % (con, sel))

for L in lods:
    if mlod.get_tag(L, '#Mass#') and not res_is(L, RES_GEOMETRY):
        err('#Mass# in non-Geometry LOD res=%g (binarize drops the mass)' % L.res)

wheel_slots = sorted(re.findall(r'name="(SUGForester_Wheel_\d_\d)"', cfg))
for r, label in ((RES_VIEWGEO, 'View Geometry'), (RES_FIREGEO, 'Fire Geometry')):
    Ls = [L for L in lods if res_is(L, r)]
    if not Ls:
        warn('forester.p3d: no %s LOD' % label)
        continue
    names = {t[1] for t in Ls[0].tags}
    for ws in wheel_slots:
        if ws not in names and ws.lower() not in {n.lower() for n in names}:
            err('%s: no selection %s' % (label, ws))

# points audit 7.1 / 7.2 / 7.3: fluid fill needs radiator (proxy in View + Fire Geometry) and carradiator (View Geometry);
# the steering wheel needs the drivewheel selection (visual LOD 0) and its memory axis; CfgSlots selection= must exist in the p3d
for r, label, need in ((RES_VIEWGEO, 'View Geometry', ('radiator', 'battery', 'carradiator')), (RES_FIREGEO, 'Fire Geometry', ('radiator', 'battery'))):
    Ls = [L for L in lods if res_is(L, r)]
    for n_ in need:
        if Ls and n_ not in sels(Ls[0]):
            err('%s: no selection %s (fluid fill / cursor targeting)' % (label, n_))
    if Ls and not any(t[1].lower().startswith('proxy:') and 'radiator_car' in t[1].lower() for t in Ls[0].tags):
        err('%s: no radiator_car proxy' % label)
if 'drivewheel' not in vis0:
    err('visual LOD 0: no selection drivewheel (steering wheel animation)')
if 'drivewheel_axis' not in memsel:
    err('Memory LOD: no drivewheel_axis')
if 'steeringwheel' not in mcfg:
    err('model.cfg: no steeringwheel animation')
for slot_sel in sorted(set(re.findall(r'class Slot_\w+\s*\{[^}]*?selection="([^"]+)"', cfg))):
    if slot_sel.lower() not in allsel:
        err('CfgSlots selection="%s" not found in any LOD' % slot_sel)

# ---- report -------------------------------------------------------------------------------------
print('checked %s: %d LODs, %d file refs, %d slots, %d string keys' % (os.path.normpath(PBO), len(lods), nrefs, len(declared), len(keys)))
for w in warnings:
    print('WARN ', w)
for e in errors:
    print('ERROR', e)
print('RESULT: %s (%d errors, %d warnings)' % ('FAIL' if errors else 'OK', len(errors), len(warnings)))
sys.exit(1 if errors else 0)
