"""Puts weapon meshes where the game puts them: on Jodi's bone Prop_R_Melee (Weapon_Melee_Base.Attach to Hand snaps the actor there), in a frame of
a game animation, with the component's relative location and pitch. Writes each as an OBJ in body space (metres) for look.py --pose and measures how
the fingers sit around the grip's axis. Only for looking: nothing of this goes into the mod.

  blender -b --factory-startup --python tools/blender/in_hand.py -- '<json>'
  json: {"body": fbx, "pose": "rest" | "psa:<file>@<frame>", "bone": "Prop_R_Melee",
         "weapons": [{"mesh": path, "axes": "fbx" | "umodel", "loc": [x, y, z], "pitch": deg, "out": obj, "grip": [z0, z1], "axis_x": x}]}
  or, for how close a weapon comes to the body over whole animations:
         {"body": fbx, "sweep": [psa, ...], "weapons": [{"name": label, "loc": ..., "pitch": ..., "points": [[x, y, z] in cm, component space, ...]}]}
Mesh coordinates are read back in cm as UE has them. Bones in Blender are UE's with Y negated (AltUI's animlib.py), so a point p under the bone is S p with S = diag(1, -1, 1)."""
import json, math, os, sys
import bpy, numpy as np
from mathutils import Matrix, Vector
spec = json.loads(sys.argv[sys.argv.index("--") + 1])
sys.path.insert(0, os.path.join(os.environ["TKAINFO_DEV"], "tools", "blender"))
import common as c
from poses import apply_named

arm, body = c.load_body(spec["body"])


def sweep():
    """Per animation and weapon: the deepest a weapon point gets to the body (everything but the right hand and its fingers), and where."""
    from mathutils.kdtree import KDTree
    names = {g.index: g.name for g in body.vertex_groups}
    keep = [v.index for v in body.data.vertices if not (v.groups and any(names[max(v.groups, key=lambda g: g.weight).group].startswith(f) and names[max(v.groups, key=lambda g: g.weight).group].endswith("_r")
                                                                        for f in ("hand", "thumb", "index", "middle", "ring", "pinky", "lowerarm")))]
    for psa in spec["sweep"]:
        apply_named([arm], "psa:" + psa + "@0")
        frames = int(arm.animation_data.action.frame_range[1]) + 1
        worst = {w["name"]: (1e9, None, None) for w in spec["weapons"]}
        for f in range(frames):
            bpy.context.scene.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); me = body.evaluated_get(dg).to_mesh()
            kd = KDTree(len(keep))
            for i, k in enumerate(keep): kd.insert(me.vertices[k].co, i)
            kd.balance()
            B = arm.matrix_world @ arm.pose.bones[spec.get("bone", "Prop_R_Melee")].matrix
            for w in spec["weapons"]:
                P = math.radians(w.get("pitch", 0)); lx, ly, lz = w.get("loc", (0, 0, 0))
                for p in w["points"]:
                    q = (math.cos(P) * p[0] - math.sin(P) * p[2] + lx, p[1] + ly, math.sin(P) * p[0] + math.cos(P) * p[2] + lz)
                    _, _, d = kd.find(B @ Vector((q[0] * 0.01, -q[1] * 0.01, q[2] * 0.01)))
                    if d < worst[w["name"]][0]: worst[w["name"]] = (d, f, p)
            body.evaluated_get(dg).to_mesh_clear()
        for name, (d, f, p) in worst.items():
            print("IN_HAND sweep %-22s %-10s closest %5.1f cm at frame %d/%d, weapon point z=%.0f x=%.1f" % (os.path.basename(psa)[:-4], name, d * 100, f, frames - 1, p[2], p[0]))
    print("IN_HAND OK"); sys.exit(0)


if spec.get("sweep"): sweep()
if spec.get("pose", "rest") != "rest": apply_named([arm], spec["pose"])
bpy.context.view_layer.update()
pb = arm.pose.bones[spec.get("bone", "Prop_R_Melee")]
B = arm.matrix_world @ pb.matrix
print("IN_HAND bone at", [round(v, 4) for v in B.to_translation()])


def load(w):
    before = set(bpy.data.objects)
    if w["mesh"].endswith(".fbx"): bpy.ops.import_scene.fbx(filepath=w["mesh"])
    else: bpy.ops.import_scene.gltf(filepath=w["mesh"])
    new = [o for o in bpy.data.objects if o not in before]; ob = next(o for o in new if o.type == "MESH")
    mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
    for o in new:
        if o is not ob: bpy.data.objects.remove(o)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def finger_verts():
    d = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    names = {g.index: g.name for g in body.vertex_groups}
    out = {}
    for v in body.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        if best is None: continue
        n = names[best.group]
        if n.endswith("_r") and n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky", "hand"):
            out.setdefault(n.split("_")[0], []).append(np.array(d.vertices[v.index].co))
    return {k: np.array(v) for k, v in out.items()}


fingers = finger_verts()
for w in spec["weapons"]:
    ob = load(w); me = ob.data
    print("IN_HAND %s raw bounds" % os.path.basename(w["mesh"]), [round(min(v.co[i] for v in me.vertices), 4) for i in range(3)], [round(max(v.co[i] for v in me.vertices), 4) for i in range(3)])
    # into UE's cm, component space (x, y, z)
    k = 1.0 if w.get("scale_m") is None else w["scale_m"]
    P = math.radians(w.get("pitch", 0))
    def to_body(p):
        q = np.array([math.cos(P) * p[0] - math.sin(P) * p[2], p[1], math.sin(P) * p[0] + math.cos(P) * p[2]]) + np.array(w.get("loc", (0, 0, 0)))
        return B @ Vector((q[0] * 0.01, -q[1] * 0.01, q[2] * 0.01))
    for v in me.vertices:
        co = v.co * k * 100.0                   # imported meshes are in metres here
        p = (co.x, -co.y, co.z) if w.get("axes") == "umodel" else (co.x, co.y, co.z)
        v.co = to_body(p)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
    bpy.ops.wm.obj_export(filepath=w["out"], export_selected_objects=True, export_uv=True, export_materials=True, path_mode="AUTO")
    if w.get("grip"):
        a = np.array(to_body((w.get("axis_x", 0), 0, w["grip"][0]))); e = np.array(to_body((w.get("axis_x", 0), 0, w["grip"][1])))
        L = np.linalg.norm(e - a); u = (e - a) / L
        print("IN_HAND %s grip axis from %s dir %s (body space)" % (os.path.basename(w["out"]), np.round(a, 4).tolist(), np.round(u, 3).tolist()))
        for f, pts in sorted(fingers.items()):
            t = (pts - a) @ u; dist = np.linalg.norm(pts - a - np.outer(t, u), axis=1) * 100
            print("IN_HAND   %-7s n=%4d  along grip %6.1f..%6.1f cm  from axis min %5.2f median %5.2f cm  inside R=1.5: %d" % (f, len(pts), t.min() * 100, t.max() * 100, dist.min(), np.median(dist), (dist < 1.5).sum()))
    bpy.data.objects.remove(ob)
print("IN_HAND OK")
