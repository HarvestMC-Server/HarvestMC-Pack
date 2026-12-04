"""Creator companions: little glowing friends that float by a content creator's shoulder, one per platform. Models
companion_<platform>, the face is -z (north), y=0 is the bottom.

    twitch     the black cube with the white chat-bubble face and a little tail
    discord    a blurple robot gamer: a dark visor with oval eyes, rounded ears, speaker pods, holding a game pad
    youtube    a red retro TV: its face on the screen, rabbit-ear antennas, holding a SUBSCRIBED button
    instagram  a selfie camera in sunset blocks, a white camera frame round its face, a like bubble off its corner
    tiktok     a black cube with glitch eyes split cyan and pink, the note on top and a note floating at its side

Each one carries its glow in the model: see-through shells in its platform's colours round its outline (add_glow), and
in game it is lit full-bright so it pops.
Discord, YouTube, Instagram and TikTok carry their light painted in (shaded(), "shade": false). Geometry and paint are
written here in code.

    python companions.py <out dir> [--previews <dir>]
"""
import json
import math
import os
import sys
import zlib

TOOLS = os.environ.get("HARVESTMC_TOOLS") or os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import lib  # noqa: E402

lib.DENSITY = 4  # quarter-unit texture pixels, so the logos stay crisp; the paint itself is in whole-unit blocks
from lib import Model, rgb, clamp  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

NS = "harvestmc"


# ---------------------------------------------------------------------------------------------------------------
# Painting. A Tex is a function fn(u, v, F) -> colour (or None for clear), where u, v are units from the face's
# top-left as you look at it and F knows the face, its size and where a point on it is in the model (F.world).
def C(h):
    return rgb(h) if isinstance(h, str) else tuple(h)


def mix(a, b, t):
    a, b = C(a), C(b)
    t = max(0.0, min(1.0, t))
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ramp(stops, t):
    t = max(0.0, min(1.0, t))
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            return mix(c0, c1, (t - t0) / (t1 - t0) if t1 > t0 else 0)
    return C(stops[-1][1])


def hn(*k):
    """Deterministic noise in [-1, 1]."""
    return (zlib.crc32(repr(k).encode()) & 0xFFFF) / 32767.5 - 1


class F:
    def __init__(self, face, a, b, w, h):
        self.face, self.a, self.b, self.w, self.h = face, a, b, w, h

    def world(self, u, v):
        (x0, y0, z0), (x1, y1, z1) = self.a, self.b
        return {
            "north": (x1 - u, y1 - v, z0), "south": (x0 + u, y1 - v, z1),
            "east": (x1, y1 - v, z1 - u), "west": (x0, y1 - v, z0 + u),
            "up": (x0 + u, y1, z0 + v), "down": (x0 + u, y0, z1 - v),
        }[self.face]


class Tex:
    def __init__(self, fn, noise=0.04, cell=1.0, seed=0):
        self.fn, self.noise, self.cell, self.seed = fn, noise, cell, seed

    def bind(self, face, a, b):
        def painter(ctx):
            fi = F(face, a, b, ctx.w, ctx.h)
            sx, sy = ctx.pw / ctx.w, ctx.ph / ctx.h
            img = Image.new("RGBA", (ctx.pw, ctx.ph), (0, 0, 0, 0))
            px = img.load()
            for y in range(ctx.ph):
                for x in range(ctx.pw):
                    u, v = (x + 0.5) / sx, (y + 0.5) / sy
                    c = self.fn(u, v, fi)
                    if c is None:
                        continue
                    k = 1.0
                    if self.noise:
                        cu = (math.floor(u / self.cell) + 0.5) * self.cell
                        cv = (math.floor(v / self.cell) + 0.5) * self.cell
                        wx, wy, wz = fi.world(cu, cv)
                        k += self.noise * hn(self.seed, face, round(wx, 2), round(wy, 2), round(wz, 2))
                    al = c[3] if len(c) > 3 else 255
                    px[x, y] = (clamp(c[0] * k), clamp(c[1] * k), clamp(c[2] * k), al)
            return img
        return painter


def flat(color, noise=0.04, cell=1.0, seed=0):
    c = C(color)
    return Tex(lambda u, v, f: c, noise, cell, seed)


def vnoise(x, y, z, scale, seed):
    """Smooth value noise in [0, 1] over the model, so patches run on across faces."""
    fx, fy, fz = x / scale, y / scale, z / scale
    ix, iy, iz = math.floor(fx), math.floor(fy), math.floor(fz)
    tx, ty, tz = fx - ix, fy - iy, fz - iz

    def g(i, j, k):
        return (hn(seed, i, j, k) + 1) / 2
    def lerp(a, b, t):
        return a + (b - a) * t
    c00 = lerp(g(ix, iy, iz), g(ix + 1, iy, iz), tx)
    c10 = lerp(g(ix, iy + 1, iz), g(ix + 1, iy + 1, iz), tx)
    c01 = lerp(g(ix, iy, iz + 1), g(ix + 1, iy, iz + 1), tx)
    c11 = lerp(g(ix, iy + 1, iz + 1), g(ix + 1, iy + 1, iz + 1), tx)
    return lerp(lerp(c00, c10, ty), lerp(c01, c11, ty), tz)


def patches(base, dark, light, scale=2.6, lo=0.34, hi=0.66, seed=0, noise=0.03):
    """Blocky patches of a darker and a lighter shade over a base colour, one per whole unit."""
    base, dark, light = C(base), C(dark), C(light)

    def fn(u, v, f):
        cu, cv = math.floor(u) + 0.5, math.floor(v) + 0.5
        x, y, z = f.world(min(cu, f.w - 0.01), min(cv, f.h - 0.01))
        n = vnoise(x, y, z, scale, seed)
        return dark if n < lo else light if n > hi else base
    return Tex(fn, noise, 1.0, seed)


def bm_get(rows, i, j):
    return 0 <= i < len(rows) and 0 <= j < len(rows[i]) and rows[i][j] not in ". "


def bitmap_rects(rows):
    """Filled cells of a bitmap ('#' etc. filled, '.' empty) as rectangles (j0, j1, i0, i1), rows merged when equal."""
    rects, active = [], {}
    for i, row in enumerate(list(rows) + [""]):
        runs, j = [], 0
        while j < len(row):
            if row[j] not in ". ":
                k = j
                while k < len(row) and row[k] not in ". ":
                    k += 1
                runs.append((j, k))
                j = k
            else:
                j += 1
        nxt = {}
        for r in runs:
            nxt[r] = active.get(r, i)
        for r, start in active.items():
            if r not in nxt:
                rects.append((r[0], r[1], start, i))
        active = nxt
    return rects


def extrude(m, rows, left, top, cell, z0, z1, mat, skip=("south",)):
    """Build a bitmap as boxes on the front (north) of the model: column 0 at x=left (the +x side, which is the left as
    you look at the face), row 0 at y=top, each cell `cell` units, from z0 (front) to z1."""
    for j0, j1, i0, i1 in bitmap_rects(rows):
        a = (left - j1 * cell, top - i1 * cell, z0)
        b = (left - j0 * cell, top - i0 * cell, z1)
        bx(m, a, b, mat, skip=skip)


def mask_rows(n_cols, n_rows, inside):
    """A bitmap from a test inside(cx, cy) on cell centres (in cells, from the top-left)."""
    return ["".join("#" if inside(j + 0.5, i + 0.5) else "." for j in range(n_cols)) for i in range(n_rows)]


