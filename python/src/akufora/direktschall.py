# SPDX-License-Identifier: GPL-3.0-or-later
"""Stufe 1: Direktschall mit komplexer Summation aller Quellen (Pflichtenheft F06, F08).

Koordinaten in m, z zeigt nach oben. Ohne Drehung strahlt eine Quelle in +x-Richtung.
Zeitkonvention exp(+j*omega*t), eine Laufzeit t ergibt also den Faktor exp(-j*omega*t).
Pegel in dB re 20 uPa. Abschattung durch Raumflaechen wird nicht geprueft.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from akufora import fortschritt, kern
from akufora.baender import (
    TERZ_MITTENFREQUENZEN,
    bandgrenzen,
    exakte_mittenfrequenzen,
    terzwerte_bei,
)
from akufora.filter import Filter, frequenzgang, teilbaender
from akufora.luft import Luft

if TYPE_CHECKING:
    from akufora.lautsprecher import Lautsprecher

P_BEZUG_PA = 20e-6
PLAETZE_JE_BLOCK = 100  # begrenzt den Speicherbedarf der phasenrichtigen Summe im C++-Kern
PLAETZE_JE_MELDUNG = 500  # begrenzt den der Schallwege und taktet den gemeldeten Fortschritt

#: Richtungsfaktor (komplex, auf Achse 1) aus Einheitsvektoren im Quellensystem, Form (P, 3),
#: und Frequenzen in Hz, Form (F,). Ergebnis hat die Form (P, F).
Richtcharakteristik = Callable[[np.ndarray, np.ndarray], np.ndarray]


def kugel(richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
    """Ungerichtete Quelle."""
    return np.ones((len(richtung), len(frequenz_hz)), dtype=complex)


def niere(richtung: np.ndarray, frequenz_hz: np.ndarray) -> np.ndarray:
    """Ideale Niere (1 + cos(theta)) / 2, frequenzunabhaengig."""
    faktor = 0.5 * (1 + richtung[:, :1])
    return np.repeat(faktor, len(frequenz_hz), axis=1).astype(complex)


@dataclass(frozen=True)
class Quelle:
    """Punktfoermige Lautsprecherquelle mit Richtcharakteristik.

    pegel_1m_db: Freifeldpegel auf Achse in 1 m Abstand ohne Luftdaempfung, als Zahl fuer
        alle Terzbaender oder als ein Wert je Terzband (28 Werte, 20 Hz bis 10 kHz).
    azimut_grad: Drehung um z, positiv gegen den Uhrzeigersinn (90 = Richtung +y).
    elevation_grad: Neigung, positiv nach oben.
    rollen_grad: Drehung um die Hauptachse (Rechte-Hand-Regel).
    filter: EQ und Weichen in Reihe, siehe `akufora.filter`; auch ein einzelner Filter.
    lautsprecher: Herkunft der Messdaten, setzt `Lautsprecher.quelle`; gerechnet wird nur mit
        pegel_1m_db und richtcharakteristik.
    """

    position_m: Sequence[float]
    pegel_1m_db: float | Sequence[float] = 94.0
    azimut_grad: float = 0.0
    elevation_grad: float = 0.0
    rollen_grad: float = 0.0
    verstaerkung_db: float = 0.0
    verzoegerung_s: float = 0.0
    invertiert: bool = False
    richtcharakteristik: Richtcharakteristik = kugel
    filter: Sequence[Filter] = ()
    lautsprecher: "Lautsprecher | None" = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if np.shape(self.position_m) != (3,):
            raise ValueError("Position braucht genau 3 Koordinaten")
        if np.shape(self.pegel_1m_db) not in ((), (len(TERZ_MITTENFREQUENZEN),)):
            raise ValueError("Pegel muss eine Zahl oder ein Wert je Terzband sein")
        einzeln = hasattr(self.filter, "frequenzgang")
        object.__setattr__(self, "filter", (self.filter,) if einzeln else tuple(self.filter))

    def drehmatrix(self) -> np.ndarray:
        """Matrix vom Quellen- ins Raumsystem; Spalten sind vorne, links, oben."""
        a, e, r = np.radians([self.azimut_grad, self.elevation_grad, self.rollen_grad])
        ca, sa, ce, se, cr, sr = np.cos(a), np.sin(a), np.cos(e), np.sin(e), np.cos(r), np.sin(r)
        drehung_z = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
        neigung = np.array([[ce, 0, -se], [0, 1, 0], [se, 0, ce]])
        rollen = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
        return drehung_z @ neigung @ rollen


def _anteil(
    quelle: Quelle,
    punkte: np.ndarray,
    frequenz_hz: np.ndarray,
    luft: Luft,
    position_m=None,
    spiegelung: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Komplexe Amplitude in Pa ohne Laufzeitphase, Form (P, F), und Ankunftszeit in s, (P,).

    Ohne die Filter der Quelle: Sie aendern sich auch innerhalb eines Terzbands.
    Fuer Spiegelquellen ersetzt `position_m` den Ort, `spiegelung` spiegelt die Ausrichtung.
    """
    vektor = punkte - np.asarray(quelle.position_m if position_m is None else position_m)
    abstand = np.linalg.norm(vektor, axis=1)
    if np.any(abstand == 0):
        raise ValueError("Empfangspunkt liegt genau auf einer Quelle")
    drehung = quelle.drehmatrix() if spiegelung is None else spiegelung @ quelle.drehmatrix()
    richtung = (vektor / abstand[:, None]) @ drehung

    pegel = terzwerte_bei(quelle.pegel_1m_db, frequenz_hz)
    pegel = pegel + quelle.verstaerkung_db - np.outer(abstand, luft.daempfung_db_m(frequenz_hz))

    amplitude = P_BEZUG_PA * 10 ** (pegel / 20) / abstand[:, None]
    if quelle.invertiert:
        amplitude = -amplitude
    zeit = abstand / luft.schallgeschwindigkeit_m_s + quelle.verzoegerung_s
    return amplitude * quelle.richtcharakteristik(richtung, frequenz_hz), zeit


