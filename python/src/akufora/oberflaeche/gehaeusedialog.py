# SPDX-License-Identifier: GPL-3.0-or-later
"""Gehaeuse eines Lautsprechers: Masse, Bezugspunkt und 3D-Modell, mit Vorschau."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QSignalBlocker
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from akufora.gehaeuse import GROESSTES_M, Gehaeuse, box_seiten
from akufora.import_boxmodell import (
    RICHTUNGEN,
    Rohmodell,
    forme_modell,
    lies_boxmodell,
    lies_gehaeusedaten,
)
from akufora.oberflaeche.ballonansicht import PFEIL, TEXT, WEITE, Drehansicht
from akufora.oberflaeche.dialoge import _Dialog, _einheitswahl, zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, px, setze_groesse, warnfarbe
from akufora.oberflaeche.klartext import Beschriftung, Meldung
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.oberflaeche.szene import (
    BOX,
    BOX_FRONT,
    BOX_GITTER,
    GEWAEHLT,
    _boxkoerper,
    _koerper,
    _modellkoerper,
    _netz,
)
from akufora.oberflaeche.warten import warte_auf

ABWEICHUNG = 0.1  # so weit duerfen Modell und Datenblatt auseinanderliegen
DATEIEN = "*.glb *.gltf *.obj *.dxf *.skp *.json"


def masstext(gehaeuse: Gehaeuse | None) -> str:
    """Kurz fuer Listen: Breite, Hoehe und Tiefe, wie im Datenblatt."""
    if gehaeuse is None:
        return _t("Größe unbekannt, im Bild steht ein Symbol")
    tiefe, breite, hoehe = (f"{1000 * m:.0f}" for m in gehaeuse.masse_m)
    text = f"{breite} × {hoehe} × {tiefe} mm"
    return text if gehaeuse.modell is None else _t("{masse}, mit 3D-Modell", masse=text)


def _lies(pfad: str | Path) -> Rohmodell | Gehaeuse:
    if Path(pfad).suffix.lower() != ".json":
        return lies_boxmodell(pfad)
    if (gehaeuse := lies_gehaeusedaten(pfad).gehaeuse) is None:
        raise ValueError(_t("Die Datei nennt weder Maße noch ein Modell."))
    return gehaeuse


class Gehaeuseansicht(Drehansicht):
    """Vorschau mit den Richtungen vorne, links und oben und dem Bezugspunkt."""

    BLICK = (-35.0, 20.0)  # vor allem auf die Vorderseite

    def __init__(self):
        super().__init__(_t("Vorschau des Gehäuses"))
        self.setMinimumSize(px(self, 320), px(self, 300))
        self._bezug = np.zeros(3)

    def zeige(self, gehaeuse: Gehaeuse | None):
        self.koerper = gehaeuse
        self._szene.RemoveAllViewProps()
        if gehaeuse is None:
            self._zeichne_neu()
            return
        masse = np.asarray(gehaeuse.masse_m)
        # Der Bezugspunkt liegt so, dass die Mitte des Gehaeuses im Nullpunkt steht
        self._bezug = np.asarray(gehaeuse.bezug_m) + [masse[0] / 2, 0, 0]
        if gehaeuse.modell is not None:
            for koerper in _modellkoerper(gehaeuse, np.eye(3), self._bezug):
                self._szene.AddActor(koerper)
        else:
            seiten = box_seiten(gehaeuse)
            farben = {"gehaeuse": BOX, "gitter": BOX_GITTER, "akzent": BOX_FRONT}
            for rolle, farbe in farben.items():
                teile = np.concatenate([s.dreiecke() for s in seiten if s.rolle == rolle])
                self._szene.AddActor(_boxkoerper(_netz(teile + self._bezug, 3), farbe))
        self._weite = 0.68 * float(np.linalg.norm(masse))
        von = np.diag(masse / 2)
        self._achsen = np.stack([von, von + PFEIL * self._weite / WEITE * np.eye(3)], axis=1)
        self._szene.AddActor(_koerper(_netz(self._achsen, 2), TEXT, 2))
        self._zeichne_neu()

    def _zeichne_darueber(self, maler: QPainter):
        x, y = self._bildort(self._bezug)
        r = px(self, 5)
        maler.setPen(QPen(QColor("white"), 4))
        for farbe, breite in (("white", 4), (GEWAEHLT, 2)):
            maler.setPen(QPen(QColor(farbe), breite))
            maler.drawLine(QPointF(x - r, y), QPointF(x + r, y))
            maler.drawLine(QPointF(x, y - r), QPointF(x, y + r))
        rand = px(self, 8)
        maler.drawText(rand, self.height() - rand, _t("+ Bezugspunkt"))


class Gehaeusedialog(_Dialog):
    """Fuer einen oder mehrere Lautsprecher im selben Gehaeuse; Ergebnis in `gehaeuse`."""

    def __init__(
        self,
        namen: Sequence[str],
        gehaeuse: Gehaeuse | None = None,
        eltern=None,
        ansicht: Gehaeuseansicht | None = None,
    ):
        """ansicht: Vorschau, None ohne 3D-Grafik."""
        super().__init__(_t("Gehäuse und 3D-Modell"), eltern)
        self._modell = gehaeuse.modell if gehaeuse else None
        self._herkunft = gehaeuse.herkunft if gehaeuse else ""
        self._roh: Rohmodell | None = None
        self._soll: tuple[float, ...] | None = None  # eingetippte Masse, ehe das Modell galt
        self.ansicht = ansicht
        namentext = ", ".join(namen[:3])
        if namen[3:]:
            namentext = _t("{namen} und {zahl} weitere", namen=namentext, zahl=len(namen) - 3)
        kopf = Beschriftung(namentext, wordWrap=True)
        schrift = kopf.font()
        schrift.setBold(True)
        kopf.setFont(schrift)

        tiefe, breite, hoehe = gehaeuse.masse_m if gehaeuse else (0, 0, 0)
        x, y, z = gehaeuse.bezug_m if gehaeuse else (0, 0, 0)
        self.breite, self.hoehe, self.tiefe = (
            zahlenfeld(1000 * m, 0, 1000 * GROESSTES_M, 0, 10, "mm") for m in (breite, hoehe, tiefe)
        )
        for feld in self._massfelder:
            feld.setSpecialValueText(_t("unbekannt"))
        grenze = 1000 * GROESSTES_M
        self.hinten, self.ueber, self.links = (
            zahlenfeld(1000 * m, -grenze, grenze, 0, 10, "mm") for m in (-x, z, y)
        )
        self.laden = QPushButton(_t("3D-Modell laden …"))
        self.laden.setToolTip(_t("glTF/GLB, OBJ, DXF, SKP oder Gehäusedaten als JSON"))
        self.entfernen = QPushButton(_t("3D-Modell entfernen"))
        self.modelltext = Beschriftung(wordWrap=True)
        self.einheit, self.vorne, self.oben = _einheitswahl(), Auswahl(), Auswahl()
        for wahl in (self.vorne, self.oben):
            for richtung in RICHTUNGEN:
                wahl.addItem(richtung.replace("-", "\N{MINUS SIGN}"), richtung)
        self.hinweis = Beschriftung(wordWrap=True)

        self._form = form = Formular()
        form.addRow(Beschriftung(_t("Außenmaße aus dem Datenblatt:"), wordWrap=True))
        form.addRow(_t("Breite"), self.breite)
        form.addRow(_t("Höhe"), self.hoehe)
        form.addRow(_t("Tiefe"), self.tiefe)
        text = _t(
            "Bezugspunkt der Messung, um ihn dreht sich die Box. Bei 0 ist es die Mitte der "
            "Vorderseite:"
        )
        form.addRow(Beschriftung(text, wordWrap=True))
        form.addRow(_t("Hinter der Vorderseite"), self.hinten)
        form.addRow(_t("Über der Mitte"), self.ueber)
        form.addRow(_t("Links der Mitte"), self.links)
        self.links.setToolTip(_t("Von der Box aus gesehen, die nach vorne strahlt"))
        knoepfe = QHBoxLayout()
        for knopf in (self.laden, self.entfernen):
            knopf.setAutoDefault(False)
            knoepfe.addWidget(knopf)
        form.addRow(knoepfe)
        form.addRow(self.modelltext)
        form.addRow(_t("Eine Einheit ist ein"), self.einheit)
        form.addRow(_t("Vorne ist in der Datei"), self.vorne)
        form.addRow(_t("Oben ist in der Datei"), self.oben)
        form.addRow(self.hinweis)
        links, mitte, alles = QWidget(), QHBoxLayout(), QVBoxLayout(self)
        links.setLayout(form)
        links.setMinimumWidth(px(self, 340))
        mitte.addWidget(links)
        if ansicht is not None:
            mitte.addWidget(ansicht, 1)
        unten = _t(
            "Gilt für alle Boxen dieses Typs und auch in neuen Projekten. Nur für die "
            "Darstellung: Ergebnisse ändern sich nicht."
        )
        alles.addWidget(kopf)
        alles.addLayout(mitte, 1)
        alles.addWidget(Beschriftung(unten, wordWrap=True))
        alles.addWidget(self.knoepfe)
        setze_groesse(self, 820 if ansicht is not None else 420, 600)

        self.laden.clicked.connect(self._waehle_datei)
        self.entfernen.clicked.connect(self._entferne_modell)
        for feld in (*self._massfelder, self.hinten, self.ueber, self.links):
            feld.valueChanged.connect(self._zeige)
        for wahl in (self.einheit, self.vorne, self.oben):
            wahl.currentIndexChanged.connect(self._forme)
        self._zeige()

    @property
    def _massfelder(self):
        return self.breite, self.hoehe, self.tiefe

    def _eingetippt(self) -> tuple[float, float, float] | None:
        """Tiefe, Breite, Hoehe in m; None, solange eines fehlt."""
        masse = tuple(f.value() / 1000 for f in (self.tiefe, self.breite, self.hoehe))
        return masse if min(masse) > 0 else None

    @property
    def gehaeuse(self) -> Gehaeuse | None:
        masse = self._modell.masse_m if self._modell is not None else self._eingetippt()
        if masse is None:
            return None
        bezug = (-self.hinten.value() / 1000, self.links.value() / 1000, self.ueber.value() / 1000)
        # Eine Platte ohne Dicke hat keine Tiefe
        masse = tuple(max(m, 0.001) for m in masse)
        return Gehaeuse(masse, bezug, self._modell, self._herkunft)

    def _waehle_datei(self):
        pfad, _ = QFileDialog.getOpenFileName(
            self, _t("3D-Modell laden"), "", _t("3D-Modelle ({dateien})", dateien=DATEIEN)
        )
        if pfad:
            self.lade(pfad)

    def lade(self, pfad: str | Path) -> bool:
        """Liest ein Modell und schlaegt Einheit und Richtungen vor."""
        name = Path(pfad).name
        try:
            roh = warte_auf(self, _t("3D-Modell wird gelesen: {name}", name=name),
                            _lies, pfad)  # fmt: skip
        except Exception as fehler:  # fremde Dateien und Bibliotheken: beliebige Fehler
            text = _t("Das 3D-Modell lässt sich nicht laden: {fehler}", fehler=fehlertext(fehler))
            Meldung.warning(self, self.windowTitle(), text)
            return False
        if self._modell is None:
            self._soll = self._eingetippt()
        if isinstance(roh, Gehaeuse):  # Einheit, Richtungen und Bezugspunkt stehen in der Datei
            self._roh, self._modell, self._herkunft = None, roh.modell, name
            if roh.modell is None:
                self._herkunft = ""
                self._setze_masse(roh.masse_m)
            x, y, z = roh.bezug_m
            for feld, wert in ((self.hinten, -x), (self.links, y), (self.ueber, z)):
                with QSignalBlocker(feld):
                    feld.setValue(1000 * wert)
            self._zeige()
            return True
        einheit_m = roh.vermute_einheit_m(self._soll)
        werte = [self.einheit.itemData(i) for i in range(self.einheit.count())]
        naechste = int(np.argmin([abs(np.log(w / einheit_m)) for w in werte]))
        with (
            QSignalBlocker(self.einheit), QSignalBlocker(self.vorne), QSignalBlocker(self.oben)
        ):  # fmt: skip
            self.einheit.setCurrentIndex(naechste)
            self.vorne.setCurrentIndex(self.vorne.findData(roh.vorne))
            self.oben.setCurrentIndex(self.oben.findData(roh.oben))
        self._roh, self._herkunft = roh, name
        self._forme()
        return True

    def _forme(self, *_):
        if self._roh is None:
            return
        self._modell, grund = None, ""
        try:
            modell = forme_modell(
                self._roh,
                self.einheit.currentData(),
                self.vorne.currentData(),
                self.oben.currentData(),
            )
            if max(modell.masse_m) > GROESSTES_M:
                grund = _t(
                    "Damit wäre die Box {laenge} m groß. Bitte eine andere Einheit wählen.",
                    laenge=f"{max(modell.masse_m):.0f}",
                )
            else:
                self._modell = modell
        except ValueError as fehler:
            grund = fehlertext(fehler)
        self._zeige(grund=grund)

    def _entferne_modell(self):
        self._modell = self._roh = None
        self._herkunft = ""
        if self._soll is not None:
            self._setze_masse(self._soll)
        self._zeige()

    def _setze_masse(self, masse_m: Sequence[float]):
        for feld, wert in zip((self.tiefe, self.breite, self.hoehe), masse_m, strict=True):
            with QSignalBlocker(feld):
                feld.setValue(1000 * wert)

    def _zeige(self, *_, grund: str = ""):
        mit_modell = self._modell is not None or self._roh is not None
        if self._modell is not None:
            self._setze_masse(self._modell.masse_m)
        for feld in self._massfelder:
            feld.setEnabled(not mit_modell)
        self.entfernen.setEnabled(mit_modell)
        for wahl in (self.einheit, self.vorne, self.oben):
            self._form.setRowVisible(wahl, self._roh is not None)
        self.modelltext.setText(
            _t("{datei}. Die Maße kommen aus dem Modell.", datei=self._herkunft)
            if mit_modell
            else _t("Ohne 3D-Modell steht im Bild eine Box mit diesen Maßen.")
        )
        if not grund and self._modell is not None and self._soll is not None:
            ist, soll = np.array(self._modell.masse_m), np.array(self._soll)
            if (np.abs(ist / soll - 1) > ABWEICHUNG).any():
                tiefe, breite, hoehe = (f"{1000 * m:.0f}" for m in self._soll)
                grund = _t(
                    "Weicht von den Maßen ab, die vorher hier standen: {masse}. Stimmen Einheit, "
                    "Vorne und Oben?",
                    masse=f"{breite} × {hoehe} × {tiefe} mm",
                )
        farben = self.hinweis.palette()
        farben.setColor(self.hinweis.foregroundRole(), warnfarbe(self.palette()))
        self.hinweis.setPalette(farben)
        self.hinweis.setText(grund)
        self._form.setRowVisible(self.hinweis, bool(grund))
        leer = not mit_modell and not any(f.value() for f in self._massfelder)
        gehaeuse = self.gehaeuse if self._modell is not None or not mit_modell else None
        ok = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(leer or gehaeuse is not None)
        ok.setToolTip("" if ok.isEnabled() else _t("Breite, Höhe und Tiefe angeben"))
        if self.ansicht is not None:
            self.ansicht.zeige(gehaeuse)

    def done(self, ausgang: int):
        if self.ansicht is not None:
            self.ansicht.schliesse()
        super().done(ausgang)


def frage_gehaeuse(
    namen: Sequence[str], gehaeuse: Gehaeuse | None, eltern, mit_bild: bool = True
) -> tuple[bool, Gehaeuse | None]:
    """Ob mit OK beendet, und das Gehaeuse; None heisst: keine Angaben mehr."""
    dialog = Gehaeusedialog(namen, gehaeuse, eltern, Gehaeuseansicht() if mit_bild else None)
    return bool(dialog.exec()), dialog.gehaeuse
