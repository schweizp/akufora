# SPDX-License-Identifier: GPL-3.0-or-later
"""Eingabefelder, die sich nicht unbemerkt verstellen.

Das Mausrad aendert nur ein Feld, das schon angeklickt ist; sonst blaettert es den Bereich
darunter. Zahlen gelten mit Komma und mit Punkt, gleich welche Sprache das System hat.
"""

import re

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QValidator
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QSpinBox, QTableWidget

_ZAHL = re.compile(r"([+-]?)(\d*)(?:[.,](\d*))?")


class _RuhigesRad:
    def __init__(self, *werte, **angaben):
        super().__init__(*werte, **angaben)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # das Rad allein waehlt kein Feld

    def wheelEvent(self, ereignis):
        if self.hasFocus():
            super().wheelEvent(ereignis)
        else:
            ereignis.ignore()  # bekommt der Bereich darunter


class Auswahl(_RuhigesRad, QComboBox):
    pass


class Ganzzahlfeld(_RuhigesRad, QSpinBox):
    pass


class Zahlenfeld(_RuhigesRad, QDoubleSpinBox):
    """Qt haelt das jeweils andere Zeichen fuer eine Tausendertrennung: 1.5 ergaebe 15."""

    def _zahltext(self, text: str) -> str:
        text = text.removeprefix(self.prefix()).removesuffix(self.suffix())
        return text.strip().replace("\N{MINUS SIGN}", "-")

    def valueFromText(self, text: str) -> float:
        if text == self.specialValueText() and text:
            return self.minimum()
        try:
            return float(self._zahltext(text).replace(",", "."))
        except ValueError:
            return self.value()

    def validate(self, text: str, stelle: int):
        zustand = QValidator.State
        if text == self.specialValueText() and text:
            return zustand.Acceptable, text, stelle
        zahl = self._zahltext(text)
        teile = _ZAHL.fullmatch(zahl)
        if teile is None or len(teile[3] or "") > self.decimals():
            return zustand.Invalid, text, stelle
        if teile[1] == "-" and self.minimum() >= 0:
            return zustand.Invalid, text, stelle
        if not (teile[2] or teile[3]):
            return zustand.Intermediate, text, stelle
        wert = float(zahl.replace(",", "."))
        if self.minimum() <= wert <= self.maximum():
            return zustand.Acceptable, text, stelle
        # Weitere Ziffern vergroessern nur den Betrag
        zu_gross = wert > max(self.maximum(), 0) or wert < min(self.minimum(), 0)
        return (zustand.Invalid if zu_gross else zustand.Intermediate), text, stelle


class Tafel(QTableWidget):
    """Behaelt die Taste Entf fuer sich, sonst loeschte sie das im Projekt gewaehlte Objekt."""

    def event(self, ereignis):
        if ereignis.type() == QEvent.Type.ShortcutOverride and ereignis.matches(
            QKeySequence.StandardKey.Delete
        ):
            ereignis.accept()
            return True
        return super().event(ereignis)
