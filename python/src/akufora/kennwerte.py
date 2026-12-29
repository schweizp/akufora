# SPDX-License-Identifier: GPL-3.0-or-later
"""Raumakustische Kennwerte nach ISO 3382-1 aus Energie-Zeit-Kurven (Pflichtenheft F10)."""

from dataclasses import dataclass

import numpy as np

from akufora import kern
from akufora.raytracing import EnergieZeitKurve, restenergie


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
    if restenergie(energie) / gesamt > 10 ** ((unten_db - 10) / 10):
        return np.nan
    pegel = abklingkurve_db(energie)
    bereich = np.flatnonzero((pegel <= oben_db) & (pegel >= unten_db))
    if len(bereich) < 3:
        return np.nan
    steigung = np.polyfit(bereich * aufloesung_s, pegel[bereich], 1)[0]
    return -60 / steigung if steigung < 0 else np.nan


def kennwerte(kurve: EnergieZeitKurve) -> Kennwerte:
    """T20, T30, EDT, C50, C80, D50 und Schwerpunktzeit Ts je Punkt und Terzband."""
    punkte, schritte, baender = kurve.energie_pa2.shape
    dt = kurve.aufloesung_s
    if kern.modul:
        return Kennwerte(*kern.modul.kennwerte(kurve.energie_pa2, kurve.beginn_s, dt))
    werte = np.full((7, punkte, baender), np.nan)
    mitten = (np.arange(schritte) + 0.5) * dt
    for p, beginn in enumerate(kurve.beginn_s):
        if not np.isfinite(beginn) or beginn >= schritte * dt:
            continue
        e = np.ascontiguousarray(kurve.energie_pa2[p].T, dtype=float)  # (B, T)
        da = np.flatnonzero(e.sum(axis=1) > 0)
        if not len(da):
            continue
        e = e[da]
        kumuliert = np.cumsum(e, axis=1)
        gesamt = kumuliert[:, -1]  # genau so gerundet wie die Teilsummen
        werte[:3, p, da] = _nachhallzeiten_s(
            e[:, int(beginn / dt) :], dt, [(-5, -25), (-5, -35), (0, -10)]
        )
        frueh50, frueh80 = (_bis(kumuliert, beginn + t, dt) for t in (0.05, 0.08))
        with np.errstate(divide="ignore"):
            werte[3, p, da] = 10 * np.log10(frueh50 / np.maximum(gesamt - frueh50, 0.0))
            werte[4, p, da] = 10 * np.log10(frueh80 / np.maximum(gesamt - frueh80, 0.0))
        werte[5, p, da] = frueh50 / gesamt
        werte[6, p, da] = np.maximum(e @ mitten / gesamt - beginn, 0.0)
    return Kennwerte(*werte)


def _bis(kumuliert: np.ndarray, zeit_s: float, dt: float) -> np.ndarray:
    """Energie (B,) bis zu einem Zeitpunkt, innerhalb eines Zeitschritts linear aufgeteilt."""
    lage = zeit_s / dt
    i = int(lage)
    if i >= kumuliert.shape[1]:
        return kumuliert[:, -1]
    davor = kumuliert[:, i - 1] if i else np.zeros(len(kumuliert))
    return davor + (lage - i) * (kumuliert[:, i] - davor)


def _nachhallzeiten_s(energie: np.ndarray, dt: float, bereiche) -> np.ndarray:
    """Wie `nachhallzeit_s` fuer mehrere Baender (B, T) und Bereiche zugleich, Form (N, B)."""
    ergebnis = np.full((len(bereiche), len(energie)), np.nan)
    gesamt = energie.sum(axis=1)
    rest = np.array([restenergie(e) for e in energie])
    pegel = abklingkurve_db(energie)
    zeit = np.arange(energie.shape[1]) * dt
    for ziel, (oben, unten) in zip(ergebnis, bereiche, strict=True):
        with np.errstate(divide="ignore", invalid="ignore"):
            wahl = (pegel <= oben) & (pegel >= unten)
            anzahl = wahl.sum(axis=1)
            gut = (gesamt > 0) & (rest / gesamt <= 10 ** ((unten - 10) / 10)) & (anzahl >= 3)
            # Regressionsgerade: Kovarianz durch Varianz der Zeit, beide um die Mittelwerte
            y = np.where(wahl, pegel, 0.0)
            abweichung = np.where(wahl, zeit - (wahl @ zeit / anzahl)[:, None], 0.0)
            y -= np.where(wahl, (y.sum(axis=1) / anzahl)[:, None], 0.0)
            steigung = (abweichung * y).sum(axis=1) / (abweichung**2).sum(axis=1)
            gut &= steigung < 0
        ziel[gut] = -60 / steigung[gut]
    return ergebnis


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
