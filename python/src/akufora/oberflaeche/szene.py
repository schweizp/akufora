# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Szene eines Projekts mit VTK, unabhaengig vom Fenster."""

import itertools
import weakref
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from weakref import WeakKeyDictionary

import numpy as np
import vtkmodules.vtkInteractionStyle  # noqa: F401  meldet die Maussteuerung an
import vtkmodules.vtkRenderingFreeType  # noqa: F401  meldet die Schrift an
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  meldet die Grafikausgabe an
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkCommonMath import vtkMatrix4x4
from vtkmodules.vtkFiltersCore import vtkCleanPolyData, vtkFeatureEdges
from vtkmodules.vtkRenderingCore import (
    vtkActor,
    vtkBillboardTextActor3D,
    vtkPolyDataMapper,
    vtkRenderer,
    vtkTextActor,
)

from akufora.ansicht import ANSICHTEN, wegfarbe
from akufora.export_gltf import _WUERFEL, _quader, boxmasse_m, dreiecke
from akufora.gehaeuse import Gehaeuse, Modell
from akufora.geometrie import Material, Polygon, Raum
from akufora.gruppe import Gruppe
from akufora.karte import schraffurlinien
from akufora.kennung import bereich
from akufora.oberflaeche import bauen, publikumsbau
from akufora.oberflaeche.ausrichtung import achsen, kegel
from akufora.oberflaeche.bearbeiten import BODEN_NAHE_M, DURCHSICHTIG, NULLPUNKT
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.saalplan import Teil
from akufora.schnitt import Schnittebene
from akufora.symbol import Symbol, vorderkante_m
from akufora.texte import zahlentext
from akufora.wege import Weg

RASTER = "#8f9aa7"
HINTERGRUND, WAND, KANTE = "#f7f8fa", "#dfe2e6", "#7d858f"
GEWAEHLT = "#d1395a"
GEWAEHLTE_WAND = "#f3b6c3"
BAUWAND = "#e58ba0"  # die ganze Wand, an der das gewaehlte Teil liegt
NULLFARBE = "#2b4a7a"
NULLPFEIL = 0.06  # Laenge der Achsen am Nullpunkt im Verhaeltnis zur Raumgroesse
WUERFEL_M = 0.15  # Kante aller Wuerfel: Hoerplaetze, Griffe, Ziele und Marken
NAECHSTER_M = 0.3  # so nah an eine Flaeche holt das Mausrad hoechstens heran
KLEINSTE_WEITE_M = 1e-3  # was weniger weit reicht, ist kein Sichtbereich, siehe `_abbildung`
LUFTSCHRITT = 0.05  # Tiefe ohne Flaeche unter dem Zeiger, im Verhaeltnis zur Raumgroesse
WUERFEL_BILD = 0.0055  # aus der Ferne mindestens so gross, im Verhaeltnis zur Bildhoehe
PLATZWINKEL_GRAD = 70.0  # senkrechter Bildwinkel beim Blick vom Hoerplatz
ECKENFANG = 0.02  # wie FANG, fuer Raumecken beim Messen
FANG = 0.035  # so nah am Objekt zaehlt ein Klick, im Verhaeltnis zur halben Bildhoehe
BOX_STUMM = "#a9afb6"
BOX_KANTE = "#14181c"
BOX_GITTER, BOX_GITTER_STUMM = "#5d6670", "#c3c8cd"
MESSUNG = "#00695c"
KEGEL = "#b35c00"
SCHNITT = "#6a3fb5"
SCHNITTFELDER = 40  # so fein ist die gewaehlte Schnittebene gefuellt, je laengste Raumseite
BOX, BOX_FRONT, PLATZ, UMRISS, TEXT = "#30363d", "#f2a600", "#1757ac", "#1757ac", "#191919"
ABSTAND = 2.0  # Faktor auf Schilder, ab dem Zusammengefasstes beim Ziehen des Blicks zerfaellt
SCHILD_PX, ZEICHEN_PX = 20, 8.0  # Hoehe der Schilder mit Nummern und Breite je Zeichen
SCHRAFFUR = 0.014  # Abstand der Linien im Verhaeltnis zur Raumgroesse
ANHEBEN_M = 0.02  # Karten liegen knapp ueber dem Boden, sonst flimmern sie
PFEIL = 0.05  # Laenge des Pfeils vor der Box im Verhaeltnis zur Raumgroesse


_kantennetze: WeakKeyDictionary[Modell, vtkPolyData] = WeakKeyDictionary()
_modellnetze: WeakKeyDictionary[Modell, vtkPolyData] = WeakKeyDictionary()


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


def _modellnetz(modell: Modell) -> vtkPolyData:
    """Netz mit einer Farbe je Dreieck; alle Boxen eines Typs teilen es sich."""
    if modell not in _modellnetze:
        netz = _netz(modell.punkte_m[modell.dreiecke], 3)
        netz.GetCellData().SetScalars(numpy_to_vtk(modell.farben, deep=True))
        _modellnetze[modell] = netz
    return _modellnetze[modell]


def _boxkoerper(netz: vtkPolyData, farbe: str) -> vtkActor:
    """Matt und auch auf der abgewandten Seite nicht schwarz."""
    koerper = _koerper(netz, farbe)
    koerper.GetProperty().SetInterpolationToFlat()
    koerper.GetProperty().SetAmbient(0.45)
    koerper.GetProperty().SetDiffuse(0.65)
    return koerper


def _kantennetz(modell: Modell) -> vtkPolyData:
    if modell not in _kantennetze:
        _kantennetze[modell] = _netz(modell.punkte_m[modell.kanten], 2)
    return _kantennetze[modell]


def _modellkoerper(gehaeuse: Gehaeuse, achsen, ort, farbe: str | None = None) -> list[vtkActor]:
    """3D-Modell am Ort der Quelle; farbe: einheitlich statt der Farben des Modells."""
    koerper = _boxkoerper(_modellnetz(gehaeuse.modell), farbe or "#ffffff")
    koerper.GetMapper().SetScalarVisibility(farbe is None)
    lage, ziel = vtkMatrix4x4(), np.asarray(ort) - np.asarray(achsen) @ gehaeuse.bezug_m
    for i in range(3):
        for j, wert in enumerate((*achsen[i], ziel[i])):
            lage.SetElement(i, j, float(wert))
    alle = [koerper]
    if len(gehaeuse.modell.kanten):
        alle.append(_nach_vorn(_koerper(_kantennetz(gehaeuse.modell), BOX_KANTE, 1), -1))
    for k in alle:
        k.SetUserMatrix(lage)
    return alle


def _wuerfel(ort_m, farbe: str) -> vtkActor:
    """Wuerfel fuer Plaetze, Griffe und Marken, `Szene.passe_wuerfel_an` aendert seine Groesse."""
    koerper = _koerper(_netz(_quader(_WUERFEL * WUERFEL_M, _SEITEN)[0].reshape(-1, 3), 3), farbe)
    koerper.SetPosition(*ort_m)
    return koerper


def _nach_vorn(koerper: vtkActor, versatz: float) -> vtkActor:
    """Zeichnet Flaechen und Linien vor dem, was am selben Ort liegt."""
    abbildung = koerper.GetMapper()
    abbildung.SetResolveCoincidentTopologyToPolygonOffset()
    abbildung.SetRelativeCoincidentTopologyPolygonOffsetParameters(versatz, versatz)
    abbildung.SetRelativeCoincidentTopologyLineOffsetParameters(versatz, versatz)
    return koerper


@dataclass
class _Nummer:
    """Nummer eines Lautsprechers oder Buchstabe eines Hoerplatzes im Bild."""

    ziel: tuple[str, str]  # Art und Name wie `Szene.auswahl`
    nummer: int
    ort_m: np.ndarray
    schild: vtkBillboardTextActor3D

    @property
    def platz(self) -> bool:
        return self.ziel[0] == "platz"


