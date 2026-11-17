"""The sai's own attacks (stage 2): timing, curves and notify times of the seven sequences, as plain numbers without Blender. The
Blender script viper_anims.py builds the motion on these times (the feet follow the travel of `Root Move Forward Speed`), and both write
assets/anims/viper_anims.json from build() for Task 3 (animimport + montages). Values follow the axe's pattern (notes
2026-11-07-animationen-befunde.md, section 2): hit window, swing sound just before, grunt just after, camera shake at the hit, combo window
opening shortly after the hit. All times in seconds of the sequence, 30 frames per second.

  python3 viper_data.py json [<out.json>]     -> writes the data file (default: assets/anims/viper_anims.json)
"""
import json, os, sys

FPS = 30
SKELETON = "/Game/Project/Character/Jodi/Body/Female_Skeleton"
# the game's notify classes and assets as BPGen's DSL names them (AltUI assets/gen/bpdsl.py: N_MELEE, N_VOICE, E_PLAYSOUND, P_WHIP, N_SHAKE,
# N_COMBO, P_CAMSHAKE_MELEE); the test compares them with bpdsl when AltUI is next to this repo
N_MELEE = "/Game/Project/Classes/Notify/MeleeAttack_NotifyState"
N_COMBO = "/Game/Project/Classes/Notify/ComboAttack_NotifyState"
N_SHAKE = "/Game/Project/Classes/Notify/Shake_Notify"
N_VOICE = "/Game/Project/Classes/Notify/Voice_Notify"
E_PLAYSOUND = "/Script/Engine.AnimNotify_PlaySound"
P_WHIP = "/Game/Project/Sounds/Weapons/Weapon_Whip"
P_CAMSHAKE_MELEE = "/Game/Project/Classes/Camera/CameraShake_MeleeAttack"

COMBO = ("A1", "A2", "A3", "B")            # sections Default, Second, Third, Fourth of AM_KE_Viper_Combo
SECTIONS = ("Default", "Second", "Third", "Fourth")

# hit: the MeleeAttack_NotifyState window. It opens 0.05 s before the frame where the sai tip is furthest out (the thrust's extension
# peak, measured by viper_anims.py as tip_peak, which stops the run if the peak falls outside or on the first frame): the trace then sweeps
# the arm shooting out and the peak, not only the arm coming back (until 2026-11-07 the windows opened at the peak); combo: ComboAttack_NotifyState (start, end, index of the NEXT step), None in the last step and
# outside the combo; start_from: the sequence whose pose at the given time this one starts from (the game plays the next section as a new
# montage instance the moment the combo window sees the button, with the default 0.25 s blend); root: Root Move Forward Speed in cm/s,
# linear between keys (UE's default interpolation for these keys): its integral is how far the actor moves, and the Blender feet are planted
# against exactly that integral.
SEQ = {
    "A1": {"title": "spiral thrust 1, chest", "length": 1.2, "hit": (0.28, 0.42), "combo": (0.56, 0.84, 1), "start_from": None,
           "root": [(0, 0), (0.10, 40), (0.24, 170), (0.34, 190), (0.44, 50), (0.56, 0), (0.80, 0), (0.90, 55), (1.02, 40), (1.12, 0)]},
    "A2": {"title": "spiral thrust 2, throat", "length": 1.2, "hit": (0.32, 0.46), "combo": (0.59, 0.87, 2), "start_from": ("A1", 0.56),
           "root": [(0, 0), (0.08, 60), (0.20, 120), (0.30, 200), (0.38, 200), (0.48, 50), (0.60, 0), (0.82, 0), (0.92, 60), (1.04, 40), (1.14, 0)]},
    "A3": {"title": "spiral thrust 3, chest, short wind-up", "length": 1.1, "hit": (0.25, 0.39), "combo": (0.52, 0.80, 3), "start_from": ("A2", 0.59),
           "root": [(0, 0), (0.07, 60), (0.18, 150), (0.27, 210), (0.35, 160), (0.45, 30), (0.55, 0), (0.76, 0), (0.86, 60), (0.98, 40), (1.06, 0)]},
    "B": {"title": "snake bite, combo finisher", "length": 1.5, "hit": (0.45, 0.63), "combo": None, "start_from": ("A3", 0.52),
          "root": [(0, 0), (0.12, 40), (0.30, 10), (0.38, 0), (0.40, 0), (0.47, 420), (0.53, 380), (0.62, 100), (0.72, 0), (0.92, 0), (1.02, 170),
                   (1.18, 200), (1.30, 70), (1.40, 0)]},
    "Heavy": {"title": "heavy: long coil, far lunge", "length": 1.7, "hit": (0.62, 0.82), "combo": None, "start_from": None, "damage": 2.0,
              "voice": "GruntHeavy", "voice_time": 0.51,
              "root": [(0, 0), (0.15, 40), (0.35, 15), (0.50, 0), (0.56, 0), (0.63, 420), (0.70, 380), (0.80, 90), (0.90, 0), (1.08, 0), (1.18, 170),
                       (1.34, 200), (1.46, 70), (1.56, 0)]},
    "Crouch": {"title": "crouched short thrust", "length": 1.0, "hit": (0.32, 0.46), "combo": None, "start_from": None, "root": [(0, 0), (1.0, 0)]},
    "Low": {"title": "low target, downward thrust", "length": 1.1, "hit": (0.38, 0.54), "combo": None, "start_from": None, "root": [(0, 0), (1.1, 0)]},
}
ORDER = ("A1", "A2", "A3", "B", "Heavy", "Crouch", "Low")
REQUIRED_CURVES = ("No Montage", "Uninterruptible While Attack", "No Dodge", "StopAniWhileMoving", "Rotation Speed", "Aimming Style",
                   "MeleeAttackAimOffset", "Keep Away", "Root Move Forward Speed")


