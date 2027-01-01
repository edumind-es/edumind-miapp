"""Resolución de IP de cliente: solo cabeceras que fija el proxy."""

from types import SimpleNamespace

from app.core import security
from app.core.config import settings


def _request(peer: str, headers: dict) -> SimpleNamespace:
    return SimpleNamespace(client=SimpleNamespace(host=peer), headers=headers)


def test_cf_connecting_ip_se_ignora_por_defecto():
    req = _request("127.0.0.1", {"CF-Connecting-IP": "10.0.0.5", "X-Real-IP": "8.8.8.8"})
    assert security.get_client_ip(req) == "8.8.8.8"
    assert security.is_vpn_or_local_request(req) is False


def test_x_real_ip_solo_desde_proxy_fiable():
    req = _request("203.0.113.9", {"X-Real-IP": "10.0.0.5"})
    assert security.get_client_ip(req) == "203.0.113.9"


def test_cabecera_configurable(monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_CLIENT_IP_HEADERS", ["CF-Connecting-IP", "X-Real-IP"])
    req = _request("127.0.0.1", {"CF-Connecting-IP": "198.51.100.4", "X-Real-IP": "8.8.8.8"})
    assert security.get_client_ip(req) == "198.51.100.4"


def test_x_forwarded_for_nunca_aporta_la_ip():
    req = _request("127.0.0.1", {"X-Forwarded-For": "10.0.0.5, 8.8.8.8"})
    assert security.get_client_ip(req) == security.UNKNOWN_CLIENT_IP
    assert security.is_vpn_or_local_request(req) is False


def test_reenvio_sin_cabecera_fiable_no_pasa_por_local():
    for cabecera in ("X-Forwarded-For", "Forwarded", "X-Forwarded-Host", "X-Forwarded-Proto", "CF-Connecting-IP"):
        req = _request("127.0.0.1", {cabecera: "127.0.0.1"})
        assert security.is_vpn_or_local_request(req) is False, cabecera


def test_x_real_ip_prevalece_y_la_peticion_local_directa_sigue_valiendo():
    req = _request("127.0.0.1", {"X-Forwarded-For": "10.0.0.5", "X-Real-IP": "8.8.8.8"})
    assert security.get_client_ip(req) == "8.8.8.8"
    assert security.is_vpn_or_local_request(_request("127.0.0.1", {})) is True
