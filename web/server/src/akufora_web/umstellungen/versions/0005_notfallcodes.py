# SPDX-License-Identifier: GPL-3.0-or-later
"""Notfallcodes fuer den zweiten Faktor"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("sitzung", sa.Column("notfall_bis", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "notfallcode",
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column("streuwert", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_notfallcode_benutzer_id")
        ),
        sa.PrimaryKeyConstraint("benutzer_id", "streuwert", name=op.f("pk_notfallcode")),
    )


def downgrade():
    op.drop_table("notfallcode")
    op.drop_column("sitzung", "notfall_bis")
