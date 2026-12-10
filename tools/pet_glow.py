"""The rarity glow round a pet out in the world: no particles, just a soft halo in its rarity's colour, built into the
models of its rig pieces (pet_<animal>_<rarity>_<part>, minime/<part>_glow).

Like the creator companions' glow (companions.add_glow): every big box of a piece gets nested see-through shells.
Each shell is an "inverted hull", six planes round the box that each show only their inward face, so from any side
you see the planes behind the box and never the ones in front; past the box's edge they make a ring. LAYERS fade it
out a little at a time: strong and whitish close in, faint at the edge. The shells of one layer are merged: a plane
inside another box's shell is cut away there, so a leg and its hoof get one clean ring. Boxes smaller than MIN_SIDE,
or lying inside a bigger box (a collar), get none; small boxes get a thinner glow (k). The planes are lit as if in
daylight (light_emission), so the glow shows at night too. Common pets have no glow.

The glow's colours live in their own little texture (pet_glow_<rarity>): one column per layer, top row = top of the
glow; a single colour, or a gradient from the bottom of the pet to the top (the Mini Me's rainbow).
"""
import os

from PIL import Image

NS = "harvestmc"
# margin (model pixels, times k), alpha, toward white
LAYERS = ((0.12, 205, 0.5), (0.3, 165, 0.25), (0.52, 128, 0.08), (0.78, 96, 0.0), (1.06, 68, 0.0), (1.36, 44, 0.0),
          (1.7, 24, 0.0))
GLOW = {"uncommon": ["#6EE36E"], "rare": ["#4FB2FF"], "epic": ["#C77DFF"], "legendary": ["#FFC233"],
        "mythic": ["#ff5f6d", "#ffa64d", "#fff06a", "#6bff8f", "#57d4ff", "#9b7dff", "#ff5fd2"]}
MIN_SIDE = 0.8
COL = 4                      # texture pixels per layer column
SIZE = 32                    # texture size (square)
ROWS = SIZE - 4              # rows of the height gradient (two spare rows top and bottom)
FACES = {"north": (2, 1, (0, 1)), "south": (2, 0, (0, 1)), "east": (0, 0, (1, 2)), "west": (0, 1, (1, 2)),
         "up": (1, 0, (0, 2)), "down": (1, 1, (0, 2))}


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _ramp(stops, t):
    if len(stops) == 1:
        return _rgb(stops[0])
    x = t * (len(stops) - 1)
    i = min(int(x), len(stops) - 2)
    f = x - i
    a, b = _rgb(stops[i]), _rgb(stops[i + 1])
    return tuple(round(a[j] + (b[j] - a[j]) * f) for j in range(3))


def texture(rarity):
    stops = GLOW[rarity]
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = im.load()
    for i, (_, alpha, white) in enumerate(LAYERS):
        for r in range(SIZE):
            t = 1.0 - min(max(r - 2, 0), ROWS - 1) / (ROWS - 1)          # 1 at the top row, 0 at the bottom
            c = _ramp(stops, t)
            c = tuple(round(v + (255 - v) * white) for v in c)
            for x in range(i * COL, (i + 1) * COL):
                px[x, r] = c + (alpha,)
    return im


def write_textures(assets):
    d = os.path.join(assets, "textures/item")
    os.makedirs(d, exist_ok=True)
    for r in GLOW:
        texture(r).save(os.path.join(d, f"pet_glow_{r}.png"))


def tex_ref(rarity):
    return f"{NS}:item/pet_glow_{rarity}"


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
    lo, hi = max(a0, c0), min(a1, c1)
    if d0 > b0:
        out.append((lo, hi, b0, d0))
    if d1 < b1:
        out.append((lo, hi, d1, b1))
    return [q for q in out if q[1] - q[0] > 1e-4 and q[3] - q[2] > 1e-4]


def _rot_key(e):
    r = e.get("rotation")
    return None if not r else (r["axis"], round(r["angle"], 4), tuple(round(v, 4) for v in r["origin"]))


