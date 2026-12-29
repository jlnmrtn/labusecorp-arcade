#!/usr/bin/env bash
set -euo pipefail

#---------------------------------------------------------------------------------
# Push a built Switch .nro over Wi-Fi natively from macOS via Python nxlink
# (zero Docker VM networking issues, zero devkitPro local install needed).
#
# Usage:
#   ./scripts/push_switch_docker.sh <SWITCH_IP> [game_id]
# Example:
#   ./scripts/push_switch_docker.sh 192.168.1.50 contre_signature
#---------------------------------------------------------------------------------

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

SWITCH_IP="${1:-}"
GAME="${2:-contre_signature}"

if [[ -z "${SWITCH_IP}" ]]; then
    echo "Usage: $0 <SWITCH_IP> [game_id]" >&2
    exit 1
fi

NRO_FILE="${REPO_ROOT}/${GAME}.nro"
if [[ ! -f "${NRO_FILE}" ]]; then
    echo "Error: ${NRO_FILE} not found. Build it first with:" >&2
    echo "  ./scripts/build_switch_docker.sh ${GAME}" >&2
    exit 1
fi

python3 "${REPO_ROOT}/tools/nxlink_send.py" "${SWITCH_IP}" "${NRO_FILE}" "${GAME}.nro"
