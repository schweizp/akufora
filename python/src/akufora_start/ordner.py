# SPDX-License-Identifier: GPL-3.0-or-later
"""Wo die Daten des Benutzers liegen."""

import os
import sys
from pathlib import Path

UMGEBUNGSVARIABLE = "AKUFORA_BENUTZERDATEN"


def benutzerordner() -> Path:
    """Ordner der Benutzerdatenbank.

    Vorrang hat die Umgebungsvariable AKUFORA_BENUTZERDATEN, sonst gilt der uebliche Ort:
    Windows %LOCALAPPDATA%, macOS ~/Library/Application Support, Linux $XDG_DATA_HOME oder
    ~/.local/share, jeweils mit dem Unterordner akufora. Gibt es ihn nicht, aber den Ordner
    raumakustik aus der Zeit vor der Umbenennung, gilt dieser weiter.
    """
    if eigener := os.environ.get(UMGEBUNGSVARIABLE):
        return Path(eigener).expanduser()
    if sys.platform == "win32":
        basis = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local"
    elif sys.platform == "darwin":
        basis = Path.home() / "Library/Application Support"
    else:
        basis = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    ordner, frueher = Path(basis) / "akufora", Path(basis) / "raumakustik"
    return frueher if frueher.is_dir() and not ordner.exists() else ordner
