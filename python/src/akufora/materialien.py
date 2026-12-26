# SPDX-License-Identifier: GPL-3.0-or-later
"""Materialdatenbank mit Herkunft je Eintrag (Pflichtenheft F04).

Mitgeliefert ist `daten/materialien.json`, nur aus offenen Quellen. Eigene Daten und Herstellerdaten
importiert der Nutzer, im selben Format oder als CSV.
Messwerte bleiben, wie sie in der Quelle stehen, in Terzen oder Oktaven und auch ueber 1 (im
Hallraum nach ISO 354 moeglich). Erst `Eintrag.material` rechnet auf 28 Terzen um.
"""

import csv
import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from pathlib import Path

import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.geometrie import Material
from akufora.tabelle import lies_csv

FORMAT = "akufora-materialien"
_FORMATE = (FORMAT, "raumakustik-materialien")  # frueherer Name des Programms
VERSION = 1
# Frei haengende Platten absorbieren auf beiden Seiten und kommen, bezogen auf eine Seite, bis
# knapp 2. Darueber ist es kein Absorptionsgrad, sondern ein Fehler oder eine Flaeche.
ALPHA_MAX = 2.0

#: Annahmen, wenn die Quelle keinen Streugrad nennt (Pflichtenheft, Abschnitt Materialien);
#: Publikum nach Vorlaender, Auralization (2008), "Theatre Audience", Oktaven 125 Hz bis 8 kHz
STREUGRAD_GLATT = 0.05
STREUGRAD_PUBLIKUM = dict(
    zip((125, 250, 500, 1000, 2000, 4000, 8000), (0.3, 0.5, 0.6, 0.6, 0.7, 0.7, 0.7), strict=True)
)
KATEGORIE_PUBLIKUM = "Publikum und Bestuhlung"

_IMPORTANGABEN = ("hersteller", "originaldatei", "version", "importdatum")


_OKTAVEN = TERZ_MITTENFREQUENZEN[2::3]  # 31,5 Hz bis 8 kHz


def _terzwerte(werte: Mapping[float, float]) -> np.ndarray:
    """Umrechnung auf 28 Terzen; ausserhalb des gemessenen Bereichs gilt der Randwert.

    Oktavwerte gelten fuer die drei Terzen ihrer Oktave (Pflichtenheft, Abschnitt Materialien),
    zwischen Terzwerten und fuer fehlende Oktaven wird linear ueber log(f) interpoliert.
    """
    if set(werte) <= set(_OKTAVEN):
        je_oktave = np.interp(
            np.log(_OKTAVEN), np.log(sorted(werte)), [werte[x] for x in sorted(werte)]
        )
        return np.append(je_oktave[0], np.repeat(je_oktave, 3))  # 20 Hz gehoert zu keiner davon
    nenn = np.array(TERZ_MITTENFREQUENZEN)
    # Nennfrequenz -> exakte Mittenfrequenz, damit Terzwerte unveraendert bleiben
    f = [exakte_mittenfrequenzen()[np.argmin(np.abs(np.log(nenn / x)))] for x in sorted(werte)]
    alpha = [werte[x] for x in sorted(werte)]
    return np.interp(np.log(exakte_mittenfrequenzen()), np.log(f), alpha)


@dataclass(frozen=True)
class Eintrag:
    """Ein Material mit Messwerten je Nennfrequenz und Quellenangabe.

    hersteller, originaldatei, version, importdatum (JJJJ-MM-TT): Herkunft importierter Daten,
        leer bei der mitgelieferten Datenbank.
    """

    kennung: str
    name: str
    kategorie: str
    absorptionsgrad: Mapping[float, float]
    herkunft: str
    streugrad: Mapping[float, float] = field(default_factory=dict)
    bemerkung: str = ""
    hersteller: str = ""
    originaldatei: str = ""
    version: str = ""
    importdatum: str = ""

    def __post_init__(self):
        for angabe in ("kennung", "name", "herkunft"):
            if not str(getattr(self, angabe)).strip():
                raise ValueError(f"Material '{self.kennung or self.name}': {angabe} fehlt")
        if self.importdatum:
            date.fromisoformat(self.importdatum)
        if not self.absorptionsgrad:
            raise ValueError(f"Material '{self.kennung}': Absorptionsgrad fehlt")
        for werte, grenze in ((self.absorptionsgrad, ALPHA_MAX), (self.streugrad, 1.0)):
            for frequenz, wert in werte.items():
                if frequenz not in TERZ_MITTENFREQUENZEN:
                    raise ValueError(f"Material '{self.kennung}': {frequenz} Hz ist keine Terz")
                if not 0 <= wert <= grenze:
                    raise ValueError(
                        f"Material '{self.kennung}': Wert {wert} bei {frequenz} Hz ausserhalb "
                        f"von 0 bis {grenze}"
                    )

    @property
    def bereich_hz(self) -> tuple[float, float]:
        """Gemessener Bereich; ausserhalb gilt in `material` der Randwert."""
        return min(self.absorptionsgrad), max(self.absorptionsgrad)

    @property
    def aus_oktaven(self) -> bool:
        """Ob der Absorptionsgrad nur je Oktave gemessen ist."""
        return set(self.absorptionsgrad) <= set(_OKTAVEN)

    def material(self, streugrad: float | Sequence[float] | None = None) -> Material:
        """Material fuer die Rechnung, Absorptionsgrad auf 1 begrenzt.

        streugrad: ohne Angabe der Wert der Quelle, sonst eine Annahme nach der Kategorie: 0,05,
            fuer Publikum und Bestuhlung 0,3 bis 0,7.
        """
        if streugrad is None:
            if self.streugrad:
                streugrad = _terzwerte(self.streugrad)
            elif self.kategorie == KATEGORIE_PUBLIKUM:
                streugrad = _terzwerte(STREUGRAD_PUBLIKUM)
            else:
                streugrad = STREUGRAD_GLATT
        alpha = np.minimum(_terzwerte(self.absorptionsgrad), 1.0)
        return Material(self.name, alpha, streugrad, eintrag=self)


