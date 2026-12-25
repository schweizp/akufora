# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatterechos im Nachhall: Schwankung von T20 mit und ohne exakte Pendelwege.

Aufruf: python validierung/pendelwege.py (rund 1 Minute; der Messraum Arni nur mit Daten, siehe
arni_laden.py)

Jeder Raum wird mit SEEDS verschiedenen Zufallszahlen gerechnet. Die Mittelwerte muessen
uebereinstimmen, die Standardabweichung soll mit Pendelwegen kleiner sein. 1 kHz.
"""

from concurrent.futures import ProcessPoolExecutor

import arni
import arni_laden
import numpy as np

from raumakustik import Material, Quelle, energie_zeit_kurve, kennwerte, mit_materialien, quader

SEEDS = 16
STRAHLEN = 10_000
TERZ = 17
GLATT, REST = Material("Wand", 0.03, 0.05), Material("Rest", 0.4, 0.6)
FAELLE = {
    "Saal 20 x 12 x 8 m, Laengswaende hart": 0,
    "Quader 9 x 6 x 4 m, zwei Wandpaare": 0,
    "Arni Zustand 8, Streugrad 0,05": 0.05,
    "Arni Zustand 8, Streugrad 0,02": 0.02,
}


def aufbau(name):
    if name.startswith("Saal"):
        raum = quader(20, 12, 8, [GLATT, REST, GLATT, REST, REST, REST])
        return raum, (3, 5, 1.7), [(12, 7, 1.3), (16, 4, 1.3), (9, 9, 1.3)]
    if name.startswith("Quader"):
        stoffe = [Material(f"{a}", a, 0.1) for a in (0.05, 0.6, 0.05, 0.5, 0.1, 0.7)]
        return quader(9, 6, 4, stoffe), (2, 2, 1.5), [(6.5, 4, 1.3), (4, 3, 1.6)]
    offen = arni_laden.zustaende(arni_laden.ordner())[8]
    alpha = {"Huelle": 0.1, "Element zu": 0.08, "Element offen": 0.95}  # rund wie kalibriert
    stoffe = {n: Material(n, a, FAELLE[name]) for n, a in alpha.items()}
    return mit_materialien(arni.raum(offen), stoffe), arni.QUELLE_M, arni.MIKROFONE_M


def t20(aufgabe) -> float:
    name, seed, mit = aufgabe
    raum, quelle, punkte = aufbau(name)
    kurve = energie_zeit_kurve(
        [Quelle(quelle)], punkte, raum, STRAHLEN, radius_m=0.4, dauer_s=2.5, baender=[TERZ],
        seed=seed, kerne=1, mit_pendelwegen=mit,
    )  # fmt: skip
    return float(np.nanmean(kennwerte(kurve).t20_s[:, TERZ]))


def main():
    ordner = arni_laden.ordner()
    mit_arni = ordner is not None and (ordner / "combinations_setup.csv").exists()
    namen = [n for n in FAELLE if mit_arni or not n.startswith("Arni")]
    aufgaben = [(n, s, m) for n in namen for m in (False, True) for s in range(SEEDS)]
    with ProcessPoolExecutor(8) as pool:
        werte = np.array(list(pool.map(t20, aufgaben))).reshape(len(namen), 2, SEEDS)
    print(f"{'':40}ohne Pendelwege     mit Pendelwegen   (T20 in s)")
    for name, w in zip(namen, werte, strict=True):
        teile = [f"{x.mean():.3f} +- {x.std(ddof=1):.3f}" for x in w]
        print(f"{name:40}{teile[0]:20}{teile[1]}")


if __name__ == "__main__":
    main()
