# SPDX-License-Identifier: GPL-3.0-or-later
"""Hilfsprogramm zu `test_oberflaeche_uebersetzung`: sammelt alle Texte des englischen Fensters.

Aufruf: python englisches_fenster.py Ordner; schreibt dort `texte.json`.
"""

import contextlib
import json
import os
import re
import sys
import warnings
from pathlib import Path

ordner = Path(sys.argv[1])
os.environ["AKUFORA_BENUTZERDATEN"] = str(ordner / "benutzer")

from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QMenu,
    QMessageBox,
    QTableWidget,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItemIterator,
    QWidget,
)

from akufora.filter import Hochpass  # noqa: E402
from akufora.gehaeuse import Gehaeuse  # noqa: E402
from akufora.oberflaeche import (  # noqa: E402
    bauen,
    bearbeiten,
    bilder,
    datenbankdialog,
    dialoge,
    einstellungen,
    fenster,
    filterdialog,
    gehaeusedialog,
    hoerdialog,
    kenngroessenfenster,
    sprachdialog,
    startseite,
    vorschlagdialog,
)
from akufora.oberflaeche.beispiel import beispielprojekt  # noqa: E402

TEXTE = set()


def sammle(oben: QWidget):
    for ding in [oben, *oben.findChildren(QWidget), *oben.findChildren(QAction)]:
        for name in ("text", "toolTip", "windowTitle", "accessibleName", "title",
                     "placeholderText", "suffix", "specialValueText", "statusTip"):  # fmt: skip
            if callable(lies := getattr(ding, name, None)):
                with contextlib.suppress(TypeError):  # anderes unter demselben Namen
                    TEXTE.add(lies())
        if isinstance(ding, QComboBox):
            TEXTE.update(ding.itemText(i) for i in range(ding.count()))
        if isinstance(ding, QTabWidget):
            TEXTE.update(ding.tabText(i) for i in range(ding.count()))
        if isinstance(ding, QTextBrowser):
            TEXTE.add(ding.toPlainText())
        if isinstance(ding, QTableWidget):
            koepfe = [ding.horizontalHeaderItem(i) for i in range(ding.columnCount())]
            zellen = [ding.item(i, j) for i in range(ding.rowCount())
                      for j in range(ding.columnCount())]  # fmt: skip
            TEXTE.update(z.text() for z in (*koepfe, *zellen) if z is not None)
        if isinstance(ding, QTreeWidget) and not isinstance(
            ding.parent(), (datenbankdialog.Datenbaum, dialoge.Materialwahl)
        ):  # dort stehen Namen aus der Materialdatenbank
            zeiger = QTreeWidgetItemIterator(ding)
            while (eintrag := zeiger.value()) is not None:
                TEXTE.update(eintrag.text(i) for i in range(ding.columnCount()))
                TEXTE.add(eintrag.toolTip(0))
                zeiger += 1


def melde(*werte, **_):
    TEXTE.update(w for w in werte if isinstance(w, str))
    return QMessageBox.StandardButton.Yes


for art in ("question", "warning", "information", "critical", "about"):
    setattr(QMessageBox, art, melde)

app = QApplication([])
fenster.uebersetze_qt(app)
projekt = beispielprojekt()
projekt.beschreibung = ""
haupt = fenster.Fenster(projekt)
haupt.resize(1400, 900)
haupt.show()
sammle(haupt)
for menue in haupt.findChildren(QMenu):
    kuerzel = [k.casefold() for a in menue.actions() for k in re.findall("&([^&])", a.text())]
    assert len(set(kuerzel)) == len(kuerzel), (menue.title(), kuerzel)
orte = {"flaeche": next(iter(projekt.publikum))}
for verfahren, wo in (("direktschall", {}), ("direktschall", orte), ("energie_zeit_kurve", orte)):
    name = f"{fenster.VERFAHREN[verfahren]}: {wo.get('flaeche', 'x')}"
    angaben = {"strahlen": 2000} if verfahren == "energie_zeit_kurve" else {}
    projekt.berechne(name, verfahren, **wo, **angaben)
    haupt.zeige_ergebnis(name)
    for i in range(haupt.groesse.count()):
        haupt.groesse.setCurrentIndex(i)
        app.processEvents()
        sammle(haupt)
haupt._neue_quelle()
haupt._neuer_platz()
haupt._neuer_schnitt(True)
haupt._neuer_schnitt(False)
for i in range(haupt.baum.topLevelItemCount()):
    zweig = haupt.baum.topLevelItem(i)
    for eintrag in [zweig, *(zweig.child(j) for j in range(zweig.childCount()))]:
        TEXTE.update(a.text() for gruppe in haupt._baummenue(eintrag) for a in gruppe)
for art, feld in (("quelle", "quellen"), ("platz", "punkte_m"), ("flaeche", "publikum"),
                  ("schnitt", "schnitte")):  # fmt: skip
    for name in getattr(projekt, feld):
        haupt.waehle(art, name)
        app.processEvents()
        sammle(haupt)
schicht = next(iter(bearbeiten.schichten(projekt.raum)))
haupt.waehle("schicht", schicht)
haupt.waehle("nullpunkt", bearbeiten.NULLPUNKT[1])
sammle(haupt)

quelle = next(iter(projekt.quellen.values()))
for dialog in (
    bilder.Bilder(haupt),
    gehaeusedialog.Gehaeusedialog(["a"] * 4, Gehaeuse((0.4, 0.3, 0.6)), haupt),
    datenbankdialog.Datenbankfenster(haupt, fenster._t("Materialien")),
    datenbankdialog.Datenbankfenster(haupt),
    dialoge.Luftangaben(projekt.luft, haupt),
    dialoge.Objangaben(haupt),
    dialoge.Dxfangaben("a.dxf", haupt),
    dialoge.Boxangaben("a.sofa", haupt),
    dialoge.Arrayangaben({"x": None}, haupt),
    dialoge.Subangaben({"x": None}, haupt),
    dialoge.Reportangaben("x", {"y": False}, haupt),
    dialoge.Materialwahl(schicht, haupt),
    einstellungen.Einstellungen(haupt),
    filterdialog.Filterdialog("x", [Hochpass(80)]),
    hoerdialog.Hoerfenster(projekt),
    kenngroessenfenster.Kenngroessenfenster(fenster.VERFAHREN, haupt),
    sprachdialog.Sprachangaben(projekt, None, haupt),
    vorschlagdialog.Delays(projekt, haupt),
    vorschlagdialog.Ausrichtung(projekt, haupt),
    startseite.Startseite(),
):
    sammle(dialog)
haupt._gruppiere_um()
if haupt.flaechenwahl:
    sammle(haupt.flaechenwahl)
    haupt.flaechenwahl.close()
haupt.projekt.raum = None
haupt.setze_modus("bauen")
app.processEvents()
sammle(haupt)
for art in bauen.ARTEN:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        haupt._neues_teil(art)
    app.processEvents()
    sammle(haupt)
haupt.geaendert = False
haupt.close()
TEXTE.discard("")
(ordner / "texte.json").write_text(json.dumps(sorted(TEXTE), ensure_ascii=False), encoding="utf-8")
