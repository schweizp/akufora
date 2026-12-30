# SPDX-License-Identifier: GPL-3.0-or-later
"""Alembic: laeuft nur ueber `datenbank.stelle_um` mit einer offenen Verbindung."""

from alembic import context

from akufora_web.datenbank import Basis

context.configure(
    connection=context.config.attributes["connection"], target_metadata=Basis.metadata
)
with context.begin_transaction():
    context.run_migrations()
