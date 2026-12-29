# SPDX-License-Identifier: GPL-3.0-or-later
"""Griffe, Raster und Teile beim Bauen eines Saals, ohne Qt."""

from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("manifold3d")

from akufora.export_gltf import dreiecke  # noqa: E402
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


L_FORM = ((0, 0), (20, 0), (20, 12), (12, 12), (12, 18), (0, 18))


@pytest.mark.parametrize("art", ["saal", *TEILE])
@pytest.mark.parametrize("dach", ["", "sattel", "pult_hinten"])
def test_griff_folgt_der_maus_im_freien_grundriss(art, dach):
    plan = Saalplan(hoehe_m=6, dach=dach, first_m=8, ecken_m=L_FORM)
    auswahl, seiten = bauen.SAAL, [None]
    if art != "saal":
        plan, name = bauen.fuege_ein(plan, art)
        auswahl = "teil", name
        if "seite" in TEILE[art]:
            seiten = plan.waende[1 if art == "rang" else 0 :]
    for seite in seiten:
        if seite:
            masse = {**plan.teile[0].masse, "seite": seite, "abstand_m": 0.5, "laenge_m": 2}
            masse |= {"ende_m": 0.5} if art == "rang" else {}
            plan = bauen.setze_teil(plan, name, masse=masse)
        griffe = bauen.griffe(plan, auswahl)
        assert griffe
        for griff_name, griff in griffe.items():
            for i, achse in enumerate(griff.achsen):
                d = 0.2 if achse.wert + 0.2 <= achse.bis else -0.2
                if achse.wert + d < achse.von:
                    continue
                weg = [d if j == i else 0.0 for j in range(len(griff.achsen))]
                neu = bauen.ziehe(plan, auswahl, griff_name, weg, None)
                danach = bauen.griffe(neu, auswahl)[griff_name]
                np.testing.assert_allclose(danach.achsen[i].wert, achse.wert + d, atol=1e-6)
                if griff_name.startswith(("ecke", "wand")) or art != "saal":
                    np.testing.assert_allclose(
                        (danach.ort_m - griff.ort_m) @ achse.richtung, d, atol=1e-6
                    )


def test_ecken_und_waende_ziehen():
    plan = Saalplan(hoehe_m=6, ecken_m=L_FORM)
    assert bauen.ziehe(plan, bauen.SAAL, "ecke 4", [1.04, -2], 0.5).ecken_m[3] == (13, 10)
    # Die Wand nimmt beide Ecken mit, die Nachbarn bleiben im rechten Winkel
    neu = bauen.ziehe(plan, bauen.SAAL, "wand 2", [3], 0.1).ecken_m
    assert neu == ((0, 0), (23, 0), (23, 12), (12, 12), (12, 18), (0, 18))
    assert bauen.ziehe(plan, bauen.SAAL, "ecke 1", [1], 0.1).ecken_m[0] == (0, 1)
    # Vor die Stirnwand geht es nicht
    assert bauen.ziehe(plan, bauen.SAAL, "ecke 2", [-50, 0], 0.1).ecken_m[1] == (0, 0)
    assert "Ecke 4" in bauen.masstext(plan.setze_ecke(4, 13, 10), bauen.SAAL, plan)
    assert bauen.saaltext(plan) == "Saal, 20 × 18 × 6 m"


def test_rasterlinien_im_freien_grundriss():
    linien = bauen.rasterlinien(Saalplan(ecken_m=L_FORM), 1.0)
    assert len(linien) == 19 + 17
    mitte = linien.mean(axis=1)
    assert not np.any((mitte[:, 0] > 12) & (mitte[:, 1] > 12))
    laengs = linien[np.isclose(linien[:, 0, 1], linien[:, 1, 1])]
    assert {round(float(np.ptp(a[:, 0]))) for a in laengs} == {20, 12}


