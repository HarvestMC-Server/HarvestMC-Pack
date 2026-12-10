"""Pet rarity looks: every pet animal (cow, pig, lamb, chick from pets.py) in five looks, one per rarity. The shape
never changes (the same boxes, parts and joints as pets.py); a rarity shows in its colours:

  common      the animal as it is in pets.py
  uncommon    another farm coat (Holstein cow, spotted pig, cream-faced brown lamb, white hen) and a green collar
  rare        a third farm coat (Jersey cow, ginger pig, white-faced black sheep, fluffy yellow chick), a blue collar and
              shiny eyes
  epic        a dreamy coat with tiny star flecks (midnight cow, cotton-candy pig, lilac cloud lamb, lilac chick), a
              purple collar and shiny eyes
  legendary   a golden coat with glitter (the golden fleece for the lamb), a gold collar and shiny eyes

The collar is a thin band painted round the neck (it sits a hair outside the body, so the outline stays the same).
Every box has all six faces and every texture pixel is solid, so nothing is see-through from any side; check() proves
it for every model and part before anything is written.

Models pet_<animal>_<rarity> and their rig parts pet_<animal>_<rarity>_<part> (body, head, leg0.., tail, wing0..),
so the plugin's rig (pets.animals.<animal>.rig) moves them all the same way, and pet_<animal>_shadow (the common
animal in dark blue, for the reveal's spinning shadow). Out in the world a pet shows its rarity by a glow in the
rarity's colour (pet_glow.py): only the rig parts carry it, so the menus' pictures (which use the whole model) stay
clean. Common pets have none.

Standalone: python3 pet_rarities.py <out dir> [--previews <dir>]. Original art painted in code.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
import pet_glow  # noqa: E402
import pets  # noqa: E402
from lib import P, ov_draw, rgb  # noqa: E402
from PIL import Image  # noqa: E402

NS = "harvestmc"
RARITIES = ["common", "uncommon", "rare", "epic", "legendary"]

COATS = {
    "cow": {
        "uncommon": {"coat": "#f3f0ea", "coat2": "#e4dfd5", "patch": "#2b272b", "sock": "#2b272b", "muzzle": "#f0b9b4",
                     "lip": "#f6d2cd", "ear_in": "#f0a3ad"},
        "rare": {"coat": "#c98a4b", "coat2": "#b5763b", "patch": "#f3e6cf", "sock": "#f3e6cf", "muzzle": "#f0d4b4",
                 "lip": "#f7e2c9", "nostril": "#6b4228", "horn": "#efe3c4"},
        "epic": {"coat": "#3c427e", "coat2": "#323770", "patch": "#f4f1ff", "sock": "#f4f1ff", "muzzle": "#c9b8f2",
                 "lip": "#ddd0fb", "nostril": "#5a4590", "horn": "#ffe58a", "ear_in": "#c9b8f2"},
        "legendary": {"coat": "#f2c23a", "coat2": "#e0a92a", "patch": "#fff4c2", "sock": "#fff4c2", "muzzle": "#ffe3a3",
                      "lip": "#fff0c8", "nostril": "#a8741a", "horn": "#fff7d6", "ear_in": "#f7b24a"},
    },
    "pig": {
        "uncommon": {"skin": "#f6c9bf", "dark": "#7a5340", "light": "#fad8d0", "snout": "#f7c2b8", "nostril": "#a8506c",
                     "hoof": "#7a5340"},
        "rare": {"skin": "#df8f4f", "dark": "#c9773d", "light": "#eba86c", "snout": "#f3b48d", "nostril": "#8a4424",
                 "hoof": "#a85d2c"},
        "epic": {"skin": "#c9a6ff", "dark": "#ffa6d8", "light": "#dcc2ff", "snout": "#ffc6e8", "nostril": "#8a4fb0",
                 "hoof": "#a07ad6"},
        "legendary": {"skin": "#f2c23a", "dark": "#e0a92a", "light": "#ffe17a", "snout": "#ffe3a3", "nostril": "#a8741a",
                      "hoof": "#c98b16"},
    },
    "lamb": {
        "uncommon": {"wool": "#a8774f", "wool2": "#936541", "face": "#f0dcc8", "face2": "#e3cab3", "eye_ring": "#f0dcc8",
                     "ear_in": "#f0a3ad"},
        "rare": {"wool": "#3c3843", "wool2": "#2f2c35", "face": "#f2ede5", "face2": "#e4ddd2", "eye_ring": "#f2ede5",
                 "ear_in": "#f0a3ad"},
        "epic": {"wool": "#e3c6ff", "wool2": "#cfaaf5", "face": "#5b3f7c", "face2": "#6a4b8c", "eye_ring": "#efe3ff",
                 "ear_in": "#ff9fd2"},
        "legendary": {"wool": "#f7cf4a", "wool2": "#e8b630", "face": "#5a3a12", "face2": "#6b4718", "eye_ring": "#fff1c2",
                      "ear_in": "#f7b24a"},
    },
    "chick": {
        "uncommon": {"body": "#f4f1ea", "dark": "#dcd6ca", "light": "#ffffff", "tail": "#e4ded2"},
        "rare": {"body": "#ffd54a", "dark": "#f0bd2a", "light": "#ffe680", "tail": "#f0b020", "leg": "#f59a2a",
                 "beak": "#f59a2a", "beak2": "#d9801c"},
        "epic": {"body": "#bba0ff", "dark": "#9c7de8", "light": "#d4c0ff", "tail": "#7f5dd8", "comb": "#ff6fae",
                 "comb2": "#e0508f"},
        "legendary": {"body": "#f2c23a", "dark": "#d9a226", "light": "#ffe17a", "tail": "#c98b16", "comb": "#ff5a3a",
                      "comb2": "#d83c22", "beak": "#fff1c2", "beak2": "#f2d48a"},
    },
}

# the neck: body half-width, bottom, top, and the z just behind the head
NECK = {
    "cow": {"bx": 4.0, "by0": 4.0, "by1": 11.0, "nz": -2.0},
    "pig": {"bx": 4.0, "by0": 4.0, "by1": 11.0, "nz": -2.0},
    "lamb": {"bx": 4.5, "by0": 4.2, "by1": 11.6, "nz": -2.0},
    "chick": {"bx": 3.2, "by0": 3.0, "by1": 9.4, "nz": -0.4},
}
COLLAR = {"uncommon": ("#4fbf4a", "#7ad673"), "rare": ("#3b8fe8", "#7cc0ff"), "epic": ("#8b4fd8", "#b583f0"),
          "legendary": ("#f7c531", "#fff0a0")}
SHINY = {"rare", "epic", "legendary"}
FLECKS = {"epic": ("#fff6c8", 0.035), "legendary": ("#ffffff", 0.05)}
MAIN = {"cow": "coat", "pig": "skin", "lamb": "wool", "chick": "body"}


class Solid(lib.Model):
    """A Model whose boxes always get all six faces (pets.py leaves some undersides out)."""

    def box(self, a, b, mat, rot=None, skip=("down",), label=""):
        return super().box(a, b, mat, rot=rot, skip=(), label=label)


def collar(m, animal, rarity):
    if rarity not in COLLAR:
        return
    n = NECK[animal]
    g = 0.12
    base, light = COLLAR[rarity]
    m.p("body")
    m.box((-n["bx"] - g, n["by0"] - g, n["nz"]), (n["bx"] + g, n["by1"] + g, n["nz"] + 1.2), pets.coat(base, None, light, cell=1.6, var=0.04))


def flecks(color, chance, seed):
    """Tiny one-pixel stars (epic) or glitter (legendary) over a coat."""
    def f(d, ctx):
        r = random.Random(seed * 31 + round(ctx.w * 7) + round(ctx.h * 13))
        n = 1.0 / lib.DENSITY
        y = 0.0
        while y < ctx.h:
            x = 0.0
            while x < ctx.w:
                if r.random() < chance:
                    pets.px_rect(d, ctx, x, y, n, n, color)
                x += n
            y += n
    return ov_draw(lambda d, ctx, img: f(d, ctx))


def look(animal, rarity):
    fn = pets.ANIMALS[animal]
    base = dict(pets.PALETTES[animal])
    orig_coat, orig_eyes, orig_model = pets.coat, pets.eyes, pets.Model
    pal = {**base, **COATS[animal].get(rarity, {})}
    if rarity in FLECKS:
        main = pal[MAIN[animal]]
        color, chance = FLECKS[rarity]

        def coat(c, *a, **k):
            mat = orig_coat(c, *a, **k)
            return P(mat, flecks(color, chance, k.get("seed", 0))) if c == main else mat
        pets.coat = coat
    if rarity in SHINY:
        def eyes(*rects, color=pets.EYE):
            glints = [(x + 0.1, y + 0.1, 1.0 / lib.DENSITY, 1.0 / lib.DENSITY) for (x, y, w, h) in rects]
            dark, glint = orig_eyes(*rects, color=color), orig_eyes(*glints, color="#ffffff")

            def both(img, ctx):
                dark(img, ctx)
                glint(img, ctx)
            return both
        pets.eyes = eyes
    pets.Model = Solid
    try:
        pets.PALETTES[animal] = pal
        m = fn()
    finally:
        pets.PALETTES[animal] = base
        pets.coat, pets.eyes, pets.Model = orig_coat, orig_eyes, orig_model
    m.name = f"pet_{animal}_{rarity}"
    collar(m, animal, rarity)
    m.p("body")
    return m


def shadow(animal):
    """pet_<animal>_shadow: the common animal as a dark blue shadow (the reveal spins it while the rarity rolls),
    still shaded a little so its shape reads. Recoloured after finalize, so it is just as solid."""
    m = look(animal, "common")
    m.name = f"pet_{animal}_shadow"
    m.recolor = True
    return m


def darken(atlas):
    px = atlas.load()
    for y in range(atlas.height):
        for x in range(atlas.width):
            r, g, b, a = px[x, y]
            if a:
                v = (r * 0.3 + g * 0.59 + b * 0.11) / 255
                k = 0.75 + 0.5 * v
                px[x, y] = (round(34 * k), round(28 * k), round(70 * k), 255)


def all_models():
    return [look(a, r) for a in pets.ANIMALS for r in RARITIES] + [shadow(a) for a in pets.ANIMALS]


FACES = ("north", "south", "east", "west", "up", "down")


def check(name, atlas, els):
    """Every element has six faces and every pixel those faces use is fully solid."""
    W = atlas.width
    px = atlas.load()
    for e in els:
        missing = [f for f in FACES if f not in e["faces"]]
        assert not missing, (name, e["name"], "missing faces", missing)
        for f, face in e["faces"].items():
            u0, v0, u1, v1 = face["uv"]
            x0, y0, x1, y1 = (round(u0 / 16 * W), round(v0 / 16 * W), round(u1 / 16 * W), round(v1 / 16 * W))
            for y in range(min(y0, y1), max(y0, y1)):
                for x in range(min(x0, x1), max(x0, x1)):
                    assert px[x, y][3] == 255, (name, e["name"], f, "see-through pixel", x, y, px[x, y])
    return True


def write_assets(out):
    a = os.path.join(out, "assets", NS)
    for d in ("models/item", "items", "textures/item"):
        os.makedirs(os.path.join(a, d), exist_ok=True)
    models = all_models()
    for m in models:
        atlas, els = m.finalize()
        apx = atlas.load()
        for y in range(atlas.height):
            for x in range(atlas.width):
                r_, g_, b_, a_ = apx[x, y]
                if a_ not in (0, 255):
                    apx[x, y] = (r_, g_, b_, 255) if a_ >= 128 else (0, 0, 0, 0)
        if getattr(m, "recolor", False):
            darken(atlas)
        check(m.name, atlas, els)
        atlas.save(os.path.join(a, "textures/item", f"{m.name}.png"))
        with open(os.path.join(a, "models/item", f"{m.name}.json"), "w") as f:
            json.dump({"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": els,
                       "display": pets.display_for(m)}, f, indent=1)
        with open(os.path.join(a, "items", f"{m.name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{m.name}"}}, f, indent=2)
        if not getattr(m, "recolor", False):
            pets.write_parts(a, m, els)
            glow_parts(a, m, els)
    pet_glow.write_textures(a)
    print("checked", len(models), "models: all faces present, no see-through pixels")
    return models


def rarity_of(m):
    r = m.name.rsplit("_", 1)[1]
    return r if r in pet_glow.GLOW else None


def glow_parts(a, m, els):
    """Adds the rarity glow to each rig part model (written by pets.write_parts)."""
    r = rarity_of(m)
    if r is None:
        return
    ys = [v for e in els for v in (e["from"][1], e["to"][1])]
    n = 0
    for part in dict.fromkeys(m.parts):
        sub = [e for e, p in zip(els, m.parts) if p == part]
        path = os.path.join(a, "models/item", f"{m.name}_{part}.json")
        model = json.load(open(path))
        glow = pet_glow.shells(sub, r, (min(ys), max(ys)))
        model["textures"]["g"] = pet_glow.tex_ref(r)
        model["elements"] = model["elements"] + glow
        with open(path, "w") as f:
            json.dump(model, f, indent=1)
        n += len(glow)
    m.glow_planes = n


def glow_view(m, els):
    """The whole animal with every part's glow, for previews: (solid els, glow els)."""
    r = rarity_of(m)
    if r is None:
        return els, []
    ys = [v for e in els for v in (e["from"][1], e["to"][1])]
    glow = []
    for part in dict.fromkeys(m.parts):
        glow += pet_glow.shells([e for e, p in zip(els, m.parts) if p == part], r, (min(ys), max(ys)))
    return els, glow