class Szene:
    """Raum, Lautsprecher, Plaetze und eine Karte im vtkRenderer `bild`.

    Waende sind nur von innen zu sehen: Von aussen betrachtet fallen Decke und vordere Waende weg.
    """

    def __init__(self):
        self.bild = vtkRenderer()
        self.bild.SetBackground(*_rgb(HINTERGRUND))
        if hasattr(self.bild, "SetUseOIT"):  # sonst mischt VTK Schilder mit der Karte dahinter
            self.bild.SetUseOIT(False)
        self._raum: Raum | None = None
        self._teile: dict[str, list] = {
            "raum": [],
            "projekt": [],
            "karte": [],
            "messung": [],
            "wahl": [],
            "wege": [],
            "name": [],
        }
        self._nummern: list[_Nummer] = []
        # Gezeigte Schilder: Ziel mit dem Schild, alle Ziele darauf und ob es tiefer haengt
        self._schilder: list[tuple[tuple, frozenset, bool]] = []
        self.in_bewegung = False  # der Blick wird gerade mit der Maus gezogen
        self._unter_maus: tuple[str, str] | None = None  # sein voller Name steht da
        self._namen: list[tuple[np.ndarray, str, vtkTextActor]] = []  # Ort, Text und Schild
        self._wuerfel: dict[str, list[vtkActor]] = {gruppe: [] for gruppe in self._teile}
        selbst = weakref.ref(self)  # sonst hielten Szene und Bild einander fest
        self.bild.AddObserver("StartEvent", lambda *_: (s := selbst()) and s._vor_dem_zeichnen())
        self._unten, self._oben = np.zeros(3), np.full(3, 10.0)
        self._ziele: dict[tuple[str, str], np.ndarray] = {}  # (Art, Name) -> Ort
        self._gruppenort: dict[tuple[str, str], np.ndarray] = {}
        self._schnittnormalen: dict[str, np.ndarray] = {}
        self._dreiecke, self._schicht = np.empty((0, 3, 3)), np.empty(0, dtype=object)
        self._flaeche = np.empty(0, dtype=int)  # je Dreieck die Nummer der Raumflaeche
        #: Nummern einzeln gewaehlter Raumflaechen, farbig wie eine gewaehlte Schicht
        self.markiert: set[int] = set()
        self._publikum: dict[str, Polygon] = {}  # Publikumsflaechen, wie im Bild
        self._zellen = np.empty((0, 4, 3))  # der Karte, so wie sie im Bild liegen
        #: Deckkraft je Schicht von 0 bis 1, ohne Eintrag 1. Danach `zeichne_waende` aufrufen
        self.sichtbarkeit: dict[str, float] = {}
        self._deckkraft = np.empty(0)  # je Dreieck
        #: Karte und Umriss der Publikumsflaechen in Ohrhoehe statt am Boden, siehe `hebt`
        self.ohrhoehe = False
        self.kartendeckkraft = 1.0  # der Karte in Ohrhoehe, von 0 bis 1
        #: Ueber dieser Hoehe ab dem tiefsten Punkt ist der Raum durchsichtig, siehe `kappt`
        self.dachhoehe_m: float | None = None
        self.dachdeckkraft = 0.1  # des Raums darueber, von 0 bis 1
        self._gekappt: tuple[float, float] | None = None  # Hoehe und Deckkraft im Bild
        self._oberhalb = np.empty(0, dtype=bool)  # je Dreieck, ob es zum gekappten Teil gehoert
        self.platzblick: str | None = None  # Hoerplatz, an dem die Kamera steht
        # Hoechstens zwei Punkte: Schluessel in `_ziele` oder None, und Ort
        self.messpunkte: list[tuple[tuple[str, str] | None, np.ndarray]] = []
        self.auswahl: tuple[str, str] | None = None
        self.im_ordner: frozenset[str] = frozenset()  # Lautsprecher des gewaehlten Ordners
        self.kegel_hz: float | None = None  # Terz der Abstrahlkegel, None ohne
        self.ohne_kegel: list[str] = []  # Lautsprecher, die dort keinen haben
        self._ziel: np.ndarray | None = None  # Zielpunkt des gewaehlten Lautsprechers
        self._nur_drehen = False  # er laesst sich nicht neigen
        #: Im Baumodus: Dann sind die Teile des Saals waehlbar statt der Objekte darin
        self.bau: bauen.Bauplatz | None = None
        #: Wand und Teil, die beim Waehlen einer Flaeche unter der Maus liegen
        self.vorschau: tuple[str | None, Teil] | None = None
        #: Beim Zeichnen einer Publikumsflaeche: erste Ecke und Umriss (E, 3) bis zur Maus
        self.anfang: publikumsbau.Anfang | None = None
        self.umriss_m: np.ndarray | None = None
        #: Des gewaehlten Teils im Baumodus oder der gewaehlten Publikumsflaeche, Orte im Projekt
        self.griffe: dict[str, bauen.Griff] = {}
        self.nullzug_m = np.zeros(2)  # wohin der Nullpunkt gerade gezogen wird, sonst 0

    @property
    def groesse_m(self) -> float:
        return float(np.max(self._oben - self._unten))  # laengste Seite

    @property
    def hebt(self) -> bool:
        """Ob Publikumsflaechen in Ohrhoehe erscheinen.

        Nicht beim Blick vom Hoerplatz, der Blick ginge genau laengs der Karte, und nicht im
        Baumodus.
        """
        return self.ohrhoehe and self.platzblick is None and self.bau is None

    @property
    def kappt(self) -> tuple[float, float] | None:
        """Hoehe und Deckkraft des durchsichtigen oberen Teils, None ohne.

        Beim Blick vom Hoerplatz gehoert die Decke dazu, im Baumodus wird auch an ihr gebaut.
        """
        if self.dachhoehe_m is None or self.platzblick is not None or self.bau is not None:
            return None
        return self.dachhoehe_m, self.dachdeckkraft

    def zeige(self, projekt: Projekt, mit_karte: bool = False):
        """Zeichnet Raum, Quellen, Plaetze und Umrisse neu, `auswahl` farbig.

        mit_karte: Die gezeigte Karte bleibt stehen, sonst verschwindet sie.
        """
        if projekt.raum is not self._raum or projekt.raum is None:
            self._raum = projekt.raum
            self._zeichne_raum(projekt)
        elif self.kappt != self._gekappt:
            self.zeichne_waende()
        if not mit_karte:
            self.zeige_karte(None)
        self._ersetze("projekt", [])
        self._ziele, self._nummern = {}, []
        self._gruppenort = {
            ("gruppe", n): np.asarray(g.position_m, dtype=float) for n, g in projekt.gruppen.items()
        }
        self._zeichne_auswahl()
        self._zeichne_quellen(projekt)
        self._zeichne_achsen(projekt)
        self._zeichne_kegel(projekt)
        nummern = projekt.platznummern()
        for name, ort in projekt.punkte_m.items():
            if name == self.platzblick:
                continue  # sonst saehe die Kamera nur den Wuerfel von innen
            self._ziele["platz", name] = np.asarray(ort, dtype=float)
            self._lege_wuerfel("projekt", _wuerfel(ort, self._farbe("platz", name, PLATZ)))
            self._nummeriere(("platz", name), nummern[name], np.add(ort, [0, 0, WUERFEL_M]))
            # Lot bis zur naechsten Flaeche darunter, sonst ist die Hoehe nicht zu erkennen
            _, (weite,) = _erste_dreiecke(self._dreiecke, ort, [[0.0, 0.0, -1.0]])
            if WUERFEL_M / 2 < weite < np.inf:
                lot = np.array([ort, np.subtract(ort, [0, 0, weite])], dtype=float)
                self._lege("projekt", _koerper(_netz(lot, 2), self._farbe("platz", name, PLATZ), 1))
        stoff = Material(_t("Publikum"), 0.0)
        self._publikum = {}  # dort anzuklicken, wo sie zu sehen ist
        for name, flaeche in projekt.publikum.items():
            boden = flaeche.ecken_m + [0, 0, ANHEBEN_M]
            ecken = boden + [0, 0, flaeche.hoehe_m if self.hebt else 0.0]
            self._publikum[name] = Polygon(ecken, stoff)
            strecken = np.stack([ecken, np.roll(ecken, -1, axis=0)], axis=1)
            farbe = self._farbe("flaeche", name, UMRISS)
            self._lege("projekt", _koerper(_netz(strecken, 2), farbe, 2))
            if self.hebt and flaeche.hoehe_m > 0:  # duenn, zu welchem Boden sie gehoert
                rand = np.stack([boden, np.roll(boden, -1, axis=0)], axis=1)
                stuetzen = np.stack([boden, ecken], axis=1)
                linien = np.concatenate([rand, stuetzen])
                self._lege("projekt", _koerper(_netz(linien, 2), farbe, 1))
        self._zeichne_schnitte(projekt)
        self._zeichne_nullpunkt(projekt)
        self._zeichne_bauplatz(projekt)
        self._zeichne_messung()
        self._zeige_namen()

    def verschiebe(self, weg_m):
        """Nullpunkt um weg_m verschoben: Kamera und Messpunkte gehen mit, das Bild bleibt."""
        weg, kamera = np.array([*weg_m, 0.0]), self.bild.GetActiveCamera()
        kamera.SetPosition(*(np.array(kamera.GetPosition()) - weg))
        kamera.SetFocalPoint(*(np.array(kamera.GetFocalPoint()) - weg))
        self.messpunkte = [(ziel, ort - weg) for ziel, ort in self.messpunkte]

    def zeige_karte(
        self,
        zellen_m: np.ndarray | None,
        farben: np.ndarray | None = None,
        verfehlt: np.ndarray | None = None,
        linien: Sequence[tuple[str, np.ndarray]] = (),
        hoehen_m: np.ndarray | None = None,
        linienhoehen_m: Sequence[float] = (),
    ):
        """Rasterzellen (P, 4, 3) mit einer Farbe (P, 3) von 0 bis 1 je Zelle.

        verfehlt (P,): Zellen mit Schraffur. linien: Isolinien als (Text, Strecken (K, 2, 3)).
        hoehen_m (P,), linienhoehen_m: So weit darueber liegen die Ohren, 0 bei Schnittebenen.
        Gilt nur mit `hebt`.
        """
        self._ersetze("karte", [])
        self._zellen = np.empty((0, 4, 3))
        if zellen_m is None:
            return
        self._zellen = zellen_m + [0, 0, ANHEBEN_M]
        farben, linienhoehen = np.asarray(farben), np.zeros(len(linien))
        if self.hebt and hoehen_m is not None:
            self._zellen = self._zellen + np.multiply.outer(hoehen_m, [[0, 0, 1]])
            linienhoehen = linienhoehen_m
            if self.kartendeckkraft < 1:
                deckkraft = np.where(np.asarray(hoehen_m) > 0, self.kartendeckkraft, 1.0)
                farben = np.column_stack([farben, deckkraft])
        netz = _netz(self._zellen, 4)
        werte = numpy_to_vtk(np.round(farben * 255).astype(np.uint8), deep=True)
        netz.GetCellData().SetScalars(werte)
        koerper = _koerper(netz, WAND, 1)
        koerper.GetMapper().ScalarVisibilityOn()
        self._lege("karte", koerper)
        if verfehlt is not None and verfehlt.any():
            self._zeichne_auf_karte(self._schraffur(verfehlt), 1, saum=1)
        for (text, strecken), hoehe in zip(linien, linienhoehen, strict=True):
            strecken = strecken + [0, 0, hoehe]
            self._zeichne_auf_karte(strecken + [0, 0, ANHEBEN_M], 2)
            mitten = strecken.mean(axis=1)
            nr = np.argmin(np.linalg.norm(mitten - mitten.mean(axis=0), axis=1))
            self._beschrifte(text, mitten[nr] + [0, 0, 2 * ANHEBEN_M], "karte")
        # Durchsichtiges zeichnet VTK der Reihe nach: Schilder zuletzt, sonst scheint die Karte
        # darueber
        for schild in [s for g in self._teile.values() for s in g]:
            if isinstance(schild, vtkBillboardTextActor3D):
                self.bild.RemoveActor(schild)
                self.bild.AddActor(schild)

    def _schraffur(self, auswahl: np.ndarray) -> np.ndarray:
        return schraffurlinien(self._zellen, auswahl, SCHRAFFUR * self.groesse_m)

    def _zeichne_auf_karte(self, strecken: np.ndarray, breite: float, saum: float = 2):
        """Dunkle Linien mit hellem Saum, damit sie auf jeder Farbe zu sehen sind."""
        if len(strecken) == 0:
            return
        for farbe, dicke, vorne in (("#ffffff", breite + saum, -4), (TEXT, breite, -8)):
            koerper = _koerper(_netz(strecken, 2), farbe, dicke)
            abbildung = koerper.GetMapper()  # vor der Karte, nicht in ihr
            abbildung.SetResolveCoincidentTopologyToPolygonOffset()
            abbildung.SetRelativeCoincidentTopologyLineOffsetParameters(vorne, vorne)
            self._lege("karte", koerper)

    def blicke(self, ansicht: str = "schraeg"):
        """Stellt die Kamera auf eine der `ansicht.ANSICHTEN` und zeigt den ganzen Raum."""
        azimut, hoehe = np.radians(ANSICHTEN[ansicht])
        richtung = np.array(
            [np.cos(hoehe) * np.cos(azimut), np.cos(hoehe) * np.sin(azimut), np.sin(hoehe)]
        )
        self.platzblick = None
        mitte, kamera = (self._unten + self._oben) / 2, self.bild.GetActiveCamera()
        kamera.SetViewAngle(30)
        kamera.SetFocalPoint(*mitte)
        kamera.SetPosition(*(mitte + 2 * self.groesse_m * richtung))
        kamera.SetViewUp(*((0, 1, 0) if ansicht == "oben" else (0, 0, 1)))
        grenzen = np.column_stack([self._unten, self._oben]).ravel()
        self.bild.ResetCamera(grenzen.tolist())

    def blicke_vom_platz(self, projekt: Projekt, name: str):
        """Kamera am Hoerplatz, zur Mitte der aktiven Lautsprecher, ohne sie zur Raummitte."""
        orte = [q.position_m for q in projekt.aktive_quellen().values()]
        ziel = np.mean(orte, axis=0) if orte else (self._unten + self._oben) / 2
        auge, kamera = np.asarray(projekt.punkte_m[name], dtype=float), self.bild.GetActiveCamera()
        richtung = ziel - auge
        if np.hypot(*richtung[:2]) < 0.05 * abs(richtung[2]) + 1e-6:  # nicht senkrecht
            richtung = np.array([1.0, 0.0, 0.0])
        self.platzblick = name
        kamera.SetPosition(*auge)
        # Drehen geht um den Blickpunkt: Liegt er dicht vor dem Auge, bleibt das Auge am Platz
        kamera.SetFocalPoint(*(auge + 0.01 * richtung / np.linalg.norm(richtung)))
        kamera.SetViewUp(0, 0, 1)
        kamera.SetViewAngle(PLATZWINKEL_GRAD)
        self.bild.ResetCameraClippingRange()

    def hole_heran(self, faktor: float, x: float, y: float, seitenverhaeltnis: float):
        """Bewegt die Kamera; was unter (x, y) liegt, bleibt dort.

        Der Blickpunkt rueckt dafuer auf seiner Achse in dessen Tiefe. Bliebe er, wo er ist, kaeme
        man nur bis zu ihm heran, nach dem Verschieben also oft nur bis mitten in den Raum.
        """
        kamera = self.bild.GetActiveCamera()
        auge, blickpunkt = np.array(kamera.GetPosition()), np.array(kamera.GetFocalPoint())
        abstand = np.linalg.norm(blickpunkt - auge)
        tiefe = self._tiefe(x, y, seitenverhaeltnis, auge, (blickpunkt - auge) / abstand)
        if tiefe is None and faktor > 1:
            tiefe = max(abstand, LUFTSCHRITT * self.groesse_m)
        if tiefe is not None:
            blickpunkt = auge + (blickpunkt - auge) * tiefe / abstand
            abstand = tiefe
        neu = np.clip(
            abstand / faktor, min(NAECHSTER_M, abstand), max(20 * self.groesse_m, abstand)
        )
        nah, richtung = self.strahl(x, y, seitenverhaeltnis)
        achse = (blickpunkt - auge) / abstand
        fest = nah + richtung * ((blickpunkt - nah) @ achse) / (richtung @ achse)
        neues_auge = fest + (auge - fest) * neu / abstand
        if faktor > 1 and not self._noch_davor(neues_auge, achse):
            return  # am Saal vorbei: Dahinter waere das Bild leer
        kamera.SetPosition(*neues_auge)
        kamera.SetFocalPoint(*(fest + (blickpunkt - fest) * neu / abstand))
        self.bild.ResetCameraClippingRange()

    def _noch_davor(self, auge, achse) -> bool:
        """Ob von dort aus noch etwas vom Raum vor der Kamera liegt."""
        fernste = np.where(achse > 0, self._oben, self._unten)
        return (fernste - auge) @ achse > NAECHSTER_M

    def _tiefe(self, x, y, seitenverhaeltnis: float, auge, achse) -> float | None:
        """Abstand laengs der Blickachse zu dem, was unter (x, y) liegt; None, wo nichts ist."""
        tiefen = []
        _, wand = self._wand(x, y, seitenverhaeltnis, durchsichtige=False)
        if wand is not None:
            tiefen.append((wand - auge) @ achse)
        orte = list(self._ziele.values())
        if (nr := self._fang(orte, x, y, seitenverhaeltnis)) is not None:
            tiefe = (np.asarray(orte[nr]) - auge) @ achse
            if tiefe > 2 * NAECHSTER_M:  # an einem Platz dicht vor dem Auge geht es vorbei
                tiefen.append(tiefe)
        return min((t for t in tiefen if t > 0), default=None)

    def zoome(self, faktor: float):
        """Aendert den Bildwinkel, die Kamera bleibt stehen."""
        kamera = self.bild.GetActiveCamera()
        kamera.SetViewAngle(float(np.clip(kamera.GetViewAngle() / faktor, 10, 100)))

    # Klicken und Ziehen: x und y im Bild von -1 bis 1, rechts und oben positiv

    def strahl(self, x: float, y: float, seitenverhaeltnis: float) -> tuple[np.ndarray, np.ndarray]:
        """Anfang und Richtung des Sehstrahls durch einen Bildpunkt."""
        matrix = np.linalg.inv(self._abbildung(seitenverhaeltnis))
        nah, fern = (matrix @ [x, y, tiefe, 1] for tiefe in (-1, 1))
        nah, fern = nah[:3] / nah[3], fern[:3] / fern[3]
        return nah, (fern - nah) / np.linalg.norm(fern - nah)

    def bildlage(self, punkte_m, seitenverhaeltnis: float) -> np.ndarray:
        """Lage (P, 2) der Punkte (P, 3) im Bild, nan hinter der Kamera."""
        punkte = np.asarray(punkte_m, dtype=float).reshape(-1, 3)
        bild = np.column_stack([punkte, np.ones(len(punkte))])
        bild = bild @ self._abbildung(seitenverhaeltnis).T
        return np.where(bild[:, 3:] > 0, bild[:, :2] / bild[:, 3:], np.nan)

    def treffer(self, x: float, y: float, seitenverhaeltnis: float) -> tuple[str, str] | None:
        """Art und Name an einem Bildpunkt: Quelle, Gruppe, Platz oder Griff einer Schnittebene,
        Publikumsflaeche, Schicht.

        Ist die Publikumsflaeche schon gewaehlt, gilt der Treffer der Schicht darunter.
        Am Zielpunkt des gewaehlten Lautsprechers ist die Art "ziel", an den `griffe` einer
        gewaehlten Publikumsflaeche "griff". Im Baumodus sind es nur
        "griff", "teil", "saal" und "nullpunkt".
        """
        namen = [n for n in self.griffe if n != "lage"]
        orte = [self.griffe[n].ort_m for n in namen]
        if (nr := self._fang(orte, x, y, seitenverhaeltnis)) is not None:
            return "griff", namen[nr]
        if self.bau is not None:
            null = [self._ziele[NULLPUNKT]] if NULLPUNKT in self._ziele else []
            if self._fang(null, x, y, seitenverhaeltnis) is not None:
                return NULLPUNKT
            nr, _ = self._wand(x, y, seitenverhaeltnis)
            return None if nr is None else bauen.auswahl_an(self.bau.plan, self._schicht[nr])
        if (nr := self._fang(list(self._ziele.values()), x, y, seitenverhaeltnis)) is not None:
            art, name = list(self._ziele)[nr]
            return art, name.split("\0")[0]
        nr, wand = self._wand(x, y, seitenverhaeltnis)
        flaeche = self._publikum_an(x, y, seitenverhaeltnis, wand)
        if flaeche is not None and (nr is None or self.auswahl != ("flaeche", flaeche)):
            return "flaeche", flaeche
        return None if nr is None else ("schicht", self._schicht[nr])

    def flaeche(self, x: float, y: float, seitenverhaeltnis: float) -> int | None:
        """Nummer der Raumflaeche an einem Bildpunkt, durchsichtige Schichten zaehlen nicht."""
        nr, _ = self._wand(x, y, seitenverhaeltnis, durchsichtige=False)
        return None if nr is None else int(self._flaeche[nr])

    def stelle(self, x: float, y: float, seitenverhaeltnis: float, art: str):
        """Im Baumodus: `bauen.Stelle` an einem Bildpunkt fuer ein Teil dieser Art oder None.

        Fuer art "publikum" Nummer der Raumflaeche und Ort, nach dem Setzen von `anfang` der Weg
        von dort laengs und quer.
        """
        if art == "publikum" and self.anfang is not None:
            a = self.anfang
            return self.zieh_weg(a.ort_m, (a.laengs, a.quer), x, y, seitenverhaeltnis)
        nr, ort = self._wand(x, y, seitenverhaeltnis)
        if nr is None:
            return None
        if art == "publikum":
            return int(self._flaeche[nr]), ort
        plan, (a, b, c) = self.bau.plan, self._dreiecke[nr]
        gewaehlt = bauen.auswahl_an(plan, self._schicht[nr])
        if art in bauen.AM_BODEN and gewaehlt != bauen.SAAL:
            if bauen.finde(plan, gewaehlt[1]).art == "rang":  # darunter liegt anderer Boden
                return None
        normale = np.cross(b - a, c - a)
        ort = ort + [*self.bau.null_m, 0.0]
        return bauen.stelle_im_raum(plan, art, ort, normale / np.linalg.norm(normale))

    def _publikum_an(self, x, y, seitenverhaeltnis: float, wand) -> str | None:
        """Vorderste Publikumsflaeche an einem Bildpunkt; wand: Ort davor oder dahinter."""
        ort, richtung = self.strahl(x, y, seitenverhaeltnis)
        naechste = np.inf if wand is None else (wand - ort) @ richtung + BODEN_NAHE_M
        name = None
        for n, f in self._publikum.items():
            steigung = f.normale @ richtung
            if abs(steigung) < 1e-6:
                continue
            weite = (f.ecken_m[0] - ort) @ f.normale / steigung
            if 0 < weite < naechste and f.enthaelt((ort + weite * richtung)[None])[0]:
                name, naechste = n, weite
        return name

    def _fang(self, punkte_m, x, y, seitenverhaeltnis: float, weite=FANG) -> int | None:
        """Nummer des Punkts, der im Bild am naechsten liegt, hoechstens weite entfernt."""
        if not len(punkte_m):
            return None
        lage = self.bildlage(np.array(punkte_m), seitenverhaeltnis)
        abstand = np.hypot((lage[:, 0] - x) * seitenverhaeltnis, lage[:, 1] - y)
        abstand = np.nan_to_num(abstand, nan=np.inf)
        return int(np.argmin(abstand)) if abstand.min() < weite else None

    def _wand(
        self, x: float, y: float, seitenverhaeltnis: float, durchsichtige: bool = True
    ) -> tuple[int | None, np.ndarray | None]:
        """Nummer des Dreiecks an einem Bildpunkt und der Ort darauf; ausgeblendete zaehlen nicht.

        durchsichtige: ob solche Schichten zaehlen oder der Blick hindurchgeht. Durch den
        gekappten oberen Teil geht er immer.
        """
        grenze = 0 if durchsichtige else DURCHSICHTIG
        nummern = np.flatnonzero((self._deckkraft > grenze) & ~self._oberhalb)
        ort, richtung = self.strahl(x, y, seitenverhaeltnis)
        (nr,), (weite,) = _erste_dreiecke(self._dreiecke[nummern], ort, [richtung])
        return (int(nummern[nr]), ort + weite * richtung) if np.isfinite(weite) else (None, None)

    def miss(self, x: float, y: float, seitenverhaeltnis: float) -> bool:
        """Setzt am Bildpunkt den naechsten Messpunkt; der dritte beginnt eine neue Messung.

        Er rastet an Lautsprechern, Plaetzen und Raumecken ein und folgt ihnen spaeter. False, wenn
        dort nichts ist.
        """
        if (nr := self._fang(list(self._ziele.values()), x, y, seitenverhaeltnis)) is not None:
            punkt = list(self._ziele.items())[nr]
        else:
            dreieck, ort = self._wand(x, y, seitenverhaeltnis, durchsichtige=False)
            if dreieck is None:
                return False
            ecken = self._dreiecke[dreieck]
            nr = self._fang(ecken, x, y, seitenverhaeltnis, ECKENFANG)
            punkt = None, ort if nr is None else ecken[nr]
        self.messpunkte = [*(self.messpunkte if len(self.messpunkte) < 2 else []), punkt]
        self._zeichne_messung()
        return True

    def beende_messung(self):
        self.messpunkte = []
        self._zeichne_messung()

    @property
    def strecke_m(self) -> np.ndarray | None:
        """Vektor vom ersten zum zweiten Messpunkt."""
        if len(self.messpunkte) < 2:
            return None
        return self.messpunkte[1][1] - self.messpunkte[0][1]

    def zelle(self, x: float, y: float, seitenverhaeltnis: float) -> int | None:
        """Nummer der Rasterzelle der Karte an einem Bildpunkt; None daneben und hinter Waenden."""
        if not len(self._zellen):
            return None
        ort, richtung = self.strahl(x, y, seitenverhaeltnis)
        ecke = self._zellen[:, 0]
        u, v = self._zellen[:, 1] - ecke, self._zellen[:, 3] - ecke
        normale = np.cross(u, v)
        steigung = normale @ richtung
        # Blick genau laengs der Ebene trifft nichts
        steigung[np.abs(steigung) < 1e-6 * np.linalg.norm(normale, axis=1)] = np.nan
        weite = np.sum((ecke - ort) * normale, axis=1) / steigung
        lage = ort + weite[:, None] * richtung - ecke
        a, b = (np.sum(lage * k, axis=1) / np.sum(k * k, axis=1) for k in (u, v))
        innen = (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1) & (weite > 0)
        if not innen.any():
            return None
        nr = int(np.argmin(np.where(innen, weite, np.inf)))  # die vorderste Flaeche
        _, wand = self._wand(x, y, seitenverhaeltnis, durchsichtige=False)
        verdeckt = wand is not None and weite[nr] > (wand - ort) @ richtung + 1e-6
        return None if verdeckt else nr

    def zieh_ort(
        self, ort_m, x: float, y: float, seitenverhaeltnis: float, senkrecht: bool
    ) -> np.ndarray | None:
        """Wohin ein Objekt am Bildpunkt gehoert: auf gleicher Hoehe oder nur senkrecht versetzt.

        None, wenn der Blick dafuer zu flach ist.
        """
        ort_m = np.asarray(ort_m, dtype=float)
        anfang, richtung = self.strahl(x, y, seitenverhaeltnis)
        normale = np.array([0.0, 0.0, 1.0])
        if senkrecht:
            normale = np.array([richtung[0], richtung[1], 0.0])
            if np.linalg.norm(normale) < 0.05:
                return None
            normale /= np.linalg.norm(normale)
        if abs(richtung @ normale) < 0.05:
            return None
        ziel = anfang + richtung * ((ort_m - anfang) @ normale / (richtung @ normale))
        return np.array([*ort_m[:2], ziel[2]]) if senkrecht else np.array([*ziel[:2], ort_m[2]])

    def zieh_laengs(
        self, ort_m, achse, x: float, y: float, seitenverhaeltnis: float
    ) -> np.ndarray | None:
        """Punkt auf der Geraden durch ort_m laengs achse, der dem Sehstrahl am naechsten liegt.

        Er bleibt im Quader um den Raum. None, wenn der Blick fast laengs der Achse geht.
        """
        ort_m, achse = np.asarray(ort_m, dtype=float), np.asarray(achse, dtype=float)
        if (weite := self._weite_laengs(ort_m, achse, x, y, seitenverhaeltnis)) is None:
            return None
        quer = np.abs(achse) > 1e-9
        grenzen = np.stack([self._unten - ort_m, self._oben - ort_m])[:, quer] / achse[quer]
        kleinste, groesste = grenzen.min(axis=0).max(), grenzen.max(axis=0).min()
        if kleinste <= 0 <= groesste:  # nicht, wenn sie schon ausserhalb liegt
            weite = np.clip(weite, kleinste, groesste)
        return ort_m + weite * achse

    def _weite_laengs(self, ort_m, achse, x, y, seitenverhaeltnis: float) -> float | None:
        """Wie weit ab ort_m laengs achse der Sehstrahl am naechsten vorbeigeht."""
        anfang, richtung = self.strahl(x, y, seitenverhaeltnis)
        cosinus = richtung @ achse
        if abs(cosinus) > 0.98:
            return None
        ab = anfang - ort_m
        return float((ab @ achse - cosinus * (ab @ richtung)) / (1 - cosinus**2))

    def zieh_weg(
        self, punkt_m, achsen, x: float, y: float, seitenverhaeltnis: float
    ) -> list[float] | None:
        """Weg ab punkt_m je Achse (eine oder zwei Richtungen), wenn die Maus am Bildpunkt steht.

        None, wenn der Blick dafuer zu flach ist.
        """
        if len(achsen) == 1:
            weite = self._weite_laengs(punkt_m, achsen[0], x, y, seitenverhaeltnis)
            return None if weite is None else [weite]
        anfang, richtung = self.strahl(x, y, seitenverhaeltnis)
        normale = np.cross(*achsen)
        if abs(richtung @ normale) < 0.05:
            return None
        weite = (punkt_m - anfang) @ normale / (richtung @ normale)
        weg = anfang + weite * richtung - punkt_m
        return [float(a @ weg) for a in achsen]

    def wandort(self, x: float, y: float, seitenverhaeltnis: float) -> np.ndarray | None:
        """Ort der Raumflaeche an einem Bildpunkt."""
        return self._wand(x, y, seitenverhaeltnis)[1]

    def zug_achse(self) -> np.ndarray | None:
        """Laengs welcher Achse sich das Gewaehlte nur verschieben laesst; None: frei."""
        art, name = self.auswahl or ("", "")
        return self._schnittnormalen.get(name) if art == "schnitt" else None

    def zielort(self, x: float, y: float, seitenverhaeltnis: float) -> np.ndarray | None:
        """Worauf der gewaehlte Lautsprecher zeigen soll, wenn sein Zielpunkt am Bildpunkt liegt.

        Das ist die Raumflaeche unter der Maus. Ohne Raum und bei Gruppen, die sich nur drehen
        lassen, der Ort auf der Hoehe des bisherigen Ziels. None neben dem Raum.
        """
        if self._nur_drehen or not len(self._dreiecke):
            return self.zieh_ort(self._ziel, x, y, seitenverhaeltnis, False)
        return self._wand(x, y, seitenverhaeltnis, durchsichtige=False)[1]

    def griff(self, x: float, y: float, seitenverhaeltnis: float) -> tuple[np.ndarray, np.ndarray]:
        """Ort des gewaehlten Objekts und der Punkt daran, der dem Bildpunkt am naechsten liegt.

        Bei Gruppen ist das eines ihrer Elemente. Beides in m.
        """
        punkte = [p for (art, n), p in self._ziele.items()
                  if (art, n.split("\0")[0]) == self.auswahl]  # fmt: skip
        lage = self.bildlage(np.array(punkte), seitenverhaeltnis)
        abstand = np.hypot((lage[:, 0] - x) * seitenverhaeltnis, lage[:, 1] - y)
        punkt = punkte[int(np.nanargmin(abstand))]
        return self._gruppenort.get(self.auswahl, punkt), punkt

    def _abbildung(self, seitenverhaeltnis: float) -> np.ndarray:
        kamera = self.bild.GetActiveCamera()
        # Liegt alles hinter der Kamera, schrumpft VTK den Sichtbereich auf fast nichts. Die Matrix
        # liesse sich dann nicht mehr umkehren.
        if not kamera.GetClippingRange()[1] > KLEINSTE_WEITE_M:
            kamera.SetClippingRange(0.01 * self.groesse_m, 10 * self.groesse_m)
        matrix = kamera.GetCompositeProjectionTransformMatrix(seitenverhaeltnis, -1, 1)
        return np.array([[matrix.GetElement(i, j) for j in range(4)] for i in range(4)])

    def _farbe(self, art: str, name: str, sonst: str) -> str:
        gemeinsam = art in {"quelle", "gruppe"} and name in self.im_ordner
        return GEWAEHLT if self.auswahl == (art, name) or gemeinsam else sonst

    def _zeichne_auswahl(self):
        art, name = self.auswahl or ("", "")
        if self.markiert:
            self._faerbe_waende(np.isin(self._flaeche, list(self.markiert)), 1.0)
        elif art == "schicht":
            wahl = self._schicht == name
            for deckkraft in np.unique(self._deckkraft[wahl]):
                self._faerbe_waende(wahl & (self._deckkraft == deckkraft), deckkraft)
        elif art == "teil":
            self._faerbe_waende(
                np.isin(self._schicht, [name, name + self.bau.plan.schichten[3]]), 1.0
            )

    def _faerbe_waende(self, wahl: np.ndarray, deckkraft: float):
        if len(gewaehlt := self._dreiecke[wahl]):
            koerper = _koerper(_netz(gewaehlt, 3), GEWAEHLTE_WAND)
            koerper.GetProperty().BackfaceCullingOn()
            koerper.GetProperty().SetAmbient(0.6)
            koerper.GetProperty().SetDiffuse(0.45)
            koerper.GetProperty().SetOpacity(deckkraft)
            abbildung = koerper.GetMapper()  # vor der Wand, nicht in ihr
            abbildung.SetResolveCoincidentTopologyToPolygonOffset()
            abbildung.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2, -2)
            self._lege("projekt", koerper)

    def _lege(self, gruppe: str, teil):
        self._teile[gruppe].append(teil)
        self.bild.AddActor(teil)

    def _lege_wuerfel(self, gruppe: str, wuerfel: vtkActor):
        self._wuerfel[gruppe].append(wuerfel)
        self._lege(gruppe, wuerfel)

    def _vor_dem_zeichnen(self):
        self.passe_wuerfel_an()
        self.ordne_nummern()

    def passe_wuerfel_an(self):
        """Groesse der Wuerfel fuer die jetzige Kamera, geschieht vor jedem Zeichnen.

        Von nahem sind alle gleich gross (`WUERFEL_M`). Aus der Ferne waeren sie so kaum noch zu
        sehen, dort nehmen sie den Anteil `WUERFEL_BILD` der Bildhoehe ein.
        """
        kamera = self.bild.GetActiveCamera()
        auge, blick = np.array(kamera.GetPosition()), np.array(kamera.GetDirectionOfProjection())
        je_meter = 2 * np.tan(np.radians(kamera.GetViewAngle()) / 2)  # Bildhoehe je m Abstand
        for wuerfel in itertools.chain.from_iterable(self._wuerfel.values()):
            tiefe = float((np.array(wuerfel.GetPosition()) - auge) @ blick)
            wuerfel.SetScale(max(1.0, WUERFEL_BILD * je_meter * tiefe / WUERFEL_M))

    def _ersetze(self, gruppe: str, neu: list):
        for teil in self._teile[gruppe]:
            self.bild.RemoveActor(teil)
        self._teile[gruppe], self._wuerfel[gruppe] = [], []
        for teil in neu:
            self._lege(gruppe, teil)

    def _zeichne_raum(self, projekt: Projekt):
        self._ersetze("raum", [])
        self._dreiecke, self._schicht = np.empty((0, 3, 3)), np.empty(0, dtype=object)
        self._deckkraft, self._flaeche = np.empty(0), np.empty(0, dtype=int)
        self._oberhalb, self._gekappt = np.empty(0, dtype=bool), None
        self._ungeteilt = self._dreiecke, self._schicht, self._flaeche
        if projekt.raum is None:
            orte = [q.position_m for q in projekt.alle_quellen().values()]
            orte += list(projekt.punkte_m.values())
            orte += [e for f in projekt.publikum.values() for e in f.ecken_m]
            if orte:
                self._unten, self._oben = np.min(orte, axis=0) - 1, np.max(orte, axis=0) + 1
            return
        ecken = np.concatenate([f.ecken_m for f in projekt.raum.flaechen])
        self._unten, self._oben = ecken.min(axis=0), ecken.max(axis=0)
        netze = [f.ecken_m[dreiecke(f)] for f in projekt.raum.flaechen]
        self._dreiecke = np.concatenate(netze)
        self._flaeche = np.repeat(np.arange(len(netze)), [len(n) for n in netze])
        self._schicht = np.array(
            [f.material.name for f, n in zip(projekt.raum.flaechen, netze, strict=True) for _ in n],
            dtype=object,
        )
        self._ungeteilt = self._dreiecke, self._schicht, self._flaeche
        self.zeichne_waende()

    def zeichne_waende(self):
        """Raumflaechen mit der Deckkraft aus `sichtbarkeit` und `kappt`, nur fuer das Bild."""
        self._ersetze("raum", [])
        self._dreiecke, self._schicht, self._flaeche = self._ungeteilt
        self._gekappt = self.kappt
        self._oberhalb = np.zeros(len(self._dreiecke), dtype=bool)
        if self._gekappt is not None:
            z = self._unten[2] + self._gekappt[0]
            self._dreiecke, nummern = _teile_in_hoehe(self._dreiecke, z)
            self._schicht, self._flaeche = self._schicht[nummern], self._flaeche[nummern]
            self._oberhalb = self._dreiecke[:, :, 2].mean(axis=1) > z
        self._deckkraft = np.array([self.sichtbarkeit.get(s, 1.0) for s in self._schicht])
        if self._gekappt is not None:
            oben = self._oberhalb
            self._deckkraft[oben] = np.minimum(self._deckkraft[oben], self._gekappt[1])
        for deckkraft in np.unique(self._deckkraft[self._deckkraft > 0]):
            waende = _koerper(_netz(self._dreiecke[self._deckkraft == deckkraft], 3), WAND)
            waende.GetProperty().BackfaceCullingOn()
            waende.GetProperty().SetAmbient(0.6)
            waende.GetProperty().SetDiffuse(0.45)
            waende.GetProperty().SetOpacity(deckkraft)
            self._lege("raum", waende)
        for teil, deckkraft in ((~self._oberhalb, 1.0), (self._oberhalb, self.dachdeckkraft)):
            if not (sichtbar := teil & (self._deckkraft > 0)).any():
                continue
            verbunden, kanten = vtkCleanPolyData(), vtkFeatureEdges()
            verbunden.SetInputData(_netz(self._dreiecke[sichtbar], 3))
            kanten.SetInputConnection(verbunden.GetOutputPort())
            kanten.SetFeatureAngle(5)  # flachere Knicke bekommen keine Linie
            kanten.ColoringOff()
            linien = _koerper(kanten, KANTE, 1)
            linien.GetProperty().SetOpacity(deckkraft)
            self._lege("raum", linien)

    def _zeichne_quellen(self, projekt: Projekt):
        ueblich, symbole = boxmasse_m(self.groesse_m), projekt._symbole()
        beschriftet, aktiv = set(), projekt.aktive_quellen()
        herkunft = {n: ("quelle", n) for n in projekt.quellen}
        for gruppe in projekt.gruppen:
            herkunft |= {n: ("gruppe", gruppe) for n in projekt._elemente(gruppe)}
        for name, quelle in projekt.alle_quellen().items():
            art, objekt = herkunft[name]
            # Elemente einer Gruppe brauchen je einen eigenen Schluessel
            ziel = objekt if art == "quelle" else f"{objekt}\0{name}"
            self._ziele[art, ziel] = np.asarray(quelle.position_m, dtype=float)
            gehaeuse = self._farbe(art, objekt, BOX if name in aktiv else BOX_STUMM)
            symbol = symbole.get(name, Symbol(name))
            self._zeichne_box(quelle, symbol, ueblich, gehaeuse, name in aktiv)
            masse, ort = symbol.masse_m(ueblich), np.asarray(quelle.position_m, dtype=float)
            text = symbol.beschriftung
            if text not in beschriftet:  # Elemente einer Gruppe teilen sich eine Beschriftung
                beschriftet.add(text)
                self._nummeriere((art, objekt), symbol.nummer, ort + [0, 0, masse[2]])

    def _zeichne_box(self, quelle, symbol: Symbol, ueblich, farbe: str, aktiv: bool):
        """Box, 3D-Modell oder Symbol mit Pfeil; farbe: des Gehaeuses, zeigt auch die Auswahl."""
        achsen, ort = quelle.drehmatrix(), np.asarray(quelle.position_m, dtype=float)
        seiten, g = symbol.seiten(ueblich), symbol.gehaeuse
        laenge, dick = PFEIL * self.groesse_m, 0.08 * symbol.masse_m(ueblich)[2]
        schaft = _WUERFEL * [laenge, dick, dick] + [vorderkante_m(seiten) + laenge / 2, 0, 0]
        vorne = BOX_FRONT if aktiv else BOX_STUMM
        farben = {"gehaeuse": farbe, "front": vorne, "akzent": vorne}
        farben["gitter"] = BOX_GITTER if aktiv else BOX_GITTER_STUMM
        teile = [(_quader(schaft, _SEITEN)[0], vorne)]
        if g is not None and g.modell is not None:
            for koerper in _modellkoerper(g, achsen, ort, None if farbe == BOX else farbe):
                self._lege("projekt", koerper)
        else:
            for rolle, ton in farben.items():
                if gleiche := [s.dreiecke() for s in seiten if s.rolle == rolle]:
                    teile.append((np.concatenate(gleiche), ton))
        for teil, ton in teile:
            punkte = np.asarray(teil).reshape(-1, 3) @ np.asarray(achsen).T + ort
            self._lege("projekt", _boxkoerper(_netz(punkte, 3), ton))

    def _zeichne_schnitte(self, projekt: Projekt):
        """Linie jeder Schnittebene auf den Raumflaechen mit Griff; die gewaehlte ist gefuellt."""
        self._schnittnormalen = {}
        if projekt.raum is None:
            return
        for name, ebene in projekt.schnitte.items():
            gewaehlt = self.auswahl == ("schnitt", name)
            farbe = self._farbe("schnitt", name, SCHNITT)
            kanten, zusatz = ebene.kanten_m(projekt.raum), ""
            if not len(kanten):
                kanten, zusatz = self._rahmen(ebene), _t(", außerhalb des Raums")
            self._lege("projekt", _koerper(_netz(kanten, 2), farbe, 3 if gewaehlt else 2))
            laengste = np.argmax(np.linalg.norm(kanten[:, 1] - kanten[:, 0], axis=1).round(6))
            griff = kanten[laengste].mean(axis=0)
            self._ziele["schnitt", name] = griff
            self._gruppenort["schnitt", name] = np.array(
                [0, 0, ebene.hoehe_m] if ebene.hoehe_m is not None else [*ebene.von_m, 0], float
            )
            self._schnittnormalen[name] = ebene.normale
            self._lege_wuerfel("projekt", _wuerfel(griff, farbe))
            self._beschrifte(name + zusatz, griff + [0, 0, WUERFEL_M])
            if gewaehlt and not zusatz:
                self._fuelle_schnitt(projekt.raum, ebene)
            if gewaehlt and ebene.von_m is not None:
                for text, ort in ((_t("Von"), ebene.von_m), (_t("Bis"), ebene.bis_m)):
                    marke = np.array([*ort, self._unten[2]])
                    self._lege_wuerfel("projekt", _wuerfel(marke, farbe))
                    self._beschrifte(text, marke + [0, 0, WUERFEL_M])

    def _rahmen(self, ebene: Schnittebene) -> np.ndarray:
        """Rechteck (4, 2, 3) in Raumgroesse fuer eine Ebene, die den Raum nicht trifft."""
        (x0, y0, z0), (x1, y1, z1) = self._unten, self._oben
        if ebene.hoehe_m is not None:
            ecken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            ecken = np.array([(*e, ebene.hoehe_m) for e in ecken])
        else:
            von, bis = np.array(ebene.von_m), np.array(ebene.bis_m)
            laengs = (bis - von) / np.linalg.norm(bis - von)
            mitte = von + ((self._unten + self._oben)[:2] / 2 - von) @ laengs * laengs
            a, b = mitte - self.groesse_m / 2 * laengs, mitte + self.groesse_m / 2 * laengs
            ecken = np.array([(*a, z0), (*b, z0), (*b, z1), (*a, z1)])
        return np.stack([ecken, np.roll(ecken, -1, axis=0)], axis=1)

    def _fuelle_schnitt(self, raum: Raum, ebene: Schnittebene):
        try:
            grob = replace(ebene, raster_m=self.groesse_m / SCHNITTFELDER)
            zellen = grob.raster(raum).zellen_m
        except ValueError:  # Raum nicht geschlossen oder zu schmal: Die Linie genuegt
            return
        flaeche = _koerper(_netz(zellen, 4), GEWAEHLT)
        flaeche.GetProperty().SetOpacity(0.25)
        flaeche.GetProperty().LightingOff()
        abbildung = flaeche.GetMapper()  # hinter der Karte in derselben Ebene
        abbildung.SetResolveCoincidentTopologyToPolygonOffset()
        abbildung.SetRelativeCoincidentTopologyPolygonOffsetParameters(2, 2)
        self._lege("projekt", flaeche)

    def _treffpunkte(self, ort, richtungen, sonst_m: float) -> np.ndarray:
        """Wo Strahlen den Raum treffen, knapp davor; nach sonst_m, wo sie nichts treffen."""
        nr, weite = _erste_dreiecke(self._dreiecke, ort, richtungen)
        trifft = np.isfinite(weite)
        punkte = ort + np.where(trifft, weite, sonst_m)[:, None] * np.asarray(richtungen)
        if trifft.any():
            a, b, c = np.moveaxis(self._dreiecke[nr[trifft]], 1, 0)
            normale = np.cross(b - a, c - a)
            normale /= np.linalg.norm(normale, axis=1, keepdims=True)
            punkte[trifft] += 2 * ANHEBEN_M * normale  # auch ueber der Karte
        return punkte

    def _zeichne_achsen(self, projekt: Projekt):
        """Achsen des gewaehlten Lautsprechers bis zur ersten Raumflaeche und sein Zielpunkt."""
        self._ziel = None
        art, name = self.auswahl or ("", "")
        objekt = {"quelle": projekt.quellen, "gruppe": projekt.gruppen}.get(art, {}).get(name)
        if objekt is None:
            return
        self._nur_drehen = isinstance(objekt, Gruppe)
        strecken = [
            (ort, self._treffpunkte(ort, [richtung], self.groesse_m / 2)[0])
            for ort, richtung in achsen(objekt)
        ]
        self._ziel = strecken[0][1]
        self._ziele["ziel", name] = self._ziel
        self._lege("projekt", _koerper(_netz(strecken[:1], 2), GEWAEHLT, 2))
        if strecken[1:]:
            self._lege("projekt", _koerper(_netz(strecken[1:], 2), GEWAEHLT, 1))
        self._lege_wuerfel("projekt", _wuerfel(self._ziel, GEWAEHLT))
        weite = zahlentext(f"{np.linalg.norm(self._ziel - strecken[0][0]):.1f}")
        self._beschrifte(_t("Ziel, {weite} m", weite=weite), self._ziel + [0, 0, WUERFEL_M])

    def _zeichne_kegel(self, projekt: Projekt):
        """Wo der Pegel 6 dB unter dem auf der Achse liegt, ohne Auswahl fuer die ganze Anlage."""
        self.ohne_kegel = []
        if self.kegel_hz is None:
            return
        alle = {("quelle", n): q for n, q in projekt.quellen.items()}
        alle |= {("gruppe", n): g for n, g in projekt.gruppen.items()}
        if self.auswahl in alle:
            alle = {self.auswahl: alle[self.auswahl]}
        else:
            alle = {k: o for k, o in alle.items() if k[1] not in projekt.stumm}
        for (_, name), objekt in alle.items():
            raender = kegel(objekt, self.kegel_hz)
            if not raender:
                self.ohne_kegel.append(name)
            for orte, richtungen in raender:
                self._zeichne_mantel(orte, richtungen)

    def _zeichne_mantel(self, orte: np.ndarray, richtungen: np.ndarray):
        rand = np.empty_like(richtungen)
        for ort in np.unique(orte, axis=0):  # Strahlen ab demselben Ort zusammen
            hier = (orte == ort).all(axis=1)
            rand[hier] = self._treffpunkte(ort, richtungen[hier], self.groesse_m / 2)
        naechster = np.roll(rand, -1, axis=0)
        flaeche = _koerper(_netz(np.stack([orte, rand, naechster], axis=1), 3), KEGEL)
        flaeche.GetProperty().SetOpacity(0.12)
        flaeche.GetProperty().LightingOff()
        self._lege("projekt", flaeche)
        self._lege("projekt", _koerper(_netz(np.stack([rand, naechster], axis=1), 2), KEGEL, 2))

    def _zeichne_bauplatz(self, projekt: Projekt):
        """Raster auf dem Boden und Griffe am Gewaehlten."""
        self.griffe = {}
        self.zeichne_wahl()
        if self.bau is None:
            art, name = self.auswahl or ("", "")
            if art == "flaeche" and name in projekt.publikum:
                self.griffe = publikumsbau.griffe(projekt.publikum[name])
            for griff in self.griffe.values():
                self._lege_vorn(griff.ort_m, GEWAEHLT)
            return
        null = np.array([*self.bau.null_m, 0.0])
        if self.bau.raster_m:
            linien = bauen.rasterlinien(self.bau.plan, self.bau.raster_m)
            linien = np.dstack([linien, np.full(linien.shape[:2], ANHEBEN_M)]) - null
            koerper = _koerper(_netz(linien, 2), RASTER, 1)
            koerper.GetProperty().SetOpacity(0.6)
            self._lege("projekt", koerper)
        griffe = bauen.griffe(self.bau.plan, self.auswahl, self.bau.null_m)
        self.griffe = {n: replace(g, ort_m=g.ort_m - null) for n, g in griffe.items()}
        for name, griff in self.griffe.items():
            if name not in ("lage", "nullpunkt"):  # den zeichnet `_zeichne_nullpunkt`
                self._lege_vorn(griff.ort_m, GEWAEHLT)

    def zeichne_wahl(self):
        """Wand, an der das Gewaehlte liegt, und die `vorschau` beim Waehlen einer Flaeche."""
        self._ersetze("wahl", [])
        if self.anfang is not None:
            self._lege_vorn(self.anfang.ort_m, GEWAEHLT, "wahl")
        if self.umriss_m is not None:
            strecken = np.stack([self.umriss_m, np.roll(self.umriss_m, -1, axis=0)], axis=1)
            self._lege("wahl", _nach_vorn(_koerper(_netz(strecken, 2), GEWAEHLT, 3), -66_000))
        if self.bau is None:
            return
        plan, null = self.bau.plan, np.array([*self.bau.null_m, 0.0])
        seite, teil = self.vorschau or (bauen.wand_des_gewaehlten(plan, self.auswahl), None)
        if seite and len(self._dreiecke):
            wand = self._dreiecke[bauen.auf_wand(plan, seite, self._dreiecke + null)]
            if len(wand):  # von beiden Seiten zu sehen, auch wenn der Blick durch sie hindurchgeht
                netz = _netz(wand, 3)
                flaeche = _koerper(netz, BAUWAND)
                flaeche.GetProperty().LightingOff()
                flaeche.GetProperty().SetOpacity(0.35)
                self._lege("wahl", _nach_vorn(flaeche, -1))
                verbunden, rand = vtkCleanPolyData(), vtkFeatureEdges()
                verbunden.SetInputData(netz)
                rand.SetInputConnection(verbunden.GetOutputPort())
                rand.FeatureEdgesOff()
                rand.ColoringOff()
                self._lege("wahl", _nach_vorn(_koerper(rand, GEWAEHLT, 2), -1))
        if teil is not None:
            kanten = bauen.kanten_m(plan, teil) - null
            self._lege("wahl", _nach_vorn(_koerper(_netz(kanten, 2), GEWAEHLT, 3), -66_000))

    def _lege_vorn(self, ort_m, farbe: str, gruppe: str = "projekt"):
        """Wuerfel vor allem anderen, auch hinter einer Wand."""
        koerper = _wuerfel(ort_m, farbe)
        abbildung = koerper.GetMapper()
        abbildung.SetResolveCoincidentTopologyToPolygonOffset()
        abbildung.SetRelativeCoincidentTopologyPolygonOffsetParameters(0, -66_000)
        koerper.GetProperty().SetAmbient(0.7)
        koerper.GetProperty().SetDiffuse(0.4)
        self._lege_wuerfel(gruppe, koerper)

    def _zeichne_nullpunkt(self, projekt: Projekt):
        """Wuerfel mit den Achsen x und y am Boden.

        Nicht, wenn er weit weg vom Raum liegt, und nicht beim Blick vom Hoerplatz.
        """
        ort, weit = np.array([*self.nullzug_m, 0.0]), self.groesse_m
        if (
            projekt.raum is None
            or self.platzblick is not None
            or ((ort < self._unten - weit).any() or (ort > self._oben + weit).any())
        ):
            return
        self._ziele[NULLPUNKT] = ort
        farbe = self._farbe(*NULLPUNKT, NULLFARBE)
        self._lege_vorn(ort, farbe)
        enden = ort + NULLPFEIL * weit * np.eye(3)[:2]
        striche = [(ort, ende) for ende in enden]
        linien = _koerper(_netz(striche, 2), farbe, 3)
        abbildung = linien.GetMapper()
        abbildung.SetResolveCoincidentTopologyToPolygonOffset()
        abbildung.SetRelativeCoincidentTopologyLineOffsetParameters(0, -66_000)
        self._lege("projekt", linien)
        for name, ende in zip("xy", ort + 1.4 * (enden - ort), strict=True):
            self._schild_vorn(name, ende, farbe, "projekt")

    def _schild_vorn(self, text: str, ort_m, farbe: str, gruppe: str) -> vtkTextActor:
        """Beschriftung, die im Bild immer vorn liegt."""
        schild = vtkTextActor()
        schild.SetInput(text)
        schild.GetPositionCoordinate().SetCoordinateSystemToWorld()
        schild.GetPositionCoordinate().SetValue(*ort_m)
        art = schild.GetTextProperty()
        art.SetFontSize(14)
        art.SetColor(*_rgb(farbe))
        art.SetJustificationToCentered()
        art.SetVerticalJustificationToCentered()
        self._lege(gruppe, schild)
        return schild

    def zeige_wege(
        self, wege: Sequence[Weg] = (), gewaehlt: Collection[tuple] = (), nummern: bool = True
    ):
        """Schallwege wie im Reflektogramm: die mit Nummer kraeftig, die uebrigen blass.

        gewaehlt: `Weg.schluessel` der hervorgehobenen; daneben sind alle anderen blass.
        """
        self._ersetze("wege", [])
        hier = [w for w in wege if w.schluessel in gewaehlt]
        gruppen: dict[tuple[str, float, float], list[np.ndarray]] = {}
        for w in wege:
            if w in hier:
                art = GEWAEHLT, 5.0, 1.0
            elif w.nummer and not hier:
                art = wegfarbe(w.ordnung), 3.0, 1.0
            else:
                art = wegfarbe(w.ordnung), 1.0, 0.12 if hier else 0.3
            strecken = np.stack([w.punkte_m[:-1], w.punkte_m[1:]], axis=1)
            gruppen.setdefault(art, []).append(strecken)
        # Auch hinter Waenden zu sehen, die kraeftigen zuoberst
        for (farbe, breite, deckkraft), strecken in sorted(gruppen.items(), key=lambda g: g[0][1]):
            koerper = _koerper(_netz(np.concatenate(strecken), 2), farbe, breite)
            koerper.GetProperty().SetOpacity(deckkraft)
            self._lege("wege", _nach_vorn(koerper, -60_000 - 1000 * breite))
        belegt: dict[tuple, list[str]] = {}
        for w in hier or [w for w in wege if w.nummer and nummern]:
            marken = w.punkte_m[1:-1] if w.ordnung else w.punkte_m.mean(axis=0, keepdims=True)
            for ort in marken:
                if hier:
                    self._lege_vorn(ort, GEWAEHLT, "wege")
                elif str(w.nummer) not in (texte := belegt.setdefault(tuple(ort.round(2)), [])):
                    texte.append(str(w.nummer))
        for ort, texte in belegt.items():
            schild = self._schild_vorn(", ".join(texte), ort, TEXT, "wege")
            schild.GetTextProperty().SetBackgroundColor(1, 1, 1)
            schild.GetTextProperty().SetBackgroundOpacity(0.85)

    def _zeichne_messung(self):
        self._ersetze("messung", [])
        # An Objekten festgemachte Punkte gehen mit; gibt es das Objekt nicht mehr, bleiben sie
        self.messpunkte = [(z, self._ziele.get(z, ort)) for z, ort in self.messpunkte]
        for _, ort in self.messpunkte:
            self._lege_wuerfel("messung", _wuerfel(ort, MESSUNG))
        if (strecke := self.strecke_m) is not None:
            orte = np.array([ort for _, ort in self.messpunkte])
            self._lege("messung", _koerper(_netz(orte, 2), MESSUNG, 3))
            text = zahlentext(f"{np.linalg.norm(strecke):.2f}")
            self._beschrifte(f"{text} m", orte.mean(axis=0) + [0, 0, WUERFEL_M], "messung")

    def _nummeriere(self, ziel: tuple[str, str], nummer: int, ort_m):
        """Schild mit Nummer; Text und Sichtbarkeit setzt `ordne_nummern` je nach Blick."""
        self._beschrifte("", ort_m)
        schild = self._teile["projekt"][-1]
        art, platz = schild.GetTextProperty(), ziel[0] == "platz"
        art.SetBold(True)
        art.SetColor(*_rgb(TEXT if platz else "#ffffff"))
        art.SetBackgroundColor(*_rgb("#ffffff" if platz else TEXT))
        art.SetBackgroundOpacity(0.9)
        self._nummern.append(_Nummer(ziel, nummer, np.asarray(ort_m, dtype=float), schild))

    def ordne_nummern(self):
        """Fasst Nummern, die sich im Bild ueberdecken, zu einem Schild wie "3–8" zusammen.

        Geschieht vor jedem Zeichnen. Was mit vollem Namen dasteht, braucht allein keine Nummer.
        Damit Schilder nicht flackern, wenn sie sich beim Ziehen des Blicks immer wieder gerade
        so beruehren, bleibt Zusammengefasstes bis `ABSTAND` beisammen und haengt am selben Ort.
        """
        breite, hoehe = self.bild.GetSize()
        if not self._nummern or not breite or not hoehe:
            return
        fenster = self.bild.GetRenderWindow()
        px = (fenster.GetDPI() if fenster else 72) / 72
        lage = self.bildlage([n.ort_m for n in self._nummern], breite / hoehe)
        lage = lage * [breite / 2, hoehe / 2]
        belegt: list[tuple[np.ndarray, float]] = []
        plaetze: list[tuple[np.ndarray, float]] = []  # nur zusammengefasste
        vorher = self._schilder if self.in_bewegung else []
        gruppe_zu = {ziel: nr for nr, (_, alle, _) in enumerate(vorher) for ziel in alle}
        halter, tiefer = {s[0] for s in vorher}, {s[0] for s in vorher if s[2]}
        bisher = [gruppe_zu.get(n.ziel, -1 - i) for i, n in enumerate(self._nummern)]
        self._schilder = []
        for platz in (False, True):
            wer = [
                i for i, n in enumerate(self._nummern)
                if n.platz == platz and np.isfinite(lage[i]).all()
            ]  # fmt: skip
            for gruppe in _zusammen(lage, wer, self._schildtext, SCHILD_PX * px, bisher):
                mitte = lage[gruppe].mean(axis=0)
                wahl = [i for i in gruppe if self._nummern[i].ziel in halter] or gruppe
                vorn = wahl[np.argmin(np.linalg.norm(lage[wahl] - mitte, axis=1))]
                text = self._schildtext(gruppe)
                halb = _schildbreite(text, px) / 2
                allein, benannt = len(gruppe) == 1, self._nummern[vorn].ziel in self._benannt()
                versatz, ziel = 0, self._nummern[vorn].ziel
                luft = ABSTAND if ziel in tiefer else 1
                if platz and any(
                    abs(lage[vorn][0] - ort[0]) < luft * (halb + weit)
                    and abs(lage[vorn][1] - ort[1]) < luft * SCHILD_PX * px
                    for ort, weit in belegt
                ):
                    versatz = -int(2 * SCHILD_PX * px)  # unter den Wuerfel, frei vom Lautsprecher
                alle = frozenset(self._nummern[i].ziel for i in gruppe)
                self._schilder.append((ziel, alle, versatz != 0))
                for i in gruppe:
                    schild = self._nummern[i].schild
                    schild.SetVisibility(i == vorn and not (allein and benannt))
                    if i == vorn:
                        schild.SetInput(text)
                        schild.SetDisplayOffset(0, versatz)
                if not (platz or (allein and benannt)):
                    belegt.append((lage[vorn], halb))
                elif not allein:
                    plaetze.append((lage[vorn] + [0, versatz], halb))
        for ort_m, text, schild in self._namen:  # rueckt ueber Nummern, die er sonst verdeckt
            x, y = self.bildlage([ort_m], breite / hoehe)[0] * [breite / 2, hoehe / 2]
            halb = _schildbreite(text, px) / 2
            verdeckt = [
                ort[1] - y for ort, weit in [*belegt, *plaetze]
                if abs(ort[0] - x) < halb + weit and abs(ort[1] - y) < SCHILD_PX * px
            ]  # fmt: skip
            hoch = max(verdeckt) + 1.1 * SCHILD_PX * px if verdeckt else 0.0
            schild.SetVisibility(bool(np.isfinite(x)))
            if np.isfinite(x):
                schild.SetPosition(x + breite / 2, y + hoehe / 2 + hoch)
        for i, n in enumerate(self._nummern):
            if not np.isfinite(lage[i]).all():
                n.schild.SetVisibility(False)

    def _schildtext(self, gruppe) -> str:
        teile = [self._nummern[i] for i in gruppe]
        return f" {bereich([t.nummer for t in teile], teile[0].platz, 2)} "

    def _benannt(self) -> tuple:
        return self.auswahl, self._unter_maus

    def unter_maus(self, x: float, y: float, seitenverhaeltnis: float) -> bool:
        """Zeigt den Namen des Lautsprechers oder Platzes dort; ob sich im Bild etwas aendert."""
        alle = [z for z in self._ziele if z[0] in {"quelle", "gruppe", "platz"}]
        nr = self._fang([self._ziele[z] for z in alle], x, y, seitenverhaeltnis)
        return self.nenne(None if nr is None else (alle[nr][0], alle[nr][1].split("\0")[0]))

    def nenne(self, ziel: tuple[str, str] | None) -> bool:
        """Voller Name dieses Objekts zusaetzlich zu dem des gewaehlten; None: keiner."""
        if ziel == self._unter_maus:
            return False
        self._unter_maus = ziel
        self._zeige_namen()
        return True

    def _zeige_namen(self):
        self._ersetze("name", [])
        self._namen = []
        for nummer in self._nummern:
            if nummer.ziel not in self._benannt():
                continue
            text = f" {bereich([nummer.nummer], nummer.platz)} · {nummer.ziel[1]} "
            schild = self._schild_vorn(text, nummer.ort_m, TEXT, "name")
            schild.GetPositionCoordinate().SetCoordinateSystemToDisplay()
            art = schild.GetTextProperty()
            art.SetVerticalJustificationToBottom()
            art.SetBackgroundColor(1, 1, 1)
            art.SetBackgroundOpacity(0.9)
            self._namen.append((nummer.ort_m, text, schild))

    def _beschrifte(self, text: str, ort_m, gruppe: str = "projekt"):
        schild = vtkBillboardTextActor3D()
        schild.SetInput(text)
        schild.ForceTranslucentOn()  # nach der Karte gezeichnet, siehe `zeige_karte`
        schild.SetPosition(*np.asarray(ort_m, dtype=float))
        art = schild.GetTextProperty()
        art.SetFontSize(14)
        art.SetColor(*_rgb(TEXT))
        art.SetJustificationToCentered()
        self._lege(gruppe, schild)


