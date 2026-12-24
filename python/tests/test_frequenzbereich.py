# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik import (
    Farbskala,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    haeufigkeit,
    kennwerte,
    quader,
    summenpegel,
)
from raumakustik.direktschall import a_bewertung_db
from raumakustik.groessen import pegel_im_bereich, terzen


@pytest.fixture(scope="module")
def saal():
    p = Projekt("Saal", raum=quader(12, 9, 6, Material("Putz", 0.2, 0.5)))
    p.quellen["Links"] = Quelle((2, 3, 3), np.linspace(100, 80, 28))
    p.quellen["Rechts"] = Quelle((2, 6, 3), 90)
    p.publikum["Parkett"] = Publikumsflaeche(
        [(4, 2, 0), (10, 2, 0), (10, 7, 0), (4, 7, 0)], raster_m=1
    )
    p.berechne("Direkt", "direktschall", flaeche="Parkett")
    p.berechne("Hall", flaeche="Parkett", strahlen=3000, radius_m=0.9, seed=1)
    return p


def test_terzen():
    assert terzen(1000) == slice(17, 18) and terzen((63, 125)) == slice(5, 9)
    for falsch in ((125, 63), (63, 63), (63, 80, 100), (60, 125), 60):
        with pytest.raises(ValueError):
            terzen(falsch)


def test_pegel_im_bereich():
    # Vier gleich laute Terzen: + 10 lg 4; A-bewertet bei 1 kHz +-0 dB
    pegel = np.full((1, 28), 90.0)
    werte, text = pegel_im_bereich(pegel, (63, 125), "Z")
    assert werte[0] == pytest.approx(90 + 10 * np.log10(4))
    assert text == "Pegel unbewertet, Terzen 63 Hz bis 125 Hz"
    werte, text = pegel_im_bereich(pegel, 1000, "A")
    assert werte[0] == pytest.approx(90, abs=0.01) and text == "Pegel dB(A), Terz 1 kHz"
    # Bei 100 Hz dämpft die A-Bewertung um 19,1 dB (IEC 61672-1)
    assert pegel_im_bereich(pegel, 100, "A")[0][0] == pytest.approx(90 - 19.1, abs=0.05)
    # Nicht gerechnete Terzen: fehlen in der Gesamtsumme, machen einen Bereich ungueltig
    pegel[:, 12:] = np.nan
    werte, text = pegel_im_bereich(pegel, None, "Z")
    assert werte[0] == pytest.approx(90 + 10 * np.log10(12)) and "20 Hz bis 250 Hz" in text
    assert np.isnan(pegel_im_bereich(pegel, (200, 315), "Z")[0][0])
    with pytest.raises(ValueError, match="Bewertung"):
        pegel_im_bereich(pegel, None, "C")


def test_projekt(saal):
    einzeln = [saal.kartenwerte("Direkt", "pegel", f) for f in (63, 80, 100, 125)]
    summe = 10 * np.log10(np.sum(10 ** (np.array(einzeln) / 10), axis=0))
    np.testing.assert_allclose(saal.kartenwerte("Direkt", "pegel", (63, 125)), summe)
    # Alles zusammen ist der gewohnte Summenpegel, bewertet und unbewertet
    alle, terzpegel = (20, 10000), saal.ergebnisse["Direkt"].daten.terzpegel_db()
    np.testing.assert_allclose(
        saal.kartenwerte("Direkt", "pegel", alle, "A"), saal.kartenwerte("Direkt")
    )
    np.testing.assert_allclose(
        saal.kartenwerte("Direkt", bewertung="Z"), summenpegel(terzpegel, "Z")
    )
    np.testing.assert_allclose(
        saal.kartenwerte("Direkt", band_hz=1000, bewertung="A"),
        saal.kartenwerte("Direkt", band_hz=1000) + a_bewertung_db(1000.0),
    )
    # Kennwerte: Mittel der Terzwerte
    c80 = kennwerte(saal.ergebnisse["Hall"].daten).c80_db
    np.testing.assert_allclose(
        saal.kartenwerte("Hall", "c80", (500, 2000)), c80[:, 14:21].mean(axis=1)
    )
    solo = saal.variante("Solo")
    solo.solo("Rechts")
    solo.berechne("Hall", flaeche="Parkett", strahlen=1000, radius_m=0.9, seed=1)
    g = [solo.kartenwerte("Hall", "g", f) for f in (1000, 1250)]
    np.testing.assert_allclose(solo.kartenwerte("Hall", "g", (1000, 1250)), np.mean(g, axis=0))


