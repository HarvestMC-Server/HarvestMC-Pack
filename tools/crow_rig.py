"""Crow rig: a rigged crow, written as separate part models that the HarvestMC plugin animates live.

    crow_rig              the whole crow (wings spread), unshifted, with a display block (fallback when not rigged)
    crow_rig__body        body, NOT shifted (rig "centered": false)
    crow_rig__head        head, neck, beak, throat hackles; pivot = neck joint
    crow_rig__wing_l/_r   inner wing (arm), shoulder pivot
    crow_rig__hand_l/_r   outer wing (hand) with six splayed primary "fingers", wrist pivot (follows the arm)
    crow_rig__tail        tail fan, rump pivot
    crow_rig__leg_l/_r    feathered thigh, tarsus, three toes forward and one back; hip pivot

Standalone like farm_v4.py: it never rebuilds the pack (never run build.py for this), it only writes these models
into an overlay folder with the pack's assets/harvestmc/... layout, plus <out>/crow_rig.rig.json (the rig.json
entry for the plugin):

    python3 -I crow_rig.py <out pack folder> --base <live pack folder or zip> [--previews]

    --base       the live pack, read as data only: display convention (live crow), name clashes
    --previews   also render posed previews (rest, perched/folded, flight up/down, peck, flap cycle) from the
                 written part models into <out>/previews (needs numpy)

Coordinates: rig coordinates (x and z centred on 0, y absolute, y=0 the ground), front = -z (beak), left = -x,
up = +y, 16 units = 1 block. Crow.bx converts them for lib.Model.box. Element rotations are single-axis multiples
of 22.5 degrees within -45..45, given here as the JSON angle (Minecraft's rotation is right-handed).

Every part except the body is shifted like build.py's shift_part: the pivot lands on model (8, 8, 8). The plugin
places a part at its pivot and rotates it about model (8, 8, 8); rotations are in model space (front -z, left -x),
right-handed. For a left part (side -1) "wing up" is rotZ(-a); the right side is mirrored (rotZ(+a)).
The hand is a child of the arm: hand world transform = arm transform o hand local transform.

The wings are modelled spread (as in flight). Folded (perched) is a pose, see FOLD / POSES below:
    folded arm   left  rotZ(-90) . rotY(+90)   right rotZ(+90) . rotY(-90)   (rotY applied first)
    folded hand  left  local rotY(-6)          right local rotY(+6)          (hand world = arm o hand local)
    flight       arm rotZ(-/+50) left/right, hand rotZ(-/+25) with a phase lag, legs rotX(-115)
    peck         head rotX(-60); the beak tip then stops at y 2.4 with a level body, so pitch the whole bird
                 ~18 degrees nose-down about the hips (legs counter-rotated) to touch the ground
"""
import ast
import copy
import json
import math
import os
import random
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402
import lib  # noqa: E402
from lib import Model, vnoise, rgb, lerp, clamp  # noqa: E402

# The crow is small (about 1.2 blocks long): 4 texels per unit keeps beak, eyes, toes and the primary
# "fingers" readable. lib.Model.box reads lib.DENSITY when a box is added; build() sets it only while the
# crow's boxes are added, so importing this module changes nothing for other tools.
D = 4

NAME = "crow_rig"
NS = "harvestmc"


# --------------------------------------------------------------------------------------------
# build.py helpers, loaded without executing build.py's main() (same approach as farm_v2/v3/v4)
# --------------------------------------------------------------------------------------------

