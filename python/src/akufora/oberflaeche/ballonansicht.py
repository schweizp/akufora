# SPDX-License-Identifier: GPL-3.0-or-later
"""Abstrahlballon zum Drehen und Zoomen.

VTK zeichnet in ein Bild, das Qt anzeigt. Ein eigenes Grafikfenster vertruege es nicht, wenn der
Bereich herausgezogen wird, und unter macOS erschiene es nie (siehe `ansicht3d`).
"""

import numpy as np
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  meldet die Grafikausgabe an
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
from vtkmodules.vtkCommonCore import vtkUnsignedCharArray
from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindow

from akufora.abstrahlung import BEREICH_DB, Ballonkoerper, ballonkoerper, richtpegel_db
from akufora.farbskala import Farbskala
from akufora.karte import STANDARD, Einfaerbung
from akufora.oberflaeche import einstellungen
from akufora.oberflaeche.felder import px
from akufora.oberflaeche.klartext import klar
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.szene import _koerper, _netz
from akufora.richtbild import _beschreibe, ballonskala
from akufora.texte import zahlentext

BLICK_GRAD = (-60.0, 25.0)  # Azimut und Hoehe der Kamera, wie im gespeicherten Bild
WEITE = 1.25  # halbe Bildhoehe; der Koerper hat auf der Achse die Laenge 1
GRAD_JE_PIXEL, GRAD_JE_TASTE = 0.5, 10.0
ZOOM_GRENZEN = 0.5, 6.0
PFEIL = 0.2  # Laenge der Achsen ab der Oberflaeche
TEXT, NEBENTEXT = "#191919", "#5c5c5c"