def aus_oktaven(m: Material) -> bool:
    """Ob der Absorptionsgrad aus Oktavwerten der Quelle uebertragen ist.

    Nicht nach einer Kalibrierung und nicht in Projekten, die noch mit Zwischenwerten rechnen.
    """
    if m.eintrag is None or not m.eintrag.aus_oktaven:
        return False
    alpha = np.minimum(_terzwerte(m.eintrag.absorptionsgrad), 1.0)
    return bool(np.allclose(m.absorptionsgrad, alpha, atol=1e-9))


def eintrag_als_json(e: Eintrag) -> dict:
    """Eintrag im eigenen JSON-Format, ohne leere Angaben."""
    daten = {"kennung": e.kennung, "name": e.name, "kategorie": e.kategorie}
    daten["absorptionsgrad"] = {f"{f:g}": a for f, a in sorted(e.absorptionsgrad.items())}
    if e.streugrad:
        daten["streugrad"] = {f"{f:g}": s for f, s in sorted(e.streugrad.items())}
    daten["herkunft"] = e.herkunft
    for angabe in ("bemerkung", *_IMPORTANGABEN):
        if getattr(e, angabe):
            daten[angabe] = getattr(e, angabe)
    return daten


def eintrag_aus_json(daten: dict) -> Eintrag:
    """Umkehrung von `eintrag_als_json`."""
    grade = {
        grad: {float(f): float(w) for f, w in daten[grad].items()}
        for grad in ("absorptionsgrad", "streugrad")
        if grad in daten
    }
    return Eintrag(**{**daten, **grade})


#: Deutsche Wortanfaenge und wie dasselbe in den englisch benannten Eintraegen heisst
ENGLISCH = {
    "akustikdecke": ("ceiling tile", "ceiling on battens"),
    "akustikputz": ("acoustic plaster", "spray"),
    "backstein": ("brick",),
    "bestuhlung": ("chair", "seat", "gestühl"),
    "beton": ("concrete",),
    "bühne": ("stage ",),
    "decke": ("ceiling",),
    "dielen": ("floors, wood", "floors: wood", "wood boards"),
    "estrich": ("concrete floor",),
    "fenster": ("window", "glazing", "pane"),
    "fliese": ("tile", "terrazzo"),
    "gestühl": ("chair", "seat"),
    "gips": ("gypsum", "plasterboard"),
    "glaswolle": ("glass wool", "fiberglass"),
    "holz": ("wood",),
    "kork": ("cork",),
    "marmor": ("marble",),
    "mauerwerk": ("brick", "masonry"),
    "metall": ("metal", "steel"),
    "mineralwolle": ("mineral wool", "mineralfaser", "rockwool"),
    "orchester": ("orchestra",),
    "parkett": ("parquet", "floors, wood", "floors: wood", "holzboden"),
    "putz": ("plaster ", "plastered"),
    "rigips": ("gipskarton", "plasterboard", "gypsum board"),
    "schaumstoff": ("foam",),
    "sperrholz": ("plywood",),
    "steinwolle": ("rockwool", "mineral wool"),
    "stein": ("stone",),
    "stuhl": ("chair", "seat", "gestühl"),
    "stühle": ("chair", "seat", "gestühl"),
    "teppich": ("carpet",),
    "tür": ("door",),
    "vorhang": ("curtain", "drape"),
    "vorhänge": ("curtain", "drape", "vorhang"),
    "wand": ("wall",),
    "zuschauer": ("audience", "publikum"),
    "publikum": ("audience",),
    "ziegel": ("brick",),
}


