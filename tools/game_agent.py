#!/usr/bin/env python3
"""
Agent-First SDK & Structured JSON CLI for the Modular Adventure Engine.

Designed so AI agents (Claude, Codex, Gemini, Antigravity, MCP tools) can:
  1. Discover exact engine capabilities, schemas, assets, and ASCII tile legends (`describe`)
  2. Build an entire playable multi-scene game pack from ONE JSON blueprint (`build-blueprint`)
  3. Upsert individual scenes (with ASCII tilemaps), hotspots, dialogues, items, or actors
  4. Deep-validate all cross-references, assets, and walkability with structured fix hints (`validate`)
  5. Run headless C++ engine QA tests (`qa`) and capture PNG screenshots (`capture`) for visual inspection
  6. Sync any pack into `romfs/` for Switch `.nro` or default desktop builds (`sync`)

Every CLI subcommand emits strict JSON to stdout (`{"ok": true|false, ...}`).
Also importable directly in Python: `from tools.game_agent import build_from_blueprint, deep_validate`.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GAMES_DIR = ROOT / "games"
ROMFS_DIR = ROOT / "romfs"
SCHEMAS_DIR = ROOT / "schemas"
ENGINE_BIN = ROOT / "velvet_cove"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from new_game import UI_PRESETS, sanitize_id, write_json  # noqa: E402
from sync_game_pack import sync_pack_to_romfs  # noqa: E402
from vimg_utils import THEMES, bake_uploaded_image_to_vimg, generate_themed_tileset  # noqa: E402


# Default 16-tile ASCII legend matching generate_themed_tileset() in vimg_utils.py
DEFAULT_ASCII_LEGEND: Dict[str, int] = {
    ".": 0,   # empty / transparent
    " ": 0,   # empty / transparent
    "S": 1,   # starry night sky (solid)
    "~": 2,   # animated water frame A (solid, water)
    "=": 3,   # animated water frame B (solid, water)
    "#": 4,   # brick / stone wall (solid)
    "_": 5,   # exterior wooden/stone deck floor (walkable)
    ",": 6,   # interior cobblestone/carpet floor (walkable)
    "D": 7,   # arched doorway (solid)
    "B": 8,   # wooden crate / chest (solid, transparent edges)
    "L": 9,   # glowing lantern post (decor, walkable)
    "C": 10,  # interactive console / pedestal (solid)
    "T": 11,  # overhead timber beam (foreground)
    "-": 12,  # stone parapet / railing (solid)
    "g": 13,  # grass / moss floor (walkable)
    "f": 14,  # bush / foliage (solid)
    "W": 15,  # glowing window (solid)
    "R": 16,  # decorative rug / inlay (walkable)
}

VALID_VERBS = {
    "walk_to", "give", "open", "close", "pick_up",
    "look_at", "talk_to", "use", "push", "pull",
}
VALID_MUSIC = {
    "title", "overlook", "tavern", "voodoo", "pier", "duel", "victory",
    "noir_title", "noir_alley", "noir_lounge", "noir_bureau", "noir_cyber", "noir_duel", "noir_victory",
}
VALID_SFX = {
    "hover", "click", "step", "pickup", "talk", "potion", "door",
    "sword_clash", "sword_win", "sword_lose", "fanfare", "rimshot", "splash",
}


# =============================================================================
# GEOMETRY & WALKABILITY HELPERS (EXACT MATCH TO src/world.cpp)
# =============================================================================

def _point_in_polygon(x: float, y: float, poly: List[List[float]]) -> bool:
    if len(poly) < 3:
        return True
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i][0], poly[i][1]
        xj, yj = poly[j][0], poly[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-6) + xi):
            inside = not inside
        j = i
    return inside


def _is_tile_blocked(scene: dict, tilesets_by_id: Dict[str, dict], x: float, y: float) -> bool:
    for layer in scene.get("tileLayers", []):
        ts = tilesets_by_id.get(layer.get("tileset", ""))
        if not ts:
            continue
        tw = int(ts.get("tileW", 16))
        th = int(ts.get("tileH", 16))
        if tw <= 0 or th <= 0:
            continue
        lx = int(math.floor(x)) - int(layer.get("offsetX", 0))
        ly = int(math.floor(y)) - int(layer.get("offsetY", 0))
        if lx < 0 or ly < 0:
            continue
        tx, ty = lx // tw, ly // th
        rows = layer.get("rows")
        if isinstance(rows, list):
            if ty < 0 or ty >= len(rows) or tx < 0 or tx >= len(rows[ty]):
                continue
            gid = int(rows[ty][tx])
        else:
            w = int(layer.get("width", 0))
            h = int(layer.get("height", 0))
            data = layer.get("data", [])
            if tx < 0 or tx >= w or ty < 0 or ty >= h:
                continue
            idx = ty * w + tx
            if idx >= len(data):
                continue
            gid = int(data[idx])
        if gid <= 0:
            continue
        if layer.get("collision", False):
            return True
        meta = ts.get("tiles", {}).get(str(gid), {})
        if meta.get("solid", False):
            return True
    return False


def _is_point_walkable(scene: dict, tilesets_by_id: Dict[str, dict], x: float, y: float) -> bool:
    poly = scene.get("walkPoly", [])
    if len(poly) >= 3:
        if not _point_in_polygon(x, y, poly):
            return False
    else:
        wb = scene.get("walkBounds", {})
        min_x = wb.get("minX", 20)
        max_x = wb.get("maxX", 406)
        min_y = wb.get("minY", 134)
        max_y = wb.get("maxY", 168)
        if x < min_x or x > max_x or y < min_y or y > max_y:
            return False

    for obs in scene.get("obstacles", []):
        # Check unconditional obstacles (or notInMode duel)
        box = obs.get("rect", [0, 0, 0, 0])
        if len(box) >= 4 and x > box[0] and x < box[0] + box[2] and y > box[1] and y < box[1] + box[3]:
            return False

    if _is_tile_blocked(scene, tilesets_by_id, x, y):
        return False
    return True


def _suggest_walkable_point(scene: dict, tilesets_by_id: Dict[str, dict], x: float, y: float) -> Optional[List[int]]:
    wb = scene.get("walkBounds", {})
    bx = max(wb.get("minX", 20), min(wb.get("maxX", 406), x))
    by = max(wb.get("minY", 116), min(wb.get("maxY", 166), y))
    if _is_point_walkable(scene, tilesets_by_id, bx, by):
        return [int(round(bx)), int(round(by))]
    for rad in range(4, 160, 4):
        for k in range(16):
            ang = k * (2.0 * math.pi / 16.0)
            cx = int(round(bx + math.cos(ang) * rad))
            cy = int(round(by + math.sin(ang) * rad))
            if 0 <= cx < 426 and 0 <= cy < 174 and _is_point_walkable(scene, tilesets_by_id, cx, cy):
                return [cx, cy]
    return None


# =============================================================================
# ASCII TILEMAP COMPILER & BLUEPRINT BUILDER
# =============================================================================

def compile_ascii_layer(layer_spec: dict, default_tileset: str = "main_tiles") -> dict:
    """Compile an agent-friendly ASCII tilemap layer into engine `tileLayers` format."""
    legend = dict(DEFAULT_ASCII_LEGEND)
    legend.update({str(k): int(v) for k, v in layer_spec.get("legend", {}).items()})

    raw_rows = layer_spec.get("rows", [])
    rows: List[List[int]] = []
    for r_idx, line in enumerate(raw_rows):
        row_vals: List[int] = []
        for c_idx, ch in enumerate(line):
            if ch not in legend:
                raise ValueError(
                    f"Unknown ASCII tile char '{ch}' at row {r_idx}, col {c_idx} in layer '{layer_spec.get('name')}'"
                )
            row_vals.append(legend[ch])
        rows.append(row_vals)

    return {
        "name": layer_spec.get("name", "ground"),
        "tileset": layer_spec.get("tileset", default_tileset),
        "offsetX": int(layer_spec.get("offsetX", 0)),
        "offsetY": int(layer_spec.get("offsetY", 0)),
        "foreground": bool(layer_spec.get("foreground", False)),
        "collision": bool(layer_spec.get("collision", False)),
        "rows": rows,
    }


def _resolve_pack_dir(game_id: str) -> Path:
    p = Path(game_id)
    if p.is_dir() and (p / "game.json").is_file():
        return p
    return GAMES_DIR / sanitize_id(game_id)


def _asset_exists(pack_dir: Path, filename: str) -> bool:
    if not filename:
        return True
    name = Path(filename).name
    return any(
        cand.is_file()
        for cand in (pack_dir / "assets" / name, pack_dir / name, ROMFS_DIR / name)
    )


def build_from_blueprint(blueprint: dict, overwrite: bool = True) -> dict:
    """
    Compile a single-file declarative blueprint JSON into a complete, validated
    game pack under games/<id>/ + baked themed .vimg tileset.
    """
    gid = sanitize_id(blueprint["id"])
    title = blueprint.get("title") or gid.replace("_", " ").title()
    theme = blueprint.get("theme", "island_harbor")
    if theme not in THEMES:
        raise ValueError(f"Unknown theme '{theme}'. Valid themes: {sorted(THEMES.keys())}")
    lang = blueprint.get("lang", "en")
    if lang not in UI_PRESETS:
        lang = "en"

    pack_dir = GAMES_DIR / gid
    if pack_dir.exists() and not overwrite:
        raise FileExistsError(f"Game pack already exists: {pack_dir}")
    pack_dir.mkdir(parents=True, exist_ok=True)

    tcfg = THEMES[theme]
    ui_pre = UI_PRESETS[lang]
    player_actor = blueprint.get("playerActor", "hero")

    # 1. Bake themed 16x16 tileset into pack/assets/
    ts_path, ts_meta = generate_themed_tileset(theme, pack_dir / "assets" / f"tiles_{theme}.vimg")
    tilesets = blueprint.get("tilesets")
    if not tilesets:
        tilesets = [ts_meta]
    write_json(pack_dir / "tilesets.json", {"tilesets": tilesets})
    default_ts_id = tilesets[0]["id"]

    # 2. Actors (use blueprint actors or clean defaults)
    actors = blueprint.get("actors")
    if not actors:
        actors = [
            {
                "id": player_actor,
                "name": player_actor.upper(),
                "sprite": "spr_julian.vimg",
                "frameW": 28,
                "frameH": 48,
                "portrait": "port_julian.vimg",
                "speechColor": [255, 248, 224],
                "borderColor": [244, 198, 92],
                "portraitRight": False,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 4.8,
                "idleAltThreshold": 4.0,
                "talkFrame": 5,
                "walkFrames": [2, 3, 4, 3],
                "speechOffsetY": -52,
            },
            {
                "id": "guide",
                "name": "GUIDE",
                "sprite": "spr_isolde.vimg",
                "frameW": 28,
                "frameH": 48,
                "portrait": "port_isolde.vimg",
                "speechColor": [102, 240, 222],
                "borderColor": [238, 96, 136],
                "portraitRight": True,
                "idleFrame": 0,
                "idleAltFrame": 1,
                "idleCyclePeriod": 5.0,
                "idleAltThreshold": 4.2,
                "talkFrame": 2,
            },
        ]
    write_json(pack_dir / "actors.json", {"actors": actors})

    # 3. Items & combinations
    write_json(
        pack_dir / "items.json",
        {
            "items": blueprint.get("items", []),
            "combinations": blueprint.get("combinations", []),
        },
    )

    # 4. Scenes (compile any asciiLayers into tileLayers)
    raw_scenes = blueprint.get("scenes", [])
    if not raw_scenes:
        raise ValueError("Blueprint must include at least one scene in 'scenes'.")
    scene_files: List[str] = []
    for sc_in in raw_scenes:
        sc = dict(sc_in)
        sid = sanitize_id(sc["id"])
        sc["id"] = sid
        sc.setdefault("music", tcfg["music_ext"])
        sc.setdefault("backgroundColor", tcfg["bg_color"])
        sc.setdefault("walkBounds", {"minX": 24, "maxX": 402, "minY": 116, "maxY": 166})
        sc.setdefault("scaleTop", 0.92)
        sc.setdefault("scaleBottom", 1.04)
        sc.setdefault("navWaypoints", [[120, 144], [250, 144]])
        sc.setdefault("lights", [])
        sc.setdefault("particles", {"count": 14, "rise": False, "colors": [[255, 232, 150]]})

        tile_layers = list(sc.get("tileLayers", []))
        if "asciiLayers" in sc:
            for al in sc.pop("asciiLayers"):
                tile_layers.append(compile_ascii_layer(al, default_tileset=default_ts_id))
        if tile_layers:
            sc["tileLayers"] = tile_layers

        rel = f"scenes/{sid}.json"
        write_json(pack_dir / rel, sc)
        scene_files.append(rel)

    # 5. Dialogues
    dialogue_files: List[str] = []
    for dlg_in in blueprint.get("dialogues", []):
        dlg = dict(dlg_in)
        did = sanitize_id(dlg["id"])
        dlg["id"] = did
        dlg.setdefault("rootNode", "root")
        rel = f"dialogues/{did}.json"
        write_json(pack_dir / rel, dlg)
        dialogue_files.append(rel)

    # 6. Manifest game.json
    start_scene = sanitize_id(blueprint.get("startScene") or raw_scenes[0]["id"])
    start_spawn = blueprint.get("startSpawn", [120, 144])
    intro_actions = [
        {"say": {"speaker": player_actor, "text": line}}
        for line in blueprint.get("introLines", [])
    ]
    end_cfg = blueprint.get("ending", {})
    progress_flags = blueprint.get("progressFlags", [])

    manifest = {
        "id": gid,
        "windowTitle": blueprint.get("windowTitle") or f"{title}  -  Custom Adventure",
        "playerActor": player_actor,
        "startScene": start_scene,
        "startSpawn": start_spawn,
        "startFacingLeft": bool(blueprint.get("startFacingLeft", False)),
        "titleMusic": blueprint.get("titleMusic", "title"),
        "victoryMusic": blueprint.get("victoryMusic", "victory"),
        "actorsFile": "actors.json",
        "itemsFile": "items.json",
        "tilesetsFile": "tilesets.json",
        "scenes": scene_files,
        "dialogues": dialogue_files,
        "titleScreen": {
            "background": blueprint.get("titleBackground", ""),
            "eyebrow": blueprint.get("eyebrow", tcfg["label"].upper()),
            "title": title.upper(),
            "subtitle": blueprint.get("subtitle", "A CUSTOM MODULAR ADVENTURE"),
            "tagline": blueprint.get("tagline", ""),
            "prompt": ui_pre["prompt"],
            "controlsHint": "SWITCH: L-STICK + A/B/X/Y + TOUCH  |  MAC: MOUSE + F2 CRT + M MUTE",
            "onStartActions": intro_actions,
        },
        "endingScreen": {
            "background": end_cfg.get("background", ""),
            "leftPortrait": end_cfg.get("leftPortrait", player_actor),
            "rightPortrait": end_cfg.get("rightPortrait", actors[1]["id"] if len(actors) > 1 else ""),
            "centerSymbol": end_cfg.get("centerSymbol", "*"),
            "title": end_cfg.get("title", "ADVENTURE COMPLETE!"),
            "body": end_cfg.get("body", f"You completed {title}!"),
            "prompt": ui_pre["endPrompt"],
        },
        "ui": {
            "verbs": blueprint.get("verbs", ui_pre["verbs"]),
            "prepGive": ui_pre["prepGive"],
            "prepUse": ui_pre["prepUse"],
            "progressLabel": ui_pre["progressLabel"],
            "progressTotal": max(1, len(progress_flags)),
            "progressFlags": progress_flags,
            "hintButtonLabel": ui_pre["hintButtonLabel"],
            "hintHoverText": ui_pre["hintHoverText"],
            "dialoguePrompt": ui_pre["dialoguePrompt"],
            "duelPromptChoose": ui_pre["duelPromptChoose"],
            "duelPromptWait": ui_pre["duelPromptWait"],
            "duelContinuePrompt": ui_pre["duelContinuePrompt"],
            "duelHeader": ui_pre["duelHeader"],
            "pauseTitle": f"PAUSE - {title.upper()}",
            "pauseResume": ui_pre["pauseResume"],
            "pauseQuit": ui_pre["pauseQuit"],
        },
        "defaults": blueprint.get("defaults", {
            "defaultAction": "Nothing happens.",
            "defaultCombine": "Those items don't combine.",
            "defaultExitItem": "I can just walk through there.",
            "defaultExitClose": "Better leave it open.",
            "defaultExitPickup": "Too heavy to carry.",
            "defaultExitTalk": "It doesn't answer back.",
            "defaultHint": "Look around closely and talk to everyone.",
        }),
        "hints": blueprint.get("hints", []),
    }
    write_json(pack_dir / "game.json", manifest)

    report = deep_validate(gid)
    report["packDir"] = str(pack_dir)
    report["tilesetAsset"] = ts_path.name
    return report


# =============================================================================
# DEEP SEMANTIC VALIDATOR & LINTER (STRUCTURED ERRORS + FIX HINTS)
# =============================================================================

def deep_validate(game_id: str) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    errors: List[dict] = []
    warnings: List[dict] = []

    def err(code: str, file: str, msg: str, hint: Optional[Any] = None) -> None:
        e: Dict[str, Any] = {"code": code, "file": file, "message": msg}
        if hint is not None:
            e["hint"] = hint
        errors.append(e)

    def warn(code: str, file: str, msg: str) -> None:
        warnings.append({"code": code, "file": file, "message": msg})

    manifest_path = pack_dir / "game.json"
    if not manifest_path.is_file():
        err("MISSING_MANIFEST", str(manifest_path), "Missing game.json manifest")
        return {"ok": False, "gameId": game_id, "errors": errors, "warnings": warnings}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        err("INVALID_JSON", "game.json", str(exc))
        return {"ok": False, "gameId": game_id, "errors": errors, "warnings": warnings}

    def load_opt(rel: str, default: Any) -> Any:
        p = pack_dir / rel
        if not p.is_file():
            return default
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            err("INVALID_JSON", rel, str(exc))
            return default

    actors_data = load_opt(manifest.get("actorsFile", "actors.json"), {"actors": []})
    items_data = load_opt(manifest.get("itemsFile", "items.json"), {"items": [], "combinations": []})
    tilesets_data = load_opt(manifest.get("tilesetsFile", "tilesets.json"), {"tilesets": []})

    actors_by_id = {a["id"]: a for a in actors_data.get("actors", []) if "id" in a}
    items_by_id = {i["id"]: i for i in items_data.get("items", []) if "id" in i}
    tilesets_by_id = {t["id"]: t for t in tilesets_data.get("tilesets", []) if "id" in t}

    # Check actor/item/tileset assets
    for aid, a in actors_by_id.items():
        if not _asset_exists(pack_dir, a.get("sprite", "")):
            err("MISSING_ASSET", "actors.json", f"Actor '{aid}' missing sprite '{a.get('sprite')}'")
        if a.get("portrait") and not _asset_exists(pack_dir, a.get("portrait", "")):
            err("MISSING_ASSET", "actors.json", f"Actor '{aid}' missing portrait '{a.get('portrait')}'")

    for iid, it in items_by_id.items():
        if it.get("icon") and not _asset_exists(pack_dir, it.get("icon", "")):
            err("MISSING_ASSET", "items.json", f"Item '{iid}' missing icon '{it.get('icon')}'")

    for tid, ts in tilesets_by_id.items():
        if not _asset_exists(pack_dir, ts.get("image", "")):
            err("MISSING_ASSET", "tilesets.json", f"Tileset '{tid}' missing image '{ts.get('image')}'")

    # Load dialogues
    dialogues_by_id: Dict[str, dict] = {}
    for df in manifest.get("dialogues", []):
        p = pack_dir / df
        if not p.is_file():
            err("MISSING_FILE", df, f"Dialogue file not found: {df}")
            continue
        d = load_opt(df, None)
        if d and "id" in d:
            dialogues_by_id[d["id"]] = d

    # Load scenes
    scenes_by_id: Dict[str, Tuple[str, dict]] = {}
    for sf in manifest.get("scenes", []):
        p = pack_dir / sf
        if not p.is_file():
            err("MISSING_FILE", sf, f"Scene file not found: {sf}")
            continue
        s = load_opt(sf, None)
        if s and "id" in s:
            scenes_by_id[s["id"]] = (sf, s)

    # Check player & startScene
    player_id = manifest.get("playerActor", "")
    if player_id and player_id not in actors_by_id:
        err("UNKNOWN_ACTOR", "game.json", f"playerActor '{player_id}' not defined in actors.json")

    start_scene = manifest.get("startScene", "")
    if start_scene not in scenes_by_id:
        err("UNKNOWN_SCENE", "game.json", f"startScene '{start_scene}' not found in scenes")
    else:
        sf, sc = scenes_by_id[start_scene]
        sp = manifest.get("startSpawn", [120, 144])
        if len(sp) >= 2 and not _is_point_walkable(sc, tilesets_by_id, sp[0], sp[1]):
            hint = _suggest_walkable_point(sc, tilesets_by_id, sp[0], sp[1])
            err("UNWALKABLE_SPAWN", "game.json", f"startSpawn {sp} is blocked in scene '{start_scene}'", hint=hint)

    # Helper to validate actions recursively
    def check_actions(actions: list, file_label: str, local_hotspots: Optional[set] = None) -> None:
        for act in actions or []:
            if not isinstance(act, dict):
                continue
            if "say" in act and isinstance(act["say"], dict):
                spk = act["say"].get("speaker", "")
                if spk and spk not in actors_by_id:
                    err("UNKNOWN_ACTOR", file_label, f"say references unknown speaker '{spk}'")
            if "addItem" in act and act["addItem"] not in items_by_id:
                err("UNKNOWN_ITEM", file_label, f"addItem references unknown item '{act['addItem']}'")
            if "removeItem" in act and act["removeItem"] not in items_by_id:
                err("UNKNOWN_ITEM", file_label, f"removeItem references unknown item '{act['removeItem']}'")
            if "playSfx" in act and act["playSfx"] not in VALID_SFX:
                err("UNKNOWN_SFX", file_label, f"Unknown SFX '{act['playSfx']}'", hint=sorted(VALID_SFX))
            if "setMusic" in act and act["setMusic"] not in VALID_MUSIC:
                err("UNKNOWN_MUSIC", file_label, f"Unknown music '{act['setMusic']}'", hint=sorted(VALID_MUSIC))
            if "startDialogue" in act and act["startDialogue"] not in dialogues_by_id:
                err("UNKNOWN_DIALOGUE", file_label, f"startDialogue references unknown dialogue '{act['startDialogue']}'")
            if "enterScene" in act:
                es = act["enterScene"]
                if es.get("scene") not in scenes_by_id:
                    err("UNKNOWN_SCENE", file_label, f"enterScene references unknown scene '{es.get('scene')}'")
            if "triggerHotspot" in act and local_hotspots is not None:
                th = act["triggerHotspot"]
                if th.get("hotspot") not in local_hotspots:
                    err("UNKNOWN_HOTSPOT", file_label, f"triggerHotspot references unknown hotspot '{th.get('hotspot')}'")
            if "if" in act and isinstance(act["if"], dict):
                check_actions(act["if"].get("then", []), file_label, local_hotspots)
                check_actions(act["if"].get("else", []), file_label, local_hotspots)

    # Validate scenes in depth
    for sid, (sf, sc) in scenes_by_id.items():
        if sc.get("music") and sc["music"] not in VALID_MUSIC:
            err("UNKNOWN_MUSIC", sf, f"Unknown music track '{sc['music']}'", hint=sorted(VALID_MUSIC))
        if sc.get("background") and not _asset_exists(pack_dir, sc["background"]):
            err("MISSING_ASSET", sf, f"Missing scene background '{sc['background']}'")

        for layer in sc.get("tileLayers", []):
            ts_id = layer.get("tileset", "")
            if ts_id not in tilesets_by_id:
                err("UNKNOWN_TILESET", sf, f"Tile layer '{layer.get('name')}' references unknown tileset '{ts_id}'")

        for ap in sc.get("actors", []):
            if ap.get("actor") not in actors_by_id:
                err("UNKNOWN_ACTOR", sf, f"Scene places unknown actor '{ap.get('actor')}'")

        for pr in sc.get("props", []):
            if pr.get("type") == "item_icon" and pr.get("item") not in items_by_id:
                err("UNKNOWN_ITEM", sf, f"Prop references unknown item '{pr.get('item')}'")
            if pr.get("type") == "sprite" and not _asset_exists(pack_dir, pr.get("image", "")):
                err("MISSING_ASSET", sf, f"Prop missing sprite '{pr.get('image')}'")

        hs_ids = {h.get("id") for h in sc.get("hotspots", []) if h.get("id")}
        for hs in sc.get("hotspots", []):
            hid = hs.get("id", "?")
            dv = hs.get("defaultVerb", "look_at")
            if dv not in VALID_VERBS:
                err("UNKNOWN_VERB", sf, f"Hotspot '{hid}' invalid defaultVerb '{dv}'", hint=sorted(VALID_VERBS))

            wt = hs.get("walkTo")
            if isinstance(wt, list) and len(wt) >= 2:
                if not _is_point_walkable(sc, tilesets_by_id, wt[0], wt[1]):
                    hint = _suggest_walkable_point(sc, tilesets_by_id, wt[0], wt[1])
                    err(
                        "UNWALKABLE_HOTSPOT",
                        sf,
                        f"Hotspot '{hid}' walkTo {wt} is blocked (solid tile or outside walkBounds/walkPoly)",
                        hint={"suggestedWalkTo": hint},
                    )
            else:
                err("MISSING_WALKTO", sf, f"Hotspot '{hid}' missing valid walkTo [x, y]")

            if hs.get("exit"):
                ex = hs["exit"]
                tgt = ex.get("targetScene", "")
                if tgt not in scenes_by_id:
                    err("UNKNOWN_SCENE", sf, f"Exit '{hid}' targets unknown scene '{tgt}'")
                else:
                    _, tgt_sc = scenes_by_id[tgt]
                    sp = ex.get("spawn", [120, 144])
                    if len(sp) >= 2 and not _is_point_walkable(tgt_sc, tilesets_by_id, sp[0], sp[1]):
                        hint = _suggest_walkable_point(tgt_sc, tilesets_by_id, sp[0], sp[1])
                        err(
                            "UNWALKABLE_EXIT_SPAWN",
                            sf,
                            f"Exit '{hid}' spawn {sp} in target scene '{tgt}' is blocked",
                            hint={"suggestedSpawn": hint},
                        )

            for rule in hs.get("interactions", []):
                for v in rule.get("verbs", []):
                    if v != "*" and v not in VALID_VERBS:
                        err("UNKNOWN_VERB", sf, f"Hotspot '{hid}' interaction has invalid verb '{v}'")
                for it_req in rule.get("items", []):
                    if it_req not in ("*", "none", "any_item") and it_req not in items_by_id:
                        err("UNKNOWN_ITEM", sf, f"Hotspot '{hid}' interaction references unknown item '{it_req}'")
                check_actions(rule.get("actions", []), sf, hs_ids)

    # Validate dialogues
    for did, dlg in dialogues_by_id.items():
        dfile = f"dialogues/{did}.json"
        if dlg.get("speaker") and dlg["speaker"] not in actors_by_id:
            err("UNKNOWN_ACTOR", dfile, f"Dialogue '{did}' speaker '{dlg['speaker']}' not in actors.json")
        nodes = dlg.get("nodes", {})
        root_node = dlg.get("rootNode", "root")
        if root_node not in nodes:
            err("MISSING_NODE", dfile, f"Dialogue '{did}' rootNode '{root_node}' not in nodes")
        for sr in dlg.get("onStart", []):
            check_actions(sr.get("actions", []), dfile)
            if sr.get("openNode") and sr["openNode"] not in nodes:
                err("UNKNOWN_NODE", dfile, f"onStart openNode '{sr['openNode']}' not in nodes")
        for nid, node in nodes.items():
            for ch in node.get("choices", []):
                nxt = ch.get("nextNode", "")
                if nxt and nxt not in nodes:
                    err("UNKNOWN_NODE", dfile, f"Node '{nid}' choice points to unknown nextNode '{nxt}'")
                check_actions(ch.get("actions", []), dfile)

    # Validate combinations & hints
    for combo in items_data.get("combinations", []):
        for it_id in combo.get("items", []):
            if it_id not in items_by_id:
                err("UNKNOWN_ITEM", "items.json", f"Combination references unknown item '{it_id}'")
        check_actions(combo.get("actions", []), "items.json")

    for h in manifest.get("hints", []):
        spk = h.get("speaker", "")
        if spk and spk not in actors_by_id:
            warn("UNKNOWN_HINT_SPEAKER", "game.json", f"Hint speaker '{spk}' not in actors.json")

    return {
        "ok": len(errors) == 0,
        "gameId": pack_dir.name,
        "summary": {
            "scenes": len(scenes_by_id),
            "actors": len(actors_by_id),
            "items": len(items_by_id),
            "tilesets": len(tilesets_by_id),
            "dialogues": len(dialogues_by_id),
        },
        "errors": errors,
        "warnings": warnings,
    }


# =============================================================================
# GRANULAR AGENT MUTATIONS & ENGINE RUNNERS
# =============================================================================

def describe_capabilities() -> dict:
    """Return a single machine-readable spec of everything an agent needs to build a game."""
    packs = []
    if GAMES_DIR.is_dir():
        for d in sorted(GAMES_DIR.iterdir()):
            if d.is_dir() and (d / "game.json").is_file():
                packs.append(d.name)

    shared_assets = sorted(p.name for p in ROMFS_DIR.glob("*.vimg")) if ROMFS_DIR.is_dir() else []
    schemas = sorted(f"schemas/{p.name}" for p in SCHEMAS_DIR.glob("*.json")) if SCHEMAS_DIR.is_dir() else []

    return {
        "ok": True,
        "engine": {
            "virtualResolution": [426, 240],
            "sceneViewport": [426, 174],
            "tileSize": [16, 16],
            "recommendedTileGrid": [27, 11],
            "binaryBuilt": ENGINE_BIN.is_file(),
        },
        "themes": {k: v["label"] for k, v in THEMES.items()},
        "languages": sorted(UI_PRESETS.keys()),
        "verbs": sorted(VALID_VERBS),
        "musicTracks": sorted(VALID_MUSIC),
        "sfx": sorted(VALID_SFX),
        "defaultAsciiTileLegend": DEFAULT_ASCII_LEGEND,
        "sharedRomfsAssets": shared_assets,
        "schemas": schemas,
        "installedPacks": packs,
    }


def upsert_scene(game_id: str, scene_spec: dict) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    manifest_path = pack_dir / "game.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    sc = dict(scene_spec)
    sid = sanitize_id(sc["id"])
    sc["id"] = sid

    if "asciiLayers" in sc:
        ts_file = pack_dir / manifest.get("tilesetsFile", "tilesets.json")
        default_ts = "main_tiles"
        if ts_file.is_file():
            ts_list = json.loads(ts_file.read_text(encoding="utf-8")).get("tilesets", [])
            if ts_list:
                default_ts = ts_list[0]["id"]
        tile_layers = list(sc.get("tileLayers", []))
        for al in sc.pop("asciiLayers"):
            tile_layers.append(compile_ascii_layer(al, default_tileset=default_ts))
        sc["tileLayers"] = tile_layers

    rel = f"scenes/{sid}.json"
    write_json(pack_dir / rel, sc)
    if rel not in manifest.get("scenes", []):
        manifest.setdefault("scenes", []).append(rel)
        write_json(manifest_path, manifest)

    return deep_validate(pack_dir.name)


def upsert_hotspot(game_id: str, scene_id: str, hotspot_spec: dict) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    sid = sanitize_id(scene_id)
    scene_path = pack_dir / "scenes" / f"{sid}.json"
    if not scene_path.is_file():
        raise FileNotFoundError(f"Scene not found: {scene_path}")
    sc = json.loads(scene_path.read_text(encoding="utf-8"))
    hid = hotspot_spec["id"]
    hotspots = [h for h in sc.get("hotspots", []) if h.get("id") != hid]
    hotspots.append(hotspot_spec)
    sc["hotspots"] = hotspots
    write_json(scene_path, sc)
    return deep_validate(pack_dir.name)


def upsert_dialogue(game_id: str, dialogue_spec: dict) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    manifest_path = pack_dir / "game.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    dlg = dict(dialogue_spec)
    did = sanitize_id(dlg["id"])
    dlg["id"] = did
    rel = f"dialogues/{did}.json"
    write_json(pack_dir / rel, dlg)
    if rel not in manifest.get("dialogues", []):
        manifest.setdefault("dialogues", []).append(rel)
        write_json(manifest_path, manifest)
    return deep_validate(pack_dir.name)


def upsert_item(game_id: str, item_spec: dict) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    items_path = pack_dir / "items.json"
    data = json.loads(items_path.read_text(encoding="utf-8")) if items_path.is_file() else {"items": [], "combinations": []}
    iid = sanitize_id(item_spec["id"])
    item_copy = dict(item_spec)
    item_copy["id"] = iid
    data["items"] = [i for i in data.get("items", []) if i.get("id") != iid]
    data["items"].append(item_copy)
    write_json(items_path, data)
    return deep_validate(pack_dir.name)


def run_qa(game_id: str) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    if not ENGINE_BIN.is_file():
        return {"ok": False, "error": "Binary ./velvet_cove not built. Run: make -f Makefile.mac all"}
    proc = subprocess.run(
        [str(ENGINE_BIN), "--game", str(pack_dir), "--qa-test"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    lines = (proc.stdout + "\n" + proc.stderr).splitlines()
    passed = [l.replace("[QA PASS] ", "").strip() for l in lines if "[QA PASS]" in l]
    failed = [l.replace("[QA FAIL] ", "").strip() for l in lines if "[QA FAIL]" in l]
    return {
        "ok": proc.returncode == 0 and len(failed) == 0,
        "exitCode": proc.returncode,
        "gameId": pack_dir.name,
        "passed": passed,
        "failed": failed,
    }


def capture_screenshots(game_id: str, out_dir: Path) -> dict:
    pack_dir = _resolve_pack_dir(game_id)
    if not ENGINE_BIN.is_file():
        return {"ok": False, "error": "Binary ./velvet_cove not built. Run: make -f Makefile.mac all"}
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(ENGINE_BIN), "--game", str(pack_dir), "--capture", str(out_dir)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return {"ok": False, "error": proc.stderr.strip() or f"Capture exited with {proc.returncode}"}

    pngs: List[str] = []
    for bmp in sorted(out_dir.glob("*.bmp")):
        png_path = bmp.with_suffix(".png")
        with Image.open(bmp) as im:
            im.save(png_path)
        bmp.unlink()
        pngs.append(str(png_path))

    return {"ok": True, "gameId": pack_dir.name, "screenshots": pngs}


# =============================================================================
# CLI ENTRYPOINT (STRICT JSON STDOUT)
# =============================================================================

def _read_json_input(file_arg: Optional[str], use_stdin: bool) -> dict:
    if use_stdin:
        return json.loads(sys.stdin.read())
    if file_arg:
        return json.loads(Path(file_arg).read_text(encoding="utf-8"))
    raise ValueError("Provide either --file <path.json> or --stdin")


def main() -> int:
    parser = argparse.ArgumentParser(description="Agent-First Game Pack SDK & JSON CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("describe", help="Emit complete JSON capability manifest (themes, ASCII legend, verbs, assets, schemas)")

    p_bp = sub.add_parser("build-blueprint", help="Compile a single JSON blueprint into a complete validated game pack")
    p_bp.add_argument("--file", help="Path to blueprint JSON file")
    p_bp.add_argument("--stdin", action="store_true", help="Read blueprint JSON from stdin")
    p_bp.add_argument("--no-overwrite", action="store_true")

    p_val = sub.add_parser("validate", help="Deep-validate a game pack (refs, assets, walkability + fix hints)")
    p_val.add_argument("game_id")

    p_qa = sub.add_parser("qa", help="Run C++ engine headless --qa-test on a game pack")
    p_qa.add_argument("game_id")

    p_cap = sub.add_parser("capture", help="Capture PNG screenshots of every scene in a game pack")
    p_cap.add_argument("game_id")
    p_cap.add_argument("--out", required=True, help="Output directory for PNG captures")

    p_sync = sub.add_parser("sync", help="Validate & sync a game pack into romfs/")
    p_sync.add_argument("game_id")

    p_sc = sub.add_parser("upsert-scene", help="Create or update a scene (supports asciiLayers) from JSON")
    p_sc.add_argument("game_id")
    p_sc.add_argument("--file")
    p_sc.add_argument("--stdin", action="store_true")

    p_hs = sub.add_parser("upsert-hotspot", help="Create or update a hotspot inside a scene from JSON")
    p_hs.add_argument("game_id")
    p_hs.add_argument("scene_id")
    p_hs.add_argument("--file")
    p_hs.add_argument("--stdin", action="store_true")

    p_dlg = sub.add_parser("upsert-dialogue", help="Create or update a dialogue tree from JSON")
    p_dlg.add_argument("game_id")
    p_dlg.add_argument("--file")
    p_dlg.add_argument("--stdin", action="store_true")

    p_it = sub.add_parser("upsert-item", help="Create or update an inventory item from JSON")
    p_it.add_argument("game_id")
    p_it.add_argument("--file")
    p_it.add_argument("--stdin", action="store_true")

    p_bake = sub.add_parser("bake-asset", help="Convert a PNG/JPG into a pack .vimg asset")
    p_bake.add_argument("game_id")
    p_bake.add_argument("--input", required=True, help="Source PNG/JPG path")
    p_bake.add_argument("--name", required=True, help="Output asset stem (e.g. bg_cave)")
    p_bake.add_argument("--kind", default="tileset", choices=["tileset", "background", "title", "sprite", "portrait", "icon"])

    args = parser.parse_args()

    try:
        if args.cmd == "describe":
            res = describe_capabilities()
        elif args.cmd == "build-blueprint":
            bp = _read_json_input(args.file, args.stdin)
            res = build_from_blueprint(bp, overwrite=not args.no_overwrite)
        elif args.cmd == "validate":
            res = deep_validate(args.game_id)
        elif args.cmd == "qa":
            res = run_qa(args.game_id)
        elif args.cmd == "capture":
            res = capture_screenshots(args.game_id, Path(args.out))
        elif args.cmd == "sync":
            pack_dir = _resolve_pack_dir(args.game_id)
            sync_pack_to_romfs(pack_dir)
            res = {"ok": True, "gameId": pack_dir.name, "romfs": str(ROMFS_DIR)}
        elif args.cmd == "upsert-scene":
            res = upsert_scene(args.game_id, _read_json_input(args.file, args.stdin))
        elif args.cmd == "upsert-hotspot":
            res = upsert_hotspot(args.game_id, args.scene_id, _read_json_input(args.file, args.stdin))
        elif args.cmd == "upsert-dialogue":
            res = upsert_dialogue(args.game_id, _read_json_input(args.file, args.stdin))
        elif args.cmd == "upsert-item":
            res = upsert_item(args.game_id, _read_json_input(args.file, args.stdin))
        elif args.cmd == "bake-asset":
            pack_dir = _resolve_pack_dir(args.game_id)
            out_name = f"{sanitize_id(args.name)}.vimg"
            raw = Path(args.input).read_bytes()
            w, h, sz = bake_uploaded_image_to_vimg(raw, args.kind, pack_dir / "assets" / out_name)
            res = {"ok": True, "filename": out_name, "width": w, "height": h, "bytes": sz}
        else:
            res = {"ok": False, "error": f"Unknown command: {args.cmd}"}
    except Exception as exc:
        res = {"ok": False, "error": str(exc)}

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
