# SPDX-License-Identifier: GPL-3.0-or-later
"""Am Hoerplatz mit Kopfhoerer hoeren, siehe `akufora.ohren`."""

import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, QTemporaryDir, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
)

from akufora.impulsantwort import Impulsantwort
from akufora.oberflaeche.felder import Auswahl, Formular, px
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.vorschlagdialog import klingende
from akufora.oberflaeche.warten import warte_auf
from akufora.ohren import (
    SPITZE,
    falte,
    gezupft,
    klatschen,
    lade_kopf,
    lies_klang,
    speichere_stereo,
)
from akufora.projekt import Projekt

KLAENGE = {_t("Klatschen"): klatschen, _t("Gezupfte Töne"): gezupft}
DATEI, KUGEL = _t("Aus Datei …"), _t("Einfacher Kopf (berechnet)")
MITTE = _t("Mitte aller Lautsprecher")
HINWEIS = _t(
    "Bitte mit Kopfhörer hören, zuerst leise. Der berechnete Kopf gibt links und rechts gut "
    "wieder, vorne und hinten sowie oben und unten kaum. Klangfarbe und Lautstärke hängen auch vom "
    "Kopfhörer ab: Zum Vergleichen von Plätzen geeignet, nicht zum Beurteilen des Klangs."
)


def hoerbare(projekt: Projekt) -> list[str]:
    """Aktuelle Impulsantworten, die an den Hoerplaetzen gerechnet sind."""
    return [
        n
        for n, e in projekt.ergebnisse.items()
        if e.punkte and isinstance(e.daten, Impulsantwort) and projekt.ist_aktuell(n)
    ]


class Abspieler:
    """Spielt WAV-Dateien mit dem, was das System mitbringt; ohne QtMultimedia in den Paketen."""

    def __init__(self):
        self._prozess: QProcess | None = None

    def spiele(self, pfad: str):
        self.stoppe()
        if sys.platform == "win32":
            import winsound

            try:
                art = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                winsound.PlaySound(pfad, art)
            except RuntimeError as fehler:
                raise OSError(_t("Die Wiedergabe ist fehlgeschlagen")) from fehler
            return
        namen = ("afplay",) if sys.platform == "darwin" else ("pw-play", "paplay", "aplay")
        programm = next(filter(None, map(shutil.which, namen)), None)
        if programm is None:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(pfad)):
                raise OSError(_t("Es gibt kein Programm zum Abspielen von WAV-Dateien"))
            return
        self._prozess = QProcess()
        umgebung = QProcessEnvironment.systemEnvironment()
        if getattr(sys, "frozen", False):  # sonst laedt das Programm unsere Bibliotheken
            umgebung.remove("LD_LIBRARY_PATH")
            if vorher := os.environ.get("LD_LIBRARY_PATH_ORIG"):
                umgebung.insert("LD_LIBRARY_PATH", vorher)
        self._prozess.setProcessEnvironment(umgebung)
        self._prozess.start(programm, [pfad])

    def stoppe(self):
        if sys.platform == "win32":
            import winsound

            winsound.PlaySound(None, 0)
        if self._prozess is not None:
            self._prozess.kill()
            self._prozess.waitForFinished(1000)
            self._prozess = None


