"""Imports samus2002's RPG Essentials Vol. 1 (a bought model pack) into the HarvestMC pack as plain item models.

The pack is not in this repository (it is a paid product; its terms allow using it on our server, not passing the
files around), so this script reads it from the folder it was unzipped to and writes an overlay that goes into the
pack zip players download:

    python3 rpg_import.py <unzipped pack folder> <out dir> [--previews <dir>]

  resourcepack (for players)/.../rpg_essentials_1_model/<name>.json   items (twig, rock, bars, keys, runes, coin):
      copied as harvestmc:item/rpg/<name>, textures to harvestmc:item/rpg/<name>.png
  ModelEngine/blueprints/<name>.bbmodel   the placed objects (ores, pebbles, log, boulder, vases, chests, barrels,
      runestones): ModelEngine models, turned into one static item model each (the body bone; the hitbox bone is
      left out, it is the plugin's Interaction box). Their texture is embedded in the file.

Every model gets an item definition harvestmc:rpg_<name> (items/rpg_<name>.json), which is what the plugin puts on
an item or an ItemDisplay. The emissive textures (*_e, OptiFine only) are skipped.
"""
import base64
import io
import json
import os
import sys

from PIL import Image

NS = "harvestmc"
SKIP_BONES = {"hitbox"}


def rel(*parts):
    return os.path.join(*parts)


def save_item_def(out, name, model):
    d = rel(out, "assets", NS, "items")
    os.makedirs(d, exist_ok=True)
    with open(rel(d, f"rpg_{name}.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:model", "model": model}}, f, indent=2)


def import_items(src, out):
    """The pack's own item models: same elements and displays, textures moved to our namespace."""
    base = rel(src, "resourcepack (for players)", "assets", "minecraft")
    models = rel(base, "models", "rpg_essentials_1_model")
    textures = rel(base, "textures", "rpg_essentials_1_texture")
    mdir = rel(out, "assets", NS, "models", "item", "rpg")
    tdir = rel(out, "assets", NS, "textures", "item", "rpg")
    os.makedirs(mdir, exist_ok=True)
    os.makedirs(tdir, exist_ok=True)
    names = []
    for fn in sorted(os.listdir(models)):
        if not fn.endswith(".json"):
            continue
        name = fn[:-5]
        with open(rel(models, fn)) as f:
            model = json.load(f)
        model.pop("credit", None)
        texs = {}
        for key, ref in model.get("textures", {}).items():
            tex = ref.split("/")[-1]
            texs[key] = f"{NS}:item/rpg/{tex}"
            png = rel(textures, tex + ".png")
            if os.path.exists(png):
                Image.open(png).save(rel(tdir, tex + ".png"))
                meta = png + ".mcmeta"
                if os.path.exists(meta):
                    with open(meta) as a, open(rel(tdir, tex + ".png.mcmeta"), "w") as b:
                        b.write(a.read())
        model["textures"] = texs
        with open(rel(mdir, fn), "w") as f:
            json.dump(model, f, indent=1)
        save_item_def(out, name, f"{NS}:item/rpg/{name}")
        names.append(name)
    return names


AXES = "xyz"
ALLOWED = (-45.0, -22.5, 0.0, 22.5, 45.0)


def bb_rotation(el, warn):
    rot = el.get("rotation") or [0, 0, 0]
    rot = [float(r) for r in rot]
    axes = [i for i in range(3) if abs(rot[i]) > 1e-6]
    if not axes:
        return None
    if len(axes) > 1:
        warn.append(f"{el.get('name')}: rotation on {len(axes)} axes, kept the largest")
        axes = [max(axes, key=lambda i: abs(rot[i]))]
    i = axes[0]
    angle = rot[i]
    if angle not in ALLOWED:
        snapped = min(ALLOWED, key=lambda a: abs(a - angle))
        warn.append(f"{el.get('name')}: angle {angle} snapped to {snapped}")
        angle = snapped
    o = el.get("origin", [0, 0, 0])
    return {"angle": angle, "axis": AXES[i], "origin": [round(o[0] + 8, 4), round(o[1], 4), round(o[2] + 8, 4)]}


def bones(outliner, elements_by_id, skip=False):
    """The elements of every bone except the hitbox, in outliner order."""
    out = []
    for node in outliner:
        if isinstance(node, dict):
            out += bones(node.get("children", []), elements_by_id, skip or node.get("name", "").lower() in SKIP_BONES)
        elif not skip and node in elements_by_id:
            out.append(elements_by_id[node])
    return out


