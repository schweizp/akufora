# SPDX-License-Identifier: GPL-3.0-or-later
"""Erste Schritte in der Mitte des Fensters, solange das Projekt leer ist."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from akufora.oberflaeche.felder import px
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.symbole import symbol

SCHRITTE = {  # Name -> Beschriftung und Erklaerung
    "beispiel": (_t("Beispielsaal laden"), _t("Fertiger Saal zum Ausprobieren")),
    "modell": (
        _t("Raummodell importieren …"),
        _t("OBJ, glTF, DXF, IFC oder SKP, auch 2D-Pläne als DXF"),
    ),
    "saal": (_t("Saal bauen"), _t("Aus Maßen, mit Dach, Bühne, Rang und Stützen")),
    "projekt": (_t("Projekt öffnen …"), _t("Eine gespeicherte Projektdatei")),
}
SYMBOLE = {"beispiel": "saal", "modell": "importieren", "saal": "baumodus", "projekt": "oeffnen"}
ZULETZT = 5  # mehr nennt das Menue Datei
BREITE_PX = 280
ABSTAND_PX = 48


def _titel(text: str, groesse: float, fett: bool = False, **angaben) -> Beschriftung:
    titel = Beschriftung(text, **angaben)
    schrift = titel.font()
    schrift.setPointSizeF(groesse * schrift.pointSizeF())
    schrift.setBold(fett)
    titel.setFont(schrift)
    return titel


class Projektknopf(QPushButton):
    """Ein Projekt: gross der Name, darunter der Ordner."""

    def __init__(self, pfad: Path, breite: int):
        super().__init__()
        self.setFixedWidth(breite)
        self.setToolTip(klar(str(pfad)))  # der ganze Ort
        self.setAccessibleName(_t("{stem} öffnen", stem=pfad.stem))
        self.setAccessibleDescription(str(pfad.parent))
        zeilen = QVBoxLayout(self)
        rand = px(self, 10)
        zeilen.setContentsMargins(rand, px(self, 6), rand, px(self, 6))
        zeilen.setSpacing(0)
        for text, groesse, fett, kuerzung in (
            (pfad.stem, 1.1, True, Qt.TextElideMode.ElideRight),
            (str(pfad.parent), 1.0, False, Qt.TextElideMode.ElideMiddle),
        ):
            zeile = _titel("", groesse, fett)
            zeile.setText(zeile.fontMetrics().elidedText(text, kuerzung, breite - 2 * rand))
            zeile.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            zeilen.addWidget(zeile)
        self.setFixedHeight(zeilen.sizeHint().height())  # ein Knopf kennt nur seinen eigenen Text


class Startseite(QWidget):
    gewaehlt = Signal(str)  # Name aus `SCHRITTE`
    projekt_gewaehlt = Signal(object)  # Pfad eines zuletzt geoeffneten Projekts

    def __init__(self):
        super().__init__()
        self.knoepfe: dict[str, QPushButton] = {}
        self.zuletzt: list[QPushButton] = []
        self._pfade: list[Path] = []
        mitte = Qt.AlignmentFlag.AlignHCenter
        seite = QVBoxLayout(self)
        # Die Seite bricht selbst um, das Fenster darf schmaler werden als beide Spalten
        seite.setSizeConstraint(QVBoxLayout.SizeConstraint.SetNoConstraint)
        seite.addStretch(2)
        self._frage = _titel(_t("Womit beginnen?"), 1.6)
        seite.addWidget(self._frage, alignment=mitte)
        seite.addSpacing(10)
        self._spalten = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._spalten.setSpacing(0)
        seite.addLayout(self._spalten)
        seite.addStretch(3)

        # Wer schon Projekte hat, will meist dort weitermachen: links und zuerst
        self._links = QWidget(visible=False)
        self._liste = QVBoxLayout(self._links)
        self._liste.setContentsMargins(0, 0, 0, 0)
        self._liste.setSpacing(px(self, 6))
        self._kopf = _titel(_t("Zuletzt geöffnet"), 1.2, fett=True)
        self._liste.addWidget(self._kopf)
        self._liste.addStretch()
        self._rechts = QWidget()
        spalte = QVBoxLayout(self._rechts)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(px(self, 6))
        self._titel = _titel(_t("Neu oder aus einer Datei"), 1.2, fett=True, visible=False)
        spalte.addWidget(self._titel)
        self._spalten.addStretch()
        self._spalten.addWidget(self._links, alignment=mitte)
        self._spalten.addSpacing(0)
        self._spalten.addWidget(self._rechts, alignment=mitte)
        self._spalten.addStretch()
        for name, (text, erklaerung) in SCHRITTE.items():
            knopf = QPushButton(text)
            knopf.setFixedWidth(px(self, BREITE_PX))
            knopf.setMinimumHeight(px(self, 34))
            knopf.setAccessibleDescription(erklaerung)
            knopf.clicked.connect(lambda _=False, n=name: self.gewaehlt.emit(n))
            self.knoepfe[name] = knopf
            spalte.addWidget(knopf, alignment=mitte)
            spalte.addWidget(Beschriftung(erklaerung), alignment=mitte)
        spalte.addStretch()
        self.bebildere()
        self._ordne()

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._ordne()

    def _ordne(self):
        """Beide Spalten nebeneinander oder, wenn es zu schmal ist, untereinander.

        Die Liste zeigt so viele Projekte, wie Platz haben, mindestens eines. Sonst machte sie das
        ganze Fenster hoeher.
        """
        breite, abstand = px(self, BREITE_PX), px(self, ABSTAND_PX)
        schmal = self.width() < 2 * breite + abstand + px(self, 24)
        richtung = QBoxLayout.Direction
        self._spalten.setDirection(richtung.TopToBottom if schmal else richtung.LeftToRight)
        luecke = self._spalten.itemAt(2).spacerItem()
        weite = (px(self, 14) if schmal else abstand) if self.zuletzt else 0
        fest = QSizePolicy.Policy.Fixed
        luecke.changeSize(0 if schmal else weite, weite if schmal else 0, fest, fest)
        # Selbst gerechnet: Qt kennt die neuen Hoehen erst beim naechsten Zeichnen
        rand = self.layout().contentsMargins()
        rechts = self._rechts.layout().sizeHint().height()
        self._rechts.setMinimumHeight(rechts)
        oben = rand.top() + rand.bottom() + self._frage.sizeHint().height()
        oben += 10 + 4 * max(self.layout().spacing(), 0)

        def hoehe(anzahl: int) -> int:
            links = self._kopf.sizeHint().height() if anzahl else 0
            links += sum(k.height() + self._liste.spacing() for k in self.zuletzt[:anzahl])
            return oben + (links + weite + rechts if schmal else max(links, rechts))

        self.setMinimumSize(breite + px(self, 24), hoehe(min(len(self.zuletzt), 1)))
        for nr, knopf in enumerate(self.zuletzt):
            knopf.setVisible(nr == 0 or hoehe(nr + 1) <= self.height())

    def bebildere(self):
        for name, knopf in self.knoepfe.items():
            knopf.setIcon(symbol(SYMBOLE[name]))

    def zeige_zuletzt(self, pfade: list[Path]):
        pfade = pfade[:ZULETZT]
        if pfade == self._pfade:
            return
        for knopf in self.zuletzt:
            self._liste.removeWidget(knopf)
            knopf.hide()
            knopf.deleteLater()  # vielleicht hat gerade dieser Knopf den Wechsel ausgeloest
        self._pfade, self.zuletzt = pfade, []
        for nr, pfad in enumerate(pfade):
            knopf = Projektknopf(pfad, px(self, BREITE_PX))
            knopf.clicked.connect(lambda _=False, p=pfad: self.projekt_gewaehlt.emit(p))
            self._liste.insertWidget(nr + 1, knopf)
            self.zuletzt.append(knopf)
        reihe = [*self.zuletzt, *self.knoepfe.values()]
        for vorher, nachher in zip(reihe, reihe[1:], strict=False):
            self.setTabOrder(vorher, nachher)
        self._links.setVisible(bool(pfade))
        self._titel.setVisible(bool(pfade))
        self._ordne()
