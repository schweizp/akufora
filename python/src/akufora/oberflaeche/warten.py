# SPDX-License-Identifier: GPL-3.0-or-later
"""Laengere Aufgaben, auf die das Fenster warten muss: Es zeigt, dass es arbeitet."""

import sys
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager

from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QProgressBar, QVBoxLayout, QWidget

from akufora.oberflaeche.felder import px
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.sprache import uebersetze as _t

SOFORT_S = 0.15  # was schneller fertig ist, braucht kein Fenster


@contextmanager
def wartezeiger():
    """Sanduhr als Mauszeiger, ausser unter macOS: Dort stuerzt Qt 6.11 dabei ab."""
    umstellen = sys.platform != "darwin"
    if umstellen:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        yield
    finally:
        if umstellen:
            QApplication.restoreOverrideCursor()


class Wartefenster(QDialog):
    """Sperrt die Bedienung und geht erst zu, wenn die Aufgabe fertig ist."""

    def __init__(self, text: str, eltern: QWidget | None = None):
        super().__init__(eltern)
        self.setWindowTitle(_t("Bitte warten"))
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setModal(True)
        self._text, self._start, self._anteil = text, time.monotonic(), None
        self.text = Beschriftung(wordWrap=True)
        self.balken = balken = QProgressBar(minimum=0, maximum=0)
        balken.setAccessibleName(_t("Aufgabe läuft"))
        spalte = QVBoxLayout(self)
        spalte.addWidget(self.text)
        spalte.addWidget(balken)
        self.setMinimumWidth(px(self, 380))
        self.zeige_dauer()

    def zeige_dauer(self):
        dauer = time.monotonic() - self._start
        self.text.setText(
            self._text + (_t("\nläuft seit {dauer:.0f} s", dauer=dauer) if dauer >= 2 else "\n")
        )

    def zeige_anteil(self, anteil: float | None):
        """0 bis 1; None laesst den Balken nur laufen."""
        if anteil is not None:
            self.balken.setMaximum(100)
            self.balken.setValue(min(int(100 * anteil), 99))  # fertig ist erst, wenn es zugeht

    def reject(self):
        """Escape schliesst nicht, denn die Aufgabe liefe weiter."""

    def closeEvent(self, ereignis):
        ereignis.ignore()


def warte_auf(eltern: QWidget | None, text: str, aufgabe: Callable, *werte, **angaben):
    """Rueckgabe oder Ausnahme von aufgabe; sie laeuft nebenher und darf Qt nicht anfassen."""
    return _warte(eltern, text, aufgabe, werte, angaben, {})


def warte_mit_verlauf(eltern: QWidget | None, text: str, aufgabe: Callable, *werte, **angaben):
    """Wie `warte_auf`; aufgabe bekommt dazu `verlauf` und ruft es mit dem Anteil 0 bis 1."""
    stand = {}
    angaben["verlauf"] = lambda anteil: stand.update(anteil=anteil)
    return _warte(eltern, text, aufgabe, werte, angaben, stand)


def _warte(eltern, text: str, aufgabe: Callable, werte, angaben: dict, stand: dict):
    ausgang = {}

    def fuehre_aus():
        try:
            ausgang["wert"] = aufgabe(*werte, **angaben)
        except BaseException as fehler:  # weiter unten im Hauptfaden neu geworfen
            ausgang["fehler"] = fehler

    faden = threading.Thread(target=fuehre_aus, daemon=True)
    with wartezeiger():
        faden.start()
        faden.join(SOFORT_S)
        if faden.is_alive():
            _zeige_bis_fertig(faden, text, QApplication.activeModalWidget() or eltern, stand)
    if "fehler" in ausgang:
        raise ausgang["fehler"]
    return ausgang["wert"]


def _zeige_bis_fertig(faden: threading.Thread, text: str, eltern: QWidget | None, stand: dict):
    fenster, schleife = Wartefenster(text, eltern), QEventLoop()

    def sieh_nach():
        fenster.zeige_dauer()
        fenster.zeige_anteil(stand.get("anteil"))
        if not faden.is_alive():
            schleife.quit()

    takt = QTimer(interval=50)
    takt.timeout.connect(sieh_nach)
    takt.start()
    fenster.show()
    schleife.exec()
    takt.stop()
    faden.join()  # auch wenn das Programm die Schleife vorzeitig beendet
    fenster.hide()
    fenster.deleteLater()
