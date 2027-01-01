# SPDX-License-Identifier: GPL-3.0-or-later
"""Materialien an gemessene Nachhallzeiten anpassen; Einfluss geschaetzter Materialwerte."""

import io
import re

import numpy as np
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
)

from akufora.aufnahme import nachhallzeit_aus_dateien
from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.diagramm import zeichne_nachhallzeit
from akufora.direktschall import Quelle
from akufora.kalibrierung import ALPHA_GRENZEN, Kalibrierung, nachhallzeit_geschaetzt_s
from akufora.materialeinfluss import Materialeinfluss
from akufora.oberflaeche import bearbeiten
from akufora.oberflaeche.bildfeld import Bildfeld
from akufora.oberflaeche.dialoge import _Dialog
from akufora.oberflaeche.felder import Auswahl, Formular, Tafel, px, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_auf
from akufora.projekt import Projekt
from akufora.texte import zahlentext

OKTAVEN = range(1, 9)  # 63 Hz bis 8 kHz
TERZEN = range(4, 28)  # 50 Hz bis 10 kHz
LAENGSTE_S = 30.0
REST_PROZENT = 5.0  # mehr Abweichung nennt das Ergebnis
FAKTOR = 2.0  # staerker geaenderte Materialien auch
SPALTEN = {125: 8, 500: 14, 2000: 20}  # Frequenz und Terz fuer die Tabelle der Materialien
GEMESSEN, GESCHAETZT = _t("Gemessen"), _t("Geschätzt")


