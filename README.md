# The Secret of Velvet Cove

> *Act I: Three Trials of Charm & Plunder*

A classic 90s SCUMM-style point-and-click pirate adventure built natively in **C++17 + SDL2** for **Nintendo Switch 1 (`.nro` homebrew)** and **macOS**.

---

## About the Game

Under a crescent Caribbean moon, charming rogue **Julian** arrives at Velvet Cove with one goal: earn his spot aboard **Captain Scarlett Moreau's** ship, *The Crimson Kiss*. To prove he belongs on the crew, Julian must conquer the **Three Trials of Charm & Plunder**:

1. **Brew the Velvet Elixir** — gather exotic moonlit ingredients across the cove and enlist **Madame Isolde** in her voodoo boudoir.
2. **Win the Flirtatious Insult Sword Duel** — learn razor-sharp comebacks from the locals and out-wit rival **Captain Lorenzo Vega** on the moonlit pier.
3. **Claim the Crimson Charter** — unlock the smuggler's secrets and win Scarlett's trust.

### Highlights
- **4 Handcrafted Moonlit Scenes** — *Moonlight Overlook*, *The Siren's Sigh Tavern*, *Madame Isolde's Boudoir*, and *Velvet Cove Pier*.
- **Crisp 426×240 Widescreen VGA Pixel Art** — custom `VIMG` assets packed directly into the Switch `romfs`, with dynamic flickering lantern lighting, shimmering harbor water, and toggleable CRT scanlines.
- **Classic 9-Verb SCUMM Interface** — *Give, Open, Close, Pick up, Look at, Talk to, Use, Push, Pull*, plus smart one-button defaults and inventory combinations.
- **Procedural Caribbean FM Soundtrack & SFX** — real-time synthesized steeldrums, skank chords, basslines, and sword-clash sound effects with zero external audio dependencies.
- **Built for Switch 1 & Desktop** — full Joy-Con / Pro Controller support, handheld touchscreen tap-to-play, and native mouse & keyboard controls on macOS.

---

## Controls

### Nintendo Switch 1 (Joy-Con / Pro Controller / Handheld Touch)

| Input | Action |
|---|---|
| **Left Stick** | Move cursor |
| **Right Stick** | Fine-precision cursor movement |
| **A** | Primary action (walk, use active verb, advance/select dialogue) |
| **B** | Secondary action (smart default verb / cancel selected verb or item) |
| **X** | Quick verb: **Look at** |
| **Y** | Quick verb: **Talk to** |
| **D-Pad** | Cycle verbs |
| **L / R** | Cycle inventory items |
| **+** *(Plus)* | Pause menu |
| **−** *(Minus)* | Toggle CRT scanlines |
| **Touchscreen Tap** *(Handheld)* | Move cursor & perform primary action |
| **Touchscreen Drag** *(Handheld)* | Move cursor to inspect hotspots |

### macOS (Mouse & Keyboard)

| Input | Action |
|---|---|
| **Mouse Move** | Move cursor |
| **Left Click** | Primary action (walk, use active verb, select option) |
| **Right Click** | Secondary action (smart default verb / cancel) |
| **Space / Enter** | Start game / Select dialogue option / Skip speech line |
| **Up / Down** | Navigate dialogue & duel choices |
| **1 – 4** | Select dialogue or duel response directly |
| **L / T / P / U / O / G** | Quick verbs: **L**ook at, **T**alk to, **P**ick up, **U**se, **O**pen, **G**ive |
| **H** | Show a subtle hint |
| **M** | Mute / unmute audio |
| **Esc** | Pause menu |
| **F2** | Toggle CRT scanlines |
| **F12** | Save screenshot (`screenshot.bmp`) |

---

## Quick Start on macOS

### Prerequisites
- Xcode Command Line Tools (`clang++`, `make`)
- SDL2 via Homebrew:
  ```bash
  brew install sdl2
  ```
- Python 3 (only needed when rebaking `romfs/` pixel-art assets)

### Build & Play
```bash
# Bake romfs/ pixel art & Switch icon (if not already generated)
make -f Makefile.mac assets

# Compile and launch natively
make -f Makefile.mac run
```

Other handy targets:
- `make -f Makefile.mac all` — compile `./velvet_cove` without launching
- `make -f Makefile.mac clean` — remove `build_mac/` and `./velvet_cove`

