"""Farm v4: three pieces of the broken old farmhouse that lie around the farm during the tutorial.

    house_piece_beam     snapped roof beam: weathered timber, splintered end, two roof tiles, bent nails
    house_piece_door     fallen green shutter-door: painted planks, brown ledges and brace, rusty hinges
    house_piece_window   chunk of wall with a window: white siding, green trim and shutters, cracked panes,
                         propped on a lump of foundation stone

Standalone like farm_v2.py / farm_v3.py: it never rebuilds the pack, it only writes these models into an
overlay folder with the pack's assets/harvestmc/... layout:

    python farm_v4.py <out pack folder> --base <live pack folder or zip> [name ...]

    <out pack folder>   default ../pack_v4
    --base              the live pack (a folder holding assets/harvestmc, or the release zip). Used for the
                        checks only: the display convention (live crow_flap_up / deco_scarecrow), the
                        farmhouse palette (live farmhouse_t1 / farmhouse_broken textures) and name clashes.
    name ...            only write these models

In game: an ItemDisplay at scale 1.0 with the default (NONE) display transform, lifted by 0.5 so that model
y=0 is the ground. So 16 model units = 1 block and model (8, 0, 8) is the spot under the entity. Every piece
is 1-1.5 blocks long, centred on x=8 / z=8, and its lowest point is y=0. The display block is build.py's
display_for(), which is exactly what the live crow_flap_up / deco_scarecrow carry (checked with --base); it
only affects GUI / ground / hand rendering, not the ItemDisplay.

Palette and painters come from the tier-1 farmhouse (bld_models.farmhouse / bld.py): white siding #f2eee2
(bld.siding boards), green trim #3f7a4a, red roof #8a3b2b (bld.shingle), glass #3b5a78 with white bars,
foundation stone (bricks #8c8f94 / #4d4f53), dark interior #241a12, woods #a9794a / #7a5230 / #6b4a2a.
New accents: light fresh wood at the breaks, grey bare wood where paint has worn off, rust and iron.

Coordinates are absolute model coordinates (the JSON from/to); Piece.bx converts them for Model.box like
farm_v3's Tool.bx. Rotations are single-axis multiples of 22.5 degrees within -45..45. A piece can put a
whole group of boxes under one rotation (Piece.rotated); a box in the group may carry its own rotation on the
same axis and the two are folded into one rotation (or a shift when they cancel).
"""
import ast
import contextlib
import io
import json
import math
import os
import random
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402
from lib import Model, paint, planks, vnoise, rgb, tint, lerp, clamp  # noqa: E402
from bld import TRIM, shingle  # noqa: E402
from cosmetics import bricks  # noqa: E402


# --------------------------------------------------------------------------------------------
# build.py helpers, loaded without executing build.py's main() (same approach as farm_v2/v3)
# --------------------------------------------------------------------------------------------

