"""Preview material for look.py --tex: the atlas of assets/sai on the slots Steel and Wrap, roughly as M_KE_ViperSai has it. Blender is not the game."""
import os
import bpy

T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "sai")


def image(name, colour="Non-Color"):
    im = bpy.data.images.load(os.path.join(T, name), check_existing=True); im.colorspace_settings.name = colour
    return im


def material():
    m = bpy.data.materials.get("KE_ViperSai")
    if m: return m
    m = bpy.data.materials.new("KE_ViperSai"); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    bc = nt.nodes.new("ShaderNodeTexImage"); bc.image = image("T_KE_ViperSai_BaseColor.png", "sRGB"); nt.links.new(bc.outputs[0], p.inputs["Base Color"])
    orm = nt.nodes.new("ShaderNodeTexImage"); orm.image = image("T_KE_ViperSai_ORM.png"); sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(orm.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], p.inputs["Roughness"]); nt.links.new(sep.outputs[2], p.inputs["Metallic"])
    n = nt.nodes.new("ShaderNodeTexImage"); n.image = image("T_KE_ViperSai_Normal.png"); nm = nt.nodes.new("ShaderNodeNormalMap")
    flip = nt.nodes.new("ShaderNodeRGBCurve"); flip.mapping.curves[1].points[0].location = (0, 1); flip.mapping.curves[1].points[1].location = (1, 0); flip.mapping.update()   # UE's green points the other way
    nt.links.new(n.outputs[0], flip.inputs["Color"]); nt.links.new(flip.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"])
    return m


def apply(obj):
    if "SM_KE" not in obj.name and not any(s.material and s.material.name.split(".")[0] in ("Steel", "Wrap") for s in obj.material_slots): raise KeyError(obj.name)
    for slot in obj.material_slots: slot.material = material()
