# SPDX-License-Identifier: GPL-3.0-or-later
"""Erste Tabellen"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "benutzer",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("anzeigename", sa.String(length=100), nullable=False),
        sa.Column("passwort", sa.String(length=200), nullable=False),
        sa.Column("verwaltung", sa.Boolean(), nullable=False),
        sa.Column("aktiv", sa.Boolean(), nullable=False),
        sa.Column("erstellt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_benutzer")),
        sa.UniqueConstraint("name", name=op.f("uq_benutzer_name")),
    )
    op.create_table(
        "projekt",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("beschreibung", sa.Text(), nullable=False),
        sa.Column("erstellt", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projekt")),
    )
    op.create_table(
        "fassung",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("projekt_id", sa.String(length=36), nullable=False),
        sa.Column("nummer", sa.Integer(), nullable=False),
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column("hochgeladen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kommentar", sa.Text(), nullable=False),
        sa.Column("dateiname", sa.String(length=200), nullable=False),
        sa.Column("groesse_byte", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("programmversion", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_fassung_benutzer_id")
        ),
        sa.ForeignKeyConstraint(["projekt_id"], ["projekt.id"], name=op.f("fk_fassung_projekt_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fassung")),
        sa.UniqueConstraint("projekt_id", "nummer", name=op.f("uq_fassung_projekt_id")),
    )
    op.create_table(
        "recht",
        sa.Column("projekt_id", sa.String(length=36), nullable=False),
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column(
            "rolle",
            sa.Enum("lesen", "bearbeiten", "besitzen", name="rolle", native_enum=False, length=16),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_recht_benutzer_id")
        ),
        sa.ForeignKeyConstraint(["projekt_id"], ["projekt.id"], name=op.f("fk_recht_projekt_id")),
        sa.PrimaryKeyConstraint("projekt_id", "benutzer_id", name=op.f("pk_recht")),
    )
    op.create_table(
        "sitzung",
        sa.Column("schluessel", sa.String(length=64), nullable=False),
        sa.Column("benutzer_id", sa.Integer(), nullable=False),
        sa.Column("gueltig_bis", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["benutzer_id"], ["benutzer.id"], name=op.f("fk_sitzung_benutzer_id")
        ),
        sa.PrimaryKeyConstraint("schluessel", name=op.f("pk_sitzung")),
    )
    op.create_index(op.f("ix_sitzung_benutzer_id"), "sitzung", ["benutzer_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_sitzung_benutzer_id"), table_name="sitzung")
    op.drop_table("sitzung")
    op.drop_table("recht")
    op.drop_table("fassung")
    op.drop_table("projekt")
    op.drop_table("benutzer")
