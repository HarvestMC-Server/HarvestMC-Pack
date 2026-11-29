#!/usr/bin/env python3
"""The broken tutorial well and its three repair stages (well_broken, well_repair_1..3).

Built from the finished well's own parts (well_base, well_crank, well_bucket, well_rope), so every stage lines up
with the finished well: same model space (buildings show models with no display transform), same textures. The four
models share one atlas (textures/item/well_broken.png): the four part textures plus a few painted patches (mud,
moss). Stages (buildings.yml well damage.broken-models, picked by hammer progress):

  well_broken    front wall caved in, west post snapped, roof collapsed into the well, rubble, crank/bucket on the
                 ground, mud instead of water
  well_repair_1  walls rebuilt (top course still missing), rubble gathered into a pile, roof parts stacked
  well_repair_2  walls finished, posts and bearings back up, clean water, ridge beam leaning ready
  well_repair_3  ridge and north roof half on, south half leaning on the wall, crank waiting by the well

Usage: python -I -B well_repair.py <assets/harvestmc dir with the well parts> <out assets/harvestmc dir>
Deterministic (fixed seed), no network.
"""
import copy
import json
import os
import sys

import numpy as np
from PIL import Image

ATLAS = 256
PARTS = {  # part -> (atlas x, atlas y) of its texture
    "well_base": (0, 0),
    "well_crank": (128, 0),
    "well_bucket": (0, 128),
    "well_rope": (64, 128),
}
PATCH = {"mud": (128, 128), "moss": (160, 128), "dirt": (192, 128)}  # 32x32 painted tiles
PATCH_SIZE = 32
PX_PER_UNIT = 2  # texel density of the well textures (2 px per model unit)

# Which box axis each face's u and v follow, and whether they run against that axis (Minecraft default UVs).
FACE_AXES = {
    "north": (0, True, 1, True),
    "south": (0, False, 1, True),
    "west": (2, False, 1, True),
    "east": (2, True, 1, True),
    "up": (0, False, 2, False),
    "down": (0, False, 2, True),
}
FACE_DIMS = {"north": (0, 1), "south": (0, 1), "west": (2, 1), "east": (2, 1), "up": (0, 2), "down": (0, 2)}


def load(src, name):
    with open(os.path.join(src, "models", "item", name + ".json")) as f:
        model = json.load(f)
    tex = Image.open(os.path.join(src, "textures", "item", name + ".png")).convert("RGBA")
    return model, tex


def to_atlas(part, tex_size, uv):
    """A face UV of a part's own texture, in atlas UV units."""
    ox, oy = PARTS[part]
    k = tex_size / 16.0
    return [round((ox + uv[0] * k) / ATLAS * 16, 5), round((oy + uv[1] * k) / ATLAS * 16, 5),
            round((ox + uv[2] * k) / ATLAS * 16, 5), round((oy + uv[3] * k) / ATLAS * 16, 5)]


class Parts:
    """The finished well's elements by part and name, with UVs already moved into the atlas."""

    def __init__(self, src):
        self.models = {}
        self.display = None
        self.textures = {}
        for part in PARTS:
            model, tex = load(src, part)
            self.textures[part] = tex
            els = {}
            for e in model["elements"]:
                e = copy.deepcopy(e)
                for face in e["faces"].values():
                    assert "rotation" not in face, "rotated face UVs are not supported"
                    face["uv"] = to_atlas(part, tex.width, face["uv"])
                    face["texture"] = "#0"
                els[e["name"]] = e
            self.models[part] = els
            if part == "well_base":
                self.display = model.get("display")

    def get(self, part, name):
        return copy.deepcopy(self.models[part][name])


