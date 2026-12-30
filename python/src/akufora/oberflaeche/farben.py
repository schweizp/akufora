# SPDX-License-Identifier: GPL-3.0-or-later
"""Bausteine der Farbdialoge: Knopf zum Waehlen einer Farbe und Streifen einer Farbskala."""

import numpy as np
from PySide6.QtCore import QEvent, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QColorDialog, QPushButton, QToolTip, QWidget

from akufora.farbskala import Farbskala, _verlauf
from akufora.karte import jede_wievielte
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.sprache import uebersetze as _t


class Farbknopf(QPushButton):
    """Zeigt eine Farbe und laesst sie waehlen."""

    geaendert = Signal(str)

    def __init__(self, farbe: str):
        super().__init__()
        self.setze(farbe)
        self.clicked.connect(self._waehle)

    def setze(self, farbe: str):
        self.farbe = farbe
        feld = QPixmap(40, 14)
        feld.fill(QColor(farbe))
        self.setIconSize(feld.size())
        self.setIcon(QIcon(feld))

    def _waehle(self):
        farbe = QColorDialog.getColor(QColor(self.farbe), self, _t("Farbe wählen"))
        if farbe.isValid():
            self.setze(farbe.name())
            self.geaendert.emit(self.farbe)


def streifen(skala: Farbskala | str, breite: int, hoehe: int) -> QPixmap:
    """Die Farben von niedrig nach hoch."""
    if isinstance(skala, Farbskala) and skala.stufig:
        nummern = np.arange(breite) * len(skala.farben) // breite
        farben = np.array([QColor(skala.farben[i]).getRgbF() for i in nummern])
    else:
        farben = _verlauf(skala)(np.linspace(0, 1, breite))
    zeile = np.round(farben[:, :3] * 255).astype(np.uint8)
    bild = np.repeat(zeile[None], hoehe, axis=0).tobytes()
    daten = QImage(bild, breite, hoehe, 3 * breite, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(daten.copy())


class Textfeld(Beschriftung):
    """Umbrochener Text, der immer die Hoehe aller Zeilen bekommt, auch in einem vollen Feld."""

    def __init__(self):
        super().__init__(wordWrap=True)

    def setText(self, text: str):
        super().setText(text)
        self._halte_hoehe()

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._halte_hoehe()

    def _halte_hoehe(self):
        self.setMinimumHeight(0)  # heightForWidth rechnet sie mit ein, das Feld wuechse nur
        self.setMinimumHeight(max(self.heightForWidth(self.width()), 0))


class Stufenlegende(QWidget):
    """Viele Farbstufen als durchgehender Balken, daneben der Anteil der Plaetze je Stufe.

    stufen: (Farbe, Text) von oben nach unten. Beschriftet sind nur so viele, wie Platz haben; die
    uebrigen nennt der Hinweis an der Maus.
    """

    HOEHE_PX, FARBE_PX, BALKEN_PX = 240, 28, 60

    def __init__(self, stufen: list[tuple[str, str]], anteile: list[float]):
        super().__init__()
        self._stufen, self._anteile = stufen, anteile
        schrift = self.font()
        schrift.setPointSizeF(0.9 * schrift.pointSizeF())
        self.setFont(schrift)
        self._zeile = max(6, self.HOEHE_PX // len(stufen))
        platz = max(1, len(stufen) * self._zeile // self.fontMetrics().height())
        self._jede = jede_wievielte(len(stufen), platz)
        self.setFixedHeight(self._zeile * len(stufen))

    def sizeHint(self) -> QSize:
        return QSize(200, self.height())

    def text(self, nr: int) -> str:
        """Wertebereich und Anteil einer Stufe."""
        anteil = self._anteile[nr]
        prozent = "<1" if 0 < anteil < 0.005 else f"{100 * anteil:.0f}"
        return _t("{stufen}: {prozent} % der Plätze", stufen=self._stufen[nr][1], prozent=prozent)

    def paintEvent(self, _):
        maler, groesster = QPainter(self), max(self._anteile) or 1
        links, hoehe = self.width() - self.BALKEN_PX, self.fontMetrics().height()
        for nr, ((farbe, text), anteil) in enumerate(zip(self._stufen, self._anteile, strict=True)):
            oben = nr * self._zeile
            maler.fillRect(0, oben, self.FARBE_PX, self._zeile, QColor(farbe))
            laenge = round(self.BALKEN_PX * anteil / groesster)
            maler.fillRect(links, oben, laenge, self._zeile - 1, QColor("#8b939c"))
            if nr % self._jede == 0:
                # Oben und unten nicht ueber den Rand hinaus
                y = min(max(oben + (self._zeile - hoehe) // 2, 0), self.height() - hoehe)
                feld = QRect(self.FARBE_PX + 6, y, links - self.FARBE_PX - 10, hoehe)
                maler.drawText(feld, Qt.AlignmentFlag.AlignVCenter, text)
        maler.end()

    def event(self, ereignis):
        if ereignis.type() == QEvent.Type.ToolTip:
            nr = min(max(ereignis.pos().y() // self._zeile, 0), len(self._stufen) - 1)
            QToolTip.showText(ereignis.globalPos(), klar(self.text(nr)), self)
            return True
        return super().event(ereignis)
