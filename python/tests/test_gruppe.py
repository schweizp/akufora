# SPDX-License-Identifier: GPL-3.0-or-later
import json
import zipfile
from dataclasses import replace

import numpy as np
import pytest

from akufora import (
    Glocke,
    Gruppe,
    Hochpass,
    LineArray,
    Luft,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    energie_zeit_kurve,
    fernfeld,
    lade_projekt,
    niere,
    quader,
    schalldruck,
    terzpegel,
)
from akufora.baender import bandgrenzen, exakte_mittenfrequenzen
from akufora.geometrie import Polygon, Raum
from akufora.raytracing import _fernfeldenergie, _startrichtungen
from akufora.wege import band

KUGEL = Quelle((0, 0, 0), 90)


def werte(gruppe):
    return list(gruppe.elemente().values())


def test_gerades_array():
    a = LineArray(KUGEL, (1, 2, 9), 0.4, [0, 0, 0], azimut_grad=30)
    orte = np.array([q.position_m for q in werte(a)])
    np.testing.assert_allclose(orte, [[1, 2, z] for z in (8.8, 8.4, 8.0, 7.6)], atol=1e-9)
    assert a.unterkante_m == pytest.approx(7.4) and a.anzahl == 4
    assert list(a.elemente()) == ["1", "2", "3", "4"]
    assert {q.azimut_grad for q in werte(a)} == {30}


def test_gekruemmtes_array():
    """Gleiche Splay-Winkel: Die Kanten liegen auf einem Kreis mit Radius h / (2 sin(s/2))."""
    a = LineArray(KUGEL, (0, 0, 10), 0.3, [4] * 9, neigung_grad=2)
    np.testing.assert_allclose([q.elevation_grad for q in werte(a)], 2 - 4 * np.arange(10))
    kanten = a._kanten_m()[:, [0, 2]]
    # Kreis durch drei Punkte: |p|^2 = 2 p*m + const
    m = np.linalg.solve(
        2 * (kanten[[4, 9]] - kanten[0]), np.sum(kanten[[4, 9]] ** 2 - kanten[0] ** 2, axis=1)
    )
    radius = 0.3 / (2 * np.sin(np.radians(2)))
    np.testing.assert_allclose(np.linalg.norm(kanten - m, axis=1), radius)
    assert m[0] < 0  # Mittelpunkt hinter dem Array: Es strahlt faecherfoermig nach vorne
    # Von oben geneigt, quer gedreht: Das Array kruemmt sich unter den Aufhaengepunkt zurueck
    gedreht = werte(replace(a, azimut_grad=90))[-1].position_m
    assert gedreht[0] == pytest.approx(0) and gedreht[1] == pytest.approx(kanten[-2:, 0].mean())


def test_ansteuerung():
    element = Quelle((9, 9, 9), 90, verstaerkung_db=-1, invertiert=True, filter=[Hochpass(60)])
    a = LineArray(
        element, (0, 0, 5), 0.3, [2], verstaerkung_db=3, verzoegerung_s=0.01, invertiert=True,
        filter=Glocke(1000, 3), gain_je_element_db=[0, -2], filter_je_element=[[], [Hochpass(90)]],
    )  # fmt: skip
    oben, unten = werte(a)
    assert (oben.verstaerkung_db, unten.verstaerkung_db) == (2, 0)
    assert oben.verzoegerung_s == 0.01 and not oben.invertiert
    assert oben.filter == (Hochpass(60), Glocke(1000, 3))
    assert unten.filter == (Hochpass(60), Glocke(1000, 3), Hochpass(90))


def test_gruppe_dreht_und_verschiebt():
    g = Gruppe(
        {"vorne": Quelle((1, 0, 0.5), 90), "hinten": Quelle((0, 2, 0.5), 90, azimut_grad=180)},
        position_m=(5, 4, 0), azimut_grad=90, verzoegerung_s=0.002,
    )  # fmt: skip
    q = g.elemente()
    np.testing.assert_allclose(q["vorne"].position_m, [5, 5, 0.5], atol=1e-6)
    np.testing.assert_allclose(q["hinten"].position_m, [3, 4, 0.5], atol=1e-6)
    assert (q["vorne"].azimut_grad, q["hinten"].azimut_grad) == (90, 270)


