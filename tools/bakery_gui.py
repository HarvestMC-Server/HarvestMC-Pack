"""The bakery's menus: the main screen (mix -> bake -> ready, like the mill's three steps) and the upgrade screen.

MAIN (one picture per bakery level: the recipe tabs unlock and the stars fill as it levels up)

  1 MIX      cols 0-2 rows 0-2   a mixing bowl with what is waiting to be baked (the chosen recipe's ingredients)
  2 BAKE     cols 3-5 rows 0-2   the brick oven; while it bakes the fire flickers, smoke puffs out and the treat inside
                                 goes from raw to golden (the plugin swaps the stage as the timer runs)
  3 READY    cols 6-8 rows 0-2   a cooling rack with the finished goods, steaming
  BAKE!      cols 0-2 rows 3-4   orange button: puts the chosen recipe's ingredients from your bags in the bowl
  status     cols 3-5 rows 3-4   a kitchen timer and one word: BAKING, EMPTY, READY or FULL
  TAKE       cols 6-8 rows 3-4   green button: takes everything off the rack
  bar        row 5               close | four recipe tabs (locked ones show a padlock and their level) | level | demolish

UPGRADE (one picture per next level)

  the new treat on a cake stand under a spotlight, its name, what goes in it, and the price to upgrade

Everything that moves is an item (oversized_in_gui, animated textures with .mcmeta), so the animation runs on the
player's own computer; the server only swaps an item when the bakery's state changes. Same canvas and fonts as the coop
and mill menus (coop_gui.py / coop_menus.py / mill_gui.py).

Standalone: python3 bakery_gui.py <out dir> [--previews <dir>]. Original art, painted in code.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
import coop_menus as cm  # noqa: E402
import mill_gui as mg  # noqa: E402
from coop_gui import Image, Canvas, hexc, OUT, SHADOW, WHITE, TRIM, WOOD, SIGN  # noqa: E402
from mill_gui import Tex, strip, lerp, GREEN, GOLD, BOARD, GLASS  # noqa: E402

X0, Y0, W, H = cg.X0, cg.Y0, cg.W, cg.H
ASCENT = cg.ASCENT
# Font harvestmc:bakery_gui: the main picture for bakery levels 1..4, then the upgrade picture for levels 2..4. The
# plugin writes the shift (cm.SHIFT, -12) and then one of these (gui/bakery.yml glyphs / upgrade-glyphs).
GLYPHS = {"bakery_l1": "\ue400", "bakery_l2": "\ue401", "bakery_l3": "\ue402", "bakery_l4": "\ue403",
          "bakery_up2": "\ue404", "bakery_up3": "\ue405", "bakery_up4": "\ue406"}
N = 48

# ---------------------------------------------------------------------------------------------------------------
# Recipes: (key, name on the menus, level that unlocks it, ingredients [(item, count)], sell price) - the plugin's
# config is the real source; these only paint the pictures.
RECIPES = [
    ("loaf", "BREAD", 1, [("dough", 1)], 30),
    ("bun", "EGG BUNS", 2, [("dough", 1), ("egg", 1)], 50),
    ("carrot_cake", "CARROT CAKE", 3, [("dough", 2), ("egg", 2), ("carrot", 3)], 120),
    ("velvet_cake", "VELVET CAKE", 4, [("dough", 2), ("egg", 2), ("beetroot", 4)], 175),
]
UPGRADE_PRICES = {2: "$5,000", 3: "$12,000", 4: "$30,000"}

# ---------------------------------------------------------------------------------------------------------------
# Colours
CREAM = [hexc("#fffaf0"), hexc("#f7e8c8"), hexc("#ead6ae"), hexc("#cdb68a")]          # light, base, shade, edge
TILE = [hexc("#8f3b22"), hexc("#b04e2e"), hexc("#cf6a3f"), hexc("#e98b5c")]           # dark .. light
BRICK = [hexc("#6e2c1c"), hexc("#9a4430"), hexc("#c86d4c"), hexc("#e08f6c"), hexc("#5a2418")]   # dark, mid, base, light, mortar
STONEP = [hexc("#6f665a"), hexc("#958b7c"), hexc("#b8ad9b"), hexc("#d8cfbe")]
MINT = [hexc("#c9f0e2"), hexc("#7fd1b4"), hexc("#4fae8e"), hexc("#357a63")]
ORANGE = [hexc("#ffe2b8"), hexc("#ffa34a"), hexc("#e47b1e"), hexc("#b4561a")]          # light, base, dark, lip
PINK = [hexc("#ffd4dc"), hexc("#f27d92"), hexc("#d45670"), hexc("#a63a52")]
CRUST = [hexc("#fbe0a6"), hexc("#efb764"), hexc("#d88f3e"), hexc("#b86e2c"), hexc("#8c4f1e")]   # highlight .. dark
RAW = [hexc("#fffaee"), hexc("#f8ecd2"), hexc("#ecd9b2"), hexc("#dcc394"), hexc("#bfa274")]     # dough colours, same roles
FIRE = [hexc("#fff6c2"), hexc("#ffd34d"), hexc("#ff9a2a"), hexc("#e2531c"), hexc("#9c2a12")]
SMOKE = [hexc("#f4f1ec"), hexc("#d9d4cc"), hexc("#b7b0a6")]
STEAM = hexc("#ffffff", 170)
SOFT = hexc("#a8977a")


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


def crust_pal(stage):
    """Crust colours while baking: 0 raw dough .. 1 golden."""
    return [mix(RAW[i], CRUST[i], stage) for i in range(5)]


# ---------------------------------------------------------------------------------------------------------------
# The goods and ingredients, drawn into a Tex (or anything with put / get) at any size. Outlines come after.
def shade_ell(t, cx, cy, rx, ry, pal, light_from=(-0.45, -0.7)):
    """A filled ellipse lit from the top left: pal = highlight, light, base, shade, dark."""
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
            d = dx * dx + dy * dy
            if d > 1.0:
                continue
            lit = -(dx * light_from[0] + dy * light_from[1])
            if d > 0.78 and dy > 0.2:
                c = pal[4]
            elif dy > 0.45:
                c = pal[3]
            elif lit > 0.55 and d < 0.5:
                c = pal[0]
            elif lit > 0.1:
                c = pal[1]
            else:
                c = pal[2]
            t.put(x, y, c)


def loaf(t, cx, cy, s, pal=CRUST, scores=True):
    """A plump loaf from the side: rx = 7 s, three slashes across the top."""
    rx, ry = 7.2 * s, 4.2 * s
    shade_ell(t, cx, cy, rx, ry, pal)
    # flat-ish bottom
    for x in range(int(cx - rx * 0.85), int(cx + rx * 0.85) + 1):
        t.put(x, int(cy + ry * 0.75), pal[4])
    if scores:
        for k in (-0.5, 0.0, 0.5):
            x0 = cx + k * rx * 1.05
            for i in range(max(2, int(2.6 * s))):
                t.put(x0 + i * 0.7, cy - ry * 0.55 + i * 0.8, pal[0] if pal is CRUST else mix(pal[0], hexc("#ffffff"), 0.3))
                t.put(x0 + i * 0.7 + 1, cy - ry * 0.55 + i * 0.8, pal[3])


def bun(t, cx, cy, s, pal=CRUST, seeds=True):
    """A round glossy bun: r = 4.5 s, seeds on top."""
    shade_ell(t, cx, cy, 4.6 * s, 3.9 * s, pal)
    if seeds:
        r = random.Random(int(cx * 7 + cy * 3))
        for _ in range(int(4 * s)):
            x = cx + r.uniform(-2.8, 2.8) * s
            y = cy - 3.2 * s + r.uniform(0, 1.6) * s
            t.put(x, y, hexc("#fff4dc"))


def cake(t, cx, by, s, sponge, frost, topper, stage=1.0):
    """A round layer cake seen from the side: w = 14 s, h = 10 s, standing on y = by. stage < 1: still in its tin
    (sponge only, rising)."""
    w, h = 14 * s, 9 * s
    x0, x1 = round(cx - w / 2), round(cx + w / 2)
    if stage < 1.0:
        # a cake tin with the sponge rising out of it
        rise = round((2 + 2.5 * stage) * s)
        tin_top = round(by - 4 * s)
        top = tin_top - rise
        col = [mix(RAW[i], sponge[i], stage) for i in range(4)]
        for y in range(top, tin_top):
            k = (y - top) / max(1, tin_top - top)
            for x in range(x0 + 1, x1 - 1):
                edge = abs(x + 0.5 - cx) / (w / 2)
                if y == top and edge > 0.85:
                    continue
                t.put(x, y, col[0] if k < 0.3 and x < cx else col[1])
        for y in range(tin_top, round(by)):
            for x in range(x0, x1):
                c = hexc("#b9bec6") if x < cx - w * 0.2 else hexc("#8f959e")
                if y == tin_top:
                    c = hexc("#dfe3e8")
                t.put(x, y, c)
        return
    # plate
    for x in range(x0 - round(2 * s), x1 + round(2 * s)):
        t.put(x, by - 1, hexc("#e6e1d8"))
        t.put(x, by - 2, hexc("#fbf8f2"))
    yb = round(by - 2)
    layer = max(2, round(3 * s))
    cream = max(1, round(1.2 * s))
    y = yb
    for k in range(2):
        for yy in range(y - layer, y):
            for x in range(x0, x1):
                c = sponge[1] if x < cx - w * 0.15 else sponge[2]
                if x < x0 + 2:
                    c = sponge[0]
                if x >= x1 - 2:
                    c = sponge[3]
                t.put(x, yy, c)
        y -= layer
        for yy in range(y - cream, y):
            for x in range(x0, x1):
                t.put(x, yy, frost[0] if x < cx else frost[1])
        y -= cream
    # frosting on top with drips
    for yy in range(y - max(1, round(1.2 * s)), y):
        for x in range(x0 - 1, x1 + 1):
            t.put(x, yy, frost[0] if x < cx + w * 0.2 else frost[1])
    r = random.Random(3)
    for x in range(x0, x1, max(2, round(2.2 * s))):
        d = r.randint(1, max(2, round(2.4 * s)))
        for yy in range(y, y + d):
            t.put(x, yy, frost[1])
            t.put(x + 1, yy, frost[1])
    topper(t, cx, y - max(1, round(1.2 * s)), s, w)


def carrot_top(t, cx, y, s, w):
    for k in (-0.3, 0.05, 0.4):
        x = cx + k * w
        for i in range(max(2, round(2 * s))):
            t.put(x, y - 1 - i, hexc("#f08a24"))
            t.put(x + 1, y - 1 - i, hexc("#d06a14"))
        t.put(x, y - 1 - max(2, round(2 * s)), hexc("#5aa83c"))
        t.put(x + 1, y - 2 - max(2, round(2 * s)), hexc("#3f8a2a"))


def cherry_top(t, cx, y, s, w):
    for k in (-0.32, 0.0, 0.32):
        x = cx + k * w
        rr = max(1.2, 1.3 * s)
        for yy in range(round(y - 2 * rr), round(y)):
            for xx in range(round(x - rr), round(x + rr) + 1):
                if (xx + 0.5 - x) ** 2 + (yy + 0.5 - (y - rr)) ** 2 <= rr * rr:
                    t.put(xx, yy, hexc("#e0263c") if xx < x else hexc("#b01a2c"))
        t.put(x - 0.5, y - 1.6 * rr, hexc("#ffb4bc"))
        t.put(x + 0.5, y - 2 * rr - 1, hexc("#5a7a2a"))


CARROT_SPONGE = [hexc("#e6a868"), hexc("#d08a4a"), hexc("#b8733e"), hexc("#94582c")]
VELVET_SPONGE = [hexc("#e0485a"), hexc("#c22a3e"), hexc("#a02232"), hexc("#7c1626")]
FROST = [hexc("#fffdf8"), hexc("#efe6d6")]


def carrot_cake(t, cx, by, s, stage=1.0):
    cake(t, cx, by, s, CARROT_SPONGE, FROST, carrot_top, stage)


def velvet_cake(t, cx, by, s, stage=1.0):
    cake(t, cx, by, s, VELVET_SPONGE, FROST, cherry_top, stage)


def dough_ball(t, cx, cy, s):
    shade_ell(t, cx, cy, 4.6 * s, 3.4 * s, RAW)


def egg(t, cx, cy, s):
    shade_ell(t, cx, cy, 2.8 * s, 3.6 * s, [hexc("#ffffff"), hexc("#fbf8f1"), hexc("#efe9dc"), hexc("#dcd3c2"), hexc("#c7bca8")])


def carrot(t, cx, cy, s, ang=0.35):
    """A carrot lying at an angle: tip down-right."""
    L = 9 * s
    sx, sy = math.cos(ang), math.sin(ang)
    for i in range(int(L)):
        k = 1 - i / L
        wdt = max(0.6, 2.2 * s * k)
        x, y = cx - L / 2 * sx + i * sx, cy - L / 2 * sy + i * sy
        for j in range(-int(wdt), int(wdt) + 1):
            c = hexc("#ffa94a") if j < 0 else hexc("#f08a24") if j == 0 else hexc("#d06a14")
            if i % 3 == 1 and j == 0:
                c = hexc("#d06a14")
            t.put(x - j * sy, y + j * sx, c)
    hx, hy = cx - L / 2 * sx, cy - L / 2 * sy
    for d in (-0.6, 0.0, 0.6):
        for i in range(int(3 * s)):
            t.put(hx - (sx + d) * i * 0.8, hy - (sy - 0.8) * i * 0.8 - i * 0.3, hexc("#5aa83c") if i else hexc("#3f8a2a"))


def beetroot(t, cx, cy, s):
    shade_ell(t, cx, cy, 3.4 * s, 3.4 * s, [hexc("#f08ab4"), hexc("#c43a7a"), hexc("#9a1f5a"), hexc("#7a1446"), hexc("#5a0e34")])
    t.put(cx, cy + 3.6 * s, hexc("#7a1446"))
    for d in (-1, 0, 1):
        for i in range(int(3 * s)):
            t.put(cx + d * i * 0.7, cy - 3.4 * s - i, hexc("#5aa83c") if i % 2 else hexc("#3f8a2a"))


def draw_good(t, key, cx, cy, s, stage=1.0):
    """A finished good centred on (cx, cy) (cakes stand on cy + 4 s)."""
    if key == "loaf":
        loaf(t, cx, cy, s, crust_pal(stage) if stage < 1 else CRUST, scores=stage > 0.3)
    elif key == "bun":
        bun(t, cx, cy, s, crust_pal(stage) if stage < 1 else CRUST, seeds=stage > 0.6)
    elif key == "carrot_cake":
        carrot_cake(t, cx, cy + 5 * s, s, stage)
    else:
        velvet_cake(t, cx, cy + 5 * s, s, stage)


def draw_ingredient(t, key, cx, cy, s):
    {"dough": dough_ball, "egg": egg, "carrot": carrot, "beetroot": beetroot}[key](t, cx, cy, s)


class Small:
    """A little transparent sprite canvas for icons on the picture (outlined, then pasted)."""

    def __init__(self, n=16):
        self.t = Tex(n)

    def paste(self, cv, x, y, dim=None):
        for yy in range(self.t.n):
            for xx in range(self.t.n):
                c = self.t.d[yy][xx]
                if c[3]:
                    if dim is not None:
                        g = (c[0] * 30 + c[1] * 59 + c[2] * 11) // 100
                        c = mix(c, (g, g, g, 255), dim[0])
                        c = mix(c, dim[1], dim[2])
                    cv.put(x + xx, y + yy, c)


def icon(key, n=16, s=None):
    """An outlined icon of a good or an ingredient, n x n."""
    sm = Small(n)
    k = s or n / 16
    c = n / 2
    if key in ("loaf", "bun", "carrot_cake", "velvet_cake"):
        draw_good(sm.t, key, c, c - (1 if key.endswith("cake") else 0), k * (0.95 if key == "loaf" else 1.0 if key == "bun" else 0.95))
    else:
        draw_ingredient(sm.t, key, c, c, k * (1.2 if key in ("dough", "egg") else 1.0))
    sm.t.outline()
    return sm


def item_icon(key):
    """The 32x32 inventory icon of a new bakery good (the loaf keeps its own icon, icons.py item_loaf)."""
    sm = Small(32)
    if key == "bun":
        bun(sm.t, 11.5, 13.5, 1.45)
        bun(sm.t, 19.5, 19.5, 1.6)
    else:
        draw_good(sm.t, key, 16, 17.5, 1.75)
    sm.t.outline()
    return sm


ITEM_ICONS = ("bun", "carrot_cake", "velvet_cake")


# ---------------------------------------------------------------------------------------------------------------
# Items
def bowl(key, fill):
    """Step 1: a big mixing bowl with what is waiting to be baked (fill 0 = empty .. 4 = heaped)."""
    t = Tex()
    cx = 24
    ings = dict(RECIPES[[r[0] for r in RECIPES].index(key)][3])
    # contents first (the bowl's front rim covers their bottoms)
    if fill:
        r = random.Random(11 + fill)
        spots = []
        rows = [(31, 6), (28, 5), (25, 4), (22, 3)][:fill]
        for (y, n) in rows:
            for i in range(n):
                x = cx + (i - (n - 1) / 2) * (24 / max(n, 4)) + r.uniform(-1, 1)
                spots.append((x, y + r.uniform(-0.8, 0.8)))
        kinds = []
        for name, cnt in ings.items():
            kinds += [name] * cnt
        for i, (x, y) in enumerate(spots):
            k = kinds[i % len(kinds)]
            if k == "dough":
                dough_ball(t, x, y, 0.95)
            elif k == "egg":
                egg(t, x, y - 1, 0.85)
            elif k == "carrot":
                carrot(t, x, y, 0.75, ang=0.3 if i % 2 else -0.3)
            else:
                beetroot(t, x, y, 0.75)
    # bowl: wide ceramic bowl, cream with a blue band
    for y in range(31, 46):
        k = (y - 31) / 15
        half = 20 - k * k * 9
        for x in range(round(cx - half), round(cx + half)):
            c = hexc("#f6f0e4")
            if x < cx - half + 3:
                c = hexc("#fffdf8")
            elif x > cx + half - 4:
                c = hexc("#d9cfbd")
            if 34 <= y <= 36:
                c = hexc("#6fa8dc") if x < cx + half - 4 else hexc("#4f86ba")
            t.put(x, y, c)
    for x in range(cx - 20, cx + 20):
        t.put(x, 30, hexc("#fffdf8"))
        t.put(x, 31, hexc("#e9e1d2"))
    for x in range(cx - 8, cx + 8):
        t.put(x, 46, hexc("#c9bda8"))
    if not fill:
        for x in range(cx - 18, cx + 18):
            t.put(x, 29, hexc("#cfc4b0"))
        for x in range(cx - 15, cx + 15):
            t.put(x, 28, hexc("#e2d9c8"))
    # a wooden spoon leaning in
    for i in range(16):
        t.put(cx + 9 + i * 0.45, 30 - i, hexc("#c99a62"))
        t.put(cx + 10 + i * 0.45, 30 - i, hexc("#a8763e"))
    shade_ell(t, cx + 16.5, 13, 2.2, 3.0, [hexc("#e8c08a"), hexc("#d6a86e"), hexc("#c99a62"), hexc("#a8763e"), hexc("#8a5e2e")])
    t.outline()
    return t


def oven(key, stage, frame, lit=True):
    """Step 2: the brick oven. key None = cold and empty. stage 1..4: the treat inside goes from raw to golden.
    Lit: 6 frames of flicker, smoke puffing from the pipe."""
    t = Tex()
    cx = 24
    # smoke (drawn first, behind the pipe top)
    if lit:
        for p in range(3):
            ph = ((frame + p * 2) % 6) / 6
            sy = 12 - ph * 9
            sx = 33 + math.sin((ph + p) * 3) * 1.5 + ph * 3
            rr = 1.4 + ph * 1.8
            col = SMOKE[0] if ph < 0.5 else SMOKE[1]
            for yy in range(round(sy - rr), round(sy + rr) + 1):
                for xx in range(round(sx - rr), round(sx + rr) + 1):
                    if (xx + 0.5 - sx) ** 2 + (yy + 0.5 - sy) ** 2 <= rr * rr and yy >= 9:
                        t.put(xx, yy, col)
    # pipe
    for y in range(13, 24):
        for x in range(30, 36):
            c = BRICK[2] if (y // 2 + (x // 3)) % 3 else BRICK[1]
            if x == 30:
                c = BRICK[3]
            if x == 35:
                c = BRICK[0]
            t.put(x, y, c)
    for x in range(29, 37):
        t.put(x, 12, STONEP[2])
        t.put(x, 13, STONEP[1])
    if lit:
        for x in range(31, 35):
            t.put(x, 12, FIRE[2])
    # dome: brick courses
    for y in range(18, 43):
        k = (43 - y) / 25
        half = 21 * math.sqrt(max(0.0, 1 - k * k))
        row = (y - 18) // 3
        for x in range(round(cx - half), round(cx + half)):
            bx = (x + (row % 2) * 3) % 6
            c = BRICK[2]
            if (y - 18) % 3 == 2 or bx == 5:
                c = BRICK[4]
            elif (y - 18) % 3 == 0:
                c = BRICK[3]
            if x > cx + half - 4 and c != BRICK[4]:
                c = BRICK[1]
            if x < cx - half + 3 and c != BRICK[4]:
                c = BRICK[3]
            t.put(x, y, c)
    # stone base
    for y in range(42, 47):
        for x in range(cx - 23, cx + 23):
            c = STONEP[2] if ((x // 6) + (y > 44)) % 2 else STONEP[3]
            if y == 46:
                c = STONEP[0]
            if (x + (3 if y > 44 else 0)) % 6 == 0:
                c = STONEP[1]
            t.put(x, y, c)
    # arched mouth (r 9, bottom at 42)
    mx, mtop, mbot, mr = cx, 25, 42, 9
    for y in range(mtop, mbot):
        for x in range(mx - mr, mx + mr):
            inside = y >= mtop + mr or (x + 0.5 - mx) ** 2 + (y + 0.5 - (mtop + mr)) ** 2 <= mr * mr
            if not inside:
                continue
            if lit:
                f = (frame * 7 + x * 3 + y * 5) % 11
                depth = (y - mtop) / (mbot - mtop)
                c = FIRE[4] if depth < 0.3 else FIRE[3] if depth < 0.55 else FIRE[2]
                if depth > 0.7 and f < 4:
                    c = FIRE[1]
                if depth > 0.82 and f < 2:
                    c = FIRE[0]
            else:
                c = hexc("#2a1a14") if y < mtop + 6 else hexc("#3a261c")
            t.put(x, y, c)
    # arch bricks round the mouth
    for a in range(0, 181, 12):
        ang = math.radians(a)
        for rr in (mr + 0.5, mr + 1.5):
            t.put(mx - rr * math.cos(ang), (mtop + mr) - rr * math.sin(ang), BRICK[0] if a % 24 else BRICK[1])
    # flames licking up behind the treat
    if lit:
        for i, fx in enumerate((-6, -2, 3, 7)):
            hgt = 3 + ((frame + i * 2) % 4)
            for k in range(hgt):
                c = FIRE[1] if k < hgt - 2 else FIRE[0]
                t.put(mx + fx, mbot - 3 - k, c)
                if k < hgt - 2:
                    t.put(mx + fx + 1, mbot - 3 - k, FIRE[2])
    # the treat on the oven floor
    if key:
        st = (0.0, 0.0, 0.35, 0.7, 1.0)[stage]
        if key == "loaf":
            loaf(t, mx, mbot - 4, 0.95, crust_pal(st), scores=stage >= 2)
        elif key == "bun":
            for bx in (-5, 5):
                bun(t, mx + bx, mbot - 3.5, 0.75, crust_pal(st), seeds=stage >= 3)
        elif key == "carrot_cake":
            carrot_cake(t, mx, mbot, 0.75, st * 0.999)
        else:
            velvet_cake(t, mx, mbot, 0.75, st * 0.999)
    # stone sill
    for x in range(mx - 11, mx + 11):
        t.put(x, mbot, STONEP[3])
        t.put(x, mbot + 1, STONEP[1])
    t.outline()
    if lit and key:
        # heat shimmer sparks
        r = random.Random(frame)
        for _ in range(2):
            t.dot(mx + r.uniform(-8, 8), mtop + r.uniform(1, 6), FIRE[0], ring=None)
    return t


def rack(key, fill, frame):
    """Step 3: a wire cooling rack on a board with the goods (fill 0..4), steaming while there are any."""
    t = Tex()
    cx = 24
    # board
    for y in range(40, 46):
        for x in range(cx - 21, cx + 21):
            c = WOOD[3] if y == 40 else WOOD[2] if y < 44 else WOOD[1]
            if (x * 5 + y) % 13 == 0:
                c = WOOD[1]
            t.put(x, y, c)
    # rack: two shelves
    shelves = (38, 26)
    for sy in shelves:
        for x in range(cx - 19, cx + 19):
            t.put(x, sy, hexc("#c9ced6") if x % 3 else hexc("#8f959e"))
    for lx in (cx - 19, cx + 18):
        for y in range(24, 40):
            t.put(lx, y, hexc("#8f959e"))
    spots = [(cx - 9, 38), (cx + 9, 38), (cx - 9, 26), (cx + 9, 26)]
    goods = spots[:fill]
    for (x, y) in goods:
        if key == "loaf":
            loaf(t, x, y - 4, 0.95)
        elif key == "bun":
            bun(t, x - 4, y - 3.5, 0.62)
            bun(t, x + 4, y - 3.5, 0.62)
        elif key == "carrot_cake":
            carrot_cake(t, x, y + 0.5, 0.62)
        else:
            velvet_cake(t, x, y + 0.5, 0.62)
    t.outline()
    # steam wisps rising off the goods
    if goods:
        for i, (x, y) in enumerate(goods):
            ph = ((frame + i * 3) % 8) / 8
            base = y - (12 if key.endswith("cake") else 9)
            for k in range(4):
                yy = base - ph * 6 - k
                xx = x + math.sin((ph * 6 + k) * 1.3) * 1.5
                if yy > 12 and (k + frame) % 2 == 0:
                    t.put(xx, yy, STEAM)
    return t


STATUS_WORDS = {"on": ("BAKING", hexc("#ffb55a")), "empty": ("EMPTY", hexc("#d8d2c8")), "ready": ("READY", hexc("#8eea7c")),
                "full": ("FULL", hexc("#ff7b6b"))}


def timer(kind, frame):
    """The middle board: a red kitchen timer whose hand goes round while it bakes (8 frames), over one word."""
    t = Tex()
    cx, cy, r = 24, 18, 8
    # bell-ish body
    for y in range(cy - r - 1, cy + r + 2):
        for x in range(cx - r - 1, cx + r + 2):
            d = (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2
            if d <= (r + 0.5) ** 2:
                c = PINK[1] if x < cx + 2 else PINK[2]
                if d <= (r - 2) ** 2:
                    c = hexc("#fffaf0")
                t.put(x, y, c)
    for x in range(cx - 2, cx + 3):
        t.put(x, cy - r - 2, PINK[2])
        t.put(x, cy - r - 3, PINK[1])
    for (fx, fy) in ((cx - 7, cy + 7), (cx + 6, cy + 7)):
        t.rect(fx, fy, fx + 2, fy + 2, PINK[3])
    for k in range(12):
        a = k / 12 * 2 * math.pi
        t.put(cx + math.sin(a) * (r - 3), cy - math.cos(a) * (r - 3), hexc("#c9bda8"))
    if kind == "on":
        a = frame / 8 * 2 * math.pi
    elif kind == "ready":
        a = 0
    else:
        a = 0
    for i in range(1, 6):
        t.put(cx + 0.5 + math.sin(a) * i * 0.9, cy + 0.5 - math.cos(a) * i * 0.9, hexc("#2a160a"))
    t.put(cx, cy, hexc("#2a160a"))
    t.outline()
    if kind == "ready" and frame % 4 < 2:
        for (dx, dy) in ((-11, -6), (11, -6), (-12, 0), (12, 0)):
            t.put(cx + dx, cy + dy, GOLD[0])
    word, col = STATUS_WORDS[kind]
    cg.text(t, word, cx - cg.text_width(word) // 2, 31, col, outline=OUT, shadow=False)
    return t


def tab_on(frame):
    """The chosen recipe tab: a gold frame round its slot that glints (48 x 48, slot in the middle)."""
    t = Tex()
    x0, y0, x1, y1 = 15, 15, 33, 33
    ring = []
    for x in range(x0, x1 + 1):
        ring.append((x, y0))
    for y in range(y0 + 1, y1 + 1):
        ring.append((x1, y))
    for x in range(x1 - 1, x0 - 1, -1):
        ring.append((x, y1))
    for y in range(y1 - 1, y0, -1):
        ring.append((x0, y))
    for i, (x, y) in enumerate(ring):
        lit = (i - frame * 6) % len(ring) < 8
        t.put(x, y, GOLD[0] if lit else GOLD[1])
        ix = x + (1 if x == x0 else -1 if x == x1 else 0)
        iy = y + (1 if y == y0 else -1 if y == y1 else 0)
        t.put(ix, iy, GOLD[2])
    for (x, y) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        t.put(x, y, OUT)
    return t


def up_arrow(frame):
    """A green arrow bobbing over LV when the next level can be bought (8 frames)."""
    t = Tex()
    dy = round(1.5 * math.sin(frame / 8 * 2 * math.pi))
    rows = ["....#....", "...###...", "..#####..", ".#######.", "#########", "...###...", "...###...", "...###..."]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                c = GREEN[1]
                if x < 4 and y < 5:
                    c = GREEN[0]
                if x > 4:
                    c = GREEN[2]
                t.put(20 + x, 18 + y + dy, c)
    t.outline()
    return t


def reveal(key, frame):
    """The upgrade screen's new treat, double size on a cake stand, sparkles turning round it (64 x 64, 8 frames)."""
    t = Tex(64)
    cx, cy = 32, 30
    # soft spotlight ring on the stand
    for x in range(cx - 18, cx + 18):
        for y in range(46, 52):
            d = ((x + 0.5 - cx) / 18) ** 2 + ((y + 0.5 - 49) / 3) ** 2
            if d <= 1:
                t.put(x, y, hexc("#fff6d6") if d < 0.5 else hexc("#ffe7a8"))
    # cake stand: plate on a stem
    for x in range(cx - 15, cx + 15):
        t.put(x, 44, hexc("#ffffff"))
        t.put(x, 45, hexc("#e6e1d8"))
    for y in range(46, 52):
        for x in range(cx - 2, cx + 2):
            t.put(x, y, hexc("#f4f1ea") if x < cx else hexc("#d9d3c8"))
    for x in range(cx - 7, cx + 7):
        t.put(x, 52, hexc("#e6e1d8"))
    bob = round(math.sin(frame / 8 * 2 * math.pi))
    if key == "loaf":
        loaf(t, cx, 37 + bob, 2.0)
    elif key == "bun":
        bun(t, cx - 8, 38 + bob, 1.25)
        bun(t, cx + 8, 38 + bob, 1.25)
        bun(t, cx, 31 + bob, 1.25)
    elif key == "carrot_cake":
        carrot_cake(t, cx, 44 + bob, 1.55)
    else:
        velvet_cake(t, cx, 44 + bob, 1.55)
    t.outline()
    # sparkles going round
    for k in range(5):
        a = (frame / 8 + k / 5) * 2 * math.pi
        sx, sy = cx + math.cos(a) * 25, 29 + math.sin(a) * 15
        big = (k + frame) % 3 == 0
        c = GOLD[0] if big else hexc("#ffffff")
        t.put(sx, sy, c)
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            t.put(sx + d[0], sy + d[1], GOLD[1] if big else hexc("#fff3b0"))
        if big:
            for d in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                t.put(sx + d[0], sy + d[1], GOLD[1])
    return t