def asset(sid): return "KE_Viper_" + sid


def frames(sid): return int(round(SEQ[sid]["length"] * FPS)) + 1


def speed(sid, t):
    """Root Move Forward Speed at t (linear between keys, held outside)."""
    k = SEQ[sid]["root"]
    if t <= k[0][0]: return float(k[0][1])
    for (t0, v0), (t1, v1) in zip(k, k[1:]):
        if t <= t1: return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return float(k[-1][1])


def travel(sid, t=None):
    """How far the actor has moved forward (cm) at t: the exact integral of the piecewise linear speed."""
    k = SEQ[sid]["root"]; t = SEQ[sid]["length"] if t is None else t; d = 0.0
    for (t0, v0), (t1, v1) in zip(k, k[1:]):
        if t <= t0: break
        u = min(t, t1); vu = v0 + (v1 - v0) * (u - t0) / (t1 - t0); d += 0.5 * (v0 + vu) * (u - t0)
    if t > k[-1][0]: d += k[-1][1] * (t - k[-1][0])
    return d


def times(sid):
    """Notify times: swing sound just before the hit window opens (as the axe: -0.03), camera shake at the extension peak (window start + 0.05),
    the grunt right after it (peak + 0.07; the axe: window start + 0.1). Same places relative to the thrust as before the windows moved."""
    s = SEQ[sid]; h0, h1 = s["hit"]
    out = {"hit": [h0, h1], "whip": round(h0 - 0.03, 3), "shake": round(h0 + 0.05, 3), "voice": s.get("voice_time", round(h0 + 0.12, 3)),
           "voice_name": s.get("voice", "Grunt"), "damage_scale": s.get("damage", 1.0)}
    if s["combo"]: out["combo"] = [s["combo"][0], s["combo"][1]]; out["combo_index"] = s["combo"][2]
    return out


def _r(keys, interp=None):
    """Keys as [t, v] (BPGen's default: linear) or, with interp, [t, v, interp]."""
    return [[round(t, 3), round(float(v), 3)] + ([interp] if interp else []) for t, v in keys]


# On/off curves are steps in the game (per-key constant: the value holds until the next key). As a linear ramp StopAniWhileMoving passes the
# game's 0.1 threshold after about 0.1 s and walking would stop every attack before the hit window.
STEP_CURVES = ("No Montage", "Uninterruptible While Attack", "No Dodge", "StopAniWhileMoving")


