# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik import Material, Polygon, Quelle, Raum, extrusion, lade_obj, quader
from raumakustik.spiegelquellen import spiegelquellen

M = Material("Test", 0.2)
N = Material("Anders", 0.5)
L_FORM = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]


def schreibe(pfad, folgen, kopf="", zufall=None):
    """OBJ mit eigenen Punkten je Flaeche; mit `zufall` Reihenfolge und Umlaufsinn wuerfeln."""
    folgen = [np.asarray(f, dtype=float) for f in folgen]
    if zufall is not None:
        folgen = [folgen[i] for i in zufall.permutation(len(folgen))]
        folgen = [f[::-1] if zufall.random() < 0.5 else f for f in folgen]
    zeilen = [kopf]
    for f in folgen:
        zeilen += [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in f]
        zeilen.append("f " + " ".join(f"{i - len(f)}//1" for i in range(len(f))))
    pfad.write_text("\n".join(zeilen), encoding="utf-8")
    return pfad


def faecher(folge):
    return [[folge[0], folge[i], folge[i + 1]] for i in range(1, len(folge) - 1)]


def kasten(a, b):
    """Sechs Vierecke eines Quaders zwischen den Ecken a und b."""
    raum = quader(*(np.array(b) - a), M)
    return [f.ecken_m + a for f in raum.flaechen]


@pytest.mark.parametrize("saat", range(5))
def test_dreiecke_werden_wieder_zum_raum(tmp_path, saat):
    # Ecke 3 der L-Form sieht alle anderen, der Faecher ist dort gueltig
    vorbild = extrusion(L_FORM[3:] + L_FORM[:3], 5, M)
    dreiecke = [d for f in vorbild.flaechen for d in faecher(f.ecken_m.tolist())]
    # Die Decke laeuft rueckwaerts und beginnt mit der falschen Ecke
    decke = vorbild.flaechen[-1].ecken_m[::-1].tolist()
    dreiecke[-4:] = faecher(decke)
    pfad = schreibe(tmp_path / "l.obj", dreiecke, "", np.random.default_rng(saat))
    raum = lade_obj(pfad, {"": M})
    assert raum.pruefe() == []
    assert len(raum.flaechen) == 8
    assert raum.volumen_m3 == pytest.approx(320)
    assert sorted(f.flaeche_m2 for f in raum.flaechen) == pytest.approx(
        sorted(f.flaeche_m2 for f in vorbild.flaechen)
    )


def saeulenraum():
    """10 x 8 x 4 m mit Saeule 2 x 2 m vom Boden bis zur Decke, Boden und Decke mit Loch."""
    aussen = [(0, 0), (10, 0), (10, 8), (0, 8)]
    innen = [(4, 3), (6, 3), (6, 5), (4, 5)]
    folgen = []
    for i in range(4):
        j = (i + 1) % 4
        for ring in (aussen, innen):
            (ax, ay), (bx, by) = ring[i], ring[j]
            folgen.append([(ax, ay, 0), (bx, by, 0), (bx, by, 4), (ax, ay, 4)])
        for z in (0, 4):
            folgen.append([(*p, z) for p in (aussen[i], aussen[j], innen[j], innen[i])])
    return [d for f in folgen for d in faecher(f)]


@pytest.mark.parametrize("saat", range(5))
def test_flaeche_mit_loch(tmp_path, saat):
    pfad = schreibe(tmp_path / "s.obj", saeulenraum(), "", np.random.default_rng(saat))
    raum = lade_obj(pfad, {"": M})
    assert raum.pruefe() == []
    assert len(raum.flaechen) == 10
    assert raum.volumen_m3 == pytest.approx(304)
    boden = next(f for f in raum.flaechen if f.normale[2] > 0.9)
    assert boden.flaeche_m2 == pytest.approx(76)
    punkte = np.array([(5, 4, 0), (4.1, 4.9, 0), (3.9, 4, 0), (1, 1, 0), (9, 7, 0), (11, 4, 0)])
    assert boden.enthaelt(punkte).tolist() == [False, False, True, True, True, False]
    assert boden.entfernung_m(np.array([[5, 4, 0.0]]))[0] == pytest.approx(1)
    sicht = raum.freie_sicht(np.array([[1, 4, 1.0]] * 2), np.array([[9, 4, 1.0], [5, 1, 1]]))
    assert sicht.tolist() == [False, True]


def test_koerper_im_raum(tmp_path):
    folgen = kasten((0, 0, 0), (10, 8, 4)) + kasten((4, 3, 1), (6, 5, 2))
    pfad = schreibe(tmp_path / "k.obj", folgen, "", np.random.default_rng(1))
    raum = lade_obj(pfad, {"": M})
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320 - 4)
    oberseite = [f for f in raum.flaechen if np.allclose(f.ecken_m[:, 2], 2)]
    assert len(oberseite) == 1 and oberseite[0].normale[2] == pytest.approx(1)


def test_spiegelquellen_wie_im_quader(tmp_path):
    vorbild = quader(10, 8, 4, M)
    dreiecke = [d for f in vorbild.flaechen for d in faecher(f.ecken_m.tolist())]
    raum = lade_obj(schreibe(tmp_path / "q.obj", dreiecke, "", np.random.default_rng(2)), {"": M})
    quelle = Quelle((5, 4, 2))
    # In der Raummitte treffen Reflexionen genau die Diagonalen der Dreiecke. Hoehere Ordnungen
    # laufen dort durch Raumkanten (Reihenfolge nicht eindeutig), daher ein zweiter Punkt.
    for punkt, ordnung in (((5, 4, 1), 1), ((2.3, 3.1, 1.7), 2)):
        orte = [
            sorted(
                tuple(np.round(s.position_m, 6))
                for s in spiegelquellen(quelle, np.array([punkt], dtype=float), r, ordnung)
            )
            for r in (raum, vorbild)
        ]
        assert orte[0] == orte[1]
        assert len(orte[0]) == {1: 7, 2: 25}[ordnung]


