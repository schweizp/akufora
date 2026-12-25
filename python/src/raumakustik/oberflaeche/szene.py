# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Szene eines Projekts mit VTK, unabhaengig vom Fenster."""

import numpy as np
import vtkmodules.vtkInteractionStyle  # noqa: F401  meldet die Maussteuerung an
import vtkmodules.vtkRenderingFreeType  # noqa: F401  meldet die Schrift an
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  meldet die Grafikausgabe an
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkFiltersCore import vtkCleanPolyData, vtkFeatureEdges
from vtkmodules.vtkRenderingCore import (
    vtkActor,
    vtkBillboardTextActor3D,
    vtkPolyDataMapper,
    vtkRenderer,
)

from raumakustik.ansicht import ANSICHTEN
from raumakustik.export_gltf import _WUERFEL, _quader, boxmasse_m, dreiecke
from raumakustik.geometrie import Raum
from raumakustik.projekt import Projekt

HINTERGRUND, WAND, KANTE = "#f7f8fa", "#dfe2e6", "#7d858f"
BOX, BOX_FRONT, PLATZ, UMRISS, TEXT = "#30363d", "#f2a600", "#1757ac", "#1757ac", "#191919"
ANHEBEN_M = 0.02  # Karten liegen knapp ueber dem Boden, sonst flimmern sie
PFEIL = 0.05  # Laenge des Pfeils vor der Box im Verhaeltnis zur Raumgroesse


def _rgb(farbe: str) -> tuple[float, ...]:
    return tuple(int(farbe[i : i + 2], 16) / 255 for i in (1, 3, 5))


def _netz(punkte: np.ndarray, ecken_je_zelle: int) -> vtkPolyData:
    """Vielecke (3, 4) oder Strecken (2) aus hintereinander liegenden Punkten."""
    punkte = np.asarray(punkte, dtype=float).reshape(-1, 3)
    zellen = np.arange(len(punkte)).reshape(-1, ecken_je_zelle)
    zellen = np.column_stack([np.full(len(zellen), ecken_je_zelle), zellen])
    orte, liste, netz = vtkPoints(), vtkCellArray(), vtkPolyData()
    orte.SetData(numpy_to_vtk(punkte, deep=True))
    liste.ImportLegacyFormat(numpy_to_vtkIdTypeArray(zellen.ravel().astype(np.int64), deep=True))
    netz.SetPoints(orte)
    (netz.SetLines if ecken_je_zelle == 2 else netz.SetPolys)(liste)
    return netz


def _koerper(netz, farbe: str, linie: float | None = None) -> vtkActor:
    abbildung, koerper = vtkPolyDataMapper(), vtkActor()
    if hasattr(netz, "GetOutputPort"):
        abbildung.SetInputConnection(netz.GetOutputPort())
    else:
        abbildung.SetInputData(netz)
    abbildung.ScalarVisibilityOff()
    koerper.SetMapper(abbildung)
    koerper.GetProperty().SetColor(*_rgb(farbe))
    if linie is not None:
        koerper.GetProperty().SetLineWidth(linie)
        koerper.GetProperty().LightingOff()
    return koerper


