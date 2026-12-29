# SPDX-License-Identifier: GPL-3.0-or-later
"""Automatische Sicherung ungespeicherter Aenderungen, die einen Absturz uebersteht.

Jedes Fenster sichert unter einer eigenen Kennung im Benutzerordner: `<kennung>.akufora`, eine
gewoehnliche Projektdatei, dazu `<kennung>.json` mit Name und Ort des Originals. Solange das
Programm laeuft, haelt es `<kennung>.lock`; Sicherungen ohne lebenden Besitzer stammen von einem
Absturz.
"""

import contextlib
import json
import os
import threading
import uuid
from dataclasses import dataclass, fields, replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal

from akufora.benutzerdatenbank import _ersetze, benutzerordner
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt

ABSTAND_MS = 120_000  # so oft wird gesichert, wenn sich etwas geaendert hat


def sicherungsordner() -> Path:
    return benutzerordner() / "sicherung"


def _sperre(ordner: Path, kennung: str) -> QLockFile | None:
    """Die Sperre, wenn sie frei ist oder ihr Besitzer nicht mehr lebt."""
    sperre = QLockFile(str(ordner / f"{kennung}.lock"))
    sperre.setStaleLockTime(0)  # auch nach Tagen gilt sie, solange der Besitzer lebt
    return sperre if sperre.tryLock(0) else None


def _loesche(ordner: Path, kennung: str, endungen=(".akufora", ".json", ".neu")):
    for endung in endungen:
        with contextlib.suppress(OSError):
            (ordner / f"{kennung}{endung}").unlink(missing_ok=True)


def dateistand(pfad: str | Path | None) -> int | None:
    try:
        return Path(pfad).stat().st_mtime_ns if pfad else None
    except OSError:
        return None


def kopie(projekt: Projekt) -> Projekt:
    """Eigene Verzeichnisse mit denselben, unveraenderlichen Inhalten; auch die Varianten."""
    werte = {f.name: getattr(projekt, f.name) for f in fields(projekt)}
    eigene = {n: type(w)(w) for n, w in werte.items() if isinstance(w, dict | set)}
    return replace(projekt, **eigene, varianten=[kopie(v) for v in projekt.varianten])


@dataclass(eq=False)
class Fund:
    """Sicherung eines abgestuerzten Programms; gesperrt bis `gib_frei` oder `verwirf`."""

    ordner: Path
    kennung: str
    zeit: datetime
    sperre: QLockFile
    name: str = ""
    pfad: Path | None = None  # Original; None, wenn es keines gab
    dateistand: int | None = None  # des Originals, als das Programm es zuletzt las oder schrieb
    original_neuer: bool = False  # Das Original wurde seither anderswo geaendert

    @property
    def datei(self) -> Path:
        return self.ordner / f"{self.kennung}.akufora"

    def gib_frei(self):
        self.sperre.unlock()

    def verwirf(self):
        _loesche(self.ordner, self.kennung)
        self.gib_frei()


def finde() -> list[Fund]:
    """Sicherungen ohne laufendes Programm, die neueste zuerst."""
    ordner, funde = sicherungsordner(), []
    if not ordner.is_dir():
        return []
    for kennung in sorted({d.stem for d in ordner.iterdir()}):
        sperre = _sperre(ordner, kennung)
        if sperre is None:
            continue
        datei = ordner / f"{kennung}.akufora"
        if not datei.is_file():  # Rest eines Absturzes vor der ersten fertigen Sicherung
            _loesche(ordner, kennung)
            sperre.unlock()
            continue
        fund = Fund(ordner, kennung, datetime.fromtimestamp(datei.stat().st_mtime), sperre)
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            angaben = json.loads((ordner / f"{kennung}.json").read_text(encoding="utf-8"))
            fund.name = str(angaben["name"])
            if angaben["pfad"]:
                fund.pfad = Path(angaben["pfad"])
                fund.dateistand, stand = angaben["dateistand"], dateistand(fund.pfad)
                fund.original_neuer = stand not in (None, fund.dateistand)
        funde.append(fund)
    return sorted(funde, key=lambda f: f.zeit, reverse=True)