def _pruefe(quellen: Sequence[Quelle], punkte_m) -> np.ndarray:
    if not quellen:
        raise ValueError("Mindestens eine Quelle nötig")
    punkte = np.atleast_2d(np.asarray(punkte_m, dtype=float))
    if punkte.ndim != 2 or punkte.shape[1] != 3:
        raise ValueError("Empfangspunkte brauchen die Form (P, 3)")
    return punkte


def schalldruck(
    quellen: Sequence[Quelle], punkte_m, frequenz_hz, luft: Luft | None = None
) -> np.ndarray:
    """Komplexer Schalldruck (Effektivwert, Pa) bei Einzelfrequenzen, Form (P, F)."""
    punkte = _pruefe(quellen, punkte_m)
    luft = luft or Luft()
    f = np.atleast_1d(np.asarray(frequenz_hz, dtype=float))
    if np.any(f <= 0):
        raise ValueError("Frequenzen müssen größer 0 sein")
    summe = np.zeros((len(punkte), len(f)), dtype=complex)
    for quelle in quellen:
        amplitude, zeit = _anteil(quelle, punkte, f, luft)
        amplitude = amplitude * frequenzgang(quelle.filter, f)
        summe += amplitude * np.exp(-2j * np.pi * np.outer(zeit, f))
    return summe


def terzpegel(quellen: Sequence[Quelle], punkte_m, luft: Luft | None = None) -> np.ndarray:
    """Pegel des kohaerent summierten Direktschalls je Terzband in dB, Form (P, 28).

    Mittelt |p(f)|^2 exakt ueber jedes Band. Annahmen: Alle Quellen erhalten dasselbe Signal
    mit konstanter Leistungsdichte im Band; Amplitude und Richtungsfaktor sind im Band konstant
    (Wert der Mittenfrequenz). Fuer zwei Quellen mit Ankunftszeitdifferenz dt und Bandbreite B
    ergibt sich der Interferenzterm 2*Re(p1 * conj(p2) * exp(-j*2*pi*fm*dt)) * sinc(B*dt),
    mit fm als arithmetischer Bandmitte. Mit Filtern gilt das je Teilband (8 je Terz).
    Der Aufwand waechst quadratisch mit der Quellenzahl.
    Bei vollstaendiger Ausloeschung ist das Ergebnis -inf oder sehr klein.
    """
    punkte = _pruefe(quellen, punkte_m)
    mitten = exakte_mittenfrequenzen()

    def rechne(teil: np.ndarray) -> np.ndarray:
        anteile = [(*_anteil(q, teil, mitten, luft or Luft()), q.filter) for q in quellen]
        return _bandpegel(anteile, len(teil))

    return _in_teilen("Direktschall", punkte, rechne)


