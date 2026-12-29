#!/usr/bin/env python3
"""
Hand-crafted cyberpunk-noir pixel-art character sprite sheets for CONTRE SIGNATURE.
Zero pirate hats, zero cutlasses, zero parrots!

Every character is drawn from scratch with crisp dark outlines, 2-tone shading,
expressive faces, modern/cyberpunk silhouettes, and tailored animation frames:
  - spr_artie.vimg   (196x48 = 7 frames of 28x48: idle, blink, walk 2/3/4, talk, legal-duel clipboard!)
  - spr_marv.vimg    (96x48  = 3 frames of 32x48: art-deco chrome security android)
  - spr_mako.vimg    (96x48  = 3 frames of 32x48: ramen chef w/ headband, glasses, crimson apron, ladle)
  - spr_grigori.vimg (84x48  = 3 frames of 28x48: white-bearded horologist w/ brass loupe & leather vest)
  - spr_trixie.vimg  (84x48  = 3 frames of 28x48: cyber-journalist w/ magenta jacket, cyan headphones & deck)
  - spr_brenda.vimg  (84x48  = 3 frames of 28x48: HR supervisor w/ bob hair, glasses, mint-beige suit & stamp)
  - spr_crumb.vimg   (128x48 = 4 frames of 32x48: pinstripe lawyer w/ legal-scroll duel lunge & papers-flying hit!)
  - spr_vexia.vimg   (84x48  = 3 frames of 28x48: emerald art-deco Chief Auditor w/ silver updo & teacup)
  - spr_roucoul.vimg (36x24  = 2 frames of 18x24: metallic grey pigeon-drone w/ antenna & blinking red LED)
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw

from vimg_utils import save_vimg

RGBA = Tuple[int, int, int, int]
OUTLINE: RGBA = (18, 16, 26, 255)
WHITE: RGBA = (246, 248, 252, 255)
CYAN: RGBA = (92, 238, 255, 255)
CYAN_DARK: RGBA = (36, 146, 178, 255)
GOLD: RGBA = (246, 202, 86, 255)
GOLD_DARK: RGBA = (164, 118, 34, 255)
RED_LED: RGBA = (255, 58, 72, 255)


def _add_pixel_outline(img: Image.Image, color: RGBA = OUTLINE) -> Image.Image:
    """Apply a crisp 1px dark LucasArts pixel-art outline around opaque pixels."""
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                        dst[x, y] = color
                        break
    return out


def _rect(d: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, fill: RGBA) -> None:
    d.rectangle([x0, y0, x1, y1], fill=fill)


# =============================================================================
# 1. ARTHUR "ARTIE" PLUME (7 frames x 28x48 = 196x48)
# =============================================================================

def draw_artie() -> Image.Image:
    fw, fh = 28, 48
    sheet = Image.new("RGBA", (fw * 7, fh), (0, 0, 0, 0))

    SKIN = (240, 194, 158, 255)
    SKIN_SH = (204, 152, 116, 255)
    HAIR = (88, 56, 38, 255)
    CAP = (32, 54, 96, 255)
    CAP_HI = (56, 88, 144, 255)
    COAT = (182, 174, 154, 255)
    COAT_SH = (138, 130, 114, 255)
    COAT_HI = (212, 204, 186, 255)
    SHIRT = (42, 66, 98, 255)
    PANTS = (44, 52, 74, 255)
    PANTS_SH = (28, 34, 50, 255)
    BOOT = (34, 30, 38, 255)
    STRAP = (36, 42, 58, 255)

    for fi in range(7):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Vertical bob for walk frames
        bob = -1 if fi in (2, 4) else 0
        # Leg stride offsets
        if fi == 2:
            lx, rx, ly, ry = 9, 15, 36, 35
        elif fi == 4:
            lx, rx, ly, ry = 15, 9, 35, 36
        elif fi == 6:
            # Wide confident courtroom duel stance!
            lx, rx, ly, ry = 7, 16, 36, 36
        else:
            lx, rx, ly, ry = 10, 15, 36, 36

        # Legs & dark courier boots
        _rect(d, lx, ly, lx + 3, 42, PANTS_SH)
        _rect(d, lx + 1, ly, lx + 3, 42, PANTS)
        _rect(d, lx - 1, 43, lx + 4, 46, BOOT)
        _rect(d, rx, ry, rx + 3, 42, PANTS)
        _rect(d, rx, 43, rx + 4, 46, BOOT)

        # Rumpled Cyberpunk Trenchcoat torso (y = 17..37)
        ty = 17 + bob
        _rect(d, 8, ty, 19, ty + 19, COAT)
        _rect(d, 8, ty, 10, ty + 19, COAT_SH)
        _rect(d, 17, ty, 19, ty + 19, COAT_SH)
        _rect(d, 12, ty + 1, 16, ty + 18, COAT_HI)
        # Inner navy courier shirt & lapel V
        _rect(d, 12, ty, 16, ty + 8, SHIRT)
        _rect(d, 13, ty + 1, 15, ty + 3, CYAN)  # OmniPost badge glow
        # Belt & diagonal courier satchel strap
        _rect(d, 8, ty + 11, 19, ty + 12, STRAP)
        _rect(d, 13, ty + 11, 15, ty + 12, GOLD)
        d.line([(10, ty + 1), (18, ty + 11)], fill=STRAP, width=2)
        d.point([(12, ty + 3), (15, ty + 7)], fill=CYAN)

        # Arms
        if fi == 6:
            # LEGAL DUEL POSE: Left arm holds glowing OmniPost Clipboard, right arm points OBJECTION!
            _rect(d, 5, ty + 2, 8, ty + 9, COAT_SH)
            _rect(d, 3, ty + 4, 7, ty + 11, (148, 166, 186, 255))  # Clipboard!
            _rect(d, 4, ty + 5, 6, ty + 10, WHITE)
            _rect(d, 4, ty + 3, 6, ty + 4, GOLD)
            # Pointing right arm extended forward with glowing stylus/finger!
            _rect(d, 19, ty + 1, 25, ty + 4, COAT)
            _rect(d, 24, ty + 1, 26, ty + 3, SKIN)
            d.point([(26, ty + 2)], fill=CYAN)
        elif fi == 5:
            # Talking gesture (right hand raised)
            _rect(d, 6, ty + 2, 8, ty + 11, COAT_SH)
            _rect(d, 6, ty + 11, 8, ty + 13, SKIN)
            _rect(d, 19, ty + 1, 22, ty + 8, COAT)
            _rect(d, 20, ty - 1, 22, ty + 1, SKIN)
        else:
            arm_l = 1 if fi == 2 else (-1 if fi == 4 else 0)
            arm_r = -arm_l
            _rect(d, 6, ty + 2 + arm_l, 8, ty + 12 + arm_l, COAT_SH)
            _rect(d, 6, ty + 12 + arm_l, 8, ty + 14 + arm_l, SKIN)
            _rect(d, 19, ty + 2 + arm_r, 21, ty + 12 + arm_r, COAT)
            _rect(d, 19, ty + 12 + arm_r, 21, ty + 14 + arm_r, SKIN)

        # Head & Neck (y = 5..16)
        hy = 6 + bob
        _rect(d, 12, hy + 9, 15, hy + 11, SKIN_SH)
        _rect(d, 10, hy + 2, 18, hy + 10, SKIN)
        _rect(d, 10, hy + 2, 11, hy + 10, SKIN_SH)
        # Messy brown hair peeking at sides/back
        _rect(d, 9, hy + 2, 11, hy + 7, HAIR)
        _rect(d, 10, hy + 1, 17, hy + 3, HAIR)
        # Eyes (facing right!)
        if fi == 1:
            # Tired blink
            _rect(d, 13, hy + 5, 14, hy + 5, OUTLINE)
            _rect(d, 16, hy + 5, 17, hy + 5, OUTLINE)
        else:
            _rect(d, 13, hy + 5, 13, hy + 6, OUTLINE)
            _rect(d, 16, hy + 5, 16, hy + 6, OUTLINE)
            d.point([(14, hy + 5), (17, hy + 5)], fill=WHITE)
        # Mouth (talking on frame 5 / shouting objection on frame 6)
        if fi in (5, 6):
            _rect(d, 14, hy + 8, 16, hy + 9, (124, 48, 48, 255))
        else:
            _rect(d, 14, hy + 8, 16, hy + 8, SKIN_SH)

        # Navy OmniPost Delivery Cap with cyan stripe & visor!
        _rect(d, 9, hy - 2, 18, hy + 2, CAP)
        _rect(d, 11, hy - 2, 16, hy, CAP_HI)
        _rect(d, 10, hy + 1, 18, hy + 1, CYAN)  # glowing cyan stripe!
        _rect(d, 15, hy + 2, 21, hy + 3, CAP)   # cap visor pointing right!

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 2. M.A.R.V.-9 — ART-DECO SECURITY ANDROID (3 frames x 32x48 = 96x48)
# =============================================================================

def draw_marv() -> Image.Image:
    fw, fh = 32, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    CHROME = (186, 206, 224, 255)
    CHROME_HI = (232, 244, 255, 255)
    CHROME_SH = (114, 136, 162, 255)
    DARK_MET = (54, 66, 86, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Mechanical legs & brass-trimmed feet
        _rect(d, 11, 34, 14, 43, DARK_MET)
        _rect(d, 17, 34, 20, 43, DARK_MET)
        _rect(d, 12, 35, 13, 42, CHROME)
        _rect(d, 18, 35, 19, 42, CHROME)
        _rect(d, 10, 43, 15, 46, CHROME_SH)
        _rect(d, 16, 43, 21, 46, CHROME_SH)

        # Broad art-deco polished chrome torso
        _rect(d, 9, 17, 22, 34, CHROME)
        _rect(d, 9, 17, 11, 34, CHROME_SH)
        _rect(d, 20, 17, 22, 34, CHROME_SH)
        _rect(d, 13, 18, 18, 32, CHROME_HI)
        # Gold art-deco chest trim & glowing cyan core
        _rect(d, 10, 17, 21, 18, GOLD)
        _rect(d, 10, 32, 21, 33, GOLD_DARK)
        _rect(d, 14, 22, 17, 25, CYAN if fi != 1 else WHITE)
        # Polite tiny golden bow-tie!
        _rect(d, 13, 16, 18, 18, GOLD)
        d.point([(15, 17), (16, 17)], fill=GOLD_DARK)

        # Arms (politely clasped in front or gesturing politely)
        if fi == 1:
            _rect(d, 6, 18, 9, 27, CHROME_SH)
            _rect(d, 22, 18, 25, 24, CHROME)
            _rect(d, 24, 16, 26, 20, CHROME_HI)
        else:
            _rect(d, 6, 18, 9, 29, CHROME_SH)
            _rect(d, 22, 18, 25, 29, CHROME)
            _rect(d, 10, 27, 21, 29, DARK_MET)

        # Art-deco android head with cyan visor eyes & fin antenna!
        _rect(d, 14, 14, 17, 16, DARK_MET)
        _rect(d, 10, 5, 21, 14, CHROME)
        _rect(d, 12, 5, 19, 7, CHROME_HI)
        _rect(d, 15, 2, 16, 5, GOLD)  # crown fin
        # Glowing visor faceplate
        _rect(d, 11, 8, 20, 11, DARK_MET)
        eye_col = WHITE if fi == 1 else CYAN
        _rect(d, 12, 9, 14, 10, eye_col)
        _rect(d, 17, 9, 19, 10, eye_col)
        # Polite LED mouth line
        if fi == 1:
            _rect(d, 13, 12, 18, 13, CYAN)
        else:
            _rect(d, 14, 12, 17, 12, CYAN_DARK)

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 3. CHEF MAKO — RAMEN MASTER (3 frames x 32x48 = 96x48)
# =============================================================================

def draw_mako() -> Image.Image:
    fw, fh = 32, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    SKIN = (234, 184, 144, 255)
    SKIN_SH = (194, 142, 104, 255)
    HAIR = (34, 30, 38, 255)
    TEE = (44, 42, 52, 255)
    APRON = (198, 46, 56, 255)
    APRON_SH = (142, 28, 36, 255)
    APRON_HI = (232, 82, 88, 255)
    PANTS = (42, 48, 62, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Legs & kitchen clogs
        _rect(d, 11, 37, 14, 43, PANTS)
        _rect(d, 17, 37, 20, 43, PANTS)
        _rect(d, 10, 43, 15, 46, HAIR)
        _rect(d, 16, 43, 21, 46, HAIR)

        # Black ramen tee + crimson chef apron
        _rect(d, 9, 17, 22, 30, TEE)
        _rect(d, 10, 19, 21, 38, APRON)
        _rect(d, 10, 19, 12, 38, APRON_SH)
        _rect(d, 14, 20, 18, 36, APRON_HI)
        _rect(d, 10, 27, 21, 28, WHITE)  # apron tie waist

        # Arms + stainless soup ladle!
        _rect(d, 6, 18, 9, 28, TEE)
        _rect(d, 6, 28, 8, 31, SKIN)
        if fi == 1:
            _rect(d, 22, 17, 25, 25, TEE)
            _rect(d, 23, 24, 25, 26, SKIN)
            d.line([(24, 24), (28, 13)], fill=(196, 208, 220, 255), width=2)
            _rect(d, 27, 11, 30, 14, (224, 234, 244, 255))
        else:
            _rect(d, 22, 18, 25, 28, TEE)
            _rect(d, 23, 28, 25, 31, SKIN)
            d.line([(24, 29), (28, 20)], fill=(196, 208, 220, 255), width=2)
            _rect(d, 27, 18, 30, 21, (224, 234, 244, 255))

        # Head, white hachimaki headband, glasses & goatee
        _rect(d, 11, 6, 20, 16, SKIN)
        _rect(d, 11, 6, 12, 16, SKIN_SH)
        _rect(d, 10, 5, 21, 8, HAIR)
        _rect(d, 10, 7, 21, 9, WHITE)  # white hachimaki headband!
        _rect(d, 8, 8, 10, 11, WHITE)  # headband tails!
        # Round glasses
        _rect(d, 12, 10, 15, 12, (220, 244, 255, 255))
        _rect(d, 17, 10, 20, 12, (220, 244, 255, 255))
        d.point([(13, 11), (18, 11)], fill=OUTLINE)
        # Goatee & mouth
        _rect(d, 14, 15, 17, 16, HAIR)
        if fi == 1:
            _rect(d, 14, 13, 17, 14, (132, 44, 48, 255))
        else:
            _rect(d, 14, 14, 17, 14, SKIN_SH)

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 4. VIEUX GRIGORI — ANTIQUE HOROLOGIST (3 frames x 28x48 = 84x48)
# =============================================================================

def draw_grigori() -> Image.Image:
    fw, fh = 28, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    SKIN = (232, 186, 152, 255)
    SKIN_SH = (192, 144, 112, 255)
    HAIR = (228, 232, 238, 255)
    HAIR_SH = (176, 182, 192, 255)
    VEST = (124, 78, 44, 255)
    VEST_SH = (84, 50, 26, 255)
    SHIRT = (236, 224, 198, 255)
    PANTS = (68, 56, 48, 255)
    BOOT = (44, 34, 28, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Legs & worn leather boots
        _rect(d, 10, 35, 13, 43, PANTS)
        _rect(d, 15, 35, 18, 43, PANTS)
        _rect(d, 9, 43, 14, 46, BOOT)
        _rect(d, 14, 43, 19, 46, BOOT)

        # Cream rolled-sleeve shirt + brown horologist leather waistcoat + brass pocket-watch chain!
        _rect(d, 8, 18, 19, 35, VEST)
        _rect(d, 8, 18, 10, 35, VEST_SH)
        _rect(d, 17, 18, 19, 35, VEST_SH)
        _rect(d, 12, 18, 15, 24, SHIRT)
        d.line([(12, 28), (17, 30)], fill=GOLD, width=1)  # pocket watch chain!
        d.point([(14, 23), (14, 26), (14, 29)], fill=GOLD)

        # Sleeves & hands
        _rect(d, 6, 19, 8, 29, SHIRT)
        _rect(d, 6, 29, 8, 31, SKIN)
        if fi == 2:
            _rect(d, 19, 17, 22, 24, SHIRT)
            _rect(d, 20, 15, 22, 17, SKIN)
        else:
            _rect(d, 19, 19, 21, 29, SHIRT)
            _rect(d, 19, 29, 21, 31, SKIN)

        # Wild white hair, white beard & gleaming brass jeweler's loupe!
        _rect(d, 9, 5, 19, 10, HAIR)
        _rect(d, 8, 7, 10, 13, HAIR_SH)
        _rect(d, 18, 7, 20, 13, HAIR_SH)
        _rect(d, 10, 8, 18, 15, SKIN)
        _rect(d, 10, 13, 18, 18, HAIR)  # trimmed white beard
        _rect(d, 11, 16, 17, 18, HAIR_SH)
        # Eye + brass jeweler's loupe monocle!
        _rect(d, 12, 10, 13, 11, OUTLINE if fi != 1 else SKIN_SH)
        _rect(d, 15, 9, 18, 12, GOLD)
        _rect(d, 16, 10, 17, 11, CYAN)  # loupe glass lens!
        if fi == 2:
            _rect(d, 13, 14, 15, 15, (132, 48, 48, 255))

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 5. TRIXIE — UNDERGROUND CYBER-JOURNALIST (3 frames x 28x48 = 84x48)
# =============================================================================

def draw_trixie() -> Image.Image:
    fw, fh = 28, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    SKIN = (242, 198, 166, 255)
    HAIR = (36, 26, 48, 255)
    MAG = (228, 56, 168, 255)
    MAG_SH = (154, 32, 112, 255)
    DARK = (32, 34, 48, 255)
    CARGO = (56, 62, 84, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Cargo pants & chunky cyberpunk boots with cyan laces
        _rect(d, 10, 31, 13, 42, CARGO)
        _rect(d, 15, 31, 18, 42, CARGO)
        _rect(d, 9, 42, 14, 46, DARK)
        _rect(d, 14, 42, 19, 46, DARK)
        d.point([(11, 43), (16, 43)], fill=CYAN)

        # Cropped neon-magenta cyber jacket over black tee
        _rect(d, 9, 17, 19, 31, DARK)
        _rect(d, 8, 17, 12, 28, MAG)
        _rect(d, 16, 17, 20, 28, MAG)
        _rect(d, 8, 17, 9, 28, MAG_SH)
        _rect(d, 10, 16, 18, 19, CYAN)  # retro cyan headphones around neck!
        _rect(d, 12, 17, 16, 18, DARK)

        # Arms + glowing cyber-tablet!
        _rect(d, 6, 18, 8, 27, MAG_SH)
        _rect(d, 19, 18, 21, 26, MAG)
        _rect(d, 17, 24, 24, 29, DARK)
        _rect(d, 18, 25, 23, 28, CYAN if fi != 1 else (168, 252, 255, 255))

        # Choppy dark hair with bright magenta streak!
        _rect(d, 10, 7, 18, 15, SKIN)
        _rect(d, 9, 5, 19, 9, HAIR)
        _rect(d, 9, 8, 11, 14, HAIR)
        _rect(d, 15, 6, 19, 10, MAG)  # bright magenta hair streak!
        # Expressive eyes
        if fi == 1:
            _rect(d, 12, 10, 13, 10, OUTLINE)
            _rect(d, 16, 10, 17, 10, OUTLINE)
        else:
            _rect(d, 12, 10, 12, 11, OUTLINE)
            _rect(d, 16, 10, 16, 11, OUTLINE)
            d.point([(13, 10), (17, 10)], fill=WHITE)
        if fi == 2:
            _rect(d, 13, 13, 16, 14, (164, 48, 72, 255))
        else:
            _rect(d, 13, 13, 16, 13, (186, 118, 102, 255))

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 6. SUPERVISEUSE BRENDA — BUREAUCRATIC HR MANAGER (3 frames x 28x48 = 84x48)
# =============================================================================

def draw_brenda() -> Image.Image:
    fw, fh = 28, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    SKIN = (238, 194, 164, 255)
    HAIR = (112, 68, 44, 255)
    HAIR_HI = (148, 96, 62, 255)
    SUIT = (158, 188, 162, 255)      # aggressively bureaucratic mint-beige!
    SUIT_SH = (112, 140, 116, 255)
    BLOUSE = (242, 240, 226, 255)
    HEEL = (46, 42, 52, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Pencil skirt, legs & corporate flats
        _rect(d, 10, 30, 18, 39, SUIT_SH)
        _rect(d, 11, 30, 17, 38, SUIT)
        _rect(d, 11, 39, 13, 43, SKIN)
        _rect(d, 15, 39, 17, 43, SKIN)
        _rect(d, 10, 43, 14, 46, HEEL)
        _rect(d, 14, 43, 18, 46, HEEL)

        # Immaculate mint-beige blazer + lanyard
        _rect(d, 8, 17, 19, 30, SUIT)
        _rect(d, 8, 17, 10, 30, SUIT_SH)
        _rect(d, 12, 17, 16, 25, BLOUSE)
        d.line([(13, 17), (14, 24)], fill=(218, 62, 72, 255), width=1)
        _rect(d, 13, 24, 15, 26, WHITE)  # HR lanyard badge

        # Arms + heavy brass Municipal Embosser Stamp!
        _rect(d, 6, 18, 8, 28, SUIT_SH)
        _rect(d, 6, 28, 8, 30, SKIN)
        if fi == 2:
            _rect(d, 19, 17, 22, 24, SUIT)
            _rect(d, 20, 15, 23, 18, GOLD)  # waving brass stamp!
        else:
            _rect(d, 19, 18, 21, 27, SUIT)
            _rect(d, 19, 27, 22, 29, GOLD)

        # Sharp neat bob haircut + stern cat-eye glasses!
        _rect(d, 10, 7, 18, 15, SKIN)
        _rect(d, 9, 5, 19, 9, HAIR)
        _rect(d, 11, 5, 17, 7, HAIR_HI)
        _rect(d, 8, 8, 10, 15, HAIR)
        _rect(d, 18, 8, 20, 15, HAIR)
        # Cat-eye glasses
        _rect(d, 10, 9, 14, 11, (226, 242, 248, 255))
        _rect(d, 15, 9, 19, 11, (226, 242, 248, 255))
        d.line([(10, 9), (14, 9)], fill=(196, 48, 68, 255))
        d.line([(15, 9), (19, 9)], fill=(196, 48, 68, 255))
        d.point([(12, 10), (17, 10)], fill=OUTLINE)
        # Terrifyingly polite smile
        if fi == 2:
            _rect(d, 13, 13, 16, 14, (196, 56, 72, 255))
        else:
            _rect(d, 13, 13, 16, 13, (196, 56, 72, 255))

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 7. MAÎTRE VIKTOR CRUMB — CORPORATE LAWYER (4 frames x 32x48 = 128x48)
#    0: idle smug | 1: talking | 2: DUEL ATTACK (glowing injunction scroll!) | 3: DUEL HIT!
# =============================================================================

def draw_crumb() -> Image.Image:
    fw, fh = 32, 48
    sheet = Image.new("RGBA", (fw * 4, fh), (0, 0, 0, 0))

    SKIN = (238, 196, 162, 255)
    SKIN_SH = (196, 148, 114, 255)
    HAIR = (26, 24, 34, 255)
    SUIT = (66, 42, 92, 255)
    SUIT_SH = (42, 24, 62, 255)
    STRIPE = (98, 68, 132, 255)
    LOAFER = (34, 22, 26, 255)

    for fi in range(4):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        lean = -2 if fi == 2 else (3 if fi == 3 else 0)

        # Pinstripe trousers & $4,000 monogrammed loafers
        _rect(d, 11 + lean, 33, 14 + lean, 43, SUIT_SH)
        _rect(d, 17 + lean, 33, 20 + lean, 43, SUIT)
        _rect(d, 10 + lean, 43, 15 + lean, 46, LOAFER)
        _rect(d, 16 + lean, 43, 21 + lean, 46, LOAFER)
        d.point([(12 + lean, 44), (18 + lean, 44)], fill=GOLD)  # gold loafer buckles!

        # Sharp purple pinstripe suit jacket, crisp white collar & silk gold tie
        tx = 10 + lean
        _rect(d, tx, 17, tx + 11, 33, SUIT)
        _rect(d, tx, 17, tx + 2, 33, SUIT_SH)
        d.line([(tx + 3, 18), (tx + 3, 32)], fill=STRIPE)
        d.line([(tx + 8, 18), (tx + 8, 32)], fill=STRIPE)
        _rect(d, tx + 4, 17, tx + 7, 24, WHITE)
        _rect(d, tx + 5, 18, tx + 6, 29, GOLD)  # silk gold tie!

        # Arms & props (NO PIRATE SWORDS!)
        if fi == 2:
            # DUEL ATTACK: Lunging left thrusting a glowing holographic Legal Injunction Scroll!
            _rect(d, 2, 19, 10, 22, SUIT)
            _rect(d, 1, 18, 4, 21, WHITE)
            _rect(d, 0, 17, 6, 22, (255, 246, 214, 255))  # rolled legal injunction!
            _rect(d, 2, 19, 4, 20, RED_LED)               # red wax/hologram seal!
            _rect(d, tx + 11, 18, tx + 14, 27, SUIT_SH)
        elif fi == 3:
            # DUEL HIT: Recoiling dramatically, tie flying, legal papers scattering in the air!
            _rect(d, tx - 3, 15, tx, 21, SUIT)
            _rect(d, tx + 11, 14, tx + 14, 21, SUIT)
            # Flying injunction sheets!
            _rect(d, 3, 10, 7, 14, WHITE)
            _rect(d, 24, 8, 28, 12, WHITE)
            _rect(d, 5, 26, 9, 29, WHITE)
        else:
            # Idle / Talking: Holding sleek corporate Injunction Briefcase
            _rect(d, tx - 3, 18, tx, 28, SUIT)
            _rect(d, tx - 3, 28, tx - 1, 30, SKIN)
            _rect(d, tx + 11, 18, tx + 14, 28, SUIT_SH)
            _rect(d, tx + 11, 28, tx + 17, 36, (48, 36, 56, 255))  # briefcase!
            _rect(d, tx + 13, 29, tx + 15, 30, GOLD)

        # Slicked-back black hair, smug face & razor-thin pencil mustache
        hx = 11 + lean
        _rect(d, hx, 6, hx + 9, 16, SKIN)
        _rect(d, hx, 6, hx + 1, 16, SKIN_SH)
        _rect(d, hx - 1, 4, hx + 10, 8, HAIR)
        if fi == 3:
            # Hair mussed up on hit!
            _rect(d, hx + 1, 2, hx + 4, 5, HAIR)
            _rect(d, hx + 6, 3, hx + 9, 5, HAIR)
        # Eyes & pencil mustache
        _rect(d, hx + 2, 10, hx + 3, 11, OUTLINE)
        _rect(d, hx + 6, 10, hx + 7, 11, OUTLINE)
        _rect(d, hx + 2, 13, hx + 7, 13, HAIR)  # razor pencil mustache
        if fi in (1, 2, 3):
            _rect(d, hx + 3, 14, hx + 6, 15, (148, 42, 48, 255))
        else:
            _rect(d, hx + 3, 14, hx + 6, 14, WHITE)  # shark grin!

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 8. BARONNE VEXIA VANCE — CHIEF AUDITOR (3 frames x 28x48 = 84x48)
# =============================================================================

def draw_vexia() -> Image.Image:
    fw, fh = 28, 48
    sheet = Image.new("RGBA", (fw * 3, fh), (0, 0, 0, 0))

    SKIN = (242, 198, 168, 255)
    HAIR = (42, 34, 48, 255)
    SILVER = (214, 224, 236, 255)
    EMER = (28, 134, 96, 255)
    EMER_HI = (56, 182, 132, 255)
    EMER_SH = (16, 86, 62, 255)
    HEEL = (28, 24, 34, 255)

    for fi in range(3):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Tailored emerald art-deco high-collar coat + dark trousers/heels
        _rect(d, 10, 36, 13, 43, EMER_SH)
        _rect(d, 15, 36, 18, 43, EMER_SH)
        _rect(d, 9, 43, 14, 46, HEEL)
        _rect(d, 14, 43, 19, 46, HEEL)

        _rect(d, 8, 16, 19, 37, EMER)
        _rect(d, 8, 16, 10, 37, EMER_SH)
        _rect(d, 17, 16, 19, 37, EMER_SH)
        _rect(d, 12, 17, 16, 36, EMER_HI)
        # Dramatic art-deco gold collar & sash trim
        _rect(d, 9, 15, 18, 18, GOLD)
        _rect(d, 12, 17, 15, 22, (244, 240, 228, 255))
        _rect(d, 9, 27, 18, 28, GOLD_DARK)

        # Arms + steaming forced chamomile teacup!
        _rect(d, 6, 18, 8, 28, EMER_SH)
        _rect(d, 6, 28, 8, 30, SKIN)
        if fi == 2:
            _rect(d, 19, 17, 22, 24, EMER)
            _rect(d, 20, 15, 23, 18, WHITE)  # waving chamomile teacup!
            d.point([(21, 13), (22, 12)], fill=(255, 228, 246, 255))
        else:
            _rect(d, 19, 18, 21, 26, EMER)
            _rect(d, 19, 25, 23, 28, WHITE)  # chamomile teacup!
            d.point([(21, 23), (22, 22)], fill=(255, 228, 246, 255))

        # Sleek aristocratic silver-streaked dark updo (ZERO pirate hat!) & gold earrings
        _rect(d, 10, 7, 18, 15, SKIN)
        _rect(d, 9, 4, 19, 9, HAIR)
        _rect(d, 11, 2, 17, 5, HAIR)       # elegant updo bun!
        _rect(d, 12, 3, 16, 4, SILVER)     # silver streak!
        _rect(d, 10, 6, 13, 7, SILVER)
        d.point([(9, 12), (18, 12)], fill=GOLD)  # geometric gold earrings!
        # Sharp commanding eyes & mouth
        _rect(d, 11, 10, 12, 11, OUTLINE)
        _rect(d, 15, 10, 16, 11, OUTLINE)
        d.point([(12, 10), (16, 10)], fill=WHITE)
        if fi == 2:
            _rect(d, 13, 13, 15, 14, (192, 52, 74, 255))
        else:
            _rect(d, 13, 13, 15, 13, (192, 52, 74, 255))

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


# =============================================================================
# 9. ROUCOUL — MUNICIPAL PIGEON-DRONE (2 frames x 18x24 = 36x24)
# =============================================================================

def draw_roucoul() -> Image.Image:
    fw, fh = 18, 24
    sheet = Image.new("RGBA", (fw * 2, fh), (0, 0, 0, 0))

    GREY = (146, 160, 178, 255)
    GREY_HI = (196, 210, 224, 255)
    GREY_SH = (92, 104, 122, 255)
    IRID = (84, 194, 176, 255)  # pigeon neck sheen
    LEG = (212, 126, 98, 255)

    for fi in range(2):
        fr = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)

        # Tiny orange-metal pigeon feet
        d.line([(7, 19), (7, 22)], fill=LEG)
        d.line([(10, 19), (10, 22)], fill=LEG)
        d.line([(6, 22), (8, 22)], fill=LEG)
        d.line([(9, 22), (11, 22)], fill=LEG)

        # Plump urban pigeon body + tail
        _rect(d, 3, 14, 7, 18, GREY_SH)
        _rect(d, 5, 11, 13, 19, GREY)
        _rect(d, 7, 12, 12, 16, GREY_HI)
        # Mechanical wing panel + BLINKING RED SURVEILLANCE LED!
        _rect(d, 6, 13, 11, 17, GREY_SH)
        d.line([(6, 15), (11, 15)], fill=OUTLINE)
        d.point([(9, 14)], fill=RED_LED if fi == 1 else (120, 28, 36, 255))

        # Iridescent neck, round pigeon head, beak + tiny antenna!
        _rect(d, 9, 8, 13, 12, IRID)
        _rect(d, 9, 5, 14, 9, GREY_HI)
        _rect(d, 14, 7, 16, 8, GOLD)  # little beak
        d.point([(12, 6)], fill=RED_LED if fi == 1 else OUTLINE)  # camera eye!
        # Tiny surveillance antenna on top of head!
        d.line([(11, 2), (11, 5)], fill=GREY_SH)
        d.point([(11, 1)], fill=CYAN if fi == 1 else RED_LED)

        fr = _add_pixel_outline(fr)
        sheet.paste(fr, (fi * fw, 0))

    return sheet


def generate_all_cyberpunk_sprites(assets_dir: Path) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    save_vimg(draw_artie(), assets_dir / "spr_artie.vimg")
    save_vimg(draw_marv(), assets_dir / "spr_marv.vimg")
    save_vimg(draw_mako(), assets_dir / "spr_mako.vimg")
    save_vimg(draw_grigori(), assets_dir / "spr_grigori.vimg")
    save_vimg(draw_trixie(), assets_dir / "spr_trixie.vimg")
    save_vimg(draw_brenda(), assets_dir / "spr_brenda.vimg")
    save_vimg(draw_crumb(), assets_dir / "spr_crumb.vimg")
    save_vimg(draw_vexia(), assets_dir / "spr_vexia.vimg")
    save_vimg(draw_roucoul(), assets_dir / "spr_roucoul.vimg")


# =============================================================================
# 10. HAND-CRAFTED 56x56 LUCASARTS CYBERPUNK-NOIR DIALOGUE PORTRAITS
#     (Rendered at 224x224 4x supersampled for expressive curves & shading,
#      then downsampled cleanly to 56x56 crisp VGA!)
# =============================================================================

def _portrait_bg(top: RGBA, bot: RGBA, glow_xy: Tuple[int, int], glow_col: RGBA, glow_r: int = 95) -> Image.Image:
    S = 224
    im = Image.new("RGBA", (S, S), (0, 0, 0, 255))
    px = im.load()
    gx, gy = glow_xy
    for y in range(S):
        t = y / (S - 1)
        br = top[0] * (1 - t) + bot[0] * t
        bg = top[1] * (1 - t) + bot[1] * t
        bb = top[2] * (1 - t) + bot[2] * t
        for x in range(S):
            dx = x - gx
            dy = y - gy
            dist = (dx * dx + dy * dy) ** 0.5
            g = max(0.0, 1.0 - dist / glow_r) ** 2 * 0.55
            r = min(255, int(br + glow_col[0] * g))
            gr = min(255, int(bg + glow_col[1] * g))
            b = min(255, int(bb + glow_col[2] * g))
            px[x, y] = (r, gr, b, 255)
    return im


def _finish_portrait(hi_res: Image.Image) -> Image.Image:
    small = hi_res.convert("RGB").resize((56, 56), Image.Resampling.LANCZOS)
    return small.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")


def _draw_base_head(d: ImageDraw.ImageDraw, skin: RGBA, skin_sh: RGBA, skin_hi: RGBA, rim: RGBA, jaw_w: int = 50) -> None:
    # Neck
    d.rectangle([94, 146, 130, 186], fill=skin_sh, outline=OUTLINE, width=4)
    d.rectangle([104, 152, 126, 184], fill=skin)
    # Ears
    d.ellipse([112 - jaw_w - 10, 96, 112 - jaw_w + 10, 128], fill=skin_sh, outline=OUTLINE, width=4)
    d.ellipse([112 + jaw_w - 10, 96, 112 + jaw_w + 10, 128], fill=skin, outline=OUTLINE, width=4)
    # Head oval
    d.ellipse([112 - jaw_w, 48, 112 + jaw_w, 162], fill=skin, outline=OUTLINE, width=5)
    # Left shadow crescent & right neon rim highlight
    d.pieslice([112 - jaw_w + 4, 52, 112 + jaw_w - 4, 158], start=115, end=245, fill=skin_sh)
    d.ellipse([112 - jaw_w + 14, 58, 112 + jaw_w - 10, 152], fill=skin)
    d.arc([112 - jaw_w + 4, 52, 112 + jaw_w - 4, 158], start=300, end=55, fill=rim, width=4)
    # Cheek highlight
    d.ellipse([118, 108, 146, 126], fill=skin_hi)
    # Nose
    d.line([(112, 98), (118, 120), (108, 122)], fill=skin_sh, width=4)


def draw_port_artie() -> Image.Image:
    im = _portrait_bg((12, 22, 46, 255), (28, 18, 44, 255), (170, 56), (72, 226, 255, 255))
    d = ImageDraw.Draw(im)
    # Rainy bokeh bars
    for bx, by, bc in ((24, 34, (255, 134, 72, 190)), (184, 28, (242, 82, 192, 190)), (188, 110, (76, 228, 255, 190))):
        d.ellipse([bx, by, bx + 20, by + 20], fill=bc)
    # Trenchcoat & popped collar
    d.polygon([(18, 224), (48, 166), (176, 166), (206, 224)], fill=(176, 168, 148, 255), outline=OUTLINE)
    d.polygon([(74, 166), (112, 220), (150, 166)], fill=(38, 62, 98, 255), outline=OUTLINE)
    d.polygon([(48, 164), (78, 154), (96, 206), (62, 200)], fill=(208, 198, 178, 255), outline=OUTLINE)
    d.polygon([(176, 164), (146, 154), (128, 206), (162, 200)], fill=(142, 134, 118, 255), outline=OUTLINE)
    d.line([(66, 166), (138, 224)], fill=(34, 42, 62, 255), width=14)
    d.rectangle([104, 188, 120, 200], fill=CYAN, outline=OUTLINE, width=3)  # courier badge

    _draw_base_head(d, (238, 192, 156, 255), (196, 144, 108, 255), (252, 214, 184, 255), CYAN, jaw_w=48)
    # Messy brown hair tuft
    d.polygon([(62, 88), (68, 56), (156, 56), (164, 92), (148, 76), (114, 82), (82, 74)], fill=(86, 54, 36, 255), outline=OUTLINE)
    # Tired expressive eyes with subtle bags + dry smirk
    for ex in (92, 132):
        d.ellipse([ex - 11, 96, ex + 11, 112], fill=WHITE, outline=OUTLINE, width=3)
        d.ellipse([ex - 5, 99, ex + 5, 109], fill=(56, 78, 102, 255))
        d.ellipse([ex - 2, 101, ex + 2, 105], fill=OUTLINE)
        d.line([(ex - 12, 96), (ex + 12, 98)], fill=OUTLINE, width=4)  # tired eyelid!
        d.arc([ex - 10, 108, ex + 10, 118], start=10, end=170, fill=(172, 126, 102, 255), width=3)
    d.line([(78, 86), (104, 90)], fill=(72, 44, 30, 255), width=5)
    d.line([(122, 88), (146, 84)], fill=(72, 44, 30, 255), width=5)
    # Deadpan half-smirk
    d.arc([94, 124, 136, 144], start=15, end=145, fill=(134, 62, 56, 255), width=5)
    # Navy OmniPost Delivery Cap with glowing cyan stripe!
    d.pieslice([56, 18, 168, 108], start=180, end=360, fill=(32, 56, 102, 255), outline=OUTLINE, width=5)
    d.rectangle([58, 56, 166, 66], fill=CYAN, outline=OUTLINE, width=3)
    d.polygon([(52, 66), (186, 64), (174, 80), (58, 76)], fill=(22, 38, 72, 255), outline=OUTLINE)
    d.rectangle([98, 34, 126, 48], fill=GOLD, outline=OUTLINE, width=3)  # OmniPost emblem
    return _finish_portrait(im)


def draw_port_marv() -> Image.Image:
    im = _portrait_bg((18, 28, 48, 255), (38, 30, 22, 255), (112, 86), (92, 238, 255, 255))
    d = ImageDraw.Draw(im)
    # Art-deco gold vertical stripes in lobby background
    for x in (24, 48, 176, 200):
        d.line([(x, 0), (x, 224)], fill=(96, 78, 44, 180), width=4)
    # Polished chrome shoulders & brass trim
    d.polygon([(14, 224), (44, 166), (180, 166), (210, 224)], fill=(178, 200, 220, 255), outline=OUTLINE)
    d.line([(44, 168), (180, 168)], fill=GOLD, width=8)
    # Polite gold bow-tie!
    d.polygon([(82, 164), (112, 178), (82, 192)], fill=GOLD, outline=OUTLINE)
    d.polygon([(142, 164), (112, 178), (142, 192)], fill=GOLD, outline=OUTLINE)
    d.ellipse([104, 170, 120, 186], fill=GOLD_DARK, outline=OUTLINE, width=3)
    # Android neck & art-deco chrome head
    d.rectangle([96, 144, 128, 172], fill=(72, 86, 108, 255), outline=OUTLINE, width=4)
    d.rounded_rectangle([60, 38, 164, 154], radius=28, fill=(192, 212, 230, 255), outline=OUTLINE, width=5)
    d.rounded_rectangle([72, 44, 152, 74], radius=16, fill=(232, 244, 255, 255))
    # Brass head fin
    d.polygon([(104, 12), (120, 12), (126, 40), (98, 40)], fill=GOLD, outline=OUTLINE)
    # Dark visor & bright friendly cyan LED eyes
    d.rounded_rectangle([68, 76, 156, 114], radius=14, fill=(24, 34, 52, 255), outline=OUTLINE, width=4)
    d.ellipse([80, 84, 104, 106], fill=CYAN)
    d.ellipse([120, 84, 144, 106], fill=CYAN)
    d.ellipse([86, 88, 96, 98], fill=WHITE)
    d.ellipse([126, 88, 136, 98], fill=WHITE)
    # Polite illuminated smile curve
    d.arc([88, 118, 136, 140], start=10, end=170, fill=CYAN, width=5)
    return _finish_portrait(im)


def draw_port_mako() -> Image.Image:
    im = _portrait_bg((48, 22, 18, 255), (26, 14, 16, 255), (176, 52), (255, 164, 72, 255))
    d = ImageDraw.Draw(im)
    # Paper lantern glow
    d.ellipse([156, 14, 210, 86], fill=(242, 108, 48, 200), outline=(142, 44, 22, 255), width=3)
    # Black tee + crimson ramen apron
    d.polygon([(16, 224), (48, 166), (176, 166), (208, 224)], fill=(42, 40, 50, 255), outline=OUTLINE)
    d.polygon([(64, 174), (160, 174), (176, 224), (48, 224)], fill=(198, 46, 56, 255), outline=OUTLINE)
    d.line([(68, 168), (82, 198)], fill=(142, 28, 36, 255), width=10)
    d.line([(156, 168), (142, 198)], fill=(142, 28, 36, 255), width=10)

    _draw_base_head(d, (234, 184, 144, 255), (190, 138, 102, 255), (248, 206, 172, 255), (255, 182, 92, 255), jaw_w=50)
    # Spiky black hair + white hachimaki headband!
    d.pieslice([56, 24, 168, 104], start=180, end=360, fill=(32, 28, 38, 255), outline=OUTLINE, width=5)
    d.rectangle([58, 62, 166, 82], fill=WHITE, outline=OUTLINE, width=4)
    d.polygon([(164, 68), (192, 82), (186, 102), (162, 80)], fill=(228, 232, 240, 255), outline=OUTLINE)
    # Round glasses (slightly steam-tinted!) + exasperated brows
    for ex in (90, 134):
        d.ellipse([ex - 18, 90, ex + 18, 120], fill=(224, 244, 252, 220), outline=OUTLINE, width=4)
        d.ellipse([ex - 6, 100, ex + 6, 112], fill=(42, 34, 34, 255))
        d.ellipse([ex - 3, 102, ex + 1, 106], fill=WHITE)
    d.line([(108, 104), (116, 104)], fill=OUTLINE, width=4)
    d.line([(74, 84), (104, 90)], fill=OUTLINE, width=5)
    d.line([(120, 90), (150, 84)], fill=OUTLINE, width=5)
    # Goatee & warm grumpy grin
    d.polygon([(94, 146), (130, 146), (120, 164), (104, 164)], fill=(36, 32, 42, 255), outline=OUTLINE)
    d.line([(96, 136), (128, 134)], fill=(124, 48, 48, 255), width=5)
    return _finish_portrait(im)


def draw_port_grigori() -> Image.Image:
    im = _portrait_bg((42, 28, 16, 255), (22, 16, 12, 255), (56, 62), (255, 206, 98, 255))
    d = ImageDraw.Draw(im)
    # Background antique clock dial!
    d.ellipse([14, 18, 86, 90], fill=(78, 56, 32, 255), outline=GOLD, width=5)
    d.ellipse([24, 28, 76, 80], fill=(238, 226, 196, 255))
    d.line([(50, 54), (50, 36)], fill=OUTLINE, width=4)
    d.line([(50, 54), (64, 58)], fill=OUTLINE, width=3)
    # Cream shirt + brown horologist leather waistcoat
    d.polygon([(16, 224), (48, 166), (176, 166), (208, 224)], fill=(124, 78, 44, 255), outline=OUTLINE)
    d.polygon([(82, 166), (112, 218), (142, 166)], fill=(236, 224, 196, 255), outline=OUTLINE)
    d.ellipse([106, 196, 118, 208], fill=GOLD, outline=OUTLINE, width=3)

    _draw_base_head(d, (232, 186, 152, 255), (188, 140, 108, 255), (248, 210, 180, 255), GOLD, jaw_w=48)
    # Wild white Einstein/horologist hair & full white beard
    for cx, cy, r in ((62, 68, 28), (86, 44, 30), (114, 38, 32), (142, 46, 28), (162, 70, 26)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(232, 236, 242, 255), outline=OUTLINE, width=4)
    d.ellipse([66, 122, 158, 178], fill=(232, 236, 242, 255), outline=OUTLINE, width=5)
    d.ellipse([82, 128, 142, 154], fill=(246, 248, 252, 255))
    # Left sharp eye + Right brass jeweler's loupe monocle!
    d.ellipse([80, 96, 102, 112], fill=WHITE, outline=OUTLINE, width=3)
    d.ellipse([86, 99, 96, 109], fill=(56, 78, 96, 255))
    d.line([(74, 88), (104, 92)], fill=(224, 228, 234, 255), width=6)
    # Giant gleaming brass jeweler's loupe!
    d.ellipse([116, 86, 156, 124], fill=GOLD, outline=OUTLINE, width=5)
    d.ellipse([124, 94, 148, 116], fill=(132, 238, 255, 255), outline=GOLD_DARK, width=3)
    d.ellipse([129, 98, 138, 106], fill=WHITE)
    # Mouth peeking through mustache
    d.line([(98, 138), (126, 138)], fill=(134, 58, 52, 255), width=5)
    return _finish_portrait(im)


def draw_port_trixie() -> Image.Image:
    im = _portrait_bg((12, 34, 46, 255), (42, 14, 44, 255), (60, 56), (244, 72, 196, 255))
    d = ImageDraw.Draw(im)
    # Subway tile lines
    for y in range(24, 224, 32):
        d.line([(0, y), (224, y)], fill=(38, 84, 102, 110), width=2)
    # Magenta-black cropped tech jacket & cyan headphones around neck!
    d.polygon([(20, 224), (50, 166), (174, 166), (204, 224)], fill=(226, 56, 168, 255), outline=OUTLINE)
    d.polygon([(82, 166), (142, 166), (154, 224), (70, 224)], fill=(32, 34, 48, 255), outline=OUTLINE)
    d.arc([68, 146, 156, 196], start=0, end=180, fill=CYAN, width=10)
    d.rounded_rectangle([62, 164, 82, 192], radius=8, fill=CYAN, outline=OUTLINE, width=4)
    d.rounded_rectangle([142, 164, 162, 192], radius=8, fill=CYAN, outline=OUTLINE, width=4)

    _draw_base_head(d, (242, 198, 166, 255), (202, 152, 122, 255), (255, 220, 194, 255), (248, 102, 212, 255), jaw_w=44)
    # Choppy dark hair with vivid magenta side-sweep!
    d.pieslice([58, 24, 166, 114], start=170, end=370, fill=(36, 26, 48, 255), outline=OUTLINE, width=5)
    d.polygon([(58, 76), (76, 86), (72, 140), (54, 130)], fill=(36, 26, 48, 255), outline=OUTLINE)
    d.polygon([(112, 34), (168, 66), (164, 126), (142, 114), (144, 82), (104, 68)], fill=(232, 58, 174, 255), outline=OUTLINE)
    # Bright hyper-caffeinated eyes & mischievous grin!
    for ex in (92, 132):
        d.ellipse([ex - 12, 92, ex + 12, 114], fill=WHITE, outline=OUTLINE, width=4)
        d.ellipse([ex - 6, 97, ex + 6, 109], fill=(82, 198, 228, 255))
        d.ellipse([ex - 3, 100, ex + 3, 106], fill=OUTLINE)
        d.ellipse([ex + 1, 97, ex + 5, 101], fill=WHITE)
    d.arc([90, 122, 136, 144], start=10, end=170, fill=(198, 56, 88, 255), width=5)
    return _finish_portrait(im)


def draw_port_brenda() -> Image.Image:
    im = _portrait_bg((42, 54, 44, 255), (28, 34, 30, 255), (112, 34), (218, 248, 212, 255))
    d = ImageDraw.Draw(im)
    # Fluorescent beige office grid + red LED glow
    d.rectangle([148, 18, 206, 44], fill=(42, 20, 22, 255), outline=OUTLINE, width=3)
    d.line([(158, 31), (196, 31)], fill=RED_LED, width=6)
    # Mint-beige corporate blazer + white blouse + red lanyard
    d.polygon([(20, 224), (50, 166), (174, 166), (204, 224)], fill=(158, 188, 162, 255), outline=OUTLINE)
    d.polygon([(84, 166), (112, 220), (140, 166)], fill=(244, 242, 228, 255), outline=OUTLINE)
    d.line([(92, 166), (112, 214)], fill=(214, 56, 68, 255), width=6)
    d.line([(132, 166), (112, 214)], fill=(214, 56, 68, 255), width=6)

    _draw_base_head(d, (238, 194, 164, 255), (198, 150, 120, 255), (252, 216, 188, 255), (204, 246, 212, 255), jaw_w=46)
    # Immaculate razor-sharp chestnut bob haircut!
    d.pieslice([54, 22, 170, 110], start=175, end=365, fill=(112, 68, 44, 255), outline=OUTLINE, width=5)
    d.polygon([(54, 72), (72, 74), (70, 152), (48, 146)], fill=(112, 68, 44, 255), outline=OUTLINE)
    d.polygon([(170, 72), (152, 74), (154, 152), (176, 146)], fill=(112, 68, 44, 255), outline=OUTLINE)
    # Stern retro red cat-eye glasses!
    for ex, sgn in ((90, -1), (134, 1)):
        d.polygon([
            (ex - 20, 92 if sgn < 0 else 96),
            (ex + 20, 96 if sgn < 0 else 92),
            (ex + 16, 114),
            (ex - 16, 114),
        ], fill=(230, 246, 252, 235), outline=(196, 46, 68, 255))
        d.line([(ex - 22, 92 if sgn < 0 else 96), (ex + 22, 96 if sgn < 0 else 92)], fill=(196, 46, 68, 255), width=6)
        d.ellipse([ex - 5, 99, ex + 5, 109], fill=OUTLINE)
        d.ellipse([ex - 2, 100, ex + 2, 104], fill=WHITE)
    # Terrifyingly polite crimson smile
    d.arc([88, 122, 136, 144], start=12, end=168, fill=(198, 48, 68, 255), width=5)
    return _finish_portrait(im)


def draw_port_crumb() -> Image.Image:
    im = _portrait_bg((36, 18, 56, 255), (20, 12, 34, 255), (168, 64), (244, 184, 72, 255))
    d = ImageDraw.Draw(im)
    # Luxury penthouse window bars (NO pirate ship!)
    for x in (34, 78, 146, 190):
        d.line([(x, 0), (x, 224)], fill=(72, 46, 104, 150), width=4)
    # Sharp purple pinstripe suit, white shirt & silk gold tie!
    d.polygon([(12, 224), (44, 162), (180, 162), (212, 224)], fill=(66, 42, 92, 255), outline=OUTLINE)
    for x in (48, 68, 156, 176):
        d.line([(x, 168), (x, 224)], fill=(104, 72, 142, 255), width=3)
    d.polygon([(84, 162), (112, 224), (140, 162)], fill=WHITE, outline=OUTLINE)
    d.polygon([(104, 166), (120, 166), (124, 224), (100, 224)], fill=GOLD, outline=OUTLINE)

    _draw_base_head(d, (238, 196, 162, 255), (192, 146, 114, 255), (252, 218, 188, 255), GOLD, jaw_w=46)
    # Slicked-back jet-black lawyer hair!
    d.pieslice([60, 22, 164, 96], start=180, end=360, fill=(24, 22, 34, 255), outline=OUTLINE, width=5)
    d.arc([74, 34, 150, 72], start=190, end=350, fill=(76, 70, 98, 255), width=4)
    # Smug narrowed shark eyes & arched villainous brows
    for ex in (90, 134):
        d.ellipse([ex - 12, 94, ex + 12, 110], fill=WHITE, outline=OUTLINE, width=4)
        d.ellipse([ex - 5, 97, ex + 5, 107], fill=(44, 32, 54, 255))
        d.ellipse([ex - 2, 99, ex + 2, 103], fill=WHITE)
    d.line([(74, 84), (106, 92)], fill=OUTLINE, width=6)
    d.line([(118, 92), (150, 82)], fill=OUTLINE, width=6)
    # Razor-thin pencil mustache + gleaming shark-tooth grin!
    d.line([(86, 126), (110, 122), (138, 126)], fill=(24, 22, 34, 255), width=5)
    d.pieslice([88, 124, 136, 148], start=10, end=170, fill=WHITE, outline=OUTLINE, width=4)
    return _finish_portrait(im)


def draw_port_vexia() -> Image.Image:
    im = _portrait_bg((54, 24, 58, 255), (24, 38, 36, 255), (112, 52), (255, 168, 232, 255))
    d = ImageDraw.Draw(im)
    # Art-deco pink-gold spa halo behind her!
    d.ellipse([32, 16, 192, 176], outline=(255, 178, 236, 160), width=6)
    # Emerald velvet high-collar art-deco tailored coat (ZERO pirate hat!)
    d.polygon([(14, 224), (44, 164), (180, 164), (210, 224)], fill=(28, 134, 96, 255), outline=OUTLINE)
    d.polygon([(52, 146), (86, 166), (92, 206), (48, 194)], fill=(48, 174, 124, 255), outline=OUTLINE)
    d.polygon([(172, 146), (138, 166), (132, 206), (176, 194)], fill=(18, 94, 68, 255), outline=OUTLINE)
    d.line([(54, 148), (88, 172)], fill=GOLD, width=5)
    d.line([(170, 148), (136, 172)], fill=GOLD, width=5)
    d.polygon([(88, 166), (112, 212), (136, 166)], fill=(244, 240, 226, 255), outline=OUTLINE)

    _draw_base_head(d, (242, 198, 168, 255), (202, 152, 124, 255), (255, 222, 198, 255), (255, 178, 236, 255), jaw_w=44)
    # Sleek silver-streaked dark aristocratic updo + gold geometric earrings!
    d.ellipse([78, 14, 146, 62], fill=(42, 34, 50, 255), outline=OUTLINE, width=5)
    d.pieslice([62, 34, 162, 108], start=175, end=365, fill=(42, 34, 50, 255), outline=OUTLINE, width=5)
    d.arc([84, 22, 140, 56], start=190, end=350, fill=(214, 224, 238, 255), width=6)  # silver streak!
    d.line([(72, 62), (104, 56)], fill=(214, 224, 238, 255), width=6)
    # Geometric art-deco gold earrings
    d.polygon([(60, 124), (68, 136), (60, 148), (52, 136)], fill=GOLD, outline=OUTLINE)
    d.polygon([(164, 124), (172, 136), (164, 148), (156, 136)], fill=GOLD, outline=OUTLINE)
    # Fiercely intelligent emerald eyes & commanding raised eyebrow!
    for ex in (92, 132):
        d.ellipse([ex - 11, 94, ex + 11, 110], fill=WHITE, outline=OUTLINE, width=3)
        d.ellipse([ex - 5, 97, ex + 5, 107], fill=(44, 156, 112, 255))
        d.ellipse([ex - 2, 99, ex + 2, 103], fill=OUTLINE)
        d.ellipse([ex + 1, 97, ex + 4, 100], fill=WHITE)
    d.line([(78, 88), (104, 88)], fill=OUTLINE, width=5)
    d.line([(120, 86), (146, 80)], fill=OUTLINE, width=5)  # raised aristocratic brow!
    # Sharp crimson lips
    d.line([(96, 134), (128, 132)], fill=(198, 48, 72, 255), width=6)
    return _finish_portrait(im)


def generate_all_cyberpunk_portraits(assets_dir: Path) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    save_vimg(draw_port_artie(), assets_dir / "port_artie.vimg")
    save_vimg(draw_port_marv(), assets_dir / "port_marv.vimg")
    save_vimg(draw_port_mako(), assets_dir / "port_mako.vimg")
    save_vimg(draw_port_grigori(), assets_dir / "port_grigori.vimg")
    save_vimg(draw_port_trixie(), assets_dir / "port_trixie.vimg")
    save_vimg(draw_port_brenda(), assets_dir / "port_brenda.vimg")
    save_vimg(draw_port_crumb(), assets_dir / "port_crumb.vimg")
    save_vimg(draw_port_vexia(), assets_dir / "port_vexia.vimg")
