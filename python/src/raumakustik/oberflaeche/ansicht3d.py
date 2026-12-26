# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht als Fensterteil."""

import numpy as np
import vtkmodules.qt

vtkmodules.qt.PyQtImpl = "PySide6"

from PySide6.QtCore import Qt, Signal  # noqa: E402
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTerrain  # noqa: E402

from raumakustik.oberflaeche.szene import Szene  # noqa: E402


class Ansicht3D(QVTKRenderWindowInteractor):
    """Drehen mit der linken Maustaste, verschieben mit der mittleren, Zoom mit dem Mausrad.

    Ein Klick waehlt ein Objekt. Lautsprecher, Gruppen und Hoerplaetze verschiebt Ziehen danach auf
    gleicher Hoehe, mit der Umschalttaste nur nach oben und unten. Am Zielpunkt des gewaehlten
    Lautsprechers dreht Ziehen ihn dorthin. Ohne gedrueckte Taste meldet
    `gezeigt`, ueber welcher Zelle der Karte die Maus steht.
    """

    angeklickt = Signal(str, str)  # Art und Name, beide leer neben allen Objekten
    gezogen = Signal(str, str, object)  # Art, Name, neuer Ort
    gerichtet = Signal(str, str, object)  # Art, Name, neuer Zielpunkt
    losgelassen = Signal()
    gemessen = Signal(bool)  # ob an der angeklickten Stelle etwas zum Messen ist
    gezeigt = Signal(object, object)  # Nummer der Rasterzelle oder None, Ort auf dem Bildschirm

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.szene = Szene()
        self.GetRenderWindow().SetMultiSamples(4)
        self.GetRenderWindow().AddRenderer(self.szene.bild)
        self.SetInteractorStyle(vtkInteractorStyleTerrain())  # die z-Achse bleibt senkrecht
        self.misst = False  # Klicks setzen Messpunkte, statt etwas zu waehlen
        self._bereit = False
        self._gedrueckt = None  # Bildschirmort beim Druecken der linken Taste
        self._zielt = False  # der Zielpunkt ist angefasst
        self._griff = None  # beim Ziehen: Ort des Objekts am Anfang und angefasster Punkt

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        if not self._bereit:
            self._bereit = True
            self.Initialize()

    def _bildort(self, ereignis) -> tuple[float, float, float]:
        ort, b, h = ereignis.position(), max(self.width(), 1), max(self.height(), 1)
        return 2 * ort.x() / b - 1, 1 - 2 * ort.y() / h, b / h

    def mousePressEvent(self, ereignis):
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self._gedrueckt = ereignis.position()
        if ereignis.button() == Qt.MouseButton.LeftButton and not self.misst:
            auswahl, treffer = self.szene.auswahl, self.szene.treffer(*self._bildort(ereignis))
            if treffer and treffer[0] == "ziel":
                self._zielt = True
                return
            if auswahl and auswahl[0] in {"quelle", "gruppe", "platz"} and treffer == auswahl:
                self._griff = self.szene.griff(*self._bildort(ereignis))
                return  # Ziehen dreht dann nicht zugleich das Bild
        super().mousePressEvent(ereignis)

    def mouseMoveEvent(self, ereignis):
        if self._zielt:
            if self._weit_genug(ereignis):
                ziel = self.szene.zielort(*self._bildort(ereignis))
                if ziel is not None:
                    self.gerichtet.emit(*self.szene.auswahl, ziel)
        elif self._griff is None:
            super().mouseMoveEvent(ereignis)
            if not ereignis.buttons():
                nr = self.szene.zelle(*self._bildort(ereignis))
                self.gezeigt.emit(nr, ereignis.globalPosition().toPoint())
        elif self._weit_genug(ereignis):
            senkrecht = bool(ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            anfang, punkt = self._griff
            ort = self.szene.zieh_ort(punkt, *self._bildort(ereignis), senkrecht)
            if ort is not None:
                # Nur was sich bewegt, rastet auf 10 cm ein
                weg = ort - punkt
                ort = np.where(np.abs(weg) > 1e-9, (anfang + weg).round(1), anfang)
                self.gezogen.emit(*self.szene.auswahl, ort)

    def mouseReleaseEvent(self, ereignis):
        if self._griff is None and not self._zielt:
            super().mouseReleaseEvent(ereignis)
            if self._gedrueckt is None or self._weit_genug(ereignis):
                pass
            elif self.misst:
                self.gemessen.emit(self.szene.miss(*self._bildort(ereignis)))
            else:
                treffer = self.szene.treffer(*self._bildort(ereignis))
                self.angeklickt.emit(*(treffer or ("", "")))
        else:
            self._griff, self._zielt = None, False
            self.losgelassen.emit()
        self._gedrueckt = None

    def wheelEvent(self, ereignis):
        if self.szene.platzblick is None:
            super().wheelEvent(ereignis)
        else:  # vom Hoerplatz aus naeher heran, ohne den Platz zu verlassen
            self.szene.zoome(1.1 ** (ereignis.angleDelta().y() / 120))
            self.aktualisiere()

    def _weit_genug(self, ereignis) -> bool:
        """Ob es ein Zug mit der Maus ist und kein Klick mit unruhiger Hand."""
        return (ereignis.position() - self._gedrueckt).manhattanLength() > 5

    def aktualisiere(self):
        if self._bereit:
            self.GetRenderWindow().Render()

    def schliesse(self):
        """Gibt die Grafikausgabe frei, solange es das Fenster noch gibt."""
        self._bereit = False
        self.Finalize()
