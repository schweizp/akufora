# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import (
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    quader,
    terzpegel,
    zeichne_ansicht,
)
from akufora.ansicht import _Bildspeicher, _fuelle_karte, _kamera, _kanten
from akufora.geometrie import Polygon, Raum

pytest.importorskip("matplotlib")
PUTZ, HOLZ = Material("Putz", 0.1), Material("Holz", 0.1)
ROT, BLAU = np.array([1.0, 0, 0]), np.array([0, 0, 1.0])


def farbe_bei(speicher, punkt):
    lage = speicher.kamera.bild(np.asarray(punkt, dtype=float))[0]
    x, y = ((lage - speicher.unten) / speicher.schritt).astype(int)
    return speicher.farbe[y, x]


@pytest.fixture
def bilder(monkeypatch):
    from matplotlib.figure import Figure

    gesammelt = []
    monkeypatch.setattr(Figure, "savefig", lambda bild, *a, **k: gesammelt.append(bild))
    return gesammelt


def texte(bild):
    return [t.get_text() for t in bild.axes[0].texts]


def test_standardansichten():
    punkt = np.array([3.0, 5.0, 7.0])
    np.testing.assert_allclose(_kamera("oben", None, None).bild(punkt)[0], [3, 5], atol=1e-12)
    np.testing.assert_allclose(_kamera("seite", None, None).bild(punkt)[0], [3, 7], atol=1e-12)
    # Blick gegen die x-Richtung: y zeigt nach rechts
    np.testing.assert_allclose(_kamera("vorne", None, None).bild(punkt)[0], [5, 7], atol=1e-12)
    # Von oben liegt Hoeheres naeher an der Kamera
    tiefe = _kamera("oben", None, None).bild(np.array([(0, 0, 0), (0, 0, 2)]))[1]
    assert tiefe[1] == pytest.approx(tiefe[0] - 2)


def test_blick_vom_platz():
    kamera = _kamera("schraeg", (1, 2, 1.2), (11, 2, 1.2))
    lage, tiefe = kamera.bild(np.array([(11, 2, 1.2), (6, 1, 1.7), (0, 2, 1.2)]))
    np.testing.assert_allclose(lage[0], 0, atol=1e-12)
    # 5 m voraus, 1 m rechts, 0,5 m hoeher: Tangens der Winkel
    np.testing.assert_allclose(lage[1], [0.2, 0.1])
    assert tiefe[1] == pytest.approx(5) and np.isnan(lage[2]).all()


@pytest.mark.parametrize("auge", [None, (-3.0, 1.0, 4.0)])
def test_strahl_kehrt_projektion_um(auge):
    kamera = _kamera((20, 30), auge, None if auge is None else (4, 5, 1))
    punkte = np.random.default_rng(1).uniform(0, 8, (20, 3))
    lage, tiefe = kamera.bild(punkte)
    anfang, richtung = kamera.strahl(lage)
    np.testing.assert_allclose(anfang + tiefe[:, None] * richtung, punkte, atol=1e-9)


@pytest.mark.parametrize("auge", [None, (5.0, 5.0, 20.0)])
def test_oberes_verdeckt_unteres(auge):
    # Unabhaengig von der Reihenfolge des Zeichnens
    unten = Publikumsflaeche([(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)])
    rang = Publikumsflaeche([(6, 0, 4), (10, 0, 4), (10, 10, 4), (6, 10, 4)])
    for reihenfolge in ([(unten, ROT), (rang, BLAU)], [(rang, BLAU), (unten, ROT)]):
        speicher = _Bildspeicher(
            _kamera("oben", auge, None if auge is None else (5, 5, 0)),
            *(((0, 0), (10, 10)) if auge is None else ((-0.4, -0.4), (0.4, 0.4))),
        )
        for flaeche, farbe in reihenfolge:
            anzahl = len(flaeche.punkte_m)
            werte = np.full(anzahl, farbe[0])
            _fuelle_karte(speicher, flaeche, np.tile(farbe, (anzahl, 1)), werte, 0.0)
        np.testing.assert_array_equal(farbe_bei(speicher, (8, 5, 4)), BLAU)
        np.testing.assert_array_equal(farbe_bei(speicher, (3, 5, 0)), ROT)


