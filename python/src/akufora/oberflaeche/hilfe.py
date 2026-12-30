# SPDX-License-Identifier: GPL-3.0-or-later
"""Inhalt des Menues Hilfe: Anleitungen im Netz und Angaben zu Programm und Rechner."""

import platform
from pathlib import Path

from PySide6.QtCore import qVersion

from akufora import kern
from akufora.benutzerdatenbank import benutzerordner
from akufora.oberflaeche.sprache import gewaehlte
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import _programmversion

PROGRAMM = "Akufora"
QUELLTEXT = "https://github.com/schweizp/akufora"
DOKUMENTE = f"{QUELLTEXT}/blob/main/docs"


def dokument(name: str) -> str:
    """Adresse einer Anleitung in der Sprache der Oberflaeche."""
    return f"{DOKUMENTE}/{'en/' if gewaehlte() == 'en' else ''}{name}.md"


def fehlerbericht() -> Path:
    """Datei, in der unerwartete Fehler stehen; es gibt sie erst nach dem ersten."""
    return benutzerordner() / "fehlerbericht.txt"


def ueber_text() -> str:
    rechenkern = "C++" if kern.modul else _t("Python (langsam, der schnelle Rechenkern fehlt)")
    return _t(
        "Akufora {programmversion}\nRechenkern: {rechenkern}\nSystem: {platform}, "
        "{machine}\nPython {python_version}, Qt {qversion}\n\nRaumakustik-Simulation für "
        "Veranstaltungssäle. Freie Software unter der GPL-3.0-or-later, ohne "
        "Gewährleistung.\n{quelltext}",
        programmversion=_programmversion(),
        rechenkern=rechenkern,
        platform=platform.platform(),
        machine=platform.machine(),
        python_version=platform.python_version(),
        qversion=qVersion(),
        quelltext=QUELLTEXT,
    )