def test_ungueltige_angaben():
    for angaben, text in (
        ({"hoehe_m": 0}, "Elementhöhe"),
        ({"position_m": (1, 2)}, "3 Koordinaten"),
        ({"gain_je_element_db": [1]}, "braucht 3"),
        ({"erlaubte_splay_grad": [0, 2, 4]}, "3 Grad lässt"),
    ):
        with pytest.raises(ValueError, match=text):
            LineArray(**{"element": KUGEL, "position_m": (0, 0, 5), "hoehe_m": 0.3,
                         "splay_grad": [2, 3], **angaben})  # fmt: skip
    with pytest.raises(ValueError, match="mindestens eine"):
        Gruppe({})
    with pytest.raises(ValueError, match="höchstens zu einem"):
        energie_zeit_kurve([KUGEL] * 2, [(1, 1, 1)], quader(3, 3, 3, Material("x", 1.0)),
                           radius_m=0.5, verbuende=[[0, 1], [1]])  # fmt: skip


def test_richtwirkung_der_strahlerzeile():
    """N Kugeln im Abstand d: |p| / (N p1) = |sin(N x) / (N sin x)|, x = pi d f / c sin(Winkel)."""
    n, d, f = 8, 0.35, 700.0
    array = LineArray(KUGEL, (0, 0, 0), d, [0] * (n - 1))
    quellen, luft = werte(array), Luft()
    winkel = np.radians([0.5, 5, 12, 20, 33, 47, 70])
    x = np.pi * d * f / luft.schallgeschwindigkeit_m_s * np.sin(winkel)
    soll = np.abs(np.sin(n * x) / (n * np.sin(x)))
    ziel = np.column_stack([np.cos(winkel), 0 * winkel, np.sin(winkel)])
    # Richtungsfunktion der Gruppe und exakte Rechnung in 5 km Entfernung
    muster = np.abs(fernfeld(quellen, luft, False).richtcharakteristik(ziel, np.array([f])))[:, 0]
    np.testing.assert_allclose(muster / n / 10 ** (90 / 20), soll, atol=1e-9)
    mitte = np.mean([q.position_m for q in quellen], axis=0)
    p = np.abs(schalldruck(quellen, mitte + 5000 * ziel, f, luft))[:, 0]
    np.testing.assert_allclose(p / np.abs(schalldruck([KUGEL], [(5000, 0, 0)], f, luft)) / n,
                               soll[None], atol=2e-3)  # fmt: skip


def test_fernfeld_als_terzmittel():
    """Wie `terzpegel` in 5 km Entfernung, gleiche Achse als Bezug."""
    quellen = werte(LineArray(KUGEL, (0, 0, 0), 0.3, [1, 2, 4], filter=[Hochpass(80)]))
    q, luft = fernfeld(quellen), Luft()
    winkel = np.radians([0, 10, 25, 50])
    lokal = np.column_stack([np.cos(winkel), 0 * winkel, np.sin(winkel)])
    muster = 20 * np.log10(np.abs(q.richtcharakteristik(lokal, exakte_mittenfrequenzen())))
    weit = terzpegel(quellen, q.position_m + 5000 * lokal @ q.drehmatrix().T, luft)
    np.testing.assert_allclose(
        (muster - muster[0])[:, 5:24], (weit - weit[0])[:, 5:24], atol=0.3
    )  # 63 Hz bis 4 kHz; Pegel in 5 km sind sonst durch die Luftdaempfung zu klein


def test_energie_zeit_kurve_summiert_direktschall_phasenrichtig():
    raum = quader(20, 12, 10, Material("schluckt", 1.0))
    a = LineArray(replace(KUGEL, richtcharakteristik=niere), (2, 6, 8), 0.35, [2, 3, 5])
    quellen, punkte = werte(a), [(8, 6, 1.5), (16, 4, 1.5)]
    angaben = {"strahlen": 100, "dauer_s": 0.2}
    k = energie_zeit_kurve(quellen, punkte, raum, verbuende=[range(4)], **angaben)
    np.testing.assert_allclose(k.terzpegel_db(), terzpegel(quellen, punkte), atol=1e-6)
    # Ohne Verbund energetisch
    einzeln = np.sum([10 ** (terzpegel([q], punkte) / 10) for q in quellen], axis=0)
    k = energie_zeit_kurve(quellen, punkte, raum, **angaben)
    np.testing.assert_allclose(k.terzpegel_db(), 10 * np.log10(einzeln), atol=1e-6)
    # Zwei Verbuende untereinander energetisch
    k = energie_zeit_kurve(quellen, punkte, raum, verbuende=[[0, 1], [2, 3]], **angaben)
    paare = sum(10 ** (terzpegel(p, punkte) / 10) for p in (quellen[:2], quellen[2:]))
    np.testing.assert_allclose(k.terzpegel_db(), 10 * np.log10(paare), atol=1e-6)


