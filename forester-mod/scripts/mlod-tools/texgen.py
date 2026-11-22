"""Procedural textures for SUG_Forester (Python 3 standard library only, deterministic).

Usage:
    python texgen.py [out_dir] [--scheme silver_slate] [--paint-size 2048] [--no-previews] [--variants]
    python texgen.py --paint-only [--paint-gloss low|mid|high]   # just the 5 paint maps; --smdi-only: just forester_paint_smdi (fastest)

out_dir defaults to forester-mod/textures-src.  Writes PNGs named like the final PAA files
(<name>.png -> convert with ImageToPAA, see scripts/convert_textures.ps1) and, unless --no-previews,
small preview images into <out_dir>/previews (512 px texture thumbnails + orthographic renders
of the textured LOD 0, so the result can be judged without the game).

The paint texture is BAKED BY MODEL POSITION: every Paint face of the committed models
(PBO/SUG_Forester/vehicles/forester.p3d + door/hood/trunk items) is rasterised into its UV
triangle, the model-space position is interpolated per texel and coloured from it
(default now plain black 47A; two-tone SF5 look available: body colour above the belt line, 49B Slate Grey lower body + bumpers,
dark panel gaps along the open edges of doors/hood/tailgate and the openings in the body,
black rubber seals around the glass, lamp colours on the light selections).
=> re-run this script whenever the model workstream changes paint UVs or geometry.
The tyre/rim textures are baked the same way from forester_wheel.p3d.

Chassis / glass / interior faces now have real UV set 0 in the model (model workstream, second pass),
so they are baked by position/normal exactly like the paint:
  chassis  (1024): the exhaust system (the only geometry on the Chassis material): pipe, muffler, tail pipe
  interior (2048 colour, 1024 normal/smdi/ambient shadow): seats, dashboard, steering wheel, carpet, headliner
  glass    (1024): tint + black frit band along the edges of every window (door glass included)
See docs/reports/textures.md for the heuristics.

Python 3 stdlib only (no numpy / PIL) so it runs with any python, incl. Blender's.
Runtime ~2 minutes for the textures, ~5 with previews (pure python rasterisation).
Note: textures-src/*.png are what convert_textures.ps1 turns into PBO/SUG_Forester/data/*.paa.
"""
import argparse
import math
import os
import struct
import sys
import zlib
from array import array

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, '..', '..'))          # forester-mod
# env SUG_TEXGEN_VEH: bake from other models, e.g. the UNSCALED build (SUG_NO_SCALE=1 build_assets.py): gap/seal/belt
# widths in this file are in pre-scale model units; UVs are identical, so the baked maps are valid for the scaled model
VEH = os.environ.get('SUG_TEXGEN_VEH') or os.path.join(MOD, 'PBO', 'SUG_Forester', 'vehicles')
sys.path.insert(0, HERE)
import paint_gloss                       # paint gloss presets (shared with build_config.py), see paint_gloss.py
import doorcard_layout as DCL            # door-card / closing-panel region of the interior atlas (shared with build_assets.py)
PAINT_GLOSS = paint_gloss.name_from(sys.argv[1:] if __name__ == '__main__' else ())   # 'mid' default; --paint-gloss low|high, env SUG_PAINT_GLOSS

# =====================================================================================================
# colours (sRGB 0..255).  Approximations of the factory colours; no photo was sampled.
# =====================================================================================================
COLORS = {
    '406': ('Light Silver Metallic', (176, 179, 181)),
    '47A': ('Black Diamond Pearl', (29, 30, 34)),
    '51E': ('Pure White', (234, 234, 229)),
    '49B': ('Slate Grey Metallic', (86, 90, 95)),
}
# scheme -> (upper body colour code, lower body colour code or None for single colour)
SCHEMES = {
    'silver_slate': ('406', '49B'),     # default: classic S/tb two-tone look
    'black_slate': ('47A', '49B'),
    'white_slate': ('51E', '49B'),
    'silver': ('406', None),
    'black': ('47A', None),
    'white': ('51E', None),
}
DEFAULT_SCHEME = 'black'          # owner's choice (2026-11): plain black car; was 'silver_slate'

# model space (forester.p3d, metres of the model; the model is ~1.75x a real SF5):
#   front = -Z, driver = +X, ground (wheel bottom) = y 0, wheel centre y 0.589, wheel top y 1.178
BELT_Y = 1.03            # two-tone split line: bottom edge of the headlights = top of the front bumper
BELT_SOFT = 0.004        # anti-aliasing width of the split line (model units)
GAP_R = 0.010            # half width of the dark panel gap
GAP_FADE = 0.030         # soft shadow next to the gap
SEAL_R = 0.022           # black rubber seal width around the glass
LAMP_ZONES = {           # body LOD0 selection -> lamp colour (sRGB) painted into the paint atlas
    'light_left': (205, 210, 214), 'light_right': (205, 210, 214),
    'light_brake_1_2': (150, 18, 16), 'light_brake_2_2': (150, 18, 16),
    'light_1_2': (176, 92, 18), 'light_2_2': (176, 92, 18),
    'light_reverse_1_2': (214, 214, 212), 'light_reverse_2_2': (214, 214, 212),
}


# =====================================================================================================
# image + PNG
# =====================================================================================================
class Img:
    """Planar float image (values 0..255), channels 1, 3 or 4."""

    def __init__(self, w, h, ch, fill=(0, 0, 0, 255)):
        self.w, self.h, self.ch = w, h, ch
        self.p = [array('f', [float(fill[c])]) * (w * h) for c in range(ch)]

    def get(self, x, y):
        i = y * self.w + x
        return tuple(pl[i] for pl in self.p)

    def set(self, i, col):
        for c in range(self.ch):
            self.p[c][i] = col[c]


_Q = [min(255, max(0, int(v))) for v in range(-512, 1024)]


def _quant(seg):
    q = _Q
    return bytes([q[int(v + 512.5)] if -512 < v < 1023 else (0 if v < 0 else 255) for v in seg])


_ABS = [min(b, 256 - b) for b in range(256)]


def png_bytes(img):
    w, h, ch = img.w, img.h, img.ch
    ctype = {1: 0, 3: 2, 4: 6}[ch]
    out = bytearray()
    prev = bytes(w * ch)
    zero = bytes(ch)
    ab = _ABS.__getitem__
    for y in range(h):
        row = bytearray(w * ch)
        for c in range(ch):
            row[c::ch] = _quant(img.p[c][y * w:(y + 1) * w])
        row = bytes(row)
        sub = bytes(map(lambda a, b: (a - b) & 255, row, zero + row[:-ch]))
        up = bytes(map(lambda a, b: (a - b) & 255, row, prev))
        cands = ((0, row), (1, sub), (2, up))
        ft, data = min(cands, key=lambda t: sum(map(ab, t[1])))
        out.append(ft)
        out += data
        prev = row

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ctype, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(out), 9)) + chunk(b'IEND', b''))


def write_png(path, img):
    data = png_bytes(img)
    with open(path, 'wb') as f:
        f.write(data)
    return len(data)


def downsample(img, f):
    """Box filter by an integer factor."""
    if f == 1:
        return img
    w, h = img.w // f, img.h // f
    o = Img(w, h, img.ch)
    inv = 1.0 / (f * f)
    for c in range(img.ch):
        src, dst = img.p[c], o.p[c]
        W = img.w
        for y in range(h):
            acc = [0.0] * w
            for dy in range(f):
                base = (y * f + dy) * W
                r = src[base:base + W]
                for dx in range(f):
                    s = r[dx::f]
                    for x in range(w):
                        acc[x] += s[x]
            dst[y * w:(y + 1) * w] = array('f', [a * inv for a in acc])
    return o


def flat(size, col):
    return Img(size, size, len(col), col)


# =====================================================================================================
# deterministic value noise
# =====================================================================================================
def _h(ix, iy, iz, seed):
    n = (ix * 374761393 + iy * 668265263 + iz * 1440662683 + seed * 2246822519) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) * (1.0 / 65535.0)