class Drehansicht(QWidget):
    """Koerper um den Nullpunkt. Ziehen dreht, das Mausrad zoomt, ein Doppelklick stellt zurueck.

    Mit der Tastatur: Pfeiltasten, Plus und Minus, Pos1.
    """

    BLICK = BLICK_GRAD

    def __init__(self, name: str):
        super().__init__()
        self.setAccessibleName(name)
        self.setToolTip(_t("Ziehen dreht, das Mausrad zoomt, ein Doppelklick stellt zurück."))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(px(self, 240), px(self, 120))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.azimut_grad, self.hoehe_grad = self.BLICK
        self.zoom = 1.0
        self.koerper = None  # was zu sehen ist; ohne bleibt das Bild leer
        self._achsen = np.zeros((3, 2, 3))
        self._weite = WEITE
        self._fenster: vtkRenderWindow | None = None  # erst, wenn es etwas zu sehen gibt
        self._szene = vtkRenderer()
        self._szene.SetBackground(1, 1, 1)
        self._bild: QImage | None = None  # None: veraltet
        self._maus: QPointF | None = None

    def _zeichne_darueber(self, maler: QPainter):
        """Schrift und Legende ueber dem Bild."""

    def drehe(self, azimut_grad: float, hoehe_grad: float):
        """Dreht den Koerper mit der Maus: nach rechts und nach unten positiv."""
        self.azimut_grad = (self.azimut_grad - azimut_grad + 180) % 360 - 180
        self.hoehe_grad = float(np.clip(self.hoehe_grad + hoehe_grad, -90, 90))
        self._zeichne_neu()

    def vergroessere(self, faktor: float):
        self.zoom = float(np.clip(self.zoom * faktor, *ZOOM_GRENZEN))
        self._zeichne_neu()

    def stelle_zurueck(self):
        (self.azimut_grad, self.hoehe_grad), self.zoom = self.BLICK, 1.0
        self._zeichne_neu()

    def bildachsen(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Einheitsvektoren im Bild nach rechts, nach oben und zur Kamera."""
        a, h = np.radians([self.azimut_grad, self.hoehe_grad])
        rechts = np.array([-np.sin(a), np.cos(a), 0.0])
        zur_kamera = np.array([np.cos(h) * np.cos(a), np.cos(h) * np.sin(a), np.sin(h)])
        return rechts, np.cross(zur_kamera, rechts), zur_kamera

    def _zeichne_neu(self):
        self._bild = None
        self.update()

    def _lies_bild(self) -> QImage:
        dichte = self.devicePixelRatioF()
        breite, hoehe = (max(round(n * dichte), 1) for n in (self.width(), self.height()))
        if self._fenster is None:
            self._fenster = vtkRenderWindow()
            self._fenster.SetOffScreenRendering(1)
            self._fenster.SetMultiSamples(4)
            self._fenster.AddRenderer(self._szene)
        self._fenster.SetSize(breite, hoehe)
        _, oben, zur_kamera = self.bildachsen()
        kamera = self._szene.GetActiveCamera()
        kamera.ParallelProjectionOn()
        kamera.SetParallelScale(self._weite / self.zoom)
        kamera.SetFocalPoint(0, 0, 0)
        kamera.SetPosition(*(10 * zur_kamera))
        kamera.SetViewUp(*oben)
        self._szene.ResetCameraClippingRange()
        self._fenster.Render()
        werte = vtkUnsignedCharArray()
        self._fenster.GetPixelData(0, 0, breite - 1, hoehe - 1, 0, werte, 0)
        zeilen = np.ascontiguousarray(vtk_to_numpy(werte).reshape(hoehe, breite, 3)[::-1])
        bild = QImage(zeilen.data, breite, hoehe, 3 * breite, QImage.Format.Format_RGB888).copy()
        bild.setDevicePixelRatio(dichte)
        return bild

    def paintEvent(self, _):
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.fillRect(self.rect(), QColor("white"))
        if self.koerper is not None:
            if self._bild is None:
                self._bild = self._lies_bild()
            maler.drawImage(0, 0, self._bild)
            self._beschrifte_achsen(maler)
            self._zeichne_darueber(maler)
        if self.hasFocus():
            maler.setPen(self.palette().highlight().color())
            maler.setBrush(Qt.BrushStyle.NoBrush)
            maler.drawRect(self.rect().adjusted(0, 0, -1, -1))
        maler.end()

    def _bildort(self, ort) -> np.ndarray:
        """Bildpunkt (x, y) eines Orts."""
        rechts, oben, _ = self.bildachsen()
        massstab = self.height() / 2 * self.zoom / self._weite
        lage = np.array([np.dot(ort, rechts), -np.dot(ort, oben)])
        return np.array([self.width(), self.height()]) / 2 + massstab * lage

    def _beschrifte_achsen(self, maler: QPainter):
        zur_kamera = self.bildachsen()[2]
        maler.setPen(QColor(NEBENTEXT))
        for achse, (_, ende), name in zip(
            np.eye(3), self._achsen, (_t("vorne"), _t("links"), _t("oben")), strict=True
        ):
            if achse @ zur_kamera < -0.3:  # der Koerper liegt davor
                continue
            x, y = self._bildort(ende + 0.12 * self._weite / WEITE * achse)
            feld = QRectF(x - px(self, 40), y - px(self, 10), px(self, 80), px(self, 20))
            maler.drawText(feld, Qt.AlignmentFlag.AlignCenter, name)

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._zeichne_neu()

    def mousePressEvent(self, ereignis):
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self._maus = ereignis.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, ereignis):
        if self._maus is not None:
            weg, self._maus = ereignis.position() - self._maus, ereignis.position()
            self.drehe(GRAD_JE_PIXEL * weg.x(), GRAD_JE_PIXEL * weg.y())

    def mouseReleaseEvent(self, _):
        self._maus = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, _):
        self.stelle_zurueck()

    def wheelEvent(self, ereignis):
        self.vergroessere(1.1 ** einstellungen.radschritte(ereignis))
        ereignis.accept()

    def keyPressEvent(self, ereignis):
        g = GRAD_JE_TASTE
        wege = {
            Qt.Key.Key_Left: (-g, 0), Qt.Key.Key_Right: (g, 0),
            Qt.Key.Key_Up: (0, -g), Qt.Key.Key_Down: (0, g),
        }  # fmt: skip
        if ereignis.key() in wege:
            self.drehe(*wege[ereignis.key()])
        elif ereignis.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self.vergroessere(1.2 if ereignis.key() == Qt.Key.Key_Plus else 1 / 1.2)
        elif ereignis.key() == Qt.Key.Key_Home:
            self.stelle_zurueck()
        else:
            super().keyPressEvent(ereignis)

    def schliesse(self):
        """Gibt die Grafikausgabe frei, solange es das Fenster noch gibt."""
        if self._fenster is not None:
            self._fenster.Finalize()
            self._fenster = None
        self.koerper = None


class Ballonansicht(Drehansicht):
    """Abstrahlballon mit Farbskala; die Mitte des Koerpers ist `BEREICH_DB` unter der Achse."""

    def __init__(self):
        super().__init__(_t("Abstrahlballon"))
        self.titel = self.text = ""
        self.koerper: Ballonkoerper | None = None
        self.skala: Einfaerbung | None = None
        self._abgelesen = ""
        self.setMouseTracking(True)

    def lies(self, x: float, y: float) -> str:
        """Richtung und Pegel an einem Bildpunkt; leer neben dem Koerper."""
        if (k := self.koerper) is None:
            return ""
        rechts, oben, zur_kamera = self.bildachsen()
        massstab = self.height() / 2 * self.zoom / self._weite
        ort = np.array([x - self.width() / 2, self.height() / 2 - y]) / massstab
        vorne = np.flatnonzero(k.normalen @ zur_kamera > 0)
        ecken = k.vierecke[vorne] @ np.column_stack([rechts, oben]) - ort
        naechste = np.roll(ecken, -1, axis=1)
        links = ecken[..., 0] * naechste[..., 1] - ecken[..., 1] * naechste[..., 0]
        getroffen = vorne[(links >= 0).all(axis=1)]
        if not len(getroffen):
            return ""
        mitten = k.vierecke[getroffen].mean(axis=1)
        nr = int(np.argmax(mitten @ zur_kamera))
        a, b, c = mitten[nr]
        azimut, hoehe = np.degrees([np.arctan2(b, a), np.arctan2(c, np.hypot(a, b))])
        richtungen = [
            f"{abs(round(w))}° {plus if w > 0 else minus}"
            for w, plus, minus in (
                (azimut, _t("links"), _t("rechts")), (hoehe, _t("oben"), _t("unten")),
            )
            if round(w)
        ]  # fmt: skip
        pegel = zahlentext(f"{k.pegel_db[getroffen[nr]]:.1f}")
        return f"{', '.join(richtungen) or _t('vorne')}: {pegel} dB"

    def mouseMoveEvent(self, ereignis):
        super().mouseMoveEvent(ereignis)
        ort = ereignis.position()
        text = "" if ereignis.buttons() else self.lies(ort.x(), ort.y())
        if text:
            QToolTip.showText(ereignis.globalPosition().toPoint(), klar(text), self)
        elif self._abgelesen:
            QToolTip.hideText()
        self._abgelesen = text

    def event(self, ereignis):
        """Ueber dem Koerper bleibt der Wert stehen, daneben erscheint die Bedienung."""
        if ereignis.type() == QEvent.Type.ToolTip and self._abgelesen:
            return True
        return super().event(ereignis)

    def zeige(self, quelle, titel: str, band_hz: float, farbskala: Farbskala | str = STANDARD):
        """quelle: Lautsprecher oder Fernfeld einer Gruppe. Der Blick bleibt, wie er ist."""
        self.koerper = k = ballonkoerper(quelle, band_hz)
        self.skala = ballonskala(k.pegel_db, BEREICH_DB, farbskala)
        band = zahlentext(f"{band_hz:g}")
        self.titel, self.text = f"{titel}, {band} Hz", _beschreibe(quelle, band_hz)
        self.setAccessibleDescription(f"{self.titel}\n{self.text}")
        laenge = 1 + richtpegel_db(quelle, [0, 90, 0], [0, 0, 90], [band_hz])[:, 0] / BEREICH_DB
        von = np.eye(3) * np.maximum(laenge, 0)[:, None]
        self._achsen = np.stack([von, von + PFEIL * np.eye(3)], axis=1)
        self._weite = max(WEITE, 1.05 * float(np.abs(k.vierecke).max(initial=0)))

        self._szene.RemoveAllViewProps()
        netz = _netz(k.vierecke, 4)
        farben = np.round(self.skala.farben() * 255).astype(np.uint8)
        netz.GetCellData().SetScalars(numpy_to_vtk(farben, deep=True))
        flaeche = _koerper(netz, "#ffffff")
        flaeche.GetMapper().ScalarVisibilityOn()
        flaeche.GetProperty().SetInterpolationToFlat()
        flaeche.GetProperty().SetAmbient(0.45)
        flaeche.GetProperty().SetDiffuse(0.6)
        self._szene.AddActor(flaeche)
        self._szene.AddActor(_koerper(_netz(self._achsen, 2), TEXT, 2))
        self._zeichne_neu()

    def _zeichne_darueber(self, maler: QPainter):
        self._schreibe(maler)
        self._zeichne_legende(maler)

    def _schreibe(self, maler: QPainter):
        rand, zeile = px(self, 8), self.fontMetrics().lineSpacing()
        fett = QFont(self.font())
        fett.setBold(True)
        maler.setFont(fett)
        maler.setPen(QColor(TEXT))
        breite = self.width() - 2 * rand
        maler.drawText(rand, rand + self.fontMetrics().ascent(), self.titel)
        maler.setFont(self.font())
        maler.setPen(QColor(NEBENTEXT))
        mitte = zahlentext(f"{-BEREICH_DB:.0f}").replace("-", "−")
        hinweis = _t("Pegel relativ zur Achse\nMitte des Körpers = {db} dB", db=mitte)
        links = Qt.AlignmentFlag.AlignLeft
        feld = QRectF(rand, rand + 1.3 * zeile, breite, self.height())
        maler.drawText(feld, links | Qt.AlignmentFlag.AlignTop, f"{self.text}\n{hinweis}")

    def _zeichne_legende(self, maler: QPainter):
        grenzen, rand = self.skala.grenzen, px(self, 10)
        breite, platz = px(self, 14), px(self, 34)
        x = self.width() - rand - platz - breite
        hoehe = (self.height() - 2 * rand) / (len(grenzen) - 1)
        mitten = (grenzen[:-1] + grenzen[1:]) / 2
        maler.setPen(Qt.PenStyle.NoPen)
        for i, farbe in enumerate(self.skala.tabelle(self.skala.norm(mitten))):
            maler.setBrush(QColor.fromRgbF(*(float(c) for c in farbe[:3])))
            unten = self.height() - rand - i * hoehe
            maler.drawRect(QRectF(x, unten - hoehe, breite, hoehe))
        maler.setPen(QPen(QColor(NEBENTEXT)))
        zeile = self.fontMetrics().lineSpacing()
        jede = max(1, int(np.ceil(zeile / hoehe)))
        for i in range(len(grenzen) - 1, -1, -jede):  # die oberste steht immer da
            y = self.height() - rand - i * hoehe
            text = zahlentext(f"{grenzen[i]:.0f}").replace("-", "−")
            feld = QRectF(x + breite + px(self, 4), y - zeile / 2, platz, zeile)
            maler.drawText(feld, Qt.AlignmentFlag.AlignVCenter, text)