class Sicherung(QObject):
    """Sicherung eines Fensters. Geschrieben wird nebenher, das Fenster bleibt bedienbar."""

    gesichert = Signal()
    fehlgeschlagen = Signal(str)

    def __init__(self, eltern: QObject | None = None):
        super().__init__(eltern)
        self._ordner = sicherungsordner()
        self._kennung = uuid.uuid4().hex
        self._sperre: QLockFile | None = None
        self._riegel = threading.Lock()  # schuetzt _lauf und die Dateien
        self._lauf = 0  # wechselt, sobald laufendes Schreiben nicht mehr gilt
        self._arbeit: threading.Thread | None = None

    @property
    def datei(self) -> Path:
        return self._ordner / f"{self._kennung}.akufora"

    def sichere(self, projekt: Projekt, pfad: Path | None, stand: int | None = None) -> bool:
        """Beginnt eine Sicherung; False, wenn noch eine laeuft oder der Ordner nicht geht.

        stand: `dateistand` des Originals, zu dem das Projekt gehoert.
        """
        if self._arbeit is not None and self._arbeit.is_alive():
            return False
        try:
            self._ordner.mkdir(parents=True, exist_ok=True)
        except OSError as fehler:
            self.fehlgeschlagen.emit(fehlertext(fehler))
            return False
        if self._sperre is None:
            self._sperre = _sperre(self._ordner, self._kennung)
            if self._sperre is None:
                self.fehlgeschlagen.emit(_t("{ordner} ist nicht beschreibbar", ordner=self._ordner))
                return False
        angaben = {
            "name": projekt.name,
            "pfad": str(Path(pfad).absolute()) if pfad else "",
            "dateistand": stand,
        }
        self._arbeit = threading.Thread(
            target=self._schreibe, args=(kopie(projekt), angaben, self._kennung, self._lauf)
        )
        self._arbeit.start()
        return True

    def _schreibe(self, projekt: Projekt, angaben: dict, kennung: str, lauf: int):
        neu = self._ordner / f"{kennung}.neu"
        text = json.dumps(angaben, ensure_ascii=False)
        try:
            projekt._schreibe(neu)
            with self._riegel:
                if lauf == self._lauf:
                    os.replace(neu, self._ordner / f"{kennung}.akufora")
                    _ersetze(
                        self._ordner / f"{kennung}.json",
                        lambda ziel: ziel.write_text(text, encoding="utf-8"),
                    )
            with contextlib.suppress(RuntimeError):  # Fenster schon geschlossen
                self.gesichert.emit()
        except Exception as fehler:  # sonst erfuehre niemand davon
            with contextlib.suppress(RuntimeError):  # Fenster schon geschlossen
                self.fehlgeschlagen.emit(fehlertext(fehler))
        finally:
            with contextlib.suppress(OSError):
                neu.unlink(missing_ok=True)

    def warte(self):
        """Bis die laufende Sicherung fertig ist."""
        if self._arbeit is not None:
            self._arbeit.join()

    def uebernimm(self, fund: Fund):
        """Fuehrt eine wiederhergestellte Sicherung weiter; bis zur naechsten bleibt sie liegen."""
        self.loesche()
        self._kennung, self._sperre = fund.kennung, fund.sperre

    def loesche(self):
        """Alles ist gespeichert oder verworfen."""
        with self._riegel:
            self._lauf += 1
            if self._sperre is None:
                return
            _loesche(self._ordner, self._kennung, (".akufora", ".json"))
            self._sperre.unlock()
            self._sperre = None
            self._kennung = uuid.uuid4().hex  # Ein noch laufendes Schreiben behaelt seine Datei
