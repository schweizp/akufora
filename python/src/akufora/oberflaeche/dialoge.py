# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialoge: Material waehlen, Rechtecksaal, Angaben zu Importen und zum Report."""

from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.benutzerdatenbank import Benutzerdatenbank, Vorhanden
from akufora.luft import Luft
from akufora.materialien import Eintrag, enthaelt
from akufora.oberflaeche import bearbeiten
from akufora.oberflaeche.felder import (
    Auswahl,
    Ganzzahlfeld,
    Tafel,
    Zahlenfeld,
    px,
    setze_groesse,
)
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.warten import warte_auf
from akufora.texte import zahlentext

LISTE_MAX = 30  # laengere Auswahllisten sind nicht mehr zu ueberblicken
OKTAVEN = {125: 8, 250: 11, 500: 14, 1000: 17, 2000: 20, 4000: 23}  # Hz -> Nummer der Terz
EINHEITEN = {"Meter": 1.0, "Zentimeter": 0.01, "Millimeter": 0.001, "Zoll": 0.0254, "Fuß": 0.3048}


def zahlenfeld(wert: float, von: float, bis: float, stellen=2, schritt=0.1, einheit="") -> (
    Zahlenfeld
):  # fmt: skip
    feld = Zahlenfeld(minimum=von, maximum=bis, decimals=stellen, singleStep=schritt)
    feld.setSuffix(f" {einheit}" if einheit else "")
    feld.setKeyboardTracking(False)  # erst die fertige Zahl zaehlt
    feld.setValue(wert)
    return feld


class _Dialog(QDialog):
    def __init__(self, titel: str, eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(titel)
        art = QDialogButtonBox.StandardButton
        self.knoepfe = QDialogButtonBox(art.Ok | art.Cancel)
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)


class Rechtecksaal(_Dialog):
    def __init__(self, eltern=None):
        super().__init__("Rechtecksaal anlegen", eltern)
        form = QFormLayout(self)
        self.masse = [zahlenfeld(w, 1, 200, schritt=0.5, einheit="m") for w in (20, 12, 6)]
        for text, feld in zip(("Länge", "Breite", "Höhe"), self.masse, strict=True):
            form.addRow(text, feld)
        form.addRow(self.knoepfe)

    def masse_m(self) -> tuple[float, ...]:
        return tuple(feld.value() for feld in self.masse)


class Luftangaben(_Dialog):
    """Temperatur, Feuchte und Druck der Luft im Saal."""

    def __init__(self, luft: Luft, eltern=None):
        super().__init__("Temperatur und Feuchte", eltern)
        self.temperatur = zahlenfeld(luft.temperatur_c, -30, 60, 1, 1, "°C")
        self.feuchte = zahlenfeld(luft.feuchte_prozent, 0, 100, 0, 5, "%")
        self.druck = zahlenfeld(luft.druck_kpa * 10, 500, 1100, 1, 10, "hPa")
        self.druck.setToolTip("Auf Meereshöhe rund 1013 hPa, je 100 m Höhe rund 12 hPa weniger")
        self.alle = QCheckBox("Gilt für alle Varianten")
        hinweis = "Trockene Luft dämpft hohe Töne stärker, die Temperatur bestimmt die Laufzeiten. "
        hinweis += "Vorhandene Ergebnisse sind nach einer Änderung veraltet."
        self._luft, self._felder = luft, (self.temperatur, self.feuchte, self.druck)
        self._vorher = [feld.value() for feld in self._felder]
        self._form = form = QFormLayout(self)
        form.addRow("Temperatur", self.temperatur)
        form.addRow("Relative Feuchte", self.feuchte)
        form.addRow("Luftdruck", self.druck)
        form.addRow(QLabel(hinweis, wordWrap=True))
        form.addRow(self.alle)
        form.setRowVisible(self.alle, False)
        form.addRow(self.knoepfe)
        self.setMinimumWidth(px(self, 420))

    def biete_varianten_an(self, gleich: bool):
        """Zeigt den Haken fuer alle Varianten; gleich: ob sie bisher uebereinstimmen."""
        self._form.setRowVisible(self.alle, True)
        self.alle.setChecked(gleich)

    def luft(self) -> Luft:
        """Unveraenderte Felder behalten ihren genauen Wert, sonst veralteten Ergebnisse."""
        genau = (self._luft.temperatur_c, self._luft.feuchte_prozent, self._luft.druck_kpa)
        teiler = (1, 1, 10)
        return Luft(*(
            alt if feld.value() == vorher else feld.value() / t
            for alt, feld, vorher, t in zip(genau, self._felder, self._vorher, teiler, strict=True)
        ))  # fmt: skip


