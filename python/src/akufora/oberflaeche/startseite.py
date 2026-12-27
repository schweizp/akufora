# SPDX-License-Identifier: GPL-3.0-or-later
"""Erste Schritte in der Mitte des Fensters, solange das Projekt leer ist."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

SCHRITTE = {  # Name -> Beschriftung und Erklaerung
    "beispiel": ("Beispielsaal laden", "Fertiger Saal zum Ausprobieren"),
    "modell": ("Raummodell importieren …", "OBJ, glTF, DXF, IFC oder SKP aus dem 3D-Programm"),
    "saal": ("Rechtecksaal anlegen …", "Einfacher Saal aus Länge, Breite und Höhe"),
    "projekt": ("Projekt öffnen …", "Eine gespeicherte Projektdatei"),
}


class Startseite(QWidget):
    gewaehlt = Signal(str)  # Name aus `SCHRITTE`

    def __init__(self):
        super().__init__()
        self.knoepfe: dict[str, QPushButton] = {}
        spalte = QVBoxLayout(self)
        spalte.addStretch(2)
        titel = QLabel("Womit beginnen?")
        schrift = titel.font()
        schrift.setPointSizeF(1.6 * schrift.pointSizeF())
        titel.setFont(schrift)
        spalte.addWidget(titel, alignment=Qt.AlignmentFlag.AlignHCenter)
        for name, (text, erklaerung) in SCHRITTE.items():
            knopf = QPushButton(text)
            knopf.setFixedWidth(280)
            knopf.setMinimumHeight(34)
            knopf.setAccessibleDescription(erklaerung)
            knopf.clicked.connect(lambda _=False, n=name: self.gewaehlt.emit(n))
            self.knoepfe[name] = knopf
            spalte.addSpacing(14)
            spalte.addWidget(knopf, alignment=Qt.AlignmentFlag.AlignHCenter)
            spalte.addWidget(QLabel(erklaerung), alignment=Qt.AlignmentFlag.AlignHCenter)
        spalte.addStretch(3)