def test_reflexion_des_arrays_ist_ein_gespiegeltes_array():
    raum = quader(20, 12, 10, Material("schluckt", 1.0))
    flaechen = [
        Polygon(f.ecken_m, Material("hart", 0.0, 0.0), f.name) if f.ecken_m[:, 2].max() == 0 else f
        for f in raum.flaechen
    ]
    quellen, punkte = werte(LineArray(KUGEL, (2, 6, 6), 0.4, [0, 0, 0])), [(9, 6, 1.5)]
    k = energie_zeit_kurve(
        quellen, punkte, Raum(flaechen), strahlen=100, dauer_s=0.2, verbuende=[range(4)]
    )
    bild = [replace(q, position_m=np.multiply(q.position_m, (1, 1, -1))) for q in quellen]
    soll = 10 ** (terzpegel(quellen, punkte) / 10) + 10 ** (terzpegel(bild, punkte) / 10)
    np.testing.assert_allclose(k.terzpegel_db(), 10 * np.log10(soll), atol=1e-6)


def test_leistung_zweier_kugeln():
    """Mittel ueber alle Richtungen: 2 (1 + sin(kd) / (kd)), dicht +6 dB, weit entfernt +3 dB."""
    c, richtung = 343.0, _startrichtungen(20_000, np.random.default_rng(1))
    einzeln = _fernfeldenergie([KUGEL], richtung, c)
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    for d in (0.001, 0.3, 2.0):
        paar = [KUGEL, Quelle((0, 0, d), 90)]
        ist = (_fernfeldenergie(paar, richtung, c) / einzeln).mean(axis=0)
        f = np.linspace(unten, oben, 4001)
        soll = 2 * (1 + np.sinc(2 * f * d / c).mean(axis=0))
        np.testing.assert_allclose(ist, soll, rtol=0.01)


@pytest.fixture
def projekt():
    p = Projekt("Saal", raum=quader(20, 14, 10, Material("Putz", 0.3, 0.4)))
    p.quellen["Center"] = Quelle((2, 7, 3), 90)
    p.gruppen["PA"] = LineArray(
        Quelle((0, 0, 0), 95, richtcharakteristik=niere), (2, 3, 8), 0.35, [1, 3, 6],
        filter=[Hochpass(60)], filter_je_element=[[], [], [], [Glocke(4000, -3)]],
        gain_je_element_db=[0, 0, 0, -2], erlaubte_splay_grad=range(11),
    )  # fmt: skip
    p.gruppen["Subs"] = Gruppe({"L": Quelle((0, -2, 0.5), 95), "R": Quelle((0, 2, 0.5), 95)},
                               position_m=(1, 7, 0))  # fmt: skip
    p.punkte_m["Mitte"] = (10, 7, 1.5)
    p.publikum["Parkett"] = Publikumsflaeche(
        [(5, 2, 0), (18, 2, 0), (18, 12, 0), (5, 12, 0)], raster_m=2
    )
    return p


def test_stumm_und_solo(projekt):
    alle = ["Center", "PA 1", "PA 2", "PA 3", "PA 4", "Subs L", "Subs R"]
    assert list(projekt.aktive_quellen()) == alle
    assert projekt._verbuende() == [[1, 2, 3, 4], [5, 6]]
    projekt.schalte_stumm("PA")
    assert list(projekt.aktive_quellen()) == ["Center", "Subs L", "Subs R"]
    projekt.solo("PA", "Subs R")
    assert list(projekt.aktive_quellen()) == [*alle[1:5], "Subs R"]
    assert projekt._verbuende() == [[0, 1, 2, 3]]
    projekt.solo("PA 2")
    assert list(projekt.aktive_quellen()) == ["PA 2"] and projekt._verbuende() is None
    projekt.schalte_stumm()
    assert list(projekt.aktive_quellen()) == alle
    with pytest.raises(ValueError, match="PA 9"):
        projekt.solo("PA 9")
    projekt.quellen["PA 1"] = KUGEL
    with pytest.raises(ValueError, match="zweimal"):
        projekt.aktive_quellen()


