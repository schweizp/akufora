# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import Material, Projekt, Quelle, extrusion, quader
from akufora.geometrie import Polygon, Raum
from akufora.wege import beschrifte_wege

HART = Material("Hart", 0.1)


@pytest.fixture
def projekt():
    raum = quader(10, 8, 4, HART)
    p = Projekt("Saal", raum=raum)
    p.quellen["Links"] = Quelle((1, 2, 3), 90, verzoegerung_s=0.002)
    p.quellen["Rechts"] = Quelle((1, 6, 3), 90)
    p.punkte_m.update({"Mitte": (7, 4, 1.2), "Seite": (6, 1.5, 1.2)})
    return p


def test_wege_folgen_dem_reflexionsgesetz(projekt):
    """Laenge passt zur Laufzeit, Einfalls- gleich Ausfallswinkel, Punkte liegen auf der Flaeche."""
    c = projekt.luft.schallgeschwindigkeit_m_s
    gesehen = set()
    for name, quelle in projekt.quellen.items():
        for a in projekt._ankuenfte("Seite", 3, name)[name]:
            weg = a.weg_m
            assert weg.shape == (len(a.folge) + 2, 3)
            np.testing.assert_allclose(weg[[0, -1]], [quelle.position_m, (6, 1.5, 1.2)])
            schritte = np.diff(weg, axis=0)
            laenge = np.linalg.norm(schritte, axis=1)
            assert laenge.sum() / c + quelle.verzoegerung_s == pytest.approx(a.zeit_s)
            richtung = schritte / laenge[:, None]
            for i, nr in enumerate(a.folge):
                f = projekt.raum.flaechen[nr]
                assert f.abstand_m(weg[i + 1]) == pytest.approx(0, abs=1e-9)
                gespiegelt = richtung[i] - 2 * (richtung[i] @ f.normale) * f.normale
                np.testing.assert_allclose(richtung[i + 1], gespiegelt, atol=1e-9)
            gesehen.add(len(a.folge))
    assert gesehen == {0, 1, 2, 3}


def test_deckenreflexion_von_hand():
    p = Projekt("Saal", raum=quader(10, 8, 4, HART), quellen={"Q": Quelle((2, 4, 3))})
    p.punkte_m["P"] = (8, 4, 1)
    wege = {w.name: w for w in p.reflexionswege("P", ordnung=1, anzahl=6)}
    # Spiegelbild in 5 m Hoehe: Decke (z = 4) nach einem Viertel des Wegs getroffen
    np.testing.assert_allclose(wege["Decke"].punkte_m, [(2, 4, 3), (3.5, 4, 4), (8, 4, 1)])
    c = p.luft.schallgeschwindigkeit_m_s
    soll = (np.hypot(6, 4) - np.hypot(6, 2)) / c * 1e3
    assert wege["Decke"].zeit_ms == pytest.approx(soll)


def test_auswahl(projekt):
    alle = projekt.reflexionswege("Seite")
    nummeriert = sorted((w for w in alle if w.nummer), key=lambda w: w.nummer)
    assert [w.nummer for w in nummeriert] == list(range(1, 7))  # zwei Boxen, vier Reflexionen
    assert np.all(np.diff([w.zeit_ms for w in nummeriert]) >= 0)
    ohne = [w.pegel_db for w in alle if w.ordnung and not w.nummer]
    assert min(w.pegel_db for w in nummeriert if w.ordnung) >= max(ohne)

    spaet = projekt.reflexionswege("Seite", ab_ms=15, bis_ms=30, anzahl=3)
    assert all(15 <= w.zeit_ms <= 30 for w in spaet if w.nummer and w.ordnung)
    assert sum(1 for w in spaet if w.nummer and w.ordnung) == 3
    assert {w.quelle for w in projekt.reflexionswege("Seite", quellen="Links")} == {"Links"}
    assert max(w.ordnung for w in projekt.reflexionswege("Seite", ordnung=1)) == 1
    texte = beschrifte_wege(projekt.reflexionswege("Seite", band_hz=1000), direktschall=True)
    assert texte[1].startswith("Direktschall Links\n0,0 ms, ") and texte[1].endswith(" dB")