def test_materialien_einheit_und_achsen(tmp_path):
    # Quader 10 x 8 x 4 m in mm, y nach oben; Decke mit anderem Material
    text = "\ufeff# Kommentar\nmtllib a.mtl\ng Saal\nusemtl Putz weiss\n"
    folgen = [f.ecken_m for f in quader(10, 8, 4, M).flaechen]
    for f in folgen:
        text += "".join(f"v {x * 1000} {z * 1000} {-y * 1000}\n" for x, y, z in f)
    for i in range(6):
        if i == 5:
            text += "g Decke\nusemtl Akustikdecke\n"
        a = 4 * i + 1
        text += f"f {a}/1/1 {a + 1}/2/1 \\\n {a + 2}/3/1 {a + 3}/4/1\n"
    pfad = tmp_path / "m.obj"
    pfad.write_text(text, encoding="utf-8")
    raum = lade_obj(pfad, {"Putz weiss": M, "Akustikdecke": N}, einheit_m=0.001, y_oben=True)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
    decke = [f for f in raum.flaechen if f.material is N]
    assert len(decke) == 1 and decke[0].name == "Decke"
    assert np.allclose(decke[0].ecken_m[:, 2], 4)
    with pytest.raises(ValueError, match="'Akustikdecke'"):
        lade_obj(pfad, {"Putz weiss": M})


def test_materialgrenze_bleibt(tmp_path):
    pfad = tmp_path / "g.obj"
    pfad.write_text(
        "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nusemtl a\nf 1 2 3\nusemtl b\nf 1 3 4\n",
        encoding="utf-8",
    )
    assert len(lade_obj(pfad, {"a": M, "b": N}).flaechen) == 2
    assert len(lade_obj(pfad, {"a": M, "b": M}).flaechen) == 2  # getrennt bleibt getrennt


def test_windschiefes_viereck_und_luecke(tmp_path):
    folgen = kasten((0, 0, 0), (10, 8, 4))
    pfad = schreibe(tmp_path / "o.obj", folgen[:-1])
    assert "4 Kanten" in lade_obj(pfad, {"": M}).pruefe()[0]
    # Eine Deckenecke 0,5 m hoeher: Decke wird zu zwei Dreiecken
    for f in folgen:
        f[np.all(np.isclose(f, (10, 8, 4)), axis=1), 2] = 4.5
    raum = lade_obj(schreibe(tmp_path / "w.obj", folgen), {"": M})
    assert raum.pruefe() == []
    assert len(raum.flaechen) == 7


@pytest.mark.parametrize("zeile", ["f 1 2 9", "f 1 2", "f 0 1 2", "v 1 x 2", "f -5 1 2"])
def test_ungueltige_zeilen(tmp_path, zeile):
    pfad = tmp_path / "x.obj"
    pfad.write_text(f"v 0 0 0\nv 1 0 0\nv 1 1 0\n{zeile}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Zeile 4"):
        lade_obj(pfad, {"": M})


def test_datei_ohne_flaechen(tmp_path):
    (tmp_path / "leer.obj").write_text("v 0 0 0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="keine Flaechen"):
        lade_obj(tmp_path / "leer.obj", {})


def test_viele_loecher(tmp_path):
    """Platte 6 x 6 m aus 36 Feldern, davon 5 Loecher, zwei beruehren sich an einer Ecke."""
    loecher = {(1, 1), (2, 2), (4, 1), (1, 4), (4, 4)}
    felder = [
        [(x, y, 0), (x + 1, y, 0), (x + 1, y + 1, 0), (x, y + 1, 0)]
        for x in range(6)
        for y in range(6)
        if (x, y) not in loecher
    ]
    raum = lade_obj(schreibe(tmp_path / "p.obj", [d for f in felder for d in faecher(f)]), {"": M})
    assert isinstance(raum, Raum) and len(raum.flaechen) == 1
    platte: Polygon = raum.flaechen[0]
    assert platte.flaeche_m2 == pytest.approx(31)
    mitten = [(x + 0.5, y + 0.4, 0) for x in range(6) for y in range(6)]
    soll = [(x, y) not in loecher for x in range(6) for y in range(6)]
    assert platte.enthaelt(np.array(mitten)).tolist() == soll


def test_ecke_auf_fremder_kante(tmp_path):
    """Eine geteilte Wand stoesst an ungeteilten Boden und ungeteilte Decke."""
    folgen = [f.tolist() for f in kasten((0, 0, 0), (10, 8, 4))]
    wand = next(i for i, f in enumerate(folgen) if all(p[1] == 0 for p in f))
    folgen[wand] = [[0, 0, 0], [5, 0, 0], [5, 0, 4], [0, 0, 4]]
    folgen.append([[5, 0, 0], [10, 0, 0], [10, 0, 4], [5, 0, 4]])
    pfad = schreibe(tmp_path / "t.obj", folgen, "", np.random.default_rng(4))
    raum = lade_obj(pfad, {"": M})
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
