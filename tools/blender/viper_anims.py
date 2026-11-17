# blender -b --factory-startup --python-exit-code 1 --python tools/blender/viper_anims.py -- [--out <fbx dir>] [--review <dir>] [--only A1,B]
#        [--data <json>] [--ref <dir with the axe .psa>] [--no-review]
# The sai's own attacks (stage 2, internal design notes), entirely procedural: keys are computed on
# the kit's rig (AltUI animlib.load_jodi) from the pose language of viper_rig.py and the times of viper_data.py; no animation of the game or of
# another game goes in. Writes per sequence build/killingedge/anims/KE_Viper_<id>.fbx and the data file assets/anims/viper_anims.json (curves
# and notify times for Task 3). With --review: contact sheets, the sai tip's path, clearance sai-body over every frame, the axe for comparison
# (read at build time from the .psa in build/killingedge/ref, never committed). Prints VIPER OK at the end.
#
# Movement: no root motion. The actor moves by the curve Root Move Forward Speed (viper_data.SEQ[..]["root"]); the motion is authored in the
# world with planted feet and the actor's travel is subtracted before solving, so the feet stand still on the ground while she lunges.
import datetime, json, math, os, sys
import bpy
from mathutils import Matrix, Quaternion, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
ALTUI = os.environ.get("ALTUI_DEV") or os.path.join(REPO, "..", "..", "AltUI", "dev")
sys.path[:0] = [os.path.join(ALTUI, "assets", "anim", "blender"), os.path.join(ALTUI, "assets", "anim"), HERE]
import animlib
import sai_shape as SS
import viper_data as VD
import viper_rig as VR
from viper_rig import V

BUILD = os.path.join(REPO, "build", "killingedge")
REF = os.path.join(BUILD, "ref", "Project", "Character", "Jodi", "Animations")
GRIP_LOC = SS.grip_location()

# ------------------------------------------------------------------------------------------------------------------------------- poses
# Combat stance at rest, close to the game's melee idle (the end of its axe clips), so the montage's 0.25 s blends hide the rest: left foot
# ahead, right foot back and turned out, hips turned right, the weapon hand low beside the right hip, the sai's point forward and up. Own
# numbers, checked joint by joint against the game's idle (probe in the review: joints within 3 cm, sai tip within 1 cm).
IDLE = {"pel_x": 0, "pel_f": -3, "pel_z": 86, "pel_yaw": -28, "pel_pitch": 3, "pel_roll": 0, "ch_yaw": -2, "ch_pitch": 11, "ch_roll": 0,
        "gaze_x": 0, "gaze_df": 300, "gaze_z": 150, "hd_yaw": 0, "hd_pitch": 0, "hd_roll": 0, "clr_e": 0, "clr_p": 0, "cll_e": 0, "cll_p": 0,
        "hr_x": -23, "hr_f": -16, "hr_z": 87, "hl_x": 16, "hl_f": 14, "hl_z": 86, "pr_vx": 0.05, "pr_vf": -1, "pr_vz": 0, "pl_vx": 1, "pl_vf": -0.9, "pl_vz": 0,
        "rr_roll": -35, "rr_flex": -13, "rr_dev": -3, "rl_roll": 0, "rl_flex": -24, "rl_dev": -3, "aim_vx": 0, "aim_vf": 1, "aim_vz": 0, "aim_w": 0,
        "fl_x": 13, "fl_f": 13, "fl_lift": 0, "fl_heel": 0, "fl_yaw": -8, "fr_x": -7, "fr_f": -23, "fr_lift": 0, "fr_heel": 0, "fr_yaw": -48,
        "kl_vx": -0.1, "kl_vf": 1, "kl_vz": 0, "kr_vx": -0.6, "kr_vf": 0.8, "kr_vz": 0, "curl_l": 1,
        "hl_w": 0, "hl_dx": 0.35, "hl_df": -1, "hl_dz": -0.3, "pl_auto": 0, "pl_roll": 0}
# Crouched: the game's crouch with a melee weapon (right knee on the ground, left foot flat ahead), same check.
CROUCH = dict(IDLE, pel_x=3, pel_f=-11, pel_z=35, pel_yaw=-20, pel_pitch=0, ch_yaw=7, ch_pitch=27, gaze_z=100, hr_x=-24, hr_f=-19, hr_z=36,
              hl_x=27, hl_f=0, hl_z=36, rr_roll=-30, rr_flex=-9, rr_dev=6, rl_roll=-36, rl_flex=-9, rl_dev=-1, fl_x=14, fl_f=3, fr_x=-13, fr_f=-36.6,
              fr_yaw=-17, fr_heel=15, kl_vx=0.0, kl_vf=1, kl_vz=0, kr_vx=-0.3, kr_vf=0.6, kr_vz=-1)
# The counterweight arm (hl_w 1) is stretched out behind from the shoulder, elbow soft. Its elbow pole is the natural one (pl_auto 1,
# viper_rig.Rig.natural_pole): the upper arm keeps the stance's roll against the chest. Until 2026-11-17 the pole was fixed in anim space
# (down) while the trunk turned 50-80 degrees: the upper arm rolled 120-180 degrees against the stance (elbow tip down and forward, palm up),
# the twist bone flipped by about 170 degrees within a frame several times per attack, and the 60 degree hand roll meant to turn the palm down
# added a twist at the wrist (play tests 1 and 2). With the natural pole the palm faces down by itself; the hand keeps a small roll.
STRETCH_ROLL = 15
FWD = ("pel_f", "hr_f", "hl_f", "fl_f", "fr_f")      # forward positions: authored in the world, the actor's travel is subtracted


def shifted(P, d):
    return {k: (v + d if k in FWD else v) for k, v in P.items()}


def lunge_z(back_f, pel_f, top=68.0, leg=76.0, front_f=None):
    """Pelvis height of a lunge: neither hip may be further from its ankle than the leg reaches (a little short of straight)."""
    dx = abs(pel_f - back_f)
    if front_f is not None: dx = max(dx, abs(front_f - pel_f))
    return min(top, VR.ANK_Z + 1.0 + math.sqrt(max(leg * leg - dx * dx, 100.0)))


def step(T, side, t0, t1, to_f, lift=9.0, yaw=None, push=0.0, land=-10.0, to_x=None):
    """A step of one foot from where it stands at t0 to to_f at t1: heel pushes off (push degrees, back foot) while the toes stay, the foot
    swings with lift cm at its highest, lands heel first (land degrees toes up) and rolls flat."""
    k = "f" + side; cur = T.pose(t0); d = t1 - t0
    T.add(t0, **{k + "_f": cur[k + "_f"], k + "_x": cur[k + "_x"], k + "_lift": 0, k + "_heel": cur[k + "_heel"], k + "_yaw": cur[k + "_yaw"]})
    if push: T.add(t0 + 0.25 * d, **{k + "_heel": push, k + "_lift": 0}); T.add(t0 + 0.3 * d, **{k + "_f": cur[k + "_f"]})
    T.add(t0 + 0.55 * d, **{k + "_lift": lift}); T.add(t0 + 0.75 * d, **{k + "_heel": land})
    T.add(t1 - 0.12 * d, **{k + "_lift": 0.25 * lift}); T.add(t1, **{k + "_f": to_f, k + "_lift": 0, k + "_heel": 0})
    if to_x is not None: T.add(t1, **{k + "_x": to_x})
    if yaw is not None: T.add(t1, **{k + "_yaw": yaw})


