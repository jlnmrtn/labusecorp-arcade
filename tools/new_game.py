#!/usr/bin/env python3
"""
CLI Game Pack Generator & Scaffolder for the Modular Adventure Engine.

Examples:
  python3 tools/new_game.py create neon_heist --title "Neon Heist" --theme neon_alley --lang en
  python3 tools/new_game.py create manoir_ombre --title "Manoir de l'Ombre" --theme haunted_manor --lang fr
  python3 tools/new_game.py add-scene neon_heist roof_deck --title "Skyline Roof" --style exterior
  python3 tools/new_game.py add-item neon_heist data_chip --name "Encrypted Chip" --desc "Glows faintly."
  python3 tools/new_game.py add-dialogue neon_heist hacker --speaker guide
  python3 tools/new_game.py list-themes
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAMES_DIR = ROOT / "games"

# Ensure sibling imports work regardless of cwd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_game_pack import validate_pack  # noqa: E402
from vimg_utils import THEMES, generate_themed_tileset  # noqa: E402


UI_PRESETS = {
    "en": {
        "verbs": {
            "walk_to": "Walk to",
            "give": "Give",
            "open": "Open",
            "close": "Close",
            "pick_up": "Pick up",
            "look_at": "Look at",
            "talk_to": "Talk to",
            "use": "Use",
            "push": "Push",
            "pull": "Pull",
        },
        "prepGive": " to ",
        "prepUse": " with ",
        "progressLabel": "GOALS",
        "hintButtonLabel": "HINT",
        "hintHoverText": "Ask for a hint",
        "dialoguePrompt": "Choose a reply (D-Pad / Click / 1-4)",
        "duelPromptChoose": "INSULT DUEL! Pick your sharpest comeback!",
        "duelPromptWait": "En garde! Steel and wit collide!",
        "duelContinuePrompt": "Click / Press [A] or Space to continue...",
        "duelHeader": "INSULT SWORD DUEL",
        "pauseResume": "RESUME",
        "pauseQuit": "QUIT",
        "prompt": "PRESS [A] OR CLICK TO PLAY",
        "endPrompt": "PRESS [A] OR CLICK FOR TITLE",
    },
    "fr": {
        "verbs": {
            "walk_to": "Aller à",
            "give": "Donner",
            "open": "Ouvrir",
            "close": "Fermer",
            "pick_up": "Prendre",
            "look_at": "Regarder",
            "talk_to": "Parler à",
            "use": "Utiliser",
            "push": "Pousser",
            "pull": "Tirer",
        },
        "prepGive": " à ",
        "prepUse": " avec ",
        "progressLabel": "DÉFIS",
        "hintButtonLabel": "AIDE",
        "hintHoverText": "Demander un indice",
        "dialoguePrompt": "Choisissez votre réplique (Croix / Clic / 1-4)",
        "duelPromptChoose": "DUEL D'INSULTES ! Choisissez votre meilleure répartie !",
        "duelPromptWait": "En garde ! L'acier et l'esprit s'entrechoquent !",
        "duelContinuePrompt": "Cliquez / Appuyez sur [A] ou Espace pour continuer...",
        "duelHeader": "DUEL D'INSULTES",
        "pauseResume": "REPRENDRE",
        "pauseQuit": "QUITTER",
        "prompt": "APPUYEZ SUR [A] OU CLIQUEZ POUR JOUER",
        "endPrompt": "APPUYEZ SUR [A] OU CLIQUEZ POUR LE TITRE",
    },
}


def sanitize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]+", "_", raw.strip().lower()).strip("_")
    if not cleaned:
        raise ValueError("Identifier must contain letters or digits.")
    return cleaned


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_exterior_tile_rows() -> tuple[list[list[int]], list[list[int]]]:
    base = [
        [1]*21 + [4]*6,
        [1]*21 + [4]*6,
        [1]*21 + [4, 4, 15, 4, 15, 4],
        [2, 3]*10 + [2] + [4]*6,
        [3, 2]*10 + [3] + [4]*6,
        [2, 3]*10 + [2] + [4, 4, 7, 4, 4, 4],
        [12]*21 + [4, 4, 7, 4, 4, 4],
        [5]*27,
        [5]*27,
        [5]*27,
        [5]*27,
    ]
    decor = [[0]*27 for _ in range(11)]
    decor[6][5] = 9
    decor[6][18] = 9
    decor[7][2] = 8
    decor[7][12] = 14
    return base, decor


def build_interior_tile_rows() -> tuple[list[list[int]], list[list[int]], list[list[int]]]:
    base = [
        [4]*27,
        [4]*27,
        [4]*8 + [15] + [4]*9 + [15] + [4]*8,
        [4]*27,
        [4]*27,
        [4, 4, 4, 7] + [4]*23,
        [4, 4, 4, 7] + [4]*23,
        [4, 4] + [6]*23 + [4, 4],
        [4, 4] + [6]*9 + [16]*5 + [6]*9 + [4, 4],
        [4, 4] + [6]*9 + [16]*5 + [6]*9 + [4, 4],
        [4, 4] + [6]*23 + [4, 4],
    ]
    decor = [[0]*27 for _ in range(11)]
    decor[5][9] = 9
    decor[6][17] = 10
    decor[7][22] = 14
    fg = [[11]*27]
    return base, decor, fg


def create_game_pack(
    game_id: str,
    title: str | None = None,
    theme: str = "island_harbor",
    lang: str = "en",
    overwrite: bool = False,
) -> Path:
    gid = sanitize_id(game_id)
    if theme not in THEMES:
        raise ValueError(f"Unknown theme '{theme}'. Choose from: {', '.join(THEMES.keys())}")
    if lang not in UI_PRESETS:
        lang = "en"

    pack_dir = GAMES_DIR / gid
    if pack_dir.exists() and not overwrite:
        raise FileExistsError(f"Game pack already exists: {pack_dir} (use --overwrite to replace)")

    pack_dir.mkdir(parents=True, exist_ok=True)
    tcfg = THEMES[theme]
    ui_pre = UI_PRESETS[lang]
    display_title = title or gid.replace("_", " ").title()

    # 1. Bake themed 16x16 tileset into assets/
    tileset_path, tileset_meta = generate_themed_tileset(
        theme, pack_dir / "assets" / f"tiles_{theme}.vimg"
    )
    write_json(pack_dir / "tilesets.json", {"tilesets": [tileset_meta]})

    # 2. Actors
    write_json(
        pack_dir / "actors.json",
        {
            "actors": [
                {
                    "id": "hero",
                    "name": "HERO",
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
                    "sprite": "spr_scarlett.vimg",
                    "frameW": 28,
                    "frameH": 48,
                    "portrait": "port_scarlett.vimg",
                    "speechColor": [102, 240, 222],
                    "borderColor": [238, 96, 136],
                    "portraitRight": True,
                    "idleFrame": 0,
                    "idleAltFrame": 1,
                    "idleCyclePeriod": 5.2,
                    "idleAltThreshold": 4.2,
                    "talkFrame": 2,
                    "speechPos": [236, 62],
                },
            ]
        },
    )

    # 3. Items
    write_json(
        pack_dir / "items.json",
        {
            "items": [
                {
                    "id": "access_key",
                    "name": "Clé secrète" if lang == "fr" else "Secret Key",
                    "icon": "icon_oiled_key.vimg",
                    "lookDesc": (
                        "Une clé gravée pour activer la console intérieure."
                        if lang == "fr"
                        else "An engraved key that unlocks the interior console."
                    ),
                },
                {
                    "id": "lucky_token",
                    "name": "Médaillon porte-bonheur" if lang == "fr" else "Lucky Token",
                    "icon": "icon_ring.vimg",
                    "lookDesc": (
                        "Un petit talisman offert par votre guide."
                        if lang == "fr"
                        else "A shiny keepsake gifted by your guide."
                    ),
                },
            ],
            "combinations": [
                {
                    "items": ["access_key", "lucky_token"],
                    "actions": [
                        {
                            "say": {
                                "speaker": "hero",
                                "text": (
                                    "Beau duo, mais la clé suffit déjà !"
                                    if lang == "fr"
                                    else "Stylish combo, though the key works on its own!"
                                ),
                            }
                        }
                    ],
                }
            ],
        },
    )

    # 4. Scenes (Exterior + Interior tilemaps)
    ext_base, ext_decor = build_exterior_tile_rows()
    write_json(
        pack_dir / "scenes" / "exterior.json",
        {
            "id": "exterior",
            "title": f"{display_title} - Extérieur" if lang == "fr" else f"{display_title} - Courtyard",
            "music": tcfg["music_ext"],
            "backgroundColor": tcfg["bg_color"],
            "walkBounds": {"minX": 24, "maxX": 402, "minY": 116, "maxY": 166},
            "scaleTop": 0.92,
            "scaleBottom": 1.04,
            "navWaypoints": [[120, 144], [250, 144], [344, 144]],
            "lights": [
                {"x": 88, "y": 100, "radius": 44, "color": [255, 210, 110], "flickerAmp": 0.14, "phase": 0.3},
                {"x": 296, "y": 100, "radius": 44, "color": [120, 230, 255], "flickerAmp": 0.14, "phase": 2.0},
            ],
            "particles": {"count": 14, "rise": False, "colors": [[255, 232, 150], [120, 220, 255]]},
            "tileLayers": [
                {
                    "name": "ground",
                    "tileset": "main_tiles",
                    "offsetX": 0,
                    "offsetY": 0,
                    "foreground": False,
                    "collision": False,
                    "rows": ext_base,
                },
                {
                    "name": "decor",
                    "tileset": "main_tiles",
                    "offsetX": 0,
                    "offsetY": 0,
                    "foreground": False,
                    "collision": False,
                    "rows": ext_decor,
                },
            ],
            "actors": [{"actor": "guide", "x": 244, "y": 136, "flipH": True, "shadow": True}],
            "props": [
                {
                    "type": "sparkle_ring",
                    "center": [40, 118],
                    "radiusX": 10,
                    "radiusY": 6,
                    "count": 4,
                    "speed": 3.0,
                    "color": [255, 224, 118, 190],
                    "when": [{"notFlag": "found_key"}],
                }
            ],
            "hotspots": [
                {
                    "id": "supply_crate",
                    "name": "Caisse en bois" if lang == "fr" else "Wooden Crate",
                    "box": [30, 110, 22, 22],
                    "walkTo": [64, 136],
                    "defaultVerb": "pick_up",
                    "faceDir": -1,
                    "interactions": [
                        {
                            "verbs": ["pick_up", "open", "use"],
                            "when": [{"notFlag": "found_key"}],
                            "actions": [
                                {"setFlag": "found_key"},
                                {"addItem": "access_key"},
                                {
                                    "say": {
                                        "speaker": "hero",
                                        "text": (
                                            "J'ai trouvé la clé secrète dans la caisse !"
                                            if lang == "fr"
                                            else "Found the Secret Key hidden inside the crate!"
                                        ),
                                    }
                                },
                            ],
                        },
                        {
                            "actions": [
                                {
                                    "say": {
                                        "speaker": "hero",
                                        "text": (
                                            "Une caisse maintenant vide."
                                            if lang == "fr"
                                            else "Just an empty wooden crate now."
                                        ),
                                    }
                                }
                            ]
                        },
                    ],
                },
                {
                    "id": "guide_npc",
                    "name": "Guide mystérieux" if lang == "fr" else "Mysterious Guide",
                    "box": [228, 88, 32, 52],
                    "walkTo": [204, 140],
                    "defaultVerb": "talk_to",
                    "isNpc": True,
                    "faceDir": 1,
                    "interactions": [
                        {
                            "verbs": ["look_at"],
                            "items": ["none"],
                            "actions": [
                                {
                                    "say": {
                                        "speaker": "hero",
                                        "text": (
                                            "Quelqu'un qui connaît les secrets de cet endroit."
                                            if lang == "fr"
                                            else "Someone who clearly knows the secrets of this place."
                                        ),
                                    }
                                }
                            ],
                        },
                        {"actions": [{"startDialogue": "guide"}]},
                    ],
                },
                {
                    "id": "to_interior",
                    "name": "Porte d'entrée" if lang == "fr" else "Main Door",
                    "box": [364, 78, 24, 38],
                    "walkTo": [376, 132],
                    "defaultVerb": "walk_to",
                    "isExit": True,
                    "faceDir": 1,
                    "exit": {
                        "targetScene": "interior",
                        "spawn": [88, 144],
                        "facingLeft": False,
                        "lookText": (
                            "Une porte menant à la salle intérieure."
                            if lang == "fr"
                            else "A sturdy doorway leading inside."
                        ),
                    },
                },
            ],
        },
    )

    int_base, int_decor, int_fg = build_interior_tile_rows()
    write_json(
        pack_dir / "scenes" / "interior.json",
        {
            "id": "interior",
            "title": f"{display_title} - Intérieur" if lang == "fr" else f"{display_title} - Sanctum",
            "music": tcfg["music_int"],
            "backgroundColor": tcfg["bg_color"],
            "walkBounds": {"minX": 48, "maxX": 376, "minY": 116, "maxY": 160},
            "scaleTop": 0.94,
            "scaleBottom": 1.05,
            "navWaypoints": [[120, 144], [250, 144]],
            "lights": [
                {"x": 280, "y": 116, "radius": 52, "color": [102, 240, 222], "flickerAmp": 0.16, "phase": 0.0},
                {"x": 152, "y": 82, "radius": 44, "color": [255, 198, 108], "flickerAmp": 0.12, "phase": 1.5},
            ],
            "particles": {"count": 16, "rise": True, "colors": [[255, 224, 132], [112, 240, 220]]},
            "tileLayers": [
                {
                    "name": "ground",
                    "tileset": "main_tiles",
                    "offsetX": 0,
                    "offsetY": 0,
                    "foreground": False,
                    "collision": False,
                    "rows": int_base,
                },
                {
                    "name": "decor",
                    "tileset": "main_tiles",
                    "offsetX": 0,
                    "offsetY": 0,
                    "foreground": False,
                    "collision": False,
                    "rows": int_decor,
                },
                {
                    "name": "overhead",
                    "tileset": "main_tiles",
                    "offsetX": 0,
                    "offsetY": 0,
                    "foreground": True,
                    "collision": False,
                    "rows": int_fg,
                },
            ],
            "hotspots": [
                {
                    "id": "to_exterior",
                    "name": "Sortie" if lang == "fr" else "Exit Outside",
                    "box": [44, 78, 24, 38],
                    "walkTo": [64, 134],
                    "defaultVerb": "walk_to",
                    "isExit": True,
                    "faceDir": -1,
                    "exit": {
                        "targetScene": "exterior",
                        "spawn": [364, 140],
                        "facingLeft": True,
                        "lookText": (
                            "La porte donnant sur l'extérieur."
                            if lang == "fr"
                            else "The door leading back outside."
                        ),
                    },
                },
                {
                    "id": "main_console",
                    "name": "Console centrale" if lang == "fr" else "Central Console",
                    "box": [268, 92, 24, 24],
                    "walkTo": [278, 132],
                    "defaultVerb": "use",
                    "faceDir": 1,
                    "interactions": [
                        {
                            "verbs": ["use", "open"],
                            "items": ["access_key"],
                            "actions": [
                                {"removeItem": "access_key"},
                                {"setFlag": "quest_complete"},
                                {"playSfx": "fanfare"},
                                {
                                    "say": {
                                        "speaker": "hero",
                                        "text": (
                                            "Clic ! La console s'illumine et l'aventure est remportée !"
                                            if lang == "fr"
                                            else "Click! The console springs to life — mission accomplished!"
                                        ),
                                    }
                                },
                                {"triggerEnding": True},
                            ],
                        },
                        {
                            "verbs": ["use", "open"],
                            "when": [{"hasItem": "access_key"}],
                            "actions": [
                                {"triggerHotspot": {"hotspot": "main_console", "verb": "use", "item": "access_key"}}
                            ],
                        },
                        {
                            "actions": [
                                {
                                    "say": {
                                        "speaker": "hero",
                                        "text": (
                                            "Une console verrouillée. Il me faut une clé !"
                                            if lang == "fr"
                                            else "A locked console. Looks like it needs a key!"
                                        ),
                                    }
                                }
                            ]
                        },
                    ],
                },
            ],
        },
    )

    # 5. Dialogue
    write_json(
        pack_dir / "dialogues" / "guide.json",
        {
            "id": "guide",
            "speaker": "guide",
            "rootNode": "root",
            "onStart": [
                {
                    "when": [{"notFlag": "met_guide"}],
                    "actions": [
                        {"setFlag": "met_guide"},
                        {
                            "say": {
                                "speaker": "guide",
                                "text": (
                                    f"Bienvenue dans {display_title} ! Prêt à explorer ce monde modulaire ?"
                                    if lang == "fr"
                                    else f"Welcome to {display_title}! Ready to explore this custom adventure?"
                                ),
                            }
                        },
                    ],
                    "openNode": "root",
                }
            ],
            "nodes": {
                "root": {
                    "choices": [
                        {
                            "label": (
                                "Où puis-je trouver la clé secrète ?"
                                if lang == "fr"
                                else "Where can I find the Secret Key?"
                            ),
                            "nextNode": "root",
                            "actions": [
                                {
                                    "say": {
                                        "speaker": "guide",
                                        "text": (
                                            "Regarde dans la caisse en bois sur la gauche !"
                                            if lang == "fr"
                                            else "Check the wooden crate on the far left!"
                                        ),
                                    }
                                }
                            ],
                        },
                        {
                            "label": (
                                "As-tu un porte-bonheur pour moi ?"
                                if lang == "fr"
                                else "Got a lucky token for the road?"
                            ),
                            "when": [{"notFlag": "got_token"}],
                            "nextNode": "root",
                            "actions": [
                                {"setFlag": "got_token"},
                                {"addItem": "lucky_token"},
                                {
                                    "say": {
                                        "speaker": "guide",
                                        "text": (
                                            "Tiens, garde ce médaillon avec toi !"
                                            if lang == "fr"
                                            else "Here you go — keep this token safe!"
                                        ),
                                    }
                                },
                            ],
                        },
                        {
                            "label": "À plus tard !" if lang == "fr" else "See you around!",
                            "actions": [
                                {
                                    "say": {
                                        "speaker": "guide",
                                        "text": "Bonne chance !" if lang == "fr" else "Good luck out there!",
                                    }
                                }
                            ],
                        },
                    ]
                }
            },
        },
    )

    # 6. Manifest game.json
    write_json(
        pack_dir / "game.json",
        {
            "id": gid,
            "windowTitle": f"{display_title}  -  Custom Adventure",
            "playerActor": "hero",
            "startScene": "exterior",
            "startSpawn": [120, 144],
            "startFacingLeft": False,
            "titleMusic": "title",
            "victoryMusic": "victory",
            "actorsFile": "actors.json",
            "itemsFile": "items.json",
            "tilesetsFile": "tilesets.json",
            "scenes": ["scenes/exterior.json", "scenes/interior.json"],
            "dialogues": ["dialogues/guide.json"],
            "titleScreen": {
                "background": "",
                "eyebrow": tcfg["label"].upper(),
                "title": display_title.upper(),
                "subtitle": "CUSTOM MODULAR ADVENTURE",
                "tagline": "EDIT IN GAME PACK STUDIO OR JSON",
                "prompt": ui_pre["prompt"],
                "controlsHint": "SWITCH: L-STICK + A/B/X/Y + TOUCH  |  MAC: MOUSE + F2 CRT + M MUTE",
                "onStartActions": [
                    {
                        "say": {
                            "speaker": "hero",
                            "text": (
                                f"Me voici dans {display_title}. Trouvons la clé et activons la console !"
                                if lang == "fr"
                                else f"Arrived in {display_title}. Let's find the key and activate the console!"
                            ),
                        }
                    }
                ],
            },
            "endingScreen": {
                "background": "",
                "leftPortrait": "hero",
                "rightPortrait": "guide",
                "centerSymbol": "*",
                "title": "VICTOIRE !" if lang == "fr" else "ADVENTURE COMPLETE!",
                "body": (
                    f"Vous avez terminé {display_title} ! Personnalisez les tuiles, dialogues et scènes dans games/{gid}/."
                    if lang == "fr"
                    else f"You completed {display_title}! Customize tiles, dialogues, objects, and scenes inside games/{gid}/."
                ),
                "prompt": ui_pre["endPrompt"],
            },
            "ui": {
                "verbs": ui_pre["verbs"],
                "prepGive": ui_pre["prepGive"],
                "prepUse": ui_pre["prepUse"],
                "progressLabel": ui_pre["progressLabel"],
                "progressTotal": 2,
                "progressFlags": ["found_key", "quest_complete"],
                "hintButtonLabel": ui_pre["hintButtonLabel"],
                "hintHoverText": ui_pre["hintHoverText"],
                "dialoguePrompt": ui_pre["dialoguePrompt"],
                "duelPromptChoose": ui_pre["duelPromptChoose"],
                "duelPromptWait": ui_pre["duelPromptWait"],
                "duelContinuePrompt": ui_pre["duelContinuePrompt"],
                "duelHeader": ui_pre["duelHeader"],
                "pauseTitle": f"PAUSE - {display_title.upper()}",
                "pauseResume": ui_pre["pauseResume"],
                "pauseQuit": ui_pre["pauseQuit"],
            },
            "defaults": {
                "defaultAction": "Rien ne se passe." if lang == "fr" else "Nothing happens.",
                "defaultCombine": "Ces objets ne vont pas ensemble." if lang == "fr" else "Those items don't combine.",
                "defaultExitItem": "Mieux vaut simplement passer la porte." if lang == "fr" else "I can just walk through there.",
                "defaultExitClose": "Laissons-la ouverte." if lang == "fr" else "Better leave it open.",
                "defaultExitPickup": "Un peu trop lourd." if lang == "fr" else "Too heavy to carry.",
                "defaultExitTalk": "Pas de réponse." if lang == "fr" else "It doesn't talk back.",
                "defaultHint": "Cherche la clé dans la caisse et utilise-la à l'intérieur." if lang == "fr" else "Check the crate for the key, then use it inside.",
            },
            "hints": [
                {
                    "when": [{"notHasItem": "access_key"}],
                    "speaker": "hero",
                    "text": (
                        "Indice : Fouille la caisse en bois sur la gauche !"
                        if lang == "fr"
                        else "Hint: Search the wooden crate on the left!"
                    ),
                },
                {
                    "when": [{"notFlag": "quest_complete"}],
                    "speaker": "hero",
                    "text": (
                        "Indice : Entre par la porte et utilise la clé sur la console !"
                        if lang == "fr"
                        else "Hint: Head through the door and use the key on the console!"
                    ),
                },
            ],
        },
    )

    validate_pack(pack_dir)
    print(f"[new_game] Created playable game pack at {pack_dir} (tileset: {tileset_path.name})")
    return pack_dir


def add_scene(game_id: str, scene_id: str, title: str | None = None, style: str = "exterior") -> Path:
    pack_dir = GAMES_DIR / sanitize_id(game_id)
    sid = sanitize_id(scene_id)
    manifest_path = pack_dir / "game.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    ts_file = pack_dir / manifest.get("tilesetsFile", "tilesets.json")
    tileset_id = "main_tiles"
    if ts_file.exists():
        ts_list = json.loads(ts_file.read_text(encoding="utf-8")).get("tilesets", [])
        if ts_list:
            tileset_id = ts_list[0]["id"]

    if style == "interior":
        base, decor, fg = build_interior_tile_rows()
        layers = [
            {"name": "ground", "tileset": tileset_id, "offsetX": 0, "offsetY": 0, "foreground": False, "collision": False, "rows": base},
            {"name": "decor", "tileset": tileset_id, "offsetX": 0, "offsetY": 0, "foreground": False, "collision": False, "rows": decor},
            {"name": "overhead", "tileset": tileset_id, "offsetX": 0, "offsetY": 0, "foreground": True, "collision": False, "rows": fg},
        ]
    else:
        base, decor = build_exterior_tile_rows()
        layers = [
            {"name": "ground", "tileset": tileset_id, "offsetX": 0, "offsetY": 0, "foreground": False, "collision": False, "rows": base},
            {"name": "decor", "tileset": tileset_id, "offsetX": 0, "offsetY": 0, "foreground": False, "collision": False, "rows": decor},
        ]

    scene_rel = f"scenes/{sid}.json"
    scene_path = pack_dir / scene_rel
    write_json(
        scene_path,
        {
            "id": sid,
            "title": title or sid.replace("_", " ").title(),
            "music": "overlook",
            "backgroundColor": [16, 20, 46],
            "walkBounds": {"minX": 24, "maxX": 402, "minY": 116, "maxY": 166},
            "scaleTop": 0.92,
            "scaleBottom": 1.04,
            "navWaypoints": [[120, 144], [250, 144]],
            "lights": [],
            "particles": {"count": 12, "rise": False, "colors": [[255, 228, 136]]},
            "tileLayers": layers,
            "actors": [],
            "props": [],
            "hotspots": [],
        },
    )

    if scene_rel not in manifest.get("scenes", []):
        manifest.setdefault("scenes", []).append(scene_rel)
        write_json(manifest_path, manifest)

    validate_pack(pack_dir)
    print(f"[new_game] Added scene '{sid}' -> {scene_path}")
    return scene_path


def add_item(game_id: str, item_id: str, name: str, desc: str, icon: str = "icon_ring.vimg") -> None:
    pack_dir = GAMES_DIR / sanitize_id(game_id)
    iid = sanitize_id(item_id)
    items_path = pack_dir / "items.json"
    data = json.loads(items_path.read_text(encoding="utf-8")) if items_path.exists() else {"items": [], "combinations": []}
    data["items"] = [it for it in data.get("items", []) if it.get("id") != iid]
    data["items"].append({"id": iid, "name": name, "icon": icon, "lookDesc": desc})
    write_json(items_path, data)
    validate_pack(pack_dir)
    print(f"[new_game] Added item '{iid}' to {items_path}")


def add_dialogue(game_id: str, dialogue_id: str, speaker: str = "guide") -> Path:
    pack_dir = GAMES_DIR / sanitize_id(game_id)
    did = sanitize_id(dialogue_id)
    manifest_path = pack_dir / "game.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    dlg_rel = f"dialogues/{did}.json"
    dlg_path = pack_dir / dlg_rel
    write_json(
        dlg_path,
        {
            "id": did,
            "speaker": speaker,
            "rootNode": "root",
            "onStart": [],
            "nodes": {
                "root": {
                    "choices": [
                        {
                            "label": "Hello there!",
                            "nextNode": "root",
                            "actions": [{"say": {"speaker": speaker, "text": "Greetings, adventurer!"}}],
                        },
                        {
                            "label": "Goodbye.",
                            "actions": [{"say": {"speaker": speaker, "text": "Farewell!"}}],
                        },
                    ]
                }
            },
        },
    )
    if dlg_rel not in manifest.get("dialogues", []):
        manifest.setdefault("dialogues", []).append(dlg_rel)
        write_json(manifest_path, manifest)

    validate_pack(pack_dir)
    print(f"[new_game] Added dialogue '{did}' -> {dlg_path}")
    return dlg_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Modular Game Pack Generator & Scaffolder")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_create = sub.add_parser("create", help="Create a complete playable themed game pack")
    p_create.add_argument("game_id", help="Folder / game identifier (e.g. neon_heist)")
    p_create.add_argument("--title", help="Display title")
    p_create.add_argument("--theme", default="island_harbor", choices=sorted(THEMES.keys()))
    p_create.add_argument("--lang", default="en", choices=["en", "fr"])
    p_create.add_argument("--overwrite", action="store_true")

    p_scene = sub.add_parser("add-scene", help="Add a new tilemap scene to a game pack")
    p_scene.add_argument("game_id")
    p_scene.add_argument("scene_id")
    p_scene.add_argument("--title")
    p_scene.add_argument("--style", default="exterior", choices=["exterior", "interior"])

    p_item = sub.add_parser("add-item", help="Add a new inventory item to a game pack")
    p_item.add_argument("game_id")
    p_item.add_argument("item_id")
    p_item.add_argument("--name", required=True)
    p_item.add_argument("--desc", default="An intriguing object.")
    p_item.add_argument("--icon", default="icon_ring.vimg")

    p_dlg = sub.add_parser("add-dialogue", help="Add a new branching dialogue file to a game pack")
    p_dlg.add_argument("game_id")
    p_dlg.add_argument("dialogue_id")
    p_dlg.add_argument("--speaker", default="guide")

    sub.add_parser("list-themes", help="List available pixel-art tileset themes")

    args = parser.parse_args()
    try:
        if args.cmd == "list-themes":
            for k, v in THEMES.items():
                print(f"  {k:16s} - {v['label']}")
        elif args.cmd == "create":
            create_game_pack(args.game_id, args.title, args.theme, args.lang, args.overwrite)
        elif args.cmd == "add-scene":
            add_scene(args.game_id, args.scene_id, args.title, args.style)
        elif args.cmd == "add-item":
            add_item(args.game_id, args.item_id, args.name, args.desc, args.icon)
        elif args.cmd == "add-dialogue":
            add_dialogue(args.game_id, args.dialogue_id, args.speaker)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
