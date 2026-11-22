"""Offline get-in cursor check (docs/reports/seatfix.md; no game needed).

Usage:  python -I seat_ray_check.py [model.p3d ...]    (default: forester.p3d and forester_rhd.p3d of the repo)
Exit code 0 = every ray hits its seat component first, 1 = otherwise.

The in-game action cursor ray tests the View Geometry (actiontargets.c: RaycastRVProxy, RaycastRVParams default type
ObjIntersectView, dayzphysics.c), and ActionGetInTransport takes the seat from the HIT component
(actiongetintransport.c: CrewPositionIndex(target.GetComponentIndex())). For each seat_* box of the View Geometry this casts
rays from outside its door (the Memory LOD seat_con_* point: standing eye 1.55 / 1.70 m, crouch 1.0 m, and a third-person
camera 1 m further out at 1.9 m) to 5 points of the seat box and reports the first View Geometry component hit. Door / part
proxies are ignored (= door open). Model space of the p3d (front -Z, LHD driver +X, ground y = 0).
"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mlod-tools'))
import mlod

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'PBO'))
SEAT_CON = {'seat_driver': 'seat_con_1_1', 'seat_codriver': 'seat_con_2_1', 'seat_cargo1': 'seat_con_1_2',
            'seat_cargo2': 'seat_con_2_2'}
VIEWS = (('eye 1.55', 0.0, 1.55), ('eye 1.70', 0.0, 1.70), ('crouch 1.0', 0.0, 1.0), ('3p cam 1m out 1.9', 1.0, 1.9))
TARGETS = ((0.5, 0.3, 0.5), (0.5, 0.9, 0.5), (0.8, 0.5, 0.5), (0.5, 0.5, 0.2), (0.5, 0.5, 0.8))


def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def check(path):
    lods = mlod.parse(path)
    vg = [l for l in lods if abs(l.res - 6e15) < 1e9][0]
    mem = [l for l in lods if abs(l.res - 1e15) < 1e9][0]
    comps = [t for t in vg.tags if re.match(r'^Component\d+$', t[1])]
    named = [t for t in vg.tags if mlod.is_selection(t[1]) and not re.match(r'^Component\d+$', t[1])
             and not t[1].startswith('proxy')]
    pcomp = {}
    label = {}
    for c in comps:
        idx = [i for i in range(len(vg.pts)) if c[2][i]]
        for i in idx:
            pcomp[i] = c[1]
        label[c[1]] = '/'.join(t[1] for t in named if any(t[2][i] for i in idx)) or c[1]
    tris = []
    for f in vg.faces:
        v = [f['verts'][k][0] for k in range(f['nv'])]
        if v[0] not in pcomp:
            continue   # proxy triangle
        for k in range(1, f['nv'] - 1):
            tris.append((vg.pts[v[0]][:3], vg.pts[v[k]][:3], vg.pts[v[k + 1]][:3], pcomp[v[0]]))

    def first_hit(o, d):
        best = None
        for a, b, c, comp in tris:
            e1, e2 = sub(b, a), sub(c, a)
            p = cross(d, e2); det = dot(e1, p)
            if abs(det) < 1e-12:
                continue
            t0 = sub(o, a); u = dot(t0, p) / det
            if u < 0 or u > 1:
                continue
            q = cross(t0, e1); w = dot(d, q) / det
            if w < 0 or u + w > 1:
                continue
            t = dot(e2, q) / det
            if t > 1e-6 and (best is None or t < best[0]):
                best = (t, comp)
        return best

    total = good = 0
    print(path)
    for seat, con in SEAT_CON.items():
        sp = mlod.sel_points(vg, seat)
        ct = mlod.get_tag(mem, con)
        cp = [mem.pts[i][:3] for i in range(len(mem.pts)) if ct and ct[2][i]]
        if not sp or not cp:
            print('  %s: MISSING (seat box %d points, %s %d points)' % (seat, len(sp), con, len(cp)))
            total += 1
            continue
        lo = [min(vg.pts[i][k] for i in sp) for k in range(3)]
        hi = [max(vg.pts[i][k] for i in sp) for k in range(3)]
        c = cp[0]
        side = 1 if c[0] > (lo[0] + hi[0]) / 2 else -1
        hits = {}
        for name, out, eye in VIEWS:
            o = [c[0] + side * out, eye, c[2]]
            for tx, ty, tz in TARGETS:
                tgt = [lo[k] + f * (hi[k] - lo[k]) for k, f in enumerate((tx, ty, tz))]
                h = first_hit(o, sub(tgt, o))
                lab = label[h[1]] if h else 'none'
                hits[lab] = hits.get(lab, 0) + 1
                total += 1
                good += lab == seat
        print('  %-13s from %s (%.2f %.2f %.2f): %s' % (seat, con, c[0], c[1], c[2],
                                                       ', '.join('%s x%d' % kv for kv in sorted(hits.items()))))
    print('  RESULT: %d/%d rays hit their seat component first' % (good, total))
    return good == total


paths = sys.argv[1:] or [os.path.join(ROOT, 'SUG_Forester', 'vehicles', 'forester.p3d'),
                         os.path.join(ROOT, 'SUG_Forester_RHD', 'vehicles', 'forester_rhd.p3d')]
ok = all([check(p) for p in paths])
print('RESULT: %s' % ('OK' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
