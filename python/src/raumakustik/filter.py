# SPDX-License-Identifier: GPL-3.0-or-later
"""EQ und Frequenzweichen je Quelle: Hochpass, Tiefpass, Glocke, Terz-EQ (Pflichtenheft F06).

Analoge Minimalphasenfilter, wie sie Controller nachbilden, als komplexer Frequenzgang mit der
Zeitkonvention exp(+j*omega*t). Digitale Filter weichen erst nahe der halben Abtastrate ab.
"""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Protocol

import numpy as np
from scipy.special import spence

from raumakustik.baender import bandgrenzen, exakte_mittenfrequenzen

TEILBAENDER = 8  # Stuetzstellen je Terz: steile Flanken und schmale Glocken aendern sich im Band
MAX_ORDNUNG = 8


class Filter(Protocol):
    def frequenzgang(self, frequenz_hz) -> np.ndarray:
        """Komplexer Faktor des Schalldrucks bei Frequenzen groesser 0."""


@dataclass(frozen=True)
class _Pass:
    """Grenzfrequenz, Ordnung (Flankensteilheit 6 dB je Oktave und Ordnung) und Bauart.

    bauart: "linkwitz-riley" (gerade Ordnung, bei der Grenzfrequenz -6 dB) oder "butterworth"
        (-3 dB). Linkwitz-Riley mit Ordnung 2 oder 6 braucht in einem Weg umgekehrte Polaritaet.
    """

    frequenz_hz: float
    ordnung: int = 4
    bauart: str = "linkwitz-riley"

    def __post_init__(self):
        if not 0 < self.frequenz_hz < np.inf:
            raise ValueError("Grenzfrequenz muss groesser 0 sein")
        if self.ordnung not in range(1, MAX_ORDNUNG + 1):
            raise ValueError(f"Ordnung muss zwischen 1 und {MAX_ORDNUNG} liegen")
        if self.bauart not in ("linkwitz-riley", "butterworth"):
            raise ValueError("Bauart muss 'linkwitz-riley' oder 'butterworth' sein")
        if self.bauart == "linkwitz-riley" and self.ordnung % 2:
            raise ValueError("Linkwitz-Riley gibt es nur mit gerader Ordnung")

    def _tiefpass(self, s: np.ndarray) -> np.ndarray:
        """s: j*omega bezogen auf die Grenzfrequenz."""
        doppelt = self.bauart == "linkwitz-riley"  # zwei gleiche Butterworth-Filter in Reihe
        n = self.ordnung // 2 if doppelt else self.ordnung
        pole = np.exp(1j * np.pi * (2 * np.arange(1, n + 1) + n - 1) / (2 * n))
        h = 1 / np.prod(np.asarray(s)[..., None] - pole, axis=-1)
        return h**2 if doppelt else h


@dataclass(frozen=True)
class Tiefpass(_Pass):
    __doc__ = _Pass.__doc__

    def frequenzgang(self, frequenz_hz) -> np.ndarray:
        return self._tiefpass(1j * np.asarray(frequenz_hz, dtype=float) / self.frequenz_hz)


@dataclass(frozen=True)
class Hochpass(_Pass):
    __doc__ = _Pass.__doc__

    def frequenzgang(self, frequenz_hz) -> np.ndarray:
        return self._tiefpass(self.frequenz_hz / (1j * np.asarray(frequenz_hz, dtype=float)))


@dataclass(frozen=True)
class Glocke:
    """Anhebung oder Absenkung um eine Mittenfrequenz (parametrischer EQ).

    guete: Mittenfrequenz durch Bandbreite, gemessen bei der halben Verstaerkung in dB
        (Audio EQ Cookbook). Eine Terz entspricht etwa 4,3, eine Oktave 1,4.
    """

    frequenz_hz: float
    verstaerkung_db: float
    guete: float = 1.4

    def __post_init__(self):
        if not 0 < self.frequenz_hz < np.inf or not 0 < self.guete < np.inf:
            raise ValueError("Mittenfrequenz und Guete muessen groesser 0 sein")
        if not np.isfinite(self.verstaerkung_db):
            raise ValueError("Verstaerkung muss eine endliche Zahl sein")

    def frequenzgang(self, frequenz_hz) -> np.ndarray:
        s = 1j * np.asarray(frequenz_hz, dtype=float) / self.frequenz_hz
        a = 10 ** (self.verstaerkung_db / 40)
        return (s**2 + s * a / self.guete + 1) / (s**2 + s / (a * self.guete) + 1)


