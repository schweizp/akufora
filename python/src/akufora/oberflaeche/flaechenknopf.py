# SPDX-License-Identifier: GPL-3.0-or-later
"""Knopf mit Kaestchen: welche Publikumsflaechen gemeinsam ausgewertet werden."""

from collections.abc import Collection, Sequence

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QMenu, QToolButton

from akufora.oberflaeche.sprache import uebersetze as _t


class Flaechenauswahl(QObject):
    """Gemeinsamer Stand aller Knoepfe. ohne: abgewaehlte Flaechen, neue sind also dabei."""

    geaendert = Signal()

    def __init__(self):
        super().__init__()
        self.ohne: frozenset[str] = frozenset()

    def setze(self, ohne: Collection[str]):
        if frozenset(ohne) != self.ohne:
            self.ohne = frozenset(ohne)
            self.geaendert.emit()


class _Menue(QMenu):
    """Bleibt beim Anhaken offen, damit sich mehrere Flaechen nacheinander waehlen lassen."""

    def mouseReleaseEvent(self, ereignis):
        aktion = self.activeAction()
        if aktion is not None and aktion.isEnabled() and aktion.isCheckable():
            aktion.trigger()
        else:
            super().mouseReleaseEvent(ereignis)

    def keyPressEvent(self, ereignis):
        aktion = self.activeAction()
        if ereignis.key() == Qt.Key.Key_Space and aktion is not None and aktion.isEnabled():
            aktion.trigger()
        else:
            super().keyPressEvent(ereignis)


class Flaechenknopf(QToolButton):
    """`zeige` nach jeder Aenderung am Projekt aufrufen."""

    def __init__(self, auswahl: Flaechenauswahl):
        super().__init__()
        self.auswahl = auswahl
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolTip(
            _t(
                "Welche Publikumsflächen das Bild gemeinsam zeigt. Die Wahl gilt in der "
                "Detailauswertung und unter „Diagramme und Bilder“."
            )
        )
        self._menue = _Menue(self)
        self.setMenu(self._menue)
        self._stand: tuple = ()
        auswahl.geaendert.connect(self._hake_an)
        self._hake_an()

    def zeige(self, flaechen: Sequence[str], gerechnet: Collection[str]):
        """flaechen: alle des Projekts; ohne Ergebnis steht eine grau in der Liste."""
        stand = tuple((name, name in gerechnet) for name in flaechen)
        if stand != self._stand:  # sonst schloesse sich das Menue beim Anhaken
            self._stand = stand
            self._menue.clear()
            alle = self._menue.addAction(_t("Alle zeigen"))
            alle.triggered.connect(lambda: self.auswahl.setze(()))
            self._menue.addSeparator()
            for name, da in stand:
                text = name if da else _t("{name} (noch nicht gerechnet)", name=name)
                aktion = self._menue.addAction(text.replace("&", "&&"))
                aktion.setData(name)
                aktion.setCheckable(da)
                aktion.setEnabled(da)
                aktion.triggered.connect(self._melde)
        self._hake_an()

    def _aktionen(self):
        return [a for a in self._menue.actions() if a.isCheckable()]

    def _melde(self):
        hier = {a.data() for a in self._aktionen()}
        aus = {a.data() for a in self._aktionen() if not a.isChecked()}
        self.auswahl.setze((self.auswahl.ohne - hier) | aus)

    def _hake_an(self):
        for aktion in self._aktionen():
            aktion.setChecked(aktion.data() not in self.auswahl.ohne)
        an, alle = sum(a.isChecked() for a in self._aktionen()), len(self._stand)
        # Wie viele fehlen, soll auch ohne Blick in die Liste auffallen
        text = (
            _t("Alle Flächen") if an == alle else _t("Flächen ({an} von {alle})", an=an, alle=alle)
        )
        self.setText(text)
