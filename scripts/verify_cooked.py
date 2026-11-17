#!/usr/bin/env python3
"""What VERIFY OK does not see: the cooked row names our classes, points at the icon as a texture and has the fields all weapon rows have, the classes have the game's real parents, the stubs stayed
out of the pak, the mesh has its size, its material on every slot and the socket the melee trace reads, the material uses our textures. The sai's own attacks: the four montages (slot, segments,
sections, blend), every notify of montages and sequences at its time with its class on the game's path and its values (a value equal to the stub's default is not cooked: allowed only where that
default is the game's), the swing sound and the camera shake named by the game's path and not packed, the curves in the sequences, and Get Player Montage run on its cooked bytecode for every case,
next to the machete's (build/game_ref/Weapon_Machete.json when present), with the parent call bound to Weapon_Machete_C. Usage: verify_cooked.py <KillingEdge.pak> (needs ALTUI_DEV)"""
import json, os, re, struct, subprocess, sys, tempfile
S = os.path.join(os.environ["ALTUI_DEV"], "scripts"); sys.path.insert(0, S)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "blender"))
import sai_shape, animcurves
import viper_data
from uasset_props import read_summary, dump
from uasset_pkg import Package
from uasset_rows import read_table
TEXTURES = {"T_KE_ViperSai_BaseColor", "T_KE_ViperSai_Normal", "T_KE_ViperSai_ORM"}; ICON = "T_KE_ViperSai_Icon"; MAT = "M_KE_ViperSai"
PARENTS = {"Weapon_KE_ViperSai": ("/Game/Project/Actors/Weapons/Weapon_Machete", "Weapon_Machete_C"),
           "Item_KE_ViperSai": ("/Game/Project/Actors/Items/Item_Machete", "Item_Machete_C")}
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ANIM = json.load(open(os.path.join(REPO, "assets", "anims", "viper_anims.json")))   # what the sequences and montages should carry (tools/blender/viper_data.py)
SEQS = {q["asset"] for q in ANIM["sequences"].values()}
MONTAGES = {"AM_KE_Viper_Combo": (ANIM["combo"]["sequences"], {}), "AM_KE_Viper_Heavy": (["Heavy"], {"BlendIn": 0.2}),
            "AM_KE_Viper_Crouch": (["Crouch"], {"BlendIn": 0.3, "BlendOut": 0.5}), "AM_KE_Viper_Low": (["Low"], {"BlendOut": 0.3})}
FILES = {"TKA_Mod_Table", "Mod_ExtraItemTable", "Mod_ExtraWeaponTable", "SM_KE_ViperSai", MAT, ICON, *TEXTURES, *PARENTS, *SEQS, *MONTAGES}
# kit stand-ins that must never be packed (AltUI's 10_stubs.json); the game has the real ones
STUBS = {"MeleeAttack_NotifyState", "ComboAttack_NotifyState", "Shake_Notify", "Voice_Notify", "CharacterEvent_Notify", "Weapon_Whip", "CameraShake_MeleeAttack",
         "Weapon_Machete", "Item_Machete", "Weapon_Base", "PickableActor_Base", "Character_Player_Base", "Character_Base", "Female_Skeleton"}
# the game's class defaults of the notify variables: a value equal to the stub's default is not cooked, so it may only be absent where the stub default is the game's
# (AltUI gen_stubs.py; checked against the game classes in stage 2 task 1). Anything else absent is an error.
GAME_DEFAULTS = {"DamageScale": 1.0, "Reset Check State": True, "Index": 0}
NOTIFY_DIR = "/Game/Project/Classes/Notify/"
MACHETE_REF = os.path.join(REPO, "build", "game_ref", "Weapon_Machete.json")   # bpdump of the game's Weapon_Machete (ignored build/, read only)
# internal names as in the game's ItemStruct, values the machete's; a field missing from the cooked row would take the struct's default (false, -1, 0, 0, empty)
ROW = {"UnequipWeapon_37_9775F98B40F265B90B30E6BCE5C093F5": True, "DefaultShortcutGroup_53_C33577614C0A65CC8235708D6FAE7265": 0,
       "Price_31_1AFBD9D34AB2BC6EFE028E994F2C32BF": 110, "Level_68_E3CDD135402EBD719BC2A397CED3A358": 1}
DESCRIPTION = ("Description_5_5AF706DF436AEF38A6EC7287D4D94485", "A long black sai with two curved prongs.")
errs = []


