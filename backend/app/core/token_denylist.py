#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

"""Revocación de sesiones: lista de `jti` anulados hasta que el token caduque.

Con Redis la revocación vale para todos los procesos; sin él se guarda en
memoria del proceso (suficiente para un solo worker y para desarrollo).
Si Redis cae, se reintenta pasado un tiempo y se le envían las revocaciones
que quedaron solo en memoria.
"""

import logging
import threading
import time
from typing import Dict, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# Espera entre intentos de conexión: evita pagar el timeout de Redis en cada petición.
REDIS_RETRY_SECONDS = 30.0


class TokenDenylist:
    def __init__(self) -> None:
        self._memory: Dict[str, float] = {}
        self._pending: set[str] = set()  # jti anotados en memoria que Redis aún no conoce
        self._lock = threading.Lock()
        self._redis = None
        self._next_attempt = 0.0

    def _get_redis(self):
        if self._redis is not None:
            return self._redis
        if not settings.REDIS_URL or time.monotonic() < self._next_attempt:
            return None
        try:
            import redis

            client = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1.0, socket_connect_timeout=1.0)
            client.ping()
            self._flush_pending(client)
            self._redis = client
        except Exception as exc:
            self._redis_failed(exc)
        return self._redis

    def _redis_failed(self, exc: Exception) -> None:
        self._redis = None
        self._next_attempt = time.monotonic() + REDIS_RETRY_SECONDS
        logger.warning(
            "Revocación de tokens en memoria: Redis no disponible (%s); nuevo intento en %.0f s", exc, REDIS_RETRY_SECONDS
        )

    def _flush_pending(self, client) -> None:
        """Envía a Redis lo revocado mientras no estaba disponible."""
        now = time.time()
        with self._lock:
            pending = {jti: self._memory.get(jti, 0.0) for jti in self._pending}
        for jti, expires in pending.items():
            ttl = int(expires - now)
            if ttl > 0:
                client.set(self._key(jti), "1", ex=ttl)
            with self._lock:
                self._pending.discard(jti)

    def _key(self, jti: str) -> str:
        return f"{settings.TOKEN_DENYLIST_REDIS_PREFIX}:{jti}"

    def revoke(self, jti: Optional[str], expires_at: Optional[float]) -> None:
        """Anula el token hasta su caducidad (segundos desde época)."""
        if not jti:
            return
        now = time.time()
        ttl = int((expires_at or now + 3600) - now)
        if ttl <= 0:
            return
        # Siempre en memoria: este proceso no olvida la revocación aunque Redis caiga después.
        with self._lock:
            self._prune_locked(now)
            self._memory[jti] = now + ttl
            self._pending.add(jti)
        client = self._get_redis()
        if client is None:
            return
        try:
            client.set(self._key(jti), "1", ex=ttl)
        except Exception as exc:
            self._redis_failed(exc)
            return
        with self._lock:
            self._pending.discard(jti)

    def is_revoked(self, jti: Optional[str]) -> bool:
        if not jti:
            return False
        with self._lock:
            expires = self._memory.get(jti)
            if expires is not None:
                if expires > time.time():
                    return True
                del self._memory[jti]
                self._pending.discard(jti)
        client = self._get_redis()
        if client is None:
            return False
        try:
            return bool(client.exists(self._key(jti)))
        except Exception as exc:
            self._redis_failed(exc)
            return False

    def _prune_locked(self, now: float) -> None:
        if len(self._memory) < 1000:
            return
        for key in [k for k, exp in self._memory.items() if exp <= now]:
            del self._memory[key]
            self._pending.discard(key)


token_denylist = TokenDenylist()