def rounded(w, h, r):
    def inside(x, y):
        dx = max(r - x, 0, x - (w - r))
        dy = max(r - y, 0, y - (h - r))
        return dx * dx + dy * dy <= r * r + 1e-6
    return inside


def bx(m, a, b, mat, skip=("down",), rot=None):
    a, b = tuple(min(p, q) for p, q in zip(a, b)), tuple(max(p, q) for p, q in zip(a, b))
    if isinstance(mat, Tex):
        mat = {"all": mat}
    faces = {}
    for f in lib.FACES:
        t = mat.get(f) or (mat.get("sides") if f in ("north", "south", "east", "west") else mat.get("caps")) or mat.get("all")
        faces[f] = t.bind(f, a, b)
    return m.box(a, b, faces, rot=rot, skip=skip)


# ---------------------------------------------------------------------------------------------------------------
# The style of the user's reference sheet: flat colours with the shading in big hand-placed steps (no speckle), light
# tops, and a soft glow round the outside in the platform's colour (in game: the display's glowing outline).
def steps(colors, tfn, cell=1.0, jitter=0.0, seed=0, over=None):
    """Flat colours in steps: t = tfn(x, y, z, f) at each cell's centre picks colors[int(t * n)]; jitter nudges t per
    cell so the band edges step like placed pixels. over(u, v, f) paints details on top (None = no detail there)."""
    cols = [C(c) for c in colors]

    def fn(u, v, f):
        if over:
            c = over(u, v, f)
            if c is not None:
                return C(c)
        cu = min((math.floor(u / cell) + 0.5) * cell, f.w - 1e-3)
        cv = min((math.floor(v / cell) + 0.5) * cell, f.h - 1e-3)
        x, y, z = f.world(cu, cv)
        t = tfn(x, y, z, f) + jitter * hn(seed, f.face, round(x, 2), round(y, 2), round(z, 2))
        return cols[max(0, min(len(cols) - 1, int(t * len(cols))))]
    return Tex(fn, 0)


def solid(color, over=None):
    return steps([color], lambda x, y, z, f: 0, over=over)


def edge_dist(u, v, f):
    return min(u, v, f.w - u, f.h - v)


# A 3 x 5 pixel font for the sign.
FONT = {
    "S": ["###", "#..", "###", "..#", "###"], "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "B": ["##.", "#.#", "##.", "#.#", "##."], "C": ["###", "#..", "#..", "#..", "###"],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"], "I": ["###", ".#.", ".#.", ".#.", "###"],
    "E": ["###", "#..", "##.", "#..", "###"], "D": ["##.", "#.#", "#.#", "#.#", "##."],
}


def play(n):
    """A pixel play triangle n pixels tall (n odd): flat side on the left, the point on the right, clean 2-pixel steps."""
    return ["#" * (1 + 2 * min(i, n - 1 - i)) + "." * (n - 1 - 2 * min(i, n - 1 - i)) for i in range(n)]


def text_rows(word):
    rows = ["", "", "", "", ""]
    for k, ch in enumerate(word):
        for i in range(5):
            rows[i] += ("." if k else "") + FONT[ch][i]
    return rows


# ---------------------------------------------------------------------------------------------------------------
# Twitch: a black cube whose whole front is the white chat bubble (stepped corner bottom right, the tail hanging below
# on the left), two tall eye slots high up.
def twitch():
    m = Model("companion_twitch", 11)
    SIDE = ["#303037", "#26262c", "#1d1d22", "#151518"]
    TOP = ["#3b3b43", "#323239", "#2a2a30"]

    def side_t(x, y, z, f):
        back = {"east": (z + 5) / 10, "west": (5 - z) / 10, "south": 0.8, "north": (5 - x) / 10}.get(f.face, 0.5)
        return 0.5 * (12 - y) / 10 + 0.5 * back

    def bubble(u, v, f):
        if f.face != "north":
            return None
        if (u >= 9.0 and v >= 8.0) or (u >= 8.0 and v >= 9.0):
            return None                                   # the stepped corner
        if (3.0 <= u < 4.25 or 6.5 <= u < 7.75) and 1.75 <= v < 5.0:
            return "#141417"                              # eye slots
        if v >= 6.75:
            return "#e8e8ee" if v < 7.0 else "#f0f0f4"    # the fold and the lower lip of the bubble
        return "#fbfbfd"
    bx(m, (-5, 2, -5), (5, 12, 5), {"up": steps(TOP, lambda x, y, z, f: 0.6 * (z + 5) / 10 + 0.4 * (x + 5) / 10, 2, 0.2, 2),
                                   "all": steps(SIDE, side_t, 2, 0.22, 3, over=bubble)}, skip=())
    # the tail: two solid white blocks stepping down from the bubble's bottom left (straight left side, one step on the
    # right), flush with the face and a block deep, so it reads as a flat piece of the logo from every side
    tail = {"north": solid("#f6f6f9"), "south": solid("#d6d6dc"), "down": solid("#c4c4cc"), "up": solid("#ffffff"),
            "sides": solid("#e2e2e8")}
    bx(m, (1.25, 1, -5), (3.25, 2, -4), tail, skip=("up",))
    bx(m, (2.25, 0, -5), (3.25, 1, -4), tail, skip=("up",))
    return m


# ---------------------------------------------------------------------------------------------------------------
# Painted light. Discord, Instagram and TikTok are drawn without the game's own face shading ("shade": false on every
# element), and the light is painted in instead: each face is mixed toward a coloured shadow (blue for the robot,
# purple for the camera, near-black for TikTok), so the sides stay bright and tinted like the reference art rather
# than going grey.
SHADE_AMT = {"up": 0.0, "north": 0.04, "west": 0.12, "east": 0.2, "south": 0.26, "down": 0.45}


def shaded(tex, shadow, amt=SHADE_AMT):
    sh = C(shadow)

    def fn(u, v, f):
        c = tex.fn(u, v, f)
        if c is None:
            return None
        t = amt[f.face]
        return tuple(round(c[i] + (sh[i] - c[i]) * t) for i in range(3)) + tuple(c[3:4])
    return Tex(fn, 0)


def paint(fn, shadow):
    """A painter from fn(u, v, f) -> colour, with the painted light."""
    return shaded(Tex(lambda u, v, f: (lambda c: None if c is None else C(c))(fn(u, v, f)), 0), shadow)


# ---------------------------------------------------------------------------------------------------------------
# Small pixel helpers for the redesigned three.
def rounded_in(u, v, u0, v0, u1, v1, r):
    """Whether quarter pixel (u, v) is inside the rounded rectangle u0..u1, v0..v1 with corner radius r."""
    cu, cv = (math.floor(u * 4) + 0.5) / 4, (math.floor(v * 4) + 0.5) / 4
    if not (u0 <= cu < u1 and v0 <= cv < v1):
        return False
    du = max(u0 + r - cu, 0, cu - (u1 - r))
    dv = max(v0 + r - cv, 0, cv - (v1 - r))
    return du * du + dv * dv <= r * r + 1e-6


def art_at(art, u, v, left, top):
    """The character of pixel art (quarter pixels) placed with its top-left at quarter pixel (left, top), or '.'."""
    i, j = math.floor(v * 4) - top, math.floor(u * 4) - left
    if 0 <= i < len(art) and 0 <= j < len(art[0]):
        return art[i][j]
    return "."


