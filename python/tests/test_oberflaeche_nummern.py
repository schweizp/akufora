# SPDX-License-Identifier: GPL-3.0-or-later
"""Nummern im drehbaren 3D-Bild, im Projektbaum und in der Tabelle."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkRenderWindow  # noqa: E402

from akufora import Quelle  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.szene import Szene  # noqa: E402


@pytest.fixture
def projekt():
    p = beispielprojekt()  # Links und Rechts
    x, y, z = p.quellen["Links"].position_m
    p.quellen |= {f"Sub {i}": Quelle((x, y + 0.1 * i, z)) for i in range(1, 6)}
    return p


@pytest.fixture
def szene(projekt):
    QApplication.instance() or QApplication([])
    szene, bild = Szene(), vtkRenderWindow()
    bild.SetOffScreenRendering(1)
    bild.SetSize(800, 500)
    bild.AddRenderer(szene.bild)
    szene.zeige(projekt)
    szene.blicke()
    szene.bild_ = bild  # sonst verschwindet das Fenster
    return szene


def schilder(szene):
    """Sichtbare Nummern der Lautsprecher."""
    szene.ordne_nummern()
    da = [n.schild for n in szene._nummern if not n.platz and n.schild.GetVisibility()]
    return {s.GetInput().strip() for s in da}


def namen(szene):
    return [text.strip() for _, text, _ in szene._namen]


def test_dichte_nummern_stehen_zusammen(szene):
    assert schilder(szene) == {"1, 3–7", "2"}
    kamera = szene.bild.GetActiveCamera()  # dicht davor ist Platz fuer jede
    ort = szene._ziele["quelle", "Sub 3"]
    kamera.SetFocalPoint(*ort)
    kamera.SetPosition(ort[0] + 0.8, ort[1], ort[2])
    assert {"3", "4", "5", "6", "7"} <= schilder(szene)


def test_schilder_flackern_nicht_beim_drehen(szene, projekt):
    """Beim Hin- und Herdrehen beruehren sich Schilder immer wieder gerade so."""
    projekt.punkte_m |= {f"P{i}": (4 + 3 * (i % 4), -3 + 2 * (i // 4), 1.2) for i in range(13)}
    szene.zeige(projekt)
    szene.blicke()
    kamera = szene.bild.GetActiveCamera()

    def wechsel():
        staende = []
        for schritt in range(360):
            kamera.Azimuth(-0.5 if schritt // 60 % 2 else 0.5)
            szene.ordne_nummern()
            da = [n.schild for n in szene._nummern if n.schild.GetVisibility()]
            staende.append({(s.GetInput(), s.GetDisplayOffset()) for s in da})
        return sum(a != b for a, b in zip(staende, staende[1:], strict=False))

    ohne = wechsel()
    szene.in_bewegung = True  # wie beim Ziehen mit der Maus
    mit = wechsel()
    assert ohne >= 15 and mit <= ohne / 5, (ohne, mit)


def test_voller_name_fuer_gewaehltes_und_unter_der_maus(szene, projekt):
    assert namen(szene) == []
    (lage,) = szene.bildlage([projekt.quellen["Rechts"].position_m], 1.6)
    assert szene.unter_maus(*lage, 1.6) and namen(szene) == ["2 · Rechts"]
    assert schilder(szene) == {"1, 3–7"}  # der Name ersetzt die Nummer
    assert not szene.unter_maus(*lage, 1.6)  # nichts neu zu zeichnen
    assert szene.unter_maus(-1, 1, 1.6) and namen(szene) == []
    szene.auswahl = "platz", "Mitte"
    szene.zeige(projekt)
    assert namen(szene) == ["B · Mitte"]


def test_baum_und_tabelle_zeigen_die_nummern(projekt):
    QApplication.instance() or QApplication([])
    projekt.berechne("D", "direktschall")
    f = Fenster(projekt)
    try:
        assert f._suche_eintrag("quelle", "Sub 1").text(0) == "3 · Sub 1"
        assert f._suche_eintrag("platz", "Mitte").text(0) == "B · Mitte"
        f.zeige_ergebnis("D")
        kopf = [f.tafel.verticalHeaderItem(i).text() for i in range(f.tafel.rowCount())]
        assert kopf == ["A", "B", "C"]
    finally:
        f.geaendert = False
        f.close()
