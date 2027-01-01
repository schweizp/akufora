# SPDX-License-Identifier: GPL-3.0-or-later
"""Projekt mit allen Eingaben und Ergebnissen in einer Datei (Pflichtenheft F12).

Die Datei ist ein ZIP-Archiv und enthaelt Kopien aller verwendeten Daten:

    projekt.json         Raum, Materialien, Quellen, Hoerplaetze, Publikumsflaechen, Schnittebenen,
                         Luft, Farbskalen, Angaben zu Ergebnissen
    lautsprecher/<n>.h5  je Lautsprecher, siehe `speichere_lautsprecher`
    gehaeuse/<n>.h5      Masse und 3D-Modell je Lautsprechertyp, siehe `speichere_gehaeuse`
    ergebnisse.h5        je Ergebnis eine Gruppe mit den berechneten Kurven
"""

import hashlib
import inspect
import io
import json
import os
import re
import tempfile
import time
import uuid
import warnings
import zipfile
import zlib
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from functools import lru_cache
from importlib import metadata
from pathlib import Path
from weakref import WeakKeyDictionary

import h5py
import numpy as np

from akufora.abstrahlung import BEREICH_DB
from akufora.anlagenhilfe import (
    Ausrichtvorschlag,
    Delayvorschlag,
    schlage_ausrichtung_vor,
    schlage_delays_vor,
)
from akufora.ansicht import zeichne_ansicht
from akufora.auswertung import Auswertung, pruefe_groesse, waehle, werte_aus
from akufora.baender import TERZ_MITTENFREQUENZEN, oktavenergie, oktavmitten
from akufora.benutzerdatenbank import Benutzerdatenbank, _ersetze
from akufora.besetzung import besetze, stoffnamen
from akufora.darstellung import Darstellung
from akufora.darstellung import aus_json as darstellung_aus_json
from akufora.diagramm import (
    _hertz,
    zeichne_energie_zeit_kurve,
    zeichne_frequenzgang,
    zeichne_impulsantwort,
    zeichne_nachhallzeit,
    zeichne_reflektogramm,
)
from akufora.direktschall import Quelle, kugel, niere, summenpegel, terzpegel
from akufora.echo import ARTEN as ECHOARTEN
from akufora.echo import echo_kriterium, echoart, noetige_strahlen
from akufora.export_gltf import speichere_gltf
from akufora.farbskala import VORDEFINIERT, Farbskala
from akufora.farbskala import als_json as farbskala_als_json
from akufora.fdtd import Wellenfeld, wellenfeld
from akufora.filter import filter_als_json, filter_aus_json
from akufora.flaechenvergleich import (
    Verteilung,
    rechenart,
    terzkurve,
    verteilungen,
    zeichne_verteilungen,
)
from akufora.flatterecho import Flatterecho, flatterechos
from akufora.gehaeuse import (
    Gehaeuse,
    kennungen_von,
    lade_gehaeuse,
    speichere_gehaeuse,
)
from akufora.geometrie import Material, Polygon, Raum, Schwinger
from akufora.gleichmaessigkeit import Nachhallhinweis, nachhallhinweis
from akufora.groessen import (
    Frequenzwahl,
    beschrifte,
    pegel_im_bereich,
)
from akufora.groessen import groesse as finde_groesse
from akufora.gruppe import Gruppe, LineArray, fernfeld
from akufora.hdf5 import hole
from akufora.iacc import MITTEL as IACC_MITTEL
from akufora.iacc import iacc
from akufora.import_xld import lade_xld
from akufora.impulsantwort import Impulsantwort, breitband_impulsantwort
from akufora.kalibrierung import Kalibrierung, kalibriere
from akufora.karte import _dezimal, zeichne_differenz, zeichne_karte, zeichne_karten
from akufora.kennwerte import kennwerte
from akufora.laufzeit import ankunftszeiten_s, erste_ankunft_s
from akufora.lautsprecher import Lautsprecher, lade_lautsprecher, speichere_lautsprecher
from akufora.luft import Luft
from akufora.materialeinfluss import Materialeinfluss, materialeinfluss
from akufora.materialeinfluss import aus_json as einfluss_aus_json
from akufora.materialien import eintrag_als_json, eintrag_aus_json
from akufora.nullpunkt import lage_ab
from akufora.ohren import Kopf, ohrantworten
from akufora.publikum import Publikumsflaeche
from akufora.raytracing import EnergieZeitKurve, energie_zeit_kurve
from akufora.richtbild import zeichne_ballon, zeichne_polar, zeichne_richtdiagramm
from akufora.saalplan import Saalplan, saalplan_aus_json
from akufora.schnitt import Schnittebene, Schnittraster
from akufora.spiegelquellen import Ankunft, reflektogramm, terzpegel_mit_reflexionen
from akufora.sprache import Sprachsituation
from akufora.symbol import Symbol
from akufora.texte import uebersetze, zahlentext
from akufora.wege import Weg, waehle_wege
from akufora.wellenfilm import Wellenfilm, wellenfilm

FORMAT = "akufora-projekt"
_FORMATE = (FORMAT, "raumakustik-projekt")  # frueherer Name des Programms
# 2: mit Gruppen, 3: mit Varianten, 4: mit Isolinien, Zielbereich oder Histogramm in `darstellung`,
# 5: mit eigener Stufenzahl dort, 6: mit Abstand einer Schnittebene zu den Raumflaechen,
# 7: mit Material einer Publikumsflaeche, 8: mit Toleranzband um Mittel oder Median;
# geschrieben wird die niedrigste, die reicht
VERSION = 8
PACKEN_AB_BYTES = 4_000_000  # kleinere Felder packt HDF5 selbst
PACKSTUECK_BYTES = 2_000_000
#: Diese Felder machen fast die ganze Datei aus. Beim Speichern behalten sie so viele
#: Nachkommastellen im Zweiersystem. Der Fehler liegt 66 dB unter dem Schall im selben Moment.
ROHDATEN = frozenset({"druck_pa", "energie_pa2", "seitlich_pa2"})
GENAUIGKEIT_BIT = 10
PACKSTUFE = 1  # Rauschen wird auch mit hoeheren Stufen kaum kleiner
HERKUNFT_MAX = 200  # so viele Kennungen frueherer Dateien behaelt ein Projekt
AUSWERTUNG = "auswertung "  # dahinter die Nummer des Ergebnisses in ergebnisse.h5

_RICHTUNGEN = {"kugel": kugel, "niere": niere}


@dataclass(frozen=True, eq=False)
class Terzpegel:
    """Pegel je Platz und Terzband in dB re 20 uPa, Form (P, 28)."""

    pegel_db: np.ndarray

    def terzpegel_db(self) -> np.ndarray:
        """Wie `EnergieZeitKurve.terzpegel_db`."""
        return self.pegel_db


@dataclass(frozen=True, eq=False)
class OhneRohdaten(Terzpegel):
    """Statt Kurven oder Impulsantworten, siehe `Projekt.ohne_rohdaten`; dazu die Auswertung."""


_VERFAHREN = {
    "direktschall": (terzpegel, Terzpegel),
    "reflexionen": (terzpegel_mit_reflexionen, Terzpegel),
    "wellen": (wellenfeld, Wellenfeld),
    "energie_zeit_kurve": (energie_zeit_kurve, EnergieZeitKurve),
    "impulsantwort": (breitband_impulsantwort, Impulsantwort),
}
_DIAGRAMME = {
    "frequenzgang": "Frequenzgang",
    "nachhallzeit": "Nachhallzeit",
    "energie_zeit_kurve": "Energie-Zeit-Kurve",
    "impulsantwort": "Impulsantwort",
}
ORTE_IM_TITEL = 45  # Zeichen; laengere Listen von Flaechen stehen dort nur als Anzahl
_FLAECHENBILDER = {
    "frequenzgang": "Frequenzgang je Publikumsfläche",
    "nachhallzeit": "Nachhallzeit je Publikumsfläche",
    "verteilung": "Verteilung je Publikumsfläche",
}
_KURZNAMEN = {
    "direktschall": "Direktschall",
    "reflexionen": "Direktschall und Reflexionen",
    "wellen": "Wellenrechnung",
    "energie_zeit_kurve": "Nachhall und Kennwerte",
    "impulsantwort": "Breitband-Impulsantwort",
}
LESESTUECK_BYTES = 16 * 2**20  # so oft meldet sich der Verlauf
SCHREIBANTEIL = 0.3  # Dauer des Schreibens im Vergleich zum Packen, ungefaehr
RASTER_M = (2.0, 1.0, 0.5, 0.25, 0.1)  # Stufen aus dem Pflichtenheft
_QUELLENWERTE = (
    "azimut_grad", "elevation_grad", "rollen_grad", "verstaerkung_db", "verzoegerung_s",
)  # fmt: skip

# Dateiinhalt je Lautsprecher: Beim erneuten Speichern bleibt er Byte fuer Byte gleich, sonst
# aenderte jede Umrechnung in Betrag und Phase die letzte Stelle und damit die Pruefsumme.
_gehaeusedateien: WeakKeyDictionary[Gehaeuse, bytes] = WeakKeyDictionary()
_boxdateien: WeakKeyDictionary[Lautsprecher, bytes] = WeakKeyDictionary()
_pegelspeicher: WeakKeyDictionary = WeakKeyDictionary()  # Daten -> {"pegel": Terzpegel}
_packgroessen: WeakKeyDictionary = WeakKeyDictionary()  # Daten -> Bytes in der letzten Datei


class Veraltet(ValueError):
    """Das Projekt hat sich seit der Rechnung geaendert."""

    def __init__(self, ergebnis: str, projekt: str):
        super().__init__(f"Ergebnis '{ergebnis}' in '{projekt}' ist veraltet, neu berechnen")
        self.ergebnis = ergebnis


@dataclass(frozen=True, eq=False)
class Ergebnis:
    """Berechnete Pegel oder Kurven und womit sie entstanden sind.

    verfahren: siehe `Projekt.berechne`; angaben: alle Parameter der Rechnung, auch die nicht
    gesetzten. punkte: Namen der Hoerplaetze in der Reihenfolge der Daten; leer, wenn fuer eine
    Publikumsflaeche oder Schnittebene gerechnet wurde, deren Name dann in flaeche bzw. schnitt
    steht.
    eingabe: Pruefsumme der Eingaben, siehe `Projekt.ist_aktuell`.
    auswertung: Groessen aus Kurven und Impulsantworten; None bei anderen Verfahren und solange sie
        niemand braucht, siehe `Projekt.werte_aus`.
    rechenzeit_s: Dauer der Rechnung auf dem Rechner, der sie gemacht hat; None, wenn sie niemand
        aufgezeichnet hat (Dateien bis 0.2.0).
    raster_m: Raster der Flaeche oder Schnittebene bei der Rechnung. Es gilt fuer dieses Ergebnis
        weiter, auch wenn sie inzwischen auf ein anderes eingestellt ist.
    fertig_um: wann die Rechnung fertig war, ISO 8601 auf die Sekunde mit Zeitzone; leer in Dateien
        bis 0.2.0, dort gibt es nur datum.
    iacc: je Hoerplatz, frueh und spaet und Oktave wie `iacc.iacc`, Blick zur Mitte der aktiven
        Lautsprecher; nur bei Impulsantworten an Hoerplaetzen, None in Dateien bis 0.2.0.
    """

    daten: Terzpegel | Wellenfeld | EnergieZeitKurve | Impulsantwort
    verfahren: str
    angaben: dict
    punkte: tuple[str, ...]
    eingabe: str
    datum: str
    programmversion: str
    flaeche: str = ""
    schnitt: str = ""
    auswertung: Auswertung | None = None
    rechenzeit_s: float | None = None
    raster_m: float | None = None
    fertig_um: str = ""
    iacc: np.ndarray | None = None

    @property
    def platzzahl(self) -> int:
        return len(next(iter(vars(self.daten).values())))

    @property
    def mit_nachhall(self) -> bool:
        """Ob es ausser dem Pegel weitere Groessen gibt."""
        return isinstance(self.daten, EnergieZeitKurve | Impulsantwort | OhneRohdaten)

    @property
    def iacc_mittel(self) -> np.ndarray | None:
        """IACC frueh und spaet je Hoerplatz (2, P), Mittel der Oktaven 500 Hz bis 2 kHz."""
        return None if self.iacc is None else self.iacc[:, :, IACC_MITTEL].mean(axis=2).T

    @property
    def mit_rohdaten(self) -> bool:
        """False, wenn sie beim Weitergeben wegblieben, siehe `Projekt.ohne_rohdaten`."""
        return not isinstance(self.daten, OhneRohdaten)


@dataclass(frozen=True)
class Echo:
    """wert: Echo-Kriterium; zeit_ms: Ankunft des Echos nach der ersten Ankunft am Platz."""

    wert: float
    zeit_ms: float
    ort_m: tuple[float, float, float]


