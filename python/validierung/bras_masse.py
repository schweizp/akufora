# SPDX-License-Identifier: GPL-3.0-or-later
"""Stimmen Positionen und Raummasse von BRAS CR2 mit den Messungen ueberein?

Aufruf: python validierung/bras_masse.py (rund 1,5 Minuten), Daten wie in bras.py.

1. Weg des Direktschalls aus der Messung gegen den Abstand im Modell, Hochtoeneinheit der Quelle.
2. FDTD mit verkleinertem Raum gegen die gemessenen Spektren; Positionen und Boden bleiben.
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import bras
import bras_bass
import numpy as np
from bras_wand import BEREICHE, DAUER_S, FREQUENZEN, vergleich
from scipy.signal import butter, hilbert, sosfiltfilt

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen
from raumakustik.fdtd import wellenantwort
from raumakustik.geometrie import Polygon, Raum

SZENE = bras.CR2
HOCHTOENER_Z_M = 1.023
FAELLE = {
    "wie BRAS": (1, 1, 1),
    "x -1,2 %": (0.988, 1, 1),
    "y -1,2 %": (1, 0.988, 1),
    "z -1,2 %": (1, 1, 0.988),
    "alle -1,2 %": (0.988, 0.988, 0.988),
}


def direktschallweg_m(h: np.ndarray, abtastrate: float, weg_modell_m, c_m_s: float) -> np.ndarray:
    """Weg des Direktschalls je Impulsantwort (N, T): erstes Maximum der Huellkurve 5-12 kHz.

    Gesucht wird bis 2,5 ms nach der im Modell erwarteten Ankunft; Nebenmaxima unter 40 % des
    groessten Werts gelten als Vorschwinger.
    """
    filter_ = butter(3, (5000, 12000), "band", fs=abtastrate, output="sos")
    huelle = np.abs(hilbert(sosfiltfilt(filter_, h, axis=1), axis=1))
    wege = []
    for zeile, weg in zip(huelle, weg_modell_m, strict=True):
        v = zeile[: int((weg / c_m_s + 0.0025) * abtastrate)]
        spitze = (v[1:-1] >= v[:-2]) & (v[1:-1] > v[2:]) & (v[1:-1] > 0.4 * v.max())
        wege.append((np.flatnonzero(spitze)[0] + 1) / abtastrate * c_m_s)
    return np.array(wege)


def spektrum(aufgabe) -> np.ndarray:
    """Betrag der Uebertragungsfunktion (5, F) fuer Fall und Quelle; Absorption der 100-Hz-Terz."""
    ordner, fall, quelle = aufgabe
    raum = bras_bass.raum_fuer_band(ordner, "fitted", 7)
    raum = Raum([Polygon(f.ecken_m * FAELLE[fall], f.material, f.name) for f in raum.flaechen])
    x, y, _ = SZENE.quellen_m[quelle]
    antwort = wellenantwort(
        (x, y, bras_bass.SUBWOOFER_Z_M), SZENE.punkte_m, raum, DAUER_S, 250.0, 14, SZENE.luft,
        kerne=2,
    )  # fmt: skip
    return np.abs(antwort.uebertragung(FREQUENZEN))


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    abtastrate, h = bras.impulsantworten(ordner, SZENE)
    c = SZENE.luft.schallgeschwindigkeit_m_s
    modell = np.array(
        [np.linalg.norm(np.subtract((x, y, HOCHTOENER_Z_M), p))
         for x, y, _ in SZENE.quellen_m for p in SZENE.punkte_m]
    )  # fmt: skip
    weg = direktschallweg_m(h[:, :8192], abtastrate, modell, c)
    print("Direktschallweg gemessen minus Modell in cm, MP1 bis MP5")
    for q in (0, 1):
        print(
            f"  Quelle {q + 1}:", *(f"{d:+4.0f}" for d in 100 * (weg - modell)[5 * q : 5 * q + 5])
        )

    h = h[:, : int(DAUER_S * abtastrate)]
    zeit = np.arange(h.shape[1]) / abtastrate
    mess = np.abs(h @ np.exp(-2j * np.pi * np.outer(zeit, FREQUENZEN)))
    with ProcessPoolExecutor(6) as pool:
        alle = list(pool.map(spektrum, [(ordner, n, q) for n in FAELLE for q in (0, 1)]))
    baender = range(4, 9)  # 50 bis 125 Hz
    print("Versatz der Moden, Korrelation damit und ohne; je " + ", ".join(
        f"{von}-{bis} Hz" for von, bis in BEREICHE
    ) + "; Korrelation der Terzpegel je Position 50 bis 125 Hz")  # fmt: skip
    for i, name in enumerate(FAELLE):
        sim = np.concatenate(alle[2 * i : 2 * i + 2])
        db = [20 * np.log10(np.maximum(x, 1e-12)) for x in (mess, sim)]
        werte = (vergleich(*db, *b) for b in BEREICHE)
        terz = []
        for b in baender:
            unten, oben = bandgrenzen(exakte_mittenfrequenzen()[b])
            im_band = (unten <= FREQUENZEN) & (oben > FREQUENZEN)
            p = [np.log10(np.mean(x[:, im_band] ** 2, axis=1)) for x in (mess, sim)]
            terz.append(np.corrcoef(*p)[0, 1])
        print(f"  {name:12}" + " | ".join(f"{v:+.2f} % {r:.2f} {r0:.2f}" for v, r, r0 in werte)
              + " | " + " ".join(f"{r:.2f}" for r in terz))  # fmt: skip


if __name__ == "__main__":
    main()
