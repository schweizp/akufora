# SPDX-License-Identifier: GPL-3.0-or-later
"""Zweiter Faktor und das Recht, Projekte anzulegen"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "benutzer",
        sa.Column("anlegen", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("benutzer", sa.Column("totp", sa.String(length=32), nullable=True))
    op.add_column(
        "benutzer",
        sa.Column("totp_zuletzt", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.execute(sa.text("UPDATE benutzer SET anlegen = true"))  # bisher durften es alle


def downgrade():
    for spalte in ("totp_zuletzt", "totp", "anlegen"):
        op.drop_column("benutzer", spalte)