def row_icon(path):
    """The import the row's Icon field holds: (class, name), or None when the field is null or missing. The struct's field type decides what the game makes of it."""
    pkg = Package.load(path)
    for row in read_table(pkg).rows:
        for o in row.fname_refs:
            if pkg.names[struct.unpack_from("<i", row.data, o)[0]].startswith("Icon_"):
                i = struct.unpack_from("<i", row.data, o + 8 + 8 + 4 + 4 + 1)[0]
                return (pkg.import_by_index(i).class_name, pkg.import_by_index(i).object_name) if i < 0 else None


def imp_path(imps, i):
    """Full path of import index i (negative): package path + object name."""
    _, _, outer, name = imps[-i - 1]
    return (imp_path(imps, outer) + ("." if imps[-outer - 1][1] == "Package" else ":") + name) if outer < 0 else name


def notify_objects(path):
    """{export name: (class path, props)} of a cooked asset's notify objects."""
    _, _, imps, exps, _ = read_summary(path); props = dump(path); out = {}
    for on, cls, sup, outer, ssz, soff in exps:
        if cls < 0 and outer != 0 and on in props: out[on] = (imp_path(imps, cls), props[on]["props"])
    return out, imps


def check_notifies(where, cooked, objs, imps, want, shift=0.0):
    """cooked: the asset's Notifies array; want: notify() entries (time in sequence time, + shift = time in this asset)."""
    if len(cooked) != len(want): errs.append("%s: %d notifies, wanted %d" % (where, len(cooked), len(want))); return
    left = list(cooked)
    for w in want:
        cname = w["class"].rsplit(".", 1)[-1].replace("AnimNotify_", "") if w["class"].startswith("/Script/") else w["class"].rsplit("/", 1)[1] + "_C"
        t = w["time"] + shift
        hit = [c for c in left if c["NotifyName"] == cname and abs(c["LinkValue"] - t) < 2e-4]
        if not hit: errs.append("%s: no %s at %.3f (has %s)" % (where, cname, t, [(c["NotifyName"], round(c["LinkValue"], 4)) for c in left])); continue
        c = hit[0]; left.remove(c)
        if abs(c["Duration"] - w.get("duration", 0.0)) > 2e-4: errs.append("%s: %s at %.3f lasts %.4f, wanted %s" % (where, cname, t, c["Duration"], w.get("duration", 0.0)))
        if c.get("TrackIndex") != w.get("track", 0): errs.append("%s: %s at %.3f on track %s, wanted %s" % (where, cname, t, c.get("TrackIndex"), w.get("track", 0)))
        ref = (c.get("Notify") or c.get("NotifyStateClass") or "").replace("export:", "")
        if ref not in objs: errs.append("%s: %s at %.3f has no notify object" % (where, cname, t)); continue
        cpath, props = objs[ref]
        want_cls = (w["class"] + "." + w["class"].rsplit("/", 1)[1] + "_C") if w["class"].startswith("/Game/") else w["class"].replace("/Script/Engine.", "/Script/Engine.")
        if cpath != want_cls: errs.append("%s: %s object of class %s, wanted %s" % (where, cname, cpath, want_cls))
        if w["class"].startswith("/Game/") and not w["class"].startswith(NOTIFY_DIR): errs.append("%s: class %s not under %s" % (where, w["class"], NOTIFY_DIR))
        for k, v in (w.get("values") or {}).items():
            if k not in props:
                if GAME_DEFAULTS.get(k, object()) != v: errs.append("%s: %s.%s not cooked (stub default), wanted %r" % (where, cname, k, v))
            elif isinstance(v, str) and v.startswith("/"):
                m = re.match(r"import:(\S+) \((\w+)\)$", str(props[k]))
                full = [imp_path(imps, -i - 1) for i, x in enumerate(imps) if m and x[3] == m.group(1)]
                if not m or v + "." + v.rsplit("/", 1)[1] + ("_C" if m.group(2) == "BlueprintGeneratedClass" else "") not in full:
                    errs.append("%s: %s.%s is %r (%s), wanted %s" % (where, cname, k, props[k], full, v))
            elif props[k] != v and not (isinstance(v, float) and abs(props[k] - v) < 1e-5): errs.append("%s: %s.%s is %r, wanted %r" % (where, cname, k, props[k], v))
        extra = set(props) - set(w.get("values") or {})
        if extra: errs.append("%s: %s carries %s" % (where, cname, sorted(extra)))


