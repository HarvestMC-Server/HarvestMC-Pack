"""The farm hotbar: chunky wooden slot boxes under a grassy water channel, a mossy planter of tulips in the middle,
cherry trees and bees at the ends, a vine selection ring, a vine-covered offhand box and a little chest. Original art
painted in code (needs Pillow); sizes are GUI px. Run on its own for zoomed previews of every part:
python3 farm_hotbar.py <out dir> <ascii.png>.

Re-skinned vanilla sprites (same sizes and slot places as vanilla):
  slots()            hud/hotbar.png, 182 x 22
  selection()        hud/hotbar_selection.png, 24 x 23
  offhand(right)     hud/hotbar_offhand_left/right.png, 29 x 24
The decoration, one glyph pinned to the bottom of the screen and centred on the hotbar (deco(), DECO_W x DECO_H):
drawn over the hotbar sprite but under the selection and the items, and it leaves every slot clear.
  water_beam(w)      grass on top of a wooden rail with a strip of water, along the top of the hotbar
  post(h)            the two tall end posts
  planter()          the raised planter in the middle, moss dripping over its edges, tulips on top
  cherry_tree()      the little pink trees at both ends
  bee()              the bees
  berry_block(), wagon()   things on the rail
  vine_box()         the offhand box with vines (always shown; the offhand item sits in it)
  chest()            a little chest on the right, with the inventory key
  key_tag(letter)    the F / E key tags
"""
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from farm_decor import CLEAR, art, flip, hexc, new, outline, place, place_bottom, put, rounded, shadow  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# palette
OUT = hexc("#5a2a29")
FRAME = {"lit": hexc("#93553f"), "base": hexc("#7b4334"), "dark": hexc("#62332b")}
BOX = {"top": hexc("#b26c52"), "fill": hexc("#a35c45"), "side": hexc("#8f4d3a"), "panel": hexc("#934a3a"),
       "pshade": hexc("#83402f"), "lip": hexc("#bd7c5e")}
RAIL = {"light": hexc("#d2966b"), "base": hexc("#b97b56"), "under": hexc("#7b4334")}
WATER = {"edge": hexc("#2b5f90"), "mid": hexc("#3d8ab4"), "cyan": hexc("#52b3c7"), "foam": hexc("#93dbe5")}
MOSS = {"out": hexc("#275d30"), "dark": hexc("#3f8d2d"), "base": hexc("#5db53b"), "light": hexc("#7bcc3e"),
        "lime": hexc("#b5df48"), "pale": hexc("#e4f37c")}
PINK = {"out": hexc("#b9567f"), "shade": hexc("#d97399"), "mid": hexc("#ec95b2"), "light": hexc("#f5b3c7"),
        "hi": hexc("#fbd3df")}
TRUNK = {"dark": hexc("#4a2416"), "base": hexc("#6a3822"), "lit": hexc("#8a4e30")}
TAG = {"out": hexc("#1e1e26"), "fill": hexc("#3b3b47"), "lit": hexc("#5c5c6c"), "text": hexc("#ffffff"),
       "dim": hexc("#b8b8c4")}
GOLD = {"dark": hexc("#8a5a0a"), "base": hexc("#f2a81c"), "light": hexc("#ffd23f")}

# the decoration canvas: canvas (x, y) is screen (centre - DECO_W/2 + x, bottom - DECO_H + y)
DECO_W, DECO_H = 256, 56
CX = DECO_W // 2
BAR_X0, BAR_Y0 = CX - 91, DECO_H - 22          # the hotbar sprite inside the canvas
OFF_X = CX - 120                               # left offhand box (vanilla's offhand sprite x)
CHEST_X = CX + 98                              # right box (where vanilla puts the left-handed offhand box)
POST_L, POST_R = CX - 96, CX + 89              # 7 px end posts, over the hotbar's outer columns
BEAM_H = 17
BEAM_Y = BAR_Y0 - BEAM_H                       # top row of the rail picture (grass blades start here)
GRASS_Y = BEAM_Y + 5                           # things stand on this row
PLANTER_X0, PLANTER_X1 = CX - 26, CX + 26


