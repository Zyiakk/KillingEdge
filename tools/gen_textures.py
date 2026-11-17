#!/usr/bin/env python3
"""The sai's textures, procedurally and reproducibly from a seed, nothing read from anywhere: T_KE_ViperSai_BaseColor, _Normal, _ORM on the atlas of
tools/blender/sai_shape.py (steel almost black with fine grinding marks along the blade, dark cloth on the grip), and T_KE_ViperSai_Icon, the silhouette for the
item row. Usage: gen_textures.py [out dir, default assets/sai]"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender"))
import sai_shape as s

SIZE = 1024; ORM_SIZE = 512; ICON = 256; SEED = 8
STEEL_BC = 54; STEEL_EDGE = 112; CLOTH_BC = (34, 32, 31)   # sRGB, 0..255: on black the blade would lose its shape in the game's dim rooms; the edges give it its facets
STEEL_ROUGH = 0.42; CLOTH_ROUGH = 0.92


def blur_along(a, axis, n):
    """Moving average along an axis, wrapping: turns noise into streaks."""
    k = np.ones(n) / n
    return np.apply_along_axis(lambda x: np.real(np.fft.ifft(np.fft.fft(x) * np.fft.fft(k, len(x)))), axis, a)


def steel_noise(rng, size):
    """Grinding marks: noise drawn out along v (image rows), so across u they stay fine."""
    fine = blur_along(rng.standard_normal((size, size)), 0, 90)
    coarse = blur_along(blur_along(rng.standard_normal((size, size)), 0, 300), 1, 5)
    n = fine / fine.std() * 0.7 + coarse / coarse.std() * 0.3
    return np.clip(n / 2.5, -1, 1)


def box_px(box, size):
    """(u0, v0, u1, v1) to row and column slices. Blender's v = 0 is the image's bottom row, and the FBX import keeps that picture: UE's flipped v reads the same pixels."""
    return slice(int((1 - box[3]) * size), int((1 - box[1]) * size)), slice(int(box[0] * size), int(box[2] * size))


def facet_edges(size):
    """1 on the corners between the blade's, hub's and pommel's facets, as a worn edge: thin stripes along v."""
    e = np.zeros((size, size))
    for box in (s.UV_BLADE, s.UV_HUB, s.UV_POMMEL):
        rows, _ = box_px(box, size)
        x = np.arange(size) / size
        w = (box[2] - box[0]) / s.BLADE_FACETS
        d = np.abs(((x - box[0]) / w + 0.5) % 1 - 0.5) * w * size              # px to the nearest corner
        mask = (x >= box[0]) & (x <= box[2])
        e[rows] = np.maximum(e[rows], np.where(mask, np.clip(1 - d / 2.2, 0, 1), 0)[None, :])
    return e


def weave(size):
    """The cloth of the wrap, tiled over the right half: threads over and under, with its height for the normal map. The turn runs along u, the band's width along v."""
    px, py = 11.0, 16.0; x, y = np.meshgrid(np.arange(size), np.arange(size))   # a 2 mm thread each way: the atlas holds about 54 px/cm along a turn and 80 across the band
    a = 0.5 + 0.5 * np.cos(2 * np.pi * x / px); b = 0.5 + 0.5 * np.cos(2 * np.pi * y / py)
    over = (np.floor(x / px) + np.floor(y / py)) % 2
    return np.where(over > 0, a * 0.65 + 0.35, b * 0.65 + 0.35)


def normal_from(h, strength):
    dy, dx = np.gradient(h)
    n = np.dstack((-dx * strength, dy * strength, np.ones_like(h)))      # UE: green points down the image's rows as DirectX has it
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return np.uint8(np.round((n * 0.5 + 0.5) * 255))


