# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop-Oberflaeche mit Qt 6 und VTK, Extra "desktop".

Start: `akufora`, ohne Startbild auch `python -m akufora.oberflaeche`.
"""

import os
import sys


def starte(app=None, startbild=None) -> int:
    """Oeffnet das Hauptfenster, auf Wunsch mit der Projektdatei aus der Befehlszeile.

    app, startbild: Anwendung und Bild, falls es sie schon gibt (`akufora_start`).
    """
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")  # VTK zeichnet nicht direkt auf Wayland
    if sys.argv[1:2] == ["--selbsttest"]:
        os.environ["AKUFORA_SPRACHE"] = "de"  # er vergleicht deutsche Texte
    try:
        from akufora.oberflaeche import sprache

        sprache.stelle_ein()  # vor allen Modulen mit Texten
        from akufora.oberflaeche.fenster import fuehre_aus
    except ImportError as fehler:
        print(
            f"Der Oberfläche fehlt ein Paket ({fehler}): pip install akufora[desktop]",
            file=sys.stderr,
        )
        return 1
    if sys.argv[1:2] == ["--selbsttest"]:
        from akufora.oberflaeche.selbsttest import pruefe

        return pruefe(*sys.argv[2:])
    return fuehre_aus(sys.argv, app, startbild)
