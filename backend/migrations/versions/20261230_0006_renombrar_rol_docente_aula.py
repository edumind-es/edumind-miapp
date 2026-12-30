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

# revision identifiers, used by Alembic.
revision: str = "20261230_0006"
down_revision: Union[str, None] = "20261025_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# La columna guarda el nombre del miembro del enum (en mayúsculas); se cubre
# también el valor en minúsculas por si alguna fila se escribió así.
_RENOMBRADOS = (
    ("TEACHER_PREMIUM", "DOCENTE_AULA"),
    ("teacher_premium", "docente_aula"),
)


def upgrade() -> None:
    for anterior, nuevo in _RENOMBRADOS:
        op.execute(f"UPDATE \"user\" SET role = '{nuevo}' WHERE role = '{anterior}'")


def downgrade() -> None:
    for anterior, nuevo in _RENOMBRADOS:
        op.execute(f"UPDATE \"user\" SET role = '{anterior}' WHERE role = '{nuevo}'")
