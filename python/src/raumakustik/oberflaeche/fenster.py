# SPDX-License-Identifier: GPL-3.0-or-later
"""Hauptfenster: Projekt oeffnen, Saal in 3D ansehen, rechnen, Ergebnisse als Karte und Tabelle."""

import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from raumakustik import kern
from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.groessen import GROESSEN
from raumakustik.oberflaeche.beispiel import beispielprojekt
from raumakustik.oberflaeche.karte import OHNE_BAND, hat_kurve, karte, tabelle
from raumakustik.oberflaeche.rechnung import Rechnung, empfangsradius_m
from raumakustik.projekt import Projekt, lade_projekt
from raumakustik.texte import zahlentext

PROGRAMM = "Raumakustik"
DATEIEN = "Projekt (*.raumakustik)"
VERFAHREN = {
    "energie_zeit_kurve": "Nachhall und Kennwerte",
    "direktschall": "Direktschall",
    "reflexionen": "Direktschall und Reflexionen",
    "wellen": "Bassbereich bis 250 Hz",
    "impulsantwort": "Breitband-Impulsantwort",
}
ERKLAERUNG = {
    "energie_zeit_kurve": "T30, C80, STI und Pegel aus Spiegelquellen und Ray Tracing.",
    "direktschall": "Nur der direkte Schall der Lautsprecher, ohne Raum und Verdeckung.",
    "reflexionen": "Direkter Schall und bis zu zwei Reflexionen, mit Verdeckung und Beugung.",
    "wellen": "Wellenbasierte Rechnung mit Raummoden. Kann Minuten dauern.",
    "impulsantwort": "Alle Verfahren zusammen. Dauert am längsten.",
}
# Mit 20.000 Strahlen streut T30 merklich, siehe docs/oberflaeche.md; Python braucht zu lange
_STRAHLEN = (20_000, 100_000, 500_000) if kern.modul else (2_000, 20_000, 100_000)
STRAHLEN = dict(zip(("Vorschau", "Standard", "Genau"), _STRAHLEN, strict=True))
MIT_STRAHLEN = {"energie_zeit_kurve", "impulsantwort"}
ANSICHTEN = {
    "schraeg": "Schräg",
    "oben": "Von oben",
    "vorne": "Von vorne",
    "seite": "Von der Seite",
}
NAME, GRUPPE = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1


