# SPDX-License-Identifier: GPL-3.0-or-later
import json
import zipfile

import numpy as np
import pytest

from akufora import (
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    extrusion,
    lade_projekt,
    quader,
    schalldruck_wellen,
    terzpegel,
    terzpegel_wellen,
    wellenantwort,
    wellenfeld,
    zeichne_karte,
)
from akufora.fdtd import _Wellenrechnung
from akufora.geometrie import Polygon, Raum
from akufora.karte import _grenzen
from akufora.texte import textsprache

PUTZ = Material("Putz", 0.1)
C = 343.2


def giebelraum():
    """Prisma laengs y: 10 m breit, Waende 3 m, First 6 m hoch, 8 m lang."""
    stirn = np.array([(0, 0, 0), (10, 0, 0), (10, 0, 3), (5, 0, 6), (0, 0, 3)], dtype=float)
    hinten = stirn + [0, 8, 0]
    flaechen = [Polygon(stirn[::-1], PUTZ), Polygon(hinten, PUTZ)]
    for i in range(5):
        j = (i + 1) % 5
        flaechen.append(Polygon([stirn[i], stirn[j], hinten[j], hinten[i]], PUTZ))
    return Raum(flaechen)


def test_raum_enthaelt_punkte():
    raum = giebelraum()
    assert raum.pruefe() == []
    punkte = np.random.default_rng(1).uniform((-1, -1, -1), (11, 9, 7), (4000, 3))
    x, y, z = punkte.T
    soll = (x > 0) & (x < 10) & (y > 0) & (y < 8) & (z > 0) & (z < 6 - 0.6 * np.abs(x - 5))
    np.testing.assert_array_equal(raum.enthaelt(punkte), soll)
    # Unter dem First und ueber der Diagonale liegen gemeinsame Kanten zweier Flaechen
    assert raum.enthaelt(np.array([(5, 4, 2), (5, 4, 5.9)])).all()
    assert not raum.enthaelt(np.array([(5, 4, 6.1), (5, 4, -0.1)])).any()


def test_waagrechter_schnitt():
    s = Schnittebene(1.2, raster_m=0.5).raster(quader(6, 4, 3, PUTZ))
    assert s.punkte_m.shape == (96, 3) and s.zellen_m.shape == (96, 4, 3)
    assert np.all(s.punkte_m[:, 2] == 1.2) and np.all(s.zellen_m[..., 2] == 1.2)
    np.testing.assert_allclose(s.zellen_m.mean(axis=1), s.punkte_m)
    assert s.achsennamen == ("x in m", "y in m")
    # Umfang des Schnitts = Umfang des Grundrisses, Lage = Grundriss
    assert np.linalg.norm(s.kanten_m[:, 1] - s.kanten_m[:, 0], axis=1).sum() == pytest.approx(20)
    np.testing.assert_allclose(s.lage_m((2, 3, 1)), (2, 3))

    # Ueber den Seitenwaenden wird der Giebelraum schmaler: bei z = 4,5 von x = 2,5 bis 7,5
    s = Schnittebene(4.5).raster(giebelraum())
    assert s.zellen_m[..., 0].min() == pytest.approx(2.5)
    assert s.zellen_m[..., 0].max() == pytest.approx(7.5)


def test_senkrechter_schnitt():
    raum = giebelraum()
    # Quer: Flaeche des Giebels 10 * 3 + 10 * 3 / 2 = 45 m2
    s = Schnittebene(von_m=(8, 3), bis_m=(2, 3), raster_m=0.05).raster(raum)
    zelle = np.linalg.norm(np.cross(*(s.zellen_m[0, [1, 3]] - s.zellen_m[0, 0])))
    assert len(s.punkte_m) * zelle == pytest.approx(45, rel=0.005)
    assert np.all(s.punkte_m[:, 1] == 3)
    # Laengs einer Achse: Raumkoordinate, steigt nach rechts trotz von > bis
    assert s.achsennamen == ("x in m", "z in m")
    np.testing.assert_allclose(s.lage_m((2, 7, 1)), (2, 1))
    assert s.abstand_m((2, 7, 1)) == pytest.approx(4)

    # Schraeg im Grundriss: Strecke ab dem ersten Punkt
    s = Schnittebene(von_m=(1, 1), bis_m=(4, 5)).raster(quader(10, 8, 3, PUTZ))
    np.testing.assert_allclose(s.lage_m((4, 5, 2)), (5, 2))
    assert s.achsennamen[0] == "Strecke ab (1 m; 1 m) in m"
    np.testing.assert_allclose(s.punkte_m[:, 1] - 1, (s.punkte_m[:, 0] - 1) * 4 / 3)
    lage = s.lage_m(s.kanten_m)
    # Von (0,25; 0) bis (6,25; 8): 10 m lang, Umfang des Schnitts 26 m
    np.testing.assert_allclose(np.ptp(lage.reshape(-1, 2), axis=0), (10, 3))
    assert np.linalg.norm(lage[:, 1] - lage[:, 0], axis=1).sum() == pytest.approx(26)