# ---------------------------------------------------------------------------------------------------------------
# Discord: a blurple robot gamer. A raised dark visor with two glowing white oval eyes (the eyes of the Discord mark),
# little pink cheek lights and Discord's green "online" badge on its corner; bevelled edges; two-step rounded ears on
# top like the mark's top corners, with a bolted hatch between them; round speaker pods on its sides; stubby arms
# holding a little game pad (its two grips like the mark's bottom lobes); a back panel with the three status lights
# (online, idle, do not disturb); grip feet.
def discord():
    m = Model("companion_discord", 12)
    m.flat = True
    SH = "#262a7a"
    B, LIGHT, LIGHTER, DARK, DEEP, GLASS = "#5865f2", "#7983f5", "#8a93f8", "#4752c4", "#3c45b8", "#1e2030"
    EYE = [".###.", "#####", "#####", "#####", "#####", "#####", ".#cc."]       # c = a soft lilac shade

    def body(u, v, f):
        if f.face == "up":
            x, y, z = f.world(u, v)
            if min(u, v, f.w - u, f.h - v) < 0.5:
                return LIGHTER
            if abs(x) < 1.75 and abs(z) < 1.75:      # the hatch, with a bolt in each corner
                if abs(x) >= 1.0 and abs(z) >= 1.0:
                    return "#b3b9ff"
                if abs(x) >= 1.5 or abs(z) >= 1.5:
                    return "#6570f3"
                return "#6f7af4"
            return LIGHT
        if f.face == "south":
            if 1.5 <= u < 8.5 and 1.5 <= v < 8.0:
                if min(u - 1.5, 8.5 - u, v - 1.5, 8.0 - v) < 0.25:
                    return DEEP
                for k, c in enumerate(("#23a55a", "#f0b232", "#f23f43")):
                    if 2.5 + k * 1.5 <= u < 3.25 + k * 1.5 and 2.5 <= v < 3.25:
                        return c                        # online, idle, do not disturb
                if 3.0 <= u < 7.0 and (4.5 <= v < 4.75 or 5.5 <= v < 5.75 or 6.5 <= v < 6.75):
                    return DEEP                         # vents
                return "#5260ee"
        if v < 0.5:
            return "#7a85f7"                            # lit top edge
        if f.face != "down" and (u < 0.5 or u >= f.w - 0.5):
            return "#6570f3"                            # bevelled side edges
        if f.face != "down" and v >= f.h - 0.5:
            return DARK
        return B
    bx(m, (-5, 2, -5), (5, 12, 5), paint(body, SH), skip=())

    # the visor, standing 0.5 out of the face: x -4..4, y 4.5..9.5
    visor = mask_rows(32, 20, lambda cx, cy: rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0, 0, 8, 5, 1.25))

    def glass(u, v, f):
        x, y, z = f.world(u, v)
        if f.face != "north":
            return DEEP
        vu, vv = 4 - x, 9.5 - y
        if not rounded_in(vu, vv, 0.25, 0.25, 7.75, 4.75, 1.0):
            return LIGHT                                # the rim
        for left in (8, 19):
            c = art_at(EYE, vu, vv, left, 5)
            if c == "#":
                return "#ffffff"
            if c == "c":
                return "#c9ceff"
        if (1.25 <= vu < 2.0 or 6.0 <= vu < 6.75) and 3.25 <= vv < 3.5:
            return "#ff7ac8"                            # cheek lights
        if 0.75 <= vu < 1.5 and 0.5 <= vv < 0.75 or 0.5 <= vu < 0.75 and 0.75 <= vv < 1.25:
            return "#3a3e66"                            # a glint on the glass
        return GLASS
    extrude(m, visor, 4, 9.5, 0.25, -5.5, -5, paint(glass, SH), skip=("south",))

    def badge(u, v, f):
        if f.face == "north":
            if min(u, v, f.w - u, f.h - v) < 0.25:
                return GLASS
            return "#7dffa8" if (u < 0.75 and v < 0.75) else "#23a55a"
        return GLASS
    bx(m, (-4.75, 4.0, -5.75), (-3.0, 5.75, -5.25), paint(badge, SH), skip=())

    for s in (1, -1):
        # ears: a blurple base with a lighter rounded cap
        bx(m, (s * 2.0, 12, -1.75), (s * 4.5, 13, 1.75), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=("down",))
        bx(m, (s * 2.5, 13, -1.25), (s * 4.0, 13.75, 1.25), paint(lambda u, v, f: "#a5adff" if f.face == "up" else LIGHTER, SH), skip=("down",))

        # speaker pods on the sides
        def pod(u, v, f):
            if f.face in ("east", "west"):
                if min(u, v, f.w - u, f.h - v) < 0.5:
                    return "#5560e6"
                for cu in (1.75, 2.5, 3.25):
                    for cv in (1.75, 2.5, 3.25):
                        if abs(u - cu) < 0.25 and abs(v - cv) < 0.25:
                            return "#2f3796"
                return DARK
            return "#5560e6" if f.face == "up" else DARK
        bx(m, (s * 5, 5.0, -2.5), (s * 5.75, 10.0, 2.5), paint(pod, SH), skip=())

        # arms reaching round to the front, white mitts on the pad
        bx(m, (s * 5, 3.0, -4.5), (s * 6.25, 4.5, -1.5), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=())
        bx(m, (s * 4.0, 2.5, -6.25), (s * 6.25, 4.0, -4.5), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=())
        bx(m, (s * 2.5, 2.25, -6.75), (s * 4.0, 4.0, -5.0), paint(lambda u, v, f: "#ffffff" if f.face == "up" else "#eef0ff", SH), skip=())

        # grip feet
        bx(m, (s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5), paint(lambda u, v, f: B if f.face == "up" else DARK, SH), skip=())

    # the game pad: a dark bar with a white d-pad on the left and buttons on the right, two grips underneath
    def pad(u, v, f):
        x, y, z = f.world(u, v)
        if f.face == "up":
            return "#3a3c43"
        if f.face == "north":
            if (1.5 <= x < 2.0 and 2.5 <= y < 3.5) or (1.25 <= x < 2.25 and 2.75 <= y < 3.25):   # a d-pad
                return "#ffffff"
            for bxx, byy, c in ((-1.5, 3.25, "#5865f2"), (-2.0, 2.75, "#eb459e")):
                if bxx <= x < bxx + 0.5 and byy <= y < byy + 0.5:
                    return c
            if -0.5 <= x < 0.5 and 3.0 <= y < 3.25:
                return "#4e5058"
        return "#2b2d31"
    bx(m, (-2.75, 2.25, -7.0), (2.75, 3.75, -5.25), paint(pad, SH), skip=())
    for s in (1, -1):
        bx(m, (s * 1.0, 1.25, -6.75), (s * 2.75, 2.25, -5.5), paint(lambda u, v, f: "#2b2d31", SH), skip=("up",))
    return m


# ---------------------------------------------------------------------------------------------------------------
# TikTok: a black cube with big white eyes split cyan and pink like the logo, the note logo on top, a chunky 3D music
# note floating at its left side (with its cyan and pink copies behind), and one cyan foot and one pink foot.
def _note():
    rows = []
    for i in range(20):
        r = ""
        for j in range(15):
            x, y = j + 0.5, i + 0.5
            stem = 8 <= j <= 10 and i <= 16
            head = 1.9 <= math.hypot(x - 6.2, y - 15.6) <= 4.7 and j <= 10
            fd = math.hypot(x - 8.0, y - 8.6)
            flag = j >= 11 and y <= 8.6 and 5.0 <= fd <= 8.0 and not (y > 6.0 and x > 14.0)
            r += "#" if (stem or head or flag) else "."
        rows.append(r)
    return rows


