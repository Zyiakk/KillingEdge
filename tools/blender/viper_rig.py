"""The rig and the pose language of the sai attacks (viper_anims.py builds the seven sequences with it). Own code after the pattern of
RedDunesExile's tools/blender/reddunes_swim.py: a pose is a delta rotation in armature space on top of the rest (M = T(p) Q R0), arms and
legs by an own two-bone IK with a pole (elbow and knee stay in their plane), so nothing depends on the bone axes the FBX import guessed.

Coordinates (armature space, cm): she faces -Y, +X is her left, +Z up. Poses are written as flat dicts of numbers; positions use (x, f, z)
with f = forward = -Y, so the numbers read like the motion. Names ending in "_f" are forward positions: viper_anims.py authors them in the
world (planted feet stay put) and subtracts the actor's travel before solving. Angles in degrees.

  pel_x pel_f pel_z pel_yaw pel_pitch pel_roll   pelvis position and turn (yaw > 0 turns her left, pitch > 0 leans forward)
  ch_yaw ch_pitch ch_roll                        extra turn of the chest over the three spine bones
  gaze_x gaze_df gaze_z hd_yaw hd_pitch hd_roll  the head looks at (pel_x + gaze_x, pel_f + gaze_df, gaze_z), plus offsets
  clr_e clr_p cll_e cll_p                        clavicles: elevation, protraction
  hr_x hr_f hr_z / hl_x hl_f hl_z                wrist targets (right / left)
  hl_w hl_dx hl_df hl_dz                         left arm stretched out from the shoulder along (dx, df, dz), weight 0 (wrist target hl_*) .. 1;
                                                 for the counterweight arm, which follows the turning trunk instead of a fixed point
  pr_vx pr_vf pr_vz / pl_vx pl_vf pl_vz          elbow pole directions
  pl_auto pl_roll                                left elbow pole: weight 0 (pl_v*) .. 1 natural (natural_pole: no roll of the upper arm against the
                                                 stance, the elbow tip turns with the chest); pl_roll turns that elbow tip about the shoulder-wrist
                                                 line (degrees, > 0 lifts the tip on her outside)
  rr_roll rr_flex rr_dev / rl_...                hand roll about the forearm, wrist flex, wrist side bend
  aim_vx aim_vf aim_vz aim_w                     where the sai points (direction) and how much (0: the game's hold, 1: exactly)
  fl_x fl_f fl_lift fl_heel fl_yaw / fr_...      feet: ankle ground position, lift, heel raised about the toes, turn
  kl_vx kl_vf kl_vz / kr_vx kr_vf kr_vz          knee pole directions
  curl_l                                         left fingers (0 open .. 1 relaxed .. 2 closed)
"""
import math
from mathutils import Matrix, Quaternion, Vector

TOE = 12.5            # cm from the ankle forward to where the foot rolls over the toes
HEEL = 5.0            # cm from the ankle back to the heel's contact
ANK_Z = 7.2           # ankle height of a flat foot (kit rest 7.4, the game's idle 7)
ARM_STRETCH = 0.96    # a stretched arm (hl_w) reaches this share of its length: the elbow stays a little soft (about 30 degrees)
HAND_SHARE = 0.45    # of the turn that points the sai, the wrist takes this share, the bone Prop_R_Melee the rest
# The game holds the weapon bone Prop_R_Melee turned against the skeleton's rest: in every axe clip its local transform is the rest turned
# 70 degrees about the bone's -Z with a small offset (findings 2026-11-07, section 3: "steht in allen Axt-Angriffen fest"). The sai's grip
# placement (sai_shape.py) was made on that hold, so our sequences key it as the baseline and turn the sai from there.
# PROP_HOLD_* are measured values (the game's grip turn, read off the bone and checked against the .psa on every run), not copied animation data.
PROP_HOLD_ROT = Quaternion((0.819152, 0.0, 0.0, -0.573576))
PROP_HOLD_LOC = Vector((-0.47, -0.17, 0.0))
FIST = {"index": ((-4, 3, 40), (0, 0, 50), (0, 0, 46)), "middle": ((-3, 5, 44), (0, 0, 52), (0, 0, 44)),
        "ring": ((0, 8, 42), (0, 0, 52), (0, 0, 44)), "pinky": ((2, 12, 40), (0, 0, 50), (0, 0, 42)),
        "thumb": ((0, 8, 0), (-8, 10, 4), (0, 0, 58))}
RELAX = {"index": (8, 18, 12), "middle": (10, 22, 14), "ring": (12, 24, 14), "pinky": (14, 26, 14), "thumb": (0, 6, 10)}
FINGERS = ("index", "middle", "ring", "pinky", "thumb")


