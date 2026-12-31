# SPDX-License-Identifier: GPL-3.0-or-later
"""Projekte mit der Web-Plattform austauschen: Anmeldung, Oeffnen, Ziel, Uebertragung."""

import contextlib
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QProgressDialog,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.oberflaeche import merkliste
from akufora.oberflaeche.dialoge import _Dialog, groessentext
from akufora.oberflaeche.felder import Auswahl, Formular, px
from akufora.oberflaeche.klartext import Beschriftung, Meldung
from akufora.oberflaeche.plattform import Abgebrochen, Plattform, Plattformfehler
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_mit_verlauf, wartezeiger


class Anmeldung(_Dialog):
    """Adresse, Name und Passwort; schliesst erst, wenn die Anmeldung gelungen ist."""

    def __init__(self, eltern=None):
        super().__init__(_t("An der Web-Plattform anmelden"), eltern)
        self.plattform: Plattform | None = None
        adresse, name = merkliste.plattform()
        self.adresse, self.name = QLineEdit(adresse), QLineEdit(name)
        self.adresse.setPlaceholderText("https://")
        self.passwort = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.code = QLineEdit(maxLength=20)  # auch fuer Notfallcodes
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
                _t(
                    "Dein Konto hat einen zweiten Faktor. Bitte den Code aus der App "
                    "eingeben, ohne Handy einen Notfallcode."
                )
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


@dataclass(frozen=True)
class Zielwahl:
    """Was im Webziel gewaehlt war; bleibt gueltig, wenn dessen Dialog schon freigegeben ist."""

    projekt: dict | None  # None fuer ein neues
    name: str
    kommentar: str
    behalten: bool


