#!/usr/bin/env python3
"""
Bake all Velvet Cove assets into Switch/Desktop romfs/*.vimg and root icon.jpg.

- Syncs raw source artwork from the artifact brain directory into art_raw/ so the
  repository is completely self-contained.
- Converts backgrounds and portraits into crisp 256-color 1990s LucasArts VGA .vimg
  textures (RLE-compressed RGBA8888 matching src/vimg.cpp).
- Converts switch_icon_*.jpg into baseline (non-progressive) 256x256 RGB icon.jpg.
- Generates hand-crafted, cleanly outlined (#140a1e) VGA pixel-art sprite sheets
  and 16x16 inventory icons.
"""

from __future__ import annotations

import glob
import math
import os
import shutil
import struct
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
ART_RAW_DIR = ROOT / "art_raw"
ROMFS_DIR = ROOT / "romfs"
BRAIN_SRC_DIR = (
    Path(os.environ["VELVET_ART_SRC_DIR"])
    if os.environ.get("VELVET_ART_SRC_DIR")
    else ART_RAW_DIR
)

RGBA = Tuple[int, int, int, int]
OUTLINE: RGBA = (20, 10, 30, 255)  # #140a1e
TRANSPARENT: RGBA = (0, 0, 0, 0)


# =============================================================================
# VIMG ENCODER / DECODER VERIFIER (EXACT MATCH TO src/vimg.cpp)
# =============================================================================