def _schildbreite(text: str, px: float) -> float:
    return ZEICHEN_PX * px * len(text)


def _zusammen(
    lage: np.ndarray, wer: list[int], schildtext, hoehe: float, bisher: Sequence[int]
) -> list[list[int]]:
    """Gruppen von Nummern, deren Schilder sich nicht mehr ueberdecken.

    bisher: je Nummer ihre letzte Gruppe; diese loest sich erst auf, wenn um die Schilder Luft ist.
    """
    gruppen, px = [[i] for i in wer], hoehe / SCHILD_PX
    gruppen = _bisherige(lage, gruppen, schildtext, hoehe, bisher)
    mitten = np.array([lage[g].mean(axis=0) for g in gruppen]).reshape(-1, 2)
    halb = np.array([_schildbreite(schildtext(g), px) / 2 for g in gruppen])
    while len(gruppen) > 1:
        dx, dy = np.abs(np.moveaxis(mitten[:, None] - mitten, 2, 0))
        paare = np.argwhere(np.triu((dx < halb[:, None] + halb) & (dy < hoehe), 1))
        if not len(paare):
            break
        a, b = paare[0]
        gruppen[a] += gruppen.pop(b)
        mitten, halb = np.delete(mitten, b, axis=0), np.delete(halb, b)
        mitten[a] = lage[gruppen[a]].mean(axis=0)
        halb[a] = _schildbreite(schildtext(gruppen[a]), px) / 2
    return gruppen


