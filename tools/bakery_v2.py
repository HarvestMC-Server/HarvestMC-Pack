"""Bakery v2: a storybook bakery cottage with a round brick bread oven, and what each bakery level adds.

    python bakery_v2.py <out pack folder> [model names...]

Writes into <out>/assets/harvestmc (same layout as the pack), like farm_v2.py / coop_v3.py, and never rebuilds the whole
pack.

Models (all in the bakery's model space: origin = centre of the lot, floor y = 0, front = -Z, 16 units = 1 block at
scale 1; the bakery is shown at scale 5, so 3.2 units = 1 block; parts use offset [0, 0, 0]):

  bakery_v2            the cottage shop (front gable, display window, Dutch door) and the domed oven beside it
  bakery_v2_on         the same while it bakes: fire in the oven, warm windows, lantern lit
  bakery_v2_broken     the storm ruin (repaired with the hammer)
  part_bakery_sign_N   N = 1..4 the 3D sign hanging from the bracket: the best thing this bakery bakes
                       (1 loaf, 2 egg buns, 3 carrot cake, 4 red velvet cake); one per level (min-level = max-level = N)
  part_bakery_stall    level 2+: a bun table under a striped parasol, front left
  part_bakery_bunting  level 3+: bunting along the front and a crate of carrots by the door
  part_bakery_cherry   level 4: a big cherry on top of the roof
  part_bakery_goods_<item>_N  N = 1..8 baked goods waiting in the display window (the Core shows what is ready to collect)

Items: loaf, bun, carrot_cake, velvet_cake (GOODS); the 3D look is shared by the sign and the window goods.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402
import farm_v2 as F  # noqa: E402
from farm_v2 import (M, shingles, slab, win, flowerbox, roof45z, barge45z, sack, sprite, ov_mask, tri_keep, plaster,  # noqa: E402
                     fieldstone, logs_end, scallop_keep, transposed, STONE_D, DARK, WHITE, IRON, GOLD)
from lib import (DENSITY, P, paint, planks, light, glass, burlap, metal, rgb, tint, clamp, lerp, cyl_y, cyl_x, cyl_z,  # noqa: E402
                 ov_stripe, ov_rect, ov_frame, ov_draw, ov_text, ov_shadow, vnoise)
from bld import TRIM  # noqa: E402
from cosmetics import bricks  # noqa: E402

# --------------------------------------------------------------------------------------------
# Dimensions (model units)
# --------------------------------------------------------------------------------------------

X0, X1 = -15.0, 3.0          # shop walls
Z0, Z1 = -5.0, 9.0
YE = 11.0                    # wall top (eaves)
XC = (X0 + X1) / 2           # ridge line (x)
HS = (X1 - X0) / 2           # half width: the 45 degree roof rises by this
OVF, OVB = 1.4, 1.0          # roof overhang front / back (z)
OVS = 1.1                    # roof overhang at the sides
RT = 0.8                     # roof thickness
PL = 1.3                     # stone plinth height

OX, OZ = 9.6, 1.4            # oven dome centre
OR = 5.4                     # oven dome radius at its foot
OB = 3.0                     # oven base (stone platform) height
MOUTH_Z = OZ - OR - 0.2      # oven mouth plane

WIN = (-13.2, -5.8, 2.6, 8.2)   # display window x0, x1, y0, y1
BAY = 1.3                    # how far the display window stands out
SHELVES = (3.35, 5.75)       # shelf tops inside the window (y)
DOOR = (-3.8, 0.4)           # door x0, x1
DOOR_TOP = 8.6
BRACKET = (2.1, 10.0)        # hanging sign bracket: x, y (it sticks out of the front wall to z = SIGN_Z - 1.6)
SIGN_Z = -8.6                # hanging sign centre (z)

GOODS = ("loaf", "bun", "carrot_cake", "velvet_cake")

# --------------------------------------------------------------------------------------------
# Colours and materials
# --------------------------------------------------------------------------------------------

CREAM = "#f7e8c8"
TIMBER = "#6b4226"
TILE = "#cf6a3f"
MINT = "#5fb59a"
BRICK_C = "#c86d4c"

WALL = plaster(CREAM)
TIMBER_M = planks(TIMBER, 1.0, True, 0.7, 0.06)
TIMBER_H = planks(TIMBER, 1.0, False, 0.7, 0.06)
TRIM_M = paint(TRIM, noise=3)
ICING = paint("#fffaf0", noise=2, grad=0.04, bevel=0.06)
UNDER = planks("#7a5236", 1.2)
RIDGE = planks("#7a3a24", 1.0)
STONE = fieldstone("#c2b49a", "#7a6c58", 1.7, 2.7)
STONE_DK = fieldstone("#9c8f7a", "#62574a", 1.7, 2.7)
OVEN_BRICK = bricks(BRICK_C, "#7a3a26", 1.1, 2.2)
OVEN_BRICK_D = bricks("#a85a40", "#6a3222", 1.1, 2.2)
TERRA = paint("#c77446", noise=5)
SOOT = paint("#2a1d16", noise=4, grad=0.05)
WOODL = planks("#b98a56", 0.9, True, 0.7, 0.06)
WOODD = planks("#7a5236", 1.0, True, 0.7, 0.06)
DOOR_M = planks(MINT, 1.0, True, 0.78, 0.04)


def roof_tiles(down):
    return transposed(shingles(TILE, 1.2, 1.6, down, moss="#d98c5a"))


def stripes(c1, c2, n=8, vertical=True):
    return P(paint(c1, noise=3), *[ov_stripe(c2, (i + 0.5) / n, 2.0 * 0.45 * 8 / n, vertical) for i in range(0, n, 2)])


def glow(lit, on="#ffd27a", off="#3a4f66"):
    return light(on) if lit else paint(off, noise=5, grad=0.25)


# --------------------------------------------------------------------------------------------
# Small pieces
# --------------------------------------------------------------------------------------------

def disc_keep(face, u, v, w, h):
    return ((u - w / 2) / (w / 2)) ** 2 + ((v - h / 2) / (h / 2)) ** 2 <= 1.0


def ring_keep(face, u, v, w, h):
    r = ((u - w / 2) / (w / 2)) ** 2 + ((v - h / 2) / (h / 2)) ** 2
    return 0.52 <= r <= 1.0


def arch_keep(face, u, v, w, h):
    """Round-topped opening: a half circle on a rectangle."""
    r = w / 2
    if v >= r:
        return True
    return (u - r) ** 2 + (r - v) ** 2 <= r * r


def arch_frame_keep(t):
    def keep(face, u, v, w, h):
        if not arch_keep(face, u, v, w, h):
            return False
        iw, ih = w - 2 * t, h - t
        uu, vv = u - t, v - t
        if uu < 0 or uu > iw or vv < 0:
            return True
        return not arch_keep(face, uu, vv, iw, ih)
    return keep


def drip_keep(face, u, v, w, h):
    """Icing along the eaves: a band with round drips hanging under it."""
    band = h * 0.42
    if v <= band:
        return True
    per = 1.25
    t = (u % per) / per
    edge = band + (h - band) * max(0.0, math.sin(t * math.pi)) ** 0.7
    return v <= edge


def window_round(m, face, cx, cy, c_out, d, lit):
    pane = P(glow(lit, "#ffd890"), ov_stripe(TRIM, 0.5, 0.35, True), ov_stripe(TRIM, 0.5, 0.35, False))
    slab(m, face, cx - d / 2, cx + d / 2, cy - d / 2, cy + d / 2, c_out, 0.12, P(pane, ov_mask(disc_keep)), hd=3)
    fr = P(TRIM_M, ov_mask(ring_keep))
    slab(m, face, cx - d / 2 - 0.6, cx + d / 2 + 0.6, cy - d / 2 - 0.6, cy + d / 2 + 0.6, c_out, 0.4, fr, skip=("down", "up", "east", "west"), hd=3)


def lantern(m, x, y, z, lit, face_z):
    slab(m, "n", x - 0.15, x + 0.15, y + 1.0, y + 2.0, face_z, 0.9, IRON)
    m.box((x - 0.45, y, z - 0.45), (x + 0.45, y + 1.0, z + 0.45), {"all": light("#ffd36a") if lit else glass("#e8d8a0", 200), "up": IRON}, skip=())
    m.box((x - 0.58, y + 1.0, z - 0.58), (x + 0.58, y + 1.3, z + 0.58), IRON, skip=())
    m.box((x - 0.5, y - 0.2, z - 0.5), (x + 0.5, y, z + 0.5), IRON, skip=())


FONT57 = {
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "Y": ["1...1", "1...1", ".1.1.", "..1..", "..1..", "..1..", "..1.."],
}


def ov_word(word, color, shadow):
    """Chunky 5x7 letters, centred, as big as fit, with a drop shadow."""
    def f(img, ctx):
        px = img.load()
        n = len(word)
        need_w, need_h = n * 6 - 1, 7
        k = max(1, min((ctx.pw - 4) // need_w, (ctx.ph - 4) // (need_h + 1)))
        x0 = (ctx.pw - need_w * k) // 2
        y0 = (ctx.ph - need_h * k) // 2
        for col, dx, dy in ((rgb(shadow), 1, 1), (rgb(color), 0, 0)):
            for i, ch in enumerate(word):
                for gy, row in enumerate(FONT57[ch]):
                    for gx, v in enumerate(row):
                        if v != "1":
                            continue
                        for yy in range(k):
                            for xx in range(k):
                                X = x0 + (i * 6 + gx) * k + xx + dx * max(1, k // 2)
                                Y = y0 + gy * k + yy + dy * max(1, k // 2)
                                if 0 <= X < ctx.pw and 0 <= Y < ctx.ph:
                                    px[X, Y] = col + (255,)
    return f


def name_board(m, cx, y0, y1, z, w):
    board = P(planks("#8a5a32", 0.9, False, 0.72, 0.05), ov_frame("#5a361c", 0.35), ov_word("BAKERY", "#fff3d6", "#4a2a14"))
    slab(m, "n", cx - w / 2, cx + w / 2, y0, y1, z, 0.35, board, hd=3)
    for x in (cx - w / 2 + 0.6, cx + w / 2 - 0.6):
        slab(m, "n", x - 0.12, x + 0.12, y1, y1 + 0.5, z, 0.15, IRON)


def chalkboard(m, x, z):
    """A-frame chalkboard by the door with a loaf drawn on it."""
    def draw(d, W, H, ctx):
        d.rectangle([0, 0, W - 1, H - 1], fill=(48, 58, 52, 255))
        d.rectangle([0, 0, W - 1, H - 1], outline=(150, 104, 62, 255), width=max(2, W // 14))
        cx, cy = W / 2, H * 0.52
        rx, ry = W * 0.3, H * 0.16
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(240, 236, 224, 255), width=2)
        for k in (-0.45, 0.0, 0.45):
            xx = cx + k * rx
            d.line([(xx + 2, cy - ry * 0.6), (xx - 2, cy + ry * 0.5)], fill=(240, 200, 120, 255), width=2)
        d.line([(W * 0.2, H * 0.22), (W * 0.8, H * 0.22)], fill=(240, 236, 224, 255), width=2)
        d.line([(W * 0.28, H * 0.82), (W * 0.72, H * 0.82)], fill=(240, 236, 224, 255), width=2)
    board = {"north": sprite(draw), "south": sprite(draw), "all": WOODD}
    for s in (-1, 1):
        m.box((x - 1.2, 0, z + s * 0.55 - 0.12), (x + 1.2, 3.2, z + s * 0.55 + 0.12), board, rot=("x", -22.5 * s, (x, 0, z + s * 0.55)), skip=(), hd=4)


def stool_barrel(m, x, z, h=2.2, r=0.95):
    cyl_y(m, x, 0, z, r, h, {"all": P(planks("#9a6a3e", 0.7, True, 0.7, 0.06), ov_stripe("#3b3b40", 0.2, 0.35, False), ov_stripe("#3b3b40", 0.8, 0.35, False)), "up": planks("#b8875a", 0.8)})


def flowerpot(m, x, z, col, seed):
    cyl_y(m, x, 0, z, 0.75, 1.1, {"all": TERRA, "up": paint("#4a3220", noise=8)})
    m.box((x - 0.6, 1.1, z - 0.6), (x + 0.6, 2.0, z + 0.6), paint("#4f9a3e", noise=10), skip=("down",))
    r = random.Random(seed)
    for k in range(3):
        fx, fz = x + r.uniform(-0.35, 0.35), z + r.uniform(-0.35, 0.35)
        m.box((fx - 0.25, 2.0, fz - 0.25), (fx + 0.25, 2.5, fz + 0.25), paint(col, noise=6), skip=("down",))


def logs(m, x0, x1, z0, z1, rows=3):
    le = logs_end("#5a3b24", "#d6ae74")
    bark = planks("#5a3b24", 0.8)
    n = int((x1 - x0) // 1.5)
    for r in range(rows):
        k = n - r
        for i in range(k):
            lx = x0 + 0.75 + i * 1.5 + r * 0.75
            ly = r * 1.35
            m.box((lx - 0.72, ly, z0), (lx + 0.72, ly + 1.4, z1), {"north": le, "south": le, "all": bark}, skip=() if r else ("down",))


# --------------------------------------------------------------------------------------------
# The baked goods (3D): used by the hanging sign (big) and the window shelves (small)
# --------------------------------------------------------------------------------------------

CRUST = ["#8c4f1e", "#b86e2c", "#d88f3e", "#efb764"]      # dark .. light


def crust(k=2, noise=6):
    return paint(CRUST[k], noise=noise, grad=0.18, bevel=0.1)


def scored_top(col="#d88f3e", score="#8c4f1e", n=3):
    def draw(d, W, H, ctx):
        d.rectangle([0, 0, W - 1, H - 1], fill=rgb(col) + (255,))
        for i in range(n):
            x = W * (i + 0.6) / (n + 0.2)
            d.line([(x + W * 0.08, 1), (x - W * 0.08, H - 2)], fill=rgb(score) + (255,), width=max(1, W // 18))
            d.line([(x + W * 0.08 + 1, 1), (x - W * 0.08 + 1, H - 2)], fill=rgb("#f4cf88") + (255,), width=1)
    return sprite(draw)


def loaf(m, x, y, z, s=1.0, axis="x"):
    """A plump loaf: a long rounded body with three scores on top. Lying along x (or z)."""
    L, W, H = 3.0 * s, 1.7 * s, 1.25 * s
    if axis == "z":
        lx, lz = W / 2, L / 2
    else:
        lx, lz = L / 2, W / 2
    e = 0.32 * s     # how much the ends and sides round in
    along_x = axis != "z"
    ex, ez = (e, 0.0) if along_x else (0.0, e)
    m.box((x - lx + ex, y, z - lz + ez), (x + lx - ex, y + H * 0.62, z + lz - ez), {"all": crust(1), "up": crust(2)}, skip=("down",))
    m.box((x - lx + (0 if along_x else e), y + 0.12 * s, z - lz + (e if along_x else 0)), (x + lx - (0 if along_x else e), y + H * 0.5, z + lz - (e if along_x else 0)),
          {"all": crust(1), "up": crust(2)}, skip=("down",))
    m.box((x - lx + e, y + H * 0.62, z - lz + e), (x + lx - e, y + H * 0.92, z + lz - e), {"up": scored_top(), "all": crust(2)}, skip=("down",), hd=3)
    m.box((x - lx + 2.2 * e, y + H * 0.92, z - lz + 2.2 * e), (x + lx - 2.2 * e, y + H * 1.02, z + lz - 2.2 * e), crust(3), skip=("down",))


def bun(m, x, y, z, s=1.0):
    """A glossy round egg bun with seeds on top."""
    def top(d, W, H, ctx):
        d.rectangle([0, 0, W - 1, H - 1], fill=(232, 160, 62, 255))
        if W < 4 or H < 4:
            return
        r = random.Random(W * 7 + H)
        for _ in range(max(3, W * H // 30)):
            px, py = r.randint(1, W - 2), r.randint(1, H - 2)
            d.point((px, py), fill=(255, 246, 222, 255))
        d.rectangle([1, 1, W // 3, H // 4], fill=(248, 196, 110, 255))
    cyl_y(m, x, y, z, 1.05 * s, 0.8 * s, {"all": crust(1), "up": crust(2)})
    cyl_y(m, x, y + 0.8 * s, z, 0.8 * s, 0.45 * s, {"all": crust(2), "up": sprite(top)})


def cake(m, x, y, z, s, sponge, sponge_d, frost, topper):
    """A round layer cake with frosting on top and between the layers, and toppers on top."""
    R = 1.5 * s
    cyl_y(m, x, y, z, R * 1.15, 0.18 * s, {"all": paint("#e9e4da", noise=2), "up": paint("#f4f1ea", noise=2)})   # plate
    y += 0.18 * s
    for k in range(2):
        cyl_y(m, x, y, z, R, 0.75 * s, {"all": paint(sponge if k == 0 else sponge_d, noise=6, grad=0.1)})
        y += 0.75 * s
        cyl_y(m, x, y, z, R * 1.02, 0.22 * s, {"all": paint(frost, noise=2, grad=0.04), "up": paint(frost, noise=2)})
        y += 0.22 * s
    topper(m, x, y, z, s)
    return y


def carrot_topper(m, x, y, z, s):
    for k, (dx, dz) in enumerate(((0.7, 0.0), (-0.35, 0.6), (-0.35, -0.6))):
        cx, cz = x + dx * s, z + dz * s
        m.box((cx - 0.17 * s, y, cz - 0.17 * s), (cx + 0.17 * s, y + 0.55 * s, cz + 0.17 * s), paint("#f08a24", noise=5), skip=("down",))
        m.box((cx - 0.1 * s, y + 0.55 * s, cz - 0.1 * s), (cx + 0.1 * s, y + 0.8 * s, cz + 0.1 * s), paint("#5aa83c", noise=5), skip=("down",))
    m.box((x - 0.5 * s, y, z - 0.5 * s), (x + 0.5 * s, y + 0.08 * s, z + 0.5 * s), paint("#c88a4a", noise=8), skip=("down",))


def cherry_topper(m, x, y, z, s):
    for k, (dx, dz) in enumerate(((0.75, 0.0), (-0.38, 0.65), (-0.38, -0.65))):
        cx, cz = x + dx * s, z + dz * s
        m.box((cx - 0.28 * s, y, cz - 0.28 * s), (cx + 0.28 * s, y + 0.36 * s, cz + 0.28 * s), paint("#fffaf0", noise=2), skip=("down",))
        m.box((cx - 0.2 * s, y + 0.36 * s, cz - 0.2 * s), (cx + 0.2 * s, y + 0.72 * s, cz + 0.2 * s), paint("#d8243a", noise=4), skip=("down",))
    m.box((x - 0.24 * s, y, z - 0.24 * s), (x + 0.24 * s, y + 0.2 * s, z + 0.24 * s), paint("#d8243a", noise=4), skip=("down",))


def carrot_cake(m, x, y, z, s=1.0):
    return cake(m, x, y, z, s, "#c9834a", "#b8733e", "#fbf3e2", carrot_topper)


def velvet_cake(m, x, y, z, s=1.0):
    return cake(m, x, y, z, s, "#b42a3a", "#a02232", "#fff8f0", cherry_topper)


GOOD_FN = {"loaf": loaf, "bun": bun, "carrot_cake": carrot_cake, "velvet_cake": velvet_cake}


# --------------------------------------------------------------------------------------------
# The bakery
# --------------------------------------------------------------------------------------------

def bakery(on=False, broken=False):
    """The cottage and its oven. broken: the storm ruin (east roof slope and ridge blown off and lying behind, front
    trim and finial down, awning torn, oven dome cracked open with its pipe on the ground, props knocked over)."""
    on = on and not broken
    m = M("bakery_v2" + ("_broken" if broken else "_on" if on else ""), 9400 + (2 if broken else 1 if on else 0))

    # ---- plinth and walls
    m.box((X0 - 0.4, 0, Z0 - 0.4), (X1 + 0.4, PL, Z1 + 0.4), STONE_DK)
    walls = {"north": WALL, "south": WALL, "east": WALL, "west": WALL, "up": DARK}
    m.box((X0, PL, Z0), (X1, YE, Z1), walls, skip=("down",))
    # timber: corner posts, a belt rail and the wall plate
    for x0_, x1_ in ((X0 - 0.3, X0 + 0.5), (X1 - 0.5, X1 + 0.3)):
        for z0_, z1_ in ((Z0 - 0.3, Z0 + 0.5), (Z1 - 0.5, Z1 + 0.3)):
            m.box((x0_, PL, z0_), (x1_, YE, z1_), TIMBER_M, skip=("down",))
    m.box((X0 - 0.25, YE - 0.7, Z0 - 0.25), (X1 + 0.25, YE, Z1 + 0.25), TIMBER_H, skip=())
    for z in (Z0 + 4.7, Z1 - 4.7):
        slab(m, "w", z - 0.35, z + 0.35, PL, YE - 0.7, X0, 0.25, TIMBER_M)
        slab(m, "e", z - 0.35, z + 0.35, PL, YE - 0.7, X1, 0.25, TIMBER_M)

    # ---- roof: front gable, ridge along z, warm clay tiles
    if broken:
        top = roof45z(m, Z0 - OVF, Z1 + OVB, XC, HS, YE, RT, OVS, roof_tiles("top"), roof_tiles("bottom"), UNDER, None, parts=("w",))
        # the east slope lies on the ground behind the cottage, tilted on the firewood side
        m.box((-13.0, 0.6, Z1 + 1.6), (-2.0, 1.4, Z1 + 7.4), {"up": roof_tiles("top"), "all": UNDER}, rot=("x", -22.5, (-7.5, 1.0, Z1 + 4.5)), skip=())
        m.box((-1.8, 0.0, Z1 + 2.2), (1.4, 0.7, Z1 + 3.4), RIDGE, rot=("y", 22.5, (-0.2, 0.0, Z1 + 2.8)), skip=("down",))
    else:
        top = roof45z(m, Z0 - OVF, Z1 + OVB, XC, HS, YE, RT, OVS, roof_tiles("top"), roof_tiles("bottom"), UNDER, RIDGE)
    tri = P(WALL, ov_mask(tri_keep))
    for zf, face in ((Z0, "north"), (Z1, "south")):
        z0_, z1_ = (zf, zf + 0.6) if face == "north" else (zf - 0.6, zf)
        m.box((X0, YE, z0_), (X1, YE + HS, z1_), {face: tri, "all": tri}, skip=("up", "down", "east", "west") + (() if broken else ("north" if face == "south" else "south",)), hd=2)
    if broken:
        bakery_ruin(m, top)
        return m
    # white barge boards with icing drips on the front, plain at the back
    for zf, side in ((Z0 - OVF, -1), (Z1 + OVB, 1)):
        barge45z(m, zf, XC, HS, YE, RT, OVS, ICING, side)
    c45 = math.sqrt(0.5)
    run = HS + OVS
    L = run / c45 + 0.3
    tt = RT + 0.35
    for s in (-1, 1):
        mid = run / 2
        yc = YE + HS - mid + (RT / 2) / c45 + 0.12
        xm = XC + s * mid
        dh = 1.1
        d = tt / 2 + dh / 2 - 0.05
        dx_, dy_ = -s * d * c45, -d * c45
        cx, cy = xm + dx_, yc + dy_
        zf = Z0 - OVF + 0.05
        m.box((cx - L / 2, cy - dh / 2, zf - 0.12), (cx + L / 2, cy + dh / 2, zf), {"north": P(ICING, ov_mask(drip_keep)), "south": P(ICING, ov_mask(drip_keep)), "all": ICING},
              rot=("z", 45 * s, (cx, cy, zf)), skip=("up", "down", "east", "west"), hd=3)
    # ridge finial on the front gable
    m.box((XC - 0.35, top - 0.2, Z0 - OVF - 0.5), (XC + 0.35, top + 1.4, Z0 - OVF + 0.2), TIMBER_M, skip=())
    cyl_y(m, XC, top + 1.3, Z0 - OVF - 0.15, 0.62, 0.7, {"all": GOLD})
    cyl_y(m, XC, top + 2.0, Z0 - OVF - 0.15, 0.36, 0.3, {"all": GOLD})

    # ---- front gable: round window over a BAKERY board
    window_round(m, "n", XC, YE + 4.7, Z0, 2.8, on)
    name_board(m, XC, YE + 0.5, YE + 2.6, Z0, 10.0)

    # ---- display window (bay) with two shelves; the goods are a part
    wx0, wx1, wy0, wy1 = WIN
    bz = Z0 - BAY
    m.box((wx0 - 0.4, PL, bz - 0.2), (wx1 + 0.4, wy0, Z0), {"up": WOODL, "all": P(planks("#6b4a2a", 1.0, True), ov_frame("#3e2a1a", 0.4))})
    m.box((wx0 - 0.4, wy1, bz - 0.25), (wx1 + 0.4, wy1 + 0.6, Z0), {"all": P(paint(MINT, noise=3), ov_frame(tint(MINT, 0.7), 0.3))}, skip=())
    for x in (wx0, (2 * wx0 + wx1) / 3, (wx0 + 2 * wx1) / 3, wx1):
        m.box((x - 0.28, wy0, bz - 0.2), (x + 0.28, wy1, bz + 0.3), paint(MINT, noise=3), skip=())
    back = light("#ffe2a8") if on else P(planks("#7a5638", 1.0, True), ov_shadow(0.3))
    slab(m, "n", wx0, wx1, wy0, wy1, Z0, 0.1, back)
    for sy in SHELVES:
        m.box((wx0 + 0.1, sy - 0.22, bz + 0.3), (wx1 - 0.1, sy, Z0 - 0.1), WOODL, skip=())
    # side posts of the bay (open display, no glass)
    for x in (wx0 - 0.4, wx1 + 0.4):
        m.box((x - 0.2, wy0, bz - 0.2), (x + 0.2, wy1, Z0), paint(MINT, noise=3), skip=())

    # striped awning over the window, scalloped edge
    aw_y = wy1 + 1.55
    aw_L = 3.7
    st = stripes("#e8566a", "#fff4e6", 10, False)
    st_v = stripes("#e8566a", "#fff4e6", 10, True)
    m.box((wx0 - 0.8, aw_y - 0.22, Z0 - aw_L), (wx1 + 0.8, aw_y, Z0), {"up": st_v, "down": st_v, "all": st}, rot=("x", 22.5, (0, aw_y, Z0)), skip=())
    vz = Z0 - aw_L * math.cos(math.radians(22.5))
    vy = aw_y - aw_L * math.sin(math.radians(22.5))
    val = P(st_v, ov_mask(scallop_keep))
    m.box((wx0 - 0.8, vy - 1.0, vz - 0.12), (wx1 + 0.8, vy, vz), {"north": val, "south": val, "all": val}, skip=("up", "down", "east", "west"), hd=2)

    # ---- door: mint Dutch door, round window, brass bell, transom, step and mat
    dx0, dx1 = DOOR
    dcx = (dx0 + dx1) / 2
    dh = DOOR_TOP
    dm = P(DOOR_M, ov_frame(tint(MINT, 0.62), 0.4), ov_stripe(tint(MINT, 0.62), 0.47, 0.35, False))
    slab(m, "n", dx0, dx1, PL, dh, Z0, 0.2, dm)
    window_round(m, "n", dcx, PL + (dh - PL) * 0.72, Z0 - 0.2, 1.7, on)
    slab(m, "n", dx1 - 0.9, dx1 - 0.5, PL + (dh - PL) * 0.44, PL + (dh - PL) * 0.44 + 0.4, Z0 - 0.2, 0.35, GOLD)
    frame = P(TIMBER_M)
    slab(m, "n", dx0 - 0.55, dx0, PL - 0.2, dh + 0.5, Z0, 0.4, frame)
    slab(m, "n", dx1, dx1 + 0.55, PL - 0.2, dh + 0.5, Z0, 0.4, frame)
    slab(m, "n", dx0 - 0.75, dx1 + 0.75, dh, dh + 0.6, Z0, 0.5, TIMBER_H)
    # little bell on a curl over the door
    m.box((dcx - 0.08, dh + 0.6, Z0 - 0.9), (dcx + 0.08, dh + 0.75, Z0), IRON, skip=())
    cyl_y(m, dcx, dh - 0.35, Z0 - 0.8, 0.32, 0.55, {"all": GOLD})
    m.box((dx0 - 0.9, 0, Z0 - 1.7), (dx1 + 0.9, PL, Z0), STONE)
    m.box((dx0 - 0.2, PL, Z0 - 1.5), (dx1 + 0.2, PL + 0.08, Z0 - 0.3), P(paint("#b8483e", noise=5), ov_frame("#e8c26a", 0.3)), skip=("down",))

    # ---- hanging sign bracket (the sign itself is a part)
    bx, by = BRACKET
    m.box((bx - 0.18, by - 0.18, SIGN_Z - 1.9), (bx + 0.18, by + 0.18, Z0), IRON, skip=())
    m.box((bx - 0.12, by - 2.2, Z0 - 0.3), (bx + 0.12, by, Z0 - 0.06), IRON, skip=())
    m.box((bx - 0.1, by - 1.4, Z0 - 1.6), (bx + 0.1, by - 0.1, Z0 - 1.4), IRON, rot=("x", -45, (bx, by - 0.75, Z0 - 0.75)), skip=())
    cyl_x(m, bx, by, SIGN_Z - 1.9, 0.35, 0.5, {"all": GOLD})

    # ---- side and back walls
    win(m, "w", 1.0, 6.0, X0, 2.4, 2.8, on, TRIM, MINT, sw=1.0)
    flowerbox(m, "w", 1.0, 4.0, X0, 3.6, seed=7)
    win(m, "s", -10.0, 6.4, Z1, 2.4, 2.8, on, TRIM, MINT, sw=1.0)
    slab(m, "s", -4.4, -1.2, PL, 8.0, Z1, 0.2, P(planks("#7a5236", 1.0, True), ov_frame("#4a3220", 0.4)))
    slab(m, "s", -4.9, -0.7, 8.0, 8.6, Z1, 0.4, TIMBER_H)
    m.box((-5.1, 0, Z1), (-0.5, PL, Z1 + 1.5), STONE)
    window_round(m, "s", XC, YE + 4.9, Z1, 2.6, on)
    win(m, "e", 6.5, 7.2, X1, 2.2, 2.4, on, TRIM, None)

    # ---- the oven: stone platform, brick dome, arched mouth, pipe
    m.box((X1, 0, OZ - OR - 0.6), (OX + OR + 0.9, OB, OZ + OR + 0.6), STONE_DK)
    m.box((X1, OB, OZ - OR - 0.6), (OX + OR + 0.9, OB + 0.35, OZ + OR + 0.6), STONE, skip=("down",))
    yb = OB + 0.35
    dome = ((0.0, 1.0, 2.0), (2.0, 0.93, 1.3), (3.3, 0.8, 1.0), (4.3, 0.6, 0.8), (5.1, 0.34, 0.6))
    for i, (dy, kr, h) in enumerate(dome):
        mat = {"all": OVEN_BRICK if i % 2 == 0 else OVEN_BRICK_D, "up": OVEN_BRICK}
        cyl_y(m, OX, yb + dy, OZ, OR * kr, h, mat)
    dome_top = yb + dome[-1][0] + dome[-1][2]
    # arched mouth with the fire (or soot) inside, a brick arch round it and a sill
    mw, mh = 3.4, 3.6
    mz = OZ - OR - 0.95
    inside = light("#ff8a24") if on else SOOT
    slab(m, "n", OX - mw / 2, OX + mw / 2, yb, yb + mh, mz + 0.95, 0.2, P(inside, ov_mask(arch_keep)), hd=3)
    # the tunnel walls inside the arch (dark), so the mouth has depth
    m.box((OX - mw / 2, yb, mz - 0.6), (OX - mw / 2 + 0.05, yb + mh * 0.55, mz + 0.95), SOOT, skip=("down", "up", "north", "south", "west"))
    m.box((OX + mw / 2 - 0.05, yb, mz - 0.6), (OX + mw / 2, yb + mh * 0.55, mz + 0.95), SOOT, skip=("down", "up", "north", "south", "east"))
    m.box((OX - mw / 2 - 1.0, yb, mz - 0.6), (OX + mw / 2 + 1.0, yb + mh + 1.0, mz + 0.9),
          {"north": P(OVEN_BRICK_D, ov_mask(arch_frame_keep(1.0))), "south": P(OVEN_BRICK_D, ov_mask(arch_frame_keep(1.0))), "all": OVEN_BRICK_D},
          skip=("down", "up", "east", "west"), hd=3)
    m.box((OX - mw / 2 - 1.0, yb + mh + 0.6, mz - 0.6), (OX + mw / 2 + 1.0, yb + mh + 1.0, mz + 0.9), OVEN_BRICK_D, skip=("down", "north", "south"))
    for side in (-1, 1):
        x = OX + side * (mw / 2 + 0.5)
        m.box((x - 0.5, yb, mz - 0.6), (x + 0.5, yb + mh * 0.5, mz + 0.9), OVEN_BRICK_D)
    m.box((OX - mw / 2 - 1.2, OB - 0.1, mz - 1.2), (OX + mw / 2 + 1.2, yb, mz + 0.2), STONE, skip=("down",))
    if on:
        for k, (ex, ey) in enumerate(((-0.8, 0.3), (0.1, 0.55), (0.8, 0.3), (-0.3, 1.0), (0.45, 1.1))):
            m.box((OX + ex - 0.3, yb + ey - 0.25, mz + 0.55), (OX + ex + 0.3, yb + ey + 0.35, mz + 0.85), light("#ffe08a" if k < 3 else "#ffb43a"), skip=())
    else:
        for k, ex in enumerate((-0.7, 0.2, 0.9)):
            m.box((OX + ex - 0.4, yb, mz + 0.4), (OX + ex + 0.4, yb + 0.6, mz + 0.85), planks("#5a3b24", 0.6), skip=("down",))
    # chimney pipe out of the dome
    px_, pz_ = OX + 0.8, OZ + 1.2
    cyl_y(m, px_, dome_top - 0.6, pz_, 0.95, 4.8, {"all": OVEN_BRICK, "up": SOOT})
    cyl_y(m, px_, dome_top + 4.2, pz_, 1.25, 0.6, {"all": STONE, "up": SOOT})
    if on:
        cyl_y(m, px_, dome_top + 4.5, pz_, 0.6, 0.3, {"all": light("#ff9a3a"), "up": light("#ffc46a")})
    # wooden peel leaning on the platform
    m.box((OX - 5.6, 0, mz - 2.5), (OX - 5.3, 7.0, mz - 2.2), WOODL, rot=("z", 22.5, (OX - 5.45, 0, mz - 2.35)), skip=())
    m.box((OX - 6.6, 0, mz - 2.6), (OX - 4.6, 1.9, mz - 2.3), planks("#d6b07a", 0.8, True), rot=("z", 22.5, (OX - 5.45, 0, mz - 2.35)), skip=())

    # firewood stacked under a little lean-to behind the oven
    logs(m, X1 + 0.6, X1 + 11.2, OZ + OR + 1.4, OZ + OR + 4.2, rows=3)
    for x in (X1 + 0.4, X1 + 11.6):
        m.box((x - 0.3, 0, OZ + OR + 4.0), (x + 0.3, 5.2, OZ + OR + 4.6), WOODD, skip=("down",))
    m.box((X1 + 0.0, 5.0, OZ + OR + 0.8), (X1 + 12.0, 5.45, OZ + OR + 5.2), {"up": roof_tiles("bottom"), "all": UNDER}, rot=("x", -22.5, (0, 5.2, OZ + OR + 3.0)), skip=())

    # ---- props
    sack(m, X0 - 1.6, -1.6, 2.6, 2.0, "#efe6d0", "#c9962f")
    sack(m, X0 - 1.5, 0.8, 2.2, 1.8, "#efe6d0", "#c9962f", lean=("z", 22.5))
    sack(m, X0 - 1.3, 3.0, 2.4, 1.9, "#efe6d0", "#c9962f")
    stool_barrel(m, X1 + 1.6, -6.2)
    flowerpot(m, dx0 - 1.6, Z0 - 1.0, "#f08ab4", 1)
    flowerpot(m, dx1 + 1.9, Z0 - 2.6, "#f7d34a", 2)
    chalkboard(m, dcx - 0.4, Z0 - 4.0)
    return m


def bakery_ruin(m, top):
    """Everything below the roof for the storm ruin (bakery(broken=True) has already built the walls and what is left
    of the roof)."""
    r = random.Random(9402)
    window_round(m, "n", XC, YE + 4.7, Z0, 2.8, False)
    window_round(m, "s", XC, YE + 4.9, Z1, 2.6, False)
    # display bay: frame and shelves still there, dark inside, a post knocked loose
    wx0, wx1, wy0, wy1 = WIN
    bz = Z0 - BAY
    m.box((wx0 - 0.4, PL, bz - 0.2), (wx1 + 0.4, wy0, Z0), {"up": WOODL, "all": P(planks("#6b4a2a", 1.0, True), ov_frame("#3e2a1a", 0.4))})
    m.box((wx0 - 0.4, wy1, bz - 0.25), (wx1 + 0.4, wy1 + 0.6, Z0), {"all": P(paint(MINT, noise=3), ov_frame(tint(MINT, 0.7), 0.3))}, skip=())
    for x in (wx0, (2 * wx0 + wx1) / 3, wx1):
        m.box((x - 0.28, wy0, bz - 0.2), (x + 0.28, wy1, bz + 0.3), paint(MINT, noise=3), skip=())
    m.box((wx0 + 2.0, 0.0, bz - 2.6), (wx0 + 2.56, 5.6, bz - 2.0), paint(MINT, noise=3), rot=("x", -45, (wx0 + 2.28, 0.0, bz - 2.3)), skip=())
    slab(m, "n", wx0, wx1, wy0, wy1, Z0, 0.1, P(planks("#4a3826", 1.0, True), ov_shadow(0.5)))
    for sy in SHELVES:
        m.box((wx0 + 0.1, sy - 0.22, bz + 0.3), (wx1 - 0.1, sy, Z0 - 0.1), WOODL, skip=())
    # the awning hangs down in front of the window, its valance torn off
    aw_y = wy1 + 1.55
    st = stripes("#e8566a", "#fff4e6", 10, False)
    st_v = stripes("#e8566a", "#fff4e6", 10, True)
    m.box((wx0 - 0.8, aw_y - 0.22, Z0 - 3.2), (wx1 - 2.4, aw_y, Z0), {"up": st_v, "down": st_v, "all": st}, rot=("x", 45, (0, aw_y, Z0)), skip=())
    # the name board fell and leans against the bay
    name_board(m, XC - 1.0, 0.0, 2.1, bz - 1.2, 8.4)
    # door: shut, dark window
    dx0, dx1 = DOOR
    dcx = (dx0 + dx1) / 2
    dh = DOOR_TOP
    dm = P(DOOR_M, ov_frame(tint(MINT, 0.62), 0.4), ov_stripe(tint(MINT, 0.62), 0.47, 0.35, False))
    slab(m, "n", dx0, dx1, PL, dh, Z0, 0.2, dm)
    window_round(m, "n", dcx, PL + (dh - PL) * 0.72, Z0 - 0.2, 1.7, False)
    frame = P(TIMBER_M)
    slab(m, "n", dx0 - 0.55, dx0, PL - 0.2, dh + 0.5, Z0, 0.4, frame)
    slab(m, "n", dx1, dx1 + 0.55, PL - 0.2, dh + 0.5, Z0, 0.4, frame)
    slab(m, "n", dx0 - 0.75, dx1 + 0.75, dh, dh + 0.6, Z0, 0.5, TIMBER_H)
    m.box((dx0 - 0.9, 0, Z0 - 1.7), (dx1 + 0.9, PL, Z0), STONE)
    # the sign bracket is bent down
    bx, by = BRACKET
    m.box((bx - 0.18, by - 0.18, Z0 - 1.0), (bx + 0.18, by + 0.18, Z0), IRON, skip=())
    m.box((bx - 0.16, by - 2.4, Z0 - 1.16), (bx + 0.16, by, Z0 - 0.84), IRON, rot=("x", 22.5, (bx, by, Z0 - 1.0)), skip=())
    # side and back windows dark
    win(m, "w", 1.0, 6.0, X0, 2.4, 2.8, False, TRIM, MINT, sw=1.0)
    win(m, "s", -10.0, 6.4, Z1, 2.4, 2.8, False, TRIM, MINT, sw=1.0)
    slab(m, "s", -4.4, -1.2, PL, 8.0, Z1, 0.2, P(planks("#7a5236", 1.0, True), ov_frame("#4a3220", 0.4)))
    m.box((-5.1, 0, Z1), (-0.5, PL, Z1 + 1.5), STONE)
    win(m, "e", 6.5, 7.2, X1, 2.2, 2.4, False, TRIM, None)

    # ---- the oven: the top of the dome caved in, soot inside, the pipe on the ground
    m.box((X1, 0, OZ - OR - 0.6), (OX + OR + 0.9, OB, OZ + OR + 0.6), STONE_DK)
    m.box((X1, OB, OZ - OR - 0.6), (OX + OR + 0.9, OB + 0.35, OZ + OR + 0.6), STONE, skip=("down",))
    yb = OB + 0.35
    dome = ((0.0, 1.0, 2.0), (2.0, 0.93, 1.3), (3.3, 0.8, 1.0))
    for i, (dy, kr, h) in enumerate(dome):
        cyl_y(m, OX, yb + dy, OZ, OR * kr, h, {"all": OVEN_BRICK if i % 2 == 0 else OVEN_BRICK_D, "up": SOOT})
    mw, mh = 3.4, 3.6
    mz = OZ - OR - 0.95
    slab(m, "n", OX - mw / 2, OX + mw / 2, yb, yb + mh, mz + 0.95, 0.2, P(SOOT, ov_mask(arch_keep)), hd=3)
    m.box((OX - mw / 2 - 1.0, yb, mz - 0.6), (OX + mw / 2 + 1.0, yb + mh + 1.0, mz + 0.9),
          {"north": P(OVEN_BRICK_D, ov_mask(arch_frame_keep(1.0))), "south": P(OVEN_BRICK_D, ov_mask(arch_frame_keep(1.0))), "all": OVEN_BRICK_D},
          skip=("down", "up", "east", "west"), hd=3)
    for side in (-1, 1):
        x = OX + side * (mw / 2 + 0.5)
        m.box((x - 0.5, yb, mz - 0.6), (x + 0.5, yb + mh * 0.5, mz + 0.9), OVEN_BRICK_D)
    m.box((OX - mw / 2 - 1.2, OB - 0.1, mz - 1.2), (OX + mw / 2 + 1.2, yb, mz + 0.2), STONE, skip=("down",))
    cyl_z(m, OX + 3.6, 0.95, mz - 4.2, 0.95, 4.6, {"all": OVEN_BRICK, "north": SOOT, "south": SOOT})
    # loose bricks round the oven
    for k in range(9):
        x = OX + r.uniform(-4.5, 5.5)
        z = mz - r.uniform(1.6, 6.0)
        m.box((x - 0.55, 0, z - 0.28), (x + 0.55, 0.5, z + 0.28), OVEN_BRICK if k % 2 else OVEN_BRICK_D,
              rot=("y", r.choice((-45, -22.5, 22.5, 45)), (x, 0, z)), skip=("down",))
    # firewood spilled, the lean-to slumped
    logs(m, X1 + 0.6, X1 + 11.2, OZ + OR + 1.4, OZ + OR + 4.2, rows=1)
    m.box((X1 + 0.4 - 0.3, 0, OZ + OR + 4.0), (X1 + 0.4 + 0.3, 5.2, OZ + OR + 4.6), WOODD, skip=("down",))
    m.box((X1 + 0.0, 2.0, OZ + OR + 0.8), (X1 + 12.0, 2.45, OZ + OR + 5.2), {"up": roof_tiles("bottom"), "all": UNDER}, rot=("x", -45, (0, 2.2, OZ + OR + 3.0)), skip=())
    le = logs_end("#5a3b24", "#d6ae74")
    for k in range(4):
        x = X1 + 2.0 + k * 2.6
        z = OZ + OR + 6.2 + r.uniform(-0.5, 0.8)
        m.box((x - 0.7, 0, z - 1.4), (x + 0.7, 1.4, z + 1.4), {"north": le, "south": le, "all": planks("#5a3b24", 0.8)},
              rot=("y", r.choice((-45, 45, 22.5)), (x, 0, z)), skip=("down",))

    # ---- props knocked over, tiles and planks everywhere
    sack(m, X0 - 1.6, -1.6, 2.6, 2.0, "#efe6d0", "#c9962f")
    sack(m, X0 - 2.0, 2.0, 2.2, 1.8, "#efe6d0", "#c9962f", lean=("z", 45))
    m.box((X0 - 5.6, 0, 0.6), (X0 - 2.6, 0.12, 3.6), paint("#fbf6ea", noise=4), skip=("down",))
    stool_barrel(m, X1 + 1.6, -6.2)
    cyl_x(m, dx1 + 2.6, 0.75, Z0 - 2.6, 0.75, 1.1, {"all": TERRA, "east": paint("#4a3220", noise=8)})
    m.box((dx1 + 3.1, 0, Z0 - 3.2), (dx1 + 4.3, 0.4, Z0 - 2.0), paint("#4a3220", noise=8), skip=("down",))
    m.box((dcx - 1.6, 0, Z0 - 5.6), (dcx + 1.6, 0.24, Z0 - 3.2), P(paint("#303a34", noise=3), ov_frame("#96683e", 0.3)), rot=("y", 22.5, (dcx, 0, Z0 - 4.4)), skip=("down",))
    tiles = roof_tiles("top")
    for k in range(16):
        x = r.uniform(X0 - 4.0, X1 + 4.0)
        z = r.choice((r.uniform(Z0 - 9.0, Z0 - 2.0), r.uniform(Z1 + 1.0, Z1 + 9.0)))
        m.box((x - 0.8, 0, z - 0.55), (x + 0.8, 0.22, z + 0.55), tiles, rot=("y", r.choice((-45, -22.5, 22.5, 45)), (x, 0, z)), skip=("down",))
    for k in range(5):
        x = r.uniform(X0 - 3.0, X1 + 2.0)
        z = r.uniform(Z0 - 8.0, Z0 - 2.5)
        m.box((x - 2.2, 0, z - 0.3), (x + 2.2, 0.3, z + 0.3), TIMBER_H, rot=("y", r.choice((-45, -22.5, 22.5, 45)), (x, 0, z)), skip=("down",))
    # the gold finial rolled into the grass
    cyl_y(m, X0 + 1.0, 0, Z0 - 6.5, 0.62, 1.2, {"all": GOLD})


# --------------------------------------------------------------------------------------------
# Parts
# --------------------------------------------------------------------------------------------

def sign(n):
    """The hanging 3D sign: what this bakery is best at (by level)."""
    m = M(f"part_bakery_sign_{n}", 9420 + n)
    bx, by = BRACKET
    zc = SIGN_Z
    good = GOODS[n - 1]

    def chains(y_end, dzs):
        for dz in dzs:
            m.box((bx - 0.06, y_end, zc + dz - 0.06), (bx + 0.06, by - 0.18, zc + dz + 0.06), IRON, skip=())
    if good == "loaf":
        s_ = 1.45
        y = by - 3.4
        loaf(m, bx, y, zc, s_, axis="z")
        chains(y + 1.25 * s_ * 0.9, (-1.3, 1.3))
        return m
    y = by - 2.9
    tray = planks("#8a5a32", 0.8, False, 0.7, 0.05)
    cyl_y(m, bx, y - 0.3, zc, 1.9, 0.3, {"all": tray, "up": tray, "down": tray})
    chains(y, (-1.6, 1.6))
    if good == "bun":
        for (dz, s) in ((-0.85, 0.8), (0.85, 0.8)):
            bun(m, bx, y, zc + dz, s)
        bun(m, bx, y + 1.05, zc, 0.75)
    elif good == "carrot_cake":
        carrot_cake(m, bx, y, zc, 0.95)
    else:
        velvet_cake(m, bx, y, zc, 0.95)
    return m


def stall():
    """Level 2: a little bun table under a striped parasol, front left."""
    m = M("part_bakery_stall", 9431)
    tx, tz = X0 - 0.6, Z0 - 4.6
    top = planks("#c99a62", 0.8, False, 0.7, 0.05)
    m.box((tx - 2.4, 3.0, tz - 1.4), (tx + 2.4, 3.35, tz + 1.4), {"up": P(top, ov_frame("#8a5a32", 0.3)), "all": WOODD}, skip=())
    for sx in (-2.0, 2.0):
        for sz in (-1.0, 1.0):
            m.box((tx + sx - 0.18, 0, tz + sz - 0.18), (tx + sx + 0.18, 3.0, tz + sz + 0.18), WOODD, skip=("down",))
    m.box((tx - 2.6, 2.2, tz - 1.45), (tx + 2.6, 3.0, tz - 1.35), P(stripes("#e8566a", "#fff4e6", 10, True)), skip=("down", "up"))
    # tray of buns
    m.box((tx - 1.9, 3.35, tz - 1.0), (tx + 1.9, 3.55, tz + 1.0), paint("#d9d2c4", noise=2), skip=("down",))
    for i, (bx_, bz_) in enumerate(((-1.25, -0.5), (0.0, -0.5), (1.25, -0.5), (-0.6, 0.5), (0.65, 0.5))):
        bun(m, tx + bx_, 3.55, tz + bz_, 0.5)
    # parasol: a pole and a round canopy in red and cream rings, with a scalloped edge
    pz = tz + 1.05
    m.box((tx - 0.13, 3.35, pz - 0.13), (tx + 0.13, 8.4, pz + 0.13), WOODL, skip=())
    py = 7.6
    red, cream = paint("#e8566a", noise=3), paint("#fff4e6", noise=2)
    for k, (r_, h_) in enumerate(((3.0, 0.3), (2.5, 0.3), (1.9, 0.3), (1.25, 0.3), (0.6, 0.35))):
        cyl_y(m, tx, py + k * 0.3, pz, r_, h_, {"all": red if k % 2 == 0 else cream, "up": red if k % 2 == 0 else cream, "down": UNDER})
    cyl_y(m, tx, py - 0.45, pz, 3.0, 0.45, {"all": P(paint("#e8566a", noise=3), ov_mask(scallop_keep)), "up": red, "down": UNDER})
    cyl_y(m, tx, py + 1.85, pz, 0.25, 0.4, {"all": GOLD})
    return m


def bunting():
    """Level 3: pastel bunting along the front under the eaves and a crate of carrots by the door."""
    m = M("part_bakery_bunting", 9432)
    y = YE - 0.65
    z = Z0 - 0.55
    cols = ["#f28aa6", "#ffd75e", "#8fd3c8", "#b39ddb", "#ffb27a"]
    m.box((X0 - 0.3, y - 0.06, z - 0.06), (X1 + 0.3, y + 0.06, z + 0.06), paint("#f4efe4", noise=1), skip=())
    n = 11
    for i in range(n):
        x = X0 + 0.4 + i * (X1 - X0 - 0.8) / (n - 1)

        def flag(d, W, H, ctx, c=cols[i % len(cols)]):
            d.polygon([(0, 0), (W - 1, 0), ((W - 1) / 2, H - 1)], fill=rgb(c) + (255,))
            d.line([(1, 1), (W - 2, 1)], fill=tuple(clamp(v * 1.15) for v in rgb(c)) + (255,))
        fl = sprite(flag)
        m.box((x - 0.55, y - 1.3, z - 0.03), (x + 0.55, y, z + 0.03), {"north": fl, "south": fl, "all": fl}, skip=("up", "down", "east", "west"), hd=4)
    # crate of carrots right of the door
    cx, cz = DOOR[1] + 3.0, Z0 - 1.4
    crate = P(planks("#c99a62", 0.8, False, 0.7, 0.05), ov_frame("#7a5236", 0.35))
    m.box((cx - 1.3, 0, cz - 0.9), (cx + 1.3, 1.7, cz + 0.9), {"all": crate, "up": paint("#f08a24", noise=10)})
    r = random.Random(4)
    for k in range(6):
        x = cx + r.uniform(-0.9, 0.9)
        zz = cz + r.uniform(-0.5, 0.5)
        m.box((x - 0.12, 1.7, zz - 0.12), (x + 0.12, 2.3, zz + 0.12), paint("#5aa83c", noise=6), skip=("down",))
    return m


def cherry():
    """Level 4: a big glossy cherry on the front of the ridge (replaces the gold finial)."""
    m = M("part_bakery_cherry", 9433)
    c45 = math.sqrt(0.5)
    top = YE + HS + RT / c45
    x, z = XC, Z0 - OVF + 0.6
    y = top + 2.2
    cream = paint("#fff8f0", noise=2)
    for (r_, y0_, h_) in ((1.2, -0.5, 0.45), (0.95, -0.05, 0.4), (0.6, 0.35, 0.45)):
        cyl_y(m, x, y + y0_, z, r_, h_, {"all": cream})
    for k, (r_, h_) in enumerate(((1.25, 1.0), (1.05, 0.55), (0.65, 0.35))):
        cyl_y(m, x, y + 0.8 + (0 if k == 0 else (1.0 if k == 1 else 1.55)), z, r_, h_, {"all": paint("#d8243a", noise=4, grad=0.2), "up": paint("#e84a5a", noise=3)})
    cyl_y(m, x, y + 0.6, z, 1.15, 0.25, {"all": paint("#a8182c", noise=3)})
    m.box((x - 0.55, y + 1.5, z - 0.62), (x - 0.25, y + 1.8, z - 0.6), paint("#ffffff", noise=1), skip=())   # shine
    m.box((x - 0.1, y + 1.9, z - 0.1), (x + 0.1, y + 3.5, z + 0.1), paint("#6b8a2a", noise=3), rot=("z", -22.5, (x, y + 1.9, z)), skip=())
    m.box((x + 0.3, y + 2.9, z - 0.05), (x + 1.6, y + 3.4, z + 0.05), paint("#5aa83c", noise=4), rot=("z", 22.5, (x + 0.4, y + 3.1, z)), skip=())
    return m


def shelf_spots():
    """Where goods sit in the window: 4 on each shelf, bottom shelf first, middle out."""
    wx0, wx1 = WIN[0], WIN[1]
    z = Z0 - BAY / 2 - 0.25
    xs = [wx0 + (wx1 - wx0) * (i + 0.5) / 4 for i in range(4)]
    order = [1, 2, 0, 3]
    return [(xs[i], SHELVES[0], z) for i in order] + [(xs[i], SHELVES[1], z) for i in order]


def goods(item, n):
    m = M(f"part_bakery_goods_{item}_{n}", 9440 + GOODS.index(item) * 10 + n)
    for k, (x, y, z) in enumerate(shelf_spots()[:n]):
        if item == "loaf":
            loaf(m, x, y, z, 0.55)
        elif item == "bun":
            bun(m, x - 0.45, y, z, 0.45)
            bun(m, x + 0.45, y, z, 0.45)
        elif item == "carrot_cake":
            carrot_cake(m, x, y, z, 0.48)
        else:
            velvet_cake(m, x, y, z, 0.48)
    return m


def all_models():
    out = [bakery(), bakery(True), bakery(broken=True)] + [sign(n) for n in range(1, 5)] + [stall(), bunting(), cherry()]
    out += [goods(item, n) for item in GOODS for n in range(1, 9)]
    return out


def main():
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "..", "pack_bakery")
    only = set(sys.argv[2:])
    assets = os.path.join(out, "assets", "harvestmc")
    B = F.load_build_helpers(assets)
    # the build-up animation: the bakery goes up from the east (oven) to the west (shop), like the old one
    F.STYLES.update({"bakery_v2": "sweep_x_rev", "bakery_v2_on": "sweep_x_rev"})
    written = []
    for m in all_models():
        if only and m.name not in only:
            continue
        F.emit(B, assets, m, written)
    print("files", len(written))


if __name__ == "__main__":
    main()