def test_schnitt_durch_konkaven_raum():
    # U-Form: Schnitt durch beide Schenkel, dazwischen liegt kein Raum
    u = [(0, 0), (9, 0), (9, 6), (6, 6), (6, 2), (3, 2), (3, 6), (0, 6)]
    raum = extrusion(u, 3, PUTZ)
    s = Schnittebene(von_m=(0, 4), bis_m=(1, 4), raster_m=0.5).raster(raum)
    x = s.punkte_m[:, 0]
    assert len(x) == 2 * 6 * 6 and not np.any((x > 3) & (x < 6))
    # Boden und Decke zerfallen in je zwei Strecken: 4 * 3 m, dazu 4 Waende zu 3 m
    strecken = np.linalg.norm(s.kanten_m[:, 1] - s.kanten_m[:, 0], axis=1)
    np.testing.assert_allclose(strecken, 3)
    assert len(strecken) == 8


def test_ungueltige_ebenen():
    for angaben in (
        {},
        {"hoehe_m": 1, "von_m": (0, 0), "bis_m": (1, 0)},
        {"von_m": (0, 0)},
        {"hoehe_m": 1, "bis_m": (0, 0)},
        {"von_m": (1, 1), "bis_m": (1, 1)},
        {"von_m": (1, 1, 1), "bis_m": (2, 1, 1)},
        {"hoehe_m": 1, "raster_m": 0},
    ):
        with pytest.raises(ValueError):
            Schnittebene(**angaben)
    for hoehe in (-1, 0, 3, 4):
        with pytest.raises(ValueError, match="im Raum"):
            Schnittebene(hoehe).raster(quader(6, 4, 3, PUTZ))


def test_sparsames_speichern_aendert_nichts():
    raum = quader(5, 4, 3, Material("Vorhang", 0.4))
    punkte = [(4, 3, 1), (1, 3, 2), (2.2, 0.4, 0.3)]
    f = np.linspace(20, 280, 120)
    voll = wellenantwort((1, 1, 1), punkte, raum, dauer_s=0.4)
    rechnung = _Wellenrechnung(raum, punkte, 0.4, abtastrate_hz=1000)
    knapp = rechnung.antwort((1, 1, 1))
    assert knapp.druck.shape[1] < voll.druck.shape[1] / 3
    soll = voll.uebertragung(f)
    np.testing.assert_allclose(knapp.uebertragung(f), soll, atol=1e-4 * np.abs(soll).max())
    # Gitter und Punkte gelten fuer weitere Quellen; jede Rechnung beginnt in Ruhe
    rechnung.antwort((4, 1, 2))
    np.testing.assert_array_equal(rechnung.antwort((1, 1, 1)).druck, knapp.druck)


