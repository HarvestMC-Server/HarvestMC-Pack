#!/usr/bin/env python3
"""HarvestMC farm-animal entity textures (Minecraft 26.2, TEMPERATE variants).

Paints new 4x-resolution textures for the vanilla cow / pig / chicken / sheep
models (adult + the 26.x baby models) on the unchanged vanilla UV layout.

The vanilla PNGs are read ONLY for their alpha masks (which pixels are opaque).
Every colour is painted here from scratch: each texel is mapped back onto the
3D surface of its model box (box geometry below is taken from the 26.2 client
model classes), and patterns, shading, fur, faces etc. are evaluated on that
surface, so seams line up and features land on the right face.

Usage:
    python -I -B animal_textures.py <vanilla entity dir> <out dir> [--previews DIR]

<vanilla entity dir> is .../assets/minecraft/textures/entity (with cow/, pig/,
chicken/, sheep/ inside). Textures are written to <out dir> with the same
relative paths. Deterministic (fixed seeds), no network.
"""
import argparse
import colorsys
import math
import os

import numpy as np
from PIL import Image, ImageDraw

S = 4  # output scale: every vanilla texel becomes S x S texels
HP = math.pi / 2

# ---------------------------------------------------------------------------
# Model geometry (26.2 client: CowModel, BabyCowModel, PigModel, BabyPigModel,
# SheepModel, SheepFurModel, BabySheepModel, AdultChickenModel,
# BabyChickenModel). Units are model pixels, y points DOWN, the head faces -z.
#   parts: name -> (pivot xyz, xRot, parent)
#   cubes: (label, part, u, v, origin xyz, size whd, inflate, mirror)
# The first cube of a shared UV region is the one the painter "paints on".
# ---------------------------------------------------------------------------


def _quad_legs(prefix_pos, u, v, org, size, mirror_left=False, mirror_right=False, grow=0.0, label="leg"):
    parts, cubes = {}, []
    for name, pos in prefix_pos:
        parts[name] = (pos, 0.0, None)
    for name, pos in prefix_pos:
        m = mirror_left if name.startswith("left") else mirror_right
        cubes.append((label, name, u, v, org, size, grow, m))
    # painting reference = first non-mirrored leg
    cubes.sort(key=lambda c: c[7])
    return parts, cubes


def _model(tex, parts, cubes):
    return {"tex": tex, "parts": parts, "cubes": cubes}


def _build_models():
    M = {}
    # --- adult cow (64x64) ---
    lp, lc = _quad_legs([("right_front_leg", (-4, 12, -5)), ("left_front_leg", (4, 12, -5)),
                         ("right_hind_leg", (-4, 12, 7)), ("left_hind_leg", (4, 12, 7))],
                        0, 16, (-2, 0, -2), (4, 12, 4), mirror_left=True)
    parts = {"head": ((0, 4, -8), 0.0, None), "body": ((0, 5, 2), HP, None)}
    parts.update(lp)
    M["cow"] = _model((64, 64), parts, [
        ("head", "head", 0, 0, (-4, -4, -6), (8, 8, 6), 0, False),
        ("muzzle", "head", 1, 33, (-3, 1, -7), (6, 3, 1), 0, False),
        ("horn", "head", 22, 0, (-5, -5, -5), (1, 3, 1), 0, False),
        ("horn", "head", 22, 0, (4, -5, -5), (1, 3, 1), 0, False),
        ("body", "body", 18, 4, (-6, -10, -7), (12, 18, 10), 0, False),
        ("udder", "body", 52, 0, (-2, 2, -8), (4, 6, 1), 0, False),
    ] + lc)
    # --- baby cow (64x64) ---
    M["cow_baby"] = _model((64, 64), {
        "head": ((0, 13.569, -5.1667), 0.0, None), "body": ((3, 19, -5), 0.0, None),
        "right_front_leg": ((-2.5, 18, -3.5), 0.0, None), "left_front_leg": ((2.5, 18, -3.5), 0.0, None),
        "right_hind_leg": ((-2.5, 18, 3.5), 0.0, None), "left_hind_leg": ((2.5, 18, 3.5), 0.0, None),
    }, [
        ("head", "head", 0, 18, (-3, -4.569, -4.8333), (6, 6, 5), 0, False),
        ("horn", "head", 8, 29, (3, -5.569, -3.8333), (1, 2, 1), 0, False),
        ("horn", "head", 4, 29, (-4, -5.569, -3.8333), (1, 2, 1), 0, True),
        ("muzzle", "head", 12, 29, (-2, -1.569, -5.8333), (4, 3, 1), 0, False),
        ("body", "body", 0, 0, (-7, -7, -1), (8, 6, 12), 0, False),
        ("leg", "right_front_leg", 22, 18, (-1.5, 0, -1.5), (3, 6, 3), 0, False),
        ("leg", "left_front_leg", 34, 18, (-1.5, 0, -1.5), (3, 6, 3), 0, False),
        ("leg", "right_hind_leg", 22, 27, (-1.5, 0, -1.5), (3, 6, 3), 0, False),
        ("leg", "left_hind_leg", 34, 27, (-1.5, 0, -1.5), (3, 6, 3), 0, False),
    ])
    # --- adult pig (64x64, only the top half is used) ---
    lp, lc = _quad_legs([("right_front_leg", (-3, 18, -5)), ("left_front_leg", (3, 18, -5)),
                         ("right_hind_leg", (-3, 18, 7)), ("left_hind_leg", (3, 18, 7))],
                        0, 16, (-2, 0, -2), (4, 6, 4), mirror_left=True)
    parts = {"head": ((0, 12, -6), 0.0, None), "body": ((0, 11, 2), HP, None)}
    parts.update(lp)
    M["pig"] = _model((64, 64), parts, [
        ("head", "head", 0, 0, (-4, -4, -8), (8, 8, 8), 0, False),
        ("snout", "head", 16, 16, (-2, 0, -9), (4, 3, 1), 0, False),
        ("body", "body", 28, 8, (-5, -10, -7), (10, 16, 8), 0, False),
    ] + lc)
    # --- baby pig (32x32) ---
    M["pig_baby"] = _model((32, 32), {
        "body": ((0, 19, 0.5), 0.0, None), "head": ((0, 19, -2), 0.0, None),
        "left_front_leg": ((2.5, 22, -3), 0.0, None), "right_front_leg": ((-2.5, 22, -3), 0.0, None),
        "left_hind_leg": ((2.5, 22, 4), 0.0, None), "right_hind_leg": ((-2.5, 22, 4), 0.0, None),
    }, [
        ("body", "body", 0, 0, (-3.5, -3, -4.5), (7, 6, 9), 0, False),
        ("head", "head", 0, 15, (-3.5, -5, -5), (7, 6, 6), 0.025, False),
        ("snout", "head", 6, 27, (-1.5, -1.975, -6), (3, 2, 1), 0.015, False),
        ("leg", "left_front_leg", 0, 0, (-1, 0, -1), (2, 2, 2), 0, False),
        ("leg", "right_front_leg", 23, 0, (-1, 0, -1), (2, 2, 2), 0, False),
        ("leg", "left_hind_leg", 0, 4, (-1, 0, -1), (2, 2, 2), 0, False),
        ("leg", "right_hind_leg", 23, 4, (-1, 0, -1), (2, 2, 2), 0, False),
    ])
    # --- adult sheep skin + undercoat (64x32) ---
    lp, lc = _quad_legs([("right_front_leg", (-3, 12, -5)), ("left_front_leg", (3, 12, -5)),
                         ("right_hind_leg", (-3, 12, 7)), ("left_hind_leg", (3, 12, 7))],
                        0, 16, (-2, 0, -2), (4, 12, 4), mirror_right=True)
    parts = {"head": ((0, 6, -8), 0.0, None), "body": ((0, 5, 2), HP, None)}
    parts.update(lp)
    M["sheep"] = _model((64, 32), parts, [
        ("head", "head", 0, 0, (-3, -4, -6), (6, 6, 8), 0, False),
        ("body", "body", 28, 8, (-4, -10, -7), (8, 16, 6), 0, False),
    ] + lc)
    # --- adult sheep wool (SheepFurModel, 64x32) ---
    lp, lc = _quad_legs([("right_front_leg", (-3, 12, -5)), ("left_front_leg", (3, 12, -5)),
                         ("right_hind_leg", (-3, 12, 7)), ("left_hind_leg", (3, 12, 7))],
                        0, 16, (-2, 0, -2), (4, 6, 4), grow=0.5)
    parts = {"head": ((0, 6, -8), 0.0, None), "body": ((0, 5, 2), HP, None)}
    parts.update(lp)
    M["sheep_fur"] = _model((64, 32), parts, [
        ("head", "head", 0, 0, (-3, -4, -4), (6, 6, 6), 0.6, False),
        ("body", "body", 28, 8, (-4, -10, -7), (8, 16, 6), 1.75, False),
    ] + lc)
    # --- baby sheep skin + baby wool (same geometry, 64x32) ---
    M["sheep_baby"] = _model((64, 32), {
        "body": ((0, 17, 0.5), 0.0, None), "head": ((0, 15.5, -2.5), 0.0, None),
        "right_hind_leg": ((-2, 19, 3), 0.0, None), "left_hind_leg": ((2, 19, 3), 0.0, None),
        "right_front_leg": ((-2, 19, -2), 0.0, None), "left_front_leg": ((2, 19, -2), 0.0, None),
    }, [
        ("body", "body", 0, 10, (-3, -2, -4.5), (6, 4, 9), 0, False),
        ("head", "head", 0, 0, (-2.5, -4.5, -3.5), (5, 5, 5), 0, False),
        ("leg", "right_hind_leg", 0, 23, (-1, 0, -1), (2, 5, 2), 0, False),
        ("leg", "left_hind_leg", 24, 12, (-1, 0, -1), (2, 5, 2), 0, False),
        ("leg", "right_front_leg", 8, 23, (-1, 0, -1), (2, 5, 2), 0, False),
        ("leg", "left_front_leg", 24, 5, (-1, 0, -1), (2, 5, 2), 0, False),
    ])
    # --- adult chicken (64x32) ---
    M["chicken"] = _model((64, 32), {
        "head": ((0, 15, -4), 0.0, None), "beak": ((0, 0, 0), 0.0, "head"), "red_thing": ((0, 0, 0), 0.0, "head"),
        "body": ((0, 16, 0), HP, None),
        "right_leg": ((-2, 19, 1), 0.0, None), "left_leg": ((1, 19, 1), 0.0, None),
        "right_wing": ((-4, 13, 0), 0.0, None), "left_wing": ((4, 13, 0), 0.0, None),
    }, [
        ("head", "head", 0, 0, (-2, -6, -2), (4, 6, 3), 0, False),
        ("beak", "beak", 14, 0, (-2, -4, -4), (4, 2, 2), 0, False),
        ("wattle", "red_thing", 14, 4, (-1, -2, -3), (2, 2, 2), 0, False),
        ("body", "body", 0, 9, (-3, -4, -3), (6, 8, 6), 0, False),
        ("leg", "right_leg", 26, 0, (-1, 0, -3), (3, 5, 3), 0, False),
        ("leg", "left_leg", 26, 0, (-1, 0, -3), (3, 5, 3), 0, False),
        ("wing", "right_wing", 24, 13, (0, 0, -3), (1, 4, 6), 0, False),
        ("wing", "left_wing", 24, 13, (-1, 0, -3), (1, 4, 6), 0, False),
    ])
    # --- baby chicken (16x16) ---
    M["chicken_baby"] = _model((16, 16), {
        "body": ((0, 20.25, -1.25), 0.0, None),
        "left_leg": ((1, 22, 0.5), 0.0, None), "right_leg": ((-1, 22, 0.5), 0.0, None),
        "right_wing": ((2, 20, 0), 0.0, None), "left_wing": ((-2, 20, 0), 0.0, None),
    }, [
        ("body", "body", 0, 0, (-2, -2.25, -0.75), (4, 4, 4), 0, False),
        ("beak", "body", 10, 8, (-1, -0.25, -1.75), (2, 1, 1), 0, False),
        ("leg", "left_leg", 2, 2, (-0.5, 0, 0), (1, 2, 0), 0, False),
        ("foot", "left_leg", 0, 1, (-0.5, 2, -1), (1, 0, 1), 0, False),
        ("leg", "right_leg", 0, 2, (-0.5, 0, 0), (1, 2, 0), 0, False),
        ("foot", "right_leg", 0, 0, (-0.5, 2, -1), (1, 0, 1), 0, False),
        ("wing", "right_wing", 6, 8, (0, 0, -1), (1, 0, 2), 0, False),
        ("wing", "left_wing", 4, 8, (-1, 0, -1), (1, 0, 2), 0, False),
    ])
    return M


MODELS = _build_models()
FACE_NAMES = ("top", "bottom", "right", "front", "left", "back")  # UV-region names
FACE_NORMALS = {"top": (0, -1, 0), "bottom": (0, 1, 0), "right": (-1, 0, 0),
                "front": (0, 0, -1), "left": (1, 0, 0), "back": (0, 0, 1)}


def _rotx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def part_transform(model, name):
    """(R, t): local -> model space, following parents."""
    pos, xr, parent = model["parts"][name]
    R, t = _rotx(xr), np.array(pos, float)
    if parent:
        pR, pt = part_transform(model, parent)
        return pR @ R, pR @ t + pt
    return R, t


