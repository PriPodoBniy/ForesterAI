"""Closing geometry for SUG_Forester (interior workstream, branch forester/interior): inner shells, door cards, closing
panels. Called by build_assets.py (everything guarded there by SUG_NO_INTERIOR). Pure python, deterministic.
Report: docs/reports/interior.md.

Conventions of this model (see build_assets.py, V2 / hub kit): a face is VISIBLE from the side opposite to its numeric
normal cross(p1-p0, p2-p0); the stored normal points the same way (into the solid). Builder.face() orders the points so
that this holds for a given 'visible' direction (the direction toward the viewer / the outward normal).
"""
import math
import struct

import mlod
import doorcard_layout as DCL


# ------------------------------------------------------------------------------------------- small vector helpers
def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])                  # noqa: E704
def _add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])                  # noqa: E704
def _mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)                           # noqa: E704
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]                  # noqa: E704
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])  # noqa: E704


def _norm(a):
    ln = math.sqrt(_dot(a, a))
    return (a[0] / ln, a[1] / ln, a[2] / ln) if ln > 0 else (0.0, 1.0, 0.0)


# ------------------------------------------------------------------------------------------- inner shells
def flip_faces(L, faces):
    """Append a reversed twin of every face in `faces` (same points, reversed vertex order, negated per-vertex normals,
    same texture / material / UVs in every #UVSet#, same selection membership). Back-face culling then shows the twin
    from the side the original is culled on: the panel becomes double-sided without z-fighting (for any viewer only one
    of the two is front-facing). Returns the new face indices."""
    npts = len(L.pts)
    seltags = [t for t in L.tags if mlod.is_selection(t[1]) or t[1] in ('#Selected#', '#Lock#')]
    uvtags = [t for t in L.tags if t[1] == '#UVSet#']
    off = []
    o = 4
    for f in L.faces:
        off.append(o)
        o += 8 * f['nv']
    nmap = {}
    new = []
    for fi in faces:
        f = L.faces[fi]
        nv = f['nv']
        verts = []
        order = [0] + list(range(nv - 1, 0, -1))   # v0, v(n-1) .. v1: reversed, same quad diagonal (v0-v2) as the original
        for v in [f['verts'][q] for q in order]:
            if v[1] not in nmap:
                n = L.normals[v[1]]
                nmap[v[1]] = len(L.normals)
                L.normals.append([-n[0], -n[1], -n[2]])
            verts.append([v[0], nmap[v[1]], v[2], v[3]])
        while len(verts) < 4:
            verts.append([0, 0, 0.0, 0.0])
        L.faces.append(dict(nv=nv, verts=verts, flags=f['flags'], tex=f['tex'], mat=f['mat']))
        for t in seltags:
            t[2].append(t[2][npts + fi])
        for t in uvtags:
            blk = [bytes(t[2][off[fi] + 8 * k:off[fi] + 8 * k + 8]) for k in range(nv)]
            t[2].extend(b''.join(blk[q] for q in order))
        new.append(len(L.faces) - 1)
    return new


def region_users(L, tex):
    """Faces with texture `tex` whose UV triangles overlap doorcard_layout.REGION (separating-axis test) -> list."""
    u0, v0, u1, v1 = DCL.REGION
    rect = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    out = []
    for fi, f in enumerate(L.faces):
        if f['tex'] != tex:
            continue
        uv = [(v[2], v[3]) for v in f['verts'][:f['nv']]]
        for k in range(1, len(uv) - 1):
            t = (uv[0], uv[k], uv[k + 1])
            if max(p[0] for p in t) < u0 or min(p[0] for p in t) > u1 or max(p[1] for p in t) < v0 or min(p[1] for p in t) > v1:
                continue
            sep = False
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                c = t[(i + 2) % 3]
                n = (b[1] - a[1], a[0] - b[0])
                sc = n[0] * (c[0] - a[0]) + n[1] * (c[1] - a[1])
                if all((n[0] * (q[0] - a[0]) + n[1] * (q[1] - a[1])) * sc < 0 for q in rect):
                    sep = True
                    break
            if not sep:
                out.append(fi)
                break
    return out


