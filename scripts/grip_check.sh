#!/bin/bash
# The sai on Jodi, for looking only (nothing of this goes into the pak): the game's machete and melee animations from pakchunk0 into the ignored build/, the sai and the machete
# placed on the bone Prop_R_Melee as the game does, sheets into build/killingedge/review/, finger and clearance numbers into build/killingedge/review/numbers.txt.
# Needs a built build/killingedge/sai.fbx and UE Viewer's umodel. Usage: scripts/grip_check.sh
set -eo pipefail; source "$(dirname "$0")/../config.sh"; H="$BUILD/killingedge"; G="$BUILD/game_ref"; O="$H/ref"; RV="$H/review"; mkdir -p "$RV" "$O"
UMODEL="${UMODEL:-$W/../../HarlyJacket/dev/build/harly/UEViewer/umodel}"
BODY="${TKA_BODY:-$W/../../HarlyJacket/dev/build/harly/female.fbx}"; LOOK="$TKAINFO_DEV/scripts/look.py"
ANIMS="Female_Axe_Equip Female_Attack_Axe Female_Attack_Axe_A Female_Attack_Axe_B Female_Attack_Axe_Sprint"
A="$O/Project/Character/Jodi/Animations"; MACHETE="$O/Project/Models/Weapon/Meelee/SM_Machete.gltf"
if [ ! -f "$A/Female_Attack_Axe_Sprint.psa" ] || [ ! -f "$MACHETE" ]; then
  python3 "$ALTUI_DEV/scripts/pak11_extract.py" "$GAME/Content/Paks/pakchunk0-WindowsNoEditor.pak" "$G" \
    "Character/Jodi/(Body/Female_Skeleton|Animations/($(echo $ANIMS | tr ' ' '|')))\\.|Models/Weapon/Meelee/SM_Machete\\." > /dev/null
  C="$G/TheKillingAntidote/Content"; cd "$C"
  for a in $ANIMS; do "$UMODEL" -game=ue4.27 -path="$C" -export -out="$O" "Project/Character/Jodi/Animations/$a.uasset" > /dev/null; done
  "$UMODEL" -game=ue4.27 -path="$C" -export -gltf -out="$O" Project/Models/Weapon/Meelee/SM_Machete.uasset > /dev/null; cd "$W"
