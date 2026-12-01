"""Chicken coop v3: a raised hen house with a pop door and a ramp, its fenced yard, and the moving parts.

    python coop_v3.py <out pack folder> [model names...]

Writes into <out>/assets/harvestmc (same layout as the pack), like farm_v2.py, and never rebuilds the whole pack.

Models (all in the coop's model space: origin = centre of the hen house footprint, floor y = 0, front = -Z,
16 units = 1 block at scale 1; the coop is shown at scale 4, so 4 units = 1 block):

  coop_t1           hen house on posts, ramp up to the pop door, nest boxes, cupola (construction stages __b1..__b9)
  coop_t1_on        the same with the lantern by the pop door lit (shown at night)
  coop_t1_broken    storm ruin of the hen house
  coop_yard         fenced yard in front of the house (part, offset [0, 0, -20])
  coop_yard_broken  the yard after a storm (shown instead of coop_yard while the coop is broken)
  part_coop_popdoor sliding pop door (SLIDE part, offset 0: it slides up by POP_SLIDE in the day)
  part_coop_gate    yard gate (SWING part, hinge at its origin)
  part_coop_vane    rooster of the weathervane (VANE part, axis at its origin)
  part_coop_eggs_N  N = 1..15 white eggs in the roll-away tray under the nest boxes (the Core shows the eggs waiting;
                    15 is a level 1 coop's output-cap)
  part_coop_feed_N  N = 1..4 grain in the yard trough, a quarter full to heaped (the Core shows how much feed is left;
                    drawn round the yard origin like coop_yard)
  part_coop_chute   level 2: a wooden egg chute from the end of the tray down the east fence and along the front to a
                    wicker basket just east of the gate (Core spot basket at BASKET); drawn round the yard origin
  part_coop_basket_eggs_N  N = 1..10 eggs in that basket, a few to a heap (the Core shows how full the tray is); drawn
                    round the yard origin
  part_coop_hopper  level 3: the seed hopper on legs over the trough's east end that tops it up from the silo
                    (drawn round the yard origin like coop_yard)

The chickens' path (Core buildings.yml coop ramp-path) follows RAMP below: yard foot, ramp bottom, ramp top, pop door,
inside. Keep both in step when the ramp moves.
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
from farm_v2 import (M, bnb, shingles, slab, win, flowerbox, roof45x, barge45x, gable_tri_x, rubble, plank_debris,  # noqa: E402
                     rooster_draw, sprite, dirt, ov_mask, jag_fn, hole_fn, sack, fieldstone,
                     STONE, STONE_D, WOOD, WOOD_D, DARK, WHITE, IRON, GOLD, STRAW, SHUTTER)
from lib import (DENSITY, P, paint, planks, light, straw, burlap, metal, rgb, tint, clamp, lerp, cyl_y, cyl_x, cyl_z,  # noqa: E402
                 ov_stripe, ov_rect, ov_frame, ov_draw, ov_text, vnoise)
from bld import TRIM  # noqa: E402

# --------------------------------------------------------------------------------------------
# Dimensions (model units)
# --------------------------------------------------------------------------------------------

FL = 4.0                    # hen house floor: one block up, chickens can walk underneath
X0, X1 = -10.0, 10.0        # walls
Z0, Z1 = -6.0, 6.0
YE = FL + 9.6               # wall top
PX = 3.4                    # pop door centre (x)
DW, DH = 3.4, 4.4           # pop door opening
TUN = 2.8                   # how deep the dark doorway goes before the chickens vanish inside
LAND = 1.6                  # landing in front of the pop door
RAMP_DEG = 22.5
ZT = Z0 - LAND              # ramp top edge
RAMP_L = FL / math.sin(math.radians(RAMP_DEG))
ZB = ZT - FL / math.tan(math.radians(RAMP_DEG))   # ramp foot on the ground
POP_SLIDE = 3.8             # how far the pop door slides up when open (leaves 3.8 units clear, a chicken is 2.8)
OV = 1.4                    # roof overhang
HS = (Z1 - Z0) / 2          # half depth (45 degree roof rises by this)
CUP_X = -2.6                # cupola centre
YARD_Z = -20.0              # yard part origin (z)
FX, FZ = 10.0, -30.0        # yard fence lines (x = +-FX, front z = FZ), the middle of the yard's edge blocks
GATE = (-4.0, 0.0)          # gate posts (x): the gate block of the front fence

# The way in, for buildings.yml ramp-path (x, y, z): yard foot, ramp bottom, ramp top, pop door, inside.
RAMP = [(PX, 0.0, ZB - 2.4), (PX, 0.0, ZB), (PX, FL, ZT), (PX, FL, Z0 - 0.3), (PX, FL, Z0 + TUN + 1.8)]

# Nest boxes on the east end: depth, bottom, top of the outer wall, the three nests' z span; the lid hinges at NB_TOP.
NB_D = 2.0
NB_LO, NB_HI = FL + 0.9, FL + 4.4
NB_Z0, NB_Z1 = -4.4, 4.4
NB_TOP = NB_HI + NB_D * math.tan(math.radians(22.5))
NESTS = (-2.95, 0.0, 2.95)          # nest centres (z), between the dividers at z = -1.5 and 1.5
TRAY_X0, TRAY_X1 = X1 + NB_D + 0.12, X1 + NB_D + 1.55   # roll-away egg tray along the front of the nest boxes
TRAY_FLOOR = NB_LO - 0.05
TRAY_LIP = 0.2                # how far the tray lip stands above the straw
SIGN_Y0, SIGN_Y1 = NB_LO + 2.3, NB_HI - 0.1          # EGGS sign on the nest box front
TALLY_Y0, TALLY_Y1, TALLY_T = NB_LO + 0.8, NB_LO + 2.15, 0.16   # slate the Core writes the egg count on
TROUGH = (-6.2, -12.0)              # yard feed trough centre (x, z)
# Level 2 egg chute: down the east side (x = CHUTE_X) from the tray's south end, round the front corner at
# z = CHUTE_Z and west along the front to the basket by the gate. Floor heights at the start, the corner and the end.
CHUTE_X, CHUTE_Z = 12.6, -31.8
CHUTE_Y = (TRAY_FLOOR - 0.35, 2.45, 1.95)
CHUTE_END_X = 3.1
BASKET = (1.9, -31.8)               # basket centre (x, z): the Core's basket spot
BASKET_H = 1.5                      # rim height; the straw lining inside is at BASKET_IN
BASKET_IN = 0.5
# Level 3 seed hopper over the trough's east end (box x, z, bottom and top), its spout over the trough at HOPPER_SPOUT.
HOPPER_X, HOPPER_Z, HOPPER_Y = (-4.4, -2.0), (-13.1, -10.9), (2.7, 5.0)
HOPPER_SPOUT = -4.1
TROUGH_LEVELS = (0.0, 0.62, 0.84, 1.06, 1.24)   # grain surface for part_coop_feed_1..4 (trough floor 0.45, rim 1.3)

RED_C = "#a3402e"
ROOF_C = "#4f4b52"
TRIM_M = paint(TRIM, noise=3)
CEDAR = planks("#8c5a34", 0.9, True, 0.7, 0.06)
POST_M = planks("#6e4a2c", 0.8, True, 0.72, 0.05)
LOG = planks("#6b4a2a", 0.7, True, 0.75, 0.08)


# --------------------------------------------------------------------------------------------
# Painters
# --------------------------------------------------------------------------------------------

def hexwire(color="#aeb6bc", cell=0.62):
    """Hexagonal chicken wire on a transparent face: zig-zag rows joined by short twisted pairs."""
    c = rgb(color) + (255,)
    hi = rgb(tint(color, 1.2)) + (255,)

    def f(ctx):
        k = ctx.pw / ctx.w if ctx.w > 1e-6 else DENSITY
        img = Image.new("RGBA", (ctx.pw, ctx.ph), (0, 0, 0, 0))
        px = img.load()
        s = max(4, int(round(cell * k)))
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a = (x + y) % s
                b = (x - y) % s
                if a == 0 or b == 0:
                    px[x, y] = hi if (a == 0 and b == 0) else c
        return img

    return f


def louvers(color="#f2eee2", slat="#3a2e24", n=5):
    def f(ctx):
        img = paint(color, noise=3)(ctx)
        d = ImageDraw.Draw(img)
        m = max(1, ctx.pw // 7)
        for i in range(n):
            y0 = m + int((ctx.ph - 2 * m) * i / n)
            y1 = m + int((ctx.ph - 2 * m) * (i + 0.62) / n)
            d.rectangle([m, y0, ctx.pw - 1 - m, y1], fill=rgb(slat) + (255,))
            d.line([m, y1 + 1, ctx.pw - 1 - m, y1 + 1], fill=rgb(tint(color, 1.05)) + (255,))
        return img

    return f


def doorway(depth_shade=0.45):
    """Dark inside of the pop door: darker towards the back and the top."""
    def f(ctx):
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                t = y / max(1, ctx.ph - 1)
                k = depth_shade + 0.35 * t + ctx.rng.uniform(-0.04, 0.04)
                px[x, y] = (clamp(40 * k), clamp(30 * k), clamp(22 * k), 255)
        return img

    return f


def grain(color="#d9b24a"):
    def f(ctx):
        img = paint("#6b4b2c", noise=4)(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                if ctx.rng.random() < 0.7:
                    k = ctx.rng.uniform(0.75, 1.15)
                    c = rgb(color)
                    px[x, y] = (clamp(c[0] * k), clamp(c[1] * k), clamp(c[2] * k), 255)
        return img

    return f


def sand(color="#c9b48a"):
    def f(ctx):
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        c = rgb(color)
        cx, cy = ctx.pw * 0.55, ctx.ph * 0.45
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                r = math.hypot((x - cx) / ctx.pw, (y - cy) / ctx.ph)
                k = 0.9 + ctx.rng.uniform(-0.08, 0.08) - (0.12 if r < 0.18 else 0)
                col = (110, 104, 96) if ctx.rng.random() < 0.05 else c
                px[x, y] = (clamp(col[0] * k), clamp(col[1] * k), clamp(col[2] * k), 255)
        return img

    return f


def yard_floor():
    """Scratched, packed dirt: darker scratch marks, pebbles, a few straw strands and a grassy rim by the fence."""
    def f(ctx):
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        v1 = vnoise(ctx.pw, ctx.ph, 5, random.Random(41))
        v2 = vnoise(ctx.pw, ctx.ph, 13, random.Random(43))
        base = rgb("#7a5c3c")
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                k = 0.86 + 0.22 * v1[y][x] + 0.1 * v2[y][x] + ctx.rng.uniform(-0.045, 0.045)
                col = base
                edge = min(x, y, ctx.pw - 1 - x, ctx.ph - 1 - y) / max(ctx.pw, ctx.ph)
                if edge < 0.03 + 0.03 * v2[y][x] and v1[y][x] > 0.3:
                    col = (92, 128, 58)
                elif ctx.rng.random() < 0.02:
                    col = (132, 124, 112)
                px[x, y] = (clamp(col[0] * k), clamp(col[1] * k), clamp(col[2] * k), 255)
        d = ImageDraw.Draw(img)
        r = random.Random(5)
        for _ in range(int(ctx.pw * ctx.ph / 120)):
            x, y = r.uniform(0, ctx.pw), r.uniform(0, ctx.ph)
            a = r.uniform(0, math.pi)
            for j in range(3):
                b = a + (j - 1) * 0.45
                d.line([(x, y), (x + math.cos(b) * 2.2, y + math.sin(b) * 2.2)], fill=(92, 68, 44, 255))
        for _ in range(int(ctx.pw * ctx.ph / 900)):
            x, y = r.uniform(0, ctx.pw), r.uniform(0, ctx.ph)
            a = r.uniform(0, math.pi)
            L = r.uniform(2, 4)
            d.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], fill=(196, 168, 90, 255))
        return img

    return f


def tuft(color="#5e8f3a"):
    c = rgb(color)

    def draw(d, W, H, ctx):
        r = random.Random(W * 31 + H)
        for i in range(7):
            x = W * (0.12 + 0.76 * i / 6) + r.uniform(-1, 1)
            top = H * r.uniform(0.0, 0.45)
            lean = r.uniform(-W * 0.12, W * 0.12)
            col = tint("#%02x%02x%02x" % c, r.uniform(0.8, 1.2))
            d.line([(x, H), (x + lean, top)], fill=rgb(col) + (255,), width=max(1, W // 14))

    return sprite(draw)


def orect(color, fx, fy, fw, fh):
    """Filled rectangle at fractions of the face (safe on tiny faces)."""
    c = rgb(color)

    def f(img, ctx):
        x0 = int(fx * ctx.pw)
        y0 = int(fy * ctx.ph)
        x1 = max(x0, int((fx + fw) * ctx.pw) - 1)
        y1 = max(y0, int((fy + fh) * ctx.ph) - 1)
        ImageDraw.Draw(img).rectangle([x0, y0, x1, y1], fill=c + (255,))

    return f


def sign_board(text):
    return P(planks("#e9dfc7", 0.6, False, 0.85, 0.04), ov_frame("#6b4a2a", 0.25), ov_text(text, "#7a2a20"))


def slate_board():
    """Dark slate in a thin wooden frame, a little chalk dust towards the bottom; blank for the Core's number."""
    def dust(img, ctx):
        r = random.Random(613)
        px = img.load()
        for _ in range(max(4, ctx.pw * ctx.ph // 90)):
            x = r.randrange(ctx.pw)
            y = int(ctx.ph * (0.55 + 0.45 * r.random() ** 0.6)) - 1
            y = max(0, min(ctx.ph - 1, y))
            c = px[x, y]
            px[x, y] = (min(255, c[0] + 26), min(255, c[1] + 28), min(255, c[2] + 28), 255)

    return P(paint("#2b3134", noise=3, grad=0.12), dust, ov_frame("#6b4a2a", 0.22))


def lantern_glass(lit):
    return light("#ffcf6a") if lit else paint("#6f7d84", noise=4, grad=0.3)


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------

class Shift(M):
    """Model drawn in coop coordinates but saved around another origin (x, z): a part placed at that offset."""

    def __init__(self, name, seed, ox=0.0, oy=0.0, oz=0.0):
        super().__init__(name, seed)
        self.o = (ox, oy, oz)

    def box(self, a, b, mat, rot=None, skip=("down",), label="", hd=1):
        ox, oy, oz = self.o
        a = (a[0] - ox, a[1] - oy, a[2] - oz)
        b = (b[0] - ox, b[1] - oy, b[2] - oz)
        if rot:
            org = rot[2] if len(rot) > 2 else None
            if org is not None:
                rot = (rot[0], rot[1], (org[0] - ox, org[1] - oy, org[2] - oz))
            else:
                rot = (rot[0], rot[1], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2))
        return super().box(a, b, mat, rot=rot, skip=skip, label=label, hd=hd)


def ramp_box(m, x0, x1, y0, y1, along0, along1, mat, skip=()):
    """Box laid on the ramp: along runs down the ramp from its top edge, y is above the ramp surface."""
    m.box((x0, FL + y0, ZT - along1), (x1, FL + y1, ZT - along0), mat, rot=("x", RAMP_DEG, (PX, FL, ZT)), skip=skip)


def knee(m, x, z, y_top, length, axis, sign, mat, t=0.5):
    """45 degree brace below a ledge: from the wall (x or z) out by length, ending under y_top."""
    L = length * math.sqrt(2)
    if axis == "z":
        zc = z + sign * length / 2
        yc = y_top - length / 2
        m.box((x - t / 2, yc - t / 2, zc - L / 2), (x + t / 2, yc + t / 2, zc + L / 2), mat, rot=("x", 45 * sign, (x, yc, zc)), skip=())
    else:
        xc = x + sign * length / 2
        yc = y_top - length / 2
        m.box((xc - L / 2, yc - t / 2, z - t / 2), (xc + L / 2, yc + t / 2, z + t / 2), mat, rot=("z", -45 * sign, (xc, yc, z)), skip=())


def lantern(m, x, y, z, lit):
    """Hanging lantern on a wall bracket (front wall at z)."""
    m.box((x - 0.15, y + 2.25, z - 1.55), (x + 0.15, y + 2.5, z), IRON, skip=())
    m.box((x - 0.35, y + 2.2, z - 0.25), (x + 0.35, y + 2.9, z), IRON, skip=("south",))
    m.box((x - 0.07, y + 1.75, z - 1.45), (x + 0.07, y + 2.25, z - 1.31), IRON, skip=())
    m.box((x - 0.6, y + 1.45, z - 1.98), (x + 0.6, y + 1.75, z - 0.78), IRON, skip=())
    m.box((x - 0.45, y + 0.25, z - 1.83), (x + 0.45, y + 1.45, z - 0.93), lantern_glass(lit), skip=())
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box((x + sx * 0.48 - 0.08, y + 0.2, z - 1.38 + sz * 0.48 - 0.08), (x + sx * 0.48 + 0.08, y + 1.5, z - 1.38 + sz * 0.48 + 0.08), IRON, skip=())
    m.box((x - 0.58, y, z - 1.96), (x + 0.58, y + 0.25, z - 0.8), IRON, skip=())


def hen_sprite():
    """A hen silhouette for the vane-free plaques."""
    return sprite(rooster_draw)


# --------------------------------------------------------------------------------------------
# Hen house
# --------------------------------------------------------------------------------------------

def coop(state="normal"):
    """state: normal | on (lantern lit) | broken"""
    broken = state == "broken"
    lit = state == "on"
    name = {"normal": "coop_t1", "on": "coop_t1_on", "broken": "coop_t1_broken"}[state]
    m = M(name, 9301 + {"normal": 0, "on": 0, "broken": 13}[state])
    red = bnb(RED_C)
    red_n = bnb(RED_C)
    under = planks("#7a5638", 1.2)

    # --- stone footings, posts, braces ------------------------------------------------------
    posts = [(x, z) for x in (-9.3, 0.0, 9.3) for z in (-5.3, 5.3)]
    for x, z in posts:
        m.box((x - 1.0, 0, z - 1.0), (x + 1.0, 0.7, z + 1.0), STONE)
        m.box((x - 0.6, 0.7, z - 0.6), (x + 0.6, FL - 1.0, z + 0.6), POST_M, skip=("down", "up"))
    if not broken:
        for x in (-9.3, 9.3):
            knee(m, x, -5.3 + 0.6, FL - 1.0, 1.6, "z", 1, WOOD_D, 0.4)
            knee(m, x, 5.3 - 0.6, FL - 1.0, 1.6, "z", -1, WOOD_D, 0.4)
        for z in (-5.3, 5.3):
            knee(m, -9.3 + 0.6, z, FL - 1.0, 1.6, "x", 1, WOOD_D, 0.4)
            knee(m, 9.3 - 0.6, z, FL - 1.0, 1.6, "x", -1, WOOD_D, 0.4)

    # --- floor frame: rim joist, joists underneath, straw floor ---------------------------------
    rim = planks("#7a5230", 1.0, False, 0.6, 0.06)
    m.box((X0 - 0.3, FL - 1.0, Z0 - 0.3), (X1 + 0.3, FL, Z1 + 0.3), {"up": straw("#d9b955"), "down": DARK, "all": rim}, skip=())
    for x in (-6.0, -2.0, 2.0, 6.0):
        m.box((x - 0.35, FL - 1.6, Z0 + 0.4), (x + 0.35, FL - 1.0, Z1 - 0.4), WOOD_D, skip=("up",))
    for x0, x1 in ((X0 - 0.45, X1 + 0.45),):
        m.box((x0, FL - 0.25, Z0 - 0.45), (x1, FL + 0.55, Z0 - 0.3), TRIM_M, skip=("down",)) if False else None

    # --- wire skirt under the house (sides and back; open to the yard) --------------------------
    wire = hexwire()
    for x in (-9.75, 9.75):
        m.box((x - 0.02, 0.0, -5.3), (x + 0.02, FL - 1.0, 5.3), {"east": wire, "west": wire, "all": wire}, skip=("up", "down", "north", "south"), hd=3)
    m.box((-9.3, 0.0, 5.73), (9.3, FL - 1.0, 5.77), {"north": wire, "south": wire, "all": wire}, skip=("up", "down", "east", "west"), hd=3)
    # straw and scratched ground under the house
    r = random.Random(17)
    for i in range(7):
        x, z = r.uniform(-8, 8), r.uniform(-4.5, 4.5)
        m.box((x - 1.1, 0, z - 0.6), (x + 1.1, 0.14, z + 0.6), STRAW, rot=("y", r.choice((22.5, -22.5, 45.0)), (x, 0, z)) if i % 2 else None)

    # --- walls -----------------------------------------------------------------------------------
    def door_hole(face, u, v, w, h):
        x = X1 - u
        y = YE - v
        return not (abs(x - PX) < DW / 2 and y < FL + DH)

    if not broken:
        m.box((X0, FL, Z0), (X1, YE, Z1), {"north": P(red_n, ov_mask(door_hole)), "up": DARK, "all": red}, skip=("down",))
    else:
        jn = jag_fn(31, 0.4, 1.0)
        je = jag_fn(32, 0.25, 0.8)

        def nb(face, u, v, w, h):
            return door_hole(face, u, v, w, h) and jn(face, u, v, w, h)

        m.box((X0, FL, Z0), (X1, YE, Z1), {"north": P(red_n, ov_mask(nb)), "east": P(red, ov_mask(je)), "all": red}, skip=("down", "up"))
        inner = planks("#4a3322", 1.4, True, 0.7, 0.05)
        i0 = 0.35
        m.box((X0 + i0, FL, Z0 + i0), (X1 - i0, YE - 0.2, Z0 + i0 + 0.1), {"south": P(inner, ov_mask(jag_fn(31, 0.4, 1.0))), "all": inner}, skip=("down", "up", "north", "east", "west"))
        m.box((X1 - i0 - 0.1, FL, Z0 + i0), (X1 - i0, YE - 0.2, Z1 - i0), {"west": P(inner, ov_mask(jag_fn(32, 0.25, 0.8))), "all": inner}, skip=("down", "up", "north", "south", "east"))
        m.box((X0 + i0, FL, Z1 - i0 - 0.1), (X1 - i0, YE - 0.2, Z1 - i0), inner, skip=("down", "up", "south", "east", "west"))
        m.box((X0 + i0, FL, Z0 + i0), (X0 + i0 + 0.1, YE - 0.2, Z1 - i0), inner, skip=("down", "up", "north", "south", "west"))
    # the dark doorway behind the pop door: jambs, head and back, so a chicken walking in fades into the dark
    dark_in = doorway()
    m.box((PX - DW / 2 - 0.1, FL, Z0), (PX - DW / 2, FL + DH, Z0 + TUN), {"east": dark_in, "all": dark_in}, skip=("up", "down", "north", "south", "west"))
    m.box((PX + DW / 2, FL, Z0), (PX + DW / 2 + 0.1, FL + DH, Z0 + TUN), {"west": dark_in, "all": dark_in}, skip=("up", "down", "north", "south", "east"))
    m.box((PX - DW / 2, FL + DH, Z0), (PX + DW / 2, FL + DH + 0.1, Z0 + TUN), {"down": paint("#140e0a", noise=2), "all": DARK}, skip=("up", "north", "south", "east", "west"))
    m.box((PX - DW / 2, FL, Z0 + TUN), (PX + DW / 2, FL + DH, Z0 + TUN + 0.1), {"north": doorway(0.25), "all": DARK}, skip=("up", "down", "south", "east", "west"))
    m.box((PX - DW / 2, FL, Z0), (PX + DW / 2, FL + 0.12, Z0 + TUN), straw("#c9a648"), skip=("down", "north", "south", "east", "west"))

    # corner boards, sill band, frieze
    cb = 0.8
    for (xa, xb) in ((X0 - 0.2, X0 + cb), (X1 - cb, X1 + 0.2)):
        for (za, zb) in ((Z0 - 0.2, Z0 + cb), (Z1 - cb, Z1 + 0.2)):
            top = YE
            if broken and xa > 0 and za < 0:
                top = YE - 3.6
            m.box((xa, FL, za), (xb, top, zb), TRIM_M, skip=("down",))
    band = (FL, FL + 0.55)
    slab(m, "n", X0, PX - DW / 2 - 0.55, band[0], band[1], Z0, 0.14, TRIM_M)
    slab(m, "n", PX + DW / 2 + 0.55, X1, band[0], band[1], Z0, 0.14, TRIM_M)
    slab(m, "s", X0, X1, band[0], band[1], Z1, 0.14, TRIM_M)
    slab(m, "w", Z0, Z1, band[0], band[1], X0, 0.14, TRIM_M)
    slab(m, "e", Z0, Z1, band[0], band[1], X1, 0.14, TRIM_M)
    if not broken:
        slab(m, "n", X0, X1, YE - 0.65, YE, Z0, 0.14, TRIM_M)
        slab(m, "s", X0, X1, YE - 0.65, YE, Z1, 0.14, TRIM_M)

    # --- front: pop door frame and rails, landing, ramp ------------------------------------------
    fr = 0.5
    slab(m, "n", PX - DW / 2 - fr, PX - DW / 2, FL, FL + DH, Z0, 0.3, TRIM_M)
    slab(m, "n", PX + DW / 2, PX + DW / 2 + fr, FL, FL + DH, Z0, 0.3, TRIM_M)
    slab(m, "n", PX - DW / 2 - fr, PX + DW / 2 + fr, FL + DH, FL + DH + fr, Z0, 0.3, TRIM_M)
    rail = planks("#5e3f26", 0.7, True, 0.7, 0.05)
    rail_top = FL + DH + 0.35 + POP_SLIDE + 0.1
    for sx in (-1, 1):
        a = PX + sx * (DW / 2 + fr)
        x0, x1 = (a - 0.55, a) if sx < 0 else (a, a + 0.55)
        if not broken:
            slab(m, "n", x0, x1, FL - 0.1, rail_top, Z0, 0.75, rail)
            # lip that holds the door in the rail
            lx0, lx1 = (x1 - 0.2, x1 + 0.25) if sx < 0 else (x0 - 0.25, x0 + 0.2)
            slab(m, "n", lx0, lx1, FL - 0.1, rail_top, Z0 - 0.6, 0.15, rail)
    if not broken:
        # stop block at the top
        slab(m, "n", PX - DW / 2 - fr - 0.55, PX + DW / 2 + fr + 0.55, rail_top, rail_top + 0.35, Z0, 0.8, rail)
    # landing on two brackets
    land = planks("#9a6c40", 0.9, False, 0.66, 0.06)
    if not broken:
        m.box((PX - 2.2, FL - 0.45, ZT), (PX + 2.2, FL, Z0), {"up": land, "all": WOOD_D}, skip=())
        m.box((PX - 2.2, FL - 0.75, ZT - 0.25), (PX + 2.2, FL + 0.05, ZT), WOOD_D, skip=())
        for x in (PX - 1.7, PX + 1.7):
            knee(m, x, Z0, FL - 0.45, 1.3, "z", -1, WOOD_D, 0.35)
    # ramp: boards with cleats and edge strips; a leg halfway down
    ramp_m = planks("#9a6c40", 0.9, False, 0.66, 0.07)
    if not broken:
        ramp_box(m, PX - 1.9, PX + 1.9, -0.45, 0.0, 0.0, RAMP_L + 0.2, {"up": ramp_m, "all": WOOD_D})
        for sx in (-1, 1):
            ramp_box(m, PX + sx * 1.9 - 0.22, PX + sx * 1.9 + 0.22, 0.0, 0.32, 0.0, RAMP_L, WOOD_D)
        n = 7
        for k in range(n):
            a = 0.85 + k * (RAMP_L - 1.4) / (n - 1)
            ramp_box(m, PX - 1.55, PX + 1.55, 0.0, 0.26, a - 0.2, a + 0.2, planks("#6e4a2c", 0.5), skip=("down",))
        mid = RAMP_L * 0.55
        zc = ZT - mid * math.cos(math.radians(RAMP_DEG))
        yc = FL - mid * math.sin(math.radians(RAMP_DEG)) - 0.4
        m.box((PX - 1.5, 0, zc - 0.3), (PX + 1.5, 0.5, zc + 0.3), STONE_D)
        for sx in (-1, 1):
            m.box((PX + sx * 1.2 - 0.25, 0.5, zc - 0.25), (PX + sx * 1.2 + 0.25, yc, zc + 0.25), WOOD_D, skip=("down",))
        m.box((PX - 1.6, yc - 0.45, zc - 0.25), (PX + 1.6, yc, zc + 0.25), WOOD_D, skip=())
    else:
        # the ramp tore off and lies in the yard
        m.box((PX - 1.9, 0, ZB + 0.6), (PX + 1.9, 0.45, ZB + 0.6 + RAMP_L), {"up": ramp_m, "all": WOOD_D}, rot=("y", 22.5, (PX, 0, ZB + 5.8)), skip=())
        m.box((PX - 2.2, 0, ZT - 2.0), (PX + 2.2, 0.45, ZT), {"up": land, "all": WOOD_D}, rot=("x", 45, (PX, 0, ZT)), skip=())

    # --- front: window with shutters and flower box, sign, lantern ------------------------------
    wx = -4.6
    if not broken:
        win(m, "n", wx, FL + 4.3, Z0, 3.0, 2.6, False, TRIM, SHUTTER, sw=1.25)
        flowerbox(m, "n", wx, FL + 2.4, Z0, 4.2, seed=3)
        sb = (wx - 3.3, wx + 3.3, FL + 6.35, FL + 7.45)
        slab(m, "n", sb[0], sb[1], sb[2], sb[3], Z0, 0.25, {"north": sign_board("HEN HOUSE"), "all": planks("#e9dfc7", 0.6)}, hd=4)
        for x in (sb[0] + 0.5, sb[1] - 0.5):
            slab(m, "n", x - 0.12, x + 0.12, sb[2] + 0.35, sb[2] + 0.6, Z0 - 0.25, 0.08, IRON)
        lantern(m, X1 - 2.2, FL + 4.6, Z0, lit)
    else:
        win(m, "n", wx, FL + 4.3, Z0, 3.0, 2.6, False, TRIM, None)
        slab(m, "n", wx - 3.8, wx - 2.6, FL + 1.2, FL + 6.4, Z0, 0.3, planks(SHUTTER, 1.0, True))
        m.box((wx - 3.3, 0, -14.6), (wx + 3.3, 0.25, -13.5), {"up": sign_board("HEN HOUSE"), "all": planks("#e9dfc7", 0.6)}, rot=("y", -22.5, (wx, 0, -14.0)), skip=(), hd=4)

    # --- west end: farmer's door (Dutch door), steps, egg basket ---------------------------------
    dz = 0.8
    door_m = P(planks("#7a5230", 1.0, True, 0.7, 0.05), ov_draw(lambda d, c, i: (
        d.rectangle([0, c.ph // 2 - 1, c.pw - 1, c.ph // 2], fill=(58, 38, 24, 255)),
        d.line([(1, c.ph // 2 - 2), (c.pw - 2, 1)], fill=(70, 46, 28, 255), width=2),
        d.line([(1, c.ph - 2), (c.pw - 2, c.ph // 2 + 2)], fill=(70, 46, 28, 255), width=2),
        d.rectangle([0, 1, c.pw - 1, 2], fill=(70, 46, 28, 255)),
        d.rectangle([0, c.ph - 3, c.pw - 1, c.ph - 2], fill=(70, 46, 28, 255)))))
    if not broken:
        slab(m, "w", dz - 2.0, dz + 2.0, FL + 0.15, FL + 7.4, X0, 0.22, door_m)
        for yy in (FL + 1.4, FL + 6.0):
            slab(m, "w", dz + 0.2, dz + 2.0, yy, yy + 0.4, X0 - 0.22, 0.12, IRON)
        slab(m, "w", dz - 1.7, dz - 1.2, FL + 3.4, FL + 3.9, X0 - 0.22, 0.25, GOLD)
    else:
        slab(m, "w", dz - 2.0, dz + 2.0, FL + 0.15, FL + 7.4, X0, 0.05, DARK)
        m.box((X0 - 5.6, 0.0, dz - 2.0), (X0 - 1.6, 0.3, dz + 2.0), door_m, rot=("y", 22.5, (X0 - 3.6, 0, dz)), skip=())
    slab(m, "w", dz - 2.55, dz - 2.0, FL, FL + 7.95, X0, 0.4, TRIM_M)
    slab(m, "w", dz + 2.0, dz + 2.55, FL, FL + 7.95, X0, 0.4, TRIM_M)
    slab(m, "w", dz - 2.55, dz + 2.55, FL + 7.4, FL + 7.95, X0, 0.4, TRIM_M)
    m.box((X0 - 2.0, 0, dz - 2.4), (X0 - 0.3, 2.0, dz + 2.4), STONE_D)
    m.box((X0 - 1.0, 2.0, dz - 2.2), (X0 - 0.3, FL - 0.05, dz + 2.2), STONE_D, skip=("down",))
    if not broken:
        # wicker egg basket on a hook by the door
        bx, by, bz = X0 - 0.75, FL + 3.6, dz - 3.6
        m.box((X0 - 0.25, by + 1.6, bz - 0.1), (X0, by + 1.8, bz + 0.1), IRON, skip=())
        m.box((bx - 0.6, by, bz - 0.8), (bx + 0.6, by + 1.1, bz + 0.8), {"up": P(paint("#5a3b24"), orect("#f4efe2", 0.15, 0.2, 0.35, 0.3), orect("#d9b48a", 0.5, 0.55, 0.35, 0.3)), "all": P(burlap("#b0844a"), ov_stripe("#7a5230", 0.5, 0.4, False))}, skip=("down",))
        m.box((bx - 0.08, by + 1.1, bz - 0.7), (bx + 0.08, by + 1.75, bz + 0.7), WOOD_D, skip=())
        sack(m, X0 - 1.3, dz + 3.4, h=2.2, w=1.6, col="#d8c9a3")
    win(m, "w", -3.6, FL + 5.3, X0, 1.8, 2.2, False, TRIM, None) if False else None

    # --- east end: nest boxes with a hinged lid, EGGS sign ---------------------------------------
    nb_d = NB_D
    nb_lo, nb_hi = NB_LO, NB_HI
    nb_z0, nb_z1 = NB_Z0, NB_Z1
    nb_top = NB_TOP

    nbm = P(bnb(RED_C, 1.4), ov_mask(nb_keep))
    m.box((X1, nb_lo, nb_z0), (X1 + nb_d, nb_top, nb_z1), {"north": nbm, "south": nbm, "east": nbm, "all": red}, skip=("up", "west"))
    m.box((X1, nb_lo - 0.45, nb_z0 - 0.1), (X1 + nb_d + 0.12, nb_lo, nb_z1 + 0.1), TRIM_M, skip=())
    for zz in (nb_z0 + nb_d * 1.45, nb_z1 - nb_d * 1.45):
        slab(m, "e", zz - 0.2, zz + 0.2, nb_lo, nb_hi, X1 + nb_d, 0.15, TRIM_M)
    lid = {"up": shingles(ROOF_C, 1.0, 1.3, "bottom"), "all": WOOD}
    if not broken:
        m.box((X1 - 0.1, nb_top, nb_z0 - 0.3), (X1 + nb_d + 0.7, nb_top + 0.4, nb_z1 + 0.3), lid, rot=("z", 22.5, (X1, nb_top, 0)), skip=())
        for zz in (nb_z0 + 1.2, 0.0, nb_z1 - 1.2):
            m.box((X1 - 0.3, nb_top + 0.38, zz - 0.22), (X1 + 1.4, nb_top + 0.55, zz + 0.22), IRON, rot=("z", 22.5, (X1, nb_top, 0)), skip=())
        egg_tray(m)
        # EGGS sign with a slate tally board under it; the Core writes the eggs waiting in green on the slate
        # (buildings.yml coop counters.eggs, flat on TALLY facing +x).
        slab(m, "e", -1.9, 1.9, SIGN_Y0, SIGN_Y1, X1 + nb_d, 0.2, {"east": sign_board("EGGS"), "all": planks("#e9dfc7", 0.6)}, hd=4)
        slab(m, "e", -1.75, 1.75, TALLY_Y0, TALLY_Y1, X1 + nb_d, TALLY_T, {"east": slate_board(), "all": planks("#6b4a2a", 0.7)}, hd=4)
        for zz in (-1.0, 1.0):
            m.box((X1 + nb_d, TALLY_Y1 - 0.05, zz - 0.08), (X1 + nb_d + TALLY_T + 0.06, SIGN_Y0 + 0.05, zz + 0.08), IRON, skip=())
    else:
        m.box((X1 + 0.4, 0, -2.0), (X1 + 2.8 + 0.7, 0.4, 6.8), lid, rot=("y", -22.5, (X1 + 1.8, 0, 2.4)), skip=())
        for k in range(3):
            m.box((X1 + 0.3, nb_lo + 0.1, nb_z0 + 0.5 + k * 2.8), (X1 + 1.7, nb_lo + 0.8, nb_z0 + 2.2 + k * 2.8), STRAW, skip=())
    for zz in (nb_z0 + 0.8, nb_z1 - 0.8):
        knee(m, X1, zz, nb_lo - 0.45, 1.5, "x", 1, WOOD_D, 0.35)

    # --- back: window, gutter, downspout, rain barrel --------------------------------------------
    win(m, "s", -4.5, FL + 5.4, Z1, 2.6, 2.6, False, TRIM, SHUTTER if not broken else None, sw=1.1)
    vent = P(paint("#2a211a", noise=2), ov_draw(lambda d, c, i: [d.line([(0, y), (c.pw, y)], fill=(150, 156, 160, 255)) for y in range(1, c.ph, 3)]))
    slab(m, "s", 3.0, 6.6, FL + 4.4, FL + 6.4, Z1, 0.12, vent)
    slab(m, "s", 2.5, 7.1, FL + 6.4, FL + 6.9, Z1, 0.3, TRIM_M)
    slab(m, "s", 2.5, 7.1, FL + 3.9, FL + 4.4, Z1, 0.45, TRIM_M)
    galv = metal("#9aa3aa")
    if not broken:
        ge = Z1 + OV - 0.1
        m.box((X0 - 1.0, YE - OV - 0.8, ge - 0.1), (X1 + 1.0, YE - OV - 0.15, ge + 0.65), {"up": paint("#3d4448", noise=3), "all": galv}, skip=())
        m.box((7.4, 4.9, ge), (7.95, YE - OV - 0.6, ge + 0.55), galv, skip=())
        m.box((7.4, 4.5, ge - 0.55), (7.95, 5.05, ge + 0.55), galv, skip=())
    staves = P(planks("#7a5230", 0.7, True, 0.62, 0.06), ov_stripe("#3b3b40", 0.18, 0.35, False), ov_stripe("#3b3b40", 0.82, 0.35, False))
    cyl_y(m, 7.7, 0.0, Z1 + 1.9, 1.55, 4.3, {"up": paint("#3f5f6e", noise=4, grad=0.3), "all": staves})

    # --- roof, gables, barge boards, gable vents --------------------------------------------------
    shn = shingles(ROOF_C, 1.4, 1.8, "top", moss="#6b7a4a")
    shs = shingles(ROOF_C, 1.4, 1.8, "bottom", moss="#6b7a4a")
    ridge = planks("#3a363c", 1.0)
    rx0, rx1 = X0 - 1.1, X1 + 1.1
    if not broken:
        top = roof45x(m, rx0, rx1, 0.0, HS, YE, OV, 0.7, shn, shs, under, ridge)
        for side, xf in ((-1, X0), (1, X1)):
            gable_tri_x(m, xf, side, 0.0, HS, YE, bnb(RED_C))
            barge45x(m, rx0 if side < 0 else rx1, 0.0, HS, YE, OV, 0.7, TRIM_M, side)
            yv = YE + 2.3
            x0_, x1_ = (xf - 0.3, xf) if side < 0 else (xf, xf + 0.3)
            m.box((x0_, yv - 1.0, -1.1), (x1_, yv + 1.0, 1.1), {"east": louvers(), "west": louvers(), "all": TRIM_M}, skip=("down",), hd=4)
            x0_, x1_ = (xf - 0.45, xf - 0.3) if side < 0 else (xf + 0.3, xf + 0.45)
            m.box((x0_, yv + 1.0, -1.35), (x1_, yv + 1.25, 1.35), TRIM_M, skip=())
        # cupola with louvers, its own little roof and the vane post
        ct = top - 0.35
        cz = 1.7
        m.box((CUP_X - 1.7, ct - 2.0, -cz), (CUP_X + 1.7, ct + 2.4, cz), {"north": louvers(), "south": louvers(), "east": louvers(), "west": louvers(), "all": TRIM_M}, skip=("down", "up"), hd=4)
        m.box((CUP_X - 2.0, ct + 2.4, -cz - 0.3), (CUP_X + 2.0, ct + 2.75, cz + 0.3), TRIM_M, skip=())
        ctop = roof45x(m, CUP_X - 2.25, CUP_X + 2.25, 0.0, cz + 0.3, ct + 2.75, 0.45, 0.35, shn, shs, under, ridge, ext=0.2)
        for side, xf in ((-1, CUP_X - 2.0), (1, CUP_X + 2.0)):
            gable_tri_x(m, xf, side, 0.0, cz + 0.3, ct + 2.75, TRIM_M, thick=0.3)
        vy = ctop - 0.1
        m.box((CUP_X - 0.5, vy, -0.5), (CUP_X + 0.5, vy + 0.55, 0.5), IRON, skip=())
        m.box((CUP_X - 0.13, vy + 0.55, -0.13), (CUP_X + 0.13, vy + 4.3, 0.13), IRON, skip=())
        m.box((CUP_X - 2.1, vy + 1.75, -0.08), (CUP_X + 2.1, vy + 1.95, 0.08), IRON, skip=())
        m.box((CUP_X - 0.08, vy + 1.75, -2.1), (CUP_X + 0.08, vy + 1.95, 2.1), IRON, skip=())
        for (lx, lz, txt) in ((0, -2.5, "N"), (0, 2.5, "S"), (2.5, 0, "E"), (-2.5, 0, "W")):
            m.box((CUP_X + lx - 0.32, vy + 1.45, lz - 0.05), (CUP_X + lx + 0.32, vy + 2.25, lz + 0.05), P(paint("#2b2b30", noise=2), ov_text(txt, "#c9962f")), skip=("up", "down", "east", "west"), hd=4)
        m.box((CUP_X - 0.28, vy + 2.45, -0.28), (CUP_X + 0.28, vy + 3.0, 0.28), GOLD, skip=())
        global VANE_Y
        VANE_Y = vy + 3.6
    else:
        top = roof45x(m, rx0, rx1 - 5.5, 0.0, HS, YE, OV, 0.7, shn, shs, under, ridge, cap=False, parts=("s",), hole=(0.58, 0.42, 3.4, 2.6, 77))
        m.box((rx0 - 0.1, top - 1.2, -0.6), (rx1 - 8.5, top - 0.2, 0.6), ridge, skip=())
        gable_tri_x(m, X0, -1, 0.0, HS, YE, bnb(RED_C), mask_extra=jag_fn(33, 0.45, 1.0))
        barge45x(m, rx0, 0.0, HS, YE, OV, 0.7, TRIM_M, -1)
        c = math.sqrt(0.5)
        for xr in (X0 + 3.0, -2.0, 2.5):
            L = HS / c
            yc = YE + HS / 2 + 0.2
            m.box((xr - 0.3, yc - 0.3, -HS / 2 - L / 2), (xr + 0.3, yc + 0.3, -HS / 2 + L / 2), WOOD_D, rot=("x", 45, (xr, yc, -HS / 2)), skip=())
        # torn roof slope and the fallen cupola in the yard
        m.box((-12.6, 0.4, -15.2), (-3.0, 1.1, -9.6), {"up": shn, "all": under}, rot=("z", 22.5, (-7.8, 0.7, -12.4)), skip=())
        m.box((8.0, 0, -12.6), (12.4, 0.55, -8.8), {"up": shn, "all": under}, rot=("y", -22.5, (10.2, 0.3, -10.7)), skip=())
        m.box((-9.6, 0, 9.0), (-6.2, 3.2, 12.4), {"up": paint("#2a211a", noise=3), "down": paint("#2a211a", noise=3), "all": louvers()}, rot=("z", 45, (-7.9, 1.6, 10.7)), skip=(), hd=4)
        m.box((-10.3, 2.6, 8.4), (-5.5, 3.0, 13.0), {"up": shingles(ROOF_C, 1.0, 1.3, "bottom"), "all": TRIM_M}, rot=("z", 45, (-7.9, 1.6, 10.7)), skip=())
        m.box((1.0, 0.1, 8.0), (5.2, 0.4, 8.4), IRON, rot=("y", 22.5, (3.1, 0.2, 8.2)), skip=())
        rs = sprite(rooster_draw)
        m.box((4.4, 0.0, 9.2), (8.2, 0.25, 12.2), {"up": rs, "all": rs}, skip=("north", "south", "east", "west", "down"), hd=4)
        plank_debris(m, [(-5.0, -10.6, 5.0, "y", 22.5, 0.0), (6.0, 10.4, 4.4, "y", -45, 0.0), (-11.6, 6.0, 4.2, "y", 45, 0.0),
                         (1.0, -9.6, 3.6, "y", -22.5, 0.5), (11.6, -4.0, 4.0, "y", 22.5, 0.0), (-8.6, 10.6, 3.4, "y", 0, 0.0),
                         (-1.0, 1.0, 6.0, "z", 22.5, YE - 2.4)], 5, [WOOD, bnb(RED_C), WOOD_D, TRIM_M])
        rubble(m, -1.0, -11.4, 6, 6.5, 19, [STONE, paint("#4f4b52", noise=6), WOOD_D], 0.8)
        rubble(m, 9.0, 9.4, 3, 1.6, 20, [STONE_D, WOOD], 0.7)
        # the pop door lies on the ground
        m.box((PX - 2.4, 0, -12.4), (PX + 2.4, 0.3, -7.6), P(planks("#8a6038", 0.8, True), ov_draw(lambda d, c, i: d.line([(1, c.ph - 2), (c.pw - 2, 1)], fill=(94, 63, 38, 255), width=2))), rot=("y", 22.5, (PX, 0, -10.0)), skip=())
    return m


VANE_Y = 0.0


def nb_keep(face, u, v, w, h):
    """Mask for the nest box sides: the top edge slopes down 22.5 degrees from the wall (NB_TOP) to the front (NB_HI)."""
    hb = h - v
    if face == "east":
        return hb <= (NB_HI - NB_LO)
    if face == "north":
        xo = w - u
    elif face == "south":
        xo = u
    else:
        return True
    return hb <= (NB_TOP - NB_LO) - xo * math.tan(math.radians(22.5)) + 0.05


def egg_tray(m):
    """Roll-away tray: the nest floors tip forward, eggs roll out through a slot under each nest into a padded tray."""
    x0, x1, fl = TRAY_X0, TRAY_X1, TRAY_FLOOR
    tw = planks("#7a5230", 0.6)
    # a dark slot along the bottom of each nest's front, with a felt flap half over it
    for zc in NESTS:
        m.box((X1 + NB_D, NB_LO + 0.02, zc - 1.2), (X1 + NB_D + 0.04, NB_LO + 0.62, zc + 1.2), paint("#1d1611", noise=2), skip=("down", "up", "north", "south", "west"))
        m.box((X1 + NB_D + 0.04, NB_LO + 0.32, zc - 1.15), (X1 + NB_D + 0.08, NB_LO + 0.62, zc + 1.15), paint("#3b4a3e", noise=4), skip=("down", "west"))
    # tray: base, straw padding, front lip, end boards
    m.box((x0, fl - 0.35, NB_Z0 - 0.05), (x1, fl - 0.04, NB_Z1 + 0.05), tw, skip=())
    m.box((x0, fl - 0.04, NB_Z0 + 0.1), (x1 - 0.2, fl, NB_Z1 - 0.1), {"up": straw("#d6b458"), "all": straw("#c9a648")}, skip=("down",), hd=2)
    # a low lip, so most of each egg shows over it
    m.box((x1 - 0.2, fl - 0.04, NB_Z0 - 0.05), (x1, fl + TRAY_LIP, NB_Z1 + 0.05), tw, skip=("down",))
    for z0_, z1_ in ((NB_Z0 - 0.05, NB_Z0 + 0.1), (NB_Z1 - 0.1, NB_Z1 + 0.05)):
        m.box((x0, fl - 0.04, z0_), (x1 - 0.2, fl + TRAY_LIP, z1_), tw, skip=("down",))
    # iron brackets under it, back to the wall
    for zz in (NB_Z0 + 0.9, NB_Z1 - 0.9):
        m.box((X1 + NB_D - 0.1, fl - 0.45, zz - 0.1), (x1 - 0.25, fl - 0.35, zz + 0.1), IRON, skip=())
        m.box((X1 + NB_D + 0.12, fl - 1.5, zz - 0.1), (X1 + NB_D + 0.24, fl - 0.35, zz + 0.1), IRON, rot=("z", -45.0, (X1 + NB_D + 0.18, fl - 0.4, zz)), skip=())


EGG_SHADES = ["#ece7dc", "#f0ece3", "#e8e2d5", "#eeeae1", "#e9e4d8", "#f1eee6", "#e6dfd1", "#edeae2"]
EGG_R = 0.26                  # widest radius of an egg standing on its broad end
EGG_LOW, EGG_HIGH = 0.30, 0.43   # its widest point is EGG_LOW above the bottom; the tip EGG_HIGH above that
# Bands round the egg's outline in degrees (-90 bottom, 0 widest, 90 tip): equal 15 degree steps, so the layers are
# thin where the shell curves most and the steps between them stay small; the bottom band sits hidden in the straw.
EGG_BANDS = ((-90, -60), (-60, -45), (-45, -30), (-30, -15), (-15, 15), (15, 30), (30, 45), (45, 60), (60, 75), (75, 90))


def egg_layers():
    """(y0, y1, radius, shade) from the straw up: half an ellipse EGG_LOW tall below the widest point and a longer one
    EGG_HIGH tall above it (the narrow end). shade runs from a little darker low down to lighter near the tip."""
    def y_at(deg):
        return EGG_LOW + (EGG_LOW if deg < 0 else EGG_HIGH) * math.sin(math.radians(deg))
    out = []
    top = EGG_LOW + EGG_HIGH
    for d0, d1 in EGG_BANDS:
        if d0 == -90:
            r = EGG_R * math.cos(math.radians(d1)) * 0.95
        else:
            mid = 0.0 if d0 < 0 < d1 else (d0 + d1) / 2
            r = EGG_R * math.cos(math.radians(mid))
        y0, y1 = y_at(d0) - (0.02 if d0 == -90 else 0.0), y_at(d1) + (0.005 if d1 == 90 else 0.0)
        out.append((y0, y1, r, 0.92 + 0.12 * ((y0 + y1) / 2 / top)))
    return out


def egg_spots():
    """Where eggs 1..15 stand (x, z, size): they roll out under the three nests (middle, left, right) and settle against
    the tray's front lip first, eight along it, then seven in a second row set between those."""
    lip = TRAY_X1 - 0.2
    front_x = lip - 0.03 - EGG_R
    back_x = front_x - 2 * EGG_R - 0.06
    p = 1.04
    front = (0.5, -2.5, 2.5, -0.5, -3.5, 3.5, -1.5, 1.5)
    back = (0.0, -3.0, 3.0, -1.0, 1.0, -2.0, 2.0)
    r = random.Random(3307)
    out = []
    for x, row in ((front_x, front), (back_x, back)):
        for k in row:
            out.append((x + r.uniform(-0.03, 0.02), k * p + r.uniform(-0.06, 0.06), r.uniform(0.93, 1.03)))
    return out


def shell(col, seed, shade=1.0):
    """White shell: soft light from above, a brighter crown, no hard box edges, a few faint chalky flecks. shade dims
    the lower layers a little and lifts the upper ones, so the egg reads round under Minecraft's flat face light."""
    c = rgb(col)

    def f(ctx):
        r = random.Random(f"egg{seed}{ctx.face}{ctx.pw}x{ctx.ph}{shade:.3f}")
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                if ctx.face == "up":
                    d = math.hypot((x + 0.5) / ctx.pw - 0.5, (y + 0.5) / ctx.ph - 0.5)
                    k = 1.02 + 0.05 * max(0.0, 1 - 2.2 * d)
                elif ctx.face == "down":
                    k = 0.9
                else:
                    k = 1.0 + 0.03 * (1 - 2 * (y + 0.5) / ctx.ph)
                k *= shade
                n = r.uniform(-2.0, 2.0)
                if r.random() < 0.04:
                    k *= 0.96
                px[x, y] = (clamp(c[0] * k + n), clamp(c[1] * k + n), clamp(c[2] * k * 0.995 + n), 255)
        return img

    return f


def egg(m, x, y, z, col, seed, size=1.0):
    """A white egg standing on its broad end, from thin octagonal layers that follow a smooth egg outline (egg_layers):
    round at the bottom, swelling to EGG_R low down, tapering to a small cap. A layer wider than the one under it keeps
    its underside, so the egg looks whole from low down too."""
    layers = egg_layers()
    for j, (y0, y1, r, shade) in enumerate(layers):
        sh = shell(col, seed, shade)
        y0, y1, r = y + y0 * size, y + y1 * size, r * size
        wider = j > 0 and r > layers[j - 1][2] * size
        if r > 0.07:
            k = 0.4142 * r
            boxes = ((r, k, 0), (k, r, 0), (r, k, 45), (k, r, 45))
        else:
            boxes = ((0.85 * r, 0.85 * r, 0),)
        for i, (ax, bz, rot) in enumerate(boxes):
            e = 0.003 * i
            m.box((x - ax, y0 + e, z - bz), (x + ax, y1 - e, z + bz), sh, rot=("y", rot, (x, y, z)) if rot else None,
                  skip=() if wider else ("down",), hd=4)


def eggs(n):
    m = M(f"part_coop_eggs_{n}", 9390 + n)
    for i, (x, z, size) in enumerate(egg_spots()[:n]):
        egg(m, x, TRAY_FLOOR, z, EGG_SHADES[i % len(EGG_SHADES)], i, size)
    return m


def feed(k):
    """Grain in the yard trough, k = 1 (a quarter) .. 4 (heaped); drawn round the yard origin like coop_yard."""
    m = Shift(f"part_coop_feed_{k}", 9400 + k, 0.0, 0.0, YARD_Z)
    tx, tz = TROUGH
    top = TROUGH_LEVELS[k]
    g = {"up": grain(), "all": grain("#c9a23e")}
    m.box((tx - 2.35, 0.45, tz - 0.55), (tx + 2.35, top, tz + 0.55), g, skip=("down",), hd=2)
    if k == 4:
        m.box((tx - 1.7, top, tz - 0.4), (tx + 1.7, top + 0.14, tz + 0.4), g, skip=("down",), hd=2)
        m.box((tx - 0.9, top + 0.14, tz - 0.25), (tx + 0.9, top + 0.24, tz + 0.25), g, skip=("down",), hd=2)
    if k >= 3:
        r = random.Random(41 + k)
        for _ in range(4 + 2 * k):
            x = tx + r.uniform(-2.5, 2.5)
            z = tz + r.choice((-1, 1)) * r.uniform(0.6, 0.75)
            m.box((x - 0.1, 1.3, z - 0.08), (x + 0.1, 1.36, z + 0.08), paint("#e0b84a", noise=8), skip=("down",))
    return m


def wicker(color="#c8995a"):
    """Basket weave: short over-under strands in two tans with dark gaps."""
    def f(ctx):
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        c = rgb(color)
        cell = max(2, int(round(ctx.pw / max(1.0, ctx.w / 0.35))))
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                bx, by = x // cell, y // cell
                over = (bx + by) % 2 == 0
                u = (x % cell) / cell if over else (y % cell) / cell
                k = 0.82 + 0.3 * math.sin(math.pi * u) + ctx.rng.uniform(-0.05, 0.05)
                if not over:
                    k *= 0.88
                if (x % cell == 0 and not over) or (y % cell == 0 and over):
                    k *= 0.6
                px[x, y] = (clamp(c[0] * k), clamp(c[1] * k), clamp(c[2] * k), 255)
        return img

    return f


def chute():
    """Level 2: the egg chute. Short level runs stepping down (a slope Minecraft models cannot rotate to), side
    boards, posts underneath, then the wicker basket by the gate it drops the eggs into."""
    m = Shift("part_coop_chute", 9420, 0.0, 0.0, YARD_Z)
    board = planks("#8a6038", 0.8)
    floor = planks("#a77a48", 0.6)
    post = {"up": paint("#4e3420"), "all": POST_M}
    x0, x1 = CHUTE_X - 0.65, CHUTE_X + 0.65
    za, zc = NB_Z0 - 0.05, CHUTE_Z
    ya, yc, ye = CHUTE_Y
    # down the east side
    n = 9
    for i in range(n):
        z_hi = za + (zc + 0.65 - za) * i / n
        z_lo = za + (zc + 0.65 - za) * (i + 1) / n
        y = ya + (yc - ya) * (i + 0.5) / n
        m.box((x0, y - 0.2, z_lo), (x1, y, z_hi), {"up": floor, "all": board}, skip=())
        for xs in ((x0, x0 + 0.15), (x1 - 0.15, x1)):
            m.box((xs[0], y, z_lo), (xs[1], y + 0.55, z_hi), board, skip=("down",))
    # the corner box, closed on the outside
    m.box((x0, yc - 0.2, zc - 0.65), (x1, yc, zc + 0.65), {"up": floor, "all": board}, skip=())
    m.box((x1 - 0.15, yc, zc - 0.65), (x1, yc + 0.55, zc + 0.65), board, skip=("down",))
    m.box((x0, yc, zc - 0.65), (x1, yc + 0.55, zc - 0.5), board, skip=("down",))
    # west along the front to the basket
    n = 3
    for i in range(n):
        xa = x0 + (CHUTE_END_X - x0) * i / n
        xb = x0 + (CHUTE_END_X - x0) * (i + 1) / n
        y = yc + (ye - yc) * (i + 0.5) / n
        m.box((xb, y - 0.2, zc - 0.65), (xa, y, zc + 0.65), {"up": floor, "all": board}, skip=())
        for zs in ((zc - 0.65, zc - 0.5), (zc + 0.5, zc + 0.65)):
            m.box((xb, y, zs[0]), (xa, y + 0.55, zs[1]), board, skip=("down",))
    # posts under it, with a little cross bar on each
    for (px_, pz, top) in ((CHUTE_X, -9.0, None), (CHUTE_X, -15.5, None), (CHUTE_X, -22.0, None), (CHUTE_X, -28.0, None),
                           (CHUTE_X, zc, yc), (8.4, zc, None), (5.0, zc, None)):
        if top is None:
            if px_ == CHUTE_X:
                t = (pz - za) / (zc + 0.65 - za)
                top = ya + (yc - ya) * t
            else:
                t = (x0 - px_) / (x0 - CHUTE_END_X)
                top = yc + (ye - yc) * t
        m.box((px_ - 0.22, 0.0, pz - 0.22), (px_ + 0.22, top - 0.2, pz + 0.22), post, skip=("down",))
    # the basket: wicker walls, a straw lining and a handle over it (along z, clear of the chute's end)
    bx, bz = BASKET
    wk = wicker()
    rim = wicker("#b5844a")
    h = 1.2
    m.box((bx - 1.2, 0.0, bz - 1.2), (bx + 1.2, BASKET_IN, bz + 1.2), {"up": straw("#d8b850"), "all": wk}, skip=("down",), hd=2)
    for (a, b) in (((bx - 1.2, bz - 1.2), (bx + 1.2, bz - 1.0)), ((bx - 1.2, bz + 1.0), (bx + 1.2, bz + 1.2)),
                   ((bx - 1.2, bz - 1.0), (bx - 1.0, bz + 1.0)), ((bx + 1.0, bz - 1.0), (bx + 1.2, bz + 1.0))):
        m.box((a[0], BASKET_IN, a[1]), (b[0], BASKET_H, b[1]), wk, skip=("down",), hd=2)
    for (a, b) in (((bx - 1.28, bz - 1.28), (bx + 1.28, bz - 1.05)), ((bx - 1.28, bz + 1.05), (bx + 1.28, bz + 1.28)),
                   ((bx - 1.28, bz - 1.05), (bx - 1.05, bz + 1.05)), ((bx + 1.05, bz - 1.05), (bx + 1.28, bz + 1.05))):
        m.box((a[0], BASKET_H - 0.05, a[1]), (b[0], BASKET_H + 0.15, b[1]), rim, skip=(), hd=2)
    for zz in (bz - 1.15, bz + 1.0):
        m.box((bx - 0.12, BASKET_H, zz), (bx + 0.12, BASKET_H + 1.3, zz + 0.15), rim, skip=("down",))
    m.box((bx - 0.12, BASKET_H + 1.3, bz - 1.15), (bx + 0.12, BASKET_H + 1.48, bz + 1.15), rim, skip=())
    return m


def small_egg(m, x, y, z, col, seed, size=1.0):
    """A plainer egg (three layers) for the basket, where up to 25 of them sit together."""
    for j, (y0, y1, r, shade) in enumerate(((0.0, 0.16, 0.21, 0.94), (0.16, 0.42, 0.26, 1.0), (0.42, 0.62, 0.18, 1.05))):
        sh = shell(col, seed, shade)
        y0, y1, r = y + y0 * size, y + y1 * size, r * size
        k = 0.4142 * r
        for i, (ax, bz, rot) in enumerate(((r, k, 0), (k, r, 0))):
            e = 0.003 * i
            m.box((x - ax, y0 + e, z - bz), (x + ax, y1 - e, z + bz), sh, rot=("y", 22.5, (x, y, z)) if j == 1 else None,
                  skip=("down",) if j else (), hd=4)


def basket_spots():
    """Where the basket's eggs sit, in the order they arrive: a 4 x 4 bed on the straw, then 9 on top between them."""
    bx, bz = BASKET
    r = random.Random(5150)
    bed = [(bx - 0.75 + 0.5 * i, BASKET_IN, bz - 0.75 + 0.5 * j) for i in range(4) for j in range(4)]
    r.shuffle(bed)
    top = [(bx - 0.5 + 0.5 * i, BASKET_IN + 0.33, bz - 0.5 + 0.5 * j) for i in range(3) for j in range(3)]
    r.shuffle(top)
    return [(x + r.uniform(-0.04, 0.04), y, z + r.uniform(-0.04, 0.04), r.uniform(0.92, 1.02)) for (x, y, z) in bed + top]


def basket_eggs(k):
    """Eggs in the basket, k = 1 (a few) .. 10 (heaped): 25 * k / 10 of them."""
    m = Shift(f"part_coop_basket_eggs_{k}", 9430 + k, 0.0, 0.0, YARD_Z)
    spots = basket_spots()
    for i, (x, y, z, size) in enumerate(spots[:round(len(spots) * k / 10)]):
        small_egg(m, x, y, z, EGG_SHADES[i % len(EGG_SHADES)], 100 + i, size)
    return m


def hopper():
    """Level 3: a seed hopper on four legs over the trough's east end, a spout down into the trough, a window that
    shows the grain, a lid with a handle; drawn round the yard origin like coop_yard."""
    m = Shift("part_coop_hopper", 9445, 0.0, 0.0, YARD_Z)
    (x0, x1), (z0, z1), (y0, y1) = HOPPER_X, HOPPER_Z, HOPPER_Y
    body = planks("#9a6a3e", 0.7)
    frame = planks("#6e4a2c", 0.8)
    legs = {"up": paint("#4e3420"), "all": POST_M}
    for lx in (x0 + 0.15, x1 - 0.15):
        for lz in (z0 + 0.1, z1 - 0.1):
            m.box((lx - 0.15, 0.1, lz - 0.15), (lx + 0.15, y0, lz + 0.15), legs, skip=("down",))
    # bottom tray, body, corner frames
    m.box((x0, y0, z0), (x1, y0 + 0.25, z1), frame, skip=())
    m.box((x0 + 0.1, y0 + 0.25, z0 + 0.1), (x1 - 0.1, y1, z1 - 0.1), body, skip=("down",))
    for cx in (x0, x1 - 0.25):
        for cz in (z0, z1 - 0.25):
            m.box((cx, y0 + 0.25, cz), (cx + 0.25, y1, cz + 0.25), frame, skip=("down",))
    # windows on the long sides, showing the grain inside
    for zf, zb in ((z0 - 0.02, z0 + 0.1), (z1 - 0.1, z1 + 0.02)):
        m.box((x0 + 0.5, y0 + 0.7, zf), (x1 - 0.5, y1 - 0.7, zb), {"north": grain(), "south": grain(), "all": grain()}, skip=("up", "down", "east", "west"), hd=2)
        m.box((x0 + 0.4, y0 + 0.6, zf - 0.03), (x1 - 0.4, y0 + 0.7, zb + 0.03), frame, skip=())
        m.box((x0 + 0.4, y1 - 0.7, zf - 0.03), (x1 - 0.4, y1 - 0.6, zb + 0.03), frame, skip=())
    # lid with an overhang and a handle
    m.box((x0 - 0.15, y1, z0 - 0.15), (x1 + 0.15, y1 + 0.25, z1 + 0.15), {"up": planks("#7a5230", 0.8), "all": frame}, skip=())
    m.box(((x0 + x1) / 2 - 0.5, y1 + 0.25, (z0 + z1) / 2 - 0.1), ((x0 + x1) / 2 + 0.5, y1 + 0.45, (z0 + z1) / 2 + 0.1), IRON, skip=("down",))
    # spout down into the trough, with a little grain falling out of it
    s = HOPPER_SPOUT
    tz = TROUGH[1]
    m.box((s - 0.25, 1.45, tz - 0.25), (s + 0.25, y0, tz + 0.25), frame, skip=())
    m.box((s - 0.15, 1.2, tz - 0.15), (s + 0.15, 1.45, tz + 0.15), grain(), skip=(), hd=2)
    return m


def popdoor():
    """Sliding pop door (drawn where it sits closed; the SLIDE part lifts it by POP_SLIDE)."""
    m = M("part_coop_popdoor", 9341)
    w0, w1 = PX - DW / 2 - 0.35, PX + DW / 2 + 0.35
    face = P(planks("#9a6c40", 0.85, True, 0.66, 0.06), ov_draw(lambda d, c, i: (
        d.rectangle([0, 0, c.pw - 1, 2], fill=(94, 63, 38, 255)),
        d.rectangle([0, c.ph - 3, c.pw - 1, c.ph - 1], fill=(94, 63, 38, 255)),
        d.line([(2, c.ph - 4), (c.pw - 3, 3)], fill=(94, 63, 38, 255), width=2))))
    m.box((w0, FL, Z0 - 0.5), (w1, FL + DH + 0.35, Z0 - 0.22), {"north": face, "south": face, "all": WOOD_D}, skip=(), hd=2)
    m.box((w0, FL, Z0 - 0.56), (w1, FL + 0.3, Z0 - 0.16), metal("#7d8288"), skip=())
    m.box((PX - 0.35, FL + DH + 0.35, Z0 - 0.42), (PX + 0.35, FL + DH + 0.85, Z0 - 0.3), IRON, skip=())
    m.box((PX - 0.12, FL + DH + 0.85, Z0 - 0.4), (PX + 0.12, FL + DH + 1.05, Z0 - 0.32), IRON, skip=())
    return m


GATE_W = GATE[1] - GATE[0] - 0.9


def gate():
    """Yard gate, hinge at the origin, leaf along +x (the Core swings it about y)."""
    m = M("part_coop_gate", 9351)
    w = GATE_W
    frame = CEDAR
    wire = hexwire()
    h0, h1 = 0.4, 4.7
    m.box((0.0, h0, -0.2), (0.45, h1, 0.2), frame, skip=())
    m.box((w - 0.45, h0, -0.2), (w, h1, 0.2), frame, skip=())
    m.box((0.0, h1 - 0.45, -0.2), (w, h1, 0.2), frame, skip=())
    m.box((0.0, h0, -0.2), (w, h0 + 0.45, 0.2), frame, skip=())
    m.box((0.0, (h0 + h1) / 2 - 0.2, -0.18), (w, (h0 + h1) / 2 + 0.2, 0.18), frame, skip=())
    L = math.hypot(w - 0.9, (h1 - h0) / 2 - 0.65)
    m.box((w / 2 - L / 2, h0 + 1.15 - 0.17, -0.15), (w / 2 + L / 2, h0 + 1.15 + 0.17, 0.15), frame, rot=("z", 45, (w / 2, h0 + 1.15, 0)), skip=())
    m.box((0.45, h0 + 0.45, -0.02), (w - 0.45, h1 - 0.45, 0.02), {"north": wire, "south": wire, "all": wire}, skip=("up", "down", "east", "west"), hd=3)
    for y in (h0 + 0.6, h1 - 1.0):
        m.box((-0.15, y, -0.28), (1.3, y + 0.32, 0.28), IRON, skip=())
    m.box((w - 0.9, (h0 + h1) / 2 + 0.25, -0.35), (w + 0.25, (h0 + h1) / 2 + 0.55, 0.35), IRON, skip=())
    return m


def vane():
    """Rooster of the weathervane (turns about y at the origin)."""
    m = M("part_coop_vane", 9361)
    m.box((-2.0, 0.0, -0.09), (2.0, 0.22, 0.09), IRON, skip=())
    m.box((1.7, -0.35, -0.08), (2.4, 0.55, 0.08), IRON, skip=())
    m.box((-2.5, -0.25, -0.08), (-1.9, 0.45, 0.08), IRON, rot=("z", 45, (-2.2, 0.1, 0)), skip=())
    rs = sprite(rooster_draw)
    m.box((-2.2, 0.35, -0.07), (2.2, 3.8, 0.07), {"north": rs, "south": rs, "all": rs}, skip=("up", "down", "east", "west"), hd=4)
    return m


# --------------------------------------------------------------------------------------------
# Yard
# --------------------------------------------------------------------------------------------

def fence_run(m, x0, z0, x1, z1, posts, broken_segs=(), skip_segs=()):
    """Posts at the given fractions along the run, rails, kick board and wire between them."""
    H = 5.0
    wire = hexwire()
    pts = [(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t) for t in posts]
    for i, (px, pz) in enumerate(pts):
        m.box((px - 0.45, 0, pz - 0.45), (px + 0.45, H + 0.3, pz + 0.45), {"up": paint("#4e3420"), "all": POST_M}, skip=("down",))
        m.box((px - 0.6, H + 0.3, pz - 0.6), (px + 0.6, H + 0.55, pz + 0.6), paint("#5a3b24", noise=4), skip=("down",))
        m.box((px - 0.3, H + 0.55, pz - 0.3), (px + 0.3, H + 0.75, pz + 0.3), paint("#4e3420", noise=4), skip=("down",))
    for i in range(len(pts) - 1):
        if i in skip_segs:
            continue
        (ax, az), (bx, bz) = pts[i], pts[i + 1]
        along_x = abs(bx - ax) > abs(bz - az)
        if i in broken_segs:
            # the whole panel knocked flat into the yard
            if along_x:
                lo, hi = sorted((ax, bx))
                m.box((lo + 0.5, 0.05, az), (hi - 0.5, 0.4, az + H - 0.6), {"up": P(CEDAR, ov_mask(lambda f, u, v, w, h: v < 0.6 or v > h - 1.0 or u < 0.5 or u > w - 0.5)), "all": CEDAR}, skip=("down",))
                m.box((lo + 0.5, 0.2, az + 0.6), (hi - 0.5, 0.24, az + H - 1.0), {"up": wire, "down": wire, "all": wire}, skip=("north", "south", "east", "west"))
            continue
        if along_x:
            lo, hi = sorted((ax, bx))
            lo += 0.45
            hi -= 0.45
            m.box((lo, H - 0.55, az - 0.22), (hi, H, az + 0.22), CEDAR, skip=())
            m.box((lo, 0.0, az - 0.15), (hi, 1.1, az + 0.15), planks("#7a5230", 0.55), skip=("down",))
            m.box((lo, 1.1, az - 0.02), (hi, H - 0.55, az + 0.02), {"north": wire, "south": wire, "all": wire}, skip=("up", "down", "east", "west"), hd=3)
        else:
            lo, hi = sorted((az, bz))
            lo += 0.45
            hi -= 0.45
            m.box((ax - 0.22, H - 0.55, lo), (ax + 0.22, H, hi), CEDAR, skip=())
            m.box((ax - 0.15, 0.0, lo), (ax + 0.15, 1.1, hi), planks("#7a5230", 0.55), skip=("down",))
            m.box((ax - 0.02, 1.1, lo), (ax + 0.02, H - 0.55, hi), {"east": wire, "west": wire, "all": wire}, skip=("up", "down", "north", "south"), hd=3)


def yard(state="normal"):
    broken = state == "broken"
    m = Shift("coop_yard" + ("_broken" if broken else ""), 9371 + (5 if broken else 0), 0.0, 0.0, YARD_Z)
    r = random.Random(23)
    # dirt floor, a little above the ground so it never flickers with the grass
    m.box((-FX + 0.45, 0.0, FZ + 0.45), (FX - 0.45, 0.1, Z0 - 0.35), {"up": yard_floor(), "all": paint("#6b5030")}, skip=("down",), hd=2)

    # fence: front with the gate gap, both sides up to the hen house
    zf = Z0 - 0.75
    side = [0.0] + [k / 6 for k in range(1, 6)] + [1.0]
    fence_run(m, -FX, FZ, -FX, zf, side, broken_segs=(2,) if broken else ())
    fence_run(m, FX, FZ, FX, zf, side)
    gx0, gx1 = GATE
    front = [-FX, -7.0, gx0, gx1, 3.5, 7.0, FX]
    t = [(x + FX) / (2 * FX) for x in front]
    fence_run(m, -FX, FZ, FX, FZ, t, broken_segs=(4,) if broken else (), skip_segs=(2,))
    # latch post keeper and a worn path through the gate
    m.box((gx1 - 0.65, 2.4, FZ - 0.3), (gx1 - 0.45, 2.9, FZ + 0.3), IRON, skip=())
    gx_mid = (gx0 + gx1) / 2
    for i in range(4):
        t = (i + 0.6) / 4.6
        x = gx_mid + (PX - gx_mid) * t
        z = FZ + 1.6 + (ZB - 2.6 - FZ - 1.6) * t
        m.box((x - 0.9, 0.1, z - 0.75), (x + 0.9, 0.24, z + 0.75), fieldstone("#8f8a80", "#6a655c", 0.75, 0.9), rot=("y", 22.5, (x, 0.1, z)) if i % 2 else None)

    # waterer on a paver
    wx, wz = 6.6, -11.4
    m.box((wx - 1.7, 0.1, wz - 1.7), (wx + 1.7, 0.4, wz + 1.7), STONE)
    galv = metal("#a7afb5")
    if not broken:
        cyl_y(m, wx, 0.4, wz, 1.35, 0.5, {"up": paint("#4f86b0", noise=5, grad=0.3), "all": galv})
        cyl_y(m, wx, 0.9, wz, 0.9, 2.3, {"all": galv})
        cyl_y(m, wx, 3.2, wz, 0.55, 0.45, {"all": galv})
        m.box((wx - 0.12, 3.65, wz - 0.75), (wx + 0.12, 3.85, wz + 0.75), IRON, skip=())
        for sz in (-1, 1):
            m.box((wx - 0.12, 3.3, wz + sz * 0.75 - 0.1), (wx + 0.12, 3.85, wz + sz * 0.75 + 0.1), IRON, skip=())
    else:
        m.box((wx - 1.4, 0.1, wz - 3.6), (wx + 1.4, 2.0, wz - 1.4), galv, rot=("x", 45, (wx, 1.0, wz - 2.5)), skip=())
        m.box((wx - 2.0, 0.1, wz - 1.5), (wx + 2.2, 0.16, wz + 1.0), paint("#4f86b0", noise=5, grad=0.2), skip=("down",))

    # feed trough (empty: part_coop_feed_N fills it) with an anti-roost roller, grain spilled around it
    tx, tz = TROUGH
    if not broken:
        tw = planks("#8a6038", 0.8)
        m.box((tx - 2.6, 0.1, tz - 0.8), (tx + 2.6, 0.45, tz + 0.8), {"up": planks("#4a3220", 0.8), "all": tw}, skip=("down",))
        for z0_, z1_ in ((tz - 0.8, tz - 0.55), (tz + 0.55, tz + 0.8)):
            m.box((tx - 2.6, 0.45, z0_), (tx + 2.6, 1.3, z1_), tw, skip=("down",))
        for x0_, x1_ in ((tx - 2.6, tx - 2.35), (tx + 2.35, tx + 2.6)):
            m.box((x0_, 0.45, tz - 0.55), (x1_, 1.3, tz + 0.55), tw, skip=("down",))
        for sx in (-1, 1):
            m.box((tx + sx * 2.6 - 0.25, 0.1, tz - 1.0), (tx + sx * 2.6 + 0.25, 2.4, tz + 1.0), WOOD_D, skip=("down",))
        cyl_x(m, tx, 2.0, tz, 0.28, 5.2, {"all": planks("#c9a06a", 0.4)})
    else:
        m.box((tx - 2.6, 0.1, tz - 0.8), (tx + 2.6, 1.3, tz + 0.8), {"up": planks("#8a6038", 0.8), "all": planks("#8a6038", 0.8)}, rot=("y", 22.5, (tx, 0, tz)), skip=("down",))
        m.box((tx - 3.2, 0.1, tz + 1.2), (tx + 1.4, 0.16, tz + 3.0), grain(), skip=("down",))
    for _ in range(14):
        x, z = tx + r.uniform(-3.4, 3.4), tz + r.uniform(-2.2, 2.2)
        if abs(x - tx) < 2.7 and abs(z - tz) < 1.0:
            continue
        m.box((x - 0.12, 0.1, z - 0.12), (x + 0.12, 0.2, z + 0.12), paint("#e0b84a", noise=8), skip=("down",))

    # dust bath
    dx_, dz_ = 5.6, -24.6
    m.box((dx_ - 2.2, 0.1, dz_ - 2.2), (dx_ + 2.2, 0.5, dz_ + 2.2), {"up": sand(), "all": paint("#8a7652")}, skip=("down",), hd=2)
    for (a0, a1, b0, b1) in ((-2.4, 2.4, -2.4, -2.0), (-2.4, 2.4, 2.0, 2.4), (-2.4, -2.0, -2.0, 2.0), (2.0, 2.4, -2.0, 2.0)):
        m.box((dx_ + a0, 0.1, dz_ + b0), (dx_ + a1, 0.95, dz_ + b1), planks("#7a5230", 0.6), skip=("down",))

    # A-frame perch from branches
    ax_, az_ = -5.8, -24.0
    if not broken:
        L = 4.6
        spread = L * math.sin(math.radians(22.5))
        for zz in (az_ - 2.4, az_ + 2.4):
            for sx in (-1, 1):
                m.box((ax_ + sx * spread - 0.22, 0.0, zz - 0.22), (ax_ + sx * spread + 0.22, L, zz + 0.22), LOG, rot=("z", -22.5 * sx, (ax_ + sx * spread, 0.0, zz)), skip=())
        t22 = math.tan(math.radians(22.5))
        for (h, sx) in ((1.3, -1), (2.6, 1), (3.75, 0)):
            x = sx * (spread - h * t22 + 0.35) if sx else 0.0
            m.box((ax_ + x - 0.24, h - 0.24, az_ - 2.9), (ax_ + x + 0.24, h + 0.24, az_ + 2.9), LOG, skip=())
    else:
        for k, (x, z, a) in enumerate(((ax_ - 1.0, az_, 22.5), (ax_ + 0.8, az_ + 1.4, -22.5), (ax_ + 0.2, az_ - 1.8, 45.0))):
            m.box((x - 0.24, 0.1, z - 2.6), (x + 0.24, 0.58, z + 2.6), LOG, rot=("y", a, (x, 0.1, z)), skip=())

    # straw bale in the back corner, grit bowl, loose straw, feathers, grass tufts along the fence
    bale = {"north": P(straw("#d8b850"), ov_stripe("#8a6a3a", 0.3, 0.35, True), ov_stripe("#8a6a3a", 0.7, 0.35, True)),
            "south": P(straw("#d8b850"), ov_stripe("#8a6a3a", 0.3, 0.35, True), ov_stripe("#8a6a3a", 0.7, 0.35, True)),
            "up": P(straw("#e0c060"), ov_stripe("#8a6a3a", 0.3, 0.35, False), ov_stripe("#8a6a3a", 0.7, 0.35, False)), "all": straw("#d0b04a")}
    m.box((6.0, 0.1, -28.6), (9.0, 2.1, -26.6), bale, rot=("y", 22.5, (7.5, 0.1, -27.6)) if broken else None)
    cyl_y(m, -8.4, 0.1, -8.6, 0.75, 0.5, {"up": P(paint("#7a4a30"), orect("#f0ece2", 0.2, 0.2, 0.6, 0.6)), "all": paint("#a8603e", noise=5)})
    for i in range(5 if not broken else 14):
        x, z = r.uniform(-8.6, 8.6), r.uniform(FZ + 1.5, Z0 - 2.0)
        m.box((x - 0.8, 0.1, z - 0.45), (x + 0.8, 0.22, z + 0.45), STRAW, rot=("y", r.choice((22.5, -22.5, 45.0)), (x, 0.1, z)) if i % 2 else None)
    for _ in range(6):
        x, z = r.uniform(-8.6, 8.6), r.uniform(FZ + 1.5, Z0 - 2.0)
        m.box((x - 0.3, 0.1, z - 0.1), (x + 0.3, 0.16, z + 0.1), paint("#f4f0e8", noise=3), rot=("y", 22.5, (x, 0.1, z)), skip=("down",))
    tufts = [(-FX + 0.9, FZ + 3.0), (-FX + 0.9, -15.0), (-FX + 0.9, -9.0), (FX - 0.9, FZ + 5.0), (FX - 0.9, -19.0), (FX - 0.9, -15.6),
             (-6.0, FZ + 0.9), (8.0, FZ + 0.9), (-FX - 0.9, -20.0), (FX + 0.9, -24.0), (2.0, FZ - 0.9), (-9.0, FZ - 0.9)]
    for i, (x, z) in enumerate(tufts):
        g = tuft("#5e8f3a" if i % 2 else "#6f9a3c")
        h = 1.2 + (i % 3) * 0.35
        m.box((x - 0.8, 0.0, z - 0.01), (x + 0.8, h, z + 0.01), {"north": g, "south": g, "all": g}, skip=("up", "down", "east", "west"), hd=2)
        m.box((x - 0.01, 0.0, z - 0.8), (x + 0.01, h, z + 0.8), {"east": g, "west": g, "all": g}, skip=("up", "down", "north", "south"), hd=2)
    if broken:
        # the gate came off its hinges
        g = gate()
        for e in g.els:
            pass
        wire = hexwire()
        m.box((gx0 - 0.4, 0.1, FZ + 1.0), (gx0 - 0.4 + GATE_W, 0.45, FZ + 5.2), {"up": P(CEDAR, ov_mask(lambda f, u, v, w, h: v < 0.45 or v > h - 0.45 or u < 0.45 or u > w - 0.45)), "all": CEDAR}, rot=("y", -22.5, (gx0 + 1.2, 0.1, FZ + 3.1)), skip=("down",))
        rubble(m, -2.0, -18.0, 4, 5.0, 27, [WOOD_D, CEDAR, STRAW], 0.6)
    return m


# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------

def all_models():
    house = coop()
    return ([house, coop("on"), coop("broken"), yard(), yard("broken"), popdoor(), gate(), vane()]
            + [eggs(n) for n in range(1, 16)] + [feed(k) for k in range(1, 5)]
            + [chute(), hopper()] + [basket_eggs(k) for k in range(1, 11)])


def main():
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "..", "pack_coop")
    only = set(sys.argv[2:])
    assets = os.path.join(out, "assets", "harvestmc")
    B = F.load_build_helpers(assets)
    written = []
    for m in all_models():
        if only and m.name not in only:
            continue
        F.emit(B, assets, m, written)
    info = {"ramp_path": [list(map(lambda v: round(v, 2), p)) for p in RAMP], "vane_y": round(VANE_Y, 2), "pop_slide": round(POP_SLIDE, 2),
            "gate_hinge": [round(GATE[0] + 0.45, 2), 0, FZ], "yard_z": YARD_Z, "egg_tray": [round((TRAY_X0 + TRAY_X1) / 2, 3), round(TRAY_FLOOR, 3), 0],
            "trough": list(TROUGH),
            "tally_face": [round(X1 + NB_D + TALLY_T, 3), round((TALLY_Y0 + TALLY_Y1) / 2, 3), 0]}
    print(json.dumps(info))
    print("files", len(written))


if __name__ == "__main__":
    main()
