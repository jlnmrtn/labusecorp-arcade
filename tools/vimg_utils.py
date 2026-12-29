#!/usr/bin/env python3
"""
Shared VIMG v1 codec, PNG/JPG -> VIMG baker, and themed 16x16 VGA tileset generator
used by tools/new_game.py and tools/game_studio.py.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageEnhance

RGBA = Tuple[int, int, int, int]


def save_vimg(img: Image.Image, out_path: Path) -> int:
    """Encode an RGBA Pillow image into VIMG v1 (RLE RGBA8888) matching src/vimg.cpp."""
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


def save_vimg_rgb24(img: Image.Image, out_path: Path) -> int:
    """Encode an opaque RGB Pillow image into VIMG flags=2 (compact 3-byte RGB24 for HD 720p backdrops)."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    raw = rgb.tobytes()

    out = bytearray()
    out.extend(b"VIMG")
    out.extend(struct.pack("<HHB", w, h, 2))
    out.extend(raw)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(out))
    return len(out)


def load_vimg(path: Path) -> Image.Image:
    """Decode a VIMG file (flags 0=RGBA32, 1=RLE RGBA, 2=RGB24) into a Pillow RGBA Image."""
    data = path.read_bytes()
    if len(data) < 9 or data[:4] != b"VIMG":
        raise ValueError(f"Invalid VIMG file: {path}")
    w, h, flags = struct.unpack_from("<HHB", data, 4)
    total_pixels = w * h

    if flags == 2:
        rgb_bytes = data[9 : 9 + total_pixels * 3]
        return Image.frombytes("RGB", (w, h), rgb_bytes).convert("RGBA")

    pixels = bytearray(total_pixels * 4)
    off = 9
    dst = 0
    if flags & 1:
        while off + 5 <= len(data) and dst < total_pixels:
            count = data[off]
            r, g, b, a = data[off + 1], data[off + 2], data[off + 3], data[off + 4]
            off += 5
            end = min(total_pixels, dst + count)
            for p in range(dst, end):
                base = p * 4
                pixels[base] = r
                pixels[base + 1] = g
                pixels[base + 2] = b
                pixels[base + 3] = a
            dst = end
    else:
        while off + 4 <= len(data) and dst < total_pixels:
            base = dst * 4
            pixels[base : base + 4] = data[off : off + 4]
            off += 4
            dst += 1

    return Image.frombytes("RGBA", (w, h), bytes(pixels))


def vimg_to_png_bytes(path: Path) -> bytes:
    """Decode a .vimg file and return PNG bytes for browser preview."""
    img = load_vimg(path)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    sw, sh = img.size
    target_aspect = target_w / target_h
    src_aspect = sw / sh
    if src_aspect > target_aspect:
        new_w = int(round(sh * target_aspect))
        left = (sw - new_w) // 2
        box = (left, 0, left + new_w, sh)
    else:
        new_h = int(round(sw / target_aspect))
        top = (sh - new_h) // 2
        box = (0, top, sw, top + new_h)
    return img.crop(box)


def bake_uploaded_image_to_vimg(raw_bytes: bytes, kind: str, out_path: Path) -> Tuple[int, int, int]:
    """
    Convert an uploaded PNG/JPG/WebP image into a crisp VIMG asset.
    kind:
      - 'background': cover-fit to 426x174, 256-color VGA dither
      - 'title':      cover-fit to 426x240, 256-color VGA dither
      - 'portrait':   cover-fit to 56x56, 256-color crisp
      - 'icon':       fit to 16x16 nearest-neighbor (preserves alpha)
      - 'tileset':    keep exact pixel size & alpha (nearest-neighbor crisp!)
      - 'sprite':     keep exact pixel size & alpha
    """
    with Image.open(io.BytesIO(raw_bytes)) as im:
        if kind == "background":
            rgb = cover_crop(im.convert("RGB"), 426, 174).resize((426, 174), Image.Resampling.LANCZOS)
            rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
            rgb = ImageEnhance.Color(rgb).enhance(1.08)
            baked = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).convert("RGBA")
        elif kind == "title":
            rgb = cover_crop(im.convert("RGB"), 426, 240).resize((426, 240), Image.Resampling.LANCZOS)
            rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
            baked = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).convert("RGBA")
        elif kind == "portrait":
            rgb = cover_crop(im.convert("RGB"), 56, 56).resize((56, 56), Image.Resampling.LANCZOS)
            baked = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
        elif kind == "icon":
            baked = im.convert("RGBA").resize((16, 16), Image.Resampling.NEAREST)
        else:
            # tileset or sprite: preserve exact pixel grid & transparency
            baked = im.convert("RGBA")

        sz = save_vimg(baked, out_path)
        return baked.width, baked.height, sz


