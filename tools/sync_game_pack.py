#!/usr/bin/env python3
"""
Validate and sync a modular game pack (games/<name>/) into romfs/ so both
native desktop builds and Nintendo Switch .nro builds bundle the selected game.

Usage:
  python3 tools/sync_game_pack.py velvet_cove
  python3 tools/sync_game_pack.py starter_template
  python3 tools/sync_game_pack.py --validate-only games/starter_template
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Set

ROOT = Path(__file__).resolve().parent.parent
GAMES_DIR = ROOT / "games"
ROMFS_DIR = ROOT / "romfs"


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def validate_pack(pack_dir: Path) -> None:
    manifest_path = pack_dir / "game.json"
    if not manifest_path.exists():
        raise ValueError(f"Missing game.json in {pack_dir}")
    manifest = load_json(manifest_path)

    scenes: Set[str] = set()
    actors: Set[str] = set()
    items: Set[str] = set()
    tilesets: Set[str] = set()
    dialogues: Set[str] = set()

    actors_file = pack_dir / manifest.get("actorsFile", "actors.json")
    if actors_file.exists():
        for a in load_json(actors_file).get("actors", []):
            if "id" in a:
                actors.add(a["id"])

    items_file = pack_dir / manifest.get("itemsFile", "items.json")
    if items_file.exists():
        for it in load_json(items_file).get("items", []):
            if "id" in it:
                items.add(it["id"])

    tilesets_file = pack_dir / manifest.get("tilesetsFile", "tilesets.json")
    if tilesets_file.exists():
        for ts in load_json(tilesets_file).get("tilesets", []):
            if "id" in ts:
                tilesets.add(ts["id"])

    for df in manifest.get("dialogues", []):
        dp = pack_dir / df
        if not dp.exists():
            raise ValueError(f"Missing dialogue file: {dp}")
        d = load_json(dp)
        dialogues.add(d["id"])

    scene_objs = []
    for sf in manifest.get("scenes", []):
        sp = pack_dir / sf
        if not sp.exists():
            raise ValueError(f"Missing scene file: {sp}")
        s = load_json(sp)
        scenes.add(s["id"])
        scene_objs.append((sp, s))

    if manifest.get("startScene") not in scenes:
        raise ValueError(f"startScene '{manifest.get('startScene')}' not found in scenes {sorted(scenes)}")

    for sp, s in scene_objs:
        for layer in s.get("tileLayers", []):
            ts_id = layer.get("tileset", "")
            if ts_id and ts_id not in tilesets:
                raise ValueError(f"{sp}: tileLayer references unknown tileset '{ts_id}'")
        for hs in s.get("hotspots", []):
            ex = hs.get("exit")
            if ex and ex.get("targetScene") not in scenes:
                raise ValueError(f"{sp}: exit '{hs.get('id')}' targets unknown scene '{ex.get('targetScene')}'")

    print(
        f"[validate] OK: {pack_dir.name} "
        f"({len(scenes)} scenes, {len(actors)} actors, {len(items)} items, "
        f"{len(tilesets)} tilesets, {len(dialogues)} dialogues)"
    )


def sync_pack_to_romfs(pack_dir: Path) -> None:
    validate_pack(pack_dir)
    ROMFS_DIR.mkdir(parents=True, exist_ok=True)

    # Remove previously synced JSON/subdirectories in romfs while preserving baked *.vimg at romfs root
    for sub in ("scenes", "dialogues", "assets"):
        target_sub = ROMFS_DIR / sub
        if target_sub.exists():
            shutil.rmtree(target_sub)
    for jf in ROMFS_DIR.glob("*.json"):
        jf.unlink()

    # Copy all JSON files and assets/ from pack_dir into romfs/
    for src in sorted(pack_dir.rglob("*")):
        if src.is_dir():
            continue
        rel = src.relative_to(pack_dir)
        dst = ROMFS_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    print(f"[sync] Synced game pack '{pack_dir.name}' -> {ROMFS_DIR}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and sync a game pack to romfs/")
    parser.add_argument("game", help="Game name inside games/ or path to a game pack directory")
    parser.add_argument("--validate-only", action="store_true", help="Validate pack without modifying romfs/")
    args = parser.parse_args()

    candidate = Path(args.game)
    if not candidate.is_dir():
        candidate = GAMES_DIR / args.game
    if not candidate.is_dir():
        print(f"Error: Game pack directory not found: {args.game}", file=sys.stderr)
        return 1

    try:
        if args.validate_only:
            validate_pack(candidate)
        else:
            sync_pack_to_romfs(candidate)
    except ValueError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
