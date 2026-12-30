# SPDX-License-Identifier: GPL-3.0-or-later
"""Material von Publikumsflaechen: Ausschnitt im Boden, Rechnung, Pruefsumme und Projektdatei."""

import json
import zipfile
from dataclasses import replace

import numpy as np
import pytest

from akufora.besetzung import besetze
from akufora.direktschall import Quelle
from akufora.geometrie import Material, Polygon, Raum, extrusion, quader
from akufora.kalibrierung import mit_materialien
from akufora.projekt import Projekt, lade_projekt
from akufora.publikum import Publikumsflaeche
from akufora.statistik import nachhallzeit_sabine

WAND, STUHL = Material("Wand", 0.1), Material("Stühle", 0.8, 0.5)
RECHTECK = [(2, 1, 0), (8, 1, 0), (8, 5, 0), (2, 5, 0)]


def flaeche(ecken, material=STUHL, **angaben):
    return Publikumsflaeche(ecken, material=material, **angaben)


def inhalt(raum, name):
    return sum(f.flaeche_m2 for f in raum.flaechen if f.material.name == name)


def pruefe(raum, neu, soll_m2, name="P"):
    assert neu.pruefe() == []
    assert neu.volumen_m3 == pytest.approx(raum.volumen_m3)
    assert inhalt(neu, name) == pytest.approx(soll_m2)
    gesamt = [sum(f.flaeche_m2 for f in r.flaechen) for r in (raum, neu)]
    assert gesamt[0] == pytest.approx(gesamt[1])


def in_dreiecken(raum):
    """Boden als Faecher aus Dreiecken, wie aus einem CAD-Modell."""
    boden = next(f for f in raum.flaechen if f.normale[2] > 0.5)
    e = boden.ecken_m
    teile = [replace(boden, ecken_m=e[[0, i, i + 1]]) for i in range(1, len(e) - 1)]
    return Raum([*(f for f in raum.flaechen if f is not boden), *teile])


@pytest.mark.parametrize("zerlegt", [False, True])
@pytest.mark.parametrize(
    ("ecken", "soll_m2"),
    [
        (RECHTECK, 24),
        (RECHTECK[::-1], 24),
        ([(0, 0, 0), (10, 0, 0), (10, 6, 0), (0, 6, 0)], 60),  # ganzer Boden
        ([(0, 0, 0), (4, 0, 0), (4, 6, 0), (0, 6, 0)], 24),  # an drei Waenden
        ([(1, 1, 0), (7, 1, 0), (7, 3, 0), (3, 3, 0), (3, 5, 0), (1, 5, 0)], 16),  # L-Form
        ([(5, 1, 0), (8, 3, 0), (5, 5, 0), (2, 3, 0)], 12),
        ([(-1, 1, 0), (3, 1, 0), (3, 5, 0), (-1, 5, 0)], 12),  # ragt durch die Wand
    ],
)
def test_ausschnitt_im_quader(ecken, soll_m2, zerlegt):
    raum = quader(10, 6, 4, WAND)
    raum = in_dreiecken(raum) if zerlegt else raum
    neu, ohne = besetze(raum, {"P": flaeche(ecken)})
    assert ohne == ()
    pruefe(raum, neu, soll_m2)


def test_nachhall_nach_sabine():
    """V = 240 m3, S = 248 m2: davon 24 m2 mit 0,8 statt 0,1."""
    raum = besetze(quader(10, 6, 4, WAND), {"P": flaeche(RECHTECK)})[0]
    t = nachhallzeit_sabine(
        raum.volumen_m3,
        [f.flaeche_m2 for f in raum.flaechen],
        [f.material.absorptionsgrad for f in raum.flaechen],
    )
    leer = nachhallzeit_sabine(240, [248], [0.1])
    assert t / leer == pytest.approx(24.8 / (22.4 + 19.2))


def test_schraeger_boden_und_stufen():
    """Eine schraege Flaeche liegt auf der Schraege selbst und auf Stufen darunter."""
    m = [Material(n, 0.1) for n in "abcd"]
    profil = [(0, 0), (4, 0), (4, 0.3), (6, 0.3), (6, 0.6), (8, 0.6), (8, 5), (0, 5)]
    # Profil in x und z, 5 m tief: Prisma liegend gebaut und aufgerichtet
    liegend = extrusion(profil, 5, m[0])
    raum = Raum([Polygon(f.ecken_m @ [[1, 0, 0], [0, 0, 1], [0, -1, 0]] + [0, 5, 0], f.material,
                         f.name) for f in liegend.flaechen])  # fmt: skip
    assert raum.pruefe() == []
    ecken = [(4, 0, 0.2), (8, 0, 0.6), (8, 5, 0.6), (4, 5, 0.2)]
    neu, ohne = besetze(raum, {"P": flaeche(ecken)})
    assert ohne == ()
    pruefe(raum, neu, 20)


