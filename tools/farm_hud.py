"""Farm HUD in the top-left corner, the pause menu, and no hearts/hunger/armour bars.

HUD: a portrait frame (the plugin puts the player's own skin face in it), a plank sign with three rows (name, farm,
money) and a little hanging tag for the season. It is drawn in the style of the logo sign: warm planks, a gold rim,
leaves and wheat.

How it gets to the corner: the plugin sends one boss bar per player, right after the logo bar, whose title is this
panel (glyphs of the harvestmc:farmhud fonts). A boss bar title is always centred, so a small change to the GUI text
shader moves it. Every HUD glyph is coloured #01KKRR (its shadow #02KKRR):
  KK = how many boss bars are drawn above the HUD bar (each one is 19 GUI px lower), and
  RR = the role: 0 art, 1 the player head, 2.. text colours (the shader swaps in the real colour, see PALETTE).
The plugin also parks the whole panel PARK px to the left of the bar, so a client without the shader (another game
version) never sees it; the shader adds PARK back. The head is an 8x8 player-head text object, scaled x4 here.

Positions below are GUI px from the top-left corner of the screen, as the shader leaves them. A glyph's top is
drawn at 3 + 7 - ascent (the first boss bar title is drawn at y 3).

Hotbar: chunky wooden slot boxes and a vine selection ring (vanilla sprites re-skinned) and, from the same HUD bar,
one decoration glyph pinned to the bottom of the screen: a grassy rail with a strip of water along the top of the
hotbar, a mossy planter of tulips in the middle, end posts, cherry trees, bees, a berry bush, a little wagon, a
vine-covered offhand box (F) and a chest (E) (farm_hotbar.py). No experience or locator bar.

Pause menu: grass-topped plank buttons, a light warm tint, and no title (the logo boss bar stays at the top). Instead
the "Game Menu" title (lang menu.game) is a row of decoration glyphs that the shader pins to the bottom of the screen:
hay bales and chicks in the left corner, a fence, sunflowers and a bunny in the right one, and a meadow along the
bottom edge.

Bottom pinning: glyphs drawn far below the screen (design y 4000..6000) are moved to the bottom edge, design y 5000 =
the screen bottom; design x below 3000 counts from the left edge, 3000..5000 from the centre (4000) and 5000 and up
from the right edge (8000). HUD glyphs use the HUD's design x (after PARK); the pause menu's (plain white) glyphs
are counted from the title's centre + 4000.

Standalone: python3 farm_hud.py <out dir> [--previews <dir> --ascii <vanilla ascii.png>]. Writes assets, fonts,
shaders (overlays hud_75 for 1.21.11, hud_88 for 26.2 and hud_97 for 26.3) and merges pack.mcmeta,
assets/minecraft/font/default.json and the lang files already in <out dir>. Original art, painted in code; needs
Pillow.
"""
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import farm_decor  # noqa: E402
import farm_hotbar  # noqa: E402

PARK = 8192
ROW_TOP = 3 + 7                       # glyph top = ROW_TOP - ascent

# layout (GUI px)
FRAME_XY = (2, 2)
FRAME = 40
HEAD_XY = (6, 6)                      # 8x8 head drawn x4 -> 32x32
BOARD_X = 34                          # board body starts under the frame
BOARD_TOP, BOARD_H = 5, 35            # band rows 5..39
TEXT_X = 46
ICON_TEXT_X = 57                      # text after a row icon
ROWS = {"name": 9, "farm": 19, "money": 29, "season": 44}      # glyph tops of the text rows
ICON_ROWS = {"farm": 18, "money": 28, "season": 43}            # 9x9 icons
TAG_X = 40
TAG_TOP, TAG_H = 41, 13               # band rows 41..53
PIECE_TOP = 0                         # board pieces are 46 tall from y 0 (room for leaves)
PIECE_H = 46
TAG_PIECE_TOP, TAG_PIECE_H = 38, 18
END_W = 22                            # board end piece: 8 px of plank end + leaves
TILES = (1, 2, 4, 8, 16, 32, 64)

# glyphs (harvestmc:farmhud)
G_FRAME = ""
G_END = ""
G_TAG_L, G_TAG_R = "", ""
G_BOARD = {w: chr(0xE010 + i) for i, w in enumerate(TILES)}
G_TAG = {w: chr(0xE020 + i) for i, w in enumerate(TILES)}
ICONS = ("barn", "coin", "spring", "summer", "autumn", "winter")
G_ICON = {row: {name: chr(base + i) for i, name in enumerate(ICONS)}
          for row, base in (("farm", 0xE030), ("money", 0xE040), ("season", 0xE050))}
G_SPACE = {}
for i in range(14):                   # 1, 2, 4 ... 8192 and their negatives
    G_SPACE[1 << i] = chr(0xE100 + i)
    G_SPACE[-(1 << i)] = chr(0xE120 + i)

# text colours by role (shader palette). 0 art, 1 head
PALETTE = {2: "#FFD84A", 3: "#FBE8C6", 4: "#B4F07A", 5: "#FFA8D2", 6: "#FFD23F", 7: "#FF9F45", 8: "#A9DEFF",
           9: "#E9CFA6"}
SHADOW = "#3A1B0A"
HEAD_SCALE = 4

# bottom pinning (see the top of this file)
BOTTOM = 5000
G_HOTBAR = "\ue060"                  # harvestmc:farmhud, design x HOTBAR_LX
HOTBAR_LX = 4000 - farm_hotbar.DECO_W // 2
# pause menu (minecraft:default, lang key menu.game; its title is drawn at y PAUSE_TITLE_Y, centred)
PAUSE_TITLE_Y = 40
G_MEADOW, G_SCENE_L, G_SCENE_R = "\ue400", "\ue401", "\ue402"
G_MENU_SPACE = {}
for i in range(14):
    G_MENU_SPACE[1 << i] = chr(0xE410 + i)
    G_MENU_SPACE[-(1 << i)] = chr(0xE430 + i)
MEADOW_TILES = 23                     # 23 x 128 px from the left edge (design x stays under 3000)
OLD_TITLE = "\ue3f4\ue3f5\ue3f6\ue3f7\ue3f8"   # the old logo title, removed from minecraft:default


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


OUT = hexc("#2b130c")
PLANK = {"hi": hexc("#e0a052"), "light": hexc("#c27a3a"), "base": hexc("#a2602b"), "grain": hexc("#8a4d22"),
         "dark": hexc("#6e3a18"), "seam": hexc("#45200d")}