def textures(out):
    rng = np.random.default_rng(SEED)
    grind = steel_noise(rng, SIZE); edges = facet_edges(SIZE); w = weave(SIZE)
    cloth_noise = blur_along(blur_along(rng.standard_normal((SIZE, SIZE)), 0, 3), 1, 12); cloth_noise /= cloth_noise.std()
    wrap_half = np.zeros((SIZE, SIZE), bool); wrap_half[:, SIZE // 2:] = True
    # band across v: darker towards its rims, where the cloth folds into the groove. Row -> place across the band of UV_WRAP, repeated over the half
    rows = 1 - (np.arange(SIZE) + 0.5) / SIZE
    across = ((rows - s.UV_WRAP[1]) / (s.UV_WRAP[3] - s.UV_WRAP[1])) % 1.0
    rim = np.clip(np.abs(across - 0.5) * 2, 0, 1)[:, None] ** 3
    # base colour
    steel = STEEL_BC + grind * 9.0 + edges * (STEEL_EDGE - STEEL_BC)
    bc = np.zeros((SIZE, SIZE, 3))
    for c in range(3):
        cloth = CLOTH_BC[c] * (0.62 + 0.5 * w + 0.07 * cloth_noise) * (1 - 0.7 * rim)
        bc[..., c] = np.where(wrap_half, cloth, steel + (0, 0, 2)[c])
    Image.fromarray(np.uint8(np.clip(np.round(bc), 0, 255))).save(os.path.join(out, "T_KE_ViperSai_BaseColor.png"), optimize=True)
    # normal
    h = np.where(wrap_half, w * 1.0 + cloth_noise * 0.05, grind * 0.5)
    n = normal_from(h, 1.0)
    n[~wrap_half] = normal_from(grind * 0.3, 1.0)[~wrap_half]   # fine marks, no furrows: the strip is stretched around prongs and hub
    Image.fromarray(n).save(os.path.join(out, "T_KE_ViperSai_Normal.png"), optimize=True)
    # occlusion, roughness, metallic (R, G, B); half the size, there is no fine detail in it worth the bytes
    o = np.ones((SIZE, SIZE)); o = np.where(wrap_half, (1 - 0.65 * rim) * (0.75 + 0.25 * w), 1.0)
    r = np.where(wrap_half, CLOTH_ROUGH - 0.05 * w, STEEL_ROUGH + grind * 0.10 - edges * 0.12)
    m = np.where(wrap_half, 0.0, 1.0)
    orm = np.uint8(np.round(np.clip(np.dstack((o, r, m)), 0, 1) * 255))
    Image.fromarray(orm).resize((ORM_SIZE, ORM_SIZE), Image.BILINEAR).save(os.path.join(out, "T_KE_ViperSai_ORM.png"), optimize=True)


def icon(out):
    """The silhouette, lying on a diagonal like the game's item pictures. Tiles are dark, so the body stays dark grey with a light rim: a black one would be gone on them."""
    k = 4; S = ICON * k
    polys = s.outline()
    low, high = -s.POMMEL_LEN, s.Z_TIP
    scale = S * 0.94 * 0.7071 / ((high - low) * 0.7071 + (s.PRONG_OUT + s.PRONG_END_R) * 0.7071 * 2 * 0.25)
    mask = Image.new("L", (S, S), 0); d = ImageDraw.Draw(mask)
    def place(x, z):
        a, b = x, z - (high + low) / 2
        return (S / 2 + (a + b) * 0.7071 * scale, S / 2 + (a - b) * 0.7071 * scale)
    for p in polys: d.polygon([place(x, z) for x, z in p], fill=255)
    mask = mask.filter(ImageFilter.MaxFilter(2 * k + 1))                  # a little fatter than true: the tile shows it at about a third of this size
    m = np.asarray(mask, dtype=float) / 255
    inner = np.asarray(mask.filter(ImageFilter.MinFilter(2 * k + 1)), dtype=float) / 255
    y, x = np.mgrid[0:S, 0:S] / S
    body = 46 + 40 * np.clip(1.1 - x - y + 0.6, 0, 1)                     # lit from the upper left, like a real thing
    rgb = body * inner + (1 - inner) * 178
    a = np.dstack((rgb, rgb, rgb * 1.02, m * 255))
    img = Image.fromarray(np.uint8(np.clip(np.round(a), 0, 255)), "RGBA").resize((ICON, ICON), Image.LANCZOS)
    img.save(os.path.join(out, "T_KE_ViperSai_Icon.png"), optimize=True)


def main():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sai")
    out = sys.argv[1] if len(sys.argv) > 1 else root
    os.makedirs(out, exist_ok=True)
    textures(out); icon(out)
    print("TEXTURES OK", {f: os.path.getsize(os.path.join(out, f)) // 1024 for f in sorted(os.listdir(out))})


if __name__ == "__main__":
    main()
