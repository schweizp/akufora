# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstellungen des Programms, die ueber den Neustart gelten, und ihr Dialog."""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QGroupBox, QLabel, QPushButton, QVBoxLayout

from akufora import gpu
from akufora.oberflaeche import merkliste
from akufora.oberflaeche.dialoge import _Dialog
from akufora.oberflaeche.felder import Auswahl, Formular, px
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf
from akufora.texte import grundsprache

_AUSGABEN = {"de": _t("Deutsch"), "en": _t("Englisch")}
#: Name -> moegliche Werte und ihre Beschriftung, der erste gilt ohne eigene Wahl
MOEGLICH = {
    "sprache": {"system": _t("wie das Betriebssystem"), "de": "Deutsch", "en": "English"},
    # Ohne eigene Wahl wie die Oberflaeche
    "ausgabesprache": dict(sorted(_AUSGABEN.items(), key=lambda s: s[0] != grundsprache())),
    "farbschema": {
        "system": _t("wie das Betriebssystem"),
        "hell": _t("hell"),
        "dunkel": _t("dunkel"),
    },
    "publikumshoehe": {"boden": _t("auf dem Boden"), "ohr": _t("in Ohrhöhe")},
    # In Prozent; nur in Ohrhoehe, wo die Karte sonst Hoerplaetze und Boden verdeckt
    "kartendeckkraft": {str(p): f"{p} %" for p in (70, 20, 30, 40, 50, 60, 80, 90, 100)},
    "grafikkarte": {
        "auto": _t("automatisch, wenn es sich lohnt"),
        "an": _t("immer, auch eingebaute Grafik"),
        "aus": _t("nicht zum Rechnen nutzen"),
    },
}
_SCHEMA = {
    "system": Qt.ColorScheme.Unknown,
    "hell": Qt.ColorScheme.Light,
    "dunkel": Qt.ColorScheme.Dark,
}
UMGEBUNG = "AKUFORA_GPU"
_VON_AUSSEN = bool(os.environ.get(UMGEBUNG))  # beim Start gesetzt, geht vor


def lies(name: str) -> str:
    """Eigene Wahl; ohne sie oder nach einem Fehler in der Datei der erste moegliche Wert."""
    wert = merkliste.einstellungen().get(name)
    return wert if isinstance(wert, str) and wert in MOEGLICH[name] else next(iter(MOEGLICH[name]))


def wende_an():
    """Beim Start und nach jeder Aenderung. Der Rechenprozess erbt die Umgebung."""
    if not _VON_AUSSEN:
        os.environ[UMGEBUNG] = lies("grafikkarte")
    schema = _SCHEMA[lies("farbschema")]
    hinweise = QGuiApplication.styleHints()
    if hasattr(hinweise, "setColorScheme"):  # ab Qt 6.8
        hinweise.setColorScheme(schema)


def deckkraefte() -> list[str]:
    """Moegliche Werte der Deckkraft in Prozent, der Groesse nach."""
    return sorted(MOEGLICH["kartendeckkraft"], key=int)


def _wahl(name: str) -> Auswahl:
    feld = Auswahl()
    for wert in deckkraefte() if name == "kartendeckkraft" else MOEGLICH[name]:
        text = MOEGLICH[name][wert]
        feld.addItem(text, wert)
    feld.setCurrentIndex(feld.findData(lies(name)))
    return feld


class Einstellungen(_Dialog):
    """OK speichert und wendet an, Abbrechen laesst alles, wie es war."""

    def __init__(self, eltern=None):
        super().__init__(_t("Einstellungen"), eltern)
        self.felder = {name: _wahl(name) for name in MOEGLICH}
        self._vorher = {name: feld.currentData() for name, feld in self.felder.items()}
        spalte = QVBoxLayout(self)

        def gruppe(titel: str) -> Formular:
            kasten = QGroupBox(titel)
            form = Formular(kasten)
            spalte.addWidget(kasten)
            return form

        form = gruppe("Sprache / Language")  # zu finden, auch wenn gerade die falsche gilt
        form.addRow(_t("Oberfläche"), self.felder["sprache"])
        form.addRow(QLabel(_t("Die Oberfläche wechselt beim nächsten Start."), wordWrap=True))
        form.addRow(_t("Report und Tabellen"), self.felder["ausgabesprache"])
        form = gruppe(_t("Darstellung"))
        form.addRow(_t("Farbschema"), self.felder["farbschema"])
        hoehe, deckkraft = self.felder["publikumshoehe"], self.felder["kartendeckkraft"]
        form.addRow(_t("Publikumsflächen"), hoehe)
        form.addRow(_t("Deckkraft der Karte"), deckkraft)
        hoehe.setToolTip(
            _t(
                "Wo Umriss und Karte im 3D-Bild liegen. Gerechnet wird immer in Ohrhöhe. Beim "
                "Blick vom Hörplatz liegen sie auf dem Boden."
            )
        )

        def schalte():
            deckkraft.setEnabled(hoehe.currentData() == "ohr")

        hoehe.currentIndexChanged.connect(schalte)
        schalte()
        form = gruppe(_t("Grafikkarte"))
        form.addRow(_t("Beim Rechnen"), self.felder["grafikkarte"])
        self.pruefen, self.befund = QPushButton(_t("Grafikkarte prüfen")), QLabel(wordWrap=True)
        self.pruefen.setAutoDefault(False)
        self.pruefen.clicked.connect(self._pruefe)
        form.addRow(self.pruefen)
        form.addRow(self.befund)
        self.befund.setText(
            _t(
                "Sie beschleunigt Nachhall und Kennwerte bei vielen Plätzen. Ohne passende Karte "
                "rechnet der Prozessor."
            )
        )
        if _VON_AUSSEN:
            self.felder["grafikkarte"].setEnabled(False)
            self.felder["grafikkarte"].setCurrentIndex(
                self.felder["grafikkarte"].findData(os.environ[UMGEBUNG].strip().lower())
            )
            self.felder["grafikkarte"].setToolTip(
                _t("Festgelegt durch die Variable {umgebung}", umgebung=UMGEBUNG)
            )
        spalte.addStretch()
        spalte.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 460))

    def _pruefe(self):
        try:
            alle = self.felder["grafikkarte"].currentData() == "an"
            name = warte_auf(self, _t("Grafikkarte wird geprüft …"), gpu.pruefe, alle)
        except gpu.Fehlt as fehler:
            self.befund.setText(
                _t("Gerechnet wird auf dem Prozessor. {fehler}.", fehler=fehlertext(fehler))
            )
        else:
            self.befund.setText(_t("„{name}“ rechnet richtig und lässt sich nutzen.", name=name))

    def accept(self):
        # Nur Geaendertes: Der Report folgt sonst nicht mehr der Sprache der Oberflaeche
        neu = {name: feld.currentData() for name, feld in self.felder.items() if feld.isEnabled()}
        merkliste.merke_einstellungen({n: w for n, w in neu.items() if w != self._vorher[n]})
        wende_an()
        super().accept()
