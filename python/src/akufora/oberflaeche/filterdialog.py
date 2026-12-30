# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer EQ und Frequenzweichen mit dem Frequenzgang aller Filter zusammen."""

from collections.abc import Sequence
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QListWidget,
    QMenu,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from akufora.baender import TERZ_MITTENFREQUENZEN
from akufora.filter import Filter, Glocke, Hochpass, TerzEQ, Tiefpass, frequenzgang
from akufora.oberflaeche.bearbeiten import lies_zahl
from akufora.oberflaeche.dialoge import zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, Tafel, px, reihe_ein, setze_groesse
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.report import _filtertext
from akufora.texte import zahlentext

NEU = {
    _t("Hochpass"): Hochpass(80.0),
    _t("Tiefpass"): Tiefpass(80.0),
    _t("Glocke"): Glocke(1000.0, 0.0),
    _t("Terz-EQ"): TerzEQ([0.0] * len(TERZ_MITTENFREQUENZEN)),
}
#: Beschriftung -> Bauart und Ordnung
FLANKEN = {
    **{
        _t("Linkwitz-Riley {wert} dB/Okt.", wert=6 * n): ("linkwitz-riley", n) for n in (2, 4, 6, 8)
    },
    **{_t("Butterworth {wert} dB/Okt.", wert=6 * n): ("butterworth", n) for n in range(1, 9)},
}
LINIE, RASTER, TEXT = "#0b5cad", "#d5d9de", "#5a6370"


def filtertext(f: Filter) -> str:
    return _filtertext(f) if isinstance(f, tuple(type(n) for n in NEU.values())) else _t("Eigener")