@dataclass(frozen=True)
class TerzEQ:
    """Grafischer EQ mit einem Wert in dB je Terz (28 Werte, 20 Hz bis 10 kHz).

    Zwischen den Mittenfrequenzen verlaeuft der Pegel gerade ueber dem Logarithmus der Frequenz,
    ausserhalb gilt der Randwert. Die Phase ist die kleinste moegliche (Minimalphase), wie bei
    analogen Filtern.
    """

    pegel_db: Sequence[float]

    def __post_init__(self):
        pegel = np.asarray(self.pegel_db, dtype=float)
        if pegel.shape != exakte_mittenfrequenzen().shape or not np.all(np.isfinite(pegel)):
            raise ValueError("Der Terz-EQ braucht 28 endliche Werte in dB")
        object.__setattr__(self, "pegel_db", tuple(pegel.tolist()))

    def frequenzgang(self, frequenz_hz) -> np.ndarray:
        u = np.log(np.asarray(frequenz_hz, dtype=float))
        stuetzen = np.log(exakte_mittenfrequenzen())
        neper = np.array(self.pegel_db) * np.log(10) / 20
        steigung = np.diff(neper) / np.diff(stuetzen)
        # Bode: Phase = 1/pi * Integral(Steigung * ln coth(|v - u| / 2) dv), je Abschnitt exakt
        stamm = _stammfunktion(stuetzen - u[..., None])
        phase = np.diff(stamm, axis=-1) @ steigung / np.pi
        return np.exp(np.interp(u, stuetzen, neper) + 1j * phase)


def _stammfunktion(x: np.ndarray) -> np.ndarray:
    """Integral von ln coth(|t| / 2) von 0 bis x."""
    z = np.exp(-np.abs(x))
    # spence(1 - z) ist der Dilogarithmus von z
    return np.sign(x) * (np.pi**2 / 4 - (spence(1 - z) - spence(1 + z)))


ARTEN = {"tiefpass": Tiefpass, "hochpass": Hochpass, "glocke": Glocke, "terz-eq": TerzEQ}


def filter_als_json(f: Filter) -> dict:
    for art, klasse in ARTEN.items():
        if type(f) is klasse:
            form = {"ordnung": int, "bauart": str, "pegel_db": list}
            return {"art": art, **{k: form.get(k, float)(w) for k, w in asdict(f).items()}}
    raise ValueError(f"Filter {type(f).__name__} laesst sich nicht speichern")


def filter_aus_json(daten: dict) -> Filter:
    daten = dict(daten)
    return ARTEN[daten.pop("art")](**daten)


def frequenzgang(filter_: Sequence[Filter], frequenz_hz) -> np.ndarray:
    """Komplexer Frequenzgang aller Filter in Reihe."""
    f = np.asarray(frequenz_hz, dtype=float)
    h = np.ones(f.shape, dtype=complex)
    for eines in filter_:
        h = h * eines.frequenzgang(f)
    return h


def teilbaender() -> tuple[np.ndarray, np.ndarray]:
    """Mitten der gleich breiten Teilbaender (28, TEILBAENDER) und ihre Breite (28,) in Hz."""
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    breite = (oben - unten) / TEILBAENDER
    return unten[:, None] + breite[:, None] * (np.arange(TEILBAENDER) + 0.5), breite


def bandenergie(filter_: Sequence[Filter]) -> np.ndarray:
    """Mittel von |H|^2 je Terzband (28) bei konstanter Leistungsdichte im Band."""
    return np.mean(np.abs(frequenzgang(filter_, teilbaender()[0])) ** 2, axis=1)