def spiral(T, sid, tm, thrust_z, gather):
    """Spiral thrust: the trunk winds away (hips and chest turn right, the weapon hand goes low behind the hip, the left arm comes up), the
    left foot sets far ahead and the hips drop; then the body snaps back the other way and the right arm shoots straight out, shoulders in
    line with it. Hold the lunge, bring the right foot up, back to the stance. tm: g0 g1 (right foot gathers, A2/A3), l0 l1 (left step),
    tc (chambered), te (arm out), th (end of the hold), r0 r1 (right foot comes up), ti (stance)."""
    S = T.pose(0.0); D = VD.travel(sid); L0, R0 = S["fl_f"], S["fr_f"]; Lf = IDLE["fl_f"] + D; Rf_end = IDLE["fr_f"] + D
    back = R0
    if gather:                                         # from the last lunge: the right foot comes up behind the left first
        back = L0 - 40.0
        step(T, "r", tm["g0"], tm["g1"], back, lift=8, yaw=-55, push=18, land=-6)
        T.add(tm["g1"], pel_f=0.5 * (L0 + back) - 2, pel_z=80, pel_pitch=6)
    pel_wind = (0.5 * (L0 + back) + 2) if gather else S["pel_f"] + 8
    if gather:                                         # the arm comes back low and wide: a bent arm with the point still forward
        T.add(0.45 * tm["tc"], hr_x=-33, hr_f=S["hr_f"] - 30, hr_z=S["hr_z"] - 22, aim_vx=-0.2, aim_vf=1, aim_vz=-0.1, aim_w=0.95, pr_vx=-1, pr_vf=-0.3, pr_vz=-0.3)
        # the left arm comes from behind (stretched) to the front past her side, not through the chest
        T.add(0.55 * tm["tc"], hl_w=0, hl_x=46, hl_f=pel_wind + 4, hl_z=112, rl_roll=0)
    T.add(tm["tc"], pel_yaw=-52, ch_yaw=-28, ch_pitch=6, pel_pitch=5, pel_f=pel_wind, pel_z=78 if not gather else 79,
          hr_x=-30, hr_f=pel_wind - 17, hr_z=(78 if not gather else 79) + 5, pr_vx=-0.7, pr_vf=-1, pr_vz=-0.2,
          hl_x=8, hl_f=pel_wind + 56, hl_z=124, hl_w=0, rl_roll=0, curl_l=0.7, cll_p=8,
          aim_vx=-0.1, aim_vf=1, aim_vz=-0.18, aim_w=0.85, rr_roll=-60, rr_flex=-5)
    T.add(tm["l0"], fl_yaw=S["fl_yaw"])
    step(T, "l", tm["l0"], tm["l1"], Lf, lift=10, yaw=-4, land=-12)
    pel_hit = back + 0.5 * (Lf - back); z_hit = lunge_z(back, pel_hit, front_f=Lf)
    T.add(tm["l1"], pel_f=pel_hit - 9, pel_z=z_hit + 5)     # the hips travel with the stepping foot, or the leg cannot reach
    # the snap: slow out of the wind-up, then fast; the arm arrives a frame after the hips
    a = tm["tc"] + 0.4 * (tm["te"] - tm["tc"])
    T.add(a, pel_yaw=-40, ch_yaw=-22)
    T.add(tm["te"] - 0.03, pel_yaw=18, ch_yaw=14)
    T.add(tm["te"] + 0.02, pel_yaw=30, ch_yaw=24, ch_pitch=14, pel_pitch=9, pel_f=pel_hit, pel_z=z_hit,
          clr_p=14, clr_e=4, rl_roll=STRETCH_ROLL, hl_dx=0.35, hl_df=-1, hl_dz=-0.3, curl_l=1.1, cll_p=0,
          fr_yaw=-72, kr_vx=-0.5, kr_vf=1, kr_vz=-0.3, kl_vx=0.15, kl_vf=1)
    # the counterweight arm opens with the snap and is out a little after the thrust: spread over about 0.25 s, so the elbow does not jump
    # open by 70 degrees within two frames (the game's left arm opens at most 8-30 degrees per frame)
    T.add(a, hr_x=-21, hr_f=pel_wind + 4, hr_z=thrust_z - 25, hl_w=0.2)
    T.add(tm["te"] + 0.10, hl_w=1)
    T.add(tm["te"] - 0.04, hr_x=-8, hr_f=pel_hit + 70, hr_z=thrust_z - 4, aim_vx=0, aim_vf=1, aim_vz=0.02 * (thrust_z - 120) / 20, aim_w=1,
          pr_vx=-0.4, pr_vf=0, pr_vz=-1, rr_roll=-80, rr_flex=0)
    T.add(tm["te"], hr_x=-3, hr_f=pel_hit + 110, hr_z=thrust_z)
    # hold the lunge: the arm eases back a little, hips settle
    T.add(tm["th"], pel_yaw=24, ch_yaw=18, ch_pitch=12, pel_f=pel_hit + 2, pel_z=z_hit + 2, hr_x=-6, hr_f=pel_hit + 52, hr_z=thrust_z - 8,
          hl_w=1, hl_dz=-0.4, clr_p=8, aim_w=1)
    # recovery: right foot comes up, she rises and turns back into the stance
    step(T, "r", tm["r0"], tm["r1"], Rf_end, lift=10, yaw=IDLE["fr_yaw"], push=22, land=-8)
    end = shifted(IDLE, D)
    T.add(tm["r0"] + 0.5 * (tm["r1"] - tm["r0"]), pel_yaw=-5, ch_yaw=4, aim_w=0.6, hr_x=-30, hr_f=pel_hit + 30, hr_z=98,
          hl_x=40, hl_f=pel_hit + 10, hl_z=105, hl_w=0, rl_roll=0)
    T.add(tm["ti"], end)