def messorte(projekt: Projekt) -> dict[str, Quelle]:
    """Wo die Messquelle gestanden haben kann: je Lautsprecher und in der Mitte jeder Gruppe.

    Rundum gleich laut, wie es ISO 3382 fuer die Messung verlangt.
    """
    orte = {name: q.position_m for name, q in projekt.quellen.items()}
    for gruppe in projekt.gruppen:
        elemente = list(projekt._elemente(gruppe).values())
        orte[gruppe] = elemente[len(elemente) // 2].position_m
    return {name: Quelle(ort) for name, ort in orte.items()}


def _hertz(frequenz: float) -> str:
    return (
        f"{zahlentext(f'{frequenz / 1000:g}')} kHz"
        if frequenz >= 1000
        else f"{zahlentext(f'{frequenz:g}')} Hz"
    )


def _sekunden(wert: float) -> str:
    return zahlentext(f"{wert:.2f}") if np.isfinite(wert) else ""


def _nur_lesen(text: str) -> QTableWidgetItem:
    feld = QTableWidgetItem(text)
    feld.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
    return feld


def _tafel(koepfe: list[str], name: str) -> Tafel:
    tafel = Tafel(0, len(koepfe))
    tafel.setHorizontalHeaderLabels(koepfe)
    tafel.setAccessibleName(name)
    tafel.verticalHeader().hide()
    tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return tafel


def _zeichne(feld: Bildfeld, kurven: dict[str, np.ndarray]):
    puffer, bild = io.BytesIO(), QPixmap()
    kurven = {name: werte for name, werte in kurven.items() if np.isfinite(werte).any()}
    try:
        zeichne_nachhallzeit(kurven, puffer, _t("Nachhallzeit"))
    except ValueError as fehler:
        feld.zeige_text(fehlertext(fehler))
        return
    bild.loadFromData(puffer.getvalue())
    feld.zeige(bild)


class Messung(_Dialog):
    """Messwerte, Ort der Messquelle und welche Materialien sich aendern duerfen."""

    def __init__(self, projekt: Projekt, eltern=None):
        super().__init__(_t("An gemessene Nachhallzeit anpassen"), eltern)
        self.projekt, raum = projekt, projekt.rechenraum
        self.geschaetzt_s = nachhallzeit_geschaetzt_s(raum, projekt.luft)
        self.gemessen_s = np.array(
            [projekt.nachhall_gemessen_s.get(f, np.nan) for f in TERZ_MITTENFREQUENZEN]
        )
        self.schritt = Auswahl()
        self.schritt.addItem(_t("Oktaven"), 3)
        self.schritt.addItem(_t("Terzen"), 1)
        je_oktave = self.gemessen_s[3:27].reshape(-1, 3)
        if np.isfinite(je_oktave).any() and np.nanmax(np.ptp(je_oktave, axis=1)) > 0:
            self.schritt.setCurrentIndex(1)  # nur Terzen zeigen, was eingegeben ist
        self.werte = _tafel([_t("Frequenz"), GEMESSEN + " (s)", GESCHAETZT + " (s)"], GEMESSEN)
        self.werte.setToolTip(
            _t(
                "T20 oder T30 in Sekunden. Was nicht gemessen ist, bleibt leer. Geschätzt ist mit "
                "den jetzigen Materialien nach Eyring."
            )
        )
        self.aufnahme = QPushButton(_t("Aus Aufnahme (WAV) …"), autoDefault=False)
        self.aufnahme.setToolTip(
            _t(
                "Impulsantworten aus einem Messprogramm oder je Datei ein platzender Luftballon, "
                "bis zum Ende des Nachhalls aufgenommen. Mehrere Dateien werden gemittelt."
            )
        )
        self.leeren = QPushButton(_t("Messwerte leeren"), autoDefault=False)
        self.quelle = Auswahl()
        self._orte = messorte(projekt)
        self.quelle.addItems(self._orte)
        self.quelle.setToolTip(
            _t("Der Lautsprecher, der dem Ort des Knalls oder der Messquelle am nächsten liegt")
        )
        self.bass = Auswahl()
        self.bass.addItem(_t("genau, mit Wellenrechnung"), 250.0)
        self.bass.addItem(_t("schnell, mit Strahlen"), 0.0)
        self.bass.setToolTip(
            _t(
                "Betrifft die Terzen bis 200 Hz. Die Wellenrechnung dauert länger, stimmt aber "
                "auch bei Raummoden."
            )
        )
        self.stoffe = _tafel([_t("Darf sich ändern"), _t("Material"), _t("Fläche")],
                             _t("Darf sich ändern"))  # fmt: skip
        for zeile, schicht in enumerate(bearbeiten.schichten(raum).values()):
            self.stoffe.insertRow(zeile)
            feld = _nur_lesen(schicht.name)
            feld.setFlags(feld.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            feld.setCheckState(Qt.CheckState.Checked)
            self.stoffe.setItem(zeile, 0, feld)
            self.stoffe.setItem(zeile, 1, _nur_lesen(schicht.materialtext))
            flaeche = zahlentext(f"{schicht.flaeche_m2:.0f}")
            self.stoffe.setItem(zeile, 2, _nur_lesen(f"{flaeche} m²"))
        self.bild, self.stand = Bildfeld(), Beschriftung(wordWrap=True)
        self.ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(_t("Rechnen"))

        knoepfe = QHBoxLayout()
        knoepfe.addWidget(self.aufnahme)
        knoepfe.addWidget(self.leeren)
        form = Formular()
        form.addRow(_t("Messwerte je"), self.schritt)
        links = QVBoxLayout()
        links.addLayout(form)
        links.addWidget(self.werte, 1)
        links.addLayout(knoepfe)
        angaben = Formular()
        angaben.addRow(_t("Messquelle stand bei"), self.quelle)
        angaben.addRow(_t("Bass bis 200 Hz"), self.bass)
        rechts = QVBoxLayout()
        rechts.addWidget(self.bild, 3)
        rechts.addWidget(
            Beschriftung(
                _t(
                    "Bei Materialien, deren Werte sicher stimmen, den Haken entfernen. Die "
                    "Messung legt nur die Summe fest: Je weniger angehakt sind, desto klarer "
                    "das Ergebnis."
                ),
                wordWrap=True,
            )
        )
        rechts.addWidget(self.stoffe, 2)
        rechts.addLayout(angaben)
        spalten = QHBoxLayout()
        spalten.addLayout(links, 2)
        spalten.addLayout(rechts, 3)
        aufbau = QVBoxLayout(self)
        aufbau.addWidget(
            Beschriftung(
                _t(
                    "Akufora ändert die Absorptionsgrade so lange, bis die gerechnete "
                    "Nachhallzeit zur gemessenen passt. Gerechnet wird an den Hörplätzen des "
                    "Projekts. Der jetzige Stand bleibt, das Ergebnis wird eine neue Variante."
                ),
                wordWrap=True,
            )
        )
        aufbau.addLayout(spalten, 1)
        aufbau.addWidget(self.stand)
        aufbau.addWidget(self.knoepfe)

        self.schritt.currentIndexChanged.connect(self._fuelle)
        self.werte.itemChanged.connect(self._uebernimm)
        self.stoffe.itemChanged.connect(lambda _: self._pruefe())
        self.aufnahme.clicked.connect(self._frage_aufnahmen)
        self.leeren.clicked.connect(self._leere)
        self._fuelle()
        setze_groesse(self, 1000, 760)

    def _baender(self) -> list[tuple[float, slice]]:
        """Je Zeile die Nennfrequenz und ihre Terzen."""
        if self.schritt.currentData() == 1:
            return [(TERZ_MITTENFREQUENZEN[b], slice(b, b + 1)) for b in TERZEN]
        mitten = [3 * o + 2 for o in OKTAVEN]
        return [(TERZ_MITTENFREQUENZEN[b], slice(b - 1, b + 2)) for b in mitten]

    def _fuelle(self):
        baender = self._baender()
        with QSignalBlocker(self.werte):
            self.werte.setRowCount(len(baender))
            for zeile, (frequenz, terzen) in enumerate(baender):
                self.werte.setItem(zeile, 0, _nur_lesen(_hertz(frequenz)))
                self.werte.setItem(zeile, 1, QTableWidgetItem(self._gemessen(terzen)))
                geschaetzt = _nur_lesen(_sekunden(self.geschaetzt_s[terzen].mean()))
                self.werte.setItem(zeile, 2, geschaetzt)
        self._zeige()

    def _gemessen(self, terzen: slice) -> str:
        werte = self.gemessen_s[terzen]
        werte = werte[np.isfinite(werte)]
        return _sekunden(werte.mean()) if len(werte) else ""

    def _uebernimm(self, feld: QTableWidgetItem):
        """Eine Eingabe; was keine Nachhallzeit ist, nimmt sie zurueck."""
        if feld.column() != 1:
            return
        _, terzen = self._baender()[feld.row()]
        text = re.sub(r"\s*s?$", "", feld.text().strip()).replace(",", ".")
        falsch = False
        if not text:
            self.gemessen_s[terzen] = np.nan
        elif re.fullmatch(r"\d*\.?\d+|\d+\.", text) and 0.05 <= float(text) <= LAENGSTE_S:
            self.gemessen_s[terzen] = float(text)
        else:
            falsch = True
        with QSignalBlocker(self.werte):
            feld.setText(self._gemessen(terzen))
        self._zeige()
        if falsch:
            self.stand.setText(
                _t("Bitte eine Nachhallzeit zwischen 0,05 und 30 Sekunden eingeben.")
            )

    def _leere(self):
        self.gemessen_s[:] = np.nan
        self._fuelle()

    def _zeige(self):
        kurven = {GEMESSEN: self.gemessen_s, GESCHAETZT: self.geschaetzt_s}
        _zeichne(self.bild, kurven)
        self._pruefe()

    def _pruefe(self):
        fehlt = ""
        if not np.isfinite(self.gemessen_s).any():
            fehlt = _t("Links mindestens eine gemessene Nachhallzeit eintragen.")
        elif not self.anpassen():
            fehlt = _t("Mindestens ein Material anhaken, das sich ändern darf.")
        self.stand.setText(fehlt)
        self.ok.setEnabled(not fehlt)

    def _frage_aufnahmen(self):
        pfade, _ = QFileDialog.getOpenFileNames(
            self, _t("Aufnahmen öffnen"), "", _t("Aufnahmen (*.wav)")
        )
        if pfade:
            self.lies_aufnahmen(pfade)

    def lies_aufnahmen(self, pfade: list[str]):
        try:
            zeiten, _ = warte_auf(
                self, _t("Aufnahmen werden ausgewertet"), nachhallzeit_aus_dateien, pfade
            )
        except (ValueError, OSError) as fehler:
            self.stand.setText(fehlertext(fehler))
            return
        gilt = np.isfinite(zeiten)
        gilt[: TERZEN.start] = False
        if not gilt.any():
            self.stand.setText(
                _t(
                    "In den Aufnahmen ist keine Nachhallzeit auswertbar. Der Knall muss sich "
                    "deutlich vom Grundgeräusch abheben und die Aufnahme bis zum Ende des "
                    "Nachhalls laufen."
                )
            )
            return
        self.gemessen_s = np.where(gilt, zeiten, np.nan)
        with QSignalBlocker(self.schritt):
            self.schritt.setCurrentIndex(1)
        self._fuelle()
        fehlende = [_hertz(TERZ_MITTENFREQUENZEN[b]) for b in TERZEN if not gilt[b]]
        text = _t("{zahl} von {alle} Terzen ausgewertet.", zahl=gilt.sum(), alle=len(TERZEN))
        if fehlende:
            text += " " + _t(
                "Zu leise oder zu verrauscht: {fehlende}.", fehlende=", ".join(fehlende)
            )
        self.stand.setText(text)

    def anpassen(self) -> list[str]:
        """Namen der angehakten Materialien."""
        felder = (self.stoffe.item(z, 0) for z in range(self.stoffe.rowCount()))
        return [f.text() for f in felder if f.checkState() == Qt.CheckState.Checked]

    def messwerte(self) -> dict[float, float]:
        """Nachhallzeit in s je Terzmittenfrequenz, nur gemessene."""
        paare = zip(TERZ_MITTENFREQUENZEN, self.gemessen_s.tolist(), strict=True)
        return {f: t for f, t in paare if np.isfinite(t)}

    def angaben(self) -> dict:
        """Parameter fuer `Projekt.kalibriere`."""
        return {
            "quellen": [self._orte[self.quelle.currentText()]],
            "anpassen": self.anpassen(),
            "uebergang_hz": self.bass.currentData(),
            "runden": 10,
        }


class Anpassung(_Dialog):
    """Zeigt, was die Anpassung ergab, und fragt nach dem Namen der neuen Variante."""

    def __init__(self, projekt: Projekt, stand: Kalibrierung, name: str, eltern=None):
        super().__init__(_t("Angepasste Materialien"), eltern)
        self.name = QLineEdit(name)
        self.bild = Bildfeld()
        _zeichne(
            self.bild,
            {
                GEMESSEN: stand.gemessen_s[0],
                _t("Bisher gerechnet"): stand.vorher_s[0],
                _t("Angepasst gerechnet"): stand.nachher_s[0],
            },
        )
        koepfe = [_t("Absorptionsgrad"), *(_hertz(f) for f in SPALTEN)]
        self.stoffe = _tafel(koepfe, _t("Absorptionsgrad"))
        alte = bearbeiten.schichten(projekt.rechenraum)
        for zeile, (stoff, neu) in enumerate(stand.materialien.items()):
            vorher = np.broadcast_to(alte[stoff].material.absorptionsgrad, 28)
            nachher = np.broadcast_to(neu.absorptionsgrad, 28)
            self.stoffe.insertRow(zeile)
            self.stoffe.setItem(zeile, 0, _nur_lesen(stoff))
            for spalte, b in enumerate(SPALTEN.values(), 1):
                text = zahlentext(f"{vorher[b]:.2f} → {nachher[b]:.2f}")
                self.stoffe.setItem(zeile, spalte, _nur_lesen(text))
        self.stand = Beschriftung("\n\n".join(befund(projekt, stand)), wordWrap=True)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setText(
            _t("Als Variante übernehmen")
        )
        self.knoepfe.button(QDialogButtonBox.StandardButton.Cancel).setText(_t("Verwerfen"))
        form = Formular()
        form.addRow(_t("Name der Variante"), self.name)
        aufbau = QVBoxLayout(self)
        aufbau.setSpacing(px(self, 8))
        aufbau.addWidget(self.bild, 3)
        aufbau.addWidget(self.stoffe, 2)
        aufbau.addWidget(self.stand)
        aufbau.addLayout(form)
        aufbau.addWidget(self.knoepfe)
        setze_groesse(self, 720, 760)


class Einfluss(_Dialog):
    """Bereich von T30 je Hoerplatz, siehe `materialeinfluss`."""

    def __init__(self, einfluss: Materialeinfluss, eltern=None):
        super().__init__(_t("Einfluss geschätzter Materialwerte"), eltern)
        koepfe = [
            _t("Hörplatz"),
            _t("T30 in s mit den eingestellten\nMaterialwerten"),
            _t("T30 in s, wenn die Material-\nwerte abweichen"),
        ]
        self.werte = _tafel(koepfe, _t("T30 je Hörplatz"))
        zufall, gesamt = einfluss.grenzen_s(nur_zufall=True), einfluss.grenzen_s()
        for zeile, platz in enumerate(einfluss.punkte):
            self.werte.insertRow(zeile)
            self.werte.setItem(zeile, 0, _nur_lesen(platz))
            for spalte, (von, bis) in enumerate((zufall[:, zeile], gesamt[:, zeile]), 1):
                text = _t("{von} bis {bis}", von=_sekunden(von), bis=_sekunden(bis))
                self.werte.setItem(zeile, spalte, _nur_lesen(text if np.isfinite(von) else "–"))
        hilfe = _t(
            "So liest du die Tabelle: Die Strahlen starten zufällig, deshalb ergibt jede Rechnung "
            "ein etwas anderes T30, auch wenn sonst alles gleich ist. Die erste Spalte zeigt nur "
            "diese Schwankung. Die zweite zeigt den ganzen Bereich, wenn zusätzlich die "
            "Materialwerte abweichen. Ist sie viel breiter als die erste, kommt es auf gute "
            "Materialwerte an. Ist schon die erste breit, rechne genauer."
        )
        self.stand = Beschriftung(f"{einfluss.text}\n\n{hilfe}", wordWrap=True)
        self.knoepfe.setStandardButtons(QDialogButtonBox.StandardButton.Close)
        aufbau = QVBoxLayout(self)
        aufbau.setSpacing(px(self, 8))
        aufbau.addWidget(self.stand)
        aufbau.addWidget(self.werte)
        aufbau.addWidget(self.knoepfe)
        setze_groesse(self, 640, 420)


def befund(projekt: Projekt, stand: Kalibrierung) -> list[str]:
    """Was am Ergebnis auffaellt, und was es bedeutet."""
    texte = []
    rest = stand.abweichung_prozent()[0]
    gemessen = np.isfinite(stand.gemessen_s[0])
    daneben = np.flatnonzero(gemessen & ~(np.abs(rest) <= REST_PROZENT))
    if len(daneben):
        texte.append(
            _t(
                "Nicht erreicht (mehr als 5 % Abweichung): {baender}. Mehr Materialien anhaken "
                "oder prüfen, ob im Modell große Flächen fehlen.",
                baender=", ".join(_hertz(TERZ_MITTENFREQUENZEN[b]) for b in daneben),
            )
        )
    else:
        texte.append(_t("Alle gemessenen Bänder sind auf 5 % genau erreicht."))
    alte, stark, grenze = bearbeiten.schichten(projekt.rechenraum), [], []
    for name, neu in stand.materialien.items():
        vorher = np.broadcast_to(alte[name].material.absorptionsgrad, 28)[gemessen]
        nachher = np.broadcast_to(neu.absorptionsgrad, 28)[gemessen]
        anders = ~np.isclose(vorher, nachher)
        am_rand = np.isclose(nachher, ALPHA_GRENZEN[0]) | np.isclose(nachher, ALPHA_GRENZEN[1])
        if (am_rand & anders).any():
            grenze.append(name)
        elif (np.abs(np.log(nachher / np.maximum(vorher, 1e-3))) > np.log(FAKTOR)).any():
            stark.append(name)
    if grenze:
        texte.append(
            _t(
                "Bis an die Grenze des Möglichen geändert: {namen}. Bitte Messwerte, Modell und "
                "Material prüfen.",
                namen=", ".join(grenze),
            )
        )
    if stark:
        texte.append(
            _t(
                "Auf mehr als das Doppelte oder weniger als die Hälfte geändert: {namen}. Stimmt "
                "das zugewiesene Material?",
                namen=", ".join(stark),
            )
        )
    texte.append(
        _t(
            "Dass die Nachhallzeit jetzt passt, ist Absicht und kein Beweis für die Simulation. "
            "Die Variante gilt für den Saal, wie er bei der Messung war."
        )
    )
    return texte
