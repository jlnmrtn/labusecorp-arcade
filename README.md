# LabuseCorp Adventure Arcade

**English** · [Français](README.fr.md)

> Classic 90s SCUMM-style point-and-click adventures built with a modular **C++17 + SDL2** engine — playable directly in your browser via **WebAssembly**, natively on **macOS**, and on **Nintendo Switch 1 (`.nro`)**.

### Play Online (GitHub Pages)
- **Adventure Launcher:** https://jlnmrtn.github.io/labusecorp-arcade/
- **Contre Signature:** https://jlnmrtn.github.io/labusecorp-arcade/?game=contre_signature
- **La Marée de Demain:** https://jlnmrtn.github.io/labusecorp-arcade/?game=green_tide

---

## Featured Adventures

### 1. Contre Signature *(Secteur 9 — Néo-Verveine)*
> *Une comédie cyberpunk-noire & bureaucratique — 9 lieux, 14 minutes volées, un colis qui ronronne.*

Step into the rain-soaked boots of courier **Artie Plume** across 9 illustrated locations, 7 branching dialogues, 21 inventory items, and a noir courtroom-style verbal showdown.

### 2. La Marée de Demain *(Les Caraïbes d'Aurélia)*
> *Une grande odyssée éco-pirate sur l'Archipel d'Aurélia — 4 îles, 12 scènes, sauvez les océans !*

Sail across 4 tropical islands and 12 handcrafted scenes with eco-pirate **Jules**, packed with puzzles, inventory combinations, branching dialogues, and an insult duel.

---

## Engine Highlights
- **WebAssembly Browser Edition** — compiles the exact C++17/SDL2 engine with Emscripten for 100% visual, gameplay, and audio parity, with on-demand game pack loading, true edge-to-edge fullscreen (`Alt+Enter`), mobile touch controls, and Web Gamepad support.
- **Instant Browser Saves + Cross-Platform Backup** — progress auto-saves to `localStorage` and can be exported/imported as `.json` save files directly compatible with the macOS and Nintendo Switch builds.
- **Crisp 426×240 Widescreen VGA Presentation** — custom `VIMG` assets with HD backdrops, dynamic flickering lighting, shimmering water, multi-layer 16×16 tilemaps, and optional toggleable CRT scanlines (`F2`, off by default).
- **Classic 9-Verb SCUMM Interface** — *Give, Open, Close, Pick up, Look at, Talk to, Use, Push, Pull*, plus smart right-click defaults and inventory item combinations.
- **Procedural FM Soundtrack & SFX** — real-time synthesized Caribbean reggae/calypso, rainy noir jazz, midnight synthwave, and sound effects with zero external audio dependencies.
- **100% Data-Driven Game Packs** — build new adventures entirely in JSON + `.vimg` assets using the visual Game Pack Studio or AI Agent SDK without touching C++.

---

## Controls

### Web Browser & macOS (Mouse, Touch & Keyboard)

| Input | Action |
|---|---|
| **Mouse Move / Touch Drag** | Move cursor & inspect hotspots |
| **Left Click / Tap** | Primary action (walk, use active verb, advance/select dialogue) |
| **Right Click** | Secondary action (smart default verb / cancel selected verb or item) |
| **Space / Enter** | Start game / Select dialogue option / Skip speech line |
| **Up / Down** | Navigate dialogue & duel choices |
| **1 – 4** | Select dialogue or duel response directly |
| **L / T / P / U / O / G** | Quick verbs: **L**ook at, **T**alk to, **P**ick up, **U**se, **O**pen, **G**ive |
| **F5 / F9** | Quick Save / Load Save |
| **H** | Show a subtle hint |
| **M** | Mute / unmute audio |
| **F2** | Toggle CRT scanlines |
| **Alt + Enter** *(Web)* | Toggle edge-to-edge fullscreen |
| **Esc** | Pause menu / Exit fullscreen |
| **F12** *(macOS)* | Save screenshot (`screenshot.bmp`) |

### Gamepad / Nintendo Switch 1 (Joy-Con, Pro Controller, Web Gamepad)

| Input | Action |
|---|---|
| **Left Stick / Right Stick** | Move cursor / Fine-precision movement |
| **A / B** | Primary action / Smart default verb & cancel |
| **X / Y** | Quick verbs: **Look at** / **Talk to** |
| **D-Pad** | Cycle verbs |
| **L / R** | Cycle inventory items |
| **+** *(Start)* / **−** *(Back)* | Pause menu / Toggle CRT scanlines |

---

## Building & Running the Webapp Locally

The web build compiles `src/*.cpp` into `web/engine.js` + `web/engine.wasm` using local `em++` (Emscripten) or automatically via Docker (`emscripten/emsdk:latest`), and bundles self-contained game packs into `web/packs/`.

