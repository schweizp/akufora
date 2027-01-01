# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialoge: Material waehlen, Angaben zu Importen und zum Report."""

from collections.abc import Collection
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.benutzerdatenbank import Benutzerdatenbank, Vorhanden
from akufora.luft import Luft
from akufora.materialien import Eintrag, enthaelt
from akufora.oberflaeche import bearbeiten
from akufora.oberflaeche.felder import (
    Auswahl,
    Formular,
    Ganzzahlfeld,
    Tafel,
    Zahlenfeld,
    px,
    setze_groesse,
)
from akufora.oberflaeche.klartext import Beschriftung, Meldung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf
from akufora.texte import zahlentext

KURZ = 8  # so viele Zeilen sind ohne Blaettern zu sehen
LISTE_MAX = 30  # laengere Auswahllisten sind nicht mehr zu ueberblicken
OKTAVEN = {125: 8, 250: 11, 500: 14, 1000: 17, 2000: 20, 4000: 23}  # Hz -> Nummer der Terz
EINHEITEN = {
    _t("Meter"): 1.0,
    _t("Zentimeter"): 0.01,
    _t("Millimeter"): 0.001,
    _t("Zoll"): 0.0254,
    _t("Fuß"): 0.3048,
}


def groessentext(bytes_: float) -> str:
    """Dateigroesse in MB oder GB."""
    mb = bytes_ / 1e6
    if mb >= 1000:
        return f"{zahlentext(f'{mb / 1000:.1f}')} GB"
    return f"{mb:.0f} MB" if mb >= 1 else _t("weniger als 1 MB")


def dauertext(dauer_s: float) -> str:
    minuten = round(dauer_s) // 60
    if minuten < 60:
        return f"{minuten} min {round(dauer_s) % 60} s" if minuten else f"{dauer_s:.0f} s"
    return f"{minuten // 60} h {minuten % 60} min"


def ergebnisgroessentext(bytes_: float, genau: bool) -> str:
    """Wie `groessentext`; vor dem ersten Sichern ist die Groesse nur nach oben begrenzt."""
    text = groessentext(bytes_)
    return text if genau or bytes_ < 1e6 else _t("höchstens {groesse}", groesse=text)


def rechenzeittext(dauer_s: float | None) -> str:
    if dauer_s is None:
        return _t("nicht aufgezeichnet")
    return dauertext(dauer_s) if dauer_s >= 1 else _t("weniger als 1 s")


def zahlenfeld(wert: float, von: float, bis: float, stellen=2, schritt=0.1, einheit="") -> (
    Zahlenfeld
):  # fmt: skip
    feld = Zahlenfeld(minimum=von, maximum=bis, decimals=stellen, singleStep=schritt)
    feld.setSuffix(f" {einheit}" if einheit else "")
    feld.setKeyboardTracking(False)  # erst die fertige Zahl zaehlt
    feld.setValue(wert)
    return feld


class _Dialog(QDialog):
    def __init__(self, titel: str, eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(titel)
        art = QDialogButtonBox.StandardButton
        self.knoepfe = QDialogButtonBox(art.Ok | art.Cancel)
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)


