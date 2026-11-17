# The sai for KillingEdge. 1 Blender unit = 1 cm in UE, origin at the grip's lower end, blade along +Z, prongs along +-X. Numbers: sai_shape.py.
# Mode "final": the model with two material zones (Steel, Wrap) on one texture atlas. Mode "placeholder": the plain long box of the first stage.
# Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/sai.py -- final|placeholder <out.fbx>
import math, os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sai_shape as s

mode, out = sys.argv[sys.argv.index("--") + 1:][:2]
STEEL, WRAP = 0, 1


class Builder:
    """Faces with their own UVs, material zone and shading; everything goes into one mesh object."""
    def __init__(self): self.v = []; self.f = []

    def vert(self, p):
        self.v.append(tuple(p)); return len(self.v) - 1

    def face(self, idx, uv, mat, smooth): self.f.append((tuple(idx), tuple(uv), mat, smooth))


b = Builder()


def uv_in(box, u, v):
    return (box[0] + (box[2] - box[0]) * u, box[1] + (box[3] - box[1]) * v)


def faceted(rings, sides, box, flat=1.0, smooth=False):
    """A lathe of flat strips, each its own UV strip. rings: (z, radius along X) from one end to the other; radius 0 closes it. flat: radius along Y as a share."""
    z0 = rings[0][0]; z1 = rings[-1][0]; span = abs(z1 - z0) or 1.0
    # corners: first ring on +X, so that two corners of the hexagon lie in the plane of the prongs
    for j in range(sides):
        a0 = 2 * math.pi * j / sides; a1 = 2 * math.pi * (j + 1) / sides
        for (za, ra), (zc, rc) in zip(rings, rings[1:]):
            va = abs(za - z0) / span; vc = abs(zc - z0) / span
            pts, uvs = [], []
            for (z, r, v) in ((za, ra, va), (zc, rc, vc)):
                pts.append((r * math.cos(a0), r * math.sin(a0) * flat, z)); uvs.append(uv_in(box, j / sides, v))
                pts.append((r * math.cos(a1), r * math.sin(a1) * flat, z)); uvs.append(uv_in(box, (j + 1) / sides, v))
            order = (0, 1, 3, 2)
            if ra == 0: order = (0, 3, 2)
            elif rc == 0: order = (0, 1, 2)
            b.face([b.vert(pts[k]) for k in order], [uvs[k] for k in order], STEEL, smooth)


def tube(rings, sides, box):
    """A smooth tube along a curve in the XZ plane: rings from sai_shape.prong_path. The last ring's radius 0 closes it."""
    length = [0.0]
    for p, q in zip(rings, rings[1:]): length.append(length[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    grid = []
    for (x, z, r, tx, tz), l in zip(rings, length):
        row = []
        for j in range(sides + 1):
            a = 2 * math.pi * j / sides
            nx, nz = tz, -tx                    # in-plane normal
            row.append(b.vert((x + r * math.cos(a) * nx, r * math.sin(a), z + r * math.cos(a) * nz)))
        grid.append(row)
    flip = rings[1][0] < 0                       # the mirrored prong runs the other way round
    for i in range(len(rings) - 1):
        for j in range(sides):
            idx = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
            uvs = [uv_in(box, j / sides, length[i] / length[-1]), uv_in(box, (j + 1) / sides, length[i] / length[-1]),
                   uv_in(box, (j + 1) / sides, length[i + 1] / length[-1]), uv_in(box, j / sides, length[i + 1] / length[-1])]
            if flip: idx.reverse(); uvs.reverse()
            b.face(idx, uvs, STEEL, True)


def wrap():
    """The grip: one raised band wound as a helix, so that the ridges really run around it instead of stepping from ring to ring.
    Its turns touch, the rim of the band is the groove. Its ends are clamped flat under the ferrule and the pommel's collar."""
    prof = [(-0.5, -1.0), (-0.36, -0.15), (-0.16, 0.8), (0.0, 1.0), (0.16, 0.8), (0.36, -0.15), (0.5, -1.0)]   # (across the band, height)
    steps = 18; p = s.WRAP_PITCH; z_lo, z_hi = 0.25, 23.5
    turns = int((z_hi - z_lo) / p + 2)
    grid = []
    for t in range(turns * steps + 1):
        turn = t / steps; ang = 2 * math.pi * turn; row = []
        for w, h in prof:
            r = s.R_GRIP + h * s.WRAP_DEPTH / 2
            z = min(z_hi, max(z_lo, z_lo - p + (turn + w) * p))
            row.append(b.vert((r * math.cos(ang), r * math.sin(ang), z)))
        grid.append(row)
    for t in range(turns * steps):
        for k in range(len(prof) - 1):
            u0 = (t % steps) / steps; u1 = u0 + 1 / steps
            v0, v1 = prof[k][0] + 0.5, prof[k + 1][0] + 0.5
            idx = [grid[t][k], grid[t + 1][k], grid[t + 1][k + 1], grid[t][k + 1]]
            uvs = [uv_in(s.UV_WRAP, u0, v0), uv_in(s.UV_WRAP, u1, v0), uv_in(s.UV_WRAP, u1, v1), uv_in(s.UV_WRAP, u0, v1)]
            b.face(idx, uvs, WRAP, True)


def final():
    n = 8; start = s.Z_TIP - s.BLADE_TAPER
    rings = [(s.Z_BLADE, s.BLADE_W / 2), (start, s.BLADE_W / 2)] + [(start + s.BLADE_TAPER * i / n, s.blade_radius(start + s.BLADE_TAPER * i / n)) for i in range(1, n + 1)]
    faceted(rings, s.BLADE_FACETS, s.UV_BLADE)
    faceted(s.HUB, s.BLADE_FACETS, s.UV_HUB, flat=s.HUB_FLAT)
    # the pommel's rings run downwards: reversed, so that its faces look outwards like the others
    faceted(sorted(s.POMMEL, key=lambda r: (r[0], r[1])), s.BLADE_FACETS, s.UV_POMMEL)
    for side in (1, -1): tube(s.prong_path(side), 10, s.UV_PRONG)
    wrap()


def to_object():
    me = bpy.data.meshes.new("SM_KE_ViperSai")
    me.from_pydata(b.v, [], [f[0] for f in b.f])
    me.materials.append(bpy.data.materials.new("Steel")); me.materials.append(bpy.data.materials.new("Wrap"))
    uv = me.uv_layers.new(name="UVMap")
    for poly, f in zip(me.polygons, b.f):
        poly.material_index = f[2]; poly.use_smooth = f[3]
        for li, c in zip(poly.loop_indices, f[1]): uv.data[li].uv = c
    me.validate(); me.update()
    o = bpy.data.objects.new("SM_KE_ViperSai", me); bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    # the parts are built face by face: welds the corners of one smooth part, keeps the flat strips hard through their face normals
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0001); bpy.ops.object.mode_set(mode="OBJECT")
    return o


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01
if mode == "placeholder":
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 47.5 - 12))
    o = bpy.context.object; o.name = "SM_KE_ViperSai"; o.scale = (2, 1, 95)
    bpy.ops.object.transform_apply(scale=True)
elif mode == "final":
    final(); o = to_object()
    print("SAI tris %d verts %d" % (sum(len(p.vertices) - 2 for p in o.data.polygons), len(o.data.vertices)))
else:
    raise SystemExit("unknown mode " + mode)
bpy.ops.export_scene.fbx(filepath=out, use_selection=False, global_scale=1.0, apply_unit_scale=True, bake_space_transform=True, add_leaf_bones=False,
                         bake_anim=False, mesh_smooth_type="FACE", use_tspace=False)
