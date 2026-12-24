# SPDX-License-Identifier: GPL-3.0-or-later
"""Raumakustische Kennwerte nach ISO 3382-1 aus Energie-Zeit-Kurven (Pflichtenheft F10)."""

from dataclasses import dataclass

import numpy as np

from raumakustik.raytracing import EnergieZeitKurve


@dataclass(frozen=True, eq=False)
class Kennwerte:
    """Kennwerte je Punkt und Terzband, Form (P, 28); nan, wenn nicht auswertbar."""

    t20_s: np.ndarray
    t30_s: np.ndarray
    edt_s: np.ndarray
    c50_db: np.ndarray
    c80_db: np.ndarray
    d50: np.ndarray  # 0..1
    ts_s: np.ndarray


def abklingkurve_db(energie: np.ndarray) -> np.ndarray:
    """Rueckwaertsintegration nach Schroeder ueber die letzte Achse, 0 dB am Anfang."""
    rest = np.cumsum(energie[..., ::-1], axis=-1)[..., ::-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        return 10 * np.log10(rest / rest[..., :1])


def nachhallzeit_s(energie: np.ndarray, aufloesung_s: float, oben_db: float, unten_db: float):
    """Nachhallzeit aus der Regressionsgeraden zwischen zwei Pegeln einer Abklingkurve.

    energie beginnt mit der ersten Ankunft, Form (T,). Ergibt nan, wenn die geschaetzte Energie
    hinter dem Kurvenende nicht mindestens 10 dB unter dem Auswertebereich liegt.
    """
    gesamt = energie.sum()
    if gesamt <= 0:
        return np.nan
    # Energie hinter dem Kurvenende aus dem Verhaeltnis der letzten beiden Viertel
    viertel = len(energie) // 4
    if viertel == 0:
        return np.nan
    letztes, vorletztes = energie[-viertel:].sum(), energie[-2 * viertel : -viertel].sum()
    if letztes > 0:
        if letztes >= vorletztes:
            return np.nan
        fehlt = letztes**2 / (vorletztes - letztes)
        if fehlt / gesamt > 10 ** ((unten_db - 10) / 10):
            return np.nan
    pegel = abklingkurve_db(energie)
    bereich = np.flatnonzero((pegel <= oben_db) & (pegel >= unten_db))
    if len(bereich) < 3:
        return np.nan
    steigung = np.polyfit(bereich * aufloesung_s, pegel[bereich], 1)[0]
    return -60 / steigung if steigung < 0 else np.nan


def kennwerte(kurve: EnergieZeitKurve) -> Kennwerte:
    """T20, T30, EDT, C50, C80, D50 und Schwerpunktzeit Ts je Punkt und Terzband."""
    e = np.moveaxis(kurve.energie_pa2, 1, 2)  # (P, B, T)
    punkte, baender, schritte = e.shape
    dt = kurve.aufloesung_s
    werte = np.full((7, punkte, baender), np.nan)
    raender = np.arange(schritte + 1) * dt
    for p, beginn in enumerate(kurve.beginn_s):
        if not np.isfinite(beginn) or beginn >= schritte * dt:
            continue
        start = int(beginn / dt)
        for b in range(baender):
            energie = e[p, b]
            gesamt = energie.sum()
            if gesamt <= 0:
                continue
            for i, (oben, unten) in enumerate([(-5, -25), (-5, -35), (0, -10)]):
                werte[i, p, b] = nachhallzeit_s(energie[start:], dt, oben, unten)
            # Zeitgrenze innerhalb eines Zeitschritts linear aufteilen
            kumuliert = np.concatenate([[0], np.cumsum(energie)])
            frueh50, frueh80 = np.interp(beginn + np.array([0.05, 0.08]), raender, kumuliert)
            with np.errstate(divide="ignore"):
                werte[3, p, b] = 10 * np.log10(np.divide(frueh50, max(gesamt - frueh50, 0.0)))
                werte[4, p, b] = 10 * np.log10(np.divide(frueh80, max(gesamt - frueh80, 0.0)))
            werte[5, p, b] = frueh50 / gesamt
            schwerpunkt = energie @ (raender[:-1] + dt / 2) / gesamt - beginn
            werte[6, p, b] = max(schwerpunkt, 0.0)
    return Kennwerte(*werte)


def seitenschallgrad(energie_zeit: EnergieZeitKurve) -> np.ndarray:
    """Frueher Seitenschallgrad J_LF (LF) nach ISO 3382-1 je Punkt und Band, Form (P, B).

    Seitliche Energie von 5 bis 80 ms nach der ersten Ankunft, geteilt durch die ganze Energie von
    0 bis 80 ms. Braucht eine mit blick_m gerechnete Kurve; nan ohne Energie.
    """
    if energie_zeit.seitlich_pa2 is None:
        raise ValueError(
            "Der Seitenschallgrad braucht eine mit blick_m gerechnete Energie-Zeit-Kurve"
        )
    dt = energie_zeit.aufloesung_s
    raender = np.arange(energie_zeit.energie_pa2.shape[1] + 1) * dt
    ergebnis = np.full(energie_zeit.energie_pa2[:, 0].shape, np.nan)
    for p, beginn in enumerate(energie_zeit.beginn_s):
        if not np.isfinite(beginn) or beginn >= raender[-1]:
            continue

        # Anteil jedes Zeitschritts am Fenster; die erste Ankunft zaehlt immer ganz
        def fenster(von, bis):
            return np.clip(np.minimum(raender[1:], bis) - np.maximum(raender[:-1], von), 0, dt) / dt

        gesamt = fenster(0.0, beginn + 0.08) @ energie_zeit.energie_pa2[p]
        seitlich = fenster(beginn + 0.005, beginn + 0.08) @ energie_zeit.seitlich_pa2[p]
        np.divide(seitlich, gesamt, out=ergebnis[p], where=gesamt > 0)
    return ergebnis
