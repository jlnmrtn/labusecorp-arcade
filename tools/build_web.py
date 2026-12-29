#!/usr/bin/env python3
"""
Build the static WebAssembly web application under web/:
  1. Compiles the C++17 + SDL2 engine to web/engine.js + web/engine.wasm
     using local `em++` or Docker `emscripten/emsdk:latest`.
  2. Bundles self-contained game packs into web/packs/<id>/ (JSON + resolved .vimg assets + PNG covers)
     with per-pack manifest.json and top-level web/packs/catalog.json.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
GAMES_DIR = ROOT / "games"
ROMFS_DIR = ROOT / "romfs"
WEB_DIR = ROOT / "web"
PACKS_OUT = WEB_DIR / "packs"

sys.path.insert(0, str(ROOT / "tools"))
from vimg_utils import load_vimg  # noqa: E402

DEFAULT_PACK_ORDER = [
    "contre_signature",
    "green_tide",
]

PACK_ACCENTS = {
    "contre_signature": "#ff4d94",
    "green_tide": "#2fd8a8",
    "velvet_cove": "#f5b841",
    "starter_template": "#66b2ff",
}

EXPORTED_FUNCTIONS = [
    "_main",
    "_web_load_game",
    "_web_unload_game",
    "_web_toggle_mute",
    "_web_is_muted",
    "_web_toggle_crt",
    "_web_is_crt",
    "_web_toggle_pause",
    "_web_trigger_hint",
    "_web_save_game",
    "_web_load_save",
    "_web_has_save",
    "_web_refresh_save_status",
    "_web_quick_verb",
    "_web_secondary_action",
    "_web_skip_speech",
    "_web_set_input_enabled",
    "_web_get_mode",
]


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_asset_source(pack_dir: Path, rel: str) -> Optional[Path]:
    if not rel:
        return None
    candidates = [
        pack_dir / rel,
        pack_dir / "assets" / rel,
        ROMFS_DIR / rel,
        ROMFS_DIR / "assets" / rel,
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def collect_pack_assets(pack_dir: Path, manifest: Dict[str, Any]) -> Tuple[List[Path], Set[str]]:
    """Return (json_relative_paths, referenced_asset_rel_paths)."""
    json_rels: List[Path] = [Path("game.json")]
    assets: Set[str] = set()

    def add_asset(val: Any) -> None:
        if isinstance(val, str) and val.strip():
            assets.add(val.strip())

    add_asset(manifest.get("titleScreen", {}).get("background"))
    add_asset(manifest.get("endingScreen", {}).get("background"))

    actors_rel = manifest.get("actorsFile", "actors.json")
    if actors_rel and (pack_dir / actors_rel).is_file():
        json_rels.append(Path(actors_rel))
        actors_data = load_json(pack_dir / actors_rel)
        for a in actors_data.get("actors", []):
            add_asset(a.get("sprite"))
            add_asset(a.get("portrait"))

    items_rel = manifest.get("itemsFile", "items.json")
    if items_rel and (pack_dir / items_rel).is_file():
        json_rels.append(Path(items_rel))
        items_data = load_json(pack_dir / items_rel)
        for it in items_data.get("items", []):
            add_asset(it.get("icon"))

    tilesets_rel = manifest.get("tilesetsFile", "tilesets.json")
    if tilesets_rel and (pack_dir / tilesets_rel).is_file():
        json_rels.append(Path(tilesets_rel))
        ts_data = load_json(pack_dir / tilesets_rel)
        for ts in ts_data.get("tilesets", []):
            add_asset(ts.get("image"))

    duel_rel = manifest.get("duelFile", "")
    if duel_rel and (pack_dir / duel_rel).is_file():
        json_rels.append(Path(duel_rel))

    for sf in manifest.get("scenes", []):
        if sf and (pack_dir / sf).is_file():
            json_rels.append(Path(sf))
            sc = load_json(pack_dir / sf)
            add_asset(sc.get("background"))
            for prop in sc.get("props", []):
                add_asset(prop.get("image"))

    for df in manifest.get("dialogues", []):
        if df and (pack_dir / df).is_file():
            json_rels.append(Path(df))

    return json_rels, assets


def render_tilemap_cover(pack_dir: Path, manifest: Dict[str, Any]) -> Optional[Image.Image]:
    """Render first scene's tilemap as a 426x240 cover when a pack has no title background .vimg."""
    scenes = manifest.get("scenes", [])
    if not scenes:
        return None
    sc_path = pack_dir / scenes[0]
    if not sc_path.is_file():
        return None
    sc = load_json(sc_path)
    tile_layers = sc.get("tileLayers", [])
    if not tile_layers:
        return None

    ts_rel = manifest.get("tilesetsFile", "tilesets.json")
    if not (pack_dir / ts_rel).is_file():
        return None
    ts_list = load_json(pack_dir / ts_rel).get("tilesets", [])
    ts_map: Dict[str, Tuple[Dict[str, Any], Image.Image]] = {}
    for ts in ts_list:
        img_src = resolve_asset_source(pack_dir, ts.get("image", ""))
        if img_src:
            ts_map[ts["id"]] = (ts, load_vimg(img_src))

    canvas = Image.new("RGBA", (426, 240), (14, 16, 30, 255))
    for layer in tile_layers:
        ts_id = layer.get("tileset", "")
        if ts_id not in ts_map:
            continue
        ts, sheet = ts_map[ts_id]
        tw = int(ts.get("tileW") or ts.get("tileWidth") or 16)
        th = int(ts.get("tileH") or ts.get("tileHeight") or 16)
        cols = max(1, int(ts.get("columns") or (sheet.width // max(1, tw))))
        ox = int(layer.get("offsetX", 0))
        oy = int(layer.get("offsetY", 0))
        rows_2d = layer.get("rows")
        if isinstance(rows_2d, list) and rows_2d:
            for row, row_vals in enumerate(rows_2d):
                if not isinstance(row_vals, list):
                    continue
                for col, raw_gid in enumerate(row_vals):
                    gid = int(raw_gid)
                    if gid <= 0:
                        continue
                    tile_i = gid - 1
                    sx = (tile_i % cols) * tw
                    sy = (tile_i // cols) * th
                    tile_crop = sheet.crop((sx, sy, sx + tw, sy + th))
                    canvas.alpha_composite(tile_crop, (ox + col * tw, oy + row * th))
        else:
            w = int(layer.get("width", 0))
            h = int(layer.get("height", 0))
            data = layer.get("data", [])
            for row in range(h):
                for col in range(w):
                    idx = row * w + col
                    if idx >= len(data):
                        break
                    gid = int(data[idx])
                    if gid <= 0:
                        continue
                    tile_i = gid - 1
                    sx = (tile_i % cols) * tw
                    sy = (tile_i // cols) * th
                    tile_crop = sheet.crop((sx, sy, sx + tw, sy + th))
                    canvas.alpha_composite(tile_crop, (ox + col * tw, oy + row * th))

    # Subtle bottom gradient bar to frame 16:9 card nicely
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(174, 240):
        alpha = int(170 + (y - 174) * 1.2)
        draw.line([(0, y), (426, y)], fill=(10, 12, 24, min(255, alpha)))
    canvas = Image.alpha_composite(canvas, overlay)
    return canvas.resize((640, 360), Image.Resampling.NEAREST)


def generate_cover_png(pack_dir: Path, manifest: Dict[str, Any], out_png: Path) -> bool:
    bg_candidates: List[str] = []
    title_bg = manifest.get("titleScreen", {}).get("background", "")
    if title_bg:
        bg_candidates.append(title_bg)
    for sf in manifest.get("scenes", []):
        if (pack_dir / sf).is_file():
            sc_bg = load_json(pack_dir / sf).get("background", "")
            if sc_bg:
                bg_candidates.append(sc_bg)
                break

    img: Optional[Image.Image] = None
    for cand in bg_candidates:
        src = resolve_asset_source(pack_dir, cand)
        if src:
            img = load_vimg(src)
            break

    if img is None:
        img = render_tilemap_cover(pack_dir, manifest)

    if img is None:
        img = Image.new("RGBA", (640, 360), (20, 18, 36, 255))

    # Fit cleanly to 640x360 (16:9)
    resample = Image.Resampling.LANCZOS if img.width >= 640 else Image.Resampling.NEAREST
    target_ratio = 640 / 360
    cur_ratio = img.width / max(1, img.height)
    if abs(cur_ratio - target_ratio) > 0.05:
        if cur_ratio > target_ratio:
            new_w = int(img.height * target_ratio)
            left = (img.width - new_w) // 2
            img = img.crop((left, 0, left + new_w, img.height))
        else:
            new_h = int(img.width / target_ratio)
            top = (img.height - new_h) // 2
            img = img.crop((0, top, img.width, top + new_h))

    cover = img.convert("RGB").resize((640, 360), resample)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cover.save(out_png, format="PNG", optimize=True)
    return True


def detect_language(manifest: Dict[str, Any]) -> str:
    ui = manifest.get("ui", {})
    pause_resume = ui.get("pauseResume", "")
    hint_label = ui.get("hintButtonLabel", "")
    if "REPRENDRE" in pause_resume.upper() or "AIDE" in hint_label.upper():
        return "FR"
    return "EN"


def package_game(pack_id: str) -> Dict[str, Any]:
    pack_dir = GAMES_DIR / pack_id
    manifest_path = pack_dir / "game.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing game pack manifest: {manifest_path}")

    manifest = load_json(manifest_path)
    out_dir = PACKS_OUT / pack_id
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_rels, asset_rels = collect_pack_assets(pack_dir, manifest)
    packaged_files: List[Dict[str, Any]] = []
    seen_rel: Set[str] = set()

    def copy_into_pack(src: Path, dest_rel: str) -> None:
        norm_rel = Path(dest_rel).as_posix()
        if norm_rel in seen_rel:
            return
        seen_rel.add(norm_rel)
        dest = out_dir / norm_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        packaged_files.append({"path": norm_rel, "size": dest.stat().st_size})

    for rel_path in json_rels:
        copy_into_pack(pack_dir / rel_path, rel_path.as_posix())

    missing_assets: List[str] = []
    for asset_rel in sorted(asset_rels):
        src = resolve_asset_source(pack_dir, asset_rel)
        if src is None:
            missing_assets.append(asset_rel)
            continue
        copy_into_pack(src, asset_rel)

    if missing_assets:
        print(f"[warn] Pack '{pack_id}' missing {len(missing_assets)} assets: {missing_assets[:5]}")

    total_bytes = sum(f["size"] for f in packaged_files)
    pack_manifest = {
        "id": manifest.get("id", pack_id),
        "packDir": pack_id,
        "totalBytes": total_bytes,
        "files": packaged_files,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(pack_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    cover_path = out_dir / "cover.png"
    generate_cover_png(pack_dir, manifest, cover_path)

    items_count = 0
    items_file = pack_dir / manifest.get("itemsFile", "items.json")
    if items_file.is_file():
        items_count = len(load_json(items_file).get("items", []))

    ts = manifest.get("titleScreen", {})
    duel_file = manifest.get("duelFile", "")
    has_duel = bool(duel_file and (pack_dir / duel_file).is_file())

    entry = {
        "id": manifest.get("id", pack_id),
        "dir": pack_id,
        "title": ts.get("title") or manifest.get("windowTitle") or pack_id,
        "eyebrow": ts.get("eyebrow", ""),
        "subtitle": ts.get("subtitle", ""),
        "tagline": ts.get("tagline", ""),
        "windowTitle": manifest.get("windowTitle", pack_id),
        "cover": f"packs/{pack_id}/cover.png",
        "manifest": f"packs/{pack_id}/manifest.json",
        "sceneCount": len(manifest.get("scenes", [])),
        "dialogueCount": len(manifest.get("dialogues", [])),
        "itemCount": items_count,
        "hasDuel": has_duel,
        "totalBytes": total_bytes,
        "language": detect_language(manifest),
        "accent": PACK_ACCENTS.get(pack_id, "#8b7bff"),
    }
    print(
        f"[pack] {pack_id:18s} -> {len(packaged_files):3d} files, "
        f"{total_bytes / (1024 * 1024):5.2f} MB ({entry['sceneCount']} scenes)"
    )
    return entry


def build_wasm(use_docker_only: bool = False) -> None:
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    sources = sorted(p.relative_to(ROOT).as_posix() for p in SRC_DIR.glob("*.cpp"))
    if not sources:
        raise RuntimeError("No C++ sources found under src/")

    em_flags = [
        "-std=c++17",
        "-O2",
        "-Wall",
        "-Wextra",
        "-Isrc",
        "-sUSE_SDL=2",
        "-sALLOW_MEMORY_GROWTH=1",
        "-sINITIAL_MEMORY=67108864",
        "-sSTACK_SIZE=2097152",
        "-sMODULARIZE=1",
        "-sEXPORT_NAME=createVelvetEngine",
        "-sFORCE_FILESYSTEM=1",
        "-sNO_EXIT_RUNTIME=1",
        "-sENVIRONMENT=web",
        f"-sEXPORTED_FUNCTIONS={json.dumps(EXPORTED_FUNCTIONS)}",
        '-sEXPORTED_RUNTIME_METHODS=["FS","ccall","cwrap","UTF8ToString"]',
        "-o",
        "web/engine.js",
    ]

    local_empp = None if use_docker_only else shutil.which("em++")
    if local_empp:
        cmd = [local_empp, *sources, *em_flags]
        print("[wasm] Building with local em++...")
    else:
        docker = shutil.which("docker")
        if not docker:
            raise RuntimeError(
                "Neither `em++` (Emscripten) nor `docker` was found on PATH. "
                "Install Emscripten (`brew install emscripten`) or Docker."
            )
        cmd = [
            docker,
            "run",
            "--rm",
            "-v",
            f"{ROOT}:/src",
            "-w",
            "/src",
            "emscripten/emsdk:latest",
            "em++",
            *sources,
            *em_flags,
        ]
        print("[wasm] Building via Docker (emscripten/emsdk:latest)...")

    res = subprocess.run(cmd, cwd=ROOT)
    if res.returncode != 0:
        raise RuntimeError(f"Emscripten build failed with exit code {res.returncode}")

    js_sz = (WEB_DIR / "engine.js").stat().st_size / 1024
    wasm_sz = (WEB_DIR / "engine.wasm").stat().st_size / 1024
    print(f"[wasm] Built web/engine.js ({js_sz:.1f} KB) + web/engine.wasm ({wasm_sz:.1f} KB)")


def resolve_pack_list(args: argparse.Namespace) -> List[str]:
    if args.games:
        return [g.strip() for g in args.games.split(",") if g.strip()]
    if args.include_all:
        return sorted(
            d.name for d in GAMES_DIR.iterdir() if d.is_dir() and (d / "game.json").is_file()
        )
    return [g for g in DEFAULT_PACK_ORDER if (GAMES_DIR / g / "game.json").is_file()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Velvet Engine static WebAssembly webapp.")
    parser.add_argument("--skip-wasm", action="store_true", help="Skip compiling web/engine.wasm")
    parser.add_argument("--skip-packs", action="store_true", help="Skip bundling web/packs/")
    parser.add_argument("--docker", action="store_true", help="Force Docker emscripten/emsdk build")
    parser.add_argument("--games", type=str, default="", help="Comma-separated list of game IDs to bundle")
    parser.add_argument("--include-all", action="store_true", help="Include every folder under games/ (even test)")
    args = parser.parse_args()

    if not args.skip_wasm:
        build_wasm(use_docker_only=args.docker)

    if not args.skip_packs:
        PACKS_OUT.mkdir(parents=True, exist_ok=True)
        pack_ids = resolve_pack_list(args)
        catalog = {"games": []}
        for pid in pack_ids:
            catalog["games"].append(package_game(pid))
        (PACKS_OUT / "catalog.json").write_text(
            json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"[pack] Wrote web/packs/catalog.json ({len(catalog['games'])} games)")

    print("[done] Static webapp is ready in web/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
