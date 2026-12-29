# SPDX-License-Identifier: GPL-3.0-or-later
"""Nullpunkt verschieben: Lage zueinander, Ergebnisse, Varianten, Rueckgaengig und Projektdatei."""

import io
import json
import zipfile

import numpy as np
import pytest

from akufora import Projekt, Quelle, lade_projekt
from akufora.direktschall import niere
from akufora.gruppe import LineArray
from akufora.nullpunkt import raum_ab
from akufora.oberflaeche import bearbeiten
from akufora.publikum import Publikumsflaeche
from akufora.saalplan import Saalplan, Teil
from akufora.schnitt import Schnittebene

WEG = (3.3, -1.7)


def projekt():
    p = Projekt(
        "Saal",
        raum=bearbeiten.rechtecksaal(12, 8, 5),
        quellen={"PA": Quelle((1, 4, 3), 100, 10, -5, richtcharakteristik=niere)},
        gruppen={"Array": LineArray(Quelle((0, 0, 0), 90), (1.5, 6, 4), 0.3, [2.0])},
        punkte_m={"A": (6, 3.1, 1.2), "B": (9, 5, 1.2)},
        publikum={"Parkett": Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)])},
        schnitte={
            "Hoch": Schnittebene(von_m=(0, 4), bis_m=(12, 4), raster_m=1),
            "Flach": Schnittebene(hoehe_m=1.2, raster_m=1),
        },
    )
    p.varianten.append(p.variante("Umbau"))
    for stand in (p, *p.varianten):
        stand.berechne("Plätze", "energie_zeit_kurve", strahlen=500, blick_m=(0, 4, 1.2))
        for art, name in (("flaeche", "Parkett"), ("schnitt", "Hoch"), ("schnitt", "Flach")):
            stand.berechne(name, "direktschall", **{art: name})
    return p


def pegel(p):
    return {n: e.daten.terzpegel_db() for n, e in p.ergebnisse.items()}


def test_lage_zueinander_und_ergebnisse_bleiben():
    p = projekt()
    vorher, volumen = pegel(p), p.raum.volumen_m3
    abstand = np.subtract(p.punkte_m["A"], p.quellen["PA"].position_m)
    p.verschiebe_nullpunkt(*WEG)
    for stand in (p, *p.varianten):
        assert stand.punkte_m["A"] == (2.7, 4.8, 1.2)  # 6 - 3,3 und 3,1 + 1,7, ohne krumme Stellen
        assert stand.quellen["PA"].position_m == (-2.3, 5.7, 3)
        assert np.subtract(stand.punkte_m["A"], stand.quellen["PA"].position_m) == (
            pytest.approx(abstand)
        )
        assert stand.gruppen["Array"].position_m == (-1.8, 7.7, 4)
        assert stand.schnitte["Hoch"].von_m == (-3.3, 5.7) and stand.schnitte["Flach"].hoehe_m
        assert stand.publikum["Parkett"].ecken_m[0] == pytest.approx((0.7, 2.7, 0))
        assert stand.raum.volumen_m3 == pytest.approx(volumen)
        assert not stand.raum.pruefe()
        assert stand.nullpunkt_m == WEG
        assert stand.ergebnisse["Plätze"].angaben["blick_m"] == pytest.approx([-3.3, 5.7, 1.2])
        assert len(stand.ergebnisse) == 4
        assert all(stand.ist_aktuell(name) for name in stand.ergebnisse)
    # Neu gerechnet kommt dasselbe heraus
    for name in ("Parkett", "Hoch", "Flach"):
        p.berechne(name, **p.rechenangaben(name))
        np.testing.assert_allclose(p.ergebnisse[name].daten.pegel_db, vorher[name], atol=1e-6)


def test_veraltetes_bleibt_veraltet():
    p = projekt()
    p.punkte_m["A"] = (6, 3, 1.2)
    p.verschiebe_nullpunkt(*WEG)
    assert not p.ist_aktuell("Plätze") and p.ist_aktuell("Parkett")


def test_hin_und_zurueck_ist_dasselbe():
    p = projekt()
    summe = p.pruefsumme()
    p.verschiebe_nullpunkt(*WEG)
    assert p.pruefsumme() != summe
    p.verschiebe_nullpunkt(-WEG[0], -WEG[1])
    assert p.pruefsumme() == summe and p.nullpunkt_m == (0, 0)


