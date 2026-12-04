"""Cute farm decorations for the hotbar and the pause menu: hay bales, grass, flowers, vines, a chick, a bunny and a
bee. Used by farm_hud.py (which puts them in the pack); run on its own to get zoomed contact sheets:
python3 farm_decor.py <out dir>.

Everything here is original art painted in code (needs Pillow). Sizes are GUI px (1 texture px = 1 GUI px).

Pieces:
  hotbar(), hotbar_selection(), offhand(right)   re-skinned vanilla sprites (same sizes: 182x22, 24x23, 29x24)
  hotbar_deco()      one 240 x 52 glyph centred on the hotbar, bottom at the screen bottom: grass along the top of
                     the hotbar, a hay bale with a chick on the left, a hay bale, sunflower and bee on the right,
                     vines down both ends. It is drawn over the hotbar sprite but under the selection and the items,
                     and leaves the slots clear.
  pause_left(), pause_right()   128 x 88 scenes for the bottom corners of the pause menu
  meadow()           a 128 x 18 tile of grass and flowers along the bottom edge of the pause menu
  button(kind)       200 x 20 grass-topped plank buttons
"""
import os
import random
import sys

from PIL import Image


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


CLEAR = (0, 0, 0, 0)
OUT = hexc("#2b130c")
PLANK = {"hi": hexc("#e0a052"), "light": hexc("#c27a3a"), "base": hexc("#a2602b"), "grain": hexc("#8a4d22"),
         "dark": hexc("#6e3a18"), "seam": hexc("#45200d")}
RIM = [hexc("#7a3a12"), hexc("#b8651f"), hexc("#e59a36"), hexc("#ffc95a"), hexc("#fff0a8")]
LEAF = [hexc("#1d4a17"), hexc("#2f7a24"), hexc("#46a332"), hexc("#6cc84a"), hexc("#9ae36a")]
HAY = {"top": hexc("#ffe48a"), "front": hexc("#f4c24c"), "light": hexc("#fff3b8"), "shade": hexc("#dba332"),
       "dark": hexc("#b57c1e"), "out": hexc("#6b3f0e")}
TWINE = [hexc("#7c2f17"), hexc("#b4512a"), hexc("#d9774a")]
SLOT = {"fill": (66, 38, 18, 185), "shade": (38, 18, 6, 215), "lit": (120, 76, 38, 190)}


# ---------------------------------------------------------------------------------------------------------------
# helpers
def new(w, h):
    return Image.new("RGBA", (w, h), CLEAR)


def put(im, x, y, c):
    if c is not None and 0 <= x < im.width and 0 <= y < im.height:
        if c[3] >= 255 or im.getpixel((x, y))[3] == 0:
            im.putpixel((x, y), c)
        else:
            r, g, b, a = im.getpixel((x, y))
            t = c[3] / 255
            im.putpixel((x, y), (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t),
                                 max(a, c[3])))


def solid(im, x, y):
    return 0 <= x < im.width and 0 <= y < im.height and im.getpixel((x, y))[3] > 40


def outline(im, color, below=True, pad=1):
    """A 1 px outline round everything painted (grows the image by pad on every side)."""
    out = new(im.width + 2 * pad, im.height + 2 * pad)
    out.alpha_composite(im, (pad, pad))
    src = out.copy()
    for y in range(out.height):
        for x in range(out.width):
            if solid(src, x, y):
                continue
            n = [(0, -1), (-1, 0), (1, 0)] + ([(0, 1)] if below else [])
            if any(solid(src, x + dx, y + dy) for dx, dy in n):
                out.putpixel((x, y), color)
    return out


def shadow(im, alpha=70):
    """A soft 1 px drop shadow down-right."""
    out = im.copy()
    for y in range(im.height):
        for x in range(im.width):
            if im.getpixel((x, y))[3] > 40:
                continue
            if solid(im, x - 1, y - 1) or solid(im, x, y - 1):
                out.putpixel((x, y), (20, 8, 2, alpha))
    return out


def art(rows, colours):
    im = new(max(len(r) for r in rows), len(rows))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colours:
                im.putpixel((x, y), colours[ch])
    return im


def flip(im):
    return im.transpose(Image.FLIP_LEFT_RIGHT)


