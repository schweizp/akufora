# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.geometrie import Huellbaum, Material, Polygon, Raum, extrusion, quader

M = Material("Test", 0.2)
L_FORM = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]  # 64 m^2


def test_quader():
    raum = quader(10, 8, 4, M)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
    assert sum(f.flaeche_m2 for f in raum.flaechen) == pytest.approx(304)
    for f in raum.flaechen:  # alle Normalen zeigen nach innen
        assert f.abstand_m([5, 4, 2]) > 0


def test_konkaver_grundriss():
    raum = extrusion(L_FORM, 5, M)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
    boden = raum.flaechen[6]
    xy = [(2, 2), (8, 2), (2, 8), (8, 8), (4, 7), (4, 4), (12, 4)]
    punkte = np.array([(x, y, 0) for x, y in xy])
    assert boden.enthaelt(punkte).tolist() == [True, True, True, False, True, True, False]


def test_pruefung_findet_fehler():
    flaechen = list(quader(10, 8, 4, M).flaechen)
    umgedreht = [Polygon(f.ecken_m[::-1], M) for f in flaechen]
    assert "4 Kanten" in Raum(flaechen[:-1]).pruefe()[0]
    assert Raum([*flaechen[:-1], umgedreht[-1]]).pruefe()
    assert "doppelt" in Raum([*flaechen, flaechen[0]]).pruefe()[0]
    assert Raum(umgedreht).pruefe() == ["Normalen zeigen nach aussen"]


def test_freie_sicht():
    raum = extrusion(L_FORM, 5, M)
    von = np.array([[8.0, 2, 1]] * 4)
    # Nische verdeckt; Schenkel frei; Endpunkt auf der Wand frei; hinter der Wand verdeckt
    nach = np.array([[3.0, 6, 1], [1, 2, 1], [0, 2, 1], [-1, 2, 1]])
    assert raum.freie_sicht(von, nach).tolist() == [False, True, True, False]
    assert raum.freie_sicht(nach, von).tolist() == [False, True, True, False]


def test_ungueltige_eingaben():
    with pytest.raises(ValueError, match="nicht eben"):
        Polygon([(0, 0, 0), (1, 0, 0), (1, 1, 0.5), (0, 1, 0)], M)
    with pytest.raises(ValueError, match="keine Flaeche"):
        Polygon([(0, 0, 0), (1, 0, 0), (2, 0, 0)], M)
    with pytest.raises(ValueError):
        Material("falsch", 1.2)
    with pytest.raises(ValueError):
        extrusion(L_FORM[::-1], 5, M)


def test_koerper_beruehren_sich_an_einer_kante():
    """Zwei Bloecke, die nur eine Kante teilen, lassen die Huelle geschlossen."""
    m = Material("Putz", 0.1)
    bloecke = [
        Polygon(f.ecken_m[::-1] + ort, m)
        for ort in ([2, 2, 1], [3, 3, 1])
        for f in quader(1, 1, 1, m).flaechen
    ]
    raum = Raum([*quader(10, 8, 4, m).flaechen, *bloecke])
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(318)


def test_enthaelt_bei_vielen_punkten_und_ecken():
    # Viele Punkte nehmen einen anderen Rechenweg als wenige
    winkel = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    radius = np.where(np.arange(60) % 2, 3.0, 5.0)  # Stern
    ecken = np.column_stack([radius * np.cos(winkel), radius * np.sin(winkel), 0 * winkel])
    stern = Polygon(ecken, M)
    rand = (ecken + np.roll(ecken, -1, axis=0)) / 2
    innen = np.random.default_rng(1).uniform(-5, 5, (5000, 3)) * [1, 1, 0]
    punkte = np.concatenate([ecken, rand, innen])
    alle = stern.enthaelt(punkte)
    assert alle[:120].all()
    einzeln = np.concatenate([stern.enthaelt(p) for p in np.array_split(punkte, 100)])
    np.testing.assert_array_equal(alle, einzeln)
    flaeche = np.count_nonzero(alle[120:]) / 5000 * 100
    assert flaeche == pytest.approx(stern.flaeche_m2, rel=0.05)


@pytest.mark.parametrize("anzahl", [1, 17, 300])
def test_huellbaum_findet_alle_quader(anzahl):
    rng = np.random.default_rng(anzahl)
    unten = rng.uniform(0, 20, (anzahl, 3))
    oben = unten + rng.uniform(0, 1.5, (anzahl, 3))
    oben[::40, :2] += 15  # einige grosse, wie Boden und Decke
    ort, richtung = rng.uniform(0, 20, (200, 3)), rng.normal(size=(200, 3))
    richtung[:20, 1:] = 0  # achsparallel
    weite = rng.uniform(1, 15, 200)
    soll = set()
    for i in range(200):
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (unten - ort[i]) / richtung[i], (oben - ort[i]) / richtung[i]
        fest = richtung[i] == 0
        drin = np.all((ort[i] >= unten)[:, fest] & (ort[i] <= oben)[:, fest], axis=1)
        ein, aus = np.minimum(a, b)[:, ~fest].max(axis=1), np.maximum(a, b)[:, ~fest].min(axis=1)
        treffer = drin & (np.maximum(ein, 0) <= np.minimum(aus, weite[i]))
        soll |= {(i, j) for j in np.flatnonzero(treffer).tolist()}
    strahl, nummer = Huellbaum(unten, oben).kandidaten(ort, richtung, weite)
    ist = list(zip(strahl.tolist(), nummer.tolist(), strict=True))
    assert len(ist) == len(set(ist)) and set(ist) == soll


def test_kantentafel_wie_enthaelt():
    winkel = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    radius = np.where(np.arange(40) % 2, 3.0, 5.0)
    ecken = np.column_stack([radius * np.cos(winkel), radius * np.sin(winkel), 0 * winkel])
    flaechen = [Polygon(ecken + [5, 5, 1], M), *extrusion(L_FORM, 5, M).flaechen]
    rng = np.random.default_rng(1)
    nummer, punkte, soll = [], [], []
    for nr, f in enumerate(flaechen):
        gewicht = rng.normal(0.3, 0.8, (300, 3))
        gewicht[:, 0] = 1 - gewicht[:, 1:].sum(axis=1)  # Punkte in der Ebene der Flaeche
        kante = rng.uniform(0, 1, (len(f.ecken_m), 1))
        rand = f.ecken_m * kante + np.roll(f.ecken_m, -1, axis=0) * (1 - kante)
        p = np.concatenate([gewicht @ f.ecken_m[:3], f.ecken_m, rand])
        nummer.append(np.full(len(p), nr))
        punkte.append(p)
        soll.append(f.enthaelt(p))
    soll = np.concatenate(soll)
    assert 0.1 < soll.mean() < 0.9
    ist = Raum(flaechen)._tafel.enthaelt(np.concatenate(nummer), np.concatenate(punkte))
    np.testing.assert_array_equal(ist, soll)
