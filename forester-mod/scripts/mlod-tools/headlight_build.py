"""Видимые линзы, отражатели и посадочные места ламп SUG_Forester."""
from collections import Counter, defaultdict
import math

import interior_build as ib
import mlod


LENS_UV = (0.084, 0.138, 0.033, 0.096)
BACK_UV = {
    'light_left': (0.924, 0.959, 0.285, 0.346),
    'light_right': (0.508, 0.542, 0.056, 0.122),
}
LENS_TEX = '#(argb,8,8,3)color(0.85,0.9,0.95,0.4,CA)'
GASKET_TEX = '#(argb,8,8,3)color(0.033,0.034,0.037,1,CO)'
SEAL_TEX = '#(argb,8,8,3)color(0.045,0.046,0.050,1,CO)'
REFLECTOR_TEX = '#(argb,8,8,3)color(0.46,0.47,0.49,1,CO)'
SOCKET_TEX = '#(argb,8,8,3)color(0.15,0.16,0.17,1,CO)'


def _uv_in(face, box):
    u0, u1, v0, v1 = box
    return all(u0 < u < u1 and v0 < v < v1 for _, _, u, v in face['verts'][:face['nv']])


def _points(lod, face):
    return [tuple(lod.pts[v[0]][:3]) for v in face['verts'][:face['nv']]]


def source_lenses(lod, face_ids, lift, shift):
    """Оба острова UV переднего стекла, без бампера и обратной стенки."""
    out = {'light_left': [], 'light_right': []}
    for fi in face_ids:
        f = lod.faces[fi]
        if not _uv_in(f, LENS_UV):
            continue
        ps = _points(lod, f)
        if not all(0.6 < abs(x) < 1.5 and 1.17 < y + lift < 1.48 and z + shift < -3.23 for x, y, z in ps):
            continue
        out['light_left' if ps[0][0] > 0 else 'light_right'].append(fi)
    assert all(len(ids) == 45 for ids in out.values()), ('переднее стекло фары', {s: len(fs) for s, fs in out.items()})
    return out


def _lens_ring(lod, ids):
    """Сваренный контур стекла в порядке обхода."""
    positions = {}
    edges = Counter()
    for fi in ids:
        keys = []
        for p in _points(lod, lod.faces[fi]):
            key = tuple(round(x, 5) for x in p)
            positions.setdefault(key, p)
            keys.append(key)
        edges.update(tuple(sorted((a, b))) for a, b in zip(keys, keys[1:] + keys[:1]))
    neighbours = defaultdict(list)
    for (a, b), count in edges.items():
        if count == 1:
            neighbours[a].append(b)
            neighbours[b].append(a)
    assert len(neighbours) == 21 and all(len(adj) == 2 for adj in neighbours.values()), 'контур фары изменился'
    first = min(neighbours)
    ring = [first]
    prev, current = first, min(neighbours[first])
    while current != first:
        assert current not in ring, 'незамкнутый контур фары'
        ring.append(current)
        a, b = neighbours[current]
        prev, current = current, b if a == prev else a
    assert len(ring) == len(neighbours), 'несколько контуров фары'
    return [positions[p] for p in ring]


def _back_faces(lod, lens_sel, lift_adjust):
    side = 1 if lens_sel == 'light_left' else -1
    box = BACK_UV[lens_sel]
    out = []
    for fi, f in enumerate(lod.faces):
        if _uv_in(f, box) and all(side * x > 0.58 and 1.13 < y - lift_adjust < 1.48 and z < -3.20
                                  for x, y, z in _points(lod, f)):
            out.append(fi)
    assert len(out) == 7, ('задняя стенка фары', lens_sel, len(out))
    return out


