# SPDX-License-Identifier: GPL-3.0-or-later
"""Erzeugt die Materialdatenbanken aus der Tabelle der PTB und pyroomacoustics.

- src/raumakustik/daten/materialien.json: allgemeine Baustoffe, wird mitgeliefert
- daten/hersteller/materialien.json: Produkte, nur lokal (von .gitignore ausgeschlossen)

Aufruf im Ordner python: python werkzeuge/baue_materialdatenbank.py
Braucht xlrd und pyroomacoustics (Extra "dev") sowie die Tabelle der PTB:
daten/hersteller/ptb_absorption/abstab_wf.xls (im Wurzelordner des Repositorys)

PTB: "All absorption grades [...] can be downloaded and used as you like."
https://www.ptb.de/cms/ptb/fachabteilungen/abt1/fb-16/ag-163/absorption-coefficient-database.html
Mitgeliefert werden nur allgemeine Baustoffe aus Fachliteratur und Normtabellen. Eintraege mit Firma
oder Handelsname sind Herstellerdaten und werden nicht mitverteilt. Daten aus kommerzieller Software
(CATT, ODEON, RAMSETE) kommen in keine der beiden Dateien.
"""

import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pyroomacoustics
import xlrd

from raumakustik.materialien import ALPHA_MAX, KATEGORIE_PUBLIKUM, Eintrag, Materialdatenbank

WURZEL = Path(__file__).parents[2]
ZIEL = WURZEL / "python/src/raumakustik/daten/materialien.json"
ZIEL_HERSTELLER = WURZEL / "daten/hersteller/materialien.json"
PTB = WURZEL / "daten/hersteller/ptb_absorption/abstab_wf.xls"
PTB_VERSION = "Stand 2012"
KOPFZEILE = 19
SOFTWARE = re.compile(r"catt|odeon|ramsete|\bease\b", re.IGNORECASE)
KATEGORIEN_PTB = {
    1: "Mineralwolle und Hochabsorber",
    2: "Gips und Putz",
    3: "Holz",
    4: "Glas",
    5: "Metall",
    6: "Stein und Beton",
    7: "Schaumstoff und Gummi",
    8: "Kunststoff und Linoleum",
    9: "Textilien und Teppich",
    10: "Papier und Pappe",
    11: KATEGORIE_PUBLIKUM,
    12: "Sonstiges",
}
KATEGORIEN_VORLAENDER = {
    "Massive constructions and hard surfaces": "Stein und Beton",
    "Lightweight constructions and linings": "Leichtbau",
    "Glazing": "Glas",
    "Wood": "Holz",
    "Floor coverings": "Bodenbelag",
    "Curtains": "Vorhang",
    "Seating (2 seats per m2)": KATEGORIE_PUBLIKUM,
    "Audience (unless not specified explicitly, 2 persons per m2)": KATEGORIE_PUBLIKUM,
    "Wall absorbers": "Wandabsorber",
    "Ceiling absorbers": "Deckenabsorber",
    "Special absorbers": "Sonderabsorber",
}
# Produktnamen, die nur in der Beschreibung stehen
PRODUKT = re.compile(
    r"kaefer|microsorber|rpg|masonite|sillan|zonolite|sonex|acoustile|transite|spincoustic"
    r"|flexboard|semi-thik|full-thik|limpet|polyklet",
    re.IGNORECASE,
)
# Ende des Firmennamens; dahinter stehen Anschrift und Telefonnummern
ANSCHRIFT = re.compile(r"[\n;]|\s*,\s+(?=PF\b|-|\d|Via\b|\S+str\b)")
UNBEKANNT = "unbekannt"
# "seats fully occupied" traegt die Werte der unbesetzten Sitze (Nr. 485 bis 487); Vorlaender fuehrt
# dieselben Zahlen ebenfalls als unbesetzt
FALSCH_BESCHRIFTET = {466, 467, 468}
VORLAENDER = (
    "M. Vorlaender, Auralization, Springer 2008, Anhang; ueber pyroomacoustics "
    f"{pyroomacoustics.__version__} (MIT)"
)


def _text(wert) -> str:
    return re.sub(r"\s+", " ", f"{wert:g}" if isinstance(wert, float) else str(wert)).strip()


def _hersteller(zelle) -> str:
    return _text(ANSCHRIFT.split(str(zelle).strip())[0]).strip(" ,-")