class Kurve(QWidget):
    """Pegel aller Filter in Reihe ueber der Frequenz, 20 Hz bis 20 kHz."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(px(self, 460), px(self, 220))
        self.setAccessibleName(_t("Frequenzgang der Filter"))
        self.frequenz_hz = np.geomspace(20, 20000, 400)
        self.pegel_db = np.zeros(400)

    def zeige(self, filter_: Sequence[Filter]):
        betrag = np.abs(frequenzgang(filter_, self.frequenz_hz))
        self.pegel_db = 20 * np.log10(np.maximum(betrag, 1e-9))
        self.update()

    def paintEvent(self, _):
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.fillRect(self.rect(), QColor("white"))
        hoehe = max(18, self.fontMetrics().height())
        links, rand = px(self, 44), px(self, 14)
        feld = QRectF(links, 10, self.width() - links - rand, self.height() - hoehe - 18)
        # Vielfache des Schritts, damit immer eine Linie bei 0 dB liegt
        schritt = 6 if np.ptp(self.pegel_db) <= 24 else 12
        oben = schritt * np.ceil(max(self.pegel_db.max(), 0) / schritt + 0.2)
        unten = schritt * np.floor(min(self.pegel_db.min(), 0) / schritt - 0.2)
        unten = max(unten, oben - 48)

        def x(f):
            return feld.left() + feld.width() * np.log10(f / 20) / 3

        def y(p):
            return feld.top() + feld.height() * (oben - p) / (oben - unten)

        for f in (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
            text = f"{f // 1000} k" if f >= 1000 else str(f)
            maler.setPen(QColor(RASTER))
            maler.drawLine(QPointF(x(f), feld.top()), QPointF(x(f), feld.bottom()))
            maler.setPen(QColor(TEXT))
            rahmen = QRectF(x(f) - links, feld.bottom() + 4, 2 * links, hoehe)
            maler.drawText(rahmen, Qt.AlignmentFlag.AlignCenter, text)
        for p in np.arange(unten, oben + 1, schritt):
            maler.setPen(QPen(QColor(TEXT if p == 0 else RASTER), 1))
            maler.drawLine(QPointF(feld.left(), y(p)), QPointF(feld.right(), y(p)))
            maler.setPen(QColor(TEXT))
            rahmen = QRectF(0, y(p) - hoehe / 2, links - 6, hoehe)
            art = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            maler.drawText(rahmen, art, zahlentext(f"{p:+.0f}" if p else "0 dB"))
        maler.setClipRect(feld)
        maler.setPen(QPen(QColor(LINIE), 2))
        werte = zip(self.frequenz_hz, self.pegel_db, strict=True)
        maler.drawPolyline(QPolygonF([QPointF(x(f), y(p)) for f, p in werte]))


class Filterdialog(QDialog):
    """`filter` enthaelt nach dem Schliessen mit OK die neue Folge."""

    def __init__(self, titel: str, filter_: Sequence[Filter], eltern=None):
        super().__init__(eltern)
        self.setWindowTitle(_t("Filter: {titel}", titel=titel))
        self.filter = tuple(filter_)
        self.felder: dict[str, QWidget] = {}
        self.liste = QListWidget()
        self.liste.setMinimumWidth(px(self.liste, 270))
        self.liste.setAccessibleName(_t("Filter"))
        self.liste.currentRowChanged.connect(self._zeige_felder)
        dazu = QPushButton(_t("Hinzufügen"), autoDefault=False)
        auswahl = QMenu(dazu)
        for name, neu in NEU.items():
            auswahl.addAction(name).triggered.connect(lambda _=False, f=neu: self.fuege_ein(f))
        dazu.setMenu(auswahl)
        self.weg = QPushButton(_t("Entfernen"), autoDefault=False)
        self.weg.clicked.connect(self.entferne)
        art = QDialogButtonBox.StandardButton
        knoepfe = QDialogButtonBox(art.Ok | art.Cancel)
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        self.kurve = Kurve()
        self._feld = QWidget()
        self._oben = QHBoxLayout()
        self._oben.addWidget(self.liste)
        self._oben.addWidget(self._feld, 1)
        reihe = QHBoxLayout()
        reihe.addWidget(dazu)
        reihe.addWidget(self.weg)
        reihe.addStretch(1)
        alles = QVBoxLayout(self)
        alles.addLayout(self._oben, 1)
        alles.addLayout(reihe)
        alles.addWidget(self.kurve, 1)
        alles.addWidget(knoepfe)
        setze_groesse(self, 620, 620)
        self._fuelle(0)

    def fuege_ein(self, f: Filter):
        self.filter = (*self.filter, f)
        self._fuelle(len(self.filter) - 1)

    def entferne(self):
        nr = self.liste.currentRow()
        self.filter = self.filter[:nr] + self.filter[nr + 1 :]
        self._fuelle(min(nr, len(self.filter) - 1))

    def _fuelle(self, nr: int):
        self.liste.blockSignals(True)
        self.liste.clear()
        self.liste.addItems([filtertext(f) for f in self.filter])
        self.liste.setCurrentRow(nr if self.filter else -1)
        self.liste.blockSignals(False)
        self._zeige_felder()
        self.kurve.zeige(self.filter)

    def _aendere(self, **angaben):
        nr = self.liste.currentRow()
        neu = replace(self.filter[nr], **angaben)
        self.filter = (*self.filter[:nr], neu, *self.filter[nr + 1 :])
        self.liste.item(nr).setText(filtertext(neu))
        self.kurve.zeige(self.filter)

    def _zeige_felder(self, _=None):
        nr = self.liste.currentRow()
        self.weg.setEnabled(nr >= 0)
        self.felder, neu = {}, QWidget()
        form = Formular(neu)
        f = self.filter[nr] if nr >= 0 else None
        if f is None:
            form.addRow(
                Beschriftung(_t("Noch kein Filter. Die Filter wirken nacheinander."), wordWrap=True)
            )
        elif isinstance(f, TerzEQ):
            form.addRow(self._terzen(f))
        elif isinstance(f, Hochpass | Tiefpass | Glocke):
            self._zahl(form, "frequenz_hz", _t("Frequenz"), f.frequenz_hz, 1, 40000, 1, 5, "Hz")
            if isinstance(f, Glocke):
                self._zahl(form, "verstaerkung_db", _t("Verstärkung"), f.verstaerkung_db, -40, 40,
                           1, 0.5, "dB")  # fmt: skip
                self._zahl(form, "guete", _t("Güte Q"), f.guete, 0.1, 50, 2, 0.1, "")
                self.felder["guete"].setToolTip(_t("Eine Oktave breit: 1,4. Eine Terz breit: 4,3"))
            else:
                self._flanke(form, f)
        else:
            form.addRow(
                Beschriftung(_t("Eigener Filter aus Python, hier nicht zu ändern."), wordWrap=True)
            )
        self._oben.replaceWidget(self._feld, neu)
        self._feld.hide()
        self._feld.deleteLater()
        self._feld = neu
        reihe_ein(self.liste, neu)

    def _zahl(self, form, name, text, wert, von, bis, stellen, schritt, einheit):
        feld = zahlenfeld(wert, von, bis, stellen, schritt, einheit)
        feld.valueChanged.connect(lambda x: self._aendere(**{name: x}))
        self.felder[name] = feld
        form.addRow(text, feld)

    def _flanke(self, form, f):
        feld = Auswahl()
        feld.addItems(list(FLANKEN))
        feld.setCurrentIndex(list(FLANKEN.values()).index((f.bauart, f.ordnung)))

        def setze(text):
            bauart, ordnung = FLANKEN[text]
            self._aendere(bauart=bauart, ordnung=ordnung)

        feld.currentTextChanged.connect(setze)
        self.felder["flanke"] = feld
        form.addRow(_t("Flanke"), feld)
        hinweis = _t("Bei Weichen mit 12 oder 36 dB/Okt. (Linkwitz-Riley) einen der Wege umpolen.")
        form.addRow(Beschriftung(hinweis, wordWrap=True))

    def _terzen(self, f: TerzEQ) -> QTableWidget:
        tafel = Tafel(len(f.pegel_db), 1)
        tafel.setAccessibleName(_t("Verstärkung je Terz"))
        tafel.setHorizontalHeaderLabels([_t("Verstärkung in dB")])
        tafel.setVerticalHeaderLabels([zahlentext(f"{b:g}") + " Hz" for b in TERZ_MITTENFREQUENZEN])
        tafel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        werte = list(f.pegel_db)

        def schreibe(i):
            tafel.blockSignals(True)
            tafel.setItem(i, 0, QTableWidgetItem(zahlentext(f"{werte[i]:.1f}")))
            tafel.blockSignals(False)

        def lies(i, _):
            try:  # was keine Zahl ist, wird wieder der alte Wert
                werte[i] = float(np.clip(lies_zahl(tafel.item(i, 0).text()), -60, 60))
            except ValueError:
                pass
            schreibe(i)
            self._aendere(pegel_db=tuple(werte))

        for i in range(len(werte)):
            schreibe(i)
        tafel.cellChanged.connect(lies)
        self.felder["terzen"] = tafel
        return tafel
