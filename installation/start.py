# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstieg des fertigen Programms (PyInstaller)."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()  # der Rechenprozess startet dieselbe Programmdatei
    from raumakustik.oberflaeche import starte

    sys.exit(starte())
