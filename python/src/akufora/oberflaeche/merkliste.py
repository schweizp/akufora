# SPDX-License-Identifier: GPL-3.0-or-later
"""Was sich das Fenster ueber den Neustart merkt: zuletzt geoeffnete Projekte, Aufteilung,
Einstellungen.

Nichts davon ist wichtig genug fuer eine Fehlermeldung: Geht das Lesen oder Schreiben nicht, faengt
die Liste leer an.
"""

import contextlib
import json
import os
import threading
import time
from pathlib import Path

from akufora.benutzerdatenbank import _ersetze, benutzerordner

HOECHSTENS = 8
GEMERKT = 24  # mehr als gezeigt: Was gerade fehlt, soll nichts anderes verdraengen
WARTEZEIT_S = 0.5  # ein Netzlaufwerk, das nicht antwortet, darf den Start nicht aufhalten


def _lies() -> dict:
    with contextlib.suppress(OSError, ValueError):
        werte = json.loads((benutzerordner() / "fenster.json").read_text(encoding="utf-8"))
        if isinstance(werte, dict):
            return werte
    return {}


def _schreibe(**neu):
    text = json.dumps(_lies() | neu, ensure_ascii=False, indent=1) + "\n"
    with contextlib.suppress(OSError):
        _ersetze(
            benutzerordner() / "fenster.json", lambda ziel: ziel.write_text(text, encoding="utf-8")
        )


def zuletzt() -> list[Path]:
    """Zuletzt geoeffnete oder gespeicherte Projektdateien, die neueste zuerst.

    Ohne solche, die es nicht gibt. Gemerkt bleiben sie: Der USB-Stick kann wieder kommen.
    """
    return _vorhandene(_gemerkte())[:HOECHSTENS]


def _vorhandene(pfade: list[Path]) -> list[Path]:
    gefunden: set[Path] = set()

    def pruefe(pfad: Path):
        with contextlib.suppress(OSError, ValueError):
            if pfad.is_file():
                gefunden.add(pfad)

    faeden = [threading.Thread(target=pruefe, args=(p,), daemon=True) for p in pfade]
    ende = time.monotonic() + WARTEZEIT_S
    for faden in faeden:
        faden.start()
    for faden in faeden:
        faden.join(max(0.0, ende - time.monotonic()))
    fertig = gefunden.copy()
    return [p for p in pfade if p in fertig]


def _gemerkte() -> list[Path]:
    liste = _lies().get("zuletzt", [])
    return [Path(p) for p in liste if isinstance(p, str)] if isinstance(liste, list) else []


def _ohne(pfad: Path) -> list[Path]:
    # normcase: Unter Windows unterscheiden sich Pfade nicht durch Gross- und Kleinschreibung
    return [p for p in _gemerkte() if os.path.normcase(p) != os.path.normcase(pfad)]


def merke(pfad: str | Path):
    pfad = Path(pfad).absolute()
    _schreibe(zuletzt=[str(p) for p in [pfad, *_ohne(pfad)][:GEMERKT]])


def vergiss(pfad: str | Path | None = None):
    """Nimmt eine Datei aus der Liste, ohne Angabe alle."""
    _schreibe(zuletzt=[str(p) for p in _ohne(Path(pfad).absolute())] if pfad else [])


def bauraster() -> tuple[bool, float] | None:
    """Ob das Bearbeitungsraster beim Bauen an ist und seine Weite in m."""
    with contextlib.suppress(KeyError, TypeError, ValueError):
        an, weite = _lies()["bauraster"]
        return bool(an), float(weite)
    return None


def merke_bauraster(an: bool, weite_m: float):
    _schreibe(bauraster=[an, weite_m])


def einstellungen() -> dict:
    """Was der Nutzer unter Einstellungen gewaehlt hat, siehe `einstellungen.MOEGLICH`."""
    werte = _lies().get("einstellungen", {})
    return werte if isinstance(werte, dict) else {}


def merke_einstellungen(neu: dict):
    _schreibe(einstellungen=einstellungen() | neu)


def aufteilung() -> tuple[bytes, bytes] | None:
    """Lage des Fensters und Aufteilung seiner Bereiche."""
    with contextlib.suppress(KeyError, TypeError, ValueError):
        werte = _lies()
        return bytes.fromhex(werte["lage"]), bytes.fromhex(werte["bereiche"])
    return None


def merke_aufteilung(lage: bytes, bereiche: bytes):
    _schreibe(lage=lage.hex(), bereiche=bereiche.hex())


def plattform() -> tuple[str, str]:
    """Adresse der Web-Plattform und Anmeldename von zuletzt."""
    werte = _lies().get("plattform")
    if isinstance(werte, list) and len(werte) == 2 and all(isinstance(w, str) for w in werte):
        return werte[0], werte[1]
    return "", ""


def merke_plattform(adresse: str, name: str):
    _schreibe(plattform=[adresse, name])
