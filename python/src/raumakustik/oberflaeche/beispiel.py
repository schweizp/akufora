# SPDX-License-Identifier: GPL-3.0-or-later
"""Beispielprojekt zum Ausprobieren ohne eigene Daten."""

from raumakustik.baukasten import Dach, Saal, rechteck
from raumakustik.direktschall import Quelle, niere
from raumakustik.geometrie import Material
from raumakustik.projekt import Projekt
from raumakustik.publikum import Publikumsflaeche


def beispielprojekt() -> Projekt:
    """Saal von 24 x 16 m mit Buehne, Rang und zwei Lautsprechern.

    Die Absorptions- und Streugrade sind gerundete Annahmen, keine Messwerte.
    """
    putz, parkett = Material("Putz", 0.03, 0.1), Material("Parkett", 0.07, 0.1)
    decke, holz = Material("Akustikdecke", 0.35, 0.2), Material("Holz", 0.1, 0.2)
    vorhang, publikum = Material("Vorhang", 0.45, 0.3), Material("Publikum", 0.75, 0.6)
    saal = Saal(rechteck(0, 0, 24, 16), Dach(7, 9), boden=parkett, waende=putz, decke=decke)
    saal.buehne(rechteck(0, 3, 5, 10), 1.0, holz)
    saal.wandfeld("Vorhang", 4, 3, 13, 1.0, 6.0, vorhang)
    saal.rang("Rang", rechteck(18, 0, 6, 16), (3.5, 4.5), 0.3, holz, boden=publikum)
    saal.bodenfeld("Publikum", rechteck(7, 2, 14, 12), publikum)
    return Projekt(
        "Beispielsaal",
        raum=saal.raum(),
        quellen={
            "Links": Quelle((5, 2, 4.5), 100, 15, -12, richtcharakteristik=niere),
            "Rechts": Quelle((5, 14, 4.5), 100, -15, -12, richtcharakteristik=niere),
        },
        punkte_m={"Reihe 3": (9, 8, 1.2), "Mitte": (13, 6, 1.2), "Unter dem Rang": (20, 8, 1.2)},
        publikum={
            "Parkett": Publikumsflaeche([(7, 2, 0), (21, 2, 0), (21, 14, 0), (7, 14, 0)]),
            # Oberseite des Rangs: 0,3 m ueber der Unterkante, 1 m Anstieg auf 6 m
            "Rang": Publikumsflaeche(
                [(x, y, 3.8 + (x - 18) / 6) for x, y in ((18.5, 1), (23, 1), (23, 15), (18.5, 15))]
            ),
        },
        beschreibung="Beispiel zum Ausprobieren, Materialwerte sind Annahmen",
    )
