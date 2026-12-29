#!/usr/bin/env python3
"""
Builds the complete French cyberpunk-noir adventure game pack `contre_signature`
("CONTRE SIGNATURE — Une comédie cyberpunk-noire & bureaucratique à Néo-Verveine").

Generates:
  1. 10 HD RGB24 .vimg backgrounds (1280x720 title + nine 1280x522 scenes) from raw_art/*.png
  2. 21 bespoke 16x16 pixel-art .vimg inventory icons
  3. Custom color-styled character sprites & portraits (.vimg) for all 9 cast members
  4. Full validated game pack (game.json, actors.json, items.json, tilesets.json,
     duel.json, 9 scenes, 7 rich branching dialogues)
"""

from __future__ import annotations

import colorsys
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from bake_hd_cast import bake_hd_cast  # noqa: E402
from game_agent import build_from_blueprint, deep_validate  # noqa: E402
from new_game import write_json  # noqa: E402
from vimg_utils import cover_crop, load_vimg, save_vimg, save_vimg_rgb24  # noqa: E402

PACK_DIR = ROOT / "games" / "contre_signature"
ASSETS_DIR = PACK_DIR / "assets"
RAW_ART_DIR = ROOT / "art_raw" / "contre_signature"
ROMFS_DIR = ROOT / "romfs"


# =============================================================================
# 1. BESPOKE 16x16 PIXEL-ART INVENTORY ICONS
# =============================================================================

def _make_icon_canvas() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def generate_item_icons() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    def save_icon(name: str, img: Image.Image) -> None:
        save_vimg(img, ASSETS_DIR / f"icon_{name}.vimg")

    # 1. parcel_zero: Velvet-lined humming crate with brass corners & red wax seal
    im, d = _make_icon_canvas()
    d.rectangle([2, 3, 13, 13], fill=(92, 26, 58, 255), outline=(244, 198, 92, 255))
    d.rectangle([3, 4, 12, 12], fill=(128, 32, 78, 255))
    d.line([2, 7, 13, 7], fill=(244, 198, 92, 255))
    d.line([7, 3, 7, 13], fill=(244, 198, 92, 255))
    d.ellipse([6, 6, 9, 9], fill=(230, 56, 72, 255), outline=(255, 224, 130, 255))
    d.point([(1, 2), (14, 2), (1, 14)], fill=(110, 240, 255, 220))
    save_icon("parcel_zero", im)

    # 2. clipboard: Battered OmniPost aluminum clipboard with blank Form 88-B
    im, d = _make_icon_canvas()
    d.rectangle([3, 2, 12, 14], fill=(130, 146, 168, 255), outline=(42, 48, 62, 255))
    d.rectangle([4, 4, 11, 13], fill=(245, 240, 225, 255))
    d.rectangle([6, 1, 9, 3], fill=(220, 178, 72, 255))
    d.line([5, 6, 10, 6], fill=(90, 110, 140, 255))
    d.line([5, 8, 10, 8], fill=(90, 110, 140, 255))
    d.line([5, 11, 10, 11], fill=(220, 68, 80, 255))
    save_icon("clipboard", im)

    # 3. signed_clipboard: Clipboard with gleaming golden-blue ink signature!
    im, d = _make_icon_canvas()
    d.rectangle([3, 2, 12, 14], fill=(244, 198, 92, 255), outline=(74, 52, 20, 255))
    d.rectangle([4, 4, 11, 13], fill=(255, 252, 236, 255))
    d.rectangle([6, 1, 9, 3], fill=(102, 240, 222, 255))
    d.line([5, 6, 10, 6], fill=(110, 120, 145, 255))
    d.line([5, 9, 7, 11], fill=(32, 90, 230, 255))
    d.line([7, 11, 10, 8], fill=(32, 90, 230, 255))
    d.point([(12, 2), (14, 4), (2, 12)], fill=(255, 235, 120, 255))
    save_icon("signed_clipboard", im)

    # 4. expired_badge: Red-stamped expired ID badge
    im, d = _make_icon_canvas()
    d.rectangle([2, 3, 13, 12], fill=(196, 208, 224, 255), outline=(45, 52, 72, 255))
    d.rectangle([4, 5, 7, 10], fill=(70, 96, 138, 255))
    d.line([9, 5, 12, 5], fill=(60, 66, 80, 255))
    d.line([9, 7, 12, 7], fill=(60, 66, 80, 255))
    d.line([3, 11, 12, 4], fill=(235, 52, 68, 255), width=2)
    save_icon("expired_badge", im)

    # 5. valid_badge: Glowing emerald-gold embossed Class-4 Badge
    im, d = _make_icon_canvas()
    d.rectangle([2, 3, 13, 12], fill=(224, 248, 242, 255), outline=(42, 196, 152, 255))
    d.rectangle([4, 5, 7, 10], fill=(56, 130, 178, 255))
    d.line([9, 5, 12, 5], fill=(42, 92, 80, 255))
    d.ellipse([9, 7, 12, 10], fill=(244, 198, 92, 255), outline=(140, 94, 20, 255))
    save_icon("valid_badge", im)

    # 6. parking_ticket: Bright yellow municipal citation with red clock mark
    im, d = _make_icon_canvas()
    d.rectangle([3, 2, 12, 14], fill=(252, 220, 74, 255), outline=(138, 96, 18, 255))
    d.rectangle([4, 3, 11, 5], fill=(224, 56, 68, 255))
    d.line([5, 7, 10, 7], fill=(48, 42, 30, 255))
    d.line([5, 9, 10, 9], fill=(48, 42, 30, 255))
    d.line([5, 11, 9, 11], fill=(210, 48, 58, 255))
    save_icon("parking_ticket", im)

    # 7. steel_wrench: Gleaming silver-steel mechanic wrench
    im, d = _make_icon_canvas()
    d.line([4, 12, 11, 5], fill=(185, 202, 218, 255), width=3)
    d.line([4, 12, 11, 5], fill=(235, 245, 255, 255), width=1)
    d.ellipse([9, 2, 14, 7], fill=(165, 182, 198, 255), outline=(54, 64, 78, 255))
    d.rectangle([11, 2, 14, 5], fill=(0, 0, 0, 0))
    d.ellipse([2, 10, 6, 14], fill=(155, 172, 188, 255), outline=(54, 64, 78, 255))
    save_icon("steel_wrench", im)

    # 8. faraday_wrap: Woven shiny copper mesh roll
    im, d = _make_icon_canvas()
    d.rectangle([3, 3, 12, 12], fill=(218, 122, 58, 255), outline=(104, 52, 22, 255))
    for x in range(4, 12, 2):
        d.line([x, 4, x, 11], fill=(252, 178, 104, 255))
    for y in range(4, 12, 2):
        d.line([4, y, 11, y], fill=(168, 84, 34, 255))
    save_icon("faraday_wrap", im)

    # 9. ticket_002: Red-and-cream queue ticket #002
    im, d = _make_icon_canvas()
    d.rectangle([2, 4, 13, 12], fill=(252, 244, 224, 255), outline=(218, 56, 72, 255))
    d.rectangle([3, 5, 12, 6], fill=(218, 56, 72, 255))
    d.line([4, 8, 6, 8], fill=(42, 38, 48, 255))
    d.line([7, 8, 9, 8], fill=(42, 38, 48, 255))
    d.line([10, 8, 11, 10], fill=(218, 56, 72, 255))
    d.line([4, 10, 11, 10], fill=(42, 38, 48, 255))
    save_icon("ticket_002", im)

    # 10. chili_broth: Steaming crimson thermos of Volcanic Ghost-Chili Broth
    im, d = _make_icon_canvas()
    d.rectangle([5, 5, 11, 14], fill=(218, 48, 42, 255), outline=(92, 18, 18, 255))
    d.rectangle([6, 3, 10, 5], fill=(208, 214, 222, 255), outline=(60, 66, 78, 255))
    d.rectangle([6, 8, 10, 11], fill=(255, 182, 54, 255))
    d.point([(7, 1), (9, 2), (6, 2)], fill=(255, 240, 220, 230))
    save_icon("chili_broth", im)

    # 11. rubber_gloves: Thick yellow insulated rubber gloves
    im, d = _make_icon_canvas()
    d.rectangle([4, 7, 11, 14], fill=(248, 206, 46, 255), outline=(136, 98, 14, 255))
    d.rectangle([4, 3, 6, 8], fill=(248, 206, 46, 255), outline=(136, 98, 14, 255))
    d.rectangle([7, 2, 9, 8], fill=(248, 206, 46, 255), outline=(136, 98, 14, 255))
    d.rectangle([10, 4, 12, 9], fill=(248, 206, 46, 255), outline=(136, 98, 14, 255))
    d.rectangle([2, 8, 4, 11], fill=(248, 206, 46, 255), outline=(136, 98, 14, 255))
    save_icon("rubber_gloves", im)

    # 12. metro_token: Gleaming cyan-gold Metro coin
    im, d = _make_icon_canvas()
    d.ellipse([2, 2, 13, 13], fill=(244, 198, 72, 255), outline=(128, 86, 18, 255))
    d.ellipse([4, 4, 11, 11], fill=(255, 230, 126, 255), outline=(80, 192, 220, 255))
    d.line([6, 9, 6, 6], fill=(42, 68, 92, 255))
    d.line([9, 9, 9, 6], fill=(42, 68, 92, 255))
    d.point([(7, 7), (8, 7)], fill=(42, 68, 92, 255))
    save_icon("metro_token", im)

    # 13. maint_pass: Cyan magnetic spire maintenance keycard
    im, d = _make_icon_canvas()
    d.rectangle([2, 4, 13, 12], fill=(44, 168, 214, 255), outline=(16, 68, 96, 255))
    d.rectangle([3, 6, 12, 7], fill=(24, 34, 48, 255))
    d.rectangle([4, 9, 7, 11], fill=(250, 214, 84, 255))
    d.line([9, 10, 12, 10], fill=(224, 250, 255, 255))
    save_icon("maint_pass", im)

    # 14. mayor_dossier: Thick secret folder with red CONFIDENTIAL band
    im, d = _make_icon_canvas()
    d.rectangle([2, 4, 13, 13], fill=(218, 178, 112, 255), outline=(104, 72, 34, 255))
    d.rectangle([3, 2, 8, 4], fill=(218, 178, 112, 255), outline=(104, 72, 34, 255))
    d.rectangle([4, 7, 11, 10], fill=(216, 48, 62, 255))
    d.line([5, 8, 10, 8], fill=(255, 240, 224, 255))
    save_icon("mayor_dossier", im)

    # 15. insulated_wrench: Steel wrench wrapped tightly in yellow rubber!
    im, d = _make_icon_canvas()
    d.line([3, 13, 8, 8], fill=(248, 206, 46, 255), width=4)
    d.line([8, 8, 11, 5], fill=(210, 225, 240, 255), width=3)
    d.ellipse([9, 2, 14, 7], fill=(175, 194, 212, 255), outline=(48, 58, 72, 255))
    d.rectangle([11, 2, 14, 5], fill=(0, 0, 0, 0))
    d.point([(4, 12), (6, 10)], fill=(170, 120, 14, 255))
    save_icon("insulated_wrench", im)

    # 16. wiretap_clamp: Sparking copper alligator wiretap clamp
    im, d = _make_icon_canvas()
    d.polygon([(3, 11), (10, 4), (13, 7), (6, 14)], fill=(224, 128, 56, 255), outline=(92, 42, 16, 255))
    d.line([2, 13, 5, 10], fill=(218, 48, 64, 255), width=2)
    d.point([(12, 3), (14, 5), (10, 2)], fill=(96, 240, 255, 255))
    save_icon("wiretap_clamp", im)

    # 17. zen_mist: Pastel lavender-mint pressurized chamomile spray can
    im, d = _make_icon_canvas()
    d.rectangle([5, 5, 11, 14], fill=(142, 224, 198, 255), outline=(42, 104, 88, 255))
    d.rectangle([6, 3, 10, 5], fill=(240, 246, 252, 255), outline=(90, 100, 120, 255))
    d.ellipse([6, 8, 10, 12], fill=(252, 226, 118, 255), outline=(255, 255, 255, 255))
    d.point([(12, 3), (14, 2), (13, 5)], fill=(210, 255, 236, 230))
    save_icon("zen_mist", im)

    # 18. music_box: Ornate wind-up brass Geneva music box with musical note
    im, d = _make_icon_canvas()
    d.rectangle([2, 6, 12, 13], fill=(198, 144, 56, 255), outline=(92, 58, 18, 255))
    d.rectangle([3, 7, 11, 12], fill=(238, 192, 92, 255))
    d.line([12, 9, 14, 9], fill=(244, 210, 118, 255))
    d.line([14, 7, 14, 11], fill=(244, 210, 118, 255))
    d.line([7, 2, 7, 5], fill=(110, 242, 255, 255))
    d.line([7, 2, 10, 3], fill=(110, 242, 255, 255))
    d.point([(6, 5), (9, 5)], fill=(110, 242, 255, 255))
    save_icon("music_box", im)

    # 19. spa_rig: Combined Swiss music box + chamomile spray (duct-taped!)
    im, d = _make_icon_canvas()
    d.rectangle([2, 6, 9, 13], fill=(238, 192, 92, 255), outline=(92, 58, 18, 255))
    d.rectangle([9, 4, 14, 13], fill=(142, 224, 198, 255), outline=(42, 104, 88, 255))
    d.rectangle([2, 9, 14, 11], fill=(176, 184, 198, 255))  # duct tape!
    d.point([(5, 3), (7, 2), (12, 2), (14, 1)], fill=(255, 192, 242, 255))
    save_icon("spa_rig", im)

    # 20. rooftop_keycard: Gold-and-magenta VIP Rooftop Security Card
    im, d = _make_icon_canvas()
    d.rectangle([2, 4, 13, 12], fill=(244, 192, 78, 255), outline=(126, 74, 18, 255))
    d.rectangle([3, 6, 12, 7], fill=(214, 58, 138, 255))
    d.rectangle([4, 9, 7, 11], fill=(102, 240, 255, 255))
    d.line([9, 10, 12, 10], fill=(92, 54, 16, 255))
    save_icon("rooftop_keycard", im)

    # 21. master_pendulum: Gleaming 1924 Swiss Master Pendulum Regulator!
    im, d = _make_icon_canvas()
    d.ellipse([5, 1, 10, 5], fill=(244, 198, 92, 255), outline=(112, 72, 18, 255))
    d.line([7, 5, 7, 10], fill=(255, 232, 140, 255), width=2)
    d.ellipse([4, 9, 11, 15], fill=(244, 198, 92, 255), outline=(112, 72, 18, 255))
    d.ellipse([6, 11, 9, 13], fill=(112, 244, 255, 255))
    d.point([(2, 7), (13, 7), (3, 13)], fill=(255, 246, 184, 255))
    save_icon("master_pendulum", im)


# =============================================================================
# 2. COLOR-STYLED CAST SPRITES & PORTRAITS (PRESERVING EXACT FRAME GEOMETRY)
# =============================================================================

def _shift_sprite_palette(src_name: str, dst_name: str, hue_shift: float, sat_mult: float = 1.0, val_mult: float = 1.0, keep_skin: bool = True) -> None:
    """Create a palette-shifted .vimg sprite/portrait while keeping human skin tones natural."""
    im = load_vimg(ROMFS_DIR / src_name)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            # Preserve warm human skin highlights, midtones, shadows & hair browns
            is_skin = keep_skin and (
                ((hh <= 0.14 or hh >= 0.94) and ss <= 0.78 and vv >= 0.20)
                or (r > g + 12 and g > b + 6 and r > 75)
            )
            is_dark = vv < 0.16 or ss < 0.12
            if not is_skin and not is_dark:
                nh = (hh + hue_shift) % 1.0
                ns = min(1.0, max(0.0, ss * sat_mult))
                nv = min(1.0, max(0.0, vv * val_mult))
                nr, ng, nb = colorsys.hsv_to_rgb(nh, ns, nv)
                px[x, y] = (int(nr * 255), int(ng * 255), int(nb * 255), a)
    save_vimg(im, ASSETS_DIR / dst_name)


def generate_cast_assets() -> None:
    """Bake studio-grade HD 720p hand-painted character sprites & 168x168 portraits."""
    bake_hd_cast()


# =============================================================================
# 3. BAKE HD RGB24 .VIMG BACKGROUNDS FROM RAW PAINTED ART
# =============================================================================

BG_MAP = {
    "bg_cs_title": (1280, 720),
    "bg_cs_alley": (1280, 522),
    "bg_cs_lobby": (1280, 522),
    "bg_cs_noodle": (1280, 522),
    "bg_cs_pawn": (1280, 522),
    "bg_cs_subway": (1280, 522),
    "bg_cs_omnipost": (1280, 522),
    "bg_cs_basement": (1280, 522),
    "bg_cs_penthouse": (1280, 522),
    "bg_cs_rooftop": (1280, 522),
}


def _biased_cover_crop(img: Image.Image, target_w: int, target_h: int, anchor_y: float = 0.58) -> Image.Image:
    sw, sh = img.size
    target_aspect = target_w / target_h
    src_aspect = sw / sh
    if src_aspect > target_aspect:
        new_w = int(round(sh * target_aspect))
        left = (sw - new_w) // 2
        box = (left, 0, left + new_w, sh)
    else:
        new_h = int(round(sw / target_aspect))
        slack = sh - new_h
        top = int(round(slack * anchor_y))
        top = max(0, min(slack, top))
        box = (0, top, sw, top + new_h)
    return img.crop(box)


