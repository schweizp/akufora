# SPDX-License-Identifier: GPL-3.0-or-later
"""Bereich von T30 durch geschaetzte Materialwerte, gegen Eyring und im Projekt."""

import dataclasses

import numpy as np
import pytest

from akufora.direktschall import Quelle
from akufora.geometrie import Material, Raum, quader
from akufora.materialeinfluss import materialeinfluss, mit_faktoren
from akufora.projekt import Projekt, lade_projekt
from akufora.statistik import nachhallzeit_eyring

MASSE = (10, 9, 8)
PLAETZE = {"A": (7, 5, 3), "B": (4, 7, 4)}
QUELLE = Quelle((2, 3, 4), 94.0)


def saal(alpha=0.3, streu=0.9) -> Raum:
    return quader(*MASSE, Material("Wand", alpha, streu))


def test_grenzen_wie_eyring():
    """Diffus gestreut gilt Eyring: Die Grenzen sind seine Werte bei 0,8 und 1,2 mal alpha."""
    raum = saal()
    e = materialeinfluss([QUELLE], list(PLAETZE.values()), raum, startwerte=2, strahlen=20_000)
    assert e.t30_s.shape == (10, 2) and len(set(e.laeufe)) == 10
    flaechen = [f.flaeche_m2 for f in raum.flaechen]
    t = [
        nachhallzeit_eyring(raum.volumen_m3, flaechen, np.full(len(flaechen), a))
        for a in (0.36, 0.24)
    ]
    np.testing.assert_allclose(e.mittel_s, t, rtol=0.12)
    zufall, gesamt = e.grenzen_s(nur_zufall=True), e.grenzen_s()
    assert (gesamt[0] <= zufall[0]).all() and (gesamt[1] >= zufall[1]).all()


def test_faktoren_haben_grenzen():
    raum = mit_faktoren(saal((0.1,) * 14 + (0.9,) * 14, 0.6), 1.2, 2.0)
    m = raum.flaechen[0].material
    np.testing.assert_allclose(m.absorptionsgrad, [0.12] * 14 + [0.99] * 14)
    assert m.streugrad == 0.95
    m = mit_faktoren(saal(1.0, 1.0), 1.2, 2.0).flaechen[0].material
    assert (m.absorptionsgrad, m.streugrad) == (1.0, 1.0)  # wird nicht kleiner
    assert len({id(f.material) for f in raum.flaechen}) == 1  # Schichten bleiben zusammen


def test_ohne_werte():
    e = materialeinfluss([QUELLE], [(7, 5, 3)], saal(), startwerte=1, strahlen=500)
    leer = dataclasses.replace(e, t30_s=np.full_like(e.t30_s, np.nan))
    assert np.isnan(leer.grenzen_s()).all() and "nicht auswertbar" in leer.text
    with pytest.raises(ValueError, match="Startwert"):
        materialeinfluss([QUELLE], [(7, 5, 3)], saal(), startwerte=0)


def test_im_projekt(tmp_path):
    p = Projekt("Saal", saal(), {"L": QUELLE}, dict(PLAETZE))
    assert p.aktueller_materialeinfluss() is None
    p.berechne("Nachhall", strahlen=1000)
    e = p.berechne_materialeinfluss(startwerte=1, strahlen=2000)
    e.t30_s[0, 0] = np.nan
    assert e.punkte == ("A", "B") and p.aktueller_materialeinfluss() is e
    p.speichere(tmp_path / "saal.akufora")
    zurueck = lade_projekt(tmp_path / "saal.akufora").aktueller_materialeinfluss()
    np.testing.assert_allclose(zurueck.t30_s, e.t30_s, atol=1e-4)
    assert (zurueck.laeufe, zurueck.punkte) == (e.laeufe, e.punkte)
    p.erstelle_report(tmp_path / "saal.pdf")
    assert p.ohne_rohdaten().aktueller_materialeinfluss() is e
    assert p.ohne_ergebnisse().materialeinfluss is None and p.variante("x").materialeinfluss is None
    p.punkte_m["A"] = (6, 5, 3)
    assert p.materialeinfluss is e and p.aktueller_materialeinfluss() is None  # veraltet
    with pytest.raises(ValueError, match="Raum"):
        Projekt("leer").berechne_materialeinfluss()
