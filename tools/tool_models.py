"""Hand tools in the style of the farm-tools picture: chunky 3D tools, crisp one-unit pixels, polished heads with
white top edges and grey undersides, golden-brown wooden handles with darker bands.

Standalone (never rebuilds the pack): writes the tool models over the live names into an overlay folder with the
pack's assets/harvestmc layout, then make_pack.py puts that overlay on the live zip.

    python tool_models.py <out overlay> [--previews DIR] [name ...]

The head colour goes by tier: wooden (light oak planks), stone (speckled grey), iron (silver like the picture). The
hammer keeps the picture's darker iron. Every model has its handle along +y at x = z = 8 and its working side
(blade, hoe blade, pick arms) towards -x, like the vanilla icons, so one set of display transforms fits all:

  gui / fixed   turned 45 degrees like a vanilla tool icon (handle bottom-left, head top-right), sized to the slot
  held          the vanilla handheld pose (thirdperson [0,-90,55], firstperson [0,-90,25]) less the 45 degrees the
                vanilla sprite is already turned, with the hand on the handle a few units above its end
  lefthand      vanilla's left-hand values (rotation y and z negated; the game negates them back and mirrors x)
"""
import json
import math
import os
import random
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from lib import Model, rgb, clamp, DENSITY  # noqa: E402

NS = "harvestmc"
ALLOWED = (-45.0, -22.5, 0.0, 22.5, 45.0)

# ---------------------------------------------------------------------------------------------------------------
# Palettes. W white/top, L light, M mid, D dark, K darkest. kind changes the per-pixel variation.
# ---------------------------------------------------------------------------------------------------------------

IRON = {"kind": "metal", "W": "#ffffff", "L": "#e3e3e3", "M": "#c6c6c6", "D": "#a3a3a3", "K": "#7d7d7d"}
STONE = {"kind": "stone", "W": "#c8c8c2", "L": "#afafa9", "M": "#979791", "D": "#7d7d78", "K": "#62625e"}
OAK = {"kind": "wood", "W": "#dcb77e", "L": "#c79f63", "M": "#ae864d", "D": "#916b3b", "K": "#70512b"}
DARK_IRON = {"kind": "metal", "W": "#a9a9aa", "L": "#8e8e8f", "M": "#757576", "D": "#5e5e5f", "K": "#474748"}
HANDLE = {"kind": "handle", "W": "#a17c34", "L": "#90702d", "M": "#755a24", "D": "#5c461b", "K": "#463513"}
STEPS = "WLMDK"

TIERS = {"wooden": OAK, "stone": STONE, "iron": IRON}


def step(k, d):
    return STEPS[max(0, min(4, STEPS.index(k) + d))]


def colour(pal, k, rng, cx, cy):
    """Tone k of the palette with the kind's variation (one call per one-unit cell)."""
    kind = pal["kind"]
    if kind == "stone":
        r = rng.random()
        if r < 0.16:
            k = step(k, 1)
        elif r < 0.22:
            k = step(k, -1)
        n = rng.uniform(-4, 4)
    elif kind == "wood":
        # horizontal grain: every third row a little darker, broken here and there
        if cy % 3 == 2 and rng.random() < 0.75:
            k = step(k, 1)
        n = rng.uniform(-3, 3)
    elif kind == "handle":
        n = rng.uniform(-2, 2)
    else:
        n = rng.uniform(-1.5, 1.5)
    c = rgb(pal[k])
    return (clamp(c[0] + n), clamp(c[1] + n), clamp(c[2] + n), 255)


def cells(pal, fn, cell=1.0):
    """Painter: the face is split into one-unit cells, fn(cx, cy, nx, ny, ctx) gives each cell's tone letter.
    cx counts from the face's texture left, cy from its top."""

    def f(ctx):
        img = Image.new("RGBA", (ctx.pw, ctx.ph))
        px = img.load()
        nx = max(1, int(round(ctx.w / cell)))
        ny = max(1, int(round(ctx.h / cell)))
        cache = {}
        for y in range(ctx.ph):
            cy = min(ny - 1, int(y * ny / ctx.ph))
            for x in range(ctx.pw):
                cx = min(nx - 1, int(x * nx / ctx.pw))
                key = (cx, cy)
                if key not in cache:
                    cache[key] = colour(pal, fn(cx, cy, nx, ny, ctx), ctx.rng, cx, cy)
                px[x, y] = cache[key]
        return img

    return f


def flat(pal, k):
    return cells(pal, lambda cx, cy, nx, ny, ctx: k)


def world_x(cx, nx, ctx):
    """Cell column counted along world +x (or +z on east/west faces), whatever the face's texture direction."""
    return nx - 1 - cx if ctx.face in ("north", "east") else cx


def grid(pal, rows, mirror=True):
    """A drawing in tone letters, top row first, as seen from the front (south). The back face mirrors it so the
    picture keeps its world direction. '.' falls back to M."""
    R = [r for r in rows]

    def fn(cx, cy, nx, ny, ctx):
        gy = min(len(R) - 1, int(cy * len(R) / ny))
        row = R[gy]
        x = world_x(cx, nx, ctx) if mirror else cx
        gx = min(len(row) - 1, int(x * len(row) / nx))
        ch = row[gx]
        return "M" if ch == "." else ch

    return cells(pal, fn)


# ---------------------------------------------------------------------------------------------------------------
# Baked light: the picture's heads are white where they face up/out and grey underneath. lit() shades a box face
# by where each cell sits along a world direction L (in the x/y plane) and how the face itself points.
# ---------------------------------------------------------------------------------------------------------------

FACE_N = {"up": (0, 1), "down": (0, -1), "east": (1, 0), "west": (-1, 0)}


