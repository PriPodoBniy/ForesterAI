"""Static checks for the right-hand-drive PBO SUG_Forester_RHD (ships inside @SUG_Forester) (no game, no DayZ Tools needed).

Usage:  python rhd_check.py [path\\to\\PBO\\SUG_Forester] [path\\to\\PBO\\SUG_Forester_RHD]
Exit code 0 = no errors (warnings allowed), 1 = errors.

Compares vehicles\\forester.p3d (main mod, LHD) with vehicles\\forester_rhd.p3d (built by build_assets.py --rhd) and checks
the add-on sources. Prints the numbers quoted in docs/reports/rhd.md:
  files     : $PBOPREFIX$, config.cpp (requiredAddons, model path, string keys, script module), script class,
              model.cfg = forester's model.cfg with the class renamed (same template), textures/rvmats the p3d uses
  LODs      : same resolutions, same counts, same selection names (Memory: + seat_con_*)
  visual    : every face is unchanged, mirrored (x -> 2c-x, order reversed, normal mirrored), translated (needles) or a
              crew proxy; no point is shared between a moved and an unmoved face; winding vs stored normal consistent;
              #UVSet# set 0 == face records; mirrored driver seat vs original passenger seat; steering wheel / cluster x;
              dial UV cells, bboxes and u~x / v~y correlations
  needles   : dial_* selections (faces, orange procedural texture), dial_*_axis memory points (centre of the dial of the needle's
              role, 1 cm toward the driver), needle offset from its dial equal in LHD and RHD
  positions : memory points, crew proxies, seat boxes
"""
import math, os, re, sys, csv

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'mlod-tools'))
import mlod  # noqa: E402

MAIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'PBO', 'SUG_Forester')
RHDP = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'PBO', 'SUG_Forester_RHD')
INT_TEX = 'SUG_Forester\\data\\forester_interior_co.paa'
GAUGE_TEX = 'SUG_Forester\\data\\forester_gauges_co.paa'
E = 1e-5
errors, warnings = [], []
err, warn = errors.append, warnings.append


def rd(base, p, enc='utf-8'):
    return open(os.path.join(base, p), encoding=enc, errors='replace').read()


# ---- add-on files ---------------------------------------------------------------------------------
pref = rd(RHDP, '$PBOPREFIX$').strip()
if pref != 'SUG_Forester_RHD':
    err('$PBOPREFIX$ is %r' % pref)
cfg = rd(RHDP, 'config.cpp')
if cfg.count('{') != cfg.count('}'):
    err('config.cpp braces unbalanced')
m = re.search(r'requiredAddons\[\]\s*=\s*\{([^}]*)\}', cfg)
req = re.findall(r'"([^"]+)"', m.group(1)) if m else []
for a in ('SUG_Forester', 'SUG_Forester_Sounds'):
    if a not in req:
        err('requiredAddons lacks %s' % a)
for mp_ in re.findall(r'model="\\?([^"]+)"', cfg):
    rel = mp_.replace('\\', '/').split('/', 1)
    if rel[0] != 'SUG_Forester_RHD' or not os.path.isfile(os.path.join(RHDP, rel[1])):
        err('config model %s not in this PBO' % mp_)
for f in re.findall(r'files\[\]\s*=\s*\{"([^"]+)"\}', cfg):
    rel = f.replace('\\', '/').split('/', 1)
    if rel[0] != 'SUG_Forester_RHD' or not os.path.isdir(os.path.join(RHDP, rel[1])):
        err('script module path %s missing' % f)
keys = set()
with open(os.path.join(RHDP, 'stringtable.csv'), encoding='utf-8-sig') as fh:
    for row in csv.reader(fh):
        if row:
            keys.add(row[0])
for k in sorted(set(re.findall(r'[#$](STR_\w+)', cfg))):
    if k not in keys:
        err('stringtable: %s missing' % k)
scr = rd(RHDP, 'scripts/4_World/SUG_Forester_RHD.c')
if not re.search(r'class\s+SUG_Forester_RHD\s+extends\s+SUG_Forester\b', scr):
    err('script: class SUG_Forester_RHD extends SUG_Forester not found')