@dataclass(eq=False)
class Projekt:
    """Raum, Quellen, Hoerplaetze (Ort in m), Publikumsflaechen, Schnittebenen, Luft, Ergebnisse.

    farbskala: Name der Farbskala fuer Karten; None, bis die erste Karte die Standardskala des
        Benutzers uebernimmt. farbskalen: Kopien der verwendeten eigenen Farbskalen nach Namen.
    darstellung: Stufen, feste Grenzen usw. der Karten je Groesse wie in `kartenwerte`; Angaben beim
        Zeichnen haben Vorrang.
    gruppen: Line-Arrays und andere Gruppen; ihre Elemente zaehlen wie Quellen, auch bei der
        Energie-Zeit-Kurve phasenrichtig summiert. Aendern mit dataclasses.replace.
    stumm: Namen ausgeschalteter Quellen und Gruppen, siehe `schalte_stumm` und `solo`.
    sprache: Sprachpegel und Stoergeraeusch fuer den STI in Karten, Tabellen und Report. Eine
        Aenderung braucht keine neue Rechnung.
    varianten: weitere Staende, die mit in dieselbe Projektdatei gehoeren, siehe `variante`.
    saalplan: Masse, aus denen der Raum im Fenster gebaut ist, um ihn dort zu aendern; gerechnet
        wird immer mit `raum`.
    nullpunkt_m: wo der Nullpunkt des Projekts (x, y) im Saalplan liegt, ohne ihn in der Datei des
        Raummodells; (0, 0) ist beim Saalplan die Mitte der Stirnwand. Nur zur Auskunft, verschoben
        wird er mit `verschiebe_nullpunkt`.
    offen: Name -> Angaben fuer `berechne` zu Ergebnissen, die beim Weitergeben wegblieben, siehe
        `ohne_ergebnisse` und `noch_zu_rechnen`.
    gehaeuse: Masse und 3D-Modell je Lautsprechertyp, nur zum Zeichnen; siehe `setze_gehaeuse` und
        `hole_gehaeuse`. Schluessel: `gehaeusekennungen`.
    materialeinfluss: siehe `berechne_materialeinfluss`.
    nachhall_gemessen_s: im Saal gemessene Nachhallzeit je Terzmittenfrequenz, siehe `kalibriere`.
    herkunft: zufaellige Kennungen der Dateien, aus denen dieser Stand entstanden ist, die eigene
        zuletzt. Daran erkennt die Web-Plattform, ob Aenderungen anderer fehlen.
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
    schnitte: dict[str, Schnittebene] = field(default_factory=dict)
    sprache: Sprachsituation = field(default_factory=Sprachsituation)
    gruppen: dict[str, LineArray | Gruppe] = field(default_factory=dict)
    varianten: list["Projekt"] = field(default_factory=list)
    darstellung: dict[str, Darstellung] = field(default_factory=dict)
    saalplan: Saalplan | None = None
    nullpunkt_m: tuple[float, float] = (0.0, 0.0)
    offen: dict[str, dict] = field(default_factory=dict)
    gehaeuse: dict[str, Gehaeuse] = field(default_factory=dict)
    nachhall_gemessen_s: dict[float, float] = field(default_factory=dict)
    materialeinfluss: Materialeinfluss | None = None
    herkunft: list[str] = field(default_factory=list)
    ordner: dict[str, str] = field(default_factory=dict)

    def lautsprecherordner(self) -> dict[str, list[str]]:
        """Ordner im Projektbaum und was darin liegt, beides in der Folge des Projekts.

        Sie dienen nur der Uebersicht und aendern an keiner Rechnung etwas.
        """
        alle: dict[str, list[str]] = {}
        for name in (*self.quellen, *self.gruppen):
            if ordner := self.ordner.get(name):
                alle.setdefault(ordner, []).append(name)
        return alle

    def lautsprecher(self) -> list[Lautsprecher]:
        """Verwendete Lautsprecher mit Messdaten, auch stumme und die der Varianten, je einmal."""
        eigene = [q.lautsprecher for q in self.quellen.values()]
        for g in self.gruppen.values():
            quellen = [g.element] if isinstance(g, LineArray) else g.quellen.values()
            eigene += [q.lautsprecher for q in quellen]
        eigene += [box for v in self.varianten for box in v.lautsprecher()]
        return [b for b in dict.fromkeys(eigene) if b is not None]

    def gehaeuse_von(self, box: Lautsprecher | None) -> Gehaeuse | None:
        """Masse und 3D-Modell eines Lautsprechers, None, wenn sie nicht bekannt sind."""
        kennungen = () if box is None else kennungen_von(box)
        return next((self.gehaeuse[k] for k in kennungen if k in self.gehaeuse), None)

    def setze_gehaeuse(self, box: Lautsprecher, gehaeuse: Gehaeuse | None) -> str:
        """Fuer alle Boxen dieses Typs, auch in den Varianten; Ergebnisse bleiben aktuell.

        None vergisst die Angaben. Rueckgabe: die Kennung, unter der das Gehaeuse steht. In die
        Benutzerdatenbank kommt es so nicht, siehe `Benutzerdatenbank.setze_gehaeuse`.
        """
        if not (kennungen := kennungen_von(box)):
            raise ValueError("Der Lautsprecher braucht einen Namen")
        kennung = next((k for k in kennungen if k in self.gehaeuse), kennungen[-1])
        for p in (self, *self.varianten):
            p.gehaeuse.pop(kennung, None)
            if gehaeuse is not None:
                p.gehaeuse[kennung] = gehaeuse
        return kennung

    def uebernimm_gehaeuse(self, neue: Mapping[str, Gehaeuse | None]) -> bool:
        """Gehaeuse nach Kennung, die hier gebraucht werden, None entfernt; ob es welche gab."""
        gebraucht = {k for box in self.lautsprecher() for k in kennungen_von(box)} & neue.keys()
        for p in (self, *self.varianten):
            for kennung in gebraucht:
                p.gehaeuse.pop(kennung, None)
                if neue[kennung] is not None:
                    p.gehaeuse[kennung] = neue[kennung]
        return bool(gebraucht)

    def hole_gehaeuse(self) -> int:
        """Ergaenzt fehlende Gehaeuse aus der Benutzerdatenbank; wie viele dazukamen.

        Was schon im Projekt steht, bleibt, wie es ist.
        """
        db, zahl = Benutzerdatenbank(), 0
        for p in self.varianten:  # selbst angelegte Varianten koennen welche mitbringen
            self.gehaeuse.update({k: g for k, g in p.gehaeuse.items() if k not in self.gehaeuse})
        for kennung in {k for box in self.lautsprecher() for k in kennungen_von(box)}:
            if kennung not in self.gehaeuse and (gefunden := db.gehaeuse(kennung)) is not None:
                self.gehaeuse[kennung] = gefunden
                zahl += 1
        for p in self.varianten:
            p.gehaeuse.update(self.gehaeuse)
        return zahl

    def verschiebe_nullpunkt(self, x_m: float, y_m: float):
        """Der Ort (x_m, y_m) wird zum Nullpunkt, auch in allen Varianten.

        Raum, Lautsprecher und Plaetze behalten ihre Lage zueinander, es aendern sich nur die
        Koordinaten. Aktuelle Ergebnisse bleiben deshalb gueltig.
        """
        for p in (self, *self.varianten):
            p._verschiebe((x_m, y_m))

    def _verschiebe(self, ort_m: Sequence[float]):
        """`verschiebe_nullpunkt` nur fuer diesen Stand."""
        aktuelle = self._aktuelle()
        vars(self).update(lage_ab(vars(self), ort_m))
        self._behalte_ergebnisse(aktuelle, ort_m)

    def _aktuelle(self) -> dict[str, int]:
        """Namen aktueller Ergebnisse und die Zahl ihrer Plaetze."""
        return {n: self._platzzahl(e) for n, e in self.ergebnisse.items() if self.ist_aktuell(n)}

    def _platzzahl(self, e: Ergebnis) -> int:
        if not (e.flaeche or e.schnitt):
            return len(self.punkte_m)
        return len(self.ergebnisort(e).punkte_m)

    def _behalte_ergebnisse(self, aktuelle: Mapping[str, int], ort_m: Sequence[float]):
        """Nach einem Wechsel des Nullpunkts um ort_m: Was vorher aktuell war, ist es weiter."""
        for name, e in self.ergebnisse.items():
            angaben, eingabe = dict(e.angaben), e.eingabe
            if angaben.get("blick_m") is not None:  # ein Ort im Raum
                x, y, z = angaben["blick_m"]
                angaben["blick_m"] = [x - ort_m[0], y - ort_m[1], z]
            if name in aktuelle and self._platzzahl(e) == aktuelle[name]:
                eingabe = self.eingabe_zu(e)
            self.ergebnisse[name] = replace(e, angaben=angaben, eingabe=eingabe)

    def alle_quellen(self) -> dict[str, Quelle]:
        """Einzelne Quellen und die Elemente aller Gruppen, etwa "PA links 3"."""
        alle = dict(self.quellen)
        for name in self.gruppen:
            for element, q in self._elemente(name).items():
                if element in alle or name in alle:
                    raise ValueError(f"Den Namen '{element}' oder '{name}' gibt es zweimal")
                alle[element] = q
        return alle

    def importiere_xld(
        self,
        pfad: str | Path,
        boxen: Mapping[str, Lautsprecher | Quelle | LineArray | None],
        ersetzen: bool = False,
        **lage,
    ) -> list[str]:
        """Uebernimmt eine Anlage aus EASE Focus und liefert die Namen, siehe `import_xld.lade_xld`.

        lage: ursprung_m und drehung_grad. Gibt es einen Namen schon, bleibt das Projekt
        unveraendert, ausser mit ersetzen=True.
        """
        neue = lade_xld(pfad, boxen, **lage)
        doppelt = [n for n in neue if n in self.quellen or n in self.gruppen]
        if doppelt and not ersetzen:
            raise ValueError(f"Schon im Projekt: {', '.join(doppelt)}; ersetzen=True überschreibt")
        quellen = {n: q for n, q in self.quellen.items() if n not in neue}
        gruppen = {n: g for n, g in self.gruppen.items() if n not in neue}
        for name, q in neue.items():
            (gruppen if isinstance(q, LineArray) else quellen)[name] = q
        replace(self, quellen=quellen, gruppen=gruppen).alle_quellen()  # prueft die Elementnamen
        self.quellen, self.gruppen = quellen, gruppen
        return list(neue)

    def _elemente(self, gruppe: str) -> dict[str, Quelle]:
        return {f"{gruppe} {nr}": q for nr, q in self.gruppen[gruppe].elemente().items()}

    def aktive_quellen(self) -> dict[str, Quelle]:
        """Quellen und Elemente von Gruppen, die nicht stumm geschaltet sind."""
        stumm = self.stumm | {
            e for name in self.gruppen if name in self.stumm for e in self._elemente(name)
        }
        return {name: q for name, q in self.alle_quellen().items() if name not in stumm}

    def schalte_stumm(self, *namen: str):
        """Schaltet zusaetzlich diese Quellen oder Gruppen aus; ohne Namen sind alle wieder an."""
        self._pruefe_namen(namen)
        self.stumm = self.stumm | set(namen) if namen else set()

    def solo(self, *namen: str):
        """Nur diese Quellen, Gruppen oder Elemente von Gruppen sind an."""
        self._pruefe_namen(namen)
        self.stumm = set(self.quellen) - set(namen) if namen else set()
        for name in self.gruppen if namen else ():
            elemente = set(self._elemente(name))
            if name not in namen:  # ganz aus oder nur einzelne Elemente an
                self.stumm |= elemente - set(namen) if elemente & set(namen) else {name}

    def _verbuende(self) -> list[list[int]] | None:
        """Nummern der aktiven Quellen je Gruppe: Sie wirken phasenrichtig zusammen."""
        nummern = {name: i for i, name in enumerate(self.aktive_quellen())}
        je_gruppe = [[nummern[e] for e in self._elemente(g) if e in nummern] for g in self.gruppen]
        return [n for n in je_gruppe if len(n) > 1] or None

    def _pruefe_namen(self, namen):
        bekannt = {*self.alle_quellen(), *self.gruppen}
        if fehlt := [n for n in namen if n not in bekannt]:
            raise ValueError(f"Quellen gibt es nicht: {', '.join(fehlt)}")

    def variante(self, name: str, **aenderungen) -> "Projekt":
        """Kopie ohne Ergebnisse, etwa variante("Mit Vorhang", raum=anderer_raum).

        Quellen, Plaetze usw. der Kopie lassen sich aendern, ohne dieses Projekt zu beruehren.
        Soll sie in dieselbe Projektdatei, gehoert sie in die Liste `varianten`.
        """
        kopien = {
            feld: type(wert)(wert)
            for feld, wert in vars(self).items()
            if isinstance(wert, dict | set) and feld != "ergebnisse"
        }
        leer = {"ergebnisse": {}, "varianten": [], "offen": {}, "materialeinfluss": None}
        return replace(self, **{**kopien, "name": name, **leer, **aenderungen})

    def kalibriert(
        self, name: str, nachhallzeit_s: Mapping[float, float], **angaben
    ) -> tuple["Projekt", Kalibrierung]:
        """Variante, deren Absorptionsgrade an gemessene Nachhallzeiten angepasst sind.

        Angaben wie bei `kalibriere`.
        """
        stand = self.kalibriere(nachhallzeit_s, **angaben)
        return self.mit_kalibrierung(name, stand), stand

    def kalibriere(
        self,
        nachhallzeit_s: Mapping[float, float],
        quellen: Sequence[Quelle] | None = None,
        **angaben,
    ) -> Kalibrierung:
        """Sucht Absorptionsgrade, mit denen die Rechnung gemessene Nachhallzeiten trifft.

        nachhallzeit_s: T20 oder T30 in s je Terzmittenfrequenz, etwa {125: 1.8, 160: 1.6}.
        quellen: wo bei der Messung die Quelle stand; ohne Angabe die aktiven Quellen des Projekts.
            Gerechnet wird an den Hoerplaetzen; auch sie sollten etwa dort liegen, wo gemessen
            wurde.
        angaben: weitere Parameter von `kalibrierung.kalibriere`.
        """
        if self.raum is None:
            raise ValueError("Zum Kalibrieren braucht das Projekt einen Raum")
        quellen = list(self.aktive_quellen().values()) if quellen is None else list(quellen)
        if not quellen or not self.punkte_m:
            raise ValueError("Zum Kalibrieren braucht das Projekt aktive Quellen und Hörplätze")
        if fremd := set(nachhallzeit_s) - set(TERZ_MITTENFREQUENZEN):
            raise ValueError(f"Keine Terzmittenfrequenzen: {', '.join(map(str, sorted(fremd)))}")
        soll = [nachhallzeit_s.get(f, np.nan) for f in TERZ_MITTENFREQUENZEN]
        return kalibriere(
            [(self.rechenraum, soll)], quellen, list(self.punkte_m.values()), self.luft, **angaben
        )

    def mit_kalibrierung(self, name: str, stand: Kalibrierung) -> "Projekt":
        """Variante mit den angepassten Materialien, auch auf den Publikumsflaechen."""
        publikum = dict(self.publikum)
        for flaeche, stoff in stoffnamen(self.raum, publikum).items():
            alt = publikum[flaeche].material
            if (neu := stand.materialien.get(stoff)) is not None:
                neu = replace(neu, name=alt.name)
                publikum[flaeche] = replace(publikum[flaeche], material=neu)
        return self.variante(name, raum=stand.auf(self.raum), publikum=publikum)

    @property
    def rechenraum(self) -> Raum | None:
        """Raum, mit dem gerechnet wird: `raum` mit den Materialien der Publikumsflaechen."""
        return None if self.raum is None else besetze(self.raum, self.publikum)[0]

    def ohne_boden(self) -> tuple[str, ...]:
        """Publikumsflaechen, deren Material fehlt, weil darunter kein freier Boden liegt."""
        return () if self.raum is None else besetze(self.raum, self.publikum)[1]

    def berechne(
        self,
        name: str,
        verfahren: str = "energie_zeit_kurve",
        flaeche: str | None = None,
        schnitt: str | None = None,
        **angaben,
    ) -> Ergebnis:
        """Rechnet alle Hoerplaetze mit den aktiven Quellen und legt das Ergebnis ab.

        name: Name des Ergebnisses; ein altes mit demselben Namen wird ersetzt.
        verfahren: "direktschall" (`terzpegel`, ohne Raum moeglich), "reflexionen"
            (`terzpegel_mit_reflexionen`), "wellen" (`wellenfeld`, Bassbereich),
            "energie_zeit_kurve" (`energie_zeit_kurve`) oder "impulsantwort"
            (`breitband_impulsantwort`).
        flaeche: Name einer Publikumsflaeche; dann gelten deren Plaetze statt der einzelnen.
        schnitt: ebenso der Name einer Schnittebene, statt flaeche.
        angaben: weitere Parameter des Verfahrens.
        """
        if verfahren not in _VERFAHREN:
            raise ValueError(f"Verfahren '{verfahren}' gibt es nicht: {', '.join(_VERFAHREN)}")
        funktion, ergebnisart = _VERFAHREN[verfahren]
        signatur = inspect.signature(funktion)
        einzeln = flaeche is None and schnitt is None
        ort = None if einzeln else self._ort(flaeche, schnitt)
        punkte = list(self.punkte_m.values()) if einzeln else ort.punkte_m
        eingaben = {
            "quellen": list(self.aktive_quellen().values()),
            "punkte_m": punkte,
            "luft": self.luft,
        }
        if "verbuende" in signatur.parameters:
            eingaben["verbuende"] = self._verbuende()
        if "raum" in signatur.parameters:
            eingaben["raum"] = self.rechenraum
            if self.raum is None:
                raise ValueError(f"Verfahren '{verfahren}' braucht einen Raum")
            if ohne := self.ohne_boden():
                raise ValueError(
                    f"Unter {', '.join(ohne)} liegt kein freier Boden, das Material der "
                    "Publikumsfläche lässt sich dort nicht einsetzen"
                )
        if not eingaben["quellen"] or not len(punkte):
            raise ValueError("Zum Rechnen braucht das Projekt aktive Quellen und Hörplätze")
        aufruf = signatur.bind(**eingaben, **angaben)
        aufruf.apply_defaults()
        parameter = {
            k: np.asarray(w).tolist()
            if k in {"baender", "frequenz_hz", "blick_m"} and w is not None
            else w
            for k, w in aufruf.arguments.items()
            if k not in eingaben
        }
        eingabe = self.pruefsumme(flaeche, schnitt)
        beginn = time.perf_counter()
        daten = funktion(*aufruf.args, **aufruf.kwargs)
        mit_kurve = isinstance(daten, EnergieZeitKurve | Impulsantwort)
        self.ergebnisse[name] = Ergebnis(
            daten=daten if isinstance(daten, ergebnisart) else ergebnisart(daten),
            auswertung=werte_aus(daten) if mit_kurve else None,
            verfahren=verfahren,
            angaben=parameter,
            punkte=tuple(self.punkte_m) if einzeln else (),
            eingabe=eingabe,
            datum=date.today().isoformat(),
            programmversion=_programmversion(),
            flaeche=flaeche or "",
            schnitt=schnitt or "",
            raster_m=self.raster_m(flaeche, schnitt),
        )
        if einzeln and isinstance(daten, Impulsantwort):
            orte = np.asarray(punkte, dtype=float)
            blicke = self._blickziel(None) - orte
            werte = iacc(
                daten, eingaben["quellen"], orte, eingaben["raum"], parameter["spiegelordnung"],
                blicke, luft=self.luft,
            )  # fmt: skip
            self.ergebnisse[name] = replace(self.ergebnisse[name], iacc=werte)
        dauer_s = time.perf_counter() - beginn  # samt Auswertung
        self.ergebnisse[name] = replace(
            self.ergebnisse[name], rechenzeit_s=dauer_s, fertig_um=jetzt_iso()
        )
        self.offen.pop(name, None)
        return self.ergebnisse[name]

    def berechne_materialeinfluss(self, **angaben) -> Materialeinfluss:
        """Bereich von T30 an den Hoerplaetzen durch Zufall und geschaetzte Materialwerte.

        Bleibt im Projekt und steht im Report, solange er zum Modell passt.
        angaben: weitere Parameter von `materialeinfluss.materialeinfluss`.
        """
        if self.raum is None:
            raise ValueError("Diese Rechnung braucht einen Raum")
        quellen, punkte = list(self.aktive_quellen().values()), list(self.punkte_m.values())
        if not quellen or not punkte:
            raise ValueError("Zum Rechnen braucht das Projekt aktive Quellen und Hörplätze")
        eingabe = self.pruefsumme()
        ergebnis = materialeinfluss(
            quellen, punkte, self.rechenraum, self.luft, verbuende=self._verbuende(), **angaben
        )
        self.materialeinfluss = replace(ergebnis, punkte=tuple(self.punkte_m), eingabe=eingabe)
        return self.materialeinfluss

    def berechne_wellenfilm(self, schnitt: str | Schnittebene, **angaben) -> Wellenfilm:
        """Animation der Wellenausbreitung aller aktiven Quellen in einer Schnittebene.

        schnitt: Name einer Schnittebene des Projekts oder eine eigene. Der Film bleibt nicht im
        Projekt. angaben: weitere Parameter von `wellenfilm.wellenfilm`, etwa dauer_s.
        """
        if self.raum is None:
            raise ValueError("Diese Rechnung braucht einen Raum")
        if isinstance(schnitt, str):
            if schnitt not in self.schnitte:
                raise ValueError(f"Schnittebene '{schnitt}' gibt es nicht")
            angaben.setdefault("titel", schnitt)
            schnitt = self.schnitte[schnitt]
        if not (quellen := self.aktive_quellen()):
            raise ValueError("Zum Rechnen braucht das Projekt aktive Quellen")
        angaben = {"symbole": self._symbole(), **angaben}
        return wellenfilm(quellen, self.rechenraum, schnitt, luft=self.luft, **angaben)

    def aktueller_materialeinfluss(self) -> Materialeinfluss | None:
        """None, wenn er fehlt oder sich das Modell seitdem geaendert hat."""
        e = self.materialeinfluss
        return e if e is not None and e.eingabe == self.pruefsumme() else None

    def rechenangaben(self, ergebnis: str) -> dict:
        """Womit ein Ergebnis gerechnet ist: passende Angaben fuer `berechne`, auch verfahren.

        Gilt auch fuer Rechnungen, die noch offen sind. Angaben, die es im Verfahren nicht gibt
        (Datei einer anderen Fassung), fallen weg.
        """
        if ergebnis in self.ergebnisse:
            e = self.ergebnisse[ergebnis]
            verfahren, angaben, wo = e.verfahren, e.angaben, vars(e)
        else:
            angaben = wo = self.offen[ergebnis]
            verfahren = angaben["verfahren"]
        if verfahren not in _VERFAHREN:
            raise ValueError(f"Verfahren '{verfahren}' gibt es nicht: {', '.join(_VERFAHREN)}")
        bekannt = inspect.signature(_VERFAHREN[verfahren][0]).parameters
        orte = {k: wo[k] for k in ("flaeche", "schnitt") if wo.get(k)}
        angaben = {k: w for k, w in angaben.items() if k in bekannt}
        return {"verfahren": verfahren, **angaben, **orte}

    def noch_zu_rechnen(self) -> list[str]:
        """Namen der offenen Rechnungen, zu denen es noch kein Ergebnis gibt."""
        return [name for name in self.offen if name not in self.ergebnisse]

    def ohne_ergebnisse(self) -> "Projekt":
        """Kopie samt Varianten ohne Ergebnisse, zum Weitergeben mit kleiner Datei.

        Womit sie gerechnet waren, steht dort in `offen`. Ergebnisse, die sich nicht wiederholen
        lassen, etwa weil es die Flaeche nicht mehr gibt, fehlen in der Liste.
        """
        offen = self._wiederholbare([*self.ergebnisse, *self.noch_zu_rechnen()])
        varianten = [v.ohne_ergebnisse() for v in self.varianten]
        return self.variante(self.name, varianten=varianten, offen=offen)

    def _wiederholbare(self, namen: Sequence[str]) -> dict[str, dict]:
        """Angaben fuer `berechne` zu allen, deren Verfahren und Ort es noch gibt."""
        alle = {}
        for name in namen:
            try:
                angaben = self.rechenangaben(name)
            except ValueError:
                continue
            flaeche, schnitt = angaben.get("flaeche"), angaben.get("schnitt")
            if flaeche in self.publikum or schnitt in self.schnitte or not (flaeche or schnitt):
                alle[name] = angaben
        return alle

    def ohne_rohdaten(self) -> "Projekt":
        """Kopie samt Varianten, deren Flaechen und Schnittebenen nur Pegel und Kennwerte haben.

        Karten, Vergleiche und Report bleiben gleich, die Datei wird um ein Vielfaches kleiner.
        Impulsantwort, Energie-Zeit-Kurve und feiner Frequenzgang einzelner Rasterplaetze fehlen.
        Hoerplaetze behalten alles.
        """
        ergebnisse = {}
        for name, e in self.ergebnisse.items():
            if (e.flaeche or e.schnitt) and e.mit_nachhall and e.mit_rohdaten:
                werte = _auswertung(e)  # rechnet nur bei Dateien von 0.1.1 und frueher
                e = replace(e, daten=OhneRohdaten(werte.terzpegel_db), auswertung=werte)
            ergebnisse[name] = e
        varianten = [v.ohne_rohdaten() for v in self.varianten]
        return self.variante(
            self.name, ergebnisse=ergebnisse, varianten=varianten, offen=dict(self.offen),
            materialeinfluss=self.materialeinfluss,
        )  # fmt: skip

    def _ort(self, flaeche: str | None, schnitt: str | None) -> Publikumsflaeche | Schnittraster:
        if flaeche and schnitt:
            raise ValueError("Entweder Publikumsfläche oder Schnittebene angeben, nicht beides")
        if schnitt:
            if schnitt not in self.schnitte:
                raise ValueError(f"Schnittebene '{schnitt}' gibt es nicht")
            if self.raum is None:
                raise ValueError("Schnittebenen brauchen einen Raum")
            return self.schnitte[schnitt].raster(self.raum)
        if flaeche not in self.publikum:
            raise ValueError(f"Publikumsfläche '{flaeche}' gibt es nicht")
        return self.publikum[flaeche]

    def raster_m(self, flaeche: str | None, schnitt: str | None) -> float | None:
        """Jetzt eingestelltes Raster; None bei Hoerplaetzen."""
        if not (flaeche or schnitt):
            return None
        return float((self.schnitte[schnitt] if schnitt else self.publikum[flaeche]).raster_m)

    def ergebnisort(self, e: Ergebnis) -> Publikumsflaeche | Schnittraster:
        """Die Flaeche oder Schnittebene in dem Raster, in dem das Ergebnis gerechnet ist."""
        if e.schnitt and e.raster_m and e.schnitt in self.schnitte and self.raum is not None:
            return _im_raster(self.schnitte[e.schnitt], e.raster_m).raster(self.raum)
        ort = self._ort(e.flaeche or None, e.schnitt or None)
        return _im_raster(ort, e.raster_m) if e.flaeche and e.raster_m else ort

    def eingabe_zu(self, e: Ergebnis) -> str:
        """`pruefsumme` fuer den Ort und das Raster dieses Ergebnisses."""
        return self.pruefsumme(e.flaeche or None, e.schnitt or None, e.raster_m)

    def im_jetzigen_raster(self, ergebnis: str) -> bool:
        """Ob eine neue Rechnung dieselben Plaetze haette; fuer aktuelle Ergebnisse gedacht."""
        e = self.ergebnisse[ergebnis]
        return e.raster_m is None or e.raster_m == self.raster_m(e.flaeche, e.schnitt)

    def _ergaenze_raster(self):
        """Dateien bis 0.2.0 nennen das Raster der Ergebnisse nicht: Es steckt in der Pruefsumme."""
        for name, e in self.ergebnisse.items():
            orte = self.publikum if e.flaeche else self.schnitte
            ort = orte.get(e.flaeche or e.schnitt)
            if ort is None or e.raster_m is not None or (e.schnitt and self.raum is None):
                continue
            try:
                jetzt = len(self._ort(e.flaeche or None, e.schnitt or None).punkte_m)
            except ValueError:
                continue
            for raster_m in dict.fromkeys((float(ort.raster_m), *RASTER_M)):
                erwartet = jetzt * (ort.raster_m / raster_m) ** 2
                if not 0.6 < e.platzzahl / max(erwartet, 1) < 1.6:
                    continue  # spart die Pruefsumme
                if e.eingabe == self.eingabe_zu(replace(e, raster_m=raster_m)):
                    self.ergebnisse[name] = replace(e, raster_m=raster_m)
                    break

    def ist_aktuell(self, ergebnis: str) -> bool:
        """Ob Raum, aktive Quellen, Luft und Plaetze noch dieselben sind wie bei der Rechnung.

        Ein inzwischen anderes Raster zaehlt nicht: Das Ergebnis gilt an seinen Plaetzen weiter.
        """
        e = self.ergebnisse[ergebnis]
        if (e.flaeche and e.flaeche not in self.publikum) or (
            e.schnitt and e.schnitt not in self.schnitte
        ):
            return False
        return e.eingabe == self.eingabe_zu(e)

    def pruefsumme(
        self,
        flaeche: str | None = None,
        schnitt: str | None = None,
        raster_m: float | None = None,
    ) -> str:
        """SHA-256 der Eingaben einer Rechnung, einschliesslich ihrer Namen.

        Von den Plaetzen zaehlt nur die Publikumsflaeche oder Schnittebene; ohne Angabe die
        Hoerplaetze. raster_m: statt des jetzt eingestellten Rasters.
        """
        struktur, boxen = self._eingaben(self.aktive_quellen(), self.rechenraum)
        if verbuende := self._verbuende():
            struktur["verbuende"] = verbuende
        for material in struktur["materialien"]:
            material.pop("eintrag", None)  # Herkunft, ohne Einfluss auf die Rechnung
        publikum, schnitte = struktur.pop("publikum"), struktur.pop("schnitte")
        if flaeche is not None:
            publikum[flaeche].pop("material", None)  # steckt schon im Raum
            struktur["punkte_m"] = publikum[flaeche]
        elif schnitt is not None:
            struktur["punkte_m"] = schnitte[schnitt]
        if raster_m is not None and (flaeche or schnitt):
            struktur["punkte_m"]["raster_m"] = float(raster_m)
        summe = hashlib.sha256(json.dumps(struktur, allow_nan=False).encode())
        for inhalt in boxen:
            summe.update(hashlib.sha256(inhalt).digest())
        return summe.hexdigest()

    def zeichne_karte(
        self,
        ergebnis: str | Sequence[str],
        pfad: str | Path,
        werte=None,
        titel: str | None = None,
        farbskala: Farbskala | str | None = None,
        groesse: str | None = None,
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
        **angaben,
    ):
        """Karte zu einem Ergebnis auf Publikumsflaeche oder Schnittebene, mit Raum und Quellen.

        ergebnis: auch mehrere, je Publikumsflaeche eines und alle gleich gerechnet. Sie teilen sich
        Bild und Farbskala. Flaechen ohne auswertbaren Platz bleiben leer.
        groesse, band_hz, bewertung: wie bei `kartenwerte`; ohne Angabe der A-bewertete
        Summenpegel, beim Verfahren "wellen" der unbewertete.
        werte: stattdessen eigene Werte, einer je Platz.
        farbskala: eine Farbskala oder der Name einer vordefinierten oder eigenen,
        ohne Angabe die des Projekts. Eigene uebernimmt das Projekt, damit die Karte auf jedem
        Rechner gleich aussieht. angaben: Stufen, Einheit usw. wie bei `karte.zeichne_karte`.
        """
        namen = [ergebnis] if isinstance(ergebnis, str) else list(ergebnis)
        if werte is None:
            teile, text, zusatz, vorgaben = self._kartenteile(namen, groesse, band_hz, bewertung)
            titel, angaben = titel or text, {"zusatz": zusatz, **angaben}
            if groesse and finde_groesse(groesse).hoechstens is not None:
                vorgaben["ziel"] = (-np.inf, finde_groesse(groesse).hoechstens)
            vorgaben |= self._darstellung(groesse, angaben) | self._auflagen(groesse)
            angaben = {**_mit_stellen(vorgaben), **angaben}
        elif not (groesse is None and band_hz is None and bewertung is None):
            raise ValueError("Entweder werte oder groesse, band_hz und bewertung angeben")
        elif len(namen) != 1:
            raise ValueError("Eigene Werte gibt es nur zu einem einzelnen Ergebnis")
        else:
            e = self._kartenergebnis(namen[0])
            teile = [(self.ergebnisort(e), werte)]
            titel = titel or f"{e.flaeche or e.schnitt}: {namen[0]}"
        zeichne_karten(
            teile,
            pfad,
            titel,
            farbskala=self._farbskala(farbskala, groesse),
            **{
                "quellen": self.aktive_quellen(),
                "raum": self.raum,
                "symbole": self._symbole(),
                **angaben,
            },
        )

    def _kartenteile(self, namen, groesse, band_hz, bewertung):
        """Flaechen mit Werten, Titel, Zusatz zur Zeile darunter und Vorgaben einer Karte."""
        if len(namen) == 1:
            e = self._kartenergebnis(namen[0])
            werte, was, vorgaben = self._werte(e, groesse, band_hz, bewertung)
            titel = f"{e.flaeche or e.schnitt}: {namen[0]}, {was}"
            return [(self.ergebnisort(e), werte)], titel, "", vorgaben
        teile, was, vorgaben = self._flaechenwerte(namen, groesse, band_hz, bewertung)
        orte = [name for name, _, _ in teile]
        ort = ", ".join(orte)
        if len(ort) > ORTE_IM_TITEL:
            ort = uebersetze("{anzahl} Publikumsflächen", anzahl=len(orte))
        verfahren = uebersetze(_KURZNAMEN[self.ergebnisse[namen[0]].verfahren])
        titel = f"{ort}: {verfahren}, {was}"
        return [t[1:] for t in teile], titel, self._ohne_flaechen(orte), vorgaben

    def zeichne_differenz(
        self,
        ergebnis: str,
        vergleich: "Projekt",
        pfad: str | Path,
        groesse: Callable | str | None = None,
        titel: str | None = None,
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
        **angaben,
    ):
        """Karte: Ergebnis dieses Projekts minus das gleichnamige einer Variante (`vergleich`).

        Beide muessen aktuell und fuer dieselben Plaetze gerechnet sein.
        groesse, band_hz, bewertung: wie bei `kartenwerte`; groesse auch als Funktion, die
            aus den Daten eines Ergebnisses einen Wert je Platz macht. Ohne Angabe der Summenpegel.
        angaben: Stufe, Einheit usw. wie bei `karte.zeichne_differenz`.
        """
        werte, gegen, was, vorgaben = self._gegenueber(
            vergleich, ergebnis, groesse, band_hz, bewertung
        )
        e = self.ergebnisse[ergebnis]
        flaeche = self.ergebnisort(e)
        if titel is None:
            was = f"{ergebnis}, {was}" if was else ergebnis
            titel = uebersetze(
                "{ort}: {was}, „{name}“ minus „{vergleich}“",
                ort=e.flaeche or e.schnitt, was=was, name=self.name, vergleich=vergleich.name,
            )  # fmt: skip
        zeichne_differenz(
            flaeche,
            werte,
            gegen,
            pfad,
            titel,
            **{
                "quellen": self.aktive_quellen(),
                "raum": self.raum,
                "symbole": self._symbole(),
                **_mit_stellen(vorgaben),
                **angaben,
            },
        )

    def flaechenverteilungen(
        self,
        ergebnisse: Sequence[str],
        groesse: str = "pegel",
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
    ) -> list[Verteilung]:
        """Verteilung einer Groesse je Publikumsflaeche, ab zweien am Ende fuer alle zusammen.

        Zusammen zaehlt jeder Platz mit seinen Quadratmetern, das Raster spielt also keine Rolle.
        ergebnisse: je Flaeche eines, alle gleich gerechnet. Flaechen, auf denen die Groesse an
            keinem Platz auswertbar ist, fehlen.
        groesse, band_hz, bewertung: wie bei `kartenwerte`.
        """
        return self._verteilungen(ergebnisse, groesse, band_hz, bewertung)[0]

    def _verteilungen(self, ergebnisse, groesse, band_hz, bewertung):
        """Verteilungen, Beschriftung, Vorgaben und Zielbereich."""
        teile, was, vorgaben = self._flaechenwerte(ergebnisse, groesse, band_hz, bewertung)
        ziel, hoechstens = self._auflagen(groesse).get("ziel"), finde_groesse(groesse).hoechstens
        if ziel is None and hoechstens is not None:
            ziel = (-np.inf, hoechstens)
        return verteilungen(teile, ziel), was, vorgaben, ziel

    def _flaechenwerte(self, ergebnisse, groesse, band_hz, bewertung):
        """Name, Flaeche und Werte je Flaeche, auf der es welche gibt, Beschriftung und Vorgaben."""
        teile, gefunden, fehler = [], ("", {}), None
        for e in self._flaechenergebnisse(ergebnisse):
            try:
                werte, *gefunden = self._werte(e, groesse, band_hz, bewertung)
            except ValueError as grund:
                fehler = grund
                continue
            if np.isfinite(werte).any():
                teile.append((e.flaeche, self.ergebnisort(e), werte))
        was, vorgaben = gefunden
        if not teile:
            raise fehler or ValueError(f"{was}: an keinem Platz auswertbar")
        return teile, was, vorgaben

    def _flaechenergebnisse(self, namen: Sequence[str]) -> list[Ergebnis]:
        """Je Publikumsflaeche ein aktuelles, gleich gerechnetes Ergebnis."""
        alle = [self._kartenergebnis(name) for name in namen]
        if not alle:
            raise ValueError("Es braucht mindestens ein Ergebnis auf einer Publikumsfläche")
        if not all(e.flaeche for e in alle):
            raise ValueError("Schnittebenen lassen sich nicht mit Publikumsflächen vergleichen")
        if len({e.flaeche for e in alle}) < len(alle):
            raise ValueError("Der Vergleich braucht genau ein Ergebnis je Publikumsfläche")
        if any(rechenart(e) != rechenart(alle[0]) for e in alle):
            raise ValueError("Die Ergebnisse sind mit verschiedenen Verfahren gerechnet")
        return alle

    def zeichne_flaechen(
        self,
        ergebnisse: Sequence[str],
        pfad: str | Path,
        art: str = "frequenzgang",
        groesse: str = "pegel",
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
        titel: str | None = None,
    ):
        """Mehrere Publikumsflaechen in einem Diagramm.

        ergebnisse: wie bei `flaechenverteilungen`.
        art: "frequenzgang" oder "nachhallzeit" (T30), je Flaeche der Median der Plaetze je Terz
            und ein Band von 10 bis 90 % der Plaetze, hoechstens `diagramm.KURVEN_MAX`
            Flaechen; "verteilung" zeigt groesse je Flaeche und fuer alle zusammen, mit Zahlen.
        """
        if art not in _FLAECHENBILDER:
            raise ValueError(f"Diagramm '{art}' gibt es nicht: {', '.join(_FLAECHENBILDER)}")
        alle = self._flaechenergebnisse(ergebnisse)
        verfahren = uebersetze(_KURZNAMEN[alle[0].verfahren])
        name = f": {alle[0].flaeche}" if len(alle) == 1 else ""  # dann ohne Legende
        titel = titel or f"{uebersetze(_FLAECHENBILDER[art])}{name}, {verfahren}"
        if art == "verteilung":
            werte, was, vorgaben, ziel = self._verteilungen(ergebnisse, groesse, band_hz, bewertung)
            zeichne_verteilungen(
                werte, pfad, titel, was, vorgaben.get("einheit", "dB"),
                _mit_stellen(vorgaben).get("stellen", 1), ziel, groesse == "sti",
                self._ohne_flaechen([v.name for v in werte]),
            )  # fmt: skip
            return
        if art == "nachhallzeit":
            if not all(e.mit_nachhall for e in alle):
                raise ValueError("Diesem Ergebnis fehlt der Nachhall")
            felder = {e.flaeche: _auswertung(e).je_terz("t30_s") for e in alle}
        else:
            felder = {e.flaeche: _terzpegel(e) for e in alle}
        kurven = {name: terzkurve(werte) for name, werte in felder.items()}
        zeile = uebersetze("Linie: Median der Plätze je Terz, Band: 10 bis 90 % der Plätze")
        zeichne = zeichne_nachhallzeit if art == "nachhallzeit" else zeichne_frequenzgang
        zeichne(
            {name: median for name, (median, _) in kurven.items()}, pfad, titel,
            ("T30; " if art == "nachhallzeit" else "") + zeile + self._ohne_flaechen(kurven),
            streuung={name: band for name, (_, band) in kurven.items()},
        )  # fmt: skip

    def _ohne_flaechen(self, gezeigt) -> str:
        """Zusatz, der die fehlenden Publikumsflaechen nennt."""
        fehlen = ", ".join(name for name in self.publikum if name not in gezeigt)
        return uebersetze("; ohne {flaechen}", flaechen=fehlen) if fehlen else ""

    def _gegenueber(self, vergleich: "Projekt", ergebnis: str, groesse, band_hz, bewertung=None):
        """Werte je Platz hier und in der Variante, Beschriftung und Vorgaben wie bei `_werte`."""
        e, anderes = self._kartenergebnis(ergebnis), vergleich._kartenergebnis(ergebnis)
        flaeche, andere = self.ergebnisort(e), vergleich.ergebnisort(anderes)
        if not np.array_equal(flaeche.punkte_m, andere.punkte_m):
            raise ValueError("Die Varianten haben verschiedene Plätze")
        werte, was, vorgaben = self._werte(e, groesse, band_hz, bewertung)
        gegen = vergleich._werte(anderes, groesse, band_hz, bewertung)[0]
        if groesse in (None, "pegel") and band_hz is None and bewertung is None:
            was = was.split(", ")[0]
        if groesse == "sti" and self.sprache != vergleich.sprache:
            was = "STI"  # jede Variante gilt mit ihren eigenen Bedingungen
        if vorgaben:
            vorgaben["stufe"] = 1.0 if groesse in (None, "pegel") else vorgaben["stufe"]
        eigene = None if callable(groesse) else self.darstellung.get(groesse or "pegel")
        if eigene is not None and eigene.differenzstufe is not None:
            vorgaben["stufe"] = eigene.differenzstufe
        return werte, gegen, was, vorgaben

    def zeichne_vergleich(
        self, ergebnis: str, varianten: "Projekt | Sequence[Projekt]", pfad: str | Path, **angaben
    ):
        """Karten dieses Projekts und der Varianten nebeneinander, dazu ihre Kennwerte.

        Die Ergebnisse muessen gleich heissen und aktuell sein. angaben: groesse, band_hz,
        bewertung, titel, spalten, tabelle, ziel, stufe usw. wie bei `vergleich.zeichne_vergleich`.
        """
        from akufora.vergleich import zeichne_vergleich  # braucht seinerseits dieses Modul

        zeichne_vergleich(self._mit(varianten), ergebnis, pfad, **angaben)

    def vergleichswerte(
        self, ergebnis: str, varianten: "Projekt | Sequence[Projekt]"
    ) -> dict[str, dict[str, float]]:
        """Mittlere Kennwerte je Variante, siehe `vergleich.vergleichswerte`."""
        from akufora.vergleich import vergleichswerte  # braucht seinerseits dieses Modul

        return vergleichswerte(self._mit(varianten), ergebnis)

    def exportiere_vergleich(
        self, ergebnis: str, varianten: "Projekt | Sequence[Projekt]", pfad: str | Path,
        sprache: str = "de",
    ):  # fmt: skip
        """Kennwerte je Variante als CSV, siehe `vergleich.exportiere_vergleich`."""
        from akufora.vergleich import exportiere_vergleich  # braucht seinerseits dieses Modul

        exportiere_vergleich(self._mit(varianten), ergebnis, pfad, sprache)

    def _mit(self, varianten) -> list["Projekt"]:
        return [self, *([varianten] if isinstance(varianten, Projekt) else varianten)]

    def kartenwerte(
        self,
        ergebnis: str,
        groesse: str = "pegel",
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
    ) -> np.ndarray:
        """Eine Groesse je Platz eines Ergebnisses, Form (P,).

        groesse: "pegel", "t20", "t30", "edt" (s), "c50", "c80" (dB), "d50", "ts" (ms), "g" (dB,
            nur mit einer aktiven Quelle), "sti", "sprachpegel" (beide siehe `sprache`),
            "echo_sprache" oder "echo_musik" (siehe `echo.echo_kriterium`, Karten schraffieren
            Plaetze mit hoerbarem Echo). Alle ausser dem Pegel brauchen ein Ergebnis mit
            "energie_zeit_kurve" oder "impulsantwort".
        band_hz: Nennfrequenz einer Terz oder unterste und oberste Terz eines Bereichs, etwa
            (63, 125): beim Pegel die Energiesumme, sonst das Mittel der Terzwerte. Ohne Angabe das
            Mittel der Oktaven 500 Hz und 1 kHz, beim Pegel der Summenpegel.
        bewertung: "A" oder "Z" (unbewertet) fuer den Pegel. Ohne Angabe A beim Summenpegel und Z
            mit band_hz oder beim Verfahren "wellen".
        """
        self._pruefe_aktuell(ergebnis)
        return self._werte(self.ergebnisse[ergebnis], groesse, band_hz, bewertung)[0]

    def _werte(self, e: Ergebnis, groesse, band_hz, bewertung=None) -> tuple[np.ndarray, str, dict]:
        """Werte je Platz, ihre Beschriftung und Vorgaben fuer Einheit und Stufe."""
        if callable(groesse):
            if band_hz is not None or bewertung is not None:
                raise ValueError("band_hz und bewertung gelten nicht für eine eigene Funktion")
            _pruefe_rohdaten(e)
            return groesse(e.daten), "", {}
        groesse = groesse or "pegel"
        art = finde_groesse(groesse)
        if bewertung is not None and groesse != "pegel":
            raise ValueError("bewertung gilt nur für den Pegel")
        self._pruefe_groesse(e, groesse, band_hz)
        if groesse == "pegel" and band_hz is None and bewertung is None:
            return *_summenpegel(e), {}
        if groesse == "pegel":
            werte, text = pegel_im_bereich(_terzpegel(e), band_hz, bewertung or "Z")
        elif art.echo:
            werte, text = self._echos(e, art.echo)[0], beschrifte(groesse, None, self.sprache)
        else:
            quellen = list(self.aktive_quellen().values())
            werte = _auswertung(e).groesse(groesse, band_hz, quellen, self.sprache)
            text = beschrifte(groesse, band_hz, self.sprache)
        if not np.isfinite(werte).any():
            raise ValueError(f"{text}: an keinem Platz auswertbar")
        return werte, text, {"einheit": art.einheit, "stufe": art.stufe}

    def werte_aus(self, ergebnis: str) -> Auswertung:
        """Alle Groessen eines Ergebnisses mit Nachhall; nur beim ersten Mal kostet das Zeit."""
        return _auswertung(self.ergebnisse[ergebnis])

    def pruefe_groesse(self, ergebnis: str, groesse: str, band_hz: Frequenzwahl | None = None):
        """ValueError mit dem Grund, wenn `kartenwerte` das nicht liefern kann; rechnet nichts."""
        self._pruefe_groesse(self._kartenergebnis(ergebnis), groesse, band_hz)

    def _pruefe_groesse(self, e: Ergebnis, groesse: str, band_hz: Frequenzwahl | None):
        if groesse == "pegel":
            return
        if not e.mit_nachhall:
            wofuer = "Echos brauchen" if finde_groesse(groesse).echo else "Diese Größe braucht"
            raise ValueError(f'{wofuer} ein Ergebnis mit "energie_zeit_kurve" oder "impulsantwort"')
        mit_blick = getattr(e.daten, "seitlich_pa2", None) is not None
        if not e.mit_rohdaten:
            mit_blick = e.auswertung.seitlich is not None
        pruefe_groesse(groesse, band_hz, list(self.aktive_quellen().values()), mit_blick)
        art = finde_groesse(groesse).echo
        if art and (e.auswertung is None or e.auswertung.echos is None):
            _pruefe_rohdaten(e)
            echo_kriterium(waehle(e.daten, slice(0, 1)), art)  # ein Platz zeigt, ob es geht

    def stelle_sprachpegel_ein(self, ergebnis: str, pegel_dba: float, platz: str | None = None):
        """Setzt `sprache` so, dass Sprache am Platz mit pegel_dba ankommt.

        ergebnis: mit "energie_zeit_kurve" oder "impulsantwort". platz: Name eines Hoerplatzes
        darin; ohne Angabe gilt das energetische Mittel aller Plaetze des Ergebnisses.
        """
        mittel = self.sprachpegel_gegen_1m_db(ergebnis, platz)
        self.sprache = replace(self.sprache, sprachpegel_1m_dba=float(pegel_dba - mittel))

    def sprachpegel_gegen_1m_db(self, ergebnis: str, platz: str | None = None) -> float:
        """Pegel der Sprache am Platz minus dem in 1 m vor der lautesten Box, in dB.

        Angaben wie bei `stelle_sprachpegel_ein`.
        """
        self._pruefe_aktuell(ergebnis)
        e = self.ergebnisse[ergebnis]
        nummern = list(self._platznummern(e, platz).values())
        probe = Sprachsituation(sprachpegel_1m_dba=0.0)
        quellen = list(self.aktive_quellen().values())
        if not e.mit_nachhall:
            _energiekurve(e, nummern)  # nennt den Grund
        ist = _auswertung(_teil(e, nummern)).groesse("sprachpegel", None, quellen, probe)
        if not np.isfinite(ist).any():
            raise ValueError("An diesen Plätzen kommt keine Sprache an")
        return float(10 * np.log10(np.nanmean(10 ** (ist / 10))))

    def echos(self, ergebnis: str, art: str = "sprache") -> dict[str, Echo]:
        """Plaetze mit hoerbarem Echo nach Dietsch und Kraak, das staerkste zuerst.

        ergebnis: mit "energie_zeit_kurve" oder "impulsantwort". art: "sprache" oder "musik".
        Woher das Echo kommt, zeigt `reflexionswege` mit ab_ms und bis_ms um zeit_ms.
        """
        self._pruefe_aktuell(ergebnis)
        e = self.ergebnisse[ergebnis]
        werte, zeiten = self._echos(e, art)
        nummern = self._platznummern(e, None)
        orte = list(self.punkte_m.values())
        if e.flaeche or e.schnitt:
            orte = self.ergebnisort(e).punkte_m
        funde = {
            platz: Echo(float(werte[i]), float(zeiten[i] * 1e3), tuple(map(float, orte[i])))
            for platz, i in nummern.items()
            if werte[i] > echoart(art).grenze
        }
        return dict(sorted(funde.items(), key=lambda f: -f[1].wert))

    def flatterechos(self, ab_db: float = 0.0) -> list[Flatterecho]:
        """Parallele Flaechen mit Flatterecho, das staerkste zuerst; braucht kein Ergebnis.

        Siehe `flatterecho.flatterechos`. Zum Nachsehen mitte_m als Hoerplatz eintragen.
        """
        if self.raum is None:
            raise ValueError("Flatterechos brauchen einen Raum")
        return flatterechos(self.rechenraum, self.luft, ab_db)

    def nachhallhinweis(self, ergebnis: str | None = None) -> Nachhallhinweis | None:
        """Hinweis auf ungleichmaessigen Nachhall, siehe `gleichmaessigkeit`; None, wenn er passt.

        ergebnis: auch dessen T30 mit Eyring vergleichen, dazu muss es Kurven enthalten und zum
        Modell passen. None auch ohne Raum mit geschlossener Huelle.
        """
        raum = self.rechenraum
        if raum is None or raum.pruefe():
            return None
        if ergebnis is None:
            return nachhallhinweis(raum, self.luft)
        if not self.ist_aktuell(ergebnis):
            return None
        t30_s = self.werte_aus(ergebnis).groesse("t30", None, ())
        gueltig = t30_s[np.isfinite(t30_s)]
        return nachhallhinweis(raum, self.luft, float(gueltig.mean()) if len(gueltig) else None)

    def _echos(self, e: Ergebnis, art: str) -> tuple[np.ndarray, np.ndarray]:
        if not e.mit_nachhall:
            raise ValueError(
                'Echos brauchen ein Ergebnis mit "energie_zeit_kurve" oder "impulsantwort"'
            )
        noetig = noetige_strahlen(self.raum.volumen_m3, e.angaben["radius_m"])
        if e.angaben["strahlen"] < noetig:
            warnings.warn(
                "Zu wenige Strahlen: Lücken im Nachhall können Echos vortäuschen. Mit "
                f"mindestens {noetig} Strahlen oder größerem radius_m neu berechnen",
                stacklevel=3,
            )
        nr = list(ECHOARTEN).index(art) if art in ECHOARTEN else None
        if nr is None or (echos := _auswertung(e).echos) is None:
            _pruefe_rohdaten(e)
            return echo_kriterium(e.daten, art)  # nennt den Grund
        return echos[:, nr, 0], echos[:, nr, 1]

    def ankunftszeiten_ms(
        self,
        quellen: str | Sequence[str] | None = None,
        bezug: str | Sequence[str] | None = None,
        flaeche: str | None = None,
        schnitt: str | None = None,
    ) -> np.ndarray:
        """Wann der Direktschall an jedem Platz ankommt, sofort berechnet, Form (P,).

        quellen: Zeit der fruehesten dieser Quellen ab dem Signal, einschliesslich Verzoegerung;
            ohne Angabe alle aktiven.
        bezug: dann die Zeit nach der fruehesten dieser Quellen, negativ fuer frueher.
        flaeche, schnitt: ohne Angabe gelten die Hoerplaetze.
        nan, wo Direktschall fehlt, auch hinter Hindernissen.
        """
        if flaeche is None and schnitt is None:
            punkte = list(self.punkte_m.values())
        else:
            punkte = self._ort(flaeche, schnitt).punkte_m

        def erste(namen):
            aktive = list(self._gewaehlte(namen).values())
            return erste_ankunft_s(ankunftszeiten_s(aktive, punkte, self.raum, self.luft)) * 1e3

        return erste(quellen) - (erste(bezug) if bezug is not None else 0.0)

    def _alle_plaetze(self, flaechen: Sequence[str] | None) -> np.ndarray:
        """Plaetze der Publikumsflaechen; ohne Angabe alle, bei leerer Liste die Hoerplaetze."""
        namen = list(self.publikum) if flaechen is None else flaechen
        orte = [self._ort(n, None).punkte_m for n in namen] or [list(self.punkte_m.values())]
        punkte = np.concatenate(orte)
        if not len(punkte):
            raise ValueError("Es braucht mindestens eine Publikumsfläche oder einen Hörplatz")
        return punkte

    def schlage_delays_vor(
        self,
        bezug: str | Sequence[str],
        andere: Sequence[str],
        flaechen: Sequence[str] | None = None,
        nach_ms: float = 0.0,
    ) -> dict[str, Delayvorschlag]:
        """Delays fuer andere, damit sie nach_ms nach dem Bezug ankommen; aendert nichts.

        Namen von Quellen und Gruppen, bei Gruppen gilt der Vorschlag fuer die ganze Gruppe.
        flaechen: ohne Angabe alle Publikumsflaechen, bei leerer Liste die Hoerplaetze.
        """
        objekte = {**self.quellen, **self.gruppen}
        self._pruefe_namen(andere)
        return schlage_delays_vor(
            list(self._gewaehlte(bezug).values()),
            {n: self._klingende(n) for n in andere},
            self._alle_plaetze(flaechen),
            self.raum,
            self.luft,
            nach_ms / 1e3,
            {n: objekte[n].verzoegerung_s for n in andere},
        )

    def schlage_ausrichtung_vor(
        self, quellen: Sequence[str] | None = None, flaechen: Sequence[str] | None = None
    ) -> Ausrichtvorschlag:
        """Azimut und Neigung einzelner Quellen fuer gleichmaessigen Direktschall; aendert nichts.

        Die uebrigen aktiven Quellen und alle Gruppen bleiben, wie sie sind, und zaehlen mit.
        """
        aktive = self.aktive_quellen()
        namen = [n for n in self.quellen if n in aktive] if quellen is None else list(quellen)
        if falsch := [n for n in namen if n not in self.quellen or n not in aktive]:
            raise ValueError(f"Nicht einzeln auszurichten oder stumm: {', '.join(falsch)}")
        return schlage_ausrichtung_vor(
            {n: self.quellen[n] for n in namen},
            [q for n, q in aktive.items() if n not in namen],
            self._alle_plaetze(flaechen),
            self.raum,
            self.luft,
        )

    def _klingende(self, name: str) -> list[Quelle]:
        """Aktive Quellen eines Lautsprechers oder einer Gruppe."""
        aktive = self.aktive_quellen()
        namen = self._elemente(name) if name in self.gruppen else [name]
        if not (da := [aktive[n] for n in namen if n in aktive]):
            raise ValueError(f"Quellen sind stumm: {name}")
        return da

    def zeichne_ankunftszeit(
        self,
        pfad: str | Path,
        flaeche: str | None = None,
        schnitt: str | None = None,
        quellen: str | Sequence[str] | None = None,
        bezug: str | Sequence[str] | None = None,
        titel: str | None = None,
        farbskala: Farbskala | str | None = None,
        **angaben,
    ):
        """Karte zu `ankunftszeiten_ms` auf einer Publikumsflaeche oder Schnittebene.

        Mit bezug trennt eine Linie bei 0 ms die Plaetze, an denen quellen zuerst ankommen.
        angaben: stufe, ziel usw. wie bei `karte.zeichne_karte`.
        """
        ort = self._ort(flaeche, schnitt)
        werte = self.ankunftszeiten_ms(quellen, bezug, flaeche, schnitt)
        da = np.isfinite(werte)
        if not da.any():
            raise ValueError("An keinem Platz kommt Direktschall dieser Quellen an")
        if titel is None:
            namen = self._kurznamen(quellen)
            if bezug is None:
                text = uebersetze("Ankunftszeit des Direktschalls ({quellen})", quellen=namen)
            else:
                text = uebersetze(
                    "Direktschall von {quellen} nach {bezug}",
                    quellen=namen, bezug=self._kurznamen(bezug),
                )  # fmt: skip
            titel = f"{flaeche or schnitt}: {text}"
        spanne = np.ptp(werte[da])
        stufe = next((s for s in (1.0, 2.0, 5.0, 10.0, 20.0, 50.0) if spanne <= 7 * s), 100.0)
        vorgaben = {"einheit": "ms", "stufe": stufe}
        if bezug is not None:
            vorgaben["isolinien"] = [0.0]
        zeichne_karte(
            ort, werte, pfad, titel, farbskala=self._farbskala(farbskala),
            **{
                **vorgaben, "quellen": self.aktive_quellen(), "raum": self.raum,
                "symbole": self._symbole(), **angaben,
            },
        )  # fmt: skip

    def zeichne_ansicht(
        self,
        pfad: str | Path,
        ergebnisse: str | Sequence[str] = (),
        groesse: Callable | str | None = None,
        von_platz: str | None = None,
        plaetze: bool | Sequence[str] = False,
        titel: str | None = None,
        farbskala: Farbskala | str | None = None,
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
        **angaben,
    ):
        """3D-Ansicht des Raums mit aktiven Quellen und Karten.

        ergebnisse: Namen von Ergebnissen auf Publikumsflaechen oder Schnittebenen; alle teilen
            eine Farbskala. Uebrige Publikumsflaechen erscheinen als Umriss.
        groesse, band_hz, bewertung: wie bei `zeichne_differenz`, ohne Angabe der Summenpegel.
        von_platz: Blick von diesem Hoerplatz, ohne blickziel_m zur Mitte der aktiven Quellen.
        plaetze: Hoerplaetze einzeichnen, alle oder die genannten.
        farbskala: wie bei `zeichne_karte`.
        angaben: ansicht, ohne, ziellinien, wege, ballon_hz, stufe usw. wie bei
            `ansicht.zeichne_ansicht`.
        """
        if self.raum is None:
            raise ValueError("Eine 3D-Ansicht braucht einen Raum")
        quellen = self.aktive_quellen()
        flaechen, _, unterzeile, vorgaben = self._karten_im_raum(
            ergebnisse, groesse, band_hz, bewertung
        )
        if von_platz is not None:
            if von_platz not in self.punkte_m:
                raise ValueError(f"Hörplatz '{von_platz}' gibt es nicht")
            angaben["auge_m"] = self.punkte_m[von_platz]
            if "blickziel_m" not in angaben:
                if not quellen:
                    raise ValueError("Ohne aktive Quelle braucht der Blick ein blickziel_m")
                angaben["blickziel_m"] = np.mean([q.position_m for q in quellen.values()], axis=0)
        vorgaben |= self._darstellung(groesse, angaben) if ergebnisse else {}
        if titel is None:
            titel = self.name
            if von_platz is not None:
                titel = uebersetze("{projekt}: Blick von {platz}", projekt=titel, platz=von_platz)
        angaben = {"unterzeile": _mit_ballon(unterzeile, angaben), **vorgaben, **angaben}
        angaben.setdefault("symbole", self._symbole())
        angaben.setdefault("platznummern", self.platznummern())
        if ergebnisse:
            angaben["farbskala"] = self._farbskala(farbskala, groesse)
        zeichne_ansicht(
            self.raum, pfad, titel, flaechen, quellen,
            {n: p for n, p in self._plaetze(plaetze).items() if n != von_platz},
            **angaben,
        )  # fmt: skip

    def exportiere_gltf(
        self,
        pfad: str | Path,
        ergebnisse: str | Sequence[str] = (),
        groesse: Callable | str | None = None,
        plaetze: bool | Sequence[str] = True,
        titel: str | None = None,
        farbskala: Farbskala | str | None = None,
        band_hz: Frequenzwahl | None = None,
        bewertung: str | None = None,
        **angaben,
    ):
        """3D-Modell zum Drehen und Zoomen in anderen Programmen, als .glb-Datei.

        Inhalt und Parameter wie bei `zeichne_ansicht`, ohne Blickrichtung; angaben: ohne,
        ziellinien, wege, ballon_hz, unterzeile, stufe usw. wie bei `export_gltf.speichere_gltf`.
        """
        if self.raum is None:
            raise ValueError("Ein 3D-Modell braucht einen Raum")
        flaechen, namen, unterzeile, vorgaben = self._karten_im_raum(
            ergebnisse, groesse, band_hz, bewertung
        )
        vorgaben |= self._darstellung(groesse, angaben) if ergebnisse else {}
        angaben = {"unterzeile": _mit_ballon(unterzeile, angaben), **vorgaben, **angaben}
        angaben.setdefault("symbole", self._symbole())
        if ergebnisse:
            angaben["farbskala"] = self._farbskala(farbskala, groesse)
        speichere_gltf(
            self.raum, pfad, titel or self.name, flaechen, self.aktive_quellen(),
            self._plaetze(plaetze), namen=namen, **angaben,
        )  # fmt: skip

    def erstelle_report(self, pfad: str | Path, ergebnisse: Sequence[str] | None = None, **angaben):
        """PDF mit Raum, Lautsprechern, Materialien, Karten, Kennwerten und Diagrammen.

        ergebnisse: ohne Angabe alle, die noch zum Modell passen. angaben: titel, bearbeiter,
        karten, ansicht, weitere_bilder und sprache ("de" oder "en") wie bei
        `report.erstelle_report`.
        """
        from akufora.report import erstelle_report  # braucht seinerseits dieses Modul

        erstelle_report(self, pfad, ergebnisse, **angaben)

    def exportiere_csv(self, ergebnis: str, pfad: str | Path, art: str = "uebersicht", **angaben):
        """Ergebnis als Tabelle fuer Excel; Arten "uebersicht", "terzwerte" und "frequenzgang".

        angaben: plaetze und sprache wie bei `export_daten.exportiere_csv`.
        """
        from akufora.export_daten import exportiere_csv  # braucht seinerseits dieses Modul

        exportiere_csv(self, ergebnis, pfad, art, **angaben)

    def ohrantworten(
        self, ergebnis: str, platz: str, blick: str | None = None, kopf: Kopf | None = None
    ) -> np.ndarray:
        """Impulsantworten fuer linkes und rechtes Ohr (2, T) in Pa, zum Anhoeren mit Kopfhoerer.

        ergebnis: Impulsantwort an den Hoerplaetzen.
        blick: Quelle oder Gruppe, zu der man schaut; ohne Angabe zur Mitte aller aktiven.
        kopf: `lade_kopf` fuer gemessene HRTF, ohne Angabe der berechnete `Kugelkopf`.
        """
        if ergebnis not in self.ergebnisse:
            raise ValueError(f"Ergebnis '{ergebnis}' gibt es nicht")
        self._pruefe_aktuell(ergebnis)
        e = self.ergebnisse[ergebnis]
        if not isinstance(e.daten, Impulsantwort) or platz not in e.punkte:
            raise ValueError(f"Für '{platz}' gibt es in '{ergebnis}' keine Impulsantwort")
        punkt = np.asarray(self.punkte_m[platz], dtype=float)
        return ohrantworten(
            e.daten,
            e.punkte.index(platz),
            list(self.aktive_quellen().values()),
            punkt,
            self.rechenraum,
            e.angaben["spiegelordnung"],
            self._blickziel(blick) - punkt,
            kopf,
            self.luft,
        )

    def _blickziel(self, blick: str | None) -> np.ndarray:
        """Mitte der Quelle oder Gruppe, ohne Angabe die aller aktiven."""
        return np.mean([q.position_m for q in self._gewaehlte(blick).values()], axis=0)

    def exportiere_wav(self, ergebnis: str, ordner: str | Path, **angaben) -> dict[str, Path]:
        """Impulsantworten als WAV-Dateien mit gemeinsamem Bezug, dazu eine Tabelle.

        angaben: plaetze und sprache wie bei `export_daten.exportiere_wav`.
        """
        from akufora.export_daten import exportiere_wav  # braucht seinerseits dieses Modul

        return exportiere_wav(self, ergebnis, ordner, **angaben)

    def exportiere_sofa(self, ergebnis: str, pfad: str | Path, **angaben):
        """Impulsantworten mit Orten in Pa als SOFA-Datei (AES69, SingleRoomSRIR).

        angaben: plaetze, lizenz und organisation wie bei `export_sofa.exportiere_sofa`.
        """
        from akufora.export_sofa import exportiere_sofa  # braucht seinerseits dieses Modul

        exportiere_sofa(self, ergebnis, pfad, **angaben)

    def _karten_im_raum(
        self, ergebnisse: str | Sequence[str], groesse, band_hz, bewertung
    ) -> tuple[list[tuple], list[str], str, dict]:
        """Flaechen mit Werten (None ohne Ergebnis), ihre Namen, Beschriftung und Vorgaben."""
        ergebnisse = [ergebnisse] if isinstance(ergebnisse, str) else list(ergebnisse)
        orte: dict[tuple[str, str], tuple] = {}
        was, vorgaben = set(), {}
        for name in ergebnisse:
            e = self._kartenergebnis(name)
            ort = (e.flaeche, e.schnitt)
            if ort in orte:
                raise ValueError(f"Mehrere Ergebnisse für '{e.flaeche or e.schnitt}'")
            werte, text, vorgaben = self._werte(e, groesse, band_hz, bewertung)
            was |= {text} if text else set()
            orte[ort] = (self.ergebnisort(e), werte)
        if len(was) > 1:
            raise ValueError(f"Ergebnisse passen nicht zusammen: {'; '.join(sorted(was))}")
        for name, flaeche in self.publikum.items():
            orte.setdefault((name, ""), (flaeche, None))
        unterzeile = f"{', '.join(ergebnisse)}: {was.pop()}" if was else ""
        return list(orte.values()), [f or s for f, s in orte], unterzeile, vorgaben

    def _kartenergebnis(self, name: str) -> Ergebnis:
        e = self.ergebnisse[name]
        if not (e.flaeche or e.schnitt):
            raise ValueError(
                f"Ergebnis '{name}' gilt nicht für eine Publikumsfläche oder Schnittebene"
            )
        self._pruefe_aktuell(name)
        return e

    def _pruefe_aktuell(self, name: str):
        if not self.ist_aktuell(name):
            raise Veraltet(name, self.name)

    def zeichne_diagramm(
        self,
        ergebnis: str,
        pfad: str | Path,
        art: str = "frequenzgang",
        plaetze: str | int | Sequence[str | int] | None = None,
        aufloesung: str | None = None,
        titel: str | None = None,
        **angaben,
    ):
        """Diagramm zu einem oder mehreren Plaetzen eines Ergebnisses.

        art: "frequenzgang" (jedes Ergebnis), "nachhallzeit" (ein Platz: T30, T20 und EDT; mehrere:
            T30), "energie_zeit_kurve" (ein Platz) oder "impulsantwort" (ein Platz). Nachhallzeit
            und Energie-Zeit-Kurve gehen mit den Verfahren "energie_zeit_kurve" und
            "impulsantwort".
        plaetze: Namen der Hoerplaetze, bei Publikumsflaechen und Schnittebenen Nummern der
            Rasterplaetze ab 0; ohne Angabe alle.
        aufloesung: "terz", "oktave" oder beim Frequenzgang einer Impulsantwort "fein" (dort
            Standard, 1/12 Oktave).
        angaben: weitere Parameter der Zeichenfunktion, siehe `diagramm`.
        """
        e = self.ergebnisse[ergebnis]
        self._pruefe_aktuell(ergebnis)
        nummern = self._platznummern(e, plaetze)
        einer = next(iter(nummern)) if len(nummern) == 1 else None
        if art not in _DIAGRAMME:
            raise ValueError(f"Diagramm '{art}' gibt es nicht: {', '.join(_DIAGRAMME)}")
        titel = titel or f"{uebersetze(_DIAGRAMME[art])}: {f'{einer}, ' if einer else ''}{ergebnis}"
        if art in {"impulsantwort", "energie_zeit_kurve"}:
            if einer is None:
                raise ValueError(f"Diagramm '{art}' zeigt genau einen Platz, plaetze angeben")
            if aufloesung is not None:
                raise ValueError(f"Diagramm '{art}' hat keine aufloesung")
            if art == "impulsantwort":
                _pruefe_rohdaten(e)
                if not isinstance(e.daten, Impulsantwort):
                    raise ValueError(f"Ergebnis '{ergebnis}' enthält keine Impulsantwort")
                zeichne_impulsantwort(e.daten, pfad, titel, nummern[einer], **angaben)
            else:
                kurve = _energiekurve(e, list(nummern.values()))
                zeichne_energie_zeit_kurve(kurve, pfad, titel, **angaben)
            return
        fein = art == "frequenzgang" and isinstance(e.daten, Impulsantwort)
        aufloesung = aufloesung or ("fein" if fein else "terz")
        if aufloesung not in {"terz", "oktave", *(["fein"] if fein else [])}:
            raise ValueError(f"Auflösung '{aufloesung}' gibt es hier nicht")
        if art == "frequenzgang":
            teil = _teil(e, list(nummern.values()))
            if aufloesung == "fein":
                f, pegel = teil.daten.pegel_db()
                kurven = {name: (f, p) for name, p in zip(nummern, pegel, strict=True)}
            else:
                kurven = dict(zip(nummern, _terzpegel(teil), strict=True))
            if aufloesung == "oktave":
                kurven = {name: _oktavpegel(p) for name, p in kurven.items()}
            if einer is not None and "unterzeile" not in angaben:
                summe, was = _summenpegel(teil)
                angaben["unterzeile"] = f"{was}: {zahlentext(f'{summe[0]:.1f}')} dB"
            zeichne_frequenzgang(kurven, pfad, titel, **angaben)
            return
        if aufloesung == "oktave" or not e.mit_nachhall:
            kurve = _energiekurve(e, list(nummern.values()))
            k = kennwerte(replace(kurve, energie_pa2=oktavenergie(kurve.energie_pa2)))
            zeiten_s = {"T30": k.t30_s, "T20": k.t20_s, "EDT": k.edt_s}
        else:
            werte = _auswertung(_teil(e, list(nummern.values())))
            zeiten_s = {n: werte.je_terz(n.lower() + "_s") for n in ("T30", "T20", "EDT")}
        if einer is not None:
            kurven = {name: zeit[0] for name, zeit in zeiten_s.items()}
        else:
            kurven = dict(zip(nummern, zeiten_s["T30"], strict=True))
            angaben = {"unterzeile": "T30", **angaben}
        if aufloesung == "oktave":
            kurven = {name: (oktavmitten(), werte) for name, werte in kurven.items()}
        zeichne_nachhallzeit(kurven, pfad, titel, **angaben)

    def _platznummern(self, e: Ergebnis, plaetze) -> dict[str, int]:
        """Name und Nummer der gewaehlten Plaetze eines Ergebnisses."""
        anzahl = e.platzzahl
        if plaetze is None:
            plaetze = e.punkte or range(anzahl)
        elif isinstance(plaetze, str | int):
            plaetze = [plaetze]
        nummern = {}
        for platz in plaetze:
            if platz in e.punkte:
                nummern[platz] = e.punkte.index(platz)
            elif not e.punkte and not isinstance(platz, str) and 0 <= platz < anzahl:
                name = uebersetze("{ort}, Platz {nummer}", ort=e.flaeche or e.schnitt, nummer=platz)
                nummern[name] = int(platz)
            else:
                raise ValueError(f"Platz '{platz}' gibt es in diesem Ergebnis nicht")
        if not nummern:
            raise ValueError("Mindestens ein Platz nötig")
        return nummern

    def _plaetze(self, wahl: bool | Sequence[str]) -> dict[str, Sequence[float]]:
        if isinstance(wahl, bool):
            return dict(self.punkte_m) if wahl else {}
        namen = [wahl] if isinstance(wahl, str) else wahl
        if fehlt := [n for n in namen if n not in self.punkte_m]:
            raise ValueError(f"Hörplatz gibt es nicht: {', '.join(fehlt)}")
        return {n: self.punkte_m[n] for n in namen}

    def reflexionswege(
        self,
        platz: str,
        ordnung: int = 2,
        quellen: str | Sequence[str] | None = None,
        **angaben,
    ) -> list[Weg]:
        """Schallwege zu einem Hoerplatz fuer `zeichne_ansicht` und `exportiere_gltf`.

        Sofort berechnet. Mit denselben Angaben stimmen die Nummern mit denen von
        `zeichne_reflektogramm` ueberein.

        quellen: nur diese Lautsprecher, ohne Angabe alle aktiven.
        angaben: band_hz, bis_ms, bereich_db, anzahl, ab_ms und relativ wie bei `wege.waehle_wege`.
        """
        ankuenfte = self._ankuenfte(platz, ordnung, quellen)
        return waehle_wege(ankuenfte, self.rechenraum, **angaben).wege

    def _ankuenfte(self, platz: str, ordnung: int, quellen) -> dict[str, list[Ankunft]]:
        if self.raum is None:
            raise ValueError("Reflexionen brauchen einen Raum")
        if platz not in self.punkte_m:
            raise ValueError(f"Hörplatz '{platz}' gibt es nicht")
        return {
            name: reflektogramm(q, self.punkte_m[platz], self.rechenraum, ordnung, self.luft)
            for name, q in self._gewaehlte(quellen).items()
        }

    def _gewaehlte(self, quellen: str | Sequence[str] | None) -> dict[str, Quelle]:
        """Aktive Quellen, alle oder die genannten; ein Gruppenname steht fuer alle Elemente."""
        aktive = self.aktive_quellen()
        if quellen is None:
            return aktive
        namen = [quellen] if isinstance(quellen, str) else quellen
        self._pruefe_namen(namen)
        namen = [e for n in namen for e in (self._elemente(n) if n in self.gruppen else [n])]
        if stumm := [n for n in namen if n not in aktive]:
            raise ValueError(f"Quellen sind stumm: {', '.join(stumm)}")
        return {n: aktive[n] for n in namen}

    def _kurznamen(self, quellen: str | Sequence[str] | None) -> str:
        """Namen fuer Titel; Gruppen stehen fuer ihre Elemente."""
        if quellen is not None:
            return quellen if isinstance(quellen, str) else ", ".join(quellen)
        zu_gruppe = {e: g for g in self.gruppen for e in self._elemente(g)}
        return ", ".join(dict.fromkeys(zu_gruppe.get(n, n) for n in self.aktive_quellen()))

    def lautsprechernummern(self) -> dict[str, int]:
        """Nummern in Bildern und Listen: erst einzelne Quellen, dann Gruppen, auch stumme."""
        return {name: nr for nr, name in enumerate([*self.quellen, *self.gruppen], 1)}

    def platznummern(self) -> dict[str, int]:
        """Nummern der Hoerplaetze; in Bildern stehen sie als Buchstaben, 1 ist A."""
        return {name: nr for nr, name in enumerate(self.punkte_m, 1)}

    def _symbole(self) -> dict[str, Symbol]:
        """Zeichenangaben je Quelle: Elemente einer Gruppe teilen sich Beschriftung und Nummer."""
        nummern = self.lautsprechernummern()
        symbole = {
            name: Symbol(name, gehaeuse=self.gehaeuse_von(q.lautsprecher), nummer=nummern[name])
            for name, q in self.quellen.items()
        }
        for name, gruppe in self.gruppen.items():
            if isinstance(gruppe, LineArray):
                g = self.gehaeuse_von(gruppe.element.lautsprecher)
                if g is not None and any(g.bezug_m):  # der Ort ist hier die Mitte der Vorderseite
                    g = replace(g, bezug_m=(0.0, 0.0, 0.0))
                symbol = Symbol(name, gruppe.hoehe_m, g, nummern[name])
                symbole |= dict.fromkeys(self._elemente(name), symbol)
            else:
                boxen = [q.lautsprecher for q in gruppe.quellen.values()]
                for element, box in zip(self._elemente(name), boxen, strict=True):
                    g = self.gehaeuse_von(box)
                    symbole[element] = Symbol(name, gehaeuse=g, nummer=nummern[name])
        return symbole

    def zeichne_reflektogramm(
        self,
        platz: str,
        pfad: str | Path,
        ordnung: int = 2,
        titel: str | None = None,
        quellen: str | Sequence[str] | None = None,
        **angaben,
    ) -> list[tuple[Weg, float, float]]:
        """Direktschall und Reflexionen am Hoerplatz, sofort berechnet.

        ordnung: hoechste Ordnung der Spiegelquellen. quellen: wie bei `reflexionswege`.
        angaben: Band, Zeitbereich usw. wie bei `diagramm.zeichne_reflektogramm`, ebenso das
            Ergebnis.
        """
        if titel is None:
            titel = uebersetze("Reflektogramm: {platz}", platz=platz)
            titel += "" if quellen is None else f" ({self._kurznamen(quellen)})"
        return zeichne_reflektogramm(
            self._ankuenfte(platz, ordnung, quellen),
            pfad,
            titel,
            raum=self.rechenraum,
            **angaben,
        )

    def zeichne_ballon(
        self, quelle: str, pfad: str | Path, titel: str | None = None,
        farbskala: Farbskala | str | None = None, **angaben,
    ):  # fmt: skip
        """Abstrahlung eines Lautsprechers oder einer Gruppe (`fernfeld`) als 3D-Koerper je Terz.

        angaben: baender_hz, bereich_db und ansicht wie bei `richtbild.zeichne_ballon`.
        """
        q, titel = self._richtquelle(quelle, titel)
        zeichne_ballon(q, pfad, titel, farbskala=self._farbskala(farbskala), **angaben)

    def zeichne_polar(self, quelle: str, pfad: str | Path, titel: str | None = None, **angaben):
        """Polardiagramme, auch einer Gruppe; angaben wie bei `richtbild.zeichne_polar`."""
        q, titel = self._richtquelle(quelle, titel)
        zeichne_polar(q, pfad, titel, **angaben)

    def zeichne_richtdiagramm(
        self, quelle: str, pfad: str | Path, titel: str | None = None,
        farbskala: Farbskala | str | None = None, **angaben,
    ):  # fmt: skip
        """Pegel ueber Terz und Winkel, auch einer Gruppe.

        angaben: richtung und bereich_db wie bei `richtbild.zeichne_richtdiagramm`.
        """
        q, titel = self._richtquelle(quelle, titel)
        zeichne_richtdiagramm(q, pfad, titel, farbskala=self._farbskala(farbskala), **angaben)

    def _richtquelle(self, name: str, titel: str | None) -> tuple[Quelle, str]:
        self._pruefe_namen([name])
        gruppe = self.gruppen.get(name)
        if gruppe is not None:
            q = fernfeld(list(gruppe.elemente().values()), self.luft)
        else:
            q = self.alle_quellen()[name]
        if titel is None:
            box = gruppe.element.lautsprecher if isinstance(gruppe, LineArray) else q.lautsprecher
            titel = uebersetze("Richtcharakteristik: {name}", name=name)
            if box is not None:
                titel += f" ({box.name})"
        return q, titel

    def _darstellung(self, groesse, angaben: Mapping | None = None) -> dict:
        """Gespeicherte Vorgaben fuer `karte.zeichne_karte`; angaben: was der Aufrufer festlegt."""
        eigene = None if callable(groesse) else self.darstellung.get(groesse or "pegel")
        if callable(groesse):  # Einheit und uebliche Stufe sind nicht bekannt
            return {}
        eigene = eigene or Darstellung()
        if {"stufe", "grenzen"} & set(angaben or ()):  # sonst gewaennen die festen Grenzen
            eigene = replace(eigene, stufe=None, von=None, bis=None)
            return {**eigene.vorgaben(groesse or "pegel"), "automatisch": False}
        return eigene.vorgaben(groesse or "pegel")

    def _auflagen(self, groesse) -> dict:
        """Gespeicherte Isolinien, Zielbereich und Histogramm, siehe `Darstellung.auflagen`."""
        eigene = None if callable(groesse) else self.darstellung.get(groesse or "pegel")
        return {} if eigene is None else eigene.auflagen()

    def _farbskala(self, wahl: Farbskala | str | None, groesse=None) -> Farbskala | str:
        """groesse: ihre eigene Farbskala aus `darstellung` geht der des Projekts vor."""
        if isinstance(wahl, Farbskala):
            self.farbskalen[wahl.name] = wahl
            return wahl
        if wahl is None and not callable(groesse):
            eigene = self.darstellung.get(groesse or "pegel")
            if eigene is not None and eigene.farbskala is not None:
                return self._farbskala(eigene.farbskala)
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
        zeilen = [z for v in self.varianten for z in v.importierte_daten()]
        for box in (q.lautsprecher for q in self.alle_quellen().values()):
            if box is not None:
                zeilen.append(
                    f"Lautsprecher {box.name} (Hersteller: {box.hersteller or 'unbekannt'}, "
                    f"Lizenz: {box.lizenz or 'unbekannt'})"
                )
                g = self.gehaeuse_von(box)
                if g is not None and g.modell is not None:
                    zeilen.append(f"3D-Modell zu {box.name} ({g.herkunft or 'unbekannt'})")
        stoffe = [f.material for f in self.raum.flaechen] if self.raum else []
        stoffe += [p.material for p in self.publikum.values() if p.material is not None]
        for material in stoffe:
            e = material.eintrag
            if e is not None and (e.hersteller or e.originaldatei or e.importdatum):
                zeilen.append(f"Material {e.name} (Hersteller: {e.hersteller or 'unbekannt'})")
        return list(dict.fromkeys(zeilen))

    def exportiere(
        self,
        pfad: str | Path,
        mit_ergebnissen: bool = True,
        mit_webansicht: bool = False,
        mit_rohdaten: bool = True,
        mit_report: bool = False,
    ):
        """Wie `speichere`, zum Weitergeben: warnt, wenn die Datei importierte Daten enthaelt.

        mit_ergebnissen: False schreibt nur die Eingaben und die Liste der Rechnungen, siehe
            `ohne_ergebnisse`. Das Projekt selbst behaelt seine Ergebnisse.
        mit_webansicht: legt den Saal und alle Karten als 3D-Modelle fuer die Web-Plattform dazu,
            auch ohne Ergebnisse; siehe `webansicht`.
        mit_rohdaten: False laesst bei Publikumsflaechen und Schnittebenen nur Pegel und Kennwerte
            uebrig, siehe `ohne_rohdaten`.
        mit_report: legt mit der Webansicht je Variante mit aktuellen Ergebnissen den Report bei.
        """
        beilagen = {}
        if mit_webansicht:
            from akufora import webansicht

            berichte = {}
            for nr in webansicht.mit_report(self) if mit_report else ():
                stand = [self, *self.varianten][nr]
                aktuell = [n for n in stand.ergebnisse if stand.ist_aktuell(n)]
                with tempfile.TemporaryDirectory() as ordner:
                    ziel = Path(ordner) / "report.pdf"
                    stand.erstelle_report(ziel, aktuell, titel=webansicht.reporttitel(self, nr))
                    berichte[nr] = ziel.read_bytes()
            beilagen = webansicht.erstelle(self, webansicht.moegliche_karten(self), berichte)
        kopie = self if mit_rohdaten else self.ohne_rohdaten()
        (kopie if mit_ergebnissen else self.ohne_ergebnisse()).speichere(pfad, beilagen)
        if daten := self.importierte_daten():
            warnings.warn(
                "Mit dem Projekt werden diese Daten weitergegeben, bitte die Rechte prüfen: "
                + "; ".join(daten),
                stacklevel=2,
            )

    def speichere(
        self,
        pfad: str | Path,
        beilagen: Mapping[str, bytes] | None = None,
        verlauf: Callable[[float], None] | None = None,
    ):
        """Schreibt die Projektdatei samt `varianten`; eine vorhandene bleibt bei Fehlern heil.

        beilagen: weitere Dateien im Archiv, siehe `webansicht.erstelle`.
        verlauf: bekommt laufend den erledigten Anteil, 0 bis 1.
        """
        namen = [self.name, *(v.name for v in self.varianten)]
        if len(set(namen)) < len(namen):
            raise ValueError("Die Varianten brauchen verschiedene Namen")
        if any(v.varianten for v in self.varianten):
            raise ValueError("Varianten dürfen keine eigenen Varianten haben")
        # Jede Datei bekommt eine eigene Kennung, auch wenn sie dieselbe Datei ueberschreibt
        herkunft = [*self.herkunft[1 - HERKUNFT_MAX :], uuid.uuid4().hex]
        menge = sum(_rohgroesse(e) for p in (self, *self.varianten) for e in p.ergebnisse.values())
        stand = _Verlauf(verlauf, menge * (1 + SCHREIBANTEIL))
        _ersetze(Path(pfad), lambda ziel: self._schreibe(ziel, True, beilagen, herkunft, stand))
        self.herkunft = herkunft

    def _schreibe(
        self,
        ziel,
        mit_gehaeusen: bool = True,
        beilagen: Mapping[str, bytes] | None = None,
        herkunft: Sequence[str] = (),
        stand: "_Verlauf | None" = None,
    ):
        """Schreibt das Archiv in eine Datei oder einen Puffer.

        mit_gehaeusen: False fuer Varianten, deren Gehaeuse schon beim Projekt stehen.
        """
        stand = stand or _Verlauf()
        struktur, boxen = self._eingaben(self.quellen, self.raum)
        if self.gruppen:
            self.alle_quellen()  # prueft die Namen
            struktur["gruppen"] = {
                name: _gruppe_als_json(name, g, boxen) for name, g in self.gruppen.items()
            }
        angaben, knappe = {}, {}
        puffer = io.BytesIO()
        with h5py.File(puffer, "w") as datei:
            for nr, (name, e) in enumerate(self.ergebnisse.items()):
                eigene = {"daten", "auswertung", "rechenzeit_s", "raster_m", "fertig_um", "iacc"}
                ziele = angaben if e.mit_rohdaten else knappe
                # eigene stehen anderswo
                ziele[name] = {k: w for k, w in vars(e).items() if k not in eigene}
                ziele[name]["gruppe"] = str(nr)  # Namen duerfen "/" enthalten
                gruppen = []
                if e.mit_rohdaten:
                    gruppen.append(datei.create_group(str(nr)))
                    _schreibe_felder(gruppen[-1], e.daten, stand)
                if e.auswertung is not None:  # eigene Gruppe: Versionen bis 0.1.1 uebergehen sie
                    gruppen.append(datei.create_group(f"{AUSWERTUNG}{nr}"))
                    _schreibe_felder(gruppen[-1], e.auswertung, stand)
                datei.flush()  # erst danach stimmt die gepackte Groesse
                _packgroessen[e.daten] = _packgroesse(gruppen)
        version = 3 if self.varianten else 2 if self.gruppen else 1
        if any(d.auflagen() for d in self.darstellung.values()):
            version = 4
        if any(d.stufenzahl for d in self.darstellung.values()):
            version = 5
        if any(s.abstand_m for s in self.schnitte.values()):
            version = 6
        if any(p.material is not None for p in self.publikum.values()):
            version = 7  # fruehere wuerden sonst mit dem blanken Boden rechnen
        if any(d.toleranzband and d.toleranzband.bezug for d in self.darstellung.values()):
            version = 8
        kopf = {"format": FORMAT, "version": version}
        kopf |= {"programmversion": _programmversion()}
        kopf |= {"name": self.name, "beschreibung": self.beschreibung}
        if self.farbskala not in {None, *VORDEFINIERT, *self.farbskalen}:
            self._farbskala(None)  # Kopie aus der Benutzerdatenbank ins Projekt holen
        kopf["farbskala"] = self.farbskala
        for d in self.darstellung.values():
            if d.farbskala is not None:
                self._farbskala(d.farbskala)
        if eigene := {n: d.als_json() for n, d in self.darstellung.items() if d != Darstellung()}:
            kopf["darstellung"] = eigene
        if self.sprache.mit_pegel:
            kopf["sprache"] = asdict(self.sprache)
        if self.saalplan is not None:
            kopf["saalplan"] = self.saalplan.als_json()
        if self.saalplan is not None or any(self.nullpunkt_m):
            kopf["nullpunkt_m"] = _zahlen(self.nullpunkt_m)
        kennungen = {k for box in self.lautsprecher() for k in kennungen_von(box)}
        gehaeuse = {k: g for v in self.varianten for k, g in v.gehaeuse.items()} | self.gehaeuse
        gehaeuse = {k: g for k, g in gehaeuse.items() if k in kennungen and mit_gehaeusen}
        if gehaeuse:  # Versionen bis 0.1.2 uebergehen sie
            kopf["gehaeuse"] = {k: nr for nr, k in enumerate(gehaeuse)}
        offen = {n: self.offen[n] for n in self.noch_zu_rechnen()}
        if knappe:  # Versionen bis 0.2.0 kennen sie nicht, dort sind sie noch zu rechnen
            kopf["ergebnisse_ohne_rohdaten"] = knappe
            offen |= self._wiederholbare(list(knappe))
        if offen:
            kopf["offene_rechnungen"] = offen  # Versionen bis 0.1.2 uebergehen sie
        zeiten = {n: e.rechenzeit_s for n, e in self.ergebnisse.items()}
        if zeiten := {n: round(t, 2) for n, t in zeiten.items() if t is not None}:
            kopf["rechenzeiten_s"] = zeiten  # Versionen bis 0.2.0 uebergehen sie
        raster = {n: e.raster_m for n, e in self.ergebnisse.items() if e.raster_m is not None}
        if raster:  # Versionen bis 0.2.0 uebergehen es
            kopf["raster_m"] = raster
        if fertig := {n: e.fertig_um for n, e in self.ergebnisse.items() if e.fertig_um}:
            kopf["fertig_um"] = fertig  # Versionen bis 0.2.0 uebergehen es
        werte = {n: e.iacc for n, e in self.ergebnisse.items() if e.iacc is not None}
        if werte:  # Versionen bis 0.2.0 uebergehen sie
            kopf["iacc"] = {
                n: np.where(np.isfinite(w), np.round(w, 4), None).tolist() for n, w in werte.items()
            }
        if self.nachhall_gemessen_s:  # Versionen bis 0.1.2 uebergehen sie
            kopf["nachhall_gemessen_s"] = {f"{f:g}": t for f, t in self.nachhall_gemessen_s.items()}
        if self.materialeinfluss is not None:  # Versionen bis 0.2.0 uebergehen ihn
            kopf["materialeinfluss"] = self.materialeinfluss.als_json()
        if herkunft:  # Versionen bis 0.1.2 uebergehen sie
            kopf["herkunft"] = list(herkunft)
        if ordner := self.lautsprecherordner():  # Versionen bis 0.2.0 uebergehen sie
            kopf["ordner"] = ordner
        kopf["stumm"] = sorted(self.stumm & {*self.alle_quellen(), *self.gruppen})
        kopf["farbskalen"] = [farbskala_als_json(s) for s in self.farbskalen.values()]
        text = json.dumps(
            {**kopf, **struktur, "ergebnisse": angaben},
            ensure_ascii=False,
            allow_nan=False,
            indent=1,
            default=lambda zahl: zahl.item(),  # NumPy-Zahlen in den Angaben
        )

        with zipfile.ZipFile(ziel, "w") as archiv:
            archiv.writestr("projekt.json", text, zipfile.ZIP_DEFLATED)
            for nr, inhalt in enumerate(boxen):
                archiv.writestr(f"lautsprecher/{nr}.h5", inhalt)
            for nr, g in enumerate(gehaeuse.values()):
                archiv.writestr(f"gehaeuse/{nr}.h5", _gehaeusedatei(g))
            if angaben or knappe:
                roh = sum(map(_rohgroesse, self.ergebnisse.values()))
                _schreibe_stueckweise(archiv, "ergebnisse.h5", puffer, stand, SCHREIBANTEIL * roh)
            for nr, variante in enumerate(self.varianten):
                inhalt = io.BytesIO()
                variante._schreibe(inhalt, mit_gehaeusen=False, stand=stand)
                archiv.writestr(f"varianten/{nr}.akufora", inhalt.getvalue())
            for name, inhalt in (beilagen or {}).items():
                archiv.writestr(name, inhalt, zipfile.ZIP_DEFLATED)

    def ergebnisgroesse(self) -> int:
        """Bytes der Ergebnisse samt Varianten in der Projektdatei, geschaetzt und eher zu hoch."""
        eigene = sum(_geschaetzt(e) for e in self.ergebnisse.values())
        return eigene + sum(v.ergebnisgroesse() for v in self.varianten)

    def groesse_in_datei(self, ergebnis: str) -> tuple[int, bool]:
        """Bytes eines Ergebnisses in der Projektdatei und ob das genau ist.

        Genau ist es, sobald das Ergebnis einmal gespeichert, gesichert oder geladen wurde; vorher
        geschaetzt und eher zu hoch.
        """
        e = self.ergebnisse[ergebnis]
        genau = _packgroessen.get(e.daten)
        return (_geschaetzt(e), False) if genau is None else (genau, True)

    def dateigroesse(self) -> int:
        """Bytes der Projektdatei, wenn man jetzt speicherte; dafuer wird sie gepackt."""
        puffer = io.BytesIO()
        self._schreibe(puffer)
        return puffer.getbuffer().nbytes

    def _eingaben(self, aktive: dict[str, Quelle], raum: Raum | None) -> tuple[dict, list[bytes]]:
        """Eingaben als JSON-Struktur und die Dateien der verwendeten Lautsprecher."""
        materialien, flaechen, boxen, quellen = [], [], [], {}
        nummern: dict[int, int] = {}
        for f in raum.flaechen if raum else ():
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
            quellen[name] = _quelle_als_json(name, q, boxen)
        struktur = {
            "luft": {k: float(w) for k, w in asdict(self.luft).items()},
            "materialien": materialien,
            "flaechen": flaechen,
            "quellen": quellen,
            "punkte_m": {name: _zahlen(ort) for name, ort in self.punkte_m.items()},
            "publikum": {
                name: {k: _zahlen(getattr(p, k)) for k in ("ecken_m", "hoehe_m", "raster_m")}
                | ({} if p.material is None else {"material": _material_als_json(p.material)})
                for name, p in self.publikum.items()
            },
            "schnitte": {
                # Ohne Abstand bleibt die Angabe weg, damit fruehere Ergebnisse aktuell sind
                name: {
                    k: _zahlen(w)
                    for k, w in asdict(s).items()
                    if w is not None and (k != "abstand_m" or w)
                }
                for name, s in self.schnitte.items()
            },
        }
        return struktur, boxen


def _quelle_als_json(name: str, q: Quelle, boxen: list[bytes]) -> dict:
    """boxen: Dateien der Lautsprecher; eine neue kommt hinzu."""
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
            f"Quelle '{name}': eigene Richtcharakteristik lässt sich nicht speichern, "
            "Quelle mit Lautsprecher.quelle anlegen"
        )
    return daten


def _quelle_aus_json(daten: dict, boxen: dict[int, Lautsprecher]) -> Quelle:
    q = dict(daten)
    if "lautsprecher" in q:
        box = q["lautsprecher"] = boxen[q["lautsprecher"]]
        q["richtcharakteristik"] = box.richtcharakteristik
    else:
        q["richtcharakteristik"] = _RICHTUNGEN[q["richtcharakteristik"]]
    q["filter"] = [filter_aus_json(f) for f in q.get("filter", ())]
    return Quelle(**q)


def _gruppe_als_json(name: str, gruppe: LineArray | Gruppe, boxen: list[bytes]) -> dict:
    daten = dict(vars(gruppe))
    daten["filter"] = [filter_als_json(f) for f in gruppe.filter]
    if isinstance(gruppe, LineArray):
        daten["element"] = _quelle_als_json(name, gruppe.element, boxen)
        je_element = [[filter_als_json(f) for f in kette] for kette in gruppe.filter_je_element]
        return {"art": "line_array", **daten, "filter_je_element": je_element}
    daten["quellen"] = {
        n: _quelle_als_json(f"{name} {n}", q, boxen) for n, q in gruppe.quellen.items()
    }
    return {"art": "gruppe", **daten}


def _gruppe_aus_json(daten: dict, boxen: dict[int, Lautsprecher]) -> LineArray | Gruppe:
    daten = dict(daten)
    art = daten.pop("art")
    daten["filter"] = [filter_aus_json(f) for f in daten["filter"]]
    if art == "line_array":
        daten["element"] = _quelle_aus_json(daten["element"], boxen)
        daten["filter_je_element"] = [
            [filter_aus_json(f) for f in kette] for kette in daten["filter_je_element"]
        ]
        return LineArray(**daten)
    if art != "gruppe":
        raise ValueError(f"Unbekannte Art von Gruppe: {art}")
    daten["quellen"] = {n: _quelle_aus_json(q, boxen) for n, q in daten["quellen"].items()}
    return Gruppe(**daten)


class _Verlauf:
    """Zaehlt erledigte Bytes und meldet den Anteil (0 bis 1) an `melde`."""

    def __init__(self, melde: Callable[[float], None] | None = None, gesamt: float = 0):
        self._melde, self._gesamt, self._fertig = melde, max(gesamt, 1), 0.0

    def weiter(self, menge: float):
        self._fertig += menge
        if self._melde is not None:
            self._melde(min(self._fertig / self._gesamt, 1.0))


def lade_projekt(pfad: str | Path, verlauf: Callable[[float], None] | None = None) -> Projekt:
    """Liest eine Projektdatei, siehe `Projekt.speichere`.

    verlauf: bekommt laufend den erledigten Anteil, 0 bis 1.
    """
    try:
        # Lesen und Auspacken dauern je Byte der Datei aehnlich lang
        stand = _Verlauf(verlauf, 2 * Path(pfad).stat().st_size)
        with zipfile.ZipFile(pfad) as archiv:
            return _lies_projekt(archiv, stand)
    except (zipfile.BadZipFile, KeyError, IndexError) as fehler:
        raise ValueError(f"{pfad} ist keine oder eine beschädigte Projektdatei") from fehler


def _schreibe_stueckweise(
    archiv: zipfile.ZipFile, name: str, puffer: io.BytesIO, stand: _Verlauf, menge: float
):
    """menge: was das Schreiben im Verlauf insgesamt zaehlt."""
    angaben = zipfile.ZipInfo(name, time.localtime()[:6])
    angaben.external_attr = 0o600 << 16  # wie `ZipFile.writestr`
    inhalt = puffer.getbuffer()
    with archiv.open(angaben, "w", force_zip64=True) as datei:
        for ab in range(0, len(inhalt), LESESTUECK_BYTES):
            teil = inhalt[ab : ab + LESESTUECK_BYTES]
            datei.write(teil)
            stand.weiter(menge * len(teil) / len(inhalt))


def _lies_stueckweise(archiv: zipfile.ZipFile, name: str, stand: _Verlauf) -> io.BytesIO:
    puffer = io.BytesIO()
    with archiv.open(name) as datei:
        while teil := datei.read(LESESTUECK_BYTES):
            puffer.write(teil)
            stand.weiter(len(teil))
    puffer.seek(0)
    return puffer


def _lies_projekt(archiv: zipfile.ZipFile, stand: _Verlauf, mit_varianten: bool = True) -> Projekt:
    daten = json.loads(archiv.read("projekt.json"))
    if not isinstance(daten, dict) or daten.get("format") not in _FORMATE:
        raise ValueError(f"{archiv.filename} ist keine Projektdatei von Akufora")
    if daten["version"] > VERSION:
        raise ValueError(f"Format {daten['version']} ist neuer als dieses Programm ({VERSION})")

    materialien = [_material_aus_json(m) for m in daten["materialien"]]
    flaechen = [
        Polygon(f["ecken_m"], materialien[f["material"]], f["name"]) for f in daten["flaechen"]
    ]
    boxen = {
        int(Path(datei).stem): _lies_box(archiv.read(datei))
        for datei in archiv.namelist()
        if re.fullmatch(r"lautsprecher/\d+\.h5", datei)
    }
    quellen = {name: _quelle_aus_json(q, boxen) for name, q in daten["quellen"].items()}
    ergebnisse = {}
    knappe, zeiten_s = daten.get("ergebnisse_ohne_rohdaten", {}), daten.get("rechenzeiten_s", {})
    if alle := {**daten["ergebnisse"], **knappe}:
        # Varianten sind schon im Speicher, dort zaehlt nur noch das Auspacken
        lesen = stand if mit_varianten else _Verlauf()
        with h5py.File(_lies_stueckweise(archiv, "ergebnisse.h5", lesen), "r") as datei:
            for name, angaben in sorted(alle.items(), key=lambda a: int(a[1]["gruppe"])):
                e = _lies_ergebnis(angaben, datei, name not in knappe, stand)
                korrelation = daten.get("iacc", {}).get(name)
                zeit, weite = zeiten_s.get(name), daten.get("raster_m", {}).get(name)
                ergebnisse[name] = replace(
                    e,
                    rechenzeit_s=None if zeit is None else float(zeit),
                    raster_m=None if weite is None else float(weite),
                    fertig_um=_zeitpunkt(daten.get("fertig_um", {}).get(name)),
                    iacc=None if korrelation is None else np.array(korrelation, dtype=float),
                )
    varianten, nr = [], 0
    endung = daten["format"].removesuffix("-projekt")
    while mit_varianten and f"varianten/{nr}.{endung}" in archiv.namelist():
        inhalt = _lies_stueckweise(archiv, f"varianten/{nr}.{endung}", stand)
        with zipfile.ZipFile(inhalt) as inneres:
            varianten.append(_lies_projekt(inneres, stand, mit_varianten=False))
        nr += 1
    gehaeuse = {
        kennung: _lies_gehaeuse(archiv.read(f"gehaeuse/{nr}.h5"))
        for kennung, nr in daten.get("gehaeuse", {}).items()
    }
    for variante in varianten:
        variante.gehaeuse.update(gehaeuse)
    saalplan = saalplan_aus_json(daten["saalplan"]) if daten.get("saalplan") else None
    nullpunkt = (0.0, 0.0)
    if saalplan and not saalplan.ecken_m:  # frueher lag er am linken Ende der Stirnwand
        nullpunkt = (0.0, -saalplan.breite_m / 2)
    projekt = Projekt(
        name=daten["name"],
        raum=Raum(flaechen) if flaechen else None,
        quellen=quellen,
        punkte_m=daten["punkte_m"],
        luft=Luft(**daten["luft"]),
        beschreibung=daten["beschreibung"],
        ergebnisse=ergebnisse,
        publikum={n: _publikum_aus_json(p) for n, p in daten.get("publikum", {}).items()},
        schnitte={n: Schnittebene(**s) for n, s in daten.get("schnitte", {}).items()},
        farbskala=daten.get("farbskala"),
        gruppen={n: _gruppe_aus_json(g, boxen) for n, g in daten.get("gruppen", {}).items()},
        stumm=set(daten.get("stumm", ())),
        sprache=Sprachsituation(**daten.get("sprache", {})),
        farbskalen={s["name"]: Farbskala(**s) for s in daten.get("farbskalen", ())},
        varianten=varianten,
        darstellung={n: darstellung_aus_json(d) for n, d in daten.get("darstellung", {}).items()},
        saalplan=saalplan,
        nullpunkt_m=tuple(daten.get("nullpunkt_m", nullpunkt)),
        offen={
            n: {**a, "verfahren": a["verfahren"]}
            for n, a in daten.get("offene_rechnungen", {}).items()
            if n not in knappe
        },
        gehaeuse=gehaeuse,
        nachhall_gemessen_s={
            float(f): float(t) for f, t in daten.get("nachhall_gemessen_s", {}).items()
        },
        herkunft=[str(k) for k in daten.get("herkunft", ())],
        ordner={n: str(o) for o, namen in daten.get("ordner", {}).items() for n in namen},
        materialeinfluss=(einfluss_aus_json(e) if (e := daten.get("materialeinfluss")) else None),
    )
    projekt._ergaenze_raster()
    return projekt


def jetzt_iso() -> str:
    """Jetzt, auf die Sekunde und mit Zeitzone."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _zeitpunkt(text: str | None) -> str:
    return datetime.fromisoformat(text).isoformat(timespec="seconds") if text else ""


