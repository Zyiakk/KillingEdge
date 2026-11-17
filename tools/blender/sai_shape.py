"""The sai's shape as plain numbers, without Blender: sai.py builds the mesh from it, gen_textures.py the icon and the texture zones,
import_mesh.py the socket's height. All in cm. Origin at the grip's lower end, blade along +Z, prongs along +-X (the plane the machete cuts in)."""
import math

LEN_TOTAL = 95; LEN_GRIP = 24; R_GRIP = 1.5
LEN_BLADE = LEN_TOTAL - LEN_GRIP; BLADE_W = 1.6; BLADE_FACETS = 6   # six-sided, tapering to the tip over the last 18 cm
BLADE_TAPER = 18
PRONG_OUT = 7.5; PRONG_UP = 17; R_PRONG = 0.8   # first out, then parallel to the blade; ends thickened and rounded
POMMEL_R = 2.1; POMMEL_LEN = 3
PRONG_END_R = 1.2; PRONG_ROOT_R = 1.2           # the bulb at the end, the root where it grows out of the hub
WRAP_PITCH = 1.6; WRAP_DEPTH = 0.16             # one turn of the raised wrap, crest over groove around R_GRIP

Z_BLADE = LEN_GRIP                              # the grip ends, blade and prongs begin
Z_TIP = LEN_TOTAL
Z_PRONG = Z_BLADE + PRONG_UP                    # top of the prongs
HAND_Z = 17.5                                   # height on the grip the fist closes around: just under the hub, the rest below stays free for a second hand
HUB = [(22.9, 1.0), (23.3, 1.95), (24.0, 2.3), (25.4, 2.3), (26.4, 1.55), (27.8, BLADE_W / 2 + 0.05)]   # (z, radius along X), lower ferrule and fork in one piece
HUB_FLAT = 0.8                                  # its radius along Y as a share of the one along X
POMMEL = [(0.9, 1.0), (0.5, 1.8), (0.0, 1.85), (-0.45, POMMEL_R), (-1.75, POMMEL_R), (-2.55, 1.35), (-POMMEL_LEN, 0.55), (-POMMEL_LEN, 0.0)]
# Atlas: (u0, v0, u1, v1). The steel fills the left half, the wrap the right one, so that a seam's filtering stays inside its own material.
UV_BLADE = (0.01, 0.02, 0.13, 0.98)
UV_PRONG = (0.15, 0.02, 0.27, 0.42)
UV_HUB = (0.29, 0.02, 0.41, 0.22)
UV_POMMEL = (0.29, 0.26, 0.41, 0.46)
UV_WRAP = (0.5, 0.0, 1.0, 0.125)                # a turn runs along u, the band's width along v
# Where the machete's grip lies under the bone Prop_R_Melee, from Weapon_Machete's component template (4.482, 0, 16.607), pitch -12, and the middle of SM_Machete's grip
# (-0.8, 0, -17): the game's offset puts that middle almost on the bone. The sai's HAND_Z goes to the same point with the same pitch. Check: scripts/grip_check.sh.
MACHETE_GRIP_POINT = (0.17, 0.0, 0.15)
GRIP_PITCH = -12.0
SOCKET_SHARE = (26.711589813232422 + 24.5) / (32.7 + 24.5)   # the machete's socket "Blade" on its length, read from SM_Machete


def blade_radius(z):
    """Radius (over the corners) of the blade at height z: straight, then an ogive to a point."""
    r = BLADE_W / 2; start = Z_TIP - BLADE_TAPER
    if z <= start: return r
    t = min(1.0, (z - start) / BLADE_TAPER)
    return r * (1 - t ** 1.7)


def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n; s = 1 - t
        out.append(tuple(s ** 3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t ** 3 * d for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def prong_path(side=1):
    """Rings of one prong along its centre line: [(x, z, radius, tangent x, tangent z)], from inside the hub out, up, to the closed end."""
    pts = bezier((0.5, Z_BLADE + 0.75), (4.6, Z_BLADE + 0.2), (PRONG_OUT, Z_BLADE + 2.0), (PRONG_OUT, Z_BLADE + 7.2), 14)
    bulb = PRONG_END_R * 1.7                    # the rounded head: a drop, longer than it is thick
    neck = Z_PRONG - bulb - 4.0
    z = Z_BLADE + 7.2
    while z < neck - 0.01:
        z = min(z + 3.0, neck); pts.append((PRONG_OUT, z))
    swell = [Z_PRONG - bulb - 4.0 + 4.0 * i / 6 for i in range(1, 7)]
    pts += [(PRONG_OUT, z) for z in swell]
    n_head = 7
    head = [Z_PRONG - bulb + bulb * math.sin(math.pi / 2 * i / n_head) for i in range(1, n_head + 1)]
    pts += [(PRONG_OUT, z) for z in head]
    bend_len = sum(math.dist(pts[i], pts[i + 1]) for i in range(14))
    out, walked = [], 0.0
    for i, (x, z) in enumerate(pts):
        if i: walked += math.dist(pts[i - 1], (x, z))
        if walked <= bend_len: r = PRONG_ROOT_R + (R_PRONG - PRONG_ROOT_R) * min(1.0, walked / bend_len) ** 0.7
        elif z < neck: r = R_PRONG
        elif z <= Z_PRONG - bulb: r = R_PRONG + (PRONG_END_R - R_PRONG) * ((z - neck) / 4.0) ** 1.5
        else: r = PRONG_END_R * math.sqrt(max(0.0, 1 - ((z - (Z_PRONG - bulb)) / bulb) ** 2))
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]; d = math.dist(a, b) or 1.0
        out.append((side * x, z, r, side * (b[0] - a[0]) / d, (b[1] - a[1]) / d))
    return out


def socket_z():
    """Where socket "Blade" sits: the same share of the length as on the machete."""
    low = -POMMEL_LEN
    return low + SOCKET_SHARE * (Z_TIP - low)


def grip_location():
    """The component's relative location under the bone: HAND_Z on the sai's axis lands on the machete's grip point. UE's pitch P turns +Z to (-sin P, 0, cos P)."""
    p = math.radians(GRIP_PITCH)
    return (round(MACHETE_GRIP_POINT[0] + math.sin(p) * HAND_Z, 2), MACHETE_GRIP_POINT[1], round(MACHETE_GRIP_POINT[2] - math.cos(p) * HAND_Z, 2))


def outline():
    """The silhouette as closed polygons (x, z), for the icon: blade, grip with pommel and hub, the two prongs."""
    n = 24; start = Z_TIP - BLADE_TAPER
    zs = [Z_BLADE] + [start + BLADE_TAPER * i / n for i in range(n + 1)]
    blade = [(blade_radius(z), z) for z in zs] + [(-blade_radius(z), z) for z in reversed(zs)]
    rings = [(r, z) for z, r in sorted(POMMEL)] + [(R_GRIP + WRAP_DEPTH / 2, 0.9), (R_GRIP + WRAP_DEPTH / 2, 22.9)] + [(r, z) for z, r in HUB]
    body = rings + [(-r, z) for r, z in reversed(rings)]
    polys = [blade, body]
    for side in (1, -1):
        rs = prong_path(side); a, b = [], []
        for x, z, r, tx, tz in rs:
            a.append((x - tz * r, z + tx * r)); b.append((x + tz * r, z - tx * r))
        polys.append(a + b[::-1])
    return polys
