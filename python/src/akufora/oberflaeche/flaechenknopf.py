# SPDX-License-Identifier: GPL-3.0-or-later
"""Knoepfe mit Kaestchen: welche Flaechen oder Hoerplaetze ein Bild gemeinsam zeigt."""

from collections.abc import Collection, Sequence

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QMenu, QToolButton

from akufora.diagramm import KURVEN_MAX
from akufora.oberflaeche.ausgabe import gezeigte_plaetze
from akufora.oberflaeche.sprache import uebersetze as _t


class Flaechenauswahl(QObject):
    """Gemeinsamer Stand aller Knoepfe fuer Flaechen oder fuer Hoerplaetze.

    ohne: was abgewaehlt ist; Neues ist also dabei.
    """

    geaendert = Signal()

    def __init__(self):
        super().__init__()
        self.ohne: frozenset[str] = frozenset()

    def setze(self, ohne: Collection[str]):
        if frozenset(ohne) != self.ohne:
            self.ohne = frozenset(ohne)
            self.geaendert.emit()


class Kartenauswahl(QObject):
    """Welche Flaechen sich eine Karte teilen: die des Ergebnisses und dazu angehakte.

    Ein Ergebnis einer anderen Flaeche zeigt wieder nur diese, bis dort eine dazukommt.
    """

    geaendert = Signal()

    def __init__(self):
        super().__init__()
        self.zusammen: frozenset[str] = frozenset()

    def setze(self, zusammen: Collection[str]):
        if frozenset(zusammen) != self.zusammen:
            self.zusammen = frozenset(zusammen)
            self.geaendert.emit()

    def flaechen(self, eigene: str) -> frozenset[str]:
        """Was die Karte zu einem Ergebnis der Flaeche eigene zeigt."""
        return self.zusammen if eigene in self.zusammen else frozenset({eigene})

    def ohne(self, eigene: str, flaechen: Collection[str]) -> frozenset[str]:
        """Dasselbe als Angabe `ohne_flaechen` fuer `ausgabe.zeichne`."""
        return frozenset(flaechen) - self.flaechen(eigene)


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

    HINWEIS = _t(
        "Welche Publikumsflächen das Bild gemeinsam zeigt. Die Wahl gilt in der "
        "Detailauswertung und unter „Diagramme und Bilder“."
    )

    def __init__(self, auswahl: Flaechenauswahl):
        super().__init__()
        self.auswahl = auswahl
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolTip(self.HINWEIS)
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
            alle = self._menue.addAction(self._alletext(len(stand)))
            alle.triggered.connect(lambda: self._zeige_alle())
            keine = self._menue.addAction(_t("Alle abwählen"))
            keine.triggered.connect(lambda: self._zeige_keine())
            self._menue.addSeparator()
            for name, da in stand:
                text = name if da else self._fehltext(name)
                aktion = self._menue.addAction(text.replace("&", "&&"))
                aktion.setData(name)
                aktion.setCheckable(da)
                aktion.setEnabled(da)
                aktion.triggered.connect(self._melde)
        self._hake_an()

    def _fehltext(self, name: str) -> str:
        return _t("{name} (noch nicht gerechnet)", name=name)

    def _aktionen(self):
        return [a for a in self._menue.actions() if a.isCheckable()]

    def _zeige_alle(self):
        self.auswahl.setze(())

    def _zeige_keine(self):
        self.auswahl.setze(self.auswahl.ohne | {a.data() for a in self._aktionen()})

    def _gezeigt(self, name: str) -> bool:
        return name not in self.auswahl.ohne

    def _melde(self):
        hier = {a.data() for a in self._aktionen()}
        aus = {a.data() for a in self._aktionen() if not a.isChecked()}
        self.auswahl.setze((self.auswahl.ohne - hier) | aus)

    def _hake_an(self):
        for aktion in self._aktionen():
            aktion.setChecked(self._gezeigt(aktion.data()))
        an, alle = sum(a.isChecked() for a in self._aktionen()), len(self._stand)
        # Wie viele fehlen, soll auch ohne Blick in die Liste auffallen
        self.setText(self._text(an, alle))

    def _alletext(self, anzahl: int) -> str:
        return _t("Alle zeigen")

    def _text(self, an: int, alle: int) -> str:
        if an == alle:
            return _t("Alle Flächen")
        return _t("Flächen ({an} von {alle})", an=an, alle=alle)


