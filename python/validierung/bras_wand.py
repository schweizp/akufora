# SPDX-License-Identifier: GPL-3.0-or-later
"""Verschieben mitschwingende Decken und Fenster die Raummoden in BRAS CR2 an die richtige Stelle?

Aufruf: python validierung/bras_wand.py (rund 2,5 Minuten), Daten wie in bras.py.

BRAS nennt weder Masse noch Aufbau der Decke; die Faelle sind Annahmen, keine Messwerte. Je Fall
wird die Frequenzachse der Simulation gestaucht, bis ihre Spektren am besten zur Messung passen.
Das entspricht einem gleichmaessig verkleinerten Raum.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import bras
import bras_bass
import numpy as np

from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Polygon, Raum, Schwinger

SZENE = bras.CR2
DECKE, FENSTER = "mat_CR2_ceiling", "mat_CR2_windows"
SCHEIBE = Schwinger(20, 20, 100)
FAELLE = {
    "starr": {},
    "Fenster 20 kg/m2, 20 Hz": {FENSTER: SCHEIBE},
    "Decke 5 kg/m2, 30 Hz": {DECKE: Schwinger(5, 30, 100)},
    "Decke 5 kg/m2, 60 Hz": {DECKE: Schwinger(5, 60, 100)},
    "Decke 10 kg/m2, 30 Hz": {DECKE: Schwinger(10, 30, 100)},
    "Decke 10 kg/m2, 45 Hz": {DECKE: Schwinger(10, 45, 100)},
    "Decke 10 kg/m2, 80 Hz": {DECKE: Schwinger(10, 80, 100)},
    "Decke 20 kg/m2, 30 Hz": {DECKE: Schwinger(20, 30, 100)},
    "Decke 10 kg/m2 + Fenster": {DECKE: Schwinger(10, 30, 100), FENSTER: SCHEIBE},
}
DAUER_S = 1.5
FREQUENZEN = np.arange(35, 185, 0.25)
BEREICHE = ((40, 75), (70, 115), (110, 175))
STAUCHUNG = np.arange(0.96, 1.0301, 0.0025)


def spektrum(aufgabe) -> np.ndarray:
    """Uebertragungsfunktion in dB (5, F) fuer Fall und Quelle; Absorption der 100-Hz-Terz."""
    ordner, fall, quelle = aufgabe
    raum = bras_bass.raum_fuer_band(ordner, "fitted", 7)
    stoffe = {
        f.material.name: replace(f.material, schwinger=FAELLE[fall].get(f.material.name))
        for f in raum.flaechen
    }
    raum = Raum([Polygon(f.ecken_m, stoffe[f.material.name], f.name) for f in raum.flaechen])
    x, y, _ = SZENE.quellen_m[quelle]
    antwort = wellenantwort(
        (x, y, bras_bass.SUBWOOFER_Z_M), SZENE.punkte_m, raum, DAUER_S, 250.0, 14, SZENE.luft,
        kerne=2, mittelung_hz=(50, 200),
    )  # fmt: skip
    return 20 * np.log10(np.abs(antwort.uebertragung(FREQUENZEN)))


def vergleich(mess, sim, von, bis) -> tuple[float, float, float]:
    """Beste Stauchung in % (positiv: Moden der Simulation zu tief), Korrelation mit und ohne."""
    f = FREQUENZEN[(FREQUENZEN >= von) & (FREQUENZEN < bis)]

    def ausschnitt(spektren, s=1.0):
        werte = np.array([np.interp(f * s, FREQUENZEN, zeile) for zeile in spektren])
        return (werte - werte.mean(axis=1, keepdims=True)).ravel()

    a = ausschnitt(mess)
    r = [np.corrcoef(a, ausschnitt(sim, s))[0, 1] for s in STAUCHUNG]
    i = int(np.argmax(r))
    return (1 - STAUCHUNG[i]) * 100, r[i], np.corrcoef(a, ausschnitt(sim))[0, 1]


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    abtastrate, h = bras.impulsantworten(ordner, SZENE)
    h = h[:, : int(DAUER_S * abtastrate)]
    zeit = np.arange(h.shape[1]) / abtastrate
    mess = 20 * np.log10(np.abs(h @ np.exp(-2j * np.pi * np.outer(zeit, FREQUENZEN))))
    with ProcessPoolExecutor(6) as pool:
        alle = list(pool.map(spektrum, [(ordner, n, q) for n in FAELLE for q in (0, 1)]))
    print("Versatz der Moden, Korrelation damit, Korrelation ohne; je " + ", ".join(
        f"{von}-{bis} Hz" for von, bis in BEREICHE
    ))  # fmt: skip
    for i, name in enumerate(FAELLE):
        sim = np.concatenate(alle[2 * i : 2 * i + 2])
        werte = (vergleich(mess, sim, *b) for b in BEREICHE)
        print(f"{name:26}" + " | ".join(f"{v:+.2f} % {r:.2f} {r0:.2f}" for v, r, r0 in werte))


if __name__ == "__main__":
    main()
