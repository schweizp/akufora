# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht als Fensterteil."""

import vtkmodules.qt

vtkmodules.qt.PyQtImpl = "PySide6"

from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTerrain  # noqa: E402

from raumakustik.oberflaeche.szene import Szene  # noqa: E402


class Ansicht3D(QVTKRenderWindowInteractor):
    """Drehen mit der linken Maustaste, verschieben mit der mittleren, Zoom mit dem Mausrad."""

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.szene = Szene()
        self.GetRenderWindow().SetMultiSamples(4)
        self.GetRenderWindow().AddRenderer(self.szene.bild)
        self.SetInteractorStyle(vtkInteractorStyleTerrain())  # die z-Achse bleibt senkrecht
        self._bereit = False

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        if not self._bereit:
            self._bereit = True
            self.Initialize()

    def aktualisiere(self):
        if self._bereit:
            self.GetRenderWindow().Render()

    def schliesse(self):
        """Gibt die Grafikausgabe frei, solange es das Fenster noch gibt."""
        self._bereit = False
        self.Finalize()
