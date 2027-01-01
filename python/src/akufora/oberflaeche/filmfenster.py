# SPDX-License-Identifier: GPL-3.0-or-later
"""Animation der Wellenausbreitung: Angaben vor dem Rechnen und Abspielen mit Export als GIF."""

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from akufora.oberflaeche.bildfeld import Bildfeld
from akufora.oberflaeche.dialoge import _Dialog
from akufora.oberflaeche.felder import Auswahl, Formular, Ganzzahlfeld, px, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung, Meldung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.warten import warte_mit_verlauf
from akufora.projekt import Projekt
from akufora.schnitt import Schnittebene
from akufora.wellenfilm import (
    DAUER_S,
    GIF_S,
    Filmbild,
    Wellenfilm,
    speichere_gif,
    uebliche_dauer_s,
    uebliche_ebenen,
)

EBENEN = {
    "waagrecht": _t("Waagrecht in Ohrhöhe"),
    "laengs": _t("Senkrecht, längs durch die Mitte"),
    "quer": _t("Senkrecht, quer durch die Mitte"),
}
GRENZEN_HZ = (63, 125, 250)
ZEITLUPEN = (20, 40, 80, 160)


class Filmwahl(_Dialog):
    """Ebene, Dauer und hoechste Frequenz; nach OK stehen sie in `angaben`."""

    def __init__(self, projekt: Projekt, eltern=None):
        super().__init__(_t("Wellenausbreitung als Animation"), eltern)
        self.ebene = Auswahl()
        for name in projekt.schnitte:
            self.ebene.addItem(name, projekt.schnitte[name])
        for art, lage in uebliche_ebenen(projekt.raum).items():
            self.ebene.addItem(EBENEN[art], lage)
        self.dauer = Ganzzahlfeld(suffix=" ms", singleStep=10)
        self.dauer.setRange(*(round(1000 * s) for s in DAUER_S))
        self.dauer.setValue(round(1000 * uebliche_dauer_s(projekt.raum, projekt.luft)))
        self.dauer.setToolTip(_t("In 100 ms läuft der Schall rund 34 m weit."))
        self.grenze = Auswahl()
        for f in GRENZEN_HZ:
            self.grenze.addItem(_t("bis {f} Hz", f=f), float(f))
        self.grenze.setCurrentIndex(len(GRENZEN_HZ) - 1)
        self.grenze.setToolTip(
            _t("Tiefere Töne haben längere Wellen und sind schneller gerechnet.")
        )
        text = Beschriftung(
            _t(
                "Alle eingeschalteten Lautsprecher geben zugleich einen kurzen Impuls ab, mit "
                "ihrem Pegel, Delay, EQ und ihrer Polung. Der Film zeigt, wie er sich im Saal "
                "ausbreitet, auf Wände trifft und sich überlagert. Eigene Ebenen kommen aus "
                "Einfügen → Schnittebene."
            ),
            wordWrap=True,
        )
        form = Formular()
        form.addRow(_t("Ebene"), self.ebene)
        form.addRow(_t("Dauer"), self.dauer)
        form.addRow(_t("Frequenzen"), self.grenze)
        self.knoepfe.button(QDialogButtonBox.StandardButton.Ok).setText(_t("Berechnen"))
        aufbau = QVBoxLayout(self)
        aufbau.setSpacing(px(self, 10))
        aufbau.addWidget(text)
        aufbau.addLayout(form)
        aufbau.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 460))

    def angaben(self) -> dict:
        """Parameter fuer `Projekt.berechne_wellenfilm`."""
        ebene: Schnittebene = self.ebene.currentData()
        return {
            "schnitt": ebene, "titel": self.ebene.currentText(),
            "dauer_s": self.dauer.value() / 1000, "f_max_hz": self.grenze.currentData(),
        }  # fmt: skip


