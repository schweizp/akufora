# SPDX-License-Identifier: GPL-3.0-or-later
"""Kreuzvergleich mit pyroomacoustics (MIT), das nur in den Tests genutzt wird."""

from functools import partial

import numpy as np
import pytest

from raumakustik import raytracing
from raumakustik.direktschall import Quelle
from raumakustik.geometrie import Material, extrusion, quader
from raumakustik.kennwerte import kennwerte, seitenschallgrad
from raumakustik.luft import Luft
from raumakustik.raytracing import EnergieZeitKurve, energie_zeit_kurve
from raumakustik.spiegelquellen import _anteile, spiegelquellen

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


def fremde_kurven(grundriss, alpha, streu, beginn_s):
    """Energie je Millisekunde aus pyroomacoustics, Mittel ueber mehrere Laeufe.

    Dessen Ray Tracing laesst sich nicht mit einem Seed festlegen; C80 streut je Lauf um 0,1 dB.
    """
    schritt, schritte, laeufe = FS // 1000, 2000, 8
    energie = np.zeros((len(PUNKTE), schritte * schritt))
    for _ in range(laeufe):
        fremd = pra_raum(grundriss, alpha, streu)
        fremd.set_ray_tracing(n_rays=60_000, receiver_radius=0.5)
        fremd.compute_rir()
        for zeile, (h,) in zip(energie, fremd.rir, strict=True):
            h = h[40 : 40 + energie.shape[1]]  # 40 Abtastwerte Filterlaufzeit
            zeile[: len(h)] += h**2 / laeufe
    energie = energie.reshape(len(PUNKTE), schritte, schritt).sum(axis=2)
    return EnergieZeitKurve(np.repeat(energie[:, :, None], 28, axis=2), 1e-3, beginn_s, 0.0)


@pytest.mark.parametrize(
    ("grundriss", "streu"),
    [(QUADER, 0.1), (QUADER, 0.3), (QUADER, 0.8), (L_FORM, 0.3)],
    ids=["quader_0.1", "quader_0.3", "quader_0.8", "l_form_0.3"],
)
def test_nachhall_und_klarheit(grundriss, streu, monkeypatch):
    # Hybridverfahren beider Programme, absorbierende Decke; Mittel ueber vier Hoerplaetze.
    # Verglichen wird das 40-Hz-Band, dort spielt unsere Luftdaempfung keine Rolle.
    # pyroomacoustics kennt keine Beugung; an der Ecke des L-Raums macht sie hier rund 0,4 dB aus.
    monkeypatch.setattr(raytracing, "_anteile", partial(_anteile, beugung="keine"))
    band = 3
    alpha = np.full(len(grundriss) + 2, 0.15)
    alpha[-1] = 0.4
    kurve = energie_zeit_kurve(
        [Quelle(QUELLE)], PUNKTE, unser_raum(grundriss, alpha, streu), 20_000, spiegelordnung=3
    )

    fremd = fremde_kurven(grundriss, alpha, streu, kurve.beginn_s)

    k, f = kennwerte(kurve), kennwerte(fremd)
    assert k.t30_s[:, band].mean() == pytest.approx(f.t30_s[:, band].mean(), rel=0.03)
    # C80 weicht systematisch um 0,2 bis 0,35 dB ab, die Reststreuung betraegt rund 0,05 dB.
    assert k.c80_db[:, band].mean() == pytest.approx(f.c80_db[:, band].mean(), abs=0.6)
    # Pegel relativ zum Freifeld in 1 m Abstand (Quelle: 94 dB)
    pegel = kurve.terzpegel_db()[:, band].mean() - 94
    pegel_fremd = np.mean(10 * np.log10(fremd.energie_pa2[:, :, band].sum(axis=1)))
    assert pegel == pytest.approx(pegel_fremd, abs=0.3)


def test_seitenschallgrad_wie_spiegelquellen_von_pyroomacoustics():
    """LF aus allen Spiegelquellen von pyroomacoustics gegen Spiegelquellen und Ray Tracing."""
    masse, quelle = (22, 14, 9), np.array([3.0, 7.0, 2.0])
    plaetze = np.array([(12, 9, 2), (17, 5, 2), (9, 4, 2.5)], dtype=float)
    c, terz = Luft().schallgeschwindigkeit_m_s, 10
    fremd = pra.ShoeBox(masse, fs=16000, materials=pra.Material(0.25), max_order=12)
    fremd.set_sound_speed(c)
    fremd.add_source(quelle)
    fremd.add_microphone_array(plaetze.T)
    fremd.image_source_model()
    bilder, daempfung = fremd.sources[0].images.T, fremd.sources[0].damping[0]
    soll = []
    for platz in plaetze:
        her = platz - bilder
        weg = np.linalg.norm(her, axis=1)
        zeit = (weg - weg.min()) / c
        blick = (quelle - platz)[:2] / np.linalg.norm((quelle - platz)[:2])
        quer = (her[:, 1] * blick[0] - her[:, 0] * blick[1]) / weg
        energie = (daempfung / weg) ** 2
        frueh = zeit <= 0.08
        soll.append(np.sum((energie * quer**2)[frueh & (zeit > 0.005)]) / np.sum(energie[frueh]))
    kurve = energie_zeit_kurve(
        [Quelle(quelle)], plaetze, quader(*masse, Material("x", 0.25)), strahlen=60_000,
        dauer_s=0.4, blick_m=quelle, baender=[terz],
    )  # fmt: skip
    assert seitenschallgrad(kurve)[:, terz] == pytest.approx(soll, abs=0.005)
