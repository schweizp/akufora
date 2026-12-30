# SPDX-License-Identifier: GPL-3.0-or-later
"""Benutzerdatenbank: importierte Materialien und Lautsprecher, dauerhaft gespeichert.

Liegt je Benutzer ausserhalb des Programmordners und getrennt von der mitgelieferten Datenbank
(Pflichtenheft, "Umgang mit Herstellerdaten"):

    materialien.json          Format wie die mitgelieferte Datenbank
    lautsprecher/<kennung>.h5 ein Lautsprecher je Datei, siehe `speichere_lautsprecher`
    lautsprecher/verzeichnis.json
                              Angaben aller Lautsprecher, damit die Liste schnell da ist; entsteht
                              bei Bedarf neu
    gehaeuse/<kennung>.h5     Masse und 3D-Modell je Hersteller und Name, siehe `gehaeuse.py`;
                              bleibt erhalten, wenn man die Messdaten loescht
    farbskalen.json           eigene Farbskalen fuer Karten
    einstellungen.json        Standardfarbskala
"""

import json
import os
import re
import sys
import unicodedata
import warnings
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import replace
from datetime import date
from pathlib import Path

from akufora.farbskala import (
    STANDARD,
    VORDEFINIERT,
    Farbskala,
    lade_farbskalen,
    speichere_farbskalen,
)
from akufora.gehaeuse import Gehaeuse, kennung_aus, lade_gehaeuse, speichere_gehaeuse
from akufora.import_lautsprecher_csv import lade_lautsprecher_csv
from akufora.import_sofa import lade_sofa
from akufora.lautsprecher import (
    Lautsprecher,
    lade_lautsprecher,
    lies_angaben,
    speichere_lautsprecher,
)
from akufora.materialien import (
    Eintrag,
    Materialdatenbank,
    lade_materialien,
    lade_materialien_csv,
)

UMGEBUNGSVARIABLE = "AKUFORA_BENUTZERDATEN"
VERZEICHNIS = "verzeichnis.json"
_LESER = {".sofa": lade_sofa, ".csv": lade_lautsprecher_csv, ".h5": lade_lautsprecher}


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


class Vorhanden(ValueError):
    """Den Eintrag gibt es schon; ersetzen=True ueberschreibt ihn."""


# Ordner -> Dateiname -> (Aenderungszeit und Groesse, Angaben)
_verzeichnisse: dict[Path, dict[str, tuple[tuple[int, int], dict]]] = {}