# =============================================================================
# THEMED 16x16 VGA TILESET GENERATOR (8x2 = 16 TILES PER THEME)
# =============================================================================

THEMES: Dict[str, dict] = {
    "island_harbor": {
        "label": "Moonlit Island Harbor",
        "music_ext": "pier",
        "music_int": "tavern",
        "bg_color": [16, 20, 46],
        "sky_top": "#10142e",
        "sky_bot": "#18214a",
        "star": "#fff4cc",
        "water_base": "#142b52",
        "water_mid": "#234b7d",
        "water_hi": "#62a0d8",
        "wall_bg": "#272336",
        "wall_mid": "#4e4663",
        "wall_hi": "#72688a",
        "deck_bg": "#2d180e",
        "deck_mid": "#633d28",
        "deck_hi": "#825236",
        "floor_bg": "#2a2438",
        "floor_mid": "#473f5c",
        "floor_hi": "#655c80",
        "accent": "#f4c65c",
        "glow": "#ffdd78",
        "console_a": "#ee6088",
        "console_b": "#66f0de",
        "foliage_dark": "#1d4a3c",
        "foliage_mid": "#2d7556",
        "foliage_hi": "#4ea878",
    },
    "haunted_manor": {
        "label": "Haunted Gothic Manor",
        "music_ext": "voodoo",
        "music_int": "voodoo",
        "bg_color": [14, 10, 26],
        "sky_top": "#0e0a1a",
        "sky_bot": "#211438",
        "star": "#d4c8ff",
        "water_base": "#182430",
        "water_mid": "#2a444f",
        "water_hi": "#68b5a0",
        "wall_bg": "#1a1524",
        "wall_mid": "#39304a",
        "wall_hi": "#574a6e",
        "deck_bg": "#1e1218",
        "deck_mid": "#452936",
        "deck_hi": "#633b4d",
        "floor_bg": "#241224",
        "floor_mid": "#52213b",
        "floor_hi": "#783152",
        "accent": "#c698ff",
        "glow": "#80ffcf",
        "console_a": "#c698ff",
        "console_b": "#66f0de",
        "foliage_dark": "#1f2b2e",
        "foliage_mid": "#344d47",
        "foliage_hi": "#537a6b",
    },
    "neon_alley": {
        "label": "Cyberpunk Neon Alley",
        "music_ext": "overlook",
        "music_int": "tavern",
        "bg_color": [10, 12, 28],
        "sky_top": "#090b1c",
        "sky_bot": "#171438",
        "star": "#ff6ec7",
        "water_base": "#101830",
        "water_mid": "#1b335c",
        "water_hi": "#3ee8ff",
        "wall_bg": "#161a29",
        "wall_mid": "#2e3652",
        "wall_hi": "#4c5a82",
        "deck_bg": "#161822",
        "deck_mid": "#2f3447",
        "deck_hi": "#48506b",
        "floor_bg": "#181d2e",
        "floor_mid": "#2a3552",
        "floor_hi": "#3f527a",
        "accent": "#ff4da6",
        "glow": "#3ee8ff",
        "console_a": "#ff4da6",
        "console_b": "#3ee8ff",
        "foliage_dark": "#153d47",
        "foliage_mid": "#1f6a78",
        "foliage_hi": "#3ee8ff",
    },
    "forest_ruins": {
        "label": "Emerald Forest Ruins",
        "music_ext": "overlook",
        "music_int": "voodoo",
        "bg_color": [14, 26, 28],
        "sky_top": "#0e1d24",
        "sky_bot": "#1b383d",
        "star": "#ffeaa8",
        "water_base": "#133a42",
        "water_mid": "#21616b",
        "water_hi": "#6cd9cf",
        "wall_bg": "#232b24",
        "wall_mid": "#4c5c4a",
        "wall_hi": "#748a6f",
        "deck_bg": "#2c2116",
        "deck_mid": "#5c452d",
        "deck_hi": "#806140",
        "floor_bg": "#293326",
        "floor_mid": "#4b5e44",
        "floor_hi": "#6e8762",
        "accent": "#f4c65c",
        "glow": "#a8ff96",
        "console_a": "#f4c65c",
        "console_b": "#6cd9cf",
        "foliage_dark": "#183d29",
        "foliage_mid": "#2b6b42",
        "foliage_hi": "#53a664",
    },
}


def _hx(s: str, a: int = 255) -> RGBA:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def _fill(img: Image.Image, x0: int, y0: int, w: int, h: int, col: RGBA) -> None:
    px = img.load()
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if 0 <= x < img.width and 0 <= y < img.height:
                px[x, y] = col