def test_jede_zelle_hat_ihre_farbe():
    # Schraeg gedrehte Tribuene mit laenglichen Zellen
    ecken = np.array([(0, 0, 0), (9, 3, 0), (8, 6, 1.6), (-1, 3, 1.6)], dtype=float)
    flaeche = Publikumsflaeche(ecken, raster_m=2.0)
    farben = np.random.default_rng(2).uniform(size=(len(flaeche.punkte_m), 3))
    speicher = _Bildspeicher(_kamera("schraeg", None, None), (-12, -12), (12, 12))
    _fuelle_karte(speicher, flaeche, farben, farben[:, 0], 0.0)
    for zelle, farbe in zip(flaeche.zellen_m, farben, strict=True):
        for anteil in (0.0, 0.9):  # Mitte und fast in den Ecken
            for ecke in zelle:
                ort = zelle.mean(axis=0) * (1 - anteil) + anteil * ecke
                np.testing.assert_array_equal(farbe_bei(speicher, ort), farbe)
    belegt = np.isfinite(speicher.wert)  # zu jedem Bildpunkt der Karte der Wert seiner Zelle
    assert belegt.any()
    np.testing.assert_allclose(speicher.wert[belegt], speicher.farbe[belegt][:, 0], rtol=1e-6)


def test_kanten_innerhalb_einer_ebene_entfallen():
    # Boden aus zwei Dreiecken: die Diagonale ist keine Raumkante
    r = quader(4, 3, 2, PUTZ)
    e = r.flaechen[4].ecken_m
    geteilt = [Polygon(e[[0, 1, 2]], PUTZ), Polygon(e[[0, 2, 3]], PUTZ)]
    flaechen = [*r.flaechen[:4], *geteilt, r.flaechen[5]]
    strecken, vorne = _kanten(flaechen, [True] * 7)
    assert len(strecken) == 12 and vorne.all()
    # Von aussen zeigen nur drei Seiten ihre Innenseite: neun Kanten grenzen daran
    kamera = _kamera("schraeg", None, None)
    innen = [kamera.sieht(f.normale, f.ecken_m[0]) for f in r.flaechen]
    assert sum(innen) == 3 and np.count_nonzero(_kanten(r.flaechen, innen)[1]) == 9


def saal():
    projekt = Projekt("Saal", raum=quader(12, 8, 5, [PUTZ, PUTZ, PUTZ, PUTZ, HOLZ, PUTZ]))
    projekt.quellen["Links"] = Quelle((1, 2, 3), 90, azimut_grad=10)
    projekt.quellen["Rechts"] = Quelle((1, 6, 3), 90)
    projekt.punkte_m["Mitte"] = (8, 4, 1.2)
    projekt.publikum["Parkett"] = Publikumsflaeche([(3, 1, 0), (8, 1, 0), (8, 7, 0), (3, 7, 0)])
    projekt.publikum["Rang"] = Publikumsflaeche([(9, 1, 2), (11, 1, 2), (11, 7, 3), (9, 7, 3)])
    projekt.schnitte["Quer"] = Schnittebene(von_m=(6, 0), bis_m=(6, 8), raster_m=1)
    return projekt


def legende(bild):
    from matplotlib.text import Text

    return {t.get_text() for t in bild.axes[0].findobj(Text)} - set(texte(bild))