def check_steps(where, path, q):
    """The on/off curves must be stepped (per-key constant, as the game's): a linear ramp passes the threshold early and walking cancels the attack."""
    cooked = animcurves.read(path)["curves"]
    for name in viper_data.STEP_CURVES:
        cv = cooked.get(name)
        if cv is None or "keys" not in cv: errs.append("%s: curve %s missing or not keyed (%s)" % (where, name, cv)); continue
        keys = cv["keys"]
        if any(k[4] != animcurves.CONSTANT for k in keys[:-1]): errs.append("%s: %s is not stepped (key modes %s)" % (where, name, [k[4] for k in keys]))
        want = q["curves"][name]
        if len(keys) != len(want) or any(abs(k[0] - w[0]) > 2e-3 or abs(k[1] - w[1]) > 1e-4 for k, w in zip(keys, want)):
            errs.append("%s: %s keys %s, wanted %s" % (where, name, [(round(k[0], 3), k[1]) for k in keys], want))


def check_anims(d):
    for sid, q in ANIM["sequences"].items():
        p = os.path.join(d, "Anims", q["asset"] + ".uasset")
        objs, imps = notify_objects(p); seq = dump(p)[q["asset"]]["props"]; names = read_summary(p)[1]
        if abs(seq["SequenceLength"] - q["length"]) > 1e-4 or seq["NumFrames"] != q["frames"] - 1 and seq["NumFrames"] != q["frames"]:
            errs.append("%s: length %s, %s frames" % (q["asset"], seq["SequenceLength"], seq["NumFrames"]))
        if imp_path(imps, next(-i - 1 for i, x in enumerate(imps) if x[1] == "Skeleton")) != ANIM["skeleton"] + ".Female_Skeleton": errs.append(q["asset"] + ": skeleton")
        miss = [c for c in q["curves"] if c not in names]
        if miss: errs.append("%s: curves missing %s" % (q["asset"], miss))
        check_notifies(q["asset"], seq.get("Notifies", []), objs, imps, q["sequence_notifies"])
        check_steps(q["asset"], p, q)
    for m, (sids, blend) in MONTAGES.items():
        p = os.path.join(d, m + ".uasset"); objs, imps = notify_objects(p); a = dump(p)[m]["props"]
        tracks = a["SlotAnimTracks"]; segs = tracks[0]["AnimTrack"]["AnimSegments"] if tracks else []
        if [t["SlotName"] for t in tracks] != [ANIM["combo"]["slot"]]: errs.append("%s: slots %s" % (m, [t["SlotName"] for t in tracks]))
        names = ANIM["combo"]["sections"] if len(sids) > 1 else ["Default"]; t = 0.0; want_secs = []; want_notes = []
        if len(segs) != len(sids): errs.append("%s: %d segments" % (m, len(segs))); continue
        for sid, name, g in zip(sids, names, segs):
            q = ANIM["sequences"][sid]
            if g["AnimReference"] != "import:%s (AnimSequence)" % q["asset"] or abs(g["StartPos"] - t) > 1e-4 or g["AnimStartTime"] != 0 or abs(g["AnimEndTime"] - q["length"]) > 1e-4 or g["AnimPlayRate"] != 1:
                errs.append("%s: segment %s" % (m, g))
            want_secs.append((name, t)); want_notes += [dict(n, time=n["time"] + t) for n in q["montage_notifies"]]; t += q["length"]
        secs = [(c["SectionName"], c["LinkValue"], c["NextSectionName"]) for c in a["CompositeSections"]]
        if len(secs) != len(want_secs) or any(s[0] != w[0] or abs(s[1] - w[1]) > 1e-4 or s[2] != "None" for s, w in zip(secs, want_secs)):
            errs.append("%s: sections %s, wanted %s, each without a next section" % (m, secs, want_secs))
        for k in ("BlendIn", "BlendOut"):
            got = (a.get(k) or {}).get("BlendTime", 0.25)
            if abs(got - blend.get(k, 0.25)) > 1e-5: errs.append("%s: %s %s, wanted %s" % (m, k, got, blend.get(k, 0.25)))
        if a.get("Skeleton") != "import:Female_Skeleton (Skeleton)": errs.append("%s: skeleton %s" % (m, a.get("Skeleton")))
        check_notifies(m, a.get("Notifies", []), objs, imps, want_notes)


