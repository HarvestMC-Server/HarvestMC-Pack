"""Watering cans: an open-topped can (thin walls, a pale rim) with the water inside, striped sides, a loop handle on
the back and a spout up to the front with a square sprinkler rose. One shape in five materials, each step better:
wooden, copper, iron, steel, netherite. The iron colours are taken from the reference picture (warm grey sides, a
white rim, a plain grey spout and handle, a dark band under the rim, deep bright blue water).

    python can_models.py <out overlay> [--previews DIR] [name ...]

The plugin swaps the model as the can fills (config can.model-steps: 3): <tier>_watering_can is empty (the dark
floor shows), _1 .. _3 have the water a third, two thirds and nearly up to the rim.

Poses: the hand holds the loop handle. Third person the can is carried upright with the spout forward. First person
it is held low in front of you, tipped so you look down into it and see the water, the spout ahead and to the left.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from tool_models import (Tool, OAK, IRON, DARK_IRON, colour, fit, held, euler_xyz, turned,  # noqa: E402
                         vanilla_grip_targets, rot_xyz, write_assets, previews, lit, cells, step)
from PIL import Image  # noqa: E402

def pal(W, L, M, D, K):
    return {"kind": "metal", "W": W, "L": L, "M": M, "D": D, "K": K}


WATER = pal("#3e5ef6", "#2448f5", "#0c26f5", "#0a22b7", "#0e2395")
OAK_PLAIN = dict(OAK, kind="handle")   # the stripes are the planks, so no grain across them
PATINA = pal("#8fd6bd", "#6fbfa4", "#56a78c", "#438c74", "#33705d")

# Per material: body (the striped sides), rim (top edge and its side), band (under the rim), spout (spout and
# handle), rose (the sprinkler head)
TIERS = {
    "wooden": dict(
        body=OAK_PLAIN,
        rim=pal("#f0d6a2", "#dfbd86", "#c9a36a", "#ae864d", "#916b3b"),
        band=pal("#757576", "#5e5e5f", "#4d4d4e", "#3f3f40", "#333334"),
        spout=OAK_PLAIN,
        rose=DARK_IRON),
    "copper": dict(
        body=pal("#f2a27f", "#de7d59", "#c36641", "#a04f32", "#7e3c26"),
        rim=pal("#ffdcc6", "#f8b998", "#e8946c", "#c86a45", "#a04f32"),
        band=pal("#9a4a2e", "#843f27", "#703521", "#5c2c1c", "#4a2417"),
        spout=pal("#efa07b", "#d97a51", "#c06440", "#9c4c30", "#7a3a24"),
        rose=pal("#efa07b", "#d97a51", "#c06440", "#9c4c30", "#7a3a24"),
        patina=True),
    "iron": dict(
        body=pal("#c9bfb4", "#b3a89d", "#988d84", "#756c68", "#625b57"),
        rim=pal("#ffffff", "#e2e3e2", "#b3b3b3", "#979696", "#838383"),
        band=pal("#6a625e", "#625b57", "#574f4d", "#4f4846", "#4a4241"),
        spout=pal("#b3b3b3", "#a09f9e", "#918f8e", "#838383", "#797674"),
        rose=pal("#c4c4c4", "#a09f9e", "#918f8e", "#838383", "#6b6867")),
    "steel": dict(
        body=pal("#c3ced8", "#a6b2bd", "#8995a1", "#6d7884", "#58626d"),
        rim=pal("#f4f8fb", "#d7dfe6", "#b7c2cb", "#9aa6b0", "#7f8a95"),
        band=pal("#4a535d", "#424a53", "#3a4149", "#333941", "#2c3238"),
        spout=pal("#b7c2cb", "#9ca8b3", "#828e99", "#69747f", "#545e68"),
        rose=pal("#c9d2da", "#a9b4be", "#8c98a3", "#717c87", "#5a646e")),
    "netherite": dict(
        body=pal("#6e6266", "#5a4f53", "#483f42", "#393134", "#2b2427"),
        rim=pal("#aa9ca1", "#8f8186", "#74676b", "#5a4f53", "#483f42"),
        band=pal("#2a2326", "#231d20", "#1d181a", "#181415", "#141011"),
        spout=pal("#7c7074", "#655a5e", "#52484b", "#40383b", "#30292b"),
        rose=pal("#8a7d82", "#6e6266", "#5a4f53", "#483f42", "#393134")),
}

# body: 6 x 6 x 7, walls one unit thick, floor one unit
X0, X1, Z0, Z1 = 5.0, 11.0, 5.0, 11.0
TOP = 7.0
BAND = (5.0, 6.0)                       # the darker band under the rim
WATER_Y = {1: 4.0, 2: 5.0, 3: 6.0}       # water surface by fill step (a third already shows in the slot)
STRIPES = "LWMLMDLWLM"                  # one-unit columns round the body
EPS = 1e-3


# ---------------------------------------------------------------------------------------------------------------
# Painting by world position: fn(face, x, y, z) -> tone letter or (palette, tone letter) for each cell centre.
# ---------------------------------------------------------------------------------------------------------------

def world_cells(pal, lo, hi, fn, cell=1.0):
    dx, dy, dz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]

    def where(face, fx, fy):
        if face == "south":
            return lo[0] + fx * dx, hi[1] - fy * dy, hi[2]
        if face == "north":
            return hi[0] - fx * dx, hi[1] - fy * dy, lo[2]
        if face == "east":
            return hi[0], hi[1] - fy * dy, hi[2] - fx * dz
        if face == "west":
            return lo[0], hi[1] - fy * dy, lo[2] + fx * dz
        if face == "up":
            return lo[0] + fx * dx, hi[1], lo[2] + fy * dz
        return lo[0] + fx * dx, lo[1], hi[2] - fy * dz

    def painter(face):
        def f(ctx):
            img = Image.new("RGBA", (ctx.pw, ctx.ph))
            px = img.load()
            nx = max(1, int(round(ctx.w / cell)))
            ny = max(1, int(round(ctx.h / cell)))
            cache = {}
            for yy in range(ctx.ph):
                cy = min(ny - 1, int(yy * ny / ctx.ph))
                for xx in range(ctx.pw):
                    cx = min(nx - 1, int(xx * nx / ctx.pw))
                    if (cx, cy) not in cache:
                        r = fn(face, *where(face, (cx + 0.5) / nx, (cy + 0.5) / ny))
                        p, k = r if isinstance(r, tuple) else (pal, r)
                        cache[(cx, cy)] = colour(p, k, ctx.rng, cx, cy)
                    px[xx, yy] = cache[(cx, cy)]
            return img
        return f

    return {f: painter(f) for f in ("north", "south", "east", "west", "up", "down")}


# ---------------------------------------------------------------------------------------------------------------

def watering_can(name, body, rim, band, spout, rose, level, patina=False):
    m = Tool(name, 410)

    def body_fn(face, x, y, z):
        outer = ((face == "south" and z > Z1 - EPS) or (face == "north" and z < Z0 + EPS)
                 or (face == "east" and x > X1 - EPS) or (face == "west" and x < X0 + EPS))
        if face == "down":
            return "D"
        if face == "up":
            if y > TOP - EPS:   # the rim: white with a few light grey pixels
                h = (int(x) * 3 + int(z) * 5) % 7
                return (rim, "M" if h == 0 else "L" if h in (3, 5) else "W")
            return "K" if level == 0 else "D"   # the floor inside
        # stripes run round the body: count the columns along the outside, front, right, back, left
        col = int(math.floor(x if face in ("south", "north") else z))
        k = STRIPES[(col + {"south": 0, "east": 3, "north": 6, "west": 9}[face]) % len(STRIPES)]
        shade = {"south": 0, "west": 0, "east": 1, "north": 1}[face]
        if outer:
            if y > TOP - 1.0:                       # the rim's side
                return (rim, "LLM"[(col + shade) % 3] if shade == 0 else "MMD"[(col + 1) % 3])
            if BAND[0] < y < BAND[1]:
                return (band, step("D", shade))
            if y < 1.0:
                shade += 1
            if patina and y < 3.0 and (col * 7 + int(y) * 3 + shade) % 5 == 0:
                return (PATINA, step("M", shade))
            return step(k, shade)
        # inside: the rim's pale side at the top, the walls below in shadow
        if y > TOP - 1.0:
            return (rim, "M" if shade == 0 else "D")
        return step(k, 2)

    for lo, hi, label in (
        ((X0, 0.0, Z0), (X1, 1.0, Z1), "floor"),
        ((X0, 1.0, Z1 - 1.0), (X1, TOP, Z1), "wall_front"),
        ((X0, 1.0, Z0), (X1, TOP, Z0 + 1.0), "wall_back"),
        ((X0, 1.0, Z0 + 1.0), (X0 + 1.0, TOP, Z1 - 1.0), "wall_left"),
        ((X1 - 1.0, 1.0, Z0 + 1.0), (X1, TOP, Z1 - 1.0), "wall_right"),
    ):
        m.bx(lo, hi, world_cells(body, lo, hi, body_fn), label=label)

    # water: only its surface, a few shades of blue and a glint by the back left
    if level > 0:
        lo, hi = (X0 + 1.0, 1.0, Z0 + 1.0), (X1 - 1.0, WATER_Y[level], Z1 - 1.0)

        def water_fn(face, x, y, z):
            i, j = int(x - X0 - 1), int(z - Z0 - 1)
            if (i, j) in ((0, 0), (1, 0), (0, 1)):
                return "W" if (i, j) == (0, 0) else "L"
            return "MDLMMKDMLMDMKMDM"[(i * 5 + j * 3) % 16]

        m.bx(lo, hi, world_cells(WATER, lo, hi, water_fn), label="water", skip=("north", "south", "east", "west", "down"))

    # handle on the back (-x): a solid pale block high up, striped like the rim's side, white on top
    lo, hi = (3.0, 3.0, 7.0), (X0 + 0.1, 6.0, 9.0)

    def handle_fn(face, x, y, z):
        if face == "up":
            return "W" if int(z) % 2 == 0 else "L"
        if face == "down":
            return "D"
        col = int(math.floor(z if face in ("east", "west") else x))
        return "LMLD"[col % 4] if face in ("west", "south") else "MDMD"[col % 4]

    m.bx(lo, hi, world_cells(rim, lo, hi, handle_fn), label="handle")

    # spout: thick, out of the front (+x) high up and a little upwards, a big square rose on the end
    m.bar((X1 - 0.5, 4.1), (14.0, 5.55), 2.0, 7.0, 9.0, spout, L=(0.2, 1.0), overlap=0.3, label="spout")
    rc = (14.55, 5.8)
    holes = ["LKL", "KLK", "LKL"]
    rmats = lit(rose, 22.5, (0.3, 1.0))
    rmats["east"] = cells(rose, lambda cx, cy, nx, ny, ctx: holes[min(2, cy * 3 // ny)][min(2, cx * 3 // nx)])
    m.bx((rc[0] - 0.75, rc[1] - 1.5, 6.5), (rc[0] + 0.75, rc[1] + 1.5, 9.5), rmats, "z", 22.5, (rc[0], rc[1], 8.0),
         label="rose")

    m.grip = (4.0, 4.5, 8.0)
    m.make_display = lambda els, m=m: can_display(m, els)
    return m


# ---------------------------------------------------------------------------------------------------------------
# Poses
# ---------------------------------------------------------------------------------------------------------------

def rx(deg):
    t = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(t), -math.sin(t)], [0, math.sin(t), math.cos(t)]])


def ry(deg):
    t = math.radians(deg)
    return np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])


def angles(D):
    """rot_xyz angles for D, also when y is +-90 degrees (euler_xyz cannot tell x from z there: keep z at 0)."""
    D = np.asarray(D, float)
    if abs(D[0][2]) > 0.9999:
        r = [round(math.degrees(math.atan2(D[2][1], D[1][1])), 2), 90.0 if D[0][2] > 0 else -90.0, 0.0]
    else:
        r = euler_xyz(D)
    assert np.allclose(rot_xyz(r), D, atol=1e-3), (r, D)
    return r


# Third person (display space: +x the player's right, +y forward, +z up): upright, the spout (+x) forward
TP_M = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)
TP_SCALE, TP_OFF = 0.75, (0.0, 0.0, 0.5)
# First person (display space: +x right, +y up, -z ahead): the spout ahead turned FP_YAW to the left, the top tipped
# FP_TIP towards you, the can's middle at FP_AT (display pixels from where vanilla puts a sword's grip)
FP_YAW, FP_TIP, FP_SCALE = 25, 50, 1.25
FP_AT = (-2.5, -2.0, -2.0)
# Inventory: like the reference picture, the front and a little of the handle side, tipped to look into the top
GUI_SPIN, GUI_TIP = 22, 40


def can_display(m, els):
    tp_t, fp_t = vanilla_grip_targets()
    tp = held(m.grip, angles(TP_M), TP_SCALE, tuple(tp_t[i] + TP_OFF[i] for i in range(3)))
    fp = held((8.0, 3.5, 8.0), angles(rx(FP_TIP) @ ry(90 + FP_YAW)), FP_SCALE, tuple(fp_t[i] + FP_AT[i] for i in range(3)))

    def left(d):
        r = d["rotation"]
        return {"rotation": [r[0], -r[1], -r[2]], "translation": list(d["translation"]), "scale": list(d["scale"])}

    gui = fit(els, turned(("y", GUI_SPIN), ("x", GUI_TIP)), 15.0)
    fixed = fit(els, [0, 180, 0], 14.0)
    ground = fit(els, [0, 0, 0], 9.0)
    ground["translation"][1] = round(ground["translation"][1] + 1.0, 3)
    return {
        "thirdperson_righthand": tp, "thirdperson_lefthand": left(tp),
        "firstperson_righthand": fp, "firstperson_lefthand": left(fp),
        "gui": gui, "ground": ground, "fixed": fixed,
    }


def build_all():
    out = []
    for tier, kw in TIERS.items():
        for level in range(4):
            out.append(watering_can(f"{tier}_watering_can" + (f"_{level}" if level else ""), level=level, **kw))
    return out


def main():
    args = sys.argv[1:]
    out = args.pop(0)
    prev = None
    if "--previews" in args:
        i = args.index("--previews")
        prev = args[i + 1]
        del args[i:i + 2]
    models = build_all()
    if args:
        models = [m for m in models if m.name in args]
    write_assets(out, models)
    if prev:
        previews(models, prev, {m.name: (m.atlas, m.els) for m in models})


if __name__ == "__main__":
    main()
