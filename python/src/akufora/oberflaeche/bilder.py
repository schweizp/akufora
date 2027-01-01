# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenster mit Diagrammen, Karten und Abstrahlung zum Ansehen, Speichern und Kopieren."""

import io
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QWidget,
)

from akufora.ausschnitt import Ausschnitt
from akufora.groessen import GROESSEN
from akufora.oberflaeche.ausgabe import (
    BILDARTEN,
    FLAECHENBILDER,
    KARTEN,
    MEHRERE_PLAETZE,
    MIT_RICHTUNG,
    OHNE_ERGEBNIS,
    RICHTUNGSNAMEN,
    Bildart,
    aktuelle,
    bildarten,
    boxen,
    flaechennamen,
    gleiche_achsen,
    orte,
    vergleichbare,
    zeichne,
)
from akufora.oberflaeche.bildfeld import Sichtknoepfe, Zoomfeld
from akufora.oberflaeche.felder import (
    Auswahl,
    Bewertungswahl,
    Formular,
    Terzwahl,
    px,
    setze_groesse,
)
from akufora.oberflaeche.flaechenknopf import (
    Flaechenauswahl,
    Flaechenknopf,
    Kartenauswahl,
    Kartenknopf,
    Platzknopf,
    Variantenknopf,
)
from akufora.oberflaeche.karte import OHNE_BAND, hat_kurve
from akufora.oberflaeche.klartext import Meldung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import groessenname
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import wartezeiger
from akufora.oberflaeche.wegefilter import Wegefilter
from akufora.projekt import Projekt

RELATIV = _t(
    "Der Direktschall, der zuerst eintrifft, zählt als 0 dB. Die übrigen Werte zeigen, wie viel "
    "leiser (−) oder lauter (+) ein Schallweg ist."
)
#: Beim Speichern und Kopieren; None ist die des Bildes auf dem Bildschirm
AUFLOESUNGEN = {
    _t("Bildschirm (150 dpi)"): None,
    _t("Druck (300 dpi)"): 300,
    _t("Großer Druck (600 dpi)"): 600,
}
FORMATE = _t("PNG-Bild (*.png);;SVG-Grafik (*.svg);;PDF (*.pdf)")