# ------------------------------------------------------------------------------------------- face builder
class Builder:
    """Adds faces (own points, welded inside this builder) with explicit UVs to a LOD; selections at finish()."""

    def __init__(self, L, tex, mat):
        self.L, self.tex, self.mat = L, tex, mat
        self.pidx = {}
        self.faces = []
        self.uvtags = [t for t in L.tags if t[1] == '#UVSet#']

    def pt(self, p):
        k = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
        if k not in self.pidx:
            self.pidx[k] = mlod.add_point(self.L, p[0], p[1], p[2])
        return self.pidx[k]

    def face(self, pts, visible, uvs, tex=None):
        pts = list(pts)
        uvs = list(uvs)
        c = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
        if len(pts) == 4:                          # quads: use the diagonal cross (robust for slightly bent quads)
            c = _cross(_sub(pts[2], pts[0]), _sub(pts[3], pts[1]))
        if _dot(c, c) < 1e-18:
            return None
        if _dot(c, visible) > 0:
            pts.reverse()
            uvs.reverse()
        c = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
        if _dot(c, c) < 1e-18:                     # degenerate first corner of a quad: rotate
            pts = pts[1:] + pts[:1]
            uvs = uvs[1:] + uvs[:1]
            c = _cross(_sub(pts[1], pts[0]), _sub(pts[2], pts[0]))
        n = _norm(c)
        ids = [self.pt(p) for p in pts]
        if len(set(ids)) < len(ids):
            return None
        fi = mlod.add_face(self.L, ids, 0, tex or self.tex, self.mat, n)
        f = self.L.faces[fi]
        for k, (u, v) in enumerate(uvs):
            f['verts'][k][2] = u
            f['verts'][k][3] = v
        for t in self.uvtags:                      # add_face appended zeros for this face: write its UVs (all sets)
            o = len(t[2]) - 8 * len(uvs)
            for k, (u, v) in enumerate(uvs):
                struct.pack_into('<ff', t[2], o + 8 * k, u, v)
        self.faces.append(fi)
        return fi

    def quad_tile(self, pts, visible, tile, a=None, b=None):
        """Face mapped onto the inner part of a swatch tile: corners in order -> tile corners (stretched)."""
        u0, v0, u1, v1 = DCL.tile_inner(tile)
        if len(pts) == 4:
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        else:
            uvs = [(u0, v0), (u1, v0), (0.5 * (u0 + u1), v1)]
        return self.face(pts, visible, uvs)

    def box(self, lo, hi, tile, skip=()):
        """Axis-aligned box; skip = outward normals ('-x', '+x', '-y', ...) of faces left out (hidden ones)."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        P = lambda i, j, k: (x1 if i else x0, y1 if j else y0, z1 if k else z0)   # noqa: E731
        sides = {
            '-x': ([P(0, 0, 0), P(0, 1, 0), P(0, 1, 1), P(0, 0, 1)], (-1, 0, 0)),
            '+x': ([P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), P(1, 0, 1)], (1, 0, 0)),
            '-y': ([P(0, 0, 0), P(1, 0, 0), P(1, 0, 1), P(0, 0, 1)], (0, -1, 0)),
            '+y': ([P(0, 1, 0), P(1, 1, 0), P(1, 1, 1), P(0, 1, 1)], (0, 1, 0)),
            '-z': ([P(0, 0, 0), P(1, 0, 0), P(1, 1, 0), P(0, 1, 0)], (0, 0, -1)),
            '+z': ([P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1)], (0, 0, 1)),
        }
        for k in ('-x', '+x', '-y', '+y', '-z', '+z'):
            if k not in skip:
                pts, n = sides[k]
                self.quad_tile(pts, n, tile)

    def finish(self, sels=()):
        for s in sels:
            mlod.new_selection(self.L, s, faces=self.faces)
        return self.faces


# ------------------------------------------------------------------------------------------- ray helpers
class XRay:
    """Triangles indexed in the (y, z) plane; hits of the line (*, y, z) along x."""

    def __init__(self, tris, cell=0.05):
        self.tris = tris
        self.cell = cell
        self.g = {}
        for i, (a, b, c) in enumerate(tris):
            y0 = int(math.floor(min(a[1], b[1], c[1]) / cell)); y1 = int(math.floor(max(a[1], b[1], c[1]) / cell))
            z0 = int(math.floor(min(a[2], b[2], c[2]) / cell)); z1 = int(math.floor(max(a[2], b[2], c[2]) / cell))
            for yy in range(y0, y1 + 1):
                for zz in range(z0, z1 + 1):
                    self.g.setdefault((yy, zz), []).append(i)

    def hits(self, y, z):
        out = []
        for i in self.g.get((int(math.floor(y / self.cell)), int(math.floor(z / self.cell))), ()):
            a, b, c = self.tris[i]
            d = (b[1] - c[1]) * (a[2] - c[2]) + (c[2] - b[2]) * (a[1] - c[1])
            if abs(d) < 1e-14:
                continue
            w0 = ((b[1] - c[1]) * (z - c[2]) + (c[2] - b[2]) * (y - c[1])) / d
            w1 = ((c[1] - a[1]) * (z - c[2]) + (a[2] - c[2]) * (y - c[1])) / d
            w2 = 1.0 - w0 - w1
            if w0 >= -1e-9 and w1 >= -1e-9 and w2 >= -1e-9:
                out.append(w0 * a[0] + w1 * b[0] + w2 * c[0])
        return out


def face_tris(L, faces, off=(0.0, 0.0, 0.0)):
    out = []
    for fi in faces:
        f = L.faces[fi]
        ps = [tuple(L.pts[v[0]][k] + off[k] for k in range(3)) for v in f['verts'][:f['nv']]]
        for k in range(1, f['nv'] - 1):
            out.append((ps[0], ps[k], ps[k + 1]))
    return out


# ------------------------------------------------------------------------------------------- door cards
CARD_T = {'front': 0.150, 'rear': 0.140}     # card surface this far inside the door skin (pre-scale; ~8 cm real)
CARD_MARGIN = 0.045                          # card outline inset from the door outline (z), pre-scale
CARD_ROWS = 16
CARD_COLS = 14
CARD_CLEAR = 0.02                            # min gap to body geometry inside the door footprint (door closed)
CARD_MIN_DEPTH = 0.035                       # card never closer than this to the skin
RETURN_GAP = 0.012                           # the edge strips stop this far inside the skin

# features: (name, z fraction from, to (of the card length at that height), y from, to (final frame, pre-scale), depth
# from, to (inward from the card surface), tile). Speaker: ('speaker', z fraction centre, y centre, radius, depth).
FEATURES = {
    'front': [
        ('armrest', 0.36, 0.92, 1.270, 1.350, 0.0, 0.110, 'armrest'),
        ('pull_post_f', 0.40, 0.43, 1.420, 1.470, 0.0, 0.050, 'handle'),
        ('pull_post_r', 0.60, 0.63, 1.420, 1.470, 0.0, 0.050, 'handle'),
        ('pull_bar', 0.40, 0.63, 1.420, 1.470, 0.050, 0.082, 'handle'),
        ('handle_bezel', 0.08, 0.19, 1.555, 1.640, 0.0, 0.010, 'bezel'),
        ('handle_lever', 0.10, 0.175, 1.580, 1.615, 0.010, 0.028, 'handle'),
        ('pocket_lip', 0.32, 0.95, 0.740, 0.960, 0.060, 0.080, 'pocket'),
        ('pocket_bottom', 0.32, 0.95, 0.740, 0.760, 0.0, 0.060, 'pocket'),
        ('pocket_end_f', 0.32, 0.335, 0.740, 0.960, 0.0, 0.060, 'pocket'),
        ('pocket_end_r', 0.935, 0.95, 0.740, 0.960, 0.0, 0.060, 'pocket'),
        ('switch_pad', 0.70, 0.88, 1.350, 1.364, 0.012, 0.098, 'switch'),
        ('switch_1', 0.715, 0.775, 1.364, 1.376, 0.022, 0.050, 'switch'),
        ('switch_2', 0.715, 0.775, 1.364, 1.376, 0.060, 0.088, 'switch'),
        ('switch_3', 0.805, 0.865, 1.364, 1.376, 0.022, 0.050, 'switch'),
        ('switch_4', 0.805, 0.865, 1.364, 1.376, 0.060, 0.088, 'switch'),
        ('speaker', 0.17, 1.000, 0.125, 0.016),
    ],
    'rear': [
        ('armrest', 0.28, 0.80, 1.300, 1.375, 0.0, 0.095, 'armrest'),
        ('pull_post_f', 0.34, 0.37, 1.440, 1.490, 0.0, 0.045, 'handle'),
        ('pull_post_r', 0.55, 0.58, 1.440, 1.490, 0.0, 0.045, 'handle'),
        ('pull_bar', 0.34, 0.58, 1.440, 1.490, 0.045, 0.075, 'handle'),
        ('handle_bezel', 0.07, 0.19, 1.555, 1.640, 0.0, 0.010, 'bezel'),
        ('handle_lever', 0.09, 0.17, 1.580, 1.615, 0.010, 0.028, 'handle'),
        ('pocket_lip', 0.40, 0.90, 0.780, 0.960, 0.055, 0.075, 'pocket'),
        ('pocket_bottom', 0.40, 0.90, 0.780, 0.800, 0.0, 0.055, 'pocket'),
        ('pocket_end_f', 0.40, 0.415, 0.780, 0.960, 0.0, 0.055, 'pocket'),
        ('pocket_end_r', 0.885, 0.90, 0.780, 0.960, 0.0, 0.055, 'pocket'),
        ('switch_pad', 0.60, 0.72, 1.375, 1.388, 0.012, 0.080, 'switch'),
        ('switch_1', 0.63, 0.69, 1.388, 1.400, 0.030, 0.062, 'switch'),
        ('speaker', 0.20, 1.020, 0.105, 0.016),
    ],
}


def door_card(sub, n0, key, centre, obstacles, dy, dz, tex, mat, log):
    """Door trim panel inside one door item (local frame of the item = source frame - centre).
    sub: the item's visual LOD; n0: number of its original faces (inner-shell twins come after); obstacles: triangles of
    the BODY (doors closed, local frame) that the card must clear; dy: final y = source y + dy.
    Returns (faces, stats)."""
    s = 1.0 if centre[0] > 0 else -1.0
    kind = 'front' if key.endswith('_1') else 'rear'
    T = CARD_T[kind]
    cy = centre[1]

    def yl(y_final):                       # final-frame height -> item-local y
        return y_final - dy - cy

    def yf(y_local):
        return y_local + dy + cy
    paint = [fi for fi in range(n0) if 'glass' not in sub.faces[fi]['mat']]
    glass = [fi for fi in range(n0) if 'glass' in sub.faces[fi]['mat']]
    skin_ray = XRay(face_tris(sub, paint))
    obs_ray = XRay(obstacles)
    gy = min(sub.pts[v[0]][1] for fi in glass for v in sub.faces[fi]['verts'][:sub.faces[fi]['nv']])
    py = [sub.pts[v[0]][1] for fi in paint for v in sub.faces[fi]['verts'][:sub.faces[fi]['nv']]]
    pz = [sub.pts[v[0]][2] for fi in paint for v in sub.faces[fi]['verts'][:sub.faces[fi]['nv']]]
    y_top = gy - 0.035
    y_bot = min(py) + 0.045
    zmin, zmax = min(pz), max(pz)

    def skin(y, z):
        h = skin_ray.hits(y, z)
        return max(h, key=lambda x: s * x) if h else None

    def zrange(y):
        """Longest run of z (step 1 cm) where the skin exists at height y -> (z_lo, z_hi) inset by CARD_MARGIN."""
        runs, cur = [], None
        n = int((zmax - zmin) / 0.01) + 1
        for i in range(n + 1):
            z = zmin + i * 0.01
            ok = i < n and skin(y, z) is not None
            if ok and cur is None:
                cur = z
            elif not ok and cur is not None:
                runs.append((cur, z - 0.01))
                cur = None
        lo, hi = max(runs, key=lambda r: r[1] - r[0])
        return lo + CARD_MARGIN, hi - CARD_MARGIN
    rows = [y_bot + (y_top - y_bot) * r / (CARD_ROWS - 1) for r in range(CARD_ROWS)]
    zr = [zrange(y) for y in rows]
    # conservative outline: a row may not reach further than its neighbours (the edges between rows are straight)
    zr2 = []
    for r in range(CARD_ROWS):
        nb = [zr[k] for k in (r - 1, r, r + 1) if 0 <= k < CARD_ROWS]
        zr2.append((max(a for a, b in nb), min(b for a, b in nb)))
    zr = zr2
    zc0 = min(a for a, b in zr)
    zc1 = max(b for a, b in zr)
    grid = []
    push_n = 0
    for r, y in enumerate(rows):
        row = []
        lo, hi = zr[r]
        for k in range(CARD_COLS):
            z = lo + (hi - lo) * k / (CARD_COLS - 1)
            xs = skin(y, z)
            if xs is None:                     # outline edge: nearest skin inward along the row
                for d in (0.01, 0.02, 0.03, 0.05, 0.08):
                    xs = skin(y, z + d if k == 0 else z - d)
                    if xs is not None:
                        break
            assert xs is not None, (key, y, z)
            row.append([xs, y, z])
        grid.append(row)
    # card depth: T inside the skin, pushed toward the skin where body geometry (closed door) is closer than CARD_CLEAR,
    # never closer than CARD_MIN_DEPTH to the skin; the push is spread to the 8 neighbours (no spikes)
    push = [[0.0] * CARD_COLS for _ in range(CARD_ROWS)]
    for r in range(CARD_ROWS):
        for k in range(CARD_COLS):
            xs, y, z = grid[r][k]
            base = s * xs - T
            need = base
            for dy_ in (-0.04, 0.0, 0.04):
                for dz_ in (-0.04, 0.0, 0.04):
                    for x in obs_ray.hits(y + dy_, z + dz_):
                        if s * xs - 0.5 < s * x < s * xs - 0.01:      # inside this door's depth
                            need = max(need, s * x + CARD_CLEAR)
            push[r][k] = min(need, s * xs - CARD_MIN_DEPTH) - base
    push2 = [[max(push[rr][kk] for rr in (r - 1, r, r + 1) for kk in (k - 1, k, k + 1)
                  if 0 <= rr < CARD_ROWS and 0 <= kk < CARD_COLS) for k in range(CARD_COLS)] for r in range(CARD_ROWS)]
    for r in range(CARD_ROWS):
        for k in range(CARD_COLS):
            xs = grid[r][k][0]
            p = min(push2[r][k], T - CARD_MIN_DEPTH)
            if p > 1e-6:
                push_n += 1
            grid[r][k][0] = s * (s * xs - T + p)
    B = Builder(sub, tex, mat)
    inward = (-s, 0.0, 0.0)
    tu0, tv0, tu1, tv1 = DCL.tile_inner('card_' + kind)

    def card_uv(p):
        fz = (p[2] - zc0) / (zc1 - zc0)
        fv = (DCL.CARD_Y_TOP - yf(p[1])) / (DCL.CARD_Y_TOP - DCL.CARD_Y_BOT)
        return (tu0 + (tu1 - tu0) * min(1.0, max(0.0, fz)), tv0 + (tv1 - tv0) * min(1.0, max(0.0, fv)))
    for r in range(CARD_ROWS - 1):
        for k in range(CARD_COLS - 1):
            q = [tuple(grid[r][k]), tuple(grid[r][k + 1]), tuple(grid[r + 1][k + 1]), tuple(grid[r + 1][k])]
            B.face(q, inward, [card_uv(p) for p in q])
    # edge strips (door shut faces): card outline -> just inside the skin, visible outward of the outline
    ring = [grid[0][k] for k in range(CARD_COLS)] + [grid[r][CARD_COLS - 1] for r in range(1, CARD_ROWS)] + \
           [grid[CARD_ROWS - 1][k] for k in range(CARD_COLS - 2, -1, -1)] + [grid[r][0] for r in range(CARD_ROWS - 2, 0, -1)]
    my = sum(p[1] for p in ring) / len(ring)
    mz = sum(p[2] for p in ring) / len(ring)
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        sa, sb = skin(a[1], a[2]), skin(b[1], b[2])
        sa = sa if sa is not None else a[0] + s * (CARD_MIN_DEPTH + RETURN_GAP)
        sb = sb if sb is not None else b[0] + s * (CARD_MIN_DEPTH + RETURN_GAP)
        wa = (sa - s * RETURN_GAP, a[1], a[2])
        wb = (sb - s * RETURN_GAP, b[1], b[2])
        if s * (wa[0] - a[0]) < 0.004 or s * (wb[0] - b[0]) < 0.004:
            continue
        e = (b[1] - a[1], b[2] - a[2])
        nrm = (e[1], -e[0])
        mid = (0.5 * (a[1] + b[1]) - my, 0.5 * (a[2] + b[2]) - mz)
        if nrm[0] * mid[0] + nrm[1] * mid[1] < 0:
            nrm = (-nrm[0], -nrm[1])
        top = abs(a[1] - y_top) < 1e-6 and abs(b[1] - y_top) < 1e-6
        B.quad_tile([tuple(a), tuple(b), wb, wa], (0.0, nrm[0], nrm[1]), 'plastic' if not top else 'plastic')

    # ---- features
    def zat(y, f):
        """z at fraction f of the card length at height y (local), interpolated between rows."""
        if y <= rows[0]:
            lo, hi = zr[0]
        elif y >= rows[-1]:
            lo, hi = zr[-1]
        else:
            t = (y - rows[0]) / (rows[1] - rows[0])
            r = min(CARD_ROWS - 2, int(t))
            w = t - r
            lo = zr[r][0] * (1 - w) + zr[r + 1][0] * w
            hi = zr[r][1] * (1 - w) + zr[r + 1][1] * w
        return lo + (hi - lo) * f

    def card_x(y, z):
        """card surface x at (y, z): bilinear in the grid."""
        t = (y - rows[0]) / (rows[1] - rows[0])
        r = min(CARD_ROWS - 2, max(0, int(t)))
        w = min(1.0, max(0.0, t - r))
        out = []
        for rr in (r, r + 1):
            lo, hi = zr[rr]
            f = (z - lo) / (hi - lo) * (CARD_COLS - 1)
            k = min(CARD_COLS - 2, max(0, int(f)))
            u = min(1.0, max(0.0, f - k))
            out.append(grid[rr][k][0] * (1 - u) + grid[rr][k + 1][0] * u)
        return out[0] * (1 - w) + out[1] * w
    nfeat = 0
    for ft in FEATURES[kind]:
        if ft[0] == 'speaker':
            _, fz, fy, rad, dep = ft
            y0 = yl(fy)
            z0 = zat(y0, fz)
            n = 16
            back = max(s * card_x(y0 + rad * math.sin(2 * math.pi * i / n), z0 + rad * math.cos(2 * math.pi * i / n)) for i in range(n))
            front = min(s * card_x(y0 + rad * math.sin(2 * math.pi * i / n), z0 + rad * math.cos(2 * math.pi * i / n)) for i in range(n)) - dep
            gu0, gv0, gu1, gv1 = DCL.tile_inner('grille')
            cu, cv, ru, rv = 0.5 * (gu0 + gu1), 0.5 * (gv0 + gv1), 0.5 * (gu1 - gu0), 0.5 * (gv1 - gv0)
            ringf, ringb, uvs = [], [], []
            for i in range(n):
                a = 2 * math.pi * i / n
                ringf.append((s * front, y0 + rad * math.sin(a), z0 + rad * math.cos(a)))
                ringb.append((s * (back + 0.004), y0 + rad * math.sin(a), z0 + rad * math.cos(a)))
                uvs.append((cu + ru * math.cos(a), cv - rv * math.sin(a)))
            cf = (s * front, y0, z0)
            for i in range(n):
                j = (i + 1) % n
                B.face([cf, ringf[i], ringf[j]], inward, [(cu, cv), uvs[i], uvs[j]])
                a = 2 * math.pi * (i + 0.5) / n
                B.quad_tile([ringf[i], ringf[j], ringb[j], ringb[i]], (0.0, math.sin(a), math.cos(a)), 'plastic')
            nfeat += 1
            continue
        name, f0, f1, y0f, y1f, d0, d1, tile = ft
        y0, y1 = yl(y0f), yl(y1f)
        ym = 0.5 * (y0 + y1)
        z0, z1 = zat(ym, f0), zat(ym, f1)
        xs_ = [s * card_x(yy, zz) for yy in (y0, ym, y1) for zz in (z0, 0.5 * (z0 + z1), z1)]
        back = max(xs_) + 0.006 if d0 == 0.0 else min(xs_) - d0
        front = min(xs_) - d1
        xa, xb = sorted((s * back, s * front))
        skip = ('+x',) if (s > 0 and d0 == 0.0) else (('-x',) if d0 == 0.0 else ())
        B.box((xa, y0, z0), (xb, y1, z1), tile, skip=skip)
        nfeat += 1
    faces = B.faces
    lo_ = [min(sub.pts[B.pidx[k]][i] for k in B.pidx) for i in range(3)]
    hi_ = [max(sub.pts[B.pidx[k]][i] for k in B.pidx) for i in range(3)]
    log.append('door card %s (%s): %d faces (%d features), card y %.3f..%.3f, z %.3f..%.3f (final frame), depth %.3f, '
               '%d of %d grid points pushed toward the skin by body geometry, points x %.3f..%.3f'
               % (key, kind, len(faces), nfeat, yf(y_bot), yf(y_top), zc0 + centre[2] + dz, zc1 + centre[2] + dz, T, push_n,
                  CARD_ROWS * CARD_COLS, lo_[0], hi_[0]))
    return faces, (lo_, hi_)


# ------------------------------------------------------------------------------------------- body closing panels
def _plane_segments(tris, axis, value):
    """Cross-section of triangles with the plane coord[axis] == value -> 2D segments in the two other coordinates."""
    oth = [k for k in range(3) if k != axis]
    segs = []
    for tri in tris:
        d = [p[axis] - value for p in tri]
        pts = []
        for i in range(3):
            a, b = tri[i], tri[(i + 1) % 3]
            da, db = d[i], d[(i + 1) % 3]
            if (da < 0) != (db < 0):
                t = da / (da - db)
                pts.append((a[oth[0]] + (b[oth[0]] - a[oth[0]]) * t, a[oth[1]] + (b[oth[1]] - a[oth[1]]) * t))
        if len(pts) == 2:
            segs.append((pts[0], pts[1]))
    return segs


def _ray2d(segs, o, d):
    best = None
    for (ax, ay), (bx, by) in segs:
        ex, ey = bx - ax, by - ay
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        t = ((ax - o[0]) * ey - (ay - o[1]) * ex) / den
        u = ((ax - o[0]) * d[1] - (ay - o[1]) * d[0]) / den
        if t > 1e-6 and -1e-9 <= u <= 1 + 1e-9 and (best is None or t < best):
            best = t
    return best


def _planar_uv(tile, a, b, a0, a1, b0, b1):
    u0, v0, u1, v1 = DCL.tile_inner(tile)
    fa = min(1.0, max(0.0, (a - a0) / (a1 - a0)))
    fb = min(1.0, max(0.0, (b - b0) / (b1 - b0)))
    return (u0 + (u1 - u0) * fa, v0 + (v1 - v0) * fb)


FIREWALL_Z = -1.46            # final frame, pre-scale: in front of the door front edge (-1.436) and of every dash /
FIREWALL_C = (0.0, 1.15)      # bulkhead face (>= -1.33), behind the battery / engine proxies; star centre (x, y)
FIREWALL_RAYS = 72
FIREWALL_TOP = 1.76           # the section is open above (under the hood, hood underside >= 1.80 here): stop below it
COWL_Z = -1.39                # the cowl panel exists from z ~ -1.42 back: strip from the firewall top to it
TRUNK_WALL = ((1.775, 3.712), (1.115, 3.780))   # (y, z) top (rear edge of the loading lip) and bottom of the rear-panel wall
TRUNK_GUTTER_Z = 3.905                           # gutter floor y = bottom y, from the wall to under the bumper top
TRUNK_HALF_W = 1.08
# Tailgate opening, new layout (branch forester/trunkfix-2, docs/reports/trunkfix.md; SUG_OLD_TRUNKWALL=1 = the wall above).
# The source trunk floor (y 1.423) ends at z 3.51 with a ramp up to the tailgate glass line (y ~1.785): with the tailgate
# open it is a lip ~20 cm (real) above the floor, and the TRUNK_WALL plate from its top down to the bumper made a slab in
# the opening (36 cm real above the sill) whose top strip also stuck out through the CLOSED tailgate by up to 56 mm real
# (the tailgate is curved in plan, the plate is flat).
# Now: the ramp faces are laid flat into a floor extension (same faces, UVs, selections; their glass-line points are
# replaced by new points) up to just inside the closed tailgate, and a sill trim goes from that edge down to the bumper
# top, tucked under its front edge. Everything per column from the body paint: the sill front edge E(x) = the frontmost
# paint point with y in SILL_Y, z in SILL_Z (= the tailgate bottom edge, y 1.139, z 3.876 at the centre .. 3.752 at |x| 1.05).
TRUNK_FLOOR_Y = 1.423         # source floor height at its rear edge
TRUNK_FLOOR_Z = 3.51          # source floor rear edge = foot of the ramp (z)
TRUNK_RAMP_TOP_Y = (1.77, 1.80)
TRUNK_FLOOR_BACK = 0.075      # floor extension edge this far in front of E (closed tailgate skin at y 1.423: E - 0.02 .. 0.04)
TRUNK_LIP_MID = 0.035         # sill trim reaches the sill height this far in front of E (tailgate bottom edge = E)
TRUNK_LIP_TUCK = (0.035, 0.03)  # ... and ends this far behind E (z) and below it (y): under the bumper top paint
TRUNK_LIP_HALF_W = 1.08       # sill trim half width about the paint symmetry plane (the opening is +-1.08 at the sill);
                              # E is sampled at |x| <= SILL_X_MAX
TRUNK_COL_MERGE = 0.005       # sill trim columns closer than this are merged (an edge point + its partner's mirror image)
TRUNK_CHEEK_ROWS = (1.423, 1.50, 1.58, 1.62)   # corner cheek rows (y); then a triangle to the glass-line corner
TRUNK_CHEEK_IN = (0.012, 0.015)   # cheek rear edge: this far inboard (x) of the jamb apex / forward (z) of the jamb corner
JAMB_X = (1.05, 1.30)             # jamb search box (|x|, z) in the horizontal section; apex: z > JAMB_APEX_Z
JAMB_Z = (3.5, 3.8)
JAMB_APEX_Z = 3.58
SILL_X_MAX = 1.05
SILL_Y = (1.0, 1.25)
SILL_Z = (3.55, 4.0)
LAMP_PLATE_MARGIN = 0.03
APILLAR_ZONE = ((1.15, 1.75), (1.00, 2.05))     # (|x| >, y >) boxes, z -1.40..-0.20: interior faces checked for inverted
APILLAR_Z = (-1.40, -0.20)                       # winding (clear of the steering wheel y <= 2.014, x <= 1.123 and the dials)
HEADER_ZONE = (2.40, -0.65, -0.30)               # y >, z from, to: headliner front lip (seen from above through the windscreen)


def _sill_edge(ptris, x):
    """Rear sill front edge E at column x (|x| clamped to SILL_X_MAX): (y, z) of the frontmost body paint point in the
    SILL_Y x SILL_Z box of the section x = const. This is where the closed tailgate's bottom edge meets the bumper top."""
    xc = max(-SILL_X_MAX, min(SILL_X_MAX, x))
    segs = _plane_segments(ptris, 0, xc)
    cand = [p for s in segs for p in s if SILL_Y[0] < p[0] < SILL_Y[1] and SILL_Z[0] < p[1] < SILL_Z[1]]
    assert cand, 'no rear sill paint at x %.3f' % xc
    return min(cand, key=lambda p: (round(p[1], 6), -p[0]))