def curves(sid):
    """The game's attack curves, shaped like the axe's (findings, section 2), placed on this sequence's hit and combo window."""
    s = SEQ[sid]; L = s["length"]; h0, h1 = s["hit"]; tm = times(sid)
    lock_end = (s["combo"][1] if s["combo"] else h1 + 0.35) + 0.1     # no other montage until the combo window has closed
    stop_moving = min(L - 0.05, (s["combo"][1] if s["combo"] else h1 + 0.4) + 0.25)   # after this, walking breaks the animation off
    face = min(h1 + 0.5, L - 0.2)                                      # the strained face fades out towards the end
    c = {
        "No Montage": [(0, 1), (lock_end, 0)],
        "Uninterruptible While Attack": [(0, 1), (h1 + 0.3, 0)],
        "No Dodge": [(0, 1), (h1 + 0.05, 0)],
        "StopAniWhileMoving": [(0, 0), (stop_moving, 1)],
        "Rotation Speed": [(0, 600), (h0 - 0.04, 600), (h0 + 0.06, 0)],                     # turns to the target up to the hit, then holds
        "Aimming Style": [(0, 2), (h0 - 0.04, 2), (h0 + 0.06, 1)],
        "MeleeAttackAimOffset": [(0, 0), (h0 - 0.13, 0), (h0 + 0.04, 1), (h1 + 0.2, 1), (h1 + 0.4, 0)],   # aim up/down blends in for the thrust
        "Keep Away": [(0, 0), (h0 - 0.08, 0), (h0, 140), (h1 + 0.25, 100), (h1 + 0.6, 0)],
        "Root Move Forward Speed": s["root"],
        "Face_Fright": [(0, 0.5), (face, 0.5), (face + 0.2, 0.2)],
        "Face_Sufferring01": [(0, 0.5), (face, 0.5), (face + 0.2, 0.1)],
    }
    out = {}
    for k, keys in c.items():                                          # a fade that would end past the sequence ends with it
        kk = []
        for t, v in keys:
            t = min(t, L)
            if kk and t <= kk[-1][0] + 1e-9: kk[-1] = (kk[-1][0], v)
            else: kk.append((t, v))
        out[k] = _r(kk, "constant" if k in STEP_CURVES else None)
    return out


def sequence_notifies(sid):
    """The notifies the sequence itself carries (as the game's axe sequences do), in the shape of bpdsl.notify()."""
    tm = times(sid)
    return [{"time": tm["whip"], "class": E_PLAYSOUND, "values": {"Sound": P_WHIP}},
            {"time": tm["hit"][0], "class": N_MELEE, "duration": round(tm["hit"][1] - tm["hit"][0], 3), "values": {"DamageScale": tm["damage_scale"]},
             "track": 1},
            {"time": tm["voice"], "class": N_VOICE, "values": {"Voice Name": tm["voice_name"]}, "track": 1}]


def montage_notifies(sid):
    """The notifies the montage carries for this sequence (camera shake, combo window), in sequence time: add the segment's start in the
    montage. Shape of bpdsl.notify()."""
    tm = times(sid); out = [{"time": tm["shake"], "class": N_SHAKE, "values": {"Shake Class": P_CAMSHAKE_MELEE}, "track": 1}]
    if "combo" in tm:
        out.append({"time": tm["combo"][0], "class": N_COMBO, "duration": round(tm["combo"][1] - tm["combo"][0], 3), "values": {"Index": tm["combo_index"]},
                    "track": 0})
    return out


def build():
    seqs = {}
    for sid in ORDER:
        s = SEQ[sid]
        seqs[sid] = {"asset": asset(sid), "fbx": asset(sid) + ".fbx", "title": s["title"], "length": s["length"], "frames": frames(sid),
                     "travel_cm": round(travel(sid), 2), "start_from": ({"sequence": s["start_from"][0], "time": s["start_from"][1]} if s["start_from"] else None),
                     "times": times(sid), "curves": curves(sid), "sequence_notifies": sequence_notifies(sid), "montage_notifies": montage_notifies(sid)}
    return {"generated_by": "tools/blender/viper_data.py (run by tools/blender/viper_anims.py)", "fps": FPS, "skeleton": SKELETON,
            "combo": {"sequences": list(COMBO), "sections": list(SECTIONS), "slot": "MeleeAttack"}, "sequences": seqs}


def text():
    return json.dumps(build(), indent=1, sort_keys=False) + "\n"


def write(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "w").write(text()); return path


DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "assets", "anims", "viper_anims.json")

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "json": print(write(sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUT))
    else: sys.exit(__doc__)
