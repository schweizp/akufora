# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprachuebertragungsindex STI nach IEC 60268-16:2020 (Ausgabe 5), indirekte Methode.

Die Modulationsuebertragung folgt nach Schroeder aus der Energie-Zeit-Kurve, dazu kommen
Stoergeraeusch, Verdeckung durch das jeweils tiefere Oktavband und die Hoerschwelle. Es gilt
das maennliche Sprachspektrum; das weibliche ist seit Ausgabe 5 entfallen.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from akufora.baender import TERZ_MITTENFREQUENZEN, oktavenergie
from akufora.direktschall import P_BEZUG_PA, Quelle, summenpegel
from akufora.filter import bandenergie
from akufora.kennwerte import kennwerte
from akufora.raytracing import EnergieZeitKurve

#: Oktavbaender des STI in Hz.
OKTAVEN_HZ = (125, 250, 500, 1000, 2000, 4000, 8000)
MODULATIONSFREQUENZEN_HZ = np.array([0.63, 0.8, 1, 1.25, 1.6, 2, 2.5, 3.15, 4, 5, 6.3, 8, 10, 12.5])
# Tabellen A.1, A.3 und A.4 der Norm
ALPHA = np.array([0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173])
BETA = np.array([0.085, 0.078, 0.065, 0.011, 0.047, 0.095])
HOERSCHWELLE_DB = np.array([46, 27, 12, 6.5, 7.5, 8, 12])
SPRACHSPEKTRUM_DB = np.array([-2.5, 0.5, 0, -6, -12, -18, -24])  # relativ zum A-Pegel

# Grenzkurven NR (ISO/R 1996:1971): Oktavpegel = A + B * NR
_NR_A = np.array([22.0, 12.0, 4.8, 0, -3.5, -6.1, -8.0])
_NR_B = np.array([0.870, 0.930, 0.974, 1, 1.015, 1.025, 1.030])

ERSTE_TERZ = TERZ_MITTENFREQUENZEN.index(100)  # untere Terz der 125-Hz-Oktave
STUMM_DB = -100.0  # Pegel der Terzen ohne Sprachanteil


def nr_kurve(nr: float) -> tuple[float, ...]:
    """Oktavpegel in dB (7 Werte ab 125 Hz) der Grenzkurve NR, etwa fuer Lueftungsgeraeusch."""
    return tuple(float(w) for w in np.round(_NR_A + _NR_B * nr, 1))


@dataclass(frozen=True)
class Sprachsituation:
    """Womit der STI rechnet.

    stoerpegel_db: Stoergeraeusch am Platz in dB je Oktave, 7 Werte von 125 Hz bis 8 kHz.
    sprachpegel_1m_dba: Pegel der Sprache in dB(A) auf Achse in 1 m Abstand vom lautesten
        Lautsprecher, fuer eine sprechende Person 60 (normal) bis 66 (angehoben). Das Sprachspektrum
        kommt dabei von selbst hinzu. None: Die Quellen haben schon Pegel und Spektrum der Sprache.

    Ohne beide Angaben gilt der STI ohne Stoergeraeusch und haengt nicht vom Pegel ab. Sonst zaehlen
    auch Verdeckung und Hoerschwelle.
    """

    stoerpegel_db: Sequence[float] | None = None
    sprachpegel_1m_dba: float | None = None

    def __post_init__(self):
        if self.stoerpegel_db is not None:
            werte = tuple(float(w) for w in self.stoerpegel_db)
            if len(werte) != len(OKTAVEN_HZ) or not np.all(np.isfinite(werte)):
                raise ValueError("Störpegel braucht 7 Oktavwerte von 125 Hz bis 8 kHz")
            object.__setattr__(self, "stoerpegel_db", werte)
        if self.sprachpegel_1m_dba is not None and not np.isfinite(self.sprachpegel_1m_dba):
            raise ValueError("Sprachpegel muss eine Zahl sein")

    @property
    def mit_pegel(self) -> bool:
        return self != Sprachsituation()

    def stoerpegel_dba(self) -> float:
        terzen = np.full(len(TERZ_MITTENFREQUENZEN), -np.inf)
        terzen[ERSTE_TERZ:] = np.repeat(self.stoerpegel_db, 3) - 10 * np.log10(3)
        return float(summenpegel(terzen, "A"))

    def anhebung_db(self, quellen: Sequence[Quelle]) -> np.ndarray:
        """Aenderung je Terz (28,) vom gerechneten Pegel der Quellen zur Sprache."""
        if self.sprachpegel_1m_dba is None:
            return np.zeros(len(TERZ_MITTENFREQUENZEN))
        if not quellen:
            raise ValueError("Der Sprachpegel braucht mindestens eine aktive Quelle")
        spektrum = sprachpegel_terz_db(0.0)
        with np.errstate(divide="ignore"):
            in_1m = max(
                summenpegel(
                    np.asarray(q.pegel_1m_db, dtype=float) + q.verstaerkung_db + spektrum
                    + 10 * np.log10(bandenergie(q.filter)), "A",
                )
                for q in quellen
            )  # fmt: skip
        return spektrum + self.sprachpegel_1m_dba - in_1m