def previews(models, out):
    from render import render
    from PIL import ImageDraw
    os.makedirs(out, exist_ok=True)
    by = {m.name: m for m in models}
    size = 220
    bg = (46, 58, 46, 255)
    head = 34
    views = (325, 145)
    sheet = Image.new("RGBA", (len(RARITIES) * size, len(pets.ANIMALS) * size * len(views) // 2 + head), bg)
    d = ImageDraw.Draw(sheet)
    cols = {"common": "#D2D2D2", "uncommon": "#6EE36E", "rare": "#4FB2FF", "epic": "#C77DFF", "legendary": "#FFC233"}
    for c, r in enumerate(RARITIES):
        d.text((c * size + size // 2 - len(r) * 3, 12), r.upper(), fill=rgb(cols[r]) + (255,))
    for row, a in enumerate(pets.ANIMALS):
        for c, r in enumerate(RARITIES):
            m = by[f"pet_{a}_{r}"]
            big = render(m.els, m.atlas, yaw=views[0], pitch=14, scale=12, size=(size, size), bg=bg)
            back = render(m.els, m.atlas, yaw=views[1], pitch=-12, scale=5, size=(90, 90), bg=bg)
            sheet.alpha_composite(big, (c * size, head + row * size))
            sheet.alpha_composite(back, (c * size + size - 92, head + row * size + size - 92))
    sheet.save(os.path.join(out, "pet_rarities.png"))
    return sheet


if __name__ == "__main__":
    ms = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(ms, sys.argv[sys.argv.index("--previews") + 1])
    print(len(ms), "models")
