# SPDX-License-Identifier: GPL-3.0-or-later
"""Inhalt des Menues Hilfe: Anleitungen im Netz und Angaben zu Programm und Rechner."""

import platform
from pathlib import Path

from PySide6.QtCore import qVersion

from akufora import kern
from akufora.benutzerdatenbank import benutzerordner
from akufora.projekt import _programmversion

PROGRAMM = "Akufora"
QUELLTEXT = "https://github.com/schweizp/akufora"
ANLEITUNG = f"{QUELLTEXT}/blob/main/docs/oberflaeche.md"
PRAXISTEST = f"{QUELLTEXT}/blob/main/docs/praxistest.md"


def fehlerbericht() -> Path:
    """Datei, in der unerwartete Fehler stehen; es gibt sie erst nach dem ersten."""
    return benutzerordner() / "fehlerbericht.txt"


def ueber_text() -> str:
    rechenkern = "C++" if kern.modul else "Python (langsam, der schnelle Rechenkern fehlt)"
    return (
        f"Akufora {_programmversion()}\n"
        f"Rechenkern: {rechenkern}\n"
        f"System: {platform.platform()}, {platform.machine()}\n"
        f"Python {platform.python_version()}, Qt {qVersion()}\n\n"
        "Raumakustik-Simulation für Veranstaltungssäle. Freie Software unter der "
        f"GPL-3.0-or-later, ohne Gewährleistung.\n{QUELLTEXT}"
    )