def test_rueckgaengig_haelt_die_varianten_zusammen():
    """Jeder Stand hat seinen eigenen Verlauf, der Nullpunkt gilt fuer alle."""
    p = projekt()
    q = p.varianten[0]
    a = bearbeiten.Verlauf()
    b = bearbeiten.Verlauf(a.weg_m)

    def schiebe(verlauf, stand, weg):
        verlauf.merke(stand)
        verlauf.verschiebe(np.array(weg))
        p.verschiebe_nullpunkt(*weg)

    b.merke(q)
    q.punkte_m["A"] = (7, 3, 1)
    schiebe(a, p, (1, 0))
    schiebe(b, q, (0, 2))
    assert p.punkte_m["B"] == q.punkte_m["B"] == (8, 3, 1.2)
    # In p zurueck: nur dessen eigener Schritt, der von q bleibt
    assert a.zurueck(p) == pytest.approx((-1, 0))
    assert p.punkte_m["B"] == (9, 3, 1.2) and p.nullpunkt_m == (0, 2)
    q._verschiebe((-1, 0))
    assert q.punkte_m["B"] == (9, 3, 1.2)
    # In q zurueck: erst der Nullpunkt, dann der Platz, der vor allem anderen dort lag
    assert b.zurueck(q) == pytest.approx((0, -2))
    assert q.punkte_m["A"] == (7, 3, 1)
    assert not b.zurueck(q).any()
    assert q.punkte_m["A"] == pytest.approx((6, 3.1, 1.2)) and q.nullpunkt_m == (0, 0)
    # Und wieder vor
    assert not b.vor(q).any() and b.vor(q) == pytest.approx((0, 2))
    assert q.punkte_m["A"] == (7, 1, 1) and q.nullpunkt_m == (0, 2)


def test_stand_vor_fremder_verschiebung_rueckt_nach():
    p = projekt()
    q = p.varianten[0]
    a = bearbeiten.Verlauf()
    b = bearbeiten.Verlauf(a.weg_m)
    b.merke(q)
    q.quellen["PA"] = Quelle((2, 2, 2))
    a.merke(p)
    a.verschiebe(np.array(WEG))
    p.verschiebe_nullpunkt(*WEG)
    assert not b.zurueck(q).any()  # nimmt nur den Lautsprecher zurueck
    assert q.quellen["PA"].position_m == p.quellen["PA"].position_m == (-2.3, 5.7, 3)
    assert q.nullpunkt_m == WEG
    assert q.pruefsumme() == p.pruefsumme()


def test_projektdatei(tmp_path):
    p = projekt()
    p.verschiebe_nullpunkt(*WEG)
    p.speichere(tmp_path / "a.akufora")
    neu = lade_projekt(tmp_path / "a.akufora")
    assert neu.nullpunkt_m == neu.varianten[0].nullpunkt_m == WEG
    assert all(neu.ist_aktuell(n) for n in neu.ergebnisse)


def test_fruehere_datei_mit_saalplan_springt_nicht(tmp_path):
    """Dort lag der Nullpunkt am linken Ende der Stirnwand."""
    pytest.importorskip("manifold3d")
    plan = Saalplan(20, 12, 6, teile=[Teil("buehne", "B")])
    raum = raum_ab(plan.baue(bearbeiten.platzhalter), (0, -6))
    p = Projekt("Alt", raum=raum, saalplan=plan, nullpunkt_m=(0, -6))
    puffer = io.BytesIO()
    p._schreibe(puffer)
    with (
        zipfile.ZipFile(puffer) as alt,
        zipfile.ZipFile(tmp_path / "alt.akufora", "w") as datei,
    ):
        daten = json.loads(alt.read("projekt.json"))
        assert daten.pop("nullpunkt_m") == [0, -6]
        datei.writestr("projekt.json", json.dumps(daten))
    neu = lade_projekt(tmp_path / "alt.akufora")
    assert neu.nullpunkt_m == (0, -6)
    gebaut = raum_ab(neu.saalplan.baue(bearbeiten.platzhalter), neu.nullpunkt_m)
    for a, b in zip(gebaut.flaechen, neu.raum.flaechen, strict=True):
        assert a.ecken_m == pytest.approx(b.ecken_m)
    ecken = np.concatenate([f.ecken_m for f in neu.raum.flaechen])
    assert (ecken[:, 1].min(), ecken[:, 1].max()) == pytest.approx((0, 12))
    assert bearbeiten.nullpunktbezug_m(neu) == pytest.approx((0, 6))


@pytest.mark.parametrize(
    "ort, text",
    [((0, 0), "Mittellinie"), ((2, 0), "Mittellinie, 2 m ab vorn"),
     ((0, -1.25), "1,25 m links"), ((-0.5, 3), "3 m rechts, −0,5 m ab vorn")],
)  # fmt: skip
def test_lage_in_worten(ort, text):
    assert bearbeiten.nullpunkttext(ort).replace("-", "−") == text
