# SPDX-License-Identifier: GPL-3.0-or-later
"""Groessen fuer Karten (Pflichtenheft, "Mappings im Detail"): Name, Einheit, Farbstufe, Werte.

Ohne Terz gilt das Mittel der Oktaven 500 Hz und 1 kHz wie in ISO 3382-1.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from raumakustik.abstrahlung import freifeldpegel_10m_db
from raumakustik.baender import oktavenergie
from raumakustik.diagramm import _hertz
from raumakustik.direktschall import Quelle
from raumakustik.echo import ARTEN
from raumakustik.kennwerte import kennwerte
from raumakustik.raytracing import EnergieZeitKurve
from raumakustik.sprache import Sprachsituation, mittelwerte, sprachpegel_dba, sti_am_platz
from raumakustik.texte import uebersetze, zahlentext
from raumakustik.wege import band


@dataclass(frozen=True)
class Groesse:
    """stufe: Breite einer Farbstufe; feld: Name in `Kennwerte`; faktor: von dort zur Einheit.

    hoechstens: Plaetze darueber sind in Karten schraffiert. echo: Art des Echo-Kriteriums.
    """

    name: str
    einheit: str
    stufe: float
    feld: str = ""
    faktor: float = 1.0
    hoechstens: float | None = None
    echo: str = ""


GROESSEN = {
    "pegel": Groesse("Pegel", "dB", 3.0),
    "t20": Groesse("T20", "s", 0.1, "t20_s"),
    "t30": Groesse("T30", "s", 0.1, "t30_s"),
    "edt": Groesse("EDT", "s", 0.1, "edt_s"),
    "c50": Groesse("C50", "dB", 1.0, "c50_db"),
    "c80": Groesse("C80", "dB", 1.0, "c80_db"),
    "d50": Groesse("D50", "", 0.05, "d50"),
    "ts": Groesse("Schwerpunktzeit Ts", "ms", 10.0, "ts_s", 1e3),
    "g": Groesse("Stärkemaß G", "dB", 1.0),
    "sti": Groesse("STI", "", 0.05),
    "sprachpegel": Groesse("Sprachpegel in dB(A)", "dB", 3.0),
    "echo_sprache": Groesse(
        "Echo-Kriterium Sprache, hörbar über 1,0",
        "",
        0.1,
        hoechstens=ARTEN["sprache"].grenze,
        echo="sprache",
    ),
    "echo_musik": Groesse(
        "Echo-Kriterium Musik, hörbar über 1,8",
        "",
        0.2,
        hoechstens=ARTEN["musik"].grenze,
        echo="musik",
    ),
}


def groesse(name: str) -> Groesse:
    if name not in GROESSEN:
        raise ValueError(f"Groesse '{name}' gibt es nicht: {', '.join(GROESSEN)}")
    return GROESSEN[name]


def beschrifte_sti(situation: Sprachsituation) -> str:
    """STI mit seinen Bedingungen, etwa "STI, Störgeräusch 45 dB(A)"."""
    if not situation.mit_pegel:
        return uebersetze("STI ohne Störgeräusch")
    text = "STI"
    if situation.sprachpegel_1m_dba is not None:
        pegel = zahlentext(f"{situation.sprachpegel_1m_dba:.0f}")
        text += uebersetze(", Sprache {pegel} dB(A) in 1 m", pegel=pegel)
    if situation.stoerpegel_db is None:
        return text + uebersetze(", ohne Störgeräusch")
    pegel = zahlentext(f"{situation.stoerpegel_dba():.0f}")
    return text + uebersetze(", Störgeräusch {pegel} dB(A)", pegel=pegel)


def beschrifte(name: str, band_hz: float | None, situation: Sprachsituation) -> str:
    """Name mit Frequenz, etwa "C80, Terz 1 kHz"."""
    if name == "sti":
        return beschrifte_sti(situation)
    text = uebersetze(groesse(name).name)
    if band_hz is not None:
        return f"{text}, " + uebersetze("Terz {band}Hz", band=_hertz(band_hz))
    if name == "sprachpegel" or groesse(name).echo:
        return text
    return uebersetze("{groesse}, Mittel 500 Hz und 1 kHz", groesse=text)


def staerkemass_db(terzpegel_db, quelle: Quelle) -> np.ndarray:
    """Staerkemass G nach ISO 3382-1 je Terz, Form wie terzpegel_db (..., 28).

    Pegel am Platz minus Freifeldpegel derselben Schallleistung in 10 m Abstand. terzpegel_db muss
    von genau dieser Quelle stammen und den Nachhall enthalten. Die Norm verlangt eine ungerichtete
    Quelle; bei einem Lautsprecher haengt G auch von seiner Ausrichtung ab.
    """
    return np.asarray(terzpegel_db, dtype=float) - freifeldpegel_10m_db(quelle)


def kurvenwerte(
    kurve: EnergieZeitKurve,
    name: str,
    band_hz: float | None,
    quellen: Sequence[Quelle],
    situation: Sprachsituation | None = None,
) -> np.ndarray:
    """Werte je Platz (P,) aus Energie-Zeit-Kurven; nan, wo nicht auswertbar."""
    g = groesse(name)
    if name in {"sti", "sprachpegel"}:
        if band_hz is not None:
            raise ValueError(f"'{name}' gilt fuer alle Oktaven zusammen, ohne band_hz")
        if name == "sti":
            return sti_am_platz(kurve, situation, quellen)
        return sprachpegel_dba(kurve, situation or Sprachsituation(), quellen)
    if name == "g":
        if len(quellen) != 1:
            raise ValueError(
                "Das Staerkemass G gilt fuer eine einzelne Quelle: mit solo() eine waehlen und "
                "neu berechnen"
            )
        return _staerke(kurve, quellen[0], band_hz)
    if not g.feld:
        raise ValueError(f"'{name}' ist kein Kennwert einer Energie-Zeit-Kurve")
    if band_hz is None:
        return g.faktor * mittelwerte(kurve)[g.feld]
    nr = band(band_hz)
    teil = replace(kurve, energie_pa2=kurve.energie_pa2[..., nr : nr + 1])
    return g.faktor * getattr(kennwerte(teil), g.feld)[:, 0]


def _staerke(kurve: EnergieZeitKurve, quelle: Quelle, band_hz: float | None) -> np.ndarray:
    if band_hz is not None:
        werte = staerkemass_db(kurve.terzpegel_db(), quelle)[:, band(band_hz)]
    else:
        # Verhaeltnis je Oktave, danach Mittel der beiden dB-Werte
        platz = 10 ** (kurve.terzpegel_db() / 10)
        frei = 10 ** (freifeldpegel_10m_db(quelle) / 10)
        with np.errstate(divide="ignore"):
            werte = 10 * np.log10(oktavenergie(platz) / oktavenergie(frei))[:, 4:6].mean(axis=1)
        werte = np.where((platz[:, 13:19] > 0).all(axis=1), werte, np.nan)
    return np.where(np.isfinite(werte), werte, np.nan)
