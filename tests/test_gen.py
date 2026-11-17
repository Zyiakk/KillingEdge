import hashlib, importlib.util, math, os, sys, tempfile, unittest
os.environ.setdefault("ALTUI_DEV", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "AltUI", "dev"))
spec = importlib.util.spec_from_file_location("gen", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "gen", "gen_killingedge.py"))
gen = importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.join(ROOT, "tools", "blender"))
import sai_shape as s


class Gen(unittest.TestCase):
    def assets(self): return {a["path"]: a for a in gen.build()}

    def fn(self, path, name):
        return next(f for f in self.assets()[path]["functions"] if f["name"] == name)

    def nodes(self, path, name):
        return self.fn(path, name)["graph"]["nodes"]

    def test_row_points_at_own_classes(self):
        row = self.assets()[gen.MOD + "/Mod_ExtraItemTable"]["rows"][gen.ROW]
        self.assertEqual(row["InteractiveClass"], gen.MOD + "/Weapon_KE_ViperSai.Weapon_KE_ViperSai_C")
        self.assertEqual(row["ActorClass"], gen.MOD + "/Item_KE_ViperSai.Item_KE_ViperSai_C")

    def test_classes_are_built_before_the_table_that_names_them(self):
        """BPGen goes in list order and a row naming a class that does not exist yet is cooked as null, without any error."""
        order = [a["path"] for a in gen.build()]
        self.assertLess(order.index(gen.WEAPON), order.index(gen.MOD + "/Mod_ExtraItemTable"))
        self.assertLess(order.index(gen.ITEM), order.index(gen.MOD + "/Mod_ExtraItemTable"))

    def test_weapon_keeps_the_machete_as_parent(self):
        self.assertEqual(self.assets()[gen.MOD + "/Weapon_KE_ViperSai"]["parent"], gen.P_MACHETE)

    def test_item_keeps_the_machete_as_parent(self):
        self.assertEqual(self.assets()[gen.MOD + "/Item_KE_ViperSai"]["parent"], gen.P_ITEM_MACHETE)

    def test_loader_list_stays_empty(self):
        self.assertEqual(self.assets()[gen.MOD + "/TKA_Mod_Table"]["rows"]["KillingEdge"]["Tables"], [])

    def test_no_actor_begin_play_event(self):
        """Compiled against the stubs, a parent call in ReceiveBeginPlay binds to AActor's empty event and skips InteractiveActor_Base's."""
        for name in ("Weapon_KE_ViperSai", "Item_KE_ViperSai"):
            eg = self.assets()[gen.MOD + "/" + name].get("event_graph") or {"nodes": []}
            self.assertFalse([n for n in eg["nodes"] if n.get("name") == "ReceiveBeginPlay"], name)

    def test_begin_play_hook_sets_row_name_and_mesh_on_both(self):
        for name in ("Weapon_KE_ViperSai", "Item_KE_ViperSai"):
            ns = self.nodes(gen.MOD + "/" + name, "on Begin Play")
            sets = [n for n in ns if n["kind"] == "set" and n["var"] == "Item Name"]
            self.assertEqual(len(sets), 1, name)
            self.assertEqual(sets[0]["class"], gen.P_PICKABLE)
            mesh = [n for n in ns if n.get("function") == "SetStaticMesh"]
            self.assertEqual(len(mesh), 1, name)
            self.assertEqual(mesh[0]["in"]["NewMesh"], gen.MESH + ".SM_KE_ViperSai")

    def test_item_calls_the_real_parent_with_the_difficulty_check(self):
        calls = [n for n in self.nodes(gen.MOD + "/Item_KE_ViperSai", "on Begin Play") if n["kind"] == "call_parent"]
        self.assertEqual([(c["function"], c["class"]) for c in calls], [("on Begin Play", gen.P_PICKABLE_ACTOR)])
        self.assertTrue(self.fn(gen.MOD + "/Item_KE_ViperSai", "on Begin Play").get("override"))

    def test_weapon_grip_sits_on_the_hand(self):
        """Weapon_Machete's component template carries the machete's offset; the weapon replaces it with the sai's, the pickup keeps its own."""
        name = "K2_SetRelativeLocationAndRotation"
        rel = [n for n in self.nodes(gen.MOD + "/Weapon_KE_ViperSai", "on Begin Play") if n.get("function") == name]
        self.assertEqual(len(rel), 1)
        x, y, z = s.grip_location()
        self.assertEqual(rel[0]["in"]["NewLocation"], "(X=%s,Y=%s,Z=%s)" % (x, y, z))
        self.assertEqual(rel[0]["in"]["NewRotation"], "@gr.ReturnValue")   # wired: a "(Pitch=..)" pin default cooks as zero
        rot = [n for n in self.nodes(gen.MOD + "/Weapon_KE_ViperSai", "on Begin Play") if n.get("function") == "MakeRotator"]
        self.assertEqual(rot[0]["in"]["Pitch"], str(s.GRIP_PITCH))
        self.assertFalse([n for n in self.nodes(gen.MOD + "/Item_KE_ViperSai", "on Begin Play") if n.get("function") == name])

    def test_row_names_the_icon_as_the_texture_it_is(self):
        row = self.assets()[gen.MOD + "/Mod_ExtraItemTable"]["rows"][gen.ROW]
        self.assertEqual(row["Icon"], gen.MOD + "/T_KE_ViperSai_Icon.T_KE_ViperSai_Icon")

    def test_row_has_what_all_weapon_rows_have(self):
        """All 16 weapon rows of the real ItemTable set UnequipWeapon and DefaultShortcutGroup; the struct's defaults (false, -1) make
        Use Item From Bag skip holstering first and Put Item to Bag leave out the shortcut wheel. Values: the machete's."""
        row = self.assets()[gen.MOD + "/Mod_ExtraItemTable"]["rows"][gen.ROW]
        self.assertIs(row["UnequipWeapon"], True)
        self.assertEqual((row["DefaultShortcutGroup"], row["Price"], row["Level"]), (0, 110, 1))
        self.assertEqual(row["Description"], "A long black sai with two curved prongs.")

    def test_build_order_sequences_montages_classes_tables(self):
        """BPGen resolves paths when it meets an entry: a montage loads its sequences, Get Player Montage names the montages, a row names the classes."""
        order = [a["path"] for a in gen.build()]; kinds = [a["type"] for a in gen.build()]
        last = lambda k: max(i for i, x in enumerate(kinds) if x == k); first = lambda k: min(i for i, x in enumerate(kinds) if x == k)
        self.assertLess(last("animimport"), first("montage")); self.assertLess(last("montage"), order.index(gen.WEAPON))
        self.assertLess(order.index(gen.WEAPON), first("datatable"))

    def test_seven_sequences_with_curves_and_their_notifies(self):
        d = gen.anim_data(); a = self.assets()
        for sid, q in d["sequences"].items():
            e = a[gen.ANIMS + "/" + q["asset"]]
            self.assertEqual((e["type"], e["skeleton"], e["fbx"]), ("animimport", gen.SK_FEMALE, "../build/killingedge/anims/" + q["fbx"]))
            self.assertEqual(e["curves"], q["curves"]); self.assertEqual(e["notifies"], q["sequence_notifies"])

    def test_combo_montage_sections_at_the_segment_starts_and_notifies_shifted(self):
        d = gen.anim_data(); m = self.assets()[gen.AM_COMBO]; t = 0.0
        self.assertEqual(m["slot"], "MeleeAttack")
        self.assertEqual([s["name"] for s in m["sections"]], ["Default", "Second", "Third", "Fourth"])
        self.assertFalse([s for s in m["sections"] if s.get("next")])   # the game's combo: no next section, the window jumps
        self.assertFalse({"blend_in", "blend_out"} & set(m))            # the axe combo keeps the engine's 0.25
        notes = []
        for sid, sec, seg in zip(("A1", "A2", "A3", "B"), m["sections"], m["segments"]):
            q = d["sequences"][sid]; self.assertAlmostEqual(sec["time"], t)
            self.assertEqual((seg["anim"], seg["start"], seg["length"], seg["rate"]), (gen.ANIMS + "/" + q["asset"], 0.0, q["length"], 1.0))
            notes += [dict(n, time=round(n["time"] + t, 4)) for n in q["montage_notifies"]]; t += q["length"]
        self.assertEqual(m["notifies"], notes)
        self.assertEqual([n["values"]["Index"] for n in m["notifies"] if n["class"].endswith("ComboAttack_NotifyState")], [1, 2, 3])
        self.assertEqual(len([n for n in m["notifies"] if n["class"].endswith("Shake_Notify")]), 4)

    def test_single_montages_blend_like_the_axe(self):
        a = self.assets()
        self.assertEqual(a[gen.AM_HEAVY].get("blend_in"), 0.2); self.assertNotIn("blend_out", a[gen.AM_HEAVY])
        self.assertEqual((a[gen.AM_CROUCH]["blend_in"], a[gen.AM_CROUCH]["blend_out"]), (0.3, 0.5))
        self.assertEqual(a[gen.AM_LOW]["blend_out"], 0.3); self.assertNotIn("blend_in", a[gen.AM_LOW])
        for p in (gen.AM_HEAVY, gen.AM_CROUCH, gen.AM_LOW):
            self.assertEqual([s["name"] for s in a[p]["sections"]], ["Default"]); self.assertEqual(len(a[p]["segments"]), 1)

    def test_player_montage_asks_what_the_machete_asks(self):
        """Weapon_Machete's cooked Get Player Montage: Owner Character.Is Crouching, then Owner Character.is Lower Attack Target."""
        f = self.fn(gen.WEAPON, "Get Player Montage"); ns = {n["id"]: n for n in f["graph"]["nodes"]}
        self.assertTrue(f["override"]); self.assertFalse(f.get("pure"))
        self.assertEqual(ns["oc"]["var"], "Owner Character")
        self.assertEqual((ns["cr"]["function"], ns["cr"]["in"]["self"]), ("Is Crouching", "@oc.Owner Character"))
        self.assertEqual((ns["lo"]["function"], ns["lo"]["in"]["self"]), ("is Lower Attack Target", "@oc.Owner Character"))
        self.assertEqual({ns[k]["in"]["montage"] for k in ("rc", "rl", "return", "rh")},
                         {p + "." + p.rsplit("/", 1)[1] for p in (gen.AM_CROUCH, gen.AM_LOW, gen.AM_COMBO, gen.AM_HEAVY)})
        self.assertEqual((ns["sup"]["kind"], ns["sup"]["function"], ns["sup"]["class"]), ("call_parent", "Get Player Montage", gen.P_MACHETE))
        ex = f["graph"]["exec"]
        self.assertIn(["entry", "ba", "bc", "rc"], ex); self.assertIn(["bc:else", "bl", "rl"], ex); self.assertIn(["bl:else", "return"], ex)
        self.assertIn(["ba:else", "bh", "rh"], ex); self.assertIn(["bh:else", "sup", "rp"], ex)

    def test_weapon_name_overrides_the_declared_function(self):
        f = self.fn(gen.MOD + "/Weapon_KE_ViperSai", "Get Weapon Name")
        self.assertTrue(f.get("override")); self.assertTrue(f.get("pure"))
        self.assertIn(["nm.ReturnValue", "return.name"], f["graph"]["links"])