def in_teilen(schritt: str, anzahl: int):
    """Plaetze 0 bis anzahl als Folge von slices; meldet den Anteil der fertigen als schritt.

    Jeder Platz macht gleich viel Arbeit, der Anteil entspricht also dem Rechenaufwand.
    """
    for ab in range(0, anzahl, PLAETZE_JE_MELDUNG):
        fortschritt.melde(schritt, ab / anzahl)
        yield slice(ab, ab + PLAETZE_JE_MELDUNG)


def _in_teilen(schritt: str, punkte: np.ndarray, rechne) -> np.ndarray:
    """Terzpegel (P, 28) aus rechne(Teil der punkte)."""
    ergebnis = np.empty((len(punkte), len(TERZ_MITTENFREQUENZEN)))
    for teil in in_teilen(schritt, len(punkte)):
        ergebnis[teil] = rechne(punkte[teil])
    return ergebnis


def _bandpegel(
    anteile: list[tuple[np.ndarray, np.ndarray, tuple[Filter, ...]]], punktzahl: int
) -> np.ndarray:
    """Kohaerente Summe aus (Amplitude, Ankunftszeit, Filter) als Bandmittel, siehe `terzpegel`."""
    unten, oben = bandgrenzen(exakte_mittenfrequenzen())
    bandmitte, breite = (unten + oben) / 2, oben - unten
    energie = np.zeros((punktzahl, len(bandmitte)))
    teilmitte, teilbreite = teilbaender()
    if kern.modul and anteile:
        if not any(f for _, _, f in anteile):  # ohne Filter genuegt ein Teilband
            teilmitte, teilbreite = bandmitte[:, None], breite
        filter_ = list(dict.fromkeys(f for _, _, f in anteile))
        gang = np.array([frequenzgang(f, teilmitte) for f in filter_], dtype=complex)
        nummer = np.array([filter_.index(f) for _, _, f in anteile])
        for i in range(0, punktzahl, PLAETZE_JE_BLOCK):
            teil = slice(i, i + PLAETZE_JE_BLOCK)
            energie[teil] = kern.modul.bandenergie_kohaerent(
                np.array([p[teil] for p, _, _ in anteile], dtype=complex),
                np.array([t[teil] for _, t, _ in anteile], dtype=float),
                nummer, gang, teilmitte, teilbreite,
            )  # fmt: skip
        with np.errstate(divide="ignore"):
            return 10 * np.log10(np.maximum(energie, 0) / P_BEZUG_PA**2)
    gaenge = {f: frequenzgang(f, teilmitte) for f in {f for _, _, f in anteile}}
    for i, (p_i, t_i, f_i) in enumerate(anteile):
        energie += np.abs(p_i) ** 2 * np.mean(np.abs(gaenge[f_i]) ** 2, axis=1)
        for p_j, t_j, f_j in anteile[:i]:
            dt = (t_i - t_j)[:, None]
            if f_i or f_j:
                gewicht = gaenge[f_i] * np.conj(gaenge[f_j])  # (28, Teilbaender)
                kreuz = 0
                for w, f_k in zip(gewicht.T, teilmitte.T, strict=True):
                    kreuz = kreuz + w * np.exp(-2j * np.pi * f_k * dt)
                kreuz = kreuz / gewicht.shape[1] * np.sinc(teilbreite * dt)
            else:
                kreuz = np.exp(-2j * np.pi * bandmitte * dt) * np.sinc(breite * dt)
            energie += 2 * (p_i * np.conj(p_j) * kreuz).real
    with np.errstate(divide="ignore"):
        return 10 * np.log10(np.maximum(energie, 0) / P_BEZUG_PA**2)


def summenpegel(terzpegel_db, bewertung: str = "Z") -> np.ndarray:
    """Gesamtpegel ueber die 28 Terzbaender in dB, Z- oder A-bewertet (IEC 61672-1)."""
    pegel = np.asarray(terzpegel_db, dtype=float)
    if bewertung == "A":
        pegel = pegel + a_bewertung_db(exakte_mittenfrequenzen())
    elif bewertung != "Z":
        raise ValueError("Bewertung muss 'A' oder 'Z' sein")
    with np.errstate(divide="ignore"):
        return 10 * np.log10(np.sum(10 ** (pegel / 10), axis=-1))


def a_bewertung_db(frequenz_hz) -> np.ndarray:
    """A-Bewertung in dB nach IEC 61672-1, 0 dB bei 1 kHz."""

    def betrag(f):
        f2 = f**2
        return (12194**2 * f2**2) / (
            (f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194**2)
        )

    f = np.asarray(frequenz_hz, dtype=float)
    return 20 * np.log10(betrag(f) / betrag(1000.0))
