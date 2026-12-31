# SPDX-License-Identifier: GPL-3.0-or-later
import json
import zipfile
from dataclasses import replace

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from akufora import (
    Luft,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    energie_zeit_kurve,
    flaechenstatistik,
    kennwerte,
    lade_projekt,
    niere,
    quader,
    summenpegel,
    terzpegel,
    zeichne_karte,
)
from akufora.karte import _grenzen

PARKETT = [(2, 1, 0), (12, 1, 0), (12, 7, 0), (2, 7, 0)]
WINKEL = [(0, 0, 0), (6, 0, 0), (6, 2, 0), (2, 2, 0), (2, 5, 0), (0, 5, 0)]  # L-Form, 18 m2


def zellflaechen(flaeche):
    a, b = (flaeche.zellen_m[:, i] - flaeche.zellen_m[:, 0] for i in (1, 3))
    return np.linalg.norm(np.cross(a, b), axis=1)


@pytest.mark.parametrize("ecken", [PARKETT, PARKETT[::-1]])
def test_rechteck(ecken):
    f = Publikumsflaeche(ecken)
    assert len(f.punkte_m) == 60 and f.flaeche_m2 == pytest.approx(60)
    np.testing.assert_allclose(f.punkte_m[:, 2], 1.2)
    soll = {(x + 0.5, y + 0.5) for x in range(2, 12) for y in range(1, 7)}
    assert {tuple(p) for p in f.punkte_m[:, :2].round(6)} == soll
    np.testing.assert_allclose(f.zellen_m.mean(axis=1), f.punkte_m - [0, 0, 1.2], atol=1e-9)
    # Raster geht nicht auf: Zellen werden kleiner, nie groesser
    f = Publikumsflaeche(ecken, hoehe_m=1.7, raster_m=0.7)
    assert len(f.punkte_m) == 15 * 9
    np.testing.assert_allclose(f.punkte_m[:, 2], 1.7)
    np.testing.assert_allclose(zellflaechen(f), 60 / 135)


def test_konkav():
    f = Publikumsflaeche(WINKEL, raster_m=0.5)
    assert zellflaechen(f).sum() == pytest.approx(18) and f.flaeche_m2 == pytest.approx(18)
    assert not np.any((f.punkte_m[:, 0] > 2) & (f.punkte_m[:, 1] > 2))


def test_ansteigende_gedrehte_tribuene():
    eben = Publikumsflaeche(WINKEL, raster_m=0.5)
    drehung = Rotation.from_euler("xz", [25, 40], degrees=True)
    schraeg = Publikumsflaeche(drehung.apply(WINKEL) + [3, 2, 1], raster_m=0.5)
    # Das Raster dreht sich mit, die Ohrhoehe bleibt senkrecht
    boden = eben.punkte_m - [0, 0, 1.2]
    np.testing.assert_allclose(schraeg.punkte_m, drehung.apply(boden) + [3, 2, 2.2], atol=1e-9)
    assert zellflaechen(schraeg).sum() == pytest.approx(18)


def test_raster_mittelt_ueber_die_flaeche():
    # Mittel des Schalldruckquadrats 1/r^2 einer Kugelquelle, Hoehe h ueber der Kreismitte:
    # ln(1 + R^2/h^2) / R^2
    winkel = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    kreis = np.column_stack([8 * np.cos(winkel), 8 * np.sin(winkel), np.zeros(180)])
    f = Publikumsflaeche(kreis, raster_m=0.25)
    quelle = Quelle((0, 0, 1.2 + 3), 94)
    pegel = terzpegel([quelle], f.punkte_m, Luft())[:, 17]
    ist = 10 * np.log10(np.mean(10 ** (pegel / 10)))
    soll = 94 + 10 * np.log10(np.log(1 + 64 / 9) / 64)
    assert ist == pytest.approx(soll, abs=0.06)  # Luftdaempfung bei 1 kHz: bis 0,04 dB


def test_ungueltige_flaechen():
    for ecken, angaben, meldung in (
        ([(0, 0, 0), (5, 0, 0), (5, 0, 5), (0, 0, 5)], {}, "steiler"),
        ([(0, 0, 0), (5, 0, 0), (5, 5, 1), (0, 5, 0)], {}, "nicht eben"),
        (PARKETT, {"raster_m": 0}, "Rasterweite"),
        (PARKETT, {"raster_m": np.nan}, "Rasterweite"),
        (PARKETT, {"hoehe_m": -1}, "Rasterweite"),
        ([(0, 0, 0), (6, 0, 0), (6, 0.1, 0), (0.1, 0.1, 0), (0.1, 5, 0), (0, 5, 0)],
         {"raster_m": 6}, "zu grob"),
    ):  # fmt: skip
        with pytest.raises(ValueError, match=meldung):
            Publikumsflaeche(ecken, **angaben)