@lru_cache(maxsize=32)
def _im_raster(ort: Publikumsflaeche | Schnittebene, raster_m: float):
    return ort if ort.raster_m == raster_m else replace(ort, raster_m=raster_m)


def _mit_stellen(vorgaben: dict) -> dict:
    """Vorgaben fuer Karten; feine Farbstufen brauchen zwei Nachkommastellen in der Statistik."""
    return {**vorgaben, "stellen": 2} if vorgaben.get("stufe", 1.0) < 1 else vorgaben


def _mit_ballon(unterzeile: str, angaben: dict) -> str:
    if angaben.get("ballon_hz") is None:
        return unterzeile
    text = uebersetze(
        "Abstrahlung bei {band}Hz, Mitte der Körper {db} dB unter dem Achspegel",
        band=_hertz(angaben["ballon_hz"]), db=_dezimal(BEREICH_DB, 0),
    )  # fmt: skip
    return f"{unterzeile}; {text}" if unterzeile else text


def _summenpegel(e: Ergebnis) -> tuple[np.ndarray, str]:
    """Summenpegel je Platz und seine Beschriftung."""
    if isinstance(e.daten, Wellenfeld):
        bis = zahlentext(f"{e.angaben['f_max_hz']:g}")
        was = uebersetze("Summenpegel unbewertet, 20 bis {bis} Hz", bis=bis)
        return e.daten.basspegel_db(), was
    was = uebersetze("Summenpegel dB(A), 20 Hz bis 10 kHz")
    return summenpegel(_terzpegel(e), "A"), was


