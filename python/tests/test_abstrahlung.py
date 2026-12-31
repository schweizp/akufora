# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import (
    Material,
    Projekt,
    Quelle,
    kugel,
    niere,
    oeffnungswinkel_grad,
    quader,
    zeichne_ballon,
    zeichne_polar,
    zeichne_richtdiagramm,
)
from akufora.abstrahlung import ballonkoerper, richtpegel_db, staerkste_richtung

NIERE = Quelle((0, 0, 0), richtcharakteristik=niere)
BANDPASS = [125, 1000]


def keule(richtung, frequenz_hz):
    """Waagrecht cos^2, senkrecht cos^8: schmaler in der Hoehe; hinten still."""
    x, y, z = np.asarray(richtung).T
    faktor = np.where(x > 0, x**2 * (1 - z**2) ** 3, 0.0)
    return np.repeat(faktor[:, None], len(frequenz_hz), axis=1).astype(complex)


def nach_links(richtung, frequenz_hz):
    """Niere, die nach links zeigt statt nach vorne."""
    faktor = 0.5 * (1 + richtung[:, 1:2])
    return np.repeat(faktor, len(frequenz_hz), axis=1).astype(complex)


def test_richtpegel():
    pegel = richtpegel_db(NIERE, [0, 90, -90, 180, 0], [0, 0, 0, 0, 90], BANDPASS)
    halb = 20 * np.log10(0.5)
    np.testing.assert_allclose(pegel[[0, 1, 2, 4], 0], [0, halb, halb, halb], atol=1e-9)
    assert pegel.shape == (5, 2) and np.all(pegel[3] <= -200)
    with pytest.raises(ValueError, match="Achse"):
        still = Quelle((0, 0, 0), richtcharakteristik=lambda r, f: 0 * kugel(r, f))
        richtpegel_db(still, 0, 0, [1000])
    with pytest.raises(ValueError, match="Nennfrequenz"):
        richtpegel_db(NIERE, 0, 0, [999])


def test_oeffnungswinkel():
    # Niere: (1 + cos w) / 2 = 10^(-6/20); Keule waagrecht cos^2, senkrecht cos^8
    faktor = 10 ** (-6 / 20)
    soll = 2 * np.degrees(np.arccos(2 * faktor - 1))
    np.testing.assert_allclose(oeffnungswinkel_grad(NIERE, BANDPASS), soll, atol=0.01)
    box = Quelle((0, 0, 0), richtcharakteristik=keule)
    soll = 2 * np.degrees(np.arccos([faktor ** (1 / 2), faktor ** (1 / 8)]))
    np.testing.assert_allclose(oeffnungswinkel_grad(box, [1000])[0], soll, atol=0.02)
    rund = Quelle((0, 0, 0), richtcharakteristik=kugel)
    np.testing.assert_allclose(oeffnungswinkel_grad(rund, [1000]), 360)
    with pytest.raises(ValueError, match="abfall_db"):
        oeffnungswinkel_grad(NIERE, [1000], 0)


def volumen(koerper):
    a, b, c, d = np.moveaxis(koerper.vierecke, 1, 0)
    return sum(np.sum(p * np.cross(q, r)) for p, q, r in ((a, b, c), (a, c, d))) / 6


def test_ballonkoerper():
    rund = ballonkoerper(Quelle((0, 0, 0)), 1000)
    # Geschlossen und nach aussen gerichtet: Volumen der Einheitskugel, positiv
    assert volumen(rund) == pytest.approx(4 / 3 * np.pi, rel=0.002)
    assert np.all(np.sum(rund.normalen * rund.vierecke.mean(axis=1), axis=1) > 0)

    k = ballonkoerper(NIERE, 1000, bereich_db=20)
    ecken = k.vierecke.reshape(-1, 3)
    np.testing.assert_allclose(ecken[:, 0].max(), 1, atol=1e-9)
    laenge = np.linalg.norm(ecken, axis=1)
    winkel_cos = np.divide(ecken[:, 0], laenge, where=laenge > 1e-9, out=np.zeros(len(laenge)))
    soll = np.maximum(1 + np.log10(np.maximum((1 + winkel_cos) / 2, 1e-9)), 0)
    np.testing.assert_allclose(laenge[laenge > 1e-9], soll[laenge > 1e-9], atol=1e-6)
    assert np.all(np.isfinite(k.normalen))
    with pytest.raises(ValueError, match="bereich_db"):
        ballonkoerper(NIERE, 1000, 0)


def test_staerkste_richtung():
    azimut, elevation, pegel = staerkste_richtung(
        Quelle((0, 0, 0), richtcharakteristik=nach_links), 1000
    )
    assert (azimut, elevation) == (90, 0)
    assert pegel == pytest.approx(20 * np.log10(2))


