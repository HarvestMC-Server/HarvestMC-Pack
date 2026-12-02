"""Chicken coop menu art: a red barn with hay poking out, a wooden CHICKEN COOP sign and pixel hens.

The menu is a 6-row chest whose title is one big font glyph (harvestmc:gui) drawn over the whole window, so every
pixel here lands on the screen 1:1 (one art pixel = one GUI pixel). Sections line up with the chest's slots: the
plugin fills each section with invisible items, so hovering shows its tooltip and clicking any slot in it works.

  UPGRADE   slots cols 0-4, rows 0-4   (big panel, left)
  bar       slots cols 0-4, row 5      (back | level stars | demolish)
  HENS      slots cols 5-8, rows 0-2   (buy hens)
  DRESS UP  slots cols 5-8, rows 3-5   (hats and bows for hens)

One image per coop level (the stars on the bar and the UPGRADE panel change; level 3 says MAX).

Standalone: python3 coop_gui.py <out dir> [--previews <dir>]. Writes assets under <out dir>/assets (font json,
textures, the invisible gui_blank item) for the pack overlay. Original art, painted in code. Needs no libraries beyond the standard ones.
"""
import json
import os
import random
import struct
import sys
import zlib


class Image:
    """Just enough of an RGBA image (no Pillow needed): pixels, nearest-neighbour scaling, compositing, PNG out."""

    NEAREST = 0

    def __init__(self, size, fill=(0, 0, 0, 0)):
        self.size = size
        self.data = [[fill] * size[0] for _ in range(size[1])]

    @classmethod
    def new(cls, mode, size, fill=(0, 0, 0, 0)):
        return cls(size, fill)

    def load(self):
        img = self

        class Access:
            def __getitem__(self, xy):
                return img.data[xy[1]][xy[0]]

            def __setitem__(self, xy, c):
                img.data[xy[1]][xy[0]] = c
        return Access()

    def copy(self):
        out = Image(self.size)
        out.data = [row[:] for row in self.data]
        return out

    def resize(self, size, _mode=0):
        sx, sy = self.size[0] / size[0], self.size[1] / size[1]
        out = Image(size)
        out.data = [[self.data[int(y * sy)][int(x * sx)] for x in range(size[0])] for y in range(size[1])]
        return out

    def alpha_composite(self, other, at):
        ox, oy = at
        for y, row in enumerate(other.data):
            ty = oy + y
            if not 0 <= ty < self.size[1]:
                continue
            dst = self.data[ty]
            for x, c in enumerate(row):
                tx = ox + x
                if c[3] == 0 or not 0 <= tx < self.size[0]:
                    continue
                if c[3] == 255:
                    dst[tx] = c
                    continue
                r, g, b, a = dst[tx]
                t = c[3] / 255
                dst[tx] = (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t), max(a, c[3]))

    def save(self, path):
        w, h = self.size
        raw = b"".join(b"\x00" + bytes(v for c in row for v in c) for row in self.data)

        def chunk(tag, body):
            return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

# Canvas: GUI x -4..180, y -26..226 (the chest window is 176 x 222 at 0,0). Glyphs must stay within 256 x 256.
X0, Y0 = -4, -26
W, H = 184, 252
ASCENT = 13 - Y0          # title text sits at y 6 and a glyph's top is drawn at 7 - ascent above that
SHIFT = -8 + X0           # title text starts at x 8
GLYPHS = {1: "", 2: "", 3: ""}
SPACE = ""


def hexc(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


OUT = hexc("#2a160a")       # outline brown-black
SHADOW = hexc("#1b0e06", 150)
WHITE = hexc("#ffffff")

BARN = [hexc("#7e2419"), hexc("#a3321f"), hexc("#b93d29"), hexc("#cf5038"), hexc("#5e1a12")]   # dark, mid, base, light, seam
TRIM = [hexc("#f6efe0"), hexc("#dccfb5"), hexc("#b9a888")]
WOOD = [hexc("#5a3518"), hexc("#7a4a24"), hexc("#946033"), hexc("#ad7a45"), hexc("#3f230e")]  # dark, mid, base, light, seam
SIGN = [hexc("#e9c98f"), hexc("#d4ab6a"), hexc("#b5874a"), hexc("#f6dfae")]                   # base, mid, dark, light
HAY = [hexc("#fff1b5"), hexc("#f6d873"), hexc("#e2b54a"), hexc("#bf8f2e"), hexc("#94681c")]

rng = random.Random(7)


class Canvas:
    def __init__(self):
        self.im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.px = self.im.load()

    def put(self, x, y, c):
        cx, cy = x - X0, y - Y0
        if 0 <= cx < W and 0 <= cy < H and c is not None:
            if c[3] == 255:
                self.px[cx, cy] = c
            else:
                r, g, b, a = self.px[cx, cy]
                t = c[3] / 255
                if a == 0:
                    self.px[cx, cy] = c
                else:
                    self.px[cx, cy] = (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t), 255)

    def get(self, x, y):
        cx, cy = x - X0, y - Y0
        return self.px[cx, cy] if 0 <= cx < W and 0 <= cy < H else (0, 0, 0, 0)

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


