# SPDX-License-Identifier: GPL-3.0-or-later
"""Modi des Fensters: im einen wird gerechnet, im anderen der Saal gebaut.

Als Teil von `Fenster`, damit dessen Datei nicht weiter waechst. Ein weiterer Modus braucht einen
Eintrag in `MODI` und in `BEREICHE` und, was in ihm anders ist als beim Rechnen.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QToolBar,
    QToolButton,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.geometrie import Material
from akufora.import_dxf import lies_plan
from akufora.kalibrierung import mit_materialien
from akufora.nullpunkt import raum_ab
from akufora.oberflaeche import bauen, bearbeiten, einstellungen, merkliste
from akufora.oberflaeche.dialoge import zahlenfeld
from akufora.oberflaeche.farben import Textfeld
from akufora.oberflaeche.felder import Auswahl, warnfarbe
from akufora.oberflaeche.hilfe import PROGRAMM
from akufora.oberflaeche.klartext import Beschriftung, Meldung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.plandialog import Plandialog
from akufora.oberflaeche.saalbild import Saalbild
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.symbole import befehlssymbol, symbol
from akufora.oberflaeche.warten import warte_auf
from akufora.saalplan import Saalplan, Teil
from akufora.texte import zahlentext

#: Modus -> Beschriftung, Erklaerung und Tastenkuerzel
MODI = {
    "bauen": (_t("Saal bauen"), _t("Saal aus Maßen bauen und ändern"), "Ctrl+1"),
    "rechnen": (
        _t("Akustik rechnen"),
        _t("Materialien, Lautsprecher, Plätze und Ergebnisse"),
        "Ctrl+2",
    ),
}
#: Modus -> Bereiche des Fensters, die es nur in ihm gibt
BEREICHE = {
    "bauen": ("Grundriss",),
    "rechnen": ("Rechnen", "Karte", "Hörplätze", "Detailauswertung"),
}
NUR_BEIM_RECHNEN = _t("Zum Ändern oben „Akustik rechnen“ wählen")
BAUHINWEIS = _t("Anklicken und ziehen, an den Kästchen die Größe ändern.")
ECKENHINWEIS = _t(
    "Ecken und Wände an den Kästchen ziehen. Doppelklick auf eine Wand fügt eine Ecke ein, "
    "Rechtsklick auf eine Ecke löscht sie."
)


class Leiste(QToolBar):
    """Umrandet eingeschaltete Schalter samt ihren Feldern, damit man sieht, was wozu gehoert."""

    LUFT = 3  # zwischen Rahmen und Inhalt

    def __init__(self, *werte):
        super().__init__(*werte)
        self.gruppen: tuple[tuple[QAction, list[QAction]], ...] = ()
        self._gemalt: list[QRect] = []
        rand = self.LUFT + 2  # sonst stiesse der Rahmen an den Rand der Leiste
        self.layout().setContentsMargins(rand, rand, rand, rand)

    def showEvent(self, ereignis):
        """Felder so hoch wie ihr Schalter: Dann ist der Rahmen ueberall gleich breit.

        Erst hier, vorher steht die Hoehe der Schalter nicht fest.
        """
        for schalter, teile in self.gruppen:
            hoehe = self.widgetForAction(schalter).sizeHint().height()
            for teil in teile:
                self.widgetForAction(teil).setFixedHeight(hoehe)
        super().showEvent(ereignis)

    def rahmen(self) -> list[QRect]:
        """Je Gruppe mit sichtbaren Feldern; was im Ueberlauf steckt, zaehlt nicht."""
        alle = []
        for schalter, teile in self.gruppen:
            knopf, *felder = (self.widgetForAction(a) for a in (schalter, *teile))
            felder = [f for f in felder if f.isVisible() and f.parentWidget() is self]
            if schalter.isChecked() and knopf.isVisible() and felder:
                umriss = knopf.geometry()
                for feld in felder:
                    umriss = umriss.united(feld.geometry())
                alle.append(umriss.adjusted(-self.LUFT, -self.LUFT, self.LUFT, self.LUFT))
        return alle

    def paintEvent(self, ereignis):
        super().paintEvent(ereignis)
        rahmen = self.rahmen()
        if rahmen != self._gemalt:
            # Qt zeichnet nur, wo sich ein Feld aendert; der uebrige Rahmen bliebe der alte
            self._gemalt = rahmen
            self.update()
        maler, farbe = QPainter(self), self.palette().color(QPalette.ColorRole.Highlight)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.setPen(QPen(farbe, 1))
        farbe.setAlpha(45)
        maler.setBrush(farbe)
        for umriss in rahmen:
            maler.drawRoundedRect(QRectF(umriss).adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)


class Baumodus:
    """Erwartet, was `Fenster` hat; `modus` ist einer aus `MODI`."""

    def _baue_variantenwahl(self):
        """Neben den Modi: Alles, was man aendert, gilt fuer den hier gewaehlten Stand."""
        self.variante = Auswahl()
        self.variante.setAccessibleName(_t("Variante"))
        self.variante.setToolTip(_t("Angezeigter und bearbeiteter Stand des Projekts"))
        self.variante.setSizeAdjustPolicy(
            Auswahl.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.variante.setMinimumContentsLength(18)
        self.variante.currentIndexChanged.connect(
            lambda nr: self.waehle_variante(self.staende()[nr])
        )
        self.leiste.addSeparator()
        self.variantenknopf = _menueknopf(_t("Varianten"), self._menues[_t("&Varianten")])
        self.variantenknopf.setToolTip(
            _t("Varianten anlegen, kopieren, umbenennen, löschen und vergleichen")
        )
        self.leiste.addWidget(self.variantenknopf)
        #: Nur zu sehen, wenn das Projekt Varianten hat
        self.variantenteile = [self.leiste.addWidget(self.variante)]

    def _baue_werkzeuge(self):
        """Werkzeugleiste mit den Modi und dem, was man in jedem oft braucht."""
        self.modus = "rechnen"
        self._stoffe: dict[str, Material] = {}  # Materialien der Schichten, auch verdeckter
        self._gebaut: tuple[Saalplan | None, list[str]] = (None, [])  # Plan und Hinweise dazu
        self._zugplan: Saalplan | None = None  # Plan zu Beginn des Ziehens
        self._zu_legen: tuple[Teil, bool] | None = None  # sucht eine Flaeche; ob es neu ist
        self._bereich_offen: dict[str, bool] = {}
        self._details_vorn = True  # beim Rechnen, vor der Tabelle der Hoerplaetze
        self._bereich_gross = {"Grundriss": (440, 700)}  # Breite und Hoehe
        self.leiste = Leiste(_t("Werkzeugleiste"), self)
        self.leiste.setObjectName("Werkzeugleiste")
        self.leiste.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(self.leiste)
        self.leiste.addActions([self.oeffnen, self.speichern, self.zurueck, self.vor])
        for aktion in (self.zurueck, self.vor):  # bekannte Symbole; der Platz ist knapp
            knopf = self.leiste.widgetForAction(aktion)
            knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.leiste.addSeparator()
        gruppe, self.modi = QActionGroup(self), {}
        for name, (text, erklaerung, taste) in MODI.items():
            aktion = QAction(text, self, checkable=True, shortcut=taste, toolTip=erklaerung)
            aktion.setChecked(name == self.modus)
            aktion.triggered.connect(lambda _=False, n=name: self.setze_modus(n))
            gruppe.addAction(aktion)
            self.modi[name] = aktion
            self.leiste.addAction(aktion)
            fett = self.leiste.widgetForAction(aktion).font()
            fett.setBold(True)
            self.leiste.widgetForAction(aktion).setFont(fett)
        erste = self._ansichtsmenue.actions()[0]
        self._ansichtsmenue.insertActions(erste, list(self.modi.values()))
        self._ansichtsmenue.insertSeparator(erste)
        self._baue_variantenwahl()
        self.leiste.addSeparator()

        self.teilmenue = QMenu(_t("&Teil des Saals"), self)
        self.teilaktionen = []
        for art, (text, erklaerung) in bauen.ARTEN.items():
            aktion = QAction(text, self, toolTip=erklaerung)
            aktion.triggered.connect(lambda _=False, a=art: self._fuege_teil_hinzu(a))
            self.teilaktionen.append(aktion)
        self.teilmenue.addActions(self.teilaktionen)
        self.teilmenue.setToolTipsVisible(True)
        self._einfuegemenue.addSeparator()
        self._einfuegemenue.addMenu(self.teilmenue)
        self.neu_beginnen = QAction(_t("Saal &neu beginnen"), self)
        self.neu_beginnen.setToolTip(_t("Setzt alle Maße zurück und entfernt alle Teile"))
        self.neu_beginnen.triggered.connect(lambda _=False: self._beginne_neu())

        self.mit_raster = QAction(_t("Raster"), self, checkable=True)
        self.mit_raster.setToolTip(_t("Beim Ziehen mit der Maus rasten die Maße ein"))
        an, weite = merkliste.bauraster() or (True, bauen.RASTER_M)
        self.mit_raster.setChecked(an)
        self.rasterweite = zahlenfeld(weite, 0.01, 5, schritt=0.05, einheit="m")
        self.rasterweite.setAccessibleName(_t("Weite des Bearbeitungsrasters"))
        self.rasterweite.setToolTip(_t("Schrittweite beim Ziehen mit der Maus"))
        self.mit_raster.toggled.connect(self._stelle_raster_um)
        self.rasterweite.valueChanged.connect(self._stelle_raster_um)
        blicke = QMenu(_t("Blick"), self)
        blicke.addActions(self._blickaktionen)
        teil = _menueknopf(_t("Teil hinzufügen"), self.teilmenue)
        objekt = _menueknopf(_t("Einfügen"), self._einfuegemenue)
        blick = _menueknopf(_t("Blick"), blicke)
        self.deckkraft = Auswahl()
        for prozent in einstellungen.deckkraefte():
            self.deckkraft.addItem(_t("Karte {prozent} %", prozent=prozent), prozent)
        self.deckkraft.setAccessibleName(_t("Deckkraft der Karte"))
        self.deckkraft.setToolTip(
            _t("Deckkraft der Karte in Ohrhöhe: je kleiner, desto mehr scheint durch")
        )
        self.deckkraft.currentIndexChanged.connect(self._stelle_publikumshoehe_um)
        self.dachhoehe = einstellungen.hoehenfeld()
        self.dachhoehe.setPrefix(_t("ab") + " ")
        self.dachdeckkraft = Auswahl()
        for prozent in einstellungen.deckkraefte("dachdeckkraft"):
            text = _t("Dach {prozent} %", prozent=prozent) if prozent != "0" else _t("Dach aus")
            self.dachdeckkraft.addItem(text, prozent)
        self.dachdeckkraft.setAccessibleName(_t("Deckkraft des Dachs"))
        self.dachdeckkraft.setToolTip(
            _t("Deckkraft des Dachs: je kleiner, desto mehr scheint durch")
        )
        self.dachhoehe.valueChanged.connect(self._stelle_dach_um)
        self.dachdeckkraft.currentIndexChanged.connect(self._stelle_dach_um)
        self._leistenteile = {
            "bauen": [
                self.leiste.addWidget(teil),
                self.mit_raster,
                self.leiste.addWidget(self.rasterweite),
            ],
            "rechnen": [self.leiste.addWidget(objekt)],
        }
        self.leiste.insertAction(self._leistenteile["bauen"][2], self.mit_raster)
        self.leiste.addSeparator()
        self.leiste.addWidget(blick)
        self.leiste.addActions([self.messen, self.ohrhoehe])
        kartenteil = self.leiste.addWidget(self.deckkraft)
        abstand = QWidget()  # haelt die Rahmen der beiden auseinander
        abstand.setFixedWidth(4 * Leiste.LUFT)
        luecke = self.leiste.addWidget(abstand)
        self.leiste.addAction(self.dach)
        self._leistenteile["rechnen"] += [self.ohrhoehe, luecke, self.dach]
        #: Schalter und ihre Felder; nur bei Bedarf zu sehen, sonst wird die Leiste zu lang
        self._schalterteile = (
            (self.ohrhoehe, [kartenteil]),
            (self.dach, [self.leiste.addWidget(f) for f in (self.dachhoehe, self.dachdeckkraft)]),
        )
        self.leiste.gruppen = (
            (self.mit_raster, [self._leistenteile["bauen"][2]]),
            *self._schalterteile,
        )
        self._bebildert = [  # was ein Symbol traegt; beim Wechsel des Farbschemas neu gesetzt
            (teil, "teil-hinzufuegen"),
            (objekt, "hinzufuegen"),
            (self.variantenknopf, "varianten"),
            (blick, "blick"),
            (self.teilmenue.menuAction(), "teil-hinzufuegen"),
            (self.kegelmenue.menuAction(), "abstrahlkegel"),
            *zip(self.teilaktionen, bauen.ARTEN, strict=True),
        ]
        for aktion in self.findChildren(QAction, options=Qt.FindChildOption.FindDirectChildrenOnly):
            if name := befehlssymbol(aktion.text()):
                self._bebildert.append((aktion, name))
        for aktion in (*self.modi.values(), self.mit_raster, self.messen, self.ohrhoehe, self.dach):
            # Nach jeder Aenderung uebernimmt der Knopf wieder das Symbol der Aktion
            aktion.changed.connect(lambda a=aktion: self._bebildere_schalter(a))
        self._bebildere()

    def _zeige_schalterteile(self, modus: str):
        for schalter, teile in self._schalterteile:
            for aktion in teile:
                aktion.setVisible(modus == "rechnen" and schalter.isChecked())

    def _bebildere_schalter(self, aktion: QAction):
        name = next(name for ziel, name in self._bebildert if ziel is aktion)
        self.leiste.widgetForAction(aktion).setIcon(symbol(name, schalter=True))

    def _bebildere(self):
        for ziel, name in self._bebildert:
            ziel.setIcon(symbol(name))

    def _baue_grundriss(self):
        self.saalbild, self.saalstand = Saalbild(), Textfeld()
        self.saalbild.angeklickt.connect(self._waehle_im_bild)
        self.saalbild.gezogen.connect(self._ziehe_im_bau)
        self.saalbild.losgelassen.connect(self._losgelassen)
        self.saalbild.ecke_gewuenscht.connect(self._fuege_ecke_ein)
        self.saalbild.ecke_weg.connect(
            lambda nr: self._aendere_ecken(lambda plan: plan.loesche_ecke(nr))
        )
        inhalt = QWidget()
        spalte = QVBoxLayout(inhalt)
        spalte.addWidget(self.saalbild, 1)
        spalte.addWidget(self.saalstand)
        self.bauhinweis = Beschriftung(wordWrap=True)
        spalte.addWidget(self.bauhinweis)
        self.wahlknoepfe = QWidget(visible=False)
        zeile = QHBoxLayout(self.wahlknoepfe)
        zeile.setContentsMargins(0, 0, 0, 0)
        self.ohne_wahl = QPushButton(_t("Ohne Anklicken einfügen"))
        self.ohne_wahl.setToolTip(_t("An einen üblichen Ort, danach verschiebbar"))
        self.ohne_wahl.clicked.connect(lambda: self._nimm_stelle(None, vorgabe=True))
        self.wahl_abbrechen = QPushButton(_t("Abbrechen"), toolTip=_t("Taste Esc"))
        self.wahl_abbrechen.clicked.connect(lambda: self._beende_wahl())
        zeile.addWidget(self.ohne_wahl)
        zeile.addWidget(self.wahl_abbrechen)
        zeile.addStretch()
        spalte.addWidget(self.wahlknoepfe)
        self._esc = QAction(self, shortcut="Esc", enabled=False)
        self._esc.triggered.connect(lambda _=False: self._beende_wahl())
        self.addAction(self._esc)
        for bild in (self.saalbild, self._ansicht):
            if bild is not None:
                bild.stelle_gezeigt.connect(self._zeige_stelle)
                bild.stelle_gewaehlt.connect(self._nimm_stelle)
        self._dock("Grundriss", _t("Grundriss"), inhalt, Qt.DockWidgetArea.RightDockWidgetArea)

    @property
    def baut(self) -> bool:
        return self.modus == "bauen"

    @property
    def raster_m(self) -> float | None:
        """Weite des Bearbeitungsrasters; None, wenn es aus ist."""
        return self.rasterweite.value() if self.mit_raster.isChecked() else None

    # Wechsel

    def setze_modus(self, modus: str):
        """Wechselt den Modus. Zum Bauen braucht es einen Saal aus Massen, sonst entsteht einer."""
        self.eigenschaften.uebernimm_eingabe()
        vorher = self.projekt.raum
        if modus == self.modus or (modus == "bauen" and not self._bereite_saal_vor()):
            self.modi[self.modus].setChecked(True)
            return
        neu = modus == "bauen" and self._ansicht is not None and vorher is not self.projekt.raum
        self._wechsle(modus)
        self.auswahl = bauen.SAAL if self.baut else None
        self._zeige_projekt()
        if self.baut:
            self.statusBar().showMessage(
                _t(
                    "Teil anklicken, dann ziehen. Die Würfel ändern Größe und Höhe. Weiter mit "
                    "„Akustik rechnen“ in der Werkzeugleiste"
                ),
                15_000,
            )
        if neu:  # erst danach hat das Bild seine neue Groesse
            # Wer das Fenster sofort schliesst, baut dann nicht mehr
            QTimer.singleShot(0, self, lambda: self.baut and self._blicke("schraeg"))

    def _wechsle(self, modus: str):
        """Nur der Zustand des Fensters; danach gehoert `_zeige_projekt` aufgerufen."""
        self._beende_wahl()
        self._zeige_bereiche(modus)
        self.modus, self._stoffe, self._zugplan = modus, {}, None
        self.modi[modus].setChecked(True)
        if self.baut:
            if self.flaechenwahl is not None:
                self.flaechenwahl.close()
            self.messen.setChecked(False)

    def _zeige_bereiche(self, modus: str):
        """Tauscht die Bereiche aus; was der Nutzer geschlossen hat, bleibt zu."""
        if self.modus == "rechnen" != modus:
            self._details_vorn = self.details.offen
        # Erst schliessen, dann oeffnen: Alle zusammen draengten das Fenster groesser
        for name in sorted(BEREICHE, key=lambda n: n == modus):
            for t in BEREICHE[name]:
                dock = self._docks[t]
                if name == self.modus != modus:
                    self._bereich_offen[t] = not dock.isHidden()
                    if dock.isVisible():
                        self._bereich_gross[t] = dock.width(), dock.height()
                dock.toggleViewAction().setVisible(name == modus)
                if name != modus:
                    dock.hide()
                elif modus != self.modus:
                    dock.setVisible(self._bereich_offen.get(t, True))
        if modus == "rechnen" != self.modus and self._details_vorn:
            self._docks["Detailauswertung"].raise_()
        if modus != self.modus:  # sonst verteilt Qt den Platz neu
            gross = {t: self._bereich_gross[t] for t in BEREICHE[modus] if t in self._bereich_gross}
            docks = [self._docks[t] for t in gross]
            waagrecht, senkrecht = Qt.Orientation.Horizontal, Qt.Orientation.Vertical
            if gross:
                self.resizeDocks(docks[:1], [next(iter(gross.values()))[0]], waagrecht)
                self.resizeDocks(docks, [hoehe for _, hoehe in gross.values()], senkrecht)
        for name, teile in self._leistenteile.items():
            for aktion in teile:
                aktion.setVisible(name == modus)
        self._zeige_schalterteile(modus)
        if modus == "bauen" and self.rechnung is not None:
            self._rechendock.show()  # dort laesst sie sich abbrechen

    def _bereite_saal_vor(self) -> bool:
        """Sorgt fuer einen Raum aus einem Bauplan; False, wenn der Nutzer es sich anders ueberlegt.

        Ein neuer Saal ist ein Schritt, den Rueckgaengig zuruecknimmt.
        """
        plan, alt = self.projekt.saalplan, self.projekt.raum
        ja = Meldung.StandardButton.Yes
        if plan and alt:
            if not (weg := bauen.nur_im_raum(plan, alt)):
                return True
            namen = "\n".join(weg[:8] + (["…"] if len(weg) > 8 else []))
            frage = _t(
                "Diese Schichten sind durch Umgruppieren oder Umbenennen entstanden und fallen "
                "bei der ersten Änderung am Saal weg:\n\n{namen}\n\nTrotzdem den Saal ändern?",
                namen=namen,
            )
            return Meldung.question(self, PROGRAMM, frage) == ja
        if alt is not None:
            frage = _t(
                "Der Raum kommt aus einem 3D-Modell, seine Form lässt sich hier nicht ändern.\n\n"
                "Stattdessen einen neuen Saal aus Maßen beginnen? Er ersetzt das Modell; "
                "Rückgängig holt es zurück."
            )
            if Meldung.question(self, PROGRAMM, frage) != ja:
                return False
        plan = Saalplan(schichten=bauen.SCHICHTEN)
        try:
            raum, _ = bauen.baue(plan, {})
        except ValueError as fehler:  # manifold3d fehlt
            self._melde(fehlertext(fehler))
            return False
        self._setze_raum(self._mit_materialien(raum), plan=plan)
        return True

    # Grundriss aus einer Zeichnung

    def _waehle_plan(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("Grundriss aus DXF-Plan"), "", _t("CAD-Zeichnungen (*.dxf)")
        )
        if pfad:
            self.lade_plan(pfad)

    def lade_plan(self, pfad: str | Path, einheit_m: float | None = None):
        """Neuer Saal mit einem Umriss aus einem 2D-Plan; ein Schritt fuer Rueckgaengig."""
        self.eigenschaften.uebernimm_eingabe()
        name = Path(pfad).name
        try:
            zeichnung = warte_auf(
                self, _t("Plan wird eingelesen: {name}", name=name), lies_plan, pfad
            )
        except Exception as fehler:  # fremde Dateien koennen auf jede Art kaputt sein
            self._melde_datei(_t("Der Plan lässt sich nicht lesen"), pfad, fehler)
            return
        alt, ersetzt = self.projekt.saalplan, ""
        if self.projekt.raum is not None:
            ersetzt = _t("Der Grundriss ersetzt ")
            ersetzt += (
                _t("das 3D-Modell") if alt is None else _t("den jetzigen Saal mit seinen Teilen")
            )
            ersetzt += _t(". Rückgängig holt alles zurück.")
        namen = alt.schichten if alt else bauen.SCHICHTEN
        dialog = Plandialog(
            zeichnung, name, alt.hoehe_m if alt else 6.0, einheit_m, ersetzt, self, namen
        )
        if not dialog.exec():
            return
        raum = dialog.raum
        if alt:  # Boden, Waende und Decke behalten ihr Material
            raum = mit_materialien(raum, bearbeiten.gleichnamige(raum, self.projekt.raum))
        else:
            raum = self._mit_materialien(raum)
        self._stoffe = {}
        self._setze_raum(raum, Path(pfad).stem, dialog.plan)
        if self.baut:
            self.waehle(*bauen.SAAL)
        else:
            self.setze_modus("bauen")
        self.statusBar().showMessage(_t("Übernommen: {plan}", plan=bauen.saaltext(dialog.plan)))

    # Aendern

    def _setze_plan(self, plan: Saalplan, schluessel=None, auswahl=None, umbenannt=None):
        """Baut den Raum neu; passt etwas nicht, steht es in einer Meldung und alles bleibt.

        auswahl: was danach gewaehlt ist. umbenannt: alter und neuer Name eines Teils.
        """
        self._beende_wahl()
        with self._aenderung(schluessel):
            alt = self.projekt.saalplan
            if alt.ecken_m and not plan.ecken_m:  # um die Mittellinie, damit der Saal bleibt
                x, y = self.projekt.nullpunkt_m
                self.projekt.nullpunkt_m = x, y - alt.mitte_m
            self.projekt.raum = self._raum_zu(plan, umbenannt)
            self.projekt.saalplan = plan
            self.auswahl = auswahl or self.auswahl

    def _raum_zu(self, plan: Saalplan, umbenannt: tuple[str, str] | None = None):
        # Auch Teile, die gerade verdeckt oder ausserhalb sind, behalten so ihr Material
        self._stoffe |= {n: s.material for n, s in bearbeiten.schichten(self.projekt.raum).items()}
        stoffe = dict(self._stoffe)
        if umbenannt:
            for zusatz in ("", plan.schichten[3]):
                alt, neu = (name + zusatz for name in umbenannt)
                if alt in stoffe:
                    stoffe[neu] = bearbeiten.umbenannt(stoffe[alt], neu)
        raum, hinweise = bauen.baue(plan, stoffe)
        self._gebaut = plan, hinweise
        return raum_ab(raum, self.projekt.nullpunkt_m)

    def _hinweise(self) -> list[str]:
        """Was am Saal auffaellt; nach Rueckgaengig oder beim Wechsel wird dafuer neu gebaut."""
        plan = self.projekt.saalplan
        if self._gebaut[0] is not plan:
            try:
                self._gebaut = plan, bauen.baue(plan, {})[1]
            except ValueError as fehler:  # Datei von Hand geaendert
                self._gebaut = plan, [fehlertext(fehler)]
        return self._gebaut[1]

    def _fuege_ecke_ein(self, wand: int, anteil: float):
        self._aendere_ecken(lambda plan: plan.fuege_ecke_ein(wand, anteil))

    def _aendere_ecken(self, aendere):
        try:
            plan = aendere(self.projekt.saalplan)
        except ValueError as fehler:
            self._melde(fehlertext(fehler))
            return
        self._setze_plan(plan, auswahl=bauen.SAAL)

    # Flaeche fuer ein Teil waehlen

    def _fuege_teil_hinzu(self, art: str):
        """Fragt nach der Flaeche, wo es mehrere Orte gibt; Buehnen haben ihren festen Platz."""
        if art not in (*bauen.AN_WAND, *bauen.AM_BODEN):
            self._neues_teil(art)
            return
        self.eigenschaften.uebernimm_eingabe()
        plan, name = bauen.fuege_ein(self.projekt.saalplan, art)
        self._beginne_wahl(bauen.finde(plan, name), neu=True)

    def _waehle_wand(self, name: str):
        self._beginne_wahl(bauen.finde(self.projekt.saalplan, name), neu=False)

    def _beginne_wahl(self, teil: Teil, neu: bool):
        self.messen.setChecked(False)  # Klicks koennen nur eines bedeuten
        self._zu_legen = teil, neu
        self.ohne_wahl.setVisible(neu)
        self._schalte_wahl(teil.art)
        self.statusBar().showMessage(_t("{wahltext} Esc bricht ab.", wahltext=self._wahltext()))
        self._zeige_stelle(None)

    def _beende_wahl(self):
        self._beende_rechteck()
        if self._zu_legen is None:
            return
        self._zu_legen = None
        self._schalte_wahl(None)
        self.statusBar().clearMessage()
        self._zeige_vorschau(None)

    def _schalte_wahl(self, art: str | None):
        self._esc.setEnabled(art is not None)
        self.wahlknoepfe.setVisible(art is not None)
        for bild in (self.saalbild, self._ansicht):
            if bild is not None:
                bild.platziert = art
                if art:
                    bild.setCursor(Qt.CursorShape.CrossCursor)
                else:
                    bild.unsetCursor()
        self._zeige_bauhinweis()

    def _wahltext(self) -> str:
        teil, neu = self._zu_legen
        ziel = _t("die Wand") if teil.art in bauen.AN_WAND else _t("die Stelle auf dem Boden")
        return _t(
            "{neu}: {ziel} anklicken.",
            neu=bauen.ARTEN[teil.art][0] if neu else f"„{teil.name}“",
            ziel=ziel,
        )

    def _zeige_bauhinweis(self):
        schrift = self.bauhinweis.font()
        schrift.setBold(self._zu_legen is not None)
        self.bauhinweis.setFont(schrift)
        if self._zu_legen:
            text = _t(
                "{wahltext} Das geht im Grundriss, im Längsschnitt und im 3D-Bild.",
                wahltext=self._wahltext(),
            )
        else:
            text = ECKENHINWEIS if self.projekt.saalplan.ecken_m else BAUHINWEIS
        self.bauhinweis.setText(text)

    def _zeige_stelle(self, stelle: bauen.Stelle | None):
        """Hebt hervor, wohin das Teil bei einem Klick kaeme."""
        if self._zu_legen is None:
            return
        if stelle is None:
            self._zeige_vorschau(None)
            return
        plan = self.projekt.saalplan
        teil = bauen.lege_an(plan, self._zu_legen[0], stelle, self.raster_m)
        self._zeige_vorschau((stelle.seite, teil))

    def _zeige_vorschau(self, vorschau: tuple[str | None, Teil] | None):
        if vorschau == self.saalbild.vorschau:
            return
        self.saalbild.vorschau = vorschau
        self.saalbild.update()
        if self._ansicht is not None:
            self._ansicht.szene.vorschau = vorschau
            self._ansicht.szene.zeichne_wahl()
            self._ansicht.aktualisiere()

    def _nimm_stelle(self, stelle: bauen.Stelle | None, vorgabe: bool = False):
        """Legt das Teil an die angeklickte Stelle, mit vorgabe an den Ort aus dem Plan."""
        if self._zu_legen is None:
            return
        teil, neu = self._zu_legen
        if stelle is None and not vorgabe:
            was = _t("keine passende Wand") if teil.art in bauen.AN_WAND else _t("kein Boden")
            self.statusBar().showMessage(
                _t("Dort ist {was}. {wahltext} Esc bricht ab.", was=was, wahltext=self._wahltext())
            )
            return
        plan = self.projekt.saalplan
        if stelle is not None:
            teil = bauen.lege_an(plan, teil, stelle, self.raster_m)
        if neu:
            self._vergiss_stoffe(teil.name)
            plan = replace(plan, teile=(*plan.teile, teil))
        else:
            plan = bauen.setze_teil(plan, teil.name, masse=teil.masse)
        self._setze_plan(plan, auswahl=("teil", teil.name))

    def _neues_teil(self, art: str):
        plan, name = bauen.fuege_ein(self.projekt.saalplan, art)
        self._vergiss_stoffe(name)
        self._setze_plan(plan, auswahl=("teil", name))

    def _lege_teil_daneben(self, teil: Teil):
        plan, name = bauen.lege_daneben(self.projekt.saalplan, teil)
        for zusatz in ("", plan.schichten[3]):  # die Kopie bekommt das Material des Vorbilds
            schicht = bearbeiten.schichten(self.projekt.raum).get(teil.name + zusatz)
            if schicht and name != teil.name:
                self._stoffe[name + zusatz] = bearbeiten.umbenannt(schicht.material, name + zusatz)
        self._setze_plan(plan, auswahl=("teil", name))

    def _loesche_teil(self, name: str):
        self._setze_plan(bauen.loesche(self.projekt.saalplan, name), auswahl=bauen.SAAL)

    def _vergiss_stoffe(self, name: str):
        """Ein neues Teil soll nicht das Material eines geloeschten erben."""
        for zusatz in ("", self.projekt.saalplan.schichten[3]):
            self._stoffe.pop(name + zusatz, None)

    def _benenne_teil_um(self, alt: str, neu: str):
        neu = neu.strip()
        plan = bauen.setze_teil(self.projekt.saalplan, alt, name=neu)
        self._setze_plan(plan, auswahl=("teil", neu), umbenannt=(alt, neu))

    def _beginne_neu(self):
        self._stoffe = {}
        self._setze_plan(Saalplan(schichten=bauen.SCHICHTEN), auswahl=bauen.SAAL)

    def _ziehe_im_bau(self, griff: str, weg_m):
        """Ein Schritt mit gedrueckter Maustaste; gerechnet wird immer ab dem Beginn des Zugs."""
        if not self.baut:
            self._ziehe_publikum(griff, weg_m)
            return
        if self.auswahl == bearbeiten.NULLPUNKT:
            p = self.projekt
            self._ziehe_nullpunkt(
                bauen.ziehe_nullpunkt(p.saalplan, p.nullpunkt_m, weg_m, self.raster_m)
            )
            return
        if self._zugplan is None:
            self._zugplan = self.projekt.saalplan
        try:
            plan = bauen.ziehe(self._zugplan, self.auswahl, griff, weg_m, self.raster_m)
            if plan == self.projekt.saalplan:
                return  # noch im selben Rasterschritt
            raum = self._raum_zu(plan)
        except ValueError as fehler:  # so geht es nicht, der letzte gueltige Stand bleibt
            self.statusBar().showMessage(fehlertext(fehler))
            return
        self.verlauf.merke(self.projekt, ("bauen", self.auswahl, griff))
        self.projekt.raum, self.projekt.saalplan = raum, plan
        self.geaendert = True
        self.statusBar().showMessage(
            bauen.masstext(plan, self.auswahl, self._zugplan, self.projekt.nullpunkt_m)
        )
        self._zeige_bauplatz()

    def _stelle_raster_um(self, *_):
        self.rasterweite.setEnabled(self.mit_raster.isChecked())
        if self._merkt_aufteilung:
            merkliste.merke_bauraster(self.mit_raster.isChecked(), self.rasterweite.value())
        if self.baut:
            self._zeige_bauplatz()

    # Anzeige

    def _zeige_bauplatz(self):
        """3D-Bild, Grundriss und was am Saal auffaellt."""
        plan = self.projekt.saalplan
        if self._ansicht is not None:
            szene = self._ansicht.szene
            szene.auswahl = self.auswahl
            szene.bau = bauen.Bauplatz(plan, self.raster_m, self.projekt.nullpunkt_m)
            szene.zeige(self.projekt)
            self._ansicht.aktualisiere()
        null = np.add(self.projekt.nullpunkt_m, self._nullzug_m)
        self.saalbild.zeige(plan, self.auswahl, self.raster_m, null)
        self._zeige_bauhinweis()
        hinweise = self._hinweise()
        palette = self.palette()
        if hinweise:
            palette.setColor(QPalette.ColorRole.WindowText, warnfarbe(palette))
        self.saalstand.setPalette(palette)
        volumen = _t(
            "Volumen {volumen_m3} m³", volumen_m3=zahlentext(f"{self.projekt.raum.volumen_m3:,.0f}")
        )
        self.saalstand.setText("\n".join([volumen, *hinweise]))

    def _fuelle_bauteile(self, zweig: QTreeWidgetItem):
        """Saal und Teile zum Bearbeiten, vor den uebrigen Angaben zum Raum."""
        plan = self.projekt.saalplan
        eintrag = self._eintrag(zweig, _t("Saal"), "saal")
        eintrag.setText(0, bauen.saaltext(plan))
        eintrag.setIcon(0, symbol("saal"))
        fehlt = bauen.verdeckte(plan, self.projekt.raum)
        for teil in plan.teile:
            eintrag = self._eintrag(zweig, teil.name, "teil")
            eintrag.setIcon(0, symbol(teil.art))
            eintrag.setToolTip(0, klar(bauen.ARTEN[teil.art][0]))
            if teil.name in fehlt:
                eintrag.setText(0, _t("{name} (außerhalb oder verdeckt)", name=teil.name))
                eintrag.setIcon(0, symbol("warnung"))
                eintrag.setForeground(0, warnfarbe(self.palette()))

    def _graue_aus(self):
        """Was sich im Baumodus nicht bearbeiten laesst, bleibt sichtbar, aber ausgegraut."""
        for i in range(self.baum.topLevelItemCount()):
            zweig = self.baum.topLevelItem(i)
            kinder = [
                e for e in self._eintraege() if self._zweig_von(e) is zweig and e is not zweig
            ]
            if zweig.text(0) == _t("Raum"):
                grau = [
                    k for k in kinder if k.data(0, self.GRUPPE) not in {"saal", "teil", "nullpunkt"}
                ]
            else:
                grau = [zweig, *kinder]
            for eintrag in grau:
                eintrag.setDisabled(True)
                eintrag.setData(0, Qt.ItemDataRole.ForegroundRole, None)  # auch Warnungen grau
                eintrag.setToolTip(0, klar(f"{eintrag.text(0)}\n{NUR_BEIM_RECHNEN}"))

    def _bauplatzmenue(self, eintrag: QTreeWidgetItem) -> list[list[QAction]]:
        """Rechtsklick im Projektbaum, solange gebaut wird."""
        zweig = self._zweig_von(eintrag)
        if eintrag.isDisabled() or zweig.text(0) != _t("Raum"):
            return []
        self._schalte_bearbeiten()
        if eintrag.data(0, self.GRUPPE) == "nullpunkt":
            return [[self.mittig]]
        if eintrag.data(0, self.GRUPPE) == "teil":
            return [
                [self.ausschneiden, self.kopieren, self.einfuegen_kopie, self.verdoppeln],
                [self.umbenennen, self.loeschen],
            ]
        einfuegen = [self.einfuegen_kopie] if self.einfuegen_kopie.isEnabled() else []
        saal = [self.neu_beginnen, self.grundriss_dxf]
        return [g for g in (self.teilaktionen, einfuegen, saal) if g]


def _menueknopf(text: str, menue: QMenu) -> QToolButton:
    knopf = QToolButton()
    knopf.setText(text)
    knopf.setMenu(menue)
    knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    knopf.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
    return knopf