def R(axis, deg):
    return Quaternion(Vector(axis).normalized(), math.radians(deg))


def ypr(yaw=0.0, pitch=0.0, roll=0.0):
    """Turn about +Z (yaw), then lean forward about the turned X (pitch > 0 tips +Z towards -Y), then roll about the turned Y."""
    return R((0, 0, 1), yaw) @ R((1, 0, 0), pitch) @ R((0, 1, 0), roll)


def V(x, f, z):
    return Vector((x, -f, z))


def sai_dir_local(pitch_deg):
    """The sai's blade axis in the bone's frame: component +Z under the grip pitch, with UE's Y negated (in_hand.py)."""
    p = math.radians(pitch_deg); return Vector((-math.sin(p), 0.0, math.cos(p)))


def sai_point_local(p, loc, pitch_deg):
    """A point of the sai (component cm, sai_shape.py) in the bone's frame."""
    P = math.radians(pitch_deg)
    q = (math.cos(P) * p[0] - math.sin(P) * p[2] + loc[0], p[1] + loc[1], math.sin(P) * p[0] + math.cos(P) * p[2] + loc[2])
    return Vector((q[0], -q[1], q[2]))


def foot_ankle(x, f, lift, heel, yaw):
    """Ankle position of a foot whose flat ankle stands at (x, f), raised by lift, turned yaw; heel > 0 raises the heel about the toes,
    heel < 0 raises the toes about the heel (landing heel first)."""
    h = math.radians(heel); Q = R((0, 0, 1), yaw)
    if heel >= 0:
        piv = V(x, f, 0) + Q @ V(0, TOE, 0); off = (-TOE, ANK_Z)
    else:
        piv = V(x, f, 0) + Q @ V(0, -HEEL, 0); off = (HEEL, ANK_Z)
    fp = off[0] * math.cos(h) + off[1] * math.sin(h); zp = -off[0] * math.sin(h) + off[1] * math.cos(h)
    return piv + Q @ V(0, fp, zp) + Vector((0, 0, lift))


