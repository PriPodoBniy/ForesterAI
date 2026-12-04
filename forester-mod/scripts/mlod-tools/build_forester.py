import sys, struct, math
sys.path.insert(0, __file__.rsplit('\\', 1)[0])
import mlod

SRC = r'D:\ForesterAI\forester-source\ForesterNoWhellBackUp.p3d'
OUT = sys.argv[1]

DY, DZ = 1.39, -2.401     # lift wheels' bottom to ground (y=0) and centre the axle midpoint at z=0

lods = mlod.parse(SRC)
RES = [lods[0], lods[1]]
GEO, MEM, VGEO, FGEO = lods[2], lods[3], lods[4], lods[5]
log = []

# ---------------------------------------------------------------- 1. selection renames (all LODs)
RENAMES = {'doorFL': 'doors_driver', 'doorFR': 'doors_codriver', 'hood': 'doors_hood',
           'trunk': 'doors_trunk', 'bode': 'body'}
for L in lods:
    for a, b in RENAMES.items():
        mlod.rename_selection(L, a, b)

# ---------------------------------------------------------------- 2. shell analysis in res LOD (original coords)
R1 = lods[1]
assert len(lods[0].faces) == len(R1.faces) and len(lods[0].pts) == len(R1.pts)


def centroid(L, f):
    vs = [L.pts[v[0]] for v in f['verts'][:f['nv']]]
    return (sum(p[0] for p in vs) / len(vs), sum(p[1] for p in vs) / len(vs), sum(p[2] for p in vs) / len(vs))


# connected components of faces (merge coincident points)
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
from collections import Counter
main_comp = Counter(comp_of).most_common(1)[0][0]
in_main = [c == main_comp for c in comp_of]

moving = set()
for n in ('doors_driver', 'doors_codriver', 'doors_hood', 'doors_trunk', 'doorRL', 'doorRR'):
    moving.update(mlod.sel_faces(R1, n))
cent = [centroid(R1, f) for f in R1.faces]


def pick(pred, main_only=True, allow_moving=False):
    out = []
    for i, (x, y, z) in enumerate(cent):
        if main_only and not in_main[i]:
            continue
        if not allow_moving and i in moving:
            continue
        if pred(x, y, z):
            out.append(i)
    return out


WHEEL_Z_F, WHEEL_Z_R = 0.112, 4.690
zones = {}
zones['dmgZone_roof'] = pick(lambda x, y, z: y > 0.45)
zones['dmgZone_front'] = pick(lambda x, y, z: z < -0.75 and y < 0.0 and not (abs(abs(x) - 1.1) < 0.3 and abs(y + 0.407) < 0.2))
zones['dmgZone_back'] = pick(lambda x, y, z: z > 5.7 and y < -0.6)
zones['dmgZone_chassis'] = pick(lambda x, y, z: y < -1.0)
zones['dmgZone_fender_1_1'] = pick(lambda x, y, z: x > 1.0 and abs(z - WHEEL_Z_F) < 0.8 and -0.95 < y < 0.0 and z < 0.9)
zones['dmgZone_fender_2_1'] = pick(lambda x, y, z: x < -1.0 and abs(z - WHEEL_Z_F) < 0.8 and -0.95 < y < 0.0 and z < 0.9)
zones['dmgZone_fender_1_2'] = pick(lambda x, y, z: x > 1.0 and abs(z - WHEEL_Z_R) < 0.8 and -0.95 < y < 0.0 and z > 4.45)
zones['dmgZone_fender_2_2'] = pick(lambda x, y, z: x < -1.0 and abs(z - WHEEL_Z_R) < 0.8 and -0.95 < y < 0.0 and z > 4.45)
# lights: headlights near mem points light_l / light_r, tail lamps = the two small rear-corner islands
zones['light_left'] = pick(lambda x, y, z: z < -0.95 and abs(x - 1.112) < 0.3 and abs(y + 0.407) < 0.2)
zones['light_right'] = pick(lambda x, y, z: z < -0.95 and abs(x + 1.078) < 0.3 and abs(y + 0.407) < 0.2)