def _sill_edge_sym(ptris, x, rc):
    """E at column x made symmetric about the paint symmetry plane x = rc: the frontmost of E(x) and E(2 rc - x). The
    body paint is the same in the LHD and RHD builds but the RHD cabin (and with it the source floor ramp) is mirrored
    across rc, so everything built from the ramp must be mirror-consistent for rhd_check.py."""
    return min(_sill_edge(ptris, x), _sill_edge(ptris, 2.0 * rc - x), key=lambda e: (e[1], -e[0]))


def _jamb(ptris, y, side):
    """Tailgate jamb on one side at height y, from the horizontal section y = const of the body paint (side * x in JAMB_X,
    z in JAMB_Z): (apex x = the most inboard point with z > JAMB_APEX_Z, i.e. the inner edge of the opening; corner z = the
    rearmost point, where the jamb meets the closed tailgate)."""
    segs = _plane_segments(ptris, 1, y)
    cand = [p for s in segs for p in s if JAMB_X[0] < side * p[0] < JAMB_X[1] and JAMB_Z[0] < p[1] < JAMB_Z[1]]
    apex = [p for p in cand if p[1] > JAMB_APEX_Z]
    assert apex, 'no tailgate jamb paint at y %.3f side %+d' % (y, side)
    return min(apex, key=lambda p: (round(side * p[0], 6), p[1]))[0], max(round(p[1], 6) for p in cand)


