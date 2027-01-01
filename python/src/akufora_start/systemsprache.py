# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprache des Betriebssystems, fuer Startbild und Oberflaeche gleich."""

import plistlib
import sys
from pathlib import Path

from PySide6.QtCore import QLocale

KENNUNG = "io.github.schweizp.akufora"  # wie in installation/akufora.spec


def _mac_sprachen(ordner: Path) -> list[str]:
    """Bevorzugte Sprachen aus den Einstellungen von macOS, eine eigene Wahl fuer Akufora zuerst.

    Qt fragt macOS nach den Sprachen des Programms. Fuer ein Programm ohne eigene Sprachordner kann
    dort Englisch stehen, obwohl das System auf Deutsch laeuft.
    """
    for name in (KENNUNG, ".GlobalPreferences"):
        try:
            sprachen = plistlib.loads((ordner / f"{name}.plist").read_bytes())["AppleLanguages"]
        except (OSError, ValueError, KeyError, TypeError, plistlib.InvalidFileException):
            continue
        if isinstance(sprachen, list) and sprachen and all(isinstance(s, str) for s in sprachen):
            return sprachen
    return []


def systemsprache() -> str:
    """ "de" oder "en": Deutsch, wenn es die erste Sprache des Systems ist."""
    sprachen = []
    if sys.platform == "darwin":
        sprachen = _mac_sprachen(Path.home() / "Library/Preferences")
    sprachen = sprachen or QLocale.system().uiLanguages() or ["de"]
    return "de" if sprachen[0].casefold().startswith("de") else "en"