def crop(e, lo, hi):
    """The same element cut down to the box lo..hi (inside its own box); UVs shrink with it so nothing stretches."""
    out = copy.deepcopy(e)
    f, t = e["from"], e["to"]
    for face, data in out["faces"].items():
        ua, ur, va, vr = FACE_AXES[face]
        u0, v0, u1, v1 = e["faces"][face]["uv"]

        def at(c, axis, rev, a0, a1):
            span = t[axis] - f[axis]
            k = ((t[axis] - c) if rev else (c - f[axis])) / span if span else 0
            return a0 + k * (a1 - a0)

        nu0 = at(hi[ua] if ur else lo[ua], ua, ur, u0, u1)
        nu1 = at(lo[ua] if ur else hi[ua], ua, ur, u0, u1)
        nv0 = at(hi[va] if vr else lo[va], va, vr, v0, v1)
        nv1 = at(lo[va] if vr else hi[va], va, vr, v0, v1)
        data["uv"] = [round(nu0, 5), round(nv0, 5), round(nu1, 5), round(nv1, 5)]
    out["from"] = [round(v, 4) for v in lo]
    out["to"] = [round(v, 4) for v in hi]
    return out


def cut(e, axis, a, b):
    """e cut to a..b along one axis."""
    lo, hi = list(e["from"]), list(e["to"])
    lo[axis], hi[axis] = a, b
    return crop(e, lo, hi)


def move(e, dx, dy, dz):
    out = copy.deepcopy(e)
    out["from"] = [round(out["from"][0] + dx, 4), round(out["from"][1] + dy, 4), round(out["from"][2] + dz, 4)]
    out["to"] = [round(out["to"][0] + dx, 4), round(out["to"][1] + dy, 4), round(out["to"][2] + dz, 4)]
    if "rotation" in out:
        o = out["rotation"]["origin"]
        out["rotation"]["origin"] = [round(o[0] + dx, 4), round(o[1] + dy, 4), round(o[2] + dz, 4)]
    return out


def turn(e, axis, angle, origin):
    assert angle in (-45, -22.5, 22.5, 45) and "rotation" not in e
    out = copy.deepcopy(e)
    out["rotation"] = {"angle": angle, "axis": axis, "origin": [round(v, 4) for v in origin]}
    return out


def box(lo, hi, src_px, name):
    """A new element textured from a rectangle of the atlas (x, y, w, h in px): each face takes a piece of it at the
    well's texel density, so loose stones and planks look like the stones and planks they came from."""
    sx, sy, sw, sh = src_px
    faces = {}
    for i, face in enumerate(FACE_AXES):
        da, db = FACE_DIMS[face]
        w = max(1.0, (hi[da] - lo[da]) * PX_PER_UNIT)
        h = max(1.0, (hi[db] - lo[db]) * PX_PER_UNIT)
        w, h = min(w, sw), min(h, sh)
        ox = sx + ((i * 5) % max(1, int(sw - w) + 1))
        oy = sy + ((i * 3) % max(1, int(sh - h) + 1))
        faces[face] = {"uv": [round(ox / ATLAS * 16, 5), round(oy / ATLAS * 16, 5), round((ox + w) / ATLAS * 16, 5),
                              round((oy + h) / ATLAS * 16, 5)], "texture": "#0"}
    return {"name": name, "from": [round(v, 4) for v in lo], "to": [round(v, 4) for v in hi], "faces": faces}


def uv_px(uv):
    """Atlas UV rectangle -> atlas px rectangle (x, y, w, h)."""
    k = ATLAS / 16
    return (min(uv[0], uv[2]) * k, min(uv[1], uv[3]) * k, abs(uv[2] - uv[0]) * k, abs(uv[3] - uv[1]) * k)