class Film(_Dialog):
    """Spielt einen `Wellenfilm` in Zeitlupe ab, von vorn, sobald er zu Ende ist."""

    def __init__(self, film: Wellenfilm, projektname: str = "", eltern=None):
        super().__init__(_t("Wellenausbreitung als Animation"), eltern)
        self.film, self._projektname = film, projektname
        self._zeichner = Filmbild(film)
        self.feld = Bildfeld()
        self.feld.setAccessibleName(_t("Schalldruck in der Ebene"))
        self.regler = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=len(self._zeichner) - 1)
        self.regler.setAccessibleName(_t("Zeitpunkt"))
        self.regler.valueChanged.connect(self._zeige)
        self.regler.sliderPressed.connect(self.halte_an)
        self.knopf = QPushButton(autoDefault=False)
        self.knopf.clicked.connect(lambda: self.halte_an() if self.laeuft() else self.spiele())
        self.tempo = Auswahl()
        for faktor in ZEITLUPEN:
            self.tempo.addItem(_t("{faktor}-mal langsamer", faktor=faktor), faktor)
        self.tempo.setCurrentIndex(ZEITLUPEN.index(40))
        self.tempo.setAccessibleName(_t("Zeitlupe"))
        speichern = QPushButton(_t("Als Video speichern (GIF) …"), autoDefault=False)
        speichern.setToolTip(_t("Animiertes GIF: läuft im Browser und in Präsentationen."))
        speichern.clicked.connect(self._frage_pfad)
        self.knoepfe.setStandardButtons(QDialogButtonBox.StandardButton.Close)
        self.knoepfe.addButton(speichern, QDialogButtonBox.ButtonRole.ActionRole)
        reihe = QHBoxLayout()
        reihe.addWidget(self.knopf)
        reihe.addWidget(self.regler, 1)
        reihe.addWidget(self.tempo)
        aufbau = QVBoxLayout(self)
        aufbau.addWidget(self.feld, 1)
        aufbau.addLayout(reihe)
        aufbau.addWidget(self.knoepfe)
        setze_groesse(self, 980, 780)
        self._zeit_s = float(film.zeit_s[0])
        self._takt = QTimer(self, interval=round(1000 * GIF_S))
        self._takt.timeout.connect(self._weiter)
        self._zeige(0)
        self.spiele()

    def laeuft(self) -> bool:
        return self._takt.isActive()

    def spiele(self):
        nr = self.regler.value()
        self._zeit_s = float(self.film.zeit_s[0 if nr == self.regler.maximum() else nr])
        self._takt.start()
        self.knopf.setText(_t("Anhalten"))

    def halte_an(self):
        self._takt.stop()
        self.knopf.setText(_t("Abspielen"))

    def done(self, ergebnis: int):
        self._takt.stop()
        super().done(ergebnis)

    def _weiter(self):
        zeiten = self.film.zeit_s
        self._zeit_s += GIF_S / self.tempo.currentData()
        if self._zeit_s > zeiten[-1]:
            self._zeit_s = float(zeiten[0])
        self.regler.setValue(int(abs(zeiten - self._zeit_s).argmin()))

    def _zeige(self, nr: int):
        bild = self._zeichner.rgba(nr)
        hoehe, breite = bild.shape[:2]
        art = QImage.Format.Format_RGBA8888
        self.feld.zeige(QPixmap.fromImage(QImage(bild.data, breite, hoehe, 4 * breite, art)))

    def _frage_pfad(self):
        from akufora.export_daten import _dateinamen

        self.halte_an()
        name = " - ".join(t for t in (self._projektname, self.film.titel) if t)
        pfad, _ = QFileDialog.getSaveFileName(
            self, _t("Video speichern"), f"{_dateinamen([name])[0]}.gif",
            _t("Animiertes GIF (*.gif)"),
        )  # fmt: skip
        if pfad:
            self.speichere(pfad if Path(pfad).suffix else f"{pfad}.gif")

    def speichere(self, pfad: str | Path) -> bool:
        tempo = self.tempo.currentData()
        try:
            warte_mit_verlauf(
                self,
                _t("Das Video wird gespeichert …"),
                lambda verlauf: speichere_gif(self.film, pfad, tempo, melde=verlauf),
            )
        except (OSError, ValueError) as fehler:
            text = _t(
                "Das Video lässt sich nicht speichern:\n{pfad}\n\n{fehler}",
                pfad=pfad,
                fehler=fehlertext(fehler, pfad),
            )
            Meldung.warning(self, self.windowTitle(), text)
            return False
        return True
