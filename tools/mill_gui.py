"""The mill's menu: three steps, left to right, so a new farmer sees at once what to do.

  1 WHEAT    cols 0-2 rows 0-2   the wheat waiting in the mill: a basket, fuller with more; its count on the corner
  2 FLOUR    cols 3-5 rows 0-2   the millstones (turning while they grind) pour flour into a sack; count on the corner
  3 DOUGH    cols 6-8 rows 0-2   the watering can beside a bowl (with the flour in it when there is some); the number
                                 under the can is the water in yours, and a dry can thinks of a water drop
  ADD WHEAT  cols 0-2 rows 3-4   green button: puts all your wheat in the mill
  status     cols 3-5 rows 3-4   an hourglass and one word: MILLING, EMPTY or FULL
  ADD WATER  cols 6-8 rows 3-4   blue button: pours water from your can on the flour and gives you the dough
  bar        row 5               close | 2 wheat -> flour, flour + water -> dough | demolish

Big green arrows lead from one step to the next, and while the mill is empty a ring of lights runs round ADD WHEAT.

Like the coop menu, the window is a 6-row chest whose title draws one picture (its own font harvestmc:mill_gui, moved
to the window's corner by the pen-moving space of harvestmc:gui). Everything that moves is an item (oversized_in_gui,
animated textures with .mcmeta), so the animation runs on the player's own computer: the server only swaps an item when
the mill's state changes. The plugin writes the counts as the stack size of invisible items in slots 20, 23 and 24.

Items (harvestmc:<name>, drawn 1:1: 48 x 48 at gui scale 3, 64 x 64 at scale 4; see ITEMS for slots and places):
  mill_wheat_0 .. 4                       wheat in the mill (0 = empty basket); the stalks sway
  mill_flour_0 .. 4 (+ _on)               flour in the sack; _on: the stones turn and flour pours in
  mill_bowl_<empty|flour>_<wet|dry>       the bowl (with flour or not) and the can (dry: it thinks of water)
  mill_bowl_pour                          just after ADD WATER: the can pours and the dough is kneaded
  mill_status_on / _empty / _full         MILLING (sand running) / EMPTY / FULL
  mill_glow_wheat                         the running lights round ADD WHEAT while the mill is empty
  mill_count_0 / mill_count_1             a count of 0 or 1 drawn like the game's own (in any slot)

Standalone: python3 mill_gui.py <out dir> [--previews <dir>]. Original art, painted in code; standard library only.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
import coop_menus as cm  # noqa: E402  (adds digits and more letters to the shared pixel font)
from coop_gui import Image, Canvas, hexc, OUT, SHADOW, WHITE, TRIM, WOOD, SIGN, HAY  # noqa: E402

X0, Y0, W, H = cg.X0, cg.Y0, cg.W, cg.H
ASCENT = cg.ASCENT
PICTURE = ""
N = 48                      # item texture size (gui scale 3 -> 48 GUI pixels, 1:1); big items are 64 at scale 4

STONE = [hexc("#5d564e"), hexc("#7b7369"), hexc("#999084"), hexc("#b8afa2"), hexc("#d6cfc3")]      # deep..top
WALL = [hexc("#bfb29a"), hexc("#d8cdb6"), hexc("#ebe2cf"), hexc("#f7f1e4"), hexc("#a39478")]       # dark, mid, base, light, mortar
CAP = [hexc("#3a281e"), hexc("#523829"), hexc("#694834"), hexc("#82593f")]
FLOUR = [hexc("#fffdf7"), hexc("#f3ebdb"), hexc("#ddd0b7"), hexc("#b9aa8e")]                       # light, base, shade, edge
CLOTH = [hexc("#fbf6ea"), hexc("#ece2cd"), hexc("#d3c4a5"), hexc("#a8956f")]
WATER = [hexc("#e2f6ff"), hexc("#9ad9ff"), hexc("#55b2f0"), hexc("#2f7cc2")]
CAN = [hexc("#9cc4ef"), hexc("#6d9fd8"), hexc("#4a7dbd"), hexc("#30558a")]                         # light..dark (blue tin)
GOLD = [hexc("#fff0a0"), hexc("#ffd23f"), hexc("#d99a22")]
DOUGH = [hexc("#fff6e2"), hexc("#f6e2bc"), hexc("#e3c58f"), hexc("#bf975c")]
WICKER = [hexc("#e8c27e"), hexc("#cf9f57"), hexc("#a8753a"), hexc("#7d5226")]
BOWL = [hexc("#c98d55"), hexc("#a96d3a"), hexc("#86512a"), hexc("#5f3618")]
GREEN = [hexc("#b9f5a8"), hexc("#63d465"), hexc("#3c9a3e"), hexc("#2a6e2c")]                       # light, base, dark, lip
BLUE = [hexc("#bfe6ff"), hexc("#5bb6f2"), hexc("#2f7cc2"), hexc("#1f5690")]
BOARD = [hexc("#4a2a12"), hexc("#6b3f1d"), hexc("#7d4c25"), hexc("#946036"), hexc("#3c2010")]
GLASS = [hexc("#eaf7ff"), hexc("#c3e3f5")]
SOFT = hexc("#a8977a")      # outline for loose flour and dust (lighter than OUT)


# ---------------------------------------------------------------------------------------------------------------
# An item texture (n x n).
class Tex:
    def __init__(self, n=N):
        self.n = n
        self.im = Image((n, n))
        self.d = self.im.data

    def put(self, x, y, c):
        x, y = int(math.floor(x)), int(math.floor(y))
        if c is not None and 0 <= x < self.n and 0 <= y < self.n:
            self.d[y][x] = c

    def get(self, x, y):
        return self.d[y][x] if 0 <= x < self.n and 0 <= y < self.n else (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.put(x, y, c)

    def ell(self, cx, cy, rx, ry, c):
        for y in range(self.n):
            for x in range(self.n):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.put(x, y, c)

    def outline(self, col=OUT):
        add = []
        for y in range(self.n):
            for x in range(self.n):
                if self.d[y][x][3]:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if self.get(x + dx, y + dy)[3] and self.get(x + dx, y + dy) != col:
                        add.append((x, y))
                        break
        for (x, y) in add:
            self.d[y][x] = col

    def dot(self, x, y, c, ring=SOFT):
        """A loose speck (grain, flour, a drop) drawn after the outline pass, with its own thin ring."""
        x, y = int(math.floor(x)), int(math.floor(y))
        if ring is not None:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if self.get(x + dx, y + dy)[3] == 0:
                    self.put(x + dx, y + dy, ring)
        self.put(x, y, c)


def strip(frames):
    n = frames[0].n
    out = Image((n, n * len(frames)))
    for i, f in enumerate(frames):
        for y in range(n):
            out.data[i * n + y] = f.im.data[y][:]
    return out


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


# ---------------------------------------------------------------------------------------------------------------
# Little pieces shared by the items and the picture.
def wheat_ear(put, x, y, ang, length=5, light=HAY[0], base=HAY[1], dark=HAY[3]):
    """A wheat head: kernels zig-zagging up a short stem, pointing along ang (radians, 0 = up)."""
    sx, sy = math.sin(ang), -math.cos(ang)
    px_, py_ = math.cos(ang), math.sin(ang)
    for i in range(length):
        cx, cy = x + sx * i, y + sy * i
        side = 1 if i % 2 else -1
        put(cx, cy, base if i < length - 1 else light)
        put(cx + px_ * side, cy + py_ * side, dark if i < 2 else base)
    put(x + sx * length, y + sy * length, light)


def ip(cv):
    """The picture canvas wants whole pixels: round the pieces' float positions down."""
    return lambda x, y, c: cv.put(int(math.floor(x)), int(math.floor(y)), c)