def paint_patches(atlas, rng):
    px = np.asarray(atlas).copy()

    def tile(name, base, spots, spot_colors, noise):
        x0, y0 = PATCH[name]
        t = np.zeros((PATCH_SIZE, PATCH_SIZE, 4), np.float32)
        t[..., :3] = base
        t[..., 3] = 255
        t[..., :3] += rng.normal(0, noise, (PATCH_SIZE, PATCH_SIZE, 1))
        for _ in range(spots):
            cx, cy = rng.integers(0, PATCH_SIZE, 2)
            r = rng.integers(1, 4)
            col = spot_colors[rng.integers(0, len(spot_colors))]
            yy, xx = np.ogrid[:PATCH_SIZE, :PATCH_SIZE]
            m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
            t[m, :3] = col + rng.normal(0, 4, 3)
        px[y0:y0 + PATCH_SIZE, x0:x0 + PATCH_SIZE] = np.clip(t, 0, 255).astype(np.uint8)

    # Muddy, murky water in a dry well: brown with green scum and a few dark puddles.
    tile("mud", (78, 64, 42), 40, [(96, 104, 54), (58, 46, 30), (70, 86, 60), (52, 60, 44)], 5)
    # Moss on fallen stones and wall tops.
    tile("moss", (86, 124, 50), 50, [(104, 146, 60), (66, 98, 40), (120, 150, 70)], 6)
    # Trampled dirt under the rubble.
    tile("dirt", (112, 82, 56), 45, [(92, 66, 44), (128, 96, 66), (84, 70, 58)], 5)
    return Image.fromarray(px)


def leaning_roof(w, names_and_steps):
    """Roof halves leaning against the back (south) wall, one in front of the other: (name, extra distance out)."""
    out = []
    for name, step in names_and_steps:
        half = w.b(name)
        half.pop("rotation")
        lo = 12.4 + step - half["from"][2]
        half = move(half, 0.0, -19.0, lo)
        out.append(turn(half, "x", 45, [8.0, 0.0, 19.6 + step]))
    return out