NOTE = _note()


def tiktok():
    m = Model("companion_tiktok", 13)
    m.flat = True
    SH = "#0c0c12"
    EYES = ((1.25, 4.0), (6.0, 8.75))                # u ranges on the front; v 3.5..6.5

    def in_eye(pu, pv):
        u, v = (pu + 0.5) / 4, (pv + 0.5) / 4
        return any(u0 <= u < u1 for u0, u1 in EYES) and 3.5 <= v < 6.5

    def body(u, v, f):
        pu, pv = math.floor(u * 4), math.floor(v * 4)
        if f.face == "north":
            if in_eye(pu, pv):
                uu, vv = (pu + 0.5) / 4, (pv + 0.5) / 4
                u0 = next(a for a, b in EYES if a <= uu < b)
                return "#cdf6fb" if (vv >= 6.0 or uu < u0 + 0.5) else "#ffffff"
            if in_eye(pu + 1, pv + 1):
                return "#25f4ee"
            if in_eye(pu - 1, pv - 1):
                return "#fe2c55"
            return "#2c2c35" if v < 2.0 else "#25252c"
        if f.face == "up":
            j, i = (39 - pu) - 12, (39 - pv) - 10       # the note, upright as you face the front
            if bm_get(NOTE, i, j):
                return "#ffffff"
            if bm_get(NOTE, i - 1, j - 1):
                return "#fe2c55"
            if bm_get(NOTE, i + 1, j + 1):
                return "#25f4ee"
            return "#3a3a44" if min(u, v, f.w - u, f.h - v) < 0.5 else "#303039"
        if v < 0.5:
            return "#2f2f38"
        return "#25252c" if v < 6 else "#1f1f25"
    bx(m, (-5, 2, -5), (5, 12, 5), paint(body, SH), skip=())

    bx(m, (1.0, 0.5, -3.5), (3.75, 2, 0.5), paint(lambda u, v, f: "#7ffaf6" if f.face == "up" else "#25f4ee", SH), skip=())
    bx(m, (-3.75, 0.5, -3.5), (-1.0, 2, 0.5), paint(lambda u, v, f: "#ff7d97" if f.face == "up" else "#fe2c55", SH), skip=())

    # the floating note at its right side: white in front, cyan peeking out up-left behind it, pink down-right
    NOTE3 = ["...##..", "...###.", "...#.##", "...#..#", "...#...", ".###...", "####...", ".##...."]
    for dx, dy, z0, z1, c, top in ((0, 0, -1.0, -0.5, "#ffffff", "#ffffff"),
                                   (0.25, 0.25, -0.5, -0.25, "#25f4ee", "#7ffaf6"),
                                   (-0.25, -0.25, -0.25, 0.0, "#fe2c55", "#ff7d97")):
        extrude(m, NOTE3, 9.75 + dx, 10.0 + dy, 0.5, z0 - 1.5, z1 - 1.5,
                paint(lambda u, v, f, c=c, top=top: top if f.face == "up" else c, SH), skip=())
    return m
# ---------------------------------------------------------------------------------------------------------------
# YouTube: a red retro TV buddy. A raised dark screen in a white bezel shows its face (tall white eyes, pink blush) and
# a red progress bar with its playhead; two dials on one side, speaker grilles; rabbit-ear antennas with red tips on
# top; stubby arms holding up a big SUBSCRIBED button; a red SUBSCRIBE button and a bell on its back; little feet.
def youtube():
    m = Model("companion_youtube", 14)
    m.flat = True
    SH = "#5a0012"
    B, LIGHT, LIGHTER, DARK, DEEP = "#ff2b3a", "#ff5a64", "#ff7c84", "#d9142a", "#b10e22"
    EYE = [".##.", "####", "####", "####", "####", "####", "####", ".##."]                 # 1 x 2
    BELL = ["....#....", "...###...", "..#####..", "..#####..", "..#####..", ".#######.", "#########", ".........", "...###..."]
    WORD = text_rows("SUBSCRIBE")

    def body(u, v, f):
        if f.face == "up":
            if min(u, v, f.w - u, f.h - v) < 0.5:
                return LIGHTER
            x, y, z = f.world(u, v)
            if z > 2.0 and abs(x) < 3.0 and math.floor((z - 2.0) * 4) % 3 == 1:
                return DARK                             # vents on top, near the back
            return LIGHT
        if f.face == "south":
            c = art_at(BELL, u, v, 15, 5)
            if c == "#":
                return "#ffffff"
            if 0.25 <= u < 9.75 and 5.75 <= v < 8.0:
                if art_at(WORD, u, v, 3, 25) == "#":
                    return "#ffffff"
                return "#cc0a1e" if min(u - 0.25, 9.75 - u, v - 5.75, 8.0 - v) >= 0.25 else DEEP
        if f.face in ("east", "west"):
            back = u < 4.0 if f.face == "east" else u >= 6.0
            lo, hi = (0.75, 4.0) if f.face == "east" else (6.0, 9.25)
            if back and lo <= u < hi and 2.0 <= v < 7.0 and math.floor(v * 4) % 3 == 1:
                return DEEP                             # a speaker grille
        if v < 0.5:
            return "#ff6a73"                            # lit top edge
        if f.face != "down" and (u < 0.5 or u >= f.w - 0.5):
            return "#ff4250"                            # bevelled side edges
        if f.face != "down" and v >= f.h - 0.5:
            return DARK
        return B
    bx(m, (-5, 2, -5), (5, 11.5, 5), paint(body, SH), skip=())

    # the screen in its bezel, standing 0.5 out of the front: x -4.25..4.25, y 5..10.75
    SW, SHT = 8.5, 5.75
    screen = mask_rows(34, 23, lambda cx, cy: rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0, 0, SW, SHT, 1.0))

    def tv(u, v, f):
        x, y, z = f.world(u, v)
        if f.face != "north":
            return "#d8d8de" if f.face != "up" else "#ffffff"
        su, sv = 4.25 - x, 10.75 - y
        if not rounded_in(su, sv, 0.5, 0.5, SW - 0.5, SHT - 0.5, 0.75):
            return "#f4f4f6" if sv < SHT - 0.5 else "#dcdce2"   # the white bezel, a touch darker along the bottom
        for left in (10, 20):
            if art_at(EYE, su, sv, left, 6) == "#":
                return "#ffffff"
        if (1.5 <= su < 2.25 or 6.25 <= su < 7.0) and 3.25 <= sv < 3.5:
            return "#ff7aa8"                            # blush
        if 4.75 <= su < 5.5 and 4.25 <= sv < 5.0:
            return "#ff3344"                            # the playhead
        if 4.5 <= sv < 4.75 and 1.0 <= su < 7.5:
            return "#ff0033" if su < 5.0 else "#5c5c66"  # watched / still to watch
        if 6.75 <= su < 7.5 and 0.75 <= sv < 1.0 or 7.25 <= su < 7.5 and 1.0 <= sv < 1.5:
            return "#3a3a44"                            # a glint on the glass
        return "#1c1c22"
    extrude(m, screen, 4.25, 10.75, 0.25, -5.5, -5, paint(tv, SH), skip=("south",))

    # two dials on its left side
    def dial(u, v, f):
        if f.face == "east":
            if 0.5 <= u < 1.0 and v < 0.75:
                return B                                # the marker
            return "#ffffff" if min(u, v, f.w - u, f.h - v) >= 0.25 else "#dcdce2"
        return "#c9c9d0"
    for y0 in (5.5, 8.0):
        bx(m, (5, y0, -3.75), (5.75, y0 + 1.5, -2.25), paint(dial, SH), skip=("west",))

    # rabbit-ear antennas with red tips, from a little base on top
    bx(m, (-1, 11.5, -0.75), (1, 12.25, 0.75), paint(lambda u, v, f: "#3a3a42" if f.face != "up" else "#4a4a54", SH), skip=("down",))
    for s in (1, -1):
        rot = ("z", s * 22.5, (s * 0.5, 12.25, 0))
        bx(m, (s * 0.25, 12.25, -0.25), (s * 0.75, 16.0, 0.25), paint(lambda u, v, f: "#3a3a42", SH), skip=("down",), rot=rot)
        bx(m, (s * 0.0, 16.0, -0.5), (s * 1.0, 17.0, 0.5), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=(), rot=rot)

    # arms round to the front, white mitts holding up the SUBSCRIBED button by its ends
    for s in (1, -1):
        bx(m, (s * 5, 2.75, -4.5), (s * 6.25, 4.25, -1.5), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=())
        bx(m, (s * 5.25, 2.5, -6.25), (s * 6.5, 4.0, -4.5), paint(lambda u, v, f: LIGHT if f.face == "up" else B, SH), skip=())
        bx(m, (s * 5.25, 2.0, -7.5), (s * 6.75, 4.25, -6.25), paint(lambda u, v, f: "#ffffff" if f.face == "up" else "#f0f0f4", SH), skip=())
        bx(m, (s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5), paint(lambda u, v, f: "#3a3a42" if f.face == "up" else "#2b2b31", SH), skip=())

    # the SUBSCRIBED button: a red pill with a white rim and white letters, lit along the top, a darker lip below
    BW, BH = 11.5, 2.5
    pill = mask_rows(46, 10, lambda cx, cy: rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0, 0, BW, BH, 1.0))
    SUBD = text_rows("SUBSCRIBED")

    def button(u, v, f):
        x, y, z = f.world(u, v)
        if f.face == "up":
            return "#ff6a80"
        if f.face != "north":
            return "#c4002a"
        pu, pv = 5.75 - x, 3.75 - y
        if not rounded_in(pu, pv, 0.25, 0.25, BW - 0.25, BH - 0.25, 0.75):
            return "#ffffff"
        if art_at(SUBD, pu, pv, 4, 2) == "#":
            return "#ffffff"
        if pv >= BH - 0.5:
            return "#d6002c"
        if pv < 0.5:
            return "#ff3d5e"
        return "#ff0033"
    extrude(m, pill, 5.75, 3.75, 0.25, -7.25, -6.5, paint(button, SH), skip=())
    return m


