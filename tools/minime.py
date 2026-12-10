"""Mini Me: a tiny chibi copy of the player as a pet.

The head is the game's own player head (minecraft:player_head special model), so it is the owner's real head with the
hat layer. The body, arms and legs are pack models made of one little face per skin pixel; every face has its own
tint index, and the plugin reads the owner's skin and sends each pixel's colour as custom_model_data colours. So the
outfit is copied from the skin pixel for pixel (the jacket/sleeve/pants layer wins where it is drawn), with no
shaders, on any Java client.

Chibi sizes (model pixels): head 8 (the real head), body 8x12x4 skin pixels drawn 6.4 x 6 x 3.2, arms and legs
4x12x4 drawn 3.2 x 6 x 3.2 and 3.2 x 4.8 x 3.2. Slim (3 px) arms are stretched to 4 by the plugin (middle column
twice), so one set of models fits every skin.

Pixel order (the plugin must match it): faces front, back, right, left, top, bottom; in each face rows top to bottom,
then columns left to right, as the face looks in the skin file.

  python minime.py <out dir> [--previews <dir>]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FACES = ["front", "back", "right", "left", "top", "bottom"]
MC_FACE = {"front": "north", "back": "south", "right": "east", "left": "west", "top": "up", "bottom": "down"}
NORMAL = {"front": (0, 0, -1), "back": (0, 0, 1), "right": (1, 0, 0), "left": (-1, 0, 0), "top": (0, 1, 0), "bottom": (0, -1, 0)}

# box size in skin pixels (w across, h up, d deep), skin origin of the base layer and of the outer layer,
# drawn size of one skin pixel (across, up, deep), and where it sits: x of its right edge (the figure's right is +x,
# its face looks to -z), y of its bottom.
SX = 0.55            # across and deep, every part: body + arms come to 8.8, about the head's width
SY = 0.5             # up, body and arms (6 tall)
SY_LEG = 0.42        # up, legs (5 tall)
LEG = round(12 * SY_LEG, 4)
NECK = round(LEG + 12 * SY, 4)
PARTS = {
    "torso": dict(size=(8, 12, 4), base=(16, 16), outer=(16, 32), px=(SX, SY, SX), x0=4 * SX, y0=LEG),
    "arm_right": dict(size=(4, 12, 4), base=(40, 16), outer=(40, 32), px=(SX, SY, SX), x0=8 * SX, y0=LEG),
    "arm_left": dict(size=(4, 12, 4), base=(32, 48), outer=(48, 48), px=(SX, SY, SX), x0=-4 * SX, y0=LEG),
    "leg_right": dict(size=(4, 12, 4), base=(0, 16), outer=(0, 32), px=(SX, SY_LEG, SX), x0=4 * SX, y0=0.0),
    "leg_left": dict(size=(4, 12, 4), base=(16, 48), outer=(0, 48), px=(SX, SY_LEG, SX), x0=0.0, y0=0.0),
}
ORDER = ["torso", "arm_right", "arm_left", "leg_right", "leg_left"]
# pack names (the plugin's pet rig asks for <model>_body, _head, _arm0 (right), _arm1, _leg0 (right), _leg1)
ITEM = {"torso": "body", "arm_right": "arm0", "arm_left": "arm1", "leg_right": "leg0", "leg_left": "leg1", "head": "head"}
HEAD = dict(size=(8, 8, 8), base=(0, 0), outer=(32, 0), px=(1.0, 1.0, 1.0), x0=4.0, y0=NECK)
# joints (model pixels, centred: x across, y up from the feet, z front to back)
JOINTS = {"torso": (0.0, round(LEG + 6 * SY, 4), 0.0), "head": (0.0, NECK, 0.0),
          "arm_right": (round(6 * SX, 4), round(NECK - 0.7, 4), 0.0), "arm_left": (round(-6 * SX, 4), round(NECK - 0.7, 4), 0.0),
          "leg_right": (round(2 * SX, 4), LEG, 0.0), "leg_left": (round(-2 * SX, 4), LEG, 0.0)}
HEIGHT = NECK + 8


def net(face, u, v, w, h, d):
    """The face's rectangle in the skin file: (u, v, width, height)."""
    return {"top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d), "right": (u, v + d, d, h),
            "front": (u + d, v + d, w, h), "left": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h)}[face]


def cells(part):
    """Every skin pixel of a part in tint order: (face, i, j, u, v, ou, ov) with i the column, j the row in the face."""
    w, h, d = part["size"]
    out = []
    for face in FACES:
        bu, bv, fw, fh = net(face, part["base"][0], part["base"][1], w, h, d)
        ou, ov, _, _ = net(face, part["outer"][0], part["outer"][1], w, h, d)
        for j in range(fh):
            for i in range(fw):
                out.append((face, i, j, bu + i, bv + j, ou + i, ov + j))
    return out


def quad(part, face, i, j, inflate=0.0):
    """The four corners (centred model pixels) of one skin pixel's face, counter-clockwise seen from outside."""
    w, h, d = part["size"]
    sx, sy, sz = part["px"]
    # a: across from the figure's right edge to its left; b: up; c: from the front to the back
    if face == "front":
        a0, a1, b0, b1, c0, c1 = i, i + 1, h - j - 1, h - j, 0, 0
    elif face == "back":
        a0, a1, b0, b1, c0, c1 = w - i - 1, w - i, h - j - 1, h - j, d, d
    elif face == "right":
        a0, a1, b0, b1, c0, c1 = 0, 0, h - j - 1, h - j, d - i - 1, d - i
    elif face == "left":
        a0, a1, b0, b1, c0, c1 = w, w, h - j - 1, h - j, i, i + 1
    elif face == "top":
        a0, a1, b0, b1, c0, c1 = i, i + 1, h, h, d - j - 1, d - j
    else:
        a0, a1, b0, b1, c0, c1 = i, i + 1, 0, 0, j, j + 1
    k = 1.0 + inflate

    def P(a, b, c):
        x = part["x0"] - a * sx
        y = part["y0"] + b * sy
        z = -d * sz / 2 + c * sz
        if inflate:
            cx, cy = part["x0"] - w * sx / 2, part["y0"] + h * sy / 2
            x, y, z = cx + (x - cx) * k, cy + (y - cy) * k, z * k
        return (x, y, z)

    lo = P(a1, b0, c0)
    hi = P(a0, b1, c1)
    x_lo, x_hi = min(lo[0], hi[0]), max(lo[0], hi[0])
    y_lo, y_hi = min(lo[1], hi[1]), max(lo[1], hi[1])
    z_lo, z_hi = min(lo[2], hi[2]), max(lo[2], hi[2])
    return (x_lo, y_lo, z_lo), (x_hi, y_hi, z_hi)