# ---------------------------------------------------------------------------------------------------------------
# boxes
def box(w, h, panel=True):
    """A chunky wooden box: dark outline, a lit top edge, a darker recessed panel with a light lip along its
    bottom."""
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if not rounded(x, y, w, h, 1):
                continue
            ring = min(x, y, w - 1 - x, h - 1 - y)
            if ring == 0:
                c = OUT
            elif y == 1:
                c = BOX["top"]
            elif x == w - 2:
                c = BOX["side"]
            else:
                c = BOX["fill"]
            p = 3
            if panel and p <= x <= w - 1 - p and p <= y <= h - 1 - p:
                if y == h - 1 - p:
                    c = BOX["lip"]
                elif x == p or y == p:
                    c = BOX["pshade"]
                else:
                    c = BOX["panel"]
            im.putpixel((x, y), c)
    return im


def slots():
    """hud/hotbar.png: nine wooden boxes in a wooden frame (each box's 16 x 16 middle is where the item sits)."""
    w, h = 182, 22
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if x in (0, w - 1) or y in (0, h - 1):
                c = OUT
            elif y == 1:
                c = FRAME["lit"]
            elif y == h - 2:
                c = FRAME["dark"]
            else:
                c = FRAME["lit"] if x % 20 == 0 and 0 < x < w - 1 else FRAME["base"]
            im.putpixel((x, y), c)
    b = box(18, 18)
    for i in range(9):
        im.alpha_composite(b, (2 + 20 * i, 2))
    return im


def leaf(im, x, y, big=False):
    """A square lime leaf (2 x 2, or 3 x 3) with a pale corner."""
    n = 3 if big else 2
    for dy in range(n):
        for dx in range(n):
            put(im, x + dx, y + dy, MOSS["lime"])
    put(im, x, y, MOSS["pale"])


def selection():
    """hud/hotbar_selection.png: a ring of leafy vine (broken in two places) with three little flowers."""
    w, h = 24, 23
    im = new(w, h)
    gaps = {(x, y) for x in range(19, 24) for y in range(10, 12)} | {(x, y) for x in range(13, 15) for y in range(19, 23)}
    for y in range(h):
        for x in range(w):
            if 4 <= x <= 19 and 4 <= y <= 19:
                continue
            if not rounded(x, y, w, h, 2) or (x, y) in gaps:
                continue
            d = min(x, y, w - 1 - x, h - 1 - y)
            if d == 0 or (d == 3 and (x == 3 or y == 3 or x == 20)):
                c = MOSS["out"]
            elif d == 1:
                c = MOSS["light"]
            else:
                c = MOSS["base"]
            im.putpixel((x, y), c)
    # outline the cut ends of the vine
    for (x, y) in ((21, 9), (22, 9), (21, 12), (22, 12), (12, 20), (12, 21), (15, 20), (15, 21)):
        put(im, x, y, MOSS["out"])
    for (x, y, big) in ((1, 1, True), (1, 7, False), (6, 1, False), (21, 14, False), (19, 19, True),
                        (8, 20, False), (17, 1, False)):
        leaf(im, x, y, big)
    for (fx, fy, petal) in ((11, 1, hexc("#f2394c")), (21, 4, hexc("#6cc4f0")), (1, 13, hexc("#ffa23e"))):
        for (dx, dy) in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            put(im, fx + dx, fy + dy, petal)
        put(im, fx, fy, hexc("#fff0a0"))
    return im


def offhand(right=False):
    """hud/hotbar_offhand_left/right.png: the plain box (the decoration draws its vines; same place, same box)."""
    im = new(29, 24)
    im.alpha_composite(box(22, 22), (7 if right else 0, 1))
    return im


