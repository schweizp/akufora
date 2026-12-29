# SPDX-License-Identifier: GPL-3.0-or-later
"""Bauplan eines Saals: Volumen und Flaechen gegen Formeln, geschlossene Huellen, Speichern."""

import json
import warnings

import numpy as np
import pytest

pytest.importorskip("manifold3d")

from akufora import Material, Projekt, lade_projekt  # noqa: E402
from akufora.saalplan import (  # noqa: E402
    DACHFORMEN,
    RANGSEITEN,
    TEILE,
    WAENDE,
    Saalplan,
    Teil,
    saalplan_aus_json,
)


def stoff(name):
    return Material(name, 0.1, 0.1)


def flaeche(raum, name):
    return sum(f.flaeche_m2 for f in raum.flaechen if f.material.name == name)


def test_rechteck_und_trapez():
    raum = Saalplan(20, 12, 6).baue(stoff)
    assert raum.volumen_m3 == pytest.approx(20 * 12 * 6)
    assert flaeche(raum, "Wände") == pytest.approx(2 * (20 + 12) * 6)
    trapez = Saalplan(20, 12, 6, breite_hinten_m=18).baue(stoff)
    assert trapez.volumen_m3 == pytest.approx(20 * 15 * 6)
    assert flaeche(trapez, "Wände") == pytest.approx((12 + 18 + 2 * np.hypot(20, 3)) * 6)


@pytest.mark.parametrize("dach", DACHFORMEN)
def test_dach(dach):
    """Traufe 6 m, First 9 m: im Mittel 7,5 m hoch, bei jeder dieser Formen."""
    raum = Saalplan(20, 12, 6, dach=dach, first_m=9).baue(stoff)
    assert raum.volumen_m3 == pytest.approx(20 * 12 * 7.5)
    hoch = {
        "sattel": (10, 0),
        "sattel_quer": (10, 0),
        "pult_hinten": (19.9, 0),
        "pult_vorn": (0.1, 0),
    }
    assert raum.enthaelt(np.array([[*hoch[dach], 8.9]]))[0]
    niedrig = {
        "sattel": (10, -5),
        "sattel_quer": (1, 0),
        "pult_hinten": (1, 0),
        "pult_vorn": (19, 0),
    }
    assert not raum.enthaelt(np.array([[*niedrig[dach], 8.0]]))[0]


@pytest.mark.parametrize(
    "art, masse, verdraengt_m3",
    [
        ("buehne", {}, 5 * 8 * 0.8),
        ("tribuene", {}, 6 * 10 * 1.1),
        # Buehnenhaus und Durchbruch in der Wand kommen hinzu
        ("buehnenhaus", {}, -(8 * 12 * 8 + 0.3 * 8 * 4.5)),
        ("rang", {}, 4 * 12 * 0.3 + 0.1 * 12 * 0.9),
        ("rang", {"seite": "links", "abstand_m": 5, "bruestung_m": 0}, 4 * 15 * 0.3),
        ("rang", {"seite": "rechts", "abstand_m": 5, "bruestung_m": 0}, 4 * 15 * 0.3),
        ("stuetze", {}, np.pi * 0.2**2 * 6),
        ("stuetze", {"rund": False}, 0.4**2 * 6),
        ("wandfeld", {}, 0),
        ("bodenfeld", {}, 0),
    ],
)
def test_volumen_der_teile(art, masse, verdraengt_m3):
    raum = Saalplan(20, 12, 6, teile=[Teil(art, "X", masse)]).baue(stoff)
    # Die Bruestung des ansteigenden Rangs taucht 0,1 m weit wenige Zentimeter in ihn ein
    assert raum.volumen_m3 == pytest.approx(20 * 12 * 6 - verdraengt_m3, abs=0.05)


@pytest.mark.parametrize("seite, ort", [("links", (6, -6, 1)), ("rechts", (6, 6, 1)),
                                        ("vorn", (0, 0, 1)), ("hinten", (20, 0, 1))])  # fmt: skip