class Well:
    def __init__(self, parts):
        self.p = parts
        b = lambda n: parts.get("well_base", n)
        self.b = b
        self.stone = uv_px(b("b1")["faces"]["north"]["uv"])   # stone wall face
        self.stone_top = uv_px(b("b1")["faces"]["up"]["uv"])  # wall top
        self.wood = uv_px(b("b16")["faces"]["up"]["uv"])      # roof planks
        self.beam = uv_px(b("b6")["faces"]["north"]["uv"])     # post wood
        self.mud = (PATCH["mud"][0], PATCH["mud"][1], PATCH_SIZE, PATCH_SIZE)
        self.moss = (PATCH["moss"][0], PATCH["moss"][1], PATCH_SIZE, PATCH_SIZE)
        self.dirt = (PATCH["dirt"][0], PATCH["dirt"][1], PATCH_SIZE, PATCH_SIZE)
        self.n = 0

    def name(self):
        self.n += 1
        return "w%d" % self.n

    def stone_bit(self, lo, hi, angle=None):
        e = box(lo, hi, self.stone, self.name())
        if angle:
            c = [(lo[i] + hi[i]) / 2 for i in range(3)]
            e = turn(e, "y", angle, c)
        return e

    def plank(self, lo, hi, axis=None, angle=None, origin=None):
        e = box(lo, hi, self.wood, self.name())
        if angle:
            e = turn(e, axis, angle, origin or [(lo[i] + hi[i]) / 2 for i in range(3)])
        return e

    def mossy(self, lo, hi):
        return box(lo, hi, self.moss, self.name())

    # ---------------------------------------------------------------- pieces of the finished well

    def floor(self):
        return [self.b("b0")]

    def water(self, clean):
        w = self.b("b5")
        if not clean:
            w = box(w["from"], w["to"], self.mud, "mud")
        return [w]

    def walls(self, heights):
        """heights: wall -> list of (a, b, top) segments along the wall's long axis (x for b1/b2, z for b3/b4)."""
        out = []
        for name, axis in (("b1", 0), ("b2", 0), ("b3", 2), ("b4", 2)):
            wall = self.b(name)
            for a, b, top in heights.get(name, [(wall["from"][axis], wall["to"][axis], wall["to"][1])]):
                seg = cut(wall, axis, a, b)
                if top < seg["to"][1]:
                    seg = cut(seg, 1, seg["from"][1], top)
                out.append(seg)
        return out

    def caps(self, names):
        return [self.b(n) for n in names]

    def post(self, side, top=None):
        """side 'w' (b6, b7 foot, b8 bearing) or 'e' (b11, b12, b13); top cuts the post short (no bearing then)."""
        post, foot, bearing = ("b6", "b7", "b8") if side == "w" else ("b11", "b12", "b13")
        e = self.b(post)
        out = [self.b(foot)]
        if top is None:
            out += [e, self.b(bearing)]
        else:
            out.append(cut(e, 1, e["from"][1], top))
        return out

    def roof(self, which):
        return [self.b(n) for n in which]

    def crank_on_ground(self, dx, dz, handle=True):
        """The crank lying on the ground: drum axle along x, resting on its wheels (wheel radius 2.6 below the axle)."""
        out = []
        for name, e in self.p.models["well_crank"].items():
            idx = int(name[1:])
            if not handle and idx >= 13:
                continue
            out.append(move(copy.deepcopy(e), dx, 2.6 - 8.0, dz))
        return out

    def bucket(self, at, tipped=False, empty=False):
        out = []
        for e in self.p.models["well_bucket"].values():
            e = copy.deepcopy(e)
            if tipped and int(e["name"][1:]) >= 5:
                continue  # the handle came off
            if (tipped or empty) and e["name"] == "b0":
                e["faces"]["up"]["uv"] = list(e["faces"]["down"]["uv"])  # spilled: no water showing
            e = move(e, at[0] - 8.0, at[1] - 2.97, at[2] - 8.0)
            if tipped:
                e = turn(e, "z", 45, [at[0], at[1], at[2]])
            out.append(e)
        return out

    def rope(self, lo, hi):
        rope = self.p.models["well_rope"]["b0"]
        return box(lo, hi, uv_px(rope["faces"]["north"]["uv"]), self.name())

    def rubble_pile(self, cx, cz, n, rng, spread=2.6, ground=0.0, angle_ok=True):
        out = []
        for i in range(n):
            s = float(rng.choice([1.2, 1.5, 1.8, 2.1]))
            h = float(rng.choice([0.8, 1.0, 1.3]))
            x = cx + float(rng.uniform(-spread, spread))
            z = cz + float(rng.uniform(-spread, spread))
            lo = [x - s / 2, ground, z - s / 2]
            hi = [x + s / 2, ground + h, z + s / 2]
            out.append(self.stone_bit(lo, hi, float(rng.choice([22.5, -22.5, 45, 0])) if angle_ok else None))
        return out