class Fenster(QMainWindow):
    """ansicht: 3D-Ansicht mit `szene`, `aktualisiere` und `schliesse`; None ohne 3D."""

    def __init__(self, projekt: Projekt | None = None, ansicht: QWidget | None = None):
        super().__init__()
        self.projekt = projekt or Projekt("Neues Projekt")
        self.pfad: Path | None = None
        self.geaendert = False
        self.rechnung: Rechnung | None = None
        self._ergebnis: str | None = None  # angezeigtes
        self._tafelergebnis: str | None = None  # zuletzt angezeigtes an Hoerplaetzen
        self._ansicht = ansicht
        self._start = 0.0
        self.setCentralWidget(ansicht or QLabel("Ohne 3D-Ansicht"))
        self._baue_menue()
        self._baue_projektbaum()
        self._baue_rechnen()
        self._baue_ergebnis()
        self._takt = QTimer(self, interval=200)
        self._takt.timeout.connect(self._frage_ab)
        self.resize(1360, 860)
        self.setze_projekt(self.projekt)

    # Aufbau

    def _baue_menue(self):
        datei = self.menuBar().addMenu("&Datei")
        for text, kuerzel, ziel in (
            ("&Öffnen …", QKeySequence.StandardKey.Open, self._oeffne),
            ("&Beispielsaal laden", None, self._lade_beispiel),
            ("&Speichern", QKeySequence.StandardKey.Save, self._speichere),
            ("Speichern &unter …", QKeySequence.StandardKey.SaveAs, self._speichere_unter),
            ("B&eenden", QKeySequence.StandardKey.Quit, self.close),
        ):
            aktion = QAction(text, self)
            if kuerzel is not None:
                aktion.setShortcut(kuerzel)
            aktion.triggered.connect(lambda _=False, z=ziel: z())
            datei.addAction(aktion)
        self._ansichtsmenue = self.menuBar().addMenu("&Ansicht")
        for name, text in ANSICHTEN.items():
            aktion = QAction(text, self)
            aktion.triggered.connect(lambda _=False, n=name: self._blicke(n))
            self._ansichtsmenue.addAction(aktion)
        self._ansichtsmenue.addSeparator()

    def _dock(self, titel: str, inhalt: QWidget, seite: Qt.DockWidgetArea):
        dock = QDockWidget(titel, self)
        dock.setObjectName(titel)
        dock.setWidget(inhalt)
        self.addDockWidget(seite, dock)
        self._ansichtsmenue.addAction(dock.toggleViewAction())

    def _baue_projektbaum(self):
        self.baum = QTreeWidget()
        self.baum.setHeaderHidden(True)
        self.baum.itemChanged.connect(self._schalte)
        self.baum.itemSelectionChanged.connect(self._waehle_im_baum)
        self._dock("Projekt", self.baum, Qt.DockWidgetArea.LeftDockWidgetArea)

    def _baue_rechnen(self):
        self.verfahren, self.ort, self.genauigkeit = QComboBox(), QComboBox(), QComboBox()
        for name, text in VERFAHREN.items():
            self.verfahren.addItem(text, name)
        for name, strahlen in STRAHLEN.items():
            self.genauigkeit.addItem(f"{name} ({strahlen // 1000}.000 Strahlen)", strahlen)
        self.genauigkeit.setCurrentIndex(1)
        self.verfahren.currentIndexChanged.connect(self._zeige_erklaerung)
        self._erklaerung = QLabel(wordWrap=True)
        self.knopf = QPushButton("Rechnen")
        self.knopf.clicked.connect(self._rechne_oder_brich_ab)
        self._balken = QProgressBar(minimum=0, maximum=0, visible=False)
        inhalt = QWidget()
        form = QFormLayout(inhalt)
        form.addRow("Verfahren", self.verfahren)
        form.addRow(self._erklaerung)
        form.addRow("Orte", self.ort)
        form.addRow("Genauigkeit", self.genauigkeit)
        form.addRow(self.knopf)
        form.addRow(self._balken)
        self._dock("Rechnen", inhalt, Qt.DockWidgetArea.RightDockWidgetArea)
        self._zeige_erklaerung()

    def _baue_ergebnis(self):
        self.groesse, self.band = QComboBox(), QComboBox()
        self.band.addItem("Alle", None)
        for f in TERZ_MITTENFREQUENZEN:
            self.band.addItem(zahlentext(f"{f:g}") + " Hz", f)
        for auswahl in (self.groesse, self.band):
            auswahl.currentIndexChanged.connect(self._zeichne_karte)
        self.beschriftung = QLabel(wordWrap=True)
        self._legende = QVBoxLayout()
        self._legende.setSpacing(2)
        inhalt = QWidget()
        form = QFormLayout(inhalt)
        form.addRow("Größe", self.groesse)
        form.addRow("Terz", self.band)
        form.addRow(self.beschriftung)
        form.addRow(self._legende)
        self._dock("Karte", inhalt, Qt.DockWidgetArea.RightDockWidgetArea)
        self.tafel = QTableWidget()
        self.tafel.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tafel.verticalHeader().hide()
        self.tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._dock("Hörplätze", self.tafel, Qt.DockWidgetArea.BottomDockWidgetArea)

    # Projekt

    def setze_projekt(self, projekt: Projekt, pfad: str | Path | None = None):
        self.projekt, self.pfad = projekt, Path(pfad) if pfad else None
        self.geaendert, self._ergebnis, self._tafelergebnis = False, None, None
        self.ort.clear()
        if projekt.punkte_m:
            self.ort.addItem("Hörplätze", {})
        for art, namen in (("flaeche", projekt.publikum), ("schnitt", projekt.schnitte)):
            for name in namen:
                self.ort.addItem(name, {art: name})
        self._zeige_projekt()
        self._blicke("schraeg")
        if projekt.ergebnisse:
            self.zeige_ergebnis(next(reversed(projekt.ergebnisse)))

    def lade(self, pfad: str | Path) -> bool:
        try:
            projekt = lade_projekt(pfad)
        except Exception as fehler:  # eine beschaedigte Datei darf das Programm nicht beenden
            self._melde(f"Die Datei lässt sich nicht öffnen:\n{pfad}\n\n{fehler}")
            return False
        self.setze_projekt(projekt, pfad)
        return True

    def speichere(self, pfad: str | Path) -> bool:
        try:
            self.projekt.speichere(pfad)
        except (OSError, ValueError) as fehler:
            self._melde(f"Die Datei lässt sich nicht speichern:\n{pfad}\n\n{fehler}")
            return False
        self.pfad, self.geaendert = Path(pfad), False
        self._zeige_titel()
        return True

    def _oeffne(self):
        if self._darf_verwerfen():
            ordner = str(self.pfad.parent) if self.pfad else ""
            pfad, _ = QFileDialog.getOpenFileName(self, "Projekt öffnen", ordner, DATEIEN)
            if pfad:
                self.lade(pfad)

    def _lade_beispiel(self):
        if self._darf_verwerfen():
            try:
                self.setze_projekt(beispielprojekt())
            except ImportError as fehler:
                self._melde(str(fehler))

    def _speichere(self) -> bool:
        return self.speichere(self.pfad) if self.pfad else self._speichere_unter()

    def _speichere_unter(self) -> bool:
        vorschlag = str(self.pfad or f"{self.projekt.name}.raumakustik")
        pfad, _ = QFileDialog.getSaveFileName(self, "Projekt speichern", vorschlag, DATEIEN)
        if not pfad:
            return False
        return self.speichere(pfad if Path(pfad).suffix else f"{pfad}.raumakustik")

    def _darf_verwerfen(self) -> bool:
        """Fragt nach laufender Rechnung und ungespeicherten Aenderungen."""
        knopf = QMessageBox.StandardButton
        if self.rechnung is not None:
            wahl = QMessageBox.question(self, PROGRAMM, "Die laufende Rechnung abbrechen?")
            if wahl != knopf.Yes:
                return False
            self.brich_ab()
        if not self.geaendert:
            return True
        wahl = QMessageBox.question(
            self, PROGRAMM, f"Änderungen an „{self.projekt.name}“ speichern?",
            knopf.Save | knopf.Discard | knopf.Cancel,
        )  # fmt: skip
        return self._speichere() if wahl == knopf.Save else wahl == knopf.Discard

    def closeEvent(self, ereignis):
        if not self._darf_verwerfen():
            ereignis.ignore()
            return
        if self._ansicht is not None:
            self._ansicht.schliesse()
        super().closeEvent(ereignis)

    # Anzeige des Projekts

    def _zeige_titel(self):
        stern = "*" if self.geaendert else ""
        self.setWindowTitle(f"{self.projekt.name}{stern} – {PROGRAMM}")

    def _zeige_projekt(self):
        self._zeige_titel()
        self._fuelle_baum()
        self.knopf.setEnabled(self.ort.count() > 0)
        self._fuelle_tabelle()
        if self._ansicht is not None:
            self._ansicht.szene.zeige(self.projekt)
        self._zeichne_karte()

    def _fuelle_baum(self):
        p = self.projekt
        self.baum.blockSignals(True)
        self.baum.clear()
        zweig = self._zweig("Raum")
        if p.raum is not None:
            flaechen = p.raum.flaechen
            for text in (
                f"{zahlentext(f'{p.raum.volumen_m3:,.0f}')} m³",
                f"{len(flaechen)} Flächen, {len({f.material.name for f in flaechen})} Materialien",
            ):
                QTreeWidgetItem(zweig, [text])
        zweig = self._zweig("Lautsprecher")
        for name in [*p.quellen, *p.gruppen]:
            eintrag = self._eintrag(zweig, name, "quelle")
            eintrag.setFlags(eintrag.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            an = Qt.CheckState.Unchecked if name in p.stumm else Qt.CheckState.Checked
            eintrag.setCheckState(0, an)
        for titel, namen in (
            ("Hörplätze", p.punkte_m), ("Publikumsflächen", p.publikum),
            ("Schnittebenen", p.schnitte),
        ):  # fmt: skip
            zweig = self._zweig(titel)
            for name in namen:
                self._eintrag(zweig, name, "ort")
        zweig = self._zweig("Ergebnisse")
        for name in p.ergebnisse:
            eintrag = self._eintrag(zweig, name, "ergebnis")
            if not p.ist_aktuell(name):
                eintrag.setText(0, f"{name} (veraltet)")
            if name == self._ergebnis:
                self.baum.setCurrentItem(eintrag)
        self.baum.expandAll()
        self.baum.blockSignals(False)

    def _zweig(self, titel: str) -> QTreeWidgetItem:
        zweig = QTreeWidgetItem(self.baum, [titel])
        zweig.setFlags(Qt.ItemFlag.ItemIsEnabled)
        return zweig

    def _eintrag(self, zweig: QTreeWidgetItem, name: str, gruppe: str) -> QTreeWidgetItem:
        eintrag = QTreeWidgetItem(zweig, [name])
        eintrag.setData(0, NAME, name)
        eintrag.setData(0, GRUPPE, gruppe)
        return eintrag

    def _schalte(self, eintrag: QTreeWidgetItem, _spalte: int):
        if eintrag.data(0, GRUPPE) != "quelle":
            return
        name = eintrag.data(0, NAME)
        an = eintrag.checkState(0) == Qt.CheckState.Checked
        self.projekt.stumm = self.projekt.stumm - {name} if an else self.projekt.stumm | {name}
        self.geaendert = True
        # Erst nach dem Ereignis: Der Baum entsteht neu, auch der Eintrag, der es ausgeloest hat
        QTimer.singleShot(0, self._zeige_projekt)

    def _waehle_im_baum(self):
        for eintrag in self.baum.selectedItems():
            if eintrag.data(0, GRUPPE) == "ergebnis":
                self.zeige_ergebnis(eintrag.data(0, NAME))

    def _blicke(self, ansicht: str):
        if self._ansicht is not None:
            self._ansicht.szene.blicke(ansicht)
            self._ansicht.aktualisiere()

    # Ergebnisse

    def zeige_ergebnis(self, name: str):
        self._ergebnis = name
        e = self.projekt.ergebnisse[name]
        # Bleibt die Groesse moeglich, bleibt sie auch gewaehlt
        vorher = self.groesse.currentData()
        self.groesse.blockSignals(True)
        self.groesse.clear()
        for groesse in GROESSEN if hat_kurve(self.projekt, name) else ["pegel"]:
            self.groesse.addItem(GROESSEN[groesse].name, groesse)
        self.groesse.setCurrentIndex(max(self.groesse.findData(vorher), 0))
        self.groesse.blockSignals(False)
        self._zeichne_karte()
        if e.punkte:
            self._tafelergebnis = name
            self._fuelle_tabelle()

    def _fuelle_tabelle(self):
        self.tafel.clear()
        koepfe, zeilen = [], []
        try:
            if self._tafelergebnis is not None:
                koepfe, zeilen = tabelle(self.projekt, self._tafelergebnis)
        except ValueError as fehler:
            koepfe, zeilen = [str(fehler)], []
        self.tafel.setColumnCount(len(koepfe))
        self.tafel.setRowCount(len(zeilen))
        self.tafel.setHorizontalHeaderLabels(koepfe)
        for i, zeile in enumerate(zeilen):
            for j, text in enumerate(zeile):
                feld = QTableWidgetItem(text)
                if j:
                    feld.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.tafel.setItem(i, j, feld)

    def _zeichne_karte(self):
        while (teil := self._legende.takeAt(0)) is not None:
            teil.widget().hide()
            teil.widget().deleteLater()
        e = self.projekt.ergebnisse.get(self._ergebnis)
        auf_flaeche = e is not None and bool(e.flaeche or e.schnitt)
        groesse = self.groesse.currentData()
        self.groesse.setEnabled(auf_flaeche)
        self.band.setEnabled(auf_flaeche and groesse not in OHNE_BAND)
        bild, text = None, "Rechne eine Publikumsfläche oder Schnittebene, um eine Karte zu sehen."
        if auf_flaeche:
            band_hz = None if groesse in OHNE_BAND else self.band.currentData()
            try:
                bild = karte(self.projekt, self._ergebnis, groesse, band_hz)
                text = f"{self._ergebnis}\n{bild.beschriftung}\n{bild.statistik}"
            except ValueError as fehler:
                text = str(fehler)
        elif e is not None:
            text = "Die Werte stehen in der Tabelle der Hörplätze."
        self.beschriftung.setText(text)
        for farbe, stufe in bild.stufen if bild else ():
            self._legende.addWidget(_legendenzeile(farbe, stufe))
        if self._ansicht is not None:
            self._ansicht.szene.zeige_karte(*((bild.zellen_m, bild.farben) if bild else (None,)))
            self._ansicht.aktualisiere()

    # Rechnen

    def _zeige_erklaerung(self):
        self._erklaerung.setText(ERKLAERUNG[self.verfahren.currentData()])
        self.genauigkeit.setEnabled(self.verfahren.currentData() in MIT_STRAHLEN)

    def _rechne_oder_brich_ab(self):
        self.brich_ab() if self.rechnung is not None else self.rechne()

    def rechne(self):
        """Startet die Rechnung mit den Einstellungen im Fenster."""
        verfahren = self.verfahren.currentData()
        orte = self.ort.currentData()
        angaben = dict(orte, verfahren=verfahren)
        name = f"{VERFAHREN[verfahren]}: {self.ort.currentText()}"
        try:
            if verfahren in MIT_STRAHLEN:
                angaben["strahlen"] = self.genauigkeit.currentData()
                angaben["radius_m"] = empfangsradius_m(self.projekt, **orte)
            self.rechnung = Rechnung(self.projekt, name, **angaben)
        except (ValueError, OSError) as fehler:
            self._melde(str(fehler))
            return
        self._start = time.monotonic()
        self._zeige_lauf(True)
        self._takt.start()

    def brich_ab(self):
        self._takt.stop()
        self.rechnung.brich_ab()
        self.rechnung = None
        self._zeige_lauf(False)
        self.statusBar().showMessage("Rechnung abgebrochen", 5000)

    def _zeige_lauf(self, laeuft: bool):
        self.knopf.setText("Abbrechen" if laeuft else "Rechnen")
        self._balken.setVisible(laeuft)
        for auswahl in (self.verfahren, self.ort, self.genauigkeit):
            auswahl.setEnabled(not laeuft)
        if not laeuft:
            self._zeige_erklaerung()

    def _frage_ab(self):
        dauer = time.monotonic() - self._start
        rechnung = self.rechnung
        try:
            ergebnis = rechnung.abfrage()
        except RuntimeError as fehler:
            self._beende_rechnung()
            self._melde(f"Die Rechnung ist fehlgeschlagen:\n{fehler}")
            return
        if ergebnis is None:
            self.statusBar().showMessage(f"{rechnung.name}: rechnet seit {dauer:.0f} s")
            return
        self._beende_rechnung()
        self.geaendert = True
        self._ergebnis = rechnung.name
        self._zeige_titel()
        self._fuelle_baum()
        self.zeige_ergebnis(rechnung.name)
        dauer = zahlentext(f"{dauer:.1f}")
        self.statusBar().showMessage(f"{rechnung.name}: fertig nach {dauer} s")

    def _beende_rechnung(self):
        self._takt.stop()
        self.rechnung = None
        self._zeige_lauf(False)

    def _melde(self, text: str):
        QMessageBox.warning(self, PROGRAMM, text)


def _legendenzeile(farbe: str, text: str) -> QWidget:
    zeile = QWidget()
    kasten, wort = QLabel(), QLabel(text)
    feld = QPixmap(28, 16)
    feld.fill(QColor(farbe))
    kasten.setPixmap(feld)
    reihe = QHBoxLayout(zeile)
    reihe.setContentsMargins(0, 0, 0, 0)
    reihe.addWidget(kasten)
    reihe.addWidget(wort, 1)
    return zeile


def fuehre_aus(argumente: list[str]) -> int:
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")  # VTK zeichnet nicht direkt auf Wayland
    app = QApplication(argumente)
    app.setApplicationName(PROGRAMM)
    from raumakustik.oberflaeche.ansicht3d import Ansicht3D

    fenster = Fenster(ansicht=Ansicht3D())
    fenster.show()
    pfade = app.arguments()[1:]
    if pfade:
        fenster.lade(pfade[0])
    return app.exec()
