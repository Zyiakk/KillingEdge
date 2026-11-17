#!/bin/bash
# Builds KillingEdge.pak (/Game/Mod/KillingEdge) and installs it to the game's Mods/. Usage: scripts/build.sh [--no-deploy]; SAI_MODE=placeholder builds the plain box instead of the model.
# The textures in assets/sai are committed; they change only through tools/gen_textures.py, by hand.
# Deploy caveat: `cp` overwrites a file in place. If Mods/KillingEdge.pak is a hardlink to a kept copy (a mod library, a release folder), the deploy step writes
# through the link and changes that copy too. `rm` the game's file before building, or re-link by hand afterwards.
# Needs AltUI's stubs in the kit (assets/10_stubs.json, AltUI 3.0.0 or later): Weapon_Machete (with its own Get Player Montage), Item_Machete and its parent
# PickableActor_Base, Weapon_Base.Owner Character, Character_Player_Base.is Lower Attack Target, the notify classes, Weapon_Whip, CameraShake_MeleeAttack.
# Steps: internal design notes, "Stubs im Kit". Manifest order (gen_killingedge.py): sequences, montages, classes, tables.
set -eo pipefail; source "$(dirname "$0")/../config.sh"; MOD=KillingEdge; H="$BUILD/killingedge"; mkdir -p "$H"
STUB_ITEM="$KIT/Content/Project/Actors/Items/Item_Machete.uasset"
[ -f "$KIT/Content/Project/Actors/Weapons/Weapon_Machete.uasset" ] && [ -f "$STUB_ITEM" ] || { echo "kit lacks the machete stubs: apply AltUI's assets/10_stubs.json (internal design notes)"; exit 1; }
grep -aq PickableActor_Base "$STUB_ITEM" || { echo "stale stub $STUB_ITEM (BPGen does not change an existing parent): delete it once and apply AltUI's assets/10_stubs.json again"; exit 1; }
for f in Actors/Weapons/Weapon_Machete:"Get Player Montage" Actors/Weapons/Weapon_Base:"Owner Character" Classes/Character_Player_Base:"is Lower Attack Target" \
         Classes/Notify/MeleeAttack_NotifyState:DamageScale Classes/Notify/ComboAttack_NotifyState:Index Classes/Notify/Shake_Notify:"Shake Class" \
         Classes/Notify/Voice_Notify:"Voice Name" Sounds/Weapons/Weapon_Whip:Weapon_Whip Classes/Camera/CameraShake_MeleeAttack:CameraShake_MeleeAttack; do
  grep -aq "${f#*:}" "$KIT/Content/Project/${f%%:*}.uasset" 2>/dev/null || { echo "kit lacks ${f#*:} in Project/${f%%:*}: apply AltUI's assets/10_stubs.json (internal design notes)"; exit 1; }
done
# the sai's own attacks: seven sequences (FBX) and the data file with curves and notify times; gen_killingedge.py reads both
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/viper_anims.py" -- --no-review > "$H/viper.log" 2>&1 || { tail -5 "$H/viper.log"; echo "viper anims failed"; exit 1; }
grep -q "VIPER OK 7" "$H/viper.log" || { tail -5 "$H/viper.log"; echo "viper anims failed"; exit 1; }
git -C "$W" diff --quiet -- assets/anims/viper_anims.json || echo "note: assets/anims/viper_anims.json changed (commit it with the change that made it)"
python3 "$W/assets/gen/gen_killingedge.py"
printf '91_killingedge.json\n' > "$W/assets/killingedge_manifest.txt"
rm -rf "$KIT/Content/Mod/$MOD"
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/sai.py" -- "${SAI_MODE:-final}" "$H/sai.fbx" > "$H/blender.log" 2>&1 || { tail -5 "$H/blender.log"; echo "blender failed"; exit 1; }
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/import_mesh.py" > "$H/import.log" 2>&1 || { tail -5 "$H/import.log"; echo "mesh import failed"; exit 1; }
grep -q "EDTEST PASS" "$H/import.log" || { tail -5 "$H/import.log"; echo "mesh import failed"; exit 1; }
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$W/assets/killingedge_manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout > "$H/bpgen_raw.log" 2>&1 || true
grep -q "BPGEN manifest ok .*91_killingedge.json" "$H/bpgen_raw.log" || { grep -iE "error|BPGEN.*fail" "$H/bpgen_raw.log" | head; echo "bpgen failed"; exit 1; }
rm -rf "$COOKED_WIN/Mod/$MOD"
"$ALTUI_DEV/scripts/wincook.sh" -cookdir=Mod/$MOD | tee "$H/cook.log"
RSP="$H/pak.rsp"; : > "$RSP"
(cd "$COOKED_WIN" && find "Mod/$MOD" -type f) | while read -r f; do
  echo "\"$COOKED_WIN/$f\" \"../../../TheKillingAntidote/Content/$f\"" >> "$RSP"; done
rm -f "$BUILD/$MOD.pak"
"$UNREALPAK" "$BUILD/$MOD.pak" -create="$RSP" 2>&1 | grep -E "Added [0-9]+ files|Error|error" | tail -2
python3 "$TKAINFO_DEV/scripts/verify_modpak.py" "$BUILD/$MOD.pak" > "$H/verify.log" 2>&1 || true
grep -q "VERIFY OK" "$H/verify.log" || { echo "verify failed: $H/verify.log"; tail -5 "$H/verify.log"; exit 1; }
python3 "$W/scripts/verify_cooked.py" "$BUILD/$MOD.pak"
if [[ " $* " != *" --no-deploy "* ]]; then cp -v "$BUILD/$MOD.pak" "$GAME/Mods/"; fi
echo "KILLINGEDGE OK"
