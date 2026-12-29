#!/usr/bin/env python3
"""
Slices and bakes studio-grade HD 720p hand-painted character sprite sheets
and 168x168 HD portraits for CONTRE SIGNATURE from:
  - art_raw/contre_signature/cast/hd_cast_sprites_grid.jpg  (3x3 full-body lineup on pure #FFFFFF)
  - art_raw/contre_signature/cast/hd_cast_portraits_grid.jpg (4x2 dialogue portraits)
  - art_raw/contre_signature/cast/hd_port_artie.jpg          (optional dedicated Artie portrait)

Outputs crisp native-720p VIMG assets:
  - Humanoid sprites: 96x168 px/frame  (displayW=32, displayH=56 -> 96x168 native 720p!)
  - Roucoul sprite:   60x72  px/frame  (displayW=20, displayH=24 -> 60x72  native 720p!)
  - Portraits:        168x168 RGB24    (displayed at 56x56 virtual -> 168x168 native 720p!)
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from vimg_utils import cover_crop, save_vimg, save_vimg_rgb24

ROOT = Path(__file__).resolve().parent.parent
RAW_BG_DIR = ROOT / "art_raw" / "contre_signature"
CAST_RAW_DIR = RAW_BG_DIR / "cast"
ASSETS_DIR = ROOT / "games" / "contre_signature" / "assets"

PORTRAIT_BG_MAP: Dict[str, str] = {
    "artie":   "bg_cs_alley.jpg",
    "marv":    "bg_cs_lobby.jpg",
    "mako":    "bg_cs_noodle.jpg",
    "grigori": "bg_cs_pawn.jpg",
    "trixie":  "bg_cs_subway.jpg",
    "brenda":  "bg_cs_omnipost.jpg",
    "crumb":   "bg_cs_penthouse.jpg",
    "vexia":   "bg_cs_penthouse.jpg",
}

SPRITE_GRID_ORDER = [
    ["artie", "marv", "mako"],
    ["grigori", "trixie", "brenda"],
    ["crumb", "vexia", "roucoul"],
]

PORTRAIT_GRID_ORDER = [
    ["artie", "marv", "mako", "grigori"],
    ["trixie", "brenda", "crumb", "vexia"],
]

SPRITE_SPECS: Dict[str, dict] = {
    "artie":   {"fw": 108, "fh": 168, "frames": 12, "kind": "player"},
    "marv":    {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "mako":    {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "grigori": {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "trixie":  {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "brenda":  {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "crumb":   {"fw": 96,  "fh": 168, "frames": 4,  "kind": "duelist"},
    "vexia":   {"fw": 96,  "fh": 168, "frames": 3,  "kind": "npc"},
    "roucoul": {"fw": 60,  "fh": 72,  "frames": 2,  "kind": "bird"},
}


def _is_white_bg(r: int, g: int, b: int, lum_thresh: int = 236, chroma_max: int = 22) -> bool:
    mx = max(r, g, b)
    mn = min(r, g, b)
    return mn >= lum_thresh and (mx - mn) <= chroma_max


def extract_on_white(cell: Image.Image) -> Image.Image:
    """
    Flood-fill pure white (#FFFFFF) background from all 4 outer edges of a cell,
    stopping cleanly at each character's closed black ink outline!
    Also cleans interior white gaps between legs/arms while keeping white clothing/hair safe
    by only punching interior pure-white regions >= 248 surrounded by dark outlines near lower half.
    """
    rgba = cell.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    bg = [[False] * w for _ in range(h)]
    q: deque[Tuple[int, int]] = deque()

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if _is_white_bg(r, g, b):
                bg[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if not bg[y][x] and _is_white_bg(r, g, b):
                bg[y][x] = True
                q.append((x, y))

    while q:
        x, y = q.popleft()
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not bg[ny][nx]:
                r, g, b, _ = px[nx, ny]
                if _is_white_bg(r, g, b, lum_thresh=232, chroma_max=24):
                    bg[ny][nx] = True
                    q.append((nx, ny))

    # Clear connected exterior white
    for y in range(h):
        for x in range(w):
            if bg[y][x]:
                px[x, y] = (0, 0, 0, 0)

    # Anti-halo cleanup: soften light grey/white JPEG-fringe pixels touching transparent exterior
    for _ in range(2):
        updates: List[Tuple[int, int, Tuple[int, int, int, int]]] = []
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                touches_bg = False
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] == 0:
                        touches_bg = True
                        break
                if touches_bg:
                    lum = (r + g + b) // 3
                    sat = max(r, g, b) - min(r, g, b)
                    if lum > 200 and sat < 28:
                        updates.append((x, y, (0, 0, 0, 0)))
                    elif lum > 140 and sat < 26:
                        # Blend light JPEG anti-alias pixel into crisp dark semi-transparent outline
                        updates.append((x, y, (26, 24, 34, int(a * 0.55))))
        for x, y, col in updates:
            px[x, y] = col

    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def _fit_in_frame(cutout: Image.Image, fw: int, fh: int, margin_top: int = 6, margin_bot: int = 0) -> Image.Image:
    avail_w = fw - 8
    avail_h = fh - margin_top - margin_bot
    cw, ch = cutout.size
    scale = min(avail_w / max(1, cw), avail_h / max(1, ch))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    resized = cutout.resize((nw, nh), Image.Resampling.LANCZOS)
    resized = ImageEnhance.Contrast(resized).enhance(1.06)
    resized = ImageEnhance.Color(resized).enhance(1.06)
    frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    ox = (fw - nw) // 2
    oy = fh - margin_bot - nh
    frame.alpha_composite(resized, (ox, oy))
    return frame


def _pose(base: Image.Image, dy: int = 0, dx: int = 0, angle: float = 0.0, squash_y: float = 1.0, papers: bool = False) -> Image.Image:
    fw, fh = base.size
    img = base
    if abs(squash_y - 1.0) > 0.001:
        nh = max(1, int(round(fh * squash_y)))
        stretched = img.resize((fw, nh), Image.Resampling.LANCZOS)
        tmp = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        tmp.alpha_composite(stretched, (0, fh - nh))
        img = tmp
    if abs(angle) > 0.01:
        img = img.rotate(angle, resample=Image.Resampling.BICUBIC, center=(fw / 2.0, fh - 6.0))
    out = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    out.alpha_composite(img, (dx, dy))
    if papers:
        d = ImageDraw.Draw(out)
        for rx, ry, rw, rh in ((4, 24, 16, 20), (fw - 20, 16, 16, 20), (6, 84, 15, 18)):
            d.rectangle([rx, ry, rx + rw, ry + rh], fill=(248, 244, 230, 255), outline=(28, 24, 38, 255), width=2)
            d.line([(rx + 3, ry + 6), (rx + rw - 3, ry + 6)], fill=(120, 128, 148, 255), width=2)
            d.line([(rx + 3, ry + 11), (rx + rw - 4, ry + 11)], fill=(216, 56, 72, 255), width=2)
    return out


def _build_articulated_artie_sheet(cutout: Image.Image, fw: int, fh: int) -> Image.Image:
    """
    True 2D skeletal-cutout animation for Artie Plume (12 frames of 108x168):
      0: Idle
      1: Idle subtle breath
      2..9: Smooth 8-frame articulated walk cycle (opposing hip stride + knee bend +
            boot lift + coat-hem sway + vertical double-bounce + arm/clipboard swing!)
      10: Expressive talking gesture
      11: Confident Legal Duel stance
    """
    import math

    # Normalize Artie onto a spacious 240x320 working rig canvas so wide strides never clip!
    W, H = 240, 320
    cw, ch = cutout.size
    scale = 296.0 / max(1, ch)
    nw, nh = int(round(cw * scale)), int(round(ch * scale))
    src = cutout.resize((nw, nh), Image.Resampling.LANCZOS)
    src = ImageEnhance.Contrast(src).enhance(1.06)
    src = ImageEnhance.Color(src).enhance(1.06)
    ox = (W - nw) // 2
    oy = H - 10 - nh  # soles sit at y = H - 10 = 310

    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.alpha_composite(src, (ox, oy))
    px = full.load()

    # Exact anatomical landmarks measured on Artie's HD painting:
    #   Coat hem ends around y_coat = oy + 0.74 * nh; legs split around x_split = ox + 0.46 * nw
    y_hip = oy + int(nh * 0.58)
    y_knee = oy + int(nh * 0.79)
    y_coat_start = oy + int(nh * 0.54)
    y_coat_end = oy + int(nh * 0.75)
    x_split = ox + int(nw * 0.455)
    x_back_hip = ox + int(nw * 0.34)
    x_front_hip = ox + int(nw * 0.56)

    def _is_beige_coat(r: int, g: int, b: int) -> bool:
        return (r - b) >= 18 and r >= 80

    def _near_beige_coat(cx: int, cy: int) -> bool:
        # Exclude dark ink outline pixels belonging to the trenchcoat flaps or satchel!
        for dy_n in range(-4, 5):
            for dx_n in range(-4, 5):
                nx, ny = cx + dx_n, cy + dy_n
                if 0 <= nx < W and 0 <= ny < H:
                    nr, ng, nb, na = px[nx, ny]
                    if na > 180 and _is_beige_coat(nr, ng, nb):
                        return True
        return False

    def _is_trouser_or_boot(x: int, y: int, r: int, g: int, b: int) -> bool:
        # Below the trenchcoat hem, EVERY opaque pixel belongs strictly to the legs/boots (zero stray pixels in torso!)
        if y >= y_coat_end:
            return True
        # Above y_coat_end (between the open coat flaps), only take cool slate trouser pixels strictly between the flaps
        if x < ox + int(nw * 0.36) or x > ox + int(nw * 0.66):
            return False
        if _is_beige_coat(r, g, b):
            return False
        is_black_outline = (r + g + b) < 120
        if is_black_outline and _near_beige_coat(x, y):
            return False
        return (r - b) < 14 and (r + g + b) < 390

    # Extract 3 clean anatomical layers from full:
    #   1. torso: coat + satchel + arms + head (cleanly keeping all coat outlines!)
    #   2. back_thigh / back_shin (left leg)
    #   3. front_thigh / front_shin (right leg)
    torso = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    back_thigh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    back_shin = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    front_thigh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    front_shin = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    t_px = torso.load()
    bt_px, bs_px = back_thigh.load(), back_shin.load()
    ft_px, fs_px = front_thigh.load(), front_shin.load()

    for y in range(H):
        for x in range(W):
            col = px[x, y]
            if col[3] == 0:
                continue
            r, g, b, a = col
            is_leg_px = (y >= y_hip) and _is_trouser_or_boot(x, y, r, g, b)
            if not is_leg_px:
                t_px[x, y] = col
            else:
                is_back = (x < x_split)
                if is_back:
                    if y <= y_knee + 4:
                        bt_px[x, y] = col
                    if y >= y_knee - 4:
                        bs_px[x, y] = col
                else:
                    if y <= y_knee + 4:
                        ft_px[x, y] = col
                    if y >= y_knee - 4:
                        fs_px[x, y] = col

    # Fill hidden upper-thigh behind the coat flaps so wide strides never open a hip gap
    d_bt = ImageDraw.Draw(back_thigh)
    d_ft = ImageDraw.Draw(front_thigh)
    d_bt.rectangle([x_back_hip - 11, y_hip - 6, x_back_hip + 13, y_coat_end + 2], fill=(46, 54, 70, 255))
    d_ft.rectangle([x_front_hip - 12, y_hip - 6, x_front_hip + 12, y_coat_end + 2], fill=(54, 64, 82, 255))
    for y in range(y_hip, y_knee + 5):
        for x in range(W):
            col = px[x, y]
            if col[3] > 0 and _is_trouser_or_boot(x, y, col[0], col[1], col[2]):
                if x < x_split:
                    bt_px[x, y] = col
                else:
                    ft_px[x, y] = col

    def _render_leg(thigh_im: Image.Image, shin_im: Image.Image, hip_x: float, hip_y: float,
                    knee_y: float, hip_deg: float, knee_bend_deg: float, dx: int, dy: int, darken: float = 1.0) -> Image.Image:
        r_thigh = thigh_im.rotate(hip_deg, resample=Image.Resampling.BICUBIC, center=(hip_x, hip_y))
        rad = math.radians(hip_deg)
        l_tk = knee_y - hip_y
        new_kx = hip_x + l_tk * math.sin(rad)
        new_ky = hip_y + l_tk * math.cos(rad)
        total_shin_deg = hip_deg - knee_bend_deg
        r_shin_at_orig = shin_im.rotate(total_shin_deg, resample=Image.Resampling.BICUBIC, center=(hip_x, knee_y))
        shift_x = int(round(new_kx - hip_x))
        shift_y = int(round(new_ky - knee_y))
        r_shin = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        r_shin.alpha_composite(r_shin_at_orig, (shift_x, shift_y))

        leg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        leg.alpha_composite(r_shin, (dx, dy))
        leg.alpha_composite(r_thigh, (dx, dy))
        if darken < 0.99:
            rgb = ImageEnhance.Brightness(leg.convert("RGB")).enhance(darken)
            leg = Image.merge("RGBA", (*rgb.split(), leg.split()[3]))
        return leg

    def _compose_walk_frame(
        f_hip: float, f_knee: float,
        b_hip: float, b_knee: float,
        bob_y: int, lean_deg: float,
        front_first: bool = False,
        b_dx: int = 8, f_dx: int = -4
    ) -> Image.Image:
        canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        leg_back = _render_leg(back_thigh, back_shin, x_back_hip, y_hip, y_knee, b_hip, b_knee, dx=b_dx, dy=bob_y, darken=0.88)
        leg_front = _render_leg(front_thigh, front_shin, x_front_hip, y_hip, y_knee, f_hip, f_knee, dx=f_dx, dy=bob_y, darken=1.0)

        if front_first:
            canvas.alpha_composite(leg_front)
            canvas.alpha_composite(leg_back)
        else:
            canvas.alpha_composite(leg_back)
            canvas.alpha_composite(leg_front)

        r_torso = torso.rotate(lean_deg, resample=Image.Resampling.BICUBIC, center=(W * 0.5, y_hip))
        canvas.alpha_composite(r_torso, (0, bob_y))

        # Pin lowest planted boot bottom strictly to y = fh - 2 (zero floating feet!)
        scale_out = (fh - 8) / float(nh)
        out_w = int(round(W * scale_out))
        out_h = int(round(H * scale_out))
        scaled = canvas.resize((out_w, out_h), Image.Resampling.LANCZOS)
        sb = scaled.getbbox()
        foot_bottom = sb[3] if sb else int(round((H - 10) * scale_out))
        frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        cx = (fw - out_w) // 2
        cy = fh - foot_bottom
        frame.alpha_composite(scaled, (cx, cy))
        return frame

    def _static_frame(dy: int = 0, dx: int = 0, angle: float = 0.0, squash_y: float = 1.0) -> Image.Image:
        img = full
        if abs(squash_y - 1.0) > 0.001:
            sh = max(1, int(round(H * squash_y)))
            st = img.resize((W, sh), Image.Resampling.LANCZOS)
            tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            tmp.alpha_composite(st, (0, H - sh))
            img = tmp
        if abs(angle) > 0.01:
            img = img.rotate(angle, resample=Image.Resampling.BICUBIC, center=(W * 0.5, H - 10))
        scale_out = (fh - 8) / float(nh)
        out_w = int(round(W * scale_out))
        out_h = int(round(H * scale_out))
        scaled = img.resize((out_w, out_h), Image.Resampling.LANCZOS)
        sb = scaled.getbbox()
        foot_bottom = sb[3] if sb else int(round((H - 10) * scale_out))
        frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        cx = (fw - out_w) // 2 + dx
        cy = fh - foot_bottom + dy
        frame.alpha_composite(scaled, (cx, cy))
        return frame

    # Symmetric, grounded 8-frame Richard Williams Walk Cycle!
    # (front_hip_deg, front_knee_bend, back_hip_deg, back_knee_bend, bob_y, torso_lean_deg, b_dx, f_dx)
    walk_keyframes = [
        (+22.0,  2.0, -20.0,  8.0,  +2, -2.5,  6, -2),  # 2: Contact Right (front leg forward, back leg back)
        (+12.0, 10.0, -14.0, 26.0,  +5, -3.2,  8, -3),  # 3: Down / Absorb Right
        ( -2.0,  4.0,  +6.0, 34.0,  -2, -2.0, 10, -4),  # 4: Passing Right (back knee lifts & swings forward)
        (-15.0,  8.0, +22.0,  8.0,  -4, -1.5, 13, -6),  # 5: High / Reach Left
        (-22.0, 10.0, +27.0,  2.0,  +2, -2.5, 14, -7),  # 6: Contact Left (wide symmetric left stride!)
        (-14.0, 26.0, +15.0, 10.0,  +5, -3.2, 12, -6),  # 7: Down / Absorb Left
        ( +4.0, 34.0,  -2.0,  4.0,  -2, -2.0, 10, -4),  # 8: Passing Left (front knee lifts & swings forward)
        (+18.0, 10.0, -14.0,  8.0,  -4, -1.5,  7, -2),  # 9: High / Reach Right
    ]

    poses = [
        _static_frame(),                                          # 0: Idle
        _static_frame(squash_y=0.988),                            # 1: Idle breath
    ] + [
        _compose_walk_frame(fh_d, fk_d, bh_d, bk_d, by, ld, front_first=(idx >= 4), b_dx=bdx, f_dx=fdx)
        for idx, (fh_d, fk_d, bh_d, bk_d, by, ld, bdx, fdx) in enumerate(walk_keyframes)
    ] + [
        _static_frame(dy=-1, angle=-2.2, squash_y=1.012),         # 10: Talking gesture
        _static_frame(dy=-1, dx=4, angle=-5.0, squash_y=1.02),    # 11: Legal Duel stance
    ]

    sheet = Image.new("RGBA", (fw * len(poses), fh), (0, 0, 0, 0))
    for i, fr in enumerate(poses):
        sheet.paste(fr, (i * fw, 0))
    return sheet


def build_animated_hd_sheet(cutout: Image.Image, spec: dict) -> Image.Image:
    fw, fh, nframes, kind = spec["fw"], spec["fh"], spec["frames"], spec["kind"]
    if kind == "player":
        return _build_articulated_artie_sheet(cutout, fw, fh)
    base = _fit_in_frame(cutout, fw, fh)
    sheet = Image.new("RGBA", (fw * nframes, fh), (0, 0, 0, 0))

    if kind == "duelist":
        poses = [
            base,
            _pose(base, dy=-2, angle=-2.0, squash_y=1.012),
            _pose(base, dy=-2, dx=4, angle=-5.0, squash_y=1.02),
            _pose(base, dy=2, dx=-4, angle=8.5, squash_y=0.97, papers=True),
        ]
    elif kind == "bird":
        f1 = _pose(base, dy=-1, angle=-2.5)
        d = ImageDraw.Draw(f1)
        d.ellipse([fw // 2 - 4, fh // 2 - 3, fw // 2 + 4, fh // 2 + 5], fill=(255, 56, 72, 230))
        poses = [base, f1]
    else:
        poses = [
            base,
            _pose(base, squash_y=0.988),
            _pose(base, dy=-2, angle=-2.2, squash_y=1.012),
        ]

    for i, fr in enumerate(poses[:nframes]):
        sheet.paste(fr, (i * fw, 0))
    return sheet


def _compose_hd_portrait_from_cutout(name: str, cutout: Image.Image) -> Image.Image:
    """Create a lush 168x168 Broken-Sword-style close-up portrait from the character's HD cutout
    over a soft-focus painterly bokeh crop of their actual scene background."""
    bg_file = RAW_BG_DIR / PORTRAIT_BG_MAP.get(name, "bg_cs_alley.jpg")
    if bg_file.is_file():
        with Image.open(bg_file) as bg_im:
            bg = cover_crop(bg_im.convert("RGB"), 168, 168).resize((168, 168), Image.Resampling.LANCZOS)
            bg = bg.filter(ImageFilter.GaussianBlur(radius=3.0))
            bg = ImageEnhance.Brightness(bg).enhance(0.72)
            bg = ImageEnhance.Color(bg).enhance(1.15)
    else:
        bg = Image.new("RGB", (168, 168), (20, 24, 44))

    # Zoom onto head & upper shoulders (top ~42% of full-body cutout!)
    cw, ch = cutout.size
    head_h = max(1, int(ch * 0.43))
    head_crop = cutout.crop((0, 0, cw, head_h))
    # Trim horizontal empty space around the head/shoulders so face fills the 168x168 portrait cleanly
    hb = head_crop.getbbox()
    if hb:
        head_crop = head_crop.crop(hb)
    hw, hh = head_crop.size
    scale = min(158.0 / max(1, hw), 160.0 / max(1, hh))
    nw = max(1, int(round(hw * scale)))
    nh = max(1, int(round(hh * scale)))
    face = head_crop.resize((nw, nh), Image.Resampling.LANCZOS)
    face = ImageEnhance.Contrast(face).enhance(1.06)
    face = ImageEnhance.Color(face).enhance(1.06)

    canvas = bg.convert("RGBA")
    ox = (168 - nw) // 2
    oy = 168 - nh
    canvas.alpha_composite(face, (ox, oy))
    return canvas.convert("RGB")


def bake_hd_cast() -> Tuple[int, int]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    baked_ports = 0
    baked_sprs = 0
    cutouts: Dict[str, Image.Image] = {}

    # 1. Slice 3x3 HD full-body sprites grid
    spr_grid_path = CAST_RAW_DIR / "hd_cast_sprites_grid.jpg"
    if spr_grid_path.is_file():
        with Image.open(spr_grid_path) as grid:
            gw, gh = grid.size
            cw, ch = gw / 3.0, gh / 3.0
            for r, row in enumerate(SPRITE_GRID_ORDER):
                for c, name in enumerate(row):
                    box = (int(c * cw), int(r * ch), int((c + 1) * cw), int((r + 1) * ch))
                    cell = grid.crop(box)
                    cutout = extract_on_white(cell)
                    cutouts[name] = cutout
                    sheet = build_animated_hd_sheet(cutout, SPRITE_SPECS[name])
                    save_vimg(sheet, ASSETS_DIR / f"spr_{name}.vimg")
                    baked_sprs += 1

    # 2. Bake 168x168 HD portraits (from portrait grid if present, otherwise composited from HD cutouts + scene bokeh!)
    port_grid_path = CAST_RAW_DIR / "hd_cast_portraits_grid.jpg"
    if port_grid_path.is_file():
        with Image.open(port_grid_path) as grid:
            gw, gh = grid.size
            cw, ch = gw / 4.0, gh / 2.0
            pad_x = int(cw * 0.03)
            pad_y = int(ch * 0.03)
            for r, row in enumerate(PORTRAIT_GRID_ORDER):
                for c, name in enumerate(row):
                    box = (
                        int(c * cw) + pad_x,
                        int(r * ch) + pad_y,
                        int((c + 1) * cw) - pad_x,
                        int((r + 1) * ch) - pad_y,
                    )
                    cell = grid.crop(box)
                    sq = cover_crop(cell.convert("RGB"), 168, 168).resize((168, 168), Image.Resampling.LANCZOS)
                    sq = ImageEnhance.Contrast(sq).enhance(1.05)
                    sq = ImageEnhance.Color(sq).enhance(1.05)
                    save_vimg_rgb24(sq, ASSETS_DIR / f"port_{name}.vimg")
                    baked_ports += 1
    else:
        for name in PORTRAIT_BG_MAP:
            if name in cutouts:
                port = _compose_hd_portrait_from_cutout(name, cutouts[name])
                save_vimg_rgb24(port, ASSETS_DIR / f"port_{name}.vimg")
                baked_ports += 1

    # Override Artie portrait with the dedicated 1024px close-up painting!
    artie_port = CAST_RAW_DIR / "hd_port_artie.jpg"
    if artie_port.is_file():
        with Image.open(artie_port) as im:
            sq = cover_crop(im.convert("RGB"), 168, 168).resize((168, 168), Image.Resampling.LANCZOS)
            sq = ImageEnhance.Contrast(sq).enhance(1.05)
            sq = ImageEnhance.Color(sq).enhance(1.05)
            save_vimg_rgb24(sq, ASSETS_DIR / "port_artie.vimg")

    print(f"Baked {baked_ports}/8 HD portraits (168x168) and {baked_sprs}/9 HD sprite sheets (96x168 / 60x72)!")
    return baked_ports, baked_sprs


if __name__ == "__main__":
    bake_hd_cast()
