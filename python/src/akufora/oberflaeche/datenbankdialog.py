# SPDX-License-Identifier: GPL-3.0-or-later
"""Benutzerdatenbank: viele Dateien auf einmal importieren, suchen, waehlen und loeschen."""

import warnings
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.benutzerdatenbank import Benutzerdatenbank
from akufora.materialien import enthaelt, lade_materialien
from akufora.oberflaeche.dialoge import OKTAVEN, _Dialog
from akufora.oberflaeche.felder import Auswahl, setze_groesse
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.rechnung import Importlauf
from akufora.sammelimport import Sammelergebnis
from akufora.texte import zahlentext

BEIDES = "Lautsprecher und/oder Materialien, auch gemischt in einer Datei"
OHNE = "ohne Angabe"
OFFEN_BIS = 40  # so viele Treffer zeigt der Baum aufgeklappt
SUCHPAUSE_MS = 200
KENNUNG = Qt.ItemDataRole.UserRole


@dataclass(frozen=True)
class Zeile:
    """Ein Eintrag; gruppen: Name der Ordnung -> Zweig, zu dem er darin gehoert."""

    kennung: str
    texte: tuple[str, ...]
    gruppen: dict[str, str]
    suchtext: str
    eigen: bool = True


def boxzeilen() -> list[Zeile]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # unlesbare Dateien fehlen in der Liste
        boxen = Benutzerdatenbank().lautsprecher()
    zeilen = []
    for kennung, a in boxen.items():
        von, bis = (zahlentext(f"{f:g}") for f in a["bereich_hz"])
        texte = (a["name"], f"{von} bis {bis} Hz", a["version"], a["originaldatei"])
        suchtext = " ".join((a["hersteller"], a["name"], a["originaldatei"], kennung))
        zeilen.append(Zeile(kennung, texte, {"Hersteller": a["hersteller"]}, suchtext))
    return zeilen


def materialzeilen() -> list[Zeile]:
    db = Benutzerdatenbank()
    eigene, zeilen = db.materialien(), []
    for e in {**lade_materialien(), **eigene}.values():
        alpha = e.material().absorptionsgrad
        texte = (e.name, *(zahlentext(f"{alpha[OKTAVEN[f]]:.2f}") for f in (125, 500, 2000)))
        suchtext = f"{e.name} {e.kategorie} {e.hersteller} {e.bemerkung} {e.kennung}"
        gruppen = {"Kategorie": e.kategorie, "Hersteller": e.hersteller}
        zeilen.append(Zeile(e.kennung, texte, gruppen, suchtext, e.kennung in eigene))
    return zeilen


