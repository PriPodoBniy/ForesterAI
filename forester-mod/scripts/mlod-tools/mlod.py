"""Minimal MLOD (Object Builder .p3d) reader/writer.

Layout as written by Object Builder 2.3 (verified by round-trip on the real file):
  'MLOD' u32 version(257) u32 nLods
  per LOD: 'P3DM' u32 28 u32 256 u32 nPoints u32 nNormals u32 nFaces u32 flags
           points: 3f + u32 flags;  normals: 3f;
           faces: u32 nv, 4 x (u32 point,u32 normal,f u,f v), u32 flags, asciiz tex, asciiz mat
           'TAGG' (once), then tags: u8 active, asciiz name, u32 size, data ... '#EndOfFile#'
           f32 resolution
"""
import struct


def _cstr(b, o):
    e = b.index(b'\0', o)
    return b[o:e].decode('latin1'), e + 1


class Lod:
    pass


def parse(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'MLOD'
    ver, n = struct.unpack_from('<II', b, 4)
    o = 12
    lods = []
    for _ in range(n):
        assert b[o:o + 4] == b'P3DM'
        o += 4
        L = Lod()
        hs, v = struct.unpack_from('<II', b, o); o += 8
        np_, nn, nf, L.flags = struct.unpack_from('<IIII', b, o); o += 16
        L.pts = []
        for _ in range(np_):
            x, y, z, f = struct.unpack_from('<fffI', b, o); o += 16
            L.pts.append([x, y, z, f])
        L.normals = []
        for _ in range(nn):
            L.normals.append(list(struct.unpack_from('<fff', b, o))); o += 12
        L.faces = []   # each: dict(nv, verts=[(pi,ni,u,v)x4], flags, tex, mat)
        for _ in range(nf):
            nv, = struct.unpack_from('<I', b, o); o += 4
            verts = []
            for k in range(4):
                pi, ni, u, vv = struct.unpack_from('<IIff', b, o); o += 16
                verts.append([pi, ni, u, vv])
            fl, = struct.unpack_from('<I', b, o); o += 4
            tex, o = _cstr(b, o)
            mat, o = _cstr(b, o)
            L.faces.append(dict(nv=nv, verts=verts, flags=fl, tex=tex, mat=mat))
        assert b[o:o + 4] == b'TAGG'
        o += 4
        L.tags = []     # [active, name, bytearray]
        while True:
            act = b[o]; o += 1
            name, o = _cstr(b, o)
            sz, = struct.unpack_from('<I', b, o); o += 4
            L.tags.append([act, name, bytearray(b[o:o + sz])]); o += sz
            if name == '#EndOfFile#':
                break
        L.res, = struct.unpack_from('<f', b, o); o += 4
        lods.append(L)
    assert o == len(b), (o, len(b))
    return lods


def write(lods, path):
    out = bytearray(b'MLOD')
    out += struct.pack('<II', 257, len(lods))
    for L in lods:
        out += b'P3DM'
        out += struct.pack('<II', 28, 256)
        out += struct.pack('<IIII', len(L.pts), len(L.normals), len(L.faces), L.flags)
        for p in L.pts:
            out += struct.pack('<fffI', *p)
        for nrm in L.normals:
            out += struct.pack('<fff', *nrm)
        for f in L.faces:
            out += struct.pack('<I', f['nv'])
            for v in f['verts']:
                out += struct.pack('<IIff', *v)
            out += struct.pack('<I', f['flags'])
            out += f['tex'].encode('latin1') + b'\0' + f['mat'].encode('latin1') + b'\0'
        out += b'TAGG'
        for act, name, data in L.tags:
            out += bytes([act]) + name.encode('latin1') + b'\0' + struct.pack('<I', len(data)) + bytes(data)
        out += struct.pack('<f', L.res)
    open(path, 'wb').write(out)


# ---- editing helpers -------------------------------------------------------

def get_tag(L, name):
    for t in L.tags:
        if t[1] == name:
            return t
    return None


def is_selection(name):
    return not name.startswith('#')


def add_point(L, x, y, z, flags=0):
    """Append a point; extend all per-point arrays. Returns index."""
    idx = len(L.pts)
    L.pts.append([x, y, z, flags])
    for act, name, data in L.tags:
        if is_selection(name) or name == '#Selected#' or name == '#Lock#':
            npold = idx
            data[npold:npold] = b'\0'
        elif name == '#Mass#':
            data[idx * 4:idx * 4] = struct.pack('<f', 0.0)
    return idx


def add_face(L, pidx, flags=0, tex='', mat='', normal=(0.0, 1.0, 0.0)):
    """Append a face (3 or 4 points). Returns face index. Extends per-face arrays."""
    ni = len(L.normals)
    L.normals.append(list(normal))
    verts = [[p, ni, 0.0, 0.0] for p in pidx]
    while len(verts) < 4:
        verts.append([0, 0, 0.0, 0.0])
    fi = len(L.faces)
    L.faces.append(dict(nv=len(pidx), verts=verts, flags=flags, tex=tex, mat=mat))
    npts = len(L.pts)
    for act, name, data in L.tags:
        if is_selection(name) or name == '#Selected#' or name == '#Lock#':
            data.extend(b'\0')                      # face weights follow point weights
        elif name == '#UVSet#':
            data.extend(b'\0' * (8 * len(pidx)))
    return fi


def new_selection(L, name, points=(), faces=()):
    """Create or extend a named selection."""
    t = get_tag(L, name)
    if t is None:
        data = bytearray(len(L.pts) + len(L.faces))
        # insert before #EndOfFile# but after other selections
        pos = len(L.tags) - 1
        t = [1, name, data]
        L.tags.insert(pos, t)
    data = t[2]
    for p in points:
        data[p] = 1
    for f in faces:
        data[len(L.pts) + f] = 1
        for k in range(L.faces[f]['nv']):
            data[L.faces[f]['verts'][k][0]] = 1
    return t


def rename_selection(L, old, new):
    t = get_tag(L, old)
    if t:
        t[1] = new
    return t


def sel_points(L, name):
    t = get_tag(L, name)
    if not t:
        return []
    return [i for i in range(len(L.pts)) if t[2][i]]


def sel_faces(L, name):
    t = get_tag(L, name)
    if not t:
        return []
    n = len(L.pts)
    return [i for i in range(len(L.faces)) if t[2][n + i]]


# ---- extra helpers (v2) -----------------------------------------------------

def new_lod(res, flags=0):
    L = Lod()
    L.pts = []; L.normals = []; L.faces = []; L.flags = flags; L.res = res
    L.tags = [[1, '#EndOfFile#', bytearray()]]
    return L


def subset_lod(L, face_ids):
    """Return a new Lod with only the given faces (points/normals remapped, selections filtered)."""
    face_ids = list(face_ids)
    used = []
    seen = {}
    for fi in face_ids:
        f = L.faces[fi]
        for k in range(f['nv']):
            p = f['verts'][k][0]
            if p not in seen:
                seen[p] = len(used); used.append(p)
    N = Lod()
    N.flags = L.flags; N.res = L.res
    N.pts = [list(L.pts[p]) for p in used]
    N.normals = []
    nmap = {}
    N.faces = []
    for fi in face_ids:
        f = L.faces[fi]
        verts = []
        for k in range(4):
            pi, ni, u, v = f['verts'][k]
            if k < f['nv']:
                if ni not in nmap:
                    nmap[ni] = len(N.normals); N.normals.append(list(L.normals[ni]))
                verts.append([seen[pi], nmap[ni], u, v])
            else:
                verts.append([0, 0, 0.0, 0.0])
        N.faces.append(dict(nv=f['nv'], verts=verts, flags=f['flags'], tex=f['tex'], mat=f['mat']))
    npo = len(L.pts)
    # per-face byte offsets in UVSet data (4-byte id header + 8*nv per face)
    uv_off = []
    o = 4
    for f in L.faces:
        uv_off.append(o); o += 8 * f['nv']
    N.tags = []
    for act, name, data in L.tags:
        if name == '#EndOfFile#':
            continue
        if name == '#Mass#':
            nd = bytearray()
            for p in used:
                nd += data[p * 4:p * 4 + 4]
            N.tags.append([act, name, nd])
        elif name == '#UVSet#':
            nd = bytearray(data[:4])
            for fi in face_ids:
                nd += data[uv_off[fi]:uv_off[fi] + 8 * L.faces[fi]['nv']]
            N.tags.append([act, name, nd])
        elif name == '#SharpEdges#':
            nd = bytearray()
            for i in range(0, len(data) - 7, 8):
                a, b = struct.unpack_from('<II', data, i)
                if a in seen and b in seen:
                    nd += struct.pack('<II', seen[a], seen[b])
            N.tags.append([act, name, nd])
        elif name.startswith('#') and name not in ('#Selected#', '#Lock#'):
            N.tags.append([act, name, bytearray(data)])
        else:
            nd = bytearray(data[p] for p in used) + bytearray(data[npo + fi] for fi in face_ids)
            if name in ('#Selected#', '#Lock#') or any(nd):
                N.tags.append([act, name, nd])
    N.tags.append([1, '#EndOfFile#', bytearray()])
    return N


def translate(L, dx, dy, dz):
    for p in L.pts:
        p[0] += dx; p[1] += dy; p[2] += dz


def add_box(L, sel_names, x0, x1, y0, y1, z0, z1):
    p = [add_point(L, x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    def i(xi, yi, zi): return p[xi * 4 + yi * 2 + zi]
    quads = [([i(0, 0, 0), i(0, 1, 0), i(0, 1, 1), i(0, 0, 1)], (-1, 0, 0)),
             ([i(1, 0, 0), i(1, 0, 1), i(1, 1, 1), i(1, 1, 0)], (1, 0, 0)),
             ([i(0, 0, 0), i(0, 0, 1), i(1, 0, 1), i(1, 0, 0)], (0, -1, 0)),
             ([i(0, 1, 0), i(1, 1, 0), i(1, 1, 1), i(0, 1, 1)], (0, 1, 0)),
             ([i(0, 0, 0), i(1, 0, 0), i(1, 1, 0), i(0, 1, 0)], (0, 0, -1)),
             ([i(0, 0, 1), i(0, 1, 1), i(1, 1, 1), i(1, 0, 1)], (0, 0, 1))]
    fs = [add_face(L, q, 0, '', '', n) for q, n in quads]
    for s in sel_names:
        new_selection(L, s, points=p, faces=fs)
    return p, fs


def add_prism(L, sel_names, cx, cy, cz, r, hw, n=12):
    """Convex n-gon prism, axis along X, centre (cx,cy,cz), radius r, half width hw."""
    import math
    ring0 = []; ring1 = []
    for k in range(n):
        a = 2 * math.pi * k / n
        y = cy + r * math.cos(a); z = cz + r * math.sin(a)
        ring0.append(add_point(L, cx - hw, y, z)); ring1.append(add_point(L, cx + hw, y, z))
    fs = []
    for k in range(n):
        k2 = (k + 1) % n
        fs.append(add_face(L, [ring0[k], ring0[k2], ring1[k2], ring1[k]], 0, '', '', (0, 1, 0)))
    for k in range(1, n - 1):
        fs.append(add_face(L, [ring0[0], ring0[k + 1], ring0[k]], 0, '', '', (-1, 0, 0)))
        fs.append(add_face(L, [ring1[0], ring1[k], ring1[k + 1]], 0, '', '', (1, 0, 0)))
    for s in sel_names:
        new_selection(L, s, points=ring0 + ring1, faces=fs)


def add_prop(L, k, v):
    data = bytearray(128)
    data[0:len(k)] = k.encode(); data[64:64 + len(v)] = v.encode()
    L.tags.insert(len(L.tags) - 1, [1, '#Property#', data])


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
    fgroups = {}
    for k, fc in enumerate(L.faces):
        fgroups.setdefault(f2(fc['verts'][0][0]), []).append(k)
    for root, pts in sorted(groups.items(), key=lambda kv: min(kv[1])):
        fcs = fgroups.get(root)
        if not fcs:
            continue
        n += 1
        new_selection(L, 'Component%02d' % n, points=pts, faces=fcs)
    return n