def lit(pal, theta, L=(-0.3, 1.0), tones="WLMD", front=None):
    """Painter set for a box turned theta degrees about z. Front and back faces get a gradient across the box
    towards L (white on the lit edge); the four sides take one tone by how much they face L."""
    Lx, Ly = L
    n = math.hypot(Lx, Ly)
    Lx, Ly = Lx / n, Ly / n
    t = math.radians(theta)
    ux = (math.cos(t), math.sin(t))   # local +x in world
    uy = (-math.sin(t), math.cos(t))  # local +y in world

    def side(face):
        nx_, ny_ = FACE_N[face]
        wx = nx_ * ux[0] + ny_ * uy[0]
        wy = nx_ * ux[1] + ny_ * uy[1]
        d = wx * Lx + wy * Ly
        k = tones[0] if d > 0.55 else tones[1] if d > -0.2 else tones[2] if d > -0.7 else tones[3]

        def fn(cx, cy, nx, ny, ctx):
            return k

        return cells(pal, fn)

    def face_fn(cx, cy, nx, ny, ctx):
        # position of the cell centre from the face centre, in units, along local x and local y
        lx = (cx + 0.5) / nx - 0.5
        ly = 0.5 - (cy + 0.5) / ny
        if ctx.face == "north":
            lx = -lx
        px_ = lx * ctx.w * ux[0] + ly * ctx.h * uy[0]
        py_ = lx * ctx.w * ux[1] + ly * ctx.h * uy[1]
        s = px_ * Lx + py_ * Ly
        span = 0.5 * (abs(ctx.w * (ux[0] * Lx + ux[1] * Ly)) + abs(ctx.h * (uy[0] * Lx + uy[1] * Ly))) + 1e-6
        s /= span
        if front:
            k = front(cx, cy, nx, ny, ctx, s)
            if k:
                return k
        return tones[0] if s > 0.45 else tones[1] if s > -0.15 else tones[2]

    mats = {f: side(f) for f in FACE_N}
    mats["north"] = cells(pal, face_fn)
    mats["south"] = cells(pal, face_fn)
    return mats


# ---------------------------------------------------------------------------------------------------------------
# Model helper (absolute model coordinates, like the JSON from/to)
# ---------------------------------------------------------------------------------------------------------------

class Tool(Model):
    def __init__(self, name, seed, tier=None):
        super().__init__(name, seed)
        self.tier = tier
        self.grip = None      # (x, y, z) the hand holds
        self.display = None

    def bx(self, lo, hi, mat, axis=None, angle=0.0, origin=None, label="", skip=()):
        a = (lo[0] - 8, lo[1], lo[2] - 8)
        b = (hi[0] - 8, hi[1], hi[2] - 8)
        rot = None
        if axis and angle:
            assert angle in ALLOWED, angle
            o = origin or [(lo[i] + hi[i]) / 2 for i in range(3)]
            rot = (axis, -angle, (o[0] - 8, o[1], o[2] - 8))
        return self.box(a, b, mat, rot=rot, skip=skip, label=label)

    def bar(self, p, q, thick, z0, z1, pal, L=(-0.3, 1.0), overlap=0.5, tones="WLMD", front=None, label=""):
        """Bar in the x/y plane from p to q (centre line), turned to the nearest 22.5 degrees, shaded towards L."""
        dx, dy = q[0] - p[0], q[1] - p[1]
        length = math.hypot(dx, dy) + overlap
        ang = math.degrees(math.atan2(dy, dx))
        ang = round(ang / 22.5) * 22.5
        while ang > 90:
            ang -= 180
        while ang <= -90:
            ang += 180
        cx, cy = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        if abs(ang) > 45:
            ang = ang - 90 if ang > 0 else ang + 90
            w, h = thick, length
        else:
            w, h = length, thick
        mats = lit(pal, ang, L, tones, front)
        return self.bx((cx - w / 2, cy - h / 2, z0), (cx + w / 2, cy + h / 2, z1), mats, "z" if ang else None, ang,
                       (cx, cy, (z0 + z1) / 2), label)

    def plate(self, lo, hi, pal, L=(-0.3, 1.0), tones="WLMD", front=None, axis=None, angle=0.0, origin=None, label=""):
        theta = angle if axis == "z" else 0.0
        return self.bx(lo, hi, lit(pal, theta, L, tones, front), axis, angle, origin, label)


# ---------------------------------------------------------------------------------------------------------------
# Wooden parts
# ---------------------------------------------------------------------------------------------------------------

BAND = "LLMLMMDMLLMMDDMLMLLMMDML"


