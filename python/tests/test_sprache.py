# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from raumakustik.direktschall import P_BEZUG_PA, Quelle, summenpegel
from raumakustik.geometrie import Material, quader
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve
from raumakustik.sprache import (
    ALPHA,
    BETA,
    HOERSCHWELLE_DB,
    MODULATIONSFREQUENZEN_HZ,
    modulationsuebertragung,
    sprachpegel_terz_db,
    sti,
    sti_aus_modulation,
)

DT = 1e-3

# Durchgerechnetes Beispiel nach IEC 60268-16:2020, Architectural Institute of Japan,
# Benchmark A-21: https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html
# Zeilen: 14 Modulationsfrequenzen, Spalten: Oktaven 125 Hz bis 8 kHz
AIJ_MODULATION = """
0.74027 0.76969 0.73996 0.75997 0.75384 0.75173 0.75363
0.64991 0.70147 0.65747 0.67772 0.66855 0.66646 0.66851
0.55466 0.63695 0.58128 0.59366 0.58166 0.57971 0.58163
0.45060 0.56915 0.50904 0.50557 0.49425 0.49240 0.49415
0.33151 0.48124 0.43048 0.40763 0.40394 0.40115 0.40166
0.23367 0.40614 0.36723 0.33094 0.32878 0.32523 0.32296
0.18320 0.37273 0.29701 0.29137 0.26258 0.25678 0.25749
0.24033 0.32477 0.21153 0.26765 0.22148 0.20755 0.20994
0.34137 0.19810 0.14852 0.21124 0.19606 0.17705 0.16666
0.23180 0.14668 0.16035 0.14261 0.12932 0.16284 0.12263
0.09127 0.18923 0.11621 0.08668 0.11487 0.12270 0.11422
0.21217 0.04749 0.12661 0.06618 0.07476 0.08411 0.09123
0.12039 0.06471 0.09082 0.06588 0.09662 0.03643 0.08329
0.10909 0.02897 0.12429 0.04061 0.05796 0.03333 0.03464
"""
AIJ_GESAMT_DB = np.array([50, 45, 42, 40, 36, 36, 30.0])  # Sprache mit Stoergeraeusch
AIJ_STOER_DB = np.array([48, 40, 34, 30, 27, 25, 23.0])
AIJ_MTI = [0.13099, 0.28440, 0.33010, 0.32369, 0.32187, 0.31862, 0.29248]


def kurve(energie, pegel_db=80.0):
    """Gleicher Verlauf in allen Baendern; pegel_db ist der Pegel je Oktave."""
    verlauf = np.asarray(energie, dtype=float) / np.sum(energie)
    verlauf = verlauf * P_BEZUG_PA**2 * 10 ** (pegel_db / 10) / 3
    feld = np.repeat(verlauf[None, :, None], 28, axis=2)
    return EnergieZeitKurve(feld, DT, np.zeros(1), 0.0)


def impuls():
    return np.eye(1, 200)[0]


def test_aij_benchmark():
    modulation = np.array(AIJ_MODULATION.split(), dtype=float).reshape(14, 7).T
    sprache = 10 * np.log10(10 ** (AIJ_GESAMT_DB / 10) - 10 ** (AIJ_STOER_DB / 10))
    index, mti = sti_aus_modulation(modulation, sprache, AIJ_STOER_DB)
    np.testing.assert_allclose(mti, AIJ_MTI, atol=2e-5)
    assert index == pytest.approx(0.311, abs=5e-4)


def test_modulation_bei_exponentiellem_abklingen():
    # Schroeder: m = 1 / sqrt(1 + (2*pi*F*T/13,8)^2)
    t60 = 2.0
    zeit = np.arange(6000) * DT
    ist = modulationsuebertragung(kurve(10 ** (-6 * zeit / t60)))[0]
    omega_tau = 2 * np.pi * MODULATIONSFREQUENZEN_HZ * t60 / (6 * np.log(10))
    soll = 1 / np.sqrt(1 + omega_tau**2)
    np.testing.assert_allclose(ist, np.tile(soll, (7, 1)), rtol=2e-3)


def test_echo():
    # Gleich starkes Echo nach 100 ms: m = |cos(pi*F*0,1)|, bei 5 Hz null
    energie = impuls()
    energie[100] = 1
    ist = modulationsuebertragung(kurve(energie))[0, 0]
    np.testing.assert_allclose(
        ist, np.abs(np.cos(np.pi * MODULATIONSFREQUENZEN_HZ * 0.1)), atol=1e-12
    )


@pytest.mark.parametrize(
    ("abstand_db", "soll"), [(np.inf, 1), (20, 1), (15, 1), (0, 0.5), (-7.5, 0.25), (-20, 0)]
)
def test_nur_stoergeraeusch(abstand_db, soll):
    # Ohne Hall und Gehoer: STI = (Stoerabstand + 15) / 30, begrenzt auf 0 bis 1
    index, mti = sti(kurve(impuls()), np.full(7, 80 - abstand_db), gehoer=False)
    assert index[0] == pytest.approx(soll, abs=1e-9)
    np.testing.assert_allclose(mti, soll, atol=1e-9)


def test_gehoer_begrenzt_leise_und_laute_sprache():
    leise, mittel, laut = (sti(kurve(impuls(), p))[0][0] for p in (0, 70, 105))
    assert mittel > 0.95
    # 0 dB je Oktave: Stoerabstand gleich minus Hoerschwelle, Verdeckung vernachlaessigbar
    mti = np.clip(15 - HOERSCHWELLE_DB, 0, 30) / 30
    assert leise == pytest.approx(mti @ ALPHA - np.sqrt(mti[:-1] * mti[1:]) @ BETA, abs=1e-4)
    # Ab 100 dB Verdeckung mit -10 dB: je Band Stoerabstand 10 dB, 125 Hz unverdeckt
    mti = np.array([1, *[25 / 30] * 6])
    soll = mti @ ALPHA - np.sqrt(mti[:-1] * mti[1:]) @ BETA
    assert laut == pytest.approx(soll, abs=1e-4)


def test_sprachspektrum():
    assert ALPHA.sum() - BETA.sum() == pytest.approx(1)
    assert summenpegel(sprachpegel_terz_db(66), "A") == pytest.approx(66, abs=0.3)


def test_sti_im_raum():
    # Mehr Absorption und weniger Stoergeraeusch verbessern den STI
    q = Quelle((2, 4, 1.8), sprachpegel_terz_db(66))
    punkte = [[4, 4, 1.5], [8, 5, 1.5]]
    hallig, trocken = (
        energie_zeit_kurve([q], punkte, quader(10, 8, 4, Material("", a, 0.3)), 2000)
        for a in (0.05, 0.5)
    )
    stoer = np.full(7, 35.0)
    assert np.all(sti(trocken, stoer)[0] > sti(hallig, stoer)[0] + 0.2)
    assert np.all(sti(trocken)[0] > sti(trocken, stoer + 15)[0])
    assert sti(trocken, np.tile(stoer, (2, 1)))[0].shape == (2,)


def test_ohne_schall_und_ungueltige_eingaben():
    stumm = EnergieZeitKurve(np.zeros((1, 100, 28)), DT, np.array([np.inf]), 0.0)
    assert np.isnan(sti(stumm)[0]).all()
    with pytest.raises(ValueError):
        sti(kurve(impuls()), [40, 40])
