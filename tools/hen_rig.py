"""Hen rig: a friendly cartoon hen, written as separate part models that the HarvestMC plugin animates live
(livestock.types.chicken look CUSTOM). Same size as the real Minecraft chicken at scale 1.0, same part names, roles
and pivots as before, so ChickenAnimator drives it and the plugin's rig.json needs no change.

The look is soft and simple on purpose (the realistic hen with staring orange eyes looked scary): a plump round
body in warm russet with a cream chest, a big round head on a short neck, small shiny black bead eyes with a white
sparkle, pink cheeks, a short rounded beak, a small three-bump comb, a little tail tuft, stubby yellow legs.

    livestock_chicken            the whole hen, unshifted, with a display block (far away / fallback model)
    livestock_chicken__body      body, NOT shifted (rig "centered": false)
    livestock_chicken__head      neck, head, beak, comb, wattle, eyes, cheeks; pivot = base of the neck
    livestock_chicken__wing_l/_r folded wing; shoulder pivot
    livestock_chicken__tail      tail tuft; rump pivot
    livestock_chicken__leg_l/_r  thigh fluff, leg, three toes forward and one back; hip pivot

Standalone like crow_rig.py (whose helpers it uses): never run build.py for this.

    python3 -I hen_rig.py <out pack folder> [--base <live pack folder or zip>] [--previews]

writes the models into an overlay folder with the pack's assets/harvestmc/... layout plus
<out>/livestock_chicken.rig.json (the rig.json entry for the plugin's src/main/resources/rig.json).

Coordinates: rig coordinates (x and z centred on 0, y absolute, y=0 the ground), front = -z (beak), left = -x,
up = +y, 16 units = 1 block. Element rotations are single-axis multiples of 22.5 degrees within -45..45, given as
the JSON angle (right-handed).
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402
import lib  # noqa: E402
from lib import vnoise, rgb, lerp, clamp  # noqa: E402
import crow_rig as C  # noqa: E402

D = 4
NAME = "livestock_chicken"
NS = C.NS

# --------------------------------------------------------------------------------------------
# Rig (unchanged from the first hen: the plugin's rig.json already has these)
# --------------------------------------------------------------------------------------------

PIVOTS = {
    "body": (0.0, 0.0, 0.0),
    "head": (0.0, 8.9, -2.7),      # base of the neck
    "wing_l": (-2.9, 9.0, -1.8),   # shoulders
    "wing_r": (2.9, 9.0, -1.8),
    "tail": (0.0, 9.4, 3.6),       # rump
    "leg_l": (-1.25, 4.7, 0.5),    # hips
    "leg_r": (1.25, 4.7, 0.5),
}
PARTS = tuple(PIVOTS)
PARENT = {}

# crow_rig's emit / checks / previews read these module globals
C.NAME, C.PIVOTS, C.PARTS, C.PARENT = NAME, PIVOTS, PARTS, PARENT
C.D = D

# --------------------------------------------------------------------------------------------
# Palette: warm and clean, bright enough to read as friendly
# --------------------------------------------------------------------------------------------


def pal(dark, base, light, edge, rim):
    return {"dark": rgb(dark), "base": rgb(base), "light": rgb(light), "edge": rgb(edge), "rim": rgb(rim)}


BODY = pal("#a45a2a", "#cc7a3e", "#e9a160", "#94501f", "#f2b878")
CREAM = pal("#deae72", "#f5d096", "#ffe7bb", "#d6a068", "#fff2d8")
HEADP = pal("#b8742f", "#d9984f", "#f0bd78", "#ad6c2c", "#f8d59a")
WINGP = pal("#9c5226", "#c26c35", "#de8e52", "#8a481e", "#eaa66c")
TAILP = pal("#7c3e1c", "#9e5329", "#bd6e3c", "#6a3416", "#cc8250")
COMB_C, COMB_D, COMB_L = rgb("#e8453c"), rgb("#bf3129"), rgb("#ff7b68")
BEAK_C, BEAK_D, BEAK_L = rgb("#f5b43c"), rgb("#d68a22"), rgb("#ffd36e")
LEG_C, LEG_D, LEG_L = rgb("#f2b03a"), rgb("#cf8a22"), rgb("#ffcf6a")
EYE_C, GLINT, BLUSH = rgb("#1e1612"), rgb("#ffffff"), rgb("#f4988a")

PALETTE = {"body": BODY["base"], "cream": CREAM["base"], "head": HEADP["base"], "wing": WINGP["base"],
           "tail": TAILP["base"], "comb": COMB_C, "beak": BEAK_C, "legs": LEG_C, "eye": EYE_C, "cheek": BLUSH}

# --------------------------------------------------------------------------------------------
# Painters: an even colour lit from above with faint feather rows and very little noise
# --------------------------------------------------------------------------------------------

_img, _put, flow_dir, to_ab, axis_pos, face_light, _hash = C._img, C._put, C.flow_dir, C.to_ab, C.axis_pos, C.face_light, C._hash


def ramp(p, t):
    t = max(0.0, min(1.0, t))
    return lerp(p["dark"], p["base"], t / 0.5) if t < 0.5 else lerp(p["base"], p["light"], (t - 0.5) / 0.5)


def plush(p, flow=(0, 0, 1), fallback=(0, -1, 0), cell=(5, 7), curv=1.6, edge_k=0.2, noise=0.05, tip=None, tip_len=0.0):
    """Soft feathers: one clean colour, lighter on top and darker underneath, with faint rounded feather rows along
    flow and hardly any speckle. tip: colour the far end along flow turns (wing and tail tips), tip_len its share."""
    La_c, Lb_c = cell

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, flow, fallback)
        vn = vnoise(ctx.pw, ctx.ph, 8, ctx.rng)
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b, La, Lb = to_ab(x, y, ctx.pw, ctx.ph, d)
                row = a // La_c
                off = (row % 2) * (Lb_c // 2)
                col_i = (b + off) // Lb_c
                la = a - row * La_c
                lb = (b + off) - col_i * Lb_c
                mid = (Lb_c - 1) / 2
                edge = La_c - 1 - int(round(((lb - mid) / max(mid, 0.5)) ** 2 * curv))
                fl = face_light(ctx, y)
                c = ramp(p, 0.4 + 0.42 * fl + noise * (vn[y][x] - 0.5))
                if tip is not None and La >= 4 and a >= La * (1 - tip_len):
                    c = lerp(c, tip, 0.6)
                if edge_k and la == edge:
                    c = lerp(c, p["edge"], edge_k)
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-1.0, 1.0))
        return img

    return f


def smooth(base, dark, light):
    """Plain shaded colour (beak, comb, legs): light on top, darker below and underneath."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                fr = (y + 0.5) / ctx.ph
                if ctx.face == "up":
                    c = lerp(base, light, 0.45)
                elif ctx.face == "down":
                    c = lerp(base, dark, 0.55)
                else:
                    c = lerp(lerp(base, light, 0.2), dark, 0.45 * fr)
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-1.0, 1.0))
        return img

    return f


