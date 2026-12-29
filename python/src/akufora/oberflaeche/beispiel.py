# SPDX-License-Identifier: GPL-3.0-or-later
"""Beispielprojekt zum Ausprobieren ohne eigene Daten."""

from akufora.baukasten import Dach, Saal, rechteck
from akufora.direktschall import Quelle, niere
from akufora.geometrie import Material
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.publikum import Publikumsflaeche


def beispielprojekt() -> Projekt:
    """Saal von 24 x 16 m mit Buehne, Rang und zwei Lautsprechern, y = 0 auf der Mittellinie.

    Die Absorptions- und Streugrade sind gerundete Annahmen, keine Messwerte.
    """
    putz, parkett = Material(_t("Putz"), 0.03, 0.1), Material(_t("Parkett"), 0.07, 0.1)
    decke, holz = Material(_t("Akustikdecke"), 0.35, 0.2), Material(_t("Holz"), 0.1, 0.2)
    vorhang, publikum = Material(_t("Vorhang"), 0.45, 0.3), Material(_t("Publikum"), 0.75, 0.6)
    saal = Saal(rechteck(0, -8, 24, 16), Dach(7, 9), boden=parkett, waende=putz, decke=decke)
    saal.buehne(rechteck(0, -5, 5, 10), 1.0, holz, _t("Bühne"))
    saal.wandfeld(_t("Vorhang"), 4, 3, 13, 1.0, 6.0, vorhang)
    saal.rang(_t("Rang"), rechteck(18, -8, 6, 16), (3.5, 4.5), 0.3, holz, boden=publikum)
    saal.bodenfeld(_t("Publikum"), rechteck(7, -6, 14, 12), publikum)
    return Projekt(
        _t("Beispielsaal"),
        raum=saal.raum(),
        quellen={
            _t("Links"): Quelle((5, -6, 4.5), 100, 15, -12, richtcharakteristik=niere),
            _t("Rechts"): Quelle((5, 6, 4.5), 100, -15, -12, richtcharakteristik=niere),
        },
        punkte_m={
            _t("Reihe 3"): (9, 0, 1.2),
            _t("Mitte"): (13, -2, 1.2),
            _t("Unter dem Rang"): (20, 0, 1.2),
        },
        publikum={
            _t("Parkett"): Publikumsflaeche([(7, -6, 0), (21, -6, 0), (21, 6, 0), (7, 6, 0)]),
            # Oberseite des Rangs: 0,3 m ueber der Unterkante, 1 m Anstieg auf 6 m
            _t("Rang"): Publikumsflaeche(
                [(x, y, 3.8 + (x - 18) / 6) for x, y in ((18.5, -7), (23, -7), (23, 7), (18.5, 7))]
            ),
        },
        beschreibung=_t("Beispiel zum Ausprobieren, Materialwerte sind Annahmen"),
    )
