# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstellungen des Programms, die ueber den Neustart gelten, und ihr Dialog."""

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QGroupBox, QPushButton, QVBoxLayout

from akufora import gpu
from akufora.oberflaeche import merkliste
from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, Zahlenfeld, px
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf
from akufora.texte import grundsprache

_AUSGABEN = {"de": _t("Deutsch"), "en": _t("Englisch")}
_DACHPROZENT = (10, 0, 20, 30, 40, 50, 60, 70)
DACHHOEHE_M = (3.0, 0.5, 50.0)  # ohne eigene Wahl, kleinste und groesste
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
    "dach": {"fest": _t("wie gebaut"), "durchsichtig": _t("durchsichtig")},
    "dachdeckkraft": {str(p): f"{p} %" if p else _t("ausgeblendet") for p in _DACHPROZENT},
    "maustaste": {"verschiebt": _t("verschiebt"), "dreht": _t("dreht")},
    "mausrad": {"vor": _t("nach vorn holt heran"), "zurueck": _t("nach vorn schiebt weg")},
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
FEINSCHRITT = 0.25  # einer Raste des Mausrads bei gedrueckter Umschalttaste
_VON_AUSSEN = bool(os.environ.get(UMGEBUNG))  # beim Start gesetzt, geht vor


def lies(name: str) -> str:
    """Eigene Wahl; ohne sie oder nach einem Fehler in der Datei der erste moegliche Wert."""
    wert = merkliste.einstellungen().get(name)
    return wert if isinstance(wert, str) and wert in MOEGLICH[name] else next(iter(MOEGLICH[name]))


def radschritte(ereignis) -> float:
    """Rasten des Mausrads, positiv holt heran; Trackpads melden auch Bruchteile.

    Mit der Umschalttaste geht es feiner, siehe `FEINSCHRITT`.
    """
    weg = ereignis.angleDelta()
    schritte = weg.y() / 120
    if ereignis.modifiers() & Qt.KeyboardModifier.ShiftModifier:
        # macOS macht daraus eine Bewegung zur Seite
        schritte = FEINSCHRITT * (weg.y() or weg.x()) / 120
    return -schritte if lies("mausrad") == "zurueck" else schritte


def dachhilfe() -> str:
    return _t(
        "Macht alles über einer einstellbaren Höhe durchsichtig, damit Dach und Träger die Sicht "
        "in den Saal nicht verdecken. Nur im Bild, gerechnet wird immer mit dem ganzen Raum."
    )


def wende_an():
    """Beim Start und nach jeder Aenderung. Der Rechenprozess erbt die Umgebung."""
    if not _VON_AUSSEN:
        os.environ[UMGEBUNG] = lies("grafikkarte")
    schema = _SCHEMA[lies("farbschema")]
    hinweise = QGuiApplication.styleHints()
    if hasattr(hinweise, "setColorScheme"):  # ab Qt 6.8
        hinweise.setColorScheme(schema)


def dachhoehe_m() -> float:
    """Ab welcher Hoehe ueber dem tiefsten Punkt des Raums das Dach durchsichtig wird."""
    vorgabe, von, bis = DACHHOEHE_M
    wert = merkliste.einstellungen().get("dachhoehe_m")
    zahl = isinstance(wert, int | float) and not isinstance(wert, bool)
    return float(wert) if zahl and von <= wert <= bis else vorgabe


def hoehenfeld() -> Zahlenfeld:
    feld = zahlenfeld(dachhoehe_m(), *DACHHOEHE_M[1:], schritt=0.25, einheit="m")
    feld.setAccessibleName(_t("Höhe, ab der das Dach durchsichtig ist"))
    feld.setToolTip(
        _t(
            "Über dieser Höhe ist der Raum durchsichtig, gemessen ab seinem tiefsten Punkt. "
            "Niedriger, wenn noch Träger oder Decken die Sicht verdecken."
        )
    )
    return feld


def deckkraefte(name: str = "kartendeckkraft") -> list[str]:
    """Moegliche Werte einer Deckkraft in Prozent, der Groesse nach."""
    return sorted(MOEGLICH[name], key=int)


def _wahl(name: str) -> Auswahl:
    feld = Auswahl()
    for wert in deckkraefte(name) if name.endswith("deckkraft") else MOEGLICH[name]:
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
        form.addRow(Beschriftung(_t("Die Oberfläche wechselt beim nächsten Start."), wordWrap=True))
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
        dach, dachkraft = self.felder["dach"], self.felder["dachdeckkraft"]
        self.dachhoehe = hoehenfeld()
        form.addRow(_t("Dach im 3D-Bild"), dach)
        form.addRow(_t("Durchsichtig ab"), self.dachhoehe)
        form.addRow(_t("Deckkraft des Dachs"), dachkraft)
        dach.setToolTip(klar(dachhilfe()))

        def schalte_dach():
            an = dach.currentData() == "durchsichtig"
            self.dachhoehe.setEnabled(an)
            dachkraft.setEnabled(an)

        dach.currentIndexChanged.connect(schalte_dach)
        schalte_dach()
        form = gruppe(_t("Maus"))
        form.addRow(_t("Mittlere Taste im 3D-Bild"), self.felder["maustaste"])
        form.addRow(_t("Mausrad"), self.felder["mausrad"])
        self.felder["mausrad"].setToolTip(
            _t("Mit gedrückter Umschalttaste holt das Mausrad in kleinen Schritten heran.")
        )
        self.felder["maustaste"].setToolTip(
            _t(
                "Mit gedrückter Umschalttaste gilt das andere. Die linke Taste dreht immer, die "
                "rechte verschiebt immer."
            )
        )
        form = gruppe(_t("Grafikkarte"))
        form.addRow(_t("Beim Rechnen"), self.felder["grafikkarte"])
        self.pruefen, self.befund = (
            QPushButton(_t("Grafikkarte prüfen")),
            Beschriftung(wordWrap=True),
        )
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
                klar(_t("Festgelegt durch die Variable {umgebung}", umgebung=UMGEBUNG))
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
        neu = {n: w for n, w in neu.items() if w != self._vorher[n]}
        if self.dachhoehe.isEnabled() and self.dachhoehe.value() != dachhoehe_m():
            neu["dachhoehe_m"] = self.dachhoehe.value()
        merkliste.merke_einstellungen(neu)
        wende_an()
        super().accept()