TAGW = {"hi": hexc("#f0c27a"), "light": hexc("#d9a05a"), "base": hexc("#c08445"), "grain": hexc("#a86f36"),
        "dark": hexc("#7a4a1f")}
RIM = [hexc("#7a3a12"), hexc("#b8651f"), hexc("#e59a36"), hexc("#ffc95a"), hexc("#fff0a8")]
LEAF = [hexc("#1d4a17"), hexc("#2f7a24"), hexc("#46a332"), hexc("#6cc84a"), hexc("#9ae36a")]
WHEAT = [hexc("#7a4a0e"), hexc("#c98a1e"), hexc("#f2bf3a"), hexc("#ffe27a")]
ROPE = [hexc("#5a3a16"), hexc("#a77a3e"), hexc("#d6ae6a")]
INSIDE = hexc("#2a150b")
INVISIBLE = (255, 255, 255, 1)        # keeps a glyph's advance at its full cell width


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.px = self.im.load()

    def put(self, x, y, c):
        if c is None or not (0 <= x < self.w and 0 <= y < self.h):
            return
        if c[3] >= 255 or self.px[x, y][3] == 0:
            self.px[x, y] = c
            return
        r, g, b, a = self.px[x, y]
        t = c[3] / 255
        self.px[x, y] = (round(r + (c[0] - r) * t), round(g + (c[1] - g) * t), round(b + (c[2] - b) * t),
                         max(a, c[3]))

    def get(self, x, y):
        return self.px[x, y] if 0 <= x < self.w and 0 <= y < self.h else (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1):
            for x in range(x0, x1):
                self.put(x, y, c)

    def shadow(self, alpha=80):
        """A 1 px drop shadow down-right of everything painted so far."""
        solid = {(x, y) for y in range(self.h) for x in range(self.w) if self.px[x, y][3] > 8}
        for (x, y) in solid:
            for dx, dy in ((1, 1), (0, 1)):
                q = (x + dx, y + dy)
                if q not in solid and 0 <= q[0] < self.w and 0 <= q[1] < self.h and self.px[q][3] < alpha:
                    self.px[q] = (20, 8, 2, alpha)

    def pin_width(self):
        if self.px[self.w - 1, 0][3] == 0:
            self.px[self.w - 1, 0] = INVISIBLE


# ---------------------------------------------------------------------------------------------------------------
# Board
def plank_row(r, h, wood):
    """Colour of row r (0..h-1) of the board band: outline, three planks with seams, light top edges."""
    if r == 0 or r == h - 1:
        return OUT
    seams = (12, 23)
    if r in seams:
        return PLANK["seam"]
    starts = (1, 13, 24)
    start = max(s for s in starts if s <= r)
    k = r - start
    end = min([s for s in seams if s > r] + [h - 1])
    if k == 0:
        return wood["hi"]
    if k == 1:
        return wood["light"]
    if r == end - 1:
        return wood["dark"]
    if k in (4, 7):
        return wood["grain"]
    return wood["base"]


def board_tile(w):
    cv = Canvas(w, PIECE_H)
    for x in range(w):
        for r in range(BOARD_H):
            cv.put(x, BOARD_TOP - PIECE_TOP + r, plank_row(r, BOARD_H, PLANK))
        cv.put(x, BOARD_TOP - PIECE_TOP + BOARD_H, (20, 8, 2, 80))       # shadow under the board
    return cv


LEAF_ART = ["....oooo.",
            "..ooLLLGo",
            ".oLLLGGGo",
            "oLLGGGGDo",
            "oGGGGDDo.",
            ".oDDDoo..",
            "..ooo...."]
EAR_ART = ["..y..",
           ".ywy.",
           "ywWwy",
           "yWyWy",
           "ywWwy",
           "yWyWy",
           "ywWwy",
           "yWyWy",
           ".yWy.",
           "..s..",
           "..s..",
           "..s..",
           "..s..",
           "..s.."]
ART_COLOURS = {"o": LEAF[0], "D": LEAF[1], "G": LEAF[2], "L": LEAF[3], "y": WHEAT[0], "W": WHEAT[1],
               "w": WHEAT[3], "s": hexc("#b07a26")}


def sprite(art, flip_x=False, flip_y=False, turn=0):
    im = Image.new("RGBA", (len(art[0]), len(art)), (0, 0, 0, 0))
    for y, row in enumerate(art):
        for x, ch in enumerate(row):
            if ch in ART_COLOURS:
                im.putpixel((x, y), ART_COLOURS[ch])
    if flip_x:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if flip_y:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    if turn:
        im = im.rotate(turn, expand=True)
    return im


def stamp(cv, im, x, y):
    for j in range(im.height):
        for i in range(im.width):
            c = im.getpixel((i, j))
            if c[3]:
                cv.put(x + i, y + j, c)