mc_main = rd(MAIN, 'model.cfg').replace('\r\n', '\n')
mc_rhd = rd(RHDP, 'model.cfg').replace('\r\n', '\n')
mb = mc_main.split('class CfgSkeletons', 1)[1]
mb = mb[:mb.index('\tclass forester_door_1_1: Default')].replace('\tclass forester: Default\n', '\tclass forester_rhd: Default\n') + '};\n'
mc_same = mc_rhd.split('class CfgSkeletons', 1)[1] == mb
if not mc_same:
    err('model.cfg: differs from forester model.cfg (re-run build_config.py --rhd)')
print('files     : prefix %s, requiredAddons %s, model.cfg == forester template (class forester_rhd): %s' % (pref, req, mc_same))

# ---- models ---------------------------------------------------------------------------------------
A = mlod.parse(os.path.join(MAIN, 'vehicles', 'forester.p3d'))
B = mlod.parse(os.path.join(RHDP, 'vehicles', 'forester_rhd.p3d'))
if [L.res for L in A] != [L.res for L in B]:
    err('LOD resolutions differ')
print('LODs      : %s' % ', '.join('%g' % L.res for L in B))
for i, (a, b) in enumerate(zip(A, B)):
    sa = {t[1] for t in a.tags}; sb = {t[1] for t in b.tags}
    extra = sb - sa
    if sa - sb or (extra and not all(x.startswith('seat_con_') for x in extra)):
        err('LOD %d selections differ: -%s +%s' % (i, sorted(sa - sb), sorted(extra)))
    cnt = (len(a.pts), len(a.normals), len(a.faces)) == (len(b.pts), len(b.normals), len(b.faces))
    print('  LOD %d res %-8g pts %6d/%6d normals %6d/%6d faces %6d/%6d%s' % (
        i, b.res, len(a.pts), len(b.pts), len(a.normals), len(b.normals), len(a.faces), len(b.faces),
        '' if not extra else '  + ' + ' '.join(sorted(extra))))
    if not cnt and not extra:
        err('LOD %d counts differ' % i)
    for t in b.tags:
        if mlod.is_selection(t[1]) or t[1] in ('#Selected#', '#Lock#'):
            if len(t[2]) != len(b.pts) + len(b.faces):
                err('LOD %d tag %s has %d bytes, expected %d' % (i, t[1], len(t[2]), len(b.pts) + len(b.faces)))
RC = None
mem = [k for k, L in enumerate(B) if abs(L.res - 1e15) < 1e9][0]
# Model scale relative to the source units the boxes below were measured in (build_assets.py SCALE, scale workstream step 3):
# rear axle z / 2.26 (1.0 for a pre-scale build, 0.5586 at real size). Every hard-coded position / size below is multiplied by K.
K = round([A[mem].pts[i][2] for i in mlod.sel_points(A[mem], 'wheel_1_2_damper_land')][0] / 2.26, 6)
print('scale     : K = %.6f (rear axle z / 2.26)' % K)


def mpt(L, n):
    p = mlod.sel_points(L, n)
    return tuple(round(L.pts[p[0]][k], 4) for k in range(3)) if p else None


pa, pb = mpt(A[mem], 'pos_driver'), mpt(B[mem], 'pos_driver')
RC = round((pa[0] + pb[0]) / 2.0, 4)       # mirror plane recovered from the driver point (build: paint bbox centre)
if K != 1.0:   # scaled model: the plane is -0.0127 * K, not a 4-decimal number; recover it exactly from the crew_driver proxy
    _cd = 'proxy:\\dz\\vehicles\\wheeled\\proxies\\crew_driver.001'   # origin, which the build mirrors across the plane
    RC = sum(L.pts[L.faces[mlod.sel_faces(L, _cd)[0]]['verts'][0][0]][0] for L in (A[0], B[0])) / 2.0


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def gnorm(L, f):
    p = [L.pts[v[0]] for v in f['verts'][:3]]
    return cross([p[1][k] - p[0][k] for k in range(3)], [p[2][k] - p[0][k] for k in range(3)])


def cen(L, f):
    ps = [L.pts[v[0]] for v in f['verts'][:f['nv']]]
    return [sum(p[k] for p in ps) / len(ps) for k in range(3)]


def uvset0(L):
    for t in L.tags:
        if t[1] == '#UVSet#' and int.from_bytes(t[2][:4], 'little') == 0:
            return t[2]


