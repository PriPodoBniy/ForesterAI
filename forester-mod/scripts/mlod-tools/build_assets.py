"""Builds all SUG_Forester models (MLOD) from the user's source p3d + FBX dump.

Run with Blender's python:  python build_assets.py <fbx_data.json> <out_dir>
 - input  : D:\\ForesterAI\\forester-source\\ForesterNoWhellBackUp.p3d  (never modified)
 - output : forester.p3d, forester_door_{1_1,2_1,1_2,2_2}.p3d, forester_hood.p3d, forester_trunk.p3d,
            forester_wheel.p3d, forester_wheel_destroyed.p3d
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
WHEEL_R = 0.589            # radius of the supplied wheel FBX (1.178 m dia)
WHEEL_W = 0.404
WHEEL_MASS = 20.0          # kg in the wheel item's Geometry LOD (both reference mods use 20)
WHEEL_CY = -1.103          # wheel centre height in model space (before lift)
WHEEL_X = 1.228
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
            continue    # no usable set (e.g. trunk-glass faces: only set 1 is valid there) -> keep set 0 as it was
        sets[0][off[fi]:off[fi] + 8 * f['nv']] = sets[src][off[fi]:off[fi] + 8 * f['nv']]
        for k in range(f['nv']):
            u, v = struct.unpack_from('<ff', sets[0], off[fi] + 8 * k)
            f['verts'][k][2] = u; f['verts'][k][3] = v
        n += 1
    return n


for _L in (R0, R1):
    log.append('uv set0 fixed on %d faces (LOD res %s)' % (fix_uv_set0(_L, face_mat), _L.res))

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
zones['light_left'] = pick(lambda x, y, z: z < -0.95 and abs(x - 1.112) < 0.3 and abs(y + 0.407) < 0.2)
zones['light_right'] = pick(lambda x, y, z: z < -0.95 and abs(x + 1.078) < 0.3 and abs(y + 0.407) < 0.2)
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
    bone = SLOT[key][1]
    allf = list(range(len(sub.faces)))
    win = [i for i in allf if sub.faces[i]['mat'].endswith('forester_glass.rvmat')]
    paint = [i for i in allf if i not in set(win)]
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
WHEELS = {'wheel_1_1': (WHEEL_X, WHEEL_CY, WHEEL_Z_F), 'wheel_2_1': (-WHEEL_X, WHEEL_CY, WHEEL_Z_F),
          'wheel_1_2': (WHEEL_X, WHEEL_CY, WHEEL_Z_R), 'wheel_2_2': (-WHEEL_X, WHEEL_CY, WHEEL_Z_R)}
NIVA_WHEELS = os.environ.get('NIVA_WHEELS') == '1'
SLOT_WHEEL = {k: ('NivaWheel_' if NIVA_WHEELS else 'SUGForester_Wheel_') + k[-3:] for k in ('wheel_1_1', 'wheel_2_1', 'wheel_1_2', 'wheel_2_2')}
WHEEL_PROXY = '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivawheel' if NIVA_WHEELS else '\\SUG_Forester\\vehicles\\forester_wheel'

# -------------------------------------------------------------------- 7. memory LOD
MEM.pts = []; MEM.normals = []; MEM.faces = []
MEM.tags = [t for t in MEM.tags if not mlod.is_selection(t[1]) and t[1] not in ('#Mass#', '#Selected#')]


def mp(name, *pts):
    mlod.new_selection(MEM, name, points=[mlod.add_point(MEM, *p) for p in pts])


mp('pos_driver', drv);                  mp('pos_driver_dir', (drv[0], drv[1], drv[2] - 0.242))
mp('pos_codriver', codriver_pos);       mp('pos_codriver_dir', (codriver_pos[0], codriver_pos[1], codriver_pos[2] - 0.244))
mp('pos_cargo1', cargo1_pos);           mp('pos_cargo1_dir', (cargo1_pos[0], cargo1_pos[1], cargo1_pos[2] - 0.244))
mp('pos_cargo2', cargo2_pos);           mp('pos_cargo2_dir', (cargo2_pos[0], cargo2_pos[1], cargo2_pos[2] - 0.244))
mp('carcargoaccess', (-0.001, 0.0, 5.432))
mp('pos_fuel', (-1.416, -0.073, 5.051))
mp('refill', (-1.416, -0.073, 5.051))   # vanilla Transport fuel filler point = same position as pos_fuel (model workstream, 2nd pass)
mp('ptcexhaust_start', (0.713, -1.195, 6.199)); mp('ptcexhaust_end', (0.713, -1.175, 6.346))
mp('light_left', (1.112, -0.407, -1.165));  mp('light_left_dir', (1.112, -0.407, -1.665))
mp('light_right', (-1.078, -0.407, -1.165)); mp('light_right_dir', (-1.078, -0.407, -1.665))
mp('light_reverse', (0.0, -0.2, 6.3))
mp('pos_carhorn', (0.0, -0.45, -1.0))
mp('ptcenginepos', (0.0, -0.40, -0.1)); mp('ptccoolantpos', (0.0, -0.30, -0.4))
mp('ptcdustpos', (0.0, WHEEL_CY - WHEEL_R, 2.4))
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


def add_all_proxies(L):
    for k, pos in WHEELS.items():
        rot = pos[0] > 0
        add_proxy(L, WHEEL_PROXY, {'wheel_1_1': 1, 'wheel_2_1': 2, 'wheel_1_2': 3, 'wheel_2_2': 4}[k], pos,
                  dr=(0, 0, -1) if rot else (0, 0, 1), sels=[k, SLOT_WHEEL[k], SLOT_WHEEL[k].lower()])
    for key, (slot, bone, src) in SLOT.items():
        add_proxy(L, '\\SUG_Forester\\vehicles\\forester_%s' % key, 1, item_centers[key],
                  sels=[bone, slot, slot.lower()])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivaengine', 1, (0.0, -0.45, -0.20), dr=(0, 0, -1), sels=['engine'])
    add_proxy(L, '\\dz\\vehicles\\parts\\battery_car', 1, (-0.75, -0.30, 0.40), up=(0, 0.999, -0.035), dr=(1, 0, 0), sels=['battery'])
    add_proxy(L, '\\dz\\vehicles\\parts\\radiator_car', 1, (0.0, -0.55, -0.95), dr=(0, 0, -1), sels=['radiator'])
    add_proxy(L, '\\dz\\vehicles\\parts\\sparkplug', 1, (0.25, -0.20, -0.20), sels=['sparkplug'])
    add_proxy(L, '\\dz\\vehicles\\parts\\replacement_headlight', 1, (1.112, -0.407, -1.165), up=(0, 0, -1), dr=(0, 1, 0), sels=['Reflector_1_1'])
    add_proxy(L, '\\dz\\vehicles\\parts\\replacement_headlight', 2, (-1.078, -0.407, -1.165), up=(0, 0, -1), dr=(0, 1, 0), sels=['Reflector_2_1'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_driver', 1, drv, sels=['crewdriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 1, codriver_pos, sels=['crewcodriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 2, cargo1_pos, sels=['crewcargo1'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 3, cargo2_pos, sels=['crewcargo2'])

for L in (R0, R1):
    add_all_proxies(L)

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
log.append('geometry components: %d, mass kept 1350 (was %.0f)' % (ncomp, old_mass_total))
VG = copy.deepcopy(GEO); VG.res = 6e15
FG = copy.deepcopy(GEO); FG.res = 7e15
for _L in (VG, FG):   # mass belongs to the Geometry LOD only (a second #Mass# makes binarize drop it)
    _L.tags = [t for t in _L.tags if t[1] != '#Mass#']
# view / fire geometry contain the attachment / seat proxies (the engine looks them up by selection name there)
def add_geom_proxies(L):
    for k, pos in WHEELS.items():
        add_proxy(L, WHEEL_PROXY, {'wheel_1_1': 1, 'wheel_2_1': 2, 'wheel_1_2': 3, 'wheel_2_2': 4}[k], pos,
                  dr=(0, 0, -1) if pos[0] > 0 else (0, 0, 1), sels=[k, SLOT_WHEEL[k]])
    for key, (slot, bone, src) in SLOT.items():
        add_proxy(L, '\\SUG_Forester\\vehicles\\forester_%s' % key, 1, item_centers[key], sels=[bone, slot])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_driver', 1, drv, sels=['crewDriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 1, codriver_pos, sels=['crewCoDriver'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 2, cargo1_pos, sels=['crewCargo1'])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo', 3, cargo2_pos, sels=['crewCargo2'])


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
    rad = math.sqrt(sol[2] + cu * cu + cv * cv)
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


for _L in (lods[0], lods[1]):
    apply_gauge_uvs(_L)

mlod.write(lods, os.path.join(OUT, 'forester.p3d'))

# item models: translate item centres into the lifted frame is NOT needed (items are local);
# but the proxy positions inside forester.p3d were translated together with everything else. Good.

# -------------------------------------------------------------------- 11. wheel items
tris = fbx['__wheel__']
cx, cy, cz = WHEEL_X, WHEEL_CY, 4.6125


def build_wheel(name, squash=1.0):
    L = mlod.new_lod(1.0)
    idx = {}
    for tri in tris:
        pidx = []
        nverts = []
        for (x, y, z, nx, ny, nz, u, v) in tri:
            lx, ly, lz = x - cx, y - cy, z - cz
            lx, lz, nx, nz = -lx, -lz, -nx, -nz          # outer face towards -X (vanilla convention)
            if squash != 1.0 and ly < 0:
                ly *= squash
            key = (round(lx, 4), round(ly, 4), round(lz, 4))
            if key not in idx:
                idx[key] = mlod.add_point(L, lx, ly, lz)
            pidx.append((idx[key], (nx, ny, nz), u, 1.0 - v))
        r = sum(math.hypot(L.pts[p[0]][1], L.pts[p[0]][2]) for p in pidx) / 3.0
        tex, mat = (P + 'forester_rim_co.paa', P + 'forester_rim.rvmat') if r < WHEEL_R * 0.70 else (P + 'forester_tyre_co.paa', P + 'forester_tyre.rvmat')
        fi = mlod.add_face(L, [p[0] for p in pidx], 0, tex, mat, pidx[0][1])
        for k, p in enumerate(pidx):
            L.faces[fi]['verts'][k][1] = len(L.normals) if False else L.faces[fi]['verts'][k][1]
            L.faces[fi]['verts'][k][2] = p[2]; L.faces[fi]['verts'][k][3] = p[3]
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

open(os.path.join(OUT, 'build_assets.log'), 'w').write('\n'.join(log) + '\nDY=%.4f DZ=%.4f\n' % (DY, DZ))
print('\n'.join(log))
print('DY', DY, 'DZ', DZ)
