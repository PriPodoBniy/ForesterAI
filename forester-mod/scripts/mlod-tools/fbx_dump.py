"""Run with Blender headless: dumps per-polygon material + centroid (in p3d axes: x, z, y) and the wheel mesh."""
import bpy, sys, json
args = sys.argv[sys.argv.index('--') + 1:]
body_fbx, wheel_fbx, out_json = args

res = {}


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)


load(body_fbx)
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    me = o.data
    mw = o.matrix_world
    # object has a rotation from the importer; the raw mesh coordinates are the p3d ones (x, z, y)
    polys = []
    for p in me.polygons:
        c = mw @ p.center
        polys.append([round(c.x, 4), round(c.z, 4), round(c.y, 4), me.materials[p.material_index].name if me.materials else ''])
    res[o.name] = polys

load(wheel_fbx)
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    me = o.data
    me.calc_loop_triangles()
    mw = o.matrix_world
    uv = me.uv_layers[0].data if me.uv_layers else None
    verts = []
    tris = []
    for t in me.loop_triangles:
        tri = []
        for li, vi in zip(t.loops, t.vertices):
            co = mw @ me.vertices[vi].co
            nrm = (mw.to_3x3() @ (me.corner_normals[li].vector if hasattr(me, 'corner_normals') else me.vertices[vi].normal)).normalized()
            u, v = (uv[li].uv.x, uv[li].uv.y) if uv else (0, 0)
            tri.append([round(co.x, 5), round(co.z, 5), round(co.y, 5), round(nrm.x, 4), round(nrm.z, 4), round(nrm.y, 4), round(u, 5), round(v, 5)])
        tris.append(tri)
    res['__wheel__'] = tris
json.dump(res, open(out_json, 'w'))
print('dumped', {k: len(v) for k, v in res.items()})
