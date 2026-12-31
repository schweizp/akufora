# SPDX-License-Identifier: GPL-3.0-or-later
"""Ein 2D-Plan zum Ansehen, Anklicken und Nachzeichnen."""

from collections.abc import Mapping

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QWidget

from akufora.oberflaeche import einstellungen
from akufora.oberflaeche.felder import nebenfarbe, px
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.saalplan import im_vieleck

FANG_PX, ZUG_PX = 11, 4


class Planbild(QWidget):
    """Alle Orte in Zeichnungseinheiten, y nach oben. Das Rad vergroessert, Ziehen verschiebt."""

    angeklickt = Signal(object, float)  # Ort (2,) und Fangweite, beide in Zeichnungseinheiten
    gezeichnet = Signal(object)  # Ecken (E, 2) des nachgezeichneten Umrisses
    zeichnet_neu = Signal()  # eine Ecke mehr oder weniger, oder abgebrochen

    def __init__(self, linien: Mapping[str, list[np.ndarray]]):
        super().__init__()
        self.umriss: np.ndarray | None = None  # gewaehlter Umriss
        self.stirnwand: int | None = None
        self.zug: list[np.ndarray] | None = None  # Ecken beim Nachzeichnen, sonst None
        punkte = np.concatenate([z for zuege in linien.values() for z in zuege])
        # Einzelne Reste weit weg vom Plan sollen ihn nicht zum Punkt schrumpfen lassen
        self._kasten = np.percentile(punkte, [1, 99], axis=0)
        self._null = self._kasten.mean(axis=0)  # Plaene liegen oft weit weg vom Ursprung
        self._enden = {n: np.concatenate(zuege) for n, zuege in linien.items()}
        self._pfade = {n: self._pfad(zuege) for n, zuege in linien.items()}
        self.sichtbar = set(linien)
        self._mitte, self._massstab = self._null, 1.0
        self._von_hand = False  # ob der Ausschnitt gewaehlt ist und beim Vergroessern bleibt
        self._maus: np.ndarray | None = None
        self._griff: tuple[QPointF, np.ndarray] | None = None
        self._zieht = False
        self.setMinimumSize(px(self, 360), px(self, 300))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(_t("Plan"))

    def sizeHint(self) -> QSize:
        return QSize(px(self, 640), px(self, 560))

    def _pfad(self, zuege: list[np.ndarray]) -> QPainterPath:
        pfad = QPainterPath()
        for zug in zuege:
            pfad.addPolygon(QPolygonF([QPointF(*p) for p in (zug - self._null).tolist()]))
        return pfad

    # Abbildung

    def passe_ein(self):
        """Zeigt den ganzen Plan und den gewaehlten Umriss."""
        orte = self._kasten if self.umriss is None else np.vstack([self._kasten, self.umriss])
        tief, hoch = orte.min(axis=0), orte.max(axis=0)
        weite = np.maximum(hoch - tief, 1e-9 + 1e-3 * np.max(hoch - tief))
        self._mitte = (tief + hoch) / 2
        self._massstab = 0.92 * min(self.width() / weite[0], self.height() / weite[1])
        self._von_hand = False
        self.update()

    def bildort(self, ort) -> QPointF:
        x, y = (np.asarray(ort) - self._mitte) * self._massstab
        return QPointF(self.width() / 2 + x, self.height() / 2 - y)

    def ort(self, bildort: QPointF) -> np.ndarray:
        weg = np.array([bildort.x() - self.width() / 2, self.height() / 2 - bildort.y()])
        return self._mitte + weg / self._massstab

    def _form(self, ecken) -> QPolygonF:
        return QPolygonF([self.bildort(e) for e in ecken])

    # Nachzeichnen

    def beginne_zug(self):
        self.zug = []
        self.setFocus()
        self._melde_zug()

    def beende_zug(self):
        """Bricht ab; ohne Wirkung, wenn gerade niemand zeichnet."""
        if self.zug is not None:
            self.zug = None
            self._melde_zug()

    def schliesse_zug(self):
        if self.zug is not None and len(self.zug) >= 3:
            ecken, self.zug = np.array(self.zug), None
            self.gezeichnet.emit(ecken)
            self._melde_zug()

    def nimm_ecke_zurueck(self):
        if self.zug:
            self.zug.pop()
            self._melde_zug()

    def _melde_zug(self):
        self.setCursor(
            Qt.CursorShape.ArrowCursor if self.zug is None else Qt.CursorShape.CrossCursor
        )
        self.zeichnet_neu.emit()
        self.update()

    def raste_ein(self, ort: np.ndarray) -> np.ndarray:
        """Naechstes Linienende in der Naehe, sonst der Ort selbst."""
        enden = [self._enden[n] for n in self.sichtbar]
        if not enden:
            return ort
        enden = np.concatenate(enden)
        nah = enden[(np.abs(enden - ort) <= FANG_PX / self._massstab).all(axis=1)]
        return nah[np.argmin(np.linalg.norm(nah - ort, axis=1))] if len(nah) else ort

    def _setze_ecke(self, ort: np.ndarray):
        if len(self.zug) >= 3 and self._am_anfang(ort):
            self.schliesse_zug()
            return
        ort = self.raste_ein(ort)
        if not self.zug or np.linalg.norm(ort - self.zug[-1]) * self._massstab > 1:
            self.zug.append(ort)
            self._melde_zug()

    def _am_anfang(self, ort: np.ndarray) -> bool:
        return np.linalg.norm(ort - self.zug[0]) * self._massstab <= FANG_PX

    # Zeichnen

    def resizeEvent(self, _ereignis):
        if not self._von_hand:
            self.passe_ein()

    def paintEvent(self, _ereignis):
        maler, palette = QPainter(self), self.palette()
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.fillRect(self.rect(), palette.color(QPalette.ColorRole.Base))
        text = palette.color(QPalette.ColorRole.Text)
        betont = palette.color(QPalette.ColorRole.Highlight)
        null, s = self.bildort(self._null), self._massstab
        lage = QTransform(s, 0, 0, -s, null.x(), null.y())
        stift = QPen(nebenfarbe(palette), 1)
        stift.setCosmetic(True)
        maler.setPen(stift)
        for name in self.sichtbar:
            maler.drawPath(lage.map(self._pfade[name]))
        if self.umriss is not None and self.zug is None:
            self._zeichne_umriss(maler, text, betont)
        if self.zug is not None:
            self._zeichne_zug(maler, betont)

    def _zeichne_umriss(self, maler: QPainter, text: QColor, betont: QColor):
        innen = QColor(betont)
        innen.setAlpha(50)
        maler.setBrush(innen)
        maler.setPen(QPen(betont, 2))
        maler.drawPolygon(self._form(self.umriss))
        if self.stirnwand is None:
            return
        a, b = self.umriss[self.stirnwand], self.umriss[(self.stirnwand + 1) % len(self.umriss)]
        maler.setPen(QPen(betont, 6))
        maler.drawLine(self.bildort(a), self.bildort(b))
        # Schild mit eigenem Grund, damit es ueber den Linien des Plans lesbar bleibt
        mitte, schrift = self.bildort((a + b) / 2), _t("Stirnwand")
        masse = maler.fontMetrics().boundingRect(schrift)
        feld = QRectF(0, 0, masse.width() + 12, masse.height() + 6)
        feld.moveCenter(mitte)
        feld.moveLeft(max(2, min(feld.left(), self.width() - feld.width() - 2)))
        feld.moveTop(max(2, min(feld.top(), self.height() - feld.height() - 2)))
        maler.setPen(QPen(betont, 1))
        maler.setBrush(self.palette().color(QPalette.ColorRole.Base))
        maler.drawRoundedRect(feld, 3, 3)
        maler.setPen(text)
        maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, schrift)

    def _zeichne_zug(self, maler: QPainter, betont: QColor):
        orte = list(self.zug)
        if self._maus is not None:
            zu = len(orte) >= 3 and self._am_anfang(self._maus)
            orte.append(orte[0] if zu else self.raste_ein(self._maus))
        maler.setPen(QPen(betont, 2))
        maler.setBrush(Qt.BrushStyle.NoBrush)
        maler.drawPolyline(self._form(orte))
        maler.setBrush(betont)
        for ort in orte:
            maler.drawEllipse(self.bildort(ort), 4, 4)

    # Maus und Tasten

    def mousePressEvent(self, ereignis):
        if ereignis.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._griff, self._zieht = (ereignis.position(), self._mitte), False

    def mouseMoveEvent(self, ereignis):
        self._maus = self.ort(ereignis.position())
        if self._griff is not None:
            anfang, mitte = self._griff
            weg = ereignis.position() - anfang
            self._zieht = self._zieht or weg.manhattanLength() > ZUG_PX
            if self._zieht:
                self._von_hand = True
                self._mitte = mitte - np.array([weg.x(), -weg.y()]) / self._massstab
                self.update()
        elif self.zug is not None:
            self.update()

    def mouseReleaseEvent(self, ereignis):
        griff, self._griff = self._griff, None
        if griff is None or self._zieht or ereignis.button() != Qt.MouseButton.LeftButton:
            return
        ort = self.ort(ereignis.position())
        if self.zug is None:
            self.angeklickt.emit(ort, FANG_PX / self._massstab)
        else:
            self._setze_ecke(ort)

    def leaveEvent(self, _ereignis):
        self._maus = None
        self.update()

    def wheelEvent(self, ereignis):
        self.vergroessere(1.2 ** einstellungen.radschritte(ereignis), ereignis.position())
        ereignis.accept()

    def vergroessere(self, faktor: float, um: QPointF | None = None):
        """Um einen Punkt des Bilds, ohne Angabe um die Mitte."""
        self._von_hand = True
        um = um or QPointF(self.width() / 2, self.height() / 2)
        fest = self.ort(um)
        ganz = 0.92 * self.width() / max(float(np.ptp(self._kasten, axis=0).max()), 1e-9)
        self._massstab = float(np.clip(self._massstab * faktor, ganz / 20, ganz * 5000))
        self._mitte = self._mitte + fest - self.ort(um)
        self.update()

    def keyPressEvent(self, ereignis):
        taste = ereignis.key()
        if taste in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self.vergroessere(1.25 if taste == Qt.Key.Key_Plus else 0.8)
        elif self.zug is None:
            super().keyPressEvent(ereignis)
        elif taste in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.schliesse_zug()
        elif taste in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            self.nimm_ecke_zurueck()
        elif taste == Qt.Key.Key_Escape:  # schliesst sonst den Dialog
            self.beende_zug()
        else:
            super().keyPressEvent(ereignis)


def kleinster_um(umrisse: list[np.ndarray], ort: np.ndarray) -> int | None:
    """Nummer des kleinsten Umrisses, in dem der Ort liegt."""
    groessen = {
        nr: float(np.prod(np.ptp(e, axis=0)))
        for nr, e in enumerate(umrisse)
        if (e.min(axis=0) <= ort).all() and (ort <= e.max(axis=0)).all() and im_vieleck(e, ort)
    }
    return min(groessen, key=groessen.get) if groessen else None


def wand_an(ecken: np.ndarray, ort: np.ndarray, fang: float) -> int | None:
    """Wand in hoechstens dieser Entfernung."""
    weg = np.roll(ecken, -1, axis=0) - ecken
    anteil = np.sum((ort - ecken) * weg, axis=1) / np.maximum(np.sum(weg**2, axis=1), 1e-30)
    naechste = ecken + np.clip(anteil, 0, 1)[:, None] * weg
    weite = np.linalg.norm(naechste - ort, axis=1)
    return int(np.argmin(weite)) if weite.min() <= fang else None