class Weitergabe(_Dialog):
    """Was in die Kopie zum Weitergeben kommt; nennt vorher die importierten Daten darin.

    bytes_ohne, bytes_mit: ungefaehre Groesse der Datei ohne und mit Rechenergebnissen;
        bytes_mit None, wenn das Projekt keine Ergebnisse hat.
    daten: Zeilen aus `Projekt.importierte_daten`.
    karten: Titel der Karten, die in die 3D-Ansicht fuer den Browser koennen; None ohne Raum.
    mit_report: ob es Ergebnisse fuer einen Report gibt, der neben der 3D-Ansicht liegen kann.
    ziel: Feld ueber dem Inhalt, wenn die Kopie auf die Web-Plattform geht statt in eine Datei.
    """

    def __init__(
        self, bytes_ohne: int, bytes_mit: int | None, daten: list[str], eltern=None,
        karten: list[str] | None = None, ziel: QWidget | None = None,
        bytes_knapp: int | None = None, mit_report: bool = False,
    ):  # fmt: skip
        titel = _t("Auf die Web-Plattform hochladen") if ziel else _t("Kopie zum Weitergeben")
        super().__init__(titel, eltern)
        aufbau = QVBoxLayout(self)
        aufbau.setSpacing(px(self, 8))
        if ziel is not None:
            aufbau.addWidget(ziel)
        self.ohne = QRadioButton(
            _t("Ohne Rechenergebnisse (rund {groesse})", groesse=groessentext(bytes_ohne))
        )
        self.ohne.setChecked(True)
        self.knapp, self.mit = QRadioButton(), QRadioButton()
        if bytes_mit is not None:
            if bytes_knapp is not None:
                self.knapp.setText(
                    _t(
                        "Mit Karten und Kennwerten, ohne Rohdaten der Flächen (rund {groesse})",
                        groesse=groessentext(bytes_knapp),
                    )
                )
            self.mit.setText(
                _t("Mit Rechenergebnissen (bis zu {groesse})", groesse=groessentext(bytes_mit))
            )
            for knopf, text in (
                (
                    self.ohne,
                    _t(
                        "Saal, Lautsprecher, Plätze und alle Varianten. Wer die Datei öffnet, "
                        "startet die Rechnungen dort mit einem Klick, mit denselben Einstellungen."
                    ),
                ),
                (
                    self.knapp,
                    _t(
                        "Karten, Kennwerte, Vergleich und Report sind nach dem Öffnen sofort da, "
                        "Hörplätze sind vollständig. Nur für einzelne Plätze auf Publikumsflächen "
                        "und Schnittebenen fehlen Impulsantwort und Energie-Zeit-Kurve."
                    ),
                ),
                (
                    self.mit,
                    _t("Karten und Kennwerte sind nach dem Öffnen sofort da.")
                    if bytes_knapp is None
                    else _t("Alles, auch die Rohdaten jedes Platzes auf den Flächen."),
                ),
            ):
                if knopf is self.knapp and bytes_knapp is None:
                    continue
                aufbau.addWidget(knopf)
                hinweis = Beschriftung(text, wordWrap=True)
                hinweis.setContentsMargins(px(self, 22), 0, 0, px(self, 6))
                aufbau.addWidget(hinweis)
            if ziel is not None:  # Karten und Kennwerte gehoeren auf die Plattform
                (self.mit if bytes_knapp is None else self.knapp).setChecked(True)
            aufbau.addWidget(
                Beschriftung(
                    _t("Dein geöffnetes Projekt und seine Ergebnisse bleiben, wie sie sind."),
                    wordWrap=True,
                )
            )
        self.web = QCheckBox(_t("Mit 3D-Ansicht für den Browser"))
        self.karten = QListWidget()
        self.report = QCheckBox(_t("Report als PDF dazulegen"))
        self.report.setEnabled(False)
        self.report.setToolTip(
            _t(
                "Je Variante ein Report mit Karten, Kennwerten und Diagrammen aller aktuellen "
                "Ergebnisse. Bei großen Projekten dauert das Vorbereiten dadurch länger."
            )
        )
        if karten is not None:
            self._zeige_web(aufbau, karten)
            if mit_report:
                self.web.toggled.connect(self.report.setEnabled)
                aufbau.addWidget(self.report)
        if daten:
            aufbau.addWidget(
                Beschriftung(
                    _t("Die Kopie enthält diese importierten Daten vollständig:"), wordWrap=True
                )
            )
            liste = QListWidget()
            liste.addItems(daten)
            zeilen = min(len(daten), KURZ) * liste.sizeHintForRow(0) + 2 * liste.frameWidth()
            liste.setFixedHeight(zeilen + px(self, 4))
            aufbau.addWidget(liste)
            aufbau.addWidget(
                Beschriftung(
                    _t(
                        "Wer die Datei bekommt, kann sie benutzen. Bitte vorher klären, ob du sie "
                        "weitergeben darfst. Auch ein Report nennt die Absorptionsgrade der "
                        "Materialien, aber keine Messdaten der Lautsprecher."
                    ),
                    wordWrap=True,
                )
            )
        ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText(_t("Hochladen") if ziel else _t("Kopie speichern …"))
        if ziel is not None:
            self.web.setChecked(karten is not None)  # dafuer ist die Plattform da
            self.report.setChecked(karten is not None and mit_report)
            ziel.bereit.connect(ok.setEnabled)
            ziel.zeige()
        ab = self.knoepfe.button(QDialogButtonBox.StandardButton.Cancel)
        self._vorgabe = ab if daten else ok
        aufbau.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 460))

    def _zeige_web(self, aufbau: QVBoxLayout, karten: list[str]):
        aufbau.addWidget(self.web)
        text = _t(
            "Auf der Web-Plattform sind Saal, Lautsprecher und Hörplätze dann im Browser zu sehen, "
            "auch ohne Rechenergebnisse."
        )
        text += " " + (
            _t("Diese Karten kommen dazu:")
            if karten
            else _t("Karten kommen dazu, sobald es aktuelle Ergebnisse für eine Fläche gibt.")
        )
        hinweis = Beschriftung(text, wordWrap=True)
        hinweis.setContentsMargins(px(self, 22), 0, 0, 0)
        aufbau.addWidget(hinweis)
        if not karten:
            return
        for titel in karten:
            zeile = QListWidgetItem(titel, self.karten)
            zeile.setCheckState(Qt.CheckState.Checked)
        self.karten.setAccessibleName(_t("Karten der 3D-Ansicht"))
        zeilen = min(len(karten), KURZ) * self.karten.sizeHintForRow(0)
        self.karten.setFixedHeight(zeilen + 2 * self.karten.frameWidth() + px(self, 4))
        self.karten.setEnabled(False)
        self.web.toggled.connect(self.karten.setEnabled)
        aufbau.addWidget(self.karten)

    def gewaehlte_karten(self) -> list[int] | None:
        """Nummern der Karten fuer die 3D-Ansicht; None, wenn sie nicht gewuenscht ist."""
        if not self.web.isChecked():
            return None
        an = Qt.CheckState.Checked
        return [i for i in range(self.karten.count()) if self.karten.item(i).checkState() == an]

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        # Erst jetzt, Qt waehlt beim Zeigen OK: Fremde Daten nicht mit der Eingabetaste weitergeben
        self._vorgabe.setDefault(True)

    @property
    def mit_report(self) -> bool:
        return self.web.isChecked() and self.report.isChecked()

    @property
    def mit_ergebnissen(self) -> bool:
        return self.mit.isChecked() or self.knapp.isChecked()

    @property
    def mit_rohdaten(self) -> bool:
        return not self.knapp.isChecked()