def sprachkurve(
    kurve: EnergieZeitKurve, situation: Sprachsituation, quellen: Sequence[Quelle]
) -> EnergieZeitKurve:
    """Kurve mit Pegel und Spektrum der Sprache; quellen: alle, mit denen sie entstand."""
    faktor = 10 ** (situation.anhebung_db(quellen) / 10)
    return replace(kurve, energie_pa2=kurve.energie_pa2 * faktor)


def sprachpegel_dba(
    kurve: EnergieZeitKurve, situation: Sprachsituation, quellen: Sequence[Quelle]
) -> np.ndarray:
    """Pegel der Sprache am Platz in dB(A), (P,); nan ohne Schall."""
    pegel = summenpegel(kurve.terzpegel_db() + situation.anhebung_db(quellen), "A")
    return np.where(np.isfinite(pegel), pegel, np.nan)


def sprachpegel_terz_db(pegel_dba: float = 60.0) -> np.ndarray:
    """Terzpegel (28 Werte) fuer Sprache mit gegebenem A-Pegel, z. B. als `pegel_1m_db`.

    Das Normspektrum gilt je Oktave und wird gleichmaessig auf deren drei Terzen verteilt.
    Normale Sprechweise hat 60 dB(A) in 1 m, angehobene 66 dB(A).
    """
    pegel = np.full(len(TERZ_MITTENFREQUENZEN), STUMM_DB)
    pegel[ERSTE_TERZ:] = np.repeat(pegel_dba + SPRACHSPEKTRUM_DB - 10 * np.log10(3), 3)
    return pegel


def modulationsuebertragung(kurve: EnergieZeitKurve) -> np.ndarray:
    """Modulationsuebertragung ohne Stoergeraeusch, Form (P, 7, 14); nan ohne Schall."""
    oktaven = _oktavenergie(kurve)
    zeit = (np.arange(oktaven.shape[1]) + 0.5) * kurve.aufloesung_s
    dreher = np.exp(-2j * np.pi * np.outer(zeit, MODULATIONSFREQUENZEN_HZ))
    spektrum = np.abs(np.moveaxis(oktaven, 1, 2) @ dreher)
    gesamt = oktaven.sum(axis=1)[..., None]
    return np.divide(spektrum, gesamt, out=np.full_like(spektrum, np.nan), where=gesamt > 0)