def _mount_light(lod, lens_sel, proxy_sel, lens_mat, reflector_mat, ray_z, log):
    glass = mlod.sel_faces(lod, lens_sel)
    outline = _lens_ring(lod, glass)
    glass_tris = ib.face_tris(lod, glass)
    for i in glass:
        lod.faces[i]['tex'] = LENS_TEX
        lod.faces[i]['mat'] = lens_mat
    pf, = mlod.sel_faces(lod, proxy_sel)
    pi = [v[0] for v in lod.faces[pf]['verts'][:3]]
    ox, oy, oz = lod.pts[pi[0]][:3]
    zfront = min(ray_z(glass_tris, ox, oy))
    socket_z = zfront + 0.178
    for p in pi:
        lod.pts[p][2] += socket_z - oz

    # От профиля линзы к вогнутой чаше. Радиус патрона 2.2 см после масштабирования.
    # Передний край сдвинут за стекло на 5 мм в координатах исходной модели.
    lip = [(x, y, z + 0.005) for x, y, z in outline]
    mouth = [(ox + (x - ox) * 0.92, oy + (y - oy) * 0.92, z + 0.020) for x, y, z in outline]
    curved = [(ox + (x - ox) * 0.65, oy + (y - oy) * 0.65,
               min(ray_z(glass_tris, ox + (x - ox) * 0.65, oy + (y - oy) * 0.65)) + 0.084)
              for x, y, _ in outline]
    collar = []
    socket = []
    for x, y, _ in outline:
        angle = math.atan2((y - oy) / 0.145, (x - ox) / 0.33)
        dx, dy = math.cos(angle), math.sin(angle)
        collar.append((ox + 0.058 * dx, oy + 0.058 * dy, zfront + 0.192))
        socket.append((ox + 0.039 * dx, oy + 0.039 * dy, socket_z))

    builder = ib.Builder(lod, REFLECTOR_TEX, reflector_mat)
    visible = (0.0, 0.0, -1.0)
    for a, b, tex in ((lip, mouth, SEAL_TEX), (mouth, curved, REFLECTOR_TEX),
                      (curved, collar, REFLECTOR_TEX), (collar, socket, SOCKET_TEX)):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            # Треугольники дают однозначную диагональ для изогнутых колец.
            for tri in ((a[i], a[j], b[j]), (a[i], b[j], b[i])):
                builder.face(tri, visible, [(0.0, 0.0)] * 3, tex=tex)
    centre = (ox, oy, socket_z + 0.002)
    for a, b in zip(socket, socket[1:] + socket[:1]):
        builder.face((a, b, centre), visible, [(0.0, 0.0)] * 3, tex=SEAL_TEX)
    # Чаша закрывает фару и со стороны открытого капота.
    ib.flip_faces(lod, builder.faces)
    log.append('фара %s (LOD %s): стекло %d, контур %d, посадка лампы %.3f за стеклом, граней чаши %d'
               % (lens_sel, lod.res, len(glass), len(outline), socket_z - zfront, len(builder.faces)))


def _shade_gaskets(lod, lift_adjust, material):
    # Узкие исходные полосы вдоль стекла. На атласе краски здесь остались
    # запечённые блики, которые после снятия прозрачности выглядят белыми зубцами.
    bands = ((1.164, 1.190), (1.462, 1.494))
    changed = 0
    for f in lod.faces:
        if not f['tex'].endswith('forester_paint_co.paa'):
            continue
        ps = _points(lod, f)
        for low, high in bands:
            if all(0.65 < abs(x) < 1.5 and low < y - lift_adjust < high and z < -3.21 for x, y, z in ps):
                f['tex'] = GASKET_TEX
                f['mat'] = material
                changed += 1
                break
    return changed


def build(lod, lights, lens_mat, reflector_mat, ray_z, lift_adjust, log):
    back = {fi for sel, _ in lights for fi in _back_faces(lod, sel, lift_adjust)}
    lod = mlod.subset_lod(lod, [fi for fi in range(len(lod.faces)) if fi not in back])
    gasket_count = _shade_gaskets(lod, lift_adjust, reflector_mat)
    log.append('канты фар (LOD %s): %d непрозрачных граней' % (lod.res, gasket_count))
    for lens_sel, proxy_sel in lights:
        _mount_light(lod, lens_sel, proxy_sel, lens_mat, reflector_mat, ray_z, log)
    return lod