def enthaelt(inhalt: str, suchtext: str) -> bool:
    """Ob alle Woerter des Suchtexts vorkommen, selbst oder in einer Uebersetzung."""
    inhalt = inhalt.casefold()
    for wort in suchtext.casefold().split():
        anfang = max((a for a in ENGLISCH if wort.startswith(a)), key=len, default="")
        if not any(w in inhalt for w in (wort, *ENGLISCH.get(anfang, ()))):
            return False
    return True


class Materialdatenbank(Mapping[str, Eintrag]):
    """Eintraege nach Kennung; zwei Datenbanken lassen sich mit `|` verbinden."""

    def __init__(self, eintraege: Sequence[Eintrag]):
        self._eintraege: dict[str, Eintrag] = {}
        for e in eintraege:
            if e.kennung in self._eintraege:
                raise ValueError(f"Kennung '{e.kennung}' kommt mehrfach vor")
            self._eintraege[e.kennung] = e

    def __getitem__(self, kennung: str) -> Eintrag:
        return self._eintraege[kennung]

    def __iter__(self) -> Iterator[str]:
        return iter(self._eintraege)

    def __len__(self) -> int:
        return len(self._eintraege)

    def __or__(self, andere: "Materialdatenbank") -> "Materialdatenbank":
        return Materialdatenbank([*self.values(), *andere.values()])

    def suche(self, text: str = "", kategorie: str | None = None) -> list[Eintrag]:
        """Eintraege, deren Name, Hersteller, Bemerkung oder Kennung alle Woerter enthaelt.

        Deutsche Begriffe finden auch englisch benannte Eintraege, siehe `ENGLISCH`.
        """
        return [
            e
            for e in self.values()
            if (kategorie is None or e.kategorie == kategorie)
            and enthaelt(f"{e.name} {e.hersteller} {e.bemerkung} {e.kennung}", text)
        ]

    def speichere(self, pfad: str | Path):
        """Schreibt das eigene JSON-Format, ein Eintrag je Zeile."""
        eintraege = (json.dumps(eintrag_als_json(e), ensure_ascii=False) for e in self.values())
        zeilen = ",\n".join(eintraege)
        kopf = f'"format": "{FORMAT}", "version": {VERSION}'
        text = f'{{{kopf}, "materialien": [\n{zeilen}\n]}}\n'
        Path(pfad).write_text(text, encoding="utf-8", newline="\n")


def lade_materialien(pfad: str | Path | None = None) -> Materialdatenbank:
    """Liest eine Datenbank (JSON); ohne Angabe die mitgelieferte."""
    if pfad is None:
        quelle = resources.files("akufora") / "daten" / "materialien.json"
    else:
        quelle = Path(pfad)
    daten = json.loads(quelle.read_text(encoding="utf-8"))
    if not isinstance(daten, dict) or daten.get("format") not in _FORMATE:
        raise ValueError(f"{quelle} ist keine Materialdatenbank")
    if daten["version"] > VERSION:
        raise ValueError(f"Format {daten['version']} ist neuer als dieses Programm ({VERSION})")
    return Materialdatenbank([eintrag_aus_json(d) for d in daten["materialien"]])


_CSV_ANGABEN = ("kennung", "name", "kategorie", "herkunft", "bemerkung", "hersteller", "version")


def lade_materialien_csv(pfad: str | Path) -> Materialdatenbank:
    """Liest eigene Materialien aus einer Tabelle (CSV aus Excel oder LibreOffice).

    Spalten: kennung, name, kategorie, herkunft, bemerkung, hersteller, version und je Frequenz eine
    Spalte mit der Nennfrequenz in Hz (z. B. 125) fuer den Absorptionsgrad, "s125" fuer den
    Streugrad. Trennzeichen Semikolon oder Komma; Dezimalkomma nur mit Semikolon. Leere Felder
    zaehlen als nicht gemessen. Dateiname und heutiges Datum werden je Eintrag gespeichert.
    """
    text, trenner = lies_csv(pfad)
    eintraege = []
    for nr, zeile in enumerate(csv.DictReader(text.splitlines(), delimiter=trenner), start=2):
        angaben, absorption, streuung = {}, {}, {}
        for spalte, wert in zeile.items():
            spalte, wert = (spalte or "").strip().lower(), (wert or "").strip()
            if spalte in _CSV_ANGABEN:
                angaben[spalte] = wert
            elif wert:
                ziel = streuung if spalte.startswith("s") else absorption
                try:
                    frequenz = float(spalte.removeprefix("s").replace(",", "."))
                    ziel[frequenz] = float(wert.replace(",", "."))
                except ValueError:
                    raise ValueError(f"Zeile {nr}, Spalte '{spalte}': '{wert}' ungueltig") from None
        if not any(angaben.values()) and not absorption:
            continue
        angaben = {"kennung": "", "name": "", "kategorie": "", "herkunft": "", **angaben}
        angaben |= {"originaldatei": Path(pfad).name, "importdatum": date.today().isoformat()}
        eintraege.append(Eintrag(absorptionsgrad=absorption, streugrad=streuung, **angaben))
    return Materialdatenbank(eintraege)
