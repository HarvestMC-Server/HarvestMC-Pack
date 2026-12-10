"""The rarity glow round a pet out in the world: no particles, just a soft outline in its rarity's colour round the
whole animal, built into the models of its rig pieces (pet_<animal>_<rarity>_<part>, minime/world/<part>).

Like the creator companions' glow (companions.add_glow): every big box gets nested see-through shells. Each shell is
an "inverted hull", six planes round the box that each show only their inward face, so from any side you see the
planes behind the box and never the ones in front; past the box's edge they make a ring. LAYERS fade it out a little
at a time. The shells of one layer are merged across the whole animal (outline()): a plane inside another box's shell
(of any piece, as the pet stands) is cut away there, so the glow runs round the animal's outline as one, with no ring
where a leg meets the body or the head meets the neck. Each piece keeps the planes of its own boxes, so the outline
moves with the legs and head. Only the main shapes glow: in each piece the boxes at least MAIN of its biggest (the
body, the head, the legs), not the ears, horns, snout, beak or comb, and the caller leaves out tails and wings; their
rings would sit in front of the face or body and tint it. Boxes smaller than MIN_SIDE, or lying inside a bigger box,
get none either. The planes are lit as if in daylight (light_emission), so the glow shows at night too. Common pets
have no glow.

The glow's colours live in their own little texture (pet_glow_<rarity>): one column per layer, top row = top of the
glow; a single colour, or a gradient from the bottom of the pet to the top (the Mini Me's rainbow).
"""
import os

from PIL import Image

NS = "harvestmc"
# margin (model pixels, times k), alpha, toward white. About 87% strong right at the edge (all layers stacked), fading
# to nothing 1.6 px out, in strong colours so the rarity reads at a glance (pack v97). v95 was nearly solid and
# whitish at the edge (too strong); v96 was 60% and 1.2 px (too faint to tell the rarity).
LAYERS = ((0.12, 135, 0.08), (0.4, 105, 0.0), (0.7, 76, 0.0), (1.0, 50, 0.0), (1.3, 30, 0.0), (1.6, 15, 0.0))
GLOW = {"uncommon": ["#4DF25A"], "rare": ["#33A6FF"], "epic": ["#B866FF"], "legendary": ["#FFB81C"],
        "mythic": ["#ff5f6d", "#ffa64d", "#fff06a", "#6bff8f", "#57d4ff", "#9b7dff", "#ff5fd2"]}
MIN_SIDE = 0.8
MAIN = 0.3                   # share of the piece's biggest box (by volume) a box needs to glow
SNAP = 0.6                   # a side sticking out less than this past a bigger box it touches glows from that box's side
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
    """The boxes that get a glow: (lo, hi, rotation), biggest first."""
    cand = []
    for e in els:
        lo = [min(e["from"][i], e["to"][i]) for i in range(3)]
        hi = [max(e["from"][i], e["to"][i]) for i in range(3)]
        sides = [hi[i] - lo[i] for i in range(3)]
        if min(sides) < MIN_SIDE:
            continue
        cand.append((lo, hi, e.get("rotation"), sides))
    cand.sort(key=lambda b: -(b[3][0] * b[3][1] * b[3][2]))
    if cand:
        big = cand[0][3][0] * cand[0][3][1] * cand[0][3][2]
        cand = [b for b in cand if b[3][0] * b[3][1] * b[3][2] >= MAIN * big]
    out = []
    for lo, hi, rot, sides in cand:
        inside = any(_rot_key({"rotation": rot}) == _rot_key({"rotation": r2})
                     and all(lo2[i] - 0.35 <= lo[i] and hi[i] <= hi2[i] + 0.35 for i in range(3))
                     for lo2, hi2, r2 in out)
        if not inside:
            out.append((lo, hi, rot))
    return out


def _snap(owned):
    """A head a hair wider than the body would hang its ring over the body's side: where a box sticks out past a
    bigger box of another piece (that it touches) by less than SNAP, its glow starts from the bigger box's side."""
    vol = [(hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2]) for _, lo, hi, _ in owned]
    out = []
    for i, (name, lo, hi, rot) in enumerate(owned):
        lo, hi = list(lo), list(hi)
        for j, (oname, olo, ohi, orot) in enumerate(owned):
            if oname == name or vol[j] <= vol[i] or _rot_key({"rotation": rot}) != _rot_key({"rotation": orot}):
                continue
            for a in range(3):
                rest = [b for b in range(3) if b != a]
                if not all(lo[b] <= ohi[b] + 1e-4 and olo[b] <= hi[b] + 1e-4 for b in rest):
                    continue
                if 0 < olo[a] - lo[a] <= SNAP and hi[a] > olo[a]:
                    lo[a] = olo[a]
                if 0 < hi[a] - ohi[a] <= SNAP and lo[a] < ohi[a]:
                    hi[a] = ohi[a]
        out.append((name, lo, hi, rot))
    return out


def outline(parts, rarity, y_range, scale=1.0):
    """The glow round a whole animal: parts is {piece: its elements} as the pet stands; returns {piece: glow elements
    (texture #g)}. y_range: (bottom, top) of the animal in model pixels, for the height gradient. scale: how far out
    the glow reaches (1 = LAYERS as they are)."""
    owned = []                                         # (piece, lo, hi, rotation), every piece's glowing boxes
    solid = []
    for name, els in parts.items():
        owned += [(name, lo, hi, rot) for lo, hi, rot in boxes(els)]
        solid += [([min(e["from"][i], e["to"][i]) for i in range(3)], [max(e["from"][i], e["to"][i]) for i in range(3)],
                   _rot_key(e)) for e in els]
    owned = _snap(owned)
    ylo, yhi = y_range
    out_m = LAYERS[-1][0] * scale
    ylo -= out_m
    yhi += out_m
    W = SIZE

    def v_at(y):
        t = (yhi - y) / (yhi - ylo)
        return (2 + min(max(t, 0.0), 1.0) * (ROWS - 1) + 0.5) / W * 16

    out = {name: [] for name in parts}
    for li, (margin, _, _) in enumerate(LAYERS):
        u0, u1 = round((li * COL + 1) / W * 16, 5), round((li * COL + COL - 1) / W * 16, 5)
        d = margin * scale
        grown = [(name, [lo[i] - d for i in range(3)], [hi[i] + d for i in range(3)], _rot_key({"rotation": rot}), rot)
                 for name, lo, hi, rot in owned]
        for i, (name, glo, ghi, key, rot) in enumerate(grown):
            box = [(glo[a], ghi[a]) for a in range(3)]
            for face, (axis, end, (pa, pb)) in FACES.items():
                c = box[axis][end]
                rects = [(box[pa][0], box[pa][1], box[pb][0], box[pb][1])]
                for j, (_, olo, ohi, okey, _) in enumerate(grown):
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
                    out[name].append(el)
    return out
