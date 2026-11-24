"""Builds all SUG_Forester models (MLOD) from the user's source p3d + FBX dump.

Run with Blender's python:  python build_assets.py <fbx_data.json> <out_dir>
 - input  : D:\\ForesterAI\\forester-source\\ForesterNoWhellBackUp.p3d  (never modified)
 - output : forester.p3d, forester_door_{1_1,2_1,1_2,2_2}.p3d, forester_hood.p3d, forester_trunk.p3d,
            forester_wheel.p3d, forester_wheel_destroyed.p3d, forester_wheel_black.p3d (black rim variant)
fbx_data.json is produced by fbx_dump.py (Blender, headless) from the two FBX files.
"""
import sys, os, json, math, struct, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlod

# repo-relative (works on Windows D:\ForesterAI and on Linux checkouts); override with SUG_FORESTER_SRC
SRC = os.environ.get('SUG_FORESTER_SRC') or os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'forester-source', 'ForesterNoWhellBackUp.p3d'))
FBX_JSON, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
log = []

# -------------------------------------------------------------------- constants
WHEEL_R_FBX = 0.589        # radius of the supplied wheel FBX (1.178 m dia)
# Wheel radius (scale workstream, step 2): the body's wheel arches were measured around the axles (docs/reports/model.md,
# "Реальный размер, ступицы и колёса"): lip top 0.756 m (front) / 0.710 m (rear) above the axle, i.e. 28 % / 21 % of the
# 0.589 tyre: the arches were made for a bigger wheel and the car looked jacked up. New radius 0.6332 = 215/70R16
# (0.3537 m) at the body scale 2.525/4.52 = 0.5586: rear gap 0.077 (12 %), front 0.123. The FBX mesh is scaled RADIALLY
# (y, z) by WHEEL_MESH_K, the width stays 0.404. The wheel centre stays where the source put it (WHEEL_CY), so the body
# rises by 0.6332 - 0.589 = 0.0442 (DY). Rollback: SUG_OLD_WHEEL=1 (0.589, byte-identical to step 1).
OLD_WHEEL = os.environ.get('SUG_OLD_WHEEL') == '1'
WHEEL_R = WHEEL_R_FBX if OLD_WHEEL else 0.6332
WHEEL_MESH_K = WHEEL_R / WHEEL_R_FBX
# REAL SIZE (scale workstream, step 3): everything below is built in the source's units (car ~1.79x real), then ONE uniform
# scale SCALE is applied to every written p3d at the very end (block 12). SCALE = real tyre radius / model tyre radius:
# 215/70R16 = 0.2032 + 0.70 * 0.215 = 0.3537 m -> 0.3537 / 0.6332 = 0.55859 (wheelbase 4.52 -> 2.525 = real SF5).
# Rollback: SUG_NO_SCALE=1 reproduces the pre-scale build byte-for-byte.
NO_SCALE = os.environ.get('SUG_NO_SCALE') == '1'
TYRE_R_REAL = 0.3537
SCALE = 1.0 if NO_SCALE else TYRE_R_REAL / WHEEL_R
# Get-in points are about the PLAYER, not the car: after scaling they keep absolute offsets from the door skin (pre-scale
# value = absolute / SCALE). pos_* (where the player stands / is put on exit) 0.50 m outside the door (vanilla-like: the
# real-size reference cars have their pos_driver 0.5-0.65 m outside the body; it was 0.35 m on the 1.8x model), _dir
# 0.30 m toward the car, 0.05 m above ground; seat_con_* (CanReachSeatFromDoors, 1.0 m radius) stays 0.50 m outside.
DOOR_POS_OUT = 0.35 if NO_SCALE else 0.50 / SCALE
DOOR_POS_DIR = 0.30 / SCALE
DOOR_POS_DY = 0.05 / SCALE
DOOR_CON_OUT = 0.50 / SCALE
WHEEL_W = 0.404
WHEEL_MASS = 20.0          # kg in the wheel item's Geometry LOD (both reference mods use 20)
# Door / hood / tailgate items: the Geometry LOD had NO #Mass# (an item without mass in Geometry has no physics body: it hangs where
# CreateObject put it, cannot be dropped or thrown, admin-spawned parts float). 15 kg = weight=15000 g in config.cpp (docs/reports/gameplay.md,
# TUNING.md). Rollback: SUG_OLD_PARTMASS=1 reproduces the old items byte-for-byte.
PART_MASS = 15.0
OLD_PARTMASS = os.environ.get('SUG_OLD_PARTMASS') == '1'
WHEEL_CY = -1.103          # wheel centre height in model space (before lift)
WHEEL_X_SRC = 1.228      # where the FBX wheel sits in the source scene (x of its centre); the mesh is placed from here
# Wider track (owner, after kit 4: "wheels closer to the arches, outward, but not sticking out"), split front/rear after the
# review (docs/reports/review-wheels.md), then front back to the full shift (owner decision: a steered front tyre that sticks
# out of the arch is accepted). Measured on the built model (scaled): tyre outer face |x| 0.799, arch lip outer skin above the
# wheel 0.857-0.871 (+x side; the -x side is 1.4 cm wider): the tyre sat 6-8 cm inside the lip. All four wheels +0.068
# pre-scale = +3.8 cm per side (front was +0.0358 = +2.0 cm for a while: with +3.8 cm the steered tyre, maxSteeringAngle 30,
# sticks out past the lip skin by 64.7 mm above 0.25 m over the axle). Front and rear track 1.448 m (real SF5: 1.465 front /
# 1.445 rear). The hub kit (disc, caliper, knuckle, strut), memory points, geometry hub boxes and proxies follow the wheel
# centre (all read WHEELS).
# Body axis: the source body is off-centre, its paint symmetry plane is x = -0.0127 (pre-scale; 7 mm in game units, the 1.4 cm
# left/right gap asymmetry of the old build). The wheels are centred on that plane: x = BODY_AXIS_X +- WHEEL_X.
# Rollback: SUG_OLD_TRACK=1 (byte-identical to the build before the widening), SUG_OLD_AXIS=1 (wheels about x = 0).
OLD_TRACK = os.environ.get('SUG_OLD_TRACK') == '1'
OLD_AXIS = os.environ.get('SUG_OLD_AXIS') == '1'
BODY_AXIS_X = 0.0 if OLD_AXIS else -0.0127
WHEEL_X_OUT_R = 0.0 if OLD_TRACK else 0.068      # rear shift, pre-scale units (3.8 cm real)
WHEEL_X_OUT_F = 0.0 if OLD_TRACK else 0.068      # front shift, pre-scale units (3.8 cm real; was 0.0358 = 2.0 cm)
WHEEL_X_F = WHEEL_X_SRC + WHEEL_X_OUT_F
WHEEL_X_R = WHEEL_X_SRC + WHEEL_X_OUT_R
WHEEL_Z_F, WHEEL_Z_R = 0.10, 4.62
DY = -(WHEEL_CY - WHEEL_R)  # lift: wheel bottom on y = 0
DZ = -(WHEEL_Z_F + WHEEL_Z_R) / 2.0
P = 'SUG_Forester\\data\\'
MATS = {
    'Paint':    (P + 'forester_paint_co.paa',    P + 'forester_paint.rvmat'),
    'Chassis':  (P + 'forester_chassis_co.paa',  P + 'forester_chassis.rvmat'),
    'Windows':  (P + 'forester_glass_ca.paa',    P + 'forester_glass.rvmat'),
    'Interior': (P + 'forester_interior_co.paa', P + 'forester_interior.rvmat'),
}
SLOT = {  # item key -> (slot name, bone selection, anim source, item class suffix)
    'door_1_1': ('SUGForester_DriverDoors',   'doors_driver',   'DoorsDriver'),
    'door_2_1': ('SUGForester_CoDriverDoors', 'doors_codriver', 'DoorsCoDriver'),
    'door_1_2': ('SUGForester_Cargo1Doors',   'doors_cargo1',   'DoorsCargo1'),
    'door_2_2': ('SUGForester_Cargo2Doors',   'doors_cargo2',   'DoorsCargo2'),
    'hood':     ('SUGForester_Hood',          'doors_hood',     'DoorsHood'),
    'trunk':    ('SUGForester_Trunk',         'doors_trunk',    'DoorsTrunk'),
}
SRC_SEL = {'door_1_1': 'doorFL', 'door_2_1': 'doorFR', 'door_1_2': 'doorRL', 'door_2_2': 'doorRR',
           'hood': 'hood', 'trunk': 'trunk'}
FBX_OBJ = {'doorFL': 'doorFL', 'doorFR': 'doorFR', 'doorRL': 'doorRL', 'doorRR': 'doorRR', 'hood': 'hood',
           'trunk': 'trunk', 'bode': 'bode'}

# ==================================================================== RHD switch (right-hand-drive add-on @SUG_Forester_RHD)
# python build_assets.py fbx_data.json <out> --rhd   (or env SUG_RHD=1)  ->  writes forester_rhd.p3d INSTEAD of forester.p3d
# (the 8 item models are written as usual, byte-identical). Without the switch nothing below changes: every RHD step is
# guarded by 'if RHD' (blocks "R1" in section 6, "R1b" after section 7, "R2" before the 10b dial loop). Report: docs/reports/rhd.md
RHD = os.environ.get('SUG_RHD') == '1' or '--rhd' in sys.argv[3:]
# ==================================================================== INTERIOR switch (branch forester/interior, docs/reports/interior.md)
# Closing geometry against the see-through voids (back-face culling) + door cards: inner shells (reversed twins) of the
# door/hood/tailgate items and of the body paint/glass, door trim panels in the four door items, closing panels in the
# body (blocks "I1" in section 4, "I2" before the write). SUG_NO_INTERIOR=1 reproduces the models without them byte-for-byte.
INTERIOR = os.environ.get('SUG_NO_INTERIOR') != '1'
OLD_ZONEMAT = os.environ.get('SUG_OLD_ZONEMAT') == '1'
# Tailgate opening (branch forester/trunkfix-2, docs/reports/trunkfix.md): the source floor ramp is laid flat up to the closed
# tailgate and a sill trim goes down under the bumper top, instead of the flat wall + gutter that stood up in the opening
# and stuck out through the closed tailgate. SUG_OLD_TRUNKWALL=1 reproduces the wall + gutter models byte-for-byte.
OLD_TRUNKWALL = os.environ.get('SUG_OLD_TRUNKWALL') == '1'
# visual-2 (docs/reports/visual-2.md), both only with INTERIOR: end caps of the dashboard (block V2-2, before the RHD
# cabin mirroring) and the tailgate inner card (V2-3, section 4). SUG_OLD_DASHCAP=1 / SUG_OLD_TAILGATE=1 = without them.
# SUG_OLD_VISUAL2=1 = all three visual-2 rollbacks (with SUG_OLD_ENGINE, block E1): the pre-visual-2 models byte-for-byte.
OLD_VISUAL2 = os.environ.get('SUG_OLD_VISUAL2') == '1'
OLD_DASHCAP = OLD_VISUAL2 or os.environ.get('SUG_OLD_DASHCAP') == '1'
OLD_TAILGATE = OLD_VISUAL2 or os.environ.get('SUG_OLD_TAILGATE') == '1'
import interior_build as IB          # noqa: E402  (only used when INTERIOR)
import headlight_build as HB         # noqa: E402

# Откат фар к варианту с прямоугольной чашей и старой селекцией.
OLD_HEADLIGHT = os.environ.get('SUG_OLD_HEADLIGHT') == '1'
OLD_TAILGATE_TRIM = os.environ.get('SUG_OLD_TAILGATE_TRIM') == '1'

lods = mlod.parse(SRC)
R0, R1, GEO, MEM, VGEO, FGEO = lods
fbx = json.load(open(FBX_JSON))

# -------------------------------------------------------------------- 1. selection renames (all LODs)
REN = {'doorFL': 'doors_driver', 'doorFR': 'doors_codriver', 'doorRL': 'doors_cargo1', 'doorRR': 'doors_cargo2',
       'hood': 'doors_hood', 'trunk': 'doors_trunk', 'bode': 'body'}
for L in lods:
    for a, b in REN.items():
        mlod.rename_selection(L, a, b)
SEL_OF = {k: REN[v] for k, v in SRC_SEL.items()}   # item key -> new selection name

# -------------------------------------------------------------------- 2. per-face material from the FBX
grid = {}
for obj, polys in fbx.items():
    if obj == '__wheel__':
        continue
    for (x, y, z, m) in polys:
        grid.setdefault((obj, int(x * 20), int(y * 20), int(z * 20)), []).append((x, y, z, m))


