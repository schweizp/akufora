# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer Farbskala, Stufen, Grenzen, Toleranzband, Isolinien und Ziel einer Groesse."""

from collections.abc import Callable, Sequence

import numpy as np
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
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
from akufora.oberflaeche.felder import Auswahl, Formular, Ganzzahlfeld
from akufora.oberflaeche.klartext import Beschriftung, Meldung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.skalendialog import Skalendialog
from akufora.oberflaeche.sprache import groessenname
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.texte import zahlentext

BESCHREIBUNG = {
    "blau": _t("Blau"),
    "viridis": _t("Viridis, auch bei Farbsehschwäche"),
    "cividis": _t("Cividis, auch bei Farbsehschwäche"),
    "turbo": _t("Turbo (Regenbogen)"),
    "jet": _t("Jet (Regenbogen)"),
}
STREIFEN = QSize(96, 14)
#: Woran sich das Ziel des Toleranzbands ausrichtet, siehe `Toleranzband.bezug`
BEZUGSNAMEN = {
    _t("Mittel der Karte"): "mittel",
    _t("Median der Karte"): "median",
    _t("Fester Wert"): None,
}
BAND_DB = 3.0  # erlaubt nach unten und oben, wenn noch nichts eingestellt ist
SCHRITT_DB = 0.5  # Pfeile an den Zahlenfeldern; eine ganze Farbstufe waere zu grob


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
        super().__init__(_t("Farben, Linien und Ziel: {name}", name=groessenname(groesse)), eltern)
        self._groesse, self._grenzen, self._stufe = groesse, grenzen, art.stufe
        jetzt = projekt.darstellung.get(groesse, Darstellung())
        stellen = 3 if art.stufe < 1 else 2

        def feld(wert, von=-1000.0, bis=10_000.0):
            schritt = min(art.stufe, SCHRITT_DB) if art.einheit == "dB" else art.stufe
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
        self.neu, self.aendern = QPushButton(_t("Neu …")), QPushButton(_t("Ändern …"))
        self.loeschen = QPushButton(_t("Löschen"))
        self.neu.setToolTip(_t("Eigene Skala anlegen, ausgehend von der gewählten"))
        self.neu.clicked.connect(lambda: self._bearbeite(neu=True))
        self.aendern.clicked.connect(lambda: self._bearbeite(neu=False))
        self.loeschen.clicked.connect(self._loesche)
        self.standard = QCheckBox(_t("Auch für neue Projekte verwenden"))
        self.hinweis = Beschriftung(wordWrap=True)
        # Stufen
        self.automatisch = QCheckBox(_t("Stufen und Bereich automatisch an die Karte anpassen"))
        self.automatisch.setToolTip(
            _t("Nutzt in jeder Karte den ganzen Farbbereich, sonst bleibt die Stufenbreite fest")
        )
        self.automatisch.setChecked(jetzt.automatisch)
        self._automatik = automatik
        self.stufenzahl = Ganzzahlfeld(minimum=2, maximum=MAX_FESTE_STUFEN)
        self.stufenzahl.setValue(jetzt.stufenzahl or MAX_STUFEN)
        self.stufenzahl.setToolTip(
            klar(
                _t(
                    "Bis {max_feste_stufen}; mehr Stufen zeigen feinere Übergänge",
                    max_feste_stufen=MAX_FESTE_STUFEN,
                )
            )
        )
        beginn = art.stufe
        if jetzt.automatisch and automatik:
            beginn = automatik(self.stufenzahl.value())
        self.stufe = feld(jetzt.stufe or beginn, kleinste)
        self.stufe.setToolTip(
            klar(
                _t(
                    "Üblich: {stufe} {einheit}",
                    stufe=zahlentext(f"{art.stufe:g}"),
                    einheit=art.einheit,
                ).rstrip()
            )
        )
        self.stufenlos = QCheckBox(_t("Fließende Übergänge statt Stufen"))
        self.stufenlos.setChecked(jetzt.stufenlos)
        self.fest = QCheckBox(_t("Feste Grenzen"))
        self.fest.setToolTip(
            _t("Dann bedeutet dieselbe Farbe in jeder Karte dieser Größe dasselbe")
        )
        self.fest.setChecked(jetzt.von is not None)
        self.von = feld(0.0 if jetzt.von is None else jetzt.von)
        self.bis = feld(0.0 if jetzt.bis is None else jetzt.bis)
        self.passend = QPushButton(_t("Aus den Karten"))
        self.passend.setToolTip(
            _t("Passend für die gezeigte Karte und dieselbe in allen Varianten")
        )
        self._differenz = 1.0 if groesse == "pegel" else art.stufe  # wie `Projekt._gegenueber`
        self.differenz = feld(jetzt.differenzstufe or self._differenz, kleinste)
        # Linien und Ziel
        self.linien = QCheckBox(_t("Isolinien bei"))
        self.linien.setChecked(jetzt.isolinien is not False)
        self.linienwerte = QLineEdit()
        self.linienwerte.setPlaceholderText(_t("runden Stufengrenzen, sonst z. B. 85; 88"))
        if not isinstance(jetzt.isolinien, bool):
            texte = (zahlentext(f"{w:g}") for w in jetzt.isolinien)
            self.linienwerte.setText("; ".join(texte))
        self.histogramm = QCheckBox(_t("Histogramm neben den Karten in Bildern und Report"))
        self.histogramm.setChecked(jetzt.histogramm)
        self.zielbereich = QGroupBox(
            _t("Zielbereich: Plätze außerhalb schraffieren"), checkable=True
        )
        self.zielbereich.setChecked(jetzt.ziel is not None)
        mitte = 0.5 if groesse == "sti" else 0.0
        if jetzt.ziel is None and groesse != "sti" and (enden := grenzen(jetzt.stufe or art.stufe)):
            mitte = round(sum(enden) / 2 / art.stufe) * art.stufe
        self.mindestens, self.hoechstens = QCheckBox(_t("mindestens")), QCheckBox(_t("höchstens"))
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
        weit = BAND_DB if art.einheit == "dB" else 2 * art.stufe
        werte = band or Toleranzband(0.0, weit, weit, bezug="mittel")
        self.band = QGroupBox(
            _t("Toleranzband: Werte um ein Ziel einheitlich färben"), checkable=True
        )
        self.band.setChecked(band is not None)
        self.bezug = Auswahl()
        for text, bezug in BEZUGSNAMEN.items():
            self.bezug.addItem(text, bezug)
        self.bezug.setCurrentIndex(self.bezug.findData(werte.bezug))
        self.bezug.setToolTip(
            _t(
                "Mittel und Median folgen den Werten jeder Karte, auch nach einer neuen Rechnung. "
                "Median: Auf der einen Hälfte der Fläche ist der Wert kleiner, auf der anderen "
                "größer. Ein fester Wert gilt für alle Karten dieser Größe."
            )
        )
        self.ziel = feld(werte.ziel)
        self.unter, self.ueber = feld(werte.unter, 0.0), feld(werte.ueber, 0.0)
        self.farbe = Farbknopf(werte.farbe)
        self.ausserhalb = QCheckBox(_t("Werte daneben ebenfalls einheitlich färben"))
        self.ausserhalb.setChecked(bool(werte.farbe_unter or werte.farbe_ueber))
        self.farbe_unter = Farbknopf(werte.farbe_unter or "#257de0")
        self.farbe_ueber = Farbknopf(werte.farbe_ueber or "#dc3c3d")
        if werte.bezug and (enden := grenzen(self.stufe.value())):
            self.ziel.setValue(sum(enden) / 2)

        for feld_, name in (
            (self.von, _t("Feste Grenzen von")),
            (self.bis, _t("Feste Grenzen bis")),
            (self.linienwerte, _t("Isolinien bei")),
            (self.ziel_von, _t("Zielbereich mindestens")),
            (self.ziel_bis, _t("Zielbereich höchstens")),
            (self.bezug, _t("Ziel des Toleranzbands")),
            (self.ziel, _t("Fester Wert")),
            (self.unter, _t("Erlaubt darunter")),
            (self.ueber, _t("Erlaubt darüber")),
            (self.farbe, _t("Farbe im Toleranzband")),
            (self.farbe_unter, _t("Farbe für zu niedrig")),
            (self.farbe_ueber, _t("Farbe für zu hoch")),
        ):
            feld_.setAccessibleName(name)
        form, unten = Formular(), Formular(self.band)
        form.addRow(_t("Farbskala"), self.skala)
        form.addRow("", _reihe(self.neu, self.aendern, self.loeschen))
        form.addRow("", self.standard)
        form.addRow(self.hinweis)
        form.addRow("", self.automatisch)
        form.addRow(_t("Höchstens so viele Stufen"), self.stufenzahl)
        form.addRow(_t("Breite einer Stufe"), self.stufe)
        form.addRow("", self.stufenlos)
        form.addRow(self.fest, _reihe(_t("von"), self.von, _t("bis"), self.bis, self.passend))
        form.addRow(_t("Stufe der Differenzkarte"), self.differenz)
        unten.addRow(_t("Ziel"), _reihe(self.bezug, self.ziel, self.farbe))
        unten.addRow(
            _t("Erlaubt"), _reihe(_t("bis"), self.unter, _t("darunter,"), self.ueber, _t("darüber"))
        )
        unten.addRow(self.ausserhalb)
        unten.addRow(_t("Zu niedrig / zu hoch"), _reihe(self.farbe_unter, self.farbe_ueber))
        form.addRow(self.linien, self.linienwerte)
        form.addRow("", self.histogramm)
        reihe = _reihe(self.mindestens, self.ziel_von, self.hoechstens, self.ziel_bis)
        self.zielbereich.setLayout(reihe)
        zurueck = self.knoepfe.addButton(_t("Vorgaben"), QDialogButtonBox.ButtonRole.ResetRole)
        zurueck.clicked.connect(self._setze_zurueck)
        spalte = QVBoxLayout(self)
        spalte.addLayout(form)
        spalte.addWidget(self.zielbereich)
        spalte.addWidget(self.band)
        spalte.addWidget(self.knoepfe)
        self.skala.currentIndexChanged.connect(self._zeige)
        self.ausserhalb.toggled.connect(self._zeige)
        self.bezug.currentIndexChanged.connect(self._zeige)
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
            text = name if skala.werte is None else _t("{name} (feste Werte)", name=name)
            self.skala.addItem(_streifen(skala), text, name)
        self.skala.setCurrentIndex(max(0, self.skala.findData(gewaehlt)))
        self.skala.blockSignals(False)

    def _bearbeite(self, neu: bool):
        """Neue Skala mit den Farben der gewaehlten oder die gewaehlte eigene aendern."""
        alt = self.skala.currentData()
        name, nr = alt, 1
        if neu:
            name = _t("Eigene Skala")
            while name in self._skalen:
                nr += 1
                name = _t("Eigene Skala {nr}", nr=nr)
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
            groessenname(g)
            for p in self._staende
            for g, d in p.darstellung.items()
            if d.farbskala == name and g != self._groesse
        }
        if nutzer:
            Meldung.warning(
                self,
                self.windowTitle(),
                _t(
                    "„{name}“ wird noch gebraucht für: {nutzer}. Dort zuerst eine andere Farbskala "
                    "wählen.",
                    name=name,
                    nutzer=", ".join(sorted(nutzer)),
                ),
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
                self.farbe_ueber.farbe if daneben else None, self.bezug.currentData(),
            )  # fmt: skip
        ziel, linien = self.zielbereich.isChecked(), self.linien.isChecked()
        if ziel and not (self.mindestens.isChecked() or self.hoechstens.isChecked()):
            raise ValueError(_t("Der Zielbereich braucht eine untere oder obere Grenze."))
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
            Meldung.warning(self, self.windowTitle(), fehlertext(fehler))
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
            _t("Diese Skala bringt ihre Grenzen mit und gilt nur für diese Größe.")
            if eigene
            else _t("Die Farbskala gilt für alle Größen, alles andere nur für diese.")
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
        self.ziel.setVisible(self.bezug.currentData() is None)
        # Kinder einer Gruppe ohne Haken schaltet Qt selbst aus
        for knopf in (self.farbe_unter, self.farbe_ueber):
            knopf.setEnabled(self.ausserhalb.isChecked())


def _reihe(*teile) -> QHBoxLayout:
    reihe = QHBoxLayout()
    for teil in teile:
        reihe.addWidget(Beschriftung(teil) if isinstance(teil, str) else teil)
    reihe.addStretch(1)
    return reihe


def _streifen(skala: Farbskala | str) -> QIcon:
    return QIcon(streifen(skala, STREIFEN.width(), STREIFEN.height()))