def snake(T, sid, tm, thrust_z, voice_heavy=False):
    """Snake bite: she sinks deep with the right foot drawn up behind the left, the sai close at her side, holds a beat, then shoots into a long
    lunge on the right foot; the thrust goes flat at belly height, the left arm lifts behind as a counterweight. Then the point drops away,
    the left foot passes forward and she stands up in the stance. tm: g0 g1 (right foot gathers), tx (coil ends), x0 x1 (lunge), te (arm
    out), d0 d1 (point down), p0 p1 (left foot passes), ti (stance)."""
    S = T.pose(0.0); D = VD.travel(sid); L0 = S["fl_f"]; Rg = L0 - 22.0; Rf = IDLE["fr_f"] + D; Lend = IDLE["fl_f"] + D
    step(T, "r", tm["g0"], tm["g1"], Rg, lift=7, yaw=-60, push=15, land=-4)
    T.add(0.5 * tm["g1"], hr_x=-34, hr_f=S["hr_f"] - 30, hr_z=S["hr_z"] - 25, aim_vx=-0.25, aim_vf=1, aim_vz=-0.1, aim_w=0.95, pr_vx=-1, pr_vf=-0.3, pr_vz=-0.3)
    pc = 0.5 * (L0 + Rg) + 3
    for t, z in ((tm["g1"], 52), (tm["tx"], 49)):
        T.add(t, pel_f=pc + (2 if t == tm["tx"] else 0), pel_z=z, pel_yaw=-40, pel_pitch=16, ch_yaw=-22, ch_pitch=24,
              hr_x=-33, hr_f=pc - 4, hr_z=z + 20, pr_vx=-0.8, pr_vf=-0.6, pr_vz=-0.3, rr_roll=-55, rr_flex=-5,
              aim_vx=-0.3, aim_vf=1, aim_vz=-0.15, aim_w=0.9, hl_x=14, hl_f=pc + 52, hl_z=z + 40, hl_w=0, rl_roll=0, curl_l=0.8,
              kl_vx=0.2, kl_vf=1, kl_vz=0, kr_vx=-0.3, kr_vf=1, kr_vz=0, gaze_z=thrust_z + 25)
    step(T, "r", tm["x0"], tm["x1"], Rf, lift=8, yaw=-2, push=0, land=-14)
    pel_hit = L0 + 0.55 * (Rf - L0); z_hit = lunge_z(L0, pel_hit, top=64.0, front_f=Rf)
    T.add(tm["x0"] + 0.04, pel_yaw=-25, ch_yaw=-14)
    T.add(tm["te"] - 0.02, pel_yaw=42, ch_yaw=22)
    T.add(tm["te"] + 0.03, pel_yaw=50, ch_yaw=26, pel_pitch=14, ch_pitch=8, pel_f=pel_hit, pel_z=z_hit, clr_p=14, clr_e=2,
          rl_roll=STRETCH_ROLL, hl_dx=0.3, hl_df=-1, hl_dz=0.2, curl_l=0.4, cll_e=12,
          fl_yaw=-62, kl_vx=0.6, kl_vf=1, kl_vz=-0.4, kr_vx=0.05, kr_vf=1, kr_vz=0)
    T.add(tm["x0"] + 0.06, hr_x=-31, hr_f=pc + 14, hr_z=thrust_z - 6, hl_w=0.25)
    T.add(tm["te"] + 0.12, hl_w=1)                       # the counterweight arm opens over about 0.2 s (see spiral)
    T.add(tm["te"] - 0.03, hr_x=-8, hr_f=pel_hit + 80, hr_z=thrust_z, aim_vx=0, aim_vf=1, aim_vz=-0.02, aim_w=1, pr_vx=-0.5, pr_vf=0, pr_vz=-1,
          rr_roll=-82, rr_flex=0)
    T.add(tm["te"], hr_x=-4, hr_f=pel_hit + 120, hr_z=thrust_z)
    T.add(tm["d0"], pel_yaw=46, ch_yaw=22, pel_f=pel_hit + 2, pel_z=z_hit + 1, hr_x=-6, hr_f=pel_hit + 82, hr_z=thrust_z - 4, aim_vz=-0.04)
    # the point drops down and away to her right
    T.add(tm["d1"], hr_x=-34, hr_f=pel_hit + 40, hr_z=z_hit + 22, aim_vx=-0.8, aim_vf=0.45, aim_vz=-1, aim_w=1, rr_roll=-40, pr_vx=-1, pr_vf=-0.2, pr_vz=-0.4,
          hl_w=1, hl_dz=-0.3, curl_l=0.9, cll_e=0)
    step(T, "l", tm["p0"], tm["p1"], Lend, lift=12, yaw=IDLE["fl_yaw"], push=8, land=-10)
    T.add(tm["p0"] + 0.3 * (tm["p1"] - tm["p0"]), pel_f=pel_hit + 5, pel_z=z_hit + 4)   # the hips wait until the back foot is off the floor
    T.add(tm["p0"] + 0.6 * (tm["p1"] - tm["p0"]), pel_yaw=0, ch_yaw=6, pel_f=0.5 * (pel_hit + IDLE["pel_f"] + D), pel_z=78, aim_w=0.5,
          fr_yaw=-30, hr_x=-30, hr_f=0.5 * (pel_hit + IDLE["pel_f"] + D) - 8, hr_z=88,
          hl_x=28, hl_f=0.5 * (pel_hit + IDLE["pel_f"] + D) + 14, hl_z=95, hl_w=0, rl_roll=0)
    T.add(tm["ti"], shifted(IDLE, D))


def crouch(T, sid):
    """Crouched: a short thrust from the knee forward and a little upwards, the hips rise, the knee stays down."""
    T.add(0.20, pel_yaw=-42, ch_yaw=-22, pel_z=37, pel_f=-12, hr_x=-26, hr_f=-34, hr_z=44, pr_vx=-0.8, pr_vf=-1, pr_vz=0, aim_vx=0.05, aim_vf=1,
          aim_vz=0.05, aim_w=0.85, rr_roll=-55, hl_x=20, hl_f=22, hl_z=58, curl_l=0.7, pl_vz=-0.6)
    T.add(0.30, pel_yaw=-20, ch_yaw=-10, hr_x=-20, hr_f=-5, hr_z=58)
    T.add(0.36, pel_yaw=16, ch_yaw=16, ch_pitch=20, pel_z=44, pel_f=-4, hr_x=-6, hr_f=70, hr_z=82, aim_vx=0, aim_vf=1, aim_vz=0.18, aim_w=1,
          pr_vx=-0.4, pr_vf=0, pr_vz=-1, rr_roll=-80, rr_flex=0, clr_p=14, hl_x=30, hl_f=-8, hl_z=62, curl_l=1.1, kr_vx=-0.4, fl_heel=0)
    T.add(0.40, pel_yaw=20, ch_yaw=20, hr_x=-3, hr_f=110, hr_z=86)
    T.add(0.62, pel_yaw=16, ch_yaw=16, pel_z=43, hr_x=-6, hr_f=55, hr_z=80, clr_p=8)
    T.add(0.80, pel_yaw=-8, ch_yaw=0, pel_z=38, hr_x=-30, hr_f=10, hr_z=52, aim_w=0.4, hl_x=28)
    T.add(0.92, CROUCH)


def low(T, sid):
    """Low target: the sai goes up beside the head, point down, then she sinks into her knees and drives it down at a body on the floor ahead."""
    T.add(0.24, pel_yaw=-14, ch_yaw=-6, pel_z=87, pel_pitch=0, ch_pitch=2, pel_f=-1, hr_x=-32, hr_f=14, hr_z=136, pr_vx=-1, pr_vf=-0.3, pr_vz=0.6,
          aim_vx=0, aim_vf=0.8, aim_vz=-1, aim_w=0.9, rr_roll=-10, rr_flex=10, hl_x=16, hl_f=26, hl_z=96, curl_l=0.6, pl_vz=-1,
          gaze_df=110, gaze_z=10)
    T.add(0.33, pel_z=80, hr_x=-22, hr_f=32, hr_z=112, pr_vx=-1, pr_vf=-0.2, pr_vz=-0.2)
    T.add(0.41, pel_z=66, pel_f=6, pel_pitch=22, ch_pitch=24, pel_yaw=-6, ch_yaw=0, hr_x=-12, hr_f=60, hr_z=66, aim_vx=0, aim_vf=0.75, aim_vz=-1,
          aim_w=1, rr_roll=-30, rr_flex=0, pr_vx=-0.6, pr_vf=-0.2, pr_vz=-1, clr_p=10, hl_x=30, hl_f=30, hl_z=75, curl_l=1.0,
          kl_vx=0.1, kl_vf=1, kr_vx=-0.5, kr_vf=1, kr_vz=-0.2, fr_heel=12)
    T.add(0.60, pel_z=67, hr_x=-14, hr_f=56, hr_z=70, aim_vf=0.7)
    T.add(0.80, pel_z=78, pel_pitch=8, ch_pitch=12, hr_x=-28, hr_f=10, hr_z=82, hl_x=24, hl_f=20, hl_z=88, aim_w=0.4, fr_heel=0, gaze_df=300, gaze_z=150)
    T.add(0.98, IDLE)


# times: te (arm out) sets the thrust's extension peak; the hit window (viper_data.SEQ[..]["hit"]) opens 0.05 s before it (checked in main)
SPIRAL = {"A1": ({"l0": 0.04, "l1": 0.27, "tc": 0.22, "te": 0.35, "th": 0.74, "r0": 0.76, "r1": 1.04, "ti": 1.10}, 122, False),
          "A2": ({"g0": 0.02, "g1": 0.18, "l0": 0.16, "l1": 0.33, "tc": 0.26, "te": 0.38, "th": 0.78, "r0": 0.80, "r1": 1.06, "ti": 1.12}, 142, True),
          "A3": ({"g0": 0.02, "g1": 0.14, "l0": 0.12, "l1": 0.27, "tc": 0.20, "te": 0.31, "th": 0.72, "r0": 0.72, "r1": 0.98, "ti": 1.04}, 124, True)}
