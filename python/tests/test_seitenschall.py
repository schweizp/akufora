# SPDX-License-Identifier: GPL-3.0-or-later
"""Seitenschallgrad LF: einzelne Reflexionen von Hand, diffuses Feld, Spiegelquellen."""

import csv

import numpy as np
import pytest

from raumakustik import (
    Luft,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    energie_zeit_kurve,
    lade_projekt,
    quader,
    seitenschallgrad,
)
from raumakustik.raytracing import EnergieZeitKurve

HART, OFFEN = Material("hart", 0.2), Material("offen", 1.0)
TERZ = 10  # 200 Hz, Luftdaempfung unbedeutend
WAENDE = {"seite": 0, "hinten": 1, "decke": 5}  # Flaechen von quader


def eine_wand(welche, quelle, platz, blick=None, **angaben):
    """LF mit nur einer reflektierenden Flaeche."""
    material = [HART if i == WAENDE[welche] else OFFEN for i in range(6)]
    kurve = energie_zeit_kurve(
        [Quelle(quelle)], [platz], quader(30, 12, 10, material), strahlen=200, radius_m=0.5,
        dauer_s=0.3, blick_m=blick or quelle, baender=[TERZ],
    )  # fmt: skip
    return seitenschallgrad(kurve)[0, TERZ]


def test_eine_seitliche_reflexion():
    """Weg 10 m direkt, seitlich 10 * sqrt(2) m unter 45 Grad: halbe Energie zaehlt seitlich."""
    seitlich = 0.8 * 10**2 / 200  # gegenueber dem Direktschall
    soll = 0.5 * seitlich / (1 + seitlich)
    assert eine_wand("seite", (3, 5, 2), (13, 5, 2)) == pytest.approx(soll, rel=2e-3)


def test_schall_von_vorn_hinten_und_oben_zaehlt_nicht():
    for wand in ("hinten", "decke"):
        assert eine_wand(wand, (10, 5, 4), (20, 5, 4)) == pytest.approx(0, abs=1e-12)


def test_blickrichtung():
    """Wer quer zur Quelle schaut, hoert die Reflexion von hinten seitlich, Direktschall nie."""
    quer = eine_wand("hinten", (10, 5, 4), (20, 5, 4), blick=(20, 0, 4))
    seitlich = 0.8 * 10**2 / 30**2
    assert quer == pytest.approx(seitlich / (1 + seitlich), rel=5e-3)
    assert eine_wand("decke", (10, 5, 4), (20, 5, 4), blick=(20, 0, 4)) > 0


def test_reflexion_vor_5_ms_zaehlt_nur_im_nenner():
    assert eine_wand("seite", (3, 1.5, 2), (13, 1.5, 2)) == 0


def test_zeitfenster_teilt_zeitschritte():
    """Gleichmaessige Energie, ueberall ein Drittel seitlich: 75 von 80 ms."""
    energie = np.zeros((1, 200, 28))
    energie[0, 20:] = 1.0
    kurve = EnergieZeitKurve(energie, 1e-3, np.array([0.02]), 0.0, energie / 3)
    assert seitenschallgrad(kurve) == pytest.approx(75 / 80 / 3)
    grob = EnergieZeitKurve(energie[:, ::3], 3e-3, np.array([0.021]), 0.0, energie[:, ::3] / 3)
    assert seitenschallgrad(grob) == pytest.approx(75 / 80 / 3)


def test_diffuses_feld_ist_zu_einem_drittel_seitlich():
    """Mittel von cos^2 ueber alle Richtungen."""
    raum = quader(9, 8, 7, Material("Diffusor", 0.1, 1.0))
    kurve = energie_zeit_kurve(
        [Quelle((2, 2, 2))], [(6, 5, 3), (4, 5, 4)], raum, strahlen=20_000, dauer_s=0.6,
        blick_m=(2, 2, 2), baender=[TERZ],
    )  # fmt: skip
    spaet = slice(100, None)
    anteil = kurve.seitlich_pa2[:, spaet, TERZ].sum(axis=1)
    anteil /= kurve.energie_pa2[:, spaet, TERZ].sum(axis=1)
    assert anteil == pytest.approx(1 / 3, abs=0.02)


def test_strahlen_wie_spiegelquellen():
    """Beide wiegen die Richtung gleich: einmal alles aus Strahlen, einmal bis Ordnung 3."""
    raum = quader(18, 12, 8, Material("glatt", 0.3))
    werte = [
        seitenschallgrad(
            energie_zeit_kurve(
                [Quelle((3, 5, 2))], [(12, 8, 2), (10, 4, 3)], raum, strahlen=60_000,
                spiegelordnung=ordnung, dauer_s=0.4, blick_m=(3, 5, 2), baender=[TERZ],
                radius_m=0.8,
            )
        )[:, TERZ]
        for ordnung in (-1, 3)
    ]  # fmt: skip
    assert werte[0] == pytest.approx(werte[1], abs=0.03)


