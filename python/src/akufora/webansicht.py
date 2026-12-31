# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht und Reports fuer den Browser: fertige Dateien, die in der Projektdatei mitreisen.

Die Web-Plattform zeigt sie, ohne zu rechnen und ohne Messdaten der Lautsprecher weiterzugeben. In
der Projektdatei liegen sie unter `web/`; Akufora selbst uebergeht sie beim Laden.
"""

import json
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from akufora.export_gltf import karte_als_glb
from akufora.flaechenvergleich import rechenart
from akufora.groessen import groesse as finde_groesse
from akufora.texte import uebersetze

if TYPE_CHECKING:
    from akufora.projekt import Projekt

ORDNER = "web/"
VERSION = 1
GROESSEN = ("pegel", "t30", "c80", "sti")


@dataclass(frozen=True)
class Webkarte:
    """Eine Karte; stand: 0 fuer das Projekt, ab 1 seine Varianten."""

    stand: int
    ergebnisse: tuple[str, ...]
    groesse: str
    titel: str


def zugehoerige(projekt: "Projekt", ergebnis: str, auch_veraltete: bool = False) -> list[str]:
    """Dieses Ergebnis und die gleich gerechneten auf den uebrigen Publikumsflaechen."""
    e = projekt.ergebnisse[ergebnis]
    namen, flaechen = [ergebnis], {e.flaeche}
    for name, anderes in projekt.ergebnisse.items() if e.flaeche else ():
        if (
            anderes.flaeche
            and anderes.flaeche not in flaechen
            and rechenart(anderes) == rechenart(e)
        ):
            if auch_veraltete or projekt.ist_aktuell(name):
                namen.append(name)
                flaechen.add(anderes.flaeche)
    return namen


def moegliche_karten(projekt: "Projekt") -> list[Webkarte]:
    """Karten aller Staende aus aktuellen Ergebnissen; nur, was wirklich Werte hat."""
    karten = []
    for nr, stand in enumerate([projekt, *projekt.varianten]):
        erledigt: set[str] = set()
        for name, e in stand.ergebnisse.items() if stand.raum else ():
            if name in erledigt or not (e.flaeche or e.schnitt) or not stand.ist_aktuell(name):
                continue
            namen = zugehoerige(stand, name)
            erledigt.update(namen)
            for groesse in GROESSEN:
                try:
                    stand._karten_im_raum(namen, groesse, None, None)
                except ValueError:  # dieses Verfahren liefert die Groesse nicht
                    continue
                titel = f"{uebersetze(finde_groesse(groesse).name)}: {name}"
                karten.append(Webkarte(nr, tuple(namen), groesse, titel))
    return karten


def mit_report(projekt: "Projekt") -> list[int]:
    """Staende, fuer die es einen Report geben kann: mit Raum und aktuellen Ergebnissen."""
    return [
        nr
        for nr, stand in enumerate([projekt, *projekt.varianten])
        if stand.raum is not None and any(stand.ist_aktuell(n) for n in stand.ergebnisse)
    ]


def reporttitel(projekt: "Projekt", nr: int) -> str:
    return projekt.name if nr == 0 else f"{projekt.name}, {projekt.varianten[nr - 1].name}"


def erstelle(
    projekt: "Projekt", karten: Sequence[Webkarte], berichte: Mapping[int, bytes] | None = None
) -> dict[str, bytes]:
    """Dateien der Ansicht nach ihrem Namen im Archiv; ohne Raum keine.

    berichte: Reports als PDF, nach `Webkarte.stand`.
    """
    berichte = berichte or {}
    dateien: dict[str, bytes] = {}
    staende = []
    for nr, stand in enumerate([projekt, *projekt.varianten]):
        if stand.raum is None:
            continue
        saal = f"saal_{nr}.glb"
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / saal
            stand.exportiere_gltf(pfad)
            dateien[ORDNER + saal] = pfad.read_bytes()
        eintraege = []
        for karte in karten:
            if karte.stand != nr:
                continue
            kennung = sum(d.endswith(".png") for d in dateien)
            modell, legende = f"karte_{kennung}.glb", f"legende_{kennung}.png"
            flaechen, namen, unterzeile, vorgaben = stand._karten_im_raum(
                karte.ergebnisse, karte.groesse, None, None
            )
            farben = {**vorgaben, **stand._darstellung(karte.groesse)}
            farben["farbskala"] = stand._farbskala(None, karte.groesse)
            dateien[ORDNER + modell], dateien[ORDNER + legende] = karte_als_glb(
                karte.titel, flaechen, namen, unterzeile, **farben
            )
            eintraege.append(
                {"titel": karte.titel, "text": unterzeile, "modell": modell, "legende": legende}
            )
        staende.append({"name": stand.name, "saal": saal, "karten": eintraege})
        if nr in berichte:
            staende[-1]["report"] = f"report_{nr}.pdf"
            dateien[f"{ORDNER}report_{nr}.pdf"] = berichte[nr]
    if staende:
        kopf = {"format": "akufora-ansicht", "version": VERSION, "staende": staende}
        dateien[f"{ORDNER}ansicht.json"] = json.dumps(kopf, ensure_ascii=False).encode()
    return dateien