# ---------------------------------------------------------------------------------------------------------------
# Pixel font (5x7, original) with outline and a soft drop shadow.
FONT = {
    "A": [" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "B": ["#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "],
    "C": [" ### ", "#   #", "#    ", "#    ", "#    ", "#   #", " ### "],
    "D": ["#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "],
    "E": ["#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"],
    "G": [" ### ", "#   #", "#    ", "# ###", "#   #", "#   #", " ####"],
    "H": ["#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"],
    "I": ["###", " # ", " # ", " # ", " # ", " # ", "###"],
    "K": ["#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"],
    "L": ["#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"],
    "M": ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"],
    "N": ["#   #", "##  #", "# # #", "#  ##", "#   #", "#   #", "#   #"],
    "O": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "P": ["#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "],
    "R": ["#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"],
    "S": [" ### ", "#   #", "#    ", " ### ", "    #", "#   #", " ### "],
    "U": ["#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "],
    "V": ["#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "],
    "X": ["#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"],
    "Y": ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
    " ": ["  ", "  ", "  ", "  ", "  ", "  ", "  "],
}


def text_width(s, bold=False):
    return sum(len(FONT[ch][0]) + (1 if bold else 0) for ch in s) + (len(s) - 1)


def text(cv, s, x, y, fill, shade=None, outline=OUT, bold=False, shadow=True):
    """Draws s with its top-left at x, y (outline sits one pixel outside that box)."""
    pts = set()
    cx = x
    for ch in s:
        g = FONT[ch]
        for gy, row in enumerate(g):
            for gx, v in enumerate(row):
                if v == "#":
                    pts.add((cx + gx, y + gy))
                    if bold:
                        pts.add((cx + gx + 1, y + gy))
        cx += len(g[0]) + (1 if bold else 0) + 1
    ring = set()
    for (px, py) in pts:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (px + dx, py + dy)
                if q not in pts:
                    ring.add(q)
    if shadow:
        for (px, py) in ring | pts:
            if (px, py + 1) not in ring and (px, py + 1) not in pts:
                cv.put(px, py + 1, SHADOW)
    for q in ring:
        cv.put(*q, outline)
    for (px, py) in pts:
        c = fill
        if shade is not None and py >= y + 4:
            c = shade
        cv.put(px, py, c)


def sprite(cv, rows, pal, x, y, outline=OUT, flip=False):
    """Char-map sprite; every filled pixel gets a dark 4-way outline."""
    w = max(len(r) for r in rows)
    pts = {}
    for sy, row in enumerate(rows):
        for sx, ch in enumerate(row):
            if ch != "." and ch != " ":
                px = (w - 1 - sx) if flip else sx
                pts[(x + px, y + sy)] = pal[ch]
    if outline is not None:
        for (px, py) in list(pts):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (px + dx, py + dy)
                if q not in pts:
                    cv.put(*q, outline)
    for q, c in pts.items():
        cv.put(*q, c)


# ---------------------------------------------------------------------------------------------------------------
# Hens (friendly, matching the in-game cartoon hen: russet body, cream bib, red comb, bead eyes, pink cheeks).
HEN_PAL = {
    "B": hexc("#cc7a3e"), "D": hexc("#a45a2a"), "L": hexc("#e9a160"),
    "C": hexc("#f5d096"), "c": hexc("#deae72"),
    "W": hexc("#c26c35"), "w": hexc("#9c5226"),
    "T": hexc("#9e5329"), "t": hexc("#7c3e1c"),
    "H": hexc("#d9984f"), "h": hexc("#f0bd78"),
    "R": hexc("#ef4a3f"), "r": hexc("#b52d26"),
    "Y": hexc("#f7b93c"), "y": hexc("#c98a1e"),
    "E": hexc("#1e1612"), "G": hexc("#ffffff"), "P": hexc("#f4988a"),
}

# Big hen, facing right, 20 x 20.
HEN_BIG = [
    "..............R.R...",
    ".............RRRRR..",
    "............hhhhhR..",
    "...........hhhhhhh..",
    "..t........hhhhEGh..",
    ".tTt......HhhhhEEhYY",
    ".tTTt.....HHhhPhhYYy",
    "tTTTTt....HHHhhhhrR.",
    "tTTTTTBBBBBHHHhhhrR.",
    ".tTTBBLLLLLBHHHHCc..",
    "..TBBLLLLLLLBBBCCC..",
    "..TBWWWWLLLBBBCCCC..",
    "..DBwWWWWWBBBBCCCC..",
    "...DBwwWWWWBBCCCCc..",
    "...DDBwwwWBBBCCCc...",
    "....DDBBBBBBBCCcc...",
    ".....DDDDBBBBccc....",
    ".......DDDDDDD......",
    "........Y...Y.......",
    ".......YYY.YYY......",
]

# Small hen, facing right, 14 x 13.
HEN_SMALL = [
    ".........RR...",
    "........hhhR..",
    "........hhEG..",
    ".tt....HhhEEYY",
    "tTTt...HhPhhy.",
    "tTTBBBBHHhhR..",
    ".TBLLLLBHHCC..",
    ".TBWWWLLBCCC..",
    "..DBwWWBBCCC..",
    "..DDBwwBBCCc..",
    "...DDBBBBcc...",
    ".....DDDD.....",
    "......Y.Y.....",
]

# Accessories drawn over the small hen's head (sprite coordinates of HEN_SMALL).
PARTY_HAT = ["..G..", "..R..", ".RYR.", ".YRY.", "RYRYR"]
BOW = ["PP.PP", "PPRPP", "PP.PP"]
SUN_HAT = [".YYYY.", "YYRRYY", "YYYYYYYY"]
ACC_PAL = dict(HEN_PAL)
ACC_PAL.update({"R": hexc("#5aa9ff"), "Y": hexc("#ffd84a"), "G": hexc("#ffffff"), "P": hexc("#ff7eb6")})
SUN_PAL = dict(HEN_PAL)
SUN_PAL.update({"Y": hexc("#f3d27a"), "R": hexc("#e2574c")})


# ---------------------------------------------------------------------------------------------------------------
# Pieces.
def planks_vertical(cv, x0, y0, x1, y1, pal, board=6, seed=1):
    r = random.Random(seed)
    dark, mid, base, light, seam = pal
    for x in range(x0, x1):
        bx = (x - x0) % board
        for y in range(y0, y1):
            c = base
            if bx == board - 1:
                c = seam
            elif bx == 0:
                c = light
            elif bx == board - 2:
                c = mid
            n = r.random()
            if c is base and n < 0.08:
                c = mid
            elif c is base and n > 0.96:
                c = light
            cv.put(x, y, c)
    # knots
    for _ in range((x1 - x0) * (y1 - y0) // 500):
        kx, ky = r.randrange(x0 + 1, max(x0 + 2, x1 - 2)), r.randrange(y0 + 1, max(y0 + 2, y1 - 2))
        if (kx - x0) % board in (1, 2, 3):
            cv.put(kx, ky, dark)
            cv.put(kx + 1, ky, mid)


def planks_horizontal(cv, x0, y0, x1, y1, pal, board=5, seed=2):
    r = random.Random(seed)
    dark, mid, base, light, seam = pal
    joints = {}
    for y in range(y0, y1):
        by = (y - y0) % board
        row = (y - y0) // board
        if row not in joints:
            joints[row] = r.randrange(x0 + 10, max(x0 + 11, x1 - 10))
        for x in range(x0, x1):
            c = base
            if by == board - 1:
                c = seam
            elif by == 0:
                c = light
            elif by == board - 2:
                c = mid
            if x == joints[row] and by != board - 1:
                c = seam
            n = r.random()
            if c is base and n < 0.07:
                c = mid
            cv.put(x, y, c)


def straw(cv, x, y, dx, dy, length, cols):
    """One straw: a 1-px line from (x, y) going (dx, dy) per step, light at the tip."""
    for i in range(length):
        c = cols[0] if i >= length - 1 else (cols[1] if i > length // 2 else cols[2])
        cv.put(round(x + dx * i), round(y + dy * i), c)


def tuft(cv, x, y, dirs, seed=0, size=6):
    """A clump of hay at (x, y): straws fanned across the given directions from a small knot, outlined dark like
    the other pieces so each straw reads against the barn."""
    import math
    r = random.Random(seed)
    angs = [math.atan2(dy, dx) for dx, dy in dirs]
    lo, hi = min(angs), max(angs)
    if hi - lo > math.pi:  # directions wrapping around +-pi
        angs = [a + 2 * math.pi if a < 0 else a for a in angs]
        lo, hi = min(angs), max(angs)
    mid = (lo + hi) / 2
    spread = max(hi - lo, 1.7)
    lo, hi = mid - spread / 2, mid + spread / 2
    n = 6
    pts = {}
    order = []
    for i in range(n):
        a = lo + (hi - lo) * i / (n - 1) + r.uniform(-0.08, 0.08)
        ln = size + 3 - (abs(i - (n - 1) / 2) * 1.4) + r.randint(-1, 1)
        ln = max(4, round(ln))
        col = [HAY[0], HAY[1], HAY[1], HAY[2]][r.randrange(4)]
        sx, sy = x + r.uniform(-0.8, 0.8), y + r.uniform(-0.8, 0.8)
        for k in range(1, ln):
            q = (round(sx + math.cos(a) * k), round(sy + math.sin(a) * k))
            c = HAY[0] if k >= ln - 2 and col != HAY[2] else col
            if q not in pts:
                order.append(q)
            pts[q] = c
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            q = (x + dx, y + dy)
            if q not in pts:
                order.append(q)
            pts[q] = HAY[3] if dx + dy > 0 else HAY[2]
    for (px, py) in order:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (px + dx, py + dy)
            if q not in pts:
                cv.put(*q, HAY[4])
    for q in order:
        cv.put(*q, pts[q])


def nail(cv, x, y):
    cv.put(x, y, hexc("#4a4a52"))
    cv.put(x + 1, y + 1, hexc("#26262b"))


def panel(cv, x0, y0, x1, y1, top, bottom, rim):
    """A recessed picture panel with a dark outline, a light rim and a two-colour backdrop."""
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        t = (y - y0) / max(1, (y1 - y0 - 2))
        c = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        for x in range(x0 + 1, x1 - 1):
            cv.put(x, y, c)
    for x in range(x0 + 1, x1 - 1):
        cv.put(x, y0 + 1, rim)
    for y in range(y0 + 1, y1 - 1):
        cv.put(x0 + 1, y, rim)


def hay_floor(cv, x0, x1, y, seed=3, depth=5):
    """A bed of straw along y (top edge), drawn into the panel bottom."""
    r = random.Random(seed)
    for x in range(x0, x1):
        h = depth + r.randint(-1, 1)
        for k in range(h):
            yy = y + depth - k
            c = HAY[2] if k < 2 else (HAY[1] if k < h - 1 else HAY[0])
            if r.random() < 0.15:
                c = HAY[3]
            cv.put(x, yy, c)
    for _ in range((x1 - x0) // 3):
        sx = r.randrange(x0, x1 - 3)
        straw(cv, sx, y + r.randint(0, 2), r.choice([-1, 1]) * 0.9, -0.35, r.randint(3, 5), [HAY[0], HAY[1], HAY[2]])


def star(cv, x, y, filled):
    rows = ["...#...", "..###..", "#######", ".#####.", "..###..", ".##.##.", ".#...#."]
    pal = {"#": hexc("#ffd23f") if filled else hexc("#6b4a2c")}
    sprite(cv, rows, pal, x, y)
    if filled:
        cv.put(x + 3, y + 1, hexc("#fff6c4"))
        cv.put(x + 2, y + 2, hexc("#fff6c4"))


def up_arrow(cv, x, y):
    rows = ["....#....", "...###...", "..#####..", ".#######.", "#########", "...###...", "...###...", "...###..."]
    sprite(cv, rows, {"#": hexc("#63d465")}, x, y)
    for i in range(4):
        cv.put(x + 4 - i, y + i, hexc("#b9f5a8"))
    for yy in range(5, 8):
        cv.put(x + 3, y + yy, hexc("#b9f5a8"))
        cv.put(x + 5, y + yy, hexc("#3c9a3e"))


def back_arrow(cv, x, y):
    rows = ["...#....", "..##....", ".#######", "########", ".#######", "..##....", "...#...."]
    sprite(cv, rows, {"#": hexc("#f6efe0")}, x, y)


def door(cv, x, y):
    """A tiny red barn door with a white frame and cross brace (Close), 9 x 9."""
    rows = ["TTTTTTTTT", "TTRRRRRTT", "TRTRRRTRT", "TRRTRTRRT", "TRRRTRRRT", "TRRTRTRRT", "TRTRRRTRT", "TTRRRRRTT", "TTTTTTTTT"]
    sprite(cv, rows, {"T": hexc("#f6efe0"), "R": hexc("#b93d29")}, x, y)


def hammer(cv, x, y):
    """A little hammer (Demolish), 7 x 8."""
    rows = ["hhhhhhh", "Hhhhhhh", "hhhhhhh", "...w...", "...w...", "...w...", "...w...", "...W..."]
    sprite(cv, rows, {"h": hexc("#9aa0ab"), "H": hexc("#e4e7ec"), "w": hexc("#c27a42"), "W": hexc("#7a4222")}, x, y)


def cross(cv, x, y):
    rows = ["##...##", "###.###", ".#####.", "..###..", ".#####.", "###.###", "##...##"]
    sprite(cv, rows, {"#": hexc("#ef5040")}, x, y)
    cv.put(x, y, hexc("#ff9b8f"))
    cv.put(x + 5, y, hexc("#ff9b8f"))


def little_coop(cv, x, y):
    """A tiny red hen house on stilts with a ramp, 38 x 30, top-left at x, y."""
    red = BARN
    # stilts
    for sx in (x + 6, x + 29):
        cv.rect(sx, y + 22, sx + 2, y + 30, WOOD[1])
        cv.put(sx, y + 22, WOOD[3])
    # house body
    cv.rect(x + 3, y + 10, x + 35, y + 23, OUT)
    planks_vertical(cv, x + 4, y + 11, x + 34, y + 22, red, board=4, seed=11)
    # white corner trim + base trim
    cv.rect(x + 4, y + 11, x + 5, y + 22, TRIM[0])
    cv.rect(x + 33, y + 11, x + 34, y + 22, TRIM[1])
    cv.rect(x + 4, y + 21, x + 34, y + 22, TRIM[1])
    # roof (gable) in dark brown shingles
    for i in range(10):
        cv.rect(x + 1 + i * 0 + i, y + 10 - i, x + 37 - i, y + 11 - i, OUT)
    for i in range(1, 9):
        c = WOOD[2] if i % 2 else WOOD[1]
        cv.rect(x + 2 + i, y + 10 - i, x + 36 - i, y + 11 - i, c)
    cv.rect(x + 1, y + 10, x + 37, y + 11, OUT)
    for xx in range(x + 2, x + 36, 3):
        cv.put(xx, y + 9, WOOD[3])
    # round window with warm light
    cv.rect(x + 24, y + 13, x + 30, y + 19, OUT)
    cv.rect(x + 25, y + 14, x + 29, y + 18, hexc("#ffd877"))
    cv.put(x + 25, y + 14, hexc("#fff3c2"))
    cv.rect(x + 26, y + 14, x + 27, y + 18, TRIM[0])
    cv.rect(x + 25, y + 16, x + 29, y + 17, TRIM[0])
    # pop door
    cv.rect(x + 8, y + 15, x + 15, y + 22, OUT)
    cv.rect(x + 9, y + 16, x + 14, y + 22, hexc("#3a1a0c"))
    cv.rect(x + 9, y + 16, x + 14, y + 17, hexc("#5a2c14"))
    # ramp with slats
    for i in range(9):
        cv.put(x + 8 - i, y + 22 + i, OUT)
        cv.put(x + 9 - i, y + 22 + i, WOOD[3])
        cv.put(x + 10 - i, y + 22 + i, WOOD[2])
        cv.put(x + 11 - i, y + 22 + i, OUT)
    for i in range(1, 9, 2):
        cv.put(x + 9 - i, y + 22 + i, WOOD[0])
    # weather vane
    cv.rect(x + 18, y - 4, x + 19, y + 2, OUT)
    cv.rect(x + 15, y - 4, x + 22, y - 3, OUT)
    cv.put(x + 22, y - 4, OUT)
    cv.put(x + 15, y - 5, OUT)


# ---------------------------------------------------------------------------------------------------------------
ROOF = [hexc("#4a2b1f"), hexc("#5f3a2a"), hexc("#734834"), hexc("#8c5a40")]


def roof(cv):
    """A gambrel barn roof behind the sign: steep at the eaves, gentle to the ridge, white trim along its edge."""
    pts = [(-4, 4), (16, -8), (88, -20), (160, -8), (180, 4)]

    def top(x):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            if ax <= x <= bx:
                return round(ay + (by - ay) * (x - ax) / (bx - ax))
        return 4
    for x in range(-4, 180):
        t = top(x)
        for y in range(t, 3):
            row = (y - t)
            c = ROOF[1] if (row // 3) % 2 else ROOF[2]
            if (x + (y // 3) * 3) % 7 == 0:
                c = ROOF[0]
            cv.put(x, y, c)
        cv.put(x, t - 1, OUT)
        cv.put(x, t, TRIM[0])
        cv.put(x, t + 1, TRIM[1])
    for x in range(-4, 180):
        cv.put(x, 2, OUT)


def bale(cv, x, y, w=22, h=11):
    """A little hay bale with two twine bands."""
    cv.rect(x - 1, y - 1, x + w + 1, y + h + 1, OUT)
    r = random.Random(x * 31 + y)
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            c = HAY[1]
            n = r.random()
            if yy == y:
                c = HAY[0]
            elif n < 0.18:
                c = HAY[2]
            elif n > 0.9:
                c = HAY[0]
            if yy >= y + h - 2:
                c = HAY[2] if n < 0.6 else HAY[3]
            cv.put(xx, yy, c)
    for bx in (x + 5, x + w - 6):
        for yy in range(y, y + h):
            cv.put(bx, yy, hexc("#8a5a2c"))
    for i in range(6):
        straw(cv, x + r.randrange(0, w), y + h - 1, r.uniform(-0.6, 0.6), 0.9, r.randint(2, 4), [HAY[0], HAY[1], HAY[2]])
        straw(cv, x + r.randrange(0, w), y, r.uniform(-0.7, 0.7), -0.9, r.randint(2, 4), [HAY[0], HAY[1], HAY[2]])


def slot_cell(cv, x, y):
    """A wooden inventory slot (18 x 18 at the slot's background corner)."""
    cv.rect(x, y, x + 18, y + 18, hexc("#8a6440"))
    cv.rect(x, y, x + 17, y + 1, hexc("#4a2c14"))
    cv.rect(x, y, x + 1, y + 17, hexc("#4a2c14"))
    cv.rect(x + 1, y + 17, x + 18, y + 18, hexc("#e6c48f"))
    cv.rect(x + 17, y + 1, x + 18, y + 18, hexc("#e6c48f"))
    cv.put(x + 17, y, hexc("#8a6440"))
    cv.put(x, y + 17, hexc("#8a6440"))


def paint(level):
    cv = Canvas()
    roof(cv)
    # ---- barn body (the whole window), red boards with white trim
    cv.rect(-1, 1, 177, 223, OUT)
    planks_vertical(cv, 0, 2, 176, 222, BARN, board=6, seed=5)
    # white trim around the edge
    for (x0, y0, x1, y1) in ((0, 2, 176, 4), (0, 220, 176, 222), (0, 2, 2, 222), (174, 2, 176, 222)):
        cv.rect(x0, y0, x1, y1, TRIM[0])
    for x in range(2, 174):
        cv.put(x, 4, TRIM[2])
    # ---- the top half: a darker barn wall the pictures hang on
    cv.rect(4, 14, 172, 127, OUT)
    planks_horizontal(cv, 5, 15, 171, 126, WOOD, board=5, seed=8)

    # ---- UPGRADE panel (cols 0-4 rows 0-4): sunny sky, the little coop and a big hen
    ux0, uy0, ux1, uy1 = 7, 17, 97, 107
    panel(cv, ux0, uy0, ux1, uy1, hexc("#8fd8ff"), hexc("#d6f3ff"), hexc("#c8eeff"))
    # clouds
    for (cx, cy) in ((14, 33), (66, 30)):
        cv.rect(cx, cy, cx + 12, cy + 3, hexc("#ffffff"))
        cv.rect(cx + 3, cy - 2, cx + 9, cy, hexc("#ffffff"))
        cv.rect(cx + 1, cy + 3, cx + 11, cy + 4, hexc("#e4f6ff"))
    # grass hill
    for x in range(ux0 + 1, ux1 - 1):
        top = 84 + round(3 * ((x - 52) / 45) ** 2)
        for y in range(top, uy1 - 1):
            c = hexc("#6cc24a") if y > top + 1 else hexc("#94dd6b")
            if y > top + 9:
                c = hexc("#58ab3c")
            cv.put(x, y, c)
    little_coop(cv, 45, 58)
    hay_floor(cv, ux0 + 2, ux1 - 2, 99, seed=21, depth=6)
    sprite(cv, HEN_BIG, HEN_PAL, 16, 70)
    # heading
    tw = text_width("UPGRADE", bold=True)
    text(cv, "UPGRADE", ux0 + (ux1 - ux0 - tw) // 2, 21, WHITE, hexc("#d8f0ff"), bold=True)
    if level < 3:
        up_arrow(cv, 82, 44)
    else:
        text(cv, "MAX", 74, 44, hexc("#ffd23f"), hexc("#f2b31c"), bold=False)

    # ---- bar under it (row 5): back | level stars | demolish
    bx0, by0, bx1, by1 = 7, 107, 97, 125
    cv.rect(bx0, by0, bx1, by1, OUT)
    planks_horizontal(cv, bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, SIGN + [hexc("#9c7040")], board=4, seed=12)
    # three little boards: close (col 0, a barn door), level (cols 1-3), demolish (col 4, a hammer)
    for (x0, x1) in ((7, 25), (79, 97)):
        cv.frame(x0, by0, x1, by1, OUT)
    door(cv, 12, 112)
    hammer(cv, 85, 112)
    text(cv, "LV", 29, 112, WHITE, hexc("#f3e4c8"))
    for i in range(3):
        star(cv, 44 + i * 11, 112, i < level)

    # ---- HENS panel (cols 5-8 rows 0-2): warm straw yellow with three hens
    hx0, hy0, hx1, hy1 = 97, 17, 169, 71
    panel(cv, hx0, hy0, hx1, hy1, hexc("#ffd877"), hexc("#ffe9b0"), hexc("#fff0c8"))
    hay_floor(cv, hx0 + 2, hx1 - 2, 60, seed=31, depth=8)
    sprite(cv, HEN_SMALL, HEN_PAL, 103, 48)
    sprite(cv, HEN_SMALL, HEN_PAL, 150, 46, flip=True)
    sprite(cv, HEN_SMALL, HEN_PAL, 126, 52)
    tw = text_width("HENS", bold=True)
    text(cv, "HENS", hx0 + (hx1 - hx0 - tw) // 2, 21, WHITE, hexc("#fff0c8"), bold=True)
    # a few eggs in the straw
    for (ex, ey) in ((120, 63), (145, 64), (157, 62)):
        sprite(cv, [".#.", "###", "###"], {"#": hexc("#fff9ee")}, ex, ey)

    # ---- DRESS UP panel (cols 5-8 rows 3-5): soft purple with hens in a party hat, a bow and a sun hat
    dx0, dy0, dx1, dy1 = 97, 71, 169, 125
    panel(cv, dx0, dy0, dx1, dy1, hexc("#c99bf0"), hexc("#f0d9ff"), hexc("#e3c6ff"))
    # little bunting across the top
    for i, x in enumerate(range(dx0 + 3, dx1 - 4, 7)):
        col = [hexc("#ff7eb6"), hexc("#5aa9ff"), hexc("#ffd84a"), hexc("#7be07b")][i % 4]
        sprite(cv, ["###", ".#."], {"#": col}, x, 85, outline=None)
    cv.rect(dx0 + 2, 84, dx1 - 2, 85, OUT)
    hay_floor(cv, dx0 + 2, dx1 - 2, 113, seed=41, depth=8)
    sprite(cv, HEN_SMALL, HEN_PAL, 104, 103)
    sprite(cv, PARTY_HAT, ACC_PAL, 112, 97)
    sprite(cv, HEN_SMALL, HEN_PAL, 148, 104, flip=True)
    sprite(cv, BOW, ACC_PAL, 149, 102)
    sprite(cv, HEN_SMALL, HEN_PAL, 126, 107)
    sprite(cv, SUN_HAT, SUN_PAL, 132, 104)
    tw = text_width("DRESS UP", bold=True)
    text(cv, "DRESS UP", dx0 + (dx1 - dx0 - tw) // 2, 75, WHITE, hexc("#f6eaff"), bold=True)

    # ---- player inventory: weathered boards, a painted board for the "Inventory" label, wooden slots
    cv.rect(4, 127, 172, 219, OUT)
    planks_vertical(cv, 5, 128, 171, 218, WOOD, board=7, seed=9)
    cv.rect(5, 127, 60, 138, OUT)
    cv.rect(6, 128, 59, 137, TRIM[0])
    cv.rect(6, 136, 59, 137, TRIM[1])
    for r in range(3):
        for c in range(9):
            slot_cell(cv, 7 + 18 * c, 139 + 18 * r)
    for c in range(9):
        slot_cell(cv, 7 + 18 * c, 197)

    # ---- the CHICKEN COOP sign hanging over the top edge, nailed, with a hen sitting on it
    sx0, sy0, sx1, sy1 = 38, -13, 138, 12
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        nail(cv, nx, ny)
    tw = text_width("CHICKEN COOP", bold=True)
    text(cv, "CHICKEN COOP", sx0 + (sx1 - sx0 - tw) // 2, sy0 + 9, hexc("#ffffff"), hexc("#ffeac0"), bold=True)
    sprite(cv, HEN_SMALL, HEN_PAL, 146, -22)
    sprite(cv, HEN_SMALL, HEN_PAL, 16, -20, flip=True)

    # ---- hay poking out everywhere: corners, the sign, between the boards
    U, D_, L_, R_ = (0, -1), (0, 1), (-1, 0), (1, 0)
    # under the eaves
    tuft(cv, 1, 4, [(-0.9, 0.5), (-1, 0.1), (-0.7, 0.8), (-0.4, 1)], seed=1, size=7)
    tuft(cv, 175, 4, [(0.9, 0.5), (1, 0.1), (0.7, 0.8), (0.4, 1)], seed=2, size=7)
    # out of the hayloft gaps either side of the sign
    tuft(cv, 30, 1, [(-0.5, -0.9), (0, -1), (0.4, -0.9)], seed=11, size=5)
    tuft(cv, 146, 1, [(-0.4, -0.9), (0.2, -1), (0.6, -0.8)], seed=12, size=5)
    tuft(cv, sx0 + 1, sy1 - 2, [(-0.9, 0.2), (-0.8, -0.5), (-1, 0.6), (-0.6, 0.9)], seed=5, size=7)
    tuft(cv, sx1 - 2, sy1 - 1, [(0.9, 0.3), (1, -0.2), (0.7, 0.7), (0.4, 1)], seed=6, size=6)
    # between the boards down the sides
    for i, (x, y, d) in enumerate(((0, 60, -1), (176, 44, 1), (0, 118, -1), (176, 132, 1), (0, 178, -1), (176, 204, 1))):
        tuft(cv, x, y, [(d, -0.3), (d, 0.25), (d * 0.8, -0.6)], seed=20 + i, size=6)
    # the bottom corners and a bale in the corner
    tuft(cv, 175, 222, [(0.9, 0.5), (1, 0), (0.6, 0.8)], seed=4, size=6)
    tuft(cv, 6, 222, [(-0.6, 0.8), (-1, 0.3), (0.2, 1)], seed=3, size=5)
    bale(cv, -3, 214, 24, 10)
    return cv.im


def write_assets(out):
    tex = os.path.join(out, "assets/harvestmc/textures/font/gui")
    os.makedirs(tex, exist_ok=True)
    images = {}
    providers = [{"type": "space", "advances": {SPACE: SHIFT}}]
    for level, ch in GLYPHS.items():
        im = paint(level)
        images[level] = im
        im.save(os.path.join(tex, f"coop_l{level}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/coop_l{level}.png", "height": H, "ascent": ASCENT, "chars": [ch]})
    font = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(font, exist_ok=True)
    with open(os.path.join(font, "gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    items = os.path.join(out, "assets/harvestmc/items")
    os.makedirs(items, exist_ok=True)
    with open(os.path.join(items, "gui_blank.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:empty"}}, f, indent=2)
        f.write("\n")
    return images


def previews(images, out):
    """The menu as it would look in game at GUI scale 3, with the slot grid drawn for checking."""
    os.makedirs(out, exist_ok=True)
    for level, im in images.items():
        scale = 3
        bg = Image.new("RGBA", ((W + 24) * scale, (H + 24) * scale), (40, 52, 40, 255))
        big = im.resize((W * scale, H * scale), Image.NEAREST)
        bg.alpha_composite(big, (12 * scale, 12 * scale))
        bg.save(os.path.join(out, f"coop_menu_l{level}.png"))
        grid = bg.copy()
        px = grid.load()
        ox, oy = (12 - X0) * scale, (12 - Y0) * scale
        for r in range(6):
            for c in range(9):
                x, y = ox + (8 + 18 * c) * scale, oy + (18 + 18 * r) * scale
                for i in range(16 * scale):
                    for (a, b) in ((x + i, y), (x + i, y + 16 * scale - 1), (x, y + i), (x + 16 * scale - 1, y + i)):
                        px[a, b] = (255, 0, 255, 255)
        grid.save(os.path.join(out, f"coop_menu_l{level}_grid.png"))


if __name__ == "__main__":
    out = sys.argv[1]
    imgs = write_assets(out)
    if "--previews" in sys.argv:
        previews(imgs, sys.argv[sys.argv.index("--previews") + 1])
    print("ok", {k: v.size for k, v in imgs.items()}, "ascent", ASCENT, "shift", SHIFT)
