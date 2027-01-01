# SPDX-License-Identifier: GPL-3.0-or-later
"""Zeichnet das Hintergrundbild des Installationsfensters, einfach und doppelt aufgeloest.

    python installation/macos/hintergrund.py

Nur nach Aenderungen noetig, die Bilder sind eingecheckt.

Die Orte muessen zu `mac_paket.SYMBOLE` passen.
"""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen

BREITE, HOEHE = 660, 480
DUNKEL, GRAU, BLAU = "#1d2733", "#4b5663", "#2f6fb0"
DEUTSCH = """1. Akufora öffnen, die Meldung mit „Fertig“ schließen
2. Systemeinstellungen > Datenschutz & Sicherheit
3. Ganz unten „Dennoch öffnen“ wählen"""
ENGLISCH = """1. Open Akufora, close the message with “Done”
2. System Settings > Privacy & Security
3. At the bottom, choose “Open Anyway”"""


def zeichne(faktor: int) -> QImage:
    bild = QImage(BREITE * faktor, HOEHE * faktor, QImage.Format.Format_RGB32)
    # Weiss wie das Fenster neben dem Bild; die Namen schreibt der Finder schwarz
    bild.fill(QColor("#ffffff"))
    maler = QPainter(bild)
    maler.scale(faktor, faktor)
    maler.setRenderHints(
        QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
    )

    def schreibe(text, x, y, groesse, farbe=DUNKEL, fett=False, mittig=False):
        schrift = QFont("Arial")
        schrift.setPixelSize(groesse)
        schrift.setBold(fett)
        maler.setFont(schrift)
        maler.setPen(QColor(farbe))
        seite = Qt.AlignmentFlag.AlignHCenter if mittig else Qt.AlignmentFlag.AlignLeft
        maler.drawText(QRectF(x, y, BREITE - 2 * x, 80), seite, text)

    schreibe("Akufora auf „Applications“ ziehen", 0, 20, 20, fett=True, mittig=True)
    schreibe("Drag Akufora onto “Applications”", 0, 48, 15, GRAU, mittig=True)
    stift = QPen(QColor(BLAU), 7)
    stift.setCapStyle(Qt.PenCapStyle.RoundCap)
    stift.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    maler.setPen(stift)
    maler.drawLine(QPointF(286, 165), QPointF(374, 165))
    maler.drawPolyline([QPointF(352, 143), QPointF(374, 165), QPointF(352, 187)])
    maler.setPen(Qt.PenStyle.NoPen)
    maler.setBrush(QColor("#eef1f5"))
    maler.drawRoundedRect(QRectF(24, 268, 612, 192), 10, 10)
    schreibe("Beim ersten Öffnen blockiert macOS das Programm:", 40, 280, 14, fett=True)
    schreibe(DEUTSCH, 40, 301, 13)
    schreibe(
        "macOS blocks the app when it is first opened:", 40, 368, 14, GRAU, fett=True
    )
    schreibe(ENGLISCH, 40, 389, 13, GRAU)
    maler.end()
    return bild


if __name__ == "__main__":
    app = QGuiApplication([])
    for faktor, zusatz in ((1, ""), (2, "@2x")):
        zeichne(faktor).save(str(Path(__file__).with_name(f"hintergrund{zusatz}.png")))