class Objangaben(_Dialog):
    """OBJ-Dateien nennen weder ihre Einheit noch die Richtung nach oben."""

    def __init__(self, eltern=None):
        super().__init__("OBJ-Datei importieren", eltern)
        form = QFormLayout(self)
        self.einheit = _einheitswahl()
        self.y_oben = QCheckBox("y-Achse zeigt nach oben (statt z)")
        form.addRow("Eine Einheit ist ein", self.einheit)
        form.addRow(self.y_oben)
        form.addRow(self.knoepfe)


class Dxfangaben(_Dialog):
    """Einheit einer Zeichnung, die selbst keine nennt."""

    def __init__(self, datei: str, eltern=None):
        super().__init__(f"{datei} importieren", eltern)
        form = QFormLayout(self)
        self.einheit = _einheitswahl()
        hinweis = "Die Zeichnung nennt keine Einheit. Mit der falschen wird der Saal zu groß oder "
        hinweis += "zu klein; die Maße stehen nach dem Import unten im Fenster."
        form.addRow(QLabel(hinweis, wordWrap=True))
        form.addRow("Eine Einheit ist ein", self.einheit)
        form.addRow(self.knoepfe)


def _einheitswahl() -> Auswahl:
    wahl = Auswahl()
    for text, wert in EINHEITEN.items():
        wahl.addItem(text, wert)
    return wahl


class Boxangaben(_Dialog):
    """Name und Hersteller fehlen in SOFA-Dateien oft."""

    def __init__(self, datei: str, eltern=None):
        super().__init__(f"{datei} importieren", eltern)
        form = QFormLayout(self)
        self.name, self.hersteller = QLineEdit(), QLineEdit()
        form.addRow("Name", self.name)
        form.addRow("Hersteller", self.hersteller)
        form.addRow(QLabel("Leere Felder: Es gelten die Angaben der Datei."))
        form.addRow(self.knoepfe)


class Arrayangaben(_Dialog):
    def __init__(self, typen: dict[str, object], eltern=None):
        super().__init__("Line-Array einfügen", eltern)
        form = QFormLayout(self)
        self.typ = Typwahl(typen)
        self.anzahl = Ganzzahlfeld(minimum=1, maximum=64, value=8)
        self.hoehe = zahlenfeld(0.28, 0.05, 3, stellen=3, schritt=0.01, einheit="m")
        form.addRow("Element", self.typ.mit_knopf())
        form.addRow("Anzahl", self.anzahl)
        form.addRow("Höhe eines Elements", self.hoehe)
        hinweis = "Nötig sind die Messdaten eines einzelnen Elements, nicht die des ganzen Arrays."
        form.addRow(QLabel(hinweis, wordWrap=True))
        form.addRow(self.knoepfe)


class Subangaben(_Dialog):
    def __init__(self, typen: dict[str, object], eltern=None):
        super().__init__("Sub-Array einfügen", eltern)
        form = QFormLayout(self)
        self.typ, self.anordnung = Typwahl(typen), Auswahl()
        self.anordnung.addItem("Nebeneinander", "reihe")
        self.anordnung.addItem("Niere: zwei hintereinander", "niere")
        self.anzahl = Ganzzahlfeld(minimum=2, maximum=64, value=4)
        self.abstand = zahlenfeld(1.2, 0.1, 20, einheit="m")
        self.anordnung.currentIndexChanged.connect(
            lambda _: self.anzahl.setEnabled(self.anordnung.currentData() == "reihe")
        )
        form.addRow("Sub", self.typ.mit_knopf())
        form.addRow("Anordnung", self.anordnung)
        form.addRow("Anzahl", self.anzahl)
        form.addRow("Abstand der Mitten", self.abstand)
        form.addRow(self.knoepfe)


class Typwahl(Auswahl):
    """Messdaten einer Box. Eine grosse Datenbank steht nicht in der Liste, sondern im Dialog."""

    def __init__(self, typen: dict[str, object]):
        super().__init__()
        for text, typ in kurzliste(typen).items():
            self.addItem(text, typ)

    def frage(self):
        """Laesst in der Datenbank waehlen und zeigt die Wahl hier an."""
        if (kennung := frage_box(self)) is not None:
            self.nimm(beschriftung(kennung), kennung)

    def nimm(self, text: str, typ):
        if self.findText(text) < 0:
            self.addItem(text, typ)
        self.setCurrentIndex(self.findText(text))

    def mit_knopf(self) -> QWidget:
        """Die Auswahl und daneben der Knopf zur Datenbank."""
        rahmen, knopf = QWidget(), QPushButton("Datenbank …")
        knopf.setToolTip("Unter allen importierten Lautsprechern suchen")
        knopf.setAutoDefault(False)
        knopf.clicked.connect(self.frage)
        reihe = QHBoxLayout(rahmen)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(self, 1)
        reihe.addWidget(knopf)
        return rahmen