def boxes(els):
    """The boxes that get a glow: (lo, hi, rotation, k), biggest first."""
    cand = []
    for e in els:
        lo = [min(e["from"][i], e["to"][i]) for i in range(3)]
        hi = [max(e["from"][i], e["to"][i]) for i in range(3)]
        sides = [hi[i] - lo[i] for i in range(3)]
        if min(sides) < MIN_SIDE:
            continue
        cand.append((lo, hi, e.get("rotation"), sides))
    cand.sort(key=lambda b: -(b[3][0] * b[3][1] * b[3][2]))
    out = []
    for lo, hi, rot, sides in cand:
        inside = any(_rot_key({"rotation": rot}) == _rot_key({"rotation": r2})
                     and all(lo2[i] - 0.35 <= lo[i] and hi[i] <= hi2[i] + 0.35 for i in range(3))
                     for lo2, hi2, r2, _ in out)
        if inside:
            continue
        k = max(0.45, min(1.0, min(sides) / 2.6))
        out.append((lo, hi, rot, k))
    return out


def shells(els, rarity, y_range, scale=1.0):
    """Glow elements (texture #g) round the big boxes of els. y_range: (bottom, top) of the whole pet in model pixels,
    for the height gradient. scale: how big the glow is (1 = LAYERS as they are)."""
    bx = boxes(els)
    solid = [([min(e["from"][i], e["to"][i]) for i in range(3)], [max(e["from"][i], e["to"][i]) for i in range(3)],
              _rot_key(e)) for e in els]
    ylo, yhi = y_range
    out_m = LAYERS[-1][0] * scale
    ylo -= out_m
    yhi += out_m
    W = SIZE

    def v_at(y):
        t = (yhi - y) / (yhi - ylo)
        return (2 + min(max(t, 0.0), 1.0) * (ROWS - 1) + 0.5) / W * 16

    out = []
    for li, (margin, _, _) in enumerate(LAYERS):
        u0, u1 = round((li * COL + 1) / W * 16, 5), round((li * COL + COL - 1) / W * 16, 5)
        grown = []
        for lo, hi, rot, k in bx:
            d = margin * k * scale
            grown.append(([lo[i] - d for i in range(3)], [hi[i] + d for i in range(3)], _rot_key({"rotation": rot}), rot))
        for i, (glo, ghi, key, rot) in enumerate(grown):
            box = [(glo[a], ghi[a]) for a in range(3)]
            for face, (axis, end, (pa, pb)) in FACES.items():
                c = box[axis][end]
                rects = [(box[pa][0], box[pa][1], box[pb][0], box[pb][1])]
                for j, (olo, ohi, okey, _) in enumerate(grown):
                    if j == i or okey != key:
                        continue
                    other = [(olo[a], ohi[a]) for a in range(3)]
                    lo_, hi_ = other[axis]
                    if lo_ + 1e-4 < c < hi_ - 1e-4 or (j < i and abs(c - other[axis][end]) < 1e-4):
                        cut = (other[pa][0], other[pa][1], other[pb][0], other[pb][1])
                        rects = [piece for r in rects for piece in _sub_rect(r, cut)]
                for r in rects:
                    f, t = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
                    f[axis] = t[axis] = c
                    f[pa], t[pa], f[pb], t[pb] = r[0], r[1], r[2], r[3]
                    hidden = any(skey == key and all(slo[a] + 0.01 < min(f[a], t[a]) and max(f[a], t[a]) < shi[a] - 0.01
                                                     for a in range(3)) for slo, shi, skey in solid)
                    if hidden:
                        continue
                    if face in ("up", "down"):
                        uv = [u0, round(v_at(c) - 0.5 / W * 16, 5), u1, round(v_at(c) + 0.5 / W * 16, 5)]
                    else:
                        uv = [u0, round(v_at(t[1]), 5), u1, round(v_at(f[1]), 5)]
                    el = {"name": "glow", "from": [round(v, 4) for v in f], "to": [round(v, 4) for v in t], "shade": False,
                          "light_emission": 15, "faces": {face: {"uv": uv, "texture": "#g"}}}
                    if rot:
                        el["rotation"] = rot
                    for v in el["from"] + el["to"]:
                        assert -16 <= v <= 32, ("glow out of bounds", v)
                    out.append(el)
    return out