class Luftangaben(_Dialog):
    """Temperatur, Feuchte und Druck der Luft im Saal."""

    def __init__(self, luft: Luft, eltern=None):
        super().__init__(_t("Temperatur und Feuchte"), eltern)
        self.temperatur = zahlenfeld(luft.temperatur_c, -30, 60, 1, 1, "°C")
        self.feuchte = zahlenfeld(luft.feuchte_prozent, 0, 100, 0, 5, "%")
        self.druck = zahlenfeld(luft.druck_kpa * 10, 500, 1100, 1, 10, "hPa")
        self.druck.setToolTip(_t("Auf Meereshöhe rund 1013 hPa, je 100 m Höhe rund 12 hPa weniger"))
        self.alle = QCheckBox(_t("Gilt für alle Varianten"))
        hinweis = _t(
            "Trockene Luft dämpft hohe Töne stärker, die Temperatur bestimmt die Laufzeiten. "
        )
        hinweis += _t("Vorhandene Ergebnisse sind nach einer Änderung veraltet.")
        self._luft, self._felder = luft, (self.temperatur, self.feuchte, self.druck)
        self._vorher = [feld.value() for feld in self._felder]
        self._form = form = Formular(self)
        form.addRow(_t("Temperatur"), self.temperatur)
        form.addRow(_t("Relative Feuchte"), self.feuchte)
        form.addRow(_t("Luftdruck"), self.druck)
        form.addRow(Beschriftung(hinweis, wordWrap=True))
        form.addRow(self.alle)
        form.setRowVisible(self.alle, False)
        form.addRow(self.knoepfe)
        self.setMinimumWidth(px(self, 420))

    def biete_varianten_an(self, gleich: bool):
        """Zeigt den Haken fuer alle Varianten; gleich: ob sie bisher uebereinstimmen."""
        self._form.setRowVisible(self.alle, True)
        self.alle.setChecked(gleich)

    def luft(self) -> Luft:
        """Unveraenderte Felder behalten ihren genauen Wert, sonst veralteten Ergebnisse."""
        genau = (self._luft.temperatur_c, self._luft.feuchte_prozent, self._luft.druck_kpa)
        teiler = (1, 1, 10)
        return Luft(*(
            alt if feld.value() == vorher else feld.value() / t
            for alt, feld, vorher, t in zip(genau, self._felder, self._vorher, teiler, strict=True)
        ))  # fmt: skip