import struct  # noqa: E402
for li in (0, 1):
    a, b = A[li], B[li]
    kinds = {}
    moved = set()
    for fi, (fa, fb) in enumerate(zip(a.faces, b.faces)):
        nv = fa['nv']
        va = [a.pts[v[0]][:3] for v in fa['verts'][:nv]]; vb = [b.pts[v[0]][:3] for v in fb['verts'][:nv]]
        na = [a.normals[v[1]] for v in fa['verts'][:nv]]; nb = [b.normals[v[1]] for v in fb['verts'][:nv]]
        uva = [tuple(v[2:4]) for v in fa['verts'][:nv]]; uvb = [tuple(v[2:4]) for v in fb['verts'][:nv]]
        same = lambda p, q: all(abs(p[k] - q[k]) < E for k in range(3))   # noqa: E731
        if all(same(p, q) for p, q in zip(va, vb)) and all(same(p, q) for p, q in zip(na, nb)):
            k = 'unchanged' if uva == uvb else 'unchanged pos, new UV'
        elif all(same((2 * RC - p[0], p[1], p[2]), q) for p, q in zip(reversed(va), vb)) and \
                all(same((-p[0], p[1], p[2]), q) for p, q in zip(reversed(na), nb)):
            k = 'mirrored' if (list(reversed(uva)) == uvb or fb['tex'] == GAUGE_TEX) else 'mirrored, UV mismatch'
            moved.add(fi)
        else:
            dx = vb[0][0] - va[0][0]
            if all(abs(q[0] - p[0] - dx) < E and abs(q[1] - p[1]) < E and abs(q[2] - p[2]) < E for p, q in zip(va, vb)) \
                    and all(same(p, q) for p, q in zip(na, nb)) and uva == uvb:
                k = 'translated %+.4f' % dx
                moved.add(fi)
            else:
                k = 'OTHER'
        if not fb['tex'] and k != 'unchanged':
            names = [t[1] for t in b.tags if mlod.is_selection(t[1]) and t[2][len(b.pts) + fi]]
            k = 'proxy moved ' + ' '.join(n for n in names if n.startswith('proxy:'))
        kinds[k] = kinds.get(k, 0) + 1
    print('visual LOD %d (res %g): %s' % (li, b.res, ', '.join('%s %d' % kv for kv in sorted(kinds.items()))))
    for k in kinds:
        if k.startswith('OTHER') or 'mismatch' in k:
            err('LOD %d: %d faces %s' % (li, kinds[k], k))
    # shared points between moved and unmoved faces
    um = set(); mv = set()
    for fi, f in enumerate(b.faces):
        (mv if fi in moved else um).update(v[0] for v in f['verts'][:f['nv']])
    print('  points shared by moved and unmoved faces: %d' % len(um & mv))
    if um & mv:
        err('LOD %d: %d points shared between moved and unmoved faces' % (li, len(um & mv)))
    # untouched faces keep their exact point positions (nothing was moved under them)
    # winding: geometric normal (p0,p1,p2) vs stored vertex normal
    for tag, L in (('LHD', a), ('RHD', b)):
        pos = sum(1 for f in L.faces if f['tex'] and sum(x * y for x, y in zip(gnorm(L, f), L.normals[f['verts'][0][1]])) > 0)
        neg = sum(1 for f in L.faces if f['tex'] and sum(x * y for x, y in zip(gnorm(L, f), L.normals[f['verts'][0][1]])) < 0)
        print('  %s winding: dot(cross(p1-p0,p2-p0), normal) >0: %d  <0: %d' % (tag, pos, neg))
        if neg:
            err('LOD %d %s: %d faces with inverted winding' % (li, tag, neg))
    # UV set 0 tag == face records
    t0 = uvset0(b); o = 4; bad = 0
    for f in b.faces:
        for q in range(f['nv']):
            u, v = struct.unpack_from('<ff', t0, o); o += 8
            bad += (u, v) != (struct.unpack('<f', struct.pack('<f', f['verts'][q][2]))[0], struct.unpack('<f', struct.pack('<f', f['verts'][q][3]))[0])
    print('  #UVSet# 0 vs face records: %d mismatches' % bad)
    if bad:
        err('LOD %d: UV set 0 differs from the face records on %d vertices' % (li, bad))

