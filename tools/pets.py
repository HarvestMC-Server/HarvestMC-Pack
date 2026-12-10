"""Pets: little farm animals that follow their owner, and the eggs they hatch from.

Four animals shaped like the user's reference pictures of baby farm animals (cow, pig, lamb, chick): a big head as
wide as the body, a short boxy body, stubby legs and plain black eyes, coats in pixel noise. Models: pet_<animal>,
the face is -z. Rarity is shown by the plugin (sparkles, glow, name colour), not by the model.

Eggs: pet_egg_farm (cream with brown speckles and a green band) and pet_egg_golden (gold with white sparkles), each
with two cracked stages for the hatching animation (pet_egg_<kind>_crack1/2), and pet_nest, a straw ring the egg
sits in while it hatches.

Standalone: python3 pets.py <out dir> [--previews <dir>]. Original art painted in code (lib.py's Model packer), in the
style of the references, not copied from them.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw  # noqa: E402
from lib import Model, P, ov_draw, rgb, clamp, DENSITY  # noqa: E402

NS = "harvestmc"


# ---------------------------------------------------------------------------------------------------------------
# Painters: one logical pixel per half unit... no: per unit, drawn as DENSITY x DENSITY texture pixels, so faces look
# like chunky pixel art. Each pixel varies a little, top rows are lighter and bottom rows darker.
def shade(c, f):
    return tuple(clamp(v * f) for v in rgb(c))


def blocky(base, spot=None, cell=3.0, thr=0.62, var=0.05, edge=0.06, seed=0):
    def f(ctx):
        w, h = max(1, math.ceil(ctx.w - 1e-6)), max(1, math.ceil(ctx.h - 1e-6))   # ceil: a 2.5-wide face needs 3 cells, or its last pixels stay see-through
        r = random.Random(seed * 7919 + ctx.rng.randint(0, 10 ** 6))
        grid = None
        if spot:
            gw, gh = int(w / cell) + 3, int(h / cell) + 3
            g = [[r.random() for _ in range(gw)] for _ in range(gh)]
            grid = []
            for y in range(h):
                row = []
                for x in range(w):
                    fx, fy = x / cell, y / cell
                    ix, iy = int(fx), int(fy)
                    tx, ty = fx - ix, fy - iy
                    a = g[iy][ix] * (1 - tx) + g[iy][ix + 1] * tx
                    b = g[iy + 1][ix] * (1 - tx) + g[iy + 1][ix + 1] * tx
                    row.append(a * (1 - ty) + b * ty)
                grid.append(row)
        img = Image.new("RGBA", (ctx.pw, ctx.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for y in range(h):
            for x in range(w):
                c = spot if grid and grid[y][x] > thr else base
                k = 1 + r.uniform(-var, var)
                if ctx.face not in ("up", "down"):
                    if y == 0:
                        k += edge
                    elif y == h - 1:
                        k -= edge
                elif ctx.face == "down":
                    k -= 0.12
                d.rectangle([x * DENSITY, y * DENSITY, (x + 1) * DENSITY - 1, (y + 1) * DENSITY - 1], fill=shade(c, k) + (255,))
        return img
    return f


def px_rect(d, ctx, x, y, w, h, color):
    """A rectangle in units on the face (x from the face's left, y from its top)."""
    d.rectangle([round(x * DENSITY), round(y * DENSITY), round((x + w) * DENSITY) - 1, round((y + h) * DENSITY) - 1], fill=rgb(color) + (255,))


def drawn(fn):
    return ov_draw(lambda d, ctx, img: fn(d, ctx))


# ---------------------------------------------------------------------------------------------------------------
# The animals, shaped like the user's reference pictures of baby farm animals: a big head as wide as the body and
# taller than it, a short boxy body and stubby legs, plain black eyes. Painted in code, not copied.
PALETTES = {
    "cow": {"coat": "#6a3a22", "coat2": "#57301c", "patch": "#ece3d6", "muzzle": "#e8b4ac", "lip": "#f2cdc6",
            "nostril": "#3b2219", "horn": "#d9c9a2", "sock": "#e6dccd", "ear_in": "#e29aa3"},
    "pig": {"skin": "#f19db3", "dark": "#e07f9b", "light": "#f7b6c8", "snout": "#f6b0c2", "nostril": "#a8506c",
            "hoof": "#d98299"},
    "lamb": {"wool": "#efece5", "wool2": "#d8d3c9", "face": "#2c2a31", "face2": "#3a3840", "ear_in": "#e58aa3",
             "eye": "#0e0d10", "eye_ring": "#e4e1ea"},
    "chick": {"body": "#c9773b", "dark": "#a95a28", "light": "#dd9351", "comb": "#d0302b", "comb2": "#a8221f",
              "beak": "#f2b733", "beak2": "#d6951f", "leg": "#f0a830", "tail": "#8f4a20"},
}
EYE = "#111014"


def coat(base, dark=None, light=None, cell=2.2, var=0.06, seed=0, thr_dark=0.68, thr_light=0.7):
    def f(ctx):
        w, h = max(1, math.ceil(ctx.w - 1e-6)), max(1, math.ceil(ctx.h - 1e-6))   # ceil: a 2.5-wide face needs 3 cells, or its last pixels stay see-through
        r = random.Random(seed * 7919 + ctx.rng.randint(0, 10 ** 6))

        def noise():
            gw, gh = int(w / cell) + 3, int(h / cell) + 3
            g = [[r.random() for _ in range(gw)] for _ in range(gh)]
            out = []
            for y in range(h):
                row = []
                for x in range(w):
                    fx, fy = x / cell, y / cell
                    ix, iy = int(fx), int(fy)
                    tx, ty = fx - ix, fy - iy
                    a = g[iy][ix] * (1 - tx) + g[iy][ix + 1] * tx
                    b = g[iy + 1][ix] * (1 - tx) + g[iy + 1][ix + 1] * tx
                    row.append(a * (1 - ty) + b * ty)
                out.append(row)
            return out
        nd = noise() if dark else None
        nl = noise() if light else None
        img = Image.new("RGBA", (ctx.pw, ctx.ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for y in range(h):
            for x in range(w):
                c = base
                if nd and nd[y][x] > thr_dark:
                    c = dark
                elif nl and nl[y][x] > thr_light:
                    c = light
                k = 1 + r.uniform(-var, var)
                if ctx.face == "down":
                    k -= 0.14
                elif ctx.face != "up" and y == h - 1:
                    k -= 0.05
                d.rectangle([x * DENSITY, y * DENSITY, (x + 1) * DENSITY - 1, (y + 1) * DENSITY - 1], fill=shade(c, k) + (255,))
        return img
    return f


def eyes(*rects, color=EYE):
    return drawn(lambda d, ctx: [px_rect(d, ctx, x, y, w, h, color) for (x, y, w, h) in rects])


def legs(m, xs, zs, top, mat, foot, w=2.5, d=2.5, foot_h=1.4):
    """Four legs, each its own part (leg0 left front, leg1 left back, leg2 right front, leg3 right back)."""
    prev, i = m.cur, 0
    for x in xs:
        for z in zs:
            m.p(f"leg{i}")
            m.box((x - w / 2, foot_h, z - d / 2), (x + w / 2, top, z + d / 2), mat)
            m.box((x - w / 2, 0, z - d / 2), (x + w / 2, foot_h, z + d / 2), foot, skip=())
            i += 1
    m.p(prev)


def cow():
    p = PALETTES["cow"]
    m = Model("pet_cow", 301)
    body = coat(p["coat"], p["patch"], p["coat2"], cell=3.0, seed=1, thr_dark=0.64, thr_light=0.62)
    m.p("body")
    m.box((-4, 4, -3), (4, 11, 7), body, skip=())
    legs(m, (-2.5, 2.5), (-1.2, 5.0), 4.4, coat(p["coat"], None, p["coat2"], seed=2), coat(p["sock"], seed=3))
    m.p("tail")
    m.box((-0.5, 7.6, 7), (0.5, 10.4, 7.9), coat(p["coat"]))                        # tail
    m.box((-0.8, 6.4, 7.1), (0.8, 7.8, 8.1), coat(p["coat2"], seed=4))               # its tuft
    m.p("head")
    blaze_front = drawn(lambda d, ctx: (px_rect(d, ctx, 3.0, 0, 3.0, 1.0, p["patch"]), px_rect(d, ctx, 3.5, 1.0, 2.0, 2.0, p["patch"]),
                                         px_rect(d, ctx, 4.0, 3.0, 1.0, 0.8, p["patch"])))
    blaze_top = drawn(lambda d, ctx: (px_rect(d, ctx, 2.0, 0, 5.0, ctx.h, p["patch"]), px_rect(d, ctx, 1.0, 1.5, 1.0, 3.0, p["patch"]),
                                       px_rect(d, ctx, 7.0, 0.8, 1.0, 2.0, p["patch"])))
    head = coat(p["coat"], None, p["coat2"], seed=5)
    front = P(coat(p["coat"], None, p["coat2"], seed=6), blaze_front, eyes((1.2, 2.8, 1.6, 2.4), (6.2, 2.8, 1.6, 2.4)))
    m.box((-4.5, 7, -9), (4.5, 15, -2), {"north": front, "up": P(head, blaze_top), "all": head}, skip=())
    muzzle = P(coat(p["muzzle"], None, p["lip"], seed=7),
               drawn(lambda d, ctx: (px_rect(d, ctx, 0.8, 0.6, 1.2, 1.0, p["nostril"]), px_rect(d, ctx, 4.0, 0.6, 1.2, 1.0, p["nostril"]),
                                     px_rect(d, ctx, 0.4, 2.2, ctx.w - 0.8, 0.8, p["lip"]))))
    m.box((-3, 7.2, -10.4), (3, 10.2, -9), {"north": muzzle, "all": coat(p["muzzle"], seed=8)}, skip=())
    for s in (-1, 1):
        m.box((s * 3.4 - 0.8, 15, -6.6), (s * 3.4 + 0.8, 16.6, -5.0), coat(p["horn"], seed=9))       # stubby horns
        m.box((s * 3.4 - 0.8 + s * 0.6, 16.6, -6.6), (s * 3.4 + 0.8 + s * 0.6, 17.6, -5.0), coat(p["horn"], seed=12))
        ear = {"north": coat(p["ear_in"], seed=10), "all": coat(p["coat"], seed=11)}
        m.box((s * 4.5 - (2.4 if s < 0 else 0), 12.0, -6.6), (s * 4.5 + (2.4 if s > 0 else 0), 13.6, -5.0), ear, skip=())
    m.p("body")
    return m


def pig():
    p = PALETTES["pig"]
    m = Model("pet_pig", 302)
    skin = lambda seed: coat(p["skin"], p["dark"], p["light"], cell=2.0, seed=seed, thr_dark=0.66, thr_light=0.7)
    m.p("body")
    m.box((-4, 4, -3), (4, 11, 7), skin(1), skip=())
    legs(m, (-2.4, 2.4), (-1.0, 4.8), 4.2, skin(2), coat(p["hoof"], seed=3), w=3.0, d=3.0, foot_h=1.0)
    m.p("tail")
    m.box((-0.5, 8.6, 7), (0.5, 9.6, 8.2), coat(p["dark"]))                          # curly tail
    m.box((-0.5, 9.6, 7.6), (0.5, 10.6, 8.6), coat(p["dark"]))
    m.p("head")
    front = P(skin(4), eyes((1.2, 2.4, 1.6, 2.6), (6.2, 2.4, 1.6, 2.6)))
    m.box((-4.5, 5, -9), (4.5, 13.6, -2), {"north": front, "all": skin(5)}, skip=())
    snout = P(coat(p["snout"], None, p["light"], seed=6),
              drawn(lambda d, ctx: (px_rect(d, ctx, 1.0, 1.0, 1.0, 1.2, p["nostril"]), px_rect(d, ctx, 3.0, 1.0, 1.0, 1.2, p["nostril"]))))
    m.box((-2.5, 6.0, -10.2), (2.5, 9.2, -9), {"north": snout, "all": coat(p["snout"], seed=7)}, skip=())
    for s in (-1, 1):                                                                 # big floppy ears over the front corners
        ear = {"up": skin(8), "north": coat(p["dark"], seed=9), "all": coat(p["dark"], None, p["skin"], seed=10)}
        m.box((s * 2.0 - (3.6 if s < 0 else 0), 12.4, -9.8), (s * 2.0 + (3.6 if s > 0 else 0), 13.8, -5.4), ear,
              rot=("x", 22.5, (s * 3.8, 13.8, -5.4)), skip=())
    m.p("body")
    return m


def lamb():
    p = PALETTES["lamb"]
    m = Model("pet_lamb", 303)
    wool = lambda seed: coat(p["wool"], p["wool2"], cell=1.8, var=0.03, seed=seed, thr_dark=0.7)
    m.p("body")
    m.box((-4.5, 4.2, -3.4), (4.5, 11.6, 6.8), wool(1), skip=())
    legs(m, (-2.5, 2.5), (-1.4, 4.8), 4.6, coat(p["face"], None, p["face2"], seed=2), coat(p["face2"], seed=3), w=2.3, d=2.3, foot_h=0.8)
    m.p("tail")
    m.box((-1.3, 8.6, 6.8), (1.3, 10.8, 8.0), wool(4))                               # tail puff
    m.p("head")
    face = P(coat(p["face"], None, p["face2"], seed=5),
             drawn(lambda d, ctx: (px_rect(d, ctx, 0.8, 1.4, 1.0, 1.8, p["eye_ring"]), px_rect(d, ctx, 1.8, 1.4, 1.0, 1.8, p["eye"]),
                                   px_rect(d, ctx, 4.2, 1.4, 1.0, 1.8, p["eye"]), px_rect(d, ctx, 5.2, 1.4, 1.0, 1.8, p["eye_ring"]))))
    m.box((-3.5, 6.2, -8.6), (3.5, 12.0, -2.4), {"north": face, "all": coat(p["face"], None, p["face2"], seed=6)}, skip=())
    m.box((-4.0, 11.4, -9.0), (4.0, 14.6, -2.0), wool(7), skip=())                    # the wool cap on its head
    for s in (-1, 1):                                                                  # ears hanging down at the sides
        ear = {"north": coat(p["ear_in"], seed=8), "all": coat(p["face"], seed=9)}
        m.box((s * 3.5 - (2.2 if s < 0 else 0), 8.6, -6.6), (s * 3.5 + (2.2 if s > 0 else 0), 10.0, -5.2), ear,
              rot=("z", s * 22.5, (s * 3.5, 10.0, -5.9)), skip=())
    m.p("body")
    return m


def chick():
    p = PALETTES["chick"]
    m = Model("pet_chick", 304)
    feathers = lambda seed: coat(p["body"], p["dark"], p["light"], cell=1.8, seed=seed, thr_dark=0.7, thr_light=0.68)
    m.p("body")
    m.box((-3.2, 3, -2.6), (3.2, 9.4, 4.6), feathers(1), skip=())
    for s in (-1, 1):                                                                 # wing stubs (wing0 left, wing1 right)
        m.p("wing0" if s < 0 else "wing1")
        m.box((s * 3.2 - (0.9 if s < 0 else 0), 4.4, -1.4), (s * 3.2 + (0.9 if s > 0 else 0), 8.2, 3.6), coat(p["dark"], None, p["body"], seed=2))
    m.p("tail")
    m.box((-1.6, 8.2, 4.6), (1.6, 11.6, 6.0), coat(p["tail"], None, p["dark"], seed=3))  # tail tuft
    for s in (-1, 1):                                                                 # legs and toes (leg0 left, leg1 right)
        m.p("leg0" if s < 0 else "leg1")
        m.box((s * 1.4 - 0.45, 0.6, 0.6), (s * 1.4 + 0.45, 3.0, 1.5), coat(p["leg"], seed=4))
        m.box((s * 1.4 - 0.9, 0.0, -0.8), (s * 1.4 + 0.9, 0.6, 1.6), coat(p["leg"], seed=5), skip=())
    m.p("head")
    front = P(feathers(6), eyes((0.4, 1.4, 1.1, 1.8), (4.0, 1.4, 1.1, 1.8)))
    m.box((-2.75, 8.2, -4.8), (2.75, 13.4, -0.4), {"north": front, "all": feathers(7)}, skip=())
    comb = {"all": coat(p["comb"], None, p["comb2"], seed=8)}
    m.box((-1.4, 13.4, -4.6), (1.4, 15.4, -0.8), comb)                                  # a big red comb
    m.box((-1.4, 15.4, -3.8), (1.4, 16.6, -1.8), comb)
    beak = {"north": coat(p["beak"], seed=9), "down": coat(p["beak2"], seed=10), "all": coat(p["beak"], None, p["beak2"], seed=11)}
    m.box((-1.6, 10.0, -6.8), (1.6, 11.6, -4.8), beak, skip=())
    m.box((-0.8, 8.4, -5.8), (0.8, 10.0, -4.8), coat(p["comb"], seed=12), skip=())     # wattle
    m.p("body")
    return m


ANIMALS = {"cow": cow, "pig": pig, "lamb": lamb, "chick": chick}


# ---------------------------------------------------------------------------------------------------------------
# Eggs and the nest.
EGG = [(5.0, 0.0, 0.6), (6.4, 0.6, 1.8), (7.0, 1.8, 4.2), (6.6, 4.2, 5.8), (5.8, 5.8, 7.2), (4.6, 7.2, 8.4), (3.0, 8.4, 9.3)]   # (width, y0, y1)


def egg_mat(kind, crack, layer):
    if kind == "golden":
        base, spot, band = "#f4c430", "#fff8d8", None
    else:
        base, spot, band = "#f6ecd6", "#9a6a3c", "#5fb257"

    def extra(d, ctx):
        r = random.Random(layer * 31 + len(ctx.face))
        if band and layer == 3 and ctx.face not in ("up", "down"):
            px_rect(d, ctx, 0, 0.3, ctx.w, 1.0, band)
        if kind == "golden" and ctx.face not in ("up", "down"):
            for _ in range(2):
                x, y = r.uniform(0.5, max(0.6, ctx.w - 1.5)), r.uniform(0.2, max(0.3, ctx.h - 1.2))
                px_rect(d, ctx, x, y + 0.5, 1.0, 0.5, "#ffffff")
                px_rect(d, ctx, x + 0.25, y, 0.5, 1.5, "#ffffff")
        if crack and ctx.face not in ("up", "down") and layer in ((2, 3, 4) if crack == 1 else (1, 2, 3, 4, 5)):
            x = ctx.w * (0.3 if ctx.face in ("north", "east") else 0.55)
            y = 0.0
            pts = [(x, y)]
            while y < ctx.h:
                x += r.choice((-0.7, 0.7))
                y += 0.7
                pts.append((x, y))
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                d.line([(ax * DENSITY, ay * DENSITY), (bx * DENSITY, by * DENSITY)], fill=(60, 36, 20, 255), width=1)
            if crack == 2:
                x2 = ctx.w * 0.8
                d.line([(x2 * DENSITY, 0), ((x2 - 0.7) * DENSITY, 0.7 * DENSITY), (x2 * DENSITY, 1.4 * DENSITY),
                        ((x2 - 0.7) * DENSITY, 2.1 * DENSITY)], fill=(60, 36, 20, 255), width=1)
    spot_c = None if kind == "golden" else spot
    return P(blocky(base, spot_c, cell=1.6, thr=0.8, var=0.03, seed=layer), drawn(extra))


def egg(kind, crack=0):
    name = f"pet_egg_{kind}" + (f"_crack{crack}" if crack else "")
    m = Model(name, 310 + crack)
    for i, (w, y0, y1) in enumerate(EGG):
        m.box((-w / 2, y0, -w / 2), (w / 2, y1, w / 2), egg_mat(kind, crack, i), skip=() if i == 0 else ("down",))
    return m


def shell(kind):
    """A piece of broken shell (pet_egg_<kind>_shell): a curved bit with a jagged top edge, for the burst."""
    m = Model(f"pet_egg_{kind}_shell", 330)
    mat = egg_mat(kind, 0, 3)
    inner = blocky("#fffaf0" if kind != "golden" else "#fff3c4", None, seed=4)
    m.box((-2.2, 0, -0.35), (2.2, 2.6, 0.35), {"south": inner, "all": mat}, skip=())
    m.box((-3.2, 0, 0.35), (-2.2, 2.0, 1.4), {"east": inner, "all": mat}, skip=())            # curling round
    m.box((2.2, 0, 0.35), (3.2, 2.0, 1.4), {"west": inner, "all": mat}, skip=())
    m.box((-1.8, 2.6, -0.35), (-0.4, 3.6, 0.35), {"south": inner, "all": mat}, skip=())       # jagged teeth
    m.box((0.6, 2.6, -0.35), (1.6, 3.2, 0.35), {"south": inner, "all": mat}, skip=())
    return m


def nest():
    m = Model("pet_nest", 320)
    straw = blocky("#e2bf55", "#c49634", cell=1.5, thr=0.55, seed=1)
    for (x0, z0, x1, z1) in ((-6, -6, 6, -3.6), (-6, 3.6, 6, 6), (-6, -3.6, -3.6, 3.6), (3.6, -3.6, 6, 3.6)):
        m.box((x0, 0, z0), (x1, 2.6, z1), straw, skip=())
    m.box((-3.6, 0, -3.6), (3.6, 0.8, 3.6), blocky("#c49634", seed=2), skip=())
    r = random.Random(5)
    for _ in range(8):
        a = r.uniform(0, math.tau)
        x, z = math.cos(a) * 5.4, math.sin(a) * 5.4
        m.box((x - 0.3, 2.4, z - 0.3), (x + 0.3, 3.4, z + 0.3), blocky("#f3d77a", seed=3))
    return m


def all_models():
    out = [ANIMALS[a]() for a in ANIMALS]
    for kind in ("farm", "golden"):
        out += [egg(kind, c) for c in (0, 1, 2)]
        out.append(shell(kind))
    out.append(nest())
    return out


# ---------------------------------------------------------------------------------------------------------------
def display_for(m):
    (x0, x1), (y0, y1), (z0, z1) = m.extents()
    ex, ey, ez = x1 - x0, y1 - y0, z1 - z0
    fit = max(ey * 0.866 + math.hypot(ex, ez) * 0.5, (ex + ez) * 0.707)
    s = round(min(1.6, 15.0 / fit), 3)
    ty = round((8 - (y0 + y1) / 2) * s, 3)
    return {
        # in a slot the animal looks out at you, turned a little
        "gui": {"rotation": [20, 145, 0], "translation": [0, ty, 0], "scale": [s, s, s]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.5, 0.5, 0.5]},
        "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
        "head": {"rotation": [0, 180, 0], "translation": [0, 8, 0], "scale": [0.8, 0.8, 0.8]},
        "thirdperson_righthand": {"rotation": [0, 135, 0], "translation": [0, 2, 1], "scale": [0.45, 0.45, 0.45]},
        "firstperson_righthand": {"rotation": [0, 135, 0], "translation": [2, 3, 0], "scale": [0.45, 0.45, 0.45]},
    }


def write_assets(out):
    a = os.path.join(out, "assets", NS)
    for d in ("models/item", "items", "textures/item"):
        os.makedirs(os.path.join(a, d), exist_ok=True)
    models = all_models()
    for m in models:
        atlas, els = m.finalize()
        apx = atlas.load()
        for y in range(atlas.height):
            for x in range(atlas.width):
                r_, g_, b_, a_ = apx[x, y]
                if a_ not in (0, 255):
                    apx[x, y] = (r_, g_, b_, 255) if a_ >= 128 else (0, 0, 0, 0)
        atlas.save(os.path.join(a, "textures/item", f"{m.name}.png"))
        with open(os.path.join(a, "models/item", f"{m.name}.json"), "w") as f:
            json.dump({"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": els,
                       "display": display_for(m)}, f, indent=1)
        with open(os.path.join(a, "items", f"{m.name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{m.name}"}}, f, indent=2)
        if m.name.replace("pet_", "") in ANIMALS:
            write_parts(a, m, els)
    return models


def write_parts(a, m, els):
    """The animal again in pieces, pet_<animal>_<part> (body, head, leg0.., tail, wing0..): the same texture and the
    same coordinates as the whole model, so the plugin stacks them at one spot and turns each about its own joint
    (the joints are in the plugin's config, pets.animals.<animal>.rig)."""
    names = []
    for part in dict.fromkeys(m.parts):
        sub = [e for e, p in zip(els, m.parts) if p == part]
        name = f"{m.name}_{part}"
        with open(os.path.join(a, "models/item", f"{name}.json"), "w") as f:
            json.dump({"textures": {"0": f"{NS}:item/{m.name}", "particle": f"{NS}:item/{m.name}"}, "elements": sub,
                       "display": display_for(m)}, f, indent=1)
        with open(os.path.join(a, "items", f"{name}.json"), "w") as f:
            json.dump({"model": {"type": "minecraft:model", "model": f"{NS}:item/{name}"}}, f, indent=2)
        names.append(f"{part}({len(sub)})")
    print(m.name, "parts:", " ".join(names))


def previews(models, out):
    from render import render
    os.makedirs(out, exist_ok=True)
    by = {m.name: m for m in models}
    tiles = []
    for yaw in (325, 35):
        for a in ANIMALS:
            m = by[f"pet_{a}"]
            tiles.append(render(m.els, m.atlas, yaw=yaw, pitch=14, scale=14, size=(260, 260), bg=(46, 58, 46, 255)))
    for kind in ("farm", "golden"):
        for c in ("", "_crack1", "_crack2"):
            m = by[f"pet_egg_{kind}{c}"]
            tiles.append(render(m.els, m.atlas, yaw=325, pitch=18, scale=13, size=(260, 260), bg=(46, 58, 46, 255)))
    for kind in ("farm", "golden"):
        m = by[f"pet_egg_{kind}_shell"]
        tiles.append(render(m.els, m.atlas, yaw=325, pitch=18, scale=20, size=(260, 260), bg=(46, 58, 46, 255)))
    m = by["pet_nest"]
    tiles.append(render(m.els, m.atlas, yaw=215, pitch=30, scale=13, size=(260, 260), bg=(46, 58, 46, 255)))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * 260, rows * 260), (46, 58, 46, 255))
    for i, t in enumerate(tiles):
        sheet.alpha_composite(t, ((i % cols) * 260, (i // cols) * 260))
    sheet.save(os.path.join(out, "pets.png"))


if __name__ == "__main__":
    ms = write_assets(sys.argv[1])
    if "--previews" in sys.argv:
        previews(ms, sys.argv[sys.argv.index("--previews") + 1])
    print(len(ms), "models")