class Datenbaum(QWidget):
    """Eintraege in Zweigen, mit Suche; Zweige, die nur anders geschrieben sind, sind einer."""

    gewaehlt = Signal()
    doppelt_geklickt = Signal()

    def __init__(self, was: str, koepfe: Iterable[str], ordnungen: Iterable[str], mehrere=False):
        """was: Name der Eintraege in der Mehrzahl; ordnungen: wonach sich Zweige bilden lassen."""
        super().__init__()
        self._was, self._zeilen, self._blaetter = was, {}, {}
        self.suche = QLineEdit(placeholderText="Suchen, auch mehrere Wörter")
        self.suche.setClearButtonEnabled(True)
        self.suche.setAccessibleName(f"{was} suchen")
        self.ordnung, self.herkunft = Auswahl(), Auswahl()
        for ordnung in ordnungen:
            self.ordnung.addItem(f"Nach {ordnung}", ordnung)
        self.ordnung.setAccessibleName("Ordnen nach")
        self.ordnung.setVisible(self.ordnung.count() > 1)
        for text, wert in (("Alle", None), ("Nur eigene", True), ("Nur mitgelieferte", False)):
            self.herkunft.addItem(text, wert)
        self.herkunft.setAccessibleName("Herkunft")
        self.baum = QTreeWidget()
        self.baum.setHeaderLabels(list(koepfe))
        self.baum.setAccessibleName(was)
        self.baum.setUniformRowHeights(True)  # bei tausenden Eintraegen deutlich schneller
        art = QAbstractItemView.SelectionMode
        self.baum.setSelectionMode(art.ExtendedSelection if mehrere else art.SingleSelection)
        kopf = self.baum.header()
        kopf.setStretchLastSection(False)
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.stand = QLabel(wordWrap=True)
        oben, alles = QHBoxLayout(), QVBoxLayout(self)
        alles.setContentsMargins(0, 0, 0, 0)
        oben.addWidget(self.suche, 1)
        oben.addWidget(self.ordnung)
        oben.addWidget(self.herkunft)
        alles.addLayout(oben)
        alles.addWidget(self.baum, 1)
        alles.addWidget(self.stand)
        self._pause = QTimer(self, singleShot=True, interval=SUCHPAUSE_MS)
        self._pause.timeout.connect(self.filtere)
        self.suche.textChanged.connect(lambda _: self._pause.start())
        self.suche.returnPressed.connect(self.filtere)
        self.ordnung.currentIndexChanged.connect(self._baue)
        self.herkunft.currentIndexChanged.connect(self.filtere)
        self.baum.itemSelectionChanged.connect(self.gewaehlt)
        self.baum.itemDoubleClicked.connect(
            lambda eintrag, _: eintrag.data(0, KENNUNG) and self.doppelt_geklickt.emit()
        )

    def setze(self, zeilen: list[Zeile]):
        self._zeilen = {z.kennung: z for z in zeilen}
        self.herkunft.setVisible(len({z.eigen for z in zeilen}) > 1)
        self._baue()

    def _baue(self, *_):
        ordnung, zweige = self.ordnung.currentData(), {}
        for zeile in self._zeilen.values():
            name = zeile.gruppen.get(ordnung, "").strip() or OHNE
            zweige.setdefault(name.casefold(), []).append((name, zeile))
        self._blaetter, aeste = {}, []  # vor dem Leeren, das schon neue Auswahl meldet
        self.baum.clear()
        for schluessel in sorted(zweige, key=lambda k: (k == OHNE, k)):
            namen = Counter(name for name, _ in zweige[schluessel])
            # Die haeufigste Schreibweise, bei Gleichstand nicht die in Grossbuchstaben
            name = max(sorted(namen), key=lambda n: (namen[n], not n.isupper()))
            zeilen = [zeile for _, zeile in zweige[schluessel]]
            ast = QTreeWidgetItem([name])
            ast.setFlags(Qt.ItemFlag.ItemIsEnabled)
            for zeile in sorted(zeilen, key=lambda z: (z.texte[0].casefold(), z.kennung)):
                blatt = QTreeWidgetItem(ast, list(zeile.texte))
                blatt.setData(0, KENNUNG, zeile.kennung)
                blatt.setToolTip(0, zeile.texte[0])
                self._blaetter[zeile.kennung] = blatt
            aeste.append(ast)
        self.baum.addTopLevelItems(aeste)
        for ast in aeste:
            ast.setFirstColumnSpanned(True)
        self.filtere()

    def filtere(self, *_):
        self._pause.stop()
        suchtext, herkunft = self.suche.text().strip(), self.herkunft.currentData()
        if self.herkunft.isHidden():
            herkunft = None
        passend = {
            k for k, z in self._zeilen.items()
            if herkunft in (None, z.eigen) and enthaelt(z.suchtext, suchtext)
        }  # fmt: skip
        self.baum.setUpdatesEnabled(False)
        for i in range(self.baum.topLevelItemCount()):
            ast, zahl = self.baum.topLevelItem(i), 0
            for j in range(ast.childCount()):
                blatt = ast.child(j)
                passt = blatt.data(0, KENNUNG) in passend
                blatt.setHidden(not passt)
                if not passt and blatt.isSelected():
                    blatt.setSelected(False)  # sonst gaelte ein unsichtbarer Eintrag
                zahl += passt
            name = ast.data(0, KENNUNG + 1) or ast.text(0)
            ast.setData(0, KENNUNG + 1, name)
            ast.setText(0, f"{name} ({zahl})")
            ast.setHidden(not zahl)
            ast.setExpanded(len(passend) <= OFFEN_BIS)
        self.baum.setUpdatesEnabled(True)
        alle = len(self._zeilen)
        if not alle:
            text = f"Noch keine {self._was} in der Datenbank."
        elif not passend:
            text = f"Keine {self._was} zu „{suchtext}“ gefunden. Kürzer oder anders suchen."
        elif len(passend) < alle:
            text = f"{len(passend)} von {alle} passen zur Suche"
        else:
            text = f"{alle} {self._was}"
        self.stand.setText(text)
        self.gewaehlt.emit()

    def kennungen(self) -> list[str]:
        """Die gewaehlten Eintraege in der Reihenfolge des Baums."""
        return [k for k, blatt in self._blaetter.items() if blatt.isSelected()]

    def waehle(self, kennung: str):
        if (blatt := self._blaetter.get(kennung)) is not None:
            blatt.parent().setExpanded(True)
            self.baum.setCurrentItem(blatt)
            self.baum.scrollToItem(blatt)


