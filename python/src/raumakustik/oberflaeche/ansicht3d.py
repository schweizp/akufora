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

    Ein Klick waehlt ein Objekt. Ist es ein Lautsprecher oder Hoerplatz, verschiebt Ziehen es auf
    gleicher Hoehe, mit der Umschalttaste nur nach oben und unten.
    """

    angeklickt = Signal(str, str)  # Art und Name, beide leer neben allen Objekten
    gezogen = Signal(str, str, object)  # Art, Name, neuer Ort
    losgelassen = Signal()

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.szene = Szene()
        self.GetRenderWindow().SetMultiSamples(4)
        self.GetRenderWindow().AddRenderer(self.szene.bild)
        self.SetInteractorStyle(vtkInteractorStyleTerrain())  # die z-Achse bleibt senkrecht
        self._bereit = False
        self._gedrueckt = None  # Bildschirmort beim Druecken der linken Taste
        self._griff = None  # Versatz zwischen Objekt und Maus beim Ziehen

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
            auswahl = self.szene.auswahl
            if (
                auswahl
                and auswahl[0] in {"quelle", "platz"}
                and self.szene.treffer(*self._bildort(ereignis)) == auswahl
            ):
                self._griff = self.szene.ort(auswahl)
                return  # Ziehen dreht dann nicht zugleich das Bild
        super().mousePressEvent(ereignis)

    def mouseMoveEvent(self, ereignis):
        if self._griff is None:
            super().mouseMoveEvent(ereignis)
        elif self._weit_genug(ereignis):
            senkrecht = bool(ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            ort = self.szene.zieh_ort(self._griff, *self._bildort(ereignis), senkrecht)
            if ort is not None:
                # Nur was sich bewegt, rastet auf 10 cm ein
                ort = np.where(np.abs(ort - self._griff) > 1e-9, ort.round(1), self._griff)
                self.gezogen.emit(*self.szene.auswahl, ort)

    def mouseReleaseEvent(self, ereignis):
        if self._griff is None:
            super().mouseReleaseEvent(ereignis)
            if self._gedrueckt is not None and not self._weit_genug(ereignis):
                treffer = self.szene.treffer(*self._bildort(ereignis))
                self.angeklickt.emit(*(treffer or ("", "")))
        else:
            self._griff = None
            self.losgelassen.emit()
        self._gedrueckt = None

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