# ---- seat, steering wheel, cluster (LOD res 2) --------------------------------------------------------
a, b = A[1], B[1]


def faces_in(L, x0, x1, y0, y1, z0, z1, tex=INT_TEX):
    out = []
    for fi, f in enumerate(L.faces):
        if f['tex'] != tex:
            continue
        c = cen(L, f)
        if x0 < c[0] < x1 and y0 < c[1] < y1 and z0 < c[2] < z1:
            out.append(fi)
    return out


drv_seat = faces_in(a, 0.30 * K, 1.15 * K, 0.6 * K, 1.9 * K, 0.03 * K, 0.51 * K)
cod_seat = faces_in(a, -1.15 * K, -0.30 * K, 0.6 * K, 1.9 * K, 0.03 * K, 0.51 * K)
grid = {}
for fi in cod_seat:
    c = cen(a, a.faces[fi]); grid.setdefault(tuple(int(x * 20) for x in c), []).append(fi)
angs, sang, md = [], [], 0.0
for fi in drv_seat:
    c = cen(b, b.faces[fi]); c2 = [c[0] - 2 * RC, c[1], c[2]]
    g = tuple(int(x * 20) for x in c2)
    best, bd = None, 9.0
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for fj in grid.get((g[0] + dx, g[1] + dy, g[2] + dz), ()):
                    d = math.dist(c2, cen(a, a.faces[fj]))
                    if d < bd:
                        bd, best = d, fj
    if best is None:
        continue
    md = max(md, bd)
    na_, nb_ = gnorm(a, a.faces[best]), gnorm(b, b.faces[fi])
    la, lb = math.sqrt(sum(x * x for x in na_)), math.sqrt(sum(x * x for x in nb_))
    if la > 1e-12 and lb > 1e-12:
        angs.append(math.degrees(math.acos(max(-1, min(1, sum(x * y for x, y in zip(na_, nb_)) / la / lb)))))
    # stored (smoothed, per-vertex) normals averaged over the face: the matched face may start at another corner
    sa_ = [sum(a.normals[v[1]][k] for v in a.faces[best]['verts'][:3]) for k in range(3)]
    sb_ = [sum(b.normals[v[1]][k] for v in b.faces[fi]['verts'][:3]) for k in range(3)]
    sang.append(math.degrees(math.acos(max(-1, min(1, sum(x * y for x, y in zip(sa_, sb_)) / (math.sqrt(sum(x * x for x in sa_)) * math.sqrt(sum(x * x for x in sb_)) or 1))))))
angs.sort(); sang.sort()
print('seat      : RHD driver seat (%d faces, was LHD driver seat) vs LHD passenger seat (%d faces) shifted by 2c=%.4f:'
      % (len(drv_seat), len(cod_seat), 2 * RC))
