"""Engine bay of SUG_Forester at real size (branch forester/visual-2, report docs/reports/visual-2.md). Pure python,
deterministic. Called by build_assets.py (rollback SUG_OLD_ENGINE=1).

Why: the bay used the vanilla Niva engine proxy (offroadhatchback\\proxy\\nivaengine) and the vanilla radiator / battery /
spark-plug proxies at positions chosen when the body was 1.79x too big. Proxies keep their own (real) size, so after the
uniform scale 0.5586 (forester/scale) the Niva engine (visual LOD 1.64 x 0.68 x 1.20 m) stood 0.40 m above the closed
hood and 0.2 m into the strut towers, the radiator 0.28 m above the hood. Proxies cannot be scaled, so:
  - the Niva engine proxy is replaced by a procedural flat-four (block, heads, cam covers, intake plenum, cover, airbox,
    intake pipe, pulleys, reservoirs, brake booster / master cylinder, battery tray) sized for the measured bay;
  - the attachment proxies (radiator_car, battery_car, sparkplug: the engine draws the ATTACHED vanilla item there) are
    moved so their visual bounding boxes fit under the closed hood (positions below, also used in View / Fire Geometry).
All numbers are REAL metres in the final model frame (x from the body axis, y up from the ground, z forward = -z); the
build works in pre-scale units, so everything is divided by K0 (same for SUG_NO_SCALE=1 builds: the texture bake sees
the same relative geometry). Faces use the interior atlas swatches (doorcard_layout.TILES) and get the selection 'engine'
(model.cfg section, as the old proxy).
"""
import math

import mlod
import interior_build as IB

K0 = 0.3537 / 0.6332          # real metres per pre-scale unit (build_assets TYRE_R_REAL / WHEEL_R), fixed

# ---- vanilla attachment proxies: origin in REAL metres (x from the body axis); orientation as before
# visual-LOD boxes (binarized DayZ models, proxy frame): radiator_car x +-0.366, y 0..0.518, z -0.074..0.050;
# battery_car x +-0.083, y 0..0.240, z +-0.13; sparkplug x -0.057..0.028, y -0.061..0.092, z -0.035..0.048.
RADIATOR_REAL = (0.0, 0.33, -1.80)       # dir -z: the core spans z -1.850..-1.726, top y 0.848 (hood underside >= 0.886)
BATTERY_REAL = (-0.37, 0.60, -0.98)      # dir +x: x -0.50..-0.24, z -1.063..-0.897, top y 0.84 (hood >= 0.99)
SPARKPLUG_REAL = (0.26, 0.60, -1.22)     # on top of the left (+x) cylinder head


# ---- procedural parts (real metres): boxes (tile, x0, x1, y0, y1, z0, z1) and cylinders (tile, p0, p1, radius, sides)
def _sym(tile, x0, x1, y0, y1, z0, z1):
    return [(tile, x0, x1, y0, y1, z0, z1), (tile, -x1, -x0, y0, y1, z0, z1)]