---

## Building `.nro` for Nintendo Switch 1

The Switch build embeds the entire `romfs/` directory and `icon.jpg` directly inside a single standalone `velvet_cove.nro`.

### Option A: One-Command Docker Build (Recommended on macOS)
No local devkitPro toolchain required — Docker pulls `devkitpro/devkita64:latest`, installs `switch-sdl2` if needed, and outputs `velvet_cove.nro`:

```bash
./scripts/build_switch_docker.sh
```

### Option B: Native devkitPro Toolchain
With [devkitPro](https://devkitpro.org/wiki/Getting_Started) installed and `DEVKITPRO` exported:

```bash
# Install Switch toolchain and SDL2 portlib
dkp-pacman -S switch-dev switch-sdl2

# Bake assets if romfs/ is not present
python3 tools/bake_assets.py

# Build velvet_cove.nro (with embedded romfs & icon)
make
```

---

## Deploying & Running on Switch 1

### Real Nintendo Switch 1 (Atmosphère + hbmenu)
1. Mount your Switch SD card (directly, or via Hekate UMS / DBI / FTP).
2. Copy the built `.nro` to:
   ```text
   sdmc:/switch/velvet_cove/velvet_cove.nro
   ```
3. Boot into **Atmosphère**, open the **Homebrew Menu** (`hbmenu` — Album or title-override mode), and launch **The Secret of Velvet Cove**.
   - Supports **Docked** (1280×720 HDMI), **Tabletop**, and **Handheld** (Joy-Con + touchscreen) modes.

### Switch Emulators (Ryujinx / Eden)
1. Open **Ryujinx** or **Eden**.
2. Choose **File → Load Application from File…** and select `velvet_cove.nro` (or add its folder to your game directories).
3. Play with any mapped gamepad, keyboard, or mouse-emulated touch input.

---

## Modular Game Packs (Making Your Own Games)

The engine is **100% data-driven**. Dialogues, objects/items, scenes, actors, UI text/verbs, and tilemaps live in standalone JSON game packs under `games/<your_game>/` — no C++ edits required.

### Included Game Packs
- `games/velvet_cove/` — Full *The Secret of Velvet Cove* Act I adventure (painted backgrounds, walkboxes, puzzles, branching dialogues, sword duel).
- `games/starter_template/` — Minimal **Lantern Isle** starter game demonstrating custom **16×16 tilemaps** (animated water, solid tile collision, foreground overhead layers), custom objects, scenes, and branching dialogue.

### Game Pack Studio (Visual Tilemap Painter & Editor) & CLI Generator

Create new games visually in your browser or from the command line:

```bash
# 1. Launch the Visual Game Pack Studio (opens in your browser)
make -f Makefile.mac studio
# or: python3 tools/game_studio.py

# 2. Or scaffold a complete playable game pack from the CLI
python3 tools/new_game.py list-themes
python3 tools/new_game.py create neon_heist --title "Neon Heist" --theme neon_alley --lang en
python3 tools/new_game.py add-scene neon_heist rooftop --title "Neon Rooftop" --style exterior
python3 tools/new_game.py add-item neon_heist keycard --name "Holo Keycard" --desc "Opens the vault."
python3 tools/new_game.py add-dialogue neon_heist hacker --speaker guide

# Play your newly generated game right away!
./velvet_cove --game games/neon_heist
```

The **Game Pack Studio** includes:
- **Visual 16×16 Tilemap Painter** (Brush, Fill Bucket, Eraser, Eyedropper, Undo, multi-layer `ground` / `decor` / `foreground`, live `.vimg` tileset palette, per-tile `solid` / `water` / `animated` flags, and collision overlay).
- **Hotspot & Exit Editor** (draw hotspot boxes & click `WalkTo` points directly on the 426×174 scene canvas).
- **Dialogue, Item, Actor & UI Editors** plus a built-in **PNG/JPG → `.vimg` baker** and one-click **Validate / Sync romfs / Play**.

### AI Agent SDK, Blueprints & Schemas

This repository is designed to be directly consumable by AI agents (see [AGENTS.md](AGENTS.md) and `.agents/skills/velvet-game-builder/SKILL.md`):

- **Machine-readable schemas** in `schemas/` (`blueprint.schema.json`, `scene.schema.json`, `dialogue.schema.json`, `items.schema.json`, `actors.schema.json`, `tilesets.schema.json`, `common.schema.json`).
- **Strict JSON CLI & Python SDK** (`tools/game_agent.py`):
  ```bash
  # Discover viewport, themes, verbs, shared assets, and ASCII tile legend
  python3 tools/game_agent.py describe

  # Compile a single JSON blueprint (with ASCII tilemaps!) into a full validated game pack
  python3 tools/game_agent.py build-blueprint --file examples/mystery_blueprint.json

  # Deep-validate references, assets & walkability (returns fix hints on error)
  python3 tools/game_agent.py validate manor_mystery

  # Run headless C++ engine QA & capture PNG screenshots
  python3 tools/game_agent.py qa manor_mystery
  python3 tools/game_agent.py capture manor_mystery --out captures/manor_mystery
  ```

### Running or Packaging Any Game Pack
```bash
# Run a game pack directly on desktop (no recompile needed!)
./velvet_cove --game games/starter_template

# Validate and sync a pack into romfs/ and launch
make -f Makefile.mac run GAME=starter_template

# Run automated QA tests for both game packs
make -f Makefile.mac qa

# Build a Nintendo Switch .nro bundling a custom game pack
make GAME=starter_template
```

### Game Pack Folder Structure
```text
games/<your_game>/
├── game.json            # Title/ending screens, verbs/UI localization, start scene, hints
├── actors.json          # Playable hero & NPCs (sprites, portraits, speech colors, frames)
├── items.json           # Inventory items & item combination rules
├── tilesets.json        # Tileset sheets (.vimg), tile size, solid/water/animated tile flags
├── duel.json            # Optional insult-duel configuration
├── scenes/
│   └── <scene>.json     # Painted background and/or multi-layer tileLayers, walkPoly, lights, props, hotspots
├── dialogues/
│   └── <npc>.json       # Conditional onStart rules & multi-node branching choices
└── assets/              # Pack-specific .vimg sprites, icons, backgrounds, or tilesets
```

To build a brand-new game, copy `games/starter_template/` to `games/my_game/`, edit the JSON files, validate with `python3 tools/sync_game_pack.py --validate-only games/my_game`, and play immediately with `./velvet_cove --game games/my_game`.

---

## Project Structure

```text
.
├── Makefile                      # Nintendo Switch 1 (devkitA64 + libnx + switch-sdl2)
├── Makefile.mac                  # Native macOS (clang++ + SDL2)
├── games/
│   ├── velvet_cove/              # Velvet Cove JSON game pack
│   └── starter_template/         # Tilemap-based starter template game pack
├── scripts/
│   └── build_switch_docker.sh    # One-command Switch .nro Docker build
├── src/
│   ├── main.cpp                  # SDL2 entry point, --game loader, Switch/macOS loop
│   ├── json.hpp / json.cpp       # Zero-dependency JSON parser (-fno-rtti -fno-exceptions)
│   ├── game_data.hpp / game_loader.cpp # Modular schema & JSON game pack loader
│   ├── game.hpp / types.hpp      # Core runtime state, verbs, conditions & actions
│   ├── world.cpp                 # Generic walkbox/tile collision, scripting, dialogue & duel
│   ├── render.cpp                # VGA renderer, multi-layer tilemaps, lighting, UI & CRT
│   ├── audio.cpp / audio.hpp     # Procedural Caribbean FM music & SFX synthesizer
│   ├── font.cpp / font.hpp       # Crisp UTF-8 bitmap pixel font renderer
│   └── vimg.cpp / vimg.hpp       # Compact RLE pixel-art loader (romfs)
├── tools/
│   ├── vimg_utils.py             # Shared VIMG codec, image baker & themed tileset generator
│   ├── new_game.py               # CLI game pack generator & scaffolder
│   ├── game_studio.py            # Local web server for the Visual Game Pack Studio
│   ├── studio_ui/                # Browser UI (Visual Tilemap Painter, Hotspot & Dialogue editors)
│   ├── bake_assets.py            # Generates Velvet Cove romfs/*.vimg assets & icon.jpg
│   ├── bake_starter_tiles.py     # Generates starter_template 16x16 tileset .vimg
│   └── sync_game_pack.py         # Validates & syncs a game pack into romfs/
└── romfs/                        # Active game pack + assets bundled into velvet_cove.nro
```
