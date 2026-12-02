"""The pets menu (/pets): a sunny meadow pen behind a white picket fence, with a hanging PETS sign.

  PEN        slots cols 0-3, rows 0-2   the pet that is out with you, big (an oversized item in slot 10 over a soft
                                        glow the plugin tints in the pet's rarity colour)
  SIGN       slots cols 0-3, rows 3-4   its name, rarity and ability (written by the plugin)
  bar        slot 45 close, 46-48 your pet count
  MY PETS    slots cols 4-8, rows 0-3   a shelf of straw nests, one pet per slot; the plugin puts a frame tinted in
                                        the rarity colour behind each pet
  HATCHERY   slots cols 4-8, rows 4-5   a Farm Egg and a Golden Egg in nests with price tags, a ? sign (the odds)

Like the coop menus the window is a chest whose title draws one picture (its own font harvestmc:pets_gui, which has
the same pen-moving space characters as harvestmc:gui) and the plugin writes text onto it with the pixel fonts
harvestmc:gui_t<y> (this adds lines 76, 86, 96 and 113, with %).

Also writes the big pet items for the pen (harvestmc:pet_<animal>_big: the pet model, bigger in a slot, oversized_in_gui).

Standalone: python3 pets_gui.py <out dir> [--previews <dir>]. Original art, painted in code.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
import coop_menus as cm  # noqa: E402
from coop_gui import Image, hexc, OUT, SHADOW, WHITE, TRIM, WOOD, SIGN, HAY  # noqa: E402

X0, Y0, W, H = -4, -26, 184, 252
ASCENT = 13 - Y0
PICTURE = ""
FRAMES = ["", "", "", ""]   # the rarity frame, one per collection row
GLOW = ""
TEXT_LINES = [76, 86, 96, 113]
GRASS = [hexc("#5f9e3c"), hexc("#73b64a"), hexc("#84c656"), hexc("#97d566"), hexc("#4c8530")]
MEADOW_TOP, MEADOW_BOTTOM = hexc("#bfe9a0"), hexc("#8fcf6a")
GOLD = [hexc("#fff3b0"), hexc("#ffd84a"), hexc("#f0b323"), hexc("#b97a12")]
FARM_EGG = [hexc("#fffaf0"), hexc("#f3e6cf"), hexc("#d9c4a2"), hexc("#7fae5a"), hexc("#a77c4f")]

PEN = (7, 17, 79, 71)
SIGNBOX = (7, 71, 79, 107)
SHELF = (79, 17, 169, 89)
HATCH = (79, 89, 169, 125)


class Canvas(cm.Canvas):
    pass


def noise_fill(cv, x0, y0, x1, y1, pal, seed, flowers=0):
    r = random.Random(seed)
    for y in range(y0, y1):
        for x in range(x0, x1):
            n = r.random()
            c = pal[2]
            if n < 0.18:
                c = pal[1]
            elif n > 0.86:
                c = pal[3]
            cv.put(x, y, c)
    # little blades
    for _ in range((x1 - x0) * (y1 - y0) // 28):
        bx, by = r.randrange(x0, x1), r.randrange(y0 + 2, y1)
        cv.put(bx, by, pal[0])
        cv.put(bx, by - 1, pal[1])
    for _ in range(flowers):
        fx, fy = r.randrange(x0 + 2, x1 - 2), r.randrange(y0 + 2, y1 - 2)
        col = r.choice([hexc("#ffffff"), hexc("#ffe066"), hexc("#ff9ec7"), hexc("#c9a7ff")])
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cv.put(fx + dx, fy + dy, col)
        cv.put(fx, fy, hexc("#f2a33a"))


def picket_frame(cv):
    """The window: a white picket fence all round, meadow inside."""
    cv.rect(-1, 1, 177, 223, OUT)
    noise_fill(cv, 0, 2, 176, 222, GRASS, seed=3)
    # fence rails along the top and bottom, pickets down the sides
    for (x0, y0, x1, y1) in ((0, 2, 176, 5), (0, 219, 176, 222)):
        cv.rect(x0, y0, x1, y1, TRIM[0])
        cv.rect(x0, y1 - 1, x1, y1, TRIM[2])
    for (x0, x1) in ((0, 4), (172, 176)):
        cv.rect(x0, 2, x1, 222, TRIM[0])
        cv.rect(x1 - 1, 2, x1, 222, TRIM[2])
        for y in range(10, 220, 9):
            cv.put(x0 + 1, y, TRIM[2])
            cv.put(x0 + 2, y, TRIM[2])
    # pointed picket tops poking above the top rail
    for x in range(-2, 178, 7):
        for k in range(4):
            for dx in range(-2 + k, 3 - k):
                cv.put(x + dx, 1 - k, TRIM[0] if dx < 1 else TRIM[1])
        cv.put(x - 2, 1, OUT)
        cv.put(x + 2, 1, OUT)
        for k in range(1, 4):
            cv.put(x - 3 + k, 1 - k, OUT)
            cv.put(x + 3 - k, 1 - k, OUT)
        cv.put(x, -3, OUT)


def recess(cv, box, top, bottom, rim=None):
    x0, y0, x1, y1 = box
    cg.panel(cv, x0, y0, x1, y1, top, bottom, rim or cm.mix(top, (255, 255, 255, 255), 0.4))


def pen(cv):
    x0, y0, x1, y1 = PEN
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        c = cm.mix(MEADOW_TOP, MEADOW_BOTTOM, (y - y0) / (y1 - y0))
        cv.rect(x0 + 1, y, x1 - 1, y + 1, c)
    # a hill and clouds far away
    for x in range(x0 + 1, x1 - 1):
        hy = y0 + 22 + round(3 * math.sin((x - x0) / 9.0))
        for y in range(hy, y0 + 30):
            cv.put(x, y, cm.mix(hexc("#a8dd88"), hexc("#94cf73"), (y - hy) / 8))
    for (cx, cy, w) in ((20, y0 + 6, 9), (60, y0 + 9, 7)):
        cv.rect(cx - w, cy, cx + w, cy + 3, hexc("#ffffff"))
        cv.rect(cx - w + 3, cy - 2, cx + w - 4, cy, hexc("#ffffff"))
        cv.rect(cx - w, cy + 3, cx + w, cy + 4, hexc("#e4f2ff"))
    # the grass floor of the paddock
    noise_fill(cv, x0 + 1, y0 + 30, x1 - 1, y1 - 1, GRASS, seed=11, flowers=7)
    for x in range(x0 + 1, x1 - 1):
        cv.put(x, y0 + 30, GRASS[0])
    # a little fence along the back of the paddock
    ry = y0 + 24
    for x in range(x0 + 1, x1 - 1):
        cv.put(x, ry, hexc("#f6efe0"))
        cv.put(x, ry + 1, hexc("#d9ccb2"))
        cv.put(x, ry + 4, hexc("#f6efe0"))
        cv.put(x, ry + 5, hexc("#d9ccb2"))
    for x in range(x0 + 4, x1 - 2, 8):
        cv.rect(x, ry - 3, x + 2, ry + 7, hexc("#f6efe0"))
        cv.put(x + 1, ry - 3, hexc("#d9ccb2"))
        cv.rect(x + 1, ry - 2, x + 2, ry + 7, hexc("#d9ccb2"))
    # a little doghouse-style hutch at the back right
    hx, hy = x1 - 20, y0 + 14
    cv.rect(hx, hy + 6, hx + 15, hy + 17, OUT)
    cv.rect(hx + 1, hy + 7, hx + 14, hy + 16, hexc("#c9773b"))
    cv.rect(hx + 5, hy + 10, hx + 10, hy + 16, hexc("#3a2414"))
    for k in range(8):
        cv.rect(hx - 1 + k, hy + 6 - k, hx + 16 - k, hy + 7 - k, OUT if k == 7 else hexc("#d0302b") if k % 2 else hexc("#e8473f"))
    cv.rect(hx - 1, hy + 6, hx + 16, hy + 7, OUT)


def nest_cell(cv, sx, sy, seed):
    """A straw nest under the slot whose background corner is sx, sy."""
    r = random.Random(seed)
    cv.rect(sx, sy, sx + 18, sy + 18, OUT)
    for y in range(sy + 1, sy + 17):
        cv.rect(sx + 1, y, sx + 17, y + 1, cm.mix(hexc("#6b4425"), hexc("#8a5a32"), (y - sy) / 17))
    cv.rect(sx + 1, sy + 1, sx + 17, sy + 2, hexc("#4e2f17"))
    # straw ring at the bottom
    for x in range(sx + 1, sx + 17):
        h = 3 + r.randint(0, 2)
        for k in range(h):
            c = HAY[2] if k == 0 else HAY[1] if k < h - 1 else HAY[0]
            cv.put(x, sy + 16 - k, c)
    for _ in range(5):
        cg.straw(cv, sx + r.randrange(2, 16), sy + 13, r.uniform(-0.8, 0.8), -0.6, r.randint(2, 4), [HAY[0], HAY[1], HAY[2]])


def shelf(cv):
    x0, y0, x1, y1 = SHELF
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, WOOD, board=6, seed=21)
    for r in range(4):
        for c in range(5):
            nest_cell(cv, 79 + 18 * c, 17 + 18 * r, seed=r * 5 + c)


def big_egg(cv, cx, top, pal, golden=False, seed=0):
    """A fat egg about 14 px wide and 18 tall, centred on cx."""
    r = random.Random(seed)
    pts = {}
    h = 18
    for i in range(h):
        t = i / (h - 1)
        half = 7.2 * math.sqrt(max(0.0, 1 - (2 * t - 1.25) ** 2 / 1.6)) if t < 0.95 else 4.0
        half = max(1.5, half)
        for x in range(round(cx - half), round(cx + half) + 1):
            pts[(x, top + i)] = (x - cx) / max(1, half), t
    for (px, py) in list(pts):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (px + dx, py + dy) not in pts:
                cv.put(px + dx, py + dy, OUT)
    for (px, py), (u, t) in pts.items():
        light = -0.55 * u - 0.6 * (t - 0.3)
        c = pal[1]
        if light > 0.35:
            c = pal[0]
        elif light < -0.45:
            c = pal[2]
        cv.put(px, py, c)
    if golden:
        for (px, py), (u, t) in pts.items():
            if abs((px - cx) + (py - top) * 0.6 - 4) < 0.6 and 0.2 < t < 0.85:
                cv.put(px, py, pal[0])
        for (sx, sy) in ((cx - 9, top + 2), (cx + 8, top + 6), (cx - 7, top + 13)):
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                cv.put(sx + dx, sy + dy, hexc("#ffffff") if (dx, dy) == (0, 0) else hexc("#fff2a0"))
    else:
        spots = [(-3, 5), (2, 3), (3, 9), (-2, 11), (0, 7), (4, 14), (-4, 15)]
        for (dx, dy) in spots:
            q = (cx + dx, top + dy)
            if q in pts:
                cv.put(*q, pal[3] if r.random() < 0.6 else pal[4])
    cv.put(cx - 3, top + 4, hexc("#ffffff"))
    cv.put(cx - 4, top + 5, hexc("#ffffff"))


def hatchery(cv):
    x0, y0, x1, y1 = HATCH
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=31)
    for (bx0, bx1, golden) in ((79, 115, False), (115, 151, True)):
        if golden:
            cv.rect(bx0, y0 + 1, bx0 + 1, y1 - 1, OUT)
        cx = (bx0 + bx1) // 2
        # straw nest bowl
        for x in range(bx0 + 4, bx1 - 4):
            d = abs(x - cx) / ((bx1 - bx0 - 8) / 2)
            top = y0 + 15 + round(3 * d * d)
            for y in range(top, y0 + 22):
                cv.put(x, y, HAY[1] if (x + y) % 3 else HAY[2])
            cv.put(x, top, HAY[0])
            cv.put(x, y0 + 22, HAY[3])
        big_egg(cv, cx, y0 + 3, GOLD if golden else FARM_EGG, golden=golden, seed=bx0)
        for x in range(bx0 + 5, bx1 - 5):
            if x % 2:
                cv.put(x, y0 + 19, HAY[0])
        cm.tag(cv, cx, 111, w=32, h=11)            # the plugin writes the price at y 113
    # the ? sign in the last column
    cv.rect(151, y0 + 1, 152, y1 - 1, OUT)
    sx0, sy0, sx1, sy1 = 153, y0 + 6, 168, y0 + 24
    cv.rect(sx0 + 1, sy0 + 1, sx1 + 1, sy1 + 1, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, hexc("#5ab4ff"))
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy0 + 2, hexc("#9fd4ff"))
    cv.rect(159, sy1, 161, y1 - 3, hexc("#7a4a24"))
    cv.rect(159, sy1, 160, y1 - 3, hexc("#946033"))
    cg.text(cv, "?", 158, sy0 + 5, WHITE, hexc("#d8ecff"), bold=True)


def sign_board(cv):
    x0, y0, x1, y1 = SIGNBOX
    cv.rect(x0, y0, x1, y1, OUT)
    cg.planks_horizontal(cv, x0 + 1, y0 + 1, x1 - 1, y1 - 1, WOOD, board=6, seed=41)
    bx0, by0, bx1, by1 = x0 + 2, y0 + 2, x1 - 2, y1 - 2
    cv.rect(bx0 + 1, by0 + 1, bx1 + 1, by1 + 1, SHADOW)
    cv.rect(bx0, by0, bx1, by1, OUT)
    for y in range(by0 + 1, by1 - 1):
        cv.rect(bx0 + 1, y, bx1 - 1, y + 1, cm.mix(hexc("#5b3a22"), hexc("#4a2e1a"), (y - by0) / (by1 - by0)))
    cv.frame(bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, hexc("#7a5234"))
    for (nx, ny) in ((bx0 + 2, by0 + 2), (bx1 - 4, by0 + 2), (bx0 + 2, by1 - 4), (bx1 - 4, by1 - 4)):
        cg.nail(cv, nx, ny)


PAW = [".#.#.", "#.#.#", ".....", ".###.", "#####", ".###."]


def bar(cv):
    cm.bar(cv, 7, 79, 107, 125)
    cg.door(cv, 10, 109)
    cg.sprite(cv, PAW, {"#": hexc("#fff3d2")}, 29, 113)


def top_sign(cv):
    sx0, sy0, sx1, sy1 = 48, -14, 128, 12
    for (rx, ry) in ((sx0 + 10, sy0), (sx1 - 10, sy0)):          # ropes up out of the picture
        for y in range(Y0, ry):
            cv.put(rx, y, hexc("#8a5a2c"))
            cv.put(rx + 1, y, hexc("#5e3b1c"))
    cv.rect(sx0 + 2, sy0 + 2, sx1 + 2, sy1 + 2, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cg.planks_horizontal(cv, sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN + [hexc("#a8793e")], board=6, seed=13)
    cv.frame(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, SIGN[2])
    for (nx, ny) in ((sx0 + 3, sy0 + 3), (sx1 - 5, sy0 + 3), (sx0 + 3, sy1 - 5), (sx1 - 5, sy1 - 5)):
        cg.nail(cv, nx, ny)
    cm.centred(cv, "PETS", (sx0 + sx1) // 2, sy0 + 9, WHITE, hexc("#ffeac0"))
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, sx0 + 8, sy0 + 10)
    cg.sprite(cv, PAW, {"#": hexc("#7a4a24")}, sx1 - 13, sy0 + 10)
    # a chick on the left of the sign, a piglet on the right
    cg.sprite(cv, cm.CHICK, cm.CHICK_PAL, sx0 - 14, sy1 - 9)
    cg.sprite(cv, PIGLET, PIGLET_PAL, sx1 + 3, sy1 - 9)
    # bunting along the top rail
    for i, x in enumerate(range(6, 172, 12)):
        if sx0 - 4 < x < sx1 + 4:
            continue
        col = [hexc("#ff7aa8"), hexc("#ffd84a"), hexc("#6ec6ff"), hexc("#8ee07a")][i % 4]
        for k in range(5):
            for dx in range(k, 7 - k):
                cv.put(x + dx, 6 + k, col)
        cv.put(x + 3, 11, OUT)


PIGLET = ["..p...p..", ".pPPPPPp.", "PPPPPPPPP", "PEPPPPPEP", "PPPnnnPPP", "PPPnNnPPP", ".PPPPPPP.", "..P...P.."]
PIGLET_PAL = {"P": hexc("#f7a8be"), "p": hexc("#e57f9b"), "E": hexc("#1e1612"), "n": hexc("#e57f9b"), "N": hexc("#a8475f")}


def paint():
    cv = Canvas(H)
    picket_frame(cv)
    pen(cv)
    sign_board(cv)
    bar(cv)
    shelf(cv)
    hatchery(cv)
    cm.inventory(cv, 222)
    top_sign(cv)
    return cv.im


def padded(im, top):
    """im placed so its top lands at GUI y top in a font with ascent 0 (cells start at y 13)."""
    pad = top - 13
    out = Image((im.size[0], pad + im.size[1]))
    out.alpha_composite(im, (0, pad))
    return out


def frame_glyph():
    im = Image((18, 18))
    for y in range(18):
        for x in range(18):
            edge = min(x, y, 17 - x, 17 - y)
            if edge == 0:
                c = (90, 90, 90, 255)
            elif edge == 1:
                c = (255, 255, 255, 255) if x + y < 17 else (190, 190, 190, 255)
            elif edge == 2:
                c = (235, 235, 235, 170)
            else:
                c = (255, 255, 255, 46)
            im.data[y][x] = c
    for (x, y) in ((0, 0), (17, 0), (0, 17), (17, 17)):
        im.data[y][x] = (0, 0, 0, 0)
    return im


def glow_glyph():
    """A round rug in the rarity colour under the pet's feet and a few twinkles around it (grey shades, so the
    plugin's tint shades them). 64 x 52, its top at GUI y 19 and left edge at x 11."""
    w, h = 64, 52
    im = Image((w, h))
    cx, cy, rx, ry = 31.5, 44.0, 27.0, 6.5
    for y in range(h):
        for x in range(w):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0:
                if d > 0.78:
                    c = 70                         # dark rim
                elif d > 0.62:
                    c = 255                        # bright ring
                elif y < cy - 1:
                    c = 215
                else:
                    c = 185
                if d <= 0.62 and abs(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 - 0.3) < 0.05:
                    c = 240                        # inner ring
                im.data[y][x] = (c, c, c, 255)
    # a soft beam of light rising from the rug
    for y in range(4, int(cy - 3)):
        t = (y - 4) / (cy - 7)
        half = 6 + 15 * t
        for x in range(w):
            u = abs(x - cx) / half
            if u < 1.0:
                a = round(70 * (1 - u) * t)
                if a > 6 and im.data[y][x][3] == 0:
                    im.data[y][x] = (255, 255, 255, a)
    # twinkles (4-point stars)
    for (sx, sy, big) in ((6, 10, True), (56, 6, True), (12, 30, False), (52, 26, False), (31, 2, False), (60, 38, False)):
        pts = [(0, 0)] + ([(1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)] if big else [(1, 0), (-1, 0), (0, 1), (0, -1)])
        for dx, dy in pts:
            if 0 <= sx + dx < w and 0 <= sy + dy < h:
                v = 255 if (dx, dy) == (0, 0) or max(abs(dx), abs(dy)) == 1 else 200
                im.data[sy + dy][sx + dx] = (v, v, v, 255)
    im.data[h - 1][w - 1] = im.data[h - 1][w - 1] if im.data[h - 1][w - 1][3] else (255, 255, 255, 1)
    return im


