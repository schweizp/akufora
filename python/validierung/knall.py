# SPDX-License-Identifier: GPL-3.0-or-later
"""Reicht ein Knall (Luftballon, Klatschen) statt einer Impulsantwort fuer die Nachhallzeit?

Aufruf: AKUFORA_DATEN=<Ordner> python validierung/knall.py [CR2 CR3 CR4]

Gemessene Impulsantworten der drei BRAS-Raeume werden mit nachgebildeten Knallen gefaltet und mit
Rauschen gemischt, danach T20 aus der "Aufnahme" gegen T20 aus der Impulsantwort. Die Knalle sind
vereinfacht: Der Ballon ist eine N-Welle, das Klatschen Rauschen um 1,5 kHz, das in 4 ms abklingt.
Echte Aufnahmen ersetzt das nicht; Richtwirkung und Uebersteuern fehlen.
"""

import sys

import bras
import numpy as np
from scipy.signal import butter, oaconvolve, sosfilt

from akufora.aufnahme import nachhallzeit
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.kennwerte import kennwerte
from akufora.messung import kurve_aus_impulsantworten

ABSTAND_DB = (60, 45)  # Spitze ueber dem Effektivwert des Rauschens, breitbandig


def ballon(rate: int, dauer_s=0.003) -> np.ndarray:
    n = round(dauer_s * rate)
    return np.linspace(1, -1, n)


def klatschen(rate: int, zufall) -> np.ndarray:
    t = np.arange(round(0.03 * rate)) / rate
    sos = butter(2, [700, 3500], btype="bandpass", fs=rate, output="sos")
    return sosfilt(sos, zufall.normal(size=len(t))) * np.exp(-t / 0.004)


def rauschen(laenge: int, rate: int, zufall) -> np.ndarray:
    """Rosa, wie Lueftung und Strasse eher tief als hoch; Effektivwert 1."""
    spektrum = np.fft.rfft(zufall.normal(size=laenge))
    f = np.maximum(np.fft.rfftfreq(laenge, 1 / rate), 20)
    folge = np.fft.irfft(spektrum / np.sqrt(f), laenge)
    return folge / folge.std()


def main():
    szenen = {s.name: s for s in (bras.CR2, bras.CR3, bras.CR4)}
    wahl = sys.argv[1:] or szenen
    ordner = bras.datenordner()
    if ordner is None:
        raise SystemExit("Die BRAS-Daten fehlen, siehe docs/validierung.md")
    for szene in (szenen[n] for n in wahl):
        rate, antworten = bras.impulsantworten(ordner, szene)
        soll = np.nanmean(kennwerte(kurve_aus_impulsantworten(antworten, rate)).t20_s, axis=0)
        print(f"\n{szene.name}: Abweichung des mittleren T20 in %, in Klammern Anteil auswertbar")
        zeilen = {}
        for name in ("Impulsantwort", "Ballon", "Klatschen"):
            for abstand in ABSTAND_DB:
                zufall, zeiten = np.random.default_rng(1), []
                for h in antworten:
                    knall = {"Impulsantwort": np.ones(1), "Ballon": ballon(rate)}.get(name)
                    knall = klatschen(rate, zufall) if knall is None else knall
                    klang = np.pad(oaconvolve(h, knall), (rate // 2, rate))
                    laut = np.abs(klang).max() * 10 ** (-abstand / 20)
                    zeiten.append(
                        nachhallzeit(klang + laut * rauschen(len(klang), rate, zufall), rate)
                    )
                zeiten = np.array(zeiten)
                zahl = np.isfinite(zeiten).mean(axis=0)
                with np.errstate(invalid="ignore"):
                    mittel = np.nansum(zeiten, axis=0) / np.isfinite(zeiten).sum(axis=0)
                zeilen[name, abstand] = 100 * (mittel / soll - 1), 100 * zahl
        print(f"{'Hz':>6}", *(f"{n[:9]:>9} {a}" for n, a in zeilen))
        for b in range(6, 27, 2):
            werte = (f"{d[b]:+6.1f} ({z[b]:3.0f})" for d, z in zeilen.values())
            print(f"{TERZ_MITTENFREQUENZEN[b]:6g}", *werte)


if __name__ == "__main__":
    main()
