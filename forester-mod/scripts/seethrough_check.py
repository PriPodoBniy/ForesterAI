"""See-through / empty-void check for the SUG_Forester visual LODs (Python 3 standard library only, no game needed).

Usage:
    python seethrough_check.py [--veh DIR] [--rhd FILE] [--views all|ext|int] [--res 360] [--img OUTDIR] [--json FILE]
    python seethrough_check.py --render OUTDIR [--tex DIR] [--tag before]   # textured perspective renders (back faces culled)
    python seethrough_check.py --render OUTDIR --before-veh DIR [--before-tex DIR]   # side by side: before | after
    python seethrough_check.py --diag 20                                     # also list the back faces seen most often

What it does
  The engine draws every face of a p3d from ONE side only (back faces are culled). A panel modelled single-sided (a door
  skin, the roof, a pillar) therefore disappears when it is seen from behind and one looks THROUGH the car. This script
  loads the first visual LOD of forester.p3d (and/or forester_rhd.p3d) plus the item models at their proxies (doors,
  hood, tailgate, wheels; translation only, like the proxies) and casts one primary ray per pixel from many viewpoints
  around and inside the car (perspective camera, z-buffer rasterisation = exact first hit per ray). Per ray it keeps the
  nearest FRONT-facing and the nearest BACK-facing opaque surface:
    see-through  : the nearest opaque surface is seen from its back (it is culled in game: you look through it onto
                   whatever front face is behind it, or onto the sky/ground when there is none = 'escape')
    hole         : exterior views: a ray inside the car's silhouette that hits nothing at all (light passes through
                   a gap); interior views: a ray that leaves the cabin without hitting anything, not even glass
    glass        : rays that only cross glass (windows): fine, not counted as defects
  Facing convention of this model (checked on the body, see build_assets.py V2): a face is visible from the side
  OPPOSITE to the numeric normal (p1-p0)x(p2-p0) (MLOD normals point inwards). The wheel item is treated double-sided
  (its FBX winding is not part of this check). Headlight lenses (light_left/right) are transparent in game -> glass.
  Proxy models we do not have (engine, battery, radiator, crew) are not drawn: the engine bay looks emptier than in game.

  It also counts open (boundary) edges per component: edges used by exactly one face, points welded at 0.1 mm.

Output: a table per view (percent of opaque rays that see through, holes), the share of each part (object:material) in
the see-through rays, the totals and open edges; --img writes a false-colour picture per view (grey = OK, red = see-
through with a front face behind, magenta = see-through into the open, yellow = hole, blue = glass only).
Coordinates are model units; cameras are defined in the pre-scale frame of build_assets.py and multiplied by the
model's scale (detected from the wheel proxy height), so the committed (scaled) and the SUG_NO_SCALE=1 builds give
the same rays.
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib
from array import array

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, 'mlod-tools'))
import mlod  # noqa: E402

ITEMS = ['door_1_1', 'door_2_1', 'door_1_2', 'door_2_2', 'hood', 'trunk']
ITEM_AXIS = {'door_1_1': 'axis_doors_driver', 'door_2_1': 'axis_doors_codriver', 'door_1_2': 'axis_doors_cargo1',
             'door_2_2': 'axis_doors_cargo2', 'hood': 'axis_doors_hood', 'trunk': 'axis_doors_trunk'}
ITEM_OPEN = {'door_1_1': 1.0472, 'door_2_1': 1.0472, 'door_1_2': 1.0472, 'door_2_2': 1.0472, 'hood': 0.9599, 'trunk': 1.2217}
WHEEL_R_PRE = 0.6332            # wheel proxy height in the pre-scale build (build_assets WHEEL_R)
TRANSPARENT_SELS = ('light_left', 'light_right', 'light_reverse_1_2', 'light_reverse_2_2')   # alpha 0.4 / 0.5 in config.cpp
EPS = 0.006                     # pre-scale model units: back face must be this much nearer than the front face
ZFIGHT_EPS = 0.0015             # two parallel front faces closer than this (pre-scale) = z-fighting risk

# ------------------------------------------------------------------------------------------- viewpoints (pre-scale)
DRV_EYE = (0.73, 2.18, 0.05)
PAS_EYE = (-0.71, 2.18, 0.05)
RL_EYE = (0.79, 2.15, 1.50)
RR_EYE = (-0.85, 2.15, 1.50)
VIEWS_EXT = {
    'ext_left':        ((9.0, 3.0, 0.2), (0.0, 1.3, 0.2)),
    'ext_right':       ((-9.0, 3.0, 0.2), (0.0, 1.3, 0.2)),
    'ext_front':       ((0.0, 3.0, -10.5), (0.0, 1.3, 0.0)),
    'ext_rear':        ((0.0, 3.0, 11.0), (0.0, 1.3, 0.0)),
    'ext_fl':          ((7.0, 3.4, -7.0), (0.0, 1.3, 0.2)),
    'ext_fr':          ((-7.0, 3.4, -7.0), (0.0, 1.3, 0.2)),
    'ext_rl':          ((7.0, 3.4, 7.5), (0.0, 1.3, 0.2)),
    'ext_rr':          ((-7.0, 3.4, 7.5), (0.0, 1.3, 0.2)),
    'ext_top':         ((3.0, 10.0, 0.6), (0.0, 1.2, 0.2)),
    'ext_low_left':    ((8.0, 1.0, 0.2), (0.0, 1.0, 0.2)),
    'ext_low_right':   ((-8.0, 1.0, 0.2), (0.0, 1.0, 0.2)),
    'ext_win_left':    ((4.0, 2.4, 0.3), (0.0, 1.9, 0.5)),       # close, looking into the cabin through the side glass
    'ext_win_right':   ((-4.0, 2.4, 0.3), (0.0, 1.9, 0.5)),
    'ext_win_front':   ((0.4, 3.4, -5.0), (0.2, 1.8, 0.0)),      # through the windscreen
    'ext_win_rear':    ((0.0, 3.0, 7.5), (0.0, 1.9, 2.5)),       # through the tailgate glass
}
VIEWS_INT = {
    'int_drv_front':   (DRV_EYE, (0.55, 1.65, -1.5)),
    'int_drv_left':    (DRV_EYE, (2.2, 1.55, -0.25)),
    'int_drv_right':   (DRV_EYE, (-2.2, 1.55, -0.35)),
    'int_drv_rear':    (DRV_EYE, (0.0, 1.75, 3.5)),
    'int_drv_up':      (DRV_EYE, (0.2, 3.2, 0.7)),
    'int_drv_sill':    (DRV_EYE, (1.5, 0.9, -0.5)),
    'int_pas_front':   (PAS_EYE, (-0.6, 1.3, -1.5)),
    'int_rl_door':     (RL_EYE, (2.2, 1.55, 1.30)),
    'int_rr_door':     (RR_EYE, (-2.2, 1.55, 1.30)),
    'int_rear_trunk':  ((0.0, 2.2, 1.6), (0.0, 1.4, 4.0)),
    'int_rear_front':  ((0.0, 2.25, 2.0), (0.0, 1.6, -1.2)),
}


# ------------------------------------------------------------------------------------------- vector helpers
def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])                  # noqa: E704
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])                  # noqa: E704
def _mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)                           # noqa: E704
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]                  # noqa: E704
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])  # noqa: E704


def _norm(a):
    ln = math.sqrt(_dot(a, a)) or 1.0
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def _rot(p, a, d, ang):
    """Rotate point p about the axis through a with unit direction d by ang (right-hand rule)."""
    v = _sub(p, a)
    c, s = math.cos(ang), math.sin(ang)
    k = _dot(d, v)
    r = _add(_add(_mul(v, c), _mul(_cross(d, v), s)), _mul(d, k * (1 - c)))
    return _add(a, r)


# ------------------------------------------------------------------------------------------- scene
class Tri:
    __slots__ = ('P', 'C', 'kind', 'part', 'uv', 'tex', 'ds', 'fi', 'n')

    def __init__(self, P, kind, part, uv, tex, ds=False, fi=-1):
        self.P = P
        self.C = _cross(_sub(P[1], P[0]), _sub(P[2], P[0]))
        self.n = _norm(self.C)
        self.kind, self.part, self.uv, self.tex, self.ds, self.fi = kind, part, uv, tex, ds, fi


def _short(path):
    return path.split('\\')[-1].replace('.paa', '').replace('.rvmat', '')


def _kind(f):
    m = f['mat'].lower()
    if 'glass' in m:
        return 'glass'
    for k in ('paint', 'interior', 'chassis', 'rim', 'tyre'):
        if k in m:
            return k
    return 'other'


def _proxy_faces(L):
    out = set()
    n = len(L.pts)
    for t in L.tags:
        if t[1].startswith('proxy:'):
            out.update(i for i in range(len(L.faces)) if t[2][n + i])
    return out


def _proxy_origin(L, name):
    fs = mlod.sel_faces(L, name)
    if not fs:
        return None
    f = L.faces[fs[0]]
    return tuple(L.pts[f['verts'][0][0]][:3]), tuple(L.pts[f['verts'][2][0]][:3])


def _lod_tris(L, obj, off=(0.0, 0.0, 0.0), xf=None, ds=False, skip=(), transparent=()):
    out = []
    for fi, f in enumerate(L.faces):
        if fi in skip or f['nv'] < 3:
            continue
        kind = 'glass' if fi in transparent else _kind(f)
        pts = []
        for v in f['verts'][:f['nv']]:
            p = L.pts[v[0]]
            q = (p[0] + off[0], p[1] + off[1], p[2] + off[2])
            pts.append(xf(q) if xf else q)
        uvs = [(v[2], v[3]) for v in f['verts'][:f['nv']]]
        part = '%s:%s' % (obj, kind)
        tex = f['tex']
        for k in range(1, f['nv'] - 1):
            out.append(Tri((pts[0], pts[k], pts[k + 1]), kind, part, (uvs[0], uvs[k], uvs[k + 1]), tex, ds, fi))
    return out


def load_scene(body_path, veh_dir, open_items=(), wheels=True):
    """-> dict(tris, scale, mem, comps): body LOD 0 + items at their proxies (+ wheels)."""
    lods = mlod.parse(body_path)
    B = lods[0]
    mem = [L for L in lods if abs(L.res - 1e15) < 1e9][0]
    skip = _proxy_faces(B)
    transparent = set()
    for s in TRANSPARENT_SELS:
        transparent.update(mlod.sel_faces(B, s))
    tris = _lod_tris(B, 'body', skip=skip, transparent=transparent)
    comps = {'body': (B, sorted(set(range(len(B.faces))) - skip))}
    wp = _proxy_origin(B, 'proxy:\\SUG_Forester\\vehicles\\forester_wheel.001')
    scale = wp[0][1] / WHEEL_R_PRE if wp else 1.0
    for k in ITEMS:
        po = _proxy_origin(B, 'proxy:\\SUG_Forester\\vehicles\\forester_%s.001' % k)
        p = os.path.join(veh_dir, 'forester_%s.p3d' % k)
        if po is None or not os.path.exists(p):
            print('  warning: item %s missing' % k)
            continue
        L = mlod.parse(p)[0]
        xf = None
        if k in open_items:
            ax = mlod.sel_points(mem, ITEM_AXIS[k])
            a, b = tuple(mem.pts[ax[0]][:3]), tuple(mem.pts[ax[1]][:3])
            d = _norm(_sub(b, a))
            ang = ITEM_OPEN[k]
            # open outwards: pick the sign that moves the item centre away from the car centre (x for doors, y for lids)
            c0 = po[0]
            best = None
            for sg in (1, -1):
                c1 = _rot(c0, a, d, sg * ang)
                score = abs(c1[0]) - abs(c0[0]) if k.startswith('door') else c1[1] - c0[1]
                if best is None or score > best[0]:
                    best = (score, sg)
            sg = best[1]
            xf = (lambda q, a=a, d=d, ang=sg * ang: _rot(q, a, d, ang))
        tris += _lod_tris(L, k, po[0], xf)
        comps[k] = (L, list(range(len(L.faces))))
    if wheels:
        wpath = os.path.join(veh_dir, 'forester_wheel.p3d')
        if os.path.exists(wpath):
            W = mlod.parse(wpath)[0]
            for i in range(1, 5):
                po = _proxy_origin(B, 'proxy:\\SUG_Forester\\vehicles\\forester_wheel.%03d' % i)
                if not po:
                    continue
                o, p2 = po
                flip = (p2[2] - o[2]) < 0
                xf = (lambda q, o=o, flip=flip: ((-q[0] if flip else q[0]) + o[0], q[1] + o[1], (-q[2] if flip else q[2]) + o[2]))
                tris += _lod_tris(W, 'wheel', xf=xf, ds=True)
    return dict(tris=tris, scale=scale, mem=mem, comps=comps)


# ------------------------------------------------------------------------------------------- open edges
def open_edges(L, faces):
    """-> (open edges, their length, edges, single-sided faces). A face and its reversed twin (same points, reversed
    order: the inner shells) count as ONE surface, so the boundary of a double-sided sheet is still an open edge."""
    cnt = {}
    seen = {}
    single = 0
    uniq = []
    for fi in faces:
        f = L.faces[fi]
        ks = [tuple(round(c, 4) for c in L.pts[v[0]][:3]) for v in f['verts'][:f['nv']]]
        key = tuple(sorted(ks))
        if key in seen:
            seen[key] += 1
            continue
        seen[key] = 1
        uniq.append(ks)
    for ks in uniq:
        if seen[tuple(sorted(ks))] == 1:
            single += 1
        for i in range(len(ks)):
            a, b = ks[i], ks[(i + 1) % len(ks)]
            if a == b:
                continue
            e = (a, b) if a < b else (b, a)
            cnt[e] = cnt.get(e, 0) + 1
    n1 = [e for e, c in cnt.items() if c == 1]
    return len(n1), sum(math.dist(a, b) for a, b in n1), len(cnt), single


def open_edge_report(S):
    rows = []
    for name, (L, faces) in S['comps'].items():
        groups = {}
        for fi in faces:
            groups.setdefault(_kind(L.faces[fi]), []).append(fi)
        for kind, fl in sorted(groups.items()):
            n, ln, ne, single = open_edges(L, fl)
            rows.append((name, kind, len(fl), n, ln / S['scale'], single))
    return rows


# ------------------------------------------------------------------------------------------- camera + raster
class Cam:
    def __init__(self, eye, target, W, H, fov=90.0, up=(0.0, 1.0, 0.0)):
        self.eye = eye
        f = _norm(_sub(target, eye))
        if abs(_dot(f, up)) > 0.98:
            up = (0.0, 0.0, -1.0)
        r = _norm(_cross(up, f))            # left-handed model space (x right, y up, z forward): right = up x f
        u = _cross(f, r)
        self.f, self.r, self.u = f, r, u
        self.W, self.H = W, H
        self.fx = (W / 2.0) / math.tan(math.radians(fov) / 2.0)
        self.near = 0.02

    def to_cam(self, p):
        d = _sub(p, self.eye)
        return (_dot(d, self.r), _dot(d, self.u), _dot(d, self.f))

    def ray(self, px, py):
        x = (px + 0.5 - self.W / 2.0) / self.fx
        y = (self.H / 2.0 - py - 0.5) / self.fx
        return _norm(_add(_add(self.f, _mul(self.r, x)), _mul(self.u, y)))


def _clip_near(vs, near):
    """vs: list of (x, y, z, u, v) camera-space vertices; clip polygon to z >= near."""
    out = []
    n = len(vs)
    for i in range(n):
        a, b = vs[i], vs[(i + 1) % n]
        ia, ib = a[2] >= near, b[2] >= near
        if ia:
            out.append(a)
        if ia != ib:
            t = (near - a[2]) / (b[2] - a[2])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(5)))
    return out


def raster(tris, cam, frag):
    """Calls frag(tri, idx_list) per triangle? No: for speed, yields per covered pixel via a callback taking
    (tri, i, z, u, v). Back-face classification is done by the caller from tri.C and the eye."""
    W, H, fx = cam.W, cam.H, cam.fx
    cx0, cy0 = W / 2.0, H / 2.0
    near = cam.near
    er, eu, ef, eye = cam.r, cam.u, cam.f, cam.eye
    for t in tris:
        vs = []
        allbehind = True
        for p, uv in zip(t.P, t.uv):
            d0, d1, d2 = p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]
            z = d0 * ef[0] + d1 * ef[1] + d2 * ef[2]
            if z >= near:
                allbehind = False
            vs.append((d0 * er[0] + d1 * er[1] + d2 * er[2], d0 * eu[0] + d1 * eu[1] + d2 * eu[2], z, uv[0], uv[1]))
        if allbehind:
            continue
        if vs[0][2] < near or vs[1][2] < near or vs[2][2] < near:
            vs = _clip_near(vs, near)
            if len(vs) < 3:
                continue
        sp = []
        for x, y, z, u, v in vs:
            w = 1.0 / z
            sp.append((cx0 + fx * x * w, cy0 - fx * y * w, w, u * w, v * w))
        for k in range(1, len(sp) - 1):
            frag(t, sp[0], sp[k], sp[k + 1], W, H)


def _tri_pixels(a, b, c, W, H):
    """Pixel centres inside the screen triangle -> list of (i, w, uw, vw) (w = 1/z interpolated linearly)."""
    x0, y0 = a[0], a[1]; x1, y1 = b[0], b[1]; x2, y2 = c[0], c[1]
    A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(A) < 1e-12:
        return ()
    ymin = max(0, int(math.ceil(min(y0, y1, y2) - 0.5))); ymax = min(H - 1, int(math.floor(max(y0, y1, y2) - 0.5)))
    xmin = max(0, int(math.ceil(min(x0, x1, x2) - 0.5))); xmax = min(W - 1, int(math.floor(max(x0, x1, x2) - 0.5)))
    if ymin > ymax or xmin > xmax:
        return ()
    inv = 1.0 / A
    out = []
    aw, bw, cw = a[2], b[2], c[2]
    au, bu, cu = a[3], b[3], c[3]
    av, bv, cv = a[4], b[4], c[4]
    for py in range(ymin, ymax + 1):
        cy = py + 0.5
        row = py * W
        for px in range(xmin, xmax + 1):
            cx = px + 0.5
            w1 = ((cx - x0) * (y2 - y0) - (x2 - x0) * (cy - y0)) * inv
            w2 = ((x1 - x0) * (cy - y0) - (cx - x0) * (y1 - y0)) * inv
            w0 = 1.0 - w1 - w2
            if w0 < 0 or w1 < 0 or w2 < 0:
                continue
            out.append((row + px, w0 * aw + w1 * bw + w2 * cw, w0 * au + w1 * bu + w2 * cu, w0 * av + w1 * bv + w2 * cv))
    return out


def classify_view(S, cam):
    """-> dict of per pixel arrays: zf / tf (nearest front-facing opaque depth / triangle), zf2 / tf2 (second nearest),
    zb / tb (nearest back-facing opaque), zg (nearest glass)."""
    n = cam.W * cam.H
    INF = 1e30
    zf = array('d', [INF]) * n
    zf2 = array('d', [INF]) * n
    zb = array('d', [INF]) * n
    zg = array('d', [INF]) * n
    tf = array('i', [-1]) * n
    tf2 = array('i', [-1]) * n
    tb = array('i', [-1]) * n
    eye = cam.eye
    tris = S['tris']
    tid = {id(t): i for i, t in enumerate(tris)}

    def frag(t, a, b, c, W, H):
        px = _tri_pixels(a, b, c, W, H)
        if not px:
            return
        P0 = t.P[0]
        front = t.ds or (t.C[0] * (eye[0] - P0[0]) + t.C[1] * (eye[1] - P0[1]) + t.C[2] * (eye[2] - P0[2])) < 0
        if t.kind == 'glass':
            for i, w, _, _ in px:
                z = 1.0 / w
                if z < zg[i]:
                    zg[i] = z
            return
        ti = tid[id(t)]
        if front:
            for i, w, _, _ in px:
                z = 1.0 / w
                if z < zf[i]:
                    zf2[i] = zf[i]; tf2[i] = tf[i]
                    zf[i] = z; tf[i] = ti
                elif z < zf2[i]:
                    zf2[i] = z; tf2[i] = ti
        else:
            for i, w, _, _ in px:
                z = 1.0 / w
                if z < zb[i]:
                    zb[i] = z
                    tb[i] = ti
    raster(tris, cam, frag)
    return dict(zf=zf, zf2=zf2, zb=zb, zg=zg, tf=tf, tf2=tf2, tb=tb)


def _flood_background(hit, W, H):
    """Non-hit pixels reachable from the image border -> 1 (background); the others are enclosed holes."""
    bg = bytearray(W * H)
    st = [i for i in list(range(W)) + list(range((H - 1) * W, H * W)) + list(range(0, H * W, W)) + list(range(W - 1, H * W, W))
          if not hit[i]]
    for i in st:
        bg[i] = 1
    while st:
        i = st.pop()
        x, y = i % W, i // W
        for j in ((i - 1) if x > 0 else -1, (i + 1) if x < W - 1 else -1, (i - W) if y > 0 else -1, (i + W) if y < H - 1 else -1):
            if j >= 0 and not hit[j] and not bg[j]:
                bg[j] = 1
                st.append(j)
    return bg


def analyse_view(S, name, eye, target, W, H, img_dir=None, fov=90.0, diag=None):
    k = S['scale']
    cam = Cam(_mul(eye, k), _mul(target, k), W, H, fov)
    R = classify_view(S, cam)
    zf, zf2, zb, zg, tf, tf2, tb = R['zf'], R['zf2'], R['zb'], R['zg'], R['tf'], R['tf2'], R['tb']
    tris = S['tris']
    INF = 1e30
    eps = EPS * k
    zfe = ZFIGHT_EPS * k
    n = W * H
    interior = name.startswith('int_')
    hit = bytearray(1 if (zf[i] < INF or zb[i] < INF or zg[i] < INF) else 0 for i in range(n))
    bg = _flood_background(hit, W, H) if not interior else bytearray(n)
    st = dict(opaque=0, see=0, escape=0, hole=0, glass=0, zfight=0, rays=n)
    by_part = {}
    col = bytearray(n * 3)
    for i in range(n):
        f, b = zf[i], zb[i]
        c = (215, 222, 230)
        if f < INF or b < INF:
            st['opaque'] += 1
            if b < f - eps:
                st['see'] += 1
                if f >= INF:
                    st['escape'] += 1
                    c = (230, 0, 200)
                else:
                    c = (230, 30, 20)
                t = tris[tb[i]]
                by_part[t.part] = by_part.get(t.part, 0) + 1
                if diag is not None:
                    key = (t.part, t.fi)
                    diag[key] = diag.get(key, 0) + 1
            else:
                g = max(40, min(200, int(255 - 18.0 * f / k)))
                c = (g, g, g)
                if zf2[i] - f < zfe:
                    n1, n2 = tris[tf[i]].n, tris[tf2[i]].n
                    if abs(n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2]) > 0.995:
                        st['zfight'] += 1
                        c = (0, 200, 60)
        elif zg[i] < INF:
            st['glass'] += 1
            c = (60, 110, 230)
        elif interior or not bg[i]:
            st['hole'] += 1
            c = (250, 220, 0)
        col[3 * i:3 * i + 3] = bytes(c)
    if img_dir:
        os.makedirs(img_dir, exist_ok=True)
        write_png_rgb(os.path.join(img_dir, 'seethrough_%s.png' % name), W, H, col)
    return st, by_part


# ------------------------------------------------------------------------------------------- PNG io (stdlib)
def write_png_rgb(path, W, H, rgb):
    raw = b''.join(b'\0' + bytes(rgb[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as fh:
        fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                 + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def read_png(path):
    """8-bit gray/RGB/RGBA non-interlaced PNG -> (w, h, ch, bytes)."""
    b = open(path, 'rb').read()
    assert b[:8] == b'\x89PNG\r\n\x1a\n'
    o = 8
    idat = b''
    while o < len(b):
        ln, = struct.unpack_from('>I', b, o)
        t = b[o + 4:o + 8]
        d = b[o + 8:o + 8 + ln]
        if t == b'IHDR':
            w, h, bd, ct, _, _, il = struct.unpack('>IIBBBBB', d)
            assert bd == 8 and il == 0
            ch = {0: 1, 2: 3, 6: 4}[ct]
        elif t == b'IDAT':
            idat += d
        o += 12 + ln
    raw = zlib.decompress(idat)
    stride = w * ch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]; p += 1
        row = bytearray(raw[p:p + stride]); p += stride
        if ft == 1:
            for i in range(ch, stride):
                row[i] = (row[i] + row[i - ch]) & 255
        elif ft == 2:
            row = bytearray(map(lambda a, b_: (a + b_) & 255, row, prev))
        elif ft == 3:
            for i in range(stride):
                left = row[i - ch] if i >= ch else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a_ = row[i - ch] if i >= ch else 0
                b_ = prev[i]
                c_ = prev[i - ch] if i >= ch else 0
                pp = a_ + b_ - c_
                pa, pb_, pc = abs(pp - a_), abs(pp - b_), abs(pp - c_)
                row[i] = (row[i] + (a_ if pa <= pb_ and pa <= pc else (b_ if pb_ <= pc else c_))) & 255
        out[y * stride:(y + 1) * stride] = row
        prev = row
    return w, h, ch, bytes(out)


# ------------------------------------------------------------------------------------------- textured render
class Tex:
    def __init__(self, w, h, ch, data):
        self.w, self.h, self.ch, self.d = w, h, ch, data

    def at(self, u, v):
        x = int(u * self.w) % self.w
        y = int(v * self.h) % self.h
        i = (y * self.w + x) * self.ch
        d = self.d
        if self.ch >= 3:
            return d[i], d[i + 1], d[i + 2], (d[i + 3] if self.ch == 4 else 255)
        return d[i], d[i], d[i], 255


def _proc_color(tex):
    # '#(argb,8,8,3)color(r,g,b,a,CO)'
    try:
        a = tex.split('color(')[1].split(')')[0].split(',')
        return tuple(int(255 * float(x)) for x in a[:4])
    except (IndexError, ValueError):
        return (128, 128, 128, 255)


def load_textures(tex_dir):
    texs = {}
    for name in ('forester_paint_co', 'forester_interior_co', 'forester_glass_ca', 'forester_chassis_co', 'forester_rim_co',
                 'forester_rim_black_co', 'forester_tyre_co', 'forester_gauges_co'):
        p = os.path.join(tex_dir, name + '.png')
        if os.path.exists(p):
            texs[name] = Tex(*read_png(p))
    return texs


def render_view(S, texs, eye, target, W, H, path, fov=80.0, ss=2, exposure=1.0):
    """Perspective render with back faces culled (as the engine), textured, glass blended, sky + ground background."""
    k = S['scale']
    cam = Cam(_mul(eye, k), _mul(target, k), W * ss, H * ss, fov)
    n = cam.W * cam.H
    INF = 1e30
    zb = array('d', [INF]) * n
    col = [array('f', [0.0]) * n for _ in range(3)]
    light = _norm((0.45, 0.8, -0.4))
    glass = []
    eye_ = cam.eye
    cache = {}

    def tex_of(t):
        key = t.tex
        if key not in cache:
            if key.startswith('#'):
                cache[key] = ('c', _proc_color(key))
            else:
                cache[key] = ('t', texs.get(_short(key)))
        return cache[key]

    def shade_of(t):
        nrm = _norm(t.C)
        # visible side is opposite to C: the outward normal is -C
        nrm = (-nrm[0], -nrm[1], -nrm[2])
        if t.ds and _dot(nrm, _sub(eye_, t.P[0])) < 0:
            nrm = (-nrm[0], -nrm[1], -nrm[2])
        lam = max(0.0, _dot(nrm, light))
        sky = 0.5 + 0.5 * nrm[1]
        return (0.30 + 0.55 * lam + 0.25 * sky) * exposure

    def frag(t, a, b, c, W_, H_):
        P0 = t.P[0]
        if t.kind != 'glass' or True:
            front = t.ds or (t.C[0] * (eye_[0] - P0[0]) + t.C[1] * (eye_[1] - P0[1]) + t.C[2] * (eye_[2] - P0[2])) < 0
            if not front:
                return
        if t.kind == 'glass':
            glass.append((t, a, b, c))
            return
        px = _tri_pixels(a, b, c, W_, H_)
        if not px:
            return
        kind, tx = tex_of(t)
        sh = shade_of(t)
        for i, w, uw, vw in px:
            z = 1.0 / w
            if z >= zb[i]:
                continue
            zb[i] = z
            if kind == 'c':
                r, g, b_, _ = tx
            elif tx is None:
                r, g, b_ = 128, 128, 128
            else:
                r, g, b_, _ = tx.at(uw * z, vw * z)
            col[0][i] = r * sh; col[1][i] = g * sh; col[2][i] = b_ * sh
    raster(S['tris'], cam, frag)
    # background: sky gradient above the horizon, checker ground below (ground plane y = 0)
    for i in range(n):
        if zb[i] < INF:
            continue
        d = cam.ray(i % cam.W, i // cam.W)
        if d[1] < -1e-4:
            t = -cam.eye[1] / d[1]
            gx, gz = cam.eye[0] + d[0] * t, cam.eye[2] + d[2] * t
            chk = (int(math.floor(gx / (0.5 * k))) + int(math.floor(gz / (0.5 * k)))) & 1
            g = 120 if chk else 150
            col[0][i] = g * 0.95; col[1][i] = g; col[2][i] = g * 0.85
        else:
            s = min(1.0, d[1] * 2.0)
            col[0][i] = 170 - 60 * s; col[1][i] = 200 - 40 * s; col[2][i] = 235 - 10 * s
    tx = texs.get('forester_glass_ca')
    for t, a, b, c in glass:
        sh = shade_of(t)
        for i, w, uw, vw in _tri_pixels(a, b, c, cam.W, cam.H):
            z = 1.0 / w
            if z >= zb[i]:
                continue
            if tx is not None:
                r, g, b_, al = tx.at(uw * z, vw * z)
            else:
                r, g, b_, al = 50, 62, 64, 70
            al = min(1.0, al / 255.0 + 0.15)
            col[0][i] = col[0][i] * (1 - al) + r * sh * al
            col[1][i] = col[1][i] * (1 - al) + g * sh * al
            col[2][i] = col[2][i] * (1 - al) + b_ * sh * al
    out = bytearray(W * H * 3)
    inv = 1.0 / (ss * ss)
    for y in range(H):
        for x in range(W):
            for ch in range(3):
                s = 0.0
                for dy in range(ss):
                    base = (y * ss + dy) * cam.W + x * ss
                    for dx in range(ss):
                        s += col[ch][base + dx]
                out[(y * W + x) * 3 + ch] = max(0, min(255, int(s * inv)))
    if path:
        write_png_rgb(path, W, H, out)
    return out


RENDERS = {
    # name: (eye, target, fov, open items, exposure)
    'cabin_driver_left':  (DRV_EYE, (2.2, 1.55, -0.25), 90.0, (), 1.6),
    'cabin_driver_front': (DRV_EYE, (0.4, 1.6, -1.5), 90.0, (), 1.6),
    'cabin_driver_right': (DRV_EYE, (-2.2, 1.55, -0.35), 90.0, (), 1.6),
    'cabin_rear_left':    (RL_EYE, (2.2, 1.55, 1.30), 90.0, (), 1.6),
    'cabin_passenger_footwell': (PAS_EYE, (-0.6, 1.0, -1.4), 90.0, (), 1.6),
    'cabin_driver_footwell': (DRV_EYE, (0.8, 0.9, -1.3), 90.0, (), 1.6),
    'cabin_rear_trunk':   ((0.0, 2.2, 1.6), (0.0, 1.4, 4.0), 90.0, (), 1.6),
    'outside_three_quarter': ((7.0, 3.4, -7.0), (0.0, 1.3, 0.3), 45.0, (), 1.0),
    'outside_side_window':   ((4.5, 2.6, 0.3), (0.0, 1.8, 0.5), 60.0, (), 1.0),
    'outside_door_open':     ((6.0, 3.2, -4.5), (0.6, 1.4, 0.0), 55.0, ('door_1_1',), 1.0),
    'outside_rear_door_open': ((6.5, 3.2, 4.0), (0.8, 1.4, 0.8), 55.0, ('door_1_2',), 1.0),
    'outside_door_open_inner': ((4.4, 3.0, 2.6), (2.3, 1.5, -0.9), 55.0, ('door_1_1',), 1.3),
    'outside_rear_door_inner': ((4.4, 3.0, 4.6), (2.2, 1.5, 1.0), 55.0, ('door_1_2',), 1.3),
    # door cards close up: camera outside next to the opened door, looking at its inner face (x>0 = left/driver side, x<0 = right)
    'doorcard_1_1': ((3.4, 2.0, 3.4), (2.7, 1.35, -1.0), 48.0, ('door_1_1',), 2.0),
    'doorcard_1_2': ((3.3, 1.8, 5.0), (2.7, 1.3, 2.0), 45.0, ('door_1_2',), 2.0),
    'doorcard_2_1': ((-3.4, 2.0, 3.4), (-2.7, 1.35, -1.0), 48.0, ('door_2_1',), 2.0),
    'doorcard_2_2': ((-3.3, 1.8, 5.0), (-2.7, 1.3, 2.0), 45.0, ('door_2_2',), 2.0),
    'outside_windscreen':    ((0.4, 3.4, -5.0), (0.2, 1.8, 0.0), 55.0, (), 1.0),
    'outside_hood_open':     ((2.5, 4.2, -7.5), (0.0, 1.4, -2.4), 50.0, ('hood',), 1.0),
    'outside_trunk_open':    ((1.5, 3.2, 8.5), (0.0, 1.7, 3.6), 50.0, ('trunk',), 1.0),
    'outside_headlight':     ((1.8, 1.6, -5.2), (1.1, 1.3, -3.3), 35.0, (), 1.0),
    'outside_wheel_front':   ((4.2, 1.1, -3.4), (1.2, 0.8, -2.2), 40.0, (), 1.0),
    'outside_wheel_rear':    ((4.2, 1.1, 3.6), (1.2, 0.8, 2.3), 40.0, (), 1.0),
    'outside_low_side':      ((7.5, 0.7, 0.2), (0.0, 0.7, 0.2), 50.0, (), 1.0),
    # straight from the front / back at wheel height: tyre outer faces vs the arch lips (wider track, after kit 4)
    'outside_front_track':   ((0.0, 1.0, -11.0), (0.0, 0.9, 0.0), 30.0, (), 1.0),
    'outside_rear_track':    ((0.0, 1.0, 11.5), (0.0, 0.9, 2.0), 30.0, (), 1.0),
    # visual-2 (docs/reports/visual-2.md): engine bay from above (hood open) and at the hood line (hood closed), the
    # dashboard ends through the open front doors, the tailgate inner side. --proxy-boxes draws the vanilla parts.
    'engine_bay':            ((1.6, 3.9, -5.9), (0.0, 1.25, -2.45), 42.0, ('hood',), 1.2),
    'engine_bay_side':       ((3.2, 1.55, -2.6), (0.0, 1.45, -2.6), 50.0, ('hood',), 1.2),
    'engine_hood_closed':    ((2.6, 2.3, -6.4), (0.0, 1.6, -2.4), 40.0, (), 1.0),
    'dash_side_2_1':         ((-2.7, 2.05, 0.9), (-1.2, 1.55, -1.0), 55.0, ('door_2_1',), 1.6),
    'dash_side_1_1':         ((2.7, 2.05, 0.9), (1.2, 1.55, -1.0), 55.0, ('door_1_1',), 1.6),
    'dash_end_2_1':          ((-2.5, 1.75, -0.45), (-1.0, 1.5, -1.05), 45.0, ('door_2_1',), 1.6),
    'dash_end_1_1':          ((2.5, 1.75, -0.45), (1.0, 1.5, -1.05), 45.0, ('door_1_1',), 1.6),
    'tailgate_inner':        ((0.6, 1.7, 7.4), (0.0, 2.9, 4.6), 60.0, ('trunk',), 1.6),
}

# Vanilla attachment / engine proxies are not in the repo (Bohemia content): --proxy-boxes draws their visual-LOD bounding
# boxes (measured from the binarized models of DayZ 1.2x, metres, proxy frame: x = up x dir, y = up, z = dir) as orange
# boxes at the proxy triangles, to judge fit under the hood. Numbers only, no geometry. See docs/reports/visual-2.md.
PROXY_BOXES = {
    'nivaengine':   ((-0.825, -0.026, -0.442), (0.816, 0.652, 0.753)),
    'radiator_car': ((-0.366, 0.001, -0.074), (0.366, 0.518, 0.050)),
    'battery_car':  ((-0.083, 0.000, -0.130), (0.083, 0.240, 0.128)),
    'sparkplug':    ((-0.057, -0.061, -0.035), (0.028, 0.092, 0.048)),
}


def proxy_box_tris(B, scale_body=True):
    """Orange box triangles (kind 'other', double-sided) for every vanilla proxy of PROXY_BOXES in LOD B."""
    out = []
    n = len(B.pts)
    for t in B.tags:
        if not t[1].startswith('proxy:'):
            continue
        key = t[1].split('\\')[-1].split('.')[0].lower()
        if key not in PROXY_BOXES:
            continue
        f = B.faces[[i for i in range(len(B.faces)) if t[2][n + i]][0]]
        p0, p1, p2 = [tuple(B.pts[v[0]][:3]) for v in f['verts'][:3]]
        up = _norm(_sub(p1, p0))
        dr = _norm(_sub(p2, p0))
        ax = _cross(up, dr)
        lo, hi = PROXY_BOXES[key]

        def W(x, y, z, p0=p0, up=up, dr=dr, ax=ax):
            return _add(p0, _add(_add(_mul(ax, x), _mul(up, y)), _mul(dr, z)))
        c = [W(*(hi[i] if (m >> i) & 1 else lo[i] for i in range(3))) for m in range(8)]
        for q in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            P = [c[i] for i in q]
            for tri in ((P[0], P[1], P[2]), (P[0], P[2], P[3])):
                out.append(Tri(tri, 'other', 'proxy:' + key, ((0, 0), (0, 0), (0, 0)), '#(argb,8,8,3)color(1,0.55,0.1,1,CO)', True))
    return out


# ------------------------------------------------------------------------------------------- main
def run_check(label, body, veh, views, res, img_dir, diag_n=0):
    S = load_scene(body, veh)
    print('== %s: %s (+ items from %s), scale %.6f, %d triangles' % (label, os.path.relpath(body, MOD), os.path.relpath(veh, MOD),
                                                                    S['scale'], len(S['tris'])))
    W, H = res, int(res * 2 / 3)
    tot = dict(opaque=0, see=0, escape=0, hole=0, glass=0, zfight=0, rays=0)
    totx = {'ext': dict(tot), 'int': dict(tot)}
    parts = {}
    diag = {} if diag_n else None
    rows = []
    print('%-16s %8s %8s %8s %7s %7s %7s' % ('view', 'opaque', 'see%', 'escape%', 'hole%', 'glass%', 'zfight%'))
    for name, (eye, tgt) in views.items():
        fv = 90.0 if name.startswith('int_') else (60.0 if name.startswith('ext_win') else 40.0)
        st, bp = analyse_view(S, name, eye, tgt, W, H, os.path.join(img_dir, label) if img_dir else None, fv, diag)
        grp = 'int' if name.startswith('int_') else 'ext'
        for k_ in tot:
            totx[grp][k_] += st[k_]
        for p, c in bp.items():
            parts[p] = parts.get(p, 0) + c
        o = max(1, st['opaque'])
        print('%-16s %8d %7.2f%% %7.2f%% %6.2f%% %6.2f%% %6.2f%%' % (
            name, st['opaque'], 100.0 * st['see'] / o, 100.0 * st['escape'] / o,
            100.0 * st['hole'] / max(1, st['opaque'] + st['hole']), 100.0 * st['glass'] / st['rays'], 100.0 * st['zfight'] / o))
        rows.append(dict(view=name, **st))
    summ = {}
    for grp in ('ext', 'int'):
        t = totx[grp]
        if not t['rays']:
            continue
        summ[grp] = dict(see_pct=100.0 * t['see'] / max(1, t['opaque']), escape_pct=100.0 * t['escape'] / max(1, t['opaque']),
                         hole_pct=100.0 * t['hole'] / max(1, t['opaque'] + t['hole']),
                         zfight_pct=100.0 * t['zfight'] / max(1, t['opaque']), **t)
        print('TOTAL %s: see-through %.2f%% of %d opaque rays (into the open %.2f%%), holes %.2f%%, z-fight %.2f%%'
              % (grp, summ[grp]['see_pct'], t['opaque'], summ[grp]['escape_pct'], summ[grp]['hole_pct'], summ[grp]['zfight_pct']))
    allsee = sum(parts.values()) or 1
    print('see-through rays by back-facing part:')
    for p, c in sorted(parts.items(), key=lambda kv: -kv[1])[:16]:
        print('   %-24s %6.1f%%' % (p, 100.0 * c / allsee))
    if diag:
        print('most seen back faces (part, face index of the LOD, rays):')
        for (p, fi), c in sorted(diag.items(), key=lambda kv: -kv[1])[:diag_n]:
            L = S['comps'][p.split(':')[0]][0]
            f = L.faces[fi]
            ps = [L.pts[v[0]][:3] for v in f['verts'][:f['nv']]]
            cen = [round(sum(q[k_] for q in ps) / len(ps) / S['scale'], 3) for k_ in range(3)]
            print('   %-18s face %6d  rays %6d  centre (pre-scale) %s  %s' % (p, fi, c, cen, f['tex'].split('\\')[-1]))
    print('open edges per component (boundary edges of the surface: reversed twins merged, points welded at 0.1 mm;')
    print('  single-sided = faces without a reversed twin; length in pre-scale model units):')
    oe = open_edge_report(S)
    for name, kind, nf, n, ln, ss in oe:
        print('   %-10s %-9s faces %6d  open edges %6d  length %8.2f  single-sided faces %6d' % (name, kind, nf, n, ln, ss))
    return dict(views=rows, summary=summ, parts=parts, open_edges=[list(r) for r in oe], tris=len(S['tris']))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--veh', default=os.path.join(MOD, 'PBO', 'SUG_Forester', 'vehicles'))
    ap.add_argument('--rhd', default=os.path.join(MOD, 'PBO', 'SUG_Forester_RHD', 'vehicles', 'forester_rhd.p3d'),
                    help='RHD body (items come from --veh); "none" to skip')
    ap.add_argument('--views', default='all', choices=('all', 'ext', 'int'))
    ap.add_argument('--res', type=int, default=360)
    ap.add_argument('--img', default=None, help='write false-colour pictures per view here')
    ap.add_argument('--json', default=None)
    ap.add_argument('--render', default=None, help='write textured perspective renders into this directory and exit')
    ap.add_argument('--tex', default=os.path.join(MOD, 'textures-src'))
    ap.add_argument('--tag', default='', help='file name suffix of the renders (e.g. before / after)')
    ap.add_argument('--only', default=None, help='comma separated render names')
    ap.add_argument('--before-veh', default=None, help='with --render: render these models too, left half (before | after)')
    ap.add_argument('--before-tex', default=None, help='textures of --before-veh (default: --tex)')
    ap.add_argument('--diag', type=int, default=0, help='list the N back faces seen most often')
    ap.add_argument('--body', default='forester.p3d', help='with --render: body file name in --veh / --before-veh '
                                                           '(forester_rhd.p3d for an RHD build folder)')
    ap.add_argument('--proxy-boxes', action='store_true', help='with --render: draw the vanilla proxies (PROXY_BOXES) as boxes')
    a = ap.parse_args(argv)
    if a.render:
        texs = load_textures(a.tex)
        btexs = load_textures(a.before_tex or a.tex) if a.before_veh else None
        os.makedirs(a.render, exist_ok=True)
        names = a.only.split(',') if a.only else list(RENDERS)
        W, H = (480, 315) if a.before_veh else (640, 420)

        def scene(veh, opn):
            body = os.path.join(veh, a.body)
            S_ = load_scene(body, veh, open_items=opn)
            if a.proxy_boxes:
                S_['tris'] += proxy_box_tris(mlod.parse(body)[0])
            return S_
        for name in names:
            eye, tgt, fov, opn, ex = RENDERS[name]
            fn = os.path.join(a.render, 'interior_%s%s.png' % (name, ('_' + a.tag) if a.tag else ''))
            S = scene(a.veh, opn)
            if not a.before_veh:
                render_view(S, texs, eye, tgt, W, H, fn, fov=fov, exposure=ex)
            else:                                   # side by side: before (left) | after (right), 8 px white gap
                img_a = render_view(S, texs, eye, tgt, W, H, None, fov=fov, exposure=ex)
                S0 = scene(a.before_veh, opn)
                img_b = render_view(S0, btexs, eye, tgt, W, H, None, fov=fov, exposure=ex)
                gap = 8
                WW = 2 * W + gap
                out = bytearray(b'\xff' * (WW * H * 3))
                for y in range(H):
                    out[y * WW * 3:(y * WW + W) * 3] = img_b[y * W * 3:(y + 1) * W * 3]
                    out[(y * WW + W + gap) * 3:(y * WW + WW) * 3] = img_a[y * W * 3:(y + 1) * W * 3]
                write_png_rgb(fn, WW, H, out)
            print('  ' + fn)
        return 0
    views = {}
    if a.views in ('all', 'ext'):
        views.update(VIEWS_EXT)
    if a.views in ('all', 'int'):
        views.update(VIEWS_INT)
    res = {}
    res['lhd'] = run_check('lhd', os.path.join(a.veh, 'forester.p3d'), a.veh, views, a.res, a.img, a.diag)
    if a.rhd and a.rhd != 'none' and os.path.exists(a.rhd):
        rv = dict(views)
        for k_ in list(rv):                      # RHD: the driver sits on the other side, mirror the interior eyes
            if k_.startswith('int_'):
                (e, t) = rv[k_]
                rv[k_] = ((-e[0], e[1], e[2]), (-t[0], t[1], t[2]))
        res['rhd'] = run_check('rhd', a.rhd, a.veh, rv, a.res, a.img, a.diag)
    if a.json:
        with open(a.json, 'w') as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