# ---------------------------------------------------------------------------------------------------------------
# decoration parts
def water_beam(w, seed=3):
    """Rows 0..4 grass blades and sprouts, 5..7 the grass band, 8 the rail under it, 9 navy edge, 10..12 water,
    13 navy edge, 14..15 the tan rail (the hotbar's top outline goes right below)."""
    rnd = random.Random(seed)
    h = BEAM_H - 1
    im = new(w, h)
    seg = []
    while len(seg) < w:                       # water: long runs of cyan and blue, now and then a bright glint
        seg += [rnd.choice(["cyan", "cyan", "mid"])] * rnd.randint(4, 14)
    for x in range(w):
        im.putpixel((x, 9), WATER["edge"])
        im.putpixel((x, 10), WATER["foam"] if seg[x] == "cyan" and x % 23 in (3, 4, 5) else WATER[seg[x]])
        im.putpixel((x, 11), WATER[seg[x]])
        im.putpixel((x, 12), WATER["mid"] if seg[x] == "cyan" else WATER["edge"])
        im.putpixel((x, 13), WATER["edge"])
        im.putpixel((x, 8), RAIL["under"])
        im.putpixel((x, 14), RAIL["light"])
        im.putpixel((x, 15), RAIL["base"])
        im.putpixel((x, 5), MOSS["light"])
        im.putpixel((x, 6), MOSS["base"])
        im.putpixel((x, 7), MOSS["dark"])
        if rnd.random() < 0.3:
            im.putpixel((x, 8), MOSS["dark"])
        if rnd.random() < 0.18:
            im.putpixel((x, 4), MOSS["light"])
    # little curly sprouts
    x = rnd.randint(3, 9)
    while x < w - 3:
        for (dx, dy) in ((0, 4), (0, 3), (0, 2), (1, 1)):
            put(im, x + dx, dy, MOSS["light"])
        put(im, x + 1, 1, MOSS["lime"])
        x += rnd.randint(12, 22)
    for x in range(2, w - 2, 11):
        put(im, x + rnd.randint(0, 5), 5, MOSS["lime"])
    return outline(im, MOSS["out"], below=False, pad=0)


def post(h):
    """A tall end post: 7 px, a light cap, darker vertical grain."""
    w = 7
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if x in (0, w - 1) or y in (0, h - 1):
                c = OUT
            elif y == 1:
                c = RAIL["light"]
            elif x == 1:
                c = FRAME["lit"]
            elif x == w - 2:
                c = FRAME["dark"]
            elif (x == 3 and y % 7 in (3, 4, 5)) or (x == 4 and y % 11 in (8, 9)):
                c = FRAME["dark"]
            else:
                c = FRAME["base"]
            im.putpixel((x, y), c)
    im.putpixel((0, 0), CLEAR)
    im.putpixel((w - 1, 0), CLEAR)
    return im


def moss_top(w, seed=5):
    """A thick mossy cushion: lumpy top, square lime leaves, drips (long ones at both ends)."""
    rnd = random.Random(seed)
    h = 18
    im = new(w, h)
    for x in range(w):
        top = 2 if x in (0, w - 1) else rnd.choice([0, 1, 1, 2, 2])
        for y in range(top, 6):
            im.putpixel((x, y), MOSS["light"] if y <= top + 1 else (MOSS["base"] if y < 5 else MOSS["dark"]))
        if x < 3:
            n = 8 + (x == 1)
        elif x >= w - 3:
            n = 10 + (x == w - 2)
        else:
            n = rnd.choice([0, 0, 0, 1, 1, 2, 3])
        for k in range(n):
            im.putpixel((x, 6 + k), MOSS["base"] if k < n - 1 else MOSS["light"])
    x = 1
    while x < w - 3:
        leaf(im, x, rnd.choice([1, 2, 3]), rnd.random() < 0.55)
        x += rnd.randint(3, 6)
    return outline(im, MOSS["out"], pad=1)