class Rig:
    def __init__(self, arm, grip_pitch):
        self.arm = arm; self.pbs = arm.pose.bones; self.r0 = {}; self.h = {}; self.grip_pitch = grip_pitch
        for b in arm.data.bones: self.r0[b.name] = b.matrix_local.to_3x3(); self.h[b.name] = b.head_local.copy()
        for pb in self.pbs: pb.rotation_mode = "QUATERNION"
        self.rest_local = {}
        for pb in self.pbs:
            b = pb.bone; self.rest_local[pb.name] = b.matrix_local if b.parent is None else b.parent.matrix_local.inverted() @ b.matrix_local
        self.parent = {pb.name: (pb.parent.name if pb.parent else None) for pb in self.pbs}
        self.len = {}; self.frame0 = {}
        for s in "lr":
            for up, lo, end, kind in (("upperarm_", "lowerarm_", "hand_", "arm"), ("thigh_", "calf_", "foot_", "leg")):
                u, l, e = up + s, lo + s, end + s
                a0, a1 = (self.h[l] - self.h[u]).normalized(), (self.h[e] - self.h[l]).normalized()
                self.len[kind + s] = ((self.h[l] - self.h[u]).length, (self.h[e] - self.h[l]).length)
                self.frame0[u] = self.frame(a0, -self.r0[u].col[2]); self.frame0[l] = self.frame(a1, -self.r0[l].col[2])
        self.prop_hold = self.rest_local["Prop_R_Melee"] @ (Matrix.Translation(PROP_HOLD_LOC) @ PROP_HOLD_ROT.to_matrix().to_4x4())
        self.blade = sai_dir_local(grip_pitch)
        self.miss = {}; self.nat = None

    def natural_ref(self, P):
        """Takes the left arm of pose P (the stance) as the reference of a natural arm: direction shoulder -> wrist and the elbow tip, in the
        chest's frame. natural_pole() swings that arm onto a new direction by the shortest turn, so the upper arm never rolls against the
        stance (a pole fixed in anim space rolled it up to 180 degrees while the trunk turned, and the twist bone flipped; 2026-11-17)."""
        self.nat = None; res = self.solve(P); chest = res["spine_03"][1].inverted()
        S, E, H = res["upperarm_l"][0], res["lowerarm_l"][0], res["hand_l"][0]; a = (H - S).normalized(); e = E - S
        self.nat = (chest @ a, (chest @ (e - a * e.dot(a))).normalized())

    def natural_pole(self, chest, S, T, roll):
        a0, e0 = self.nat; a = (chest.inverted() @ (T - S)).normalized()
        if a.dot(a0) < -0.95: raise ValueError("left arm points straight against its stance direction: the natural pole is undefined")
        p = a0.rotation_difference(a) @ e0
        return chest @ (Quaternion(a, math.radians(-roll)) @ p)

    @staticmethod
    def frame(a, h):
        a = a.normalized(); h = (h - a * h.dot(a)).normalized()
        return Matrix((a, h, a.cross(h))).transposed()

    def child(self, res, name, parent, q):
        res[name] = (res[parent][0] + res[parent][1] @ (self.h[name] - self.h[parent]), q)

    def limb(self, res, up, lo, parent, target, pole, lens, straight=177.0):
        """Two-bone IK: the joint bends towards pole in the plane through root and target; returns (Q upper, Q lower, end point)."""
        self.child(res, up, parent, Quaternion()); S = res[up][0]; l1, l2 = lens
        reach = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(straight)))
        d = target - S; dist = max(min(d.length, reach), abs(l1 - l2) + 1.0); dn = d.normalized()
        bend = (pole - dn * pole.dot(dn)).normalized()
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); hg = math.sqrt(max(l1 * l1 - a * a, 0.0))
        J = S + dn * a + bend * hg; H = S + dn * dist; hinge = bend.cross(dn).normalized()
        qu = (self.frame(J - S, hinge) @ self.frame0[up].inverted()).to_quaternion()
        ql = (self.frame(H - J, hinge) @ self.frame0[lo].inverted()).to_quaternion()
        res[up] = (S, qu); res[lo] = (J, ql)
        return qu, ql, H

    @staticmethod
    def twist_part(q_rel, axis):
        p = Vector(q_rel[1:]); proj = axis * p.dot(axis); ang = 2.0 * math.atan2(proj.dot(axis), q_rel.w)
        return math.degrees(math.atan2(math.sin(ang), math.cos(ang)))

    def matrix(self, res, name):
        p, q = res[name]; return Matrix.Translation(p) @ (q.to_matrix() @ self.r0[name]).to_4x4()

    def solve(self, P):
        """Pose dict (anim space) -> armature-space (position, delta rotation) of every driven bone, Prop_R_Melee included."""
        res = {}; body = ypr(P["pel_yaw"], P["pel_pitch"], P["pel_roll"])
        res["pelvis"] = (V(P["pel_x"], P["pel_f"], P["pel_z"]), body); q = body; prev = "pelvis"
        for name, share in (("spine_01", 0.3), ("spine_02", 0.35), ("spine_03", 0.35)):
            q = q @ ypr(P["ch_yaw"] * share, P["ch_pitch"] * share, P["ch_roll"] * share); self.child(res, name, prev, q); prev = name
        chest = q
        # the head looks at a point ahead: whatever the trunk turns, she keeps her eyes on the target (clamped to what a neck does)
        self.child(res, "neck_01", "spine_03", chest)
        hp = res["neck_01"][0] + chest @ (self.h["head"] - self.h["neck_01"])
        tgt = V(P["pel_x"] + P["gaze_x"], P["pel_f"] + P["gaze_df"], P["gaze_z"]); dl = chest.inverted() @ (tgt - hp)
        yaw = math.degrees(math.atan2(dl.x, -dl.y)); pitch = math.degrees(math.atan2(-dl.z, math.hypot(dl.x, dl.y)))
        yaw = max(-75.0, min(75.0, yaw)) + P["hd_yaw"]; pitch = max(-35.0, min(55.0, pitch)) + P["hd_pitch"]
        qn = chest @ ypr(0.4 * yaw, 0.4 * pitch, 0.0); res["neck_01"] = (res["neck_01"][0], qn)
        self.child(res, "head", "neck_01", qn @ ypr(0.6 * yaw, 0.6 * pitch, P["hd_roll"]))
        for s, sg, k in (("l", 1.0, "l"), ("r", -1.0, "r")):
            elev, prot = P["cl%s_e" % k], P["cl%s_p" % k]
            self.child(res, "clavicle_" + s, "spine_03", chest @ R((0, 0, 1), -sg * prot) @ R((0, 1, 0), -sg * elev))
            T = V(P["h%s_x" % k], P["h%s_f" % k], P["h%s_z" % k]); pole = V(P["p%s_vx" % k], P["p%s_vf" % k], P["p%s_vz" % k])
            if s == "l" and P["hl_w"] > 0:
                c = res["clavicle_l"]; S = c[0] + c[1] @ (self.h["upperarm_l"] - self.h["clavicle_l"])
                # blend about the shoulder (direction turned, distance blended), not along the straight line between the two points: that line
                # passed close to the shoulder while the trunk snapped round, and the elbow folded to 150 degrees for a few frames (2026-11-17)
                w = min(1.0, P["hl_w"]); da = T - S; db = V(P["hl_dx"], P["hl_df"], P["hl_dz"]).normalized() * (ARM_STRETCH * sum(self.len["arml"]))
                turn = Quaternion().slerp(da.normalized().rotation_difference(db.normalized()), w)
                T = S + (turn @ da.normalized()) * (da.length + (db.length - da.length) * w)
            if s == "l" and P.get("pl_auto", 0.0) > 0 and self.nat is not None:
                c = res["clavicle_l"]; S = c[0] + c[1] @ (self.h["upperarm_l"] - self.h["clavicle_l"]); w = min(1.0, P["pl_auto"])
                pole = pole.normalized() * (1.0 - w) + self.natural_pole(chest, S, T, P.get("pl_roll", 0.0)) * w
            qu, ql, H = self.limb(res, "upperarm_" + s, "lowerarm_" + s, "clavicle_" + s, T, pole, self.len["arm" + s])
            self.miss["hand_" + s] = (T - H).length
            al = (self.h["hand_" + s] - self.h["lowerarm_" + s]).normalized()
            roll = sg * P["r%s_roll" % k]; qr = ql @ Quaternion(al, math.radians(roll)); a_now = ql @ al
            palm = qr @ (sg * self.r0["hand_" + s].col[1]); axis = a_now.cross(palm).normalized()
            dev = a_now.cross(axis).normalized()
            self.child(res, "hand_" + s, "lowerarm_" + s, Quaternion(dev, math.radians(sg * P["r%s_dev" % k])) @ Quaternion(axis, math.radians(P["r%s_flex" % k])) @ qr)
            self.child(res, "lowerarm_twist_01_" + s, "lowerarm_" + s, ql @ Quaternion(al, math.radians(roll * 0.5)))
            au = (self.h["lowerarm_" + s] - self.h["upperarm_" + s]).normalized()
            tw = self.twist_part(res["clavicle_" + s][1].inverted() @ qu, au)
            self.child(res, "upperarm_twist_01_" + s, "upperarm_" + s, qu @ Quaternion(au, math.radians(-0.5 * tw)))
        self.aim(res, P)
        for s, sg, k in (("l", 1.0, "l"), ("r", -1.0, "r")):
            self.child(res, "thigh_" + s, "pelvis", Quaternion())
            target = foot_ankle(P["f%s_x" % k], P["f%s_f" % k], P["f%s_lift" % k], P["f%s_heel" % k], P["f%s_yaw" % k])
            pole = V(P["k%s_vx" % k], P["k%s_vf" % k], P["k%s_vz" % k])
            qt, qc, H = self.limb(res, "thigh_" + s, "calf_" + s, "pelvis", target, pole, self.len["leg" + s])
            self.miss["foot_" + s] = (target - H).length
            at = (self.h["calf_" + s] - self.h["thigh_" + s]).normalized()
            tw = self.twist_part(body.inverted() @ qt, at)
            self.child(res, "thigh_twist_01_" + s, "thigh_" + s, qt @ Quaternion(at, math.radians(-0.5 * tw)))
            self.child(res, "foot_" + s, "calf_" + s, R((0, 0, 1), P["f%s_yaw" % k]) @ R((1, 0, 0), P["f%s_heel" % k]))
        return res

    def aim(self, res, P):
        """Points the sai: of the turn from where the game's hold points it to the wanted direction, the wrist takes HAND_SHARE, the bone
        Prop_R_Melee the rest. aim_w 0 leaves the game's hold, 1 points exactly."""
        w = max(0.0, min(1.0, P["aim_w"])); d = V(P["aim_vx"], P["aim_vf"], P["aim_vz"]).normalized()
        Mh = self.matrix(res, "hand_r"); g = (Mh @ self.prop_hold).to_3x3() @ self.blade
        if w > 0:
            turn = Quaternion().slerp(g.rotation_difference(d), HAND_SHARE * w)
            p, q = res["hand_r"]; res["hand_r"] = (p, turn @ q); Mh = self.matrix(res, "hand_r")
        Mp = Mh @ self.prop_hold; Rw = Mp.to_3x3().normalized(); g = Rw @ self.blade
        rest = Quaternion().slerp(g.rotation_difference(d), w) if w > 0 else Quaternion()
        Rw = rest.to_matrix() @ Rw
        res["Prop_R_Melee"] = (Mp.to_translation(), (Rw @ self.r0["Prop_R_Melee"].inverted()).to_quaternion())
        ang = math.degrees((Mh @ self.prop_hold).to_3x3().to_quaternion().rotation_difference(Rw.to_quaternion()).angle)
        self.prop_turn = min(ang, 360.0 - ang)

    def key(self, P, f):
        res = self.solve(P); M = {}
        for name in self._driven(res):
            par = self.parent[name]; M[name] = self.matrix(res, name)
            basis = self.rest_local[name].inverted() @ (M[par].inverted() if par else Matrix.Identity(4)) @ M[name]
            pb = self.pbs[name]; pb.rotation_quaternion = basis.to_quaternion().normalized()
            pb.keyframe_insert("rotation_quaternion", frame=f)
            # every bone's location is keyed too: a bone without location keys keeps what an earlier action left in the pose
            pb.location = basis.to_translation() if name in ("pelvis", "Prop_R_Melee") else Vector(); pb.keyframe_insert("location", frame=f)
        done = set(self._driven(res))
        for pb in self.pbs:               # every other bone at its rest, keyed: nothing of an earlier action may stay in the pose
            if pb.name in done or pb.name.split("_")[0] in FINGERS: continue
            pb.rotation_quaternion = Quaternion(); pb.location = Vector(); pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
        for fn in FINGERS:
            for j in range(3):
                pb = self.pbs["%s_%02d_r" % (fn, j + 1)]; e = FIST[fn][j]
                pb.rotation_quaternion = ypr_local(e); pb.location = Vector(); pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
                pb = self.pbs["%s_%02d_l" % (fn, j + 1)]; c = RELAX[fn][j] * P["curl_l"]
                pb.rotation_quaternion = Quaternion((0, 0, 1), math.radians(c)); pb.location = Vector()
                pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
        return res

    def _driven(self, res):
        if not hasattr(self, "_ord"):
            ord_ = []

            def walk(b):
                if b.name in res: ord_.append(b.name)
                for c in b.children: walk(c)
            for b in self.arm.data.bones:
                if b.parent is None: walk(b)
            self._ord = ord_
        return self._ord


