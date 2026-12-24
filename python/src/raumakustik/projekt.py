# SPDX-License-Identifier: GPL-3.0-or-later
"""Projekt mit allen Eingaben und Ergebnissen in einer Datei (Pflichtenheft F12).

Die Datei ist ein ZIP-Archiv und enthaelt Kopien aller verwendeten Daten:

    projekt.json         Raum, Materialien, Quellen, Hoerplaetze, Publikumsflaechen, Luft,
                         Farbskalen, Angaben zu Ergebnissen
    lautsprecher/<n>.h5  je Lautsprecher, siehe `speichere_lautsprecher`
    ergebnisse.h5        je Ergebnis eine Gruppe mit den berechneten Kurven
"""

import hashlib
import inspect
import io
import json
import warnings
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from importlib import metadata
from pathlib import Path
from weakref import WeakKeyDictionary

import h5py
import numpy as np

from raumakustik.benutzerdatenbank import Benutzerdatenbank, _ersetze
from raumakustik.direktschall import Quelle, kugel, niere, summenpegel, terzpegel
from raumakustik.farbskala import VORDEFINIERT, Farbskala
from raumakustik.farbskala import als_json as farbskala_als_json
from raumakustik.filter import filter_als_json, filter_aus_json
from raumakustik.geometrie import Material, Polygon, Raum, Schwinger
from raumakustik.impulsantwort import Impulsantwort, breitband_impulsantwort
from raumakustik.karte import zeichne_differenz, zeichne_karte
from raumakustik.lautsprecher import Lautsprecher, lade_lautsprecher, speichere_lautsprecher
from raumakustik.luft import Luft
from raumakustik.materialien import eintrag_als_json, eintrag_aus_json
from raumakustik.publikum import Publikumsflaeche
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve
from raumakustik.spiegelquellen import terzpegel_mit_reflexionen

FORMAT = "raumakustik-projekt"
VERSION = 1

_RICHTUNGEN = {"kugel": kugel, "niere": niere}


@dataclass(frozen=True, eq=False)
class Terzpegel:
    """Pegel je Platz und Terzband in dB re 20 uPa, Form (P, 28)."""

    pegel_db: np.ndarray

    def terzpegel_db(self) -> np.ndarray:
        """Wie `EnergieZeitKurve.terzpegel_db`."""
        return self.pegel_db