fi
read -r GX GY GZ GP HZ <<< "$(python3 -c "
import sys; sys.path.insert(0, '$W/tools/blender'); import sai_shape as s
print(*s.grip_location(), s.GRIP_PITCH, s.HAND_Z)")"
place() {  # pose, name of the placed sai: writes $RV/<name>_sai.obj, _before.obj and _machete.obj, appends the numbers
  blender -b --factory-startup --python "$W/tools/blender/in_hand.py" -- "{\"body\":\"$BODY\",\"pose\":\"$1\",\"weapons\":[
    {\"mesh\":\"$H/sai.fbx\",\"loc\":[$GX,$GY,$GZ],\"pitch\":$GP,\"out\":\"$RV/$2_sai.obj\",\"grip\":[$(python3 -c "print($HZ-8)"),$(python3 -c "print($HZ+8)")]},
    {\"mesh\":\"$H/sai.fbx\",\"loc\":[0,0,0],\"pitch\":$GP,\"out\":\"$RV/$2_before.obj\"},
    {\"mesh\":\"$MACHETE\",\"axes\":\"umodel\",\"loc\":[4.482,0,16.607],\"pitch\":-12,\"out\":\"$RV/$2_machete.obj\",\"grip\":[-25,-9],\"axis_x\":-0.8}]}" 2>&1 | grep IN_HAND | sed "s|^|$2 |" >> "$RV/numbers.txt"
}
sheet() { python3 "$LOOK" "$@" --body "$BODY" > /dev/null; }
: > "$RV/numbers.txt"
HOLD="psa:$A/Female_Axe_Equip.psa@24"; place "$HOLD" hold
TEX=(--tex "$W/tools/blender/saimat.py")
# the model alone
python3 "$LOOK" "$H/sai.fbx" --no-body --fast --views front,left,fr,top --out "$RV/01_sai_clay_views.png" > /dev/null
python3 "$LOOK" "$H/sai.fbx" --no-body "${TEX[@]}" --views front,left,fr,top --samples 16 --out "$RV/02_sai_textured_views.png" > /dev/null
python3 "$LOOK" "$H/sai.fbx" --no-body "${TEX[@]}" --views front,left,fr --focus 0,0,0.27 --size 0.36 --samples 24 --out "$RV/03_sai_textured_close_fork.png" > /dev/null
python3 "$LOOK" "$H/sai.fbx" --no-body "${TEX[@]}" --views front,left,fr --focus 0,0,0.86 --size 0.3 --samples 24 --out "$RV/04_sai_textured_close_tip.png" > /dev/null
# on Jodi: the hold at the end of the machete's equip animation
sheet "$RV/hold_sai.obj" "${TEX[@]}" --pose "$HOLD" --views front,right,fr,back,left --size 1.9 --focus 0,0,0.95 --samples 16 --out "$RV/05_jodi_hold_full.png"
sheet "$RV/hold_sai.obj" "${TEX[@]}" --pose "$HOLD" --views front,right,fr,back --focus hand_r --size 0.32 --samples 24 --out "$RV/06_jodi_hold_close_hand.png"
# before and after: origin on the bone as Task 2 had it (row 1, compare) against the set grip (row 0); and against the machete in the same pose
sheet "$RV/hold_sai.obj" --compare "$RV/hold_before.obj" --fast --pose "$HOLD" --views right,fr,back --focus hand_r --size 0.7 --out "$RV/07_grip_after_top_before_bottom.png"
sheet "$RV/hold_sai.obj" --compare "$RV/hold_machete.obj" --fast --pose "$HOLD" --views right,fr,back --focus hand_r --size 0.5 --out "$RV/08_grip_sai_top_machete_bottom.png"
# in the swing
i=0
for f in Female_Attack_Axe@12 Female_Attack_Axe@20 Female_Attack_Axe_A@14 Female_Attack_Axe_B@20; do
  n="${f%@*}"; fr="${f#*@}"; i=$((i + 1)); place "psa:$A/$n.psa@$fr" "swing$i"
  sheet "$RV/swing${i}_sai.obj" --fast --pose "psa:$A/$n.psa@$fr" --views right,fr,front --size 2.2 --focus 0,0,1.0 --out "$RV/09_swing${i}_${n}_${fr}.png"
done
# clearance over the whole animations: points along the sai's axis and on its prongs, against the machete's. Distances to the centre line: the pommel is 2.1 thick, the blade 0.8, a prong 0.8-1.2
PTS="$(python3 -c "
import sys, json; sys.path.insert(0, '$W/tools/blender'); import sai_shape as s
print(json.dumps({'butt': [[0, 0, z] for z in range(-3, 10, 1)], 'blade': [[0, 0, z] for z in range(27, 96, 3)], 'prongs': [[x, 0, z] for x in (s.PRONG_OUT, -s.PRONG_OUT) for z in (28, 31, 34, 37, 41)]}))")"
part() { python3 -c "import json, sys; print(json.dumps(json.loads(sys.argv[1])[sys.argv[2]]))" "$PTS" "$1"; }
SWEEP=""; for a in $ANIMS; do SWEEP="$SWEEP,\"$A/$a.psa\""; done
blender -b --factory-startup --python "$W/tools/blender/in_hand.py" -- "{\"body\":\"$BODY\",\"sweep\":[${SWEEP:1}],\"weapons\":[
  {\"name\":\"sai butt\",\"loc\":[$GX,$GY,$GZ],\"pitch\":$GP,\"points\":$(part butt)},
  {\"name\":\"sai blade\",\"loc\":[$GX,$GY,$GZ],\"pitch\":$GP,\"points\":$(part blade)},
  {\"name\":\"sai prongs\",\"loc\":[$GX,$GY,$GZ],\"pitch\":$GP,\"points\":$(part prongs)},
  {\"name\":\"machete\",\"loc\":[4.482,0,16.607],\"pitch\":-12,\"points\":[[0,0,-24.5],[0,0,-16],[0,0,-8],[0,0,0],[-2,0,8],[-2,0,16],[-2,0,24],[-2,0,32]]}]}" 2>&1 | grep "IN_HAND sweep" >> "$RV/numbers.txt"
rm -f "$RV"/*.mtl
cat "$RV/numbers.txt"; echo "GRIP CHECK OK $RV"
