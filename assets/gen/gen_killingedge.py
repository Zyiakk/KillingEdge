#!/usr/bin/env python3
"""KillingEdge's assets for BPGen: own weapon and pickup classes, the mesh, the tables. Why they look as they do: internal design notes"""
import os, sys
sys.path.insert(0, os.path.join(os.environ["ALTUI_DEV"], "assets", "gen"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "blender"))
import hashlib, json
import sai_shape
from bpdsl import (K_MATH, G, blueprint, fn, param, datatable, write, E_ACTOR, P_ITEM_S, P_WEAPONTBL_S, P_MACHETE, P_ITEM_MACHETE, P_PICKABLE,
                   P_PICKABLE_ACTOR, P_CB, P_CPB, P_WEAPON, SK_FEMALE, animimport, montage, segment, section, notify)

MOD = "/Game/Mod/KillingEdge"; ROW = "KE_ViperSai"
WEAPON = MOD + "/Weapon_KE_ViperSai"; ITEM = MOD + "/Item_KE_ViperSai"; MESH = MOD + "/SM_KE_ViperSai"
ICON = MOD + "/T_KE_ViperSai_Icon.T_KE_ViperSai_Icon"
E_STM = "/Script/Engine.StaticMeshComponent"; E_SCENEC = "/Script/Engine.SceneComponent"
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
ANIMDATA = os.path.join(REPO, "assets", "anims", "viper_anims.json")   # tools/blender/viper_data.py: times, curves, notifies of the seven sequences
FBX_DIR = "../build/killingedge/anims"   # relative to assets/ (BPGen's base dir: the manifest's folder); written by tools/blender/viper_anims.py
ANIMS = MOD + "/Anims"
AM_COMBO, AM_HEAVY, AM_CROUCH, AM_LOW = (MOD + "/AM_KE_Viper_" + k for k in ("Combo", "Heavy", "Crouch", "Low"))
# blend times as the axe montage each one replaces (findings 2026-11-07, section 2): combo engine defaults (0.25 / 0.25, not written),
# sprint (heavy) in 0.2, crouch in 0.3 out 0.5, low target out 0.3
BLEND = {AM_COMBO: {}, AM_HEAVY: {"blend_in": 0.2}, AM_CROUCH: {"blend_in": 0.3, "blend_out": 0.5}, AM_LOW: {"blend_out": 0.3}}
SINGLE = {AM_HEAVY: "Heavy", AM_CROUCH: "Crouch", AM_LOW: "Low"}


def cls(path):
    name = path.rsplit("/", 1)[1]
    return "%s.%s_C" % (path, name)


def begin_play(parent_call=False, grip_on_hand=False):
    """The inherited ItemComp_Pickable carries the row name and the mesh, and BPGen cannot override an inherited component, so
    both are set when the actor starts. "on Begin Play" is the game's own hook, called by name from InteractiveActor_Base."""
    g = G()
    if parent_call: g.n("sup", "call_parent", function="on Begin Play", cls=P_PICKABLE_ACTOR)
    g.self_("me"); g.call("cs", E_ACTOR, "K2_GetComponentsByClass", inp={"self": "@me.self", "ComponentClass": P_PICKABLE})
    g.foreach("fe", "@cs.ReturnValue"); g.cast("cp", P_PICKABLE, "@fe.Array Element", pure=False, miss="ignore")
    comp = "@cp.AsItem Comp Pickable"
    g.set("sn", "Item Name", cls=P_PICKABLE, inp={"self": comp, "Item Name": ROW})
    g.call("sm", E_STM, "SetStaticMesh", inp={"self": comp, "NewMesh": MESH + "." + MESH.rsplit("/", 1)[1]})
    body = ["fe", "cp", "sn", "sm"]
    if grip_on_hand:
        x, y, z = sai_shape.grip_location()
        # the rotator is wired: a "(Pitch=..)" pin default cooks as zero (verify_cooked.py looks for the number in the bytecode)
        g.call("gr", K_MATH, "MakeRotator", inp={"Roll": "0", "Pitch": str(sai_shape.GRIP_PITCH), "Yaw": "0"})
        g.call("rl", E_SCENEC, "K2_SetRelativeLocationAndRotation", inp={"self": comp, "NewLocation": "(X=%s,Y=%s,Z=%s)" % (x, y, z), "NewRotation": "@gr.ReturnValue",
                                                                        "bSweep": "false", "bTeleport": "true"}); body.append("rl")
    g.chain(*(["entry"] + (["sup"] if parent_call else []) + ["fe"])); g.chain(*body)
    return fn("on Begin Play", graph=g, override=parent_call)


