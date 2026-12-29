#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

from uuid import uuid4

import pytest
from sqlmodel import Session, select

from app.db import engine
from app.models import User, UserRole
from scripts.link_sso_account import LinkError, link_account, list_unlinked


def _crear(**extra) -> str:
    username = f"vin_{uuid4().hex[:8]}"
    with Session(engine) as session:
        session.add(User(username=username, email=f"{username}@example.com", role=UserRole.ADMIN, hashed_password="x", **extra))
        session.commit()
    return username


def _sujeto_de(username: str) -> str | None:
    with Session(engine) as session:
        return session.exec(select(User).where(User.username == username)).one().oidc_subject


def test_sin_aplicar_no_escribe_y_con_aplicar_vincula(client):
    username = _crear()
    with Session(engine) as session:
        assert username in {user.username for user in list_unlinked(session)}
        link_account(session, username, f"sub-{username}")
    assert _sujeto_de(username) is None
    with Session(engine) as session:
        user = link_account(session, username, f" sub-{username} ", apply=True)
        assert user.role == UserRole.ADMIN and user.auth_provider == "authentik"
    assert _sujeto_de(username) == f"sub-{username}"


def test_rechaza_casos_inseguros(client):
    vinculada = _crear(oidc_subject=f"sub-{uuid4().hex}")
    inactiva = _crear(is_active=False)
    libre = _crear()
    casos = [(vinculada, "nuevo"), (inactiva, "nuevo"), (libre, _sujeto_de(vinculada)), (libre, "  "), ("no-existe", "nuevo")]
    for username, sujeto in casos:
        with Session(engine) as session, pytest.raises(LinkError):
            link_account(session, username, sujeto, apply=True)
    assert _sujeto_de(libre) is None