def _auswertung(e: Ergebnis) -> Auswertung:
    """Bleibt beim Ergebnis; Dateien von 0.1.1 und frueher haben sie nicht."""
    if e.auswertung is None:
        object.__setattr__(e, "auswertung", werte_aus(e.daten))
    return e.auswertung


def _terzpegel(e: Ergebnis) -> np.ndarray:
    """`terzpegel_db` der Daten, nur beim ersten Mal gerechnet."""
    if e.auswertung is not None:
        return e.auswertung.terzpegel_db
    merke = _pegelspeicher.setdefault(e.daten, {})
    if "pegel" not in merke:
        merke["pegel"] = e.daten.terzpegel_db()
    return merke["pegel"]


def _teil(e: Ergebnis, nummern: list[int]) -> Ergebnis:
    """Dasselbe Ergebnis nur fuer die gewaehlten Plaetze."""
    werte = None if e.auswertung is None else e.auswertung.waehle(nummern)
    korrelation = None if e.iacc is None else e.iacc[nummern]
    return replace(e, daten=waehle(e.daten, nummern), auswertung=werte, iacc=korrelation)


def _pruefe_rohdaten(e: Ergebnis):
    if not e.mit_rohdaten:
        raise ValueError(
            "Dieses Ergebnis kam ohne Rohdaten in die Datei, es enthält nur Pegel und Kennwerte. "
            "Dafür bitte neu berechnen"
        )