def load_build_helpers(assets):
    src = open(os.path.join(HERE, "build.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = {"write", "write_json", "item_def", "display_for", "cull_faces"}
    names = {"NS", "OPP", "AX", "STATS"}
    keep = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in funcs:
            keep.append(node)
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            keep.append(node)
    ns = {"os": os, "json": json, "math": math, "ASSETS": assets}
    exec(compile(ast.Module(body=keep, type_ignores=[]), os.path.join(HERE, "build.py"), "exec"), ns)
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

    def texture(self, name):
        return Image.open(io.BytesIO(self._read(f"textures/item/{name}.png"))).convert("RGBA")


# --------------------------------------------------------------------------------------------
# Palette (farmhouse tier 1) and accents
# --------------------------------------------------------------------------------------------

WHITE_C = TRIM          # siding, window frame
GREEN_C = "#3f7a4a"     # farmhouse_t1 trim / shutters
ROOF_C = "#8a3b2b"      # farmhouse_t1 roof
GLASS_C = "#3b5a78"     # window glass
DARK_C = "#241a12"      # door / interior (DARKINT)
WOOD_C = "#7a5230"      # bld_models WOOD
WOOD_L = "#a9794a"      # porch planks
WOOD_D = "#6b4a2a"      # window box / fence planks
STONE_C, MORTAR_C = "#8c8f94", "#4d4f53"
FRESH_C = "#d6b07a"     # accent: fresh wood at a break
BARE_C = "#8b7f6c"      # accent: bare grey wood where paint wore off
RUST_C = "#9a4c24"      # accent: rusty iron
IRON_C = "#5d6168"      # accent: nails

PALETTE = {"white siding": WHITE_C, "green trim": GREEN_C, "roof red": ROOF_C, "glass": GLASS_C, "dark interior": DARK_C,
           "porch wood": WOOD_L, "dark planks": WOOD_D, "wood": WOOD_C, "foundation stone": STONE_C}
ACCENTS = {"fresh wood": FRESH_C, "bare wood": BARE_C, "rust": RUST_C, "iron": IRON_C}


# --------------------------------------------------------------------------------------------
# Painters (take a lib.Ctx, return a pw x ph RGBA image). ctx.rng is seeded per model/element/face.
# --------------------------------------------------------------------------------------------

def _img(ctx):
    return Image.new("RGBA", (ctx.pw, ctx.ph))


def _put(px, x, y, col, k=1.0, n=0.0):
    px[x, y] = (clamp(col[0] * k + n), clamp(col[1] * k + n), clamp(col[2] * k + n), 255)


def _bevel(ctx, x, y, hi=1.08, lo=0.84):
    if ctx.pw > 3 and ctx.ph > 3:
        if x == 0 or y == 0:
            return hi
        if x == ctx.pw - 1 or y == ctx.ph - 1:
            return lo
    return 1.0


def timber(color=WOOD_C, grey=BARE_C, wear=0.35, cracks=2, ring=4, marks=()):
    """Weathered timber: grain along the longer side, a grey cast in patches, a few long dark checks
    (drying cracks), bevelled edges. marks: overlays (img, ctx) applied afterwards."""
    c = rgb(color)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        along_y = ctx.ph >= ctx.pw
        A, L = (ctx.pw, ctx.ph) if along_y else (ctx.ph, ctx.pw)
        vn = vnoise(ctx.pw, ctx.ph, 6, ctx.rng)
        cr = []
        if A >= 5 and L >= 10:
            for _ in range(cracks):
                a0 = ctx.rng.randint(1, A - 2)
                s = ctx.rng.randint(0, L // 2)
                cr.append((a0, s, min(L, s + ctx.rng.randint(L // 4 + 3, L // 2 + 6))))
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b = (x, y) if along_y else (y, x)
                col = lerp(c, grey, wear * vn[y][x])
                k = 1 + 0.05 * math.sin(b * 0.4 + a * 2.2)
                if (a * 2 + int(b * 0.11 + math.sin(a * 1.3) * 1.5)) % ring == 0:
                    k *= 0.86
                for a0, s, e in cr:
                    if s <= b < e and a == a0 + (1 if math.sin(b * 0.35 + a0) > 0.6 else 0):
                        k *= 0.52
                if A > 3:
                    if a == 0:
                        k *= 1.1
                    elif a == A - 1:
                        k *= 0.8
                _put(px, x, y, col, k, ctx.rng.uniform(-3, 3))
        for mk in marks:
            mk(img, ctx)
        return img

    return f


def end_grain(color=WOOD_L, rim=WOOD_C, step=2.3):
    """Sawn end: growth rings round an off-centre pith, one radial check, weathered rim."""
    c, rc, bk = rgb(color), tint(color, 0.74), rgb(rim)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        ox, oy = 0.42 * ctx.pw, 0.6 * ctx.ph
        crack = ctx.rng.uniform(0, 2 * math.pi)
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                dx, dy = x + 0.5 - ox, y + 0.5 - oy
                r = math.hypot(dx, dy)
                col = rc if (r / step) % 1.0 < 0.34 else c
                k = 1.0
                if r > 1.0 and abs(math.atan2(dy, dx) - crack) < 0.5 / r:
                    k = 0.5
                if x in (0, ctx.pw - 1) or y in (0, ctx.ph - 1):
                    col = lerp(col, bk, 0.7)
                _put(px, x, y, col, k, ctx.rng.uniform(-3, 3))
        return img

    return f


def fresh(color=FRESH_C):
    """Freshly broken wood: pale, torn fibres along the longer side, a few dark fibres."""
    c = rgb(color)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        along_y = ctx.ph >= ctx.pw
        A = ctx.pw if along_y else ctx.ph
        tone = [1 + ctx.rng.uniform(-0.1, 0.1) for _ in range(A)]
        dark = {ctx.rng.randrange(A) for _ in range(max(1, A // 4))} if A > 2 else set()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a = x if along_y else y
                k = tone[a] * (0.72 if a in dark else 1.0)
                _put(px, x, y, c, k, ctx.rng.uniform(-5, 5))
        return img

    return f


def painted(color, under=BARE_C, wear=0.25, board=None, vertical=True, groove=0.64, cell=3, lap=False):
    """Old paint over wood: boards (optional, `board` units wide, running along image y when vertical),
    patches where the paint wore off to bare grey wood with a darker paint edge round them.
    lap: lap-siding shading (bright top row, shadow on the bottom row), like bld.siding."""
    c, u = rgb(color), rgb(under)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        vn = vnoise(ctx.pw, ctx.ph, max(2, int(cell * 2)), ctx.rng)
        vn2 = vnoise(ctx.pw, ctx.ph, 2, ctx.rng)
        pl = max(2, int(round(board * 2))) if board else None
        thr = 1 - wear
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                a, b = (x, y) if vertical else (y, x)
                t = vn[y][x] * 0.75 + vn2[y][x] * 0.25
                k = 1 + 0.03 * math.sin(b * 0.5 + a * 1.7)
                if pl:
                    idx = a // pl
                    k *= 1 + random.Random(idx * 977 + 5).uniform(-0.06, 0.06)
                    if a % pl == pl - 1:
                        k *= groove
                    elif a % pl == 0:
                        k *= 1.08
                if t > thr:
                    col = u
                    k *= 1 + 0.08 * math.sin(b * 0.9 + a * 3.1)
                elif t > thr - 0.05:
                    col = tint(c, 0.74)
                else:
                    col = c
                if lap and ctx.ph > 2:
                    if y == ctx.ph - 1:
                        k *= 0.74
                    elif y == 0:
                        k *= 1.06
                else:
                    k *= _bevel(ctx, x, y, 1.07, 0.86)
                _put(px, x, y, col, k, ctx.rng.uniform(-3, 3))
        return img

    return f


def rust(color=RUST_C, dark="#4a2814", light="#c27238", bolts=0):
    """Rusty iron: mottled orange-brown, dark pits; `bolts` dark bolt heads along the longer side."""
    c, d, li = rgb(color), rgb(dark), rgb(light)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        vn = vnoise(ctx.pw, ctx.ph, 2, ctx.rng)
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                t = vn[y][x]
                col = lerp(c, d, 0.55) if t < 0.28 else lerp(c, li, 0.45) if t > 0.8 else c
                if ctx.rng.random() < 0.06:
                    col = d
                _put(px, x, y, col, _bevel(ctx, x, y, 1.12, 0.8), ctx.rng.uniform(-4, 4))
        if bolts and ctx.face == "up":
            along_y = ctx.ph >= ctx.pw
            L = ctx.ph if along_y else ctx.pw
            A = ctx.pw if along_y else ctx.ph
            for i in range(bolts):
                b = int((i + 0.5) / bolts * L)
                a = A // 2
                for db in (-1, 0):
                    for da in (-1, 0):
                        x, y = (a + da, b + db) if along_y else (b + db, a + da)
                        if 0 <= x < ctx.pw and 0 <= y < ctx.ph:
                            px[x, y] = d + (255,)
                x, y = (a - 1, b - 1) if along_y else (b - 1, a - 1)
                if 0 <= x < ctx.pw and 0 <= y < ctx.ph:
                    px[x, y] = li + (255,)
        return img

    return f


def iron(color=IRON_C):
    c = rgb(color)

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            for x in range(ctx.pw):
                k = 1.18 if (x + y) % 3 == 0 else 1.0
                col = lerp(c, RUST_C, 0.45) if ctx.rng.random() < 0.2 else c
                _put(px, x, y, col, k, ctx.rng.uniform(-3, 3))
        return img

    return f


def glass_pane(color=GLASS_C, crack=None, glint=True):
    """Opaque farmhouse glass (like bld.window: flat blue, darker toward the bottom) with a diagonal glint.
    crack = (fu, fv, rays): impact point as fractions of the up face and ray directions in degrees (image
    space); each ray is a 1-texel line from the impact point to the edge of the pane. The panes are only ~7
    texels square, so two or three rays are plenty."""
    c = rgb(color)
    cl = rgb("#9fc2da")
    hit = rgb("#dcecf6")

    def f(ctx):
        img = _img(ctx)
        px = img.load()
        for y in range(ctx.ph):
            g = 1.06 - 0.22 * (y + 0.5) / ctx.ph
            for x in range(ctx.pw):
                k = g
                if glint and ctx.face in ("up", "down") and 3 <= (x + y * 0.8) % 17 < 4.6:
                    k *= 1.22
                _put(px, x, y, c, k * _bevel(ctx, x, y, 1.0, 0.8), ctx.rng.uniform(-3, 3))
        if crack and ctx.face in ("up", "down") and ctx.pw > 4 and ctx.ph > 4:
            fu, fv, rays = crack
            cx, cy = fu * ctx.pw, fv * ctx.ph
            for ang in rays:
                a = math.radians(ang)
                x, y = cx, cy
                while 0 <= x < ctx.pw and 0 <= y < ctx.ph:
                    px[int(x), int(y)] = cl + (255,)
                    x += 0.5 * math.cos(a)
                    y += 0.5 * math.sin(a)
            px[min(ctx.pw - 1, int(cx)), min(ctx.ph - 1, int(cy))] = hit + (255,)
        return img

    return f


def mark_rect(face, u0, v0, u1, v1, color, rim=None):
    """Overlay a filled rectangle (face units from the image's top-left) on one face."""
    c = rgb(color)
    rc = rgb(rim) if rim else None

    def f(img, ctx):
        if ctx.face != face:
            return
        sx, sy = ctx.pw / ctx.w, ctx.ph / ctx.h
        x0, y0 = int(round(u0 * sx)), int(round(v0 * sy))
        x1, y1 = int(round(u1 * sx)) - 1, int(round(v1 * sy)) - 1
        d = ImageDraw.Draw(img)
        if rc:
            d.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], fill=rc + (255,))
        d.rectangle([x0, y0, x1, y1], fill=c + (255,))

    return f


def mark_dots(face, pts, color=IRON_C):
    """2x2 nail heads (dark rim, one light texel) at (u, v) face units."""
    c, li = rgb(color), tint(color, 1.5)

    def f(img, ctx):
        if ctx.face != face:
            return
        px = img.load()
        sx, sy = ctx.pw / ctx.w, ctx.ph / ctx.h
        for u, v in pts:
            x, y = int(u * sx), int(v * sy)
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                if 0 <= x + dx < ctx.pw and 0 <= y + dy < ctx.ph:
                    px[x + dx, y + dy] = (li if (dx, dy) == (0, 0) else c) + (255,)

    return f


def mark_holes(face, pts, color=DARK_C, stain=RUST_C):
    """Nail holes with a short rust streak, at (u, v) face units."""
    c, s = rgb(color), rgb(stain)

    def f(img, ctx):
        if ctx.face != face:
            return
        px = img.load()
        sx, sy = ctx.pw / ctx.w, ctx.ph / ctx.h
        for u, v in pts:
            x, y = int(u * sx), int(v * sy)
            for dx, dy, col in ((1, 0, s), (2, 0, s), (0, 0, c)):
                if 0 <= x + dx < ctx.pw and 0 <= y + dy < ctx.ph:
                    px[x + dx, y + dy] = col + (255,)

    return f


# Materials
TIMBER = timber()
TIMBER_D = timber(WOOD_D, wear=0.25, cracks=1)
END = end_grain()
FRESH = fresh()
PEG = end_grain(WOOD_L, WOOD_L, step=1.4)
TILE = shingle(ROOF_C)
STONE = bricks(STONE_C, MORTAR_C, 2.0, 4.0)
GREEN_PLANK = painted(GREEN_C, wear=0.3)
GREEN_TRIM = painted(GREEN_C, wear=0.2, cell=2)
WHITE_TRIM = painted(WHITE_C, wear=0.16, cell=2)
SIDING = painted(WHITE_C, wear=0.28, lap=True)
BACK = timber(BARE_C, grey="#6f6658", wear=0.4, cracks=1)
RUST = rust()
RUST_BOLTS = rust(bolts=3)
IRON = iron()
GLASS_OK = glass_pane()
DARK = paint(DARK_C, noise=3)


# --------------------------------------------------------------------------------------------
# Rotation helpers (Minecraft's element rotation is right-handed, same as render.rot_mat)
# --------------------------------------------------------------------------------------------

ALLOWED = (-45.0, -22.5, 0.0, 22.5, 45.0)
PLANE = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}


def _r2(ang, p):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def rot_pt(axis, ang, o, p):
    i, j = PLANE[axis]
    q = list(p)
    r = _r2(ang, (p[i] - o[i], p[j] - o[j]))
    q[i], q[j] = r[0] + o[i], r[1] + o[j]
    return q


def compose(outer, inner):
    """inner (axis, angle, origin) applied first, then outer, same axis. Returns (rotation, None), or
    (None, shift) when the angles cancel."""
    axis = outer[0]
    i, j = PLANE[axis]
    a1, o1, a2, o2 = outer[1], outer[2], inner[1], inner[2]
    O1, O2 = (o1[i], o1[j]), (o2[i], o2[j])
    r2o2 = _r2(a2, O2)
    rv = _r2(a1, (O2[0] - r2o2[0] - O1[0], O2[1] - r2o2[1] - O1[1]))
    t = (rv[0] + O1[0], rv[1] + O1[1])
    a = a1 + a2
    if abs(a) < 1e-9:
        sh = [0.0, 0.0, 0.0]
        sh[i], sh[j] = t[0], t[1]
        return None, sh
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    m00, m01, m10, m11 = 1 - ca, sa, -sa, 1 - ca
    det = m00 * m11 - m01 * m10
    o = list(o1)
    o[i] = (t[0] * m11 - m01 * t[1]) / det
    o[j] = (m00 * t[1] - m10 * t[0]) / det
    return (axis, a, tuple(o)), None


def corners(e):
    f, t = e["from"], e["to"]
    pts = [(x, y, z) for x in (f[0], t[0]) for y in (f[1], t[1]) for z in (f[2], t[2])]
    r = e.get("rotation")
    if r:
        pts = [rot_pt(r["axis"], r["angle"], r["origin"], p) for p in pts]
    return pts


def _selftest():
    rnd = random.Random(4)
    for axis in "xyz":
        for a1 in (22.5, -22.5, 45.0):
            for a2 in (22.5, -22.5):
                o1 = [rnd.uniform(-5, 20) for _ in range(3)]
                o2 = [rnd.uniform(-5, 20) for _ in range(3)]
                rot, sh = compose((axis, a1, o1), (axis, a2, o2))
                for _ in range(4):
                    p = [rnd.uniform(-5, 20) for _ in range(3)]
                    want = rot_pt(axis, a1, o1, rot_pt(axis, a2, o2, p))
                    got = rot_pt(rot[0], rot[1], rot[2], p) if rot else [p[k] + sh[k] for k in range(3)]
                    assert max(abs(want[k] - got[k]) for k in range(3)) < 1e-6, ("compose", axis, a1, a2)


# --------------------------------------------------------------------------------------------
# Model helper in absolute (JSON) coordinates
# --------------------------------------------------------------------------------------------

class Piece(Model):
    def __init__(self, name, seed):
        super().__init__(name, seed)
        self.group = None

    @contextlib.contextmanager
    def rotated(self, axis, angle, origin):
        """Every box added inside gets this rotation (folded with its own one, same axis)."""
        assert self.group is None
        self.group = (axis, float(angle), tuple(origin))
        try:
            yield
        finally:
            self.group = None

    def bx(self, lo, hi, mat, axis=None, angle=0.0, origin=None, label="", skip=()):
        lo, hi = list(lo), list(hi)
        rot = None
        if axis and angle:
            o = origin or [(lo[k] + hi[k]) / 2 for k in range(3)]
            rot = (axis, float(angle), tuple(o))
        if self.group:
            if rot is None:
                rot = self.group
            else:
                assert rot[0] == self.group[0], (self.name, label, "own rotation axis differs from the group's")
                rot, sh = compose(self.group, rot)
                if sh:
                    lo = [lo[k] + sh[k] for k in range(3)]
                    hi = [hi[k] + sh[k] for k in range(3)]
        r = None
        if rot:
            assert rot[1] in ALLOWED, (self.name, label, rot[1])
            o = rot[2]
            r = (rot[0], -rot[1], (o[0] - 8, o[1], o[2] - 8))
        return self.box((lo[0] - 8, lo[1], lo[2] - 8), (hi[0] - 8, hi[1], hi[2] - 8), mat, rot=r, skip=skip, label=label)

    def bar_xy(self, p, q, thick, z0, z1, mat, overlap=0.5, label="", skip=()):
        """Bar in the x/y plane from p to q (centreline), angle snapped to 22.5 (rotation about z)."""
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) + overlap
        ang = round(math.degrees(math.atan2(dy, dx)) / 22.5) * 22.5
        while ang > 90:
            ang -= 180
        while ang <= -90:
            ang += 180
        cx, cy = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        if abs(ang) > 45:
            ang = ang - 90 if ang > 0 else ang + 90
            w, h = thick, L
        else:
            w, h = L, thick
        return self.bx((cx - w / 2, cy - h / 2, z0), (cx + w / 2, cy + h / 2, z1), mat, "z" if ang else None, ang, (cx, cy, (z0 + z1) / 2), label, skip)

    def bar_xz(self, p, q, thick, y0, y1, mat, overlap=0.5, label="", skip=()):
        """Bar in the x/z plane from p=(x, z) to q (centreline), angle snapped to 22.5 (rotation about y)."""
        dx, dz = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dz) + overlap
        ang = round(-math.degrees(math.atan2(dz, dx)) / 22.5) * 22.5  # a y rotation by a turns +x towards -z
        while ang > 90:
            ang -= 180
        while ang <= -90:
            ang += 180
        cx, cz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        if abs(ang) > 45:
            ang = ang - 90 if ang > 0 else ang + 90
            w, d = thick, L
        else:
            w, d = L, thick
        return self.bx((cx - w / 2, y0, cz - d / 2), (cx + w / 2, y1, cz + d / 2), mat, "y" if ang else None, ang, (cx, (y0 + y1) / 2, cz), label, skip)


def split_mat(lo, hi, bounds, mats, inner=FRESH):
    """Per-face materials for a piece cut out of a board: a face on the board's original surface keeps the
    board's material for that side, faces inside the board (new break surfaces) get `inner`.
    bounds = (lo, hi) of the original board; mats = {face: painter} for its surfaces."""
    blo, bhi = bounds
    out = {}
    on = {"west": abs(lo[0] - blo[0]) < 1e-6, "east": abs(hi[0] - bhi[0]) < 1e-6,
          "down": abs(lo[1] - blo[1]) < 1e-6, "up": abs(hi[1] - bhi[1]) < 1e-6,
          "north": abs(lo[2] - blo[2]) < 1e-6, "south": abs(hi[2] - bhi[2]) < 1e-6}
    for fc in ("north", "south", "east", "west", "up", "down"):
        out[fc] = mats.get(fc, inner) if on[fc] else inner
    return out


def jag(m, along, lo, hi, end, sign, lens, mats, thin=(), label="splinter", skip=None):
    """Splintered end of a board running along `along` ("x" or "z"). The board's cross-section (lo..hi on the
    other horizontal axis and on y) is cut into len(lens) strips; strip k sticks out lens[k] beyond `end`
    (sign +1 / -1). Strips listed in `thin` lose the top or bottom third (torn fibres). Bottom faces of strips
    lying on the ground are skipped unless `skip` is given."""
    ia = 0 if along == "x" else 2
    iw = 2 if along == "x" else 0
    n = len(lens)
    w0, w1 = lo[iw], hi[iw]
    cuts = [w0 + (w1 - w0) * k / n for k in range(n + 1)]
    th = hi[1] - lo[1]
    for k, L in enumerate(lens):
        if L <= 0.05:
            continue
        a = [0.0, 0.0, 0.0]
        b = [0.0, 0.0, 0.0]
        a[ia], b[ia] = (end, end + L) if sign > 0 else (end - L, end)
        a[iw], b[iw] = cuts[k], cuts[k + 1]
        a[1], b[1] = lo[1], hi[1]
        if k in thin:
            if k % 2:
                a[1] = lo[1] + th * 0.35
            else:
                b[1] = hi[1] - th * 0.3
        board = [list(lo), list(hi)]
        board[0][ia], board[1][ia] = min(a[ia], lo[ia]), max(b[ia], hi[ia])
        end_face = {("x", 1): "east", ("x", -1): "west", ("z", 1): "south", ("z", -1): "north"}[(along, 1 if sign > 0 else -1)]
        mm = dict(mats)
        mm.pop(end_face, None)
        on_ground = a[1] <= 0 and (m.group is None or m.group[0] == "y")   # a y-turned group stays flat
        sk = skip if skip is not None else (("down",) if on_ground else ())
        m.bx(a, b, split_mat(a, b, board, mm), label=f"{label}{k}", skip=sk)


# --------------------------------------------------------------------------------------------
# house_piece_beam: a snapped roof beam lying along x
# --------------------------------------------------------------------------------------------

def house_piece_beam():
    m = Piece("house_piece_beam", 401)
    X0, XB = -3.6, 14.0          # sawn end, break
    Z0, Z1 = 5.5, 10.5           # 5 wide
    H = 4.6                      # 4.6 tall
    ZM = 7.9                     # where the break splits across the width
    top = timber(marks=(
        mark_rect("up", 0.9, 1.6, 2.9, 3.4, DARK_C, rim=WOOD_D),                        # mortise near the sawn end
        mark_holes("up", [(14.8, 1.2), (15.4, 3.6), (16.4, 2.4), (17.0, 4.0)]),         # where tiles were torn off
    ))
    beam = {"west": END, "east": FRESH, "up": top, "north": TIMBER, "south": TIMBER, "down": TIMBER}
    m.bx((X0, 0, Z0), (XB, H, Z1), beam, label="beam", skip=("down",))
    bounds = ((X0, 0, Z0), (XB + 8, H, Z1))
    sides = {"up": TIMBER, "north": TIMBER, "south": TIMBER, "down": TIMBER}

    def spl(lo, hi, label):
        m.bx(lo, hi, split_mat(lo, hi, bounds, sides), label=label, skip=("down",) if lo[1] <= 0 else ())

    # jagged break: four chunks of the cross-section sticking out by different lengths, two thin tips
    spl((XB, 2.6, Z0), (XB + 4.2, H, ZM - 0.4), "spike_n")
    spl((XB, 3.0, ZM - 0.4), (XB + 1.5, H, Z1), "stub_s")
    spl((XB, 0, Z0), (XB + 2.3, 2.6, ZM), "chunk_n")
    spl((XB, 0, ZM), (XB + 3.6, 3.0, Z1), "spike_s")
    m.bx((XB + 4.2, 3.0, Z0 + 0.4), (XB + 5.6, 4.1, Z0 + 1.4), FRESH, label="tip_n")
    m.bx((XB + 3.6, 0, ZM + 0.6), (XB + 4.9, 1.8, Z1 - 0.6), FRESH, label="tip_s", skip=("down",))
    # a sliver peeled up off the top, and one sticking out sideways at ground level
    m.bar_xy((XB + 0.6, H - 0.5), (XB + 4.4, H + 1.3), 0.8, ZM + 0.4, ZM + 1.8, FRESH, overlap=0.3, label="sliver_up")
    m.bar_xz((XB + 0.8, Z0 + 0.5), (XB + 3.8, Z0 - 1.3), 0.9, 0.0, 1.2, FRESH, overlap=0.4, label="sliver_side", skip=("down",))
    # wooden peg through the beam near the sawn end
    m.bx((-2.0, 1.6, Z1), (-0.6, 3.0, Z1 + 0.9), PEG, label="peg")
    m.bx((-2.0, 1.6, Z0 - 0.5), (-0.6, 3.0, Z0), PEG, label="peg_n")
    # two red roof tiles still on top, the second one slipped round
    m.bx((0.0, H, Z0 - 0.3), (5.0, H + 1.0, Z1 + 0.3), TILE, label="tile")
    m.bx((5.8, H, 6.6), (10.4, H + 1.0, 11.0), TILE, "y", 22.5, (8.1, H + 0.5, 8.8), label="tile_slip")
    # bent nails: one bent over flat, one bent at 45 degrees, one out of the side bent down
    m.bx((11.0, H, 6.4), (11.8, H + 2.3, 7.2), IRON, label="nail1")
    m.bx((11.0, H + 1.5, 6.4), (13.4, H + 2.3, 7.2), IRON, label="nail1_bend")
    m.bx((13.4, H + 1.2, 6.1), (13.8, H + 2.6, 7.5), IRON, label="nail1_head")
    m.bx((12.4, H, 8.8), (13.2, H + 1.4, 9.6), IRON, label="nail2")
    m.bar_xy((12.8, H + 1.2), (11.5, H + 2.5), 0.8, 8.8, 9.6, IRON, overlap=0.4, label="nail2_bend")
    m.bar_xy((11.35, H + 2.65), (11.75, H + 3.05), 1.4, 8.5, 9.9, IRON, overlap=0.0, label="nail2_head")
    m.bx((4.2, 2.9, Z0 - 1.8), (5.0, 3.7, Z0), IRON, label="nail3")
    m.bx((4.2, 1.1, Z0 - 1.8), (5.0, 3.7, Z0 - 1.0), IRON, label="nail3_bend")
    m.bx((3.9, 0.7, Z0 - 2.1), (5.3, 1.1, Z0 - 0.7), IRON, label="nail3_head")
    # a broken bit of tile on the ground
    m.bx((1.6, 0, 11.6), (4.0, 0.9, 13.6), TILE, "y", 45.0, (2.8, 0.45, 12.6), label="tile_bit")
    return m


# --------------------------------------------------------------------------------------------
# house_piece_door: a fallen shutter-door lying flat, ledges and brace up
# --------------------------------------------------------------------------------------------

def house_piece_door():
    m = Piece("house_piece_door", 402)
    PT = 2.0                     # plank thickness
    LT = 1.7                     # ledge thickness
    ZA, ZB = -2.2, 18.2          # door length 20.4
    W = 2.56                     # 5 planks, 12.8 wide, hinge side at x=0
    plank = {"up": GREEN_PLANK, "north": GREEN_PLANK, "south": GREEN_PLANK, "east": GREEN_PLANK, "west": GREEN_PLANK}
    xs = [i * W for i in range(6)]

    def board(i, z0, z1, label):
        m.bx((xs[i], 0, z0), (xs[i + 1], PT, z1), plank, label=label, skip=("down",))

    board(0, ZA, ZB, "plank0")
    board(1, ZA, ZB, "plank1")
    board(2, ZA, 9.4, "plank2")
    board(2, 13.6, ZB, "plank2_top")
    board(3, ZA, ZB, "plank3")
    board(4, ZA, 8.2, "plank4")
    jag(m, "z", (xs[2], 0, ZA), (xs[3], PT, 9.4), 9.4, +1, (1.1, 0.4, 1.6), plank, thin=(1,), label="p2_jag")
    jag(m, "z", (xs[2], 0, 13.6), (xs[3], PT, ZB), 13.6, -1, (0.5, 1.2, 0.3), plank, thin=(0,), label="p2t_jag")
    jag(m, "z", (xs[4], 0, ZA), (xs[5], PT, 8.2), 8.2, +1, (0.6, 1.9, 0.9), plank, thin=(2,), label="p4_jag")
    # ledges and the 45 degree brace, natural dark wood, nailed through at every plank
    y0, y1 = PT, PT + LT
    LZ = ((1.2, 3.6), (12.8, 15.2))
    for k, (z0, z1) in enumerate(LZ):
        dots = [(xs[i] + W / 2 - 0.3, v) for i in range(5) for v in (0.5, 1.6)]
        m.bx((0.3, y0, z0), (12.5, y1, z1), timber(WOOD_D, wear=0.25, cracks=1, marks=(mark_dots("up", dots),)), label=f"ledge{k}")
    m.bar_xz((1.8, LZ[0][1]), (11.0, LZ[1][0]), 1.9, y0, y1 - 0.2, TIMBER_D, overlap=1.6, label="brace")
    # hinges on the x=0 side: the upper one whole (strap, knuckle, pin), the lower one torn and bent up
    s0, s1 = y1, y1 + 0.4
    m.bx((-0.2, s0, 13.4), (7.4, s1, 14.6), RUST_BOLTS, label="strap_hi")
    m.bx((7.4, s0, 13.65), (8.2, s1, 14.35), RUST, label="strap_hi_tip")
    m.bx((-1.5, s0 - 1.1, 13.0), (0.0, s1, 15.0), RUST, label="knuckle")
    m.bx((-1.0, s0 - 0.6, 12.4), (-0.5, s0 - 0.1, 15.6), IRON, label="pin")
    m.bx((0.0, s0, 1.8), (6.0, s1, 3.0), RUST_BOLTS, label="strap_lo")
    m.bar_xy((0.2, s0 + 0.2), (-1.5, s0 + 1.9), 0.4, 1.8, 3.0, RUST, overlap=0.4, label="strap_lo_bent")
    # latch bar on the other side, hooked over the edge
    m.bx((9.6, s0, 2.1), (13.6, s1, 2.7), RUST, label="latch")
    m.bx((13.2, 1.1, 2.1), (13.6, s0, 2.7), RUST, label="latch_hook")
    # the snapped-off top of plank 4, lying on the ground beside the door, two nails still in it
    c = (16.0, PT / 2, 14.2)
    frag = (c[0] - W / 2, 0, c[2] - 3.0), (c[0] + W / 2, PT, c[2] + 3.0)
    with m.rotated("y", 22.5, c):
        m.bx(frag[0], frag[1], {"up": GREEN_PLANK, "north": FRESH, "east": GREEN_PLANK, "west": GREEN_PLANK, "south": GREEN_PLANK}, label="frag", skip=("down",))
        jag(m, "z", frag[0], frag[1], frag[0][2], -1, (0.7, 1.4), plank, label="frag_jag")
        m.bx((c[0] - 0.35, PT, c[2] + 1.0), (c[0] + 0.35, PT + 1.6, c[2] + 1.7), IRON, label="frag_nail1")
        m.bx((c[0] - 0.35, PT, c[2] + 2.0), (c[0] + 0.35, PT + 1.2, c[2] + 2.7), IRON, label="frag_nail2")
        m.bx((c[0] - 0.3, PT + 0.6, c[2] + 2.1), (c[0] + 0.3, PT + 1.25, c[2] + 3.6), IRON, label="frag_nail2_bend")
    return m


# --------------------------------------------------------------------------------------------
# house_piece_window: a chunk of the farmhouse wall with a window, tilted 22.5 degrees about z,
# the low edge on the ground, the high (broken) edge resting on a lump of foundation stone
# --------------------------------------------------------------------------------------------

WIN_TILT = 22.5
WIN_PX0 = -1.6                   # x of the low edge (the green corner trim side)
WIN_STUD = (15.0, 16.5)          # right stud, local u range; the stone touches its underside
WIN_CONTACT = 15.75              # local u of the contact line on that stud
COURSE_JAG = {1: (0.8, 0.0, 1.5), 3: (1.3, 0.5), 4: (0.0, 1.1, 0.6)}   # splinters on some broken course ends


def house_piece_window():
    m = Piece("house_piece_window", 403)
    X = WIN_PX0
    pivot = (X, 0.0, 8.0)
    YS, YB = 1.5, 2.9            # stud layer 0..YS, siding boards YS..YB
    rows = [1.4 + 2.43 * i for i in range(7)]           # siding courses along z (wall up = +z)
    ends = [18.6, 20.2, 17.6, 21.0, 19.0, 16.4]          # local u where each course is broken off
    FZ0, FZ1 = rows[1], rows[5]                           # window frame z range (aligned to courses)
    FU0, FU1, BAR = 4.7, 14.7, 1.0                        # frame u range, bar width
    GU0, GU1, GZ0, GZ1 = FU0 + BAR, FU1 - BAR, FZ0 + BAR, FZ1 - BAR
    MU, MZ = (GU0 + GU1) / 2, (GZ0 + GZ1) / 2             # mullion centre
    board_mats = {"up": SIDING, "north": WHITE_TRIM, "south": WHITE_TRIM, "west": WHITE_TRIM, "down": BACK}

    def u(v):
        return X + v

    with m.rotated("z", WIN_TILT, pivot):
        # framing underneath: corner stud, right stud (snapped long at the top), bottom plate
        m.bx((u(0), 0, 0), (u(1.5), YS, 16.0), TIMBER, label="stud_l")
        m.bx((u(WIN_STUD[0]), 0, 0), (u(WIN_STUD[1]), YS, 17.4), {"south": FRESH, "all": TIMBER}, label="stud_r")
        m.bx((u(1.5), 0, 0), (u(WIN_STUD[0]), YS, 1.5), TIMBER, label="plate")
        # green corner trim and base band (the house's corner posts and bottom band)
        m.bx((u(0), YS, 0), (u(2.0), YB + 0.6, 16.0), GREEN_TRIM, label="corner")
        m.bx((u(2.0), YS, 0), (u(15.2), YB + 0.4, rows[0]), {"east": FRESH, "all": GREEN_TRIM}, label="band")
        # siding courses, split round the window, the right ends broken off unevenly
        for i in range(6):
            z0, z1 = rows[i], rows[i + 1]
            e = ends[i]
            if FZ0 - 1e-6 <= z0 and z1 <= FZ1 + 1e-6:
                m.bx((u(2.0), YS, z0), (u(FU0), YB, z1), dict(board_mats, east=WHITE_TRIM), label=f"course{i}_l")
                lo, hi = (u(FU1), YS, z0), (u(e), YB, z1)
            else:
                lo, hi = (u(2.0), YS, z0), (u(e), YB, z1)
            m.bx(lo, hi, dict(board_mats, east=FRESH), label=f"course{i}")
            if i in COURSE_JAG:
                jag(m, "x", lo, hi, hi[0], +1, COURSE_JAG[i], board_mats, thin=(1,), label=f"course{i}_jag")
        # white window frame, glass panes (one gone), white glazing bars
        y0, y1 = YS, YB + 0.7
        m.bx((u(FU0), y0, FZ0), (u(FU1), y1, GZ0), WHITE_TRIM, label="frame_lo")
        m.bx((u(FU0), y0, GZ1), (u(FU1), y1, FZ1), WHITE_TRIM, label="frame_hi")
        m.bx((u(FU0), y0, GZ0), (u(GU0), y1, GZ1), WHITE_TRIM, label="frame_l")
        m.bx((u(GU1), y0, GZ0), (u(FU1), y1, GZ1), WHITE_TRIM, label="frame_r")
        gy0, gy1 = 1.9, 2.4
        m.bx((u(MU - 0.35), gy0, GZ0), (u(MU + 0.35), YB + 0.2, GZ1), WHITE_TRIM, label="bar_v")
        m.bx((u(GU0), gy0, MZ - 0.35), (u(MU - 0.35), YB + 0.2, MZ + 0.35), WHITE_TRIM, label="bar_h_l")
        m.bx((u(MU + 0.35), gy0, MZ - 0.35), (u(GU1), YB + 0.2, MZ + 0.35), WHITE_TRIM, label="bar_h_r")
        m.bx((u(GU0), gy0, GZ0), (u(MU - 0.35), gy1, MZ - 0.35), glass_pane(crack=(0.62, 0.38, (200, 300, 60))), label="pane_a")
        m.bx((u(MU + 0.35), gy0, GZ0), (u(GU1), gy1, MZ - 0.35), GLASS_OK, label="pane_b")
        m.bx((u(MU + 0.35), gy0, MZ + 0.35), (u(GU1), gy1, GZ1), glass_pane(crack=(0.25, 0.3, (40, 135))), label="pane_d")
        # pane c (upper left) is smashed: only shards left in the corners
        a0, a1, b0, b1 = GU0, MU - 0.35, MZ + 0.35, GZ1
        for k, (p0, p1, q0, q1) in enumerate(((a0, a0 + 1.3, b0, b0 + 1.6), (a0, a0 + 0.7, b0 + 1.6, b0 + 2.4), (a0 + 1.3, a0 + 2.1, b0, b0 + 0.7),
                                              (a1 - 0.8, a1, b1 - 1.2, b1), (a1 - 1.5, a1 - 0.8, b1 - 0.6, b1))):
            m.bx((u(p0), gy0, q0), (u(p1), gy1, q1), GLASS_OK, label=f"shard{k}")
        # green shutters either side, boards running up the wall; the left one lost half a board,
        # the right one is torn loose and lifted 22.5 degrees off the wall on its hinge
        sy0, sy1 = YB, YB + 1.0
        m.bx((u(2.0), sy0, FZ0), (u(3.3), sy1, FZ1), GREEN_PLANK, label="shutter_l1")
        m.bx((u(3.3), sy0, FZ0), (u(4.6), sy1, 11.0), GREEN_PLANK, label="shutter_l2")
        jag(m, "z", (u(3.3), sy0, FZ0), (u(4.6), sy1, 11.0), 11.0, +1, (0.9, 0.3), {"up": GREEN_PLANK, "east": GREEN_PLANK, "west": GREEN_PLANK}, label="shutter_l2_jag")
        m.bx((u(2.2), sy1, 5.2), (u(4.6), sy1 + 0.3, 5.9), RUST, label="shutter_l_strap")
        hinge = (u(14.8), sy0, 8.0)
        for k, (p0, p1) in enumerate(((14.8, 16.1), (16.1, 17.4))):
            m.bx((u(p0), sy0, FZ0), (u(p1), sy1, FZ1), GREEN_PLANK, "z", 22.5, hinge, label=f"shutter_r{k}")
        m.bx((u(14.8), sy1, 5.2), (u(17.2), sy1 + 0.3, 5.9), RUST, "z", 22.5, hinge, label="shutter_r_strap")
        m.bx((u(14.8), sy1, 11.5), (u(17.2), sy1 + 0.3, 12.2), RUST, "z", 22.5, hinge, label="shutter_r_strap2")
    # the stone the broken edge rests on: its top-left edge touches the underside of the right stud
    t = math.radians(WIN_TILT)
    cx, cy = X + WIN_CONTACT * math.cos(t), WIN_CONTACT * math.sin(t)
    m.bx((cx, 0, 4.4), (cx + 5.2, cy, 11.6), STONE, label="stone", skip=("down",))
    # a few bits of rubble and two glass shards on the ground
    m.bx((cx + 4.6, 0, 11.4), (cx + 6.4, 1.3, 13.0), STONE, "y", 22.5, label="rubble1", skip=("down",))
    m.bx((cx + 1.0, 0, 2.6), (cx + 2.6, 1.0, 4.2), STONE, "y", -22.5, label="rubble2", skip=("down",))
    m.bx((3.4, 0, 16.8), (5.0, 0.3, 17.8), GLASS_OK, "y", 45.0, label="glass_bit1", skip=("down",))
    m.bx((6.2, 0, -1.6), (7.4, 0.3, -0.8), GLASS_OK, "y", -22.5, label="glass_bit2", skip=("down",))
    return m


PIECES = (house_piece_beam, house_piece_door, house_piece_window)


# --------------------------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------------------------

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


def check_placement(name, els):
    """Lowest point on the ground, 1-1.5 blocks long, centred on x=8 / z=8 (world corners, after rotation)."""
    pts = [p for e in els for p in corners(e)]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    assert -0.05 <= lo[1] <= 0.05, (name, "lowest point not on the ground", lo[1])
    span = max(hi[0] - lo[0], hi[2] - lo[2])
    assert 16 <= span <= 24, (name, "length outside 1-1.5 blocks", span)
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    assert abs(cx - 8) <= 1.5 and abs(cz - 8) <= 1.5, (name, "not centred on 8/8", cx, cz)
    return lo, hi


def check_coplanar(name, els):
    """Faces facing the same way in the same plane and overlapping z-fight. Only boxes with the same rotation
    can be compared exactly (Model.zfix already fixes the unrotated ones)."""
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


def check_window_contact(els):
    """The stone's top-left edge must touch the right stud's underside (no gap, no overlap)."""
    st = next(e for e in els if e["name"] == "stone")
    sd = next(e for e in els if e["name"] == "stud_r")
    r = sd["rotation"]
    t = math.radians(r["angle"])
    ox, oy = r["origin"][0], r["origin"][1]
    x = st["from"][0]
    # height of the stud's bottom plane (y = from_y before rotation) above x, after the rotation about z
    d = (x - ox - (sd["from"][1] - oy) * -math.sin(t)) / math.cos(t)
    y_under = oy + d * math.sin(t) + (sd["from"][1] - oy) * math.cos(t)
    u_local = ox + d
    assert sd["from"][0] - 1e-6 <= u_local <= sd["to"][0] + 1e-6, ("stone not under the stud", u_local, sd["from"][0], sd["to"][0])
    gap = y_under - st["to"][1]
    assert abs(gap) < 0.05, ("stone does not touch the stud", gap)
    return gap


def check_display(B, base, m, disp):
    assert disp == B["display_for"](m)
    if not base:
        return "not compared (no --base)"
    out = []
    for ref in ("crow_flap_up", "deco_scarecrow"):
        live = base.model(ref)
        els = live["elements"]

        class Ex:
            @staticmethod
            def extents():
                return tuple((min(e["from"][k] for e in els), max(e["to"][k] for e in els)) for k in range(3))

        assert B["display_for"](Ex) == live["display"], (ref, "live display is not display_for")
        assert set(live["display"]) == set(disp), (ref, "display keys differ", sorted(live["display"]), sorted(disp))
        out.append(ref)
    return "same convention as " + " / ".join(out)


def palette_report(base):
    """Every palette colour must appear (within a small distance) in the live farmhouse textures."""
    if not base:
        return []
    cols = set()
    for n in ("farmhouse_t1", "farmhouse_broken"):
        im = base.texture(n)
        cols |= {p[:3] for p in im.getdata() if p[3] == 255}
    lines = []
    for label, h in PALETTE.items():
        c = rgb(h)
        dmin = min(math.dist(c, q) for q in cols)
        assert dmin <= 14, (label, h, "not found in the live farmhouse textures", round(dmin, 1))
        lines.append(f"  {label:17s} {h}  nearest farmhouse texel {dmin:4.1f}")
    for label, h in ACCENTS.items():
        dmin = min(math.dist(rgb(h), q) for q in cols)
        lines.append(f"  {label:17s} {h}  accent (nearest farmhouse texel {dmin:4.1f})")
    return lines


# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------

def snap_alpha(img):
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a not in (0, 255):
                px[x, y] = (r, g, b, 255) if a >= 128 else (0, 0, 0, 0)
    return img


def emit(B, assets, m, written, base):
    NS = B["NS"]
    atlas, els = m.finalize()
    snap_alpha(atlas)
    check_elements(m.name, els)
    lo, hi = check_placement(m.name, els)
    check_coplanar(m.name, els)
    check_texture(m.name, atlas, els)
    extra = ""
    if m.name == "house_piece_window":
        extra = f" stone gap={check_window_contact(els):+.3f}"
    disp = B["display_for"](m)
    disp_note = check_display(B, base, m, disp)
    if base:
        for rel in (f"models/item/{m.name}.json", f"items/{m.name}.json", f"textures/item/{m.name}.png"):
            if base.has(rel):
                print(f"  note: live pack already has {rel}")
    tex_dir = os.path.join(assets, "textures", "item")
    os.makedirs(tex_dir, exist_ok=True)
    atlas.save(os.path.join(tex_dir, f"{m.name}.png"))
    tex = {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}
    B["write_json"](os.path.join(assets, "models", "item", f"{m.name}.json"), {"textures": tex, "elements": els, "display": disp})
    B["write_json"](os.path.join(assets, "items", f"{m.name}.json"), B["item_def"](m.name))
    written += [f"textures/item/{m.name}.png", f"models/item/{m.name}.json", f"items/{m.name}.json"]
    B["cull_faces"](els, ["body"] * len(els))
    size = [round((hi[k] - lo[k]) / 16, 2) for k in range(3)]
    rots = sorted({(e["rotation"]["axis"], e["rotation"]["angle"]) for e in els if "rotation" in e})
    print(f"{m.name:20s} els={len(els):3d} atlas={atlas.width} zfix={getattr(m, 'zfixed', 0)} size(blocks x,y,z)={size} "
          f"y={lo[1]:+.2f}..{hi[1]:.2f} centre=({(lo[0] + hi[0]) / 2:.2f}, {(lo[2] + hi[2]) / 2:.2f}){extra}")
    print(f"  rotations {rots}; display: {disp_note}")


def verify_written(assets, names):
    """Item definition -> model -> texture chain resolves inside the overlay."""
    for n in names:
        item = json.load(open(os.path.join(assets, "items", f"{n}.json")))
        mid = item["model"]["model"]
        assert item["model"]["type"] == "minecraft:model" and mid == f"harvestmc:item/{n}", (n, item)
        model = json.load(open(os.path.join(assets, "models", "item", mid.split("/", 1)[1] + ".json")))
        for key in ("0", "particle"):
            tid = model["textures"][key]
            assert os.path.exists(os.path.join(assets, "textures", tid.split(":", 1)[1] + ".png")), (n, tid)
        assert all(f["texture"] == "#0" for e in model["elements"] for f in e["faces"].values()), n


def main():
    args = sys.argv[1:]
    base_path = None
    if "--base" in args:
        i = args.index("--base")
        base_path = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    out = os.path.abspath(args[0]) if args else os.path.join(HERE, "..", "pack_v4")
    only = set(args[1:])
    base = Base(base_path) if base_path else None
    assets = os.path.join(out, "assets", "harvestmc")
    _selftest()
    B = load_build_helpers(assets)
    written, names = [], []
    for fn in PIECES:
        m = fn()
        if only and m.name not in only:
            continue
        emit(B, assets, m, written, base)
        names.append(m.name)
    verify_written(assets, names)
    for line in palette_report(base):
        print(line)
    print("files", len(written))


if __name__ == "__main__":
    main()
