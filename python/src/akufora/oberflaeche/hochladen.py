# SPDX-License-Identifier: GPL-3.0-or-later
"""Das geoeffnete Projekt auf die Web-Plattform hochladen: Anmeldung, Ziel, Uebertragung."""

import contextlib
import tempfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QLineEdit,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from akufora.oberflaeche import merkliste
from akufora.oberflaeche.dialoge import _Dialog, groessentext
from akufora.oberflaeche.felder import Auswahl, Formular, px
from akufora.oberflaeche.klartext import Beschriftung, Meldung
from akufora.oberflaeche.plattform import Abgebrochen, Plattform, Plattformfehler
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf, wartezeiger


class Anmeldung(_Dialog):
    """Adresse, Name und Passwort; schliesst erst, wenn die Anmeldung gelungen ist."""

    def __init__(self, eltern=None):
        super().__init__(_t("An der Web-Plattform anmelden"), eltern)
        self.plattform: Plattform | None = None
        adresse, name = merkliste.plattform()
        self.adresse, self.name = QLineEdit(adresse), QLineEdit(name)
        self.adresse.setPlaceholderText("https://")
        self.passwort = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.code = QLineEdit(maxLength=10)
        self.code.setPlaceholderText("123456")
        self.formular = formular = Formular()
        formular.addRow(_t("Adresse"), self.adresse)
        formular.addRow(_t("Anmeldename"), self.name)
        formular.addRow(_t("Passwort"), self.passwort)
        formular.addRow(_t("Code aus der App"), self.code)
        formular.setRowVisible(self.code, False)
        hinweis = Beschriftung(
            _t(
                "Konten legt an, wer die Plattform betreut. Akufora merkt sich Adresse und Name, "
                "aber nicht das Passwort. Du bleibst angemeldet, bis du Akufora beendest."
            ),
            wordWrap=True,
        )
        self.meldung = Beschriftung(wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self.meldung.setStyleSheet("font-weight: bold")
        self.meldung.hide()
        self.ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(_t("Anmelden"))
        aufbau = QVBoxLayout(self)
        aufbau.addLayout(formular)
        for teil in (hinweis, self.meldung, self.knoepfe):
            aufbau.addWidget(teil)
        self.setMinimumWidth(px(self, 440))
        for feld in (self.adresse, self.name, self.passwort, self.code):
            feld.textChanged.connect(self._pruefe)
        self._pruefe()
        leer = [f for f in (self.adresse, self.name) if not f.text()]
        (leer or [self.passwort])[0].setFocus()

    def _pruefe(self):
        felder = [self.adresse, self.name, self.passwort] + [self.code] * self._mit_code
        self.ok.setEnabled(all(f.text().strip() for f in felder))

    @property
    def _mit_code(self) -> bool:
        return self.formular.isRowVisible(self.code)

    def accept(self):
        self.ok.setEnabled(False)
        try:
            plattform = Plattform(self.adresse.text())
            with wartezeiger():
                plattform.melde_an(self.name.text().strip(), self.passwort.text(), self.code.text())
        except (ValueError, Plattformfehler) as fehler:
            code_noetig = getattr(fehler, "status", 0) == 428
            erstmals = code_noetig and not self._mit_code
            if erstmals:
                self.formular.setRowVisible(self.code, True)
            self.meldung.setText(
                _t("Dein Konto hat einen zweiten Faktor. Bitte den Code aus der App eingeben.")
                if erstmals
                else str(fehler)
            )
            self.meldung.show()
            self._pruefe()
            falsch = self.adresse if isinstance(fehler, ValueError) else self.passwort
            falsch = self.code if code_noetig else falsch
            falsch.setFocus()
            falsch.selectAll()
            return
        self.passwort.clear()
        self.code.clear()
        self.plattform = plattform
        merkliste.merke_plattform(plattform.adresse, self.name.text().strip())
        super().accept()


class Webziel(QWidget):
    """Wohin auf der Plattform: ein vorhandenes Projekt oder ein neues, dazu ein Kommentar."""

    bereit = Signal(bool)  # ob alles Noetige angegeben ist

    def __init__(self, plattform: Plattform, projekte: list[dict], name: str):
        super().__init__()
        self.projekte = projekte
        self.darf_anlegen = plattform.ich.get("anlegen") is not False
        self.wechseln = False
        konto = Beschriftung(
            _t(
                "Angemeldet als {name} bei {adresse}",
                name=plattform.ich["anzeigename"],
                adresse=QUrl(plattform.adresse).host(),
            ),
            wordWrap=True,
            textFormat=Qt.TextFormat.PlainText,
        )
        abmelden = QPushButton(_t("Abmelden"))
        abmelden.setAutoDefault(False)
        abmelden.clicked.connect(self._wechsle)
        kopf = QHBoxLayout()
        kopf.addWidget(konto, 1)
        kopf.addWidget(abmelden)
        self.ziel = Auswahl()
        # Ohne das Recht bleibt der erste Eintrag, sonst waere ungefragt ein Projekt gewaehlt
        self.ziel.addItem(_t("Neues Projekt") if self.darf_anlegen else _t("Bitte wählen"))
        self.ziel.addItems([_mit_besitzer(p) for p in projekte])
        self.name = QLineEdit(name[:200], maxLength=200)
        self.kommentar = QLineEdit(maxLength=1000)
        self.kommentar.setPlaceholderText(_t("Was ist neu? Zum Beispiel: Delays ergänzt"))
        self.formular = Formular()
        self.formular.addRow(_t("Hochladen in"), self.ziel)
        self.formular.addRow(_t("Name"), self.name)
        self.formular.addRow(_t("Kommentar"), self.kommentar)
        self.hinweis = Beschriftung(wordWrap=True)
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, px(self, 6))
        aufbau.addLayout(kopf)
        aufbau.addLayout(self.formular)
        aufbau.addWidget(self.hinweis)
        # Vorgewaehlt nur ein eigenes, und nur wenn es das einzige gleichnamige ist: Ein fremdes
        # bekaeme die ganze Projektdatei, und freigeben kann es jeder ohne Rueckfrage
        gleich = [
            i for i, p in enumerate(projekte, 1) if p["name"] == name and p["rolle"] == "besitzen"
        ]
        self.ziel.currentIndexChanged.connect(self.zeige)
        self.name.textChanged.connect(self.zeige)
        self.ziel.setCurrentIndex(gleich[0] if len(gleich) == 1 else 0)
        self.zeige()

    @property
    def projekt(self) -> dict | None:
        """Das gewaehlte Projekt; None fuer ein neues."""
        i = self.ziel.currentIndex()
        return self.projekte[i - 1] if i > 0 else None

    def zeige(self):
        neu = self.projekt is None
        self.formular.setRowVisible(self.name, neu and self.darf_anlegen)
        self.bereit.emit(not neu or (self.darf_anlegen and bool(self.name.text().strip())))
        if neu and not self.darf_anlegen:
            self.hinweis.setText(
                _t(
                    "Dein Konto darf keine Projekte anlegen. Wähle eines, das dir zum Bearbeiten "
                    "freigegeben ist, oder frage, wer die Plattform betreut."
                )
            )
            return
        self.hinweis.setText(
            _t("Zuerst siehst nur du das Projekt. Freigeben kannst du es danach im Browser.")
            if neu
            else _t(
                "Es entsteht eine neue Fassung, frühere bleiben erhalten. Sehen können sie alle, "
                "denen das Projekt freigegeben ist."
            )
        )

    def _wechsle(self):
        self.wechseln = True
        self.window().reject()