def _boxbaum(mehrere: bool = False) -> Datenbaum:
    koepfe = ("Lautsprecher", "Messdaten", "Version", "Datei")
    return Datenbaum("Lautsprecher", koepfe, ["Hersteller"], mehrere)


class Boxwahl(_Dialog):
    """Einen Lautsprecher aus der Benutzerdatenbank waehlen."""

    def __init__(self, eltern=None, suchtext: str = ""):
        super().__init__("Lautsprecher wählen", eltern)
        self.daten = _boxbaum()
        importieren = QPushButton("ZIP-Dateien importieren …")
        importieren.setToolTip(BEIDES)
        importieren.setAutoDefault(False)
        unten, alles = QHBoxLayout(), QVBoxLayout(self)
        unten.addWidget(importieren)
        unten.addWidget(self.knoepfe, 1)
        alles.addWidget(self.daten, 1)
        alles.addLayout(unten)
        setze_groesse(self, 720, 560)
        importieren.clicked.connect(self._importiere)
        self.daten.gewaehlt.connect(self._zeige)
        self.daten.doppelt_geklickt.connect(self.accept)
        self.daten.suche.setText(suchtext)
        self.daten.setze(boxzeilen())
        self.daten.suche.setFocus()

    @property
    def kennung(self) -> str | None:
        return next(iter(self.daten.kennungen()), None)

    def _zeige(self):
        ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(self.kennung is not None)

    def _importiere(self):
        if importiere_zip(self):
            self.daten.setze(boxzeilen())


class Datenbankfenster(QDialog):
    """Lautsprecher und Materialien ansehen, importieren und loeschen."""

    def __init__(self, eltern=None, seite: str = "Lautsprecher"):
        super().__init__(eltern)
        self.setWindowTitle("Datenbank")
        self.boxen = _boxbaum(mehrere=True)
        self.materialien = Datenbaum(
            "Materialien", ("Material", "125 Hz", "500 Hz", "2 kHz"),
            ["Kategorie", "Hersteller"], mehrere=True,
        )  # fmt: skip
        self._seiten = {"Lautsprecher": self.boxen, "Materialien": self.materialien}
        self.reiter = QTabWidget()
        for name, daten in self._seiten.items():
            self.reiter.addTab(daten, name)
            daten.gewaehlt.connect(self._zeige)
        self.reiter.setCurrentWidget(self._seiten[seite])
        self.zip = QPushButton("ZIP-Dateien importieren …")
        self.ordner = QPushButton("Ordner importieren …")
        self.zip.setToolTip(BEIDES)
        self.ordner.setToolTip(BEIDES)
        self.loeschen = QPushButton("Löschen …")
        zu = QPushButton("Schließen")
        self.angaben = QLabel(wordWrap=True)
        self.angaben.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.ort = QLabel(wordWrap=True)
        self.ort.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        unten, alles = QHBoxLayout(), QVBoxLayout(self)
        for knopf in (self.zip, self.ordner, self.loeschen, zu):
            knopf.setAutoDefault(False)  # Enter in der Suche soll nichts ausloesen
            unten.addWidget(knopf)
        unten.insertStretch(3, 1)
        alles.addWidget(self.reiter, 1)
        alles.addWidget(self.angaben)
        alles.addWidget(self.ort)
        alles.addLayout(unten)
        setze_groesse(self, 820, 620)
        self.reiter.currentChanged.connect(self._zeige)
        self.zip.clicked.connect(lambda: importiere_zip(self) and self.lade())
        self.ordner.clicked.connect(lambda: importiere_ordner(self) and self.lade())
        self.loeschen.clicked.connect(self._loesche)
        zu.clicked.connect(self.close)
        self.lade()

    def lade(self):
        self._boxangaben = Benutzerdatenbank().lautsprecher()
        self._stoffe = Benutzerdatenbank().alle_materialien()
        self.boxen.setze(boxzeilen())
        self.materialien.setze(materialzeilen())
        db = Benutzerdatenbank()
        dateien = [d for d in db.ordner.rglob("*") if d.is_file()] if db.ordner.exists() else []
        groesse = sum(d.stat().st_size for d in dateien)
        self.ort.setText(f"Gespeichert in {db.ordner} ({_groesse(groesse)})")
        self._zeige()

    def _loeschbar(self) -> list[str]:
        """Gewaehlte Eintraege ohne mitgelieferte Materialien."""
        kennungen = self.reiter.currentWidget().kennungen()
        if self.reiter.currentWidget() is self.boxen:
            return kennungen
        eigene = Benutzerdatenbank().materialien() if kennungen else {}
        return [k for k in kennungen if k in eigene]

    def _zeige(self, *_):
        daten = self.reiter.currentWidget()
        kennungen, loeschbar = daten.kennungen(), self._loeschbar()
        self.loeschen.setEnabled(bool(loeschbar))
        text = "Zum Löschen Einträge wählen, mehrere mit Umschalt- oder Strg-Taste."
        if len(kennungen) == 1:
            a = self._boxangaben[kennungen[0]] if daten is self.boxen else None
            e = None if a else self._stoffe[kennungen[0]]
            quelle, lizenz = (a["herkunft"], a["lizenz"]) if a else (e.herkunft, "")
            text = f"Quelle: {quelle}" + (f". Lizenz: {lizenz}" if lizenz else "")
            if e is not None and not loeschbar:
                text += ". Mitgeliefert, lässt sich nicht löschen"
        elif kennungen:
            text = f"{len(kennungen)} gewählt"
            if len(loeschbar) < len(kennungen):
                text += f", davon {len(loeschbar)} eigene. Mitgelieferte bleiben immer erhalten"
        self.angaben.setText(text)

    def _loesche(self):
        daten, kennungen = self.reiter.currentWidget(), self._loeschbar()
        namen = [daten._zeilen[k].texte[0] for k in kennungen]
        liste = "\n".join(namen[:8]) + (f"\nund {len(namen) - 8} weitere" if namen[8:] else "")
        frage = QMessageBox(
            QMessageBox.Icon.Warning, "Datenbank",
            f"{len(namen)} {'Eintrag' if len(namen) == 1 else 'Einträge'} aus der Datenbank "
            f"löschen?\n\n{liste}\n\nDas lässt sich nicht rückgängig machen. Projekte, die sie "
            "schon benutzen, haben eine eigene Kopie und bleiben unverändert.",
            parent=self,
        )  # fmt: skip
        rolle = QMessageBox.ButtonRole
        ja = frage.addButton("Löschen", rolle.DestructiveRole)
        nein = frage.addButton("Abbrechen", rolle.RejectRole)
        frage.setDefaultButton(nein)
        frage.setEscapeButton(nein)
        frage.exec()
        if frage.clickedButton() is not ja:
            return
        db = Benutzerdatenbank()
        try:
            if daten is self.boxen:
                db.entferne_lautsprecher(*kennungen)
            else:
                db.entferne_material(*kennungen)
        except (OSError, KeyError) as fehler:
            text = f"Nicht alles ließ sich löschen: {fehlertext(fehler)}"
            QMessageBox.warning(self, "Datenbank", text)
        self.lade()


