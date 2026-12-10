"""Pet rarity models: every pet animal (cow, pig, lamb, chick from pets.py) once per rarity. Every rarity wears the
same coat, the animal as it is in pets.py; a rarity shows only by the glow round the pet out in the world, in the
rarity's colour (pet_glow.py). Common pets have none. Only the rig parts carry the glow, so the menus' pictures
(which use the whole model) stay clean; the menus show the rarity by their coloured tiles.

Every box has all six faces and every texture pixel is solid, so nothing is see-through from any side; check() proves
it for every model and part before anything is written.

Models pet_<animal>_<rarity> and their rig parts pet_<animal>_<rarity>_<part> (body, head, leg0.., tail, wing0..),
so the plugin's rig (pets.animals.<animal>.rig) moves them all the same way, and pet_<animal>_shadow (the animal in
dark blue, for the reveal's spinning shadow).

Standalone: python3 pet_rarities.py <out dir> [--previews <dir>]. Original art painted in code.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
import pet_glow  # noqa: E402
import pets  # noqa: E402
from lib import rgb  # noqa: E402
from PIL import Image  # noqa: E402

NS = "harvestmc"
RARITIES = ["common", "uncommon", "rare", "epic", "legendary"]


class Solid(lib.Model):
    """A Model whose boxes always get all six faces (pets.py leaves some undersides out)."""

    def box(self, a, b, mat, rot=None, skip=("down",), label=""):
        return super().box(a, b, mat, rot=rot, skip=(), label=label)

    def finalize(self, *a, **k):
        """Paints under paint_name (the texture noise is seeded by the model's name), so every rarity of an animal
        gets exactly the same texture."""
        real = self.name
        self.name = getattr(self, "paint_name", real)
        try:
            return super().finalize(*a, **k)
        finally:
            self.name = real


def look(animal, rarity):
    """The animal in one rarity: the same coat for every rarity (the glow is added to its rig parts)."""
    orig_model = pets.Model
    pets.Model = Solid
    try:
        m = pets.ANIMALS[animal]()
    finally:
        pets.Model = orig_model
    m.name = f"pet_{animal}_{rarity}"
    m.paint_name = f"pet_{animal}_common"
    m.p("body")
    return m


def shadow(animal):
    """pet_<animal>_shadow: the animal as a dark blue shadow (the reveal spins it while the rarity rolls),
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
    """Adds the rarity glow to each rig part model (written by pets.write_parts): one outline round the whole animal."""
    _, glow = glow_view(m, els)
    if not glow:
        return
    for part, g in glow.items():
        path = os.path.join(a, "models/item", f"{m.name}_{part}.json")
        model = json.load(open(path))
        model["textures"]["g"] = pet_glow.tex_ref(rarity_of(m))
        model["elements"] = model["elements"] + g
        with open(path, "w") as f:
            json.dump(model, f, indent=1)
    m.glow_planes = sum(len(g) for g in glow.values())


def glow_view(m, els):
    """(solid els, {part: glow els}) for the animal as it stands; no glow for common."""
    r = rarity_of(m)
    if r is None:
        return els, {}
    ys = [v for e in els for v in (e["from"][1], e["to"][1])]
    # tails and wings get no glow of their own (their rings would lie over the body)
    parts = {part: [e for e, p in zip(els, m.parts) if p == part] for part in dict.fromkeys(m.parts)
             if part != "tail" and not part.startswith("wing")}
    return els, pet_glow.outline(parts, r, (min(ys), max(ys)))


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
