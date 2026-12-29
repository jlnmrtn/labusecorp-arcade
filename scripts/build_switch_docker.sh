#!/usr/bin/env bash
set -euo pipefail

#---------------------------------------------------------------------------------
# Build The Secret of Velvet Cove (.nro) for Nintendo Switch 1 via Docker
# Uses devkitpro/devkita64:latest — no local devkitPro install required on macOS.
#---------------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

GAME="${1:-${GAME:-velvet_cove}}"
TARGET="${TARGET:-${GAME}}"
APP_TITLE="${APP_TITLE:-}"
APP_ICON="${APP_ICON:-}"
IMAGE="${DEVKITPRO_IMAGE:-devkitpro/devkita64:latest}"
DOCKER_PLATFORM="${DOCKER_PLATFORM:-linux/amd64}"

if [[ -z "${APP_TITLE}" ]]; then
    APP_TITLE="$(python3 -c '
import json, sys, unicodedata
from pathlib import Path
p = Path(sys.argv[1]) / "games" / sys.argv[2] / "game.json"
if p.is_file():
    g = json.loads(p.read_text(encoding="utf-8"))
    raw = g.get("titleScreen", {}).get("title") or g.get("windowTitle") or sys.argv[2]
    clean = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii").strip()
    print(clean.title() if clean.isupper() else clean)
else:
    print(sys.argv[2].replace("_", " ").title())
' "${REPO_ROOT}" "${GAME}")"
fi

if [[ -z "${APP_ICON}" ]]; then
    if [[ -f "${REPO_ROOT}/icon_${GAME}.jpg" ]]; then
        APP_ICON="icon_${GAME}.jpg"
    else
        APP_ICON="icon.jpg"
    fi
fi

if ! command -v docker >/dev/null 2>&1; then
    echo "Error: Docker is not installed or not on PATH." >&2
    echo "Install Docker Desktop (or OrbStack/Colima) and re-run this script." >&2
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    echo "Error: Docker daemon is not running. Start Docker and try again." >&2
    exit 1
fi

# Bake romfs base assets on the host if romfs/ is missing and bake_assets.py exists
if [[ ! -d "${REPO_ROOT}/romfs" || -z "$(ls -A "${REPO_ROOT}/romfs" 2>/dev/null)" ]]; then
    if [[ -f "${REPO_ROOT}/tools/bake_assets.py" ]]; then
        echo "==> romfs/ missing or empty — running tools/bake_assets.py..."
        (cd "${REPO_ROOT}" && python3 tools/bake_assets.py)
    else
        echo "Warning: ${REPO_ROOT}/romfs is missing or empty; elf2nro expects romfs assets." >&2
    fi
fi

# Sync the selected game pack into romfs/ on the host before Docker build
echo "==> Syncing game pack '${GAME}' into romfs/..."
(cd "${REPO_ROOT}" && python3 tools/sync_game_pack.py "${GAME}")

echo "==> Building ${TARGET}.nro ('${APP_TITLE}', icon: ${APP_ICON}) in ${IMAGE} (${DOCKER_PLATFORM})..."

docker run --rm \
    --platform "${DOCKER_PLATFORM}" \
    -v "${REPO_ROOT}:/src" \
    -w /src \
    -e GAME="${GAME}" \
    -e TARGET="${TARGET}" \
    -e APP_TITLE="${APP_TITLE}" \
    -e APP_ICON="${APP_ICON}" \
    "${IMAGE}" \
    bash -lc '
        set -euo pipefail
        if ! dkp-pacman -Qi switch-sdl2 >/dev/null 2>&1; then
            echo "==> Installing switch-sdl2 in container..."
            dkp-pacman -Sy --noconfirm switch-sdl2
        fi
        make clean GAME="${GAME}" TARGET="${TARGET}"
        make -j"$(nproc)" SKIP_SYNC=1 GAME="${GAME}" TARGET="${TARGET}" APP_TITLE="${APP_TITLE}" APP_ICON="${APP_ICON}"
    '

NRO_PATH="${REPO_ROOT}/${TARGET}.nro"
if [[ ! -f "${NRO_PATH}" ]]; then
    echo "Error: Build finished but ${NRO_PATH} was not found." >&2
    exit 1
fi

NRO_SIZE="$(du -h "${NRO_PATH}" | awk '{print $1}')"

cat <<EOF

========================================================================
  Build complete!
  Output: ${NRO_PATH} (${NRO_SIZE})
========================================================================

  Deploy to Nintendo Switch 1 (Atmosphère + hbmenu):
    1. Insert your Switch SD card (or connect via Hekate UMS / FTP / DBI).
    2. Create the folder:   /switch/${TARGET}/
    3. Copy the file to:    /switch/${TARGET}/${TARGET}.nro
    4. Launch the Homebrew Menu (hold R on a title for full RAM mode
       or open Album) and select "${APP_TITLE}".

  Or push over Wi-Fi via nxlink (press Y in hbmenu):
    nxlink -a <SWITCH_IP> -p /switch/${TARGET}/${TARGET}.nro ${NRO_PATH}

  Or test directly on desktop in Ryujinx / Eden:
    Open ${NRO_PATH} via File -> Load Application from File.

EOF
