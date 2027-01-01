# SPDX-License-Identifier: GPL-3.0-or-later
"""Gespeicherte Farbeinstellungen der Karten je Groesse (Pflichtenheft, "Mappings im Detail")."""

from dataclasses import asdict, dataclass

import numpy as np

from akufora.farbskala import Toleranzband
from akufora.groessen import groesse as finde_groesse

MAX_FESTE_STUFEN = 40


@dataclass(frozen=True)
class Darstellung:
    """Ohne Angaben richten sich Bereich und Stufen nach den Werten.

    stufe: feste Breite einer Farbstufe; ohne sie waehlt `karte.passende_stufe` die Breite, bei
        festen Enden gilt die uebliche der Groesse.
    von, bis: feste Enden der Skala, nur beide zusammen.
    stufenlos, toleranzband: wie bei `karte.zeichne_karte`. differenzstufe: Breite einer Farbstufe
        in Differenzkarten.
    stufenzahl: hoechstens so viele Stufen, wenn die Enden nicht fest sind; ohne sie
        `karte.MAX_STUFEN`.
    farbskala: Name einer Farbskala nur fuer diese Groesse, etwa mit festen Werten; sonst gilt die
        des Projekts.
    isolinien, histogramm: wie bei `karte.zeichne_karte`. ziel_von, ziel_bis: Zielbereich, auch nur
        eine der beiden. Diese vier gelten nicht fuer Differenzkarten.
    """

    stufe: float | None = None
    von: float | None = None
    bis: float | None = None
    stufenlos: bool = False
    toleranzband: Toleranzband | None = None
    differenzstufe: float | None = None
    farbskala: str | None = None
    isolinien: bool | tuple[float, ...] = False
    ziel_von: float | None = None
    ziel_bis: float | None = None
    histogramm: bool = False
    stufenzahl: int | None = None

    def __post_init__(self):
        for stufe in (self.stufe, self.differenzstufe):
            if stufe is not None and not 0 < stufe < np.inf:
                raise ValueError("Stufe muss größer 0 sein")
        if self.stufenzahl is not None and not 2 <= self.stufenzahl <= MAX_FESTE_STUFEN:
            raise ValueError(f"Es gehen 2 bis {MAX_FESTE_STUFEN} Farbstufen")
        if (self.von is None) != (self.bis is None):
            raise ValueError("Feste Grenzen brauchen ein unteres und ein oberes Ende")
        if self.von is not None and not -np.inf < self.von < self.bis < np.inf:
            raise ValueError("Das obere Ende der Skala muss über dem unteren liegen")
        if not isinstance(self.isolinien, bool):
            linien = tuple(sorted({float(w) for w in self.isolinien}))
            if not linien or not np.all(np.isfinite(linien)):
                raise ValueError("Isolinien brauchen mindestens einen Wert")
            object.__setattr__(self, "isolinien", linien)
        if self.ziel is not None and not self.ziel[0] < self.ziel[1]:
            raise ValueError("Das obere Ende des Zielbereichs muss über dem unteren liegen")

    @property
    def ziel(self) -> tuple[float, float] | None:
        """Zielbereich, einseitig mit -inf oder inf."""
        if self.ziel_von is None and self.ziel_bis is None:
            return None
        return (
            -np.inf if self.ziel_von is None else self.ziel_von,
            np.inf if self.ziel_bis is None else self.ziel_bis,
        )

    @property
    def automatisch(self) -> bool:
        """Ob sich die Stufen nach den Werten richten."""
        return self.stufe is None and self.von is None

    def vorgaben(self, groesse: str) -> dict:
        """Parameter fuer `karte.zeichne_karte`, ohne farbskala."""
        angaben = {}
        if self.automatisch:
            angaben["automatisch"] = True
        if self.stufe is not None:
            angaben["stufe"] = self.stufe
        if self.von is not None:
            angaben["grenzen"] = self.grenzen(groesse)
        if self.stufenzahl is not None:
            angaben["stufenzahl"] = self.stufenzahl
        if self.stufenlos:
            angaben["stufenlos"] = True
        if self.toleranzband is not None:
            angaben["toleranzband"] = self.toleranzband
        return angaben

    def auflagen(self) -> dict:
        """Was `karte.zeichne_karte` ueber die Farben zeichnet; die 3D-Bilder koennen das nicht."""
        angaben = {}
        if self.isolinien is not False:
            angaben["isolinien"] = self.isolinien
        if self.ziel is not None:
            angaben["ziel"] = self.ziel
        if self.histogramm:
            angaben["histogramm"] = True
        return angaben

    def grenzen(self, groesse: str) -> np.ndarray:
        """Stufengrenzen von `von` bis `bis`; geht es nicht auf, ist die oberste Stufe schmaler."""
        stufe = self.stufe or finde_groesse(groesse).stufe
        anzahl = int(np.ceil((self.bis - self.von) / stufe - 1e-9))
        if anzahl > MAX_FESTE_STUFEN:
            raise ValueError(
                f"Von {self.von:g} bis {self.bis:g} sind es {anzahl} Farbstufen, höchstens "
                f"{MAX_FESTE_STUFEN} gehen: breitere Stufen wählen"
            )
        return np.append(np.round(self.von + stufe * np.arange(anzahl), 9), self.bis)

    def als_json(self) -> dict:
        """Nur, was von den Vorgaben abweicht."""
        # Kein Vergleich mit ==: Auch 0.0 ist gleich False, als Grenze aber eine Angabe
        angaben = {f: w for f, w in asdict(self).items() if w is not None and w is not False}
        band = angaben.get("toleranzband")
        if band and band["bezug"] is None:  # Versionen bis 0.2.0 kennen die Angabe nicht
            del band["bezug"]
        return angaben


def aus_json(daten: dict) -> Darstellung:
    band = daten.get("toleranzband")
    if ("von" in daten) != ("bis" in daten):  # aeltere Dateien ohne die Grenze 0
        daten = {"von": 0.0, "bis": 0.0, **daten}
    return Darstellung(**{**daten, "toleranzband": Toleranzband(**band) if band else None})