def test_wandfeld_liegt_wo_es_soll(seite, ort):
    """5 bis 8 m ab der Stirnwand, bei Stirn- und Rueckwand ab links."""
    feld = Teil(
        "wandfeld", "Vorhang", {"seite": seite, "abstand_m": 5, "laenge_m": 3, "hoehe_m": 2}
    )
    raum = Saalplan(20, 12, 6, teile=[feld]).baue(stoff)
    assert flaeche(raum, "Vorhang") == pytest.approx(3 * 2)
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen if f.material.name == "Vorhang"])
    laengs = 0 if seite in ("links", "rechts") else 1
    ab = 6 * laengs  # y = 0 liegt in der Mitte
    assert (ecken[:, laengs].min(), ecken[:, laengs].max()) == pytest.approx((5 - ab, 8 - ab))
    assert np.allclose(ecken[:, 1 - laengs], ort[1 - laengs])


L_FORM = ((0, 0), (20, 0), (20, 12), (12, 12), (12, 18), (0, 18))  # 20 x 12 und 12 x 6 m


def test_freier_grundriss():
    raum = Saalplan(hoehe_m=6, ecken_m=L_FORM).baue(stoff)
    assert raum.volumen_m3 == pytest.approx((20 * 12 + 12 * 6) * 6)
    assert flaeche(raum, "Wände") == pytest.approx(2 * (20 + 18) * 6)
    assert not raum.enthaelt(np.array([[16.0, 15.0, 1.0]]))[0]
    # Satteldach ueber 18 m Breite: 6 m an den Seiten, 9 m bei y = 9
    dach = Saalplan(hoehe_m=6, dach="sattel", first_m=9, ecken_m=L_FORM).baue(stoff)
    y = (np.arange(180_000) + 0.5) / 10_000
    hoehe = 9 - np.abs(y - 9) / 3
    soll = 20 * hoehe[y < 12].sum() / 10_000 + 12 * hoehe[y >= 12].sum() / 10_000
    assert dach.volumen_m3 == pytest.approx(soll, rel=1e-6)


@pytest.mark.parametrize(
    "ecken",
    [
        ((1, 0), (20, 0), (20, 12), (0, 12)),  # Stirnwand schief
        ((0, 0), (-3, 6), (20, 12), (0, 12)),  # Ecke davor
        ((0, 12), (20, 12), (20, 0), (0, 0)),  # falsch herum
        ((0, 0), (20, 12), (20, 0), (0, 12)),  # ueberschneidet sich
        ((0, 0), (20, 0), (0, 6), (20, 12), (0, 12)),  # beruehrt die Stirnwand
        ((0, 0), (20, 0), (20, 0), (0, 12)),
        ((0, 0), (0, 12)),
    ],
)
def test_unmoeglicher_grundriss(ecken):
    with pytest.raises(ValueError, match="Stirnwand|berührt|überschneidet"):
        Saalplan(ecken_m=ecken).baue(stoff)


def alle_teile():
    return [Teil(a, f"{a} {s}", {"seite": s, "abstand_m": 2, "laenge_m": 3, "vorn_m": 3})
            if a == "rang" else Teil(a, f"{a} {s}", {"seite": s, "abstand_m": 2, "laenge_m": 3})
            for a, seiten in (("rang", RANGSEITEN), ("wandfeld", WAENDE)) for s in seiten
            ] + [Teil(a, a) for a in ("buehne", "stuetze")]  # fmt: skip


@pytest.mark.parametrize("hinten", [None, 18])
def test_umstellen_auf_ecken_aendert_den_saal_nicht(hinten):
    plan = Saalplan(20, 12, 8, hinten, teile=alle_teile())
    frei = plan.mit_ecken()
    vorher, nachher = plan.baue(stoff), frei.baue(stoff)
    assert nachher.volumen_m3 == pytest.approx(vorher.volumen_m3, abs=0.3)
    for name in {f.material.name for f in vorher.flaechen}:
        assert flaeche(nachher, name) == pytest.approx(flaeche(vorher, name), abs=0.5), name
    if hinten is None:
        zurueck = frei.ohne_ecken()
        assert zurueck.grundriss_m == pytest.approx(plan.grundriss_m)
        for alt, neu in zip(plan.teile, zurueck.teile, strict=True):
            if alt.masse.get("seite") != "hinten":
                assert neu == alt


