#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
UNIT_SRC="${ROOT_DIR}/deploy/systemd-user/edumind-miapp-background-worker.service"
UNIT_DIR="$HOME/.config/systemd/user"
UNIT_DST="$UNIT_DIR/edumind-miapp-background-worker.service"

if [[ ! -f "$UNIT_SRC" ]]; then
  echo "Unit file not found: $UNIT_SRC" >&2
  exit 1
fi

mkdir -p "$UNIT_DIR"
# El unit del repo lleva el marcador RUTA_APP: se sustituye al instalar.
sed "s#RUTA_APP#${ROOT_DIR}#g" "$UNIT_SRC" > "$UNIT_DST"
systemctl --user daemon-reload
systemctl --user enable --now edumind-miapp-background-worker.service
systemctl --user status edumind-miapp-background-worker.service --no-pager -l

echo "Installed and started user service: edumind-miapp-background-worker.service"
