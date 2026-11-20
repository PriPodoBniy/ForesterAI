#!/usr/bin/env python3
"""Dump LODs, memory points and named selections of an MLOD .p3d as JSON (audit helper, read-only).

Usage:  python3 -I forester-mod/scripts/p3d_points.py <model.p3d> <out.json>

Per LOD: resolution, point/face counts, named selections (points, faces, centroid, bbox), #Property# pairs.
Uses the project reader forester-mod/scripts/mlod-tools/mlod.py (loaded by path, because `python3 -I` drops
the script directory from sys.path).
"""
import importlib.util
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('mlod', os.path.join(HERE, 'mlod-tools', 'mlod.py'))
mlod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mlod)

LOD_NAMES = {
    1.0: 'Resolution 1', 1e13: 'Geometry', 1e15: 'Memory', 2e15: 'LandContact', 3e15: 'Roadway', 4e15: 'Paths',
    5e15: 'HitPoints', 6e15: 'ViewGeometry', 7e15: 'FireGeometry', 8e15: 'ViewCargo', 9e15: 'ViewCargoGeometry',
    1e16: 'ViewCargoFireGeometry', 1.1e16: 'ViewCommander', 1.2e16: 'ViewCommanderGeometry',
    1.3e16: 'ViewCommanderFireGeometry', 1.4e16: 'ViewPilot', 1.5e16: 'ViewPilotGeometry',
    1.6e16: 'ViewPilotFireGeometry', 1.7e16: 'ViewGunner', 1.8e16: 'ViewGunnerGeometry',
    1.9e16: 'ViewGunnerFireGeometry', 2e16: 'SubParts', 2.1e16: 'ShadowVolumeCargo', 2.2e16: 'ShadowVolumePilot',
    2.3e16: 'ShadowVolumeGunner', 2.4e16: 'Wreck', 1.0e4: 'ShadowVolume 0', 1.001e4: 'ShadowVolume 1',
}


def lod_name(res):
    for k, v in LOD_NAMES.items():
        if abs(res - k) <= abs(k) * 1e-4 + 1e-6:
            return v
    if 10000 <= res < 20000:
        return 'ShadowVolume %.0f' % res
    return 'Visual %.3f' % res


def main(src, dst):
    lods = mlod.parse(src)
    out = []
    for L in lods:
        d = {'res': L.res, 'name': lod_name(L.res), 'npts': len(L.pts), 'nfaces': len(L.faces),
             'props': {}, 'sels': {}}
        n = len(L.pts)
        for act, name, data in L.tags:
            if name == '#Property#':
                k = bytes(data[:64]).split(b'\0')[0].decode('latin1')
                v = bytes(data[64:128]).split(b'\0')[0].decode('latin1')
                d['props'][k] = v
            elif not name.startswith('#'):
                idx = [i for i in range(n) if data[i]]
                fcs = [i for i in range(len(L.faces)) if len(data) >= n + len(L.faces) and data[n + i]]
                if idx:
                    xs = [L.pts[i][0] for i in idx]
                    ys = [L.pts[i][1] for i in idx]
                    zs = [L.pts[i][2] for i in idx]
                    c = [sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs)]
                    bb = [[min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]]
                else:
                    c, bb = None, None
                d['sels'][name] = {'npts': len(idx), 'nfaces': len(fcs), 'centroid': c, 'bbox': bb,
                                   'pts': [L.pts[i][:3] for i in idx][:6] if len(idx) <= 6 else None}
        out.append(d)
    json.dump(out, open(dst, 'w'), indent=1)
    for d in out:
        print('%-26s res=%-10g pts=%-6d faces=%-6d sels=%d' % (d['name'], d['res'], d['npts'], d['nfaces'], len(d['sels'])))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