class Szene:
    """Raum, Lautsprecher, Plaetze und eine Karte im vtkRenderer `bild`.

    Waende sind nur von innen zu sehen: Von aussen betrachtet fallen Decke und vordere Waende weg.
    """

    def __init__(self):
        self.bild = vtkRenderer()
        self.bild.SetBackground(*_rgb(HINTERGRUND))
        self._raum: Raum | None = None
        self._teile: dict[str, list] = {"raum": [], "projekt": [], "karte": []}
        self._unten, self._oben = np.zeros(3), np.full(3, 10.0)

    @property
    def groesse_m(self) -> float:
        return float(np.max(self._oben - self._unten))  # laengste Seite

    def zeige(self, projekt: Projekt):
        """Zeichnet Raum, aktive Quellen, Plaetze und Umrisse; die Karte entfaellt."""
        if projekt.raum is not self._raum or projekt.raum is None:
            self._raum = projekt.raum
            self._zeichne_raum(projekt)
        self.zeige_karte(None)
        self._ersetze("projekt", [])
        self._zeichne_quellen(projekt)
        for name, ort in projekt.punkte_m.items():
            halb = max(0.1, 0.004 * self.groesse_m)
            wuerfel = _quader(_WUERFEL * 2 * halb, _SEITEN)[0].reshape(-1, 3) + ort
            self._lege("projekt", _koerper(_netz(wuerfel, 3), PLATZ))
            self._beschrifte(name, np.add(ort, [0, 0, 2 * halb]))
        for flaeche in projekt.publikum.values():
            ecken = flaeche.ecken_m + [0, 0, ANHEBEN_M]
            strecken = np.stack([ecken, np.roll(ecken, -1, axis=0)], axis=1)
            self._lege("projekt", _koerper(_netz(strecken, 2), UMRISS, 2))

    def zeige_karte(self, zellen_m: np.ndarray | None, farben: np.ndarray | None = None):
        """Rasterzellen (P, 4, 3) mit einer Farbe (P, 3) von 0 bis 1 je Zelle."""
        self._ersetze("karte", [])
        if zellen_m is None:
            return
        netz = _netz(zellen_m + [0, 0, ANHEBEN_M], 4)
        werte = numpy_to_vtk(np.round(np.asarray(farben) * 255).astype(np.uint8), deep=True)
        netz.GetCellData().SetScalars(werte)
        koerper = _koerper(netz, WAND, 1)
        koerper.GetMapper().ScalarVisibilityOn()
        self._lege("karte", koerper)

    def blicke(self, ansicht: str = "schraeg"):
        """Stellt die Kamera auf eine der `ansicht.ANSICHTEN` und zeigt den ganzen Raum."""
        azimut, hoehe = np.radians(ANSICHTEN[ansicht])
        richtung = np.array(
            [np.cos(hoehe) * np.cos(azimut), np.cos(hoehe) * np.sin(azimut), np.sin(hoehe)]
        )
        mitte, kamera = (self._unten + self._oben) / 2, self.bild.GetActiveCamera()
        kamera.SetFocalPoint(*mitte)
        kamera.SetPosition(*(mitte + 2 * self.groesse_m * richtung))
        kamera.SetViewUp(*((0, 1, 0) if ansicht == "oben" else (0, 0, 1)))
        grenzen = np.column_stack([self._unten, self._oben]).ravel()
        self.bild.ResetCamera(grenzen.tolist())

    def _lege(self, gruppe: str, teil):
        self._teile[gruppe].append(teil)
        self.bild.AddActor(teil)

    def _ersetze(self, gruppe: str, neu: list):
        for teil in self._teile[gruppe]:
            self.bild.RemoveActor(teil)
        self._teile[gruppe] = []
        for teil in neu:
            self._lege(gruppe, teil)

    def _zeichne_raum(self, projekt: Projekt):
        self._ersetze("raum", [])
        if projekt.raum is None:
            orte = [q.position_m for q in projekt.alle_quellen().values()]
            orte += list(projekt.punkte_m.values())
            orte += [e for f in projekt.publikum.values() for e in f.ecken_m]
            if orte:
                self._unten, self._oben = np.min(orte, axis=0) - 1, np.max(orte, axis=0) + 1
            return
        ecken = np.concatenate([f.ecken_m for f in projekt.raum.flaechen])
        self._unten, self._oben = ecken.min(axis=0), ecken.max(axis=0)
        netz = _netz(np.concatenate([f.ecken_m[dreiecke(f)] for f in projekt.raum.flaechen]), 3)
        waende = _koerper(netz, WAND)
        waende.GetProperty().BackfaceCullingOn()
        waende.GetProperty().SetAmbient(0.6)
        waende.GetProperty().SetDiffuse(0.45)
        self._lege("raum", waende)
        verbunden, kanten = vtkCleanPolyData(), vtkFeatureEdges()
        verbunden.SetInputData(netz)
        kanten.SetInputConnection(verbunden.GetOutputPort())
        kanten.SetFeatureAngle(5)  # flachere Knicke bekommen keine Linie
        kanten.ColoringOff()
        self._lege("raum", _koerper(kanten, KANTE, 1))

    def _zeichne_quellen(self, projekt: Projekt):
        ueblich, symbole = boxmasse_m(self.groesse_m), projekt._symbole()
        beschriftet = set()
        for name, quelle in projekt.aktive_quellen().items():
            symbol = symbole.get(name)
            masse = np.asarray(ueblich if symbol is None else symbol.masse_m(ueblich), dtype=float)
            achsen, ort = quelle.drehmatrix(), np.asarray(quelle.position_m, dtype=float)
            box = _quader(_WUERFEL * masse, [s for s in _SEITEN if s != (0, 1)])[0]
            laenge, dick = PFEIL * self.groesse_m, 0.08 * masse[2]
            schaft = _WUERFEL * [laenge, dick, dick] + [(masse[0] + laenge) / 2, 0, 0]
            front = np.concatenate(
                [_quader(_WUERFEL * masse, [(0, 1)])[0], _quader(schaft, _SEITEN)[0]]
            )
            for teil, farbe in ((box, BOX), (front, BOX_FRONT)):
                punkte = np.asarray(teil).reshape(-1, 3) @ np.asarray(achsen).T + ort
                self._lege("projekt", _koerper(_netz(punkte, 3), farbe))
            text = name if symbol is None else symbol.beschriftung
            if text not in beschriftet:  # Elemente einer Gruppe teilen sich eine Beschriftung
                beschriftet.add(text)
                self._beschrifte(text, ort + [0, 0, masse[2]])

    def _beschrifte(self, text: str, ort_m):
        schild = vtkBillboardTextActor3D()
        schild.SetInput(text)
        schild.SetPosition(*np.asarray(ort_m, dtype=float))
        art = schild.GetTextProperty()
        art.SetFontSize(14)
        art.SetColor(*_rgb(TEXT))
        art.SetJustificationToCentered()
        self._lege("projekt", schild)


_SEITEN = [(achse, vorzeichen) for achse in range(3) for vorzeichen in (-1, 1)]
