#
# Copyright (C) 2024-2026 EDUmind - Los Mundos Edufis
#

"""renombrar el rol teacher_premium a docente_aula

El rol nunca fue un nivel de pago: solo identifica a docentes con gestión de
aula. Se renombra para que el nombre no sugiera un plan comercial.

Revision ID: 20261230_0006
Revises: 20261025_0005
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20261230_0006"
down_revision: Union[str, None] = "20261025_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TIPO_ENUM = "userrole"

# La columna guarda el nombre del miembro del enum (en mayúsculas); se cubre
# también el valor en minúsculas por si alguna fila se escribió así.
_RENOMBRADOS = (
    ("TEACHER_PREMIUM", "DOCENTE_AULA"),
    ("teacher_premium", "docente_aula"),
)


def _etiquetas_enum_postgres(bind) -> set[str]:
    """Etiquetas del tipo enumerado nativo, o conjunto vacío si la columna es texto."""
    if bind.dialect.name != "postgresql":
        return set()
    filas = bind.execute(
        sa.text(
            "SELECT e.enumlabel FROM pg_enum e "
            "JOIN pg_type t ON t.oid = e.enumtypid WHERE t.typname = :tipo"
        ),
        {"tipo": _TIPO_ENUM},
    )
    return {fila[0] for fila in filas}


def _renombrar(pares) -> None:
    bind = op.get_bind()
    etiquetas = _etiquetas_enum_postgres(bind)
    for anterior, nuevo in pares:
        if etiquetas:
            # PostgreSQL con enum nativo: se renombra la etiqueta del tipo, lo que
            # actualiza de una vez todas las filas que la usan.
            if anterior in etiquetas and nuevo not in etiquetas:
                op.execute(f"ALTER TYPE {_TIPO_ENUM} RENAME VALUE '{anterior}' TO '{nuevo}'")
        else:
            # Columna de texto (SQLite o esquema creado desde la migración inicial).
            op.execute(f"UPDATE \"user\" SET role = '{nuevo}' WHERE role = '{anterior}'")


def upgrade() -> None:
    _renombrar(_RENOMBRADOS)


def downgrade() -> None:
    _renombrar(tuple((nuevo, anterior) for anterior, nuevo in _RENOMBRADOS))
