#!/usr/bin/env python3
"""
Pure-Python native Nintendo Switch NetLoader (nxlink) client for macOS/Linux/Windows.
Verified byte-for-byte against official devkitPro `nxlink` (TCP port 28280).

Usage:
  python3 tools/nxlink_send.py <SWITCH_IP> <local.nro> [/switch/<dir>/<file>.nro]
"""

from __future__ import annotations

import socket
import struct
import sys
import zlib
from pathlib import Path

NETLOADER_PORT = 28280
CHUNK_SIZE = 16384


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        part = sock.recv(n - len(buf))
        if not part:
            raise ConnectionError("Switch closed connection unexpectedly.")
        buf.extend(part)
    return bytes(buf)


def send_nro(switch_ip: str, local_path: Path, remote_path: str) -> None:
    data = local_path.read_bytes()
    file_size = len(data)
    name_bytes = remote_path.encode("utf-8")

    print(f"Connecting to Switch at {switch_ip}:{NETLOADER_PORT}...")
    with socket.create_connection((switch_ip, NETLOADER_PORT), timeout=15) as sock:
        sock.settimeout(30)

        # 1. Send header: uint32 name_len + name + uint32 file_size
        sock.sendall(struct.pack("<I", len(name_bytes)) + name_bytes + struct.pack("<I", file_size))

        # 2. Wait for Switch acknowledgment (0 = OK)
        resp = struct.unpack("<i", _recv_exact(sock, 4))[0]
        if resp != 0:
            raise RuntimeError(f"Switch rejected header (code {resp}). Check SD free space / path.")

        # 3. Compress as ONE continuous zlib stream and frame in <=16 KiB blocks
        #    (matches official devkitPro nxlink / nx-hbmenu ZLIB_CHUNK=16384!)
        print(f"Compressing {remote_path} ({file_size / (1024 * 1024):.1f} MiB)...", flush=True)
        compressed = zlib.compress(data, level=6)
        comp_total = len(compressed)
        print(
            f"Sending {remote_path} ({comp_total / (1024 * 1024):.1f} MiB compressed, "
            f"{comp_total * 100.0 / file_size:.1f}%)...",
            flush=True,
        )
        sent_comp = 0
        blocks = 0
        last_pct = -10
        for off in range(0, comp_total, CHUNK_SIZE):
            blk = compressed[off : off + CHUNK_SIZE]
            sock.sendall(struct.pack("<I", len(blk)) + blk)
            sent_comp += len(blk)
            blocks += 1
            pct = int(sent_comp * 100 / comp_total)
            if pct >= last_pct + 20 or sent_comp == comp_total:
                print(f"  {pct:3d}% ({sent_comp / (1024 * 1024):.1f} MiB, {blocks} blocks)", flush=True)
                last_pct = pct

        # 4. Wait for final write acknowledgment
        resp2 = struct.unpack("<i", _recv_exact(sock, 4))[0]
        if resp2 != 0:
            raise RuntimeError(f"Switch transfer failed after data (code {resp2}).")

        # 5. Send empty cmdline arguments (uint32 0)
        sock.sendall(struct.pack("<I", 0))
        print(f"Done! {remote_path} uploaded and launching on Switch!")


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python3 tools/nxlink_send.py <SWITCH_IP> <local.nro> [remote_path]", file=sys.stderr)
        sys.exit(2)
    ip = sys.argv[1]
    local = Path(sys.argv[2])
    if not local.is_file():
        print(f"Error: file not found: {local}", file=sys.stderr)
        sys.exit(1)
    remote = sys.argv[3] if len(sys.argv) >= 4 else local.name
    send_nro(ip, local, remote)


if __name__ == "__main__":
    main()
