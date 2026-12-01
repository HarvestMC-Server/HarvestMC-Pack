"""Hen rig: a detailed rigged red hen, written as separate part models that the HarvestMC plugin animates live
(livestock.types.chicken look CUSTOM). Same size as the real Minecraft chicken at scale 1.0, same part names and
roles as the old livestock_chicken rig, so ChickenAnimator drives it.

    livestock_chicken            the whole hen, unshifted, with a display block (far away / fallback model)
    livestock_chicken__body      body, NOT shifted (rig "centered": false): rounded torso, breast, gold hackle cape
                                 over the shoulders, saddle rising to the tail, buff fluff under the tail
    livestock_chicken__head      neck (long gold hackles), head, beak, single serrated comb, wattles, bare red face
                                 and earlobes, orange eyes; pivot = base of the neck
    livestock_chicken__wing_l/_r folded wing: shoulder coverts, secondaries, black-tipped primaries; shoulder pivot
    livestock_chicken__tail      black tail with a green sheen, raised fan of feathers, russet coverts; rump pivot
    livestock_chicken__leg_l/_r  feathered thigh, yellow scaly shank, three toes forward and one back; hip pivot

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
# Rig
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
# Palette (the red hen of the pack's animal_textures.py: russet body, gold hackles, black tail with a green
# sheen, red comb and face, horn beak, yellow legs)
# --------------------------------------------------------------------------------------------


def pal(dark, base, light, edge, rim):
    return {"dark": rgb(dark), "base": rgb(base), "light": rgb(light), "edge": rgb(edge), "rim": rgb(rim)}


RUSSET = pal("#7e3a1a", "#b45e2b", "#d78445", "#5a2810", "#e49a5a")
CHESTNUT = pal("#6a3014", "#9c4c26", "#bf6834", "#48200c", "#d4844a")
GOLD = pal("#95561f", "#cd8838", "#eab05e", "#74400f", "#f6cd80")
BUFF = pal("#a3734a", "#d2a571", "#eccb9c", "#8a5c36", "#f6dcb6")
FLUFFP = pal("#7e4526", "#b06a3c", "#cf9161", "#5e3018", "#dfae7e")    # warm russet-buff under the tail
TAIL = pal("#141211", "#272220", "#433b35", "#0a0908", "#625649")
SHEEN = rgb("#2e5a46")
RED, RED_D, RED_L = rgb("#cf2a23"), rgb("#93201a"), rgb("#ee5a49")
HORN, HORN_D = rgb("#e7c679"), rgb("#b88a46")
LEG_C, CLAW_C = rgb("#e6ae36"), rgb("#cdb88c")
IRIS, PUPIL, GLINT = rgb("#e48a1c"), rgb("#140f0d"), rgb("#fff4e0")

PALETTE = {"russet": RUSSET["base"], "chestnut": CHESTNUT["base"], "gold": GOLD["base"], "buff": BUFF["base"],
           "tail": TAIL["base"], "sheen": SHEEN, "red": RED, "beak": HORN, "legs": LEG_C, "eye": IRIS}

# --------------------------------------------------------------------------------------------
# Painters
# --------------------------------------------------------------------------------------------

_img, _put, flow_dir, to_ab, axis_pos, face_light, _hash = C._img, C._put, C.flow_dir, C.to_ab, C.axis_pos, C.face_light, C._hash


def ramp(p, t):
    t = max(0.0, min(1.0, t))
    return lerp(p["dark"], p["base"], t / 0.5) if t < 0.5 else lerp(p["base"], p["light"], (t - 0.5) / 0.5)


def feathers(p, flow=(0, 0, 1), fallback=(0, -1, 0), cell=(4, 6), curv=1.5, amount=1.0, edge_k=0.5, rim_k=0.3, fluff=0.0,
             shaft=False, sheen=0.0, side_k=0.0, vary=0.12):
    """Contour feathers: staggered rows of rounded feather tips pointing along `flow` (model space); each tip a
    dark edge with a lit rim inside it, over a soft light that follows the face (tops lit, undersides darker).
    shaft: a paler quill line down each feather (hackles). sheen: green gloss on lit parts (tail). side_k: a dark
    line between neighbouring feathers (long hackles, so they read as single feathers, not rows of boards).
    vary: how much each feather's tone differs from its neighbours."""
    La_c, Lb_c = cell

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, flow, fallback)
        vn = vnoise(ctx.pw, ctx.ph, 8, ctx.rng)
        seed = ctx.rng.random()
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
                t = (0.25 + 0.55 * vn[y][x]) * (0.45 + 0.75 * fl) * amount
                t += vary * (_hash(seed, row, col_i) - 0.5)
                c = ramp(p, t)
                if sheen and fl > 0.5:
                    c = lerp(c, SHEEN, sheen * (fl - 0.5) * 2 * (0.5 + 0.5 * vn[y][x]))
                if la == edge:
                    c = lerp(c, p["edge"], edge_k)
                elif la == edge - 1:
                    c = lerp(c, p["rim"], rim_k * (0.4 + 0.6 * fl))
                elif side_k and lb == Lb_c - 1 and la < edge - 1:
                    c = lerp(c, p["edge"], side_k)
                elif shaft and lb == Lb_c // 2 and la < edge - 1:
                    c = lerp(c, p["rim"], 0.35)
                if fluff and ctx.rng.random() < fluff:
                    c = lerp(c, p["light"], 0.55)
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-2.0, 2.0))
        return img

    return f