def width_of(im):
    for x in range(im.size[0] - 1, -1, -1):
        if any(im.data[y][x][3] for y in range(im.size[1])):
            return x + 1
    return 0


def big_pets(out):
    """harvestmc:pet_<animal>_big: the pet model, 3 times its slot size, standing on the rug in the pen."""
    import pets
    for name, fn in pets.ANIMALS.items():
        m = fn()
        d = pets.display_for(m)["gui"]
        s = round(d["scale"][0] * 3.0, 3)
        ty = round(d["translation"][1] * 3.0 - 5, 3)
        model = {"parent": f"harvestmc:item/pet_{name}",
                 "display": {"gui": {"rotation": [20, 145, 0], "translation": [9, ty, 0], "scale": [s, s, s]}}}
        md = os.path.join(out, "assets/harvestmc/models/item")
        idir = os.path.join(out, "assets/harvestmc/items")
        os.makedirs(md, exist_ok=True)
        os.makedirs(idir, exist_ok=True)
        with open(os.path.join(md, f"pet_{name}_big.json"), "w") as f:
            json.dump(model, f, indent=2)
        with open(os.path.join(idir, f"pet_{name}_big.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"harvestmc:item/pet_{name}_big"}, "oversized_in_gui": True}, f, indent=2)


def write_assets(out):
    tex = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(os.path.join(tex, "text"), exist_ok=True)
    os.makedirs(fonts, exist_ok=True)
    pic = paint()
    pic.save(os.path.join(tex, "pets.png"))
    providers = [{"type": "space", "advances": {cm.SHIFT: -12, **{cm.PLUS[i]: 2 ** i for i in range(9)},
                                                **{cm.MINUS[i]: -(2 ** i) for i in range(9)}}},
                 {"type": "bitmap", "file": "harvestmc:font/gui/pets.png", "height": H, "ascent": ASCENT, "chars": [PICTURE]}]
    frame = frame_glyph()
    for r, ch in enumerate(FRAMES):
        im = padded(frame, 17 + 18 * r)
        im.save(os.path.join(tex, f"pets_frame_{r}.png"))
        providers.append({"type": "bitmap", "file": f"harvestmc:font/gui/pets_frame_{r}.png", "height": im.size[1], "ascent": 0, "chars": [ch]})
    glow = glow_glyph()
    gim = padded(glow, 19)
    gim.save(os.path.join(tex, "pets_glow.png"))
    providers.append({"type": "bitmap", "file": "harvestmc:font/gui/pets_glow.png", "height": gim.size[1], "ascent": 0, "chars": [GLOW]})
    with open(os.path.join(fonts, "pets_gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    # the text lines, with % added to the letters the coop menus have
    if "%" not in cm.FONT:
        cm.FONT["%"] = ["##  #", "## # ", "  #  ", "  #  ", " #   ", "# ## ", "#  ##"]
    if "%" not in cm.TEXT_CHARS:
        cm.TEXT_CHARS += "%"
    for y in TEXT_LINES:
        name, im, font, _ = cm.text_font("t", y)
        im.save(os.path.join(tex, "text", f"{name}.png"))
        with open(os.path.join(fonts, f"{name}.json"), "w") as f:
            json.dump(font, f, indent=2, ensure_ascii=True)
            f.write("\n")
    big_pets(out)
    return pic, {"frame": width_of(frame), "glow": width_of(glow)}


def previews(pic, out):
    os.makedirs(out, exist_ok=True)
    scale = 3
    bg = Image(((W + 24) * scale, (H + 24) * scale), (40, 52, 40, 255))
    bg.alpha_composite(pic.resize((W * scale, H * scale)), (12 * scale, 12 * scale))
    bg.save(os.path.join(out, "pets_menu.png"))


if __name__ == "__main__":
    picture, widths = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(picture, sys.argv[sys.argv.index("--previews") + 1])
    print("widths", widths, "glow left", 11)