SNAKE = {"B": ({"g0": 0.02, "g1": 0.22, "tx": 0.40, "x0": 0.40, "x1": 0.53, "te": 0.52, "d0": 0.80, "d1": 0.95, "p0": 0.92, "p1": 1.30, "ti": 1.38}, 96),
         "Heavy": ({"g0": 0.05, "g1": 0.32, "tx": 0.56, "x0": 0.56, "x1": 0.69, "te": 0.68, "d0": 0.98, "d1": 1.12, "p0": 1.08, "p1": 1.48, "ti": 1.56}, 104)}


def tracks(sid, cache):
    """The keyed pose tracks of a sequence (world space). A combo step starts from the pose the step before has when its combo window opens."""
    if sid in cache: return cache[sid]
    sf = VD.SEQ[sid]["start_from"]
    if sf:
        prev = tracks(sf[0], cache); start = shifted(prev.pose(sf[1]), -VD.travel(sf[0], sf[1]))
    else:
        start = CROUCH if sid == "Crouch" else IDLE
    T = VR.Tracks(start)
    if sid in SPIRAL: spiral(T, sid, SPIRAL[sid][0], SPIRAL[sid][1], SPIRAL[sid][2])
    elif sid in SNAKE: snake(T, sid, SNAKE[sid][0], SNAKE[sid][1])
    if sid in SPIRAL or sid in SNAKE:                 # the left elbow keeps its natural pole the whole way (the stance has the same one)
        T.k["pl_auto"] = {t: 1.0 for t in T.k["pl_auto"]}
    if sid == "Crouch": crouch(T, sid)
    elif sid == "Low": low(T, sid)
    T.add(VD.SEQ[sid]["length"], T.pose(VD.SEQ[sid]["length"]))
    cache[sid] = T; return T


def prepare(rig):
    """The rig's reference of a natural left arm: the stance (viper_rig.Rig.natural_ref)."""
    rig.natural_ref(IDLE)


def pose_at(sid, t, cache):
    """Anim-space pose at t: world pose minus the actor's travel."""
    return shifted(tracks(sid, cache).pose(t), -VD.travel(sid, t))


# ------------------------------------------------------------------------------------------------------------------------------- build
def build(rig, sid, cache):
    n = VD.frames(sid); act = bpy.data.actions.new(VD.asset(sid)); rig.arm.animation_data_create(); rig.arm.animation_data.action = act
    stats = {"hand_miss_cm": 0.0, "foot_miss_cm": 0.0, "prop_turn_deg": 0.0}
    for f in range(n):
        rig.key(pose_at(sid, f / VD.FPS, cache), f)
        if os.environ.get("VIPER_DEBUG"): print("VIPERDBG %s f=%d miss %s prop %.0f" % (sid, f, {k: round(v, 1) for k, v in rig.miss.items()}, rig.prop_turn))
        stats["hand_miss_cm"] = max(stats["hand_miss_cm"], rig.miss["hand_l"])
        stats["foot_miss_cm"] = max(stats["foot_miss_cm"], rig.miss["foot_l"], rig.miss["foot_r"]); stats["prop_turn_deg"] = max(stats["prop_turn_deg"], rig.prop_turn)
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, n - 1; sc.render.fps, sc.render.fps_base = VD.FPS, 1.0
    return act, n, {k: round(v, 2) for k, v in stats.items()}


def use_action(arm, act, n):
    arm.animation_data.action = act
    if getattr(act, "slots", None) and len(act.slots): arm.animation_data.action_slot = act.slots[0]
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, n - 1


# ------------------------------------------------------------------------------------------------------------------------------- measuring
SAI_PARTS = {"butt": [(0, 0, z) for z in range(-3, 10)], "blade": [(0, 0, z) for z in range(27, 96, 3)],
             "prongs": [(x, 0, z) for x in (SS.PRONG_OUT, -SS.PRONG_OUT) for z in (28, 31, 34, 37, 41)]}
MACHETE_LOC, MACHETE_PITCH = (4.482, 0.0, 16.607), -12.0
MACHETE_PTS = {"machete": [(0, 0, -24.5), (0, 0, -16), (0, 0, -8), (0, 0, 0), (-2, 0, 8), (-2, 0, 16), (-2, 0, 24), (-2, 0, 32)]}


def body_keep(body):
    """Body vertices that count for clearance: all but the right hand, its fingers and forearm (they hold the weapon)."""
    names = {g.index: g.name for g in body.vertex_groups}; keep = []
    for v in body.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None); n = names[best.group] if best else ""
        if n.endswith("_r") and n.split("_")[0] in ("hand", "thumb", "index", "middle", "ring", "pinky", "lowerarm"): continue
        keep.append(v.index)
    return keep


def clearance(arm, body, keep, n, parts, loc, pitch):
    """Per frame the closest any weapon point gets to the body, in cm: [(frame, part, distance)]."""
    from mathutils.kdtree import KDTree
    sc = bpy.context.scene; out = []; pb = arm.pose.bones["Prop_R_Melee"]
    local = {p: [VR.sai_point_local(q, loc, pitch) for q in pts] for p, pts in parts.items()}
    for f in range(n):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ob = body.evaluated_get(dg); me = ob.to_mesh(); mw = ob.matrix_world
        kd = KDTree(len(keep))
        for i, k in enumerate(keep): kd.insert(mw @ me.vertices[k].co, i)
        kd.balance(); B = arm.matrix_world @ pb.matrix; best = (1e9, "")
        for part, pts in local.items():
            for q in pts:
                _, _, d = kd.find(B @ q)
                if d < best[0]: best = (d, part)
        ob.to_mesh_clear(); out.append((f, best[1], round(best[0] * 100, 2)))
    return out


def tip_path(arm, n, sid=None, point=(0, 0, 95), loc=GRIP_LOC, pitch=SS.GRIP_PITCH):
    """The sai tip per frame in anim space (cm) and in the world (with the actor's travel)."""
    sc = bpy.context.scene; out = []; q = VR.sai_point_local(point, loc, pitch)
    for f in range(n):
        sc.frame_set(f); p = arm.pose.bones["Prop_R_Melee"].matrix @ q; d = VD.travel(sid, f / VD.FPS) if sid else 0.0
        out.append((p.copy(), p + V(0, d, 0)))
    return out


def arm_clip(arm, body, frames):
    """Arm vertices inside the torso or head of the evaluated mesh (depth over 0.7 cm, near the shoulder excluded: skin there always overlaps),
    as RedDunes' swim check counts them: inside = an odd number of surface hits along at least two of three axes."""
    from mathutils.bvhtree import BVHTree
    vg = {g.index: g.name for g in body.vertex_groups}; dom = []
    for v in body.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None); dom.append(vg[best.group] if best else "")
    TORSO = ("pelvis", "spine_", "Breast_", "Morph_Waist", "neck_", "head", "Hip_", "Eye_", "Mouth", "Bag")
    ARM = ("lowerarm_", "hand_", "index_", "middle_", "ring_", "pinky_", "thumb_", "upperarm_")
    tor = set(i for i, d in enumerate(dom) if d.startswith(TORSO)); arm_v = {"l": [], "r": []}
    for i, d in enumerate(dom):
        if d[-2:] in ("_l", "_r") and d.startswith(ARM): arm_v[d[-1]].append(i)
    sc = bpy.context.scene; worst = (0, -1, 0.0); total = 0
    for f in frames:
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ob = body.evaluated_get(dg); me = ob.to_mesh(); mw = ob.matrix_world
        co = [mw @ v.co * 100.0 for v in me.vertices]
        bvh = BVHTree.FromPolygons(co, [p.vertices[:] for p in me.polygons if all(i in tor for i in p.vertices)], all_triangles=False)
        cnt = 0; dmax = 0.0
        for s in "lr":
            sh = arm.matrix_world @ arm.pose.bones["upperarm_" + s].head * 100.0
            for i in arm_v[s][::3]:
                p = co[i]
                if (p - sh).length < 13.0: continue
                loc, _, _, d = bvh.find_nearest(p)
                if loc is None or not 0.7 < d < 12.0: continue
                odd = 0
                for ray in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))):
                    o, hits = p.copy(), 0
                    while hits < 40:
                        l2, _, _, _ = bvh.ray_cast(o, ray)
                        if l2 is None: break
                        hits += 1; o = l2 + ray * 0.01
                    odd += hits % 2
                if odd >= 2: cnt += 1; dmax = max(dmax, d)
        ob.to_mesh_clear(); total += cnt
        if cnt > worst[0]: worst = (cnt, f, round(dmax, 1))
    return {"verts_inside_total": total, "worst_count": worst[0], "worst_frame": worst[1], "worst_depth_cm": worst[2]}