def place(canvas, im, x, y):
    """Paste im with its top-left at (x, y); parts outside the canvas are cut off."""
    canvas.alpha_composite(im, (0, 0), (0, 0)) if False else None
    tmp = new(canvas.width, canvas.height)
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(im.width, canvas.width - x), min(im.height, canvas.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    tmp.paste(im.crop((sx0, sy0, sx1, sy1)), (x + sx0, y + sy0))
    canvas.alpha_composite(tmp)


def place_bottom(canvas, im, x, ground):
    """Paste im so its bottom row sits on row `ground` - 1 (outlined sprites: the outline sits on it)."""
    place(canvas, im, x, ground - im.height)


def rounded(x, y, w, h, r):
    """True if (x, y) is inside a w x h rectangle with corners cut by r."""
    dx = min(x, w - 1 - x)
    dy = min(y, h - 1 - y)
    return not (dx < r and dy < r and (r - dx) + (r - dy) > r + 1)


# ---------------------------------------------------------------------------------------------------------------
# little sprites
CHICK = art(["..YYYY...",
             ".YYYYYY..",
             "oYeYYYYY.",
             ".YYYYYYYY",
             ".YYYwwYYY",
             ".YYYwwYY.",
             "..YYYYY..",
             "...f.f..."],
            {"Y": hexc("#ffdc4f"), "w": hexc("#f2b52a"), "o": hexc("#ff8f2e"), "e": OUT, "f": hexc("#e8822a")})
CHICK = outline(CHICK, hexc("#8a5210"), below=False)

BEE = art(["....w..w....",
           "...wwwbwww..",
           "...wwwbwww..",
           ".kYYKKYYKYY.",
           "kYYYKKYYKYeY",
           "kYYYKKYYKYYY",
           ".kYYKKYYKYY."],
          {"w": hexc("#f4fcff"), "b": hexc("#bfe6ff"), "K": hexc("#3a2414"), "k": hexc("#3a2414"),
           "Y": hexc("#ffd23f"), "e": OUT})
BEE = outline(BEE, hexc("#3a2414"))

BUNNY = art(["...ww.ww.....",
             "...wp.wp.....",
             "...wp.wp.....",
             "...wp.wp.....",
             "...ww.ww.....",
             "..wwwwwww....",
             ".wwewwwwww...",
             "pwwwwwwwwww..",
             ".wwwwwwwwwww.",
             "..wwwssswwww.",
             "..wwssssswwwt",
             "..wwwssswwwwt",
             "...wwwwwwwww.",
             "...ff...ff..."],
            {"w": hexc("#fff7ec"), "p": hexc("#ffb3c7"), "e": OUT, "s": hexc("#efe0cc"), "t": hexc("#ffffff"),
             "f": hexc("#efe0cc")})
BUNNY = outline(BUNNY, hexc("#7a5a46"))

FLOWER_COLOURS = {"pink": (hexc("#ff8fc0"), hexc("#ffd84a")), "white": (hexc("#ffffff"), hexc("#ffc93a")),
                  "yellow": (hexc("#ffe14f"), hexc("#ff9b2e")), "blue": (hexc("#8fc8ff"), hexc("#fff0a8")),
                  "red": (hexc("#ff5a6a"), hexc("#ffd84a")), "purple": (hexc("#c79bff"), hexc("#fff0a8"))}


def flower(kind, stem):
    """A tiny 3x3 flower on a stem `stem` px tall (with a leaf), outlined."""
    petal, middle = FLOWER_COLOURS[kind]
    h = 3 + stem
    im = new(5, h)
    for (x, y) in ((1, 0), (0, 1), (2, 1), (1, 2)):
        im.putpixel((x + 1, y), petal)
    im.putpixel((2, 1), middle)
    for y in range(3, h):
        im.putpixel((2, y), LEAF[2])
    if stem >= 3:
        im.putpixel((3, h - 2), LEAF[3])
    return outline(im, LEAF[0] if kind != "white" else hexc("#3b5a2e"), below=False)


def tulip(colour, stem):
    petal = {"red": (hexc("#ff4f62"), hexc("#c92a44")), "pink": (hexc("#ff9cc8"), hexc("#e0609a")),
             "yellow": (hexc("#ffe14f"), hexc("#e0a628")), "orange": (hexc("#ffa346"), hexc("#d9641e"))}[colour]
    rows = ["l.l.l", "lllll", "lldll", ".ldl."]
    im = new(5, 4 + stem)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "l":
                im.putpixel((x, y), petal[0])
            elif ch == "d":
                im.putpixel((x, y), petal[1])
    for y in range(4, 4 + stem):
        im.putpixel((2, y), LEAF[2])
    if stem >= 4:
        im.putpixel((1, 4 + stem - 3), LEAF[3])
        im.putpixel((0, 4 + stem - 4), LEAF[3])
    return outline(im, LEAF[0], below=False)


def tuft(seed, w=7, h=5):
    """A little clump of grass blades."""
    rnd = random.Random(seed)
    im = new(w, h)
    for x in range(w):
        top = rnd.randint(0, h - 1) if 0 < x < w - 1 else h - 2
        if x == w // 2:
            top = 0
        for y in range(top, h):
            im.putpixel((x, y), LEAF[3] if y == top else (LEAF[2] if y < h - 1 else LEAF[1]))
    return outline(im, LEAF[0], below=False)


def sunflower(height, seed=0):
    """A sunflower whose stem is `height` px below a 11 x 11 head."""
    w, head = 13, 11
    im = new(w, head + height)
    cx = w // 2
    for y in range(head - 2, head + height):
        im.putpixel((cx, y), LEAF[1] if y % 3 else LEAF[2])
    for j, side in ((height // 3, -1), (2 * height // 3, 1)):
        y = head + j
        for k in range(1, 4):
            put(im, cx + side * k, y - (1 if k == 3 else 0), LEAF[3] if k < 3 else LEAF[2])
            put(im, cx + side * k, y + 1 - (1 if k == 3 else 0), LEAF[2])
    hx, hy = cx - 5, 0
    for y in range(head):
        for x in range(head):
            d = ((x - 5) ** 2 + (y - 5) ** 2) ** 0.5
            if d <= 5.4:
                c = hexc("#ffd23f") if d > 2.6 else (hexc("#7a4a1f") if (x + y) % 2 else hexc("#5a3410"))
                if 2.6 < d <= 3.3:
                    c = hexc("#f5a81c")
                if d > 4.6 and (x + y) % 2:
                    c = hexc("#ffe680")
                im.putpixel((hx + x, hy + y), c)
    im.putpixel((hx + 4, hy + 4), hexc("#a8703a"))
    return outline(im, hexc("#6a3c0c"), below=False)


def hay_bale(w, h, top=5, seed=1):
    """A round-cornered hay bale: light top face, golden front with straw streaks and two twine bands."""
    rnd = random.Random(seed)
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if not rounded(x, y, w, h, 2):
                continue
            if y < top:
                c = HAY["top"]
            elif y == top:
                c = HAY["shade"]
            elif y >= h - 2 or x >= w - 2:
                c = HAY["dark"] if (y == h - 1 or x == w - 1) else HAY["shade"]
            else:
                c = HAY["front"]
            im.putpixel((x, y), c)
    for _ in range(w * h // 5):
        y = rnd.randrange(1, h - 2)
        x = rnd.randrange(1, w - 3)
        n = rnd.randint(2, 4)
        if y < top:
            col = HAY["light"] if rnd.random() < 0.6 else HAY["front"]
        else:
            col = rnd.choice([HAY["light"], HAY["shade"], HAY["shade"], HAY["dark"]]) if y > top + 1 else HAY["shade"]
        for k in range(n):
            if rounded(x + k, y, w, h, 2) and x + k < w - 2 and y != top:
                im.putpixel((x + k, y), col)
    for bx in (w // 3 - 1, 2 * w // 3 - 1):
        for y in range(h):
            if not rounded(bx, y, w, h, 2):
                continue
            im.putpixel((bx, y), TWINE[2] if y < top else TWINE[1])
            im.putpixel((bx + 1, y), TWINE[1] if y < top else TWINE[0])
    # a few straws poking out
    for (x, y) in ((1, top + 3), (w - 1, top + 6), (w // 2 + 3, 0)):
        put(im, x, y, HAY["light"])
    return outline(im, HAY["out"])


def wheat_sheaf(h=34, seed=4):
    """A bundle of wheat tied in the middle with twine: ears fanned out on top, stalks flared at the bottom."""
    rnd = random.Random(seed)
    w = 19
    im = new(w, h)
    cx, tie = w // 2, h * 3 // 5
    stalk = (hexc("#e0b04a"), hexc("#c08a2a"), hexc("#f2d27a"))
    for i in range(-4, 5):
        top = 9 + abs(i) // 2 + rnd.randint(0, 2)
        for y in range(top, h):
            if y < tie:
                x = cx + round(i * (tie - y) / (tie - top + 1) * 1.6)
            else:
                x = cx + round(i * 0.4 + i * (y - tie) / (h - tie) * 0.9)
            put(im, x, y, stalk[(i + y) % 3 if y != h - 1 else 1])
        ex = cx + round(i * 1.6)
        for j in range(5):                  # the ear
            put(im, ex, top - j, hexc("#f2bf3a") if j % 2 else hexc("#ffe27a"))
            put(im, ex - 1, top - j - 1, hexc("#c98a1e") if j % 2 == 0 and j < 4 else None)
    for x in range(cx - 4, cx + 5):        # the twine
        put(im, x, tie, TWINE[1])
        put(im, x, tie + 1, TWINE[0])
    put(im, cx + 5, tie + 1, TWINE[1])
    put(im, cx + 6, tie + 2, TWINE[1])
    return outline(im, hexc("#6b3f0e"))


def fence(w, h, posts):
    """A little wooden fence: posts at the given x (4 px wide, pointed tops) and two rails."""
    im = new(w, h)
    wood = (hexc("#e3a85c"), hexc("#c48441"), hexc("#9c6230"))
    for ry in (6, 16):
        for y in range(ry, ry + 4):
            for x in range(w):
                im.putpixel((x, y), wood[0] if y == ry else (wood[2] if y == ry + 3 else wood[1]))
    for px in posts:
        for y in range(h):
            for x in range(px, px + 5):
                if y < 2 and (x == px or x == px + 4):
                    continue
                if y == 0 and x in (px + 1, px + 3):
                    continue
                c = wood[0] if x == px + 1 else (wood[2] if x == px + 4 else wood[1])
                im.putpixel((x, y), c)
        im.putpixel((px + 2, 8), hexc("#5a3a22"))
        im.putpixel((px + 2, 18), hexc("#5a3a22"))
    return outline(im, OUT)


# ---------------------------------------------------------------------------------------------------------------
# hotbar sprites (same size and slot places as vanilla)
def hotbar():
    w, h = 182, 22
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if not rounded(x, y, w, h, 1):
                continue
            if x in (0, w - 1) or y in (0, h - 1):
                c = OUT
            else:
                lx = (x - 1) % 20
                inside = 2 <= lx <= 17 and 3 <= y <= 18
                if inside:
                    if y == 3 or lx == 2:
                        c = SLOT["shade"]
                    elif y == 18 or lx == 17:
                        c = SLOT["lit"]
                    else:
                        c = SLOT["fill"]
                elif (y == 2 and 2 <= lx <= 17) or (lx == 1 and 3 <= y <= 18):
                    c = PLANK["dark"]
                elif (y == 19 and 2 <= lx <= 17) or (lx == 18 and 3 <= y <= 18):
                    c = PLANK["hi"]
                elif y == 1:
                    c = PLANK["hi"]
                elif y == 20:
                    c = PLANK["dark"]
                elif x == 1:
                    c = PLANK["light"]
                elif x == w - 2:
                    c = PLANK["dark"]
                else:
                    c = PLANK["base"]
            im.putpixel((x, y), c)
    for s in range(8):                    # a nail in each divider
        nx = 21 + 20 * s
        im.putpixel((nx, 10), hexc("#3b2a22"))
        im.putpixel((nx, 9), hexc("#d8c4ae"))
    return im


def hotbar_selection():
    w, h = 24, 23
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if 4 <= x <= 19 and 4 <= y <= 19:
                continue
            if not rounded(x, y, w, h, 2):
                continue
            ring = min(x, y, w - 1 - x, h - 1 - y)
            lit = x + y < (w + h) // 2
            if ring == 0:
                c = OUT
            elif ring == 1:
                c = RIM[4] if lit else RIM[2]
            elif ring == 2:
                c = RIM[3] if lit else RIM[1]
            else:
                c = RIM[0]
            im.putpixel((x, y), c)
    for (x, y) in ((3, 3), (20, 3), (3, 19), (20, 19)):
        im.putpixel((x, y), RIM[0])
    # a tiny flower on the top-left corner
    for (x, y, c) in ((2, 0, hexc("#ffffff")), (1, 1, hexc("#ffffff")), (3, 1, hexc("#ffffff")),
                      (2, 2, hexc("#ffffff")), (2, 1, hexc("#ffcf3a"))):
        im.putpixel((x, y), c)
    return im


def offhand(right=False):
    w, h = 29, 24
    im = new(w, h)
    bx = 7 if right else 0
    for y in range(1, 23):
        for x in range(22):
            if not rounded(x, y - 1, 22, 22, 1):
                continue
            if x in (0, 21) or y in (1, 22):
                c = OUT
            elif 3 <= x <= 18 and 4 <= y <= 19:
                c = SLOT["shade"] if (x == 3 or y == 4) else (SLOT["lit"] if (x == 18 or y == 19) else SLOT["fill"])
            elif y == 2:
                c = PLANK["hi"]
            elif y == 21:
                c = PLANK["dark"]
            elif (y == 3 and 3 <= x <= 18) or (x == 2 and 4 <= y <= 19):
                c = PLANK["dark"]
            elif (y == 20 and 3 <= x <= 18) or (x == 19 and 4 <= y <= 19):
                c = PLANK["hi"]
            else:
                c = PLANK["base"]
            im.putpixel((bx + x, y), c)
    return im


# ---------------------------------------------------------------------------------------------------------------
# hotbar decoration (glyph): canvas px (cx, cy) is screen (centre - 120 + cx, bottom - 52 + cy)
DECO_W, DECO_H = 240, 52
BAR_X0, BAR_X1, BAR_Y0 = 29, 211, 30     # the hotbar inside the canvas


def grass_strip(w, seed, flowers=True):
    """Grass along the top of the hotbar: blades above, a 3 px band, little drips over the top edge."""
    rnd = random.Random(seed)
    im = new(w, 11)
    band = 5                               # band rows 5..7, drips 8..9
    for x in range(w):
        im.putpixel((x, band), LEAF[3])
        im.putpixel((x, band + 1), LEAF[2])
        im.putpixel((x, band + 2), LEAF[1])
        if rnd.random() < 0.35:
            im.putpixel((x, band + 3), LEAF[1])
            if rnd.random() < 0.4:
                im.putpixel((x, band + 4), LEAF[1])
        hgt = rnd.choice([0, 0, 1, 1, 2, 2, 3, 4])
        for k in range(1, hgt + 1):
            im.putpixel((x, band - k), LEAF[3] if k < hgt else LEAF[4])
    out = outline(im, LEAF[0], below=False)
    return out


def hotbar_deco():
    cv = new(DECO_W, DECO_H)
    # vines down both ends of the hotbar
    for vx, side in ((27, -1), (BAR_X1 - 3, 1)):
        vine = new(7, 18)
        for j in range(16):
            x = 3 + (1 if (j // 3) % 2 else 0) * side
            vine.putpixel((x, j), LEAF[1])
            if j % 4 == 2:
                lx = x + (-1 if (j // 4) % 2 else 1) * 1
                for (dx, dy, c) in ((0, 0, LEAF[3]), ((lx - x), 0, LEAF[3]), ((lx - x) * 2, 0, LEAF[2]),
                                    ((lx - x), 1, LEAF[2])):
                    put(vine, x + dx + (lx - x), j + dy, c)
        vine = outline(vine, LEAF[0])
        place(cv, vine, vx - 3, BAR_Y0 + 1)
    # grass over the top edge (its band's dark row lands on the hotbar's outline row)
    strip = grass_strip(BAR_X1 - BAR_X0 + 6, 7)
    place(cv, strip, BAR_X0 - 4, BAR_Y0 - 8)
    # flowers poking out of the grass
    for x, kind, stem in ((44, "pink", 3), (63, "white", 2), (86, "yellow", 4), (112, "blue", 2), (131, "pink", 3),
                          (152, "white", 4), (168, "red", 2), (187, "yellow", 3)):
        f = flower(kind, stem)
        place_bottom(cv, f, x - 2, BAR_Y0 - 1)
    # left: a hay bale with a chick on top
    bale = hay_bale(26, 18, top=5, seed=3)
    place_bottom(cv, bale, 9, BAR_Y0 - 1)
    place_bottom(cv, CHICK, 17, BAR_Y0 - 1 - bale.height + 2)
    place_bottom(cv, tuft(5), 4, BAR_Y0 - 1)
    # right: a sunflower behind a hay bale, a bee buzzing over
    sf = sunflower(9)
    place_bottom(cv, sf, 210, BAR_Y0 - 1)
    bale2 = hay_bale(24, 16, top=4, seed=8)
    place_bottom(cv, bale2, 185, BAR_Y0 - 1)
    place_bottom(cv, tuft(9, 6, 4), 220, BAR_Y0 - 1)
    place(cv, BEE, 168, 5)
    for (x, y) in ((163, 13), (159, 15), (155, 14)):
        put(cv, x, y, (255, 255, 255, 190))
    cv = shadow(cv, 60)
    # keep the slots clear
    for y in range(BAR_Y0 + 3, DECO_H):
        for x in range(BAR_X0 + 3, BAR_X1 - 3):
            cv.putpixel((x, y), CLEAR)
    return cv


# ---------------------------------------------------------------------------------------------------------------
# pause menu
SCENE_W, SCENE_H = 128, 88
GROUND = 79                                # objects stand on this row (the meadow covers the rest)


def meadow(seed=11):
    """A seamless 128 x 18 tile of grass and flowers for the bottom edge of the pause menu."""
    import math
    w, h = 128, 18
    wide = new(3 * w, h)
    for X in range(3 * w):
        x = X % w
        rnd = random.Random(seed * 1000 + x)
        base = 8 + round(1.2 * math.sin(x / w * 2 * math.pi * 2))
        blade = rnd.choice([0, 0, 1, 1, 2, 3, 3, 4, 5])
        for y in range(base - blade, h):
            if y < base:
                c = LEAF[4] if y == base - blade else LEAF[3]
            elif y < base + 2:
                c = LEAF[3]
            elif y < base + 5:
                c = LEAF[2]
            else:
                c = LEAF[1] if (x * 7 + y * 5) % 13 else LEAF[2]
            wide.putpixel((X, y), c)
    wide = outline(wide, LEAF[0], below=False, pad=0)
    kinds = ["pink", "white", "yellow", "blue", "purple", "white"]
    for i, x in enumerate((9, 30, 51, 70, 94, 115)):
        f = flower(kinds[i], 3 + (i % 3))
        for k in range(3):
            place(wide, f, k * w + x - 2, 11 - f.height)
    return wide.crop((w, 0, 2 * w, h))


def pause_left():
    cv = new(SCENE_W, SCENE_H)
    a = hay_bale(34, 22, top=6, seed=21)
    b = hay_bale(34, 22, top=6, seed=22)
    c = hay_bale(34, 22, top=6, seed=23)
    place_bottom(cv, wheat_sheaf(36), 72, GROUND)
    place_bottom(cv, a, 4, GROUND)
    place_bottom(cv, b, 36, GROUND)
    place_bottom(cv, c, 20, GROUND - a.height + 2)
    place_bottom(cv, CHICK, 31, GROUND - a.height - c.height + 4)
    place_bottom(cv, flip(CHICK), 92, GROUND)
    for x, colour, stem in ((2, "red", 6), (12, "pink", 4), (66, "yellow", 7), (104, "red", 5), (116, "pink", 8)):
        place_bottom(cv, tulip(colour, stem), x, GROUND)
    for x, kind, stem in ((26, "white", 3), (48, "white", 2), (88, "blue", 3), (110, "white", 4)):
        place_bottom(cv, flower(kind, stem), x, GROUND)
    for x, s in ((0, 1), (60, 2), (100, 3)):
        place_bottom(cv, tuft(s), x, GROUND)
    return shadow(cv, 60)


def pause_right():
    cv = new(SCENE_W, SCENE_H)
    place_bottom(cv, sunflower(36), 36, GROUND - 2)
    place_bottom(cv, sunflower(26), 62, GROUND - 2)
    fe = fence(SCENE_W + 4, 28, (4, 36, 68, 100))
    place_bottom(cv, fe, 14, GROUND)
    place_bottom(cv, hay_bale(32, 20, top=6, seed=31), 76, GROUND)
    place_bottom(cv, BUNNY, 56, GROUND)
    place(cv, BEE, 88, 14)
    for (x, y) in ((84, 22), (80, 24), (76, 23), (73, 20)):
        put(cv, x, y, (255, 255, 255, 190))
    for x, colour, stem in ((6, "orange", 5), (44, "pink", 4), (112, "yellow", 6)):
        place_bottom(cv, tulip(colour, stem), x, GROUND)
    for x, kind, stem in ((20, "white", 3), (30, "purple", 2), (120, "white", 3)):
        place_bottom(cv, flower(kind, stem), x, GROUND)
    for x, s in ((0, 4), (48, 5), (108, 6)):
        place_bottom(cv, tuft(s), x, GROUND)
    return shadow(cv, 60)


def button(kind):
    """200 x 20 plank button with a grass top (grass-block drips over the edge). Nine-slice, border 3."""
    w, h = 200, 20
    if kind == "disabled":
        wood = {"hi": hexc("#9b8b7c"), "light": hexc("#867666"), "base": hexc("#756657"), "grain": hexc("#685a4d"),
                "dark": hexc("#55493f")}
        grass = (hexc("#3e4a3a"), hexc("#6e7d68"), hexc("#5a6a55"), hexc("#4a5a46"))
        edge = hexc("#2e2620")
    elif kind == "highlighted":
        wood = {"hi": hexc("#f6c06a"), "light": hexc("#dc9448"), "base": hexc("#bd7536"), "grain": hexc("#a4622b"),
                "dark": hexc("#83491d")}
        grass = (LEAF[0], LEAF[4], LEAF[3], LEAF[2])
        edge = OUT
    else:
        wood = PLANK
        grass = (LEAF[0], LEAF[3], LEAF[2], LEAF[1])
        edge = OUT
    rnd = random.Random(5)
    drips = [rnd.random() < 0.3 for _ in range(w)]
    deep = [d and rnd.random() < 0.35 for d in drips]
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if min(x, w - 1 - x) + min(y, h - 1 - y) == 0:
                continue
            if x in (0, w - 1) or y == h - 1:
                c = edge
            elif y == 0:
                c = grass[0]
            elif y == 1:
                c = grass[1]
            elif y == 2:
                c = grass[2]
            elif y == 3 and (drips[x] or x in (1, w - 2)):
                c = grass[3]
            elif y == 4 and deep[x] and 2 < x < w - 3:
                c = grass[3]
            elif kind == "highlighted" and (x in (1, w - 2) or y == h - 2):
                c = RIM[3] if x == 1 else RIM[2]
            elif y == h - 2:
                c = wood["dark"]
            elif x == 1:
                c = wood["light"]
            elif x == w - 2:
                c = wood["dark"]
            elif y in (8, 15):
                c = wood["grain"]
            elif y == 3 or y == 4:
                c = wood["hi"] if y == 3 else wood["light"]
            else:
                c = wood["base"]
            im.putpixel((x, y), c)
    return im


def sheet(out):
    os.makedirs(out, exist_ok=True)
    parts = [("hotbar", hotbar()), ("selection", hotbar_selection()), ("offhand_l", offhand()),
             ("offhand_r", offhand(True)), ("deco", hotbar_deco()), ("left", pause_left()), ("right", pause_right()),
             ("meadow", meadow()), ("button", button("normal")), ("button_hi", button("highlighted"))]
    for name, im in parts:
        bg = Image.new("RGBA", im.size, (120, 170, 220, 255))
        bg.alpha_composite(im)
        bg.resize((im.width * 6, im.height * 6), Image.NEAREST).save(os.path.join(out, f"part_{name}.png"))


if __name__ == "__main__":
    sheet(sys.argv[1])
    print("ok")
