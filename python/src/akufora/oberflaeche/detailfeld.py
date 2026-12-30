# SPDX-License-Identifier: GPL-3.0-or-later
"""Bereich mit der Detailauswertung zum gewaehlten Objekt, laeuft bei Aenderungen mit."""

import io
import time

from PySide6.QtCore import QSignalBlocker, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QTabBar, QVBoxLayout, QWidget

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.diagramm import bildgroesse
from akufora.oberflaeche import ausgabe, details
from akufora.oberflaeche.bilder import Bildfeld, _fuelle
from akufora.oberflaeche.felder import Auswahl, nebenfarbe, px
from akufora.oberflaeche.karte import hat_kurve
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.texte import zahlentext

PX_JE_ZOLL = 96
KLEINSTES_ZOLL, GROESSTES_ZOLL = (4.8, 1.9), (12.0, 6.0)
TITEL_ZOLL = 0.4  # steht ueber der Zeichenflaeche
#: Hoechstens dieser Anteil der Zeit geht beim Ziehen ins Zeichnen, der Rest gehoert der Maus
ZEICHENANTEIL = 0.25


class Detailauswertung(QWidget):
    """`zeige` nach jeder Aenderung aufrufen; gezeichnet wird nur, solange `offen` gilt."""

    def __init__(self):
        super().__init__()
        self.projekt = Projekt("")
        self.offen = False  # im Fenster zu sehen, nicht geschlossen oder hinter einem Reiter
        self.was: details.Gegenstand | None = None
        self._wege: details.Auswertungen | None = None
        self._gezeigt: tuple[str | None, ...] = ()
        self._karte = ("pegel", None)  # Groesse und Terz, wie unter "Karte" gewaehlt
        self._gemerkt: dict[str, str] = {}  # zuletzt gewaehltes Bild je Art des Objekts
        self._stand = None  # woraus das Bild entstanden ist
        self._dauer_s, self._fertig_s = 0.0, 0.0  # des letzten Bildes
        self._takt = QTimer(self, singleShot=True)
        self._takt.timeout.connect(self.zeichne)
        self.reiter = QTabBar(drawBase=False, expanding=False, usesScrollButtons=True)
        self.reiter.hide()
        self.reiter.currentChanged.connect(self._waehle_bild)
        self.ergebnis, self.band = Auswahl(), Auswahl()
        self.ergebnis.setAccessibleName(_t("Ergebnis"))
        self.ergebnis.setToolTip(_t("Aus welchem Ergebnis die Auswertung stammt"))
        self.ergebnis.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.ergebnis.setMinimumContentsLength(12)
        self.ergebnis.setMaximumWidth(px(self, 220))
        self.ergebnis.currentIndexChanged.connect(self._zeichne_bald)
        self.band.setAccessibleName(_t("Terz"))
        self.band.setToolTip(_t("Terz"))
        self.band.addItem("", None)
        for f in TERZ_MITTENFREQUENZEN:
            self.band.addItem(zahlentext(f"{f:g}") + " Hz", f)
        self.band.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.band.currentIndexChanged.connect(self._zeichne_bald)
        self.titel = QLabel()
        self.feld = Bildfeld()
        self.feld.setMinimumSize(px(self, 240), px(self, 120))
        self.feld.setMargin(4)
        kopf = QHBoxLayout()
        kopf.addWidget(self.titel)
        kopf.addWidget(self.reiter, 1)
        kopf.addWidget(self.ergebnis)
        kopf.addWidget(self.band)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(4, 0, 4, 4)
        spalte.addLayout(kopf)
        spalte.addWidget(self.feld, 1)

    def zeige(self, projekt: Projekt, auswahl, gezeigt=(), groesse="pegel", band_hz=None):
        """auswahl: Art und Name des Objekts oder None.

        gezeigt: Ergebnis der Karte und das der Tabelle. groesse, band_hz: wie unter "Karte".
        """
        self.projekt, self._gezeigt, self._karte = projekt, tuple(gezeigt), (groesse, band_hz)
        self.was = details.gegenstand(projekt, auswahl, next(iter(gezeigt), None))
        if self.offen:
            self._fuelle()

    def bild(self) -> str | None:
        """Kennung des gewaehlten Bildes, siehe `ausgabe.BILDARTEN`."""
        return self.reiter.tabData(self.reiter.currentIndex())

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._zeichne_bald()

    def _fuelle(self):
        """Reiter zum Objekt; was gerade nicht geht, ist grau und nennt beim Anklicken den Grund."""
        was = self.was
        arten = details.BILDER.get(was.art, ()) if was else ()
        vorhanden = [self.reiter.tabData(i) for i in range(self.reiter.count())]
        self._wege = details.Auswertungen(self.projekt, was, self._gezeigt) if arten else None
        self.reiter.setVisible(bool(arten))  # leer haette sie fuer Bildschirmleser keinen Namen
        with QSignalBlocker(self.reiter):
            if vorhanden != list(arten):
                while self.reiter.count():
                    self.reiter.removeTab(0)
                for bild in arten:
                    nr = self.reiter.addTab(ausgabe.BILDARTEN[bild].name)
                    self.reiter.setTabData(nr, bild)
                if (gemerkt := self._gemerkt.get(arten)) is not None:
                    self.reiter.setCurrentIndex(arten.index(gemerkt))
            for nr, bild in enumerate(arten):
                geht = not self._wege.hindernis(bild)
                farbe = self.palette().windowText().color() if geht else nebenfarbe(self.palette())
                self.reiter.setTabTextColor(nr, farbe)
        self.titel.setText(
            "" if not arten else _t("Alle Hörplätze") if was.art == "plaetze" else was.name
        )
        self._fuelle_auswahl()

    def _fuelle_auswahl(self):
        bild = self.bild()
        namen = self._wege.ergebnisse(bild) if bild else []
        # Was in Karte oder Tabelle steht, geht vor; sonst bleibt die eigene Wahl
        vorher = self.ergebnis.currentData() if self._bleibt(namen) else None
        _fuelle(self.ergebnis, {n: n for n in namen}, vorher)
        self.ergebnis.setVisible(bool(namen))
        self._vorn = namen[:1]
        mit_band = bild in {"energie_zeit_kurve", "reflektogramm"}
        self.band.setVisible(mit_band and not self._wege.hindernis(bild))
        if mit_band:
            self.band.setItemText(0, ausgabe.BILDARTEN[bild].ohne)
        self._zeichne_bald()

    _vorn: list[str] = []

    def _bleibt(self, namen: list[str]) -> bool:
        """Ein anderes Ergebnis in Karte oder Tabelle hebt die eigene Wahl auf."""
        return namen[:1] == self._vorn

    def _waehle_bild(self, _nr: int):
        if (bild := self.bild()) is None:
            return
        self._gemerkt[details.BILDER[self.was.art]] = bild
        self._vorn = []
        self._fuelle_auswahl()

    def _zeichne_bald(self, *_):
        """Beim Ziehen kommen viele Aenderungen; dazwischen bleibt Zeit fuer das 3D-Bild."""
        if self.offen and not self._takt.isActive():
            pause_s = self._dauer_s * (1 / ZEICHENANTEIL - 1)
            rest_s = self._fertig_s + pause_s - time.perf_counter()
            self._takt.start(max(0, round(rest_s * 1000)))

    def angaben(self) -> dict:
        """Parameter fuer `ausgabe.zeichne`."""
        bild, name = self.bild(), self.ergebnis.currentData()
        groesse, band_hz = "pegel", self.band.currentData()
        if bild == "karte":
            band_hz = self._karte[1]
            e = self.projekt.ergebnisse[name]
            if hat_kurve(self.projekt, name) and e.auswertung is not None:
                groesse = self._karte[0]
        elif bild not in {"energie_zeit_kurve", "reflektogramm"}:
            band_hz = None
        return {
            "art": bild, "ergebnis": name, "ort": self.was.ort(bild), "groesse": groesse,
            "band_hz": band_hz,
        }  # fmt: skip

    def zeichne(self):
        self._takt.stop()
        if (bild := self.bild()) is None:
            self._zeige_text(details.ohne_bilder(self.was))
            return
        if grund := self._wege.hindernis(bild):
            self._zeige_text(grund)
            return
        angaben, puffer, pixel = self.angaben(), io.BytesIO(), QPixmap()
        # Karte und Abstrahlung haengen auch an Farben und Lautsprechern, die uebrigen Bilder nur
        # am Ergebnis; das ist nach jeder Rechnung ein neues Objekt
        e = self.projekt.ergebnisse.get(angaben["ergebnis"])
        stand = (e, angaben, self.feld.size()) if bild in details.JE_PLATZ and e else None
        if stand and self._stand and stand[0] is self._stand[0] and stand[1:] == self._stand[1:]:
            return
        beginn = time.perf_counter()
        try:
            with bildgroesse(*self._zoll()):
                ausgabe.zeichne(self.projekt, ziel=puffer, **angaben)
            pixel.loadFromData(puffer.getvalue())
            self.feld.zeige(pixel)
            self._stand = stand
        except (ValueError, ImportError) as fehler:
            self._zeige_text(fehlertext(fehler))
        self._fertig_s = time.perf_counter()
        self._dauer_s = self._fertig_s - beginn

    def _zeige_text(self, text: str):
        self._stand = None
        self.feld.zeige_text(text)

    def _zoll(self) -> tuple[float, float]:
        """So gross wie der Platz: Die Schrift bleibt lesbar, statt mit dem Bild zu schrumpfen."""
        feld = self.feld.contentsRect()
        platz = feld.width() / PX_JE_ZOLL, feld.height() / PX_JE_ZOLL - TITEL_ZOLL
        masse = zip(platz, KLEINSTES_ZOLL, GROESSTES_ZOLL, strict=True)
        return tuple(min(max(laenge, unten), oben) for laenge, unten, oben in masse)
