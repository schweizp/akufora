# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechenzeit der ganzen Simulation eines grossen Saals mit vielen Flaechen, je Stufe.

Aufruf: python validierung/gesamtzeit.py [--stuetzen 150] [--stufen direkt spiegel strahlen wellen]

Saal wie in fdtd_aufwand.py mit 12.500 m3, dazu runde Stuetzen mit je 12 Flaechen: 150 ergeben rund
2.000 Flaechen. Eine Quelle, 100 Hoerplaetze, 20.000 Strahlen, Spiegelquellen bis zur 2. Ordnung.
Ziel des Pflichtenhefts: unter 10 Minuten fuer alles.
"""

import argparse
import time

import numpy as np
from fdtd_aufwand import saal

from raumakustik.direktschall import Quelle, terzpegel
from raumakustik.fdtd import wellenfeld
from raumakustik.raytracing import energie_zeit_kurve
from raumakustik.spiegelquellen import spiegelquellen

QUELLE = Quelle((5.0, 17.0, 3.5), 94.0)


def hoerplaetze(raum, anzahl: int = 100) -> np.ndarray:
    """Gleichmaessig ueber das Parkett verteilt, mit Abstand zu den Stuetzen."""
    x, y = np.meshgrid(np.linspace(10.0, 30.0, 40), np.linspace(8.0, 26.0, 36))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.full(x.size, 1.3)])
    punkte = punkte[np.min([f.entfernung_m(punkte) for f in raum.flaechen], axis=0) > 0.51]
    return punkte[np.linspace(0, len(punkte) - 1, anzahl).astype(int)]


def stufen(raum, punkte):
    return {
        "direkt": lambda: terzpegel([QUELLE], punkte),
        "spiegel": lambda: spiegelquellen(QUELLE, punkte, raum, 2),
        "strahlen": lambda: energie_zeit_kurve(
            [QUELLE], punkte, raum, spiegelordnung=2, mit_spiegelquellen=False, radius_m=0.5
        ),
        "wellen": lambda: wellenfeld([QUELLE], punkte, raum),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stuetzen", type=int, default=150)
    parser.add_argument("--stufen", nargs="*", default=["direkt", "spiegel", "strahlen", "wellen"])
    angaben = parser.parse_args()
    raum = saal(12000, angaben.stuetzen)
    punkte = hoerplaetze(raum)
    print(f"{len(raum.flaechen)} Flaechen, {raum.volumen_m3:.0f} m3", flush=True)
    alle = stufen(raum, punkte)
    summe = 0.0
    for name in angaben.stufen:
        anfang = time.perf_counter()
        alle[name]()
        dauer = time.perf_counter() - anfang
        summe += dauer
        print(f"{name:9s} {dauer:7.1f} s", flush=True)
    print(f"{'Summe':9s} {summe:7.1f} s")