def test_unpassende_angaben(saal, tmp_path):
    with pytest.raises(ValueError, match="nur fuer den Pegel"):
        saal.kartenwerte("Hall", "c80", bewertung="A")
    with pytest.raises(ValueError, match="festes Frequenzband"):
        saal.kartenwerte("Hall", "echo_sprache", (500, 1000))
    with pytest.raises(ValueError, match="eigene Funktion"):
        saal.zeichne_differenz("Direkt", saal, tmp_path / "x.png", len, bewertung="A")
    with pytest.raises(ValueError, match="Entweder werte"):
        saal.zeichne_karte("Direkt", tmp_path / "x.png", np.zeros(30), bewertung="A")


def test_wellen_nur_im_gerechneten_bereich():
    p = Projekt("Bass", raum=quader(4, 3, 2.5, Material("Putz", 0.2)))
    p.quellen["Sub"] = Quelle((0.5, 0.5, 0.5), 90)
    p.publikum["Platz"] = Publikumsflaeche([(1, 1, 0), (3, 1, 0), (3, 2, 0), (1, 2, 0)])
    p.berechne("W", "wellen", flaeche="Platz", f_max_hz=80, dauer_s=0.3)
    terzpegel = p.ergebnisse["W"].daten.terzpegel_db()[:, 3:7]
    np.testing.assert_allclose(
        p.kartenwerte("W", band_hz=(40, 80)), summenpegel_z(terzpegel), atol=1e-9
    )
    assert (p.kartenwerte("W", bewertung="A") < p.kartenwerte("W") - 20).all()
    with pytest.raises(ValueError, match="an keinem Platz"):
        p.kartenwerte("W", band_hz=(63, 125))


def summenpegel_z(pegel):
    return 10 * np.log10(np.sum(10 ** (pegel / 10), axis=1))


def test_haeufigkeit():
    werte = [79, 80, 82.9, 83, 86, 90, np.nan, -np.inf]
    ist = haeufigkeit(werte, [80, 83, 86])
    np.testing.assert_allclose(ist, np.array([1, 2, 2, 1]) / 8)
    # Normalverteilung: 68,3 % innerhalb einer Standardabweichung
    normal = np.random.default_rng(1).standard_normal(200_000)
    np.testing.assert_allclose(
        haeufigkeit(normal, [-1, 0, 1]), [0.1587, 0.3413, 0.3413, 0.1587], atol=4e-3
    )
    for werte, grenzen in (([], [0, 1]), ([1], [1]), ([1], [2, 1]), ([[1]], [0, 1])):
        with pytest.raises(ValueError):
            haeufigkeit(werte, grenzen)


def test_histogramm_im_bild(saal, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    bilder = []
    sichere = Figure.savefig
    monkeypatch.setattr(
        Figure, "savefig", lambda self, *a, **k: (bilder.append(self), sichere(self, *a, **k))
    )
    # Mittel 83,8; Summe der Abweichungsquadrate 964,8, geteilt durch 30 ergibt 5,67^2
    werte = np.repeat([70.0, 81, 84, 90], [3, 6, 12, 9])
    skala = Farbskala("S", ["#0e3d7e", "#0aac23", "#dc3c3d"], [80, 82, 88], stufig=False)
    for angaben in (
        {"grenzen": [80, 83, 86]}, {"grenzen": [80, 83, 86], "stufenlos": True},
        {"farbskala": skala},
    ):  # fmt: skip
        saal.zeichne_karte("Direkt", tmp_path / "h.png", werte, histogramm=True, **angaben)
        achse = bilder[-1].axes[0].child_axes[0]
        texte = [t.get_text() for t in achse.texts]
        assert texte[:-2] == ["10 %", "20 %", "40 %", "30 %"]
        assert texte[-2:] == ["Anteil der Fläche", "Standardabweichung\n5,7 dB"]
        balken = [f for f in achse.patches if f.get_facecolor()[:3] == (0x8C / 255,) * 3]
        breiten = [b.get_width() for b in balken]
        np.testing.assert_allclose(np.divide(breiten, max(breiten)), [0.25, 0.5, 1, 0.75])
