#!/usr/bin/env bash
set -euo pipefail

UNIT_SRC="/var/www/edumind_miapp/deploy/systemd/edumind-miapp-background-worker@.service"
UNIT_DST="/etc/systemd/system/edumind-miapp-background-worker@.service"
INSTANCE="${1:-1}"
# El unit del repo lleva el marcador USUARIO_SERVICIO: se sustituye al instalar.
USUARIO_SERVICIO="${USUARIO_SERVICIO:?Define USUARIO_SERVICIO con el usuario del sistema que ejecuta la app}"

if [[ ! -f "$UNIT_SRC" ]]; then
  echo "Unit file not found: $UNIT_SRC" >&2
  exit 1
fi

if [[ "$EUID" -ne 0 ]]; then
  echo "Run as root (or with sudo)." >&2
  exit 1
fi

sed "s/^User=USUARIO_SERVICIO$/User=${USUARIO_SERVICIO}/" "$UNIT_SRC" > "$UNIT_DST"
systemctl daemon-reload
systemctl enable --now "edumind-miapp-background-worker@${INSTANCE}.service"
systemctl status "edumind-miapp-background-worker@${INSTANCE}.service" --no-pager -l

echo "Installed and started edumind-miapp-background-worker@${INSTANCE}.service"