def nearest_material(obj, c):
    gx, gy, gz = int(c[0] * 20), int(c[1] * 20), int(c[2] * 20)
    best = None; bd = 1e9
    r = 1
    while best is None and r < 6:
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    for (x, y, z, m) in grid.get((obj, gx + dx, gy + dy, gz + dz), ()):
                        d = (x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2
                        if d < bd:
                            bd = d; best = m
        r += 1
    return best or 'Paint'


def centroid(L, f):
    vs = [L.pts[v[0]] for v in f['verts'][:f['nv']]]
    n = len(vs)
    return (sum(p[0] for p in vs) / n, sum(p[1] for p in vs) / n, sum(p[2] for p in vs) / n)


sel_to_obj = {'body': 'bode', 'doors_driver': 'doorFL', 'doors_codriver': 'doorFR', 'doors_cargo1': 'doorRL',
              'doors_cargo2': 'doorRR', 'doors_hood': 'hood', 'doors_trunk': 'trunk'}
face_mat = {}
face_owner = {}
for sel, obj in sel_to_obj.items():
    for fi in mlod.sel_faces(R1, sel):
        face_owner[fi] = sel
        face_mat[fi] = nearest_material(obj, centroid(R1, R1.faces[fi]))
from collections import Counter
log.append('materials: %s' % dict(Counter(face_mat.values())))
assert len(face_mat) == len(R1.faces), (len(face_mat), len(R1.faces))
for L in (R0, R1):
    for fi, m in face_mat.items():
        L.faces[fi]['tex'], L.faces[fi]['mat'] = MATS[m]

# -------------------------------------------------------------------- 2b. UV fix: Chassis / Windows / Interior (model workstream, 2nd pass)
# In the source p3d UV set 0 of these materials is degenerate (every vertex at (0,1)); their real UVs are in other
# sets (measured: chassis -> set 1, glass -> set 2 (set 4 has 7 distinct points and covers 0%), interior -> set 4
# (set 3 has 4 distinct points, 3% coverage)). The engine samples set 0, so copy the chosen set into set 0 for those
# faces only: both the face records and the set-0 #UVSet# tag. '#UVSet#' layout: u32 set index, then per face,
# per vertex (u f32, v f32) in face order. Other sets and Paint faces are not touched.
GLASS_FILL_UV = (0.004, 0.004)   # V3: top-left of forester_glass_ca = unpainted fill, measured uniform over 12 x 12 texels
GLASS_FILLED = []
UV_SRC_SET = {'Chassis': (1,), 'Windows': (2, 4), 'Interior': (4, 3)}   # preferred set first; per-face fallback to the next
# when a face is degenerate (all vertices equal) in the preferred set (2 windscreen faces live in set 4, 1 interior face in set 3)


def fix_uv_set0(L, mats):
    sets = {}
    for t in L.tags:
        if t[1] == '#UVSet#':
            sets[struct.unpack_from('<I', t[2], 0)[0]] = t[2]
    if 0 not in sets:
        return 0
    off = []; o = 4
    for f in L.faces:
        off.append(o); o += 8 * f['nv']
    n = 0
    for fi, m in mats.items():
        f = L.faces[fi]
        src = None
        for cand in UV_SRC_SET.get(m, ()):
            if cand in sets and len(set(struct.unpack_from('<%df' % (2 * f['nv']), sets[cand], off[fi]))) > 2:
                src = cand
                break
        if src is None:
            # no usable set (trunk-glass faces: only set 1 is valid there, and that one is the exhaust's island).
            # V3 (visual fix): such a Windows face used to keep its degenerate set 0 (every vertex at (0,1)), i.e. one texel
            # of forester_glass_ca that is the frit (alpha 245, near-black) -> an almost opaque black rear window.
            # Point all its vertices at GLASS_FILL_UV instead: the unpainted fill of the glass atlas (50,62,64, alpha 70) =
            # the plain tinted pane every other window has between its frit dots. Face record AND set-0 tag, nothing else.
            if m == 'Windows':
                for k in range(f['nv']):
                    sets[0][off[fi] + 8 * k:off[fi] + 8 * k + 8] = struct.pack('<ff', *GLASS_FILL_UV)
                    f['verts'][k][2], f['verts'][k][3] = GLASS_FILL_UV
                GLASS_FILLED.append(fi)
            continue
        sets[0][off[fi]:off[fi] + 8 * f['nv']] = sets[src][off[fi]:off[fi] + 8 * f['nv']]
        for k in range(f['nv']):
            u, v = struct.unpack_from('<ff', sets[0], off[fi] + 8 * k)
            f['verts'][k][2] = u; f['verts'][k][3] = v
        n += 1
    return n


for _L in (R0, R1):
    log.append('uv set0 fixed on %d faces (LOD res %s)' % (fix_uv_set0(_L, face_mat), _L.res))
log.append('V3 rear-window faces without a usable UV set -> glass fill UV %s: %d (both res LODs)' % (GLASS_FILL_UV, len(GLASS_FILLED)))

# -------------------------------------------------------------------- 3. damage zones / lights (as in 0.2, on the full mesh)
moving = {}
for k, selname in SEL_OF.items():
    moving[k] = mlod.sel_faces(R1, selname)
moving_all = set(i for v in moving.values() for i in v)
cent = [centroid(R1, f) for f in R1.faces]
key, rep = {}, []
for i, p in enumerate(R1.pts):
    rep.append(key.setdefault((round(p[0], 4), round(p[1], 4), round(p[2], 4)), i))
par = list(range(len(R1.pts)))


def find(a):
    while par[a] != a:
        par[a] = par[par[a]]; a = par[a]
    return a


for f in R1.faces:
    r = [rep[v[0]] for v in f['verts'][:f['nv']]]
    for v in r[1:]:
        par[find(v)] = find(r[0])
comp_of = [find(rep[f['verts'][0][0]]) for f in R1.faces]
main_comp = Counter(comp_of).most_common(1)[0][0]
in_main = [c == main_comp for c in comp_of]


def pick(pred, main_only=True):
    return [i for i, (x, y, z) in enumerate(cent) if (in_main[i] or not main_only) and i not in moving_all and pred(x, y, z)]


WZF, WZR = WHEEL_Z_F, WHEEL_Z_R
zones = {}
zones['dmgZone_roof'] = pick(lambda x, y, z: y > 0.45)
zones['dmgZone_front'] = pick(lambda x, y, z: z < -0.75 and y < 0.0 and not (abs(abs(x) - 1.1) < 0.3 and abs(y + 0.407) < 0.2))
zones['dmgZone_back'] = pick(lambda x, y, z: z > 5.7 and y < -0.6)
zones['dmgZone_chassis'] = pick(lambda x, y, z: y < -1.0)
zones['dmgZone_fender_1_1'] = pick(lambda x, y, z: x > 1.0 and abs(z - WZF) < 0.8 and -0.95 < y < 0.0 and z < 0.9)
zones['dmgZone_fender_2_1'] = pick(lambda x, y, z: x < -1.0 and abs(z - WZF) < 0.8 and -0.95 < y < 0.0 and z < 0.9)
zones['dmgZone_fender_1_2'] = pick(lambda x, y, z: x > 1.0 and abs(z - WZR) < 0.8 and -0.95 < y < 0.0 and z > 4.45)
zones['dmgZone_fender_2_2'] = pick(lambda x, y, z: x < -1.0 and abs(z - WZR) < 0.8 and -0.95 < y < 0.0 and z > 4.45)
if OLD_HEADLIGHT:
    lenses = {
        'light_left': pick(lambda x, y, z: z < -0.95 and abs(x - 1.112) < 0.3 and abs(y + 0.407) < 0.2),
        'light_right': pick(lambda x, y, z: z < -0.95 and abs(x + 1.078) < 0.3 and abs(y + 0.407) < 0.2),
    }
else:
    lenses = HB.source_lenses(R1, (i for i in range(len(R1.faces)) if i not in moving_all),
                              DY - (WHEEL_R - 0.6332), DZ)
if not OLD_ZONEMAT:
    # Визуальные зоны получают rvmat из config.cpp. Стёкла, обивка и новые
    # линзы фар сохраняют свой материал при любом состоянии кузова.
    lens_faces = set() if OLD_HEADLIGHT else set().union(*lenses.values())
    for zone, faces in zones.items():
        zones[zone] = [i for i in faces if face_mat[i] in ('Paint', 'Chassis') and i not in lens_faces]
zones.update(lenses)
comp_faces = {}
for i, c in enumerate(comp_of):
    comp_faces.setdefault(c, []).append(i)
lampL, lampR, dash = [], [], []
for c, fl in comp_faces.items():
    if c == main_comp:
        continue
    pts_ = [R1.pts[v[0]] for i in fl for v in R1.faces[i]['verts'][:R1.faces[i]['nv']]]
    xs = [p[0] for p in pts_]; ys = [p[1] for p in pts_]; zs = [p[2] for p in pts_]
    if min(zs) > 5.6 and max(zs) < 6.2 and min(ys) > -0.7 and max(ys) < 0.0 and len(fl) < 400:
        if min(xs) > 1.0:
            lampL += fl
        elif max(xs) < -1.0:
            lampR += fl
    if 0.4 < min(xs) and max(xs) < 1.1 and 1.25 < min(zs) and max(zs) < 1.4 and (max(zs) - min(zs)) < 0.08 and len(fl) > 1000:
        dash += fl


def split3(fl):
    if not fl:
        return [], [], []
    ys = sorted(cent[i][1] for i in fl)
    lo, hi = ys[len(ys) // 3], ys[2 * len(ys) // 3]
    return ([i for i in fl if cent[i][1] >= hi], [i for i in fl if lo <= cent[i][1] < hi], [i for i in fl if cent[i][1] < lo])


bL, tL, rL = split3(lampL); bR, tR, rR = split3(lampR)
zones.update({'light_brake_1_2': bL, 'light_1_2': tL, 'light_reverse_1_2': rL,
              'light_brake_2_2': bR, 'light_2_2': tR, 'light_reverse_2_2': rR, 'light_dashboard': dash})
for k, v in zones.items():
    log.append('zone %s: %d faces' % (k, len(v)))
wins = [i for i, m in face_mat.items() if m == 'Windows' and face_owner[i] == 'body']
zones['dmgZone_windowFront'] = [i for i in wins if cent[i][2] < 2.8]
zones['dmgZone_windowBack'] = [i for i in wins if cent[i][2] >= 2.8]
for L in (R0, R1):
    for sel, faces in zones.items():
        mlod.new_selection(L, sel, faces=faces)

# -------------------------------------------------------------------- 4. item models (doors, hood, trunk)
if INTERIOR:
    # I0: the door-card region of the interior atlas (doorcard_layout.REGION) must be free in the source UVs
    _ru = IB.region_users(R1, MATS['Interior'][0])
    assert not _ru, ('source interior faces use the door-card UV region', _ru[:10])
    log.append('I0 door-card UV region (u0, v0, u1, v1) %s: no source interior face overlaps it'
               % (tuple(round(x, 4) for x in IB.DCL.REGION),))
CFG_PROP = 'CarDoors'
item_centers = {}


def build_item(key):
    sel = SEL_OF[key]
    fids = mlod.sel_faces(R1, sel)
    sub = mlod.subset_lod(R1, fids)
    pts = sub.pts
    mn = [min(p[i] for p in pts) for i in range(3)]; mx = [max(p[i] for p in pts) for i in range(3)]
    c = [(mn[i] + mx[i]) / 2 for i in range(3)]
    item_centers[key] = c
    # keep only selections that make sense in an item
    sub.tags = [t for t in sub.tags if t[1] in ('#EndOfFile#', '#UVSet#', '#SharpEdges#')]
    mlod.translate(sub, -c[0], -c[1], -c[2])
    sub.res = 1.0
    if INTERIOR:
        # I1: inner shell (reversed twin of every face: the skin is seen from inside the car / under the open lid) and,
        # for doors, the door card (interior material, door-card region of the interior atlas). All new points lie inside
        # the item's bounding box, so the hinge axes / get-in points read from the written LOD 0 (bb_of) do not move and
        # the Geometry / View / Fire boxes stay as they are.
        _n0 = len(sub.faces)
        _tw = IB.flip_faces(sub, list(range(_n0)))
        _nc = 0
        if key.startswith('door'):
            _own = set(fids)
            _obs = []
            for _fi, _f in enumerate(R1.faces):
                if _fi in _own or _f['mat'] == MATS['Windows'][1] or not _f['tex']:
                    continue
                _ps = [tuple(R1.pts[_v[0]][_k] - c[_k] for _k in range(3)) for _v in _f['verts'][:_f['nv']]]
                if all(mn[_k] - c[_k] - 0.1 < sum(_p[_k] for _p in _ps) / len(_ps) < mx[_k] - c[_k] + 0.1 for _k in range(3)):
                    for _k in range(1, _f['nv'] - 1):
                        _obs.append((_ps[0], _ps[_k], _ps[_k + 1]))
            _cf, _bb = IB.door_card(sub, _n0, key, c, _obs, DY, DZ, MATS['Interior'][0], MATS['Interior'][1], log)
            _nc = len(_cf)
            assert all(mn[_k] - c[_k] - 1e-6 <= _bb[0][_k] and _bb[1][_k] <= mx[_k] - c[_k] + 1e-6 for _k in range(3)), \
                ('door card outside the door bounding box', key, _bb, mn, mx)
        elif key == 'trunk' and not OLD_TAILGATE:
            # V2-3 (visual-2): tailgate inner card. Obstacles = body faces around the closed tailgate, without the source
            # floor ramp (block I2 lays it flat into the floor unless SUG_OLD_TRUNKWALL=1)
            _own = set(fids)
            _ramp = set() if OLD_TRUNKWALL else set(IB._trunk_ramp_faces(R1, MATS['Interior'][0], (0.0, DY, DZ)))
            assert OLD_TRUNKWALL or len(_ramp) == 10, ('trunk floor ramp', len(_ramp))
            _obs = []
            for _fi, _f in enumerate(R1.faces):
                if _fi in _own or _fi in _ramp or _f['mat'] == MATS['Windows'][1] or not _f['tex']:
                    continue
                _ps = [tuple(R1.pts[_v[0]][_k] - c[_k] for _k in range(3)) for _v in _f['verts'][:_f['nv']]]
                if all(mn[_k] - c[_k] - 0.1 < sum(_p[_k] for _p in _ps) / len(_ps) < mx[_k] - c[_k] + 0.1 for _k in range(3)):
                    for _k in range(1, _f['nv'] - 1):
                        _obs.append((_ps[0], _ps[_k], _ps[_k + 1]))
            _cf, _bb = IB.tailgate_card(sub, _n0, c, _obs, DY, BODY_AXIS_X, MATS['Interior'][0], MATS['Interior'][1], log,
                                          old_trim=OLD_TAILGATE_TRIM)
            _nc = len(_cf)
            assert all(mn[_k] - c[_k] - 1e-6 <= _bb[0][_k] and _bb[1][_k] <= mx[_k] - c[_k] + 1e-6 for _k in range(3)), \
                ('tailgate card outside the tailgate bounding box', _bb, mn, mx)
        log.append('I1 %s: %d inner-shell faces, %d door-card faces (was %d faces)' % (key, len(_tw), _nc, _n0))
    bone = SLOT[key][1]
    allf = list(range(len(sub.faces)))
    win = [i for i in allf if sub.faces[i]['mat'] == MATS['Windows'][1]]
    if OLD_ZONEMAT:
        glass_faces = set(win)
        paint = [i for i in allf if i not in glass_faces]
    else:
        paint = [i for i in allf if sub.faces[i]['mat'] == MATS['Paint'][1]]
    mlod.new_selection(sub, bone, faces=allf)
    mlod.new_selection(sub, 'dmgZone_doors', faces=paint)
    if win:
        mlod.new_selection(sub, 'dmgZone_window', faces=win)
    # geometry-type LODs: one convex box for the panel, one for the glass
    lo = [mn[i] - c[i] for i in range(3)]; hi = [mx[i] - c[i] for i in range(3)]
    out = [sub]
    for res in (1e13, 6e15, 7e15):
        g = mlod.new_lod(res)
        mlod.add_box(g, [bone, 'dmgZone_doors'], lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
        if win:
            wy0 = lo[1] + (hi[1] - lo[1]) * 0.55
            mlod.add_box(g, ['dmgZone_window'], lo[0], hi[0], wy0, hi[1], lo[2] + 0.1, hi[2] - 0.1)
        mlod.name_components(g)
        if res == 1e13 and not OLD_PARTMASS:   # item mass lives in the Geometry LOD only (a second #Mass# makes binarize drop it)
            g.tags.insert(len(g.tags) - 1, [1, '#Mass#', bytearray(struct.pack('<%df' % len(g.pts), *([PART_MASS / len(g.pts)] * len(g.pts))))])
        out.append(g)
    mlod.write(out, os.path.join(OUT, 'forester_%s.p3d' % key))
    log.append('item %s: %d faces, centre %s' % (key, len(fids), [round(v, 3) for v in c]))


for k in SLOT:
    build_item(k)

# -------------------------------------------------------------------- 5. strip moving parts from the body res LODs
keep = [i for i in range(len(R1.faces)) if i not in moving_all]
R0n = mlod.subset_lod(R0, keep); R1n = mlod.subset_lod(R1, keep)
lods[0], lods[1] = R0n, R1n
R0, R1 = R0n, R1n
log.append('body res faces: %d (was %d)' % (len(keep), len(face_mat)))

# -------------------------------------------------------------------- 6. positions
def mem_point(name):
    return [tuple(MEM.pts[i][:3]) for i in mlod.sel_points(MEM, name)]


drv = mem_point('pos driver')[0]
allc = mem_point('pos codriver')
codriver_pos = [p for p in allc if p[2] < 3.0][0]
rear = sorted([p for p in allc if p[2] > 3.0], key=lambda p: -p[0])
cargo1_pos, cargo2_pos = rear[0], rear[1]
# -------------------------------------------------------------------- R1. RHD: driver <-> front passenger (only with RHD)
# The cabin is mirrored (block R2) across the BODY symmetry plane x = RHD_C. RHD_C is measured from the paint shell: it is
# -0.0127, not 0 (61 % of paint vertices have a mirror partner within 2 mm at -0.012, 0 % at 0.000; the dashboard and
# console are built around it too). Both front positions are mirrored with the same plane, so the driver point/proxy/seat
# box lands exactly where the mirrored driver seat and steering wheel are (a plain swap with pos_codriver would put the
# driver 3.9 cm off the mirrored seat: the source points are not symmetric, +0.7274 vs -0.7143).
# Names stay: pos_driver/crewDriver/seat_driver = driver (now car's right, -X), *_codriver = passenger (now +X).
# Everything built from drv/codriver_pos follows: memory pos_*(_dir), crew proxies (res LODs, View/Fire Geometry),
# seat_* boxes (Geometry/View/Fire). Rear seats (cargo1 +X, cargo2 -X) are not touched.
if RHD:
    _px = [R1.pts[v[0]][0] for f in R1.faces if f['tex'] == MATS['Paint'][0] for v in f['verts'][:f['nv']]]
    RHD_C = round((min(_px) + max(_px)) / 2.0, 4)

    def rhd_mx(p):
        return (2.0 * RHD_C - p[0], p[1], p[2])
    log.append('RHD: mirror plane x=%.4f (paint x %.4f..%.4f); driver %s -> %s, co-driver %s -> %s'
               % (RHD_C, min(_px), max(_px), [round(v, 4) for v in drv], [round(v, 4) for v in rhd_mx(drv)],
                  [round(v, 4) for v in codriver_pos], [round(v, 4) for v in rhd_mx(codriver_pos)]))
    drv, codriver_pos = rhd_mx(drv), rhd_mx(codriver_pos)
WHEELS = {'wheel_1_1': (BODY_AXIS_X + WHEEL_X_F, WHEEL_CY, WHEEL_Z_F), 'wheel_2_1': (BODY_AXIS_X - WHEEL_X_F, WHEEL_CY, WHEEL_Z_F),
          'wheel_1_2': (BODY_AXIS_X + WHEEL_X_R, WHEEL_CY, WHEEL_Z_R), 'wheel_2_2': (BODY_AXIS_X - WHEEL_X_R, WHEEL_CY, WHEEL_Z_R)}
NIVA_WHEELS = os.environ.get('NIVA_WHEELS') == '1'
SLOT_WHEEL = {k: ('NivaWheel_' if NIVA_WHEELS else 'SUGForester_Wheel_') + k[-3:] for k in ('wheel_1_1', 'wheel_2_1', 'wheel_1_2', 'wheel_2_2')}
WHEEL_PROXY = '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivawheel' if NIVA_WHEELS else '\\SUG_Forester\\vehicles\\forester_wheel'

# -------------------------------------------------------------------- 7. memory LOD
MEM.pts = []; MEM.normals = []; MEM.faces = []
MEM.tags = [t for t in MEM.tags if not mlod.is_selection(t[1]) and t[1] not in ('#Mass#', '#Selected#')]


def mp(name, *pts):
    mlod.new_selection(MEM, name, points=[mlod.add_point(MEM, *p) for p in pts])


mp('carcargoaccess', (-0.001, 0.0, 5.432))
mp('pos_fuel', (-1.416, -0.073, 5.051))
mp('refill', (-1.416, -0.073, 5.051))   # vanilla Transport fuel filler point = same position as pos_fuel (model workstream, 2nd pass)
mp('ptcexhaust_start', (0.713, -1.195, 6.199)); mp('ptcexhaust_end', (0.713, -1.175, 6.346))
# points audit 7.4: the beam direction point is 0.5 m ahead of the lamp and tilted 5 deg DOWN (Land Rover 5 deg, TrailTester 13)
LIGHT_DIR_DROP = 0.5 * math.tan(math.radians(5.0))
mp('light_left', (1.112, -0.407, -1.165));  mp('light_left_dir', (1.112, -0.407 - LIGHT_DIR_DROP, -1.665))
mp('light_right', (-1.078, -0.407, -1.165)); mp('light_right_dir', (-1.078, -0.407 - LIGHT_DIR_DROP, -1.665))
mp('light_reverse', (0.0, -0.2, 6.3))
mp('pos_carhorn', (0.0, -0.45, -1.0))
mp('ptcenginepos', (0.0, -0.40, -0.1)); mp('ptccoolantpos', (0.0, -0.30, -0.4))
# points audit 7.4: dust used to start on the ground under the body centre (z 2.4 pre-translate); now 0.24 forward
# of light_reverse (the rear bumper, z 6.3), 0.05 above the ground, centred. Pre-scale units like the neighbouring points.
mp('ptcdustpos', (0.0, WHEEL_CY - WHEEL_R + 0.05, 6.3 - 0.24))
mp('drown_engine', (0.0, -0.9, 0.2))
for k, (x, y, z) in WHEELS.items():
    out_sign = 1 if x > 0 else -1
    mp(k + '_axis', (x + 0.25, y, z), (x - 0.25, y, z))
    mp(k + '_damper_land', (x, y, z))
    mp(k + '_removing', (x + out_sign * 0.6, y, z))
    if k.endswith('_1'):
        mp(k.replace('wheel', 'steer_hub') + '_axis', (x, y - 0.3, z), (x, y + 0.3, z))
    # damper translation axis: exactly 1 m long, pointing up (+Y). A "translation" animation moves by
    # offset * (distance of the two axis points), so 1 m keeps model.cfg offset0/offset1 in metres.
    # Without an axis binarize wrote offset0=offset1=0 (checked in the built 0.2 PBO): dampers never moved.
    mp(k.replace('wheel', 'damper') + '_axis', (x, y, z), (x, y + 1.0, z))
mp('dmgZone_front', (0.0, -0.45, -1.3)); mp('dmgZone_back', (0.0, -0.30, 6.3)); mp('dmgZone_roof', (0.0, 0.95, 2.8))
mp('dmgZone_fender_1_1', (1.45, -0.45, WHEEL_Z_F)); mp('dmgZone_fender_2_1', (-1.40, -0.45, WHEEL_Z_F))
mp('dmgZone_fender_1_2', (1.45, -0.45, WHEEL_Z_R)); mp('dmgZone_fender_2_2', (-1.40, -0.45, WHEEL_Z_R))
mp('dmgZone_lights_1_1', (1.112, -0.407, -1.165)); mp('dmgZone_lights_2_1', (-1.078, -0.407, -1.165))
mp('dmgZone_windowFront', (0.0, 0.40, 1.30)); mp('dmgZone_windowBack', (0.0, 0.45, 5.45))
mp('dmgZone_engine', (0.0, -0.45, -0.1))

# door hinge axes (front edge of the doors, rear edge of hood, top front edge of the tailgate)
def bb_of(key):
    c = item_centers[key]
    sub_pts = mlod.parse(os.path.join(OUT, 'forester_%s.p3d' % key))[0].pts
    lo = [min(p[i] for p in sub_pts) + c[i] for i in range(3)]; hi = [max(p[i] for p in sub_pts) + c[i] for i in range(3)]
    return lo, hi


lo, hi = bb_of('door_1_1'); mp('axis_doors_driver', (hi[0] - 0.05, lo[1], lo[2] + 0.03), (hi[0] - 0.05, hi[1], lo[2] + 0.03))
lo, hi = bb_of('door_2_1'); mp('axis_doors_codriver', (lo[0] + 0.05, lo[1], lo[2] + 0.03), (lo[0] + 0.05, hi[1], lo[2] + 0.03))
lo, hi = bb_of('door_1_2'); mp('axis_doors_cargo1', (hi[0] - 0.05, lo[1], lo[2] + 0.03), (hi[0] - 0.05, hi[1], lo[2] + 0.03))
lo, hi = bb_of('door_2_2'); mp('axis_doors_cargo2', (lo[0] + 0.05, lo[1], lo[2] + 0.03), (lo[0] + 0.05, hi[1], lo[2] + 0.03))
lo, hi = bb_of('hood');     mp('axis_doors_hood', (lo[0], hi[1], hi[2] - 0.05), (hi[0], hi[1], hi[2] - 0.05))
lo, hi = bb_of('trunk');    mp('axis_doors_trunk', (lo[0], hi[1], lo[2] + 0.05), (hi[0], hi[1], lo[2] + 0.05))
# -------------------------------------------------------------------- R1b. RHD: door condition points seat_con_* (only with RHD)
# Vanilla ActionGetInTransport.ActionCondition needs CarScript.CanReachSeatFromDoors(seat selection, player pos, 1.0): the
# memory point GetDoorConditionPointFromSelection() names (seat_driver -> seat_con_1_1, seat_codriver -> seat_con_2_1,
# seat_cargo1 -> seat_con_1_2, seat_cargo2 -> seat_con_2_2; carscript.c) must exist and be within 1 m of the player,
# height ignored. forester.p3d has none of them (main-mod issue, see the report). The RHD model gets them, mapped by SEAT,
# not by side: seat_con_1_1 (driver) stands outside the RIGHT front door. Each point: 0.5 m outside the door skin,
# ground height, at the seat's z.
# Coordinator fix: the LHD model needs the same points (without them nobody can get into SUG_Forester at all), so they are
# built for both variants; LHD maps them to the doors on the seat's own side (driver = left front door_1_1).
_SEAT_CON = ((('seat_con_1_1', 'door_2_1', drv), ('seat_con_2_1', 'door_1_1', codriver_pos)) if RHD else
             (('seat_con_1_1', 'door_1_1', drv), ('seat_con_2_1', 'door_2_1', codriver_pos))) + \
            (('seat_con_1_2', 'door_1_2', cargo1_pos), ('seat_con_2_2', 'door_2_2', cargo2_pos))
for _name, _key, _seat in _SEAT_CON:
    lo, hi = bb_of(_key)
    assert (_seat[0] > 0) == (lo[0] + hi[0] > 0) and lo[2] < _seat[2] < hi[2], (_name, _key, lo, hi, _seat)
    mp(_name, (hi[0] + DOOR_CON_OUT if _seat[0] > 0 else lo[0] - DOOR_CON_OUT, WHEEL_CY - WHEEL_R, _seat[2]))
    log.append('%s: %s outside %s at x=%.3f z=%.3f (door z %.3f..%.3f)'
               % ('RHD' if RHD else 'LHD', _name, _key, hi[0] + DOOR_CON_OUT if _seat[0] > 0 else lo[0] - DOOR_CON_OUT, _seat[2], lo[2], hi[2]))

# -------------------------------------------------------------------- R1c. get-in points pos_* OUTSIDE the doors (both variants)
# Vanilla/working mods (Land Rover pos_driver x=+1.54, TrailTester x=+1.50) put pos_X outside the door with pos_X_dir pointing
# INTO the car; Transport.IsAreaAtDoorFree builds its check box from the crew entry point, so with the points on the seat
# the door area was never checked (players could exit inside the car). The crew proxies and seat_* boxes keep drv/
# codriver_pos/cargo*_pos (on the seats); only these memory points move: 0.35 m outside the door's outer x extent, at the
# seat's z, ground + 0.05 m; _dir 0.3 m toward the car centre (same y, z). Doors are mapped by seat (as seat_con_*), so in
# RHD the driver's points are at the right (-X) front door.
for _name, _key, _seat in _SEAT_CON:
    _pn = {'seat_con_1_1': 'pos_driver', 'seat_con_2_1': 'pos_codriver', 'seat_con_1_2': 'pos_cargo1', 'seat_con_2_2': 'pos_cargo2'}[_name]
    lo, hi = bb_of(_key)
    _sg = 1 if _seat[0] > 0 else -1
    _x = hi[0] + DOOR_POS_OUT if _sg > 0 else lo[0] - DOOR_POS_OUT   # step 3: absolute after SCALE
    _p = (_x, WHEEL_CY - WHEEL_R + DOOR_POS_DY, _seat[2])
    mp(_pn, _p); mp(_pn + '_dir', (_x - _sg * DOOR_POS_DIR, _p[1], _p[2]))
    log.append('%s: %s outside %s at %s, dir x=%.3f' % ('RHD' if RHD else 'LHD', _pn, _key, [round(v, 3) for v in _p], _x - _sg * DOOR_POS_DIR))

# -------------------------------------------------------------------- 8. proxies in the resolution LODs
Y = (0.0, 1.0, 0.0)


def add_proxy(L, path, idx, pos, up=(0, 1, 0), dr=(0, 0, 1), sels=()):
    """OB layout: p0 origin, p1 = origin + up*2, p2 = origin + dir*1."""
    x, y, z = pos
    p0 = mlod.add_point(L, x, y, z, 0x1000000)
    p1 = mlod.add_point(L, x + 2 * up[0], y + 2 * up[1], z + 2 * up[2], 0x1000000)
    p2 = mlod.add_point(L, x + dr[0], y + dr[1], z + dr[2], 0x1000000)
    f = mlod.add_face(L, [p0, p1, p2], 0, '', '')
    mlod.new_selection(L, 'proxy:%s.%03d' % (path, idx), faces=[f])
    for s in sels:
        mlod.new_selection(L, s, faces=[f])


def add_rear_crew_proxies(L, selections):
    # У TrailTester с тем же набором анимаций SEDAN задние места используют прокси CivilianSedan.
    # При реальном масштабе старые точки были на 8 см под обивкой. Поднимаем корень на 16,5 см
    # и сдвигаем на 2 см назад к спинке. Точки у дверей и коробки действия «Сесть» остаются отдельными.
    old = os.environ.get('SUG_OLD_REAR_CREW') == '1'
    path = r'\dz\vehicles\wheeled\proxies\crew_cargo' if old else r'\dz\vehicles\proxies\civiliansedan_cargo'
    for index, (pos, selection) in enumerate(zip((cargo1_pos, cargo2_pos), selections), start=1):
        if old:
            add_proxy(L, path, index + 1, pos, sels=[selection])
        else:
            x, y, z = pos
            add_proxy(L, path, index, (x, y + 0.295, z + 0.036), sels=[selection])


RADIATOR_POS = (0.0, -0.55, -0.95)     # pre-translate units; shared by the Visual LOD and View/Fire Geometry proxies
BATTERY_POS = (-0.75, -0.30, 0.40)
SPARKPLUG_POS = (0.25, -0.20, -0.20)
# E1 (branch forester/visual-2, docs/reports/visual-2.md): the vanilla Niva engine proxy stood 0.40 m above the closed hood
# at real size and the radiator 0.28 m (proxies keep their own size, the body was scaled by 0.5586). Default: no Niva
# engine proxy, a procedural engine (engine_build.py, block E1 before the write) and the radiator / battery / spark-plug
# attachment proxies moved under the hood (also in View / Fire Geometry, same constants). SUG_OLD_ENGINE=1 = before.
OLD_ENGINE = OLD_VISUAL2 or os.environ.get('SUG_OLD_ENGINE') == '1'
import engine_build as EB            # noqa: E402
if not OLD_ENGINE:
    RADIATOR_POS = EB.proxy_pos(EB.RADIATOR_REAL, BODY_AXIS_X, DY, DZ)
    BATTERY_POS = EB.proxy_pos(EB.BATTERY_REAL, BODY_AXIS_X, DY, DZ)
    SPARKPLUG_POS = EB.proxy_pos(EB.SPARKPLUG_REAL, BODY_AXIS_X, DY, DZ)
    log.append('E1 proxies (pre-translate): radiator_car %s, battery_car %s, sparkplug %s; nivaengine proxy dropped'
               % tuple([round(v, 4) for v in p] for p in (RADIATOR_POS, BATTERY_POS, SPARKPLUG_POS)))


def add_all_proxies(L):
    for k, pos in WHEELS.items():
        rot = pos[0] > 0
        add_proxy(L, WHEEL_PROXY, {'wheel_1_1': 1, 'wheel_2_1': 2, 'wheel_1_2': 3, 'wheel_2_2': 4}[k], pos,
                  dr=(0, 0, -1) if rot else (0, 0, 1), sels=[k, SLOT_WHEEL[k], SLOT_WHEEL[k].lower()])
    for key, (slot, bone, src) in SLOT.items():
        add_proxy(L, '\\SUG_Forester\\vehicles\\forester_%s' % key, 1, item_centers[key],
                  sels=[bone, slot, slot.lower()])
    if OLD_ENGINE:
        add_proxy(L, '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivaengine', 1, (0.0, -0.45, -0.20), dr=(0, 0, -1), sels=['engine'])
    add_proxy(L, '\\dz\\vehicles\\parts\\battery_car', 1, BATTERY_POS, up=(0, 0.999, -0.035), dr=(1, 0, 0), sels=['battery'])
    add_proxy(L, '\\dz\\vehicles\\parts\\radiator_car', 1, RADIATOR_POS, dr=(0, 0, -1), sels=['radiator'])
    add_proxy(L, '\\dz\\vehicles\\parts\\sparkplug', 1, SPARKPLUG_POS, sels=['sparkplug'])
    add_proxy(L, '\\dz\\vehicles\\parts\\replacement_headlight', 1, (1.112, -0.407, -1.165), up=(0, 0, -1), dr=(0, 1, 0), sels=['Reflector_1_1'])
    add_proxy(L, '\\dz\\vehicles\\parts\\replacement_headlight', 2, (-1.078, -0.407, -1.165), up=(0, 0, -1), dr=(0, 1, 0), sels=['Reflector_2_1'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_driver', 1, drv, sels=['crewdriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 1, codriver_pos, sels=['crewcodriver'])
    add_rear_crew_proxies(L, ('crewcargo1', 'crewcargo2'))

for L in (R0, R1):
    add_all_proxies(L)

# ==================================================================== 8a/8b. STATIC HUB / BRAKE / STRUT ASSEMBLY  (scale workstream, step 1)
# Owner's decision after test run 1: like vanilla cars (VAZ-2170 with a wheel removed: hub flange with studs, brake disc,
# caliper and strut stay on the car) the wheel item is only tyre + rim + lug nuts. The brake disc, the calipers and the
# central hub ring of the FBX wheel move into the BODY visual LODs (res 1 and 2), one copy per wheel, plus new procedural
# parts (hub flange + 5 studs, knuckle, strut tube, rod, coil spring, spring seats, top mount, lower A-arm).
# Bones (model.cfg skeleton: damper_X_Y -> steering_hub_X_1 (front) -> wheel_X_Y): every face goes into ONE selection:
#   'steer'  = steering_hub_X_1 (front) / damper_X_2 (rear): knuckle, hub ring, flange, studs, disc, caliper
#              (follows the suspension, front also steers; NOT the wheel spin: the disc is rotationally symmetric, studs end
#              inside the rim plate (x > rim outer face) so the turning rim hides them)
#   'damper' = damper_X_Y: strut tube + its bracket to the knuckle, lower A-arm (follow the suspension, never steer)
#   'static' = no selection (body): top mount, upper/lower spring seats, piston rod, coil spring. The moving tube slides on
#              the static rod and through the lower seat ring (hole radius > tube radius), so nothing static ever intersects
#              anything moving within travelMaxUp/Down (STRUT_TRAVEL below = config.cpp Suspension values).
# Placement = exactly the wheel proxy's frame (local: axle = X, outer face -X): wheels at x < 0 use the identity (proxy dir
# +Z); wheels at x > 0 use the MIRROR image across the wheel's own plane (x -> -x) instead of the proxy's 180 deg turn, so
# the caliper sits at the same place (front-top of the disc) on both sides. Mirrored faces: vertex order reversed, normal x
# negated. Normals follow the body's Object Builder convention (cross(p1-p0, p2-p0) and the stored normal both point INTO
# the solid; checked by rhd_check.py "winding"); the FBX wheel carries the opposite stored normal, so it is negated here.
# Points are never shared between the three groups (a shared point would be dragged by two bones).
# Rollback: SUG_OLD_HUBS=1 builds the pre-step-1 wheel (disc/caliper/hub in the wheel) and adds nothing to the body.
OLD_HUBS = os.environ.get('SUG_OLD_HUBS') == '1'
WHEEL_SRC_C = (WHEEL_X_SRC, WHEEL_CY, 4.6125)     # where the FBX wheel sits in the source scene (was cx, cy, cz of section 11)
WHEEL_PART_FACES = {'tyre': 1856, 'rim': 2222, 'nuts': 300, 'disc': 508, 'caliper': 1530, 'hub': 64}   # measured, asserted
STRUT_TRAVEL = {'1': (0.115, 0.108), '2': (0.206, 0.138)}   # (travelMaxUp, travelMaxDown) of config.cpp / SCALE (pre-scale units)
STRUT_TOP_GAP = 0.06        # top mount centre this far below the wheel-arch lip top (measured from the body per axle)


def wheel_mesh(squash=1.0, k=None):
    """Visual LOD of the FBX wheel in the wheel's local frame (code of the old section 11), radially scaled by k
    (default WHEEL_MESH_K, step 2; normals transformed by the inverse-transpose)."""
    k = WHEEL_MESH_K if k is None else k
    cx, cy, cz = WHEEL_SRC_C
    L = mlod.new_lod(1.0)
    idx = {}
    for tri in fbx['__wheel__']:
        pidx = []
        for (x, y, z, nx, ny, nz, u, v) in tri:
            lx, ly, lz = x - cx, y - cy, z - cz
            lx, lz, nx, nz = -lx, -lz, -nx, -nz          # outer face towards -X (vanilla convention)
            if k != 1.0:
                ly, lz = ly * k, lz * k
                nx, ny, nz = _v_norm((nx, ny / k, nz / k))
            if squash != 1.0 and ly < 0:
                ly *= squash
            key = (round(lx, 4), round(ly, 4), round(lz, 4))
            if key not in idx:
                idx[key] = mlod.add_point(L, lx, ly, lz)
            pidx.append((idx[key], (nx, ny, nz), u, 1.0 - v))
        r = sum(math.hypot(L.pts[p[0]][1], L.pts[p[0]][2]) for p in pidx) / 3.0
        tex, mat = (P + 'forester_rim_co.paa', P + 'forester_rim.rvmat') if r < WHEEL_R_FBX * k * 0.70 else (P + 'forester_tyre_co.paa', P + 'forester_tyre.rvmat')
        fi = mlod.add_face(L, [p[0] for p in pidx], 0, tex, mat, pidx[0][1])
        for q, p in enumerate(pidx):
            L.faces[fi]['verts'][q][2] = p[2]; L.faces[fi]['verts'][q][3] = p[3]
    return L


def wheel_parts(L):
    """Connected components of the wheel mesh (points are welded at 0.1 mm by wheel_mesh) -> {part: [face, ...]}.
    tyre = tyre material; rim = the largest rim-material component; nuts = components entirely outside x -0.10 (outer
    face); disc = full ring r > 0.09; hub = small ring r < 0.08; caliper = the 4 components in the upper-front quadrant."""
    par_ = list(range(len(L.pts)))

    def fnd(a):
        while par_[a] != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    for f in L.faces:
        vs = [v[0] for v in f['verts'][:f['nv']]]
        for v in vs[1:]:
            par_[fnd(v)] = fnd(vs[0])
    comps_ = {}
    for fi, f in enumerate(L.faces):
        comps_.setdefault(fnd(f['verts'][0][0]), []).append(fi)
    rim_main = max((c for c in comps_.values() if 'rim' in L.faces[c[0]]['tex']), key=len)
    out = {k: [] for k in WHEEL_PART_FACES}
    for fl in comps_.values():
        ps = [L.pts[v[0]] for fi in fl for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        xs = [p[0] for p in ps]; ys = [p[1] for p in ps]; zs = [p[2] for p in ps]
        rs = [math.hypot(p[1], p[2]) for p in ps]
        if 'tyre' in L.faces[fl[0]]['tex']:
            part = 'tyre'
        elif fl is rim_main:
            part = 'rim'
        elif max(xs) < -0.10:
            part = 'nuts'
        elif min(rs) > 0.09 and min(ys) < -0.2 < 0.2 < max(ys):
            part = 'disc'
        elif max(rs) < 0.08:
            part = 'hub'
        elif min(ys) > 0.0 and max(zs) < 0.0:
            part = 'caliper'
        else:
            raise AssertionError('unclassified wheel component: %d faces, x %.3f..%.3f' % (len(fl), min(xs), max(xs)))
        out[part] += fl
    got = {k: len(v) for k, v in out.items()}
    assert got == WHEEL_PART_FACES, got
    return {k: sorted(v) for k, v in out.items()}


WHEEL_PARTS = wheel_parts(wheel_mesh(k=1.0))     # classified on the unscaled mesh; face order is the same for any k
WHEEL_KEEP = sorted(WHEEL_PARTS['tyre'] + WHEEL_PARTS['rim'] + WHEEL_PARTS['nuts'])
WHEEL_MOVE = sorted(WHEEL_PARTS['disc'] + WHEEL_PARTS['caliper'] + WHEEL_PARTS['hub'])


# ---- small vector helpers (tuples)
def _v_add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])          # noqa: E704
def _v_sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])          # noqa: E704
def _v_mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)                   # noqa: E704
def _v_dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]          # noqa: E704
def _v_cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])  # noqa: E704