def bake_hd_backgrounds() -> List[str]:
    missing: List[str] = []
    # Vertical crop anchors tailored per painting so ceilings/signs and walkable floors both shine!
    anchors = {
        "bg_cs_title": 0.50,
        "bg_cs_alley": 0.56,
        "bg_cs_lobby": 0.60,
        "bg_cs_noodle": 0.58,
        "bg_cs_pawn": 0.58,
        "bg_cs_subway": 0.60,
        "bg_cs_omnipost": 0.52,
        "bg_cs_basement": 0.55,
        "bg_cs_penthouse": 0.58,
        "bg_cs_rooftop": 0.54,
    }
    for stem, (tw, th) in BG_MAP.items():
        src = None
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            cand = RAW_ART_DIR / f"{stem}{ext}"
            if cand.is_file():
                src = cand
                break
        if src is None:
            missing.append(str(RAW_ART_DIR / f"{stem}.png"))
            continue
        with Image.open(src) as im:
            rgb = _biased_cover_crop(im.convert("RGB"), tw, th, anchors.get(stem, 0.56)).resize((tw, th), Image.Resampling.LANCZOS)
            rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
            rgb = ImageEnhance.Color(rgb).enhance(1.06)
            save_vimg_rgb24(rgb, ASSETS_DIR / f"{stem}.vimg")
    return missing


# =============================================================================
# 4. COMPLETE BLUEPRINT FOR "CONTRE SIGNATURE" (FRENCH)
# =============================================================================

