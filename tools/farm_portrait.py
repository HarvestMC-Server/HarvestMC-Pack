"""The picture inside the HUD's portrait frame: a 32x32 farm scene painted into the frame glyph itself, so every
client shows the same thing (no player heads, no special shader work).

Kinds: "barn" (a red barn on a hill with a white fence and the sun), "sunflower" (a smiling sunflower) and "chick"
(a round fluffy chick). farm_hud.PORTRAIT picks one.
"""
import math
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from farm_decor import hexc, new, put  # noqa: E402

SIZE = 32
KINDS = ("barn", "sunflower", "chick")

SKY_TOP, SKY_LOW = hexc("#6cc0f2"), hexc("#c9ecff")
SUN = {"out": hexc("#e8901c"), "fill": hexc("#ffd84a"), "hi": hexc("#fff3a6")}
CLOUD, CLOUD_SHADE = hexc("#ffffff"), hexc("#d6ecfb")
HILL_FAR, HILL_FAR_HI = hexc("#8fd65a"), hexc("#b5ea78")
HILL_MID, HILL_MID_HI = hexc("#6fc24a"), hexc("#9ae36a")
GRASS, GRASS_DARK, GRASS_FRONT = hexc("#58b03c"), hexc("#3f8f2c"), hexc("#4a9a33")
OUT = hexc("#2b130c")


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


def disc(im, cx, cy, rx, ry, c):
    for y in range(im.height):
        for x in range(im.width):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                put(im, x, y, c)