def _trunk_ramp_faces(L, itex, off=(0.0, 0.0, 0.0)):
    """Source trunk floor ramp: interior faces whose points all lie on the floor rear edge (y TRUNK_FLOOR_Y, z TRUNK_FLOOR_Z) or
    on the glass line (y in TRUNK_RAMP_TOP_Y, z > 3.55), with points on both. off: added to the points (final frame)."""
    out = []
    for fi, f in enumerate(L.faces):
        if f['tex'] != itex or f['nv'] < 3:
            continue
        ps = [[L.pts[v[0]][k] + off[k] for k in range(3)] for v in f['verts'][:f['nv']]]
        low = [abs(p[1] - TRUNK_FLOOR_Y) < 0.002 and abs(p[2] - TRUNK_FLOOR_Z) < 0.002 for p in ps]
        top = [TRUNK_RAMP_TOP_Y[0] < p[1] < TRUNK_RAMP_TOP_Y[1] and p[2] > 3.55 for p in ps]
        if all(a or b for a, b in zip(low, top)) and any(low) and any(top):
            out.append(fi)
    return out


def trunk_floor_and_sill(L, ptris, itex, imat, rc, log):
    """Tailgate opening, new layout (see TRUNK_FLOOR_BACK): ramp laid flat into a floor extension + double-sided sill trim
    from its edge down under the bumper top. rc = paint symmetry plane (RHD mirror plane, build_assets RHD_C).
    RHD: the ramp faces arrive mirrored across rc; the moved ramp points mirror with them (E is symmetric) and the new
    faces (sill trim, cheeks) come out the same in both builds (symmetric columns / corners), as rhd_check.py expects.
    Returns the new / changed faces."""
    ramp = _trunk_ramp_faces(L, itex)
    assert len(ramp) == 10, 'trunk floor ramp: expected 10 faces, found %d' % len(ramp)
    # 1. floor extension: every glass-line point of the ramp -> a new point at floor height, E - TRUNK_FLOOR_BACK
    seltags = [t for t in L.tags if mlod.is_selection(t[1]) or t[1] in ('#Selected#', '#Lock#')]
    moved = {}
    for fi in ramp:
        f = L.faces[fi]
        for v in f['verts'][:f['nv']]:
            p = L.pts[v[0]]
            if v[0] in moved or not (TRUNK_RAMP_TOP_Y[0] < p[1] < TRUNK_RAMP_TOP_Y[1]):
                continue
            ey, ez = _sill_edge_sym(ptris, p[0], rc)
            npts = len(L.pts)
            ni = mlod.add_point(L, p[0], TRUNK_FLOOR_Y, ez - TRUNK_FLOOR_BACK, p[3])
            for t in seltags:                      # same point selections as the original (it stays for the side trims)
                t[2][ni] = t[2][v[0]]
            assert ni == npts
            moved[v[0]] = ni
    for fi in ramp:
        f = L.faces[fi]
        for v in f['verts'][:f['nv']]:
            if v[0] in moved:
                v[0] = moved[v[0]]
        ps = [L.pts[v[0]][:3] for v in f['verts'][:f['nv']]]
        c = _cross(_sub(ps[1], ps[0]), _sub(ps[2], ps[0]))
        assert _dot(c, c) > 1e-12 and c[1] < 0, 'floor extension face %d not visible from above' % fi
        n = _norm(c)                               # flat face now: one fresh normal (stored normal = cross direction)
        ni = len(L.normals)
        L.normals.append([n[0], n[1], n[2]])
        for v in f['verts'][:f['nv']]:
            v[1] = ni
    edge = sorted((L.pts[i][0], L.pts[i][2]) for i in moved.values())     # floor extension rear edge (x, z)
    w = TRUNK_LIP_HALF_W
    # 2. sill trim columns, symmetric about rc (the same in LHD and RHD): the edge points inside rc +- w and their mirror
    # images (a point and the mirror image of its partner closer than TRUNK_COL_MERGE -> one column at their mean),
    # plus rc +- w. Top of each column = E_sym - TRUNK_FLOOR_BACK, i.e. exactly the floor extension edge at the edge points.
    assert edge[0][0] < rc - w and edge[-1][0] > rc + w, 'floor extension edge narrower than the sill trim'
    xs = sorted([e[0] for e in edge if abs(e[0] - rc) < w] + [2.0 * rc - e[0] for e in edge if abs(e[0] - rc) < w])
    cx = []
    for x in xs:
        if cx and x - cx[-1][-1] < TRUNK_COL_MERGE:
            cx[-1].append(x)
        else:
            cx.append([x])
    cols = [rc - w] + [sum(g) / len(g) for g in cx] + [rc + w]
    prof = []
    for x in cols:
        ey, ez = _sill_edge_sym(ptris, x, rc)
        prof.append(((x, TRUNK_FLOOR_Y, ez - TRUNK_FLOOR_BACK), (x, ey, ez - TRUNK_LIP_MID),
                     (x, ey - TRUNK_LIP_TUCK[1], ez + TRUNK_LIP_TUCK[0])))
    B = Builder(L, itex, imat)

    def quad2(q, vis, uvs):
        # double-sided parts are built as two triangles with the same diagonal on both sides: a non-planar quad and its
        # reversed twin would be split along different diagonals and the back side would peek through (see-through check)
        for t in ((0, 1, 2), (0, 2, 3)):
            B.face([q[i] for i in t], vis, [uvs[i] for i in t])
    # 3. corner cheeks: the ramp also closed the trunk corners between the side trims and the tailgate (else the tail lamp
    # housings show from the cabin, and the inner side of the tailgate jamb, whose paint UV is the lamp image). Per side,
    # at each height y of TRUNK_CHEEK_ROWS: front point = on the side trim's rear edge (the line from the ramp's floor
    # corner, y TRUNK_FLOOR_Y z TRUNK_FLOOR_Z, to its original glass-line corner point; both corners symmetrised about
    # rc, see below); rear point = the jamb from the
    # horizontal paint section at y (_jamb): x = the apex (inner edge of the opening) moved TRUNK_CHEEK_IN[0] inboard,
    # z = the corner (rearmost point, where the jamb meets the closed tailgate) moved TRUNK_CHEEK_IN[1] forward. Quads
    # between consecutive rows (as triangle pairs) + a triangle from the top row to the glass-line corner, double-sided (seen along +-x),
    # liner UV in the (z, y) plane; plus one floor filler triangle (seen from above) between the floor corner, the moved
    # floor-extension corner and the bottom row's rear point.
    low = sorted({tuple(L.pts[v[0]][:3]) for fi in ramp for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]
                  if abs(L.pts[v[0]][1] - TRUNK_FLOOR_Y) < 0.002 and abs(L.pts[v[0]][2] - TRUNK_FLOOR_Z) < 0.002})
    top = sorted(moved, key=lambda i: L.pts[i][0])     # original glass-line points (still used by the side trims)
    top = [tuple(L.pts[top[0]][:3]), tuple(L.pts[top[-1]][:3])]
    mx = lambda p: (2.0 * rc - p[0], p[1], p[2])     # noqa: E731
    avg = lambda p, q: tuple((p[k] + q[k]) / 2.0 for k in range(3))     # noqa: E731
    # corners made symmetric (mean of a corner and the mirror image of the other one; the source ramp is symmetric about
    # rc to ~0.01 mm): the cheeks then come out the same whether the ramp is the LHD one or the RHD mirror image
    corners = ((avg(low[0], mx(low[-1])), avg(top[0], mx(top[-1]))), (avg(low[-1], mx(low[0])), avg(top[-1], mx(top[0]))))
    for fc, tp in corners:
        side = 1.0 if fc[0] > rc else -1.0
        rows = []
        for y in TRUNK_CHEEK_ROWS:
            f = (y - fc[1]) / (tp[1] - fc[1])
            front = tuple(fc[k] + (tp[k] - fc[k]) * f for k in range(3))
            ax, cz = _jamb(ptris, y, side)
            rows.append((front, (ax - side * TRUNK_CHEEK_IN[0], y, cz - TRUNK_CHEEK_IN[1])))
        uv = lambda p: _planar_uv('liner', p[2], p[1], 3.45, 3.75, TRUNK_RAMP_TOP_Y[1], TRUNK_FLOOR_Y)   # noqa: E731
        for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
            q = [a0, a1, b1, b0]
            for vis in ((-side, 0.0, 0.0), (side, 0.0, 0.0)):
                quad2(q, vis, [uv(p) for p in q])
        q = [rows[-1][0], rows[-1][1], tp]
        for vis in ((-side, 0.0, 0.0), (side, 0.0, 0.0)):
            B.face(q, vis, [uv(p) for p in q])
        fl = [fc, (tp[0], TRUNK_FLOOR_Y, _sill_edge_sym(ptris, tp[0], rc)[1] - TRUNK_FLOOR_BACK), rows[0][1]]
        B.face(fl, (0.0, 1.0, 0.0), [_planar_uv('liner', p[0], p[2], -1.2, 1.2, 3.45, 3.75) for p in fl])
        log.append('I2 tailgate corner cheek %s (LOD res %s): rear edge %s' % ('left' if side > 0 else 'right', L.res,
                   ' '.join('(%.3f %.3f %.3f)' % r[1] for r in rows)))
    for a, b in zip(prof, prof[1:]):
        for k in (0, 1):
            q = [a[k], b[k], b[k + 1], a[k + 1]]
            c = _cross(_sub(q[2], q[0]), _sub(q[3], q[1]))
            rear = _norm(c if c[2] + c[1] > 0 else _mul(c, -1.0))   # the side seen from behind (tailgate open)
            for vis, tl in ((rear, 'plastic'), (_mul(rear, -1.0), 'liner')):
                quad2(q, vis, [_planar_uv(tl, p[0], p[1], rc - w, rc + w, TRUNK_FLOOR_Y, prof[0][2][1]) for p in q])
    log.append('I2 tailgate opening (LOD res %s): floor ramp %d faces laid flat at y %.3f (%d new points, edge z %.3f..%.3f), '
               'corner cheeks + sill trim %d columns x %.4f +-%.2f, E z %.3f..%.3f y %.3f..%.3f, %d faces'
               % (L.res, len(ramp), TRUNK_FLOOR_Y, len(moved), min(e[1] for e in edge), max(e[1] for e in edge),
                  len(prof), rc, w, min(p[1][2] for p in prof) + TRUNK_LIP_MID, max(p[1][2] for p in prof) + TRUNK_LIP_MID,
                  min(p[1][1] for p in prof), max(p[1][1] for p in prof), len(B.faces)))
    return ramp + list(B.faces)