# rear lamp islands: small components with bbox inside x 1.07..1.44, y -0.61..-0.03, z 5.72..6.10 (mirrored)
comp_faces = {}
for i, c in enumerate(comp_of):
    comp_faces.setdefault(c, []).append(i)
lampL, lampR = [], []
for c, fl in comp_faces.items():
    if c == main_comp:
        continue
    xs = [R1.pts[v[0]][0] for i in fl for v in R1.faces[i]['verts'][:R1.faces[i]['nv']]]
    ys = [R1.pts[v[0]][1] for i in fl for v in R1.faces[i]['verts'][:R1.faces[i]['nv']]]
    zs = [R1.pts[v[0]][2] for i in fl for v in R1.faces[i]['verts'][:R1.faces[i]['nv']]]
    if min(zs) > 5.6 and max(zs) < 6.2 and min(ys) > -0.7 and max(ys) < 0.0 and len(fl) < 400:
        if min(xs) > 1.0:
            lampL += fl
        elif max(xs) < -1.0:
            lampR += fl
# split each rear lamp cluster by height: top third = brake, middle = tail, bottom = reverse
def split3(fl):
    if not fl:
        return [], [], []
    ys = sorted(cent[i][1] for i in fl)
    lo, hi = ys[len(ys) // 3], ys[2 * len(ys) // 3]
    return ([i for i in fl if cent[i][1] >= hi], [i for i in fl if lo <= cent[i][1] < hi], [i for i in fl if cent[i][1] < lo])
bL, tL, rL = split3(lampL)
bR, tR, rR = split3(lampR)
zones['light_brake_1_2'] = bL; zones['light_1_2'] = tL; zones['light_reverse_1_2'] = rL
zones['light_brake_2_2'] = bR; zones['light_2_2'] = tR; zones['light_reverse_2_2'] = rR
# dashboard instrument plate: flat thin island in front of the driver
dash = []
for c, fl in comp_faces.items():
    if c == main_comp:
        continue
    pts_ = [R1.pts[v[0]] for i in fl for v in R1.faces[i]['verts'][:R1.faces[i]['nv']]]
    xs = [p[0] for p in pts_]; ys = [p[1] for p in pts_]; zs = [p[2] for p in pts_]
    if 0.4 < min(xs) and max(xs) < 1.1 and 1.25 < min(zs) and max(zs) < 1.4 and (max(zs) - min(zs)) < 0.08 and len(fl) > 1000:
        dash += fl
zones['light_dashboard'] = dash

for k, v in zones.items():
    log.append('zone %s: %d faces' % (k, len(v)))

# ---------------------------------------------------------------- 3. wheel / crew positions
def mem_point(name):
    p = mlod.sel_points(MEM, name)
    return [tuple(MEM.pts[i][:3]) for i in p]

wh = {}
wh['wheel_1_1'] = mem_point('pos wheel_1_1')[0]    # +x, front  (left front)
wh['wheel_2_1'] = mem_point('pos wheel_1_2')[0]    # -x, front  (right front)   (was mis-named)
wh['wheel_1_2'] = mem_point('pos wheel_2_1')[0]    # +x, rear   (left rear)     (was mis-named)
wh['wheel_2_2'] = mem_point('pos wheel_2_2')[0]    # -x, rear
for k, p in wh.items():
    log.append('%s axis at %.3f %.3f %.3f' % ((k,) + p))

drv = mem_point('pos driver')[0]
cod = sorted(mem_point('pos codriver'), key=lambda p: p[2])      # [codriver(front), rear x+ , rear x-] by z then x
codriver_pos = [p for p in mem_point('pos codriver') if p[2] < 3.0][0]
rear = sorted([p for p in mem_point('pos codriver') if p[2] > 3.0], key=lambda p: -p[0])
cargo1_pos, cargo2_pos = rear[0], rear[1]       # x+ (left rear), x- (right rear)
log.append('driver %s codriver %s cargo1 %s cargo2 %s' % (drv, codriver_pos, cargo1_pos, cargo2_pos))

PROXY_W = '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivawheel'
PROXY_CREW_D = '\\dz\\vehicles\\wheeled\\proxies\\crew_driver'
PROXY_CREW_C = '\\dz\\vehicles\\wheeled\\proxies\\crew_cargo'


def add_proxy(L, path, idx, pos, rot180, extra_sel):
    """OB layout: p0 = origin, p1 = origin + up*2, p2 = origin + dir*1 (as created by OB 2.3)."""
    x, y, z = pos
    sx = -1.0 if rot180 else 1.0
    p0 = mlod.add_point(L, x, y, z, 0x1000000)
    p1 = mlod.add_point(L, x, y + 2.0, z, 0x1000000)
    p2 = mlod.add_point(L, x, y, z + sx * 1.0, 0x1000000)
    f = mlod.add_face(L, [p0, p1, p2], 0, '', '')
    mlod.new_selection(L, 'proxy:%s.%03d' % (path, idx), faces=[f])
    for s in extra_sel:
        mlod.new_selection(L, s, faces=[f])
    return f


# ---------------------------------------------------------------- 4. memory LOD
def mp(name, *pts):
    mlod.new_selection(MEM, name, points=[mlod.add_point(MEM, *p) for p in pts])

# rebuild the memory LOD from scratch (old points were already read above)
MEM.pts = []; MEM.normals = []; MEM.faces = []
MEM.tags = [t for t in MEM.tags if not mlod.is_selection(t[1]) and t[1] not in ('#Mass#', '#Selected#')]
mp('pos_driver', drv)
mp('pos_driver_dir', (drv[0], drv[1], drv[2] - 0.242))
mp('pos_codriver', codriver_pos)
mp('pos_codriver_dir', (codriver_pos[0], codriver_pos[1], codriver_pos[2] - 0.244))
mp('pos_cargo1', cargo1_pos)
mp('pos_cargo1_dir', (cargo1_pos[0], cargo1_pos[1], cargo1_pos[2] - 0.244))
mp('pos_cargo2', cargo2_pos)
mp('pos_cargo2_dir', (cargo2_pos[0], cargo2_pos[1], cargo2_pos[2] - 0.244))
mp('carcargoaccess', (-0.001, 0.0, 5.432))
mp('pos_fuel', (-1.416, -0.073, 5.051))
mp('ptcexhaust_start', (0.713, -1.195, 6.199))
mp('ptcexhaust_end', (0.713, -1.175, 6.346))
mp('light_left', (1.112, -0.407, -1.165))
mp('light_left_dir', (1.112, -0.407, -1.665))
mp('light_right', (-1.078, -0.407, -1.165))
mp('light_right_dir', (-1.078, -0.407, -1.665))
mp('pos_carhorn', (0.0, -0.45, -1.0))
mp('ptcenginepos', (0.0, -0.40, -0.1))
mp('ptccoolantpos', (0.0, -0.30, -0.4))
mp('ptcdustpos', (0.0, -1.35, 2.4))
mp('drown_engine', (0.0, -0.9, 0.2))
for k, (x, y, z) in wh.items():
    mp(k + '_axis', (x + 0.25, y, z), (x - 0.25, y, z))        # rolling axis (along -X: positive angle = forward roll)
    if k.endswith('_1'):
        mp(k.replace('wheel', 'steer_hub') + '_axis', (x, y - 0.3, z), (x, y + 0.3, z))
    mp(k + '_damper_land', (x, y - 0.35, z))
    mp(k + '_removing', (x + (0.45 if x > 0 else -0.45), y, z))
# dmgZone memory points
mp('dmgZone_front', (0.0, -0.45, -1.3))
mp('dmgZone_back', (0.0, -0.30, 6.3))
mp('dmgZone_roof', (0.0, 0.95, 2.8))
mp('dmgZone_fender_1_1', (1.45, -0.45, WHEEL_Z_F))
mp('dmgZone_fender_2_1', (-1.40, -0.45, WHEEL_Z_F))
mp('dmgZone_fender_1_2', (1.45, -0.45, WHEEL_Z_R))
mp('dmgZone_fender_2_2', (-1.40, -0.45, WHEEL_Z_R))
mp('dmgZone_lights_1_1', (1.112, -0.407, -1.165))
mp('dmgZone_lights_2_1', (-1.078, -0.407, -1.165))
mp('dmgZone_windowFront', (0.0, 0.40, 1.30))
mp('dmgZone_windowLeft', (1.60, 0.35, 2.90))
mp('dmgZone_windowRight', (-1.60, 0.35, 2.90))
mp('dmgZone_engine', (0.0, -0.45, -0.1))

# door hinge axes from door selection bounding boxes (res LOD, original coords)
def bbox(L, selname):
    ps = [L.pts[i] for i in mlod.sel_points(L, selname)]
    return [min(p[k] for p in ps) for k in range(3)], [max(p[k] for p in ps) for k in range(3)]

lo, hi = bbox(R1, 'doors_driver')       # hinge at front (-Z) edge, outer side (+x), vertical
mp('axis_doors_driver', (hi[0] - 0.05, lo[1], lo[2] + 0.03), (hi[0] - 0.05, hi[1], lo[2] + 0.03))
lo, hi = bbox(R1, 'doors_codriver')
mp('axis_doors_codriver', (lo[0] + 0.05, lo[1], lo[2] + 0.03), (lo[0] + 0.05, hi[1], lo[2] + 0.03))
lo, hi = bbox(R1, 'doors_hood')         # hinge at rear edge (+z) of the hood, along X
mp('axis_doors_hood', (lo[0], hi[1], hi[2] - 0.05), (hi[0], hi[1], hi[2] - 0.05))
lo, hi = bbox(R1, 'doors_trunk')        # tailgate hinge: top edge, front side (-z), along X
mp('axis_doors_trunk', (lo[0], hi[1], lo[2] + 0.05), (hi[0], hi[1], lo[2] + 0.05))

# ---------------------------------------------------------------- 5. resolution LODs
for L in RES:
    for sel, faces in zones.items():
        mlod.new_selection(L, sel, faces=faces)
    for k, (x, y, z) in wh.items():
        add_proxy(L, PROXY_W, {'wheel_1_1': 5, 'wheel_2_1': 3, 'wheel_1_2': 1, 'wheel_2_2': 2}[k], (x, y, z), x > 0, [k])
    add_proxy(L, '\\dz\\vehicles\\wheeled\\offroadhatchback\\proxy\\nivaengine', 1, (0.0, -0.40, -0.10), True, ['engine'])
    add_proxy(L, PROXY_CREW_D, 1, drv, False, ['crewdriver'])
    add_proxy(L, PROXY_CREW_C, 1, codriver_pos, False, ['crewcodriver'])
    add_proxy(L, PROXY_CREW_C, 2, cargo1_pos, False, ['crewcargo1'])
    add_proxy(L, PROXY_CREW_C, 3, cargo2_pos, False, ['crewcargo2'])

# ---------------------------------------------------------------- 6. geometry / fire geometry / view geometry
def add_box(L, name_sel, x0, x1, y0, y1, z0, z1):
    p = [mlod.add_point(L, x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    # corner index = x*4 + y*2 + z
    def i(xi, yi, zi): return p[xi * 4 + yi * 2 + zi]
    quads = [([i(0, 0, 0), i(0, 1, 0), i(0, 1, 1), i(0, 0, 1)], (-1, 0, 0)),
             ([i(1, 0, 0), i(1, 0, 1), i(1, 1, 1), i(1, 1, 0)], (1, 0, 0)),
             ([i(0, 0, 0), i(0, 0, 1), i(1, 0, 1), i(1, 0, 0)], (0, -1, 0)),
             ([i(0, 1, 0), i(1, 1, 0), i(1, 1, 1), i(0, 1, 1)], (0, 1, 0)),
             ([i(0, 0, 0), i(1, 0, 0), i(1, 1, 0), i(0, 1, 0)], (0, 0, -1)),
             ([i(0, 0, 1), i(0, 1, 1), i(1, 1, 1), i(1, 0, 1)], (0, 0, 1))]
    fs = [mlod.add_face(L, q, 0, '', '', n) for q, n in quads]
    for s in name_sel:
        mlod.new_selection(L, s, points=p, faces=fs)
    return p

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
    ('dmgZone_windowLeft',    1.50, 1.62,  0.05,  0.70, 1.30, 4.60),
    ('dmgZone_windowRight',  -1.62, -1.50, 0.05,  0.70, 1.30, 4.60),
]
for L in (GEO,):
    for z in ZONE_BOXES:
        add_box(L, [z[0]], *z[1:])
# build chassis selection from the lower body component (points of 'body' with y in (-1.05,0.07) and z-range full)
body_pts = [i for i in mlod.sel_points(GEO, 'body') if i < 232]
# the two body components: lower (y -1.04..0.06) and cabin (y -0.06..0.80); split by connectivity on faces
gpar = list(range(len(GEO.pts)))
def gf(a):
    while gpar[a] != a:
        gpar[a] = gpar[gpar[a]]; a = gpar[a]
    return a
for fc in GEO.faces:
    vs = [v[0] for v in fc['verts'][:fc['nv']]]
    for v in vs[1:]:
        gpar[gf(v)] = gf(vs[0])
chassis_pts = [i for i in body_pts if min(GEO.pts[j][1] for j in range(len(GEO.pts)) if gf(j) == gf(i)) < -1.0]
chassis_faces = [k for k, fc in enumerate(GEO.faces) if fc['verts'][0][0] in set(chassis_pts)]
mlod.new_selection(GEO, 'dmgZone_chassis', points=chassis_pts, faces=chassis_faces)
log.append('chassis comp points: %d faces: %d' % (len(chassis_pts), len(chassis_faces)))

# Component01.. selections (one per connected island) in Geometry LOD
def name_components(L):
    par2 = list(range(len(L.pts)))
    def f2(a):
        while par2[a] != a:
            par2[a] = par2[par2[a]]; a = par2[a]
        return a
    for fc in L.faces:
        vs = [v[0] for v in fc['verts'][:fc['nv']]]
        for v in vs[1:]:
            par2[f2(v)] = f2(vs[0])
    groups = {}
    for i in range(len(L.pts)):
        groups.setdefault(f2(i), []).append(i)
    n = 0
    for root, pts in sorted(groups.items(), key=lambda kv: min(kv[1])):
        fcs = [k for k, fc in enumerate(L.faces) if f2(fc['verts'][0][0]) == root]
        if not fcs:
            continue
        n += 1
        mlod.new_selection(L, 'Component%02d' % n, points=pts, faces=fcs)
    return n

ncomp = name_components(GEO)
log.append('geometry components: %d' % ncomp)

# View geometry & fire geometry: replace the 28k non-convex mesh by the convex geometry (copy)
import copy
for idx in (4, 5):
    L = lods[idx]
    G = copy.deepcopy(GEO)
    G.res = L.res
    lods[idx] = G
VGEO, FGEO = lods[4], lods[5]

# properties
def add_prop(L, k, v):
    data = bytearray(128)
    data[0:len(k)] = k.encode(); data[64:64 + len(v)] = v.encode()
    L.tags.insert(len(L.tags) - 1, [1, '#Property#', data])

for L in (GEO, FGEO, VGEO):
    add_prop(L, 'autocenter', '0')

# ---------------------------------------------------------------- 7. global translation (ground = y 0, axle midpoint z 0)
for L in lods:
    for p in L.pts:
        p[1] += DY
        p[2] += DZ

mlod.write(lods, OUT)
open(OUT + '.log', 'w').write('\n'.join(log))
print('\n'.join(log))