def decide(stmts, name, crouch, low):
    """Runs a cooked Get Player Montage (kismet_pp lines) for one case: the montage it returns, "PARENT" for the parent's answer, None for none."""
    import kismet_pp
    code = [(s.get("StatementIndex"), kismet_pp.ex(s)) for s in stmts]; at = {o: i for i, (o, _) in enumerate(code)}; v = {}; i = 0
    def val(x):
        x = x.strip()
        if x.startswith("obj:"): return x[4:].split(".")[0]
        return v.get(x)
    for _ in range(200):
        o, t = code[i]; i += 1
        m = re.match(r'(\w+) = (Equal|NotEqual)Equal?_NameName\(montage name, "(\w+)"\)$', t) or re.match(r'(\w+) = (Equal|NotEqual)_NameName\(montage name, "(\w+)"\)$', t)
        if m: v[m.group(1)] = (name == m.group(3)) == (m.group(2) == "Equal"); continue
        m = re.match(r"Owner Character\.(Is Crouching|is Lower Attack Target)\((\w+)\)$", t)
        if m: v[m.group(2)] = crouch if m.group(1) == "Is Crouching" else low; continue
        m = re.match(r"Get Player Montage\(montage name, (\w+)\)$", t)
        if m: v[m.group(1)] = "PARENT"; continue
        m = re.match(r"(\w+) = switch\((\w+)\)\{false:(\w+); true:(\w+) default:\w+\}$", t)
        if m: v[m.group(1)] = v[m.group(4)] if v[m.group(2)] else v[m.group(3)]; continue
        m = re.match(r"if not (\w+) goto (\d+)$", t)
        if m:
            if not v[m.group(1)]: i = at[int(m.group(2))]
            continue
        m = re.match(r"goto (\d+)$", t)
        if m: i = at[int(m.group(1))]; continue
        if t.startswith("return"): return v.get("montage")
        m = re.match(r"(\w+) = (.+)$", t)
        if m: v[m.group(1)] = val(m.group(2)); continue
        if t == "endofscript": return v.get("montage")
        raise ValueError("decide: statement %s %r not understood" % (o, t))
    raise ValueError("decide: no return")


CASES = [("Attack", False, False), ("Attack", True, False), ("Attack", False, True), ("Attack", True, True), ("HeavyAttack", False, False),
         ("HeavyAttack", True, True), ("SecondTypeAttack", False, False), ("Equip", False, False), ("Unequip", True, False), ("Nothing", False, False)]
MACHETE_AS_OURS = {"Female_Crouch_Attack_Axe_Montage": "AM_KE_Viper_Crouch", "Female_Attack_Axe_Montage": "AM_KE_Viper_Low", "Female_Attack_Axe_Combo": "AM_KE_Viper_Combo",
                   "Female_Attack_Axe_Sprint_Montage": "AM_KE_Viper_Heavy"}   # everything else the machete answers stays the machete's: our parent call