# ---------------------------------------------------------------------------------------------------------------
# Instagram: a selfie camera. A cube in chunky sunset blocks; its face sits inside the white camera frame (tall eyes
# with a glint, pink cheeks), the frame's dot is a little flash, a red like-notification bubble with a white heart
# pops off its top corner, and it stands on orange feet.
INSTA = ["#ffc23a", "#ffa722", "#f68b20", "#f25e4e", "#ed2f5f", "#ef297a", "#e35daa", "#9a62c8"]


def instagram():
    m = Model("companion_instagram", 15)
    m.flat = True
    SH = "#7a2f7e"
    cols = [C(c) for c in INSTA]
    EYE = ["W##.", "####", "####", "####", "####", "####", "####", "####", ".##."]   # W = glint

    def band(x, y, z, f):
        if f.face == "up":
            return 0.62 + 0.19 * (5 - z) / 10 + 0.19 * (x + 5) / 10
        return 0.8 * (y - 2) / 10 + 0.1 * (5 - z) / 10 + 0.1 * (x + 5) / 10

    def body(u, v, f):
        if f.face == "north":
            for left in (12, 24):
                c = art_at(EYE, u, v, left, 15)
                if c == "#":
                    return "#3a1534"
                if c == "W":
                    return "#ffffff"
            for left in (7, 29):
                if art_at([".####.", "######"], u, v, left, 25) == "#":
                    return "#ffd3e6"
        cu = min((math.floor(u / 2) + 0.5) * 2, f.w - 1e-3)
        cv = min((math.floor(v / 2) + 0.5) * 2, f.h - 1e-3)
        x, y, z = f.world(cu, cv)
        c = cols[max(0, min(len(cols) - 1, int(band(x, y, z, f) * len(cols))))]
        if f.face != "north" and hn(15, f.face, round(x, 2), round(y, 2), round(z, 2)) > 0.62:
            c = mix(c, "#ffffff", 0.16)
        return c
    bx(m, (-5, 2, -5), (5, 12, 5), paint(body, SH), skip=())

    # the white camera frame standing out of the front, rounded, 0.75 thick
    frame = mask_rows(36, 36, lambda cx, cy: rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0, 0, 9, 9, 2.25)
                      and not rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0.75, 0.75, 8.25, 8.25, 1.5))

    def white(u, v, f):
        return "#ffffff" if f.face in ("north", "up") else "#efe6f2"
    extrude(m, frame, 4.5, 11.5, 0.25, -5.5, -5, paint(white, SH), skip=("south",))

    def flash(u, v, f):
        if f.face == "north":
            return "#fff6b8" if 0.25 <= u < f.w - 0.25 and 0.25 <= v < f.h - 0.25 else "#ffffff"
        return "#ffffff" if f.face == "up" else "#efe6f2"
    bx(m, (-3.5, 9.25, -5.75), (-2.5, 10.25, -5.0), paint(flash, SH), skip=("south",))

    # the like bubble: a red rounded bubble with a little tail, a white heart on it
    BUB = 18                                         # quarter units, 4.5 square
    bubble = mask_rows(BUB, BUB + 3, lambda cx, cy: rounded_in((cx + 0.5) / 4, (cy + 0.5) / 4, 0, 0, 4.5, 4.5, 1.25)
                       or (cy >= BUB and BUB - 6 + (cy - BUB) <= cx < BUB - 3))
    HEART = [".##.##.", "#######", "#######", "#######", ".#####.", "..###..", "...#..."]

    def red(u, v, f):
        x, y, z = f.world(u, v)
        if f.face == "north":
            if art_at(HEART, 9.0 - x, 15.75 - y, 5, 5) == "#":
                return "#ffffff"
            return "#ff3b5c"
        return "#ff6b84" if f.face == "up" else "#d81f43"
    extrude(m, bubble, 9.0, 15.75, 0.25, -4.25, -3.5, paint(red, SH), skip=())

    for s in (1, -1):
        bx(m, (s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5),
           paint(lambda u, v, f: "#ffcf4a" if f.face == "up" else "#ffa722", SH), skip=())
    return m



MODELS = [twitch, discord, youtube, instagram, tiktok]
LABELS = {"companion_twitch": "TWITCH", "companion_discord": "DISCORD", "companion_youtube": "YOUTUBE",
          "companion_instagram": "INSTAGRAM", "companion_tiktok": "TIKTOK"}