def corners(face, lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return {
        "front": [(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)],
        "back": [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)],
        "right": [(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)],
        "left": [(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)],
        "top": [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
        "bottom": [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)],
    }[face]


# ------------------------------------------------------------------ skins (two of our own, for previews and defaults)

def _skin(draw_fn):
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    px = im.load()

    def rect(x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                px[xx, yy] = c if len(c) == 4 else c + (255,)

    def box(part, fills, layer="base"):
        """fills: face -> colour or fn(i, j, w, h) -> colour/None."""
        w, h, d = part["size"]
        u, v = part[layer]
        for face in FACES:
            fu, fv, fw, fh = net(face, u, v, w, h, d)
            f = fills.get(face, fills.get("*"))
            if f is None:
                continue
            for j in range(fh):
                for i in range(fw):
                    c = f(i, j, fw, fh) if callable(f) else f
                    if c is not None:
                        px[fu + i, fv + j] = c if len(c) == 4 else c + (255,)

    draw_fn(px, rect, box)
    return im


def _shade(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in c[:3])


def farmer_skin():
    """Our farmer: straw hat, brown hair, red check shirt, blue dungarees, brown boots (classic arms)."""
    SKIN, SKIN_D = (240, 192, 150), (222, 168, 128)
    HAIR, HAIR_D = (110, 70, 40), (86, 52, 30)
    RED, RED_D, CREAM = (206, 64, 58), (160, 44, 44), (240, 226, 196)
    DENIM, DENIM_D = (62, 110, 184), (44, 82, 146)
    BOOT, BOOT_D = (112, 72, 44), (84, 52, 32)
    STRAW, STRAW_D, BAND = (236, 200, 96), (204, 162, 70), (200, 56, 52)

    def check(i, j, w, h):
        a = (i // 2 + j // 2) % 2
        return RED if a == 0 else (CREAM if (i + j) % 4 == 0 else RED_D)

    def draw(px, rect, box):
        H = HEAD

        def head_face(face):
            def f(i, j, w, h):
                if face == "front":
                    if j <= 1:
                        return HAIR if j == 0 or i not in (3, 4) else HAIR_D
                    if j == 2 and i in (0, 7):
                        return HAIR
                    if j == 4 and i in (1, 6):
                        return (255, 255, 255)
                    if j == 4 and i in (2, 5):
                        return (40, 60, 110)
                    if j == 5 and i in (1, 6):
                        return (236, 150, 140)
                    if j == 6 and i in (3, 4):
                        return (150, 80, 70)
                    return SKIN
                if face == "back":
                    return HAIR if j < 7 else HAIR_D
                if face in ("right", "left"):
                    return HAIR if j < 3 or (face == "right" and i < 3) or (face == "left" and i > 4) else (SKIN_D if j > 5 else SKIN)
                if face == "top":
                    return HAIR
                return SKIN_D
            return f
        box(H, {f: head_face(f) for f in FACES})

        def hat(face):
            def f(i, j, w, h):
                if face == "top":
                    return STRAW if (i + j) % 3 else STRAW_D
                if face == "bottom":
                    return None
                if j == 0:
                    return STRAW_D
                if j == 1:
                    return BAND
                return None
            return f
        box(H, {f: hat(f) for f in FACES}, "outer")

        T = PARTS["torso"]

        def torso(face):
            def f(i, j, w, h):
                if face == "front":
                    if j >= 7:
                        return DENIM if j < 11 else DENIM_D
                    if 2 <= i <= 5 and j >= 3:
                        return DENIM if not (j == 3 and i in (2, 5)) else (250, 214, 80)
                    if i in (2, 5) and j < 3:
                        return DENIM_D
                    return check(i, j, w, h)
                if face == "back":
                    if j >= 7:
                        return DENIM if j < 11 else DENIM_D
                    if (i == j or i == 7 - j) and j < 7 and 1 <= i <= 6:
                        return DENIM_D
                    return check(i, j, w, h)
                if face in ("right", "left"):
                    return DENIM if j >= 7 else check(i, j, w, h)
                if face == "top":
                    return check(i, j, w, h)
                return DENIM_D
            return f
        box(T, {f: torso(f) for f in FACES})
        for name in ("arm_right", "arm_left"):
            box(PARTS[name], {"*": lambda i, j, w, h: (SKIN if j < 11 else SKIN_D) if j >= 9 else (CREAM if j == 8 else check(i, j, w, h)),
                              "top": check, "bottom": SKIN_D})
        for name in ("leg_right", "leg_left"):
            box(PARTS[name], {"*": lambda i, j, w, h: (BOOT if j < 11 else BOOT_D) if j >= 9 else (DENIM if (i + j) % 5 else DENIM_D),
                              "top": DENIM, "bottom": BOOT_D})
    return _skin(draw)


def pip_skin():
    """Pip: pink bunches, mint hoodie with a strawberry, dark jeans, white trainers (slim arms, 3 px)."""
    SKIN, SKIN_D = (196, 140, 104), (176, 122, 90)
    HAIR, HAIR_D = (240, 120, 168), (208, 90, 140)
    MINT, MINT_D, MINT_L = (120, 210, 176), (86, 176, 146), (170, 232, 206)
    JEAN, JEAN_D = (54, 62, 96), (40, 46, 74)
    SHOE, SHOE_D = (244, 244, 244), (200, 200, 210)

    def draw(px, rect, box):
        def head_face(face):
            def f(i, j, w, h):
                if face == "front":
                    if j <= 1 or (j == 2 and i in (0, 1, 6, 7)):
                        return HAIR if (i + j) % 3 else HAIR_D
                    if j == 4 and i in (1, 6):
                        return (40, 30, 40)
                    if j == 3 and i in (1, 6):
                        return (60, 40, 50)
                    if j == 5 and i in (1, 6):
                        return (236, 130, 130)
                    if j == 6 and i in (3, 4):
                        return (130, 60, 60)
                    if i in (0, 7) and j < 6:
                        return HAIR
                    return SKIN
                if face == "top":
                    return HAIR if (i + j) % 4 else HAIR_D
                if face == "bottom":
                    return SKIN_D
                return HAIR if (j < 6 or face == "back") else HAIR_D
            return f
        box(HEAD, {f: head_face(f) for f in FACES})

        def bun(face):
            def f(i, j, w, h):
                if face in ("right", "left") and 1 <= j <= 3 and 2 <= i <= 5:
                    return HAIR_D if (i + j) % 2 else HAIR
                return None
            return f
        box(HEAD, {f: bun(f) for f in FACES}, "outer")

        def torso(face):
            def f(i, j, w, h):
                if j >= 10:
                    return JEAN if j < 11 else JEAN_D
                if face == "front":
                    if j == 9:
                        return MINT_D
                    if (i, j) in ((3, 4), (4, 4), (2, 5), (3, 5), (4, 5), (5, 5), (3, 6), (4, 6)):
                        return (232, 70, 80) if (i, j) != (3, 5) else (250, 240, 120)
                    if (i, j) in ((3, 3), (4, 3)):
                        return (90, 170, 80)
                    if i in (2, 5) and j < 3:
                        return (250, 250, 250)
                    return MINT if j > 0 else MINT_L
                if face == "back":
                    return MINT_D if j < 2 else MINT
                return MINT if j != 9 else MINT_D
            return f
        box(PARTS["torso"], {f: torso(f) for f in FACES})
        slim_r = dict(PARTS["arm_right"], size=(3, 12, 4))
        slim_l = dict(PARTS["arm_left"], size=(3, 12, 4))
        for part in (slim_r, slim_l):
            box(part, {"*": lambda i, j, w, h: SKIN if j >= 10 else (MINT_D if j == 9 else MINT), "top": MINT, "bottom": SKIN_D})
        for name in ("leg_right", "leg_left"):
            box(PARTS[name], {"*": lambda i, j, w, h: (SHOE if j < 11 else SHOE_D) if j >= 9 else (JEAN if (i + j) % 6 else JEAN_D),
                              "top": JEAN, "bottom": SHOE_D})
    return _skin(draw)


SLIM_COLS = {4: [0, 1, 1, 2]}


def colours(skin, slim=False):
    """The tint colours the plugin would send: part -> [rgb ints] (outer layer where it is drawn)."""
    px = skin.convert("RGBA").load()
    out = {}
    for name in ORDER:
        part = PARTS[name]
        cs = []
        for face, i, j, u, v, ou, ov in cells(part):
            if slim and name.startswith("arm"):
                # slim arms are 3 wide in the file: same net with w = 3, the middle column used twice
                bu, bv, _, _ = net(face, part["base"][0], part["base"][1], 3, 12, 4)
                pu, pv, _, _ = net(face, part["outer"][0], part["outer"][1], 3, 12, 4)
                ii = SLIM_COLS[4][i] if face in ("front", "back", "top", "bottom") else i
                u, v, ou, ov = bu + ii, bv + j, pu + ii, pv + j
            o = px[ou, ov]
            b = px[u, v]
            c = o if o[3] >= 128 else b
            cs.append((c[0] << 16) | (c[1] << 8) | c[2])
        out[name] = cs
    return out


# ------------------------------------------------------------------ geometry for the pack

def elements(name):
    part = PARTS[name]
    els = []
    for t, (face, i, j, *_rest) in enumerate(cells(part)):
        lo, hi = quad(part, face, i, j)
        els.append({"from": [round(lo[0] + 8, 4), round(lo[1], 4), round(lo[2] + 8, 4)],
                    "to": [round(hi[0] + 8, 4), round(hi[1], 4), round(hi[2] + 8, 4)],
                    "faces": {MC_FACE[face]: {"uv": [0, 0, 16, 16], "texture": "#w", "tintindex": t}}})
    return els


# ------------------------------------------------------------------ preview renderer (flat coloured quads)

def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Pose:
    def __init__(self, **kw):
        self.lift = 0.0          # model pixels
        self.spin = 0.0
        self.pitch = 0.0
        self.roll = 0.0
        self.head = (0.0, 0.0, 0.0)          # yaw (to its right), pitch (down), roll
        self.arm_right = (0.0, 0.0)          # forward (x), out/up (z)
        self.arm_left = (0.0, 0.0)
        self.leg_right = 0.0
        self.leg_left = 0.0
        for k, v in kw.items():
            setattr(self, k, v)


def part_rot(name, pose):
    if name == "head":
        y, p, r = pose.head
        return ry(-y) @ rx(-p) @ rz(r)
    if name == "arm_right":
        f, up = pose.arm_right
        return rz(up) @ rx(f)
    if name == "arm_left":
        f, up = pose.arm_left
        return rz(-up) @ rx(f)
    if name == "leg_right":
        return rx(pose.leg_right)
    if name == "leg_left":
        return rx(pose.leg_left)
    return np.eye(3)


def body_rot(pose):
    return ry(pose.spin) @ rx(pose.pitch) @ rz(pose.roll)


def posed(name, pts, pose):
    C = np.array(JOINTS["torso"])
    J = np.array(JOINTS[name]) if name != "torso" else C
    B = body_rot(pose)
    R = part_rot(name, pose)
    pts = np.asarray(pts, float)
    out = C + ((J - C) + (pts - J) @ R.T) @ B.T
    out[:, 1] += pose.lift
    return out


def figure_quads(skin, slim, pose):
    """(points, normal, rgb) for every pixel face: head with its hat layer, then the copied body."""
    px = skin.convert("RGBA").load()
    quads = []
    cols = colours(skin, slim)
    for name in ORDER:
        part = PARTS[name]
        for (face, i, j, *_), c in zip(cells(part), cols[name]):
            lo, hi = quad(part, face, i, j)
            quads.append((name, corners(face, lo, hi), NORMAL[face], ((c >> 16) & 255, (c >> 8) & 255, c & 255)))
    for layer, inflate in (("base", 0.0), ("outer", 0.25 / 4)):
        for face, i, j, u, v, ou, ov in cells(HEAD):
            c = px[u, v] if layer == "base" else px[ou, ov]
            if layer == "outer" and c[3] < 128:
                continue
            lo, hi = quad(HEAD, face, i, j, inflate)
            quads.append(("head", corners(face, lo, hi), NORMAL[face], c[:3]))
    out = []
    for name, pts, n, c in quads:
        P = posed(name, pts, pose)
        N = (body_rot(pose) @ part_rot(name, pose)) @ np.array(n, float)
        out.append((P, N, c))
    return out


def render(quads, yaw=-28.0, pitch=12.0, scale=9.0, size=(240, 280), ground=24, ss=3, shadow=True, center_y=None):
    W, H = size[0] * ss, size[1] * ss
    S = scale * ss
    y_, p_ = math.radians(yaw), math.radians(pitch)
    c = np.array([math.sin(y_) * math.cos(p_), math.sin(p_), -math.cos(y_) * math.cos(p_)])
    f = -c
    right = np.cross(f, [0, 1, 0])
    right /= np.linalg.norm(right)
    up = np.cross(right, f)
    light = np.array([-0.35, 0.85, -0.55])
    light /= np.linalg.norm(light)
    cy = H - ground * ss if center_y is None else center_y * ss
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow:
        sw = 7.5 * S
        d.ellipse((W / 2 - sw, cy - sw * 0.28, W / 2 + sw, cy + sw * 0.28), fill=(0, 0, 0, 70))
    items = []
    for P, N, col in quads:
        if N @ c <= 0.02:
            continue
        depth = float(np.mean(P @ c))
        items.append((depth, P, N, col))
    items.sort(key=lambda q: q[0])
    for depth, P, N, col in items:
        k = 0.62 + 0.42 * max(0.0, float(N @ light))
        if N[1] < -0.5:
            k = 0.5
        rgb = tuple(min(255, int(v * k)) for v in col)
        pts = [(W / 2 + S * float(p @ right), cy - S * float(p @ up)) for p in P]
        d.polygon(pts, fill=rgb + (255,))
    return im.resize(size, Image.LANCZOS)


# ------------------------------------------------------------------ the animations (the plugin plays the same ones)

def anim_pose(kind, t):
    """t in 0..1 over one loop."""
    TAU = math.pi * 2
    if kind == "idle":
        b = math.sin(TAU * t)
        return Pose(lift=0.12 * b, head=(10 * math.sin(TAU * t) * math.pi / 180, -0.08, 0.06 * math.sin(TAU * t)),
                    arm_right=(0.04 * b, 0.07), arm_left=(-0.04 * b, 0.07))
    if kind == "walk":
        s = math.sin(TAU * t)
        return Pose(lift=0.5 * abs(math.sin(TAU * t)), roll=0.05 * s, pitch=0.06,
                    leg_right=0.75 * s, leg_left=-0.75 * s, arm_right=(-0.65 * s, 0.1), arm_left=(0.65 * s, 0.1),
                    head=(0.0, -0.05, 0.0))
    if kind == "wave":
        # raise the right arm (first 20%), wave it three times, drop it; the head tilts, a little bounce
        ease = min(1.0, t / 0.2) if t < 0.8 else max(0.0, (1.0 - t) / 0.2)
        ease = 0.5 - 0.5 * math.cos(math.pi * ease)
        w = math.sin(TAU * 3 * max(0.0, t - 0.2) / 0.6) if 0.2 <= t <= 0.8 else 0.0
        return Pose(lift=0.35 * abs(w) * ease, roll=-0.07 * ease,
                    arm_right=(0.3 * ease, (2.15 + 0.42 * w) * ease), arm_left=(0.05, 0.08 + 0.12 * ease),
                    head=(-0.2 * ease, -0.12 * ease, -0.22 * ease))
    if kind == "hop":
        h = math.sin(math.pi * t)
        tuck = math.sin(math.pi * t) ** 2
        return Pose(lift=6.0 * h, arm_right=(0.0, 2.7 * tuck + 0.1), arm_left=(0.0, 2.7 * tuck + 0.1),
                    leg_right=-0.45 * tuck, leg_left=0.45 * tuck, head=(0.0, -0.25 * tuck, 0.0))
    if kind == "dance":
        beat = math.sin(TAU * 2 * t)
        side = 1 if math.sin(TAU * t) >= 0 else -1
        up = abs(math.sin(TAU * t))
        return Pose(lift=0.6 * abs(beat), roll=0.16 * math.sin(TAU * t),
                    arm_right=(0.0, 0.2 + (2.4 * up if side > 0 else 0.3)), arm_left=(0.0, 0.2 + (2.4 * up if side < 0 else 0.3)),
                    leg_right=0.25 * max(0, beat), leg_left=0.25 * max(0, -beat), head=(0.0, 0.0, -0.18 * math.sin(TAU * t)))
    if kind == "sit":
        k = math.sin(TAU * 2 * t)
        return Pose(lift=-(LEG - 2 * SX), pitch=-0.05, leg_right=math.pi / 2 - 0.25 * k, leg_left=math.pi / 2 + 0.25 * k,
                    arm_right=(0.55, 0.12), arm_left=(0.55, 0.12), head=(0.15 * math.sin(TAU * t), -0.1, 0.1 * math.sin(TAU * t)))
    if kind == "spin":
        e = 0.5 - 0.5 * math.cos(math.pi * t)
        return Pose(spin=TAU * e, lift=2.0 * math.sin(math.pi * t), arm_right=(0.0, 1.4), arm_left=(0.0, 1.4))
    raise ValueError(kind)


ANIMS = [("idle", 32, "Idle"), ("walk", 16, "Walk"), ("wave", 40, "Wave"), ("hop", 14, "Hop"), ("dance", 32, "Dance"), ("sit", 32, "Sit")]


def label(im, text, y=6):
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    tw = d.textlength(text, font=font)
    d.text(((im.size[0] - tw) / 2, y), text, fill=(255, 255, 255, 255), font=font, stroke_width=2, stroke_fill=(30, 34, 40, 255))


def preview_world(skins, out):
    """A GIF of both sample skins doing every animation, as they would in the world."""
    cell = (190, 230)
    frames_n = 40
    bg = (122, 168, 92, 255)
    frames = []
    for f in range(frames_n):
        im = Image.new("RGBA", (cell[0] * len(ANIMS), cell[1] * len(skins)), bg)
        for r, (skin, slim) in enumerate(skins):
            for c, (kind, n, name) in enumerate(ANIMS):
                t = (f % n) / n if kind != "wave" else (f % 40) / 40
                if kind == "hop":
                    t = (f % 20) / 14 if (f % 20) < 14 else 0.0
                pose = anim_pose(kind, t if kind != "hop" or (f % 20) < 14 else 0.0)
                yaw = -28.0 if kind != "walk" else -70.0
                q = figure_quads(skin, slim, pose)
                tile = render(q, yaw=yaw, pitch=10.0, scale=8.2, size=cell, ground=26)
                g = Image.new("RGBA", cell, (0, 0, 0, 0))
                gd = ImageDraw.Draw(g)
                gd.rectangle((0, cell[1] - 34, cell[0], cell[1]), fill=(104, 148, 78, 255))
                g.alpha_composite(tile)
                if r == 0:
                    label(g, name)
                im.alpha_composite(g, (c * cell[0], r * cell[1]))
        frames.append(im.convert("RGB"))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=50, loop=0, optimize=True)


def preview_still(skins, out):
    """Front, 3/4 and back of each sample, big, plus the skin files."""
    tiles = []
    for skin, slim in skins:
        row = Image.new("RGBA", (4 * 230, 300), (236, 228, 206, 255))
        for k, yaw in enumerate((0.0, -32.0, 180.0 - 30.0)):
            q = figure_quads(skin, slim, anim_pose("wave", 0.42) if k == 1 else Pose())
            t = render(q, yaw=yaw, pitch=8.0, scale=11.5, size=(230, 300), ground=34)
            row.alpha_composite(t, (k * 230, 0))
        sk = skin.resize((192, 192), Image.NEAREST)
        bgk = Image.new("RGBA", (192, 192), (200, 200, 200, 255))
        bgk.alpha_composite(sk)
        row.alpha_composite(bgk, (3 * 230 + 19, 54))
        tiles.append(row)
    im = Image.new("RGBA", (tiles[0].size[0], sum(t.size[1] for t in tiles)), (0, 0, 0, 255))
    y = 0
    for t in tiles:
        im.alpha_composite(t, (0, y))
        y += t.size[1]
    im.convert("RGB").save(out)


# ------------------------------------------------------------------ menu pictures (gui frames)
# The menu Mini Me is one item: a composite of the player head (base model = that frame's gui transform) and the five
# copied parts, each moved by its own gui transform, so arms and legs move between frames. Colours come from the
# item's custom_model_data colours: torso 0..351, right arm 352.., left arm 576.., right leg 800.., left leg 1024..
NS = "harvestmc"
GUI_VIEW = (14.0, 160.0, 0.0)
GUI_SIZES = {"stage": (2, 100, 60, -22, 0), "panel": (3, 54, 34, -22, 9), "cell": (5, 16, 15, -7, 0)}
GUI_ANIMS = {"idle": (0, 16), "pop": (2, 6), "wave": (5, 16)}
GUI_USE = {"stage": {"idle": range(0, 16, 2), "pop": range(6), "wave": range(16)},
           "panel": {"idle": range(0, 16, 2), "wave": range(16)},
           "cell": {"idle": [0]}}
POP = [0.2, 0.55, 0.95, 1.22, 1.08, 1.0]
OFFSET = {}
_o = 0
for _n in ORDER:
    OFFSET[_n] = _o
    _o += len(cells(PARTS[_n]))
TINTS = _o
HEAD_Q0 = None


def head_base():
    """Player head model space (16ths, x4..12 y0..8 z4..12, face +z) to the figure: turn round, lift onto the neck."""
    return ry(math.pi), np.array([0.0, NECK, 0.0])


def euler_xyz(R):
    b = math.asin(max(-1.0, min(1.0, R[0, 2])))
    a = math.atan2(-R[1, 2], R[2, 2])
    c = math.atan2(-R[0, 1], R[0, 0])
    return [math.degrees(a), math.degrees(b), math.degrees(c)]


def view():
    ax, ay, az = (math.radians(v) for v in GUI_VIEW)
    return rx(ax) @ ry(ay) @ rz(az)


def rest_points():
    pts = []
    for name in ORDER:
        part = PARTS[name]
        for face, i, j, *_ in cells(part):
            lo, hi = quad(part, face, i, j)
            pts += [lo, hi]
    pts += [(-4.25, NECK, -4.25), (4.25, NECK + 8.5, 4.25)]
    return np.array(pts, float)


def gui_pose(anim, i):
    n = GUI_ANIMS[anim][1]
    t = i / n
    if anim == "idle":
        b = math.sin(2 * math.pi * t)
        return Pose(lift=0.25 * abs(b), spin=0.22 * b, roll=0.03 * b, head=(0.18 * b, -0.06, 0.08 * b),
                    arm_right=(0.12 * b, 0.1), arm_left=(-0.12 * b, 0.1)), 1.0
    if anim == "pop":
        up = [0.0, 0.4, 1.0, 1.0, 0.7, 0.3][i]
        return Pose(arm_right=(0.0, 2.6 * up + 0.1), arm_left=(0.0, 2.6 * up + 0.1), head=(0.0, -0.15 * up, 0.0)), POP[i]
    p = anim_pose("wave", t)
    return p, 1.0


def gui_xf(size, anim, i):
    """{part: gui transform} for one frame."""
    _, bw, bh, foot, ox = GUI_SIZES[size]
    V = view()
    rp = rest_points() @ V.T
    k0 = min(4.0, bw / (rp[:, 0].max() - rp[:, 0].min()), bh / (rp[:, 1].max() - rp[:, 1].min()))
    pose, popk = gui_pose(anim, i)
    k = min(4.0, k0 * popk)
    mid_x = (rp[:, 0].max() + rp[:, 0].min()) / 2
    t = np.array([ox - k * mid_x, foot - k * rp[:, 1].min(), 0.0])
    C = np.array(JOINTS["torso"])
    B = body_rot(pose)
    out = {}
    for name in ["head"] + ORDER:
        R = part_rot(name, pose)
        J = np.array(JOINTS[name]) if name != "torso" else C
        if name == "head":
            Q0, o0 = head_base()
        else:
            Q0, o0 = np.eye(3), np.zeros(3)
        lift = np.array([0.0, pose.lift, 0.0])
        T = t + k * (V @ (C + B @ (J - C + R @ (Q0 @ np.array([0.0, 8.0, 0.0]) + o0 - J)) + lift))
        Rg = V @ B @ R @ Q0
        e = euler_xyz(Rg)
        back = rx(math.radians(e[0])) @ ry(math.radians(e[1])) @ rz(math.radians(e[2]))
        assert np.allclose(back, Rg, atol=1e-6), (name, e)
        assert all(abs(v) <= 80 for v in T[:2]), (size, anim, i, name, T)
        out[name] = {"rotation": [round(v, 3) for v in e], "translation": [round(float(T[0]), 3), round(float(T[1]), 3), round(float(T[2]), 3)],
                     "scale": [round(k, 4)] * 3}
    return out


def gui_code(size, anim, i):
    return GUI_SIZES[size][0] * 1000 + GUI_ANIMS[anim][0] * 100 + i


def part_m_quads():
    """{part: [(face, corners in its own model space (16ths))]} - what the game draws before any transform."""
    out = {}
    for name in ORDER:
        part = PARTS[name]
        qs = []
        for face, i, j, *_ in cells(part):
            lo, hi = quad(part, face, i, j)
            qs.append((face, np.array(corners(face, lo, hi), float) + np.array([8.0, 0.0, 8.0])))
        out[name] = qs
    Q0, o0 = head_base()
    qs = []
    for layer, inflate in (("base", 0.0), ("outer", 0.25 / 4)):
        for face, i, j, u, v, ou, ov in cells(HEAD):
            lo, hi = quad(HEAD, face, i, j, inflate)
            P = np.array(corners(face, lo, hi), float)
            m = (P - o0) @ Q0 + np.array([8.0, 0.0, 8.0])        # Q0 inverse = Q0 transposed
            qs.append((face, m, layer, (u, v) if layer == "base" else (ou, ov)))
    out["head"] = qs
    return out


def render_gui(skin, slim, xfs, S=3, pad=60):
    """The frame as the game draws it in a slot: returns (image, x, y of the slot centre in it)."""
    px = skin.convert("RGBA").load()
    cols = colours(skin, slim)
    mq = part_m_quads()
    light = np.array([0.2, 0.6, 0.77])
    light /= np.linalg.norm(light)
    polys = []
    for name, xf in xfs.items():
        e = [math.radians(v) for v in xf["rotation"]]
        R = rx(e[0]) @ ry(e[1]) @ rz(e[2])
        k = xf["scale"][0]
        T = np.array(xf["translation"], float)
        for n_i, item in enumerate(mq[name]):
            if name == "head":
                face, m, layer, (u, v) = item
                c = px[u, v]
                if layer == "outer" and c[3] < 128:
                    continue
                col = c[:3]
            else:
                face, m = item
                cc = cols[name][n_i]
                col = ((cc >> 16) & 255, (cc >> 8) & 255, cc & 255)
            n = R @ np.array(NORMAL[face], float)
            if name == "head":
                n = R @ (head_base()[0].T @ np.array(NORMAL[face], float))
            if n[2] <= 0.01:
                continue
            P = T + (k * (m - 8.0)) @ R.T
            kk = 0.6 + 0.45 * max(0.0, float(n @ light))
            polys.append((float(P[:, 2].mean()), P, tuple(min(255, int(v * kk)) for v in col)))
    polys.sort(key=lambda q: q[0])
    W = H = 2 * pad * S
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _, P, col in polys:
        d.polygon([(W / 2 + S * p[0], H / 2 - S * p[1]) for p in P], fill=col + (255,))
    return im, W // 2, H // 2


def write_assets(out):
    a = os.path.join(out, "assets", NS)
    md = os.path.join(a, "models/item/minime")
    idir = os.path.join(a, "items")
    tex = os.path.join(a, "textures/item/minime")
    for d in (md, idir, tex, os.path.join(md, "gui")):
        os.makedirs(d, exist_ok=True)
    Image.new("RGBA", (16, 16), (255, 255, 255, 255)).save(os.path.join(tex, "white.png"))
    farmer = colours(samples()[0][0], False)
    texture = {"w": f"{NS}:item/minime/white", "particle": f"{NS}:item/minime/white"}
    for name in ORDER:
        with open(os.path.join(md, f"{ITEM[name]}.json"), "w") as f:
            json.dump({"textures": texture, "elements": elements(name)}, f, separators=(",", ":"))
        tints = [{"type": "minecraft:custom_model_data", "index": i, "default": c} for i, c in enumerate(farmer[name])]
        with open(os.path.join(idir, f"minime_{ITEM[name]}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/minime/{ITEM[name]}", "tints": tints}}, f, separators=(",", ":"))
    with open(os.path.join(md, "head.json"), "w") as f:
        json.dump({"textures": {"particle": f"{NS}:item/minime/white"}}, f)
    with open(os.path.join(idir, "minime_head.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:special", "base": f"{NS}:item/minime/head", "model": {"type": "minecraft:player_head"}}}, f)

    gui_tints = {n: [{"type": "custom_model_data", "index": OFFSET[n] + i} for i in range(len(cells(PARTS[n])))] for n in ORDER}

    def composite(code):
        fd = os.path.join(md, "gui", str(code))
        os.makedirs(fd, exist_ok=True)
        return {"type": "minecraft:composite", "models":
                [{"type": "minecraft:special", "base": f"{NS}:item/minime/gui/{code}/head", "model": {"type": "minecraft:player_head"}}]
                + [{"type": "minecraft:model", "model": f"{NS}:item/minime/gui/{code}/{ITEM[n]}", "tints": gui_tints[n]} for n in ORDER]}

    entries = []
    n_frames = 0
    for size, anims in GUI_USE.items():
        for anim, idx in anims.items():
            for i in idx:
                code = gui_code(size, anim, i)
                xfs = gui_xf(size, anim, i)
                fd = os.path.join(md, "gui", str(code))
                os.makedirs(fd, exist_ok=True)
                for part, xf in xfs.items():
                    with open(os.path.join(fd, f"{ITEM[part]}.json"), "w") as f:
                        json.dump({"parent": f"{NS}:item/minime/{ITEM[part]}", "display": {"gui": xf}}, f)
                entries.append({"threshold": code, "model": composite(code)})
                n_frames += 1
    entries.sort(key=lambda e: e["threshold"])
    fallback = next(e["model"] for e in entries if e["threshold"] == gui_code("cell", "idle", 0))
    with open(os.path.join(idir, "minime_gui.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                             "fallback": fallback, "entries": entries}, "oversized_in_gui": True}, f, separators=(",", ":"))
    write_mythic(out)
    return n_frames


MYTHIC = "#FF5FD2"


def rainbow(x, w):
    import colorsys
    r, g, b = colorsys.hsv_to_rgb((x / w) % 1.0, 0.55, 1.0)
    return (round(r * 255), round(g * 255), round(b * 255), 255)


def mythic_ribbon():
    import pet_menus as pm
    pm.RIBBON["mythic"] = ("#d13a97", "#ffa8e0", "#8e1c63")
    im = pm.ribbon_texture("mythic")
    white = pm.WHITE
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            if tuple(im.data[y][x][:3]) == tuple(white[:3]):
                im.data[y][x] = rainbow(x - 14, 70)
    return im


def write_mythic(out):
    """The MYTHIC! ribbon (pop frames like the others) and the pet_mythic tooltip."""
    import pet_menus as pm
    a = os.path.join(out, "assets", NS)
    pm.save(mythic_ribbon(), os.path.join(a, "textures/item/pet_fx_ribbon_mythic.png"))
    md = os.path.join(a, "models/item/petfx")
    os.makedirs(md, exist_ok=True)
    entries = []
    for i, k in enumerate([0.3, 0.8, 1.15, 0.95, 1.0]):
        body = pm.plane("ribbon", "pet_fx_ribbon_mythic", -16, 2, 32, 14)
        body["display"] = {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 30], "scale": [round(2 * k, 3)] * 3}}
        with open(os.path.join(md, f"ribbon_mythic_{i}.json"), "w") as f:
            json.dump(body, f)
        entries.append({"threshold": i, "model": {"type": "minecraft:model", "model": f"{NS}:item/petfx/ribbon_mythic_{i}"}})
    with open(os.path.join(a, "items", "pet_fx_ribbon_mythic.json"), "w") as f:
        json.dump({"model": {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                             "fallback": entries[-1]["model"], "entries": entries}, "oversized_in_gui": True}, f)
    d = os.path.join(a, "textures/gui/sprites/tooltip")
    os.makedirs(d, exist_ok=True)
    bg, fr = pm.tooltip_images(MYTHIC, None)
    for y in range(100):
        for x in range(100):
            if fr.data[y][x][3]:
                c = rainbow(x + y, 140)
                fr.data[y][x] = c
    bg.save(os.path.join(d, "pet_mythic_background.png"))
    fr.save(os.path.join(d, "pet_mythic_frame.png"))
    for part, border in (("background", 9), ("frame", 10)):
        with open(os.path.join(d, f"pet_mythic_{part}.png.mcmeta"), "w") as f:
            json.dump({"gui": {"scaling": {"type": "nine_slice", "width": 100, "height": 100, "border": border}}}, f)


