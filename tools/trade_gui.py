"""The trade menu (/trade <player>): a little market stall where two players swap items and coins.

  title band   a striped awning with two hanging plates: YOU and your coins (left), their name and their coins
               (right), written by the plugin with harvestmc:gui_tm5 (names, GUI y -5) and harvestmc:gui_t5 (coins)
  YOUR OFFER   slots cols 0-3, rows 0-3   a green felt table, 16 slots
  THEIR OFFER  slots cols 5-8, rows 0-3   a blue felt table
  centre post  slot 4 arrow ->, 13 + 22 the countdown card, 31 arrow <-, 40 a ? sign, 49 cancel (red X)
  coins        slots 36 +100, 37 +1K, 38 +10K, 39 take your coins back; 41-44 a tray their coins pile up in
  READY        slots 45-48 your ready button (lamp on the left), 50-53 their ready board (lamp on the right);
               the plugin writes READY? / READY! / WAITING with harvestmc:gui_t112 and lights a lamp (a glyph it
               tints) in the socket

Like the pets menu the window is a chest whose title draws one picture (its own font harvestmc:trade_gui, with the
pen-moving space characters of harvestmc:gui).

Items (harvestmc:<name>, all oversized_in_gui where they draw past their slot):
  trade_arrow_right / trade_arrow_left (+ _gold)   animated arrows for the post (gold while counting down)
  trade_count_1 .. trade_count_3                   a tall card with the number, centred between slots 13 and 22
  trade_poof_1 .. trade_poof_3                     a sparkle burst that plays in a slot when an item goes in
  trade_pile_1 .. trade_pile_4                     coin piles for the tray, bigger with more coins

Standalone: python3 trade_gui.py <out dir> [--previews <dir>]. Original art, painted in code.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coop_gui as cg  # noqa: E402
import coop_menus as cm  # noqa: E402
from coop_gui import Image, hexc, OUT, SHADOW, WHITE, TRIM, WOOD, SIGN  # noqa: E402

X0, Y0, W, H = -4, -26, 184, 252
ASCENT = 13 - Y0
PICTURE = ""
LAMP = ""
NAME_Y, COIN_Y = -5, 5                 # the plates' text lines (letter tops)
LAMPS = {"mine": (16, 115), "theirs": (160, 115)}   # socket centres
LAMP_SIZE = 16

AWN_RED = [hexc("#ec5a46"), hexc("#cc4434"), hexc("#9c2f24")]
AWN_CREAM = [hexc("#fff8ea"), hexc("#efe2c6"), hexc("#cdbb98")]
FELT_G = [hexc("#7cc66b"), hexc("#5aa84e"), hexc("#46923f"), hexc("#2f6e2e")]   # light, base, well, deep
FELT_B = [hexc("#86b4e6"), hexc("#5d90cb"), hexc("#4979b3"), hexc("#30578a")]
COIN = cm.COIN                                                                  # light, base, dark, deep
DARK = [hexc("#5d3b23"), hexc("#4a2e1a"), hexc("#3a2414"), hexc("#7a5234")]       # top, bottom, deep, rim
BRASS = [hexc("#ffe28a"), hexc("#d9a93a"), hexc("#9a6c1c")]
MINI = {  # 3 x 5 digits for the coin buttons
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
}


class Canvas(cm.Canvas):
    pass


def disc(cv, cx, cy, r, c, ring=None):
    for y in range(math.floor(cy - r - 1), math.ceil(cy + r + 2)):
        for x in range(math.floor(cx - r - 1), math.ceil(cx + r + 2)):
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            if d <= r:
                cv.put(x, y, c)
            elif ring is not None and d <= r + 1:
                cv.put(x, y, ring)


def mini(cv, s, cx, y, c):
    w = len(s) * 4 - 1
    x = cx - w // 2
    for ch in s:
        for gy, row in enumerate(MINI[ch]):
            for gx, v in enumerate(row):
                if v == "#":
                    cv.put(x + gx, y + gy, c)
        x += 4


def coin(cv, cx, cy, r=3.5):
    """A gold coin seen from the front, light top-left, with a dark rim."""
    for y in range(math.floor(cy - r - 1), math.ceil(cy + r + 1)):
        for x in range(math.floor(cx - r - 1), math.ceil(cx + r + 1)):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if d <= r - 0.6:
                c = COIN[1]
                if dx + dy < -r * 0.7:
                    c = COIN[0]
                elif dx + dy > r * 0.6:
                    c = COIN[2]
                cv.put(x, y, c)
            elif d <= r + 0.4:
                cv.put(x, y, OUT)
    cv.put(round(cx - 0.5), round(cy - 0.5), COIN[3])
    cv.put(round(cx - 0.5), round(cy + 0.5), COIN[3])


def flat_coin(cv, cx, cy, w=7):
    """A coin lying down (an edge-on ellipse), for stacks."""
    x0 = cx - w // 2
    cv.rect(x0, cy - 1, x0 + w, cy + 2, OUT)
    cv.rect(x0 + 1, cy - 2, x0 + w - 1, cy - 1, OUT)
    cv.rect(x0 + 1, cy + 2, x0 + w - 1, cy + 3, OUT)
    cv.rect(x0 + 1, cy - 1, x0 + w - 1, cy, COIN[0])
    cv.rect(x0 + 1, cy, x0 + w - 1, cy + 1, COIN[1])
    cv.rect(x0 + 1, cy + 1, x0 + w - 1, cy + 2, COIN[2])


# ---------------------------------------------------------------------------------------------------------------
def back_wall(cv):
    cv.rect(-1, -14, 177, 223, OUT)
    cg.planks_vertical(cv, 0, -13, 176, 222, WOOD, board=8, seed=5)
    # corner posts holding the awning
    for (x0, x1) in ((0, 5), (171, 176)):
        cv.rect(x0, -13, x1, 127, OUT)
        cv.rect(x0 + 1, -13, x1 - 1, 127, hexc("#8a5a32"))
        cv.rect(x0 + 1, -13, x0 + 2, 127, hexc("#ad7a45"))
        cv.rect(x1 - 2, -13, x1 - 1, 127, hexc("#5a3518"))


def awning(cv):
    """Red and cream stripes across the top with a scalloped edge."""
    stripe = 10
    for x in range(X0, X0 + W):
        k = ((x - X0) // stripe) % 2
        pal = AWN_RED if k == 0 else AWN_CREAM
        bx = (x - X0) % stripe
        for y in range(Y0, -13):
            c = pal[1]
            if bx == 0:
                c = pal[0]
            elif bx == stripe - 1:
                c = pal[2]
            if y < Y0 + 2:
                c = pal[2]
            cv.put(x, y, c)
    # the scallops: one half-disc under every stripe
    for i in range(W // stripe + 1):
        cx = X0 + i * stripe + stripe / 2
        pal = AWN_RED if i % 2 == 0 else AWN_CREAM
        for y in range(-13, -7):
            for x in range(round(cx - stripe / 2), round(cx + stripe / 2)):
                d = math.hypot(x + 0.5 - cx, (y + 0.5 + 13) * 1.15)
                if d <= stripe / 2 - 0.6:
                    cv.put(x, y, pal[1] if y < -10 else pal[2])
                elif d <= stripe / 2 + 0.4 and y >= -13:
                    cv.put(x, y, OUT)
    for x in range(X0, X0 + W):
        cv.put(x, -14, AWN_RED[2] if ((x - X0) // stripe) % 2 == 0 else AWN_CREAM[2])


def plate(cv, x0, x1):
    """A dark name board with a cream frame hanging under the awning (the plugin writes two lines on it)."""
    y0, y1 = -9, 16
    for rx in (x0 + 6, x1 - 7):                    # rings up into the scallops
        cv.rect(rx, -12, rx + 1, y0, BRASS[2])
        cv.put(rx, -12, BRASS[0])
    cv.rect(x0 + 1, y0 + 1, x1 + 1, y1 + 1, SHADOW)
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        cv.rect(x0 + 1, y, x1 - 1, y + 1, cm.mix(DARK[0], DARK[1], (y - y0) / (y1 - y0)))
    cv.frame(x0 + 1, y0 + 1, x1 - 1, y1 - 1, DARK[3])
    for (nx, ny) in ((x0 + 2, y0 + 2), (x1 - 4, y0 + 2), (x0 + 2, y1 - 4), (x1 - 4, y1 - 4)):
        cg.nail(cv, nx, ny)
    # a faint line between the name and the coins
    for x in range(x0 + 6, x1 - 6):
        if x % 2 == 0:
            cv.put(x, 3, DARK[3])


def felt_table(cv, x0, pal, seed):
    """Four rows of four slots in a felt tablecloth."""
    r = random.Random(seed)
    cv.rect(x0 - 1, 16, x0 + 73, 90, OUT)
    for y in range(17, 89):
        for x in range(x0, x0 + 72):
            cv.put(x, y, pal[1] if r.random() > 0.12 else pal[0])
    for row in range(4):
        for col in range(4):
            sx, sy = x0 + 18 * col, 17 + 18 * row
            cv.rect(sx + 1, sy + 1, sx + 17, sy + 17, pal[2])
            cv.rect(sx + 1, sy + 1, sx + 17, sy + 2, pal[3])
            cv.rect(sx + 1, sy + 1, sx + 2, sy + 17, pal[3])
            cv.rect(sx + 2, sy + 16, sx + 17, sy + 17, pal[0])
            cv.rect(sx + 16, sy + 2, sx + 17, sy + 17, pal[0])
    # stitched hem along the table's edge
    for x in range(x0 + 1, x0 + 71, 3):
        cv.put(x, 17, pal[0])
        cv.put(x, 88, pal[3])


def post(cv):
    """The centre post: arrow plaques, the countdown window, a ? sign and the cancel button."""
    cv.rect(79, 16, 97, 126, OUT)
    cg.planks_vertical(cv, 80, 17, 96, 125, [hexc("#6b4425"), hexc("#7f532e"), hexc("#94643a"), hexc("#ad7d4c"), hexc("#4e2f17")], board=8, seed=7)
    for cy in (26, 80):                           # round plaques the arrows sit on
        disc(cv, 88, cy, 7.5, DARK[2], OUT)
        for a in range(0, 360, 30):
            px, py = 88 + 6.6 * math.cos(math.radians(a)), cy + 6.6 * math.sin(math.radians(a))
            cv.put(math.floor(px), math.floor(py), DARK[3])
    # the countdown window (the number card covers it while counting)
    x0, y0, x1, y1 = 80, 37, 96, 70
    cv.rect(x0, y0, x1, y1, OUT)
    for y in range(y0 + 1, y1 - 1):
        cv.rect(x0 + 1, y, x1 - 1, y + 1, cm.mix(hexc("#2b1a0e"), hexc("#3d2614"), (y - y0) / (y1 - y0)))
    cv.frame(x0 + 1, y0 + 1, x1 - 1, y1 - 1, BRASS[2])
    # a little balance (scales) in the window
    sc = hexc("#c9a25a")
    cv.rect(87, 44, 89, 62, sc)
    cv.rect(84, 61, 92, 63, sc)
    cv.rect(82, 46, 94, 47, sc)
    for (px, py) in ((83, 47), (93, 47)):
        cv.put(px, py + 1, sc)
        cv.put(px, py + 2, sc)
        cv.rect(px - 2, py + 3, px + 3, py + 4, sc)
        cv.rect(px - 1, py + 4, px + 2, py + 5, sc)
    cv.put(88, 43, BRASS[0])
    # ? sign
    sx0, sy0, sx1, sy1 = 82, 91, 95, 105
    cv.rect(sx0 + 1, sy0 + 1, sx1 + 1, sy1 + 1, SHADOW)
    cv.rect(sx0, sy0, sx1, sy1, OUT)
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy1 - 1, hexc("#5ab4ff"))
    cv.rect(sx0 + 1, sy0 + 1, sx1 - 1, sy0 + 2, hexc("#9fd4ff"))
    cg.text(cv, "?", 86, sy0 + 3, WHITE, hexc("#d8ecff"), bold=True)
    # cancel: a red button with a white cross
    bx0, by0, bx1, by1 = 81, 109, 96, 124
    cv.rect(bx0 + 1, by0 + 1, bx1 + 1, by1 + 1, SHADOW)
    cv.rect(bx0, by0, bx1, by1, OUT)
    cv.rect(bx0 + 1, by0 + 1, bx1 - 1, by1 - 1, hexc("#d8433a"))
    cv.rect(bx0 + 1, by0 + 1, bx1 - 1, by0 + 2, hexc("#f07a6e"))
    cv.rect(bx0 + 1, by1 - 2, bx1 - 1, by1 - 1, hexc("#a02b25"))
    cg.sprite(cv, ["##...##", "###.###", ".#####.", "..###..", ".#####.", "###.###", "##...##"], {"#": hexc("#fff4ee")}, 85, 113)


def coin_buttons(cv):
    """+100, +1K, +10K and take-your-coins-back, on a cream plank strip."""
    cv.rect(6, 89, 80, 107, OUT)
    cg.planks_horizontal(cv, 7, 90, 79, 106, SIGN + [hexc("#9c7040")], board=4, seed=12)
    for c in range(4):
        sx, sy = 7 + 18 * c, 89
        x0, y0, x1, y1 = sx + 1, sy + 1, sx + 17, sy + 17
        cv.rect(x0, y0, x1, y1, OUT)
        cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, hexc("#fbefd2"))
        cv.rect(x0 + 1, y1 - 2, x1 - 1, y1 - 1, hexc("#e2c993"))
        cv.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 2, hexc("#fffaf0"))
        cx = sx + 9
        label = hexc("#6b3f1c")
        if c == 0:
            coin(cv, cx, sy + 6.5, 3.5)
            mini(cv, "100", cx, sy + 12, label)
        elif c == 1:
            for k in range(3):
                flat_coin(cv, cx, sy + 8 - 2 * k)
            mini(cv, "1K", cx, sy + 12, label)
        elif c == 2:
            for (dx, dy) in ((-4, 8), (0, 8), (4, 8), (-2, 6), (2, 6), (0, 4)):
                flat_coin(cv, cx + dx, sy + dy, 5)
            mini(cv, "10K", cx, sy + 12, label)
        else:
            coin(cv, cx - 1, sy + 9, 4.0)
            cg.sprite(cv, ["..#....", ".##....", "#######", ".##...#", "..#...#", "......#", "..####."], {"#": hexc("#e8473f")}, cx - 1, sy + 3)


def tray(cv):
    """A wooden tray their coins pile up in."""
    cv.rect(96, 89, 170, 107, OUT)
    for y in range(90, 106):
        cv.rect(97, y, 169, y + 1, cm.mix(hexc("#3b2414"), hexc("#55351d"), (y - 90) / 16))
    cv.frame(97, 90, 169, 106, hexc("#7a5234"))
    for c in range(4):
        cx, cy = 97 + 18 * c + 9, 98
        for a in range(0, 360, 20):
            px, py = cx + 5 * math.cos(math.radians(a)), cy + 3 * math.sin(math.radians(a))
            cv.put(math.floor(px), math.floor(py), hexc("#6a4628"))


def socket(cv, cx, cy):
    """A brass lamp socket with a dark bulb (the lit lamp is a glyph the plugin draws over it)."""
    disc(cv, cx, cy, 6.5, BRASS[1], OUT)
    disc(cv, cx, cy, 5.0, hexc("#2e2e33"))
    cv.put(cx - 3, cy - 3, hexc("#5b5b66"))
    cv.put(cx - 2, cy - 3, hexc("#4a4a52"))
    cv.put(cx - 3, cy - 2, hexc("#4a4a52"))
    for a in range(200, 340, 25):
        px, py = cx + 6.2 * math.cos(math.radians(a)), cy + 6.2 * math.sin(math.radians(a))
        cv.put(math.floor(px), math.floor(py), BRASS[0])


def ready_board(cv, x0, lamp):
    cv.rect(x0 - 1, 106, x0 + 73, 126, OUT)
    for y in range(107, 125):
        cv.rect(x0, y, x0 + 72, y + 1, cm.mix(DARK[0], DARK[2], (y - 107) / 18))
    cv.rect(x0, 107, x0 + 72, 108, DARK[3])
    cv.rect(x0, 124, x0 + 72, 125, hexc("#24160c"))
    socket(cv, *lamp)


def paint():
    cv = Canvas(H)
    back_wall(cv)
    felt_table(cv, 7, FELT_G, 21)
    felt_table(cv, 97, FELT_B, 22)
    post(cv)
    coin_buttons(cv)
    tray(cv)
    ready_board(cv, 7, LAMPS["mine"])
    ready_board(cv, 97, LAMPS["theirs"])
    cm.inventory(cv, 222)
    awning(cv)
    plate(cv, 1, 86)
    plate(cv, 90, 175)
    cv.put(87, -11, BRASS[0])
    cv.put(88, -11, BRASS[1])
    return cv.im


# ---------------------------------------------------------------------------------------------------------------
def lamp_glyph():
    """A glowing bulb in light greys (the plugin tints it green or amber), with a soft halo."""
    n = LAMP_SIZE
    im = Image((n, n))
    c0 = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c0, y - c0)
            if d <= 4.6:
                v = 255 if math.hypot(x - c0 + 1.5, y - c0 + 1.5) < 2.0 else 235 if d < 3.2 else 205
                im.data[y][x] = (v, v, v, 255)
            elif d <= 7.6:
                a = round(150 * (1 - (d - 4.6) / 3.0) ** 1.6)
                if a > 4:
                    im.data[y][x] = (255, 255, 255, a)
    return im


def padded(im, top):
    """im placed so its top lands at GUI y top in a font with ascent 0 (cells start at y 13)."""
    pad = top - 13
    out = Image((im.size[0], pad + im.size[1]))
    out.alpha_composite(im, (0, pad))
    return out


def title_font(y):
    """A text line above GUI y 14 (the title band): a positive ascent puts the letter tops at row y."""
    scale = 1
    cw, chh = 5 * scale + 2, 7 * scale + 2
    ascent = 14 - y
    height = max(chh, ascent)
    im = Image((cw * len(cm.TEXT_CHARS), height))
    for i, ch in enumerate(cm.TEXT_CHARS):
        g = cm.char_image(ch, scale)
        for yy in range(g.size[1]):
            for xx in range(g.size[0]):
                im.data[yy][i * cw + xx] = g.data[yy][xx]
    name = f"gui_t{y}" if y >= 0 else f"gui_tm{-y}"
    font = {"providers": [
        {"type": "space", "advances": {" ": 4 * scale + 2, cm.KERN: -2}},
        {"type": "bitmap", "file": f"harvestmc:font/gui/text/{name}.png", "ascent": ascent, "height": height, "chars": [cm.TEXT_CHARS]}]}
    return name, im, font


def width_of(im):
    for x in range(im.size[0] - 1, -1, -1):
        if any(im.data[y][x][3] for y in range(im.size[1])):
            return x + 1
    return 0


# ---------------------------------------------------------------------------------------------------------------
# Item textures
def tex(n=16):
    return Image((n, n))


def put(im, x, y, c):
    if 0 <= x < im.size[0] and 0 <= y < im.size[1] and c is not None:
        if c[3] == 255 or im.data[y][x][3] == 0:
            im.data[y][x] = c
        else:
            r, g, b, a = im.data[y][x]
            t = c[3] / 255
            im.data[y][x] = (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t), max(a, c[3]))


def outline(im, col=OUT):
    pts = {(x, y) for y in range(im.size[1]) for x in range(im.size[0]) if im.data[y][x][3] > 200}
    for (x, y) in list(pts):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in pts and 0 <= q[0] < im.size[0] and 0 <= q[1] < im.size[1] and im.data[q[1]][q[0]][3] < 200:
                im.data[q[1]][q[0]] = col


ARROW = ["......#.....", "......##....", "#########...", "##########..", "###########.", "##########..", "#########...", "......##....", "......#....."]


def arrow_frames(gold, left):
    fill = (COIN[0], COIN[1], COIN[2]) if gold else (hexc("#ffffff"), hexc("#f6efe0"), hexc("#d9ccb2"))
    frames = []
    for off in (0, 1, 2, 3, 2, 1):
        im = tex()
        for gy, row in enumerate(ARROW):
            for gx, v in enumerate(row):
                if v == "#":
                    c = fill[0] if gy < 3 else fill[1] if gy < 6 else fill[2]
                    put(im, 1 + gx + off, 3 + gy, c)
        # a little trail behind the arrow
        tail = hexc("#ffffff", 120) if not gold else hexc("#fff3b0", 150)
        for k in range(off):
            put(im, off - k - 1 + 1, 7, tail)
        outline(im)
        if left:
            im.data = [row[::-1] for row in im.data]
        frames.append(im)
    return frames


def strip(frames):
    n = frames[0].size[0]
    out = Image((n, n * len(frames)))
    for i, f in enumerate(frames):
        out.alpha_composite(f, (0, i * n))
    return out


BIG = {  # 5 x 7 digits drawn at double size on the countdown cards
    "1": ["..#..", ".##..", "#.#..", "..#..", "..#..", "..#..", "#####"],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
}
CARD = {"3": (hexc("#ef5b45"), hexc("#b8352a")), "2": (hexc("#f5a524"), hexc("#c27410")), "1": (hexc("#58c94f"), hexc("#2f8f2c"))}


def count_card(n):
    """32 x 32 (drawn at twice an item's size): a tall card 16 wide in the middle with the big number."""
    im = tex(32)
    top, bottom = CARD[n]
    x0, y0, x1, y1 = 8, 1, 24, 31
    for y in range(y0, y1):
        for x in range(x0, x1):
            corner = (x in (x0, x1 - 1)) and (y in (y0, y1 - 1))
            if corner:
                continue
            edge = x in (x0, x1 - 1) or y in (y0, y1 - 1)
            if edge:
                put(im, x, y, OUT)
            elif x in (x0 + 1, x1 - 2) or y in (y0 + 1, y1 - 2):
                put(im, x, y, BRASS[0] if y < 16 else BRASS[1])
            else:
                put(im, x, y, cm.mix(top, bottom, (y - y0) / (y1 - y0)))
    # number at double size, white with a dark outline
    pts = set()
    gx0, gy0 = 11, 9
    for gy, row in enumerate(BIG[n]):
        for gx, v in enumerate(row):
            if v == "#":
                for dx in (0, 1):
                    for dy in (0, 1):
                        pts.add((gx0 + gx * 2 + dx, gy0 + gy * 2 + dy))
    for (x, y) in pts:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (x + dx, y + dy) not in pts:
                    put(im, x + dx, y + dy, OUT)
    for (x, y) in pts:
        put(im, x, y, WHITE if y < gy0 + 7 else hexc("#ffeccc"))
    # sparkles above and below the number
    for (sx, sy) in ((12, 4), (19, 27), (20, 5), (11, 26)):
        put(im, sx, sy, WHITE)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            put(im, sx + dx, sy + dy, hexc("#ffffff", 140))
    return im


def sparkle(im, x, y, size, c):
    put(im, x, y, c)
    for k in range(1, size + 1):
        a = round(255 * (1 - (k - 1) / (size + 0.5)))
        for dx, dy in ((k, 0), (-k, 0), (0, k), (0, -k)):
            put(im, x + dx, y + dy, (c[0], c[1], c[2], a))


def poof(frame):
    """32 x 32 (drawn 1.5 times an item's size): a burst of gold sparkles and a soft cream puff."""
    im = tex(32)
    c = 15.5
    gold, white = hexc("#ffd84a"), hexc("#ffffff")
    if frame == 1:
        for y in range(32):
            for x in range(32):
                d = math.hypot(x - c, y - c)
                if d < 5.5:
                    put(im, x, y, hexc("#fff6d0", round(230 * (1 - d / 5.5) + 25)))
        sparkle(im, 15, 15, 6, white)
        sparkle(im, 16, 16, 3, gold)
    elif frame == 2:
        for y in range(32):
            for x in range(32):
                d = math.hypot(x - c, y - c)
                if 5 < d < 10:
                    put(im, x, y, hexc("#fff3c8", round(140 * (1 - abs(d - 7.5) / 2.5))))
        for i in range(8):
            a = math.radians(i * 45 + 22)
            sparkle(im, round(c + 9 * math.cos(a)), round(c + 9 * math.sin(a)), 2 if i % 2 else 3, gold if i % 2 else white)
        sparkle(im, 15, 15, 2, white)
    else:
        for y in range(32):
            for x in range(32):
                d = math.hypot(x - c, y - c)
                if 10 < d < 14:
                    put(im, x, y, hexc("#fff3c8", round(60 * (1 - abs(d - 12) / 2))))
        for i in range(8):
            a = math.radians(i * 45)
            sparkle(im, round(c + 13 * math.cos(a)), round(c + 13 * math.sin(a)), 1 if i % 2 else 2, gold if i % 2 else hexc("#fff8e0"))
    return im


def pile(level):
    """Coin piles for the tray: 1 a few coins ... 4 a heap with a gem."""
    im = tex()

    def round_coin(cx, cy):
        for y in range(16):
            for x in range(16):
                dx, dy = x + 0.5 - cx, y + 0.5 - cy
                d = (dx * dx + dy * dy) ** 0.5
                if d <= 2.4:
                    put(im, x, y, COIN[0] if dx + dy < -1.4 else COIN[2] if dx + dy > 1.6 else COIN[1])
                elif d <= 3.3:
                    put(im, x, y, OUT)

    rows = {1: [2, 1], 2: [3, 2, 1], 3: [4, 3, 2, 1], 4: [4, 4, 3, 2, 1]}[level]
    spots = []
    for i, n in enumerate(rows):
        y = 12.5 - i * 2.6
        for k in range(n):
            spots.append((8 + (k - (n - 1) / 2) * 3.6, y))
    for (x, y) in sorted(spots, key=lambda p: p[1]):
        round_coin(x, y)
    if level >= 3:
        sparkle(im, 13, 3, 2, WHITE)
    if level == 4:
        for (x, y, c) in ((3, 4, hexc("#5fd1ff")), (4, 4, hexc("#bff0ff")), (3, 5, hexc("#2a8fc4")), (4, 5, hexc("#5fd1ff"))):
            put(im, x, y, c)
    return im


def write_items(out):
    tdir = os.path.join(out, "assets/harvestmc/textures/item/trade")
    mdir = os.path.join(out, "assets/harvestmc/models/item")
    idir = os.path.join(out, "assets/harvestmc/items")
    for d in (tdir, mdir, idir):
        os.makedirs(d, exist_ok=True)
    sheet = {}

    def item(name, image, display=None, oversized=False, frametime=None):
        image.save(os.path.join(tdir, f"{name}.png"))
        if frametime:
            with open(os.path.join(tdir, f"{name}.png.mcmeta"), "w") as f:
                json.dump({"animation": {"frametime": frametime}}, f)
        model = {"parent": "minecraft:item/generated", "textures": {"layer0": f"harvestmc:item/trade/{name}"}}
        if display:
            model["display"] = {"gui": display}
        with open(os.path.join(mdir, f"{name}.json"), "w") as f:
            json.dump(model, f, indent=2)
        definition = {"model": {"type": "minecraft:model", "model": f"harvestmc:item/{name}"}}
        if oversized:
            definition["oversized_in_gui"] = True
        with open(os.path.join(idir, f"{name}.json"), "w") as f:
            json.dump(definition, f, indent=2)
        sheet[name] = image

    for gold in (False, True):
        for left in (False, True):
            name = "trade_arrow_" + ("left" if left else "right") + ("_gold" if gold else "")
            frames = arrow_frames(gold, left)
            item(name, strip(frames), frametime=1 if gold else 2)
            sheet[name] = frames[0]
    for n in ("1", "2", "3"):
        item(f"trade_count_{n}", count_card(n), {"rotation": [0, 0, 0], "translation": [0, -9, 0], "scale": [2, 2, 2]}, oversized=True)
    for f in (1, 2, 3):
        item(f"trade_poof_{f}", poof(f), {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1.5, 1.5, 1.5]}, oversized=True)
    for level in (1, 2, 3, 4):
        item(f"trade_pile_{level}", pile(level))
    return sheet