# The glow round each one, in its platform's colours from the bottom of the glow to the top (one colour = all one
# colour): Twitch purple, Discord blurple, YouTube red, Instagram's sunset (orange low, purple high) and TikTok's cyan,
# white and pink.
GLOW = {"companion_twitch": ["#9146ff", "#a970ff"],
        "companion_discord": ["#6f7bff", "#9aa4ff"],
        "companion_youtube": ["#ff0022", "#ff2a44"],
        "companion_instagram": ["#ffb13b", "#fa7e1e", "#e1306c", "#c13584", "#833ab4"],
        "companion_tiktok": ["#fe2c55", "#ffffff", "#25f4ee"]}


# ---------------------------------------------------------------------------------------------------------------
# The glow, built into the model (the game's own glowing outline is off): see-through shells in the platform's colour
# round the parts that make its outline, like the coloured border round each one on the reference sheet. Each shell is
# an "inverted hull": six planes round a part, each showing only its inward face, so from any side you see the planes
# behind the part and never the ones in front; past the part's edge they make a ring. Three nested shells (GLOW_LAYERS)
# fade it out in one-pixel steps: strongest (and whitest) close in, faint at the edge. Only the body and the parts that
# stick well out of it get a shell (ears, antennas, feet, the tail, the like bubble, the note); bits that hug the body
# or sit in front of the face would lay their ring over it as a haze. k shrinks the shells for small parts. Planes
# that sit wholly inside the body can never be seen and are left out.
GLOW_LAYERS = ((0.125, 200, 0.55), (0.25, 160, 0.2), (0.5, 128, 0.0), (0.75, 98, 0.0), (1.0, 72, 0.0),
               (1.25, 50, 0.0), (1.5, 33, 0.0), (1.75, 20, 0.0))   # margin, alpha, toward white


def g(a, b, rot=None, k=1.0):
    return {"a": a, "b": b, "rot": rot, "k": k}


def _glow_parts():
    parts = {
        # the tail's shells reach as far as the body's, so the body's never hang in front of it
        "companion_twitch": [g((-5, 2, -5), (5, 12, 5)), g((1.25, 1, -5), (3.25, 2, -4)), g((2.25, 0, -5), (3.25, 1, -4))],
        "companion_discord": [g((-5, 2, -5), (5, 12, 5))],
        "companion_youtube": [g((-5, 2, -5), (5, 11.5, 5))],
        "companion_instagram": [g((-5, 2, -5), (5, 12, 5)),
                                # the like bubble as a plus (its rounded corners) and its little tail
                                g((4.5, 12.5, -4.25), (9.0, 14.5, -3.5), k=0.5), g((5.75, 11.25, -4.25), (7.75, 15.75, -3.5), k=0.5),
                                g((5.25, 10.5, -4.25), (6.0, 11.25, -3.5), k=0.4)],
        "companion_tiktok": [g((-5, 2, -5), (5, 12, 5)), g((1.0, 0.5, -3.5), (3.75, 2, 0.5), k=0.5),
                             g((-3.75, 0.5, -3.5), (-1.0, 2, 0.5), k=0.5),
                             # the floating note: its stem, flag and head
                             g((7.75, 6.5, -2.5), (8.25, 10.0, -1.5), k=0.5), g((6.25, 8.0, -2.5), (7.75, 10.0, -1.5), k=0.5),
                             g((7.75, 6.0, -2.5), (9.75, 7.5, -1.5), k=0.5)],
    }
    for s in (1, -1):
        parts["companion_discord"] += [
            g((s * 2.0, 12, -1.75), (s * 4.5, 13, 1.75), k=0.5), g((s * 2.5, 13, -1.25), (s * 4.0, 13.75, 1.25), k=0.5),
            g((s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5), k=0.5)]
        rot = ("z", s * 22.5, (s * 0.5, 12.25, 0))
        parts["companion_youtube"] += [
            g((s * 0.25, 12.25, -0.25), (s * 0.75, 16.0, 0.25), rot, k=0.5), g((s * 0.0, 16.0, -0.5), (s * 1.0, 17.0, 0.5), rot, k=0.5),
            g((s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5), k=0.5)]
        parts["companion_instagram"] += [g((s * 1.0, 0.5, -3.5), (s * 3.75, 2, 0.5), k=0.5)]
    return parts


GLOW_PARTS = _glow_parts()


def _free_blocks(atlas, n, size=6):
    """Top-left corners of n fully clear size x size blocks of the atlas, or None."""
    import numpy as np
    a = np.asarray(atlas.split()[3])
    out = []
    for y in range(0, atlas.height - size + 1, size):
        for x in range(0, atlas.width - size + 1, size):
            if not a[y:y + size, x:x + size].any():
                out.append((x, y))
                if len(out) == n:
                    return out
    return None


def _free_rect(atlas, w, h):
    """The top-left corner of a fully clear w x h area of the atlas (on a 2-pixel grid), or None."""
    import numpy as np
    a = np.asarray(atlas.split()[3])
    for y in range(0, atlas.height - h + 1, 2):
        for x in range(0, atlas.width - w + 1, 2):
            if not a[y:y + h, x:x + w].any():
                return x, y
    return None


GLOW_ROWS = 32                                         # gradient rows in each strip (2 rows of padding above and below)