def _v_norm(a):
    ln = math.sqrt(_v_dot(a, a))
    return (a[0] / ln, a[1] / ln, a[2] / ln)


class HubKit:
    """Collects faces in the wheel-local frame: dict(pts, uv, n, group). Procedural faces are ordered so that the
    geometric normal cross(p1-p0, p2-p0) points INTO the solid (body convention), n = that unit vector."""

    def __init__(self, swatches):
        self.faces = []
        self.sw = swatches

    def face(self, pts, outward, swatch, group):
        pts = list(pts)
        c = _v_cross(_v_sub(pts[1], pts[0]), _v_sub(pts[2], pts[0]))
        if _v_dot(c, outward) > 0:
            pts.reverse()
            c = _v_cross(_v_sub(pts[1], pts[0]), _v_sub(pts[2], pts[0]))
        tri = self.sw[swatch]
        uv = [tri[k] for k in range(3)] + ([((tri[0][0] + tri[1][0] + tri[2][0]) / 3.0, (tri[0][1] + tri[1][1] + tri[2][1]) / 3.0)] if len(pts) == 4 else [])
        self.faces.append(dict(pts=pts, uv=uv, n=_v_norm(c), group=group))

    def tube(self, path, radius, sides, swatch, group, caps=(True, True), ref=None, phase=0.0):
        """n-gon tube along a polyline; radius scalar or per-point list."""
        rad = radius if isinstance(radius, (list, tuple)) else [radius] * len(path)
        t0 = _v_norm(_v_sub(path[1], path[0]))
        if ref is None:
            ref = min(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), key=lambda a: abs(_v_dot(a, t0)))
        rings = []
        for i, p in enumerate(path):
            t = _v_norm(_v_sub(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)]))
            u = _v_norm(_v_cross(t, ref)); w = _v_cross(t, u)
            ring = []
            for k in range(sides):
                a = phase + 2.0 * math.pi * k / sides
                ring.append(_v_add(p, _v_add(_v_mul(u, rad[i] * math.cos(a)), _v_mul(w, rad[i] * math.sin(a)))))
            rings.append((p, ring))
        for i in range(len(rings) - 1):
            (pa, ra), (pb, rb) = rings[i], rings[i + 1]
            mid = _v_mul(_v_add(pa, pb), 0.5)
            for k in range(sides):
                k2 = (k + 1) % sides
                q = [ra[k], ra[k2], rb[k2], rb[k]]
                qc = _v_mul(_v_add(_v_add(q[0], q[1]), _v_add(q[2], q[3])), 0.25)
                self.face(q, _v_sub(qc, mid), swatch, group)
        for end, (p, ring), d in ((0, rings[0], _v_sub(path[0], path[1])), (1, rings[-1], _v_sub(path[-1], path[-2]))):
            if caps[end]:
                for k in range(1, sides - 1):
                    self.face([ring[0], ring[k], ring[k + 1]], d, swatch, group)

    def ring(self, centre, axis, r_in, r_out, h, sides, swatch, group):
        """Annulus (washer) of thickness h around 'axis' (unit), centred at 'centre'."""
        ref = min(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), key=lambda a: abs(_v_dot(a, axis)))
        u = _v_norm(_v_cross(axis, ref)); w = _v_cross(axis, u)
        lo, hi = _v_add(centre, _v_mul(axis, -h / 2.0)), _v_add(centre, _v_mul(axis, h / 2.0))

        def pt(base, r, k):
            a = 2.0 * math.pi * k / sides
            return _v_add(base, _v_add(_v_mul(u, r * math.cos(a)), _v_mul(w, r * math.sin(a))))
        for k in range(sides):
            k2 = (k + 1) % sides
            am = 2.0 * math.pi * (k + 0.5) / sides
            radial = _v_add(_v_mul(u, math.cos(am)), _v_mul(w, math.sin(am)))
            self.face([pt(lo, r_out, k), pt(lo, r_out, k2), pt(hi, r_out, k2), pt(hi, r_out, k)], radial, swatch, group)
            self.face([pt(lo, r_in, k), pt(lo, r_in, k2), pt(hi, r_in, k2), pt(hi, r_in, k)], _v_mul(radial, -1.0), swatch, group)
            self.face([pt(lo, r_in, k), pt(lo, r_in, k2), pt(lo, r_out, k2), pt(lo, r_out, k)], _v_mul(axis, -1.0), swatch, group)
            self.face([pt(hi, r_in, k), pt(hi, r_in, k2), pt(hi, r_out, k2), pt(hi, r_out, k)], axis, swatch, group)