def cube_polys(u, v, org, size, grow, mirror):
    """Exactly like ModelPart.Cube: [(face, [V0..V3], (u1, v1, u2, v2), local normal)].
    Vertex k carries UV 0:(u2,v1) 1:(u1,v1) 2:(u1,v2) 3:(u2,v2)."""
    x0, y0, z0 = org
    w, h, d = size
    x1, y1, z1 = x0 + w + grow, y0 + h + grow, z0 + d + grow
    x0, y0, z0 = x0 - grow, y0 - grow, z0 - grow
    if mirror:
        x0, x1 = x1, x0
    a = (x0, y0, z0); b = (x1, y0, z0); c = (x1, y1, z0); e = (x0, y1, z0)
    f = (x0, y0, z1); g = (x1, y0, z1); k = (x1, y1, z1); m = (x0, y1, z1)
    f4, f5, f6, f7 = u, u + d, u + d + w, u + d + w + w
    f8, f9 = u + d + w + d, u + d + w + d + w
    f10, f11, f12 = v, v + d, v + d + h
    polys = [
        ("top", [g, f, a, b], (f5, f10, f6, f11)),      # MC DOWN  (min y = visual top)
        ("bottom", [c, e, m, k], (f6, f11, f7, f10)),   # MC UP    (max y = visual bottom)
        ("right", [a, f, m, e], (f4, f11, f5, f12)),    # MC WEST  (min x = animal's right)
        ("front", [b, a, e, c], (f5, f11, f6, f12)),    # MC NORTH (min z = front)
        ("left", [g, b, c, k], (f6, f11, f8, f12)),     # MC EAST
        ("back", [f, g, k, m], (f8, f11, f9, f12)),     # MC SOUTH
    ]
    out = []
    for name, verts, uv in polys:
        n = np.array(FACE_NORMALS[name], float)
        if mirror:
            n[0] = -n[0]
        out.append((name, [np.array(p, float) for p in verts], uv, n))
    return out


# ---------------------------------------------------------------------------
# Deterministic noise
# ---------------------------------------------------------------------------

def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 73856093) ^ (iy.astype(np.int64) * 19349663) \
        ^ (iz.astype(np.int64) * 83492791) ^ np.int64((seed * 2654435761) & 0xFFFFFFFF)
    h &= 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x27D4EB2D) & 0xFFFFFFFF
    h ^= h >> 16
    return h.astype(np.float64) / 4294967296.0


def vnoise(P, scale, seed):
    p = P / scale
    i = np.floor(p)
    f = p - i
    f = f * f * (3 - 2 * f)
    i = i.astype(np.int64)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) \
                    * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm(P, scale, seed, octaves=3):
    tot, amp, norm = 0.0, 1.0, 0.0
    for k in range(octaves):
        tot = tot + amp * vnoise(P, scale / (2 ** k), seed + 101 * k)
        norm += amp
        amp *= 0.5
    return tot / norm


def worley(P, cell, seed):
    """Nearest / second-nearest jittered feature point (3D, continuous across faces)."""
    p = P / cell
    base = np.floor(p).astype(np.int64)
    d1 = np.full(p.shape[:-1], 9.0)
    d2 = np.full(p.shape[:-1], 9.0)
    near = np.zeros_like(p)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = base[..., 0] + dx, base[..., 1] + dy, base[..., 2] + dz
                pt = np.stack([cx + 0.15 + 0.7 * _hash(cx, cy, cz, seed),
                               cy + 0.15 + 0.7 * _hash(cx, cy, cz, seed + 7),
                               cz + 0.15 + 0.7 * _hash(cx, cy, cz, seed + 13)], -1)
                d = np.linalg.norm(p - pt, axis=-1)
                closer = d < d1
                d2 = np.where(closer, d1, np.minimum(d2, d))
                near = np.where(closer[..., None], pt, near)
                d1 = np.where(closer, d, d1)
    return d1, d2, near * cell


# ---------------------------------------------------------------------------
# Colour ramps (hand-picked base colours, hue-shifted pixel-art ramps)
# ---------------------------------------------------------------------------

def _hex(c):
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _toward(h, target, amount):
    d = ((target - h + 0.5) % 1.0) - 0.5
    return (h + max(-amount, min(amount, d))) % 1.0


def make_ramp(base, lo=5, hi=4, dl=0.05, hs=3.0, top=0.975, bot=0.05, grey=False, sat=0.06):
    r, g, b = _hex(base)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    cols = []
    for k in range(-lo, hi + 1):
        if k > 0:
            L = l + (top - l) * (1 - math.exp(-k * dl / max(1e-3, top - l)))
            H = _toward(h, 55 / 360.0, hs * k / 360.0)
            Sx = s * (1 - sat * k)
        elif k < 0:
            L = l - (l - bot) * (1 - math.exp(k * dl / max(1e-3, l - bot)))
            H = _toward(h, 255 / 360.0, hs * -k / 360.0)
            Sx = min(1.0, s * (1 + sat * -k))
        else:
            L, H, Sx = l, h, s
        if grey:
            Sx = 0.0
        rr, gg, bb = colorsys.hls_to_rgb(H, max(0, min(1, L)), max(0, min(1, Sx)))
        cols.append((round(rr * 255), round(gg * 255), round(bb * 255)))
    return np.array(cols, np.uint8), lo


# ---------------------------------------------------------------------------
# Texture canvas: every texel knows its box, face and 3D position
# ---------------------------------------------------------------------------

