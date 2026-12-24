# SPDX-License-Identifier: GPL-3.0-or-later
"""Echo-Kriterium aus dem Ray Tracing gegen eine genaue Impulsantwort, und die noetige Strahlenzahl.

Die Impulsantwort besteht aus Direktschall und Spiegelquellen mit Phase, der Nachhall ist Rauschen
mit der Energie des Ray Tracings. Aufruf: python validierung/echo_kriterium.py (rund 1 Minute)
"""

import warnings

import numpy as np

from raumakustik import Impulsantwort, Luft, Material, Quelle, echo_kriterium, niere, quader
from raumakustik.echo import ARTEN, noetige_strahlen
from raumakustik.impulsantwort import _nachhall, _spiegelschall
from raumakustik.raytracing import energie_zeit_kurve

ABTASTRATE_HZ, DAUER_S = 16_000, 1.2
SAELE = (((30, 18, 10), 0.12), ((45, 20, 12), 0.35))  # Masse in m, Absorptionsgrad


def aufbau(masse, alpha):
    laenge, breite, _ = masse
    x, y = np.meshgrid(np.linspace(5, laenge - 3, 6), np.linspace(3, breite - 3, 4))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.full(x.size, 1.5)])
    quelle = Quelle((2, breite / 2 - 1, 4), 90, richtcharakteristik=niere)
    return quader(*masse, Material("Wand", alpha, 0.2)), [quelle], punkte


def kurve(saal, strahlen, radius_m, **angaben):
    raum, quellen, punkte = saal
    return energie_zeit_kurve(
        quellen, punkte, raum, strahlen, 2, radius_m, DAUER_S, seed=1, **angaben
    )


def impulsantwort(saal, strahlen: int) -> Impulsantwort:
    raum, quellen, punkte = saal
    laenge = round(DAUER_S * ABTASTRATE_HZ)
    f = np.fft.rfftfreq(laenge, 1 / ABTASTRATE_HZ)
    nachhall = kurve(saal, strahlen, 1.0, mit_spiegelquellen=False)
    rng = np.random.default_rng(1)
    spektrum = _nachhall(nachhall, list(range(12, 25)), laenge, ABTASTRATE_HZ, rng)
    hoch = (f > 300) & (f < 6000)
    spektrum[:, hoch] += _spiegelschall(quellen, punkte, raum, 2, f[hoch], Luft())
    return Impulsantwort(np.fft.irfft(spektrum, laenge), ABTASTRATE_HZ, 250.0)


def main():
    for masse, alpha in SAELE:
        saal = aufbau(masse, alpha)
        print(f"\nSaal {masse} m, Absorptionsgrad {alpha}, 24 Plaetze")
        genau = impulsantwort(saal, 100_000)
        soll = {art: echo_kriterium(genau, art)[0] for art in ARTEN}
        faelle = [(noetige_strahlen(np.prod(masse), r), r) for r in (1.0, 0.7)]
        for strahlen, radius_m in (*faelle, (20_000, 0.4), (5_000, 0.4)):
            ist = kurve(saal, strahlen, radius_m)
            noetig = noetige_strahlen(np.prod(masse), radius_m)
            zeile = f"{strahlen:7d} Strahlen, {radius_m} m (noetig {noetig:6d}):"
            for art, a in ARTEN.items():
                abw = echo_kriterium(ist, art)[0] - soll[art]
                alarm = np.sum((abw + soll[art] > a.grenze) & (soll[art] <= a.grenze))
                zeile += (
                    f"  {art}: im Mittel {abw.mean():+.2f}, hoechstens {np.abs(abw).max():.2f}, "
                    f"Fehlalarme {alarm}"
                )
            print(zeile)


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    main()