def bead(out_face):
    """A shiny black bead eye: black, with a white sparkle in the top front corner of its outer face."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                _put(px, x, y, EYE_C, 1.0, 0.0)
        if ctx.face == out_face and ctx.pw >= 2 and ctx.ph >= 2:
            # front (-z) is at the left of a west face and the right of an east face
            gx = 0 if out_face == "west" else ctx.pw - 1
            px[gx, 0] = GLINT + (255,)
        return img

    return f


def cheeks(box_lo, blush_yz, r=(0.3, 0.42)):
    """Head colour with a soft pink cheek on the side faces (placed by model position; box_lo = box's y, z start)."""
    base = plush(HEADP, (0, 0, 1), fallback=(0, -1, 0), cell=(3, 4), curv=1.2, edge_k=0.12, noise=0.04)
    y0, z0 = box_lo

    def f(ctx):
        img = base(ctx)
        if ctx.face not in ("east", "west"):
            return img
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                zp = axis_pos(ctx, x, y, 2)
                yp = axis_pos(ctx, x, y, 1)
                dz, dy = (z0 + zp[0] - blush_yz[1]) / r[1], (y0 + yp[0] - blush_yz[0]) / r[0]
                if dz * dz + dy * dy <= 1.0:
                    q = px[x, y]
                    px[x, y] = (int(q[0] * 0.3 + BLUSH[0] * 0.7), int(q[1] * 0.3 + BLUSH[1] * 0.7), int(q[2] * 0.3 + BLUSH[2] * 0.7), 255)
        return img

    return f


# Materials ---------------------------------------------------------------------------------

SOFT = plush(BODY, (0, 0, 1), fallback=(0, -1, 0))
SOFT_DOWN = plush(BODY, (0, -1, 0), fallback=(0, 0, 1))
CHEST = plush(CREAM, (0, -1, 0), fallback=(0, 0, 1), cell=(4, 6), edge_k=0.14)
BELLY = plush(CREAM, (0, 0, 1), cell=(4, 6), edge_k=0.12)
NECK = plush(HEADP, (0, -1, 0), fallback=(0, 0, 1), cell=(4, 5), edge_k=0.16)
HEAD = plush(HEADP, (0, 0, 1), fallback=(0, -1, 0), cell=(3, 4), curv=1.2, edge_k=0.12, noise=0.04)
COMB = smooth(COMB_C, COMB_D, COMB_L)
BEAK = smooth(BEAK_C, BEAK_D, BEAK_L)
LEG = smooth(LEG_C, LEG_D, LEG_L)
WING = plush(WINGP, (0, 0, 1), fallback=(0, -1, 0), cell=(7, 5), curv=2.0, edge_k=0.2, tip=rgb("#8a4419"), tip_len=0.25)
TAIL = plush(TAILP, (0, 0, 1), fallback=(0, 1, 0), cell=(5, 4), edge_k=0.22, tip=rgb("#5c2c12"), tip_len=0.35)
TAIL_UP = plush(TAILP, (0, 1, 0), fallback=(0, 0, 1), cell=(5, 4), edge_k=0.22, tip=rgb("#5c2c12"), tip_len=0.35)


def body_mat(top=SOFT, sides=SOFT, front=SOFT_DOWN, back=SOFT_DOWN, under=BELLY):
    return {"up": top, "down": under, "north": front, "south": back, "east": sides, "west": sides}


# --------------------------------------------------------------------------------------------
# Geometry: rounded shapes from crossed boxes
# --------------------------------------------------------------------------------------------

Hen = C.Crow     # bx / sbx in rig coordinates


def build_body(m):
    m.p("body")
    # a plump, round body: a core, wider flanks, a longer keel, a taller middle
    m.bx((-2.8, 4.4, -3.4), (2.8, 9.8, 3.4), body_mat(), label="core")
    m.bx((-3.1, 5.0, -2.6), (3.1, 9.2, 2.6), body_mat(), label="flanks")
    m.bx((-2.3, 5.0, -4.0), (2.3, 9.3, 4.0), body_mat(), label="keel")
    m.bx((-2.2, 4.0, -2.5), (2.2, 10.3, 2.6), body_mat(), label="middle")
    # round cream chest, cream belly
    m.bx((-1.9, 5.3, -4.5), (1.9, 9.0, -4.0), body_mat(top=CHEST, sides=CHEST, front=CHEST), label="chest")
    m.bx((-1.8, 3.7, -1.9), (1.8, 4.0, 2.0), body_mat(top=BELLY, sides=BELLY, front=BELLY, back=BELLY), label="belly")
    # the back rising gently to the tail, a round rump
    m.bx((-2.0, 9.2, 0.4), (2.0, 10.3, 4.2), body_mat(), ("x", -22.5, (0, 9.8, 0.4)), label="back")
    m.bx((-2.2, 5.6, 3.4), (2.2, 10.0, 4.45), body_mat(), label="rump")
    m.bx((-1.6, 6.2, 4.45), (1.6, 9.4, 4.85), body_mat(back=SOFT_DOWN), label="rump_round")


HEAD_LO = (11.0, -5.8)     # (y, z) start of the head's side box, for the cheeks
BLUSH_YZ = (11.65, -4.45)


def build_head(m):
    m.p("head")
    # a short chunky neck straight up from the shoulders
    m.bx((-1.6, 8.4, -4.4), (1.6, 11.0, -1.6), {"all": NECK, "up": HEAD, "north": plush(CREAM, (0, -1, 0), cell=(4, 5), edge_k=0.12)}, label="neck")
    # a big round head from crossed boxes
    m.bx((-1.7, 10.7, -6.1), (1.7, 13.8, -2.9), HEAD, label="head_core")
    side = cheeks(HEAD_LO, BLUSH_YZ)
    m.bx((-1.9, HEAD_LO[0], HEAD_LO[1]), (1.9, 13.5, -3.2), {"all": HEAD, "east": side, "west": side}, label="head_sides")
    m.bx((-1.45, 11.0, -6.4), (1.45, 13.5, -2.6), HEAD, label="head_round")
    m.bx((-1.45, 10.4, -5.8), (1.45, 14.05, -3.2), HEAD, label="head_top")
    # short rounded beak
    m.bx((-0.6, 11.8, -7.0), (0.6, 12.6, -6.3), BEAK, label="beak")
    m.bx((-0.38, 11.72, -7.35), (0.38, 12.36, -7.0), BEAK, label="beak_tip")
    # small comb: three soft bumps
    m.bx((-0.35, 13.95, -5.6), (0.35, 14.4, -3.6), COMB, label="comb_base")
    for i, (z0, z1, top) in enumerate(((-5.5, -4.85, 14.95), (-4.95, -4.25, 15.25), (-4.35, -3.7, 14.85))):
        m.bx((-0.33, 14.3, z0), (0.33, top, z1), COMB, label=f"comb_bump{i}")
    # one little wattle under the beak
    m.bx((-0.4, 11.05, -6.65), (0.4, 11.85, -6.05), COMB, label="wattle")
    # shiny bead eyes
    m.bx((-1.98, 12.2, -5.35), (-1.9, 12.95, -4.6), bead("west"), label="eye_l")
    m.bx((1.9, 12.2, -5.35), (1.98, 12.95, -4.6), bead("east"), label="eye_r")


def build_wing(m, s):
    n = "l" if s < 0 else "r"
    m.p(f"wing_{n}")
    wing = {"all": WING, "up": SOFT, "down": BELLY}
    m.sbx(s, (2.95, 3.45), (6.6, 9.3), (-2.6, 2.6), wing, label=f"wing_{n}_main")
    m.sbx(s, (2.95, 3.4), (6.1, 6.6), (-1.9, 2.3), wing, label=f"wing_{n}_low")
    m.sbx(s, (2.95, 3.35), (9.3, 9.6), (-2.1, 1.8), wing, label=f"wing_{n}_top")
    m.sbx(s, (2.95, 3.35), (6.8, 8.7), (2.6, 3.5), wing, label=f"wing_{n}_tip")


def build_tail(m):
    m.p("tail")
    tail = {"all": TAIL, "down": plush(TAILP, (0, 0, 1), cell=(4, 4), edge_k=0.2)}
    # a small upturned tuft: three short rounded feathers fanning up
    m.bx((-0.7, 9.0, 3.8), (0.7, 10.3, 6.0), tail, ("x", -22.5, (0, 9.0, 3.8)), label="tuft_low")
    m.bx((-0.8, 9.2, 3.6), (0.8, 10.6, 5.9), tail, ("x", -45, (0, 9.2, 3.6)), label="tuft_mid")
    m.bx((-0.5, 9.8, 3.4), (0.5, 11.6, 4.4), {"all": TAIL_UP, "down": TAIL_UP}, ("x", 22.5, (0, 9.8, 3.4)), label="tuft_high")


def build_leg(m, s):
    n = "l" if s < 0 else "r"
    m.p(f"leg_{n}")
    m.sbx(s, (0.6, 1.9), (3.4, 5.0), (-0.3, 1.3), {"all": SOFT_DOWN, "down": BELLY}, label=f"thigh_{n}")
    m.sbx(s, (0.9, 1.6), (0.3, 3.6), (0.2, 0.9), LEG, label=f"shank_{n}")
    m.sbx(s, (0.95, 1.55), (0.0, 0.42), (-1.45, 0.75), LEG, label=f"toe_mid_{n}")
    ankle = (s * 1.25, 0.2, 0.55)
    m.sbx(s, (0.98, 1.52), (0.02, 0.4), (-1.05, 0.6), LEG, ("y", s * 22.5, ankle), label=f"toe_in_{n}")
    m.sbx(s, (0.98, 1.52), (0.01, 0.39), (-1.1, 0.6), LEG, ("y", -s * 22.5, ankle), label=f"toe_out_{n}")
    m.sbx(s, (0.98, 1.52), (0.0, 0.38), (0.75, 1.3), LEG, label=f"toe_back_{n}")


def build():
    old = lib.DENSITY
    lib.DENSITY = D
    try:
        m = Hen(NAME, 2207)
        build_body(m)
        build_head(m)
        for s in (-1, 1):
            build_wing(m, s)
        build_tail(m)
        for s in (-1, 1):
            build_leg(m, s)
    finally:
        lib.DENSITY = old
    return m


# --------------------------------------------------------------------------------------------
# Checks (replace crow_rig's crow-specific ones)
# --------------------------------------------------------------------------------------------

def check_shape(els, m):
    lo, hi = C.bounds(els)
    assert abs(lo[1]) <= 0.02, ("lowest point not on the ground", lo[1])
    feet = [e for e, p in zip(els, m.parts) if p.startswith("leg") and "toe" in e["name"]]
    assert feet and all(-0.02 <= e["from"][1] and e["to"][1] <= 0.42 for e in feet), "feet must sit at y 0..0.4"
    head = [e for e, p in zip(els, m.parts) if p == "head"]
    tail = [e for e, p in zip(els, m.parts) if p == "tail"]
    beak_tip = min(c[2] for e in head for c in C.corners(e)) - 8
    tail_tip = max(c[2] for e in tail for c in C.corners(e)) - 8
    head_top = max(c[1] for e in head for c in C.corners(e))
    length = tail_tip - beak_tip
    # a real chicken is 15 units tall (beak -8 to back +4); the hen stays within that size, comb and tail included
    assert 14.5 <= head_top <= 16.5, ("comb top", head_top)
    assert 13.0 <= length <= 17.0, ("beak tip -> tail tip", length)
    span = hi[0] - lo[0]
    assert span <= 8.0, ("wider than a chicken", span)
    return {"beak_tip_z": round(beak_tip, 2), "tail_tip_z": round(tail_tip, 2), "length": round(length, 2),
            "head_top": round(head_top, 2), "span": round(span, 2),
            "bounds_rig": [[round(lo[0] - 8, 2), round(lo[1], 2), round(lo[2] - 8, 2)], [round(hi[0] - 8, 2), round(hi[1], 2), round(hi[2] - 8, 2)]]}


def check_display(B, base, m, disp):
    assert disp == B["display_for"](m)
    if not base or not base.has(f"models/item/{NAME}.json"):
        return "not compared (no --base)"
    live = base.model(NAME)
    assert set(live.get("display", {})) == set(disp), ("display keys differ", sorted(live.get("display", {})), sorted(disp))
    return "same display keys as the live livestock_chicken"


C.check_shape, C.check_display = check_shape, check_display

# --------------------------------------------------------------------------------------------
# Previews: poses the way ChickenAnimator does them (left side given, right mirrored)
# --------------------------------------------------------------------------------------------

HIP = (8.0, 4.7, 8.5)        # hip in model coordinates (rig + 8 on x and z)
LEAN = -22.5
POSES = {
    "rest": ({}, None),
    "peck": ({"head": [("x", -65.0)], "leg_l": [("x", -LEAN)], "leg_r": [("x", -LEAN)]}, ("x", LEAN, HIP)),
    "lean": ({"head": [("x", -35.0)], "leg_l": [("x", -LEAN)], "leg_r": [("x", -LEAN)]}, ("x", LEAN, HIP)),
    "walk": ({"leg_l": [("x", 40.0)], "leg_r": [("x", -40.0)], "head": [("x", 8.0)]}, None),
    "glance": ({"head": [("y", 35.0)]}, None),
    "flap": ({"wing_l": [("z", -55.0)], "leg_l": [("x", -35.0)], "leg_r": [("x", -35.0)]}, None),
}
VIEWS = {"front 3/4": (-38.0, 18.0), "side": (-90.0, 4.0), "back 3/4": (-145.0, 22.0), "front": (0.0, 6.0), "top": (180.0, 80.0)}
SHEETS = (("rest", ("front 3/4", "side", "back 3/4", "front")), ("peck", ("front 3/4", "side")), ("lean", ("side",)),
          ("walk", ("front 3/4", "side")), ("glance", ("front 3/4",)), ("flap", ("front 3/4", "front")))


def render_all(out, panel=(520, 440), scale=22.0):
    import numpy as np
    atlas, parts, whole = C.load_parts(out)
    pdir = os.path.join(out, "previews")
    os.makedirs(pdir, exist_ok=True)
    files = []
    a = C.render_view([(whole, (np.eye(3), np.zeros(3)))], atlas, -38, 18, scale, panel, (8, 7, 8), True)
    b = C.render_view(C.posed_groups(parts, {}, None), atlas, -38, 18, scale, panel, (8, 7, 8), True)
    diff = np.abs(np.asarray(a, dtype=int) - np.asarray(b, dtype=int)).max()
    print(f"  preview check: rig at rest vs whole model, max pixel difference {diff}")
    assert diff <= 2, "parts do not reassemble into the whole model"
    for key, views in SHEETS:
        pose, tilt = POSES[key]
        groups = C.posed_groups(parts, pose, tilt)
        ims = [C.render_view(groups, atlas, *VIEWS[v], scale, panel, (8, 7.5, 7.5), True, label=f"{key} - {v}") for v in views]
        sheet = Image.new("RGB", (panel[0] * len(ims), panel[1]), (245, 245, 245))
        for i, im in enumerate(ims):
            sheet.paste(im, (i * panel[0], 0))
        path = os.path.join(pdir, f"hen_{key}.png")
        sheet.save(path)
        files.append(path)
    for f in files:
        print("  preview", f)
    return files


# --------------------------------------------------------------------------------------------
# Accessories: the chicken sun hat, party hat, bow and scarf follow the hen's head (RigHandle.followHead), so they
# are placed on this head (cosmetics.ANCHORS["chicken"]). Written the way build.py writes any model; checked first
# by rebuilding the cow's sun hat, which must come out the same as the live one.
# --------------------------------------------------------------------------------------------

ACCESSORIES = ("acc_sunhat", "acc_party", "acc_bow", "acc_scarf")


def accessory_model(fn_name, animal):
    import cosmetics
    old = lib.DENSITY
    lib.DENSITY = 2     # build.py's density
    try:
        return getattr(cosmetics, fn_name)(animal, cosmetics.ANCHORS[animal])
    finally:
        lib.DENSITY = old


def write_plain(B, out, m):
    atlas, els = m.finalize()
    apx = atlas.load()
    for yy in range(atlas.height):
        for xx in range(atlas.width):
            r_, g_, b_, a_ = apx[xx, yy]
            if a_ not in (0, 255):
                apx[xx, yy] = (r_, g_, b_, 255) if a_ >= 128 else (0, 0, 0, 0)
    assets = os.path.join(out, "assets", NS)
    os.makedirs(os.path.join(assets, "textures", "item"), exist_ok=True)
    atlas.save(os.path.join(assets, "textures", "item", f"{m.name}.png"))
    model = {"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": els,
             "display": B["display_for"](m)}
    B["write_json"](os.path.join(assets, "models", "item", f"{m.name}.json"), model)
    B["write_json"](os.path.join(assets, "items", f"{m.name}.json"), B["item_def"](m.name))
    return model, atlas


def emit_accessories(B, out, base):
    if base is not None and base.has("models/item/acc_sunhat_cow.json"):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            model, atlas = write_plain(C.load_build_helpers(os.path.join(tmp, "assets", NS)), tmp, accessory_model("acc_sunhat", "cow"))
        live = base.model("acc_sunhat_cow")
        assert json.loads(json.dumps(model)) == live, "rebuilt cow sun hat differs from the live one: not the same pipeline"
        print("  accessories: rebuilt cow sun hat matches the live model")
    for fn in ACCESSORIES:
        write_plain(B, out, accessory_model(fn, "chicken"))
        print(f"  accessory {fn}_chicken on the hen's head")


def main():
    args = sys.argv[1:]
    base_path = None
    if "--base" in args:
        i = args.index("--base")
        base_path = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    previews = "--previews" in args
    if previews:
        args.remove("--previews")
    out = os.path.abspath(args[0]) if args else os.path.join(HERE, "..", "pack_hen")
    base = C.Base(base_path) if base_path else None
    B = C.load_build_helpers(os.path.join(out, "assets", NS))
    m = build()
    written, atlas, els = C.emit(B, out, m, base)
    emit_accessories(B, out, base)
    names = C.verify_written(out)
    print(f"verified {len(names)} item -> model -> texture chains; files {len(written)}")
    print("palette: " + ", ".join(f"{k} #{v[0]:02x}{v[1]:02x}{v[2]:02x}" for k, v in PALETTE.items()))
    if previews:
        render_all(out)


if __name__ == "__main__":
    main()
