# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatterechos: Vergleich mit einem Hoerversuch und Nachhall gegen Eyring (rund 15 s).

Hoerversuch: A. Esselun, Bachelorarbeit HAW Hamburg 2015, Tabellen 3.1 und A.4 (Klatschen,
"flatternd" von 1 bis 5, 15 Personen). Raum 6 x 5 x 2,4 m, alle Flaechen ohne Streuung.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from raumakustik import Luft, Material, flatterechos, quader
from raumakustik import flatterecho as modul

VERSUCH = {
    0.0: 4.00,
    0.05: 3.13,
    0.1: 2.67,
    0.15: 2.33,
    0.2: 2.13,
    0.25: 1.87,
    0.3: 1.60,
    0.5: 1.47,
}
SAELE = {  # 20 x 12 x 8 m; Laengswaende, uebrige Flaechen (Absorption, Streuung)
    "harte glatte Längswände": ((0.03, 0.05), (0.4, 0.6)),
    "halliger Saal": ((0.03, 0.05), (0.1, 0.6)),
}
SEEDS = (0, 1, 2)


def hoerversuch(alpha):
    wand, rest = Material("Wand", alpha), Material("Rest", 0.5 if alpha == 0.5 else 0.6)
    raum = quader(6, 5, 2.4, [wand, rest, wand, rest, rest, rest])
    werte = []
    for seed in SEEDS:
        funde = flatterechos(raum, ab_db=-60, seed=seed)
        werte.append(next(f.hervortreten_db for f in funde if abs(f.abstand_m - 5) < 0.01))
    return werte


def gegen_eyring(name):
    (wand, rest), luft = SAELE[name], Luft()
    wand, rest = Material("Wand", *wand), Material("Rest", *rest)
    raum = quader(20, 12, 8, [wand, rest, wand, rest, rest, rest])
    c, terz = luft.schallgeschwindigkeit_m_s, 14
    verlust = float(luft.daempfung_db_m(500.0)) * c
    nachhall = 1 / (1 / modul._nachhall_waende(raum)[terz] + verlust / 60)
    pausen = modul._pausen_db(raum, luft, np.array([10, 6, 4]), 12.0, 7, terz, 30_000, 0)
    return pausen - modul._nachhall_db(np.arange(1, 8), 24 / c, nachhall, raum.volumen_m3, c)


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool:
        versuch, saele = pool.map(hoerversuch, VERSUCH), pool.map(gegen_eyring, SAELE)
        print("Absorptionsgrad  Bewertung  hervortreten_db (Streuung)")
        mittel = []
        for (alpha, note), werte in zip(VERSUCH.items(), versuch, strict=True):
            mittel.append(np.mean(werte))
            print(f"{alpha:15.2f} {note:10.2f} {mittel[-1]:10.1f} ({np.ptp(werte):.1f})")
        rang = [np.argsort(np.argsort(x)) for x in (list(VERSUCH.values()), mittel)]
        print(f"Rangkorrelation {np.corrcoef(*rang)[0, 1]:.2f}")
        print("Nachhall in den Pausen minus Eyring, dB, nach 1 bis 7 Umläufen")
        for name, werte in zip(SAELE, saele, strict=True):
            print(f"  {name:25}", *(f"{w:5.1f}" for w in werte))
