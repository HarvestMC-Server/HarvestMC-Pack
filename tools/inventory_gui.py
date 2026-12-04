"""Player inventory art: an open leather suitcase.

The lid is a sheet of lined paper on wooden boards: four round glass slots for the armour, a torn black window where
the player stands, a glass slot for the off-hand, a few handwritten lines, a leather map on a clipboard (its stitched
cross is the 2x2 crafting grid), a rolled-up blue scroll over the crafting result with a pencil and a note. The case
is orange leather with 36 dark slots (inventory and hotbar) and two straps with brass buckles hanging off the front.

Everything sits on the vanilla slot positions of the survival inventory (176 x 166), so it is a plain retexture of
textures/gui/container/inventory.png. The straps hang below the window, where that texture can't draw: they are a
font glyph in the inventory's title instead. The title is the "Crafting" label (lang key container.crafting), so the
lang files swap that word for "white + shift back to the window's left edge + the straps glyph". The plugin gives
real crafting tables a plain title, since they use the same key.

Also: the empty armour/shield slot icons are blanked (the glass slots are the look), and the recipe book button is a
little leather notebook so it sits on the boards like the rest.

Standalone: python3 inventory_gui.py <out dir> [--previews <dir>]. Writes assets under <out dir>/assets. Original art,
painted in code; needs no libraries beyond the standard ones (coop_gui.Image writes the PNGs).
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coop_gui import Image, hexc  # noqa: E402

W, H = 176, 192            # GUI pixels: the window is 0..176 x 0..166, the straps hang to y 192
WIN_H = 166
STRAP_GLYPH = ""     # minecraft:default font: the straps strip (y 166..192)
STRAP_SHIFT = ""     # minecraft:default font: space of -97, from the title's x (97) back to the window's edge
TITLE_X, TITLE_Y = 97, 6   # where InventoryScreen draws its title
STRIP_TOP = WIN_H
STRIP_ASCENT = TITLE_Y + 7 - STRIP_TOP   # a glyph's top is drawn 7 - ascent below the text's y

# ---------------------------------------------------------------------------------------------------------------
# Palette
OUT = hexc("#2b130c")
LID = [hexc("#4e2210"), hexc("#6a2f18"), hexc("#84401f")]                         # dark, base, light
RIM = [hexc("#7a3a1a"), hexc("#b4601f"), hexc("#d9842c"), hexc("#f0a843"), hexc("#ffd27a")]  # dark..highlight
SIDE = [hexc("#5c2711"), hexc("#7e3818"), hexc("#97461f")]                        # the case's bottom side
LATTICE = [hexc("#5a2416"), hexc("#7b3523"), hexc("#94452c")]                     # dark, base, light
SLOT = {"back": hexc("#170a09"), "left": hexc("#261210"), "right": hexc("#1f0e0d"), "lip": hexc("#47231c"),
        "floor": hexc("#2f1613"), "floor2": hexc("#341915")}
PAPER = [hexc("#fbfcf8"), hexc("#eef1ec"), hexc("#d6dde0"), hexc("#b3bec4")]      # white, shade, edge, dark edge
RULE = hexc("#dfe7ec")
INK = hexc("#28396a")
INK_LIGHT = hexc("#4a5d94")
GLASS = [hexc("#eef2ec"), hexc("#d3d9d0"), hexc("#b9c1b6"), hexc("#7c867b"), hexc("#ffffff")]  # light, mid, dark, dash, glare
HOLE = hexc("#0c0c0f")
WOOD = [hexc("#5e2c10"), hexc("#8a4519"), hexc("#a65a22"), hexc("#c3772f"), hexc("#3f1d0a")]   # dark, mid, base, light, seam
BOARD = [hexc("#4c210c"), hexc("#6b3114"), hexc("#80401b"), hexc("#9a5226"), hexc("#331606")]
RIVET = [hexc("#46506a"), hexc("#75839a"), hexc("#b9c5d4")]
HIDE = [hexc("#5c2a20"), hexc("#a35a49"), hexc("#c87763"), hexc("#e3987f"), hexc("#b96b58")]  # outline, dark, base, light, mottle
STITCH = hexc("#6e3428")
SCROLL = [hexc("#141c30"), hexc("#1f2b48"), hexc("#2e3e66"), hexc("#445a8c"), hexc("#6176a8")]  # outline..light
PENCIL = [hexc("#9c4615"), hexc("#e27a2c"), hexc("#ffab5c"), hexc("#f3c995"), hexc("#3a3532"), hexc("#c4c7cc"), hexc("#f08f8f")]
STRAP = [hexc("#6e3314"), hexc("#a3531f"), hexc("#c1692a"), hexc("#d98a3e")]   # dark, mid, base, light
BRASS = [hexc("#5a3a0e"), hexc("#a8701a"), hexc("#e3a52e"), hexc("#ffe08a")]   # outline, dark, base, light
SHADOW = (0, 0, 0, 80)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[(0, 0, 0, 0)] * w for _ in range(h)]

    def put(self, x, y, c):
        if c is None or not (0 <= x < self.w and 0 <= y < self.h):
            return
        if c[3] == 255:
            self.px[y][x] = c
            return
        r, g, b, a = self.px[y][x]
        if a == 0:
            self.px[y][x] = c
            return
        t = c[3] / 255
        self.px[y][x] = (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t), 255)

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h else (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.put(x, y, c)

    def fill(self, inside, c, box=None):
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        for y in range(y0, y1):
            for x in range(x0, x1):
                if inside(x, y):
                    self.put(x, y, c(x, y) if callable(c) else c)

    def outline(self, inside, c, box=None):
        """Pixels of the shape with a 4-neighbour outside it."""
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        pts = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if inside(x, y)
               and not (inside(x - 1, y) and inside(x + 1, y) and inside(x, y - 1) and inside(x, y + 1))]
        for x, y in pts:
            self.put(x, y, c)

    def line(self, x0, y0, x1, y1, c):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.put(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def image(self, y0=0, y1=None):
        y1 = self.h if y1 is None else y1
        im = Image((self.w, y1 - y0))
        im.data = [row[:] for row in self.px[y0:y1]]
        return im


def rounded(x0, y0, x1, y1, r, corners="tl tr bl br"):
    """Inside test of a rounded rectangle (x1, y1 exclusive) with pixel-art corners."""
    def inside(x, y):
        if not (x0 <= x < x1 and y0 <= y < y1):
            return False
        cx = x0 + r if x < x0 + r else (x1 - 1 - r if x > x1 - 1 - r else None)
        cy = y0 + r if y < y0 + r else (y1 - 1 - r if y > y1 - 1 - r else None)
        if cx is None or cy is None:
            return True
        name = ("t" if cy == y0 + r else "b") + ("l" if cx == x0 + r else "r")
        if name not in corners:
            return True
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r + r * 0.6
    return inside


def polygon(points):
    """Even-odd inside test at pixel centres."""
    def inside(x, y):
        px, py = x + 0.5, y + 0.5
        hit = False
        for i in range(len(points)):
            (ax, ay), (bx, by) = points[i], points[i - 1]
            if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax:
                hit = not hit
        return hit
    return inside


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


# ---------------------------------------------------------------------------------------------------------------
# The lid: leather frame, wooden boards on the right, paper on the left
def lid(cv):
    shape = rounded(3, 3, 174, 82, 5, "tl tr")
    cv.fill(shape, LID[1])
    cv.outline(shape, OUT)
    for x in range(5, 172):
        cv.put(x, 4, LID[2])
    for y in range(6, 80):
        cv.put(4, y, LID[2])
        cv.put(172, y, LID[0])


def planks(cv, x0, x1, rows, pal, seed):
    rnd = random.Random(seed)
    for (y0, y1) in rows:
        for y in range(y0, y1):
            for x in range(x0, x1):
                c = pal[2]
                if y == y0:
                    c = pal[3]
                elif y == y1 - 1:
                    c = pal[4]
                elif y == y1 - 2:
                    c = pal[0]
                cv.put(x, y, c)
        # grain: long thin streaks
        for _ in range((x1 - x0) * (y1 - y0) // 40):
            gy = rnd.randrange(y0 + 2, max(y0 + 3, y1 - 2))
            gx = rnd.randrange(x0, x1 - 4)
            for k in range(rnd.randrange(4, 14)):
                if gx + k < x1:
                    cv.put(gx + k, gy, pal[1])
        for _ in range((x1 - x0) // 25):
            gy = rnd.randrange(y0 + 2, max(y0 + 3, y1 - 2))
            gx = rnd.randrange(x0, x1 - 3)
            for k in range(rnd.randrange(3, 7)):
                cv.put(gx + k, gy, pal[3])


def rivet(cv, x, y):
    cv.put(x, y, RIVET[1])
    cv.put(x + 1, y, RIVET[2])
    cv.put(x, y + 1, RIVET[0])
    cv.put(x + 1, y + 1, RIVET[1])
    cv.put(x, y + 2, (0, 0, 0, 70))
    cv.put(x + 1, y + 2, (0, 0, 0, 70))


def boards(cv):
    planks(cv, 100, 172, [(5, 18), (18, 40), (40, 62), (62, 79)], WOOD, 11)
    rivet(cv, 166, 9)
    rivet(cv, 166, 68)
    rivet(cv, 166, 46)


def paper_right(y):
    """The paper's torn right edge (exclusive) at row y."""
    base = 109 if y < 50 else 109 + min(4, (y - 50) // 4)
    return base + (1 if (y * 7) % 5 == 0 else 0) - (1 if (y * 3) % 11 == 0 else 0)


def paper_bottom(x):
    return 79 + (1 if (x * 5) % 7 == 0 else 0) - (1 if (x * 3) % 13 == 0 else 0)


def paper(cv):
    inside = lambda x, y: 5 <= x < paper_right(y) and 5 <= y < paper_bottom(x)
    # the paper's shadow on the boards and the case
    for y in range(5, 82):
        cv.put(paper_right(y), y, SHADOW)
        cv.put(paper_right(y) + 1, y, (0, 0, 0, 40))
    for x in range(5, 114):
        cv.put(x, paper_bottom(x), SHADOW)
    cv.fill(inside, PAPER[0], (5, 5, 116, 82))
    # ruled lines
    for y in range(11, 79, 7):
        for x in range(6, paper_right(y) - 1):
            if inside(x, y):
                cv.put(x, y, RULE)
    # torn edges: grey fibres along the right and bottom edges, a soft shade at the top
    for y in range(5, 81):
        r = paper_right(y)
        if inside(r - 1, y):
            cv.put(r - 1, y, PAPER[2])
            if (y * 13) % 4 == 0:
                cv.put(r - 2, y, PAPER[1])
    for x in range(5, 114):
        b = paper_bottom(x)
        if inside(x, b - 1):
            cv.put(x, b - 1, PAPER[2])
            if (x * 11) % 3 == 0:
                cv.put(x, b - 2, PAPER[1])
    for x in range(5, 109):
        cv.put(x, 5, PAPER[1])
    for y in range(5, 79):
        cv.put(5, y, PAPER[1])


def glass(cv, x0, y0):
    """A round glass slot over the slot at x0, y0 (18 x 18): soft sheen, a glare streak, dashed rim."""
    shape = rounded(x0, y0, x0 + 18, y0 + 18, 6)
    for y in range(y0, y0 + 18):
        for x in range(x0, x0 + 18):
            if not shape(x, y):
                continue
            t = ((x - x0) + (y - y0)) / 34
            c = mix(GLASS[0], GLASS[1], min(1, t * 1.6)) if t < 0.62 else mix(GLASS[1], GLASS[2], (t - 0.62) / 0.38)
            cv.put(x, y, c)
    # glare: two diagonal streaks top-left
    for y in range(y0, y0 + 18):
        for x in range(x0, x0 + 18):
            d = (x - x0) + (y - y0)
            if shape(x, y) and 4 <= x - x0 <= 12 and 4 <= y - y0 <= 12:
                if d in (9, 10):
                    cv.put(x, y, (255, 255, 255, 200))
                elif d == 13 and 5 <= x - x0 <= 9:
                    cv.put(x, y, (255, 255, 255, 150))
    # dashed rim: walk the outline, two on, one off
    pts = [(x, y) for y in range(y0, y0 + 18) for x in range(x0, x0 + 18) if shape(x, y)
           and not (shape(x - 1, y) and shape(x + 1, y) and shape(x, y - 1) and shape(x, y + 1))]
    cx, cy = x0 + 8.5, y0 + 8.5
    pts.sort(key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    for i, (x, y) in enumerate(pts):
        if i % 3 != 2:
            cv.put(x, y, GLASS[3])
    # a faint shadow under the glass on the paper
    for x in range(x0 + 4, x0 + 15):
        if not shape(x, y0 + 18):
            cv.put(x, y0 + 18, (60, 70, 80, 45))


def portrait(cv):
    """The torn black window where the player model stands (the game draws it in 26..75 x 8..78)."""
    rnd = random.Random(5)
    left = {y: 27 + rnd.choice((0, 0, 1, 1, 2)) for y in range(8, 79)}
    right = {y: 74 - rnd.choice((0, 0, 1, 1, 2)) for y in range(8, 79)}
    top = {x: 9 + rnd.choice((0, 0, 1, 1, 2)) for x in range(25, 77)}
    bottom = {x: 77 - rnd.choice((0, 1, 1, 2)) for x in range(25, 77)}
    inside = lambda x, y: 8 <= y < 79 and 25 <= x < 77 and left[y] <= x <= right[y] and top[x] <= y <= bottom[x]
    cv.fill(inside, HOLE, (25, 8, 77, 79))
    # torn paper rim: a grey fibre line just outside the black, a few white fibres poking in
    for y in range(8, 79):
        for x in range(24, 78):
            if inside(x, y):
                continue
            if inside(x + 1, y) or inside(x - 1, y) or inside(x, y + 1) or inside(x, y - 1):
                cv.put(x, y, PAPER[3] if rnd.random() < 0.55 else PAPER[2])
    for _ in range(26):
        side = rnd.choice("lrtb")
        if side in "lr":
            y = rnd.randrange(12, 75)
            x = left[y] if side == "l" else right[y]
        else:
            x = rnd.randrange(29, 72)
            y = top[x] if side == "t" else bottom[x]
        cv.put(x, y, PAPER[0] if rnd.random() < 0.6 else PAPER[2])


def squiggle(cv, x0, x1, y, seed, peaks=True):
    """A handwritten line: a wavy stroke with little peaks like joined-up letters."""
    rnd = random.Random(seed)
    wave = [0, -1, -2, -1, 0, 1, 0, -1, 0, 0, -1, -2, -2, -1, 0, 1]
    k = rnd.randrange(len(wave))
    prev = None
    for x in range(x0, x1):
        dy = wave[(x - x0 + k) % len(wave)] if peaks else (0 if (x + k) % 5 else -1)
        if rnd.random() < 0.12:
            dy -= 1
        if prev is not None and abs(prev - dy) > 1:
            cv.put(x, y + (prev + dy) // 2, INK)
        cv.put(x, y + dy, INK)
        if dy >= 0 or rnd.random() < 0.5:
            cv.put(x, y + dy + 1, INK_LIGHT)
        prev = dy
    cv.put(x1 - 1, y + 1, INK_LIGHT)


def notes(cv):
    squiggle(cv, 78, 98, 12, 1)
    squiggle(cv, 101, 107, 12, 2, peaks=False)
    squiggle(cv, 77, 89, 19, 3)
    squiggle(cv, 78, 88, 26, 4)
    squiggle(cv, 78, 84, 33, 5, peaks=False)


# ---------------------------------------------------------------------------------------------------------------
# The clipboard with the leather map (= the 2x2 crafting grid), the scroll (= crafting result), pencil and note
def clipboard(cv):
    shape = rounded(89, 17, 171, 63, 2)
    cv.fill(lambda x, y: shape(x, y - 1) and not shape(x, y), (0, 0, 0, 90), (89, 17, 172, 65))
    planks(cv, 89, 171, [(17, 40), (40, 63)], BOARD, 21)
    cv.outline(shape, OUT)
    rivet(cv, 92, 57)
    rivet(cv, 166, 57)
    rivet(cv, 166, 20)


HIDE_PTS = [(95, 15), (104, 14), (117, 15), (130, 14), (137, 16), (142, 21), (141, 32), (142, 43), (141, 52),
            (137, 58), (126, 59), (116, 65), (106, 59), (95, 59), (91, 54), (92, 44), (91, 33), (92, 21)]


def leather_map(cv):
    inside = polygon(HIDE_PTS)
    box = (88, 12, 145, 68)
    rnd = random.Random(8)
    # drop shadow on the board
    cv.fill(lambda x, y: inside(x - 1, y - 2) and not inside(x, y), (0, 0, 0, 85), box)
    cv.fill(inside, HIDE[2], box)
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            if not inside(x, y):
                continue
            if rnd.random() < 0.07:
                cv.put(x, y, HIDE[4])
            # light from the top left, shade to the bottom right
            if not inside(x - 2, y) or not inside(x, y - 2):
                cv.put(x, y, HIDE[3])
            elif not inside(x + 2, y) or not inside(x, y + 2):
                cv.put(x, y, HIDE[1])
    cv.outline(inside, HIDE[0], box)
    # the stitched cross over the crafting grid: between the slots (x 114|115, y 34|35)
    for y in range(18, 59):
        if y % 3 != 2:
            cv.put(114, y, STITCH)
            cv.put(115, y, HIDE[3] if y % 3 == 0 else HIDE[2])
    for x in range(94, 139):
        if x % 3 != 2:
            cv.put(x, 34, STITCH)
            cv.put(x, 35, HIDE[3] if x % 3 == 0 else HIDE[2])
    for (x, y) in ((114, 17), (114, 59), (93, 34), (139, 34)):
        pin(cv, x, y, small=True)
    pin(cv, 114, 34)


def pin(cv, x, y, small=False):
    dark, mid = hexc("#4a1f17"), hexc("#7d392b")
    cv.put(x, y, dark)
    cv.put(x + 1, y, dark)
    cv.put(x, y + 1, dark)
    cv.put(x + 1, y + 1, dark)
    if not small:
        for (dx, dy) in ((-1, 0), (2, 0), (0, -1), (1, -1), (-1, 1), (2, 1), (0, 2), (1, 2)):
            cv.put(x + dx, y + dy, mid)
        cv.put(x, y, hexc("#a75a46"))


def note_card(cv):
    pts = [(138, 46), (157, 44), (159, 53), (140, 56)]
    inside = polygon(pts)
    box = (136, 42, 162, 58)
    cv.fill(lambda x, y: inside(x - 1, y - 1) and not inside(x, y), (0, 0, 0, 80), box)
    cv.fill(inside, PAPER[0], box)
    cv.outline(inside, PAPER[3], box)
    cv.line(141, 49, 154, 47, INK_LIGHT)
    cv.line(142, 52, 151, 51, INK_LIGHT)
    cv.put(157, 45, PAPER[2])
    cv.put(156, 45, PAPER[2])


def scroll(cv):
    """A rolled-up blue map over the crafting result slot (153..171 x 27..45)."""
    body = rounded(149, 30, 175, 48, 3, "tr br")
    cv.fill(lambda x, y: body(x - 1, y - 2) and not body(x, y), (0, 0, 0, 90), (149, 30, 176, 51))
    for y in range(30, 48):
        for x in range(149, 175):
            if body(x, y):
                t = (y - 30) / 17
                cv.put(x, y, SCROLL[3] if y <= 31 else (SCROLL[2] if t < 0.7 else SCROLL[1]))
    for x in range(151, 173, 4):
        cv.put(x, 37, SCROLL[1])
        cv.put(x + 1, 37, SCROLL[1])
    cv.outline(body, SCROLL[0], (149, 30, 175, 48))
    # the curl at the right end
    cv.put(172, 31, SCROLL[4])
    cv.put(173, 32, SCROLL[3])
    # the roll on the left: a short cylinder standing a bit taller than the sheet
    roll = rounded(142, 27, 151, 51, 3)
    for y in range(27, 51):
        for x in range(142, 151):
            if roll(x, y):
                d = x - 142
                c = SCROLL[4] if d in (2, 3) else (SCROLL[3] if d in (1, 4) else (SCROLL[2] if d < 7 else SCROLL[1]))
                cv.put(x, y, c)
    cv.outline(roll, SCROLL[0], (142, 27, 151, 51))
    for x in range(143, 150):
        cv.put(x, 29, SCROLL[1])
        cv.put(x, 48, SCROLL[1])
    cv.put(145, 28, SCROLL[4])


def pencil(cv):
    # from the point (bottom left) to the rubber (top right), two pixels thick
    x0, y0, x1, y1 = 150, 26, 165, 17
    n = x1 - x0
    for i in range(n + 1):
        x = x0 + i
        y = round(y0 + (y1 - y0) * i / n)
        if i == 0:
            cv.put(x, y, PENCIL[4])
            continue
        if i <= 2:
            body, top = PENCIL[3], PENCIL[3]
        elif i >= n - 1:
            body, top = PENCIL[6], PENCIL[6]
        elif i == n - 2:
            body, top = PENCIL[5], PENCIL[5]
        else:
            body, top = PENCIL[1], PENCIL[2]
        cv.put(x, y, top)
        cv.put(x, y + 1, body)
        cv.put(x, y + 2, (0, 0, 0, 70))
        cv.put(x, y - 1, PENCIL[0] if i > 2 else None)
    cv.put(x1 + 1, y1, PENCIL[0])
    cv.put(x1 + 1, y1 + 1, PENCIL[0])


# ---------------------------------------------------------------------------------------------------------------
# The case: orange rim, red-brown lattice, 36 recessed slots, the bottom side and two straps with buckles
ROWS = [83, 101, 119, 141]
CASE = rounded(1, 78, 175, 172, 5)


def case(cv):
    box = (0, 76, 176, 174)
    cv.fill(CASE, RIM[2], box)
    for y in range(78, 172):
        for x in range(1, 175):
            if not CASE(x, y):
                continue
            inner = 1 if not CASE(x - 2, y) or not CASE(x + 2, y) or not CASE(x, y - 2) else 0
            if y <= 80 or x <= 2:
                cv.put(x, y, RIM[3])
            if x >= 172:
                cv.put(x, y, RIM[1])
            if inner and (x <= 2 or y <= 79):
                cv.put(x, y, RIM[4])
    # the bottom side of the case (seen from the front), under the hotbar
    for y in range(162, 172):
        for x in range(1, 175):
            if CASE(x, y):
                cv.put(x, y, SIDE[2] if y == 163 else (SIDE[0] if y >= 169 else SIDE[1]))
    for x in range(3, 173):
        cv.put(x, 162, RIM[3])
        cv.put(x, 161, RIM[2])
    for x in range(8, 170, 6):
        cv.put(x, 166, SIDE[0])
        cv.put(x + 1, 166, SIDE[0])
    cv.outline(CASE, OUT, box)
    # lattice and slots
    cv.rect(6, 82, 170, 161, LATTICE[1])
    for x in range(6, 170):
        cv.put(x, 82, LATTICE[0])
        cv.put(x, 160, LATTICE[2])
    for y in range(82, 161):
        cv.put(6, y, LATTICE[0])
        cv.put(169, y, LATTICE[2])
    for x in range(7, 169):
        cv.put(x, 138, LATTICE[0])
        cv.put(x, 139, LATTICE[0])
        cv.put(x, 140, LATTICE[2])
    for r, y0 in enumerate(ROWS):
        for c in range(9):
            slot(cv, 8 + 18 * c, y0 + 1, (r * 9 + c) * 7)


def slot(cv, sx, sy, seed):
    """A recessed slot (the 16 x 16 item area): dark back wall at the top, side walls, a lit lip at the bottom."""
    rnd = random.Random(seed)
    for j in range(16):
        for i in range(16):
            dt, dl, dr, db = j / 3, i / 2, (15 - i) / 2, (15 - j) / 1.2
            m = min(dt, dl, dr, db)
            if m >= 1:
                c = SLOT["floor2"] if rnd.random() < 0.15 else SLOT["floor"]
            elif m == dt:
                c = SLOT["back"]
            elif m == db:
                c = SLOT["lip"]
            elif m == dl:
                c = SLOT["left"]
            else:
                c = SLOT["right"]
            cv.put(sx + i, sy + j, c)
    for i in range(16):
        cv.put(sx + i, sy - 1, LATTICE[0])


def strap(cv, cx):
    x0, x1 = cx - 8, cx + 9
    top, bottom = 158, 190
    shape = rounded(x0, top, x1, bottom, 3, "bl br")
    cv.fill(lambda x, y: shape(x - 1, y - 1) and not shape(x, y), (0, 0, 0, 90), (x0, top, x1 + 2, bottom + 2))
    for y in range(top, bottom):
        for x in range(x0, x1):
            if shape(x, y):
                c = STRAP[2]
                if x == x0 + 1 or y == top + 1:
                    c = STRAP[3]
                elif x >= x1 - 2:
                    c = STRAP[1]
                cv.put(x, y, c)
    cv.outline(shape, OUT, (x0, top, x1, bottom))
    # stitching down both sides, and the rivet hole
    for y in range(top + 3, 175, 2):
        cv.put(x0 + 2, y, STRAP[3])
        cv.put(x1 - 3, y, STRAP[1])
    hx = cx - 1
    for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
        cv.put(hx + dx, 168 + dy, OUT)
    cv.put(hx + 2, 169, STRAP[3])
    cv.put(hx, 170, STRAP[3])
    cv.put(hx + 1, 170, STRAP[3])
    # the strap's lower half is darker where it goes through the buckle
    for y in range(181, bottom - 1):
        for x in range(x0 + 1, x1 - 1):
            if shape(x, y):
                cv.put(x, y, STRAP[1] if x < x1 - 2 else STRAP[0])
    buckle(cv, cx, 176)


def buckle(cv, cx, top):
    x0, x1, y0, y1 = cx - 11, cx + 12, top, top + 12
    ring = rounded(x0, y0, x1, y1, 3)
    hole = rounded(x0 + 3, y0 + 3, x1 - 3, y1 - 3, 1)
    frame = lambda x, y: ring(x, y) and not hole(x, y)
    cv.fill(lambda x, y: frame(x - 1, y - 1) and not frame(x, y) and not hole(x, y), (0, 0, 0, 100), (x0, y0, x1 + 2, y1 + 2))
    for y in range(y0, y1):
        for x in range(x0, x1):
            if frame(x, y):
                c = BRASS[2]
                if (not ring(x - 1, y) or not ring(x, y - 1)) or (hole(x + 1, y) or hole(x, y + 1)):
                    c = BRASS[3]
                if not ring(x + 1, y) or not ring(x, y + 1) or hole(x - 1, y) or hole(x, y - 1):
                    c = BRASS[1]
                cv.put(x, y, c)
    cv.outline(frame, BRASS[0], (x0, y0, x1, y1))
    # the prong across the middle of the hole
    for y in range(y0 + 3, y1 - 3):
        cv.put(cx, y, BRASS[2])
        cv.put(cx + 1, y, BRASS[1])
    cv.put(cx, y0 + 3, BRASS[3])
    # glints
    cv.put(x0 + 2, y0 + 1, (255, 255, 255, 230))
    cv.put(x0 + 3, y0 + 1, (255, 255, 255, 160))


# ---------------------------------------------------------------------------------------------------------------
def paint():
    cv = Canvas(W, H)
    lid(cv)
    boards(cv)
    paper(cv)
    for y in (7, 25, 43, 61):
        glass(cv, 7, y)
    portrait(cv)
    glass(cv, 76, 61)
    notes(cv)
    clipboard(cv)
    leather_map(cv)
    note_card(cv)
    scroll(cv)
    pencil(cv)
    case(cv)
    # the paper's torn bottom edge hangs over the case's top rim
    for x in range(5, 112):
        b = paper_bottom(x)
        if b >= 79:
            cv.put(x, 78, PAPER[2] if (x * 7) % 3 else PAPER[0])
    for cx in (33, 141):
        strap(cv, cx)
    return cv


def notebook_button(highlight):
    """The recipe book button (20 x 18): a little leather notebook with a green ribbon."""
    cv = Canvas(20, 18)
    cover = rounded(2, 2, 18, 16, 1)
    cv.fill(lambda x, y: cover(x - 1, y - 1) and not cover(x, y), (0, 0, 0, 90), (2, 2, 20, 18))
    for y in range(2, 16):
        for x in range(2, 18):
            if cover(x, y):
                c = hexc("#7c3a1b")
                if x <= 4:
                    c = hexc("#5a2810")
                elif y == 3 or x == 5:
                    c = hexc("#9a4d25")
                cv.put(x, y, c)
    for y in range(4, 14):
        cv.put(16, y, PAPER[1])
    cv.outline(cover, OUT, (2, 2, 18, 16))
    for y in range(12, 17):
        cv.put(12, y, hexc("#3f8f3a"))
        cv.put(13, y, hexc("#2c6a29"))
    cv.put(12, 17, hexc("#2c6a29"))
    for (x, y) in ((8, 6), (9, 6), (10, 6), (11, 6), (8, 8), (9, 8), (10, 8)):
        cv.put(x, y, BRASS[2])
    if highlight:
        cv.outline(lambda x, y: 0 <= x < 20 and 0 <= y < 18, (255, 255, 255, 255), (0, 0, 20, 18))
    return cv.image()


LANGS = ["en_us", "en_gb", "en_ca", "en_au", "en_nz", "en_pt", "en_ud", "lol_us", "enp", "enws", "es_es", "es_mx",
         "es_ar", "es_cl", "es_ec", "es_uy", "es_ve", "fr_fr", "fr_ca", "de_de", "de_at", "de_ch", "it_it", "pt_br",
         "pt_pt", "nl_nl", "nl_be", "pl_pl", "ru_ru", "uk_ua", "be_by", "sv_se", "nb_no", "nn_no", "no_no", "da_dk",
         "fi_fi", "cs_cz", "sk_sk", "hu_hu", "ro_ro", "tr_tr", "el_gr", "ja_jp", "ko_kr", "zh_cn", "zh_tw", "zh_hk",
         "lzh", "vi_vn", "th_th", "id_id", "ms_my", "fil_ph", "ar_sa", "he_il", "bg_bg", "hr_hr", "sr_sp", "sr_cs",
         "sl_si", "lt_lt", "lv_lv", "et_ee", "ca_es", "eu_es", "gl_es", "is_is", "ga_ie", "cy_gb", "af_za", "hi_in",
         "kk_kz", "ka_ge", "hy_am", "az_az", "mk_mk", "sq_al", "bs_ba", "mn_mn", "fa_ir", "ta_in", "eo_uy", "la_la",
         "lb_lu", "br_fr", "fy_nl", "gd_gb", "gv_im", "kw_gb", "oc_fr", "sxu", "szl", "tt_ru", "vec_it", "yo_ng",
         "zlm_arab", "rpr", "ry_ua", "esan", "isv", "ovd", "tok", "nah", "qya_aa", "tlh_aa", "ast_es", "bak", "bar",
         "brb", "nds_de", "hn_no", "fo_fo", "fra_de", "fur_it", "ig_ng", "io_en", "jbo_en", "lmo", "li_li", "ksh",
         "mt_mt", "nap_it", "ru_ru", "se_no", "sah_sah", "tl_ph", "tzo_mx", "val_es", "zh_cn"]


def write_assets(out):
    cv = paint()
    window = cv.image(0, WIN_H)
    tex = Image((256, 256))
    tex.alpha_composite(window, (0, 0))
    strip = cv.image(STRIP_TOP, H)
    files = {
        "assets/minecraft/textures/gui/container/inventory.png": tex,
        "assets/harvestmc/textures/font/gui/inventory_straps.png": strip,
        "assets/minecraft/textures/gui/sprites/recipe_book/button.png": notebook_button(False),
        "assets/minecraft/textures/gui/sprites/recipe_book/button_highlighted.png": notebook_button(True),
    }
    for name in ("helmet", "chestplate", "leggings", "boots", "shield"):
        files[f"assets/minecraft/textures/gui/sprites/container/slot/{name}.png"] = Image((16, 16))
    for path, im in files.items():
        full = os.path.join(out, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        im.save(full)
    # the straps glyph and its shift live in the default font (lang strings can't pick a font)
    font_path = os.path.join(out, "assets/minecraft/font/default.json")
    font = {"providers": []}
    if os.path.exists(font_path):
        with open(font_path, encoding="utf-8") as f:
            font = json.load(f)
    font["providers"] = [p for p in font["providers"]
                         if not (p.get("file") == "harvestmc:font/gui/inventory_straps.png" or STRAP_SHIFT in p.get("advances", {}))]
    font["providers"].append({"type": "space", "advances": {STRAP_SHIFT: -TITLE_X}})
    font["providers"].append({"type": "bitmap", "file": "harvestmc:font/gui/inventory_straps.png",
                              "ascent": STRIP_ASCENT, "height": H - STRIP_TOP, "chars": [STRAP_GLYPH]})
    with open(font_path, "w", encoding="utf-8") as f:
        json.dump(font, f, indent=2)
    title = "§f" + STRAP_SHIFT + STRAP_GLYPH
    for lang in sorted(set(LANGS)):
        path = os.path.join(out, f"assets/minecraft/lang/{lang}.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = {}
        if os.path.exists(path):              # keep other tools' keys (farm_hud.py: menu.game)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        data["container.crafting"] = title
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    return cv


def previews(cv, out):
    """In game at GUI scale 4 on a teal backdrop, and a copy with the vanilla slot grid drawn for checking."""
    os.makedirs(out, exist_ok=True)
    s, pad = 4, 10
    bg = Image(((W + 2 * pad) * s, (H + 2 * pad) * s), (52, 128, 140, 255))
    bg.alpha_composite(cv.image().resize((W * s, H * s)), (pad * s, pad * s))
    bg.save(os.path.join(out, "inventory.png"))
    grid = bg.copy()
    px = grid.load()
    slots = [(7, y) for y in (7, 25, 43, 61)] + [(76, 61), (97, 17), (115, 17), (97, 35), (115, 35), (153, 27)]
    slots += [(7 + 18 * c, y) for y in ROWS for c in range(9)]
    for (x0, y0) in slots:
        x, y = (pad + x0 + 1) * s, (pad + y0 + 1) * s
        for i in range(16 * s):
            for (a, b) in ((x + i, y), (x + i, y + 16 * s - 1), (x, y + i), (x + 16 * s - 1, y + i)):
                px[a, b] = (255, 0, 255, 255)
    x, y = (pad + 104) * s, (pad + 61) * s
    grid.alpha_composite(notebook_button(False).resize((20 * s, 18 * s)), (x, y))
    for i in range(H * s):
        px[(pad + 0) * s, (pad * s + i)] = (0, 255, 255, 255)
    for i in range(W * s):
        px[pad * s + i, (pad + WIN_H) * s] = (0, 255, 255, 255)
    grid.save(os.path.join(out, "inventory_grid.png"))


if __name__ == "__main__":
    canvas = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(canvas, sys.argv[sys.argv.index("--previews") + 1])
    print("ok", W, H, "strip ascent", STRIP_ASCENT, "height", H - STRIP_TOP)