class Platzknopf(Flaechenknopf):
    """Hoerplaetze eines Diagramms; mehr als `KURVEN_MAX` lassen sich nicht anhaken."""

    HINWEIS = _t(
        "Welche Hörplätze das Diagramm zeigt, höchstens {anzahl}: Mehr Kurven wären nicht zu "
        "unterscheiden. Die Wahl gilt in der Detailauswertung und unter „Diagramme und Bilder“.",
        anzahl=KURVEN_MAX,
    )

    def plaetze(self) -> tuple[str, ...]:
        """Was das Diagramm zeigt, siehe `ausgabe.gezeigte_plaetze`."""
        return gezeigte_plaetze([name for name, _ in self._stand], self.auswahl.ohne)

    def _gezeigt(self, name: str) -> bool:
        return name in self.plaetze()

    def _alletext(self, anzahl: int) -> str:
        if anzahl <= KURVEN_MAX:
            return super()._alletext(anzahl)
        return _t("Die ersten {anzahl} zeigen", anzahl=KURVEN_MAX)

    def _hake_an(self):
        super()._hake_an()
        voll = len(self.plaetze()) >= KURVEN_MAX
        for aktion in self._aktionen():
            aktion.setEnabled(aktion.isChecked() or not voll)

    def _text(self, an: int, alle: int) -> str:
        if an == alle:
            return _t("Alle Hörplätze")
        return _t("Hörplätze ({an} von {alle})", an=an, alle=alle)


class Variantenknopf(Flaechenknopf):
    """Welche Varianten nebeneinander stehen."""

    HINWEIS = _t(
        "Welche Varianten nebeneinander stehen. Zur Wahl stehen alle mit demselben, aktuellen "
        "Ergebnis."
    )

    def _fehltext(self, name: str) -> str:
        return _t("{name} (dieses Ergebnis fehlt oder ist veraltet)", name=name)

    def _text(self, an: int, alle: int) -> str:
        if an == alle:
            return _t("Alle Varianten")
        return _t("Varianten ({an} von {alle})", an=an, alle=alle)


class Kartenknopf(Flaechenknopf):
    """Fuer die Karte zu einem Ergebnis: Seine Flaeche ist immer dabei, andere kommen dazu."""

    HINWEIS = _t(
        "Zeigt die Karten weiterer Publikumsflächen im selben Bild, mit gemeinsamer Farbskala. "
        "Zur Wahl stehen Flächen, die mit demselben Verfahren gerechnet sind."
    )

    def __init__(self, auswahl: Kartenauswahl):
        self.eigene = ""
        super().__init__(auswahl)

    def zeige_zu(self, eigene: str, flaechen: Sequence[str], gerechnet: Collection[str]):
        """eigene: Flaeche des Ergebnisses; Uebrige wie bei `zeige`."""
        self.eigene = eigene
        self.zeige(flaechen, gerechnet)

    def _zeige_alle(self):
        self._uebernimm({a.data() for a in self._aktionen()})

    def _zeige_keine(self):
        self._uebernimm(set())

    def _gezeigt(self, name: str) -> bool:
        return name in self.auswahl.flaechen(self.eigene)

    def _melde(self):
        self._uebernimm({a.data() for a in self._aktionen() if a.isChecked()})

    def _uebernimm(self, an: set[str]):
        hier = {a.data() for a in self._aktionen()}
        uebrige = self.auswahl.flaechen(self.eigene) - hier  # gerade nicht gerechnet
        self.auswahl.setze({*an, *uebrige, self.eigene})

    def _hake_an(self):
        super()._hake_an()
        for aktion in self._aktionen():
            aktion.setEnabled(aktion.data() != self.eigene)

    def _text(self, an: int, alle: int) -> str:
        return _t("Nur diese Fläche") if an <= 1 < alle else super()._text(an, alle)
