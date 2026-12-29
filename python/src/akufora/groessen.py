# SPDX-License-Identifier: GPL-3.0-or-later
"""Groessen fuer Karten (Pflichtenheft, "Mappings im Detail"): Name, Einheit, Farbstufe, Werte.

Ohne Terz gilt das Mittel der Oktaven 500 Hz und 1 kHz wie in ISO 3382-1, beim Seitenschallgrad das
der Oktaven 125 Hz bis 1 kHz.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from akufora.abstrahlung import freifeldpegel_10m_db
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.diagramm import _hertz
from akufora.direktschall import Quelle, summenpegel
from akufora.echo import ARTEN
from akufora.sprache import Sprachsituation
from akufora.texte import uebersetze, zahlentext
from akufora.wege import band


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
    "lf": Groesse("Seitenschallgrad LF", "", 0.05),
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


Frequenzwahl = float | Sequence[float]  # eine Terz oder unterste und oberste Terz


def terzen(band_hz: Frequenzwahl) -> slice:
    """Nummern der Terzen einer Nennfrequenz oder eines Bereichs (von, bis), beide inbegriffen."""
    if np.ndim(band_hz) == 0:
        return slice(band(band_hz), band(band_hz) + 1)
    if len(band_hz) != 2 or band_hz[0] >= band_hz[1]:
        raise ValueError("Ein Frequenzbereich braucht die unterste und die oberste Terz")
    return slice(band(band_hz[0]), band(band_hz[1]) + 1)


def beschrifte_terzen(band_hz: Frequenzwahl) -> str:
    if np.ndim(band_hz) == 0:
        return uebersetze("Terz {band}Hz", band=_hertz(band_hz))
    von, bis = band_hz
    return uebersetze("Terzen {von}Hz bis {bis}Hz", von=_hertz(von), bis=_hertz(bis))


def pegel_im_bereich(
    terzpegel_db, band_hz: Frequenzwahl | None, bewertung: str
) -> tuple[np.ndarray, str]:
    """Energiesumme (P,) der gewaehlten Terzen in dB, "A"- oder "Z"-bewertet, und Beschriftung.

    Ohne band_hz zaehlen alle gerechneten Terzen. nan, wenn eine gewaehlte Terz nicht gerechnet ist.
    """
    if bewertung not in {"A", "Z"}:
        raise ValueError("Bewertung muss 'A' oder 'Z' sein")
    pegel = np.asarray(terzpegel_db, dtype=float)
    if band_hz is None:
        nummern = np.flatnonzero(~np.isnan(pegel).all(axis=0))
        if len(nummern) == 0:
            raise ValueError("Keine Terz ist gerechnet")
        auswahl = slice(nummern[0], nummern[-1] + 1)
        wo = beschrifte_terzen([TERZ_MITTENFREQUENZEN[nummern[i]] for i in (0, -1)])
    else:
        auswahl, wo = terzen(band_hz), beschrifte_terzen(band_hz)
    ausserhalb = np.ones(pegel.shape[1], dtype=bool)
    ausserhalb[auswahl] = False
    werte = summenpegel(np.where(ausserhalb, -np.inf, pegel), bewertung)
    name = "Pegel dB(A)" if bewertung == "A" else "Pegel unbewertet"
    return werte, f"{uebersetze(name)}, {wo}"


def groesse(name: str) -> Groesse:
    if name not in GROESSEN:
        raise ValueError(f"Größe '{name}' gibt es nicht: {', '.join(GROESSEN)}")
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


def beschrifte(name: str, band_hz: Frequenzwahl | None, situation: Sprachsituation) -> str:
    """Name mit Frequenz, etwa "C80, Terz 1 kHz"."""
    if name == "sti":
        return beschrifte_sti(situation)
    text = uebersetze(groesse(name).name)
    if band_hz is not None:
        wo = beschrifte_terzen(band_hz)
        if np.ndim(band_hz):
            return uebersetze("{groesse}, Mittel der {terzen}", groesse=text, terzen=wo)
        return f"{text}, {wo}"
    if name == "sprachpegel" or groesse(name).echo:
        return text
    if name == "lf":
        return uebersetze("{groesse}, Mittel 125 Hz bis 1 kHz", groesse=text)
    return uebersetze("{groesse}, Mittel 500 Hz und 1 kHz", groesse=text)


def staerkemass_db(terzpegel_db, quelle: Quelle) -> np.ndarray:
    """Staerkemass G nach ISO 3382-1 je Terz, Form wie terzpegel_db (..., 28).

    Pegel am Platz minus Freifeldpegel derselben Schallleistung in 10 m Abstand. terzpegel_db muss
    von genau dieser Quelle stammen und den Nachhall enthalten. Die Norm verlangt eine ungerichtete
    Quelle; bei einem Lautsprecher haengt G auch von seiner Ausrichtung ab.
    """
    return np.asarray(terzpegel_db, dtype=float) - freifeldpegel_10m_db(quelle)
