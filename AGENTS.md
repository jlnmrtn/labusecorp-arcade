# Agent Guide — Modular 2D Adventure Engine

This repository is a data-driven SCUMM-style 2D point-and-click adventure engine (C++17 + SDL2 for macOS & Nintendo Switch). **Do not edit C++ to make new games** — use the Agent SDK (`tools/game_agent.py`) and JSON game packs under `games/<id>/`.

## 30-Second Agent Workflow

1. **Inspect capabilities & shared assets (strict JSON output):**
   ```bash
   python3 tools/game_agent.py describe
   ```
2. **Generate a complete playable game from a single blueprint JSON** (see `schemas/blueprint.schema.json` and `examples/mystery_blueprint.json`):
   ```bash
   python3 tools/game_agent.py build-blueprint --file examples/mystery_blueprint.json
   # or pipe JSON directly via stdin:
   cat my_blueprint.json | python3 tools/game_agent.py build-blueprint --stdin
   ```
3. **Deep-validate cross-references, assets & walkability** (returns structured `errors` + `hint.suggestedWalkTo` if any coordinate hits a solid tile):
   ```bash
   python3 tools/game_agent.py validate <game_id>
   ```
4. **Run headless C++ engine QA tests & capture PNG screenshots for visual verification:**
   ```bash
   python3 tools/game_agent.py qa <game_id>
   python3 tools/game_agent.py capture <game_id> --out captures/<game_id>
   ```
5. **Sync to `romfs/`** (for default desktop run or Switch `.nro` build):
   ```bash
   python3 tools/game_agent.py sync <game_id>
   ```

## Viewport & Tilemap Coordinates

- **Scene viewport**: `426 × 174` px (bottom `174..240` is the SCUMM verb/inventory bar).
- **Tile size**: `16 × 16` px → a full-screen tilemap is **27 columns × 11 rows**.
- **Walkable floor band**: typically rows `7..10` (`y = 116..166`). Make sure every hotspot `walkTo`, `startSpawn`, and exit `spawn` lands on a non-solid tile inside `walkBounds`.

## Default ASCII Tilemap Legend (`asciiLayers`)

When using `asciiLayers` in a blueprint or `upsert-scene`:

| Char | Tile | Solid | Notes |
|---|---|---|---|
| `.` or ` ` | Empty | No | Transparent (for decor/foreground layers) |
| `S` | Starry night sky | Yes | Upper backdrop |
| `~` / `=` | Ocean water A / B | Yes | Animated + shimmering water |
| `#` | Brick / stone wall | Yes | Structural wall |
| `_` | Exterior deck floor | No | Walkable exterior planks/pavement |
| `,` | Interior floor | No | Walkable cobblestone/stone floor |
| `g` | Grass / moss | No | Walkable natural ground |
| `R` | Accent rug / inlay | No | Walkable interior rug |
| `D` | Arched doorway | Yes | Place exit hotspot here (`walkTo` on floor below!) |
| `B` | Wooden crate / chest | Yes | Transparent edges — put on `decor` layer |
| `L` | Lantern post | No | Transparent edges — put on `decor` layer |
| `C` | Console / pedestal | Yes | Transparent edges — put on `decor` layer |
| `f` | Bush / foliage | Yes | Transparent edges — put on `decor` layer |
| `W` | Glowing window | Yes | Wall window |
| `-` | Parapet railing | Yes | Barrier between water & deck |
| `T` | Overhead beam | No | Put on a layer with `"foreground": true` |

## Granular Idempotent Mutations (All JSON-in / JSON-out)

- `python3 tools/game_agent.py upsert-scene <game_id> --file scene.json`
- `python3 tools/game_agent.py upsert-hotspot <game_id> <scene_id> --file hotspot.json`
- `python3 tools/game_agent.py upsert-dialogue <game_id> --file dialogue.json`
- `python3 tools/game_agent.py upsert-item <game_id> --file item.json`
- `python3 tools/game_agent.py bake-asset <game_id> --input art.png --name bg_room --kind background`

## Machine-Readable Schemas

- `schemas/blueprint.schema.json` — Single-file game blueprint (recommended for creating new games)
- `schemas/common.schema.json` — Conditions, actions, verbs, SFX, music enums
- `schemas/game.schema.json`, `schemas/scene.schema.json`, `schemas/dialogue.schema.json`, `schemas/items.schema.json`, `schemas/actors.schema.json`, `schemas/tilesets.schema.json`

## Python SDK

You can also import directly in Python scripts:
```python
from tools.game_agent import describe_capabilities, build_from_blueprint, deep_validate, run_qa, capture_screenshots
```
