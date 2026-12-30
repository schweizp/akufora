# SPDX-License-Identifier: GPL-3.0-or-later
"""Texte so zeigen, wie sie sind. Qt liest sie sonst als HTML, sobald sie danach aussehen.

Namen kommen auch aus fremden Projektdateien: Als HTML gelesen, luede ein Name beim Oeffnen Bilder
von fremden Rechnern (Windows meldet sich dort von selbst an), und ein Verweis in einer Meldung
startete auf Klick ein Programm. In diesem Paket daher nie QLabel, QMessageBox oder Kurzhinweise
mit veraenderlichem Text ohne diese Bausteine; test_oberflaeche_klartext.py achtet darauf.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import Qt as QtText
from PySide6.QtWidgets import QLabel, QMessageBox


def klar(text: str) -> str:
    """Unveraendert, wenn Qt es ohnehin als reinen Text zeigt, sonst maskiert."""
    return QtText.convertFromPlainText(text) if QtText.mightBeRichText(text) else text


class Beschriftung(QLabel):
    def __init__(self, *werte, **angaben):
        super().__init__(*werte, **{"textFormat": Qt.TextFormat.PlainText} | angaben)


class Meldung(QMessageBox):
    """Die fertigen Meldungen von QMessageBox und eigene mit weiteren Knoepfen."""

    def __init__(self, bild=QMessageBox.Icon.NoIcon, titel="", text="", parent=None):
        super().__init__(bild, titel, klar(text), parent=parent)

    def setText(self, text: str):
        super().setText(klar(text))

    def setInformativeText(self, text: str):
        super().setInformativeText(klar(text))

    @staticmethod
    def question(eltern, titel: str, text: str, *rest):
        return QMessageBox.question(eltern, titel, klar(text), *rest)

    @staticmethod
    def warning(eltern, titel: str, text: str, *rest):
        return QMessageBox.warning(eltern, titel, klar(text), *rest)

    @staticmethod
    def critical(eltern, titel: str, text: str, *rest):
        return QMessageBox.critical(eltern, titel, klar(text), *rest)
