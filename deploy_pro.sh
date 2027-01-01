#!/usr/bin/env bash
# Copyright (C) 2024-2025 EDUmind
# Deployment Script for miapp.edumind.es

set -euo pipefail

ROOT_DIR="/var/www/edumind_miapp"
ACTIVATE_PUBLIC=0
# El script que abre el sitio en nginx depende de cada servidor y no está en el repositorio.
CUTOVER_ACTIVATE_SCRIPT="${CUTOVER_ACTIVATE_SCRIPT:-}"

if [[ "${1:-}" == "--activate-public" ]]; then
    ACTIVATE_PUBLIC=1
elif [[ $# -gt 0 ]]; then
    echo "Uso: $0 [--activate-public]" >&2
    exit 1
fi

# Se comprueba antes de desplegar para no quedarse a medias.
if [[ "${ACTIVATE_PUBLIC}" -eq 1 && ! -x "${CUTOVER_ACTIVATE_SCRIPT}" ]]; then
    echo "ERROR: define CUTOVER_ACTIVATE_SCRIPT con la ruta de tu script de apertura" >&2
    exit 1
fi

"${ROOT_DIR}/deploy.sh"

if [[ "${ACTIVATE_PUBLIC}" -eq 1 ]]; then
    echo "[cutover] Activando edge publico..."
    "${CUTOVER_ACTIVATE_SCRIPT}"
    "${ROOT_DIR}/scripts/post_deploy_smoke.sh" --public-mode live
else
    echo "[cutover] Edge publico permanece en mantenimiento controlado."
    echo "[cutover] Para abrirlo cuando proceda: ./deploy_pro.sh --activate-public"
fi

echo "[SUCCESS] Deployed successfully to https://miapp.edumind.es"