class Webziel(QWidget):
    """Wohin auf der Plattform: ein vorhandenes Projekt oder ein neues, dazu ein Kommentar."""

    bereit = Signal(bool)  # ob alles Noetige angegeben ist

    def __init__(self, plattform: Plattform, projekte: list[dict], name: str, herkunft=()):
        """herkunft: siehe `Projekt.herkunft`; daran ist das ausgeliehene Projekt zu erkennen."""
        super().__init__()
        self.projekte, self.plattform = projekte, plattform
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
        self.behalten = QCheckBox(_t("Danach weiter daran arbeiten"))
        self.formular.addRow(self.behalten)
        self.hinweis = Beschriftung(wordWrap=True)
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, px(self, 6))
        aufbau.addLayout(kopf)
        aufbau.addLayout(self.formular)
        aufbau.addWidget(self.hinweis)
        # Vorgewaehlt nur ein eigenes, und nur wenn es das einzige gleichnamige ist: Ein fremdes
        # bekaeme die ganze Projektdatei, und freigeben kann es jeder ohne Rueckfrage
        # Ausgeliehen hat man es selbst, das ist sicher das richtige
        meine = [
            i
            for i, p in enumerate(projekte, 1)
            if plattform.ist_meins(p) and p.get("kennung") and p["kennung"] in herkunft
        ]
        gleich = meine or [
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

    def wahl(self) -> Zielwahl:
        """Abfragen, solange es den Dialog gibt: Nach exec() gibt PySide ihn samt Feldern frei."""
        return Zielwahl(
            self.projekt,
            self.name.text().strip(),
            self.kommentar.text().strip(),
            self.projekt is not None and self.behalten.isChecked(),
        )

    def zeige(self):
        neu = self.projekt is None
        belegt = not neu and self.projekt["ausleihe"] and not self.plattform.ist_meins(self.projekt)
        self.formular.setRowVisible(self.name, neu and self.darf_anlegen)
        self.formular.setRowVisible(self.behalten, not neu and not belegt)
        gut = self.darf_anlegen and bool(self.name.text().strip()) if neu else not belegt
        self.bereit.emit(gut)
        if belegt:
            self.hinweis.setText(
                arbeitstext(self.plattform, self.projekt)
                + _t(". So lange nimmt die Plattform von anderen keine neue Fassung an.")
            )
            return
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
            + _wartende(self.plattform, self.projekt)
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


def arbeitstext(plattform: Plattform, projekt: dict) -> str:
    """Bei wem das Projekt in Arbeit ist, sonst leer."""
    if projekt["ausleihe"] is None:
        return ""
    if plattform.ist_meins(projekt):
        return _t("In Arbeit bei dir")
    zeit = QDateTime.fromString(projekt["ausleihe"]["seit"], Qt.DateFormat.ISODateWithMs)
    return _t(
        "In Arbeit bei {name} seit {zeit}",
        name=projekt["ausleihe"]["benutzer"]["anzeigename"],
        zeit=QLocale().toString(zeit.toLocalTime(), QLocale.FormatType.ShortFormat),
    )


def _wartende(plattform: Plattform, projekt: dict) -> str:
    """Wer auf ein Projekt wartet, das man selbst ausgeliehen hat; mit Leerzeile davor."""
    if not plattform.ist_meins(projekt):
        return ""
    zeilen = []
    for a in projekt["anfragen"]:
        name, text = a["benutzer"]["anzeigename"], a["nachricht"]
        if text:
            zeilen.append(_t("{name} wartet auf dieses Projekt: „{text}“", name=name, text=text))
        else:
            zeilen.append(_t("{name} wartet auf dieses Projekt.", name=name))
    return "\n\n" + "\n".join(zeilen) if zeilen else ""


class Webauswahl(_Dialog):
    """Ein Projekt der Plattform zum Oeffnen; `bearbeiten` sagt, ob es ausgeliehen werden soll."""

    def __init__(self, plattform: Plattform, projekte: list[dict], eltern=None):
        super().__init__(_t("Von der Web-Plattform öffnen"), eltern)
        self.plattform, self.projekte, self.bearbeiten = plattform, projekte, False
        self.liste = QTreeWidget(rootIsDecorated=False)
        self.liste.setHeaderLabels([_t("Projekt"), _t("Fassungen"), _t("Stand")])
        for p in projekte:
            stand = arbeitstext(plattform, p) or _t("Frei")
            zeile = QTreeWidgetItem([_mit_besitzer(p), str(p.get("fassungen", "")), stand])
            zeile.setDisabled(not p.get("fassungen"))
            self.liste.addTopLevelItem(zeile)
        for spalte in (0, 1):
            self.liste.resizeColumnToContents(spalte)
        self.hinweis = Beschriftung(wordWrap=True)
        art = QDialogButtonBox.ButtonRole
        self.ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(_t("Zum Bearbeiten öffnen"))
        self.ansehen = self.knoepfe.addButton(_t("Nur ansehen"), art.ActionRole)
        self.anfragen = self.knoepfe.addButton(_t("Anfragen …"), art.ActionRole)
        self.ansehen.clicked.connect(self._nur_ansehen)
        self.anfragen.clicked.connect(self._frage_an)
        aufbau = QVBoxLayout(self)
        for teil in (self.liste, self.hinweis, self.knoepfe):
            aufbau.addWidget(teil)
        self.setMinimumSize(px(self, 640), px(self, 380))
        self.liste.currentItemChanged.connect(self._zeige)
        self._zeige()

    @property
    def projekt(self) -> dict | None:
        i = self.liste.indexOfTopLevelItem(self.liste.currentItem())
        return self.projekte[i] if i >= 0 and self.projekte[i].get("fassungen") else None

    def _zeige(self):
        p = self.projekt
        fremd = p is not None and p["ausleihe"] is not None and not self.plattform.ist_meins(p)
        darf = p is not None and p["rolle"] in ("bearbeiten", "besitzen")
        self.ok.setEnabled(darf and not fremd)
        self.ansehen.setEnabled(p is not None)
        self.anfragen.setEnabled(darf and fremd)
        if not self.projekte:
            text = _t("Noch keine Projekte. Lade eines hoch, oder lass dir eines freigeben.")
        elif p is None:
            text = _t("Ein Projekt wählen. Geöffnet wird immer die neueste Fassung.")
        elif not darf:
            text = _t("Dieses Projekt darfst du ansehen, aber keine neue Fassung hochladen.")
        elif fremd:
            text = _t(
                "{stand}. Du kannst es ansehen oder anfragen, dann steht dort, dass du wartest.",
                stand=arbeitstext(self.plattform, p),
            )
        else:
            text = _t(
                "„Zum Bearbeiten“ reserviert das Projekt für dich, bis du es wieder hochlädst oder "
                "im Browser zurückgibst."
            ) + _wartende(self.plattform, p)
        self.hinweis.setText(text)

    def accept(self):
        self.bearbeiten = True
        super().accept()

    def _nur_ansehen(self):
        self.bearbeiten = False
        super().accept()

    def _frage_an(self):
        text, ok = QInputDialog.getText(
            self, _t("Projekt anfragen"), _t("Nachricht (nicht nötig):")
        )
        if not ok:
            return
        try:
            with wartezeiger():
                self.plattform.frage_an(self.projekt["id"], text.strip())
        except Plattformfehler as fehler:
            grund = _t("Das Projekt ist inzwischen frei.") if fehler.status == 409 else fehler
            _melde(self, grund, _t("Anfragen geht nicht: "))
            return
        self.anfragen.setEnabled(False)
        self.hinweis.setText(
            _t("Angefragt. Im Browser siehst du, sobald das Projekt wieder frei ist.")
        )


def melde_an(fenster, plattform: Plattform | None, auch_lesen: bool = False):
    """Fragt bei Bedarf nach der Anmeldung. Rueckgabe: Plattform und Projekte, None bei Abbruch."""
    while True:
        if plattform is None or plattform.ich is None:
            dialog = Anmeldung(fenster)
            if not dialog.exec():
                return None, None
            plattform = dialog.plattform
        try:
            with wartezeiger():
                return plattform, plattform.projekte(auch_lesen)
        except Plattformfehler as fehler:
            if fehler.status != 401:
                _melde(fenster, fehler, _t("Die Plattform ist nicht erreichbar: "))
                return plattform, None


def hole(fenster, plattform: Plattform, projekt: dict, bearbeiten: bool, ziel: Path) -> bool:
    """Leiht das Projekt bei Bedarf aus und schreibt seine neueste Fassung nach ziel."""
    hatte = plattform.ist_meins(projekt)
    geliehen = False
    try:
        with wartezeiger():
            # Erst ausleihen, dann nachsehen: So kann danach keine neuere Fassung mehr kommen
            if bearbeiten:
                stand = plattform.leihe_aus(projekt["id"])
                geliehen = not hatte
            else:
                stand = plattform.projekt(projekt["id"])
        if not stand["fassungen"]:
            raise Plattformfehler(_t("Dieses Projekt hat keine Fassung mehr."))
        with tempfile.TemporaryDirectory(prefix="akufora-", ignore_cleanup_errors=True) as ordner:
            teil = Path(ordner) / "projekt.akufora"
            with _Fortschritt(fenster, _t("Von der Web-Plattform öffnen")) as fortschritt:
                plattform.lade_herunter(
                    projekt["id"], stand["fassungen"][0], teil, fortschritt.zeige
                )
            shutil.move(teil, ziel)
        return True
    except (Plattformfehler, OSError) as fehler:
        if geliehen:  # nicht fuer andere sperren, was nie angekommen ist
            with contextlib.suppress(Plattformfehler), wartezeiger():
                plattform.gib_zurueck(projekt["id"])
        if not isinstance(fehler, Abgebrochen):
            _melde(fenster, fehler, _t("Öffnen geht nicht: "))
        return False


def frage_ziel(
    fenster, plattform: Plattform | None, name: str, frage_inhalt: Callable, herkunft=()
):
    """Meldet bei Bedarf an und fragt nach Ziel und Inhalt.

    frage_inhalt(webziel): zeigt den Dialog; Rueckgabe None bei Abbruch, sonst Inhalt und
    `Webziel.wahl()`.
    Rueckgabe: Plattform (auch nach einem Abbruch noch angemeldet), Zielwahl und Inhalt, beide None
    bei Abbruch.
    """
    while True:
        plattform, projekte = melde_an(fenster, plattform)
        if projekte is None:
            return plattform, None, None
        ziel = Webziel(plattform, projekte, name, herkunft)
        antwort = frage_inhalt(ziel)
        if antwort is not None:
            inhalt, wahl = antwort
            return plattform, wahl, inhalt
        if not ziel.wechseln:
            return plattform, None, None
        with contextlib.suppress(Plattformfehler), wartezeiger():
            plattform.melde_ab()
        plattform = None


def uebertrage(
    fenster,
    plattform: Plattform,
    ziel: Zielwahl,
    dateiname: str,
    schreibe: Callable[..., None],
    herkunft: list[str],
) -> str | None:
    """Schreibt die Kopie mit schreibe(pfad, verlauf=...) voruebergehend und laedt sie hoch.

    Rueckgabe: Kennung des Projekts auf der Plattform, None wenn es nicht gelungen ist.
    """
    neu = None
    try:
        if ziel.projekt is not None:
            with wartezeiger():
                plattform.pruefe_herkunft(plattform.projekt(ziel.projekt["id"]), herkunft)
        with tempfile.TemporaryDirectory(prefix="akufora-", ignore_cleanup_errors=True) as ordner:
            pfad = Path(ordner) / dateiname
            warte_mit_verlauf(fenster, _t("Kopie wird vorbereitet"), schreibe, pfad)
            with wartezeiger():
                plattform.pruefe_platz(pfad.stat().st_size)
                if ziel.projekt is None:
                    neu = plattform.neues_projekt(ziel.name)
            projekt = neu or ziel.projekt["id"]
            titel = _t("Auf die Web-Plattform hochladen")
            with _Fortschritt(
                fenster, titel, _t("Alles übertragen, der Server prüft die Datei")
            ) as f:
                plattform.lade_hoch(projekt, pfad, ziel.kommentar, f.zeige, ziel.behalten)
        return projekt
    except Plattformfehler as fehler:
        if neu is not None:  # kein leeres Projekt zuruecklassen
            with contextlib.suppress(Plattformfehler), wartezeiger():
                plattform.entferne_leeres(neu)
        if not isinstance(fehler, Abgebrochen):
            _melde(fenster, fehler)
        return None


class _Fortschritt:
    def __init__(self, eltern, titel: str, danach: str = ""):
        """danach: Text, solange nach der Uebertragung noch auf den Server zu warten ist."""
        self.danach = danach
        self.fenster = QProgressDialog(_t("Wird übertragen"), _t("Abbrechen"), 0, 1000, eltern)
        self.fenster.setWindowTitle(titel)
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
                "{fertig} von {gesamt} übertragen",
                fertig=groessentext(fertig),
                gesamt=groessentext(gesamt),
            )
            if fertig < gesamt or not self.danach
            else self.danach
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


def _melde(fenster, fehler: Exception | str, davor: str = ""):
    text = (davor or _t("Hochladen geht nicht: ")) + str(fehler)
    Meldung.warning(fenster, _t("Web-Plattform"), text)