def test_ecke_einfuegen_und_loeschen_laesst_teile_an_ihrem_ort():
    plan = Saalplan(20, 12, 8, teile=alle_teile()).mit_ecken()
    for wand in (1, 2, 3):
        neu = plan.fuege_ecke_ein(wand, 0.5)
        assert len(neu.ecken_m) == 5
        for alt, jetzt in zip(plan.teile, neu.teile, strict=True):
            if alt.art == "wandfeld":
                assert neu.umriss_m(jetzt) == pytest.approx(plan.umriss_m(alt)), (wand, alt)
        assert neu.baue(stoff).volumen_m3 > 0
        assert not neu.baue(stoff).pruefe()
        wieder = neu.loesche_ecke(wand + 1)
        assert wieder.ecken_m == plan.ecken_m
        for alt, jetzt in zip(plan.teile, wieder.teile, strict=True):
            if alt.art == "wandfeld":
                assert wieder.umriss_m(jetzt) == pytest.approx(plan.umriss_m(alt))
    for nr in (1, 4):
        with pytest.raises(ValueError, match="Stirnwand"):
            plan.loesche_ecke(nr)
    with pytest.raises(ValueError, match="Stirnwand"):
        plan.fuege_ecke_ein(4)


def test_rang_endet_an_vorspringender_ecke():
    """Wand 3 der L-Form reicht von x = 20 bis zur vorspringenden Ecke bei x = 12."""
    rang = Teil("rang", "R", {"seite": "3", "bruestung_m": 0, "vorn_m": 3, "hinten_m": 3})
    raum = Saalplan(hoehe_m=6, ecken_m=L_FORM, teile=[rang]).baue(stoff)
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen if f.material.name == "R Oberseite"])
    assert ecken[:, 0].min() == pytest.approx(12) and ecken[:, 0].max() == pytest.approx(20)
    assert flaeche(raum, "R Oberseite") == pytest.approx(8 * 4)


def test_neue_teile_liegen_im_freien_grundriss():
    schmal = ((0, 0), (4, 0), (4, -6), (18, -6), (18, 3), (0, 3))
    for ecken in (L_FORM, schmal, ((0, 0), (15, 4), (0, 8))):
        plan = Saalplan(hoehe_m=6, ecken_m=ecken)
        for art in TEILE:
            teil = plan.neues_teil(art, "T")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                raum = Saalplan(hoehe_m=6, ecken_m=ecken, teile=[teil]).baue(stoff)
            assert {"T", "T Oberseite"} & {f.material.name for f in raum.flaechen}, (ecken, art)
            assert not raum.pruefe()


def test_zufaellige_freie_saele_sind_geschlossen():
    wuerfel = np.random.default_rng(5)
    gebaut = 0
    for _ in range(60):
        teile = [Teil("rang", "R", {"laenge_m": 2}), Teil("buehne", "B")]
        dach = str(wuerfel.choice(["", *DACHFORMEN]))
        plan = Saalplan(30, 20, 8, dach=dach, first_m=11, teile=teile)
        plan = plan.mit_ecken()
        for _ in range(wuerfel.integers(1, 6)):
            wand = int(wuerfel.integers(1, len(plan.ecken_m)))
            plan = plan.fuege_ecke_ein(wand, float(wuerfel.uniform(0.2, 0.8)))
            x, y = plan.ecken_m[wand]
            plan = plan.setze_ecke(wand + 1, max(0.5, round(x + wuerfel.uniform(-4, 4), 1)),
                                   round(y + wuerfel.uniform(-4, 4), 1))  # fmt: skip
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                raum = plan.baue(stoff)
            except ValueError as fehler:  # darf nur am Grundriss oder am Rang liegen
                assert "überschneidet" in str(fehler) or "Rang" in str(fehler), (plan, fehler)
                continue
        assert not raum.pruefe(), plan
        gebaut += 1
    assert gebaut > 40


def test_seitenrang_am_trapez_folgt_der_wand():
    rang = Teil("rang", "Rang", {"seite": "links", "bruestung_m": 0, "vorn_m": 3, "hinten_m": 3})
    plan = Saalplan(20, 12, 6, breite_hinten_m=18, teile=[rang])
    raum = plan.baue(stoff)
    assert flaeche(raum, "Rang Oberseite") == pytest.approx(4 * np.hypot(20, 3), rel=0.03)
    wand = plan.wand_m("links")
    laengs = (wand[1] - wand[0]) / np.linalg.norm(wand[1] - wand[0])
    umriss = plan.umriss_m(rang)
    assert (umriss[2] - umriss[3]) @ laengs == pytest.approx(np.hypot(20, 3))


