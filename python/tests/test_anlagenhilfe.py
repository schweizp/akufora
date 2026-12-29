# SPDX-License-Identifier: GPL-3.0-or-later
"""Vorschlaege fuer Delays und Ausrichtung an Faellen mit bekannter Loesung."""

import numpy as np
import pytest

from akufora import Luft, Material, Quelle, niere, quader
from akufora.anlagenhilfe import schlage_ausrichtung_vor, schlage_delays_vor

C = Luft().schallgeschwindigkeit_m_s
HINTEN = [(x, 0, 0) for x in range(25, 40, 2)]


@pytest.mark.parametrize("nach_ms", [0, 10])
@pytest.mark.parametrize("schon_ms", [0, 7])
def test_delay_auf_einer_linie(nach_ms, schon_ms):
    """Hinter der Stuetze ist der Wegunterschied ueberall gleich dem Abstand von 20 m."""
    bezug = [Quelle((0, 0, 0), 100)]
    stuetze = Quelle((20, 0, 0), 94, verzoegerung_s=schon_ms / 1000)
    v = schlage_delays_vor(bezug, {"D": [stuetze]}, HINTEN, nach_s=nach_ms / 1000)["D"]
    assert v.delay_s == pytest.approx(20 / C + nach_ms / 1000, abs=5e-5)
    assert (v.von_s, v.bis_s) == pytest.approx((nach_ms / 1000,) * 2, abs=5.1e-5)
    assert v.plaetze == len(HINTEN) and not v.hinweis


def test_delay_zaehlt_nur_plaetze_an_denen_die_stuetze_mitwirkt():
    """Vor der Stuetze, bei x = 5 m, ist sie 15 m entfernt und viel leiser als der Bezug."""
    bezug, stuetze = [Quelle((0, 0, 0), 100)], [Quelle((20, 0, 0), 94)]
    v = schlage_delays_vor(bezug, {"D": stuetze}, [(5, 0, 0)] * 30 + HINTEN)["D"]
    assert v.plaetze == len(HINTEN) and v.delay_s == pytest.approx(20 / C, abs=5e-5)


def test_delay_eines_arrays_ab_dem_ersten_element():
    bezug = [Quelle((0, 0, 0), 100)]
    array = [
        Quelle((20, 0, 0), 94, verzoegerung_s=0.003),
        Quelle((22, 0, 0), 60, verzoegerung_s=0.013),
    ]
    v = schlage_delays_vor(bezug, {"A": array}, HINTEN)["A"]
    assert v.delay_s == pytest.approx(20 / C, abs=5e-5)


def test_delay_ohne_loesung():
    bezug = [Quelle((20, 0, 0), 94)]
    andere = {"weit": [Quelle((0, 0, 0), 110)], "leise": [Quelle((1, 0, 0), 20)]}
    v = schlage_delays_vor(bezug, andere, HINTEN)
    assert v["weit"].delay_s == 0 and "müsste der Bezug" in v["weit"].hinweis
    assert v["weit"].von_s == pytest.approx(20 / C, abs=5e-5)
    assert v["leise"].delay_s is None and "laut genug" in v["leise"].hinweis
    with pytest.raises(ValueError, match="Bezug"):
        schlage_delays_vor([], {"a": bezug}, HINTEN)


def test_richtet_auf_einen_einzelnen_platz():
    """Ein Platz hat keine Streuung, dort zaehlt nur der Pegel: Achse genau auf den Platz."""
    q = Quelle((0, 0, 5), 100, azimut_grad=-120, elevation_grad=10, richtcharakteristik=niere)
    v = schlage_ausrichtung_vor({"L": q}, [], [(4, 4, 0)])
    neu = v.quellen["L"]
    assert neu.azimut_grad == pytest.approx(45, abs=1)
    assert neu.elevation_grad == pytest.approx(-np.degrees(np.arctan2(5, np.hypot(4, 4))), abs=1)
    assert (neu.position_m, neu.pegel_1m_db) == (q.position_m, q.pegel_1m_db)
    assert v.nachher.mittel_db > v.vorher.mittel_db


def test_symmetrische_anlage_bleibt_symmetrisch():
    flaeche = [(x, y, 1.2) for x in np.arange(4, 20.1, 1) for y in np.arange(-6, 6.1, 1)]
    paar = {
        "Links": Quelle((0, -5, 4), 100, 40, 20, richtcharakteristik=niere),
        "Rechts": Quelle((0, 5, 4), 100, 90, 0, richtcharakteristik=niere),
    }
    v = schlage_ausrichtung_vor(paar, [], flaeche)
    links, rechts = v.quellen["Links"], v.quellen["Rechts"]
    assert links.azimut_grad == pytest.approx(-rechts.azimut_grad, abs=5)
    assert links.elevation_grad == pytest.approx(rechts.elevation_grad, abs=5)
    assert v.nachher.streuung_db < v.vorher.streuung_db


def test_hindernis_und_ungerichtete_quelle():
    """Eine Kugel laesst sich nicht verbessern; ausserhalb des Raums zaehlt kein Schall."""
    raum = quader(20, 10, 5, Material("Wand", 0.1))
    kugel = Quelle((1, 5, 3), 100, 12.5, -7.5)
    v = schlage_ausrichtung_vor({"K": kugel}, [], [(10, 5, 1), (15, 4, 1)], raum)
    assert v.quellen["K"] == kugel and v.vorher == v.nachher
    draussen = schlage_delays_vor([kugel], {"D": [Quelle((25, 5, 3), 120)]}, [(10, 5, 1)], raum)
    assert draussen["D"].delay_s is None


def test_achse_zeigt_immer_ins_publikum():
    """An die Decke gerichtet waere der Pegel gleichmaessiger, aber das ist kein Vorschlag."""
    flaeche = np.array([(x, y, 1.2) for x in range(3, 21) for y in range(-6, 7)], dtype=float)
    q = Quelle((0, 0, 4), 100, 0, 40, richtcharakteristik=niere)
    neu = schlage_ausrichtung_vor({"L": q}, [], flaeche).quellen["L"]
    weg = flaeche - q.position_m
    cosinus = weg @ neu.drehmatrix()[:, 0] / np.linalg.norm(weg, axis=1)
    assert np.degrees(np.arccos(cosinus.max())) < 4