def body_closing(L, mats, bowl_tex, log, old_trunkwall=False):
    """I2 panels on a final body visual LOD (pre-scale, final frame). mats: dict(Paint, Interior, ...) -> (tex, mat).
    Returns {name: faces}. Everything is computed from paint / lamp / bowl geometry and fixed positions, which the RHD
    build does not change; the interior-dependent steps are mirror-invariant: the A-pillar trims, and the tailgate opening
    (it reads the source floor ramp, which the RHD build has mirrored, and is built symmetric about the paint plane).
    old_trunkwall (SUG_OLD_TRUNKWALL=1): the tailgate opening wall + gutter of forester/interior (byte-identical)."""
    out = {}
    paint_f = [fi for fi, f in enumerate(L.faces) if f['tex'] == mats['Paint'][0]]
    ptris = face_tris(L, paint_f)
    itex, imat = mats['Interior']
    # ---- firewall: star polygon in the plane z = FIREWALL_Z bounded by the body paint section, double-sided
    segs = _plane_segments(ptris, 2, FIREWALL_Z)
    rad = []
    miss = 0
    for i in range(FIREWALL_RAYS):
        a = 2.0 * math.pi * i / FIREWALL_RAYS
        r = _ray2d(segs, FIREWALL_C, (math.cos(a), math.sin(a)))
        if math.sin(a) > 1e-9:                     # the top is open under the hood: stop at FIREWALL_TOP
            rt = (FIREWALL_TOP - FIREWALL_C[1]) / math.sin(a)
            if r is None or rt < r:
                r = rt + 0.006
        if r is None:
            miss += 1
        rad.append(r)
    for i in range(FIREWALL_RAYS):                 # a ray through a gap: take the smaller neighbour
        if rad[i] is None:
            nb = [rad[j % FIREWALL_RAYS] for j in (i - 1, i + 1) if rad[j % FIREWALL_RAYS] is not None]
            rad[i] = min(nb) if nb else 0.5
    B = Builder(L, itex, imat)
    ring = []
    for i in range(FIREWALL_RAYS):
        a = 2.0 * math.pi * i / FIREWALL_RAYS
        r = rad[i] - 0.006
        ring.append((FIREWALL_C[0] + r * math.cos(a), FIREWALL_C[1] + r * math.sin(a), FIREWALL_Z))
    cen = (FIREWALL_C[0], FIREWALL_C[1], FIREWALL_Z)
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]

    def uv(p):
        return _planar_uv('liner', p[0], p[1], min(xs), max(xs), max(ys), min(ys))
    for i in range(FIREWALL_RAYS):
        a, b = ring[i], ring[(i + 1) % FIREWALL_RAYS]
        for vis in ((0.0, 0.0, -1.0), (0.0, 0.0, 1.0)):
            B.face([cen, a, b], vis, [uv(cen), uv(a), uv(b)])
    # cowl strip: from the firewall top edge (clamped at FIREWALL_TOP, under the closed hood) up/back to the cowl panel
    top = sorted(p for p in ring if abs(p[1] - FIREWALL_TOP) < 1e-6)
    csegs = _plane_segments(ptris, 2, COWL_Z)
    strip = []
    for p in top:
        h = _ray2d(csegs, (p[0], FIREWALL_C[1]), (0.0, 1.0))
        if h is not None and FIREWALL_C[1] + h > FIREWALL_TOP:
            strip.append((p, (p[0], FIREWALL_C[1] + h - 0.008, COWL_Z)))
    for (a0, a1), (b0, b1) in zip(strip, strip[1:]):
        q = [a0, b0, b1, a1]
        for vis in ((0.0, 0.0, -1.0), (0.0, 0.0, 1.0)):
            B.face(q, (0.0, -0.5 * vis[2], vis[2]), [_planar_uv('liner', p[0], p[2], min(xs), max(xs), FIREWALL_Z, COWL_Z) for p in q])
    out['firewall'] = list(B.faces)
    log.append('I2 firewall (LOD res %s): z %.3f, %d rays (%d through gaps), x %.3f..%.3f, y %.3f..%.3f, cowl strip %d '
               'columns, %d faces' % (L.res, FIREWALL_Z, FIREWALL_RAYS, miss, min(xs), max(xs), min(ys), max(ys),
                                      len(strip), len(B.faces)))
    if old_trunkwall:
        # ---- tailgate opening: rear-panel wall from the loading lip down + gutter floor under the bumper top (double-sided)
        B2 = Builder(L, itex, imat)
        (yt, zt), (yb, zb) = TRUNK_WALL
        w = TRUNK_HALF_W
        for vis in ((0.0, 0.3, 1.0), (0.0, -0.3, -1.0)):
            q = [(-w, yt, zt), (w, yt, zt), (w, yb, zb), (-w, yb, zb)]
            tl = 'plastic' if vis[2] > 0 else 'liner'  # the side seen from behind (tailgate open) = rear sill trim
            B2.face(q, vis, [_planar_uv(tl, p[0], p[1], -w, w, yt, yb) for p in q])
        for vis in ((0.0, 1.0, 0.0), (0.0, -1.0, 0.0)):
            q = [(-w, yb, zb), (w, yb, zb), (w, yb, TRUNK_GUTTER_Z), (-w, yb, TRUNK_GUTTER_Z)]
            B2.face(q, vis, [_planar_uv('liner', p[0], p[2], -w, w, zb, TRUNK_GUTTER_Z) for p in q])
        out['trunk_wall'] = list(B2.faces)
        log.append('I2 tailgate opening wall + gutter (LOD res %s): %d faces' % (L.res, len(B2.faces)))
    else:
        # ---- tailgate opening: floor ramp laid flat up to the closed tailgate + sill trim down under the bumper top
        px = [L.pts[v[0]][0] for fi in paint_f for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
        rc = round((min(px) + max(px)) / 2.0, 4)     # paint symmetry plane = build_assets RHD_C (RHD mirror plane)
        out['trunk_sill'] = trunk_floor_and_sill(L, ptris, itex, imat, rc, log)
    if bowl_tex is None:
        return out
    # ---- headlights: the V2 reflector bowls become double-sided, plus a dark backing plate behind each lens
    bowl = [fi for fi, f in enumerate(L.faces) if f['tex'] == bowl_tex]
    out['bowl_twins'] = flip_faces(L, bowl)
    B3 = Builder(L, itex, imat)
    for sel in ('light_left', 'light_right'):
        lens = []
        for fi in mlod.sel_faces(L, sel):
            f = L.faces[fi]
            ps = [L.pts[v[0]][:3] for v in f['verts'][:f['nv']]]
            c = _cross(_sub(ps[1], ps[0]), _sub(ps[2], ps[0]))
            if _dot(c, c) < 1e-18:
                continue
            vis = _norm(_mul(c, -1.0))
            if vis[2] < -0.4 and sum(p[1] for p in ps) / len(ps) > 1.15:
                lens += ps
        side = [fi for fi in bowl if (L.pts[L.faces[fi]['verts'][0][0]][0] > 0) == (sel == 'light_left')]
        zp = max(L.pts[v[0]][2] for fi in side for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]) + 0.01
        x0, x1 = min(p[0] for p in lens) - LAMP_PLATE_MARGIN, max(p[0] for p in lens) + LAMP_PLATE_MARGIN
        y0, y1 = min(p[1] for p in lens) - LAMP_PLATE_MARGIN, max(p[1] for p in lens) + LAMP_PLATE_MARGIN
        q = [(x0, y0, zp), (x1, y0, zp), (x1, y1, zp), (x0, y1, zp)]
        for vis in ((0.0, 0.0, -1.0), (0.0, 0.0, 1.0)):
            B3.face(q, vis, [_planar_uv('liner', p[0], p[1], x0, x1, y1, y0) for p in q])
        log.append('I2 headlight backing %s (LOD res %s): x %.3f..%.3f y %.3f..%.3f at z %.3f'
                   % (sel, L.res, x0, x1, y0, y1, zp))
    out['lamp_plates'] = list(B3.faces)
    return out