def tulip(colour, stem):
    """A tulip: a V-shaped head (two side petals and a middle one), a stem with a leaf."""
    petal = {"red": (hexc("#f2394c"), hexc("#b21e36")), "orange": (hexc("#ffa23e"), hexc("#d0621a")),
             "blue": (hexc("#5aa8f0"), hexc("#2f68c0")), "pink": (hexc("#ff9cc8"), hexc("#e0609a")),
             "yellow": (hexc("#ffe14f"), hexc("#e0a628"))}[colour]
    rows = ["l.l.l", "lldll", "lldll", ".ldl."]
    im = new(5, 4 + stem)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), petal[0] if ch == "l" else petal[1])
    im.putpixel((2, 1), hexc("#ffe680") if colour != "blue" else hexc("#b8e6ff"))
    for y in range(4, 4 + stem):
        im.putpixel((2, y), MOSS["base"])
    if stem >= 4:
        im.putpixel((3, 4 + stem - 3), MOSS["light"])
        im.putpixel((4, 4 + stem - 4), MOSS["light"])
    return outline(im, MOSS["out"], below=False)


def planter():
    """The raised planter in the middle: a wooden box (panel, tan lip, dark foot), moss over it, three tulips."""
    w = PLANTER_X1 - PLANTER_X0 + 1
    h = 18
    body = new(w, h)
    for y in range(h):
        for x in range(w):
            if x in (0, w - 1) or y == h - 1:
                c = OUT
            elif y >= h - 4:
                c = FRAME["dark"]
            elif y in (h - 6, h - 5):
                c = RAIL["light"] if y == h - 6 else RAIL["base"]
            elif x == 1:
                c = BOX["top"]
            elif x == w - 2:
                c = BOX["side"]
            else:
                c = BOX["panel"] if 2 < x < w - 3 else BOX["fill"]
            body.putpixel((x, y), c)
    cv = new(w + 2, h + 12)
    place(cv, body, 1, 12)
    place(cv, moss_top(w, seed=9), 0, 7)
    for x, colour, stem in ((9, "red", 6), (24, "orange", 7), (37, "blue", 4)):
        place_bottom(cv, tulip(colour, stem), x, 10)
    return cv


def cherry_tree(seed=2):
    """A little cherry tree: a puffy crown of pink clumps (light on top, darker underneath), a short forked trunk
    and a couple of falling petals."""
    rnd = random.Random(seed)
    w, h = 30, 18
    im = new(w, h)
    for y in range(9, h):
        for x, c in ((14, TRUNK["lit"]), (15, TRUNK["base"]), (16, TRUNK["dark"])):
            im.putpixel((x, y), c)
    for (x, y, c) in ((13, 10, "base"), (12, 9, "dark"), (11, 9, "base"), (17, 10, "dark"), (18, 9, "base"),
                      (19, 9, "dark"), (13, h - 1, "base"), (17, h - 1, "dark")):
        im.putpixel((x, y), TRUNK[c])
    clumps = [(15, 4, 4.6), (9, 5, 4.4), (21, 5, 4.4), (4, 8, 3.4), (26, 8, 3.4), (10, 8, 3.6), (20, 8, 3.6),
              (15, 7, 3.8)]
    for (cx, cy, r) in clumps:
        r += rnd.uniform(-0.3, 0.3)
        for y in range(h):
            for x in range(w):
                dx, dy = x - cx, (y - cy) * 1.2
                d = (dx * dx + dy * dy) ** 0.5
                if d > r:
                    continue
                light = -(dx / r) * 0.3 - (dy / r)
                if d > r - 1.0 and dy > -r * 0.2:
                    c = PINK["shade"]
                elif light > 0.5:
                    c = PINK["hi"]
                elif light > 0.0:
                    c = PINK["light"]
                elif light > -0.55:
                    c = PINK["mid"]
                else:
                    c = PINK["shade"]
                im.putpixel((x, y), c)
    for _ in range(10):
        x, y = rnd.randrange(3, w - 3), rnd.randrange(2, 10)
        if im.getpixel((x, y)) in (PINK["mid"], PINK["light"]):
            im.putpixel((x, y), PINK["hi"] if rnd.random() < 0.5 else PINK["shade"])
    im = outline(im, PINK["out"], pad=1)
    for (x, y, c) in ((3, 14, "light"), (27, 13, "mid"), (6, 17, "light"), (24, 17, "light")):
        put(im, x, y, PINK[c])
    return im