def load_build_helpers(assets):
    src = open(os.path.join(HERE, "build.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = {"write", "write_json", "item_def", "display_for", "cull_faces", "shift_part"}
    names = {"NS", "OPP", "AX", "STATS"}
    keep = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in funcs:
            keep.append(node)
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            keep.append(node)
    ns = {"os": os, "json": json, "math": math, "ASSETS": assets}
    exec(compile(ast.Module(body=keep, type_ignores=[]), os.path.join(HERE, "build.py"), "exec"), ns)
    missing = (funcs | names) - set(ns)
    assert not missing, ("build.py helpers not found", missing)
    return ns


# --------------------------------------------------------------------------------------------
# Live pack access (folder or zip), read as data only
# --------------------------------------------------------------------------------------------

class Base:
    def __init__(self, path):
        self.path = path
        self.zip = zipfile.ZipFile(path) if path and path.lower().endswith(".zip") else None

    def _read(self, rel):
        rel = "assets/harvestmc/" + rel
        if self.zip:
            return self.zip.read(rel)
        with open(os.path.join(self.path, *rel.split("/")), "rb") as f:
            return f.read()

    def has(self, rel):
        rel = "assets/harvestmc/" + rel
        if self.zip:
            return rel in self.zip.namelist()
        return os.path.exists(os.path.join(self.path, *rel.split("/")))

    def model(self, name):
        return json.loads(self._read(f"models/item/{name}.json"))


# --------------------------------------------------------------------------------------------
# Rig: pivots (rig coordinates), roles, sides
# --------------------------------------------------------------------------------------------

PIVOTS = {
    "body": (0.0, 0.0, 0.0),
    "head": (0.0, 8.2, -3.6),       # neck joint
    "wing_l": (-2.5, 7.8, -2.4),    # shoulders
    "wing_r": (2.5, 7.8, -2.4),
    "hand_l": (-8.0, 7.8, -2.4),    # wrists
    "hand_r": (8.0, 7.8, -2.4),
    "tail": (0.0, 5.8, 3.8),        # rump
    "leg_l": (-1.1, 3.8, 0.8),      # hips
    "leg_r": (1.1, 3.8, 0.8),
}
PARTS = tuple(PIVOTS)
PARENT = {"hand_l": "wing_l", "hand_r": "wing_r"}


def role_of(part):
    return part.split("_")[0]


def side_of(part):
    return -1 if part.endswith("_l") else 1 if part.endswith("_r") else 0


def rig_entry():
    parts = {}
    for p in PARTS:
        parts[p] = {"pivot": [round(v, 3) for v in PIVOTS[p]], "role": role_of(p), "side": side_of(p),
                    "model": f"{NAME}__{p}", "centered": p != "body"}
    return {NAME: {"parts": parts}}


# --------------------------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------------------------

BASE = rgb("#1b1d24")     # glossy black
HI = rgb("#2a2f3d")       # highlight
SHEEN = rgb("#3b4256")    # blue iridescent sheen
PURPLE = rgb("#3b3654")   # purple iridescent sheen (mixed in patches)
SHADOW = rgb("#0e0f13")   # feather edges, deep shadow
MATTE = rgb("#202026")    # duller underside / belly down
BEAK_C = rgb("#2b2b2e")
LEG_C = rgb("#3a3a3e")
CLAW_C = rgb("#18181b")
EYE_C = rgb("#0a0a0a")
IRIS_C = rgb("#1d1714")
LID_C = rgb("#121318")
GLINT_C = rgb("#e8e8e8")

PALETTE = {"base": BASE, "highlight": HI, "sheen": SHEEN, "purple sheen": PURPLE, "shadow": SHADOW, "matte": MATTE,
           "beak": BEAK_C, "legs": LEG_C, "claws": CLAW_C, "eye": EYE_C, "glint": GLINT_C}


# --------------------------------------------------------------------------------------------
# Painters (take a lib.Ctx, return a pw x ph RGBA image). ctx.rng is seeded per model/element/face.
# --------------------------------------------------------------------------------------------

# model axis (index, sign) that runs along image u (to the right) and image v (downwards), per face;
# same as Minecraft's default face UVs (and render.CORN)
FACE_UV = {
    "north": ((0, -1), (1, -1)),
    "south": ((0, 1), (1, -1)),
    "east": ((2, -1), (1, -1)),
    "west": ((2, 1), (1, -1)),
    "up": ((0, 1), (2, 1)),
    "down": ((0, 1), (2, -1)),
}


def _img(ctx):
    return Image.new("RGBA", (ctx.pw, ctx.ph))


def _put(px, x, y, col, k=1.0, n=0.0):
    px[x, y] = (clamp(col[0] * k + n), clamp(col[1] * k + n), clamp(col[2] * k + n), 255)


def flow_dir(face, flow, fallback=(0, -1, 0)):
    """Image-space direction (axis aligned) of a model-space feather flow on a face."""
    (ia, sa), (ib, sb) = FACE_UV[face]
    for vec in (flow, fallback, (0, -1, 0), (0, 0, 1)):
        fu, fv = vec[ia] * sa, vec[ib] * sb
        if abs(fu) > 1e-6 or abs(fv) > 1e-6:
            if abs(fu) >= abs(fv):
                return (1 if fu > 0 else -1, 0)
            return (0, 1 if fv > 0 else -1)
    return (0, 1)


def to_ab(x, y, pw, ph, d):
    """(a, b, La, Lb): a runs along the flow (towards the feather tips), b across it."""
    if d == (1, 0):
        return x, y, pw, ph
    if d == (-1, 0):
        return pw - 1 - x, y, pw, ph
    if d == (0, 1):
        return y, x, ph, pw
    return ph - 1 - y, x, ph, pw


def axis_pos(ctx, x, y, axis):
    """(position from the low end, length) in units of texel (x, y) along model axis `axis`, or None when the
    axis is the face normal."""
    (ia, sa), (ib, sb) = FACE_UV[ctx.face]
    if axis == ia:
        fr = (x + 0.5) / ctx.pw
        return (fr if sa > 0 else 1 - fr) * ctx.w, ctx.w
    if axis == ib:
        fr = (y + 0.5) / ctx.ph
        return (fr if sb > 0 else 1 - fr) * ctx.h, ctx.h
    return None


def face_light(ctx, y):
    """How much sheen a face catches: tops shine, sides shine towards their top, undersides stay matte."""
    f = ctx.face
    up = 1 - (y + 0.5) / ctx.ph
    if f == "up":
        return 1.0
    if f == "down":
        return 0.15
    if f in ("north", "south"):
        return 0.4 + 0.3 * up
    return 0.3 + 0.5 * up


def ramp(t, purple=0.0):
    """Black -> highlight -> blue sheen, with an optional purple cast."""
    t = max(0.0, min(1.0, t))
    if t < 0.55:
        c = lerp(BASE, HI, t / 0.55)
    else:
        c = lerp(HI, SHEEN, (t - 0.55) / 0.45)
    if purple > 0:
        c = lerp(c, PURPLE, purple)
    return c


def _hash(*v):
    return random.Random(hash(v) & 0xFFFFFFF).random()


def plumage(flow=(0, 0, 1), fallback=(0, -1, 0), cell=(4, 6), curv=1.5, amount=0.85, edge_k=0.55, rim_k=0.3, fluff=0.0, matte=False):
    """Contour feathers: staggered rows of scalloped feather tips pointing along `flow` (model space), each tip
    a thin dark edge with a faint lit rim inside it, over a smooth sheen that follows the face's orientation
    (tops glossy blue/purple, sides fading downwards, undersides matte). fluff: a few ragged pale wisps."""
    La_c, Lb_c = cell

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, flow, fallback)
        vn = vnoise(ctx.pw, ctx.ph, 10, ctx.rng)
        vp = vnoise(ctx.pw, ctx.ph, 14, ctx.rng)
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
                t = (0.3 + 0.7 * vn[y][x]) * fl * amount
                c = ramp(t, 0.4 * fl if vp[y][x] > 0.58 else 0.0)
                if matte:
                    c = lerp(c, MATTE, 0.5)
                k = (1 + 0.04 * (_hash(seed, row, col_i) - 0.5)) * (0.97 + 0.06 * la / max(1, La_c - 1))
                if la == edge:
                    c = lerp(c, SHADOW, edge_k)
                elif la == edge - 1:
                    c = lerp(c, SHEEN if fl > 0.6 else HI, rim_k * (0.4 + 0.6 * fl))
                if fluff and ctx.rng.random() < fluff:
                    c = lerp(c, (50, 50, 58), 0.5)
                _put(px, x, y, c, k, ctx.rng.uniform(-1.5, 1.5))
        return img

    return f


def quills(flow, fallback=(0, 0, 1), width=1.0, amount=0.8, shaft=True, centered=False, tips=True, matte=False):
    """Flight feathers (secondaries, primaries, rectrices): long vanes along `flow`, `width` units wide, a dark
    line between neighbours, a lit edge, a paler shaft, dark-cornered rounded tips at the far end, over the same
    smooth sheen. centered: feather boundaries are measured from the face centre (so stacked plates of
    different widths line up, e.g. the tail)."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, flow, fallback)
        vn = vnoise(ctx.pw, ctx.ph, 10, ctx.rng)
        vp = vnoise(ctx.pw, ctx.ph, 14, ctx.rng)
        Wb = max(2, int(round(width * D)))
        seed = ctx.rng.random()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b, La, Lb = to_ab(x, y, ctx.pw, ctx.ph, d)
                bb = b - (Lb - Wb) // 2 if centered else b
                fi = bb // Wb
                lb = bb - fi * Wb
                fl = face_light(ctx, y)
                t = (0.3 + 0.7 * vn[y][x]) * fl * amount
                c = ramp(t, 0.35 * fl if vp[y][x] > 0.6 else 0.0)
                if matte:
                    c = lerp(c, MATTE, 0.45)
                k = 1 + 0.05 * (_hash(seed, fi) - 0.5)
                if lb == Wb - 1:
                    c = lerp(c, SHADOW, 0.6)
                elif lb == 0:
                    c = lerp(c, SHEEN if fl > 0.6 else HI, 0.22)
                elif shaft and Wb >= 4 and lb == Wb // 2:
                    c = lerp(c, HI, 0.35)
                if tips and La >= 4 and a == La - 1 and lb in (0, Wb - 1):
                    c = lerp(c, SHADOW, 0.6)
                _put(px, x, y, c, k, ctx.rng.uniform(-1.5, 1.5))
        return img

    return f


def beak(base=BEAK_C, lower=False):
    """Horny bill: a lit culmen ridge on top, sides lighter at the top and dark along the cutting edge,
    a few pale worn flecks, darker underneath."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                k = 1.0
                if ctx.face == "up":
                    dd = abs(x + 0.5 - ctx.pw / 2) / (ctx.pw / 2)
                    k = 1.32 - 0.4 * dd
                elif ctx.face == "down":
                    k = 0.72
                elif ctx.face == "north":
                    k = 1.08 - 0.25 * (y + 0.5) / ctx.ph
                else:
                    fr = (y + 0.5) / ctx.ph
                    k = (1.18 - 0.38 * fr) if not lower else (0.95 - 0.2 * fr)
                    if y == ctx.ph - 1 and not lower and ctx.ph > 2:
                        k *= 0.7
                    if y == 0 and lower and ctx.ph > 2:
                        k *= 0.7
                if ctx.rng.random() < 0.05:
                    k *= 1.15
                _put(px, x, y, base, k, ctx.rng.uniform(-2, 2))
        return img

    return f


def bristles():
    """Nasal bristles: the forehead feathers carried forward over the nostrils as stiff bristles lying along
    -z: head-feather blacks with fine glossy lines, the free (front) edge slightly darker."""
    line = rgb("#353b4e")

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        d = flow_dir(ctx.face, (0, 0, -1), (0, -1, 0))
        vn = vnoise(ctx.pw, ctx.ph, 6, ctx.rng)
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b, La, Lb = to_ab(x, y, ctx.pw, ctx.ph, d)
                fl = face_light(ctx, y)
                c = ramp((0.3 + 0.5 * vn[y][x]) * fl * 0.8)
                k = 1.0
                if b % 3 == 1 and (a + b) % 4 != 3:
                    c = lerp(c, line, 0.35 * (0.5 + 0.5 * fl))
                if a >= La - 1:
                    k = 0.82
                _put(px, x, y, c, k, ctx.rng.uniform(-1.5, 1.5))
        return img

    return f


def eye(out_face):
    """Dark eye on the side face `out_face`: rounded lid ring, black pupil, a hint of brown iris low down and a
    single light glint up front."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        pw, ph = ctx.pw, ctx.ph
        if ctx.face != out_face or pw < 4 or ph < 4:
            for y in range(ph):
                for x in range(pw):
                    _put(px, x, y, LID_C, 1.0, ctx.rng.uniform(-1, 1))
            return img
        front_left = out_face == "west"          # west: u -> +z, the front (-z) is on the left
        for y in range(ph):
            for x in range(pw):
                corner = (x in (0, pw - 1)) and (y in (0, ph - 1))
                border = x in (0, pw - 1) or y in (0, ph - 1)
                if corner:
                    c = ramp(0.35)
                elif border:
                    c = LID_C
                else:
                    c = EYE_C
                    if y == ph - 2 and x not in (1, pw - 2):
                        c = IRIS_C
                _put(px, x, y, c, 1.0, ctx.rng.uniform(-1, 1))
        gx = 1 if front_left else pw - 2
        px[gx, 1] = GLINT_C + (255,)
        return img

    return f


def scaly(base=LEG_C, claw=None, claw_len=0.4, scute_axis=1):
    """Scaly bare leg / toe: scutes across `scute_axis` every 0.75 units, lit top, dark claw at one end.
    claw = (axis, sign): the toe tip, e.g. (2, -1) for a toe pointing forward (-z)."""

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                c = base
                k = 1.0
                if ctx.face == "up":
                    k = 1.12
                elif ctx.face == "down":
                    k = 0.7
                elif ctx.face in ("east", "west"):
                    k = 0.92
                sp = axis_pos(ctx, x, y, scute_axis)
                if sp is not None:
                    p, L = sp
                    if int(p * D) % 3 == 0:
                        k *= 0.78
                if claw:
                    ax, sg = claw
                    cp = axis_pos(ctx, x, y, ax)
                    is_claw = False
                    if cp is None:
                        n_ax, n_sg = {"north": (2, -1), "south": (2, 1), "east": (0, 1), "west": (0, -1), "up": (1, 1), "down": (1, -1)}[ctx.face]
                        is_claw = n_ax == ax and n_sg == sg
                    else:
                        p, L = cp
                        is_claw = (L - p < claw_len) if sg > 0 else (p < claw_len)
                    if is_claw:
                        c = CLAW_C
                        k = 1.25 if ctx.face == "up" else 1.0
                _put(px, x, y, c, k, ctx.rng.uniform(-2.5, 2.5))
        return img

    return f


# Materials ---------------------------------------------------------------------------------

BODY = plumage((0, 0, 1), cell=(4, 6), amount=0.85, edge_k=0.4, rim_k=0.22)
BACK = plumage((0, 0, 1), cell=(4, 6), amount=1.0, edge_k=0.4, rim_k=0.22)
CHEST = plumage((0, -1, 0), fallback=(0, 0, 1), cell=(3, 5), amount=0.8)
BELLY = plumage((0, 0, 1), cell=(3, 5), curv=2.0, amount=0.55, edge_k=0.4, fluff=0.05, matte=True)
NAPE = plumage((0, 0, 1), cell=(3, 5), amount=0.95)
HEAD = plumage((0, 0, 1), fallback=(0, -1, 0), cell=(3, 4), curv=1.0, amount=0.9, edge_k=0.4)
HACKLE = plumage((0, -1, 0), fallback=(0, 0, 1), cell=(5, 2), curv=2.5, amount=0.75, edge_k=0.6)
THIGH = plumage((0, -1, 0), fallback=(0, 0, 1), cell=(3, 4), amount=0.6, matte=True)
BILL = beak()
JAW = beak(lower=True)
BRISTLE = bristles()
LEG = scaly()


def body_mat(top=BACK, sides=BODY, front=CHEST, back=BODY, under=BELLY):
    return {"up": top, "down": under, "north": front, "south": back, "east": sides, "west": sides}


# --------------------------------------------------------------------------------------------
# Model helper in rig coordinates
# --------------------------------------------------------------------------------------------

ALLOWED = (-45.0, -22.5, 22.5, 45.0)


class Crow(Model):
    def bx(self, lo, hi, mat, rot=None, label="", skip=()):
        """Box from lo to hi in rig coordinates. rot = (axis, json angle, origin in rig coordinates)."""
        lo, hi = list(lo), list(hi)
        for k in range(3):
            if lo[k] > hi[k]:
                lo[k], hi[k] = hi[k], lo[k]
        r = None
        if rot:
            axis, ang, o = rot
            ang = float(ang)
            assert ang in ALLOWED, (label, ang)
            r = (axis, -ang, tuple(o))   # lib.Model.box writes -angle
        return self.box(tuple(lo), tuple(hi), mat, rot=r, skip=skip, label=label)

    def sbx(self, s, u, y, z, mat, rot=None, label="", skip=()):
        """Box on side s (-1 left, +1 right); u = (u0, u1) is the outward distance from the mid-plane."""
        return self.bx((s * u[0], y[0], z[0]), (s * u[1], y[1], z[1]), mat, rot, label, skip)


# --------------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------------

def build_body(m):
    m.p("body")
    # egg-shaped torso from stacked boxes: widest just behind the chest, narrowing to the rump
    m.bx((-2.3, 4.0, -3.6), (2.3, 8.1, 2.8), body_mat(), label="torso")
    m.bx((-2.5, 4.5, -3.0), (2.5, 7.6, 1.4), body_mat(), label="flanks")
    m.bx((-1.9, 8.1, -3.25), (1.9, 8.6, 2.2), body_mat(), label="mantle")
    for s, n in ((-1, "l"), (1, "r")):
        m.sbx(s, (1.75, 2.62), (7.9, 8.45), (-2.8, 1.2), body_mat(), label=f"scapulars_{n}")
    m.bx((-2.0, 4.4, -4.2), (2.0, 7.9, -3.6), body_mat(top=NAPE), label="chest")
    m.bx((-1.55, 4.9, -4.6), (1.55, 7.4, -4.2), body_mat(top=NAPE), label="breast")
    m.bx((-1.9, 3.5, -3.0), (1.9, 4.0, 2.2), body_mat(top=BELLY, sides=BELLY, front=BELLY, back=BELLY), label="belly")
    m.bx((-1.8, 4.6, 2.8), (1.8, 7.8, 4.2), body_mat(), label="rump")
    m.bx((-1.5, 7.8, 2.2), (1.5, 8.3, 3.8), body_mat(), label="rump_top")
    m.bx((-1.3, 4.45, 4.2), (1.3, 5.6, 5.4), body_mat(top=BELLY, sides=BELLY, back=BELLY), label="undertail")


def build_head(m):
    m.p("head")
    m.bx((-1.7, 6.9, -5.0), (1.7, 9.5, -2.6), body_mat(top=NAPE, sides=NAPE, front=HACKLE, back=NAPE, under=HACKLE), label="neck")
    m.bx((-1.8, 7.8, -7.0), (1.8, 10.7, -3.4), body_mat(top=HEAD, sides=HEAD, front=HEAD, back=NAPE, under=HACKLE), label="skull")
    m.bx((-1.5, 10.7, -6.6), (1.5, 11.0, -3.7), HEAD, label="crown")
    m.bx((-1.3, 8.3, -7.5), (1.3, 10.2, -7.0), HEAD, label="forehead")
    m.bx((-1.5, 7.0, -7.0), (1.5, 7.8, -4.4), HACKLE, label="throat")
    m.bx((-0.6, 6.4, -6.4), (0.6, 7.05, -5.0), HACKLE, label="hackle_c")
    m.bx((-1.3, 6.55, -5.9), (-0.4, 7.1, -4.7), HACKLE, label="hackle_l")
    m.bx((0.4, 6.6, -5.5), (1.3, 7.0, -4.5), HACKLE, label="hackle_r")
    # bill: upper mandible stepping down to a hooked tip, thin lower mandible, nasal bristles over the base
    m.bx((-0.95, 8.25, -8.3), (0.95, 9.65, -7.05), BILL, label="bill_base")
    m.bx((-0.7, 8.3, -9.3), (0.7, 9.4, -8.3), BILL, label="bill_mid")
    m.bx((-0.45, 8.3, -10.0), (0.45, 9.05, -9.3), BILL, label="bill_tip")
    m.bx((-0.3, 7.95, -10.2), (0.3, 8.75, -9.7), BILL, label="bill_hook")
    m.bx((-0.8, 7.85, -8.9), (0.8, 8.3, -6.95), JAW, label="jaw")
    m.bx((-0.5, 7.95, -9.7), (0.5, 8.3, -8.9), JAW, label="jaw_tip")
    m.bx((-0.8, 9.35, -8.7), (0.8, 9.9, -7.2), BRISTLE, label="bristles")
    m.bx((-0.55, 9.3, -9.1), (0.55, 9.6, -8.6), BRISTLE, label="bristles_tip")
    m.bx((-1.95, 9.35, -6.35), (-1.8, 10.6, -5.1), eye("west"), label="eye_l")
    m.bx((1.8, 9.35, -6.35), (1.95, 10.6, -5.1), eye("east"), label="eye_r")


def wing_mats(s):
    """Upper side: coverts in scalloped rows, flight feathers along the chord (arm) or the span (hand).
    Underside: feathers drawn along the span (outwards), so the folded wing (underside out) shows long
    feathers running back along the body."""
    out = (s, 0, 0)
    lead = {"up": plumage((0, 0, 1), cell=(2, 4), curv=1.0, amount=1.0, edge_k=0.45),
            "down": plumage(out, cell=(4, 3), amount=0.6, matte=True),
            "all": plumage(out, fallback=(0, 0, 1), cell=(3, 3), amount=0.85, edge_k=0.45)}
    cov = {"up": plumage((0, 0, 1), cell=(4, 6), curv=1.8, amount=1.0),
           "down": plumage(out, cell=(4, 4), amount=0.5, matte=True),
           "all": plumage((0, 0, 1), cell=(3, 3), amount=0.8)}
    sec = {"up": quills((0, 0, 1), width=1.0, amount=0.95),
           "down": quills(out, width=0.9, amount=0.6, matte=True, tips=False),
           "all": quills(out, fallback=(0, 0, 1), width=0.9, amount=0.75, tips=False)}
    prim = {"up": quills(out, width=0.85, amount=0.95),
            "down": quills(out, width=0.85, amount=0.6, matte=True),
            "all": quills(out, width=0.85, amount=0.75)}
    return lead, cov, sec, prim


# primaries ("fingers"), left-hand values: (root u, root z, length, sweep back in degrees)
FINGERS = ((11.4, -2.85, 2.5, 0.0), (11.2, -2.0, 3.8, 0.0), (11.0, -1.1, 4.0, 0.0),
           (10.8, -0.3, 3.3, 22.5), (10.4, 0.4, 2.8, 22.5), (9.9, 0.95, 2.2, 22.5))


def build_wing(m, s):
    n = "l" if s < 0 else "r"
    lead, cov, sec, prim = wing_mats(s)
    # ---- arm (inner wing): shoulder -> wrist; leading edge 0.9 ahead of the pivot, trailing edge ~4.3 behind
    m.p(f"wing_{n}")
    m.sbx(s, (1.6, 8.4), (7.5, 8.3), (-3.3, -2.2), lead, label=f"arm_lead_{n}")
    m.sbx(s, (1.85, 8.1), (7.99, 8.24), (-2.2, 0.3), cov, label=f"arm_coverts_{n}")
    m.sbx(s, (1.8, 8.2), (7.54, 8.02), (-2.25, 1.3), sec, label=f"arm_plate_{n}")
    tips = (0.65, 0.55, 0.45, 0.5, 0.4, 0.45)        # tertial first, then the gently serrated secondary tips
    for i, L in enumerate(tips):
        u0 = 1.95 + i * 1.03
        m.sbx(s, (u0, u0 + 0.98), (7.6, 7.95), (1.2, 1.3 + L), sec, label=f"secondary{i}_{n}")
    # ---- hand (outer wing): wrist -> tip, tapering, six splayed primaries
    m.p(f"hand_{n}")
    m.sbx(s, (7.65, 11.4), (7.52, 8.22), (-3.15, -2.25), lead, label=f"hand_lead_{n}")
    m.sbx(s, (11.4, 12.0), (7.58, 8.12), (-3.0, -2.4), lead, label=f"hand_lead2_{n}")
    m.sbx(s, (7.8, 10.9), (7.98, 8.18), (-2.15, -0.4), cov, label=f"hand_coverts_{n}")
    m.sbx(s, (7.7, 10.0), (7.58, 7.98), (-2.3, 1.2), prim, label=f"hand_plate_{n}")
    m.sbx(s, (10.0, 11.3), (7.6, 7.96), (-2.5, 0.5), prim, label=f"hand_plate2_{n}")
    for i, (u0, L) in enumerate(((7.8, 0.45), (8.75, 0.3))):
        m.sbx(s, (u0, u0 + 0.9), (7.62, 7.94), (1.1, 1.2 + L), sec, label=f"inner_primary{i}_{n}")
    # fingers: a wide base and a narrower emarginated tip; the trailing three swept back 22.5 degrees
    for i, (ur, zr, L, sweep) in enumerate(FINGERS):
        y0, y1 = 7.64 + 0.01 * i, 7.92 - 0.01 * i
        rot = ("y", -s * sweep, (s * ur, (y0 + y1) / 2, zr)) if sweep else None
        m.sbx(s, (ur - 0.3, ur + L * 0.62), (y0, y1), (zr - 0.35, zr + 0.35), prim, rot, label=f"finger{i}_{n}")
        m.sbx(s, (ur + L * 0.55, ur + L), (y0 + 0.02, y1 - 0.02), (zr - 0.24, zr + 0.24), prim, rot, label=f"finger{i}_tip_{n}")


def build_tail(m):
    m.p("tail")
    tq = {"up": quills((0, 0, 1), width=0.8, amount=1.0, centered=True),
          "down": quills((0, 0, 1), width=0.8, amount=0.5, centered=True, matte=True),
          "all": quills((0, 0, 1), width=0.8, amount=0.7, centered=True)}
    m.bx((-1.3, 5.95, 3.4), (1.3, 6.3, 6.2), plumage((0, 0, 1), cell=(4, 5), curv=1.8, amount=1.0), label="tail_coverts")
    m.bx((-1.4, 5.5, 3.3), (1.4, 6.0, 5.8), tq, label="tail_root")
    m.bx((-1.9, 5.35, 5.8), (1.9, 5.85, 7.8), tq, label="tail_mid")
    m.bx((-2.4, 5.15, 7.8), (2.4, 5.6, 8.7), tq, label="tail_end")
    m.bx((-1.7, 5.12, 8.7), (1.7, 5.55, 9.3), tq, label="tail_tip")
    m.bx((-0.9, 5.1, 9.3), (0.9, 5.5, 9.6), tq, label="tail_tip2")


def build_leg(m, s):
    n = "l" if s < 0 else "r"
    m.p(f"leg_{n}")
    m.sbx(s, (0.5, 1.7), (2.9, 4.4), (0.1, 1.5), THIGH, label=f"thigh_{n}")
    m.sbx(s, (0.85, 1.35), (0.3, 3.0), (0.55, 1.05), LEG, label=f"tarsus_{n}")
    fwd = scaly(claw=(2, -1), scute_axis=2)
    back = scaly(claw=(2, 1), scute_axis=2)
    m.sbx(s, (0.87, 1.33), (0.0, 0.38), (-1.4, 0.95), fwd, label=f"toe_mid_{n}")
    ankle = (s * 1.1, 0.2, 0.8)
    m.sbx(s, (0.89, 1.31), (0.02, 0.36), (-0.75, 0.85), fwd, ("y", s * 22.5, ankle), label=f"toe_in_{n}")
    m.sbx(s, (0.89, 1.31), (0.01, 0.35), (-0.85, 0.85), fwd, ("y", -s * 22.5, ankle), label=f"toe_out_{n}")
    m.sbx(s, (0.89, 1.31), (0.0, 0.34), (0.95, 2.1), back, label=f"toe_back_{n}")


def build():
    old = lib.DENSITY
    lib.DENSITY = D
    try:
        m = Crow(NAME, 1931)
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
# Geometry helpers / checks
# --------------------------------------------------------------------------------------------

PLANE = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}


def rot_pt(axis, ang, o, p):
    i, j = PLANE[axis]
    a = math.radians(ang)
    c, s_ = math.cos(a), math.sin(a)
    q = list(p)
    u, v = p[i] - o[i], p[j] - o[j]
    q[i], q[j] = c * u - s_ * v + o[i], s_ * u + c * v + o[j]
    return q


def corners(e):
    f, t = e["from"], e["to"]
    pts = [(x, y, z) for x in (f[0], t[0]) for y in (f[1], t[1]) for z in (f[2], t[2])]
    r = e.get("rotation")
    if r:
        pts = [rot_pt(r["axis"], r["angle"], r["origin"], p) for p in pts]
    return pts


def bounds(els):
    pts = [p for e in els for p in corners(e)]
    return [min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]


def check_elements(name, els):
    for e in els:
        for v in e["from"] + e["to"]:
            assert -16 <= v <= 32, (name, e.get("name"), v)
        for k in range(3):
            assert e["to"][k] - e["from"][k] > 0.01, (name, e.get("name"), "flat box")
        r = e.get("rotation")
        if r:
            assert set(r) == {"angle", "axis", "origin"}, (name, r)
            assert r["axis"] in ("x", "y", "z"), (name, r)
            assert float(r["angle"]) in ALLOWED, (name, e.get("name"), r["angle"])
            for v in r["origin"]:
                assert -16 <= v <= 32, (name, "origin", v)
        assert e["faces"], (name, e.get("name"), "no faces left")


def check_shape(els, m):
    """Ground contact, overall proportions."""
    lo, hi = bounds(els)
    assert abs(lo[1]) <= 0.02, ("lowest point not on the ground", lo[1])
    feet = [e for e, p in zip(els, m.parts) if p.startswith("leg") and "toe" in e["name"]]
    assert feet and all(-0.02 <= e["from"][1] and e["to"][1] <= 0.42 for e in feet), "feet must sit at y 0..0.4"
    head = [e for e, p in zip(els, m.parts) if p == "head"]
    tail = [e for e, p in zip(els, m.parts) if p == "tail"]
    beak_tip = min(c[2] for e in head for c in corners(e)) - 8
    tail_tip = max(c[2] for e in tail for c in corners(e)) - 8
    head_top = max(c[1] for e in head for c in corners(e))
    length = tail_tip - beak_tip
    assert 19.0 <= length <= 20.5, ("beak tip -> tail tip", length)
    assert 10.5 <= head_top <= 11.5, ("head top", head_top)
    span = hi[0] - lo[0]
    return {"beak_tip_z": round(beak_tip, 2), "tail_tip_z": round(tail_tip, 2), "length": round(length, 2),
            "head_top": round(head_top, 2), "span": round(span, 2),
            "bounds_rig": [[round(lo[0] - 8, 2), round(lo[1], 2), round(lo[2] - 8, 2)], [round(hi[0] - 8, 2), round(hi[1], 2), round(hi[2] - 8, 2)]]}


def check_coplanar(name, els, labels):
    """Same-direction faces in the same plane that overlap z-fight (same rotation only; zfix already fixed the
    unrotated ones)."""
    axes = {"north": (2, -1), "south": (2, 1), "west": (0, -1), "east": (0, 1), "down": (1, -1), "up": (1, 1)}
    bad = []
    key = [json.dumps(e.get("rotation"), sort_keys=True) for e in els]
    for i in range(len(els)):
        for j in range(i + 1, len(els)):
            if key[i] != key[j]:
                continue
            A, B = els[i], els[j]
            for d, (ax, sg) in axes.items():
                if d not in A["faces"] or d not in B["faces"]:
                    continue
                pa = A["to"][ax] if sg > 0 else A["from"][ax]
                pb = B["to"][ax] if sg > 0 else B["from"][ax]
                if abs(pa - pb) > 0.002:
                    continue
                ov = 1.0
                for k in range(3):
                    if k == ax:
                        continue
                    ov *= max(0.0, min(A["to"][k], B["to"][k]) - max(A["from"][k], B["from"][k]))
                if ov > 0.01:
                    bad.append((A.get("name"), B.get("name"), d, round(ov, 3)))
    assert not bad, (name, "coplanar overlapping faces", bad)


def check_texture(name, atlas, els):
    px = atlas.load()
    alphas = {px[x, y][3] for y in range(atlas.height) for x in range(atlas.width)}
    assert alphas <= {0, 255}, (name, "alpha not snapped", alphas)
    W = atlas.width
    for e in els:
        for fc, f in e["faces"].items():
            u0, v0, u1, v1 = f["uv"]
            assert 0 <= u0 < u1 <= 16 and 0 <= v0 < v1 <= 16, (name, e.get("name"), fc, f["uv"])
            x0, y0, x1, y1 = (int(round(v / 16 * W)) for v in (u0, v0, u1, v1))
            opaque = sum(1 for y in range(y0, y1) for x in range(x0, x1) if px[x, y][3] == 255)
            assert opaque == (x1 - x0) * (y1 - y0), (name, e.get("name"), fc, "transparent texels on a face")


def pivot_model(p):
    x, y, z = PIVOTS[p]
    return (x + 8, y, z + 8)


def check_reassembly(els, idx, sub, part):
    """The shifted part placed back at its pivot is exactly the original geometry."""
    P = pivot_model(part)
    for i, e in zip(idx, sub):
        o = els[i]
        for key in ("from", "to"):
            back = [e[key][0] - 8 + P[0], e[key][1] - 8 + P[1], e[key][2] - 8 + P[2]]
            assert max(abs(back[k] - o[key][k]) for k in range(3)) < 2e-3, (part, o["name"], key)
        if "rotation" in o:
            ob = [e["rotation"]["origin"][k] - 8 + P[k] for k in range(3)]
            assert max(abs(ob[k] - o["rotation"]["origin"][k]) for k in range(3)) < 2e-3, (part, o["name"], "origin")
            assert e["rotation"]["angle"] == o["rotation"]["angle"] and e["rotation"]["axis"] == o["rotation"]["axis"]


def dist_to_box(p, e):
    """Distance from point p (model coords) to element e (its rotation undone)."""
    q = list(p)
    r = e.get("rotation")
    if r:
        q = rot_pt(r["axis"], -r["angle"], r["origin"], q)
    d2 = 0.0
    for k in range(3):
        v = max(e["from"][k] - q[k], 0.0, q[k] - e["to"][k])
        d2 += v * v
    return math.sqrt(d2)


def check_joints(els, labels):
    """Every joint pivot lies inside (or within 0.15 of) geometry of both the child and its parent, so a
    rotation about the pivot never opens a hole at the joint."""
    out = {}
    for part in PARTS:
        if part == "body":
            continue
        parent = PARENT.get(part, "body")
        P = pivot_model(part)
        dc = min(dist_to_box(P, e) for e, l in zip(els, labels) if l == part)
        dp = min(dist_to_box(P, e) for e, l in zip(els, labels) if l == parent)
        assert dc <= 0.15 and dp <= 0.15, ("joint not covered", part, round(dc, 3), parent, round(dp, 3))
        out[part] = (round(dc, 3), round(dp, 3))
    return out


def check_display(B, base, m, disp):
    assert disp == B["display_for"](m)
    if not base:
        return "not compared (no --base)"
    live = base.model("crow")
    els = live["elements"]

    class Ex:
        @staticmethod
        def extents():
            return tuple((min(e["from"][k] for e in els), max(e["to"][k] for e in els)) for k in range(3))

    assert B["display_for"](Ex) == live["display"], "live crow display is not display_for"
    assert set(live["display"]) == set(disp), ("display keys differ", sorted(live["display"]), sorted(disp))
    return "same convention as the live crow"


# --------------------------------------------------------------------------------------------
# Emit
# --------------------------------------------------------------------------------------------

def snap_alpha(img):
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a not in (0, 255):
                px[x, y] = (r, g, b, 255) if a >= 128 else (0, 0, 0, 0)
    return img


def emit(B, out, m, base):
    assets = os.path.join(out, "assets", NS)
    atlas, els = m.finalize()
    snap_alpha(atlas)
    labels = list(m.parts)
    faces_before = sum(len(e["faces"]) for e in els)
    B["cull_faces"](els, labels)            # only faces hidden inside the same (rigid) part
    faces_after = sum(len(e["faces"]) for e in els)
    check_elements(NAME, els)
    shape = check_shape(els, m)
    check_coplanar(NAME, els, labels)
    check_texture(NAME, atlas, els)
    joints = check_joints(els, labels)
    disp = B["display_for"](m)
    disp_note = check_display(B, base, m, disp)
    if base:
        for p in ("",) + tuple(f"__{q}" for q in PARTS):
            for rel in (f"models/item/{NAME}{p}.json", f"items/{NAME}{p}.json"):
                if base.has(rel):
                    print(f"  note: live pack already has {rel}")
        if base.has(f"textures/item/{NAME}.png"):
            print(f"  note: live pack already has textures/item/{NAME}.png")

    tex = {"0": f"{NS}:item/{NAME}", "particle": f"{NS}:item/{NAME}"}
    os.makedirs(os.path.join(assets, "textures", "item"), exist_ok=True)
    atlas.save(os.path.join(assets, "textures", "item", f"{NAME}.png"))
    written = [f"textures/item/{NAME}.png"]
    B["write_json"](os.path.join(assets, "models", "item", f"{NAME}.json"), {"textures": tex, "elements": els, "display": disp})
    B["write_json"](os.path.join(assets, "items", f"{NAME}.json"), B["item_def"](NAME))
    written += [f"models/item/{NAME}.json", f"items/{NAME}.json"]
    counts = {}
    for part in PARTS:
        idx = [i for i, l in enumerate(labels) if l == part]
        assert idx, ("empty part", part)
        if part == "body":
            sub = [copy.deepcopy(els[i]) for i in idx]
        else:
            sub = B["shift_part"](els, idx, PIVOTS[part])
            check_reassembly(els, idx, sub, part)
        check_elements(f"{NAME}__{part}", sub)
        pid = f"{NAME}__{part}"
        B["write_json"](os.path.join(assets, "models", "item", f"{pid}.json"), {"textures": dict(tex), "elements": sub})
        B["write_json"](os.path.join(assets, "items", f"{pid}.json"), B["item_def"](pid))
        written += [f"models/item/{pid}.json", f"items/{pid}.json"]
        counts[part] = len(sub)
    rig = rig_entry()
    with open(os.path.join(out, f"{NAME}.rig.json"), "w") as f:
        json.dump(rig, f, indent=2)
    written.append(f"{NAME}.rig.json")

    assert sum(counts.values()) == len(els)
    rots = sorted({(e["rotation"]["axis"], e["rotation"]["angle"]) for e in els if "rotation" in e})
    print(f"{NAME}: elements={len(els)} faces={faces_after} (culled {faces_before - faces_after}) atlas={atlas.width}x{atlas.height} "
          f"zfix={getattr(m, 'zfixed', 0)}")
    print("  per part: " + ", ".join(f"{p}={c}" for p, c in counts.items()))
    print(f"  bounds (rig coords) {shape['bounds_rig'][0]} .. {shape['bounds_rig'][1]}; beak tip z={shape['beak_tip_z']} "
          f"tail tip z={shape['tail_tip_z']} length={shape['length']} head top y={shape['head_top']} span={shape['span']}")
    print(f"  rotations {rots}; display: {disp_note}")
    print("  joints (dist pivot->child, pivot->parent): " + ", ".join(f"{p}={d}" for p, d in joints.items()))
    return written, atlas, els


def verify_written(out):
    """Item definition -> model -> texture chain resolves inside the overlay, for every model; rig entry
    points at existing models."""
    assets = os.path.join(out, "assets", NS)
    names = [NAME] + [f"{NAME}__{p}" for p in PARTS]
    for n in names:
        item = json.load(open(os.path.join(assets, "items", f"{n}.json")))
        mid = item["model"]["model"]
        assert item["model"]["type"] == "minecraft:model" and mid == f"{NS}:item/{n}", (n, item)
        model = json.load(open(os.path.join(assets, "models", "item", mid.split("/", 1)[1] + ".json")))
        assert model["textures"] == {"0": f"{NS}:item/{NAME}", "particle": f"{NS}:item/{NAME}"}, (n, model["textures"])
        for key in ("0", "particle"):
            tid = model["textures"][key]
            assert os.path.exists(os.path.join(assets, "textures", tid.split(":", 1)[1] + ".png")), (n, tid)
        assert all(f["texture"] == "#0" for e in model["elements"] for f in e["faces"].values()), n
        assert ("display" in model) == (n == NAME), (n, "display block only on the whole model")
    rig = json.load(open(os.path.join(out, f"{NAME}.rig.json")))
    for p, info in rig[NAME]["parts"].items():
        assert os.path.exists(os.path.join(assets, "models", "item", info["model"] + ".json")), p
        assert info["centered"] == (p != "body") and info["side"] == side_of(p) and info["role"] == role_of(p), p
    return names


# --------------------------------------------------------------------------------------------
# Poses (model space, right-handed, about each part's pivot). Left side given; right side mirrored.
# --------------------------------------------------------------------------------------------

# Folded (perched), left side; the right side is the mirror image (rotY and rotZ angles negated).
#   arm:  q = rotZ(-90) . rotY(+90)  (rotY applied first): the spread plate swings back along the body side,
#         leading edge on top, feathers hanging down, underside (painted with feathers running back) outwards.
#   hand: follows the arm (hand world = arm o hand local) with local rotY(-6): in the folded frame this lifts the
#         wingtip 6 degrees so the three swept-back primaries hang less and the tip closes into a point, without
#         the leading primaries rising above the back line. Right hand: rotY(+6).
FOLD = {
    "wing_l": [("y", 90.0), ("z", -90.0)],      # applied in order (first rotY, then rotZ)
    "hand_l": [("y", -6.0)],
}
TUCK = [("x", -115.0)]                          # legs in flight: swung back and up under the tail

POSES = {
    "rest": {},
    "perched": {"wing_l": FOLD["wing_l"], "hand_l": FOLD["hand_l"]},
    "flight_up": {"wing_l": [("z", -50.0)], "hand_l": [("z", -25.0)], "leg_l": TUCK, "leg_r": TUCK},
    "flight_down": {"wing_l": [("z", 50.0)], "hand_l": [("z", 25.0)], "leg_l": TUCK, "leg_r": TUCK},
    "peck": {"wing_l": FOLD["wing_l"], "hand_l": FOLD["hand_l"], "head": [("x", -60.0)]},
}


# --------------------------------------------------------------------------------------------
# Previews: a small z-buffered orthographic software renderer over the WRITTEN part models, posed the way the
# plugin does it (part placed at its pivot, rotated about model (8, 8, 8); hand = arm o hand local).
# --------------------------------------------------------------------------------------------

# corners TL, TR, BR, BL of each face (same as render.CORN / Minecraft's default UVs) and the outward normal
CORN = {
    "north": (lambda b: [(b[3], b[4], b[2]), (b[0], b[4], b[2]), (b[0], b[1], b[2]), (b[3], b[1], b[2])], (0, 0, -1)),
    "south": (lambda b: [(b[0], b[4], b[5]), (b[3], b[4], b[5]), (b[3], b[1], b[5]), (b[0], b[1], b[5])], (0, 0, 1)),
    "east": (lambda b: [(b[3], b[4], b[5]), (b[3], b[4], b[2]), (b[3], b[1], b[2]), (b[3], b[1], b[5])], (1, 0, 0)),
    "west": (lambda b: [(b[0], b[4], b[2]), (b[0], b[4], b[5]), (b[0], b[1], b[5]), (b[0], b[1], b[2])], (-1, 0, 0)),
    "up": (lambda b: [(b[0], b[4], b[2]), (b[3], b[4], b[2]), (b[3], b[4], b[5]), (b[0], b[4], b[5])], (0, 1, 0)),
    "down": (lambda b: [(b[0], b[1], b[5]), (b[3], b[1], b[5]), (b[3], b[1], b[2]), (b[0], b[1], b[2])], (0, -1, 0)),
}


def rmat(axis, deg):
    import numpy as np
    a = math.radians(deg)
    c, s_ = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
    if axis == "y":
        return np.array([[c, 0, s_], [0, 1, 0], [-s_, 0, c]])
    return np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])


def seq_mat(seq):
    """[(axis, degrees), ...] applied in that order (the first one is applied first)."""
    import numpy as np
    R = np.eye(3)
    for axis, deg in seq:
        R = rmat(axis, deg) @ R
    return R


def pose_mats(pose):
    """part -> local rotation matrix; a right part not given is the mirror of its left part."""
    import numpy as np
    M = np.diag([-1.0, 1.0, 1.0])
    out = {}
    for p in PARTS:
        if p in pose:
            out[p] = seq_mat(pose[p])
        elif p.endswith("_r") and p[:-2] + "_l" in pose:
            out[p] = M @ seq_mat(pose[p[:-2] + "_l"]) @ M
        else:
            out[p] = np.eye(3)
    return out


def _compose(a, b):
    """affine a o b; an affine is (R, t): x -> R x + t."""
    return a[0] @ b[0], a[0] @ b[1] + a[1]


def _about(P, R):
    import numpy as np
    P = np.array(P, float)
    return R, P - R @ P


def part_world(part, mats, tilt=None):
    """Affine taking the part model's own coordinates to posed whole-model coordinates."""
    import numpy as np
    P = np.array(pivot_model(part), float)
    place = (np.eye(3), np.zeros(3)) if part == "body" else (np.eye(3), P - 8.0)
    xf = _compose(_about(P, mats[part]), place)
    q = part
    while q in PARENT:
        q = PARENT[q]
        xf = _compose(_about(pivot_model(q), mats[q]), xf)
    if tilt:
        axis, deg, centre = tilt
        xf = _compose(_about(centre, rmat(axis, deg)), xf)
    return xf


def load_parts(out):
    import numpy as np
    assets = os.path.join(out, "assets", NS)
    atlas = np.asarray(Image.open(os.path.join(assets, "textures", "item", f"{NAME}.png")).convert("RGBA"), dtype=np.float32)
    parts = {}
    for p in PARTS:
        parts[p] = json.load(open(os.path.join(assets, "models", "item", f"{NAME}__{p}.json")))["elements"]
    whole = json.load(open(os.path.join(assets, "models", "item", f"{NAME}.json")))["elements"]
    return atlas, parts, whole


def render_view(groups, atlas, yaw, pitch, scale, size, centre, ground=True, ss=2, label=None):
    """groups: [(elements, (R, t))]. Orthographic, z-buffered, Minecraft-like two-light shading."""
    import numpy as np
    W, H = size[0] * ss, size[1] * ss
    S = scale * ss
    y_, p_ = math.radians(yaw), math.radians(pitch)
    cam = np.array([math.sin(y_) * math.cos(p_), math.sin(p_), -math.cos(y_) * math.cos(p_)])   # towards the camera
    fwd = -cam
    right = np.cross(fwd, [0.0, 1.0, 0.0])
    right /= np.linalg.norm(right)
    upv = np.cross(right, fwd)
    centre = np.array(centre, float)
    L1 = np.array([-0.45, 0.85, -0.5])
    L1 /= np.linalg.norm(L1)
    L2 = np.array([0.6, 0.25, 0.75])
    L2 /= np.linalg.norm(L2)
    zb = np.full((H, W), -1e9)
    cb = np.zeros((H, W, 3))
    AW = atlas.shape[1]

    def proj(p):
        v = p - centre
        return np.array([W / 2 + S * float(v @ right), H / 2 - S * float(v @ upv), float(v @ cam)])

    def tri(p0, p1, p2, t0, t1, t2, shade, rect, solid=None):
        xs, ys = (p0[0], p1[0], p2[0]), (p0[1], p1[1], p2[1])
        x0, x1 = max(int(math.floor(min(xs))), 0), min(int(math.ceil(max(xs))), W - 1)
        y0, y1 = max(int(math.floor(min(ys))), 0), min(int(math.ceil(max(ys))), H - 1)
        if x1 < x0 or y1 < y0:
            return
        area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
        if abs(area) < 1e-9:
            return
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)

        def edge(a, b):
            return (b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])

        w0, w1, w2 = edge(p1, p2) / area, edge(p2, p0) / area, edge(p0, p1) / area
        mask = (w0 >= -1e-3) & (w1 >= -1e-3) & (w2 >= -1e-3)
        z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        upd = mask & (z > sub)
        if not upd.any():
            return
        if solid is not None:
            col = solid(w0 * t0[0] + w1 * t1[0] + w2 * t2[0], w0 * t0[1] + w1 * t1[1] + w2 * t2[1])
        else:
            u = w0 * t0[0] + w1 * t1[0] + w2 * t2[0]
            v = w0 * t0[1] + w1 * t1[1] + w2 * t2[1]
            tx = np.clip(np.floor(u).astype(int), rect[0], rect[2] - 1)
            ty = np.clip(np.floor(v).astype(int), rect[1], rect[3] - 1)
            col = atlas[ty, tx, :3]
        sub[upd] = z[upd]
        cb[y0:y1 + 1, x0:x1 + 1][upd] = (col * shade)[upd]

    if ground:
        g = 90.0
        gc = [np.array([centre[0] + dx, 0.0, centre[2] + dz]) for dx, dz in ((-g, -g), (g, -g), (g, g), (-g, g))]
        sp = [proj(p) for p in gc]
        uvs = [(p[0], p[2]) for p in gc]

        def checker(u, v):
            k = ((np.floor(u / 16.0) + np.floor(v / 16.0)) % 2)[..., None]
            fine = (((np.floor(u / 2.0) + np.floor(v / 2.0)) % 2) * 0.03)[..., None]
            return np.array([118.0, 152.0, 92.0]) * (1 - k) + np.array([104.0, 138.0, 80.0]) * k + fine * 255 * 0.2

        tri(sp[0], sp[1], sp[2], uvs[0], uvs[1], uvs[2], 1.0, None, checker)
        tri(sp[0], sp[2], sp[3], uvs[0], uvs[2], uvs[3], 1.0, None, checker)

    for els, (R, t) in groups:
        for e in els:
            b = (e["from"][0], e["from"][1], e["from"][2], e["to"][0], e["to"][1], e["to"][2])
            Re, org = None, None
            if "rotation" in e:
                Re = rmat(e["rotation"]["axis"], e["rotation"]["angle"])
                org = np.array(e["rotation"]["origin"], float)
            for fname, f_ in e["faces"].items():
                fn, n = CORN[fname]
                pts = np.array(fn(b), float)
                n = np.array(n, float)
                if Re is not None:
                    pts = (pts - org) @ Re.T + org
                    n = Re @ n
                pts = pts @ R.T + t
                n = R @ n
                if n @ cam <= 1e-4:
                    continue
                shade = min(1.12, 0.42 + 0.6 * max(0.0, float(n @ L1)) + 0.22 * max(0.0, float(n @ L2)))
                u0, v0, u1, v1 = (val / 16 * AW for val in f_["uv"])
                rect = (int(round(u0)), int(round(v0)), int(round(u1)), int(round(v1)))
                tuv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                sp = [proj(p) for p in pts]
                tri(sp[0], sp[1], sp[2], tuv[0], tuv[1], tuv[2], shade, rect)
                tri(sp[0], sp[2], sp[3], tuv[0], tuv[2], tuv[3], shade, rect)

    yy = np.linspace(0, 1, H)[:, None, None]
    bg = np.array([200.0, 220.0, 236.0]) * (1 - yy) + np.array([232.0, 238.0, 242.0]) * yy
    empty = (zb < -1e8)[..., None]
    img = np.where(empty, bg, cb)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).reduce(ss)
    if label:
        d = ImageDraw.Draw(im)
        d.text((8, 6), label, fill=(30, 30, 30))
    return im