def sti(
    kurve: EnergieZeitKurve, stoerpegel_db=None, gehoer: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """STI je Punkt, Form (P,), und Modulationsuebertragungsindex je Oktave, Form (P, 7).

    Der Sprachpegel stammt aus der Kurve. Die Quellen brauchen deshalb ein Sprachspektrum,
    siehe `sprachpegel_terz_db`.
    stoerpegel_db: Stoergeraeusch in dB je Oktave (7 Werte ab 125 Hz), auch je Punkt (P, 7).
    gehoer: Verdeckung und Hoerschwelle beruecksichtigen.
    """
    with np.errstate(divide="ignore"):
        sprache = 10 * np.log10(_oktavenergie(kurve).sum(axis=1) / P_BEZUG_PA**2)
    stoer = np.full(7, -np.inf) if stoerpegel_db is None else np.asarray(stoerpegel_db, float)
    if stoer.shape not in ((7,), sprache.shape):
        raise ValueError("Störpegel braucht 7 Oktavwerte, optional je Punkt")
    return sti_aus_modulation(modulationsuebertragung(kurve), sprache, stoer, gehoer)


def einzahlwerte(
    kurve: EnergieZeitKurve,
    situation: Sprachsituation | None = None,
    quellen: Sequence[Quelle] = (),
) -> dict[str, np.ndarray]:
    """T30, EDT (s), C80 (dB), D50 und STI je Platz als eine Zahl, Form (P,).

    Die ersten vier sind Mittel der Oktaven 500 Hz und 1 kHz (ISO 3382-1). Zum STI siehe
    `sti_am_platz`. nan, wenn noetige Terzen fehlen.
    """
    m = mittelwerte(kurve)
    werte = {"T30": m["t30_s"], "EDT": m["edt_s"], "C80": m["c80_db"], "D50": m["d50"]}
    return {**werte, "STI": sti_am_platz(kurve, situation, quellen)}


def mittelwerte(kurve: EnergieZeitKurve) -> dict[str, np.ndarray]:
    """Alle `Kennwerte` als Mittel der Oktaven 500 Hz und 1 kHz, je Feld (P,)."""
    k = kennwerte(replace(kurve, energie_pa2=oktavenergie(kurve.energie_pa2)[..., 4:6]))
    mitten = (kurve.energie_pa2.sum(axis=1) > 0)[:, 13:19].all(axis=1)  # 400 Hz bis 1,25 kHz
    return {n: np.where(mitten, w.mean(axis=1), np.nan) for n, w in vars(k).items()}


def sti_am_platz(
    kurve: EnergieZeitKurve,
    situation: Sprachsituation | None = None,
    quellen: Sequence[Quelle] = (),
) -> np.ndarray:
    """STI (P,) in einer `Sprachsituation`; nan, wenn Terzen ab 100 Hz fehlen.

    quellen: alle, mit denen die Kurve entstand; noetig fuer den Sprachpegel.
    """
    situation = situation or Sprachsituation()
    da = (kurve.energie_pa2.sum(axis=1) > 0)[:, ERSTE_TERZ:].all(axis=1)
    if not situation.mit_pegel:
        return np.where(da, sti(kurve, gehoer=False)[0], np.nan)
    sprache = sprachkurve(kurve, situation, quellen)
    return np.where(da, sti(sprache, situation.stoerpegel_db)[0], np.nan)


def modulationsspektrum(kurve: EnergieZeitKurve) -> np.ndarray:
    """Woraus sich jeder STI ohne die Kurve ergibt, komplex, (P, Terzen ab 100 Hz, 15).

    Zuerst die ganze Energie je Terz, dann ihre Fouriertransformierte je Modulationsfrequenz.
    """
    energie = np.swapaxes(kurve.energie_pa2[:, :, ERSTE_TERZ:], 1, 2)
    zeit = (np.arange(energie.shape[2]) + 0.5) * kurve.aufloesung_s
    winkel = 2 * np.pi * np.outer(zeit, np.append(0.0, MODULATIONSFREQUENZEN_HZ))
    return energie @ np.cos(winkel) - 1j * (energie @ np.sin(winkel))


def sti_aus_spektrum(
    spektrum: np.ndarray,
    situation: Sprachsituation | None = None,
    quellen: Sequence[Quelle] = (),
) -> np.ndarray:
    """Wie `sti_am_platz`, aus `modulationsspektrum`."""
    situation = situation or Sprachsituation()
    da = (spektrum[..., 0].real > 0).all(axis=1)
    if situation.mit_pegel:
        faktor = 10 ** (situation.anhebung_db(quellen)[ERSTE_TERZ:] / 10)
        spektrum = spektrum * faktor[:, None]
    oktaven = spektrum[:, 0::3] + spektrum[:, 1::3] + spektrum[:, 2::3]
    gesamt = oktaven[..., :1].real
    modulation = np.abs(oktaven[..., 1:])
    modulation = np.divide(
        modulation, gesamt, out=np.full_like(modulation, np.nan), where=gesamt > 0
    )
    with np.errstate(divide="ignore"):
        pegel = 10 * np.log10(gesamt[..., 0] / P_BEZUG_PA**2)
    stoer = situation.stoerpegel_db
    stoer = np.full(len(OKTAVEN_HZ), -np.inf) if stoer is None else np.array(stoer)
    werte = sti_aus_modulation(modulation, pegel, stoer, gehoer=situation.mit_pegel)[0]
    return np.where(da, werte, np.nan)


def sti_aus_modulation(
    modulation: np.ndarray, sprachpegel_db, stoerpegel_db, gehoer: bool = True
) -> tuple[np.ndarray, np.ndarray]:
    """STI und MTI aus Modulationsuebertragung (..., 7, 14) und Oktavpegeln (..., 7) in dB.

    Der Sprachpegel gilt ohne Stoergeraeusch.
    """
    i_sprache = 10 ** (np.asarray(sprachpegel_db, dtype=float) / 10)
    i_gesamt = i_sprache + 10 ** (np.asarray(stoerpegel_db, dtype=float) / 10)
    nenner = i_gesamt
    if gehoer:
        # Verdeckung durch das naechsttiefere Band; im 125-Hz-Band entfaellt sie
        with np.errstate(divide="ignore"):
            tiefer_db = 10 * np.log10(i_gesamt[..., :-1])
        verdeckung = np.zeros_like(i_gesamt)
        verdeckung[..., 1:] = i_gesamt[..., :-1] * 10 ** (_verdeckungsmass_db(tiefer_db) / 10)
        nenner = i_gesamt + verdeckung + 10 ** (HOERSCHWELLE_DB / 10)
    # Stoerung S/(S+N) und Gehoer (S+N)/(S+N+Verdeckung+Schwelle) zusammengefasst
    faktor = np.divide(i_sprache, nenner, out=np.zeros_like(nenner), where=nenner > 0)

    m = np.minimum(modulation * faktor[..., None], 1)
    with np.errstate(divide="ignore"):
        abstand_db = np.clip(10 * np.log10(m) - 10 * np.log10(1 - m), -15, 15)
    mti = np.mean((abstand_db + 15) / 30, axis=-1)
    index = mti @ ALPHA - np.sqrt(mti[..., :-1] * mti[..., 1:]) @ BETA
    return np.clip(index, 0, 1), mti


def _verdeckungsmass_db(pegel_db: np.ndarray) -> np.ndarray:
    """Pegelabhaengiges Verdeckungsmass in dB (Tabelle A.2)."""
    return np.select(
        [pegel_db < 63, pegel_db < 67, pegel_db < 100],
        [0.5 * pegel_db - 65, 1.8 * pegel_db - 146.9, 0.5 * pegel_db - 59.8],
        default=-10.0,
    )


def _oktavenergie(kurve: EnergieZeitKurve) -> np.ndarray:
    """Energie der 7 Oktaven als Summe ihrer Terzen, Form (P, T, 7)."""
    e = kurve.energie_pa2[:, :, ERSTE_TERZ:]
    return e[..., 0::3] + e[..., 1::3] + e[..., 2::3]
