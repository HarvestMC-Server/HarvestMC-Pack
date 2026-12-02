"""Pebble piles for the pebble nodes on the farm: a few chunky rocks heaped together, so they show above the grass
(the RPG pack's own pebbles are flat 1-pixel decals that disappear in it).

The geometry here is ours; the faces use the RPG pack's rock texture (harvestmc:item/rpg/rock), which is NOT in this
repo (paid pack, see rpg_import.py). So this writes into an overlay folder that make_pack.py adds to the release zip,
next to the rpg_import.py output. Items: harvestmc:rpg_pebble_pile_1 and _2.

    python rpg_pebble_pile.py <out dir> [--previews <dir> <dir with assets/harvestmc/textures/item/rpg/rock.png>]

Model y=0 is the ground (the nodes stand the display half its height up, the fixed display turns it 180).
"""
import json
import os
import sys

NS = "harvestmc"
# The textured parts of the rock texture: (u0, v0, width, height) of each side, the top.
SIDES = {"north": (6, 0, 5, 4), "south": (6, 0, 5, 4), "east": (0, 12, 5, 4), "west": (0, 12, 5, 4)}
TOP = (0, 0, 5, 5)


def crop(area, w, h, flip=False):
    """The top-left w x h (at most the whole area) of a textured area, as a face uv."""
    u, v, aw, ah = area
    w, h = min(w, aw), min(h, ah)
    return [u + w, v, u, v + h] if flip else [u, v, u + w, v + h]


def rock(a, b, angle=0.0):
    """One rock: a box from a to b (model pixels), turned angle degrees about its own middle (-45..45 in 22.5s)."""
    w, h, d = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    faces = {
        "north": {"uv": crop(SIDES["north"], w, h), "texture": "#0"},
        "south": {"uv": crop(SIDES["south"], w, h, True), "texture": "#0"},
        "east": {"uv": crop(SIDES["east"], d, h), "texture": "#0"},
        "west": {"uv": crop(SIDES["west"], d, h, True), "texture": "#0"},
        "up": {"uv": crop(TOP, w, d), "texture": "#0"},
        "down": {"uv": crop(TOP, w, d, True), "texture": "#0", "cullface": "down"},
    }
    el = {"from": list(a), "to": list(b), "faces": faces}
    if angle:
        el["rotation"] = {"angle": angle, "axis": "y", "origin": [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2]}
    return el


PILES = {
    "pebble_pile_1": [
        rock((5, 0, 6.5), (10, 3.5, 11), 22.5),        # the big one
        rock((6.5, 3.5, 7.5), (9.5, 5.5, 10), -22.5),  # sitting on top of it
        rock((9.5, 0, 3.5), (13, 2.5, 7), -22.5),
        rock((3, 0, 3.5), (6, 2, 6.5), 45),
        rock((11, 0, 10), (13, 1, 12), 22.5),          # little ones around
        rock((3.5, 0, 10.5), (5, 0.75, 12)),
        rock((12.5, 0, 7.5), (14, 0.75, 9), 45),
    ],
    "pebble_pile_2": [
        rock((4, 0, 5), (8.5, 3, 9.5), 45),
        rock((8.5, 0, 7), (12.5, 3.5, 11), -22.5),
        rock((6.5, 3, 6.5), (9, 4.75, 9), 22.5),
        rock((7, 0, 10.5), (9.5, 1.75, 13), 22.5),
        rock((9.5, 0, 3), (12, 1.5, 5.5)),
        rock((3.5, 0, 11), (5.5, 1, 13), -22.5),
        rock((3, 0, 2.5), (4.5, 0.75, 4)),
    ],
}

DISPLAY = {
    "gui": {"rotation": [30, 225, 0], "translation": [0, 2, 0], "scale": [1.0, 1.0, 1.0]},
    "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.5, 0.5, 0.5]},
    "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
    "thirdperson_righthand": {"rotation": [75, 45, 0], "translation": [0, 2.5, 0], "scale": [0.375, 0.375, 0.375]},
    "firstperson_righthand": {"rotation": [0, 45, 0], "translation": [0, 0, 0], "scale": [0.4, 0.4, 0.4]},
}


def write(out):
    mdir = os.path.join(out, "assets", NS, "models", "item", "rpg")
    idir = os.path.join(out, "assets", NS, "items")
    os.makedirs(mdir, exist_ok=True)
    os.makedirs(idir, exist_ok=True)
    for name, els in PILES.items():
        model = {"textures": {"0": f"{NS}:item/rpg/rock", "particle": f"{NS}:item/rpg/rock"}, "elements": els, "display": DISPLAY}
        with open(os.path.join(mdir, name + ".json"), "w") as f:
            json.dump(model, f, indent=1)
        with open(os.path.join(idir, "rpg_" + name + ".json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/rpg/{name}"}}, f, indent=2)
    print("wrote", " ".join("rpg_" + n for n in PILES))


def previews(dest, textures):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from PIL import Image
    from render import render
    atlas = Image.open(os.path.join(textures, "assets", NS, "textures", "item", "rpg", "rock.png")).convert("RGBA")
    os.makedirs(dest, exist_ok=True)
    sheet = Image.new("RGBA", (440 * len(PILES), 440), (46, 58, 46, 255))
    for i, els in enumerate(PILES.values()):
        flat = json.loads(json.dumps(els))
        for e in flat:
            for f in e["faces"].values():
                u = f["uv"]
                f["uv"] = [min(u[0], u[2]), min(u[1], u[3]), max(u[0], u[2]), max(u[1], u[3])]
        sheet.alpha_composite(render(flat, atlas, yaw=325, pitch=30, scale=22, size=(440, 440), bg=(46, 58, 46, 255)), (i * 440, 0))
    sheet.save(os.path.join(dest, "pebble_piles.png"))


if __name__ == "__main__":
    write(sys.argv[1])
    if "--previews" in sys.argv:
        k = sys.argv.index("--previews")
        previews(sys.argv[k + 1], sys.argv[k + 2])
