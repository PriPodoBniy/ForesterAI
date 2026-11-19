"""Procedural textures for SUG_Forester (Python 3 standard library only, deterministic).

Usage:
    python texgen.py [out_dir] [--scheme silver_slate] [--paint-size 2048] [--no-previews] [--variants]

out_dir defaults to forester-mod/textures-src.  Writes PNGs named like the final PAA files
(<name>.png -> convert with ImageToPAA, see scripts/convert_textures.ps1) and, unless --no-previews,
small preview images into <out_dir>/previews (512 px texture thumbnails + orthographic renders
of the textured LOD 0, so the result can be judged without the game).

The paint texture is BAKED BY MODEL POSITION: every Paint face of the committed models
(PBO/SUG_Forester/vehicles/forester.p3d + door/hood/trunk items) is rasterised into its UV
triangle, the model-space position is interpolated per texel and coloured from it
(two-tone SF5 look: body colour above the belt line, 49B Slate Grey lower body + bumpers,
dark panel gaps along the open edges of doors/hood/tailgate and the openings in the body,
black rubber seals around the glass, lamp colours on the light selections).
=> re-run this script whenever the model workstream changes paint UVs or geometry.
The tyre/rim textures are baked the same way from forester_wheel.p3d.

Chassis / glass / interior faces have ALL their UVs at (0,1) in UV set 0 (their real UVs sit
in UV sets 1..4 of the source model), so the engine samples a single texel there: those
textures are generated as (almost) flat colours until the model gets proper set-0 UVs.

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
VEH = os.path.join(MOD, 'PBO', 'SUG_Forester', 'vehicles')
sys.path.insert(0, HERE)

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
DEFAULT_SCHEME = 'silver_slate'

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


def load_scene():
    """Returns dict with paint tris, all tris for preview render, gap + seal segments, wheel data."""
    import mlod
    body_path = os.path.join(VEH, 'forester.p3d')
    if not os.path.exists(body_path):
        return None
    lods = mlod.parse(body_path)
    B = lods[0]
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
    for name, L, off, faces in objs:
        real = [fi for fi in faces if L.faces[fi]['tex']]
        gaps += _boundary_segments(L, real, off)
        glass = [fi for fi in real if 'glass' in L.faces[fi]['mat']]
        seals += _boundary_segments(L, glass, off)
        for fi in real:
            f = L.faces[fi]
            mat = f['mat'].split('\\')[-1].replace('.rvmat', '')
            tag = zones.get(fi) if name == 'body' else None
            for uv, P, n in _face_tris(L, f, off):
                if tag in ('light_left', 'light_right') and (n[2] > -0.4 or (P[0][1] + P[1][1] + P[2][1]) / 3.0 < 1.15):
                    tag = None          # the zone box also catches bumper top + bezel: lens = forward faces above y 1.15
                if name == 'body' and tag is None and _is_grille(P):
                    tag = 'grille'
                t = Tri(uv, P, n, name, tag)
                render.append((mat, t))
                if mat == 'forester_paint':
                    paint.append(t)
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
    return dict(paint=paint, render=render, gaps=gaps, seals=seals, wheel=wheel)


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


def bake(tris, N, gaps=None, seals=None, tagmap=None, stats=None):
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
        ss = sg.near(t.P, SEAL_R * 2) if sg else []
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
    return cu, cl


def _paint_layers(G, i):
    """-> (lower-body weight, gap weight (0..1 dark), soft gap shading, seal weight, lamp id)"""
    y = G.y[i]
    lw = 1.0 - smooth(BELT_Y - BELT_SOFT, BELT_Y + BELT_SOFT, y)
    g = G.gap[i]
    gw = 1.0 - smooth(GAP_R * 0.6, GAP_R, g)                     # the gap itself
    sh = (1.0 - smooth(GAP_R, GAP_R + GAP_FADE, g)) * 0.35       # soft shading next to it
    sw = 1.0 - smooth(SEAL_R * 0.85, SEAL_R, G.seal[i])
    return lw, gw, sh, sw, int(G.tag[i] + 0.5)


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
        if sw > 0.0:
            c = lerp3(c, SEAL_COL, sw)
        if gw > 0.0:
            c = lerp3(c, GAP_COL, gw)
        R[i], Gc[i], Bc[i] = c
    return img


def paint_smdi(G):
    """R unused (white), G = specular intensity, B = glossiness (specular power multiplier)."""
    N = G.N
    img = Img(N, N, 3, (255, 200, 190))
    _, Sg, Sb = img.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        lw, gw, sh, sw, lamp = _paint_layers(G, i)
        s, g = 200.0, 190.0
        if lamp:
            s, g = TAG_SPEC[TAG_BY_ID[lamp]]
        s *= 1.0 - 0.25 * (1.0 - smooth(0.45, 0.85, G.y[i]))     # dusty sills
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
TYRE_R = 0.589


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
    G = bake(tris, N)
    dilate(G, 4)
    return G


def tyre_textures(G):
    N = G.N
    co = Img(N, N, 3, (30, 30, 31))
    H = array('f', [0.0]) * (N * N)
    R, Gc, Bc = co.p
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        r = math.sqrt(y * y + z * z)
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


def rim_textures(G):
    N = G.N
    co = Img(N, N, 3, (176, 180, 186))
    smdi = Img(N, N, 3, (255, 190, 170))
    R, Gc, Bc = co.p
    xs = [G.x[i] for i in range(N * N) if G.mask[i] == 1]
    x0 = min(xs) if xs else -0.2
    lugs = [(0.105 * math.cos(2 * math.pi * k / 5), 0.105 * math.sin(2 * math.pi * k / 5)) for k in range(5)]
    for i in range(N * N):
        if not G.mask[i]:
            continue
        x, y, z = G.x[i], G.y[i], G.z[i]
        r = math.sqrt(y * y + z * z)
        depth = smooth(x0 + 0.04, x0 + 0.22, x)                # 0 at the outer face, 1 deep in the barrel
        c = lerp3((184, 188, 194), (62, 64, 68), depth * 0.85)
        s, g = 190.0 - 120.0 * depth, 170.0 - 90.0 * depth
        if r < 0.065 and depth < 0.5:                           # centre cap
            c = (150, 153, 158)
        for ly, lz in lugs:                                     # lug nuts
            if (y - ly) ** 2 + (z - lz) ** 2 < 0.018 ** 2 and depth < 0.6:
                c = (96, 98, 102); s, g = 120.0, 140.0
        R[i], Gc[i], Bc[i] = c
        smdi.p[1][i] = s; smdi.p[2][i] = g
    nohq = flat(N, (128, 128, 255))
    return co, nohq, smdi


# =====================================================================================================
# chassis / interior / glass: UV set 0 is degenerate (all (0,1)) -> effectively one texel is used.
# A mild pattern is generated (useful once the model gets real UVs) but the texels around the
# corners (u=0,v=1 wraps to all four corners) are pinned to the intended average colour.
# =====================================================================================================
def pin_corners(img, col, r=3):
    w, h = img.w, img.h
    for y in list(range(r)) + list(range(h - r, h)):
        for x in list(range(r)) + list(range(w - r, w)):
            img.set(y * w + x, col)


def noise_tex(size, col, var, scale, seed, alpha=None):
    img = Img(size, size, 4 if alpha is not None else 3)
    for y in range(size):
        for x in range(size):
            n = (fbm2(x / size * scale, y / size * scale, seed, 3) - 0.5) * var
            i = y * size + x
            img.p[0][i] = col[0] + n; img.p[1][i] = col[1] + n; img.p[2][i] = col[2] + n
            if alpha is not None:
                img.p[3][i] = alpha
    return img


def weave_tex(size, col):
    """cloth: fine weave + slight mottling"""
    img = Img(size, size, 3)
    for y in range(size):
        for x in range(size):
            w = 0.5 + 0.5 * math.sin(x * math.pi / 2) * math.sin(y * math.pi / 2)
            n = fbm2(x / size * 6, y / size * 6, 5, 2) - 0.5
            k = 1.0 + 0.10 * (w - 0.5) + 0.10 * n
            img.set(y * size + x, (col[0] * k, col[1] * k, col[2] * k))
    return img


def normal_noise(size, strength, scale, seed):
    H = array('f', [0.0]) * (size * size)
    for y in range(size):
        for x in range(size):
            H[y * size + x] = fbm2(x / size * scale, y / size * scale, seed, 3)
    mask = bytearray(b'\x01') * (size * size)
    return height_to_nohq(H, size, mask, strength * size / 32.0)


def crack_tex(size, col, alpha):
    """shattered glass: voronoi cell borders = cracks (more opaque, whiter)."""
    cx, cy = 0.62, 0.38
    pts = []
    for k in range(70):
        ang = _h(k, 1, 0, 91) * 2 * math.pi
        rad = (_h(k, 2, 0, 91) ** 1.7) * 0.75
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    img = Img(size, size, 4)
    for y in range(size):
        v = y / size
        for x in range(size):
            u = x / size
            d1 = d2 = 9.0
            for px, py in pts:
                d = (px - u) ** 2 + (py - v) ** 2
                if d < d1:
                    d1, d2 = d, d1
                elif d < d2:
                    d2 = d
            e = math.sqrt(d2) - math.sqrt(d1)
            k = 1.0 - smooth(0.0, 0.012, e)
            img.set(y * size + x, (col[0] + 110 * k, col[1] + 110 * k, col[2] + 110 * k, alpha + (235 - alpha) * k))
    return img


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
    r = _norm(_cross(f, up))
    u = _cross(r, f)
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
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('out', nargs='?', default=os.path.join(MOD, 'textures-src'))
    ap.add_argument('--scheme', default=DEFAULT_SCHEME, choices=sorted(SCHEMES))
    ap.add_argument('--paint-size', type=int, default=2048)
    ap.add_argument('--no-previews', action='store_true')
    ap.add_argument('--variants', action='store_true', help='also render a preview of every colour scheme')
    a = ap.parse_args(argv)
    out = a.out
    os.makedirs(out, exist_ok=True)
    written = {}

    def save(name, img):
        written[name] = img
        n = write_png(os.path.join(out, name + '.png'), img)
        print('  %-34s %4dx%-4d %7.1f KB' % (name + '.png', img.w, img.h, n / 1024.0))

    print('loading models from', VEH)
    S = load_scene()
    if S is None:
        sys.exit('forester.p3d not found - the paint is baked from the model')
    print('  paint tris %d, panel-gap segments %d, glass-seal segments %d' % (len(S['paint']), len(S['gaps']), len(S['seals'])))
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
    # ---- wheel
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
    # ---- chassis / underbody (degenerate UVs, see above)
    chas = (36, 36, 38)
    img = noise_tex(256, chas, 14, 8, 41); pin_corners(img, chas); save('forester_chassis_co', img)
    save('forester_chassis_nohq', normal_noise(256, 0.5, 8, 43))
    save('forester_chassis_smdi', flat(64, (255, 70, 60)))
    burnt = (52, 42, 36)
    img = noise_tex(256, burnt, 40, 6, 47); pin_corners(img, burnt); save('forester_chassis_destruct_co', img)
    # ---- interior: dark grey cloth / plastic
    inte = (74, 74, 72)
    img = weave_tex(256, inte); pin_corners(img, inte); save('forester_interior_co', img)
    save('forester_interior_nohq', normal_noise(256, 0.4, 24, 53))
    save('forester_interior_smdi', flat(64, (255, 30, 45)))
    save('forester_interior_as', flat(64, (255, 255, 255)))
    # ---- glass (alpha = opacity), slight green-grey tint
    save('forester_glass_ca', flat(64, (58, 70, 72, 92)))
    save('forester_glass_smdi', flat(64, (255, 255, 255)))
    img = crack_tex(512, (70, 78, 80), 150); pin_corners(img, (120, 128, 130, 190)); save('forester_glass_destruct_ca', img)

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
    if a.variants:
        for sch in sorted(SCHEMES):
            t2 = dict(texs, forester_paint=paint_co(G2, sch))
            write_png(os.path.join(pv, 'variant_%s.png' % sch), render(S, t2, *VIEWS['three_quarter'], width=640))
            print('  variant_%s.png' % sch)


if __name__ == '__main__':
    main()