def handle_mat(y0, seed=0):
    """Handle sides: two columns, the right one a step darker, rows banded like the picture's handles. Rows are
    counted in world y so the bands line up all the way round. Ends show dark end grain."""

    def fn(cx, cy, nx, ny, ctx):
        row = int(round(y0)) + (ny - 1 - cy)
        k = BAND[(row * 7 + seed * 5 + (row // 5) * 3) % len(BAND)]
        if nx >= 2 and cx >= nx / 2:
            k = step(k, 1)
        return k

    side = cells(HANDLE, fn)
    end = cells(HANDLE, lambda cx, cy, nx, ny, ctx: "K" if (cx + cy) % 2 == 0 else "D")
    return {"north": side, "south": side, "east": side, "west": side, "up": end, "down": end}


def handle(m, y0, y1, w=2.0, seed=0, label="handle"):
    h = w / 2
    m.bx((8 - h, y0, 8 - h), (8 + h, y1, 8 + h), handle_mat(y0, seed), label=label)


def foot(m, y0, y1, w=3.8, d=3.0):
    """The flat wooden block on the end of the shovel and pitchfork handles."""
    side = grid(HANDLE, ["WLLMLW", "LMMDML"])
    top = cells(HANDLE, lambda cx, cy, nx, ny, ctx: "W" if (cx + cy) % 3 else "L")
    m.bx((8 - w / 2, y0, 8 - d / 2), (8 + w / 2, y1, 8 + d / 2),
         {"north": side, "south": side, "east": side, "west": side, "up": top, "down": flat(HANDLE, "D")}, label="foot")


def bar_wood(m, p, q, thick, z0, z1, seed=0, label="handle"):
    """A wooden handle along p -> q (shears)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy)
    ang = math.degrees(math.atan2(dy, dx))
    ang = round(ang / 22.5) * 22.5
    while ang > 90:
        ang -= 180
    while ang <= -90:
        ang += 180
    cx, cy = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    if abs(ang) > 45:
        ang = ang - 90 if ang > 0 else ang + 90
        w, h = thick, length
    else:
        w, h = length, thick
    mats = handle_mat(cy - h / 2, seed)
    return m.bx((cx - w / 2, cy - h / 2, z0), (cx + w / 2, cy + h / 2, z1), mats, "z" if ang else None, ang,
                (cx, cy, (z0 + z1) / 2), label)


# ---------------------------------------------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------------------------------------------

def shovel(name, pal):
    """Pointed spade: a plate with a 45 degree roof, white rim, a darker arch inside; long handle, flat foot."""
    m = Tool(name, 401)
    foot(m, -4.0, -2.8)
    handle(m, -2.8, 10.4, seed=1)
    # collar where the blade grips the handle
    m.plate((6.75, 9.4, 6.75), (9.25, 10.6, 9.25), pal, tones="WLMD", label="collar")
    # blade: lower part, then the roof (a square turned 45 degrees, its lower half hidden in the plate)
    plate = grid(pal, [
        "WLDLW",
        "WDLDW",
        "WMLMW",
        "WLWLW",
        "WWWWW",
    ])
    side = flat(pal, "L")
    m.bx((5.4, 10.4, 7.35), (10.6, 15.4, 8.65),
         {"north": plate, "south": plate, "east": side, "west": side, "up": flat(pal, "W"), "down": flat(pal, "M")},
         label="blade")
    half = 2.6
    s = half * math.sqrt(2)

    def roof_fn(cx, cy, nx, ny, ctx):
        # turned +45 about z, so the box's (+x, +y) corner is the apex: its top and +x edges are the roof's edges
        x = world_x(cx, nx, ctx)
        if x == nx - 1 or cy == 0:
            return "W"
        if x + cy == nx - 1:
            return "D"
        return "L"

    roof = cells(pal, roof_fn)
    m.bx((8 - s / 2, 15.4 - s / 2, 7.4), (8 + s / 2, 15.4 + s / 2, 8.6),
         {"north": roof, "south": roof, "up": flat(pal, "W"), "east": flat(pal, "W"), "west": flat(pal, "M"), "down": flat(pal, "M")},
         "z", 45.0, (8, 15.4, 8), label="roof")
    m.grip = (8, -0.8, 8)
    return m


def pitchfork(name, pal):
    """Four tines on a U-shaped crossbar, a checkered neck, long handle and a flat foot."""
    m = Tool(name, 402)
    foot(m, -4.0, -2.8)
    handle(m, -2.8, 8.6, seed=2)
    neck = grid(pal, ["WL", "LM", "WL", "MW", "LW"])
    m.bx((6.85, 8.4, 6.85), (9.15, 12.0, 9.15),
         {"north": neck, "south": neck, "east": neck, "west": neck, "up": flat(pal, "W"), "down": flat(pal, "D")}, label="neck")
    zc0, zc1 = 7.45, 8.55
    # crossbar and the chamfered corners up into the outer tines
    m.plate((5.6, 12.0, zc0), (10.4, 13.0, zc1), pal, label="crossbar")
    xs = (4.4, 6.47, 8.53, 10.6)
    tine = lit(pal, 0.0, (-0.4, 1.0), front=lambda cx, cy, nx, ny, ctx, s: ("W" if cy < ny * 0.45 else "M" if cy < ny * 0.75 else "L"))
    for i, x0 in enumerate(xs):
        y0 = 13.0 if i in (1, 2) else 13.4
        m.bx((x0, y0, zc0), (x0 + 1.0, 20.2, zc1), tine, label=f"tine{i}")
    m.bar((6.0, 12.5), (4.9, 13.6), 1.0, zc0 + 0.02, zc1 - 0.02, pal, overlap=0.6, label="corner_l")
    m.bar((10.0, 12.5), (11.1, 13.6), 1.0, zc0 + 0.02, zc1 - 0.02, pal, overlap=0.6, label="corner_r")
    m.grip = (8, -0.8, 8)
    return m


def sickle(name, pal):
    """A hook like a question mark on a short handle with a white ferrule."""
    m = Tool(name, 403)
    handle(m, -2.6, 3.8, seed=3)
    m.plate((6.75, 3.6, 6.75), (9.25, 5.6, 9.25), pal, label="ferrule")
    pts = [(8.0, 5.2), (10.0, 7.3), (11.0, 9.6), (11.0, 10.7), (10.2, 12.1), (8.6, 13.0), (6.6, 13.0), (5.0, 11.9), (4.1, 10.6)]
    thick = [1.7, 1.7, 1.6, 1.6, 1.5, 1.4, 1.3, 1.1]
    centre = (7.8, 9.9)
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        out = (mx - centre[0], my - centre[1])  # the outer (back) edge of the hook catches the light
        m.bar(p, q, thick[i], 7.55, 8.45, pal, L=out, overlap=0.7 if i < len(pts) - 2 else 0.2, label=f"blade{i}")
    m.grip = (8, -1.0, 8)
    return m


def pickaxe(name, pal, tip=None):
    """Arched head on a collar, the handle poking out above it."""
    m = Tool(name, 404)
    handle(m, -1.2, 16.6, seed=4)
    m.plate((6.55, 13.3, 6.55), (9.45, 15.7, 9.45), pal, front=lambda cx, cy, nx, ny, ctx, s: "W" if cy == 0 else "L" if cy == 1 else None,
            label="collar")
    y = 14.5
    for side in (-1, 1):
        pts = [(8.0, y), (8 + side * 3.2, y + 0.05), (8 + side * 4.9, y - 0.65), (8 + side * 6.1, y - 1.85), (8 + side * 6.6, y - 2.6)]
        th = [1.9, 1.7, 1.4, 1.0]
        zs = [(7.1, 8.9), (7.2, 8.8), (7.35, 8.65), (7.5, 8.5)]
        for i in range(len(pts) - 1):
            m.bar(pts[i], pts[i + 1], th[i], zs[i][0], zs[i][1], tip if (tip and i == len(pts) - 2) else pal,
                  L=(0.0, 1.0), overlap=0.6 if i < len(pts) - 2 else 0.25, label=f"arm{i}")
    m.grip = (8, 1.8, 8)
    return m


def hoe(name, pal):
    """A thin blade off a collar, bending down a little, like the picture's hoe."""
    m = Tool(name, 405)
    handle(m, -2.0, 13.6, seed=5)
    m.plate((6.6, 11.4, 6.6), (9.4, 13.2, 9.4), pal, front=lambda cx, cy, nx, ny, ctx, s: "W" if cy == 0 else None, label="collar")
    z0, z1 = 7.0, 9.0
    m.bar((7.0, 12.5), (4.4, 12.5), 1.0, z0, z1, pal, L=(0.0, 1.0), overlap=0.6, label="blade0")
    m.bar((4.6, 12.45), (0.6, 10.8), 1.0, z0, z1, pal, L=(0.0, 1.0), overlap=0.4, label="blade1")
    m.grip = (8, 1.0, 8)
    return m


def axe(name, pal, edge=None):
    """Fan blade on the left (white rim, grey inside with a darker chevron), an arrow spike on the right: an eye
    and shaft with a grey stripe, and a filled arrowhead with white edges."""
    m = Tool(name, 406)
    handle(m, -2.0, 16.0, seed=6)
    yc = 13.6
    zb0, zb1 = 7.4, 8.6
    striped = lambda cx, cy, nx, ny, ctx, s: "W" if cy == 0 else "D" if cy == ny // 2 else "L"
    m.plate((6.8, yc - 1.1, 6.8), (9.2, yc + 1.1, 9.2), pal, front=striped, label="eye")
    m.plate((9.2, yc - 0.85, zb0), (10.3, yc + 0.85, zb1), pal, front=striped, label="shaft")

    def fill(cx, cy, nx, ny, ctx, s):
        x = world_x(cx, nx, ctx)
        d = abs(cy - (ny - 1) / 2)
        return "D" if abs(x - d - 0.3) < 0.7 else "M"

    m.plate((4.0, yc - 1.6, zb0), (6.8, yc + 1.6, zb1), pal, front=fill, label="blade")
    m.bar((6.8, yc + 1.05), (3.7, yc + 2.35), 1.2, zb0 + 0.03, zb1 - 0.03, pal, L=(0.0, 1.0), tones="WLLM", overlap=0.3, label="flare_hi")
    m.bar((6.8, yc - 1.05), (3.7, yc - 2.35), 1.2, zb0 + 0.03, zb1 - 0.03, pal, L=(0.0, -1.0), tones="WLLM", overlap=0.3, label="flare_lo")
    e = edge or pal
    white = lambda cx, cy, nx, ny, ctx, s: "W"
    m.plate((3.2, yc - 2.75, zb0 + 0.06), (4.0, yc + 2.75, zb1 - 0.06), e, front=white, label="edge")
    m.plate((2.75, yc - 1.9, zb0 + 0.15), (3.25, yc + 1.9, zb1 - 0.15), e, front=white, label="edge2")
    # arrowhead: back edge, two 45 degree edges, a grey diamond filling it
    m.plate((9.9, yc - 1.95, zb0 + 0.05), (10.6, yc + 1.95, zb1 - 0.05), pal, front=white, label="arrow_back")
    m.bar((10.05, yc + 1.85), (11.9, yc + 0.0), 0.9, zb0, zb1, pal, L=(0.5, 1.0), overlap=0.5, label="arrow_hi")
    m.bar((10.05, yc - 1.85), (11.9, yc - 0.0), 0.9, zb0, zb1, pal, L=(0.5, -1.0), tones="WLMD", overlap=0.5, label="arrow_lo")
    h = 1.1 * math.sqrt(2)
    m.bx((10.75 - h / 2, yc - h / 2, zb0 + 0.1), (10.75 + h / 2, yc + h / 2, zb1 - 0.1), flat(pal, "M"), "z", 45.0, (10.75, yc, 8.0), label="arrow_fill")
    m.grip = (8, 1.2, 8)
    m.gui_turn = -45
    return m


def hammer(name, pal):
    """Darker iron head: flat striking face on the left, tapering peen on the right; handle top shows above."""
    m = Tool(name, 407)
    handle(m, -1.0, 13.95, seed=7)
    yc = 11.7
    stripe = lambda cx, cy, nx, ny, ctx, s: "K" if (cy == ny // 2 and 0 < world_x(cx, nx, ctx) < nx - 1) else None
    m.plate((3.5, yc - 1.55, 6.55), (4.5, yc + 1.55, 9.45), pal, tones="WLMD", label="face")
    m.plate((4.5, yc - 1.15, 6.85), (5.4, yc + 1.15, 9.15), pal, tones="LMDK", label="neck")
    m.plate((5.4, yc - 1.4, 6.7), (10.4, yc + 1.4, 9.3), pal, front=stripe, label="body")
    m.plate((10.4, yc - 1.05, 6.95), (11.8, yc + 1.05, 9.05), pal, front=stripe, label="peen")
    m.plate((11.8, yc - 0.6, 7.25), (13.0, yc + 0.6, 8.75), pal, label="peen_tip")
    m.grip = (8, 1.0, 8)
    return m


def shears(name, pal):
    """Two blades open in a V from a diamond pivot, the wooden handles crossing below it."""
    m = Tool(name, 408)
    pv = (8.0, 8.6)
    sa, ca = math.sin(math.radians(22.5)), math.cos(math.radians(22.5))
    L_blade, L_handle = 8.0, 6.0
    # each half: a blade up one side and its handle down the other; the left blade's half sits in front
    for half, (z0, z1) in ((-1, (8.05, 8.95)), (1, (7.05, 7.95))):
        tip = (pv[0] + half * sa * L_blade, pv[1] + ca * L_blade)
        m.bar(pv, tip, 2.1, z0, z1, pal, L=(half, 0.25), overlap=0.0, label="blade")
        # pointed end: a narrower piece flush with the blade's outer edge
        nx_, ny_ = half * ca * 0.5, -sa * 0.5
        t2 = (tip[0] + half * sa * 1.3, tip[1] + ca * 1.3)
        m.bar((tip[0] + nx_, tip[1] + ny_), (t2[0] + nx_, t2[1] + ny_), 1.1, z0 + 0.05, z1 - 0.05, pal, L=(half, 0.25),
              overlap=0.3, label="tip")
        start = (pv[0] - half * sa * 0.8, pv[1] - ca * 0.8)
        end = (pv[0] - half * sa * L_handle, pv[1] - ca * L_handle)
        hz = (7.0, 9.0) if half == -1 else (7.03, 8.97)
        bar_wood(m, start, end, 2.0, hz[0], hz[1], seed=8 + half, label="handle")
    # pivot: a square turned 45 degrees, white rim, grey with a dark centre
    s = 3.1

    def piv(cx, cy, nx, ny, ctx):
        if cx in (0, nx - 1) or cy in (0, ny - 1):
            return "W"
        return "D" if 1 <= cx <= nx - 2 and 1 <= cy <= ny - 2 and (cx + cy) % 2 == 0 else "M"

    pm = cells(pal, piv)
    m.bx((pv[0] - s / 2, pv[1] - s / 2, 6.6), (pv[0] + s / 2, pv[1] + s / 2, 9.4),
         {"north": pm, "south": pm, "up": flat(pal, "W"), "east": flat(pal, "W"), "west": flat(pal, "M"), "down": flat(pal, "D")},
         "z", 45.0, (pv[0], pv[1], 8.0), label="pivot")
    m.grip = (8, 4.6, 8)
    m.gui_turn = 0
    m.gui_spin = 0
    return m


def build_all():
    out = [
        hammer("hammer", DARK_IRON),
        shovel("stone_shovel", STONE),
        pitchfork("stone_pitchfork", STONE),
        shears("stone_shears", STONE),
        hoe("wooden_hoe", OAK),
        hoe("stone_hoe", STONE),
        sickle("wooden_sickle", OAK),
        sickle("stone_sickle", STONE),
        axe("wooden_axe", OAK),
        axe("stone_axe", STONE),
        axe("iron_axe", IRON),
        pickaxe("wooden_pickaxe", OAK),
        pickaxe("stone_pickaxe", STONE),
        pickaxe("iron_pickaxe", IRON),
    ]
    return out


# ---------------------------------------------------------------------------------------------------------------
# Display transforms
# ---------------------------------------------------------------------------------------------------------------

def rot_xyz(r):
    """Minecraft's ItemTransform rotation: Quaternionf.rotationXYZ(x, y, z), i.e. R = Rx * Ry * Rz."""
    x, y, z = (math.radians(v) for v in r)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rx @ Ry @ Rz


def corners(els):
    """Every element corner in model units (element rotations applied)."""
    out = []
    for e in els:
        f, t = e["from"], e["to"]
        pts = np.array([[x, y, z] for x in (f[0], t[0]) for y in (f[1], t[1]) for z in (f[2], t[2])], float)
        if "rotation" in e:
            r = e["rotation"]
            a = math.radians(r["angle"])
            c, s = math.cos(a), math.sin(a)
            M = {"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[r["axis"]]
            o = np.array(r["origin"], float)
            pts = (pts - o) @ np.array(M).T + o
        out.append(pts)
    return np.vstack(out)


def apply(disp, pts):
    """Model units -> display space (pixels of a 16 px item), as ItemTransform.apply does it."""
    R = rot_xyz(disp["rotation"])
    s = np.array(disp["scale"], float)
    t = np.array(disp["translation"], float)
    return ((pts - 8.0) * s) @ R.T + t


def fit(els, rotation, size, centre=(0.0, 0.0)):
    """Scale and translation so the turned model fits a size x size box centred at centre (x, y)."""
    pts = corners(els)
    R = rot_xyz(rotation)
    q = (pts - 8.0) @ R.T
    lo, hi = q.min(0), q.max(0)
    span = max(hi[0] - lo[0], hi[1] - lo[1])
    k = min(4.0, size / span)
    mid = (lo + hi) / 2 * k
    return {"rotation": list(rotation), "translation": [round(float(centre[0] - mid[0]), 3), round(float(centre[1] - mid[1]), 3),
                                                        round(float(-mid[2]), 3)], "scale": [round(float(k), 3)] * 3}


def held(grip, rotation, scale, target):
    """Translation that puts the grip point (model units) at target (display pixels)."""
    R = rot_xyz(rotation)
    g = (np.array(grip, float) - 8.0) * scale
    t = np.array(target, float) - R @ g
    return {"rotation": list(rotation), "translation": [round(float(v), 3) for v in t], "scale": [scale] * 3}


# Vanilla handheld: thirdperson [0,-90,55] t [0,4,0.5] s .85, firstperson [0,-90,25] t [1.13,3.2,1.13] s .68. Our
# models stand upright where the vanilla sprite leans 45 degrees, so z is 45 less. The targets are where the vanilla
# sword's grip (the middle of its handle, 4.5 px from the bottom-left end) lands, so the hand holds ours the same way.
# First person is a little smaller than vanilla: our handles reach further above the hand than a sword's blade does.
TP_ROT, TP_SCALE = [0, -90, 10], 0.85
FP_ROT, FP_SCALE = [0, -90, -20], 0.6
def euler_xyz(D):
    """Angles (x, y, z) with rot_xyz(angles) == D."""
    b = math.asin(max(-1.0, min(1.0, D[0][2])))
    c = math.atan2(-D[0][1], D[0][0])
    a = math.atan2(-D[1][2], D[2][2])
    return [round(math.degrees(v), 2) for v in (a, b, c)]


def turned(*steps):
    """Rotation angles for these turns, done in order: ("y", 20) turns the tool about its handle, and so on."""
    M = np.eye(3)
    for ax, deg in steps:
        M = rot_xyz([deg if ax == "x" else 0, deg if ax == "y" else 0, deg if ax == "z" else 0]) @ M
    r = euler_xyz(M)
    assert np.allclose(rot_xyz(r), M, atol=1e-3)
    return r


# GUI: turned 20 degrees about the handle (the left side shows), tipped 10 degrees towards you (tops show), then laid
# 45 degrees like a vanilla icon (gui_turn; the shears stand nearly upright)
GUI_SPIN, GUI_TIP = 20, 10


def vanilla_grip_targets():
    q = np.array([[3.8, 5.8, 8.0]])
    tp = apply({"rotation": [0, -90, 55], "translation": [0, 4, 0.5], "scale": [0.85] * 3}, q)[0]
    fp = apply({"rotation": [0, -90, 25], "translation": [1.13, 3.2, 1.13], "scale": [0.68] * 3}, q)[0]
    return tp, fp


def display_for(m, els):
    tp_t, fp_t = vanilla_grip_targets()
    tp = held(m.grip, TP_ROT, TP_SCALE, tp_t)
    fp = held(m.grip, FP_ROT, FP_SCALE, fp_t)

    def left(d):
        r = d["rotation"]
        return {"rotation": [r[0], -r[1], -r[2]], "translation": list(d["translation"]), "scale": list(d["scale"])}

    turn = getattr(m, "gui_turn", -45)
    gui = fit(els, turned(("y", getattr(m, "gui_spin", GUI_SPIN)), ("x", GUI_TIP), ("z", turn)), 15.2)
    fixed = fit(els, [0, 180, turn], 14.0)
    ground = fit(els, [0, 0, turn], 9.0, centre=(0.0, 0.0))
    ground["translation"][1] = round(ground["translation"][1] + 1.0, 3)
    return {
        "thirdperson_righthand": tp, "thirdperson_lefthand": left(tp),
        "firstperson_righthand": fp, "firstperson_lefthand": left(fp),
        "gui": gui, "ground": ground, "fixed": fixed,
    }


# ---------------------------------------------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------------------------------------------

def snap_alpha(atlas):
    px = atlas.load()
    for y in range(atlas.height):
        for x in range(atlas.width):
            r, g, b, a = px[x, y]
            if a not in (0, 255):
                px[x, y] = (r, g, b, 255) if a >= 128 else (0, 0, 0, 0)


def write_assets(out, models):
    a = os.path.join(out, "assets", NS)
    for d in ("models/item", "items", "textures/item"):
        os.makedirs(os.path.join(a, d), exist_ok=True)
    written = []
    for m in models:
        atlas, els = m.finalize()
        snap_alpha(atlas)
        # a model can bring its own poses (the watering cans hang from their handle)
        m.display = m.make_display(els) if hasattr(m, "make_display") else display_for(m, els)
        for e in els:
            for v in e["from"] + e["to"]:
                assert -16 <= v <= 32, (m.name, e["name"], v)
            if "rotation" in e:
                assert float(e["rotation"]["angle"]) in ALLOWED, (m.name, e["rotation"])
        for k, d in m.display.items():
            assert all(-80 <= v <= 80 for v in d["translation"]), (m.name, k, d)
            assert all(v <= 4 for v in d["scale"]), (m.name, k, d)
        atlas.save(os.path.join(a, "textures/item", f"{m.name}.png"))
        with open(os.path.join(a, "models/item", f"{m.name}.json"), "w") as f:
            json.dump({"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": els,
                       "display": m.display}, f, indent=1)
        with open(os.path.join(a, "items", f"{m.name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{m.name}"}}, f, indent=2)
        written.append(m.name)
        print(f"{m.name:18s} els={len(els):3d} atlas={atlas.width}")
    return written


# ---------------------------------------------------------------------------------------------------------------
# Previews: the GUI slot view, a held third-person view with a blocky player, and a first-person view.
# ---------------------------------------------------------------------------------------------------------------

CORN = {
    "north": (lambda b: [(b[3], b[4], b[2]), (b[0], b[4], b[2]), (b[0], b[1], b[2]), (b[3], b[1], b[2])], (0, 0, -1)),
    "south": (lambda b: [(b[0], b[4], b[5]), (b[3], b[4], b[5]), (b[3], b[1], b[5]), (b[0], b[1], b[5])], (0, 0, 1)),
    "east": (lambda b: [(b[3], b[4], b[5]), (b[3], b[4], b[2]), (b[3], b[1], b[2]), (b[3], b[1], b[5])], (1, 0, 0)),
    "west": (lambda b: [(b[0], b[4], b[2]), (b[0], b[4], b[5]), (b[0], b[1], b[5]), (b[0], b[1], b[2])], (-1, 0, 0)),
    "up": (lambda b: [(b[0], b[4], b[2]), (b[3], b[4], b[2]), (b[3], b[4], b[5]), (b[0], b[4], b[5])], (0, 1, 0)),
    "down": (lambda b: [(b[0], b[1], b[5]), (b[3], b[1], b[5]), (b[3], b[1], b[2]), (b[0], b[1], b[2])], (0, -1, 0)),
}


def quads(els, atlas, xf=None):
    """[(pts 4x3, normal, texture image)] for every face, element rotation applied, then xf(pts) if given."""
    out = []
    aw = atlas.width
    for e in els:
        b = (*e["from"], *e["to"])
        Rm = org = None
        if "rotation" in e:
            r = e["rotation"]
            a = math.radians(r["angle"])
            c, s = math.cos(a), math.sin(a)
            Rm = np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[r["axis"]])
            org = np.array(r["origin"], float)
        for name, f_ in e["faces"].items():
            fn, n = CORN[name]
            pts = np.array(fn(b), float)
            n = np.array(n, float)
            if Rm is not None:
                pts = (pts - org) @ Rm.T + org
                n = Rm @ n
            uv = f_["uv"]
            x0, y0 = int(uv[0] / 16 * aw + 0.5), int(uv[1] / 16 * aw + 0.5)
            x1, y1 = int(uv[2] / 16 * aw + 0.5), int(uv[3] / 16 * aw + 0.5)
            tex = atlas.crop((x0, y0, max(x0 + 1, x1), max(y0 + 1, y1)))
            out.append([pts, n, tex])
    if xf:
        for q in out:
            p0 = xf(np.zeros((1, 3)))[0]
            q[0] = xf(q[0])
            q[1] = xf(q[1][None, :] + np.zeros((1, 3)))[0] - p0
            q[1] = q[1] / (np.linalg.norm(q[1]) + 1e-9)
    return out


def box_quads(lo, hi, color):
    tex = Image.new("RGBA", (1, 1), rgb(color) + (255,))
    b = (*lo, *hi)
    return [[np.array(fn(b), float), np.array(n, float), tex] for fn, n in CORN.values()]


def draw(qs, size, project, light, bg):
    """project(pts) -> (screen xy array, depth array, ok); painter's algorithm, nearest-neighbour affine textures."""
    W, H = size
    canvas = Image.new("RGBA", (W, H), bg)
    items = []
    for pts, n, tex in qs:
        sp, depth, normal_ok = project(pts, n)
        if sp is None or not normal_ok:
            continue
        items.append((float(np.mean(depth)), sp, n, tex))
    items.sort(key=lambda it: -it[0])
    L = np.array(light, float)
    L /= np.linalg.norm(L)
    for _, sp, n, tex in items:
        TL, TR, BR, BL = sp
        pw, ph = tex.size
        M = np.array([[TR[0] - TL[0], BL[0] - TL[0]], [TR[1] - TL[1], BL[1] - TL[1]]])
        if abs(np.linalg.det(M)) < 1e-6:
            continue
        mi = np.linalg.inv(M)
        a, b_ = mi[0] * pw
        d, e_ = mi[1] * ph
        cc = -(a * TL[0] + b_ * TL[1])
        ff = -(d * TL[0] + e_ * TL[1])
        minx = int(max(0, min(p[0] for p in sp) - 2))
        maxx = int(min(W, max(p[0] for p in sp) + 3))
        miny = int(max(0, min(p[1] for p in sp) - 2))
        maxy = int(min(H, max(p[1] for p in sp) + 3))
        if maxx <= minx or maxy <= miny:
            continue
        ow, oh = maxx - minx, maxy - miny
        ox = cc + a * minx + b_ * miny
        oy = ff + d * minx + e_ * miny
        layer = tex.transform((ow, oh), Image.AFFINE, (a, b_, ox, d, e_, oy), Image.NEAREST)
        # clip to the quad (the affine transform repeats edge pixels outside it)
        mask = Image.new("L", (ow, oh), 0)
        ImageDraw.Draw(mask).polygon([(p[0] - minx, p[1] - miny) for p in sp], fill=255)
        k = 0.55 + 0.5 * max(0.0, float(n @ L))
        arr = np.asarray(layer, dtype=np.float32).copy()
        arr[..., :3] = np.clip(arr[..., :3] * k, 0, 255)
        arr[..., 3] = arr[..., 3] * (np.asarray(mask, dtype=np.float32) / 255.0)
        canvas.alpha_composite(Image.fromarray(arr.astype(np.uint8), "RGBA"), (minx, miny))
    return canvas


def ortho(view_dir, up, scale, centre, size):
    """Orthographic camera looking along view_dir."""
    f = np.array(view_dir, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    W, H = size

    def project(pts, n):
        if n @ (-f) <= 0.01:
            return None, None, False
        v = pts - np.array(centre, float)
        sp = [(W / 2 + scale * float(p @ r), H / 2 - scale * float(p @ u)) for p in v]
        return sp, v @ f, True

    return project


def persp(fov, size, scale=1.0):
    """Camera at the origin looking down -z (first person)."""
    W, H = size
    foc = (H / 2) / math.tan(math.radians(fov) / 2)

    def project(pts, n):
        c = pts.mean(0)
        if n @ (-c) <= 0.0:
            return None, None, False
        if np.any(pts[:, 2] > -0.5):
            return None, None, False
        sp = [(W / 2 + foc * p[0] / -p[2], H / 2 - foc * p[1] / -p[2]) for p in pts]
        return sp, -pts[:, 2], True

    return project


def player_quads():
    """A blocky player (pixels, feet at y 0, facing -z, right hand on +x), arms hanging."""
    q = []
    q += box_quads((-4, 12, -2), (4, 24, 2), "#3a7bd5")       # shirt
    q += box_quads((4, 12, -2), (8, 24, 2), "#3a7bd5")        # right arm
    q += box_quads((4, 12, -2.01), (8, 15, 2.01), "#e0b48a")  # right hand
    q += box_quads((-8, 12, -2), (-4, 24, 2), "#3a7bd5")      # left arm
    q += box_quads((-8, 12, -2.01), (-4, 15, 2.01), "#e0b48a")
    q += box_quads((-4, 0, -2), (0, 12, 2), "#33456e")        # legs
    q += box_quads((0, 0, -2), (4, 12, 2), "#33456e")
    q += box_quads((-4, 24, -4), (4, 32, 4), "#e0b48a")       # head
    q += box_quads((-4, 28, -4.02), (4, 32, 4.02), "#5a3a1e")  # hair
    return q


def item_in_right_hand(disp):
    """Item display space -> player pixels (vanilla ItemInHandLayer: shoulder, rotate X -90, Y 180, translate
    (1, 2, -10) px). Item +x = player's right, +y = forward (-z), +z = up."""
    origin = np.array([6.0, 12.0, -2.0])

    def xf(pts):
        d = apply(disp, pts)
        return origin + np.stack([d[:, 0], d[:, 2], -d[:, 1]], 1)

    return xf


def item_first_person(disp):
    """Item display space -> camera space in pixels (applyItemArmTransform: (0.56, -0.52, -0.72) blocks)."""
    origin = np.array([0.56, -0.52, -0.72]) * 16

    def xf(pts):
        return origin + apply(disp, pts)

    return xf


def previews(models, out_dir, built):
    os.makedirs(out_dir, exist_ok=True)
    bg = (46, 54, 36, 255)
    cell = 220
    cols = len(models)
    sheet = Image.new("RGBA", (cell * cols, cell * 4), bg)
    for i, m in enumerate(models):
        atlas, els = built[m.name]
        # 1. upright model, front, like the picture
        qs = quads(els, atlas)
        pts = corners(els)
        ctr = (pts.min(0) + pts.max(0)) / 2
        img = draw(qs, (cell, cell), ortho((0.28, -0.12, -1.0), (0, 1, 0), cell / 30.0, ctr, (cell, cell)), (-0.3, 0.8, 0.6), (0, 0, 0, 0))
        sheet.alpha_composite(img, (i * cell, 0))
        # 2. inventory slot (16 px scaled up): GUI camera looks from +z
        slot = Image.new("RGBA", (cell, cell), (139, 139, 139, 255))
        ImageDraw.Draw(slot).rectangle([10, 10, cell - 11, cell - 11], fill=(55, 55, 55, 255))
        g = quads(els, atlas, lambda p, d=m.display["gui"]: apply(d, p))
        img = draw(g, (cell, cell), ortho((0, 0, -1.0), (0, 1, 0), (cell - 20) / 16.0, (0, 0, 0), (cell, cell)), (-0.35, 0.75, 0.6), (0, 0, 0, 0))
        slot.alpha_composite(img)
        sheet.alpha_composite(slot, (i * cell, cell))
        # 3. third person, right hand, seen from the front right
        q3 = player_quads() + quads(els, atlas, item_in_right_hand(m.display["thirdperson_righthand"]))
        img = draw(q3, (cell, cell), ortho((-0.75, -0.25, 0.62), (0, 1, 0), cell / 44.0, (2, 16, 0), (cell, cell)), (-0.2, 0.8, -0.6), (0, 0, 0, 0))
        sheet.alpha_composite(img, (i * cell, 2 * cell))
        # 4. first person, right hand
        fp = quads(els, atlas, item_first_person(m.display["firstperson_righthand"]))
        sky = Image.new("RGBA", (cell, int(cell * 0.75)), (120, 160, 215, 255))
        img = draw(fp, sky.size, persp(70, sky.size), (-0.3, 0.8, 0.5), (0, 0, 0, 0))
        sky.alpha_composite(img)
        ImageDraw.Draw(sky).line([(cell / 2 - 5, sky.height / 2), (cell / 2 + 5, sky.height / 2)], fill=(255, 255, 255, 255))
        ImageDraw.Draw(sky).line([(cell / 2, sky.height / 2 - 5), (cell / 2, sky.height / 2 + 5)], fill=(255, 255, 255, 255))
        sheet.alpha_composite(sky, (i * cell, 3 * cell + int(cell * 0.12)))
    path = os.path.join(out_dir, "tools.png")
    sheet.save(path)
    print("preview", path)
    return path


def main():
    args = sys.argv[1:]
    out = args.pop(0) if args and not args[0].startswith("--") else os.path.join(HERE, "..", "tools_overlay")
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
        built = {m.name: (m.atlas, m.els) for m in models}
        previews(models, prev, built)


if __name__ == "__main__":
    main()
