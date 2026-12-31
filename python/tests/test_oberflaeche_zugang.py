# SPDX-License-Identifier: GPL-3.0-or-later
"""Bedienung ohne Maus, mit Bildschirmleser, dunklem Farbschema und grosser Schrift."""

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for paket in ("PySide6.QtWidgets", "vtkmodules.vtkRenderingOpenGL2", "manifold3d"):
    pytest.importorskip(paket, exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QAccessible, QColor, QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QDialogButtonBox,
    QScrollBar,
    QWidget,
)

from akufora.baender import TERZ_MITTENFREQUENZEN  # noqa: E402
from akufora.direktschall import Quelle  # noqa: E402
from akufora.filter import Glocke, TerzEQ  # noqa: E402
from akufora.gruppe import Gruppe, LineArray  # noqa: E402
from akufora.import_xld import XldLautsprecher  # noqa: E402
from akufora.oberflaeche import felder  # noqa: E402
from akufora.oberflaeche.anlagendialog import Anlagenangaben  # noqa: E402
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402
from akufora.oberflaeche.bilder import Bilder  # noqa: E402
from akufora.oberflaeche.dialoge import Materialwahl, Reportangaben  # noqa: E402
from akufora.oberflaeche.farbdialog import Farbdialog  # noqa: E402
from akufora.oberflaeche.fenster import Fenster  # noqa: E402
from akufora.oberflaeche.filterdialog import Filterdialog  # noqa: E402
from akufora.oberflaeche.skalendialog import BEREICH, STUFEN, Skalendialog  # noqa: E402
from akufora.oberflaeche.sprachdialog import Sprachangaben  # noqa: E402
from akufora.oberflaeche.startseite import Startseite  # noqa: E402