def _groesse(zahl: int) -> str:
    mb = zahl / 1e6
    return zahlentext(f"{mb / 1000:.1f}") + " GB" if mb >= 1000 else f"{mb:.0f} MB"


# Importieren


def importiere_zip(eltern: QWidget) -> bool:
    """Fragt nach ZIP-Dateien; ob danach etwas Neues in der Datenbank sein kann."""
    pfade, _ = QFileDialog.getOpenFileNames(
        eltern, "Lautsprecher und/oder Materialien importieren", "",
        "ZIP und einzelne Dateien (*.zip *.csv *.sofa *.h5 *.json)",
    )  # fmt: skip
    return bool(pfade) and _importiere(pfade, eltern)


def importiere_ordner(eltern: QWidget) -> bool:
    ordner = QFileDialog.getExistingDirectory(
        eltern, "Ordner mit Lautsprechern und/oder Materialien wählen"
    )
    return bool(ordner) and _importiere([ordner], eltern)


def _importiere(pfade: list[str], eltern: QWidget) -> bool:
    dialog = Importdialog([Path(p) for p in pfade], eltern)
    dialog.exec()
    return dialog.gestartet


class Importdialog(QDialog):
    """Fragt nach den Einstellungen, zeigt den Fortschritt und zuletzt, was aufgenommen wurde."""

    def __init__(
        self, quellen: list[Path], eltern=None, starte: Callable[..., Importlauf] = Importlauf
    ):
        super().__init__(eltern)
        self.setWindowTitle("In die Datenbank importieren")
        self._quellen, self._starte = quellen, starte
        self.lauf: Importlauf | None = None
        self.gestartet = False
        self.ergebnis: Sammelergebnis | None = None
        namen = ", ".join(q.name for q in quellen[:4]) + (" …" if quellen[4:] else "")
        self.text = QLabel(
            f"{namen}\n\nAkufora sucht darin Lautsprecher (CSV, SOFA, HDF5) und Materialien (CSV, "
            "JSON), einzeln oder gemischt. Alles andere wird übergangen. Tausend Lautsprecher "
            "brauchen einige Minuten und rund 2 GB Speicherplatz.",
            wordWrap=True,
        )
        self.ersetzen = QCheckBox("Vorhandene Einträge ersetzen")
        self.ersetzen.setToolTip(
            "Sonst bleiben gleichnamige Einträge in der Datenbank, wie sie sind"
        )
        self.balken = QProgressBar(minimum=0, maximum=1000, visible=False)
        self.balken.setAccessibleName("Fortschritt")
        self.einzelheiten = QPlainTextEdit(readOnly=True, visible=False)
        self.einzelheiten.setAccessibleName("Einzelheiten")
        self.knopf, self.ende = QPushButton("Importieren"), QPushButton("Abbrechen")
        self.knopf.setDefault(True)
        self.ende.setAutoDefault(False)
        unten, alles = QHBoxLayout(), QVBoxLayout(self)
        unten.addStretch(1)
        unten.addWidget(self.knopf)
        unten.addWidget(self.ende)
        for teil in (self.text, self.ersetzen, self.balken, self.einzelheiten):
            alles.addWidget(teil)
        alles.addLayout(unten)
        setze_groesse(self, 560, 240)
        self._takt = QTimer(self, interval=100)
        self._takt.timeout.connect(self._frage_ab)
        self.knopf.clicked.connect(self._beginne)
        self.ende.clicked.connect(self.reject)

    def _beginne(self):
        self.gestartet = True
        self.lauf = self._starte(self._quellen, self.ersetzen.isChecked())
        self.knopf.hide()
        self.ersetzen.hide()
        self.balken.show()
        self.text.setText("Dateien werden gelesen …")
        self._takt.start()

    def _frage_ab(self):
        try:
            ergebnis = self.lauf.abfrage()
        except RuntimeError as fehler:
            self._schliesse_ab(f"Der Import ist nicht vollständig: {fehler}")
            return
        if ergebnis is None:
            datei, anteil = self.lauf.stand
            if datei:
                self.text.setText(f"Wird gelesen: {datei}")
                self.balken.setValue(round(1000 * (anteil or 0)))
            return
        self.ergebnis = ergebnis
        self._schliesse_ab(zusammenfassung(ergebnis))
        if texte := einzelheiten(ergebnis):
            self.einzelheiten.setPlainText(texte)
            self.einzelheiten.show()
            setze_groesse(self, 640, 420)

    def _schliesse_ab(self, text: str):
        self._takt.stop()
        self.lauf = None
        self.balken.hide()
        self.text.setText(text)
        self.ende.setText("Schließen")
        self.ende.setDefault(True)

    def reject(self):
        """Beendet auch einen laufenden Import; das X am Fenster fuehrt hierher."""
        if self.lauf is None:
            super().reject()
            return
        self.lauf.brich_ab()
        self._schliesse_ab(
            "Abgebrochen. Was bis dahin gelesen war, steht in der Datenbank. Derselbe Import noch "
            "einmal gestartet ergänzt den Rest."
        )