def stage_broken(w, rng):
    els = w.floor() + w.water(clean=False)
    # Front (north) wall caved in, the west wall half down, a notch out of the back; tops left jagged.
    els += w.walls({
        "b1": [(1.5, 3.4, 6.2), (3.4, 5.6, 4.4), (5.6, 10.2, 2.0), (10.2, 12.2, 5.6), (12.2, 14.5, 7.2)],
        "b2": [(1.5, 6.8, 8.0), (6.8, 9.6, 6.4), (9.6, 14.5, 8.0)],
        "b3": [(4.2, 7.2, 8.0), (7.2, 9.6, 6.0), (9.6, 11.8, 4.6)],
        "b4": [(4.2, 6.6, 6.9), (6.6, 11.8, 8.0)],
    })
    els += w.caps(["b10", "b15"])
    # West post snapped half way, a splinter sticking up.
    els += w.post("w", top=12.2)
    splinter = w.b("b6")
    els.append(crop(splinter, [splinter["from"][0], 12.2, splinter["from"][2]], [splinter["from"][0] + 0.6, 13.6, splinter["from"][2] + 0.7]))
    # East post still up, its bearing cracked off; the south roof half hangs from it down into the well.
    els += w.post("e", top=17.4)
    south = w.b("b17")
    south.pop("rotation")
    south = move(south, 0, -1.6, 0)
    els.append(turn(south, "z", 45, [14.6, 17.4, 11.2]))
    # North roof half broke in two: one half on the ground west of the well, propped up on rubble.
    north = w.b("b16")
    north.pop("rotation")
    half = cut(north, 0, 0.4, 8.0)
    half = move(half, -9.4, -19.0, 2.6)
    els.append(turn(half, "z", 22.5, [half["from"][0], 0.0, 8.0]))
    els += w.rubble_pile(-1.6, 8.0, 3, rng, spread=1.0)
    # The upper post leaning on the front wall, its bearing block in the grass.
    top = w.b("b6")
    top = cut(top, 1, 12.2, 19.0)
    top = move(top, 11.7 - 2.2, -12.2, -3.4 - 7.3)
    els.append(turn(top, "x", 45, [12.4, 0.0, -3.4]))
    els.append(move(w.b("b8"), 15.4, -15.4, -11.0))
    # Ridge beam on the ground behind the well, at an angle.
    ridge = cut(w.b("b18"), 0, 2.0, 13.0)
    ridge = move(ridge, 0.0, -19.4, 10.2)
    els.append(turn(ridge, "y", 22.5, [7.5, 0.5, 18.2]))
    # Fallen wall stones spilled out of the front, more round the sides, a few inside in the mud.
    els += w.rubble_pile(7.6, -2.2, 9, rng, spread=2.6)
    els += w.rubble_pile(8.0, 8.0, 3, rng, spread=1.6, ground=1.6)
    els += [w.stone_bit([1.8, 6.2, 2.0], [3.2, 7.2, 3.4], 22.5), w.stone_bit([12.4, 7.4, 2.0], [13.8, 8.4, 3.4], -22.5)]
    # Fallen corner caps and moss on what is left.
    els.append(move(w.b("b9"), -3.0, -8.0, -4.6))
    els.append(move(w.b("b14"), 8.0, -8.0, -5.0))
    els += [w.mossy([1.5, 8.0, 11.8], [5.0, 8.2, 14.5]), w.mossy([11.8, 8.0, 7.0], [14.5, 8.2, 11.8]),
            w.mossy([12.2, 7.2, 1.5], [14.5, 7.4, 4.2])]
    # Crank fell out beside the well, handle snapped off; bucket tipped over.
    els += w.crank_on_ground(15.5, -4.0, handle=False)
    els.append(move(copy.deepcopy(w.p.models["well_crank"]["b15"]), -2.6, -12.6, -15.6))
    els += w.bucket((19.6, 1.9, 11.4), tipped=True)
    # Loose planks.
    els += [w.plank([-6.0, 0.0, -4.2], [0.0, 0.5, -3.2], "y", 22.5), w.plank([15.4, 0.0, -2.6], [21.4, 0.5, -1.6], "y", -45),
            w.plank([9.0, 0.0, 20.6], [14.0, 0.5, 21.6], "y", -22.5)]
    return els


def stage_repair_1(w, rng):
    els = w.floor() + w.water(clean=False)
    # Walls back up to the last course; the top of the front and west walls still missing.
    els += w.walls({
        "b1": [(1.5, 5.6, 8.0), (5.6, 10.2, 6.6), (10.2, 14.5, 8.0)],
        "b3": [(4.2, 7.2, 8.0), (7.2, 11.8, 6.6)],
    })
    els += w.caps(["b10", "b15"])
    els += w.post("w", top=12.2) + w.post("e", top=17.4)
    # The leftover stones gathered into one pile beside the well, ready for the last courses.
    els += [w.stone_bit([16.0, 0.0, 0.6], [18.2, 1.2, 2.6]), w.stone_bit([18.4, 0.0, 0.4], [20.6, 1.2, 2.6], 22.5),
            w.stone_bit([17.0, 1.2, 0.9], [19.2, 2.4, 2.5], -22.5), w.stone_bit([16.4, 0.0, 2.9], [17.8, 0.9, 4.3])]
    # Roof halves leaning on the back wall, the ridge on the ground in front of them.
    els += leaning_roof(w, [("b17", 0.0), ("b16", 1.4)])
    els.append(move(w.b("b18"), 0.0, -19.4, 14.4))
    # Crank set down in front, the empty bucket upright by the well.
    els += w.crank_on_ground(0.0, -9.6, handle=False)
    els.append(move(copy.deepcopy(w.p.models["well_crank"]["b15"]), -1.0, -12.6, -15.0))
    els += w.bucket((18.4, 0.0, 7.0), empty=True)
    return els


