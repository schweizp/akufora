# SPDX-License-Identifier: GPL-3.0-or-later
"""Hochgeladene Projektdateien: pruefen und ablegen."""

import json
import re
import shutil
import struct
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path

FORMATE = {"akufora-projekt", "raumakustik-projekt"}
# Grosszuegig: echte Projekte haben unter 1 MB und einige Dutzend Dateien. Ohne Grenzen belegt schon
# eine kleine, boesartige Datei beim Lesen mehr Speicher, als der Container hat
STRUKTUR_MAX_BYTE = 8 * 1024**2
STRUKTUR_MAX_TEILE = 250_000  # Listen und Objekte
VERZEICHNIS_MAX_BYTE = 256 * 1024  # Inhaltsverzeichnis des Archivs, einige tausend Dateien
# Bei bz2 und lzma packt Python alles aus und schneidet erst danach ab
PACKARTEN = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
MODELL_MAX_KNOTEN = 5000  # Akufora schreibt einige Dutzend; Millionen legen jeden Browser lahm
MODELL_MAX_KOPF_BYTE = 2 * 1024**2
MODELL_ERWEITERUNGEN = {"KHR_materials_unlit"}
BILD_MAX_PIXEL = 4096  # je Seite
HERKUNFT_MAX = 200
KENNUNG = re.compile(r"[0-9a-f]{32}")


# Dateien der 3D-Ansicht aus akufora.webansicht; andere Namen gibt der Server nie heraus
ANSICHT_DATEI = re.compile(r"(?:saal|karte)_\d{1,4}\.glb|legende_\d{1,4}\.png|report_\d{1,4}\.pdf")
ANSICHT_MAX_BYTE = 200 * 1024**2  # je Datei, ausgepackt

LESEFEHLER = (  # was beschaedigte oder boesartige Archive ausloesen
    zipfile.BadZipFile,
    LookupError,
    AttributeError,
    struct.error,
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


def _pruefe_archiv(datei: Path):
    """Vor dem Oeffnen: ZipFile liest das ganze Inhaltsverzeichnis in den Speicher."""
    with datei.open("rb") as quelle:
        ende = zipfile._EndRecData(quelle)  # dieselbe Stelle, die auch ZipFile benutzt
    if not ende:
        raise zipfile.BadZipFile
    if ende[zipfile._ECD_SIZE] > VERZEICHNIS_MAX_BYTE:
        raise Abgelehnt("Die Projektdatei ist zu umfangreich.")
    with zipfile.ZipFile(datei) as archiv:
        if any(i.compress_type not in PACKARTEN for i in archiv.infolist()):
            raise zipfile.BadZipFile


def lies_kopf(datei: Path) -> tuple[str, list[str]]:
    """Programmversion und Herkunft (Kennungen frueherer Dateien, die eigene zuletzt).

    Prueft die Datei auf dem Weg dorthin; entpackt nur projekt.json und die nur begrenzt.
    """
    try:
        _pruefe_archiv(datei)
        with zipfile.ZipFile(datei) as archiv, archiv.open("projekt.json") as struktur:
            inhalt = struktur.read(STRUKTUR_MAX_BYTE + 1)
        teile = inhalt.count(b"[") + inhalt.count(b"{")
        if len(inhalt) > STRUKTUR_MAX_BYTE or teile > STRUKTUR_MAX_TEILE:
            raise Abgelehnt("Die Projektdatei ist zu umfangreich.")
        daten = json.loads(inhalt)
        if daten["format"] not in FORMATE:
            raise ValueError
        version, herkunft = daten.get("programmversion"), daten.get("herkunft")
        if not isinstance(herkunft, list) or len(herkunft) > HERKUNFT_MAX:
            herkunft = []
        if not all(isinstance(k, str) and KENNUNG.fullmatch(k) for k in herkunft):
            raise ValueError
    except Abgelehnt:
        raise
    except LESEFEHLER as e:
        raise Abgelehnt("Das ist keine lesbare Akufora-Projektdatei.") from e
    # Erst kuerzen: Zeichenweise saeubern braucht ein Vielfaches an Speicher
    version = version[:40] if isinstance(version, str) else ""
    return "".join(z for z in version if z.isprintable()), herkunft


def _pruefe_modell(archiv: zipfile.ZipFile, name: str):
    """Nur, was Akufora selbst schreibt: keine Verweise nach aussen, begrenzte Zahl von Teilen."""
    with archiv.open(name) as quelle:
        marke, _, _, laenge, art = struct.unpack("<4sIII4s", quelle.read(20))
        if marke != b"glTF" or art != b"JSON" or laenge > MODELL_MAX_KOPF_BYTE:
            raise ValueError
        kopf = json.loads(quelle.read(laenge))
    if len(kopf["nodes"]) > MODELL_MAX_KNOTEN or len(kopf["meshes"]) > MODELL_MAX_KNOTEN:
        raise ValueError
    if any(len(n.get("children", ())) for n in kopf["nodes"]):
        raise ValueError
    if any("uri" in teil for teil in [*kopf.get("buffers", ()), *kopf.get("images", ())]):
        raise ValueError
    if set(kopf.get("extensionsUsed", ())) - MODELL_ERWEITERUNGEN:
        raise ValueError


def _pruefe_bild(archiv: zipfile.ZipFile, name: str):
    with archiv.open(name) as quelle:
        marke, _, breite, hoehe = struct.unpack(">8s8sII", quelle.read(24))
    if marke != b"\x89PNG\r\n\x1a\n" or max(breite, hoehe) > BILD_MAX_PIXEL:
        raise ValueError


def _pruefe_report(archiv: zipfile.ZipFile, name: str):
    with archiv.open(name) as quelle:
        if quelle.read(5) != b"%PDF-":
            raise ValueError


PRUEFER = {".glb": _pruefe_modell, ".png": _pruefe_bild, ".pdf": _pruefe_report}


def lies_ansicht(datei: Path, pruefe: bool = False) -> dict | None:
    """Verzeichnis der 3D-Ansicht; None, wenn die Projektdatei keine hat.

    pruefe: beim Hochladen auch in Modelle und Bilder sehen.
    """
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
        for stand, s in zip(staende, daten["staende"], strict=True):
            if "report" in s:
                stand["report"] = str(s["report"])
        dateien = [s["saal"] for s in staende]
        dateien += [k[f] for s in staende for k in s["karten"] for f in ("modell", "legende")]
        berichte = [s["report"] for s in staende if "report" in s]
        # Reports brauchen ein hoeheres Recht: Nur als solche genannt darf ein PDF darin stehen
        if any(d.endswith(".pdf") for d in dateien) or any(
            not b.endswith(".pdf") for b in berichte
        ):
            raise ValueError
        dateien += berichte
        for name in dateien:
            if not ANSICHT_DATEI.fullmatch(name) or groessen[f"web/{name}"] > ANSICHT_MAX_BYTE:
                raise ValueError
        if pruefe:
            with zipfile.ZipFile(datei) as archiv:
                for name in set(dateien):
                    PRUEFER[name[-4:]](archiv, f"web/{name}")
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
        # Das Verzeichnis wird nicht mehr gebraucht und bliebe sonst je Abruf im Speicher
        archiv.filelist.clear()
        archiv.NameToInfo.clear()
        while rest > 0 and (stueck := quelle.read(256 * 1024)):
            rest -= len(stueck)
            yield stueck


def belegt_byte(ablage: Path) -> int:
    return sum(d.stat().st_size for d in ablage.rglob("*") if d.is_file())


def loesche_projekt(ablage: Path, projekt_id: str):
    shutil.rmtree(ablage / projekt_id, ignore_errors=True)