def bee():
    """A chunky square bee facing right: striped back, yellow face with a big eye, two white wings."""
    body = art(["ssbbssbYYYYY",
                "ssbbssbYYeKY",
                "ssbbssbYYKKY",
                "ssbbssbYYYYY",
                "ssbbssbYYYYY"],
               {"s": hexc("#f5a12a"), "b": hexc("#7a3c14"), "Y": hexc("#ffd23a"), "K": hexc("#141018"),
                "e": hexc("#5ab4ff")})
    body = outline(body, hexc("#b4561a"))
    wings = art([".WWWW.WWWW.",
                 "WbbbWWWbbbW",
                 "WbbbW.WbbbW",
                 ".WWW...WWW."],
                {"W": hexc("#ffffff"), "b": hexc("#cfe0ee")})
    wings = outline(wings, hexc("#9aa6b4"), below=False, pad=1)
    im = new(16, 14)
    place(im, wings, 0, 0)
    place(im, body, 1, 6)
    put(im, 0, 9, hexc("#141018"))             # stinger
    return im


def berry_block():
    """A square berry bush: red-pink berries packed with leaves, darker on its right side."""
    rnd = random.Random(7)
    w, h = 12, 11
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if not rounded(x, y, w, h, 1):
                continue
            c = hexc("#d93a52") if x < w - 4 else hexc("#9e2240")
            if (x + 2 * y) % 5 == 0:
                c = hexc("#f2667a") if x < w - 4 else hexc("#c02e4a")
            im.putpixel((x, y), c)
    for (x, y, n) in ((1, 1, 3), (6, 0, 2), (3, 6, 2), (8, 5, 3), (0, 8, 2), (7, 9, 2)):
        for dy in range(2):
            for dx in range(n):
                put(im, x + dx, y + dy, MOSS["light"] if dy == 0 else MOSS["base"])
        if rnd.random() < 0.6:
            put(im, x, y, MOSS["lime"])
    return outline(im, hexc("#4a1222"), below=False)


def wagon():
    """A little red wagon carrying a leafy bush with an orange tulip."""
    cv = new(26, 18)
    bush = new(14, 7)
    for y in range(7):
        for x in range(14):
            if ((x - 6.5) / 7.0) ** 2 + ((y - 5.5) / 5.0) ** 2 <= 1.0:
                bush.putpixel((x, y), MOSS["lime"] if y < 2 else (MOSS["light"] if (x + y) % 4 else MOSS["base"]))
    leaf(bush, 3, 2)
    leaf(bush, 9, 1)
    bush = outline(bush, MOSS["out"], below=False)
    cart = new(22, 7)
    for y in range(7):
        for x in range(22):
            if y == 0 or x in (0, 21) or y == 6:
                c = hexc("#3e1018")
            elif y == 1:
                c = hexc("#e2485a")
            else:
                c = hexc("#b02a3e") if x < 17 else hexc("#7e1a2e")
            if y in (3,) and 0 < x < 21:
                c = hexc("#8e2034")
            cart.putpixel((x, y), c)
    place(cv, bush, 4, 1)
    place(cv, cart, 2, 8)
    for wx in (5, 16):                        # wheels
        for (dx, dy, c) in ((0, 0, "#2a2630"), (1, 0, "#2a2630"), (2, 0, "#2a2630"), (0, 1, "#2a2630"),
                            (1, 1, "#9a96a6"), (2, 1, "#2a2630"), (0, 2, "#2a2630"), (1, 2, "#2a2630"),
                            (2, 2, "#2a2630")):
            put(cv, wx + dx, 15 + dy, hexc(c))
    place_bottom(cv, tulip("orange", 5), 15, 9)
    # a little hay block hitched in front
    for y in range(4):
        for x in range(5):
            put(cv, x, 11 + y, hexc("#f2c04a") if y > 0 else hexc("#ffe48a"))
    for (x, y) in ((1, 12), (3, 13)):
        put(cv, x, y, hexc("#d49a2a"))
    return cv


LETTERS = {"F": ["###", "#..", "##.", "#..", "#.."], "E": ["###", "#..", "##.", "#..", "###"]}


