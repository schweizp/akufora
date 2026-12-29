# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstellungen des Programms, die ueber den Neustart gelten, und ihr Dialog."""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFormLayout, QGroupBox, QLabel, QPushButton, QVBoxLayout

from akufora import gpu
from akufora.oberflaeche import merkliste
from akufora.oberflaeche.dialoge import _Dialog
from akufora.oberflaeche.felder import Auswahl, px
from akufora.oberflaeche.warten import warte_auf

#: Name -> moegliche Werte und ihre Beschriftung, der erste gilt ohne eigene Wahl
MOEGLICH = {
    "ausgabesprache": {"de": "Deutsch", "en": "Englisch"},
    "farbschema": {"system": "wie das Betriebssystem", "hell": "hell", "dunkel": "dunkel"},
    "grafikkarte": {
        "auto": "automatisch, wenn es sich lohnt",
        "an": "immer, auch eingebaute Grafik",
        "aus": "nicht zum Rechnen nutzen",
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


def _wahl(name: str) -> Auswahl:
    feld = Auswahl()
    for wert, text in MOEGLICH[name].items():
        feld.addItem(text, wert)
    feld.setCurrentIndex(feld.findData(lies(name)))
    return feld


class Einstellungen(_Dialog):
    """OK speichert und wendet an, Abbrechen laesst alles, wie es war."""

    def __init__(self, eltern=None):
        super().__init__("Einstellungen", eltern)
        self.felder = {name: _wahl(name) for name in MOEGLICH}
        spalte = QVBoxLayout(self)

        def gruppe(titel: str) -> QFormLayout:
            kasten = QGroupBox(titel)
            form = QFormLayout(kasten)
            spalte.addWidget(kasten)
            return form

        form = gruppe("Sprache")
        form.addRow("Report und Tabellen", self.felder["ausgabesprache"])
        form.addRow(QLabel("Die Oberfläche selbst gibt es bisher nur auf Deutsch.", wordWrap=True))
        form = gruppe("Darstellung")
        form.addRow("Farbschema", self.felder["farbschema"])
        form = gruppe("Grafikkarte")
        form.addRow("Beim Rechnen", self.felder["grafikkarte"])
        self.pruefen, self.befund = QPushButton("Grafikkarte prüfen"), QLabel(wordWrap=True)
        self.pruefen.setAutoDefault(False)
        self.pruefen.clicked.connect(self._pruefe)
        form.addRow(self.pruefen)
        form.addRow(self.befund)
        self.befund.setText(
            "Sie beschleunigt Nachhall und Kennwerte bei vielen Plätzen. Ohne passende Karte "
            "rechnet der Prozessor."
        )
        if _VON_AUSSEN:
            self.felder["grafikkarte"].setEnabled(False)
            self.felder["grafikkarte"].setCurrentIndex(
                self.felder["grafikkarte"].findData(os.environ[UMGEBUNG].strip().lower())
            )
            self.felder["grafikkarte"].setToolTip(f"Festgelegt durch die Variable {UMGEBUNG}")
        spalte.addStretch()
        spalte.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 460))

    def _pruefe(self):
        try:
            alle = self.felder["grafikkarte"].currentData() == "an"
            name = warte_auf(self, "Grafikkarte wird geprüft …", gpu.pruefe, alle)
        except gpu.Fehlt as fehler:
            self.befund.setText(f"Gerechnet wird auf dem Prozessor. {fehler}.")
        else:
            self.befund.setText(f"„{name}“ rechnet richtig und lässt sich nutzen.")

    def accept(self):
        neu = {name: feld.currentData() for name, feld in self.felder.items() if feld.isEnabled()}
        merkliste.merke_einstellungen(neu)
        wende_an()
        super().accept()