def test_projekt(bilder, tmp_path):
    projekt = saal()
    for name in ("Parkett", "Rang"):
        projekt.berechne(name, "direktschall", flaeche=name)
    projekt.berechne("Laut", "direktschall", flaeche="Rang")
    projekt.berechne("Quer", "wellen", schnitt="Quer", f_max_hz=40, dauer_s=0.2)
    ziel = tmp_path / "a.png"
    projekt.zeichne_ansicht(ziel, ["Parkett", "Rang"], plaetze=True, ziellinien=True)
    assert {"1", "2", "A", "Saal"} < set(texte(bilder[-1]))
    assert {"Links", "Rechts", "Mitte"} < legende(bilder[-1])
    assert "Parkett, Rang: Summenpegel dB(A), 20 Hz bis 10 kHz" in texte(bilder[-1])
    # Gemeinsame Skala: oberste Grenze ueber dem hoechsten Wert beider Flaechen
    farbbalken = bilder[-1].axes[0].child_axes[0]
    alle = [projekt.ergebnisse[n].daten.terzpegel_db() for n in ("Parkett", "Rang")]
    from akufora import summenpegel

    hoechster = max(summenpegel(p, "A").max() for p in alle)
    assert 0 <= farbbalken.get_ylim()[1] - hoechster <= 3

    projekt.solo("Rechts")
    projekt.zeichne_ansicht(ziel, von_platz="Mitte", plaetze=True)
    assert "2" in texte(bilder[-1]) and "Rechts" in legende(bilder[-1])  # behaelt die Nummer
    assert not {"Links", "Mitte"} & legende(bilder[-1])
    assert "Saal: Blick von Mitte" in texte(bilder[-1])
    assert not bilder[-1].axes[0].child_axes  # ohne Ergebnis keine Legende
    projekt.solo()

    for angaben, meldung in (
        (dict(ergebnisse=["Rang", "Laut"]), "Mehrere Ergebnisse"),
        (dict(ergebnisse=["Rang", "Quer"]), "passen nicht zusammen"),
        (dict(von_platz="Balkon"), "Balkon"),
        (dict(ansicht="hinten"), "hinten"),
        (dict(ansicht=(0, 100)), "zwischen -90 und 90"),
        (dict(ohne=["Vorhang"]), "Vorhang"),
        (dict(auge_m=(1, 1, 1)), "gehören zusammen"),
        (dict(von_platz="Mitte", oeffnung_grad=170), "oeffnung_grad"),
    ):
        with pytest.raises(ValueError, match=meldung):
            projekt.zeichne_ansicht(ziel, **angaben)
    projekt.quellen["Links"] = Quelle((1, 3, 3), 90)
    with pytest.raises(ValueError, match="veraltet"):
        projekt.zeichne_ansicht(ziel, "Rang")


def bildmitte(bild):
    farben = np.asarray(bild.axes[0].images[0].get_array())
    return farben[farben.shape[0] // 2, farben.shape[1] // 2]


def test_ausblenden(bilder, tmp_path):
    # Von unten sieht man die Innenseite der Decke; ohne sie bleibt der Grund weiss
    raum = quader(12, 8, 5, [PUTZ, PUTZ, PUTZ, PUTZ, PUTZ, HOLZ])
    for ohne in ((), ("Decke",), ("Holz",)):
        zeichne_ansicht(raum, tmp_path / "a.png", "T", ansicht=(-90, -90), ohne=ohne)
    assert (bildmitte(bilder[0]) < 0.95).all()
    assert (bildmitte(bilder[1]) == 1).all() and (bildmitte(bilder[2]) == 1).all()


@pytest.mark.parametrize("endung", ["png", "svg", "pdf"])
def test_dateiformate(tmp_path, endung):
    flaeche = Publikumsflaeche([(3, 1, 0), (8, 1, 0), (8, 7, 0), (3, 7, 0)])
    werte = terzpegel([Quelle((1, 2, 3), 90)], flaeche.punkte_m)[:, 17]
    werte[0] = np.nan
    pfad = tmp_path / f"a.{endung}"
    zeichne_ansicht(quader(12, 8, 5, PUTZ), pfad, "T", [(flaeche, werte)], unterzeile="Terz 1 kHz")
    assert pfad.stat().st_size > 5000
    with pytest.raises(ValueError, match="einen Wert je Platz"):
        zeichne_ansicht(quader(12, 8, 5, PUTZ), pfad, "T", [(flaeche, werte[1:])])


def test_offener_raum(bilder, tmp_path):
    platte = Polygon([(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)], PUTZ, "Boden")
    zeichne_ansicht(
        Raum([platte]), tmp_path / "a.png", "T", quellen={"Q": Quelle((2, 1, 2), 90)},
        ziellinien=True,
    )  # fmt: skip
    assert "1" in texte(bilder[0]) and "Q" in legende(bilder[0])
