# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer Farbskala, Stufen, Grenzen, Toleranzband, Isolinien und Ziel einer Groesse."""

from collections.abc import Callable, Sequence

import numpy as np
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from akufora.benutzerdatenbank import Benutzerdatenbank
from akufora.darstellung import MAX_FESTE_STUFEN, Darstellung
from akufora.farbskala import STANDARD, VORDEFINIERT, Farbskala, Toleranzband
from akufora.groessen import GROESSEN
from akufora.karte import MAX_STUFEN
from akufora.oberflaeche.bearbeiten import lies_zahl
from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.farben import Farbknopf, streifen
from akufora.oberflaeche.felder import Auswahl, Ganzzahlfeld
from akufora.oberflaeche.skalendialog import Skalendialog
from akufora.projekt import Projekt
from akufora.texte import zahlentext

BESCHREIBUNG = {
    "blau": "Blau",
    "viridis": "Viridis, auch bei Farbsehschwäche",
    "cividis": "Cividis, auch bei Farbsehschwäche",
    "turbo": "Turbo (Regenbogen)",
    "jet": "Jet (Regenbogen)",
}
STREIFEN = QSize(96, 14)


class Farbdialog(_Dialog):
    """grenzen: liefert zu einer Stufenbreite passende feste Enden der Skala oder None.

    automatik: liefert zur Zahl der Stufen die Breite, die zur gezeigten Karte passt.
    staende: alle Varianten, damit keine Farbskala verschwindet, die eine davon braucht.
    neue_skalen, geloeschte: Aenderungen an eigenen Farbskalen; gelten erst mit OK.
    """

    def __init__(
        self,
        projekt: Projekt,
        groesse: str,
        grenzen: Callable[[float], tuple[float, float] | None],
        eltern=None,
        staende: Sequence[Projekt] = (),
        automatik: Callable[[int], float] | None = None,
    ):
        art = GROESSEN[groesse]
        super().__init__(f"Farben, Linien und Ziel: {art.name}", eltern)
        self._groesse, self._grenzen, self._stufe = groesse, grenzen, art.stufe
        jetzt = projekt.darstellung.get(groesse, Darstellung())
        stellen = 3 if art.stufe < 1 else 2

        def feld(wert, von=-1000.0, bis=10_000.0):
            schritt = art.stufe
            return zahlenfeld(wert, von, bis, stellen, schritt, art.einheit)

        kleinste = 10.0**-stellen
        # Farbskala
        self._standard = Benutzerdatenbank().standardfarbskala
        self._skalen = {**Benutzerdatenbank().farbskalen(), **projekt.farbskalen}
        self._projektskala = projekt.farbskala or self._standard
        self.skala = Auswahl()
        self.skala.setIconSize(STREIFEN)
        self._staende = staende or [projekt]
        self._einheit = art.einheit
        self.neue_skalen: dict[str, Farbskala] = {}
        self.geloeschte: set[str] = set()
        self._fuelle_skalen(jetzt.farbskala or self._projektskala)
        self.neu, self.aendern = QPushButton("Neu …"), QPushButton("Ändern …")
        self.loeschen = QPushButton("Löschen")
        self.neu.setToolTip("Eigene Skala anlegen, ausgehend von der gewählten")
        self.neu.clicked.connect(lambda: self._bearbeite(neu=True))
        self.aendern.clicked.connect(lambda: self._bearbeite(neu=False))
        self.loeschen.clicked.connect(self._loesche)
        self.standard = QCheckBox("Auch für neue Projekte verwenden")
        self.hinweis = QLabel(wordWrap=True)
        # Stufen
        self.automatisch = QCheckBox("Stufen und Bereich automatisch an die Karte anpassen")
        self.automatisch.setToolTip(
            "Nutzt in jeder Karte den ganzen Farbbereich, sonst bleibt die Stufenbreite fest"
        )
        self.automatisch.setChecked(jetzt.automatisch)
        self._automatik = automatik
        self.stufenzahl = Ganzzahlfeld(minimum=2, maximum=MAX_FESTE_STUFEN)
        self.stufenzahl.setValue(jetzt.stufenzahl or MAX_STUFEN)
        self.stufenzahl.setToolTip(f"Bis {MAX_FESTE_STUFEN}; mehr Stufen zeigen feinere Übergänge")
        beginn = art.stufe
        if jetzt.automatisch and automatik:
            beginn = automatik(self.stufenzahl.value())
        self.stufe = feld(jetzt.stufe or beginn, kleinste)
        self.stufe.setToolTip(f"Üblich: {zahlentext(f'{art.stufe:g}')} {art.einheit}".rstrip())
        self.stufenlos = QCheckBox("Fließende Übergänge statt Stufen")
        self.stufenlos.setChecked(jetzt.stufenlos)
        self.fest = QCheckBox("Feste Grenzen")
        self.fest.setToolTip("Dann bedeutet dieselbe Farbe in jeder Karte dieser Größe dasselbe")
        self.fest.setChecked(jetzt.von is not None)
        self.von = feld(0.0 if jetzt.von is None else jetzt.von)
        self.bis = feld(0.0 if jetzt.bis is None else jetzt.bis)
        self.passend = QPushButton("Aus den Karten")
        self.passend.setToolTip("Passend für die gezeigte Karte und dieselbe in allen Varianten")
        self._differenz = 1.0 if groesse == "pegel" else art.stufe  # wie `Projekt._gegenueber`
        self.differenz = feld(jetzt.differenzstufe or self._differenz, kleinste)
        # Linien und Ziel
        self.linien = QCheckBox("Isolinien bei")
        self.linien.setChecked(jetzt.isolinien is not False)
        self.linienwerte = QLineEdit()
        self.linienwerte.setPlaceholderText("runden Stufengrenzen, sonst z. B. 85; 88")
        if not isinstance(jetzt.isolinien, bool):
            texte = (zahlentext(f"{w:g}") for w in jetzt.isolinien)
            self.linienwerte.setText("; ".join(texte))
        self.histogramm = QCheckBox("Histogramm neben den Karten in Bildern und Report")
        self.histogramm.setChecked(jetzt.histogramm)
        self.zielbereich = QGroupBox("Zielbereich: Plätze außerhalb schraffieren", checkable=True)
        self.zielbereich.setChecked(jetzt.ziel is not None)
        mitte = 0.5 if groesse == "sti" else 0.0
        if jetzt.ziel is None and groesse != "sti" and (enden := grenzen(jetzt.stufe or art.stufe)):
            mitte = round(sum(enden) / 2 / art.stufe) * art.stufe
        self.mindestens, self.hoechstens = QCheckBox("mindestens"), QCheckBox("höchstens")
        self.mindestens.setChecked(jetzt.ziel is None or jetzt.ziel_von is not None)
        self.hoechstens.setChecked(jetzt.ziel_bis is not None)
        self.ziel_von = feld(mitte if jetzt.ziel_von is None else jetzt.ziel_von)
        self.ziel_bis = feld(
            max(mitte, self.ziel_von.value()) + 2 * art.stufe
            if jetzt.ziel_bis is None
            else jetzt.ziel_bis
        )
        # Toleranzband
        band = jetzt.toleranzband
        werte = band or Toleranzband(0.0, 2 * art.stufe, 2 * art.stufe)
        self.band = QGroupBox("Toleranzband: Werte um ein Ziel einheitlich färben", checkable=True)
        self.band.setChecked(band is not None)
        self.ziel = feld(werte.ziel)
        self.unter, self.ueber = feld(werte.unter, 0.0), feld(werte.ueber, 0.0)
        self.farbe = Farbknopf(werte.farbe)
        self.ausserhalb = QCheckBox("Werte daneben ebenfalls einheitlich färben")
        self.ausserhalb.setChecked(bool(werte.farbe_unter or werte.farbe_ueber))
        self.farbe_unter = Farbknopf(werte.farbe_unter or "#257de0")
        self.farbe_ueber = Farbknopf(werte.farbe_ueber or "#dc3c3d")
        if band is None and (enden := grenzen(self.stufe.value())):
            self.ziel.setValue(sum(enden) / 2)

        for feld_, name in (
            (self.von, "Feste Grenzen von"), (self.bis, "Feste Grenzen bis"),
            (self.linienwerte, "Isolinien bei"), (self.ziel_von, "Zielbereich mindestens"),
            (self.ziel_bis, "Zielbereich höchstens"), (self.ziel, "Ziel des Toleranzbands"),
            (self.unter, "Erlaubt darunter"), (self.ueber, "Erlaubt darüber"),
            (self.farbe, "Farbe im Toleranzband"), (self.farbe_unter, "Farbe für zu niedrig"),
            (self.farbe_ueber, "Farbe für zu hoch"),
        ):  # fmt: skip
            feld_.setAccessibleName(name)
        form, unten = QFormLayout(), QFormLayout(self.band)
        form.addRow("Farbskala", self.skala)
        form.addRow("", _reihe(self.neu, self.aendern, self.loeschen))
        form.addRow("", self.standard)
        form.addRow(self.hinweis)
        form.addRow("", self.automatisch)
        form.addRow("Höchstens so viele Stufen", self.stufenzahl)
        form.addRow("Breite einer Stufe", self.stufe)
        form.addRow("", self.stufenlos)
        form.addRow(self.fest, _reihe("von", self.von, "bis", self.bis, self.passend))
        form.addRow("Stufe der Differenzkarte", self.differenz)
        unten.addRow("Ziel", _reihe(self.ziel, self.farbe))
        unten.addRow("Erlaubt", _reihe("bis", self.unter, "darunter,", self.ueber, "darüber"))
        unten.addRow(self.ausserhalb)
        unten.addRow("Zu niedrig / zu hoch", _reihe(self.farbe_unter, self.farbe_ueber))
        form.addRow(self.linien, self.linienwerte)
        form.addRow("", self.histogramm)
        reihe = _reihe(self.mindestens, self.ziel_von, self.hoechstens, self.ziel_bis)
        self.zielbereich.setLayout(reihe)
        zurueck = self.knoepfe.addButton("Vorgaben", QDialogButtonBox.ButtonRole.ResetRole)
        zurueck.clicked.connect(self._setze_zurueck)
        spalte = QVBoxLayout(self)
        spalte.addLayout(form)
        spalte.addWidget(self.zielbereich)
        spalte.addWidget(self.band)
        spalte.addWidget(self.knoepfe)
        self.skala.currentIndexChanged.connect(self._zeige)
        self.ausserhalb.toggled.connect(self._zeige)
        self.automatisch.toggled.connect(self._zeige)
        self.stufenzahl.valueChanged.connect(self._passe_stufe_an)
        self.fest.toggled.connect(self._beginne_fest)
        self.passend.clicked.connect(self._passe_grenzen_an)
        for haken in (self.linien, self.mindestens, self.hoechstens):
            haken.toggled.connect(self._zeige)
        self._zeige()

    def _fuelle_skalen(self, gewaehlt: str):
        self.skala.blockSignals(True)
        self.skala.clear()
        for name in VORDEFINIERT:
            self.skala.addItem(_streifen(name), BESCHREIBUNG[name], name)
        for name, skala in self._skalen.items():
            text = name if skala.werte is None else f"{name} (feste Werte)"
            self.skala.addItem(_streifen(skala), text, name)
        self.skala.setCurrentIndex(max(0, self.skala.findData(gewaehlt)))
        self.skala.blockSignals(False)

    def _bearbeite(self, neu: bool):
        """Neue Skala mit den Farben der gewaehlten oder die gewaehlte eigene aendern."""
        alt = self.skala.currentData()
        name, nr = alt, 1
        if neu:
            name = "Eigene Skala"
            while name in self._skalen:
                nr += 1
                name = f"Eigene Skala {nr}"
        dialog = Skalendialog(
            name,
            self._skalen.get(alt, alt),
            [n for n in self._skalen if neu or n != alt],
            lambda: self._grenzen(self.stufe.value()),
            self._einheit,
            self,
        )
        if not dialog.exec():
            return
        skala = dialog.skala()
        self._skalen[skala.name] = self.neue_skalen[skala.name] = skala
        self.geloeschte.discard(skala.name)
        if skala.werte is not None:  # feste Werte passen nicht zu allen Groessen
            self._standard = STANDARD if self._standard == skala.name else self._standard
            if self._projektskala == skala.name:
                self._projektskala = self._standard
        self._fuelle_skalen(skala.name)
        self._zeige()

    def _loesche(self):
        name = self.skala.currentData()
        nutzer = {
            GROESSEN[g].name
            for p in self._staende
            for g, d in p.darstellung.items()
            if d.farbskala == name and g != self._groesse
        }
        if nutzer:
            QMessageBox.warning(
                self,
                self.windowTitle(),
                f"„{name}“ wird noch gebraucht für: {', '.join(sorted(nutzer))}. "
                "Dort zuerst eine andere Farbskala wählen.",
            )
            return
        del self._skalen[name]
        self.neue_skalen.pop(name, None)
        self.geloeschte.add(name)
        self._standard = STANDARD if self._standard == name else self._standard
        if self._projektskala == name:
            self._projektskala = self._standard
        self._fuelle_skalen(self._projektskala)
        self._zeige()

    @property
    def _feste_werte(self) -> bool:
        skala = self._skalen.get(self.skala.currentData())
        return skala is not None and skala.werte is not None

    @property
    def projektskala(self) -> str:
        """Farbskala fuer alle Groessen; Skalen mit festen Werten gelten nur fuer diese."""
        return self._projektskala if self._feste_werte else self.skala.currentData()

    def darstellung(self) -> Darstellung:
        """ValueError, wenn sich die Angaben widersprechen."""
        band = None
        if self.band.isChecked():
            daneben = self.ausserhalb.isChecked()
            band = Toleranzband(
                self.ziel.value(), self.unter.value(), self.ueber.value(), self.farbe.farbe,
                self.farbe_unter.farbe if daneben else None,
                self.farbe_ueber.farbe if daneben else None,
            )  # fmt: skip
        ziel, linien = self.zielbereich.isChecked(), self.linien.isChecked()
        if ziel and not (self.mindestens.isChecked() or self.hoechstens.isChecked()):
            raise ValueError("Der Zielbereich braucht eine untere oder obere Grenze.")
        if linien and (text := self.linienwerte.text().strip()):
            linien = tuple(lies_zahl(w) for w in text.split(";") if w.strip())
        automatisch = self.automatisch.isChecked()
        fest = self.fest.isChecked() and not automatisch
        stufe, differenz = self.stufe.value(), self.differenz.value()
        return Darstellung(
            stufe=None if automatisch or (fest and np.isclose(stufe, self._stufe)) else stufe,
            von=self.von.value() if fest else None,
            bis=self.bis.value() if fest else None,
            stufenlos=self.stufenlos.isChecked(),
            toleranzband=band,
            differenzstufe=None if np.isclose(differenz, self._differenz) else differenz,
            farbskala=self.skala.currentData() if self._feste_werte else None,
            isolinien=linien,
            ziel_von=self.ziel_von.value() if ziel and self.mindestens.isChecked() else None,
            ziel_bis=self.ziel_bis.value() if ziel and self.hoechstens.isChecked() else None,
            histogramm=self.histogramm.isChecked(),
            stufenzahl=None if (zahl := self.stufenzahl.value()) == MAX_STUFEN else zahl,
        )

    def accept(self):
        try:
            self.darstellung().vorgaben(self._groesse)
        except ValueError as fehler:
            QMessageBox.warning(self, self.windowTitle(), str(fehler))
            return
        super().accept()

    def _setze_zurueck(self):
        self.skala.setCurrentIndex(self.skala.findData(self._standard))
        self.stufe.setValue(self._stufe)
        self.differenz.setValue(self._differenz)
        self.linienwerte.clear()
        for haken in (
            self.stufenlos, self.fest, self.band, self.ausserhalb, self.linien, self.histogramm,
            self.zielbereich,
        ):  # fmt: skip
            haken.setChecked(False)
        self.automatisch.setChecked(True)
        self.stufenzahl.setValue(MAX_STUFEN)

    def _passe_stufe_an(self, zahl: int):
        if self._automatik and self.automatisch.isChecked():
            self.stufe.setValue(self._automatik(zahl))

    def _beginne_fest(self, fest: bool):
        if fest and self.von.value() >= self.bis.value():
            self._passe_grenzen_an()
        self._zeige()

    def _passe_grenzen_an(self):
        if enden := self._grenzen(self.stufe.value()):
            for feld, wert in zip((self.von, self.bis), enden, strict=True):
                feld.setValue(wert)

    def _zeige(self, *_):
        eigene = self._feste_werte
        for knopf in (self.aendern, self.loeschen):
            knopf.setEnabled(self.skala.currentData() in self._skalen)
        self.hinweis.setText(
            "Diese Skala bringt ihre Grenzen mit und gilt nur für diese Größe."
            if eigene
            else "Die Farbskala gilt für alle Größen, alles andere nur für diese."
        )
        self.standard.setEnabled(not eigene)
        if eigene:
            self.standard.setChecked(False)
        von_hand = not eigene and not self.automatisch.isChecked()
        for feld in (self.automatisch, self.stufenlos):
            feld.setEnabled(not eigene)
        for feld in (self.stufe, self.fest):
            feld.setEnabled(von_hand)
        fest = von_hand and self.fest.isChecked()
        self.stufenzahl.setEnabled(not eigene and not fest)
        for feld in (self.von, self.bis, self.passend):
            feld.setEnabled(fest)
        self.linienwerte.setEnabled(self.linien.isChecked())
        self.ziel_von.setEnabled(self.mindestens.isChecked())
        self.ziel_bis.setEnabled(self.hoechstens.isChecked())
        # Kinder einer Gruppe ohne Haken schaltet Qt selbst aus
        for knopf in (self.farbe_unter, self.farbe_ueber):
            knopf.setEnabled(self.ausserhalb.isChecked())


def _reihe(*teile) -> QHBoxLayout:
    reihe = QHBoxLayout()
    for teil in teile:
        reihe.addWidget(QLabel(teil) if isinstance(teil, str) else teil)
    reihe.addStretch(1)
    return reihe


def _streifen(skala: Farbskala | str) -> QIcon:
    return QIcon(streifen(skala, STREIFEN.width(), STREIFEN.height()))
