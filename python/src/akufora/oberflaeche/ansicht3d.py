# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht als Fensterteil."""

import sys

import numpy as np
import vtkmodules.qt

vtkmodules.qt.PyQtImpl = "PySide6"

from PySide6.QtCore import Qt, Signal  # noqa: E402
from PySide6.QtGui import QImage, QMouseEvent, QPainter  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402
from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor  # noqa: E402
from vtkmodules.util.numpy_support import vtk_to_numpy  # noqa: E402
from vtkmodules.vtkCommonCore import vtkUnsignedCharArray  # noqa: E402
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTerrain  # noqa: E402

from akufora.oberflaeche import einstellungen  # noqa: E402
from akufora.oberflaeche.bearbeiten import NULLPUNKT  # noqa: E402
from akufora.oberflaeche.sprache import uebersetze as _t  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402


class Ansicht3D(QVTKRenderWindowInteractor):
    """Drehen mit der linken Maustaste, verschieben mit der rechten oder mittleren, Zoom zum
    Zeiger mit dem Mausrad, bei gedrueckter Umschalttaste feiner.
    Die Umschalttaste laesst ausserdem links neben allem Gewaehlten verschieben und
    vertauscht, was die mittlere Taste tut (`einstellungen`, "maustaste").

    Ein Klick waehlt ein Objekt. Lautsprecher, Gruppen und Hoerplaetze verschiebt Ziehen danach auf
    gleicher Hoehe, mit der Umschalttaste nur nach oben und unten, Schnittebenen am Griff nur
    senkrecht zu sich selbst. Am Zielpunkt des gewaehlten
    Lautsprechers dreht Ziehen ihn dorthin. Im Baumodus (`Szene.bau`) verschiebt Ziehen das
    gewaehlte Teil des Saals und aendert an den Griffen seine Masse. Auch gewaehlte
    Publikumsflaechen haben Griffe. Ohne gedrueckte Taste meldet
    `gezeigt`, ueber welcher Zelle der Karte die Maus steht, und Lautsprecher und Hoerplaetze unter
    der Maus zeigen statt ihrer Nummer den vollen Namen.

    Unter Windows und Linux zeichnet VTK direkt in das Fenster. Unter macOS loest das endlos neues
    Zeichnen aus, und das Fenster erscheint nie; dort zeichnet VTK in ein Bild, das Qt anzeigt
    (`ueber_bild`).
    """

    angeklickt = Signal(str, str)  # Art und Name, beide leer neben allen Objekten
    gezogen = Signal(str, str, object)  # Art, Name, neuer Ort
    gerichtet = Signal(str, str, object)  # Art, Name, neuer Zielpunkt
    gebaut = Signal(str, object)  # Griff (`Szene.griffe`) und Weg in m je Achse
    losgelassen = Signal()
    flaeche_angeklickt = Signal(object)  # Nummer der Raumflaeche oder None, wenn `waehlt_flaechen`
    stelle_gezeigt = Signal(object)  # `Szene.stelle` unter der Maus oder None, mit `platziert`
    stelle_gewaehlt = Signal(object)  # dasselbe beim Klick
    gemessen = Signal(bool)  # ob an der angeklickten Stelle etwas zum Messen ist
    gezeigt = Signal(object, object)  # Nummer der Rasterzelle oder None, Ort auf dem Bildschirm

    def __init__(self, eltern=None, ueber_bild: bool = sys.platform == "darwin"):
        self._ueber_bild = ueber_bild
        self._bild = None  # zuletzt gezeichnetes Bild, None: veraltet
        self.angezeigt = False  # ob Qt schon ein Bild gezeigt hat, nur mit `ueber_bild`
        super().__init__(eltern)
        self.setAccessibleName(_t("Saal in 3D"))
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)  # mit Tasten ist hier nichts zu tun
        if ueber_bild:
            self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen, False)
            self.GetRenderWindow().SetOffScreenRendering(1)
            self.GetRenderWindow().AddObserver("EndEvent", self._neu_gezeichnet)
        self.szene = Szene()
        self.GetRenderWindow().SetMultiSamples(4)
        self.GetRenderWindow().AddRenderer(self.szene.bild)
        self.SetInteractorStyle(vtkInteractorStyleTerrain())  # die z-Achse bleibt senkrecht
        self.misst = False  # Klicks setzen Messpunkte, statt etwas zu waehlen
        self.waehlt_flaechen = False  # Klicks melden einzelne Raumflaechen
        self.platziert: str | None = None  # Art des Teils, fuer das Klicks eine Flaeche waehlen
        self._bereit = False
        self._taste = None  # womit der laufende Zug begann, andere Tasten gelten so lange nicht
        self._gedrueckt = None  # Bildschirmort beim Druecken der linken Taste
        self._zielt = False  # der Zielpunkt ist angefasst
        self._bauzug = None  # Name des Griffs, Griff und angefasster Punkt
        self._griff = None  # beim Ziehen: Ort des Objekts am Anfang und angefasster Punkt

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        if not self._bereit:
            self._bereit = True
            self.Initialize()

    def winId(self):
        # VTK fragt danach beim Anlegen; ohne Nummer nimmt es ein eigenes, unsichtbares Fenster
        return 0 if self._ueber_bild else super().winId()

    def paintEngine(self):
        return QWidget.paintEngine(self) if self._ueber_bild else None

    def paintEvent(self, ereignis):
        if not self._ueber_bild:
            super().paintEvent(ereignis)
        elif self._bereit:
            if self._bild is None:
                self._bild = self._lies_bild()
            maler = QPainter(self)
            maler.drawImage(self.rect(), self._bild)
            maler.end()
            self.angezeigt = True

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        if self._ueber_bild and self._bereit:
            self.GetRenderWindow().Render()

    def _neu_gezeichnet(self, *_):
        self._bild = None
        self.update()

    def _lies_bild(self) -> QImage:
        fenster, werte = self.GetRenderWindow(), vtkUnsignedCharArray()
        breite, hoehe = fenster.GetSize()
        fenster.GetPixelData(0, 0, breite - 1, hoehe - 1, 0, werte, 0)
        zeilen = np.ascontiguousarray(vtk_to_numpy(werte).reshape(hoehe, breite, 3)[::-1])
        bild = QImage(zeilen.data, breite, hoehe, 3 * breite, QImage.Format.Format_RGB888)
        return bild.copy()  # eigener Speicher, `zeilen` lebt nur hier

    def _bildort(self, ereignis) -> tuple[float, float, float]:
        ort, b, h = ereignis.position(), max(self.width(), 1), max(self.height(), 1)
        return 2 * ort.x() / b - 1, 1 - 2 * ort.y() / h, b / h

    def keyPressEvent(self, ereignis):
        """VTK schaltete sonst mit W auf Drahtgitter oder verschoebe mit F den Blick."""
        ereignis.ignore()

    keyReleaseEvent = keyPressEvent

    def _blicktaste(self, ereignis) -> Qt.MouseButton:
        """Taste, mit der VTK das Gewuenschte tut: links dreht, die mittlere verschiebt."""
        taste, dreht = ereignis.button(), Qt.MouseButton.LeftButton
        umschalt = bool(ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if taste == Qt.MouseButton.LeftButton:
            soll_drehen = not umschalt
        elif taste == Qt.MouseButton.MiddleButton:
            soll_drehen = (einstellungen.lies("maustaste") == "dreht") != umschalt
        elif taste == Qt.MouseButton.RightButton:
            soll_drehen = False
        else:
            return Qt.MouseButton.NoButton
        if soll_drehen:
            return dreht
        # Vom Hoerplatz aus bleibt das Auge am Platz
        am_platz = self.szene.platzblick is not None
        return Qt.MouseButton.NoButton if am_platz else Qt.MouseButton.MiddleButton

    def mousePressEvent(self, ereignis):
        if self._taste not in (None, ereignis.button()) and ereignis.buttons() & self._taste:
            return
        self._taste = ereignis.button()
        if ereignis.button() == Qt.MouseButton.LeftButton:
            self._gedrueckt = ereignis.position()
        if ereignis.button() == Qt.MouseButton.LeftButton and not (
            self.misst or self.waehlt_flaechen or self.platziert
        ):
            auswahl, treffer = self.szene.auswahl, self.szene.treffer(*self._bildort(ereignis))
            if self.szene.bau is not None:
                if self._fasse_an(treffer, self._bildort(ereignis)):
                    return
            elif treffer and treffer[0] == "griff":
                self._fasse_an(treffer, None)
                return
            elif treffer and treffer[0] == "ziel":
                self._zielt = True
                return
            if (
                auswahl
                and auswahl[0] in {"quelle", "gruppe", "platz", "schnitt", "nullpunkt"}
                and treffer == auswahl
            ):
                self._griff = self.szene.griff(*self._bildort(ereignis))
                return  # Ziehen dreht dann nicht zugleich das Bild
        self.szene.in_bewegung = True
        super().mousePressEvent(
            QMouseEvent(
                ereignis.type(), ereignis.position(), ereignis.globalPosition(),
                self._blicktaste(ereignis), ereignis.buttons(), ereignis.modifiers(),
            )
        )  # fmt: skip

    def _fasse_an(self, treffer, bildort) -> bool:
        """Beginnt einen Zug an einem Griff oder Teil; False, wenn hier nichts Gewaehltes ist."""
        griffe = self.szene.griffe
        if treffer and treffer[0] == "griff":
            self._bauzug = treffer[1], griffe[treffer[1]], griffe[treffer[1]].ort_m
        elif treffer and treffer == self.szene.auswahl and "lage" in griffe:
            self._bauzug = "lage", griffe["lage"], self.szene.wandort(*bildort)
        return self._bauzug is not None

    def mouseMoveEvent(self, ereignis):
        if self._bauzug:
            if self._weit_genug(ereignis):
                name, griff, punkt = self._bauzug
                achsen = [a.richtung for a in griff.achsen]
                weg = self.szene.zieh_weg(punkt, achsen, *self._bildort(ereignis))
                if weg is not None:
                    self.gebaut.emit(name, weg)
        elif self._zielt:
            if self._weit_genug(ereignis):
                ziel = self.szene.zielort(*self._bildort(ereignis))
                if ziel is not None:
                    self.gerichtet.emit(*self.szene.auswahl, ziel)
        elif self._griff is None:
            super().mouseMoveEvent(ereignis)
            if self.platziert:
                if not ereignis.buttons():
                    ort = self._bildort(ereignis)
                    self.stelle_gezeigt.emit(self.szene.stelle(*ort, self.platziert))
            elif not ereignis.buttons():
                if self.szene.unter_maus(*self._bildort(ereignis)):
                    self.aktualisiere()
                nr = self.szene.zelle(*self._bildort(ereignis))
                self.gezeigt.emit(nr, ereignis.globalPosition().toPoint())
        elif self._weit_genug(ereignis):
            senkrecht = bool(ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            senkrecht = senkrecht and self.szene.auswahl != NULLPUNKT  # er bleibt am Boden
            anfang, punkt = self._griff
            if (achse := self.szene.zug_achse()) is not None:
                ort = self.szene.zieh_laengs(punkt, achse, *self._bildort(ereignis))
            else:
                ort = self.szene.zieh_ort(punkt, *self._bildort(ereignis), senkrecht)
            if ort is not None:
                # Nur was sich bewegt, rastet auf 10 cm ein
                weg = ort - punkt
                ort = np.where(np.abs(weg) > 1e-9, (anfang + weg).round(1), anfang)
                self.gezogen.emit(*self.szene.auswahl, ort)

    def leaveEvent(self, ereignis):
        super().leaveEvent(ereignis)
        if self.szene.nenne(None):
            self.aktualisiere()

    def mouseReleaseEvent(self, ereignis):
        if self._taste not in (None, ereignis.button()):
            return
        self._taste = None
        if self._griff is None and not self._zielt and not self._bauzug:
            super().mouseReleaseEvent(ereignis)
            if self.szene.in_bewegung:
                self.szene.in_bewegung = False
                self.aktualisiere()  # jetzt ist Ruhe, die Schilder duerfen sich neu ordnen
            if self._gedrueckt is None or self._weit_genug(ereignis):
                pass
            elif self.misst:
                self.gemessen.emit(self.szene.miss(*self._bildort(ereignis)))
            elif self.platziert:
                ort = self._bildort(ereignis)
                self.stelle_gewaehlt.emit(self.szene.stelle(*ort, self.platziert))
            elif self.waehlt_flaechen:
                self.flaeche_angeklickt.emit(self.szene.flaeche(*self._bildort(ereignis)))
            else:
                treffer = self.szene.treffer(*self._bildort(ereignis))
                self.angeklickt.emit(*(treffer or ("", "")))
        else:
            self._griff, self._zielt, self._bauzug = None, False, None
            self.losgelassen.emit()
        self._gedrueckt = None

    def wheelEvent(self, ereignis):
        schritte = einstellungen.radschritte(ereignis)
        if self.szene.platzblick is None:
            self.szene.hole_heran(1.2**schritte, *self._bildort(ereignis))
        else:  # vom Hoerplatz aus naeher heran, ohne den Platz zu verlassen
            self.szene.zoome(1.1**schritte)
        self.aktualisiere()
        ereignis.accept()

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