def _mit_besitzer(projekt: dict) -> str:
    namen = projekt.get("besitzer")
    if projekt["rolle"] == "besitzen" or not isinstance(namen, list):
        return projekt["name"]
    namen = ", ".join(str(n) for n in namen)
    return _t("{projekt} (gehört {namen})", projekt=projekt["name"], namen=namen)


def frage_ziel(fenster, plattform: Plattform | None, name: str, frage_inhalt: Callable):
    """Meldet bei Bedarf an und fragt nach Ziel und Inhalt.

    frage_inhalt(webziel): zeigt den Dialog; Rueckgabe None bei Abbruch.
    Rueckgabe: Plattform (auch nach einem Abbruch noch angemeldet), Webziel und Inhalt, beide None
    bei Abbruch.
    """
    while True:
        if plattform is None or plattform.ich is None:
            dialog = Anmeldung(fenster)
            if not dialog.exec():
                return None, None, None
            plattform = dialog.plattform
        try:
            with wartezeiger():
                projekte = plattform.projekte()
        except Plattformfehler as fehler:
            if fehler.status == 401:
                continue
            _melde(fenster, fehler)
            return plattform, None, None
        ziel = Webziel(plattform, projekte, name)
        inhalt = frage_inhalt(ziel)
        if inhalt is not None:
            return plattform, ziel, inhalt
        if not ziel.wechseln:
            return plattform, None, None
        with contextlib.suppress(Plattformfehler), wartezeiger():
            plattform.melde_ab()
        plattform = None


