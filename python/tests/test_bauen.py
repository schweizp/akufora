# SPDX-License-Identifier: GPL-3.0-or-later
"""Griffe, Raster und Teile beim Bauen eines Saals, ohne Qt."""

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("manifold3d")

from akufora.oberflaeche import bauen  # noqa: E402
from akufora.saalplan import DACHFORMEN, TEILE, Saalplan, Teil  # noqa: E402

PLAN = Saalplan(20, 12, 6)


def mit(art, **masse):
    return replace(PLAN, teile=(Teil(art, "T", masse),))


def zieh(plan, griff, weg, raster_m=0.1, auswahl=("teil", "T")):
    neu = bauen.ziehe(plan, auswahl, griff, weg, raster_m)
    return neu if auswahl == bauen.SAAL else neu.teile[0].masse


@pytest.mark.parametrize("breite_hinten_m", [None, 16])
@pytest.mark.parametrize("dach", ["", *DACHFORMEN])
@pytest.mark.parametrize("art", ["saal", *TEILE])
def test_griff_folgt_der_maus(art, dach, breite_hinten_m):
    """Nach einem Zug um d laengs einer Achse liegt der Griff um d weiter."""
    plan = Saalplan(20, 12, 6, breite_hinten_m, dach, 8)
    auswahl = bauen.SAAL
    if art != "saal":
        plan, name = bauen.fuege_ein(plan, art)
        auswahl = "teil", name
    griffe = bauen.griffe(plan, auswahl)
    assert griffe
    for name, griff in griffe.items():
        for i, achse in enumerate(griff.achsen):
            np.testing.assert_allclose(np.linalg.norm(achse.richtung), 1)
            d = 0.2 if achse.wert + 0.2 <= achse.bis else -0.2
            if achse.wert + d < achse.von:
                continue  # sitzt fest
            weg = [d if j == i else 0.0 for j in range(len(griff.achsen))]
            neu = bauen.ziehe(plan, auswahl, name, weg, None)
            danach = bauen.griffe(neu, auswahl)[name]
            np.testing.assert_allclose(danach.achsen[i].wert, achse.wert + d, atol=1e-6)
            if art == "saal" or name == "lage":
                continue  # Griffe des Saals sitzen teils in der Mitte dessen, was mitwaechst
            np.testing.assert_allclose(
                (danach.ort_m - griff.ort_m) @ achse.richtung, d, atol=1e-6, err_msg=name
            )


def test_rand_ziehen_laesst_den_gegenueber_stehen():
    plan = mit("buehne", abstand_m=1, versatz_m=0, laenge_m=5, breite_m=8, hoehe_m=0.8)
    m = zieh(plan, "rechts", [1.0])
    assert (m["breite_m"], m["versatz_m"]) == (9, 0.5)
    m = zieh(plan, "links", [1.0])
    assert (m["breite_m"], m["versatz_m"]) == (7, 0.5)
    m = zieh(plan, "vorn", [0.5])
    assert (m["abstand_m"], m["laenge_m"]) == (1.5, 4.5)
    assert zieh(plan, "oben", [0.4])["hoehe_m"] == 1.2


def test_raster_rastet_ein_und_laesst_sich_ausschalten():
    plan = mit("buehne", abstand_m=1.03, laenge_m=5)
    assert zieh(plan, "lage", [0.52, 0])["abstand_m"] == 1.6  # auf dem Raster, nicht 1,53
    assert zieh(plan, "lage", [0.52, 0], 0.5)["abstand_m"] == 1.5
    assert zieh(plan, "lage", [0.524, 0], None)["abstand_m"] == 1.55
    # Was sich nicht bewegt, bleibt neben dem Raster
    assert zieh(plan, "lage", [0, 1.0])["abstand_m"] == 1.03


def test_zug_endet_an_waenden_und_grenzen():
    plan = mit("buehne", abstand_m=1, laenge_m=5, breite_m=8, versatz_m=0)
    assert zieh(plan, "lage", [-9, 0])["abstand_m"] == 0
    m = zieh(plan, "lage", [99, 99])
    assert (m["abstand_m"], m["versatz_m"]) == (15, 2)
    assert zieh(plan, "hinten", [99])["laenge_m"] == 19
    assert zieh(plan, "hinten", [-99])["laenge_m"] == 0.1  # verschwindet nicht
    feld = mit("wandfeld", seite="links", abstand_m=2, laenge_m=4, hoehe_m=3)
    m = zieh(feld, "lage", [99, 99])
    assert (m["abstand_m"], m["unten_m"]) == (16, 3)
    # Was schon ausserhalb liegt, springt nicht
    weit = mit("buehne", abstand_m=50)
    assert zieh(weit, "lage", [-1, 0])["abstand_m"] == 49


def test_saal_ziehen():
    dach = replace(PLAN, dach="sattel", first_m=8, breite_hinten_m=10)
    assert zieh(PLAN, "laenge", [2.04], auswahl=bauen.SAAL).laenge_m == 22
    assert zieh(dach, "hinten", [1], auswahl=bauen.SAAL).breite_hinten_m == 12
    assert zieh(dach, "hoehe", [9], auswahl=bauen.SAAL).hoehe_m == 7.9  # bleibt unter dem First
    assert zieh(dach, "first", [-9], auswahl=bauen.SAAL).first_m == 6.1


def test_rasterlinien_bleiben_im_saal():
    assert len(bauen.rasterlinien(PLAN, 1.0)) == 19 + 11
    assert len(bauen.rasterlinien(PLAN, 0.1)) == 39 + 23  # nur jede fuenfte
    for hinten in (6, 18):
        plan = replace(PLAN, breite_hinten_m=hinten)
        linien = bauen.rasterlinien(plan, 1.0)
        halb = 6 + (hinten / 2 - 6) * linien[..., 0] / 20
        assert (np.abs(linien[..., 1] - 6) <= halb + 1e-9).all()
        assert (linien[..., 0] >= 0).all() and (linien[..., 0] <= 20).all()


def test_verdoppeln_liegt_daneben_und_loeschen():
    plan, name = bauen.lege_daneben(mit("stuetze"), Teil("stuetze", "T"))
    assert name == "T 2" and plan.teile[1].masse["versatz_m"] == 4
    rang = mit("rang", vorn_m=2, hinten_m=3)
    plan, _ = bauen.lege_daneben(rang, rang.teile[0])
    assert (plan.teile[1].masse["vorn_m"], plan.teile[1].masse["hinten_m"]) == (3, 4)
    assert bauen.loesche(plan, "T").teile == plan.teile[1:]


def test_first_weicht_aus():
    dach = replace(PLAN, dach="sattel")
    assert bauen.setze_masse(dach, hoehe_m=9).first_m == 11
    assert bauen.setze_masse(dach, first_m=5).first_m == 5  # das meldet erst `baue`
    with pytest.raises(ValueError, match="First"):
        bauen.baue(bauen.setze_masse(dach, first_m=5), {})


def test_schicht_gehoert_zu_teil_oder_saal():
    plan = mit("rang")
    assert bauen.auswahl_an(plan, "T") == bauen.auswahl_an(plan, "T Oberseite") == ("teil", "T")
    assert bauen.auswahl_an(plan, "Decke") == bauen.SAAL
