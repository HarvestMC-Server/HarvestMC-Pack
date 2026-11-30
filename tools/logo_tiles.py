#!/usr/bin/env python3
"""
Cut the server-IP logo into font tiles that every client version can draw.

A bitmap font glyph can be at most 256 px wide or tall (MC-277677); a bigger one is drawn as a missing-glyph box on
older clients (1.21.x through ViaBackwards). The logo is 1022x267, so it is scaled to 240 px tall and cut into four
240x240 tiles in one sheet. The boss bar shows them side by side with a -1 space between each, which cancels the 1 px
gap Minecraft puts after every bitmap glyph, so the tiles meet without a seam.

The tiles are square, so at every size a tile is exactly `height` GUI pixels wide (no rounding seams). The last pixel
column of each tile gets an invisible alpha-1 dot, because Minecraft trims empty right-hand columns when it measures
a glyph's advance and a trimmed tile would pull the next one left.

Writes resourcepack/assets/harvestmc/textures/font/logo.png and resourcepack/assets/harvestmc/font/logo.json, and
prints the glyph string for each size (config.yml hud.logo.glyph).

    python -I -B logo_tiles.py tools/logo_source.png resourcepack
"""
import json
import os
import sys

from PIL import Image

TILE = 240
TILES = 4
SPACER = 0xE1FF
# (glyph height in GUI px, ascent) for each size; tiles of size i are FIRST + 4*i .. FIRST + 4*i + 3.
SIZES = [(36, 7), (48, 9), (60, 9), (64, 9), (80, 9), (96, 9)]
FIRST = 0xE110


def sheet(source):
    # The whole image is scaled (not cropped to its pixels) so the logo keeps the same place against the ascent.
    logo = Image.open(source).convert("RGBA")
    width, height = TILE * TILES, TILE
    fit = min(width / logo.width, height / logo.height)
    size = (max(1, round(logo.width * fit)), max(1, round(logo.height * fit)))
    logo = logo.resize(size, Image.LANCZOS)
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    out.alpha_composite(logo, ((width - size[0]) // 2, (height - size[1]) // 2))
    px = out.load()
    for t in range(TILES):
        x = t * TILE + TILE - 1
        r, g, b, a = px[x, 0]
        if a == 0:
            px[x, 0] = (0, 0, 0, 1)
    return out


def font():
    providers = []
    glyphs = {}
    for i, (height, ascent) in enumerate(SIZES):
        chars = "".join(chr(FIRST + 4 * i + t) for t in range(TILES))
        providers.append({"type": "bitmap", "file": "harvestmc:font/logo.png", "height": height, "ascent": ascent,
                          "chars": [chars]})
        glyphs[height] = chr(SPACER).join(chars)
    providers.append({"type": "space", "advances": {chr(SPACER): -1}})
    return {"providers": providers}, glyphs


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    source, pack = sys.argv[1], sys.argv[2]
    tex = os.path.join(pack, "assets/harvestmc/textures/font/logo.png")
    js = os.path.join(pack, "assets/harvestmc/font/logo.json")
    sheet(source).save(tex, optimize=True)
    data, glyphs = font()
    with open(js, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    for height, text in glyphs.items():
        print(f"{height:3d} px: \"" + "".join(f"\\u{ord(c):04X}" for c in text) + "\"")


if __name__ == "__main__":
    main()
