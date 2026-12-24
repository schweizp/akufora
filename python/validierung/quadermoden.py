# SPDX-License-Identifier: GPL-3.0-or-later
"""Nachhallzeit im Bass: exakte Loesung im Quader gegen FDTD, Ray Tracing und Sabine.

Aufruf: python validierung/quadermoden.py (rund 1 Minute, ohne Messdaten)

Fuer einen Quader mit lokal reagierenden Waenden reeller Admittanz zerfaellt die Wellengleichung in
drei eindimensionale Probleme. Das Schallfeld ist die Summe ueber alle gedaempften Raummoden, ohne
Gitter und ohne Annahme eines diffusen Schallfelds. Sabine und Ray Tracing setzen voraus, dass der
Schall alle Waende gleich oft und aus allen Richtungen trifft.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import Quelle
from raumakustik.fdtd import admittanz_aus_absorption, wellenantwort
from raumakustik.geometrie import Material, quader
from raumakustik.impulsantwort import Impulsantwort
from raumakustik.kennwerte import kennwerte
from raumakustik.luft import Luft
from raumakustik.raytracing import energie_zeit_kurve
from raumakustik.statistik import SABINE_KONSTANTE

ABTASTRATE_HZ = 1000
BAENDER = slice(2, 11)  # 31,5 bis 200 Hz
# Name: Masse in m, Absorptionsgrad (x-Waende, y-Waende, Boden, Decke), Dauer in s
FAELLE = {
    "Seminarraum 8,4 x 6,7 x 2,6 m, ueberall 0,06": ((8.4, 6.7, 2.6), (0.06,) * 4, 5.0),
    "Saal 18 x 12 x 6 m, ueberall 0,12": ((18.0, 12.0, 6.0), (0.12,) * 4, 4.5),
    "Saal 18 x 12 x 6 m, Boden 0,5, sonst 0,06": (
        (18.0, 12.0, 6.0), (0.06, 0.06, 0.5, 0.06), 6.0,
    ),
}  # fmt: skip


def _eine_richtung(laenge_m, orte_m, wellenzahl, admittanzen, anzahl):
    """Quadrat der Wellenzahl jeder Mode und Produkt der normierten Werte an zwei Orten, (N, F).

    Randbedingung: p' = a*p am Anfang und p' = -a*p am Ende mit a = j*k*Admittanz.
    """
    a, b = (1j * wellenzahl * y for y in admittanzen)
    n = np.arange(anzahl)[:, None]
    # Start aus der Stoerungsrechnung fuer kleine Admittanz, dann Newton-Verfahren
    kappa = np.sqrt((n * np.pi / laenge_m) ** 2 + (a + b) * np.where(n == 0, 1, 2) / laenge_m)
    for _ in range(30):
        s, c = np.sin(kappa * laenge_m), np.cos(kappa * laenge_m)
        rest = (kappa**2 - a * b) * s - (a + b) * kappa * c
        steigung = (2 * kappa + (a + b) * kappa * laenge_m) * s
        steigung += ((kappa**2 - a * b) * laenge_m - (a + b)) * c
        schritt = rest / steigung
        kappa = kappa - schritt
    if np.abs(schritt).max() > 1e-9:
        raise ArithmeticError("Newton-Verfahren konvergiert nicht, Admittanz zu gross")
    q = a / kappa
    norm = laenge_m / 2 * (1 + q**2) + q / kappa * np.sin(kappa * laenge_m) ** 2
    norm += np.sin(2 * kappa * laenge_m) / (4 * kappa) * (1 - q**2)
    werte = [np.cos(kappa * x) + q * np.sin(kappa * x) for x in orte_m]
    return kappa**2, werte[0] * werte[1] / norm


def uebertragung(masse_m, quelle_m, punkt_m, frequenz_hz, alpha, luft: Luft, reichweite=4.0):
    """Wie `WellenAntwort.uebertragung` fuer einen Punkt.

    alpha: Hallraum-Absorptionsgrad der x-Waende, der y-Waende, von Boden und Decke.
    reichweite: hoechste Moden relativ zur hoechsten Frequenz; mehr ist nur nahe der Quelle noetig.
    """
    k = 2 * np.pi * np.asarray(frequenz_hz) / luft.schallgeschwindigkeit_m_s
    x, y, *z = (admittanz_aus_absorption(a) for a in alpha)
    (kx, px), (ky, py), (kz, pz) = (
        _eine_richtung(laenge, orte, k, admittanzen, int(reichweite * k.max() * laenge / np.pi) + 3)
        for laenge, orte, admittanzen in zip(
            masse_m, zip(quelle_m, punkt_m, strict=True), ((x, x), (y, y), z), strict=True
        )
    )
    summe = np.zeros(len(k), dtype=complex)
    for i in range(len(k)):
        quer = ky[:, i, None] + kz[:, i] - k[i] ** 2
        staerke = py[:, i, None] * pz[:, i]
        for kappa2, p in zip(kx[:, i], px[:, i], strict=True):
            summe[i] += p * np.sum(staerke / (kappa2 + quer))
    return 4 * np.pi * summe


def raum(masse_m, alpha):
    x, y, boden, decke = (Material(f"{a:g}", a, 0.1) for a in alpha)
    return quader(*masse_m, [y, x, y, x, boden, decke])


def nachhallzeiten_s(spektren, frequenz_hz) -> np.ndarray:
    """T20 je Terz, Mittel ueber die Punkte; spektren (P, F) ab 0 Hz in gleichen Schritten."""
    # Weiche Raender: harte klaengen in jedem Band nach
    rand = np.interp(frequenz_hz, [8, 16, 285, 330], [0, 1, 1, 0])
    h = np.fft.irfft(np.asarray(spektren) * np.sin(np.pi / 2 * rand) ** 2, axis=1)
    h = h[:, : int(h.shape[1] * 0.8)]
    kurve = Impulsantwort(h, 2 * frequenz_hz[-1], 250.0).energie_zeit_kurve(2e-3)
    return np.nanmean(kennwerte(kurve).t20_s[:, BAENDER], axis=0)


def vergleich(name: str) -> tuple[np.ndarray, np.ndarray, float, float]:
    """T20 exakt und mit FDTD je Terz, mit Ray Tracing und nach Sabine."""
    masse, alpha, dauer_s = FAELLE[name]
    luft = Luft()
    quelle = np.array(masse) * [0.13, 0.22, 0.31]
    lage = [
        (0.8, 0.7, 0.4),
        (0.55, 0.35, 0.6),
        (0.4, 0.8, 0.45),
        (0.7, 0.15, 0.7),
        (0.3, 0.55, 0.2),
    ]
    punkte = np.array(masse) * lage
    f = np.linspace(0, ABTASTRATE_HZ / 2, int(ABTASTRATE_HZ / 2 * dauer_s / 0.8) + 1)
    genutzt = (f > 8) & (f < 330)
    exakt, fdtd = (np.zeros((len(punkte), len(f)), dtype=complex) for _ in range(2))
    for zeile, punkt in zip(exakt, punkte, strict=True):
        zeile[genutzt] = uebertragung(masse, quelle, punkt, f[genutzt], alpha, luft, 2.5)
    r = raum(masse, alpha)
    fdtd[:, genutzt] = wellenantwort(
        quelle, punkte, r, dauer_s, 250.0, 8, luft, kerne=4
    ).uebertragung(f[genutzt])
    # Ohne Luftdaempfung faellt der Unterschied zwischen den Terzen weg, eine genuegt
    strahlen = energie_zeit_kurve([Quelle(quelle)], punkte, r, 2000, 1, 0.4, dauer_s, baender=[8])
    absorption = sum(p.flaeche_m2 * p.material.absorptionsgrad for p in r.flaechen)
    return (
        nachhallzeiten_s(exakt, f), nachhallzeiten_s(fdtd, f),
        float(kennwerte(strahlen).t20_s[:, 8].mean()),
        float(SABINE_KONSTANTE * r.volumen_m3 / np.mean(absorption)),
    )  # fmt: skip


def main():
    with ProcessPoolExecutor(3) as pool:
        ergebnisse = list(pool.map(vergleich, FAELLE))
    for name, (exakt, fdtd, strahlen, sabine) in zip(FAELLE, ergebnisse, strict=True):
        print(f"{name}: Sabine {sabine:.2f} s, Ray Tracing {strahlen:.2f} s")
        print("  f/Hz      " + "".join(f"{x:7g}" for x in TERZ_MITTENFREQUENZEN[BAENDER]))
        print("  exakt, s  " + "".join(f"{x:7.2f}" for x in exakt))
        print("  FDTD, s   " + "".join(f"{x:7.2f}" for x in fdtd))


if __name__ == "__main__":
    main()