def left_arm(arm, n):
    """The counterweight arm per frame: roll of upperarm_l against its rest (swing-twist about the bone, what drives upperarm_twist_01_l),
    the twist bone's step from frame to frame, and the elbow angle and its step. The game's left arm in the axe clips: roll -54..20 degrees,
    twist bone at most 17 degrees and elbow at most 8-30 degrees per frame (measured 2026-11-17)."""
    B = arm.data.bones

    def basis(b, par):
        pb = arm.pose.bones; loc = (pb[par].matrix.inverted() @ pb[b].matrix).to_quaternion()
        return (B[par].matrix_local.inverted() @ B[b].matrix_local).to_quaternion().inverted() @ loc

    def twist(q, axis):
        p = Vector(q[1:]); a = 2 * math.atan2((axis * p.dot(axis)).dot(axis), q.w); return math.degrees(math.atan2(math.sin(a), math.cos(a)))
    au = (B["upperarm_l"].matrix_local.to_3x3().inverted() @ (B["lowerarm_l"].head_local - B["upperarm_l"].head_local)).normalized()
    at = (B["upperarm_twist_01_l"].matrix_local.to_3x3().inverted() @ B["upperarm_l"].matrix_local.to_3x3() @ au).normalized()
    roll, tb, flex = [], [], []
    for f in range(n):
        bpy.context.scene.frame_set(f); pb = arm.pose.bones
        roll.append(twist(basis("upperarm_l", "clavicle_l"), au)); tb.append(twist(basis("upperarm_twist_01_l", "upperarm_l"), at))
        S, E, H = pb["upperarm_l"].head, pb["lowerarm_l"].head, pb["hand_l"].head; flex.append(math.degrees((E - S).angle(H - E)))
    step = lambda v: max(abs(b - a) for a, b in zip(v, v[1:]))
    return {"upperarm_roll_deg": [round(min(roll), 1), round(max(roll), 1)], "twist_bone_step_deg": round(step(tb), 1),
            "elbow_deg": [round(min(flex), 1), round(max(flex), 1)], "elbow_step_deg": round(step(flex), 1)}


JOINTS = ("pelvis", "spine_03", "head", "hand_r", "hand_l", "lowerarm_r", "lowerarm_l", "foot_l", "foot_r", "calf_l", "calf_r", "Prop_R_Melee")


def joints(arm, f):
    bpy.context.scene.frame_set(f); return {b: arm.pose.bones[b].head.copy() for b in JOINTS}


def gap(a, b):
    """Largest joint distance (cm) and the joint it is at."""
    k = max(JOINTS, key=lambda j: (a[j] - b[j]).length); return [round((a[k] - b[k]).length, 2), k]


# ------------------------------------------------------------------------------------------------------------------------------- rendering
def fixed_fbx_time():
    """The FBX exporter stamps the file with the current time and salts its ids: both pinned, so the same keys give the same bytes (BPGen's fbx_sha1)."""
    import io_scene_fbx.export_fbx_bin as efb

    class _DT(datetime.datetime):
        @classmethod
        def now(cls, tz=None): return cls(2026, 11, 7, 0, 0, 0)

    class _Mod: datetime = _DT
    efb.datetime = _Mod
    # the exporter derives its object ids from Python's hash(), which is salted per process: a stable hash of the same keys instead
    import hashlib
    import io_scene_fbx.fbx_utils as fu
    if not getattr(fu, "_viper_stable", False):
        orig = fu._key_to_uuid

        def stable(uuids, key):
            k = key if isinstance(key, int) and 0 <= key < 2 ** 63 else int.from_bytes(hashlib.sha1(repr(key).encode()).digest()[:7], "little")
            return orig(uuids, k)
        fu._key_to_uuid = stable; fu._viper_stable = True


def load_mesh(path, umodel=False):
    before = set(bpy.data.objects)
    if path.endswith(".fbx"): bpy.ops.import_scene.fbx(filepath=path)
    else: bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]; ob = next(o for o in new if o.type == "MESH")
    mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
    for o in new:
        if o is not ob: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if umodel:
        for v in ob.data.vertices: v.co.y = -v.co.y
    return ob


def weapon_matrix(arm, loc, pitch, shift=0.0):
    """Mesh in metres (component axes) -> world, on the bone Prop_R_Melee as the game attaches it (component location and pitch, UE's Y negated)."""
    S = Matrix.Diagonal((1, -1, 1, 1)); P = math.radians(pitch)
    C = S @ Matrix.Translation(Vector(loc)) @ Matrix.Rotation(-P, 4, "Y") @ Matrix.Diagonal((100, 100, 100, 1))
    W = arm.matrix_world @ arm.pose.bones["Prop_R_Melee"].matrix @ C
    return Matrix.Translation(Vector((0, -shift * 0.01, 0))) @ W


def mat(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); return m


class Stage:
    VIEWS = ("side", "front", "top", "persp")

    def __init__(self, arm, body):
        sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
        sc.display.shading.show_cavity = True
        sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.16, 0.16, 0.18); self.arm = arm; self.body = body
        body.data.materials.clear(); body.data.materials.append(mat("clay", (0.78, 0.62, 0.52)))
        self.sai = load_mesh(os.path.join(BUILD, "sai.fbx")); self.sai.data.materials.clear(); self.sai.data.materials.append(mat("steel", (0.25, 0.3, 0.42)))
        mpath = os.path.join(BUILD, "ref", "Project", "Models", "Weapon", "Meelee", "SM_Machete.gltf")
        self.machete = load_mesh(mpath, umodel=True) if os.path.exists(mpath) else None
        if self.machete: self.machete.data.materials.clear(); self.machete.data.materials.append(mat("machete", (0.3, 0.3, 0.3)))
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0)); self.ground = bpy.context.object; self.ground.scale = (4, 12, 1)
        self.ground.data.materials.append(mat("ground", (0.32, 0.32, 0.34)))
        self.marks = []
        for i in range(-2, 9):            # a line every 50 cm along the floor, to read the travel
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -i * 0.5, 0.002)); m = bpy.context.object; m.scale = (1.6, 0.012, 0.004)
            m.data.materials.append(mat("mark", (0.55, 0.55, 0.6))); self.marks.append(m)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; self.cam = cam
        self.paths = []

    def path(self, pts, color, name, radius=0.006):
        cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = radius; sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts): sp.points[i].co = (p.x * 0.01, p.y * 0.01, p.z * 0.01, 1)
        ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob); cu.materials.append(mat(name, color)); self.paths.append(ob)
        return ob

    def clear_paths(self):
        for o in self.paths: bpy.data.objects.remove(o, do_unlink=True)
        self.paths = []

    def shot(self, view, centre, width, out, res):
        sc = bpy.context.scene; cam = self.cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = width
        sc.render.resolution_x, sc.render.resolution_y = res
        if view == "side": cam.location = centre + Vector((-6, 0, 0)); cam.rotation_euler = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_euler()
        elif view == "front": cam.location = centre + Vector((0, -8, 0)); cam.rotation_euler = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_euler()
        elif view == "top": cam.location = centre + Vector((0, 0, 6)); cam.rotation_euler = (0, 0, math.pi)
        else:                              # from her right front, a little above: the game camera's side
            d = Vector((-0.75, -0.6, 0.3)).normalized(); cam.location = centre + d * 7; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        self.ground.hide_render = view in ("side", "front")
        for m in self.marks: m.hide_render = view == "front"
        sc.render.filepath = out; bpy.ops.render.render(write_still=True)

    def place(self, weapon, f, shift, loc, pitch):
        bpy.context.scene.frame_set(f)
        self.arm.parent.location = (0, -shift * 0.01, 0); bpy.context.view_layer.update()
        weapon.matrix_world = weapon_matrix(self.arm, loc, pitch)