def add_glow(m, stops):
    parts = GLOW_PARTS.get(m.name)
    if not parts:
        return
    sw, sh = 6, GLOW_ROWS + 4
    spot = _free_rect(m.atlas, sw * len(GLOW_LAYERS), sh)
    while spot is None:                                # no room: double the atlas (the old one stays top left)
        big = Image.new("RGBA", (m.atlas.width * 2, m.atlas.height * 2), (0, 0, 0, 0))
        big.paste(m.atlas, (0, 0))
        m.atlas = big
        for e in m.els:
            for fc in e["faces"].values():
                fc["uv"] = [round(v / 2, 5) for v in fc["uv"]]
        spot = _free_rect(m.atlas, sw * len(GLOW_LAYERS), sh)
    W = m.atlas.width
    # the glow's height range, so the strip's top row is its top and its last row its bottom
    out = max(l[0] for l in GLOW_LAYERS)
    ylo = min(min(p["a"][1], p["b"][1]) - out * p["k"] for p in parts)
    yhi = max(max(p["a"][1], p["b"][1]) + out * p["k"] for p in parts)
    sx, sy = spot
    strips = []
    for i, (margin, alpha, white) in enumerate(GLOW_LAYERS):
        x = sx + i * sw
        for r in range(sh):
            t = 1.0 - min(max(r - 2, 0), GLOW_ROWS - 1) / (GLOW_ROWS - 1)   # 1 at the top row, 0 at the bottom
            even = [(k / max(1, len(stops) - 1), c_) for k, c_ in enumerate(stops)]
            c = mix(ramp(even, t) if len(stops) > 1 else C(stops[0]), "#ffffff", white)
            for j in range(sw):
                m.atlas.putpixel((x + j, sy + r), tuple(c[:3]) + (alpha,))
        strips.append(x)

    def v_at(y):
        """The atlas row (in model uv units) showing height y of the glow."""
        t = (yhi - y) / (yhi - ylo)
        return (sy + 2 + min(max(t, 0.0), 1.0) * (GLOW_ROWS - 1) + 0.5) / W * 16

    (ba, bb) = parts[0]["a"], parts[0]["b"]
    body = [min(ba[0], bb[0]) + 8, min(ba[1], bb[1]), min(ba[2], bb[2]) + 8, max(ba[0], bb[0]) + 8, max(ba[1], bb[1]), max(ba[2], bb[2]) + 8]

    def hidden(f, t):
        return all(body[i] + 0.01 < min(f[i], t[i]) and max(f[i], t[i]) < body[i + 3] - 0.01 for i in range(3))

    # The shells of one layer are merged into one: a plane inside another part's shell (or lying on the same plane as
    # an earlier part's) is cut away there, so feet, tails and ears get a clean ring and no shell slices through them.
    # face: (axis it faces along, which end of the box it's on, the two axes it spans)
    FACES = {"north": (2, 1, (0, 1)), "south": (2, 0, (0, 1)), "east": (0, 0, (1, 2)), "west": (0, 1, (1, 2)),
             "up": (1, 0, (0, 2)), "down": (1, 1, (0, 2))}
    for (margin, alpha, white), strip in zip(GLOW_LAYERS, strips):
        u0, u1 = round((strip + 2) / W * 16, 5), round((strip + 4) / W * 16, 5)
        boxes = []
        for p in parts:
            (ax, ay, az), (bx_, by, bz) = p["a"], p["b"]
            d = margin * p["k"]
            boxes.append(((min(ax, bx_) - d + 8, max(ax, bx_) + d + 8), (min(ay, by) - d, max(ay, by) + d),
                          (min(az, bz) - d + 8, max(az, bz) + d + 8)))
        for i, (p, box) in enumerate(zip(parts, boxes)):
            for face, (axis, end, (pa, pb)) in FACES.items():
                c = box[axis][end]
                rects = [(box[pa][0], box[pa][1], box[pb][0], box[pb][1])]
                for j, (q, other) in enumerate(zip(parts, boxes)):
                    if j == i or q["rot"] != p["rot"]:
                        continue
                    lo, hi = other[axis]
                    if lo + 1e-4 < c < hi - 1e-4 or (j < i and abs(c - other[axis][end]) < 1e-4):
                        cut = (other[pa][0], other[pa][1], other[pb][0], other[pb][1])
                        rects = [piece for r in rects for piece in _sub_rect(r, cut)]
                for r in rects:
                    f, t = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
                    f[axis] = t[axis] = c
                    f[pa], t[pa], f[pb], t[pb] = r[0], r[1], r[2], r[3]
                    if not p["rot"] and hidden(f, t):
                        continue
                    if face in ("up", "down"):
                        uv = [u0, round(v_at(c) - 0.5 / W * 16, 5), u1, round(v_at(c) + 0.5 / W * 16, 5)]
                    else:
                        uv = [u0, round(v_at(t[1]), 5), u1, round(v_at(f[1]), 5)]   # top of the face = top of the strip
                    el = {"name": "glow", "from": [round(v, 3) for v in f], "to": [round(v, 3) for v in t], "shade": False,
                          "faces": {face: {"uv": uv, "texture": "#0"}}}
                    if p["rot"]:
                        axis_, ang, (ox, oy, oz) = p["rot"]
                        el["rotation"] = {"angle": -ang, "axis": axis_, "origin": [round(ox + 8, 3), round(oy, 3), round(oz + 8, 3)]}
                    for v in el["from"] + el["to"]:
                        assert -16 <= v <= 32, (m.name, v)
                    m.els.append(el)


def _sub_rect(r, k):
    """Rectangle r = (a0, a1, b0, b1) less rectangle k, as up to four rectangles."""
    (a0, a1, b0, b1), (c0, c1, d0, d1) = r, k
    if c1 <= a0 or c0 >= a1 or d1 <= b0 or d0 >= b1:
        return [r]
    out = []
    if c0 > a0:
        out.append((a0, c0, b0, b1))
    if c1 < a1:
        out.append((c1, a1, b0, b1))
    m0, m1 = max(a0, c0), min(a1, c1)
    if d0 > b0:
        out.append((m0, m1, b0, d0))
    if d1 < b1:
        out.append((m0, m1, d1, b1))
    return [o for o in out if o[1] - o[0] > 1e-4 and o[3] - o[2] > 1e-4]


def build():
    out = []
    for fn in MODELS:
        m = fn()
        m.finalize()
        if getattr(m, "flat", False):
            for e in m.els:
                e["shade"] = False                  # painted light only (see shaded())
        add_glow(m, GLOW[m.name])
        out.append(m)
    return out


# ---------------------------------------------------------------------------------------------------------------
# A depth-buffered version of render.py's renderer (same camera, same light), so small parts in front of big faces
# show the way the game draws them.
def zrender(els, atlas, yaw=35, pitch=24, scale=9.0, size=(560, 560), bg=(0, 0, 0, 0), ss=2):
    import numpy as np
    from render import CORN, rot_mat
    W, H = size[0] * ss, size[1] * ss
    S = scale * ss
    y_, p_ = math.radians(yaw), math.radians(pitch)
    c = np.array([math.sin(y_) * math.cos(p_), math.sin(p_), -math.cos(y_) * math.cos(p_)])
    right = np.cross(-c, [0, 1, 0])
    right /= np.linalg.norm(right)
    upv = np.cross(right, -c)
    lo = np.min([e["from"] for e in els], axis=0)
    hi = np.max([e["to"] for e in els], axis=0)
    center = (lo + hi) / 2
    light = np.array([-0.45, 0.8, -0.55])
    light /= np.linalg.norm(light)
    A = np.asarray(atlas.convert("RGBA"), dtype=np.float32)
    aw = atlas.width
    col = np.zeros((H, W, 4), np.float32)
    col[...] = bg
    zb = np.full((H, W), -1e9, np.float32)
    glass = []                                     # see-through faces, drawn after the solid ones
    for e in els:
        b = (*e["from"], *e["to"])
        R = org = None
        if "rotation" in e:
            R = rot_mat(e["rotation"]["axis"], e["rotation"]["angle"])
            org = np.array(e["rotation"]["origin"])
        for name, fc in e["faces"].items():
            fn, n = CORN[name]
            n = np.array(n, float)
            pts = np.array(fn(b), float)
            if R is not None:
                pts = (pts - org) @ R.T + org
                n = R @ n
            if n @ c <= 0.01:
                continue
            v = pts - center
            sx = W / 2 + S * (v @ right)
            sy = H / 2 - S * (v @ upv)
            dz = v @ c
            TL, TR, BL = np.array([sx[0], sy[0]]), np.array([sx[1], sy[1]]), np.array([sx[3], sy[3]])
            M = np.array([TR - TL, BL - TL]).T
            if abs(np.linalg.det(M)) < 1e-6:
                continue
            Mi = np.linalg.inv(M)
            x0, x1 = int(max(0, sx.min() - 1)), int(min(W, sx.max() + 2))
            y0, y1 = int(max(0, sy.min() - 1)), int(min(H, sy.max() + 2))
            if x1 <= x0 or y1 <= y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            px, py = gx - TL[0], gy - TL[1]
            s = Mi[0, 0] * px + Mi[0, 1] * py
            t = Mi[1, 0] * px + Mi[1, 1] * py
            ins = (s >= 0) & (s < 1) & (t >= 0) & (t < 1)
            if not ins.any():
                continue
            uv = fc["uv"]
            u0, v0 = uv[0] / 16 * aw, uv[1] / 16 * aw
            u1, v1 = uv[2] / 16 * aw, uv[3] / 16 * aw
            tu = np.clip((u0 + s * (u1 - u0)).astype(int), min(u0, u1), max(u0, u1) - 1).astype(int)
            tv = np.clip((v0 + t * (v1 - v0)).astype(int), min(v0, v1), max(v0, v1) - 1).astype(int)
            tex = A[tv.clip(0, aw - 1), tu.clip(0, aw - 1)]
            depth = dz[0] + s * (dz[1] - dz[0]) + t * (dz[3] - dz[0])
            k = 1.0 if e.get("shade") is False else 0.68 + 0.4 * max(0.0, float(n @ light))
            rgb_ = np.clip(tex[..., :3] * k, 0, 255)
            sub = zb[y0:y1, x0:x1]
            ok = ins & (tex[..., 3] >= 250) & (depth > sub)
            csub = col[y0:y1, x0:x1]
            csub[ok, :3] = rgb_[ok]
            csub[ok, 3] = 255
            sub[ok] = depth[ok]
            soft = ins & (tex[..., 3] >= 8) & (tex[..., 3] < 250)
            if soft.any():
                glass.append((float(dz.mean()), y0, y1, x0, x1, soft, depth, rgb_, tex[..., 3] / 255.0))
    for _, y0, y1, x0, x1, soft, depth, rgb_, a in sorted(glass, key=lambda g_: g_[0]):
        sub = zb[y0:y1, x0:x1]
        ok = soft & (depth > sub)
        csub = col[y0:y1, x0:x1]
        aa = a[ok][:, None]
        csub[ok, :3] = csub[ok, :3] * (1 - aa) + rgb_[ok] * aa
        csub[ok, 3] = csub[ok, 3] * (1 - a[ok]) + 255 * a[ok]
    img = Image.fromarray(col.astype(np.uint8), "RGBA")
    return img.resize(size, Image.LANCZOS)


