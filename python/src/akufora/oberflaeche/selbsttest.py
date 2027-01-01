# SPDX-License-Identifier: GPL-3.0-or-later
"""Prueft ein fertiges Programm auf Vollstaendigkeit: `akufora --selbsttest bericht.txt`.

Ein Installationspaket kann Teile vermissen, die erst beim Benutzen auffallen. Der Selbsttest
benutzt deshalb jeden davon einmal; ein Fenster zeigt er nur unter macOS.
"""

import faulthandler
import sys
import tempfile
import time
import traceback
from pathlib import Path

HOECHSTENS_S = 120.0


def _kern():
    from akufora import kern

    if kern.modul is None:
        raise RuntimeError("Der Rechenkern in C++ fehlt")


def _netz():
    from PySide6.QtNetwork import QSslSocket

    if not QSslSocket.supportsSsl():
        raise RuntimeError("Verschluesselte Verbindungen zur Web-Plattform gehen nicht")


def _warte(lauf):
    ende = time.monotonic() + HOECHSTENS_S
    while (ergebnis := lauf.abfrage()) is None:
        if time.monotonic() > ende:
            lauf.brich_ab()
            raise TimeoutError(f"{lauf.name}: nicht fertig nach {HOECHSTENS_S:.0f} s")
        time.sleep(0.05)
    return ergebnis


def _rechnen_und_ausgeben():
    from akufora.oberflaeche.ausgabe import zeichne
    from akufora.oberflaeche.beispiel import beispielprojekt
    from akufora.oberflaeche.rechnung import Rechnung, Reportlauf
    from akufora.projekt import lade_projekt

    p = beispielprojekt()
    _warte(Rechnung(p, "Antwort", verfahren="impulsantwort", strahlen=2000, radius_m=1.0))
    _warte(Rechnung(p, "Karte", verfahren="direktschall", flaeche="Parkett"))
    with tempfile.TemporaryDirectory() as ordner:
        ordner = Path(ordner)
        _warte(Reportlauf(p, ordner / "r.pdf", ["Antwort", "Karte"], sprache="en"))
        zeichne(p, "frequenzgang", ordner / "f.svg", "Antwort", "Mitte")
        p.exportiere_sofa("Antwort", ordner / "a.sofa")
        p.exportiere_wav("Antwort", ordner / "wav")
        p.exportiere_gltf(ordner / "saal.glb", "Karte")
        p.speichere(ordner / "p.akufora")
        if not lade_projekt(ordner / "p.akufora").ist_aktuell("Karte"):
            raise RuntimeError("Das geladene Projekt weicht ab")


def _importe():
    """Liest je Format eine kleine, selbst erzeugte Datei."""
    import ezdxf
    import ifcopenshell
    import ifcopenshell.geom
    import openskp.scene  # noqa: F401

    from akufora.import_dxf import lies_plan
    from akufora.oberflaeche.bearbeiten import lies_modell

    ecken = [(x, y, z) for z in (0, 3) for x, y in ((0, 0), (5, 0), (5, 4), (0, 4))]
    flaechen = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    with tempfile.TemporaryDirectory() as ordner:
        pfad = Path(ordner) / "w.dxf"
        zeichnung = ezdxf.new(units=6)
        for f in flaechen:
            zeichnung.modelspace().add_3dface([ecken[i] for i in f], dxfattribs={"layer": "Wand"})
        zeichnung.saveas(pfad)
        volumen = lies_modell(pfad).volumen_m3
        zeichnung = ezdxf.new(units=6)
        for a, b in zip(ecken[:4], ecken[1:4] + ecken[:1], strict=True):
            zeichnung.modelspace().add_line(a, b)
        zeichnung.saveas(pfad)
        if not lies_plan(pfad).grundrisse(1.0):
            raise RuntimeError("DXF: Der Grundriss fehlt")
    if abs(volumen - 60) > 1e-6:
        raise RuntimeError(f"DXF: {volumen} statt 60 m3")
    modell = ifcopenshell.file(schema="IFC4")
    quader = modell.createIfcBlock(
        modell.createIfcAxis2Placement3D(modell.createIfcCartesianPoint((0.0, 0.0, 0.0))),
        1.0, 2.0, 3.0,
    )  # fmt: skip
    if not len(ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), quader).verts):
        raise RuntimeError("IFC: kein Körper")


