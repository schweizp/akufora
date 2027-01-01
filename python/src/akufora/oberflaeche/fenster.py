# SPDX-License-Identifier: GPL-3.0-or-later
"""Hauptfenster: Projekt oeffnen, Saal in 3D ansehen, rechnen, Ergebnisse als Karte und Tabelle."""

import os
import sys
import time
import traceback
import warnings
from collections.abc import Callable
from contextlib import contextmanager, suppress
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import (
    QEvent,
    QLibraryInfo,
    QLocale,
    QSignalBlocker,
    Qt,
    QTimer,
    QTranslator,
    QUrl,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QProgressBar,
    QProxyStyle,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolTip,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora import webansicht
from akufora.benutzerdatenbank import Benutzerdatenbank, Vorhanden
from akufora.darstellung import Darstellung
from akufora.direktschall import Quelle
from akufora.export_daten import _dateinamen
from akufora.farbskala import STANDARD
from akufora.gehaeuse import Gehaeuse
from akufora.geometrie import Material, Raum
from akufora.gleichmaessigkeit import nachhallhinweis
from akufora.groessen import GROESSEN, beschrifte_sti
from akufora.gruppe import LineArray
from akufora.import_dxf import NurPlan, OhneEinheit
from akufora.import_ifc import ifc_raeume
from akufora.import_xld import lies_xld
from akufora.impulsantwort import Impulsantwort
from akufora.kalibrierung import Kalibrierung, mit_materialien
from akufora.kennung import kennung
from akufora.lautsprecher import Lautsprecher
from akufora.luft import Luft
from akufora.materialeinfluss import Materialeinfluss
from akufora.nullpunkt import raum_ab
from akufora.oberflaeche import (
    aufraeumen,
    ausgabe,
    ausrichtung,
    bauen,
    bearbeiten,
    besetzung,
    einstellungen,
    erklaerungen,
    hilfe,
    merkliste,
    nachfuehrung,
    sicherung,
    vorschlagdialog,
)
from akufora.oberflaeche.anlagendialog import Anlagenangaben
from akufora.oberflaeche.anpassdialog import Anpassung, Einfluss, Messung
from akufora.oberflaeche.ballonansicht import Ballonansicht
from akufora.oberflaeche.baumodus import Baumodus
from akufora.oberflaeche.beispiel import beispielprojekt
from akufora.oberflaeche.bilder import Bilder
from akufora.oberflaeche.datenbankdialog import (
    Datenbankfenster,
    importiere_ordner,
    importiere_zip,
)
from akufora.oberflaeche.detailfeld import Detailauswertung
from akufora.oberflaeche.dialoge import (
    Arrayangaben,
    Boxangaben,
    Dxfangaben,
    Luftangaben,
    Materialwahl,
    Objangaben,
    Ordnerangaben,
    Reportangaben,
    Subangaben,
    Weitergabe,
    dauertext,
    ergebnisgroessentext,
    frage_box,
    groessentext,
    rechenzeittext,
)
from akufora.oberflaeche.eigenschaften import ALLE, ERGEBNISSE, OHNE_ROHDATEN, Eigenschaften
from akufora.oberflaeche.farbdialog import Farbdialog
from akufora.oberflaeche.farben import Stufenlegende, Textfeld
from akufora.oberflaeche.felder import (
    Auswahl,
    Bewertungswahl,
    Formular,
    Tafel,
    Terzwahl,
    nebenfarbe,
    px,
    warnfarbe,
)
from akufora.oberflaeche.filmfenster import Film, Filmwahl
from akufora.oberflaeche.filterdialog import Filterdialog
from akufora.oberflaeche.flaechenwahl import Flaechenwahl
from akufora.oberflaeche.gehaeusedialog import frage_gehaeuse
from akufora.oberflaeche.hoerdialog import Hoerfenster, hoerbare
from akufora.oberflaeche.karte import (
    OHNE_BAND,
    Karte,
    gemeinsame_grenzen,
    gemeinsame_stufe,
    hat_kurve,
    karte,
    ohne_auswertung,
    pruefe_karte,
    pruefe_vergleich,
    tabelle,
    zugehoerige,
)
from akufora.oberflaeche.kenngroessenfenster import Kenngroessenfenster
from akufora.oberflaeche.klartext import Beschriftung, Meldung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.publikumsmodus import Publikumsmodus
from akufora.oberflaeche.rechnung import (
    Anpassungslauf,
    Einflusslauf,
    Filmlauf,
    Rechnung,
    Reportlauf,
    berichte,
    bytes_je_platz,
    empfangsradius_m,
    pruefe_abstand,
)
from akufora.oberflaeche.sprachdialog import Sprachangaben
from akufora.oberflaeche.sprache import groessenname, kerntext, schreibweisen
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.startseite import Startseite
from akufora.oberflaeche.symbole import ZWEIGE, symbol
from akufora.oberflaeche.wachhalten import Wachhalter
from akufora.oberflaeche.warten import warte_auf, warte_mit_verlauf, wartezeiger
from akufora.projekt import RASTER_M, Ergebnis, Projekt, lade_projekt
from akufora.publikum import HOEHE_SITZEND_M, Publikumsflaeche
from akufora.saalplan import Saalplan
from akufora.sprache import Sprachsituation
from akufora.texte import grundsprache, zahlentext
from akufora_start.programm import Programm, symboldatei

PROGRAMM = hilfe.PROGRAMM
KARTE_NACH_MS = 30  # so lange hat das Fenster, um die neue Auswahl erst einmal zu zeigen
#: Meldung "wird berechnet": eigener Grund und eigene Schrift, im hellen wie im dunklen Schema
RECHNET = "background: #ffd54f; color: #1a1a1a; font-weight: bold; padding: 4px;"
DATEIEN = _t("Projekt (*.akufora)")
ALLE_DATEIEN = _t("Projekt (*.akufora *.raumakustik)")  # auch aus der Zeit vor der Umbenennung
OHNE_NAMEN = _t("Neues Projekt")
VERFAHREN = erklaerungen.VERFAHRENSNAMEN
# Mit 20.000 Strahlen streut T30 merklich, siehe docs/oberflaeche.md; Python braucht zu lange
# "Alle Verfahren": das Schnelle zuerst, damit frueh etwas zu sehen ist
ALLE_VERFAHREN = ("direktschall", "reflexionen", "energie_zeit_kurve", "wellen", "impulsantwort")
MIT_STRAHLEN = {"energie_zeit_kurve", "impulsantwort"}
NACHHALLZEITEN = {"t30", "t20", "edt"}  # Groessen mit dem Hinweis auf ungleichmaessigen Nachhall
GROSS_BYTES = 2e9  # ab so grossen Ergebnissen fragt das Programm nach
GESCHLOSSEN = {*MIT_STRAHLEN, "wellen"}  # Verfahren, die eine geschlossene Huelle brauchen
ANSICHTEN = {
    "schraeg": _t("Schräg"),
    "oben": _t("Von oben"),
    "vorne": _t("Von vorne"),
    "seite": _t("Von der Seite"),
}
KEGEL_HZ = (500, 1000, 2000, 4000, 8000)  # Terzen zur Auswahl fuer den Abstrahlkegel
# Direktschall nachfuehren: so lange darf ein Schritt das Fenster hoechstens aufhalten, und so lange
# ruht die Maus, bis nach der groben Vorschau das volle Raster an der Reihe ist
SCHRITT_S, RUHE_MS = 0.08, 150
BALKEN_PX = 60
TRENNER_PX = 6  # Breite der Grenze zwischen zwei Bereichen, wo das System sie zu schmal macht
MELDEPAUSE_S = 60  # so lange meldet sich derselbe unerwartete Fehler nur in der Statuszeile
AUFTEILUNG = 3  # erhoehen, wenn Bereiche des Fensters dazukommen oder wegfallen
ZEILEN_MAX = 12  # mehr Farbstufen stehen enger in der Legende
NAME, GRUPPE = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1
LAUTSPRECHER = {"quelle", "gruppe"}  # Arten im Zweig Lautsprecher, ohne Ordner
ZWEIGART = GRUPPE + 1  # Ueberschrift, die alle Objekte darunter meint


class Fenster(Baumodus, Publikumsmodus, QMainWindow):
    """ansicht: 3D-Ansicht mit `szene`, `aktualisiere` und `schliesse`; None ohne 3D."""

    GRUPPE = GRUPPE

    def __init__(self, projekt: Projekt | None = None, ansicht: QWidget | None = None):
        super().__init__()
        aufraeumen.nur_im_hauptfaden()
        self.projekt = projekt or Projekt(OHNE_NAMEN)  # der angezeigte Stand
        self.grund = self.projekt  # das Projekt der Datei, zu dem die Varianten gehoeren
        self.gegen: Projekt | None = None  # Stand, mit dem verglichen wird
        self.pfad: Path | None = None
        self.plattform = None  # Anmeldung an der Web-Plattform, siehe `hochladen`
        self._stand = 0  # zaehlt die Aenderungen
        self._gesichert = 0  # Stand der letzten Sicherung
        self._speichert = False
        self.sicherung = sicherung.Sicherung(self)
        self.sicherung.fehlgeschlagen.connect(self._sicherung_scheitert)
        self.sicherung.gesichert.connect(self._sicherung_gelingt)
        # Eigenes Feld: Andere Meldungen der Statuszeile sollen die Warnung nicht verdraengen
        self._sicherungswarnung = Beschriftung(
            _t("Automatische Sicherung nicht möglich, selbst speichern!")
        )
        self._faerbe_sicherungswarnung()
        self._dateistand: int | None = None  # der Projektdatei beim letzten Lesen oder Schreiben
        self._sicherungstakt = QTimer(self, interval=sicherung.ABSTAND_MS)
        self._sicherungstakt.timeout.connect(self.sichere)
        self.geaendert = False
        self._merkt_aufteilung = False
        self.flaechenwahl: Flaechenwahl | None = None  # offen, solange umgruppiert wird
        # Was gerade laeuft
        self.rechnung: Rechnung | Reportlauf | Anpassungslauf | Einflusslauf | Filmlauf | None = (
            None
        )
        # Art, Name und Objekt der letzten Kopie; gilt auch in anderen Varianten und Projekten
        self._kopie: tuple[str, str, object] | None = None
        self._warteschlange: list[tuple[Projekt, str, dict]] = []  # was danach zu rechnen ist
        self._gesamt, self._gesamtstart = 0, 0.0  # Zahl und Beginn der gemeinsam gestarteten
        self._misslungen: list[str] = []  # davon, mit Grund
        self._wachhalter = Wachhalter()
        self.bilder: Bilder | None = None
        self._kenngroessen: Kenngroessenfenster | None = None
        self._ergebnis: str | None = None  # angezeigtes
        self._tafelergebnis: str | None = None  # zuletzt angezeigtes an Hoerplaetzen
        self._ansicht = ansicht
        self._start = 0.0
        self._gedrueckt_s = -np.inf  # wann der Knopf die Rechnung gestartet hat
        self._bild: Karte | None = None  # die gezeigte Karte
        self._publikumshoehe: tuple[bool, float] | None = None  # in Ohrhoehe, Deckkraft
        self._dachlage: tuple[float | None, float] | None = None  # durchsichtig ab, Deckkraft
        self._laeufe: dict[str, nachfuehrung.Direktschalllauf] = {}  # fuellen die Karte nach
        self._je_platz_s = 0.0  # Rechenzeit des letzten Laufs
        # Projekt und Vergleichsstand in grobem Raster, solange `_laeufe` rechnen
        self._vorschau: tuple[Projekt, Projekt | None] | None = None
        self._lauftakt = QTimer(self, singleShot=True)
        self._lauftakt.timeout.connect(self._rechne_nach)
        self.auswahl: tuple[str, str] | None = None  # Art und Name, siehe `bearbeiten.FELDER`
        self.verlauf = bearbeiten.Verlauf()
        self._nullzug_m = np.zeros(2)  # so weit ist der Nullpunkt gerade mit der Maus gezogen
        self._verlaeufe: dict[int, bearbeiten.Verlauf] = {}
        self.sichtbarkeit: dict[str, float] = {}  # Deckkraft je Schicht, nur im Bild
        self._geprueft: list[tuple[Raum, list[str]]] = []
        # Art und Name -> Raum, Punkte und wie viele davon ausserhalb liegen
        self._lage: dict[tuple[str, str], tuple[Raum, np.ndarray, int]] = {}
        # Vor dem Menue: macOS legt damit schon das Fenster an und behielte sonst dessen Groesse
        self.resize(1360, 860)
        self.startseite = Startseite()
        self.startseite.gewaehlt.connect(self._beginne_mit)
        self.startseite.projekt_gewaehlt.connect(self._oeffne_zuletzt)
        self.startseite.zeige_zuletzt(merkliste.zuletzt())
        self._mitte = QStackedWidget()
        self._mitte.addWidget(self.startseite)
        self._mitte.addWidget(ansicht or Beschriftung(_t("Ohne 3D-Ansicht")))
        self.setCentralWidget(self._mitte)
        self._docks: dict[str, QDockWidget] = {}
        self._trennstil = verbreitere_trenner(self)
        self._baue_menue()
        self._baue_werkzeuge()
        self._baue_projektbaum()
        self._baue_eigenschaften()
        self._baue_rechnen()
        self._baue_ergebnis()
        self._baue_details()
        self._baue_grundriss()
        self._baue_publikumsmodus()
        self.eigenschaften.sichtbarkeit = self.sichtbarkeit
        self._zeige_publikumshoehe()
        self._zeige_dach()
        if ansicht is not None:
            ansicht.szene.sichtbarkeit = self.sichtbarkeit
            ansicht.gemessen.connect(self._zeige_messung)
            ansicht.angeklickt.connect(self._waehle_im_bild)
            ansicht.gezogen.connect(self._ziehe)
            ansicht.gerichtet.connect(self._richte)
            ansicht.gebaut.connect(self._ziehe_im_bau)
            ansicht.losgelassen.connect(self._losgelassen)
            ansicht.gezeigt.connect(self._zeige_wert)
        # Baum und Eigenschaften brauchen die Hoehe mehr als die Tabelle die Breite
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)
        self._zeige_bereiche(self.modus)
        self._teile_auf()
        self._grundaufteilung = self.saveState(AUFTEILUNG)
        # Erst spaeter angelegt, spraenge das Bild beim ersten Ziehen
        self.statusBar().addPermanentWidget(self._sicherungswarnung)
        self._sicherungswarnung.hide()
        self._takt = QTimer(self, interval=200)
        self._takt.timeout.connect(self._frage_ab)
        self._sicherungstakt.start()
        self.setze_projekt(self.projekt)

    # Aufbau

    def _faerbe_sicherungswarnung(self):
        farbe = warnfarbe(self.palette()).name()
        self._sicherungswarnung.setStyleSheet(f"color: {farbe}")

    def changeEvent(self, ereignis):
        super().changeEvent(ereignis)
        if ereignis.type() == QEvent.Type.PaletteChange and hasattr(self, "tafel"):
            self._faerbe_sicherungswarnung()  # das System wechselt zwischen hell und dunkel
            self._bebildere()
            self._zeige_rechenknopf()
            self.startseite.bebildere()
            self._fuelle_baum()

    def _teile_auf(self):
        docks = self._docks
        senkrecht = Qt.Orientation.Vertical
        self.resizeDocks([docks["Projekt"], docks["Eigenschaften"]], [400, 400], senkrecht)
        self.resizeDocks([docks["Rechnen"], docks["Karte"]], [240, 620], senkrecht)
        self.resizeDocks([docks["Detailauswertung"]], [320], senkrecht)
        docks["Detailauswertung"].raise_()

    def stelle_aufteilung_her(self):
        """Wie beim letzten Schliessen; ab jetzt merkt sich das Fenster seine Aufteilung."""
        self._merkt_aufteilung = True
        if gemerkt := merkliste.aufteilung():
            lage, bereiche = gemerkt
            self.restoreGeometry(lage)
            self.restoreState(bereiche, AUFTEILUNG)

    def _setze_aufteilung_zurueck(self):
        modus = self.modus
        self.restoreState(self._grundaufteilung, AUFTEILUNG)  # gilt fuers Rechnen
        self.modus, self._bereich_offen = "rechnen", {}
        self._zeige_bereiche(modus)
        self.modus = modus
        self._teile_auf()

    def _baue_menue(self):
        taste = QKeySequence.StandardKey
        self._menues: dict[str, QMenu] = {}
        self.zuletzt = QMenu(_t("&Zuletzt geöffnet"), self)
        self.zuletzt.aboutToShow.connect(self._fuelle_zuletzt)
        _, self.oeffnen, _, _, self.speichern, *rest = self._menue(
            _t("&Datei"),
            (_t("&Neu"), taste.New, self._neu),
            (_t("&Öffnen …"), taste.Open, self._oeffne),
            self.zuletzt,
            (_t("&Von der Web-Plattform öffnen …"), None, self._oeffne_web),
            (_t("&Beispielsaal laden"), None, self._lade_beispiel),
            (_t("&Speichern"), taste.Save, self._speichere),
            (_t("Speichern &unter …"), taste.SaveAs, self._speichere_unter),
            (_t("Kopie zum &Weitergeben …"), None, self._gib_weiter),
            (_t("Auf die Web-&Plattform hochladen …"), None, self._lade_hoch),
            None,
            (_t("Raummodell &importieren …"), None, self._importiere_modell),
            (_t("Saa&l bauen"), None, lambda: self.setze_modus("bauen")),
            (_t("&Grundriss aus DXF-Plan …"), None, self._waehle_plan),
            (_t("&Anlage aus EASE Focus importieren (XLD) …"), None, self._importiere_anlage),
            None,
            (_t("Eins&tellungen …"), "Ctrl+,", self._stelle_ein),
            None,
            (_t("B&eenden"), taste.Quit, self.close),
        )
        *_, modell, self.saal, self.grundriss_dxf, anlage, einstellen, _ = rest
        einstellen.setMenuRole(QAction.MenuRole.PreferencesRole)  # auf dem Mac im Programmmenue
        aktionen = self._menue(
            _t("&Bearbeiten"),
            (_t("&Rückgängig"), taste.Undo, self._zurueck),
            (_t("&Wiederholen"), taste.Redo, self._vor),
            None,
            (_t("A&usschneiden"), taste.Cut, self._schneide_aus),
            (_t("&Kopieren"), taste.Copy, self._kopiere),
            (_t("E&infügen"), taste.Paste, self._fuege_kopie_ein),
            (_t("&Verdoppeln"), "Ctrl+D", self._verdoppele),
            (_t("U&mbenennen"), "F2", self._beginne_umbenennen),
            (_t("&Löschen"), taste.Delete, self._loesche),
            None,
            (_t("&Flächen umgruppieren …"), None, self._gruppiere_um),
            None,
            (_t("&Nur diesen Lautsprecher einschalten (Solo)"), None, self._schalte_solo),
            (_t("&Alle Lautsprecher einschalten"), None, self._schalte_alle_an),
            (_t("&Delays vorschlagen …"), None, self._schlage_delays_vor),
            (_t("Ausrichtun&g vorschlagen …"), None, self._schlage_ausrichtung_vor),
            None,
            (_t("&Sprache und Störgeräusch …"), None, self._stelle_sprache_ein),
            (_t("&Temperatur und Feuchte …"), None, self._stelle_luft_ein),
            None,
            (_t("Gezeigtes &Ergebnis neu berechnen"), None, self._rechne_gezeigtes_neu),
            (_t("Veraltete Ergebnisse neu &berechnen"), "F5", self._rechne_veraltete_neu),
            (_t("Alle Ergebnisse neu berec&hnen"), None, self._rechne_alle_neu),
            (_t("&Offene Rechnungen starten"), None, self.rechne_offene),
        )
        self.zurueck, self.vor, *aktionen = aktionen
        self.ausschneiden, self.kopieren, self.einfuegen_kopie, *aktionen = aktionen
        self.verdoppeln, self.umbenennen, self.loeschen, *aktionen = aktionen
        self.umgruppieren, self.solo, self.alle_an, *aktionen = aktionen
        self.delays, self.ausrichten, _, self.luft, *_ = aktionen
        self.neu_gezeigtes, self.neu_veraltete, self.neu_alle, self.offene = aktionen[-4:]
        box, array, subs, ordner, platz, rechteck, flaeche, waagrecht, senkrecht = self._menue(
            _t("&Einfügen"),
            (_t("&Lautsprecher"), None, self._neue_quelle),
            (_t("Line-&Array …"), None, self._neues_array),
            (_t("S&ub-Array …"), None, self._neues_subarray),
            (_t("Neuer &Ordner für Lautsprecher …"), None, lambda: self._bearbeite_ordner(None)),
            (_t("&Hörplatz"), None, self._neuer_platz),
            (_t("&Publikumsfläche als Rechteck"), None, self._beginne_rechteck),
            (_t("Publikumsfläche auf ganzem &Boden …"), None, self._neue_flaeche),
            (_t("&Schnittebene, waagrecht"), None, lambda: self._neuer_schnitt(True)),
            (_t("Schnittebene, sen&krecht"), None, lambda: self._neuer_schnitt(False)),
        )
        self._einfuegemenue = self._menues[_t("&Einfügen")]
        self.neuer_ordner = ordner
        # Nur per Rechtsklick; im Fenster stehen sie unter Eigenschaften
        self.ordner_aendern = QAction(_t("Ordner bearbeiten …"), self)
        self.ordner_aendern.triggered.connect(
            lambda _=False: self._bearbeite_ordner(self.auswahl[1])
        )
        self.ordner_weg = QAction(_t("Ordner auflösen, Lautsprecher behalten"), self)
        self.ordner_weg.triggered.connect(lambda _=False: self._loese_ordner_auf())
        self._ordnermenue = QMenu(_t("In Ordner"), self)
        self.mittig = QAction(_t("Nullpunkt auf die Mittellinie"), self)
        self.mittig.triggered.connect(lambda _=False: self._lege_nullpunkt_mittig())
        self.materialwahl = QAction(_t("Material zuweisen …"), self)
        self.materialwahl.triggered.connect(lambda _=False: self._waehle_material(self.auswahl[1]))
        self.ausblenden = QAction(_t("Im Bild ausblenden"), self)
        self.ausblenden.triggered.connect(lambda _=False: self._blende_um())
        self.platzblick = QAction(_t("Blick von hier"), self)
        self.platzblick.triggered.connect(lambda _=False: self._blicke_vom_platz(self.auswahl[1]))
        self.anhoeren = QAction(_t("Hier anhören …"), self)
        self.anhoeren.triggered.connect(lambda _=False: self._hoere())
        # Titel im Projektbaum -> was ein Rechtsklick dort einfuegt
        self.einfuegen = {
            _t("Raum"): [self.saal, modell],
            _t("Lautsprecher"): [box, array, subs, anlage, ordner],
            _t("Hörplätze"): [platz],
            _t("Publikumsflächen"): [rechteck, flaeche],
            _t("Schnittebenen"): [waagrecht, senkrecht],
        }
        self._menue(
            _t("&Varianten"),
            (_t("&Neue Variante …"), "Ctrl+Shift+N", self._neue_variante),
            (_t("&Mit Ergebnissen kopieren …"), None, self._kopiere_variante),
            (_t("&Umbenennen …"), None, self._benenne_variante_um),
            (_t("&Löschen"), None, self._loesche_variante),
            None,
            (_t("An &gemessene Nachhallzeit anpassen …"), None, self._passe_an_messung_an),
            None,
            (_t("Karten neben&einander …"), None, self._zeige_vergleich),
            (_t("&Kennwerte als Tabelle (CSV) …"), None, self._exportiere_vergleich),
        )
        self._menue(
            _t("Daten&bank"),
            (_t("Lautsprecher und/oder Materialien aus &ZIP-Dateien importieren …"), None,
             lambda: importiere_zip(self) and self._zeige_projekt()),
            (_t("Lautsprecher und/oder Materialien aus &Ordner importieren …"), None,
             lambda: importiere_ordner(self) and self._zeige_projekt()),
            None,
            (_t("&Lautsprecher verwalten …"), None,
             lambda: self._zeige_datenbank(_t("Lautsprecher"))),
            (_t("&Materialien verwalten …"), None,
             lambda: self._zeige_datenbank(_t("Materialien"))),
        )  # fmt: skip
        self._menue(
            _t("Aus&gabe"),
            (_t("Am &Hörplatz anhören …"), "Ctrl+H", self._hoere),
            (_t("&Diagramme und Bilder …"), "Ctrl+B", self._zeige_bilder),
            (_t("Wellen&ausbreitung als Animation …"), None, self._zeige_film),
            (_t("&Einfluss geschätzter Materialwerte auf T30 …"), None, self._zeige_einfluss),
            (_t("&Report erstellen (PDF) …"), "Ctrl+R", self._erstelle_report),
            None,
            (_t("&Tabelle (CSV) …"), None, self._exportiere_csv),
            (_t("Impulsantworten als &WAV …"), None, self._exportiere_wav),
            (_t("Impulsantworten als &SOFA …"), None, self._exportiere_sofa),
            (_t("&3D-Modell (glTF) …"), None, self._exportiere_gltf),
        )
        self._ansichtsmenue = self.menuBar().addMenu(_t("&Ansicht"))
        self._blickaktionen = []
        for name, text in ANSICHTEN.items():
            aktion = QAction(text, self)
            aktion.triggered.connect(lambda _=False, n=name: self._blicke(n))
            self._ansichtsmenue.addAction(aktion)
            self._blickaktionen.append(aktion)
        self._ansichtsmenue.addSeparator()
        self.kegelmenue = self._ansichtsmenue.addMenu(_t("Abstrahl&kegel (−6 dB)"))
        self.kegel = QActionGroup(self)
        for f in (None, *KEGEL_HZ):
            aktion = QAction(_t("Aus") if f is None else f"{f} Hz", self, checkable=True)
            aktion.setChecked(f is None)
            aktion.triggered.connect(lambda _=False, f=f: self._zeige_kegel(f))
            self.kegel.addAction(aktion)
            self.kegelmenue.addAction(aktion)
        aktion = QAction(_t("&Alle Schichten zeigen"), self)
        aktion.triggered.connect(lambda _=False: self._zeige_alle_schichten())
        self._ansichtsmenue.addAction(aktion)
        self.messen = QAction(_t("Abstand &messen"), self, checkable=True, shortcut="Ctrl+M")
        self.messen.toggled.connect(self._messe)
        self._ansichtsmenue.addAction(self.messen)
        self.ohrhoehe = QAction(_t("Publikumsflächen in &Ohrhöhe"), self, checkable=True)
        self.ohrhoehe.setIconText(_t("Ohrhöhe"))  # so in der Werkzeugleiste
        self.ohrhoehe.setToolTip(
            _t("Zeigt Umriss und Karte der Publikumsflächen in Ohrhöhe statt auf dem Boden")
        )
        self.ohrhoehe.toggled.connect(self._stelle_publikumshoehe_um)
        self._ansichtsmenue.addAction(self.ohrhoehe)
        self.dach = QAction(_t("&Dach durchsichtig"), self, checkable=True)
        self.dach.setIconText(_t("Dach"))
        self.dach.setToolTip(klar(einstellungen.dachhilfe()))
        self.dach.toggled.connect(self._stelle_dach_um)
        self._ansichtsmenue.addAction(self.dach)
        self._ansichtsmenue.addSeparator()
        aktion = QAction(_t("Fensteraufteilung &zurücksetzen"), self)
        aktion.triggered.connect(lambda _=False: self._setze_aufteilung_zurueck())
        self._ansichtsmenue.addAction(aktion)
        *_, self.nachschlagen, _, _, _ = self._menue(
            _t("&Hilfe"),
            (_t("&Anleitung (im Browser)"), QKeySequence.StandardKey.HelpContents,
             lambda: _oeffne_adresse(hilfe.dokument("oberflaeche"))),
            (_t("&Kenngrößen und Verfahren erklärt"), "Shift+F1", self._zeige_kenngroessen),
            (_t("&Praxistest und Rückmeldebogen (im Browser)"), None,
             lambda: _oeffne_adresse(hilfe.dokument("praxistest"))),
            None,
            (_t("&Fehlerbericht zeigen"), None, self._zeige_fehlerbericht),
            (_t("&Über Akufora"), None, self._zeige_ueber),
        )  # fmt: skip

    def _menue(self, titel: str, *eintraege) -> list[QAction]:
        """Menue aus (Text, Tastenkuerzel, Ziel) oder Untermenues; None ergibt einen Trennstrich.

        Untermenues gehoeren hier hinein: Ueber ``QAction.menu()`` nachtraeglich geholt, war das
        Menue unter macOS einmal schon geloescht, und das Programm startete nicht.
        """
        menue, aktionen = self.menuBar().addMenu(titel), []
        self._menues[titel] = menue
        for eintrag in eintraege:
            if eintrag is None:
                menue.addSeparator()
                continue
            if isinstance(eintrag, QMenu):
                menue.addMenu(eintrag)
                continue
            text, kuerzel, ziel = eintrag
            aktion = QAction(text, self)
            if kuerzel is not None:
                aktion.setShortcut(QKeySequence(kuerzel))
            aktion.triggered.connect(lambda _=False, z=ziel: z())
            menue.addAction(aktion)
            aktionen.append(aktion)
        return aktionen

    def _dock(
        self, name: str, titel: str, inhalt: QWidget, seite: Qt.DockWidgetArea
    ) -> QDockWidget:
        """name: gilt in jeder Sprache, unter ihm merkt sich Qt die Aufteilung."""
        dock = QDockWidget(titel, self)
        dock.setObjectName(name)
        dock.setWidget(inhalt)
        self.addDockWidget(seite, dock)
        self._ansichtsmenue.addAction(dock.toggleViewAction())
        self._docks[name] = dock
        return dock

    def _baue_projektbaum(self):
        self.baum = QTreeWidget()
        self.baum.setHeaderHidden(True)
        self.baum.setAccessibleName(_t("Projekt"))
        self.baum.itemChanged.connect(self._schalte)
        self.baum.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.baum.customContextMenuRequested.connect(self._zeige_baummenue)
        self._zugeklappt: set[tuple[str, str]] = set()  # Ueberschrift und Ordner oder ""
        self.baum.itemCollapsed.connect(lambda e: self._zugeklappt.add(self._klappstelle(e)))
        self.baum.itemExpanded.connect(lambda e: self._zugeklappt.discard(self._klappstelle(e)))
        self.baum.itemSelectionChanged.connect(self._waehle_im_baum)
        self.baum.itemDoubleClicked.connect(self._bearbeite_im_baum)
        self._dock("Projekt", _t("Projekt"), self.baum, Qt.DockWidgetArea.LeftDockWidgetArea)

    def _baue_eigenschaften(self):
        self.eigenschaften = Eigenschaften()
        self.eigenschaften.setMinimumWidth(max(290, px(self.eigenschaften, 250)))
        self.eigenschaften.geaendert.connect(self._setze_objekt)
        self.eigenschaften.umbenannt.connect(self._benenne_um)
        self.eigenschaften.umgruppieren_gewuenscht.connect(self._gruppiere_um)
        self.eigenschaften.streugrad.connect(self._setze_streugrad)
        self.eigenschaften.material_gewuenscht.connect(self._waehle_material)
        self.eigenschaften.box_gewuenscht.connect(self._waehle_box)
        self.eigenschaften.box_import_gewuenscht.connect(self._importiere_box)
        self.eigenschaften.gehaeuse_gewuenscht.connect(self._aendere_gehaeuse)
        self.eigenschaften.ordner_gewuenscht.connect(self._bearbeite_ordner)
        self.eigenschaften.einschalten_gewuenscht.connect(
            lambda solo: self._schalte_solo() if solo else self._schalte_alle_an()
        )
        self.eigenschaften.besetzung_gewuenscht.connect(self._setze_besetzung)
        self._nachhalltext: tuple = (None, None, "")  # Raum und Luft, zu denen der Hinweis gehoert
        self._blank_bestaetigt: set[tuple[str, str]] = set()  # Projekt und Flaeche
        self.eigenschaften.filter_gewuenscht.connect(self._aendere_filter)
        self.eigenschaften.sichtbarkeit_gewuenscht.connect(self._setze_sichtbarkeit)
        self.eigenschaften.platzblick_gewuenscht.connect(self._blicke_vom_platz)
        self.eigenschaften.wand_gewuenscht.connect(self._waehle_wand)
        self.eigenschaften.raumfehler = self._raumfehler
        self.eigenschaften.dateistand = self._dateitext
        self.eigenschaften.staende = self.staende
        self.eigenschaften.bau_gewuenscht.connect(lambda: self.setze_modus("bauen"))
        self.eigenschaften.fehler.connect(self._lehne_ab)
        seite = Qt.DockWidgetArea.LeftDockWidgetArea
        self._eigenschaftendock = self._dock(
            "Eigenschaften", _t("Eigenschaften"), self.eigenschaften, seite
        )

    def _baue_rechnen(self):
        self.verfahren, self.ort, self.genauigkeit = Auswahl(), Auswahl(), Auswahl()
        self.raster = Auswahl()
        self.raster.setToolTip(
            _t(
                "Abstand der Plätze in der Karte. Halbes Raster heißt viermal so viele Plätze und "
                "entsprechend längere Rechnung.\nZwischenwerte: Fläche links anklicken, "
                "Eigenschaften"
            )
        )
        self.ort.currentIndexChanged.connect(self._fuelle_raster)
        self.raster.activated.connect(self._setze_raster)  # nur was der Nutzer waehlt
        for name, text in VERFAHREN.items():
            self.verfahren.addItem(text, name)
        self.verfahren.addItem(_t("Alle Verfahren"), "alle")
        self.verfahren.setCurrentIndex(self.verfahren.findData("energie_zeit_kurve"))
        for strahlen in erklaerungen.STRAHLEN.values():
            self.genauigkeit.addItem(erklaerungen.genauigkeitstext(strahlen), strahlen)
        self.genauigkeit.setCurrentIndex(1)
        self.verfahren.currentIndexChanged.connect(self._zeige_erklaerung)
        self._erklaerung = Textfeld()
        self.rechenstand = Auswahl()
        self.rechenstand.setToolTip(
            _t(
                "Welche Variante gerechnet wird; eine andere wird damit auch angezeigt.\nAlle "
                "Varianten: nacheinander, was schon gerechnet und aktuell ist, bleibt"
            )
        )
        self.rechenstand.currentIndexChanged.connect(self._waehle_rechenstand)
        self.knopf = QPushButton(_t("Rechnen"), icon=symbol("rechnen"))
        self.knopf.clicked.connect(self._rechne_oder_brich_ab)
        self._balken = QProgressBar(minimum=0, maximum=0, visible=False)
        inhalt = QWidget()
        self.offene_knopf = QPushButton(icon=symbol("rechnen"))
        self.offene_knopf.setToolTip(
            _t(
                "Rechnet nacheinander, was beim Weitergeben des Projekts wegblieb, mit denselben "
                "Einstellungen und in allen Varianten"
            )
        )
        self.offene_knopf.clicked.connect(self.rechne_offene)
        form = Formular(inhalt)
        form.addRow(self.offene_knopf)
        form.setRowVisible(self.offene_knopf, False)
        form.addRow(_t("Variante"), self.rechenstand)
        form.addRow(_t("Verfahren"), self.verfahren)
        form.addRow(self._erklaerung)
        form.addRow(_t("Orte"), self.ort)
        form.addRow(_t("Raster"), self.raster)
        form.addRow(_t("Genauigkeit"), self.genauigkeit)
        self._rechenform = form
        form.addRow(self.knopf)
        form.addRow(self._balken)
        self._stand_text = Beschriftung(wordWrap=True)
        form.addRow(self._stand_text)
        form.setRowVisible(self._stand_text, False)
        self._rechendock = self._dock(
            "Rechnen", _t("Rechnen"), inhalt, Qt.DockWidgetArea.RightDockWidgetArea
        )
        self._zeige_erklaerung()

    def _baue_ergebnis(self):
        self.groesse, self.band, self.bewertung = Auswahl(), Terzwahl(), Bewertungswahl()
        for auswahl in (self.groesse, self.band, self.band.bis, self.bewertung):
            auswahl.currentIndexChanged.connect(self._zeichne_bald)
        self._kartentakt = QTimer(self, singleShot=True, interval=KARTE_NACH_MS)
        self._kartentakt.timeout.connect(self._zeichne_karte)
        self.vergleich = Auswahl()
        self.vergleich.currentIndexChanged.connect(self._vergleiche)
        self.beschriftung, self._groessentext = Textfeld(), Textfeld()
        self._legende = QVBoxLayout()
        self._legende.setSpacing(2)
        inhalt = QWidget()
        form = Formular(inhalt)
        form.addRow(_t("Größe"), self.groesse)
        form.addRow(self._groessentext)
        form.addRow(_t("Terz"), self.band)
        form.addRow(_t("bis Terz"), self.band.bis)
        form.addRow(_t("Bewertung"), self.bewertung)
        form.addRow(_t("Differenz zu"), self.vergleich)
        self._kartenform = form
        self.farben = QPushButton(_t("Farben, Linien und Ziel …"))
        self.farben.clicked.connect(self._stelle_farben_ein)
        form.addRow(self.farben)
        self.sprachknopf = QPushButton(_t("Sprache und Störgeräusch …"))
        self.sprachknopf.clicked.connect(self._stelle_sprache_ein)
        form.addRow(self.sprachknopf)
        self.live = QCheckBox(_t("Bei Änderungen sofort neu rechnen"), checked=True)
        self.live.setToolTip(_t("Der Direktschall folgt der Anlage, auch beim Ziehen im Saal"))
        self.live.toggled.connect(self._zeige_projekt)
        form.addRow(self.live)
        form.addRow(self.beschriftung)
        form.addRow(self._legende)
        rahmen = QScrollArea(widgetResizable=True, frameShape=QScrollArea.Shape.NoFrame)
        rahmen.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rahmen.setMinimumWidth(inhalt.sizeHint().width())
        rahmen.setAccessibleName(_t("Karte"))
        rahmen.setWidget(inhalt)
        self._dock("Karte", _t("Karte"), rahmen, Qt.DockWidgetArea.RightDockWidgetArea)
        self.tafel = Tafel()
        self.tafel.setAccessibleName(_t("Kennwerte an den Hörplätzen"))
        self.tafel.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tafel.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tafel.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tafel.itemSelectionChanged.connect(self._waehle_in_tabelle)
        self.tafel.verticalHeader().hide()
        self.tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._dock("Hörplätze", _t("Hörplätze"), self.tafel, Qt.DockWidgetArea.BottomDockWidgetArea)

    def _baue_details(self):
        self.details = Detailauswertung(None if self._ansicht is None else Ballonansicht())
        self.details.wege_neu.connect(self._zeige_wege)
        dock = self._dock(
            "Detailauswertung", _t("Detailauswertung"), self.details,
            Qt.DockWidgetArea.BottomDockWidgetArea,
        )  # fmt: skip
        # Nebeneinander waeren Tabelle und Diagramm zu schmal
        self.setTabPosition(Qt.DockWidgetArea.BottomDockWidgetArea, QTabWidget.TabPosition.North)
        docks = self._docks
        self.tabifyDockWidget(docks["Hörplätze"], dock)
        dock.visibilityChanged.connect(self._oeffne_details)

    def _oeffne_details(self, offen: bool):
        """Auch beim Wechsel zwischen den Reitern; verdeckt wird nichts gezeichnet."""
        self.details.offen = offen
        if not offen:
            self.details.schliesse()
        elif not self.baut:
            self._fuehre_nach()
            self._zeige_details()

    def _zeige_wege(self, wege, gewaehlt, nummern):
        """Schallwege des Reflektogramms im 3D-Bild."""
        if self._ansicht is not None and (wege or self._mit_wegen):
            self._ansicht.szene.zeige_wege(wege, gewaehlt, nummern)
            self._ansicht.aktualisiere()
        self._mit_wegen = bool(wege)

    _mit_wegen = False
    #: Gewaehlte Ueberschrift im Baum: "quellen", "plaetze", "flaechen" oder leer
    #: `auswahl` ist dann None
    _alle = ""

    def _zeige_details(self):
        projekt = self.projekt
        if self._vorschau and (not self.auswahl or self.auswahl[0] in {"flaeche", "schnitt"}):
            projekt = self._vorschau[0]  # die Karte in grobem Raster, solange gerechnet wird
        groesse = self.groesse.currentData() or "pegel"
        gezeigt = (self._ergebnis, self._tafelergebnis)
        # Raum und Ergebnisse haben keine eigenen Diagramme
        alle = "" if self._alle in {bearbeiten.RAUM[0], ERGEBNISSE[0]} else self._alle
        auswahl = self.auswahl or (alle and (alle, ""))
        self.details.zeige(
            projekt, auswahl or None, gezeigt, groesse, self._band_hz(), self._bewertung()
        )

    # Projekt

    def setze_projekt(self, projekt: Projekt, pfad: str | Path | None = None):
        self.projekt, self.pfad = projekt, Path(pfad) if pfad else None
        self._dateistand = sicherung.dateistand(self.pfad)
        self.grund, self.gegen = projekt, None
        self.geaendert, self._ergebnis, self._tafelergebnis = False, None, None
        self.auswahl, self._alle, self.verlauf = None, "", bearbeiten.Verlauf()
        self.sichtbarkeit.clear()
        self.details.flaechenauswahl.setze(())
        self.details.kartenauswahl.setze(())
        self.details.platzauswahl.setze(())
        self.messen.setChecked(False)
        if self.baut:
            self._wechsle("rechnen")
        self._verlaeufe = {id(projekt): self.verlauf}
        self._zeige_projekt()
        self._blicke("schraeg")
        if projekt.ergebnisse:
            self.zeige_ergebnis(next(reversed(projekt.ergebnisse)))

    def lade(self, pfad: str | Path) -> bool:
        stand = sicherung.dateistand(pfad)  # vor dem Lesen, sonst entginge eine Aenderung dabei
        try:
            text = _t("Projekt wird geöffnet: {name}", name=Path(pfad).name)
            text += "\n" + self._groessenzeile(pfad)
            projekt = warte_mit_verlauf(self, text, lade_projekt, pfad)
        except Exception as fehler:  # eine beschaedigte Datei darf das Programm nicht beenden
            self._melde_datei(_t("Die Datei lässt sich nicht öffnen"), pfad, fehler)
            return False
        self.setze_projekt(projekt, pfad)
        if offen := self._zahl_offener():
            self._rechendock.show()
            self._rechendock.raise_()
            self.statusBar().showMessage(
                _t(
                    "{offen} Rechnungen stehen noch aus. Starten: rechts unter „Rechnen“",
                    offen=offen,
                )
                if offen > 1
                else _t("Eine Rechnung steht noch aus. Starten: rechts unter „Rechnen“")
            )
        self._dateistand = stand
        merkliste.merke(pfad)
        self.startseite.zeige_zuletzt(merkliste.zuletzt())
        return True

    def speichere(self, pfad: str | Path) -> bool:
        if self._fremd_geaendert(pfad):
            wahl = self._frage_ueberschreiben()
            if wahl == "unter":
                return self._speichere_unter()
            if wahl != "ueberschreiben":
                return False
        if self.grund.name == OHNE_NAMEN:
            self.grund.name = self._freier_name(Path(pfad).stem, self.grund)
        try:
            text = _t("Projekt wird gespeichert: {name}", name=Path(pfad).name)
            if any(p.ergebnisse for p in self.staende()):
                text += "\n" + self._speichertext()
            # Die Kopie haelt still, auch wenn inzwischen eine Rechnung fertig wird
            stand, self._speichert, kopie = self._stand, True, sicherung.kopie(self.grund)
            warte_mit_verlauf(self, text, kopie.speichere, pfad)
            self.grund.herkunft = kopie.herkunft
        except (OSError, ValueError) as fehler:
            self._melde_datei(_t("Die Datei lässt sich nicht speichern"), pfad, fehler)
            return False
        finally:
            self._speichert = False
        self.pfad = Path(pfad)
        if self._stand == stand:
            self.geaendert = False
        self._dateistand = sicherung.dateistand(pfad)
        merkliste.merke(pfad)
        self.startseite.zeige_zuletzt(merkliste.zuletzt())
        self._zeige_titel()
        self._fuelle_varianten()
        if self.auswahl is None:
            self._frische_kennwerte_auf()
        hinweis = _t(". Enthält importierte Daten") if self.grund.importierte_daten() else ""
        self.statusBar().showMessage(
            _t("Gespeichert: {pfad}{hinweis}", pfad=pfad, hinweis=hinweis), 10_000
        )
        return True

    def _speichertext(self) -> str:
        """Wie gross die Ergebnisse in der Datei werden; neue sind erst nach dem Packen genau."""
        alle = [p.groesse_in_datei(n) for p in self.staende() for n in p.ergebnisse]
        groesse = ergebnisgroessentext(sum(g for g, _ in alle), all(genau for _, genau in alle))
        return _t("Größe der Rechenergebnisse in der Datei: {groesse}", groesse=groesse)

    @staticmethod
    def _groessenzeile(pfad: str | Path) -> str:
        return _t(
            "Größe der Projektdatei: {groesse}", groesse=groessentext(Path(pfad).stat().st_size)
        )

    def _gib_weiter(self):
        """Schreibt eine Kopie; vorher steht da, wie gross sie wird und was sie enthaelt."""
        self.eigenschaften.uebernimm_eingabe()
        inhalt = self._frage_inhalt()
        if inhalt is None:
            return
        schreibe, umfang, ansicht = inhalt
        pfad = self._frage_ziel(
            _t("Kopie zum Weitergeben speichern"),
            _t("{name} - ohne Ergebnisse", name=self.grund.name)
            if umfang == "eingaben"
            else _t("{name} - Kopie", name=self.grund.name),
            ".akufora",
            DATEIEN,
        )
        if not self._ist_offene_datei(pfad):
            self._schreibe(pfad, schreibe, pfad, warte=warte_mit_verlauf)
        elif ansicht:
            self._melde(
                _t(
                    "Das ist die geöffnete Projektdatei. "
                    "Die 3D-Ansicht gibt es nur in einer Kopie. "
                    "Bitte einen anderen Namen wählen."
                )
            )
        elif umfang == "alles":
            self.speichere(pfad)  # keine Kopie, sondern die offene Datei
        else:
            self._melde(
                _t(
                    "Das ist die geöffnete Projektdatei. Was in der Kopie fehlt, wäre dort "
                    "verloren. Bitte einen anderen Namen wählen."
                )
            )

    def _lade_hoch(self):
        """Dieselbe Kopie wie beim Weitergeben, als neue Fassung auf die Web-Plattform."""
        from akufora.oberflaeche import hochladen  # Netzwerk erst laden, wenn es jemand braucht

        self.eigenschaften.uebernimm_eingabe()
        self.plattform, ziel, schreibe = hochladen.frage_ziel(
            self, self.plattform, self.grund.name, self._frage_webinhalt, self.grund.herkunft
        )
        if schreibe is None:
            return
        name = _dateinamen([self.grund.name])[0][:150] + ".akufora"
        try:
            projekt = hochladen.uebertrage(
                self, self.plattform, ziel, name, schreibe, self.grund.herkunft
            )
        except (OSError, ValueError, ImportError) as fehler:
            self._melde_datei(_t("Das Speichern ist fehlgeschlagen"), name, fehler)
            return
        if projekt is not None:
            self.grund.herkunft = schreibe.herkunft()  # Weiter geht es auf dieser Fassung
            hochladen.zeige_fertig(self, self.plattform.seite(projekt))

    def _frage_webinhalt(self, ziel: QWidget):
        """Wie `_frage_inhalt`, aber schreibe(pfad) und die Wahl im Webziel; None = Abbruch."""
        wahl = []
        inhalt = self._frage_inhalt(ziel, lambda: wahl.append(ziel.wahl()))
        return None if inhalt is None else (inhalt[0], wahl[0])

    def _frage_inhalt(
        self, ziel: QWidget | None = None, bestaetigt: Callable = lambda: None
    ) -> tuple[Callable, str, bool] | None:
        """Was in die Kopie kommt: schreibe(pfad), Umfang, mit 3D-Ansicht; None = Abbruch.

        Umfang: "alles", "werte" (ohne Rohdaten der Flaechen) oder "eingaben".
        ziel: Feld fuer das Ziel auf der Web-Plattform, siehe `dialoge.Weitergabe`.
        bestaetigt: laeuft nach dem Bestaetigen, solange es den Dialog und ziel noch gibt.
        """
        stand = sicherung.kopie(self.grund)
        ohne, daten = stand.ohne_ergebnisse(), self.grund.importierte_daten()
        knapp = stand
        # Reine Pegel sind klein, da gibt es nichts wegzulassen
        kuerzbar = any(
            e.mit_nachhall and e.mit_rohdaten and (e.flaeche or e.schnitt)
            for p in self.staende()
            for e in p.ergebnisse.values()
        )
        hat_ergebnisse = any(p.ergebnisse for p in self.staende())
        fertig, umfang, gewaehlt, karten, report = stand, "alles", None, [], False
        mit_raum = any(p.raum is not None for p in self.staende())
        if hat_ergebnisse or daten or mit_raum or ziel is not None:

            def bereite_vor():
                nonlocal knapp
                groesse = None
                if kuerzbar:
                    knapp = stand.ohne_rohdaten()
                    groesse = knapp.dateigroesse()
                return ohne.dateigroesse(), groesse, webansicht.moegliche_karten(stand)

            klein, mittel, karten = warte_auf(self, _t("Kopie wird vorbereitet"), bereite_vor)
            gross = klein + stand.ergebnisgroesse() if hat_ergebnisse else None
            namen = [p.name for p in self.staende()]
            titel = [k.titel + (f" ({namen[k.stand]})" if k.stand else "") for k in karten]
            dialog = Weitergabe(
                klein, gross, daten, self, titel if mit_raum else None, ziel, mittel,
                bool(webansicht.mit_report(stand)),
            )  # fmt: skip
            if not dialog.exec():
                return None
            if hat_ergebnisse and not dialog.mit_ergebnissen:
                fertig, umfang = ohne, "eingaben"
            elif not dialog.mit_rohdaten:
                fertig, umfang = knapp, "werte"
            gewaehlt, report = dialog.gewaehlte_karten(), dialog.mit_report
            bestaetigt()

        sprache = einstellungen.lies("ausgabesprache")

        def schreibe(pfad: Path, verlauf: Callable[[float], None] | None = None):
            beilagen = {}
            if gewaehlt is not None:
                pdf = berichte(stand, sprache) if report else {}
                beilagen = webansicht.erstelle(stand, [karten[i] for i in gewaehlt], pdf)
            fertig.speichere(pfad, beilagen, verlauf)

        schreibe.herkunft = lambda: fertig.herkunft
        return schreibe, umfang, gewaehlt is not None

    def _ist_offene_datei(self, pfad: Path | None) -> bool:
        if pfad is None or self.pfad is None:
            return False
        try:
            return pfad == self.pfad or os.path.samefile(pfad, self.pfad)
        except OSError:  # eine von beiden gibt es (noch) nicht
            return False

    def _fremd_geaendert(self, pfad: str | Path) -> bool:
        """Ob jemand anders die offene Projektdatei seit dem Lesen oder Speichern geaendert hat."""
        stand = sicherung.dateistand(pfad)
        return Path(pfad) == self.pfad and stand not in (None, self._dateistand)

    def _frage_ueberschreiben(self) -> str:
        """„unter“, „ueberschreiben“ oder leer bei Abbruch."""
        text = _t(
            "Die Projektdatei wurde inzwischen von anderer Seite "
            "geändert:\n{pfad}\n\n„Überschreiben“ verwirft diese fremden Änderungen endgültig. "
            "„Speichern unter …“ behält beide Fassungen.",
            pfad=self.pfad,
        )
        frage = Meldung(Meldung.Icon.Warning, PROGRAMM, text, parent=self)
        rolle = Meldung.ButtonRole
        unter = frage.addButton(_t("Speichern unter …"), rolle.AcceptRole)
        ueber = frage.addButton(_t("Überschreiben"), rolle.DestructiveRole)
        frage.setEscapeButton(frage.addButton(_t("Abbrechen"), rolle.RejectRole))
        frage.setDefaultButton(unter)
        frage.exec()
        return {unter: "unter", ueber: "ueberschreiben"}.get(frage.clickedButton(), "")

    def _neu(self):
        if self._darf_verwerfen():
            self.setze_projekt(Projekt(OHNE_NAMEN))

    def _oeffne(self):
        if self._darf_verwerfen():
            ordner = str(self.pfad.parent) if self.pfad else ""
            pfad, _ = QFileDialog.getOpenFileName(self, _t("Projekt öffnen"), ordner, ALLE_DATEIEN)
            if pfad:
                self.lade(pfad)

    def _oeffne_web(self):
        """Holt die neueste Fassung eines Projekts, zum Bearbeiten immer nur fuer eine Person."""
        from akufora.oberflaeche import hochladen

        if not self._darf_verwerfen():
            return
        self.plattform, projekte = hochladen.melde_an(self, self.plattform, auch_lesen=True)
        if projekte is None:
            return
        dialog = hochladen.Webauswahl(self.plattform, projekte, self)
        if not dialog.exec() or dialog.projekt is None:
            return
        ziel = self._frage_ziel(
            _t("Projekt auf diesem Rechner speichern"), dialog.projekt["name"], ".akufora", DATEIEN
        )
        if ziel is None:
            return
        if self._ist_offene_datei(ziel):
            self._melde(
                _t(
                    "Das ist die geöffnete Projektdatei, sie würde dabei überschrieben. "
                    "Bitte einen anderen Namen wählen."
                )
            )
            return
        holen = (self, self.plattform, dialog.projekt, dialog.bearbeiten, ziel)
        if hochladen.hole(*holen) and self.lade(ziel) and dialog.bearbeiten:
            self.statusBar().showMessage(
                _t("Das Projekt ist jetzt bei dir in Arbeit, bis du es wieder hochlädst"), 15_000
            )

    def _fuelle_zuletzt(self):
        self.zuletzt.clear()
        pfade = merkliste.zuletzt()
        for pfad in pfade:
            text = f"{pfad.stem}  –  {pfad.parent}".replace("&", "&&")
            self.zuletzt.addAction(text).triggered.connect(
                lambda _=False, p=pfad: self._oeffne_zuletzt(p)
            )
        if not pfade:
            self.zuletzt.addAction(_t("Noch keine Projekte")).setEnabled(False)
            return
        self.zuletzt.addSeparator()
        self.zuletzt.addAction(_t("&Liste leeren")).triggered.connect(
            lambda _=False: self._vergiss()
        )

    def _vergiss(self, pfad: Path | None = None):
        merkliste.vergiss(pfad)
        self.startseite.zeige_zuletzt(merkliste.zuletzt())

    def _oeffne_zuletzt(self, pfad: Path):
        if not pfad.is_file():
            self._vergiss(pfad)
            self._melde(
                _t(
                    "Die Datei gibt es nicht mehr, oder das Laufwerk fehlt:\n{pfad}\n\nDer Eintrag "
                    "wurde aus der Liste entfernt.",
                    pfad=pfad,
                )
            )
        elif self._darf_verwerfen():
            self.lade(pfad)

    def _lade_beispiel(self):
        if self._darf_verwerfen():
            try:
                self.setze_projekt(beispielprojekt())
            except ImportError as fehler:
                self._melde(fehlertext(fehler))

    def _speichere(self) -> bool:
        self.eigenschaften.uebernimm_eingabe()
        return self.speichere(self.pfad) if self.pfad else self._speichere_unter()

    def _speichere_unter(self) -> bool:
        self.eigenschaften.uebernimm_eingabe()
        vorschlag = str(self.pfad or _dateinamen([self.grund.name])[0] + ".akufora")
        pfad, _ = QFileDialog.getSaveFileName(self, _t("Projekt speichern"), vorschlag, DATEIEN)
        if not pfad:
            return False
        return self.speichere(pfad if Path(pfad).suffix else f"{pfad}.akufora")

    # Automatische Sicherung

    @property
    def geaendert(self) -> bool:
        """Ob es ungespeicherte Aenderungen gibt; False loescht auch deren Sicherung."""
        return self._geaendert

    @geaendert.setter
    def geaendert(self, wert: bool):
        self._geaendert = wert
        self._stand += 1
        if not wert:
            self.sicherung.loesche()
            self._sicherungswarnung.hide()

    def sichere(self):
        """Sichert, was seit der letzten Sicherung geaendert wurde."""
        if (
            self.geaendert
            and not self._speichert
            and self._gesichert != self._stand
            and self.sicherung.sichere(self.grund, self.pfad, self._dateistand)
        ):
            self._gesichert = self._stand

    def _sicherung_scheitert(self, grund: str):
        self._gesichert = 0  # beim naechsten Takt noch einmal
        if self.geaendert:  # sonst inzwischen gespeichert
            self._sicherungswarnung.setToolTip(klar(grund))
            self._sicherungswarnung.show()
            self.statusBar().showMessage(
                _t("Automatische Sicherung nicht möglich: {grund}", grund=grund)
            )

    def _sicherung_gelingt(self):
        self._sicherungswarnung.hide()
        if self.auswahl is None:  # jetzt stehen die Groessen in der Datei fest
            self._frische_kennwerte_auf()

    def biete_sicherungen_an(self):
        """Beim Start: Sicherungen nach einem Absturz, bis eine wiederhergestellt ist."""
        funde = sicherung.finde()
        while funde:
            fund = funde.pop(0)
            frage = Meldung(Meldung.Icon.Question, PROGRAMM, _sicherungstext(fund), parent=self)
            rolle = Meldung.ButtonRole
            ja = frage.addButton(_t("Wiederherstellen"), rolle.AcceptRole)
            nein = frage.addButton(_t("Sicherung löschen"), rolle.DestructiveRole)
            spaeter = frage.addButton(_t("Später"), rolle.RejectRole)
            frage.setDefaultButton(ja)
            frage.setEscapeButton(spaeter)
            frage.exec()
            if frage.clickedButton() is ja and self.stelle_her(fund):
                break
            if frage.clickedButton() is nein:
                fund.verwirf()
            else:
                fund.gib_frei()
        for fund in funde:  # bietet der naechste Start an
            fund.gib_frei()

    def stelle_her(self, fund: sicherung.Fund) -> bool:
        try:
            text = _t("Sicherung wird geöffnet: {name}", name=fund.name)
            text += "\n" + self._groessenzeile(fund.datei)
            projekt = warte_mit_verlauf(self, text, lade_projekt, fund.datei)
        except Exception as fehler:
            self._melde_datei(_t("Die Sicherung lässt sich nicht lesen"), fund.datei, fehler)
            return False
        self.setze_projekt(projekt, None if fund.original_neuer else fund.pfad)
        if self.pfad:
            self._dateistand = fund.dateistand
        self.sicherung.uebernimm(fund)
        self.geaendert = True
        self._gesichert = self._stand
        self._zeige_titel()
        self.statusBar().showMessage(_t("Wiederhergestellt, aber noch nicht gespeichert"))
        return True

    def _darf_verwerfen(self) -> bool:
        """Fragt nach laufender Rechnung und ungespeicherten Aenderungen."""
        self.eigenschaften.uebernimm_eingabe()
        knopf = Meldung.StandardButton
        if self.rechnung is not None:
            wahl = Meldung.question(self, PROGRAMM, _t("Die laufende Rechnung abbrechen?"))
            if wahl != knopf.Yes:
                return False
            self.brich_ab()
        if not self.geaendert:
            return True
        wahl = Meldung.question(
            self, PROGRAMM, _t("Änderungen an „{name}“ speichern?", name=self.grund.name),
            knopf.Save | knopf.Discard | knopf.Cancel,
        )  # fmt: skip
        return self._speichere() if wahl == knopf.Save else wahl == knopf.Discard

    def closeEvent(self, ereignis):
        if not self._darf_verwerfen():
            ereignis.ignore()
            return
        self._lauftakt.stop()
        self._sicherungstakt.stop()
        self.sicherung.loesche()
        if self.baut:  # die gemerkte Aufteilung gilt fuers Rechnen
            self._wechsle("rechnen")
        if self._merkt_aufteilung:
            merkliste.merke_aufteilung(
                self.saveGeometry().data(), self.saveState(AUFTEILUNG).data()
            )
        if self.flaechenwahl is not None:
            self.flaechenwahl.close()
        if self.bilder is not None:
            self.bilder.close()
        if self._ansicht is not None:
            self._ansicht.schliesse()
            self.details.ballon.schliesse()
        super().closeEvent(ereignis)

    # Anzeige des Projekts

    def _zeige_titel(self):
        stern = "*" if self.geaendert else ""
        stand = "" if self.projekt is self.grund else f" – {self.projekt.name}"
        self.setWindowTitle(f"{self.grund.name}{stern}{stand} – {PROGRAMM}")

    def _beginne_mit(self, schritt: str):
        {
            "beispiel": self._lade_beispiel, "modell": self._importiere_modell,
            "saal": lambda: self.setze_modus("bauen"), "projekt": self._oeffne,
        }[schritt]()  # fmt: skip

    def _ist_leer(self) -> bool:
        p = self.projekt
        inhalt = (p.quellen, p.gruppen, p.punkte_m, p.publikum, p.schnitte, p.ergebnisse)
        return p.raum is None and not any(inhalt) and len(self.staende()) == 1

    def _zeige_projekt(self):
        self._beende_wahl()
        if self.baut and self.projekt.saalplan is None:  # Rueckgaengig, andere Variante, Import
            self._wechsle("rechnen")
        self.saal.setText(_t("Saa&l ändern") if self.projekt.saalplan else _t("Saa&l bauen"))
        if self.flaechenwahl is not None:  # nach Rueckgaengig, anderer Variante oder neuem Raum
            self.flaechenwahl.setze_raum(self.projekt.raum)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # unlesbar: Dann steht ein Symbol im Bild
            self.grund.hole_gehaeuse()
        self._mitte.setCurrentIndex(0 if self._ist_leer() else 1)
        if self.auswahl and self.auswahl[1] not in self._namen(self.auswahl[0]):
            self.auswahl = None
        self.zurueck.setEnabled(self.verlauf.kann_zurueck)
        self.vor.setEnabled(self.verlauf.kann_vor)
        self._fuehre_nach()
        self._zeige_titel()
        self._fuelle_varianten()
        self._fuelle_orte()
        self._fuelle_baum()
        self._zeige_erklaerung()
        self._fuelle_tabelle()
        self._zeige_auswahl()
        self._frische_bilder_auf()

    def _zeige_auswahl(self):
        rechnet = not self.baut
        art = self.auswahl[0] if self.auswahl else None
        self.solo.setEnabled(art in {"quelle", "gruppe", "ordner"})
        self.solo.setText(
            _t("&Nur diesen Ordner einschalten (Solo)")
            if art == "ordner"
            else _t("&Nur diesen Lautsprecher einschalten (Solo)")
        )
        self.alle_an.setEnabled(rechnet and bool(self.projekt.stumm))
        orte = rechnet and bool(self.projekt.publikum or self.projekt.punkte_m)
        klingende = vorschlagdialog.klingende(self.projekt)
        self.delays.setEnabled(orte and len(klingende) > 1)
        self.ausrichten.setEnabled(orte and any(n in self.projekt.quellen for n in klingende))
        self.umgruppieren.setEnabled(rechnet and self.projekt.raum is not None)
        self.luft.setEnabled(rechnet)
        self.teilmenue.setEnabled(self.baut)
        for titel, aktionen in self.einfuegen.items():
            for aktion in aktionen if titel != _t("Raum") else ():
                aktion.setEnabled(rechnet)
        self.neuer_ordner.setEnabled(rechnet and bool(self.projekt.quellen or self.projekt.gruppen))
        self._schalte_bearbeiten()
        self._markiere_in_tabelle()
        self.eigenschaften.zeige(self.projekt, self._gegenstand(), self.gegen)
        if self.baut:
            self._zeige_bauplatz()
            return
        if self._ansicht is not None:
            szene = self._ansicht.szene
            szene.bau = None
            szene.auswahl = self.auswahl
            szene.im_ordner = frozenset(self._gemeinte())
            szene.zeige(self.projekt)
            if szene.ohne_kegel:
                self.statusBar().showMessage(
                    _t(
                        "Kein Kegel bei {kegel_hz} Hz, nicht ringsum 6 dB leiser als vorne: ",
                        kegel_hz=szene.kegel_hz,
                    )
                    + ", ".join(szene.ohne_kegel),
                    10_000,
                )
        self._zeichne_karte()

    def _gegenstand(self) -> tuple[str, str] | None:
        """Was die Eigenschaften zeigen: das gewaehlte Objekt, der Raum oder Ergebnisse."""
        if self.auswahl or self.baut:
            return self.auswahl
        if self._alle in {bearbeiten.RAUM[0], ERGEBNISSE[0]}:
            return self._alle, ""
        if self._alle or self._markierte_offene() is not None:
            return None
        return ("ergebnis", self._ergebnis) if self._ergebnis in self.projekt.ergebnisse else None

    def _frische_kennwerte_auf(self):
        """Nach neuen Werten ohne Aenderung am Projekt."""
        was = self._gegenstand()
        if was and was[0] in {"flaeche", "ergebnis", ERGEBNISSE[0]}:
            self.eigenschaften.zeige(self.projekt, was, self.gegen)

    def _namen(self, art: str):
        if art == "schicht":
            return bearbeiten.schichten(self.projekt.raum)
        if art == "ordner":
            return self.projekt.lautsprecherordner()
        if art == "nullpunkt":
            return {} if self.projekt.raum is None else {bearbeiten.NULLPUNKT[1]: None}
        if art in {"saal", "teil"}:
            plan = self.projekt.saalplan if self.baut else None
            if art == "saal":
                return {_t("Saal"): plan} if plan else {}
            return {t.name: t for t in plan.teile} if plan else {}
        return getattr(self.projekt, bearbeiten.FELDER[art])

    def _dateitext(self) -> str:
        """Groesse der Projektdatei, wie sie jetzt auf der Platte liegt."""
        try:
            groesse = groessentext(self.pfad.stat().st_size) if self.pfad else ""
        except OSError:  # geloescht oder Laufwerk weg
            groesse = ""
        if not groesse:
            return _t("noch nicht gespeichert")
        if self.geaendert:
            return _t("{groesse} beim letzten Speichern", groesse=groesse)
        return groesse

    def _raumfehler(self, raum: Raum | None) -> list[str]:
        """Fehler der Huelle; die Pruefung laeuft je Raum nur einmal."""
        if raum is None:
            return []
        for geprueft, fehler in self._geprueft:
            if geprueft is raum:
                return fehler
        fehler = [kerntext(t) for t in raum.pruefe()]
        self._geprueft = [*self._geprueft[-7:], (raum, fehler)]
        return fehler

    def _nachhallhinweis(self) -> str:
        """Ob der Nachhall ungleichmaessig sein wird, schon vor dem Rechnen; sonst leer."""
        raum = self.projekt.raum
        if raum is None or self._raumfehler(raum):
            return ""
        raum, luft = self.projekt.rechenraum, self.projekt.luft
        if self._nachhalltext[0] is not raum or self._nachhalltext[1] != luft:
            hinweis = nachhallhinweis(raum, luft)
            self._nachhalltext = raum, luft, hinweis.text if hinweis else ""
        return self._nachhalltext[2]

    def _zum_nachhall(self, projekt: Projekt) -> str:
        """Dasselbe zum gezeigten Ergebnis, mit dem Vergleich zu Eyring."""
        e = projekt.ergebnisse[self._ergebnis]
        if e.auswertung is None or self.gegen is not None or self._raumfehler(projekt.raum):
            return ""
        hinweise = projekt.nachhallhinweis(self._ergebnis), projekt.aktueller_materialeinfluss()
        return "".join(f"\n\n{h.text}" for h in hinweise if h is not None)

    def _ausserhalb(self, p: Projekt) -> dict[tuple[str, str], str]:
        """Art und Name von allem, was nicht ganz im Raum liegt, mit einer Beschreibung.

        Leer ohne geschlossene Huelle: Dann steht nicht fest, was innen ist.
        """
        if p.raum is None or self._raumfehler(p.raum):
            return {}
        punkte = {("quelle", n): [q.position_m] for n, q in p.quellen.items()}
        for n in p.gruppen:
            punkte["gruppe", n] = [q.position_m for q in p._elemente(n).values()]
        punkte |= {("platz", n): [ort] for n, ort in p.punkte_m.items()}
        punkte |= {("flaeche", n): f.punkte_m for n, f in p.publikum.items()}
        aussen = {}
        for (art, name), orte in punkte.items():
            orte = np.asarray(orte, dtype=float)
            raum, geprueft, zahl = self._lage.get((art, name), (None, None, 0))
            if raum is not p.raum or not np.array_equal(geprueft, orte):
                zahl = bearbeiten.zahl_ausserhalb(p.raum, orte)
                self._lage[art, name] = p.raum, orte, zahl
            if zahl:
                was = {"flaeche": _t("Plätzen"), "gruppe": _t("Boxen")}.get(art)
                aussen[art, name] = (
                    _t(
                        "{name} ({zahl} von {orte} {was})",
                        name=name,
                        zahl=zahl,
                        orte=len(orte),
                        was=was,
                    )
                    if was
                    else name
                )
        return aussen

    def _fehlt(self) -> list[str]:
        """Was dem Projekt zum Rechnen mit dem gewaehlten Verfahren fehlt."""
        p, fehlt = self.projekt, []
        if p.raum is None and self.verfahren.currentData() != "direktschall":
            fehlt.append(_t("ein Raum (Menü Datei)"))
        if not p.quellen and not p.gruppen:
            fehlt.append(_t("ein Lautsprecher (Menü Einfügen)"))
        elif not p.aktive_quellen():
            fehlt.append(_t("ein Lautsprecher, der nicht stumm ist (Häkchen links)"))
        if self.ort.count() == 0:
            fehlt.append(_t("ein Hörplatz oder eine Publikumsfläche (Menü Einfügen)"))
        return fehlt

    def _fuelle_orte(self):
        p, vorher = self.projekt, self.ort.currentText()
        self.ort.clear()
        if p.punkte_m:
            self.ort.addItem(_t("Hörplätze"), {})
        if len(p.publikum) > 1:
            self.ort.addItem(_t("Alle Publikumsflächen"), {"alle_flaechen": True})
        for art, namen in (("flaeche", p.publikum), ("schnitt", p.schnitte)):
            for name in namen:
                self.ort.addItem(name, {art: name})
        if self.ort.count() > 1 and (p.punkte_m or p.schnitte):
            self.ort.addItem(
                _t("Alle Orte"), {"alle_orte": True}
            )  # Hoerplaetze, Flaechen, Schnitte
        self.ort.setCurrentIndex(max(self.ort.findText(vorher), 0))
        self._fuelle_raster()

    def _rasterorte(self) -> dict[str, list[str]]:
        """Feld des Projekts und Namen der Flaechen, fuer die das gewaehlte Raster gilt."""
        orte = self.ort.currentData() or {}
        if "alle_orte" in orte:
            return {
                "publikum": list(self.projekt.publikum),
                "schnitte": list(self.projekt.schnitte),
            }
        if "alle_flaechen" in orte:
            return {"publikum": list(self.projekt.publikum)}
        felder = {"flaeche": "publikum", "schnitt": "schnitte"}
        return {felder[art]: [name] for art, name in orte.items()}

    def _fuelle_raster(self, *_):
        """Die Stufen mit der Zahl der Plaetze; gewaehlt ist, was bei der Flaeche steht."""
        p, orte, jetzt = self.projekt, self._rasterorte(), []
        for feld, namen in orte.items():
            for name in namen:
                ort = getattr(p, feld)[name]
                try:
                    punkte = ort.punkte_m if feld == "publikum" else ort.raster(p.raum).punkte_m
                    jetzt.append((ort.raster_m, len(punkte)))
                except (ValueError, AttributeError):  # Schnittebene ausserhalb oder ohne Raum
                    jetzt.append((ort.raster_m, None))
        weiten = {weite for weite, _ in jetzt}
        zahlen = None if any(n is None for _, n in jetzt) else jetzt
        self.raster.clear()
        for stufe in RASTER_M:
            # Genau nur fuers jetzige Raster, sonst hochgerechnet: Zaehlen dauerte beim Ziehen
            genau, text = weiten == {stufe}, f"{zahlentext(f'{stufe:g}')} m"
            if zahlen:
                anzahl = round(sum(n * (alt / stufe) ** 2 for alt, n in zahlen))
                text += _t(
                    " ({genau}{anzahl} Plätze)",
                    genau="" if genau else _t("rund "),
                    anzahl=_anzahl(anzahl, genau),
                )
            self.raster.addItem(text, stufe)
        weite = next(iter(weiten)) if len(weiten) == 1 else None
        if weiten and weite not in RASTER_M:
            wie = f"{zahlentext(f'{weite:g}')} m" if weite else _t("je Fläche verschieden")
            self.raster.insertItem(0, _t("wie eingestellt: {wie}", wie=wie), None)
        self.raster.setCurrentIndex(max(self.raster.findData(weite), 0))
        self._rechenform.setRowVisible(self.raster, bool(jetzt))

    def _setze_raster(self, nr: int):
        weite, orte = self.raster.itemData(nr), self._rasterorte()
        flaechen = [(feld, name) for feld, namen in orte.items() for name in namen]
        if weite is None or all(
            getattr(self.projekt, feld)[name].raster_m == weite for feld, name in flaechen
        ):
            return
        with self._aenderung(("raster", *flaechen)):
            for feld, name in flaechen:
                alle = getattr(self.projekt, feld)
                try:
                    alle[name] = replace(alle[name], raster_m=weite)
                except ValueError as fehler:
                    raise ValueError(_t("„{name}“: {grund}", name=name, grund=fehler)) from None

    def _gewaehlter_eintrag(self) -> tuple[QTreeWidgetItem | None, tuple]:
        """Der markierte Eintrag und woran er nach dem Neuaufbau zu erkennen ist."""
        eintrag = next(iter(self.baum.selectedItems()), None)
        merkmale = (GRUPPE, NAME, ZWEIGART)
        return eintrag, tuple(eintrag.data(0, m) for m in merkmale) if eintrag else ()

    def _stelle_baum_hin(self, rollstand: int, vorher: tuple, war_sichtbar: bool):
        """Nach dem Neuaufbau wieder dieselbe Stelle, sonst spraenge der Baum bei jeder Eingabe.

        Nur wenn anderes gewaehlt ist oder die Auswahl eben noch zu sehen war, rollt er so weit,
        dass sie zu sehen ist.
        """
        self.baum.doItemsLayout()  # sonst kennt der Rollbalken die neue Laenge noch nicht
        self.baum.verticalScrollBar().setValue(rollstand)
        eintrag, jetzt = self._gewaehlter_eintrag()
        if eintrag is not None and (war_sichtbar or jetzt != vorher):
            quer = self.baum.horizontalScrollBar().value()
            self.baum.scrollToItem(eintrag)
            self.baum.horizontalScrollBar().setValue(quer)

    def _fuelle_baum(self):
        p = self.projekt
        rollstand = self.baum.verticalScrollBar().value()
        eintrag, vorher = self._gewaehlter_eintrag()
        war_sichtbar = eintrag is not None and self.baum.viewport().rect().intersects(
            self.baum.visualItemRect(eintrag)
        )
        self.baum.blockSignals(True)
        self.baum.clear()
        zweig = self._zweig(_t("Raum"))
        if self.baut:
            self._fuelle_bauteile(zweig)
        if p.raum is not None:
            fehler = self._raumfehler(p.raum)
            texte = [
                _t(
                    "{flaechen} Flächen, Hülle {fehler}",
                    flaechen=len(p.raum.flaechen),
                    fehler=_t("offen") if fehler else _t("geschlossen"),
                )
            ]
            if not fehler:
                texte.append(f"{zahlentext(f'{p.raum.volumen_m3:,.0f}')} m³")
                raum = p.rechenraum  # mit Stuehlen und Publikum
                if (t := bearbeiten.sabine_s(raum)) is not None:
                    texte.append(_t("Nachhall nach Sabine: {wert} s", wert=zahlentext(f"{t:.1f}")))
                if (t := bearbeiten.eyring_s(raum)) is not None:
                    texte.append(_t("Nachhall nach Eyring: {wert} s", wert=zahlentext(f"{t:.1f}")))
            grad, feuchte = p.luft.temperatur_c, p.luft.feuchte_prozent
            texte.append(
                _t(
                    "Luft: {grad} °C, {feuchte:.0f} % Feuchte",
                    grad=zahlentext(f"{grad:.1f}"),
                    feuchte=feuchte,
                )
            )
            for text in texte:
                hinweis = erklaerungen.hinweis("sabine") if text.startswith(_t("Nachhall")) else ""
                hinweis = "\n".join(fehler) or hinweis
                if text.startswith(_t("Luft:")):
                    hinweis = _t("Ändern: Doppelklick oder Rechtsklick")
                eintrag = QTreeWidgetItem(zweig, [text])
                eintrag.setToolTip(0, klar(hinweis))
                if text.startswith(_t("Luft:")):
                    eintrag.setIcon(0, symbol("luft"))
            eintrag = self._eintrag(zweig, bearbeiten.NULLPUNKT[1], "nullpunkt")
            wo = bearbeiten.nullpunkttext(-bearbeiten.nullpunktbezug_m(p))
            eintrag.setText(0, _t("Nullpunkt: {wo}", wo=wo))
            eintrag.setIcon(0, symbol("nullpunkt"))
        zweig = self._zweig(_t("Materialien"))
        for name, schicht in bearbeiten.schichten(p.raum).items():
            eintrag = self._eintrag(zweig, name, "schicht")
            if not schicht.zugewiesen:
                eintrag.setText(0, _t("{name} (nicht zugewiesen)", name=name))
                eintrag.setIcon(0, symbol("warnung"))
                eintrag.setForeground(0, warnfarbe(self.palette()))
            if self.sichtbarkeit.get(name) == 0:
                eintrag.setText(0, _t("{wert} (ausgeblendet)", wert=eintrag.text(0)))
        zweig = self._zweig(_t("Lautsprecher"))
        if p.quellen or p.gruppen:
            self._kreuze_an(zweig, [*p.quellen, *p.gruppen])
        ordner, inhalte = {}, p.lautsprecherordner()
        for name, nr in p.lautsprechernummern().items():
            ast = zweig
            if (wo := p.ordner.get(name)) is not None:
                if wo not in ordner:
                    ordner[wo] = self._eintrag(zweig, wo, "ordner")
                    ordner[wo].setIcon(0, symbol("oeffnen"))
                    self._kreuze_an(ordner[wo], inhalte[wo])
                ast = ordner[wo]
            eintrag = self._eintrag(ast, name, "quelle" if name in p.quellen else "gruppe")
            eintrag.setIcon(0, zweig.icon(0))
            eintrag.setText(0, f"{nr} · {name}")
            self._kreuze_an(eintrag, [name])
            if name in p.gruppen:
                array = isinstance(p.gruppen[name], LineArray)
                eintrag.setIcon(0, symbol("line-array" if array else "sub-array"))
        for titel, namen, art in (
            (_t("Hörplätze"), p.punkte_m, "platz"), (_t("Publikumsflächen"), p.publikum, "flaeche"),
            (_t("Schnittebenen"), p.schnitte, "schnitt"),
        ):  # fmt: skip
            zweig = self._zweig(titel)
            for name in namen:
                eintrag = self._eintrag(zweig, name, art)
                if art == "platz":
                    nr = kennung(p.platznummern()[name], platz=True)
                    eintrag.setText(0, f"{nr} · {name}")
                if art == "schnitt" and p.schnitte[name].von_m is not None:
                    eintrag.setIcon(0, symbol("schnitt-senkrecht"))
        for art, name in self._ausserhalb(p):
            eintrag = self._suche_eintrag(art, name)
            eintrag.setText(0, _t("{name} (außerhalb des Raums)", name=eintrag.text(0)))
            eintrag.setIcon(0, symbol("warnung"))
            eintrag.setForeground(0, warnfarbe(self.palette()))
        zweig = self._zweig(_t("Ergebnisse"))
        for name in p.ergebnisse:
            eintrag = self._eintrag(zweig, name, "ergebnis")
            groesse = ergebnisgroessentext(*p.groesse_in_datei(name))
            dauer = p.ergebnisse[name].rechenzeit_s
            hinweis = groesse + ("" if dauer is None else ", " + rechenzeittext(dauer))
            if not p.ist_aktuell(name):
                eintrag.setText(0, _t("{name} (veraltet)", name=name))
                eintrag.setIcon(0, symbol("neu-berechnen"))
                hinweis += "\n" + _t("Neu berechnen: Rechtsklick oder F5")
            eintrag.setToolTip(0, klar(hinweis))
            if name == self._ergebnis and self.auswahl is None and not self._alle:
                self.baum.setCurrentItem(eintrag)
        for name in p.noch_zu_rechnen():
            eintrag = self._eintrag(zweig, name, "offen")
            eintrag.setText(0, _t("{name} (noch zu rechnen)", name=name))
            eintrag.setIcon(0, symbol("rechnen"))
            eintrag.setForeground(0, nebenfarbe(self.palette()))
            hinweis = _t("Starten: Rechtsklick oder rechts unter „Rechnen“")
            if strahlen := p.offen[name].get("strahlen"):
                hinweis = _t("{strahlen} Strahlen", strahlen=_anzahl(strahlen)) + "\n" + hinweis
            eintrag.setToolTip(0, klar(hinweis))
        for eintrag in self._eintraege():
            if eintrag.parent() is None:
                if self._alle and self.auswahl is None and eintrag.data(0, ZWEIGART) == self._alle:
                    self.baum.setCurrentItem(eintrag)
                continue
            hinweis = eintrag.toolTip(0)  # lange Texte schneidet der Baum ab
            eintrag.setToolTip(0, klar("\n".join(filter(None, (eintrag.text(0), hinweis)))))
        if self.baut:
            self._graue_aus()
        self.baum.expandAll()
        for eintrag in self._eintraege():  # was gewaehlt ist, bleibt zu sehen
            gewaehlt = self.baum.currentItem()
            while gewaehlt is not None and gewaehlt is not eintrag:
                gewaehlt = gewaehlt.parent()
            offen = gewaehlt is not None and eintrag is not self.baum.currentItem()
            if self._klappstelle(eintrag) in self._zugeklappt and not offen:
                self.baum.collapseItem(eintrag)
        self._stelle_baum_hin(rollstand, vorher, war_sichtbar)
        self.baum.blockSignals(False)
        self._schalte_neurechnen()

    def _veraltete(self) -> list[str]:
        return [name for name in self.projekt.ergebnisse if not self.projekt.ist_aktuell(name)]

    def _schalte_neurechnen(self):
        frei, da = self.rechnung is None and not self.baut, self.projekt.ergebnisse
        self.neu_gezeigtes.setEnabled(frei and self._ergebnis in da)
        self.neu_veraltete.setEnabled(frei and bool(self._veraltete()))
        self.neu_alle.setEnabled(frei and bool(da))
        offen = self._zahl_offener()
        self.offene.setEnabled(frei and offen > 0)
        self.offene_knopf.setText(_t("Offene Rechnungen starten ({offen})", offen=offen))
        self.offene_knopf.setEnabled(frei)
        self._rechenform.setRowVisible(self.offene_knopf, offen > 0)

    def _zahl_offener(self) -> int:
        return sum(len(p.noch_zu_rechnen()) for p in self.staende())

    def _markierte_offene(self) -> str | None:
        """Name der offenen Rechnung, die im Baum markiert ist."""
        for eintrag in self.baum.selectedItems():
            if eintrag.data(0, GRUPPE) == "offen":
                return eintrag.data(0, NAME)
        return None

    def _baummenue(self, eintrag: QTreeWidgetItem | None) -> list[list[QAction]]:
        """Was ein Rechtsklick auf diesen Eintrag anbietet, in Gruppen mit Trennstrich."""
        if eintrag is None:
            return []
        if self.baut:
            return self._bauplatzmenue(eintrag)
        zweig = self._zweig_von(eintrag)
        titel, ist_zweig = zweig.text(0), zweig is eintrag
        if titel == _t("Ergebnisse"):
            self._schalte_neurechnen()
            self._schalte_bearbeiten()
            if eintrag.data(0, GRUPPE) == "offen":
                return [[self.offene], [self.loeschen]]
            neu = [self.neu_gezeigtes, self.neu_veraltete, self.neu_alle]
            if self._zahl_offener():
                neu.append(self.offene)
            return [neu[1:]] if ist_zweig else [neu, [self.loeschen]]
        if ist_zweig:
            return self._zweigmenue(titel)
        if titel == _t("Raum"):
            text = eintrag.text(0)
            if eintrag.data(0, GRUPPE) == "nullpunkt":
                self._schalte_bearbeiten()
                return [[self.mittig]]
            if text.startswith(_t("Luft:")):
                return [[self.luft]]
            if text.startswith(_t("Nachhall")):
                return [[self.nachschlagen]]
            return [[self.umgruppieren], self.einfuegen[_t("Raum")]]
        self._schalte_bearbeiten()
        if titel == _t("Materialien"):
            aus = self.sichtbarkeit.get(eintrag.data(0, NAME)) == 0
            self.ausblenden.setText(_t("Im Bild einblenden") if aus else _t("Im Bild ausblenden"))
            self.ausblenden.setIcon(symbol("blick" if aus else "ausblenden"))
            return [[self.materialwahl, self.umbenennen, self.ausblenden], [self.umgruppieren]]
        if eintrag.data(0, GRUPPE) == "ordner":
            return [[self.ordner_aendern, self.umbenennen, self.ordner_weg],
                    [self.solo, self.alle_an]]  # fmt: skip
        gruppen = [
            [self.ausschneiden, self.kopieren, self.einfuegen_kopie, self.verdoppeln],
            [self.umbenennen, self.loeschen],
        ]
        if titel == _t("Lautsprecher"):
            self._fuelle_ordnermenue(eintrag.data(0, NAME))
            gruppen.append([self.solo, self.alle_an])
            gruppen.append([self._ordnermenue.menuAction()])
            gruppen.append([self.delays, self.ausrichten])
        if titel == _t("Hörplätze"):
            gruppen.append([self.platzblick, self.anhoeren])
        return gruppen

    def _zweigmenue(self, titel: str) -> list[list[QAction]]:
        """Fuer eine Ueberschrift: was sich dort einfuegen laesst, und was alles darunter meint."""
        gruppen = [self.einfuegen[titel]] if titel in self.einfuegen else []
        if titel == _t("Raum"):
            gruppen.append([self.umgruppieren, self.luft])
        elif titel == _t("Materialien") and self.projekt.raum is not None:
            gruppen.append([self.umgruppieren])
        elif titel == _t("Lautsprecher"):
            gruppen.append([self.alle_an])
            gruppen.append([self.delays, self.ausrichten])
        if self._kopie and self._zweig_der_art(self._kopie[0]) == titel:
            gruppen.insert(1, [self.einfuegen_kopie])
        return gruppen

    @staticmethod
    def _zweig_der_art(art: str) -> str:
        return {
            "quelle": _t("Lautsprecher"), "gruppe": _t("Lautsprecher"), "platz": _t("Hörplätze"),
            "flaeche": _t("Publikumsflächen"), "schnitt": _t("Schnittebenen"),
        }.get(art, "")  # fmt: skip

    def _zeige_baummenue(self, ort):
        eintrag = self.baum.itemAt(ort)
        if gruppen := self._baummenue(eintrag):
            menue = QMenu(self.baum)
            menue.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            for nr, aktionen in enumerate(gruppen):
                if nr:
                    menue.addSeparator()
                menue.addActions(aktionen)
            menue.popup(self.baum.viewport().mapToGlobal(ort))

    def _bearbeite_im_baum(self, eintrag: QTreeWidgetItem, _spalte: int = 0):
        """Doppelklick auf die Luft oeffnet ihre Werte."""
        if self.baut:
            return
        if eintrag.parent() is not None and eintrag.text(0).startswith(_t("Luft:")):
            self._stelle_luft_ein()

    def _eintraege(self) -> list[QTreeWidgetItem]:
        """Alles im Baum von oben nach unten, auch Ueberschriften und was in Ordnern liegt."""

        def mit_kindern(eintrag):
            kinder = (eintrag.child(i) for i in range(eintrag.childCount()))
            return [eintrag, *(e for kind in kinder for e in mit_kindern(kind))]

        oben = (self.baum.topLevelItem(i) for i in range(self.baum.topLevelItemCount()))
        return [e for zweig in oben for e in mit_kindern(zweig)]

    def _suche_eintrag(self, art: str, name: str) -> QTreeWidgetItem:
        alle = self._eintraege()
        return next(e for e in alle if (e.data(0, GRUPPE), e.data(0, NAME)) == (art, name))

    @staticmethod
    def _zweig_von(eintrag: QTreeWidgetItem) -> QTreeWidgetItem:
        """Die Ueberschrift, unter der er steht, auch wenn ein Ordner dazwischen liegt."""
        while eintrag.parent() is not None:
            eintrag = eintrag.parent()
        return eintrag

    def _klappstelle(self, eintrag: QTreeWidgetItem) -> tuple[str, str]:
        return self._zweig_von(eintrag).text(0), eintrag.data(0, NAME) or ""

    def _gemeinte(self) -> list[str]:
        """Lautsprecher des gewaehlten Ordners."""
        art, name = self.auswahl or ("", "")
        return self.projekt.lautsprecherordner().get(name, []) if art == "ordner" else []

    def _bearbeite_ordner(self, name: str | None):
        """Fragt nach Namen und Inhalt; ohne Namen entsteht ein neuer Ordner."""
        p = self.projekt
        gewaehlt = [self.auswahl[1]] if self.auswahl and self.auswahl[0] in LAUTSPRECHER else []
        dialog = Ordnerangaben(
            _t("Neuer Ordner") if name is None else _t("Ordner bearbeiten"),
            bearbeiten.neuer_name(_t("Ordner"), p.lautsprecherordner()) if name is None else name,
            {n: f"{nr} · {n}" for n, nr in p.lautsprechernummern().items()},
            gewaehlt if name is None else p.lautsprecherordner()[name],
            self,
        )
        if dialog.exec():
            with self._aenderung():
                bearbeiten.setze_ordner(p, name, dialog.name.text(), dialog.namen())
                self.auswahl, self._alle = ("ordner", dialog.name.text().strip()), ""

    def _lege_in_ordner(self, name: str, ordner: str | None):
        with self._aenderung():
            rest = {n: o for n, o in self.projekt.ordner.items() if n != name}
            self.projekt.ordner = rest if ordner is None else {**rest, name: ordner}

    def _loese_ordner_auf(self):
        ordner = self.auswahl[1]
        with self._aenderung():
            p = self.projekt
            p.ordner = {n: o for n, o in p.ordner.items() if o != ordner}

    def _fuelle_ordnermenue(self, name: str):
        """Untermenue "In Ordner" zu einem Lautsprecher."""
        menue, jetzt = self._ordnermenue, self.projekt.ordner.get(name)
        menue.clear()
        for ordner in self.projekt.lautsprecherordner():
            aktion = menue.addAction(_menuetext(ordner))
            aktion.setCheckable(True)
            aktion.setChecked(ordner == jetzt)
            aktion.triggered.connect(lambda _=False, o=ordner: self._lege_in_ordner(name, o))
        if jetzt is not None:
            heraus = menue.addAction(_t("Aus dem Ordner nehmen"))
            heraus.triggered.connect(lambda _=False: self._lege_in_ordner(name, None))
        menue.addSeparator()
        menue.addAction(self.neuer_ordner)

    def _zweig(self, titel: str) -> QTreeWidgetItem:
        zweig = QTreeWidgetItem(self.baum, [titel])
        zweig.setFlags(Qt.ItemFlag.ItemIsEnabled)
        zweig.setIcon(0, symbol(ZWEIGE[titel]))
        alle = {
            _t("Raum"): bearbeiten.RAUM[0], _t("Lautsprecher"): "quellen",
            _t("Hörplätze"): "plaetze", _t("Publikumsflächen"): "flaechen",
            _t("Ergebnisse"): ERGEBNISSE[0],
        }.get(titel)  # fmt: skip
        if alle and not self.baut:
            zweig.setFlags(zweig.flags() | Qt.ItemFlag.ItemIsSelectable)
            zweig.setData(0, ZWEIGART, alle)
        return zweig

    def _eintrag(self, zweig: QTreeWidgetItem, name: str, gruppe: str) -> QTreeWidgetItem:
        eintrag = QTreeWidgetItem(zweig, [name])
        eintrag.setData(0, NAME, name)
        eintrag.setData(0, GRUPPE, gruppe)
        eintrag.setIcon(0, zweig.icon(0))
        if self.auswahl == (gruppe, name):
            self.baum.setCurrentItem(eintrag)
        return eintrag

    def _kreuze_an(self, eintrag: QTreeWidgetItem, namen: list[str]):
        """Kaestchen fuer diese Lautsprecher zusammen; sind nur manche an, ist es halb gefuellt."""
        aus = self.projekt.stumm.intersection(namen)
        an = Qt.CheckState.PartiallyChecked if aus else Qt.CheckState.Checked
        eintrag.setFlags(eintrag.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        eintrag.setCheckState(0, Qt.CheckState.Unchecked if len(aus) == len(namen) else an)

    def _schalte(self, eintrag: QTreeWidgetItem, _spalte: int):
        p, name = self.projekt, eintrag.data(0, NAME)
        if eintrag.data(0, GRUPPE) in LAUTSPRECHER:
            namen = {name}
        elif eintrag.data(0, GRUPPE) == "ordner":
            namen = set(p.lautsprecherordner()[name])
        elif eintrag.data(0, ZWEIGART) == "quellen":  # die Ueberschrift steht fuer alle
            namen = {*p.quellen, *p.gruppen}
        else:
            return
        an = eintrag.checkState(0) == Qt.CheckState.Checked
        self.verlauf.merke(p)
        if an:  # auch einzelne Elemente, die `solo` ausgeschaltet hat
            namen |= {e for g in p.gruppen if g in namen for e in p._elemente(g)}
        p.stumm = p.stumm - namen if an else p.stumm | namen
        self.geaendert = True
        # Erst nach dem Ereignis: Der Baum entsteht neu, auch der Eintrag, der es ausgeloest hat
        QTimer.singleShot(0, self._zeige_projekt)

    def _schalte_solo(self):
        namen = self._gemeinte()
        if self.auswahl and self.auswahl[0] in LAUTSPRECHER:
            namen = [self.auswahl[1]]
        if namen:
            with self._aenderung():
                self.projekt.solo(*namen)

    def _schalte_alle_an(self):
        with self._aenderung():
            self.projekt.schalte_stumm()

    def _schlage_delays_vor(self):
        self._uebernimm(vorschlagdialog.Delays(self.projekt, self))

    def _schlage_ausrichtung_vor(self):
        self._uebernimm(vorschlagdialog.Ausrichtung(self.projekt, self))

    def _uebernimm(self, dialog):
        """Alle Vorschlaege auf einmal, damit ein Rueckgaengig genuegt."""
        if dialog.exec() and dialog.neue:
            with self._aenderung():
                for name, objekt in dialog.neue.items():
                    ziel = self.projekt.quellen
                    if name in self.projekt.gruppen:
                        ziel = self.projekt.gruppen
                    ziel[name] = objekt

    def _waehle_im_baum(self):
        self._beende_wahl()
        for eintrag in self.baum.selectedItems():
            art, name = eintrag.data(0, GRUPPE), eintrag.data(0, NAME)
            self._alle = eintrag.data(0, ZWEIGART) or ""
            if art is None and eintrag.parent() and not self.baut:
                self._alle = eintrag.parent().data(0, ZWEIGART) or ""  # Zeile unter Raum
            if self._alle:
                self.auswahl = None
                self._zeige_auswahl()
            elif art == "offen":  # hat noch nichts zu zeigen
                self.auswahl = None
                self._zeige_auswahl()
            elif art == "ergebnis":
                self.auswahl = None
                self._zeige_auswahl()
                self.zeige_ergebnis(name)
                self._frische_kennwerte_auf()
            elif art is not None:
                self.auswahl = (art, name)
                self._zeige_auswahl()

    def _waehle_im_bild(self, art: str, name: str):
        self.waehle(art, name) if art else self.waehle()

    def waehle(self, art: str | None = None, name: str = ""):
        """Waehlt ein Objekt im Baum, im Bild und in den Eigenschaften; ohne Angabe keines."""
        self._beende_wahl()
        self.auswahl, self._alle = (art, name) if art else None, ""
        self._fuelle_baum()
        self._zeige_auswahl()

    def _blicke(self, ansicht: str):
        if self._ansicht is not None:
            self._ansicht.szene.blicke(ansicht)
            self._zeige_auswahl()

    def _blicke_vom_platz(self, name: str):
        if self._ansicht is not None:
            self._ansicht.szene.blicke_vom_platz(self.projekt, name)
            self._zeige_auswahl()
            self.statusBar().showMessage(
                _t("Blick von „{name}“. Zurück über Ansicht, etwa Schräg", name=name), 10_000
            )

    def _setze_sichtbarkeit(self, schicht: str, deckkraft: float):
        self.sichtbarkeit[schicht] = deckkraft
        self._zeige_sichtbarkeit()

    def _zeige_alle_schichten(self):
        self.sichtbarkeit.clear()
        self._zeige_sichtbarkeit()

    def _zeige_sichtbarkeit(self):
        if self._ansicht is not None:
            self._ansicht.szene.zeichne_waende()
        self._fuelle_baum()
        self._zeige_auswahl()

    def _messe(self, an: bool):
        """Schaltet das Messen ein oder aus."""
        if an:
            self._beende_wahl()
        if an and self.flaechenwahl is not None:
            self.flaechenwahl.close()  # Klicks koennen nur eines bedeuten
        if self._ansicht is not None:
            self._ansicht.misst = an
            self._ansicht.szene.beende_messung()
            self._ansicht.aktualisiere()
        if an:
            self.statusBar().showMessage(_t("Messen: zwei Punkte im Saal anklicken"))
        else:
            self.statusBar().clearMessage()

    def _zeige_messung(self, getroffen: bool):
        if (strecke := self._ansicht.szene.strecke_m) is None:
            text = _t("zweiten Punkt anklicken") if getroffen else _t("dort ist nichts zum Messen")
        elif getroffen:
            weiten = (np.linalg.norm(strecke), np.hypot(*strecke[:2]), abs(strecke[2]))
            weit, waagrecht, hoch = (f"{zahlentext(f'{w:.2f}')} m" for w in weiten)
            text = _t(
                "Abstand {weit}, waagrecht {waagrecht}, Höhenunterschied {hoch}",
                weit=weit,
                waagrecht=waagrecht,
                hoch=hoch,
            )
        else:
            return
        self.statusBar().showMessage(_t("Messen: {text}", text=text))
        self._ansicht.aktualisiere()

    def _zeige_kegel(self, band_hz: float | None):
        """Abstrahlkegel des gewaehlten Lautsprechers, ohne Auswahl aller; None schaltet aus."""
        if self._ansicht is not None:
            self._ansicht.szene.kegel_hz = band_hz
            self._zeige_auswahl()

    # Varianten

    def staende(self) -> list[Projekt]:
        """Das Projekt der Datei und seine Varianten."""
        return [self.grund, *self.grund.varianten]

    def _freier_name(self, name: str, fuer: Projekt | None = None) -> str:
        """Der Name, mit Nummer, wenn ihn schon ein anderer Stand hat."""
        andere = {p.name for p in self.staende() if p is not fuer}
        return bearbeiten.neuer_name(name, andere) if name in andere else name

    def _fuelle_varianten(self):
        staende, alle = self.staende(), self._rechnet_alle()
        for feld in (self.variante, self.vergleich, self.rechenstand):
            feld.blockSignals(True)
            feld.clear()
        self.variante.addItems([p.name for p in staende])
        self.variante.setCurrentIndex([p is self.projekt for p in staende].index(True))
        self.vergleich.addItem("–", None)
        for nr, p in enumerate(staende):
            if p is not self.projekt:
                self.vergleich.addItem(p.name, nr)
                if p is self.gegen:
                    self.vergleich.setCurrentIndex(self.vergleich.count() - 1)
        mehrere = len(staende) > 1
        for nr, p in enumerate(staende):
            self.rechenstand.addItem(p.name, nr)
        if mehrere:
            self.rechenstand.addItem(_t("Alle Varianten"), "alle")
        self.rechenstand.setCurrentIndex(
            len(staende) if alle and mehrere else self.variante.currentIndex()
        )
        for feld in (self.variante, self.vergleich, self.rechenstand):
            feld.blockSignals(False)
        for teil in self.variantenteile:
            teil.setVisible(mehrere)
        liste = self.variante.view()  # lange Namen ganz zeigen, auch wenn das Feld schmal ist
        liste.setMinimumWidth(liste.sizeHintForColumn(0) + 2 * liste.verticalScrollBar().width())
        self._rechenform.setRowVisible(self.rechenstand, mehrere)
        self._kartenform.setRowVisible(self.vergleich, mehrere)

    def _rechnet_alle(self) -> bool:
        return self.rechenstand.currentData() == "alle"

    def _waehle_rechenstand(self, _nr: int = 0):
        """Orte und Raster gelten je Stand: Wer einen anderen rechnen will, sieht ihn deshalb."""
        if (nr := self.rechenstand.currentData()) is not None and not self._rechnet_alle():
            self.waehle_variante(self.staende()[nr])

    def waehle_variante(self, projekt: Projekt):
        """Zeigt einen anderen Stand; Blick, Auswahl, Groesse und Terz bleiben."""
        if projekt is self.projekt:
            return
        if self.gegen is projekt:
            self.gegen = self.projekt  # derselbe Vergleich, anders herum
        self.verlauf.schliesse_schritt()
        self.projekt = projekt
        self.verlauf = self._verlauf_von(projekt)
        if self._ergebnis is None and projekt.ergebnisse:
            self._ergebnis = next(reversed(projekt.ergebnisse))
        self._zeige_projekt()
        if self._ergebnis in projekt.ergebnisse:
            self.zeige_ergebnis(self._ergebnis)

    def _verlauf_von(self, projekt: Projekt) -> bearbeiten.Verlauf:
        """Rueckgaengig gibt es je Stand, der Nullpunkt gilt fuer alle."""
        neu = bearbeiten.Verlauf(self.verlauf.weg_m)
        return self._verlaeufe.setdefault(id(projekt), neu)

    def _vergleiche(self):
        nr = self.vergleich.currentData()
        self.gegen = None if nr is None else self.staende()[nr]
        self._fuehre_nach()
        self._zeichne_karte()
        self._fuelle_tabelle()
        self._frische_kennwerte_auf()

    def _neue_variante(self):
        name = self._frage_name(
            _t("Neue Variante"), bearbeiten.neuer_name(_t("Variante"), self._belegt())
        )
        if name is not None:
            self.lege_variante_an(name)

    def lege_variante_an(self, name: str):
        """Kopie des angezeigten Stands ohne Ergebnisse; danach ist sie zu sehen."""
        self._nimm_variante_auf(self.projekt.variante(name))

    def _kopiere_variante(self):
        """Der angezeigte Stand samt Ergebnissen, etwa um ihn vor einer Aenderung festzuhalten."""
        vorschlag = self._freier_name(_t("{name}, Kopie", name=self.projekt.name))
        if (name := self._frage_name(_t("Mit Ergebnissen kopieren"), vorschlag)) is not None:
            p = self.projekt
            self._nimm_variante_auf(
                p.variante(
                    name, ergebnisse=dict(p.ergebnisse), offen=dict(p.offen),
                    materialeinfluss=p.materialeinfluss,
                )
            )  # fmt: skip

    def _nimm_variante_auf(self, neu: Projekt):
        vorher = self.projekt
        self.grund.varianten.append(neu)
        self.geaendert = True
        self.waehle_variante(neu)
        self.gegen = vorher
        self._zeige_projekt()

    def _passe_an_messung_an(self):
        """Sucht Materialien, mit denen die Rechnung eine gemessene Nachhallzeit trifft."""
        if self.rechnung is not None:
            self._melde(_t("Bitte warten, bis die laufende Rechnung fertig ist."))
            return
        self.eigenschaften.uebernimm_eingabe()
        p = self.projekt
        ohne_box = _t(
            "Für die Anpassung braucht es einen Lautsprecher dort, wo bei der Messung die "
            "Schallquelle stand."
        )
        if fehlt := self._fehlt_zum_rechnen(p, bool(p.quellen or p.gruppen), ohne_box):
            self._melde(fehlt)
            return
        dialog = Messung(p, self)
        if not dialog.exec():
            return
        if dialog.messwerte() != p.nachhall_gemessen_s:
            p.nachhall_gemessen_s, self.geaendert = dialog.messwerte(), True
            self._zeige_titel()
        angaben = {**dialog.angaben(), "radius_m": empfangsradius_m(p)}
        self.rechnung = Anpassungslauf(p, dialog.messwerte(), **angaben)
        self._beginne_lauf()

    def _zeige_einfluss(self):
        """Rechnet, wie stark geschaetzte Materialwerte T30 aendern; Fertiges zeigt er gleich."""
        if self.rechnung is not None:
            self._melde(_t("Bitte warten, bis die laufende Rechnung fertig ist."))
            return
        self.eigenschaften.uebernimm_eingabe()
        p = self.projekt
        ohne_box = _t("Alle Lautsprecher sind stumm, oder es gibt keine.")
        if fehlt := self._fehlt_zum_rechnen(p, bool(p.aktive_quellen()), ohne_box):
            self._melde(fehlt)
        elif (fertig := p.aktueller_materialeinfluss()) is not None:
            Einfluss(fertig, self).exec()
        else:
            self.rechnung = Einflusslauf(p, radius_m=empfangsradius_m(p))
            self._beginne_lauf()

    def _zeige_film(self):
        """Fragt nach der Ebene und rechnet, wie sich ein Impuls darin ausbreitet."""
        if self.rechnung is not None:
            self._melde(_t("Bitte warten, bis die laufende Rechnung fertig ist."))
            return
        self.eigenschaften.uebernimm_eingabe()
        p = self.projekt
        fehlt = self._huelle_fehlt(p)
        if not fehlt and not p.aktive_quellen():
            fehlt = _t("Alle Lautsprecher sind stumm, oder es gibt keine.")
        if fehlt:
            self._melde(fehlt)
            return
        wahl = Filmwahl(p, self)
        if wahl.exec():
            self.rechnung = Filmlauf(p, **wahl.angaben())
            self._beginne_lauf()

    def _zeige_fertigen_einfluss(self, einfluss: Materialeinfluss):
        QApplication.alert(self)
        self.geaendert = True
        self._zeige_projekt()
        Einfluss(einfluss, self).exec()

    def _fehlt_zum_rechnen(self, p: Projekt, mit_box: bool, ohne_box: str) -> str:
        """Was fuer eine Rechnung mit Strahlen an den Hoerplaetzen fehlt; sonst leer."""
        if fehlt := self._huelle_fehlt(p):
            return fehlt
        if not p.punkte_m:
            return _t("Es gibt keine Hörplätze.")
        if not mit_box:
            return ohne_box
        try:
            empfangsradius_m(p)
        except ValueError as fehler:
            return fehlertext(fehler)
        return ""

    def _huelle_fehlt(self, p: Projekt) -> str:
        if p.raum is None:
            return _t("Diese Rechnung braucht einen Raum.")
        if fehler := self._raumfehler(p.raum):
            return _t("Dieses Verfahren braucht eine geschlossene Raumhülle:\n\n") + _kurz(fehler)
        return ""

    def _zeige_anpassung(self, lauf: Anpassungslauf, stand: Kalibrierung):
        QApplication.alert(self)
        vorschlag = _t("{name}, angepasst", name=lauf.projekt.name)
        if vorschlag in self._belegt():
            vorschlag = bearbeiten.neuer_name(vorschlag, self._belegt())
        dialog = Anpassung(lauf.projekt, stand, vorschlag, self)
        if not dialog.exec():
            return
        name = dialog.name.text().strip() or vorschlag
        if name in self._belegt():
            name = bearbeiten.neuer_name(name, self._belegt())
        self._nimm_variante_auf(lauf.projekt.mit_kalibrierung(name, stand))

    def _belegt(self) -> set[str]:
        return {p.name for p in self.staende()}

    def _frage_name(self, titel: str, vorschlag: str, frei: str | None = None) -> str | None:
        """Ein Name, den noch kein Stand hat, ausser er heisst frei; None bei Abbruch."""
        name, ok = QInputDialog.getText(self, titel, _t("Name:"), text=vorschlag)
        name = name.strip()
        if not ok or not name:
            return None
        if name in self._belegt() - {frei}:
            self._melde(_t("„{name}“ gibt es schon.", name=name))
            return None
        return name

    def _benenne_variante_um(self):
        name = self._frage_name(_t("Umbenennen"), self.projekt.name, self.projekt.name)
        if name is not None and name != self.projekt.name:
            with self._aenderung():
                self.projekt.name = name

    def _loesche_variante(self):
        p = self.projekt
        if p is self.grund:
            self._melde(
                _t(
                    "„{name}“ ist die Grundlage des Projekts und lässt sich nicht löschen. Wähle "
                    "zuerst oben in der Leiste die Variante, die weg soll.",
                    name=p.name,
                )
                if len(self.staende()) > 1
                else _t("Das Projekt hat noch keine Varianten.")
            )
            return
        if self.rechnung is not None:
            self._melde(_t("Bitte warten, bis die laufende Rechnung fertig ist."))
            return
        frage = _t(
            "Die Variante „{name}“ mit ihren Ergebnissen löschen? Das lässt sich nicht "
            "rückgängig machen.",
            name=p.name,
        )
        if Meldung.question(self, PROGRAMM, frage) != Meldung.StandardButton.Yes:
            return
        self.waehle_variante(self.grund)
        self.gegen = None if self.gegen is p else self.gegen
        self.grund.varianten = [v for v in self.grund.varianten if v is not p]
        self._verlaeufe.pop(id(p), None)
        self.geaendert = True
        self._zeige_projekt()

    def _vergleichbare(self) -> list[Projekt]:
        """Staende mit dem angezeigten Ergebnis, der angezeigte eingeschlossen; sonst Meldung."""
        name, p = self._ergebnis, self.projekt
        if name in p.ergebnisse and p.ist_aktuell(name):
            andere = ausgabe.vergleichbare(p, name, self.staende())
            if andere:
                return [s for s in self.staende() if s is p or s in andere]
        self._melde(
            _t(
                "Dafür braucht es dasselbe aktuelle Ergebnis in mindestens zwei Varianten. "
                "Rechts unter „Variante“ „Alle Varianten“ wählen und rechnen."
            )
            if len(self.staende()) > 1
            else _t("Das Projekt hat noch keine Varianten: Varianten → Neue Variante.")
        )
        return []

    def _zeige_vergleich(self):
        if self._vergleichbare():
            self._zeige_bilder()
            self.bilder.waehle_art("vergleich")

    def _exportiere_vergleich(self):
        if staende := self._vergleichbare():
            name = self._ergebnis
            pfad = self._frage_ziel(
                _t("Vergleich speichern"),
                _t("{name} - Varianten", name=name),
                ".csv",
                _t("Tabelle für Excel (*.csv)"),
            )
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # der Empfangsradius darf sich unterscheiden
                sprache = einstellungen.lies("ausgabesprache")
                self._schreibe(
                    pfad, staende[0].exportiere_vergleich, name, staende[1:], pfad, sprache
                )

    # Bearbeiten

    @contextmanager
    def _aenderung(self, schluessel=None):
        """Umgibt jede Aenderung des Projekts.

        Ein ValueError erscheint als Meldung, und das Projekt bleibt, wie es war.
        """
        vorher = self.verlauf.stand(self.projekt)
        neu = self.verlauf.merke(self.projekt, schluessel)
        try:
            yield
            self.projekt.alle_quellen()  # doppelte Namen durch Elemente von Gruppen
        except ValueError as fehler:
            self.verlauf.stelle_her(self.projekt, vorher)
            if neu:
                self.verlauf.verwirf()
            self._melde(fehlertext(fehler))
        else:
            self.geaendert = True
        self._zeige_projekt()

    def _lehne_ab(self, grund: str):
        self._melde(grund)
        self._zeige_auswahl()  # zeigt wieder die gueltigen Werte

    def _zurueck(self):
        self._gehe(self.verlauf.zurueck)

    def _vor(self):
        self._gehe(self.verlauf.vor)

    def _gehe(self, schritt):
        aktuelle = self.projekt._aktuelle()
        weg_m = schritt(self.projekt)
        if weg_m.any():  # der Nullpunkt gilt fuer alle Varianten
            self.projekt._behalte_ergebnisse(aktuelle, weg_m)
            for p in self.staende():
                if p is not self.projekt:
                    p._verschiebe(weg_m)
            self._rueckte_nullpunkt(weg_m)
        self.projekt.name = self._freier_name(self.projekt.name, self.projekt)
        self.geaendert = True
        self._zeige_projekt()

    # Nullpunkt

    def verschiebe_nullpunkt(self, weg_m, schluessel=None):
        """Verschiebt ihn um weg_m (2,); alles andere bleibt, wo es ist, auch in den Varianten."""
        weg_m = np.asarray(weg_m, dtype=float).round(9)
        if weg_m.any() and self.rechnung is not None:
            self._melde(
                _t("Der Nullpunkt lässt sich erst verschieben, wenn die Rechnung fertig ist.")
            )
        elif weg_m.any():
            self.verlauf.merke(self.projekt, schluessel)
            self.verlauf.verschiebe(weg_m)
            self.grund.verschiebe_nullpunkt(*weg_m)
            self._rueckte_nullpunkt(weg_m)
            self.geaendert = True
        self._zeige_projekt()

    def _rueckte_nullpunkt(self, weg_m):
        """Zieht nach, was sich das Fenster an Orten merkt."""
        if self._ansicht is not None:
            self._ansicht.szene.verschiebe(weg_m)
        if self._kopie and self._kopie[0] in bearbeiten.FELDER:
            art, name, objekt = self._kopie
            leer = Projekt("", **{bearbeiten.FELDER[art]: {name: objekt}})
            leer.verschiebe_nullpunkt(*weg_m)
            self._kopie = art, name, getattr(leer, bearbeiten.FELDER[art])[name]

    def _lege_nullpunkt_mittig(self):
        self.verschiebe_nullpunkt((0, bearbeiten.nullpunktbezug_m(self.projekt)[1]))

    def _ziehe_nullpunkt(self, weg_m):
        """Beim Ziehen wandert nur die Marke; umgerechnet wird beim Loslassen."""
        if np.array_equal(weg_m, self._nullzug_m):
            return
        self._nullzug_m = np.array(weg_m, dtype=float)
        wo = bearbeiten.nullpunkttext(self._nullzug_m - bearbeiten.nullpunktbezug_m(self.projekt))
        self.statusBar().showMessage(_t("Nullpunkt: {wo}", wo=wo))
        if self._ansicht is not None:
            self._ansicht.szene.nullzug_m = self._nullzug_m
        if self.baut:
            self._zeige_bauplatz()
        elif self._ansicht is not None:
            self._ansicht.szene.zeige(self.projekt, mit_karte=True)
            self._ansicht.aktualisiere()

    def _setze_objekt(self, art: str, name: str, neu, eigenschaft: str):
        if art == "nullpunkt":  # neu: Lage ab dem Bezug
            weg_m = neu + bearbeiten.nullpunktbezug_m(self.projekt)
            self.verschiebe_nullpunkt(weg_m, (art, eigenschaft))
            return
        if art in {"saal", "teil"}:
            if self.baut and name in self._namen(art):  # sonst inzwischen geloescht
                if art == "teil":
                    neu = bauen.setze_teil(self.projekt.saalplan, name, masse=neu.masse)
                self._setze_plan(neu, (art, name, eigenschaft))
            return
        with self._aenderung((art, name, eigenschaft)):
            getattr(self.projekt, bearbeiten.FELDER[art])[name] = neu

    def _benenne_um(self, art: str, alt: str, neu: str):
        if alt not in self._namen(art):
            return
        if art == "schicht":
            self._benenne_schicht_um(alt, neu)
            return
        if art == "teil":
            self._benenne_teil_um(alt, neu)
            return
        with self._aenderung():
            if art == "ordner":
                inhalt = self.projekt.lautsprecherordner()[alt]
                bearbeiten.setze_ordner(self.projekt, alt, neu, inhalt)
            else:
                bearbeiten.benenne_um(self.projekt, art, alt, neu)
            self.auswahl = (art, neu.strip())

    def _benenne_schicht_um(self, alt: str, neu: str):
        try:
            raum = bearbeiten.benenne_schicht_um(self.projekt.raum, alt, neu)
        except ValueError as fehler:
            self._lehne_ab(fehlertext(fehler))
            return
        with self._aenderung():
            self.projekt.raum = raum
            self.auswahl = ("schicht", neu.strip())
            if alt in self.sichtbarkeit:
                self.sichtbarkeit[neu.strip()] = self.sichtbarkeit.pop(alt)

    def _gruppiere_um(self):
        """Oeffnet das Fenster, in dem einzelne Flaechen in andere Schichten kommen."""
        if self.projekt.raum is None:
            return
        if self.flaechenwahl is None:
            self.messen.setChecked(False)
            schicht = self.auswahl[1] if self.auswahl and self.auswahl[0] == "schicht" else None
            self.flaechenwahl = Flaechenwahl(self.projekt.raum, schicht, self)
            self.flaechenwahl.markiert.connect(self._markiere_flaechen)
            self.flaechenwahl.verschoben.connect(self._ordne_flaechen_zu)
            self.flaechenwahl.finished.connect(self._beende_flaechenwahl)
            if self._ansicht is not None:
                self._ansicht.waehlt_flaechen = True
                self._ansicht.flaeche_angeklickt.connect(self.flaechenwahl.schalte)
            self.waehle()
        self.flaechenwahl.show()
        self.flaechenwahl.raise_()
        self.flaechenwahl.activateWindow()

    def _markiere_flaechen(self, nummern: set[int]):
        if self._ansicht is not None:
            self._ansicht.szene.markiert = nummern
            self._zeige_auswahl()

    def _ordne_flaechen_zu(self, nummern: set[int], ziel: str):
        try:
            raum = bearbeiten.ordne_zu(self.projekt.raum, nummern, ziel)
        except ValueError as fehler:
            self._lehne_ab(fehlertext(fehler))
            return
        with self._aenderung():
            self.projekt.raum = raum
        self.statusBar().showMessage(
            _t("In „{strip}“ gelegt. Zurück mit Bearbeiten → Rückgängig", strip=ziel.strip()), 8000
        )

    def _beende_flaechenwahl(self, *_):
        dialog, self.flaechenwahl = self.flaechenwahl, None
        if self._ansicht is not None:
            self._ansicht.waehlt_flaechen = False
            self._ansicht.flaeche_angeklickt.disconnect(dialog.schalte)
        self._markiere_flaechen(set())
        dialog.deleteLater()

    def _ziehe(self, art: str, name: str, ort_m):
        """Waehrend des Ziehens nur Bild und Direktschall, der Rest folgt beim Loslassen."""
        if art == "nullpunkt":
            self._ziehe_nullpunkt(ort_m[:2])
            return
        alt = self._namen(art)[name]
        if np.allclose(bearbeiten.lage_m(art, alt), ort_m):
            return  # noch im selben 10-cm-Schritt
        ort = bearbeiten.ortstext(ort_m)
        if art == "schnitt":
            hoehe = _t("Höhe {ort_m} m", ort_m=zahlentext(f"{ort_m[2]:.2f}"))
            ort = (
                hoehe
                if alt.hoehe_m is not None
                else _t("Von {ort_m}", ort_m=bearbeiten.ortstext(ort_m[:2]))
            )
        with self._zug(("ziehen", art, name), f"{name}: {ort}", art):
            bearbeiten.verschiebe(self.projekt, art, name, ort_m)

    def _richte(self, art: str, name: str, ziel_m):
        """Dreht und neigt einen Lautsprecher so, dass er auf ziel_m zeigt."""
        objekt = self._namen(art)[name]
        winkel = ausrichtung.winkel_zu(objekt, ziel_m)
        if all(getattr(objekt, feld) == w for feld, w in winkel.items()):
            return
        texte = [
            f"{wort} {zahlentext(f'{w:.1f}')}°"
            for wort, w in zip((_t("Drehung"), _t("Neigung")), winkel.values(), strict=False)
        ]
        with self._zug(("richten", art, name), f"{name}: {', '.join(texte)}", art):
            getattr(self.projekt, bearbeiten.FELDER[art])[name] = replace(objekt, **winkel)

    @contextmanager
    def _zug(self, schluessel, text: str, art: str):
        """Umgibt einen Schritt mit gedrueckter Maustaste."""
        self.verlauf.merke(self.projekt, schluessel)
        yield
        self.geaendert = True
        self.statusBar().showMessage(text)
        self._fuehre_nach()
        # Hoerplaetze aendern nur die Tabelle, die Karte bleibt stehen
        self._ansicht.szene.zeige(self.projekt, mit_karte=art == "platz")
        if art == "platz":
            self._ansicht.aktualisiere()
        else:
            self._zeichne_karte()
        self._fuelle_tabelle()

    def _losgelassen(self):
        self._zugplan = self._zugflaeche = None
        self.verlauf.schliesse_schritt()
        weg_m, self._nullzug_m = self._nullzug_m, np.zeros(2)
        if self._ansicht is not None:
            self._ansicht.szene.nullzug_m = self._nullzug_m
        self.verschiebe_nullpunkt(weg_m)  # zeigt auch ohne ihn das Projekt neu

    def _fuege_ein(
        self, art: str, stamm: str, objekt, name: str | None = None, ordner: str | None = None
    ):
        """ordner: im Projektbaum, in den ein Lautsprecher kommt."""
        vorhanden = self._namen(art)
        if art in {"quelle", "gruppe"}:
            vorhanden = {*self.projekt.alle_quellen(), *self.projekt.gruppen}
        if name is None or name in vorhanden:
            name = bearbeiten.neuer_name(stamm, vorhanden)
        with self._aenderung():
            getattr(self.projekt, bearbeiten.FELDER[art])[name] = objekt
            if ordner is not None:
                self.projekt.ordner[name] = ordner
            self.auswahl = (art, name)

    def _neue_quelle(self):
        name = _t("&Lautsprecher").replace("&", "")  # die Einzahl
        self._fuege_ein("quelle", name, Quelle(self._freier_ort(3.0)))

    def _freier_ort(self, hoehe_m: float) -> tuple[float, float, float]:
        """Ort neben allen Lautsprechern und Hoerplaetzen."""
        p = self.projekt
        orte = [*(q.position_m for q in p.alle_quellen().values()), *p.punkte_m.values()]
        return bearbeiten.freier_ort(p.raum, hoehe_m, orte)

    def _neues_array(self):
        dialog = Arrayangaben(bearbeiten.boxtypen(), self)
        if dialog.exec():
            element = bearbeiten.mit_typ(Quelle((0, 0, 0)), dialog.typ.currentData())
            splay = [0.0] * (dialog.anzahl.value() - 1)
            array = LineArray(element, self._haengeort(), dialog.hoehe.value(), splay)
            self._fuege_ein("gruppe", _t("Line-Array"), array)

    def _haengeort(self) -> tuple[float, float, float]:
        if self.projekt.raum is None:
            return self._freier_ort(6.0)
        z = [f.ecken_m[:, 2] for f in self.projekt.raum.flaechen]
        hoehe_m = max(w.max() for w in z) - min(w.min() for w in z)
        return self._freier_ort(round(0.8 * hoehe_m, 1))

    def _neues_subarray(self):
        dialog = Subangaben(bearbeiten.boxtypen(), self)
        if not dialog.exec():
            return
        box = bearbeiten.mit_typ(Quelle((0, 0, 0)), dialog.typ.currentData())
        ort, abstand = self._freier_ort(0.5), dialog.abstand.value()
        if dialog.anordnung.currentData() == "reihe":
            gruppe = bearbeiten.sub_reihe(box, dialog.anzahl.value(), abstand, ort)
        else:
            gruppe = bearbeiten.sub_niere(box, abstand, ort, self.projekt.luft)
        self._fuege_ein("gruppe", _t("Subs"), gruppe)

    def _aendere_filter(self, art: str, name: str, element: int):
        objekt = self._namen(art)[name]
        if element == ALLE:
            titel, alt = name, objekt.filter
        else:
            titel = _t("{name}, Element {element}", name=name, element=element + 1)
            alt = objekt.filter_je_element[element] if objekt.filter_je_element else ()
        dialog = Filterdialog(titel, alt, self)
        if not dialog.exec() or dialog.filter == alt:
            return
        if element == ALLE:
            neu = replace(objekt, filter=dialog.filter)
        else:
            neu = bearbeiten.mit_element(objekt, element, filter_=dialog.filter)
        self.verlauf.schliesse_schritt()
        self._setze_objekt(art, name, neu, "filter")

    def _neuer_platz(self):
        ort = self._freier_ort(HOEHE_SITZEND_M)
        self._fuege_ein("platz", _t("Platz"), ort)

    def _neue_flaeche(self):
        """Legt Publikum auf eine Bodenflaeche des Raums; die Ecken lassen sich danach aendern."""
        boeden = bearbeiten.bodenflaechen(self.projekt.raum)
        if not boeden:
            self._melde(_t("Dafür braucht das Projekt einen Raum mit einem Boden."))
            return
        texte = [
            _t(
                "{i}. {wert}, {flaeche_m2} m², Höhe {min} m",
                i=i,
                wert=f.name or f.material.name,
                flaeche_m2=zahlentext(f"{f.flaeche_m2:.0f}"),
                min=zahlentext(f"{f.ecken_m[:, 2].min():.1f}"),
            )
            for i, f in enumerate(boeden, 1)
        ]
        text, ok = QInputDialog.getItem(
            self, _t("Publikumsfläche"), _t("Publikum auf dieser Fläche:"), texte, 0, False
        )
        if ok:
            boden = boeden[texte.index(text)]
            try:
                flaeche = Publikumsflaeche(boden.ecken_m)
            except ValueError as fehler:
                self._melde(fehlertext(fehler))
                return
            ja, material = besetzung.frage_besetzung(self.projekt.raum, flaeche, self)
            if ja:
                flaeche = replace(flaeche, material=material)
                self._fuege_ein("flaeche", _t("Publikum"), flaeche, boden.name or None)

    def _neuer_schnitt(self, waagrecht: bool):
        if self.projekt.raum is None:
            self._melde(_t("Schnittebenen brauchen einen Raum."))
            return
        ebene = bearbeiten.neuer_schnitt(self.projekt.raum, waagrecht)
        self._fuege_ein("schnitt", _t("Schnitt"), ebene)
        self.statusBar().showMessage(
            _t("Rot im Bild: die neue Ebene. Am Würfel ziehen oder unter Eigenschaften eingeben"),
            15_000,
        )

    def _schalte_bearbeiten(self):
        """Was im Menue Bearbeiten mit der jetzigen Auswahl geht."""
        art = self.auswahl[0] if self.auswahl else None
        objekt = art == "teil" or art in bearbeiten.FELDER
        for aktion in (self.ausschneiden, self.kopieren, self.verdoppeln):
            aktion.setEnabled(objekt)
        self.umbenennen.setEnabled(art not in {None, "saal", "nullpunkt"})
        raum = self.projekt.raum is not None
        self.mittig.setEnabled(
            raum and bool(abs(bearbeiten.nullpunktbezug_m(self.projekt)[1]) > 5e-5)
        )
        ergebnis = (
            art is None
            and not self._alle
            and not self.baut
            and self._ergebnis in self.projekt.ergebnisse
        )
        self.loeschen.setEnabled(objekt or ergebnis or self._markierte_offene() is not None)
        self.einfuegen_kopie.setEnabled(self._kopie_passt())
        zusatz = f" ({_menuetext(self._kopie[1])})" if self._kopie else ""
        self.einfuegen_kopie.setText(_t("E&infügen") + zusatz)

    def _kopie_passt(self) -> bool:
        """Teile des Saals gehoeren in den Baumodus, alles andere nicht."""
        return self._kopie is not None and (self._kopie[0] == "teil") == self.baut

    def _im_textfeld(self, befehl: str) -> bool:
        """Fuehrt befehl im Eingabefeld aus, wenn gerade eines bedient wird; ob das so war."""
        feld = QApplication.focusWidget()
        if isinstance(feld, QAbstractSpinBox):
            feld = feld.lineEdit()
        if not isinstance(feld, QLineEdit) or (befehl != "paste" and not feld.hasSelectedText()):
            return False
        getattr(feld, befehl)()
        return True

    def _kopiere(self) -> bool:
        if self._im_textfeld("copy"):
            return False
        art, name = self.auswahl or ("", "")
        if art != "teil" and art not in bearbeiten.FELDER:
            return False
        self._kopie = (art, name, self._namen(art)[name])
        self._schalte_bearbeiten()
        self.statusBar().showMessage(_t("„{name}“ kopiert", name=name), 5000)
        return True

    def _schneide_aus(self):
        if not self._im_textfeld("cut") and self._kopiere():
            self._loesche()

    def _fuege_kopie_ein(self):
        """Am alten Ort und mit altem Namen, wenn beide frei sind, sonst daneben."""
        if not self._im_textfeld("paste") and self._kopie_passt():
            self._lege_daneben(*self._kopie)

    def _lege_daneben(self, art: str, name: str, objekt):
        if art == "teil":
            self._lege_teil_daneben(objekt)
            return
        neu = bearbeiten.daneben(self.projekt, art, objekt)
        ordner = self.projekt.ordner.get(name) if art in LAUTSPRECHER else None
        self._fuege_ein(art, name.rstrip(" 0123456789") or name, neu, name, ordner)

    def _verdoppele(self):
        art, name = self.auswahl or ("", "")
        if art == "teil" or art in bearbeiten.FELDER:
            self._lege_daneben(art, name, self._namen(art)[name])

    def _beginne_umbenennen(self):
        """Der Name steht unter Eigenschaften; dorthin, mit markiertem Text."""
        feld = self.eigenschaften.felder.get("name")
        if self.auswahl is not None and feld is not None:
            self._eigenschaftendock.show()
            self._eigenschaftendock.raise_()
            self.eigenschaften.ensureWidgetVisible(feld)
            feld.setFocus()
            feld.selectAll()

    def _blende_um(self):
        name = self.auswahl[1]
        self._setze_sichtbarkeit(name, 1.0 if self.sichtbarkeit.get(name) == 0 else 0.0)
        self._zeige_auswahl()

    def _loesche(self):
        if (offen := self._markierte_offene()) is not None:
            with self._aenderung():
                self.projekt.offen.pop(offen, None)
            return
        if self.auswahl is None:
            self._loesche_ergebnis()
            return
        art, name = self.auswahl
        if art == "schicht":
            self.statusBar().showMessage(_t("Raumflächen lassen sich hier nicht löschen"), 5000)
            return
        if art in {"saal", "teil", "nullpunkt"}:
            if art == "teil":
                self._loesche_teil(name)
            return
        with self._aenderung():
            bearbeiten.loesche(self.projekt, art, name)

    def _loesche_ergebnis(self):
        name = self._ergebnis
        if name not in self.projekt.ergebnisse:
            return
        frage = _t(
            "Das Ergebnis „{name}“ löschen? Das lässt sich nicht rückgängig machen.", name=name
        )
        if Meldung.question(self, PROGRAMM, frage) != Meldung.StandardButton.Yes:
            return
        del self.projekt.ergebnisse[name]
        self._ergebnis = None
        self._tafelergebnis = None if self._tafelergebnis == name else self._tafelergebnis
        self.geaendert = True
        self._zeige_projekt()

    # Raum und Materialien

    def _importiere_modell(self):
        endungen = " ".join(f"*{e}" for e in bearbeiten.MODELLE)
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("Raummodell importieren"), "", _t("3D-Modelle ({endungen})", endungen=endungen)
        )
        if pfad:
            self.importiere_modell(pfad)

    def importiere_modell(self, pfad: str | Path):
        """Ersetzt den Raum; Lautsprecher, Plaetze und Flaechen bleiben."""
        angaben, endung = {}, Path(pfad).suffix.lower()
        liest = _t("Raummodell wird eingelesen: {name}", name=Path(pfad).name)
        if endung == ".obj":
            dialog = Objangaben(self)
            if not dialog.exec():
                return
            angaben = {
                "einheit_m": dialog.einheit.currentData(), "y_oben": dialog.y_oben.isChecked()
            }  # fmt: skip
        try:
            if endung == ".ifc":
                raeume = {
                    f"{r.name} ({zahlentext(f'{r.volumen_m3:,.0f}')} m³, {r.kennung})": r.kennung
                    for r in warte_auf(self, liest, ifc_raeume, pfad)
                }
                if len(raeume) > 1:
                    text, ok = QInputDialog.getItem(
                        self,
                        _t("Raum wählen"),
                        _t("Raum aus der IFC-Datei:"),
                        list(raeume),
                        0,
                        False,
                    )
                    if not ok:
                        return
                    angaben = {"ifc_raum": raeume[text]}
            with warnings.catch_warnings(record=True) as hinweise:
                warnings.simplefilter("always")
                try:
                    raum = warte_auf(self, liest, bearbeiten.lies_modell, pfad, **angaben)
                except OhneEinheit:
                    dialog = Dxfangaben(Path(pfad).name, self)
                    if not dialog.exec():
                        return
                    angaben = {"einheit_m": dialog.einheit.currentData()}
                    raum = warte_auf(self, liest, bearbeiten.lies_modell, pfad, **angaben)
        except NurPlan:
            frage = _t(
                "{name} ist ein 2D-Plan ohne 3D-Flächen.\n\nDaraus den Grundriss für einen Saal "
                "übernehmen?",
                name=Path(pfad).name,
            )
            if Meldung.question(self, PROGRAMM, frage) == Meldung.StandardButton.Yes:
                self.lade_plan(pfad, **angaben)
            return
        except Exception as fehler:  # fremde Dateien koennen auf jede Art kaputt sein
            self._melde_datei(_t("Das Modell lässt sich nicht importieren"), pfad, fehler)
            return
        self._setze_raum(self._mit_materialien(raum), Path(pfad).stem)
        ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
        weiten = " × ".join(zahlentext(f"{w:.1f}") for w in np.ptp(ecken, axis=0))
        self.statusBar().showMessage(_t("Importiert: {weiten} m (x × y × Höhe)", weiten=weiten))
        texte = [*self._raumfehler(raum), *(kerntext(str(h.message)) for h in hinweise)]
        if texte:
            self._melde(_t("Das Modell braucht eine Nacharbeit im 3D-Programm:\n\n") + _kurz(texte))

    def _mit_materialien(self, raum: Raum) -> Raum:
        """Bietet an, die Materialien gleichnamiger Schichten vom bisherigen Raum zu uebernehmen."""
        gleiche = bearbeiten.gleichnamige(raum, self.projekt.raum)
        if not gleiche:
            return raum
        frage = _t(
            "Diese Schichten gibt es auch im bisherigen Raum:\n\n{wert}\n\nIhre Materialien "
            "übernehmen? Bei einem anderen Saal besser „Nein“.",
            wert=_kurz([f"{n}: {_materialname(m)}" for n, m in gleiche.items()]),
        )
        if Meldung.question(self, PROGRAMM, frage) != Meldung.StandardButton.Yes:
            return raum
        return mit_materialien(raum, gleiche)

    def _setze_raum(self, raum: Raum, name: str = "", plan: Saalplan | None = None):
        with self._aenderung():
            if plan is None and self.projekt.raum is not None and self.projekt.saalplan is None:
                raum = raum_ab(raum, self.projekt.nullpunkt_m)  # wie beim bisherigen Modell
            else:
                self.projekt.nullpunkt_m = (0.0, 0.0)
            self.projekt.raum, self.projekt.saalplan = raum, plan
            if name and self.projekt.name == OHNE_NAMEN:
                self.projekt.name = self._freier_name(name, self.projekt)
            self.auswahl = None
        self._blicke("schraeg")

    def _waehle_material(self, schicht: str):
        dialog = Materialwahl(schicht, self)
        if dialog.exec() and dialog.eintrag is not None:
            with self._aenderung():
                self.projekt.raum = bearbeiten.weise_zu(self.projekt.raum, schicht, dialog.eintrag)

    def _setze_besetzung(self, name: str, wahl: str):
        if name not in self.projekt.publikum:
            return
        material = None
        if wahl != besetzung.WIE_BODEN:
            material = besetzung.frage_material(wahl, name, self)
            if material is None:  # abgebrochen, die Auswahl zeigt wieder den alten Stand
                self._zeige_projekt()
                return
        with self._aenderung():
            flaeche = self.projekt.publikum[name]
            self.projekt.publikum[name] = replace(flaeche, material=material)

    def _setze_streugrad(self, schicht: str, streugrad: float):
        with self._aenderung(("schicht", schicht, "streugrad")):
            self.projekt.raum = bearbeiten.mit_streugrad(self.projekt.raum, schicht, streugrad)

    def _waehle_box(self, art: str, name: str):
        kennung = frage_box(self)
        objekt = self._namen(art).get(name)
        if kennung is None or objekt is None:
            return
        try:
            neu = warte_auf(
                self, _t("Lautsprecher wird geladen"), bearbeiten.mit_typ, objekt, kennung
            )
        except (OSError, ValueError, KeyError) as fehler:
            self._melde(
                _t("Der Lautsprecher lässt sich nicht laden: {fehler}", fehler=fehlertext(fehler))
            )
            return
        self._setze_objekt(art, name, neu, "typ")

    def _zeige_datenbank(self, seite: str):
        dialog = Datenbankfenster(self, seite, mit_bild=self._ansicht is not None)
        dialog.exec()
        self.uebernimm_gehaeuse(dialog.gehaeuse)

    def uebernimm_gehaeuse(self, neue: dict[str, Gehaeuse | None]):
        """In der Datenbank geaenderte Gehaeuse nach Kennung, None entfernt."""
        if self.grund.uebernimm_gehaeuse(neue):
            self.geaendert = True
        self._zeige_projekt()  # auch neu importierte Gehaeuse

    def _aendere_gehaeuse(self, art: str, name: str):
        """Fuer alle Boxen dieses Typs; auch in die Datenbank, damit es in neuen Projekten gilt."""
        objekt = self._namen(art).get(name)
        box = bearbeiten.boxen(objekt)[0].lautsprecher if objekt is not None else None
        if box is None:
            return
        bisher, mit_bild = self.grund.gehaeuse_von(box), self._ansicht is not None
        ok, neu = frage_gehaeuse([box.name], bisher, self, mit_bild)
        if not ok:
            return
        kennung = self.grund.setze_gehaeuse(box, neu)
        try:
            Benutzerdatenbank().setze_gehaeuse(kennung, neu)
        except OSError as fehler:
            self._melde(
                _t("Das Gehäuse lässt sich nicht speichern: {fehler}", fehler=fehlertext(fehler))
            )
        self.geaendert = True
        self._zeige_projekt()

    def _importiere_box(self, quelle: str):
        if wahl := self._frage_boxdatei():
            self.importiere_box(wahl[0], quelle, **wahl[1])

    def _frage_boxdatei(self, name: str = "") -> tuple[str, dict] | None:
        """Messdatei mit Name und Hersteller; name ist der Vorschlag."""
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("Lautsprecherdaten importieren"), "", _t("Lautsprecher (*.sofa *.csv *.h5)")
        )
        if not pfad:
            return None
        dialog = Boxangaben(Path(pfad).name, self)
        dialog.name.setText(name)
        if not dialog.exec():
            return None
        return pfad, {
            "name": dialog.name.text().strip() or None,
            "hersteller": dialog.hersteller.text().strip() or None,
        }

    def _lies_box(self, pfad: str | Path, **angaben) -> tuple[str, Lautsprecher] | None:
        """Messdaten in die Benutzerdatenbank; Kennung und Lautsprecher, None nach einem Fehler."""
        datenbank = Benutzerdatenbank()

        def hole():
            kennung = datenbank.importiere_lautsprecher(pfad, **angaben)
            return kennung, datenbank.lade_lautsprecher(kennung)

        try:
            with warnings.catch_warnings(record=True) as hinweise:
                warnings.simplefilter("always")
                text = _t("Lautsprecherdaten werden eingelesen: {name}", name=Path(pfad).name)
                kennung, box = warte_auf(self, text, hole)
        except Vorhanden as fehler:
            self._melde(
                _t(
                    "{fehler}. Er steht in den Eigenschaften unter „Aus der Datenbank wählen“ zur "
                    "Wahl. Für neue Messdaten beim Import einen anderen Namen eintragen.",
                    fehler=fehlertext(fehler),
                )
            )
            return None
        except Exception as fehler:
            self._melde_datei(_t("Der Lautsprecher lässt sich nicht importieren"), pfad, fehler)
            return None
        if hinweise:
            texte = [kerntext(str(h.message)) for h in hinweise]
            self._melde(_t("Der Lautsprecher ist importiert. Hinweise dazu:\n\n") + _kurz(texte))
        return kennung, box

    def importiere_box(self, pfad: str | Path, quelle: str, **angaben):
        """Messdaten in die Benutzerdatenbank und zugleich in eine Quelle oder Gruppe."""
        if (gelesen := self._lies_box(pfad, **angaben)) is None:
            return
        with self._aenderung():
            feld = self.projekt.gruppen
            if quelle in self.projekt.quellen:
                feld = self.projekt.quellen
            feld[quelle] = bearbeiten.mit_box(feld[quelle], gelesen[1])

    def _importiere_anlage(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("Anlage importieren"), "", _t("Anlage aus EASE Focus (*.xld)")
        )
        if pfad:
            self.importiere_anlage(pfad)

    def importiere_anlage(self, pfad: str | Path):
        """Lautsprecher einer XLD-Datei zusaetzlich zu den vorhandenen."""

        def lies(**lage):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # einmal gemeldet genuegt
                return lies_xld(pfad, **lage)

        def hole_box(modell: str) -> str | None:
            wahl = self._frage_boxdatei(modell)
            gelesen = self._lies_box(wahl[0], **wahl[1]) if wahl else None
            return gelesen and gelesen[0]

        try:
            with warnings.catch_warnings(record=True) as hinweise:
                warnings.simplefilter("always")
                lies_xld(pfad)
        except (OSError, ValueError) as fehler:
            self._melde_datei(_t("Die Anlage lässt sich nicht importieren"), pfad, fehler)
            return
        dialog = Anlagenangaben(str(pfad), lies, self.projekt, hole_box, self)
        if not dialog.exec():
            return
        namen = []
        with self._aenderung(), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            boxen, ersetzen = dialog.boxen(), dialog.ersetzen.isChecked()
            namen = self.projekt.importiere_xld(pfad, boxen, ersetzen, **dialog.angaben())
        if namen:
            self.statusBar().showMessage(
                _t("{namen} Lautsprecher importiert", namen=len(namen)), 5000
            )
        if namen and hinweise:
            texte = [kerntext(str(h.message)) for h in hinweise]
            self._melde(_t("Die Anlage ist importiert. Hinweise dazu:\n\n") + _kurz(texte))

    # Ergebnisse

    def _direktschall(self, name: str | None) -> Ergebnis | None:
        """Das Ergebnis des gewaehlten Stands, wenn es Direktschall ist."""
        e = self.projekt.ergebnisse.get(name)
        return e if e is not None and e.verfahren == nachfuehrung.VERFAHREN else None

    def _fuer_details(self) -> list[str]:
        """Direktschall an Hoerplaetzen, damit die Detailauswertung immer mitlaufen kann."""
        if not self.details.offen:
            return []
        ergebnisse = self.projekt.ergebnisse.items()
        return [n for n, e in ergebnisse if e.punkte and e.verfahren == nachfuehrung.VERFAHREN]

    def _fuehre_nach(self):
        """Rechnet angezeigten Direktschall neu, wenn er veraltet ist.

        Was im gewaehlten Stand noch nie gerechnet wurde, fehlt auch weiterhin: Eine Variante
        zeigt keine Ergebnisse, die niemand dort verlangt hat. Reicht die Zeit nicht fuer alle
        Plaetze, entsteht eine Vorschau in grobem Raster, und `_rechne_nach` holt den Rest nach.
        """
        self._lauftakt.stop()
        self._laeufe, self._vorschau = {}, None
        if self.baut or not self.live.isChecked():
            return
        p, laeufe, karten = self.projekt, {}, {}
        namen = []
        if self._ergebnis in p.ergebnisse:
            namen = zugehoerige(p, self._ergebnis, auch_veraltete=True)
        for name in dict.fromkeys((*namen, self._tafelergebnis, *self._fuer_details())):
            vorlage = self._direktschall(name)
            if vorlage is None:
                continue
            # Hier folgt auch das Raster sofort, Direktschall kostet kaum Zeit
            if p.ist_aktuell(name) and p.im_jetzigen_raster(name):
                karten |= {} if vorlage.punkte else {name: vorlage}
                continue
            try:
                lauf = nachfuehrung.Direktschalllauf(p, name, vorlage)
                if vorlage.punkte:
                    lauf.rechne(np.inf)
                    lauf.lege_ab()
                else:
                    karten[name], laeufe[name] = vorlage, lauf
            except ValueError:  # Ort geloescht, alles stumm, Platz genau auf einem Lautsprecher
                continue  # das Ergebnis bleibt veraltet
        if laeufe:
            with suppress(ValueError):
                self._rechne_karten(laeufe, karten)

    def _rechne_karten(self, laeufe: dict, karten: dict[str, Ergebnis]):
        """karten: alle Ergebnisse der Karte, laeufe: die veralteten davon."""
        plaetze = sum(lauf.platzzahl for lauf in laeufe.values())
        if plaetze * self._je_platz_s <= SCHRITT_S:
            ende = time.perf_counter() + SCHRITT_S
            for lauf in laeufe.values():
                lauf.rechne(max(0.0, ende - time.perf_counter()))
            self._je_platz_s = max(lauf.je_platz_s for lauf in laeufe.values())
            if all(lauf.fertig for lauf in laeufe.values()):
                for lauf in laeufe.values():
                    lauf.lege_ab()
                return
        vielfaches = nachfuehrung.vielfaches_fuer(plaetze, self._je_platz_s, SCHRITT_S)
        grob, gegen = nachfuehrung.vorschau(self.projekt, karten, vielfaches), self.gegen
        if gegen is not None:
            aktuell = {
                n: gegen.ergebnisse[n]
                for n in karten
                if n in gegen.ergebnisse and gegen.ist_aktuell(n)
            }
            if self._ergebnis in aktuell:
                gegen = nachfuehrung.vorschau(gegen, aktuell, vielfaches)
        self._vorschau, self._laeufe = (grob, gegen), laeufe
        self._lauftakt.start(RUHE_MS)

    def _rechne_nach(self):
        """Der naechste Abschnitt fuer das volle Raster; dazwischen bleibt das Fenster bedienbar."""
        laeufe = self._laeufe.values()
        try:
            lauf = next(lauf for lauf in laeufe if not lauf.fertig)
            lauf.rechne(SCHRITT_S)
        except ValueError:
            pass  # das Ergebnis bleibt veraltet
        else:
            self._je_platz_s = lauf.je_platz_s
            if not all(lauf.fertig for lauf in laeufe):
                self._lauftakt.start(0)
                return
            for lauf in laeufe:
                lauf.lege_ab()
        self._laeufe, self._vorschau = {}, None
        self._fuelle_baum()
        self._zeichne_karte()
        self._frische_kennwerte_auf()
        self._frische_bilder_auf()

    def zeige_ergebnis(self, name: str):
        self._ergebnis = name
        self._schalte_neurechnen()
        self._schalte_bearbeiten()
        e = self.projekt.ergebnisse[name]
        # Bleibt die Groesse moeglich, bleibt sie auch gewaehlt
        vorher = self.groesse.currentData()
        self.groesse.blockSignals(True)
        self.groesse.clear()
        for groesse in GROESSEN if hat_kurve(self.projekt, name) else ["pegel"]:
            self.groesse.addItem(groessenname(groesse), groesse)
            hinweis = erklaerungen.hinweis(groesse)
            self.groesse.setItemData(self.groesse.count() - 1, hinweis, Qt.ItemDataRole.ToolTipRole)
        self.groesse.setCurrentIndex(max(self.groesse.findData(vorher), 0))
        self.groesse.blockSignals(False)
        self._fuehre_nach()
        self._zeichne_karte()
        if e.punkte:
            self._tafelergebnis = name
            self._fuelle_tabelle()

    def _waehle_in_tabelle(self):
        """Der Hoerplatz einer Zeile ist auch im Baum, im 3D-Bild und in der Auswertung gewaehlt."""
        feld = self.tafel.item(self.tafel.currentRow(), 0)
        if feld is None or not self.tafel.selectedItems():
            return
        # Das Ergebnis kann aelter sein als das Projekt; im Baumodus sind Teile des Saals waehlbar
        if feld.text() in self.projekt.punkte_m and not self.baut:
            self.waehle("platz", feld.text())

    def _markiere_in_tabelle(self):
        """Die Zeile des gewaehlten Hoerplatzes, sonst keine."""
        art, name = self.auswahl or ("", "")
        zeilen = self.tafel.findItems(name, Qt.MatchFlag.MatchExactly) if art == "platz" else []
        nr = next((z.row() for z in zeilen if z.column() == 0), None)
        with QSignalBlocker(self.tafel):
            if nr is None:
                self.tafel.clearSelection()
            elif nr not in {z.row() for z in self.tafel.selectedItems()}:
                self.tafel.selectRow(nr)

    def _fuelle_tabelle(self):
        sperre = QSignalBlocker(self.tafel)
        self.tafel.clear()
        koepfe, zeilen = [], []
        try:
            if self._tafelergebnis in self.projekt.ergebnisse:
                koepfe, zeilen = tabelle(self.projekt, self._tafelergebnis, self.gegen)
        except ValueError as fehler:
            koepfe, zeilen = [fehlertext(fehler)], []
        self.tafel.setColumnCount(len(koepfe))
        self.tafel.setRowCount(len(zeilen))
        self.tafel.setHorizontalHeaderLabels(koepfe)
        for j, kopf in enumerate(koepfe):
            self.tafel.horizontalHeaderItem(j).setToolTip(
                klar(erklaerungen.hinweis(kopf.split()[0]))
            )
        for i, zeile in enumerate(zeilen):
            for j, text in enumerate(zeile):
                feld = QTableWidgetItem(text)
                if j:
                    feld.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.tafel.setItem(i, j, feld)
        plaetze = self.projekt.platznummern()
        self.tafel.setVerticalHeaderLabels(
            [kennung(plaetze.get(zeile[0], 0), platz=True) for zeile in zeilen]
        )
        self.tafel.verticalHeader().setVisible(bool(zeilen))
        sperre.unblock()
        self._markiere_in_tabelle()
        self._zeige_details()

    def _band_hz(self):
        """Terz oder Bereich der Karte; None fuer alle und fuer Groessen ohne Terzwahl."""
        return None if self.groesse.currentData() in OHNE_BAND else self.band.band_hz()

    def _bewertung(self) -> str | None:
        return self.bewertung.bewertung(self.groesse.currentData())

    def _zeichne_bald(self):
        """Zeigt gleich, dass die Auswahl angekommen ist, und zeichnet dann erst.

        Mehrere Schritte rasch hintereinander (Mausrad, Pfeiltasten) ergeben nur eine Karte.
        """
        if self.groesse.isEnabled():
            projekt, gegen, _ = self._kartenstaende()
            try:
                wahl = self.groesse.currentData(), self._band_hz()
                pruefe_karte(projekt, self._ergebnis, *wahl, gegen)
            except (KeyError, ValueError):
                self._zeichne_karte()  # zeigt den Grund, zu rechnen gibt es nichts
                return
            text = _t("{currenttext} wird berechnet …", currenttext=self.groesse.currentText())
            self.beschriftung.setStyleSheet(RECHNET)
            Beschriftung.setText(self.beschriftung, text)  # Hoehe bleibt, sonst springt das Feld
            self.statusBar().showMessage(text)
            self._kartenform.setRowVisible(self._groessentext, True)
            self._groessentext.setText(self._zur_groesse())
        self._kartentakt.start()

    def _zur_groesse(self) -> str:
        e = erklaerungen.KENNGROESSEN.get(self.groesse.currentData())
        return e.text if e else ""

    def _zeichne_karte(self):
        if self._kartentakt.isActive():
            self._kartentakt.stop()
        if self.baut:  # Karte und Tabelle sind dort nicht zu sehen
            return
        try:
            with wartezeiger():
                self._zeichne_karte_neu()
            self._zeige_details()
        finally:
            self.beschriftung.setStyleSheet("")
            if self.statusBar().currentMessage().endswith(_t(" wird berechnet …")):
                self.statusBar().clearMessage()

    def _kartenstaende(self) -> tuple[Projekt, Projekt | None, str]:
        """Stand der Karte, der zum Vergleich und ein Hinweis, falls dieser nicht geht.

        Fehlt das Ergebnis nur im anderen Stand, bleibt die eigene Karte ohne Differenz zu sehen.
        """
        projekt, gegen = self._vorschau or (self.projekt, self.gegen)
        if gegen is None or self._ergebnis in gegen.ergebnisse:
            return projekt, gegen, ""
        hinweis = _t("\nOhne Differenz: In „{name}“ ist das noch nicht gerechnet.", name=gegen.name)
        return projekt, None, hinweis

    def _zeichne_karte_neu(self):
        while (teil := self._legende.takeAt(0)) is not None:
            teil.widget().hide()
            teil.widget().deleteLater()
        projekt, gegen, hinweis = self._kartenstaende()
        e = projekt.ergebnisse.get(self._ergebnis)
        direkt = self._direktschall(self._ergebnis) is not None
        self._kartenform.setRowVisible(self.live, direkt)
        auf_flaeche = e is not None and bool(e.flaeche or e.schnitt)
        groesse, band_hz = self.groesse.currentData(), self._band_hz()
        self.groesse.setEnabled(auf_flaeche)
        self._kartenform.setRowVisible(self._groessentext, auf_flaeche)
        self._groessentext.setText(self._zur_groesse())
        self.band.setEnabled(auf_flaeche and groesse not in OHNE_BAND)
        self._kartenform.setRowVisible(self.bewertung, auf_flaeche and groesse == "pegel")
        self.farben.setEnabled(auf_flaeche)
        kurve = e is not None and hat_kurve(projekt, self._ergebnis)
        self._kartenform.setRowVisible(
            self.sprachknopf, kurve and (not auf_flaeche or groesse in {"sti", "sprachpegel"})
        )
        bild, text = (
            None,
            _t("Rechne eine Publikumsfläche oder Schnittebene, um eine Karte zu sehen."),
        )
        if auf_flaeche:
            try:
                namen = zugehoerige(projekt, self._ergebnis)
                flaechen = [projekt.ergebnisse[n].flaeche for n in namen[1:]]
                pruefe_karte(projekt, self._ergebnis, groesse, band_hz, gegen)
                self._werte_aus(ohne_auswertung(projekt, namen, groesse, gegen))
                bild = karte(
                    projekt, self._ergebnis, groesse, band_hz, gegen, namen[1:], self._bewertung()
                )
                text = f"{', '.join([namen[0], *flaechen])}\n{bild.beschriftung}\n{bild.statistik}"
                if groesse in NACHHALLZEITEN:
                    text += self._zum_nachhall(projekt)
                text += hinweis
                if self._vorschau:
                    text += _t("\nVorschau in grobem Raster, wird verfeinert …")
            except ValueError as fehler:
                text = fehlertext(fehler)
                if direkt and not projekt.aktive_quellen():
                    text = _t("Alle Lautsprecher sind stumm.")
        elif e is not None:
            text = _t("Die Werte stehen in der Tabelle der Hörplätze.")
            if kurve:
                text += f"\n{beschrifte_sti(projekt.sprache)}."
                text += self._zum_nachhall(projekt)
            text += hinweis
            if gegen is not None:
                text += _t("\nIn Klammern der Unterschied zu „{name}“.", name=gegen.name)
                try:
                    pruefe_vergleich(projekt, gegen, self._ergebnis)
                except ValueError as fehler:
                    text = fehlertext(fehler)
        elif self._ergebnis is not None:
            text = _t(
                "„{ergebnis}“ ist in „{name}“ noch nicht gerechnet.",
                ergebnis=self._ergebnis,
                name=self.projekt.name,
            )
        self.beschriftung.setText(text)
        self._bild = bild
        QToolTip.hideText()  # ein abgelesener Wert gehoert zur vorigen Karte
        zeilen = list(zip(bild.stufen, bild.anteile, strict=True)) if bild else []
        verlauf = len(zeilen) - (bild.einfarbig if bild else 0)
        if verlauf > ZEILEN_MAX:
            self._legende.addWidget(Stufenlegende(bild.stufen[:verlauf], bild.anteile[:verlauf]))
            zeilen = zeilen[verlauf:]
        for (farbe, stufe), anteil in zeilen:
            self._legende.addWidget(_legendenzeile(farbe, stufe, anteil, max(bild.anteile)))
        if self._ansicht is not None:
            if bild is None:
                self._ansicht.szene.zeige_karte(None)
            else:
                self._ansicht.szene.zeige_karte(
                    bild.zellen_m,
                    bild.farben,
                    bild.verfehlt,
                    bild.linien,
                    bild.hoehen_m,
                    bild.linienhoehen_m,
                )
            self._ansicht.aktualisiere()

    def _werte_aus(self, fehlende: list[tuple[Projekt, str]]):
        """Holt fuer Ergebnisse aelterer Projektdateien nach, was die Rechnung jetzt mitbringt."""
        for projekt, name in fehlende:
            warte_auf(
                self,
                _t(
                    "„{name}“ stammt aus einer älteren Version. Akufora bestimmt einmal alle "
                    "Größen, danach wechselt die Karte sofort. Speichere das Projekt, damit das so "
                    "bleibt.",
                    name=name,
                ),
                projekt.werte_aus,
                name,
            )

    def _zeige_wert(self, nr: int | None, bildschirmort):
        """Wert und Ort neben der Maus, solange sie ueber einer Zelle der Karte steht."""
        text = "" if nr is None or self._bild is None else self._bild.ablesung(nr)
        QToolTip.showText(bildschirmort, klar(text), self._ansicht)

    def _stelle_farben_ein(self):
        groesse, band_hz = self.groesse.currentData(), self._band_hz()

        was = self.staende(), self._ergebnis, groesse, band_hz

        def grenzen(stufe: float):
            return gemeinsame_grenzen(*was, stufe, self._bewertung())

        def automatik(stufenzahl: int):
            return gemeinsame_stufe(*was, stufenzahl, self._bewertung())

        dialog = Farbdialog(self.projekt, groesse, grenzen, self, self.staende(), automatik)
        if not dialog.exec():
            return
        skalen = {**self.projekt.farbskalen, **dialog.neue_skalen}
        try:
            db = Benutzerdatenbank()
            for skala in dialog.neue_skalen.values():
                db.speichere_farbskala(skala, ersetzen=True)
            standard = dialog.projektskala
            if dialog.standard.isChecked():
                if standard in skalen and standard not in db.farbskalen():
                    db.speichere_farbskala(skalen[standard])  # bisher nur im Projekt
                db.standardfarbskala = standard
            elif db.standardfarbskala in {
                n for n, s in dialog.neue_skalen.items() if s.werte is not None
            }:
                db.standardfarbskala = STANDARD  # feste Werte passen nicht zu allen Groessen
            for name in dialog.geloeschte & set(db.farbskalen()):
                db.entferne_farbskala(name)
        except (OSError, ValueError) as fehler:
            grund = fehlertext(fehler)
            self._melde(
                _t(
                    "Die Farbskalen lassen sich nicht für alle Projekte speichern:\n{grund}",
                    grund=grund,
                )
            )
        darstellung = dialog.darstellung()
        gewaehlt = {dialog.projektskala, darstellung.farbskala}
        for p in self.staende():
            for name, skala in dialog.neue_skalen.items():
                if name in gewaehlt or name in p.farbskalen:
                    p.farbskalen[name] = skala
        self.setze_darstellung(groesse, dialog.projektskala, darstellung)
        for p in self.staende():
            for name in dialog.geloeschte:
                p.farbskalen.pop(name, None)

    def setze_darstellung(self, groesse: str, farbskala: str, darstellung: Darstellung):
        """Gilt fuer alle Varianten, damit gleiche Farben ueberall gleiche Werte bedeuten."""
        for p in self.staende():
            for name in filter(None, (farbskala, darstellung.farbskala)):
                if name in self.projekt.farbskalen:
                    p.farbskalen[name] = self.projekt.farbskalen[name]
                p._farbskala(name)  # legt eine Kopie eigener Skalen im Projekt ab
            p.farbskala = farbskala
            p.darstellung = {n: d for n, d in p.darstellung.items() if n != groesse}
            if darstellung != Darstellung():
                p.darstellung[groesse] = darstellung
        self.geaendert = True
        self._zeige_titel()
        self._zeichne_karte()
        self._frische_bilder_auf()

    # Ausgabe

    def _stelle_sprache_ein(self):
        dialog = Sprachangaben(self.projekt, self._ergebnis, self)
        if len(self.staende()) > 1:
            dialog.biete_varianten_an(
                all(p.sprache == self.projekt.sprache for p in self.staende())
            )
        if dialog.exec():
            self.setze_sprache(dialog.situation(), dialog.alle.isChecked())

    def setze_sprache(self, situation: Sprachsituation, alle_varianten: bool = False):
        """Wirkt auf STI und Sprachpegel aller Ergebnisse, ohne neue Rechnung."""
        for p in self.staende() if alle_varianten else [self.projekt]:
            p.sprache = situation
        self.geaendert = True
        self._zeige_titel()
        self._zeichne_karte()
        self._fuelle_tabelle()
        self._frische_kennwerte_auf()
        self._frische_bilder_auf()

    def _stelle_luft_ein(self):
        dialog = Luftangaben(self.projekt.luft, self)
        if len(self.staende()) > 1:
            dialog.biete_varianten_an(all(p.luft == self.projekt.luft for p in self.staende()))
        if dialog.exec():
            self.setze_luft(dialog.luft(), dialog.alle.isChecked())

    def setze_luft(self, luft: Luft, alle_varianten: bool = False):
        """Jede Variante nimmt die Aenderung fuer sich zurueck."""
        andere = [p for p in self.staende() if p is not self.projekt and p.luft != luft]
        for p in andere if alle_varianten else ():
            self._verlauf_von(p).merke(p)
            p.luft = luft
            self.geaendert = True
        if self.projekt.luft == luft:
            self._zeige_projekt()
            return
        with self._aenderung():
            self.projekt.luft = luft

    def _hoere(self):
        """Am gewaehlten Hoerplatz, sonst am ersten; braucht eine Impulsantwort."""
        if not (namen := hoerbare(self.projekt)):
            self._melde(
                _t(
                    "Zum Anhören braucht es ein aktuelles Ergebnis mit dem Verfahren „{verfahren}“ "
                    "und dem Ort „Hörplätze“. Bitte erst rechnen.",
                    verfahren=VERFAHREN["impulsantwort"],
                )
            )
            return
        platz = self.auswahl[1] if self.auswahl and self.auswahl[0] == "platz" else ""
        ergebnis = self._ergebnis if self._ergebnis in namen else ""
        Hoerfenster(self.projekt, ergebnis, platz, self).exec()

    def _zeige_bilder(self):
        if self.bilder is None:
            d = self.details
            self.bilder = Bilder(self, d.flaechenauswahl, d.kartenauswahl, d.platzauswahl)
        self.bilder.show()
        self.bilder.raise_()
        self.bilder.zeige_projekt(self.projekt, self._ergebnis, self.staende())

    def _frische_bilder_auf(self):
        if self.bilder is not None and self.bilder.isVisible():
            self.bilder.zeige_projekt(self.projekt, staende=self.staende())

    def _stelle_ein(self):
        if einstellungen.Einstellungen(self).exec():
            self._zeige_publikumshoehe()
            self._zeige_dach()

    def _stelle_dach_um(self):
        """Aus Menue und Werkzeugleiste, gemerkt wie `_stelle_publikumshoehe_um`."""
        neu = {
            "dach": "durchsichtig" if self.dach.isChecked() else "fest",
            "dachdeckkraft": self.dachdeckkraft.currentData(),
        }
        neu = {n: w for n, w in neu.items() if w != einstellungen.lies(n)}
        if (hoehe := self.dachhoehe.value()) != einstellungen.dachhoehe_m():
            neu["dachhoehe_m"] = hoehe
        if neu:
            merkliste.merke_einstellungen(neu)
        self._zeige_dach()
        if not self.dach.isChecked() or self._ansicht is None:
            return
        if self._ansicht.szene.platzblick is not None:
            self.statusBar().showMessage(_t("Beim Blick vom Hörplatz bleibt das Dach fest"), 10_000)
        elif self.projekt.raum is not None:
            z = np.concatenate([f.ecken_m[:, 2] for f in self.projekt.raum.flaechen])
            if (oben := float(np.ptp(z))) <= hoehe:
                text = _t(
                    "Der Raum ist nur {hoehe} m hoch. Für ein durchsichtiges Dach eine kleinere "
                    "Höhe einstellen.",
                    hoehe=zahlentext(f"{oben:.2f}"),
                )
                self.statusBar().showMessage(text, 10_000)

    def _zeige_dach(self):
        """Uebernimmt aus den Einstellungen, ab welcher Hoehe der Raum durchsichtig ist."""
        an, prozent = (einstellungen.lies(n) for n in ("dach", "dachdeckkraft"))
        an = an == "durchsichtig"
        with QSignalBlocker(self.dachdeckkraft), QSignalBlocker(self.dachhoehe):
            self.dachdeckkraft.setCurrentIndex(self.dachdeckkraft.findData(prozent))
            self.dachhoehe.setValue(einstellungen.dachhoehe_m())
        if self.dach.isChecked() != an:
            self.dach.setChecked(an)
        self._zeige_schalterteile(self.modus)
        if self._ansicht is None:
            return
        szene, vorher = self._ansicht.szene, self._dachlage
        self._dachlage = einstellungen.dachhoehe_m() if an else None, int(prozent) / 100
        szene.dachhoehe_m, szene.dachdeckkraft = self._dachlage
        if vorher not in (None, self._dachlage):
            self._zeige_auswahl()

    def _stelle_publikumshoehe_um(self):
        """Aus Menue und Werkzeugleiste; gilt wie die Einstellungen auch nach dem Neustart."""
        an = self.ohrhoehe.isChecked()
        neu = {
            "publikumshoehe": "ohr" if an else "boden",
            "kartendeckkraft": self.deckkraft.currentData(),
        }
        if neu != {name: einstellungen.lies(name) for name in neu}:
            merkliste.merke_einstellungen(neu)
        self._zeige_publikumshoehe()
        if an and self._ansicht is not None and self._ansicht.szene.platzblick is not None:
            self.statusBar().showMessage(
                _t("Beim Blick vom Hörplatz liegen Publikumsflächen auf dem Boden"), 10_000
            )

    def _zeige_publikumshoehe(self):
        """Uebernimmt aus den Einstellungen, wo Publikumsflaechen im 3D-Bild liegen."""
        an, prozent = (einstellungen.lies(n) for n in ("publikumshoehe", "kartendeckkraft"))
        an = an == "ohr"
        with QSignalBlocker(self.deckkraft):
            self.deckkraft.setCurrentIndex(self.deckkraft.findData(prozent))
        self.deckkraft.setEnabled(an)
        if self.ohrhoehe.isChecked() != an:
            self.ohrhoehe.setChecked(an)  # meldet sich, damit der Knopf in der Leiste folgt
        self._zeige_schalterteile(self.modus)
        if self._ansicht is None:
            return
        szene, vorher = self._ansicht.szene, self._publikumshoehe
        self._publikumshoehe = an, int(prozent) / 100
        szene.ohrhoehe, szene.kartendeckkraft = self._publikumshoehe
        if vorher not in (None, self._publikumshoehe):
            self._zeige_auswahl()

    def _erstelle_report(self):
        if self.rechnung is not None:
            self._melde(_t("Bitte warten, bis die laufende Rechnung fertig ist."))
            return
        p = self.projekt
        titel = p.name if p is self.grund else f"{self.grund.name}, {p.name}"
        aktuell = {n: p.ist_aktuell(n) for n in p.ergebnisse}
        dialog = Reportangaben(titel, aktuell, self, einstellungen.lies("ausgabesprache"))
        if not dialog.exec():
            return
        pfad = self._frage_ziel(
            _t("Report speichern"), _t("{titel} - Report", titel=titel), ".pdf", _t("PDF (*.pdf)")
        )
        if pfad:
            namen = dialog.ergebnisse()
            try:
                # Dateien von 0.1.1 und frueher haben noch keine fertigen Kennwerte
                offene = [n for n in namen if p.ergebnisse[n].mit_nachhall]
                text = _t("Report wird vorbereitet")
                warte_auf(self, text, lambda: [p.werte_aus(n) for n in offene])
                self.rechnung = Reportlauf(p, pfad, namen, **dialog.angaben())
            except (OSError, MemoryError) as fehler:
                knapp = _t("Der Arbeitsspeicher reicht für diese Rechnung nicht aus.")
                grund = knapp if isinstance(fehler, MemoryError) else fehlertext(fehler)
                was = _t("Report")
                self._melde(_t("{was}: fehlgeschlagen\n\n{fehler}", was=was, fehler=grund))
                return
            self._beginne_lauf()

    def _exportiere_csv(self):
        name = self._frage_ergebnis(_t("Tabelle exportieren"))
        if name is None:
            return
        arten = {
            _t("Übersicht: eine Zeile je Platz"): "uebersicht",
            _t("Alle Werte je Terz"): "terzwerte",
        }
        if isinstance(self.projekt.ergebnisse[name].daten, Impulsantwort):
            arten[_t("Frequenzgang, 1/12 Oktave")] = "frequenzgang"
        text, ok = QInputDialog.getItem(
            self, _t("Tabelle exportieren"), _t("Inhalt:"), list(arten), 0, False
        )
        if ok:
            art = arten[text]
            pfad = self._frage_ziel(
                _t("Tabelle speichern"), f"{name} - {art}", ".csv", _t("Tabelle für Excel (*.csv)")
            )
            sprache = einstellungen.lies("ausgabesprache")
            self._schreibe(pfad, self.projekt.exportiere_csv, name, pfad, art, sprache=sprache)

    def _exportiere_wav(self):
        name = self._frage_ergebnis(_t("Impulsantworten exportieren"), Impulsantwort)
        if name is None:
            return
        oben = QFileDialog.getExistingDirectory(self, _t("Ordner für die WAV-Dateien"))
        if not oben:
            return
        ordner = Path(oben) / _dateinamen([f"{self.projekt.name} - {name}"])[0]
        if ordner.exists():
            frage = _t(
                "Diesen Ordner gibt es schon, gleichnamige Dateien darin ersetzen?\n{ordner}",
                ordner=ordner,
            )
            if Meldung.question(self, PROGRAMM, frage) != Meldung.StandardButton.Yes:
                return
        sprache = einstellungen.lies("ausgabesprache")
        self._schreibe(ordner, self.projekt.exportiere_wav, name, ordner, sprache=sprache)

    def _exportiere_sofa(self):
        name = self._frage_ergebnis(_t("Impulsantworten exportieren"), Impulsantwort)
        if name is not None:
            pfad = self._frage_ziel(_t("SOFA-Datei speichern"), name, ".sofa", _t("SOFA (*.sofa)"))
            self._schreibe(pfad, self.projekt.exportiere_sofa, name, pfad)

    def _exportiere_gltf(self):
        """Mit der Karte, die gerade zu sehen ist."""
        if self.projekt.raum is None:
            self._melde(_t("Ein 3D-Modell braucht einen Raum."))
            return
        angaben, e = {}, self.projekt.ergebnisse.get(self._ergebnis)
        if e is not None and (e.flaeche or e.schnitt) and self.projekt.ist_aktuell(self._ergebnis):
            groesse, band_hz = self.groesse.currentData(), self._band_hz()
            namen = zugehoerige(self.projekt, self._ergebnis)
            angaben = {"ergebnisse": namen, "groesse": groesse, "band_hz": band_hz}
            angaben["bewertung"] = self._bewertung()
        pfad = self._frage_ziel(
            _t("3D-Modell speichern"), self.projekt.name, ".glb", _t("3D-Modell (*.glb)")
        )
        self._schreibe(pfad, self.projekt.exportiere_gltf, pfad, **angaben)

    def _frage_ergebnis(self, titel: str, daten: type = object) -> str | None:
        """Ein aktuelles Ergebnis mit solchen Daten; fragt nur, wenn es mehrere gibt."""
        ergebnisse = self.projekt.ergebnisse
        namen = [
            n for n in ausgabe.aktuelle(self.projekt) if isinstance(ergebnisse[n].daten, daten)
        ]
        if not namen:
            was = ""
            if daten is Impulsantwort:
                was = _t(" mit dem Verfahren „{verfahren}“", verfahren=VERFAHREN["impulsantwort"])
            text = _t("Dafür braucht es ein aktuelles Ergebnis{was}. Bitte erst rechnen.", was=was)
            if daten is Impulsantwort and any(
                e.verfahren == "impulsantwort" and not e.mit_rohdaten for e in ergebnisse.values()
            ):
                text += "\n\n" + OHNE_ROHDATEN
            self._melde(text)
            return None
        if len(namen) == 1:
            return namen[0]
        vorne = namen.index(self._ergebnis) if self._ergebnis in namen else 0
        name, ok = QInputDialog.getItem(self, titel, _t("Ergebnis:"), namen, vorne, False)
        return name if ok else None

    def _frage_ziel(self, titel: str, name: str, endung: str, filter_: str) -> Path | None:
        ordner = self.pfad.parent if self.pfad else Path()
        vorschlag = str(ordner / (_dateinamen([name])[0] + endung))
        pfad, _ = QFileDialog.getSaveFileName(self, titel, vorschlag, filter_)
        if not pfad:
            return None
        return Path(pfad if Path(pfad).suffix.lower() == endung else pfad + endung)

    def _schreibe(self, ziel: Path | None, aufgabe, *werte, warte=warte_auf, **angaben):
        if ziel is None:
            return
        try:
            warte(self, _t("Wird gespeichert: {name}", name=ziel.name), aufgabe, *werte, **angaben)
        except (OSError, ValueError, ImportError) as fehler:
            self._melde_datei(_t("Das Speichern ist fehlgeschlagen"), ziel, fehler)
        else:
            self.statusBar().showMessage(_t("Gespeichert: {ziel}", ziel=ziel))

    # Rechnen

    def _zeige_erklaerung(self):
        text = erklaerungen.zur_verfahrenswahl(self.verfahren.currentData())
        offen = sum(not s.zugewiesen for s in bearbeiten.schichten(self.projekt.raum).values())
        if offen and self.verfahren.currentData() != "direktschall":
            text += _t(
                "\n\nAchtung: {offen} Materialien nicht zugewiesen, es gelten Platzhalter.",
                offen=offen,
            )
        if self.verfahren.currentData() != "direktschall":
            if leer := besetzung.blanke(self.projekt):
                text += _t(
                    "\n\nAchtung, ohne Stühle und Publikum gerechnet: {namen}. "
                    "Ändern: Fläche anklicken, dann „Besetzung“.",
                    namen=_reihe(leer),
                )
        if self.verfahren.currentData() in {*MIT_STRAHLEN, "alle"} and (
            nachhall := self._nachhallhinweis()
        ):
            text += f"\n\n{nachhall}"
        if aussen := self._ausserhalb(self.projekt):
            text += _t(
                "\n\nAchtung, außerhalb des Raums: {values}.", values=_reihe(list(aussen.values()))
            )
        fehlt = self._fehlt()
        if fehlt:
            text += _t("\n\nZum Rechnen fehlt noch:\n") + "\n".join(f"• {was}" for was in fehlt)
        self._erklaerung.setText(text)
        frei = self.rechnung is None
        self.knopf.setEnabled(not fehlt or not frei)
        self.genauigkeit.setEnabled(
            frei and self.verfahren.currentData() in {*MIT_STRAHLEN, "alle"}
        )

    def _rechne_oder_brich_ab(self):
        if self.rechnung is not None:
            # Der zweite Klick eines Doppelklicks soll nicht gleich wieder abbrechen
            if time.monotonic() - self._gedrueckt_s > QApplication.doubleClickInterval() / 1000:
                self.brich_ab()
            return
        self.eigenschaften.uebernimm_eingabe()
        if self._auch_ausserhalb() and self._auch_blank():
            self.rechne()
            self._gedrueckt_s = time.monotonic()

    def _auch_ausserhalb(self, alle: bool | None = None) -> bool:
        """Fragt nach, wenn etwas ausserhalb des Raums liegt; die Werte dort sind wertlos.

        alle: ob alle Varianten gerechnet werden; ohne Angabe wie im Fenster gewaehlt.
        """
        if alle is None:
            alle = self._rechnet_alle()
        texte = []
        for p in self.staende() if alle else [self.projekt]:
            if aussen := list(self._ausserhalb(p).values()):
                texte.append((_t("In „{name}“: ", name=p.name) if alle else "") + _reihe(aussen))
        if not texte:
            return True
        frage = (
            _t("Das liegt außerhalb des Raums:\n\n")
            + "\n".join(texte)
            + _t(
                "\n\n"
                "Werte an diesen Plätzen und von diesen Lautsprechern sind nicht brauchbar. "
                "Trotzdem rechnen?"
            )
        )
        return Meldung.question(self, PROGRAMM, frage) == Meldung.StandardButton.Yes

    def _auch_blank(self) -> bool:
        """Fragt einmal je Flaeche nach, wenn unter dem Publikum blanker Boden gerechnet wuerde."""
        if self.verfahren.currentData() == "direktschall":
            return True
        alle = self._rechnet_alle()
        neu = {
            (p.name, n): (_t("In „{name}“: ", name=p.name) if alle else "") + n
            for p in (self.staende() if alle else [self.projekt])
            for n in besetzung.blanke(p)
            if (p.name, n) not in self._blank_bestaetigt
        }
        if not neu:
            return True
        frage = _t(
            "Hier rechnet Akufora mit dem blanken Boden, ohne Stühle und Publikum:\n\n{namen}\n\n"
            "Das gilt nur für den leeren Saal. Besetzt ist der Nachhall meist deutlich kürzer. "
            "Zum Ändern die Fläche anklicken und unter Eigenschaften die „Besetzung“ wählen.\n\n"
            "Trotzdem rechnen?",
            namen="\n".join(neu.values()),
        )
        if Meldung.question(self, PROGRAMM, frage) != Meldung.StandardButton.Yes:
            return False
        self._blank_bestaetigt |= neu.keys()
        return True

    def _gewaehlte_orte(self, projekt: Projekt) -> list[tuple[str, dict]]:
        """Name und Angaben je Ort; Sammelwahlen meinen alle Orte des genannten Stands."""
        wahl, orte = self.ort.currentData(), []
        if not {"alle_flaechen", "alle_orte"} & wahl.keys():
            return [(self.ort.currentText(), wahl)]
        if "alle_orte" in wahl and projekt.punkte_m:
            orte.append((_t("Hörplätze"), {}))
        orte += [(name, {"flaeche": name}) for name in projekt.publikum]
        if "alle_orte" in wahl:
            orte += [(name, {"schnitt": name}) for name in projekt.schnitte]
        return orte

    def rechne(self):
        """Startet die Rechnung mit den Einstellungen im Fenster.

        Bei mehreren auf einmal bleibt, was schon aktuell ist, und Unmoegliches wird ausgelassen.
        """
        verfahren = self.verfahren.currentData()
        alle = self._rechnet_alle()
        staende = [self.projekt]
        if alle:
            staende += [p for p in self.staende() if p is not self.projekt]
        wuensche = [
            (p, art, ort, wo)
            for art in (ALLE_VERFAHREN if verfahren == "alle" else (verfahren,))
            for p in staende
            for ort, wo in self._gewaehlte_orte(p)
        ]
        schlange, unmoeglich = [], {}
        for p, art, ort, wo in wuensche:
            name, angaben = self._ergebnisname(art, ort, wo), {"verfahren": art, **wo}
            if art in MIT_STRAHLEN:
                angaben["strahlen"] = self.genauigkeit.currentData()
            try:
                genau = self._rechenangaben(p, angaben)
            except ValueError as fehler:
                wer = _t("„{name}“", name=name) + (_t(" in „{name}“", name=p.name) if alle else "")
                unmoeglich.setdefault(fehlertext(fehler), []).append(wer)
                continue
            e = p.ergebnisse.get(name) if len(wuensche) > 1 else None
            fertig = e is not None and p.ist_aktuell(name) and p.im_jetzigen_raster(name)
            if not fertig or not _passt(e, genau):
                schlange.append((p, name, angaben))
        if unmoeglich and not self._auch_ohne(unmoeglich, len(wuensche), bool(schlange)):
            return
        if not schlange:
            self.statusBar().showMessage(_t("Alles ist schon gerechnet und aktuell"), 5000)
        elif self._auch_gross(schlange):
            self._starte(schlange)

    def _ergebnisname(self, art: str, ort: str, wo: dict) -> str:
        """Verfahren und Ort; ist das Ergebnis schon in der anderen Sprache da, dessen Name."""
        orte = [ort] if wo else schreibweisen(ort)  # Flaechen und Ebenen heissen, wie sie heissen
        namen = [f"{v}: {o}" for v in schreibweisen(VERFAHREN[art]) for o in orte]
        vorhanden = {name for p in self.staende() for name in p.ergebnisse}
        return next((name for name in namen if name in vorhanden), namen[0])

    def _auch_ohne(self, unmoeglich: dict[str, list[str]], gesamt: int, rest: bool) -> bool:
        """Nennt, was sich nicht rechnen laesst (Grund -> Namen), und fragt, ob der Rest soll."""
        if gesamt == 1:
            self._melde(next(iter(unmoeglich)))
            return False
        text = _t("Das lässt sich nicht rechnen:\n\n") + "\n\n".join(
            f"{_reihe(wer)}:\n{grund}" for grund, wer in unmoeglich.items()
        )
        if not rest:
            self._melde(text)
            return False
        frage = text + _t("\n\nDas auslassen und das Übrige rechnen?")
        return Meldung.question(self, PROGRAMM, frage) == Meldung.StandardButton.Yes

    def _auch_gross(self, schlange: list[tuple[Projekt, str, dict]]) -> bool:
        """Fragt nach, wenn die Ergebnisse den Arbeitsspeicher fuellen koennten."""
        plaetze, bytes_ = {}, 0
        for p, _, angaben in schlange:
            orte = {k: angaben[k] for k in ("flaeche", "schnitt") if k in angaben}
            anzahl = len(p._ort(**{"flaeche": None, "schnitt": None, **orte}).punkte_m if orte
                         else p.punkte_m)  # fmt: skip
            plaetze[id(p), *orte.items()] = anzahl  # mehrere Verfahren zaehlen denselben Platz
            bytes_ += anzahl * bytes_je_platz(p, angaben["verfahren"])
        if bytes_ < GROSS_BYTES:
            return True
        frage = _t(
            "Das sind {values} Plätze. Die Ergebnisse brauchen rund {bytes} GB "
            "Arbeitsspeicher und machen auch die Projektdatei groß; die Rechnung kann sehr "
            "lange dauern.\n\nEin gröberes Raster ist meist genau genug. Trotzdem rechnen?",
            values=_anzahl(sum(plaetze.values())),
            bytes=zahlentext(f"{bytes_ / 1e9:.0f}"),
        )
        knopf = Meldung.StandardButton
        wahl = Meldung.question(self, PROGRAMM, frage, knopf.Yes | knopf.No, knopf.No)
        return wahl == knopf.Yes

    def _rechne_gezeigtes_neu(self):
        if self._ergebnis in self.projekt.ergebnisse:
            self.rechne_neu([self._ergebnis])

    def _rechne_veraltete_neu(self):
        self.rechne_neu(self._veraltete())

    def _rechne_alle_neu(self):
        self.rechne_neu(list(self.projekt.ergebnisse))

    def rechne_neu(self, namen: list[str]):
        """Rechnet vorhandene Ergebnisse noch einmal, jedes mit seinen eigenen Einstellungen.

        Was sich nicht mehr rechnen laesst, etwa weil es die Flaeche nicht mehr gibt, wird genannt
        und bleibt, wie es ist.
        """
        auftraege = [(self.projekt, name) for name in namen]
        self._rechne_wieder(auftraege, _t("Das lässt sich nicht neu berechnen:\n\n"))

    def rechne_offene(self):
        """Startet, was beim Weitergeben ohne Ergebnisse uebrig blieb, in allen Varianten."""
        staende = [self.projekt, *(p for p in self.staende() if p is not self.projekt)]
        auftraege = [(p, name) for p in staende for name in p.noch_zu_rechnen()]
        self._rechne_wieder(auftraege, _t("Das lässt sich nicht rechnen:\n\n"))

    def _rechne_wieder(self, auftraege: list[tuple[Projekt, str]], kopf: str):
        if self.rechnung is not None or not auftraege:
            return
        self.eigenschaften.uebernimm_eingabe()
        stumm = _t("Zum Rechnen fehlt ein Lautsprecher, der nicht stumm ist.")
        if not any(p.aktive_quellen() for p, _ in auftraege):
            self._melde(stumm)
            return
        schlange, fehler = [], []
        for p, name in auftraege:
            try:
                angaben = p.rechenangaben(name)
                self._rechenangaben(p, angaben)
                if not p.aktive_quellen():
                    raise ValueError(stumm)
            except ValueError as grund:
                wer = name if p is self.projekt else self._wer(p, name)
                fehler.append(_t("„{name}“: {grund}", name=wer, grund=fehlertext(grund)))
            else:
                schlange.append((p, name, angaben))
        if fehler:
            self._melde(kopf + "\n\n".join(fehler))
        andere = any(p is not self.projekt for p, *_ in schlange)
        if schlange and self._auch_ausserhalb(alle=andere) and self._auch_gross(schlange):
            self._starte(schlange)

    def _rechenangaben(self, projekt: Projekt, angaben: dict) -> dict:
        """Parameter fuer diesen Stand; ValueError, wenn er sich so nicht rechnen laesst."""
        orte = {k: angaben[k] for k in ("flaeche", "schnitt") if k in angaben}
        for ort in orte.values():
            if ort not in projekt.publikum and ort not in projekt.schnitte:
                raise ValueError(_t("„{ort}“ gibt es in diesem Stand nicht.", ort=ort))
        if not orte and not projekt.punkte_m:
            raise ValueError(_t("Es gibt keine Hörplätze."))
        pruefe_abstand(projekt, **orte)
        if angaben["verfahren"] in GESCHLOSSEN and (fehler := self._raumfehler(projekt.raum)):
            raise ValueError(
                _t("Dieses Verfahren braucht eine geschlossene Raumhülle:\n\n") + _kurz(fehler)
            )
        if angaben["verfahren"] in MIT_STRAHLEN:
            return {**angaben, "radius_m": empfangsradius_m(projekt, **orte)}
        return angaben

    def _starte(self, schlange: list[tuple[Projekt, str, dict]]):
        self._warteschlange, self._gesamt, self._misslungen = schlange, len(schlange), []
        self._gesamtstart = time.monotonic()
        self._starte_naechste()

    def _starte_naechste(self):
        """Beginnt die naechste moegliche Rechnung; danach folgt der Abschluss."""
        while self._warteschlange:
            projekt, name, angaben = self._warteschlange.pop(0)
            try:
                # Erst jetzt: Der Stand kann sich seit dem Druck auf den Knopf geaendert haben
                self.rechnung = Rechnung(projekt, name, **self._rechenangaben(projekt, angaben))
            except (ValueError, OSError, MemoryError) as fehler:
                knapp = _t("Der Arbeitsspeicher reicht für diese Rechnung nicht aus.")
                grund = knapp if isinstance(fehler, MemoryError) else fehlertext(fehler)
                self._misslungen.append(f"{self._wer(projekt, name)}: {grund}")
                continue
            self._beginne_lauf()
            return
        self._schliesse_ab()

    def _schliesse_ab(self):
        """Meldet alles Misslungene auf einmal: Vorher hielte die Meldung den Rest auf."""
        fertig = self._gesamt - len(self._misslungen)
        if self._gesamt > 1:
            dauer = dauertext(time.monotonic() - self._gesamtstart)
            text = _t(
                "{fertig} von {gesamt} Rechnungen fertig nach {dauer}",
                fertig=fertig,
                gesamt=self._gesamt,
                dauer=dauer,
            )
            self.statusBar().showMessage(text)
            QApplication.alert(self)
        if self._misslungen:
            kopf = _t("{text}. Nicht gelungen:\n\n", text=text) if self._gesamt > 1 else ""
            misslungen, self._misslungen = self._misslungen, []
            self._melde(kopf + _kurz(misslungen))

    def _wer(self, projekt: Projekt, name: str) -> str:
        return name + (_t(" in „{name}“", name=projekt.name) if len(self.staende()) > 1 else "")

    def _beginne_lauf(self):
        self._start = time.monotonic()
        self._zeige_lauf(True)
        self._rechendock.show()  # dort stehen der Fortschritt und der Knopf zum Abbrechen
        self._takt.start()

    def brich_ab(self):
        self._takt.stop()
        self.rechnung.brich_ab()
        self.rechnung, self._warteschlange = None, []
        self._zeige_lauf(False)
        self.statusBar().showMessage(_t("Abgebrochen"), 5000)

    def _zeige_rechenknopf(self):
        self.knopf.setIcon(
            symbol("abbrechen" if self.knopf.text() == _t("Abbrechen") else "rechnen")
        )

    def _zeige_lauf(self, laeuft: bool):
        self.knopf.setText(_t("Abbrechen") if laeuft else _t("Rechnen"))
        self._zeige_rechenknopf()
        self.knopf.setEnabled(True)  # nach dem Lauf entscheidet `_zeige_erklaerung`
        self._balken.setVisible(laeuft)
        self._stand_text.clear()
        self._rechenform.setRowVisible(self._stand_text, laeuft)
        self._zeige_anteil(None)
        self._wachhalter.halte(laeuft)
        for auswahl in (
            self.rechenstand, self.verfahren, self.ort, self.raster, self.genauigkeit,
        ):  # fmt: skip
            auswahl.setEnabled(not laeuft)
        self._schalte_neurechnen()
        if not laeuft:
            self._zeige_erklaerung()

    def _zeige_anteil(self, anteil: float | None):
        """Balken in Prozent; None laesst ihn nur laufen."""
        self._balken.setMaximum(0 if anteil is None else 100)
        self._balken.setValue(0 if anteil is None else round(100 * anteil))

    def _frage_ab(self):
        dauer = time.monotonic() - self._start
        rechnung, was = self.rechnung, self.rechnung.name
        if isinstance(rechnung, Rechnung):
            was = self._wer(rechnung.projekt, was)
        try:
            ergebnis = rechnung.abfrage()
        except (RuntimeError, MemoryError) as fehler:
            if isinstance(fehler, MemoryError):  # beim Abholen, der Prozess lebt vielleicht noch
                rechnung.brich_ab()
                fehler = _t("Der Arbeitsspeicher reicht für dieses Ergebnis nicht aus.")
            self._beende_rechnung()
            if isinstance(rechnung, Reportlauf | Anpassungslauf | Einflusslauf | Filmlauf):
                self._melde(
                    _t("{was}: fehlgeschlagen\n\n{fehler}", was=was, fehler=fehlertext(fehler))
                )
                return
            self._misslungen.append(
                _t("{was}: fehlgeschlagen\n{fehler}", was=was, fehler=fehlertext(fehler))
            )
            self._starte_naechste()
            return
        if ergebnis is None:
            schritt, anteil = rechnung.stand
            schritt = kerntext(schritt)
            if anteil is not None:
                schritt += f" {100 * anteil:.0f} %"
            self._zeige_anteil(anteil)
            schritt = _t("{schritt}, läuft", schritt=schritt) if schritt else _t("läuft")
            if isinstance(rechnung, Rechnung) and self._gesamt > 1:
                was = _t(
                    "{gesamt} von {gesamt2}: {was}",
                    gesamt=self._gesamt - len(self._warteschlange),
                    gesamt2=self._gesamt,
                    was=was,
                )
            self._stand_text.setText(
                _t(
                    "{was}\n{schritt} seit {dauer}",
                    was=was,
                    schritt=schritt,
                    dauer=dauertext(dauer),
                )
            )
            return
        self._beende_rechnung()
        if isinstance(rechnung, Reportlauf):
            self._biete_an(ergebnis)
            return
        if isinstance(rechnung, Anpassungslauf):
            self._zeige_anpassung(rechnung, ergebnis)
            return
        if isinstance(rechnung, Einflusslauf):
            self._zeige_fertigen_einfluss(ergebnis)
            return
        if isinstance(rechnung, Filmlauf):
            QApplication.alert(self)
            Film(ergebnis, rechnung.projekt.name, self).exec()
            return
        try:
            self._zeige_fertiges(rechnung)
            dauer = zahlentext(f"{dauer:.1f}")
            self.statusBar().showMessage(_t("{was}: fertig nach {dauer} s", was=was, dauer=dauer))
        finally:  # Ein Fehler beim Zeichnen soll die uebrigen Rechnungen nicht aufhalten
            self._starte_naechste()

    def _zeige_fertiges(self, rechnung: Rechnung):
        self.geaendert = True
        self._zeige_titel()
        if rechnung.projekt is self.projekt:
            self._ergebnis = rechnung.name
            self._fuelle_baum()
            self.zeige_ergebnis(rechnung.name)
        else:  # ein anderer Stand, vielleicht der, mit dem verglichen wird
            self._zeichne_karte()
            self._fuelle_tabelle()
        self._frische_kennwerte_auf()
        self._frische_bilder_auf()
        self.sichere()  # Eine lange Rechnung ist mehr wert als zwei Minuten Arbeit

    def _biete_an(self, pfad: Path):
        self.statusBar().showMessage(_t("Gespeichert: {pfad}", pfad=pfad))
        wahl = Meldung.question(
            self, PROGRAMM, _t("Der Report ist fertig:\n{pfad}\n\nÖffnen?", pfad=pfad)
        )
        if wahl == Meldung.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(pfad)))

    def _beende_rechnung(self):
        self._takt.stop()
        self.rechnung = None
        self._zeige_lauf(False)

    def _zeige_fehlerbericht(self):
        pfad = hilfe.fehlerbericht()
        if pfad.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(pfad)))
            self.statusBar().showMessage(_t("Fehlerbericht: {pfad}", pfad=pfad))
        else:
            self.statusBar().showMessage(_t("Bisher gibt es keinen Fehlerbericht"), 10_000)

    def _zeige_kenngroessen(self):
        """Bleibt neben dem Fenster offen, damit man beim Lesen der Karte nachschlagen kann."""
        if self._kenngroessen is None:
            self._kenngroessen = Kenngroessenfenster(VERFAHREN, self)
        self._kenngroessen.zeige(self.groesse.currentData())
        self._kenngroessen.show()
        self._kenngroessen.raise_()
        self._kenngroessen.activateWindow()

    def _zeige_ueber(self):
        meldung = Meldung(parent=self)
        meldung.setWindowTitle(_t("Über {programm}", programm=PROGRAMM))
        meldung.setText(hilfe.ueber_text())
        meldung.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        meldung.exec()

    def _melde(self, text: str):
        Meldung.warning(self, PROGRAMM, text)

    def _melde_datei(self, text: str, pfad: str | Path, fehler: Exception):
        self._melde(f"{text}:\n{pfad}\n\n{fehlertext(fehler, pfad)}")


