# SPDX-License-Identifier: GPL-3.0-or-later
"""Ausschnitte von Diagrammen und Karten."""

import io

import numpy as np
import pytest

pytest.importorskip("matplotlib")

from matplotlib import image  # noqa: E402

from akufora import Publikumsflaeche  # noqa: E402
from akufora.ausschnitt import Ausschnitt, zeige_ausschnitt  # noqa: E402
from akufora.diagramm import zeichne_frequenzgang  # noqa: E402
from akufora.karte import zeichne_karte  # noqa: E402


def zeichne(sicht, was=zeichne_frequenzgang, *daten):
    puffer = io.BytesIO()
    daten = daten or ({"A": np.linspace(60, 87, 28)},)
    with zeige_ausschnitt(sicht):
        was(*daten, puffer, "T")
    return image.imread(io.BytesIO(puffer.getvalue()))


def test_grenzen_und_lage_der_achsen():
    sicht = Ausschnitt()
    zeichne(sicht)
    assert sicht.ganz and sicht.log_x and not sicht.lupe
    assert sicht.x == sicht.ganz_x == (18, 11500) and sicht.name_x == "Frequenz in Hz"
    nah = Ausschnitt(x=(100, 1000), y=(70, 80))
    bild = zeichne(nah)
    assert nah.x == (100, 1000) and nah.y == (70, 80) and nah.ganz_x == (18, 11500)
    ((links, unten, rechts, oben),) = nah.felder
    assert 0 < links < rechts < 1 and 0 < unten < oben < 1
    # Die Kurve steigt um 1 dB je Terz: 1 kHz ist das 18. Band, dort steht sie bei 77 dB
    hoehe, breite = bild.shape[:2]
    spalte = bild[:, int((links + 0.995 * (rechts - links)) * breite), :3]
    blau = np.flatnonzero((spalte[:, 2] - spalte[:, 0]) > 0.4)
    pegel = 70 + 10 * ((1 - blau.mean() / hoehe) - unten) / (oben - unten)
    assert pegel == pytest.approx(77, abs=0.15)


def test_karte_behaelt_den_massstab():
    f = Publikumsflaeche([(0, 0, 0), (10, 0, 0), (10, 5, 0), (0, 5, 0)], raster_m=1)
    werte = np.linspace(80, 90, len(f.punkte_m))
    sicht = Ausschnitt()
    zeichne(sicht, zeichne_karte, f, werte)
    laenge, hoehe = np.ptp(sicht.ganz_x), np.ptp(sicht.ganz_y)
    nah = Ausschnitt(x=(2, 4))
    zeichne(nah, zeichne_karte, f, werte)
    assert nah.gekoppelt and nah.x == pytest.approx((2, 4))
    assert np.ptp(nah.y) == pytest.approx(2 * hoehe / laenge)
    assert np.mean(nah.y) == pytest.approx(np.mean(sicht.ganz_y))


def test_bilder_ohne_achsen_werden_als_ganzes_groesser():
    from akufora import Quelle
    from akufora.richtbild import zeichne_polar

    ganz, teil = Ausschnitt(), Ausschnitt((0, 0.5), (0.5, 1))
    alles = zeichne(ganz, zeichne_polar, Quelle((0, 0, 1)))
    oben_links = zeichne(teil, zeichne_polar, Quelle((0, 0, 1)))
    assert ganz.lupe and ganz.ganz and not teil.ganz and teil.felder == [(0, 0, 1, 1)]
    assert np.allclose(oben_links.shape[:2], alles.shape[:2], atol=3)  # gleich viele Bildpunkte


@pytest.mark.parametrize("x", [(5, 5), (9, 2), (0, 100), (float("nan"), 3)])
def test_unmoegliche_grenzen(x):
    with pytest.raises(ValueError, match="Ausschnitt|Frequenzachse"):
        zeichne(Ausschnitt(x=x))
