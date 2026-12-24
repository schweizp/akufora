# SPDX-License-Identifier: GPL-3.0-or-later
"""Projekt mit allen Eingaben und Ergebnissen in einer Datei (Pflichtenheft F12).

Die Datei ist ein ZIP-Archiv und enthaelt Kopien aller verwendeten Daten:

    projekt.json         Raum, Materialien, Quellen, Hoerplaetze, Luft, Angaben zu Ergebnissen
    lautsprecher/<n>.h5  je Lautsprecher, siehe `speichere_lautsprecher`
    ergebnisse.h5        je Ergebnis eine Gruppe mit den berechneten Kurven
"""

import hashlib
import inspect
import io
import json
import warnings
import zipfile
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from importlib import metadata
from pathlib import Path
from weakref import WeakKeyDictionary

import h5py
import numpy as np

from raumakustik.benutzerdatenbank import _ersetze
from raumakustik.direktschall import Quelle, kugel, niere
from raumakustik.geometrie import Material, Polygon, Raum, Schwinger
from raumakustik.impulsantwort import Impulsantwort, breitband_impulsantwort
from raumakustik.lautsprecher import Lautsprecher, lade_lautsprecher, speichere_lautsprecher
from raumakustik.luft import Luft
from raumakustik.materialien import eintrag_als_json, eintrag_aus_json
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve

FORMAT = "raumakustik-projekt"
VERSION = 1

_RICHTUNGEN = {"kugel": kugel, "niere": niere}
_VERFAHREN = {
    "energie_zeit_kurve": (energie_zeit_kurve, EnergieZeitKurve),
    "impulsantwort": (breitband_impulsantwort, Impulsantwort),
}
_QUELLENWERTE = (
    "azimut_grad", "elevation_grad", "rollen_grad", "verstaerkung_db", "verzoegerung_s",
)  # fmt: skip

# Dateiinhalt je Lautsprecher: Beim erneuten Speichern bleibt er Byte fuer Byte gleich, sonst
# aenderte jede Umrechnung in Betrag und Phase die letzte Stelle und damit die Pruefsumme.
_boxdateien: WeakKeyDictionary[Lautsprecher, bytes] = WeakKeyDictionary()


@dataclass(frozen=True, eq=False)
class Ergebnis:
    """Berechnete Kurven und womit sie entstanden sind.

    verfahren: "energie_zeit_kurve" oder "impulsantwort"; angaben: alle Parameter der Rechnung,
    auch die nicht gesetzten. punkte: Namen der Hoerplaetze in der Reihenfolge der Daten.
    eingabe: Pruefsumme der Eingaben, siehe `Projekt.ist_aktuell`.
    """

    daten: EnergieZeitKurve | Impulsantwort
    verfahren: str
    angaben: dict
    punkte: tuple[str, ...]
    eingabe: str
    datum: str
    programmversion: str


