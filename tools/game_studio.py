#!/usr/bin/env python3
"""
Game Pack Studio — Local visual editor & tilemap painter for modular game packs.

Zero external web dependencies (uses Python stdlib ThreadingHTTPServer + Pillow).
Usage:
  python3 tools/game_studio.py
  python3 tools/game_studio.py --port 8765 --no-browser
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import subprocess
import sys
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
GAMES_DIR = ROOT / "games"
ROMFS_DIR = ROOT / "romfs"
UI_DIR = Path(__file__).resolve().parent / "studio_ui"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from game_agent import SCHEMAS_DIR, build_from_blueprint, deep_validate, describe_capabilities  # noqa: E402
from new_game import add_dialogue, add_scene, create_game_pack, sanitize_id, write_json  # noqa: E402
from sync_game_pack import sync_pack_to_romfs, validate_pack  # noqa: E402
from vimg_utils import (  # noqa: E402
    THEMES,
    bake_uploaded_image_to_vimg,
    generate_themed_tileset,
    vimg_to_png_bytes,
)


def list_games() -> List[Dict[str, Any]]:
    GAMES_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for d in sorted(GAMES_DIR.iterdir()):
        if not d.is_dir():
            continue
        manifest_path = d / "game.json"
        if not manifest_path.exists():
            continue
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            out.append({
                "id": d.name,
                "title": m.get("windowTitle", d.name),
                "scenes": len(m.get("scenes", [])),
                "dialogues": len(m.get("dialogues", [])),
            })
        except Exception:
            out.append({"id": d.name, "title": d.name, "scenes": 0, "dialogues": 0})
    return out


def list_available_assets(pack_dir: Path) -> List[str]:
    found = set()
    for folder in (pack_dir / "assets", pack_dir, ROMFS_DIR):
        if folder.is_dir():
            for f in folder.glob("*.vimg"):
                found.add(f.name)
    return sorted(found)


def resolve_vimg_file(pack_dir: Path, filename: str) -> Path | None:
    safe_name = Path(filename).name
    for candidate in (pack_dir / "assets" / safe_name, pack_dir / safe_name, ROMFS_DIR / safe_name):
        if candidate.is_file():
            return candidate
    return None


def load_full_game(game_id: str) -> Dict[str, Any]:
    pack_dir = GAMES_DIR / sanitize_id(game_id)
    if not pack_dir.is_dir():
        raise FileNotFoundError(f"Game pack not found: {game_id}")

    def read_or(path: Path, default: Any) -> Any:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        return default

    manifest = read_or(pack_dir / "game.json", {})
    actors = read_or(pack_dir / manifest.get("actorsFile", "actors.json"), {"actors": []})
    items = read_or(pack_dir / manifest.get("itemsFile", "items.json"), {"items": [], "combinations": []})
    tilesets = read_or(pack_dir / manifest.get("tilesetsFile", "tilesets.json"), {"tilesets": []})

    scenes = {}
    for sf in manifest.get("scenes", []):
        p = pack_dir / sf
        if p.is_file():
            sdata = json.loads(p.read_text(encoding="utf-8"))
            scenes[sdata["id"]] = {"file": sf, "data": sdata}

    dialogues = {}
    for df in manifest.get("dialogues", []):
        p = pack_dir / df
        if p.is_file():
            ddata = json.loads(p.read_text(encoding="utf-8"))
            dialogues[ddata["id"]] = {"file": df, "data": ddata}

    return {
        "id": pack_dir.name,
        "manifest": manifest,
        "actors": actors,
        "items": items,
        "tilesets": tilesets,
        "scenes": scenes,
        "dialogues": dialogues,
        "assets": list_available_assets(pack_dir),
    }


def save_full_game(game_id: str, payload: Dict[str, Any]) -> None:
    pack_dir = GAMES_DIR / sanitize_id(game_id)
    if not pack_dir.is_dir():
        raise FileNotFoundError(f"Game pack not found: {game_id}")

    manifest = payload.get("manifest")
    if isinstance(manifest, dict):
        write_json(pack_dir / "game.json", manifest)

    if isinstance(payload.get("actors"), dict):
        write_json(pack_dir / manifest.get("actorsFile", "actors.json"), payload["actors"])
    if isinstance(payload.get("items"), dict):
        write_json(pack_dir / manifest.get("itemsFile", "items.json"), payload["items"])
    if isinstance(payload.get("tilesets"), dict):
        write_json(pack_dir / manifest.get("tilesetsFile", "tilesets.json"), payload["tilesets"])

    if isinstance(payload.get("scenes"), dict):
        for sid, entry in payload["scenes"].items():
            rel = entry.get("file") or f"scenes/{sanitize_id(sid)}.json"
            write_json(pack_dir / rel, entry["data"])

    if isinstance(payload.get("dialogues"), dict):
        for did, entry in payload["dialogues"].items():
            rel = entry.get("file") or f"dialogues/{sanitize_id(did)}.json"
            write_json(pack_dir / rel, entry["data"])

    validate_pack(pack_dir)


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        # Quiet normal static logs; show API calls concisely
        if self.path.startswith("/api/"):
            sys.stderr.write(f"[studio] {self.command} {self.path}\n")

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, data: bytes, content_type: str, status: int = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            if path == "/" or path == "/index.html":
                self._serve_ui_file("index.html")
                return
            if path.startswith("/static/"):
                rel = path[len("/static/"):]
                self._serve_ui_file(rel)
                return
            if path == "/api/games":
                self._send_json({
                    "games": list_games(),
                    "themes": {k: {"label": v["label"]} for k, v in THEMES.items()},
                })
                return
            if path == "/api/describe":
                self._send_json(describe_capabilities())
                return
            if path == "/api/schemas":
                names = sorted(p.name for p in SCHEMAS_DIR.glob("*.json")) if SCHEMAS_DIR.is_dir() else []
                self._send_json({"ok": True, "schemas": names})
                return
            if path.startswith("/api/schema/"):
                sname = Path(path[len("/api/schema/"):]).name
                if not sname.endswith(".json"):
                    sname += ".schema.json"
                sp = SCHEMAS_DIR / sname
                if not sp.is_file():
                    self._send_json({"error": f"Schema not found: {sname}"}, HTTPStatus.NOT_FOUND)
                    return
                self._send_bytes(sp.read_bytes(), "application/schema+json; charset=utf-8")
                return
            if path.startswith("/api/game/"):
                game_id = path[len("/api/game/"):].strip("/")
                self._send_json(load_full_game(game_id))
                return
            if path.startswith("/api/vimg/"):
                parts = path[len("/api/vimg/"):].split("/", 1)
                if len(parts) != 2:
                    self._send_json({"error": "Invalid vimg path"}, HTTPStatus.BAD_REQUEST)
                    return
                game_id, filename = parts[0], urllib.parse.unquote(parts[1])
                pack_dir = GAMES_DIR / sanitize_id(game_id)
                resolved = resolve_vimg_file(pack_dir, filename)
                if not resolved:
                    self._send_json({"error": f"Asset not found: {filename}"}, HTTPStatus.NOT_FOUND)
                    return
                png = vimg_to_png_bytes(resolved)
                self._send_bytes(png, "image/png")
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        try:
            if path == "/api/games/create":
                body = self._read_json_body()
                pack_dir = create_game_pack(
                    game_id=body.get("id", "new_adventure"),
                    title=body.get("title") or None,
                    theme=body.get("theme", "island_harbor"),
                    lang=body.get("lang", "en"),
                    overwrite=bool(body.get("overwrite", False)),
                )
                self._send_json(load_full_game(pack_dir.name))
                return

            if path == "/api/games/from-blueprint":
                body = self._read_json_body()
                report = build_from_blueprint(body, overwrite=True)
                self._send_json(report, HTTPStatus.OK if report.get("ok") else HTTPStatus.BAD_REQUEST)
                return

            if path.startswith("/api/game/"):
                rest = path[len("/api/game/"):].split("/")
                if len(rest) != 2:
                    self._send_json({"error": "Invalid game API path"}, HTTPStatus.BAD_REQUEST)
                    return
                game_id, action = sanitize_id(rest[0]), rest[1]
                pack_dir = GAMES_DIR / game_id

                if action == "save":
                    body = self._read_json_body()
                    save_full_game(game_id, body)
                    self._send_json({"ok": True, "message": f"Saved & validated '{game_id}'"})
                    return

                if action == "validate":
                    report = deep_validate(game_id)
                    if report["ok"]:
                        report["message"] = f"Game pack '{game_id}' passed deep validation!"
                    else:
                        report["error"] = report["errors"][0]["message"]
                    self._send_json(report, HTTPStatus.OK if report["ok"] else HTTPStatus.BAD_REQUEST)
                    return

                if action == "sync":
                    sync_pack_to_romfs(pack_dir)
                    self._send_json({"ok": True, "message": f"Synced '{game_id}' into romfs/ for desktop & Switch builds."})
                    return

                if action == "launch":
                    exe = ROOT / "velvet_cove"
                    if not exe.is_file():
                        self._send_json(
                            {"ok": False, "error": "Binary ./velvet_cove not built yet. Run: make -f Makefile.mac"},
                            HTTPStatus.BAD_REQUEST,
                        )
                        return
                    subprocess.Popen([str(exe), "--game", str(pack_dir)], cwd=str(ROOT))
                    self._send_json({"ok": True, "message": f"Launched ./velvet_cove --game games/{game_id}"})
                    return

                if action == "add-scene":
                    body = self._read_json_body()
                    add_scene(
                        game_id,
                        body.get("id", "new_scene"),
                        body.get("title") or None,
                        body.get("style", "exterior"),
                    )
                    self._send_json(load_full_game(game_id))
                    return

                if action == "add-dialogue":
                    body = self._read_json_body()
                    add_dialogue(
                        game_id,
                        body.get("id", "new_dialogue"),
                        body.get("speaker", "guide"),
                    )
                    self._send_json(load_full_game(game_id))
                    return

                if action == "generate-tileset":
                    body = self._read_json_body()
                    theme = body.get("theme", "island_harbor")
                    ts_id = sanitize_id(body.get("id", f"tiles_{theme}"))
                    out_file = pack_dir / "assets" / f"{ts_id}.vimg"
                    _, meta = generate_themed_tileset(theme, out_file)
                    meta["id"] = ts_id
                    ts_path = pack_dir / "tilesets.json"
                    data = json.loads(ts_path.read_text(encoding="utf-8")) if ts_path.is_file() else {"tilesets": []}
                    data["tilesets"] = [t for t in data.get("tilesets", []) if t.get("id") != ts_id]
                    data["tilesets"].append(meta)
                    write_json(ts_path, data)
                    self._send_json(load_full_game(game_id))
                    return

                if action == "upload-asset":
                    name = (qs.get("name", ["asset"])[0]).strip()
                    kind = (qs.get("kind", ["tileset"])[0]).strip()
                    stem = sanitize_id(Path(name).stem)
                    out_name = f"{stem}.vimg"
                    out_path = pack_dir / "assets" / out_name
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length)
                    w, h, sz = bake_uploaded_image_to_vimg(raw, kind, out_path)
                    self._send_json({
                        "ok": True,
                        "filename": out_name,
                        "width": w,
                        "height": h,
                        "bytes": sz,
                        "assets": list_available_assets(pack_dir),
                    })
                    return

            self._send_json({"error": "Unknown POST endpoint"}, HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _serve_ui_file(self, rel: str) -> None:
        safe = (UI_DIR / rel).resolve()
        if not str(safe).startswith(str(UI_DIR.resolve())) or not safe.is_file():
            self._send_json({"error": "File not found"}, HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(safe))
        self._send_bytes(safe.read_bytes(), ctype or "application/octet-stream")


def main() -> int:
    parser = argparse.ArgumentParser(description="Game Pack Studio — Visual Tilemap & Adventure Editor")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), StudioHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"=======================================================")
    print(f"  Game Pack Studio running at: {url}")
    print(f"  Press Ctrl+C to stop.")
    print(f"=======================================================")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[studio] Shutting down.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
