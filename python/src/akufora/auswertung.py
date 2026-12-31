# SPDX-License-Identifier: GPL-3.0-or-later
"""Alle Groessen eines Ergebnisses in einem Durchgang, fuer Karten und Tabellen.

Eine Energie-Zeit-Kurve oder Impulsantwort hat je Platz Tausende Werte, die Groessen daraus nur
wenige. Bestimmt man sie gleich nach der Rechnung, kostet das Umschalten der Karte nichts mehr.
"""

import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, fields, replace

import numpy as np

from akufora import fortschritt
from akufora.abstrahlung import freifeldpegel_10m_db
from akufora.baender import oktavenergie
from akufora.direktschall import Quelle, summenpegel
from akufora.echo import ARTEN, echo_kriterium
from akufora.groessen import Frequenzwahl, groesse, staerkemass_db, terzen
from akufora.impulsantwort import Impulsantwort
from akufora.kennwerte import Kennwerte, kennwerte, seitenschallgrad
from akufora.raytracing import EnergieZeitKurve
from akufora.sprache import (
    Sprachsituation,
    mittelwerte,
    modulationsspektrum,
    sti_aus_spektrum,
)

SCHRITT = "Kenngrößen"  # so heisst er im Fortschritt
TEILWERTE = 4_000_000  # so viele Werte der Daten liegen je Teil hoechstens im Speicher
_FELDER = [f.name for f in fields(Kennwerte)]
_JE_PLATZ = ("pegel_db", "einzelpegel_db", "energie_pa2", "seitlich_pa2", "beginn_s", "druck_pa")


@dataclass(frozen=True, eq=False)
class Auswertung:
    """Groessen je Platz; der Platz ist immer die erste Achse.

    kennwerte (P, 7, 28): Felder wie `Kennwerte`; mittel (P, 7): ihr Mittel der Oktaven 500 Hz und
    1 kHz. seitlich (P, 28) und seitlich_mittel (P,): Seitenschallgrad, None ohne blick_m.
    spektrum: siehe `sprache.modulationsspektrum`. echos (P, 2, 2): Kriterium und Zeit in s je Art
    aus `echo.ARTEN`, None, wenn die Aufloesung dafuer nicht reicht.
    """

    terzpegel_db: np.ndarray
    kennwerte: np.ndarray
    mittel: np.ndarray
    spektrum: np.ndarray
    seitlich: np.ndarray | None = None
    seitlich_mittel: np.ndarray | None = None
    echos: np.ndarray | None = None

    def groesse(
        self,
        name: str,
        band_hz: Frequenzwahl | None,
        quellen: Sequence[Quelle],
        situation: Sprachsituation | None = None,
    ) -> np.ndarray:
        """Werte je Platz (P,); nan, wo nicht auswertbar.

        Bei einem Frequenzbereich das Mittel der Terzwerte, so wie ISO 3382-1 Oktavwerte mittelt.
        """
        g = groesse(name)
        pruefe_groesse(name, band_hz, quellen, self.seitlich is not None)
        if g.feld:
            nr = _FELDER.index(g.feld)
            if band_hz is None:
                return g.faktor * self.mittel[:, nr]
            return g.faktor * self.kennwerte[:, nr, terzen(band_hz)].mean(axis=1)
        if name == "sti":
            return sti_aus_spektrum(self.spektrum, situation, quellen)
        if name == "sprachpegel":
            anhebung = (situation or Sprachsituation()).anhebung_db(quellen)
            return _endlich(summenpegel(self.terzpegel_db + anhebung, "A"))
        if name == "g":
            return _staerke(self.terzpegel_db, quellen[0], band_hz)
        if name == "lf":
            if band_hz is None:
                return self.seitlich_mittel.copy()
            return self.seitlich[:, terzen(band_hz)].mean(axis=1)
        raise ValueError(f"'{name}' ist kein Kennwert einer Energie-Zeit-Kurve")

    def je_terz(self, feld: str) -> np.ndarray:
        """Ein Feld aus `Kennwerte` je Platz und Terz, (P, 28)."""
        return self.kennwerte[:, _FELDER.index(feld)]

    def waehle(self, nummern: Sequence[int] | slice) -> "Auswertung":
        """Dieselben Groessen nur fuer die gewaehlten Plaetze."""
        return Auswertung(**{k: None if w is None else w[nummern] for k, w in vars(self).items()})

    def einzahlwerte(
        self, situation: Sprachsituation | None, quellen: Sequence[Quelle]
    ) -> dict[str, np.ndarray]:
        """Wie `sprache.einzahlwerte`."""
        namen = ("t30", "edt", "c80", "d50", "sti")
        return {n.upper(): self.groesse(n, None, quellen, situation) for n in namen}


