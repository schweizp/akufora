# SPDX-License-Identifier: GPL-3.0-or-later
"""Masse des Raums unter Eigenschaften, wenn im Projektbaum der Raum gewaehlt ist."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtWidgets import QApplication  # noqa: E402
from test_oberflaeche_abfrage import Ansicht  # noqa: E402

from akufora import Material, Projekt, quader  # noqa: E402
from akufora.oberflaeche import bauen, fenster  # noqa: E402
from akufora.oberflaeche.sprache import uebersetze as _t  # noqa: E402
from akufora.saalplan import Saalplan, Teil  # noqa: E402
from akufora.texte import zahlentext  # noqa: E402


@pytest.fixture
def oeffne():
    app = QApplication.instance() or QApplication([])
    offen = []

    def neu(projekt):
        offen.append(fenster.Fenster(projekt, Ansicht()))
        return offen[-1]

    yield neu
    for f in offen:
        f.geaendert = False
        f.close()
    app.processEvents()


def gebaut(plan):
    return Projekt("Saal", raum=bauen.baue(plan, {})[0], saalplan=plan)


def texte(f, zeile=None):
    """Zeigt den Raum (oder eine Zeile darunter) und liest seine Werte."""
    zweig = f.baum.topLevelItem(0)
    f.baum.setCurrentItem(zweig if zeile is None else zweig.child(zeile))
    return {n: w.text() for n, w in f.eigenschaften.felder.items()}


def test_gebauter_saal(oeffne):
    plan = Saalplan(20, 12, 6, teile=(Teil("buehne", "Podium"),))
    f = oeffne(gebaut(plan))
    t = texte(f)
    assert t["laenge"] == zahlentext("20.00 m") and t["breite"] == zahlentext("12.00 m")
    assert t["hoehe"] == zahlentext("6.00 m") and t["grundflaeche"] == zahlentext("240.0 m²")
    assert t["teile"] == "Podium" and t["huelle"] == _t("geschlossen")
    assert t["volumen"] == zahlentext(f"{f.projekt.raum.volumen_m3:,.0f} m³")
    assert texte(f, 0) == t  # eine Zeile unter dem Raum zeigt dasselbe
    assert f.auswahl is None and not f.loeschen.isEnabled()
    f._fuelle_baum()
    f._zeige_auswahl()
    assert "laenge" in f.eigenschaften.felder  # bleibt beim Neuzeichnen
    f.eigenschaften.felder["bauen"].click()
    QApplication.processEvents()
    assert f.baut


def test_formen():
    assert bauen.grundflaeche_m2(Saalplan(20, 12, 6, breite_hinten_m=8)) == 200
    ecken = ((0, 0), (10, 0), (10, 4), (6, 4), (6, 8), (0, 8))
    assert bauen.grundflaeche_m2(Saalplan(ecken_m=ecken)) == pytest.approx(64)


def test_importiertes_modell(oeffne):
    f = oeffne(Projekt("Modell", raum=quader(14, 8, 6, Material("Putz", 0.1))))
    t = texte(f)
    assert [t[n] for n in ("laenge", "breite", "hoehe")] == [
        zahlentext(x) for x in ("14.00 m", "8.00 m", "6.00 m")
    ]
    assert t["volumen"] == "672 m³" and t["oberflaeche"] == "488 m²"
    assert "bauen" not in t  # der Baumodus wuerde das Modell ersetzen


def test_ohne_raum(oeffne):
    assert texte(oeffne(Projekt("leer"))) == {}