def _bisherige(lage, einzeln, schildtext, hoehe: float, bisher) -> list[list[int]]:
    """Bisherige Gruppen, soweit ihre Mitglieder noch nah beieinander liegen."""
    je_gruppe: dict[int, list[int]] = {}
    for (i,) in einzeln:
        je_gruppe.setdefault(bisher[i], []).append(i)
    gruppen = []
    for alle in je_gruppe.values():
        rest = alle
        while rest:  # was zusammenhaengt, eines nach dem anderen
            kette, rest = rest[:1], rest[1:]
            for i in kette:
                breite = _schildbreite(schildtext([i]), hoehe / SCHILD_PX)
                weg = np.abs(lage[rest] - lage[i]) if rest else np.empty((0, 2))
                nah = (weg[:, 0] < ABSTAND * breite) & (weg[:, 1] < ABSTAND * hoehe)
                kette += [r for r, n in zip(rest, nah, strict=True) if n]
                rest = [r for r, n in zip(rest, nah, strict=True) if not n]
            gruppen.append(kette)
    return gruppen


def _teile_in_hoehe(dreiecke_m: np.ndarray, z: float) -> tuple[np.ndarray, np.ndarray]:
    """Dreiecke (D, 3, 3), an der waagrechten Ebene z geteilt, und je Teil die alte Nummer.

    Kein Teil liegt zu beiden Seiten; der Umlaufsinn bleibt.
    """
    hoehe = dreiecke_m[:, :, 2] - z
    hoehe = np.where(np.abs(hoehe) < 1e-6, 0.0, hoehe)
    quer = (hoehe.min(axis=1) < 0) & (hoehe.max(axis=1) > 0)
    nummern = np.flatnonzero(quer)
    if not len(nummern):
        return dreiecke_m, np.arange(len(dreiecke_m))
    # Die erste Ecke liegt danach allein auf ihrer Seite, die beiden anderen nicht auf dieser.
    # Liegt eine Ecke auf der Ebene, zaehlt eine der beiden uebrigen
    h, zeilen = hoehe[nummern], np.arange(len(nummern))[:, None]
    seite = np.sign(h)
    allein = (seite != 0) & ((seite[:, :, None] == seite[:, None, :]).sum(axis=2) == 1)
    folge = (allein.argmax(axis=1)[:, None] + np.arange(3)) % 3
    a, b, c = np.moveaxis(dreiecke_m[nummern][zeilen, folge], 1, 0)
    ha, hb, hc = h[zeilen, folge].T
    ab = a + (ha / (ha - hb))[:, None] * (b - a)
    ac = a + (ha / (ha - hc))[:, None] * (c - a)
    neu = np.concatenate([np.stack(t, axis=1) for t in ((a, ab, ac), (ab, b, c), (ab, c, ac))])
    herkunft = np.concatenate([np.flatnonzero(~quer), np.tile(nummern, 3)])
    alle = np.concatenate([dreiecke_m[~quer], neu])
    # Ohne Flaeche bleibt ein Teil, wenn eine Ecke genau auf der Ebene liegt
    gross = np.linalg.norm(np.cross(alle[:, 1] - alle[:, 0], alle[:, 2] - alle[:, 0]), axis=1)
    behalten = (gross > 1e-12) | (np.arange(len(alle)) < (~quer).sum())
    return alle[behalten], herkunft[behalten]