def test_schmaler_saal_hat_mehr_seitenschall():
    def saal(breite):
        raum = quader(35, breite, 14, Material("Putz", 0.2, 0.2))
        platz = (20, breite / 2 + 1.5, 1.5)
        kurve = energie_zeit_kurve(
            [Quelle((4, breite / 2, 2))], [platz], raum, strahlen=5000, dauer_s=0.3,
            blick_m=(4, breite / 2, 2), baender=[TERZ],
        )  # fmt: skip
        return seitenschallgrad(kurve)[0, TERZ]

    assert saal(15) > saal(35) + 0.05


@pytest.fixture(scope="module")
def projekt():
    p = Projekt("Saal", raum=quader(18, 12, 8, Material("Putz", 0.2, 0.3)))
    p.quellen["Q"] = Quelle((3, 6, 2))
    p.punkte_m |= {"A": (12, 7, 1.5), "B": (9, 4, 1.5)}
    p.publikum["Parkett"] = Publikumsflaeche(
        [(7, 2, 0), (15, 2, 0), (15, 10, 0), (7, 10, 0)], raster_m=3
    )
    angaben = dict(strahlen=3000, dauer_s=0.4)
    p.berechne("Mit", blick_m=(3, 6, 2), **angaben)
    p.berechne("Ohne", **angaben)
    p.berechne("Flaeche", flaeche="Parkett", blick_m=np.array([3, 6, 2]), **angaben)
    return p


def test_ohne_blick_bleibt_alles_gleich(projekt):
    mit, ohne = (projekt.ergebnisse[n].daten for n in ("Mit", "Ohne"))
    np.testing.assert_array_equal(mit.energie_pa2, ohne.energie_pa2)
    assert ohne.seitlich_pa2 is None
    with pytest.raises(ValueError, match="blick_m"):
        projekt.kartenwerte("Ohne", "lf")


def test_karte_mittelt_oktaven_125_bis_1000(projekt, tmp_path):
    daten = projekt.ergebnisse["Mit"].daten
    e, s = daten.energie_pa2, daten.seitlich_pa2
    je_oktave = []
    for mitte in (8, 11, 14, 17):
        teil = slice(mitte - 1, mitte + 2)
        summe = [np.repeat(x[..., teil].sum(axis=2, keepdims=True), 28, axis=2) for x in (e, s)]
        kurve = EnergieZeitKurve(summe[0], daten.aufloesung_s, daten.beginn_s, 0.0, summe[1])
        je_oktave.append(seitenschallgrad(kurve)[:, 0])
    assert projekt.kartenwerte("Mit", "lf") == pytest.approx(np.mean(je_oktave, axis=0))
    assert projekt.kartenwerte("Mit", "lf", 500) == pytest.approx(seitenschallgrad(daten)[:, 14])
    pytest.importorskip("matplotlib")
    projekt.zeichne_karte("Flaeche", tmp_path / "lf.svg", groesse="lf")
    text = (tmp_path / "lf.svg").read_text(encoding="utf-8")
    assert "Seitenschallgrad" in text or "<path" in text


def test_fehlende_terzen_geben_keinen_wert():
    p = Projekt("S", raum=quader(9, 8, 7, Material("Putz", 0.2)), quellen={"Q": Quelle((2, 2, 2))})
    p.punkte_m["A"] = (6, 5, 3)
    p.berechne("Teil", strahlen=200, dauer_s=0.2, baender=range(12, 20), blick_m=(2, 2, 2))
    with pytest.raises(ValueError, match="an keinem Platz auswertbar"):
        p.kartenwerte("Teil", "lf")
    assert np.isfinite(p.kartenwerte("Teil", "lf", 500)).all()


def test_speichern_und_exportieren(projekt, tmp_path):
    projekt.speichere(tmp_path / "p.raum")
    neu = lade_projekt(tmp_path / "p.raum")
    assert neu.ergebnisse["Ohne"].daten.seitlich_pa2 is None
    assert neu.ergebnisse["Flaeche"].angaben["blick_m"] == [3, 6, 2]
    for name in ("Mit", "Flaeche"):
        assert neu.kartenwerte(name, "lf") == pytest.approx(
            projekt.kartenwerte(name, "lf"), abs=1e-5
        )
    for name, erwartet in (("Mit", 1), ("Ohne", 0)):
        projekt.exportiere_csv(name, tmp_path / "t.csv", art="terzwerte", plaetze=["B"])
        with open(tmp_path / "t.csv", encoding="utf-8-sig", newline="") as datei:
            zeilen = [z for z in csv.reader(datei, delimiter=";") if "LF" in z]
        assert len(zeilen) == erwartet


@pytest.mark.parametrize("blick", [(6, 5, 9), (1, 2)])
def test_falsche_blickrichtung(blick):
    raum = quader(9, 8, 7, HART)
    with pytest.raises(ValueError, match="blick_m"):
        energie_zeit_kurve([Quelle((2, 2, 2))], [(6, 5, 3)], raum, blick_m=blick, luft=Luft())
