# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer Farbskala, Stufen, Grenzen, Toleranzband, Isolinien und Ziel einer Groesse."""

from collections.abc import Callable

import numpy as np
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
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

from raumakustik.benutzerdatenbank import Benutzerdatenbank
from raumakustik.darstellung import Darstellung
from raumakustik.farbskala import VORDEFINIERT, Farbskala, Toleranzband, _verlauf
from raumakustik.groessen import GROESSEN
from raumakustik.oberflaeche.bearbeiten import lies_zahl
from raumakustik.oberflaeche.dialoge import _Dialog, zahlenfeld
from raumakustik.projekt import Projekt
from raumakustik.texte import zahlentext

BESCHREIBUNG = {
    "blau": "Blau",
    "viridis": "Viridis, auch bei Farbsehschwäche",
    "cividis": "Cividis, auch bei Farbsehschwäche",
    "turbo": "Turbo (Regenbogen)",
    "jet": "Jet (Regenbogen)",
}
STREIFEN = QSize(96, 14)


class Farbknopf(QPushButton):
    """Zeigt eine Farbe und laesst sie waehlen."""

    def __init__(self, farbe: str):
        super().__init__()
        self.setze(farbe)
        self.clicked.connect(self._waehle)

    def setze(self, farbe: str):
        self.farbe = farbe
        feld = QPixmap(40, 14)
        feld.fill(QColor(farbe))
        self.setIconSize(feld.size())
        self.setIcon(QIcon(feld))

    def _waehle(self):
        farbe = QColorDialog.getColor(QColor(self.farbe), self, "Farbe wählen")
        if farbe.isValid():
            self.setze(farbe.name())


class Farbdialog(_Dialog):
    """grenzen: liefert zu einer Stufenbreite passende feste Enden der Skala oder None."""

    def __init__(
        self,
        projekt: Projekt,
        groesse: str,
        grenzen: Callable[[float], tuple[float, float] | None],
        eltern=None,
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
        self.skala = QComboBox()
        self.skala.setIconSize(STREIFEN)
        for name in VORDEFINIERT:
            self.skala.addItem(_streifen(name), BESCHREIBUNG[name], name)
        for name, skala in self._skalen.items():
            text = name if skala.werte is None else f"{name} (feste Werte)"
            self.skala.addItem(_streifen(skala), text, name)
        self.skala.setCurrentIndex(
            max(0, self.skala.findData(jetzt.farbskala or self._projektskala))
        )
        self.standard = QCheckBox("Auch für neue Projekte verwenden")
        self.hinweis = QLabel(wordWrap=True)
        # Stufen
        self.stufe = feld(jetzt.stufe or art.stufe, kleinste)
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
        self.linienwerte.setPlaceholderText("allen Stufengrenzen, sonst z. B. 85; 88")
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

        form, unten = QFormLayout(), QFormLayout(self.band)
        form.addRow("Farbskala", self.skala)
        form.addRow("", self.standard)
        form.addRow(self.hinweis)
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
        self.fest.toggled.connect(self._beginne_fest)
        self.passend.clicked.connect(self._passe_grenzen_an)
        for haken in (self.linien, self.mindestens, self.hoechstens):
            haken.toggled.connect(self._zeige)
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
        fest = self.fest.isChecked()
        stufe, differenz = self.stufe.value(), self.differenz.value()
        return Darstellung(
            stufe=None if np.isclose(stufe, self._stufe) else stufe,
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
        self.hinweis.setText(
            "Diese Skala bringt ihre Grenzen mit und gilt nur für diese Größe."
            if eigene
            else "Die Farbskala gilt für alle Größen, alles andere nur für diese."
        )
        self.standard.setEnabled(not eigene)
        if eigene:
            self.standard.setChecked(False)
        for feld in (self.stufe, self.stufenlos, self.fest):
            feld.setEnabled(not eigene)
        for feld in (self.von, self.bis, self.passend):
            feld.setEnabled(self.fest.isChecked() and not eigene)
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
    """Die Farben von niedrig nach hoch."""
    if isinstance(skala, Farbskala) and skala.stufig:
        nummern = np.arange(STREIFEN.width()) * len(skala.farben) // STREIFEN.width()
        farben = np.array([QColor(skala.farben[i]).getRgbF() for i in nummern])
    else:
        farben = _verlauf(skala)(np.linspace(0, 1, STREIFEN.width()))
    zeile = np.round(farben[:, :3] * 255).astype(np.uint8)
    bild = np.repeat(zeile[None], STREIFEN.height(), axis=0).tobytes()
    breite, hoehe = STREIFEN.width(), STREIFEN.height()
    daten = QImage(bild, breite, hoehe, 3 * breite, QImage.Format.Format_RGB888)
    return QIcon(QPixmap.fromImage(daten.copy()))