def posed_groups(parts, pose, tilt=None):
    mats = pose_mats(pose)
    return [(parts[p], part_world(p, mats, tilt)) for p in PARTS]


VIEWS = {
    "front 3/4": (-38.0, 20.0),
    "side": (-90.0, 6.0),
    "top": (180.0, 89.0),
    "front": (0.0, 8.0),
    "back 3/4": (-140.0, 24.0),
}

SHEETS = (
    ("rest", "rest / spread (whole model crow_rig.json)", ("front 3/4", "side", "top"), True, None),
    ("perched", "perched, wings folded", ("front 3/4", "side", "back 3/4", "front"), True, None),
    ("perched_tilt", "perched, wings folded, body tilted 20 deg nose-up about the hips, legs counter-rotated", ("front 3/4", "side", "back 3/4"), True,
     ("x", 20.0, (8.0, 3.8, 8.8))),
    ("flight_up", "flight upstroke: arm +50, hand +25, legs tucked", ("front 3/4", "side", "front"), False, None),
    ("flight_down", "flight downstroke: arm -50, hand -25, legs tucked", ("front 3/4", "side", "front"), False, None),
    ("peck", "peck: head rotX(-60), wings folded, body level (beak tip stops at y 2.4)", ("front 3/4", "side"), True, None),
    ("peck_ground", "peck reaching the ground: head rotX(-60) + whole bird pitched 18 deg nose-down about the hips, legs counter-rotated",
     ("front 3/4", "side"), True, ("x", -18.0, (8.0, 3.8, 8.8))),
)


