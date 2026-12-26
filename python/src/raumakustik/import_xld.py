# SPDX-License-Identifier: GPL-3.0-or-later
"""Anlagen aus EASE Focus im Textformat XLD uebernehmen (Pflichtenheft, Formate).

Format nach AFMG, "Loudspeaker Data Format XLD" (2024). Die Winkel stehen dort ohne Bezug; er folgt
aus dem EASE-5-Handbuch, Abschnitt 4.1.1: waagrecht 0 Grad = -y, 90 Grad = +x, senkrecht positiv
nach oben. Zum Drehsinn um die Hauptachse sagt es nichts, angenommen ist die Rechte-Hand-Regel.

Messdaten enthaelt XLD nicht, nur den Namen des Modells.
"""

import csv
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from raumakustik.direktschall import Quelle
from raumakustik.filter import TerzEQ
from raumakustik.gruppe import LineArray
from raumakustik.lautsprecher import Lautsprecher
from raumakustik.tabelle import lies_csv

FORMAT = "4.1"
TERZEN = 21  # 100 Hz bis 10 kHz
_ZAHLEN = {  # Schluesselwort: erlaubte Anzahl Werte
    "Position": (3,),
    "Ver/Hor/Rot": (3,),
    "Delay/Align": (1, 2),
    "dB 1m": (1, TERZEN),
    "Phase": (1, TERZEN),
    "Watts": (1, TERZEN),
}


@dataclass(frozen=True)
class XldLautsprecher:
    """Ein Eintrag der Datei, Winkel und Ort schon in den Achsen dieses Programms.

    modell: Name des GLL in EASE Focus. pegel_db: Gain und EQ, 21 Terzen von 100 Hz bis 10 kHz
    relativ zum Maximalpegel der Box.
    """

    name: str
    modell: str
    position_m: tuple[float, float, float]
    azimut_grad: float
    elevation_grad: float
    rollen_grad: float
    verzoegerung_s: float
    pegel_db: tuple[float, ...]


def lies_xld(
    pfad: str | Path, ursprung_m: Sequence[float] = (0.0, 0.0, 0.0), drehung_grad: float = 0.0
) -> list[XldLautsprecher]:
    """Alle Lautsprecher der Datei, ohne Messdaten.

    ursprung_m: Punkt der Datei, der zum Nullpunkt wird. drehung_grad: danach Drehung der ganzen
        Anlage um den Nullpunkt, von oben gesehen gegen den Uhrzeigersinn.
    """
    if np.shape(ursprung_m) != (3,):
        raise ValueError("ursprung_m braucht genau 3 Koordinaten")
    w = np.radians(drehung_grad)
    drehung = np.array([[np.cos(w), -np.sin(w), 0], [np.sin(w), np.cos(w), 0], [0, 0, 1]])
    ergebnis: list[XldLautsprecher] = []
    vergeben: set[str] = set()
    for zeile, daten in _bloecke(pfad):
        for pflicht in ("Position", "Ver/Hor/Rot", "Speaker"):
            if pflicht not in daten:
                raise ValueError(f"Lautsprecher ab Zeile {zeile}: '{pflicht}' fehlt")
        basis = daten["Label"] or daten["Speaker"]
        name, nummer = basis, 1
        while name in vergeben:
            nummer += 1
            name = f"{basis} ({nummer})"
        vergeben.add(name)
        senkrecht, waagrecht, rollen = daten["Ver/Hor/Rot"]
        if rollen:
            warnings.warn(
                f"'{name}' ist um {rollen:g} Grad um die Hauptachse gedreht. Der Drehsinn ist im "
                "Format nicht beschrieben, bitte die Ausrichtung pruefen",
                stacklevel=2,
            )
        if any(daten.get("Phase", ())):
            warnings.warn(f"'{name}': Phasenwerte werden nicht uebernommen", stacklevel=2)
        verzoegerung = daten.get("Delay/Align", [0.0])
        pegel = daten.get("dB 1m", [0.0])
        ort = drehung @ (np.array(daten["Position"]) - np.asarray(ursprung_m, dtype=float))
        ergebnis.append(
            XldLautsprecher(
                name,
                daten["Speaker"],
                tuple(ort.tolist()),
                _winkel(waagrecht - 90 + drehung_grad),
                senkrecht,
                rollen,
                verzoegerung[0] / 1e3 + sum(verzoegerung[1:]) / 1e6,
                tuple(pegel if len(pegel) == TERZEN else pegel * TERZEN),
            )
        )
    return ergebnis