def save_vimg(img: Image.Image, out_path: Path) -> int:
    """Encode an RGBA Pillow image into VIMG v1 (RLE RGBA8888) format."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    raw = rgba.tobytes()  # row-major R,G,B,A

    out = bytearray()
    out.extend(b"VIMG")
    out.extend(struct.pack("<HHB", w, h, 1))  # flags = 1 (RLE)

    total_bytes = len(raw)
    i = 0
    while i < total_bytes:
        r = raw[i]
        g = raw[i + 1]
        b = raw[i + 2]
        a = raw[i + 3]
        run = 1
        j = i + 4
        while j < total_bytes and run < 255:
            if raw[j] == r and raw[j + 1] == g and raw[j + 2] == b and raw[j + 3] == a:
                run += 1
                j += 4
            else:
                break
        out.append(run)
        out.append(r)
        out.append(g)
        out.append(b)
        out.append(a)
        i = j

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(out))
    return len(out)


def verify_vimg(path: Path, expected_w: int, expected_h: int) -> None:
    """Decode VIMG file using the exact algorithm in src/vimg.cpp to verify integrity."""
    data = path.read_bytes()
    assert len(data) >= 9, f"{path}: too small ({len(data)} bytes)"
    assert data[:4] == b"VIMG", f"{path}: bad magic"
    w, h, flags = struct.unpack_from("<HHB", data, 4)
    assert (w, h) == (expected_w, expected_h), f"{path}: expected {expected_w}x{expected_h}, got {w}x{h}"
    assert flags == 1, f"{path}: expected RLE flag=1, got {flags}"

    total_pixels = w * h
    off = 9
    decoded = 0
    while off + 5 <= len(data) and decoded < total_pixels:
        count = data[off]
        assert count >= 1, f"{path}: zero RLE count"
        decoded += count
        off += 5
    assert decoded == total_pixels, f"{path}: decoded {decoded} pixels, expected {total_pixels}"
    assert off == len(data), f"{path}: trailing bytes ({len(data) - off})"


# =============================================================================
# SOURCE ART SYNC & VGA IMAGE PIPELINE
# =============================================================================

def sync_raw_art() -> None:
    """Copy source jpgs from brain directory into art_raw/ for repo self-containment."""
    ART_RAW_DIR.mkdir(parents=True, exist_ok=True)
    if not BRAIN_SRC_DIR.exists():
        return
    for pattern in ("bg_*.jpg", "portrait_*.jpg", "switch_icon_*.jpg"):
        for src_str in sorted(glob.glob(str(BRAIN_SRC_DIR / pattern))):
            src = Path(src_str)
            dst = ART_RAW_DIR / src.name
            if not dst.exists() or src.stat().st_mtime > dst.stat().st_mtime or src.stat().st_size != dst.stat().st_size:
                shutil.copy2(src, dst)


def find_raw_asset(prefix: str) -> Path:
    """Find latest matching jpg by prefix, preferring BRAIN_SRC_DIR synced into art_raw/."""
    candidates: List[Path] = []
    for folder in (ART_RAW_DIR, BRAIN_SRC_DIR):
        if folder.exists():
            candidates.extend(Path(p) for p in glob.glob(str(folder / f"{prefix}*.jpg")))
    if not candidates:
        raise FileNotFoundError(f"No source artwork found matching '{prefix}*.jpg' in {ART_RAW_DIR} or {BRAIN_SRC_DIR}")
    # Sort by filename (timestamp suffix) descending so newest wins
    candidates.sort(key=lambda p: p.name, reverse=True)
    return candidates[0]


def cover_crop(img: Image.Image, target_w: int, target_h: int, y_bias: float = 0.5) -> Image.Image:
    """Cover-fit crop an image to target aspect ratio. y_bias=0 keeps top, 0.5 centered, 1 keeps bottom."""
    sw, sh = img.size
    target_aspect = target_w / target_h
    src_aspect = sw / sh

    if src_aspect > target_aspect:
        # Source is wider: crop left/right symmetrically
        new_w = int(round(sh * target_aspect))
        left = (sw - new_w) // 2
        box = (left, 0, left + new_w, sh)
    else:
        # Source is taller: crop top/bottom using y_bias
        new_h = int(round(sw / target_aspect))
        excess = sh - new_h
        top = int(round(excess * y_bias))
        top = max(0, min(excess, top))
        box = (0, top, sw, top + new_h)
    return img.crop(box)


def vga_process(
    img: Image.Image,
    target_w: int,
    target_h: int,
    y_bias: float = 0.5,
    contrast: float = 1.06,
    saturation: float = 1.08,
    sharpness: float = 1.18,
    dither: Image.Dither = Image.Dither.NONE,
) -> Image.Image:
    """Cover-fit, LANCZOS downscale, warm VGA grade, and 256-color median-cut quantize."""
    rgb = img.convert("RGB")
    cropped = cover_crop(rgb, target_w, target_h, y_bias=y_bias)
    resized = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Gentle warmth & LucasArts VGA punch
    resized = ImageEnhance.Contrast(resized).enhance(contrast)
    resized = ImageEnhance.Color(resized).enhance(saturation)
    resized = ImageEnhance.Sharpness(resized).enhance(sharpness)

    # Subtle 256-color median-cut quantization
    quantized = resized.quantize(
        colors=256,
        method=Image.Quantize.MEDIANCUT,
        dither=dither,
    )
    return quantized.convert("RGBA")


def bake_backgrounds_and_portraits() -> List[Tuple[Path, int, int, int]]:
    """Bake all backgrounds, dialogue portraits, and Switch icon.jpg."""
    results: List[Tuple[Path, int, int, int]] = []

    bg_specs = [
        # (prefix, out_name, w, h, y_bias)
        ("bg_title_",    "bg_title.vimg",    426, 240, 0.50),
        ("bg_overlook_", "bg_overlook.vimg", 426, 174, 0.34),  # preserves moon + spyglass + hibiscus + stone ledge
        ("bg_tavern_",   "bg_tavern.vimg",   426, 174, 0.56),  # preserves bar, parrot perch, candle table, door
        ("bg_voodoo_",   "bg_voodoo.vimg",   426, 174, 0.52),  # preserves cauldron, mirror, beaded curtain, shelves
        ("bg_pier_",     "bg_pier.vimg",     426, 174, 0.72),  # preserves chest, lanterns, water shimmer, ship & deck
    ]
    for prefix, out_name, w, h, y_bias in bg_specs:
        src = find_raw_asset(prefix)
        with Image.open(src) as im:
            baked = vga_process(im, w, h, y_bias=y_bias, dither=Image.Dither.FLOYDSTEINBERG)
        out_path = ROMFS_DIR / out_name
        sz = save_vimg(baked, out_path)
        verify_vimg(out_path, w, h)
        results.append((out_path, w, h, sz))

    portrait_specs = [
        ("portrait_julian_",   "port_julian.vimg"),
        ("portrait_scarlett_", "port_scarlett.vimg"),
        ("portrait_isolde_",   "port_isolde.vimg"),
        ("portrait_lorenzo_",  "port_lorenzo.vimg"),
    ]
    for prefix, out_name in portrait_specs:
        src = find_raw_asset(prefix)
        with Image.open(src) as im:
            baked = vga_process(
                im, 56, 56, y_bias=0.35,
                contrast=1.08, saturation=1.08, sharpness=1.25,
                dither=Image.Dither.NONE,
            )
        out_path = ROMFS_DIR / out_name
        sz = save_vimg(baked, out_path)
        verify_vimg(out_path, 56, 56)
        results.append((out_path, 56, 56, sz))

    # Switch 1 Homebrew Menu Icon (256x256 standard baseline RGB JPEG, quality 92, NOT progressive)
    icon_src = find_raw_asset("switch_icon_")
    icon_out = ROOT / "icon.jpg"
    with Image.open(icon_src) as im:
        sq = cover_crop(im.convert("RGB"), 256, 256, y_bias=0.50)
        sq = sq.resize((256, 256), Image.Resampling.LANCZOS)
        sq = ImageEnhance.Sharpness(sq).enhance(1.10)
        sq.save(icon_out, format="JPEG", quality=92, progressive=False, optimize=False, subsampling=0)
    results.append((icon_out, 256, 256, icon_out.stat().st_size))

    return results


# =============================================================================
# PIXEL ART CANVAS & DRAWING HELPERS
# =============================================================================

class PixelCanvas:
    """Crisp integer-pixel RGBA canvas for LucasArts VGA sprite crafting."""

    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.img = Image.new("RGBA", (w, h), TRANSPARENT)
        self.px = self.img.load()

    def set(self, x: int, y: int, col: RGBA) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            if col[3] == 255:
                self.px[x, y] = col
            elif col[3] > 0:
                dr, dg, db, da = self.px[x, y]
                sa = col[3] / 255.0
                if da == 0:
                    self.px[x, y] = col
                else:
                    r = int(col[0] * sa + dr * (1.0 - sa))
                    g = int(col[1] * sa + dg * (1.0 - sa))
                    b = int(col[2] * sa + db * (1.0 - sa))
                    a = min(255, int(da + col[3] * (1.0 - da / 255.0)))
                    self.px[x, y] = (r, g, b, a)

    def get(self, x: int, y: int) -> RGBA:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[x, y]
        return TRANSPARENT

    def rect(self, x: int, y: int, w: int, h: int, col: RGBA) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, col)

    def hline(self, x1: int, x2: int, y: int, col: RGBA) -> None:
        if x1 > x2:
            x1, x2 = x2, x1
        for x in range(x1, x2 + 1):
            self.set(x, y, col)

    def vline(self, x: int, y1: int, y2: int, col: RGBA) -> None:
        if y1 > y2:
            y1, y2 = y2, y1
        for y in range(y1, y2 + 1):
            self.set(x, y, col)

    def line(self, x0: int, y0: int, x1: int, y1: int, col: RGBA, thick: int = 1) -> None:
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            if thick == 1:
                self.set(x0, y0, col)
            else:
                for oy in range(thick):
                    for ox in range(thick):
                        self.set(x0 + ox, y0 + oy, col)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, col: RGBA) -> None:
        x0 = max(0, int(math.floor(cx - rx - 1)))
        x1 = min(self.w - 1, int(math.ceil(cx + rx + 1)))
        y0 = max(0, int(math.floor(cy - ry - 1)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry + 1)))
        rx2 = max(0.01, rx * rx)
        ry2 = max(0.01, ry * ry)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                dx = x - cx
                dy = y - cy
                if (dx * dx) / rx2 + (dy * dy) / ry2 <= 1.0:
                    self.set(x, y, col)

    def poly(self, pts: Sequence[Tuple[int, int]], col: RGBA) -> None:
        if len(pts) < 3:
            return
        min_y = max(0, min(p[1] for p in pts))
        max_y = min(self.h - 1, max(p[1] for p in pts))
        n = len(pts)
        for y in range(min_y, max_y + 1):
            nodes: List[float] = []
            j = n - 1
            for i in range(n):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi < y <= yj) or (yj < y <= yi):
                    nodes.append(xi + (y - yi) * (xj - xi) / (yj - yi))
                j = i
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                xs = int(math.ceil(nodes[k]))
                xe = int(math.floor(nodes[k + 1]))
                for x in range(xs, xe + 1):
                    self.set(x, y, col)

    def stamp_grid(self, x0: int, y0: int, rows: Sequence[str], palette: Dict[str, RGBA]) -> None:
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch in palette:
                    self.set(x0 + dx, y0 + dy, palette[ch])

    def add_outline(self, outline_col: RGBA = OUTLINE, alpha_thresh: int = 180) -> None:
        """Add a crisp 1px 4-connected dark pixel outline around all opaque pixels."""
        to_outline: List[Tuple[int, int]] = []
        for y in range(self.h):
            for x in range(self.w):
                if self.px[x, y][3] < alpha_thresh:
                    # Check 4-neighbors
                    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                        if 0 <= nx < self.w and 0 <= ny < self.h:
                            if self.px[nx, ny][3] >= alpha_thresh:
                                to_outline.append((x, y))
                                break
        for x, y in to_outline:
            # Blend outline behind translucent glow if any, or solid if empty
            if self.px[x, y][3] == 0:
                self.px[x, y] = outline_col
            else:
                self.px[x, y] = outline_col

    def paste_into(self, sheet: Image.Image, dst_x: int, dst_y: int) -> None:
        sheet.paste(self.img, (dst_x, dst_y))


def hex_rgba(h: str, a: int = 255) -> RGBA:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def draw_grid_image(rows: Sequence[str], palette: Dict[str, RGBA], auto_outline: bool = False) -> Image.Image:
    h = len(rows)
    w = max(len(r) for r in rows)
    c = PixelCanvas(w, h)
    c.stamp_grid(0, 0, rows, palette)
    if auto_outline:
        c.add_outline()
    return c.img


def combine_frames(frames: Sequence[Image.Image]) -> Image.Image:
    fw, fh = frames[0].size
    sheet = Image.new("RGBA", (fw * len(frames), fh), TRANSPARENT)
    for i, f in enumerate(frames):
        assert f.size == (fw, fh)
        sheet.paste(f, (i * fw, 0))
    return sheet


# =============================================================================
# CHARACTER SPRITE SHEETS (EXPRESSIVE 1990s LUCASARTS VGA PIXEL ART)
# =============================================================================

def draw_julian_frame(frame: int) -> Image.Image:
    """
    Julian Vance (28x48, facing right natively):
      0: Confident idle (feet planted cleanly near y=46, centered around x=14)
      1: Subtle idle breathe / slight head tilt & wink
      2: Walk stride A (right leg forward, left leg back; left arm forward, right arm back)
      3: Walk passing (legs together/passing, arms close to sides)
      4: Walk stride B (left leg forward, right leg back; right arm forward, left arm back)
      5: Talking (steady F0 silhouette, slight welcoming waist gesture, mouth open)
      6: En-garde fencing stance (forward lunge, sword-hand cleanly at (23, 24))
    Palette matches portrait_julian: golden-brown tousled hair, cream ruffled shirt,
    burgundy velvet vest with gold buttons/pin, dark slate breeches, tall brown boots.
    """
    c = PixelCanvas(28, 48)
    O = OUTLINE

    # Palette
    SKIN_H = hex_rgba("#ffd5b0")
    SKIN_M = hex_rgba("#eab182")
    SKIN_S = hex_rgba("#c28157")
    SKIN_D = hex_rgba("#8e5435")

    HAIR_H = hex_rgba("#e5b158")
    HAIR_M = hex_rgba("#b97c34")
    HAIR_S = hex_rgba("#7f4c1f")
    HAIR_D = hex_rgba("#4c2a12")

    SHIRT_H = hex_rgba("#fff7e6")
    SHIRT_M = hex_rgba("#e6d5b8")
    SHIRT_S = hex_rgba("#b9a282")

    VEST_H = hex_rgba("#b33352")
    VEST_M = hex_rgba("#821c38")
    VEST_S = hex_rgba("#541024")
    GOLD_H = hex_rgba("#ffea92")
    GOLD_M = hex_rgba("#d99c34")
    GOLD_S = hex_rgba("#8f5b18")

    PANT_H = hex_rgba("#566078")
    PANT_M = hex_rgba("#3a4256")
    PANT_S = hex_rgba("#242938")

    BOOT_H = hex_rgba("#8a5434")
    BOOT_M = hex_rgba("#5e361f")
    BOOT_S = hex_rgba("#381e12")

    SASH_H = hex_rgba("#c93c58")
    SASH_M = hex_rgba("#8f203b")

    EYE_W  = hex_rgba("#f8f6f0")
    EYE_D  = hex_rgba("#1e2d3b")
    MOUTH  = hex_rgba("#6e2929")

    # Vertical bob
    bob = 0
    if frame in (1, 2, 4, 6):
        bob = 1

    ty = 17 + bob

    # --- 1. BACK ARM (right arm, drawn behind torso) ---
    if frame in (0, 1):
        # Confident hand resting on hip/belt (steady idle breathe on F1, no arm strobe)
        c.line(18, 20 + bob, 20, 24 + bob, SHIRT_M, 2)
        c.set(19, 20 + bob, SHIRT_H)
        c.rect(18, 25 + bob, 2, 2, SKIN_M)
    elif frame == 2:
        # Walk stride A: right arm swung back behind torso
        c.line(8, ty + 5, 5, ty + 8, SHIRT_S, 2)
        c.rect(4, ty + 9, 2, 2, SKIN_S)
    elif frame == 3:
        # Walk passing: back arm hanging close to side
        c.line(17, 20 + bob, 19, 26 + bob, SHIRT_S, 2)
        c.rect(18, 27 + bob, 2, 2, SKIN_M)
    elif frame == 4:
        # Walk stride B: right arm swung naturally forward (down at waist/hip)
        c.line(17, 20 + bob, 21, 25 + bob, SHIRT_M, 2)
        c.set(18, 20 + bob, SHIRT_H)
        c.rect(20, 25 + bob, 2, 2, SHIRT_H)
        c.rect(21, 26 + bob, 2, 2, SKIN_M)
    elif frame == 5:
        # Talking: steady F0 arm silhouette with slight welcoming open-hand tilt at waist
        c.line(18, 20 + bob, 20, 24 + bob, SHIRT_M, 2)
        c.set(19, 20 + bob, SHIRT_H)
        c.rect(20, 24 + bob, 2, 2, SKIN_H)
        c.set(20, 25 + bob, SKIN_M)
    elif frame == 6:
        # En-garde fencing stance: sword-hand extended cleanly to center (23, 24)
        c.line(17, 21, 20, 23, SHIRT_M, 2)
        c.line(17, 20, 20, 22, SHIRT_H, 1)
        c.rect(20, 23, 2, 3, SHIRT_H)   # ruffled pirate cuff
        c.vline(20, 23, 25, SHIRT_M)
        c.rect(22, 23, 3, 3, SKIN_H)    # fist centered at (23, 24), outline at x=25
        c.set(22, 25, SKIN_M)
        c.set(23, 25, SKIN_M)
        c.set(24, 25, SKIN_S)

    # --- 2. LEGS & TALL PIRATE BOOTS (feet planted cleanly at y=46) ---
    def draw_boot(bx: int, by: int, facing_right: bool = True, width: int = 4) -> None:
        # Turned-down pirate boot cuff + shaft + foot
        c.rect(bx, by, width, 2, BOOT_H)
        c.hline(bx, bx + width - 1, by + 2, BOOT_S)
        c.rect(bx, by + 3, width, 5, BOOT_M)
        c.vline(bx + (width - 1 if facing_right else 0), by + 3, by + 7, BOOT_H)
        c.vline(bx + (0 if facing_right else width - 1), by + 3, by + 7, BOOT_S)
        # Foot/toe
        if facing_right:
            c.rect(bx, by + 8, width + 2, 2, BOOT_M)
            c.hline(bx + 1, bx + width + 1, by + 8, BOOT_H)
            c.hline(bx, bx + width + 1, by + 9, BOOT_S)
        else:
            c.rect(bx - 1, by + 8, width + 1, 2, BOOT_M)
            c.hline(bx - 1, bx + width - 1, by + 9, BOOT_S)

    if frame in (0, 1, 5):
        # Classic jaunty pirate stance (feet centered around x=14, planted at y=46)
        # Back (right) leg
        c.rect(14, 30 + bob, 4, 8 - bob, PANT_M)
        c.vline(17, 30 + bob, 37, PANT_H)
        draw_boot(14, 37, True, 4)
        # Front (left) leg
        c.rect(9, 30 + bob, 4, 8 - bob, PANT_M)
        c.vline(12, 30 + bob, 37, PANT_H)
        c.vline(9, 30 + bob, 37, PANT_S)
        draw_boot(9, 37, True, 4)
    elif frame == 2:
        # Walk stride A: right (back) leg forward, left (front) leg back
        c.poly([(13, 30), (17, 30), (21, 38), (17, 38)], PANT_S)
        c.line(16, 31, 20, 38, PANT_M)
        draw_boot(17, 37, True, 4)
        c.poly([(9, 30), (13, 30), (9, 38), (6, 38)], PANT_M)
        c.line(12, 31, 9, 38, PANT_H)
        draw_boot(5, 37, True, 4)
    elif frame == 3:
        # Walk passing stride: legs together/passing
        c.rect(12, 30, 4, 8, PANT_S)
        draw_boot(12, 37, True, 4)
        c.rect(10, 30, 4, 8, PANT_M)
        c.vline(13, 30, 37, PANT_H)
        draw_boot(10, 36, True, 4)
    elif frame == 4:
        # Walk stride B (mirror of F2): right (back) leg back, left (front) leg forward
        c.poly([(12, 30), (16, 30), (10, 38), (6, 38)], PANT_S)
        c.line(14, 31, 9, 38, PANT_M)
        draw_boot(5, 37, True, 4)
        c.poly([(9, 30), (14, 30), (21, 38), (17, 38)], PANT_M)
        c.line(13, 31, 20, 38, PANT_H)
        draw_boot(17, 37, True, 4)
    elif frame == 6:
        # En-garde fencing lunge: wide forward swashbuckler stance
        c.poly([(9, 30), (13, 30), (9, 38), (5, 38)], PANT_S)
        c.line(11, 31, 8, 38, PANT_M)
        draw_boot(5, 37, True, 4)
        c.poly([(13, 30), (17, 30), (22, 38), (18, 38)], PANT_M)
        c.line(16, 31, 21, 38, PANT_H)
        draw_boot(18, 37, True, 4)

    # --- 3. TORSO: CREAM RUFFLED SHIRT + BURGUNDY VELVET VEST + SASH ---
    # Shirt base & ruffled V-neck collar
    c.rect(9, ty, 10, 12, VEST_M)
    c.rect(8, ty + 1, 11, 9, VEST_M)
    # Velvet shading (left shadow, right highlight)
    c.vline(8, ty + 1, ty + 10, VEST_S)
    c.vline(9, ty + 1, ty + 11, VEST_S)
    c.vline(17, ty + 1, ty + 10, VEST_H)
    c.vline(18, ty + 1, ty + 9, VEST_H)
    # Vest lapels & open ruffled pirate shirt front
    c.poly([(11, ty), (16, ty), (15, ty + 6), (13, ty + 6)], SHIRT_H)
    c.vline(12, ty + 1, ty + 5, SHIRT_M)
    c.set(14, ty + 1, SKIN_M)  # open collar chest peek
    c.set(14, ty + 2, SKIN_S)
    c.set(13, ty + 3, SHIRT_H)  # ruffled cravat highlight
    c.set(15, ty + 4, SHIRT_S)
    # Gold vest buttons & signature gold lapel pin
    c.set(16, ty + 3, GOLD_H)
    c.set(16, ty + 6, GOLD_H)
    c.set(16, ty + 8, GOLD_M)
    c.set(11, ty + 4, GOLD_M)
    c.set(11, ty + 7, GOLD_M)
    # Belt & sash at waist
    c.hline(8, 18, ty + 10, SASH_M)
    c.hline(8, 18, ty + 11, SASH_H)
    c.rect(13, ty + 10, 3, 2, GOLD_M)  # brass belt buckle
    c.set(14, ty + 10, GOLD_H)
    # Vest tails over breeches
    c.rect(8, ty + 12, 4, 2, VEST_S)
    c.rect(15, ty + 12, 4, 2, VEST_M)
    c.set(17, ty + 12, VEST_H)

    # --- 4. FRONT ARM (left arm, puffy cream pirate sleeve + cuff + hand) ---
    if frame in (0, 1):
        # Relaxed confident left arm at side (steady breathe on F1)
        c.rect(6, ty + 1, 3, 7, SHIRT_M)
        c.vline(8, ty + 1, ty + 7, SHIRT_H)
        c.vline(6, ty + 2, ty + 7, SHIRT_S)
        c.rect(6, ty + 8, 3, 2, SHIRT_H)  # ruffled cuff
        c.rect(7, ty + 10, 3, 2, SKIN_M)
        c.set(8, ty + 10, SKIN_H)
    elif frame == 2:
        # Walk stride A: left (front) arm swung naturally forward across waist
        c.line(8, ty + 2, 12, ty + 7, SHIRT_M, 2)
        c.line(8, ty + 1, 12, ty + 6, SHIRT_H, 1)
        c.line(8, ty + 4, 11, ty + 8, SHIRT_S, 1)   # crisp underside shadow separating sleeve from vest
        c.rect(12, ty + 7, 3, 2, SHIRT_H)          # ruffled cuff
        c.set(12, ty + 8, SHIRT_S)
        c.rect(14, ty + 8, 3, 2, SKIN_H)           # forward-swung hand
        c.set(15, ty + 9, SKIN_M)
        c.set(16, ty + 9, SKIN_S)
    elif frame == 3:
        # Walk passing: front arm close to side
        c.rect(7, ty + 1, 3, 8, SHIRT_M)
        c.vline(9, ty + 2, ty + 8, SHIRT_H)
        c.rect(8, ty + 9, 2, 2, SKIN_M)
    elif frame == 4:
        # Walk stride B: left (front) arm swung naturally back
        c.line(8, ty + 2, 5, ty + 8, SHIRT_M, 2)
        c.line(8, ty + 2, 6, ty + 7, SHIRT_H, 1)
        c.rect(5, ty + 8, 2, 2, SHIRT_H)
        c.rect(4, ty + 9, 2, 2, SKIN_M)
    elif frame == 5:
        # Talking: steady F0 upper arm with slight welcoming hand gesture at waist
        c.rect(6, ty + 1, 3, 7, SHIRT_M)
        c.vline(8, ty + 1, ty + 7, SHIRT_H)
        c.vline(6, ty + 2, ty + 7, SHIRT_S)
        c.rect(7, ty + 8, 3, 2, SHIRT_H)  # ruffled cuff tilted slightly forward
        c.rect(9, ty + 9, 3, 2, SKIN_H)   # subtle welcoming waist-level gesture
        c.set(10, ty + 10, SKIN_M)
    elif frame == 6:
        # En-garde rear balance arm raised cleanly behind shoulder
        c.line(8, ty + 2, 4, ty + 5, SHIRT_M, 2)
        c.line(8, ty + 1, 5, ty + 4, SHIRT_H, 1)
        c.rect(4, ty + 4, 2, 2, SHIRT_H)
        c.rect(3, ty + 2, 2, 2, SKIN_H)

    # --- 5. HEAD, TOUSLED GOLDEN-BROWN HAIR & EXPRESSIVE FACE ---
    hy = 4 + bob
    # Neck
    c.rect(12, hy + 11, 3, 3, SKIN_S)
    c.set(14, hy + 11, SKIN_M)

    # Face oval (facing right 3/4 view, handsome Guybrush-style proportions)
    c.ellipse(13.8, hy + 7.4, 3.9, 4.6, SKIN_M)
    # Lit cheek & forehead
    c.rect(13, hy + 4, 4, 6, SKIN_H)
    c.rect(12, hy + 6, 2, 4, SKIN_M)
    c.vline(10, hy + 6, hy + 9, SKIN_S)  # jaw shadow
    c.hline(12, 16, hy + 11, SKIN_S)     # chin shadow
    # Subtle handsome nose
    c.set(17, hy + 7, SKIN_H)
    c.set(17, hy + 8, SKIN_S)
    # Eyes (expressive 3/4 LucasArts eyes)
    c.set(13, hy + 6, EYE_W)
    c.set(14, hy + 6, EYE_D)
    if frame == 1:
        # Charming wink on forward eye!
        c.set(16, hy + 6, SKIN_D)
        c.set(17, hy + 6, HAIR_D)
    else:
        c.set(16, hy + 6, EYE_W)
        c.set(17, hy + 6, EYE_D)
    # Expressive eyebrows
    if frame == 1:
        c.hline(13, 14, hy + 5, HAIR_D)
        c.set(16, hy + 4, HAIR_D)  # charming raised brow over wink
        c.set(17, hy + 5, SKIN_H)
    elif frame == 6:
        # Determined fencing brow
        c.set(13, hy + 4, HAIR_D)
        c.set(14, hy + 5, HAIR_D)
        c.set(16, hy + 5, HAIR_D)
        c.set(17, hy + 4, HAIR_D)
    else:
        c.hline(13, 14, hy + 5, HAIR_D)
        c.hline(16, 17, hy + 5, HAIR_D)
    # Mouth (smirk vs talking)
    if frame == 5:
        c.rect(14, hy + 9, 3, 2, MOUTH)
        c.set(15, hy + 9, EYE_W)  # flash of teeth!
    else:
        c.hline(14, 15, hy + 9, SKIN_D)
        c.set(16, hy + 9, MOUTH)  # confident smirk upturned

    # Tousled golden-brown hair (fuller sideburn & bangs matching portrait_julian)
    hair_grid = [
        "...hhhhMM...",
        ".hhHHhMMm...",
        "hHHhMMmmmd..",
        "hHmMMmm.md..",
        "hMmM.......",
        "hMm........",
        ".dm........",
        "..d........",
    ]
    if frame == 1:
        # Subtle slight head-tilt hair shift
        hair_grid = [
            "....hhhhMM..",
            "..hhHHhMMm..",
            "hHHhMMmmmd..",
            "hHmMMmm.md..",
            "hMmM.......",
            "hMm........",
            ".dm........",
            "..d........",
        ]
    hpal = {"H": HAIR_H, "h": HAIR_H, "M": HAIR_M, "m": HAIR_S, "d": HAIR_D}
    c.stamp_grid(8, hy, hair_grid, hpal)
    # Forehead curl lock
    c.set(13, hy + 3, HAIR_H)
    c.set(14, hy + 4, HAIR_M)
    c.set(15, hy + 3, HAIR_H)
    # Ear peek
    c.set(11, hy + 7, SKIN_M)

    c.add_outline(OUTLINE)
    return c.img


def draw_scarlett_frame(frame: int) -> Image.Image:
    """
    Captain Scarlett Moreau (28x48, drawn with flipH=False behind bar / facing slightly left-front):
      0: Sultry confident pose
      1: Hand-on-hip / golden feather plume sway
      2: Talking smirk
    Palette matches portrait_scarlett: charcoal-black tricorn with gold trim & golden plume,
    flowing crimson-auburn wavy hair, gold hoop earrings, cream ruffled blouse,
    crimson velvet corset/captain coat with gold trim, dark leather boots.
    """
    c = PixelCanvas(28, 48)

    SKIN_H = hex_rgba("#ffd8be")
    SKIN_M = hex_rgba("#ecb490")
    SKIN_S = hex_rgba("#c68660")

    HAT_H  = hex_rgba("#4c4654")
    HAT_M  = hex_rgba("#2f2936")
    HAT_S  = hex_rgba("#1c1722")
    PLUME_H = hex_rgba("#ffef9c")
    PLUME_M = hex_rgba("#e5b146")
    PLUME_S = hex_rgba("#a66e22")

    HAIR_H = hex_rgba("#df5a2c")
    HAIR_M = hex_rgba("#a8311b")
    HAIR_S = hex_rgba("#6e1a14")

    COAT_H = hex_rgba("#cf2d46")
    COAT_M = hex_rgba("#991830")
    COAT_S = hex_rgba("#5e0d1d")

    BLOUSE_H = hex_rgba("#fff6e8")
    BLOUSE_M = hex_rgba("#e2cfb6")

    GOLD_H = hex_rgba("#ffea8c")
    GOLD_M = hex_rgba("#d89a30")

    SKIRT_H = hex_rgba("#4a273d")
    SKIRT_M = hex_rgba("#2d1626")
    BOOT_H  = hex_rgba("#523a46")
    BOOT_M  = hex_rgba("#2c1e26")

    EYE_W = hex_rgba("#fffaf0")
    EYE_D = hex_rgba("#203038")
    LIP   = hex_rgba("#c82848")

    bob = 1 if frame == 1 else 0

    # --- 1. FLOWING CRIMSON-AUBURN HAIR BACK LAYER ---
    hair_sway = -1 if frame == 1 else 0
    c.ellipse(14.0 + hair_sway * 0.4, 16.0 + bob, 7.2, 6.2, HAIR_S)
    c.ellipse(14.0 + hair_sway * 0.4, 15.5 + bob, 6.4, 5.4, HAIR_M)
    # Wavy side locks cascading past shoulders (subtle breeze sway on F1)
    c.rect(7 + hair_sway, 15 + bob, 3, 9, HAIR_M)
    c.vline(7 + hair_sway, 16 + bob, 22 + bob, HAIR_H)
    c.rect(18 + hair_sway, 15 + bob, 3, 9, HAIR_M)
    c.vline(20 + hair_sway, 16 + bob, 22 + bob, HAIR_H)
    c.set(8 + hair_sway, 24 + bob, HAIR_S)
    c.set(19 + hair_sway, 24 + bob, HAIR_S)

    # --- 2. BOOTS & LEGS (planted y=46) ---
    # Left leg/boot
    c.rect(9, 32 + bob, 4, 6 - bob, SKIRT_M)
    c.rect(9, 37, 4, 8, BOOT_M)
    c.vline(10, 37, 44, BOOT_H)
    c.rect(8, 45, 5, 2, BOOT_M)
    c.hline(9, 12, 45, BOOT_H)
    # Right leg/boot
    c.rect(15, 32 + bob, 4, 6 - bob, SKIRT_M)
    c.rect(15, 37, 4, 8, BOOT_M)
    c.vline(16, 37, 44, BOOT_H)
    c.rect(15, 45, 5, 2, BOOT_M)
    c.hline(16, 19, 45, BOOT_H)

    # --- 3. CRIMSON VELVET CAPTAIN COAT & CORSET ---
    ty = 19 + bob
    # Coat flaring skirts (graceful tapered pirate silhouette)
    c.poly([(9, ty + 11), (19, ty + 11), (21, ty + 19), (7, ty + 19)], COAT_M)
    c.poly([(11, ty + 11), (17, ty + 11), (18, ty + 18), (10, ty + 18)], SKIRT_M)
    c.vline(13, ty + 12, ty + 17, SKIRT_H)
    c.vline(8, ty + 13, ty + 18, COAT_H)
    c.vline(20, ty + 13, ty + 18, COAT_S)
    # Gold coat trim down front edges
    c.vline(10, ty + 11, ty + 18, GOLD_M)
    c.vline(18, ty + 11, ty + 18, GOLD_M)

    # Corset bodice (hourglass silhouette)
    c.poly([(9, ty), (19, ty), (17, ty + 11), (11, ty + 11)], COAT_M)
    c.vline(9, ty + 1, ty + 6, COAT_H)
    c.vline(10, ty + 2, ty + 9, COAT_H)
    c.vline(18, ty + 1, ty + 6, COAT_S)
    # Ruffled cream V-neck blouse & collar
    c.poly([(11, ty), (17, ty), (15, ty + 7), (13, ty + 7)], BLOUSE_H)
    c.set(14, ty + 1, SKIN_H)
    c.set(14, ty + 2, SKIN_M)
    c.set(13, ty + 4, BLOUSE_M)
    c.set(15, ty + 5, BLOUSE_M)
    # Gold lapels, corset lacing & belt buckle
    c.line(10, ty + 1, 12, ty + 7, GOLD_H)
    c.line(18, ty + 1, 16, ty + 7, GOLD_M)
    c.hline(11, 17, ty + 10, GOLD_M)
    c.set(14, ty + 10, GOLD_H)
    c.set(12, ty + 8, GOLD_H)
    c.set(16, ty + 8, GOLD_H)

    # --- 4. ARMS (steady confident bar-lean silhouette across idle, flourish, talking) ---
    if frame == 0:
        # Left arm on hip, right arm poised
        c.line(9, ty + 1, 6, ty + 6, COAT_H, 2)
        c.line(6, ty + 6, 9, ty + 10, COAT_M, 2)
        c.rect(9, ty + 9, 2, 2, SKIN_H)
        c.line(19, ty + 1, 21, ty + 7, COAT_M, 2)
        c.rect(20, ty + 8, 2, 2, BLOUSE_H)
        c.rect(19, ty + 10, 2, 2, SKIN_M)
    elif frame == 1:
        # Subtle classy hair/plume sway flourish — steady bar-lean arms with gentle ease
        c.line(9, ty + 1, 6, ty + 6, COAT_H, 2)
        c.line(6, ty + 6, 9, ty + 10, COAT_M, 2)
        c.rect(9, ty + 9, 2, 2, SKIN_H)
        c.line(19, ty + 1, 21, ty + 7, COAT_M, 2)
        c.rect(20, ty + 8, 2, 2, BLOUSE_H)
        c.rect(19, ty + 9, 2, 2, SKIN_H)
    elif frame == 2:
        # Talking smirk — steady F0 bar-lean silhouette, only subtle right-hand tilt!
        c.line(9, ty + 1, 6, ty + 6, COAT_H, 2)
        c.line(6, ty + 6, 9, ty + 10, COAT_M, 2)
        c.rect(9, ty + 9, 2, 2, SKIN_H)
        c.line(19, ty + 1, 21, ty + 7, COAT_M, 2)
        c.rect(20, ty + 7, 2, 2, BLOUSE_H)
        c.rect(20, ty + 9, 2, 2, SKIN_H)

    # --- 5. HEAD & FACE ---
    hy = 8 + bob
    c.rect(13, hy + 10, 2, 3, SKIN_S)
    c.ellipse(14.0, hy + 6.5, 4.0, 4.4, SKIN_M)
    c.rect(11, hy + 4, 5, 5, SKIN_H)
    c.vline(17, hy + 5, hy + 8, SKIN_S)
    # Eyes (sultry slightly left-facing gaze with dark lash)
    c.set(11, hy + 6, EYE_D)
    c.set(12, hy + 6, EYE_W)
    c.set(15, hy + 6, EYE_D)
    c.set(16, hy + 6, EYE_W)
    # Sultry arched eyebrows
    c.hline(11, 12, hy + 5, HAIR_S)
    c.hline(15, 16, hy + 5, HAIR_S)
    if frame == 1:
        c.set(11, hy + 4, HAIR_S)  # subtle classy arched-brow flourish
    # Gold hoop earrings!
    c.set(10, hy + 8, GOLD_H)
    c.set(18, hy + 8, GOLD_M)
    # Crimson lips (sultry smirk vs talking)
    if frame == 2:
        c.rect(12, hy + 8, 3, 2, LIP)
        c.set(13, hy + 8, EYE_W)
    else:
        c.hline(12, 14, hy + 8, LIP)
        c.set(15, hy + 8, SKIN_M)

    # Hair bangs framing face
    c.hline(10, 17, hy + 2, HAIR_M)
    c.set(10, hy + 3, HAIR_H)
    c.set(11, hy + 3, HAIR_H)
    c.set(16, hy + 3, HAIR_M)
    c.set(17, hy + 4, HAIR_S)

    # --- 6. GRAND TRICORN HAT WITH GOLD TRIM & GOLDEN FEATHER PLUME ---
    # Shifted down 1px (hat_y = 3 + bob) so plume body sits at y>=2 and full dark outline sits at y>=1!
    hat_y = 3 + bob
    # Sweeping golden feather plume (graceful sway on frame 1!)
    px_off = -1 if frame == 1 else 0
    c.line(8 + px_off, hat_y + 2, 4 + px_off, hat_y - 1, PLUME_M, 2)
    c.line(9 + px_off, hat_y + 1, 6 + px_off, hat_y - 1, PLUME_H, 1)
    c.set(3 + px_off, hat_y, PLUME_H)
    c.set(5 + px_off, hat_y + 1, PLUME_S)

    # Tricorn crown & wide upturned brim
    c.poly([(9, hat_y + 6), (19, hat_y + 6), (17, hat_y + 2), (11, hat_y + 2)], HAT_M)
    c.hline(11, 16, hat_y + 2, HAT_H)
    c.poly([(5, hat_y + 6), (23, hat_y + 6), (20, hat_y + 9), (8, hat_y + 9)], HAT_S)
    c.hline(6, 22, hat_y + 6, HAT_M)
    # Crisp gold brim trim!
    c.hline(6, 10, hat_y + 5, GOLD_H)
    c.hline(11, 17, hat_y + 4, GOLD_H)
    c.hline(18, 22, hat_y + 5, GOLD_M)
    c.set(14, hat_y + 6, GOLD_H)  # front gold tricorn pin

    c.add_outline(OUTLINE)
    return c.img


def draw_isolde_frame(frame: int) -> Image.Image:
    """
    Madame Isolde (28x48, drawn with flipH=True in Voodoo room so native facing RIGHT flips LEFT toward Julian):
      0: Enigmatic upright pose
      1: Raising hand with glowing emerald mystic aura!
      2: Talking enigmatically
    Palette matches portrait_isolde: ornate plum velvet turban with gold coin chains & glowing
    pale-cyan moonstone, rich dark mahogany skin, gold hoop earrings & necklaces,
    flowing deep violet-magenta velvet gown with emerald sash.
    """
    c = PixelCanvas(28, 48)

    SKIN_H = hex_rgba("#b8724a")
    SKIN_M = hex_rgba("#8a4d30")
    SKIN_S = hex_rgba("#5c2f1d")

    TURB_H = hex_rgba("#a83882")
    TURB_M = hex_rgba("#721e5b")
    TURB_S = hex_rgba("#441038")

    GOWN_H = hex_rgba("#8f2472")
    GOWN_M = hex_rgba("#5e144d")
    GOWN_S = hex_rgba("#380a30")

    EMER_H = hex_rgba("#76ffd4")
    EMER_M = hex_rgba("#24c298")
    EMER_S = hex_rgba("#12705a")

    GOLD_H = hex_rgba("#ffec94")
    GOLD_M = hex_rgba("#d89c32")

    MOON_H = hex_rgba("#e8ffff")
    MOON_M = hex_rgba("#8ae8ff")

    EYE_W  = hex_rgba("#fff6ec")
    EYE_D  = hex_rgba("#1c1016")
    LIP    = hex_rgba("#a84048")

    bob = 1 if frame == 1 else 0

    # --- 1. FLOWING VELVET GOWN & EMERALD SASH (extends gracefully to y=46) ---
    ty = 19 + bob
    # Full flowing velvet skirt
    c.poly([(9, ty + 8), (19, ty + 8), (23, 46), (5, 46)], GOWN_M)
    # Rich drapery folds & magenta highlights
    c.poly([(9, ty + 9), (13, ty + 9), (11, 46), (6, 46)], GOWN_S)
    c.line(14, ty + 10, 13, 45, GOWN_H, 2)
    c.line(18, ty + 10, 20, 45, GOWN_H, 2)
    c.hline(6, 22, 45, GOLD_M)  # gold hem embroidery!
    c.hline(7, 21, 44, GOWN_S)

    # Upper bodice (off-shoulder velvet + rich gold necklaces)
    c.poly([(9, ty + 1), (19, ty + 1), (18, ty + 10), (10, ty + 10)], GOWN_M)
    c.vline(17, ty + 2, ty + 9, GOWN_H)
    c.vline(10, ty + 2, ty + 9, GOWN_S)
    # Bare shoulders & layered gold necklaces
    c.rect(10, ty - 1, 8, 3, SKIN_M)
    c.hline(12, 16, ty - 1, SKIN_H)
    c.hline(11, 17, ty + 1, GOLD_H)
    c.hline(12, 16, ty + 2, GOLD_M)
    c.set(14, ty + 3, GOLD_H)  # golden medallion pendant!

    # Emerald silk waist sash & trailing ribbon!
    c.rect(9, ty + 8, 10, 3, EMER_M)
    c.hline(10, 18, ty + 8, EMER_H)
    c.hline(10, 18, ty + 10, EMER_S)
    c.poly([(15, ty + 11), (18, ty + 11), (20, ty + 21), (16, ty + 21)], EMER_M)
    c.line(16, ty + 11, 18, ty + 20, EMER_H)

    # --- 2. ARMS & MYSTIC EMERALD GLOW ---
    # Back arm (left side of sprite)
    c.line(9, ty + 2, 7, ty + 9, SKIN_S, 2)
    c.rect(7, ty + 9, 2, 2, GOLD_M)  # gold bangle
    c.rect(8, ty + 10, 2, 2, SKIN_M)

    # Front arm (right side, gestures toward Julian when flipped!)
    if frame == 0:
        c.line(18, ty + 2, 20, ty + 8, SKIN_M, 2)
        c.set(19, ty + 8, GOLD_H)
        c.rect(19, ty + 9, 3, 2, SKIN_H)
    elif frame == 1:
        # Raising hand aloft with shimmering emerald voodoo orb!
        c.line(18, ty + 2, 22, ty - 2, SKIN_M, 2)
        c.line(18, ty + 1, 21, ty - 2, SKIN_H, 1)
        c.set(21, ty - 1, GOLD_H)
        c.rect(22, ty - 4, 2, 2, SKIN_H)
    elif frame == 2:
        # Talking: matches F0 silhouette with calm tiny subtle hand lift (no violent arm flap!)
        c.line(18, ty + 2, 20, ty + 7, SKIN_M, 2)
        c.set(19, ty + 7, GOLD_H)
        c.rect(20, ty + 7, 3, 2, SKIN_H)

    # --- 3. HEAD & EXPRESSIVE FACE ---
    hy = 8 + bob
    c.rect(13, hy + 9, 3, 3, SKIN_S)
    c.ellipse(14.5, hy + 6.0, 3.8, 4.2, SKIN_M)
    c.rect(13, hy + 3, 4, 5, SKIN_H)
    c.vline(11, hy + 5, hy + 8, SKIN_S)
    # Eyes (facing right 3/4)
    c.set(13, hy + 5, EYE_W)
    c.set(14, hy + 5, EYE_D)
    c.set(16, hy + 5, EYE_W)
    c.set(17, hy + 5, EYE_D)
    # Arched brows
    c.hline(13, 14, hy + 4, EYE_D)
    c.hline(16, 17, hy + 4, EYE_D)
    # Gold drop earring
    c.vline(11, hy + 7, hy + 9, GOLD_H)
    c.set(11, hy + 9, GOLD_M)
    # Enigmatic smile / talking
    if frame == 2:
        c.rect(14, hy + 8, 3, 2, LIP)
        c.set(15, hy + 8, EYE_W)
    else:
        c.hline(14, 16, hy + 8, LIP)

    # --- 4. ORNATE PLUM VELVET TURBAN WITH MOONSTONE & GOLD CHAINS ---
    # Trailing silk scarf down back of neck
    c.poly([(8, hy + 5), (11, hy + 5), (9, hy + 14), (6, hy + 13)], TURB_S)
    c.line(9, hy + 6, 8, hy + 12, TURB_M)
    # Grand layered velvet turban
    c.ellipse(14.0, hy - 0.5, 6.2, 4.6, TURB_M)
    c.ellipse(14.5, hy - 1.5, 5.2, 3.2, TURB_H)
    c.hline(9, 19, hy + 2, TURB_S)
    c.line(10, hy - 3, 17, hy + 1, TURB_S)  # turban fold crease
    c.line(11, hy - 4, 18, hy - 1, TURB_H)
    # Gold coin chains draped across turban
    c.set(10, hy + 1, GOLD_H)
    c.set(12, hy + 2, GOLD_M)
    c.set(18, hy + 1, GOLD_H)
    c.set(19, hy + 2, GOLD_M)
    # Glowing forehead moonstone jewel!
    c.rect(14, hy + 1, 3, 3, GOLD_H)
    c.set(15, hy + 2, MOON_H)
    c.set(16, hy + 2, MOON_M)

    c.add_outline(OUTLINE)

    # Add translucent emerald mystic aura sparkles AFTER outline on frame 1!
    if frame == 1:
        gx, gy = 23, ty - 7
        c.ellipse(gx, gy, 3.5, 3.5, (36, 224, 176, 95))
        c.ellipse(gx, gy, 2.0, 2.0, (140, 255, 224, 185))
        c.set(gx, gy, (235, 255, 250, 255))
        c.set(gx - 3, gy - 2, (120, 255, 214, 190))
        c.set(gx + 3, gy - 3, (220, 140, 255, 190))
        c.set(gx + 1, gy - 5, (140, 255, 224, 220))

    return c.img


def draw_lorenzo_frame(frame: int) -> Image.Image:
    """
    Captain Lorenzo Vega (32x48, drawn with flipH=True on Pier so native facing RIGHT flips LEFT toward Julian):
      0: Pompous cape pose (chest puffed out, hand on pommel)
      1: Talking / mustache twirl
      2: Dramatic fencing lunge! (leaning forward, cape streaming behind)
      3: Flustered recoil! (leaning back, arms flailing, cape thrown up)
    Palette matches portrait_lorenzo: glossy black hair & curled mustache + goatee,
    gold-trimmed navy captain coat with gold epaulets, sweeping crimson silk cape,
    white ruffled cuffs/cravat, polished tall boots.
    """
    c = PixelCanvas(32, 48)

    SKIN_H = hex_rgba("#f6c59e")
    SKIN_M = hex_rgba("#d89a70")
    SKIN_S = hex_rgba("#aa6c48")

    HAIR_H = hex_rgba("#464e66")
    HAIR_M = hex_rgba("#1f222e")
    HAIR_S = hex_rgba("#0f1018")

    COAT_H = hex_rgba("#385d94")
    COAT_M = hex_rgba("#203a68")
    COAT_S = hex_rgba("#122242")

    CAPE_H = hex_rgba("#d82f4c")
    CAPE_M = hex_rgba("#9c1832")
    CAPE_S = hex_rgba("#5c0d1e")

    GOLD_H = hex_rgba("#ffec90")
    GOLD_M = hex_rgba("#d4962c")
    GOLD_S = hex_rgba("#8a5816")

    WHITE_H = hex_rgba("#ffffff")
    WHITE_M = hex_rgba("#d8dbe6")

    PANT_M = hex_rgba("#242a3a")
    PANT_H = hex_rgba("#3b445c")

    BOOT_H = hex_rgba("#52586a")
    BOOT_M = hex_rgba("#242632")
    BOOT_S = hex_rgba("#12121a")

    EYE_W  = hex_rgba("#fffaf4")
    EYE_D  = hex_rgba("#16141c")

    # Pose offsets
    lean_x = 0
    bob = 0
    if frame == 2:
        lean_x = 2
        bob = 2
    elif frame == 3:
        lean_x = -2
        bob = 1

    # --- 1. SWEEPING CRIMSON SILK CAPE (behind body) ---
    if frame in (0, 1):
        c.poly([(11, 17), (16, 17), (14, 41), (4, 39), (6, 24)], CAPE_M)
        c.line(8, 20, 6, 38, CAPE_H, 2)
        c.line(12, 22, 11, 40, CAPE_S, 2)
    elif frame == 2:
        # Dramatic cape streaming horizontally behind lunge!
        c.poly([(13, 18), (18, 19), (12, 34), (3, 31), (4, 21)], CAPE_M)
        c.line(12, 19, 4, 25, CAPE_H, 2)
        c.line(13, 24, 5, 31, CAPE_S, 2)
    elif frame == 3:
        # Cape billowing wildly upward in flustered recoil!
        c.poly([(10, 17), (15, 18), (11, 39), (3, 36), (4, 18)], CAPE_M)
        c.line(6, 19, 4, 34, CAPE_H, 2)
        c.line(11, 22, 10, 37, CAPE_S, 2)

    # --- 2. LEGS & POLISHED TALL BOOTS (feet grounded cleanly at y=46, centered near x=16) ---
    def draw_polish_boot(bx: int, by: int, w: int = 4) -> None:
        c.rect(bx, by, w, 2, GOLD_M)       # gold top boot trim
        c.rect(bx, by + 2, w, 6, BOOT_M)
        c.vline(bx + w - 1, by + 2, by + 7, BOOT_H)
        c.vline(bx, by + 2, by + 7, BOOT_S)
        c.rect(bx, by + 8, w + 2, 2, BOOT_M)
        c.hline(bx + 1, bx + w + 1, by + 8, BOOT_H)
        c.hline(bx, bx + w + 1, by + 9, BOOT_S)

    if frame in (0, 1):
        c.rect(12, 30, 4, 8, PANT_M)
        c.vline(15, 30, 37, PANT_H)
        draw_polish_boot(11, 37, 4)
        c.rect(17, 30, 4, 8, PANT_M)
        c.vline(20, 30, 37, PANT_H)
        draw_polish_boot(17, 37, 4)
    elif frame == 2:
        # Wide dramatic fencing lunge! (boots centered ~16.5, grounded at y=46)
        c.poly([(13, 30), (17, 30), (11, 38), (7, 38)], PANT_M)
        draw_polish_boot(7, 37, 4)
        c.poly([(17, 30), (21, 30), (25, 38), (21, 38)], PANT_M)
        c.line(20, 31, 24, 38, PANT_H)
        draw_polish_boot(21, 37, 4)
    elif frame == 3:
        # Flustered recoil! Upper body leans back while boots stay centered near x=16 & grounded at y=46
        c.poly([(11, 30), (15, 30), (14, 38), (10, 38)], PANT_M)
        c.line(14, 31, 13, 38, PANT_H)
        draw_polish_boot(10, 37, 4)
        c.poly([(15, 30), (19, 30), (21, 38), (17, 38)], PANT_M)
        c.line(18, 31, 20, 38, PANT_H)
        draw_polish_boot(17, 37, 4)

    # --- 3. NAVY CAPTAIN COAT WITH GOLD EPAULETS & CRIMSON SASH ---
    cx = 16 + lean_x
    ty = 17 + bob
    # Broad pompous chest & flared captain coat tails
    c.poly([(cx - 6, ty), (cx + 5, ty), (cx + 6, ty + 15), (cx - 6, ty + 15)], COAT_M)
    c.vline(cx - 5, ty + 1, ty + 14, COAT_S)
    c.vline(cx + 4, ty + 1, ty + 14, COAT_H)
    c.vline(cx + 5, ty + 2, ty + 13, COAT_H)
    # Ruffled white cravat down center
    c.poly([(cx - 1, ty), (cx + 3, ty), (cx + 2, ty + 7), (cx, ty + 7)], WHITE_H)
    c.vline(cx, ty + 1, ty + 6, WHITE_M)
    # Gold coat trim & double-breasted brass buttons
    c.vline(cx - 2, ty + 1, ty + 14, GOLD_M)
    c.vline(cx + 3, ty + 1, ty + 14, GOLD_H)
    for by in (ty + 3, ty + 6, ty + 9):
        c.set(cx + 4, by, GOLD_H)
        c.set(cx - 3, by, GOLD_M)
    # Diagonal crimson silk baldric sash!
    c.line(cx - 5, ty + 1, cx + 4, ty + 10, CAPE_H, 2)
    c.line(cx - 5, ty + 2, cx + 3, ty + 10, CAPE_M, 1)
    # Belt & gold buckle
    c.hline(cx - 5, cx + 5, ty + 11, GOLD_S)
    c.rect(cx, ty + 10, 3, 2, GOLD_H)
    # Grand gold shoulder epaulets!
    c.rect(cx - 7, ty - 1, 4, 2, GOLD_H)
    c.hline(cx - 7, cx - 4, ty + 1, GOLD_M)
    c.rect(cx + 3, ty - 1, 4, 2, GOLD_H)
    c.hline(cx + 3, cx + 6, ty + 1, GOLD_M)

    # --- 4. ARMS (white ruffled cuffs + expressive poses) ---
    if frame == 0:
        # Front arm dramatically posed on chest/hip; back arm poised
        c.line(cx - 5, ty + 2, cx - 7, ty + 7, COAT_M, 2)
        c.line(cx - 7, ty + 7, cx - 3, ty + 10, COAT_H, 2)
        c.rect(cx - 3, ty + 9, 2, 2, WHITE_H)
        c.rect(cx - 1, ty + 9, 2, 2, SKIN_H)
        c.line(cx + 5, ty + 2, cx + 7, ty + 8, COAT_H, 2)
        c.rect(cx + 6, ty + 8, 2, 2, WHITE_H)
        c.rect(cx + 6, ty + 10, 2, 2, SKIN_M)
    elif frame == 1:
        # Talking: matches F0 cape/body/front-arm silhouette with subtle right-hand accent!
        c.line(cx - 5, ty + 2, cx - 7, ty + 7, COAT_M, 2)
        c.line(cx - 7, ty + 7, cx - 3, ty + 10, COAT_H, 2)
        c.rect(cx - 3, ty + 9, 2, 2, WHITE_H)
        c.rect(cx - 1, ty + 9, 2, 2, SKIN_H)
        c.line(cx + 5, ty + 2, cx + 7, ty + 7, COAT_H, 2)
        c.rect(cx + 7, ty + 7, 2, 2, WHITE_H)
        c.rect(cx + 8, ty + 8, 2, 2, SKIN_H)
    elif frame == 2:
        # Fencing lunge! Extended sword-hand centered cleanly at (28, 22), outline at x=30 (no x=31 clip!)
        c.line(cx + 4, ty + 2, 25, 22, COAT_H, 2)
        c.rect(25, 21, 2, 3, WHITE_H)
        c.vline(25, 21, 23, WHITE_M)
        c.rect(27, 21, 3, 3, SKIN_H)    # fist centered at (28, 22), rightmost body pixel x=29, outline x=30
        c.set(27, 23, SKIN_M)
        c.set(28, 23, SKIN_M)
        c.set(29, 23, SKIN_S)
        # Rear balance arm aloft
        c.line(cx - 5, ty + 1, cx - 10, ty - 3, COAT_M, 2)
        c.rect(cx - 11, ty - 4, 2, 2, WHITE_H)
        c.rect(cx - 12, ty - 5, 2, 2, SKIN_H)
    elif frame == 3:
        # Flustered recoil! Both hands thrown up in shock!
        c.line(cx + 4, ty + 1, cx + 9, ty - 4, COAT_H, 2)
        c.rect(cx + 9, ty - 5, 2, 2, WHITE_H)
        c.rect(cx + 10, ty - 6, 2, 2, SKIN_H)
        c.line(cx - 5, ty + 1, cx - 9, ty - 3, COAT_M, 2)
        c.rect(cx - 10, ty - 4, 2, 2, WHITE_H)
        c.rect(cx - 10, ty - 6, 2, 2, SKIN_H)

    # --- 5. HEAD, GLOSSY BLACK HAIR, CURLED MUSTACHE & GOATEE ---
    hy = 4 + bob
    hx = cx
    c.rect(hx - 1, hy + 11, 3, 2, SKIN_S)
    c.ellipse(hx + 0.5, hy + 7.2, 4.0, 4.5, SKIN_M)
    c.rect(hx - 1, hy + 4, 4, 6, SKIN_H)
    c.vline(hx - 3, hy + 6, hy + 9, SKIN_S)
    c.set(hx + 4, hy + 7, SKIN_H)  # proud aquiline nose

    # Eyes & thick black eyebrows
    c.set(hx, hy + 6, EYE_W)
    c.set(hx + 1, hy + 6, EYE_D)
    c.set(hx + 3, hy + 6, EYE_W)
    c.set(hx + 4, hy + 6, EYE_D)
    if frame == 3:
        # Wide shocked eyes & raised brows!
        c.hline(hx - 1, hx + 1, hy + 4, HAIR_S)
        c.hline(hx + 2, hx + 4, hy + 4, HAIR_S)
        c.rect(hx + 1, hy + 9, 3, 2, hex_rgba("#6b1b24"))  # gasped O-mouth
    else:
        c.hline(hx - 1, hx + 1, hy + 5, HAIR_S)
        c.hline(hx + 2, hx + 4, hy + 5, HAIR_S)
        if frame == 1:
            c.rect(hx + 1, hy + 9, 2, 2, hex_rgba("#6b1b24"))
            c.set(hx + 2, hy + 9, EYE_W)

    # Iconic curled black mustache & pointed goatee (cleanly integrated on lower face!)
    c.hline(hx, hx + 4, hy + 8, HAIR_S)
    c.set(hx - 1, hy + 7, HAIR_M)          # curled left tip
    c.set(hx + 5, hy + 7, HAIR_M)          # curled right tip!
    c.hline(hx + 1, hx + 3, hy + 10, HAIR_M)  # goatee
    c.set(hx + 2, hy + 11, HAIR_S)            # goatee point

    # Swept-back glossy black hair framing temple & ear (matching portrait_lorenzo!)
    hair = [
        "..hhMMMm..",
        ".hMMhMMm..",
        "hMmMMmmms.",
        "hMmM...ms.",
        "MmM.......",
        "Mm........",
        ".s........",
    ]
    hpal = {"h": HAIR_H, "M": HAIR_M, "m": HAIR_S, "s": HAIR_S}
    c.stamp_grid(hx - 5, hy + 1, hair, hpal)
    c.set(hx - 2, hy + 7, SKIN_M)  # ear peek

    c.add_outline(OUTLINE)
    return c.img


# =============================================================================
# PROP & CREATURE SPRITES (PARROT, HIBISCUS, SMUGGLER'S CHEST)
# =============================================================================

def draw_parrot_sheet() -> Image.Image:
    """
    Casanova the Macaw: 2 frames of 18x24 (total 36x24).
    Vibrant scarlet/gold/turquoise macaw on brass tavern ring perch (idle + wing-flap squawk).
    """
    pal = {
        "O": OUTLINE,
        "R": hex_rgba("#ff363c"),
        "r": hex_rgba("#c81828"),
        "d": hex_rgba("#7a0d1c"),
        "Y": hex_rgba("#ffe454"),
        "y": hex_rgba("#d89c22"),
        "T": hex_rgba("#38e4d8"),
        "t": hex_rgba("#1896a8"),
        "B": hex_rgba("#2458b8"),
        "W": hex_rgba("#fff6e8"),
        "K": hex_rgba("#2a222c"),
        "G": hex_rgba("#ffd868"),
        "g": hex_rgba("#9c6b24"),
        "k": hex_rgba("#5a4e58"),
    }

    frame0 = [
        "..................",
        "..................",
        "......RRRR........",
        ".....RRRRr........",
        "....RRWWKRyy......",
        "....RRWWWRyY......",
        ".....RRRRrk.......",
        ".....rRRRrr.......",
        "....rRRYYYYr......",
        "....rRYYYTTr......",
        "....dRRTTBBr......",
        "....dRrTBBd.......",
        ".....drBBd........",
        "....gGGGGGGg......",
        "....g.g..g.g......",
        "......dBBd........",
        "......rBBt........",
        "......rTBt........",
        "......rTBd........",
        ".......RTd........",
        ".......rBd........",
        "........d.........",
        "..................",
        "..................",
    ]

    frame1 = [
        "..................",
        "..................",
        "......RRRR........",
        ".....RRRRr........",
        "....RRWWKRyy......",
        "....RRWWWRkY......",
        ".....RRRRr.y......",
        "...RRrRRRrrTT.....",
        "..RRRYRRRYYTTT....",
        "..rRYYRYYYTBBT....",
        "...dRYRRTBBrd.....",
        "....dRrTBBd.......",
        ".....drBBd........",
        "....gGGGGGGg......",
        "....g.g..g.g......",
        "......dBBd........",
        "......rBBt........",
        ".......TBt........",
        ".......TBd........",
        ".......RTd........",
        "........Bd........",
        "........d.........",
        "..................",
        "..................",
    ]

    f0 = draw_grid_image(frame0, pal, auto_outline=True)
    f1 = draw_grid_image(frame1, pal, auto_outline=True)
    return combine_frames([f0, f1])


def draw_hibiscus_sprite() -> Image.Image:
    """
    Moonbloom Hibiscus: 18x18 glowing crimson-pink exotic tropical flower
    with emerald leaves and golden stamen.
    """
    pal = {
        "P": hex_rgba("#ff82b8"),
        "R": hex_rgba("#f02c6c"),
        "r": hex_rgba("#b8144c"),
        "d": hex_rgba("#6e0a32"),
        "Y": hex_rgba("#fff088"),
        "y": hex_rgba("#e5a428"),
        "G": hex_rgba("#48d876"),
        "g": hex_rgba("#1e984c"),
        "e": hex_rgba("#105832"),
    }
    grid = [
        "..................",
        "......PPP.........",
        ".....PPRRP........",
        "..PP.PRRRRP..PP...",
        ".PRRPRRddRRPRRP...",
        ".PRRRRRddRRRRRP...",
        "..rRRRddYddRRr....",
        "...rdRdYYYdRdr....",
        "....ddRYyYRdd.....",
        "..PPrrRddRrrPP....",
        ".PRRRRRddRRRRRP...",
        ".rRRRRrGGrRRRRr...",
        "..rrGGgGGgGGrr....",
        "...gGGg..gGGg.....",
        "..eGGg....gGGe....",
        "..ee........ee....",
        "..................",
        "..................",
    ]
    c = PixelCanvas(18, 18)
    c.stamp_grid(0, 0, grid, pal)
    c.add_outline(OUTLINE)
    # Soft moonlit blossom shimmer
    c.set(8, 7, hex_rgba("#ffffd0"))
    c.set(9, 6, hex_rgba("#ffe47a"))
    return c.img


def draw_chest_sheet() -> Image.Image:
    """
    Smuggler's Chest: 2 frames of 36x28 (total 72x28).
      Frame 0: Ornate brass-bound locked wooden smuggler's chest
      Frame 1: Open chest glowing with parchment charter & golden light!
    """
    WOOD_H = hex_rgba("#9c6238")
    WOOD_M = hex_rgba("#704222")
    WOOD_S = hex_rgba("#442412")
    WOOD_D = hex_rgba("#29140a")

    BRASS_H = hex_rgba("#ffea90")
    BRASS_M = hex_rgba("#d89830")
    BRASS_S = hex_rgba("#8c5818")

    PARCH_H = hex_rgba("#fff4d6")
    PARCH_M = hex_rgba("#dec292")
    SEAL_R  = hex_rgba("#d82442")

    # Frame 0: Closed locked chest
    c0 = PixelCanvas(36, 28)
    # Rounded vaulted lid
    c0.rect(5, 7, 26, 7, WOOD_M)
    c0.hline(6, 29, 6, WOOD_H)
    c0.hline(5, 30, 7, WOOD_H)
    c0.hline(5, 30, 10, WOOD_S)
    c0.hline(5, 30, 13, WOOD_D)
    # Chest lower box
    c0.rect(5, 14, 26, 12, WOOD_M)
    c0.hline(5, 30, 18, WOOD_S)
    c0.hline(5, 30, 22, WOOD_S)
    c0.vline(5, 14, 25, WOOD_S)
    c0.vline(30, 14, 25, WOOD_S)
    c0.hline(5, 30, 25, WOOD_D)

    # Ornate vertical & horizontal brass bands
    for bx in (7, 13, 22, 28):
        c0.vline(bx, 6, 25, BRASS_M)
        c0.vline(bx + 1, 6, 25, BRASS_S)
        c0.set(bx, 7, BRASS_H)
        c0.set(bx, 15, BRASS_H)
        c0.set(bx, 23, BRASS_H)
    c0.hline(5, 30, 13, BRASS_M)
    c0.hline(6, 29, 12, BRASS_H)
    c0.hline(5, 30, 24, BRASS_S)
    # Corner rivets
    for rx in (6, 29):
        for ry in (8, 15, 23):
            c0.set(rx, ry, BRASS_H)

    # Heavy ornate brass lockplate & keyhole in center
    c0.rect(15, 11, 6, 7, BRASS_M)
    c0.hline(15, 20, 11, BRASS_H)
    c0.vline(15, 11, 17, BRASS_H)
    c0.vline(20, 11, 17, BRASS_S)
    c0.hline(15, 20, 17, BRASS_S)
    c0.rect(17, 13, 2, 2, OUTLINE)
    c0.vline(17, 15, 16, OUTLINE)
    c0.add_outline(OUTLINE)

    # Frame 1: Open chest overflowing with golden light & Crimson Charter parchment!
    c1 = PixelCanvas(36, 28)
    # Open raised lid at back
    c1.rect(5, 2, 26, 8, WOOD_S)
    c1.hline(6, 29, 2, WOOD_H)
    c1.hline(5, 30, 3, WOOD_M)
    c1.rect(7, 4, 22, 5, WOOD_D)  # dark interior of open lid
    for bx in (7, 13, 22, 28):
        c1.vline(bx, 2, 9, BRASS_M)
        c1.set(bx, 2, BRASS_H)
    c1.hline(5, 30, 9, BRASS_M)

    # Interior golden treasure glow & rolled parchment charter!
    c1.rect(6, 10, 24, 5, hex_rgba("#ffdf78"))
    c1.rect(8, 10, 20, 3, hex_rgba("#fff6c4"))
    # Rolled parchment scroll peeking out with crimson wax seal
    c1.rect(12, 8, 12, 4, PARCH_H)
    c1.hline(12, 23, 11, PARCH_M)
    c1.rect(17, 9, 2, 3, SEAL_R)
    # Gold coins glint
    c1.set(9, 12, BRASS_H)
    c1.set(10, 13, BRASS_M)
    c1.set(25, 12, BRASS_H)
    c1.set(26, 13, BRASS_M)

    # Chest lower box
    c1.rect(5, 14, 26, 12, WOOD_M)
    c1.hline(5, 30, 18, WOOD_S)
    c1.hline(5, 30, 22, WOOD_S)
    c1.hline(5, 30, 25, WOOD_D)
    for bx in (7, 13, 22, 28):
        c1.vline(bx, 14, 25, BRASS_M)
        c1.vline(bx + 1, 14, 25, BRASS_S)
        c1.set(bx, 15, BRASS_H)
    c1.hline(5, 30, 14, BRASS_H)
    c1.rect(15, 14, 6, 4, BRASS_M)
    c1.hline(15, 20, 14, BRASS_H)
    c1.rect(17, 15, 2, 2, OUTLINE)

    c1.add_outline(OUTLINE)

    # Soft radiant golden light beams rising from opened chest (after outline)
    for y in range(2, 12):
        alpha = max(25, 145 - (12 - y) * 12)
        for x in range(10, 26):
            if c1.get(x, y)[3] == 0:
                c1.set(x, y, (255, 226, 120, alpha))
    c1.set(11, 5, (255, 252, 210, 230))
    c1.set(24, 4, (255, 252, 210, 230))
    c1.set(18, 3, (255, 255, 230, 240))

    return combine_frames([c0.img, c1.img])


# =============================================================================
# HAND-CRAFTED 16x16 INVENTORY ITEM ICONS (1px #140a1e OUTLINE + SHINE)
# =============================================================================

def build_inventory_icons() -> Dict[str, Image.Image]:
    """All 10 16x16 pixel-art inventory item icons."""
    icons: Dict[str, Image.Image] = {}

    # 1. Brass Mug (gleaming empty brass tavern tankard)
    icons["icon_mug.vimg"] = draw_grid_image(
        [
            "................",
            "....HHHHHHHH....",
            "...HddddddddM...",
            "...HMGGGGGGSM...",
            "...HMWGGGGGSMHH.",
            "...HMWGGGGGGS..H",
            "...HMWGGGGGSM..M",
            "...HMWGGGGGSM..M",
            "...HMWGGGGGGS..M",
            "...HMWGGGGGSMHH.",
            "...HMWGGGGGSM...",
            "...HMGGGGGGSM...",
            "...HMMMMMMMMM...",
            "....SSSSSSSS....",
            "................",
            "................",
        ],
        {
            "W": hex_rgba("#fff9d8"),
            "H": hex_rgba("#ffdf7a"),
            "G": hex_rgba("#d89a30"),
            "M": hex_rgba("#a86c1c"),
            "S": hex_rgba("#6c3e10"),
            "d": hex_rgba("#3a2010"),
        },
        auto_outline=True,
    )

    # 2. Spiced Amber Grog (brass mug overflowing with glowing amber spiced grog & foam)
    icons["icon_grog.vimg"] = draw_grid_image(
        [
            ".....WW..WW.....",
            "....WFFWWFFW....",
            "...WFFAAAAFFW...",
            "...HAAWWWWAAH...",
            "...HMWGGGGFSHHH.",
            "...HMWGGGGFGS..H",
            "...HMWGGGGGSM..M",
            "...HMWGGGGFGM..M",
            "...HMWGGGGGGS..M",
            "...HMWGGGGGSMHH.",
            "...HMWGGGGGSM...",
            "...HMGGGGGGSM...",
            "...HMMMMMMMMM...",
            "....SSSSSSSS....",
            "................",
            "................",
        ],
        {
            "W": hex_rgba("#fffdf4"),
            "F": hex_rgba("#ffe4b8"),
            "A": hex_rgba("#ff9e2c"),
            "H": hex_rgba("#ffdf7a"),
            "G": hex_rgba("#d89a30"),
            "M": hex_rgba("#a86c1c"),
            "S": hex_rgba("#6c3e10"),
        },
        auto_outline=True,
    )

    # 3. Moonbloom Hibiscus (radiant crimson-pink hibiscus flower)
    icons["icon_hibiscus.vimg"] = draw_grid_image(
        [
            "................",
            ".....PPP........",
            "....PRRRP..PP...",
            "..PPRRddRPRRRP..",
            ".PRRRdddRRRRRP..",
            ".PRRRdYYdRRRRr..",
            "..rRRdWYdRRrr...",
            "...ddRYyRdd.....",
            "..PPrRddRrPP....",
            ".PRRRRddRRRRP...",
            ".rRRRRgGgRRRr...",
            "..rrGGgGgGrr....",
            "...gGG...GGg....",
            "...ee.....ee....",
            "................",
            "................",
        ],
        {
            "P": hex_rgba("#ff8ac0"),
            "R": hex_rgba("#f02c6c"),
            "r": hex_rgba("#b01248"),
            "d": hex_rgba("#6a0a30"),
            "W": hex_rgba("#ffffdc"),
            "Y": hex_rgba("#ffe868"),
            "y": hex_rgba("#d89422"),
            "G": hex_rgba("#4ad878"),
            "g": hex_rgba("#1c9048"),
            "e": hex_rgba("#10542c"),
        },
        auto_outline=True,
    )

    # 4. Cinnamon Oil (curved glass vial of glowing amber-red cinnamon oil with cork)
    icons["icon_oil.vimg"] = draw_grid_image(
        [
            "................",
            "......CCc.......",
            "......CCc.......",
            ".....BGGGB......",
            "......BGB.......",
            ".....BGWGB......",
            "....BGWLLGB.....",
            "...BGWLLLLGB....",
            "...BGWLAALGB....",
            "...BGLAAAAGB....",
            "...BGLARRAGB....",
            "...BGARRRAGB....",
            "....BDRRRDB.....",
            ".....BBBBB......",
            "................",
            "................",
        ],
        {
            "C": hex_rgba("#d8a060"),
            "c": hex_rgba("#8e5a2c"),
            "B": hex_rgba("#88c4dc"),
            "G": hex_rgba("#cdeeff"),
            "W": hex_rgba("#ffffff"),
            "L": hex_rgba("#ffbe48"),
            "A": hex_rgba("#f06c20"),
            "R": hex_rgba("#c4281c"),
            "D": hex_rgba("#7a1414"),
        },
        auto_outline=True,
    )

    # 5. Velvet Elixir (ornate heart-shaped glowing rose-gold & violet potion bottle!)
    icons["icon_elixir.vimg"] = draw_grid_image(
        [
            "................",
            "......HHH.......",
            ".......H........",
            ".....GGGGG......",
            "......GGG.......",
            "...PPPGGGPPP....",
            "..PWWPPPPPVVP...",
            "..PWWRRRRVVVP...",
            "..PPRRRRRVVVP...",
            "...PRRRRMMVP....",
            "....PRRMMVP.....",
            ".....PMMVP......",
            "......MVP.......",
            ".......V........",
            "................",
            "................",
        ],
        {
            "H": hex_rgba("#ffea8c"),
            "G": hex_rgba("#d89832"),
            "W": hex_rgba("#ffffff"),
            "P": hex_rgba("#ffa4d4"),
            "R": hex_rgba("#ff3e8a"),
            "V": hex_rgba("#c43ce0"),
            "M": hex_rgba("#7e1ea8"),
        },
        auto_outline=True,
    )

    # 6. Silver Hand Mirror (vintage oval silver hand mirror with gleam)
    icons["icon_mirror.vimg"] = draw_grid_image(
        [
            "................",
            ".....SSSSS......",
            "....SWWWWWS.....",
            "...SWWCCBBSS....",
            "...SWCWCBBBS....",
            "...SWCCBBBBS....",
            "...SWCBBBDBS....",
            "...SSBBBBDBS....",
            "....SSBBBSS.....",
            ".....SSMSS......",
            "......SMS.......",
            "......SMS.......",
            "......SMS.......",
            ".....SSMSS......",
            "......MMM.......",
            "................",
        ],
        {
            "W": hex_rgba("#ffffff"),
            "S": hex_rgba("#d4e0f0"),
            "M": hex_rgba("#7c8ca8"),
            "C": hex_rgba("#c8f4ff"),
            "B": hex_rgba("#72b4dc"),
            "D": hex_rgba("#4678a8"),
        },
        auto_outline=True,
    )

    # 7. Rusty Skeleton Key (orange-brown crusty rusted skeleton key)
    icons["icon_key.vimg"] = draw_grid_image(
        [
            "................",
            "................",
            ".........RRR....",
            "........RKKKR...",
            "........RK.KR...",
            "........RKKKR...",
            ".......RKRKK....",
            "......RKR.......",
            ".....RKR........",
            "....RKR.........",
            "...RKR..........",
            "..RKRKK.........",
            "..RK..K.........",
            "..RKKK..........",
            "................",
            "................",
        ],
        {
            "R": hex_rgba("#d46a34"),
            "K": hex_rgba("#8c3e1c"),
        },
        auto_outline=True,
    )

    # 8. Oiled Skeleton Key (gleaming golden-sheen oiled skeleton key with sparkle!)
    icons["icon_oiled_key.vimg"] = draw_grid_image(
        [
            "..........W.....",
            ".........WWW....",
            ".........HHH....",
            "........HGGGH...",
            "........HG.GH...",
            "........HGGGH...",
            ".......HGHGG....",
            "......HGH.......",
            "..W..HGH........",
            ".WWWHGH.........",
            "..WHGH..........",
            "..HGHGG.........",
            "..HG..G.........",
            "..HGGG..........",
            "................",
            "................",
        ],
        {
            "W": hex_rgba("#ffffe8"),
            "H": hex_rgba("#ffea82"),
            "G": hex_rgba("#d89828"),
        },
        auto_outline=True,
    )

    # 9. Lorenzo's Signet Ring (heavy ornate gold signet ring with gleaming ruby)
    icons["icon_ring.vimg"] = draw_grid_image(
        [
            "................",
            ".....HHHHH......",
            "....HWRRRGH.....",
            "....HRRRRGH.....",
            "....HHRRRGH.....",
            "...HGGHHHGGH....",
            "..HGH.....HGH...",
            "..HG.......GM...",
            "..HG.......GM...",
            "..HG.......GM...",
            "..HGM.....MGM...",
            "...GGM...MGG....",
            "....GGMMMGG.....",
            ".....MMMMM......",
            "................",
            "................",
        ],
        {
            "W": hex_rgba("#ffd8e8"),
            "R": hex_rgba("#e81c44"),
            "H": hex_rgba("#fff096"),
            "G": hex_rgba("#e0a230"),
            "M": hex_rgba("#9a6018"),
        },
        auto_outline=True,
    )

    # 10. Crimson Charter (rolled cream parchment ship charter tied with crimson wax seal)
    icons["icon_charter.vimg"] = draw_grid_image(
        [
            "................",
            ".......PPPP.....",
            "......PWWPPP....",
            ".....PWWPPPPP...",
            "....PWWPPllPP...",
            "....PWWPPPPP....",
            "...PWWPPRRPP....",
            "...PWWPRRRPP....",
            "..PWWPPRRPPP....",
            "..PWWPPllPP.....",
            ".PWWPPPPPP......",
            ".PWWPPPPP.......",
            "..PPPPP.........",
            "...SSS..........",
            "................",
            "................",
        ],
        {
            "W": hex_rgba("#fffdf4"),
            "P": hex_rgba("#edd6aa"),
            "S": hex_rgba("#b89664"),
            "l": hex_rgba("#9c784c"),
            "R": hex_rgba("#df2042"),
        },
        auto_outline=True,
    )

    return icons


def bake_sprites_and_icons() -> List[Tuple[Path, int, int, int]]:
    results: List[Tuple[Path, int, int, int]] = []

    sprites: List[Tuple[str, Image.Image, int, int]] = [
        ("spr_julian.vimg",   combine_frames([draw_julian_frame(i) for i in range(7)]),   196, 48),
        ("spr_scarlett.vimg", combine_frames([draw_scarlett_frame(i) for i in range(3)]),  84, 48),
        ("spr_isolde.vimg",   combine_frames([draw_isolde_frame(i) for i in range(3)]),    84, 48),
        ("spr_lorenzo.vimg",  combine_frames([draw_lorenzo_frame(i) for i in range(4)]),  128, 48),
        ("spr_parrot.vimg",   draw_parrot_sheet(),                                         36, 24),
        ("spr_hibiscus.vimg", draw_hibiscus_sprite(),                                      18, 18),
        ("spr_chest.vimg",    draw_chest_sheet(),                                          72, 28),
    ]

    for fname, img, ew, eh in sprites:
        assert img.size == (ew, eh), f"{fname}: expected {ew}x{eh}, got {img.size}"
        out_path = ROMFS_DIR / fname
        sz = save_vimg(img, out_path)
        verify_vimg(out_path, ew, eh)
        results.append((out_path, ew, eh, sz))

    for fname, img in build_inventory_icons().items():
        assert img.size == (16, 16), f"{fname}: expected 16x16, got {img.size}"
        out_path = ROMFS_DIR / fname
        sz = save_vimg(img, out_path)
        verify_vimg(out_path, 16, 16)
        results.append((out_path, 16, 16, sz))

    return results


def main() -> int:
    ROMFS_DIR.mkdir(parents=True, exist_ok=True)
    sync_raw_art()

    all_results: List[Tuple[Path, int, int, int]] = []
    all_results.extend(bake_backgrounds_and_portraits())
    all_results.extend(bake_sprites_and_icons())

    print(f"Baked {len(all_results)} assets successfully:")
    total_bytes = 0
    for path, w, h, sz in all_results:
        rel = path.relative_to(ROOT)
        total_bytes += sz
        print(f"  {str(rel):32s} {w:4d}x{h:<4d}  {sz:8d} bytes")
    print(f"Total baked size: {total_bytes:,} bytes ({total_bytes / 1024.0:.1f} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