def hub_swatches(L):
    """UV triangles (shrunk to 30 % around their centroid) of existing rim-texture faces, picked by position, so the
    procedural parts show a uniform patch of forester_rim_co.paa (texture and rvmat untouched):
    dark = deep inside the rim barrel (baked dark steel), light = rim outer face (bright metal), disc = brake disc face."""
    def pick(pred):
        best = None
        for fi in WHEEL_PARTS['rim'] + WHEEL_PARTS['disc']:
            f = L.faces[fi]
            c = [sum(L.pts[v[0]][k] for v in f['verts'][:3]) / 3.0 for k in range(3)]
            if pred(fi, c[0], math.hypot(c[1], c[2])):
                best = fi
                break
        assert best is not None
        uv = [(v[2], v[3]) for v in L.faces[best]['verts'][:3]]
        cu, cv = sum(u for u, v in uv) / 3.0, sum(v for u, v in uv) / 3.0
        return [(cu + 0.3 * (u - cu), cv + 0.3 * (v - cv)) for u, v in uv]
    disc = set(WHEEL_PARTS['disc'])
    return {'dark': pick(lambda fi, x, r: fi not in disc and x > 0.15 and r > 0.38),
            'light': pick(lambda fi, x, r: fi not in disc and x < -0.13 and 0.15 < r < 0.33),
            'disc': pick(lambda fi, x, r: fi in disc and x < -0.08 and 0.15 < r < 0.22)}


def arch_top(L, centre):
    """Wheel-arch lip top above a wheel: min distance from the axle of paint points 0.20..0.50 m outboard of the wheel
    centre plane within +-15 deg of vertical (pre-translation frame)."""
    sg = 1 if centre[0] > 0 else -1
    best = 9.0
    for f in L.faces:
        if f['tex'] != MATS['Paint'][0]:
            continue
        for v in f['verts'][:f['nv']]:
            p = L.pts[v[0]]
            if not 0.20 < (p[0] - centre[0]) * sg < 0.50:
                continue
            dy, dz = p[1] - centre[1], p[2] - centre[2]
            if dy > 0 and abs(math.atan2(dz, dy)) < math.radians(15) and WHEEL_R * 1.02 < math.hypot(dy, dz) < best:
                best = math.hypot(dy, dz)
    assert best < 2.0 * WHEEL_R, best
    return best


def hub_kit(Lw, sw, top_y, travel):
    """All hub/brake/strut faces of one wheel in the local frame (left-wheel orientation, outer face -X)."""
    kit = HubKit(sw)
    # 1. FBX parts (disc, calipers, hub ring) as they are in the wheel; normals negated to the body convention
    for fi in WHEEL_MOVE:
        f = Lw.faces[fi]
        n = Lw.normals[f['verts'][0][1]]
        kit.faces.append(dict(pts=[tuple(Lw.pts[v[0]][:3]) for v in f['verts'][:f['nv']]],
                              uv=[(v[2], v[3]) for v in f['verts'][:f['nv']]], n=(-n[0], -n[1], -n[2]), group='steer'))
    # 2. hub flange (closes the disc's centre hole, r 0.102) + bearing housing + 5 studs on the lug-nut circle
    K = WHEEL_MESH_K                  # step 2: radial (y, z) dimensions follow the radially scaled wheel mesh
    kit.tube([(-0.106, 0.0, 0.0), (-0.094, 0.0, 0.0)], 0.098 * K, 20, 'disc', 'steer')
    kit.tube([(-0.094, 0.0, 0.0), (-0.020, 0.0, 0.0)], 0.058 * K, 16, 'dark', 'steer')
    for fl in _components(Lw, WHEEL_PARTS['nuts']):
        ps = [Lw.pts[v[0]] for fi in fl for v in Lw.faces[fi]['verts'][:3]]
        cy_, cz_ = sum(p[1] for p in ps) / len(ps), sum(p[2] for p in ps) / len(ps)
        kit.tube([(-0.106, cy_, cz_), (-0.142, cy_, cz_)], 0.0075, 6, 'light', 'steer')
    # 3. knuckle (upright) behind the disc, on the steering axis (local x 0.017..0.086)
    kit.tube([(0.051, -0.19 * K, 0.0), (0.051, 0.27 * K, 0.0)], 0.05, 4, 'dark', 'steer', phase=math.pi / 4)
    # 4. strut: bottom S0 just inboard of the tyre (inner face x = +WHEEL_W/2), top T under the arch lip, tilted inboard
    up, down = travel
    hw = WHEEL_W / 2.0
    S0 = (hw + 0.090, 0.10 * K, 0.0)     # tube surface 4.8 cm inboard of the tyre; a tyre steered 30 deg reaches hw/cos30 at z=0
    T = (hw + 0.190, top_y, 0.0)
    ax = _v_norm(_v_sub(T, S0))

    def on_axis(y):                                   # point of the strut axis at height y
        return _v_add(S0, _v_mul(_v_sub(T, S0), (y - S0[1]) / (T[1] - S0[1])))
    tube_top = top_y - up - 0.04                      # tube top at full bump stays 4 cm under the top mount
    seat_lo = 0.15 * K + up + 0.02                        # static lower seat: above the bracket top (0.15) at full bump
    assert seat_lo < tube_top and S0[1] + 0.05 < tube_top, (seat_lo, tube_top)
    kit.tube([S0, on_axis(tube_top)], 0.042, 10, 'dark', 'damper')                              # moving tube
    kit.tube([(0.051, 0.12 * K, 0.0), _v_add(S0, (0.0, 0.02, 0.0))], 0.03, 4, 'dark', 'damper', phase=math.pi / 4)  # bracket
    kit.tube([on_axis(max(S0[1] + 0.02, tube_top - down - 0.04)), T], 0.016, 8, 'light', 'static')  # rod (static)
    kit.ring(on_axis(seat_lo), ax, 0.050, 0.100, 0.014, 16, 'dark', 'static')                   # lower spring seat
    kit.ring(on_axis(top_y - 0.035), ax, 0.017, 0.105, 0.014, 16, 'dark', 'static')              # upper spring seat
    kit.tube([on_axis(top_y - 0.028), T], 0.075, 12, 'dark', 'static')                            # top mount
    # coil spring: helix (radius 0.078, wire 0.011) between the seats; frame from the strut axis
    u = _v_norm(_v_cross(ax, (0.0, 0.0, 1.0))); w = _v_cross(ax, u)
    a0, a1 = on_axis(seat_lo + 0.018), on_axis(top_y - 0.050)
    turns, seg = 4.5, 18
    helix = []
    for i in range(int(turns * seg) + 1):
        a = 2.0 * math.pi * i / seg
        c = _v_add(a0, _v_mul(_v_sub(a1, a0), i / (turns * seg)))
        helix.append(_v_add(c, _v_add(_v_mul(u, 0.078 * math.cos(a)), _v_mul(w, 0.078 * math.sin(a)))))
    kit.tube(helix, 0.011, 6, 'dark', 'static', ref=ax)
    # 5. lower A-arm: knuckle bottom -> two inner pivots under the body (moves with the damper, no steering)
    for zz in (-0.24 * K, 0.24 * K):
        kit.tube([(0.051, -0.17 * K, 0.0), (hw + 0.42, -0.12 * K, zz)], 0.022, 6, 'dark', 'damper')
    # static parts must clear the tyre (x > inner face + 1 cm) wherever the tyre can reach them (y < R + travelMaxUp)
    for f in kit.faces:
        if f['group'] == 'static':
            for p in f['pts']:
                assert p[0] > hw + 0.01 or p[1] > WHEEL_R + up, ('static strut part hits the tyre', p)
    return kit


