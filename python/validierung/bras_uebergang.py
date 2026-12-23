# SPDX-License-Identifier: GPL-3.0-or-later
"""Uebergang zwischen FDTD und geometrischer Akustik in BRAS CR2 (50 bis 500 Hz).

Aufruf: python validierung/bras_uebergang.py [initial|fitted] [Strahlen]

Zwei Breitband-Impulsantworten je Quelle: eine bis 500 Hz nur aus der FDTD, eine ab 50 Hz nur aus
Spiegelquellen und Ray Tracing. Beide laufen durch dieselbe Auswertung wie die Messung. Daraus
folgt die Abweichung fuer jede Uebergangsfrequenz, ohne neu zu rechnen: darunter gelten die Werte
der FDTD, darueber die der Geometrie. Daten wie in bras.py; Quelle ist die Mitteltoneinheit.
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import bras
import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import Quelle
from raumakustik.impulsantwort import breitband_impulsantwort
from raumakustik.kennwerte import kennwerte
from raumakustik.messung import kurve_aus_impulsantworten

SZENE = bras.CR2
BAENDER = np.arange(4, 15)  # 50 bis 500 Hz
# Obere Grenze der FDTD in Hz und Punkte je Wellenlaenge dort: 630 Hz laesst bis 500 Hz nur die
# FDTD uebrig (10 Punkte je Wellenlaenge bei 500 Hz), 40 Hz ab 50 Hz nur die Geometrie
VERFAHREN = {"FDTD": (630.0, 8.0), "Geometrie": (40.0, 14.0)}


def _rechne(aufgabe) -> tuple[np.ndarray, int]:
    ordner, satz, strahlen, quelle, verfahren = aufgabe
    f_max, punkte = VERFAHREN[verfahren]
    antwort = breitband_impulsantwort(
        [Quelle(SZENE.quellen_m[quelle])], SZENE.punkte_m, bras.raum(ordner, SZENE, satz),
        SZENE.dauer_s, f_max, strahlen=strahlen, radius_m=SZENE.radius_m,
        punkte_je_wellenlaenge=punkte, luft=SZENE.luft, kerne=2, seed=quelle,
    )  # fmt: skip
    return antwort.druck_pa, antwort.abtastrate_hz


def auswertung(druck, abtastrate_hz) -> dict[str, np.ndarray]:
    """T20, EDT, C80 und Pegel relativ zum Mittel der Positionen, je (10, Baender)."""
    kurve = kurve_aus_impulsantworten(druck, abtastrate_hz)
    werte = kennwerte(kurve)
    pegel = 10 * np.log10(kurve.energie_pa2.sum(axis=1)[:, BAENDER])
    return {
        "T20": werte.t20_s[:, BAENDER],
        "EDT": werte.edt_s[:, BAENDER],
        "C80": werte.c80_db[:, BAENDER],
        "Pegel": pegel - pegel.mean(axis=0),
    }


def abweichung(mess: dict, sim: dict) -> np.ndarray:
    """Betrag der Abweichung des Raummittels je Band: T20 in %, EDT in %, C80 in dB (3, B)."""
    m, s = ([np.nanmean(x[n], axis=0) for n in ("T20", "EDT", "C80")] for x in (mess, sim))
    return np.array([100 * abs(s[0] / m[0] - 1), 100 * abs(s[1] / m[1] - 1), abs(s[2] - m[2])])


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (RAUMAKUSTIK_DATEN)")
    satz = sys.argv[1] if len(sys.argv) > 1 else "fitted"
    strahlen = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    aufgaben = [(ordner, satz, strahlen, q, v) for v in VERFAHREN for q in (0, 1)]
    with ProcessPoolExecutor(4) as pool:
        teile = list(pool.map(_rechne, aufgaben))
    sim = {
        v: auswertung(np.concatenate([teile[2 * i][0], teile[2 * i + 1][0]]), teile[0][1])
        for i, v in enumerate(VERFAHREN)
    }
    abtastrate, h = bras.impulsantworten(ordner, SZENE)
    mess = auswertung(h, abtastrate)
    f = np.array(TERZ_MITTENFREQUENZEN)[BAENDER]

    print(f"BRAS CR2, Uebergangsfrequenz, Materialsatz {satz}, {strahlen} Strahlen je Terz")
    print("Mittel der 10 Positionen (Messung / FDTD / Geometrie); Pegel: Fehler je Position in dB")
    for i in range(len(f)):
        zeile = f"{f[i]:5g} Hz"
        for n in ("T20", "EDT", "C80"):
            werte = [np.nanmean(x[n][:, i]) for x in (mess, sim["FDTD"], sim["Geometrie"])]
            zeile += f" | {n} " + " ".join(f"{w:5.2f}" for w in werte)
        fehler = [np.sqrt(np.mean((s["Pegel"][:, i] - mess["Pegel"][:, i]) ** 2))
                  for s in sim.values()]  # fmt: skip
        r = [np.corrcoef(s["Pegel"][:, i], mess["Pegel"][:, i])[0, 1] for s in sim.values()]
        zeile += " | Pegel " + " ".join(f"{w:4.1f}" for w in fehler)
        print(zeile + " Korr. " + " ".join(f"{w:5.2f}" for w in r))

    print("Mittlere Abweichung 50 bis 500 Hz, FDTD bis einschliesslich / Rest Geometrie")
    fdtd, geometrie = (abweichung(mess, sim[v]) for v in VERFAHREN)
    for n in range(4, len(f) + 1):
        t20, edt, c80 = np.concatenate([fdtd[:, :n], geometrie[:, n:]], axis=1).mean(axis=1)
        print(f"{f[n - 1]:5g} Hz: T20 {t20:5.1f} %, EDT {edt:5.1f} %, C80 {c80:4.2f} dB")


if __name__ == "__main__":
    main()
