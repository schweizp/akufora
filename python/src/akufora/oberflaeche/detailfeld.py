# SPDX-License-Identifier: GPL-3.0-or-later
"""Bereich mit der Detailauswertung zum gewaehlten Objekt, laeuft bei Aenderungen mit."""

import io
import math
import time
from contextlib import suppress

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QTabBar,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.diagramm import bildgroesse
from akufora.oberflaeche import ausgabe, details
from akufora.oberflaeche.bilder import RELATIV, _fuelle
from akufora.oberflaeche.bildfeld import Sichtknoepfe, Zoomfeld
from akufora.oberflaeche.felder import Auswahl, nebenfarbe, px
from akufora.oberflaeche.flaechenknopf import (
    Flaechenauswahl,
    Flaechenknopf,
    Kartenauswahl,
    Kartenknopf,
    Platzknopf,
)
from akufora.oberflaeche.karte import hat_kurve
from akufora.oberflaeche.klartext import Beschriftung, klar
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.wegefilter import Wegefilter
from akufora.projekt import Projekt
from akufora.texte import zahlentext
from akufora.wege import Weg, beschreibe, gleiche_ankunft

PX_JE_ZOLL = 96
KLEIN_PX = 450  # bis zu dieser Hoehe waeren Nummern und Legende der Karten nicht zu lesen
KLEINSTES_ZOLL, GROESSTES_ZOLL = (4.8, 1.9), (12.0, 6.0)
TITEL_ZOLL = 0.4  # steht ueber der Zeichenflaeche
#: Hoechstens dieser Anteil der Zeit geht beim Ziehen ins Zeichnen, der Rest gehoert der Maus
ZEICHENANTEIL = 0.25
FANG_PIXEL, LINIENFANG_PIXEL = 12, 5  # so nah an einer Marke oder ihrer Linie zaehlt ein Klick


class Wegbild(Zoomfeld):
    """Reflektogramm, dessen Marken sich mit Maus und Pfeiltasten waehlen lassen."""

    gewaehlt = Signal(object)  # der Weg oder None neben den Marken

    def __init__(self):
        super().__init__()
        self.marken: list[tuple[Weg, float, float]] = []
        self.schluessel: frozenset[tuple] = frozenset()  # der hervorgehobenen Wege

    def setze_marken(self, marken):
        """marken: Ergebnis von `ausgabe.zeichne`, nach der Zeit geordnet abgelegt."""
        self.marken = sorted(marken or (), key=lambda m: (m[0].zeit_ms, -m[0].pegel_db))
        mit = bool(self.marken)
        self.setAccessibleDescription(self._text(self.schluessel))
        if not mit:
            self.unsetCursor()

    def _text(self, schluessel) -> str:
        return beschreibe([w for w, _, _ in self.marken], schluessel)

    def weg_an(self, x: float, y: float) -> Weg | None:
        """Weg an einem Punkt des Feldes, sonst der, dessen Linie dort verlaeuft."""
        bild = self.pixmap().deviceIndependentSize()
        links = (self.width() - bild.width()) / 2
        oben = (self.height() - bild.height()) / 2
        orte = [(w, links + a * bild.width(), oben + b * bild.height()) for w, a, b in self.marken]
        nah = [(math.hypot(a - x, b - y), w) for w, a, b in orte]
        if nah and min(n[0] for n in nah) <= FANG_PIXEL:
            return min(nah, key=lambda n: n[0])[1]
        nah = [(abs(a - x), w) for w, a, b in orte if b <= y]
        if nah and min(n[0] for n in nah) <= LINIENFANG_PIXEL:
            return min(nah, key=lambda n: n[0])[1]
        return None

    def lies(self, ort):
        """An den Marken steht schon, welcher Weg gemeint ist."""
        return None if self.marken else super().lies(ort)

    def klick(self, ort):
        if self.marken:
            self.gewaehlt.emit(self.weg_an(ort.x(), ort.y()))

    def mouseMoveEvent(self, ereignis):
        super().mouseMoveEvent(ereignis)
        if not self.marken or ereignis.buttons():
            return
        weg = self.weg_an(ereignis.position().x(), ereignis.position().y())
        if weg is None:
            self.unsetCursor()
            QToolTip.hideText()
            return
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        gleiche = gleiche_ankunft([w for w, _, _ in self.marken], weg)
        QToolTip.showText(
            ereignis.globalPosition().toPoint(),
            klar(self._text({w.schluessel for w in gleiche})),
            self,
        )

    def keyPressEvent(self, ereignis):
        """Links und rechts gehen durch die Ankuenfte, Escape waehlt ab."""
        richtung = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(ereignis.key())
        wege = [w for w, _, _ in self.marken]
        hier = [i for i, w in enumerate(wege) if w.schluessel in self.schluessel]
        if ereignis.key() == Qt.Key.Key_Escape and hier:
            self.gewaehlt.emit(None)
        elif richtung and wege and self.marken:
            nr = 0 if richtung > 0 else len(wege) - 1
            if hier:
                nr = max(hier) + 1 if richtung > 0 else min(hier) - 1
            if 0 <= nr < len(wege):
                self.gewaehlt.emit(wege[nr])
        else:
            super().keyPressEvent(ereignis)

    def focusInEvent(self, ereignis):
        super().focusInEvent(ereignis)
        self._mit_tasten = ereignis.reason() != Qt.FocusReason.MouseFocusReason
        self.update()

    def focusOutEvent(self, ereignis):
        super().focusOutEvent(ereignis)
        self.update()

    _mit_tasten = False

    def paintEvent(self, ereignis):
        super().paintEvent(ereignis)
        if self.hasFocus() and self._mit_tasten:
            maler = QPainter(self)
            maler.setPen(self.palette().highlight().color())
            maler.drawRect(self.rect().adjusted(0, 0, -1, -1))