def test_statistik():
    s = flaechenstatistik([90, 92, 94, 96], ziel=(92, 94))
    assert (s.minimum, s.maximum, s.mittel, s.anteil_im_ziel) == (90, 96, 93, 0.5)
    assert s.standardabweichung == pytest.approx(np.sqrt(5)) and s.ohne_wert == 0
    s = flaechenstatistik([90, 92, np.nan, -np.inf], ziel=(80, 100))
    assert (s.mittel, s.anteil_im_ziel, s.ohne_wert) == (91, 0.5, 2)
    assert flaechenstatistik([1.0]).anteil_im_ziel is None
    for werte in ([], [np.nan], [[1.0, 2.0]]):
        with pytest.raises(ValueError):
            flaechenstatistik(werte)


def test_stufen():
    np.testing.assert_allclose(_grenzen(np.array([91.0, 95.9]), 3), [90, 93, 96])
    np.testing.assert_allclose(_grenzen(np.array([90.0, 96.0]), 3), [90, 93, 96, 99])
    np.testing.assert_allclose(_grenzen(np.array([20.0, 95.0]), 3), np.arange(36, 97, 3))
    np.testing.assert_allclose(
        _grenzen(np.array([20.0, 95.0]), 3, stufenzahl=8), np.arange(72, 97, 3)
    )
    # Eine einzelne Ausloeschung: nur eine Stufe unter den uebrigen Werten
    werte = np.append(np.linspace(90, 95, 200), 20)
    np.testing.assert_allclose(_grenzen(werte, 3), [87, 90, 93, 96])
    np.testing.assert_allclose(_grenzen(np.array([5.0, 5.0]), 3), [3, 6])


def test_karte(tmp_path):
    bildlesen = pytest.importorskip("matplotlib.image").imread
    f = Publikumsflaeche(PARKETT)
    x = f.punkte_m[:, 0]
    werte = np.where(x < 7, 80.0, 90.0)
    werte[0], werte[1] = np.nan, -np.inf
    zeichne_karte(f, werte, tmp_path / "k.png", "Test", grenzen=[78, 84, 90, 96], farbskala="blau")
    bild = (bildlesen(tmp_path / "k.png")[:, :, :3] * 255).round().astype(int).reshape(-1, 3)

    def anteil(farbe):
        soll = [int(farbe[i : i + 2], 16) for i in (1, 3, 5)]
        return np.count_nonzero(np.abs(bild - soll).max(axis=1) <= 1)

    # Vier Farben: unter der Skala, 78 bis 84, 84 bis 90 (nur Legende), 90 bis 96
    hell, dunkel = anteil("#cce3fd"), anteil("#0e3d7e")
    assert dunkel > 10 * hell > 0
    assert 0.2 < anteil("#d9d9d9") / hell < 1  # je ein Platz, der graue mit Kreuzen

    zeichne_karte(f, np.full(60, -3.0), tmp_path / "k.svg", "C80", stufe=0.5, einheit="")
    assert (tmp_path / "k.svg").read_text(encoding="utf-8").startswith("<?xml")
    for werte, angaben in (
        (np.zeros(59), {}),
        (np.zeros((60, 28)), {}),
        (np.zeros(60), {"stufe": 0}),
        (np.zeros(60), {"grenzen": [3, 2]}),
    ):
        with pytest.raises(ValueError):
            zeichne_karte(f, werte, tmp_path / "x.png", "Test", **angaben)
    assert not (tmp_path / "x.png").exists()


def saal():
    raum = quader(14, 8, 6, Material("Putz", 0.2, 0.2))
    quellen = {
        "L": Quelle((1, 2, 4), 100, elevation_grad=-15, richtcharakteristik=niere),
        "R": Quelle((1, 6, 4), 100, elevation_grad=-15, richtcharakteristik=niere),
    }
    parkett = Publikumsflaeche(PARKETT)
    return Projekt("Saal", raum, quellen, {"Pult": (7, 4, 1.2)}, publikum={"Parkett": parkett})


