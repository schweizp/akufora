# SPDX-License-Identifier: GPL-3.0-or-later
"""Start des Fensters mit Startbild.

Ein eigenes Paket, weil schon `import akufora` ueber eine Sekunde dauert: Was hier steht, laedt
hoechstens Qt, damit das Startbild sofort erscheint.
"""

import os
import sys


def starte() -> int:
    """Zeigt das Startbild und oeffnet dahinter das Hauptfenster."""
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")  # VTK zeichnet nicht direkt auf Wayland
    app = bild = None
    if sys.argv[1:2] != ["--selbsttest"]:
        try:
            from akufora_start.programm import Programm
            from akufora_start.startbild import Startbild

            app = Programm(sys.argv)
            bild = Startbild()
            bild.erscheine()
        except ImportError:
            pass  # was fehlt, meldet `akufora.oberflaeche.starte`
    try:
        from akufora.oberflaeche import starte as oeffne

        return oeffne(app, bild)
    finally:  # auch wenn der Start scheitert
        if bild is not None:
            bild.close()