def kurzliste(typen: dict[str, object]) -> dict[str, object]:
    """Alles, solange es uebersichtlich ist, sonst ohne die Lautsprecher der Datenbank."""
    if len(typen) <= LISTE_MAX:
        return typen
    return {t: w for t, w in typen.items() if not isinstance(w, str)}  # Kennungen sind Texte


def beschriftung(kennung: str) -> str:
    """Wie ein Lautsprecher der Datenbank in den Auswahllisten heisst."""
    return next(t for t, k in bearbeiten.boxtypen().items() if k == kennung)


def frage_box(eltern: QWidget, suchtext: str = "") -> str | None:
    """Kennung eines Lautsprechers aus der Datenbank, None bei Abbruch."""
    from akufora.oberflaeche.datenbankdialog import Boxwahl  # benutzt selbst dieses Modul

    dialog = Boxwahl(eltern, suchtext)
    return dialog.kennung if dialog.exec() else None


class Reportangaben(_Dialog):
    """Was im Report steht. ergebnisse: Name und ob es noch zum Projekt passt."""

    def __init__(self, titel: str, ergebnisse: dict[str, bool], eltern=None):
        super().__init__("Report erstellen", eltern)
        form = QFormLayout(self)
        self.titel, self.bearbeiter = QLineEdit(titel), QLineEdit()
        self.sprache = Auswahl()
        self.sprache.addItem("Deutsch", "de")
        self.sprache.addItem("Englisch", "en")
        self.liste = QListWidget()
        for name, aktuell in ergebnisse.items():
            eintrag = QListWidgetItem(name if aktuell else f"{name} (veraltet)", self.liste)
            eintrag.setData(Qt.ItemDataRole.UserRole, name)
            eintrag.setCheckState(Qt.CheckState.Checked if aktuell else Qt.CheckState.Unchecked)
            if not aktuell:
                eintrag.setFlags(Qt.ItemFlag.NoItemFlags)
        self.flatterechos = QCheckBox("Flatterechos suchen (dauert bis zu einer Minute)")
        form.addRow("Titel", self.titel)
        form.addRow("Bearbeitet von", self.bearbeiter)
        form.addRow("Sprache", self.sprache)
        form.addRow("Ergebnisse", self.liste)
        form.addRow(self.flatterechos)
        form.addRow(self.knoepfe)
        setze_groesse(self, 480, 360)

    def ergebnisse(self) -> list[str]:
        eintraege = (self.liste.item(i) for i in range(self.liste.count()))
        return [
            e.data(Qt.ItemDataRole.UserRole)
            for e in eintraege
            if e.checkState() == Qt.CheckState.Checked
        ]

    def angaben(self) -> dict:
        """Parameter fuer `report.erstelle_report`."""
        return {
            "titel": self.titel.text().strip() or None,
            "bearbeiter": self.bearbeiter.text().strip(),
            "sprache": self.sprache.currentData(),
            "flatterechos": self.flatterechos.isChecked(),
        }


