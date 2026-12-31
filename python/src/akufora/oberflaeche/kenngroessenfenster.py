# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenster zum Nachschlagen: Kenngroessen und Verfahren in einfachen Worten."""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage, QTextDocument
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

from akufora.oberflaeche.erklaerungen import als_html
from akufora.oberflaeche.felder import px
from akufora.oberflaeche.sprache import uebersetze as _t

BILDBREITE = 480


class Kenngroessenfenster(QDialog):
    def __init__(self, namen: dict[str, str], eltern=None):
        """namen: Verfahren -> Name in der Auswahl."""
        from akufora.oberflaeche import verfahrensbild  # erst hier: matplotlib bremst den Start

        super().__init__(eltern)
        self.setWindowTitle(_t("Kenngrößen und Verfahren"))
        self.text = QTextBrowser()
        self.text.setAccessibleName(_t("Erklärungen"))
        breite = px(self, BILDBREITE)
        dpi = breite * self.devicePixelRatioF() / verfahrensbild.ZOLL_BREIT
        bilder = {name: verfahrensbild.verfahren(name, dpi) for name in verfahrensbild.INHALT}
        bilder |= {"saal": verfahrensbild.saalschnitt(dpi), "legende": verfahrensbild.legende(dpi)}
        for name, png in bilder.items():
            self.text.document().addResource(
                QTextDocument.ResourceType.ImageResource, QUrl(name), QImage.fromData(png)
            )
        self.text.setHtml(als_html(namen, breite))
        knoepfe = QDialogButtonBox()
        knoepfe.addButton(_t("Schließen"), QDialogButtonBox.ButtonRole.RejectRole)
        knoepfe.rejected.connect(self.reject)
        spalte = QVBoxLayout(self)
        spalte.addWidget(self.text)
        spalte.addWidget(knoepfe)
        self.resize(px(self, BILDBREITE + 60), px(self, 640))

    def zeige(self, groesse: str | None):
        """Blaettert zu dieser Kenngroesse."""
        if groesse:
            self.text.scrollToAnchor(groesse)