def edge(im, c, inside):
    """A 1 px outline round the pixels where inside(x, y) is true (drawn outside them)."""
    for y in range(im.height):
        for x in range(im.width):
            if inside(x, y):
                continue
            if any(inside(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                put(im, x, y, c)


def backdrop(horizon=21, ground=25):
    """Sky, a sun, a cloud, two soft hills and grass."""
    im = new(SIZE, SIZE)
    for y in range(SIZE):
        for x in range(SIZE):
            put(im, x, y, mix(SKY_TOP, SKY_LOW, min(1.0, y / horizon)))
    # sun, top right, with short rays
    for a in range(8):
        t = a * math.pi / 4
        put(im, round(26 + 5.2 * math.cos(t)), round(6 + 5.2 * math.sin(t)), SUN["fill"])
    disc(im, 26.5, 6.5, 3.6, 3.6, SUN["out"])
    disc(im, 26.5, 6.5, 2.8, 2.8, SUN["fill"])
    for (x, y) in ((25, 5), (26, 5), (25, 6)):
        put(im, x, y, SUN["hi"])
    # cloud, top left
    for (cx, cy, r) in ((5.5, 8.5, 2.6), (9.0, 7.0, 3.2), (12.5, 8.8, 2.3)):
        disc(im, cx, cy, r, r, CLOUD)
    for x in range(3, 15):
        if im.getpixel((x, 10))[:3] == CLOUD[:3]:
            put(im, x, 10, CLOUD_SHADE)
    # hills
    disc(im, 5, horizon + 9, 15, 10, HILL_FAR)
    disc(im, 28, horizon + 9, 13, 9, HILL_MID)
    for x in range(SIZE):                           # a light rim along the top of each hill
        for y in range(SIZE):
            if im.getpixel((x, y))[:3] in (HILL_FAR[:3], HILL_MID[:3]):
                put(im, x, y, HILL_FAR_HI if im.getpixel((x, y))[:3] == HILL_FAR[:3] else HILL_MID_HI)
                break
    # grass with a few darker tufts
    for y in range(ground, SIZE):
        for x in range(SIZE):
            put(im, x, y, GRASS if y < SIZE - 2 else GRASS_FRONT)
    for x in range(0, SIZE, 3):
        put(im, x + (x // 3) % 2, ground, GRASS_DARK)
        put(im, x + 1, ground + 3 + (x // 3) % 2, GRASS_DARK)
    return im


def flowers(im, spots):
    for (x, y, c) in spots:
        put(im, x, y, hexc(c))
        put(im, x, y + 1, GRASS_DARK)


def barn():
    im = backdrop()
    red, red_dark, roof, roof_hi = hexc("#d8473a"), hexc("#b0352c"), hexc("#6e2a20"), hexc("#a8463a")
    white, white_shade, hole = hexc("#fff4e6"), hexc("#d9c9b8"), hexc("#4a2016")
    x0, x1, top, bottom = 9, 22, 15, 27               # walls
    apex = 7

    def inside(x, y):
        if not (0 <= x < SIZE and 0 <= y < SIZE):
            return False
        if top <= y <= bottom:
            return x0 <= x <= x1
        if apex <= y < top:                           # gable
            half = (y - apex) + 0.5
            return 15.5 - half - 0.5 <= x <= 15.5 + half + 0.5
        return False

    # white fence behind the barn's sides
    for x in list(range(0, x0)) + list(range(x1 + 1, SIZE)):
        put(im, x, 21, white)
        put(im, x, 24, white)
        put(im, x, 22, white_shade if x % 4 == 1 else None)
    for x in (1, 5, 26, 30):
        for y in range(20, 27):
            put(im, x, y, white if y < 26 else white_shade)
    for y in range(SIZE):
        for x in range(SIZE):
            if inside(x, y):
                put(im, x, y, red_dark if x >= x1 - 2 else red)
                if x in (x0, x1) and y >= top:
                    put(im, x, y, white if x == x0 else white_shade)
    for x in range(x0 + 2, x1 - 1, 3):                # plank lines
        for y in range(top + 1, bottom + 1):
            if im.getpixel((x, y))[:3] == red[:3]:
                put(im, x, y, hexc("#c8403a"))
    # roof: a dark band along both slopes, poking out past the walls
    for y in range(apex - 1, top):
        half = (y - apex) + 0.5
        for dx in (0, 1):
            put(im, round(15.5 - half - 0.5) - dx, y, roof if dx else roof_hi)
            put(im, round(15.5 + half + 0.5) + dx, y, roof)
    put(im, 15, apex - 1, roof_hi)
    put(im, 16, apex - 1, roof)
    # loft window and the big door with its white X
    for y in range(11, 14):
        for x in range(14, 18):
            put(im, x, y, white if y == 11 or y == 13 or x in (14, 17) else hole)
    for y in range(19, bottom + 1):
        for x in range(12, 20):
            border = y == 19 or x in (12, 19)
            put(im, x, y, white if border else red_dark)
    for i in range(8):
        put(im, 12 + i, 19 + i, white)
        put(im, 19 - i, 19 + i, white)
    put(im, 15, 19, white)
    put(im, 16, 19, white)
    edge(im, OUT, inside)
    flowers(im, ((3, 28, "#ff5a5a"), (7, 29, "#ffd84a"), (24, 29, "#ff9ac0"), (28, 28, "#ff5a5a"),
                 (21, 30, "#ffffff")))
    return im


def sunflower():
    im = backdrop()
    stem, stem_dark = hexc("#46a332"), hexc("#2f7a24")
    for y in range(20, SIZE):
        put(im, 15, y, stem)
        put(im, 16, y, stem_dark)
    disc(im, 11.5, 25.5, 4.0, 1.8, stem)
    disc(im, 20.5, 23.5, 4.0, 1.8, stem)
    for x in range(9, 14):
        put(im, x, 25, stem_dark)
    for x in range(18, 23):
        put(im, x, 24, stem_dark)
    cx, cy = 16.0, 13.0
    petal, petal_shade, petal_out = hexc("#ffd23f"), hexc("#f2a31f"), hexc("#a8560c")

    def radius(x, y):
        return math.hypot(x + 0.5 - cx, y + 0.5 - cy)

    def petals(x, y):
        if not (0 <= x < SIZE and 0 <= y < SIZE):
            return False
        a = math.atan2(y + 0.5 - cy, x + 0.5 - cx)
        return radius(x, y) <= 9.3 + 1.6 * math.cos(12 * a)

    for y in range(SIZE):
        for x in range(SIZE):
            if petals(x, y):
                a = math.atan2(y + 0.5 - cy, x + 0.5 - cx)
                put(im, x, y, petal_shade if radius(x, y) > 7.6 + 1.6 * math.cos(12 * a) else petal)
    edge(im, petal_out, petals)
    disc(im, cx, cy, 5.8, 5.8, hexc("#5a2f12"))
    disc(im, cx, cy, 5.0, 5.0, hexc("#8a4d22"))
    for (x, y) in ((13, 10), (17, 9), (19, 12), (12, 14), (18, 16), (15, 17), (14, 9)):
        put(im, x, y, hexc("#a2602b"))
    # a happy face
    for (x, y) in ((13, 12), (18, 12)):
        put(im, x, y, OUT)
        put(im, x + 1, y, OUT)
        put(im, x, y + 1, OUT)
        put(im, x + 1, y + 1, OUT)
        put(im, x, y, hexc("#ffffff"))
    for (x, y) in ((14, 15), (15, 16), (16, 16), (17, 15)):
        put(im, x, y, OUT)
    put(im, 12, 15, hexc("#ff86bd"))
    put(im, 19, 15, hexc("#ff86bd"))
    flowers(im, ((4, 28, "#ff9ac0"), (26, 29, "#ffffff"), (29, 27, "#ff5a5a")))
    return im


def chick():
    im = backdrop()
    yellow, shade, light, out = hexc("#ffe066"), hexc("#f2bf3a"), hexc("#fff3a6"), hexc("#8a5a10")
    cx, cy, rx, ry = 16.0, 19.0, 10.5, 9.5

    def body(x, y):
        return 0 <= x < SIZE and 0 <= y < SIZE and ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0

    def tuft(x, y):
        return (x, y) in ((15, 9), (16, 9), (16, 8), (17, 8), (17, 7), (14, 8))

    for y in range(SIZE):
        for x in range(SIZE):
            if body(x, y) or tuft(x, y):
                u, v = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                c = shade if 0.55 * u + v > 0.62 else yellow
                if u * u + v * v < 0.9 and -0.75 < u < -0.3 and -0.8 < v < -0.35:
                    c = light
                put(im, x, y, c)
    edge(im, out, lambda x, y: body(x, y) or tuft(x, y))
    # feet on the grass
    for fx in (12, 19):
        for (dx, dy) in ((0, 0), (-1, 1), (0, 1), (1, 1)):
            put(im, fx + dx, 28 + dy, hexc("#ff8a2a"))
    # little wings
    for (x, y) in ((7, 20), (7, 21), (8, 22), (24, 20), (24, 21), (23, 22)):
        put(im, x, y, shade)
    # eyes with a glint, pink cheeks and a beak
    for ex in (12, 19):
        for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            put(im, ex + dx, 16 + dy, OUT)
        put(im, ex, 16, hexc("#ffffff"))
    for x in (10, 11, 20, 21):
        put(im, x, 19, hexc("#ff9ac0"))
    for (x, y, c) in ((15, 19, "#ffb347"), (16, 19, "#ffb347"), (14, 20, "#ff8a2a"), (15, 20, "#ff8a2a"),
                      (16, 20, "#ff8a2a"), (17, 20, "#ff8a2a"), (15, 21, "#d9531e"), (16, 21, "#d9531e")):
        put(im, x, y, hexc(c))
    flowers(im, ((3, 28, "#ff9ac0"), (27, 29, "#ffd84a"), (29, 27, "#ffffff")))
    return im


def portrait(kind):
    im = {"barn": barn, "sunflower": sunflower, "chick": chick}[kind]()
    # the frame's rim casts a soft shadow on the top and left inner edges
    for i in range(SIZE):
        for (x, y, t) in ((i, 0, 0.35), (0, i, 0.35), (i, 1, 0.15), (1, i, 0.15)):
            r, g, b, a = im.getpixel((x, y))
            im.putpixel((x, y), (round(r * (1 - t)), round(g * (1 - t)), round(b * (1 - t)), a))
    return im


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for k in KINDS:
        portrait(k).resize((SIZE * 10, SIZE * 10), Image.NEAREST).save(os.path.join(out, f"portrait_{k}.png"))
    print("ok")