def test_projekt(tmp_path):
    projekt, parkett = saal(), Publikumsflaeche(PARKETT)
    quellen = list(projekt.quellen.values())
    direkt = projekt.berechne("Direkt", "direktschall", "Parkett")
    np.testing.assert_array_equal(direkt.daten.pegel_db, terzpegel(quellen, parkett.punkte_m))
    assert (direkt.flaeche, direkt.punkte) == ("Parkett", ())
    projekt.berechne("Pult", "direktschall")
    projekt.berechne("Frueh", "reflexionen", "Parkett", ordnung=1)
    kurz = dict(strahlen=300, radius_m=0.4, dauer_s=0.3)
    kurve = projekt.berechne("Hall", flaeche="Parkett", **kurz).daten
    soll = energie_zeit_kurve(quellen, parkett.punkte_m, projekt.raum, **kurz)
    np.testing.assert_array_equal(kurve.energie_pa2, soll.energie_pa2)
    # Reflexionen kommen im Mittel dazu
    alle = [
        summenpegel(projekt.ergebnisse[n].daten.terzpegel_db()).mean() for n in projekt.ergebnisse
    ]
    assert alle[0] < alle[2] < alle[3]

    projekt.speichere(tmp_path / "s.akufora")
    zurueck = lade_projekt(tmp_path / "s.akufora")
    np.testing.assert_array_equal(zurueck.publikum["Parkett"].punkte_m, parkett.punkte_m)
    for name, e in zurueck.ergebnisse.items():
        assert zurueck.ist_aktuell(name)
        assert e.flaeche == projekt.ergebnisse[name].flaeche
    np.testing.assert_allclose(
        zurueck.ergebnisse["Direkt"].daten.pegel_db, direkt.daten.pegel_db, rtol=1e-6
    )

    # Nur Ergebnisse zu den geaenderten Plaetzen veralten
    feiner = replace(zurueck, publikum={"Parkett": Publikumsflaeche(PARKETT, raster_m=0.5)})
    assert feiner.ist_aktuell("Direkt") and feiner.ist_aktuell("Pult")  # im alten Raster
    stehend = replace(zurueck, publikum={"Parkett": replace(parkett, hoehe_m=1.7)})
    assert not stehend.ist_aktuell("Direkt") and stehend.ist_aktuell("Pult")
    ohne = replace(zurueck, publikum={})
    assert not ohne.ist_aktuell("Direkt") and ohne.ist_aktuell("Pult")
    verschoben = replace(zurueck, punkte_m={"Pult": (8, 4, 1.2)})
    assert verschoben.ist_aktuell("Direkt") and not verschoben.ist_aktuell("Pult")

    pytest.importorskip("matplotlib")
    zurueck.zeichne_karte("Direkt", tmp_path / "d.png")
    c80 = kennwerte(zurueck.ergebnisse["Hall"].daten).c80_db[:, 17]
    zurueck.zeichne_karte("Hall", tmp_path / "c.png", c80, "C80, 1 kHz", stufe=1)
    assert (tmp_path / "d.png").exists() and (tmp_path / "c.png").exists()
    with pytest.raises(ValueError, match="nicht für eine Publikumsfläche"):
        zurueck.zeichne_karte("Pult", tmp_path / "x.png")
    with pytest.raises(ValueError, match="veraltet"):
        stehend.zeichne_karte("Direkt", tmp_path / "x.png")
    feiner.zeichne_karte("Direkt", tmp_path / "x.png")
    with pytest.raises(ValueError, match="gibt es nicht"):
        projekt.berechne("A", "direktschall", "Rang")


def test_direktschall_ohne_raum():
    projekt = replace(saal(), raum=None)
    assert np.isfinite(projekt.berechne("D", "direktschall", "Parkett").daten.pegel_db).all()
    with pytest.raises(ValueError, match="braucht einen Raum"):
        projekt.berechne("F", "reflexionen", "Parkett")


def test_datei_ohne_publikum(tmp_path):
    # Erste Fassung des Formats: ohne Publikumsflaechen und ohne flaeche im Ergebnis
    projekt = replace(saal(), publikum={})
    projekt.berechne("Pult", "direktschall")
    projekt.speichere(tmp_path / "neu.akufora")
    with (
        zipfile.ZipFile(tmp_path / "neu.akufora") as neu,
        zipfile.ZipFile(tmp_path / "alt.akufora", "w") as alt,
    ):
        daten = json.loads(neu.read("projekt.json"))
        del daten["publikum"], daten["ergebnisse"]["Pult"]["flaeche"]
        alt.writestr("projekt.json", json.dumps(daten))
        alt.writestr("ergebnisse.h5", neu.read("ergebnisse.h5"))
    zurueck = lade_projekt(tmp_path / "alt.akufora")
    assert zurueck.publikum == {} and zurueck.ist_aktuell("Pult")
