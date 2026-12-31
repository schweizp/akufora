# SPDX-License-Identifier: GPL-3.0-or-later
"""Startbild: Name, Version und was gerade geschieht, bis das Hauptfenster da ist.

Kein `QSplashScreen`: Dessen `show` haelt unter Windows den Start eine Sekunde auf.
"""

import json
import os
import time
from importlib import metadata

from PySide6.QtCore import QEventLoop, QLocale, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QImageReader, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from akufora_start.ordner import benutzerordner
from akufora_start.programm import symboldatei

BREITE, HOEHE = 460, 220
#: Flaeche, Rand, Name, uebriger Text
HELL = ("#ffffff", "#c4cad1", "#1d2733", "#55606d")
DUNKEL = ("#22282f", "#48525d", "#f1f4f7", "#b4bec9")
LAEDT = {"de": "Akufora wird geladen …", "en": "Loading Akufora …"}


def _einstellungen() -> dict:
    """Wie `akufora.oberflaeche.merkliste.einstellungen`, ohne dafuer den Rechenkern zu laden."""
    try:
        werte = json.loads((benutzerordner() / "fenster.json").read_text(encoding="utf-8"))
        werte = werte["einstellungen"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return werte if isinstance(werte, dict) else {}


def _sprache(wahl) -> str:
    """Dieselbe Regel wie `akufora.oberflaeche.sprache.stelle_ein`."""
    for kuerzel in (os.environ.get("AKUFORA_SPRACHE"), wahl):
        if kuerzel in ("de", "en"):
            return kuerzel
    system = QLocale.system().uiLanguages() or ["de"]
    return "de" if system[0].casefold().startswith("de") else "en"


def _version() -> str:
    try:
        return f"Version {metadata.version('akufora')}"
    except metadata.PackageNotFoundError:
        return ""


def _symbol() -> QImage | None:
    """Das groesste Bild der Symboldatei."""
    if (datei := symboldatei()) is None:
        return None
    leser = QImageReader(str(datei))
    bilder = []
    for nr in range(leser.imageCount()):
        leser.jumpToImage(nr)
        bilder.append(leser.read())
    return max(bilder, key=QImage.width, default=None)


class Startbild(QWidget):
    def __init__(self):
        art = Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
        super().__init__(None, art)
        wahl = _einstellungen()
        schema = wahl.get("farbschema")
        if schema not in ("hell", "dunkel"):
            dunkel = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            schema = "dunkel" if dunkel else "hell"
        self._farben = [QColor(f) for f in (DUNKEL if schema == "dunkel" else HELL)]
        self._symbol, self._version = _symbol(), _version()
        self._gezeichnet = False
        self.setWindowTitle("Akufora")
        self.setAccessibleName("Akufora")
        self.setFixedSize(BREITE, HOEHE)
        self.move(QApplication.primaryScreen().availableGeometry().center() - self.rect().center())
        self._text = ""
        self.melde(LAEDT[_sprache(wahl.get("sprache"))])

    def erscheine(self):
        """Zeigt es und wartet kurz, bis es wirklich gezeichnet ist: Danach laedt das Programm."""
        self.show()
        ende = time.monotonic() + 0.3
        while not self._gezeichnet and time.monotonic() < ende:
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)
        QApplication.processEvents()

    def melde(self, text: str):
        self._text = text
        self.setAccessibleDescription(text)
        if self.isVisible():
            self.repaint()  # sofort: Bis zum naechsten Schritt laeuft keine Ereignisschleife

    def paintEvent(self, _):
        flaeche, rand, name, uebrig = self._farben
        maler = QPainter(self)
        maler.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        maler.fillRect(self.rect(), flaeche)
        maler.setPen(rand)
        maler.drawRect(QRectF(0.5, 0.5, BREITE - 1, HOEHE - 1))
        if self._symbol is not None:
            maler.drawImage(QRectF(36, 42, 96, 96), self._symbol)
        schrift = QFont(self.font())
        links = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        for text, px, farbe, ort in (
            ("Akufora", 38, name, QRectF(156, 40, 280, 54)),
            (self._version, 15, uebrig, QRectF(158, 96, 280, 24)),
            (self._text, 13, uebrig, QRectF(36, 174, BREITE - 72, 24)),
        ):
            schrift.setPixelSize(px)
            schrift.setWeight(QFont.Weight.DemiBold if farbe is name else QFont.Weight.Normal)
            maler.setFont(schrift)
            maler.setPen(farbe)
            maler.drawText(ort, links, text)
        maler.end()
        self._gezeichnet = True