# ---------------------------------------------------------------------------------------------------------------
# The pictures
def roof(cv):
    """Clay tiles over the window with a white icing edge that drips (like the bakery's barge boards)."""
    def top(x):
        k = (x - 88) / 98
        return round(4 - 20 * math.sqrt(max(0.0, 1 - k * k)))
    for x in range(-4, 180):
        tp = top(x)
        for y in range(tp, 4):
            row = (y - tp) // 3
            u = (x + (row % 2) * 3) % 6
            c = TILE[2] if row % 2 else TILE[1]
            if (y - tp) % 3 == 0:
                c = TILE[3]
            if u == 5:
                c = TILE[0]
            cv.put(x, y, c)
        cv.put(x, tp - 1, OUT)
    # icing along the bottom edge with round drips
    for x in range(-4, 180):
        cv.put(x, 1, OUT)
        cv.put(x, 2, CREAM[0])
        cv.put(x, 3, CREAM[0])
        drip = (x * 7) % 9
        if drip < 4:
            dl = 1 + (x * 13) % 3
            for k in range(dl):
                cv.put(x, 4 + k, CREAM[0])
            cv.put(x, 4 + dl, OUT)
        else:
            cv.put(x, 4, OUT)


def plaster(cv, x0, y0, x1, y1, seed):
    r = random.Random(seed)
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = CREAM[1]
            n = r.random()
            if n < 0.06:
                c = CREAM[2]
            elif n < 0.09:
                c = CREAM[0]
            cv.put(x, y, c)