class Tex:
    def __init__(self, key, alpha):
        self.key = key
        self.model = MODELS[key]
        tw, th = self.model["tex"]
        assert alpha.shape == (th, tw), (key, alpha.shape)
        self.W, self.H = tw * S, th * S
        H, W = self.H, self.W
        self.mask = np.kron(alpha >= 128, np.ones((S, S), bool))
        self.fid = np.full((H, W), -1, int)
        self.P = np.zeros((H, W, 3))
        self.N = np.zeros((H, W, 3))
        self.col = np.zeros((H, W), int)
        self.row = np.zeros((H, W), int)
        self.faces = []
        self.labels = []
        self.lab = np.full((H, W), -1, int)
        self.fname = np.full((H, W), -1, int)
        self.warnings = []
        for cube in self.model["cubes"]:
            self._add_cube(cube)
        self.X, self.Y, self.Z = self.P[..., 0], self.P[..., 1], self.P[..., 2]
        self.up = -self.N[..., 1]
        self.mat = np.zeros((H, W), int)
        self.lv = np.zeros((H, W))
        self.over = np.zeros((H, W, 3), np.uint8)
        self.has_over = np.zeros((H, W), bool)
        self.ramps = []
        self.mat_names = {}
        self.edge = self._edges()

    # -- geometry --------------------------------------------------------
    def _add_cube(self, cube):
        label, part, u, v, org, size, grow, mirror = cube
        R, t = part_transform(self.model, part)
        if label not in self.labels:
            self.labels.append(label)
        li = self.labels.index(label)
        for fname, V, (u1, v1, u2, v2), n in cube_polys(u, v, org, size, grow, mirror):
            xa, xb = int(round(min(u1, u2) * S)), int(round(max(u1, u2) * S))
            ya, yb = int(round(min(v1, v2) * S)), int(round(max(v1, v2) * S))
            if xb <= xa or yb <= ya:
                continue
            region = self.fid[ya:yb, xa:xb]
            if (region >= 0).all():
                continue  # shared UVs (mirrored legs, twin horns/wings): first cube paints
            if (region >= 0).any():
                self.warnings.append("partial UV overlap %s/%s at %d,%d" % (label, fname, xa // S, ya // S))
            ys, xs = np.mgrid[ya:yb, xa:xb]
            a = ((xs + 0.5) / S - u1) / (u2 - u1)
            b = ((ys + 0.5) / S - v1) / (v2 - v1)
            loc = V[1] + a[..., None] * (V[0] - V[1]) + b[..., None] * (V[2] - V[1])
            world = loc @ R.T + t
            free = region < 0
            idx = len(self.faces)
            # world step per texel column / row
            du = R @ ((V[0] - V[1]) / ((u2 - u1) * S))
            dv = R @ ((V[2] - V[1]) / ((v2 - v1) * S))
            nw = R @ n
            sub = (slice(ya, yb), slice(xa, xb))
            self.fid[sub][free] = idx
            self.P[sub][free] = world[free]
            self.N[sub][free] = nw
            self.col[sub][free] = (xs - xa)[free]
            self.row[sub][free] = (ys - ya)[free]
            self.lab[sub][free] = li
            self.fname[sub][free] = FACE_NAMES.index(fname)
            self.faces.append(dict(label=label, part=part, face=fname, x=xa, y=ya, w=xb - xa, h=yb - ya,
                                   du=du, dv=dv, n=nw, o=world[0, 0] - 0.5 * du - 0.5 * dv,
                                   u=u, v=v, size=size))

    def _edges(self):
        """Per texel: 0 none, 1 top edge (world-up side), 2 bottom edge, 3 other edge."""
        e = np.zeros((self.H, self.W), int)
        for fi, f in enumerate(self.faces):
            sub = (slice(f["y"], f["y"] + f["h"]), slice(f["x"], f["x"] + f["w"]))
            own = self.fid[sub] == fi
            for side, vec in (("l", -f["du"]), ("r", f["du"]), ("t", -f["dv"]), ("b", f["dv"])):
                nrm = np.linalg.norm(vec)
                upn = -vec[1] / nrm if nrm else 0
                kind = 1 if upn > 0.7 else (2 if upn < -0.7 else 3)
                m = np.zeros((f["h"], f["w"]), bool)
                if side == "l":
                    m[:, 0] = True
                elif side == "r":
                    m[:, -1] = True
                elif side == "t":
                    m[0, :] = True
                else:
                    m[-1, :] = True
                blk = e[sub]
                upd = m & own & ((blk == 0) | (kind == 2))
                blk[upd] = kind
        return e

    def face(self, label, fname):
        for f in self.faces:
            if f["label"] == label and f["face"] == fname:
                return f
        raise KeyError((label, fname))

    def sel(self, label=None, face=None, facing=None):
        m = self.mask & (self.fid >= 0)
        if label is not None:
            labs = [label] if isinstance(label, str) else list(label)
            m &= np.isin(self.lab, [self.labels.index(x) for x in labs if x in self.labels])
        if face is not None:
            fs = [face] if isinstance(face, str) else list(face)
            m &= np.isin(self.fname, [FACE_NAMES.index(x) for x in fs])
        if facing is not None:
            n = self.N
            m &= {"up": n[..., 1] < -0.5, "down": n[..., 1] > 0.5, "north": n[..., 2] < -0.5,
                  "south": n[..., 2] > 0.5, "west": n[..., 0] < -0.5, "east": n[..., 0] > 0.5,
                  "side": np.abs(n[..., 1]) < 0.5}[facing]
        return m

    # -- materials ---------------------------------------------------------
    def material(self, name, base, **kw):
        if name not in self.mat_names:
            self.mat_names[name] = len(self.ramps)
            self.ramps.append(make_ramp(base, **kw))
        return self.mat_names[name]

    def setmat(self, sel, name, lv=None):
        self.mat[sel] = self.mat_names[name]
        if lv is not None:
            self.lv[sel] = lv

    # -- shading -----------------------------------------------------------
    def shade(self, sel, top=0.5, bottom=-1.0, vgrad=1.0, e_top=0.6, e_bot=-0.9, e_side=-0.45, e_flat=-0.35):
        up = self.up
        add = np.where(up > 0.5, top, np.where(up < -0.5, bottom, 0.0))
        side = np.abs(up) < 0.5
        for i, f in enumerate(self.faces):
            sub = (slice(f["y"], f["y"] + f["h"]), slice(f["x"], f["x"] + f["w"]))
            own = (self.fid[sub] == i) & sel[sub]
            if not own.any() or abs(f["n"][1]) > 0.5:
                continue
            ys = self.Y[sub][own]
            lo_, hi_ = ys.min(), ys.max()
            if hi_ - lo_ > 1e-6:
                tt = (self.Y[sub] - lo_) / (hi_ - lo_)
                blk = add[sub]
                blk[own] += vgrad * (0.5 - tt[own])
        e = self.edge
        flat = ~side
        add += np.where(e == 1, e_top, 0) + np.where(e == 2, e_bot, 0) \
            + np.where((e == 3) & side, e_side, 0) + np.where((e > 0) & flat, e_flat, 0)
        self.lv[sel] += add[sel]

    def strokes(self, sel, flow, density=0.07, lmin=2, lmax=4, amps=(1, -1), probs=None, seed=1):
        """Short hair strokes along a 3D flow direction projected into each face."""
        rng = np.random.RandomState(seed)
        tex = np.zeros((self.H, self.W))
        for i, f in enumerate(self.faces):
            sub = (slice(f["y"], f["y"] + f["h"]), slice(f["x"], f["x"] + f["w"]))
            own = (self.fid[sub] == i) & sel[sub]
            if not own.any():
                continue
            ctr = self.P[sub][own].mean(0)
            fl = np.array(flow(ctr) if callable(flow) else flow, float)
            a = fl @ f["du"] / (f["du"] @ f["du"])
            b = fl @ f["dv"] / (f["dv"] @ f["dv"])
            nn = math.hypot(a, b)
            if nn < 0.25 * np.linalg.norm(fl) / (np.linalg.norm(f["du"]) + 1e-9):
                a, b, nn = 0.0, 1.0, 1.0
            a, b = a / nn, b / nn
            n = int(density * own.sum()) + 1
            blk = tex[sub]
            for _ in range(n):
                c0, r0 = rng.uniform(0, f["w"]), rng.uniform(0, f["h"])
                L = rng.randint(lmin, lmax + 1)
                amp = amps[rng.choice(len(amps), p=probs)]
                for s_ in range(L):
                    cc, rr = int(c0 + s_ * a), int(r0 + s_ * b)
                    if 0 <= cc < f["w"] and 0 <= rr < f["h"] and own[rr, cc]:
                        blk[rr, cc] = amp
        self.lv[sel] += tex[sel]

    def mottle(self, sel, scale=1.2, seed=3, amp=1.0, lo=0.3, hi=0.7):
        n = vnoise(self.P, scale, seed)
        self.lv[sel] += np.where(n > hi, amp, np.where(n < lo, -amp, 0.0))[sel]

    def clumps(self, sel, cell=1.4, seed=5, amp=1.3, crease=-1.6, light=(-0.35, -1.0, -0.55), jitter=0.4):
        """Fluffy wool clumps: 3D Worley cells lit from the upper front."""
        d1, d2, near = worley(self.P, cell, seed)
        vec = (self.P - near) / cell
        n = self.N
        vt = vec - (vec * n).sum(-1)[..., None] * n
        L = np.array(light, float)
        L /= np.linalg.norm(L)
        Lt = L[None, None, :] - (n * L).sum(-1)[..., None] * n
        Lt /= np.maximum(1e-6, np.linalg.norm(Lt, axis=-1))[..., None]
        bump = -(vt * Lt).sum(-1) / 0.6
        lvl = amp * np.clip(bump, -1, 1)
        lvl += np.where(d2 - d1 < 0.10, crease, 0) + np.where((d2 - d1 >= 0.10) & (d2 - d1 < 0.2), crease * 0.4, 0)
        lvl += jitter * (2 * _hash(np.floor(near[..., 0] * 7).astype(np.int64), np.floor(near[..., 1] * 7).astype(np.int64),
                                   np.floor(near[..., 2] * 7).astype(np.int64), seed + 3) - 1)
        self.lv[sel] += lvl[sel]

    # -- pixel sprites ---------------------------------------------------------
    def stamp(self, label, fname, rows, c0, r0, legend, flip=False):
        f = self.face(label, fname)
        for j, line in enumerate(rows):
            if flip:
                line = line[::-1]
            for i, ch in enumerate(line):
                if ch in (".", " ") or ch not in legend:
                    continue
                c, r = c0 + i, r0 + j
                if not (0 <= c < f["w"] and 0 <= r < f["h"]):
                    continue
                y, x = f["y"] + r, f["x"] + c
                if not self.mask[y, x]:
                    continue
                act = legend[ch]
                if act[0] == "m":
                    self.mat[y, x] = self.mat_names[act[1]]
                    self.lv[y, x] = act[2]
                    self.has_over[y, x] = False
                elif act[0] == "d":
                    self.lv[y, x] += act[1]
                elif act[0] == "c":
                    self.over[y, x] = _hex8(act[1])
                    self.has_over[y, x] = True

    def to_face(self, label, fname, x, y, z):
        """Model-space point -> (col, row) float texel coords inside that face region."""
        f = self.face(label, fname)
        A = np.stack([f["du"], f["dv"]], 1)
        cr, *_ = np.linalg.lstsq(A, np.array([x, y, z], float) - f["o"], rcond=None)
        return cr[0], cr[1]

    # -- output ----------------------------------------------------------------
    def compose(self):
        out = np.zeros((self.H, self.W, 4), np.uint8)
        idx_all = np.floor(self.lv + 0.5).astype(int)
        for mi, (ramp, base) in enumerate(self.ramps):
            m = self.mat == mi
            if m.any():
                idx = np.clip(base + idx_all[m], 0, len(ramp) - 1)
                out[..., :3][m] = ramp[idx]
        out[..., :3][self.has_over] = self.over[self.has_over]
        # opaque texels that belong to no face (stray vanilla pixels): grow neighbours in
        done = self.fid >= 0
        todo = self.mask & ~done
        while todo.any():
            grown = False
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                src = np.roll(np.roll(done, dy, 0), dx, 1)
                col = np.roll(np.roll(out, dy, 0), dx, 1)
                take = todo & src
                if take.any():
                    out[take] = col[take]
                    done = done | take
                    todo = todo & ~take
                    grown = True
            if not grown:
                break
        out[..., 3] = np.where(self.mask, 255, 0)
        out[~self.mask] = 0
        return out


def _hex8(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def ellipse(t, sel, cx, cy, cz, rx, ry, rz):
    d = ((t.X - cx) / rx) ** 2 + ((t.Y - cy) / ry) ** 2 + ((t.Z - cz) / rz) ** 2
    return sel & (d <= 1.0)


# ---------------------------------------------------------------------------
# Shared sprites
# ---------------------------------------------------------------------------
EYE_ADULT = [".kkk.",
             "kwkkk",
             "kkkkk",
             "kkkgk",
             ".kkk."]
EYE_BABY = [".kkkk.",
            "kwwkkk",
            "kwwkkk",
            "kkkkkk",
            "kkkkgk",
            ".kkkk."]
EYE_TINY = [".kk.",
            "kwkk",
            "kkkk",
            "kkgk",
            ".kk."]


def eye_legend(t, dark="#1c1715", glint="#fffdf6", ring="#4a3a30"):
    return {"k": ("c", dark), "w": ("c", glint), "g": ("c", ring), "l": ("d", -2.2), "s": ("d", -1.0),
            "h": ("d", 1.0)}


def streak_noise(t, flow, scale, seed, stretch=3.5):
    """Value noise stretched along the hair direction (hairy, not speckled)."""
    fl = np.array(flow, float)
    fl /= np.linalg.norm(fl)
    along = (t.P @ fl)[..., None] * fl
    Pa = (t.P - along) + along / stretch
    return vnoise(Pa, scale, seed)


def holstein_field(t, blobs, edge_scale=0.9, edge_amp=0.2, seed=11, flow=(0, 0.8, 1.0)):
    """>0 inside black patches: hand-placed 3D blobs with organic, hairy rims."""
    f = np.full((t.H, t.W), -9.0)
    for (cx, cy, cz, rx, ry, rz) in blobs:
        d = np.sqrt(((t.X - cx) / rx) ** 2 + ((t.Y - cy) / ry) ** 2 + ((t.Z - cz) / rz) ** 2)
        f = np.maximum(f, 1 - d)
    f += edge_amp * (fbm(t.P, edge_scale * 2.2, seed, 2) - 0.5) * 2
    f += 0.11 * (streak_noise(t, flow, 0.3, seed + 5) - 0.5) * 2
    return f


def apply_patches(t, sel, field, flow, seed):
    blk = sel & (field > 0)
    t.setmat(blk, "black")
    # soft rim: one-texel transition tones on both sides of the edge
    rim_w = sel & (field <= 0) & (field > -0.07)
    rim_b = sel & (field > 0) & (field < 0.06)
    t.lv[rim_w] -= 1.0
    t.lv[rim_b] += 0.8
    return blk


# ---------------------------------------------------------------------------
# COW (adult)
# ---------------------------------------------------------------------------

def cow_common(t, baby=False):
    t.material("white", "#eee7da", dl=0.045, hs=4, top=0.985)
    t.material("black", "#2c2725", dl=0.05, hs=6, top=0.5)
    t.material("pink", "#eda0ab", dl=0.05, hs=4)
    t.material("hoof", "#423632", dl=0.05, hs=4)
    t.material("horn", "#ecdfbd", dl=0.05, hs=4)
    t.material("horntip", "#9f8c6c", dl=0.05)
    t.material("nostril", "#8a4652", dl=0.06, hs=3)


def cow_fur_flow(p):
    return (0.0, 0.8, 1.0)


def paint_cow(t, V):
    cow_common(t)
    allm = t.sel()
    t.setmat(allm, "white", 0)
    fur = t.sel(["head", "body", "leg"])
    head = t.sel("head")
    body = t.sel("body")
    leg = t.sel("leg")

    blobs = [
        # body (x -6..6, y 2..12 top->belly, z -8..10)
        (-3.0, 4.0, -4.5, 6.0, 6.5, 4.3),
        (6.0, 6.5, 1.0, 3.6, 5.0, 4.2),
        (-2.5, 3.0, 8.0, 5.5, 5.0, 3.4),
        (5.5, 9.5, 8.0, 2.4, 2.6, 2.6),
        (-6.0, 10.0, 2.5, 1.8, 2.0, 2.6),
        (1.5, 1.5, 2.5, 2.2, 1.4, 2.2),
        # upper legs (shared texture, reference = right front leg at x -4, z -5)
        (-6.0, 12.5, -5.5, 2.6, 3.0, 2.8),
        # head (x -4..4, y 0..8, z -14..-8)
        (-4.2, 0.2, -11.0, 3.0, 3.0, 3.6),
        (2.0, -0.8, -8.0, 4.8, 3.6, 3.2),
        (4.6, 6.0, -10.6, 1.4, 1.8, 2.0),
    ]
    field = holstein_field(t, blobs, seed=21)
    blk = apply_patches(t, fur, field, cow_fur_flow, 31)

    # muzzle, udder, horns
    t.setmat(t.sel("muzzle"), "pink", 0)
    t.setmat(t.sel("udder"), "pink", 0)
    horn = t.sel("horn")
    t.setmat(horn, "horn", 0)
    t.setmat(horn & (t.Y < -0.25), "horntip", 0)
    t.lv[horn & (t.Y > 1.25)] -= 0.8
    # pink skin blush above the muzzle on white fur
    nose_band = t.sel("head", "front") & (t.Y > 4.25) & (np.abs(t.X) < 3.2) & ~blk
    t.setmat(nose_band, "pink", 1.6)
    t.lv[nose_band & (t.Y < 4.75)] = 2.6

    # hooves
    hoof = leg & (t.Y >= 22.25)
    t.setmat(hoof, "hoof", 0)

    # shading
    t.shade(t.sel(["head", "body", "muzzle", "udder", "horn"]), top=0.5, bottom=-1.2, vgrad=1.1)
    t.shade(leg & ~hoof, top=0.3, bottom=-1.0, vgrad=0.0)
    t.lv[leg & ~hoof] -= np.clip((t.Y[leg & ~hoof] - 13.0) / 9.0, 0, 1) * 1.3
    t.lv[leg & ~hoof & (t.Y < 13.0)] -= 0.9  # contact shadow under the body
    t.shade(hoof, top=0.5, bottom=-1.0, vgrad=0.8, e_top=1.2)

    # fur
    t.strokes(fur & ~blk & ~nose_band, cow_fur_flow, density=0.05, lmin=2, lmax=4, amps=(1, -1), probs=(0.35, 0.65), seed=41)
    t.strokes(fur & blk, cow_fur_flow, density=0.04, lmin=2, lmax=3, amps=(1, -1), probs=(0.5, 0.5), seed=43)
    # longer fur fringe over the hoof top
    fr = leg & (t.Y >= 21.5) & (t.Y < 22.25)
    t.lv[fr] -= 0.6
    rng = np.random.RandomState(7)
    ys, xs = np.nonzero(leg & (t.Y >= 22.25) & (t.Y < 22.55))
    for y, x in zip(ys, xs):
        if rng.rand() < 0.35:
            t.mat[y, x] = t.mat[y - 1, x]
            t.lv[y, x] = t.lv[y - 1, x] - 1.2

    # hoof split + sole
    for lab in ("leg",):
        f = t.face(lab, "front")
        mid = f["w"] // 2
        t.lv[f["y"] + f["h"] - 6: f["y"] + f["h"], f["x"] + mid - 1 + 0: f["x"] + mid] -= 2.2
        fb = t.face(lab, "back")
        t.lv[fb["y"] + fb["h"] - 4: fb["y"] + fb["h"], fb["x"] + fb["w"] // 2 - 1: fb["x"] + fb["w"] // 2] -= 1.8
    t.lv[t.sel("leg", "bottom")] -= 1.4

    # ears on the head sides (pink inner, outlined)
    for side in (-1, 1):
        s_ = t.sel("head", facing="west" if side < 0 else "east")
        ear = s_ & (((t.Z + 11.3) / 1.6) ** 2 + ((t.Y - 2.3) / 0.95) ** 2 <= 1.0)
        inner = s_ & (((t.Z + 11.2) / 1.05) ** 2 + ((t.Y - 2.35) / 0.5) ** 2 <= 1.0)
        rim = ear & ~(s_ & (((t.Z + 11.3) / 1.3) ** 2 + ((t.Y - 2.3) / 0.7) ** 2 <= 1.0))
        t.lv[ear] += 0.6
        t.lv[rim] -= 2.0
        t.setmat(inner, "pink", -0.8)

    # eyes (front face is 32x32: col = (x+4)*4, row = y*4)
    lg = eye_legend(t)
    for cx in (-2.55, 2.55):
        c, r = t.to_face("head", "front", cx, 3.3, -14)
        c0, r0 = int(round(c)) - 2, int(round(r)) - 2
        t.stamp("head", "front", ["lllll", ".....", ], c0, r0 - 2, {"l": ("d", -1.6)})
        t.stamp("head", "front", EYE_ADULT, c0, r0, lg, flip=False)
    # muzzle: nostrils + mouth (front 24x12)
    mz = t.face("muzzle", "front")
    nos = [".nn.",
           "nNNn",
           "nNN.",
           ".n.."]
    nleg = {"n": ("m", "nostril", 0.6), "N": ("m", "nostril", -1.6)}
    t.stamp("muzzle", "front", nos, 4, 3, nleg)
    t.stamp("muzzle", "front", nos, mz["w"] - 8, 3, nleg, flip=True)
    t.stamp("muzzle", "front", ["m......m", ".mmmmmm."], 8, 8, {"m": ("m", "nostril", 1.6)})
    t.lv[t.sel("muzzle", "top")] += 0.8

    # udder underside: four teats
    ud = t.sel("udder", facing="down")
    for tx in (-1.0, 1.0):
        for tz in (5.6, 8.4):
            tt = ud & (((t.X - tx) / 0.55) ** 2 + ((t.Z - tz) / 0.55) ** 2 <= 1)
            t.lv[tt] -= 1.6
            t.lv[tt & (((t.X - tx + 0.12) / 0.25) ** 2 + ((t.Z - tz + 0.12) / 0.25) ** 2 <= 1)] += 2.4

    # tail painted on the rump (rear face of the rotated body)
    rear = t.sel("body", facing="south")
    tail = rear & (np.abs(t.X + 0.0) < 0.75) & (t.Y > 2.2) & (t.Y < 9.6)
    tail_edge = rear & (np.abs(np.abs(t.X) - 0.75) < 0.26) & (t.Y > 2.2) & (t.Y < 9.6)
    tuft = rear & (((t.X) / 1.3) ** 2 + ((t.Y - 10.3) / 1.35) ** 2 <= 1)
    t.lv[tail] += 0.6
    t.lv[tail_edge] -= 1.8
    t.setmat(tuft, "black", 0.4)
    t.lv[tuft & (t.Y > 10.6)] -= 0.8
    t.lv[t.sel("body", facing="south") & (t.Y < 2.5) & (np.abs(t.X) < 1.1)] -= 0.8


# ---------------------------------------------------------------------------
# COW (baby)
# ---------------------------------------------------------------------------

def paint_cow_baby(t, V):
    cow_common(t, baby=True)
    allm = t.sel()
    t.setmat(allm, "white", 0)
    fur = t.sel(["head", "body", "leg"])
    leg = t.sel("leg")
    blobs = [
        # body x -4..4, y 12..18, z -6..6
        (-3.2, 12.5, -3.0, 3.6, 3.6, 3.4),
        (4.2, 14.5, 1.5, 2.6, 3.2, 3.0),
        (-1.0, 12.2, 5.5, 3.6, 3.0, 2.4),
        (-4.0, 17.5, 3.2, 1.3, 1.4, 1.8),
        # legs: right front leg top (x -2.5, z -3.5) under the shoulder patch
        (-3.6, 18.6, -3.8, 1.9, 1.9, 2.0),
        # head x -3..3, y 9..15, z -10..-5
        (-3.4, 9.2, -7.6, 2.3, 2.4, 3.0),
        (1.6, 8.6, -5.0, 3.2, 2.4, 2.4),
    ]
    field = holstein_field(t, blobs, edge_scale=0.65, edge_amp=0.22, seed=27)
    blk = apply_patches(t, fur, field, cow_fur_flow, 33)
    t.setmat(t.sel("muzzle"), "pink", 0)
    horn = t.sel("horn")
    t.setmat(horn, "horn", 0.4)
    t.lv[horn & (t.Y > 9.2)] -= 0.8
    hoof = leg & (t.Y >= 22.75)
    t.setmat(hoof, "hoof", 0)
    nose_band = t.sel("head", "front") & (t.Y > 11.4) & (np.abs(t.X) < 2.2) & ~blk
    t.setmat(nose_band, "pink", 2.0)

    t.shade(t.sel(["head", "body", "muzzle", "horn"]), top=0.5, bottom=-1.1, vgrad=1.0)
    t.shade(leg & ~hoof, top=0.3, bottom=-1.0, vgrad=0.0)
    t.lv[leg & ~hoof] -= np.clip((t.Y[leg & ~hoof] - 18.5) / 4.0, 0, 1) * 1.1
    t.lv[leg & ~hoof & (t.Y < 18.8)] -= 0.8
    t.shade(hoof, top=0.5, bottom=-1.0, vgrad=0.6, e_top=1.2)
    t.lv[t.sel("leg", "bottom")] -= 1.4
    # soft calf fluff: shorter strokes
    t.strokes(fur & ~blk & ~nose_band, cow_fur_flow, density=0.05, lmin=2, lmax=3, amps=(1, -1), probs=(0.4, 0.6), seed=45)
    t.strokes(fur & blk, cow_fur_flow, density=0.04, lmin=2, lmax=3, amps=(1, -1), probs=(0.5, 0.5), seed=47)

    # ears on head sides
    for side in (-1, 1):
        s_ = t.sel("head", facing="west" if side < 0 else "east")
        ear = s_ & (((t.Z + 7.9) / 1.25) ** 2 + ((t.Y - 10.5) / 0.8) ** 2 <= 1.0)
        inner = s_ & (((t.Z + 7.85) / 0.8) ** 2 + ((t.Y - 10.55) / 0.42) ** 2 <= 1.0)
        rim = ear & ~(s_ & (((t.Z + 7.9) / 1.0) ** 2 + ((t.Y - 10.5) / 0.56) ** 2 <= 1.0))
        t.lv[ear] += 0.6
        t.lv[rim] -= 2.0
        t.setmat(inner, "pink", -0.6)
    # big calf eyes on the 24x24 face (x -3..3, y 9..15)
    lg = eye_legend(t)
    for cx in (-1.85, 1.85):
        c, r = t.to_face("head", "front", cx, 11.15, -10)
        c0, r0 = int(round(c)) - 3, int(round(r)) - 3
        t.stamp("head", "front", EYE_BABY, c0, r0, lg)
        t.stamp("head", "front", ["......", "s....s"], c0, r0 + 5, {"s": ("d", -1.0)})
    # muzzle (16x12)
    nos = [".n.",
           "nNn",
           "nN.",
           ]
    nleg = {"n": ("m", "nostril", 0.6), "N": ("m", "nostril", -1.4)}
    t.stamp("muzzle", "front", nos, 3, 3, nleg)
    t.stamp("muzzle", "front", nos, 10, 3, nleg, flip=True)
    t.stamp("muzzle", "front", ["m....m", ".mmmm."], 5, 8, {"m": ("m", "nostril", 1.6)})
    t.lv[t.sel("muzzle", "top")] += 0.8
    # little tail on the rump (rear face z = 6)
    rear = t.sel("body", facing="south")
    tail = rear & (np.abs(t.X) < 0.5) & (t.Y > 12.3) & (t.Y < 16.0)
    tail_edge = rear & (np.abs(np.abs(t.X) - 0.5) < 0.26) & (t.Y > 12.3) & (t.Y < 16.0)
    tuft = rear & (((t.X) / 0.9) ** 2 + ((t.Y - 16.4) / 0.9) ** 2 <= 1)
    t.lv[tail] += 0.6
    t.lv[tail_edge] -= 1.8
    t.setmat(tuft, "black", 0.4)


# ---------------------------------------------------------------------------
# PIG
# ---------------------------------------------------------------------------

def pig_common(t):
    t.material("skin", "#efa1ae", dl=0.045, hs=4)
    t.material("snout", "#dd8394", dl=0.05, hs=4)
    t.material("trotter", "#6a4650", dl=0.055, hs=4)
    t.material("blush", "#ec7f90", dl=0.04, hs=3)
    t.material("nostril", "#8a4150", dl=0.06, hs=3)


def pig_flow(p):
    return (0.0, 0.5, 1.0)


def pig_tail(t, rear, x0, y0, sc):
    """Curly tail drawn in world units around (x0, y0) on a rear-facing face."""
    rr = np.hypot((t.X - x0) / sc, (t.Y - y0) / sc)
    ang = np.arctan2(t.Y - y0, t.X - x0)
    ring = rear & (rr > 0.55) & (rr < 1.0) & ~((ang > 0.2) & (ang < 1.5))
    hl = ring & (rr > 0.6) & (rr < 0.8) & (ang < -0.5)
    stem = rear & (np.abs(t.X - (x0 + 0.85 * sc)) < 0.32 * sc) & (t.Y > y0 + 0.1 * sc) & (t.Y < y0 + 1.4 * sc)
    dot = rear & (rr < 0.28)
    tl = ring | stem
    outline = rear & ~tl & ~dot
    # outline = texels next to the tail shape (in world distance)
    near = np.zeros_like(rear)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= np.roll(np.roll(tl, dy, 0), dx, 1)
    t.lv[tl] -= 0.6
    t.lv[hl] += 1.4
    t.lv[outline & near] -= 1.6
    t.lv[dot] -= 0.6


PIG_EAR_TOP = ["ooooooooooo..",
               "oeEEEEEEEEo..",
               ".eEEEEEEEEo..",
               ".eEEEEEEEo...",
               ".eEEEEEEEo...",
               "..eEEEEEo....",
               "..eEEEEEo....",
               "..eEEEEo.....",
               "...eEEEo.....",
               "...eEEo......",
               "...eEEo......",
               "....eEo......",
               "....eo.......",
               "....eo......."]
PIG_EAR_TIP = ["eEEEEo",
               ".eEEo.",
               ".eEEo.",
               "..oo.."]


def pig_ears(t, scale_small=False):
    """Floppy ears: flaps lying on the head top that point forward and tip
    over the front edge. Drawn as sprites so the silhouettes stay crisp."""
    lg = {"e": ("d", 1.6), "E": ("m", "snout", 0.6), "o": ("d", -2.2)}
    top = t.face("head", "top")
    rows = PIG_EAR_TOP[2:] if scale_small else PIG_EAR_TOP
    if scale_small:
        rows = [r[1:-1] for r in rows]
    w = len(rows[0])
    r0 = top["h"] - len(rows)
    t.stamp("head", "top", rows, 1, r0, lg)
    t.stamp("head", "top", rows, top["w"] - 1 - w, r0, lg, flip=True)
    tip = PIG_EAR_TIP[:3] if scale_small else PIG_EAR_TIP
    fr = t.face("head", "front")
    off = 4 if not scale_small else 3
    t.stamp("head", "front", tip, off, 0, lg)
    t.stamp("head", "front", tip, fr["w"] - off - len(tip[0]), 0, lg, flip=True)


def paint_pig(t, V):
    pig_common(t)
    allm = t.sel()
    t.setmat(allm, "skin", 0)
    skin = t.sel(["head", "body", "leg"])
    leg = t.sel("leg")
    t.setmat(t.sel("snout"), "snout", 0)
    tro = leg & (t.Y >= 22.75)
    t.setmat(tro, "trotter", 0)
    belly = t.sel("body", facing="down")
    t.lv[belly] += 0.4
    t.shade(t.sel(["head", "body", "snout"]), top=0.5, bottom=-1.1, vgrad=1.0)
    t.shade(leg & ~tro, top=0.3, bottom=-1.0, vgrad=0.0)
    t.lv[leg & ~tro] -= np.clip((t.Y[leg & ~tro] - 18.5) / 4.0, 0, 1) * 1.0
    t.lv[leg & ~tro & (t.Y < 18.8)] -= 0.9
    t.shade(tro, top=0.5, bottom=-1.0, vgrad=0.6, e_top=1.3)
    t.lv[t.sel("leg", "bottom")] -= 1.2
    t.mottle(skin & ~tro, scale=2.0, seed=61, amp=1.0, lo=-1.0, hi=0.8)
    t.strokes(skin & ~tro & t.sel(facing="up"), pig_flow, density=0.012, lmin=2, lmax=2, amps=(1,), seed=63)
    # trotter split
    f = t.face("leg", "front")
    t.lv[f["y"] + f["h"] - 5: f["y"] + f["h"], f["x"] + f["w"] // 2 - 1: f["x"] + f["w"] // 2] -= 2.2
    f = t.face("leg", "back")
    t.lv[f["y"] + f["h"] - 4: f["y"] + f["h"], f["x"] + f["w"] // 2 - 1: f["x"] + f["w"] // 2] -= 1.6

    pig_ears(t)
    # face: 32x32, col=(x+4)*4, row=(y-8)*4
    lg = eye_legend(t, dark="#241818")
    for cx in (-2.55, 2.55):
        c, r = t.to_face("head", "front", cx, 11.2, -14)
        c0, r0 = int(round(c)) - 2, int(round(r)) - 2
        t.stamp("head", "front", EYE_ADULT, c0, r0, lg)
        t.stamp("head", "front", ["sssss"], c0, r0 - 1, {"s": ("d", -1.0)})
        # blush below the eye
        t.stamp("head", "front", [".bbbb.", "bbbbbb", ".b.b.b"], c0 - 1 + (0 if cx < 0 else 0), r0 + 6,
                {"b": ("m", "blush", 0.6)})
    t.stamp("head", "front", ["m..........m", ".mmmmmmmmmm."], 10, 28, {"m": ("d", -1.6)})
    # snout 16x12: rim + nostrils
    sn = t.sel("snout", "front")
    t.lv[sn] += 0.4
    nos = [".n.",
           "nNn",
           "nNn",
           "nNn",
           ".n."]
    nleg = {"n": ("m", "nostril", 0.8), "N": ("m", "nostril", -1.4)}
    t.stamp("snout", "front", nos, 4, 3, nleg)
    t.stamp("snout", "front", nos, 9, 3, nleg)
    t.lv[t.sel("snout", "top")] += 1.0
    # curly tail on the rump (rear face z = 8, y 10..18)
    pig_tail(t, t.sel("body", facing="south"), 0.0, 12.0, 1.1)


def paint_pig_baby(t, V):
    pig_common(t)
    t.material("skinb", "#f5b3be", dl=0.045, hs=4)
    allm = t.sel()
    t.setmat(allm, "skinb", 0)
    skin = t.sel(["head", "body", "leg"])
    leg = t.sel("leg")
    t.setmat(t.sel("snout"), "snout", 0.6)
    tro = leg & (t.Y >= 23.0)
    t.setmat(tro, "trotter", 0.5)
    t.lv[t.sel("body", facing="down")] += 0.4
    t.shade(t.sel(["head", "body", "snout"]), top=0.5, bottom=-1.0, vgrad=1.0)
    t.shade(leg & ~tro, top=0.3, bottom=-1.0, vgrad=0.0, e_side=-0.2)
    t.lv[leg & ~tro & (t.Y < 22.5)] -= 0.8
    t.shade(tro, top=0.5, bottom=-1.0, vgrad=0.4, e_top=1.0)
    t.lv[t.sel("leg", "bottom")] -= 1.2
    t.mottle(skin & ~tro, scale=1.5, seed=65, amp=1.0, lo=-1.0, hi=0.8)
    for lab_face in t.faces:
        if lab_face["label"] == "leg" and lab_face["face"] == "front":
            f = lab_face
            t.lv[f["y"] + f["h"] - 4: f["y"] + f["h"], f["x"] + f["w"] // 2 - 1: f["x"] + f["w"] // 2] -= 2.0
    pig_ears(t, scale_small=True)
    # face 28x24: col=(x+3.5)*4, row=(y-14)*4
    lg = eye_legend(t, dark="#241818")
    for cx in (-1.95, 1.95):
        c, r = t.to_face("head", "front", cx, 16.35, -7)
        c0, r0 = int(round(c)) - 3, int(round(r)) - 3
        t.stamp("head", "front", EYE_BABY, c0, r0, lg)
        t.stamp("head", "front", [".bbbb.", "bbbbbb"], c0 + (-2 if cx < 0 else 2), r0 + 7,
                {"b": ("m", "blush", 0.8)})
    t.stamp("head", "front", ["m......m", ".mmmmmm."], 10, 21, {"m": ("d", -1.6)})
    nos = ["nn",
           "NN",
           "NN",
           "nn"]
    nleg = {"n": ("m", "nostril", 0.8), "N": ("m", "nostril", -1.4)}
    t.stamp("snout", "front", nos, 3, 2, nleg)
    t.stamp("snout", "front", nos, 7, 2, nleg)
    t.lv[t.sel("snout", "top")] += 1.0
    pig_tail(t, t.sel("body", facing="south"), 0.0, 17.6, 0.8)


# ---------------------------------------------------------------------------
# SHEEP (skin, wool, undercoat; adult + baby)
# ---------------------------------------------------------------------------

def sheep_common(t, baby=False):
    t.material("face", "#e3cfb6" if baby else "#c8b5a0", dl=0.05, hs=4)
    t.material("skin", "#e6d3c3" if baby else "#dcc3b0", dl=0.05, hs=4)
    t.material("fleece", "#efe7da", dl=0.045, hs=3, top=0.985)
    t.material("hoof", "#3f332b", dl=0.055, hs=4)
    t.material("nose", "#c98f8f" if baby else "#6c564a", dl=0.06, hs=4)
    t.material("blush", "#f0a9a6", dl=0.04)


def stubble(t, sel, seed, density=0.11):
    """Sheared-wool stubble: small soft off-white tufts, each with a shadow texel."""
    d1, d2, near = worley(t.P, 0.62, seed)
    keep = _hash(np.floor(near[..., 0] * 5).astype(np.int64), np.floor(near[..., 1] * 5).astype(np.int64),
                 np.floor(near[..., 2] * 5).astype(np.int64), seed) < density * 4.5
    tuft = sel & keep & (d1 < 0.2)
    t.mat[tuft] = t.mat_names["fleece"]
    t.lv[tuft] = np.where(t.up[tuft] > 0.5, 0.0, -1.0)
    shadow = sel & ~tuft & np.roll(tuft, 1, 0)
    t.lv[shadow] -= 0.9


def paint_sheep(t, V):
    sheep_common(t)
    t.setmat(t.sel(), "skin", 0)
    head = t.sel("head")
    leg = t.sel("leg")
    body = t.sel("body")
    t.setmat(head | leg, "face", 0)
    hoof = leg & (t.Y >= 22.5)
    t.setmat(hoof, "hoof", 0)
    t.shade(head | body, top=0.5, bottom=-1.1, vgrad=1.0)
    t.shade(leg & ~hoof, top=0.3, bottom=-1.0, vgrad=0.0)
    t.lv[leg & ~hoof] -= np.clip((t.Y[leg & ~hoof] - 14.0) / 8.0, 0, 1) * 1.1
    t.lv[leg & ~hoof & (t.Y < 13.0)] -= 0.8
    t.shade(hoof, top=0.5, bottom=-1.0, vgrad=0.6, e_top=1.2)
    t.lv[t.sel("leg", "bottom")] -= 1.4
    t.mottle(head | leg & ~hoof, scale=0.9, seed=71, amp=1.0, lo=0.25, hi=0.8)
    t.mottle(body, scale=1.3, seed=72, amp=1.0, lo=0.28, hi=0.75)
    t.strokes(head | leg & ~hoof, (0, 1, 0.4), density=0.03, lmin=2, lmax=3, amps=(-1, 1), seed=73)
    # sheared areas: body, head top/back (under the wool cap), upper legs
    under_cap = head & (t.Z > -12.6) & ~t.sel("head", "front")
    stubble(t, body, 74, 0.16)
    stubble(t, under_cap, 75, 0.12)
    stubble(t, leg & (t.Y < 18.5), 76, 0.1)
    f = t.face("leg", "front")
    t.lv[f["y"] + f["h"] - 5: f["y"] + f["h"], f["x"] + f["w"] // 2 - 1: f["x"] + f["w"] // 2] -= 2.2
    # face 24x24: col=(x+3)*4, row=(y-2)*4
    sf = t.sel("head", "front")
    t.lv[sf & (t.Y > 5.6) & (np.abs(t.X) < 1.9)] += 1.0  # soft muzzle
    lg = eye_legend(t)
    for cx in (-1.85, 1.85):
        c, r = t.to_face("head", "front", cx, 4.7, -14)
        c0, r0 = int(round(c)) - 2, int(round(r)) - 2
        t.stamp("head", "front", EYE_ADULT, c0, r0, lg)
        t.stamp("head", "front", ["lllll"], c0, r0 - 1, {"l": ("d", -1.6)})
    nose = [".nNNNNn.",
            "..nNNn..",
            "...NN...",
            "...mm...",
            "m..mm..m",
            ".mm..mm."]
    t.stamp("head", "front", nose, 8, 15, {"n": ("m", "nose", 0.8), "N": ("m", "nose", -0.6),
                                            "m": ("m", "nose", 0.4)})


def paint_sheep_baby(t, V, wool_alpha=None):
    sheep_common(t, baby=True)
    t.setmat(t.sel(), "fleece", 0)
    head = t.sel("head")
    leg = t.sel("leg")
    body = t.sel("body")
    t.setmat(head | leg, "face", 0)
    hoof = leg & (t.Y >= 23.0)
    t.setmat(hoof, "hoof", 0.6)
    t.shade(head, top=0.5, bottom=-1.0, vgrad=0.8)
    t.shade(body, top=0.5, bottom=-1.1, vgrad=1.0)
    t.clumps(body, cell=1.0, seed=81, amp=1.0, crease=-1.2)
    t.shade(leg & ~hoof, top=0.3, bottom=-1.0, vgrad=0.0, e_side=-0.25)
    t.lv[leg & ~hoof] -= np.clip((t.Y[leg & ~hoof] - 20.0) / 3.0, 0, 1) * 0.8
    t.shade(hoof, top=0.5, bottom=-1.0, vgrad=0.4, e_top=1.0)
    t.lv[t.sel("leg", "bottom")] -= 1.2
    t.mottle(head | leg & ~hoof, scale=0.8, seed=83, amp=1.0, lo=0.24, hi=0.8)
    # shadow cast by the wool cap / bangs onto the bare skin
    if wool_alpha is not None:
        wm = np.kron(wool_alpha >= 128, np.ones((S, S), bool))
        below = np.roll(wm, 1, 0) & ~wm & head
        t.lv[below] -= 1.3
        below2 = np.roll(wm, 2, 0) & ~wm & head & ~below
        t.lv[below2] -= 0.5
    # face 20x20: col=(x+2.5)*4, row=(y-11)*4
    lg = eye_legend(t)
    for cx in (-1.4, 1.4):
        c, r = t.to_face("head", "front", cx, 13.55, -6)
        c0, r0 = int(round(c)) - 3, int(round(r)) - 3
        t.stamp("head", "front", EYE_BABY, c0, r0, lg)
        t.stamp("head", "front", [".bbb", "bbbb"], c0 + (-2 if cx < 0 else 4), r0 + 6, {"b": ("m", "blush", 0.6)})
    nose = ["nNNn",
            ".NN.",
            ".nn.",
            "m..m"]
    t.stamp("head", "front", nose, 8, 14, {"n": ("m", "nose", 0.6), "N": ("m", "nose", -0.6),
                                           "m": ("m", "face", -2.0)})
    f = None
    for ff in t.faces:
        if ff["label"] == "leg" and ff["face"] == "front":
            t.lv[ff["y"] + ff["h"] - 4: ff["y"] + ff["h"], ff["x"] + ff["w"] // 2 - 1: ff["x"] + ff["w"] // 2] -= 1.8


def wool_material(t):
    t.material("wool", "#eeeeee", dl=0.04, grey=True, top=0.995, bot=0.25, lo=6, hi=4)


def paint_wool(t, V):
    wool_material(t)
    allm = t.sel()
    t.setmat(allm, "wool", 0)
    body = t.sel("body")
    head = t.sel("head")
    leg = t.sel("leg")
    t.shade(allm, top=0.6, bottom=-1.3, vgrad=1.2, e_top=0.3, e_bot=-1.0, e_side=-0.4, e_flat=-0.3)
    t.clumps(body, cell=1.55, seed=91, amp=1.25, crease=-1.7)
    t.clumps(head, cell=1.05, seed=93, amp=1.1, crease=-1.5)
    t.clumps(leg, cell=0.95, seed=95, amp=1.0, crease=-1.4)
    # fluffy scalloped bottom fringe on the leg wool and the belly
    for ff in t.faces:
        if ff["label"] == "leg" and ff["face"] in ("right", "front", "left", "back"):
            for cc in range(ff["w"]):
                k = 2 if (cc // 3) % 2 == 0 else 1
                yy = ff["y"] + ff["h"] - k
                t.lv[yy:ff["y"] + ff["h"], ff["x"] + cc] -= 1.0
    t.lv[leg & (t.Y < 12.6)] -= 0.8  # tucked under the body wool


def paint_wool_baby(t, V):
    wool_material(t)
    allm = t.sel()
    t.setmat(allm, "wool", 0)
    body = t.sel("body")
    head = t.sel("head")
    leg = t.sel("leg")
    t.shade(allm, top=0.6, bottom=-1.2, vgrad=1.0, e_top=0.3, e_bot=-0.9, e_side=-0.35, e_flat=-0.3)
    t.clumps(body, cell=1.0, seed=97, amp=1.15, crease=-1.6)
    t.clumps(head, cell=0.8, seed=98, amp=1.0, crease=-1.4)
    t.clumps(leg, cell=0.7, seed=99, amp=0.9, crease=-1.3)
    # darker underside lip on the fringe texels that border bare skin
    edge = allm & ~np.roll(t.mask, -1, 0) & (np.abs(t.up) < 0.5)
    t.lv[edge] -= 1.0
    t.lv[leg & (t.Y < 19.4)] -= 0.7


def paint_undercoat(t, V):
    wool_material(t)
    allm = t.sel()
    t.setmat(allm, "wool", -0.6)
    t.shade(allm, top=0.5, bottom=-1.1, vgrad=0.8, e_top=0.0, e_bot=0.0, e_side=0.0, e_flat=0.0)
    t.clumps(allm, cell=0.6, seed=101, amp=1.0, crease=-1.4)
    # each isolated tuft: lit top texel row, shadowed bottom row
    m = t.mask
    top_row = m & ~np.roll(m, 1, 0)
    bot_row = m & ~np.roll(m, -1, 0)
    t.lv[top_row & allm] += 0.8
    t.lv[bot_row & allm] -= 1.0


# ---------------------------------------------------------------------------
# CHICKEN
# ---------------------------------------------------------------------------

def chicken_common(t):
    t.material("feather", "#f2ede3", dl=0.042, hs=4, top=0.99)
    t.material("cream", "#eee2c8", dl=0.045, hs=4)
    t.material("red", "#d8392f", dl=0.06, hs=5)
    t.material("beak", "#f0b23a", dl=0.06, hs=5)
    t.material("leg", "#ef8b2e", dl=0.06, hs=5)


def scallops(t, sel, flow, size=1.5, seed=0, dark=-1.2, light=0.6):
    """Overlapping feather rows (scalloped), continuous in 3D along the flow."""
    fl = np.array(flow, float)
    fl /= np.linalg.norm(fl)
    s = (t.P @ fl) / size
    out = np.zeros((t.H, t.W))
    for i, f in enumerate(t.faces):
        sub = (slice(f["y"], f["y"] + f["h"]), slice(f["x"], f["x"] + f["w"]))
        own = (t.fid[sub] == i) & sel[sub]
        if not own.any():
            continue
        n = f["n"]
        side = np.cross(n, fl)
        if np.linalg.norm(side) < 0.3:
            side = f["du"] / np.linalg.norm(f["du"])
        side /= np.linalg.norm(side)
        q = (t.P[sub] @ side) / size
        row = np.floor(s[sub])
        qq = q + 0.5 * (row % 2)
        lt = qq - np.floor(qq) - 0.5          # -0.5..0.5 across a feather
        ls = s[sub] - row                     # 0..1 along
        edge = ls > 0.82 - 1.4 * lt * lt
        tip = edge & (ls < 0.82 - 1.4 * lt * lt + 0.25)
        blk = out[sub]
        blk[own & tip] += dark
        blk[own & ~edge & (ls < 0.3) & (np.abs(lt) < 0.25)] += light
    t.lv[sel] += out[sel]


def paint_chicken(t, V):
    chicken_common(t)
    allm = t.sel()
    t.setmat(allm, "feather", 0)
    head, body, wing = t.sel("head"), t.sel("body"), t.sel("wing")
    t.setmat(t.sel("beak"), "beak", 0)
    t.setmat(t.sel("wattle"), "red", 0)
    t.setmat(t.sel("leg"), "leg", 0)
    breast = body & ((t.N[..., 2] < -0.5) | (t.N[..., 1] > 0.5))
    t.setmat(breast, "cream", 0)
    t.shade(t.sel(["head", "body", "wing", "beak", "wattle"]), top=0.5, bottom=-1.1, vgrad=1.0)
    t.lv[t.sel("beak", facing="up")] += 0.6
    scallops(t, body & t.sel(facing="up"), (0, 0, 1), size=1.35, seed=1)
    scallops(t, body & t.sel(facing="side") & ~breast, (0, 0.35, 1), size=1.35, seed=2)
    scallops(t, breast, (0, 1, 0.2), size=1.2, seed=3, dark=-1.0)
    t.strokes(head, (0, 1, 0.5), density=0.04, lmin=2, lmax=3, amps=(-1, 1), seed=111)
    # tail feathers on the rear face
    rear = t.sel("body", facing="south")
    for k, xx in enumerate((-2.0, -0.7, 0.7, 2.0)):
        fe = rear & (np.abs(t.X - xx) < 0.62) & (t.Y < 17.2 - 0.4 * abs(xx))
        t.lv[fe] += 0.6
        t.lv[rear & (np.abs(np.abs(t.X - xx) - 0.62) < 0.13) & (t.Y < 17.2 - 0.4 * abs(xx))] -= 1.6
        t.lv[fe & (t.Y < 13.7)] -= 1.2
    # wings: coverts on top, long flight feathers below and behind
    wy = (t.Y - 13.0) / 4.0
    wz = (t.Z + 3.0) / 6.0
    ws = wing & t.sel(facing="side")
    edge_y = 0.40 + 0.18 * wz                       # coverts / flight-feather boundary
    scallops(t, ws & (wy < edge_y), (0, 0.3, 1), size=1.0, seed=4, dark=-1.0)
    t.lv[ws & (np.abs(wy - edge_y) < 0.04)] -= 1.6
    prim = ws & (wy >= edge_y + 0.04)
    sv = (wy - 0.42 * wz) / 0.2                     # feather strips slanting down-back
    fr = sv - np.floor(sv)
    t.lv[prim & (fr < 0.2)] -= 1.5                  # separation lines
    t.lv[prim & (fr >= 0.2) & (fr < 0.4)] += 0.7    # sheen along each feather's top
    t.lv[prim & (wz > 0.82)] -= 0.7                 # darker tips
    t.lv[prim & (wz > 0.82) & (fr > 0.75)] -= 0.6
    t.lv[wing & (t.N[..., 1] > 0.5)] -= 0.8

    # comb on top of the head + its front/back ends
    comb = head & (np.abs(t.X) < 0.8) & ((t.N[..., 1] < -0.5) | ((t.Y < 9.9) & (np.abs(t.N[..., 2]) > 0.5)))
    t.setmat(comb, "red", 0.6)
    t.lv[comb & (np.abs(t.X) > 0.5)] -= 1.0
    serr = comb & (t.N[..., 1] < -0.5) & ((np.floor((t.Z + 6) * 2) % 2) == 0) & (np.abs(t.X) > 0.25)
    t.lv[serr] -= 0.9
    # wattle lobes
    wf = t.face("wattle", "front")
    t.stamp("wattle", "front", ["...dd...", "...dd...", "...d....", "........",
                                "........", "........", "s......s", "ssssssss"], 0, 0, {"d": ("d", -1.6), "s": ("d", -1.0)})
    t.stamp("wattle", "front", [".hh.", "h..."], 1, 1, {"h": ("d", 1.3)})
    # beak: nostrils + mouth line
    t.stamp("beak", "top", ["........", "...n..n."], 4, 0, {"n": ("d", -2.2)})
    for fc in ("right", "left"):
        t.stamp("beak", fc, ["", "", "", "mmmmmmmm"], 0, 0, {"m": ("d", -1.8)})
    t.stamp("beak", "front", ["", "", "", "mmmmmmmmmmmmmmmm"], 0, 0, {"m": ("d", -1.8)})
    t.lv[t.sel("beak", "front") & (t.Y > 12.4)] -= 0.6
    # eyes wrapping round the front corners of the head
    lg = {"k": ("c", "#1c1612"), "w": ("c", "#fffdf6"), "r": ("c", "#b5562a")}
    eye_side = ["rkkk",
                "kkwk",
                "kkkk",
                "kkkk",
                "rkkk"]
    for fc in ("right", "left"):
        f = t.face("head", fc)
        c, r = t.to_face("head", fc, -2 if fc == "right" else 2, 9.7, -6.0)
        cc = int(round(c))
        flip = cc < f["w"] // 2
        c0 = cc - 4 if not flip else cc
        t.stamp("head", fc, eye_side, c0, 3, lg, flip=flip)
    ef = ["kk", "kk", "kk", "kk", "kk"]
    t.stamp("head", "front", ef, 0, 3, lg)
    t.stamp("head", "front", ef, 14, 3, lg)
    # legs: scaly orange shank (only the back column is opaque) and toes
    lg_ = t.sel("leg")
    t.shade(lg_, top=0.4, bottom=-0.6, vgrad=0.0, e_side=0.0, e_top=0.0, e_bot=0.0, e_flat=0.0)
    for ff in t.faces:
        if ff["label"] == "leg" and ff["face"] in ("right", "front", "left", "back"):
            x0, y0 = ff["x"], ff["y"]
            for rr in range(ff["h"]):
                if rr % 4 == 3:
                    t.lv[y0 + rr, x0:x0 + ff["w"]] -= 1.1
            t.lv[y0:y0 + ff["h"], x0 + 4] -= 0.8
            t.lv[y0:y0 + ff["h"], x0 + 7] += 0.8
            t.lv[y0:y0 + 2, x0:x0 + ff["w"]] -= 1.0
    fb = t.face("leg", "bottom")
    x0, y0 = fb["x"], fb["y"]
    t.lv[y0 + 4:y0 + 12, x0 + 3] -= 1.6
    t.lv[y0 + 4:y0 + 12, x0 + 8] -= 1.6
    t.lv[y0 + 11, x0:x0 + 12] -= 1.4   # claw tips (front edge)
    t.lv[y0 + 4:y0 + 11, x0 + 1] += 0.8
    t.lv[y0 + 4:y0 + 11, x0 + 5] += 0.8
    t.lv[y0 + 4:y0 + 11, x0 + 10] += 0.8
    t.lv[y0:y0 + 4, x0 + 5] += 0.8


def paint_chick(t, V):
    t.material("down", "#fde46c", dl=0.05, hs=5, top=0.975, sat=0.02)
    t.material("pale", "#fef0bb", dl=0.045, hs=5, sat=0.02)
    t.material("beak", "#f28b2c", dl=0.06, hs=5)
    t.material("leg", "#ee8a2e", dl=0.06, hs=5)
    t.material("blush", "#f7a07a", dl=0.04)
    allm = t.sel()
    t.setmat(allm, "down", 0)
    body = t.sel("body")
    t.setmat(body & (t.N[..., 1] > 0.5), "pale", 0.4)
    t.setmat(t.sel("beak"), "beak", 0)
    t.setmat(t.sel(["leg", "foot"]), "leg", 0)
    wing = t.sel("wing")
    t.shade(body, top=0.6, bottom=-0.8, vgrad=0.6, e_top=0.6, e_bot=-0.6, e_side=-0.35)
    t.shade(t.sel("beak"), top=0.6, bottom=-1.0, vgrad=0.5)
    t.lv[body & t.sel(facing="north") & (t.Y > 21.0)] += 0.6     # soft lighter chest
    t.strokes(body, (0, 1, 0.6), density=0.045, lmin=2, lmax=2, amps=(1, -1), probs=(0.6, 0.4), seed=121)
    t.lv[wing] -= 1.0
    for ff in t.faces:
        if ff["label"] == "wing":
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 1] -= 0.8
            t.lv[ff["y"] + ff["h"] - 2:ff["y"] + ff["h"], ff["x"]:ff["x"] + ff["w"]] -= 0.8
        if ff["label"] == "leg":
            t.lv[ff["y"] + 3, ff["x"]:ff["x"] + ff["w"]] -= 1.0
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"]] -= 0.6
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + ff["w"] - 1] += 0.6
        if ff["label"] == "foot" and ff["face"] == "top":
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 1] -= 1.2
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 2] -= 1.2
            t.lv[ff["y"], ff["x"]:ff["x"] + ff["w"]] -= 0.8
    # tuft on top of the head
    t.stamp("body", "top", ["......", "...h..", "..dh..", "..d.h.", "...d..", "......"], 5, 5,
            {"d": ("d", -1.6), "h": ("d", 1.2)})
    # face 16x16: col=(x+2)*4, row=(y-18)*4; beak covers cols 4-11, rows 8-11
    lg = eye_legend(t, dark="#1d1612")
    t.stamp("body", "front", EYE_TINY, 2, 3, lg)
    t.stamp("body", "front", EYE_TINY, 10, 3, lg)
    t.stamp("body", "front", [".bb", "bbb"], 0, 9, {"b": ("m", "blush", 0.4)})
    t.stamp("body", "front", ["bb.", "bbb"], 13, 9, {"b": ("m", "blush", 0.4)})
    t.stamp("beak", "front", ["", "", "mmmmmmmm"], 0, 0, {"m": ("d", -1.6)})
    t.lv[t.sel("beak", "top")] += 0.8
    # fluffy tail tuft on the back face
    t.stamp("body", "back", ["......", "..hh..", ".hddh.", "..dd.."], 5, 2, {"d": ("d", -1.2), "h": ("d", 1.0)})


# ---------------------------------------------------------------------------
# HARVESTMC RED HEN (the server's own breed, used for chicken_temperate):
# russet body, golden neck hackles that drape over the shoulders, a glossy
# black tail with a green sheen, black-tipped wings, a fluffy buff underside,
# red comb / wattles / face / earlobes, orange eyes, yellow beak and legs.
# Chicks are warm buff with a chestnut stripe down the back.
# ---------------------------------------------------------------------------

def _tri(u):
    """Triangle wave 0..1..0 with period 1 (pointed feather tips)."""
    return 1 - 2 * np.abs(u - np.floor(u) - 0.5)


def red_hen_materials(t):
    t.material("chestnut", "#ad5428", dl=0.05, hs=4)
    t.material("russet", "#c0672f", dl=0.05, hs=4)
    t.material("gold", "#d2843a", dl=0.05, hs=4, top=0.97)
    t.material("buff", "#dfb07e", dl=0.045, hs=4)
    t.material("tail", "#2a2422", dl=0.05, hs=2, sat=0.0)
    t.material("sheen", "#2c5143", dl=0.05, hs=2)
    t.material("red", "#d62f28", dl=0.06, hs=5)
    t.material("beak", "#f1d27a", dl=0.06, hs=5)
    t.material("leg", "#e8b23a", dl=0.06, hs=5)


def paint_red_hen(t, V):
    red_hen_materials(t)
    head, body, wing = t.sel("head"), t.sel("body"), t.sel("wing")
    t.setmat(t.sel(), "chestnut", 0)
    t.setmat(head, "gold", 0)
    t.setmat(t.sel("beak"), "beak", 0)
    t.setmat(t.sel("wattle"), "red", 0)
    t.setmat(t.sel("leg"), "leg", 0)
    top = body & t.sel(facing="up")
    breast = body & t.sel(facing="north")
    under = body & t.sel(facing="down")
    rear = body & t.sel(facing="south")
    sides = body & (np.abs(t.N[..., 0]) > 0.5)
    t.setmat(breast, "russet", 0)
    t.setmat(under, "buff", 0)
    t.setmat(sides & (t.Y > 18.1), "buff", 0)
    t.setmat(wing & t.sel(facing="side"), "russet", 0.3)   # folded wing a shade lighter than the body
    # golden hackle cape: pointed feathers draping over the shoulders and the top of the breast
    cape = top & (t.Z < -2.9 + 1.0 * _tri(t.X / 0.95 + 0.25))
    bib = breast & (t.Y < 13.8 + 0.8 * _tri(t.X / 0.95 + 0.25))
    t.setmat(cape, "gold", 0)
    t.setmat(bib, "gold", -0.3)
    # glossy black tail: coverts on the rear of the back, sickle feathers on the rear face
    lobes = 2 * ((t.X / 1.2 + 0.5) - np.floor(t.X / 1.2 + 0.5)) - 1
    coverts = top & (t.Z > 1.9 + 0.55 * lobes * lobes)
    tail_line = 16.5 + 0.45 * np.cos(t.X * 1.6)
    tail = (rear & (t.Y < tail_line)) | (sides & (t.Z > 3.05) & (t.Y < 15.9))
    t.setmat(coverts | tail, "tail", 0)
    t.setmat(rear & (t.Y > 18.0), "buff", 0)

    t.shade(t.sel(["head", "body", "wing", "beak", "wattle"]), top=0.5, bottom=-1.1, vgrad=1.0)
    t.lv[t.sel("beak", facing="up")] += 0.6

    # feather rows on the russet parts, hackle streaks on the gold, fluff underneath
    plain_top = top & ~cape & ~coverts
    scallops(t, plain_top, (0, 0, 1), size=1.35, seed=1)
    scallops(t, sides & ~tail & (t.Y <= 18.1), (0, 0.35, 1), size=1.35, seed=2)
    scallops(t, breast & ~bib, (0, 1, 0.2), size=1.2, seed=3, dark=-1.0)
    scallops(t, coverts, (0, 0, 1), size=1.1, seed=4, dark=-0.9, light=0.9)
    t.strokes(cape, (0, 0, 1), density=0.09, lmin=2, lmax=4, amps=(-1.3, 0.9), probs=(0.55, 0.45), seed=201)
    t.strokes(bib, (0, 1, 0), density=0.09, lmin=2, lmax=3, amps=(-1.2, 0.9), probs=(0.5, 0.5), seed=202)
    t.strokes(under | (rear & (t.Y > 18.0)) | (sides & (t.Y > 18.1)), (0, 0, 1), density=0.07, lmin=1, lmax=3,
              amps=(1, -1), probs=(0.5, 0.5), seed=203)
    # cape / bib rims: a dark line where the gold tips lie on the russet
    for m, cut in ((cape, top & ~cape), (bib, breast & ~bib)):
        rim = cut & (np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1))
        t.lv[rim] -= 1.2

    # neck hackles: long golden feathers with dark shafts running down the lower head
    neck = head & (t.Y > 11.4) & (np.abs(t.N[..., 1]) < 0.5)
    t.strokes(neck, (0, 1, 0), density=0.10, lmin=3, lmax=5, amps=(-1.4, 0.9), probs=(0.55, 0.45), seed=204)
    t.lv[head & (t.Y < 11.0)] += 0.5
    t.strokes(head & (t.Y <= 11.4), (0, 1, 0.5), density=0.04, lmin=2, lmax=3, amps=(-1, 1), seed=205)
    t.lv[head & (t.Y > 14.2)] -= 0.6

    # tail: feathers fanning out upward (rays from below the tail), a green gloss near the top of each
    fan = tail & rear
    sec = np.arctan2(t.X, 19.2 - t.Y) / 0.30 + 0.5
    fr_ = sec - np.floor(sec)
    t.lv[fan & (fr_ < 0.14)] -= 1.3
    t.lv[fan & (fr_ >= 0.2) & (fr_ < 0.42) & (t.Y < 15.0)] += 0.6
    t.setmat(fan & (fr_ >= 0.55) & (fr_ < 0.78) & (t.Y < 14.4), "sheen", None)
    t.lv[fan & (t.Y > tail_line - 0.3)] -= 0.7
    gloss = coverts & (vnoise(t.P, 0.6, 31) > 0.64)
    t.setmat(gloss, "sheen", None)

    # wings: russet coverts, a dark bar, then flight feathers with black tips
    wy = (t.Y - 13.0) / 4.0
    wz = (t.Z + 3.0) / 6.0
    ws = wing & t.sel(facing="side")
    edge_y = 0.40 + 0.18 * wz
    scallops(t, ws & (wy < edge_y), (0, 0.3, 1), size=1.0, seed=6, dark=-1.0)
    t.lv[ws & (wy < 0.30) & (wz < 0.25)] += 0.7                  # sunlit shoulder
    t.lv[ws & (np.abs(wy - edge_y) < 0.05)] -= 1.6
    prim = ws & (wy >= edge_y + 0.05)
    sv = (wy - 0.42 * wz) / 0.2
    fr = sv - np.floor(sv)
    black_tip = prim & (wz > 0.76 + 0.12 * fr)
    t.setmat(black_tip, "tail", 0.2)
    t.lv[prim & (fr < 0.2)] -= 1.4
    t.lv[prim & (fr >= 0.2) & (fr < 0.4)] += 0.7
    t.lv[wing & (t.N[..., 1] > 0.5)] -= 0.8
    t.lv[wing & (t.N[..., 1] < -0.5)] += 0.3
    t.lv[ws & ((t.edge == 2) | ((t.edge == 3) & (t.Z > 2.0)))] -= 1.2   # outline the folded wing
    t.lv[ws & (t.edge == 1)] += 0.4

    # bare red face round the eyes, earlobes behind them
    hs = head & (np.abs(t.N[..., 0]) > 0.5)
    face = hs & ((((t.Z + 6.0) / 1.35) ** 2 + ((t.Y - 10.4) / 1.05) ** 2) <= 1.0)
    face |= head & t.sel(facing="north") & (np.abs(t.X) > 1.45) & (t.Y > 9.5) & (t.Y < 11.3)
    t.setmat(face, "red", 0.0)
    lobe = hs & ((((t.Z + 4.55) / 0.42) ** 2 + ((t.Y - 12.0) / 0.55) ** 2) <= 1.0)
    t.setmat(lobe, "red", 0.2)
    t.lv[lobe & (t.Y < 11.75)] += 0.8
    t.lv[lobe & (t.Y > 12.35)] -= 0.8

    # comb on top of the head + its front/back ends, serrated
    comb = head & (np.abs(t.X) < 0.8) & ((t.N[..., 1] < -0.5) | ((t.Y < 9.9) & (np.abs(t.N[..., 2]) > 0.5)))
    t.setmat(comb, "red", 0.7)
    t.lv[comb & (np.abs(t.X) > 0.5)] -= 1.0
    serr = comb & (t.N[..., 1] < -0.5) & ((np.floor((t.Z + 6) * 2) % 2) == 0) & (np.abs(t.X) > 0.25)
    t.lv[serr] -= 0.9
    # wattle lobes
    t.stamp("wattle", "front", ["...dd...", "...dd...", "...d....", "........",
                                "........", "........", "s......s", "ssssssss"], 0, 0, {"d": ("d", -1.6), "s": ("d", -1.0)})
    t.stamp("wattle", "front", [".hh.", "h..."], 1, 1, {"h": ("d", 1.3)})
    # beak: nostrils, mouth line, darker hooked tip
    t.stamp("beak", "top", ["........", "...n..n."], 4, 0, {"n": ("d", -2.2)})
    for fc in ("right", "left"):
        t.stamp("beak", fc, ["", "", "", "mmmmmmmm"], 0, 0, {"m": ("d", -1.8)})
    t.stamp("beak", "front", ["", "", "", "mmmmmmmmmmmmmmmm"], 0, 0, {"m": ("d", -1.8)})
    t.lv[t.sel("beak", "front") & (t.Y > 12.4)] -= 0.6
    t.lv[t.sel("beak") & (t.Z < -7.5)] -= 0.5
    # orange eyes wrapping round the front corners of the head
    lg = {"k": ("c", "#160f0c"), "w": ("c", "#fffbf0"), "o": ("c", "#e0822a"), "r": ("c", "#a8431f")}
    eye_side = [".oo.",
                "okko",
                "okwr",
                "okkr",
                ".rr."]
    for fc in ("right", "left"):
        f = t.face("head", fc)
        c, r = t.to_face("head", fc, -2 if fc == "right" else 2, 9.7, -6.0)
        cc = int(round(c))
        flip = cc < f["w"] // 2
        c0 = cc - 4 if not flip else cc
        t.stamp("head", fc, eye_side, c0, 3, lg, flip=flip)
    t.stamp("head", "front", ["o.", "kk", "kk", "kr", "r."], 0, 3, lg)
    t.stamp("head", "front", [".o", "kk", "kk", "rk", ".r"], 14, 3, lg)

    # legs: scaly yellow shanks and toes
    lg_ = t.sel("leg")
    t.shade(lg_, top=0.4, bottom=-0.6, vgrad=0.0, e_side=0.0, e_top=0.0, e_bot=0.0, e_flat=0.0)
    for ff in t.faces:
        if ff["label"] == "leg" and ff["face"] in ("right", "front", "left", "back"):
            x0, y0 = ff["x"], ff["y"]
            for rr in range(ff["h"]):
                if rr % 4 == 3:
                    t.lv[y0 + rr, x0:x0 + ff["w"]] -= 1.1
            t.lv[y0:y0 + ff["h"], x0 + 4] -= 0.8
            t.lv[y0:y0 + ff["h"], x0 + 7] += 0.8
            t.lv[y0:y0 + 2, x0:x0 + ff["w"]] -= 1.0
    fb = t.face("leg", "bottom")
    x0, y0 = fb["x"], fb["y"]
    t.lv[y0 + 4:y0 + 12, x0 + 3] -= 1.6
    t.lv[y0 + 4:y0 + 12, x0 + 8] -= 1.6
    t.lv[y0 + 11, x0:x0 + 12] -= 1.4
    t.lv[y0 + 4:y0 + 11, x0 + 1] += 0.8
    t.lv[y0 + 4:y0 + 11, x0 + 5] += 0.8
    t.lv[y0 + 4:y0 + 11, x0 + 10] += 0.8
    t.lv[y0:y0 + 4, x0 + 5] += 0.8


def paint_red_chick(t, V):
    t.material("down", "#f6cf83", dl=0.05, hs=5, top=0.975, sat=0.02)
    t.material("pale", "#fbe5b4", dl=0.045, hs=5, sat=0.02)
    t.material("stripe", "#b8723c", dl=0.05, hs=4)
    t.material("beak", "#f0a052", dl=0.06, hs=5)
    t.material("leg", "#efa848", dl=0.06, hs=5)
    t.material("blush", "#f3a07c", dl=0.04)
    body = t.sel("body")
    t.setmat(t.sel(), "down", 0)
    t.setmat(body & (t.N[..., 1] > 0.5), "pale", 0.4)
    t.setmat(body & t.sel(facing="north") & (t.Y > 20.6), "pale", 0.2)
    t.setmat(t.sel("beak"), "beak", 0)
    t.setmat(t.sel(["leg", "foot"]), "leg", 0)
    wing = t.sel("wing")
    # soft chestnut stripe from the crown down the back
    stripe = body & (np.abs(t.X) < 0.5 + 0.12 * np.sin(t.Z * 2.3)) & \
        ((t.N[..., 1] < -0.5) & (t.Z > -1.4) | (t.sel(facing="south") & (t.Y < 20.6)))
    t.setmat(stripe, "stripe", 0)
    t.shade(body, top=0.6, bottom=-0.8, vgrad=0.6, e_top=0.6, e_bot=-0.6, e_side=-0.35)
    t.shade(t.sel("beak"), top=0.6, bottom=-1.0, vgrad=0.5)
    t.strokes(body, (0, 1, 0.6), density=0.05, lmin=2, lmax=2, amps=(1, -1), probs=(0.6, 0.4), seed=221)
    rim = body & ~stripe & (np.roll(stripe, 1, 1) | np.roll(stripe, -1, 1))
    t.lv[rim] += 0.7
    t.lv[wing] -= 0.8
    for ff in t.faces:
        if ff["label"] == "wing":
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 1] -= 0.8
            t.lv[ff["y"] + ff["h"] - 2:ff["y"] + ff["h"], ff["x"]:ff["x"] + ff["w"]] -= 0.8
        if ff["label"] == "leg":
            t.lv[ff["y"] + 3, ff["x"]:ff["x"] + ff["w"]] -= 1.0
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"]] -= 0.6
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + ff["w"] - 1] += 0.6
        if ff["label"] == "foot" and ff["face"] == "top":
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 1] -= 1.2
            t.lv[ff["y"]:ff["y"] + ff["h"], ff["x"] + 2] -= 1.2
            t.lv[ff["y"], ff["x"]:ff["x"] + ff["w"]] -= 0.8
    t.setmat(wing & (t.Z > 0.6), "stripe", 0.6)
    # tuft on top of the head
    t.stamp("body", "top", ["......", "...h..", "..dh..", "..d.h.", "...d..", "......"], 5, 5,
            {"d": ("d", -1.6), "h": ("d", 1.2)})
    lg = eye_legend(t, dark="#1d1612")
    t.stamp("body", "front", EYE_TINY, 2, 3, lg)
    t.stamp("body", "front", EYE_TINY, 10, 3, lg)
    t.stamp("body", "front", [".bb", "bbb"], 0, 9, {"b": ("m", "blush", 0.4)})
    t.stamp("body", "front", ["bb.", "bbb"], 13, 9, {"b": ("m", "blush", 0.4)})
    t.stamp("beak", "front", ["", "", "mmmmmmmm"], 0, 0, {"m": ("d", -1.6)})
    t.lv[t.sel("beak", "top")] += 0.8
    t.stamp("body", "back", ["......", "..hh..", ".hddh.", "..dd.."], 5, 2, {"d": ("d", -1.2), "h": ("d", 1.0)})


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

def model_quads(key, parts=None):
    m = MODELS[key]
    quads = []
    for label, part, u, v, org, size, grow, mirror in m["cubes"]:
        if parts is not None and part not in parts:
            continue
        R, t = part_transform(m, part)
        for fname, Vs, (u1, v1, u2, v2), n in cube_polys(u, v, org, size, grow, mirror):
            if u1 == u2 or v1 == v2:
                continue
            Wv = np.array([R @ p + t for p in Vs])
            quads.append((Wv, (u1, v1, u2, v2), R @ n))
    return quads


def _roty(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def render(layers, yaw, pitch, scale, size, bg=(46, 52, 58), parts=None):
    """Orthographic z-buffered render of model boxes. layers: [(model key, RGBA tex, tint)]."""
    Wd, Hd = size
    img = np.zeros((Hd, Wd, 3))
    img[:] = bg
    depth = np.full((Hd, Wd), -1e9)
    R = _rotx(pitch) @ _roty(yaw)
    flip = np.array([-1.0, -1.0, 1.0])
    # centre on the first layer's bounding box
    allv = np.concatenate([q[0] for q in model_quads(layers[0][0], parts)]) * flip
    allv = allv @ R.T
    cx = Wd / 2 - (allv[:, 0].min() + allv[:, 0].max()) / 2 * scale
    cy = Hd / 2 + (allv[:, 1].min() + allv[:, 1].max()) / 2 * scale
    for key, tex, tint in layers:
        th, tw = tex.shape[:2]
        uw, vh = MODELS[key]["tex"]
        tf = tex.astype(float)
        for Wv, (u1, v1, u2, v2), n in model_quads(key, parts):
            D = (Wv * flip) @ R.T
            nd = n * flip
            sx = cx + D[:, 0] * scale
            sy = cy - D[:, 1] * scale
            z = D[:, 2]
            e0 = np.array([sx[0] - sx[1], sy[0] - sy[1]])
            e2 = np.array([sx[2] - sx[1], sy[2] - sy[1]])
            det = e0[0] * e2[1] - e0[1] * e2[0]
            if abs(det) < 1e-6:
                continue
            x0, x1 = int(max(0, math.floor(sx.min()))), int(min(Wd - 1, math.ceil(sx.max())))
            y0, y1 = int(max(0, math.floor(sy.min()))), int(min(Hd - 1, math.ceil(sy.max())))
            if x1 < x0 or y1 < y0:
                continue
            ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
            dx, dy = xs - sx[1], ys - sy[1]
            a = (dx * e2[1] - dy * e2[0]) / det
            b = (e0[0] * dy - e0[1] * dx) / det
            ins = (a >= 0) & (a < 1) & (b >= 0) & (b < 1)
            if not ins.any():
                continue
            u = u1 + a * (u2 - u1)
            v = v1 + b * (v2 - v1)
            ix = np.clip(np.floor(u / uw * tw).astype(int), int(min(u1, u2) / uw * tw), int(max(u1, u2) / uw * tw) - 1)
            iy = np.clip(np.floor(v / vh * th).astype(int), int(min(v1, v2) / vh * th), int(max(v1, v2) / vh * th) - 1)
            tx = tf[iy, ix]
            zz = z[1] + a * (z[0] - z[1]) + b * (z[2] - z[1])
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            ok = ins & (tx[..., 3] > 127) & (zz >= sub - 1e-3)
            if not ok.any():
                continue
            ny = nd[1]
            light = 1.0 if ny > 0.5 else (0.5 if ny < -0.5 else (0.8 if abs(nd[2]) > 0.5 else 0.62))
            col = tx[..., :3] * np.array(tint) / 255.0 * light
            blk = img[y0:y1 + 1, x0:x1 + 1]
            blk[ok] = col[ok]
            sub[ok] = zz[ok]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


VIEWS = [("front 3/4", math.pi + 0.62, 0.42), ("side", math.pi / 2, 0.12),
         ("rear 3/4", -0.62, 0.42), ("top", math.pi, 1.25)]
HEAD_PARTS = {"head", "beak", "red_thing"}
CLOSE_VIEWS = [("head front", math.pi, 0.08, 2.2, HEAD_PARTS), ("head 3/4", math.pi + 0.75, 0.3, 2.0, HEAD_PARTS),
               ("head side", -math.pi / 2, 0.05, 2.0, HEAD_PARTS), ("from below", math.pi + 0.5, -0.7, 1.0, None)]


def preview_3d(rows, scale, path, title, close=True):
    """rows: [(row label, layers)] -> full-body views per row (+ close-ups of the first row)."""
    vw, vh = 330, 300
    pad = 22
    grid = []
    for lab, layers in rows:
        grid.append([(lab, layers, vn, yaw, pitch, scale, None) for vn, yaw, pitch in VIEWS])
    if close:
        lab, layers = rows[0]
        grid.append([(lab, layers, vn, yaw, pitch, scale * k, parts) for vn, yaw, pitch, k, parts in CLOSE_VIEWS])
    sheet = Image.new("RGB", (4 * vw, len(grid) * (vh + pad) + pad), (30, 33, 38))
    d = ImageDraw.Draw(sheet)
    d.text((6, 4), title, fill=(235, 235, 235))
    for ri, row in enumerate(grid):
        for vi, (lab, layers, vn, yaw, pitch, sc, parts) in enumerate(row):
            if parts is not None:
                parts = (parts & set(MODELS[layers[0][0]]["parts"])) or None
            im = render(layers, yaw, pitch, sc, (vw, vh), parts=parts)
            sheet.paste(im, (vi * vw, pad + ri * (vh + pad)))
            d.text((vi * vw + 6, pad + ri * (vh + pad) + 4), "%s - %s" % (lab, vn), fill=(235, 235, 235))
    sheet.save(path)


def preview_flat(t, rgba, path, title):
    mag = max(2, min(8, 768 // t.W))
    W, H = t.W * mag, t.H * mag
    sheet = Image.new("RGB", (W * 2 + 30, H + 40), (30, 33, 38))
    d = ImageDraw.Draw(sheet)
    d.text((8, 6), title + "   (left: new %dx%d, right: vanilla alpha mask + detected faces)" % (t.W, t.H),
           fill=(235, 235, 235))
    yy, xx = np.mgrid[0:t.H, 0:t.W]
    chk = np.where(((xx // 4 + yy // 4) % 2) == 0, 70, 90).astype(np.uint8)
    base = np.stack([chk] * 3, -1).astype(float)
    a = rgba[..., 3:4] / 255.0
    comp = (rgba[..., :3] * a + base * (1 - a)).astype(np.uint8)
    sheet.paste(Image.fromarray(comp).resize((W, H), Image.NEAREST), (10, 30))
    mk = np.where(t.mask, 225, 45).astype(np.uint8)
    mimg = Image.fromarray(np.stack([mk] * 3, -1)).resize((W, H), Image.NEAREST)
    md = ImageDraw.Draw(mimg)
    pal = [(220, 60, 60), (60, 150, 230), (60, 180, 90), (230, 150, 40), (160, 80, 200), (40, 170, 170)]
    for i, f in enumerate(t.faces):
        c = pal[FACE_NAMES.index(f["face"])]
        md.rectangle([f["x"] * mag, f["y"] * mag, (f["x"] + f["w"]) * mag - 1, (f["y"] + f["h"]) * mag - 1], outline=c)
        if f["w"] * mag >= 24 and f["h"] * mag >= 10:
            md.text((f["x"] * mag + 2, f["y"] * mag + 1), "%s %s" % (f["label"], f["face"][:2]), fill=c)
    sheet.paste(mimg, (W + 20, 30))
    sheet.save(path)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

TEXTURES = [
    ("cow/cow_temperate.png", "cow", paint_cow),
    ("cow/cow_temperate_baby.png", "cow_baby", paint_cow_baby),
    ("pig/pig_temperate.png", "pig", paint_pig),
    ("pig/pig_temperate_baby.png", "pig_baby", paint_pig_baby),
    # paint_chicken / paint_chick are the earlier white hen + yellow chick
    ("chicken/chicken_temperate.png", "chicken", paint_red_hen),
    ("chicken/chicken_temperate_baby.png", "chicken_baby", paint_red_chick),
    ("sheep/sheep.png", "sheep", paint_sheep),
    ("sheep/sheep_baby.png", "sheep_baby", paint_sheep_baby),
    ("sheep/sheep_wool.png", "sheep_fur", paint_wool),
    ("sheep/sheep_wool_baby.png", "sheep_baby", paint_wool_baby),
    ("sheep/sheep_wool_undercoat.png", "sheep", paint_undercoat),
]


def load_alpha(path):
    im = Image.open(path).convert("RGBA")
    return np.array(im)[..., 3]


def generate(vanilla, out_dir):
    results = {}
    alphas = {rel: load_alpha(os.path.join(vanilla, rel)) for rel, _, _ in TEXTURES}
    for rel, key, painter in TEXTURES:
        t = Tex(key, alphas[rel])
        if painter is paint_sheep_baby:
            painter(t, alphas, wool_alpha=alphas["sheep/sheep_wool_baby.png"])
        else:
            painter(t, alphas)
        rgba = t.compose()
        # hard guarantee: alpha is exactly the 4x vanilla mask
        assert ((rgba[..., 3] > 0) == t.mask).all()
        dst = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        Image.fromarray(rgba).save(dst, optimize=True)
        results[rel] = (t, rgba)
        for w in t.warnings:
            print("  note:", rel, w)
        print("wrote %-36s %dx%d" % (rel, t.W, t.H))
    return results


DYE = {"white": (249, 255, 254), "pink": (243, 139, 170), "light_blue": (58, 179, 218), "yellow": (254, 216, 61)}


def previews(res, pdir):
    os.makedirs(pdir, exist_ok=True)
    for rel, (t, rgba) in res.items():
        name = os.path.splitext(os.path.basename(rel))[0]
        preview_flat(t, rgba, os.path.join(pdir, "flat_%s.png" % name), rel)
    W = (255, 255, 255)
    g = lambda r: res[r][1]
    preview_3d([("adult", [("cow", g("cow/cow_temperate.png"), W)])], 7.5, os.path.join(pdir, "3d_cow.png"), "cow_temperate")
    preview_3d([("baby", [("cow_baby", g("cow/cow_temperate_baby.png"), W)])], 11, os.path.join(pdir, "3d_cow_baby.png"), "cow_temperate_baby")
    preview_3d([("adult", [("pig", g("pig/pig_temperate.png"), W)])], 9, os.path.join(pdir, "3d_pig.png"), "pig_temperate")
    preview_3d([("baby", [("pig_baby", g("pig/pig_temperate_baby.png"), W)])], 14, os.path.join(pdir, "3d_pig_baby.png"), "pig_temperate_baby")
    preview_3d([("adult", [("chicken", g("chicken/chicken_temperate.png"), W)])], 12, os.path.join(pdir, "3d_chicken.png"), "chicken_temperate")
    preview_3d([("baby", [("chicken_baby", g("chicken/chicken_temperate_baby.png"), W)])], 24, os.path.join(pdir, "3d_chicken_baby.png"), "chicken_temperate_baby")
    skin, wool, under = g("sheep/sheep.png"), g("sheep/sheep_wool.png"), g("sheep/sheep_wool_undercoat.png")
    preview_3d([
        ("white sheep", [("sheep", skin, W), ("sheep_fur", wool, DYE["white"])]),
        ("sheared white", [("sheep", skin, W)]),
        ("sheared pink (undercoat)", [("sheep", skin, W), ("sheep", under, DYE["pink"])]),
        ("light blue sheep", [("sheep", skin, W), ("sheep", under, DYE["light_blue"]), ("sheep_fur", wool, DYE["light_blue"])]),
    ], 8, os.path.join(pdir, "3d_sheep.png"), "sheep + sheep_wool + sheep_wool_undercoat")
    bskin, bwool = g("sheep/sheep_baby.png"), g("sheep/sheep_wool_baby.png")
    preview_3d([
        ("lamb", [("sheep_baby", bskin, W), ("sheep_baby", bwool, DYE["white"])]),
        ("lamb skin only", [("sheep_baby", bskin, W)]),
        ("yellow lamb", [("sheep_baby", bskin, W), ("sheep_baby", bwool, DYE["yellow"])]),
    ], 14, os.path.join(pdir, "3d_sheep_baby.png"), "sheep_baby + sheep_wool_baby")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("vanilla", help="vanilla textures/entity directory (masks only)")
    ap.add_argument("out", help="output textures/entity directory")
    ap.add_argument("--previews", help="also write preview sheets to this directory")
    a = ap.parse_args()
    res = generate(a.vanilla, a.out)
    if a.previews:
        previews(res, a.previews)
        print("previews ->", a.previews)


if __name__ == "__main__":
    main()