def pruefe_groesse(
    name: str, band_hz: Frequenzwahl | None, quellen: Sequence[Quelle], mit_blick: bool
):
    """ValueError mit dem Grund, wenn es die Groesse hier nicht gibt; kostet keine Rechenzeit.

    mit_blick: ob die Daten mit blick_m gerechnet sind.
    """
    if groesse(name).echo and band_hz is not None:
        raise ValueError("Das Echo-Kriterium hat ein festes Frequenzband, ohne band_hz")
    if name in {"sti", "sprachpegel"} and band_hz is not None:
        raise ValueError(f"'{name}' gilt für alle Oktaven zusammen, ohne band_hz")
    if name == "g" and len(quellen) != 1:
        raise ValueError(
            "Das Stärkemaß G gilt nur für einen einzelnen Lautsprecher, eingeschaltet sind "
            f"{len(quellen)}. Alle bis auf einen stummschalten und neu rechnen"
        )
    if name == "lf" and not mit_blick:
        raise ValueError(
            "Der Seitenschallgrad braucht eine mit blick_m gerechnete Energie-Zeit-Kurve. "
            "Das geht bisher nur über Python, nicht im Fenster"
        )


def kurvenwerte(
    kurve: EnergieZeitKurve,
    name: str,
    band_hz: Frequenzwahl | None,
    quellen: Sequence[Quelle],
    situation: Sprachsituation | None = None,
) -> np.ndarray:
    """Eine Groesse je Platz (P,) aus Energie-Zeit-Kurven, siehe `Auswertung.groesse`."""
    pruefe_groesse(name, band_hz, quellen, kurve.seitlich_pa2 is not None)
    return werte_aus(kurve).groesse(name, band_hz, quellen, situation)


def werte_aus(daten: EnergieZeitKurve | Impulsantwort) -> Auswertung:
    """Bestimmt alle Groessen, in Teilen auf mehreren Threads."""
    werte = daten.druck_pa if isinstance(daten, Impulsantwort) else daten.energie_pa2
    plaetze = len(werte)
    je_teil = int(np.clip(TEILWERTE // max(werte[:1].size, 1), 1, 64))
    teile = [slice(i, i + je_teil) for i in range(0, plaetze, je_teil)] or [slice(0, 0)]
    fertig = []
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1, len(teile))) as faeden:
        for nr, teil in enumerate(faeden.map(lambda t: _werte_teil(waehle(daten, t)), teile), 1):
            fertig.append(teil)
            fortschritt.melde(SCHRITT, nr / len(teile))
    felder = {f.name: [getattr(t, f.name) for t in fertig] for f in fields(Auswertung)}
    return Auswertung(**{k: None if w[0] is None else np.concatenate(w) for k, w in felder.items()})


def waehle(daten, nummern: Sequence[int] | slice):
    """Dieselben Daten nur fuer die gewaehlten Plaetze; Felder je Platz haben den Platz vorn."""
    felder = {k: w for k, w in vars(daten).items() if k in _JE_PLATZ and w is not None}
    return replace(daten, **{k: w[nummern] for k, w in felder.items()})


def _werte_teil(daten: EnergieZeitKurve | Impulsantwort) -> Auswertung:
    pegel, kurve = daten.terzpegel_db(), daten
    if isinstance(daten, Impulsantwort):
        kurve = daten.energie_zeit_kurve(terzpegel_db=pegel)
    try:
        echos = np.stack([echo_kriterium(daten, art) for art in ARTEN]).transpose(2, 0, 1)
    except ValueError:  # Abtastrate oder Zeitschritte zu grob
        echos = None
    mit_blick = kurve.seitlich_pa2 is not None
    return Auswertung(
        terzpegel_db=pegel,
        kennwerte=np.stack([*vars(kennwerte(kurve)).values()], axis=1),
        mittel=np.stack([*mittelwerte(kurve).values()], axis=1),
        spektrum=modulationsspektrum(kurve),
        seitlich=seitenschallgrad(kurve) if mit_blick else None,
        seitlich_mittel=_seitenschall_mittel(kurve) if mit_blick else None,
        echos=echos,
    )


def _seitenschall_mittel(kurve: EnergieZeitKurve) -> np.ndarray:
    kurve = replace(
        kurve,
        energie_pa2=np.where(_vollstaendig(kurve), oktavenergie(kurve.energie_pa2), 0.0),
        seitlich_pa2=oktavenergie(kurve.seitlich_pa2),
    )
    return seitenschallgrad(kurve)[:, 2:6].mean(axis=1)


def _vollstaendig(kurve: EnergieZeitKurve) -> np.ndarray:
    """Je Platz, ob alle Terzen der Oktaven 125 Hz bis 1 kHz gerechnet sind, (P, 1, 1)."""
    return (kurve.energie_pa2[..., 7:19].sum(axis=1) > 0).all(axis=1)[:, None, None]


def _staerke(pegel_db: np.ndarray, quelle: Quelle, band_hz: Frequenzwahl | None) -> np.ndarray:
    if band_hz is not None:
        return _endlich(staerkemass_db(pegel_db, quelle)[:, terzen(band_hz)].mean(axis=1))
    # Verhaeltnis je Oktave, danach Mittel der beiden dB-Werte
    platz, frei = 10 ** (pegel_db / 10), 10 ** (freifeldpegel_10m_db(quelle) / 10)
    with np.errstate(divide="ignore"):
        werte = 10 * np.log10(oktavenergie(platz) / oktavenergie(frei))[:, 4:6].mean(axis=1)
    return _endlich(np.where((platz[:, 13:19] > 0).all(axis=1), werte, np.nan))


def _endlich(werte: np.ndarray) -> np.ndarray:
    return np.where(np.isfinite(werte), werte, np.nan)