def cat(cv, x, y):
    """A little ginger cat in a chef's hat sitting on the sign."""
    rows = ["...wwww...", "..wwwwww..", "...wwww...", "..o....o..", ".oOo..oOo.", ".oooooooo.", ".oeooooeo.", ".oooppooo.", "..oooooo..", ".oooooooo.", "oooooooooo"]
    cg.sprite(cv, rows, {"w": hexc("#ffffff"), "o": hexc("#f0a24a"), "O": hexc("#f7c08a"), "e": hexc("#2a160a"), "p": hexc("#f28aa6")}, x, y)


def wheat_sprig(cv, x, y, flip=False):
    mg.wheat_tuft(cv, x, y, [(-1 if not flip else 1, -0.6), (-0.6 if not flip else 0.6, -1), (-1 if not flip else 1, 0)], seed=3 if not flip else 4, n=5)


def sign(cv, word):
    sx0, sy0, sx1, sy1 = 54, -13, 122, 12
    wheat_sprig(cv, sx0 + 2, sy0 + 4)
    wheat_sprig(cv, sx1 - 2, sy0 + 4, flip=True)
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    tw = cg.text_width(word, bold=True)
    cg.text(cv, word, sx0 + (sx1 - sx0 - tw) // 2, sy0 + 9, WHITE, hexc("#ffeac0"), bold=True)
    cat(cv, sx1 - 16, sy0 - 10)


def body(cv):
    roof(cv)
    cv.rect(-1, 5, 177, 223, OUT)
    plaster(cv, 0, 6, 176, 222, seed=5)
    # timber frame: posts down the sides and a beam under the roof
    for (x0, x1) in ((0, 4), (172, 176)):
        cv.rect(x0, 6, x1, 222, hexc("#6b4226"))
        cv.rect(x0, 6, x0 + 1, 222, hexc("#8a5a32"))
    cv.rect(0, 6, 176, 9, hexc("#6b4226"))
    cv.rect(0, 9, 176, 10, hexc("#4a2c16"))
    cm.inventory(cv, 222)
    # bottom: flour sacks and a basket of loaves
    sackrows = ["...tt.tt...", "....ttt....", "....hhh....", "...CCCCC...", "..CCCCCCC..", ".CCCCCCCCCs", "CCCCCgCCCCs", "CCCCgggCCss", "CCCCCgCCCss", "CCCCCCCCCss", ".CCCCCCCss.", "..sssssss.."]
    for (x, y) in ((-4, 208), (6, 211)):
        cg.sprite(cv, sackrows, {"t": hexc("#c9a64a"), "h": mg.CLOTH[3], "C": mg.CLOTH[0], "g": GOLD[1], "s": mg.CLOTH[2]}, x, y)
    lf = icon("loaf", 16)
    lf.paste(cv, 158, 209)
    lf.paste(cv, 165, 213)


def card(cv, box, top, bottom, rim, digit, word):
    mg.card(cv, *box, top, bottom, rim, digit, word)


CARDS = {"mix": (7, 17, 61, 71), "bake": (61, 17, 115, 71), "ready": (115, 17, 169, 71)}
BUTTONS = {"bake": (8, 73, 60, 105), "status": (63, 73, 113, 105), "take": (116, 73, 168, 105)}
TAB_SLOTS = [46, 47, 48, 49]


def slot_xy(slot):
    r, c = divmod(slot, 9)
    return 8 + 18 * c, 18 + 18 * r


def flame_icon(cv, x, y):
    rows = ["...#....", "..##....", "..###.#.", ".####.#.", ".#####..", "##YY###.", "#YYYY##.", "#YWWY##.", ".#YY##..", "..####.."]
    cg.sprite(cv, rows, {"#": FIRE[2], "Y": FIRE[1], "W": FIRE[0]}, x, y)


def basket_icon(cv, x, y):
    rows = ["..hhhhhh..", ".h......h.", "LLLLLLLLLL", "BBBBBBBBBB", "bBbBbBbBbB", "BbBbBbBbBb", ".bbbbbbbb."]
    cg.sprite(cv, rows, {"h": hexc("#a8763e"), "L": CRUST[1], "B": hexc("#cf9f57"), "b": hexc("#a8753a")}, x, y)


def padlock(cv, x, y):
    rows = [".###.", "#...#", "#...#", "#####", "##.##", "##.##", "#####"]
    cg.sprite(cv, rows, {"#": hexc("#c9ced6")}, x, y)
    cv.put(x + 2, y + 4, OUT)
    cv.put(x + 2, y + 5, OUT)


def coin(cv, x, y):
    """The coin the plugin's text fonts draw for $ (coop_menus.char_image)."""
    rows = cg.FONT["$"]
    for yy, row in enumerate(rows):
        for xx, v in enumerate(row):
            if v == "#":
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if not (0 <= xx + dx < 5 and 0 <= yy + dy < 7 and rows[yy + dy][xx + dx] == "#"):
                            cv.put(x + xx + dx, y + yy + dy, OUT)
    for yy, row in enumerate(rows):
        for xx, v in enumerate(row):
            if v == "#":
                c = cm.COIN[0] if xx == 0 or yy == 0 else cm.COIN[2] if xx == 4 or yy == 6 else cm.COIN[1]
                if xx == 2 and 2 <= yy <= 4:
                    c = cm.COIN[3]
                cv.put(x + xx, y + yy, c)


def small_star(cv, x, y, filled):
    rows = ["..#..", ".###.", "#####", ".###.", "#.#.#"] if False else ["..#..", "#####", ".###.", ".#.#."]
    cg.sprite(cv, rows, {"#": hexc("#ffd23f") if filled else hexc("#7a5636")}, x, y)


def bar(cv, level):
    bx0, by0, bx1, by1 = 7, 107, 169, 125
    cv.rect(bx0, by0, bx1, by1, OUT)
    cg.planks_horizontal(cv, bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, SIGN + [hexc("#9c7040")], board=4, seed=12)
    for (x0, x1) in ((7, 25), (151, 169)):
        cv.frame(x0, by0, x1, by1, OUT)
    cg.door(cv, 12, 112)
    cg.hammer(cv, 157, 112)
    # recipe tabs: little tiles, the unlocked ones bright
    for i, (key, name, need, ings, price) in enumerate(RECIPES):
        sx, sy = slot_xy(TAB_SLOTS[i])
        x0, y0 = sx - 1, sy - 1
        unlocked = level >= need
        cv.rect(x0, y0, x0 + 18, y0 + 18, OUT)
        cv.rect(x0 + 1, y0 + 1, x0 + 17, y0 + 17, hexc("#fff3dc") if unlocked else hexc("#6b5440"))
        cv.rect(x0 + 1, y0 + 1, x0 + 17, y0 + 2, hexc("#ffffff") if unlocked else hexc("#7d6650"))
        ic = icon(key, 16)
        if unlocked:
            ic.paste(cv, sx, sy)
        else:
            ic.paste(cv, sx, sy, dim=(0.85, hexc("#3a2a1c"), 0.55))
            padlock(cv, sx + 10, sy + 8)
            cg.text(cv, str(need), sx + 1, sy + 1, hexc("#ffd23f"), outline=OUT, shadow=False)
    # level: LV and stars
    cv.rect(97, 107, 151, 125, OUT)
    cg.planks_horizontal(cv, 98, 108, 150, 124, BOARD, board=5, seed=31)
    cg.text(cv, "LV", 100, 113, WHITE, hexc("#f4ecdc"), outline=OUT, shadow=False)
    for k in range(4):
        small_star(cv, 113 + k * 7, 114, k < level)


def paint_main(level):
    cv = Canvas()
    body(cv)
    cv.rect(4, 14, 172, 127, OUT)
    cg.planks_horizontal(cv, 5, 15, 171, 126, WOOD, board=5, seed=8)
    card(cv, CARDS["mix"], hexc("#fff3dc"), hexc("#f6dcae"), hexc("#fffaf0"), "1", "MIX")
    card(cv, CARDS["bake"], hexc("#ffe6d0"), hexc("#ffc9a6"), hexc("#fff2e6"), "2", "BAKE")
    card(cv, CARDS["ready"], hexc("#e2f7e9"), hexc("#bfe8cf"), hexc("#f2fcf5"), "3", "READY")
    for (x0, x1, col) in ((8, 60, hexc("#e6c48f")), (62, 114, hexc("#c9bfae")), (116, 168, hexc("#9fd3b4"))):
        cv.rect(x0, 67, x1, 70, col)
        cv.rect(x0, 67, x1, 68, lerp(col, WHITE, 0.3))
    mg.plaque(cv, 46, 61, 60, 70)
    mg.plaque(cv, 154, 61, 168, 70)
    mg.big_arrow(cv, 56, 40)
    mg.big_arrow(cv, 110, 40)

    mg.button(cv, *BUTTONS["bake"], ORANGE)
    x0, y0, x1, y1 = BUTTONS["bake"]
    flame_icon(cv, x0 + 5, y0 + 10)
    cm.centred(cv, "BAKE!", (x0 + 14 + x1) // 2, y0 + 11, WHITE, hexc("#fff1e0"))

    mg.button(cv, *BUTTONS["take"], GREEN)
    x0, y0, x1, y1 = BUTTONS["take"]
    basket_icon(cv, x0 + 4, y0 + 12)
    cm.centred(cv, "TAKE", (x0 + 16 + x1) // 2, y0 + 11, WHITE, hexc("#eaf7e6"))

    x0, y0, x1, y1 = BUTTONS["status"]
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, BOARD, board=6, seed=21)
    cv.frame(x0 + 1, y0 + 1, x1 - 1, y1 - 1, hexc("#a87444"))
    for (nx, ny) in ((x0 + 3, y0 + 3), (x1 - 5, y0 + 3), (x0 + 3, y1 - 5), (x1 - 5, y1 - 5)):
        cg.nail(cv, nx, ny)
    bar(cv, level)
    sign(cv, "BAKERY")
    return cv.im


def paint_upgrade(next_level):
    """The upgrade screen for buying next_level (2..4): the new treat, its recipe, the price."""
    key, name, need, ings, price = RECIPES[next_level - 1]
    cv = Canvas()
    body(cv)
    cv.rect(4, 14, 172, 127, OUT)
    cg.planks_horizontal(cv, 5, 15, 171, 126, WOOD, board=5, seed=8)
    # spotlight stage (rows 0-3)
    cg.panel(cv, 7, 17, 169, 89, hexc("#fde3ec"), hexc("#ffd3b0"), hexc("#fff2f6"))
    for y in range(18, 88):
        for x in range(8, 168):
            d = ((x - 88) / 52) ** 2 + ((y - 70) / 50) ** 2
            if d < 1 and (x + y) % 2 == 0:
                cv.put(x, y, hexc("#fff6dc", 120))
    # bunting across the top
    cols = [hexc("#f28aa6"), hexc("#ffd75e"), hexc("#8fd3c8"), hexc("#b39ddb"), hexc("#ffb27a")]
    for i in range(14):
        x = 11 + i * 11
        for k in range(5):
            for j in range(k, 9 - k):
                cv.put(x + j, 19 + k, cols[i % len(cols)])
    for x in range(8, 168):
        cv.put(x, 19, hexc("#fffaf0"))
    # ribbon "LEVEL n"
    word = f"LEVEL {next_level}"
    tw = cg.text_width(word, bold=True)
    rx0, rx1 = 88 - tw // 2 - 8, 88 + tw // 2 + 9
    cv.rect(rx0 - 4, 28, rx1 + 4, 41, OUT)
    cv.rect(rx0 - 3, 29, rx1 + 3, 40, PINK[2])
    cv.rect(rx0, 26, rx1, 40, OUT)
    cv.rect(rx0 + 1, 27, rx1 - 1, 39, PINK[1])
    cv.rect(rx0 + 1, 27, rx1 - 1, 28, PINK[0])
    cg.text(cv, word, 88 - tw // 2, 30, WHITE, hexc("#ffe8ee"), bold=True)
    # NEW! burst
    bx, by_ = 146, 40
    for a in range(16):
        ang = a / 16 * 2 * math.pi
        rr = 10 if a % 2 == 0 else 7
        for k in range(rr):
            cv.put(round(bx + math.cos(ang) * k), round(by_ + math.sin(ang) * k), GOLD[1] if k < rr - 1 else GOLD[2])
    for y in range(by_ - 6, by_ + 7):
        for x in range(bx - 6, bx + 7):
            if (x - bx) ** 2 + (y - by_) ** 2 <= 36:
                cv.put(x, y, GOLD[1])
    cg.text(cv, "NEW", bx - cg.text_width("NEW") // 2, by_ - 3, WHITE, outline=hexc("#a8701a"), shadow=False)
    # name plate (row 4)
    cv.rect(7, 89, 169, 107, OUT)
    cg.planks_horizontal(cv, 8, 90, 168, 106, SIGN + [hexc("#a8793e")], board=6, seed=17)
    cv.frame(8, 90, 168, 106, SIGN[2])
    cm.centred(cv, name, 88, 95, WHITE, hexc("#ffeac0"))
    # bar (row 5): back | recipe | UPGRADE price
    cv.rect(7, 107, 97, 125, OUT)
    cg.planks_horizontal(cv, 8, 108, 96, 124, SIGN + [hexc("#9c7040")], board=4, seed=12)
    cv.frame(7, 107, 25, 125, OUT)
    cg.back_arrow(cv, 12, 112)
    n = len(ings)
    step = 20 if n < 3 else 17
    x = 28
    for i, (ing, cnt) in enumerate(ings):
        icon(ing, 14).paste(cv, x, 108)
        cg.text(cv, str(cnt), x + 10, 117, WHITE, outline=OUT, shadow=False)
        x += step
        if i < n - 1:
            cg.text(cv, "+", x - 5, 113, WHITE, outline=OUT, shadow=False)
    mg.small_arrow(cv, x - 3, 114)
    icon(key, 14).paste(cv, x + 4, 109)
    mg.button(cv, 98, 107, 169, 125, GREEN)
    price = UPGRADE_PRICES[next_level].lstrip("$")
    tw = 7 + cg.text_width(price)
    px0 = 134 - tw // 2
    coin(cv, px0, 112)
    cg.text(cv, price, px0 + 7, 112, WHITE, hexc("#e2e2e2"), outline=OUT, shadow=False)
    sign(cv, "UPGRADE")
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# Where each item goes: its slot and the GUI point its texture's centre lands on (the model's gui translation).
ITEMS = {
    "mix": {"slot": 10, "centre": (34, 46)},
    "bake": {"slot": 13, "centre": (88, 46)},
    "ready": {"slot": 16, "centre": (142, 46)},
    "status": {"slot": 31, "centre": (88, 87)},
    "glow_bake": {"slot": 28, "centre": (34, 89)},
    "tab": {"slot": None, "centre": None},           # in the chosen tab's slot, centred on it
    "up": {"slot": 52, "centre": (146, 119)},
    "reveal": {"slot": 22, "centre": (88, 58)},
}
COUNT_SLOTS = {"mix": 20, "ready": 26}


def item_sets():
    out = {"bakery_oven_cold": ([oven(None, 0, 0, lit=False)], None, "bake"),
           "bakery_oven_warm": ([oven(None, 0, f) for f in range(6)], 2, "bake")}
    for key, *_ in RECIPES:
        for fill in range(5):
            out[f"bakery_mix_{key}_{fill}"] = ([bowl(key, fill)], None, "mix")
            out[f"bakery_ready_{key}_{fill}"] = ([rack(key, fill, f) for f in range(8)] if fill else [rack(key, 0, 0)], 3 if fill else None, "ready")
        for stage in range(1, 5):
            out[f"bakery_oven_{key}_{stage}"] = ([oven(key, stage, f) for f in range(6)], 2, "bake")
        out[f"bakery_reveal_{key}"] = ([reveal(key, f) for f in range(8)], 3, "reveal")
    for kind in STATUS_WORDS:
        out[f"bakery_status_{kind}"] = ([timer(kind, f) for f in range(8)] if kind in ("on", "ready") else [timer(kind, 0)], 4 if kind in ("on", "ready") else None, "status")
    out["bakery_glow_bake"] = ([mg.glow(f) for f in range(8)], 2, "glow_bake")
    out["bakery_tab_on"] = ([tab_on(f) for f in range(8)], 2, "tab")
    out["bakery_up"] = ([up_arrow(f) for f in range(8)], 3, "up")
    return out


def slot_centre(slot):
    r, c = divmod(slot, 9)
    return 8 + 18 * c + 8, 18 + 18 * r + 8


def write_assets(out):
    tex_dir = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    itex = os.path.join(out, "assets/harvestmc/textures/item/bakery")
    mdir = os.path.join(out, "assets/harvestmc/models/item")
    idir = os.path.join(out, "assets/harvestmc/items")
    for d in (tex_dir, fonts, itex, mdir, idir):
        os.makedirs(d, exist_ok=True)
    pics = {}
    for lv in range(1, 5):
        pics[f"bakery_l{lv}"] = paint_main(lv)
    for lv in range(2, 5):
        pics[f"bakery_up{lv}"] = paint_upgrade(lv)
    for name, im in pics.items():
        im.save(os.path.join(tex_dir, f"{name}.png"))
    providers = [{"type": "space", "advances": {cm.SHIFT: -12}}]
    providers += [{"type": "bitmap", "file": f"harvestmc:font/gui/{name}.png", "height": H, "ascent": ASCENT, "chars": [GLYPHS[name]]}
                  for name in pics]
    with open(os.path.join(fonts, "bakery_gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    # inventory icons of the new goods (32 x 32, flat like item_loaf)
    gtex = os.path.join(out, "assets/harvestmc/textures/item")
    for key in ITEM_ICONS:
        name = f"item_{key}"
        item_icon(key).t.im.save(os.path.join(gtex, f"{name}.png"))
        with open(os.path.join(mdir, f"{name}.json"), "w") as f:
            json.dump({"parent": "minecraft:item/generated", "textures": {"layer0": f"harvestmc:item/{name}"}}, f, indent=2)
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"harvestmc:item/{name}"}}, f, indent=2)
    sets = item_sets()
    for name, (frames, ft, where) in sets.items():
        strip(frames).save(os.path.join(itex, f"{name}.png"))
        if ft:
            with open(os.path.join(itex, f"{name}.png.mcmeta"), "w") as f:
                json.dump({"animation": {"frametime": ft}}, f)
        spec = ITEMS[where]
        if spec["slot"] is not None:
            sx, sy = slot_centre(spec["slot"])
            gx, gy = spec["centre"]
        else:
            sx, sy, gx, gy = 0, 0, 0, 0
        scale = frames[0].n // 16
        model = {"parent": "minecraft:item/generated", "textures": {"layer0": f"harvestmc:item/bakery/{name}"},
                 "display": {"gui": {"rotation": [0, 0, 0], "translation": [gx - sx, sy - gy, 0], "scale": [scale, scale, scale]}}}
        with open(os.path.join(mdir, f"{name}.json"), "w") as f:
            json.dump(model, f, indent=2)
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"harvestmc:item/{name}"}, "oversized_in_gui": True}, f, indent=2)
    return pics, sets