def _components(L, faces):
    par_ = {}

    def fnd(a):
        while par_.setdefault(a, a) != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    for fi in faces:
        vs = [v[0] for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        for v in vs[1:]:
            par_[fnd(v)] = fnd(vs[0])
    out = {}
    for fi in faces:
        out.setdefault(fnd(L.faces[fi]['verts'][0][0]), []).append(fi)
    return sorted(out.values(), key=min)


def add_hub_faces(L, kit, centre, side, axle):
    """Place one wheel's kit into a body visual LOD (see the block comment for frame / mirror / selections)."""
    mirror = centre[0] > 0
    sel = {'steer': ('steering_hub_%s_1' % side) if axle == '1' else ('damper_%s_2' % side),
           'damper': 'damper_%s_%s' % (side, axle), 'static': None}
    uvtags = [t for t in L.tags if t[1] == '#UVSet#']
    pidx = {}
    by_sel = {}
    for f in kit.faces:
        pts = [(centre[0] + (-p[0] if mirror else p[0]), centre[1] + p[1], centre[2] + p[2]) for p in f['pts']]
        uv = list(f['uv']); n = f['n']
        if mirror:
            pts.reverse(); uv.reverse(); n = (-n[0], n[1], n[2])
        ids = []
        for p in pts:
            key = (f['group'], round(p[0], 5), round(p[1], 5), round(p[2], 5))
            if key not in pidx:
                pidx[key] = mlod.add_point(L, *p)
            ids.append(pidx[key])
        fi = mlod.add_face(L, ids, 0, P + 'forester_rim_co.paa', P + 'forester_rim.rvmat', n)
        for k, (u_, v_) in enumerate(uv):
            L.faces[fi]['verts'][k][2] = u_; L.faces[fi]['verts'][k][3] = v_
        for t in uvtags:                               # add_face appended zeros for this face: write its UVs (all sets)
            o = len(t[2]) - 8 * len(uv)
            for k, (u_, v_) in enumerate(uv):
                struct.pack_into('<ff', t[2], o + 8 * k, u_, v_)
        if sel[f['group']]:
            by_sel.setdefault(sel[f['group']], []).append(fi)
    for s, fl in by_sel.items():
        mlod.new_selection(L, s, faces=fl)
    return {s: len(fl) for s, fl in by_sel.items()}, len(kit.faces) - sum(len(fl) for fl in by_sel.values())


if not OLD_HUBS:
    _Lw = wheel_mesh()
    _sw = hub_swatches(wheel_mesh(k=1.0))
    _tops = {}
    for _k, _c in WHEELS.items():
        _tops.setdefault(_k[-1], []).append(arch_top(R1, _c))
    for _ax, _v in sorted(_tops.items()):
        log.append('hub kit axle %s: arch lip top %.3f / %.3f above the axle -> strut top mount at %.3f'
                   % (_ax, _v[0], _v[1], min(_v) - STRUT_TOP_GAP))
    for _k, _c in WHEELS.items():
        _kit = hub_kit(_Lw, _sw, min(_tops[_k[-1]]) - STRUT_TOP_GAP, STRUT_TRAVEL[_k[-1]])
        for _L in (R0, R1):
            _st = add_hub_faces(_L, _kit, _c, _k[-3], _k[-1])
        log.append('hub kit %s: %d faces (%d from the FBX wheel), selections %s, static %d' % (_k, len(_kit.faces), len(WHEEL_MOVE), _st[0], _st[1]))

# -------------------------------------------------------------------- 9. geometry LODs
# drop the door/hood/trunk/wheel components: they live in the item models now
gpar = list(range(len(GEO.pts)))


def gf(a):
    while gpar[a] != a:
        gpar[a] = gpar[gpar[a]]; a = gpar[a]
    return a


for fc in GEO.faces:
    vs = [v[0] for v in fc['verts'][:fc['nv']]]
    for v in vs[1:]:
        gpar[gf(v)] = gf(vs[0])
drop_sel = ['doors_driver', 'doors_codriver', 'doors_cargo1', 'doors_cargo2', 'doors_hood', 'doors_trunk',
            'WhellFR', 'WhellFL', 'WhellRL', 'WhellRR']
drop_roots = set()
for s in drop_sel:
    for p in mlod.sel_points(GEO, s):
        drop_roots.add(gf(p))
keep_faces = [k for k, fc in enumerate(GEO.faces) if gf(fc['verts'][0][0]) not in drop_roots]
old_mass_total = 0.0
mt = mlod.get_tag(GEO, '#Mass#')
if mt:
    old_mass_total = sum(struct.unpack('<%df' % (len(mt[2]) // 4), bytes(mt[2])))
GEO = mlod.subset_lod(GEO, keep_faces)
for s in drop_sel:
    t = mlod.get_tag(GEO, s)
    if t:
        GEO.tags.remove(t)
mt = mlod.get_tag(GEO, '#Mass#')
if mt:
    ms = list(struct.unpack('<%df' % (len(mt[2]) // 4), bytes(mt[2])))
    tot = sum(ms)
    ms = [m * 1350.0 / tot for m in ms]
    mt[2][:] = struct.pack('<%df' % len(ms), *ms)
GEO.res = 1e13
for t in [t for t in GEO.tags if t[1] in ('#UVSet#',)]:
    GEO.tags.remove(t)
for k in [k for k in range(len(GEO.tags)) if False]:
    pass

ZONE_BOXES = [
    ('dmgZone_front',        -1.30, 1.30, -0.95, -0.35, -1.18, -0.75),
    ('dmgZone_back',         -1.20, 1.20, -0.95, -0.35, 5.70, 6.18),
    ('dmgZone_roof',         -1.20, 1.15,  0.70,  0.85, 1.10, 5.40),
    ('dmgZone_fender_1_1',    1.00, 1.55, -0.60, -0.05, -0.45, 0.65),
    ('dmgZone_fender_2_1',   -1.55, -1.00, -0.60, -0.05, -0.45, 0.65),
    ('dmgZone_fender_1_2',    1.00, 1.55, -0.60, -0.05, 4.15, 5.25),
    ('dmgZone_fender_2_2',   -1.55, -1.00, -0.60, -0.05, 4.15, 5.25),
    ('dmgZone_engine',       -0.60, 0.60, -0.60, -0.05, -0.60, 0.80),
    ('dmgZone_fuelTank',     -0.80, 0.20, -1.00, -0.60, 4.20, 5.30),
    ('dmgZone_lights_1_1',    0.85, 1.35, -0.55, -0.25, -1.22, -1.00),
    ('dmgZone_lights_2_1',   -1.35, -0.85, -0.55, -0.25, -1.22, -1.00),
    ('dmgZone_windowFront',  -0.90, 0.90,  0.05,  0.55, 1.00, 1.50),
    ('dmgZone_windowBack',  -0.90, 0.90,  0.10,  0.65, 5.30, 5.62),
]
for z in ZONE_BOXES:
    mlod.add_box(GEO, [z[0]], *z[1:])
# lower body box = chassis zone
low_root = None
for p in mlod.sel_points(GEO, 'body'):
    pass
gp = list(range(len(GEO.pts)))


def g2(a):
    while gp[a] != a:
        gp[a] = gp[gp[a]]; a = gp[a]
    return a


for fc in GEO.faces:
    vs = [v[0] for v in fc['verts'][:fc['nv']]]
    for v in vs[1:]:
        gp[g2(v)] = g2(vs[0])
bp = mlod.sel_points(GEO, 'body')
roots = {}
for p in bp:
    roots.setdefault(g2(p), []).append(p)
low = min(roots.values(), key=lambda pl: min(GEO.pts[p][1] for p in pl))
lowset = set(low)
low_faces = [k for k, fc in enumerate(GEO.faces) if fc['verts'][0][0] in lowset]
mlod.new_selection(GEO, 'dmgZone_chassis', points=low, faces=low_faces)
# seat action components (interaction with the seats from outside)
SEATS = {'seat_driver': drv, 'seat_codriver': codriver_pos, 'seat_cargo1': cargo1_pos, 'seat_cargo2': cargo2_pos}
for name, (x, y, z) in SEATS.items():
    mlod.add_box(GEO, [name], x - 0.25, x + 0.25, y - 0.1, y + 0.55, z - 0.25, z + 0.25)
# wheel hub components (physics: wheelHub="wheel_X_Y_damper_land" must be a selection in the geometry LOD)
for k, (x, y, z) in WHEELS.items():
    mlod.add_box(GEO, [k + '_damper_land'], x - 0.15, x + 0.15, y - 0.15, y + 0.15, z - 0.15, z + 0.15)
ncomp = mlod.name_components(GEO)
mlod.add_prop(GEO, 'autocenter', '0')

# ---- centre of mass: #Mass# by physical role of every Geometry component (report: docs/reports/model.md, "Центр масс")
# The old file carried all 1350 kg on two boxes (lower body + cabin box, 84.375 kg per point): centre of mass y 1.63 m above
# the ground (track 2.456 m -> static stability factor 0.75, rolls in ordinary turns) and only 37 % of the weight on the front
# axle. Every Geometry component is an 8-point box; a component's kg is spread equally over its points (the existing
# convention: #Mass# is one float per point, the old file had 84.375 per point on 16 points), so the component's centre of
# mass is the centre of its box. Model space: front = -Z, wheelbase midpoint z = 0 (axles z = -/+2.26), ground y = 0,
# body symmetry plane x = -0.0127. Targets: CoM y 1.00 +- 0.10, z -0.22 +- 0.10 (~55 % on the front axle), x within 0.02 of -0.01.
# MASS_KG = kg PER COMPONENT of the role (so 'hub' = 125 kg on each of the four hub boxes); the sum over all components must
# be exactly MASS_TOTAL. Tune here. SUG_OLD_MASS=1 keeps the old two-box distribution (rollback).
MASS_TOTAL = 1350.0
MASS_KG = {
    'chassis':      320.0,   # lower body box (floor, sills, subframes, exhaust, driveshafts), y 0.65-1.75, whole length
    'engine':       230.0,   # engine + gearbox + front diff, front-low (over the front axle), y 1.09-1.64
    'hub':          125.0,   # x4: axle / suspension / brakes / diff unsprung mass at wheel height y 0.59 (low on purpose:
                             # the hubs and the tank are the only low boxes the geometry has, they pull the CoM down)
    'fuel_tank':     45.0,   # tank + fuel, rear-low, y 0.69-1.09
    'cabin':         85.0,   # upper body box over the passenger compartment (shell above the sills, glass frames, interior)
    'bumper_front':  25.0,   # front bumper zone + radiator
    'bumper_rear':   17.0,   # rear bumper zone + tailgate lower part
    'fender':        12.0,   # x4: wing / wheel arch panels
    'seat':          14.0,   # x4: seat structure
    'window':         5.0,   # x2: windshield / rear window box
    'light':          3.0,   # x2: headlight boxes
    'roof':           8.0,   # roof panel, lightest, highest
}
# component -> role by its named selection (first match wins; the lower body box is in 'body' AND 'dmgZone_chassis')
MASS_ROLE_BY_SEL = [
    ('dmgZone_chassis', 'chassis'), ('dmgZone_engine', 'engine'), ('dmgZone_fuelTank', 'fuel_tank'),
    ('dmgZone_front', 'bumper_front'), ('dmgZone_back', 'bumper_rear'), ('dmgZone_roof', 'roof'),
    ('dmgZone_windowFront', 'window'), ('dmgZone_windowBack', 'window'),
    ('dmgZone_lights_1_1', 'light'), ('dmgZone_lights_2_1', 'light'),
    ('dmgZone_fender_1_1', 'fender'), ('dmgZone_fender_2_1', 'fender'), ('dmgZone_fender_1_2', 'fender'), ('dmgZone_fender_2_2', 'fender'),
    ('seat_driver', 'seat'), ('seat_codriver', 'seat'), ('seat_cargo1', 'seat'), ('seat_cargo2', 'seat'),
    ('wheel_1_1_damper_land', 'hub'), ('wheel_2_1_damper_land', 'hub'), ('wheel_1_2_damper_land', 'hub'), ('wheel_2_2_damper_land', 'hub'),
    ('body', 'cabin'),
]
OLD_MASS = os.environ.get('SUG_OLD_MASS') == '1'
if not OLD_MASS:
    _mt = mlod.get_tag(GEO, '#Mass#')
    _ms = [0.0] * len(GEO.pts)
    _npts = len(GEO.pts)
    _comp_roles = []
    for _t in sorted([t for t in GEO.tags if t[1].startswith('Component')], key=lambda t: t[1]):
        _cp = [i for i in range(_npts) if _t[2][i]]
        _role = None
        for _sn, _r in MASS_ROLE_BY_SEL:
            _st = mlod.get_tag(GEO, _sn)
            if _st and any(_st[2][i] for i in _cp):
                _role = _r; break
        assert _role, 'geometry component %s has no mass role' % _t[1]
        for i in _cp:
            _ms[i] = MASS_KG[_role] / len(_cp)
        _comp_roles.append((_t[1], _role, MASS_KG[_role]))
    _packed = struct.pack('<%df' % _npts, *_ms)
    assert abs(sum(struct.unpack('<%df' % _npts, _packed)) - MASS_TOTAL) < 1e-3, 'mass total %r != %r' % (sum(_ms), MASS_TOTAL)
    if _mt:
        _mt[2][:] = _packed
    else:
        GEO.tags.insert(len(GEO.tags) - 1, [1, '#Mass#', bytearray(_packed)])
    # (the model is lifted / shifted to its final position LATER, so the CoM is read from the finished p3d, not printed here)
    log.append('geometry components: %d, mass redistributed by role to %.1f kg, roles %s' % (ncomp, sum(_ms), _comp_roles))
else:
    log.append('geometry components: %d, mass kept 1350 (was %.0f), SUG_OLD_MASS=1' % (ncomp, old_mass_total))
VG = copy.deepcopy(GEO); VG.res = 6e15
FG = copy.deepcopy(GEO); FG.res = 7e15
for _L in (VG, FG):   # mass belongs to the Geometry LOD only (a second #Mass# makes binarize drop it)
    _L.tags = [t for t in _L.tags if t[1] != '#Mass#']
# seatfix (docs/reports/seatfix.md): the action cursor ray tests the View Geometry (actiontargets.c: RaycastRVParams default
# type = ObjIntersectView, dayzphysics.c), and ActionGetInTransport takes the crew seat from the HIT component
# (actiongetintransport.c: CrewPositionIndex(target.GetComponentIndex())). The seat_* boxes sat completely INSIDE the lower
# body box (dmgZone_chassis, up to 1.0 m) and under the cabin box ('body', 0.94..1.42 m), so the ray always hit the body
# first: cursor "Chassis", no "Get in". View Geometry only (Geometry = collision/mass and Fire Geometry = bullets untouched):
# the lower body box top goes down to the bottom of the seat boxes, the cabin box shrinks to the roof band (bottom = roof box
# bottom), so the cabin is open for the ray as in the TrailTester / Land Rover View Geometry. Same points, faces, components
# and selections; only y of the 4 top points of the lower box and the 4 bottom points of the cabin box moves (the source boxes
# are hand-made, not axis-aligned: the 4 points of a face differ in y, so they are picked by rank and must form one face).
# Rollback: SUG_OLD_SEATVIEW=1.
if os.environ.get('SUG_OLD_SEATVIEW') != '1':
    _chs = set(mlod.sel_points(VG, 'dmgZone_chassis'))
    _cab = [i for i in mlod.sel_points(VG, 'body') if i not in _chs]
    _seat_y0 = min(VG.pts[i][1] for s in SEATS for i in mlod.sel_points(VG, s))
    _roof_y0 = min(VG.pts[i][1] for i in mlod.sel_points(VG, 'dmgZone_roof'))
    assert len(_chs) == 8 and len(_cab) == 8, (len(_chs), len(_cab))
    _ch_top = sorted(_chs, key=lambda i: -VG.pts[i][1])[:4]
    _cb_bot = sorted(_cab, key=lambda i: VG.pts[i][1])[:4]
    _quads = [set(v[0] for v in f['verts'][:f['nv']]) for f in VG.faces]
    assert set(_ch_top) in _quads and set(_cb_bot) in _quads, 'seatfix: top/bottom points are not one face'
    _old = (min(VG.pts[i][1] for i in _ch_top), max(VG.pts[i][1] for i in _ch_top),
            min(VG.pts[i][1] for i in _cb_bot), max(VG.pts[i][1] for i in _cb_bot))
    assert max(VG.pts[i][1] for i in _chs if i not in _ch_top) < _seat_y0 < _old[0], (_seat_y0, _old)
    assert _old[3] < _roof_y0 < min(VG.pts[i][1] for i in _cab if i not in _cb_bot), (_roof_y0, _old)
    for i in _ch_top:
        VG.pts[i][1] = _seat_y0
    for i in _cb_bot:
        VG.pts[i][1] = _roof_y0
    log.append('seatfix: View Geometry lower body box top y %.3f..%.3f -> %.3f (seat box bottom), cabin box bottom y %.3f..%.3f'
               ' -> %.3f (roof box bottom)' % (_old[0], _old[1], _seat_y0, _old[2], _old[3], _roof_y0))
# view / fire geometry contain the attachment / seat proxies (the engine looks them up by selection name there)
def add_geom_proxies(L):
    for k, pos in WHEELS.items():
        add_proxy(L, WHEEL_PROXY, {'wheel_1_1': 1, 'wheel_2_1': 2, 'wheel_1_2': 3, 'wheel_2_2': 4}[k], pos,
                  dr=(0, 0, -1) if pos[0] > 0 else (0, 0, 1), sels=[k, SLOT_WHEEL[k]])
    for key, (slot, bone, src) in SLOT.items():
        add_proxy(L, '\\SUG_Forester\\vehicles\\forester_%s' % key, 1, item_centers[key], sels=[bone, slot])
    # points audit 7.1: the part proxies radiator_car / battery_car at the SAME place and orientation as in the Visual LOD
    # (add_all_proxies): the fill actions (coolant) and the cursor need them in View + Fire Geometry (as Land Rover / TrailTester)
    add_proxy(L, '\\dz\\vehicles\\parts\\radiator_car', 1, RADIATOR_POS, dr=(0, 0, -1), sels=['radiator'])
    add_proxy(L, '\\dz\\vehicles\\parts\\battery_car', 1, BATTERY_POS, up=(0, 0.999, -0.035), dr=(1, 0, 0), sels=['battery'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_driver', 1, drv, sels=['crewDriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 1, codriver_pos, sels=['crewCoDriver'])
    add_rear_crew_proxies(L, ('crewCargo1', 'crewCargo2'))


import re as _re
for L in (VG, FG):
    L.tags = [t for t in L.tags if not _re.match(r'^Component\d+$', t[1])]
    mlod.name_components(L)
add_geom_proxies(VG)
add_geom_proxies(FG)
# 'refill' selection (model workstream, 2nd pass): ActionFillFuel needs the aimed geometry component to carry a selection
# named 'refill'. It is the same component as dmgZone_fender_2_2 (right rear fender box, next to the pos_fuel/refill point);
# points and faces are copied 1:1, no geometry is changed.
for _L in (GEO, VG, FG):
    _z = mlod.get_tag(_L, 'dmgZone_fender_2_2')
    assert _z is not None and any(_z[2])
    mlod.new_selection(_L, 'refill')
    mlod.get_tag(_L, 'refill')[2][:] = _z[2]
# points audit 7.1: 'carradiator' (oil / brake fluid fill, carscript.c:2270-2287) = the engine box component dmgZone_engine, in the
# View Geometry only (Land Rover / TrailTester: carradiator is only there). Faces and points copied 1:1, nothing else changes.
_z = mlod.get_tag(VG, 'dmgZone_engine')
assert _z is not None and any(_z[2])
mlod.new_selection(VG, 'carradiator')
mlod.get_tag(VG, 'carradiator')[2][:] = _z[2]
lods[2], lods[4], lods[5] = GEO, VG, FG

# Land Contact LOD: ground contact points = bottom of the wheels (the engine places / drops the vehicle by them)
lc = mlod.new_lod(2e15)
for k, (x, y, z) in WHEELS.items():
    mlod.add_point(lc, x, y - WHEEL_R, z)
    mlod.add_point(lc, x * 0.85, y - WHEEL_R, z)
lods.insert(4, lc)
# resolution LODs: the source file has 0.0 and 1.0; use 1.0 and 2.0 (0.0 is not a valid visual LOD resolution)
lods[0].res = 1.0
lods[1].res = 2.0
# -------------------------------------------------------------------- 10. global translation, write
for L in lods:
    mlod.translate(L, 0.0, DY, DZ)

# ==================================================================== V. VISUAL FIXES FROM THE FIRST IN-GAME TEST (branch forester/visual)
# Works in the current unscaled model space (after the translation above: front = -Z, ground y = 0, wheel centre y = 0.589).
# Blocks V1 (engine-bay box), V2 (headlight lens backing + bulb proxies), V3 (rear-window UV) are self-contained.
# Report: docs/reports/textures.md, "Визуальные правки по скринам".
def v_components(L):
    """-> list of face-index lists: connected components, points welded by position (1e-4)."""
    key, rep = {}, []
    for i, p in enumerate(L.pts):
        rep.append(key.setdefault((round(p[0], 4), round(p[1], 4), round(p[2], 4)), i))
    par_ = {}

    def fnd(a):
        while par_.setdefault(a, a) != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    for f in L.faces:
        r = [rep[v[0]] for v in f['verts'][:f['nv']]]
        for v in r[1:]:
            par_[fnd(v)] = fnd(r[0])
    comps = {}
    for i, f in enumerate(L.faces):
        comps.setdefault(fnd(rep[f['verts'][0][0]]), []).append(i)
    return list(comps.values()), rep


# -------------------------------------------------------------------- V1. remove the white engine-bay box (visual LODs only)
# In-game: a closed white box around the engine under the open hood. It is a closed 12-triangle component (6 quads) of
# the source model, material forester_paint (11 faces) + forester_interior (1 face, the rear one), measured box
# x -0.706..0.617, y 0.612..1.422, z -3.152..-1.345 (extent 1.32 x 0.81 x 1.81), nothing else inside it. It is NOT a
# firewall: a ray cast from the bay towards the cabin without the box hits interior-material dash/bulkhead faces at
# z -0.9..-1.3 over the whole footprint (x -0.68..0.6, y 0.65..1.4), so the box carries no separating wall and all 12
# faces go (no chassis-material face kept). Geometry / View / Fire / Memory LODs are not touched. The cabin-mirroring
# step R2 reported "1 interior face kept" for exactly this box (its rear face); it now finds none.
V1_BOX = ((-0.706, 0.617), (0.612, 1.422), (-3.152, -1.345))
# scale workstream (merge): the box was measured with the 0.589 wheel; the bigger wheel (step 2) lifts the body by
# WHEEL_R - WHEEL_R_FBX (0.0442) before this block runs, so the measured y range follows the lift (0 with SUG_OLD_WHEEL=1)
V1_BOX = (V1_BOX[0], (V1_BOX[1][0] + WHEEL_R - WHEEL_R_FBX, V1_BOX[1][1] + WHEEL_R - WHEEL_R_FBX), V1_BOX[2])
V1_TOL = 0.02


def v1_box_faces(L):
    comps, rep = v_components(L)
    hits = []
    for fl in comps:
        if len(fl) != 12 or any(L.faces[i]['nv'] != 3 for i in fl):
            continue
        pts = [L.pts[v[0]] for i in fl for v in L.faces[i]['verts'][:3]]
        if any(abs(min(p[k] for p in pts) - V1_BOX[k][0]) > V1_TOL or abs(max(p[k] for p in pts) - V1_BOX[k][1]) > V1_TOL
               for k in range(3)):
            continue
        edges = Counter()
        for i in fl:                                 # closed shell: every welded edge is shared by exactly two faces
            r = [rep[v[0]] for v in L.faces[i]['verts'][:3]]
            for a, b in ((r[0], r[1]), (r[1], r[2]), (r[2], r[0])):
                edges[(min(a, b), max(a, b))] += 1
        if set(edges.values()) != {2}:
            continue
        hits.append(fl)
    return hits


for _k in (0, 1):
    _hit = v1_box_faces(lods[_k])
    assert len(_hit) == 1, ('engine box not found exactly once in visual LOD', _k, len(_hit))
    _gone = set(_hit[0])
    log.append('V1 engine-bay box removed (LOD res %s): %d faces %s, materials %s'
               % (lods[_k].res, len(_gone), sorted(_gone), dict(Counter(lods[_k].faces[i]['mat'].split('\\')[-1] for i in _gone))))
    lods[_k] = mlod.subset_lod(lods[_k], [i for i in range(len(lods[_k].faces)) if i not in _gone])

# -------------------------------------------------------------------- V2. headlights: dark reflector bowl behind each lens, bulb proxy behind the lens
# The lenses (selections light_left / light_right) become transparent in the config/rvmats (forester_lights*), so one would
# look through them into the empty bay, and the replacement_headlight proxies (Reflector_1_1 / Reflector_2_1) sat IN FRONT
# of the lens: the proxy origin was at z -3.525, the lens front surface at the bulb axis is z -3.46 / -3.47 (the lens is a thin
# slanted double-walled shell: front and back surface ~0.09 m apart, measured by ray casts along z through the lens faces).
#  a) bulb: proxy points p0..p2 are moved +Z (backwards) so that the origin lies V2_BULB_BEHIND behind the lens FRONT surface
#     at the bulb axis (x/y unchanged, orientation unchanged = same up/dir vectors). Proxy names / selections are kept.
#     Only the res LODs carry these proxies (the View/Fire geometry never had them), the Memory LOD light points
#     (light_left/_dir, the beam origin) are NOT moved: the beam should start at the lens, not inside the car.
#  b) bowl: 5 opaque quads (4 walls + back plate), a funnel from just behind the lens' BACK surface (the rim follows the
#     slanted surface, corner heights are ray-cast) to a smaller back plate V2_BOWL depth behind it. Winding: the numeric
#     (p1-p0)x(p2-p0) of every face of this model points AWAY from the viewer (checked on 22 059 of 22 060 body faces), so each
#     quad is wound until that holds for a viewer inside the cavity. Material forester_chassis (dull dark metal, no env-map
#     blow-out like the paint) with a procedural dark colour texture, UV (0,0) on flat normal/smdi texels. Faces belong to
#     NO selection (the lens selections carry the transparent hidden-selection material, the bowl must stay opaque).
V2_LIGHTS = (('light_left', 'Reflector_1_1'), ('light_right', 'Reflector_2_1'))
V2_BULB_BEHIND = 0.22                    # m, bulb origin behind the lens front surface (task: 0.15..0.25)
V2_BOWL_BOX = (-0.21, 0.21, -0.14, 0.085)   # m, opening relative to the bulb axis: x0, x1, y0, y1 (lens is ~0.48 x 0.35; the paint bezel above it starts at y 1.386)
V2_BOWL_DEPTH = 0.30                     # m, back plate behind the lens back surface at the bulb axis
V2_BOWL_BACK = 0.55                      # back plate size relative to the opening
V2_BOWL_TEX = '#(argb,8,8,3)color(0.07,0.07,0.08,1,CO)'
V2_BOWL_MAT = MATS['Chassis'][1]


def v2_ray_z(tris, x, y):
    """z of every intersection of the line (x, y, *) with the triangles (list of 3 points), sorted."""
    zs = []
    for a, b, c in tris:
        # barycentric test in the xy plane, then z interpolation
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
        w2 = 1.0 - w0 - w1
        if w0 >= 0 and w1 >= 0 and w2 >= 0:
            zs.append(w0 * a[2] + w1 * b[2] + w2 * c[2])
    return sorted(zs)


def v2_headlight(L, lens_sel, proxy_sel):
    lens = []
    for fi in mlod.sel_faces(L, lens_sel):
        f = L.faces[fi]
        ps = [L.pts[v[0]][:3] for v in f['verts'][:f['nv']]]
        for k in range(1, len(ps) - 1):
            lens.append((ps[0], ps[k], ps[k + 1]))
    pf = mlod.sel_faces(L, proxy_sel)
    assert len(pf) == 1 and L.faces[pf[0]]['nv'] == 3, (proxy_sel, pf)
    pi = [v[0] for v in L.faces[pf[0]]['verts'][:3]]
    ox, oy, oz = L.pts[pi[0]][:3]
    zs = v2_ray_z(lens, ox, oy)
    assert len(zs) >= 2, ('lens not hit at the bulb axis', lens_sel, zs)
    z_front, z_back = zs[0], zs[-1]
    dz = (z_front + V2_BULB_BEHIND) - oz
    for p in pi:
        L.pts[p][2] += dz
    bx0, bx1, by0, by1 = V2_BOWL_BOX
    mx, my = ox + 0.5 * (bx0 + bx1), oy + 0.5 * (by0 + by1)            # opening centre
    hx, hy = 0.5 * (bx1 - bx0), 0.5 * (by1 - by0)
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    front, back = [], []
    for sx, sy in ring:
        x, y = mx + sx * hx, my + sy * hy
        zz = v2_ray_z(lens, x, y)
        assert zz, ('bowl corner outside the lens', lens_sel, x, y)
        front.append(mlod.add_point(L, x, y, zz[-1] + 0.01))
        back.append(mlod.add_point(L, mx + sx * hx * V2_BOWL_BACK, my + sy * hy * V2_BOWL_BACK, z_back + V2_BOWL_DEPTH))
    cav = (mx, my, z_back + 0.5 * V2_BOWL_DEPTH)
    quads = [[front[0], front[1], back[1], back[0]], [front[1], front[2], back[2], back[1]],
             [front[2], front[3], back[3], back[2]], [front[3], front[0], back[0], back[3]], [back[0], back[1], back[2], back[3]]]
    for q in quads:
        P = [L.pts[i][:3] for i in q]
        for _try in (0, 1):
            e1 = [P[1][k] - P[0][k] for k in range(3)]; e2 = [P[2][k] - P[0][k] for k in range(3)]
            n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
            ln = math.sqrt(sum(c * c for c in n)); n = [c / ln for c in n]
            cen = [sum(p[k] for p in P) / 4.0 for k in range(3)]
            if sum(n[k] * (cav[k] - cen[k]) for k in range(3)) < 0:
                break                      # numeric normal points away from the cavity = face is visible from inside
            q.reverse(); P.reverse()
        else:
            raise AssertionError('bowl quad cannot be wound towards the cavity')
        mlod.add_face(L, q, 0, V2_BOWL_TEX, V2_BOWL_MAT, n)
    return dict(lens=lens_sel, front=round(z_front, 3), back=round(z_back, 3), bulb_dz=round(dz, 3),
                bulb_z=round(oz + dz, 3), centre=(round(ox, 3), round(oy, 3)))


for _k in (0, 1):
    if OLD_HEADLIGHT:
        for _lens, _prx in V2_LIGHTS:
            _r = v2_headlight(lods[_k], _lens, _prx)
            log.append('V2 headlight %s (LOD res %s): lens front z %s, back z %s, bulb proxy moved %+.3f m to z %s, bowl 5 quads'
                       % (_prx, lods[_k].res, _r['front'], _r['back'], _r['bulb_dz'], _r['bulb_z']))
    else:
        lods[_k] = HB.build(lods[_k], V2_LIGHTS, P + 'forester_lights.rvmat', MATS['Chassis'][1],
                             v2_ray_z, WHEEL_R - 0.6332, log)
# -------------------------------------------------------------------- 10b. instrument-cluster dial faces: own texture + planar UVs
# The four dial FACES (flat discs carrying the scale) get their own texture forester_gauges_co.paa (1024x1024 atlas, four
# 512x512 cells) and planar UVs in set 0 (face records AND the set-0 '#UVSet#' tag). Material/rvmat stay unchanged, faces stay
# in 'light_dashboard'. Each dial is stacked from 4 connected components of that selection: face = triangle fan (30/31 faces,
# planar disc, deepest), bezel front = 64/66-face annulus 6 mm in front of the face, plus two cylinder walls; only the
# fan is remapped (the bezel keeps forester_interior_co).
# ATLAS CONTRACT (the texture agent draws to it; image row 0 = v 0 = top, no v flip anywhere in the pipeline: texgen.py
# rasterises v straight to rows, the wheel UVs are converted 1-v from Blender, so p3d v is "down"):
#   tachometer = top-left cell (origin 0,0), speedometer = top-right (0.5,0), temperature = bottom-left (0,0.5),
#   fuel = bottom-right (0.5,0.5); dial centre = cell origin + (0.25,0.25); face radius -> 0.2344 (240 px of 512).
#   u grows to the driver's right (model -X), v grows DOWN the dial (toward -Y projected on the dial plane).
GAUGE_TEX = P + 'forester_gauges_co.paa'
GAUGE_R_UV = 0.2344
GAUGE_CELL = {'tacho': (0.0, 0.0), 'speedo': (0.5, 0.0), 'temp': (0.0, 0.5), 'fuel': (0.5, 0.5)}


def gauge_faces(L):
    """-> {dial name: [face index, ...]} : the 30/31-triangle planar fans of 'light_dashboard' (dial faces)."""
    dash_ = mlod.sel_faces(L, 'light_dashboard')
    par_ = {}

    def fnd(a):
        while par_.setdefault(a, a) != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    for fi in dash_:
        vs = [v[0] for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        for v in vs[1:]:
            par_[fnd(v)] = fnd(vs[0])
    comps_ = {}
    for fi in dash_:
        comps_.setdefault(fnd(L.faces[fi]['verts'][0][0]), []).append(fi)
    fans = []
    for fl in comps_.values():
        if len(fl) not in (30, 31):
            continue
        ps = [L.pts[v[0]] for fi in fl for v in L.faces[fi]['verts'][:3]]
        ext = max(max(p[0] for p in ps) - min(p[0] for p in ps), max(p[1] for p in ps) - min(p[1] for p in ps))
        if ext > 0.04:
            fans.append((sum(p[0] for p in ps) / len(ps), ext, fl))
    assert len(fans) == 4, len(fans)
    big = sorted([f for f in fans if f[1] > 0.1], key=lambda f: -f[0])     # larger x = driver's left
    small = sorted([f for f in fans if f[1] <= 0.1], key=lambda f: -f[0])
    assert len(big) == 2 and len(small) == 2
    return {'tacho': big[0][2], 'speedo': big[1][2], 'temp': small[0][2], 'fuel': small[1][2]}


def kasa_fit(pl):
    """Least-squares circle (Kasa) through 2D points -> (centre x, centre y, radius)."""
    n_ = len(pl)
    sx = sum(x for x, y in pl); sy = sum(y for x, y in pl)
    sxx = sum(x * x for x, y in pl); syy = sum(y * y for x, y in pl); sxy = sum(x * y for x, y in pl)
    sz = sum(x * x + y * y for x, y in pl)
    sxz = sum(x * (x * x + y * y) for x, y in pl); syz = sum(y * (x * x + y * y) for x, y in pl)
    A = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, n_]]; B = [sxz, syz, sz]

    def det3(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    D = det3(A)
    sol = []
    for k in range(3):
        M = [row[:] for row in A]
        for i in range(3):
            M[i][k] = B[i]
        sol.append(det3(M) / D)
    cu, cv = sol[0] / 2, sol[1] / 2
    return cu, cv, math.sqrt(sol[2] + cu * cu + cv * cv)


def gauge_uv(L, fl, cell):
    """Planar UV for one dial face component; returns ((u0, v0, u1, v1) bbox, in-plane radius)."""
    pids = sorted(set(v[0] for fi in fl for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]))
    p3 = [L.pts[i][:3] for i in pids]
    f0 = [L.pts[v[0]][:3] for v in L.faces[fl[0]]['verts'][:3]]
    a = [f0[1][i] - f0[0][i] for i in range(3)]; b = [f0[2][i] - f0[0][i] for i in range(3)]
    n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    ln = math.sqrt(sum(x * x for x in n)); n = [x / ln for x in n]
    if n[2] < 0:
        n = [-x for x in n]                    # the face looks toward the driver (+Z side); stored normals point inwards
    r = [-1.0, 0.0, 0.0]
    d = sum(r[i] * n[i] for i in range(3)); r = [r[i] - d * n[i] for i in range(3)]
    ln = math.sqrt(sum(x * x for x in r)); r = [x / ln for x in r]
    up = [n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0]]
    if up[1] < 0:
        up = [-x for x in up]
    c0 = [sum(p[i] for p in p3) / len(p3) for i in range(3)]
    pl = [(sum((p[i] - c0[i]) * r[i] for i in range(3)), sum((p[i] - c0[i]) * up[i] for i in range(3))) for p in p3]
    # least-squares circle fit (Kasa) through the rim vertices -> centre and radius from the face's own geometry
    cu, cv, rad = kasa_fit(pl)
    k = GAUGE_R_UV / rad
    idx = {pid: (x, y) for pid, (x, y) in zip(pids, pl)}
    box = [9.0, 9.0, -9.0, -9.0]
    for fi in fl:
        f = L.faces[fi]
        f['tex'] = GAUGE_TEX
        for q in range(f['nv']):
            x, y = idx[f['verts'][q][0]]
            u = cell[0] + 0.25 + (x - cu) * k
            v = cell[1] + 0.25 - (y - cv) * k      # v grows down
            f['verts'][q][2] = u; f['verts'][q][3] = v
            box = [min(box[0], u), min(box[1], v), max(box[2], u), max(box[3], v)]
    return box, rad


def apply_gauge_uvs(L):
    faces_ = gauge_faces(L)
    for name, fl in faces_.items():
        box, rad = gauge_uv(L, fl, GAUGE_CELL[name])
        log.append('gauge %s (LOD res %s): %d faces, in-plane radius %.4f m, UV bbox u %.4f..%.4f v %.4f..%.4f'
                   % (name, L.res, len(fl), rad, box[0], box[2], box[1], box[3]))
    # rewrite the set-0 #UVSet# tag from the face records (u32 set index, then per face per vertex f32 u, v)
    t0 = None
    for t in L.tags:
        if t[1] == '#UVSet#' and struct.unpack_from('<I', t[2], 0)[0] == 0:
            t0 = t
    assert t0 is not None
    o = 4
    for f in L.faces:
        for q in range(f['nv']):
            struct.pack_into('<ff', t0[2], o, f['verts'][q][2], f['verts'][q][3]); o += 8
    assert o == len(t0[2])


# -------------------------------------------------------------------- R2. RHD: mirror the cabin interior (only with RHD)
# Runs on the final (translated) visual LODs res 1/2, BEFORE the dial loop below, so 10b maps the dial faces of the
# mirrored cluster with the unchanged contract (roles by position as the new driver sees them, u to the driver's right =
# model -X, text not mirrored). What moves:
#   cabin  = faces textured forester_interior_co / forester_gauges_co whose connected component (shared point indices,
#            all faces of the LOD) has no other material. This drops exactly 1 face (rear face of the engine-bay box in
#            front of the firewall, z=-1.345, material from nearest_material); everything else on the interior texture
#            (dashboard, cluster, light_dashboard, steering wheel, pedals, console, seats, headliner, trunk trim) moves.
#   needles = see needle_parts(): TRANSLATED (x only) onto the mirrored dial that holds THEIR role, not mirrored, so their
#            rest angle (= start of that role's scale) is kept; a mirrored needle would rest at the END of the scale. The
#            mirrored dials swap roles inside each size class (see rhd_needles), so a needle does NOT go to its own mirror image.
# Every other face (paint, glass, chassis, proxies) and every other LOD stays as built.
# Traps handled: mirrored faces get x -> 2c-x on their points, normals mirrored (n.x = -n.x), vertex order reversed
# (point, normal, u, v move together) and the per-face UVs reversed in EVERY #UVSet# tag; a point (or normal) also used
# by a face that does not get the same transform is DUPLICATED (selection / #Selected# bytes copied), never moved;
# face indices do not change, so per-face selection bytes stay valid.
NEEDLE_FACES = {'tacho': 112, 'speedo': 112, 'temp': 110, 'fuel': 110}   # expected face count of each needle (measured)
RHD_NEEDLE_MODE = 'translate'      # 'mirror' = literal mirror image (needles would rest at the right end of the scale)


def rhd_cabin_faces(L):
    cab_tex = (MATS['Interior'][0], GAUGE_TEX)
    par_ = {}

    def fnd(a):
        while par_.setdefault(a, a) != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    for f in L.faces:
        vs = [v[0] for v in f['verts'][:f['nv']]]
        for v in vs[1:]:
            par_[fnd(v)] = fnd(vs[0])
    comp = [fnd(f['verts'][0][0]) for f in L.faces]
    mixed = set(c for c, f in zip(comp, L.faces) if f['tex'] not in cab_tex)
    cab = [i for i, f in enumerate(L.faces) if f['tex'] in cab_tex and comp[i] not in mixed]
    dropped = [i for i, f in enumerate(L.faces) if f['tex'] in cab_tex and comp[i] in mixed]
    return cab, dropped


def needle_parts(L, cab):
    """-> {dial role: dict(faces, c0, rad, n)} : the pointer (hub + blade) in front of each of the 4 dial faces, found on
    the UNMIRRORED LOD (roles = LHD positions: tacho/speedo/temp/fuel). Used by both variants (dial selections, see 10c)
    and by RHD (translation). A needle = ONE whole connected component (points welded at 0.1 mm, because the source
    mesh has duplicate points) of the cabin faces that are not light_dashboard, lying within the bezel's outer radius
    (1.06 x face radius) and -6..+12 mm from the face plane (the hub pin reaches 3 mm behind the face, the pointer sits
    2..4 mm in front). Exactly one per dial, with the expected face count."""
    dash_ = set(mlod.sel_faces(L, 'light_dashboard'))
    wid_, par_ = {}, []

    def wp(pi):
        p = L.pts[pi]
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
        if k not in wid_:
            wid_[k] = len(par_); par_.append(len(par_))
        return wid_[k]

    def fnd(a):
        while par_[a] != a:
            par_[a] = par_[par_[a]]; a = par_[a]
        return a
    cand = [i for i in cab if i not in dash_]
    for fi in cand:
        vs = [wp(v[0]) for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        for v in vs[1:]:
            par_[fnd(v)] = fnd(vs[0])
    comps_ = {}
    for fi in cand:
        comps_.setdefault(fnd(wp(L.faces[fi]['verts'][0][0])), []).append(fi)
    out = {}
    for name, fl in gauge_faces(L).items():
        ps = [L.pts[v[0]][:3] for fi in fl for v in L.faces[fi]['verts'][:3]]
        c0 = [(min(p[k] for p in ps) + max(p[k] for p in ps)) / 2.0 for k in range(3)]   # disc: bbox centre = centre
        rad = (max(p[0] for p in ps) - min(p[0] for p in ps)) / 2.0                     # x is in the dial plane
        f0 = [L.pts[v[0]][:3] for v in L.faces[fl[0]]['verts'][:3]]
        a = [f0[1][k] - f0[0][k] for k in range(3)]; b = [f0[2][k] - f0[0][k] for k in range(3)]
        n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        ln = math.sqrt(sum(x * x for x in n)); n = [x / ln for x in n]
        if n[2] < 0:
            n = [-x for x in n]                            # toward the driver (+Z)
        nd = []
        for cfl in comps_.values():
            ok = True
            for fi in cfl:
                for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]:
                    d = [L.pts[v[0]][k] - c0[k] for k in range(3)]
                    h = sum(d[k] * n[k] for k in range(3))
                    r = math.sqrt(max(0.0, sum(x * x for x in d) - h * h))
                    if not (-0.006 < h < 0.012 and r < 1.06 * rad):
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                nd.append(cfl)
        assert len(nd) == 1 and len(nd[0]) == NEEDLE_FACES[name], (name, [len(c) for c in nd])
        out[name] = dict(faces=nd[0], c0=c0, rad=rad, n=n)
    return out


def rhd_needles(L, parts):
    """-> {face index: dx}. RHD: each needle is TRANSLATED (x only) onto the dial that holds ITS role in the mirrored
    cluster. Roles go by position as the new driver sees them (larger x = left), so the mirrored dials swap roles inside
    each size class: the dial that was 'speedo' (right big) is now the left big one = 'tacho' and so on. The needle of
    role R keeps its rest angle (= the scale zero the texture draws for R), so it has to move to the dial of role R, not
    to the mirror image of its own dial (that would put the temp needle, rest down-left, on the fuel dial, whose zero is
    down-right). The dial pairs of one size share y and z (checked), so a shift along x is exact."""
    mir = {nm: 2.0 * RHD_C - p['c0'][0] for nm, p in parts.items()}
    tgt = {}
    for big, roles in ((True, ('tacho', 'speedo')), (False, ('temp', 'fuel'))):
        src = sorted([nm for nm, p in parts.items() if (p['rad'] > 0.05) == big], key=lambda nm: -mir[nm])
        assert len(src) == 2
        for role, s_ in zip(roles, src):
            assert max(abs(parts[role]['c0'][k] - parts[s_]['c0'][k]) for k in (1, 2)) < 2e-4, (role, s_)
            tgt[role] = mir[s_]                                  # centre x of the mirrored dial that now holds this role
    out = {}
    for name, p in parts.items():
        dx = tgt[name] - p['c0'][0]
        for fi in p['faces']:
            assert fi not in out
            out[fi] = dx
        log.append('RHD needle %s (LOD res %s): %d faces, dial centre x %.4f -> %.4f (mirror image of the same dial: %.4f)'
                   % (name, L.res, len(p['faces']), p['c0'][0], tgt[name], mir[name]))
    return out


def rhd_transform(L, mirror, shift, c):
    """mirror: face indices reflected across x=c; shift: {face index: dx} translated along x. Returns stats."""
    # per-point data handled below: selections, #Selected#, #Lock# (bytes); a tag type not listed here would need care
    assert all(mlod.is_selection(t[1]) or t[1] in ('#UVSet#', '#Selected#', '#Lock#', '#EndOfFile#') for t in L.tags)
    mode = {}
    for fi in mirror:
        mode[fi] = 'm'
    for fi, dx in shift.items():
        assert fi not in mode
        mode[fi] = ('s', dx)
    puse = {}                                              # point -> set of modes ('-' = untouched face)
    for fi, f in enumerate(L.faces):
        for v in f['verts'][:f['nv']]:
            puse.setdefault(v[0], set()).add(mode.get(fi, '-'))
    seltags = [t for t in L.tags if mlod.is_selection(t[1]) or t[1] in ('#Selected#', '#Lock#')]
    pmap = {}                                              # (point, mode) -> point index to use
    ndup = 0
    for p in sorted(puse):
        ms = sorted((m for m in puse[p] if m != '-'), key=str)
        for k, m in enumerate(ms):
            if k == 0 and '-' not in puse[p]:
                q = p                                          # used by this transform only: move in place
            else:
                q = mlod.add_point(L, *L.pts[p])               # shared: duplicate, the original stays where it is
                for t in seltags:
                    t[2][q] = t[2][p]
                ndup += 1
            pmap[(p, m)] = q
    x0 = {p: L.pts[p][0] for (p, m) in pmap}              # original x (a point moved in place is also a copy source)
    for (p, m), q in pmap.items():
        L.pts[q][0] = 2.0 * c - x0[p] if m == 'm' else x0[p] + m[1]
    # normals of mirrored faces: mirror in place unless another face (any other mode) uses them -> duplicate
    nuse = {}
    for fi, f in enumerate(L.faces):
        for v in f['verts'][:f['nv']]:
            nuse.setdefault(v[1], set()).add(mode.get(fi) == 'm')
    nmap = {}
    nndup = 0
    for fi in mirror:
        for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]:
            ni = v[1]
            if ni not in nmap:
                if nuse[ni] == {True}:
                    nmap[ni] = ni
                else:
                    nmap[ni] = len(L.normals); L.normals.append(list(L.normals[ni])); nndup += 1
                L.normals[nmap[ni]][0] = -L.normals[ni][0]
    # per-face UV offsets in the #UVSet# tags (u32 set index, then per face per vertex f32 u, v)
    uvoff = []; o = 4
    for f in L.faces:
        uvoff.append(o); o += 8 * f['nv']
    uvtags = [t for t in L.tags if t[1] == '#UVSet#']
    for t in uvtags:
        assert len(t[2]) == o
    for fi, f in enumerate(L.faces):
        m = mode.get(fi)
        if m is None:
            continue
        nv = f['nv']
        for k in range(nv):
            f['verts'][k][0] = pmap[(f['verts'][k][0], m)]
        if m == 'm':
            f['verts'][:nv] = [[v[0], nmap[v[1]], v[2], v[3]] for v in reversed(f['verts'][:nv])]
            for t in uvtags:
                blk = [t[2][uvoff[fi] + 8 * k:uvoff[fi] + 8 * k + 8] for k in range(nv)]
                t[2][uvoff[fi]:uvoff[fi] + 8 * nv] = b''.join(reversed(blk))
    return ndup, nndup


if INTERIOR:
    # I2a: reversed twins of the A-pillar trim faces that face the body side (before R2: RHD mirrors them with the trims)
    for _L in (lods[0], lods[1]):
        IB.apillar_twins(_L, MATS, log)
    if not OLD_DASHCAP:
        # V2-2 (visual-2): dashboard end caps, before R2 so that RHD mirrors them with the dashboard
        for _L in (lods[0], lods[1]):
            IB.dash_caps(_L, MATS, log)

NEEDLES = {}                       # LOD res -> needle_parts() of the unmirrored LOD (both variants, used by block 10c)
for _L in (lods[0], lods[1]):
    _cab, _drop = rhd_cabin_faces(_L)
    NEEDLES[_L.res] = needle_parts(_L, _cab)
    if RHD:
        _shift = rhd_needles(_L, NEEDLES[_L.res]) if RHD_NEEDLE_MODE == 'translate' else {}
        _mir = [i for i in _cab if i not in _shift]
        _nd, _nnd = rhd_transform(_L, _mir, _shift, RHD_C)
        log.append('RHD cabin (LOD res %s): %d faces mirrored, %d needle faces translated, %d interior faces kept %s, '
                   '%d points / %d normals duplicated' % (_L.res, len(_mir), len(_shift), len(_drop), _drop, _nd, _nnd))

for _L in (lods[0], lods[1]):
    apply_gauge_uvs(_L)

# -------------------------------------------------------------------- 10c. dial needles: selections, memory axes, colour
# Makes the four needles (already in the model: hub + blade, 110-112 faces each, found by needle_parts() on the unmirrored
# LOD) animatable by model.cfg (IndicatorRPM / IndicatorSpeed / IndicatorCoolant / IndicatorFuel, sources rpm / speed /
# coolant / fuel). Runs on the FINAL visual LODs (after the RHD translation, after 10b), in both variants:
#  1. each needle's faces go into their own selection dial_rpm / dial_speed / dial_temp / dial_fuel in BOTH visual LODs
#     (points follow the faces; asserted: no needle point is shared with another face, so nothing else is dragged along);
#  2. Memory LOD: <selection>_axis = two points through the dial centre ON the dial face plane (centre = circle fit through
#     the face's rim = the texture centre), the second one DIAL_AXIS_LEN (1 cm) along the face normal toward the driver.
#     Normal and centre are computed from the (RHD: mirrored) dial face geometry, nothing is hard-coded (n ~ (0, .2495, .9684));
#  3. needle colour: the needles are on the dark interior atlas (invisible on the black dial face), so their faces get a
#     procedural solid orange texture (see NEEDLE_TEX). Material/rvmat stay forester_interior.rvmat.
# Rotation sign: the axis points TOWARD the driver, so a positive model.cfg angle turns the needle clockwise as the
# driver sees it (numeric rotation by +angle about the axis; derivation in docs/reports/model.md "Приборы: стрелки").
DIAL_SEL = {'tacho': 'dial_rpm', 'speedo': 'dial_speed', 'temp': 'dial_temp', 'fuel': 'dial_fuel'}
DIAL_AXIS_LEN = 0.01        # m, second axis point = first + normal * this (toward the driver)
# 'dial' = axis through the dial (texture) centre, as the scales are drawn around it. 'hub' = through the needle's own hub:
# the big needles' hubs sit 2 mm from the dial centre (no difference), the small ones 16 mm (see the log), so 'hub' keeps
# the small hubs still and swings only the blade; the drawn scale arcs are centred on the dial, though.
DIAL_AXIS_AT = 'dial'
# Procedural face texture: DayZ/Arma accept "#(argb,w,h,mips)color(r,g,b,a,TYPE)" as a face texture in a p3d (this mod's
# rvmats already use it for every stage texture), so no new .paa and no UV work: all UVs may stay where they are. CO =
# colour map; (1, 0.45, 0.05) = signal orange, readable on the black dial and on the dark interior.
NEEDLE_TEX = '#(argb,8,8,3)color(1,0.45,0.05,1,CO)'
assert RHD_NEEDLE_MODE == 'translate' or not RHD    # model.cfg angles assume the rest angles are kept (needles not mirrored)


def dial_frame(L, fl):
    """Dial face fan -> dict(c = centre on the face plane (circle fit), n = normal toward the driver, r = driver's right
    in the plane (-X), up = driver's up in the plane, rad). Same basis as gauge_uv."""
    pids = sorted(set(v[0] for fi in fl for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]))
    p3 = [L.pts[i][:3] for i in pids]
    f0 = [L.pts[v[0]][:3] for v in L.faces[fl[0]]['verts'][:3]]
    a = [f0[1][i] - f0[0][i] for i in range(3)]; b = [f0[2][i] - f0[0][i] for i in range(3)]
    n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    ln = math.sqrt(sum(x * x for x in n)); n = [x / ln for x in n]
    if n[2] < 0:
        n = [-x for x in n]
    r = [-1.0, 0.0, 0.0]
    d = sum(r[i] * n[i] for i in range(3)); r = [r[i] - d * n[i] for i in range(3)]
    ln = math.sqrt(sum(x * x for x in r)); r = [x / ln for x in r]
    up = [n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0]]
    if up[1] < 0:
        up = [-x for x in up]
    m = [sum(p[i] for p in p3) / len(p3) for i in range(3)]
    pl = [(sum((p[i] - m[i]) * r[i] for i in range(3)), sum((p[i] - m[i]) * up[i] for i in range(3))) for p in p3]
    cu, cv, rad = kasa_fit(pl)
    return dict(c=[m[i] + cu * r[i] + cv * up[i] for i in range(3)], n=n, r=r, up=up, rad=rad)


def needle_hub(L, fl, fr):
    """Needle hub = the cylinder ring on the top level of the needle: iterated circle fit (outliers = the blade's root
    points) through the unique top-level points, in the dial plane. -> (hub centre 3D, hub radius)."""
    pts = {}
    for fi in fl:
        for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]:
            q = L.pts[v[0]]
            d = [q[i] - fr['c'][i] for i in range(3)]
            pts[(round(q[0], 4), round(q[1], 4), round(q[2], 4))] = (sum(d[i] * fr['r'][i] for i in range(3)),
                                                                   sum(d[i] * fr['up'][i] for i in range(3)),
                                                                   sum(d[i] * fr['n'][i] for i in range(3)))
    hm = max(q[2] for q in pts.values())
    top = [(q[0], q[1]) for q in pts.values() if q[2] > hm - 1e-4]
    med = lambda v: sorted(v)[len(v) // 2]   # noqa: E731
    cu, cv = med([q[0] for q in top]), med([q[1] for q in top])      # robust start: the ring dominates the top level
    R = med([math.hypot(q[0] - cu, q[1] - cv) for q in top])
    for _ in range(6):
        sel = [q for q in top if abs(math.hypot(q[0] - cu, q[1] - cv) - R) < 0.2 * R]
        assert len(sel) >= 20, len(sel)
        cu, cv, R = kasa_fit(sel)
    return [fr['c'][i] + cu * fr['r'][i] + cv * fr['up'][i] for i in range(3)], R


DIAL = {}                                   # (LOD res, role) -> dial_frame, hub centre
for _L in (lods[0], lods[1]):
    _gf = gauge_faces(_L)                   # final LOD: dial roles by position (RHD: for the new driver)
    _parts = NEEDLES[_L.res]
    _owner = {}
    for _role, _sel in DIAL_SEL.items():
        for _fi in _parts[_role]['faces']:
            for _v in _L.faces[_fi]['verts'][:_L.faces[_fi]['nv']]:
                assert _owner.setdefault(_v[0], _role) == _role, ('point shared by two needles', _role)
    # no needle point may be used by any other face: the selection moves points
    _needle_faces = set(fi for _r in DIAL_SEL for fi in _parts[_r]['faces'])
    for _fi, _f in enumerate(_L.faces):
        if _fi not in _needle_faces:
            for _v in _f['verts'][:_f['nv']]:
                assert _v[0] not in _owner, ('needle point %d also used by face %d' % (_v[0], _fi))
    for _role, _sel in DIAL_SEL.items():
        _fl = _parts[_role]['faces']
        assert len(_fl) == NEEDLE_FACES[_role]
        mlod.new_selection(_L, _sel, faces=_fl)
        for _fi in _fl:
            _L.faces[_fi]['tex'] = NEEDLE_TEX
        _fr = dial_frame(_L, _gf[_role])
        _hub, _hr = needle_hub(_L, _fl, _fr)
        _off = math.sqrt(sum((_hub[i] - _fr['c'][i]) ** 2 for i in range(3)))
        _du = sum((_hub[i] - _fr['c'][i]) * _fr['r'][i] for i in range(3))
        _dv = sum((_hub[i] - _fr['c'][i]) * _fr['up'][i] for i in range(3))
        # the needle must sit on the dial of ITS role (RHD: translated onto the role's dial, not onto its own mirror image)
        assert _off < 0.65 * _fr['rad'], (_role, _off, _fr['rad'])
        DIAL[(_L.res, _role)] = (_fr, _hub)
        log.append('needle %s -> selection %s (LOD res %s): %d faces, dial centre (%.4f, %.4f, %.4f) radius %.4f, hub centre '
                   '%.4f m from the dial centre (right %+.4f, up %+.4f), hub radius %.4f' % (
                       _role, _sel, _L.res, len(_fl), _fr['c'][0], _fr['c'][1], _fr['c'][2], _fr['rad'], _off, _du, _dv, _hr))

for _role, _sel in DIAL_SEL.items():
    (_fr, _hub), (_fr2, _hub2) = DIAL[(lods[0].res, _role)], DIAL[(lods[1].res, _role)]
    assert max(abs(_fr['c'][i] - _fr2['c'][i]) for i in range(3)) < 1e-6    # both visual LODs carry the same dials
    _p0 = _hub if DIAL_AXIS_AT == 'hub' else _fr['c']
    _p1 = [_p0[i] + DIAL_AXIS_LEN * _fr['n'][i] for i in range(3)]
    mp(_sel + '_axis', tuple(_p0), tuple(_p1))
    log.append('axis %s_axis (Memory LOD): (%.4f, %.4f, %.4f) -> (%.4f, %.4f, %.4f), direction (%.4f, %.4f, %.4f) toward the driver, '
               'at the %s centre' % ((_sel,) + tuple(_p0) + tuple(_p1) + tuple(_fr['n']) + (DIAL_AXIS_AT,)))

# -------------------------------------------------------------------- 10d. steering wheel: selection drivewheel + memory axis (points audit 7.2)
# The steering wheel = the welded component of interior faces classified 'steer' by texgen.interior_classes (0.6..0.9 wide,
# < 0.45 deep, > 0.5 tall, above y 1.1, > 500 faces); exactly one such component, STEER_FACES faces (measured). Its faces
# go into the selection drivewheel in both visual LODs (inside body, like dial_*). Memory LOD: drivewheel_axis = the fitted
# circle's centre and a second point DRIVEWHEEL_AXIS_LEN toward the dashboard (against the driver-ward normal), so the axis
# points at the dashboard like Land Rover / TrailTester. Everything is computed from the FINAL (RHD: mirrored) faces.
# Pre-scale units: block 12 scales the axis with the model (its length does not matter, only the direction).
STEER_FACES = 940
DRIVEWHEEL_AXIS_LEN = 0.02


def steer_faces(L):
    faces = [fi for fi in range(len(L.faces)) if 'interior' in L.faces[fi]['mat'] and L.faces[fi]['tex']]
    par = {}

    def find(a):
        while par.setdefault(a, a) != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    key = {}
    for fi in faces:
        f = L.faces[fi]
        ks = [tuple(round(c, 3) for c in L.pts[v[0]][:3]) for v in f['verts'][:f['nv']]]
        key[fi] = ks[0]
        r_ = find(ks[0])
        for k in ks[1:]:
            par[find(k)] = r_
    comp = {}
    for fi in faces:
        comp.setdefault(find(key[fi]), []).append(fi)
    out = []
    for l in comp.values():
        pts = [L.pts[v[0]] for fi in l for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        w = [hi[k] - lo[k] for k in range(3)]
        if 0.6 < w[0] < 0.9 and w[2] < 0.45 and w[1] > 0.5 and lo[1] > 1.1 and len(l) > 500:
            out.append(sorted(l))
    return out


def smallest_axis(pts3):
    """Direction of the smallest variance of a point cloud (cyclic Jacobi on the 3x3 covariance)."""
    n_ = float(len(pts3))
    m = [sum(p[i] for p in pts3) / n_ for i in range(3)]
    A = [[sum((p[i] - m[i]) * (p[j] - m[j]) for p in pts3) / n_ for j in range(3)] for i in range(3)]
    V = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(60):
        off = abs(A[0][1]) + abs(A[0][2]) + abs(A[1][2])
        if off < 1e-18:
            break
        for p_, q_ in ((0, 1), (0, 2), (1, 2)):
            if abs(A[p_][q_]) < 1e-30:
                continue
            th = 0.5 * math.atan2(2 * A[p_][q_], A[q_][q_] - A[p_][p_])
            c_, s_ = math.cos(th), math.sin(th)
            for k in range(3):
                a_, b_ = A[k][p_], A[k][q_]
                A[k][p_], A[k][q_] = c_ * a_ - s_ * b_, s_ * a_ + c_ * b_
            for k in range(3):
                a_, b_ = A[p_][k], A[q_][k]
                A[p_][k], A[q_][k] = c_ * a_ - s_ * b_, s_ * a_ + c_ * b_
            for k in range(3):
                a_, b_ = V[k][p_], V[k][q_]
                V[k][p_], V[k][q_] = c_ * a_ - s_ * b_, s_ * a_ + c_ * b_
    i_min = min(range(3), key=lambda i: A[i][i])
    return [V[k][i_min] for k in range(3)], m


def steer_frame(L, fl):
    """-> centre (3D, circle fit in the wheel plane), normal toward the driver (+Z side), radius."""
    pts3 = [L.pts[i][:3] for i in sorted(set(v[0] for fi in fl for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]))]
    n, m = smallest_axis(pts3)
    if n[2] < 0:
        n = [-x for x in n]
    r = [-1.0, 0.0, 0.0]
    d = sum(r[i] * n[i] for i in range(3)); r = [r[i] - d * n[i] for i in range(3)]
    ln = math.sqrt(sum(x * x for x in r)); r = [x / ln for x in r]
    up = [n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0]]
    if up[1] < 0:
        up = [-x for x in up]
    pl = [(sum((p[i] - m[i]) * r[i] for i in range(3)), sum((p[i] - m[i]) * up[i] for i in range(3))) for p in pts3]
    cu, cv, rad = kasa_fit(pl)
    return [m[i] + cu * r[i] + cv * up[i] for i in range(3)], n, rad


STEER = {}
for _L in (lods[0], lods[1]):
    _comps = steer_faces(_L)
    assert len(_comps) == 1 and len(_comps[0]) == STEER_FACES, [len(c) for c in _comps]
    _fl = _comps[0]
    _own = set(v[0] for fi in _fl for v in _L.faces[fi]['verts'][:_L.faces[fi]['nv']])
    _fs = set(_fl)
    for _fi, _f in enumerate(_L.faces):       # the selection moves points: no wheel point may belong to another face
        if _fi not in _fs:
            for _v in _f['verts'][:_f['nv']]:
                assert _v[0] not in _own, ('steering wheel point %d also used by face %d' % (_v[0], _fi))
    mlod.new_selection(_L, 'drivewheel', faces=_fl)
    STEER[_L.res] = steer_frame(_L, _fl)
    log.append('steering wheel -> selection drivewheel (LOD res %s): %d faces, circle centre (%.4f, %.4f, %.4f) radius %.4f, normal (%.4f, %.4f, %.4f)'
               % ((_L.res, len(_fl)) + tuple(STEER[_L.res][0]) + (STEER[_L.res][2],) + tuple(STEER[_L.res][1])))
(_c0, _n0, _r0), (_c1, _n1, _r1) = STEER[lods[0].res], STEER[lods[1].res]
assert max(abs(_c0[i] - _c1[i]) for i in range(3)) < 1e-6        # both visual LODs carry the same wheel
_a1 = [_c0[i] - DRIVEWHEEL_AXIS_LEN * _n0[i] for i in range(3)]
mp('drivewheel_axis', tuple(_c0), tuple(_a1))
log.append('axis drivewheel_axis (Memory LOD): (%.4f, %.4f, %.4f) -> (%.4f, %.4f, %.4f), toward the dashboard' % (tuple(_c0) + tuple(_a1)))

# ==================================================================== I2. INTERIOR: inner shell + closing panels of the body
# Runs last on the final visual LODs (after RHD mirroring and every selection step), identically for LHD and RHD (it reads
# only paint/glass faces, which RHD does not touch, and fixed positions). Pre-scale units, final frame.
if INTERIOR:
    for _L in (lods[0], lods[1]):
        _fl = [i for i, f in enumerate(_L.faces) if f['tex'] in (MATS['Paint'][0], MATS['Windows'][0], HB.GASKET_TEX)]
        _n0 = len(_L.faces)
        _tw = IB.flip_faces(_L, _fl)
        log.append('I2 body inner shell (LOD res %s): %d reversed twins of paint/glass faces (was %d faces)' % (_L.res, len(_tw), _n0))
        _bc = IB.body_closing(_L, MATS, V2_BOWL_TEX if OLD_HEADLIGHT else None, log, old_trunkwall=OLD_TRUNKWALL)
        log.append('I2 body closing (LOD res %s): %s, total %d faces now' % (_L.res, ', '.join('%s %d' % (k, len(v)) for k, v in _bc.items()), len(_L.faces)))
# ==================================================================== E1. ENGINE BAY (visual-2, engine_build.py; SUG_OLD_ENGINE=1: Niva proxy)
# Procedural engine instead of the vanilla Niva engine proxy, the same in LHD and RHD (after R2: not mirrored).
if not OLD_ENGINE:
    for _L in (lods[0], lods[1]):
        EB.engine_bay(_L, MATS, BODY_AXIS_X, log)

mlod.write(lods, os.path.join(OUT, 'forester_rhd.p3d' if RHD else 'forester.p3d'))

# item models: translate item centres into the lifted frame is NOT needed (items are local);
# but the proxy positions inside forester.p3d were translated together with everything else. Good.

# -------------------------------------------------------------------- 11. wheel items
# (the visual mesh comes from wheel_mesh() in block 8a; without SUG_OLD_HUBS=1 the brake/hub parts are left out, they are
# in the body now, block 8b)
def build_wheel(name, squash=1.0, rim=None):
    L = wheel_mesh(squash)
    if not OLD_HUBS:
        L = mlod.subset_lod(L, WHEEL_KEEP)
    if rim:          # colour variant: same mesh and UVs, the rim faces (rim + nuts) get their own texture / material
        n_rim = 0
        for f in L.faces:
            if f['tex'] == P + 'forester_rim_co.paa':
                f['tex'], f['mat'] = P + rim + '_co.paa', P + rim + '.rvmat'
                n_rim += 1
        assert n_rim > 0, name
        log.append('%s: %d rim faces -> %s' % (name, n_rim, rim))
    out = [L]
    # LOD set as in working community wheel proxies (Land Rover / TrailTester mods: Geometry with #Mass# 20,
    # Memory with wheel/ce_center/ce_radius, View Geometry, Fire Geometry)
    for res in (1e13, 1e15, 6e15, 7e15):
        g = mlod.new_lod(res)
        if res == 1e15:
            for sel, p in (('wheel', (0.0, 0.0, 0.0)), ('ce_center', (0.0, 0.0, 0.0)), ('ce_radius', (0.0, 0.0, WHEEL_R))):
                mlod.new_selection(g, sel, points=[mlod.add_point(g, *p)])
            out.append(g)
            continue
        mlod.add_prism(g, ['Component01'], 0.0, 0.0, 0.0, WHEEL_R * 0.98, WHEEL_W / 2, 16)
        mlod.add_prop(g, 'autocenter', '0')
        if res == 1e13:   # item mass lives in the Geometry LOD only
            g.tags.insert(len(g.tags) - 1, [1, '#Mass#', bytearray(struct.pack('<%df' % len(g.pts), *([WHEEL_MASS / len(g.pts)] * len(g.pts))))])
        out.append(g)
    mlod.write(out, os.path.join(OUT, name))


build_wheel('forester_wheel.p3d')
build_wheel('forester_wheel_destroyed.p3d', squash=0.78)
# owner request after kit 4: black wheels as an EXTRA item (SUG_Forester_Wheel_Black), the silver wheel stays the default
build_wheel('forester_wheel_black.p3d', rim='forester_rim_black')

# ==================================================================== 12. REAL SIZE: one uniform scale of every written model
# (scale workstream, step 3; constants SCALE / TYRE_R_REAL / DOOR_* at the top). Every point of every LOD is multiplied by
# SCALE about the model's own origin: the body about (0, 0, 0) = ground under the wheelbase midpoint, symmetric to the
# WHEELS (x = BODY_AXIS_X +- WHEEL_X_F / WHEEL_X_R, centred on the paint symmetry plane x = -0.0127, which becomes -0.0071 (the RHD mirror plane follows, rhd_check
# recovers it from the data); items (doors, hood, trunk, wheels) about their own origin, which is where their proxies sit.
# Normals are unchanged (uniform scale), #Mass# is kg per point (unchanged; the centre of mass scales with the points).
# Three things keep ABSOLUTE sizes (their scaled length would mean something else):
#   - proxy triangles (origin scaled; the up/dir vectors keep their 2 m / 1 m: the triangle only carries orientation)
#   - Memory damper_X_Y_axis: exactly 1.000 m (model.cfg translation offsets are in axis lengths = metres)
#   - Memory dial_*_axis: 0.01 m (needle axes; rhd_check checks the length)
# Door get-in points were placed with pre-divided offsets (DOOR_* above) so they come out absolute too.
def scale_model(path):
    lods_ = mlod.parse(path)
    for L in lods_:
        old = [tuple(p[:3]) for p in L.pts]
        for p in L.pts:
            p[0] *= SCALE; p[1] *= SCALE; p[2] *= SCALE
        for t in L.tags:
            if t[1].startswith('proxy:'):
                for fi in range(len(L.faces)):
                    if t[2][len(L.pts) + fi]:
                        vs = [v[0] for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
                        for q in vs[1:]:
                            for c in range(3):
                                L.pts[q][c] = L.pts[vs[0]][c] + (old[q][c] - old[vs[0]][c])
            elif abs(L.res - 1e15) < 1e9 and _re.match(r'^(damper_\d_\d|dial_\w+)_axis$', t[1]):
                a, b = [i for i in range(len(L.pts)) if t[2][i]]
                for c in range(3):
                    L.pts[b][c] = L.pts[a][c] + (old[b][c] - old[a][c])
    mlod.write(lods_, path)


if not NO_SCALE:
    for _fn in ['forester_rhd.p3d' if RHD else 'forester.p3d'] + ['forester_%s.p3d' % k for k in SLOT] + \
            ['forester_wheel.p3d', 'forester_wheel_destroyed.p3d', 'forester_wheel_black.p3d']:
        scale_model(os.path.join(OUT, _fn))
    log.append('REAL SIZE: all models scaled by %.6f (tyre %.4f -> %.4f m, wheelbase %.3f -> %.4f m, wheel centre y %.4f m)'
               % (SCALE, WHEEL_R, WHEEL_R * SCALE, WHEEL_Z_R - WHEEL_Z_F, (WHEEL_Z_R - WHEEL_Z_F) * SCALE, WHEEL_R * SCALE))

open(os.path.join(OUT, 'build_assets_rhd.log' if RHD else 'build_assets.log'), 'w').write('\n'.join(log) + '\nDY=%.4f DZ=%.4f\n' % (DY, DZ))
print('\n'.join(log))
print('DY', DY, 'DZ', DZ)