class Shape(unittest.TestCase):
    def test_measures_of_the_brief(self):
        self.assertEqual((s.LEN_TOTAL, s.LEN_GRIP, s.LEN_BLADE, s.R_GRIP, s.BLADE_W, s.BLADE_FACETS), (95, 24, 71, 1.5, 1.6, 6))
        self.assertEqual((s.PRONG_OUT, s.PRONG_UP, s.R_PRONG, s.POMMEL_R, s.POMMEL_LEN), (7.5, 17, 0.8, 2.1, 3))

    def test_blade_is_straight_then_tapers_to_a_point_over_18_cm(self):
        self.assertEqual(s.blade_radius(s.Z_TIP - 18), s.BLADE_W / 2)
        self.assertEqual(s.blade_radius(s.Z_TIP), 0)
        zs = [s.Z_TIP - 18 + i for i in range(19)]
        rs = [s.blade_radius(z) for z in zs]
        self.assertEqual(rs, sorted(rs, reverse=True))

    def test_prong_goes_out_first_then_up_and_ends_rounded_and_thick(self):
        p = s.prong_path()
        self.assertGreater(p[0][3], 0.9)                               # starts outwards
        up = [r for r in p if r[1] > s.Z_BLADE + 8]
        self.assertTrue(all(abs(r[0] - s.PRONG_OUT) < 1e-9 for r in up))   # then parallel to the blade
        self.assertAlmostEqual(p[-1][1], s.Z_PRONG); self.assertAlmostEqual(p[-1][2], 0.0)   # closed at the top
        self.assertAlmostEqual(max(r[2] for r in up), s.PRONG_END_R, places=1)
        self.assertAlmostEqual(min(r[2] for r in up[:len(up) // 2]), s.R_PRONG)

    def test_mirrored_prong(self):
        for a, b in zip(s.prong_path(1), s.prong_path(-1)): self.assertAlmostEqual(a[0], -b[0])

    def test_grip_point_lands_on_the_machetes_grip(self):
        """HAND_Z on the sai's axis, through UE's pitch and the location, must end where the machete's grip middle lies under the bone."""
        x, y, z = s.grip_location(); p = math.radians(s.GRIP_PITCH)
        self.assertAlmostEqual(x - math.sin(p) * s.HAND_Z, s.MACHETE_GRIP_POINT[0], places=1)
        self.assertAlmostEqual(z + math.cos(p) * s.HAND_Z, s.MACHETE_GRIP_POINT[2], places=1)
        self.assertEqual(y, 0)

    def test_fist_fits_between_grip_end_and_hub(self):
        """The fist spans about 7.6 cm, the thumb up to 5.2 above its middle (measured on Jodi, Female_Axe_Equip)."""
        self.assertLess(s.HAND_Z + 5.2, s.HUB[0][0] + 0.1)
        self.assertGreater(s.HAND_Z - 3.8, 8)                          # room for a second hand below it

    def test_socket_has_the_machetes_share_of_the_length(self):
        self.assertAlmostEqual((s.socket_z() + 3) / 98, (26.71 + 24.5) / 57.2, places=2)

    def test_outline_has_blade_body_and_two_prongs(self):
        polys = s.outline()
        self.assertEqual(len(polys), 4)
        pts = [q for p in polys for q in p]
        self.assertAlmostEqual(max(q[1] for q in pts), s.Z_TIP); self.assertAlmostEqual(min(q[1] for q in pts), -s.POMMEL_LEN)
        self.assertAlmostEqual(max(q[0] for q in pts), s.PRONG_OUT + s.PRONG_END_R, places=1)


class Textures(unittest.TestCase):
    NAMES = ("T_KE_ViperSai_BaseColor.png", "T_KE_ViperSai_Normal.png", "T_KE_ViperSai_ORM.png", "T_KE_ViperSai_Icon.png")

    def test_committed_files_are_what_the_generator_makes(self):
        import gen_textures
        with tempfile.TemporaryDirectory() as d:
            gen_textures.textures(d); gen_textures.icon(d)
            for n in self.NAMES:
                digest = [hashlib.sha256(open(os.path.join(x, n), "rb").read()).hexdigest() for x in (d, os.path.join(ROOT, "assets", "sai"))]
                self.assertEqual(digest[0], digest[1], n)

    def test_steel_is_dark_metal_and_the_wrap_dark_cloth(self):
        import numpy as np
        from PIL import Image
        a = os.path.join(ROOT, "assets", "sai")
        bc = np.asarray(Image.open(os.path.join(a, self.NAMES[0])).convert("RGB"), dtype=float)
        orm = np.asarray(Image.open(os.path.join(a, self.NAMES[2])).convert("RGB"), dtype=float)
        self.assertEqual((bc.shape[0], orm.shape[0]), (1024, 512))
        self.assertLess(bc[:, :512].mean(), 70); self.assertLess(bc[:, 512:].mean(), 50)
        self.assertGreater(orm[:, :250, 2].mean(), 250); self.assertLess(orm[:, 262:, 2].mean(), 5)      # metallic left, cloth right

    def test_icon_is_a_silhouette_on_transparency(self):
        import numpy as np
        from PIL import Image
        i = np.asarray(Image.open(os.path.join(ROOT, "assets", "sai", self.NAMES[3])))
        self.assertEqual(i.shape, (256, 256, 4))
        self.assertEqual(i[0, 0, 3], 0); self.assertEqual(i[255, 0, 3], 0)
        self.assertGreater((i[..., 3] > 128).mean(), 0.02)
        self.assertGreater(i[i[..., 3] > 128][:, 0].mean(), 60)         # not black: game tiles are dark


if __name__ == "__main__":
    unittest.main()