class Bilder(QDialog):
    """Bleibt neben dem Hauptfenster offen; `zeige_projekt` nach jeder Aenderung aufrufen."""

    def __init__(
        self,
        eltern=None,
        flaechenauswahl: Flaechenauswahl | None = None,
        kartenauswahl: Kartenauswahl | None = None,
        platzauswahl: Flaechenauswahl | None = None,
    ):
        """flaechenauswahl usw.: gemeinsamer Stand mit der Detailauswertung."""
        super().__init__(eltern)
        self.setWindowTitle(_t("Diagramme und Bilder"))
        self.projekt, self.staende = Projekt(""), []
        self.art, self.ergebnis, self.ort = Auswahl(), Auswahl(), Auswahl()
        self.groesse, self.band = Auswahl(), Terzwahl()
        self.box, self.bezug, self.bewertung = Auswahl(), Auswahl(), Bewertungswahl()
        self.richtung = Auswahl()
        for text, richtung in RICHTUNGSNAMEN.items():
            self.richtung.addItem(text, richtung)
        self.ergebnis.currentIndexChanged.connect(self._fuelle_arten)
        self.art.currentIndexChanged.connect(self._fuelle_orte)
        for auswahl in (
            self.ort, self.groesse, self.band, self.band.bis, self.box, self.bezug,
            self.bewertung, self.richtung,
        ):  # fmt: skip
            auswahl.currentIndexChanged.connect(self._zeichne)
        self.relativ = QCheckBox(_t("Relative Pegel"))
        self.relativ.setToolTip(RELATIV)
        self.relativ.toggled.connect(self._zeichne)
        self.wegefilter = Wegefilter()
        self.wegefilter.geaendert.connect(self._zeichne)
        self.flaechen = Flaechenknopf(flaechenauswahl or Flaechenauswahl())
        self.flaechen.auswahl.geaendert.connect(self._waehle_flaechen)
        self.kartenflaechen = Kartenknopf(kartenauswahl or Kartenauswahl())
        self.kartenflaechen.auswahl.geaendert.connect(self._waehle_kartenflaechen)
        self.plaetze = Platzknopf(platzauswahl or Flaechenauswahl())
        self.plaetze.auswahl.geaendert.connect(self._waehle_plaetze)
        self.ort.currentIndexChanged.connect(self._zeige_platzknopf)
        self.varianten = Variantenknopf(Flaechenauswahl())
        self.varianten.auswahl.geaendert.connect(self._waehle_varianten)
        self.aufloesung = Auswahl()
        for text, dpi in AUFLOESUNGEN.items():
            self.aufloesung.addItem(text, dpi)
        self.aufloesung.setToolTip(
            _t(
                "Für PNG-Bilder und die Zwischenablage. SVG und PDF bleiben bei Linien und Text in "
                "jeder Größe scharf."
            )
        )
        self.feld = Zoomfeld()
        self.feld.ausschnitt_neu.connect(self._zeichne)
        self.sichtknoepfe = Sichtknoepfe(self.feld)
        self._speichern = QPushButton(_t("Speichern unter …"), autoDefault=False)
        self._speichern.clicked.connect(self._frage_pfad)
        self._kopieren = QPushButton(_t("In die Zwischenablage"), autoDefault=False)
        self._kopieren.clicked.connect(self._kopiere)
        links = QWidget()
        links.setFixedWidth(px(links, 270))
        self._form = Formular(links)
        for text, auswahl in (
            (_t("Ergebnis"), self.ergebnis), (_t("Bild"), self.art), (_t("Ort"), self.ort),
            (_t("Größe"), self.groesse), (_t("Terz"), self.band), (_t("bis Terz"), self.band.bis),
            (_t("Bewertung"), self.bewertung),
            (_t("Richtung"), self.richtung),
            (_t("Lautsprecher"), self.box), (_t("Verglichen mit"), self.bezug),
        ):  # fmt: skip
            auswahl.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            auswahl.setMinimumContentsLength(10)
            self._form.addRow(text, auswahl)
        self._form.addRow(self.plaetze)
        self._form.addRow(self.flaechen)
        self._form.addRow(self.kartenflaechen)
        self._form.addRow(self.varianten)
        self._form.addRow(self.relativ)
        self._form.addRow(self.wegefilter)
        self._form.addRow(self.sichtknoepfe)
        self._form.addRow(_t("Auflösung"), self.aufloesung)
        self._form.addRow(self._speichern)
        self._form.addRow(self._kopieren)
        reihe = QHBoxLayout(self)
        reihe.addWidget(links)
        reihe.addWidget(self.feld, 1)
        setze_groesse(self, 1150, 600)

    def zeige_projekt(
        self, projekt: Projekt, ergebnis: str | None = None, staende: Sequence[Projekt] = ()
    ):
        """Fuellt die Auswahl neu; ergebnis waehlt eines aus, sonst bleibt das bisherige.

        staende: das Projekt und seine Varianten, zum Vergleichen.
        """
        self.projekt, self.staende = projekt, list(staende)
        namen = aktuelle(projekt)
        vorher = ergebnis if ergebnis in namen else self.ergebnis.currentData()
        _fuelle(self.ergebnis, {n: n for n in namen} or {_t("(noch keines)"): None}, vorher)
        self._fuelle_arten()

    def waehle_art(self, art: str):
        if (nr := self.art.findData(art)) >= 0:
            self.art.setCurrentIndex(nr)

    def angaben(self) -> dict:
        """Parameter fuer `ausgabe.zeichne`."""
        art = self.art.currentData()
        was = BILDARTEN.get(art, Bildart(""))
        return {
            "art": art, "ergebnis": self.ergebnis.currentData(),
            "ort": self.plaetze.plaetze() if self._mehrere_plaetze() else self.ort.currentData(),
            "groesse": self.groesse.currentData() or "pegel",
            "band_hz": self.band.band_hz() if art in KARTEN else self.band.currentData(),
            "box": self.box.currentData() if was.box else None,
            "relativ": art in {"reflektogramm", "wege"} and self.relativ.isChecked(),
            "ohne_flaechen": self._ohne_flaechen(art),
            "ohne_varianten": self.varianten.auswahl.ohne if art == "vergleich" else (),
            "bezug": self.bezug.currentData() if was.bezug else None,
            "richtung": self.richtung.currentData(),
            "bewertung": self.bewertung.currentData() if art in KARTEN else None,
            "wegefilter": self.wegefilter.angaben() if art in {"reflektogramm", "wege"} else None,
        }  # fmt: skip

    def _ohne_flaechen(self, art: str | None):
        if art in FLAECHENBILDER:
            return self.flaechen.auswahl.ohne
        if art == "karte" and (eigene := self._flaeche()):
            return self.kartenflaechen.auswahl.ohne(eigene, self.projekt.publikum)
        return None

    def _flaeche(self) -> str:
        """Publikumsflaeche des gewaehlten Ergebnisses, sonst leer."""
        e = self.projekt.ergebnisse.get(self.ergebnis.currentData())
        return e.flaeche if e else ""

    def speichere(self, pfad: str | Path) -> bool:
        try:
            dpi = self.aufloesung.currentData()
            with wartezeiger():
                self._zeichne_in(pfad, dpi=dpi)
        except (OSError, ValueError) as fehler:
            text = _t(
                "Das Bild lässt sich nicht speichern:\n{pfad}\n\n{fehler}",
                pfad=pfad,
                fehler=fehlertext(fehler, pfad),
            )
            Meldung.warning(self, self.windowTitle(), text)
            return False
        return True

    def _zeichne_in(self, ziel, **angaben) -> Ausschnitt:
        """Was gerade gewaehlt ist, im gezeigten Ausschnitt."""
        sicht, angaben = self.feld.wunsch(), {**self.angaben(), **angaben}
        zeichne(self.projekt, ziel=ziel, staende=self.staende, ausschnitt=sicht, **angaben)
        return sicht

    def _kopiere(self):
        bild, dpi = self.feld.bild, self.aufloesung.currentData()
        if dpi is not None:
            puffer, bild = io.BytesIO(), QPixmap()
            with wartezeiger():
                self._zeichne_in(puffer, dpi=dpi)
                bild.loadFromData(puffer.getvalue())
        QApplication.clipboard().setPixmap(bild)

    def _fuelle_arten(self):
        arten = bildarten(self.projekt, self.ergebnis.currentData(), self.staende)
        _fuelle(self.art, {BILDARTEN[a].name: a for a in arten}, self.art.currentData())
        self._fuelle_orte()

    def _fuelle_orte(self):
        art, ergebnis = self.art.currentData(), self.ergebnis.currentData()
        self._speichern.setEnabled(art is not None)
        if art is None:
            self.feld.zeige_text(
                _t("Noch kein Bild möglich: Es fehlen Lautsprecher und Ergebnisse.")
            )
            return
        was = BILDARTEN[art]
        _fuelle(self.ort, orte(self.projekt, ergebnis, art, self.staende), self.ort.currentData())
        self._form.setRowVisible(self.ort, bool(was.ort))
        self._form.labelForField(self.ort).setText(
            {
                "quelle": _t("Lautsprecher"),
                "variante": _t("Verglichen mit"),
                "flaeche": _t("Fläche"),
            }.get(was.ort, _t("Hörplatz"))
        )
        self.ergebnis.setEnabled(art not in OHNE_ERGEBNIS or self.ergebnis.count() > 1)
        mit_groesse = art in KARTEN
        self._form.setRowVisible(self.groesse, mit_groesse)
        if mit_groesse:
            groessen = GROESSEN if hat_kurve(self.projekt, ergebnis) else ["pegel"]
            _fuelle(
                self.groesse, {groessenname(g): g for g in groessen}, self.groesse.currentData()
            )
        self._form.setRowVisible(self.band, was.band)
        self._form.setRowVisible(self.band.bis, mit_groesse)
        namen = {name: name for name in boxen(self.projekt)}
        for auswahl, ohne in ((self.box, _t("Alle eingeschalteten")), (self.bezug, "–")):
            _fuelle(auswahl, {ohne: None, **namen}, auswahl.currentData())
        self._form.setRowVisible(self.box, was.box)
        self._form.setRowVisible(self.richtung, art in MIT_RICHTUNG)
        self._form.setRowVisible(self.bezug, was.bezug)
        self._form.setRowVisible(self.flaechen, art in FLAECHENBILDER)
        self._zeige_platzknopf()
        flaechen = list(self.projekt.publikum)
        mit_karten = art == "karte" and bool(self._flaeche()) and len(flaechen) > 1
        self._form.setRowVisible(self.kartenflaechen, mit_karten)
        if mit_karten or art in FLAECHENBILDER:
            namen = flaechennamen(self.projekt, ergebnis)
            gerechnet = {self.projekt.ergebnisse[n].flaeche for n in namen}
            if mit_karten:
                self.kartenflaechen.zeige_zu(self._flaeche(), flaechen, gerechnet)
            else:
                self.flaechen.zeige(flaechen, gerechnet)
        self._form.setRowVisible(self.varianten, art == "vergleich")
        if art == "vergleich":
            da = [self.projekt, *vergleichbare(self.projekt, ergebnis, self.staende)]
            self.varianten.zeige([p.name for p in self.staende], {p.name for p in da})
        for teil in (self.relativ, self.wegefilter):
            self._form.setRowVisible(teil, art in {"reflektogramm", "wege"})
        self.band.setItemText(0, was.ohne)
        self._zeichne()

    def _waehle_flaechen(self):
        """Auch die Detailauswertung aendert die Wahl; verdeckt oder ohne Flaechen ist nichts da."""
        if self.isVisible() and self.art.currentData() in FLAECHENBILDER:
            self._zeichne()

    def _waehle_varianten(self):
        if self.isVisible() and self.art.currentData() == "vergleich":
            self._zeichne()

    def _mehrere_plaetze(self) -> bool:
        """Ob das Diagramm die angehakten Hoerplaetze zeigt statt eines einzelnen."""
        e = self.projekt.ergebnisse.get(self.ergebnis.currentData())
        mehrere = self.art.currentData() in MEHRERE_PLAETZE and self.ort.currentData() is None
        return e is not None and bool(e.punkte) and mehrere

    def _zeige_platzknopf(self):
        mehrere = self._mehrere_plaetze()
        self._form.setRowVisible(self.plaetze, mehrere)
        if mehrere:
            punkte = self.projekt.ergebnisse[self.ergebnis.currentData()].punkte
            self.plaetze.zeige(punkte, punkte)

    def _waehle_plaetze(self):
        if self.isVisible() and self._mehrere_plaetze():
            self._zeichne()

    def _waehle_kartenflaechen(self):
        if self.isVisible() and self.art.currentData() == "karte":
            self._zeichne()

    def _zeichne(self):
        angaben = self.angaben()
        self.band.setEnabled(angaben["art"] not in KARTEN or angaben["groesse"] not in OHNE_BAND)
        self._form.setRowVisible(
            self.bewertung, angaben["art"] in KARTEN and angaben["groesse"] == "pegel"
        )
        puffer, bild = io.BytesIO(), QPixmap()
        self.feld.beginne(gleiche_achsen(angaben))
        self.feld.setAccessibleName(self.art.currentText())
        try:
            with wartezeiger():
                sicht = self._zeichne_in(puffer)
                bild.loadFromData(puffer.getvalue())
                self.feld.zeige(bild, sicht)
        except (ValueError, ImportError) as fehler:
            self.feld.zeige_text(fehlertext(fehler))
        for knopf in (self._speichern, self._kopieren):
            knopf.setEnabled(not self.feld.bild.isNull())

    def _frage_pfad(self):
        from akufora.export_daten import _dateinamen

        teile = (self.projekt.name, self.art.currentText(), self.ergebnis.currentData())
        ohne = self.art.currentData() in OHNE_ERGEBNIS
        name = " - ".join([*teile[:2], self.ort.currentText() if ohne else teile[2]])
        pfad, _ = QFileDialog.getSaveFileName(
            self, _t("Bild speichern"), f"{_dateinamen([name])[0]}.png", FORMATE
        )
        if pfad:
            self.speichere(pfad if Path(pfad).suffix else f"{pfad}.png")


def _fuelle(auswahl: QComboBox, eintraege: dict[str, object], vorher):
    """Neue Eintraege, ohne Signale; was gewaehlt war, bleibt gewaehlt, wenn es noch geht."""
    auswahl.blockSignals(True)
    auswahl.clear()
    for text, wert in eintraege.items():
        auswahl.addItem(text, wert)
    werte = list(eintraege.values())
    auswahl.setCurrentIndex(werte.index(vorher) if vorher in werte else 0)
    auswahl.blockSignals(False)