def test_raummode_im_schnitt():
    # Erste Mode laengs x, angeregt aus der Ecke: |cos(pi * x / L)|, Knoten in der Raummitte
    raum = quader(6, 4, 3, Material("Beton", 0.02))
    s = Schnittebene(von_m=(0, 1), bis_m=(6, 1), raster_m=0.3).raster(raum)
    f = C / 12
    feld = wellenfeld([Quelle((0.1, 0.1, 0.1), 94)], s.punkte_m, raum, [f], f_max_hz=80, dauer_s=5)
    assert feld.einzelpegel_db.shape == (len(s.punkte_m), 1)
    x, pegel = s.punkte_m[:, 0], feld.einzelpegel_db[:, 0]
    abseits = np.abs(x - 3) > 0.7
    form = 20 * np.log10(np.abs(np.cos(np.pi * x / 6)))
    abweichung = (pegel - form)[abseits]
    assert np.abs(abweichung - abweichung.mean()).max() < 1
    assert pegel[np.abs(x - 3) < 0.2].max() < pegel.max() - 15
    # Bis 80 Hz sind es 7 Terzen, darueber gibt es keine Werte
    assert np.isfinite(feld.pegel_db[:, :7]).all() and np.isnan(feld.pegel_db[:, 7:]).all()
    summe = 10 * np.log10(np.sum(10 ** (feld.pegel_db[:, :7] / 10), axis=1))
    np.testing.assert_allclose(feld.basspegel_db(), summe)


def test_ausloeschung_zwischen_subwoofern():
    # Zwei gegenphasige Subs: Auf der Symmetrieebene bleibt nichts uebrig, gleichphasig 6 dB mehr
    raum = quader(6, 5, 3, Material("Vorhang", 0.5))
    s = Schnittebene(von_m=(0, 2.5), bis_m=(6, 2.5), raster_m=0.5).raster(raum)
    links, rechts = (Quelle((1, y, 0.5), 100) for y in (1, 4))
    gegen = Quelle((1, 4, 0.5), 100, invertiert=True)
    angaben = dict(f_max_hz=100, dauer_s=0.3)
    einer = terzpegel_wellen([links], s.punkte_m, raum, **angaben)[:, :8]
    beide = terzpegel_wellen([links, rechts], s.punkte_m, raum, **angaben)[:, :8]
    np.testing.assert_allclose(beide - einer, 20 * np.log10(2), atol=0.01)
    weg = terzpegel_wellen([links, gegen], s.punkte_m, raum, **angaben)[:, :8]
    assert np.max(weg - einer) < -80


def test_punkte_ausserhalb():
    raum = quader(5, 4, 3, PUTZ)
    punkte, quelle = [(4, 3, 1), (9, 9, 9)], [Quelle((1, 1, 1))]
    angaben = dict(f_max_hz=60, dauer_s=0.2)
    feld = wellenfeld(quelle, punkte, raum, [40, 50], **angaben)
    assert np.isfinite(feld.einzelpegel_db[0]).all() and np.isnan(feld.einzelpegel_db[1]).all()
    assert np.isnan(feld.pegel_db[1]).all() and np.isnan(feld.basspegel_db()[1])
    p = schalldruck_wellen(quelle, punkte[:1], [40, 50], raum, **angaben)
    np.testing.assert_allclose(feld.einzelpegel_db[0], 20 * np.log10(np.abs(p[0]) / 20e-6))
    with pytest.raises(ValueError, match="liegt nicht im Raum"):
        terzpegel_wellen(quelle, punkte, raum, **angaben)
    with pytest.raises(ValueError, match="Kein Punkt"):
        wellenfeld(quelle, punkte[1:], raum, **angaben)