def import_blueprint(path, out, warn):
    with open(path) as f:
        bb = json.load(f)
    name = os.path.splitext(os.path.basename(path))[0]
    res = bb.get("resolution", {"width": 16, "height": 16})
    rw, rh = res["width"], res["height"]
    # textures: index -> our id; emissive ones are dropped
    tex_ids = {}
    tdir = rel(out, "assets", NS, "textures", "item", "rpg")
    os.makedirs(tdir, exist_ok=True)
    for i, t in enumerate(bb.get("textures", [])):
        tname = t.get("name", f"{name}_{i}").replace(".png", "")
        if tname.endswith("_e"):
            continue
        src = t.get("source", "")
        if not src.startswith("data:image/png;base64,"):
            warn.append(f"{name}: texture {tname} is not embedded")
            continue
        im = Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))).convert("RGBA")
        tid = f"bb_{tname}"
        im.save(rel(tdir, tid + ".png"))
        tex_ids[i] = tid
    by_id = {e["uuid"]: e for e in bb["elements"]}
    els = []
    for el in bones(bb.get("outliner", []), by_id):
        if el.get("type", "cube") != "cube" or el.get("visibility") is False:
            continue
        inf = float(el.get("inflate", 0) or 0)
        a = [el["from"][0] - inf + 8, el["from"][1] - inf, el["from"][2] - inf + 8]
        b = [el["to"][0] + inf + 8, el["to"][1] + inf, el["to"][2] + inf + 8]
        faces = {}
        for side, face in el.get("faces", {}).items():
            ti = face.get("texture")
            if ti is None or ti is False or ti not in tex_ids:
                continue
            u = face["uv"]
            f = {"uv": [round(u[0] * 16 / rw, 4), round(u[1] * 16 / rh, 4), round(u[2] * 16 / rw, 4), round(u[3] * 16 / rh, 4)],
                 "texture": f"#{tex_ids[ti]}"}
            if face.get("rotation"):
                f["rotation"] = face["rotation"]
            faces[side] = f
        if not faces:
            continue
        e = {"from": [round(v, 4) for v in a], "to": [round(v, 4) for v in b], "faces": faces}
        r = bb_rotation(el, warn)
        if r:
            e["rotation"] = r
        els.append(e)
    used = sorted({f["texture"][1:] for e in els for f in e["faces"].values()})
    model = {
        "textures": {**{t: f"{NS}:item/rpg/{t}" for t in used}, "particle": f"{NS}:item/rpg/{used[0]}" if used else ""},
        "elements": els,
        "display": {
            "gui": {"rotation": [30, 225, 0], "translation": [0, 0, 0], "scale": [0.6, 0.6, 0.6]},
            "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.4, 0.4, 0.4]},
            "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
            "thirdperson_righthand": {"rotation": [75, 45, 0], "translation": [0, 2.5, 0], "scale": [0.375, 0.375, 0.375]},
            "firstperson_righthand": {"rotation": [0, 45, 0], "translation": [0, 0, 0], "scale": [0.4, 0.4, 0.4]},
        },
    }
    if any(not -16 <= v <= 32 for e in els for v in e["from"] + e["to"]):
        warn.append(f"{name}: skipped, it is bigger than an item model may be")
        return None, None
    mdir = rel(out, "assets", NS, "models", "item", "rpg")
    os.makedirs(mdir, exist_ok=True)
    with open(rel(mdir, name + ".json"), "w") as f:
        json.dump(model, f, indent=1)
    save_item_def(out, name, f"{NS}:item/rpg/{name}")
    return name, model


def previews(out, names, dest):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from render import render  # noqa: E402
    os.makedirs(dest, exist_ok=True)
    tiles = []
    for name in names:
        with open(rel(out, "assets", NS, "models", "item", "rpg", name + ".json")) as f:
            model = json.load(f)
        # one atlas with every texture of the model stacked, faces remapped onto it
        texs = model["textures"]
        ims, offs, y = {}, {}, 0
        for key, ref in texs.items():
            if key == "particle":
                continue
            im = Image.open(rel(out, "assets", NS, "textures", "item", "rpg", ref.split("/")[-1] + ".png")).convert("RGBA")
            ims[key], offs[key] = im, y
            y += im.height
        w = max(im.width for im in ims.values())
        atlas = Image.new("RGBA", (w, y))
        for key, im in ims.items():
            atlas.paste(im, (0, offs[key]))
        els = []
        for e in model["elements"]:
            e2 = json.loads(json.dumps(e))
            for side, f in e2["faces"].items():
                key = f["texture"][1:]
                im = ims[key]
                sx, sy = im.width / 16, im.height / 16
                u = f["uv"]
                k = 16 / atlas.width                # the renderer reads uv as 16ths of the atlas width
                f["uv"] = [min(u[0], u[2]) * sx * k, (min(u[1], u[3]) * sy + offs[key]) * k,   # the preview renderer
                           max(u[0], u[2]) * sx * k, (max(u[1], u[3]) * sy + offs[key]) * k]   # cannot mirror
            els.append(e2)
        try:
            tiles.append((name, render(els, atlas, yaw=325, pitch=25, scale=11, size=(220, 220), bg=(46, 58, 46, 255))))
        except Exception as ex:  # noqa: BLE001
            print("preview failed", name, ex)
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * 220, max(1, rows) * 220), (46, 58, 46, 255))
    for i, (_, t) in enumerate(tiles):
        sheet.alpha_composite(t, ((i % cols) * 220, (i // cols) * 220))
    sheet.save(rel(dest, "rpg.png"))
    print("previews:", " ".join(n for n, _ in tiles))


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    warn = []
    items = import_items(src, out)
    blue = rel(src, "ModelEngine", "blueprints")
    placed = [n for n in (import_blueprint(rel(blue, fn), out, warn)[0] for fn in sorted(os.listdir(blue)) if fn.endswith(".bbmodel")) if n]
    print(len(items), "items:", " ".join(items))
    print(len(placed), "objects:", " ".join(placed))
    for w in warn:
        print("warn:", w)
    if "--previews" in sys.argv:
        previews(out, placed + ["twig", "rock", "bar_iron"], sys.argv[sys.argv.index("--previews") + 1])
