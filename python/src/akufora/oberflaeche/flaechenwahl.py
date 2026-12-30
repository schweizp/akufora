# SPDX-License-Identifier: GPL-3.0-or-later
"""Einzelne Raumflaechen auswaehlen, im 3D-Bild oder in der Liste, und in eine Schicht legen."""

from PySide6.QtCore import QItemSelectionModel, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
)

from akufora.geometrie import Raum
from akufora.oberflaeche.bearbeiten import ebene_teile, lagewort, schichten
from akufora.oberflaeche.felder import Auswahl, Formular, Tafel, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.sprache import flaechenname
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.texte import zahlentext

KOEPFE = (_t("Fläche"), _t("Schicht"), "m²", _t("Zeigt"), _t("Höhe"))
NUMMERN = Qt.ItemDataRole.UserRole


class Flaechenwahl(QDialog):
    """Bleibt neben dem Hauptfenster offen; das Fenster aendert den Raum und ruft `setze_raum`."""

    markiert = Signal(object)  # Nummern der gewaehlten Flaechen
    verschoben = Signal(object, str)  # Nummern und Name der Zielschicht

    def __init__(self, raum: Raum, schicht: str | None = None, eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(_t("Flächen umgruppieren"))
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.nummern: set[int] = set()
        self._raum: Raum | None = None
        hinweis = Beschriftung(
            _t(
                "Flächen im 3D-Bild anklicken oder in der Liste wählen, dann die Schicht angeben. "
                "Decken und verdeckte Flächen lassen sich in der Liste wählen oder nach dem "
                "Ausblenden der Schichten davor."
            ),
            wordWrap=True,
        )
        self.schicht = Auswahl()
        self.schicht.setAccessibleName(_t("Flächen dieser Schicht zeigen"))
        self.einzeln = QCheckBox(_t("Einzelne Teilflächen statt ganzer ebener Flächen"))
        self.einzeln.setToolTip(
            _t(
                "Etwa für eine Tür, die in derselben Ebene wie die Wand liegt. Modelle bestehen "
                "oft aus vielen Dreiecken, dann zählt jedes für "
                "sich."
            )
        )
        self.liste = Tafel(0, len(KOEPFE))
        self.liste.setAccessibleName(_t("Flächen"))
        self.liste.setHorizontalHeaderLabels(KOEPFE)
        self.liste.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        # Jeder Klick schaltet eine Zeile um, wie im 3D-Bild
        self.liste.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.liste.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.liste.verticalHeader().hide()
        kopf = self.liste.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.stand = Beschriftung(wordWrap=True)
        self.leeren = QPushButton(_t("Auswahl aufheben"))
        self.ziel = Auswahl()
        self.ziel.setEditable(True)
        self.ziel.setAccessibleName(_t("In diese Schicht legen"))
        self.ziel.setToolTip(_t("Eine vorhandene Schicht wählen oder einen neuen Namen eintragen"))
        self.ziel.lineEdit().setPlaceholderText(_t("Schicht wählen oder neu benennen"))
        self.knopf = QPushButton(_t("Verschieben"))
        fertig = QPushButton(_t("Schließen"))
        for knopf in (self.leeren, fertig):
            knopf.setAutoDefault(False)
        self.knopf.setDefault(True)
        auswahl, unten = QHBoxLayout(), QHBoxLayout()
        auswahl.addWidget(self.stand, 1)
        auswahl.addWidget(self.leeren)
        unten.addStretch(1)
        unten.addWidget(self.knopf)
        unten.addWidget(fertig)
        form = Formular()
        form.addRow(_t("Zeigen"), self.schicht)
        spalte = QVBoxLayout(self)
        spalte.addWidget(hinweis)
        spalte.addLayout(form)
        spalte.addWidget(self.einzeln)
        spalte.addWidget(self.liste, 1)
        spalte.addLayout(auswahl)
        ziel = Formular()
        ziel.addRow(_t("In Schicht"), self.ziel)
        spalte.addLayout(ziel)
        self.folge = Beschriftung(wordWrap=True)
        spalte.addWidget(self.folge)
        spalte.addLayout(unten)
        setze_groesse(self, 480, 620)
        self.setze_raum(raum)
        self.schicht.setCurrentIndex(max(0, self.schicht.findData(schicht)))
        self.schicht.currentIndexChanged.connect(self._fuelle)
        self.einzeln.toggled.connect(self._teile_neu)
        self.liste.itemSelectionChanged.connect(self._uebernimm)
        self.leeren.clicked.connect(lambda: self._setze(set()))
        self.ziel.currentTextChanged.connect(self._zeige_stand)
        self.knopf.clicked.connect(self._verschiebe)
        fertig.clicked.connect(self.close)
        self._fuelle()

    def setze_raum(self, raum: Raum | None):
        """Neuer Stand; die Auswahl bleibt, wenn es noch dieselben Flaechen sind."""
        if raum is self._raum:
            return
        alt, self._raum = self._raum, raum
        if raum is None:
            self.close()
            return
        gleich = alt is not None and len(alt.flaechen) == len(raum.flaechen) and all(
            a.ecken_m.shape == b.ecken_m.shape and (a.ecken_m == b.ecken_m).all()
            for a, b in zip(alt.flaechen, raum.flaechen, strict=True)
        )  # fmt: skip
        namen, gezeigt, ziel = list(schichten(raum)), self.schicht.currentData(), self.ziel
        with QSignalBlocker(self.schicht), QSignalBlocker(ziel):
            self.schicht.clear()
            self.schicht.addItem(_t("Alle Schichten"), None)
            for name in namen:
                self.schicht.addItem(name, name)
            self.schicht.setCurrentIndex(max(0, self.schicht.findData(gezeigt)))
            text = ziel.currentText()
            ziel.clear()
            ziel.addItems(namen)
            ziel.setCurrentIndex(ziel.findText(text, Qt.MatchFlag.MatchFixedString))
            ziel.setEditText(text)
        self._teile_neu(behalte=gleich)

    def _teile_neu(self, *_, behalte: bool = True):
        self._ganze = None if self.einzeln.isChecked() else ebene_teile(self._raum)
        self._fuelle()
        if not behalte:
            self._setze(set())

    def _teile(self) -> list:
        if self._ganze is not None:
            return self._ganze
        f = self._raum.flaechen
        return [[i] for i in sorted(range(len(f)), key=lambda i: -f[i].flaeche_m2)]

    def _fuelle(self, *_):
        gezeigt, flaechen = self.schicht.currentData(), self._raum.flaechen
        teile = [t for t in self._teile() if gezeigt in (None, flaechen[t[0]].material.name)]
        with QSignalBlocker(self.liste):
            self.liste.setRowCount(0)
            self.liste.setRowCount(len(teile))
            for zeile, teil in enumerate(teile):
                erste = flaechen[teil[0]]
                hoehen = [z for i in teil for z in flaechen[i].ecken_m[:, 2]]
                unten, oben = (zahlentext(f"{h:.1f}") for h in (min(hoehen), max(hoehen)))
                texte = (
                    flaechenname(erste.name)
                    if len(teil) == 1 and erste.name
                    else _t("Fläche {teil}", teil=teil[0] + 1),
                    erste.material.name,
                    zahlentext(f"{sum(flaechen[i].flaeche_m2 for i in teil):,.1f}"),
                    lagewort(erste),
                    f"{unten} m"
                    if unten == oben
                    else _t("{unten} bis {oben} m", unten=unten, oben=oben),
                )
                for spalte, text in enumerate(texte):
                    feld = QTableWidgetItem(text)
                    if spalte == 2:
                        feld.setTextAlignment(
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                        )
                    self.liste.setItem(zeile, spalte, feld)
                self.liste.item(zeile, 0).setData(NUMMERN, [int(i) for i in teil])
        self._zeige_auswahl()

    def _zeilen(self) -> list[set[int]]:
        zeilen = range(self.liste.rowCount())
        return [set(self.liste.item(z, 0).data(NUMMERN)) for z in zeilen]

    def _zeige_auswahl(self):
        """Hebt in der Liste hervor, was ganz gewaehlt ist."""
        wahl, art = self.liste.selectionModel(), QItemSelectionModel.SelectionFlag
        with QSignalBlocker(self.liste), QSignalBlocker(wahl):
            for zeile, nummern in enumerate(self._zeilen()):
                an = art.Select if nummern <= self.nummern else art.Deselect
                wahl.select(self.liste.model().index(zeile, 0), an | art.Rows)
        self.liste.viewport().update()
        self._zeige_stand()

    def _uebernimm(self):
        gewaehlt = {i.row() for i in self.liste.selectionModel().selectedRows()}
        nummern = set(self.nummern)
        for zeile, teil in enumerate(self._zeilen()):
            if zeile in gewaehlt:
                nummern |= teil
            elif teil <= nummern:
                nummern -= teil
        self.nummern = nummern
        self._zeige_stand()
        self.markiert.emit(nummern)

    def _setze(self, nummern: set[int]):
        self.nummern = nummern
        self._zeige_auswahl()
        self.markiert.emit(nummern)

    def schalte(self, nr: int | None):
        """Ein Klick im 3D-Bild waehlt eine Flaeche oder nimmt sie wieder heraus."""
        if nr is None:
            return
        teil = next(({int(i) for i in t} for t in self._teile() if nr in t), {nr})
        self._setze(self.nummern - teil if teil <= self.nummern else self.nummern | teil)
        for zeile, nummern in enumerate(self._zeilen()):
            if nr in nummern:
                self.liste.scrollToItem(self.liste.item(zeile, 0))

    def _zeige_stand(self, *_):
        flaeche = sum(self._raum.flaechen[i].flaeche_m2 for i in self.nummern)
        text = _t("Nichts ausgewählt")
        if self.nummern:
            zahl = sum(teil[0] in self.nummern for teil in self._teile())
            wort = _t("Fläche") if zahl == 1 else _t("Flächen")
            text = _t(
                "{zahl} {wort} ausgewählt, {flaeche} m²",
                zahl=zahl,
                wort=wort,
                flaeche=zahlentext(f"{flaeche:,.1f}"),
            )
        self.stand.setText(text)
        self.leeren.setEnabled(bool(self.nummern))
        ziel, vorhanden = self.ziel.currentText().strip(), schichten(self._raum)
        bisher = {self._raum.flaechen[i].material.name for i in self.nummern}
        self.knopf.setEnabled(bool(self.nummern and ziel) and bisher != {ziel})
        folge = ""
        if ziel in vorhanden:
            folge = _t(
                "Die Flächen bekommen das Material der Schicht: {materialtext}",
                materialtext=vorhanden[ziel].materialtext,
            )
        elif ziel and len(bisher) == 1:
            folge = _t(
                "Neue Schicht mit dem bisherigen Material. Danach bei Bedarf ein anderes wählen"
            )
        elif ziel and bisher:
            folge = _t("Neue Schicht aus mehreren, noch ohne Material")
        self.folge.setText(folge)

    def _verschiebe(self):
        nummern, ziel = set(self.nummern), self.ziel.currentText()
        self._setze(set())
        self.verschoben.emit(nummern, ziel)