def lade_xld(
    pfad: str | Path,
    boxen: Mapping[str, Lautsprecher | Quelle | LineArray | None],
    ursprung_m: Sequence[float] = (0.0, 0.0, 0.0),
    drehung_grad: float = 0.0,
) -> dict[str, Quelle | LineArray]:
    """Die Anlage als Quellen und Line-Arrays nach Namen.

    boxen: je Modell der Datei (siehe `lies_xld`) die Messdaten, eine Quelle als Vorlage oder ein
        Line-Array als Vorlage; None laesst das Modell aus. Ort und Ausrichtung kommen aus der
        Datei, Gain, Delay und Filter der Vorlage gelten zusaetzlich.
    """
    eintraege = lies_xld(pfad, ursprung_m, drehung_grad)
    if fehlt := sorted({e.modell for e in eintraege} - set(boxen)):
        raise ValueError(f"Keine Lautsprecherdaten angegeben fuer: {', '.join(fehlt)}")
    ergebnis: dict[str, Quelle | LineArray] = {}
    for e in eintraege:
        box = boxen[e.modell]
        if box is None:
            continue
        vorlage = box.quelle((0, 0, 0)) if isinstance(box, Lautsprecher) else box
        gain = max(e.pegel_db)
        eq = tuple(p - gain for p in e.pegel_db)
        # Unter 100 Hz macht XLD keine Angabe, dort gilt der Wert bei 100 Hz weiter
        filter_ = (TerzEQ((eq[0],) * (28 - TERZEN) + eq),) if any(eq) else ()
        ansteuerung = {
            "position_m": e.position_m,
            "azimut_grad": e.azimut_grad,
            "verstaerkung_db": vorlage.verstaerkung_db + gain,
            "verzoegerung_s": vorlage.verzoegerung_s + e.verzoegerung_s,
            "filter": (*vorlage.filter, *filter_),
        }
        if isinstance(vorlage, LineArray):
            if e.rollen_grad:
                raise ValueError(f"'{e.name}': Ein Line-Array laesst sich nicht seitlich kippen")
            ergebnis[e.name] = replace(vorlage, neigung_grad=e.elevation_grad, **ansteuerung)
        else:
            ergebnis[e.name] = replace(
                vorlage, elevation_grad=e.elevation_grad, rollen_grad=e.rollen_grad, **ansteuerung
            )
    return ergebnis


def _winkel(grad: float) -> float:
    """Auf -180 (ausschliesslich) bis 180 Grad."""
    return round(180 - (180 - grad) % 360, 9)


def _bloecke(pfad) -> list[tuple[int, dict]]:
    """Zeilennummer und Angaben je Lautsprecher; prueft den Kopf."""
    kopf: dict[str, str] = {}
    bloecke: list[tuple[int, dict]] = []
    for nummer, zeile in enumerate(lies_csv(pfad)[0].splitlines(), 1):
        zeile = zeile.strip()
        if not zeile or zeile.startswith((";", '";"')):
            continue
        wort, *werte = next(csv.reader([zeile], skipinitialspace=True))
        if wort in ("FileType", "Format", "LengthUnit"):
            kopf[wort] = werte[0].strip() if werte else ""
            continue
        if kopf.get("FileType") != "Loudspeakers":
            raise ValueError(f"{pfad} ist keine XLD-Datei: Der Kopf fehlt")
        if wort == "Label":
            bloecke.append((nummer, {"Label": ",".join(werte).strip()}))
            continue
        if not bloecke:
            raise ValueError(f"Zeile {nummer}: '{wort}' steht vor dem ersten 'Label'")
        daten = bloecke[-1][1]
        if wort in daten:
            raise ValueError(f"Zeile {nummer}: '{wort}' kommt bei diesem Lautsprecher zweimal vor")
        if wort == "Speaker":
            daten[wort] = ",".join(werte).strip()
        elif wort in _ZAHLEN:
            daten[wort] = _zahlen(nummer, wort, werte)
        else:
            warnings.warn(f"Zeile {nummer}: '{wort}' ist unbekannt und fehlt", stacklevel=4)
    if kopf.get("FileType") != "Loudspeakers":
        raise ValueError(f"{pfad} ist keine XLD-Datei: Der Kopf fehlt")
    if kopf.get("LengthUnit", "m") != "m":
        raise ValueError(f"Laengeneinheit '{kopf['LengthUnit']}' ist nicht vorgesehen, nur m")
    if kopf.get("Format") != FORMAT:
        warnings.warn(
            f"XLD-Version '{kopf.get('Format', '')}' ist nicht geprueft, nur {FORMAT}",
            stacklevel=4,
        )
    if not bloecke:
        raise ValueError(f"{pfad} enthaelt keine Lautsprecher")
    return bloecke


def _zahlen(nummer: int, wort: str, werte: list[str]) -> list[float]:
    try:
        zahlen = [float(w) for w in werte]
    except ValueError:
        raise ValueError(f"Zeile {nummer}: '{wort}' braucht Zahlen mit Dezimalpunkt") from None
    if len(zahlen) not in _ZAHLEN[wort] or not np.all(np.isfinite(zahlen)):
        anzahl = " oder ".join(map(str, _ZAHLEN[wort]))
        raise ValueError(f"Zeile {nummer}: '{wort}' braucht {anzahl} endliche Zahlen")
    return zahlen