```bash
# Build WebAssembly engine + bundle web game packs into web/
make -f Makefile.mac web
# (or: python3 tools/build_web.py)

# Re-bundle game packs only (skip WASM recompile)
make -f Makefile.mac web-packs

# Serve web/ locally at http://127.0.0.1:8080/
make -f Makefile.mac web-serve
# (or: python3 tools/serve_web.py --port 8080 --open)
```

Pushing updates in `web/` to `main` automatically deploys to GitHub Pages via [`.github/workflows/pages.yml`](.github/workflows/pages.yml).

---

## Quick Start on macOS (Native)

### Prerequisites
- Xcode Command Line Tools (`clang++`, `make`)
- SDL2 via Homebrew:
  ```bash
  brew install sdl2
  ```
- Python 3 (for asset baking, pack syncing, and web builds)

### Build & Play
```bash
# Compile native macOS binary
make -f Makefile.mac all

# Launch a specific game pack directly (no recompile needed!)
./velvet_cove --game games/contre_signature
./velvet_cove --game games/green_tide

# Or sync a pack to romfs/ and launch
make -f Makefile.mac run GAME=contre_signature
```

---

## Building `.nro` for Nintendo Switch 1

The Switch build embeds the active `romfs/` game pack and icon directly inside a standalone `.nro` homebrew executable.

### Option A: One-Command Docker Build (Recommended on macOS)
```bash
./scripts/build_switch_docker.sh contre_signature
```

### Option B: Native devkitPro Toolchain
```bash
dkp-pacman -S switch-dev switch-sdl2
make GAME=contre_signature
```

### Deploying to Switch 1
- Copy `<game>.nro` to `sdmc:/switch/<game>/<game>.nro` and launch via **Atmosphère + hbmenu**, or push over Wi-Fi via `./scripts/push_switch_docker.sh <SWITCH_IP> contre_signature`.
- Also runs in **Ryujinx** / **Eden** emulators.

---

## Modular Game Packs, Studio & AI Agent SDK

All stories, scenes, tilemaps, items, actors, and dialogues live as standalone JSON game packs under `games/<id>/`.

- **Visual Game Pack Studio** (browser tilemap painter, hotspot editor, dialogue/item editor):
  ```bash
  make -f Makefile.mac studio
  # or: python3 tools/game_studio.py
  ```
- **CLI Generator & AI Agent SDK** (see [`AGENTS.md`](AGENTS.md) and [`schemas/`](schemas/)):
  ```bash
  python3 tools/game_agent.py describe
  python3 tools/game_agent.py build-blueprint --file examples/mystery_blueprint.json
  python3 tools/game_agent.py validate <game_id>
  python3 tools/game_agent.py qa <game_id>
  ```

---

## Project Structure

```text
.
├── .github/workflows/pages.yml   # Automated GitHub Pages deployment of web/
├── Makefile                      # Nintendo Switch 1 (devkitA64 + libnx + switch-sdl2)
├── Makefile.mac                  # Native macOS + WebAssembly build & serve targets
├── web/                          # Built static WebAssembly webapp (GitHub Pages root)
│   ├── index.html / style.css / app.js
│   ├── engine.js / engine.wasm   # Compiled C++17 + SDL2 engine
│   └── packs/                    # On-demand bundled packs & catalog.json
├── games/
│   ├── contre_signature/         # Contre Signature (9 scenes, noir-cyberpunk)
│   ├── green_tide/               # La Marée de Demain (12 scenes, eco-pirate)
│   ├── velvet_cove/              # Velvet Cove Act I pack
│   └── starter_template/         # Lantern Isle 16x16 tilemap starter template
├── src/
│   ├── main.cpp                  # SDL2 entry point (Emscripten Web, macOS & Switch)
│   ├── game_data.hpp / game_loader.cpp # Modular JSON game pack loader
│   ├── game.hpp / types.hpp      # Runtime state, verbs, conditions & actions
│   ├── world.cpp                 # Walkbox/tile collision, scripting, dialogue, duel & saves
│   ├── render.cpp                # VGA renderer, tilemaps, lighting, UI & CRT shader
│   ├── audio.cpp / audio.hpp     # Procedural multi-style FM music & SFX synthesizer
│   ├── font.cpp / font.hpp       # Crisp UTF-8 bitmap pixel font renderer
│   ├── vimg.cpp / vimg.hpp       # Compact VIMG pixel-art loader
│   └── json.cpp / json.hpp       # Zero-dependency JSON parser
├── tools/
│   ├── build_web.py              # Compiles WASM (local em++ or Docker) & bundles web/packs/
│   ├── serve_web.py              # Local static HTTP server for web/
│   ├── game_agent.py             # AI Agent SDK (blueprints, deep validation, QA, captures)
│   ├── game_studio.py / studio_ui/ # Visual Game Pack Studio
│   ├── sync_game_pack.py         # Validates & syncs a game pack into romfs/
│   └── vimg_utils.py             # VIMG codec, image baker & tileset generator
└── schemas/                      # JSON schemas for blueprints, scenes, dialogues & assets
```