def compose(rows, title, out, labels=None):
    """rows: [(row label, [(tile path, caption), ...])] -> one PNG."""
    from PIL import Image, ImageDraw
    tiles = [[(Image.open(p), c) for p, c in r] for _, r in rows]
    tw = max(t.size[0] for r in tiles for t, _ in r); th = [max(t.size[1] for t, _ in r) for r in tiles]
    W = 70 + tw * max(len(r) for r in tiles); H = 30 + sum(h + 18 for h in th)
    img = Image.new("RGB", (W, H), (26, 26, 30)); dr = ImageDraw.Draw(img); dr.text((8, 8), title, fill=(235, 235, 235)); y = 30
    for (label, _), r, h in zip(rows, tiles, th):
        dr.text((4, y + 4), label, fill=(235, 220, 120))
        for c, (t, cap) in enumerate(r):
            img.paste(t, (70 + c * tw, y + 16)); dr.text((70 + c * tw + 4, y + 2), cap, fill=(200, 200, 200) if "HIT" not in cap else (255, 120, 110))
        y += h + 18
    img.save(out); return out


def pick_frames(sid, n, count=10):
    tm = VD.times(sid); fr = sorted(set(int(round(i * (n - 1) / (count - 1))) for i in range(count)))
    for t in (tm["hit"][0], tm["hit"][0] + 0.05):
        h = int(round(t * VD.FPS)); near = min(fr, key=lambda x: abs(x - h)); fr[fr.index(near)] = h
    return sorted(set(fr))


def sheet(stage, sid, n, tips, tmp, out):
    tm = VD.times(sid); D = VD.travel(sid); frames = pick_frames(sid, n); hit = [int(round(t * VD.FPS)) for t in tm["hit"]]
    pts = [w for _, w in tips]; stage.path(pts, (1.0, 0.85, 0.2), "tip"); stage.path(pts[hit[0]:hit[1] + 1], (1.0, 0.25, 0.2), "hit", 0.009)
    cy = -0.005 * D; width = max(2.6, 1.9 + D * 0.01); rows = []
    for v in Stage.VIEWS:
        r = []
        for f in frames:
            stage.place(stage.sai, f, VD.travel(sid, f / VD.FPS), GRIP_LOC, SS.GRIP_PITCH)
            p = os.path.join(tmp, "%s_%s_%d.png" % (sid, v, f))
            centre = Vector((0, cy, 0.9)) if v in ("side", "top") else Vector((0, -VD.travel(sid, f / VD.FPS) * 0.01, 0.9))
            stage.shot(v, centre, width if v in ("side", "top") else (2.2 if v == "front" else 2.6), p, (300, 260) if v != "front" else (220, 260))
            cap = "t=%.2f%s" % (f / VD.FPS, " HIT" if hit[0] <= f <= hit[1] else "")
            r.append((p, cap))
        rows.append((v, r))
    stage.arm.parent.location = (0, 0, 0); stage.clear_paths()
    title = "%s  %s  %.2f s  hit %.2f-%.2f  combo %s  travel %.0f cm  yellow: sai tip path (world), red: hit window  floor marks every 50 cm" % (
        VD.asset(sid), VD.SEQ[sid]["title"], VD.SEQ[sid]["length"], tm["hit"][0], tm["hit"][1], tm.get("combo", "-"), D)
    return compose(rows, title, out)


def closeups(stage, sid, n, tmp, out, frames=None):
    """Bigger views of the moments that matter: wound up, arm out, the hold, half way back; centred on the pelvis."""
    tm = VD.times(sid); h0 = tm["hit"][0]
    ts = [max(0.0, h0 - 0.13), h0, h0 + 0.12, min(VD.SEQ[sid]["length"], h0 + 0.55)]
    frames = frames or sorted(set(min(n - 1, int(round(t * VD.FPS))) for t in ts)); rows = []
    for v in ("persp", "side", "front", "top"):
        r = []
        for f in frames:
            d = VD.travel(sid, f / VD.FPS); stage.place(stage.sai, f, d, GRIP_LOC, SS.GRIP_PITCH)
            pel = stage.arm.matrix_world @ stage.arm.pose.bones["pelvis"].head
            p = os.path.join(tmp, "close_%s_%s_%d.png" % (sid, v, f)); stage.shot(v, Vector((pel.x, pel.y, 0.85)), 1.9, p, (440, 440))
            r.append((p, "t=%.2f" % (f / VD.FPS)))
        rows.append((v, r))
    stage.arm.parent.location = (0, 0, 0)
    return compose(rows, "%s close: wound up, hit window opens, hold, on the way back" % VD.asset(sid), out)


def axe_curve_travel(name):
    """The axe sequence's own forward travel (Root Move Forward Speed read from the game file in build/game_ref), for the comparison only."""
    try:
        sys.path.insert(0, os.path.join(ALTUI, "scripts")); import animcurves
        c = animcurves.read(os.path.join(REPO, "build", "game_ref", "TheKillingAntidote", "Content", "Project", "Character", "Jodi", "Animations", name + ".uasset"))
        k = c["curves"].get("Root Move Forward Speed", {}).get("keys")
        if not k: return lambda t: 0.0
        keys = [(a[0], a[1]) for a in k]

        def trav(t):
            d = 0.0
            for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
                if t <= t0: break
                u = min(t, t1); vu = v0 + (v1 - v0) * (u - t0) / (t1 - t0); d += 0.5 * (v0 + vu) * (u - t0)
            return d
        return trav
    except Exception as e:
        print("VIPER axe travel unavailable:", e); return lambda t: 0.0


PAIRS = (("A1", "Female_Attack_Axe_A"), ("A2", "Female_Attack_Axe_B"), ("A3", "Female_Attack_Axe_C"), ("B", "Female_Attack_Axe_D"),
         ("Heavy", "Female_Attack_Axe_Sprint"), ("Crouch", "Female_Crouch_Attack_Axe"), ("Low", "Female_Attack_Axe"))


