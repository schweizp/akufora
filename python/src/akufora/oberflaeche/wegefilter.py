# SPDX-License-Identifier: GPL-3.0-or-later
"""Knopf, der im Reflektogramm und im Saal nur bestimmte Schallwege uebrig laesst."""

from PySide6.QtCore import Signal
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QToolButton

from akufora.oberflaeche.sprache import uebersetze as _t

#: Angabe von `wege.waehle_wege` oder `Projekt.reflexionswege` -> Ueberschrift, Text ohne Filter,
#: Text je Wert und Werte
FILTER = {
    "ordnung": (_t("Reflexionen"), _t("Bis zur 2. Ordnung"), _t("Nur 1. Ordnung"), (1,)),
    "bis_ms": (
        _t("Ankunft"),
        _t("Alle"),
        _t("Bis {wert} ms nach der ersten"),
        (10, 20, 50, 80, 100),
    ),
    "leiser_db": (
        _t("Pegel"),
        _t("Alle"),
        _t("Bis {wert} dB unter dem lautesten"),
        (10, 20, 30),
    ),
}


class Wegefilter(QToolButton):
    """`angaben` enthaelt nur, was eingeschraenkt ist."""

    geaendert = Signal()

    def __init__(self):
        super().__init__()
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolTip(
            _t(
                "Zeigt nur Reflexionen bis zu einer Ordnung, Ankunftszeit oder Lautstärke, im "
                "Diagramm und im Saal"
            )
        )
        self._menue = QMenu(self)
        self.setMenu(self._menue)
        self.gruppen: dict[str, QActionGroup] = {}
        for angabe, (titel, ohne, text, werte) in FILTER.items():
            self._menue.addSection(titel)
            self.gruppen[angabe] = gruppe = QActionGroup(self)
            for wert in (None, *werte):
                aktion = self._menue.addAction(
                    ohne if wert is None else text.replace("{wert}", str(wert))
                )
                aktion.setCheckable(True)
                aktion.setChecked(wert is None)
                aktion.setData(wert)
                gruppe.addAction(aktion)
            gruppe.triggered.connect(self._melde)
        self._beschrifte()

    def angaben(self) -> dict[str, float]:
        gewaehlt = {name: gruppe.checkedAction().data() for name, gruppe in self.gruppen.items()}
        return {name: wert for name, wert in gewaehlt.items() if wert is not None}

    def _melde(self, _aktion):
        self._beschrifte()
        self.geaendert.emit()

    def _beschrifte(self):
        """Ein vergessener Filter faellt so auf."""
        zahl = len(self.angaben())
        self.setText(_t("Filter ({zahl})", zahl=zahl) if zahl else _t("Filter"))
