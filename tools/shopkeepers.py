"""Shopkeepers for the spawn town: Blacksmith Brock (his own look, he borrowed Builder Bob's), a pet keeper and a tailor.

Same parts and proportions as the cast in npcs.py, so the NPC rig (rig.py classify_npc) animates them the same way:
anything held in the right hand stays inside x 3.8..7.4 so it swings with the arm.

    python3 tools/shopkeepers.py <out dir>            writes the models, rig parts and rig.json entries
    python3 tools/shopkeepers.py --preview <png>      renders the three next to Farmer Fern and Builder Bob
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from lib import Model, P, paint, cloth, fur, straw, planks, metal, glass, ov_rect, ov_stripe, ov_dots, ov_frame, ov_draw, rgb  # noqa: E402
from npcs import face_tex, legs, torso, arms, head, hair, beard, mustache  # noqa: E402

NAMES = ("npc_blacksmith", "npc_petkeeper", "npc_tailor")


def blacksmith():
    """Brock: burly, ginger beard, red bandana, a big leather apron and a smithing hammer."""
    m = Model("npc_blacksmith", 112)
    skin = "#e0a77c"
    tee = paint("#4f535b", noise=5)
    trousers = P(cloth("#3b3328", 1, 5), ov_stripe("#2f291f", 0.5, 0.3, True))
    boot = paint("#2a1d12", noise=3)
    leather = paint("#8a5230", noise=6)
    legs(m, "m", trousers, boot, 3.8)
    torso(m, "m", tee, tee, tee, belt=None, bulk=0.6)
    # the apron: bib and skirt down to the knees, a pocket, straps over the shoulders and round the back
    m.box((-4.5, 6.4, -3.15), (4.5, 20.6, -2.65), P(leather, ov_rect("#6a3c20", 2.2, 6.2, 4.6, 2.6), ov_rect("#c9962f", 1.0, 0.6, 0.5, 0.5), ov_rect("#c9962f", 7.5, 0.6, 0.5, 0.5)), skip=())
    for s in (-1, 1):
        m.box((s * 3.0 - 0.6, 19.0, -3.0), (s * 3.0 + 0.6, 22.1, 3.0), leather, skip=())
    m.box((-4.7, 14.2, 2.6), (4.7, 15.0, 3.0), leather, skip=())
    # soot smudges on the shirt sleeves come from the glove cuffs; thick gloves for the forge
    arms(m, "m", tee, paint(skin, noise=3), glove=paint("#5a3418", noise=4), cuff=paint("#6a3c20", noise=4))
    head(m, skin, face_tex(skin, "#3a6ea8", False, "#b5502a", stubble="#b5502a"), True, "#9a4f47", 1.1)
    beard(m, "#c8642c", True)
    mustache(m, "#d8743a", 4.0)
    m.box((-3.6, 21.0, -4.5), (3.6, 22.4, -3.7), fur("#c8642c", None, 3, 0.6, 5), skip=())
    bandana = paint("#c0392b", noise=4)
    m.box((-3.95, 27.6, -3.95), (3.95, 29.9, 3.95), P(bandana, ov_dots("#f4f0e6", 3, 1)), skip=())
    m.box((-0.9, 26.9, 3.9), (0.9, 28.4, 4.8), bandana, skip=())
    m.box((-1.3, 24.8, 4.2), (-0.3, 27.0, 4.7), bandana, skip=())
    m.box((0.3, 25.3, 4.2), (1.3, 27.0, 4.7), bandana, skip=())
    # the smithing hammer in the right hand: short thick handle, a dark iron head with a bright striking face
    m.box((5.0, 4.6, -2.3), (5.8, 11.4, -1.5), planks("#a8743e", 1.4, True), skip=())
    m.box((4.95, 8.6, -2.35), (5.85, 9.0, -1.45), paint("#6b4226", noise=2), skip=())
    m.box((4.3, 2.4, -4.6), (6.5, 4.8, 0.8), metal("#9aa0a8"), skip=())
    m.box((4.25, 2.35, -4.7), (6.55, 4.85, -4.2), metal("#e2e6ea"), skip=())
    m.box((4.25, 2.35, 0.4), (6.55, 4.85, 0.9), metal("#e2e6ea"), skip=())
    m.box((4.25, 3.3, -1.0), (6.55, 3.9, -0.6), metal("#5a5f66"), skip=())
    return m


def petkeeper():
    """Penny: curly orange bob with a star clip, mint dungarees with paw prints, a basket with a speckled pet egg."""
    m = Model("npc_petkeeper", 113)
    skin = "#f2c29c"
    mint = "#5fb59a"

    def paws(d, c, img):
        # little paw prints: a pad and three toes, a darker mint
        col = rgb("#3f8f76") + (255,)
        for (u, v) in ((0.22, 0.30), (0.68, 0.55), (0.30, 0.80)):
            x, y = int(u * c.pw), int(v * c.ph)
            r = max(1, c.pw // 24)
            d.ellipse([x - r * 2, y - r, x + r * 2, y + r * 2], fill=col)
            for dx in (-2, 0, 2):
                d.ellipse([x + dx * r - r // 2 - 1, y - r * 3, x + dx * r + r // 2 + 1, y - r * 2], fill=col)

    dung = P(cloth(mint, 1, 5), ov_draw(paws))
    shirt = P(cloth("#fff1c4", 1, 4), ov_stripe("#f3d98a", 0.5, 0.3, False))
    legs(m, "f", P(cloth(mint, 1, 5), ov_stripe("#4d9c83", 0.5, 0.3, True)), paint("#c0392b", noise=3), 3.6, tall=True)
    torso(m, "f", P(shirt, ov_rect(mint, 1.2, 0.0, 4.6, 8.5)), shirt, shirt, belt=paint("#7a4a28"))
    m.box((-2.6, 10.8, -2.5), (2.6, 17.4, -2.25), dung, skip=())
    for s in (-1, 1):
        m.box((s * 2.3 - 0.4, 17.4, -2.5), (s * 2.3 + 0.4, 22.0, 2.5), paint(mint, noise=3), skip=())
        m.box((s * 2.3 - 0.5, 16.6, -2.6), (s * 2.3 + 0.5, 17.6, -2.4), metal("#d6a238"), skip=())
    # a treat pouch on the belt with a white bone on it
    m.box((-4.3, 8.4, -2.0), (-3.5, 11.2, 1.2), P(paint("#a8693a", noise=4), ov_rect("#f4f0e6", 0.8, 1.2, 1.6, 0.5)), skip=())
    arms(m, "f", shirt, paint(skin, noise=3), cuff=paint(mint, noise=3))
    head(m, skin, face_tex(skin, "#4a8a3a", True, "#a04a1c", mouth="#c24a5a", freckles=True), True, "#c24a5a", 1.3)
    curl = fur("#e0702c", "#c2571c", 2, 0.5, 6)
    hair(m, "short", "#e0702c", "#c2571c")
    # the bob: curls down to the jaw on both sides and at the back, a fringe and a yellow star clip
    m.box((-4.3, 23.4, -2.6), (-3.7, 28.6, 4.1), curl, skip=())
    m.box((3.7, 23.4, -2.6), (4.3, 28.6, 4.1), curl, skip=())
    m.box((-4.0, 23.4, 3.6), (4.0, 28.0, 4.4), curl, skip=())
    m.box((-4.1, 29.6, -4.1), (4.1, 30.6, 4.1), curl, skip=())
    m.box((-3.95, 27.6, -4.25), (1.2, 28.6, -3.8), curl, skip=())
    m.box((2.0, 27.9, -4.3), (3.3, 29.2, -3.85), paint("#f2c230", noise=2), skip=())
    # the basket in the right hand with a speckled egg (pets hatch from eggs)
    m.box((4.2, 5.4, -4.4), (7.2, 8.6, -1.0), P(straw("#d2a85a"), ov_stripe("#a8803c", 0.5, 0.4, False)), skip=())
    m.box((4.0, 8.4, -4.6), (7.4, 9.0, -0.8), straw("#b8904a"), skip=())
    m.box((4.3, 9.0, -2.9), (4.7, 11.4, -2.5), straw("#b8904a"), skip=())
    m.box((6.7, 9.0, -2.9), (7.1, 11.4, -2.5), straw("#b8904a"), skip=())
    m.box((4.7, 8.8, -3.6), (6.5, 11.0, -1.8), P(paint("#fbf3df", noise=3), ov_dots("#b0703c", 3, 1)), skip=())
    return m


def tailor():
    """Tess: auburn hair, round glasses, a plum waistcoat, a measuring tape round her neck, shears and a pincushion."""
    m = Model("npc_tailor", 114)
    skin = "#b77b55"
    shirt = paint("#f6f2e8", noise=3)
    plum = "#7b3f8c"
    vest = P(cloth(plum, 1, 5), ov_rect("#f6f2e8", 2.9, 5.0, 1.2, 4.0), ov_rect("#d6a238", 3.2, 1.0, 0.6, 0.6), ov_rect("#d6a238", 3.2, 2.6, 0.6, 0.6), ov_rect("#d6a238", 3.2, 4.2, 0.6, 0.6))
    skirt = P(cloth("#3a3a4c", 1, 5), ov_stripe("#4a4a60", 0.3, 0.2, True), ov_stripe("#4a4a60", 0.7, 0.2, True))
    legs(m, "f", paint("#3a3a4c", noise=3), paint("#16140f", noise=3), 2.8)
    torso(m, "f", vest, P(cloth(plum, 1, 5)), P(cloth(plum, 1, 5)), belt=paint("#2a2234"))
    # a skirt over the hips
    m.box((-4.0, 6.2, -2.6), (4.0, 11.0, 2.6), skirt, skip=())
    arms(m, "f", shirt, paint(skin, noise=3), cuff=paint(plum, noise=3))
    # the measuring tape: round the neck and down both sides of the front, with tick marks
    tape = P(paint("#f2c230", noise=2), ov_stripe("#3a2a1c", 0.25, 0.15, False), ov_stripe("#3a2a1c", 0.5, 0.15, False), ov_stripe("#3a2a1c", 0.75, 0.15, False))
    for s in (-1, 1):
        m.box((s * 1.9 - 0.5, 19.0, -2.6), (s * 1.9 + 0.5, 22.25, 2.6), paint("#f2c230", noise=2), skip=())
    m.box((-2.4, 14.0, -2.75), (-1.4, 22.0, -2.45), tape, skip=())
    m.box((1.4, 15.6, -2.75), (2.4, 22.0, -2.45), tape, skip=())
    head(m, skin, face_tex(skin, "#5a3a22", True, "#5a2a1c", mouth="#a83a52"), True, "#a83a52", 1.3)
    hair(m, "long", "#8a3a22", "#6e2c18")
    m.box((-3.95, 28.6, -4.15), (3.95, 29.9, -3.7), fur("#8a3a22", "#6e2c18", 3, 0.62, 5), skip=())
    # round glasses
    for cx in (-1.55, 1.55):
        m.box((cx - 1.0, 26.3, -4.15), (cx + 1.0, 28.1, -3.9), P(glass("#cfeefa", 0), ov_frame("#d6a238", 0.3)), skip=())
    m.box((-0.55, 27.3, -4.1), (0.55, 27.6, -3.95), metal("#d6a238"), skip=())
    # a pencil behind the ear
    m.box((3.75, 26.6, -1.6), (4.25, 27.1, 1.4), paint("#f2c230", noise=2), skip=())
    # a red pincushion on the left wrist with pins
    m.box((-7.2, 11.8, -1.2), (-3.9, 13.4, 1.6), P(paint("#d23b3b", noise=4), ov_dots("#f4f0e6", 3, 1)), skip=())
    # a big spool of pink thread in the right hand, with a loose end
    wood = planks("#c8955a", 1.0, False)
    m.box((4.2, 8.6, -5.2), (7.0, 9.2, -2.4), wood, skip=())
    m.box((4.6, 9.2, -4.8), (6.6, 11.8, -2.8), P(paint("#e8608a", noise=3), ov_stripe("#c94a72", 0.35, 0.15, False), ov_stripe("#c94a72", 0.7, 0.15, False)), skip=())
    m.box((4.2, 11.8, -5.2), (7.0, 12.4, -2.4), wood, skip=())
    m.box((6.6, 7.2, -4.0), (6.9, 10.6, -3.7), paint("#e8608a", noise=2), skip=())
    return m


def all_shopkeepers():
    return [blacksmith(), petkeeper(), tailor()]


# ------------------------------------------------------------------------------------------ export

def _helpers(assets):
    import ast
    import math
    src = open(os.path.join(HERE, "build.py"), encoding="utf-8").read()
    keep = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name in {"write", "write_json", "item_def", "display_for", "cull_faces", "shift_part"}:
            keep.append(node)
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in {"NS", "OPP", "AX", "STATS"} for t in node.targets):
            keep.append(node)
    ns = {"os": os, "json": json, "math": math, "ASSETS": assets}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "build.py", "exec"), ns)
    return ns


def export(out):
    import rig
    for n in NAMES:
        rig.PIVOTS[n] = rig.PIVOTS["npc_old_mcdonald"]
        rig.CLASSIFIERS[n] = rig.classify_npc
    assets = os.path.join(out, "assets", "harvestmc")
    B = _helpers(assets)
    NS = B["NS"]
    tex_dir = os.path.join(assets, "textures", "item")
    os.makedirs(tex_dir, exist_ok=True)
    rig_json = {}
    for m in all_shopkeepers():
        atlas, els = m.finalize()
        px = atlas.load()
        for y in range(atlas.height):
            for x in range(atlas.width):
                r, g, b, a = px[x, y]
                if a not in (0, 255):
                    px[x, y] = (r, g, b, 255) if a >= 128 else (0, 0, 0, 0)
        atlas.save(os.path.join(tex_dir, f"{m.name}.png"))
        tex = {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}
        B["write_json"](os.path.join(assets, "models", "item", f"{m.name}.json"), {"textures": tex, "elements": els, "display": B["display_for"](m)})
        B["write_json"](os.path.join(assets, "items", f"{m.name}.json"), B["item_def"](m.name))
        rg = rig.rig_for(m)
        lab = [None] * len(els)
        for part, info in rg.items():
            for i in info["elements"]:
                lab[i] = part
        B["cull_faces"](els, lab)
        rig_json[m.name] = {"parts": {}}
        for part, info in rg.items():
            pid = f"{m.name}__{part}"
            entry = {k: v for k, v in info.items() if k != "elements"}
            entry["model"] = pid
            entry["centered"] = part != "body"
            rig_json[m.name]["parts"][part] = entry
            sub = B["shift_part"](els, info["elements"], info["pivot"]) if part != "body" else [els[i] for i in info["elements"]]
            B["write_json"](os.path.join(assets, "models", "item", f"{pid}.json"), {"textures": tex, "elements": sub})
            B["write_json"](os.path.join(assets, "items", f"{pid}.json"), B["item_def"](pid))
        print(m.name, "elements", len(els), "parts", {p: len(i["elements"]) for p, i in rg.items()}, "atlas", atlas.size)
    with open(os.path.join(out, "rig_shopkeepers.json"), "w") as f:
        json.dump(rig_json, f, indent=1)


def preview(path):
    from PIL import Image, ImageDraw, ImageFont
    import render
    pack = os.path.join(HERE, "..", "resourcepack", "assets", "harvestmc")

    def live(name):
        mj = json.load(open(os.path.join(pack, "models", "item", f"{name}.json")))
        return mj["elements"], Image.open(os.path.join(pack, "textures", "item", f"{name}.png")).convert("RGBA")

    cast = [("Farmer Fern", "now") + live("npc_farmer"), ("Builder Bob", "now") + live("npc_builder")]
    for m, label in zip(all_shopkeepers(), ("Blacksmith Brock", "Pet Keeper Penny", "Tailor Tess")):
        atlas, els = m.finalize()
        cast.append((label, "new") + (els, atlas))
    cell = 360
    im = Image.new("RGBA", (cell * len(cast), cell * 2 + 40), (46, 54, 36, 255))
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 20)
    small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 15)
    d = ImageDraw.Draw(im)
    for i, (label, tag, els, atlas) in enumerate(cast):
        for row, yaw in enumerate((30, 210)):
            r = render.render(els, atlas, yaw=yaw, pitch=12, scale=9.0, size=(cell, cell), center=(8, 16, 8))
            im.alpha_composite(r, (i * cell, row * cell))
        tw = d.textlength(label, font=font)
        d.text((i * cell + (cell - tw) / 2, cell * 2 + 4), label, fill=(255, 255, 255), font=font)
        d.text((i * cell + 8, 8), tag, fill=(255, 230, 120) if tag == "new" else (190, 190, 190), font=small)
    im.save(path)
    print("preview", path, im.size)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
    else:
        export(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "pack_shopkeepers"))
