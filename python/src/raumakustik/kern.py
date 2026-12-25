# SPDX-License-Identifier: GPL-3.0-or-later
"""Zugang zum Rechenkern in C++ (`cpp/`), wenn er gebaut ist.

Ohne ihn rechnet der Python-Prototyp, nur langsamer. Die Ergebnisse sind dieselben, beim Ray Tracing
mit Streuung bis auf das Rauschen, weil die Zufallszahlen andere sind. Die Umgebungsvariable
RAUMAKUSTIK_KERN=python schaltet ihn ab, RAUMAKUSTIK_KERN=cpp verlangt ihn.
"""

import os

_WAHL = os.environ.get("RAUMAKUSTIK_KERN", "")
if _WAHL not in ("", "python", "cpp"):
    raise ValueError("RAUMAKUSTIK_KERN muss python oder cpp sein")

modul = None
if _WAHL != "python":
    try:
        from raumakustik import _kern

        modul = _kern
    except ImportError:
        if _WAHL == "cpp":
            raise