def outline(img, color, px):
    """A neon glow round the silhouette: a bright near-white line hugging the model, the solid colour band px wide, and
    a wide soft bloom of the colour fading out beyond it."""
    import numpy as np
    a = img.split()[3].point(lambda v: 255 if v > 20 else 0)
    k = lambda r: ImageFilter.MaxFilter(max(3, int(r) * 2 + 1))
    hot = np.asarray(a.filter(k(px * 0.3)), dtype=float) / 255
    core = np.asarray(a.filter(k(px)), dtype=float) / 255
    bloom = np.asarray(a.filter(k(px * 1.6)).filter(ImageFilter.GaussianBlur(px * 1.6)), dtype=float) / 255
    col = np.array(color, dtype=float)
    light = col + (255 - col) * 0.6
    rgb_ = np.where(hot[..., None] > 0, light, col)
    alpha = np.maximum(np.maximum(hot, core), np.clip(bloom * 1.2, 0, 1) * 0.95)
    out = Image.fromarray(np.dstack([rgb_, alpha * 255]).astype("uint8"))
    out.alpha_composite(img)
    return out


def previews(models, dest):
    render = zrender
    os.makedirs(dest, exist_ok=True)
    BG = (24, 104, 56, 255)
    cell, n = 380, len(models)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Black.ttf", 30)
    small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 17)
    title = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Black.ttf", 46)
    sheet = Image.new("RGBA", (cell * n, 130 + cell + 60 + 250 + 30), BG)
    d = ImageDraw.Draw(sheet)
    d.text((sheet.width / 2, 62), "CREATOR COMPANIONS", font=title, fill=(255, 255, 255), anchor="mm",
           stroke_width=6, stroke_fill=(200, 30, 40))
    for i, m in enumerate(models):
        (x0, x1), (y0, y1), (z0, z1) = m.extents()
        span = max(x1 - x0, 0.75 * (y1 - y0), z1 - z0)   # tall bits (antennas) may reach up a little
        big = render(m.els, m.atlas, yaw=35, pitch=26, scale=180 / span, size=(cell, cell), ss=3)
        sheet.alpha_composite(big, (i * cell, 120))
        d.text((i * cell + cell / 2, 120 + cell + 22), LABELS[m.name], font=font, fill=(255, 255, 255), anchor="mm")
        for k, yaw in enumerate((325, 205)):
            t = render(m.els, m.atlas, yaw=yaw, pitch=22, scale=96 / span, size=(180, 210), ss=3)
            sheet.alpha_composite(t, (i * cell + 10 + k * 180, 120 + cell + 50))
        d.text((i * cell + cell / 2, 120 + cell + 50 + 220), "other side  /  back", font=small, fill=(200, 235, 205), anchor="mm")
    sheet.save(os.path.join(dest, "creator_companions.png"))
    for m in models:
        (x0, x1), (y0, y1), (z0, z1) = m.extents()
        span = max(x1 - x0, 0.75 * (y1 - y0), z1 - z0)   # tall bits (antennas) may reach up a little
        img = render(m.els, m.atlas, yaw=35, pitch=26, scale=380 / span, size=(720, 720), bg=BG, ss=3)
        img.save(os.path.join(dest, m.name + ".png"))
    return os.path.join(dest, "creator_companions.png")


def display_for(m):
    (x0, x1), (y0, y1), (z0, z1) = m.extents()
    ex, ey, ez = x1 - x0, y1 - y0, z1 - z0
    fit = max(ey * 0.866 + math.hypot(ex, ez) * 0.5, (ex + ez) * 0.707)
    s = round(min(1.6, 15.0 / fit), 3)
    ty = round((8 - (y0 + y1) / 2) * s, 3)
    return {
        # in a slot it looks out at you, turned a little
        "gui": {"rotation": [20, 145, 0], "translation": [0, ty, 0], "scale": [s, s, s]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.5, 0.5, 0.5]},
        "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
        "head": {"rotation": [0, 180, 0], "translation": [0, 8, 0], "scale": [0.8, 0.8, 0.8]},
        "thirdperson_righthand": {"rotation": [0, 135, 0], "translation": [0, 2, 1], "scale": [0.45, 0.45, 0.45]},
        "firstperson_righthand": {"rotation": [0, 135, 0], "translation": [2, 3, 0], "scale": [0.45, 0.45, 0.45]},
    }


def write_assets(out, models):
    a = os.path.join(out, "assets", NS)
    for d in ("models/item", "items", "textures/item"):
        os.makedirs(os.path.join(a, d), exist_ok=True)
    for m in models:
        atlas, els = m.atlas, m.els
        apx = atlas.load()
        for y in range(atlas.height):
            for x in range(atlas.width):
                r_, g_, b_, a_ = apx[x, y]
                if 0 < a_ < 8:                     # the glow keeps its see-through pixels; only dust is cleared
                    apx[x, y] = (0, 0, 0, 0)
        atlas.save(os.path.join(a, "textures/item", f"{m.name}.png"))
        with open(os.path.join(a, "models/item", f"{m.name}.json"), "w") as f:
            json.dump({"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": els,
                       "display": display_for(m)}, f, indent=1)
        with open(os.path.join(a, "items", f"{m.name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{m.name}"}}, f, indent=2)


if __name__ == "__main__":
    ms = build()
    for m in ms:
        print(m.name, len(m.els), "boxes, atlas", m.atlas.size)
    args = [a for i, a in enumerate(sys.argv[1:], 1) if a != "--previews" and sys.argv[i - 1] != "--previews"]
    if args:
        write_assets(args[0], ms)
        print("wrote", len(ms), "companions to", args[0])
    if "--previews" in sys.argv:
        print(previews(ms, sys.argv[sys.argv.index("--previews") + 1]))