class Benutzerdatenbank:
    """Importierte Daten eines Benutzers; der Ordner entsteht beim ersten Import."""

    def __init__(self, ordner: str | Path | None = None):
        self.ordner = benutzerordner() if ordner is None else Path(ordner)
        self._materialdatei = self.ordner / "materialien.json"
        self._farbdatei = self.ordner / "farbskalen.json"
        self._einstellungen = self.ordner / "einstellungen.json"

    # Materialien

    def materialien(self) -> Materialdatenbank:
        """Nur die eigenen Materialien."""
        if not self._materialdatei.exists():
            return Materialdatenbank([])
        return lade_materialien(self._materialdatei)

    def alle_materialien(self) -> Materialdatenbank:
        """Mitgelieferte und eigene Materialien; bei gleicher Kennung gilt das eigene."""
        return Materialdatenbank(list({**lade_materialien(), **self.materialien()}.values()))

    def importiere_materialien(self, pfad: str | Path, ersetzen: bool = False) -> list[str]:
        """Uebernimmt alle Materialien einer Datei (CSV oder JSON), liefert ihre Kennungen.

        Vorhandene Kennungen, auch mitgelieferte, werden nur mit ersetzen=True ueberschrieben. Bei
        einem Fehler bleibt die Datenbank unveraendert.
        """
        pfad = Path(pfad)
        leser = {".csv": lade_materialien_csv, ".json": lade_materialien}.get(pfad.suffix.lower())
        if leser is None:
            raise ValueError(f"{pfad.name}: Materialien nur als .csv oder .json")
        neu = leser(pfad)
        vorhanden = sorted(neu.keys() & self.alle_materialien().keys())
        if vorhanden and not ersetzen:
            raise Vorhanden(
                f"{len(vorhanden)} Kennungen gibt es schon ({', '.join(vorhanden[:5])})"
            )
        self.ergaenze_materialien(neu, pfad.name, ersetzen=True)
        return list(neu)

    def ergaenze_materialien(
        self, eintraege: Mapping[str, Eintrag], originaldatei: str, ersetzen: bool = False
    ) -> tuple[list[str], list[str]]:
        """Nimmt Materialien auf; Kennungen der aufgenommenen und der ausgelassenen.

        Vorhandene Kennungen, auch mitgelieferte, bleiben ohne ersetzen=True, wie sie sind.
        """
        vorhanden = [] if ersetzen else sorted(eintraege.keys() & self.alle_materialien().keys())
        neu = {
            k: replace(
                e,
                originaldatei=e.originaldatei or originaldatei,
                importdatum=e.importdatum or date.today().isoformat(),
            )
            for k, e in eintraege.items()
            if k not in vorhanden
        }
        if neu:
            self._schreibe_materialien({**self.materialien(), **neu})
        return list(neu), vorhanden

    def entferne_material(self, *kennungen: str):
        eigene = dict(self.materialien())
        for kennung in kennungen:
            del eigene[kennung]
        self._schreibe_materialien(eigene)

    def _schreibe_materialien(self, eintraege: dict):
        daten = Materialdatenbank(list(eintraege.values()))
        _ersetze(self._materialdatei, daten.speichere)

    # Lautsprecher

    def lautsprecher(self) -> dict[str, dict]:
        """Kennung -> Angaben (Name, Hersteller, Bereich, ...), ohne die Messdaten zu laden."""
        ordner = self.ordner / "lautsprecher"
        bekannt = _verzeichnisse.get(ordner) or _lies_verzeichnis(ordner / VERZEICHNIS)
        neu, ergebnis = {}, {}
        for name, stand in sorted(_dateistaende(ordner).items()):
            if name in bekannt and bekannt[name][0] == stand:
                neu[name] = bekannt[name]
            else:
                try:
                    neu[name] = stand, lies_angaben(ordner / name)
                except (OSError, ValueError, KeyError) as fehler:
                    warnings.warn(f"{name} ist nicht lesbar: {fehler}", stacklevel=2)
                    continue
            ergebnis[Path(name).stem] = dict(neu[name][1])
        if neu != bekannt:
            with suppress(OSError):  # ohne Verzeichnis dauert nur das naechste Lesen laenger
                _ersetze(
                    ordner / VERZEICHNIS,
                    lambda datei: datei.write_text(
                        json.dumps(neu, ensure_ascii=False), encoding="utf-8"
                    ),
                )
        _verzeichnisse[ordner] = neu
        return ergebnis

    def lade_lautsprecher(self, kennung: str) -> Lautsprecher:
        pfad = self._lautsprecherdatei(kennung)
        if not pfad.exists():
            raise KeyError(kennung)
        return lade_lautsprecher(pfad)

    def importiere_lautsprecher(
        self,
        pfad: str | Path,
        kennung: str | None = None,
        ersetzen: bool = False,
        name: str | None = None,
        hersteller: str | None = None,
        **angaben,
    ) -> str:
        """Uebernimmt einen Lautsprecher (SOFA, CSV oder das eigene HDF5), liefert die Kennung.

        kennung: ohne Angabe aus Hersteller und Name. name, hersteller: ersetzen die Angaben
        der Datei, in SOFA-Dateien fehlen sie oft. angaben: weitere Angaben fuer `lade_sofa`, etwa
        messung oder positionen.
        """
        pfad = Path(pfad)
        leser = _LESER.get(pfad.suffix.lower())
        if leser is None:
            raise ValueError(f"{pfad.name}: Lautsprecher nur als .sofa, .csv oder .h5")
        box = leser(pfad, **angaben)
        box = replace(box, name=name or box.name, hersteller=hersteller or box.hersteller)
        if not box.hersteller:
            warnings.warn(f"{pfad.name} nennt keinen Hersteller, bitte angeben", stacklevel=2)
        kennung = kennung or kennung_fuer(box)
        self.nimm_lautsprecher(box, kennung, ersetzen)
        return kennung

    def nimm_lautsprecher(self, box: Lautsprecher, kennung: str, ersetzen: bool = False):
        ziel = self._lautsprecherdatei(kennung)
        if ziel.exists() and not ersetzen:
            raise Vorhanden(f"Lautsprecher „{kennung}“ gibt es schon")
        _ersetze(ziel, lambda datei: speichere_lautsprecher(box, datei))

    def entferne_lautsprecher(self, *kennungen: str):
        for kennung in kennungen:
            pfad = self._lautsprecherdatei(kennung)
            if not pfad.exists():
                raise KeyError(kennung)
            pfad.unlink()

    # Gehaeuse

    def gehaeuse(self, kennung: str) -> Gehaeuse | None:
        """Masse und 3D-Modell zu einer `gehaeusekennung`, None ohne Eintrag."""
        pfad = self._gehaeusedatei(kennung)
        if not pfad.exists():
            return None
        try:
            return lade_gehaeuse(pfad)
        except (OSError, ValueError, KeyError) as fehler:  # nur Darstellung, kein Grund zum Abbruch
            warnings.warn(f"{pfad.name} ist nicht lesbar: {fehler}", stacklevel=2)
            return None

    def gehaeusekennungen(self) -> set[str]:
        return {d.stem for d in (self.ordner / "gehaeuse").glob("*.h5")}

    def setze_gehaeuse(self, kennung: str, gehaeuse: Gehaeuse | None):
        """Ersetzt den Eintrag, None loescht ihn. Geoeffnete Projekte behalten ihre Kopie."""
        pfad = self._gehaeusedatei(kennung)
        if gehaeuse is None:
            pfad.unlink(missing_ok=True)
        else:
            _ersetze(pfad, lambda datei: speichere_gehaeuse(gehaeuse, datei))

    # Farbskalen

    def farbskalen(self) -> dict[str, Farbskala]:
        """Eigene Farbskalen nach Namen."""
        return lade_farbskalen(self._farbdatei) if self._farbdatei.exists() else {}

    def speichere_farbskala(self, skala: Farbskala, ersetzen: bool = False):
        eigene = self.farbskalen()
        if skala.name in eigene and not ersetzen:
            raise Vorhanden(f"Farbskala „{skala.name}“ gibt es schon")
        eigene[skala.name] = skala
        _ersetze(self._farbdatei, lambda datei: speichere_farbskalen(eigene, datei))

    def entferne_farbskala(self, name: str):
        """Loescht eine eigene Farbskala; war sie der Standard, gilt wieder `farbskala.STANDARD`."""
        eigene = self.farbskalen()
        del eigene[name]
        if self.standardfarbskala == name:
            self.standardfarbskala = STANDARD
        _ersetze(self._farbdatei, lambda datei: speichere_farbskalen(eigene, datei))

    @property
    def standardfarbskala(self) -> str:
        """Name der Farbskala fuer neue Projekte, vordefiniert oder eigen."""
        if not self._einstellungen.exists():
            return STANDARD
        return json.loads(self._einstellungen.read_text(encoding="utf-8"))["farbskala"]

    @standardfarbskala.setter
    def standardfarbskala(self, name: str):
        if name not in VORDEFINIERT and name not in self.farbskalen():
            raise ValueError(f"Farbskala '{name}' gibt es nicht")
        text = json.dumps({"farbskala": name}, ensure_ascii=False) + "\n"
        _ersetze(self._einstellungen, lambda datei: datei.write_text(text, encoding="utf-8"))

    def _gehaeusedatei(self, kennung: str) -> Path:
        return self.ordner / "gehaeuse" / self._lautsprecherdatei(kennung).name

    def _lautsprecherdatei(self, kennung: str) -> Path:
        # Die Kennung wird zum Dateinamen: nichts zulassen, was aus dem Ordner herausfuehrt
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", kennung):
            raise ValueError(f"Kennung '{kennung}': nur a-z, 0-9 und Bindestriche dazwischen")
        return self.ordner / "lautsprecher" / f"{kennung}.h5"