TAB = Qt.Key.Key_Tab
XLD = [XldLautsprecher("Main L", "LA-8", (0.0, 0.0, 5.0), 0.0, 0.0, 0.0, 0.0, (0.0,) * 21)]


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dunkel(app):
    vorher = app.palette()
    palette = QPalette(QColor("#1e1e1e"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#2d2d2d"))

    yield lambda: app.setPalette(palette)
    app.setPalette(vorher)


@pytest.fixture
def grosse_schrift(app):
    vorher = app.font()
    gross = app.font()
    gross.setPointSizeF(3 * gross.pointSizeF())
    app.setFont(gross)
    yield
    app.setFont(vorher)


@pytest.fixture
def f(app):
    projekt = beispielprojekt()
    box = Quelle((0, 0, 0))
    projekt.gruppen["Array"] = LineArray(box, (3.0, 3.0, 5.0), 0.28, [0.0] * 3)
    projekt.gruppen["Subs"] = Gruppe({"A": box, "B": box}, (3.0, 3.0, 0.5))
    f = Fenster(projekt)
    f.show()
    f.activateWindow()
    QTest.qWait(20)
    yield f
    f.geaendert = False
    f.close()


def kontrast(a: QColor, b: QColor) -> float:
    """Nach WCAG 2.2."""

    def helligkeit(farbe):
        rgb = farbe.getRgbF()[:3]
        r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    dunkler, heller = sorted((helligkeit(a), helligkeit(b)))
    return (heller + 0.05) / (dunkler + 0.05)


def druecke_tab(app) -> QWidget:
    QTest.keyClick(app.focusWidget(), TAB)
    app.processEvents()
    return app.focusWidget()


def ohne_namen(fenster: QWidget) -> list[str]:
    felder_ = [
        w
        for w in fenster.findChildren(QWidget)
        if w.isVisibleTo(fenster)
        and w.focusPolicy() & Qt.FocusPolicy.TabFocus
        and w.focusProxy() is None
        and not isinstance(w, QScrollBar)
    ]
    assert felder_
    name = QAccessible.Text.Name
    return [
        f"{type(w).__name__} {w.toolTip()}"
        for w in felder_
        if not QAccessible.queryAccessibleInterface(w).text(name)
    ]


def test_kontrast_rechnet_wie_wcag():
    assert kontrast(QColor("white"), QColor("black")) == pytest.approx(21)
    assert kontrast(QColor("#777777"), QColor("white")) == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize("grund", ["#ffffff", "#f3f3f3", "#1e1e1e", "#2d2d2d"])
def test_warnungen_und_lesewerte_sind_lesbar(grund):
    palette = QPalette(QColor(grund))
    palette.setColor(QPalette.ColorRole.Base, QColor(grund))
    for farbe in (felder.warnfarbe(palette), felder.nebenfarbe(palette)):
        assert kontrast(farbe, QColor(grund)) >= 4.5


def test_wechsel_auf_dunkel_faerbt_warnungen_um(f, app, dunkel):
    f.projekt.punkte_m["Weit weg"] = (99.0, 0.0, 1.0)
    f._zeige_projekt()
    f.waehle("gruppe", "Array")
    tafel = f.eigenschaften.felder["elemente"]
    hell = f._suche_eintrag("platz", "Weit weg").foreground(0).color()
    dunkel()
    app.processEvents()
    grund = f.palette().color(QPalette.ColorRole.Base)
    warnung = f._suche_eintrag("platz", "Weit weg").foreground(0).color()
    assert warnung != hell and kontrast(warnung, grund) >= 4.5
    assert warnung.name() in f._sicherungswarnung.styleSheet()
    assert f.eigenschaften.felder["elemente"] is tafel  # eine offene Eingabe bleibt stehen
    assert kontrast(tafel.item(0, 1).foreground().color(), grund) >= 4.5
    assert not f.geaendert and f.auswahl == ("gruppe", "Array")


@pytest.mark.parametrize("art, name, feld", [
    ("gruppe", "Array", "elemente"), ("gruppe", "Subs", "boxen"), ("flaeche", "Rang", "ecken"),
])  # fmt: skip
def test_tab_verlaesst_die_tabelle_in_beide_richtungen(f, app, art, name, feld):
    f.waehle(art, name)
    tafel = f.eigenschaften.felder[feld]
    tafel.setFocus()
    tafel.setCurrentCell(0, 0)
    QTest.keyClick(tafel, Qt.Key.Key_Right)
    assert tafel.currentColumn() == 1  # die Pfeiltasten wechseln die Zelle
    assert druecke_tab(app) is not tafel
    tafel.setFocus()
    QTest.keyClick(tafel, TAB, Qt.KeyboardModifier.ShiftModifier)
    assert app.focusWidget() is not tafel


def test_tab_geht_auch_in_dialogen_weiter(app):
    material = Materialwahl("Wand")
    terzen = Filterdialog("Links", (TerzEQ([0.0] * len(TERZ_MITTENFREQUENZEN)),))
    for dialog, tafel in ((material, material.liste), (terzen, terzen.felder["terzen"])):
        dialog.show()
        dialog.activateWindow()
        QTest.qWait(20)
        tafel.setFocus()
        assert app.focusWidget() is tafel
        assert druecke_tab(app) is not tafel
        dialog.close()


def test_tab_folgt_dem_fenster_von_links_nach_rechts(f, app):
    f.projekt.berechne("d", "direktschall", flaeche="Rang")
    f._zeige_projekt()
    f.zeige_ergebnis("d")  # sonst ist die Auswahl der Karte gesperrt
    f.waehle("quelle", "Links")
    for _ in range(2):  # auch nachdem die Felder neu angelegt sind
        f.baum.setFocus()
        weg = [f.baum]
        while weg[-1] is not f.tafel and len(weg) < 60:
            weg.append(druecke_tab(app))
        stellen = [weg.index(w) for w in (
            f.eigenschaften.felder["name"], f.eigenschaften.felder["x"],
            f.eigenschaften.felder["z"], f.verfahren, f.groesse, f.tafel,
        )]  # fmt: skip
        assert stellen == sorted(stellen)
        f._zeige_projekt()


def tabfolge(app, dialog, start) -> list[QWidget]:
    dialog.show()
    dialog.activateWindow()
    QTest.qWait(20)
    start.setFocus()
    weg = [start]
    while len(weg) < 60 and (naechstes := druecke_tab(app)) is not start:
        weg.append(naechstes)
    return weg


def test_tab_im_filterfenster_geht_erst_zu_den_feldern_des_filters(app):
    dialog = Filterdialog("Links", (Glocke(1000.0, 3.0),))
    ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    for _ in range(2):  # auch bei einem neuen Filter
        weg = tabfolge(app, dialog, dialog.liste)
        namen = ("frequenz_hz", "verstaerkung_db", "guete")
        assert weg[1:4] == [dialog.felder[n] for n in namen]
        assert weg.index(dialog.weg) < weg.index(ok)
        dialog.fuege_ein(Glocke(500.0, 1.0))
    dialog.close()


def test_tab_in_der_farbskala_geht_von_oben_nach_unten(app):
    dialog = Skalendialog("Neu", "viridis", (), lambda: (0.0, 1.0))
    ok = dialog.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
    for art in (BEREICH, STUFEN):
        dialog.art.setCurrentIndex(dialog.art.findData(art))
        weg = tabfolge(app, dialog, dialog.name)
        for felder_ in (dialog.farbknoepfe, dialog.wertfelder):
            stellen = [weg.index(felder_[nr]) for nr in sorted(felder_, reverse=True)]
            assert stellen == sorted(stellen)
            assert all(stelle < weg.index(ok) for stelle in stellen)
    dialog.close()


def test_jedes_feld_hat_einen_namen_fuer_bildschirmleser(f, app):
    fehlt = {"Fenster": ohne_namen(f)}
    p = f.projekt
    for art, name in (
        ("quelle", "Links"), ("gruppe", "Array"), ("gruppe", "Subs"), ("flaeche", "Rang"),
        ("platz", next(iter(p.punkte_m))), ("schicht", "Putz"),
    ):  # fmt: skip
        f.waehle(art, name)
        fehlt[name] = ohne_namen(f.eigenschaften)
    dialoge = (
        Materialwahl("Wand"), Sprachangaben(p), Farbdialog(p, "pegel", lambda s: None),
        Filterdialog("Links", (TerzEQ([0.0] * len(TERZ_MITTENFREQUENZEN)),)),
        Anlagenangaben("saal.xld", lambda **_: XLD, p, lambda _: None),
        Bilder(), Startseite(), Reportangaben("Saal", {"d": True}),
        Skalendialog("Neu", "viridis", (), lambda: (0.0, 1.0)),
    )  # fmt: skip
    dialoge[-1].art.setCurrentIndex(dialoge[-1].art.findData(STUFEN))
    for dialog in dialoge:
        dialog.show()
        fehlt[type(dialog).__name__] = ohne_namen(dialog)
        dialog.close()
    assert not {k: v for k, v in fehlt.items() if v}


def test_menues_haben_jeden_kurzbuchstaben_nur_einmal(f):
    for menue in f.menuBar().actions():
        texte = [a.text().replace("&&", "") for a in menue.menu().actions()]
        buchstaben = [t[t.index("&") + 1].casefold() for t in texte if "&" in t]
        assert len(buchstaben) == len(set(buchstaben)), (menue.text(), texte)


def test_feste_breiten_wachsen_mit_der_schrift(app, grosse_schrift, f):
    assert f.eigenschaften.minimumWidth() == felder.px(f.eigenschaften, 250) > 290
    start = Startseite()
    assert start.knoepfe["saal"].width() == felder.px(start, 280) > 280
    dialog = Filterdialog("Links", ())
    platz = dialog.screen().availableSize()
    assert dialog.width() > 620 and dialog.kurve.minimumWidth() > 460
    assert dialog.minimumSizeHint().width() > platz.width() or dialog.width() <= platz.width()


def test_feste_breiten_bleiben_bei_ueblicher_schrift(app):
    assert felder.px(QWidget(), 280) == 280


def test_baum_zeigt_lange_texte_als_hinweis(f):
    raum = f.baum.topLevelItem(0)
    texte = [raum.child(i) for i in range(raum.childCount())]
    assert any("Nachhall nach Sabine" in e.toolTip(0) for e in texte)
    assert all(e.toolTip(0).startswith(e.text(0)) for e in texte)


def test_plaetze_behalten_ihre_leerzeichen(app):
    p = beispielprojekt()
    p.berechne("d", "direktschall", flaeche="Rang")
    b = Bilder()
    b.zeige_projekt(p, "d", [p])
    assert b.ort.itemText(0).startswith("Platz 0 (")
    assert "; " in b.ort.itemText(0) and b.ort.itemText(0).endswith(" m)")


def test_tabulator_folgt_den_eigenschaften_ohne_aufklapplisten(app, monkeypatch):
    folge = []
    monkeypatch.setattr(QWidget, "setTabOrder", lambda a, b: folge.append((a, b)))
    f = Fenster(beispielprojekt())
    folge.clear()
    f.eigenschaften.zeige(f.projekt, ("quelle", "Links"))
    felder_ = [b for _, b in folge]
    assert folge[0][0] is f.eigenschaften and [a for a, _ in folge[1:]] == felder_[:-1]
    in_folge = [x for x in f.eigenschaften.felder.values() if x in felder_]
    assert len(in_folge) > 5 and felder_[0] is f.eigenschaften.felder["name"]
    assert not any(type(x).__name__ == "QListView" for x in felder_)


def test_werkzeugleiste_ueberlebt_neue_eigenschaften(app):
    """PySide 6.11 gab sonst mit dem alten Inhalt fremde Felder frei (Absturz unter macOS)."""
    import shiboken6

    f = Fenster(beispielprojekt())
    for _ in range(3):
        f.eigenschaften.zeige(f.projekt, ("quelle", "Links"))
    aktionen = [a for schalter, teile in f.leiste.gruppen for a in (schalter, *teile)]
    assert aktionen and all(shiboken6.isValid(a) for a in aktionen)
    for datei in Path(felder.__file__).parent.glob("*.py"):
        assert ".nextInFocusChain(" not in datei.read_text(encoding="utf-8"), datei.name
