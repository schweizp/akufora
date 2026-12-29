# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenster zum Nachschlagen: Kenngroessen und Verfahren in einfachen Worten."""

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

from akufora.oberflaeche.erklaerungen import als_html
from akufora.oberflaeche.felder import px
from akufora.oberflaeche.sprache import uebersetze as _t


class Kenngroessenfenster(QDialog):
    def __init__(self, namen: dict[str, str], eltern=None):
        """namen: Verfahren -> Name in der Auswahl."""
        super().__init__(eltern)
        self.setWindowTitle(_t("Kenngrößen und Verfahren"))
        self.text = QTextBrowser()
        self.text.setAccessibleName(_t("Erklärungen"))
        self.text.setHtml(als_html(namen))
        knoepfe = QDialogButtonBox()
        knoepfe.addButton(_t("Schließen"), QDialogButtonBox.ButtonRole.RejectRole)
        knoepfe.rejected.connect(self.reject)
        spalte = QVBoxLayout(self)
        spalte.addWidget(self.text)
        spalte.addWidget(knoepfe)
        self.resize(px(self, 480), px(self, 560))

    def zeige(self, groesse: str | None):
        """Blaettert zu dieser Kenngroesse."""
        if groesse:
            self.text.scrollToAnchor(groesse)
