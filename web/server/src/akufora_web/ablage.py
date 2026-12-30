# SPDX-License-Identifier: GPL-3.0-or-later
"""Hochgeladene Projektdateien: pruefen und ablegen."""

import json
import re
import shutil
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path

FORMATE = {"akufora-projekt", "raumakustik-projekt"}
STRUKTUR_MAX_BYTE = 100 * 1024**2


# Dateien der 3D-Ansicht aus akufora.webansicht; andere Namen gibt der Server nie heraus
ANSICHT_DATEI = re.compile(r"(?:saal|karte)_\d{1,4}\.glb|legende_\d{1,4}\.png")
ANSICHT_MAX_BYTE = 200 * 1024**2  # je Datei, ausgepackt

LESEFEHLER = (  # was beschaedigte oder boesartige Archive ausloesen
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
)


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
    except LESEFEHLER as e:
        raise Abgelehnt("Das ist keine lesbare Akufora-Projektdatei.") from e
    return {k: str(daten.get(k) or "") for k in ("name", "beschreibung", "programmversion")}


def lies_ansicht(datei: Path) -> dict | None:
    """Verzeichnis der 3D-Ansicht; None, wenn die Projektdatei keine hat."""
    try:
        with zipfile.ZipFile(datei) as archiv:
            groessen = {i.filename: i.file_size for i in archiv.infolist()}
            if "web/ansicht.json" not in groessen:
                return None
            with archiv.open("web/ansicht.json") as quelle:
                inhalt = quelle.read(1024**2 + 1)
        if len(inhalt) > 1024**2:
            raise ValueError
        daten = json.loads(inhalt)
        if daten["format"] != "akufora-ansicht" or daten["version"] != 1:
            raise ValueError
        staende = [
            {
                "name": str(s["name"]),
                "saal": str(s["saal"]),
                "karten": [
                    {k: str(karte[k]) for k in ("titel", "text", "modell", "legende")}
                    for karte in s["karten"]
                ],
            }
            for s in daten["staende"]
        ]
        dateien = [s["saal"] for s in staende]
        dateien += [k[f] for s in staende for k in s["karten"] for f in ("modell", "legende")]
        for name in dateien:
            if not ANSICHT_DATEI.fullmatch(name) or groessen[f"web/{name}"] > ANSICHT_MAX_BYTE:
                raise ValueError
    except LESEFEHLER as e:
        raise Abgelehnt("Die 3D-Ansicht in der Datei ist nicht lesbar.") from e
    return {"staende": staende}


def enthaelt(datei: Path, name: str) -> bool:
    with zipfile.ZipFile(datei) as archiv:
        return f"web/{name}" in archiv.namelist()


def stuecke(datei: Path, name: str) -> Iterator[bytes]:
    """Inhalt einer Datei der 3D-Ansicht, ohne sie ganz in den Speicher zu holen."""
    rest = ANSICHT_MAX_BYTE
    with zipfile.ZipFile(datei) as archiv, archiv.open(f"web/{name}") as quelle:
        while rest > 0 and (stueck := quelle.read(1024**2)):
            rest -= len(stueck)
            yield stueck


def belegt_byte(ablage: Path) -> int:
    return sum(d.stat().st_size for d in ablage.rglob("*") if d.is_file())


def loesche_projekt(ablage: Path, projekt_id: str):
    shutil.rmtree(ablage / projekt_id, ignore_errors=True)