def generate_themed_tileset(theme_id: str, out_path: Path) -> Tuple[Path, dict]:
    """
    Generate an 8x2 (128x32) 16x16 VGA tileset VIMG + matching tilesets.json metadata.
    Tiles (1-based GID):
      1: Sky / Backdrop (solid)
      2: Animated Water A (solid, water, anim [2,3])
      3: Animated Water B (solid, water, anim [3,2])
      4: Brick/Stone Wall (solid)
      5: Wooden/Path Deck Floor (walkable)
      6: Interior Stone/Carpet Floor (walkable)
      7: Arched Doorway (solid)
      8: Supply Crate / Chest (solid, transparent bg)
      9: Glowing Lantern / Lamp Post (decor, transparent bg)
     10: Interactive Console / Pedestal (solid, transparent bg)
     11: Overhead Beam / Canopy (foreground, transparent bg)
     12: Parapet / Railing (solid, transparent bg)
     13: Grass / Moss Patch (walkable)
     14: Bush / Foliage (solid, transparent bg)
     15: Glowing Window (solid)
     16: Decorative Rug / Tile (walkable)
    """
    t = THEMES.get(theme_id, THEMES["island_harbor"])
    tw, th = 16, 16
    cols, rows = 8, 2
    img = Image.new("RGBA", (cols * tw, rows * th), (0, 0, 0, 0))
    px = img.load()
    outline = _hx("#140a1e")

    def orig(gid: int) -> Tuple[int, int]:
        z = gid - 1
        return (z % cols) * tw, (z // cols) * th

    # 1: Starry sky
    ox, oy = orig(1)
    for y in range(16):
        _fill(img, ox, oy + y, 16, 1, _hx(t["sky_top"] if y < 8 else t["sky_bot"]))
    px[ox + 3, oy + 3] = _hx(t["star"])
    px[ox + 12, oy + 6] = _hx(t["glow"])
    px[ox + 7, oy + 11] = _hx(t["star"])

    # 2 & 3: Animated water
    for gid, shift in ((2, 0), (3, 4)):
        ox, oy = orig(gid)
        _fill(img, ox, oy, 16, 16, _hx(t["water_base"]))
        for y in (2, 7, 12):
            for x in range(16):
                if ((x + shift + y) % 8) < 4:
                    px[ox + x, oy + y] = _hx(t["water_mid"])
                if ((x + shift + y * 2) % 11) < 2:
                    px[ox + x, oy + y + 1] = _hx(t["water_hi"])

    # 4: Wall bricks
    ox, oy = orig(4)
    _fill(img, ox, oy, 16, 16, _hx(t["wall_bg"]))
    for r in range(4):
        by = oy + r * 4
        off = 0 if r % 2 == 0 else 4
        for bx in range(-4, 16, 8):
            x0 = max(ox, ox + bx + off + 1)
            x1 = min(ox + 16, ox + bx + off + 7)
            if x1 > x0:
                _fill(img, x0, by + 1, x1 - x0, 3, _hx(t["wall_mid"]))
                _fill(img, x0, by + 1, x1 - x0, 1, _hx(t["wall_hi"]))

    # 5: Deck / exterior floor
    ox, oy = orig(5)
    _fill(img, ox, oy, 16, 16, _hx(t["deck_mid"]))
    for y in range(0, 16, 4):
        _fill(img, ox, oy + y, 16, 1, _hx(t["deck_bg"]))
        _fill(img, ox, oy + y + 1, 16, 1, _hx(t["deck_hi"]))
    for x in (4, 12):
        for y in (2, 6, 10, 14):
            px[ox + x, oy + y] = _hx(t["deck_bg"])

    # 6: Interior stone floor
    ox, oy = orig(6)
    _fill(img, ox, oy, 16, 16, _hx(t["floor_bg"]))
    for sx, sy, sw, sh in [(1, 1, 6, 6), (8, 1, 7, 6), (1, 8, 9, 7), (11, 8, 4, 7)]:
        _fill(img, ox + sx, oy + sy, sw, sh, _hx(t["floor_mid"]))
        _fill(img, ox + sx, oy + sy, sw, 1, _hx(t["floor_hi"]))

    # 7: Doorway
    ox, oy = orig(7)
    _fill(img, ox, oy, 16, 16, _hx(t["wall_bg"]))
    _fill(img, ox + 2, oy + 2, 12, 14, outline)
    _fill(img, ox + 3, oy + 3, 10, 13, _hx(t["deck_mid"]))
    for x in (6, 9):
        _fill(img, ox + x, oy + 3, 1, 13, _hx(t["deck_bg"]))
    _fill(img, ox + 10, oy + 9, 2, 2, _hx(t["accent"]))

    # 8: Wooden crate / chest
    ox, oy = orig(8)
    _fill(img, ox + 1, oy + 2, 14, 13, outline)
    _fill(img, ox + 2, oy + 3, 12, 11, _hx(t["deck_mid"]))
    _fill(img, ox + 3, oy + 4, 10, 9, _hx(t["deck_hi"]))
    _fill(img, ox + 2, oy + 12, 12, 2, _hx(t["deck_bg"]))
    for d in range(8):
        px[ox + 4 + d, oy + 5 + d] = _hx(t["deck_bg"])

    # 9: Lantern post
    ox, oy = orig(9)
    _fill(img, ox + 7, oy + 5, 2, 11, _hx(t["wall_bg"]))
    _fill(img, ox + 5, oy + 1, 6, 6, outline)
    _fill(img, ox + 6, oy + 2, 4, 4, _hx(t["glow"]))
    _fill(img, ox + 7, oy + 3, 2, 2, _hx("#fffaf0"))

    # 10: Interactive console / pedestal
    ox, oy = orig(10)
    _fill(img, ox + 2, oy + 2, 12, 13, outline)
    _fill(img, ox + 3, oy + 3, 10, 11, _hx(t["wall_mid"]))
    _fill(img, ox + 4, oy + 4, 8, 4, _hx(t["wall_bg"]))
    _fill(img, ox + 5, oy + 5, 2, 2, _hx(t["console_a"]))
    _fill(img, ox + 9, oy + 5, 2, 2, _hx(t["console_b"]))
    _fill(img, ox + 6, oy + 10, 4, 2, _hx(t["accent"]))

    # 11: Overhead beam (foreground)
    ox, oy = orig(11)
    _fill(img, ox, oy, 16, 7, _hx(t["deck_bg"]))
    _fill(img, ox, oy + 1, 16, 4, _hx(t["deck_mid"]))
    _fill(img, ox, oy + 6, 16, 2, _hx("#140a1e", 180))

    # 12: Railing / parapet
    ox, oy = orig(12)
    _fill(img, ox, oy + 6, 16, 10, outline)
    _fill(img, ox, oy + 7, 16, 3, _hx(t["wall_hi"]))
    _fill(img, ox, oy + 10, 16, 5, _hx(t["wall_mid"]))
    _fill(img, ox + 7, oy + 10, 2, 5, _hx(t["wall_bg"]))

    # 13: Grass / moss walkable floor
    ox, oy = orig(13)
    _fill(img, ox, oy, 16, 16, _hx(t["foliage_dark"]))
    for gx, gy in [(2, 3), (7, 2), (12, 5), (4, 10), (10, 12), (1, 14), (13, 13)]:
        _fill(img, ox + gx, oy + gy, 2, 2, _hx(t["foliage_mid"]))
        px[ox + gx, oy + gy] = _hx(t["foliage_hi"])

    # 14: Bush / potted foliage (decor/solid)
    ox, oy = orig(14)
    _fill(img, ox + 2, oy + 4, 12, 10, outline)
    _fill(img, ox + 3, oy + 5, 10, 8, _hx(t["foliage_dark"]))
    _fill(img, ox + 4, oy + 4, 8, 7, _hx(t["foliage_mid"]))
    _fill(img, ox + 5, oy + 5, 5, 3, _hx(t["foliage_hi"]))

    # 15: Glowing window
    ox, oy = orig(15)
    _fill(img, ox, oy, 16, 16, _hx(t["wall_bg"]))
    _fill(img, ox + 2, oy + 2, 12, 12, outline)
    _fill(img, ox + 3, oy + 3, 10, 10, _hx(t["glow"]))
    _fill(img, ox + 7, oy + 3, 2, 10, outline)
    _fill(img, ox + 3, oy + 7, 10, 2, outline)

    # 16: Accent rug / floor inlay
    ox, oy = orig(16)
    _fill(img, ox, oy, 16, 16, _hx(t["floor_bg"]))
    _fill(img, ox + 1, oy + 1, 14, 14, _hx(t["accent"]))
    _fill(img, ox + 3, oy + 3, 10, 10, _hx(t["console_a"]))
    _fill(img, ox + 6, oy + 6, 4, 4, _hx(t["glow"]))

    save_vimg(img, out_path)

    tileset_meta = {
        "id": "main_tiles",
        "image": out_path.name,
        "tileW": 16,
        "tileH": 16,
        "columns": 8,
        "tiles": {
            "1":  {"solid": True},
            "2":  {"solid": True, "water": True, "animated": {"frames": [2, 3], "fps": 2.2}},
            "3":  {"solid": True, "water": True, "animated": {"frames": [3, 2], "fps": 2.2}},
            "4":  {"solid": True},
            "5":  {"solid": False},
            "6":  {"solid": False},
            "7":  {"solid": True},
            "8":  {"solid": True},
            "9":  {"solid": False},
            "10": {"solid": True},
            "11": {"solid": False},
            "12": {"solid": True},
            "13": {"solid": False},
            "14": {"solid": True},
            "15": {"solid": True},
            "16": {"solid": False},
        },
    }
    return out_path, tileset_meta