def compare_sheet(stage, acts, tmp, out, phases=8):
    """Side by side, from her right: each own sequence (sai) above the axe clip it replaces (machete), at the same share of their length."""
    rows = []; arm = stage.arm
    for sid, axe in PAIRS:
        if sid not in acts: continue
        act, n, _ = acts[sid]; use_action(arm, act, n); r = []; D = VD.travel(sid)
        for i in range(phases):
            f = int(round(i * (n - 1) / (phases - 1))); stage.place(stage.sai, f, VD.travel(sid, f / VD.FPS), GRIP_LOC, SS.GRIP_PITCH)
            p = os.path.join(tmp, "cmp_%s_%d.png" % (sid, f)); stage.shot("side", Vector((0, -0.005 * D, 0.9)), 3.2, p, (260, 220)); r.append((p, "t=%.2f" % (f / VD.FPS)))
        rows.append((sid, r))
        psa = os.path.join(REF, axe + ".psa")
        if not os.path.exists(psa) or stage.machete is None: continue
        frames, _ = animlib.apply_psa(arm, psa, psa[:-4] + ".config", action_name="ref_" + axe); trav = axe_curve_travel(axe)
        stage.sai.hide_render = True; stage.machete.hide_render = False; r = []; Dax = trav((frames - 1) / VD.FPS)
        for i in range(phases):
            f = int(round(i * (frames - 1) / (phases - 1))); stage.place(stage.machete, f, trav(f / VD.FPS), MACHETE_LOC, MACHETE_PITCH)
            p = os.path.join(tmp, "cmp_%s_%d.png" % (axe, f)); stage.shot("side", Vector((0, -0.005 * Dax, 0.9)), 3.2, p, (260, 220)); r.append((p, "t=%.2f" % (f / VD.FPS)))
        rows.append(("axe", r)); stage.sai.hide_render = False; stage.machete.hide_render = True
    arm.parent.location = (0, 0, 0)
    title = "own sequences (sai) above the game's axe clips they replace (machete), from her right, forward = right, floor marks every 50 cm: " + \
            ", ".join("%s<->%s" % p for p in PAIRS)
    return compose(rows, title, out)


def combo_strip(stage, rig, cache, tmp, out):
    """The four combo steps as the game plays them when every combo window is taken at once: one row from her right and one 3/4 view."""
    seq = []; base = 0.0
    for i, sid in enumerate(VD.COMBO):
        end = VD.SEQ[VD.COMBO[i + 1]]["start_from"][1] if i + 1 < len(VD.COMBO) else VD.SEQ[sid]["length"]
        t = 0.0
        while t <= end + 1e-6:
            seq.append((sid, t, base + VD.travel(sid, t))); t += 1.0 / VD.FPS
        base += VD.travel(sid, end)
    act = bpy.data.actions.new("combo_preview"); rig.arm.animation_data.action = act
    for f, (sid, t, _) in enumerate(seq): rig.key(pose_at(sid, t, cache), f)
    use_action(rig.arm, act, len(seq)); tips = []
    for f, (sid, t, d) in enumerate(seq):
        bpy.context.scene.frame_set(f); p = rig.arm.pose.bones["Prop_R_Melee"].matrix @ VR.sai_point_local((0, 0, 95), GRIP_LOC, SS.GRIP_PITCH); tips.append(p + V(0, d, 0))
    stage.path(tips, (1.0, 0.85, 0.2), "tip")
    frames = list(range(0, len(seq), 3)); tiles = []
    for f in frames:                                  # the camera follows her, from her right; rows of twelve
        sid, t, d = seq[f]; stage.place(stage.sai, f, d, GRIP_LOC, SS.GRIP_PITCH); p = os.path.join(tmp, "combo_%d.png" % f)
        stage.shot("side", Vector((0, -0.01 * d - 0.3, 0.9)), 2.8, p, (230, 250)); tiles.append((p, "%s %.2f" % (sid, t)))
    rows = [("side", tiles[i:i + 12]) for i in range(0, len(tiles), 12)]
    stage.arm.parent.location = (0, 0, 0); stage.clear_paths()
    return compose(rows, "combo A1 > A2 > A3 > B, each window taken at its start, %.1f m travel; yellow: sai tip" % (base * 0.01), out), act


def plot(meas, out):
    """Clearance sai-body per frame for every sequence, against the machete's minimum in the axe clips."""
    from PIL import Image, ImageDraw
    W, H, pad = 1100, 520, 50; img = Image.new("RGB", (W, H), (26, 26, 30)); dr = ImageDraw.Draw(img)
    cols = [(255, 200, 60), (120, 200, 255), (160, 255, 140), (255, 120, 200), (255, 140, 90), (200, 160, 255), (180, 220, 220)]
    ymax = 30.0; X = lambda t: pad + t / 1.8 * (W - 2 * pad); Y = lambda d: H - pad - min(d, ymax) / ymax * (H - 2 * pad)
    for d in range(0, 31, 5): dr.line([(pad, Y(d)), (W - pad, Y(d))], fill=(60, 60, 66)); dr.text((8, Y(d) - 6), "%d cm" % d, fill=(200, 200, 200))
    m = meas.get("_machete_min_cm")
    if m is not None: dr.line([(pad, Y(m)), (W - pad, Y(m))], fill=(255, 80, 80), width=2); dr.text((W - 330, Y(m) - 16), "machete in the axe combo: %.1f cm" % m, fill=(255, 120, 120))
    for i, sid in enumerate(VD.ORDER):
        if sid not in meas: continue
        c = meas[sid]["clearance_curve"]; pts = [(X(f / VD.FPS), Y(d)) for f, d in c]; dr.line(pts, fill=cols[i], width=2)
        dr.text((pad + 10 + i * 140, 10), "%s min %.1f" % (sid, meas[sid]["clearance_min_cm"]), fill=cols[i])
    dr.text((pad, H - 30), "time (s) 0 .. 1.8   closest sai point (butt, blade, prongs) to the body without the right hand and forearm", fill=(200, 200, 200))
    img.save(out); return out