def test_teil_aus_anderem_saal_bekommt_eine_wand():
    frei = Saalplan(ecken_m=L_FORM)
    plan, name = bauen.lege_daneben(frei, Teil("rang", "R", {"seite": "links"}))
    assert plan.teile[0].masse["seite"] == "2"
    plan, _ = bauen.lege_daneben(PLAN, Teil("wandfeld", "V", {"seite": "5", "abstand_m": 30}))
    assert plan.teile[0].masse["seite"] == "vorn" and not bauen.verdeckte(
        plan, bauen.baue(plan, {})[0]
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
    # Breiten wachsen nach beiden Seiten, die Mittellinie bleibt
    assert zieh(PLAN, "breite", [1], auswahl=bauen.SAAL).breite_m == 14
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
        assert (np.abs(linien[..., 1]) <= halb + 1e-9).all()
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


# Flaeche fuer ein Teil waehlen

ECKIG = Saalplan(ecken_m=((0, -6), (20, -6), (20, 0), (12, 0), (12, 6), (0, 6)))  # L-foermig


def test_wand_im_grundriss():
    def seite(ort, art="wandfeld", weite=0.5):
        stelle = bauen.stelle_im_grundriss(ECKIG, art, ort, weite)
        return stelle and stelle.seite

    assert [seite(o) for o in [(10, -5.8), (19.7, -3), (16, -0.2), (12.1, 3), (0.1, 0)]] == [
        "1", "2", "3", "4", "vorn"
    ]  # fmt: skip
    assert seite((0.1, 0), "rang") is None  # vor der Stirnwand haengt kein Rang
    assert seite((6, 0)) is None
    assert bauen.stelle_im_grundriss(ECKIG, "wandfeld", (16, -0.2), 1).ort_m == (16, 0)
    assert bauen.stelle_im_grundriss(ECKIG, "bodenfeld", (15, 3), 1) is None  # in der Aussparung
    assert bauen.stelle_im_grundriss(ECKIG, "bodenfeld", (5, 3), 1).seite is None


def test_wand_im_schnitt():
    def seite(x, z=2, art="wandfeld"):
        stelle = bauen.stelle_im_schnitt(ECKIG, art, x, z, 0.5)
        return stelle and stelle.seite

    # Von der Mitte nach rechts gesehen: Laengswand 5, dahinter kuerzer 3; quer Striche
    assert [seite(x) for x in (0.1, 5, 12.2, 16, 19.9)] == ["vorn", "5", "4", "3", "2"]
    assert seite(5, z=9) is None and seite(-3) is None
    assert bauen.stelle_im_schnitt(ECKIG, "stuetze", 7, 1, 0.5) == bauen.Stelle(None, (7, 0))


def test_wand_im_raum():
    f = bauen.stelle_im_raum
    assert f(ECKIG, "wandfeld", (12, 3, 2), (-1, 0, 0)) == bauen.Stelle("4", (12, 3), 2)
    assert f(ECKIG, "wandfeld", (5, 3, 0), (0, 0, 1)) is None
    assert f(ECKIG, "wandfeld", (5, 3, 2), (-1, 0, 0)) is None  # eine Buehne, keine Wand
    assert f(ECKIG, "stuetze", (5, 3, 0), (0, 0, 1)) == bauen.Stelle(None, (5, 3))


def test_teil_kommt_auf_die_stelle():
    feld = Teil("wandfeld", "V", {"laenge_m": 4, "hoehe_m": 3})
    m = bauen.lege_an(ECKIG, feld, bauen.Stelle("3", (15.03, 0), 4), 0.1).masse
    # Wand 3 laeuft von x = 20 nach 12; die Mitte des Felds liegt auf dem Raster bei 15,0
    assert (m["seite"], m["abstand_m"], m["unten_m"]) == ("3", 3.0, 2.5)
    assert bauen.lege_an(ECKIG, feld, bauen.Stelle("3", (12, 0), 0), 0.1).masse["abstand_m"] == 4
    kurz = Saalplan(ecken_m=((0, -6), (20, -6), (20, -4), (0, 6)))
    m = bauen.lege_an(kurz, feld, bauen.Stelle("2", (20, -5)), 0.1).masse
    assert (m["laenge_m"], m["abstand_m"], m["unten_m"]) == (2, 0, 0)
    rang = Teil("rang", "R", {"seite": "1", "abstand_m": 3, "ende_m": 2})
    m = bauen.lege_an(ECKIG, rang, bauen.Stelle("4", (12, 3)), 0.1).masse
    assert (m["seite"], m["abstand_m"], m["ende_m"]) == ("4", 0, 0)
    saal = Saalplan()
    stuetze = bauen.lege_an(saal, Teil("stuetze", "S"), bauen.Stelle(None, (7.26, -2.04)), 0.1)
    assert (stuetze.masse["abstand_m"], stuetze.masse["versatz_m"]) == (7.3, -2.0)
    sitze = bauen.lege_an(saal, Teil("bodenfeld", "B"), bauen.Stelle(None, (19, 5)), 0.1).masse
    assert (sitze["abstand_m"], sitze["versatz_m"]) == (10, 2)  # bleibt ganz im Saal


@pytest.mark.parametrize("plan", [Saalplan(), ECKIG])
@pytest.mark.parametrize("art", [*bauen.AN_WAND, *bauen.AM_BODEN])
def test_ueberall_hingelegt_passt_es(plan, art):
    teil = plan.neues_teil(art, "T")
    stellen = [bauen.Stelle(None, (x, y)) for x in (1, 11) for y in (-5, 5)]
    if art in bauen.AN_WAND:
        stellen = [
            bauen.Stelle(s, tuple(np.mean(plan.wand_m(s), axis=0)), z)
            for s in bauen.waende_fuer(plan, art)
            for z in (0.0, 5.9)
        ]
    for stelle in stellen:
        neu = bauen.lege_an(plan, teil, stelle, 0.1)
        voll = replace(plan, teile=(neu,))
        assert bauen.baue(voll, {})[1] == [], stelle
        assert np.isfinite(bauen.kanten_m(plan, neu)).all()


def test_dreiecke_einer_wand():
    raum, _ = bauen.baue(ECKIG, {})
    netze = np.concatenate([f.ecken_m[dreiecke(f)] for f in raum.flaechen])
    for seite in ECKIG.waende:
        a, b, c = np.moveaxis(netze[bauen.auf_wand(ECKIG, seite, netze)], 1, 0)
        flaeche = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2
        laenge = np.linalg.norm(np.subtract(*ECKIG.wand_m(seite)))
        assert flaeche == pytest.approx(laenge * ECKIG.hoehe_m), seite
