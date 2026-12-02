"""The chicken coop's menus: the coop menu itself (coop_gui.py) and the screens it opens, all in the same red barn.

  HEN HOUSE   buy a hen or a chick at a market stall (price tags), your hen count on a plaque, the next egg
  DRESS UP    a mirror showing a hen in the accessory you have on, a wardrobe with four cubbies for the accessories
  BUY THIS?   buying an accessory: YES, the accessory in a cubby with its price, NO
  DEMOLISH?   KEEP (the coop standing) or DEMOLISH (broken planks and a hammer)

Each screen is a chest whose title draws one big picture (font harvestmc:gui) like the coop menu. The plugin writes
the numbers that change (prices, hen count, timers, the accessory's state) into the title too, with a little pixel
font: one font per text line (harvestmc:gui_t<y> normal, harvestmc:gui_b<y> big, <y> = the GUI row of the text's top),
because a glyph's height on screen is fixed by its font. Characters are white with a dark outline, so the plugin can
tint them (gold prices, green OWNED); "$" is a gold coin. Space characters in harvestmc:gui move the pen: U+E2D0..E2D8
= +1..+256, U+E2E0..E2E8 = -1..-256 (and U+E2E1 is also -2 in the text fonts, the gap between two letters). The mirror's
accessories are small pictures too (U+E210..E213), placed over the hen.

Standalone: python3 coop_menus.py <out dir> [--previews <dir>]. Writes the coop menu (coop_gui.py) and these screens:
textures, harvestmc:gui font, the text fonts. Original art, painted in code, no libraries needed.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
from coop_gui import Image, hexc, OUT, SHADOW, WHITE, BARN, TRIM, WOOD, SIGN, HAY, HEN_PAL, HEN_BIG, HEN_SMALL  # noqa: E402

X0, Y0, W = -4, -26, 184
ASCENT = 13 - Y0                      # chest titles sit at x 8, y 6: a glyph's top is drawn 7 - ascent below y 6
SHIFT = ""                      # -12: from the title's x 8 to the canvas' left edge (x -4)
PLUS = [chr(0xE2D0 + i) for i in range(9)]    # +1 +2 +4 ... +256
MINUS = [chr(0xE2E0 + i) for i in range(9)]   # -1 -2 -4 ... -256
KERN = ""                       # -2
SCREENS = {"hens": "", "dress": "", "buy": "", "demolish": ""}
MIRROR = {"sunhat": "", "party": "", "bow": "", "scarf": ""}
TEXT_LINES = {"t": [40, 59, 95, 112], "b": [40]}   # the GUI rows the plugin writes text on (normal / big letters)
TEXT_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ?/:.,!+-$"

# The 5 x 7 letters the coop menu has, plus digits and what dynamic text needs.
FONT = cg.FONT          # extended in place, so the painted signs can use the new letters too
FONT.update({
    "0": [" ### ", "#   #", "#  ##", "# # #", "##  #", "#   #", " ### "],
    "1": [" # ", "## ", " # ", " # ", " # ", " # ", "###"],
    "2": [" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"],
    "3": [" ### ", "#   #", "    #", "  ## ", "    #", "#   #", " ### "],
    "4": ["   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "],
    "5": ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "],
    "6": [" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### "],
    "7": ["#####", "    #", "   # ", "  #  ", " #   ", " #   ", " #   "],
    "8": [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "],
    "9": [" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### "],
    "F": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "],
    "J": ["  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "],
    "Q": [" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "Z": ["#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"],
    "?": [" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "],
    "/": ["    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "],
    ":": [" ", "#", " ", " ", " ", "#", " "],
    ".": [" ", " ", " ", " ", " ", " ", "#"],
    ",": [" ", " ", " ", " ", " ", "#", "#"],
    "!": ["#", "#", "#", "#", "#", " ", "#"],
    "+": ["     ", "  #  ", "  #  ", "#####", "  #  ", "  #  ", "     "],
    "-": ["    ", "    ", "    ", "####", "    ", "    ", "    "],
    "$": [" ### ", "#####", "#####", "#####", "#####", "#####", " ### "],
})
COIN = [hexc("#fff2a8"), hexc("#ffd23f"), hexc("#e0a527"), hexc("#a8701a")]


class Canvas:
    """A picture over GUI x -4..180 and y -26..(h - 26); same drawing calls as coop_gui.Canvas."""

    def __init__(self, h):
        self.h = h
        self.im = Image((W, h))
        self.px = self.im.load()

    def put(self, x, y, c):
        cx, cy = x - X0, y - Y0
        if c is None or not (0 <= cx < W and 0 <= cy < self.h):
            return
        if c[3] == 255:
            self.px[cx, cy] = c
            return
        r, g, b, a = self.px[cx, cy]
        t = c[3] / 255
        self.px[cx, cy] = c if a == 0 else (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t), 255)

    def get(self, x, y):
        cx, cy = x - X0, y - Y0
        return self.px[cx, cy] if 0 <= cx < W and 0 <= cy < self.h else (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.put(x, y, c)

    def frame(self, x0, y0, x1, y1, c):
        for x in range(x0, x1):
            self.put(x, y0, c)
            self.put(x, y1 - 1, c)
        for y in range(y0, y1):
            self.put(x0, y, c)
            self.put(x1 - 1, y, c)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


def centred(cv, s, cx, y, fill, shade, bold=True):
    cg.text(cv, s, cx - cg.text_width(s, bold=bold) // 2, y, fill, shade, bold=bold)


def sprite2x(cv, rows, pal, x, y, outline=OUT):
    """A char-map sprite at double size with a one-pixel outline (the mirror's close-up)."""
    pts = {}
    for sy, row in enumerate(rows):
        for sx, ch in enumerate(row):
            if ch not in ". ":
                for dx in (0, 1):
                    for dy in (0, 1):
                        pts[(x + sx * 2 + dx, y + sy * 2 + dy)] = pal[ch]
    if outline is not None:
        for (px, py) in list(pts):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (px + dx, py + dy) not in pts:
                    cv.put(px + dx, py + dy, outline)
    for q, c in pts.items():
        cv.put(*q, c)


# ---------------------------------------------------------------------------------------------------------------
# The barn every screen hangs in: roof, red boards, a sign, the dark wall the panels sit on, the player's inventory.
def barn(cv, rows, sign):
    wh = 222 if rows == 6 else 166
    top = 17 + 18 * rows
    cg.roof(cv)
    cv.rect(-1, 1, 177, wh + 1, OUT)
    cg.planks_vertical(cv, 0, 2, 176, wh, BARN, board=6, seed=5)
    for (x0, y0, x1, y1) in ((0, 2, 176, 4), (0, wh - 2, 176, wh), (0, 2, 2, wh), (174, 2, 176, wh)):
        cv.rect(x0, y0, x1, y1, TRIM[0])
    for x in range(2, 174):
        cv.put(x, 4, TRIM[2])
    cv.rect(4, 14, 172, top + 2, OUT)
    cg.planks_horizontal(cv, 5, 15, 171, top + 1, WOOD, board=5, seed=8)
    inventory(cv, wh)
    # the sign, nailed over the top edge, with hens on the roof
    sx0, sy0, sx1, sy1 = 38, -13, 138, 12
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    centred(cv, sign, (sx0 + sx1) // 2, sy0 + 9, WHITE, hexc("#ffeac0"))
    cg.sprite(cv, HEN_SMALL, HEN_PAL, 146, -22)
    cg.sprite(cv, HEN_SMALL, HEN_PAL, 16, -20, flip=True)
    # hay
    cg.tuft(cv, 1, 4, [(-0.9, 0.5), (-1, 0.1), (-0.7, 0.8), (-0.4, 1)], seed=1, size=7)
    cg.tuft(cv, 175, 4, [(0.9, 0.5), (1, 0.1), (0.7, 0.8), (0.4, 1)], seed=2, size=7)
    cg.tuft(cv, 30, 1, [(-0.5, -0.9), (0, -1), (0.4, -0.9)], seed=11, size=5)
    cg.tuft(cv, 146, 1, [(-0.4, -0.9), (0.2, -1), (0.6, -0.8)], seed=12, size=5)
    cg.tuft(cv, sx0 + 1, sy1 - 2, [(-0.9, 0.2), (-0.8, -0.5), (-1, 0.6), (-0.6, 0.9)], seed=5, size=7)
    cg.tuft(cv, sx1 - 2, sy1 - 1, [(0.9, 0.3), (1, -0.2), (0.7, 0.7), (0.4, 1)], seed=6, size=6)
    sides = ((0, 60, -1), (176, 44, 1), (0, 118, -1), (176, 132, 1), (0, 178, -1), (176, 204, 1))
    for i, (x, y, d) in enumerate(sides):
        if y < wh - 8:
            cg.tuft(cv, x, y, [(d, -0.3), (d, 0.25), (d * 0.8, -0.6)], seed=20 + i, size=6)
    cg.tuft(cv, 175, wh, [(0.9, 0.5), (1, 0), (0.6, 0.8)], seed=4, size=6)
    cg.tuft(cv, 6, wh, [(-0.6, 0.8), (-1, 0.3), (0.2, 1)], seed=3, size=5)
    cg.bale(cv, -3, wh - 8, 24, 10)


def inventory(cv, wh):
    """Weathered boards under the player's inventory, a white board behind its label, wooden slots."""
    label = wh - 94                      # where the game writes "Inventory"
    cv.rect(4, label - 1, 172, wh - 3, OUT)
    cg.planks_vertical(cv, 5, label, 171, wh - 4, WOOD, board=7, seed=9)
    cv.rect(5, label - 1, 60, label + 10, OUT)
    cv.rect(6, label, 59, label + 9, TRIM[0])
    cv.rect(6, label + 8, 59, label + 9, TRIM[1])
    for r in range(3):
        for c in range(9):
            cg.slot_cell(cv, 7 + 18 * c, label + 11 + 18 * r)
    for c in range(9):
        cg.slot_cell(cv, 7 + 18 * c, label + 69)


def bar(cv, x0, x1, y0=107, y1=125):
    """A cream plank strip for the bottom buttons."""
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, SIGN + [hexc("#9c7040")], board=4, seed=12)


def egg(cv, x, y):
    cg.sprite(cv, [".##.", "####", "####", ".##."], {"#": hexc("#fff9ee")}, x, y)
    cv.put(x + 1, y + 1, hexc("#ffffff"))


def tag(cv, cx, y0, w=30, h=11, string_to=None):
    """A little paper price tag, centred on cx, with a punched hole and an optional string up to (x, y)."""
    x0 = cx - w // 2
    if string_to is not None:
        sx, sy = string_to
        for i in range(max(1, abs(y0 - sy))):
            t = i / max(1, abs(y0 - sy))
            cv.put(round(sx + (x0 + 3 - sx) * t), round(sy + (y0 + 1 - sy) * t), hexc("#8a5a2c"))
    cv.rect(x0 + 1, y0 + 1, x0 + w + 1, y0 + h + 1, SHADOW)
    cv.rect(x0, y0, x0 + w, y0 + h, OUT)
    cv.rect(x0 + 1, y0 + 1, x0 + w - 1, y0 + h - 1, hexc("#fbf1dc"))
    cv.rect(x0 + 1, y0 + h - 2, x0 + w - 1, y0 + h - 1, hexc("#e8d6b4"))
    cv.put(x0 + 3, y0 + 2, OUT)


CHICK = ["....yYY..", "...YYYYY.", "...YYYEYo", ".YYYYYYYo", "YYyyYYYY.", "YYyyYYYY.", ".YYYYYY..", "..o..o..."]
CHICK_PAL = {"Y": hexc("#ffe066"), "y": hexc("#f2c230"), "E": hexc("#1e1612"), "o": hexc("#f7a23c")}


def weave(cv, x0, y0, x1, y1):
    """Wicker: little offset bricks of two straw browns."""
    for y in range(y0, y1):
        for x in range(x0, x1):
            k = (x + (2 if (y - y0) // 2 % 2 else 0)) % 4
            cv.put(x, y, hexc("#c98d45") if k < 2 else hexc("#a8702f"))
        if (y - y0) % 2 == 1:
            for x in range(x0, x1, 4):
                cv.put(x, y, hexc("#7c4d1e"))


def basket(cv, x0, y0, x1, y1):
    """The basket's handle (its body is drawn after the chick so she sits inside)."""
    cx = (x0 + x1) // 2
    for i in range(-12, 13):
        y = y0 - round(22 * (1 - (i / 12) ** 2))
        cv.put(cx + i, y - 1, OUT)
        cv.put(cx + i, y, hexc("#a8702f"))
        cv.put(cx + i, y + 1, OUT)


def plaque(cv, x0, y0, x1, y1):
    cv.rect(x0 + 2, y0 + 2, x1 + 2, y1 + 2, SHADOW)
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, [hexc("#4a2a12"), hexc("#6b3f1d"), hexc("#7d4c25"), hexc("#946036"), hexc("#3c2010")], board=6, seed=x0)
    cv.frame(x0 + 1, y0 + 1, x1 - 1, y1 - 1, hexc("#a87444"))
    for (nx, ny) in ((x0 + 3, y0 + 3), (x1 - 5, y0 + 3), (x0 + 3, y1 - 5), (x1 - 5, y1 - 5)):
        cg.nail(cv, nx, ny)


def cubby(cv, sx, sy, back=(hexc("#3b2350"), hexc("#5a3a78"))):
    """A framed little shelf box around the slot whose background corner is sx, sy (the item stands in it)."""
    cv.rect(sx - 2, sy - 2, sx + 22, sy + 22, SHADOW)
    cv.rect(sx - 3, sy - 3, sx + 21, sy + 21, OUT)
    cv.rect(sx - 2, sy - 2, sx + 20, sy + 20, hexc("#c08a52"))
    cv.rect(sx - 2, sy - 2, sx + 20, sy - 1, hexc("#e2b27a"))
    cv.rect(sx - 2, sy - 2, sx - 1, sy + 20, hexc("#e2b27a"))
    cv.rect(sx, sy, sx + 18, sy + 18, OUT)
    for y in range(sy + 1, sy + 17):
        cv.rect(sx + 1, y, sx + 17, y + 1, mix(back[0], back[1], (y - sy) / 17))
    cv.rect(sx + 1, sy + 1, sx + 17, sy + 2, mix(back[0], (0, 0, 0, 255), 0.4))


# ---------------------------------------------------------------------------------------------------------------
# HEN HOUSE: buy hens
def stall(cv, x0, y0, x1, y1):
    cg.panel(cv, x0, y0, x1, y1, hexc("#fff3d2"), hexc("#ffe0a0"), hexc("#fff8e6"))
    # a striped awning with a scalloped edge
    for x in range(x0 + 1, x1 - 1):
        c = hexc("#e2574c") if ((x - x0) // 6) % 2 == 0 else hexc("#fff6e6")
        for y in range(y0 + 1, y0 + 13):
            cv.put(x, y, c if y > y0 + 2 else mix(c, (255, 255, 255, 255), 0.25))
        k = (x - x0) % 6
        if k in (1, 2, 3, 4):
            cv.put(x, y0 + 13, c)
        if k in (2, 3):
            cv.put(x, y0 + 14, c)
    for x in range(x0 + 1, x1 - 1):
        k = (x - x0) % 6
        cv.put(x, y0 + (15 if k in (2, 3) else 14 if k in (1, 4) else 13), hexc("#9c3b33"))


def paint_hens():
    cv = Canvas(252)
    barn(cv, 6, "HEN HOUSE")
    # ---- the stall (cols 0-4 rows 0-4): a hen (cols 0-2) and a chick (cols 3-4), each with a price tag hanging
    # from the awning (the plugin writes the prices, or FULL, at y 40)
    x0, y0, x1, y1 = 7, 17, 97, 107
    stall(cv, x0, y0, x1, y1)
    cg.hay_floor(cv, x0 + 2, x1 - 2, 99, seed=34, depth=5)
    cv.rect(60, 32, 63, 106, OUT)                       # the pole between the two
    cv.rect(61, 32, 62, 106, WOOD[3])
    cv.rect(12, 88, 56, 106, OUT)                       # hen: a crate, a nest on it, an egg
    cg.planks_horizontal(cv, 13, 89, 55, 105, WOOD, board=5, seed=31)
    cv.rect(13, 89, 15, 105, WOOD[0])
    cv.rect(53, 89, 55, 105, WOOD[0])
    cg.sprite(cv, HEN_BIG, HEN_PAL, 23, 67)
    cg.hay_floor(cv, 13, 55, 82, seed=33, depth=6)
    egg(cv, 45, 84)
    basket(cv, 66, 92, 92, 106)                         # chick: a wicker basket
    sprite2x(cv, CHICK, CHICK_PAL, 70, 74)
    cg.hay_floor(cv, 67, 91, 88, seed=35, depth=4)
    cv.rect(66, 92, 92, 106, OUT)
    weave(cv, 67, 93, 91, 105)
    for (cx, w) in ((34, 34), (79, 30)):
        for sx in (cx - w // 2 + 3, cx + w // 2 - 4):
            for y in range(32, 38):
                cv.put(sx, y, hexc("#8a5a2c"))
        tag(cv, cx, 38, w=w, h=11)
    # ---- MY HENS (cols 5-8 rows 0-5): a plaque for the count, nest boxes below
    hx0, hy0, hx1, hy1 = 97, 17, 169, 125
    cg.panel(cv, hx0, hy0, hx1, hy1, hexc("#8a5a34"), hexc("#6e4426"), hexc("#a8784a"))
    centred(cv, "MY HENS", 133, 21, WHITE, hexc("#fff0c8"))
    plaque(cv, 103, 33, 163, 59)            # the plugin writes "3/16" in big letters at y 40
    boxes = [(101, 64), (123, 64), (145, 64), (101, 94), (123, 94), (145, 94)]
    for i, (bx, by) in enumerate(boxes):
        cv.rect(bx, by, bx + 21, by + 27, OUT)
        cv.rect(bx + 1, by + 1, bx + 20, by + 26, hexc("#2e1a0c"))
        cg.hay_floor(cv, bx + 1, bx + 20, by + 17, seed=40 + i, depth=5)
        if i in (0, 2, 4):
            cg.sprite(cv, HEN_SMALL, HEN_PAL, bx + 4, by + 9, flip=(i == 2))
        else:
            egg(cv, bx + 6, by + 18)
            egg(cv, bx + 11, by + 19)
        cv.rect(bx, by + 23, bx + 21, by + 27, OUT)
        cg.planks_horizontal(cv, bx + 1, by + 24, bx + 20, by + 26, WOOD, board=3, seed=50 + i)
    # ---- bar: back | next egg (the plugin writes the time at y 112, after the egg)
    bar(cv, 7, 97)
    cv.frame(7, 107, 25, 125, OUT)
    cg.back_arrow(cv, 12, 112)
    egg(cv, 30, 114)
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# DRESS UP: the mirror and the wardrobe
HEN_HEAD = {  # accessories drawn over HEN_BIG at double size (sprite rows, palette, offset in HEN_BIG pixels)
    "party": (["...G...", "...R...", "..RYR..", "..YRY..", ".RYRYR.", "RYRYRYR"],
              {"R": hexc("#5aa9ff"), "Y": hexc("#ffd84a"), "G": hexc("#ffffff")}, (11, -4)),
    "sunhat": (["..YYYY....", ".YYYYYY...", ".YRRRRY...", "YYYYYYYYYY"],
               {"Y": hexc("#f3d27a"), "R": hexc("#e2574c")}, (10, -1)),
    "bow": (["PP.PP", "PPpPP", "PP.PP"], {"P": hexc("#ff7eb6"), "p": hexc("#d94f8f")}, (11, 0)),
    "scarf": (["SsSsSsSs", "sSsSsSsS", "Ss......", "sS......", "Ss......", "ff......"],
              {"S": hexc("#e2574c"), "s": hexc("#fff2e0"), "f": hexc("#ffd84a")}, (9, 9)),
}
MIRROR_HEN = (22, 56)      # where the double-size hen stands in the mirror


def paint_dress():
    cv = Canvas(252)
    barn(cv, 6, "DRESS UP")
    # ---- the mirror (cols 0-3 rows 0-4)
    x0, y0, x1, y1 = 7, 17, 79, 107
    cg.panel(cv, x0, y0, x1, y1, hexc("#d9b8f5"), hexc("#f0dcff"), hexc("#ead2ff"))
    for y in range(y0 + 4, y1 - 2, 8):
        for x in range(x0 + 4 + (4 if (y // 8) % 2 else 0), x1 - 2, 8):
            cv.put(x, y, hexc("#c9a2ec"))
            cv.put(x + 1, y, hexc("#c9a2ec"))
    cx, cy, rx, ry = 43, 62, 27, 41
    inside = lambda x, y, a, b: ((x - cx + 0.5) / a) ** 2 + ((y - cy + 0.5) / b) ** 2 <= 1
    for y in range(cy - ry - 2, cy + ry + 2):
        for x in range(cx - rx - 2, cx + rx + 2):
            if inside(x, y, rx + 1, ry + 1) and not inside(x, y, rx, ry):
                cv.put(x, y, OUT)
            elif inside(x, y, rx, ry) and not inside(x, y, rx - 3, ry - 3):
                t = (x - cx + y - cy) / (rx + ry)
                cv.put(x, y, hexc("#fff2a8") if t < -0.45 else hexc("#ffd23f") if t < 0.3 else hexc("#e0a527"))
            elif inside(x, y, rx - 3, ry - 3) and not inside(x, y, rx - 4, ry - 4):
                cv.put(x, y, hexc("#a8701a"))
            elif inside(x, y, rx - 4, ry - 4):
                cv.put(x, y, mix(hexc("#dff4ff"), hexc("#a9d6f2"), (y - (cy - ry)) / (2 * ry)))
    for i in range(14):
        cv.put(cx - 14 + i, cy - 26 + i, (255, 255, 255, 170))
        cv.put(cx - 13 + i, cy - 26 + i, (255, 255, 255, 120))
        if i < 8:
            cv.put(cx - 18 + i, cy - 16 + i, (255, 255, 255, 140))
    cg.hay_floor(cv, cx - 20, cx + 21, 92, seed=61, depth=5)
    sprite2x(cv, HEN_BIG, HEN_PAL, *MIRROR_HEN)
    # a bow at the top of the frame
    cg.sprite(cv, ["PP.PP", "PPpPP", "PP.PP"], {"P": hexc("#ff7eb6"), "p": hexc("#d94f8f")}, cx - 2, cy - ry - 3)
    # ---- the wardrobe (cols 4-8 rows 0-5): crown, four cubbies on two shelves, a drawer
    wx0, wy0, wx1, wy1 = 79, 17, 169, 125
    cv.rect(wx0, wy0, wx1, wy1, OUT)
    cg.planks_vertical(cv, wx0 + 1, wy0 + 1, wx1 - 1, wy1 - 1, [hexc("#5a2f15"), hexc("#7a4222"), hexc("#8c4e2a"), hexc("#a66437"), hexc("#43220e")], board=9, seed=62)
    cv.rect(wx0 + 1, wy0 + 1, wx1 - 1, wy0 + 14, hexc("#a66437"))
    cv.rect(wx0 + 1, wy0 + 13, wx1 - 1, wy0 + 14, OUT)
    centred(cv, "WARDROBE", 124, 20, WHITE, hexc("#ffe6c4"))
    for (sx, sy) in ((97, 35), (133, 35), (97, 71), (133, 71)):
        cubby(cv, sx, sy)
    for sy in (56, 92):
        cv.rect(wx0 + 1, sy + 13, wx1 - 1, sy + 14, hexc("#3f1f0b"))
    # (the plugin writes each accessory's price or state on a tag under its cubby, at y 59 and y 95)
    for (cx2, ty) in ((106, 57), (142, 57), (106, 93), (142, 93)):
        tag(cv, cx2, ty, w=34, h=11)
    # drawer
    cv.rect(wx0 + 3, 108, wx1 - 3, 123, OUT)
    cg.planks_horizontal(cv, wx0 + 4, 109, wx1 - 4, 122, [hexc("#5a2f15"), hexc("#7a4222"), hexc("#8c4e2a"), hexc("#a66437"), hexc("#43220e")], board=7, seed=63)
    for kx in (110, 136):
        cv.rect(kx, 114, kx + 4, 117, OUT)
        cv.rect(kx + 1, 114, kx + 3, 116, hexc("#ffd23f"))
    # ---- bar: back | take off
    bar(cv, 7, 79)
    cv.frame(7, 107, 25, 125, OUT)
    cg.back_arrow(cv, 12, 112)
    centred(cv, "TAKE OFF", 52, 112, WHITE, hexc("#f3e4c8"), bold=False)
    return cv.im


def accessory_glyph(kind):
    """The accessory alone, at double size, placed over the mirror hen. Returns (image, x of its left edge)."""
    rows, pal, (ax, ay) = HEN_HEAD[kind]
    hx, hy = MIRROR_HEN
    left, top = hx + ax * 2 - 1, hy + ay * 2 - 1      # one pixel of outline around the sprite
    w, h = len(rows[0]) * 2 + 2, len(rows) * 2 + 2
    pad = top - 13                                      # the glyph starts at GUI y 13 (ascent 0)
    sub = Canvas(400)
    sprite2x(sub, rows, pal, 1 + X0, 1 + Y0)            # drawn at the sub-canvas' top-left corner
    im = Image((w, pad + h))
    for y in range(h):
        for x in range(w):
            im.data[pad + y][x] = sub.px[x, y]
    return im, left


# ---------------------------------------------------------------------------------------------------------------
# BUY THIS? and DEMOLISH? (three rows)
CHECK = ["..........##", ".........###", "........###.", "##.....###..", "###...###...", ".###.###....", "..#####.....", "...###......"]
BIG_X = ["##.....##", "###...###", ".###.###.", "..#####..", "...###...", "..#####..", ".###.###.", "###...###", "##.....##"]
HAMMER = ["hhhhhhhhhh", "Hhhhhhhhhh", "hhhhhhhhhh", "....ww....", "....ww....", "....ww....", "....ww....", "....wW....", "....wW...."]


def paint_buy():
    cv = Canvas(196)
    barn(cv, 3, "BUY THIS?")
    cg.panel(cv, 7, 17, 61, 71, hexc("#7fd96a"), hexc("#c8f5b6"), hexc("#b9f0a4"))
    cg.sprite(cv, CHECK, {"#": hexc("#ffffff")}, 28, 32)
    centred(cv, "YES", 34, 55, WHITE, hexc("#e8ffe0"))
    cv.rect(61, 17, 115, 71, OUT)
    cg.planks_vertical(cv, 62, 18, 114, 70, WOOD, board=6, seed=71)
    cubby(cv, 79, 35)
    tag(cv, 88, 57, w=40, h=11)                         # the plugin writes the price at y 59
    cg.panel(cv, 115, 17, 169, 71, hexc("#ff7d6e"), hexc("#ffcbc2"), hexc("#ffb4a8"))
    cg.sprite(cv, BIG_X, {"#": hexc("#ffffff")}, 138, 31)
    centred(cv, "NO", 142, 55, WHITE, hexc("#ffe4e0"))
    return cv.im


def paint_demolish():
    cv = Canvas(196)
    barn(cv, 3, "DEMOLISH?")
    cg.panel(cv, 7, 17, 79, 71, hexc("#8fd8ff"), hexc("#d6f3ff"), hexc("#c8eeff"))
    for x in range(8, 78):
        for y in range(62, 70):
            cv.put(x, y, hexc("#6cc24a") if y > 63 else hexc("#94dd6b"))
    cg.little_coop(cv, 24, 33)
    centred(cv, "KEEP", 43, 21, WHITE, hexc("#d8f0ff"))
    cv.rect(79, 17, 97, 71, OUT)
    cg.planks_vertical(cv, 80, 18, 96, 70, WOOD, board=4, seed=72)
    centred(cv, "OR", 88, 40, WHITE, hexc("#f3e4c8"), bold=False)
    cg.panel(cv, 97, 17, 169, 71, hexc("#ff8a6b"), hexc("#ffd2a8"), hexc("#ffb08f"))
    for x in range(98, 168):
        for y in range(62, 70):
            cv.put(x, y, hexc("#9c7a52") if y > 63 else hexc("#b8946a"))
    # a heap of red boards from the coop, with its little roof on top and a hammer swinging down
    for (px, py, dy, n) in ((101, 58, -0.25, 22), (120, 55, 0.2, 24), (139, 57, -0.15, 24), (108, 52, 0.35, 18),
                            (130, 50, -0.4, 16), (146, 51, 0.3, 18), (115, 47, -0.1, 20)):
        for k in range(n):
            x, y = px + k, round(py + dy * k)
            cv.put(x, y - 1, OUT)
            cv.put(x, y, BARN[3])
            cv.put(x, y + 1, BARN[2])
            cv.put(x, y + 2, BARN[1])
            cv.put(x, y + 3, OUT)
        cv.put(px - 1, round(py) + 1, OUT)
        cv.put(px + n, round(py + dy * (n - 1)) + 1, OUT)
    for i in range(7):     # the roof, slid off
        cv.rect(121 + i, 45 - i, 145 - i, 46 - i, OUT if i in (0, 6) else (WOOD[2] if i % 2 else WOOD[1]))
    cg.sprite(cv, HAMMER, {"h": hexc("#9aa0ab"), "H": hexc("#d4d8de"), "w": hexc("#a66437"), "W": hexc("#7a4222")}, 149, 30)
    centred(cv, "DEMOLISH", 133, 21, WHITE, hexc("#ffe4d8"))
    tag(cv, 133, 57, w=40, h=11)                        # the plugin writes the refund at y 59
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# The pixel text the plugin writes into titles.
def char_image(ch, scale):
    rows = FONT[ch]
    w, h = len(rows[0]) * scale, 7 * scale
    im = Image((w + 2, h + 2))
    pts = {}
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v == "#":
                for dx in range(scale):
                    for dy in range(scale):
                        pts[(1 + x * scale + dx, 1 + y * scale + dy)] = (x, y)
    for (px, py) in list(pts):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (px + dx, py + dy)
                if q not in pts and 0 <= q[0] < w + 2 and 0 <= q[1] < h + 2:
                    im.data[q[1]][q[0]] = OUT
    for (px, py), (x, y) in pts.items():
        if ch == "$":
            c = COIN[0] if x == 0 or y == 0 else COIN[2] if x == 4 or y == 6 else COIN[1]
            if x == 2 and 2 <= y <= 4:
                c = COIN[3]
        else:
            c = (255, 255, 255, 255) if y < 4 else (226, 226, 226, 255)
        im.data[py][px] = c
    return im


def text_font(kind, y):
    """One text line: every character in a cell that starts at GUI y 13 (ascent 0) with the letter at row y."""
    scale = 2 if kind == "b" else 1
    cw, chh = 5 * scale + 2, 7 * scale + 2
    pad = (y - 1) - 13
    ch_h = pad + chh
    im = Image((cw * len(TEXT_CHARS), ch_h))
    widths = {}
    for i, ch in enumerate(TEXT_CHARS):
        g = char_image(ch, scale)
        widths[ch] = len(FONT[ch][0])
        for yy in range(g.size[1]):
            for xx in range(g.size[0]):
                im.data[pad + yy][i * cw + xx] = g.data[yy][xx]
    name = f"gui_{kind}{y}"
    font = {"providers": [
        {"type": "space", "advances": {" ": 4 * scale + 2, KERN: -2}},
        {"type": "bitmap", "file": f"harvestmc:font/gui/text/{name}.png", "ascent": 0, "height": ch_h, "chars": [TEXT_CHARS]}]}
    return name, im, font, widths


def write_assets(out):
    tex = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(os.path.join(tex, "text"), exist_ok=True)
    os.makedirs(fonts, exist_ok=True)
    images = {}
    providers = [{"type": "space", "advances": {cg.SPACE: cg.SHIFT, **{PLUS[i]: 2 ** i for i in range(9)},
                                                **{MINUS[i]: -(2 ** i) for i in range(9)}}}]
    for level, ch in cg.GLYPHS.items():
        im = cg.paint(level)
        images[f"coop_l{level}"] = im
        im.save(os.path.join(tex, f"coop_l{level}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/coop_l{level}.png", "height": im.size[1], "ascent": ASCENT, "chars": [ch]})
    for key, painter in (("hens", paint_hens), ("dress", paint_dress), ("buy", paint_buy), ("demolish", paint_demolish)):
        im = painter()
        images[key] = im
        im.save(os.path.join(tex, f"coop_{key}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/coop_{key}.png", "height": im.size[1], "ascent": ASCENT, "chars": [SCREENS[key]]})
    lefts = {}
    for kind, ch in MIRROR.items():
        im, left = accessory_glyph(kind)
        lefts[kind] = left
        im.save(os.path.join(tex, f"mirror_{kind}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/mirror_{kind}.png", "height": im.size[1], "ascent": 0, "chars": [ch]})
    with open(os.path.join(fonts, "gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    widths = {}
    for kind, ys in TEXT_LINES.items():
        for y in ys:
            name, im, font, widths = text_font(kind, y)
            im.save(os.path.join(tex, "text", f"{name}.png"))
            with open(os.path.join(fonts, f"{name}.json"), "w") as f:
                json.dump(font, f, indent=2, ensure_ascii=True)
                f.write("\n")
    items = os.path.join(out, "assets/harvestmc/items")
    os.makedirs(items, exist_ok=True)
    with open(os.path.join(items, "gui_blank.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:empty"}}, f, indent=2)
        f.write("\n")
    return images, lefts, widths


def previews(images, out):
    os.makedirs(out, exist_ok=True)
    scale = 3
    for key, im in images.items():
        bg = Image(((W + 24) * scale, (im.size[1] + 24) * scale), (40, 52, 40, 255))
        bg.alpha_composite(im.resize((W * scale, im.size[1] * scale)), (12 * scale, 12 * scale))
        bg.save(os.path.join(out, f"{key}.png"))


if __name__ == "__main__":
    imgs, mirror_lefts, char_widths = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(imgs, sys.argv[sys.argv.index("--previews") + 1])
    print("mirror lefts", mirror_lefts)
    print("widths", " ".join(f"{k}={v}" for k, v in char_widths.items()))