def verify_fbx(path, name, reference):
    """Round trip: the exported FBX in a separate armature must put the joints where this session has them, with an unkeyed root object."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=path); new = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new if o.type == "ARMATURE"); sc = bpy.context.scene; worst = 0.0; rng = src.animation_data.action.frame_range
    obj_curves = [c for c in src.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if not c.data_path.startswith("pose.bones")]
    moved = max((abs(c.evaluate(f) - c.evaluate(0)) for c in obj_curves for f in range(int(rng[1]) + 1)), default=0.0)
    for f, row in reference:
        sc.frame_set(f + int(rng[0])); bpy.context.view_layer.update()
        for b, p in row.items():
            q = src.matrix_world @ src.pose.bones[b].head * 100.0 if src.matrix_world.to_scale().x < 0.5 else src.matrix_world @ src.pose.bones[b].head
            worst = max(worst, (q - p).length)
    frames = int(rng[1] - rng[0]) + 1
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    return round(worst, 3), round(moved, 6), frames


# ------------------------------------------------------------------------------------------------------------------------------- main
def arg(args, k, default=None):
    return args[args.index(k) + 1] if k in args else default


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = arg(args, "--out", os.path.join(BUILD, "anims")); review = None if "--no-review" in args else arg(args, "--review", os.path.join(BUILD, "review", "anim"))
    only = arg(args, "--only", ",".join(VD.ORDER)).split(","); data = arg(args, "--data", VD.DEFAULT_OUT)
    os.makedirs(out, exist_ok=True)
    arm, body = animlib.load_jodi(os.path.join(ALTUI, "build", "kit", "female.fbx"))
    rig = VR.Rig(arm, SS.GRIP_PITCH); prepare(rig); cache = {}; acts = {}; meas = {}; ref = {}; tipsd = {}
    keep = body_keep(body)
    # the start and end poses against the game's (if its clips were exported into build/killingedge/ref by scripts/grip_check.sh)
    game_idle = game_crouch = None
    if os.path.exists(os.path.join(REF, "Female_Attack_Axe_A.psa")):
        n0, _ = animlib.apply_psa(arm, os.path.join(REF, "Female_Attack_Axe_A.psa"), os.path.join(REF, "Female_Attack_Axe_A.config"), action_name="ref_idle")
        game_idle = joints(arm, n0 - 1)
        if os.path.exists(os.path.join(REF, "Female_Crouch_Attack_Axe.psa")):
            animlib.apply_psa(arm, os.path.join(REF, "Female_Crouch_Attack_Axe.psa"), os.path.join(REF, "Female_Crouch_Attack_Axe.config"), action_name="ref_crouch")
            game_crouch = joints(arm, 0)
        mb = arm.pose.bones["Prop_R_Melee"].matrix_basis
        hold_gap = math.degrees(mb.to_quaternion().rotation_difference(VR.PROP_HOLD_ROT).angle)
        meas["_prop_hold_vs_game_deg"] = round(hold_gap, 2)
        if hold_gap > 1.0: raise RuntimeError("the game's Prop_R_Melee hold differs from PROP_HOLD_ROT by %.1f deg" % hold_gap)
    for sid in only:
        act, n, st = build(rig, sid, cache); acts[sid] = (act, n, st); use_action(arm, act, n)
        m = dict(st); m["frames"] = n; m["travel_cm"] = round(VD.travel(sid), 1)
        c = clearance(arm, body, keep, n, SAI_PARTS, GRIP_LOC, SS.GRIP_PITCH); worst = min(c, key=lambda x: x[2])
        if os.environ.get("VIPER_DEBUG"): print("VIPERCLR", sid, c)
        m["clearance_min_cm"] = worst[2]; m["clearance_min_frame"] = worst[0]; m["clearance_min_part"] = worst[1]; m["clearance_curve"] = [(f, d) for f, _, d in c]
        tips = tip_path(arm, n, sid); tipsd[sid] = tips; tm = VD.times(sid); h0, h1 = [int(round(t * VD.FPS)) for t in tm["hit"]]
        m["tip_in_hit_window"] = {"ahead_cm": [round(-tips[f][0].y, 1) for f in (h0, h1)], "height_cm": [round(tips[f][0].z, 1) for f in (h0, h1)]}
        # the thrust's extension peak: the frame where the tip is furthest ahead of her (anim space, the trace starts at her axis), which the hit
        # window must contain (Low stabs down: its peak is the lowest tip)
        ahead = [(-tips[f][0].y if sid != "Low" else -tips[f][0].z) for f in range(n)]; pk = max(range(n), key=lambda f: ahead[f])
        m["tip_peak"] = {"frame": pk, "time": round(pk / VD.FPS, 3), "in_hit_window": h0 <= pk <= h1, "ahead_curve_cm": [round(a, 1) for a in ahead]}
        if not h0 < pk <= h1: raise RuntimeError("%s: the tip is furthest out at frame %d, the hit window covers frames %d-%d (viper_data.SEQ hit)" % (sid, pk, h0, h1))
        m["arm_clip"] = arm_clip(arm, body, range(0, n, 2)); m["left_arm"] = left_arm(arm, n)
        first, last = joints(arm, 0), joints(arm, n - 1)
        start_ref = game_crouch if sid == "Crouch" else game_idle
        if start_ref:
            if not VD.SEQ[sid]["start_from"]: m["start_vs_game_cm"] = gap(first, start_ref)
            m["end_vs_game_cm"] = gap(last, start_ref)
        sf = VD.SEQ[sid]["start_from"]
        if sf:                                        # the pose the step before has when its combo window opens, solved, against our first frame
            a = rig.solve(pose_at(sf[0], sf[1], cache)); b = rig.solve(pose_at(sid, 0.0, cache))
            m["start_vs_previous_cm"] = round(max((a[k][0] - b[k][0]).length for k in a), 3)
        ref[sid] = []
        for f in (0, n // 3, n // 2, n - 1):
            bpy.context.scene.frame_set(f); ref[sid].append((f, {b: arm.pose.bones[b].head.copy() for b in ("pelvis", "hand_l", "hand_r", "foot_r", "head", "Prop_R_Melee")}))
        meas[sid] = m
        print("VIPERMEASURE %s %s" % (sid, json.dumps({k: v for k, v in m.items() if k != "clearance_curve"})))
    # export before anything of the review touches the scene: the same keys give the same bytes with or without it
    fixed_fbx_time(); sc = bpy.context.scene; par, mw = arm.parent, arm.matrix_world.copy()
    for sid in only:                                  # export_fbx takes the armature out of its 0.01 parent; put back afterwards
        act, n, _ = acts[sid]; use_action(arm, act, n); sc.frame_set(0)
        animlib.export_fbx(arm, os.path.join(out, VD.asset(sid) + ".fbx"))
    for sid in only:
        act, n, _ = acts[sid]; use_action(arm, act, n)
        worst, moved, frames = verify_fbx(os.path.join(out, VD.asset(sid) + ".fbx"), sid, ref[sid])
        meas[sid]["fbx_round_trip"] = {"worst_joint_gap_cm": worst, "root_moved": moved, "frames": frames}
        print("VIPERFBX %s frames=%d worst_joint_gap_cm=%.3f root_moved=%.6f" % (sid, frames, worst, moved))
        if worst > 0.5 or moved > 1e-3 or frames != n: raise RuntimeError("FBX round trip of %s: joints off by %.2f cm, root moved %.4f, %d frames" % (sid, worst, moved, frames))
    arm.parent = par; arm.matrix_world = mw; bpy.context.view_layer.update()
    if set(only) == set(VD.ORDER): print("VIPER DATA", VD.write(data))
    if review:
        tmp = os.path.join(review, "tiles"); os.makedirs(tmp, exist_ok=True); stage = Stage(arm, body)
        if stage.machete: stage.machete.hide_render = True
        if os.path.exists(os.path.join(REF, "Female_Attack_Axe_A.psa")):
            machete_min = {}
            for sid, axe in PAIRS:
                psa = os.path.join(REF, axe + ".psa")
                if not os.path.exists(psa): continue
                nn, _ = animlib.apply_psa(arm, psa, psa[:-4] + ".config", action_name="clr_" + axe)
                c = clearance(arm, body, keep, nn, MACHETE_PTS, MACHETE_LOC, MACHETE_PITCH); mm = min(c, key=lambda x: x[2])
                machete_min[axe] = {"min_cm": mm[2], "frame": mm[0]}
            combo_axes = [machete_min[a]["min_cm"] for a in ("Female_Attack_Axe_A", "Female_Attack_Axe_B", "Female_Attack_Axe_C", "Female_Attack_Axe_D") if a in machete_min]
            meas["_machete"] = machete_min; meas["_machete_min_cm"] = min(combo_axes) if combo_axes else None
        for sid in only:
            act, n, _ = acts[sid]; use_action(arm, act, n); m = meas[sid]
            m["sheet"] = sheet(stage, sid, n, tipsd[sid], tmp, os.path.join(review, "KE_Viper_%s.png" % sid))
            fr = [int(x) for x in os.environ["VIPER_FRAMES"].split(",")] if os.environ.get("VIPER_FRAMES") else None
            m["close"] = closeups(stage, sid, n, tmp, os.path.join(review, "KE_Viper_%s_close.png" % sid), fr)
        meas["_sheets"] = {"compare": compare_sheet(stage, acts, tmp, os.path.join(review, "compare_axe.png"))}
        if all(s in acts for s in VD.COMBO):
            p, _ = combo_strip(stage, rig, cache, tmp, os.path.join(review, "combo_strip.png")); meas["_sheets"]["combo"] = p
        meas["_sheets"]["clearance"] = plot(meas, os.path.join(review, "clearance.png"))
        json.dump(meas, open(os.path.join(review, "measures.json"), "w"), indent=1)
        print("VIPER REVIEW", review)
    print("VIPER OK", len(only))


if __name__ == "__main__":
    main()