def _passt(ergebnis: Ergebnis, angaben: dict) -> bool:
    """Ob ein Ergebnis mit diesen Angaben gerechnet ist."""
    fest = {"verfahren": ergebnis.verfahren, "flaeche": ergebnis.flaeche}
    fest["schnitt"] = ergebnis.schnitt
    gerechnet = {**ergebnis.angaben, **fest}
    return all(gerechnet.get(k) == wert for k, wert in angaben.items())


def _menuetext(name: str) -> str:
    """Name in einem Menue: gekuerzt, und & ist dort keine Tastenmarke."""
    return (name if len(name) <= 30 else name[:29] + "…").replace("&", "&&")


def _anzahl(zahl: int, genau: bool = True) -> str:
    """Mit Tausenderpunkt; geschaetzte Zahlen auf zwei Stellen gerundet."""
    if not genau and zahl >= 100:
        zahl = round(zahl, 2 - len(str(zahl)))
    return zahlentext(f"{zahl:,}")


def _reihe(texte: list[str], hoechstens: int = 5) -> str:
    mehr = (
        _t(" und {texte} weitere", texte=len(texte) - hoechstens) if len(texte) > hoechstens else ""
    )
    return ", ".join(texte[:hoechstens]) + mehr


def _sicherungstext(fund: sicherung.Fund) -> str:
    text = _t(
        "Akufora wurde nicht richtig beendet. Ungespeicherte Änderungen an „{wert}“ "
        "sind gesichert, Stand {zeit:%d.%m.%Y, %H:%M} Uhr.",
        wert=fund.name or _t("Projekt"),
        zeit=fund.zeit,
    )
    if fund.pfad is not None:
        text += _t("\n\nProjektdatei: {pfad}", pfad=fund.pfad)
    if fund.original_neuer:
        text += _t(
            "\nSie wurde seither geändert. Akufora überschreibt sie deshalb nicht, sondern fragt "
            "beim Speichern nach einem neuen Ort."
        )
    return text