def _dateistaende(ordner: Path) -> dict[str, tuple[int, int]]:
    """Name -> Aenderungszeit in ns und Groesse je Lautsprecherdatei."""
    if not ordner.is_dir():
        return {}
    with os.scandir(ordner) as dateien:
        return {
            d.name: (d.stat().st_mtime_ns, d.stat().st_size)
            for d in dateien
            if d.name.endswith(".h5")
        }


def _lies_verzeichnis(pfad: Path) -> dict[str, tuple[tuple[int, int], dict]]:
    """Leer, wenn es fehlt oder beschaedigt ist; dann werden die Angaben neu gelesen."""
    try:
        return {
            name: (tuple(stand), {**angaben, "bereich_hz": tuple(angaben["bereich_hz"])})
            for name, (stand, angaben) in json.loads(pfad.read_text(encoding="utf-8")).items()
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def kennung_fuer(box: Lautsprecher) -> str:
    """Kennung aus Hersteller und Name, der Hersteller nur einmal."""
    kennung = kennung_aus(box.hersteller, box.name)
    return kennung or _kennung("")  # meldet, dass der Name fehlt


def _kennung(text: str) -> str:
    text = text.casefold()
    for umlaut, ersatz in (("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        text = text.replace(umlaut, ersatz)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:80].strip("-")
    if not text:
        raise ValueError("Aus dem Namen lässt sich keine Kennung bilden, kennung angeben")
    return text


def _ersetze(ziel: Path, schreibe):
    """Schreibt erst daneben: Ein Abbruch laesst die alte Datei unversehrt."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    vorlaeufig = ziel.with_name(ziel.name + ".neu")
    try:
        schreibe(vorlaeufig)
        os.replace(vorlaeufig, ziel)
    finally:
        vorlaeufig.unlink(missing_ok=True)
