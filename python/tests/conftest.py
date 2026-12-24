# SPDX-License-Identifier: GPL-3.0-or-later
import pytest


@pytest.fixture(autouse=True)
def eigener_benutzerordner(monkeypatch, tmp_path):
    """Tests lesen und schreiben nie im echten Benutzerordner."""
    monkeypatch.setenv("RAUMAKUSTIK_BENUTZERDATEN", str(tmp_path / "benutzerdaten"))
