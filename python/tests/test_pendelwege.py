# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatterwege: exakte Energien zwischen zwei Waenden, keine Doppelzaehlung mit den Strahlen."""

import numpy as np
import pytest

from raumakustik import raytracing
from raumakustik.direktschall import P_BEZUG_PA, Quelle
from raumakustik.geometrie import Material, Polygon, Raum, quader
from raumakustik.luft import Luft
from raumakustik.pendelwege import Pendelwege
from raumakustik.raytracing import energie_zeit_kurve

QUELLE, PUNKT = np.array([2.0, 2.0, 1.5]), np.array([5.5, 3.0, 1.2])
LAENGE = 8.0
TERZ = 17
P1_QUADRAT = P_BEZUG_PA**2 * 10**9.4
SCHLUCKT = Material("Absorber", 1.0)
HART = Material("Hart", 0.1, 0.05)
BODEN = Material("Boden", 0.3, 0.1)


def bilder(ordnung_max, boden):
    """Weglaenge und uebrige Energie aller Wege zwischen x = 0 und x = LAENGE."""
    hart, unten = 0.9 * 0.95, 0.7 * 0.9
    for mit_boden in (False, True) if boden else (False,):
        ziel = PUNKT * [1, 1, -1] if mit_boden else PUNKT
        for m in range(-ordnung_max, ordnung_max + 1):
            for x, waende in ((2 * m * LAENGE + ziel[0], abs(2 * m)),
                              (2 * m * LAENGE - ziel[0], abs(2 * m - 1))):  # fmt: skip
                weg = np.linalg.norm([x, ziel[1], ziel[2]] - QUELLE)
                yield weg, hart**waende * (unten if mit_boden else 1)


def erwartet(schritte, aufloesung_s, boden):
    luft = Luft()
    kurve = np.zeros(schritte)
    daempfung = luft.daempfung_db_m(1000.0)
    for weg, rest in bilder(60, boden):
        schritt = int(weg / luft.schallgeschwindigkeit_m_s / aufloesung_s)
        if schritt < schritte:
            kurve[schritt] += P1_QUADRAT / weg**2 * rest * 10 ** (-daempfung * weg / 10)
    return kurve


@pytest.mark.parametrize("boden", [False, True])
def test_energie_zwischen_zwei_waenden_ist_exakt(boden):
    stoffe = [SCHLUCKT, HART, SCHLUCKT, HART, BODEN if boden else SCHLUCKT, SCHLUCKT]
    raum = quader(LAENGE, 6, 4, stoffe)
    kurve = energie_zeit_kurve([Quelle(QUELLE)], [PUNKT], raum, 1, dauer_s=0.6, baender=[TERZ])
    soll = erwartet(kurve.energie_pa2.shape[1], 1e-3, boden)
    # Mit einem einzigen Strahl: Alles Spiegelnde kommt aus Spiegelquellen
    np.testing.assert_allclose(kurve.energie_pa2[0, :, TERZ], soll, rtol=1e-6, atol=1e-30)


def test_geteilte_wand_zaehlt_als_eine_ebene():
    """Zwei Haelften derselben Wand ergeben dasselbe wie eine ganze."""
    raum = quader(LAENGE, 6, 4, [SCHLUCKT, HART, SCHLUCKT, HART, SCHLUCKT, SCHLUCKT])
    flaechen = list(raum.flaechen)
    wand = next(f for f in flaechen if f.normale[0] < -0.9)
    flaechen.remove(wand)
    for unten, oben in ((0.0, 2.8), (2.8, 6.0)):
        ecken = np.clip(wand.ecken_m, [0, unten, 0], [LAENGE, oben, 4])
        flaechen.append(Polygon(ecken, HART, "Teil"))
    geteilt = Raum(flaechen)
    angaben = dict(strahlen=1, dauer_s=0.4, baender=[TERZ])
    ganz = energie_zeit_kurve([Quelle(QUELLE)], [PUNKT], raum, **angaben)
    teile = energie_zeit_kurve([Quelle(QUELLE)], [PUNKT], geteilt, **angaben)
    np.testing.assert_allclose(teile.energie_pa2, ganz.energie_pa2, rtol=1e-9)


def test_kein_doppelzaehlen_und_weniger_rauschen():
    glatt, rest = Material("Wand", 0.05, 0.02), Material("Rest", 0.7, 0.3)
    raum = quader(9, 6, 4, [rest, glatt, rest, glatt, rest, rest])

    def energie(strahlen, seed, mit):
        """Frueh, solange viele Strahlen treffen, und spaet, wenn nur das Flattern bleibt."""
        kurve = energie_zeit_kurve(
            [Quelle(QUELLE)], [PUNKT, (4, 4, 1.6)], raum, strahlen, dauer_s=0.6, radius_m=0.4,
            baender=[TERZ], seed=seed, mit_pendelwegen=mit,
        ).energie_pa2[:, :, TERZ]  # fmt: skip
        return kurve[:, 20:150].sum(), kurve[:, 300:500].sum()

    frueh_mit, frueh_ohne = energie(60_000, 1, True)[0], energie(60_000, 1, False)[0]
    assert 10 * np.log10(frueh_mit / frueh_ohne) == pytest.approx(0, abs=0.15)
    spaet = {m: np.array([energie(3000, s, m)[1] for s in range(12)]) for m in (True, False)}
    streuung = {m: x.std() / x.mean() for m, x in spaet.items()}
    assert streuung[True] < 0.5 * streuung[False]


def test_verbund_verzoegerung_und_seitenschall():
    raum = quader(LAENGE, 6, 4, [SCHLUCKT, HART, SCHLUCKT, HART, SCHLUCKT, SCHLUCKT])
    angaben = dict(strahlen=1, dauer_s=0.5, baender=[TERZ])
    allein = energie_zeit_kurve([Quelle(QUELLE)], [PUNKT], raum, **angaben)
    spaet = energie_zeit_kurve(
        [Quelle(QUELLE, verzoegerung_s=0.05)], [PUNKT], raum, blick_m=(5.5, 0, 1.2), **angaben
    )
    a, b = allein.energie_pa2[0, :-60, TERZ], spaet.energie_pa2[0, 50:-10, TERZ]
    # Um 50 ms verschoben; Rundung auf Zeitschritte kann eine Ankunft um einen Schritt versetzen
    assert b.sum() == pytest.approx(a.sum(), rel=0.02)
    # Blick laengs der harten Waende: Das Flattern kommt fast genau von der Seite
    seite = spaet.seitlich_pa2[0, 200:, TERZ].sum() / spaet.energie_pa2[0, 200:, TERZ].sum()
    assert seite > 0.99


def test_aufwand_ist_begrenzt():
    raum = quader(LAENGE, 6, 4, HART)
    grad = np.full((6, 1), 0.1)

    def wege(punkte):
        return Pendelwege(raum, grad, grad, 700.0, raytracing.RESTENERGIE, punkte)

    assert len(wege(1).paare) == 3 and all(len(p.senkrechte) == 4 for p in wege(1).paare)
    viele = wege(100)
    assert viele.paare and not any(p.senkrechte for p in viele.paare)
    assert wege(10**6).paare == []
    # Auch dann stimmt die Energie: Die Strahlen zaehlen alles selbst
    assert wege(10**6).art.shape == (0, 6)