def key_tag(letter):
    """A little key-cap tag with a letter (the default key for that slot)."""
    w, h = 7, 9
    im = new(w, h)
    for y in range(h):
        for x in range(w):
            if not rounded(x, y, w, h, 1):
                continue
            ring = min(x, y, w - 1 - x, h - 1 - y)
            im.putpixel((x, y), TAG["out"] if ring == 0 else (TAG["lit"] if y == 1 else TAG["fill"]))
    for y, row in enumerate(LETTERS[letter]):
        for x, ch in enumerate(row):
            if ch == "#":
                im.putpixel((2 + x, 2 + y), TAG["text"] if x > 0 or y in (0, 4) else TAG["dim"])
    return im


def vine_box():
    """The offhand box: a vine over its top and down its right side, with square lime leaves."""
    cv = new(27, 27)
    place(cv, box(22, 22), 2, 4)
    vine = new(27, 27)
    path = [(x, 4 + (1 if (x // 4) % 2 else 0)) for x in range(2, 24)]
    path += [(23 + (1 if (y // 4) % 2 else 0), y) for y in range(5, 19)]
    for (x, y) in path:
        put(vine, x, y, MOSS["light"])
        put(vine, x, y + 1, MOSS["base"]) if y <= 5 else put(vine, x + 1, y, MOSS["base"])
    vine = outline(vine, MOSS["out"], pad=0)
    cv.alpha_composite(vine)
    for (x, y, big) in ((0, 2, True), (3, 5, True), (9, 3, False), (14, 4, False), (18, 2, True), (21, 7, True),
                        (23, 12, False), (22, 16, True)):
        leaf(cv, x, y, big)
    return cv


def chest():
    """A little chest of drawers with grass growing on top."""
    w, h = 22, 22
    im = new(w, h)
    im.alpha_composite(box(w, 19, panel=False), (0, 3))
    for x in range(w):                        # the grass on top
        put(im, x, 0, MOSS["out"])
        put(im, x, 1, MOSS["lime"] if x >= w - 4 else MOSS["light"])
        put(im, x, 2, MOSS["base"])
        put(im, x, 3, MOSS["dark"] if x % 6 not in (2, 3) else MOSS["base"])
        if x % 6 in (2, 3):
            put(im, x, 4, MOSS["dark"])
    for x in (0, w - 1):
        put(im, x, 0, CLEAR)
        for y in (1, 2, 3):
            put(im, x, y, MOSS["out"])
    for top in (6, 13):                       # two drawers, each with a gold handle
        for x in range(2, w - 2):
            put(im, x, top, BOX["pshade"])
            put(im, x, top + 6, BOX["lip"])
            for y in range(top + 1, top + 6):
                put(im, x, y, BOX["panel"])
        for (dx, dy, c) in ((0, 2, "light"), (0, 3, "base"), (1, 2, "dark"), (1, 3, "dark")):
            put(im, w // 2 - 1 + dx, top + dy, GOLD[c])
    return im


# ---------------------------------------------------------------------------------------------------------------
def deco(with_chest=True, with_tags=True):
    """The whole decoration glyph (DECO_W x DECO_H)."""
    cv = new(DECO_W, DECO_H)
    beam = water_beam(POST_R - POST_L - 6)
    place(cv, beam, POST_L + 7, BAR_Y0 - beam.height)
    # moss hanging over the top of two boxes (strands of different lengths)
    for x0 in (BAR_X0 + 104, BAR_X0 + 171):
        for i, n in enumerate((3, 5, 2)):
            for y in range(BAR_Y0 - 1, BAR_Y0 - 1 + n):
                put(cv, x0 + i, y, MOSS["base"] if y < BAR_Y0 - 2 + n else MOSS["lime"])
    for x in (POST_L, POST_R):
        place(cv, post(DECO_H - GRASS_Y + 2), x, GRASS_Y - 2)
    tree = cherry_tree(2)
    place_bottom(cv, tree, POST_L - 9, GRASS_Y + 1)
    place_bottom(cv, flip(cherry_tree(5)), POST_R - tree.width + 17, GRASS_Y + 1)
    place_bottom(cv, tulip("red", 6), CX - 67, GRASS_Y)
    place_bottom(cv, berry_block(), CX - 60, GRASS_Y)
    place_bottom(cv, tulip("blue", 4), CX - 46, GRASS_Y)
    place_bottom(cv, wagon(), CX + 32, GRASS_Y + 1)
    p = planter()
    place(cv, p, PLANTER_X0 - 1, BAR_Y0 - p.height)
    place(cv, vine_box(), OFF_X - 2, BAR_Y0 - 4)
    if with_chest:
        place(cv, chest(), CHEST_X, BAR_Y0)
    place(cv, bee(), 4, 4)
    place(cv, flip(bee()), DECO_W - 20, 10)
    cv = shadow(cv, 60)
    if with_tags:
        place(cv, key_tag("F"), OFF_X - 4, BAR_Y0 - 5)
        place(cv, key_tag("E"), CHEST_X + 18, BAR_Y0 + 5)
    # keep the slots clear (only the tops of a couple of moss strands reach into them)
    for i in range(9):
        for y in range(BAR_Y0 + 4, BAR_Y0 + 19):
            for x in range(BAR_X0 + 3 + 20 * i, BAR_X0 + 19 + 20 * i):
                cv.putpixel((x, y), CLEAR)
    return cv


# ---------------------------------------------------------------------------------------------------------------
# previews
def _items():
    """Placeholder items (simple shapes, not the game's textures)."""
    def blank():
        return new(16, 16)
    hoe = blank()
    for i in range(11):
        put(hoe, 3 + i, 14 - i, hexc("#8a5a2b"))
    for x in range(9, 15):
        put(hoe, x, 2, hexc("#c8d0d8"))
        put(hoe, x, 3, hexc("#8f99a3"))
    carrot = blank()
    for i in range(9):
        for k in range(max(1, 3 - i // 3)):
            put(carrot, 4 + i + k, 12 - i + k, hexc("#ff8a1e") if k else hexc("#e46a12"))
    for (x, y) in ((13, 2), (12, 3), (14, 3), (13, 4), (15, 2)):
        put(carrot, x, y, hexc("#4fae3a"))
    seeds = blank()
    for (x, y) in ((5, 9), (8, 7), (10, 10), (7, 11), (11, 6)):
        put(seeds, x, y, hexc("#4f9e2a"))
        put(seeds, x + 1, y, hexc("#7cc84a"))
    apple = blank()
    for y in range(4, 15):
        for x in range(2, 14):
            if (x - 7.5) ** 2 + (y - 9.5) ** 2 < 30:
                put(apple, x, y, hexc("#e8343c") if x > 5 else hexc("#ff6a6a"))
    put(apple, 8, 3, hexc("#6b3f0e"))
    put(apple, 9, 2, hexc("#4fae3a"))
    wheat = blank()
    for k in (-3, 0, 3):
        for y in range(3, 15):
            put(wheat, 8 + k, y, hexc("#e8c05a") if y > 7 else hexc("#f2bf3a"))
    return {k: outline(v, (40, 20, 10, 255), pad=0) for k, v in
            {"hoe": hoe, "carrot": carrot, "seeds": seeds, "apple": apple, "wheat": wheat}.items()}


def scene(gw, gh, selected=1, offhand_item=False, backdrop=None, items=True):
    """The bottom of the game screen with the new hotbar, at 1 px per GUI px."""
    bg = backdrop.copy() if backdrop else Image.new("RGBA", (gw, gh), (110, 160, 80, 255))
    c, H = gw // 2, gh
    hx = c - 91
    bg.alpha_composite(slots(), (hx, H - 22))
    bg.alpha_composite(deco(), (c - DECO_W // 2, H - DECO_H))
    bg.alpha_composite(selection(), (hx - 1 + 20 * selected, H - 23))
    if items:
        its = _items()
        for i, kind in enumerate(["hoe", "seeds", "carrot", "wheat", None, "apple", None, None, None]):
            if kind:
                bg.alpha_composite(its[kind], (hx + 3 + 20 * i, H - 19))
        if offhand_item:
            bg.alpha_composite(its["wheat"], (c - 117, H - 19))
    return bg


def field(gw, gh, seed=4, colour=None):
    if colour:
        return Image.new("RGBA", (gw, gh), colour)
    rnd = random.Random(seed)
    bg = Image.new("RGBA", (gw, gh))
    px = bg.load()
    for y in range(gh):
        for x in range(gw):
            if y < gh * 0.5:
                t = y / (gh * 0.5)
                px[x, y] = (int(120 + 60 * t), int(180 + 40 * t), 255, 255)
            else:
                n = rnd.randint(-8, 8)
                px[x, y] = (88 + n, 150 + n, 60 + n, 255) if (x // 6 + y // 3) % 5 else (110 + n, 78 + n, 46, 255)
    return bg


def sheet(out, ascii_png=None):
    os.makedirs(out, exist_ok=True)
    font = Image.open(ascii_png).convert("RGBA") if ascii_png else None
    plain = (184, 118, 182, 255)               # a flat backdrop so each part's edges are easy to see

    def label(im, s):
        if not font:
            return im
        canvas = Image.new("RGBA", (max(im.width, len(s) * 12 + 8), im.height + 28), (60, 34, 70, 255))
        x = 4
        for ch in s:
            o = ord(ch)
            g = font.crop(((o % 16) * 8, (o // 16) * 8, (o % 16) * 8 + 8, (o // 16) * 8 + 8)).resize((16, 16),
                                                                                                    Image.NEAREST)
            tint = Image.new("RGBA", g.size, (255, 240, 200, 255))
            tint.putalpha(g.getchannel("A"))
            canvas.alpha_composite(tint, (x, 6))
            x += 12
        canvas.alpha_composite(im, (0, 28))
        return canvas

    def comp(w, h, parts):
        im = new(w, h)
        for sp, x, y in parts:
            place(im, sp, x, y)
        return im

    parts = [("01_slots", "1 Slots", slots(), 6),
             ("02_selection", "2 Selected slot", selection(), 12),
             ("03_rail", "3 Grass + water rail", water_beam(110), 7),
             ("04_planter", "4 Middle planter", planter(), 9),
             ("05_post", "5 End post", post(36), 8),
             ("06_tree", "6 Cherry tree", cherry_tree(2), 10),
             ("07_bee", "7 Bee", bee(), 16),
             ("08_offhand", "8 Offhand box", comp(30, 30, [(vine_box(), 2, 2), (key_tag("F"), 0, 1)]), 11),
             ("09_chest", "9 Chest", comp(30, 26, [(chest(), 2, 2), (key_tag("E"), 20, 7)]), 11),
             ("10_left_plants", "10 Tulips + berry bush", comp(40, 20, [(tulip("red", 6), 1, 7),
                                                                      (berry_block(), 8, 6),
                                                                      (tulip("blue", 4), 22, 9)]), 11),
             ("11_wagon", "11 Wagon", wagon(), 11)]
    for name, title, im, s in parts:
        bg = Image.new("RGBA", (im.width + 4, im.height + 4), plain)
        bg.alpha_composite(im, (2, 2))
        label(bg.resize((bg.width * s, bg.height * s), Image.NEAREST), title).save(
            os.path.join(out, f"part_{name}.png"))
    full = scene(300, 62, backdrop=field(300, 62, colour=plain), offhand_item=False)
    label(full.resize((full.width * 5, full.height * 5), Image.NEAREST), "All together").save(
        os.path.join(out, "assembled_closeup.png"))
    for gw, gh, tag in ((640, 360, "gui3"), (480, 270, "gui4")):
        sc = scene(gw, gh, backdrop=field(gw, gh))
        sc.resize((gw * 3, gh * 3), Image.NEAREST).save(os.path.join(out, f"ingame_1080p_{tag}.png"))


if __name__ == "__main__":
    sheet(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print("ok")