def _oeffne_adresse(adresse: str):
    QDesktopServices.openUrl(QUrl(adresse))


def _materialname(material: Material) -> str:
    return material.eintrag.name if material.eintrag else _t("eigene Werte")


def _kurz(texte: list[str], hoechstens: int = 8) -> str:
    mehr = (
        [_t("… und {texte} weitere", texte=len(texte) - hoechstens)]
        if len(texte) > hoechstens
        else []
    )
    return "\n".join([*texte[:hoechstens], *mehr])


def _legendenzeile(farbe: str, text: str, anteil: float, groesster: float) -> QWidget:
    """Farbe, Wertebereich und der Anteil der Plaetze als Balken und Zahl."""
    zeile = QWidget()
    kasten, wort = Beschriftung(), Beschriftung(text)
    feld = QPixmap(28, 16)
    feld.fill(QColor(farbe))
    kasten.setPixmap(feld)
    reihe = QHBoxLayout(zeile)
    reihe.setContentsMargins(0, 0, 0, 0)
    reihe.addWidget(kasten)
    reihe.addWidget(wort, 1)
    prozent = "<1" if 0 < anteil < 0.005 else f"{100 * anteil:.0f}"
    zahl, balken = Beschriftung(f"{prozent} %"), Beschriftung()
    laenge = round(BALKEN_PX * anteil / groesster) if groesster else 0
    feld = QPixmap(BALKEN_PX, 10)
    feld.fill(QColor("transparent"))
    if laenge:
        maler = QPainter(feld)
        maler.fillRect(0, 0, laenge, 10, QColor("#8b939c"))
        maler.end()
    balken.setPixmap(feld)
    zeile.setToolTip(_t("Anteil der Plätze mit dieser Farbe"))
    reihe.addWidget(balken)
    reihe.addWidget(zahl)
    zahl.setFixedWidth(zahl.fontMetrics().horizontalAdvance("100 %") + 2)
    zahl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return zeile