def test_projekt_mit_schnitt(tmp_path):
    projekt = Projekt(
        "Probe",
        quader(6, 4, 3, Material("Vorhang", 0.4)),
        {"Sub L": Quelle((0.6, 1, 0.4), 105), "Sub R": Quelle((0.6, 3, 0.4), 105)},
        publikum={"Parkett": Publikumsflaeche([(2, 1, 0), (5, 1, 0), (5, 3, 0), (2, 3, 0)])},
        schnitte={
            "Ohrhöhe": Schnittebene(1.2, raster_m=0.5),
            "Mitte": Schnittebene(von_m=(0, 2), bis_m=(6, 2), raster_m=0.5),
        },
    )
    angaben = dict(f_max_hz=80, dauer_s=0.3)
    ohne = projekt.pruefsumme()
    bass = projekt.berechne(
        "Bass", "wellen", schnitt="Mitte", frequenz_hz=np.array([28.6]), **angaben
    )
    assert bass.schnitt == "Mitte" and bass.flaeche == "" and bass.punkte == ()
    direkt = projekt.berechne("Direkt", "direktschall", schnitt="Ohrhöhe")
    s = projekt.schnitte["Ohrhöhe"].raster(projekt.raum)
    soll = terzpegel(list(projekt.quellen.values()), s.punkte_m)
    np.testing.assert_array_equal(direkt.daten.pegel_db, soll)
    projekt.berechne("Platz", "wellen", flaeche="Parkett", **angaben)

    projekt.speichere(tmp_path / "p.akufora")
    zurueck = lade_projekt(tmp_path / "p.akufora")
    assert zurueck.schnitte == projekt.schnitte
    neu = zurueck.ergebnisse
    assert all(zurueck.ist_aktuell(n) for n in ("Bass", "Direkt", "Platz"))
    np.testing.assert_allclose(neu["Bass"].daten.pegel_db, bass.daten.pegel_db, rtol=1e-6)
    np.testing.assert_allclose(
        neu["Bass"].daten.einzelpegel_db, bass.daten.einzelpegel_db, rtol=1e-6
    )
    assert neu["Bass"].daten.frequenz_hz.tolist() == [28.6]
    assert neu["Platz"].daten.einzelpegel_db.shape == (6, 0)
    e = neu["Bass"]
    wieder = zurueck.berechne("Bass", e.verfahren, schnitt=e.schnitt, **e.angaben)
    np.testing.assert_array_equal(wieder.daten.pegel_db, bass.daten.pegel_db)

    # Andere Ebene: nur deren Ergebnis veraltet; einzelne Hoerplaetze betrifft es nicht
    zurueck.schnitte["Mitte"] = Schnittebene(von_m=(0, 1), bis_m=(6, 1), raster_m=0.5)
    assert not zurueck.ist_aktuell("Bass") and zurueck.ist_aktuell("Direkt")
    assert zurueck.pruefsumme() == ohne
    del zurueck.schnitte["Mitte"]
    assert not zurueck.ist_aktuell("Bass")
    with pytest.raises(ValueError, match="'Mitte' gibt es nicht"):
        zurueck.berechne("x", "wellen", schnitt="Mitte")
    with pytest.raises(ValueError, match="nicht beides"):
        zurueck.berechne("x", "wellen", schnitt="Ohrhöhe", flaeche="Parkett")
    zurueck.raum = None
    with pytest.raises(ValueError, match="brauchen einen Raum"):
        zurueck.berechne("x", "direktschall", schnitt="Ohrhöhe")


def test_karte_im_schnitt(tmp_path):
    matplotlib = pytest.importorskip("matplotlib")
    projekt = Projekt(
        "Giebel",
        giebelraum(),
        {"Nah": Quelle((5, 4, 2), 100), "Fern": Quelle((3, 1, 2), 100)},
        schnitte={"Quer": Schnittebene(von_m=(0, 4), bis_m=(9, 4))},
    )
    leiser = projekt.variante("Leiser")
    leiser.quellen = {"Nah": Quelle((5, 4, 2), 97), "Fern": Quelle((3, 1, 2), 97)}
    for p in (projekt, leiser):
        p.berechne("Direkt", "direktschall", schnitt="Quer")
    with matplotlib.rc_context({"svg.fonttype": "none"}):
        projekt.zeichne_karte("Direkt", tmp_path / "s.svg", isolinien=True)
        text = (tmp_path / "s.svg").read_text(encoding="utf-8")
        for teil in ("z in m", "x in m", "Quer: Direkt, Summenpegel dB(A), 20 Hz bis 10 kHz"):
            assert teil in text
        assert "Nah" in text and "Nah, Fern" not in text
        # Hintereinander liegende Quellen: jede behaelt ihre Nummer
        paar = {"L": Quelle((3, 1, 2)), "R": Quelle((3, 7, 2))}
        s = projekt.schnitte["Quer"].raster(projekt.raum)
        zeichne_karte(s, s.punkte_m[:, 2], tmp_path / "p.svg", "Test", quellen=paar)
        text = (tmp_path / "p.svg").read_text(encoding="utf-8")
        assert all(f">{t}</text>" in text for t in ("1", "2", "L", "R"))
        leiser.zeichne_differenz("Direkt", projekt, tmp_path / "d.svg")
        text = (tmp_path / "d.svg").read_text(encoding="utf-8")
        assert "Mittel −3,0 dB; Bereich −3,0 bis −3,0 dB" in text
    # Fehlende Punkte stoeren weder Karte noch Isolinien
    s = projekt.schnitte["Quer"].raster(projekt.raum)
    werte = np.linspace(80, 90, len(s.punkte_m))
    werte[::7] = np.nan
    zeichne_karte(s, werte, tmp_path / "n.png", "Test", isolinien=True, stufenlos=True)
    # Skala endet am uebergebenen hoechsten Wert, nicht bei einzelnen Spitzen
    werte = np.append(np.linspace(70, 90, 99), 120)
    np.testing.assert_allclose(_grenzen(werte, 3, 90)[[0, -1]], [69, 93])


