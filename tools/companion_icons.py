"""Menu icons for the creator companions: one 16 x 16 rounded tile per platform in its colours (a dark rim, a lit top
row, a darker lip along the bottom so it reads like a little button), the platform's mark drawn on it in white, plus a
greyed-out copy for a companion you haven't unlocked. Original pixel art.

    python companion_icons.py <out overlay dir> [--preview <png>]

Writes assets/harvestmc/{textures/item,models/item,items}/icon_<platform>[_locked].
"""
import json
import os
import sys

from PIL import Image

NS = "harvestmc"
S = 16


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def tile(body, light, dark, rim, grad=None):
    """The rounded button: rim round the outside, lit top row, a 2-pixel darker lip at the bottom."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = img.load()
    for y in range(1, 15):
        for x in range(1, 15):
            corner = (x in (1, 14)) and (y in (1, 14))
            if corner:
                continue
            edge = x in (1, 14) or y in (1, 14) or ((x in (2, 13)) and (y in (2, 13)))
            if edge:
                px[x, y] = hexc(rim)
                continue
            c = hexc(grad(x, y)) if grad else hexc(body)
            if y == 2:
                c = hexc(light) if not grad else tuple(min(255, v + 40) for v in c[:3]) + (255,)
            elif y >= 12:
                c = hexc(dark) if not grad else tuple(int(v * 0.72) for v in c[:3]) + (255,)
            px[x, y] = c
    return img


def stamp(img, rows, ox, oy, colors):
    px = img.load()
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch in colors:
                px[ox + i, oy + j] = hexc(colors[ch])


def twitch():
    img = tile("#9146ff", "#b382ff", "#6a2fc4", "#2a0f5e")
    # the chat bubble with two eye slots, a stepped corner and a little tail
    rows = ["########.",
            "########.",
            "##.##.###",
            "##.##.###",
            "#########",
            "#######..",
            "######...",
            ".##......",
            ".#......."]
    stamp(img, rows, 3, 3, {"#": "#ffffff"})
    stamp(img, ["#######", "######"], 4, 10, {})
    return img


def youtube():
    img = tile("#ff1f2e", "#ff6670", "#b3101c", "#4d060b")
    rows = ["#....",
            "##...",
            "###..",
            "####.",
            "#####",
            "####.",
            "###..",
            "##...",
            "#...."]
    stamp(img, rows, 6, 3, {"#": "#ffffff"})
    stamp(img, ["s", "s"], 6, 12, {})
    return img


def instagram():
    stops = [(0.0, (254, 218, 117)), (0.3, (250, 126, 30)), (0.6, (214, 41, 118)), (0.85, (150, 47, 191)), (1.0, (79, 91, 213))]

    def grad(x, y):
        t = ((x - 2) + (13 - y)) / 22
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0)
                c = tuple(round(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
                return "#%02x%02x%02x" % c
        return "#4f5bd5"
    img = tile(None, None, None, "#4a0c2e", grad)
    rows = [".########.",
            "#........#",
            "#......#.#",
            "#..###...#",
            "#.#...#..#",
            "#.#...#..#",
            "#.#...#..#",
            "#..###...#",
            "#........#",
            ".########."]
    stamp(img, rows, 3, 3, {"#": "#ffffff"})
    return img


def tiktok():
    img = tile("#1d1d26", "#3a3a48", "#0c0c12", "#000000")
    note = ["...##..",
            "...###.",
            "...#.##",
            "...#...",
            "...#...",
            ".###...",
            "####...",
            ".##...."]
    stamp(img, note, 4, 4, {"#": "#25f4ee"})     # the cyan echo, up and left
    stamp(img, note, 6, 5, {"#": "#fe2c55"})     # the pink echo, down and right
    stamp(img, note, 5, 4, {"#": "#ffffff"})
    return img


def discord():
    # our Discord Buddy companion's face: a dark visor with two white oval eyes and pink cheeks
    img = tile("#5865f2", "#8a93f8", "#3c45b8", "#171b54")
    rows = [".########.",
            "##########",
            "##WW##WW##",
            "##WW##WW##",
            "##Ww##Ww##",
            "#p######p#",
            ".########."]
    stamp(img, rows, 3, 4, {"#": "#1e2030", "W": "#ffffff", "w": "#c9ceff", "p": "#ff7ac8"})
    return img


ICONS = {"twitch": twitch, "discord": discord, "youtube": youtube, "instagram": instagram, "tiktok": tiktok}


def locked(img):
    out = img.copy()
    px = out.load()
    for y in range(S):
        for x in range(S):
            r, g, b, a = px[x, y]
            if a:
                v = int((0.3 * r + 0.59 * g + 0.11 * b) * 0.55 + 20)
                px[x, y] = (v, v, int(v * 1.04), a)
    return out


def write(out_dir):
    a = os.path.join(out_dir, "assets", NS)
    for d in ("textures/item", "models/item", "items"):
        os.makedirs(os.path.join(a, d), exist_ok=True)
    made = {}
    for name, fn in ICONS.items():
        img = fn()
        for key, im in ((f"icon_{name}", img), (f"icon_{name}_locked", locked(img))):
            im.save(os.path.join(a, "textures/item", key + ".png"))
            with open(os.path.join(a, "models/item", key + ".json"), "w") as f:
                json.dump({"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/{key}"}}, f, indent=2)
            with open(os.path.join(a, "items", key + ".json"), "w") as f:
                json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{key}"}}, f, indent=2)
            made[key] = im
    return made


def preview(made, path):
    """The icons in menu slots, big: the five unlocked, then the five locked."""
    cell, k = 18, 8
    names = list(ICONS)
    sheet = Image.new("RGBA", ((len(names) * cell + 2) * k, (2 * cell + 2) * k), (198, 198, 198, 255))
    slot = Image.new("RGBA", (18, 18), (139, 139, 139, 255))
    sp = slot.load()
    for i in range(18):
        sp[i, 0] = sp[0, i] = (55, 55, 55, 255)
        sp[i, 17] = sp[17, i] = (255, 255, 255, 255)
    for r, suffix in enumerate(("", "_locked")):
        for c, n in enumerate(names):
            s = slot.copy()
            s.alpha_composite(made[f"icon_{n}{suffix}"], (1, 1))
            sheet.alpha_composite(s.resize((18 * k, 18 * k), Image.NEAREST), ((1 + c * cell) * k, (1 + r * cell) * k))
    sheet.save(path)


if __name__ == "__main__":
    made = write(sys.argv[1])
    if "--preview" in sys.argv:
        preview(made, sys.argv[sys.argv.index("--preview") + 1])
    print("wrote", len(made), "icons")
