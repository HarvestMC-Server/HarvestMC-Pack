"""The farmhouse menu (click your farmhouse, or /farm): the front of a cosy yellow farmhouse with a red shingle roof, a
brick chimney, little shuttered windows, a cat on the roof and a FARMHOUSE sign. On the wall inside:

  EXPAND     slots cols 0-4, rows 0-3   your plot from above in its fence with arrows out to where it can grow; the
                                        plugin writes the size on the stake sign (line 59) and the next price on the
                                        tag below (line 76)
  buttons    row 4: HOME, VISIT, the GATE (cols 2-3, the plugin writes OPEN / SHUT on it, line 95), TEAM
             row 5: the front door (close), a coin and your balance (line 113)
  TASKS      slots cols 5-8, rows 0-1   a cork board with pinned notes; how many tasks are ready (line 40)
  MARKET     slots cols 5-8, rows 2-3   a market stall with crates of produce
  TRACTORS   slots cols 5-8, rows 4-5   a red tractor heading home along a dirt track (recall)

Panels whose feature isn't unlocked yet get a dark veil with a padlock: glyphs of the same font that the plugin draws
over them. Like the coop and pets menus the window is a chest whose title draws one picture (its own font
harvestmc:farm_gui, with the pen-moving space characters of harvestmc:gui); the text lines gui_t40, t59, t76, t95 and
t113 are the ones the coop and pets menus already add to the pack.

Standalone: python3 farm_gui.py <out dir> [--previews <dir>]. Original art, painted in code.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
import coop_menus as cm  # noqa: E402
import pets_gui as pg  # noqa: E402
from coop_gui import Image, hexc, OUT, SHADOW, WHITE, TRIM, WOOD, SIGN, HAY  # noqa: E402

X0, Y0, W, H = -4, -26, 184, 252
ASCENT = 13 - Y0
PICTURE = ""
# The veils over locked panels: glyph and the panel's box (GUI x0, y0, x1, y1).
VEILS = {"expand": ("", (7, 17, 97, 89)), "tasks": ("", (97, 17, 169, 53)), "market": ("", (97, 53, 169, 89))}

SIDING = [hexc("#c9ad5e"), hexc("#e2cb80"), hexc("#f1df9d"), hexc("#fff3c6"), hexc("#b0934a")]   # dark, mid, base, light, seam
SHINGLE = [hexc("#6a281e"), hexc("#873728"), hexc("#a24632"), hexc("#bd5c45")]
BRICK = [hexc("#7e3627"), hexc("#a24c38"), hexc("#bf6650"), hexc("#d9c3a2")]                      # dark, base, light, mortar
SHUTTER = [hexc("#2d6a3a"), hexc("#46914f"), hexc("#66ae69")]
GLASS = [hexc("#5aa7d6"), hexc("#8fd0f2"), hexc("#d4f0ff")]
SOIL = [hexc("#55351f"), hexc("#6e4528"), hexc("#875833")]
PAPER = [hexc("#fffaf0"), hexc("#efe4cc")]
CORK = [hexc("#a46b3a"), hexc("#bf8550"), hexc("#d49d68")]
RED = [hexc("#8f2219"), hexc("#c3382a"), hexc("#e2563f"), hexc("#f58a6e")]
SKY = (hexc("#a9dcff"), hexc("#e3f4ff"))

EXPAND = VEILS["expand"][1]
TASKS = VEILS["tasks"][1]
MARKET = VEILS["market"][1]
TRACTORS = (97, 89, 169, 125)


def blob(cv, pts, outline=OUT):
    """Draws {(x, y): colour} with a dark 4-way outline round the whole shape."""
    if outline is not None:
        for (px, py) in pts:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (px + dx, py + dy) not in pts:
                    cv.put(px + dx, py + dy, outline)
    for q, c in pts.items():
        cv.put(*q, c)


def disc(cx, cy, r):
    return [(x, y) for y in range(math.floor(cy - r), math.ceil(cy + r) + 1)
            for x in range(math.floor(cx - r), math.ceil(cx + r) + 1) if (x - cx) ** 2 + (y - cy) ** 2 <= r * r]


# ---------------------------------------------------------------------------------------------------------------
# The house
PEAK_X, PEAK_Y, EAVE_Y = 88, -21, 0


def roof_top(x):
    return round(PEAK_Y + (EAVE_Y - PEAK_Y) * min(1.0, abs(x - PEAK_X) / 92))


def chimney(cv):
    x0, x1, top = 146, 157, -19
    bottom = roof_top(x0) + 3
    for y in range(top, bottom):
        row = (y - top) // 3
        for x in range(x0, x1):
            c = BRICK[1]
            if (y - top) % 3 == 2:
                c = BRICK[3]
            elif (x - x0 + (3 if row % 2 else 0)) % 6 == 5:
                c = BRICK[3]
            elif x == x0:
                c = BRICK[2]
            elif x == x1 - 1:
                c = BRICK[0]
            cv.put(x, y, c)
        cv.put(x0 - 1, y, OUT)
        cv.put(x1, y, OUT)
    cv.rect(x0 - 2, top - 3, x1 + 2, top, OUT)                     # the cap
    cv.rect(x0 - 1, top - 2, x1 + 1, top - 1, hexc("#8a8f99"))
    cv.rect(x0 - 1, top - 1, x1 + 1, top, hexc("#5f646d"))
    # smoke curling away to the right
    for (cx, cy, r, c) in ((153, -25, 2.2, hexc("#e9edf2")), (159, -26, 2.6, hexc("#f4f6f9")), (166, -25, 1.8, hexc("#dfe4ea"))):
        pts = {q: c for q in disc(cx, cy, r)}
        blob(cv, pts, hexc("#9aa2ad"))


def roof(cv):
    """A wide gable roof of red shingles with a white fascia along its edge."""
    r = random.Random(17)
    shade = {}
    for x in range(-4, 180):
        t = roof_top(x)
        for y in range(t, EAVE_Y + 1):
            row = (y + 40) // 3
            col = (x + (row % 2) * 3 + 40) // 6
            if (row, col) not in shade:
                shade[(row, col)] = r.choice([SHINGLE[2], SHINGLE[2], SHINGLE[1], SHINGLE[3]])
            c = shade[(row, col)]
            if (y + 40) % 3 == 2:
                c = SHINGLE[0]
            elif (x + (row % 2) * 3 + 40) % 6 == 0:
                c = SHINGLE[1]
            cv.put(x, y, c)
        cv.put(x, t - 1, OUT)
        cv.put(x, t, TRIM[0])
        cv.put(x, t + 1, TRIM[1])
    # the fascia board under the eaves
    cv.rect(-4, EAVE_Y + 1, 180, EAVE_Y + 3, TRIM[0])
    cv.rect(-4, EAVE_Y + 3, 180, EAVE_Y + 4, TRIM[2])
    cv.rect(-4, EAVE_Y + 4, 180, EAVE_Y + 5, OUT)
    for x in (-4, 179):
        for y in range(roof_top(x) - 1, EAVE_Y + 5):
            cv.put(x, y, OUT)


def window(cv, cx, y0):
    """A little window with a white frame, a cross bar and green shutters; 20 wide, 9 tall."""
    cv.rect(cx - 6, y0, cx + 6, y0 + 9, TRIM[0])
    for y in range(y0 + 1, y0 + 8):
        for x in range(cx - 5, cx + 5):
            cv.put(x, y, GLASS[1] if (x - cx) + (y - y0) < 2 else GLASS[0])
    cv.put(cx - 4, y0 + 2, GLASS[2])
    cv.put(cx - 3, y0 + 2, GLASS[2])
    cv.put(cx - 4, y0 + 3, GLASS[2])
    cv.rect(cx - 5, y0 + 4, cx + 5, y0 + 5, TRIM[0])
    cv.rect(cx, y0 + 1, cx + 1, y0 + 8, TRIM[0])
    cv.rect(cx - 6, y0 + 8, cx + 6, y0 + 9, TRIM[2])
    for sx in (cx - 10, cx + 6):
        cv.rect(sx, y0, sx + 4, y0 + 9, SHUTTER[1])
        cv.rect(sx, y0, sx + 1, y0 + 9, SHUTTER[2])
        for y in range(y0 + 1, y0 + 9, 2):
            cv.rect(sx + 1, y, sx + 4, y + 1, SHUTTER[0])
    cv.frame(cx - 11, y0 - 1, cx + 11, y0 + 10, OUT)


CAT = [
    ".o...o.....",
    ".oo.oo.....",
    "ooooooo....",
    "oEoooEo....",
    "ooonooo..t.",
    ".ooooo...t.",
    ".owwwo..t..",
    "oowwwoo.t..",
    "ooowoooot..",
    "oooooooo...",
    ".WW.WW.....",
]
CAT_PAL = {"o": hexc("#f2a24a"), "w": hexc("#fff3e0"), "W": hexc("#fff3e0"), "E": hexc("#1e1612"),
           "n": hexc("#e57f9b"), "t": hexc("#d98a35")}


def house(cv):
    cv.rect(-1, 1, 177, 223, OUT)
    cg.planks_horizontal(cv, 0, 2, 176, 222, SIDING, board=4, seed=5)
    for (x0, x1) in ((0, 4), (172, 176)):                           # white corner boards
        cv.rect(x0, 2, x1, 222, TRIM[0])
        cv.rect(x1 - 1 if x0 == 0 else x0, 2, x1 if x0 == 0 else x0 + 1, 222, TRIM[2])
    cv.rect(0, 219, 176, 222, TRIM[0])
    cv.rect(0, 221, 176, 222, TRIM[2])
    # the wall the panels hang on
    cv.rect(4, 14, 172, 128, OUT)
    cg.planks_horizontal(cv, 5, 15, 171, 127, WOOD, board=5, seed=8)
    cm.inventory(cv, 222)


def garden(cv):
    """Bushes with flowers at the bottom corners and a strip of lawn under the house."""
    r = random.Random(4)
    pg.noise_fill(cv, -4, 223, 180, 226, pg.GRASS, seed=7)
    for x in range(-4, 180):
        cv.put(x, 222, OUT)
    for (cx, cy, rad) in ((-1, 216, 7.5), (8, 220, 5.5), (177, 214, 8.0), (167, 220, 5.0)):
        pts = {}
        for (x, y) in disc(cx, cy, rad):
            d = (x - cx + 2) + (y - cy + 2)
            pts[(x, y)] = hexc("#7cc457") if d < -3 else hexc("#4f9a36") if d > 4 else hexc("#62ad44")
        blob(cv, pts, hexc("#2c5a1e"))
        for _ in range(4):
            fx, fy = round(cx + r.uniform(-rad + 2, rad - 2)), round(cy + r.uniform(-rad + 2, rad - 3))
            col = r.choice([hexc("#ff9ec7"), hexc("#ffe066"), hexc("#ffffff")])
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cv.put(fx + dx, fy + dy, col)
            cv.put(fx, fy, hexc("#f2a33a"))


def top_sign(cv):
    sx0, sy0, sx1, sy1 = 34, -14, 142, 11
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    cm.centred(cv, "FARMHOUSE", (sx0 + sx1) // 2, sy0 + 9, WHITE, hexc("#ffeac0"))
    # a sprig of wheat at each end of the sign
    for (wx, d) in ((sx0 + 8, 1), (sx1 - 9, -1)):
        for k in range(8):
            cv.put(wx, sy0 + 17 - k, hexc("#7a8a2a") if k < 4 else HAY[3])
        for k in range(3):
            for s in (-1, 1):
                cv.put(wx + s, sy0 + 10 - 2 * k, HAY[1])
                cv.put(wx + s, sy0 + 11 - 2 * k, HAY[2])
        cv.put(wx, sy0 + 8, HAY[0])
        cv.put(wx, sy0 + 7, HAY[0])


# ---------------------------------------------------------------------------------------------------------------
# EXPAND: the plot from above
def arrow(cv, x, y, direction):
    """A little green arrow; direction l / r / u / d. Its tip is at x, y."""
    pts = {}
    green, light = hexc("#63d465"), hexc("#b9f5a8")
    for k in range(4):                     # the head
        for s in range(-k, k + 1):
            pts[{"l": (x + k, y + s), "r": (x - k, y + s), "u": (x + s, y + k), "d": (x + s, y - k)}[direction]] = green
    for k in range(4, 7):                  # the shaft
        for s in (-1, 0, 1):
            pts[{"l": (x + k, y + s), "r": (x - k, y + s), "u": (x + s, y + k), "d": (x + s, y - k)}[direction]] = green
    blob(cv, pts)
    tip = {"l": (x + 1, y - 1), "r": (x - 1, y - 1), "u": (x - 1, y + 1), "d": (x - 1, y - 1)}[direction]
    cv.put(*tip, light)


def expand_panel(cv):
    x0, y0, x1, y1 = EXPAND
    cv.rect(x0, y0, x1, y1, OUT)
    # header boards
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y0 + 12, SIGN + [hexc("#a8793e")], board=11, seed=51)
    cv.rect(x0 + 1, y0 + 12, x1 - 1, y0 + 13, OUT)
    cm.centred(cv, "EXPAND", (x0 + x1) // 2, y0 + 3, WHITE, hexc("#ffeac0"))
    # meadow
    fy0, fy1 = y0 + 13, 71
    pg.noise_fill(cv, x0 + 1, fy0, x1 - 1, fy1, pg.GRASS, seed=61, flowers=5)
    # where it can grow: a dashed line
    gx0, gy0, gx1, gy1 = 11, 32, 93, 70
    for x in range(gx0, gx1):
        if (x // 2) % 2 == 0:
            cv.put(x, gy0, hexc("#fff1a8"))
            cv.put(x, gy1 - 1, hexc("#fff1a8"))
    for y in range(gy0, gy1):
        if (y // 2) % 2 == 0:
            cv.put(gx0, y, hexc("#fff1a8"))
            cv.put(gx1 - 1, y, hexc("#fff1a8"))
    # the plot: tilled rows inside a white fence
    px0, py0, px1, py1 = 23, 38, 81, 65
    for y in range(py0, py1):
        for x in range(px0, px1):
            cv.put(x, y, SOIL[2] if (y - py0) % 3 == 0 else SOIL[1] if (y - py0) % 3 == 1 else SOIL[0])
    r = random.Random(9)
    for y in range(py0 + 1, py1, 3):
        for x in range(px0 + 2, px1 - 1, 3):
            if r.random() < 0.85:
                cv.put(x, y, hexc("#7bd14f"))
                cv.put(x, y - 1, hexc("#b4ef7c") if r.random() < 0.5 else hexc("#7bd14f"))
    cv.frame(px0 - 1, py0 - 1, px1 + 1, py1 + 1, TRIM[0])
    cv.frame(px0 - 2, py0 - 2, px1 + 2, py1 + 2, OUT)
    for x in range(px0 - 1, px1 + 1, 4):
        cv.put(x, py0 - 1, TRIM[2])
        cv.put(x, py1, TRIM[2])
    for y in range(py0 - 1, py1 + 1, 4):
        cv.put(px0 - 1, y, TRIM[2])
        cv.put(px1, y, TRIM[2])
    # a tiny farmhouse at the top of the plot
    hx, hy = 46, 39
    blob(cv, {**{(hx + k, hy + 4 - k2): RED[1] for k in range(12) for k2 in range(5) if abs(k - 5.5) <= 6 - k2 * 1.2},
              **{(hx + k, hy + 5 + j): hexc("#fff1c9") for k in range(1, 11) for j in range(5)}})
    cv.rect(hx + 4, hy + 6, hx + 7, hy + 10, hexc("#7a4a24"))
    cv.put(hx + 2, hy + 6, GLASS[1])
    cv.put(hx + 9, hy + 6, GLASS[1])
    for k in range(12):
        if abs(k - 5.5) <= 6:
            cv.put(hx + k, hy + 4, RED[2])
    # arrows out to the dashed line
    arrow(cv, 13, 51, "l")
    arrow(cv, 90, 51, "r")
    arrow(cv, 52 - 14, 33, "u")
    arrow(cv, 52 + 14, 33, "u")
    # the stake sign the plugin writes the size on (line 59, centred on x 52)
    sx0, sy0, sx1, sy1 = 32, 57, 73, 68
    cv.rect(51, sy1, 53, 71, WOOD[1])
    cv.rect(sx0 + 1, sy0 + 1, sx1 + 1, sy1 + 1, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[0])
    cv.rect(sx0 + 1, sy1 - 2, sx1 - 1, sy1 - 1, SIGN[1])
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy0 + 2, SIGN[3])
    # the strip under the meadow: an up arrow and the price tag (line 76, centred on x 59)
    cv.rect(x0 + 1, fy1, x1 - 1, fy1 + 1, OUT)
    cg.planks_horizontal(cv, x0 + 1, fy1 + 1, x1 - 1, y1 - 1, WOOD, board=6, seed=71)
    cg.up_arrow(cv, 11, 76)
    cm.tag(cv, 59, 74, w=70, h=11)


# ---------------------------------------------------------------------------------------------------------------
# TASKS: a cork board
def note(cv, x0, y0, x1, y1, paper, pin, lines=True):
    cv.rect(x0 + 1, y0 + 1, x1 + 1, y1 + 1, SHADOW)
    cv.rect(x0, y0, x1, y1, OUT)
    cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, paper)
    cv.rect(x0 + 1, y1 - 2, x1 - 1, y1 - 1, cm.mix(paper, (120, 100, 70, 255), 0.18))
    if lines:
        for y in range(y0 + 4, y1 - 2, 2):
            for x in range(x0 + 2, x1 - 2):
                if (x * 7 + y * 3) % 11 != 0:
                    cv.put(x, y, hexc("#9db0cc"))
    cx = (x0 + x1) // 2
    cv.put(cx, y0, pin)
    cv.put(cx + 1, y0, pin)
    cv.put(cx, y0 - 1, cm.mix(pin, (255, 255, 255, 255), 0.5))
    cv.put(cx + 1, y0 - 1, pin)
    cv.put(cx + 1, y0 + 1, OUT)


def tasks_panel(cv):
    x0, y0, x1, y1 = TASKS
    cv.rect(x0, y0, x1, y1, OUT)
    cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, WOOD[2])
    cv.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 2, WOOD[3])
    cv.rect(x0 + 1, y1 - 2, x1 - 1, y1 - 1, WOOD[1])
    cv.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, OUT)
    r = random.Random(81)
    for y in range(y0 + 4, y1 - 4):
        for x in range(x0 + 4, x1 - 4):
            n = r.random()
            cv.put(x, y, CORK[0] if n < 0.16 else CORK[2] if n > 0.85 else CORK[1])
    note(cv, 101, 22, 113, 33, hexc("#fff7c2"), hexc("#3d8fe0"))
    note(cv, 153, 21, 165, 31, hexc("#ffe3ec"), hexc("#3fb34f"))
    cm.centred(cv, "TASKS", (x0 + x1) // 2, y0 + 5, WHITE, hexc("#ffeac0"))
    note(cv, 106, 37, 161, 50, PAPER[0], hexc("#e0473a"), lines=False)   # the plugin writes on this one (line 40)


# ---------------------------------------------------------------------------------------------------------------
# MARKET: a stall with crates
def crate(cv, x0, kind):
    y0 = 71
    r = random.Random(x0)
    # produce heaped above the crate
    pts = {}
    if kind == "wheat":
        for x in range(x0 + 1, x0 + 17):
            h = 4 + (x * 5) % 3
            for k in range(h):
                pts[(x, y0 - k)] = HAY[1] if k < h - 1 else HAY[0]
            if x % 2:
                pts[(x, y0 - h)] = HAY[2]
    elif kind == "carrot":
        for i, x in enumerate(range(x0 + 2, x0 + 16, 3)):
            for k in range(4):
                for dx in range(-1 if k < 3 else 0, 2 if k < 3 else 1):
                    pts[(x + dx, y0 - 3 + k)] = hexc("#f08a24") if dx < 1 else hexc("#c9661a")
            pts[(x, y0 - 4)] = hexc("#58b23a")
            pts[(x - 1, y0 - 5)] = hexc("#58b23a")
            pts[(x + 1, y0 - 5)] = hexc("#7fd457")
    else:
        for cx in (x0 + 4, x0 + 9, x0 + 14, x0 + 6.5, x0 + 11.5):
            top = cx in (x0 + 6.5, x0 + 11.5)
            for q in disc(cx, y0 - (5 if top else 2), 2.3):
                pts[q] = RED[1] if q[0] > cx else RED[2]
            pts[(round(cx - 1), y0 - (6 if top else 3))] = RED[3]
            pts[(round(cx), y0 - (8 if top else 5))] = hexc("#5a3a22")
    blob(cv, pts)
    # the crate
    cv.rect(x0, y0, x0 + 18, y0 + 6, OUT)
    cv.rect(x0 + 1, y0 + 1, x0 + 17, y0 + 5, WOOD[3])
    cv.rect(x0 + 1, y0 + 3, x0 + 17, y0 + 4, WOOD[2])
    for x in (x0 + 1, x0 + 16):
        cv.rect(x, y0 + 1, x + 1, y0 + 5, WOOD[1])
    del r


def market_panel(cv):
    x0, y0, x1, y1 = MARKET
    cm.stall(cv, x0, y0, x1, y1)
    for (cx, kind) in ((102, "wheat"), (124, "carrot"), (146, "apple")):
        crate(cv, cx, kind)
    cv.rect(x0 + 1, 77, x1 - 1, 79, WOOD[3])
    cv.rect(x0 + 1, 79, x1 - 1, 80, OUT)
    cg.planks_horizontal(cv, x0 + 1, 80, x1 - 1, y1 - 1, WOOD, board=4, seed=91)
    cm.centred(cv, "MARKET", (x0 + x1) // 2, 81, WHITE, hexc("#ffeac0"), bold=False)


# ---------------------------------------------------------------------------------------------------------------
# TRACTORS: a red tractor on a dirt track
def wheel(cv, cx, cy, rad):
    pts = {}
    for (x, y) in disc(cx, cy, rad):
        d = math.hypot(x - cx, y - cy)
        c = hexc("#2b2b30") if d > rad * 0.55 else hexc("#c9ccd3") if d > rad * 0.25 else hexc("#7b808a")
        if d > rad - 1.2 and (round(math.degrees(math.atan2(y - cy, x - cx))) // 30) % 2 == 0:
            c = hexc("#45454c")
        pts[(x, y)] = c
    blob(cv, pts)


def tractor_panel(cv):
    x0, y0, x1, y1 = TRACTORS
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        cv.rect(x0 + 1, y, x1 - 1, y + 1, cm.mix(SKY[0], SKY[1], (y - y0) / 18) if y < 108 else hexc("#000000"))
    for x in range(x0 + 1, x1 - 1):                          # hills
        hy = 104 + round(2.5 * math.sin((x - x0) / 7.0))
        for y in range(hy, 110):
            cv.put(x, y, hexc("#9bd37a") if y < hy + 2 else hexc("#86c466"))
    pg.noise_fill(cv, x0 + 1, 110, x1 - 1, y1 - 1, pg.GRASS, seed=97, flowers=3)
    for y in range(115, 122):                                # the dirt track
        for x in range(x0 + 1, x1 - 1):
            cv.put(x, y, SOIL[2] if y in (115, 121) else SOIL[1] if y in (117, 119) else hexc("#9a6a3e"))
    for (cx, cy) in ((107, 95), (160, 94)):                  # clouds
        cv.rect(cx - 5, cy, cx + 5, cy + 2, WHITE)
        cv.rect(cx - 3, cy - 1, cx + 3, cy, WHITE)
    cg.text(cv, "RECALL", x0 + 4, y0 + 4, WHITE, hexc("#ffeac0"))
    cg.back_arrow(cv, x0 + 5, y0 + 13)
    # the tractor, facing left (home)
    body = {}
    for x in range(128, 149):                                # hood
        for y in range(105, 113):
            body[(x, y)] = RED[2] if y == 105 else RED[1]
    for y in range(106, 112, 2):                             # grille
        body[(128, y)] = hexc("#e8e8ee")
        body[(129, y)] = hexc("#9aa0ab")
    for x in range(141, 161):                                # seat body
        for y in range(106, 113):
            body[(x, y)] = RED[1]
    for x in range(145, 160):                                # cabin posts and window
        for y in range(97, 106):
            body[(x, y)] = GLASS[1] if 146 < x < 158 and 98 < y else RED[1]
    for x in range(143, 162):                                # roof
        for y in range(95, 98):
            body[(x, y)] = RED[0] if y == 97 else RED[2]
    blob(cv, body)
    cv.put(148, 100, GLASS[2])
    cv.put(149, 99, GLASS[2])
    for x in range(146, 158):
        cv.put(x, 105, RED[0])
    cv.rect(137, 99, 139, 105, hexc("#3a3a40"))              # exhaust
    cv.put(137, 98, OUT)
    cv.put(138, 98, OUT)
    for (cx, cy, rr) in ((139.5, 95.5, 1.4), (142.5, 92.5, 1.1)):
        blob(cv, {q: hexc("#eef1f5") for q in disc(cx, cy, rr)}, hexc("#9aa2ad"))
    wheel(cv, 155, 114, 7.2)
    wheel(cv, 132, 117, 4.2)
    for x in range(146, 164):                                # fender
        if abs(x - 155) <= 8:
            cv.put(x, 105 + (0 if abs(x - 155) < 6 else 1), RED[1])


# ---------------------------------------------------------------------------------------------------------------
# The buttons
HOUSE = [
    ".....rr.....",
    "....rRRr....",
    "...rRRRRr...",
    "..rRRRRRRr..",
    ".rRRRRRRRRr.",
    "rrrrrrrrrrrr",
    ".WWWWWWWWWW.",
    ".WbWWWWddWW.",
    ".WWWWWWddWW.",
    ".WWWWWWddWW.",
]
HOUSE_PAL = {"r": RED[1], "R": RED[2], "W": hexc("#fff1c9"), "b": GLASS[0], "d": hexc("#7a4a24")}
TEAM = [
    "..hhh....yyy..",
    ".hsssh..ysssy.",
    ".ssEss..ssEss.",
    "..sss....sss..",
    ".bbbbb..ggggg.",
    "bbbbbbbggggggg",
    "bbbbbbbggggggg",
]
TEAM_PAL = {"h": hexc("#6b4425"), "y": hexc("#f2c94c"), "s": hexc("#f5c9a0"), "E": hexc("#5a3a22"),
            "b": hexc("#4a8fe0"), "g": hexc("#58b23a")}
FRONT_DOOR = [
    "TTTTTTTTTT",
    "TGGGGGGGGT",
    "TGbbGGbbGT",
    "TGbbGGbbGT",
    "TGGGGGGGGT",
    "TGggGGggGT",
    "TGggGGgkGT",
    "TGggGGggGT",
    "TGGGGGGGGT",
    "TGggGGggGT",
    "TGggGGggGT",
    "TTTTTTTTTT",
]
FRONT_DOOR_PAL = {"T": TRIM[0], "G": SHUTTER[1], "g": SHUTTER[0], "b": GLASS[1], "k": hexc("#ffd23f")}
COIN_ICON = [
    "..ccccc..",
    ".cCLLCCc.",
    "cCLCCCCdc",
    "cLCCDCCdc",
    "cCCCDCCdc",
    "cCCCDCCdc",
    "cCCCCCddc",
    ".cdddddc.",
    "..ccccc..",
]
COIN_PAL = {"c": cm.COIN[3], "C": cm.COIN[1], "L": cm.COIN[0], "d": cm.COIN[2], "D": cm.COIN[3]}


def spyglass(cv, x0, y0):
    """A brass spyglass lying corner to corner, about 13 x 13."""
    pts = {}
    for i in range(60):
        t = i / 59
        cx, cy = x0 + 1.5 + 10 * t, y0 + 11.5 - 10 * t
        rad = 1.3 + 1.0 * t
        band = t < 0.12 or 0.46 < t < 0.56 or t > 0.88
        for q in disc(cx, cy, rad):
            light = (q[0] - cx) - (q[1] - cy) < -0.6
            pts[q] = (hexc("#f2cf6b") if light else hexc("#c9922e")) if band else (hexc("#8a5a32") if light else hexc("#5a3a22"))
    blob(cv, pts)
    cv.put(x0 + 12, y0 + 1, GLASS[2])
    cv.put(x0 + 11, y0 + 1, GLASS[1])


def gate(cv, x0, x1, y0, y1):
    """A wooden gate between two posts with a sign hung on it (the plugin writes OPEN / SHUT on line 95)."""
    for (px0, px1) in ((x0 + 1, x0 + 4), (x1 - 4, x1 - 1)):
        cv.rect(px0, y0 + 1, px1, y1 - 1, WOOD[1])
        cv.rect(px0, y0 + 1, px0 + 1, y1 - 1, WOOD[3])
        cv.rect(px0 - 1, y0 + 1, px0, y1 - 1, OUT)
        cv.rect(px1, y0 + 1, px1 + 1, y1 - 1, OUT)
    for ry in (y0 + 3, y1 - 5):
        cv.rect(x0 + 5, ry, x1 - 5, ry + 2, TRIM[0])
        cv.rect(x0 + 5, ry + 2, x1 - 5, ry + 3, TRIM[2])
    sx0, sy0, sx1, sy1 = x0 + 4, y0 + 4, x1 - 4, y1 - 3
    cv.rect(sx0 + 1, sy0 + 1, sx1 + 1, sy1 + 1, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, WOOD, board=11, seed=33)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, WOOD[1])


def buttons(cv):
    cm.bar(cv, 7, 97, 89, 107)
    cm.bar(cv, 7, 97, 107, 125)
    for x in (25, 43, 79):
        cv.rect(x, 90, x + 1, 106, OUT)
    cv.rect(25, 108, 26, 124, OUT)
    cg.sprite(cv, HOUSE, HOUSE_PAL, 10, 93)
    spyglass(cv, 28, 92)
    gate(cv, 43, 80, 89, 107)
    cg.sprite(cv, TEAM, TEAM_PAL, 81, 94)
    cg.sprite(cv, FRONT_DOOR, FRONT_DOOR_PAL, 11, 110)
    cg.sprite(cv, COIN_ICON, COIN_PAL, 29, 111)
    # a dark board for the balance (line 113, centred on x 68)
    bx0, by0, bx1, by1 = 41, 109, 95, 123
    cv.rect(bx0, by0, bx1, by1, OUT)
    for y in range(by0 + 1, by1 - 1):
        cv.rect(bx0 + 1, y, bx1 - 1, y + 1, cm.mix(hexc("#5b3a22"), hexc("#4a2e1a"), (y - by0) / (by1 - by0)))
    cv.frame(bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, hexc("#7a5234"))


def paint():
    cv = cm.Canvas(H)
    house(cv)
    roof(cv)
    chimney(cv)
    roof_cat(cv)
    window(cv, 21, 4)
    window(cv, 155, 4)
    expand_panel(cv)
    tasks_panel(cv)
    market_panel(cv)
    tractor_panel(cv)
    buttons(cv)
    garden(cv)
    top_sign(cv)
    return cv.im


def roof_cat(cv):
    x = 10
    cg.sprite(cv, CAT, CAT_PAL, x, roof_top(x + 4) - 11)


# ---------------------------------------------------------------------------------------------------------------
# The veil over a locked panel
LOCK = [
    "...sssss...",
    "..sSSSSSs..",
    ".sS.....Ss.",
    ".sS.....Ss.",
    ".sS.....Ss.",
    "ggggggggggg",
    "gGLGGGGGGGg",
    "gGLGkkkGGGg",
    "gGGGkkkGGGg",
    "gGGGGkGGGGg",
    "gGGGGkGGGGg",
    "gGGGGGGGGGg",
    "ggggggggggg",
]
LOCK_PAL = {"s": hexc("#7d838e"), "S": hexc("#dfe3ea"), "g": hexc("#b97a12"), "G": hexc("#f0b323"),
            "L": hexc("#fff3b0"), "k": hexc("#3a2414")}


def veil(w, h):
    im = Image((w, h))
    for y in range(h):
        for x in range(w):
            edge = min(x, y, w - 1 - x, h - 1 - y)
            im.data[y][x] = (14, 9, 5, 215 if edge == 0 else 165)
    sc = 2 if h >= 60 else 1
    lw, lh = len(LOCK[0]) * sc, len(LOCK) * sc
    lx, ly = (w - lw) // 2, (h - lh) // 2
    pts = {}
    for sy, row in enumerate(LOCK):
        for sx, ch in enumerate(row):
            if ch != ".":
                for dx in range(sc):
                    for dy in range(sc):
                        pts[(lx + sx * sc + dx, ly + sy * sc + dy)] = LOCK_PAL[ch]
    for (px, py) in list(pts):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (px + dx, py + dy)
            if q not in pts and 0 <= q[0] < w and 0 <= q[1] < h:
                im.data[q[1]][q[0]] = OUT
    for (px, py), c in pts.items():
        im.data[py][px] = c
    return im


def write_assets(out):
    tex = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(tex, exist_ok=True)
    os.makedirs(fonts, exist_ok=True)
    pic = paint()
    pic.save(os.path.join(tex, "farm.png"))
    providers = [{"type": "space", "advances": {cm.SHIFT: -12, **{cm.PLUS[i]: 2 ** i for i in range(9)},
                                                **{cm.MINUS[i]: -(2 ** i) for i in range(9)}}},
                 {"type": "bitmap", "file": "harvestmc:font/gui/farm.png", "height": H, "ascent": ASCENT, "chars": [PICTURE]}]
    veils = {}
    for key, (ch, (x0, y0, x1, y1)) in VEILS.items():
        im = pg.padded(veil(x1 - x0, y1 - y0), y0)
        im.save(os.path.join(tex, f"farm_veil_{key}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/farm_veil_{key}.png", "height": im.size[1], "ascent": 0, "chars": [ch]})
        veils[key] = (x0, y0, im)
    with open(os.path.join(fonts, "farm_gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    return pic, veils


# ---------------------------------------------------------------------------------------------------------------
# Previews: the picture with sample text written the way the plugin writes it.
def write_text(im, s, cx, y, colour):
    adv = sum(6 if c == " " else len(cm.FONT[c][0]) + 3 for c in s) - 2 * (len(s) - 1)
    pen = cx - (adv - 1) // 2
    for c in s:
        if c != " ":
            g = cm.char_image(c, 1)
            for yy in range(g.size[1]):
                for xx in range(g.size[0]):
                    p = g.data[yy][xx]
                    if p[3]:
                        q = (pen + xx - X0, y - 1 + yy - Y0)
                        if c == "$":
                            im.data[q[1]][q[0]] = p
                        else:
                            im.data[q[1]][q[0]] = tuple(round(p[i] * colour[i] / 255) for i in range(3)) + (255,)
        pen += (6 if c == " " else len(cm.FONT[c][0]) + 3) - 2


def previews(pic, veils, out):
    os.makedirs(out, exist_ok=True)
    scale = 3
    for name, texts, locked in (
            ("farm_menu", [("64X64", 52, 59, WHITE), ("NEXT $5K", 59, 76, WHITE), ("3 READY", 133, 40, hexc("#2f9e44")),
                           ("OPEN", 61, 95, hexc("#8cf08c")), ("$12.5K", 68, 113, WHITE)], ()),
            ("farm_menu_locked", [("SHUT", 61, 95, hexc("#ff8a80")), ("$250", 68, 113, WHITE)], ("expand", "tasks", "market"))):
        im = pic.copy()
        for (s, cx, y, c) in texts:
            write_text(im, s, cx, y, c)
        for key in locked:
            x0, y0, v = veils[key]
            over = Image(v.size)
            over.alpha_composite(v, (0, 0))
            im.alpha_composite(over, (x0 - X0, 13 - Y0))
        bg = Image(((W + 24) * scale, (H + 24) * scale), (40, 52, 40, 255))
        bg.alpha_composite(im.resize((W * scale, H * scale)), (12 * scale, 12 * scale))
        bg.save(os.path.join(out, name + ".png"))


if __name__ == "__main__":
    picture, veil_images = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(picture, veil_images, sys.argv[sys.argv.index("--previews") + 1])
    print("veils", {k: (v[0], v[2].size) for k, v in veil_images.items()})
