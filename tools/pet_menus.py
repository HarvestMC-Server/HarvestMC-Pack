"""Penny's pet menus and everything that moves in them, in the meadow-and-picket-fence style of the old pets menu.

Every screen is a 6-row chest whose title draws one picture (font harvestmc:pet_menus). A hanging sign above the
window names the screen.

  SHOP     (Penny) just the four animals on four big buttons, two by two, each 4 slots wide and 3 tall: a ribbon with
           the name and the bonus icon, a stage with a round rug where the pet sways and bobs (an oversized item),
           and a price tag the plugin writes on. A post with the five rarity gems stands between them.
  REVEAL   after buying: a little stage with curtains and a spotlight. The pet spins as a dark shadow while the
           rarity ribbon flicks through the rarities, shakes, flashes, and pops out in its rarity look over turning
           rays in the rarity colour. Bar: close, EQUIP, AGAIN (buy the same animal again), back to the shop.
  PETS     (/pets) tabs PETS and FUSE and your pet count; your pets on a shelf of straw nests (5 x 4, a frame in each
           pet's rarity colour, a padlock on locked pets, a green tick on pets that are out, a white frame on the
           one you picked); on the right a paddock where the picked pet sways on a rug in its rarity colour, a sign
           with its name and bonus, and EQUIP, LOCK and SELL. Bar: close, the three pets that are out, a scroll with
           your total bonuses, page arrows.
  FUSE     the same tabs; three straw pads in a fairy ring, lines of light down to the result pad, a note (3 X gem ->
           gem, tinted by the plugin), a big FUSE! button; under it the pets that can be fused, AUTO.

Moving pictures are items whose look the plugin picks by custom model data (float 0), so it can step them a frame at
a time: harvestmc:pet_<animal>_<rarity>_gui (and pet_<animal>_shadow_gui) = code size*1000 + anim*100 + frame:
  sizes  1 card (shop)  2 stage (reveal)  3 panel (paddock)  4 pad (fusion)
  anims  0 idle (16 frames: sways and bobs)  1 spin (16: a full turn)  2 pop (6: grows in with a bounce)
         3 wiggle (8: rocks side to side)  4 squish (4: squashes when clicked)
and effects: pet_fx_rays (tinted, size*100 + frame of 8: turns), pet_fx_flash (place*100 + frame of 6),
pet_fx_orb (tinted, path*100 + frame of 10; path 3 = appearing), pet_fx_ribbon_<rarity> (frame of 5: pops in),
pet_fx_confetti and pet_fx_twinkle_a/b (animated textures that loop by themselves).
Tooltips: harvestmc:pet_card_<cow|pig|sheep|chicken> and harvestmc:pet_<rarity> (tooltip_style).

Standalone: python3 pet_menus.py <out dir> [--previews <dir>]. Original art painted in code.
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
import pets  # noqa: E402
import pet_rarities as pr  # noqa: E402
from coop_gui import Image, hexc, OUT, SHADOW, WHITE, WOOD, SIGN, HAY  # noqa: E402

NS = "harvestmc"
H = pg.H
if "%" not in cm.FONT:
    cm.FONT["%"] = ["##  #", "## # ", "  #  ", "  #  ", " #   ", "# ## ", "#  ##"]
if "%" not in cm.TEXT_CHARS:
    cm.TEXT_CHARS += "%"

RARITY = {"common": "#D2D2D2", "uncommon": "#6EE36E", "rare": "#4FB2FF", "epic": "#C77DFF", "legendary": "#FFC233"}
THEMES = {   # card colours: paper, darker paper, rim, rug, rug shade
    "cow": ["#fbeed2", "#efd9b0", "#9a6a3c", "#e8c79a", "#c99d68"],
    "pig": ["#ffe0ea", "#f8c4d4", "#c4627f", "#ffb3c8", "#e58aa5"],
    "sheep": ["#e2f1ff", "#c9e2fb", "#4f86b8", "#bcdcfb", "#8ebde8"],
    "chicken": ["#fff3c4", "#fbe39a", "#b8892a", "#ffe07a", "#e8b94a"],
}
NAMES = {"cow": "COW", "pig": "PIG", "sheep": "SHEEP", "chicken": "CHICKEN"}
ANIMAL = {"cow": "cow", "pig": "pig", "sheep": "lamb", "chicken": "chick"}     # shop card -> pet animal id
CARDS = {"cow": (0, 0), "pig": (5, 0), "sheep": (0, 3), "chicken": (5, 3)}     # (first column, first row), 4 x 3 slots

COIN = [".###.", "#YYY#", "#YyY#", "#YyY#", "#YYY#", ".###."]
CARROT = ["....GG", "...GG.", "..OO..", ".OOO..", ".OO...", "OO....", "O....."]
BOOT = ["..WW.", "..WW.", "..WW.", ".WWW.", "WWWWW"]
PEBBLE = ["..##..", ".#gg#.", "#gGgg#", "#ggGg#", ".####."]
PAW = pg.PAW
LOCK = [".###.", "#...#", "#...#", "#####", "##.##", "##.##", "#####"]
ICON_PAL = {"#": hexc("#f2c23a"), "Y": hexc("#ffd84a"), "y": hexc("#d99a17"), "G": hexc("#5cbf4a"), "O": hexc("#f2892e"),
            "W": hexc("#7a4a24"), "g": hexc("#9a9a9a")}
ICONS = {"cow": COIN, "pig": CARROT, "sheep": BOOT, "chicken": PEBBLE}

# the font's characters
PIC = {"pet_shop": "", "pet_reveal": "", "pet_list": "", "pet_fuse": ""}
FRAME_ROW = {r: chr(0xE610 + r) for r in range(6)}          # a rarity frame behind a slot in row r (tinted)
LOCK_ROW = {r: chr(0xE620 + r) for r in range(6)}           # a padlock badge, top-right of a slot in row r
TICK_ROW = {r: chr(0xE630 + r) for r in range(6)}           # a green tick, bottom-left of a slot in row r
PICK_ROW = {r: chr(0xE640 + r) for r in range(6)}           # the white frame round the picked pet
RUG = ""                                              # the rug under the paddock pet (tinted)
GEM = ""                                              # a gem on the fusion note (tinted)
TEXT_LINES = [22, 62, 116, 76, 94]


def slot(c, r):
    """The background corner of chest slot (column c, row r)."""
    return 7 + 18 * c, 17 + 18 * r


def rounded(cv, x0, y0, x1, y1, fill, rim, outline=OUT, r=3):
    """A rounded box: dark outline, a 1 px rim inside it, filled."""
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx = min(x - x0, x1 - 1 - x)
            dy = min(y - y0, y1 - 1 - y)
            if dx < r and dy < r and (r - dx - 0.5) ** 2 + (r - dy - 0.5) ** 2 > r * r:
                continue
            edge = min(dx, dy)
            if dx < r and dy < r:
                edge = r - math.hypot(r - dx - 0.5, r - dy - 0.5)
            cv.put(x, y, outline if edge < 1 else rim if edge < 2 else fill)


def sparkle(cv, x, y, big=False, c=WHITE):
    pts = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)] + ([(2, 0), (-2, 0), (0, 2), (0, -2)] if big else [])
    for dx, dy in pts:
        cv.put(x + dx, y + dy, c if max(abs(dx), abs(dy)) < 2 else hexc("#fff6c4"))


def gem(cv, cx, cy, color, big=False):
    c = hexc(color) if isinstance(color, str) else color
    r = 4 if big else 3
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d = abs(dx) + abs(dy)
            if d <= r:
                col = c
                if d == r:
                    col = OUT
                elif dx < 0 and dy < 0:
                    col = cm.mix(c, WHITE, 0.45)
                elif dx > 0 and dy > 0:
                    col = cm.mix(c, OUT, 0.35)
                cv.put(cx + dx, cy + dy, col)
    cv.put(cx - 1, cy - 1, WHITE)


def button(cv, c0, c1, label, fill, dark, r=5):
    x0, y0 = slot(c0, r)
    x1, _ = slot(c1, r)
    y1 = y0 + 18
    rounded(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill, cm.mix(fill, WHITE, 0.4))
    cv.rect(x0 + 3, y1 - 4, x1 - 3, y1 - 2, dark)
    if label:
        cm.centred(cv, label, (x0 + x1) // 2, y0 + 5, WHITE, hexc("#eaf7e2"), bold=True)


def arrow(cv, x, y, flip):
    cg.sprite(cv, ["...#....", "..##....", ".#######", "########", ".#######", "..##....", "...#...."],
              {"#": hexc("#f6efe0")}, x, y, flip=flip)


# ---------------------------------------------------------------------------------------------------------------
def base(sign):
    cv = pg.Canvas(H)
    pg.picket_frame(cv)
    cm.inventory(cv, 222)
    top_sign(cv, sign)
    return cv


def top_sign(cv, label):
    w = max(80, cg.text_width(label, bold=True) + 40)
    sx0, sy0 = 88 - w // 2, -14
    sx1, sy1 = sx0 + w, 12
    for (rx, ry) in ((sx0 + 10, sy0), (sx1 - 10, sy0)):
        for y in range(pg.Y0, ry):
            cv.put(rx, y, hexc("#8a5a2c"))
            cv.put(rx + 1, y, hexc("#5e3b1c"))
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    cm.centred(cv, label, (sx0 + sx1) // 2, sy0 + 9, WHITE, hexc("#ffeac0"))
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, sx0 + 8, sy0 + 10)
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, sx1 - 13, sy0 + 10)
    cg.sprite(cv, cm.CHICK, cm.CHICK_PAL, sx0 - 14, sy1 - 9)
    cg.sprite(cv, pg.PIGLET, pg.PIGLET_PAL, sx1 + 3, sy1 - 9)
    for i, x in enumerate(range(6, 172, 12)):
        if sx0 - 16 < x < sx1 + 14:
            continue
        col = [hexc("#ff7aa8"), hexc("#ffd84a"), hexc("#6ec6ff"), hexc("#8ee07a")][i % 4]
        for k in range(5):
            for dx in range(k, 7 - k):
                cv.put(x + dx, 6 + k, col)
        cv.put(x + 3, 11, OUT)


def tabs(cv, active):
    """Two wooden tabs over row 0 (PETS on columns 0-2, FUSE on 3-5; the open one is cream and runs into the panel)
    and a tag on columns 6-8 where the plugin writes your pet count."""
    for i, (label, icon) in enumerate((("PETS", "paw"), ("FUSE", "spark"))):
        x0, y0 = slot(3 * i, 0)
        x1, y1 = x0 + 54, y0 + 18
        on = i == active
        fill = hexc("#fbf1dc") if on else hexc("#b98a52")
        rim = hexc("#ffffff") if on else hexc("#d4ab6a")
        rounded(cv, x0 + 1, y0 + 2, x1 - 1, y1 + (3 if on else 0), fill, rim)
        if not on:
            cv.rect(x0 + 2, y1 - 3, x1 - 2, y1 - 1, hexc("#94683a"))
        ix, iy = x0 + 9, y0 + 6
        if icon == "paw":
            cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, ix, iy)
        else:
            sparkle(cv, ix + 3, iy + 3, big=True, c=hexc("#c77dff"))
        cg.text(cv, label, x0 + 20, y0 + 6, WHITE if not on else hexc("#7a4a24"), None if not on else hexc("#5e3b1c"),
                outline=OUT if not on else hexc("#fbf1dc"), shadow=not on)
    x0, y0 = slot(6, 0)
    cm.tag(cv, x0 + 27, y0 + 2, w=50, h=13)
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, x0 + 6, y0 + 5)


def bar(cv, x0=7, x1=169):
    cm.bar(cv, x0, x1, 107, 125)
    cg.door(cv, 11, 111)


# ---------------------------------------------------------------------------------------------------------------
# SHOP
def card(cv, kind):
    c0, r0 = CARDS[kind]
    paper, paper2, rim_c, rug, rug2 = [hexc(v) for v in THEMES[kind]]
    x0, y0 = slot(c0, r0)
    x1, y1 = x0 + 72, y0 + 54
    cv.rect(x0 + 2, y0 + 2, x1 + 1, y1 + 1, SHADOW)
    rounded(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, paper, WHITE, outline=OUT, r=4)
    cv.frame(x0 + 2, y0 + 2, x1 - 2, y1 - 2, rim_c)
    # the stage: paper fading down, a soft spotlight, a round rug
    for y in range(y0 + 3, y1 - 3):
        for x in range(x0 + 3, x1 - 3):
            cv.put(x, y, cm.mix(paper, paper2, (y - y0) / 54))
    for y in range(y0 + 12, y0 + 44):
        half = 7 + (y - y0 - 12) * 0.62
        for x in range(round(x0 + 36 - half), round(x0 + 36 + half)):
            cv.put(x, y, cm.mix(cv.get(x, y), WHITE, 0.4))
    cx, cy, rx, ry = x0 + 36, y0 + 41, 22, 4.2
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(cx - rx - 1, cx + rx + 2):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0:
                cv.put(x, y, rug2 if d > 0.62 else rug)
                if 0.3 < d < 0.38:
                    cv.put(x, y, cm.mix(rug, WHITE, 0.5))
            elif d <= 1.3:
                cv.put(x, y, OUT if y >= cy else cm.mix(paper2, OUT, 0.35))
    sparkle(cv, x0 + 8, y0 + 20, c=cm.mix(rim_c, WHITE, 0.6))
    sparkle(cv, x1 - 9, y0 + 24, c=cm.mix(rim_c, WHITE, 0.6))
    # the ribbon with the name and the bonus icon
    rounded(cv, x0 + 3, y0 + 3, x1 - 3, y0 + 14, rim_c, cm.mix(rim_c, WHITE, 0.3), r=2)
    cm.centred(cv, NAMES[kind], (x0 + x1) // 2 + 3, y0 + 5, WHITE, hexc("#f1e6d6"), bold=False)
    cg.sprite(cv, ICONS[kind], ICON_PAL, x0 + 6, y0 + 5)
    # the price tag (the plugin writes the price on it, letters at y0 + 45)
    cm.tag(cv, x0 + 36, y0 + 42, w=44, h=11)


def rarity_post(cv):
    x0, y0 = slot(4, 0)
    x1, y1 = x0 + 18, y0 + 108
    cv.rect(x0 + 6, y0 + 4, x0 + 12, y1, OUT)
    cv.rect(x0 + 7, y0 + 4, x0 + 11, y1, hexc("#946033"))
    cv.rect(x0 + 7, y0 + 4, x0 + 8, y1, hexc("#ad7a45"))
    rounded(cv, x0 + 1, y0 + 16, x1 - 1, y0 + 92, hexc("#fbf1dc"), WHITE)
    for i, (name, col) in enumerate(reversed(list(RARITY.items()))):
        gem(cv, x0 + 9, y0 + 26 + i * 14, col, big=name == "legendary")
    sparkle(cv, x0 + 14, y0 + 19, c=hexc("#ffd84a"))
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, x0 + 7, y0 + 96)


def paint_shop():
    cv = base("PET SHOP")
    for kind in CARDS:
        card(cv, kind)
    rarity_post(cv)
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# REVEAL
def paint_reveal():
    cv = base("NEW PET!")
    x0, y0 = slot(0, 0)
    x1, y1 = slot(9, 5)
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        cv.rect(x0 + 1, y, x1 - 1, y + 1, cm.mix(hexc("#2b2350"), hexc("#3c2f63"), (y - y0) / (y1 - y0)))
    r = random.Random(4)
    for _ in range(40):
        sx, sy = r.randrange(x0 + 6, x1 - 6), r.randrange(y0 + 3, y1 - 30)
        cv.put(sx, sy, hexc("#fff6c4") if r.random() < 0.5 else hexc("#c9b8ff"))
    cx = 88
    for y in range(y0 + 1, y1 - 14):
        half = 6 + (y - y0) * 0.55
        for x in range(round(cx - half), round(cx + half)):
            u = abs(x - cx) / half
            cv.put(x, y, cm.mix(cv.get(x, y), hexc("#fff3c2"), 0.32 * (1 - u * u)))
    fy = y1 - 16
    cv.rect(x0 + 1, fy, x1 - 1, y1 - 1, OUT)
    cg.planks_horizontal(cv, x0 + 1, fy + 1, x1 - 1, y1 - 1, WOOD, board=4, seed=7)
    for y in range(fy - 4, fy + 8):
        for x in range(cx - 40, cx + 41):
            d = ((x - cx) / 38) ** 2 + ((y - fy - 2) / 5.5) ** 2
            if d <= 1:
                cv.put(x, y, cm.mix(cv.get(x, y), hexc("#fff3c2"), 0.55 * (1 - d) + 0.15))
    for side in (-1, 1):
        for i in range(22):
            x = (x0 + 1 + i) if side < 0 else (x1 - 2 - i)
            for y in range(y0 + 1, y1 - 1):
                wave = (i + (y // 6) % 2) % 5
                c = hexc("#b8283a") if wave in (1, 2) else hexc("#d23a4c") if wave == 3 else hexc("#8f1d2c")
                if i > 14 + 4 * math.sin((y - y0) / 14.0) and y < fy - 18:
                    continue
                if i > 9 and y > fy - 18:
                    continue
                cv.put(x, y, c)
        tx = x0 + 12 if side < 0 else x1 - 13
        cv.rect(tx - 4, fy - 22, tx + 4, fy - 18, OUT)
        cv.rect(tx - 3, fy - 21, tx + 3, fy - 19, hexc("#f2c23a"))
    for x in range(x0 + 1, x1 - 1):
        for y in range(y0 + 1, y0 + 6):
            cv.put(x, y, hexc("#8f1d2c") if y == y0 + 5 else hexc("#c23246"))
        if x % 6 == 0:
            cv.put(x, y0 + 6, hexc("#f2c23a"))
            cv.put(x, y0 + 7, hexc("#f2c23a"))
    bar(cv)
    button(cv, 1, 4, "EQUIP", hexc("#5cbf4a"), hexc("#3c9a3e"))
    button(cv, 4, 8, "AGAIN", hexc("#f2a33a"), hexc("#c97a1c"))
    ax, ay = slot(8, 5)
    rounded(cv, ax + 1, ay + 1, ax + 17, ay + 17, hexc("#b98a52"), hexc("#d4ab6a"))
    arrow(cv, ax + 5, ay + 5, flip=False)
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# PETS
def scroll(cv, x, y):
    rows = [".rPPPPPPPr", "rPPPPPPPPr", ".PllllllP.", ".PPPPPPPP.", ".PllllP.P.", ".PPPPPPPP.", "rPPPPPPPPr", ".rPPPPPPPr"]
    cg.sprite(cv, rows, {"P": hexc("#fbf1dc"), "r": hexc("#d9b98a"), "l": hexc("#a8793e")}, x + 4, y + 5)


def paint_pets():
    cv = base("MY PETS")
    tabs(cv, 0)
    x0, y0 = slot(0, 1)
    cv.rect(x0, y0, x0 + 90, y0 + 72, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x0 + 89, y0 + 71, WOOD, board=6, seed=21)
    for r in range(4):
        for c in range(5):
            pg.nest_cell(cv, *slot(c, r + 1), seed=r * 5 + c)
    px0, py0 = slot(5, 1)
    px1, py1 = px0 + 72, py0 + 36
    cv.rect(px0, py0, px1, py1, OUT)
    for y in range(py0 + 1, py1 - 1):
        cv.rect(px0 + 1, y, px1 - 1, y + 1, cm.mix(pg.MEADOW_TOP, pg.MEADOW_BOTTOM, (y - py0) / 36))
    pg.noise_fill(cv, px0 + 1, py0 + 22, px1 - 1, py1 - 1, pg.GRASS, seed=11, flowers=4)
    for x in range(px0 + 1, px1 - 1):
        cv.put(x, py0 + 17, hexc("#f6efe0"))
        cv.put(x, py0 + 18, hexc("#d9ccb2"))
    for x in range(px0 + 4, px1 - 2, 8):
        cv.rect(x, py0 + 14, x + 2, py0 + 22, hexc("#f6efe0"))
    for (cx, cy, w) in ((px0 + 14, py0 + 6, 7), (px1 - 16, py0 + 9, 5)):
        cv.rect(cx - w, cy, cx + w, cy + 3, WHITE)
        cv.rect(cx - w + 3, cy - 2, cx + w - 4, cy, WHITE)
    sx0, sy0 = slot(5, 3)
    cv.rect(sx0, sy0, sx0 + 72, sy0 + 18, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx0 + 71, sy0 + 17, WOOD, board=6, seed=41)
    cv.rect(sx0 + 2, sy0 + 2, sx0 + 70, sy0 + 16, hexc("#4a2e1a"))
    cv.frame(sx0 + 2, sy0 + 2, sx0 + 70, sy0 + 16, hexc("#7a5234"))
    button(cv, 5, 7, "", hexc("#5cbf4a"), hexc("#3c9a3e"), r=4)          # EQUIP / AWAY (written by the plugin)
    lx, ly = slot(7, 4)
    rounded(cv, lx + 1, ly + 1, lx + 17, ly + 17, hexc("#f2c23a"), hexc("#fff0a0"))
    cg.sprite(cv, LOCK, {"#": hexc("#6b4a12")}, lx + 6, ly + 5)
    sx, sy = slot(8, 4)
    rounded(cv, sx + 1, sy + 1, sx + 17, sy + 17, hexc("#e85a4a"), hexc("#ff9b8f"))
    cg.sprite(cv, COIN, ICON_PAL, sx + 6, sy + 6)
    bar(cv)
    for i in range(3):
        rx, ry = slot(1 + i, 5)
        cx, cy = rx + 9, ry + 14
        for y in range(cy - 2, cy + 3):
            for x in range(cx - 8, cx + 9):
                d = ((x - cx) / 8) ** 2 + ((y - cy) / 2.4) ** 2
                if d <= 1:
                    cv.put(x, y, hexc("#8ee07a") if d < 0.6 else hexc("#5cbf4a"))
    scroll(cv, *slot(5, 5))
    for (c, flip) in ((7, False), (8, True)):
        ax, ay = slot(c, 5)
        arrow(cv, ax + 5, ay + 5, flip)
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
# FUSE
PADS = [(1, 1), (4, 1), (7, 1)]
RESULT = (4, 3)


def pad(cv, c, r, glow, big=False):
    x, y = slot(c, r)
    cx, cy = x + 9, y + 15
    rx, ry = (13, 4.0) if big else (10, 3.2)
    for yy in range(int(cy - ry) - 2, int(cy + ry) + 3):
        for xx in range(cx - rx - 2, cx + rx + 3):
            d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            if d <= 1:
                cv.put(xx, yy, HAY[1] if (xx + yy) % 3 else HAY[2])
            elif d <= 1.5:
                cv.put(xx, yy, glow if yy < cy else cm.mix(glow, OUT, 0.4))
            elif d <= 2.2 and yy < cy:
                cv.put(xx, yy, cm.mix(cv.get(xx, yy), glow, 0.45))


def paint_fuse():
    cv = base("FUSION")
    tabs(cv, 1)
    x0, y0 = slot(0, 1)
    x1, y1 = slot(9, 4)
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        cv.rect(x0 + 1, y, x1 - 1, y + 1, cm.mix(hexc("#3a2f63"), hexc("#5b4a8c"), (y - y0) / (y1 - y0)))
    pg.noise_fill(cv, x0 + 1, y0 + 30, x1 - 1, y1 - 1, [cm.mix(g, hexc("#3a2f63"), 0.35) for g in pg.GRASS], seed=5)
    r = random.Random(9)
    for _ in range(18):
        sparkle(cv, r.randrange(x0 + 4, x1 - 4), r.randrange(y0 + 3, y0 + 26), c=hexc("#e9dcff"))
    glow = hexc("#c77dff")
    rx, ry = slot(*RESULT)
    tx, ty = rx + 9, ry + 12
    for (c, rr) in PADS:
        sx, sy = slot(c, rr)
        sx, sy = sx + 9, sy + 15
        n = 40
        for i in range(n + 1):
            t = i / n
            px = round(sx + (tx - sx) * t)
            py = round(sy + (ty - sy) * t + 6 * math.sin(math.pi * t))
            if i % 4 != 3:
                cv.put(px, py, hexc("#f3e6ff"))
                cv.put(px, py + 1, cm.mix(glow, OUT, 0.2))
    for (c, rr) in PADS:
        pad(cv, c, rr, glow)
    pad(cv, *RESULT, hexc("#fff3c2"), big=True)
    for (mx, my) in ((x0 + 30, y0 + 48), (x1 - 34, y0 + 48), (x0 + 60, y0 + 66), (x1 - 62, y0 + 66)):
        cv.rect(mx - 1, my - 2, mx + 1, my + 2, hexc("#f3ead8"))
        cv.rect(mx - 3, my - 4, mx + 3, my - 2, hexc("#e8473f"))
        cv.put(mx - 1, my - 4, WHITE)
    nx, ny = slot(0, 3)
    rounded(cv, nx + 1, ny + 1, nx + 53, ny + 17, hexc("#fbf1dc"), WHITE)
    cg.text(cv, "3X", nx + 5, ny + 6, hexc("#7a4a24"), None, outline=hexc("#fbf1dc"), shadow=False)
    cg.sprite(cv, ["..#..", "...#.", "#####", "...#.", "..#.."], {"#": hexc("#7a4a24")}, nx + 30, ny + 7, outline=None)
    button(cv, 6, 9, "FUSE!", hexc("#b05cf0"), hexc("#7b3fc4"), r=3)
    gx, gy = slot(0, 4)
    cv.rect(gx, gy, gx + 162, gy + 18, OUT)
    for c in range(9):
        pg.nest_cell(cv, *slot(c, 4), seed=40 + c)
    bar(cv)
    for c in range(1, 8):
        pg.nest_cell(cv, *slot(c, 5), seed=50 + c)
    ax, ay = slot(8, 5)
    rounded(cv, ax + 1, ay + 1, ax + 17, ay + 17, hexc("#5ab4ff"), hexc("#9fd4ff"))
    cg.text(cv, "A", ax + 6, ay + 5, WHITE, hexc("#d8ecff"))
    return cv.im


PAINTERS = {"pet_shop": paint_shop, "pet_reveal": paint_reveal, "pet_list": paint_pets, "pet_fuse": paint_fuse}


# ---------------------------------------------------------------------------------------------------------------
# glyphs drawn over the pictures (their tops baked in: a cell starts at GUI y 13, ascent 0)
def padded(im, top):
    out = Image((im.size[0], top - 13 + im.size[1]))
    out.alpha_composite(im, (0, top - 13))
    return out


def lock_badge():
    im = Image((7, 8))
    rows = [".###.", "#...#", "#...#", "#####", "##.##", "#####"]
    pts = {(x + 1, y + 1) for y, row in enumerate(rows) for x, v in enumerate(row) if v == "#"}
    for (x, y) in pts:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in pts and 0 <= q[0] < 7 and 0 <= q[1] < 8:
                im.data[q[1]][q[0]] = OUT
    for (x, y) in pts:
        im.data[y][x] = hexc("#ffd23f") if y > 3 else hexc("#d9d9d9")
    return im


def tick_badge():
    im = Image((8, 7))
    rows = [".....#", "....##", "#..##.", "####..", ".##..."]
    pts = {(x + 1, y + 1) for y, row in enumerate(rows) for x, v in enumerate(row) if v == "#"}
    for (x, y) in pts:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            q = (x + dx, y + dy)
            if q not in pts and 0 <= q[0] < 8 and 0 <= q[1] < 7:
                im.data[q[1]][q[0]] = OUT
    for (x, y) in pts:
        im.data[y][x] = hexc("#63d465")
    return im


def pick_frame():
    im = Image((18, 18))
    for y in range(18):
        for x in range(18):
            e = min(x, y, 17 - x, 17 - y)
            if e == 0:
                im.data[y][x] = OUT
            elif e == 1:
                im.data[y][x] = WHITE
    for (x, y) in ((0, 0), (17, 0), (0, 17), (17, 17)):
        im.data[y][x] = (0, 0, 0, 0)
    return im


def rug_glyph():
    """The rug under the paddock pet (grey shades, tinted by the plugin), 60 x 12, its top at GUI y 59."""
    w, h = 60, 12
    im = Image((w, h))
    cx, cy, rx, ry = 29.5, 5.5, 28.0, 5.0
    for y in range(h):
        for x in range(w):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1:
                c = 90 if d > 0.78 else 255 if d > 0.6 else 220 if y < cy else 190
                im.data[y][x] = (c, c, c, 255)
    return im


class _GemCanvas:
    def __init__(self, im):
        self.im = im

    def put(self, x, y, c):
        if 0 <= x < self.im.size[0] and 0 <= y < self.im.size[1]:
            self.im.data[y][x] = c

    def get(self, x, y):
        return self.im.data[y][x]


def gem_glyph():
    im = Image((9, 9))
    gem(_GemCanvas(im), 4, 4, (235, 235, 235, 255))
    return im


def width_of(im):
    for x in range(im.size[0] - 1, -1, -1):
        if any(im.data[y][x][3] for y in range(im.size[1])):
            return x + 1
    return 0


# ---------------------------------------------------------------------------------------------------------------
# moving pets: frame models
# Each size is a box the animal is fitted into (the same scale for all five rarities of an animal) with its feet planted
# on a line below the slot centre: (index, box width, box height, feet in px below the slot centre (negative), x shift).
SIZES = {"card": (1, 58, 27, -15, 9), "stage": (2, 100, 54, -22, 0), "panel": (3, 54, 27, -22, 9),
         "pad": (4, 24, 18, -6, 0), "cell": (5, 16, 14, -7, 0), "result": (6, 34, 26, -6, 0)}
ANIMS = {"idle": (0, 16), "spin": (1, 16), "pop": (2, 6), "wiggle": (3, 8), "squish": (4, 4)}
POP = [0.2, 0.55, 0.95, 1.22, 1.08, 1.0]
SQUISH = [(1.16, 0.8), (0.94, 1.12), (1.04, 0.97), (1.0, 1.0)]
USE = {"card": ["idle", "pop", "squish"], "stage": ["idle", "spin", "pop"], "panel": ["idle"],
       "pad": ["idle", "wiggle", "pop"], "cell": ["idle"], "result": ["pop", "idle"]}
SHADOW_USE = {"stage": ["spin", "wiggle", "idle"]}
BASE_ROT = (20.0, 145.0, 0.0)


def corners(els):
    """Every corner of every element, turned by its own rotation, in model units."""
    import numpy as np
    from render import rot_mat
    out = []
    for e in els:
        f, t = e["from"], e["to"]
        cs = np.array([[x, y, z] for x in (f[0], t[0]) for y in (f[1], t[1]) for z in (f[2], t[2])], float)
        if "rotation" in e:
            org = np.array(e["rotation"]["origin"], float)
            cs = (cs - org) @ rot_mat(e["rotation"]["axis"], e["rotation"]["angle"]).T + org
        out.append(cs)
    return np.vstack(out)


def project(pts, rot, scale):
    """Where the game puts model points in a GUI slot (px from the slot centre, y up): it scales, then turns by
    rotationXYZ (Rx * Ry * Rz), around the block centre 8, 8, 8."""
    import numpy as np
    ax, ay, az = (math.radians(v) for v in rot)
    rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
    ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
    rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    q = ((pts - 8.0) * np.array(scale, float)) @ (rx @ ry @ rz).T
    return q[:, 0], q[:, 1]


def frame_xf(pts, size, anim, i):
    """The gui transform of one frame, for an animal whose corners (from its common look) are pts."""
    _, bw, bh, foot, ox = SIZES[size]
    xs, ys = project(pts, BASE_ROT, (1, 1, 1))
    s0 = min(4.0, bw / (xs.max() - xs.min()), bh / (ys.max() - ys.min()))
    mid = (pts.min(axis=0) + pts.max(axis=0)) / 2
    cx, _ = project(mid[None, :], BASE_ROT, (s0, s0, s0))
    n = ANIMS[anim][1]
    t = i / n
    rot = list(BASE_ROT)
    sx = sy = s0
    lift = 0.0
    bob = max(0.6, bh * 0.06)
    if anim == "idle":
        rot[1] += 18 * math.sin(2 * math.pi * t)
        lift = bob * abs(math.sin(2 * math.pi * t))
    elif anim == "spin":
        rot[1] += 360 * t
    elif anim == "pop":
        sx = sy = s0 * POP[i]
    elif anim == "wiggle":
        rot[2] = 14 * math.sin(2 * math.pi * t)
        lift = bob * 0.8 * abs(math.sin(2 * math.pi * t))
    elif anim == "squish":
        sx, sy = s0 * SQUISH[i][0], s0 * SQUISH[i][1]
    sx, sy = min(4.0, sx), min(4.0, sy)
    _, fy = project(pts, rot, (sx, sy, sx))
    ty = foot - fy.min() + lift
    tx = ox - float(cx[0]) * (sx / s0)
    return {"rotation": [round(v, 3) for v in rot], "translation": [round(max(-80, min(80, tx)), 3), round(max(-80, min(80, ty)), 3), 0],
            "scale": [round(sx, 4), round(sy, 4), round(sx, 4)]}


def code(size, anim, i):
    return SIZES[size][0] * 1000 + ANIMS[anim][0] * 100 + i


def write_frames(out, looks):
    """looks: {model name: corners of that animal's common look}. Writes models/item/petgui/<look>/<code>.json and
    items/<look>_gui.json (the plain model when no code is set)."""
    a = os.path.join(out, "assets", NS)
    n = 0
    for name, pts in looks.items():
        shadow = name.endswith("_shadow")
        common = name.endswith("_common")
        use = SHADOW_USE if shadow else {s: v for s, v in USE.items() if s != "card" or common}
        md = os.path.join(a, "models/item/petgui", name)
        os.makedirs(md, exist_ok=True)
        entries = []
        for size, anims in use.items():
            for anim in anims:
                for i in range(ANIMS[anim][1]):
                    c = code(size, anim, i)
                    with open(os.path.join(md, f"{c}.json"), "w") as f:
                        json.dump({"parent": f"{NS}:item/{name}", "display": {"gui": frame_xf(pts, size, anim, i)}}, f)
                    entries.append({"threshold": c, "model": {"type": "minecraft:model", "model": f"{NS}:item/petgui/{name}/{c}"}})
                    n += 1
        entries.sort(key=lambda e: e["threshold"])
        item = {"model": {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                          "fallback": {"type": "minecraft:model", "model": f"{NS}:item/{name}"}, "entries": entries},
                "oversized_in_gui": True}
        os.makedirs(os.path.join(a, "items"), exist_ok=True)
        with open(os.path.join(a, "items", f"{name}_gui.json"), "w") as f:
            json.dump(item, f)
    return n


def common_corners():
    """{animal: corners of its common look}: every rarity and the shadow use the same fit, so they line up exactly."""
    out = {}
    for animal in ("cow", "pig", "lamb", "chick"):
        m = pr.look(animal, "common")
        m.finalize()
        out[animal] = corners(m.els)
    return out


# ---------------------------------------------------------------------------------------------------------------
# effects: flat pictures, each its own model
def plane(name, tex, x0, y0, x1, y1, tint=False, z=8.0):
    face = {"uv": [0, 0, 16, 16], "texture": "#0"}
    if tint:
        face["tintindex"] = 0
    return {"textures": {"0": f"{NS}:item/{tex}", "particle": f"{NS}:item/{tex}"},
            "elements": [{"from": [x0, y0, z], "to": [x1, y1, z], "faces": {"north": dict(face), "south": dict(face)}}]}


def rays_texture(n=64):
    """Eight tapered rays, long and short in turn, round a bright middle (grey, tinted by the plugin)."""
    im = Image((n, n))
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            dx, dy = x - c, y - c
            d = math.hypot(dx, dy) / c
            if d > 1:
                continue
            a = math.atan2(dy, dx) / (2 * math.pi) * 8 + 0.5
            k = int(math.floor(a)) % 8
            off = abs(a - math.floor(a) - 0.5)          # 0 in the middle of a ray, 0.5 between rays
            length = 1.0 if k % 2 == 0 else 0.72
            half = 0.2 * (1 - d / length) + 0.04
            if d < 0.24:
                v = 255
            elif d <= length and off < half:
                v = 255 if off < half * 0.45 else 222
            else:
                continue
            im.data[y][x] = (v, v, v, 255)
    return im


def flash_texture(n=32):
    im = Image((n, n))
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            dx, dy = abs(x - c), abs(y - c)
            star = (dx * 0.25 + dy) < c * 0.45 or (dy * 0.25 + dx) < c * 0.45
            disc = math.hypot(dx, dy) < c * 0.42
            if star or disc:
                inner = math.hypot(dx, dy) < c * 0.28
                im.data[y][x] = (255, 255, 255, 255) if inner else (255, 246, 196, 255)
    return im


def orb_texture(n=16):
    im = Image((n, n))
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c, y - c) / c
            if d <= 1:
                v = 255 if d < 0.45 else 225 if d < 0.8 else 170
                im.data[y][x] = (v, v, v, 255)
    for (x, y) in ((5, 4), (4, 5), (5, 5)):
        im.data[y][x] = (255, 255, 255, 255)
    return im


RIBBON = {"common": ("#9a9a9a", "#cfcfcf", "#6f6f6f"), "uncommon": ("#3c9e38", "#7ad673", "#2a7327"),
          "rare": ("#2a72c4", "#7cc0ff", "#1d5494"), "epic": ("#7b3fc4", "#b583f0", "#5a2a96"),
          "legendary": ("#d99a17", "#fff0a0", "#a8700c")}


def ribbon_texture(rarity):
    """96 x 24: a ribbon with folded ends and the rarity in big letters."""
    w, h = 96, 24
    cv = pg.Canvas(H)
    base_c, light, dark = (hexc(v) for v in RIBBON[rarity])
    for (x0, x1) in ((0, 12), (84, 96)):
        for y in range(6, 22):
            for x in range(x0, x1):
                notch = (x < 4 and abs(y - 14) < (4 - x) * 2) if x0 == 0 else (x > 91 and abs(y - 14) < (x - 91) * 2)
                if not notch:
                    cv.put(x, y, OUT if y in (6, 21) or x in (0, 95) else dark)
    rounded(cv, 6, 2, 90, 20, base_c, light, r=3)
    cm.centred(cv, rarity.upper() + "!", 48, 7, WHITE, cm.mix(light, WHITE, 0.4), bold=True)
    im = Image((w, h))
    for y in range(h):
        for x in range(w):
            im.data[y][x] = cv.get(x, y)
    return im


def confetti_strip(n=48, frames=8):
    cols = [hexc("#ff7aa8"), hexc("#ffd84a"), hexc("#6ec6ff"), hexc("#8ee07a"), hexc("#c77dff"), WHITE]
    r = random.Random(11)
    bits = [(r.randrange(n), r.randrange(n), r.choice(cols), r.choice([(2, 1), (1, 2), (2, 2)])) for _ in range(26)]
    im = Image((n, n * frames))
    for f in range(frames):
        for (x, y, c, (w, h)) in bits:
            yy = (y + f * n // frames) % n
            xx = (x + round(2 * math.sin((yy + x) / 7.0))) % n
            for dy in range(h):
                for dx in range(w):
                    if 0 <= xx + dx < n and 0 <= yy + dy < n:
                        im.data[f * n + yy + dy][xx + dx] = c
    return im


def twinkle_strip(seed, n=16, frames=12):
    r = random.Random(seed)
    spots = [(r.randrange(2, n - 2), r.randrange(2, n - 2), r.randrange(frames)) for _ in range(3)]
    im = Image((n, n * frames))
    for f in range(frames):
        for (x, y, at) in spots:
            age = (f - at) % frames
            if age > 3:
                continue
            pts = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)] if age in (1, 2) else [(0, 0)]
            if age == 1:
                pts += [(2, 0), (-2, 0), (0, 2), (0, -2)]
            for dx, dy in pts:
                if 0 <= x + dx < n and 0 <= y + dy < n:
                    im.data[f * n + y + dy][x + dx] = (255, 255, 255, 255) if (dx, dy) == (0, 0) else (255, 240, 170, 255)
    return im


def save(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path)


def write_effects(out):
    a = os.path.join(out, "assets", NS)
    tex = os.path.join(a, "textures/item")
    md = os.path.join(a, "models/item/petfx")
    idir = os.path.join(a, "items")
    os.makedirs(md, exist_ok=True)
    os.makedirs(idir, exist_ok=True)

    def item(name, entries, fallback, tint=False):
        model = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                 "fallback": {"type": "minecraft:model", "model": fallback}, "entries": entries}
        if tint:
            for e in [model["fallback"]] + [e["model"] for e in entries]:
                e["tints"] = [{"type": "minecraft:custom_model_data", "index": 0, "default": 16777215}]
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump({"model": model, "oversized_in_gui": True}, f)

    def model(name, body):
        with open(os.path.join(md, f"{name}.json"), "w") as f:
            json.dump(body, f)
        return f"{NS}:item/petfx/{name}"

    save(rays_texture(), os.path.join(tex, "pet_fx_rays.png"))
    entries = []
    for place, (scale, ty) in ((1, (2.7, -18)), (2, (1.6, -18))):
        for i in range(8):
            body = plane("rays", "pet_fx_rays", -8, -8, 24, 24, tint=True)
            body["display"] = {"gui": {"rotation": [0, 0, round(i * 45 / 8, 3)], "translation": [0, ty, -40], "scale": [scale] * 3}}
            entries.append({"threshold": place * 100 + i, "model": {"type": "minecraft:model", "model": model(f"rays_{place}_{i}", body)}})
    item("pet_fx_rays", entries, entries[0]["model"]["model"], tint=True)
    save(flash_texture(), os.path.join(tex, "pet_fx_flash.png"))
    entries = []
    for place, (tx, ty) in ((1, (0, 18)), (2, (-18, 0))):
        for i, k in enumerate([0.4, 1.0, 1.6, 2.1, 1.5, 0.6]):
            body = plane("flash", "pet_fx_flash", 0, 0, 16, 16)
            body["display"] = {"gui": {"rotation": [0, 0, 15 * i], "translation": [tx, ty, 40], "scale": [round(k * (1.6 if place == 1 else 1.1), 3)] * 3}}
            entries.append({"threshold": place * 100 + i, "model": {"type": "minecraft:model", "model": model(f"flash_{place}_{i}", body)}})
    item("pet_fx_flash", entries, entries[0]["model"]["model"])
    save(orb_texture(), os.path.join(tex, "pet_fx_orb.png"))
    rx, ry = slot(*RESULT)
    entries = []
    for p, (c, r) in enumerate(PADS):
        sx, sy = slot(c, r)
        dx, dy = rx - sx, -(ry - sy)
        for i in range(10):
            t = i / 9
            e = t * t * (3 - 2 * t)
            arc = 8 * math.sin(math.pi * t)
            body = plane("orb", "pet_fx_orb", 2, 2, 14, 14, tint=True)
            body["display"] = {"gui": {"rotation": [0, 0, 0], "translation": [round(dx * e, 2), round(dy * e + arc, 2), 20],
                                       "scale": [round(1.0 - 0.3 * t, 3)] * 3}}
            entries.append({"threshold": p * 100 + i, "model": {"type": "minecraft:model", "model": model(f"orb_{p}_{i}", body)}})
    for i, k in enumerate([0.3, 0.8, 1.25, 1.0]):
        body = plane("orb", "pet_fx_orb", 2, 2, 14, 14, tint=True)
        body["display"] = {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 20], "scale": [k] * 3}}
        entries.append({"threshold": 300 + i, "model": {"type": "minecraft:model", "model": model(f"orb_3_{i}", body)}})
    entries.sort(key=lambda e: e["threshold"])
    item("pet_fx_orb", entries, entries[0]["model"]["model"], tint=True)
    for rarity in RARITY:
        save(ribbon_texture(rarity), os.path.join(tex, f"pet_fx_ribbon_{rarity}.png"))
        entries = []
        for i, k in enumerate([0.3, 0.8, 1.15, 0.95, 1.0]):
            body = plane("ribbon", f"pet_fx_ribbon_{rarity}", -16, 2, 32, 14)
            body["display"] = {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 30], "scale": [round(2 * k, 3)] * 3}}
            entries.append({"threshold": i, "model": {"type": "minecraft:model", "model": model(f"ribbon_{rarity}_{i}", body)}})
        item(f"pet_fx_ribbon_{rarity}", entries, entries[-1]["model"]["model"])
    for name, im, frametime in (("pet_fx_confetti", confetti_strip(), 2), ("pet_fx_twinkle_a", twinkle_strip(1), 2),
                                ("pet_fx_twinkle_b", twinkle_strip(7), 3)):
        save(im, os.path.join(tex, f"{name}.png"))
        with open(os.path.join(tex, f"{name}.png.mcmeta"), "w") as f:
            json.dump({"animation": {"frametime": frametime}}, f)
        size = 24 if "confetti" in name else 16
        body = plane(name, name, 8 - size / 2, 8 - size / 2, 8 + size / 2, 8 + size / 2)
        body["display"] = {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 30], "scale": [2.0 if "confetti" in name else 1.0] * 3}}
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": model(name, body)}, "oversized_in_gui": True}, f)


# ---------------------------------------------------------------------------------------------------------------
# tooltips: nine-slice sprites (100 x 100, the box 9 px in from the edge like the game's own)
TIPS = {f"pet_card_{k}": (THEMES[k][2], THEMES[k][0]) for k in THEMES}
TIPS.update({f"pet_{r}": (c, None) for r, c in RARITY.items()})


def tooltip_images(edge, paper):
    bg = Image((100, 100))
    fr = Image((100, 100))
    e = hexc(edge)
    fill = cm.mix(hexc("#1a1024"), e, 0.18) if paper is None else cm.mix(hexc(paper), OUT, 0.82)
    for y in range(9, 91):
        for x in range(9, 91):
            if (x in (9, 90)) and (y in (9, 90)):
                continue
            bg.data[y][x] = fill
            d = min(x - 9, y - 9, 90 - x, 90 - y)
            if d == 0:
                fr.data[y][x] = cm.mix(e, OUT, 0.5)
            elif d == 1:
                fr.data[y][x] = cm.mix(e, WHITE, 0.25) if y < 50 else e
    return bg, fr


def write_tooltips(out):
    d = os.path.join(out, "assets", NS, "textures/gui/sprites/tooltip")
    os.makedirs(d, exist_ok=True)
    for name, (edge, paper) in TIPS.items():
        bg, fr = tooltip_images(edge, paper)
        bg.save(os.path.join(d, f"{name}_background.png"))
        fr.save(os.path.join(d, f"{name}_frame.png"))
        for part, border in (("background", 9), ("frame", 10)):
            with open(os.path.join(d, f"{name}_{part}.png.mcmeta"), "w") as f:
                json.dump({"gui": {"scaling": {"type": "nine_slice", "width": 100, "height": 100, "border": border}}}, f)


# ---------------------------------------------------------------------------------------------------------------
def write_assets(out):
    tex = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(os.path.join(tex, "text"), exist_ok=True)
    os.makedirs(fonts, exist_ok=True)
    pics = {}
    providers = [{"type": "space", "advances": {cm.SHIFT: -12, **{cm.PLUS[i]: 2 ** i for i in range(9)},
                                                **{cm.MINUS[i]: -(2 ** i) for i in range(9)}}}]
    for name, painter in PAINTERS.items():
        im = painter()
        pics[name] = im
        im.save(os.path.join(tex, f"{name}.png"))
        providers.append({"type": "bitmap", "file": f"{NS}:font/gui/{name}.png", "height": H, "ascent": pg.ASCENT, "chars": [PIC[name]]})
    widths = {}
    glyphs = {"frame": (pg.frame_glyph(), FRAME_ROW, 0), "lock": (lock_badge(), LOCK_ROW, 0), "tick": (tick_badge(), TICK_ROW, 11),
              "pick": (pick_frame(), PICK_ROW, 0)}
    for key, (im, chars, dy) in glyphs.items():
        widths[key] = width_of(im)
        for r, ch in chars.items():
            g = padded(im, 17 + 18 * r + dy)
            g.save(os.path.join(tex, f"pet_{key}_{r}.png"))
            providers.append({"type": "bitmap", "file": f"{NS}:font/gui/pet_{key}_{r}.png", "height": g.size[1], "ascent": 0, "chars": [ch]})
    for key, im, top, ch in (("rug", rug_glyph(), 59, RUG), ("gem", gem_glyph(), slot(0, 3)[1] + 5, GEM)):
        widths[key] = width_of(im)
        g = padded(im, top)
        g.save(os.path.join(tex, f"pet_{key}.png"))
        providers.append({"type": "bitmap", "file": f"{NS}:font/gui/pet_{key}.png", "height": g.size[1], "ascent": 0, "chars": [ch]})
    with open(os.path.join(fonts, "pet_menus.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    for y in TEXT_LINES:
        name, im, font, _ = cm.text_font("t", y)
        im.save(os.path.join(tex, "text", f"{name}.png"))
        with open(os.path.join(fonts, f"{name}.json"), "w") as f:
            json.dump(font, f, indent=2, ensure_ascii=True)
            f.write("\n")
    cc = common_corners()
    looks = {m.name: cc[m.name.split("_")[1]] for m in pr.all_models()}
    n = write_frames(out, looks)
    write_effects(out)
    write_tooltips(out)
    print("frames", n, "glyph widths", widths)
    return pics, widths


# ---------------------------------------------------------------------------------------------------------------
# previews: stills of the four screens and animated GIFs of the shop, the reveal and a fusion
def _pil(im):
    from PIL import Image as PImage
    out = PImage.new("RGBA", im.size)
    out.putdata([px for row in im.data for px in row])
    return out


class Stage:
    """Draws pets and effects onto a 3x copy of a picture the way the game places them in slots."""

    def __init__(self, pic, S=3):
        from PIL import Image as PImage
        self.PImage = PImage
        self.S = S
        self.base = _pil(pic).resize((pic.size[0] * S, pic.size[1] * S), PImage.NEAREST)
        self.models = {}
        self.cache = {}
        self.cc = common_corners()

    def model(self, name):
        if name not in self.models:
            animal, rarity = name.replace("pet_", "").split("_")
            m = pr.shadow(animal) if rarity == "shadow" else pr.look(animal, rarity)
            atlas, _ = m.finalize()
            if rarity == "shadow":
                pr.darken(atlas)
            self.models[name] = m
        return self.models[name]

    def pet(self, img, name, c, r, size, anim, i):
        from render import render
        m = self.model(name)
        xf = frame_xf(self.cc[name.split("_")[1]], size, anim, i)
        key = (name, size, anim, i)
        if key not in self.cache:
            side = int(max(SIZES[size][1], SIZES[size][2]) * self.S * 1.6) + 40
            # the game turns the model about the block centre (8, 8, 8) and then moves it by the translation
            t = render(m.els, m.atlas, yaw=(xf["rotation"][1] + 180) % 360, pitch=xf["rotation"][0], scale=xf["scale"][0] * self.S,
                       size=(side, side), center=(8, 8, 8))
            if xf["rotation"][2]:
                t = t.rotate(-xf["rotation"][2], resample=self.PImage.NEAREST)
            sy = xf["scale"][1] / xf["scale"][0]
            if abs(sy - 1) > 1e-3:
                t = t.resize((t.size[0], max(1, round(t.size[1] * sy))), self.PImage.NEAREST)
            self.cache[key] = t
        t = self.cache[key]
        x, y = slot(c, r)
        cx = (x + 9 + xf["translation"][0] - pg.X0) * self.S
        cy = (y + 9 - xf["translation"][1] - pg.Y0) * self.S
        img.alpha_composite(t, (round(cx - t.size[0] / 2), round(cy - t.size[1] / 2)))

    def sprite(self, img, im, c, r, tx=0, ty=0, scale=1.0, rot=0, tint=None):
        PImage = self.PImage
        p = _pil(im) if not isinstance(im, PImage.Image) else im
        if tint:
            tc = hexc(tint)
            p = p.copy()
            p.putdata([(px[0] * tc[0] // 255, px[1] * tc[1] // 255, px[2] * tc[2] // 255, px[3]) for px in p.getdata()])
        w = max(1, round(p.size[0] * scale * self.S))
        h = max(1, round(p.size[1] * scale * self.S))
        p = p.resize((w, h), PImage.NEAREST)
        if rot:
            p = p.rotate(-rot, resample=PImage.NEAREST, expand=False)
        x, y = slot(c, r)
        cx = (x + 9 + tx - pg.X0) * self.S
        cy = (y + 9 - ty - pg.Y0) * self.S
        img.alpha_composite(p, (round(cx - w / 2), round(cy - h / 2)))

    def text(self, img, s, x, y, fill=WHITE):
        cv = pg.Canvas(H)
        cg.text(cv, s, x, y, fill, None)
        img.alpha_composite(_pil(cv.im).resize((cv.im.size[0] * self.S, cv.im.size[1] * self.S), self.PImage.NEAREST))

    def glyph(self, img, im, x, top, tint=None):
        PImage = self.PImage
        p = _pil(im)
        if tint:
            tc = hexc(tint)
            p.putdata([(px[0] * tc[0] // 255, px[1] * tc[1] // 255, px[2] * tc[2] // 255, px[3]) for px in p.getdata()])
        p = p.resize((p.size[0] * self.S, p.size[1] * self.S), PImage.NEAREST)
        img.alpha_composite(p, ((x - pg.X0) * self.S, (top - pg.Y0) * self.S))

    def crop(self, img):
        return img.crop((0, 0, img.size[0], (130 - pg.Y0) * self.S))


PRICES = {"cow": "$1,500", "pig": "$1,200", "sheep": "$1,000", "chicken": "$800"}


def shop_frame(st, t, strips):
    img = st.base.copy()
    for k, kind in enumerate(CARDS):
        c0, r0 = CARDS[kind]
        start = 2 + 3 * k
        name = f"pet_{ANIMAL[kind]}_common"
        if start <= t < start + 6:
            st.pet(img, name, c0 + 1, r0 + 1, "card", "pop", t - start)
        elif t >= start + 6:
            st.pet(img, name, c0 + 1, r0 + 1, "card", "idle", ((t - start - 6) // 2 + 4 * k) % 16)
        x0, y0 = slot(c0, r0)
        price = PRICES[kind]
        st.text(img, price, x0 + 36 - cg.text_width(price) // 2 + 1, y0 + 45, hexc("#ffe066"))
        strip = strips[k % 2]
        f = (t // 2 + 3 * k) % 12
        st.sprite(img, strip.crop((0, f * 16, 16, f * 16 + 16)), c0 + 3, r0 + 1, tx=-4, ty=4)
        st.sprite(img, strip.crop((0, ((f + 5) % 12) * 16, 16, ((f + 5) % 12) * 16 + 16)), c0, r0 + 1, tx=4, ty=2)
    return st.crop(img)


def reveal_frames(st, animal, rarity):
    frames = []
    rar = list(RARITY)
    shadow = f"pet_{animal}_shadow"
    look = f"pet_{animal}_{rarity}"
    rays = rays_texture()
    ribbons = {r: ribbon_texture(r) for r in rar}
    flash = flash_texture()
    steps, at, gap = [], 0, 1.5
    for i in range(12):
        steps.append(at)
        at += round(gap)
        gap *= 1.2
    roll_end = at
    which = [(rar.index(rarity) - (len(steps) - 1 - i)) % 5 for i in range(len(steps))]
    for t in range(roll_end + 12 + 6 + 30):
        img = st.base.copy()
        if t < roll_end:
            st.pet(img, shadow, 4, 2, "stage", "spin", t % 16)
            k = max(i for i, s in enumerate(steps) if s <= t)
            st.sprite(img, ribbons[rar[which[k]]], 4, 4, scale=1.0)
        elif t < roll_end + 12:
            st.pet(img, shadow, 4, 2, "stage", "wiggle", (t - roll_end) % 8)
            st.sprite(img, ribbons[rarity], 4, 4, scale=1.0)
        elif t < roll_end + 18:
            i = t - roll_end - 12
            st.pet(img, look, 4, 2, "stage", "pop", i)
            st.sprite(img, flash, 4, 3, ty=18, scale=[0.4, 1.0, 1.6, 2.1, 1.5, 0.6][i] * 1.6, rot=15 * i)
        else:
            i = t - roll_end - 18
            st.sprite(img, rays, 4, 1, ty=-18, scale=2.7 * 32 / 64, rot=(i * 45 / 8) % 45, tint=RARITY[rarity])
            st.pet(img, look, 4, 2, "stage", "idle", (i // 2) % 16)
            st.sprite(img, ribbons[rarity], 4, 4, scale=[0.3, 0.8, 1.15, 0.95, 1.0][min(4, i)])
        frames.append(st.crop(img))
    return frames


def fuse_frames(st, animal, from_r, to_r):
    frames = []
    pet = f"pet_{animal}_{from_r}"
    res = f"pet_{animal}_{to_r}"
    orb = orb_texture()
    flash = flash_texture()
    rays = rays_texture()
    gem_im = gem_glyph()
    nx, ny = slot(0, 3)
    rx, ry = slot(*RESULT)
    for t in range(16 + 4 + 10 + 6 + 30):
        img = st.base.copy()
        st.glyph(img, gem_im, nx + 19, ny + 5, RARITY[from_r])
        st.glyph(img, gem_im, nx + 40, ny + 5, RARITY[to_r])
        for (c, r) in PADS:
            if t < 16:
                st.pet(img, pet, c, r, "pad", "wiggle", t % 8)
            elif t < 20:
                st.sprite(img, orb, c, r, scale=[0.3, 0.8, 1.25, 1.0][t - 16] * 12 / 16, tint=RARITY[to_r])
            elif t < 30:
                tt = (t - 20) / 9
                e = tt * tt * (3 - 2 * tt)
                sx, sy = slot(c, r)
                st.sprite(img, orb, c, r, tx=(rx - sx) * e, ty=-(ry - sy) * e + 8 * math.sin(math.pi * tt), scale=(1 - 0.3 * tt) * 12 / 16, tint=RARITY[to_r])
        if 30 <= t < 36:
            i = t - 30
            st.pet(img, res, *RESULT, "result", "pop", i)
            st.sprite(img, flash, RESULT[0] + 1, RESULT[1], tx=-18, scale=[0.4, 1.0, 1.6, 2.1, 1.5, 0.6][i] * 1.1, rot=15 * i)
        elif t >= 36:
            i = t - 36
            st.sprite(img, rays, RESULT[0], RESULT[1] - 1, ty=-18, scale=1.6 * 32 / 64, rot=(i * 45 / 8) % 45, tint=RARITY[to_r])
            st.pet(img, res, *RESULT, "result", "idle", (i // 2) % 16)
        frames.append(st.crop(img))
    return frames


def gif(frames, path, ms=50):
    frames = [f.convert("RGB").convert("P", palette=1, colors=255) for f in frames]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, disposal=2)


def previews(pics, out):
    os.makedirs(out, exist_ok=True)
    stills = {}
    strips = [_pil(twinkle_strip(1)), _pil(twinkle_strip(7))]
    gif([shop_frame(Stage(pics["pet_shop"], S=2), t, strips) for t in range(0, 64)], os.path.join(out, "pet_shop.gif"))
    gif(reveal_frames(Stage(pics["pet_reveal"], S=2), "cow", "legendary"), os.path.join(out, "pet_reveal.gif"))
    gif(fuse_frames(Stage(pics["pet_fuse"], S=2), "lamb", "common", "uncommon"), os.path.join(out, "pet_fuse.gif"))
    stills["pet_shop"] = shop_frame(Stage(pics["pet_shop"]), 63, strips)
    stills["pet_reveal"] = reveal_frames(Stage(pics["pet_reveal"]), "cow", "legendary")[-1]
    stills["pet_fuse"] = fuse_frames(Stage(pics["pet_fuse"]), "lamb", "common", "uncommon")[6]
    st = Stage(pics["pet_list"])
    img = st.base.copy()
    owned = [("cow", "legendary"), ("pig", "rare"), ("lamb", "common"), ("lamb", "common"), ("chick", "epic"),
             ("lamb", "common"), ("pig", "uncommon"), ("chick", "common"), ("cow", "uncommon"), ("pig", "common")]
    out_ids = {0, 4, 1}
    locked = {0, 4}
    frame = pg.frame_glyph()
    for i, (a, r) in enumerate(owned):
        c, rr = i % 5, 1 + i // 5
        x, y = slot(c, rr)
        st.glyph(img, frame, x, y, RARITY[r])
        st.pet(img, f"pet_{a}_{r}", c, rr, "cell", "idle", 0)
        if i in locked:
            st.glyph(img, lock_badge(), x + 11, y)
        if i in out_ids:
            st.glyph(img, tick_badge(), x, y + 11)
        if i == 0:
            st.glyph(img, pick_frame(), x, y)
    st.glyph(img, rug_glyph(), slot(5, 1)[0] + 6, 59, RARITY["legendary"])
    st.pet(img, "pet_cow_legendary", 6, 1, "panel", "idle", 3)
    st.text(img, "COW", slot(5, 3)[0] + 6, 76, hexc(RARITY["legendary"]))
    st.text(img, "+20%", slot(5, 3)[0] + 42, 76, hexc("#8ee07a"))
    st.text(img, "AWAY", slot(5, 4)[0] + 18 - cg.text_width("AWAY") // 2, 94)
    st.text(img, "7/40", slot(6, 0)[0] + 31 - cg.text_width("7/40") // 2, 22)
    for i, (a, r) in enumerate([("cow", "legendary"), ("chick", "epic"), ("pig", "rare")]):
        st.pet(img, f"pet_{a}_{r}", 1 + i, 5, "cell", "idle", 0)
    stills["pet_list"] = st.crop(img)
    from PIL import Image as PImage
    w, h = stills["pet_shop"].size
    sheet = PImage.new("RGBA", (w * 2 + 60, h * 2 + 60), (40, 52, 40, 255))
    for i, name in enumerate(["pet_shop", "pet_reveal", "pet_list", "pet_fuse"]):
        sheet.alpha_composite(stills[name].convert("RGBA"), (20 + (i % 2) * (w + 20), 20 + (i // 2) * (h + 20)))
    sheet.save(os.path.join(out, "pet_menus.png"))


if __name__ == "__main__":
    pics, _ = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(pics, sys.argv[sys.argv.index("--previews") + 1])
    print("pictures", ", ".join(pics))
