# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechenzeit und Arbeitsspeicher der FDTD in grossen Saelen.

Aufruf: python validierung/fdtd_aufwand.py [Volumen in m3 ...] (ohne Angabe 1000, 4000 und 12000)

Faecherfoermiger Saal mit Satteldach, Buehne, Rang und frequenzabhaengigen Waenden. Gemessen werden
der Aufbau des Gitters und SCHRITTE Zeitschritte; daraus folgt die Zeit fuer 1 s Nachhall. Der
Speicher ist der Hoechststand aller Felder, ohne Python und Bibliotheken (rund 0,1 GB).
"""

import argparse
import time
import tracemalloc

import numpy as np

from raumakustik.baukasten import Dach, Saal
from raumakustik.fdtd import _Wellenrechnung
from raumakustik.geometrie import Material, Raum

SCHRITTE = 60


def saal(volumen_m3: float, stuetzen: int = 0) -> Raum:
    """stuetzen: Zahl runder Saeulen (je 12 Flaechen) im Parkett, 2 m hoch bei 12.000 m3."""

    def verlauf(tief, hoch):
        return tuple(np.linspace(tief, hoch, 28))

    putz, holz = (
        Material("Putz", verlauf(0.02, 0.05), 0.1),
        Material("Holz", verlauf(0.25, 0.08), 0.1),
    )
    teppich = Material("Teppich", verlauf(0.03, 0.4), 0.1)
    s = (volumen_m3 / 12000) ** (1 / 3)
    umriss = np.array([(0, 6), (40, 0), (40, 34), (0, 28)]) * s
    bau = Saal(umriss, Dach(9 * s, 13 * s), teppich, putz, holz)
    bau.buehne(np.array([(0.5, 8), (8, 8), (8, 26), (0.5, 26)]) * s, 1.0, holz)
    rang = np.array([(32, 2), (39, 2), (39, 32), (32, 32)]) * s
    bau.rang("Rang", rang, (4 * s, 5 * s), 0.3, putz, teppich)
    reihe = int(np.ceil(np.sqrt(stuetzen)))
    for i in range(stuetzen):
        ort = np.array([10 + 20 * (i % reihe) / reihe, 8 + 18 * (i // reihe) / reihe]) * s
        bau.stuetze(f"Saeule {i}", ort, 0.4 * s, holz, 0.0, 2.0 * s, rund=True)
    return bau.raum()


def miss(volumen_m3: float, punkte_je_wellenlaenge: float = 10.0) -> dict[str, float]:
    raum = saal(volumen_m3)
    mitte = np.mean([f.ecken_m.mean(axis=0) for f in raum.flaechen], axis=0)
    tracemalloc.start()
    anfang = time.perf_counter()
    rechnung = _Wellenrechnung(
        raum, mitte + [[1, 1, 0]], 1.0, punkte_je_wellenlaenge=punkte_je_wellenlaenge
    )
    aufbau_s = time.perf_counter() - anfang
    spitze_aufbau = tracemalloc.get_traced_memory()[1]
    tracemalloc.reset_peak()
    je_sekunde = 1 / rechnung.dt
    zeit = []
    for schritte in (1, 1 + SCHRITTE):  # die Differenz enthaelt keine Vorbereitung
        rechnung.schritte = schritte
        anfang = time.perf_counter()
        rechnung.antwort(mitte)
        zeit.append(time.perf_counter() - anfang)
    spitze_schritte = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return {
        "Volumen m3": raum.volumen_m3,
        "Mio. Zellen": np.prod(rechnung.gitter.form) / 1e6,
        "Aufbau s": aufbau_s,
        "Vorbereitung s": zeit[0],
        "ms je Schritt": (zeit[1] - zeit[0]) / SCHRITTE * 1000,
        "min je s Nachhall": (zeit[1] - zeit[0]) / SCHRITTE * je_sekunde / 60,
        "Aufbau GB": spitze_aufbau / 1e9,
        "Schritte GB": spitze_schritte / 1e9,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("volumen", nargs="*", type=float, default=[1000, 4000, 12000])
    for nr, volumen in enumerate(parser.parse_args().volumen):
        werte = miss(volumen)
        if nr == 0:
            print(" | ".join(werte))
        print(" | ".join(f"{w:{len(n)}.2f}" for n, w in werte.items()), flush=True)
