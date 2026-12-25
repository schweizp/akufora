# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop-Oberflaeche mit Qt 6 und VTK, Extra "desktop".

Start: `raumakustik` oder `python -m raumakustik.oberflaeche`.
"""

import sys


def starte() -> int:
    """Oeffnet das Hauptfenster, auf Wunsch mit der Projektdatei aus der Befehlszeile."""
    try:
        from raumakustik.oberflaeche.fenster import fuehre_aus
    except ImportError as fehler:
        print(
            f"Der Oberflaeche fehlt ein Paket ({fehler}): pip install raumakustik[desktop]",
            file=sys.stderr,
        )
        return 1
    return fuehre_aus(sys.argv)