# ---------------------------------------------------------------------------------------------------------------
# Previews: play the menus like the game would (needs Pillow).
def previews(pics, sets, dest, S=3):
    from PIL import Image as PI
    os.makedirs(dest, exist_ok=True)

    def to_pil(im):
        w, h = im.size
        p = PI.new("RGBA", (w, h))
        p.putdata([c for row in im.data for c in row])
        return p

    pp = {k: to_pil(v) for k, v in pics.items()}
    frames_of = {k: ([to_pil(f.im) for f in fr], ft) for k, (fr, ft, where) in sets.items()}

    def digits(layer, s, slot):
        r, c = divmod(slot, 9)
        x, y = 8 + 18 * c, 18 + 18 * r
        w = len(s) * 6
        tx, ty = x + 19 - 2 - w, y + 6 + 3
        for i, ch in enumerate(s):
            g = cg.FONT[ch]
            for gy, row in enumerate(g):
                for gx, v in enumerate(row):
                    if v == "#":
                        for (dx, dy, col) in ((1, 1, (63, 63, 63, 255)), (0, 0, (255, 255, 255, 255))):
                            layer.putpixel((tx + i * 6 + gx + dx - X0, ty + gy + dy - Y0), col)

    def frame(pic, items, counts, tick, hover=None):
        im = PI.new("RGBA", (W + 24, H + 24), (38, 48, 38, 255))
        im.alpha_composite(pp[pic], (12, 12))
        layer = PI.new("RGBA", (W, H))
        for name, where in items:
            fr, ft = frames_of[name]
            f = fr[(tick // ft) % len(fr)] if ft else fr[0]
            if isinstance(where, int):
                cx, cy = slot_centre(where)
            else:
                cx, cy = ITEMS[where]["centre"]
            half = f.width // 2
            layer.alpha_composite(f, (cx - half - X0, cy - half - Y0))
        for s, slot in counts:
            digits(layer, s, slot)
        im.alpha_composite(layer, (12, 12))
        return im.resize((im.width * S, im.height * S), PI.NEAREST)

    states = {
        "start": ("bakery_l1", [("bakery_mix_loaf_0", "mix"), ("bakery_oven_cold", "bake"), ("bakery_ready_loaf_0", "ready"),
                                ("bakery_status_empty", "status"), ("bakery_glow_bake", "glow_bake"), ("bakery_tab_on", 46)], [("0", 20), ("0", 26)]),
        "baking": ("bakery_l1", [("bakery_mix_loaf_3", "mix"), ("bakery_oven_loaf_3", "bake"), ("bakery_ready_loaf_2", "ready"),
                                 ("bakery_status_on", "status"), ("bakery_tab_on", 46), ("bakery_up", "up")], [("11", 20), ("6", 26)]),
        "cakes": ("bakery_l4", [("bakery_mix_velvet_cake_2", "mix"), ("bakery_oven_velvet_cake_2", "bake"), ("bakery_ready_velvet_cake_3", "ready"),
                                ("bakery_status_on", "status"), ("bakery_tab_on", 49)], [("4", 20), ("3", 26)]),
        "upgrade": ("bakery_up2", [("bakery_reveal_bun", "reveal")], []),
    }
    out = {}
    for key, (pic, items, counts) in states.items():
        fr = [frame(pic, items, counts, t) for t in range(48)]
        fr[0].save(os.path.join(dest, f"bakery_{key}.png"))
        fr[0].save(os.path.join(dest, f"bakery_{key}.gif"), save_all=True, append_images=fr[1:], duration=50, loop=0, disposal=1)
        out[key] = fr
    return out


if __name__ == "__main__":
    pictures, item_frames = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(pictures, item_frames, sys.argv[sys.argv.index("--previews") + 1])
    print(len(item_frames), "items,", len(pictures), "pictures")
