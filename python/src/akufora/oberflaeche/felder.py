# SPDX-License-Identifier: GPL-3.0-or-later
"""Eingabefelder, die sich nicht unbemerkt verstellen, dazu Farben und Masse nach dem System.

Das Mausrad aendert nur ein Feld, das schon angeklickt ist; sonst blaettert es den Bereich
darunter. Zahlen gelten mit Komma und mit Punkt, gleich welche Sprache das System hat.
"""

import re
from itertools import pairwise

from PySide6.QtCore import QEvent, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QKeySequence, QPalette, QValidator
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.groessen import Frequenzwahl
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.texte import zahlentext

_ZAHL = re.compile(r"([+-]?)(\d*)(?:[.,](\d*))?")
SCHRIFTHOEHE_PX = 16  # Zeilenhoehe, fuer die feste Masse im Code gedacht sind


class Formular(QFormLayout):
    """Beschriftete Felder. Unter macOS blieben sie sonst so schmal wie ihr erster Inhalt."""

    def __init__(self, *angaben):
        super().__init__(*angaben)
        self.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)


def warnfarbe(palette: QPalette) -> QColor:
    """Rot, das auf hellem und auf dunklem Grund lesbar ist."""
    return QColor("#ff8f86" if _ist_dunkel(palette) else "#b3261e")


def nebenfarbe(palette: QPalette) -> QColor:
    """Grau fuer Werte, die nur zu lesen sind."""
    return QColor("#aeb6c0" if _ist_dunkel(palette) else "#5a6370")


def _ist_dunkel(palette: QPalette) -> bool:
    return palette.color(QPalette.ColorRole.Base).lightnessF() < 0.5


def px(feld: QWidget, laenge: int) -> int:
    """Laenge, die mit einer grossen Systemschrift mitwaechst."""
    return max(laenge, round(laenge * feld.fontMetrics().height() / SCHRIFTHOEHE_PX))


def setze_groesse(fenster: QWidget, breite: int, hoehe: int):
    """Anfangsgroesse nach der Schrift; waechst hoechstens bis an den Rand des Bildschirms."""
    platz = 0.9 * fenster.screen().availableSize()
    fenster.resize(min(px(fenster, breite), max(breite, platz.width())),
                   min(px(fenster, hoehe), max(hoehe, platz.height())))  # fmt: skip


def reihe_ein(vorher: QWidget, inhalt: QWidget):
    """Tabulator geht nach `vorher` durch die Felder in inhalt.

    Nachtraeglich angelegte Felder stehen in der Reihenfolge sonst ganz am Ende des Fensters.
    Nicht mit `nextInFocusChain`: PySide 6.11 (macOS) haelt das naechste Feld dann fuer ein Kind
    des vorigen, gibt es mit ihm frei, und das Programm stuerzt ab.
    """
    fenster = inhalt.window()
    felder = [
        feld
        for feld in inhalt.findChildren(QWidget)
        if feld.focusPolicy() & Qt.FocusPolicy.TabFocus
        and feld.focusProxy() is None
        and feld.window() is fenster  # die Liste eines Auswahlfelds ist ein eigenes
    ]
    for eines, naechstes in pairwise([vorher, *felder]):
        QWidget.setTabOrder(eines, naechstes)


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


class Bewertungswahl(Auswahl):
    """A- oder unbewerteter Pegel, sonst wie ueblich: der gesamte A-bewertet, Terzen nicht."""

    def __init__(self):
        super().__init__()
        self.addItem(_t("Wie üblich"), None)
        self.addItem(_t("A-bewertet, dB(A)"), "A")
        self.addItem(_t("Unbewertet (Z)"), "Z")
        self.setToolTip(
            _t(
                "A-bewertet: wie das Ohr, tiefe Töne zählen weniger. Unbewertet: alle Töne zählen "
                "gleich, gut für den Bass.\nWie üblich: der Pegel über alle Terzen A-bewertet, "
                "einzelne Terzen und Bereiche unbewertet."
            )
        )

    def bewertung(self, groesse: str | None) -> str | None:
        """Angabe fuer `Projekt.kartenwerte`; andere Groessen als der Pegel haben keine."""
        return self.currentData() if groesse == "pegel" else None


class Terzwahl(Auswahl):
    """Eine Terz oder, zusammen mit `bis`, ein Bereich aus mehreren.

    Signale zuerst hier verbinden lassen: `bis` richtet sich nach der untersten Terz.
    """

    def __init__(self):
        super().__init__()
        self.addItem(_t("Alle"), None)
        for f in TERZ_MITTENFREQUENZEN:
            self.addItem(zahlentext(f"{f:g}") + " Hz", f)
        self.bis = Auswahl()
        self.bis.setToolTip(_t("Fasst alle Terzen von der oberen bis zu dieser Auswahl zusammen"))
        self.currentIndexChanged.connect(self._fuelle_bis)
        self._fuelle_bis()

    def _fuelle_bis(self, *_):
        """Nur hoehere Terzen; die gewaehlte bleibt, wenn sie noch passt."""
        von, vorher = self.currentData(), self.bis.currentData()
        with QSignalBlocker(self.bis):
            self.bis.clear()
            self.bis.addItem(_t("nur diese Terz") if von is not None else "–", None)
            for f in TERZ_MITTENFREQUENZEN if von is not None else ():
                if f > von:
                    self.bis.addItem(zahlentext(f"{f:g}") + " Hz", f)
            self.bis.setCurrentIndex(max(self.bis.findData(vorher), 0) if vorher else 0)
        self._schalte_bis()

    def setEnabled(self, an: bool):
        super().setEnabled(an)
        self._schalte_bis()

    def _schalte_bis(self):
        self.bis.setEnabled(self.isEnabled() and self.bis.count() > 1)

    def band_hz(self) -> Frequenzwahl | None:
        """Eine Terz, unterste und oberste Terz oder None fuer alle."""
        von, bis = self.currentData(), self.bis.currentData()
        return von if von is None or bis is None else (von, bis)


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
    """Tabelle, die der Tastatur nicht im Weg steht.

    Tab geht zum naechsten Feld des Fensters, die Pfeiltasten wechseln die Zelle. Entf, Kopieren,
    Ausschneiden und Einfuegen bleiben in der Tabelle, sonst traefen sie das im Projekt gewaehlte
    Objekt.
    """

    def __init__(self, *werte):
        super().__init__(*werte)
        self.setTabKeyNavigation(False)
        self._gesperrt: list[QTableWidgetItem] = []

    def sperre(self, feld: QTableWidgetItem):
        """Diese Zelle ist nur zu lesen."""
        feld.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        feld.setForeground(nebenfarbe(self.palette()))
        self._gesperrt.append(feld)

    def changeEvent(self, ereignis):
        super().changeEvent(ereignis)
        if ereignis.type() == QEvent.Type.PaletteChange:  # hell oder dunkel
            self.blockSignals(True)  # keine Eingabe
            for feld in self._gesperrt:
                feld.setForeground(nebenfarbe(self.palette()))
            self.blockSignals(False)

    def event(self, ereignis):
        taste = QKeySequence.StandardKey
        if ereignis.type() == QEvent.Type.ShortcutOverride and any(
            ereignis.matches(t) for t in (taste.Delete, taste.Copy, taste.Cut, taste.Paste)
        ):
            ereignis.accept()
            return True
        return super().event(ereignis)