class Objangaben(_Dialog):
    """OBJ-Dateien nennen weder ihre Einheit noch die Richtung nach oben."""

    def __init__(self, eltern=None):
        super().__init__(_t("OBJ-Datei importieren"), eltern)
        form = Formular(self)
        self.einheit = _einheitswahl()
        self.y_oben = QCheckBox(_t("y-Achse zeigt nach oben (statt z)"))
        form.addRow(_t("Eine Einheit ist ein"), self.einheit)
        form.addRow(self.y_oben)
        form.addRow(self.knoepfe)


class Dxfangaben(_Dialog):
    """Einheit einer Zeichnung, die selbst keine nennt."""

    def __init__(self, datei: str, eltern=None):
        super().__init__(_t("{datei} importieren", datei=datei), eltern)
        form = Formular(self)
        self.einheit = _einheitswahl()
        hinweis = _t(
            "Die Zeichnung nennt keine Einheit. Mit der falschen wird der Saal zu groß oder "
        )
        hinweis += _t("zu klein; die Maße stehen nach dem Import unten im Fenster.")
        form.addRow(Beschriftung(hinweis, wordWrap=True))
        form.addRow(_t("Eine Einheit ist ein"), self.einheit)
        form.addRow(self.knoepfe)


def _einheitswahl() -> Auswahl:
    wahl = Auswahl()
    for text, wert in EINHEITEN.items():
        wahl.addItem(text, wert)
    return wahl


class Boxangaben(_Dialog):
    """Name und Hersteller fehlen in SOFA-Dateien oft."""

    def __init__(self, datei: str, eltern=None):
        super().__init__(_t("{datei} importieren", datei=datei), eltern)
        form = Formular(self)
        self.name, self.hersteller = QLineEdit(), QLineEdit()
        form.addRow(_t("Name"), self.name)
        form.addRow(_t("Hersteller"), self.hersteller)
        form.addRow(Beschriftung(_t("Leere Felder: Es gelten die Angaben der Datei.")))
        form.addRow(self.knoepfe)


class Arrayangaben(_Dialog):
    def __init__(self, typen: dict[str, object], eltern=None):
        super().__init__(_t("Line-Array einfügen"), eltern)
        form = Formular(self)
        self.typ = Typwahl(typen)
        self.anzahl = Ganzzahlfeld(minimum=1, maximum=64, value=8)
        self.hoehe = zahlenfeld(0.28, 0.05, 3, stellen=3, schritt=0.01, einheit="m")
        form.addRow(_t("Element"), self.typ.mit_knopf())
        form.addRow(_t("Anzahl"), self.anzahl)
        form.addRow(_t("Höhe eines Elements"), self.hoehe)
        hinweis = _t(
            "Nötig sind die Messdaten eines einzelnen Elements, nicht die des ganzen Arrays."
        )
        form.addRow(Beschriftung(hinweis, wordWrap=True))
        form.addRow(self.knoepfe)


class Subangaben(_Dialog):
    def __init__(self, typen: dict[str, object], eltern=None):
        super().__init__(_t("Sub-Array einfügen"), eltern)
        form = Formular(self)
        self.typ, self.anordnung = Typwahl(typen), Auswahl()
        self.anordnung.addItem(_t("Nebeneinander"), "reihe")
        self.anordnung.addItem(_t("Niere: zwei hintereinander"), "niere")
        self.anzahl = Ganzzahlfeld(minimum=2, maximum=64, value=4)
        self.abstand = zahlenfeld(1.2, 0.1, 20, einheit="m")
        self.anordnung.currentIndexChanged.connect(
            lambda _: self.anzahl.setEnabled(self.anordnung.currentData() == "reihe")
        )
        form.addRow(_t("Sub"), self.typ.mit_knopf())
        form.addRow(_t("Anordnung"), self.anordnung)
        form.addRow(_t("Anzahl"), self.anzahl)
        form.addRow(_t("Abstand der Mitten"), self.abstand)
        form.addRow(self.knoepfe)


