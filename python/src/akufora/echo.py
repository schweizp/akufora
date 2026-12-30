# SPDX-License-Identifier: GPL-3.0-or-later
"""Echo-Kriterium nach Dietsch und Kraak (Acustica 60, 1986): hoerbare Echos finden.

Aufbaufunktion ts(tau) = Integral(t |p|^n dt) / Integral(|p|^n dt), jeweils von 0 bis tau. Das
Kriterium EK(tau) ist ihr Zuwachs in den letzten dtau, geteilt durch dtau. Ein Echo ist hoerbar,
wenn EK irgendwo die Grenze uebersteigt. Ausgewertet wird nur das vorgesehene Frequenzband.
Werte nach dem EASERA-Handbuch (AFMG, Anhang, 3.6 und 5.4).
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy.signal import butter

from akufora import kern
from akufora.impulsantwort import Impulsantwort
from akufora.messung import _filterbank, ankunft_s, filtere
from akufora.raytracing import EnergieZeitKurve

TREFFER_JE_MS = 3.0  # darunter taeuschen Luecken im Nachhall des Ray Tracings Echos vor
VORLAUF_S = 2e-3  # Einschwingen des Bandfilters vor der ersten Ankunft


@dataclass(frozen=True)
class Echoart:
    exponent: float
    dauer_s: float
    grenze: float
    band_hz: tuple[float, float]
    terzen: slice


ARTEN = {
    # Oktave um 1 kHz
    "sprache": Echoart(2 / 3, 9e-3, 1.0, (10**2.85, 10**3.15), slice(16, 19)),
    # Zwei Oktaven um 1,4 kHz; Grenze fuer die empfindlichste Musik (Mozart)
    "musik": Echoart(1.0, 14e-3, 1.8, (10**2.85, 10**3.45), slice(16, 22)),
}


def echoart(name: str) -> Echoart:
    if name not in ARTEN:
        raise ValueError(f"Echo-Kriterium gibt es für {' und '.join(ARTEN)}, nicht für '{name}'")
    return ARTEN[name]


def echo_kriterium(
    daten: EnergieZeitKurve | Impulsantwort, art: str = "sprache"
) -> tuple[np.ndarray, np.ndarray]:
    """Hoechster Wert des Echo-Kriteriums je Platz (P,) und wann er erreicht ist (P,).

    Die Zeit zaehlt in s ab der ersten Ankunft und ist bei einem Echo dessen Ankunft. nan, wo im
    Band kein Schall ankommt.
    """
    a = echoart(art)
    if isinstance(daten, Impulsantwort):
        fs = daten.abtastrate_hz
        if fs < 2.2 * a.band_hz[1]:
            raise ValueError("Abtastrate ist zu niedrig für das Echo-Kriterium")
        schritt, beginn = 1 / fs, ankunft_s(daten.druck_pa, fs)
        if kern.modul:
            return kern.modul.echo_kriterium(
                daten.druck_pa.astype(float), beginn, *_filterbank([_filter(a, fs)]), fs,
                a.exponent, a.dauer_s, VORLAUF_S,
            )  # fmt: skip
        gewicht = np.abs(_bandpass(daten.druck_pa.astype(float), a, fs)) ** a.exponent
    else:
        # |p|^n ist im Mittel proportional zu Energie^(n/2). Eine Reflexion steht in der Kurve in
        # einem einzigen Zeitschritt; im Band waere sie so lang wie die Antwort des Filters.
        schritt, beginn = daten.aufloesung_s, daten.beginn_s
        if schritt > 2e-3:
            raise ValueError("Das Echo-Kriterium braucht Zeitschritte von höchstens 2 ms")
        energie = daten.energie_pa2[:, :, a.terzen].sum(axis=2)
        stoss = _filterenergie(art, schritt)
        verlauf = np.array([np.convolve(e, stoss)[len(stoss) // 2 :][: len(e)] for e in energie])
        gewicht = np.maximum(verlauf, 0) ** (a.exponent / 2)
    wert, zeit = np.full((2, len(gewicht)), np.nan)
    for p, g in enumerate(gewicht):
        if np.isfinite(beginn[p]) and g.any():
            g[: max(int((beginn[p] - VORLAUF_S) / schritt), 0)] = 0
            ek = _verlauf(g, schritt, a.dauer_s)
            wert[p] = ek.max()
            # Angekommen ist es dort, wo der Schall in diesem Zeitraum am staerksten war
            ende = int(np.argmax(ek)) + 1
            von = max(ende - round(a.dauer_s / schritt), 0)
            staerkster = von + int(np.argmax(g[von:ende]))
            zeit[p] = max((staerkster + 0.5) * schritt - beginn[p], 0)
    return wert, zeit


def noetige_strahlen(volumen_m3: float, radius_m: float) -> int:
    """Strahlenzahl, ab der im Mittel TREFFER_JE_MS Strahlen je Millisekunde eine Kugel treffen.

    Ohne Verluste ist die Trefferrate Strahlen * pi * radius^2 * c / Volumen. Aufgerundet auf 1000.
    """
    je_strahl = np.pi * radius_m**2 * 0.343 / volumen_m3
    return int(np.ceil(TREFFER_JE_MS / je_strahl / 1000)) * 1000


def _verlauf(gewicht: np.ndarray, schritt_s: float, dauer_s: float) -> np.ndarray:
    """EK am Ende jedes Zeitschritts; gewicht: |p|^n je Zeitschritt."""
    zeit = (np.arange(len(gewicht)) + 0.5) * schritt_s
    summe = np.cumsum(gewicht)
    erster = np.argmax(summe > 0)
    aufbau = np.full(len(gewicht), zeit[erster])
    aufbau[erster:] = np.cumsum(gewicht * zeit)[erster:] / summe[erster:]
    vorher = np.interp(zeit - dauer_s, zeit, aufbau)
    return (aufbau - vorher) / dauer_s


def _filter(a: Echoart, abtastrate_hz: float) -> np.ndarray:
    return butter(2, a.band_hz, btype="bandpass", fs=abtastrate_hz, output="sos")


def _bandpass(druck: np.ndarray, a: Echoart, abtastrate_hz: float) -> np.ndarray:
    return filtere(np.atleast_2d(druck), _filter(a, abtastrate_hz)).reshape(druck.shape)


@lru_cache
def _filterenergie(art: str, schritt_s: float) -> np.ndarray:
    """Energie der Antwort des Bandfilters je Zeitschritt, Summe 1, Mitte in der Mitte."""
    fs = 48_000
    halb = round(0.03 * fs)
    stoss = np.zeros(2 * halb + 1)
    stoss[halb] = 1
    energie = _bandpass(stoss, echoart(art), fs) ** 2
    nummer = np.round(np.arange(-halb, halb + 1) / fs / schritt_s).astype(int)
    verlauf = np.bincount(nummer - nummer.min(), energie)
    return verlauf / verlauf.sum()