def quills(p, flow, fallback=(0, 0, 1), width=1.0, amount=1.0, tip=None, tip_len=0.35, sheen=0.0, centered=False):
    """Flight / tail feathers: long vanes along `flow`, `width` units wide, a dark line between neighbours, a lit
    edge and a pale shaft; tip = colour of the far end (black tips on the wing), tip_len its share of the length."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, flow, fallback)
        vn = vnoise(ctx.pw, ctx.ph, 8, ctx.rng)
        Wb = max(2, int(round(width * D)))
        seed = ctx.rng.random()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b, La, Lb = to_ab(x, y, ctx.pw, ctx.ph, d)
                bb = b - (Lb - Wb) // 2 if centered else b
                fi = bb // Wb
                lb = bb - fi * Wb
                fl = face_light(ctx, y)
                t = (0.3 + 0.5 * vn[y][x]) * (0.5 + 0.7 * fl) * amount + 0.1 * (_hash(seed, fi) - 0.5)
                c = ramp(p, t)
                stagger = (_hash(seed, fi, 7) - 0.5) * 0.12
                if tip is not None and a >= La * (1 - tip_len + stagger):
                    c = lerp(c, tip, 0.85)
                if sheen and fl > 0.45:
                    c = lerp(c, SHEEN, sheen * (0.5 + 0.5 * vn[y][x]) * min(1.0, (fl - 0.45) * 2.5))
                if lb == Wb - 1:
                    c = lerp(c, p["edge"], 0.6)
                elif lb == 0:
                    c = lerp(c, p["rim"], 0.25)
                elif Wb >= 4 and lb == Wb // 2:
                    c = lerp(c, p["rim"], 0.3)
                if La >= 4 and a == La - 1 and lb in (0, Wb - 1):
                    c = lerp(c, p["edge"], 0.6)
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-2.0, 2.0))
        return img

    return f


def skin(base=RED, dark=RED_D, light=RED_L, bumps=0.1):
    """Bare red skin (comb, wattles): lit on top, darker underneath and towards the bottom, little raised bumps."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                fr = (y + 0.5) / ctx.ph
                if ctx.face == "up":
                    c = lerp(base, light, 0.45)
                elif ctx.face == "down":
                    c = lerp(base, dark, 0.6)
                else:
                    c = lerp(lerp(base, light, 0.3), dark, 0.75 * fr)
                if ctx.rng.random() < bumps:
                    c = lerp(c, light, 0.5)
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-3, 3))
        return img

    return f