def test_zufaellige_saele_sind_geschlossen():
    """Raenge ueber Eck, Stuetzen durch Raenge, Daecher und Trapeze durcheinander."""
    wuerfel = np.random.default_rng(3)
    for _ in range(60):
        laenge, breite, hoehe = wuerfel.uniform((14, 10, 6), (45, 30, 14)).round(1)
        teile = [Teil("rang", f"Rang {s}", {
            "seite": s, "laenge_m": round(wuerfel.uniform(1.5, 4), 1),
            "vorn_m": 3.0, "hinten_m": round(wuerfel.uniform(3, 4.5), 1),
            "abstand_m": float(wuerfel.integers(0, 6)),
        }) for s in RANGSEITEN if wuerfel.random() < 0.6]  # fmt: skip
        teile += [Teil(a, a) for a in ("buehne", "tribuene", "stuetze", "bodenfeld")
                  if wuerfel.random() < 0.6]  # fmt: skip
        if wuerfel.random() < 0.5:
            teile.append(Teil("buehnenhaus", "Haus", {"portalhoehe_m": 4.0}))
        dach = str(wuerfel.choice(["", *DACHFORMEN]))
        hinten = round(wuerfel.uniform(8, 32), 1) if wuerfel.random() < 0.5 else None
        plan = Saalplan(float(laenge), float(breite), float(hoehe), hinten, dach,
                        float(hoehe) + 2, teile)  # fmt: skip
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # abgetrennte Winkel hinter Raengen
            raum = plan.baue(stoff)
        assert not raum.pruefe(), plan


@pytest.mark.parametrize(
    "plan, text",
    [
        (Saalplan(teile=[Teil("buehne", "Decke")]), "gibt es schon"),
        (Saalplan(teile=[Teil("buehne", "A"), Teil("rang", "a")]), "gibt es schon"),
        (Saalplan(teile=[Teil("buehne", " ")]), "Namen"),
        (Saalplan(dach="sattel", first_m=5), "First"),
        (Saalplan(teile=[Teil("buehnenhaus", "H", {"portalbreite_m": 13})]), "Portal"),
        (Saalplan(breite_m=7, teile=[Teil("buehnenhaus", "H")]), "Stirnwand"),
        (Saalplan(hoehe_m=5, teile=[Teil("buehnenhaus", "H")]), "höher als der Saal"),
        (Saalplan(teile=[Teil("wandfeld", "V", {"laenge_m": 13})]), "Wand"),
        (Saalplan(teile=[Teil("rang", "R", {"seite": "links", "abstand_m": 25})]), "hinter dem"),
    ],
)
def test_unstimmiges_wird_erklaert(plan, text):
    with pytest.raises(ValueError, match=text):
        plan.baue(stoff)


def test_json_und_projektdatei(tmp_path):
    teile = [Teil(art, art, {"seite": WAENDE[1]} if "seite" in TEILE[art] else {}) for art in TEILE]
    plan = Saalplan(21.5, 12, 6, 14, "sattel", 9, teile)
    assert saalplan_aus_json(json.loads(json.dumps(plan.als_json()))) == plan
    frei = Saalplan(hoehe_m=6, ecken_m=L_FORM, teile=[Teil("rang", "R", {"seite": "2"})])
    assert saalplan_aus_json(json.loads(json.dumps(frei.als_json()))) == frei
    assert "ecken_m" not in plan.als_json()
    p = Projekt("Saal", raum=plan.baue(stoff), saalplan=plan)
    p.varianten.append(p.variante("Umbau", saalplan=None))
    p.speichere(tmp_path / "a.akufora")
    neu = lade_projekt(tmp_path / "a.akufora")
    assert neu.saalplan == plan and neu.varianten[0].saalplan is None
    # Nur die Flaechen zaehlen fuer Ergebnisse, nicht der Plan dahinter
    assert neu.pruefsumme() == p.variante("ohne", saalplan=None).pruefsumme()
