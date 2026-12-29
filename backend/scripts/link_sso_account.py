#!/usr/bin/env python
#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

"""Vincula a mano una cuenta previa con una identidad del SSO (procedimiento en docs/SSO_VINCULACION.md).

Uso (desde backend/):
  .venv/bin/python scripts/link_sso_account.py --listar
  .venv/bin/python scripts/link_sso_account.py --usuario NOMBRE --sujeto SUB
  .venv/bin/python scripts/link_sso_account.py --usuario NOMBRE --sujeto SUB --aplicar

Sin --aplicar solo comprueba y no escribe nada. No cambia rol, email ni nombre.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlmodel import Session, select  # noqa: E402

from app.models import User  # noqa: E402


class LinkError(ValueError):
    """La vinculación pedida no es segura o no procede."""


def list_unlinked(session: Session) -> list[User]:
    return list(session.exec(select(User).where(User.oidc_subject == None).order_by(User.id)).all())  # noqa: E711


def link_account(session: Session, username: str, subject: str, *, apply: bool = False) -> User:
    subject = subject.strip()
    if not subject:
        raise LinkError("El sujeto está vacío.")
    user = session.exec(select(User).where(User.username == username)).first()
    if user is None:
        raise LinkError("No existe una cuenta con ese nombre de usuario.")
    if user.oidc_subject:
        raise LinkError("La cuenta ya está vinculada a una identidad; este script no la cambia.")
    if not user.is_active:
        raise LinkError("La cuenta está desactivada.")
    if session.exec(select(User).where(User.oidc_subject == subject)).first() is not None:
        raise LinkError("Ese sujeto ya está vinculado a otra cuenta.")
    if apply:
        user.oidc_subject = subject
        user.auth_provider = "authentik"
        session.add(user)
        session.commit()
        session.refresh(user)
    return user


def main() -> int:
    parser = argparse.ArgumentParser(description="Vincula una cuenta previa con una identidad del SSO")
    parser.add_argument("--listar", action="store_true", help="Muestra las cuentas sin vincular")
    parser.add_argument("--usuario", help="Nombre de usuario exacto de la cuenta en la app")
    parser.add_argument("--sujeto", help="Valor exacto del claim 'sub' de esa persona")
    parser.add_argument("--aplicar", action="store_true", help="Escribe el cambio (sin esto solo comprueba)")
    args = parser.parse_args()
    if not args.listar and not (args.usuario and args.sujeto):
        parser.error("indica --listar, o bien --usuario y --sujeto")

    from app.db import engine

    with Session(engine) as session:
        if args.listar:
            for user in list_unlinked(session):
                print(f"{user.id}\t{user.username}\t{user.role.value}\t{'activa' if user.is_active else 'desactivada'}")
            return 0
        try:
            user = link_account(session, args.usuario, args.sujeto, apply=args.aplicar)
        except LinkError as exc:
            print(f"No se vincula: {exc}", file=sys.stderr)
            return 1
        estado = "Vinculada" if args.aplicar else "Comprobación correcta, sin cambios (repite con --aplicar)"
        print(f"{estado}: id={user.id} usuario={user.username} rol={user.role.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