BOXES = [
    ('metal', -0.20, 0.20, 0.36, 0.60, -1.55, -1.06),       # crankcase / cylinder block (flat four)
    ('metal', -0.15, 0.15, 0.32, 0.36, -1.50, -1.12),       # oil pan
    *_sym('metal', 0.20, 0.32, 0.38, 0.58, -1.52, -1.09),   # cylinder heads
    *_sym('plastic', 0.32, 0.37, 0.40, 0.56, -1.50, -1.11),  # cam covers
    ('metal', -0.17, 0.17, 0.60, 0.70, -1.48, -1.12),       # intake plenum
    ('plastic', -0.15, 0.15, 0.70, 0.78, -1.44, -1.16),     # engine cover
    ('liner', -0.19, 0.19, 0.37, 0.60, -1.585, -1.55),      # timing-belt cover
    ('bezel', 0.26, 0.46, 0.50, 0.68, -1.70, -1.54),        # air filter box (left front)
    ('reservoir', -0.47, -0.37, 0.52, 0.70, -1.70, -1.58),  # coolant expansion tank (right front)
    ('reservoir', 0.30, 0.40, 0.645, 0.73, -0.96, -0.86),   # brake fluid reservoir (on the master cylinder)
    ('liner', -0.51, -0.23, 0.56, 0.60, -1.07, -0.89),      # battery tray
    ('liner', -0.44, -0.30, 0.29, 0.56, -1.03, -0.93),      # tray support
]
CYLS = [
    ('metal', (0.0, 0.43, -1.585), (0.0, 0.43, -1.62), 0.065, 16),       # crank pulley
    ('metal', (-0.25, 0.47, -1.54), (-0.25, 0.47, -1.62), 0.055, 14),    # alternator
    ('liner', (0.26, 0.64, -1.60), (0.10, 0.66, -1.52), 0.040, 12),      # intake pipe airbox -> throttle
    ('metal', (0.10, 0.66, -1.52), (0.10, 0.66, -1.47), 0.036, 12),      # throttle body
    ('liner', (-0.20, 0.78, -1.72), (-0.06, 0.60, -1.57), 0.022, 10),    # upper radiator hose
    ('bezel', (-0.42, 0.70, -1.64), (-0.42, 0.725, -1.64), 0.026, 12),   # coolant tank cap
    ('accent', (0.26, 0.58, -1.40), (0.26, 0.605, -1.40), 0.030, 12),    # oil filler cap
    ('accent', (-0.26, 0.58, -1.18), (-0.26, 0.68, -1.18), 0.012, 8),    # dipstick handle
    ('bezel', (-0.50, 0.40, -1.50), (-0.50, 0.70, -1.50), 0.025, 10),    # washer filler neck
    ('metal', (0.34, 0.60, -0.83), (0.34, 0.60, -0.98), 0.040, 12),      # brake master cylinder
    ('liner', (0.34, 0.60, -0.82), (0.34, 0.60, -0.85), 0.110, 20),      # brake booster
    ('bezel', (0.35, 0.73, -0.91), (0.35, 0.75, -0.91), 0.022, 12),      # brake reservoir cap
]
FIREWALL_REAL = -1.46 * K0   # interior_build.FIREWALL_Z (pre-scale) in metres: nothing may reach behind it


def proxy_pos(real, cx, dy, dz):
    """REAL final position (x from the body axis) -> pre-translate build units (section 8 of build_assets)."""
    return (cx + real[0] / K0, real[1] / K0 - dy, real[2] / K0 - dz)


def _cyl(B, p0, p1, r, n, tile):
    a = IB._sub(p1, p0)
    d = IB._norm(a)
    ref = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = IB._norm(IB._cross(d, ref))
    v = IB._cross(d, u)
    r0, r1 = [], []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        o = IB._add(IB._mul(u, r * math.cos(t)), IB._mul(v, r * math.sin(t)))
        r0.append(IB._add(p0, o))
        r1.append(IB._add(p1, o))
    for i in range(n):
        j = (i + 1) % n
        t = 2.0 * math.pi * (i + 0.5) / n
        out = IB._add(IB._mul(u, math.cos(t)), IB._mul(v, math.sin(t)))
        B.quad_tile([r0[i], r0[j], r1[j], r1[i]], out, tile)
    for ring, c, vis in ((r0, p0, IB._mul(d, -1.0)), (r1, p1, d)):
        for i in range(n):
            B.quad_tile([c, ring[i], ring[(i + 1) % n]], vis, tile)


def engine_bay(L, mats, cx, log):
    """Add the procedural engine to a final visual LOD (pre-scale units, final frame). cx = body axis x (pre-scale)."""
    itex, imat = mats['Interior']
    B = IB.Builder(L, itex, imat)

    def P(x, y, z):
        return (cx + x / K0, y / K0, z / K0)
    for tile, x0, x1, y0, y1, z0, z1 in BOXES:
        B.box(P(x0, y0, z0), P(x1, y1, z1), tile)
    for tile, p0, p1, r, n in CYLS:
        _cyl(B, P(*p0), P(*p1), r / K0, n, tile)
    B.finish(sels=('engine',))
    ys = [L.pts[i][1] * K0 for i in B.pidx.values()]
    xs = [(L.pts[i][0] - cx) * K0 for i in B.pidx.values()]
    zs = [L.pts[i][2] * K0 for i in B.pidx.values()]
    # measured on the generated points (cylinder radii along their own axis do not count)
    assert max(zs) < FIREWALL_REAL, ('engine part behind the firewall', max(zs), FIREWALL_REAL)
    log.append('E1 engine bay (LOD res %s): %d faces (%d boxes, %d cylinders), real m: x %.3f..%.3f y %.3f..%.3f '
               'z %.3f..%.3f' % (L.res, len(B.faces), len(BOXES), len(CYLS), min(xs), max(xs), min(ys), max(ys),
                                 min(zs), max(zs)))
    return B.faces
