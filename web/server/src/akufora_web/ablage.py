# SPDX-License-Identifier: GPL-3.0-or-later
"""Hochgeladene Projektdateien: pruefen und ablegen."""

import json
import shutil
import zipfile
import zlib
from pathlib import Path

FORMATE = {"akufora-projekt", "raumakustik-projekt"}
STRUKTUR_MAX_BYTE = 100 * 1024**2


class Abgelehnt(ValueError):
    """Die Datei ist kein Akufora-Projekt; der Text ist fuer Anwender."""


def pfad(ablage: Path, projekt_id: str, fassung_id: str) -> Path:
    """Nur Kennungen der Datenbank, nie Namen vom Benutzer."""
    return ablage / projekt_id / f"{fassung_id}.akufora"


def lies_kopf(datei: Path) -> dict:
    """Name, Beschreibung und Programmversion; entpackt nur projekt.json und die nur begrenzt."""
    try:
        with zipfile.ZipFile(datei) as archiv, archiv.open("projekt.json") as struktur:
            inhalt = struktur.read(STRUKTUR_MAX_BYTE + 1)
        if len(inhalt) > STRUKTUR_MAX_BYTE:
            raise Abgelehnt("Die Projektdatei ist zu umfangreich.")
        daten = json.loads(inhalt)
        if daten["format"] not in FORMATE:
            raise ValueError
    except Abgelehnt:
        raise
    except (
        zipfile.BadZipFile,
        KeyError,
        ValueError,
        TypeError,
        RuntimeError,
        NotImplementedError,
        RecursionError,
        EOFError,
        OSError,
        zlib.error,
    ) as e:
        raise Abgelehnt("Das ist keine lesbare Akufora-Projektdatei.") from e
    return {k: str(daten.get(k) or "") for k in ("name", "beschreibung", "programmversion")}


def belegt_byte(ablage: Path) -> int:
    return sum(d.stat().st_size for d in ablage.rglob("*") if d.is_file())


def loesche_projekt(ablage: Path, projekt_id: str):
    shutil.rmtree(ablage / projekt_id, ignore_errors=True)