@dataclass(eq=False)
class Projekt:
    """Raum, benannte Quellen und Hoerplaetze (Ort in m), Luftzustand und Ergebnisse."""

    name: str
    raum: Raum | None = None
    quellen: dict[str, Quelle] = field(default_factory=dict)
    punkte_m: dict[str, Sequence[float]] = field(default_factory=dict)
    luft: Luft = field(default_factory=Luft)
    beschreibung: str = ""
    ergebnisse: dict[str, Ergebnis] = field(default_factory=dict)

    def berechne(self, name: str, verfahren: str = "energie_zeit_kurve", **angaben) -> Ergebnis:
        """Rechnet alle Hoerplaetze und legt das Ergebnis unter dem Namen ab (ersetzt altes).

        angaben: weitere Parameter von `energie_zeit_kurve` bzw. `breitband_impulsantwort`.
        """
        if self.raum is None or not self.quellen or not self.punkte_m:
            raise ValueError("Zum Rechnen braucht das Projekt Raum, Quellen und Hoerplaetze")
        if verfahren not in _VERFAHREN:
            raise ValueError(f"Verfahren '{verfahren}' gibt es nicht: {', '.join(_VERFAHREN)}")
        funktion = _VERFAHREN[verfahren][0]
        aufruf = inspect.signature(funktion).bind(
            list(self.quellen.values()),
            list(self.punkte_m.values()),
            self.raum,
            luft=self.luft,
            **angaben,
        )
        aufruf.apply_defaults()
        parameter = {
            k: list(map(int, w)) if k == "baender" and w is not None else w
            for k, w in aufruf.arguments.items()
            if k not in ("quellen", "punkte_m", "raum", "luft")
        }
        eingabe = self.pruefsumme()
        self.ergebnisse[name] = Ergebnis(
            daten=funktion(*aufruf.args, **aufruf.kwargs),
            verfahren=verfahren,
            angaben=parameter,
            punkte=tuple(self.punkte_m),
            eingabe=eingabe,
            datum=date.today().isoformat(),
            programmversion=_programmversion(),
        )
        return self.ergebnisse[name]

    def ist_aktuell(self, ergebnis: str) -> bool:
        """Ob Raum, Quellen, Hoerplaetze und Luft noch dieselben sind wie bei der Rechnung."""
        return self.ergebnisse[ergebnis].eingabe == self.pruefsumme()

    def pruefsumme(self) -> str:
        """SHA-256 aller Eingaben der Rechnung, einschliesslich ihrer Namen."""
        struktur, boxen = self._eingaben()
        for material in struktur["materialien"]:
            material.pop("eintrag", None)  # Herkunft, ohne Einfluss auf die Rechnung
        summe = hashlib.sha256(json.dumps(struktur, allow_nan=False).encode())
        for inhalt in boxen:
            summe.update(hashlib.sha256(inhalt).digest())
        return summe.hexdigest()

    def importierte_daten(self) -> list[str]:
        """Lautsprecher und importierte Materialien, deren Daten in der Projektdatei stehen."""
        zeilen = []
        for box in (q.lautsprecher for q in self.quellen.values()):
            if box is not None:
                zeilen.append(
                    f"Lautsprecher {box.name} (Hersteller: {box.hersteller or 'unbekannt'}, "
                    f"Lizenz: {box.lizenz or 'unbekannt'})"
                )
        for f in self.raum.flaechen if self.raum else ():
            e = f.material.eintrag
            if e is not None and (e.hersteller or e.originaldatei or e.importdatum):
                zeilen.append(f"Material {e.name} (Hersteller: {e.hersteller or 'unbekannt'})")
        return list(dict.fromkeys(zeilen))

    def exportiere(self, pfad: str | Path):
        """Wie `speichere`, zum Weitergeben: warnt, wenn die Datei importierte Daten enthaelt."""
        self.speichere(pfad)
        if daten := self.importierte_daten():
            warnings.warn(
                "Mit dem Projekt werden diese Daten weitergegeben, bitte die Rechte pruefen: "
                + "; ".join(daten),
                stacklevel=2,
            )

    def speichere(self, pfad: str | Path):
        """Schreibt die Projektdatei; bei einem Fehler bleibt eine vorhandene unversehrt."""
        struktur, boxen = self._eingaben()
        angaben = {}
        puffer = io.BytesIO()
        with h5py.File(puffer, "w") as datei:
            for nr, (name, e) in enumerate(self.ergebnisse.items()):
                angaben[name] = {k: w for k, w in vars(e).items() if k != "daten"}
                angaben[name]["gruppe"] = str(nr)  # Namen duerfen "/" enthalten
                gruppe = datei.create_group(str(nr))
                for feld, wert in vars(e.daten).items():
                    if np.ndim(wert) > 1:
                        wert = np.asarray(wert, dtype=np.float32)
                        gruppe.create_dataset(feld, data=wert, compression="gzip", shuffle=True)
                    else:
                        gruppe[feld] = wert
        kopf = {"format": FORMAT, "version": VERSION, "programmversion": _programmversion()}
        kopf |= {"name": self.name, "beschreibung": self.beschreibung}
        text = json.dumps(
            {**kopf, **struktur, "ergebnisse": angaben},
            ensure_ascii=False,
            allow_nan=False,
            indent=1,
            default=lambda zahl: zahl.item(),  # NumPy-Zahlen in den Angaben
        )

        def schreibe(ziel):
            with zipfile.ZipFile(ziel, "w") as archiv:
                archiv.writestr("projekt.json", text, zipfile.ZIP_DEFLATED)
                for nr, inhalt in enumerate(boxen):
                    archiv.writestr(f"lautsprecher/{nr}.h5", inhalt)
                if angaben:
                    archiv.writestr("ergebnisse.h5", puffer.getvalue())

        _ersetze(Path(pfad), schreibe)

    def _eingaben(self) -> tuple[dict, list[bytes]]:
        """Eingaben als JSON-Struktur und die Dateien der verwendeten Lautsprecher."""
        materialien, flaechen, boxen, quellen = [], [], [], {}
        nummern: dict[int, int] = {}
        for f in self.raum.flaechen if self.raum else ():
            if id(f.material) not in nummern:
                daten = _material_als_json(f.material)
                if daten not in materialien:
                    materialien.append(daten)
                nummern[id(f.material)] = materialien.index(daten)
            flaechen.append(
                {
                    "name": f.name,
                    "material": nummern[id(f.material)],
                    "ecken_m": f.ecken_m.tolist(),
                }
            )
        for name, q in self.quellen.items():
            daten = {"position_m": _zahlen(q.position_m), "pegel_1m_db": _zahlen(q.pegel_1m_db)}
            daten |= {k: float(getattr(q, k)) for k in _QUELLENWERTE}
            daten["invertiert"] = bool(q.invertiert)
            for richtung, funktion in _RICHTUNGEN.items():
                if q.richtcharakteristik is funktion:
                    daten["richtcharakteristik"] = richtung
            box = q.lautsprecher
            if box is not None and q.richtcharakteristik is box.richtcharakteristik:
                inhalt = _boxdatei(box)
                if inhalt not in boxen:
                    boxen.append(inhalt)
                daten["lautsprecher"] = boxen.index(inhalt)
            elif "richtcharakteristik" not in daten:
                raise ValueError(
                    f"Quelle '{name}': eigene Richtcharakteristik laesst sich nicht speichern, "
                    "Quelle mit Lautsprecher.quelle anlegen"
                )
            quellen[name] = daten
        struktur = {
            "luft": {k: float(w) for k, w in asdict(self.luft).items()},
            "materialien": materialien,
            "flaechen": flaechen,
            "quellen": quellen,
            "punkte_m": {name: _zahlen(ort) for name, ort in self.punkte_m.items()},
        }
        return struktur, boxen