def vnoise2(x, y, seed=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = _h(ix, iy, 0, seed); b = _h(ix + 1, iy, 0, seed)
    c = _h(ix, iy + 1, 0, seed); d = _h(ix + 1, iy + 1, 0, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def vnoise3(x, y, z, seed=0):
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz)
    r = 0.0
    for dz, wz in ((0, 1 - fz), (1, fz)):
        a = _h(ix, iy, iz + dz, seed); b = _h(ix + 1, iy, iz + dz, seed)
        c = _h(ix, iy + 1, iz + dz, seed); d = _h(ix + 1, iy + 1, iz + dz, seed)
        r += ((a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy) * wz
    return r


def fbm2(x, y, seed=0, octaves=3):
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        s += vnoise2(x, y, seed + o * 17) * a
        t += a; a *= 0.5; x *= 2.03; y *= 2.03
    return s / t


def fbm3(x, y, z, seed=0, octaves=3):
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        s += vnoise3(x, y, z, seed + o * 17) * a
        t += a; a *= 0.5; x *= 2.03; y *= 2.03; z *= 2.03
    return s / t


def smooth(e0, e1, x):
    if x <= e0:
        return 0.0
    if x >= e1:
        return 1.0
    t = (x - e0) / (e1 - e0)
    return t * t * (3 - 2 * t)


def lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


# =====================================================================================================
# geometry: paint faces of all models in one model space (forester.p3d frame)
# =====================================================================================================
class Tri:
    __slots__ = ('uv', 'P', 'N', 'obj', 'tag')

    def __init__(self, uv, P, N, obj, tag):
        self.uv, self.P, self.N, self.obj, self.tag = uv, P, N, obj, tag


def _face_tris(L, f, off):
    vs = f['verts'][:f['nv']]
    pts = [tuple(L.pts[v[0]][k] + off[k] for k in range(3)) for v in vs]
    uvs = [(v[2], v[3]) for v in vs]
    nrm = [L.normals[v[1]] if v[1] < len(L.normals) else (0.0, 1.0, 0.0) for v in vs]
    n = [sum(q[k] for q in nrm) for k in range(3)]
    ln = -(math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0)     # MLOD stores normals pointing INWARDS
    n = (n[0] / ln, n[1] / ln, n[2] / ln)
    out = [((uvs[0], uvs[1], uvs[2]), (pts[0], pts[1], pts[2]), n)]
    if len(vs) == 4:
        out.append(((uvs[0], uvs[2], uvs[3]), (pts[0], pts[2], pts[3]), n))
    return out


def _boundary_segments(L, faces, off):
    """Edges used by exactly one face (welded by rounded position), as world segments."""
    cnt = {}
    key = {}
    for fi in faces:
        f = L.faces[fi]
        vs = f['verts'][:f['nv']]
        ks = []
        for v in vs:
            p = L.pts[v[0]]
            k = (round(p[0] + off[0], 4), round(p[1] + off[1], 4), round(p[2] + off[2], 4))
            ks.append(k)
        for i in range(len(ks)):
            a, b = ks[i], ks[(i + 1) % len(ks)]
            if a == b:
                continue
            e = (a, b) if a < b else (b, a)
            cnt[e] = cnt.get(e, 0) + 1
    return [e for e, c in cnt.items() if c == 1]


def proxy_origin(L, name):
    import mlod
    fs = mlod.sel_faces(L, name)
    if not fs:
        return None
    f = L.faces[fs[0]]
    p = L.pts[f['verts'][0][0]]
    p1 = L.pts[f['verts'][2][0]]
    return (p[0], p[1], p[2]), (p1[0] - p[0], p1[1] - p[1], p1[2] - p[2])


def _is_grille(P):
    """The grille mesh = the many tiny triangles between the headlights (the frame has large ones)."""
    c = [(P[0][k] + P[1][k] + P[2][k]) / 3.0 for k in range(3)]
    if not (c[2] < -3.3 and abs(c[0]) < 0.66 and 1.10 < c[1] < 1.45):
        return False
    e1 = [P[1][k] - P[0][k] for k in range(3)]
    e2 = [P[2][k] - P[0][k] for k in range(3)]
    cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
    return 0.5 * math.sqrt(cr[0] ** 2 + cr[1] ** 2 + cr[2] ** 2) < 0.0015


ITEMS = ['door_1_1', 'door_2_1', 'door_1_2', 'door_2_2', 'hood', 'trunk']


def _reversed_twins(L, faces):
    """Faces whose point indices are the reversed cycle of an EARLIER face (the inner-shell twins) -> set."""
    seen, out = set(), set()
    for fi in faces:
        ids = tuple(v[0] for v in L.faces[fi]['verts'][:L.faces[fi]['nv']])
        rv = tuple(reversed(ids))
        if min(rv[j:] + rv[:j] for j in range(len(rv))) in seen:
            out.add(fi)
        else:
            seen.add(min(ids[j:] + ids[:j] for j in range(len(ids))))
    return out


def interior_classes(L, faces):
    """Classify the interior mesh by welded connected components (bounding boxes, model units):
         seat    : tall component (y range >= 1.2, top < 2.0) ~1 m deep, 0.6..3 m wide (front seats, rear bench)
                   or a headrest (y 1.9..2.3, 150..250 faces)
         steer   : steering wheel + column (0.6..0.9 wide, < 0.45 deep, > 0.5 tall, above y 1.1)
       -> {face index: 'seat' | 'steer'}; faces of every other component are left to the per-texel rules."""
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
        r = find(ks[0])
        for k in ks[1:]:
            par[find(k)] = r
    comp = {}
    for fi in faces:
        comp.setdefault(find(key[fi]), []).append(fi)
    out = {}
    for l in comp.values():
        pts = [L.pts[v[0]] for fi in l for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        w = [hi[k] - lo[k] for k in range(3)]
        cls = None
        if 0.6 < w[0] < 3.0 and 0.8 < w[2] < 1.2 and w[1] >= 1.2 and hi[1] < 2.0:
            cls = 'seat'
        elif 1.9 < lo[1] and hi[1] < 2.3 and 150 <= len(l) <= 250 and w[0] > 0.3:
            cls = 'seat'
        elif 0.6 < w[0] < 0.9 and w[2] < 0.45 and w[1] > 0.5 and lo[1] > 1.1 and len(l) > 500:
            cls = 'steer'
        if cls:
            for fi in l:
                out[fi] = cls
    return out


def load_scene():
    """Returns dict with paint tris, all tris for preview render, gap + seal segments, wheel data."""
    import mlod
    body_path = os.path.join(VEH, 'forester.p3d')
    if not os.path.exists(body_path):
        return None
    lods = mlod.parse(body_path)
    B = lods[0]
    # every threshold in this file (gaps, seals, belt line, lamp zones, interior classifier, tyre/rim radii) is in PRE-SCALE
    # model units. The committed models are scaled to real size (build_assets.py SCALE 0.5586): baking from them silently
    # produces wrong maps. Bake from an unscaled build instead (UVs are identical).
    _ys = sorted(pt[1] for pt in B.pts)              # 98th percentile: proxy triangles are NOT scaled and stick out
    _ymax = _ys[int(len(_ys) * 0.98)] if _ys else 0.0
    if _ymax < 2.0:
        sys.exit('texgen: %s looks real-size scaled (top y %.2f m < 2.0). Build unscaled models and point texgen at them:\n'
                 '  SUG_NO_SCALE=1 python3 -I scripts/mlod-tools/build_assets.py scripts/mlod-tools/fbx_data.json <tmp>\n'
                 '  SUG_TEXGEN_VEH=<tmp> python3 -I scripts/mlod-tools/texgen.py <out> ...' % (body_path, _ymax))
    zones = {}
    for z in LAMP_ZONES:
        for fi in mlod.sel_faces(B, z):
            zones[fi] = z
    objs = [('body', B, (0.0, 0.0, 0.0), list(range(len(B.faces))))]
    for k in ITEMS:
        po = proxy_origin(B, 'proxy:\\SUG_Forester\\vehicles\\forester_%s.001' % k)
        p = os.path.join(VEH, 'forester_%s.p3d' % k)
        if po is None or not os.path.exists(p):
            print('  warning: item %s not found, skipped' % k)
            continue
        L = mlod.parse(p)[0]
        objs.append((k, L, po[0], list(range(len(L.faces)))))
    paint, render, gaps, seals = [], [], [], []
    chassis, interior, glass_t, occl = [], [], [], []
    for name, L, off, faces in objs:
        # the headlight reflector bowls (build_assets V2) are chassis-material faces with a procedural colour texture and no UV:
        # they must not enter any atlas bake (zero-area UV islands) nor the panel-gap edge list (their open rim is no panel gap)
        real = [fi for fi in faces if L.faces[fi]['tex'] and not (L.faces[fi]['tex'].startswith('#(') and 'forester_chassis' in L.faces[fi]['mat'])]
        # interior workstream: reversed twins (inner shells, build_assets I1/I2) carry the same UVs as their originals ->
        # left out of every bake, edge list and preview (a twin would turn each panel-gap edge into a shared edge)
        tw = _reversed_twins(L, real)
        real = [fi for fi in real if fi not in tw]
        icls, dash = {}, set()
        if name == 'body':
            icls = interior_classes(L, [fi for fi in real if 'interior' in L.faces[fi]['mat']])
            dash = set(mlod.sel_faces(L, 'light_dashboard'))
        # door cards / closing panels (door-card UV region) are no panels: their outlines are no panel gaps
        gaps += _boundary_segments(L, [fi for fi in real if not ('forester_interior' in L.faces[fi]['mat'] and
                                                                 all(DCL.in_region(v[2], v[3]) for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]))], off)
        glass = [fi for fi in real if 'glass' in L.faces[fi]['mat']]
        seals += _boundary_segments(L, glass, off)
        for fi in real:
            f = L.faces[fi]
            mat = f['mat'].split('\\')[-1].replace('.rvmat', '')
            tag = zones.get(fi) if name == 'body' else None
            itag = None
            if mat == 'forester_interior':
                itag = 'cluster' if fi in dash else icls.get(fi)
            in_dc = mat == 'forester_interior' and all(DCL.in_region(v[2], v[3]) for v in f['verts'][:f['nv']])
            for uv, P, n in _face_tris(L, f, off):
                if in_dc:                   # door cards / closing panels: painted procedurally in UV space (doorcard_*)
                    t = Tri(uv, P, n, name, None)
                    render.append((mat, t))
                    occl.append(t)
                    continue
                if tag in ('light_left', 'light_right') and (n[2] > -0.4 or (P[0][1] + P[1][1] + P[2][1]) / 3.0 < 1.15):
                    tag = None          # the zone box also catches bumper top + bezel: lens = forward faces above y 1.15
                if name == 'body' and tag is None and _is_grille(P):
                    tag = 'grille'
                t = Tri(uv, P, n, name, tag)
                render.append((mat, t))
                if mat == 'forester_paint':
                    paint.append(t)
                elif mat == 'forester_chassis':
                    chassis.append(t)
                elif mat == 'forester_interior':
                    t.tag = itag
                    occl.append(t)
                    # only faces on the interior atlas itself: the dial faces (forester_gauges_co, own planar UVs over the
                    # whole 0..1 square) and the needles (procedural colour) share the material but not the texture;
                    # baking them overwrote the seats/dashboard with four dial-sized discs (interior workstream fix)
                    if f['tex'].lower().endswith('forester_interior_co.paa'):
                        interior.append(t)
                elif mat == 'forester_glass':
                    glass_t.append(t)
                if name.startswith('door') and mat in ('forester_paint', 'forester_glass'):
                    occl.append(t)         # door skins close the cabin sides for the ambient-shadow rays
    # wheels
    wheel = None
    wp = os.path.join(VEH, 'forester_wheel.p3d')
    if os.path.exists(wp):
        W = mlod.parse(wp)[0]
        wtris = []
        for f in W.faces:
            mat = f['mat'].split('\\')[-1].replace('.rvmat', '')
            for uv, P, n in _face_tris(W, f, (0.0, 0.0, 0.0)):
                wtris.append((mat, Tri(uv, P, n, 'wheel', None)))
        wheel = wtris
        for i in range(1, 5):
            po = proxy_origin(B, 'proxy:\\SUG_Forester\\vehicles\\forester_wheel.%03d' % i)
            if po is None:
                continue
            (ox, oy, oz), dr = po
            flip = dr[2] < 0           # proxy rotated 180 deg about Y
            for mat, t in wtris:
                P = tuple(((-p[0] if flip else p[0]) + ox, p[1] + oy, (-p[2] if flip else p[2]) + oz) for p in t.P)
                n = (-t.N[0], t.N[1], -t.N[2]) if flip else t.N
                render.append((mat, Tri(t.uv, P, n, 'wheel', None)))
    return dict(paint=paint, render=render, gaps=gaps, seals=seals, wheel=wheel,
                chassis=chassis, interior=interior, glass=glass_t, occluders=occl)


# =====================================================================================================
# UV-space baking: G-buffer with interpolated model position per texel
# =====================================================================================================
class SegGrid:
    def __init__(self, segs, cell):
        self.cell = cell
        self.segs = segs
        self.g = {}
        for i, (a, b) in enumerate(segs):
            lo = [math.floor(min(a[k], b[k]) / cell) for k in range(3)]
            hi = [math.floor(max(a[k], b[k]) / cell) for k in range(3)]
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        self.g.setdefault((x, y, z), []).append(i)

    def near(self, P, r):
        lo = [math.floor((min(p[k] for p in P) - r) / self.cell) for k in range(3)]
        hi = [math.floor((max(p[k] for p in P) + r) / self.cell) for k in range(3)]
        ids = set()
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    ids.update(self.g.get((x, y, z), ()))
        out = []
        for i in sorted(ids):
            a, b = self.segs[i]
            d = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            dd = d[0] * d[0] + d[1] * d[1] + d[2] * d[2]
            out.append((a[0], a[1], a[2], d[0], d[1], d[2], 1.0 / dd if dd > 0 else 0.0))
        return out


def _segdist(x, y, z, segs):
    best = 1e9
    for ax, ay, az, dx, dy, dz, inv in segs:
        px, py, pz = x - ax, y - ay, z - az
        t = (px * dx + py * dy + pz * dz) * inv
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        qx, qy, qz = px - dx * t, py - dy * t, pz - dz * t
        d = qx * qx + qy * qy + qz * qz
        if d < best:
            best = d
    return math.sqrt(best)


class GBuf:
    CH = ('x', 'y', 'z', 'nx', 'ny', 'nz', 'gap', 'seal', 'tag')

    def __init__(self, N):
        self.N = N
        n = N * N
        for c in self.CH:
            setattr(self, c, array('f', [0.0]) * n)
        self.mask = bytearray(n)       # 0 empty, 1 rasterised, 2 dilated


def bake(tris, N, gaps=None, seals=None, tagmap=None, stats=None, seal_reach=SEAL_R * 2):
    """Rasterise tris into an N x N G-buffer (pixel centres, v down = row)."""
    G = GBuf(N)
    gg = SegGrid(gaps, 0.06) if gaps else None
    sg = SegGrid(seals, 0.06) if seals else None
    GR = GAP_R + GAP_FADE
    X, Y, Z, NX, NY, NZ, GAP, SEAL, TAG, M = G.x, G.y, G.z, G.nx, G.ny, G.nz, G.gap, G.seal, G.tag, G.mask
    tagmap = tagmap or {}
    overlap = {}                      # (object a, object b) -> texels that got two different surfaces
    objs = sorted(set(t.obj for t in tris))
    oid = {o: k for k, o in enumerate(objs)}
    owner = bytearray(N * N)
    covered = 0
    uv_area = 0.0
    w_area = 0.0
    for ti, t in enumerate(tris):
        (u0, v0), (u1, v1), (u2, v2) = t.uv
        x0, y0, x1, y1, x2, y2 = u0 * N, v0 * N, u1 * N, v1 * N, u2 * N, v2 * N
        A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        P0, P1, P2 = t.P
        e1 = (P1[0] - P0[0], P1[1] - P0[1], P1[2] - P0[2]); e2 = (P2[0] - P0[0], P2[1] - P0[1], P2[2] - P0[2])
        cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        w_area += 0.5 * math.sqrt(cr[0] ** 2 + cr[1] ** 2 + cr[2] ** 2)
        uv_area += 0.5 * abs(A) / (N * N)
        if abs(A) < 1e-9:
            continue
        inv = 1.0 / A
        gs = gg.near(t.P, GR) if gg else []
        ss = sg.near(t.P, seal_reach) if sg else []
        tg = float(tagmap.get(t.tag, 0))
        nx, ny, nz = t.N
        ob = oid[t.obj]
        ymin = max(0, math.ceil(min(y0, y1, y2) - 0.5))
        ymax = min(N - 1, math.floor(max(y0, y1, y2) - 0.5))
        bxl = min(x0, x1, x2); bxh = max(x0, x1, x2)
        a1 = (y2 - y0) * inv
        a2 = -(y1 - y0) * inv
        a0 = -a1 - a2
        for py in range(ymin, ymax + 1):
            cy = py + 0.5
            b1 = (-x0 * (y2 - y0) - (x2 - x0) * (cy - y0)) * inv
            b2 = ((x1 - x0) * (cy - y0) + x0 * (y1 - y0)) * inv
            b0 = 1.0 - b1 - b2
            lo, hi = bxl, bxh
            for a, b in ((a0, b0), (a1, b1), (a2, b2)):
                if a > 1e-12:
                    lo = max(lo, -b / a)
                elif a < -1e-12:
                    hi = min(hi, -b / a)
                elif b < 0:
                    hi = lo - 1
            pxs = max(0, math.ceil(lo - 0.5))
            pxe = min(N - 1, math.floor(hi - 0.5))
            row = py * N
            for px in range(pxs, pxe + 1):
                cx = px + 0.5
                w1 = a1 * cx + b1; w2 = a2 * cx + b2; w0 = 1.0 - w1 - w2
                x = w0 * P0[0] + w1 * P1[0] + w2 * P2[0]
                y = w0 * P0[1] + w1 * P1[1] + w2 * P2[1]
                z = w0 * P0[2] + w1 * P1[2] + w2 * P2[2]
                i = row + px
                if M[i]:
                    if abs(X[i] - x) + abs(Y[i] - y) + abs(Z[i] - z) > 0.05:
                        k = tuple(sorted((objs[owner[i]], t.obj)))
                        overlap[k] = overlap.get(k, 0) + 1
                else:
                    covered += 1
                M[i] = 1
                X[i] = x; Y[i] = y; Z[i] = z
                NX[i] = nx; NY[i] = ny; NZ[i] = nz
                TAG[i] = tg
                GAP[i] = _segdist(x, y, z, gs) if gs else 1.0
                SEAL[i] = _segdist(x, y, z, ss) if ss else 1.0
                owner[i] = ob
    if stats is not None:
        stats.update(covered=covered, coverage=covered / float(N * N), overlap=overlap,
                     uv_area=uv_area, world_area=w_area,
                     texel=math.sqrt(w_area / max(1e-9, uv_area)) / N)
    return G


def dilate(G, passes):
    """Grow rasterised islands by `passes` texels (copies the neighbour's attributes) - mip/bilinear padding."""
    N = G.N
    M = G.mask
    chans = [getattr(G, c) for c in G.CH]
    front = []
    for i in range(N * N):
        if not M[i]:
            x = i % N
            if (x > 0 and M[i - 1]) or (x < N - 1 and M[i + 1]) or (i >= N and M[i - N]) or (i < N * N - N and M[i + N]):
                front.append(i)
    for _ in range(passes):
        new = []
        src = []
        for i in front:
            if M[i]:
                continue
            x = i % N
            for j in ((i - 1) if x > 0 else -1, (i + 1) if x < N - 1 else -1, i - N, i + N):
                if 0 <= j < N * N and M[j] and M[j] != 3:
                    src.append((i, j))
                    break
        for i, j in src:
            for c in chans:
                c[i] = c[j]
            M[i] = 3                      # mark as written this pass (not used as source yet)
        for i, j in src:
            M[i] = 2
            x = i % N
            for k in ((i - 1) if x > 0 else -1, (i + 1) if x < N - 1 else -1, i - N, i + N):
                if 0 <= k < N * N and not M[k]:
                    new.append(k)
        front = new


# =====================================================================================================
# paint: colour / smdi / nohq / damage / destruct from the G-buffer
# =====================================================================================================
GRILLE_COL = (40, 42, 45)
TAG_COL = dict(LAMP_ZONES, grille=GRILLE_COL)
TAG_IDS = {name: i + 1 for i, name in enumerate(sorted(TAG_COL))}
TAG_BY_ID = {i: name for name, i in TAG_IDS.items()}
# (specular, glossiness) for the smdi of tagged areas
TAG_SPEC = {name: (255.0, 245.0) for name in LAMP_ZONES}
TAG_SPEC['grille'] = (90.0, 90.0)
SEAL_COL = (20, 20, 22)
GAP_COL = (12, 12, 13)


def scheme_cols(scheme):
    up, lo = SCHEMES[scheme]
    cu = COLORS[up][1]
    cl = COLORS[lo][1] if lo else cu
    # visual fix: the factory sRGB values (light silver 176,179,181) clipped to white under the DayZ sun; scale them down
    # (paint_gloss.ALBEDO) - lamp colours, gaps and seals are painted after this and are not scaled
    k = paint_gloss.ALBEDO
    return tuple(c * k for c in cu), tuple(c * k for c in cl)


def _paint_layers(G, i):
    """-> (lower-body weight, gap weight (0..1 dark), soft gap shading, seal weight, lamp id)"""
    y = G.y[i]
    lw = 1.0 - smooth(BELT_Y - BELT_SOFT, BELT_Y + BELT_SOFT, y)
    g = G.gap[i]
    gw = 1.0 - smooth(GAP_R * 0.6, GAP_R, g)                     # the gap itself
    sh = (1.0 - smooth(GAP_R, GAP_R + GAP_FADE, g)) * 0.35       # soft shading next to it
    sw = 1.0 - smooth(SEAL_R * 0.85, SEAL_R, G.seal[i])
    return lw, gw, sh, sw, int(G.tag[i] + 0.5)


UNDERBODY_COL = (38, 37, 39)


def _underbody(G, i):
    """0..1: paint-atlas faces that look down (normal y < -0.55) and sit low (below y 0.9) = underbody, arches."""
    return smooth(0.55, 0.85, -G.ny[i]) * (1.0 - smooth(0.80, 0.95, G.y[i]))


def paint_co(G, scheme):
    N = G.N
    cu, cl = scheme_cols(scheme)
    img = Img(N, N, 3, cu)
    R, Gc, Bc = img.p
    M = G.mask
    for i in range(N * N):
        if not M[i]:
            continue
        lw, gw, sh, sw, lamp = _paint_layers(G, i)
        c = lerp3(cu, cl, lw) if lw > 0.0 else cu
        if lamp:
            c = TAG_COL[TAG_BY_ID[lamp]]
        # road grime towards the sills / bumper bottoms, slightly darker faces looking down
        y = G.y[i]
        k = 1.0 - 0.10 * (1.0 - smooth(0.45, 0.85, y)) - 0.08 * max(0.0, -G.ny[i])
        k *= 1.0 - sh
        c = (c[0] * k, c[1] * k, c[2] * k)
        ub = _underbody(G, i)
        if ub > 0.0:                                     # underbody / arches: dark undercoat, grimier with noise
            n = fbm3(G.x[i] * 6.0, G.y[i] * 6.0, G.z[i] * 6.0, 113, 2)
            c = lerp3(c, _scale(UNDERBODY_COL, 0.75 + 0.5 * n), 0.85 * ub)
        if sw > 0.0:
            c = lerp3(c, SEAL_COL, sw)
        if gw > 0.0:
            c = lerp3(c, GAP_COL, gw)
        R[i], Gc[i], Bc[i] = c
    return img


GLOSS = paint_gloss.PRESETS[PAINT_GLOSS]


def paint_smdi(G):
    """R unused (white), G = specular intensity, B = glossiness (specular power multiplier); body values = GLOSS preset."""
    N = G.N
    img = Img(N, N, 3, (255, GLOSS['smdi_g'], GLOSS['smdi_b']))
    _, Sg, Sb = img.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        lw, gw, sh, sw, lamp = _paint_layers(G, i)
        s, g = GLOSS['smdi_g'], GLOSS['smdi_b']                 # paint_gloss preset (was 200 / 190)
        if lamp:
            s, g = TAG_SPEC[TAG_BY_ID[lamp]]
        s *= 1.0 - 0.25 * (1.0 - smooth(0.45, 0.85, G.y[i]))     # dusty sills
        ub = _underbody(G, i)
        s *= 1.0 - 0.5 * ub                                       # matt undercoat
        g *= 1.0 - 0.5 * ub
        rub = max(gw, sw)
        s = s + (35.0 - s) * rub
        g = g + (50.0 - g) * rub
        Sg[i] = s; Sb[i] = g
    return img


def height_to_nohq(H, N, mask, strength):
    img = Img(N, N, 3, (128, 128, 255))
    R, Gc, Bc = img.p
    for i in range(N * N):
        if not mask[i]:
            continue
        x = i % N
        y = i // N
        hl = H[i - 1] if x > 0 and mask[i - 1] else H[i]
        hr = H[i + 1] if x < N - 1 and mask[i + 1] else H[i]
        hu = H[i - N] if y > 0 and mask[i - N] else H[i]
        hd = H[i + N] if y < N - 1 and mask[i + N] else H[i]
        dx = (hr - hl) * strength
        dy = (hd - hu) * strength
        if dx == 0.0 and dy == 0.0:
            continue
        l = math.sqrt(dx * dx + dy * dy + 1.0)
        R[i] = (-dx / l * 0.5 + 0.5) * 255.0
        Gc[i] = (-dy / l * 0.5 + 0.5) * 255.0
        Bc[i] = (1.0 / l * 0.5 + 0.5) * 255.0
    return img


def paint_nohq(G):
    N = G.N
    H = array('f', [0.0]) * (N * N)
    for i in range(N * N):
        if not G.mask[i]:
            continue
        g = G.gap[i]
        if g < GAP_R + 0.012:
            H[i] = -(1.0 - smooth(GAP_R * 0.5, GAP_R + 0.012, g))
    return height_to_nohq(H, N, G.mask, 0.9)


def paint_damage_co(G, scheme):
    """Same layout as the clean paint: dirt, horizontal scratches down to primer/metal, rust at the sills/gaps."""
    N = G.N
    base = paint_co(G, scheme)
    R, Gc, Bc = base.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        c = (R[i] * 0.86, Gc[i] * 0.85, Bc[i] * 0.82)          # dull, dusty
        sc = vnoise3(x * 3.0, y * 90.0, z * 3.0, 7)              # long horizontal scratches
        if sc > 0.80:
            c = lerp3(c, (150, 150, 146) if sc > 0.88 else (118, 116, 110), min(1.0, (sc - 0.80) * 14.0))
        rust = fbm3(x * 4.0, y * 4.0, z * 4.0, 11, 3)
        low = 1.0 - smooth(0.55, 1.0, y)
        edge = 1.0 - smooth(GAP_R, GAP_R + 0.05, G.gap[i])
        r = rust + 0.30 * low + 0.25 * edge
        if r > 0.78:
            c = lerp3(c, (96, 52, 28), min(1.0, (r - 0.78) * 6.0))
        dent = fbm3(x * 1.5, y * 1.5, z * 1.5, 23, 2)
        k = 0.92 + 0.16 * dent
        R[i], Gc[i], Bc[i] = c[0] * k, c[1] * k, c[2] * k
    return base


def paint_destruct_co(G):
    """Burnt-out shell: soot, heat-coloured metal and rust, traces of paint."""
    N = G.N
    img = Img(N, N, 3, (46, 40, 36))
    R, Gc, Bc = img.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        n = fbm3(x * 3.0, y * 3.0, z * 3.0, 31, 4)
        m = fbm3(x * 9.0, y * 9.0, z * 9.0, 37, 2)
        c = lerp3((34, 31, 29), (104, 58, 34), smooth(0.35, 0.75, n))         # soot -> rust
        c = lerp3(c, (122, 116, 108), smooth(0.70, 0.85, m) * 0.6)             # grey ash / bare metal
        if G.gap[i] < GAP_R:
            c = (c[0] * 0.5, c[1] * 0.5, c[2] * 0.5)
        R[i], Gc[i], Bc[i] = c
    return img


# =====================================================================================================
# wheel: tyre + rim baked from forester_wheel.p3d (local frame: axle = X, outer face towards -X)
# =====================================================================================================
TYRE_R = 0.589          # tyre radius the tread/sidewall/rim thresholds below were written for (FBX wheel)
WHEEL_RK = [1.0]        # measured tyre radius / TYRE_R (build_assets stretches the wheel radially to 0.6332); set by wheel_gbuf


def _wheel_rk(S):
    rs = [math.hypot(v[1], v[2]) for m, t in S['wheel'] if m == 'forester_tyre' for v in t.P]
    return (max(rs) / TYRE_R) if rs else 1.0


def _tread(x, th):
    """tread height (0 block, -1 groove) for lateral x (-0.2..0.2) and angle th."""
    s = x / 0.2
    a = abs(s)
    if 0.30 < a < 0.38 or a < 0.03:
        return -1.0                                     # circumferential grooves
    ph = th / (2 * math.pi) * 58.0
    if a >= 0.38:
        ph += 0.5 if s > 0 else 0.25
        ph += a * 0.6                                   # slanted shoulder slots
        w = 0.20
    else:
        ph += a * 1.2
        w = 0.14
    f = ph - math.floor(ph)
    return -1.0 if f < w else 0.0


def wheel_gbuf(S, mat, N):
    tris = [t for m, t in S['wheel'] if m == mat]
    WHEEL_RK[0] = _wheel_rk(S)
    G = bake(tris, N)
    dilate(G, 4)
    return G


def bake_wheels(S, save):
    """tyre + rim maps (silver and the black rim variant) from forester_wheel.p3d."""
    print('baking wheel ...')
    Gt = wheel_gbuf(S, 'forester_tyre', 1024)
    co, nohq, smdi = tyre_textures(Gt)
    save('forester_tyre_co', co)
    save('forester_tyre_nohq', nohq)
    save('forester_tyre_smdi', downsample(smdi, 2))
    Gr = wheel_gbuf(S, 'forester_rim', 512)
    co, nohq, smdi = rim_textures(Gr)
    save('forester_rim_co', co)
    save('forester_rim_nohq', downsample(nohq, 4))
    save('forester_rim_smdi', smdi)
    co, _, smdi = rim_textures(Gr, 'black')           # black variant: same UVs, shares forester_rim_nohq
    save('forester_rim_black_co', co)
    save('forester_rim_black_smdi', smdi)


def tyre_textures(G):
    N = G.N
    co = Img(N, N, 3, (30, 30, 31))
    H = array('f', [0.0]) * (N * N)
    R, Gc, Bc = co.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        r = math.sqrt(y * y + z * z) / WHEEL_RK[0]
        th = math.atan2(z, y)
        n = fbm2(th * 40.0, x * 40.0, 3, 2)
        if abs(G.nx[i]) < 0.6 and r > TYRE_R - 0.06:          # tread
            h = _tread(x, th)
            c = 22.0 if h < 0 else 36.0 + 6.0 * n
            H[i] = h
            R[i] = c; Gc[i] = c; Bc[i] = c * 1.03
        else:                                                   # sidewall
            band = 1.0 - smooth(0.004, 0.010, abs(r - 0.52))
            c = 31.0 + 4.0 * n + 8.0 * band
            H[i] = 0.4 * band
            R[i] = c; Gc[i] = c; Bc[i] = c * 1.02
    nohq = height_to_nohq(H, N, G.mask, 1.4)
    smdi = Img(N, N, 3, (255, 40, 40))
    for i in range(N * N):
        if G.mask[i] and H[i] < -0.5:
            smdi.p[1][i] = 20.0; smdi.p[2][i] = 25.0
    return co, nohq, smdi


# rim colour schemes: (outer face, deep barrel, centre cap, lug nuts, smdi spec face/deep, gloss face/deep)
# 'silver' = the original alloy (byte-identical to the textures before the black variant); 'black' = gloss-black alloy
# (owner request after kit 4: extra item SUG_Forester_Wheel_Black -> forester_rim_black_co / _smdi, nohq shared)
RIM_SCHEMES = {
    'silver': dict(face=(184, 188, 194), deep=(62, 64, 68), cap=(150, 153, 158), nut=(96, 98, 102), bg=(176, 180, 186),
                   spec=(190.0, 120.0), gloss=(170.0, 90.0)),
    'black':  dict(face=(24, 24, 26), deep=(10, 10, 11), cap=(38, 38, 41), nut=(150, 153, 158), bg=(22, 22, 24),
                   spec=(150.0, 100.0), gloss=(200.0, 120.0)),
}


def rim_textures(G, scheme='silver'):
    N = G.N
    sc = RIM_SCHEMES[scheme]
    co = Img(N, N, 3, sc['bg'])
    smdi = Img(N, N, 3, (255, 190, 170))
    R, Gc, Bc = co.p
    xs = [G.x[i] for i in range(N * N) if G.mask[i] == 1]
    x0 = min(xs) if xs else -0.2
    lugs = [(0.105 * math.cos(2 * math.pi * k / 5), 0.105 * math.sin(2 * math.pi * k / 5)) for k in range(5)]
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        y, z = y / WHEEL_RK[0], z / WHEEL_RK[0]
        r = math.sqrt(y * y + z * z)
        depth = smooth(x0 + 0.04, x0 + 0.22, x)                # 0 at the outer face, 1 deep in the barrel
        c = lerp3(sc['face'], sc['deep'], depth * 0.85)
        s, g = sc['spec'][0] - sc['spec'][1] * depth, sc['gloss'][0] - sc['gloss'][1] * depth
        if r < 0.065 and depth < 0.5:                           # centre cap
            c = sc['cap']
        for ly, lz in lugs:                                     # lug nuts
            if (y - ly) ** 2 + (z - lz) ** 2 < 0.018 ** 2 and depth < 0.6:
                c = sc['nut']; s, g = 120.0, 140.0
        R[i], Gc[i], Bc[i] = c
        smdi.p[1][i] = s; smdi.p[2][i] = g
    nohq = flat(N, (128, 128, 255))
    return co, nohq, smdi


# =====================================================================================================
# chassis (exhaust), interior and glass: baked by position/normal from the real UV set 0
# =====================================================================================================
def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _scale(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


# ---- chassis = exhaust system (pipe z 1.5..2.95, muffler 2.95..3.65, tail pipe 3.65..4.1) -------------
EXH_MUFFLER = (2.95, 3.65)
EXH_SEAMS = (2.97, 3.63)
GROUND_Y = 0.30            # lowest point of the exhaust: darkest grime here
EXH_TOP_Y = 0.60


def _exhaust_point(G, i):
    """-> (base colour, rust weight, soot weight, seam weight, grime factor)"""
    x, y, z = G.x[i], G.y[i], G.z[i]
    if EXH_MUFFLER[0] <= z <= EXH_MUFFLER[1]:
        base = (126, 122, 116)                     # aluminised steel
    elif z > EXH_MUFFLER[1]:
        base = (78, 70, 64)                        # tail pipe: oxidised, darker
    else:
        base = (86, 78, 70)                        # pipe
    low = 1.0 - smooth(GROUND_Y, EXH_TOP_Y, y)     # 1 at the bottom of the pipe, 0 at the top
    r = fbm3(x * 7.0, y * 7.0, z * 7.0, 67, 3) + 0.30 * low + 0.12 * smooth(1.5, 3.0, z)
    rust = smooth(0.62, 0.80, r)
    soot = smooth(3.80, 4.10, z)
    seam = max(1.0 - smooth(0.004, 0.012, abs(z - EXH_SEAMS[0])), 1.0 - smooth(0.004, 0.012, abs(z - EXH_SEAMS[1])))
    grime = 1.0 - 0.38 * low
    return base, rust, soot, seam, grime


def chassis_textures(G, burnt=False):
    """-> (colour, normal map, smdi, height) of the exhaust. burnt = _destruct_co."""
    N = G.N
    co = Img(N, N, 3, (60, 56, 52))
    smdi = Img(N, N, 3, (255, 70, 60))
    H = array('f', [0.0]) * (N * N)
    R, Gc, Bc = co.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        base, rust, soot, seam, grime = _exhaust_point(G, i)
        n = fbm3(x * 15.0, y * 15.0, z * 15.0, 61, 2)
        c = lerp3(base, (108, 58, 32), rust * 0.85)
        heat = smooth(0.35, 0.8, fbm3(x * 5.0, y * 5.0, z * 5.0, 71, 2)) * (1.0 - rust)
        if EXH_MUFFLER[0] - 0.4 < z < EXH_MUFFLER[0] + 0.15:
            c = lerp3(c, (112, 98, 84), heat * 0.35)          # straw heat tint near the muffler inlet
        c = lerp3(c, (16, 15, 14), soot * 0.9)
        c = lerp3(c, (30, 28, 26), seam * 0.7)
        if burnt:
            c = lerp3(_scale(c, 0.5), (52, 38, 30), 0.55)
            c = lerp3(c, (22, 20, 19), smooth(0.45, 0.75, n) * 0.5)
        k = (0.90 + 0.20 * n) * grime
        R[i], Gc[i], Bc[i] = c[0] * k, c[1] * k, c[2] * k
        H[i] = -0.9 * seam + 0.35 * (n - 0.5) + 0.5 * rust * (fbm3(x * 40.0, y * 40.0, z * 40.0, 73, 1) - 0.5)
        s = 130.0 - 85.0 * rust - 70.0 * soot - 40.0 * seam
        g = 95.0 - 55.0 * rust - 45.0 * soot
        if burnt:
            s *= 0.4
            g *= 0.5
        smdi.p[1][i] = max(10.0, s)
        smdi.p[2][i] = max(10.0, g)
    return co, height_to_nohq(H, N, G.mask, 1.2), smdi


# ---- interior ----------------------------------------------------------------------------------------
INT_TAGS = {'seat': 1, 'steer': 2, 'cluster': 3}
INT_COL = {
    'seat': (66, 68, 74),            # charcoal fabric
    'seat_back': (44, 44, 46),       # hard plastic back of the seat backs
    'plastic': (60, 60, 63),         # pillars, door-card areas, trim
    'dashtop': (30, 30, 32),         # dashboard top (darkest, sun-faded slightly lighter)
    'dash': (46, 46, 49),            # dashboard front / centre stack
    'carpet': (38, 38, 40),
    'headliner': (146, 144, 138),    # light grey roof lining
    'steer': (22, 22, 24),           # leather
    'cluster': (14, 14, 16),         # instrument cluster
}
# (specular, glossiness) for the smdi
INT_SPEC = {'seat': (14, 25), 'seat_back': (45, 60), 'plastic': (45, 60), 'dashtop': (50, 55), 'dash': (55, 65),
            'carpet': (10, 20), 'headliner': (8, 15), 'steer': (70, 95), 'cluster': (120, 200)}


def int_class(G, i):
    """Surface class of an interior texel from the component tag, position and normal (see docs/reports/textures.md)."""
    tg = int(G.tag[i] + 0.5)
    y, z, ny, nz = G.y[i], G.z[i], G.ny[i], G.nz[i]
    if tg == INT_TAGS['cluster']:
        return 'cluster'
    if tg == INT_TAGS['steer']:
        return 'steer'
    if tg == INT_TAGS['seat']:
        return 'seat_back' if (nz > 0.55 and y > 1.1) else 'seat'      # rear of the seat back = plastic panel
    if y > 2.0 and ny < -0.5:
        return 'headliner'
    if ny > 0.6 and y < 1.0:
        return 'carpet'
    if z < -0.55 and y > 1.05:
        return 'dashtop' if ny > 0.3 else 'dash'
    return 'plastic'


def _tangent_uv(G, i):
    """Two surface coordinates (model units) chosen by the dominant normal axis - for weave patterns."""
    ax, ay, az = abs(G.nx[i]), abs(G.ny[i]), abs(G.nz[i])
    if ay >= ax and ay >= az:
        return G.x[i], G.z[i]
    if ax >= az:
        return G.z[i], G.y[i]
    return G.x[i], G.y[i]


def _weave(a, b, pitch):
    k = 2.0 * math.pi / pitch
    return math.sin(a * k) * math.sin(b * k)          # -1..1


def interior_co(G):
    N = G.N
    img = Img(N, N, 3, INT_COL['plastic'])
    R, Gc, Bc = img.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        cls = int_class(G, i)
        c = INT_COL[cls]
        m = fbm3(x * 5.0, y * 5.0, z * 5.0, 81, 2) - 0.5              # slow mottling / wear
        k = 1.0 + 0.16 * m
        if cls == 'seat':
            a, b = _tangent_uv(G, i)
            k *= 1.0 + 0.045 * _weave(a, b, 0.02)
            if abs(G.nx[i]) > 0.5:
                k *= 0.84                                            # bolsters darker than the insert
            else:
                k *= 1.0 + 0.05 * math.sin(x * 90.0)                 # fine ribs on the insert
        elif cls == 'carpet':
            k *= 0.92 + 0.16 * _h(int(x * 220), int(y * 220), int(z * 220), 85)
        elif cls == 'headliner':
            k *= 0.96 + 0.08 * _h(int(x * 260), int(y * 260), int(z * 260), 87)
        elif cls == 'dashtop':
            k *= 1.0 + 0.30 * smooth(0.6, 1.0, G.ny[i])               # sun-faded where it faces up
        elif cls == 'steer':
            k *= 0.9 + 0.2 * fbm3(x * 70.0, y * 70.0, z * 70.0, 89, 1)
        elif cls == 'plastic' or cls == 'seat_back' or cls == 'dash':
            k *= 0.94 + 0.12 * fbm3(x * 45.0, y * 45.0, z * 45.0, 83, 1)   # moulded grain
        if cls not in ('cluster', 'headliner'):
            k *= 0.82 + 0.18 * smooth(0.63, 1.10, y)                  # grime / shade in the footwells and low areas
        R[i], Gc[i], Bc[i] = c[0] * k, c[1] * k, c[2] * k
    return img


def interior_nohq_smdi(G):
    N = G.N
    H = array('f', [0.0]) * (N * N)
    smdi = Img(N, N, 3, (255, 30, 45))
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        cls = int_class(G, i)
        if cls == 'seat':
            a, b = _tangent_uv(G, i)
            H[i] = 0.5 * _weave(a, b, 0.04)
        elif cls == 'carpet':
            H[i] = 0.5 * fbm3(x * 60.0, y * 60.0, z * 60.0, 91, 2) - 0.25
        elif cls == 'steer':
            H[i] = 0.6 * fbm3(x * 30.0, y * 30.0, z * 30.0, 93, 2) - 0.3
        elif cls == 'cluster':
            H[i] = 0.0
        else:
            H[i] = 0.4 * fbm3(x * 28.0, y * 28.0, z * 28.0, 95, 2) - 0.2
        s, g = INT_SPEC[cls]
        smdi.p[1][i] = s
        smdi.p[2][i] = g
    return height_to_nohq(H, N, G.mask, 0.5), smdi


# ---- ambient shadow: voxel ray marching -------------------------------------------------------------
AO_CELL = 0.06
AO_STEPS = (0.10, 0.20, 0.35, 0.55)
AO_WEIGHTS = (1.0, 0.75, 0.5, 0.3)


def voxelise(tris, cell=AO_CELL):
    occ = set()
    fl = math.floor
    for t in tris:
        P0, P1, P2 = t.P
        L = max(math.dist(P0, P1), math.dist(P1, P2), math.dist(P0, P2))
        n = max(1, int(L / (cell * 0.6)) + 1)
        for a in range(n + 1):
            for b in range(n + 1 - a):
                u, v = a / n, b / n
                w = 1.0 - u - v
                occ.add((fl((w * P0[0] + u * P1[0] + v * P2[0]) / cell),
                         fl((w * P0[1] + u * P1[1] + v * P2[1]) / cell),
                         fl((w * P0[2] + u * P1[2] + v * P2[2]) / cell)))
    return occ


def _box_blur(img, mask):
    N = img.w
    for c in range(img.ch):
        p = img.p[c]
        h = array('f', [(a + b + d) / 3.0 for a, b, d in zip(p[-1:] + p[:-1], p, p[1:] + p[:1])])
        v = array('f', [(a + b + d) / 3.0 for a, b, d in zip(h[-N:] + h[:-N], h, h[N:] + h[:N])])
        for i in range(N * N):
            if mask[i]:
                p[i] = v[i]


def interior_as(G, occ):
    """Ambient shadow (white = open): 8 rays per texel over the normal hemisphere through the voxelised cabin,
    plus a footwell/low-area darkening. Grey in all channels."""
    N = G.N
    img = Img(N, N, 3, (255, 255, 255))
    out = img.p[0]
    el = math.radians(55.0)
    se, ce = math.sin(el), math.cos(el)
    fl = math.floor
    inv = 1.0 / AO_CELL
    nr = 7
    ring = [(math.cos(2 * math.pi * k / nr), math.sin(2 * math.pi * k / nr)) for k in range(nr)]
    for i in range(N * N):
        if not G.mask[i]:
            continue
        nx, ny, nz = G.nx[i], G.ny[i], G.nz[i]
        px, py, pz = G.x[i], G.y[i], G.z[i]
        if abs(ny) < 0.9:
            t1 = _norm(_cross((0.0, 1.0, 0.0), (nx, ny, nz)))
        else:
            t1 = _norm(_cross((1.0, 0.0, 0.0), (nx, ny, nz)))
        t2 = _cross((nx, ny, nz), t1)
        rot = _h(i % N, i // N, 0, 5) * 2.0 * math.pi
        cr, sr = math.cos(rot), math.sin(rot)
        dirs = [(nx, ny, nz)]
        for cs, sn in ring:
            a, b = cs * cr - sn * sr, cs * sr + sn * cr
            dirs.append(tuple(se * (nx, ny, nz)[k] + ce * (a * t1[k] + b * t2[k]) for k in range(3)))
        hit = 0.0
        for d in dirs:
            for s, w in zip(AO_STEPS, AO_WEIGHTS):
                if (fl((px + d[0] * s) * inv), fl((py + d[1] * s) * inv), fl((pz + d[2] * s) * inv)) in occ:
                    hit += w
                    break
        a = 1.0 - 0.85 * (hit / (nr + 1))
        a *= 0.80 + 0.20 * smooth(0.63, 1.25, py)                       # footwells and low areas
        out[i] = 255.0 * _clamp01(a)
    _box_blur(img, G.mask)
    img.p[1] = array('f', img.p[0])
    img.p[2] = array('f', img.p[0])
    return img


# ---- door cards / closing panels (interior workstream): painted in UV space into doorcard_layout.REGION ------------
DC_CARD_LEN = {'card_front': 1.75, 'card_rear': 1.45}    # model units along the card that one tile width spans (approx.)


def _dc_band(y):
    for name, lo, hi in DCL.CARD_BANDS:
        if lo <= y < hi:
            return name
    return 'lower'


def _dc_texel(tile, fu, fv):
    """-> (rgb, height -1..1, (specular, gloss), ambient 0..1) of the door-card region at tile fraction (fu, fv)."""
    C = DCL.COL
    if tile.startswith('card_'):
        y = DCL.CARD_Y_TOP - fv * (DCL.CARD_Y_TOP - DCL.CARD_Y_BOT)
        a = fu * DC_CARD_LEN[tile]
        band = _dc_band(y)
        c = C[band]
        k = 1.0 + 0.10 * (fbm2(a * 9.0, y * 9.0, 301, 2) - 0.5)
        h = 0.35 * fbm2(a * 60.0, y * 60.0, 303, 2) - 0.17                 # moulded grain
        if band == 'insert':
            w = _weave(a, y, 0.02)
            k *= 1.0 + 0.05 * w
            h = 0.5 * _weave(a, y, 0.04)
            for edge in (1.17, 1.48):                                      # seam + dashed stitching along the insert edges
                d = abs(y - edge)
                if d < 0.005:
                    k *= 0.62
                    h = -0.8
                elif 0.010 < d < 0.0145 and int(a / 0.012) % 2 == 0:
                    k *= 1.22
                    h = 0.4
        elif band == 'kick':
            k *= 0.9 + 0.2 * _h(int(a * 300), int(y * 300), 0, 307)          # scuffs
        elif band == 'cap':
            h *= 0.4
        for edge in (1.735, 0.70):                                         # moulded grooves between the bands
            if abs(y - edge) < 0.004:
                k *= 0.7
                h = -0.7
        if fu < 0.012 or fu > 0.988:                                       # card ends: slightly darker (shut edge)
            k *= 0.85
        amb = 1.0
        if 1.20 < y < 1.27:
            amb = 0.80                                                     # under the armrest
        elif 0.76 < y < 0.96:
            amb = 0.86                                                     # inside / behind the map pocket
        elif y < 0.70:
            amb = 0.85
        amb *= 0.9 + 0.1 * smooth(0.6, 1.2, y)
        sp = DCL.SPEC[band]
        return (c[0] * k, c[1] * k, c[2] * k), h, sp, amb
    if tile == 'grille':
        dx, dy = fu * 2.0 - 1.0, fv * 2.0 - 1.0
        r = math.sqrt(dx * dx + dy * dy)
        if r > 0.86 or r < 0.13:                                           # rim / centre badge: smooth plastic
            c = C['grille']
            k = 1.08 if r > 0.86 else 1.15
            return (c[0] * k, c[1] * k, c[2] * k), (0.6 if r > 0.86 else 0.4), DCL.SPEC['plastic'], 1.0
        p = 0.075                                                          # hexagonal hole pattern
        row = int(math.floor(dy / (p * 0.866) + 0.5))
        off = 0.5 * p if row % 2 else 0.0
        cx = math.floor((dx - off) / p + 0.5) * p + off
        cy = row * p * 0.866
        if math.hypot(dx - cx, dy - cy) < 0.026:
            c = C['grille_hole']
            return c, -1.0, (10, 15), 0.55
        c = C['grille']
        return c, 0.2, DCL.SPEC['grille'], 0.9
    c = C[tile]
    if tile == 'carpet':
        k = 0.88 + 0.24 * _h(int(fu * 400), int(fv * 400), 0, 311)
        h = 0.5 * fbm2(fu * 40.0, fv * 40.0, 313, 2) - 0.25
    elif tile == 'liner':
        k = 0.9 + 0.2 * fbm2(fu * 14.0, fv * 14.0, 317, 2)
        h = 0.6 * fbm2(fu * 30.0, fv * 30.0, 319, 2) - 0.3
    elif tile in ('switch', 'handle', 'bezel'):
        k = 0.97 + 0.06 * fbm2(fu * 6.0, fv * 6.0, 323, 1)
        h = 0.0
    elif tile == 'metal':                                                  # cast aluminium: mottled, sand-cast pores
        k = 0.86 + 0.26 * fbm2(fu * 7.0, fv * 7.0, 337, 3)
        if _h(int(fu * 160), int(fv * 160), 0, 339) > 0.93:
            k *= 0.8
        h = 0.5 * fbm2(fu * 35.0, fv * 35.0, 341, 2) - 0.25
    elif tile == 'reservoir':                                              # translucent PE: soft cloud, faint level band
        k = 0.95 + 0.08 * fbm2(fu * 4.0, fv * 4.0, 343, 2)
        if 0.42 < fv < 0.47:
            k *= 0.88
        h = 0.0
    elif tile == 'accent':
        k = 0.97 + 0.05 * fbm2(fu * 6.0, fv * 6.0, 347, 1)
        h = 0.0
    else:                                                                # plastic, pocket, armrest: grain
        k = 0.94 + 0.12 * fbm2(fu * 20.0, fv * 20.0, 329, 2)
        h = 0.35 * fbm2(fu * 45.0, fv * 45.0, 331, 2) - 0.17
    return (c[0] * k, c[1] * k, c[2] * k), h, DCL.SPEC[tile], (0.92 if tile in ('pocket', 'liner', 'bezel') else 1.0)


def _dc_tiles(N):
    """-> [(tile, x0, y0, x1, y1)] integer pixel rectangles of every tile at atlas size N."""
    out = []
    for name in sorted(DCL.TILES):
        u0, v0, u1, v1 = DCL.TILES[name]
        out.append((name, int(round(u0 * N)), int(round(v0 * N)), int(round(u1 * N)), int(round(v1 * N))))
    return out


def doorcard_overlay(co=None, nohq=None, smdi=None, amb=None):
    """Paint the door-card region into the interior maps (each at its own size; in place). Returns the number of texels."""
    n = 0
    for img, what in ((co, 'co'), (smdi, 'smdi'), (amb, 'as')):
        if img is None:
            continue
        N = img.w
        for name, x0, y0, x1, y1 in _dc_tiles(N):
            for py in range(y0, y1):
                for px in range(x0, x1):
                    c, h, sp, am = _dc_texel(name, (px + 0.5 - x0) / (x1 - x0), (py + 0.5 - y0) / (y1 - y0))
                    i = py * N + px
                    if what == 'co':
                        img.p[0][i], img.p[1][i], img.p[2][i] = c
                    elif what == 'smdi':
                        img.p[0][i], img.p[1][i], img.p[2][i] = 255.0, float(sp[0]), float(sp[1])
                    else:
                        v = 255.0 * am
                        img.p[0][i] = img.p[1][i] = img.p[2][i] = v
                    n += 1
    if nohq is not None:
        N = nohq.w
        for name, x0, y0, x1, y1 in _dc_tiles(N):
            w, hh = x1 - x0, y1 - y0
            H = [[_dc_texel(name, (px + 0.5) / w, (py + 0.5) / hh)[1] for px in range(w)] for py in range(hh)]
            st = 0.6
            for py in range(hh):
                for px in range(w):
                    dx = (H[py][min(w - 1, px + 1)] - H[py][max(0, px - 1)]) * st
                    dy = (H[min(hh - 1, py + 1)][px] - H[max(0, py - 1)][px]) * st
                    ln = math.sqrt(dx * dx + dy * dy + 1.0)
                    i = (y0 + py) * N + x0 + px
                    nohq.p[0][i] = (-dx / ln * 0.5 + 0.5) * 255.0
                    nohq.p[1][i] = (-dy / ln * 0.5 + 0.5) * 255.0
                    nohq.p[2][i] = (1.0 / ln * 0.5 + 0.5) * 255.0
                    n += 1
    return n


# ---- glass --------------------------------------------------------------------------------------------
FRIT_SOLID = 0.05         # solid black band width (model units, ~3 cm real)
FRIT_FADE = 0.14           # the band ends in a dot-matrix fade up to this distance from the glass edge
FRIT_PITCH = 6             # dot pitch in texels
GLASS_TINT = (50, 62, 64)
GLASS_ALPHA = 70.0
FRIT_COL = (9, 9, 10)


def _frit(G, i, px, py):
    """0..1 black-frit coverage at a glass texel: solid near the edge, dot matrix fading inwards."""
    d = G.seal[i]
    if d >= FRIT_FADE:
        return 0.0
    if d <= FRIT_SOLID:
        return 1.0
    cov = 1.0 - smooth(FRIT_SOLID, FRIT_FADE, d)
    pch = FRIT_PITCH
    row = py // pch
    cx = ((px + (row & 1) * pch * 0.5) % pch) - pch * 0.5
    cy = (py % pch) - pch * 0.5
    rad = pch * 0.62 * math.sqrt(cov)
    return _clamp01(rad - math.sqrt(cx * cx + cy * cy) + 0.5)


def glass_textures(G, destruct=False):
    """-> (RGBA colour with opacity in alpha, smdi). destruct = shattered glass (3D Voronoi cracks)."""
    N = G.N
    img = Img(N, N, 4, GLASS_TINT + (GLASS_ALPHA,))
    smdi = Img(N, N, 3, (255, 255, 245))
    R, Gc, Bc, A = img.p
    seeds = {}

    def seed(cx, cy, cz):
        k = (cx, cy, cz)
        s = seeds.get(k)
        if s is None:
            s = seeds[k] = ((cx + _h(cx, cy, cz, 101)) * 0.2, (cy + _h(cx, cy, cz, 103)) * 0.2, (cz + _h(cx, cy, cz, 105)) * 0.2)
        return s
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        px, py = i % N, i // N
        n = fbm3(x * 2.5, y * 2.5, z * 2.5, 97, 2) - 0.5
        c = (GLASS_TINT[0] + 10 * n, GLASS_TINT[1] + 12 * n, GLASS_TINT[2] + 12 * n)
        a = GLASS_ALPHA + 14.0 * n
        s_g, s_b = 255.0, 245.0
        if destruct:
            ix, iy, iz = int(math.floor(x / 0.2)), int(math.floor(y / 0.2)), int(math.floor(z / 0.2))
            d1 = d2 = 9.0
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        q = seed(ix + dx, iy + dy, iz + dz)
                        d = (q[0] - x) ** 2 + (q[1] - y) ** 2 + (q[2] - z) ** 2
                        if d < d1:
                            d1, d2 = d, d1
                        elif d < d2:
                            d2 = d
            k = 1.0 - smooth(0.0, 0.007, math.sqrt(d2) - math.sqrt(d1))
            c = (c[0] * 1.15 + 110 * k, c[1] * 1.15 + 110 * k, c[2] * 1.15 + 110 * k)
            a = 130.0 + 14.0 * n + (235.0 - 130.0) * k
            s_g, s_b = 200.0, 150.0
        f = _frit(G, i, px, py)
        if f > 0.0:
            c = lerp3(c, FRIT_COL, f)
            a = a + (245.0 - a) * f
            s_g += (80.0 - s_g) * f
            s_b += (60.0 - s_b) * f
        R[i], Gc[i], Bc[i], A[i] = c[0], c[1], c[2], a
        smdi.p[1][i] = s_g
        smdi.p[2][i] = s_b
    return img, smdi


# =====================================================================================================
# instrument dials (forester_gauges_co): SF5-style white markings on black, NO needles (separate geometry)
# ATLAS CONTRACT (1024x1024, four 512 cells, dial centre = cell centre, face radius GAUGE_R px, image row 0 = top
# of the dial as the driver sees it, NOT mirrored):
#   top-left tachometer, top-right speedometer, bottom-left temperature, bottom-right fuel
# =====================================================================================================
GAUGE_R = 240
GAUGE_SS = 4
# needle rest angle = scale zero (image space, math angle, 0 = driver's right, CCW positive); measured on the model
GAUGE_ZERO_ANGLE = {"tacho": 213.5, "speedo": 214.1, "temp": 235.7, "fuel": 304.0}
G_WHITE, G_RED, G_FACE, G_RING, G_HUB = (236, 236, 230), (226, 44, 32), (12, 12, 14), (52, 52, 58), (34, 34, 38)

# stroke font: glyphs on a 4x6 grid (x right, y down) as polylines
GLYPHS = {
    '0': [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    '1': [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    '2': [[(0, 0), (4, 0), (4, 3), (0, 3), (0, 6), (4, 6)]],
    '3': [[(0, 0), (4, 0), (4, 6), (0, 6)], [(1, 3), (4, 3)]],
    '4': [[(0, 0), (0, 3), (4, 3)], [(4, 0), (4, 6)]],
    '5': [[(4, 0), (0, 0), (0, 3), (4, 3), (4, 6), (0, 6)]],
    '6': [[(4, 0), (0, 0), (0, 6), (4, 6), (4, 3), (0, 3)]],
    '7': [[(0, 0), (4, 0), (4, 6)]],
    '8': [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)], [(0, 3), (4, 3)]],
    '9': [[(0, 6), (4, 6), (4, 0), (0, 0), (0, 3), (4, 3)]],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'C': [[(4, 0), (0, 0), (0, 6), (4, 6)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'k': [[(0, 0), (0, 6)], [(3, 2.5), (0, 4.5), (3, 6)]],
    'm': [[(0, 6), (0, 3), (4, 3), (4, 6)], [(2, 3), (2, 6)]],
    '/': [[(0, 6), (4, 0)]],
    'h': [[(0, 0), (0, 6)], [(0, 3), (4, 3), (4, 6)]],
    'x': [[(0, 3), (4, 6)], [(4, 3), (0, 6)]],
    'r': [[(0, 6), (0, 3), (4, 3)]],
    'i': [[(2, 3), (2, 6)], [(2, 1.4), (2, 1.5)]],
    'n': [[(0, 6), (0, 3), (4, 3), (4, 6)]],
    ' ': [],
}


class _Canvas:
    """Supersampled RGB canvas for one dial cell; all coordinates are in final px of the cell (float), scaled
    internally by GAUGE_SS."""

    def __init__(self, size, face):
        self.s = GAUGE_SS
        self.n = size * self.s
        self.img = Img(self.n, self.n, 3, face)

    def _span(self, y, x0, x1, col):
        n = self.n
        x0 = max(0, x0)
        x1 = min(n - 1, x1)
        if x1 < x0:
            return
        i0 = y * n + x0
        k = x1 - x0 + 1
        for c in range(3):
            self.img.p[c][i0:i0 + k] = array('f', [float(col[c])]) * k

    def disc(self, cx, cy, r, col):
        s = self.s
        cx, cy, r = cx * s, cy * s, r * s
        for y in range(max(0, int(cy - r)), min(self.n - 1, int(cy + r)) + 1):
            dy = y + 0.5 - cy
            h2 = r * r - dy * dy
            if h2 < 0:
                continue
            h = math.sqrt(h2)
            self._span(y, int(math.ceil(cx - h - 0.5)), int(math.floor(cx + h - 0.5)), col)

    def ring(self, cx, cy, r0, r1, col, a0=None, a1=None):
        """Annulus r0..r1, optionally only the clockwise arc a0 -> a1 (degrees, math convention, y up)."""
        s = self.s
        cx, cy, r0, r1 = cx * s, cy * s, r0 * s, r1 * s
        span = ((a0 - a1) % 360.0 or 360.0) if a0 is not None else 0.0
        for y in range(max(0, int(cy - r1)), min(self.n - 1, int(cy + r1)) + 1):
            dy = cy - (y + 0.5)
            h2 = r1 * r1 - dy * dy
            if h2 < 0:
                continue
            h = math.sqrt(h2)
            for x in range(max(0, int(math.ceil(cx - h - 0.5))), min(self.n - 1, int(math.floor(cx + h - 0.5))) + 1):
                dx = x + 0.5 - cx
                d = math.hypot(dx, dy)
                if d < r0 or d > r1:
                    continue
                if a0 is not None and (a0 - math.degrees(math.atan2(dy, dx))) % 360.0 > span:
                    continue
                i = y * self.n + x
                for c in range(3):
                    self.img.p[c][i] = col[c]

    def line(self, x0, y0, x1, y1, w, col):
        """Capsule (round-capped line) of width w."""
        s = self.s
        x0, y0, x1, y1, r = x0 * s, y0 * s, x1 * s, y1 * s, w * s / 2.0
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy or 1e-9
        r2 = r * r
        n = self.n
        for y in range(max(0, int(min(y0, y1) - r)), min(n - 1, int(max(y0, y1) + r)) + 1):
            py = y + 0.5 - y0
            xs = []
            for x in range(max(0, int(min(x0, x1) - r)), min(n - 1, int(max(x0, x1) + r)) + 1):
                px = x + 0.5 - x0
                t = (px * dx + py * dy) / L2
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                ex, ey = px - t * dx, py - t * dy
                if ex * ex + ey * ey <= r2:
                    xs.append(x)
            if xs:
                self._span(y, xs[0], xs[-1], col)      # convex shape: one span per row

    def poly(self, pts, w, col, closed=False):
        pts = list(pts) + ([pts[0]] if closed else [])
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.line(a, b, c, d, w, col)


def _text_size(txt, size):
    sc = size / 6.0
    return len(txt) * 5.6 * sc - 1.6 * sc, size          # width, height of the string box


def gauge_text(cv, txt, cx, cy, size, col, w=None):
    """Centred stroke text; size = glyph height in cell px."""
    sc = size / 6.0
    adv = 5.6 * sc
    wd, _ = _text_size(txt, size)
    x0 = cx - wd / 2.0
    w = w or max(1.6, size * 0.13)
    for k, ch in enumerate(txt):
        for pl in GLYPHS[ch]:
            cv.poly([(x0 + k * adv + px * sc, cy - size / 2.0 + py * sc) for px, py in pl], w, col)


def _polar(cx, cy, r, a_deg):
    a = math.radians(a_deg)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def gauge_dial(cv, centre, a_start, a_end, ticks, red=None, lab_size=0.15, lab_gap=0.045, unit=None,
               unit_y=0.30, unit_size=0.065):
    """ticks: list of (fraction 0..1, label or None, major bool).  red = (f0, f1) fractions of a red segment.
    Labels are placed so that their box clears the tick (lab_gap) whatever the angle."""
    R = float(GAUGE_R)
    cx = cy = centre
    cv.ring(cx, cy, R * 0.972, R * 1.0, G_RING)                     # thin rim at the edge of the face
    span = a_end - a_start
    if red:
        pa, pb = a_start + span * red[0], a_start + span * red[1]
        cv.ring(cx, cy, R * 0.935, R * 0.965, G_RED, pa, pb) if span < 0 else cv.ring(cx, cy, R * 0.935, R * 0.965, G_RED, pb, pa)
    r_out, r_maj, r_min = R * 0.915, R * 0.76, R * 0.84
    for f, lab, major in ticks:
        a = a_start + span * f
        is_red = bool(red) and red[0] - 1e-6 <= f <= red[1] + 1e-6
        col = G_RED if is_red else G_WHITE
        x0, y0 = _polar(cx, cy, r_maj if major else r_min, a)
        x1, y1 = _polar(cx, cy, r_out, a)
        cv.line(x0, y0, x1, y1, R * (0.034 if major else 0.017), col)
        if lab:
            size = R * lab_size
            wd, ht = _text_size(lab, size)
            ca, sa = abs(math.cos(math.radians(a))), abs(math.sin(math.radians(a)))
            ext = ca * wd / 2.0 + sa * ht / 2.0                      # half extent of the label box along the radius
            rl = r_maj - R * lab_gap - ext
            lx, ly = _polar(cx, cy, rl, a)
            gauge_text(cv, lab, lx, ly, size, col)
    if unit:
        gauge_text(cv, unit, cx, cy + R * unit_y, R * unit_size, G_WHITE)


def _thermometer(cv, x, y, h):
    """Thermometer mark centred on (x, y), total height h: tube + red bulb + scale dashes + coolant waves."""
    w = h * 0.075
    top, bot = y - h / 2.0, y + h / 2.0
    rb = h * 0.17
    tw = h * 0.085
    cv.line(x, top + tw, x, bot - rb, tw * 2 + w, G_WHITE)          # tube outline
    cv.line(x, top + tw, x, bot - rb, tw * 2 - w, G_FACE)           # hollow
    cv.disc(x, bot - rb, rb + w * 0.5, G_WHITE)
    cv.disc(x, bot - rb, rb - w * 0.5, G_RED)                       # bulb filled red
    cv.line(x, top + tw * 2.4, x, bot - rb, w * 1.1, G_RED)         # liquid column
    for k in range(3):
        yy = top + h * (0.2 + 0.17 * k)
        cv.line(x + tw * 1.8, yy, x + tw * 3.4, yy, w * 0.9, G_WHITE)
    for k in range(2):                                              # waves to the right = coolant
        yy = bot - h * (0.12 + 0.17 * k)
        pts = [(x + h * (0.30 + 0.05 * i), yy + (h * 0.025 if i % 2 else -h * 0.025)) for i in range(5)]
        cv.poly(pts, w * 0.9, G_WHITE)


def _fuel_pump(cv, x, y, h):
    """Petrol-pump mark centred on (x, y), total height h."""
    w = h * 0.075
    bw, bh = h * 0.52, h * 0.92
    x0, y0 = x - bw / 2.0 - h * 0.08, y - bh / 2.0
    cv.poly([(x0, y0), (x0 + bw, y0), (x0 + bw, y0 + bh), (x0, y0 + bh)], w, G_WHITE, closed=True)
    cv.line(x0 - h * 0.08, y0 + bh, x0 + bw + h * 0.08, y0 + bh, w * 1.3, G_WHITE)        # base
    cv.poly([(x0 + bw * 0.2, y0 + bh * 0.16), (x0 + bw * 0.8, y0 + bh * 0.16), (x0 + bw * 0.8, y0 + bh * 0.46),
             (x0 + bw * 0.2, y0 + bh * 0.46)], w * 0.8, G_WHITE, closed=True)                # display window
    hx = x0 + bw
    cv.poly([(hx, y0 + bh * 0.28), (hx + h * 0.16, y0 + bh * 0.28), (hx + h * 0.16, y0 + bh * 0.72),
             (hx + h * 0.30, y0 + bh * 0.72), (hx + h * 0.30, y0 + bh * 0.40)], w * 0.9, G_WHITE)   # hose + nozzle


def gauge_cell(kind, size=512):
    c = size / 2.0
    R = float(GAUGE_R)
    cv = _Canvas(size, G_FACE)
    if kind == 'tacho':                                              # 0..8 x1000 r/min, red from 7 (redline 6800)
        ticks = [(k * 0.25 / 8.0, str(k // 4) if k % 4 == 0 else None, k % 4 == 0) for k in range(33)]
        gauge_dial(cv, c, GAUGE_ZERO_ANGLE["tacho"], GAUGE_ZERO_ANGLE["tacho"] - 270, ticks, red=(7 / 8.0, 1.0), lab_size=0.17, unit='x1000r/min', unit_y=0.30,
                   unit_size=0.062)
    elif kind == 'speedo':                                           # 0..180 km/h
        ticks = [(k * 10 / 180.0, str(k * 10) if k % 2 == 0 else None, k % 2 == 0) for k in range(19)]
        gauge_dial(cv, c, GAUGE_ZERO_ANGLE["speedo"], GAUGE_ZERO_ANGLE["speedo"] - 270, ticks, lab_size=0.115, unit='km/h', unit_y=0.30, unit_size=0.075)
    elif kind == 'temp':                                             # C .. H, red end segment, thermometer mark
        ticks = [(k / 6.0, {0: 'C', 6: 'H'}.get(k), k in (0, 3, 6)) for k in range(7)]
        gauge_dial(cv, c, 235.7, 145.7, ticks, red=(5 / 6.0, 1.0), lab_size=0.15, lab_gap=0.05)
        _thermometer(cv, c + R * 0.36, c, R * 0.38)
    else:                                                            # fuel: E 1/2 F, red E segment, pump mark
        ticks = [(k / 4.0, {0: 'E', 2: '1/2', 4: 'F'}.get(k), k in (0, 2, 4)) for k in range(5)]
        gauge_dial(cv, c, 304.0, 394.0, ticks, red=(0.0, 0.14), lab_size=0.15, lab_gap=0.05)
        _fuel_pump(cv, c - R * 0.36, c, R * 0.38)
    cv.disc(c, c, R * 0.075, G_RING)                                 # centre hub (needles are separate geometry)
    cv.disc(c, c, R * 0.058, G_HUB)
    return downsample(cv.img, GAUGE_SS)


def gauges_atlas(size=1024):
    """1024x1024 atlas per the ATLAS CONTRACT above."""
    cell = size // 2
    atlas = Img(size, size, 3, G_FACE)
    for (ox, oy), kind in (((0, 0), 'tacho'), ((cell, 0), 'speedo'), ((0, cell), 'temp'), ((cell, cell), 'fuel')):
        g = gauge_cell(kind, cell)
        for c in range(3):
            for y in range(cell):
                atlas.p[c][(oy + y) * size + ox:(oy + y) * size + ox + cell] = g.p[c][y * cell:(y + 1) * cell]
    return atlas


# =====================================================================================================
# preview renderer (orthographic, z-buffer, lambert) - for humans only
# =====================================================================================================
def _norm(v):
    l = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def render(S, texs, fwd, up=(0, 1, 0), width=1024, ss=2, bg=(206, 212, 218)):
    """texs: material -> Img (sRGB, ch 3 or 4).  fwd = view direction (camera looks along it)."""
    f = _norm(fwd)
    # DayZ/Arma model space is LEFT-handed (x right, y up, z forward): the screen-right axis is up x f,
    # the negative of the right-handed f x up (which gave a mirrored picture).
    r = _norm(_cross(up, f))
    u = _cross(f, r)
    items = [(m, t) for m, t in S['render'] if m in texs]
    xs, ys = [], []
    for m, t in items:
        for p in t.P:
            xs.append(_dot(p, r)); ys.append(_dot(p, u))
    mnx, mxx, mny, mxy = min(xs), max(xs), min(ys), max(ys)
    pad = 0.04 * (mxx - mnx)
    mnx -= pad; mxx += pad; mny -= pad; mxy += pad
    W = width * ss
    sc = W / (mxx - mnx)
    H = int((mxy - mny) * sc) + 1
    zb = array('f', [1e9]) * (W * H)
    col = [array('f', [float(bg[c])]) * (W * H) for c in range(3)]
    light = _norm((0.45, 0.8, -0.4))
    hv = _norm((light[0] - f[0], light[1] - f[1], light[2] - f[2]))
    glass = []
    for pass_ in (0, 1):
        for m, t in (items if pass_ == 0 else glass):
            tex = texs[m]
            if pass_ == 0 and tex.ch == 4:
                glass.append((m, t))
                continue
            P = t.P
            sp = [((_dot(p, r) - mnx) * sc, (mxy - _dot(p, u)) * sc, _dot(p, f)) for p in P]
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = sp
            A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(A) < 1e-9:
                continue
            n = _norm(_cross((P[1][0] - P[0][0], P[1][1] - P[0][1], P[1][2] - P[0][2]),
                             (P[2][0] - P[0][0], P[2][1] - P[0][1], P[2][2] - P[0][2])))
            if _dot(n, f) > 0:
                n = (-n[0], -n[1], -n[2])
            lam = max(0.0, _dot(n, light))
            sky = 0.5 + 0.5 * n[1]
            shade = 0.30 + 0.55 * lam + 0.25 * sky
            spec = max(0.0, _dot(n, hv)) ** 40 * (60.0 if m in ('forester_paint', 'forester_glass', 'forester_rim') else 10.0)
            inv = 1.0 / A
            (u0, v0), (u1, v1), (u2, v2) = t.uv
            tw, th = tex.w, tex.h
            tp = tex.p
            ymin = max(0, math.ceil(min(y0, y1, y2) - 0.5)); ymax = min(H - 1, math.floor(max(y0, y1, y2) - 0.5))
            xmin = max(0, math.ceil(min(x0, x1, x2) - 0.5)); xmax = min(W - 1, math.floor(max(x0, x1, x2) - 0.5))
            for py in range(ymin, ymax + 1):
                cy = py + 0.5
                for px in range(xmin, xmax + 1):
                    cx = px + 0.5
                    w1 = ((cx - x0) * (y2 - y0) - (x2 - x0) * (cy - y0)) * inv
                    w2 = ((x1 - x0) * (cy - y0) - (cx - x0) * (y1 - y0)) * inv
                    w0 = 1.0 - w1 - w2
                    if w0 < 0 or w1 < 0 or w2 < 0:
                        continue
                    z = w0 * z0 + w1 * z1 + w2 * z2
                    i = py * W + px
                    if z >= zb[i]:
                        continue
                    tu = w0 * u0 + w1 * u1 + w2 * u2
                    tv = w0 * v0 + w1 * v1 + w2 * v2
                    ti = int(min(th - 1, max(0, tv * th))) * tw + int(min(tw - 1, max(0, tu * tw)))
                    if pass_ == 0:
                        zb[i] = z
                        for c in range(3):
                            col[c][i] = tp[c][ti] * shade + spec
                    else:
                        a = min(1.0, tp[3][ti] / 255.0 + 0.15)
                        for c in range(3):
                            col[c][i] = col[c][i] * (1 - a) + (tp[c][ti] * shade + spec * 2) * a
    img = Img(W, H, 3)
    img.p = col
    return downsample(img, ss)


def thumb(img, size=512):
    f = max(1, img.w // size)
    t = downsample(img, f)
    if t.ch == 4:            # show alpha over a checker for preview
        o = Img(t.w, t.h, 3)
        for i in range(t.w * t.h):
            x, y = i % t.w, i // t.w
            bgc = 200.0 if ((x // 16) + (y // 16)) % 2 else 140.0
            a = t.p[3][i] / 255.0
            o.set(i, tuple(t.p[c][i] * a + bgc * (1 - a) for c in range(3)))
        t = o
    return t


VIEWS = {
    'side_left': ((-1, 0, 0), (0, 1, 0)),       # driver side (+X)
    'side_right': ((1, 0, 0), (0, 1, 0)),
    'front': ((0, 0, 1), (0, 1, 0)),
    'rear': ((0, 0, -1), (0, 1, 0)),
    'top': ((0, -1, 0), (0, 0, -1)),
    'three_quarter': ((-0.75, -0.45, 0.85), (0, 1, 0)),
    'three_quarter_rear': ((0.75, -0.45, -0.85), (0, 1, 0)),
}


# =====================================================================================================
# main
# =====================================================================================================
def bake_interior(S, save):
    """Interior maps: colour 2048, normal/smdi/ambient shadow 1024 (+ the door-card region painted in UV space)."""
    st = {}
    print('baking interior ...')
    Gi = bake(S['interior'], 2048, tagmap=INT_TAGS, stats=st)
    print('  interior: coverage %.1f%%, texel %.4f model units, UV overlaps: %s' % (st['coverage'] * 100, st['texel'], st['overlap'] or 'none'))
    dilate(Gi, 16)
    co = interior_co(Gi)
    print('  door-card region: %d texels painted' % doorcard_overlay(co=co))
    save('forester_interior_co', co)
    del Gi
    Gi1 = bake(S['interior'], 1024, tagmap=INT_TAGS)
    dilate(Gi1, 8)
    nohq, smdi = interior_nohq_smdi(Gi1)
    doorcard_overlay(nohq=nohq, smdi=smdi)
    save('forester_interior_nohq', nohq)
    save('forester_interior_smdi', downsample(smdi, 2))
    print('ambient shadow ...')
    amb = interior_as(Gi1, voxelise(S['occluders']))
    doorcard_overlay(amb=amb)
    save('forester_interior_as', amb)
    del Gi1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('out', nargs='?', default=os.path.join(MOD, 'textures-src'))
    ap.add_argument('--scheme', default=DEFAULT_SCHEME, choices=sorted(SCHEMES))
    ap.add_argument('--paint-size', type=int, default=2048)
    ap.add_argument('--no-previews', action='store_true')
    ap.add_argument('--gauges-only', action='store_true', help='only write forester_gauges_co.png (+ its preview) and exit')
    ap.add_argument('--paint-gloss', default=None, choices=sorted(paint_gloss.PRESETS),
                    help='paint gloss preset for forester_paint_smdi (default %s, env SUG_PAINT_GLOSS); build_config.py must use the same' % paint_gloss.DEFAULT)
    ap.add_argument('--paint-only', action='store_true', help='bake only the five paint maps (co, nohq, smdi, damage, destruct) + their thumbnails, exit')
    ap.add_argument('--smdi-only', action='store_true', help='bake only forester_paint_smdi.png (1024 bake, the fastest way to try a gloss preset), exit')
    ap.add_argument('--variants', action='store_true', help='also render a preview of every colour scheme')
    ap.add_argument('--wheels-only', action='store_true', help='bake only the tyre and rim maps (silver + black rim variant), exit')
    ap.add_argument('--interior-only', action='store_true', help='bake only the four interior maps (co, nohq, smdi, as, door-card region included) + their thumbnails, exit')
    a = ap.parse_args(argv)
    global GLOSS
    if a.paint_gloss:
        GLOSS = paint_gloss.PRESETS[a.paint_gloss]
    print('paint gloss preset: %s %s, albedo x%.2f' % (a.paint_gloss or PAINT_GLOSS, GLOSS, paint_gloss.ALBEDO))
    out = a.out
    os.makedirs(out, exist_ok=True)
    written = {}

    def save(name, img):
        written[name] = img
        n = write_png(os.path.join(out, name + '.png'), img)
        print('  %-34s %4dx%-4d %7.1f KB' % (name + '.png', img.w, img.h, n / 1024.0))

    if not (a.paint_only or a.smdi_only or a.interior_only or a.wheels_only):
        print('instrument dials ...')
        save('forester_gauges_co', gauges_atlas())
    if a.gauges_only:
        if not a.no_previews:
            pv = os.path.join(out, 'previews')
            os.makedirs(pv, exist_ok=True)
            write_png(os.path.join(pv, 'forester_gauges_co.png'), thumb(written['forester_gauges_co'], 512))
        return
    print('loading models from', VEH)
    S = load_scene()
    if S is None:
        sys.exit('forester.p3d not found - the paint is baked from the model')
    print('  paint tris %d, panel-gap segments %d, glass-seal segments %d' % (len(S['paint']), len(S['gaps']), len(S['seals'])))
    if a.wheels_only:
        bake_wheels(S, save)
        return
    if a.interior_only:
        bake_interior(S, save)
        if not a.no_previews:
            pv = os.path.join(out, 'previews')
            os.makedirs(pv, exist_ok=True)
            for name, img in written.items():
                write_png(os.path.join(pv, name + '.png'), thumb(img, min(512, img.w)))
        return
    if a.smdi_only:
        print('baking paint G-buffer %d^2 (smdi only) ...' % (a.paint_size // 2))
        G2 = bake(S['paint'], a.paint_size // 2, S['gaps'], S['seals'], TAG_IDS)
        dilate(G2, 8)
        save('forester_paint_smdi', paint_smdi(G2))
        return
    # ---- paint
    NP = a.paint_size
    st = {}
    print('baking paint G-buffer %d^2 ...' % NP)
    G = bake(S['paint'], NP, S['gaps'], S['seals'], TAG_IDS, stats=st)
    print('  coverage %.1f%%, texel %.4f model units, UV overlaps between different surfaces: %s'
          % (st['coverage'] * 100, st['texel'], st['overlap'] or 'none'))
    dilate(G, 8 * NP // 1024)
    save('forester_paint_co', paint_co(G, a.scheme))
    save('forester_paint_nohq', paint_nohq(G))
    G2 = bake(S['paint'], NP // 2, S['gaps'], S['seals'], TAG_IDS)
    dilate(G2, 8)
    save('forester_paint_smdi', paint_smdi(G2))
    save('forester_paint_damage_co', paint_damage_co(G2, a.scheme))
    save('forester_paint_destruct_co', paint_destruct_co(G2))
    if a.paint_only:
        if not a.no_previews:                    # thumbnails of the five paint maps only (no renders)
            pv = os.path.join(out, 'previews')
            os.makedirs(pv, exist_ok=True)
            for name, img in written.items():
                write_png(os.path.join(pv, name + '.png'), thumb(img, min(512, img.w)))
        return
    # ---- wheel
    bake_wheels(S, save)
    # ---- chassis (= exhaust system), 1024
    print('baking chassis (exhaust) ...')
    Gc_ = bake(S['chassis'], 1024, stats=st)
    print('  chassis: coverage %.1f%%, texel %.4f model units, overlaps %s' % (st['coverage'] * 100, st['texel'], st['overlap'] or 'none'))
    dilate(Gc_, 8)
    co, nohq, smdi = chassis_textures(Gc_)
    save('forester_chassis_co', co)
    save('forester_chassis_nohq', nohq)
    save('forester_chassis_smdi', downsample(smdi, 2))
    save('forester_chassis_destruct_co', chassis_textures(Gc_, burnt=True)[0])
    # ---- interior: colour 2048, normal/smdi/ambient shadow 1024
    bake_interior(S, save)
    # ---- glass (alpha = opacity)
    print('baking glass ...')
    Gg = bake(S['glass'], 1024, seals=S['seals'], seal_reach=FRIT_FADE + 0.02, stats=st)
    print('  glass: coverage %.1f%%, texel %.4f model units, overlaps %s' % (st['coverage'] * 100, st['texel'], st['overlap'] or 'none'))
    dilate(Gg, 8)
    co, smdi = glass_textures(Gg)
    save('forester_glass_ca', co)
    save('forester_glass_smdi', downsample(smdi, 2))
    save('forester_glass_destruct_ca', glass_textures(Gg, destruct=True)[0])

    if a.no_previews:
        return
    pv = os.path.join(out, 'previews')
    os.makedirs(pv, exist_ok=True)
    print('previews ->', pv)
    for name, img in written.items():
        write_png(os.path.join(pv, name + '.png'), thumb(img, min(512, img.w)))
    texs = {'forester_paint': written['forester_paint_co'], 'forester_chassis': written['forester_chassis_co'],
            'forester_interior': written['forester_interior_co'], 'forester_glass': written['forester_glass_ca'],
            'forester_tyre': written['forester_tyre_co'], 'forester_rim': written['forester_rim_co']}
    for v, (fw, upv) in VIEWS.items():
        img = render(S, texs, fw, upv, width=640 if v in ('front', 'rear') else 1024)
        write_png(os.path.join(pv, 'render_%s.png' % v), img)
        print('  render_%s.png' % v)
    dmg = dict(texs, forester_paint=written['forester_paint_damage_co'])
    write_png(os.path.join(pv, 'render_damage_three_quarter.png'), render(S, dmg, *VIEWS['three_quarter'], width=768))
    dst = dict(texs, forester_paint=written['forester_paint_destruct_co'])
    write_png(os.path.join(pv, 'render_destruct_three_quarter.png'), render(S, dst, *VIEWS['three_quarter'], width=768))
    # cutaway of the cabin (roof lining removed, no body shell) with the ambient shadow multiplied in
    co, asx = written['forester_interior_co'], written['forester_interior_as']
    lit = Img(co.w, co.h, 3)
    f = co.w // asx.w
    for y in range(co.h):
        for x in range(co.w):
            k = asx.p[0][(y // f) * asx.w + x // f] / 255.0
            i = y * co.w + x
            lit.set(i, (co.p[0][i] * k, co.p[1][i] * k, co.p[2][i] * k))
    cut = {'render': [(m, t) for m, t in S['render'] if not (m == 'forester_interior' and t.N[1] < -0.5 and
                                                              sum(p[1] for p in t.P) / 3.0 > 2.0)]}
    ct = {'forester_interior': lit, 'forester_chassis': written['forester_chassis_co'],
          'forester_tyre': written['forester_tyre_co'], 'forester_rim': written['forester_rim_co']}
    write_png(os.path.join(pv, 'render_interior_top.png'), render(cut, ct, (0, -1, 0), (0, 0, -1), width=900))
    write_png(os.path.join(pv, 'render_interior_three_quarter.png'), render(cut, ct, (-0.55, -0.75, 0.6), (0, 1, 0), width=1024))
    write_png(os.path.join(pv, 'render_interior_front.png'), render(cut, ct, (0, 0, 1), (0, 1, 0), width=800))
    write_png(os.path.join(pv, 'render_underbody.png'),
              render(S, dict(texs, forester_interior=lit), (0, 1, 0), (0, 0, -1), width=640))
    print('  render_interior_*.png, render_underbody.png')
    if a.variants:
        for sch in sorted(SCHEMES):
            t2 = dict(texs, forester_paint=paint_co(G2, sch))
            write_png(os.path.join(pv, 'variant_%s.png' % sch), render(S, t2, *VIEWS['three_quarter'], width=640))
            print('  variant_%s.png' % sch)


if __name__ == '__main__':
    main()