def apillar_twins(L, mats, log):
    """A-pillar trims modelled with the visible side toward the body side (seen from behind from the cabin = see-through):
    give them a reversed twin. Rule: interior faces in APILLAR_ZONE (relative to the paint symmetry plane) whose visible
    side faces away from that plane. Called BEFORE the RHD cabin mirroring, so RHD mirrors the twins with the trims."""
    paint_f = [fi for fi, f in enumerate(L.faces) if f['tex'] == mats['Paint'][0]]
    itex = mats['Interior'][0]
    px = [L.pts[v[0]][0] for fi in paint_f for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
    cx = round((min(px) + max(px)) / 2.0, 4)
    az0, az1 = APILLAR_Z
    cand = []
    for fi, f in enumerate(L.faces):
        if f['tex'] != itex or f['nv'] < 3:
            continue
        ps = [L.pts[v[0]][:3] for v in f['verts'][:f['nv']]]
        cc = [sum(p[k] for p in ps) / len(ps) for k in range(3)]
        c = _cross(_sub(ps[1], ps[0]), _sub(ps[2], ps[0]))
        if _dot(c, c) < 1e-18:
            continue
        vis = _norm(_mul(c, -1.0))
        if cc[1] > HEADER_ZONE[0] and HEADER_ZONE[1] < cc[2] < HEADER_ZONE[2]:
            cand.append(fi)                        # headliner front lip (thin strip): seen from above through the windscreen
            continue
        if not (az0 < cc[2] < az1 and any(abs(cc[0] - cx) > bx and cc[1] > by for bx, by in APILLAR_ZONE)):
            continue
        if vis[0] * (cc[0] - cx) > 0.2 * abs(cc[0] - cx):
            cand.append(fi)
    tw = flip_faces(L, cand)
    log.append('I2a A-pillar zone + headliner front lip (LOD res %s): %d interior faces seen from behind -> twins'
               % (L.res, len(cand)))
    return tw


# ------------------------------------------------------------------------------------------- visual-2: dashboard end caps
# Owner, in game: through the open front passenger door the side of the dashboard is open (an empty cavity). The source
# dashboard is a shell: top (y 1.821), rear face (z ~ -0.94) and the lower slope down to y ~1.245 end at |x - c| ~1.33..1.37
# with nothing between them and the firewall (z -1.46): seen from the door opening one looks into the dash. Cap: one
# surface per end, row by row (horizontal sections of the interior at DASHCAP_ROWS heights): x = the outermost dash point
# of the row - DASHCAP_IN, from the rear dash surface (- DASHCAP_TUCK, inside the dash) forward to the firewall or to the
# cowl paint, whichever is nearer (+ DASHCAP_FRONT_GAP). Visible toward the door. Built BEFORE the RHD cabin mirroring (R2):
# the caps are interior faces of their own (own points), so RHD mirrors them with the dashboard.
DASHCAP_Y = (1.25, 1.815)        # rows (final frame, pre-scale): bottom of the lower slope .. under the dash top (1.821)
DASHCAP_ROWS = 24
DASHCAP_BOX = (1.0, 1.45, -1.40, -0.85)   # dash end search: |x - c| from, to; z from, to
DASHCAP_IN = 0.004
DASHCAP_TUCK = 0.003
DASHCAP_FRONT_GAP = 0.006


def dash_caps(L, mats, log):
    paint_f = [fi for fi, f in enumerate(L.faces) if f['tex'] == mats['Paint'][0]]
    itex, imat = mats['Interior']
    int_f = [fi for fi, f in enumerate(L.faces) if f['tex'] == itex]
    px = [L.pts[v[0]][0] for fi in paint_f for v in L.faces[fi]['verts'][:L.faces[fi]['nv']]]
    cx = round((min(px) + max(px)) / 2.0, 4)
    itris = face_tris(L, int_f)
    ptris = face_tris(L, paint_f)
    B = Builder(L, itex, imat)
    y0, y1 = DASHCAP_Y
    stats = []
    for s in (1.0, -1.0):
        rows = []
        for r in range(DASHCAP_ROWS):
            y = y0 + (y1 - y0) * r / (DASHCAP_ROWS - 1)
            pts = []
            for a, b in _plane_segments(itris, 1, y):
                for p in (a, b):
                    d = s * (p[0] - cx)
                    if DASHCAP_BOX[0] < d < DASHCAP_BOX[1] and DASHCAP_BOX[2] < p[1] < DASHCAP_BOX[3]:
                        pts.append((d, p[1]))
            if not pts:
                rows.append(None)
                continue
            xe = max(d for d, z in pts)
            zr = max(z for d, z in pts if d > xe - 0.03)
            xs = cx + s * (xe - DASHCAP_IN)
            zf = FIREWALL_Z
            for (a, b) in _plane_segments(ptris, 1, y):           # cowl paint between the firewall and the dash
                if (a[0] - xs) * (b[0] - xs) <= 0 and a[0] != b[0]:
                    z = a[1] + (b[1] - a[1]) * (xs - a[0]) / (b[0] - a[0])
                    if FIREWALL_Z < z < zr - 0.02:
                        zf = max(zf, z)
            rows.append((xs, y, zr - DASHCAP_TUCK, zf + DASHCAP_FRONT_GAP))
        nf = len(B.faces)
        for a, b in zip(rows, rows[1:]):
            if a is None or b is None:
                continue
            q = [(a[0], a[1], a[2]), (a[0], a[1], a[3]), (b[0], b[1], b[3]), (b[0], b[1], b[2])]
            uv = [_planar_uv('plastic', p[2], p[1], FIREWALL_Z, -0.90, y1, y0) for p in q]
            for t in ((0, 1, 2), (0, 2, 3)):
                B.face([q[i] for i in t], (s, 0.0, 0.0), [uv[i] for i in t])
        ok = [r for r in rows if r]
        stats.append('%s: %d faces, %d/%d rows, |x-c| %.3f..%.3f, rear z %.3f..%.3f, front z %.3f..%.3f'
                     % ('+x' if s > 0 else '-x', len(B.faces) - nf, len(ok), DASHCAP_ROWS,
                        min(abs(r[0] - cx) for r in ok), max(abs(r[0] - cx) for r in ok),
                        min(r[2] for r in ok), max(r[2] for r in ok), min(r[3] for r in ok), max(r[3] for r in ok)))
    log.append('V2-2 dashboard end caps (LOD res %s): %s' % (L.res, '; '.join(stats)))
    return B.faces


# ------------------------------------------------------------------------------------------- visual-2: tailgate card
# Owner, in game: the door cards are there, the tailgate has no inner trim (only the reversed twin of its paint). Card:
# like the door cards (grid on the inner side of the skin, edge strips back to the skin, a pull handle), built in the
# tailgate item (local frame = source frame - centre), on the lower panel between TG_Y_BOT (above the trunk floor, final
# y 1.423) and the glass bottom - TG_GLASS_GAP, within +-TG_HALF_W of the paint symmetry plane (the opening is +-1.08 at
# the sill: the card passes through it when the tailgate closes). Rays along z (the tailgate inner side faces -z).
TG_Y_BOT = 1.47
TG_GLASS_GAP = 0.035
TG_T = 0.060                  # card this far in front of the skin (pre-scale; 3.4 cm real)
TG_HALF_W = 1.00
TG_MARGIN = 0.05              # inset from the skin outline (x)
TG_ROWS = 8
TG_COLS = 17
TG_BAND = (1.50, 1.725)       # the card height range is drawn with this band of the door-card tile (grained plastic)
# (name, x from, to (about the paint plane), y from, to (final), depth from, to (from the card toward the cabin), tile)
TG_FEATURES = [
    ('grip_bezel', -0.130, 0.130, 1.500, 1.575, 0.000, 0.008, 'bezel'),
    ('grip_post_l', -0.110, -0.085, 1.515, 1.560, 0.000, 0.040, 'handle'),
    ('grip_post_r', 0.085, 0.110, 1.515, 1.560, 0.000, 0.040, 'handle'),
    ('grip_bar', -0.110, 0.110, 1.515, 1.560, 0.040, 0.060, 'handle'),
]


def tailgate_card(sub, n0, centre, obstacles, dy, axis_x, tex, mat, log, old_trim=False):
    """sub: tailgate visual LOD (local frame), n0: its original faces; obstacles: body triangles (doors closed, local
    frame); dy: final y = source y + dy; axis_x: paint symmetry plane x (source frame). Returns (faces, (lo, hi))."""
    perm = lambda p: (p[2], p[1], p[0])            # noqa: E731  XRay casts along its first coordinate: here z
    paint = [fi for fi in range(n0) if 'glass' not in sub.faces[fi]['mat']]
    glass = [fi for fi in range(n0) if 'glass' in sub.faces[fi]['mat']]
    skin_ray = XRay([tuple(perm(p) for p in t) for t in face_tris(sub, paint)])
    obs_ray = XRay([tuple(perm(p) for p in t) for t in obstacles])
    cy = centre[1]
    xc = axis_x - centre[0]

    def yl(y_final):
        return y_final - dy - cy

    def yf(y_local):
        return y_local + dy + cy
    gy = min(sub.pts[v[0]][1] for fi in glass for v in sub.faces[fi]['verts'][:sub.faces[fi]['nv']])
    y_top = gy - TG_GLASS_GAP
    y_bot = yl(TG_Y_BOT)
    assert y_top - y_bot > 0.15, ('tailgate card too low', yf(y_bot), yf(y_top))

    def skin(x, y):
        h = skin_ray.hits(y, x)
        return max(h) if h else None

    def half(y):
        """half width about xc where the skin exists at height y (1 cm steps), minus TG_MARGIN, at most TG_HALF_W."""
        w = []
        for s in (1.0, -1.0):
            k = 0
            while skin(xc + s * 0.01 * (k + 1), y) is not None and k < 200:
                k += 1
            w.append(0.01 * k)
        return min(min(w) - TG_MARGIN, TG_HALF_W)
    rows = [y_bot + (y_top - y_bot) * r / (TG_ROWS - 1) for r in range(TG_ROWS)]
    hw = [half(y) for y in rows]
    hw = [min(hw[k] for k in (r - 1, r, r + 1) if 0 <= k < TG_ROWS) for r in range(TG_ROWS)]
    W = max(hw)
    grid = []
    push_n = 0
    for r, y in enumerate(rows):
        row = []
        for k in range(TG_COLS):
            x = xc - hw[r] + 2.0 * hw[r] * k / (TG_COLS - 1)
            zs = skin(x, y)
            assert zs is not None, ('tailgate skin missing', x, y)
            need = zs - TG_T
            for dy_ in (-0.04, 0.0, 0.04):
                for dx_ in (-0.04, 0.0, 0.04):
                    for z in obs_ray.hits(y + dy_, x + dx_):
                        if zs - 0.5 < z < zs - 0.01:
                            need = max(need, z + CARD_CLEAR)
            z = min(need, zs - CARD_MIN_DEPTH)
            push_n += z > zs - TG_T + 1e-6
            if not old_trim and (r in (0, TG_ROWS - 1) or k in (0, TG_COLS - 1)):
                # Ближняя к краю полоса плавно уходит к наружной панели двери.
                z = min(z + 0.018, zs - CARD_MIN_DEPTH)
            row.append([x, y, z, zs])
        grid.append(row)
    B = Builder(sub, tex, mat)
    inward = (0.0, 0.0, -1.0)
    tu0, tv0, tu1, tv1 = DCL.tile_inner('card_front')
    b0, b1 = TG_BAND

    def card_uv(p):
        fu = (p[0] - (xc - W)) / (2.0 * W)
        ym = b1 - (yf(p[1]) - yf(y_bot)) / (yf(y_top) - yf(y_bot)) * (b1 - b0)
        fv = (DCL.CARD_Y_TOP - ym) / (DCL.CARD_Y_TOP - DCL.CARD_Y_BOT)
        return (tu0 + (tu1 - tu0) * min(1.0, max(0.0, fu)), tv0 + (tv1 - tv0) * min(1.0, max(0.0, fv)))
    P = lambda g: (g[0], g[1], g[2])                 # noqa: E731
    grip_y = 1
    grip_x = TG_COLS // 2 - 1
    for r in range(TG_ROWS - 1):
        for k in range(TG_COLS - 1):
            if not old_trim and grip_y <= r < grip_y + 2 and grip_x <= k < grip_x + 2:
                continue
            q = [P(grid[r][k]), P(grid[r][k + 1]), P(grid[r + 1][k + 1]), P(grid[r + 1][k])]
            B.face(q, inward, [card_uv(p) for p in q])
    if not old_trim:
        _tailgate_grip(B, grid, grip_x, grip_y, inward)
    # edge strips: card outline -> just in front of the skin
    ring = [grid[0][k] for k in range(TG_COLS)] + [grid[r][TG_COLS - 1] for r in range(1, TG_ROWS)] + \
           [grid[TG_ROWS - 1][k] for k in range(TG_COLS - 2, -1, -1)] + [grid[r][0] for r in range(TG_ROWS - 2, 0, -1)]
    mx_ = sum(g[0] for g in ring) / len(ring)
    my_ = sum(g[1] for g in ring) / len(ring)
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        wa = (a[0], a[1], a[3] - RETURN_GAP)
        wb = (b[0], b[1], b[3] - RETURN_GAP)
        if wa[2] - a[2] < 0.004 or wb[2] - b[2] < 0.004:
            continue
        e = (b[0] - a[0], b[1] - a[1])
        nrm = (e[1], -e[0])
        if nrm[0] * (0.5 * (a[0] + b[0]) - mx_) + nrm[1] * (0.5 * (a[1] + b[1]) - my_) < 0:
            nrm = (-nrm[0], -nrm[1])
        B.quad_tile([P(a), P(b), wb, wa], (nrm[0], nrm[1], 0.0), 'plastic')

    if old_trim:
        def card_z(x, y):
            """card surface z at (x, y): bilinear in the grid."""
            t = (y - rows[0]) / (rows[1] - rows[0])
            r = min(TG_ROWS - 2, max(0, int(t)))
            w = min(1.0, max(0.0, t - r))
            out = []
            for rr in (r, r + 1):
                f = (x - (xc - hw[rr])) / (2.0 * hw[rr]) * (TG_COLS - 1)
                k = min(TG_COLS - 2, max(0, int(f)))
                u = min(1.0, max(0.0, f - k))
                out.append(grid[rr][k][2] * (1 - u) + grid[rr][k + 1][2] * u)
            return out[0] * (1 - w) + out[1] * w
        for name, x0, x1, fy0, fy1, d0, d1, tile in TG_FEATURES:
            ya, yb = yl(fy0), yl(fy1)
            xa, xb = xc + x0, xc + x1
            zz = [card_z(x, y) for x in (xa, 0.5 * (xa + xb), xb) for y in (ya, yb)]
            back = max(zz) + 0.006 if d0 == 0.0 else min(zz) - d0
            front = min(zz) - d1
            B.box((xa, ya, front), (xb, yb, back), tile, skip=('+z',) if d0 == 0.0 else ())
    faces = B.faces
    lo_ = [min(sub.pts[B.pidx[k]][i] for k in B.pidx) for i in range(3)]
    hi_ = [max(sub.pts[B.pidx[k]][i] for k in B.pidx) for i in range(3)]
    log.append('V2-3 tailgate card: %d faces (%d features), y %.3f..%.3f (final, pre-scale), half width %.3f..%.3f about '
               'x %.4f, depth %.3f, %d of %d grid points pushed toward the skin by body geometry'
               % (len(faces), len(TG_FEATURES) if old_trim else 1, yf(y_bot), yf(y_top), min(hw), max(hw), axis_x, TG_T, push_n,
                  TG_ROWS * TG_COLS))
    return faces, (lo_, hi_)


def _tailgate_grip(builder, grid, x, y, visible):
    """Утопленная ручка внутри четырёх ячеек: фаска с общей кромкой карты и дно."""
    ring_grid = ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1))
    rim = [tuple(grid[y + dy][x + dx][:3]) for dx, dy in ring_grid]
    cx, cy, cz, _ = grid[y + 1][x + 1]
    inset = []
    for px, py, pz in rim:
        qx = cx + (px - cx) * 0.78
        qy = cy + (py - cy) * 0.58
        inset.append((qx, qy, cz + (pz - cz) * 0.72 + 0.024))
    for i, a in enumerate(rim):
        j = (i + 1) % len(rim)
        builder.quad_tile((a, rim[j], inset[j], inset[i]), visible, 'bezel')
    z = cz + 0.024
    for i, a in enumerate(inset):
        b = inset[(i + 1) % len(inset)]
        uv = [_planar_uv('handle', p[0], p[1], inset[0][0], inset[2][0], inset[4][1], inset[0][1])
              for p in (a, b, (cx, cy, z))]
        builder.face((a, b, (cx, cy, z)), visible, uv)