def zusammenfassung(e: Sammelergebnis) -> str:
    zeilen = [f"Neu in der Datenbank: {len(e.lautsprecher)} Lautsprecher und "
              f"{len(e.materialien)} Materialien."]  # fmt: skip
    if not (e.lautsprecher or e.materialien or e.vorhanden or e.fehler):
        zeilen = ["Darin sind keine Lautsprecher oder Materialien, die Akufora lesen kann."]
    if e.vorhanden:
        zeilen.append(f"Schon vorhanden und unverändert: {len(e.vorhanden)}.")
    if e.fehler:
        zeilen.append(f"Nicht lesbar: {len(e.fehler)}, Gründe unten.")
    if e.beilagen:
        zeilen.append(f"Übergangen, weil ohne Messdaten: {len(e.beilagen)}.")
    return "\n".join(zeilen)


def einzelheiten(e: Sammelergebnis) -> str:
    """Fehler zuerst, dann Hinweise, zuletzt uebergangene Dateien."""
    bloecke = [
        ("Nicht lesbar", [f"{datei}: {grund}" for datei, grund in e.fehler.items()]),
        ("Importiert, mit Hinweis",
         [f"{datei}: {'; '.join(texte)}" for datei, texte in e.hinweise.items()]),
        ("Übergangen", e.beilagen),
    ]  # fmt: skip
    return "\n\n".join("\n".join([f"{titel}:", *zeilen]) for titel, zeilen in bloecke if zeilen)