def aus_ptb(pfad: Path) -> tuple[list[Eintrag], Counter]:
    blatt = xlrd.open_workbook(pfad).sheet_by_name("selection_table")
    kopf = [_text(x) for x in blatt.row_values(KOPFZEILE)]
    spalte = {name: nr for nr, name in enumerate(kopf) if name}
    baender = {float(k): nr for k, nr in spalte.items() if re.fullmatch(r"\d+", k)}
    eintraege, ausgelassen = [], Counter()
    for r in range(KOPFZEILE + 1, blatt.nrows):
        zeile = blatt.row_values(r)
        feld = {name: _text(zeile[nr]) for name, nr in spalte.items()}
        werte = {f: zeile[nr] for f, nr in baender.items() if isinstance(zeile[nr], float)}
        produkt = bool(
            feld["trade name"]
            or feld["manufacturer"]
            or feld["commercial material"]
            or PRODUKT.search(feld["description"] + feld["comment"])
        )
        if SOFTWARE.search(feld["reference"] + feld["primary reference"]):
            grund = "kommerzielle Software"
        elif zeile[0] in FALSCH_BESCHRIFTET:
            grund = "falsch beschriftet"
        elif feld["measured at 0° angle of incidence"]:
            grund = "senkrechter Einfall"
        elif len(werte) < 4 or not feld["description"] or not (feld["reference"] or produkt):
            grund = "unvollstaendig"
        elif max(werte.values()) > ALPHA_MAX or min(werte.values()) < 0:
            grund = "unplausibler Wert"
        else:
            art = feld["material criteria"]
            importangaben = {}
            name = feld["description"]
            zusatz = []
            if produkt:
                hersteller = _hersteller(zeile[spalte["manufacturer"]]) or UNBEKANNT
                importangaben = {
                    "hersteller": hersteller,
                    "originaldatei": pfad.name,
                    "version": PTB_VERSION,
                    "importdatum": date.today().isoformat(),
                }
                bezeichnung = " ".join(x for x in (feld["type"], feld["trade name"]) if x)
                if bezeichnung:
                    name, zusatz = bezeichnung, [feld["description"]]
            zusatz += [
                f"{angabe}: {feld[quelle]}"
                for angabe, quelle in (
                    ("Typ", "type"),
                    ("Oberflaeche", "surface"),
                    ("Abmessungen", "dimensions"),
                    ("Dicke", "layer thickness"),
                    ("Wandabstand", "distance"),
                    ("Dichte", "weight/density"),
                    ("Anmerkung", "comment"),
                )
                if feld[quelle]
                and feld[quelle] not in f"{name} {feld['description']}"
                and (produkt or quelle not in ("surface", "dimensions"))
            ]
            herkunft = [feld["reference"], feld["primary reference"]]
            eintraege.append(
                Eintrag(
                    kennung=f"ptb-{int(zeile[0])}",
                    name=name,
                    kategorie=KATEGORIEN_PTB[int(float(art)) if art else 12],
                    absorptionsgrad={f: round(a, 4) for f, a in werte.items()},
                    herkunft="; ".join(h for h in herkunft if h)
                    + f"; ueber PTB-Absorptionsgradtabelle Nr. {int(zeile[0])}",
                    bemerkung="; ".join(zusatz),
                    **importangaben,
                )
            )
            continue
        ausgelassen[grund] += 1
    return eintraege, ausgelassen


def aus_vorlaender() -> tuple[list[Eintrag], Counter]:
    pfad = Path(pyroomacoustics.__file__).parent / "data/materials.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    eintraege, ausgelassen = [], Counter()
    for gruppe, stoffe in daten["absorption"].items():
        for kennung, stoff in stoffe.items():
            name = _text(stoff["description"])
            importangaben = {}
            if PRODUKT.search(name):
                importangaben = {
                    "hersteller": UNBEKANNT,
                    "originaldatei": pfad.name,
                    "version": f"pyroomacoustics {pyroomacoustics.__version__}",
                    "importdatum": date.today().isoformat(),
                }
            # Manche Reihen enden schon bei 4 kHz
            werte = dict(zip(daten["center_freqs"], stoff["coeffs"], strict=False))
            eintraege.append(
                Eintrag(
                    kennung=f"vorlaender-{kennung}",
                    name=name,
                    kategorie=KATEGORIEN_VORLAENDER[gruppe],
                    absorptionsgrad={float(f): a for f, a in werte.items()},
                    herkunft=VORLAENDER,
                    **importangaben,
                )
            )
    return eintraege, ausgelassen


def main():
    ergebnis = []
    for name, (eintraege, ausgelassen) in (
        ("Vorlaender", aus_vorlaender()),
        ("PTB", aus_ptb(PTB)),
    ):
        print(name, len(eintraege), "uebernommen, ausgelassen:", dict(ausgelassen))
        for e in eintraege:
            doppelt = any(
                (e.name.casefold(), e.bemerkung if e.hersteller else "", e.absorptionsgrad)
                == (x.name.casefold(), x.bemerkung if x.hersteller else "", x.absorptionsgrad)
                for x in ergebnis
            )
            if not doppelt:
                ergebnis.append(e)
    for ziel, produkt in ((ZIEL, False), (ZIEL_HERSTELLER, True)):
        auswahl = [e for e in ergebnis if bool(e.hersteller) == produkt]
        Materialdatenbank(auswahl).speichere(ziel)
        print(ziel.relative_to(WURZEL), len(auswahl), "ohne Dopplungen")


if __name__ == "__main__":
    main()
