"""The data of the sai's own attacks (tools/blender/viper_data.py, assets/anims/viper_anims.json): shape for Task 3, times inside the sequences,
hit before the combo window, the game's curves present, travel that the feet in Blender are planted against. No Blender needed; the FBX
checks (root at the origin, joints after a round trip) run inside tools/blender/viper_anims.py, which stops on a failure."""
import importlib.util, json, math, os, sys, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "blender"))
import viper_data as VD

DATA = os.path.join(ROOT, "assets", "anims", "viper_anims.json")
ALTUI = os.environ.get("ALTUI_DEV", os.path.join(ROOT, "..", "..", "AltUI", "dev"))


class ViperData(unittest.TestCase):
    def setUp(self):
        self.d = VD.build()

    def test_committed_file_is_what_the_script_writes(self):
        """The committed data file must not drift from viper_data.py (viper_anims.py rewrites it on every full run)."""
        self.assertEqual(open(DATA).read(), VD.text())

    def test_seven_sequences_with_their_names(self):
        s = self.d["sequences"]
        self.assertEqual(list(s), ["A1", "A2", "A3", "B", "Heavy", "Crouch", "Low"])
        for sid, q in s.items():
            self.assertEqual(q["asset"], "KE_Viper_" + sid); self.assertEqual(q["fbx"], "KE_Viper_%s.fbx" % sid)

    def test_lengths_are_whole_frames(self):
        for sid, q in self.d["sequences"].items():
            self.assertAlmostEqual(q["length"] * 30, round(q["length"] * 30), places=6, msg=sid)
            self.assertEqual(q["frames"], round(q["length"] * 30) + 1, sid)

    def test_lengths_as_the_spec_says(self):
        L = {sid: q["length"] for sid, q in self.d["sequences"].items()}
        for sid in ("A1", "A2", "A3"): self.assertTrue(1.0 <= L[sid] <= 1.3, sid)
        self.assertTrue(1.4 <= L["B"] <= 1.6); self.assertGreater(L["Heavy"], L["B"])
        self.assertTrue(0.9 <= L["Crouch"] <= 1.1); self.assertTrue(1.0 <= L["Low"] <= 1.2)

    def test_required_curves_present_and_inside(self):
        for sid, q in self.d["sequences"].items():
            for name in VD.REQUIRED_CURVES:
                self.assertIn(name, q["curves"], "%s lacks %s" % (sid, name))
            for name, keys in q["curves"].items():
                ts = [k[0] for k in keys]
                self.assertEqual(ts, sorted(ts), (sid, name)); self.assertEqual(len(set(ts)), len(ts), (sid, name))
                self.assertTrue(all(0 <= t <= q["length"] + 1e-9 for t in ts), (sid, name))
                self.assertTrue(all(len(k) in (2, 3) and all(isinstance(v, (int, float)) for v in k[:2]) for k in keys), (sid, name))

    def test_on_off_curves_are_steps(self):
        """The four on/off curves are per-key constant (the game's axe: (0, 0, constant), (1.167, 1)); a linear ramp lets StopAniWhileMoving
        pass 0.1 after about 0.1 s and walking would cancel every attack. The blend curves stay linear."""
        self.assertEqual(set(VD.STEP_CURVES), {"StopAniWhileMoving", "No Montage", "No Dodge", "Uninterruptible While Attack"})
        for sid, q in self.d["sequences"].items():
            s = VD.SEQ[sid]; h0, h1 = s["hit"]; c = q["curves"]
            for name in VD.STEP_CURVES:
                self.assertTrue(all(len(k) == 3 and k[2] == "constant" for k in c[name]), (sid, name))
                self.assertEqual(len(c[name]), 2, (sid, name)); self.assertEqual(c[name][0][0], 0)
            # the value changes exactly at the second key: no other value is held in between
            self.assertEqual([k[1] for k in c["StopAniWhileMoving"]], [0, 1]); self.assertGreater(c["StopAniWhileMoving"][1][0], h1)
            self.assertEqual([k[1] for k in c["No Montage"]], [1, 0]); self.assertEqual([k[1] for k in c["No Dodge"]], [1, 0])
            self.assertAlmostEqual(c["No Dodge"][1][0], h1 + 0.05, places=3)
            self.assertAlmostEqual(c["Uninterruptible While Attack"][1][0], h1 + 0.3, places=3)
            self.assertAlmostEqual(c["No Montage"][1][0], (s["combo"][1] if s["combo"] else h1 + 0.35) + 0.1, places=3)
            for name in VD.REQUIRED_CURVES:
                if name not in VD.STEP_CURVES: self.assertTrue(all(len(k) == 2 for k in c[name]), (sid, name))

    def test_curve_values_as_the_game_reads_them(self):
        for sid, q in self.d["sequences"].items():
            c = q["curves"]; h0, h1 = q["times"]["hit"]
            for n in ("No Montage", "Uninterruptible While Attack", "No Dodge"):
                self.assertEqual(c[n][0][1], 1.0, (sid, n)); self.assertEqual(c[n][-1][1], 0.0, (sid, n))
            self.assertGreater(c["No Dodge"][-1][0], h1, sid)            # no dodging out of the hit window
            self.assertEqual(c["StopAniWhileMoving"][0][1], 0.0); self.assertEqual(c["StopAniWhileMoving"][-1][1], 1.0)
            self.assertEqual(c["Rotation Speed"][0][1], 600.0); self.assertEqual(c["Rotation Speed"][-1][1], 0.0)
            ka = max(c["Keep Away"], key=lambda k: k[1]); self.assertAlmostEqual(ka[0], h0, places=3, msg=sid)
            self.assertTrue(all(v >= 0 for _, v in c["Root Move Forward Speed"]), sid)
            self.assertEqual(c["Root Move Forward Speed"][-1][1], 0, sid)

    def test_notify_times_inside_and_ordered(self):
        for sid, q in self.d["sequences"].items():
            t = q["times"]; L = q["length"]; h0, h1 = t["hit"]
            self.assertTrue(0 < t["whip"] < h0 < h1 < L, sid)
            self.assertTrue(0.05 <= h1 - h0 <= 0.2 + 1e-9, sid)        # thrust windows: up to 0.2 s (spec)
            self.assertTrue(h0 - 0.1 <= t["shake"] <= h1 and 0 < t["voice"] < L, sid)
            if "combo" in t:
                c0, c1 = t["combo"]
                self.assertTrue(h1 < c0 < c1 <= L, sid)                  # the window opens after the hit
                self.assertTrue(0.2 <= c1 - c0 <= 0.4, sid)

    def test_combo_indices_and_where_each_step_starts(self):
        s = self.d["sequences"]
        for i, sid in enumerate(("A1", "A2", "A3")): self.assertEqual(s[sid]["times"]["combo_index"], i + 1)
        for sid in ("B", "Heavy", "Crouch", "Low"): self.assertNotIn("combo", s[sid]["times"], sid)
        self.assertIsNone(s["A1"]["start_from"])
        for prev, sid in (("A1", "A2"), ("A2", "A3"), ("A3", "B")):
            self.assertEqual(s[sid]["start_from"], {"sequence": prev, "time": s[prev]["times"]["combo"][0]})
        self.assertEqual(self.d["combo"]["sections"], ["Default", "Second", "Third", "Fourth"]); self.assertEqual(self.d["combo"]["slot"], "MeleeAttack")

    def test_heavy_and_voice(self):
        s = self.d["sequences"]
        self.assertEqual(s["Heavy"]["times"]["damage_scale"], 2.0); self.assertEqual(s["Heavy"]["times"]["voice_name"], "GruntHeavy")
        for sid in ("A1", "A2", "A3", "B", "Crouch", "Low"):
            self.assertEqual(s[sid]["times"]["damage_scale"], 1.0); self.assertEqual(s[sid]["times"]["voice_name"], "Grunt")

    def test_travel_is_the_integral_of_the_speed_curve(self):
        for sid, q in self.d["sequences"].items():
            keys = q["curves"]["Root Move Forward Speed"]; d = sum(0.5 * (a[1] + b[1]) * (b[0] - a[0]) for a, b in zip(keys, keys[1:]))
            self.assertAlmostEqual(d, q["travel_cm"], delta=0.05, msg=sid)
        T = {sid: q["travel_cm"] for sid, q in self.d["sequences"].items()}
        for sid in ("A1", "A2", "A3"): self.assertTrue(50 <= T[sid] <= 120, sid)
        self.assertGreater(T["B"], T["A1"]); self.assertGreater(T["Heavy"], T["A1"]); self.assertEqual(T["Crouch"], 0); self.assertEqual(T["Low"], 0)

    def test_notify_entries_have_bpdsl_shape(self):
        allowed = {"time", "class", "name", "duration", "values", "track"}
        for sid, q in self.d["sequences"].items():
            for n in q["sequence_notifies"] + q["montage_notifies"]:
                self.assertLessEqual(set(n), allowed, sid)
                self.assertTrue(0 <= n["time"] and n["time"] + n.get("duration", 0) <= q["length"] + 1e-6, (sid, n))
            classes = [n["class"] for n in q["sequence_notifies"]]
            self.assertEqual(classes, [VD.E_PLAYSOUND, VD.N_MELEE, VD.N_VOICE])
            self.assertEqual(q["montage_notifies"][0]["class"], VD.N_SHAKE)
            self.assertEqual(len(q["montage_notifies"]), 2 if sid in ("A1", "A2", "A3") else 1, sid)

    @unittest.skipUnless(os.path.exists(os.path.join(ALTUI, "assets", "gen", "bpdsl.py")), "no AltUI checkout (ALTUI_DEV)")
    def test_bpdsl_accepts_the_entries(self):
        """The class paths are BPGen's, and animimport / notify take every entry as it is."""
        spec = importlib.util.spec_from_file_location("bpdsl", os.path.join(ALTUI, "assets", "gen", "bpdsl.py"))
        b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)   # not on sys.path: AltUI's gen_textures would shadow ours
        for k in ("N_MELEE", "N_COMBO", "N_SHAKE", "N_VOICE", "E_PLAYSOUND", "P_WHIP", "P_CAMSHAKE_MELEE"): self.assertEqual(getattr(VD, k), getattr(b, k), k)
        self.assertEqual(VD.SKELETON, b.SK_FEMALE)
        for sid, q in self.d["sequences"].items():
            notes = [b.notify(n["time"], n.get("class"), duration=n.get("duration"), values=n.get("values"), track=n.get("track")) for n in q["sequence_notifies"]]
            self.assertEqual(notes, q["sequence_notifies"])
            e = b.animimport("/Game/Mod/KillingEdge/Anims/" + q["asset"], b.SK_FEMALE, q["fbx"], fbx_sha1="0" * 40, curves=q["curves"], notifies=notes)
            self.assertEqual(e["curves"], q["curves"])
            for n in q["montage_notifies"]:
                self.assertEqual(b.notify(n["time"], n["class"], duration=n.get("duration"), values=n["values"], track=n["track"]), n)

    def test_speed_and_travel_helpers(self):
        self.assertEqual(VD.travel("A1", 0.0), 0.0); self.assertAlmostEqual(VD.travel("A1"), VD.travel("A1", 5.0))
        self.assertEqual(VD.speed("A1", 0.0), 0.0); self.assertAlmostEqual(VD.speed("A1", 0.17), 105.0)


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "build", "killingedge", "review", "anim", "measures.json")), "run tools/blender/viper_anims.py first")
class ViperMeasures(unittest.TestCase):
    """What the last Blender run measured (ignored build/): the FBX round trip, root at the origin, the sai clear of the body."""

    def setUp(self):
        self.m = json.load(open(os.path.join(ROOT, "build", "killingedge", "review", "anim", "measures.json")))

    def test_fbx_round_trip_and_root(self):
        for sid in VD.ORDER:
            r = self.m[sid]["fbx_round_trip"]
            self.assertLess(r["worst_joint_gap_cm"], 0.5, sid); self.assertLess(r["root_moved"], 1e-3, sid); self.assertEqual(r["frames"], VD.frames(sid))

    def test_sai_at_least_as_clear_as_the_machete(self):
        ref = self.m.get("_machete_min_cm") or 3.4
        for sid in VD.ORDER: self.assertGreaterEqual(self.m[sid]["clearance_min_cm"], ref, sid)

    def test_hit_window_contains_the_thrusts_extension_peak(self):
        """The trace sweeps from her axis to the tip's path: a window that opens at the peak sees only the arm coming back."""
        for sid in VD.ORDER:
            pk = self.m[sid]["tip_peak"]["frame"]; h0, h1 = [round(t * VD.FPS) for t in VD.SEQ[sid]["hit"]]
            self.assertTrue(h0 < pk <= h1, (sid, pk, h0, h1))

    def test_left_arm_does_not_roll_or_snap(self):
        """The counterweight arm (play tests 1 and 2: twisted). Until 2026-11-17 the upper arm rolled up to 180 degrees against its rest and
        the twist bone flipped by about 170 degrees within a frame; the game's left arm rolls -54..20 degrees, its twist bone moves at most 17
        and its elbow at most 8-30 degrees per frame."""
        for sid in VD.ORDER:
            a = self.m[sid]["left_arm"]
            self.assertLessEqual(max(abs(v) for v in a["upperarm_roll_deg"]), 60, (sid, a))
            self.assertLessEqual(a["twist_bone_step_deg"], 25, (sid, a)); self.assertLessEqual(a["elbow_step_deg"], 35, (sid, a))
            self.assertGreaterEqual(a["elbow_deg"][0], 25, (sid, a))       # never locked straight

    def test_arms_stay_out_of_the_body(self):
        """arm_clip as measured before the counterweight arm was changed (Low: 4 vertices at the wrist, accepted)."""
        for sid in VD.ORDER:
            self.assertLessEqual(self.m[sid]["arm_clip"]["verts_inside_total"], 4 if sid == "Low" else 0, sid)

    def test_combo_steps_start_where_the_step_before_is(self):
        for sid in ("A2", "A3", "B"): self.assertLess(self.m[sid]["start_vs_previous_cm"], 0.01, sid)


if __name__ == "__main__":
    unittest.main()
