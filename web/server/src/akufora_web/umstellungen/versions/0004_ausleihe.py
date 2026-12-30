# SPDX-License-Identifier: GPL-3.0-or-later
"""Projekte ausleihen und anfragen, Kennung der Datei je Fassung"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "fassung",
        sa.Column("kennung", sa.String(length=36), nullable=False, server_default=""),
    )
    op.create_table(
        "ausleihe",
        sa.Column("projekt_id", sa.String(length=36), nullable=False),
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column("seit", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_ausleihe_benutzer_id")
        ),
        sa.ForeignKeyConstraint(
            ["projekt_id"], ["projekt.id"], name=op.f("fk_ausleihe_projekt_id")
        ),
        sa.PrimaryKeyConstraint("projekt_id", name=op.f("pk_ausleihe")),
    )
    op.create_table(
        "anfrage",
        sa.Column("projekt_id", sa.String(length=36), nullable=False),
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column("nachricht", sa.Text(), nullable=False),
        sa.Column("gestellt", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_anfrage_benutzer_id")
        ),
        sa.ForeignKeyConstraint(["projekt_id"], ["projekt.id"], name=op.f("fk_anfrage_projekt_id")),
        sa.PrimaryKeyConstraint("projekt_id", "benutzer_id", name=op.f("pk_anfrage")),
    )


def downgrade():
    op.drop_table("anfrage")
    op.drop_table("ausleihe")
    op.drop_column("fassung", "kennung")