def _energiekurve(e: Ergebnis, nummern: list[int] | slice) -> EnergieZeitKurve:
    if not e.mit_nachhall:
        raise ValueError(
            'Dafür braucht es ein Ergebnis mit "energie_zeit_kurve" oder "impulsantwort"'
        )
    _pruefe_rohdaten(e)
    daten = waehle(e.daten, nummern)
    return daten.energie_zeit_kurve() if isinstance(daten, Impulsantwort) else daten


def _oktavpegel(terzpegel_db: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    with np.errstate(divide="ignore"):
        return oktavmitten(), 10 * np.log10(oktavenergie(10 ** (terzpegel_db / 10)))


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


def _publikum_aus_json(daten: dict) -> Publikumsflaeche:
    material = daten.get("material")
    return Publikumsflaeche(
        **{**daten, "material": None if material is None else _material_aus_json(material)}
    )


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


def _gehaeusedatei(gehaeuse: Gehaeuse) -> bytes:
    if gehaeuse not in _gehaeusedateien:
        puffer = io.BytesIO()
        speichere_gehaeuse(gehaeuse, puffer)
        _gehaeusedateien[gehaeuse] = puffer.getvalue()
    return _gehaeusedateien[gehaeuse]


def _lies_gehaeuse(inhalt: bytes) -> Gehaeuse:
    gehaeuse = lade_gehaeuse(io.BytesIO(inhalt))
    _gehaeusedateien[gehaeuse] = inhalt
    return gehaeuse


def _schreibe_felder(gruppe: h5py.Group, daten, stand: _Verlauf):
    for feld, wert in vars(daten).items():
        if wert is None:
            continue
        if np.ndim(wert) > 1:
            art = np.complex64 if np.iscomplexobj(wert) else np.float32
            bit = GENAUIGKEIT_BIT if feld in ROHDATEN else None
            _schreibe_gepackt(gruppe, feld, np.asarray(wert).astype(art, copy=False), bit, stand)
        else:
            gruppe[feld] = wert


def _geschaetzt(e: Ergebnis) -> int:
    """Bytes in der Projektdatei, eher zu hoch; kostet keine Zeit."""
    felder = [*vars(e.daten).items(), *(vars(e.auswertung).items() if e.auswertung else ())]
    return sum(
        np.size(wert) * (2 if feld in ROHDATEN else 8 if np.iscomplexobj(wert) else 4)
        for feld, wert in felder
        if np.ndim(wert) > 1
    )


def _packgroesse(gruppen: Sequence[h5py.Group]) -> int:
    return sum(hole(g, k).id.get_storage_size() for g in gruppen for k in g)


def _gerundet(wert: np.ndarray, bit: int) -> np.ndarray:
    """float32 mit nur `bit` Nachkommastellen im Zweiersystem, relativer Fehler bis 2^-(bit + 1).

    Die Zahlenart bleibt, deshalb lesen es auch aeltere Versionen. Nochmals gerundet aendert sich
    nichts mehr.
    """
    weg = 23 - bit
    muster = wert.view(np.uint32) + np.uint32(1 << (weg - 1))
    return (muster & np.uint32(0xFFFFFFFF ^ ((1 << weg) - 1))).view(np.float32)


def _rohgroesse(e: Ergebnis) -> int:
    """Bytes, die beim Speichern zu packen sind."""
    felder = [*(vars(e.daten).values() if e.mit_rohdaten else ())]
    felder += vars(e.auswertung).values() if e.auswertung else ()
    return sum(np.size(w) * (8 if np.iscomplexobj(w) else 4) for w in felder if np.ndim(w) > 1)


def _schreibe_gepackt(
    gruppe: h5py.Group,
    feld: str,
    wert: np.ndarray,
    bit: int | None = None,
    stand: _Verlauf | None = None,
):
    """Wie `create_dataset` mit gzip und shuffle, aber auf allen Prozessorkernen gepackt.

    bit: Genauigkeit fuer `_gerundet`, ohne Angabe bleibt jeder Wert genau.
    """
    stand = stand or _Verlauf()
    if wert.nbytes < PACKEN_AB_BYTES:
        wert = wert if bit is None else _gerundet(wert, bit)
        gruppe.create_dataset(feld, data=wert, compression="gzip", shuffle=True)
        stand.weiter(wert.nbytes)
        return
    plaetze = max(1, PACKSTUECK_BYTES // wert[:1].nbytes)
    stueck = (min(plaetze, len(wert)), *wert.shape[1:])
    ziel = gruppe.create_dataset(
        feld, wert.shape, wert.dtype, chunks=stueck, compression="gzip", shuffle=True
    )

    def packe(ab: int) -> bytes:
        teil = wert[ab : ab + stueck[0]]
        if len(teil) < stueck[0]:  # das letzte Stueck ist aufgefuellt
            teil = np.concatenate(
                [teil, np.zeros((stueck[0] - len(teil), *stueck[1:]), teil.dtype)]
            )
        if bit is not None:
            teil = _gerundet(teil, bit)
        folge = np.ascontiguousarray(teil).view(np.uint8).reshape(-1, wert.itemsize)
        return zlib.compress(folge.T.tobytes(), PACKSTUFE)

    anzahl = os.cpu_count() or 1
    with ThreadPoolExecutor(anzahl) as faeden:
        for ab in range(0, len(wert), anzahl * stueck[0]):  # fertige Stuecke sammeln sich nicht
            orte = range(ab, min(ab + anzahl * stueck[0], len(wert)), stueck[0])
            for ort, inhalt in zip(orte, faeden.map(packe, orte), strict=True):
                ziel.id.write_direct_chunk((ort, *[0] * (wert.ndim - 1)), inhalt)
                stand.weiter(wert[ort : ort + stueck[0]].nbytes)


def _lies_felder(gruppe: h5py.Group, stand: _Verlauf) -> dict:
    felder = {k: hole(gruppe, k) for k in gruppe}
    return {k: _lies_feld(d, stand) if d.ndim else d[()].item() for k, d in felder.items()}


def _lies_feld(feld: h5py.Dataset, stand: _Verlauf) -> np.ndarray:
    gepackt = feld.id.get_storage_size()
    if feld.nbytes < PACKEN_AB_BYTES or feld.chunks is None:
        wert = feld[()]
        stand.weiter(gepackt)
        return wert
    wert = np.empty(feld.shape, feld.dtype)
    schritt = feld.chunks[0] * max(1, LESESTUECK_BYTES // (feld[:1].nbytes * feld.chunks[0]))
    for ab in range(0, len(wert), schritt):
        teil = np.s_[ab : min(ab + schritt, len(wert))]
        feld.read_direct(wert, teil, teil)
        stand.weiter(gepackt * (teil.stop - teil.start) / len(wert))
    return wert


def _lies_ergebnis(
    angaben: dict, datei: h5py.File, mit_rohdaten: bool, stand: _Verlauf
) -> Ergebnis:
    angaben = dict(angaben)
    nr = angaben.pop("gruppe")
    gruppen = [hole(datei, nr)] if mit_rohdaten else []
    if f"{AUSWERTUNG}{nr}" in datei or not mit_rohdaten:
        gruppen.append(hole(datei, f"{AUSWERTUNG}{nr}"))
        angaben["auswertung"] = Auswertung(**_lies_felder(gruppen[-1], stand))
    if mit_rohdaten:
        daten = _VERFAHREN[angaben["verfahren"]][1](**_lies_felder(gruppen[0], stand))
    else:
        daten = OhneRohdaten(angaben["auswertung"].terzpegel_db)
    angaben["punkte"] = tuple(angaben["punkte"])
    _packgroessen[daten] = _packgroesse(gruppen)
    return Ergebnis(daten=daten, **angaben)


def _programmversion() -> str:
    try:
        return metadata.version("akufora")
    except metadata.PackageNotFoundError:
        return ""