def preview_menus(prev):
    """The reveal of a Mini Me (from a cow shadow) and the My pets page with one in the paddock."""
    import pet_menus as pm
    pics = {k: v for k, v in zip(["pet_reveal", "pet_list"], [pm.paint_reveal(), pm.paint_pets()])}
    skin, slim = samples()[0]
    cache = {}

    def mini(st, img, c, r, size, anim, i):
        key = (size, anim, i, st.S)
        if key not in cache:
            cache[key] = render_gui(skin, slim, gui_xf(size, anim, i), S=st.S)
        im, cx, cy = cache[key]
        x, y = pm.slot(c, r)
        X = (x + 9 - pm.pg.X0) * st.S
        Y = (y + 9 - pm.pg.Y0) * st.S
        img.alpha_composite(im, (round(X - cx), round(Y - cy)))

    st = pm.Stage(pics["pet_reveal"], S=2)
    rar = list(pm.RARITY)
    ribbons = {r: pm.ribbon_texture(r) for r in rar}
    ribbons["mythic"] = mythic_ribbon()
    rays, flash = pm.rays_texture(), pm.flash_texture()
    conf = pm.confetti_strip()
    steps, at, gap = [], 0, 1.5
    for _ in range(12):
        steps.append(at)
        at += round(gap)
        gap *= 1.2
    roll_end = at
    frames = []
    order = rar + ["mythic"]
    for t in range(roll_end + 12 + 10 + 6 + 48):
        img = st.base.copy()
        if t < roll_end:
            st.pet(img, "pet_cow_shadow", 4, 2, "stage", "spin", t % 16)
            k = max(i for i, s in enumerate(steps) if s <= t)
            st.sprite(img, ribbons[rar[k % 5]], 4, 4)
        elif t < roll_end + 12:
            st.pet(img, "pet_cow_shadow", 4, 2, "stage", "wiggle", (t - roll_end) % 8)
            st.sprite(img, ribbons["legendary"], 4, 4)
        elif t < roll_end + 22:
            # the twist: the ribbon flicks past legendary, the shadow shakes harder
            i = t - roll_end - 12
            st.pet(img, "pet_cow_shadow", 4, 2, "stage", "wiggle", (i * 2) % 8)
            st.sprite(img, ribbons[order[(4 + i) % 6]] if i < 8 else ribbons["mythic"], 4, 4)
        elif t < roll_end + 28:
            i = t - roll_end - 22
            mini(st, img, 4, 2, "stage", "pop", i)
            st.sprite(img, flash, 4, 3, ty=18, scale=[0.4, 1.0, 1.6, 2.1, 1.5, 0.6][i] * 1.6, rot=15 * i)
            st.sprite(img, ribbons["mythic"], 4, 4, scale=[0.3, 0.8, 1.15, 0.95, 1.0, 1.0][i])
        else:
            i = t - roll_end - 28
            tint = "#%02x%02x%02x" % rainbow(i, 24)[:3]
            st.sprite(img, rays, 4, 1, ty=-18, scale=2.7 * 32 / 64, rot=(i * 45 / 8) % 45, tint=tint)
            if i < 24:
                mini(st, img, 4, 2, "stage", "wave", (i * 16 // 24) % 16)
            else:
                mini(st, img, 4, 2, "stage", "idle", ((i // 2) % 8) * 2)
            st.sprite(img, ribbons["mythic"], 4, 4)
            if i < 30:
                c0 = pm._pil(conf)
                fr = c0.crop((0, (i % 8) * 48, 48, (i % 8) * 48 + 48))
                st.sprite(img, fr, 4, 1, ty=-6, scale=2.0)
        frames.append(st.crop(img))
    pm.gif(frames, os.path.join(prev, "minime-reveal.gif"))

    st = pm.Stage(pics["pet_list"], S=2)
    frame_g, rug = pm.pg.frame_glyph(), pm.rug_glyph()
    owned = [("mini", "mythic"), ("cow", "legendary"), ("pig", "rare"), ("lamb", "common"), ("chick", "epic")]
    lf = []
    for t in range(48):
        img = st.base.copy()
        for i, (an, r) in enumerate(owned):
            c, rr = i % 5, 1 + i // 5
            x, y = pm.slot(c, rr)
            st.glyph(img, frame_g, x, y, MYTHIC if r == "mythic" else pm.RARITY[r])
            if an == "mini":
                mini(st, img, c, rr, "cell", "idle", 0)
            else:
                st.pet(img, f"pet_{an}_{r}", c, rr, "cell", "idle", 0)
            if i == 0:
                st.glyph(img, pm.pick_frame(), x, y)
                st.glyph(img, pm.tick_badge(), x, y + 11)
        st.glyph(img, rug, pm.slot(5, 1)[0] + 6, 59, MYTHIC)
        if t < 16:
            mini(st, img, 6, 1, "panel", "wave", t)
        else:
            mini(st, img, 6, 1, "panel", "idle", (((t - 16) // 2) % 8) * 2)
        st.text(img, "MINI ME", pm.slot(5, 3)[0] + 4, 76, pm.hexc(MYTHIC))
        st.text(img, "+15%", pm.slot(5, 3)[0] + 42, 76, pm.hexc("#8ee07a"))
        st.text(img, "AWAY", pm.slot(5, 4)[0] + 18 - pm.cg.text_width("AWAY") // 2, 94)
        mini(st, img, 1, 5, "cell", "idle", 0)
        lf.append(st.crop(img))
    pm.gif(lf, os.path.join(prev, "minime-pets.gif"))
    lf[20].convert("RGB").save(os.path.join(prev, "minime-pets.png"))


SAMPLES = None


def samples():
    global SAMPLES
    if SAMPLES is None:
        SAMPLES = [(farmer_skin(), False), (pip_skin(), True)]
    return SAMPLES


if __name__ == "__main__":
    args = sys.argv[1:]
    prev = None
    if "--previews" in args:
        i = args.index("--previews")
        prev = args[i + 1]
        del args[i:i + 2]
    out = args[0] if args else None
    if out:
        print("menu frames:", write_assets(out))
    if prev:
        os.makedirs(prev, exist_ok=True)
        preview_menus(prev)
        sk = samples()
        sk[0][0].save(os.path.join(prev, "skin_farmer.png"))
        sk[1][0].save(os.path.join(prev, "skin_pip.png"))
        preview_still(sk, os.path.join(prev, "minime-still.png"))
        preview_world(sk, os.path.join(prev, "minime-world.gif"))
        print("previews in", prev)
