# SPDX-License-Identifier: GPL-3.0-or-later
"""Breitband-Impulsantwort gegen die Messung im Seminarraum BRAS CR2 (50 Hz bis 8 kHz).

Aufruf: python validierung/bras_breitband.py [initial|fitted] [Strahlen] [Ordner fuer WAV-Dateien]

Daten wie in bras.py. Die FDTD rechnet hier einmal mit dem Mittel der Absorptionsgrade bis
250 Hz, anders als bras_bass.py (eine Rechnung je Terz). Quelle ist durchgehend die
Mitteltoneinheit.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import bras
import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import Quelle
from raumakustik.impulsantwort import breitband_impulsantwort
from raumakustik.kennwerte import kennwerte
from raumakustik.messung import kurve_aus_impulsantworten

SZENE = bras.CR2
BAENDER = slice(4, 27)  # 50 Hz bis 8 kHz


def simulation(aufgabe):
    ordner, satz, strahlen, quelle = aufgabe
    raum = bras.raum(ordner, SZENE, satz)
    return breitband_impulsantwort(
        [Quelle(SZENE.quellen_m[quelle])], SZENE.punkte_m, raum, SZENE.dauer_s, strahlen=strahlen,
        radius_m=SZENE.radius_m, punkte_je_wellenlaenge=14, luft=SZENE.luft, kerne=4, seed=quelle,
    )  # fmt: skip


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    satz = sys.argv[1] if len(sys.argv) > 1 else "fitted"
    strahlen = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    with ProcessPoolExecutor(2) as pool:
        antworten = list(pool.map(simulation, [(ordner, satz, strahlen, q) for q in (0, 1)]))
    if len(sys.argv) > 3:
        for q, antwort in enumerate(antworten, 1):
            for p in range(len(SZENE.punkte_m)):
                antwort.speichere_wav(Path(sys.argv[3], f"CR2_{satz}_LS{q}_MP{p + 1}.wav"), p)
    druck = np.concatenate([a.druck_pa for a in antworten])
    sim = kennwerte(kurve_aus_impulsantworten(druck, antworten[0].abtastrate_hz))
    mess = bras.messung(ordner, SZENE)
    print(f"BRAS CR2, Breitband-Impulsantwort, Materialsatz {satz}, {strahlen} Strahlen je Terz")
    print("  f/Hz | T20/s Mess.  Sim. | EDT/s Mess.  Sim. | C80/dB Mess.  Sim.")
    zeilen = [
        [np.nanmean(getattr(k, n), axis=0)[BAENDER] for k in (mess, sim)]
        for n in ("t20_s", "edt_s", "c80_db")
    ]
    for i, f in enumerate(TERZ_MITTENFREQUENZEN[BAENDER]):
        (t, ts), (e, es), (c, cs) = ((m[i], s[i]) for m, s in zeilen)
        print(
            f"{f:6g} |      {t:5.2f} {ts:5.2f} |      {e:5.2f} {es:5.2f} |      {c:6.1f} {cs:5.1f}"
        )


if __name__ == "__main__":
    main()