class Materialwahl(_Dialog):
    """Sucht in der mitgelieferten und der eigenen Materialdatenbank."""

    def __init__(self, schicht: str, eltern=None):
        super().__init__(f"Material für „{schicht}“", eltern)
        setze_groesse(self, 900, 560)
        self.suche = QLineEdit(placeholderText="Suchen, z. B. Vorhang")
        self.kategorie = Auswahl()
        self.hersteller = Auswahl()
        self.liste = Tafel(0, 2 + len(OKTAVEN))
        self.suche.setAccessibleName("Material suchen")
        self.kategorie.setAccessibleName("Kategorie")
        self.hersteller.setAccessibleName("Hersteller")
        self.liste.setAccessibleName("Materialien")
        koepfe = [f"{f} Hz" if f < 1000 else f"{f // 1000} kHz" for f in OKTAVEN]
        self.liste.setHorizontalHeaderLabels(["Material", "Kategorie", *koepfe])
        self.liste.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.liste.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.liste.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.liste.verticalHeader().hide()
        kopf = self.liste.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.herkunft = QLabel(wordWrap=True)
        importieren = QPushButton("Eigene Materialien importieren …")
        oben, unten, alles = QHBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        oben.addWidget(self.suche, 2)
        oben.addWidget(self.kategorie, 1)
        oben.addWidget(self.hersteller, 1)
        unten.addWidget(importieren)
        unten.addWidget(self.knoepfe, 1)
        alles.addLayout(oben)
        alles.addWidget(self.liste, 1)
        alles.addWidget(self.herkunft)
        alles.addLayout(unten)
        self._lade()
        self.suche.textChanged.connect(self._filtere)
        self.kategorie.currentIndexChanged.connect(self._filtere)
        self.hersteller.currentIndexChanged.connect(self._filtere)
        self.liste.itemSelectionChanged.connect(self._zeige_herkunft)
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())
        importieren.clicked.connect(self._importiere)
        self._zeige_herkunft()

    @property
    def eintrag(self) -> Eintrag | None:
        zeile = self.liste.currentRow()
        if zeile < 0 or not self.liste.selectedItems():
            return None
        return self._datenbank[self.liste.item(zeile, 0).data(Qt.ItemDataRole.UserRole)]

    def _lade(self):
        self._datenbank = {e.kennung: e for e in Benutzerdatenbank().alle_materialien().suche()}
        for wahl, alle, feld in (
            (self.kategorie, "Alle Kategorien", "kategorie"),
            (self.hersteller, "Alle Hersteller", "hersteller"),
        ):
            werte = {getattr(e, feld).strip() for e in self._datenbank.values()} - {""}
            with QSignalBlocker(wahl):
                wahl.clear()
                wahl.addItem(alle, None)
                for wert in sorted(werte, key=str.casefold):
                    wahl.addItem(wert, wert)
        self.hersteller.setVisible(self.hersteller.count() > 1)
        self.liste.setRowCount(len(self._datenbank))
        for i, e in enumerate(sorted(self._datenbank.values(), key=lambda e: e.name.casefold())):
            alpha = e.material().absorptionsgrad
            werte = [zahlentext(f"{alpha[nr]:.2f}") for nr in OKTAVEN.values()]
            for j, text in enumerate([e.name, e.kategorie, *werte]):
                self.liste.setItem(i, j, QTableWidgetItem(text))
            self.liste.item(i, 0).setData(Qt.ItemDataRole.UserRole, e.kennung)
        self._filtere()

    def _filtere(self):
        suchtext, kategorie = self.suche.text().strip(), self.kategorie.currentData()
        hersteller = self.hersteller.currentData()
        self._treffer = 0
        for i in range(self.liste.rowCount()):
            e = self._datenbank[self.liste.item(i, 0).data(Qt.ItemDataRole.UserRole)]
            text = f"{e.name} {e.kategorie} {e.hersteller} {e.bemerkung} {e.kennung}"
            passt = kategorie in (None, e.kategorie.strip()) and enthaelt(text, suchtext)
            passt = passt and hersteller in (None, e.hersteller.strip())
            self.liste.setRowHidden(i, not passt)
            self._treffer += passt
            if not passt and i == self.liste.currentRow():
                self.liste.setCurrentItem(None)  # sonst gaelte ein unsichtbares Material
        self._zeige_herkunft()

    def _zeige_herkunft(self):
        e = self.eintrag
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(e is not None)
        text = "Werte: Absorptionsgrad je Terz"
        if e is not None:
            von, bis = (zahlentext(f"{f:g}") for f in e.bereich_hz)
            text = f"Gemessen von {von} bis {bis} Hz. Quelle: {e.herkunft}"
            text += ", aus Oktaven übertragen" if e.aus_oktaven else ""
            text += f"\n{e.bemerkung}" if e.bemerkung else ""
        elif not self._treffer:
            text = self._keine_treffer()
        self.herkunft.setText(text)

    def _keine_treffer(self) -> str:
        suchtext, text = self.suche.text().strip(), "Kein Material gefunden"
        if suchtext:
            text += f" zu „{suchtext}“"
        if self.kategorie.currentData() is not None:
            text += f" in der Kategorie „{self.kategorie.currentText()}“"
        if self.hersteller.currentData() is not None:
            text += f" von „{self.hersteller.currentText()}“"
        return (
            f"{text}. Einen kürzeren oder anderen Suchbegriff versuchen, „Alle Kategorien“ wählen "
            "oder eigene Materialien importieren."
        )

    def _importiere(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, "Materialien importieren", "", "Materialien (*.csv *.json)"
        )
        if not pfad:
            return
        try:
            text = f"Materialien werden eingelesen: {Path(pfad).name}"
            warte_auf(self, text, Benutzerdatenbank().importiere_materialien, pfad)
        except Vorhanden as fehler:
            text = f"Nichts importiert: {fehler}. Jede Kennung darf es nur einmal geben."
            QMessageBox.warning(self, self.windowTitle(), text)
            return
        except (OSError, ValueError, KeyError) as fehler:
            text = f"Die Materialien lassen sich nicht importieren:\n{pfad}\n\n"
            QMessageBox.warning(self, self.windowTitle(), text + fehlertext(fehler, pfad))
            return
        self._lade()