def name_fn():
    """Answers with the row even before the start hook has run, whoever asks the weapon."""
    g = G(); g.lit_name("nm", ROW); g.link("nm.ReturnValue", "return.name")
    return fn("Get Weapon Name", outputs=[param("name", "name")], pure=True, graph=g, override=True)


def anim_data():
    return json.load(open(ANIMDATA))


def seq_path(sid, data=None):
    return ANIMS + "/" + (data or anim_data())["sequences"][sid]["asset"]


def fbx_sha1(name):
    """The FBX's sha1 (BPGen skips an unchanged entry in an incremental build; this one is fresh every time, the hash only documents the file).
    None while the Blender script has not run (unit tests)."""
    p = os.path.join(REPO, "assets", FBX_DIR, name)
    return hashlib.sha1(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def sequences(data):
    """The seven sequences: FBX from tools/blender/viper_anims.py, curves and the sequence's own notifies (swing sound, hit window, voice)."""
    out = []
    for sid, q in data["sequences"].items():
        notes = [notify(n["time"], n.get("class"), duration=n.get("duration"), values=n.get("values"), track=n.get("track")) for n in q["sequence_notifies"]]
        out.append(animimport(seq_path(sid, data), SK_FEMALE, FBX_DIR + "/" + q["fbx"], fbx_sha1=fbx_sha1(q["fbx"]), curves=q["curves"], notifies=notes))
    return out


def montage_notes(q, start):
    """The montage's notifies for one segment (camera shake, combo window): the data file gives them in sequence time."""
    return [notify(round(start + n["time"], 4), n["class"], duration=n.get("duration"), values=n.get("values"), track=n.get("track")) for n in q["montage_notifies"]]


def montages(data):
    """AM_KE_Viper_Combo: one segment per step, sections Default / Second / Third / Fourth at the segment starts, no NextSection (the game's
    combo: the montage stops at the section end unless the combo window jumps on); the others one segment and one section."""
    seqs = data["sequences"]; combo = data["combo"]; segs, secs, notes, t = [], [], [], 0.0
    for sid, name in zip(combo["sequences"], combo["sections"]):
        q = seqs[sid]; segs.append(segment(seq_path(sid, data), 0.0, q["length"])); secs.append(section(name, round(t, 4)))
        notes += montage_notes(q, t); t += q["length"]
    out = [montage(AM_COMBO, SK_FEMALE, combo["slot"], segs, sections=secs, notifies=notes, **BLEND[AM_COMBO])]
    for path, sid in SINGLE.items():
        q = seqs[sid]
        out.append(montage(path, SK_FEMALE, combo["slot"], [segment(seq_path(sid, data), 0.0, q["length"])], sections=[section("Default", 0)],
                           notifies=montage_notes(q, 0.0), **BLEND[path]))
    return out


def player_montage():
    """Get Player Montage as Weapon_Machete decides (its cooked bytecode, build/game_ref): Attack -> Owner Character.Is Crouching ? crouch :
    (Owner Character.is Lower Attack Target ? low : combo); HeavyAttack -> heavy; everything else (SecondTypeAttack, Equip, Unequip, ...) ->
    the machete's own (call_parent binds to Weapon_Machete_C:Get Player Montage: AltUI's stub declares the override, verify_cooked.py checks)."""
    g = G()
    g.call("eqa", K_MATH, "EqualEqual_NameName", inp={"A": "@entry.montage name", "B": "Attack"}); g.branch("ba", "@eqa.ReturnValue")
    g.get("oc", "Owner Character")
    g.call("cr", P_CB, "Is Crouching", inp={"self": "@oc.Owner Character"}); g.branch("bc", "@cr.yes")
    g.call("lo", P_CPB, "is Lower Attack Target", inp={"self": "@oc.Owner Character"}); g.branch("bl", "@lo.yes")
    g.n("rc", "return_new", inp={"montage": AM_CROUCH + ".AM_KE_Viper_Crouch"})
    g.n("rl", "return_new", inp={"montage": AM_LOW + ".AM_KE_Viper_Low"})
    g.n("return", "return", inp={"montage": AM_COMBO + ".AM_KE_Viper_Combo"})
    g.call("eqh", K_MATH, "EqualEqual_NameName", inp={"A": "@entry.montage name", "B": "HeavyAttack"}); g.branch("bh", "@eqh.ReturnValue")
    g.n("rh", "return_new", inp={"montage": AM_HEAVY + ".AM_KE_Viper_Heavy"})
    g.n("sup", "call_parent", function="Get Player Montage", cls=P_MACHETE, inp={"montage name": "@entry.montage name"})
    g.n("rp", "return_new"); g.link("sup.montage", "rp.montage")
    g.chain("entry", "ba", "bc", "rc"); g.chain("bc:else", "bl", "rl"); g.chain("bl:else", "return")
    g.chain("ba:else", "bh", "rh"); g.chain("bh:else", "sup", "rp")
    return fn("Get Player Montage", inputs=[param("montage name", "name")], outputs=[param("montage", "object:/Script/Engine.AnimMontage")], graph=g, override=True)


def build():
    data = anim_data()
    # BPGen goes in list order and resolves paths when it meets them: a montage loads its sequences, the weapon's Get Player Montage names the
    # montages (an object default that does not exist yet fails the build), a row naming a class BPGen has not built yet is cooked as null
    return sequences(data) + montages(data) + [
        blueprint(WEAPON, P_MACHETE, functions=[name_fn(), begin_play(grip_on_hand=True), player_montage()]),
        blueprint(ITEM, P_ITEM_MACHETE, functions=[begin_play(parent_call=True)]),
        datatable(MOD + "/TKA_Mod_Table", "/Game/Project/Tables/DLC_Struct",
                  rows={"KillingEdge": {"Caption": "KillingEdge", "Desc": "A long black sai for Jodi", "Version": 0.1, "Tables": []}}),
        datatable(MOD + "/Mod_ExtraItemTable", P_ITEM_S, rows={ROW: {
            "Caption": "Viper Sai", "Weight": 60, "IsConsumable": True, "NumberOfPick": 1, "ItemClass": "NewEnumerator3", "Flag": 0, "Icon": ICON,
            "HyperBoxGroup": "Weapon", "Tag": "MeleeWeapon", "ActorClass": cls(ITEM), "InteractiveClass": cls(WEAPON),
            # as on every weapon row of the game; the struct's defaults (false, -1) would skip holstering first and the shortcut wheel. Values: the machete's
            "UnequipWeapon": True, "DefaultShortcutGroup": 0, "Price": 110, "Level": 1, "Description": "A long black sai with two curved prongs."}}),
        datatable(MOD + "/Mod_ExtraWeaponTable", P_WEAPONTBL_S, rows={ROW: {
            "Ammo": "None", "DefaultMagSize": 0, "Flag": 0, "AmmoBoxSize": 0}}),
    ]


if __name__ == "__main__":
    write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "91_killingedge.json"), build())
