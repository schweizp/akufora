# SPDX-License-Identifier: GPL-3.0-or-later
"""Kreuzvergleich mit pyroomacoustics (MIT), das nur in den Tests genutzt wird."""

import numpy as np
import pytest

from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, extrusion
from raumakustik.kennwerte import kennwerte
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve
from raumakustik.spiegelquellen import spiegelquellen

pra = pytest.importorskip("pyroomacoustics")

HOEHE_M = 5.0
QUADER = np.array([(0, 0), (10, 0), (10, 8), (0, 8)], dtype=float)
L_FORM = np.array([(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)], dtype=float)
QUELLE = [8, 2, 2.0]
PUNKTE = np.array([[3, 6, 2], [2, 6.8, 1.5], [1.5, 2.3, 3.1], [6.2, 2.5, 1.7]])
FS = 16000


def pra_raum(grundriss, alpha, streu):
    """Gleicher Raum in pyroomacoustics, Spiegelquellen bis Ordnung 3, ohne Luftdaempfung."""
    material = [pra.Material(float(a), float(streu)) for a in alpha]
    raum = pra.Room.from_corners(
        grundriss.T, fs=FS, max_order=3, materials=material[:-2], air_absorption=False
    )
    raum.extrude(HOEHE_M, materials={"floor": material[-2], "ceiling": material[-1]})
    raum.set_sound_speed(343.2)
    raum.add_source(QUELLE)
    raum.add_microphone_array(PUNKTE.T)
    return raum


def unser_raum(grundriss, alpha, streu):
    return extrusion(grundriss, HOEHE_M, [Material("", a, streu) for a in alpha])


@pytest.mark.parametrize("grundriss", [QUADER, L_FORM], ids=["quader", "l_form"])
def test_spiegelquellen(grundriss):
    # Gleiche Spiegelquellen je Hoerplatz (Position) mit gleichem Reflexionsfaktor.
    # Wege genau durch Kanten zaehlt pyroomacoustics doppelt, deshalb Vergleich als Menge.
    alpha = np.linspace(0.1, 0.45, len(grundriss) + 2)
    unsere = spiegelquellen(Quelle(QUELLE), PUNKTE, unser_raum(grundriss, alpha, 0), 3)
    fremd = pra_raum(grundriss, alpha, 0)
    fremd.image_source_model()
    bilder, daempfung = fremd.sources[0].images.T, fremd.sources[0].damping[0]
    beta = np.sqrt(1 - alpha)
    for i in range(len(PUNKTE)):
        hier = [s for s in unsere if s.sichtbar[i]]
        position = np.array([s.position_m for s in hier])
        faktor = np.array([np.prod(beta[list(s.folge)]) for s in hier])
        dort = np.flatnonzero(fremd.visibility[0][i])
        abstand = np.linalg.norm(position[:, None] - bilder[dort][None], axis=2)
        assert abstand.min(axis=1).max() < 1e-3  # keine fehlt dort
        assert abstand.min(axis=0).max() < 1e-3  # keine fehlt hier
        np.testing.assert_allclose(daempfung[dort][abstand.argmin(axis=1)], faktor, rtol=1e-5)


@pytest.mark.parametrize(
    ("grundriss", "streu"),
    [(QUADER, 0.1), (QUADER, 0.3), (QUADER, 0.8), (L_FORM, 0.3)],
    ids=["quader_0.1", "quader_0.3", "quader_0.8", "l_form_0.3"],
)
def test_nachhall_und_klarheit(grundriss, streu):
    # Hybridverfahren beider Programme, absorbierende Decke; Mittel ueber vier Hoerplaetze.
    # pyroomacoustics streut dabei je Lauf um 0,4 % (T30), 0,1 dB (C80) und 0,07 dB (Pegel).
    # Verglichen wird das 40-Hz-Band, dort spielt unsere Luftdaempfung keine Rolle.
    band = 3
    alpha = np.full(len(grundriss) + 2, 0.15)
    alpha[-1] = 0.4
    kurve = energie_zeit_kurve(
        [Quelle(QUELLE)], PUNKTE, unser_raum(grundriss, alpha, streu), 20_000, spiegelordnung=3
    )

    fremd = pra_raum(grundriss, alpha, streu)
    fremd.set_ray_tracing(n_rays=60_000, receiver_radius=0.5)
    np.random.seed(1)  # noqa: NPY002, pyroomacoustics nutzt den globalen Generator
    fremd.compute_rir()
    # Impulsantworten (40 Abtastwerte Filterlaufzeit) zu Energie je Millisekunde summieren
    schritt = FS // 1000
    laenge = max(len(h[0]) for h in fremd.rir) // schritt * schritt
    energie = np.zeros((len(PUNKTE), laenge))
    for zeile, (h,) in zip(energie, fremd.rir, strict=True):
        h = h[40 : 40 + laenge]
        zeile[: len(h)] = h**2
    energie = energie.reshape(len(PUNKTE), -1, schritt).sum(axis=2)
    fremde_kurve = EnergieZeitKurve(
        np.repeat(energie[:, :, None], 28, axis=2), 1e-3, kurve.beginn_s, 0.0
    )

    k, f = kennwerte(kurve), kennwerte(fremde_kurve)
    assert k.t30_s[:, band].mean() == pytest.approx(f.t30_s[:, band].mean(), rel=0.03)
    assert k.c80_db[:, band].mean() == pytest.approx(f.c80_db[:, band].mean(), abs=0.5)
    # Pegel relativ zum Freifeld in 1 m Abstand (Quelle: 94 dB)
    pegel = kurve.terzpegel_db()[:, band] - 94
    assert pegel.mean() == pytest.approx(np.mean(10 * np.log10(energie.sum(axis=1))), abs=0.3)