def uebersetze_qt(app: QApplication) -> bool:
    """Texte und Zahlen von Qt in der Sprache der Oberflaeche, etwa "Abbrechen" in Dialogen."""
    if grundsprache() == "en":  # die eigenen Texte von Qt sind schon englisch
        QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom))
        return True
    uebersetzer = QTranslator(app)
    ordner = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    return uebersetzer.load("qtbase_de", ordner) and app.installTranslator(uebersetzer)


class _Trennstil(QProxyStyle):
    def pixelMetric(self, mass, option=None, teil=None):
        if mass == QStyle.PixelMetric.PM_DockWidgetSeparatorExtent:
            return TRENNER_PX
        return super().pixelMetric(mass, option, teil)


def verbreitere_trenner(fenster: QMainWindow) -> QProxyStyle | None:
    """Macht die Grenzen zwischen den Bereichen breit genug zum Anfassen.

    Unter macOS sind sie 1 px breit. Qt legt dort einen breiteren Streifen ueber die Nachbarn, der
    den Doppelpfeil zeigt, aber die 3D-Ansicht ist ein eigenes Fenster des Systems und liegt
    darueber: Der Klick landet bei ihr. Den Stil muss der Aufrufer behalten, Qt tut es nicht.
    """
    if fenster.style().pixelMetric(QStyle.PixelMetric.PM_DockWidgetSeparatorExtent) >= 4:
        return None
    stil = _Trennstil()
    fenster.setStyle(stil)  # gilt nur fuer das Fenster selbst, nicht fuer seinen Inhalt
    return stil