def beak(lower=False, nostril=False):
    """Horn beak: a lit ridge on top, darker towards the cutting edge and the tip; a nostril slit near the base."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                fr = (y + 0.5) / ctx.ph
                if ctx.face == "up":
                    dd = abs(x + 0.5 - ctx.pw / 2) / (ctx.pw / 2)
                    c, k = HORN, 1.12 - 0.18 * dd
                elif ctx.face == "down":
                    c, k = HORN_D, 0.9
                elif ctx.face == "north":
                    c, k = lerp(HORN, HORN_D, 0.4), 1.0
                else:
                    c = lerp(HORN, HORN_D, (0.25 + 0.6 * fr) if not lower else 0.55)
                    k = 1.0
                    if nostril:
                        zp = axis_pos(ctx, x, y, 2)
                        if zp and zp[0] > zp[1] * 0.62 and fr < 0.45 and ctx.ph >= 3:
                            c, k = rgb("#6a4a22"), 1.0
                _put(px, x, y, c, k, ctx.rng.uniform(-2, 2))
        return img

    return f


def head_side(box_lo, box_hi, eye_yz, face_r=(0.8, 0.92), lobe_yz=None, lobe_r=0.4):
    """Head feathers (gold, fine, flowing back and down) with the bare red face round the eye and a red earlobe,
    placed by model position (box_lo/box_hi: the box's y and z ranges)."""
    base = feathers(GOLD, (0, 0, 1), cell=(2, 3), curv=1.0, amount=1.05, edge_k=0.35, rim_k=0.25)
    (y0, z0), (y1, z1) = box_lo, box_hi

    def f(ctx):
        img = base(ctx)
        if ctx.face not in ("east", "west"):
            return img
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                zp = axis_pos(ctx, x, y, 2)
                yp = axis_pos(ctx, x, y, 1)
                mz, my = z0 + zp[0], y0 + yp[0]
                dz, dy = (mz - eye_yz[1]) / face_r[1], (my - eye_yz[0]) / face_r[0]
                r2 = dz * dz + dy * dy
                if r2 <= 1.0:
                    c = lerp(RED, RED_D, 0.25 + 0.4 * max(0.0, -dy)) if r2 > 0.55 else lerp(RED, RED_L, 0.15)
                    _put(px, x, y, c, 1.0, ctx.rng.uniform(-3, 3))
                elif r2 <= 1.35:
                    q = px[x, y]
                    px[x, y] = (int(q[0] * 0.85 + RED[0] * 0.15), int(q[1] * 0.8), int(q[2] * 0.8), 255)
                if lobe_yz is not None:
                    lz, ly = (mz - lobe_yz[1]) / lobe_r, (my - lobe_yz[0]) / (lobe_r * 1.2)
                    if lz * lz + ly * ly <= 1.0:
                        _put(px, x, y, lerp(RED, RED_L, 0.2), 1.0, ctx.rng.uniform(-3, 3))
        return img

    return f


def eye(out_face):
    """Round orange eye: red lid ring, orange iris, black pupil, a light glint up front."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        pw, ph = ctx.pw, ctx.ph
        if ctx.face != out_face or pw < 4 or ph < 4:
            for y in range(ph):
                for x in range(pw):
                    _put(px, x, y, RED_D, 1.0, ctx.rng.uniform(-2, 2))
            return img
        cx, cy = (pw - 1) / 2, (ph - 1) / 2
        front_left = out_face == "west"
        for y in range(ph):
            for x in range(pw):
                r = math.hypot((x - cx) / (pw / 2), (y - cy) / (ph / 2))
                if r > 0.95:
                    c = RED_D
                elif r > 0.45:
                    c = lerp(IRIS, rgb("#b8650f"), 0.3 if y > cy else 0.0)
                else:
                    c = PUPIL
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-1, 1))
        gx = int(cx - 0.5) if front_left else int(cx + 0.5)
        px[gx, max(0, int(cy - 0.5))] = GLINT + (255,)
        return img

    return f


def scaly(claw=None, claw_len=0.35, scute_axis=1):
    """Yellow scaly shank / toe: scutes every 0.75 units, lit top, pale horn claw at one end."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                c, k = LEG_C, {"up": 1.1, "down": 0.72, "east": 0.93, "west": 0.93}.get(ctx.face, 1.0)
                sp = axis_pos(ctx, x, y, scute_axis)
                if sp is not None and int(sp[0] * D) % 3 == 0:
                    k *= 0.8
                if claw:
                    ax, sg = claw
                    cp = axis_pos(ctx, x, y, ax)
                    if cp is None:
                        n_ax, n_sg = {"north": (2, -1), "south": (2, 1), "east": (0, 1), "west": (0, -1), "up": (1, 1), "down": (1, -1)}[ctx.face]
                        is_claw = n_ax == ax and n_sg == sg
                    else:
                        p_, L = cp
                        is_claw = (L - p_ < claw_len) if sg > 0 else (p_ < claw_len)
                    if is_claw:
                        c, k = CLAW_C, 1.05
                _put(px, x, y, c, k, ctx.rng.uniform(-2.5, 2.5))
        return img

    return f


# Materials ---------------------------------------------------------------------------------

BACK = feathers(CHESTNUT, (0, 0, 1), cell=(4, 6), curv=1.6, amount=1.0)
SIDES = feathers(RUSSET, (0, 0, 1), fallback=(0, -1, 0), cell=(4, 6), curv=1.6, amount=1.0)
BREAST = feathers(RUSSET, (0, -1, 0), fallback=(0, 0, 1), cell=(3, 5), curv=1.3, amount=1.05)
REAR = feathers(RUSSET, (0, -1, 0), fallback=(0, 0, 1), cell=(3, 5), curv=1.3, amount=0.95)
UNDER = feathers(BUFF, (0, 0, 1), cell=(3, 4), curv=2.0, amount=0.9, edge_k=0.35, fluff=0.06)
FLUFF = feathers(FLUFFP, (0, -1, 0), fallback=(0, 0, 1), cell=(3, 3), curv=2.2, amount=0.95, edge_k=0.3, fluff=0.08)
# hackles: long narrow streaks of varied gold, the tips barely marked
CAPE = feathers(GOLD, (0, 0, 1), fallback=(0, -1, 0), cell=(9, 3), curv=2.0, amount=1.0, edge_k=0.2, rim_k=0.15,
                shaft=True, side_k=0.18, vary=0.3)
HACKLE = feathers(GOLD, (0, -1, 0), fallback=(0, 0, 1), cell=(9, 3), curv=2.0, amount=1.0, edge_k=0.2, rim_k=0.15,
                  shaft=True, side_k=0.18, vary=0.3)
HEADF = feathers(GOLD, (0, 0, 1), fallback=(0, -1, 0), cell=(2, 3), curv=1.0, amount=1.05, edge_k=0.35, rim_k=0.25)
THROAT = feathers(GOLD, (0, -1, 0), fallback=(0, 0, 1), cell=(2, 3), curv=1.0, amount=0.85, edge_k=0.35)
THIGH = feathers(RUSSET, (0, -1, 0), fallback=(0, 0, 1), cell=(3, 3), curv=2.0, amount=0.85, edge_k=0.4, fluff=0.05)
COMB = skin()
WATTLE = skin(bumps=0.06)
LEG = scaly()


def body_mat(top=BACK, sides=SIDES, front=BREAST, back=REAR, under=UNDER):
    return {"up": top, "down": under, "north": front, "south": back, "east": sides, "west": sides}


# --------------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------------

Hen = C.Crow     # bx / sbx in rig coordinates


def build_body(m):
    m.p("body")
    # rounded torso from crossed boxes: a core, wider flanks, a longer keel, a taller middle
    m.bx((-2.7, 4.6, -3.4), (2.7, 9.9, 3.4), body_mat(), label="core")
    m.bx((-3.15, 5.3, -2.6), (3.15, 9.2, 2.8), body_mat(), label="flanks")
    m.bx((-2.2, 5.2, -4.3), (2.2, 9.4, 4.2), body_mat(), label="keel")
    m.bx((-2.1, 4.1, -2.6), (2.1, 10.4, 2.8), body_mat(), label="middle")
    # full breast pushed forward and low
    m.bx((-1.6, 5.8, -4.85), (1.6, 8.9, -4.3), body_mat(), label="breast")
    m.bx((-1.75, 3.8, -1.6), (1.75, 4.1, 2.0), body_mat(under=UNDER, sides=UNDER, front=UNDER, back=UNDER), label="belly")
    # gold hackles falling over the shoulders, saddle rising to the tail
    m.bx((-2.3, 9.6, -3.9), (2.3, 10.65, -0.8), body_mat(top=CAPE, sides=HACKLE, front=HACKLE, back=CAPE), label="cape")
    # one sloped saddle: the back line rising smoothly from the shoulders to the tail
    m.bx((-1.95, 9.2, 0.6), (1.95, 10.4, 4.4), body_mat(), ("x", -22.5, (0, 9.8, 0.6)), label="saddle")
    m.bx((-2.2, 6.0, 3.6), (2.2, 10.4, 4.65), body_mat(), label="rump")
    # soft buff fluff under the tail
    m.bx((-2.0, 4.7, 4.2), (2.0, 7.0, 4.9), body_mat(top=FLUFF, sides=FLUFF, front=FLUFF, back=FLUFF, under=FLUFF), label="fluff")
    m.bx((-1.3, 5.2, 4.9), (1.3, 6.4, 5.2), body_mat(top=FLUFF, sides=FLUFF, front=FLUFF, back=FLUFF, under=FLUFF), label="fluff_tip")


SKULL_LO, SKULL_HI = (11.9, -6.5), (14.0, -3.5)       # (y, z) of the skull box
EYE_YZ = (13.05, -5.3)
LOBE_YZ = (12.25, -4.15)


def build_head(m):
    m.p("head")
    # neck: a short wide base over the joint, then the neck itself leaning forward up to the head
    neckm = body_mat(top=CAPE, sides=HACKLE, front=HACKLE, back=HACKLE, under=HACKLE)
    m.bx((-1.75, 8.6, -4.4), (1.75, 10.5, -1.9), neckm, label="neck_base")
    m.bx((-1.45, 8.8, -4.3), (1.45, 12.8, -2.1), body_mat(top=HEADF, sides=HACKLE, front=THROAT, back=HACKLE, under=THROAT),
         ("x", -22.5, (0, 8.8, -3.2)), label="neck")
    side = head_side(SKULL_LO, SKULL_HI, EYE_YZ, lobe_yz=LOBE_YZ)
    m.bx((-1.35, SKULL_LO[0], SKULL_LO[1]), (1.35, SKULL_HI[0], SKULL_HI[1]),
         {"up": HEADF, "down": THROAT, "north": HEADF, "south": HACKLE, "east": side, "west": side}, label="skull")
    m.bx((-1.05, 14.0, -6.1), (1.05, 14.3, -3.8), HEADF, label="crown")
    m.bx((-1.15, 11.45, -6.3), (1.15, 11.9, -4.2), body_mat(top=THROAT, sides=THROAT, front=THROAT, back=THROAT, under=THROAT), label="throat")
    # beak: broad base, narrower middle, a tip curving down; thin lower mandible
    m.bx((-0.6, 12.4, -7.25), (0.6, 13.25, -6.5), beak(nostril=True), label="beak_base")
    m.bx((-0.45, 12.3, -7.75), (0.45, 13.0, -7.25), beak(), label="beak_mid")
    m.bx((-0.28, 12.05, -8.05), (0.28, 12.75, -7.75), beak(), label="beak_tip")
    m.bx((-0.45, 12.0, -7.3), (0.45, 12.4, -6.5), beak(lower=True), label="beak_lower")
    # single comb: a blade along the crown running down to the beak, five rounded points
    m.bx((-0.32, 14.25, -6.8), (0.32, 14.8, -3.6), COMB, label="comb_blade")
    m.bx((-0.3, 13.25, -7.0), (0.3, 14.3, -6.55), COMB, label="comb_front")
    for i, (z0, z1, top) in enumerate(((-6.75, -6.2, 15.3), (-6.05, -5.45, 15.75), (-5.35, -4.75, 15.95), (-4.65, -4.05, 15.8), (-3.95, -3.4, 15.35))):
        m.bx((-0.27, 14.8, z0), (0.27, top, z1), COMB, label=f"comb_point{i}")
    m.bx((-0.28, 14.2, -3.6), (0.28, 14.85, -3.0), COMB, label="comb_back")
    # wattles: two small lobes under the beak
    for s, n in ((-1, "l"), (1, "r")):
        m.sbx(s, (0.08, 0.62), (11.0, 12.1), (-6.95, -6.2), WATTLE, label=f"wattle_{n}")
        m.sbx(s, (0.16, 0.54), (10.7, 11.0), (-6.85, -6.3), WATTLE, label=f"wattle_tip_{n}")
    m.bx((-1.47, 12.6, -5.8), (-1.35, 13.5, -4.85), eye("west"), label="eye_l")
    m.bx((1.35, 12.6, -5.8), (1.47, 13.5, -4.85), eye("east"), label="eye_r")


def wing_mats():
    cov = {"up": BACK, "down": UNDER, "all": feathers(RUSSET, (0, 0, 1), fallback=(0, -1, 0), cell=(3, 4), curv=1.4, amount=1.1)}
    bow = {"up": BACK, "down": UNDER, "all": feathers(CHESTNUT, (0, 0, 1), fallback=(0, -1, 0), cell=(2, 3), curv=1.2, amount=1.1)}
    sec = {"up": BACK, "down": UNDER, "all": quills(RUSSET, (0, 0, 1), width=0.85, amount=1.05, tip=rgb("#4a2a18"), tip_len=0.2)}
    prim = {"up": quills(CHESTNUT, (0, 0, 1), width=0.7, amount=0.8), "down": UNDER,
            "all": quills(CHESTNUT, (0, 0, 1), width=0.7, amount=0.9, tip=rgb("#3a2216"), tip_len=0.35)}
    return cov, bow, sec, prim


def build_wing(m, s):
    n = "l" if s < 0 else "r"
    cov, bow, sec, prim = wing_mats()
    m.p(f"wing_{n}")
    m.sbx(s, (2.95, 3.5), (7.5, 9.6), (-2.9, 1.4), cov, label=f"coverts_{n}")
    m.sbx(s, (3.0, 3.62), (8.3, 9.5), (-3.1, -1.9), bow, label=f"bow_{n}")
    m.sbx(s, (2.9, 3.4), (5.4, 7.7), (-2.3, 3.2), sec, label=f"secondaries_{n}")
    # primaries tucked under the secondaries, tips ending at the rump, not past it
    m.sbx(s, (2.75, 3.2), (5.8, 7.4), (2.2, 4.25), prim, label=f"primaries_{n}")
    m.sbx(s, (2.7, 3.05), (6.15, 7.1), (4.25, 4.65), prim, label=f"wingtip_{n}")


def build_tail(m):
    m.p("tail")
    tq = {"all": quills(TAIL, (0, 0, 1), fallback=(0, 1, 0), width=0.7, sheen=0.55, centered=True),
          "up": quills(TAIL, (0, 0, 1), width=0.7, sheen=0.7, centered=True),
          "down": quills(TAIL, (0, 0, 1), width=0.7, amount=0.7, centered=True)}
    covm = {"all": feathers(CHESTNUT, (0, 0, 1), fallback=(0, -1, 0), cell=(3, 4), curv=1.6, amount=1.05),
            "down": FLUFF}
    tq_up = {"all": quills(TAIL, (0, 1, 0), fallback=(0, 0, 1), width=0.7, sheen=0.55, centered=True),
             "north": quills(TAIL, (0, 1, 0), width=0.7, sheen=0.4, centered=True),
             "south": quills(TAIL, (0, 1, 0), width=0.7, amount=0.75, centered=True)}
    # A hen's tail is a fan seen from the side and a narrow upturned wedge from behind: broad layers of feathers
    # at 22.5, 45 and 67.5 degrees, narrower the higher they are, overlapping into one fan with the tips apart.
    m.bx((-0.95, 9.2, 3.9), (0.95, 10.6, 7.2), tq, ("x", -22.5, (0, 9.2, 3.9)), label="rectrix_low")
    m.bx((-0.75, 9.5, 3.9), (0.75, 10.9, 6.9), tq, ("x", -45, (0, 9.5, 3.9)), label="rectrix_mid")
    m.bx((-0.5, 10.0, 3.4), (0.5, 12.6, 4.6), tq_up, ("x", 22.5, (0, 10.0, 3.4)), label="rectrix_high")
    # russet coverts lying over the base of the tail, warm fluff beneath it
    m.bx((-1.3, 9.2, 3.2), (1.3, 10.5, 5.2), covm, ("x", -22.5, (0, 9.4, 3.2)), label="tail_coverts")
    m.bx((-1.1, 8.4, 4.4), (1.1, 9.4, 5.4), covm, ("x", -22.5, (0, 9.0, 4.4)), label="under_coverts")


def build_leg(m, s):
    n = "l" if s < 0 else "r"
    m.p(f"leg_{n}")
    m.sbx(s, (0.55, 2.0), (3.3, 5.2), (-0.4, 1.5), THIGH, label=f"thigh_{n}")
    m.sbx(s, (0.95, 1.6), (2.9, 3.5), (0.2, 0.95), LEG, label=f"hock_{n}")
    m.sbx(s, (1.0, 1.55), (0.35, 3.0), (0.3, 0.85), LEG, label=f"shank_{n}")
    fwd = scaly(claw=(2, -1), scute_axis=2)
    back = scaly(claw=(2, 1), scute_axis=2)
    m.sbx(s, (1.05, 1.5), (0.0, 0.38), (-1.9, 0.75), fwd, label=f"toe_mid_{n}")
    ankle = (s * 1.27, 0.2, 0.55)
    m.sbx(s, (1.07, 1.48), (0.02, 0.36), (-1.3, 0.6), fwd, ("y", s * 22.5, ankle), label=f"toe_in_{n}")
    m.sbx(s, (1.07, 1.48), (0.01, 0.35), (-1.4, 0.6), fwd, ("y", -s * 22.5, ankle), label=f"toe_out_{n}")
    m.sbx(s, (1.08, 1.47), (0.0, 0.34), (0.75, 1.6), back, label=f"toe_back_{n}")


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
