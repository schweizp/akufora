# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemessene Impulsantworten in Energie-Zeit-Kurven je Terzband umrechnen (ISO 3382-1)."""

from collections.abc import Sequence

import numpy as np
from scipy.signal import butter, sosfilt_zi, sosfiltfilt

from akufora import kern
from akufora.baender import bandgrenzen, exakte_mittenfrequenzen
from akufora.raytracing import EnergieZeitKurve

BEGINN_DB = -20.0  # erste Ankunft: Pegel relativ zur Spitze (ISO 3382-1)
RAUSCHABSTAND_DB = 5.0  # Kurve endet, wo sie dem Rauschen so nahe kommt


def kurve_aus_impulsantworten(
    impulsantworten: Sequence[np.ndarray],
    abtastrate_hz: float,
    aufloesung_s: float = 1e-3,
    rauschen: bool = True,
) -> EnergieZeitKurve:
    """Terzgefilterte Energie je Zeitschritt fuer gleich lange Impulsantworten in Pa.

    Das Grundrauschen (letzte 10 % der Messung) wird je Band abgezogen und die Kurve dort
    beendet, wo sie im Rauschen verschwindet; rauschen=False laesst das weg, fuer berechnete
    Impulsantworten. Baender oberhalb der halben Abtastrate sind 0.
    """
    h = np.atleast_2d(np.asarray(impulsantworten, dtype=float))
    mitten = exakte_mittenfrequenzen()
    raender = np.arange(int(h.shape[1] / abtastrate_hz / aufloesung_s) + 1) * aufloesung_s
    grenzen = np.round(raender * abtastrate_hz).astype(int)
    energie = np.zeros((len(h), len(grenzen) - 1, len(mitten)))
    baender = [b for b in zip(*bandgrenzen(mitten), strict=True) if b[1] < abtastrate_hz / 2]
    # Vorwaerts und rueckwaerts gefiltert: keine Laufzeit, die C80 und D50 verfaelscht
    filter_ = [
        butter(2, grenze, btype="bandpass", fs=abtastrate_hz, output="sos") for grenze in baender
    ]
    if kern.modul and filter_:
        je_schritt = kern.modul.bandenergie_je_schritt(h, *_filterbank(filter_), grenzen)
        energie[:, :, : len(filter_)] = je_schritt / abtastrate_hz
    else:
        for b, sos in enumerate(filter_):
            summe = np.cumsum(sosfiltfilt(sos, h, axis=1) ** 2, axis=1) / abtastrate_hz
            summe = np.pad(summe, ((0, 0), (1, 0)))
            energie[:, :, b] = np.diff(summe[:, grenzen], axis=1)
    for platz in energie if rauschen else ():
        for zeile in platz.T[: len(filter_)]:
            _entferne_rauschen(zeile, max(1, round(0.03 / aufloesung_s)))
    return EnergieZeitKurve(energie, aufloesung_s, ankunft_s(h, abtastrate_hz), 0.0)


def filtere(druck: np.ndarray, sos: np.ndarray) -> np.ndarray:
    """Folgen (P, T) vorwaerts und rueckwaerts gefiltert, wie `scipy.signal.sosfiltfilt`."""
    if kern.modul:
        return kern.modul.filtere(druck, *_filterbank([sos]))
    return sosfiltfilt(sos, druck, axis=-1)


def _filterbank(filter_: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray, int]:
    """Koeffizienten, Anfangszustand und Laenge der Verlaengerung wie bei `sosfiltfilt`."""
    sos = np.stack(filter_, axis=1)  # (Teilfilter, Band, 6)
    anfang = np.stack([sosfilt_zi(f) for f in filter_], axis=1)
    ohne = min((sos[:, 0, 2] == 0).sum(), (sos[:, 0, 5] == 0).sum())
    return np.delete(sos, 3, axis=2), anfang, int(3 * (2 * len(sos) + 1 - ohne))


def ankunft_s(impulsantworten: np.ndarray, abtastrate_hz: float) -> np.ndarray:
    """Erste Ankunft je Impulsantwort (P, T): 20 dB unter der Spitze, siehe ISO 3382-1."""
    betrag = np.abs(impulsantworten)
    schwelle = betrag.max(axis=1, keepdims=True) * 10 ** (BEGINN_DB / 20)
    return np.argmax(betrag >= schwelle, axis=1) / abtastrate_hz


def _entferne_rauschen(energie: np.ndarray, fenster: int):
    """Zieht das Rauschen ab und setzt die Kurve hinter dem Schnittpunkt auf 0 (in place)."""
    rauschen = energie[-max(1, len(energie) // 10) :].mean()
    glatt = np.convolve(energie, np.ones(fenster) / fenster, mode="same")
    spitze = int(np.argmax(glatt))
    darunter = np.flatnonzero(glatt[spitze:] < rauschen * 10 ** (RAUSCHABSTAND_DB / 10))
    ende = spitze + darunter[0] if len(darunter) else len(energie)
    energie[ende:] = 0
    np.maximum(energie - rauschen, 0, out=energie)