def lade_projekt(pfad: str | Path) -> Projekt:
    """Liest eine Projektdatei, siehe `Projekt.speichere`."""
    try:
        with zipfile.ZipFile(pfad) as archiv:
            return _lies_projekt(archiv)
    except (zipfile.BadZipFile, KeyError, IndexError) as fehler:
        raise ValueError(f"{pfad} ist keine oder eine beschaedigte Projektdatei") from fehler


def _lies_projekt(archiv: zipfile.ZipFile) -> Projekt:
    daten = json.loads(archiv.read("projekt.json"))
    if not isinstance(daten, dict) or daten.get("format") != FORMAT:
        raise ValueError(f"{archiv.filename} ist keine Projektdatei von raumakustik")
    if daten["version"] > VERSION:
        raise ValueError(f"Format {daten['version']} ist neuer als dieses Programm ({VERSION})")

    materialien = [_material_aus_json(m) for m in daten["materialien"]]
    flaechen = [
        Polygon(f["ecken_m"], materialien[f["material"]], f["name"]) for f in daten["flaechen"]
    ]
    nummern = {q["lautsprecher"] for q in daten["quellen"].values() if "lautsprecher" in q}
    boxen = {nr: _lies_box(archiv.read(f"lautsprecher/{nr}.h5")) for nr in nummern}
    quellen = {}
    for name, q in daten["quellen"].items():
        if "lautsprecher" in q:
            box = q["lautsprecher"] = boxen[q["lautsprecher"]]
            q["richtcharakteristik"] = box.richtcharakteristik
        else:
            q["richtcharakteristik"] = _RICHTUNGEN[q["richtcharakteristik"]]
        quellen[name] = Quelle(**q)
    ergebnisse = {}
    if daten["ergebnisse"]:
        with h5py.File(io.BytesIO(archiv.read("ergebnisse.h5")), "r") as datei:
            for name, angaben in daten["ergebnisse"].items():
                ergebnisse[name] = _lies_ergebnis(angaben, datei)
    return Projekt(
        name=daten["name"],
        raum=Raum(flaechen) if flaechen else None,
        quellen=quellen,
        punkte_m=daten["punkte_m"],
        luft=Luft(**daten["luft"]),
        beschreibung=daten["beschreibung"],
        ergebnisse=ergebnisse,
    )


def _zahlen(wert) -> float | list[float]:
    return np.asarray(wert, dtype=float).tolist()


def _material_als_json(m: Material) -> dict:
    daten = {"name": m.name}
    daten |= {k: _zahlen(getattr(m, k)) for k in ("absorptionsgrad", "streugrad")}
    if m.schwinger is not None:
        daten["schwinger"] = {k: float(w) for k, w in asdict(m.schwinger).items()}
    if m.eintrag is not None:
        daten["eintrag"] = eintrag_als_json(m.eintrag)
    return daten


def _material_aus_json(daten: dict) -> Material:
    daten = dict(daten)
    for name, lese in (("schwinger", lambda d: Schwinger(**d)), ("eintrag", eintrag_aus_json)):
        if name in daten:
            daten[name] = lese(daten[name])
    return Material(**daten)


def _boxdatei(box: Lautsprecher) -> bytes:
    if box not in _boxdateien:
        puffer = io.BytesIO()
        speichere_lautsprecher(box, puffer)
        _boxdateien[box] = puffer.getvalue()
    return _boxdateien[box]


def _lies_box(inhalt: bytes) -> Lautsprecher:
    box = lade_lautsprecher(io.BytesIO(inhalt))
    _boxdateien[box] = inhalt
    return box


def _lies_ergebnis(angaben: dict, datei: h5py.File) -> Ergebnis:
    angaben = dict(angaben)
    gruppe = datei[angaben.pop("gruppe")]
    werte = {k: d[()] if d.ndim else d[()].item() for k, d in gruppe.items()}
    angaben["punkte"] = tuple(angaben["punkte"])
    return Ergebnis(daten=_VERFAHREN[angaben["verfahren"]][1](**werte), **angaben)


def _programmversion() -> str:
    try:
        return metadata.version("raumakustik")
    except metadata.PackageNotFoundError:
        return ""
