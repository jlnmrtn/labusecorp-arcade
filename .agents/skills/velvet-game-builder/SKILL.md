---
name: velvet-game-builder
description: Build, customize, validate, and visually verify modular 2D point-and-click adventure game packs (scenes, ASCII tilemaps, objects/items, branching dialogues, custom .vimg assets) using tools/game_agent.py without touching C++.
---

# Velvet Game Builder Skill

Use this skill whenever asked to create a new game, add scenes/tilemaps, customize dialogues, add puzzles/items, or verify a game pack in this repository.

## Step-by-Step Procedure

1. **Discover engine capabilities first:**
   Run `python3 tools/game_agent.py describe` to see exact themes (`island_harbor`, `haunted_manor`, `neon_alley`, `forest_ruins`), verbs, music tracks, SFX, shared `.vimg` sprites/icons/portraits, and the default ASCII tile legend.

2. **Author a single-file Blueprint JSON** (matching `schemas/blueprint.schema.json`, see `examples/mystery_blueprint.json` for a working reference):
   - Use `asciiLayers` (`27` chars wide × `11` rows tall) for tile-based scenes:
     - Put walls/floors/water on a `ground` layer (`foreground: false`).
     - Put transparent props (`B` crate, `L` lantern, `C` console, `f` foliage) on a `decor` layer (`foreground: false`).
     - Put overhead beams/canopies (`T`) on a `foreground: true` layer.
   - Ensure every hotspot `walkTo`, `startSpawn`, and exit `spawn` sits on a walkable floor tile (`_`, `,`, `g`, or `R`) within `walkBounds` (e.g. `y = 124..160`).
   - Connect scenes bidirectionally with `exit` hotspots.
   - Include a clear puzzle loop (collect/combine items or talk to NPCs -> trigger `triggerEnding: true`).

3. **Compile & Deep-Validate:**
   ```bash
   python3 tools/game_agent.py build-blueprint --file <blueprint.json>
   ```
   - Inspect the returned JSON. If `"ok": false`, fix every entry in `"errors"` using its `"hint"` (e.g. `suggestedWalkTo` or valid enum values) and re-run.

4. **Verify in the Real C++ Engine:**
   ```bash
   # Ensure binary exists (build once if missing)
   [ -f ./velvet_cove ] || make -f Makefile.mac all

   # Run C++ engine walkbox & exit QA tests
   python3 tools/game_agent.py qa <game_id>

   # Capture PNG screenshots of title, every scene, and ending
   python3 tools/game_agent.py capture <game_id> --out /tmp/cap_<game_id>
   ```
   Read the returned PNG screenshots to visually confirm tile alignment, actor placement, and readability.

5. **Iterative Edits:**
   For small tweaks to an existing pack, prefer granular idempotent commands instead of rewriting everything:
   - `python3 tools/game_agent.py upsert-scene <game_id> --stdin`
   - `python3 tools/game_agent.py upsert-hotspot <game_id> <scene_id> --stdin`
   - `python3 tools/game_agent.py upsert-dialogue <game_id> --stdin`
   - `python3 tools/game_agent.py upsert-item <game_id> --stdin`
   - `python3 tools/game_agent.py bake-asset <game_id> --input img.png --name my_asset --kind background|tileset|sprite|portrait|icon`