def uebertrage(
    fenster, plattform: Plattform, ziel: Webziel, dateiname: str, schreibe: Callable[[Path], None]
) -> str | None:
    """Schreibt die Kopie in einen voruebergehenden Ordner und laedt sie hoch.

    Rueckgabe: Kennung des Projekts auf der Plattform, None wenn es nicht gelungen ist.
    """
    neu = None
    try:
        with tempfile.TemporaryDirectory(prefix="akufora-", ignore_cleanup_errors=True) as ordner:
            pfad = Path(ordner) / dateiname
            warte_auf(fenster, _t("Kopie wird vorbereitet"), schreibe, pfad)
            with wartezeiger():
                plattform.pruefe_platz(pfad.stat().st_size)
                if ziel.projekt is None:
                    neu = plattform.neues_projekt(ziel.name.text().strip())
            projekt = neu or ziel.projekt["id"]
            with _Fortschritt(fenster) as fortschritt:
                plattform.lade_hoch(projekt, pfad, ziel.kommentar.text().strip(), fortschritt.zeige)
        return projekt
    except Plattformfehler as fehler:
        if neu is not None:  # kein leeres Projekt zuruecklassen
            with contextlib.suppress(Plattformfehler), wartezeiger():
                plattform.entferne_leeres(neu)
        if not isinstance(fehler, Abgebrochen):
            _melde(fenster, fehler)
        return None


class _Fortschritt:
    def __init__(self, eltern):
        self.fenster = QProgressDialog(_t("Wird hochgeladen"), _t("Abbrechen"), 0, 1000, eltern)
        self.fenster.setWindowTitle(_t("Auf die Web-Plattform hochladen"))
        self.fenster.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.fenster.setAutoClose(False)
        self.fenster.setAutoReset(False)
        self.fenster.setMinimumWidth(px(self.fenster, 380))

    def __enter__(self):
        self.fenster.show()
        return self

    def __exit__(self, *_):
        self.fenster.hide()
        self.fenster.deleteLater()

    def zeige(self, fertig: int, gesamt: int) -> bool:
        self.fenster.setValue(1000 * fertig // gesamt)
        self.fenster.setLabelText(
            _t(
                "{fertig} von {gesamt} hochgeladen",
                fertig=groessentext(fertig),
                gesamt=groessentext(gesamt),
            )
            if fertig < gesamt
            else _t("Alles übertragen, der Server prüft die Datei")
        )
        return not self.fenster.wasCanceled()


def zeige_fertig(fenster, adresse: str):
    frage = Meldung(Meldung.Icon.Information, _t("Auf die Web-Plattform hochladen"), "")
    frage.setParent(fenster, frage.windowFlags())
    frage.setText(_t("Das Projekt ist hochgeladen."))
    frage.setInformativeText(
        _t("Im Browser kannst du es ansehen und freigeben. Dort meldest du dich eigens an.")
    )
    oeffnen = frage.addButton(_t("Im Browser öffnen"), Meldung.ButtonRole.AcceptRole)
    frage.setEscapeButton(frage.addButton(_t("Schließen"), Meldung.ButtonRole.RejectRole))
    frage.exec()
    if frage.clickedButton() is oeffnen:
        QDesktopServices.openUrl(QUrl(adresse))


def _melde(fenster, fehler: Plattformfehler):
    Meldung.warning(
        fenster, _t("Auf die Web-Plattform hochladen"), _t("Hochladen geht nicht: ") + str(fehler)
    )