def check_player_montage(d):
    """Get Player Montage: the parent import is Weapon_Machete_C's own function (the game defines it there; against a stub without it, call_parent would bind to
    Weapon_Base's empty one), the montages are imported, and the cooked bytecode, run for every case, answers as the machete's does."""
    p = os.path.join(d, "Weapon_KE_ViperSai.uasset"); _, _, imps, _, _ = read_summary(p)
    fns = [imp_path(imps, -i - 1) for i, x in enumerate(imps) if x[1] == "Function" and x[3] == "Get Player Montage"]
    if fns != ["/Game/Project/Actors/Weapons/Weapon_Machete.Weapon_Machete_C:Get Player Montage"]: errs.append("Get Player Montage imported as %s" % fns)
    for m in MONTAGES:
        if "/Game/Mod/KillingEdge/%s.%s" % (m, m) not in [imp_path(imps, -i - 1) for i, x in enumerate(imps) if x[1] == "AnimMontage"]: errs.append("weapon does not import " + m)
    tool = os.path.join(os.environ["ALTUI_DEV"], "tools", "bpdump", "bin", "Release", "net10.0", "bpdump")
    if not os.path.exists(tool): errs.append("bpdump missing (%s): cd $ALTUI_DEV/tools/bpdump && dotnet build -c Release" % tool); return
    out = os.path.join(d, "weapon.json"); subprocess.run([tool, p, out], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ours = json.load(open(out))["Get Player Montage"]
    calls = [s for s in json.dumps(ours).split('"Inst": ') if s.startswith('"LocalFinalFunction"') and '"Get Player Montage"' in s]
    if len(calls) != 1: errs.append("Get Player Montage: %d parent calls (LocalFinalFunction), wanted 1" % len(calls))
    ref = json.load(open(MACHETE_REF))["Get Player Montage"] if os.path.exists(MACHETE_REF) else None
    for case in CASES:
        got = decide(ours, *case)
        if ref is not None:
            game = decide(ref, *case); want = MACHETE_AS_OURS.get(game, "PARENT")
        else:
            want = {("Attack", True): "AM_KE_Viper_Crouch"}.get((case[0], case[1])) or {"Attack": "AM_KE_Viper_Low" if case[2] else "AM_KE_Viper_Combo", "HeavyAttack": "AM_KE_Viper_Heavy"}.get(case[0], "PARENT")
        if got != want: errs.append("Get Player Montage%s returns %s, wanted %s" % (case, got, want))
    if ref is None: print("note: %s missing, Get Player Montage checked against the expected table only" % MACHETE_REF)


with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable, os.path.join(S, "pak11_extract.py"), sys.argv[1], d, "."], check=True, stdout=subprocess.DEVNULL)
    found = {os.path.splitext(f)[0] for _, _, fs in os.walk(d) for f in fs}
    if found != FILES: errs.append("pak holds %s" % sorted(found ^ FILES))
    if found & STUBS: errs.append("kit stubs in the pak: %s" % sorted(found & STUBS))
    check_anims(d); check_player_montage(d)
    names = [i[3] for i in read_summary(os.path.join(d, "Mod_ExtraItemTable.uasset"))[2]]
    for c in PARENTS:
        if c + "_C" not in names: errs.append("row does not name " + c)
    for c, (pkg, cls) in PARENTS.items():
        _, _, imps, exps, _ = read_summary(os.path.join(d, c + ".uasset"))
        own = next(e for e in exps if e[0] == c + "_C")
        sup = imps[-own[2] - 1] if own[2] < 0 else None
        if not sup or sup[3] != cls or imps[-sup[2] - 1][3] != pkg: errs.append("%s has parent %s" % (c, sup))
    code = open(os.path.join(d, "Weapon_KE_ViperSai.uexp"), "rb").read()
    gx, _, gz = sai_shape.grip_location()
    for what, v in (("grip x", gx), ("grip z", gz), ("grip pitch", sai_shape.GRIP_PITCH)):
        if struct.pack("<f", v) not in code: errs.append("%s %s is not in the weapon's bytecode" % (what, v))   # a "(Pitch=..)" pin default cooks as zero, without an error
    mesh = dump(os.path.join(d, "SM_KE_ViperSai.uasset"))
    if not [v for v in mesh.values() if v["props"].get("SocketName") == "Blade"]: errs.append("mesh has no socket Blade")
    props = next(v["props"] for v in mesh.values() if v["class"] == "StaticMesh")
    sock = next(v["props"] for v in mesh.values() if v["props"].get("SocketName") == "Blade")
    if abs(sock["RelativeLocation"]["z"] - sai_shape.socket_z()) > 0.01 or abs(sock["RelativeRotation"]["pitch"] - 80) > 0.01: errs.append("socket Blade at %s" % sock)
    slots = [m["MaterialInterface"] for m in props["StaticMaterials"]]
    if not slots or [m for m in slots if not m.startswith("import:%s " % MAT)]: errs.append("mesh slots hold %s" % slots)
    bounds = props.get("ExtendedBounds")
    if os.environ.get("SAI_MODE", "final") != "final": pass   # the plain box has other measures
    elif bounds:
        lo, hi = bounds["Origin"]["z"] - bounds["BoxExtent"]["z"], bounds["Origin"]["z"] + bounds["BoxExtent"]["z"]; wide = bounds["BoxExtent"]["x"]
        want = (-sai_shape.POMMEL_LEN, sai_shape.LEN_TOTAL, sai_shape.PRONG_OUT + sai_shape.PRONG_END_R)
        if max(abs(lo - want[0]), abs(hi - want[1]), abs(wide - want[2])) > 0.05: errs.append("mesh z %.2f..%.2f, half width %.2f, wanted %s" % (lo, hi, wide, want))
    else: errs.append("mesh has no bounds")
    used = {i[3] for i in read_summary(os.path.join(d, MAT + ".uasset"))[2]}
    if not TEXTURES <= used: errs.append("material lacks %s" % sorted(TEXTURES - used))
    icon = row_icon(os.path.join(d, "Mod_ExtraItemTable.uasset"))
    if icon != ("Texture2D", ICON): errs.append("row icon is %s" % (icon,))
    row = dump(os.path.join(d, "Mod_ExtraItemTable.uasset"))["Mod_ExtraItemTable"]["rows"]["KE_ViperSai"]
    for k, want in ROW.items():
        if k not in row or row[k] != want or type(row[k]) is not type(want): errs.append("row field %s is %r, wanted %r" % (k, row.get(k, "missing"), want))
    if (row.get(DESCRIPTION[0]) or {}).get("text") != DESCRIPTION[1]: errs.append("row description is %r" % (row.get(DESCRIPTION[0]),))
    if not mesh["BodySetup_0"]["props"].get("AggGeom"): errs.append("mesh has no simple collision")
print("\n".join(errs) or "COOKED OK"); sys.exit(1 if errs else 0)
