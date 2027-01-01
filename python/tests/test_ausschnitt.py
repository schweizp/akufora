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


def lies(sicht, x, y):
    """Was an diesem Ort der ersten Zeichenflaeche steht, x und y von 0 bis 1."""
    links, unten, rechts, oben = sicht._ablesungen[0].feld
    return sicht.lies(links + x * (rechts - links), unten + y * (oben - unten), 1 / 1000, 1 / 600)


def test_kurven_ablesen():
    sicht = Ausschnitt(x=(100, 1000), y=(60, 90))
    kurven = {"A": np.linspace(60, 87, 28), "B": np.linspace(62, 89, 28)}
    zeichne(sicht, zeichne_frequenzgang, kurven)
    stelle = lies(sicht, 0.5, (71.5 - 60) / 30)  # Mitte der Achse: 316 Hz, B liegt bei 74 dB
    assert stelle.text == "315 Hz\n▸ A: 72,0 dB\nB: 74,0 dB"
    links, unten, rechts, oben = sicht.felder[0]
    assert stelle.ort == pytest.approx(
        ((links + rechts) / 2, unten + 0.4 * (oben - unten)), abs=1e-3
    )
    assert sicht.lies(0.001, 0.5, 1 / 1000, 1 / 600) is None  # neben dem Diagramm


def test_ablesen_in_der_sprache_des_bildes():
    from akufora.texte import textsprache

    sicht = Ausschnitt()
    with textsprache("en"):
        zeichne(sicht, zeichne_frequenzgang, {"A": np.full(28, 71.25)})
    assert lies(sicht, 0.5, 0.5).text.endswith("A: 71.2 dB")


def test_karte_ablesen():
    from akufora import Quelle

    f = Publikumsflaeche([(0, 0, 0), (10, 0, 0), (10, 5, 0), (0, 5, 0)], raster_m=1)
    werte = np.linspace(80, 90, len(f.punkte_m))
    werte[0] = np.nan
    sicht = Ausschnitt()

    def male(flaeche, puffer, titel):
        zeichne_karte(flaeche, werte, puffer, titel, quellen={"PA": Quelle((3.5, 2.5, 4))})

    zeichne(sicht, male, f)

    def an(x, y):
        x = (x - sicht.x[0]) / np.ptp(sicht.x)
        return lies(sicht, x, (y - sicht.y[0]) / np.ptp(sicht.y)).text

    for nr in (7, 23, 49):
        x, y = f.lage_m(f.punkte_m)[nr]
        if (x, y) != (3.5, 2.5):
            wert = f"{werte[nr]:.1f}".replace(".", ",")
            assert an(x, y).startswith(f"{wert} dB\n")
    assert an(*f.lage_m(f.punkte_m)[0]).startswith("ohne Wert")
    assert an(3.5, 2.5).startswith("1 · PA\n") and "(3,5; 2,5) m" in an(3.5, 2.5)


def test_polardiagramm_ablesen():
    from akufora import Quelle
    from akufora.richtbild import zeichne_polar, zeichne_richtdiagramm

    niere = Quelle((0, 0, 0), richtcharakteristik=lambda r, f: np.repeat(
        (0.5 + 0.5 * r[:, :1]).astype(complex), len(f), axis=1))  # fmt: skip
    bilder = []
    for sicht in (Ausschnitt(), Ausschnitt(x=(0.1, 0.6), y=(0.2, 0.7))):
        zeichne(sicht, lambda q, p, t: zeichne_polar(q, p, t, [1000]), niere)
        bilder.append(sicht)
    ganz, nah = bilder
    # Links im waagrechten Schnitt: 90 Grad, die Niere liegt dort 6 dB tiefer
    assert lies(ganz, 0.1, 0.5).text == "90° links\n1 kHz: −6,0 dB"
    assert lies(ganz, 0.5, 0.9).text == "0°\n1 kHz: 0,0 dB"
    links, unten, rechts, oben = ganz._ablesungen[0].feld
    x, y = links + 0.1 * (rechts - links), (unten + oben) / 2
    stelle = nah.lies((x - 0.1) / 0.5, (y - 0.2) / 0.5, 1 / 1000, 1 / 600)
    assert stelle.text.startswith("90° links")
    gross = ganz.lies(x, y, 1 / 1000, 1 / 600).ort
    assert np.add(np.multiply(stelle.ort, 0.5), (0.1, 0.2)) == pytest.approx(gross)
    sicht = Ausschnitt()
    zeichne(sicht, lambda q, p, t: zeichne_richtdiagramm(q, p, t, "horizontal"), niere)
    assert lies(sicht, 17.5 / 28, 0.75).text == "1 kHz, 90° links: −6,0 dB"