_gemeldet: dict[tuple, float] = {}  # Art und Stelle des Fehlers, wann zuletzt gemeldet
_meldung_offen = False


def _melde_fehler(art, fehler, verlauf):
    """Unerwartete Fehler: Das installierte Programm hat keine Konsole, also Datei und Meldung.

    Derselbe Fehler meldet sich nicht gleich noch einmal. Kommt er mit jeder Mausbewegung, liesse
    sich das Programm vor lauter Meldungen sonst nicht mehr bedienen, auch nicht zum Speichern.
    """
    global _meldung_offen
    stelle = traceback.extract_tb(verlauf)[-1:]
    kennzeichen = art, *((s.filename, s.lineno) for s in stelle)
    fenster = next((w for w in QApplication.topLevelWidgets() if isinstance(w, Fenster)), None)
    if time.monotonic() - _gemeldet.get(kennzeichen, -np.inf) < MELDEPAUSE_S:
        if fenster is not None:
            fenster.statusBar().showMessage(
                _t("Derselbe Fehler noch einmal. Einzelheiten: Hilfe → Fehlerbericht zeigen"),
                10_000,
            )
        return
    _gemeldet[kennzeichen] = time.monotonic()
    pfad = hilfe.fehlerbericht()
    text = "".join(traceback.format_exception(art, fehler, verlauf))
    hinweis = _t("Einzelheiten stehen in\n{pfad}", pfad=pfad)
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        with pfad.open("a", encoding="utf-8") as datei:
            datei.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
    except OSError:
        hinweis = text
    if sys.stderr is not None:
        sys.stderr.write(text)
    if _meldung_offen:
        return
    _meldung_offen = True
    try:
        Meldung.critical(
            QApplication.activeWindow() or fenster,  # ohne Fenster laege sie vielleicht dahinter
            PROGRAMM,
            _t(
                "Unerwarteter Fehler: {fehler}\n\n{hinweis}",
                fehler=fehlertext(fehler),
                hinweis=hinweis,
            ),
        )
    finally:
        _meldung_offen = False
        _gemeldet[kennzeichen] = time.monotonic()


def fuehre_aus(argumente: list[str], app: Programm | None = None, startbild=None) -> int:
    """startbild: schon gezeigt, siehe `akufora_start`; verschwindet, sobald das Fenster da ist."""
    app = app or Programm(argumente)
    uebersetze_qt(app)
    einstellungen.wende_an()
    sys.excepthook = _melde_fehler
    if (symbol := symboldatei()) is not None:
        app.setWindowIcon(QIcon(str(symbol)))
    if startbild is not None:
        startbild.melde(_t("Fenster wird aufgebaut …"))
    from akufora.oberflaeche.ansicht3d import Ansicht3D

    fenster = Fenster(ansicht=Ansicht3D())
    fenster.stelle_aufteilung_her()
    fenster.show()
    if startbild is not None:
        startbild.close()  # vor der ersten Frage, sonst laege es darueber
    fenster.biete_sicherungen_an()
    if not app.wunsch.pfad and app.arguments()[1:]:
        app.wunsch.pfad = app.arguments()[1]
    app.wunsch.fenster = fenster
    app.wunsch.oeffne()
    return app.exec()
