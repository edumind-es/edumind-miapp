#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#

from ipaddress import ip_address

from fastapi import Request

from typing import Optional

from app.core.config import settings


# Valor no vacío a propósito: agrupa esas peticiones en un mismo límite en vez de dejarlas sin límite.
UNKNOWN_CLIENT_IP = "unknown"

# Cabeceras que delatan que la petición pasó por un proxy. Solo se mira si están, no su valor.
_FORWARDING_HEADERS = ("X-Forwarded-For", "Forwarded", "X-Forwarded-Host", "X-Forwarded-Proto", "CF-Connecting-IP")


def _normalize_ip(raw_ip: str) -> str:
    if not raw_ip:
        return ""
    ip = raw_ip.strip()
    if ip.startswith("[") and ip.endswith("]"):
        ip = ip[1:-1]
    return ip


def _trusted_forwarded_ip(request: Request) -> str:
    # Solo se aceptan las cabeceras que el proxy fija de forma explícita.
    # Por defecto únicamente X-Real-IP: nginx la sobrescribe siempre con
    # $remote_addr, mientras que CF-Connecting-IP solo es fiable si la pone
    # Cloudflare y el origen está protegido (se habilita por configuración).
    for header_name in settings.TRUSTED_CLIENT_IP_HEADERS:
        header_value = _normalize_ip(request.headers.get(header_name, ""))
        if header_value:
            return header_value
    return ""


def _was_forwarded(request: Request) -> bool:
    return any(request.headers.get(name) for name in _FORWARDING_HEADERS)


def get_client_ip(request: Request) -> str:
    """
    IP del cliente según las cabeceras de TRUSTED_CLIENT_IP_HEADERS, y solo si
    el peer inmediato es un proxy fiable.

    X-Forwarded-For nunca aporta la IP: su primer valor lo escribe el cliente. Si
    la petición llegó reenviada sin cabecera fiable, la IP es desconocida; no se
    toma la del proxy, que es local y daría acceso de red privada.
    """
    peer_ip = _normalize_ip(request.client.host if request.client else "")
    if peer_ip in settings.TRUSTED_PROXIES:
        forwarded_ip = _trusted_forwarded_ip(request)
        if forwarded_ip:
            return forwarded_ip
        if _was_forwarded(request):
            return UNKNOWN_CLIENT_IP
    return peer_ip


def is_private_or_loopback_ip(raw_ip: str) -> bool:
    try:
        parsed = ip_address(_normalize_ip(raw_ip))
        return bool(parsed.is_private or parsed.is_loopback)
    except ValueError:
        return False


def is_vpn_or_local_request(request: Request) -> bool:
    return is_private_or_loopback_ip(get_client_ip(request))


def get_client_ip_for_log(request) -> Optional[str]:
    """IP del cliente ya enmascarada (último octeto o mitad IPv6) para registros persistentes.

    La IP completa solo se usa en memoria (límite de peticiones, allowlist de VPN);
    lo que se escribe en base de datos nunca identifica a la persona por sí solo.
    """
    from app.services.metrics_service import mask_ip_address  # import local: evita un ciclo

    return mask_ip_address(get_client_ip(request))
