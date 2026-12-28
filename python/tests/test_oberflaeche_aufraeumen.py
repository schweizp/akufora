# SPDX-License-Identifier: GPL-3.0-or-later
"""Speicherbereinigung nur im Hauptfaden."""

import gc
import os
import threading

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from akufora.oberflaeche import aufraeumen  # noqa: E402
from akufora.oberflaeche.warten import warte_auf  # noqa: E402


def test_alte_fenster_werden_nur_im_hauptfaden_abgeraeumt():
    """Im Nebenfaden geloeschte Qt-Objekte liessen das Programm spaeter abstuerzen."""
    app = QApplication.instance() or QApplication([])
    aufraeumen.nur_im_hauptfaden()
    assert app.findChild(QTimer, aufraeumen.NAME).isActive()
    faeden = []

    class Alt(QWidget):
        def __init__(self):
            super().__init__()
            self.kreis, self.takt = self, QTimer(self)

        def __del__(self):
            faeden.append(threading.current_thread())

    def arbeite():
        return sum(len([[i] for i in range(3000)]) for _ in range(300))

    gc.collect()
    for _ in range(5):
        Alt()
    warte_auf(None, "Arbeitet", arbeite)
    aufraeumen.raeume_auf()
    gc.collect()
    assert len(faeden) == 5 and set(faeden) == {threading.main_thread()}