def _erste_dreiecke(dreiecke_m: np.ndarray, ort, richtungen) -> tuple[np.ndarray, np.ndarray]:
    """Je Strahl (R, 3) ab ort das erste Dreieck (D, 3, 3), dessen Vorderseite er trifft.

    Nummer und Weite in m, Form (R,); die Weite ist unendlich, wenn er keines trifft.
    """
    richtungen = np.asarray(richtungen, dtype=float)
    if not len(dreiecke_m):
        return np.zeros(len(richtungen), dtype=int), np.full(len(richtungen), np.inf)
    a, b, c = np.moveaxis(dreiecke_m - ort, 1, 0)
    normale = np.cross(b - a, c - a)
    steigung = richtungen @ normale.T
    innen = steigung < 0
    for p, q in ((a, b), (b, c), (c, a)):  # auf derselben Seite aller Ebenen durch ort und Kante
        innen &= richtungen @ np.cross(p, q).T <= 0
    with np.errstate(divide="ignore", invalid="ignore"):
        weite = np.einsum("ij,ij->i", a, normale) / steigung
    weite = np.where(innen & (weite > 0), weite, np.inf)
    nr = np.argmin(weite, axis=1)
    return nr, weite[np.arange(len(nr)), nr]


_SEITEN = [(achse, vorzeichen) for achse in range(3) for vorzeichen in (-1, 1)]