def render_all(out, panel=(600, 470), scale=15.0):
    import numpy as np
    atlas, parts, whole = load_parts(out)
    pdir = os.path.join(out, "previews")
    os.makedirs(pdir, exist_ok=True)
    poses = dict(POSES)
    poses["perched_tilt"] = dict(POSES["perched"], leg_l=[("x", -20.0)], leg_r=[("x", -20.0)])
    poses["peck_ground"] = dict(POSES["peck"], leg_l=[("x", 18.0)], leg_r=[("x", 18.0)])
    files = []
    sheet_rows = []
    for key, title, views, ground, tilt in SHEETS:
        if key == "rest":
            groups = [(whole, (np.eye(3), np.zeros(3)))]
            # the rig at rest must be the whole model, exactly
            rig_rest = posed_groups(parts, {}, None)
            a = render_view(groups, atlas, -38, 20, scale, panel, (8, 6, 8), ground)
            b = render_view(rig_rest, atlas, -38, 20, scale, panel, (8, 6, 8), ground)
            diff = np.abs(np.asarray(a, dtype=int) - np.asarray(b, dtype=int)).max()
            print(f"  preview check: rig at rest vs whole model, max pixel difference {diff}")
            assert diff <= 2, "parts do not reassemble into the whole model"
        else:
            groups = posed_groups(parts, poses[key], tilt)
        centre = (8, 6.5, 8) if ground else (8, 8, 8)
        ims = []
        for v in views:
            yaw, pitch = VIEWS[v]
            ims.append(render_view(groups, atlas, yaw, pitch, scale, panel, centre, ground, label=f"{key} - {v}"))
        sheet = Image.new("RGB", (panel[0] * len(ims), panel[1] + 24), (245, 245, 245))
        for i, im in enumerate(ims):
            sheet.paste(im, (i * panel[0], 24))
        ImageDraw.Draw(sheet).text((8, 6), title, fill=(20, 20, 20))
        path = os.path.join(pdir, f"crow_{key}.png")
        sheet.save(path)
        files.append(path)
        sheet_rows.append(sheet)
    # flap cycle: 8 frames, arm 50 sin(phase), hand 25 sin(phase - 60 deg), front 3/4 view
    frames = []
    for i in range(8):
        ph = 2 * math.pi * i / 8
        arm = 50 * math.sin(ph)
        hand = 25 * math.sin(ph - math.radians(60))
        pose = {"wing_l": [("z", -arm)], "hand_l": [("z", -hand)], "leg_l": TUCK, "leg_r": TUCK}
        frames.append(render_view(posed_groups(parts, pose), atlas, -30, 14, 9.5, (380, 330), (8, 8, 8), False,
                                  label=f"arm {arm:+.0f}  hand {hand:+.0f}"))
    cyc = Image.new("RGB", (380 * 4, 330 * 2 + 24), (245, 245, 245))
    for i, im in enumerate(frames):
        cyc.paste(im, ((i % 4) * 380, 24 + (i // 4) * 330))
    ImageDraw.Draw(cyc).text((8, 6), "flap cycle: arm = 50 sin(phase), hand = 25 sin(phase - 60deg), 8 frames", fill=(20, 20, 20))
    path = os.path.join(pdir, "crow_flap_cycle.png")
    cyc.save(path)
    files.append(path)
    for f in files:
        print("  preview", f)
    return files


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
    out = os.path.abspath(args[0]) if args else os.path.join(HERE, "..", "pack_crow")
    base = Base(base_path) if base_path else None
    B = load_build_helpers(os.path.join(out, "assets", NS))
    m = build()
    written, atlas, els = emit(B, out, m, base)
    names = verify_written(out)
    print(f"verified {len(names)} item -> model -> texture chains; files {len(written)}")
    print("palette: " + ", ".join(f"{k} #{v[0]:02x}{v[1]:02x}{v[2]:02x}" for k, v in PALETTE.items()))
    if previews:
        render_all(out)


if __name__ == "__main__":
    main()