def test_genaue_grenze_unter_dem_lautesten(projekt):
    alle = projekt.reflexionswege("Seite")
    lautester = max(w.pegel_db for w in alle)
    for grenze_db in (0, 3, 7.5, 12, 200):
        wege = projekt.reflexionswege("Seite", leiser_db=grenze_db)
        erwartet = {w.schluessel for w in alle if w.pegel_db >= lautester - grenze_db}
        assert {w.schluessel for w in wege} == erwartet
        relativ = projekt.reflexionswege("Seite", leiser_db=grenze_db, relativ=True)
        assert {w.schluessel for w in relativ} == erwartet
    with pytest.raises(ValueError, match="leiser_db"):
        projekt.reflexionswege("Seite", leiser_db=-1)


def test_fehler(projekt):
    with pytest.raises(ValueError, match="Hörplatz 'X'"):
        projekt.reflexionswege("X")
    with pytest.raises(ValueError, match="Quellen gibt es nicht"):
        projekt.reflexionswege("Mitte", quellen="X")
    projekt.schalte_stumm("Links")
    with pytest.raises(ValueError, match="stumm: Links"):
        projekt.reflexionswege("Mitte", quellen=["Links"])
    for angaben in ({"anzahl": -1}, {"bis_ms": 0}, {"band_hz": 999}):
        with pytest.raises(ValueError):
            projekt.reflexionswege("Mitte", **angaben)
    projekt.raum = None
    with pytest.raises(ValueError, match="brauchen einen Raum"):
        projekt.reflexionswege("Mitte")


def test_flaeche_ohne_namen_heisst_nach_dem_material():
    raum = quader(10, 8, 4, HART)
    raum = Raum([Polygon(f.ecken_m, HART) for f in raum.flaechen])
    p = Projekt("Saal", raum=raum, quellen={"Q": Quelle((2, 4, 3))}, punkte_m={"P": (8, 4, 1)})
    assert {w.name for w in p.reflexionswege("P", ordnung=1)} == {"Q", "Hart"}


@pytest.fixture
def bilder(monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    gesammelt = []
    monkeypatch.setattr(Figure, "savefig", lambda bild, *a, **k: gesammelt.append(bild))
    return gesammelt


def test_nummern_wie_im_reflektogramm(projekt, bilder):
    angaben = dict(ordnung=2, ab_ms=5, anzahl=5)
    projekt.zeichne_reflektogramm("Seite", "r.png", **angaben)
    wege = projekt.reflexionswege("Seite", **angaben)
    liste = bilder[0].axes[0].texts[-1].get_text()
    for nr, text in beschrifte_wege(wege).items():
        assert f"{nr}  {text}".replace("\n", "\n    ") in liste
    assert len(beschrifte_wege(wege)) == 7


def test_ansicht(projekt, bilder):
    wege = projekt.reflexionswege("Seite", ordnung=1, anzahl=2)
    projekt.zeichne_ansicht("a.png", ansicht="oben", wege=wege, plaetze=["Seite"])
    achse = bilder[0].axes[0]
    texte = [t.get_text() for t in achse.texts]
    assert "Seite" in texte and "Mitte" not in texte
    # In der Draufsicht sind Bild- und Raumkoordinaten gleich: Nummer am Reflexionspunkt
    for w in wege:
        if w.nummer and w.ordnung:
            orte = [t.xy for t in achse.texts if t.get_text() == str(w.nummer)]
            assert any(np.allclose(o, w.punkte_m[1][:2]) for o in orte)
    assert sum(t.startswith("Direktschall ") for t in texte) == 2
    assert not any(t.startswith("Weg") for t in texte)
    projekt.zeichne_ansicht("a.png", von_platz="Seite", wege=wege)  # Wege enden im Auge


def test_verdeckter_weg_fehlt():
    """L-Raum: um die Ecke gibt es keinen Direktschall, aber Reflexionen."""
    grundriss = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    p = Projekt("L", raum=extrusion(grundriss, 3, HART), quellen={"Q": Quelle((9, 2, 1.5))})
    p.punkte_m["P"] = (2, 9, 1.5)
    wege = p.reflexionswege("P", ordnung=2)
    assert wege and all(w.ordnung > 0 for w in wege)
    for w in wege:  # kein Punkt des Wegs liegt ausserhalb
        punkte = np.concatenate(
            [np.linspace(a, b, 52)[1:-1] for a, b in zip(w.punkte_m, w.punkte_m[1:], strict=False)]
        )
        assert p.raum.enthaelt(punkte).all()
