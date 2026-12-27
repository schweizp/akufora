# SPDX-License-Identifier: GPL-3.0-or-later
"""Welchen Pegelfehler erzeugen allein ungenaue Positionen in BRAS CR2 (50 bis 250 Hz)?

Aufruf: python validierung/bras_positionen.py [Punkte je Wellenlaenge] (gut 2 Minuten)

Quelle und Mikrofone werden zufaellig versetzt (Normalverteilung je Achse) und mit der Rechnung an
den angegebenen Positionen verglichen, wie bras_bass.py Rechnung und Messung vergleicht. Liegt der
Fehler gegen die Messung im Bereich von 5 bis 95 %, erklaeren Positionsfehler dieser Groesse ihn
allein; das beweist nicht, dass sie die Ursache sind. Materialsatz "fitted", eine Rechnung je Terz.
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import bras
import bras_bass
import numpy as np

from akufora.baender import exakte_mittenfrequenzen
from akufora.fdtd import wellenantwort

STREUUNG_M = (0.05, 0.10)  # Standardabweichung je Achse
QUELLORTE = 5  # versetzte Orte je Quelle und Streuung
ZIEHUNGEN = 40  # Saetze versetzter Mikrofone je Quellort


def _ein_fall(aufgabe) -> np.ndarray:
    """Terzpegel in dB (Punkte,) fuer einen Quellort."""
    ordner, punkte_je_wellenlaenge, quelle_m, punkte, band = aufgabe
    antwort = wellenantwort(
        quelle_m, punkte, bras_bass.raum_fuer_band(ordner, "fitted", band), bras_bass.DAUER_S,
        250.0, punkte_je_wellenlaenge, bras.CR2.luft, kerne=1,
    )  # fmt: skip
    betrag = np.abs(antwort.uebertragung(bras_bass.frequenzen(band)))
    return 10 * np.log10(np.mean(betrag**2, axis=1))


def quellort(quelle: int, band: int) -> np.ndarray:
    x, y, z = bras.CR2.quellen_m[quelle]
    tief = exakte_mittenfrequenzen()[band] < bras_bass.UEBERGANG_HZ
    return np.array([x, y, bras_bass.SUBWOOFER_Z_M if tief else z])


def rechne(ordner, punkte_je_wellenlaenge: float):
    """Grundfall (10, Terzen) und je Streuung die versetzten Faelle (Faelle, 10, Terzen) in dB."""
    zufall = np.random.default_rng(1)
    punkte = np.array(bras.CR2.punkte_m)
    aufgaben = []
    for band in bras_bass.BAENDER:
        for q in (0, 1):
            aufgaben.append((ordner, punkte_je_wellenlaenge, quellort(q, band), punkte, band))
    # Dieselben Versaetze in allen Terzen
    versatz = [
        (s * zufall.normal(size=(2, 3)), s * zufall.normal(size=(2, ZIEHUNGEN, 5, 3)))
        for s in STREUUNG_M
        for _ in range(QUELLORTE)
    ]
    for dq, dp in versatz:
        for band in bras_bass.BAENDER:
            for q in (0, 1):
                orte = (punkte + dp[q]).reshape(-1, 3)
                ort = quellort(q, band) + dq[q]
                aufgaben.append((ordner, punkte_je_wellenlaenge, ort, orte, band))
    with ProcessPoolExecutor(8) as pool:
        pegel = list(pool.map(_ein_fall, aufgaben))
    n = 2 * len(bras_bass.BAENDER)

    def zusammen(teil):  # (Terzen * 2, Ziehungen * 5) -> (Ziehungen, 10, Terzen)
        feld = np.array(teil).reshape(len(bras_bass.BAENDER), 2, -1, 5)
        return feld.transpose(2, 1, 3, 0).reshape(-1, 10, len(bras_bass.BAENDER))

    grund = zusammen(pegel[:n])[0]
    versetzt = [zusammen(pegel[n * (i + 1) : n * (i + 2)]) for i in range(len(versatz))]
    je = QUELLORTE
    return grund, [np.concatenate(versetzt[i * je : (i + 1) * je]) for i in range(len(STREUUNG_M))]


def vergleiche(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fehler in dB und Korrelation je Terz; a (..., 10, B), b (10, B)."""
    a, b = a - a.mean(axis=-2, keepdims=True), b - b.mean(axis=-2, keepdims=True)
    fehler = np.sqrt(np.mean((a - b) ** 2, axis=-2))
    r = np.sum(a * b, axis=-2) / np.sqrt(np.sum(a**2, axis=-2) * np.sum(b**2, axis=-2))
    return fehler, r


def main():
    ordner = bras.datenordner()
    if ordner is None:
        sys.exit("BRAS-Daten fehlen, siehe Kopf von bras.py (AKUFORA_DATEN)")
    aufloesung = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
    grund, versetzt = rechne(ordner, aufloesung)
    gemessen = bras_bass.pegelabweichung_db(bras_bass.messung(ordner)[1])
    faelle = [("Messung", grund, gemessen)]
    faelle += [
        (f"{100 * s:.0f} cm je Achse", v, grund) for s, v in zip(STREUUNG_M, versetzt, strict=True)
    ]
    print(f"{'':16}" + "".join(f"{exakte_mittenfrequenzen()[b]:14.0f}" for b in bras_bass.BAENDER))
    for name, a, b in faelle:
        for groesse, werte in zip(("Fehler/dB", "Korrelation"), vergleiche(a, b), strict=True):
            print(f"{name}, {groesse}: Median (5 bis 95 %)")
            if werte.ndim == 1:
                print(f"{'':16}" + "".join(f"{w:14.2f}" for w in werte))
                continue
            u, m, o = np.percentile(werte, (5, 50, 95), axis=0)
            texte = (f"{y:.2f} ({x:.1f}-{z:.1f})" for x, y, z in zip(u, m, o, strict=True))
            print(f"{'':16}" + "".join(f"{t:>14}" for t in texte))


if __name__ == "__main__":
    main()
