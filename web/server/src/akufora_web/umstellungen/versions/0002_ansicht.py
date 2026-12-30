# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht je Fassung"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "fassung",
        sa.Column("ansicht", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("fassung", "ansicht")
