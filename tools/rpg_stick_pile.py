"""Stick piles for the twig nodes on the farm: a few sticks lying crossed on the ground, picked up by hand in the
tutorial (they replace the RPG pack's chunky log, which looked like something you'd need an axe for).

The geometry here is ours; the faces use the RPG pack's twig texture (harvestmc:item/rpg/twig: bark strips and a light
cut end), which is NOT in this repo (paid pack, see rpg_import.py). So this writes into an overlay folder that
make_pack.py adds to the release zip, next to the rpg_import.py output. Items: harvestmc:rpg_stick_pile_1 and _2.

    python rpg_stick_pile.py <out dir> [--previews <dir> <dir with assets/harvestmc/textures/item/rpg/twig.png>]

Model y=0 is the ground (the nodes stand the display half its height up, the fixed display turns it 180).
"""
import json
import os
import sys

NS = "harvestmc"
# Bark strips of the twig texture (u0, v0; each 3 x 1 in uv units) and its light cut end.
BARK = [(0, 0), (3.5, 0), (0, 1.5), (3.5, 1.5), (0, 3), (3.5, 3)]
END = [7, 0, 8, 1]


def stick(a, b, angle=0.0, bark=0):
    """One stick: a box from a to b (model pixels) lying along its longest side (x or z), turned angle degrees about y
    round its own middle (-45..45 in 22.5s). The bark runs along the stick, the ends show the cut wood."""
    along_x = (b[0] - a[0]) >= (b[2] - a[2])
    u, v = BARK[bark % len(BARK)]
    side = [u, v, u + 3, v + 1]
    faces = {}
    for f in ("north", "south", "east", "west", "up", "down"):
        end = (f in ("east", "west")) if along_x else (f in ("north", "south"))
        face = {"uv": list(END if end else side), "texture": "#0"}
        if not end and not along_x and f in ("up", "down"):
            face["rotation"] = 90
        faces[f] = face
    faces["down"]["cullface"] = "down"
    el = {"from": list(a), "to": list(b), "faces": faces}
    if angle:
        el["rotation"] = {"angle": angle, "axis": "y", "origin": [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2]}
    return el


PILES = {
    "stick_pile_1": [
        stick((3, 0, 6.5), (13, 1.5, 8), 22.5, 0),            # two long ones side by side
        stick((4, 0, 9.25), (12.5, 1.25, 10.5), -22.5, 1),
        stick((7, 1.25, 3.5), (8.5, 2.75, 12.5), 22.5, 2),     # one lying across them
        stick((9.5, 0, 2.5), (13.5, 1, 3.5), 45, 3),           # little ones around
        stick((3.5, 0, 10.5), (4.5, 1, 14), -22.5, 4),
    ],
    "stick_pile_2": [
        stick((5.5, 0, 3), (7, 1.5, 13), -22.5, 1),
        stick((9, 0, 4), (10.25, 1.25, 12), 22.5, 3),
        stick((3.5, 1.25, 7), (12.5, 2.5, 8.5), 0, 0),         # across the two
        stick((10.5, 0, 12), (14, 1, 13), -45, 5),
        stick((2.5, 0, 3.5), (3.5, 1, 7), 0, 2),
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
        model = {"textures": {"0": f"{NS}:item/rpg/twig", "particle": f"{NS}:item/rpg/twig"}, "elements": els, "display": DISPLAY}
        with open(os.path.join(mdir, name + ".json"), "w") as f:
            json.dump(model, f, indent=1)
        with open(os.path.join(idir, "rpg_" + name + ".json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/rpg/{name}"}}, f, indent=2)
    print("wrote", " ".join("rpg_" + n for n in PILES))


def previews(dest, textures):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from PIL import Image
    from render import render
    atlas = Image.open(os.path.join(textures, "assets", NS, "textures", "item", "rpg", "twig.png")).convert("RGBA")
    os.makedirs(dest, exist_ok=True)
    sheet = Image.new("RGBA", (440 * len(PILES), 440), (46, 58, 46, 255))
    for i, els in enumerate(PILES.values()):
        flat = json.loads(json.dumps(els))
        for e in flat:
            for f in e["faces"].values():
                u = f["uv"]
                f["uv"] = [min(u[0], u[2]), min(u[1], u[3]), max(u[0], u[2]), max(u[1], u[3])]
        sheet.alpha_composite(render(flat, atlas, yaw=325, pitch=30, scale=22, size=(440, 440), bg=(46, 58, 46, 255)), (i * 440, 0))
    sheet.save(os.path.join(dest, "stick_piles.png"))


if __name__ == "__main__":
    write(sys.argv[1])
    if "--previews" in sys.argv:
        k = sys.argv.index("--previews")
        previews(sys.argv[k + 1], sys.argv[k + 2])
