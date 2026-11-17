# KillingEdge

<img src="versions/0.1.0/screenshots/00-jodi-with-the-sai.jpg" alt="Jodi holding the Viper Sai" align="right" width="240">

An extra melee weapon for *The Killing Antidote*: the **Viper Sai**, a long black sai with two curved prongs, and its own
fighting style - fast spiral thrusts and a snake bite instead of the axe's sweeps. It is a new weapon next to the game's,
it replaces none of them. It needs [AltUI](https://github.com/Zyiakk/AltUI) 3.0.0 or later, which adds the weapon to the
game's item and weapon tables.

The sai's model, textures, icon and all seven attack animations are made from scratch by script (Blender, Python);
no model, texture or animation is taken from the game or another mod.

## Install

Download the zip of a release (`versions/<version>/`) and copy:

| File | Copy to |
|---|---|
| AltUI 3.0.0 or later ([GitHub](https://github.com/Zyiakk/AltUI), separate mod) | as its README says |
| `KillingEdge.pak` | `TheKillingAntidote/Mods/` |

Then the Viper Sai is an ordinary item: take it from AltUI's inventory (backpack, weapons) and equip it like the machete.
Details: `versions/<version>/README.md`.

## Attacks

| Attack | What she does |
|---|---|
| Combo (left click, repeated) | three spiral thrusts, then a snake bite |
| Heavy attack | a long gathering and a deep lunge |
| Crouched | a short thrust forward out of the crouch |
| Low target | sai raised beside the head, a thrust down at a lying enemy |

Drawing, holstering, throwing and the executions are the machete's and the axe's.

## In the game

| | |
|---|---|
| ![Spiral thrusts against two zombies](versions/0.1.0/screenshots/fight-1.gif) | ![A zombie falls to the combo](versions/0.1.0/screenshots/fight-2.gif) |
| ![Thrusts in a narrow passage](versions/0.1.0/screenshots/fight-3.gif) | ![Fighting a group of enemies](versions/0.1.0/screenshots/fight-4.gif) |

## For modders: an extra weapon

KillingEdge is the worked example for AltUI's extra weapons (AltUI's `docs/modding/altui-integration.md`, "Extra
weapons"): two row tables in the mod folder, `Mod_ExtraItemTable` (`ItemStruct`) and `Mod_ExtraWeaponTable`
(`WeaponStruct`), with prefixed row names; AltUI appends them to the game's tables. Where to look:

| Path | What it is |
|---|---|
| `assets/gen/gen_killingedge.py` | the weapon and pickup classes (children of the machete's), `Get Player Montage` choosing the sai's montages, the two row tables, the mod table |
| `tools/blender/sai*.py`, `tools/gen_textures.py` | the sai: shape, grip placement, material, procedural textures and icon |
| `tools/blender/viper_*.py` | the attack animations: rig and pose language, pose data, curves and notify times |
| `scripts/verify_cooked.py` | checks the cooked pak: classes, rows, montages, notifies, curves |

## Build

Linux, Blender 5.x, Unreal Engine 4.27 with the game's sample mod project, an AltUI checkout (BPGen, its stubs in
`assets/10_stubs.json`, editor scripts, pak tools, `tools/bpdump`) and Wine for the Windows cook. Copy
`config.example.sh` to `config.sh`, adjust the paths, close the game and run `scripts/build.sh` (`--no-deploy` skips
copying the pak into the game). Unit tests: `python3 -m unittest discover -s tests`.

## License

MIT, see `LICENSE`.