class Detailauswertung(QWidget):
    """`zeige` nach jeder Aenderung aufrufen; gezeichnet wird nur, solange `offen` gilt."""

    #: Wege fuer das 3D-Bild und die Schluessel der hervorgehobenen; leer: keine zeigen
    #: Dazu, ob sie Nummern tragen: Bei mehreren Plaetzen waeren sie nicht eindeutig
    wege_neu = Signal(list, object, bool)

    def __init__(self, ballon: QWidget | None = None):
        """ballon: `Ballonansicht`; ohne sie gibt es vom Ballon nur ein festes Bild."""
        super().__init__()
        self.projekt = Projekt("")
        self.offen = False  # im Fenster zu sehen, nicht geschlossen oder hinter einem Reiter
        self.was: details.Gegenstand | None = None
        self._wege: details.Auswertungen | None = None
        self._gezeigt: tuple[str | None, ...] = ()
        self._karte = (
            "pegel",
            None,
            None,
        )  # Groesse, Terz, Bewertung wie unter "Karte"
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
        self.ergebnis.currentIndexChanged.connect(self._zeichne_gleich)
        self.ergebnis.currentIndexChanged.connect(lambda _: self._fuelle_flaechen())
        self.band.setAccessibleName(_t("Terz"))
        self.band.setToolTip(_t("Terz"))
        self.band.addItem("", None)
        for f in TERZ_MITTENFREQUENZEN:
            self.band.addItem(zahlentext(f"{f:g}") + " Hz", f)
        self.band.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.band.currentIndexChanged.connect(self._zeichne_gleich)
        self.ballonband = Auswahl()
        self.ballonband.setAccessibleName(_t("Terz"))
        self.ballonband.setToolTip(_t("Terz"))
        for f in TERZ_MITTENFREQUENZEN:
            self.ballonband.addItem(zahlentext(f"{f:g}") + " Hz", f)
        self.ballonband.setCurrentIndex(TERZ_MITTENFREQUENZEN.index(1000))
        self.ballonband.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.ballonband.currentIndexChanged.connect(self._zeichne_gleich)
        self.richtung = Auswahl()
        self.richtung.setAccessibleName(_t("Richtung"))
        self.richtung.setToolTip(_t("Welcher Schnitt durch die Achse der Box zu sehen ist"))
        for text, richtung in ausgabe.RICHTUNGSNAMEN.items():
            self.richtung.addItem(text, richtung)
        self.richtung.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.richtung.currentIndexChanged.connect(self._zeichne_gleich)
        self.platz = Auswahl()  # zu einem Lautsprecher gehoert keiner von selbst
        self.platz.setAccessibleName(_t("Hörplatz"))
        self.platz.setToolTip(_t("Für welchen Hörplatz das Reflektogramm gilt"))
        self.platz.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.platz.setMaximumWidth(px(self, 180))
        self.platz.currentIndexChanged.connect(self._zeichne_gleich)
        self.flaechenauswahl = Flaechenauswahl()
        self.flaechen = Flaechenknopf(self.flaechenauswahl)
        self.flaechenauswahl.geaendert.connect(self._zeichne_gleich)
        self.kartenauswahl = Kartenauswahl()
        self.kartenflaechen = Kartenknopf(self.kartenauswahl)
        self.kartenauswahl.geaendert.connect(self._zeichne_gleich)
        self.platzauswahl = Flaechenauswahl()
        self.plaetze = Platzknopf(self.platzauswahl)
        self.platzauswahl.geaendert.connect(self._zeichne_gleich)
        self.titel = Beschriftung()
        self.wege = QCheckBox(_t("Wege im Saal"))
        self.wege.setToolTip(
            _t(
                "Zeigt die Schallwege dieses Reflektogramms im 3D-Bild. Ein Klick auf einen Punkt "
                "im Diagramm hebt seinen Weg hervor."
            )
        )
        self.wege.toggled.connect(self._schalte_wege)
        self.relativ = QCheckBox(_t("Relative Pegel"))
        self.relativ.setToolTip(RELATIV)
        self.relativ.toggled.connect(self._zeichne_gleich)
        self.wegefilter = Wegefilter()
        self.wegefilter.geaendert.connect(self._filtere_wege)
        self._raum = None
        self._wegdauer_s = 0.0  # so lange brauchen die Wege
        self._wegtakt = QTimer(self, singleShot=True)  # je Schritt nur einmal
        self._wegtakt.timeout.connect(self._melde_wege)
        self.feld = Wegbild()
        self.feld.gewaehlt.connect(self._waehle_weg)
        self.feld.ausschnitt_neu.connect(self.zeichne)
        self.sichtknoepfe = Sichtknoepfe(self.feld)
        self.feld.setMinimumSize(px(self, 240), px(self, 120))
        self.feld.setMargin(4)
        kopf = QHBoxLayout()
        kopf.addWidget(self.titel)
        kopf.addWidget(self.reiter, 1)
        kopf.addWidget(self.sichtknoepfe)
        kopf.addWidget(self.wegefilter)
        kopf.addWidget(self.relativ)
        kopf.addWidget(self.wege)
        kopf.addWidget(self.platz)
        kopf.addWidget(self.plaetze)
        kopf.addWidget(self.flaechen)
        kopf.addWidget(self.kartenflaechen)
        kopf.addWidget(self.ergebnis)
        kopf.addWidget(self.band)
        kopf.addWidget(self.ballonband)
        kopf.addWidget(self.richtung)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(4, 0, 4, 4)
        spalte.addLayout(kopf)
        spalte.addWidget(self.feld, 1)
        self.ballon = ballon
        if ballon is not None:
            spalte.addWidget(ballon, 1)
            ballon.hide()

    def zeige(
        self, projekt: Projekt, auswahl, gezeigt=(), groesse="pegel", band_hz=None, bewertung=None
    ):
        """auswahl: Art und Name des Objekts oder None.

        gezeigt: Ergebnis der Karte und das der Tabelle. Uebrige: wie unter "Karte".
        """
        self.projekt, self._gezeigt = projekt, tuple(gezeigt)
        self._karte = groesse, band_hz, bewertung
        vorher, self.was = self.was, details.gegenstand(projekt, auswahl, next(iter(gezeigt), None))
        raum = projekt.rechenraum
        if raum is not self._raum:  # die Nummern der Flaechen gelten nicht mehr
            self._raum, self.feld.schluessel = raum, frozenset()
        platz = self.was.name if self.was and self.was.art == "platz" else self.platz.currentData()
        _fuelle(self.platz, {n: n for n in projekt.punkte_m}, platz)
        if self.offen:
            self._fuelle()
            if self.was != vorher:
                self._zeichne_gleich()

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
                    name = details.REITER.get(bild) or ausgabe.BILDARTEN[bild].name
                    nr = self.reiter.addTab(name)
                    self.reiter.setTabData(nr, bild)
                if (gemerkt := self._gemerkt.get(arten)) is not None:
                    self.reiter.setCurrentIndex(arten.index(gemerkt))
            for nr, bild in enumerate(arten):
                geht = not self._wege.hindernis(bild)
                farbe = self.palette().windowText().color() if geht else nebenfarbe(self.palette())
                self.reiter.setTabTextColor(nr, farbe)
        self.titel.setText(
            ""
            if not arten
            else {
                "plaetze": _t("Alle Hörplätze"),
                "quellen": _t("Alle Lautsprecher"),
                "flaechen": _t("Alle Publikumsflächen"),
            }.get(was.art, was.name)
        )
        self._fuelle_auswahl()

    def _fuelle_auswahl(self):
        bild = self.bild()
        eintraege = self._wege.auswahl(bild) if bild else {}
        namen = list(eintraege.values())
        # Was in Karte oder Tabelle steht, geht vor; sonst bleibt die eigene Wahl
        vorher = self.ergebnis.currentData() if self._bleibt(namen) else None
        _fuelle(self.ergebnis, eintraege, vorher)
        self.ergebnis.setVisible(bool(namen))
        self._vorn = namen[:1]
        self.flaechen.setVisible(bool(namen) and self.was.art == "flaechen")
        self.plaetze.setVisible(bool(namen) and self._mehrere_plaetze(bild))
        eine_karte = bild == "karte" and self.was.art == "flaeche"
        self.kartenflaechen.setVisible(
            bool(namen) and eine_karte and len(self.projekt.publikum) > 1
        )
        self._fuelle_flaechen()
        mit_band = bild in {"energie_zeit_kurve", "reflektogramm"}
        wege = bild == "reflektogramm" and self._wege.mit_wegen()
        self.band.setVisible(mit_band and (wege or not self._wege.hindernis(bild)))
        if mit_band:
            self.band.setItemText(0, ausgabe.BILDARTEN[bild].ohne)
        self.ballonband.setVisible(bild == "ballon" and self.ballon is not None)
        self.richtung.setVisible(bild in ausgabe.MIT_RICHTUNG)
        self.wege.setVisible(wege)
        self.wegefilter.setVisible(wege)
        self.relativ.setVisible(bild == "reflektogramm" and not self._wege.hindernis(bild))
        self.platz.setVisible(wege and self.was.art in details.BOXEN)
        self._zeichne_bald()

    _vorn: list[str] = []

    def _fuelle_flaechen(self):
        """Welche Flaechen oder Plaetze gerechnet sind, haengt vom gewaehlten Ergebnis ab."""
        if self._wege is not None and self.was.art == "plaetze":
            e = self.projekt.ergebnisse.get(self.ergebnis.currentData())
            if e is not None:
                self.plaetze.zeige(e.punkte, e.punkte)
        if self._wege is None or self.was.art not in {"flaeche", "flaechen"}:
            return
        gerechnet = self._wege.gerechnete_flaechen(self.ergebnis.currentData())
        if self.was.art == "flaechen":
            self.flaechen.zeige(list(self.projekt.publikum), gerechnet)
        else:
            self.kartenflaechen.zeige_zu(self.was.name, list(self.projekt.publikum), gerechnet)

    def _mehrere_plaetze(self, bild: str | None) -> bool:
        return self.was.art == "plaetze" and bild in ausgabe.MEHRERE_PLAETZE

    def _ohne_flaechen(self) -> frozenset[str] | None:
        """Abgewaehlte Flaechen; None, wo es nichts zu waehlen gibt."""
        if self.was.art == "flaechen":
            return self.flaechenauswahl.ohne
        if self.was.art == "flaeche":
            return self.kartenauswahl.ohne(self.was.name, self.projekt.publikum)
        return None

    def _bleibt(self, namen: list[str]) -> bool:
        """Ein anderes Ergebnis in Karte oder Tabelle hebt die eigene Wahl auf."""
        return namen[:1] == self._vorn

    def _waehle_bild(self, _nr: int):
        if (bild := self.bild()) is None:
            return
        self._gemerkt[details.BILDER[self.was.art]] = bild
        self._vorn = []
        self._fuelle_auswahl()
        self._zeichne_gleich()

    def _schalte_wege(self, an: bool):
        if not an:
            self.feld.schluessel = frozenset()
        self._zeichne_gleich()

    def _filtere_wege(self):
        self.feld.schluessel = frozenset()  # der hervorgehobene faellt vielleicht weg
        self._zeichne_gleich()

    def _waehle_weg(self, weg: Weg | None):
        """Hebt den Weg hervor; derselbe noch einmal oder ein Klick daneben hebt das auf."""
        wege = [w for w, _, _ in self.feld.marken]
        neu = frozenset(w.schluessel for w in gleiche_ankunft(wege, weg)) if weg else frozenset()
        self.feld.schluessel = frozenset() if neu == self.feld.schluessel else neu
        if self.feld.schluessel:
            with QSignalBlocker(self.wege):
                self.wege.setChecked(True)
        self.zeichne()
        self._melde_wege()

    def _melde_wege(self):
        """Schickt dem 3D-Bild die Wege; sie folgen beim Ziehen schneller als das Diagramm."""
        self._wegtakt.stop()
        beginn, wege, alle = time.perf_counter(), [], False
        if self.offen and self.wege.isChecked() and self.bild() == "reflektogramm":
            if self._wege.mit_wegen():
                alle, band_hz = self.was.art == "plaetze", self.band.currentData()
                for platz in self.projekt.punkte_m if alle else [self._ort("reflektogramm")]:
                    with suppress(ValueError):  # es kommt kein Schall an, das steht im Diagramm
                        wege += self.projekt.reflexionswege(
                            platz,
                            quellen=self._box(),
                            band_hz=band_hz,
                            **self.wegefilter.angaben(),
                        )
        if alle:  # alle Wege aller Plaetze waeren ein Knaeuel
            wege = [w for w in wege if w.nummer]
        self.wege_neu.emit(wege, frozenset() if alle else self.feld.schluessel, not alle)
        self._wegdauer_s = time.perf_counter() - beginn

    def _ort(self, bild: str):
        """Ort fuer `ausgabe.zeichne`; zum Lautsprecher der daneben gewaehlte Hoerplatz."""
        if bild == "reflektogramm" and self.was.art in details.BOXEN:
            return self.platz.currentData()
        if self._mehrere_plaetze(bild):
            return self.plaetze.plaetze()
        return self.was.ort(bild)

    def _box(self) -> str | None:
        return self.was.name if self.was.art in {"quelle", "gruppe"} else None

    def schliesse(self):
        """Nicht mehr zu sehen: Dann stehen auch keine Wege mehr im Saal."""
        self.offen = False
        self._melde_wege()

    def _zeichne_gleich(self, *_):
        """Nach einer Auswahl, ohne die Pause, die beim Ziehen noetig ist."""
        self._zeichne_bald()
        if self.offen:
            self._takt.start(0)

    def _zeichne_bald(self, *_):
        """Beim Ziehen kommen viele Aenderungen; dazwischen bleibt Zeit fuer das 3D-Bild."""
        if self.offen:
            if not self._wegtakt.isActive():  # bei vielen Plaetzen bleibt Zeit fuer die Maus
                self._wegtakt.start(round(self._wegdauer_s * 1000) if self._wegdauer_s > 0.1 else 0)
        if self.offen and not self._takt.isActive():
            pause_s = self._dauer_s * (1 / ZEICHENANTEIL - 1)
            rest_s = self._fertig_s + pause_s - time.perf_counter()
            self._takt.start(max(0, round(rest_s * 1000)))

    def angaben(self) -> dict:
        """Parameter fuer `ausgabe.zeichne`."""
        bild, name = self.bild(), self.ergebnis.currentData()
        groesse, band_hz = "pegel", self.band.currentData()
        wie_karte = bild in {"karte", "verteilung"}
        if wie_karte:
            band_hz = self._karte[1]
            namen = [name]
            if self.was.art != "schnitt":
                ohne = self._ohne_flaechen() if bild == "karte" else ()
                namen = ausgabe.flaechennamen(self.projekt, name, ohne)
            fertig = all(self.projekt.ergebnisse[n].auswertung is not None for n in namen)
            if hat_kurve(self.projekt, name) and fertig:
                groesse = self._karte[0]
        elif bild not in {"energie_zeit_kurve", "reflektogramm"}:
            band_hz = None
        return {
            "art": bild, "ergebnis": name, "ort": self._ort(bild), "groesse": groesse,
            "band_hz": band_hz,
            "box": self._box() if bild == "reflektogramm" else None,
            "bewertung": self._karte[2] if groesse == "pegel" and wie_karte else None,
            "wegefilter": self.wegefilter.angaben() if bild == "reflektogramm" else None,
            "relativ": bild == "reflektogramm" and self.relativ.isChecked(),
            "ohne_flaechen": self._ohne_flaechen(),
            "richtung": self.richtung.currentData(),
            "gewaehlt": self.feld.schluessel if bild == "reflektogramm" else (),
        }  # fmt: skip

    def zeichne(self):
        self._takt.stop()
        if (bild := self.bild()) is None:
            self._zeige_text(details.ohne_bilder(self.was))
            return
        if grund := self._wege.hindernis(bild):
            self._zeige_text(grund)
            return
        if bild == "ballon" and self.ballon is not None:
            self._zeige_ballon()
            return
        self._zeige_feld()
        angaben, puffer, pixel = self.angaben(), io.BytesIO(), QPixmap()
        # Karte und Abstrahlung haengen auch an Farben und Lautsprechern, die uebrigen Bilder nur
        # am Ergebnis; das ist nach jeder Rechnung ein neues Objekt
        e = self.projekt.ergebnisse.get(angaben["ergebnis"])
        self.feld.beginne(ausgabe.gleiche_achsen(angaben))
        sicht = self.feld.wunsch()
        stand = (
            (e, angaben, self.feld.size(), (sicht.x, sicht.y))
            if bild in details.JE_PLATZ and e
            else None
        )
        if stand and self._stand and stand[0] is self._stand[0] and stand[1:] == self._stand[1:]:
            return
        klein = self.feld.height() < KLEIN_PX
        beginn = time.perf_counter()
        try:
            with bildgroesse(*self._zoll()):
                marken = ausgabe.zeichne(
                    self.projekt, ziel=puffer, klein=klein, ausschnitt=sicht, **angaben
                )
            pixel.loadFromData(puffer.getvalue())
            self.feld.setAccessibleName(ausgabe.BILDARTEN[bild].name)
            self.feld.zeige(pixel, sicht)
            self.feld.setze_marken(marken)
            self._stand = stand
        except (ValueError, ImportError) as fehler:
            self._zeige_text(fehlertext(fehler))
        self._fertig_s = time.perf_counter()
        self._dauer_s = self._fertig_s - beginn

    def _zeige_ballon(self):
        beginn = time.perf_counter()
        self._stand = None
        self.feld.setze_marken(())
        quelle, titel = self.projekt._richtquelle(self.was.name, None)
        farbskala = self.projekt._farbskala(None)
        try:
            self.ballon.zeige(quelle, titel, self.ballonband.currentData(), farbskala)
        except (ValueError, ImportError) as fehler:
            self._zeige_text(fehlertext(fehler))
            return
        self.feld.hide()
        self.sichtknoepfe.hide()
        self.ballon.show()
        self._fertig_s = time.perf_counter()
        self._dauer_s = self._fertig_s - beginn

    def _zeige_feld(self):
        if self.ballon is not None:
            self.ballon.hide()
        self.feld.show()
        self.sichtknoepfe.show()

    def _zeige_text(self, text: str):
        self._zeige_feld()
        self._stand = None
        self.feld.setze_marken(())
        self.feld.zeige_text(text)

    def _zoll(self) -> tuple[float, float]:
        """So gross wie der Platz: Die Schrift bleibt lesbar, statt mit dem Bild zu schrumpfen."""
        feld = self.feld.contentsRect()
        platz = feld.width() / PX_JE_ZOLL, feld.height() / PX_JE_ZOLL - TITEL_ZOLL
        masse = zip(platz, KLEINSTES_ZOLL, GROESSTES_ZOLL, strict=True)
        return tuple(min(max(laenge, unten), oben) for laenge, unten, oben in masse)
