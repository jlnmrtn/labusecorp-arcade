#!/usr/bin/env python3
"""
Generate a crisp 16x16 VGA pixel-art tileset (tiles_island.vimg) and custom
starter-pack icons for games/starter_template/assets/.
Uses the exact VIMG v1 RLE RGBA8888 format expected by src/vimg.cpp.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Tuple

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "games" / "starter_template" / "assets"

RGBA = Tuple[int, int, int, int]


def save_vimg(img: Image.Image, out_path: Path) -> int:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    raw = rgba.tobytes()

    out = bytearray()
    out.extend(b"VIMG")
    out.extend(struct.pack("<HHB", w, h, 1))

    total_bytes = len(raw)
    i = 0
    while i < total_bytes:
        r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
        run = 1
        j = i + 4
        while j < total_bytes and run < 255:
            if raw[j] == r and raw[j + 1] == g and raw[j + 2] == b and raw[j + 3] == a:
                run += 1
                j += 4
            else:
                break
        out.extend((run, r, g, b, a))
        i = j

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(out))
    return len(out)


def hx(s: str, a: int = 255) -> RGBA:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def fill(img: Image.Image, x0: int, y0: int, w: int, h: int, col: RGBA) -> None:
    px = img.load()
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if 0 <= x < img.width and 0 <= y < img.height:
                px[x, y] = col


def bake_tileset() -> Path:
    """
    8x2 grid of 16x16 tiles (128x32):
      1: Night sky (stars)
      2: Deep sea water frame A (animated, water, solid)
      3: Deep sea water frame B (animated, water, solid)
      4: Stone lighthouse wall (solid)
      5: Wooden dock planks (walkable)
      6: Cobblestone interior floor (walkable)
      7: Lighthouse archway door
      8: Wooden crate (solid/prop)
      9: Glowing lantern post (decor)
     10: Beacon console (unlit)
     11: Overhead timber beam (foreground)
     12: Stone parapet railing (solid)
    """
    tw, th = 16, 16
    cols, rows = 8, 2
    img = Image.new("RGBA", (cols * tw, rows * th), (0, 0, 0, 0))
    px = img.load()

    def tile_origin(gid: int) -> Tuple[int, int]:
        z = gid - 1
        return (z % cols) * tw, (z // cols) * th

    # 1: Starry night sky
    ox, oy = tile_origin(1)
    for y in range(16):
        c = hx("#10142e") if y < 8 else hx("#171d42")
        fill(img, ox, oy + y, 16, 1, c)
    px[ox + 3, oy + 3] = hx("#fff4cc")
    px[ox + 12, oy + 6] = hx("#b8d4ff")
    px[ox + 7, oy + 11] = hx("#ffe2a8")

    # 2 & 3: Animated ocean water frames
    for gid, shift in ((2, 0), (3, 4)):
        ox, oy = tile_origin(gid)
        fill(img, ox, oy, 16, 16, hx("#142b52"))
        for y in (2, 7, 12):
            for x in range(16):
                if ((x + shift + y) % 8) < 4:
                    px[ox + x, oy + y] = hx("#234b7d")
                if ((x + shift + y * 2) % 11) < 2:
                    px[ox + x, oy + y + 1] = hx("#5a93c7")

    # 4: Stone wall bricks
    ox, oy = tile_origin(4)
    fill(img, ox, oy, 16, 16, hx("#272336"))
    for row in range(4):
        by = oy + row * 4
        offset = 0 if row % 2 == 0 else 4
        for bx in range(-4, 16, 8):
            x0 = max(ox, ox + bx + offset + 1)
            x1 = min(ox + 16, ox + bx + offset + 7)
            if x1 > x0:
                fill(img, x0, by + 1, x1 - x0, 3, hx("#4e4663"))
                fill(img, x0, by + 1, x1 - x0, 1, hx("#6e6587"))

    # 5: Wooden dock planks
    ox, oy = tile_origin(5)
    fill(img, ox, oy, 16, 16, hx("#543321"))
    for y in range(0, 16, 4):
        fill(img, ox, oy + y, 16, 1, hx("#2d180e"))
        fill(img, ox, oy + y + 1, 16, 1, hx("#784c32"))
        fill(img, ox, oy + y + 2, 16, 2, hx("#633d28"))
    for x in (4, 12):
        for y in (2, 6, 10, 14):
            px[ox + x, oy + y] = hx("#24120a")

    # 6: Cobblestone interior floor
    ox, oy = tile_origin(6)
    fill(img, ox, oy, 16, 16, hx("#2a2438"))
    stones = [(1, 1, 6, 6), (8, 1, 7, 6), (1, 8, 9, 7), (11, 8, 4, 7)]
    for sx, sy, sw, sh in stones:
        fill(img, ox + sx, oy + sy, sw, sh, hx("#473f5c"))
        fill(img, ox + sx, oy + sy, sw, 1, hx("#60577a"))

    # 7: Arched wooden door
    ox, oy = tile_origin(7)
    fill(img, ox, oy, 16, 16, hx("#272336"))
    fill(img, ox + 2, oy + 2, 12, 14, hx("#140a1e"))
    fill(img, ox + 3, oy + 3, 10, 13, hx("#6b3c22"))
    for x in (6, 9):
        fill(img, ox + x, oy + 3, 1, 13, hx("#452312"))
    fill(img, ox + 10, oy + 9, 2, 2, hx("#f4c65c"))

    # 8: Wooden crate (transparent edges)
    ox, oy = tile_origin(8)
    fill(img, ox + 1, oy + 2, 14, 13, hx("#140a1e"))
    fill(img, ox + 2, oy + 3, 12, 11, hx("#8c5630"))
    fill(img, ox + 3, oy + 4, 10, 9, hx("#a86c3e"))
    fill(img, ox + 2, oy + 3, 12, 2, hx("#bf824e"))
    fill(img, ox + 2, oy + 12, 12, 2, hx("#633a1e"))
    for d in range(8):
        px[ox + 4 + d, oy + 5 + d] = hx("#633a1e")

    # 9: Glowing lantern post (transparent bg)
    ox, oy = tile_origin(9)
    fill(img, ox + 7, oy + 5, 2, 11, hx("#2c2a3a"))
    fill(img, ox + 5, oy + 1, 6, 6, hx("#140a1e"))
    fill(img, ox + 6, oy + 2, 4, 4, hx("#ffdd78"))
    fill(img, ox + 7, oy + 3, 2, 2, hx("#fff9db"))

    # 10: Beacon control console
    ox, oy = tile_origin(10)
    fill(img, ox + 2, oy + 2, 12, 13, hx("#140a1e"))
    fill(img, ox + 3, oy + 3, 10, 11, hx("#4e566e"))
    fill(img, ox + 4, oy + 4, 8, 4, hx("#1f2638"))
    fill(img, ox + 5, oy + 5, 2, 2, hx("#ee6088"))
    fill(img, ox + 9, oy + 5, 2, 2, hx("#66f0de"))
    fill(img, ox + 6, oy + 10, 4, 2, hx("#f4c65c"))

    # 11: Overhead timber beam (foreground layer)
    ox, oy = tile_origin(11)
    fill(img, ox, oy, 16, 7, hx("#361f14"))
    fill(img, ox, oy + 1, 16, 4, hx("#543220"))
    fill(img, ox, oy + 6, 16, 2, hx("#140a1e", 180))

    # 12: Stone parapet railing
    ox, oy = tile_origin(12)
    fill(img, ox, oy + 6, 16, 10, hx("#140a1e"))
    fill(img, ox, oy + 7, 16, 3, hx("#7c7496"))
    fill(img, ox, oy + 10, 16, 5, hx("#4e4663"))
    fill(img, ox + 7, oy + 10, 2, 5, hx("#272336"))

    out_path = OUT_DIR / "tiles_island.vimg"
    sz = save_vimg(img, out_path)
    print(f"Baked {out_path} ({img.width}x{img.height}, {sz} bytes)")
    return out_path


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bake_tileset()


if __name__ == "__main__":
    main()