def test_zwei_flaechen_ueberlappen():
    raum = quader(10, 6, 4, WAND)
    zweite = flaeche([(6, 1, 0), (9, 1, 0), (9, 5, 0), (6, 5, 0)], Material("Leer", 0.3))
    neu, ohne = besetze(raum, {"P": flaeche(RECHTECK), "Q": zweite})
    assert ohne == () and inhalt(neu, "Q") == pytest.approx(4)
    pruefe(raum, neu, 24)


def test_ohne_material_und_ohne_boden():
    raum = quader(10, 6, 4, WAND)
    assert besetze(raum, {"P": flaeche(RECHTECK, None)}) == (raum, ())
    hoch = flaeche([(x, y, 2) for x, y, _ in RECHTECK])
    assert besetze(raum, {"P": hoch}) == (raum, ("P",))
    p = Projekt("S", raum, {"L": Quelle((1, 1, 2))}, publikum={"P": hoch})
    p.pruefsumme("P")
    p.berechne("D", "direktschall", flaeche="P")
    with pytest.raises(ValueError, match="Unter P liegt kein freier Boden"):
        p.berechne("R", "reflexionen", flaeche="P")


def test_name_gibt_es_schon_als_schicht():
    raum = quader(10, 6, 4, Material("P", 0.1))
    neu = besetze(raum, {"P": flaeche(RECHTECK)})[0]
    assert inhalt(neu, "P 2") == pytest.approx(24)


@pytest.fixture
def projekt():
    raum = quader(10, 6, 4, WAND)
    return Projekt("S", raum, {"L": Quelle((1, 1, 2))}, {"A": (7, 4, 1.2)},
                   publikum={"P": flaeche(RECHTECK, None, raster_m=2.0)})  # fmt: skip


def test_rechnung_wie_mit_eigener_schicht(projekt):
    """Dieselben Werte wie ein Raum, in dem das Feld von vornherein eine Schicht ist."""
    projekt.publikum["P"] = flaeche(RECHTECK, raster_m=2.0)
    eigen = replace(projekt, raum=projekt.rechenraum, publikum={}, ergebnisse={})
    a = projekt.berechne("R", "reflexionen").daten.terzpegel_db()
    b = eigen.berechne("R", "reflexionen").daten.terzpegel_db()
    leer = replace(projekt, publikum={}, ergebnisse={}).berechne("R", "reflexionen")
    np.testing.assert_allclose(a, b, atol=1e-9)
    assert a.mean() < leer.daten.terzpegel_db().mean() - 0.3


def test_ergebnis_veraltet_mit_der_besetzung(projekt):
    projekt.berechne("R", "reflexionen", flaeche="P")
    vorher = projekt.pruefsumme()
    leer = projekt.publikum["P"]
    projekt.publikum["P"] = replace(leer, material=STUHL)
    assert not projekt.ist_aktuell("R") and projekt.pruefsumme() != vorher
    projekt.publikum["P"] = leer
    assert projekt.ist_aktuell("R")


def test_projektdatei_und_varianten(projekt, tmp_path):
    projekt.speichere(tmp_path / "alt.akufora")
    besetzt = projekt.variante("Besetzt")
    besetzt.publikum["P"] = replace(projekt.publikum["P"], material=STUHL)
    projekt.varianten.append(besetzt)
    besetzt.berechne("R", "reflexionen", flaeche="P")
    projekt.speichere(tmp_path / "neu.akufora")
    neu = lade_projekt(tmp_path / "neu.akufora")
    assert neu.publikum["P"].material is None and neu.rechenraum is neu.raum
    v = neu.varianten[0]
    assert v.publikum["P"].material.absorptionsgrad == 0.8 and v.ist_aktuell("R")
    assert inhalt(v.raum, "Wand") == pytest.approx(248)  # der Raum selbst bleibt ungeteilt
    besetzt.speichere(tmp_path / "besetzt.akufora")
    versionen = []
    for name in ("alt", "besetzt"):
        with zipfile.ZipFile(tmp_path / f"{name}.akufora") as archiv:
            versionen.append(json.loads(archiv.read("projekt.json"))["version"])
    assert versionen == [1, 7]


def test_kalibriert_nimmt_die_besetzung_mit(projekt, monkeypatch):
    from akufora import projekt as modul

    projekt.publikum["P"] = flaeche(RECHTECK)

    class Stand:
        materialien = {"Wand": Material("Wand", 0.2), "P": Material("P", 0.6)}

        def auf(self, raum):
            return mit_materialien(raum, self.materialien)

    gesehen = []
    monkeypatch.setattr(modul, "kalibriere", lambda r, *a, **k: gesehen.append(r[0][0]) or Stand())
    neu, _ = projekt.kalibriert("K", {500: 1.0})
    assert inhalt(gesehen[0], "P") == pytest.approx(24)
    assert neu.publikum["P"].material == Material("Stühle", 0.6)
    assert neu.raum.flaechen[0].material.absorptionsgrad == 0.2
