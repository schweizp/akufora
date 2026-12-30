# SPDX-License-Identifier: GPL-3.0-or-later
"""Erste Schritte in der Mitte des Fensters, solange das Projekt leer ist."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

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
ZULETZT = 3  # mehr nennt das Menue Datei
BREITE_PX = 280


class Startseite(QWidget):
    gewaehlt = Signal(str)  # Name aus `SCHRITTE`
    projekt_gewaehlt = Signal(object)  # Pfad eines zuletzt geoeffneten Projekts

    def __init__(self):
        super().__init__()
        self.knoepfe: dict[str, QPushButton] = {}
        self.zuletzt: list[QPushButton] = []
        self._pfade: list[Path] = []
        mitte = Qt.AlignmentFlag.AlignHCenter
        spalte = QVBoxLayout(self)
        spalte.addStretch(2)
        titel = Beschriftung(_t("Womit beginnen?"))
        schrift = titel.font()
        schrift.setPointSizeF(1.6 * schrift.pointSizeF())
        titel.setFont(schrift)
        spalte.addWidget(titel, alignment=mitte)
        for name, (text, erklaerung) in SCHRITTE.items():
            knopf = QPushButton(text)
            knopf.setFixedWidth(px(self, BREITE_PX))
            knopf.setMinimumHeight(px(self, 34))
            knopf.setAccessibleDescription(erklaerung)
            knopf.clicked.connect(lambda _=False, n=name: self.gewaehlt.emit(n))
            self.knoepfe[name] = knopf
            spalte.addSpacing(10)
            spalte.addWidget(knopf, alignment=mitte)
            spalte.addWidget(Beschriftung(erklaerung), alignment=mitte)
        self.bebildere()
        spalte.addSpacing(10)
        self._titel = Beschriftung(_t("Zuletzt geöffnet"), visible=False)
        spalte.addWidget(self._titel, alignment=mitte)
        self._liste = QVBoxLayout()
        self._liste.setSpacing(2)
        spalte.addLayout(self._liste)
        spalte.addStretch(3)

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
        breite = px(self, BREITE_PX)
        for pfad in pfade:
            knopf = QPushButton(flat=True)
            knopf.setFixedWidth(breite)
            text = knopf.fontMetrics().elidedText(
                f"{pfad.stem}  –  {pfad.parent.name or pfad.parent}",
                Qt.TextElideMode.ElideRight,
                breite - px(self, 24),
            )
            knopf.setText(text.replace("&", "&&"))
            knopf.setToolTip(klar(str(pfad)))  # der ganze Ort
            knopf.setAccessibleName(_t("{stem} öffnen", stem=pfad.stem))
            knopf.clicked.connect(lambda _=False, p=pfad: self.projekt_gewaehlt.emit(p))
            self._liste.addWidget(knopf, alignment=Qt.AlignmentFlag.AlignHCenter)
            self.zuletzt.append(knopf)
        self._titel.setVisible(bool(pfade))