class Ordnerangaben(_Dialog):
    """Name eines Ordners im Projektbaum und welche Lautsprecher darin liegen."""

    def __init__(
        self, titel: str, name: str, lautsprecher: dict[str, str], darin: Collection[str],
        eltern=None,
    ):  # fmt: skip
        """lautsprecher: Name -> Beschriftung."""
        super().__init__(titel, eltern)
        form = Formular(self)
        self.name = QLineEdit(name)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_t("Lautsprecher"))
        for wer, text in lautsprecher.items():
            eintrag = QListWidgetItem(text, self.liste)
            eintrag.setData(Qt.ItemDataRole.UserRole, wer)
            eintrag.setFlags(eintrag.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            an = Qt.CheckState.Checked if wer in darin else Qt.CheckState.Unchecked
            eintrag.setCheckState(an)
        form.addRow(_t("Name"), self.name)
        form.addRow(_t("Lautsprecher"), self.liste)
        hinweis = _t(
            "Ordner dienen der Übersicht im Projektbaum und schalten ihre Lautsprecher gemeinsam "
            "ein und aus. An der Rechnung ändern sie nichts."
        )
        form.addRow(Beschriftung(hinweis, wordWrap=True))
        form.addRow(self.knoepfe)
        self.name.textChanged.connect(self._pruefe)
        self.liste.itemChanged.connect(self._pruefe)
        self._pruefe()
        self.name.selectAll()

    def namen(self) -> list[str]:
        """Die angehakten Lautsprecher."""
        alle = (self.liste.item(i) for i in range(self.liste.count()))
        return [
            e.data(Qt.ItemDataRole.UserRole)
            for e in alle
            if e.checkState() == Qt.CheckState.Checked
        ]

    def _pruefe(self, *_):
        ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(bool(self.name.text().strip() and self.namen()))


class Typwahl(Auswahl):
    """Messdaten einer Box. Eine grosse Datenbank steht nicht in der Liste, sondern im Dialog."""

    def __init__(self, typen: dict[str, object]):
        super().__init__()
        for text, typ in kurzliste(typen).items():
            self.addItem(text, typ)

    def frage(self):
        """Laesst in der Datenbank waehlen und zeigt die Wahl hier an."""
        if (kennung := frage_box(self)) is not None:
            self.nimm(beschriftung(kennung), kennung)

    def nimm(self, text: str, typ):
        if self.findText(text) < 0:
            self.addItem(text, typ)
        self.setCurrentIndex(self.findText(text))

    def mit_knopf(self) -> QWidget:
        """Die Auswahl und daneben der Knopf zur Datenbank."""
        rahmen, knopf = QWidget(), QPushButton(_t("Datenbank …"))
        knopf.setToolTip(_t("Unter allen importierten Lautsprechern suchen"))
        knopf.setAutoDefault(False)
        knopf.clicked.connect(self.frage)
        reihe = QHBoxLayout(rahmen)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.addWidget(self, 1)
        reihe.addWidget(knopf)
        return rahmen


def kurzliste(typen: dict[str, object]) -> dict[str, object]:
    """Alles, solange es uebersichtlich ist, sonst ohne die Lautsprecher der Datenbank."""
    if len(typen) <= LISTE_MAX:
        return typen
    return {t: w for t, w in typen.items() if not isinstance(w, str)}  # Kennungen sind Texte


def beschriftung(kennung: str) -> str:
    """Wie ein Lautsprecher der Datenbank in den Auswahllisten heisst."""
    return next(t for t, k in bearbeiten.boxtypen().items() if k == kennung)


def frage_box(eltern: QWidget, suchtext: str = "") -> str | None:
    """Kennung eines Lautsprechers aus der Datenbank, None bei Abbruch."""
    from akufora.oberflaeche.datenbankdialog import Boxwahl  # benutzt selbst dieses Modul

    dialog = Boxwahl(eltern, suchtext)
    return dialog.kennung if dialog.exec() else None


class Reportangaben(_Dialog):
    """Was im Report steht. ergebnisse: Name und ob es noch zum Projekt passt."""

    def __init__(self, titel: str, ergebnisse: dict[str, bool], eltern=None, sprache="de"):
        super().__init__(_t("Report erstellen"), eltern)
        form = Formular(self)
        self.titel, self.bearbeiter = QLineEdit(titel), QLineEdit()
        self.sprache = Auswahl()
        self.sprache.addItem(_t("Deutsch"), "de")
        self.sprache.addItem(_t("Englisch"), "en")
        self.sprache.setCurrentIndex(self.sprache.findData(sprache))
        self.liste = QListWidget()
        for name, aktuell in ergebnisse.items():
            eintrag = QListWidgetItem(
                name if aktuell else _t("{name} (veraltet)", name=name), self.liste
            )
            eintrag.setData(Qt.ItemDataRole.UserRole, name)
            eintrag.setCheckState(Qt.CheckState.Checked if aktuell else Qt.CheckState.Unchecked)
            if not aktuell:
                eintrag.setFlags(Qt.ItemFlag.NoItemFlags)
        self.flatterechos = QCheckBox(_t("Flatterechos suchen (dauert bis zu einer Minute)"))
        form.addRow(_t("Titel"), self.titel)
        form.addRow(_t("Bearbeitet von"), self.bearbeiter)
        form.addRow(_t("Sprache"), self.sprache)
        form.addRow(_t("Ergebnisse"), self.liste)
        form.addRow(self.flatterechos)
        form.addRow(self.knoepfe)
        setze_groesse(self, 480, 360)

    def ergebnisse(self) -> list[str]:
        eintraege = (self.liste.item(i) for i in range(self.liste.count()))
        return [
            e.data(Qt.ItemDataRole.UserRole)
            for e in eintraege
            if e.checkState() == Qt.CheckState.Checked
        ]

    def angaben(self) -> dict:
        """Parameter fuer `report.erstelle_report`."""
        return {
            "titel": self.titel.text().strip() or None,
            "bearbeiter": self.bearbeiter.text().strip(),
            "sprache": self.sprache.currentData(),
            "flatterechos": self.flatterechos.isChecked(),
        }


class Materialwahl(_Dialog):
    """Sucht in der mitgelieferten und der eigenen Materialdatenbank."""

    def __init__(self, schicht: str, eltern=None):
        super().__init__(_t("Material für „{schicht}“", schicht=schicht), eltern)
        setze_groesse(self, 900, 560)
        self.suche = QLineEdit(placeholderText=_t("Suchen, z. B. Vorhang"))
        self.kategorie = Auswahl()
        self.hersteller = Auswahl()
        self.liste = Tafel(0, 2 + len(OKTAVEN))
        self.suche.setAccessibleName(_t("Material suchen"))
        self.kategorie.setAccessibleName(_t("Kategorie"))
        self.hersteller.setAccessibleName(_t("Hersteller"))
        self.liste.setAccessibleName(_t("Materialien"))
        koepfe = [f"{f} Hz" if f < 1000 else f"{f // 1000} kHz" for f in OKTAVEN]
        self.liste.setHorizontalHeaderLabels([_t("Material"), _t("Kategorie"), *koepfe])
        self.liste.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.liste.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.liste.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.liste.verticalHeader().hide()
        kopf = self.liste.horizontalHeader()
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.herkunft = Beschriftung(wordWrap=True)
        importieren = QPushButton(_t("Eigene Materialien importieren …"))
        oben, unten, alles = QHBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        oben.addWidget(self.suche, 2)
        oben.addWidget(self.kategorie, 1)
        oben.addWidget(self.hersteller, 1)
        unten.addWidget(importieren)
        unten.addWidget(self.knoepfe, 1)
        alles.addLayout(oben)
        alles.addWidget(self.liste, 1)
        alles.addWidget(self.herkunft)
        alles.addLayout(unten)
        self._lade()
        self.suche.textChanged.connect(self._filtere)
        self.kategorie.currentIndexChanged.connect(self._filtere)
        self.hersteller.currentIndexChanged.connect(self._filtere)
        self.liste.itemSelectionChanged.connect(self._zeige_herkunft)
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())
        importieren.clicked.connect(self._importiere)
        self._zeige_herkunft()

    @property
    def eintrag(self) -> Eintrag | None:
        zeile = self.liste.currentRow()
        if zeile < 0 or not self.liste.selectedItems():
            return None
        return self._datenbank[self.liste.item(zeile, 0).data(Qt.ItemDataRole.UserRole)]

    def _lade(self):
        self._datenbank = {e.kennung: e for e in Benutzerdatenbank().alle_materialien().suche()}
        for wahl, alle, feld in (
            (self.kategorie, _t("Alle Kategorien"), "kategorie"),
            (self.hersteller, _t("Alle Hersteller"), "hersteller"),
        ):
            werte = {getattr(e, feld).strip() for e in self._datenbank.values()} - {""}
            with QSignalBlocker(wahl):
                wahl.clear()
                wahl.addItem(alle, None)
                for wert in sorted(werte, key=str.casefold):
                    wahl.addItem(wert, wert)
        self.hersteller.setVisible(self.hersteller.count() > 1)
        self.liste.setRowCount(len(self._datenbank))
        for i, e in enumerate(sorted(self._datenbank.values(), key=lambda e: e.name.casefold())):
            alpha = e.material().absorptionsgrad
            werte = [zahlentext(f"{alpha[nr]:.2f}") for nr in OKTAVEN.values()]
            for j, text in enumerate([e.name, e.kategorie, *werte]):
                self.liste.setItem(i, j, QTableWidgetItem(text))
            self.liste.item(i, 0).setData(Qt.ItemDataRole.UserRole, e.kennung)
        self._filtere()

    def _filtere(self):
        suchtext, kategorie = self.suche.text().strip(), self.kategorie.currentData()
        hersteller = self.hersteller.currentData()
        self._treffer = 0
        for i in range(self.liste.rowCount()):
            e = self._datenbank[self.liste.item(i, 0).data(Qt.ItemDataRole.UserRole)]
            text = f"{e.name} {e.kategorie} {e.hersteller} {e.bemerkung} {e.kennung}"
            passt = kategorie in (None, e.kategorie.strip()) and enthaelt(text, suchtext)
            passt = passt and hersteller in (None, e.hersteller.strip())
            self.liste.setRowHidden(i, not passt)
            self._treffer += passt
            if not passt and i == self.liste.currentRow():
                self.liste.setCurrentItem(None)  # sonst gaelte ein unsichtbares Material
        self._zeige_herkunft()

    def _zeige_herkunft(self):
        e = self.eintrag
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setEnabled(e is not None)
        text = _t("Werte: Absorptionsgrad je Terz")
        if e is not None:
            von, bis = (zahlentext(f"{f:g}") for f in e.bereich_hz)
            text = _t(
                "Gemessen von {von} bis {bis} Hz. Quelle: {herkunft}",
                von=von,
                bis=bis,
                herkunft=e.herkunft,
            )
            text += _t(", aus Oktaven übertragen") if e.aus_oktaven else ""
            text += f"\n{e.bemerkung}" if e.bemerkung else ""
        elif not self._treffer:
            text = self._keine_treffer()
        self.herkunft.setText(text)

    def _keine_treffer(self) -> str:
        suchtext, text = self.suche.text().strip(), _t("Kein Material gefunden")
        if suchtext:
            text += _t(" zu „{suchtext}“", suchtext=suchtext)
        if self.kategorie.currentData() is not None:
            text += _t(
                " in der Kategorie „{currenttext}“", currenttext=self.kategorie.currentText()
            )
        if self.hersteller.currentData() is not None:
            text += _t(" von „{currenttext}“", currenttext=self.hersteller.currentText())
        return _t(
            "{text}. Einen kürzeren oder anderen Suchbegriff versuchen, „Alle Kategorien“ "
            "wählen oder eigene Materialien importieren.",
            text=text,
        )

    def _importiere(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("Materialien importieren"), "", _t("Materialien (*.csv *.json)")
        )
        if not pfad:
            return
        try:
            text = _t("Materialien werden eingelesen: {name}", name=Path(pfad).name)
            warte_auf(self, text, Benutzerdatenbank().importiere_materialien, pfad)
        except Vorhanden as fehler:
            text = _t(
                "Nichts importiert: {fehler}. Jede Kennung darf es nur einmal geben.",
                fehler=fehlertext(fehler),
            )
            Meldung.warning(self, self.windowTitle(), text)
            return
        except (OSError, ValueError, KeyError) as fehler:
            text = _t("Die Materialien lassen sich nicht importieren:\n{pfad}\n\n", pfad=pfad)
            Meldung.warning(self, self.windowTitle(), text + fehlertext(fehler, pfad))
            return
        self._lade()