def write_assets(out):
    tex_dir = os.path.join(out, "assets/harvestmc/textures/font/gui")
    fonts = os.path.join(out, "assets/harvestmc/font")
    os.makedirs(os.path.join(tex_dir, "text"), exist_ok=True)
    os.makedirs(fonts, exist_ok=True)
    pic = paint()
    pic.save(os.path.join(tex_dir, "trade.png"))
    providers = [{"type": "space", "advances": {cm.SHIFT: -12, **{cm.PLUS[i]: 2 ** i for i in range(9)},
                                                **{cm.MINUS[i]: -(2 ** i) for i in range(9)}}},
                 {"type": "bitmap", "file": "harvestmc:font/gui/trade.png", "height": H, "ascent": ASCENT, "chars": [PICTURE]}]
    lamp = lamp_glyph()
    lim = padded(lamp, LAMPS["mine"][1] - LAMP_SIZE // 2)
    lim.save(os.path.join(tex_dir, "trade_lamp.png"))
    providers.append({"type": "bitmap", "file": "harvestmc:font/gui/trade_lamp.png", "height": lim.size[1], "ascent": 0, "chars": [LAMP]})
    with open(os.path.join(fonts, "trade_gui.json"), "w") as f:
        json.dump({"providers": providers}, f, indent=2, ensure_ascii=True)
        f.write("\n")
    if "%" not in cm.FONT:
        cm.FONT["%"] = ["##  #", "## # ", "  #  ", "  #  ", " #   ", "# ## ", "#  ##"]
    if "%" not in cm.TEXT_CHARS:
        cm.TEXT_CHARS += "%"
    for y in (NAME_Y, COIN_Y):
        name, im, font = title_font(y)
        im.save(os.path.join(tex_dir, "text", f"{name}.png"))
        with open(os.path.join(fonts, f"{name}.json"), "w") as f:
            json.dump(font, f, indent=2, ensure_ascii=True)
            f.write("\n")
    sheet = write_items(out)
    return pic, sheet, {"lamp": width_of(lamp), "lamp-x": {k: v[0] - LAMP_SIZE // 2 for k, v in LAMPS.items()}}


def previews(pic, sheet, out):
    os.makedirs(out, exist_ok=True)
    scale = 3
    bg = Image(((W + 24) * scale, (H + 24) * scale), (40, 52, 40, 255))
    bg.alpha_composite(pic.resize((W * scale, H * scale)), (12 * scale, 12 * scale))
    bg.save(os.path.join(out, "trade_menu.png"))
    names = list(sheet)
    cell = 40
    im = Image((cell * len(names) * 2, cell * 2), (60, 60, 70, 255))
    for i, n in enumerate(names):
        s = sheet[n]
        k = (cell * 2 - 8) // s.size[0]
        im.alpha_composite(s.resize((s.size[0] * k, s.size[1] * k)), (i * cell * 2 + 4, 4))
    im.save(os.path.join(out, "trade_items.png"))


if __name__ == "__main__":
    picture, items, info = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(picture, items, sys.argv[sys.argv.index("--previews") + 1])
    print(info)
