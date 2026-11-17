# Imports the sai, run through AltUI's edtest.sh: textures from assets/sai, material M_KE_ViperSai (recipe of RedDunesExile's veg_material.py), build/killingedge/sai.fbx as
# /Game/Mod/KillingEdge/SM_KE_ViperSai. Socket "Blade" is where the game measures melee hits (Weapon_Base.Get Tracing End Point); without it the trace starts at the component.
import os, sys, unreal
W = os.environ["KILLINGEDGE_DEV"]; sys.path.insert(0, os.path.join(W, "tools", "blender"))
import sai_shape
ROOT = "/Game/Mod/KillingEdge"; MESH = ROOT + "/SM_KE_ViperSai"; MAT = "M_KE_ViperSai"
TEX = ["T_KE_ViperSai_BaseColor", "T_KE_ViperSai_Normal", "T_KE_ViperSai_ORM", "T_KE_ViperSai_Icon"]
AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary; P = unreal.MaterialProperty


def task(path, name, opts=None):
    t = unreal.AssetImportTask(); t.set_editor_property("filename", path); t.set_editor_property("destination_path", ROOT); t.set_editor_property("destination_name", name)
    t.set_editor_property("automated", True); t.set_editor_property("save", False); t.set_editor_property("replace_existing", True)
    if opts: t.set_editor_property("options", opts)
    return t


AT.import_asset_tasks([task(os.path.join(W, "assets", "sai", n + ".png"), n) for n in TEX])
for n in TEX: assert EAL.does_asset_exist(ROOT + "/" + n), "import failed: " + n
tex = {n: unreal.load_asset(ROOT + "/" + n) for n in TEX}
n = tex["T_KE_ViperSai_Normal"]; n.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); n.set_editor_property("srgb", False)
o = tex["T_KE_ViperSai_ORM"]; o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); o.set_editor_property("srgb", False)
i = tex["T_KE_ViperSai_Icon"]   # as the game's item pictures: uncompressed, UI group, always all there
i.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON); i.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI); i.set_editor_property("never_stream", True)
i.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP); i.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
for t in tex.values(): assert EAL.save_loaded_asset(t), "save failed"

m = AT.create_asset(MAT, ROOT, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("used_with_static_lighting", False)
y = [0]


def sample(texture, kind):
    y[0] += 300; e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, y[0])
    e.set_editor_property("texture", texture); e.set_editor_property("sampler_type", kind)
    return e


bc = sample(tex["T_KE_ViperSai_BaseColor"], unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
nm = sample(tex["T_KE_ViperSai_Normal"], unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
orm = sample(tex["T_KE_ViperSai_ORM"], unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
for node, pin, prop in ((bc, "RGB", P.MP_BASE_COLOR), (nm, "RGB", P.MP_NORMAL), (orm, "R", P.MP_AMBIENT_OCCLUSION), (orm, "G", P.MP_ROUGHNESS), (orm, "B", P.MP_METALLIC)):
    assert MEL.connect_material_property(node, pin, prop), prop   # only returns False on a wrong pin name
MEL.recompile_material(m); assert EAL.save_loaded_asset(m), "save failed"

ui = unreal.FbxImportUI()
ui.set_editor_property("import_mesh", True); ui.set_editor_property("import_as_skeletal", False)
ui.set_editor_property("import_materials", False); ui.set_editor_property("import_textures", False)
d = ui.static_mesh_import_data
d.set_editor_property("auto_generate_collision", True)   # dropped on the floor it simulates physics
d.set_editor_property("generate_lightmap_u_vs", False); d.set_editor_property("combine_meshes", True)
d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)   # the blade's facets stay hard, prongs and wrap smooth
AT.import_asset_tasks([task(os.path.join(W, "build", "killingedge", "sai.fbx"), "SM_KE_ViperSai", ui)])
assert EAL.does_asset_exist(MESH), "import failed"
mesh = EAL.load_asset(MESH)
assert len(mesh.static_materials) >= 1, "mesh without slots"
for k in range(len(mesh.static_materials)): mesh.set_material(k, m)   # the zones Steel and Wrap share the atlas
sock = unreal.StaticMeshSocket(mesh)
sock.set_editor_property("socket_name", "Blade"); sock.set_editor_property("tag", "Blade")
sock.set_editor_property("relative_location", unreal.Vector(0, 0, sai_shape.socket_z())); sock.set_editor_property("relative_rotation", unreal.Rotator(0, 80, 0))
mesh.add_socket(sock)
assert EAL.save_loaded_asset(mesh), "save failed"
unreal.log_warning("EDTEST slots %s, socket z %.2f" % ([str(s.material_slot_name) for s in mesh.static_materials], sai_shape.socket_z()))
unreal.log_warning("EDTEST PASS")
