#!/usr/bin/env python3
"""
Lightweight static HTTP server for testing the built web/ directory locally.
Serves .wasm with application/wasm and disables caching during local dev.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import mimetypes
import socketserver
import webbrowser
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("application/octet-stream", ".vimg")


class VelvetWebHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".wasm": "application/wasm",
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".vimg": "application/octet-stream",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the Velvet Engine static webapp locally.")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()

    if not (WEB_DIR / "index.html").is_file():
        print(f"Error: {WEB_DIR / 'index.html'} not found. Run `python3 tools/build_web.py` first.")
        return 1

    handler = functools.partial(VelvetWebHandler, directory=str(WEB_DIR))
    url = f"http://{args.host}:{args.port}/"
    print(f"Serving Velvet Webapp at {url} (Ctrl+C to stop)")
    if args.open:
        webbrowser.open(url)

    with ReusableTCPServer((args.host, args.port), handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