def ear(cv, x, y, lean):
    """A wheat ear whose stalk ends at (x, y), leaning right by one pixel every 3/lean rows."""
    im = sprite(EAR_ART)
    for j in range(im.height):
        for i in range(im.width):
            c = im.getpixel((i, j))
            if c[3]:
                up = im.height - j
                cv.put(x + i - 2 + (lean * up) // 3, y - up, c)


def board_end():
    """The right end of the board (rounded, nails, end grain) with leaves and a wheat sprig over it."""
    cv = Canvas(END_W, PIECE_H)
    y0 = BOARD_TOP - PIECE_TOP
    for x in range(8):
        for r in range(BOARD_H):
            c = plank_row(r, BOARD_H, PLANK)
            if x == 7:
                c = OUT
            elif x == 6 and r not in (0, BOARD_H - 1):
                c = PLANK["dark"] if c != PLANK["seam"] else c
            cv.put(x, y0 + r, c)
        cv.put(x, y0 + BOARD_H, (20, 8, 2, 80))
    for r in (0, BOARD_H - 1):            # rounded corners
        cv.px[7, y0 + r] = (0, 0, 0, 0)
    cv.px[6, y0] = OUT
    cv.px[6, y0 + BOARD_H - 1] = OUT
    cv.put(7, y0 + 1, OUT)
    cv.put(7, y0 + BOARD_H - 2, OUT)
    for ny in (6, 17, 28):                # nails
        cv.put(3, y0 + ny, hexc("#3b2a22"))
        cv.put(3, y0 + ny - 1, hexc("#c9b8a6"))
    # wheat behind, leaves in front, like the ends of the logo sign
    ear(cv, 11, 16, 1)
    ear(cv, 15, 22, 2)
    ear(cv, 9, 37, 1)
    stamp(cv, sprite(LEAF_ART), 6, 2)
    stamp(cv, sprite(LEAF_ART, flip_y=True), 9, 9)
    stamp(cv, sprite(LEAF_ART, flip_x=True), 2, 0)
    stamp(cv, sprite(LEAF_ART), 8, 30)
    stamp(cv, sprite(LEAF_ART, flip_y=True), 10, 36)
    stamp(cv, sprite(LEAF_ART, flip_x=True, flip_y=True), 3, 37)
    cv.shadow(70)
    cv.pin_width()
    return cv


# ---------------------------------------------------------------------------------------------------------------
# Portrait frame
def frame():
    cv = Canvas(FRAME + 1, FRAME + 1)
    n = FRAME
    for y in range(n):
        for x in range(n):
            ring = min(x, y, n - 1 - x, n - 1 - y)
            corner = min(x, n - 1 - x) + min(y, n - 1 - y)
            if corner < 2:
                continue
            if ring == 0 or corner == 2:
                c = OUT
            elif ring <= 3:
                lit = (x + y) < n - 1                 # top-left half catches the light
                c = [RIM[3], RIM[2], RIM[1]][ring - 1] if lit else [RIM[2], RIM[1], RIM[0]][ring - 1]
                if ring == 1 and lit and (x < 6 or y < 6):
                    c = RIM[4]
            elif ring == 4 and False:
                c = OUT
            else:
                continue                          # see-through: the head fills it, drawn before or after the frame
            cv.put(x, y, c)
    # little rivets in the rim
    for (x, y) in ((2, 2), (n - 3, 2), (2, n - 3), (n - 3, n - 3)):
        cv.put(x, y, RIM[4])
    # a leaf sprig on the bottom-left corner and wheat on the top-left
    stamp(cv, sprite(LEAF_ART, flip_x=True, flip_y=True), 0, n - 9)
    stamp(cv, sprite(LEAF_ART, flip_y=True), 5, n - 6)
    cv.shadow(80)
    cv.pin_width()
    return cv


# ---------------------------------------------------------------------------------------------------------------
# Season tag
def tag_row(r):
    if r == 0 or r == TAG_H - 1:
        return OUT
    if r == 1:
        return TAGW["hi"]
    if r == 2:
        return TAGW["light"]
    if r == TAG_H - 2:
        return TAGW["dark"]
    if r in (6, 9):
        return TAGW["grain"]
    return TAGW["base"]


def tag_tile(w):
    cv = Canvas(w, TAG_PIECE_H)
    for x in range(w):
        for r in range(TAG_H):
            cv.put(x, TAG_TOP - TAG_PIECE_TOP + r, tag_row(r))
        cv.put(x, TAG_TOP - TAG_PIECE_TOP + TAG_H, (20, 8, 2, 80))
    return cv


def tag_cap(right):
    w = 6
    cv = Canvas(w, TAG_PIECE_H)
    y0 = TAG_TOP - TAG_PIECE_TOP
    for i in range(w):
        x = w - 1 - i if right else i            # i = distance from the outer edge
        for r in range(TAG_H):
            c = tag_row(r)
            if i == 0:
                c = OUT if 1 <= r <= TAG_H - 2 else None
            elif i == 1 and r in (0, TAG_H - 1):
                c = None
            elif i == 1 and r in (1, TAG_H - 2):
                c = OUT
            cv.put(x, y0 + r, c)
        if i > 0:
            cv.put(x, y0 + TAG_H, (20, 8, 2, 80))
    # rope from the board down to the tag, and its knot
    rx = 3 if not right else w - 4
    for y in range(0, y0 + 2):
        cv.put(rx, y, ROPE[1] if y % 2 else ROPE[2])
        cv.put(rx + 1, y, ROPE[0])
    cv.put(rx, y0 + 2, ROPE[2])
    cv.put(rx + 1, y0 + 2, ROPE[1])
    cv.put(rx, y0 + 3, ROPE[0])
    cv.pin_width()
    return cv


# ---------------------------------------------------------------------------------------------------------------
# Icons (9x9)
def icon(name):
    cv = Canvas(10, 10)
    P = cv.put
    if name == "barn":
        red, red2, white, roof, dark = hexc("#d8473a"), hexc("#a8302a"), hexc("#fff4e6"), hexc("#7a2a22"), OUT
        rows = ["    d    ", "   dRd   ", "  dRRRd  ", " dRRRRRd ", "dRwRRRwRd", " dRwwwRd ", " dRwdwRd ",
                " dRwdwRd ", " ddddddd "]
        cmap = {"d": dark, "R": red, "w": white}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
        for x in range(2, 7):
            P(x, 3 if x in (3, 4, 5) else 4, roof if x != 4 else red2)
        P(4, 2, roof)
    elif name == "coin":
        o, d, b, l, h = hexc("#6a3d08"), hexc("#c98a1a"), hexc("#f2b631"), hexc("#ffd960"), hexc("#fff4b8")
        rows = ["  ooooo  ", " oddddlo ", "odbbbbllo", "odbllblho", "odbllbbho", "odbllbbho", "odbbbbblo",
                " oddddbo ", "  ooooo  "]
        cmap = {"o": o, "d": d, "b": b, "l": l, "h": h}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
    elif name == "spring":
        p, p2, pd, c = hexc("#ffb3d6"), hexc("#ff86bd"), hexc("#b0406f"), hexc("#ffe066")
        rows = ["   ddd   ", "  dPPPd  ", " ddPpPdd ", "dPPdCdPPd", "dPpCCCpPd", " ddPCPdd ", " dPpdpPd ",
                " dPPdPPd ", "  dd dd  "]
        cmap = {"d": pd, "P": p, "p": p2, "C": c}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
    elif name == "summer":
        o, y1, y2, y3 = hexc("#a8560c"), hexc("#ffb21f"), hexc("#ffd84a"), hexc("#fff3a6")
        rows = ["    r    ", " r     r ", "   ooo   ", "  oyYyo  ", "r oYWYo r", "  oyYyo  ", "   ooo   ",
                " r     r ", "    r    "]
        cmap = {"o": o, "y": y1, "Y": y2, "W": y3, "r": y1}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
    elif name == "autumn":
        d, o, o2, r, st = hexc("#7a2c0c"), hexc("#ff8a2a"), hexc("#ffb347"), hexc("#d9531e"), hexc("#6b3a14")
        rows = ["    d    ", "   dod   ", " d dOd d ", "dodoOodod", " dooOood ", "  dOOOd  ", "   dsd   ",
                "    s    ", "    s    "]
        cmap = {"d": d, "o": o, "O": o2, "s": st}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
        P(4, 3, r)
    elif name == "winter":
        w, b, d = hexc("#ffffff"), hexc("#a9deff"), hexc("#3d6f9e")
        rows = ["    w    ", "  w b w  ", "   bwb   ", " w  b  w ", "wbbbwbbbw", " w  b  w ", "   bwb   ",
                "  w b w  ", "    w    "]
        cmap = {"w": w, "b": b}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in cmap:
                    P(x, y, cmap[ch])
        # dark outline so it reads on light wood
        solid = {(x, y) for y in range(9) for x in range(9) if cv.px[x, y][3]}
        for (x, y) in list(solid):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in solid and 0 <= q[0] < 9 and 0 <= q[1] < 9 and cv.px[q][3] == 0:
                    cv.px[q] = d
    cv.shadow(70)
    return cv


def icon_sheet():
    sheet = Image.new("RGBA", (10 * len(ICONS), 10), (0, 0, 0, 0))
    for i, name in enumerate(ICONS):
        cv = icon(name)
        cv.pin_width()
        sheet.alpha_composite(cv.im, (10 * i, 0))
    return sheet


# ---------------------------------------------------------------------------------------------------------------
# Pause menu
def button(kind):
    return farm_decor.button(kind)


def menu_background():
    """In-game menu backdrop (tiled over the blurred world): a light warm tint, lighter than vanilla's 25% black."""
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = im.load()
    for y in range(16):
        for x in range(16):
            n = ((x * 7 + y * 13) % 5) - 2
            px[x, y] = (40 + n, 22 + n, 10, 48)
    return im


def clear(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


# ---------------------------------------------------------------------------------------------------------------
# Shaders
GLSL_HUD = """
// HarvestMC farm HUD (tools/farm_hud.py). The HUD boss bar's glyphs are coloured #01KKRR (their shadows #02KKRR):
// KK = boss bars drawn above the HUD bar (19 px each), RR = role: 0 art, 1 the player head (8x8, drawn x%(scale)d),
// 2+ a text colour. The plugin parks the HUD %(park)d px left of the bar; it is moved back to the top-left here.
// Glyphs drawn far below (design y 4000..6000) are pinned to the bottom edge instead (hm_anchor): the hotbar
// decoration, and the pause menu's white title glyphs. The logo bar's title is #FFFEFn (n = which logo size): on a
// narrow screen it slides right (and only if it still doesn't fit, shrinks) so it never sits under the HUD.
const vec3 HM_PALETTE[%(n)d] = vec3[](%(palette)s);
const vec3 HM_SHADOW = %(shadow)s;
const float HM_LOGO_W[%(logos)d] = float[](%(logo_w)s);

// design y %(bottom)d = the screen bottom; x below 3000 from the left edge, 3000..5000 from the centre (4000),
// 5000 and up from the right edge (8000)
vec2 hm_anchor(vec2 d, float width, float height, float halfWidth) {
    float x = d.x < 3000.0 ? d.x : (d.x < 5000.0 ? halfWidth + d.x - 4000.0 : width - 8000.0 + d.x);
    return vec2(x, d.y - %(bottom)d.0 + height);
}

void hm_hud(inout vec4 pos, inout vec4 color, vec2 uv) {
    ivec3 c = ivec3(round(color.rgb * 255.0));
    bool logo = c.r == 255 && c.g == 254 && c.b >= 240 && c.b < 240 + %(logos)d;
    bool white = c.r == 255 && c.g == 255 && c.b == 255;
    bool marked = (c.r == 1 || c.r == 2) && c.g <= 31 && c.b < %(n)d;
    if (!logo && !white && !marked) return;
    float sx = ProjMat[0][0];
    float sy = ProjMat[1][1];
    if (sx <= 0.0 || sy >= 0.0 || ProjMat[2][3] != 0.0) return;
    vec2 v = vec2((pos.x / pos.w + 1.0) / sx, (pos.y / pos.w - 1.0) / sy);
    float width = ceil(2.0 / sx - 0.01);
    float height = ceil(-2.0 / sy - 0.01);
    float halfWidth = floor(width * 0.5);
    if (logo) {
        float w = HM_LOGO_W[c.b - 240];
        float s = clamp((2.0 * halfWidth - %(reserve)d.0 - 2.0) / w, 0.4, 1.0);
        float x = max(halfWidth, %(reserve)d.0 + w * s * 0.5);
        v = vec2(x + (v.x - halfWidth) * s, v.y * s);
        color = vec4(1.0, 1.0, 1.0, color.a);
    } else if (white) {
        if (v.y < 3000.0) return;
        v = hm_anchor(vec2(v.x - halfWidth + 4000.0, v.y), width, height, halfWidth);
    } else {
        vec2 d = vec2(v.x + %(park)d.0 - halfWidth, v.y - 19.0 * float(c.g));
        if (d.y >= 3000.0) {
            v = hm_anchor(d, width, height, halfWidth);
        } else {
            if (v.x > -%(guard)d.0) return;
            v = d;
            if (c.r == 1 && c.b == 1) {
                // which corner of the 8x8 head this is, from where it sits (not its UVs, which change between
                // versions), then the head is redrawn %(scale)dx as big inside the frame
                vec2 f = clamp(floor((d - vec2(%(hx)d.0, %(hy)d.0)) / 8.0 + 0.5), 0.0, 1.0);
                v = vec2(%(tx)d.0, %(ty)d.0) + %(scale)d.0 * 8.0 * f;
            }
        }
        color = vec4(c.r == 2 ? HM_SHADOW : HM_PALETTE[c.b], color.a);
    }
    pos.xy = vec2(v.x * sx - 1.0, v.y * sy + 1.0) * pos.w;
}
"""
LOGO_W = (145, 193, 241, 257, 321, 385)   # the 36, 48, 60, 64, 80 and 96 px logos (harvestmc:logo), title #FFFEF0..5
HUD_RESERVE = 172                         # px the logo keeps clear of on the left


def vec3(h):
    r, g, b, _ = hexc(h)
    return "vec3(%.4f, %.4f, %.4f)" % (r / 255, g / 255, b / 255)


def glsl_hud():
    n = max(PALETTE) + 1
    pal = [vec3("#FFFFFF")] * n
    for k, v in PALETTE.items():
        pal[k] = vec3(v)
    # the head glyph's top-left is at (its cursor, 2); the plugin puts the cursor at HEAD_XY[0]
    return GLSL_HUD % {"n": n, "palette": ", ".join(pal), "shadow": vec3(SHADOW), "park": PARK,
                       "guard": PARK // 4, "scale": HEAD_SCALE, "hx": HEAD_XY[0], "hy": 2,
                       "tx": HEAD_XY[0], "ty": HEAD_XY[1],
                       "logos": len(LOGO_W), "logo_w": ", ".join("%d.0" % w for w in LOGO_W),
                       "reserve": HUD_RESERVE, "bottom": BOTTOM}


SHADER_75 = """#version 330

#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV2;

uniform sampler2D Sampler2;

out float sphericalVertexDistance;
out float cylindricalVertexDistance;
out vec4 vertexColor;
out vec2 texCoord0;
%(hud)s
void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);
    vec4 color = Color;
    hm_hud(gl_Position, color, UV0);

    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = color * texelFetch(Sampler2, UV2 / 16, 0);
    texCoord0 = UV0;
}
"""

SHADER_88 = """#version 330

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:sample_lightmap.glsl>
#endif

#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
in ivec2 UV2;
#endif

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
uniform sampler2D Sampler2;
out float sphericalVertexDistance;
out float cylindricalVertexDistance;
#endif

out vec4 vertexColor;
out vec2 texCoord0;
#ifdef IS_GUI
%(hud)s
#endif

void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
#else
    vertexColor = Color;
#endif
#ifdef IS_GUI
    hm_hud(gl_Position, vertexColor, UV0);
#endif
    texCoord0 = UV0;
}
"""

SHADER_97 = """#version 330
#extension GL_ARB_separate_shader_objects : require

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
#include <minecraft:fog.glsl>
#include <minecraft:sample_lightmap.glsl>
#endif

#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
layout(location = 3) in ivec2 UV2;
#endif

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
uniform sampler2D Sampler2;
layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
#endif

layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec2 texCoord0;
#ifdef IS_GUI
%(hud)s
#endif

void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
#else
    vertexColor = Color;
#endif
#ifdef IS_GUI
    hm_hud(gl_Position, vertexColor, UV0);
#endif
    texCoord0 = UV0;
}
"""

# one overlay per game version, each a copy of that version's vanilla text vertex shader plus hm_hud
SHADERS = (("hud_75", 75, SHADER_75, "rendertype_text.vsh"),     # 1.21.11
           ("hud_88", 88, SHADER_88, "text.vsh"),                # 26.2
           ("hud_97", 97, SHADER_97, "text.vsh"))                # 26.3
OVERLAYS = [{"directory": d, "min_format": f, "max_format": f} for d, f, _, _ in SHADERS]


# ---------------------------------------------------------------------------------------------------------------
ASCII_CHARS = [
    "\u0000" * 16, "\u0000" * 16, " !\"#$%&'()*+,-./", "0123456789:;<=>?", "@ABCDEFGHIJKLMNO", "PQRSTUVWXYZ[\\]^_",
    "`abcdefghijklmno", "pqrstuvwxyz{|}~\u0000"] + ["\u0000" * 16] * 8
TEXT_FONTS = {"name": "farmhud_name", "farm": "farmhud_farm", "money": "farmhud_money", "season": "farmhud_season"}

HUD_SPRITES = ["hud/armor_empty", "hud/armor_full", "hud/armor_half", "hud/food_empty", "hud/food_empty_hunger",
               "hud/food_full", "hud/food_full_hunger", "hud/food_half", "hud/food_half_hunger"]
HEARTS = ["container", "vehicle_container", "vehicle_full", "vehicle_half"]
for kind in ("", "absorbing_", "frozen_", "poisoned_", "withered_"):
    for hc in ("", "hardcore_"):
        for part in ("full", "half"):
            for blink in ("", "_blinking"):
                HEARTS.append(f"{kind}{hc}{part}{blink}")
for hc in ("", "_hardcore"):
    for blink in ("", "_blinking"):
        HEARTS.append(f"container{hc}{blink}")


def save(out, path, im):
    full = os.path.join(out, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    im.save(full)


def write_json(out, path, data, compact=False):
    full = os.path.join(out, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=True, indent=None if compact else 2)


def read_json(out, path, default):
    full = os.path.join(out, path)
    if os.path.exists(full):
        with open(full, encoding="utf-8") as f:
            return json.load(f)
    return default


def pin(im):
    """Keeps a glyph's advance at its full width (a nearly clear pixel in the top-right corner)."""
    if im.getpixel((im.width - 1, 0))[3] == 0:
        im.putpixel((im.width - 1, 0), INVISIBLE)


def menu_spaces(px):
    out = []
    n = abs(px)
    for bit in range(13, -1, -1):
        while n >= (1 << bit):
            out.append(G_MENU_SPACE[(1 if px > 0 else -1) << bit])
            n -= 1 << bit
    return "".join(out)


def pause_title(advance):
    """The pause menu title: the corner scenes, then the meadow, pen back where it started (0 px wide)."""
    s, pen = "", 0

    def at(lx):                       # design x -> pen x (the title's centre is design x 4000)
        nonlocal s, pen
        s += menu_spaces(lx - 4000 - pen)
        pen = lx - 4000

    def glyph(ch):
        nonlocal s, pen
        s += ch
        pen += advance[ch]

    at(0)
    glyph(G_SCENE_L)
    at(8000 - farm_decor.SCENE_W)
    glyph(G_SCENE_R)
    for i in range(MEADOW_TILES):
        at(128 * i)
        glyph(G_MEADOW)
    s += menu_spaces(-pen)
    return s


def write_assets(out):
    tex = "assets/harvestmc/textures/font/farmhud"
    pieces = {"frame": frame(), "end": board_end(), "tag_l": tag_cap(False), "tag_r": tag_cap(True)}
    for w in TILES:
        pieces[f"board_{w}"] = board_tile(w)
        pieces[f"tag_{w}"] = tag_tile(w)
    for name, cv in pieces.items():
        save(out, f"{tex}/{name}.png", cv.im)
    save(out, f"{tex}/icons.png", icon_sheet())

    providers = [{"type": "space", "advances": {ch: adv for adv, ch in sorted(G_SPACE.items())}}]

    def bitmap(name, top, chars, height):
        providers.append({"type": "bitmap", "file": f"harvestmc:font/farmhud/{name}.png",
                          "ascent": ROW_TOP - top, "height": height, "chars": chars})

    bitmap("frame", FRAME_XY[1], [G_FRAME], FRAME + 1)
    bitmap("end", PIECE_TOP, [G_END], PIECE_H)
    for w in TILES:
        bitmap(f"board_{w}", PIECE_TOP, [G_BOARD[w]], PIECE_H)
        bitmap(f"tag_{w}", TAG_PIECE_TOP, [G_TAG[w]], TAG_PIECE_H)
    bitmap("tag_l", TAG_PIECE_TOP, [G_TAG_L], TAG_PIECE_H)
    bitmap("tag_r", TAG_PIECE_TOP, [G_TAG_R], TAG_PIECE_H)
    for row, top in ICON_ROWS.items():
        bitmap("icons", top, ["".join(G_ICON[row][n] for n in ICONS)], 10)
    # the hotbar decoration: its bottom row is the screen bottom
    deco = farm_hotbar.deco()
    pin(deco)
    save(out, f"{tex}/hotbar.png", deco)
    bitmap("hotbar", BOTTOM - deco.height, [G_HOTBAR], deco.height)
    write_json(out, "assets/harvestmc/font/farmhud.json", {"providers": providers})
    for row, font in TEXT_FONTS.items():
        write_json(out, f"assets/harvestmc/font/{font}.json", {"providers": [
            {"type": "space", "advances": {" ": 4}},
            {"type": "bitmap", "file": "minecraft:font/ascii.png", "ascent": ROW_TOP - ROWS[row], "chars": ASCII_CHARS}]})

    # no hearts, hunger or armour (players can't get hurt or hungry)
    for name in HUD_SPRITES:
        save(out, f"assets/minecraft/textures/gui/sprites/{name}.png", clear(9, 9))
    for name in HEARTS:
        save(out, f"assets/minecraft/textures/gui/sprites/hud/heart/{name}.png", clear(9, 9))
    # nor experience or locator bar (the hotbar's grass sits there); a wooden hotbar
    hud_dir = "assets/minecraft/textures/gui/sprites/hud"
    save(out, f"{hud_dir}/experience_bar_background.png", clear(182, 5))
    save(out, f"{hud_dir}/experience_bar_progress.png", clear(182, 5))
    save(out, f"{hud_dir}/locator_bar_background.png", clear(12, 5))
    save(out, f"{hud_dir}/hotbar.png", farm_hotbar.slots())
    save(out, f"{hud_dir}/hotbar_selection.png", farm_hotbar.selection())
    save(out, f"{hud_dir}/hotbar_offhand_left.png", farm_hotbar.offhand(False))
    save(out, f"{hud_dir}/hotbar_offhand_right.png", farm_hotbar.offhand(True))

    # pause menu
    for kind, border in (("normal", 3), ("highlighted", 3), ("disabled", 1)):
        name = {"normal": "button", "highlighted": "button_highlighted", "disabled": "button_disabled"}[kind]
        save(out, f"assets/minecraft/textures/gui/sprites/widget/{name}.png", button(kind))
        write_json(out, f"assets/minecraft/textures/gui/sprites/widget/{name}.png.mcmeta",
                   {"gui": {"scaling": {"type": "nine_slice", "width": 200, "height": 20, "border": border}}})
    save(out, "assets/minecraft/textures/gui/inworld_menu_background.png", menu_background())
    # pause menu decorations: the title glyphs, pinned to the bottom corners and edge by the shader
    menu_tex = "assets/harvestmc/textures/font/pause"
    scenes = {G_SCENE_L: ("left", farm_decor.pause_left()), G_SCENE_R: ("right", farm_decor.pause_right()),
              G_MEADOW: ("meadow", farm_decor.meadow())}
    font = read_json(out, "assets/minecraft/font/default.json", {"providers": []})
    ours = set(OLD_TITLE) | set(scenes) | set(G_MENU_SPACE.values())
    font["providers"] = [p for p in font["providers"]
                         if not (set("".join(p.get("chars", []))) & ours or set(p.get("advances", {})) & ours)]
    font["providers"].append({"type": "space", "advances": {ch: adv for adv, ch in sorted(G_MENU_SPACE.items())}})
    for ch, (name, im) in scenes.items():
        pin(im)
        save(out, f"{menu_tex}/{name}.png", im)
        # pinned with its bottom row on the screen bottom (the meadow 4 px lower, so no gap can show under it)
        sink = 4 if ch == G_MEADOW else 0
        top = BOTTOM - im.height + sink
        font["providers"].append({"type": "bitmap", "file": f"harvestmc:font/pause/{name}.png", "height": im.height,
                                  "ascent": PAUSE_TITLE_Y + 7 - top, "chars": [ch]})
    write_json(out, "assets/minecraft/font/default.json", font)
    lang_dir = os.path.join(out, "assets/minecraft/lang")
    title = "\u00a7f" + pause_title({ch: im.width + 1 for ch, (_, im) in scenes.items()})
    for name in sorted(os.listdir(lang_dir)) if os.path.isdir(lang_dir) else []:
        if name.endswith(".json"):
            data = read_json(out, f"assets/minecraft/lang/{name}", {})
            data["menu.game"] = title
            write_json(out, f"assets/minecraft/lang/{name}", data, compact=True)

    # shaders, one overlay per game version (each copies that version's vanilla shader and adds hm_hud)
    hud = glsl_hud()
    for directory, _, src, path in SHADERS:
        full = os.path.join(out, directory, "assets/minecraft/shaders/core", path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(src % {"hud": hud})
    meta = read_json(out, "pack.mcmeta", {"pack": {"pack_format": 46, "description": "HarvestMC custom models and textures"}})
    ours = [d for d, *_ in SHADERS]
    entries = [e for e in meta.get("overlays", {}).get("entries", []) if e.get("directory") not in ours]
    meta["overlays"] = {"entries": entries + OVERLAYS}
    write_json(out, "pack.mcmeta", meta)
    return pieces


def previews(pieces, out, ascii_png):
    """The HUD over a sky/field backdrop at GUI scale 3, and the pause menu."""
    import random
    os.makedirs(out, exist_ok=True)
    font = Image.open(ascii_png).convert("RGBA")
    widths = {}
    for c in range(32, 127):
        cx, cy = (c % 16) * 8, (c // 16) * 8
        r = max([x for x in range(8) for y in range(8) if font.getpixel((cx + x, cy + y))[3]] or [-1])
        widths[chr(c)] = 4 if c == 32 else r + 2

    def text(canvas, x, y, s, color, shadow=True):
        for ch in s:
            c = ord(ch)
            glyph = font.crop(((c % 16) * 8, (c // 16) * 8, (c % 16) * 8 + 8, (c // 16) * 8 + 8))
            for (col, dx) in (((hexc(SHADOW)), 1), (hexc(color), 0)) if shadow else ((hexc(color), 0),):
                tint = Image.new("RGBA", glyph.size, col)
                tint.putalpha(glyph.getchannel("A"))
                canvas.alpha_composite(tint, (x + dx, y + dx))
            x += widths.get(ch, 6)
        return x

    def width(s):
        return sum(widths.get(ch, 6) for ch in s)

    def face():
        """A made-up farmer face for the preview (the game shows the player's own skin)."""
        im = Image.new("RGBA", (8, 8))
        rows = ["hhhhhhhh", "hhhhhhhh", "hsssssshh"[:8], "sssssssss"[:8], "swbsswbs"[:8], "ssssssss",
                "ssmmmmss", "ssssssss"]
        cmap = {"h": hexc("#c8932f"), "s": hexc("#f0b98c"), "w": hexc("#ffffff"), "b": hexc("#3a5fb0"),
                "m": hexc("#9a5a3a")}
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                im.putpixel((x, y), cmap[ch])
        for x in range(8):
            im.putpixel((x, 0), hexc("#e4c45a"))
            im.putpixel((x, 1), hexc("#b5442e") if x not in (0, 7) else hexc("#e4c45a"))
        return im

    def hud(name, farm, money, season, left, sidx):
        W = 260
        im = Image.new("RGBA", (W, 60), (0, 0, 0, 0))
        tw = max(TEXT_X + width(name), ICON_TEXT_X + width(farm), ICON_TEXT_X + width(money))
        board_end_x = max(tw + 5, 96)
        x = BOARD_X
        while x < board_end_x:
            w = max(t for t in TILES if t <= board_end_x - x)
            im.alpha_composite(pieces[f"board_{w}"].im, (x, PIECE_TOP))
            x += w
        im.alpha_composite(pieces["end"].im, (board_end_x - 1, PIECE_TOP))
        stext = f"{season} ∙ {left}"
        tag_end = ICON_TEXT_X + width(stext.replace("∙", "-")) + 4
        im.alpha_composite(pieces["tag_l"].im, (TAG_X, TAG_PIECE_TOP))
        x = TAG_X + 6
        while x < tag_end:
            w = max(t for t in TILES if t <= tag_end - x)
            im.alpha_composite(pieces[f"tag_{w}"].im, (x, TAG_PIECE_TOP))
            x += w
        im.alpha_composite(pieces["tag_r"].im, (tag_end, TAG_PIECE_TOP))
        im.alpha_composite(pieces["frame"].im, FRAME_XY)
        im.alpha_composite(face().resize((32, 32), Image.NEAREST), HEAD_XY)
        icons = icon_sheet()
        for row, nm in (("farm", "barn"), ("money", "coin"), ("season", ICONS[2 + sidx])):
            i = ICONS.index(nm)
            im.alpha_composite(icons.crop((10 * i, 0, 10 * i + 10, 10)), (TEXT_X, ICON_ROWS[row]))
        text(im, TEXT_X, ROWS["name"], name, PALETTE[2])
        text(im, ICON_TEXT_X, ROWS["farm"], farm, PALETTE[3])
        text(im, ICON_TEXT_X, ROWS["money"], money, PALETTE[4])
        x = text(im, ICON_TEXT_X, ROWS["season"], season, PALETTE[5 + sidx])
        x = text(im, x + 2, ROWS["season"], "-", PALETTE[9])
        text(im, x + 2, ROWS["season"], left, PALETTE[9])
        return im

    rnd = random.Random(4)

    def backdrop(w, h):
        bg = Image.new("RGBA", (w, h))
        px = bg.load()
        for y in range(h):
            for x in range(w):
                if y < h * 0.55:
                    t = y / (h * 0.55)
                    px[x, y] = (int(120 + 60 * t), int(180 + 40 * t), 255, 255)
                else:
                    n = rnd.randint(-8, 8)
                    px[x, y] = (88 + n, 150 + n, 60 + n, 255) if (x // 6 + y // 3) % 5 else (110 + n, 78 + n, 46, 255)
        return bg

    s = 3
    seasons = [("Spring", "1d 17h"), ("Summer", "22h 40m"), ("Autumn", "6h 5m"), ("Winter", "41m")]
    logo_src = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo_source.png")).convert("RGBA")

    def item(kind):
        """Placeholder items for the preview (simple shapes, not the game's textures)."""
        im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        d = farm_decor
        if kind == "hoe":
            for i in range(11):
                d.put(im, 3 + i, 14 - i, hexc("#8a5a2b"))
            for x in range(9, 15):
                d.put(im, x, 2, hexc("#c8d0d8"))
                d.put(im, x, 3, hexc("#8f99a3"))
        elif kind == "carrot":
            for i in range(9):
                for k in range(max(1, 3 - i // 3)):
                    d.put(im, 4 + i + k, 12 - i + k, hexc("#ff8a1e") if k else hexc("#e46a12"))
            for (x, y) in ((13, 2), (12, 3), (14, 3), (13, 4), (15, 2)):
                d.put(im, x, y, hexc("#4fae3a"))
        elif kind == "wheat":
            for k in (-3, 0, 3):
                for y in range(3, 15):
                    d.put(im, 8 + k + (y < 8) * (k // 3), y, hexc("#e8c05a") if y > 7 else hexc("#f2bf3a"))
        elif kind == "seeds":
            for (x, y) in ((5, 9), (8, 7), (10, 10), (7, 11), (11, 6)):
                d.put(im, x, y, hexc("#4f9e2a"))
                d.put(im, x + 1, y, hexc("#7cc84a"))
        elif kind == "apple":
            for y in range(4, 15):
                for x in range(2, 14):
                    if (x - 7.5) ** 2 + (y - 9.5) ** 2 < 30:
                        d.put(im, x, y, hexc("#e8343c") if x > 5 else hexc("#ff6a6a"))
            d.put(im, 8, 3, hexc("#6b3f0e"))
            d.put(im, 9, 2, hexc("#4fae3a"))
        return d.outline(im, (40, 20, 10, 255), pad=0)

    def game(gw, gh, season=0, selected=1):
        bg = backdrop(gw, gh)
        lw = LOGO_W[2]
        half = gw // 2
        sc = min(1.0, max(0.4, (2 * half - HUD_RESERVE - 2) / lw))
        cx = max(half, HUD_RESERVE + lw * sc / 2)
        size = (round(lw * sc), round(60 * sc))
        bg.alpha_composite(logo_src.resize(size, Image.LANCZOS), (round(cx - size[0] / 2), round(1 * sc)))
        name, left = seasons[season]
        bg.alpha_composite(hud("Soy_sauce3", "Soy_sauce3 Farm", "$12.4K", name, left, season), (0, 0))
        # hotbar: sprite, then (same layer) the decoration glyph, then the selection and the items above it
        hx, hy = half - 91, gh - 22
        bg.alpha_composite(farm_hotbar.slots(), (hx, hy))
        deco = farm_hotbar.deco()
        layer = Image.new("RGBA", (gw, gh))
        layer.alpha_composite(deco, (half - farm_hotbar.DECO_W // 2, gh - farm_hotbar.DECO_H))
        bg.alpha_composite(layer)
        bg.alpha_composite(farm_hotbar.selection(), (hx - 1 + 20 * selected, hy - 1))
        for i, kind in enumerate(["hoe", "seeds", "carrot", "wheat", None, "apple", None, None, None]):
            if kind:
                bg.alpha_composite(item(kind), (hx + 3 + 20 * i, hy + 3))
        text(bg, hx + 3 + 20 * 1 + 11, hy + 3 + 9, "64", "#FFFFFF")
        return bg

    for gw, gh, tag in ((640, 360, "1080p_gui3"), (480, 270, "1080p_gui4")):
        game(gw, gh).resize((gw * s, gh * s), Image.NEAREST).save(os.path.join(out, f"ingame_{tag}.png"))
    close = game(480, 270, 1, 3).crop((240 - 134, 270 - 64, 240 + 134, 270))
    close.resize((close.width * 5, close.height * 5), Image.NEAREST).save(os.path.join(out, "hotbar_closeup.png"))
    # close-up of all four tags
    tiles = Image.new("RGBA", (180 * 2, 62 * 2), (52, 128, 140, 255))
    for i, (season, left) in enumerate(seasons):
        h = hud(["Soy_sauce3", "Spxry07", "Farmer_Joe", "Bob"][i], ["Soy_sauce3 Farm", "Spxry07 Farm",
                "Sunny Acres", "Bob Farm"][i], "$" + ["980", "1.2M", "45.7K", "3.1B"][i], season, left, i)
        tiles.alpha_composite(h.crop((0, 0, 180, 62)), ((i % 2) * 180, (i // 2) * 62))
    tiles.resize((tiles.width * 4, tiles.height * 4), Image.NEAREST).save(os.path.join(out, "hud_closeup.png"))

    # pause menu: the game blurred, the tint, the decorations pinned to the bottom, the buttons
    from PIL import ImageFilter
    btn = {k: button(k) for k in ("normal", "highlighted", "disabled")}

    def pause(gw, gh):
        bg = game(gw, gh).filter(ImageFilter.GaussianBlur(2.5))
        tint = Image.new("RGBA", (gw, gh))
        tile = menu_background()
        for y in range(0, gh, 16):
            for x in range(0, gw, 16):
                tint.alpha_composite(tile, (x, y))
        bg.alpha_composite(tint)

        def draw_button(x, y, w, label, kind="normal"):
            src = btn[kind]
            b = 3 if kind != "disabled" else 1
            im = Image.new("RGBA", (w, 20))
            im.alpha_composite(src.crop((0, 0, b, 20)), (0, 0))
            mid = src.crop((b, 0, 200 - b, 20))
            for xx in range(b, w - b, mid.width):
                im.alpha_composite(mid.crop((0, 0, min(mid.width, w - b - xx), 20)), (xx, 0))
            im.alpha_composite(src.crop((200 - b, 0, 200, 20)), (w - b, 0))
            bg.alpha_composite(im, (x, y))
            text(bg, x + (w - width(label)) // 2, y + 6, label, "#FFFFFF" if kind != "disabled" else "#A0A0A0")

        y0 = (gh - 120) // 4 + 4
        cx = gw // 2
        draw_button(cx - 102, y0, 204, "Back to Game", "highlighted")
        rows = [("Advancements", "Statistics"), ("Send Feedback", "Report Bugs"), ("Options...", "Player Reporting")]
        for r, (a, b) in enumerate(rows):
            draw_button(cx - 102, y0 + 24 * (r + 1), 98, a)
            draw_button(cx + 4, y0 + 24 * (r + 1), 98, b)
        draw_button(cx - 102, y0 + 24 * 4, 204, "Disconnect")
        deco = Image.new("RGBA", (gw, gh))
        deco.alpha_composite(farm_decor.pause_left(), (0, gh - farm_decor.SCENE_H))
        deco.alpha_composite(farm_decor.pause_right(), (gw - farm_decor.SCENE_W, gh - farm_decor.SCENE_H))
        m = farm_decor.meadow()
        for x in range(0, gw, 128):
            deco.alpha_composite(m, (x, gh - m.height + 4)) if gh - m.height + 4 >= 0 else None
        bg.alpha_composite(deco)
        return bg

    for gw, gh, tag in ((640, 360, "1080p_gui3"), (480, 270, "1080p_gui4")):
        pause(gw, gh).resize((gw * s, gh * s), Image.NEAREST).save(os.path.join(out, f"pause_{tag}.png"))

if __name__ == "__main__":
    pcs = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(pcs, sys.argv[sys.argv.index("--previews") + 1], sys.argv[sys.argv.index("--ascii") + 1])
    print("ok", "spaces", len(G_SPACE), "hearts", len(HEARTS))
