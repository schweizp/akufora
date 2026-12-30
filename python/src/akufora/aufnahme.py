# SPDX-License-Identifier: GPL-3.0-or-later
"""Nachhallzeit aus Aufnahmen: Impulsantworten oder ein einzelner Knall im Saal (Luftballon).

Ein Knall ist keine genaue Impulsantwort, fuer die Nachhallzeit zaehlt aber nur, wie der Schall je
Terz abklingt. Was die Aufnahme nicht hergibt, bleibt nan: Terzen mit zu viel Rauschen, in denen
der Knall zu schwach war, und solche, in denen der Schall am Ende noch abklingt.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d

from akufora.messung import kurve_aus_impulsantworten

DAUER_MAX_S = 60.0
VORLAUF_S = 0.2  # so viel vor der Spitze gehoert noch dazu
BLOCK_S = 0.02
ANSTIEG_DB = 10.0  # so viel lauter als vorher heisst: ein zweites Geraeusch
STOERABSTAND_DB = 35.0  # der Spitze je Terz, sonst ist T20 nicht auswertbar (ISO 3382-2)
NAHE_DB = 5.0  # so nah am Rauschen endet die Auswertung
GLAETTUNG_S = 0.03
# Faellt der Pegel im letzten Zehntel noch so stark, war die Aufnahme zu kurz: Wer STOERABSTAND_DB
# schafft und bis zuletzt abklingt, verliert je Zehntel 3,5 dB
ABKLANG_DB = 3.0
SICHER_DB = 50.0  # so weit abgeklungen, dass das Ende T20 nicht mehr verfaelscht


def lies_aufnahme(pfad: str | Path) -> tuple[np.ndarray, int]:
    """Alle Kanaele einer WAV-Datei (K, T) in unveraendertem Verhaeltnis und die Abtastrate."""
    try:
        rate, daten = wavfile.read(pfad)
    except ValueError as fehler:
        raise ValueError("Die Datei ist keine lesbare WAV-Datei") from fehler
    if len(daten) / rate > DAUER_MAX_S:
        raise ValueError(f"Die Aufnahme ist länger als {DAUER_MAX_S:g} Sekunden")
    kanaele = np.atleast_2d(daten.astype(float).T) - (128 if daten.dtype == np.uint8 else 0)
    if not np.isfinite(kanaele).all() or not kanaele.any():
        raise ValueError("Die Aufnahme enthält nur Stille oder ungültige Werte")
    return kanaele[kanaele.any(axis=1)], rate


def schneide(kanal: np.ndarray, rate_hz: float) -> np.ndarray:
    """Vom lautesten Knall bis zum Ende oder bis kurz vor dem naechsten Geraeusch."""
    spitze = int(np.argmax(np.abs(kanal)))
    teil = kanal[max(0, spitze - round(VORLAUF_S * rate_hz)) :]
    laenge = max(1, round(BLOCK_S * rate_hz))
    danach = spitze - max(0, spitze - round(VORLAUF_S * rate_hz))
    rest = teil[danach:]
    bloecke = rest[: len(rest) // laenge * laenge].reshape(-1, laenge)
    if len(bloecke) < 10:
        return teil
    pegel = 10 * np.log10(np.square(bloecke).mean(axis=1) + 1e-30)
    tiefster = np.minimum.accumulate(uniform_filter1d(pegel, 5, mode="nearest"))
    lauter = np.flatnonzero(pegel[5:] > tiefster[:-5] + ANSTIEG_DB)
    if not len(lauter):
        return teil
    # Dort, wo es davor am leisesten war, endet der ausgewertete Teil
    bis = lauter[0] + 5
    return teil[: danach + (int(np.argmin(pegel[:bis])) + 1) * laenge]


def nachhallzeit(kanal: np.ndarray, rate_hz: float) -> np.ndarray:
    """T20 je Terz (28,) in s nach ISO 3382-2; nan, wo die Aufnahme nicht reicht."""
    kanal = np.trim_zeros(np.asarray(kanal, dtype=float), "b")  # aufgefuellt oder ausgeblendet
    if not len(kanal):
        return np.full(28, np.nan)
    teil = schneide(kanal, rate_hz)[None]
    if teil.shape[1] / rate_hz < 0.3:
        return np.full(28, np.nan)
    kurve = kurve_aus_impulsantworten(teil, rate_hz, rauschen=False)
    beginn = int(kurve.beginn_s[0] / kurve.aufloesung_s)
    return np.array([_t20_s(e[beginn:], kurve.aufloesung_s) for e in kurve.energie_pa2[0].T])


def _t20_s(energie: np.ndarray, dt: float) -> float:
    """T20 aus der Energie je Zeitschritt ab der Ankunft, mit Rauschen am Ende.

    Das Rauschen wird abgezogen, die Kurve endet, wo sie ihm nahe kommt, und der Rest dahinter
    kommt als geschaetzte Energie dazu (ISO 3382-1, 5.3.3). Ohne ihn waere die Zeit zu kurz.
    """
    zehntel = len(energie) // 10
    if zehntel < 5:
        return np.nan
    rauschen = energie[-zehntel:].mean()
    if rauschen <= 0:
        return np.nan
    breite = max(1, round(GLAETTUNG_S / dt))
    glatt = np.convolve(energie, np.ones(breite) / breite, mode="same")
    spitze = int(np.argmax(glatt))
    if glatt[spitze] < rauschen * 10 ** (STOERABSTAND_DB / 10):
        return np.nan
    klingt_ab = energie[-2 * zehntel : -zehntel].mean() > rauschen * 10 ** (ABKLANG_DB / 10)
    if klingt_ab and glatt[spitze] < rauschen * 10 ** (SICHER_DB / 10):
        return np.nan
    ende = spitze + int(np.argmax(glatt[spitze:] < rauschen * 10 ** (NAHE_DB / 10)))
    nutz = energie[:ende] - rauschen
    rest, zeit_s = 0.0, np.nan
    for _ in range(10):
        pegel = np.cumsum(nutz[::-1])[::-1] + rest
        pegel = 10 * np.log10(np.maximum(pegel, 1e-30) / pegel[0])
        bereich = np.flatnonzero((pegel <= -5) & (pegel >= -25))
        if len(bereich) < 3 or pegel[-1] > -25:
            return np.nan
        steigung = np.polyfit(bereich * dt, pegel[bereich], 1)[0]
        if steigung >= 0:
            return np.nan
        vorher, zeit_s = zeit_s, -60 / steigung
        rest = (glatt[ende] - rauschen) / dt * zeit_s / np.log(1e6)
        if abs(zeit_s - vorher) < 1e-3 * zeit_s:
            break
    return zeit_s


def nachhallzeit_aus_dateien(pfade: Sequence[str | Path]) -> tuple[np.ndarray, np.ndarray]:
    """Mittel ueber alle Aufnahmen und Kanaele und deren Standardabweichung, je (28,) in s."""
    zeiten = []
    for pfad in pfade:
        kanaele, rate = lies_aufnahme(pfad)
        zeiten += [nachhallzeit(k, rate) for k in kanaele]
    zeiten = np.array(zeiten)
    zahl = np.isfinite(zeiten).sum(axis=0)
    # Einzelne auswertbare Aufnahmen unter vielen sind meist Zufallstreffer im Rauschen
    gilt = zahl >= max(1, len(zeiten) / 2)
    mittel, streuung = np.full(28, np.nan), np.full(28, np.nan)
    mittel[gilt] = np.nanmean(zeiten[:, gilt], axis=0)
    streuung[gilt] = np.nanstd(zeiten[:, gilt], axis=0)
    return mittel, streuung