def stalk(put, x0, y0, x1, y1, c):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(int(n) + 1):
        put(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, c)


def drop_rows():
    return ["..#..", "..#..", ".###.", ".#L#.", "##L##", "#####", ".###."]


# ---------------------------------------------------------------------------------------------------------------
# Items.
WHEAT_STALKS = [0, 4, 7, 9, 11]
WHEAT_HEAP = [0, 1, 2, 3, 3]


def wheat(level, frame):
    """Step 1: a wicker basket with the wheat waiting in the mill (level 0 = empty, 4 = full). The stalks sway."""
    t = Tex()
    cx = 24
    sway = math.sin(frame / 8 * 2 * math.pi)
    r = random.Random(4)
    n = WHEAT_STALKS[level]
    for i in range(n):
        k = i - (n - 1) / 2
        bx = cx + k * (26 / max(1, n)) + r.uniform(-0.5, 0.5)
        lean = k * 0.11
        ln = (9 + 2 * level) + r.randint(-2, 2) - abs(k) * 0.6
        a = lean + sway * 0.12 * (0.6 + 0.4 * (ln / 15))
        tx, ty = bx + math.sin(a) * ln, 31 - math.cos(a) * ln
        stalk(t.put, bx, 31, tx, ty, hexc("#c9a64a"))
        wheat_ear(t.put, tx, ty, a, 5)
    # basket body: rounded tub, woven rows
    for y in range(29, 46):
        k = (y - 29) / 16
        half = 17 - k * k * 4
        for x in range(int(cx - half), int(cx + half)):
            row = (y - 29) // 3
            weave = ((x + row * 2) // 3) % 2
            c = WICKER[1] if weave else WICKER[0]
            if (y - 29) % 3 == 2:
                c = WICKER[2]
            if x < cx - half + 2:
                c = WICKER[2]
            if x > cx + half - 3:
                c = WICKER[3] if (y - 29) % 3 == 2 else WICKER[2]
            t.put(x, y, c)
    for x in range(cx - 17, cx + 17):
        t.put(x, 28, WICKER[0])
        t.put(x, 29, WICKER[1] if x % 3 else WICKER[2])
    if level == 0:
        # empty: the dark inside of the basket shows
        for x in range(cx - 15, cx + 15):
            t.put(x, 27, WICKER[3])
        for x in range(cx - 13, cx + 13):
            t.put(x, 26, WICKER[2])
    else:
        hh = WHEAT_HEAP[level]
        for x in range(cx - 14, cx + 14):
            h = hh + int(1.5 * math.sin((x - cx + 14) / 27 * math.pi) * hh / 2)
            for k in range(h):
                t.put(x, 28 - k, HAY[1] if k < h - 1 else HAY[0])
    t.outline()
    return t


def cylinder(t, cx, cy, rx, ry, depth, pal, seams=0, rot=0.0):
    """A stone disc seen from a little above: side with furrow seams, then the top face."""
    for x in range(round(cx - rx), round(cx + rx) + 1):
        dx = (x + 0.5 - cx) / rx
        if abs(dx) > 1:
            continue
        e = ry * math.sqrt(max(0.0, 1 - dx * dx))
        for y in range(int(cy), int(cy + e + depth) + 1):
            c = pal[2]
            if y >= cy + e + depth - 1:
                c = pal[0]
            elif dx > 0.55:
                c = pal[1]
            elif dx < -0.6:
                c = pal[3]
            t.put(x, y, c)
    for k in range(seams):
        a = rot + k * 2 * math.pi / seams
        if math.sin(a) <= 0.15:
            continue
        sx = cx + rx * math.cos(a)
        e = ry * math.sqrt(max(0.0, 1 - ((sx - cx) / rx) ** 2))
        for y in range(int(cy + e) + 1, int(cy + e + depth)):
            t.put(sx, y, pal[1])
    t.ell(cx, cy, rx, ry, pal[3])
    for x in range(round(cx - rx), round(cx + rx) + 1):
        dx = (x + 0.5 - cx) / rx
        if abs(dx) <= 1:
            t.put(x, cy - ry * math.sqrt(max(0.0, 1 - dx * dx)), pal[4])


FURROWS = 6
SACK_H = {0: 4, 1: 8, 2: 11, 3: 14, 4: 17}
SACK_W = {0: 11, 1: 7.5, 2: 8.5, 3: 9.5, 4: 10.5}


def flour(level, frame, on):
    """Step 2: the millstones on top, a white flour sack below (level 0 = empty and flat, 4 = full).
    On: the runner stone turns (6 frames = one furrow), wheat drops into its eye and flour pours into the sack."""
    t = Tex()
    cx = 24
    rot = (frame / 6) * (2 * math.pi / FURROWS) if on else 0.25
    # stones (bed, then runner), and the spout under them
    t.rect(21, 22, 28, 26, WOOD[1])
    t.rect(21, 22, 22, 26, WOOD[3])
    cylinder(t, cx, 16, 13, 3.5, 3, STONE)
    cylinder(t, cx, 11, 11, 3, 4, STONE, FURROWS, rot)
    for k in range(FURROWS):
        a = rot + k * 2 * math.pi / FURROWS
        for r10 in range(25, 105):
            r = r10 / 10
            t.put(cx + r * math.cos(a), 11 + r * math.sin(a) * (3 / 11), STONE[1])
    t.ell(cx, 11, 2.5, 1, hexc("#2b2622"))
    # sack
    floor = 43
    h, hw = SACK_H[level], SACK_W[level]
    top = floor - h
    for y in range(top, floor + 1):
        k = (y - top) / max(1, h)
        belly = hw * (0.82 + 0.18 * math.sin(min(1.0, k * 1.25) * math.pi / 2))
        if level == 0:
            belly = hw - (floor - y) * 0.5
        if y >= floor - 1:
            belly -= 1
        for x in range(round(cx - belly), round(cx + belly) + 1):
            dx = (x - cx) / max(1, belly)
            c = CLOTH[1]
            if dx < -0.62:
                c = CLOTH[0]
            elif dx > 0.55:
                c = CLOTH[2]
            if y >= floor - 1:
                c = CLOTH[2]
            t.put(x, y, c)
    if level > 0:
        mw = hw * 0.8
        for x in range(round(cx - mw), round(cx + mw) + 1):
            t.put(x, top, CLOTH[3])
            t.put(x, top + 1, CLOTH[0])
        t.ell(cx, top + 0.5, mw - 1, 1.4, FLOUR[1])
        for x in range(round(cx - mw + 2), round(cx + mw - 1)):
            t.put(x, top - 1, FLOUR[0])
        if h >= 9:
            sy = top + max(3, h // 2 - 2)
            stalk(t.put, cx, sy + 5, cx, sy + 2, GOLD[2])
            wheat_ear(t.put, cx, sy + 2, 0.0, 3, GOLD[1], GOLD[1], GOLD[2])
            wheat_ear(t.put, cx - 2, sy + 4, -0.6, 2, GOLD[1], GOLD[1], GOLD[2])
            wheat_ear(t.put, cx + 2, sy + 4, 0.6, 2, GOLD[1], GOLD[1], GOLD[2])
    else:
        for x in range(cx - 8, cx + 9):
            t.put(x, floor - 2, CLOTH[2])
    stream_end = top - 1 if level else floor - 3
    if on:
        t.rect(23, 26, 26, stream_end, FLOUR[1])
        t.rect(23, 26, 24, stream_end, FLOUR[0])
    t.outline()
    if on:
        # grain bobbing in the eye
        t.put(24 + (frame % 2), 11, HAY[1])
        # flour puffing out round the stones
        for k in range(4):
            ph = ((frame + k * 1.5) % 6) / 6
            side = -1 if k % 2 else 1
            t.dot(cx + side * (14 + ph * 4), 18 - ph * 4 + (k % 2), FLOUR[0])
        for k in range(2):
            t.put(25, 26 + (frame * 2 + k * 4) % max(1, stream_end - 26), FLOUR[2])
        for k in range(3):
            ph = (frame + k * 2) % 6 / 6
            side = -1 if k % 2 else 1
            t.dot(24 + side * (3 + ph * 5), stream_end - ph * 4, FLOUR[0])
    return t


def can_px(t, ox, oy, ang):
    """The blue watering can (like the item), its base corner at ox, oy, tilted by ang (radians, + = spout down).
    Returns where the water leaves the rose."""
    ca, sa = math.cos(ang), math.sin(ang)
    pts = {}
    for y in range(t.n):
        for x in range(t.n):
            dx, dy = x + 0.5 - ox, oy - (y + 0.5)
            u = dx * ca - dy * sa
            v = dx * sa + dy * ca
            c = None
            if 0 <= u <= 13 and 0 <= v <= 11:                       # body
                c = CAN[1]
                if u < 2:
                    c = CAN[0]
                elif u > 11:
                    c = CAN[2]
                if v < 1.2:
                    c = CAN[3]
                if 9.5 <= v <= 11:
                    c = CAN[0]
                if (u - 6.5) ** 2 + (v - 5.5) ** 2 <= 4.4:          # gold badge
                    c = GOLD[1] if (u - 6) ** 2 + (v - 6) ** 2 > 1.2 else GOLD[0]
            elif 13 <= u <= 22 and abs(v - (4 + (u - 13) * 0.75)) <= 1.1:   # spout
                c = CAN[1] if v > 4 + (u - 13) * 0.75 else CAN[2]
            elif 21 <= u <= 24 and abs(v - (11 + (u - 21) * 0.2)) <= 1.8:   # rose
                c = CAN[0] if u < 22.5 else CAN[2]
            elif -4.5 <= u <= 0 and 2 <= v <= 10 and 7 <= (u + 0.5) ** 2 + (v - 6) ** 2 <= 18:
                c = WOOD[1]                                           # handle at the back
            elif 1 <= u <= 10 and 11 <= v <= 14.5 and 0.55 <= ((u - 5.5) / 4.5) ** 2 + ((v - 11) / 3.5) ** 2 <= 1:
                c = WOOD[2]                                           # carry handle on top
            if c is not None:
                pts[(x, y)] = c
    for (x, y), c in pts.items():
        t.put(x, y, c)
    u, v = 24, 11.6
    return ox + u * ca + v * sa, oy - (-u * sa + v * ca)


BOWL_AT = (44, 43)          # rim centre in the 64 x 64 bowl texture
CAN_AT = (9, 44)            # the upright can's base corner


def bowl_px(t, contents, frame):
    bx, by = BOWL_AT
    for y in range(by, by + 10):
        k = (y - by) / 9
        half = 12 * math.sqrt(max(0.0, 1 - k * k * 0.85))
        for x in range(round(bx - half), round(bx + half) + 1):
            dx = (x - bx) / max(1, half)
            c = BOWL[1]
            if dx < -0.55:
                c = BOWL[0]
            elif dx > 0.5:
                c = BOWL[2]
            if y >= by + 8:
                c = BOWL[3]
            t.put(x, y, c)
    t.ell(bx, by, 12, 3, BOWL[2])
    t.ell(bx, by + 0.3, 10.3, 2.2, BOWL[3])
    if contents == "flour":
        t.ell(bx, by - 0.5, 8.5, 3.6, FLOUR[2])
        t.ell(bx - 0.5, by - 1.2, 7, 2.8, FLOUR[1])
        t.ell(bx - 1.5, by - 2, 3.5, 1.4, FLOUR[0])
    elif contents == "dough":
        ph = frame / 8 * 2 * math.pi
        sq = 0.5 + 0.5 * math.sin(ph)
        rx, ry = 7 + sq * 2, 5 - sq * 1.6
        dy = by - ry + 1.8
        t.ell(bx, dy, rx, ry, DOUGH[1])
        t.ell(bx - 1, dy - 0.6, rx - 2, ry - 1.4, DOUGH[0])
        t.put(bx + rx * 0.5, dy + ry * 0.4, DOUGH[2])
        t.put(bx + rx * 0.3, dy + ry * 0.6, DOUGH[2])


def bowl(contents, can, frame):
    """Step 3: the watering can and the bowl. contents: empty / flour; can: wet (has water) / dry (thinks of a drop,
    bobbing, 8 frames)."""
    t = Tex(64)
    bowl_px(t, contents, frame)
    can_px(t, CAN_AT[0], CAN_AT[1], 0.0)
    t.outline()
    if can == "dry":
        bob = round(math.sin(frame / 8 * 2 * math.pi))
        x0, y0 = 22, 19 + bob
        bubble = Tex(64)
        for y in range(y0, y0 + 11):
            for x in range(x0, x0 + 13):
                corner = (x in (x0, x0 + 12)) and (y in (y0, y0 + 10))
                if not corner:
                    bubble.put(x, y, WHITE)
        for (x, y) in ((x0 + 2, y0 + 11), (x0 + 1, y0 + 12), (x0 - 1, y0 + 14)):
            bubble.put(x, y, WHITE)
        rows = drop_rows()
        for yy, row in enumerate(rows):
            for xx, ch in enumerate(row):
                if ch != ".":
                    bubble.put(x0 + 4 + xx, y0 + 2 + yy, WATER[0] if ch == "L" else WATER[2])
        bubble.outline()
        for y in range(64):
            for x in range(64):
                if bubble.d[y][x][3]:
                    t.d[y][x] = bubble.d[y][x]
    return t


def bowl_pour(frame):
    """Just after ADD WATER: the can tips over the bowl and pours, the dough is kneaded (8 frames)."""
    t = Tex(64)
    bx, by = BOWL_AT
    bowl_px(t, "dough", frame)
    tip = 0.55 + 0.08 * math.sin(frame / 8 * 2 * math.pi)
    wx, wy = can_px(t, 8, 34, tip)
    t.outline()
    for k in range(6):
        p = ((frame + k * 1.35) % 8) / 8
        x = wx + 1 + p * (bx - 4 - wx)
        y = wy + p * p * (by - 2 - wy)
        t.dot(x, y, WATER[1] if k % 2 else WATER[0], ring=WATER[3])
    s = frame % 8
    if s in (2, 3, 4):
        sx, sy = bx + 7, by - 10
        t.put(sx, sy, WHITE)
        if s == 3:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                t.put(sx + dx, sy + dy, GOLD[0])
    return t


STATUS_WORDS = {"on": ("MILLING", WHITE), "empty": ("EMPTY", hexc("#e8dcc4")), "full": ("FULL", hexc("#ffb800"))}


def status(kind, frame):
    """The middle button: an hourglass (sand running while the mill grinds, 8 frames) over one word."""
    t = Tex()
    cx, top = 24, 10
    p = frame / 8 if kind == "on" else (0.0 if kind == "empty" else 1.0)
    # caps and posts
    t.rect(cx - 6, top, cx + 7, top + 2, WOOD[2])
    t.rect(cx - 6, top, cx + 7, top + 1, WOOD[3])
    t.rect(cx - 6, top + 15, cx + 7, top + 17, WOOD[2])
    t.rect(cx - 6, top + 15, cx + 7, top + 16, WOOD[3])
    for x in (cx - 5, cx + 5):
        t.rect(x, top + 2, x + 1, top + 15, WOOD[1])
    # glass bulbs: rows top+2..top+14, neck at top+8
    neck = top + 8
    sand_top = round(5 * (1 - p))         # rows of sand left in the top bulb
    sand_bot = round(5 * p)
    for y in range(top + 2, top + 15):
        hw = min(3.5, 0.5 + abs(y - neck) * 0.75)
        for x in range(round(cx - hw), round(cx + hw) + 1):
            c = GLASS[0] if x < cx else GLASS[1]
            if y < neck and y >= neck - sand_top:
                c = HAY[1] if x < cx else HAY[2]
            if y > neck and y > top + 14 - sand_bot:
                c = HAY[1] if x < cx else HAY[2]
            t.put(x, y, c)
    if kind == "on":
        for y in range(neck, top + 15 - sand_bot):
            t.put(cx, y, HAY[0] if (y + frame) % 2 else HAY[1])
    t.outline()
    word, col = STATUS_WORDS[kind]
    cg.text(t, word, cx - cg.text_width(word) // 2, top + 20, col, outline=OUT, shadow=False)
    return t


# The game's own digits, as it draws a stack's count: white with a #3f3f3f shadow, right edge 2 pixels in from the
# slot's, 9 pixels down. For 0 and 1, which a stack size can't show.
MC_DIGITS = {"0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
             "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", "#####"]}


def count(digit):
    t = Tex()
    x0, y0 = 16 + 11, 16 + 9                 # the item's 48 x 48 is centred on its 16 x 16 slot
    for dy, row in enumerate(MC_DIGITS[digit]):
        for dx, ch in enumerate(row):
            if ch == "#":
                t.put(x0 + dx + 1, y0 + dy + 1, hexc("#3f3f3f"))
    for dy, row in enumerate(MC_DIGITS[digit]):
        for dx, ch in enumerate(row):
            if ch == "#":
                t.put(x0 + dx, y0 + dy, WHITE)
    return t


GLOW_BOX = (26, 16)         # half size of the button the lights run round


def glow(frame):
    """Running lights round a button (64 x 64, the button 52 x 32 in the middle), 8 frames."""
    t = Tex(64)
    hx, hy = GLOW_BOX
    x0, y0, x1, y1 = 32 - hx - 2, 32 - hy - 2, 32 + hx + 1, 32 + hy + 1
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
        lit = (i - frame * 3) % 12 < 5
        c = GOLD[0] if lit else GOLD[2]
        t.put(x, y, c)
        # inner edge, one pixel in
        ix = x + (1 if x == x0 else -1 if x == x1 else 0)
        iy = y + (1 if y == y0 else -1 if y == y1 else 0)
        t.put(ix, iy, GOLD[1] if lit else GOLD[2])
    return t


# ---------------------------------------------------------------------------------------------------------------
# The picture.
def stone_wall(cv, x0, y0, x1, y1, pal, seed, bw=12, bh=6):
    """Cut stone blocks with mortar lines, staggered rows, a little colour noise."""
    r = random.Random(seed)
    dark, mid, base, light, mortar = pal
    for y in range(y0, y1):
        row = (y - y0) // bh
        by = (y - y0) % bh
        off = (bw // 2) * (row % 2)
        for x in range(x0, x1):
            bx = (x - x0 + off) % bw
            c = base
            if by == bh - 1 or bx == bw - 1:
                c = mortar
            elif by == 0 or bx == 0:
                c = light
            elif by == bh - 2:
                c = mid
            if c is base:
                n = (x * 7 + row * 13 + (x - x0 + off) // bw * 5) % 11
                if n == 0:
                    c = mid
                elif r.random() < 0.04:
                    c = dark
            cv.put(x, y, c)


def cap_roof(cv):
    """The mill's curved wooden cap over the window, shingled, with white trim along its edge."""
    def top(x):
        k = (x - 88) / 96
        return round(3 - 21 * math.sqrt(max(0.0, 1 - k * k)))
    for x in range(-4, 180):
        tp = top(x)
        for y in range(tp, 3):
            row = y - tp
            c = CAP[1] if (row // 3) % 2 else CAP[2]
            if (x + (row // 3) * 4) % 8 == 0:
                c = CAP[0]
            if row % 3 == 0 and (x + (row // 3) * 4) % 8 != 0:
                c = CAP[3]
            cv.put(x, y, c)
        cv.put(x, tp - 1, OUT)
        cv.put(x, tp, TRIM[0])
        cv.put(x, tp + 1, TRIM[1])
    for x in range(-4, 180):
        cv.put(x, 2, OUT)


def wheat_tuft(cv, x, y, dirs, seed=0, n=5):
    """Wheat stalks fanned out from a knot (like the coop's hay tufts, with ears on the ends)."""
    r = random.Random(seed)
    for i in range(n):
        dx, dy = dirs[i % len(dirs)]
        a = math.atan2(dx, -dy) + r.uniform(-0.25, 0.25)
        ln = r.randint(5, 8)
        tx, ty = x + math.sin(a) * ln, y - math.cos(a) * ln
        stalk(ip(cv), x, y, tx, ty, hexc("#b08a35"))
        wheat_ear(ip(cv), tx, ty, a, 4)
    cv.put(x, y, HAY[3])


def icon_wheat(cv, x, y):
    stalk(ip(cv), x + 4, y + 8, x + 4, y + 4, hexc("#9c7a2c"))
    wheat_ear(ip(cv), x + 4, y + 4, 0.0, 5)
    wheat_ear(ip(cv), x + 2, y + 7, -0.7, 3)
    wheat_ear(ip(cv), x + 6, y + 7, 0.7, 3)


def icon_flour(cv, x, y):
    rows = [".hhhhh.", "hCCCCCh", "CCCCCCC", "CCCgCCC", "CCgggCC", "CCCgCCC", "CCCCCCs", ".sssss."]
    cg.sprite(cv, rows, {"h": CLOTH[3], "C": CLOTH[0], "g": GOLD[1], "s": CLOTH[2]}, x, y)


def icon_drop(cv, x, y):
    cg.sprite(cv, drop_rows(), {"#": WATER[2], "L": WATER[0]}, x, y)


def icon_dough(cv, x, y):
    rows = ["..LLLL..", ".LLLLDD.", "LLLDDDDD", "DDDDDDdD", ".dddddd."]
    cg.sprite(cv, rows, {"L": DOUGH[0], "D": DOUGH[1], "d": DOUGH[2]}, x, y)


def big_arrow(cv, x, y):
    """The chunky green arrow from one step to the next (10 x 9)."""
    rows = ["....#.....", "....##....", "########..", "#########.", "##########", "#########.", "########..", "....##....", "....#....."]
    cg.sprite(cv, rows, {"#": GREEN[1]}, x, y)
    for i in range(8):
        cv.put(x + i, y + 2, GREEN[0])
    for i in range(8):
        cv.put(x + i, y + 6, GREEN[2])


def small_arrow(cv, x, y):
    rows = ["...#..", "...##.", "######", "...##.", "...#.."]
    cg.sprite(cv, rows, {"#": GREEN[1]}, x, y)


def badge(cv, cx, cy, digit):
    """A gold disc with the step number."""
    for y in range(cy - 6, cy + 7):
        for x in range(cx - 6, cx + 7):
            d = (x + 0.5 - cx - 0.5) ** 2 + (y + 0.5 - cy - 0.5) ** 2
            if d <= 42:
                cv.put(x, y, OUT)
            if d <= 28:
                cv.put(x, y, GOLD[0] if y < cy - 2 else GOLD[1] if y < cy + 3 else GOLD[2])
    cg.text(cv, digit, cx - cg.text_width(digit) // 2, cy - 3, OUT, outline=None, shadow=False)


def plaque(cv, x0, y0, x1, y1):
    """A little dark plaque for a number the plugin writes (as an invisible item's stack size)."""
    cv.rect(x0, y0, x1, y1, OUT)
    cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, hexc("#5a3a22"))
    cv.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 2, hexc("#7a5234"))


def button(cv, x0, y0, x1, y1, pal):
    """A raised button: outline, light top edge, a darker lip along the bottom."""
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        t = (y - y0) / max(1, y1 - y0)
        c = lerp(pal[1], pal[2], t * 0.55)
        if y >= y1 - 4:
            c = pal[3]
        for x in range(x0 + 1, x1 - 1):
            cv.put(x, y, c)
    for x in range(x0 + 2, x1 - 2):
        cv.put(x, y0 + 1, pal[0])
    for y in range(y0 + 2, y1 - 4):
        cv.put(x0 + 1, y, pal[0])


def card(cv, x0, y0, x1, y1, top, bottom, rim, digit, word):
    cg.panel(cv, x0, y0, x1, y1, top, bottom, rim)
    tw = cg.text_width(word)
    total = 13 + 3 + tw
    left = x0 + (x1 - x0 - total) // 2
    badge(cv, left + 6, y0 + 8, digit)
    cg.text(cv, word, left + 16, y0 + 5, WHITE, hexc("#f4ecdc"))


CARDS = {"wheat": (7, 17, 61, 71), "flour": (61, 17, 115, 71), "dough": (115, 17, 169, 71)}
BUTTONS = {"wheat": (8, 73, 60, 105), "status": (63, 73, 113, 105), "water": (116, 73, 168, 105)}


def paint():
    cv = Canvas()
    cap_roof(cv)
    # ---- the mill body: whitewashed stone, white trim
    cv.rect(-1, 1, 177, 223, OUT)
    stone_wall(cv, 0, 2, 176, 222, WALL, seed=5)
    for (x0, y0, x1, y1) in ((0, 2, 176, 4), (0, 220, 176, 222), (0, 2, 2, 222), (174, 2, 176, 222)):
        cv.rect(x0, y0, x1, y1, TRIM[0])
    for x in range(2, 174):
        cv.put(x, 4, TRIM[2])
    # ---- top half: a dark beam wall the cards and buttons sit in
    cv.rect(4, 14, 172, 127, OUT)
    cg.planks_horizontal(cv, 5, 15, 171, 126, WOOD, board=5, seed=8)

    # ---- the three steps
    card(cv, *CARDS["wheat"], hexc("#ffe7a6"), hexc("#ffd27a"), hexc("#fff3cf"), "1", "WHEAT")
    card(cv, *CARDS["flour"], hexc("#f3efe7"), hexc("#ddd5c6"), hexc("#ffffff"), "2", "FLOUR")
    card(cv, *CARDS["dough"], hexc("#ffdcbd"), hexc("#ffc49d"), hexc("#ffe9d6"), "3", "DOUGH")
    # a little table edge under the bowl, a floor under the sack and the basket
    for (x0, x1, col) in ((8, 60, hexc("#e8b54a")), (62, 114, hexc("#c9bfae")), (116, 168, hexc("#c98d55"))):
        cv.rect(x0, 67, x1, 70, col)
        cv.rect(x0, 67, x1, 68, lerp(col, WHITE, 0.3))
    # count plaques (the plugin's numbers end at the slot's right edge, 2 pixels in from the card's)
    plaque(cv, 46, 61, 60, 70)
    plaque(cv, 100, 61, 114, 70)
    plaque(cv, 118, 61, 134, 70)
    # arrows from step to step; the second carries a drop of water
    big_arrow(cv, 56, 40)
    big_arrow(cv, 110, 40)

    # ---- the buttons
    button(cv, *BUTTONS["wheat"], GREEN)
    x0, y0, x1, y1 = BUTTONS["wheat"]
    icon_wheat(cv, x0 + 4, y0 + 11)
    mid = (x0 + 14 + x1) // 2
    cm.centred(cv, "ADD", mid, y0 + 6, WHITE, hexc("#eaf7e6"))
    cm.centred(cv, "WHEAT", mid, y0 + 17, WHITE, hexc("#eaf7e6"))

    button(cv, *BUTTONS["water"], BLUE)
    x0, y0, x1, y1 = BUTTONS["water"]
    icon_drop(cv, x0 + 5, y0 + 12)
    mid = (x0 + 14 + x1) // 2
    cm.centred(cv, "ADD", mid, y0 + 6, WHITE, hexc("#e6f4ff"))
    cm.centred(cv, "WATER", mid, y0 + 17, WHITE, hexc("#e6f4ff"))

    # the status board (the hourglass and its word are an item)
    x0, y0, x1, y1 = BUTTONS["status"]
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, BOARD, board=6, seed=21)
    cv.frame(x0 + 1, y0 + 1, x1 - 1, y1 - 1, hexc("#a87444"))
    for (nx, ny) in ((x0 + 3, y0 + 3), (x1 - 5, y0 + 3), (x0 + 3, y1 - 5), (x1 - 5, y1 - 5)):
        cg.nail(cv, nx, ny)

    # ---- bar (row 5): close | the two recipes | demolish
    bx0, by0, bx1, by1 = 7, 107, 169, 125
    cv.rect(bx0, by0, bx1, by1, OUT)
    cg.planks_horizontal(cv, bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, SIGN + [hexc("#9c7040")], board=4, seed=12)
    for (x0, x1) in ((7, 25), (151, 169)):
        cv.frame(x0, by0, x1, by1, OUT)
    cg.door(cv, 12, 112)
    cg.hammer(cv, 157, 112)
    x = 33
    icon_wheat(cv, x, 110)
    icon_wheat(cv, x + 8, 110)
    small_arrow(cv, x + 19, 114)
    icon_flour(cv, x + 28, 111)
    for k in range(3):
        cv.put(x + 41 + k * 3, 116, hexc("#9c7040"))
    icon_flour(cv, x + 52, 111)
    cg.text(cv, "+", x + 61, 112, WHITE, outline=OUT, shadow=False)
    icon_drop(cv, x + 69, 111)
    small_arrow(cv, x + 77, 114)
    icon_dough(cv, x + 86, 113)

    # ---- player inventory: boards, the label board, wooden slots (as on the coop)
    cv.rect(4, 127, 172, 219, OUT)
    cg.planks_vertical(cv, 5, 128, 171, 218, WOOD, board=7, seed=9)
    cv.rect(5, 127, 60, 138, OUT)
    cv.rect(6, 128, 59, 137, TRIM[0])
    cv.rect(6, 136, 59, 137, TRIM[1])
    for r in range(3):
        for c in range(9):
            cg.slot_cell(cv, 7 + 18 * c, 139 + 18 * r)
    for c in range(9):
        cg.slot_cell(cv, 7 + 18 * c, 197)

    # ---- the MILL sign over the top edge, with a mouse on it and wheat tucked behind
    sx0, sy0, sx1, sy1 = 58, -13, 118, 12
    wheat_tuft(cv, sx0 + 2, sy0 + 4, [(-1, -0.6), (-0.6, -1), (-1, 0)], seed=3, n=6)
    wheat_tuft(cv, sx1 - 2, sy0 + 4, [(1, -0.6), (0.6, -1), (1, 0)], seed=4, n=6)
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    tw = cg.text_width("MILL", bold=True)
    cg.text(cv, "MILL", sx0 + (sx1 - sx0 - tw) // 2, sy0 + 9, WHITE, hexc("#ffeac0"), bold=True)
    mouse = ["..pp..pp..", ".pGGppGGp.", "..GGGGGG..", ".GGeGGeGG.", "GGGGnnGGGG", ".GGGGGGGG.", "..GGGGGG.t", "..G....G.t"]
    cg.sprite(cv, mouse, {"p": hexc("#f2a0b4"), "G": hexc("#a9a4a8"), "e": hexc("#1d1416"), "n": hexc("#f2a0b4"), "t": hexc("#d88c9e")}, sx1 - 18, sy0 - 8)

    # ---- wheat poking out round the edges, flour sacks and a sheaf at the bottom
    wheat_tuft(cv, 1, 6, [(-1, 0.3), (-0.8, -0.4), (-1, 0.8)], seed=1)
    wheat_tuft(cv, 175, 6, [(1, 0.3), (0.8, -0.4), (1, 0.8)], seed=2)
    for i, (x, y, d) in enumerate(((0, 64, -1), (176, 48, 1), (0, 120, -1), (176, 136, 1), (0, 180, -1), (176, 200, 1))):
        wheat_tuft(cv, x, y, [(d, -0.3), (d, 0.25), (d * 0.8, -0.6)], seed=20 + i, n=4)
    sackrows = ["...tt.tt...", "....ttt....", "....hhh....", "...CCCCC...", "..CCCCCCC..", ".CCCCCCCCCs", "CCCCCgCCCCs", "CCCCgggCCss", "CCCCCgCCCss", "CCCCCCCCCss", ".CCCCCCCss.", "..sssssss.."]
    for (x, y) in ((-4, 208), (6, 211)):
        cg.sprite(cv, sackrows, {"t": hexc("#c9a64a"), "h": CLOTH[3], "C": CLOTH[0], "g": GOLD[1], "s": CLOTH[2]}, x, y)
    wheat_tuft(cv, 170, 222, [(0.3, -1), (0.8, -0.7), (-0.2, -1), (1, -0.3)], seed=9, n=7)
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# Where each item goes: its slot and the GUI point its texture's centre lands on (the model's gui translation).
ITEMS = {
    "wheat": {"slot": 10, "centre": (30, 46)},
    "flour": {"slot": 13, "centre": (88, 46)},
    "bowl": {"slot": 16, "centre": (142, 44)},
    "status": {"slot": 31, "centre": (88, 87)},
    "glow_wheat": {"slot": 28, "centre": (34, 89)},
}
COUNT_SLOTS = {"wheat": 20, "flour": 23, "water": 24}


def slot_centre(slot):
    r, c = divmod(slot, 9)
    return 8 + 18 * c + 8, 18 + 18 * r + 8


def item_sets():
    """Every item: name -> (frames, frametime or None, which ITEMS entry it uses)."""
    out = {"mill_wheat_0": ([wheat(0, 0)], None, "wheat")}
    for lv in range(1, 5):
        out[f"mill_wheat_{lv}"] = ([wheat(lv, f) for f in range(8)], 3, "wheat")
    for lv in range(5):
        out[f"mill_flour_{lv}"] = ([flour(lv, 0, False)], None, "flour")
        out[f"mill_flour_{lv}_on"] = ([flour(lv, f, True) for f in range(6)], 2, "flour")
    for contents in ("empty", "flour"):
        out[f"mill_bowl_{contents}_wet"] = ([bowl(contents, "wet", 0)], None, "bowl")
        out[f"mill_bowl_{contents}_dry"] = ([bowl(contents, "dry", f) for f in range(8)], 4, "bowl")
    out["mill_bowl_pour"] = ([bowl_pour(f) for f in range(8)], 2, "bowl")
    out["mill_status_on"] = ([status("on", f) for f in range(8)], 4, "status")
    out["mill_status_empty"] = ([status("empty", 0)], None, "status")
    out["mill_status_full"] = ([status("full", 0)], None, "status")
    lights = [glow(f) for f in range(8)]
    out["mill_glow_wheat"] = (lights, 2, "glow_wheat")
    out["mill_count_0"] = ([count("0")], None, None)
    out["mill_count_1"] = ([count("1")], None, None)
    return out


def write_assets(out):
    tex_dir = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    itex = os.path.join(out, "assets/harvestmc/textures/item/mill")
    mdir = os.path.join(out, "assets/harvestmc/models/item")
    idir = os.path.join(out, "assets/harvestmc/items")
    for d in (tex_dir, fonts, itex, mdir, idir):
        os.makedirs(d, exist_ok=True)
    pic = paint()
    pic.save(os.path.join(tex_dir, "mill.png"))
    providers = [{"type": "space", "advances": {cm.SHIFT: -12}},
                 {"type": "bitmap", "file": "harvestmc:font/gui/mill.png", "height": H, "ascent": ASCENT, "chars": [PICTURE]}]
    with open(os.path.join(fonts, "mill_gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    sets = item_sets()
    for name, (frames, ft, where) in sets.items():
        strip(frames).save(os.path.join(itex, f"{name}.png"))
        if ft:
            with open(os.path.join(itex, f"{name}.png.mcmeta"), "w") as f:
                json.dump({"animation": {"frametime": ft}}, f)
        sx, sy = slot_centre(ITEMS[where]["slot"]) if where else (0, 0)
        gx, gy = ITEMS[where]["centre"] if where else (0, 0)
        scale = frames[0].n // 16
        model = {"parent": "minecraft:item/generated", "textures": {"layer0": f"harvestmc:item/mill/{name}"},
                 "display": {"gui": {"rotation": [0, 0, 0], "translation": [gx - sx, sy - gy, 0], "scale": [scale, scale, scale]}}}
        with open(os.path.join(mdir, f"{name}.json"), "w") as f:
            json.dump(model, f, indent=2)
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"harvestmc:item/{name}"}, "oversized_in_gui": True}, f, indent=2)
    return pic, sets


if __name__ == "__main__":
    picture, item_frames = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        d = sys.argv[sys.argv.index("--previews") + 1]
        os.makedirs(d, exist_ok=True)
        picture.resize((W * 3, H * 3)).save(os.path.join(d, "mill_menu.png"))
    print(len(item_frames), "items")