close = sum(1 for d in angs if d < 1.0)
print('            nearest-centroid match: %d faces (max centroid distance %.4f m); angle between geometric normals: median '
      '%.2f, 95%% %.2f deg, %d of %d under 1 deg; stored normals (face average): median %.2f, 95%% %.2f deg'
      % (len(angs), md, angs[len(angs) // 2], angs[int(len(angs) * 0.95)], close, len(angs),
         sang[len(sang) // 2], sang[int(len(sang) * 0.95)]))
if angs[len(angs) // 2] > 1.0:
    err('mirrored seat normals do not match the original passenger seat')
wheel = faces_in(a, 0.34 * K, 1.13 * K, 1.25 * K, 1.98 * K, -0.91 * K, -0.52 * K)
xa = sum(cen(a, a.faces[fi])[0] for fi in wheel) / len(wheel); xb = sum(cen(b, b.faces[fi])[0] for fi in wheel) / len(wheel)
print('wheel     : steering wheel area (%d faces) centroid x LHD %.4f -> RHD %.4f' % (len(wheel), xa, xb))
for tag, L in (('LHD', a), ('RHD', b)):
    xs = [L.pts[p][0] for p in mlod.sel_points(L, 'light_dashboard')]
    print('cluster   : %s light_dashboard x %.4f..%.4f (%d faces)' % (tag, min(xs), max(xs), len(mlod.sel_faces(L, 'light_dashboard'))))


def gauges(L):
    fl = [fi for fi, f in enumerate(L.faces) if f['tex'] == GAUGE_TEX]
    par = {}

    def fnd(x):
        while par.setdefault(x, x) != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for fi in fl:
        vs = [v[0] for v in L.faces[fi]['verts'][:3]]
        for v in vs[1:]:
            par[fnd(v)] = fnd(vs[0])
    comps = {}
    for fi in fl:
        comps.setdefault(fnd(L.faces[fi]['verts'][0][0]), []).append(fi)
    out = []
    for c in comps.values():
        X, Y, U, V = [], [], [], []
        for fi in c:
            for v in L.faces[fi]['verts'][:3]:
                X.append(L.pts[v[0]][0]); Y.append(L.pts[v[0]][1]); U.append(v[2]); V.append(v[3])

        def corr(p, q):
            mp_, mq = sum(p) / len(p), sum(q) / len(q)
            sp = math.sqrt(sum((x - mp_) ** 2 for x in p)); sq = math.sqrt(sum((x - mq) ** 2 for x in q))
            return sum((x - mp_) * (y - mq) for x, y in zip(p, q)) / (sp * sq)
        cell = {(0, 0): 'tacho', (1, 0): 'speedo', (0, 1): 'temp', (1, 1): 'fuel'}[(int(min(U) * 2), int(min(V) * 2))]
        out.append(((min(X) + max(X)) / 2, max(X) - min(X), cell, len(c), (min(U), max(U), min(V), max(V)), corr(U, X), corr(V, Y)))
    return sorted(out, key=lambda r: -r[0])


for tag, L, dx in (('LHD', a, 0.7274 * K), ('RHD', b, -0.7528 * K)):
    print('dials %s (sorted by x, larger x = driver\'s left; driver at x=%+.3f):' % (tag, dx))
    for r in gauges(L):
        print('   x %+.4f %-6s %-6s %2d faces  u %.4f..%.4f v %.4f..%.4f  corr(u,x) %+.2f corr(v,y) %+.2f'
              % (r[0], 'big' if r[1] > 0.1 * K else 'small', r[2], r[3], r[4][0], r[4][1], r[4][2], r[4][3], r[5], r[6]))
g = gauges(b)
big = [r[2] for r in g if r[1] > 0.1 * K]; small = [r[2] for r in g if r[1] <= 0.1 * K]
if big != ['tacho', 'speedo'] or small != ['temp', 'fuel'] or any(r[5] > -0.99 or r[6] > -0.99 for r in g) \
        or any(r[0] > 0 for r in g):
    err('RHD dials: roles/cells/orientation wrong: %s' % [(round(r[0], 3), r[2]) for r in g])

# ---- needles: selections dial_*, memory axes dial_*_axis, colour ---------------------------------------------
# build_assets.py block 10c. Both models: every needle is its own selection (both visual LODs) with the expected face
# count and an orange procedural texture; the memory axis starts on the dial centre of ITS ROLE (RHD: the mirrored cluster
# swaps roles inside each size class, the needles are translated to the dial of their role) and points 1 cm toward the driver.
# The needle's offset from its dial centre (needle bbox centre x - dial centre x) must be the same in LHD and RHD: if an RHD
# needle sat on the wrong dial (e.g. on its own mirror image) this would be off by 0.1..0.5 m.
DIAL_SEL = (('tacho', 'dial_rpm', 112), ('speedo', 'dial_speed', 112), ('temp', 'dial_temp', 110), ('fuel', 'dial_fuel', 110))
dial_cx = {tag: {r[2]: r[0] for r in gauges(L)} for tag, L in (('LHD', a), ('RHD', b))}
needle_off = {}
for tag, MODEL in (('LHD', A), ('RHD', B)):
    for role, sel, nfaces in DIAL_SEL:
        for li in (0, 1):
            L = MODEL[li]
            fl = mlod.sel_faces(L, sel)
            if len(fl) != nfaces:
                err('%s LOD %d: selection %s has %d faces, expected %d' % (tag, li, sel, len(fl), nfaces))
            if any(not L.faces[fi]['tex'].startswith('#(argb') for fi in fl):
                err('%s LOD %d: needle %s has faces without the procedural colour texture' % (tag, li, sel))
        L = MODEL[1]
        xs = [L.pts[p][0] for p in mlod.sel_points(L, sel)]
        ax = [MODEL[mem].pts[p] for p in mlod.sel_points(MODEL[mem], sel + '_axis')]
        if len(ax) != 2:
            err('%s: %s_axis has %d points' % (tag, sel, len(ax)))
            continue
        d = [ax[1][k] - ax[0][k] for k in range(3)]
        ln = math.sqrt(sum(x * x for x in d))
        if abs(ln - 0.01) > 2e-5 or d[2] < 0.95 * ln or abs(d[0]) > 1e-3 * ln:
            err('%s: %s_axis is not 1 cm toward the driver (+Z side, in the dial normal): %s' % (tag, sel, [round(x, 5) for x in d]))
        if abs(ax[0][0] - dial_cx[tag][role]) > 5e-4:
            err('%s: %s_axis starts at x %.4f, the %s dial centre is x %.4f' % (tag, sel, ax[0][0], role, dial_cx[tag][role]))
        needle_off[(tag, role)] = (min(xs) + max(xs)) / 2.0 - dial_cx[tag][role]
        print('needle    : %s %-10s %3d faces, axis (%.4f, %.4f, %.4f) len %.4f dir (%.3f, %.3f, %.3f), needle bbox centre - dial centre x = %+.4f'
              % (tag, sel, nfaces, ax[0][0], ax[0][1], ax[0][2], ln, d[0] / ln, d[1] / ln, d[2] / ln, needle_off[(tag, role)]))
for role, sel, nfaces in DIAL_SEL:
    if abs(needle_off[('LHD', role)] - needle_off[('RHD', role)]) > 5e-4:
        err('needle %s sits differently on its dial in RHD (%+.4f vs LHD %+.4f)' % (sel, needle_off[('RHD', role)], needle_off[('LHD', role)]))

# ---- steering wheel: selection drivewheel + memory axis (build_assets.py block 10d, points audit 7.2) ---------------
# 940 faces in both visual LODs, axis = fitted circle centre + a second point toward the dashboard (-Z side); in RHD the wheel is
# mirrored with the cabin, so the axis start mirrors about the plane x = RC.
STEER_FACES = 940
dw_ax = {}
for tag, MODEL in (('LHD', A), ('RHD', B)):
    for li in (0, 1):
        n_ = len(mlod.sel_faces(MODEL[li], 'drivewheel'))
        if n_ != STEER_FACES:
            err('%s LOD %d: selection drivewheel has %d faces, expected %d' % (tag, li, n_, STEER_FACES))
    ax = [MODEL[mem].pts[q] for q in mlod.sel_points(MODEL[mem], 'drivewheel_axis')]
    if len(ax) != 2:
        err('%s: drivewheel_axis has %d points' % (tag, len(ax)))
        continue
    d = [ax[1][k] - ax[0][k] for k in range(3)]
    ln = math.sqrt(sum(x * x for x in d))
    if ln < 1e-3 or d[2] > -0.8 * ln or abs(d[0]) > 1e-3 * ln:
        err('%s: drivewheel_axis does not point toward the dashboard (-Z): %s' % (tag, [round(x, 5) for x in d]))
    dw_ax[tag] = ax[0]
    print('drivewheel: %s %d faces, axis start (%.4f, %.4f, %.4f) len %.4f' % (tag, STEER_FACES, ax[0][0], ax[0][1], ax[0][2], ln))
if len(dw_ax) == 2:
    if abs((dw_ax['LHD'][0] + dw_ax['RHD'][0]) / 2.0 - RC) > 2e-3 or max(abs(dw_ax['LHD'][k] - dw_ax['RHD'][k]) for k in (1, 2)) > 1e-4:
        err('drivewheel_axis in RHD is not the LHD axis mirrored about x=%.4f: %s vs %s' % (RC, dw_ax['LHD'], dw_ax['RHD']))

# ---- positions --------------------------------------------------------------------------------------
print('memory (LHD -> RHD), mirror plane c=%.4f:' % RC)
names = sorted({t[1] for t in B[mem].tags if mlod.is_selection(t[1])})
diff = []
for n in names:
    x, y = mpt(A[mem], n), mpt(B[mem], n)
    if x != y:
        diff.append(n)
        print('   %-18s %s -> %s' % (n, x, y))
# The LHD model now has seat_con_* too (coordinator fix: without them nobody can get in): the rear ones are identical,
# only the front pair swaps sides. Older LHD models without seat_con_* show all four as changed.
# dial_*_axis (needle axes) legitimately move with the mirrored dials: they are checked in the needles section above.
diff = [n for n in diff if not re.match(r'dial_\w+_axis$', n) and n != 'drivewheel_axis']   # drivewheel_axis: checked above
if sorted(diff) not in (sorted(['pos_driver', 'pos_driver_dir', 'pos_codriver', 'pos_codriver_dir',
                                'seat_con_1_1', 'seat_con_2_1']),
                        sorted(['pos_driver', 'pos_driver_dir', 'pos_codriver', 'pos_codriver_dir',
                                'seat_con_1_1', 'seat_con_2_1', 'seat_con_1_2', 'seat_con_2_2'])):
    err('memory: unexpected changed points %s' % diff)
if not (mpt(B[mem], 'seat_con_1_1')[0] < 0 < mpt(B[mem], 'seat_con_2_1')[0]):
    err('memory: RHD driver door point seat_con_1_1 not on the driver (-X) side')
if not (pb[0] < 0 < mpt(B[mem], 'pos_codriver')[0]):
    err('memory: driver not on -X')
for li in range(len(B)):
    L, La = B[li], A[li]
    rows = []
    crew_tags = {t[1] for t in L.tags + La.tags
                 if t[1].startswith('proxy:') and ('crew_' in t[1] or 'civiliansedan_cargo.' in t[1])}
    for name in sorted(crew_tags):
        f = mlod.sel_faces(L, name)
        fa = mlod.sel_faces(La, name)
        if len(f) != 1 or len(fa) != 1:
            err('LOD %d: crew proxy %s missing or duplicated in LHD/RHD' % (li, name))
            continue
        p = L.pts[L.faces[f[0]]['verts'][0][0]]
        q = La.pts[La.faces[fa[0]]['verts'][0][0]]
        if 'civiliansedan_cargo.' in name and p[:3] != q[:3]:
            err('LOD %d: rear proxy %s differs in LHD/RHD' % (li, name))
        rows.append('%s %+.3f->%+.3f' % (name.split('\\')[-1], q[0], p[0]))
    for s in ('seat_driver', 'seat_codriver'):
        if mlod.get_tag(L, s):
            ps = [L.pts[i] for i in mlod.sel_points(L, s)]; qs = [La.pts[i] for i in mlod.sel_points(La, s)]
            rows.append('%s x %+.3f->%+.3f' % (s, sum(p[0] for p in qs) / len(qs), sum(p[0] for p in ps) / len(ps)))
    if rows:
        print('LOD %d (res %g): %s' % (li, L.res, '; '.join(rows)))
drvp = [t for t in B[1].tags if t[1] == 'proxy:\\dz\\vehicles\\wheeled\\proxies\\crew_driver.001']
p = B[1].pts[B[1].faces[mlod.sel_faces(B[1], drvp[0][1])[0]]['verts'][0][0]]
if p[0] > 0:
    err('crew_driver proxy not on -X')

# ---- materials the RHD model uses must come from the main mod -------------------------------------
used = set()
for L in B:
    for f in L.faces:
        for x in (f['tex'], f['mat']):
            if x and not x.startswith('#('):    # '#(argb,..)color(..)' = procedural texture (needles), no file
                used.add(x)
for x in sorted(used):
    rel = x.replace('\\', '/')
    if not rel.lower().startswith('sug_forester/'):
        err('model references %s (not in the main mod)' % x)
    elif not os.path.isfile(os.path.join(MAIN, rel.split('/', 1)[1])):
        warn('model references %s, not present in %s yet (texture workstream / convert_textures.ps1)' % (x, os.path.normpath(MAIN)))

for w in warnings:
    print('WARN ', w)
for e in errors:
    print('ERROR', e)
print('RESULT: %s (%d errors, %d warnings)' % ('FAIL' if errors else 'OK', len(errors), len(warnings)))
sys.exit(1 if errors else 0)