class Hoerfenster(QDialog):
    def __init__(self, projekt: Projekt, ergebnis: str = "", platz: str = "", eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(_t("Am Hörplatz anhören"))
        self.projekt, self.abspieler = projekt, Abspieler()
        self._ordner, self._nummer = QTemporaryDir(), 0
        self._ohren, self._aufnahmen, self._koepfe = {}, {}, {KUGEL: None}

        self.ergebnis, self.platz, self.klang = Auswahl(), Auswahl(), Auswahl()
        self.blick, self.kopf = Auswahl(), Auswahl()
        self.ergebnis.addItems(hoerbare(projekt))
        self.ergebnis.setCurrentText(ergebnis)
        self._fuelle_plaetze()
        self.platz.setCurrentText(platz)
        self.klang.addItems([*KLAENGE, DATEI])
        self.blick.addItems([MITTE, *klingende(projekt)])
        self.kopf.addItems([KUGEL, DATEI])
        self.angleichen = QCheckBox(_t("Alle Plätze gleich laut abspielen"))
        self.angleichen.setToolTip(_t("Ohne Haken bleiben die Pegelunterschiede der Plätze hörbar"))
        self._gewaehlt = {self.klang: 0, self.kopf: 0}

        form = Formular()
        form.addRow(_t("Ergebnis"), self.ergebnis)
        form.addRow(_t("Hörplatz"), self.platz)
        form.addRow(_t("Klang"), self.klang)
        form.addRow(_t("Blick zu"), self.blick)
        form.addRow(_t("Kopf"), self.kopf)
        form.addRow(self.angleichen)
        self.im_saal = QPushButton(_t("Im Saal anhören"), default=True)
        self.trocken = QPushButton(_t("Ohne Saal anhören"))
        self.trocken.setToolTip(_t("Nur der Klang selbst, zum Vergleich"))
        self.stopp = QPushButton(_t("Stopp"))
        self.sichern = QPushButton(_t("Als WAV speichern …"))
        reihe = QHBoxLayout()
        for knopf in (self.im_saal, self.trocken, self.stopp, self.sichern):
            reihe.addWidget(knopf)
        self.stand = Beschriftung(wordWrap=True)
        schliessen = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        schliessen.rejected.connect(self.reject)
        spalte = QVBoxLayout(self)
        spalte.addLayout(form)
        spalte.addLayout(reihe)
        spalte.addWidget(self.stand)
        spalte.addWidget(Beschriftung(HINWEIS, wordWrap=True))
        spalte.addWidget(schliessen)
        self.setMinimumWidth(px(self, 560))

        self.ergebnis.currentIndexChanged.connect(self._fuelle_plaetze)
        self.klang.activated.connect(lambda _: self._waehle_datei(self.klang, lies_klang))
        self.kopf.activated.connect(lambda _: self._waehle_datei(self.kopf, lade_kopf))
        self.im_saal.clicked.connect(lambda: self._spiele(self.hoerprobe))
        self.trocken.clicked.connect(lambda: self._spiele(self.ohne_saal))
        self.stopp.clicked.connect(self._stoppe)
        self.sichern.clicked.connect(self._sichere)
        self.finished.connect(self._stoppe)

    def _fuelle_plaetze(self):
        vorher = self.platz.currentText()
        self.platz.clear()
        if name := self.ergebnis.currentText():
            self.platz.addItems(self.projekt.ergebnisse[name].punkte)
        self.platz.setCurrentText(vorher)

    def _waehle_datei(self, feld: Auswahl, lies):
        """Der letzte Eintrag laedt eine Datei und reiht sie davor ein."""
        if feld.currentText() != DATEI:
            self._gewaehlt[feld] = feld.currentIndex()
            return
        titel, filter_ = _t("Aufnahme wählen"), _t("Aufnahme (*.wav)")
        if feld is self.kopf:
            titel, filter_ = _t("Kopf-Messung (HRTF) wählen"), _t("SOFA-Datei (*.sofa)")
        pfad, _ = QFileDialog.getOpenFileName(self, titel, "", filter_)
        feld.setCurrentIndex(self._gewaehlt[feld])
        if not pfad:
            return
        try:
            inhalt = warte_auf(self, _t("Wird geladen: {name}", name=Path(pfad).name), lies, pfad)
        except (OSError, ValueError, ImportError) as fehler:
            self.stand.setText(
                _t("„{name}“: {grund}", name=Path(pfad).name, grund=fehlertext(fehler, pfad))
            )
            return
        speicher = self._koepfe if feld is self.kopf else self._aufnahmen
        name = Path(pfad).name
        speicher[name] = inhalt
        self._ohren.clear()  # ein gleichnamiger Kopf aus einem anderen Ordner
        if (stelle := feld.findText(name)) < 0:
            stelle = feld.count() - 1
            feld.insertItem(stelle, name)
        feld.setCurrentIndex(stelle)
        self._gewaehlt[feld] = stelle
        self.stand.setText("")

    @property
    def rate_hz(self) -> int:
        return self.projekt.ergebnisse[self.ergebnis.currentText()].daten.abtastrate_hz

    def _klang(self):
        name, rate = self.klang.currentText(), self.rate_hz
        return KLAENGE[name](rate) if name in KLAENGE else self._aufnahmen[name]

    def hoerprobe(self):
        """Stereo (2, N) fuer die Einstellungen im Fenster."""
        ergebnis, platz = self.ergebnis.currentText(), self.platz.currentText()
        blick = None if self.blick.currentIndex() == 0 else self.blick.currentText()
        schluessel = (ergebnis, platz, blick, self.kopf.currentText())
        if schluessel not in self._ohren:
            kopf = self._koepfe[self.kopf.currentText()]
            self._ohren[schluessel] = self.projekt.ohrantworten(ergebnis, platz, blick, kopf)
        klang = self._klang()
        ohren = falte(klang, self._ohren[schluessel])
        if self.angleichen.isChecked():
            return ohren * SPITZE / abs(ohren).max()
        # Bezug ist der lauteste Platz; am zugewandten Ohr bis zu 6 dB mehr
        bezug = abs(falte(klang, self.projekt.ergebnisse[ergebnis].daten.druck_pa)).max()
        return ohren * SPITZE / max(2 * bezug, abs(ohren).max())

    def ohne_saal(self):
        klang = self._klang()
        return SPITZE / 2 * klang[None].repeat(2, axis=0)

    def _rechne(self, hole):
        self.stand.setText("")
        try:
            return warte_auf(self, _t("Der Klang am Platz wird berechnet"), hole)
        except (ValueError, MemoryError) as fehler:
            self.stand.setText(fehlertext(fehler))
            return None

    def _spiele(self, hole):
        if (ton := self._rechne(hole)) is None:
            return
        self._nummer += 1  # Windows sperrt eine Datei, solange sie spielt
        pfad = self._ordner.filePath(f"hoerprobe_{self._nummer}.wav")
        try:
            self.abspieler.stoppe()
            speichere_stereo(pfad, ton, self.rate_hz)
            self.abspieler.spiele(pfad)
        except OSError as fehler:
            self.stand.setText(
                _t("{fehler}. „Als WAV speichern“ geht trotzdem.", fehler=fehlertext(fehler))
            )
            return
        Path(self._ordner.filePath(f"hoerprobe_{self._nummer - 1}.wav")).unlink(missing_ok=True)

    def _stoppe(self):
        self.abspieler.stoppe()

    def _sichere(self):
        name = f"{self.platz.currentText()} - {Path(self.klang.currentText()).stem}.wav"
        name = "".join("_" if z in '<>:"/\\|?*' else z for z in name)
        pfad, _ = QFileDialog.getSaveFileName(self, _t("Hörprobe speichern"), name, "WAV (*.wav)")
        if not pfad or (ton := self._rechne(self.hoerprobe)) is None:
            return
        if not pfad.lower().endswith(".wav"):
            pfad += ".wav"
        try:
            speichere_stereo(pfad, ton, self.rate_hz)
        except OSError as fehler:
            self.stand.setText(_t("Nicht gespeichert: {fehler}", fehler=fehlertext(fehler, pfad)))
        else:
            self.stand.setText(_t("Gespeichert: {pfad}", pfad=pfad))