@pytest.fixture
def bilder(monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    gesammelt = []
    monkeypatch.setattr(Figure, "savefig", lambda bild, *a, **k: gesammelt.append(bild))
    return gesammelt


def alle_texte(bild):
    return [t.get_text() for a in bild.axes for t in a.texts]


def test_bild_ballon(bilder):
    zeichne_ballon(NIERE, "b.png", "Niere", [500, 1000, 2000])
    assert [a.get_title() for a in bilder[0].axes[:3]] == ["500 Hz", "1 kHz", "2 kHz"]
    texte = alle_texte(bilder[0])
    assert texte.count("−6 dB: 180° × 180°") == 3
    assert "Pegel relativ zur Achse; Mitte des Körpers = −30 dB" in texte

    # Verdrehte Daten fallen auf
    zeichne_ballon(Quelle((0, 0, 0), richtcharakteristik=nach_links), "b.png", "X", 1000)
    assert any("+6,0 dB bei Azimut 90°" in t for t in alle_texte(bilder[1]))
    for falsch in ([], [1000] * 9):
        with pytest.raises(ValueError, match="1 bis 8"):
            zeichne_ballon(NIERE, "b.png", "X", falsch)


def test_bild_polar(bilder):
    zeichne_polar(Quelle((0, 0, 0), richtcharakteristik=nach_links), "p.png", "X", [1000])
    waagrecht, senkrecht = bilder[0].axes
    winkel, pegel = waagrecht.lines[0].get_data()
    assert np.ptp(winkel) == pytest.approx(2 * np.pi)
    assert np.degrees(winkel[np.argmax(pegel)]) == pytest.approx(90)  # gegen den Uhrzeigersinn
    assert waagrecht.get_theta_direction() == 1
    assert waagrecht.get_theta_offset() == pytest.approx(np.pi / 2)  # vorne ist oben
    np.testing.assert_allclose(senkrecht.lines[0].get_ydata(), 0, atol=1e-9)
    assert np.ptp(waagrecht.get_xlim()) == pytest.approx(2 * np.pi)
    zeichne_polar(NIERE, "p.png", "X", [1000])
    assert min(bilder[1].axes[0].lines[0].get_ydata()) == -30  # abgeschnitten
    legende = [t.get_text() for t in bilder[1].axes[1].get_legend().get_texts()]
    assert legende == ["1 kHz: 180° × 180°"]


def test_bild_richtdiagramm(bilder):
    box = Quelle((0, 0, 0), richtcharakteristik=keule)
    zeichne_richtdiagramm(box, "r.png", "X")
    zeichne_richtdiagramm(box, "r.png", "X", richtung="vertikal")
    zeichne_richtdiagramm(Quelle((0, 0, 0), richtcharakteristik=nach_links), "r.png", "X")
    waagrecht, senkrecht = bilder[0].axes[:2]
    assert waagrecht.get_title(loc="left") == "Horizontal: + links, − rechts"
    assert [a.get_title(loc="left") for a in bilder[1].axes[:1]] == ["Vertikal: + oben, − unten"]
    # Pegel der Keule: cos^2 waagrecht, cos^8 senkrecht, hinten still
    for achse, hoch in ((waagrecht, 2), (senkrecht, 8), (bilder[1].axes[0], 8)):
        (feld,) = achse.collections
        werte = feld.get_array().reshape(181, 28)
        winkel = np.arange(-180, 181, 2)
        vorne = np.abs(winkel) < 80
        soll = 20 * hoch * np.log10(np.cos(np.radians(winkel[vorne])))
        np.testing.assert_allclose(werte[vorne, 9], soll, atol=1e-6)
        assert werte[np.abs(winkel) > 90].max() < -100
        grenze = np.degrees(np.arccos(10 ** (-6 / 20 / hoch)))
        linien = [t.get_data().values for t in achse.patches]
        np.testing.assert_allclose(np.max(linien, axis=0), grenze, atol=0.05)
        np.testing.assert_allclose(np.min(linien, axis=0), -grenze, atol=0.05)
    links = bilder[2].axes[0].collections[0].get_array().reshape(181, 28)
    assert np.arange(-180, 181, 2)[links[:, 9] == links[:, 9].max()].mean() > 0  # positiv = links
    with pytest.raises(ValueError, match="richtung"):
        zeichne_richtdiagramm(box, "r.png", "X", richtung="oben")


def test_polar_mit_einer_richtung(bilder):
    zeichne_polar(NIERE, "p.png", "X", [1000], richtung="vertikal")
    (achse,) = bilder[0].axes
    assert achse.get_title() == "Vertikal, von rechts gesehen" and achse.get_legend()


def test_ballon_im_raum(bilder):
    p = Projekt("Saal", raum=quader(20, 10, 6, Material("Putz", 0.1)))
    p.quellen["Links"] = Quelle((5, 5, 3), richtcharakteristik=niere, azimut_grad=90)
    p.zeichne_ansicht("a.png", ansicht="oben", ballon_hz=1000)
    from matplotlib.collections import PolyCollection

    (koerper,) = [c for c in bilder[0].axes[0].collections if isinstance(c, PolyCollection)]
    ecken = np.concatenate([w.vertices for w in koerper.get_paths()])
    # Zeigt nach +y, Laenge auf Achse ein Zehntel des Raums
    np.testing.assert_allclose(ecken[:, 1].max(), 5 + 2, atol=1e-6)
    c = np.cos(np.linspace(0, 3, 1000))
    hinten = (np.maximum(1 + 20 * np.log10((1 + c) / 2) / 30, 0) * c).min()
    np.testing.assert_allclose(ecken[:, 1].min(), 5 + 2 * hinten, atol=2e-3)
    assert any("Abstrahlung bei 1 kHz" in t for t in alle_texte(bilder[0]))
    p.zeichne_ballon("Links", "b.png")
    p.zeichne_polar("Links", "b.png")
    p.zeichne_richtdiagramm("Links", "b.png")
    assert "Richtcharakteristik: Links" in alle_texte(bilder[3])
    assert "Richtcharakteristik: Links" in alle_texte(bilder[2])
    with pytest.raises(ValueError, match="Quellen gibt es nicht"):
        p.zeichne_polar("X", "b.png")