_VERFAHREN = {
    "direktschall": (terzpegel, Terzpegel),
    "reflexionen": (terzpegel_mit_reflexionen, Terzpegel),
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
    """Berechnete Pegel oder Kurven und womit sie entstanden sind.

    verfahren: siehe `Projekt.berechne`; angaben: alle Parameter der Rechnung, auch die nicht
    gesetzten. punkte: Namen der Hoerplaetze in der Reihenfolge der Daten; leer, wenn fuer eine
    Publikumsflaeche gerechnet wurde, deren Name dann in flaeche steht.
    eingabe: Pruefsumme der Eingaben, siehe `Projekt.ist_aktuell`.
    """

    daten: Terzpegel | EnergieZeitKurve | Impulsantwort
    verfahren: str
    angaben: dict
    punkte: tuple[str, ...]
    eingabe: str
    datum: str
    programmversion: str
    flaeche: str = ""


@dataclass(eq=False)
class Projekt:
    """Raum, benannte Quellen, Hoerplaetze (Ort in m) und Publikumsflaechen, Luft, Ergebnisse.

    farbskala: Name der Farbskala fuer Karten; None, bis die erste Karte die Standardskala des
        Benutzers uebernimmt. farbskalen: Kopien der verwendeten eigenen Farbskalen nach Namen.
    stumm: Namen ausgeschalteter Quellen, siehe `schalte_stumm` und `solo`.
    """

    name: str
    raum: Raum | None = None
    quellen: dict[str, Quelle] = field(default_factory=dict)
    punkte_m: dict[str, Sequence[float]] = field(default_factory=dict)
    luft: Luft = field(default_factory=Luft)
    beschreibung: str = ""
    ergebnisse: dict[str, Ergebnis] = field(default_factory=dict)
    publikum: dict[str, Publikumsflaeche] = field(default_factory=dict)
    farbskala: str | None = None
    farbskalen: dict[str, Farbskala] = field(default_factory=dict)
    stumm: set[str] = field(default_factory=set)

    def aktive_quellen(self) -> dict[str, Quelle]:
        """Quellen, die nicht stumm geschaltet sind."""
        return {name: q for name, q in self.quellen.items() if name not in self.stumm}

    def schalte_stumm(self, *namen: str):
        """Schaltet zusaetzlich diese Quellen aus; ohne Namen sind wieder alle an."""
        self._pruefe_namen(namen)
        self.stumm = self.stumm | set(namen) if namen else set()

    def solo(self, *namen: str):
        """Nur diese Quellen sind an."""
        self._pruefe_namen(namen)
        self.stumm = set(self.quellen) - set(namen) if namen else set()

    def _pruefe_namen(self, namen):
        if fehlt := [n for n in namen if n not in self.quellen]:
            raise ValueError(f"Quellen gibt es nicht: {', '.join(fehlt)}")

    def variante(self, name: str, **aenderungen) -> "Projekt":
        """Kopie ohne Ergebnisse, etwa variante("Mit Vorhang", raum=anderer_raum).

        Quellen, Plaetze usw. der Kopie lassen sich aendern, ohne dieses Projekt zu beruehren.
        """
        kopien = {
            feld: type(wert)(wert)
            for feld, wert in vars(self).items()
            if isinstance(wert, dict | set) and feld != "ergebnisse"
        }
        return replace(self, **{**kopien, "name": name, "ergebnisse": {}, **aenderungen})

    def berechne(
        self,
        name: str,
        verfahren: str = "energie_zeit_kurve",
        flaeche: str | None = None,
        **angaben,
    ) -> Ergebnis:
        """Rechnet alle Hoerplaetze mit den aktiven Quellen und legt das Ergebnis ab.

        name: Name des Ergebnisses; ein altes mit demselben Namen wird ersetzt.
        verfahren: "direktschall" (`terzpegel`, ohne Raum moeglich), "reflexionen"
            (`terzpegel_mit_reflexionen`), "energie_zeit_kurve" (`energie_zeit_kurve`) oder
            "impulsantwort" (`breitband_impulsantwort`).
        flaeche: Name einer Publikumsflaeche; dann gelten deren Plaetze statt der einzelnen.
        angaben: weitere Parameter des Verfahrens.
        """
        if verfahren not in _VERFAHREN:
            raise ValueError(f"Verfahren '{verfahren}' gibt es nicht: {', '.join(_VERFAHREN)}")
        funktion, ergebnisart = _VERFAHREN[verfahren]
        signatur = inspect.signature(funktion)
        punkte = list(self.punkte_m.values()) if flaeche is None else self._flaeche(flaeche)
        eingaben = {
            "quellen": list(self.aktive_quellen().values()),
            "punkte_m": punkte if flaeche is None else punkte.punkte_m,
            "luft": self.luft,
        }
        if "raum" in signatur.parameters:
            eingaben["raum"] = self.raum
            if self.raum is None:
                raise ValueError(f"Verfahren '{verfahren}' braucht einen Raum")
        if not eingaben["quellen"] or not punkte:
            raise ValueError("Zum Rechnen braucht das Projekt aktive Quellen und Hoerplaetze")
        aufruf = signatur.bind(**eingaben, **angaben)
        aufruf.apply_defaults()
        parameter = {
            k: list(map(int, w)) if k == "baender" and w is not None else w
            for k, w in aufruf.arguments.items()
            if k not in eingaben
        }
        eingabe = self.pruefsumme(flaeche)
        daten = funktion(*aufruf.args, **aufruf.kwargs)
        self.ergebnisse[name] = Ergebnis(
            daten=daten if isinstance(daten, ergebnisart) else ergebnisart(daten),
            verfahren=verfahren,
            angaben=parameter,
            punkte=tuple(self.punkte_m) if flaeche is None else (),
            eingabe=eingabe,
            datum=date.today().isoformat(),
            programmversion=_programmversion(),
            flaeche=flaeche or "",
        )
        return self.ergebnisse[name]

    def _flaeche(self, name: str) -> Publikumsflaeche:
        if name not in self.publikum:
            raise ValueError(f"Publikumsflaeche '{name}' gibt es nicht")
        return self.publikum[name]

    def ist_aktuell(self, ergebnis: str) -> bool:
        """Ob Raum, aktive Quellen, Luft und Plaetze noch dieselben sind wie bei der Rechnung."""
        flaeche = self.ergebnisse[ergebnis].flaeche or None
        if flaeche is not None and flaeche not in self.publikum:
            return False
        return self.ergebnisse[ergebnis].eingabe == self.pruefsumme(flaeche)

    def pruefsumme(self, flaeche: str | None = None) -> str:
        """SHA-256 der Eingaben einer Rechnung, einschliesslich ihrer Namen.

        Von den Plaetzen zaehlt nur die Publikumsflaeche oder, ohne Angabe, die Hoerplaetze.
        """
        struktur, boxen = self._eingaben(self.aktive_quellen())
        for material in struktur["materialien"]:
            material.pop("eintrag", None)  # Herkunft, ohne Einfluss auf die Rechnung
        publikum = struktur.pop("publikum")
        if flaeche is not None:
            struktur["punkte_m"] = publikum[flaeche]
        summe = hashlib.sha256(json.dumps(struktur, allow_nan=False).encode())
        for inhalt in boxen:
            summe.update(hashlib.sha256(inhalt).digest())
        return summe.hexdigest()

    def zeichne_karte(
        self,
        ergebnis: str,
        pfad: str | Path,
        werte=None,
        titel: str | None = None,
        farbskala: Farbskala | str | None = None,
        **angaben,
    ):
        """Karte zu einem Ergebnis auf einer Publikumsflaeche, mit Raum und Quellen.

        werte: einer je Platz, etwa `kennwerte(daten).c80_db[:, 17]`; ohne Angabe der A-bewertete
        Summenpegel. farbskala: eine Farbskala oder der Name einer vordefinierten oder eigenen,
        ohne Angabe die des Projekts. Eigene uebernimmt das Projekt, damit die Karte auf jedem
        Rechner gleich aussieht. angaben: Stufen, Einheit usw. wie bei `karte.zeichne_karte`.
        """
        e = self._kartenergebnis(ergebnis)
        if werte is None:
            werte = _summenpegel_a(e.daten)
            titel = titel or f"{e.flaeche}: {ergebnis}, Summenpegel dB(A), 20 Hz bis 10 kHz"
        zeichne_karte(
            self.publikum[e.flaeche],
            werte,
            pfad,
            titel or f"{e.flaeche}: {ergebnis}",
            farbskala=self._farbskala(farbskala),
            **{"quellen": self.aktive_quellen(), "raum": self.raum, **angaben},
        )

    def zeichne_differenz(
        self,
        ergebnis: str,
        vergleich: "Projekt",
        pfad: str | Path,
        groesse: Callable | None = None,
        titel: str | None = None,
        **angaben,
    ):
        """Karte: Ergebnis dieses Projekts minus das gleichnamige einer Variante (`vergleich`).

        Beide muessen aktuell und fuer dieselben Plaetze gerechnet sein.
        groesse: macht aus den Daten eines Ergebnisses einen Wert je Platz, etwa
            `lambda d: kennwerte(d).c80_db[:, 17]`; ohne Angabe der A-bewertete Summenpegel.
        angaben: Stufe, Einheit usw. wie bei `karte.zeichne_differenz`.
        """
        e, anderes = self._kartenergebnis(ergebnis), vergleich._kartenergebnis(ergebnis)
        flaeche, andere = self.publikum[e.flaeche], vergleich.publikum[anderes.flaeche]
        if not np.array_equal(flaeche.punkte_m, andere.punkte_m):
            raise ValueError("Die Varianten haben verschiedene Plaetze")
        if titel is None:
            was = ergebnis if groesse else f"{ergebnis}, Summenpegel dB(A)"
            titel = f"{e.flaeche}: {was}, „{self.name}“ minus „{vergleich.name}“"
        groesse = groesse or _summenpegel_a
        zeichne_differenz(
            flaeche,
            groesse(e.daten),
            groesse(anderes.daten),
            pfad,
            titel,
            **{"quellen": self.aktive_quellen(), "raum": self.raum, **angaben},
        )

    def _kartenergebnis(self, name: str) -> Ergebnis:
        e = self.ergebnisse[name]
        if not e.flaeche:
            raise ValueError(f"Ergebnis '{name}' gilt nicht fuer eine Publikumsflaeche")
        if not self.ist_aktuell(name):
            raise ValueError(f"Ergebnis '{name}' in '{self.name}' ist veraltet, neu berechnen")
        return e

    def _farbskala(self, wahl: Farbskala | str | None) -> Farbskala | str:
        if isinstance(wahl, Farbskala):
            self.farbskalen[wahl.name] = wahl
            return wahl
        name = wahl or self.farbskala or Benutzerdatenbank().standardfarbskala
        if name not in VORDEFINIERT and name not in self.farbskalen:
            eigene = Benutzerdatenbank().farbskalen()
            if name not in eigene:
                raise ValueError(f"Farbskala '{name}' gibt es nicht")
            self.farbskalen[name] = eigene[name]
        if wahl is None:
            self.farbskala = name
        return self.farbskalen.get(name, name)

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
        struktur, boxen = self._eingaben(self.quellen)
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
        if self.farbskala not in {None, *VORDEFINIERT, *self.farbskalen}:
            self._farbskala(None)  # Kopie aus der Benutzerdatenbank ins Projekt holen
        kopf["farbskala"] = self.farbskala
        kopf["stumm"] = sorted(self.stumm & set(self.quellen))
        kopf["farbskalen"] = [farbskala_als_json(s) for s in self.farbskalen.values()]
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

    def _eingaben(self, aktive: dict[str, Quelle]) -> tuple[dict, list[bytes]]:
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
        for name, q in aktive.items():
            daten = {"position_m": _zahlen(q.position_m), "pegel_1m_db": _zahlen(q.pegel_1m_db)}
            daten |= {k: float(getattr(q, k)) for k in _QUELLENWERTE}
            daten["invertiert"] = bool(q.invertiert)
            if q.filter:  # sonst weglassen: Pruefsummen aelterer Projekte bleiben gueltig
                daten["filter"] = [filter_als_json(f) for f in q.filter]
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
            "publikum": {
                name: {k: _zahlen(getattr(p, k)) for k in ("ecken_m", "hoehe_m", "raster_m")}
                for name, p in self.publikum.items()
            },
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
        q["filter"] = [filter_aus_json(f) for f in q.get("filter", ())]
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
        publikum={n: Publikumsflaeche(**p) for n, p in daten.get("publikum", {}).items()},
        farbskala=daten.get("farbskala"),
        stumm=set(daten.get("stumm", ())),
        farbskalen={s["name"]: Farbskala(**s) for s in daten.get("farbskalen", ())},
    )


def _summenpegel_a(daten) -> np.ndarray:
    if not hasattr(daten, "terzpegel_db"):
        raise ValueError("Impulsantworten haben keinen Terzpegel, Werte selbst angeben")
    return summenpegel(daten.terzpegel_db(), "A")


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