def ypr_local(e):
    """A finger joint's local rotation from (x, y, z) degrees, applied x, then y, then z (Blender's XYZ Euler)."""
    from mathutils import Euler
    return Euler([math.radians(v) for v in e], "XYZ").to_quaternion()


# ---------------------------------------------------------------------------------------------------------------- keyed pose tracks
def _slopes(ts, vs):
    """Monotone cubic (Fritsch-Butland): no overshoot between keys, flat at the ends and at every turning point, so a planted foot holds
    still and a held pose holds."""
    n = len(ts); m = [0.0] * n
    if n < 2: return m
    d = [(vs[i + 1] - vs[i]) / (ts[i + 1] - ts[i]) for i in range(n - 1)]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0: m[i] = 0.0
        else:
            h0, h1 = ts[i] - ts[i - 1], ts[i + 1] - ts[i]
            m[i] = 3 * (h0 + h1) / ((2 * h1 + h0) / d[i - 1] + (h1 + 2 * h0) / d[i])
    return m


class Tracks:
    """Keys per pose number; each number interpolates over its own keys only, so feet, trunk and arms can be keyed at their own times."""

    def __init__(self, base):
        self.k = {n: {} for n in base}; self.add(0.0, base)

    def add(self, t, pose=None, **kw):
        for n, v in dict(pose or {}, **kw).items():
            if n not in self.k: raise KeyError("unknown pose number " + n)
            self.k[n][round(t, 4)] = float(v)
        return self

    def value(self, n, t):
        ks = sorted(self.k[n].items()); ts = [a for a, _ in ks]; vs = [b for _, b in ks]
        if t <= ts[0]: return vs[0]
        if t >= ts[-1]: return vs[-1]
        m = _slopes(ts, vs)
        for i in range(len(ts) - 1):
            if t <= ts[i + 1]:
                h = ts[i + 1] - ts[i]; u = (t - ts[i]) / h
                return ((2 * u ** 3 - 3 * u ** 2 + 1) * vs[i] + (u ** 3 - 2 * u ** 2 + u) * h * m[i] + (-2 * u ** 3 + 3 * u ** 2) * vs[i + 1]
                        + (u ** 3 - u ** 2) * h * m[i + 1])
        return vs[-1]

    def pose(self, t):
        return {n: self.value(n, t) for n in self.k}