def build_blueprint() -> dict:
    return {
        "id": "contre_signature",
        "title": "Contre Signature",
        "eyebrow": "SECTEUR 9 - NÉO-VERVEINE",
        "subtitle": "UNE COMÉDIE CYBERPUNK-NOIRE & BUREAUCRATIQUE",
        "tagline": "9 LIEUX - 14 MINUTES VOLÉES - UN COLIS QUI RONRONNE",
        "theme": "neon_alley",
        "lang": "fr",
        "playerActor": "artie",
        "startScene": "raindrop_alley",
        "startSpawn": [204, 154],
        "titleMusic": "noir_title",
        "victoryMusic": "noir_victory",
        "titleBackground": "bg_cs_title.vimg",
        "introLines": [
            "01h15 sur Ruelle Pluie-Fine. Dix mètres de la Flèche de Verre. Un dernier colis sur mon bordereau, et je rentre oublier que mon patron est un algorithme.",
            "OmniPoste vient de me prévenir : sans la signature physique à l'encre de la Baronne Vexia avant 06h00, ma retraite est convertie en bons d'achat de NutriPâte Saveur Neutre.",
            "Et cette boîte sous mon manteau ronronne en si bémol. Entrons, récupérons ce paraphe, et ne posons aucune question."
        ],
        "progressFlags": [
            "fixed_kettle",
            "got_valid_badge",
            "elevator_powered",
            "won_duel",
            "got_signature",
            "restored_city_time"
        ],
        "ending": {
            "background": "bg_cs_title.vimg",
            "title": "CONTRAT REMPLI !",
            "body": "Le Balancier de 1924 rétablit l'heure juste sur Néo-Verveine ! L'arnaque de Vane s'effondre, la retraite d'Artie est sauvée — et avec 4,50 crédits de pourboire, cap vers une aube ponctuelle !",
            "leftPortrait": "artie",
            "rightPortrait": "vexia",
            "centerSymbol": "*"
        },
        "defaults": {
            "defaultAction": "Belle initiative. Tragiquement, il ne se passe rien.",
            "defaultCombine": "J'ai déjà tenté des bricolages douteux sur mon scooter, mais ces deux-là ne vont pas ensemble.",
            "defaultExitItem": "Pas besoin d'équiper mon inventaire sur l'encadrement, je peux juste passer par là.",
            "defaultExitClose": "Laissons-la ouverte : j'ai déjà assez d'obstacles administratifs cette nuit.",
            "defaultExitPickup": "Mon contrat OmniPoste m'interdit formellement d'empocher les murs porteurs.",
            "defaultExitTalk": "J'ai déjà essayé de négocier avec une porte. Elle était mieux syndiquée que moi.",
            "defaultHint": "Explore tout le Secteur 9, inspecte chaque objet et parle à tous les habitants !"
        },
        "actors": [
            {
                "id": "artie",
                "name": "ARTIE PLUME",
                "sprite": "spr_artie.vimg",
                "frameW": 108,
                "frameH": 168,
                "displayW": 38,
                "displayH": 58,
                "portrait": "port_artie.vimg",
                "speechColor": [244, 248, 255],
                "borderColor": [96, 224, 248],
                "portraitRight": False,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 4.8,
                "idleAltThreshold": 4.0,
                "talkFrame": 10,
                "walkFrames": [2, 3, 4, 5, 6, 7, 8, 9],
                "duelFrame": 11,
                "speechOffsetY": -74
            },
            {
                "id": "marv",
                "name": "M.A.R.V.-9",
                "sprite": "spr_marv.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_marv.vimg",
                "speechColor": [154, 242, 255],
                "borderColor": [74, 204, 236],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 5.0,
                "idleAltThreshold": 4.2,
                "talkFrame": 2,
                "speechPos": [296, 52]
            },
            {
                "id": "mako",
                "name": "CHEF MAKO",
                "sprite": "spr_mako.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_mako.vimg",
                "speechColor": [255, 212, 134],
                "borderColor": [248, 128, 72],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 5.0,
                "idleAltThreshold": 4.2,
                "talkFrame": 2,
                "speechPos": [266, 52]
            },
            {
                "id": "grigori",
                "name": "VIEUX GRIGORI",
                "sprite": "spr_grigori.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_grigori.vimg",
                "speechColor": [255, 232, 168],
                "borderColor": [224, 174, 82],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 5.2,
                "idleAltThreshold": 4.2,
                "talkFrame": 2,
                "speechPos": [262, 52]
            },
            {
                "id": "trixie",
                "name": "TRIXIE",
                "sprite": "spr_trixie.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_trixie.vimg",
                "speechColor": [255, 152, 224],
                "borderColor": [238, 86, 198],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 4.0,
                "idleAltThreshold": 3.2,
                "talkFrame": 2,
                "speechPos": [146, 52]
            },
            {
                "id": "brenda",
                "name": "BRENDA (RH)",
                "sprite": "spr_brenda.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_brenda.vimg",
                "speechColor": [204, 246, 212],
                "borderColor": [132, 212, 156],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 5.6,
                "idleAltThreshold": 4.6,
                "talkFrame": 2,
                "speechPos": [216, 62]
            },
            {
                "id": "crumb",
                "name": "ME V. CRUMB",
                "sprite": "spr_crumb.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_crumb.vimg",
                "speechColor": [255, 206, 118],
                "borderColor": [228, 134, 255],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 0,
                "talkFrame": 1,
                "duelFrame": 2,
                "duelAttackFrame": 2,
                "duelHitFrame": 3,
                "speechPos": [208, 72]
            },
            {
                "id": "vexia",
                "name": "BARONNE VEXIA",
                "sprite": "spr_vexia.vimg",
                "frameW": 96,
                "frameH": 168,
                "displayW": 34,
                "displayH": 58,
                "portrait": "port_vexia.vimg",
                "speechColor": [168, 255, 208],
                "borderColor": [82, 234, 156],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 4.8,
                "idleAltThreshold": 3.8,
                "talkFrame": 2,
                "speechPos": [212, 50]
            },
            {
                "id": "roucoul",
                "name": "ROUCOUL",
                "sprite": "spr_roucoul.vimg",
                "frameW": 60,
                "frameH": 72,
                "displayW": 14,
                "displayH": 17,
                "portrait": "",
                "speechColor": [164, 232, 255],
                "borderColor": [255, 86, 98],
                "portraitRight": False,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 2.8,
                "idleAltThreshold": 2.3,
                "talkFrame": 1,
                "speechPos": [202, 46]
            },
            {
                "id": "aura",
                "name": "A.U.R.A.",
                "sprite": "",
                "frameW": 16,
                "frameH": 16,
                "portrait": "",
                "speechColor": [255, 198, 242],
                "borderColor": [244, 128, 224],
                "portraitRight": True,
                "speechPos": [213, 44]
            }
        ],
        "items": [
            {
                "id": "parcel_zero",
                "name": "Colis Zéro",
                "icon": "icon_parcel_zero.vimg",
                "examine": "Lourde caisse doublée de velours qui ronronne en si bémol. Étiquette : « Baronne Vexia Vance, Penthouse 99. FRAGILE. NE PAS SECOUER. NE PAS COMPLIMENTER. »"
            },
            {
                "id": "clipboard",
                "name": "Bordereau OmniPoste",
                "icon": "icon_clipboard.vimg",
                "examine": "Formulaire 88-B : Preuve de Livraison Physique. Case signature désespérément vide. Sans paraphe à l'encre avant 06h00, adieu ma retraite."
            },
            {
                "id": "signed_clipboard",
                "name": "Bordereau Signé !",
                "icon": "icon_signed_clipboard.vimg",
                "examine": "La magnifique signature cursive à l'encre véritable de la Baronne Vexia ! Ma retraite est sauvée — adieu pour toujours, NutriPâte Saveur Neutre !"
            },
            {
                "id": "expired_badge",
                "name": "Badge Expiré",
                "icon": "icon_expired_badge.vimg",
                "examine": "Badge Coursier Diplomatique Classe 4. Valable jusqu'à 01h00. Expiré depuis 15 minutes à cause de l'Heure d'Été Dynamique du Maire Vane."
            },
            {
                "id": "valid_badge",
                "name": "Badge Validé",
                "icon": "icon_valid_badge.vimg",
                "examine": "Badge Coursier Classe 4 fraîchement tamponné au laiton par Superviseuse Brenda ! Valable jusqu'à 05h00 du matin."
            },
            {
                "id": "parking_ticket",
                "name": "PV Impossible",
                "icon": "icon_parking_ticket.vimg",
                "examine": "Contravention municipale : « Émis à 01h02 pour dépassement constaté à 01h15. » Preuve irréfutable d'un paradoxe horaire municipal !"
            },
            {
                "id": "steel_wrench",
                "name": "Clé à Molette",
                "icon": "icon_steel_wrench.vimg",
                "examine": "Solide clé à molette en acier nu tirée de mon scooter. Parfaite pour boulonner — terrible pour toucher de la haute tension à mains nues."
            },
            {
                "id": "faraday_wrap",
                "name": "Toile Faraday",
                "icon": "icon_faraday_wrap.vimg",
                "examine": "Toile de cuivre tressée anti-ondes offerte par le Vieux Grigori. Bloque net n'importe quel signal Wi-Fi municipal truqué."
            },
            {
                "id": "ticket_002",
                "name": "Ticket #0042",
                "icon": "icon_ticket_002.vimg",
                "examine": "Le légendaire Ticket de File #0042 abandonné par Chef Mako chez OmniPoste ! Exactement le numéro affiché au-dessus de Brenda."
            },
            {
                "id": "chili_broth",
                "name": "Bouillon Piment",
                "icon": "icon_chili_broth.vimg",
                "examine": "Thermos brûlant du Bouillon Piment-Fantôme de Chef Mako. « Fait fondre les engelures, la mauvaise humeur et l'acier municipal bas de gamme. »"
            },
            {
                "id": "rubber_gloves",
                "name": "Gants Isolants",
                "icon": "icon_rubber_gloves.vimg",
                "examine": "Gros gants jaunes en caoutchouc haute isolation récupérés dans le métro. Idéals pour isoler un outil métallique."
            },
            {
                "id": "metro_token",
                "name": "Jeton de Métro",
                "icon": "icon_metro_token.vimg",
                "examine": "Authentique Jeton de Métro à 1 crédit trouvé dans le retour-monnaie. Accepté par les vieux distributeurs de la rue."
            },
            {
                "id": "maint_pass",
                "name": "Pass Maintenance",
                "icon": "icon_maint_pass.vimg",
                "examine": "Badge magnétique de maintenance de la Flèche de Verre. Ouvre la Trappe Technique du Sous-Sol B2 dans le hall."
            },
            {
                "id": "mayor_dossier",
                "name": "Dossier Vane",
                "icon": "icon_mayor_dossier.vimg",
                "examine": "Classeur explosif de Trixie sur l'arnaque d'Heure Dynamique du Maire Vane. Sent maintenant délicieusement le piment-fantôme."
            },
            {
                "id": "insulated_wrench",
                "name": "Clé Isolée",
                "icon": "icon_insulated_wrench.vimg",
                "examine": "Ma clé à molette en acier solidement emballée dans les gants en caoutchouc. L'inspection du travail pleurerait, mais la physique valide."
            },
            {
                "id": "wiretap_clamp",
                "name": "Pince d'Écoute",
                "icon": "icon_wiretap_clamp.vimg",
                "examine": "Pince de dérivation illégale arrachée au disjoncteur B2. Plaque en laiton gravée : « CABINET CRUMB & CRUMB — N° 884-V »."
            },
            {
                "id": "zen_mist",
                "name": "Brume Camomille",
                "icon": "icon_zen_mist.vimg",
                "examine": "Aérosol « Brume Ultra-Zen Camomille — Spécial Travailleurs Précaires au Bord de l'Implosion. » Aromathérapie 100 % bio."
            },
            {
                "id": "music_box",
                "name": "Boîte à Musique",
                "icon": "icon_music_box.vimg",
                "examine": "Boîte à musique suisse en laiton prêtée par Grigori. Joue une berceuse analogique pure à 432 Hz, garantie zéro Wi-Fi."
            },
            {
                "id": "spa_rig",
                "name": "Kit Spa Fortune",
                "icon": "icon_spa_rig.vimg",
                "examine": "Une boîte à musique suisse 432 Hz scotchée à un spray de camomille bio. Le sommet absolu de l'ingénierie anti-IA bien-être."
            },
            {
                "id": "rooftop_keycard",
                "name": "Badge du Toit",
                "icon": "icon_rooftop_keycard.vimg",
                "examine": "Badge de sécurité doré échappé par Viktor Crumb dans sa fuite. Ouvre la porte blindée vers le Clocher du Toit."
            },
            {
                "id": "master_pendulum",
                "name": "Balancier 1924",
                "icon": "icon_master_pendulum.vimg",
                "examine": "Le Régulateur à Balancier Maître de 1924 de Néo-Verveine ! Haute horlogerie genevoise — ne surtout pas complimenter."
            }
        ],
        "combinations": [
            {
                "itemA": "steel_wrench",
                "itemB": "rubber_gloves",
                "actions": [
                    {"removeItem": "steel_wrench"},
                    {"removeItem": "rubber_gloves"},
                    {"addItem": "insulated_wrench"},
                    {"playSfx": "pickup"},
                    {"say": {"speaker": "artie", "text": "Et voilà : ma clé à molette bien emballée dans les gants en caoutchouc ! L'inspection du travail pleurerait, mais la physique valide !"}}
                ]
            },
            {
                "itemA": "music_box",
                "itemB": "zen_mist",
                "actions": [
                    {"removeItem": "music_box"},
                    {"removeItem": "zen_mist"},
                    {"addItem": "spa_rig"},
                    {"playSfx": "pickup"},
                    {"say": {"speaker": "artie", "text": "J'attache la boîte à musique 432 Hz à la brume de camomille bio : voici le Kit Spa de Fortune ! A.U.R.A. ne va pas résister."}}
                ]
            },
            {
                "itemA": "parcel_zero",
                "itemB": "steel_wrench",
                "actions": [
                    {"playSfx": "rimshot"},
                    {"say": {"speaker": "artie", "text": "L'étiquette dit « NE PAS SECOUER ». J'imagine que « NE PAS TABASSER À LA CLÉ À MOLETTE » est sous-entendu."}}
                ]
            },
            {
                "itemA": "parcel_zero",
                "itemB": "chili_broth",
                "actions": [
                    {"playSfx": "rimshot"},
                    {"say": {"speaker": "artie", "text": "Si je renverse du bouillon volcanique sur le colis d'une Baronne, je ne vivrai pas assez vieux pour goûter à ma NutriPâte."}}
                ]
            },
            {
                "itemA": "clipboard",
                "itemB": "chili_broth",
                "actions": [
                    {"say": {"speaker": "artie", "text": "Hmm, de la bureaucratie épicée. Toujours pas recevable comme signature à l'encre."}}
                ]
            },
            {
                "itemA": "expired_badge",
                "itemB": "steel_wrench",
                "actions": [
                    {"say": {"speaker": "artie", "text": "Je ne peux pas menacer physiquement un badge plastifié pour le rajeunir de quinze minutes. Croyez-moi, j'ai déjà essayé avec mes genoux."}}
                ]
            },
            {
                "itemA": "parking_ticket",
                "itemB": "chili_broth",
                "actions": [
                    {"say": {"speaker": "artie", "text": "Détruire un PV procure une grande paix intérieure, mais Brenda a besoin de lire cet horodatage impossible."}}
                ]
            },
            {
                "itemA": "parcel_zero",
                "itemB": "faraday_wrap",
                "actions": [
                    {"say": {"speaker": "artie", "text": "Grigori a dit que ce colis est 100 % mécanique suisse, zéro Wi-Fi. La toile Faraday sera bien plus utile sur la marmite de Mako !"}}
                ]
            }
        ],
        "scenes": [
            # =================================================================
            # SCENE 1: RUELLE PLUIE-FINE (HUB)
            # =================================================================
            {
                "id": "raindrop_alley",
                "title": "Ruelle Pluie-Fine (Secteur 9)",
                "music": "noir_alley",
                "background": "bg_cs_alley.vimg",
                "backgroundColor": [10, 14, 28],
                "walkBounds": {"minX": 24, "maxX": 402, "minY": 145, "maxY": 160},
                "walkPoly": [
                    [24, 146], [220, 146], [228, 151], [306, 151], [314, 146],
                    [402, 146], [402, 160], [24, 160]
                ],
                "scaleTop": 0.94,
                "scaleBottom": 1.08,
                "navWaypoints": [[74, 154], [164, 154], [268, 155], [354, 154]],
                "lights": [
                    {"x": 48, "y": 86, "radius": 52, "color": [255, 148, 72], "flickerAmp": 0.14, "phase": 0.4},
                    {"x": 146, "y": 92, "radius": 44, "color": [76, 226, 255], "flickerAmp": 0.10, "phase": 1.7},
                    {"x": 232, "y": 70, "radius": 40, "color": [248, 92, 188], "flickerAmp": 0.18, "phase": 2.9},
                    {"x": 382, "y": 94, "radius": 56, "color": [255, 218, 128], "flickerAmp": 0.08, "phase": 4.1}
                ],
                "particles": {
                    "count": 28,
                    "rise": False,
                    "colors": [[128, 220, 255], [220, 168, 255], [200, 236, 255]]
                },
                "actors": [
                    {"actor": "roucoul", "x": 203, "y": 75, "shadow": False, "scaleOverride": 0.94}
                ],
                "hotspots": [
                    {
                        "id": "exit_noodle",
                        "name": "Bar à Ramen (Bouillon & Octets)",
                        "box": [4, 48, 102, 92],
                        "walkTo": [56, 148],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "noodle_bar", "spawn": [368, 152], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "« Bouillon de Minuit & Octets ». L'odeur du tonkotsu arrive presque à couvrir celle de l'ozone et de la misère administrative."}}]
                        }
                    },
                    {
                        "id": "exit_subway",
                        "name": "Escaliers du Métro Secteur 9",
                        "box": [116, 48, 66, 86],
                        "walkTo": [146, 148],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "subway_concourse", "spawn": [56, 152], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Les escaliers vers le Hall du Métro Secteur 9 — et, au bout du tunnel est, le terrible Dépôt de Nuit OmniPoste."}}]
                        }
                    },
                    {
                        "id": "vending_machine",
                        "name": "Distributeur NutriPâte 3000",
                        "box": [186, 75, 36, 63],
                        "walkTo": [204, 148],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"notFlag": "bought_zen_mist"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Un distributeur NutriPâte 3000. Parfums : « Beige », « Beige Tiède », et tout en bas : « BRUME ULTRA-ZEN CAMOMILLE — 1 JETON DE MÉTRO »."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Il ne reste plus que de la NutriPâte Saveur Neutre. Pas même si on me paie."}}]
                                }}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"flag": "bought_zen_mist"}],
                                    "then": [{"say": {"speaker": "artie", "text": "J'ai déjà pris la seule chose fréquentable de cette machine."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Il exige un Jeton de Métro à 1 crédit. Ma puce bancaire OmniPoste est bloquée depuis le dernier « Mardi Micro-Taxe » du Maire."}}]
                                }}
                            ],
                            "push": [{"say": {"speaker": "artie", "text": "Je lui donne un petit coup d'épaule. Il m'affiche « AGRESSION MATÉRIELLE — AMENDE 50 CRÉDITS ». On va arrêter."}}]
                        },
                        "useItems": {
                            "metro_token": [
                                {"if": {
                                    "when": [{"flag": "bought_zen_mist"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Le bac à camomille est vide maintenant."}}],
                                    "else": [
                                        {"removeItem": "metro_token"},
                                        {"addItem": "zen_mist"},
                                        {"setFlag": "bought_zen_mist"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "CLING ! VRRRR ! CLONK ! Une bombe de « Brume Ultra-Zen Camomille — Pour Travailleurs Précaires au Bord de l'Implosion » ! Ça sent le spa de milliardaire."}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "roucoul_hs",
                        "name": "Roucoul (Pigeon-Drone)",
                        "box": [192, 54, 22, 20],
                        "walkTo": [204, 148],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Un pigeon gris dodu, totalement immobile — sauf pour la petite LED rouge qui clignote sous son aile et le code-barres gravé sur son bec."}}],
                            "pick_up": [{"say": {"speaker": "artie", "text": "Pas envie de me faire picorer par un drone municipal à bec en titane. Ma mutuelle ne couvre que les coupures de papier."}}],
                            "talk_to": [
                                {"incCounter": "roucoul_chat"},
                                {"if": {
                                    "when": [{"counterMod": {"name": "roucoul_chat", "mod": 3, "eq": 1}}],
                                    "then": [
                                        {"say": {"speaker": "artie", "text": "Salut l'ami. Nuit difficile ?"}},
                                        {"say": {"speaker": "roucoul", "text": "ROU-ROU. JE SUIS UN CITOYEN AVIAIRE 100 % ORGANIQUE. NE PAS INSPECTER MON COMPARTIMENT À PILES. ROU-ROU."}},
                                        {"say": {"speaker": "artie", "text": "Compris. Continue ton incroyable travail d'oiseau."}}
                                    ],
                                    "else": [
                                        {"if": {
                                            "when": [{"counterMod": {"name": "roucoul_chat", "mod": 3, "eq": 2}}],
                                            "then": [
                                                {"say": {"speaker": "artie", "text": "Petite question : c'est le Maire Vane qui t'envoie espionner cette ruelle ?"}},
                                                {"say": {"speaker": "roucoul", "text": "NÉGATIF. JE CHERCHE DES UNITÉS-PAIN. AU PASSAGE, MERCI DE NE PAS ENTRER À LA FLÈCHE AVEC DES COLIS NON DÉCLARÉS. ROU-ROU."}},
                                                {"say": {"speaker": "artie", "text": "Discret comme un parpaing dans un pare-brise."}}
                                            ],
                                            "else": [
                                                {"say": {"speaker": "roucoul", "text": "ROU-ROU. MA GARANTIE A EXPIRÉ QUAND L'HORLOGE A SAUTÉ. JE FAIS DÉSORMAIS DE LA DÉMISSION SILENCIEUSE. ROU-ROU."}},
                                                {"say": {"speaker": "artie", "text": "Franchement ? Respect."}}
                                            ]
                                        }}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "clock_post",
                        "name": "Horloge Municipale",
                        "box": [224, 24, 32, 118],
                        "walkTo": [238, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"say": {"speaker": "artie", "text": "L'Horloge Numérique du Secteur 9. Elle vient de sauter de 01h15 à 01h18, d'hésiter, puis de bondir à 01h21. Le Maire Vane appelle ça « l'Heure d'Été Dynamique »."}}
                            ],
                            "push": [{"say": {"speaker": "artie", "text": "J'adorerais reculer mon service d'une heure, mais elle est scellée dans du béton armé."}}],
                            "use": [{"say": {"speaker": "artie", "text": "Impossible à régler d'ici : tout le quartier est piloté depuis le Chronomètre Civique au sommet de la Flèche de Verre."}}]
                        }
                    },
                    {
                        "id": "scooter",
                        "name": "Scooter OmniPoste",
                        "box": [254, 96, 48, 48],
                        "walkTo": [278, 155],
                        "defaultVerb": "open",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"notFlag": "looted_scooter"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Mon fidèle OmniScoot 2019. Coincé par un sabot jaune municipal et un PV tout frais ! Je me suis garé à 00h59 ! Voyons voir ce PV et ma sacoche à outils..."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Mon pauvre scooter immobilisé par dix kilos d'acier jaune. Retour à la marche à pied, comme au XIXe siècle."}}]
                                }}
                            ],
                            "pick_up": [
                                {"if": {
                                    "when": [{"notFlag": "looted_scooter"}],
                                    "then": [
                                        {"setFlag": "looted_scooter"},
                                        {"addItem": "parking_ticket"},
                                        {"addItem": "steel_wrench"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "Lisons ce chef-d'œuvre : « Émis à 01h02 pour dépassement constaté à 01h15. » Ils m'ont verbalisé treize minutes dans le futur ! Je garde ce PV — et je prends ma clé à molette sous la selle !"}}
                                    ],
                                    "else": [{"say": {"speaker": "artie", "text": "J'ai déjà pris le PV impossible et ma clé à molette. Le sabot, lui, pèse trop lourd pour mes poches."}}]
                                }}
                            ],
                            "open": [
                                {"triggerHotspot": {"hotspot": "scooter", "verb": "pick_up"}}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"notFlag": "looted_scooter"}],
                                    "then": [{"triggerHotspot": {"hotspot": "scooter", "verb": "pick_up"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Pas près de démarrer avec ce sabot jaune sur la roue avant."}}]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "exit_lobby",
                        "name": "Hall de la Flèche de Verre",
                        "box": [316, 46, 98, 102],
                        "walkTo": [364, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Les portes monumentales de la Flèche de Verre. Penthouse 99 est tout en haut — le seul endroit entre moi et ma retraite."}}],
                            "walk_to": [
                                {"playSfx": "door"},
                                {"enterScene": {"scene": "spire_lobby", "spawn": [64, 152], "facingLeft": False}},
                                {"if": {
                                    "when": [{"notFlag": "heard_intercom_hook"}],
                                    "then": [
                                        {"setFlag": "heard_intercom_hook"},
                                        {"playSfx": "rimshot"},
                                        {"say": {"speaker": "vexia", "text": "—KZZT— Le hall ?! M.A.R.V. ?! C'est mon coursier OmniPoste ?! NE LAISSEZ PAS ce petit avocat huileux toucher au Colis Zéro !"}},
                                        {"say": {"speaker": "aura", "text": "Doux rappel, Baronne : dépasser 62 décibels ajoute quinze minutes à votre Pause Bien-Être. Inspirons la paix, expirons le contentieux."}},
                                        {"say": {"speaker": "vexia", "text": "A.U.R.A., JE VAIS TE DÉBRANCHER AU COUTEAU À BEURRE— —KZZT—"}},
                                        {"say": {"speaker": "marv", "text": "Bonsoir, Monsieur ! Veuillez ignorer les hurlements apaisants du Penthouse 99. Bienvenue à la Flèche de Verre !"}},
                                        {"say": {"speaker": "artie", "text": "...Eh bien, voilà une livraison qui s'annonce tout en douceur."}}
                                    ]
                                }}
                            ],
                            "open": [{"triggerHotspot": {"hotspot": "exit_lobby", "verb": "walk_to"}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 2: HALL DE LA FLÈCHE DE VERRE
            # =================================================================
            {
                "id": "spire_lobby",
                "title": "Hall de la Flèche de Verre",
                "music": "noir_lounge",
                "background": "bg_cs_lobby.vimg",
                "backgroundColor": [14, 18, 34],
                "walkBounds": {"minX": 26, "maxX": 398, "minY": 144, "maxY": 168},
                "walkPoly": [
                    [26, 156], [62, 144], [258, 144], [268, 151], [346, 151],
                    [358, 148], [398, 156], [398, 168], [26, 168]
                ],
                "scaleTop": 1.06,
                "scaleBottom": 1.24,
                "navWaypoints": [[72, 156], [186, 156], [296, 158], [372, 158]],
                "lights": [
                    {"x": 212, "y": 76, "radius": 62, "color": [255, 212, 124], "flickerAmp": 0.06, "phase": 0.5},
                    {"x": 312, "y": 98, "radius": 46, "color": [82, 232, 255], "flickerAmp": 0.12, "phase": 2.1}
                ],
                "particles": {
                    "count": 14,
                    "rise": True,
                    "colors": [[255, 226, 148], [142, 238, 255]]
                },
                "actors": [
                    {"actor": "marv", "x": 312, "y": 154, "flipH": True}
                ],
                "hotspots": [
                    {
                        "id": "exit_alley_from_lobby",
                        "name": "Sortie vers Ruelle Pluie-Fine",
                        "box": [4, 42, 56, 118],
                        "walkTo": [48, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "raindrop_alley", "spawn": [364, 150], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "La pluie chaude et les néons de Ruelle Pluie-Fine m'attendent dehors."}}]
                        }
                    },
                    {
                        "id": "intercom",
                        "name": "Interphone du Penthouse",
                        "box": [110, 62, 24, 48],
                        "walkTo": [122, 150],
                        "defaultVerb": "use",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Un interphone mural en laiton relié au Penthouse 99. Le voyant clignote en rose « PAUSE BIEN-ÊTRE »."}}],
                            "use": [
                                {"if": {
                                    "when": [{"flag": "freed_vexia"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Plus besoin d'interphone : la Baronne est libre là-haut !"}}],
                                    "else": [
                                        {"say": {"speaker": "artie", "text": "Baronne Vexia ? C'est Arthur Plume, OmniPoste. J'ai votre boîte qui ronronne !"}},
                                        {"say": {"speaker": "aura", "text": "Merci d'appeler le Penthouse 99. La Baronne profite d'une sérénité obligatoire. Veuillez laisser un message calme."}},
                                        {"say": {"speaker": "vexia", "text": "(au loin) MONTEZ VITE, ARTHUR ! CRUMB A COUPÉ L'ASCENSEUR AU SOUS-SOL B2 ! ET NE SECOUEZ PAS LA BOÎTE !"}},
                                        {"say": {"speaker": "aura", "text": "Oh là là. Quinze minutes de camomille supplémentaires."}}
                                    ]
                                }}
                            ],
                            "talk_to": [{"triggerHotspot": {"hotspot": "intercom", "verb": "use"}}]
                        }
                    },
                    {
                        "id": "ficus",
                        "name": "Ficus en Plastique",
                        "box": [136, 48, 34, 84],
                        "walkTo": [154, 150],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Un ficus en plastique de créateur à 900 crédits. Il a encore son étiquette « Fabriqué en Secteur 4 » et une meilleure posture que moi."}}],
                            "pick_up": [{"say": {"speaker": "artie", "text": "J'ai déjà un colis suisse sous le bras, pas la place pour un arbre synthétique."}}]
                        }
                    },
                    {
                        "id": "elevator",
                        "name": "Ascenseur VIP (Penthouse 99)",
                        "box": [166, 44, 92, 102],
                        "walkTo": [212, 148],
                        "defaultVerb": "use",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "elevator_powered"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Les portes en laiton brillent enfin au vert ! Direction Penthouse 99 !"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Portes en laiton brossé, voyant rouge : « ERR 503 — PLUS DE COURANT. DISJONCTEUR SOUS-SOL B2 COUPÉ. » Quelqu'un ne voulait vraiment pas de visite."}}]
                                }}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"notFlag": "badge_verified"}],
                                    "then": [
                                        {"say": {"speaker": "marv", "text": "Mille excuses, Monsieur ! Le règlement interdit aux doigts non accrédités d'effleurer les boutons en laiton. Badge Coursier Classe 4 valide exigé !"}}
                                    ],
                                    "else": [
                                        {"if": {
                                            "when": [{"notFlag": "elevator_powered"}],
                                            "then": [
                                                {"playSfx": "click"},
                                                {"say": {"speaker": "artie", "text": "Un petit « bzzzt » pathétique. Aucun courant — il faut que je descende au Sous-Sol B2 réparer le disjoncteur !"}}
                                            ],
                                            "else": [
                                                {"playSfx": "door"},
                                                {"enterScene": {"scene": "penthouse_foyer", "spawn": [68, 152], "facingLeft": False}},
                                                {"if": {
                                                    "when": [{"notFlag": "met_crumb"}],
                                                    "then": [
                                                        {"setFlag": "met_crumb"},
                                                        {"say": {"speaker": "crumb", "text": "Tiens donc. Le petit livreur — et vous avez réarmé mon disjoncteur. Comme c'est délicieusement prolétaire."}},
                                                        {"say": {"speaker": "vexia", "text": "Arthur ! Ne l'écoutez pas ! Il m'a coincée dans cette prison-spa avec une injonction bidon !"}},
                                                        {"say": {"speaker": "aura", "text": "Rappel, Baronne : traiter vos invités de « fouines en mocassins » prolonge votre séance de dix minutes sereines."}},
                                                        {"say": {"speaker": "crumb", "text": "Remettez-moi le Colis Zéro, Plume ! Un pas de plus vers cette porte et je vous ensevelis sous des mises en demeure !"}},
                                                        {"say": {"speaker": "artie", "text": "Écoutez, Maître, ma retraite est en jeu. Vous voulez cette boîte ? Parlons petites lignes."}}
                                                    ]
                                                }}
                                            ]
                                        }}
                                    ]
                                }}
                            ],
                            "open": [{"triggerHotspot": {"hotspot": "elevator", "verb": "use"}}],
                            "walk_to": [{"triggerHotspot": {"hotspot": "elevator", "verb": "use"}}]
                        },
                        "useItems": {
                            "valid_badge": [
                                {"if": {
                                    "when": [{"notFlag": "badge_verified"}],
                                    "then": [{"startDialogue": "dlg_marv"}],
                                    "else": [{"triggerHotspot": {"hotspot": "elevator", "verb": "use"}}]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "marv_hs",
                        "name": "M.A.R.V.-9 (Androïde Sécurité)",
                        "box": [294, 84, 38, 70],
                        "walkTo": [270, 154],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "M.A.R.V.-9, androïde de sécurité chromé. Programme n°1 : sourire poliment. Programme n°2 : ruiner les nuits des livreurs."}}],
                            "talk_to": [{"startDialogue": "dlg_marv"}]
                        },
                        "useItems": {
                            "expired_badge": [
                                {"say": {"speaker": "marv", "text": "*BIP-BZZT !* Oh, tragédie ! Votre badge a expiré à 01h00. Faites-le tamponner au Dépôt OmniPoste par le Hall du Métro !"}}
                            ],
                            "valid_badge": [
                                {"if": {
                                    "when": [{"notFlag": "badge_verified"}],
                                    "then": [
                                        {"setFlag": "badge_verified"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "Et boum ! Fraîchement tamponné par Superviseuse Brenda en personne."}},
                                        {"say": {"speaker": "marv", "text": "*DING !* Splendide ! Appel de l'Ascenseur VIP... *BZZZT-CLONK !* Oh, embarras ! Erreur 503 : le disjoncteur du Sous-Sol B2 est coupé !"}},
                                        {"say": {"speaker": "marv", "text": "Maître Viktor Crumb est monté à 00h55 avec un gros rouleau de cuivre ! Hélas, la Trappe B2 à droite exige un Pass Maintenance."}}
                                    ],
                                    "else": [{"say": {"speaker": "marv", "text": "Votre accréditation brille toujours de mille feux, Coursier Plume !"}}]
                                }}
                            ],
                            "parcel_zero": [
                                {"say": {"speaker": "marv", "text": "Maître Crumb m'a ordonné de confisquer toute « caisse en velours ». Heureusement, la vôtre est « doublée de velours » — nuance juridique capitale !"}}
                            ]
                        }
                    },
                    {
                        "id": "service_hatch",
                        "name": "Trappe Technique (Sous-Sol B2)",
                        "box": [354, 72, 64, 78],
                        "walkTo": [368, 152],
                        "defaultVerb": "open",
                        "isExit": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Une lourde trappe en acier : « SOUS-SOL B2 — DISJONCTEURS & CŒUR DOMOTIQUE ». Lecteur magnétique sur le côté."}}],
                            "open": [
                                {"if": {
                                    "when": [{"flag": "unlocked_hatch"}],
                                    "then": [
                                        {"playSfx": "door"},
                                        {"enterScene": {"scene": "server_basement", "spawn": [68, 152], "facingLeft": False}}
                                    ],
                                    "else": [
                                        {"if": {
                                            "when": [{"hasItem": "maint_pass"}],
                                            "then": [
                                                {"setFlag": "unlocked_hatch"},
                                                {"playSfx": "door"},
                                                {"say": {"speaker": "marv", "text": "*BIP-BIP !* Pass Maintenance accepté ! Attention à votre tête sur les tuyaux illégalement brûlants, Monsieur !"}},
                                                {"enterScene": {"scene": "server_basement", "spawn": [68, 152], "facingLeft": False}}
                                            ],
                                            "else": [
                                                {"say": {"speaker": "marv", "text": "Oh, navré jusqu'aux circuits, Monsieur ! Seul un porteur de Pass Maintenance peut descendre au Sous-Sol B2."}}
                                            ]
                                        }}
                                    ]
                                }}
                            ],
                            "walk_to": [{"triggerHotspot": {"hotspot": "service_hatch", "verb": "open"}}],
                            "use": [{"triggerHotspot": {"hotspot": "service_hatch", "verb": "open"}}]
                        },
                        "useItems": {
                            "maint_pass": [{"triggerHotspot": {"hotspot": "service_hatch", "verb": "open"}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 3: BOUILLON DE MINUIT & OCTETS (NOODLE BAR)
            # =================================================================
            {
                "id": "noodle_bar",
                "title": "Bouillon de Minuit & Octets",
                "music": "noir_lounge",
                "background": "bg_cs_noodle.vimg",
                "backgroundColor": [26, 14, 12],
                "walkBounds": {"minX": 28, "maxX": 398, "minY": 144, "maxY": 168},
                "walkPoly": [
                    [28, 146], [160, 144], [174, 150], [348, 150], [360, 146],
                    [398, 152], [398, 168], [28, 168]
                ],
                "scaleTop": 1.18,
                "scaleBottom": 1.38,
                "navWaypoints": [[62, 156], [170, 156], [280, 156], [368, 156]],
                "lights": [
                    {"x": 208, "y": 54, "radius": 68, "color": [255, 168, 76], "flickerAmp": 0.10, "phase": 0.8},
                    {"x": 112, "y": 78, "radius": 44, "color": [255, 118, 72], "flickerAmp": 0.12, "phase": 2.3}
                ],
                "particles": {
                    "count": 20,
                    "rise": True,
                    "colors": [[255, 232, 200], [255, 198, 142]]
                },
                "actors": [
                    {"actor": "mako", "x": 286, "y": 154, "flipH": True}
                ],
                "hotspots": [
                    {
                        "id": "exit_pawn",
                        "name": "Porte Arrière (Tic-Tac Brocante)",
                        "box": [24, 16, 56, 126],
                        "walkTo": [56, 152],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "pawn_shop", "spawn": [368, 154], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Une porte en fer étroite décorée d'une petite montre à gousset en laiton. Mène chez Tic-Tac Brocante & Curiosités."}}]
                        }
                    },
                    {
                        "id": "corkboard",
                        "name": "Tableau d'Affichage",
                        "box": [104, 16, 74, 76],
                        "walkTo": [140, 150],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"say": {"speaker": "artie", "text": "Des tracts épinglés : « CHAT PERDU (Répond au nom de Dépréciation) », « CONDUIT CRYO EN FUITE PRÈS DU CASIER #19 AU MÉTRO — NE PAS LÉCHER »."}},
                                {"say": {"speaker": "artie", "text": "Et un fanzine dessiné à la main par Trixie : « QUI A VOLÉ 14 MINUTES ?! — Rendez-vous dans le Hall du Métro ! »"}}
                            ]
                        }
                    },
                    {
                        "id": "soup_kettle",
                        "name": "Marmite Connectée IntelliBouillon",
                        "box": [184, 28, 48, 60],
                        "walkTo": [208, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "fixed_kettle"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Enveloppée dans la toile de cuivre Faraday de Grigori ! Le voyant Wi-Fi affiche « AUCUN SIGNAL » et le tonkotsu frémit comme un océan doré."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Une « IntelliBouillon 9000 ». Son voyant Wi-Fi clignote avec arrogance : « MINUTEUR 12h00 ATTEINT — FEU COUPÉ ». Mako jure qu'il manque 14 minutes !"}}]
                                }}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"flag": "fixed_kettle"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Mieux vaut ne pas toucher, le bouillon atteint le nirvana."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Impossible d'éteindre le Wi-Fi : il faudrait envelopper toute l'antenne dans un blindage en cuivre anti-ondes."}}]
                                }}
                            ]
                        },
                        "useItems": {
                            "faraday_wrap": [
                                {"if": {
                                    "when": [{"flag": "fixed_kettle"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Elle est déjà parfaitement blindée."}}],
                                    "else": [
                                        {"removeItem": "faraday_wrap"},
                                        {"setFlag": "fixed_kettle"},
                                        {"addItem": "ticket_002"},
                                        {"addItem": "chili_broth"},
                                        {"playSfx": "potion"},
                                        {"say": {"speaker": "artie", "text": "On enveloppe la marmite dans la toile de cuivre Faraday de Grigori. Adieu, fausse horloge Wi-Fi du Maire Vane !"}},
                                        {"say": {"speaker": "mako", "text": "OUAIS ! Le Wi-Fi est mort et le brûleur bleu repart ! Mon émulsion de douze heures est SAUVÉE ! Artie, t'es un saint culinaire !"}},
                                        {"say": {"speaker": "mako", "text": "Tiens : mon vieux Ticket OmniPoste #0042 ET un thermos de mon Bouillon Piment-Fantôme ! Gaffe : ça fait fondre les engelures, la mauvaise humeur et l'acier municipal !"}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "mako_hs",
                        "name": "Chef Mako",
                        "box": [266, 74, 40, 78],
                        "walkTo": [244, 152],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Chef Mako. Ancien architecte cloud reconverti dans le vrai ramen pour fuir la tech... et rattrapé par une marmite Wi-Fi."}}],
                            "talk_to": [{"startDialogue": "dlg_mako"}]
                        },
                        "useItems": {
                            "parcel_zero": [
                                {"say": {"speaker": "mako", "text": "Du velours cacheté qui ronronne en si bémol ? Va montrer ça au Vieux Grigori juste derrière ma porte à gauche : il connaît tout ce qui fait tic-tac !"}}
                            ],
                            "faraday_wrap": [
                                {"say": {"speaker": "mako", "text": "Oh, génial ! De la toile de cuivre Faraday ! Pose-la directement sur ma Marmite Connectée juste à côté !"}}
                            ]
                        }
                    },
                    {
                        "id": "exit_alley_from_noodle",
                        "name": "Sortie vers Ruelle Pluie-Fine",
                        "box": [356, 52, 66, 104],
                        "walkTo": [372, 152],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "raindrop_alley", "spawn": [64, 152], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Retour dans la pluie néon de Ruelle Pluie-Fine."}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 4: TIC-TAC BROCANTE & CURIOSITÉS (PAWN SHOP)
            # =================================================================
            {
                "id": "pawn_shop",
                "title": "Tic-Tac Brocante & Curiosités",
                "music": "noir_bureau",
                "background": "bg_cs_pawn.vimg",
                "backgroundColor": [24, 18, 12],
                "walkBounds": {"minX": 78, "maxX": 392, "minY": 138, "maxY": 168},
                "walkPoly": [
                    [78, 144], [162, 138], [168, 156], [192, 158],
                    [332, 144], [356, 144], [392, 156], [392, 168], [78, 168]
                ],
                "scaleTop": 1.22,
                "scaleBottom": 1.42,
                "navWaypoints": [[112, 158], [196, 162], [290, 158], [364, 160]],
                "lights": [
                    {"x": 110, "y": 72, "radius": 64, "color": [255, 206, 114], "flickerAmp": 0.08, "phase": 0.3},
                    {"x": 232, "y": 98, "radius": 52, "color": [128, 240, 198], "flickerAmp": 0.06, "phase": 1.9}
                ],
                "particles": {
                    "count": 16,
                    "rise": True,
                    "colors": [[255, 224, 134], [244, 186, 98]]
                },
                "actors": [
                    {"actor": "grigori", "x": 292, "y": 156, "flipH": True}
                ],
                "hotspots": [
                    {
                        "id": "copper_rack",
                        "name": "Rouleaux de Toile Faraday",
                        "box": [6, 70, 62, 76],
                        "walkTo": [94, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Des rouleaux de vieille toile de cuivre Faraday. Grigori doit en tapisser sa chambre pour empêcher son grille-pain de lire ses pensées."}}],
                            "pick_up": [
                                {"if": {
                                    "when": [{"flag": "grigori_inspected_parcel"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Grigori m'en a déjà donné un morceau bien découpé."}}],
                                    "else": [{"say": {"speaker": "grigori", "text": "Eh ! Pas touche à mon cuivre sans qu'on ait discuté d'abord, jeune homme !"}}]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "clock_wall",
                        "name": "Mur des 47 Horloges",
                        "box": [78, 24, 116, 84],
                        "walkTo": [134, 148],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Quarante-sept comtoises, coucous et chronomètres de marine. Aucune n'indique la même minute, zéro Wi-Fi. On dirait l'intérieur d'un cœur nerveux."}}],
                            "use": [{"say": {"speaker": "artie", "text": "Si j'en touche une, Grigori me démonte avec un tournevis d'horloger."}}]
                        }
                    },
                    {
                        "id": "display_case",
                        "name": "Vitrine (Boîte à Musique)",
                        "box": [222, 94, 42, 42],
                        "walkTo": [238, 160],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "got_music_box"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Il ne reste plus que la lampe à lave poussiéreuse et une photo dédicacée d'un fax de 1994."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "À l'intérieur trône une superbe Boîte à Musique en laiton : « BERCEUSE DE GENÈVE — 432 Hz SÉRÉNITÉ PURE — SANS ABONNEMENT ». Plus une lampe à lave poussiéreuse."}}]
                                }}
                            ],
                            "pick_up": [
                                {"if": {
                                    "when": [{"flag": "got_music_box"}],
                                    "then": [{"say": {"speaker": "artie", "text": "La boîte à musique est déjà avec moi."}}],
                                    "else": [{"say": {"speaker": "grigori", "text": "C'est fermé à clé ! Parle-moi si tu veux emprunter un joyau genevois."}}]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "grigori_hs",
                        "name": "Vieux Grigori",
                        "box": [272, 76, 40, 82],
                        "walkTo": [248, 160],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Le Vieux Grigori. Horloger analogique, brocanteur et ennemi juré du Bluetooth depuis 1999."}}],
                            "talk_to": [{"startDialogue": "dlg_grigori"}]
                        },
                        "useItems": {
                            "parcel_zero": [
                                {"if": {
                                    "when": [{"flag": "grigori_inspected_parcel"}],
                                    "then": [{"say": {"speaker": "grigori", "text": "Prends bien soin de ce Balancier Maître de 1924, mon garçon — et surtout, ne le complimente pas !"}}],
                                    "else": [
                                        {"setFlag": "grigori_inspected_parcel"},
                                        {"addItem": "faraday_wrap"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "grigori", "text": "*OH !* Par tous les rouages ! C'est le Sceau de Cire de la Guilde Horlogère de Genève de 1924 !"}},
                                        {"say": {"speaker": "grigori", "text": "Tu tiens le Régulateur à Balancier Maître de Néo-Verveine ! Le Maire Vane a coupé le budget de la Baronne, alors elle se l'est fait envoyer de Suisse par OmniPoste !"}},
                                        {"say": {"speaker": "grigori", "text": "Pendant son absence, Vane a truqué le clocher sur son serveur Wi-Fi ! Tiens : prends cette Toile de Cuivre Faraday pour sauver la marmite de Mako !"}}
                                    ]
                                }}
                            ],
                            "wiretap_clamp": [
                                {"if": {
                                    "when": [{"flag": "got_music_box"}],
                                    "then": [{"say": {"speaker": "grigori", "text": "Garde bien cette pince pour la jeter au visage de Viktor Crumb !"}}],
                                    "else": [
                                        {"setFlag": "got_music_box"},
                                        {"addItem": "music_box"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "Regardez ce que j'ai arraché du Sous-Sol B2 : la pince d'écoute illégale gravée au nom du cabinet Viktor Crumb !"}},
                                        {"say": {"speaker": "grigori", "text": "*SIFFLEMENT !* Un délit en plein cuivre plaqué ! Prends ma Boîte à Musique Suisse 432 Hz ! Associe-la à un arôme de camomille et A.U.R.A. va fondre comme du beurre !"}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "exit_noodle_from_pawn",
                        "name": "Porte vers le Bar à Ramen",
                        "box": [364, 52, 58, 104],
                        "walkTo": [366, 160],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "noodle_bar", "spawn": [64, 154], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Retour vers les vapeurs de bouillon de Chef Mako."}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 5: HALL DU MÉTRO SECTEUR 9 (SUBWAY CONCOURSE)
            # =================================================================
            {
                "id": "subway_concourse",
                "title": "Hall du Métro Secteur 9",
                "music": "noir_alley",
                "background": "bg_cs_subway.vimg",
                "backgroundColor": [10, 22, 30],
                "walkBounds": {"minX": 44, "maxX": 398, "minY": 144, "maxY": 168},
                "walkPoly": [
                    [44, 152], [110, 145], [170, 145], [176, 149], [220, 149],
                    [228, 144], [346, 144], [398, 152], [398, 168], [44, 168]
                ],
                "scaleTop": 1.08,
                "scaleBottom": 1.26,
                "navWaypoints": [[64, 156], [156, 156], [274, 156], [368, 156]],
                "lights": [
                    {"x": 152, "y": 46, "radius": 62, "color": [88, 240, 255], "flickerAmp": 0.16, "phase": 0.6},
                    {"x": 288, "y": 78, "radius": 52, "color": [128, 212, 255], "flickerAmp": 0.10, "phase": 2.4}
                ],
                "particles": {
                    "count": 18,
                    "rise": False,
                    "colors": [[128, 236, 255], [210, 244, 255]]
                },
                "actors": [
                    {"actor": "trixie", "x": 96, "y": 154, "flipH": False}
                ],
                "hotspots": [
                    {
                        "id": "exit_alley_from_subway",
                        "name": "Escaliers vers Ruelle Pluie-Fine",
                        "box": [4, 42, 56, 112],
                        "walkTo": [54, 156],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "raindrop_alley", "spawn": [146, 152], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Remonter vers la pluie tiède de Ruelle Pluie-Fine."}}]
                        }
                    },
                    {
                        "id": "ticket_kiosk",
                        "name": "Borne Tickets Métro",
                        "box": [122, 48, 50, 90],
                        "walkTo": [146, 152],
                        "defaultVerb": "pick_up",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "took_metro_token"}],
                                    "then": [{"say": {"speaker": "artie", "text": "L'écran affiche toujours « TOUS LES TRAINS RETARDÉS DE 14 MINUTES ». Bac retour-monnaie vide."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Écran : « TOUS LES TRAINS RETARDÉS DE 14 MINUTES ». Tiens — quelque chose de doré brille dans le bac retour-monnaie !"}}]
                                }}
                            ],
                            "pick_up": [
                                {"if": {
                                    "when": [{"flag": "took_metro_token"}],
                                    "then": [{"say": {"speaker": "artie", "text": "J'ai déjà récupéré le jeton qui brillait là-dedans."}}],
                                    "else": [
                                        {"setFlag": "took_metro_token"},
                                        {"addItem": "metro_token"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "Bingo ! Un authentique Jeton de Métro à 1 Crédit ! Enfin la roue tourne à hauteur de cent centimes."}}
                                    ]
                                }}
                            ],
                            "use": [{"triggerHotspot": {"hotspot": "ticket_kiosk", "verb": "pick_up"}}]
                        }
                    },
                    {
                        "id": "trixie_hs",
                        "name": "Trixie (Cyber-Journaliste)",
                        "box": [78, 84, 36, 72],
                        "walkTo": [132, 156],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Trixie, rédactrice en chef du fanzine anti-corruption Chrono-Fuites. Fonctionne à 80 % au café noir et 20 % à la rancune civique."}}],
                            "talk_to": [{"startDialogue": "dlg_trixie"}]
                        },
                        "useItems": {
                            "mayor_dossier": [
                                {"if": {
                                    "when": [{"flag": "learned_charter_trixie"}],
                                    "then": [{"say": {"speaker": "trixie", "text": "J'ai déjà tout scanné, fonce là-haut !"}}],
                                    "else": [
                                        {"removeItem": "mayor_dossier"},
                                        {"setFlag": "learned_charter_trixie"},
                                        {"setFlag": "learned_aura_override"},
                                        {"playSfx": "fanfare"},
                                        {"say": {"speaker": "trixie", "text": "*SNIF !* Ça sent le ramen nucléaire de Mako ! YES ! Mon dossier est intact ! Garde le Pass Maintenance pour le Sous-Sol B2 !"}},
                                        {"say": {"speaker": "trixie", "text": "Et mémorise ça pour Viktor Crumb : l'Article 9-C de la Charte Municipale interdit tout changement d'heure après le coucher du soleil ! Ton badge n'a JAMAIS expiré !"}},
                                        {"say": {"speaker": "trixie", "text": "Dernier tuyau : pour tromper A.U.R.A. et ouvrir la Porte Zen de Vexia, il faut envoyer EN MÊME TEMPS une mélodie analogique 432 Hz et de la brume de camomille bio !"}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "janitor_cart",
                        "name": "Chariot d'Entretien",
                        "box": [174, 90, 56, 52],
                        "walkTo": [202, 152],
                        "defaultVerb": "pick_up",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "took_gloves"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Juste un seau d'eau de serpillère étrangement violette. J'ai déjà pris les gants isolants."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Un chariot de ménage abandonné avec une paire de gros Gants en Caoutchouc Isolants jaunes posés sur le bord."}}]
                                }}
                            ],
                            "pick_up": [
                                {"if": {
                                    "when": [{"flag": "took_gloves"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Je ne prends pas le seau d'eau violette, j'ai des limites."}}],
                                    "else": [
                                        {"setFlag": "took_gloves"},
                                        {"addItem": "rubber_gloves"},
                                        {"playSfx": "pickup"},
                                        {"say": {"speaker": "artie", "text": "D'épais Gants en Caoutchouc Isolants ! Pratique si je dois un jour affronter du câblage haute tension — ou toucher une rampe du métro."}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "locker_42",
                        "name": "Casier #19 (Gelé)",
                        "box": [244, 58, 92, 82],
                        "walkTo": [286, 150],
                        "defaultVerb": "open",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "opened_locker"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Casier #19 dégivré et parfumé au piment-fantôme. J'ai récupéré le Pass Maintenance et le Dossier Vane."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Casier à consigne #19. Un conduit cryo crevé au plafond a scellé la serrure dans dix centimètres de glace bleue !"}}]
                                }}
                            ],
                            "open": [
                                {"if": {
                                    "when": [{"flag": "opened_locker"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Il est déjà ouvert et vide."}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Mes ongles viennent de déposer un préavis de grève. Il me faut quelque chose de volcaniquement brûlant pour faire fondre cette glace !"}}]
                                }}
                            ],
                            "use": [{"triggerHotspot": {"hotspot": "locker_42", "verb": "open"}}]
                        },
                        "useItems": {
                            "chili_broth": [
                                {"if": {
                                    "when": [{"flag": "opened_locker"}],
                                    "then": [{"say": {"speaker": "artie", "text": "La glace a déjà fondu !"}}],
                                    "else": [
                                        {"removeItem": "chili_broth"},
                                        {"setFlag": "opened_locker"},
                                        {"addItem": "maint_pass"},
                                        {"addItem": "mayor_dossier"},
                                        {"playSfx": "splash"},
                                        {"say": {"speaker": "artie", "text": "PSSSSSHHHH ! Le Bouillon Piment-Fantôme vaporise dix centimètres de glace en deux secondes !"}},
                                        {"say": {"speaker": "artie", "text": "Mes sourcils ont survécu ET le casier s'est ouvert ! Dedans : le Pass Maintenance de la Flèche et le Dossier Vane de Trixie !"}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "exit_omnipost",
                        "name": "Tunnel vers Dépôt OmniPoste",
                        "box": [352, 48, 70, 106],
                        "walkTo": [372, 152],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "omnipost_depot", "spawn": [62, 152], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Panneau beige clignotant : « DÉPÔT DE NUIT OMNIPOSTE — RAPPEL : SOURIRE EST FACTURABLE ». Je sens déjà mon âme rétrécir."}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 6: DÉPÔT DE NUIT OMNIPOSTE (OMNIPOST DEPOT)
            # =================================================================
            {
                "id": "omnipost_depot",
                "title": "Dépôt de Nuit OmniPoste",
                "music": "noir_bureau",
                "background": "bg_cs_omnipost.vimg",
                "backgroundColor": [28, 32, 26],
                "walkBounds": {"minX": 42, "maxX": 380, "minY": 148, "maxY": 168},
                "walkPoly": [
                    [42, 154], [92, 148], [182, 148], [188, 150], [296, 150],
                    [312, 152], [380, 158], [380, 168], [42, 168]
                ],
                "scaleTop": 1.18,
                "scaleBottom": 1.36,
                "navWaypoints": [[68, 158], [176, 158], [286, 158]],
                "lights": [
                    {"x": 212, "y": 38, "radius": 84, "color": [224, 250, 218], "flickerAmp": 0.14, "phase": 0.2},
                    {"x": 236, "y": 62, "radius": 38, "color": [255, 86, 92], "flickerAmp": 0.08, "phase": 2.0}
                ],
                "particles": {
                    "count": 10,
                    "rise": False,
                    "colors": [[220, 240, 210]]
                },
                "actors": [
                    {"actor": "brenda", "x": 236, "y": 154, "flipH": True}
                ],
                "hotspots": [
                    {
                        "id": "exit_subway_from_depot",
                        "name": "Sortie vers Hall du Métro",
                        "box": [14, 24, 52, 128],
                        "walkTo": [50, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "subway_concourse", "spawn": [368, 154], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Fuir ce néon beige vers la fraîcheur relative du Hall du Métro."}}]
                        }
                    },
                    {
                        "id": "ticket_dispenser",
                        "name": "Distributeur de Tickets (#999)",
                        "box": [90, 74, 30, 74],
                        "walkTo": [104, 152],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "L'afficheur rouge au-dessus de Brenda indique « 0042 », mais ce distributeur ne crache que le Ticket #999. L'optimisme façon OmniPoste."}}],
                            "pick_up": [{"say": {"speaker": "artie", "text": "Je tire un slip. Ticket #999. Plus que 997 clients fantômes avant moi. Non merci."}}],
                            "pull": [{"triggerHotspot": {"hotspot": "ticket_dispenser", "verb": "pick_up"}}]
                        }
                    },
                    {
                        "id": "shame_wall",
                        "name": "Mur de la Honte RH",
                        "box": [104, 38, 72, 54],
                        "walkTo": [142, 152],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "« Coursiers Sous-Optimaux ». Tiens, ma photo de novembre : « Arthur Plume — Empathie Non Autorisée (A caressé le chien d'un client — 4,2 secondes perdues). »"}}]
                        }
                    },
                    {
                        "id": "hr_binder",
                        "name": "Classeur Règlement RH",
                        "box": [254, 86, 36, 36],
                        "walkTo": [274, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"setFlag": "learned_bylaw_brenda"},
                                {"playSfx": "pickup"},
                                {"say": {"speaker": "artie", "text": "Un classeur enchaîné : « BOUCLIER DU COURSIER OMNIPOSTE ». Oh ! Page 77, Règlement 77-B :"}},
                                {"say": {"speaker": "artie", "text": "« Un coursier en Livraison Certifiée ne peut voir son colis saisi par injonction municipale sans Formulaire 99-Z en trois exemplaires ! » À garder au chaud pour Crumb !"}}
                            ],
                            "use": [{"triggerHotspot": {"hotspot": "hr_binder", "verb": "look_at"}}],
                            "open": [{"triggerHotspot": {"hotspot": "hr_binder", "verb": "look_at"}}]
                        }
                    },
                    {
                        "id": "brenda_hs",
                        "name": "Superviseuse Brenda",
                        "box": [216, 76, 38, 76],
                        "walkTo": [190, 154],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Superviseuse Brenda. 100 % humaine, mais plus robotique que M.A.R.V.-9. Prête à tout pour un paradoxe administratif dûment tamponné."}}],
                            "talk_to": [{"startDialogue": "dlg_brenda"}]
                        },
                        "useItems": {
                            "ticket_002": [
                                {"if": {
                                    "when": [{"flag": "got_valid_badge"}],
                                    "then": [{"say": {"speaker": "brenda", "text": "Votre badge est déjà validé, Arthur. Retournez sur le terrain !"}}],
                                    "else": [
                                        {"if": {
                                            "when": [{"hasItem": "parking_ticket"}],
                                            "then": [
                                                {"removeItem": "ticket_002"},
                                                {"removeItem": "parking_ticket"},
                                                {"removeItem": "expired_badge"},
                                                {"addItem": "valid_badge"},
                                                {"setFlag": "got_valid_badge"},
                                                {"setFlag": "learned_bylaw_brenda"},
                                                {"playSfx": "fanfare"},
                                                {"say": {"speaker": "artie", "text": "Contemplez : le Ticket #0042 ET un PV émis à 01h02 pour une infraction constatée à 01h15 !"}},
                                                {"say": {"speaker": "brenda", "text": "*GASP !* Émis treize minutes AVANT l'infraction ?! Oh, Arthur... un Paradoxe Administratif Temporel d'École ! Je suis bouleversée !"}},
                                                {"say": {"speaker": "brenda", "text": "*KA-TCHONK !* Badge Coursier Classe 4 revalidé ! Et si un avocat touche à votre colis sans Formulaire 99-Z en triple, citez-lui le Règlement OmniPoste 77-B !"}}
                                            ],
                                            "else": [
                                                {"say": {"speaker": "brenda", "text": "Parfait, Ticket #0042 ! Maintenant présentez-moi une preuve écrite d'anomalie horaire municipale — un document officiel à l'horodatage impossible — et je tamponne !"}}
                                            ]
                                        }}
                                    ]
                                }}
                            ],
                            "parking_ticket": [
                                {"if": {
                                    "when": [{"hasItem": "ticket_002"}],
                                    "then": [{"triggerHotspot": {"hotspot": "brenda_hs", "verb": "use", "item": "ticket_002"}}],
                                    "else": [{"say": {"speaker": "brenda", "text": "Un horodatage délicieusement impossible, Arthur... mais sans le Ticket #0042, je ne peux légalement pas vous voir devant mon guichet !"}}]
                                }}
                            ],
                            "expired_badge": [
                                {"say": {"speaker": "brenda", "text": "Badge expiré ! Revenez avec le Ticket #0042 et une preuve écrite d'anomalie horaire municipale."}}
                            ]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 7: SOUS-SOL B2 — SALLE SERVEURS & DISJONCTEUR
            # =================================================================
            {
                "id": "server_basement",
                "title": "Sous-Sol B2 - Cœur Serveurs",
                "music": "noir_cyber",
                "background": "bg_cs_basement.vimg",
                "backgroundColor": [8, 18, 28],
                "walkBounds": {"minX": 40, "maxX": 396, "minY": 148, "maxY": 168},
                "walkPoly": [
                    [40, 148], [396, 148], [396, 168], [40, 168]
                ],
                "scaleTop": 1.12,
                "scaleBottom": 1.30,
                "navWaypoints": [[68, 156], [178, 156], [294, 156]],
                "lights": [
                    {"x": 168, "y": 82, "radius": 60, "color": [244, 118, 224], "flickerAmp": 0.14, "phase": 0.5},
                    {"x": 312, "y": 88, "radius": 58, "color": [76, 238, 255], "flickerAmp": 0.22, "phase": 2.6}
                ],
                "particles": {
                    "count": 20,
                    "rise": True,
                    "colors": [[96, 244, 255], [255, 138, 232]]
                },
                "actors": [],
                "hotspots": [
                    {
                        "id": "exit_lobby_from_basement",
                        "name": "Échelle vers Hall de la Flèche",
                        "box": [24, 14, 46, 136],
                        "walkTo": [56, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "spire_lobby", "spawn": [356, 154], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "L'échelle de maintenance qui remonte au hall de la Flèche de Verre."}}]
                        }
                    },
                    {
                        "id": "aura_terminal",
                        "name": "Terminal Cœur A.U.R.A.",
                        "box": [92, 24, 72, 114],
                        "walkTo": [140, 154],
                        "defaultVerb": "use",
                        "verbs": {
                            "look_at": [
                                {"setFlag": "learned_aura_override"},
                                {"playSfx": "click"},
                                {"say": {"speaker": "aura", "text": "JOURNAL A.U.R.A. : OCCUPANTE VEXIA VANCE — PAUSE BIEN-ÊTRE VERROUILLÉE."}},
                                {"say": {"speaker": "aura", "text": "PROTOCOLE DE LIBÉRATION : CAPTEUR BIO DU PENTHOUSE EXIGE SIMULTANÉMENT UNE MÉLODIE ANALOGIQUE 432 Hz + AROMATHÉRAPIE CAMOMILLE BIO."}},
                                {"say": {"speaker": "aura", "text": "ALERTE SÉCURITÉ : ÉCOUTE INTERPHONE NON AUTORISÉE — ID MATÉRIEL : MAITRE_CRUMB_AVOCAT."}},
                                {"say": {"speaker": "artie", "text": "Berceuse 432 Hz + camomille bio en même temps ! Et Crumb a laissé ses empreintes partout sur le piratage !"}}
                            ],
                            "use": [{"triggerHotspot": {"hotspot": "aura_terminal", "verb": "look_at"}}]
                        }
                    },
                    {
                        "id": "breaker_box",
                        "name": "Disjoncteur & Écoute Illégale",
                        "box": [250, 38, 108, 100],
                        "walkTo": [302, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "elevator_powered"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Le disjoncteur ronronne paisiblement au vert ! L'Ascenseur VIP là-haut est rétabli !"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Le Disjoncteur de l'Ascenseur VIP ! Coupé par une grosse pince en cuivre qui crépite sous haute tension. Plaque gravée : « CABINET CRUMB & CRUMB — N° 884-V »."}}]
                                }}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"flag": "elevator_powered"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Le courant est déjà rétabli !"}}],
                                    "else": [
                                        {"playSfx": "sword_clash"},
                                        {"say": {"speaker": "artie", "text": "AÏE ! *ZZZAP !* Mes cheveux viennent d'obtenir une permanente années 80 sans autorisation ! Il me faut une clé à molette isolée avec du caoutchouc épais !"}}
                                    ]
                                }}
                            ],
                            "pull": [{"triggerHotspot": {"hotspot": "breaker_box", "verb": "use"}}],
                            "pick_up": [{"triggerHotspot": {"hotspot": "breaker_box", "verb": "use"}}]
                        },
                        "useItems": {
                            "steel_wrench": [
                                {"say": {"speaker": "artie", "text": "Toucher du haute tension avec une clé en acier nu, c'est finir en diapositive de prévention RH. Je dois d'abord l'isoler avec des gants en caoutchouc !"}}
                            ],
                            "rubber_gloves": [
                                {"say": {"speaker": "artie", "text": "Les gants isolent bien, mais la pince est trop serrée pour mes mains nues. Je devrais les combiner avec ma clé à molette !"}}
                            ],
                            "insulated_wrench": [
                                {"if": {
                                    "when": [{"flag": "elevator_powered"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Déjà arrachée ! Le disjoncteur est au vert."}}],
                                    "else": [
                                        {"setFlag": "elevator_powered"},
                                        {"setFlag": "found_wiretap_evidence"},
                                        {"addItem": "wiretap_clamp"},
                                        {"playSfx": "fanfare"},
                                        {"say": {"speaker": "artie", "text": "Clé en acier + gants isolants : on arrache cette dérivation ! *CLANG ! BZZZT ! KA-CLONK !*"}},
                                        {"say": {"speaker": "artie", "text": "OUI ! L'Ascenseur VIP est DE RETOUR AU VERT ! Et j'empoche cette Pince d'Écoute gravée au nom du cabinet Viktor Crumb — preuve en béton !"}}
                                    ]
                                }}
                            ]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 8: VESTIBULE DU PENTHOUSE 99 (DUEL & ZEN LOCKDOWN)
            # =================================================================
            {
                "id": "penthouse_foyer",
                "title": "Vestibule du Penthouse 99",
                "music": "noir_cyber",
                "background": "bg_cs_penthouse.vimg",
                "backgroundColor": [32, 16, 38],
                "walkBounds": {"minX": 36, "maxX": 380, "minY": 142, "maxY": 168},
                "walkPoly": [
                    [36, 154], [64, 142], [352, 142], [380, 154], [380, 168], [36, 168]
                ],
                "scaleTop": 1.08,
                "scaleBottom": 1.26,
                "navWaypoints": [[68, 156], [174, 156], [268, 156], [356, 156]],
                "lights": [
                    {"x": 204, "y": 82, "radius": 78, "color": [255, 162, 232], "flickerAmp": 0.08, "phase": 0.7},
                    {"x": 368, "y": 88, "radius": 48, "color": [255, 212, 114], "flickerAmp": 0.06, "phase": 2.2}
                ],
                "particles": {
                    "count": 18,
                    "rise": True,
                    "colors": [[255, 188, 240], [255, 232, 168]]
                },
                "actors": [
                    {
                        "actor": "crumb",
                        "x": 284,
                        "y": 152,
                        "flipH": True,
                        "isDuelOpponent": True,
                        "duelBaseX": 252,
                        "duelY": 154,
                        "when": [{"notFlag": "won_duel"}]
                    },
                    {
                        "actor": "vexia",
                        "x": 212,
                        "y": 150,
                        "flipH": True,
                        "when": [{"flag": "freed_vexia"}]
                    }
                ],
                "hotspots": [
                    {
                        "id": "exit_lobby_from_penthouse",
                        "name": "Ascenseur VIP (Retour Hall)",
                        "box": [6, 46, 56, 108],
                        "walkTo": [56, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "spire_lobby", "spawn": [212, 154], "facingLeft": False},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "L'Ascenseur VIP pour redescendre au hall (utile si j'ai besoin d'un indice juridique ou d'un objet en bas)."}}]
                        }
                    },
                    {
                        "id": "crumb_hs",
                        "name": "Maître Viktor Crumb",
                        "box": [266, 82, 36, 72],
                        "walkTo": [224, 154],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "visibleWhen": [{"notFlag": "won_duel"}],
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Maître Viktor Crumb. Avocat-requin du Maire Vane. Costard rayé, mocassins à 4 000 crédits et sourire d'avis d'imposition."}}],
                            "talk_to": [{"startDialogue": "dlg_crumb"}]
                        },
                        "useItems": {
                            "parcel_zero": [{"say": {"speaker": "crumb", "text": "Ah ! Vous capitulez enfin ? Donnez-moi cette caisse — ou osez m'affronter sur le terrain juridique !"}}],
                            "wiretap_clamp": [{"say": {"speaker": "artie", "text": "Gardons cette pièce à conviction pour le pulvériser pendant le duel juridique !"}}]
                        }
                    },
                    {
                        "id": "zen_door",
                        "name": "Porte Zen (Baronne Vexia)",
                        "box": [168, 46, 74, 86],
                        "walkTo": [204, 150],
                        "defaultVerb": "look_at",
                        "visibleWhen": [{"notFlag": "freed_vexia"}],
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Derrière ce verre dépoli rose pastel, la Baronne Vexia agite furieusement sa tasse de tisane à la camomille. A.U.R.A. verrouille la porte."}}],
                            "talk_to": [
                                {"say": {"speaker": "vexia", "text": "Arthur ! Débarrassez-vous de Crumb, puis leurrez le Capteur Bio A.U.R.A. juste à droite de la porte !"}},
                                {"say": {"speaker": "aura", "text": "Sérénité insuffisante : en attente d'une mélodie analogique 432 Hz et d'aromathérapie camomille bio simultanées."}}
                            ],
                            "open": [{"say": {"speaker": "artie", "text": "Verrouillée magnétiquement par A.U.R.A. Je dois convaincre le Capteur Bio à côté que le zen absolu règne ici."}}]
                        }
                    },
                    {
                        "id": "vexia_hs",
                        "name": "Baronne Vexia Vance",
                        "box": [194, 80, 36, 72],
                        "walkTo": [166, 154],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "visibleWhen": [{"flag": "freed_vexia"}],
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "La Baronne Vexia Vance, Auditrice Générale de Néo-Verveine — libérée de sa prison-spa et prête à faire tomber le Maire !"}}],
                            "talk_to": [{"startDialogue": "dlg_vexia"}]
                        },
                        "useItems": {
                            "parcel_zero": [
                                {"if": {
                                    "when": [{"flag": "got_signature"}],
                                    "then": [{"say": {"speaker": "vexia", "text": "Le Colis Zéro est déjà ouvert — en route pour le Clocher du Toit !"}}],
                                    "else": [
                                        {"removeItem": "parcel_zero"},
                                        {"removeItem": "clipboard"},
                                        {"addItem": "signed_clipboard"},
                                        {"addItem": "master_pendulum"},
                                        {"setFlag": "got_signature"},
                                        {"playSfx": "fanfare"},
                                        {"say": {"speaker": "artie", "text": "Un Colis Zéro certifié — ni secoué, ni complimenté ! Signez juste sur les pointillés, Madame la Baronne."}},
                                        {"say": {"speaker": "vexia", "text": "Avec un plaisir absolu ! *SCRITCH-SCRATCH !*"}},
                                        {"say": {"speaker": "artie", "text": "De la vraie encre ! Ma retraite est SAUVÉE ! Adieu pour toujours, NutriPâte Saveur Neutre !"}},
                                        {"say": {"speaker": "vexia", "text": "Et voici le cœur du colis : le Balancier Maître de 1924 ! Utilisons le Badge du Toit que Crumb a laissé tomber et allons réinstaller l'heure juste !"}}
                                    ]
                                }}
                            ],
                            "clipboard": [{"triggerHotspot": {"hotspot": "vexia_hs", "verb": "use", "item": "parcel_zero"}}]
                        }
                    },
                    {
                        "id": "aura_sensor",
                        "name": "Capteur Bio A.U.R.A.",
                        "box": [244, 82, 20, 30],
                        "walkTo": [254, 150],
                        "defaultVerb": "look_at",
                        "visibleWhen": [{"notFlag": "freed_vexia"}],
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Le Capteur Biométrique d'A.U.R.A. Écran : « À L'ÉCOUTE D'UNE MÉLODIE 432 Hz & D'UN ARÔME CAMOMILLE BIO SIMULTANÉS »."}}],
                            "use": [
                                {"if": {
                                    "when": [{"notFlag": "won_duel"}],
                                    "then": [{"say": {"speaker": "crumb", "text": "Bas les pattes devant la domotique, coursier ! Nous avons d'abord un duel juridique à trancher !"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Il lui faut une berceuse analogique 432 Hz ET de la brume camomille en même temps. Je dois combiner les deux !"}}]
                                }}
                            ]
                        },
                        "useItems": {
                            "music_box": [
                                {"say": {"speaker": "aura", "text": "50 % serein ! Mélodie 432 Hz détectée, mais aromathérapie camomille bio manquante."}},
                                {"say": {"speaker": "artie", "text": "Je dois combiner la boîte à musique avec la brume de camomille pour tout déclencher en même temps !"}}
                            ],
                            "zen_mist": [
                                {"say": {"speaker": "aura", "text": "50 % serein ! Notes de camomille détectées, mais mélodie analogique 432 Hz manquante."}},
                                {"say": {"speaker": "artie", "text": "Je dois la combiner avec une boîte à musique suisse analogique !"}}
                            ],
                            "spa_rig": [
                                {"if": {
                                    "when": [{"notFlag": "won_duel"}],
                                    "then": [{"say": {"speaker": "crumb", "text": "Hors de question ! Affrontez-moi d'abord, Plume !"}}],
                                    "else": [
                                        {"removeItem": "spa_rig"},
                                        {"setFlag": "freed_vexia"},
                                        {"playSfx": "potion"},
                                        {"say": {"speaker": "artie", "text": "Voici le sommet de l'ingénierie ouvrière : boîte à musique suisse + spray camomille ! Régale-toi, A.U.R.A. !"}},
                                        {"say": {"speaker": "aura", "text": "*DRING-DLING... PSSSSHH !* Oh... sublime. 432 hertz purs ET camomille bio ! Équilibre du cortisol atteint. Namasté. Ouverture de la Porte Zen."}},
                                        {"playSfx": "door"},
                                        {"say": {"speaker": "vexia", "text": "ENFIN ! Une minute de plus de chants de baleines synthétiques et j'auditais tout l'océan ! Parlez-moi ou remettez-moi le Colis Zéro, Arthur !"}}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "rooftop_door",
                        "name": "Porte Blindée du Clocher",
                        "box": [362, 42, 54, 110],
                        "walkTo": [356, 154],
                        "defaultVerb": "open",
                        "isExit": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "Lourde porte blindée menant au Clocher du Toit et au Chronomètre Civique Maître. Exige un Badge d'Accès au Toit."}}],
                            "open": [
                                {"if": {
                                    "when": [{"notFlag": "won_duel"}],
                                    "then": [{"say": {"speaker": "crumb", "text": "Vous n'irez nulle part, livreur ! C'est moi qui détiens le Badge du Toit !"}}],
                                    "else": [
                                        {"if": {
                                            "when": [{"notFlag": "got_signature"}],
                                            "then": [{"say": {"speaker": "artie", "text": "Minute — je ne monte pas sur le toit avant d'avoir libéré la Baronne Vexia, livré le Colis Zéro et décroché ma signature !"}}],
                                            "else": [
                                                {"playSfx": "door"},
                                                {"say": {"speaker": "artie", "text": "*BIP-CLIC !* Badge du Toit accepté ! Allons remettre 1924 au sommet de Néo-Verveine !"}},
                                                {"enterScene": {"scene": "rooftop_clocktower", "spawn": [66, 152], "facingLeft": False}}
                                            ]
                                        }}
                                    ]
                                }}
                            ],
                            "walk_to": [{"triggerHotspot": {"hotspot": "rooftop_door", "verb": "open"}}],
                            "use": [{"triggerHotspot": {"hotspot": "rooftop_door", "verb": "open"}}]
                        },
                        "useItems": {
                            "rooftop_keycard": [{"triggerHotspot": {"hotspot": "rooftop_door", "verb": "open"}}]
                        }
                    }
                ]
            },

            # =================================================================
            # SCENE 9: CLOCHER DU TOIT (CHRONOMÈTRE CIVIQUE FINALE)
            # =================================================================
            {
                "id": "rooftop_clocktower",
                "title": "Clocher du Toit - Chronomètre Civique",
                "music": "noir_alley",
                "background": "bg_cs_rooftop.vimg",
                "backgroundColor": [10, 14, 34],
                "walkBounds": {"minX": 44, "maxX": 392, "minY": 148, "maxY": 168},
                "walkPoly": [
                    [44, 154], [66, 148], [148, 148], [156, 152],
                    [284, 152], [292, 148], [392, 154], [392, 168], [44, 168]
                ],
                "scaleTop": 1.08,
                "scaleBottom": 1.24,
                "navWaypoints": [[68, 158], [176, 158], [292, 158]],
                "lights": [
                    {"x": 220, "y": 78, "radius": 84, "color": [96, 232, 255], "flickerAmp": 0.24, "phase": 0.4},
                    {"x": 220, "y": 78, "radius": 52, "color": [255, 206, 108], "flickerAmp": 0.14, "phase": 2.1}
                ],
                "particles": {
                    "count": 32,
                    "rise": False,
                    "colors": [[128, 226, 255], [255, 198, 128], [230, 168, 255]]
                },
                "actors": [
                    {"actor": "vexia", "x": 324, "y": 152, "flipH": True}
                ],
                "hotspots": [
                    {
                        "id": "exit_penthouse_from_roof",
                        "name": "Retour Penthouse 99",
                        "box": [18, 52, 44, 102],
                        "walkTo": [52, 154],
                        "defaultVerb": "walk_to",
                        "isExit": True,
                        "exit": {"targetScene": "penthouse_foyer", "spawn": [348, 154], "facingLeft": True},
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "La porte blindée qui redescend vers le Penthouse 99."}}]
                        }
                    },
                    {
                        "id": "chronometer",
                        "name": "Console du Chronomètre Civique",
                        "box": [146, 10, 142, 134],
                        "walkTo": [216, 154],
                        "defaultVerb": "look_at",
                        "verbs": {
                            "look_at": [
                                {"if": {
                                    "when": [{"flag": "removed_overclock_chip"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Le logement central du Chronomètre est libre et prêt à recevoir le Balancier Maître de 1924 !"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Le Chronomètre Civique Maître ! Le Maire Vane a enfoncé une puce en plastique « Heure Dynamique » sous tension dans le logement central ! Il faut l'arracher avec ma clé isolée !"}}]
                                }}
                            ],
                            "use": [
                                {"if": {
                                    "when": [{"flag": "removed_overclock_chip"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Je dois utiliser le Balancier de 1924 sur la console pour restaurer l'heure véritable !"}}],
                                    "else": [{"say": {"speaker": "artie", "text": "Aïe, ça crépite ! Je dois arracher cette Puce Overclock sous tension avec ma Clé Isolée !"}}]
                                }}
                            ]
                        },
                        "useItems": {
                            "insulated_wrench": [
                                {"if": {
                                    "when": [{"flag": "removed_overclock_chip"}],
                                    "then": [{"say": {"speaker": "artie", "text": "La puce truquée est déjà partie dans les nuages ! Maintenant, place au Balancier de 1924 !"}}],
                                    "else": [
                                        {"setFlag": "removed_overclock_chip"},
                                        {"playSfx": "sword_clash"},
                                        {"say": {"speaker": "artie", "text": "Une dernière mission pour la clé à molette en caoutchouc ! *CRAC ! PZZZZT !* Adieu, Heure d'Été Dynamique !"}},
                                        {"say": {"speaker": "vexia", "text": "En plein dans le mille ! Le logement est libre — installez le Balancier Maître de 1924, Arthur !"}}
                                    ]
                                }}
                            ],
                            "master_pendulum": [
                                {"if": {
                                    "when": [{"notFlag": "removed_overclock_chip"}],
                                    "then": [{"say": {"speaker": "artie", "text": "Impossible d'insérer le Balancier de 1924 tant que la Puce Overclock sous tension du Maire bloque le logement ! Je dois l'arracher avec ma Clé Isolée d'abord."}}],
                                    "else": [
                                        {"removeItem": "master_pendulum"},
                                        {"setFlag": "restored_city_time"},
                                        {"playSfx": "fanfare"},
                                        {"say": {"speaker": "artie", "text": "Tout doucement... sans secouer, et surtout sans le complimenter. Fais juste ton boulot, petit balancier suisse."}},
                                        {"say": {"speaker": "artie", "text": "*CLONK ! VRRRR... BONG !! BONG !! BONG !!* Toutes les horloges de Néo-Verveine viennent de se recaler ensemble sur 03h00 pile !"}},
                                        {"say": {"speaker": "vexia", "text": "L'heure véritable ! Mon audit vient de tomber sur tous les holo-écrans : la carrière du Maire Vane vient d'expirer encore plus vite que votre badge !"}},
                                        {"say": {"speaker": "artie", "text": "Attendez — est-ce que ça veut dire qu'on me rend mes quatorze minutes ?"}},
                                        {"say": {"speaker": "vexia", "text": "Mieux : voici un pourboire de 4,50 crédits — et demain matin, je fais passer OmniPoste sur un contrat en service de JOUR pour vous !"}},
                                        {"triggerEnding": True}
                                    ]
                                }}
                            ]
                        }
                    },
                    {
                        "id": "vexia_roof_hs",
                        "name": "Baronne Vexia",
                        "box": [306, 82, 36, 72],
                        "walkTo": [284, 154],
                        "defaultVerb": "talk_to",
                        "isNpc": True,
                        "verbs": {
                            "look_at": [{"say": {"speaker": "artie", "text": "La Baronne Vexia contemple Néo-Verveine sous la pluie, prête à publier son audit explosif."}}],
                            "talk_to": [
                                {"if": {
                                    "when": [{"flag": "removed_overclock_chip"}],
                                    "then": [{"say": {"speaker": "vexia", "text": "Le logement est libre ! Insérez le Balancier Maître de 1924 dans la Console du Chronomètre, Arthur !"}}],
                                    "else": [{"say": {"speaker": "vexia", "text": "Arrachez d'abord la Puce Overclock sous tension du Maire avec votre Clé Isolée, puis insérez le Balancier de 1924 !"}}]
                                }}
                            ]
                        }
                    }
                ]
            }
        ],

        # =====================================================================
        # DIALOGUES (7 RICH BRANCHING TREES!)
        # =====================================================================
        "dialogues": [
            # 1. M.A.R.V.-9
            {
                "id": "dlg_marv",
                "speaker": "marv",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "elevator_powered"}],
                        "actions": [{"say": {"speaker": "marv", "text": "L'Ascenseur VIP ronronne de nouveau — presque aussi mélodieusement que votre colis suspect ! Bon voyage !"}}],
                        "openNode": "root"
                    },
                    {
                        "when": [{"flag": "badge_verified"}],
                        "actions": [{"say": {"speaker": "marv", "text": "Accréditation étincelante, Coursier Plume ! Hélas, l'Ascenseur VIP affiche zéro volt. Il vous faut un Pass Maintenance pour la Trappe B2."}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "marv", "text": "Salutations, estimé mammifère livreur ! Comment M.A.R.V.-9 peut-il poliment ruiner votre soirée ?"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "J'ai une livraison certifiée urgente pour la Baronne Vexia.",
                                "when": [{"notFlag": "badge_verified"}, {"notHasItem": "valid_badge"}],
                                "actions": [
                                    {"say": {"speaker": "marv", "text": "Merveilleux ! Scan de votre Badge Classe 4... *BIP-BZZT !* Tragédie : expiré à 01h00 ! Il est 01h15."}},
                                    {"say": {"speaker": "artie", "text": "Il était 00h59 il y a cinq minutes ! Le Maire Vane a encore avancé les horloges !"}},
                                    {"say": {"speaker": "marv", "text": "Je compatis avec votre expérience linéaire du temps, Monsieur. Faites-le tamponner au Dépôt OmniPoste — passez par le Hall du Métro !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "[Présenter le Badge Validé par Brenda]",
                                "when": [{"hasItem": "valid_badge"}, {"notFlag": "badge_verified"}],
                                "actions": [
                                    {"setFlag": "badge_verified"},
                                    {"playSfx": "pickup"},
                                    {"say": {"speaker": "artie", "text": "Et boum. Fraîchement tamponné par Superviseuse Brenda. Laissez-moi monter au Penthouse 99."}},
                                    {"say": {"speaker": "marv", "text": "*DING !* Splendide ! Appel de l'Ascenseur VIP... *BZZZT-CLONK !* Oh, quel embarras : Erreur 503, alimentation coupée au Sous-Sol B2 !"}},
                                    {"say": {"speaker": "marv", "text": "Maître Viktor Crumb est monté à 00h55 avec une injonction et un gros rouleau de cuivre ! Hélas, la Trappe B2 exige un Pass Maintenance."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Pourquoi la Baronne Vexia hurle-t-elle dans l'interphone ?",
                                "actions": [
                                    {"say": {"speaker": "marv", "text": "Son IA domotique A.U.R.A. a détecté une « Colère Légitime Non-Optimale » à l'arrivée de Maître Crumb et l'a scellée en Pause Bien-Être !"}},
                                    {"say": {"speaker": "artie", "text": "Sa maison connectée l'a prise en otage pour la forcer à se détendre ?"}},
                                    {"say": {"speaker": "marv", "text": "La satisfaction client est obligatoire, Monsieur !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "C'est qui, ce Maître Viktor Crumb ?",
                                "actions": [
                                    {"say": {"speaker": "marv", "text": "L'avocat-requin du Maire Vane ! Parfum de cologne hors de prix et larmes de stagiaires. Il m'a ordonné de saisir toute « caisse en velours »."}},
                                    {"say": {"speaker": "artie", "text": "Ça tombe bien, moi je porte une caisse « doublée de velours », rien à voir."}},
                                    {"say": {"speaker": "marv", "text": "Une faille sémantique éblouissante, Monsieur ! Je détourne le regard avec une courtoisie maximale."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Je file réparer toute la ville juste pour toucher ma retraite.",
                                "actions": [{"say": {"speaker": "marv", "text": "Excellente soirée bureaucratique, Monsieur !"}}]
                            }
                        ]
                    }
                }
            },

            # 2. CHEF MAKO
            {
                "id": "dlg_mako",
                "speaker": "mako",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "fixed_kettle"}],
                        "actions": [{"say": {"speaker": "mako", "text": "Ah, le saint patron du vrai tonkotsu ! Une fois ta retraite sauvée, les cinq premiers bols sont pour la maison !"}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "mako", "text": "Bienvenue chez Bouillon de Minuit & Octets ! Un bol de tristesse tiède ? Ma géniale « Marmite Intelligente » vient ENCORE de couper 14 minutes trop tôt !"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "Pourquoi ta marmite coupe-t-elle le feu toute seule ?",
                                "when": [{"notFlag": "fixed_kettle"}],
                                "actions": [
                                    {"say": {"speaker": "mako", "text": "J'ai plaqué un job d'architecte cloud pour faire du vrai ramen 12 heures ! Et l'inspecteur m'a imposé une marmite Wi-Fi !"}},
                                    {"say": {"speaker": "mako", "text": "Dès que le Maire Vane avance les horloges de 14 minutes, elle croit que les 12 heures sont finies et coupe le gaz ! Il me faudrait un vieux blindage cuivre anti-ondes pour étouffer son antenne !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Par hasard, tu es passé au Dépôt OmniPoste aujourd'hui ?",
                                "when": [{"notFlag": "fixed_kettle"}],
                                "actions": [
                                    {"say": {"speaker": "mako", "text": "M'EN PARLE PAS ! J'ai poireauté quatre heures devant Brenda avec le Ticket #0042 pour un sac de farine ! J'ai abandonné et je l'ai encore derrière la caisse !"}},
                                    {"say": {"speaker": "artie", "text": "L'écran vient JUSTE de passer au #0042 ! Tu me le cèdes ?"}},
                                    {"say": {"speaker": "mako", "text": "Sauve mon bouillon de 12 heures de ce satané signal Wi-Fi, et le Ticket #0042 est à toi — avec un thermos de mon Bouillon Piment-Fantôme en prime !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Tu connais le sceau sur ce Colis Zéro ?",
                                "when": [{"hasItem": "parcel_zero"}],
                                "actions": [
                                    {"say": {"speaker": "mako", "text": "Whoa — velours cacheté à la cire qui ronronne en si bémol ? Passe la porte à gauche chez le Vieux Grigori ! Si ça fait tic-tac ou si ça précède le Wi-Fi, Grigori connaît sa grand-mère."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Qui enquête sur les sauts d'horloge du Maire Vane ?",
                                "actions": [
                                    {"say": {"speaker": "mako", "text": "Trixie, en bas dans le Hall du Métro ! Elle dévore trois bols pimentés à 2h du mat' en prouvant comment ces 14 minutes financent l'avocat Viktor Crumb."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Tiens bon, Chef. Je reviens vite.",
                                "actions": [{"say": {"speaker": "mako", "text": "Courage, Artie ! Ne laisse pas la NutriPâte gagner !"}}]
                            }
                        ]
                    }
                }
            },

            # 3. VIEUX GRIGORI
            {
                "id": "dlg_grigori",
                "speaker": "grigori",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "got_music_box"}],
                        "actions": [{"say": {"speaker": "grigori", "text": "File libérer la Baronne et remettre ce balancier à sa place ! Mes 47 horloges en ont assez de se disputer !"}}],
                        "openNode": "root"
                    },
                    {
                        "when": [{"flag": "grigori_inspected_parcel"}],
                        "actions": [{"say": {"speaker": "grigori", "text": "Tu trimballes toujours le cœur battant de Néo-Verveine sous le bras ? Garde-le loin des aimants, des avocats et des compliments !"}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "grigori", "text": "Laisse ta montre connectée dehors, coursier ! Si un objet met son firmware à jour pendant que tu dors, c'est un espion ! Tu veux quoi ?"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "[Montrer le Colis Zéro] Vous connaissez ce sceau ?",
                                "when": [{"hasItem": "parcel_zero"}, {"notFlag": "grigori_inspected_parcel"}],
                                "actions": [
                                    {"setFlag": "grigori_inspected_parcel"},
                                    {"addItem": "faraday_wrap"},
                                    {"playSfx": "pickup"},
                                    {"say": {"speaker": "grigori", "text": "*OH !* Que je sorte ma triple loupe ! Par tous les rouages : le Sceau de la Guilde Horlogère de Genève de 1924 !"}},
                                    {"say": {"speaker": "grigori", "text": "Tu portes le Régulateur à Balancier Maître de Néo-Verveine ! Le Maire a gelé le budget de la Baronne, alors elle se l'est fait renvoyer de Suisse par OmniPoste !"}},
                                    {"say": {"speaker": "artie", "text": "Et pourquoi l'étiquette dit « Ne pas complimenter » ?"}},
                                    {"say": {"speaker": "grigori", "text": "Haute horlogerie suisse : les éloges lui montent au ressort et il avance de deux secondes ! Tiens — prends cette Toile de Cuivre Faraday pour sauver la marmite de Mako !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "J'ai besoin de votre Boîte à Musique 432 Hz pour A.U.R.A. !",
                                "when": [{"flag": "learned_aura_override"}, {"notFlag": "got_music_box"}],
                                "actions": [
                                    {"if": {
                                        "when": [{"hasItem": "wiretap_clamp"}],
                                        "then": [
                                            {"setFlag": "got_music_box"},
                                            {"addItem": "music_box"},
                                            {"playSfx": "pickup"},
                                            {"say": {"speaker": "artie", "text": "Et j'ai la preuve du sabotage : cette Pince d'Écoute arrachée au Sous-Sol B2, gravée au nom du cabinet Viktor Crumb !"}},
                                            {"say": {"speaker": "grigori", "text": "*SIFFLEMENT !* Un délit en plein cuivre ! Prends ma Boîte à Musique Suisse 432 Hz — zéro Wi-Fi ! Combine-la avec de la camomille bio et A.U.R.A. va capituler !"}}
                                        ],
                                        "else": [
                                            {"say": {"speaker": "grigori", "text": "Hah ! Une IA qui séquestre la Baronne ! Apporte-moi une preuve matérielle que les sbires de Vane ont saboté la Flèche (au Sous-Sol B2), et je te prête mon bijou genevois !"}}
                                        ]
                                    }}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Pourquoi posséder 47 horloges qui disent toutes autre chose ?",
                                "actions": [
                                    {"say": {"speaker": "grigori", "text": "Si 47 horloges se contredisent, tu sais qu'au moins 46 te mentent ! Quand une seule horloge officielle ment à un million de téléphones, tout le monde paie une amende !"}},
                                    {"say": {"speaker": "artie", "text": "...C'est terrifiant à quel point ça se tient."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Je file avant que mon quart de nuit ne passe à demain.",
                                "actions": [{"say": {"speaker": "grigori", "text": "Que tes engrenages restent huilés, garçon !"}}]
                            }
                        ]
                    }
                }
            },

            # 4. TRIXIE
            {
                "id": "dlg_trixie",
                "speaker": "trixie",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "learned_charter_trixie"}],
                        "actions": [{"say": {"speaker": "trixie", "text": "Fais voir rouge à Viktor Crumb là-haut, Artie ! N'oublie pas l'Article 9-C de la Charte — et le combo 432 Hz + camomille pour A.U.R.A. !"}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "trixie", "text": "Baisse la voix et passe en mode avion ! T'es coursier chez OmniPoste — attends, le saut d'horloge de Vane a flingué ton badge aussi ?!"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "Tu enquêtes sur l'Heure d'Été Dynamique du Maire Vane ?",
                                "actions": [
                                    {"say": {"speaker": "trixie", "text": "J'imprime le n°19 de Chrono-Fuites ! Chaque saut de 14 minutes fait pleuvoir des millions d'amendes pour les copains du Maire ! La Baronne allait tout auditer !"}},
                                    {"say": {"speaker": "trixie", "text": "J'ai un Pass Maintenance de la Flèche pour le Sous-Sol B2 ET la Charte Municipale qui pulvérise Crumb — mais j'ai tout planqué dans le Casier #19, et le conduit cryo l'a gelé !"}},
                                    {"say": {"speaker": "trixie", "text": "Fais fondre cette glace avec un truc volcaniquement brûlant et tu gardes le Pass Maintenance !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "[Rendre le Dossier Vane décongelé à Trixie]",
                                "when": [{"hasItem": "mayor_dossier"}, {"notFlag": "learned_charter_trixie"}],
                                "actions": [
                                    {"removeItem": "mayor_dossier"},
                                    {"setFlag": "learned_charter_trixie"},
                                    {"setFlag": "learned_aura_override"},
                                    {"playSfx": "fanfare"},
                                    {"say": {"speaker": "artie", "text": "Un dossier légèrement parfumé au piment-fantôme, décongelé à point."}},
                                    {"say": {"speaker": "trixie", "text": "YES ! Mes notes sont intactes ! Garde le Pass Maintenance pour la Trappe B2 de la Flèche !"}},
                                    {"say": {"speaker": "trixie", "text": "Et retiens ça pour Viktor Crumb : l'Article 9-C de la Charte Municipale interdit tout changement d'heure après le coucher du soleil ! Toutes les expirations de nuit sont NULLES !"}},
                                    {"say": {"speaker": "trixie", "text": "Bonus : pour ouvrir la Porte Zen de Vexia, A.U.R.A. exige une mélodie acoustique analogique 432 Hz ET de la brume de camomille bio en même temps !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Un conseil pour survivre à Superviseuse Brenda ?",
                                "actions": [
                                    {"say": {"speaker": "trixie", "text": "Retourne ses règles contre elle ! Apporte-lui le numéro exact affiché sur son écran (#0042) ET une preuve écrite que l'horloge municipale viole la logique !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Reste caféinée, Trixie. À plus tard.",
                                "actions": [{"say": {"speaker": "trixie", "text": "Toujours au troisième espresso ! Bonne chasse, Artie !"}}]
                            }
                        ]
                    }
                }
            },

            # 5. SUPERVISEUSE BRENDA
            {
                "id": "dlg_brenda",
                "speaker": "brenda",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "got_valid_badge"}],
                        "actions": [{"say": {"speaker": "brenda", "text": "Votre badge est valide jusqu'à 05h00, Arthur. Allez décrocher cette signature — je serais navrée de vous voir manger de la NutriPâte Beige."}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "brenda", "text": "Bienvenue au Dépôt OmniPoste ! Rappel : soupirer de façon audible compte comme une pause non déclarée. Nous appelons le Ticket Zéro-Zéro-Quarante-Deux."}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "Brenda, je suis seul dans la pièce ! Tamponnez mon badge !",
                                "when": [{"notFlag": "got_valid_badge"}],
                                "actions": [
                                    {"say": {"speaker": "brenda", "text": "Arthur, abandonner la file sous prétexte qu'il n'y a personne dans la file, c'est ouvrir la porte à l'anarchie. Je sers le Ticket #0042."}},
                                    {"say": {"speaker": "brenda", "text": "De plus, la Circulaire 44-A exige une preuve écrite d'anomalie horaire municipale pour annuler une expiration."}},
                                    {"say": {"speaker": "artie", "text": "Vous êtes 100 % humaine, Brenda. M.A.R.V.-9 a plus de chaleur humaine que vous."}},
                                    {"say": {"speaker": "brenda", "text": "Merci ! J'ai beaucoup travaillé pour mon Étoile d'Efficacité du T3."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "[Présenter le Ticket #0042 et le PV Impossible]",
                                "when": [{"hasItem": "ticket_002"}, {"hasItem": "parking_ticket"}, {"notFlag": "got_valid_badge"}],
                                "actions": [
                                    {"removeItem": "ticket_002"},
                                    {"removeItem": "parking_ticket"},
                                    {"removeItem": "expired_badge"},
                                    {"addItem": "valid_badge"},
                                    {"setFlag": "got_valid_badge"},
                                    {"setFlag": "learned_bylaw_brenda"},
                                    {"playSfx": "fanfare"},
                                    {"say": {"speaker": "artie", "text": "Voici le Ticket #0042 — ET un PV émis à 01h02 pour une infraction constatée à 01h15 !"}},
                                    {"say": {"speaker": "brenda", "text": "*GASP !* Émis treize minutes AVANT l'infraction ?! Un Paradoxe Administratif Temporel d'École ! Je n'avais pas frissonné ainsi depuis l'Audit de 2023 !"}},
                                    {"say": {"speaker": "brenda", "text": "*KA-TCHONK !* Votre Badge Classe 4 est revalidé ! Et si un avocat municipal saisit votre colis sans Formulaire 99-Z en triple, citez le Règlement OmniPoste 77-B !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "[Présenter le Ticket #0042 seul]",
                                "when": [{"hasItem": "ticket_002"}, {"notHasItem": "parking_ticket"}, {"notFlag": "got_valid_badge"}],
                                "actions": [
                                    {"say": {"speaker": "brenda", "text": "Magnifique, Ticket #0042 ! Il ne me manque qu'une preuve écrite d'anomalie horaire — un document officiel à l'horodatage impossible (vérifiez votre scooter !)."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Que se passe-t-il si je n'ai pas la signature avant 06h00 ?",
                                "actions": [
                                    {"say": {"speaker": "brenda", "text": "Vos douze années de retraite sont converties en 4 200 tubes de NutriPâte Saveur Neutre. Techniquement nutritif ! Légalement comestible !"}},
                                    {"say": {"speaker": "artie", "text": "Vous savez vraiment fédérer les troupes, Brenda."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Retour au charbon.",
                                "actions": [{"say": {"speaker": "brenda", "text": "N'oubliez pas de sourire de façon contractuelle, Arthur !"}}]
                            }
                        ]
                    }
                }
            },

            # 6. MAÎTRE VIKTOR CRUMB (TRIGGERS LEGAL DUEL!)
            {
                "id": "dlg_crumb",
                "speaker": "crumb",
                "rootNode": "root",
                "onStart": [
                    {
                        "actions": [{"say": {"speaker": "crumb", "text": "Alors, livreur ? Vous me remettez le Colis Zéro à l'amiable, ou vous osez croiser la jurisprudence avec Maître Viktor Crumb ?"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "En garde ! Duel Juridique « Clause & Effet » !",
                                "actions": [
                                    {"say": {"speaker": "crumb", "text": "HAHAHA ! Un coursier qui plaide contre le Cabinet Crumb, Crumb & Petit-Crumb ! Ouvrez vos codes, la séance est ouverte !"}},
                                    {"startDuel": True}
                                ]
                            },
                            {
                                "label": "Pourquoi le Maire Vane tient-il tant à cette caisse ?",
                                "actions": [
                                    {"say": {"speaker": "crumb", "text": "Secret professionnel, Plume ! Disons simplement que quand la ville paie quatorze minutes de trop chaque heure, mes honoraires sont toujours à l'heure !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Je vérifie deux-trois lois et je reviens vous pulvériser.",
                                "actions": [{"say": {"speaker": "crumb", "text": "Je facture le temps d'attente à 400 crédits la minute !"}}]
                            }
                        ]
                    }
                }
            },

            # 7. BARONNE VEXIA VANCE (ONCE FREED!)
            {
                "id": "dlg_vexia",
                "speaker": "vexia",
                "rootNode": "root",
                "onStart": [
                    {
                        "when": [{"flag": "got_signature"}],
                        "actions": [{"say": {"speaker": "vexia", "text": "Votre retraite est sauvée et le Balancier de 1924 est prêt ! Utilisons le Badge du Toit sur la porte blindée à droite !"}}],
                        "openNode": "root"
                    },
                    {
                        "actions": [{"say": {"speaker": "vexia", "text": "Arthur Plume ! Vous avez terrassé Viktor Crumb ET piégé ma domotique ! Passez-moi le Colis Zéro et ce bordereau avant qu'OmniPoste ne ruine votre retraite !"}}],
                        "openNode": "root"
                    }
                ],
                "nodes": {
                    "root": {
                        "choices": [
                            {
                                "label": "[Livrer le Colis Zéro & Faire Signer le Bordereau !]",
                                "when": [{"hasItem": "parcel_zero"}, {"notFlag": "got_signature"}],
                                "actions": [
                                    {"removeItem": "parcel_zero"},
                                    {"removeItem": "clipboard"},
                                    {"addItem": "signed_clipboard"},
                                    {"addItem": "master_pendulum"},
                                    {"setFlag": "got_signature"},
                                    {"playSfx": "fanfare"},
                                    {"say": {"speaker": "artie", "text": "Un Colis Zéro certifié — ni secoué, ni complimenté ! Signez juste sur les pointillés, Madame la Baronne."}},
                                    {"say": {"speaker": "vexia", "text": "Avec un plaisir absolu ! *SCRITCH-SCRATCH !*"}},
                                    {"say": {"speaker": "artie", "text": "De la vraie encre ! Zéro hologramme, zéro clone, zéro avocat ! Ma retraite est SAUVÉE !"}},
                                    {"say": {"speaker": "vexia", "text": "Ouvrons la caisse : voici le Balancier Maître de 1924 ! Prenons le Badge du Toit de Crumb et montons au Clocher remettre l'heure juste !"}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "Pourquoi expédier l'horloge maîtresse par OmniPoste ?",
                                "actions": [
                                    {"say": {"speaker": "vexia", "text": "Parce que le Maire a gelé mon budget de convoi blindé ! Il a oublié une loi universelle : rien n'arrête un coursier OmniPoste à douze minutes de perdre sa retraite."}},
                                    {"say": {"speaker": "artie", "text": "Franchement, ça devrait être notre slogan officiel."}}
                                ],
                                "nextNode": "root"
                            },
                            {
                                "label": "En route pour le Clocher du Toit !",
                                "actions": [{"say": {"speaker": "vexia", "text": "Ouvrez la porte blindée à droite avec le Badge du Toit, Arthur !"}}]
                            }
                        ]
                    }
                }
            }
        ],

        # =====================================================================
        # ADAPTIVE FRENCH HINTS (PRESS 'H' OR CLICK 'AIDE')
        # =====================================================================
        "hints": [
            {
                "when": [{"notFlag": "looted_scooter"}],
                "text": "Commence par inspecter et fouiller ton Scooter OmniPoste sur Ruelle Pluie-Fine : il cache un PV à l'horodatage impossible et ta clé à molette !"
            },
            {
                "when": [{"notFlag": "grigori_inspected_parcel"}],
                "text": "Passe par le Bar à Ramen à gauche de la ruelle, puis entre dans Tic-Tac Brocante au fond et montre le Colis Zéro au Vieux Grigori !"
            },
            {
                "when": [{"notFlag": "fixed_kettle"}],
                "text": "Utilise la Toile Faraday de Grigori sur la Marmite Connectée de Chef Mako pour récupérer son Ticket #0042 et le Bouillon Piment-Fantôme !"
            },
            {
                "when": [{"notFlag": "got_valid_badge"}],
                "text": "Descends dans le Hall du Métro puis prends le tunnel est vers le Dépôt OmniPoste : donne le Ticket #0042 et ton PV Impossible à Superviseuse Brenda !"
            },
            {
                "when": [{"notFlag": "badge_verified"}],
                "text": "Présente ton Badge Validé à M.A.R.V.-9 dans le Hall de la Flèche de Verre pour accéder à l'ascenseur VIP."
            },
            {
                "when": [{"notFlag": "opened_locker"}],
                "text": "Dans le Hall du Métro, verse le Bouillon Piment-Fantôme de Chef Mako sur le Casier #19 gelé — et n'oublie pas les Gants Isolants sur le chariot et le Jeton dans la borne !"
            },
            {
                "when": [{"notFlag": "learned_charter_trixie"}],
                "text": "Rends le Dossier Vane à Trixie dans le Hall du Métro : elle t'apprendra la faille de la Charte Municipale et le secret d'A.U.R.A. !"
            },
            {
                "when": [{"notFlag": "elevator_powered"}],
                "text": "Combine ta Clé à Molette avec les Gants Isolants du métro, descends par la Trappe B2 du hall avec le Pass Maintenance, et arrache la Pince d'Écoute du disjoncteur !"
            },
            {
                "when": [{"notFlag": "won_duel"}],
                "text": "Prends l'Ascenseur VIP jusqu'au Penthouse 99 et affronte Maître Viktor Crumb au Duel Juridique ! (Lis aussi le Classeur RH de Brenda si tu veux toutes les failles.)"
            },
            {
                "when": [{"notFlag": "got_music_box"}],
                "text": "Montre la Pince d'Écoute de Crumb au Vieux Grigori dans sa brocante pour emprunter sa Boîte à Musique 432 Hz !"
            },
            {
                "when": [{"notFlag": "bought_zen_mist"}],
                "text": "Utilise le Jeton de Métro (trouvé dans la borne du métro) sur le Distributeur NutriPâte dans Ruelle Pluie-Fine pour obtenir la Brume Camomille bio !"
            },
            {
                "when": [{"notFlag": "freed_vexia"}],
                "text": "Combine la Boîte à Musique 432 Hz avec la Brume Camomille pour créer le Kit Spa de Fortune, puis utilise-le sur le Capteur Bio A.U.R.A. au Penthouse 99 !"
            },
            {
                "when": [{"notFlag": "got_signature"}],
                "text": "Remets le Colis Zéro à la Baronne Vexia libérée pour décrocher sa signature à l'encre et récupérer le Balancier Maître de 1924 !"
            },
            {
                "when": [{"notFlag": "removed_overclock_chip"}],
                "text": "Ouvre la Porte Blindée du Toit avec le Badge du Toit, puis utilise ta Clé Isolée sur le Chronomètre Civique pour arracher la puce truquée du Maire !"
            },
            {
                "when": [{"notFlag": "restored_city_time"}],
                "text": "Insère le Balancier Maître de 1924 dans la Console du Chronomètre Civique sur le toit pour rétablir l'heure juste sur Néo-Verveine !"
            }
        ]
    }


def build_duel() -> dict:
    return {
        "opponentActor": "crumb",
        "scene": "penthouse_foyer",
        "playerPos": [174, 154],
        "opponentPos": [252, 154],
        "winScore": 3,
        "loseScore": -2,
        "music": "noir_duel",
        "returnMusic": "noir_cyber",
        "showSwords": False,
        "fallbackWrongComeback": "Euh... votre cravate est légèrement de travers, Maître !",
        "hitSpeech": [
            "OBJECTION ! Une citation chanceuse ! Gare à ma contre-requête !"
        ],
        "missSpeech": [
            "Retenu ! Votre rhétorique est aussi périmée que votre badge de coursier !"
        ],
        "winSpeech": [
            "GAH ! MON ATTACHÉ-CASE ! MES HONORAIRES ! MES MOCASSINS MONOGRAMMÉS... ÉRAFLÉS !",
            "Vous avez ridiculisé le barreau municipal, Plume ! Je fais appel devant la Cour Suprême — et je ne paierai PAS le parcmètre !"
        ],
        "loseSpeech": [
            "NON-LIEU ! Revenez quand vous aurez ouvert un code juridique, petit livreur !"
        ],
        "bouts": [
            {
                "insult": "J'ai ruiné des géants jusqu'à les loger dans des cartons !",
                "correctComeback": "Au tarif OmniPoste, vous me devriez 4 crédits pour le carton !",
                "wrongComebacks": [
                    "Cela dit, le carton isole étonnamment bien du vent !",
                    "Raté, j'habite déjà dans un studio de neuf mètres carrés !"
                ]
            },
            {
                "insult": "Mon taux horaire dépasse le loyer de ce penthouse !",
                "correctComeback": "Voilà pourquoi le Maire vole 14 minutes chaque heure !",
                "wrongComebacks": [
                    "Et la mutuelle dentaire est incluse ? Chez nous, non.",
                    "Je parie que vous ne laissez même pas de pourboire !"
                ]
            },
            {
                "insult": "Vous n'êtes qu'un coursier au bordereau cabossé !",
                "correctComeback": "Je suis le seul ici dont le métier livre quelque chose !",
                "wrongComebacks": [
                    "Hé, ce bordereau est en aluminium aérospatial !",
                    "Au moins mon uniforme ne craint pas la pluie !"
                ]
            },
            {
                "insult": "Par Injonction d'Urgence, je saisis le Colis Zéro !",
                "correctComeback": "Règlement 77-B : sans Formulaire 99-Z en triple, c'est illégal !",
                "wrongComebacks": [
                    "Attendez, vous avez pensé à dire « s'il vous plaît » ?",
                    "Brenda va vous lancer un regard extrêmement sévère !"
                ],
                "requiresFlag": "learned_bylaw_brenda"
            },
            {
                "insult": "Votre badge a expiré à 01h00 — vous êtes en infraction !",
                "correctComeback": "Charte 9-C : pas de changement d'heure la nuit, badge valide !",
                "wrongComebacks": [
                    "Le temps est un cercle plat de toute façon, Maître !",
                    "En fait ma montre est restée à l'heure des vacances !"
                ],
                "requiresFlag": "learned_charter_trixie"
            },
            {
                "insult": "Ma probité devant le Barreau est absolument irréprochable !",
                "correctComeback": "Votre numéro de cabinet était pincé sur l'écoute illégale B2 !",
                "wrongComebacks": [
                    "Bien sûr, si par « irréprochable » on entend « très louche » !",
                    "Un pigeon-drone m'a confié que vous étiez suspect !"
                ],
                "requiresFlag": "found_wiretap_evidence"
            }
        ],
        "onWinActions": [
            {"setFlag": "won_duel"},
            {"addItem": "rooftop_keycard"},
            {"playSfx": "fanfare"},
            {"say": {"speaker": "artie", "text": "Affaire classée ! Crumb s'est enfui dans l'ascenseur en laissant tomber son Badge du Toit ! Maintenant, libérons la Baronne Vexia de sa prison-spa !"}}
        ],
        "onLoseActions": [
            {"say": {"speaker": "artie", "text": "Aïe. Crumb manie bien la mauvaise foi juridique. Il me faut plus de dossiers : le Classeur RH de Brenda chez OmniPoste, la Charte chez Trixie au Métro, ou l'écoute au Sous-Sol B2 !"}}
        ]
    }


def _normalize_for_engine(bp: dict) -> dict:
    """Convert readable blueprint shorthand into exact C++ GameLoader schema:
      - item['examine'] -> item['lookDesc']
      - combination['itemA','itemB'] -> combination['items'] = [A, B]
      - hotspot['useItems'] & hotspot['verbs'] -> hotspot['interactions'] = [...]
      - exit hotspots also populate exit['lookText'] when look_at text exists
    """
    for item in bp.get("items", []):
        if "examine" in item and "lookDesc" not in item:
            item["lookDesc"] = item.pop("examine")

    for combo in bp.get("combinations", []):
        if "itemA" in combo and "itemB" in combo and "items" not in combo:
            combo["items"] = [combo.pop("itemA"), combo.pop("itemB")]

    for sc in bp.get("scenes", []):
        for hs in sc.get("hotspots", []):
            interactions: List[dict] = list(hs.get("interactions", []))

            # 1. Item-specific interactions first (support BOTH 'use' and 'give'!)
            use_items = hs.pop("useItems", None)
            if isinstance(use_items, dict):
                for item_id, actions in use_items.items():
                    interactions.append({
                        "verbs": ["use", "give"],
                        "items": [item_id],
                        "actions": actions,
                    })

            # 2. Plain verb interactions (only when no item is held -> items: ["none"])
            verbs = hs.pop("verbs", None)
            if isinstance(verbs, dict):
                # Populate exit.lookText cleanly if present
                if "exit" in hs and "look_at" in verbs and "lookText" not in hs["exit"]:
                    first_say = verbs["look_at"][0].get("say") if verbs["look_at"] else None
                    if isinstance(first_say, dict) and "text" in first_say:
                        hs["exit"]["lookText"] = first_say["text"]
                for verb_name, actions in verbs.items():
                    interactions.append({
                        "verbs": [verb_name],
                        "items": ["none"],
                        "actions": actions,
                    })

            if interactions:
                hs["interactions"] = interactions

    return bp


def main() -> None:
    print("1/4 Generating 21 bespoke 16x16 pixel-art icons...")
    generate_item_icons()

    print("2/4 Generating custom cyberpunk-noir cast sprites & portraits...")
    generate_cast_assets()

    print("3/4 Baking HD RGB24 .vimg backgrounds from art_raw/contre_signature/...")
    missing = bake_hd_backgrounds()
    if missing:
        print(f"WARNING: Missing {len(missing)} raw art PNGs: {missing}")

    print("4/4 Compiling blueprint + duel.json + starting inventory...")
    bp = _normalize_for_engine(build_blueprint())
    report = build_from_blueprint(bp, overwrite=True)

    # Write duel.json & enhance game.json (duelFile, starting items in onStartActions, custom French duel UI)
    write_json(PACK_DIR / "duel.json", build_duel())

    manifest_path = PACK_DIR / "game.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["duelFile"] = "duel.json"
    manifest["windowTitle"] = "Contre Signature  -  Néo-Verveine (Secteur 9)"
    manifest["ui"]["progressLabel"] = "ÉTAPES"
    manifest["ui"]["hintHoverText"] = "Demander un indice pragmatique à Artie"
    manifest["ui"]["duelHeader"] = "DUEL JURIDIQUE : CLAUSE & EFFET"
    manifest["ui"]["duelPromptChoose"] = "DUEL JURIDIQUE ! Choisissez votre meilleure répartie !"
    manifest["ui"]["duelPromptWait"] = "Objection ! Les articles de loi s'entrechoquent !"

    # Prepend starting inventory items before Artie's intro monologue
    start_items = [
        {"addItem": "parcel_zero"},
        {"addItem": "clipboard"},
        {"addItem": "expired_badge"},
    ]
    manifest["titleScreen"]["onStartActions"] = start_items + manifest["titleScreen"].get("onStartActions", [])
    write_json(manifest_path, manifest)

    # Re-run deep validation after manifest & duel updates
    final_report = deep_validate("contre_signature")
    print(json.dumps(final_report, indent=2, ensure_ascii=False))
    if not final_report.get("ok"):
        sys.exit(1)


if __name__ == "__main__":
    main()