def stage_repair_2(w, rng):
    els = w.floor() + w.water(clean=True)
    els += w.walls({}) + w.caps(["b9", "b10", "b14", "b15"])
    els += w.post("w") + w.post("e")
    # Roof halves still leaning on the back wall; the ridge beam leaning on the side, ready to go up.
    els += leaning_roof(w, [("b17", 0.0), ("b16", 1.4)])
    ridge = w.b("b18")
    ridge = cut(ridge, 0, 6.4, 15.6)
    ridge = move(ridge, 5.4, -19.4, 4.4)
    els.append(turn(ridge, "z", -45, [21.0, 0.0, 12.4]))
    els += w.crank_on_ground(0.0, -9.6, handle=False)
    els += w.bucket((18.4, 0.0, 7.0))
    return els


def stage_repair_3(w, rng):
    els = w.floor() + w.water(clean=True)
    els += w.walls({}) + w.caps(["b9", "b10", "b14", "b15"])
    els += w.post("w") + w.post("e")
    # Ridge and the north roof half on; the south half leaning against the back wall.
    els += w.roof(["b16", "b18"])
    els += leaning_roof(w, [("b17", 0.0)])
    # Crank waiting in front, bucket on the wall.
    els += w.crank_on_ground(0.0, -9.6, handle=False)
    els += w.bucket((12.8, 8.0, 12.9))
    return els


STAGES = [("well_broken", stage_broken), ("well_repair_1", stage_repair_1), ("well_repair_2", stage_repair_2),
          ("well_repair_3", stage_repair_3)]


def check(els, name):
    for e in els:
        for v in e["from"] + e["to"]:
            assert -16 <= v <= 32, (name, e["name"], e["from"], e["to"])
        for i in range(3):
            assert e["to"][i] >= e["from"][i], (name, e["name"])


def main():
    src, out = sys.argv[1], sys.argv[2]
    parts = Parts(src)
    atlas = Image.new("RGBA", (ATLAS, ATLAS), (0, 0, 0, 0))
    for part, (x, y) in PARTS.items():
        atlas.alpha_composite(parts.textures[part], (x, y))
    rng = np.random.default_rng(4207)
    atlas = paint_patches(atlas, rng)
    os.makedirs(os.path.join(out, "textures", "item"), exist_ok=True)
    os.makedirs(os.path.join(out, "models", "item"), exist_ok=True)
    os.makedirs(os.path.join(out, "items"), exist_ok=True)
    atlas.save(os.path.join(out, "textures", "item", "well_broken.png"))
    for i, (name, build) in enumerate(STAGES):
        w = Well(parts)
        els = build(w, np.random.default_rng(77 + i))
        for i, e in enumerate(els):
            e["name"] = "e%d" % i
        check(els, name)
        model = {"textures": {"0": "harvestmc:item/well_broken", "particle": "harvestmc:item/well_broken"},
                 "elements": els}
        if parts.display:
            model["display"] = parts.display
        with open(os.path.join(out, "models", "item", name + ".json"), "w") as f:
            json.dump(model, f, separators=(",", ":"))
        with open(os.path.join(out, "items", name + ".json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": "harvestmc:item/" + name}}, f, separators=(",", ":"))
        print(name, len(els), "elements")


if __name__ == "__main__":
    main()
