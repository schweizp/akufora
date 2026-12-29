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
        "sattel": (10, 6),
        "sattel_quer": (10, 6),
        "pult_hinten": (19.9, 6),
        "pult_vorn": (0.1, 6),
    }
    assert raum.enthaelt(np.array([[*hoch[dach], 8.9]]))[0]
    niedrig = {
        "sattel": (10, 1),
        "sattel_quer": (1, 6),
        "pult_hinten": (1, 6),
        "pult_vorn": (19, 6),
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


@pytest.mark.parametrize("seite, ort", [("links", (6, 0, 1)), ("rechts", (6, 12, 1)),
                                        ("vorn", (0, 6, 1)), ("hinten", (20, 6, 1))])  # fmt: skip
def test_wandfeld_liegt_wo_es_soll(seite, ort):
    """5 bis 8 m ab der Stirnwand, bei Stirn- und Rueckwand ab links."""
    feld = Teil(
        "wandfeld", "Vorhang", {"seite": seite, "abstand_m": 5, "laenge_m": 3, "hoehe_m": 2}
    )
    raum = Saalplan(20, 12, 6, teile=[feld]).baue(stoff)
    assert flaeche(raum, "Vorhang") == pytest.approx(3 * 2)
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen if f.material.name == "Vorhang"])
    laengs = 0 if seite in ("links", "rechts") else 1
    assert (ecken[:, laengs].min(), ecken[:, laengs].max()) == pytest.approx((5, 8))
    assert np.allclose(ecken[:, 1 - laengs], ort[1 - laengs])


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
    p = Projekt("Saal", raum=plan.baue(stoff), saalplan=plan)
    p.varianten.append(p.variante("Umbau", saalplan=None))
    p.speichere(tmp_path / "a.akufora")
    neu = lade_projekt(tmp_path / "a.akufora")
    assert neu.saalplan == plan and neu.varianten[0].saalplan is None
    # Nur die Flaechen zaehlen fuer Ergebnisse, nicht der Plan dahinter
    assert neu.pruefsumme() == p.variante("ohne", saalplan=None).pruefsumme()