def test_raster_wird_wiederverwendet():
    raum = quader(6, 4, 3, PUTZ)
    raster = Schnittebene(hoehe_m=1.0).raster(raum)
    assert Schnittebene(hoehe_m=1.0).raster(raum) is raster
    assert Schnittebene(hoehe_m=1.0).raster(quader(6, 4, 3, PUTZ)) is not raster
    with pytest.raises(ValueError):  # gemeinsam genutzt, deshalb schreibgeschuetzt
        raster.punkte_m[0] = 0
    schraeg = Schnittebene(von_m=(0.5, 0), bis_m=(6, 4))
    assert schraeg.raster(raum).achsennamen[0] == "Strecke ab (0,5 m; 0 m) in m"
    with textsprache("en"):
        assert "0.5 m" in schraeg.raster(raum).achsennamen[0]


def test_abstand_zu_waenden_und_einbauten():
    """Quader 10 x 8 x 4 m mit einem Podest: kein Platz naeher als verlangt, keiner fehlt."""
    from akufora.baukasten import Saal, rechteck

    pytest.importorskip("manifold3d")
    stoff = Material("w", 0.1)
    saal = Saal(rechteck(0, 0, 10, 8), 4, stoff, stoff, stoff)
    saal.buehne(rechteck(0, 0, 3, 8), 1.0, stoff, "Podest")
    raum = saal.raum()
    laengs = Schnittebene(von_m=(0, 4), bis_m=(1, 4), raster_m=0.1, abstand_m=0.3)
    punkte = laengs.raster(raum).punkte_m
    abstand = np.min([f.entfernung_m(punkte) for f in raum.flaechen], axis=0)
    assert abstand.min() >= 0.3 - 1e-9 and abstand.min() < 0.36
    # Flaeche des L: (10 - 0,6) x (4 - 0,6) ohne die Ecke am Podest
    x, z = punkte[:, 0], punkte[:, 2]
    ecke = (x < 3.3) & (z < 1.3)
    assert len(punkte) * 0.01 == pytest.approx(9.4 * 3.4 - 3 * 1, rel=0.02)
    assert (np.hypot(x[ecke] - 3, z[ecke] - 1) >= 0.3 - 1e-9).all()
    with pytest.raises(ValueError, match="0,2 m Abstand|0.2 m Abstand"):
        Schnittebene(hoehe_m=0.1, abstand_m=0.2).raster(raum)
    with pytest.raises(ValueError, match="negativ"):
        Schnittebene(hoehe_m=1, abstand_m=-1)


def test_abstand_in_der_projektdatei(tmp_path):
    """Ohne Abstand bleibt die Datei, wie sie war, auch fuer fruehere Versionen lesbar."""
    raum = quader(10, 8, 4, [Material("w", 0.1)] * 6)
    p = Projekt("P", raum=raum, schnitte={"S": Schnittebene(hoehe_m=1)})
    pfad = tmp_path / "p.akufora"

    def kopf():
        p.speichere(pfad)
        with zipfile.ZipFile(pfad) as archiv:
            return json.loads(archiv.read("projekt.json"))

    daten = kopf()
    assert daten["version"] == 1 and daten["schnitte"]["S"] == {"hoehe_m": 1, "raster_m": 0.25}
    p.schnitte["S"] = Schnittebene(hoehe_m=1, abstand_m=0.2)
    assert kopf()["version"] == 6 and lade_projekt(pfad).schnitte == p.schnitte