def test_rechnen_und_aktualitaet(projekt):
    quellen = list(projekt.aktive_quellen().values())
    e = projekt.berechne("Hall", strahlen=500, dauer_s=0.4, radius_m=0.9)
    assert "verbuende" not in e.angaben  # nachrechnen mit denselben Angaben
    soll = energie_zeit_kurve(
        quellen, [(10, 7, 1.5)], projekt.raum, strahlen=500, dauer_s=0.4, radius_m=0.9,
        verbuende=[[1, 2, 3, 4], [5, 6]],
    )  # fmt: skip
    np.testing.assert_allclose(e.daten.energie_pa2, soll.energie_pa2)
    # Dieselben Quellen einzeln angelegt ergeben etwas anderes, also auch eine andere Pruefsumme
    einzeln = projekt.variante("Einzeln", quellen=projekt.alle_quellen(), gruppen={})
    assert einzeln.pruefsumme() != projekt.pruefsumme()
    projekt.gruppen["PA"] = replace(projekt.gruppen["PA"], neigung_grad=-2)
    assert not projekt.ist_aktuell("Hall")


def test_projektdatei(projekt, tmp_path):
    projekt.berechne("Direkt", "direktschall")
    projekt.schalte_stumm("Center", "PA 4")
    projekt.berechne("Teil", "direktschall")
    projekt.speichere(tmp_path / "a.akufora")
    with zipfile.ZipFile(tmp_path / "a.akufora") as archiv:
        daten = json.loads(archiv.read("projekt.json"))
    assert daten["version"] == 2 and list(daten["quellen"]) == ["Center"]
    zurueck = lade_projekt(tmp_path / "a.akufora")
    assert zurueck.stumm == {"Center", "PA 4"} and list(zurueck.gruppen) == ["PA", "Subs"]
    alt, neu = projekt.gruppen["PA"], zurueck.gruppen["PA"]
    for feld in set(vars(alt)) - {"element"}:
        assert getattr(alt, feld) == getattr(neu, feld), feld
    assert zurueck.ist_aktuell("Teil") and not zurueck.ist_aktuell("Direkt")
    zurueck.schalte_stumm()
    assert zurueck.ist_aktuell("Direkt")


def test_auswahl_nach_gruppe(projekt):
    zeit = projekt.ankunftszeiten_ms(flaeche="Parkett", quellen="PA")
    namen = [f"PA {i}" for i in range(1, 5)]
    einzeln = projekt.ankunftszeiten_ms(flaeche="Parkett", quellen=namen)
    np.testing.assert_array_equal(zeit, einzeln)
    assert projekt._kurznamen(None) == "Center, PA, Subs"


def test_zeichnen(projekt, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure
    from matplotlib.text import Text

    texte = []
    sichere = Figure.savefig

    def merke(self, *a, **k):
        texte[:] = [t.get_text() for t in self.findobj(Text)]
        sichere(self, *a, **k)

    monkeypatch.setattr(Figure, "savefig", merke)
    projekt.berechne("Direkt", "direktschall", flaeche="Parkett")
    for zeichne in (
        lambda: projekt.zeichne_karte("Direkt", tmp_path / "k.png"),
        lambda: projekt.zeichne_ansicht(tmp_path / "a.png", "Direkt", ziellinien=True),
    ):
        zeichne()
        assert [texte.count(n) for n in ("Center", "PA", "Subs", "PA 1")] == [1, 1, 1, 0]
        assert {"1", "2", "3"} <= set(texte) and "4" not in texte  # je Gruppe eine Nummer
    projekt.zeichne_polar("PA", tmp_path / "p.png")
    projekt.zeichne_ballon("PA", tmp_path / "b.png", baender_hz=[band_hz := 500])
    assert band(band_hz) == 14
    projekt.exportiere_gltf(tmp_path / "g.glb", "Direkt")
    inhalt = (tmp_path / "g.glb").read_bytes()
    assert inhalt.count(b'"PA 1"') >= 1


def test_report(projekt, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from akufora import report

    texte = []
    fertige = report._Seiten.fertige

    def merke(self):
        bilder = fertige(self)
        texte.extend(t.get_text() for b in bilder for t in b.texts)
        return bilder

    monkeypatch.setattr(report._Seiten, "fertige", merke)
    projekt.schalte_stumm("PA 4", "Subs")
    projekt.berechne("Direkt", "direktschall")
    projekt.erstelle_report(tmp_path / "r.pdf", sprache="en")
    zusammen = " ".join(texte)
    for text in ("Line array", "PA (muted: 4)", "1 / 3 / 6", "4 × ", "Gain per element", "Center",
                 "Subs L"):  # fmt: skip
        assert text in zusammen, text
    assert "PA 1" not in zusammen
