# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechenzeit der ganzen Simulation eines grossen Saals mit vielen Flaechen, je Stufe.

Aufruf: python validierung/gesamtzeit.py [--stuetzen 150] [--stufen direkt spiegel strahlen wellen]
    [--anlage] [--publikum]

Saal wie in fdtd_aufwand.py mit 12.500 m3, dazu runde Stuetzen mit je 12 Flaechen: 150 ergeben rund
2.000 Flaechen. Eine Kugelquelle, mit --anlage zwei Tops (Niere) und zwei Subwoofer mit Weiche.
Mit --publikum streuen Parkett und Rang wie besetzte Stuhlreihen, je Terz verschieden.
100 Hoerplaetze, 20.000 Strahlen, Spiegelquellen bis zur 2. Ordnung.
Ziel des Pflichtenhefts: unter 10 Minuten fuer alles.
"""

import argparse
import time
from dataclasses import replace

import numpy as np
from fdtd_aufwand import saal

from raumakustik.direktschall import Quelle, niere, terzpegel
from raumakustik.fdtd import wellenfeld
from raumakustik.filter import Hochpass, Tiefpass
from raumakustik.geometrie import Raum
from raumakustik.materialien import STREUGRAD_PUBLIKUM, _terzwerte
from raumakustik.raytracing import energie_zeit_kurve
from raumakustik.spiegelquellen import terzpegel_mit_reflexionen

QUELLE = Quelle((5.0, 17.0, 3.5), 94.0)
ANLAGE = [
    Quelle((5, 10, 5), azimut_grad=10, richtcharakteristik=niere, filter=Hochpass(90, 4)),
    Quelle((5, 24, 5), azimut_grad=-10, richtcharakteristik=niere, filter=Hochpass(90, 4)),
    Quelle((6, 11, 1.5), 100.0, filter=Tiefpass(90, 4), verzoegerung_s=0.004),
    Quelle((6, 23, 1.5), 100.0, filter=Tiefpass(90, 4), verzoegerung_s=0.004),
]


def hoerplaetze(raum, anzahl: int = 100) -> np.ndarray:
    """Gleichmaessig ueber das Parkett verteilt, mit Abstand zu den Stuetzen."""
    x, y = np.meshgrid(np.linspace(10.0, 30.0, 40), np.linspace(8.0, 26.0, 36))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.full(x.size, 1.3)])
    punkte = punkte[np.min([f.entfernung_m(punkte) for f in raum.flaechen], axis=0) > 0.51]
    return punkte[np.linspace(0, len(punkte) - 1, anzahl).astype(int)]


def mit_publikum(raum: Raum) -> Raum:
    streugrad = _terzwerte(STREUGRAD_PUBLIKUM)
    return Raum(
        [
            replace(f, material=replace(f.material, streugrad=streugrad))
            if f.material.name == "Teppich"
            else f
            for f in raum.flaechen
        ]
    )


def stufen(quellen, raum, punkte):
    return {
        "direkt": lambda: terzpegel(quellen, punkte),
        "spiegel": lambda: terzpegel_mit_reflexionen(quellen, punkte, raum, 2),
        "strahlen": lambda: energie_zeit_kurve(
            quellen, punkte, raum, spiegelordnung=2, mit_spiegelquellen=False, radius_m=0.5
        ),
        "wellen": lambda: wellenfeld(quellen, punkte, raum),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stuetzen", type=int, default=150)
    parser.add_argument("--stufen", nargs="*", default=["direkt", "spiegel", "strahlen", "wellen"])
    parser.add_argument("--anlage", action="store_true")
    parser.add_argument("--publikum", action="store_true")
    angaben = parser.parse_args()
    raum = saal(12000, angaben.stuetzen)
    if angaben.publikum:
        raum = mit_publikum(raum)
    punkte = hoerplaetze(raum)
    print(f"{len(raum.flaechen)} Flaechen, {raum.volumen_m3:.0f} m3", flush=True)
    alle = stufen(ANLAGE if angaben.anlage else [QUELLE], raum, punkte)
    summe = 0.0
    for name in angaben.stufen:
        anfang = time.perf_counter()
        alle[name]()
        dauer = time.perf_counter() - anfang
        summe += dauer
        print(f"{name:9s} {dauer:7.1f} s", flush=True)
    print(f"{'Summe':9s} {summe:7.1f} s")