def _sprache():
    """Nennt auch, was Qt meldet: Auf dem Mac stimmte das schon einmal nicht."""
    from PySide6.QtCore import QLocale

    from akufora_start.systemsprache import systemsprache

    return f"System {systemsprache()}, Qt {' '.join(QLocale.system().uiLanguages()[:3])}"


def _fenster():
    from PySide6.QtWidgets import QApplication

    from akufora.oberflaeche.ansicht3d import Ansicht3D
    from akufora.oberflaeche.beispiel import beispielprojekt
    from akufora.oberflaeche.fenster import Fenster, uebersetze_qt
    from akufora.oberflaeche.warten import warte_auf, wartezeiger

    app = QApplication.instance() or QApplication([])
    if not uebersetze_qt(app):
        raise RuntimeError("Die deutschen Texte von Qt fehlen")
    ansicht = Ansicht3D()
    fenster = Fenster(beispielprojekt(), ansicht)
    if sys.platform == "darwin":  # hier blieb das Fenster schon einmal unsichtbar
        fenster.show()
        ende = time.monotonic() + 30
        while not (fenster.windowHandle().isExposed() and ansicht.angezeigt):
            if time.monotonic() > ende:
                raise RuntimeError("Das Fenster erscheint nicht")
            app.processEvents()
            time.sleep(0.01)
        with wartezeiger():  # stuerzte dort ab
            app.processEvents()
        warte_auf(fenster, "Selbsttest", time.sleep, 0.5)
    fenster.geaendert = False
    fenster.close()


def _bild_3d():
    """Zeichnet den Saal unsichtbar; fehlt ein Teil von VTK oder OpenGL, bleibt das Bild leer."""
    import numpy as np
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkRenderWindow, vtkWindowToImageFilter

    from akufora.oberflaeche.beispiel import beispielprojekt
    from akufora.oberflaeche.szene import Szene

    szene, grafik = Szene(), vtkRenderWindow()
    grafik.SetOffScreenRendering(1)
    grafik.SetSize(640, 480)
    grafik.AddRenderer(szene.bild)
    szene.zeige(beispielprojekt())
    szene.blicke("schraeg")
    grafik.Render()
    aufnahme = vtkWindowToImageFilter()
    aufnahme.SetInput(grafik)
    aufnahme.Update()
    punkte = vtk_to_numpy(aufnahme.GetOutput().GetPointData().GetScalars())
    hintergrund = punkte[0]
    anteil = float(np.any(punkte != hintergrund, axis=1).mean())
    if not 0.1 < anteil < 0.95:
        raise RuntimeError(f"Der Saal füllt {anteil:.0%} des Bildes")
    return f"Saal auf {anteil:.0%} des Bildes, {grafik.GetClassName()}"


TEILE = {
    "Rechenkern": _kern,
    "Rechnen, Report, Exporte": _rechnen_und_ausgeben,
    "Importe": _importe,
    "Sprache": _sprache,
    "Fenster": _fenster,
    "3D-Bild": _bild_3d,
    "Netz": _netz,
}


def pruefe(bericht: str | Path) -> int:
    """Schreibt je Teil eine Zeile in den Bericht; Rueckgabe: Zahl der Fehler."""
    if sys.stderr is not None:  # fehlt unter Windows im Programm ohne Konsole
        faulthandler.enable()  # nennt bei einem Absturz die Stelle im Code
    zeilen, fehler = [], 0
    for name, teil in TEILE.items():
        beginn = time.monotonic()
        try:
            hinweis = teil()
            dauer = f"{time.monotonic() - beginn:.1f} s"
            zeilen.append(f"ok      {name} ({', '.join(filter(None, [dauer, hinweis]))})")
        except Exception:
            fehler += 1
            zeilen.append(f"FEHLER  {name}\n{traceback.format_exc()}")
        Path(bericht).write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    return fehler
