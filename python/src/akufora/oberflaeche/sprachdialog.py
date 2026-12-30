# SPDX-License-Identifier: GPL-3.0-or-later
"""Dialog fuer Sprachpegel und Stoergeraeusch, mit denen der STI rechnet."""

import numpy as np
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QVBoxLayout,
)

from akufora.oberflaeche.dialoge import _Dialog, zahlenfeld
from akufora.oberflaeche.felder import Auswahl, Formular, Ganzzahlfeld, px
from akufora.oberflaeche.karte import hat_kurve
from akufora.oberflaeche.klartext import Beschriftung
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.sprache import OKTAVEN_HZ, Sprachsituation, nr_kurve
from akufora.texte import zahlentext

KEINES, GRENZKURVE, EIGENE = range(3)  # Zeilen der Auswahl fuer das Stoergeraeusch
OHNE_PEGEL, IN_1M = None, ()  # sonst (Ergebnis, Hoerplatz oder None)
VORGABE_NR = 35
AM_PLATZ_DBA, IN_1M_DBA = 70.0, 66.0  # Vorschlaege: Beschallung, angehobene Stimme


class Sprachangaben(_Dialog):
    """ergebnis: das angezeigte; sein Mittel ist die erste Wahl fuer den Ort des Sprachpegels."""

    def __init__(self, projekt: Projekt, ergebnis: str | None = None, eltern=None):
        super().__init__(_t("Sprache und Störgeräusch"), eltern)
        self._projekt, jetzt = projekt, projekt.sprache
        self._abstand_db: dict[tuple, float] = {IN_1M: 0.0}  # Pegel am Ort minus dem in 1 m
        # Stoergeraeusch
        self.stoerung = Auswahl()
        self.stoerung.addItems([_t("keines"), _t("Grenzkurve NR (Lüftung)"), _t("Pegel je Oktave")])
        self.nr = Ganzzahlfeld(minimum=0, maximum=100, value=VORGABE_NR)
        self.nr.setToolTip(_t("Steht oft in der Vorgabe für die Lüftung"))
        self.oktaven = [zahlenfeld(w, -20, 120, 1, 1) for w in nr_kurve(VORGABE_NR)]
        gitter = QGridLayout()
        for spalte, (f, feld) in enumerate(zip(OKTAVEN_HZ, self.oktaven, strict=True)):
            gitter.addWidget(Beschriftung(f"{f} Hz"), 0, spalte)
            feld.setAccessibleName(_t("Störpegel bei {wert} Hz", wert=f))
            gitter.addWidget(feld, 1, spalte)
        if jetzt.stoerpegel_db is not None:
            passend = [nr for nr in range(101) if nr_kurve(nr) == jetzt.stoerpegel_db]
            self.stoerung.setCurrentIndex(GRENZKURVE if passend else EIGENE)
            if passend:
                self.nr.setValue(passend[0])
            self._setze_oktaven(jetzt.stoerpegel_db)
        self.summe = Beschriftung()
        # Sprache
        self.ort = Auswahl()
        self.ort.addItem(_t("nicht angegeben"), OHNE_PEGEL)
        self.ort.addItem(_t("in 1 m vor dem lautesten Lautsprecher"), IN_1M)
        geeignet = [n for n in projekt.ergebnisse if hat_kurve(projekt, n)]
        geeignet = [n for n in geeignet if projekt.ist_aktuell(n)]
        for name in sorted(geeignet, key=lambda n: n != ergebnis):
            self.ort.addItem(_t("im Mittel der Plätze von „{name}“", name=name), (name, None))
            for platz in projekt.ergebnisse[name].punkte:
                self.ort.addItem(
                    _t("am Hörplatz „{platz}“ von „{name}“", platz=platz, name=name), (name, platz)
                )
        self.pegel = zahlenfeld(AM_PLATZ_DBA, -50, 200, 1, 1, "dB(A)")
        self.pegel.setAccessibleName(_t("Pegel der Sprache in dB(A)"))
        self.hinweis = Beschriftung(wordWrap=True)
        self._ort = OHNE_PEGEL
        if jetzt.sprachpegel_1m_dba is not None:
            self._waehle_ort()
            self.pegel.setValue(jetzt.sprachpegel_1m_dba + self._abstand(self._ort))
        self.alle = QCheckBox(_t("Gilt für alle Varianten"))

        form = Formular()
        form.addRow(_t("Störgeräusch am Platz"), self.stoerung)
        form.addRow("NR", self.nr)
        form.addRow(_t("Oktavpegel in dB"), gitter)
        form.addRow(_t("Summe"), self.summe)
        form.addRow(_t("Pegel der Sprache"), self.ort)
        form.addRow("", self.pegel)
        form.addRow(self.hinweis)
        form.addRow(self.alle)
        self._form = form
        form.setRowVisible(self.alle, False)
        spalte = QVBoxLayout(self)
        spalte.addLayout(form)
        spalte.addWidget(self.knoepfe)
        self.setMinimumWidth(px(self, 620))
        self.stoerung.currentIndexChanged.connect(self._waehle_stoerung)
        self.nr.valueChanged.connect(lambda nr: self._setze_oktaven(nr_kurve(nr)))
        for feld in (self.nr, *self.oktaven):
            feld.valueChanged.connect(self._zeige)
        self.ort.currentIndexChanged.connect(self._wechsle_ort)
        self._zeige()

    def biete_varianten_an(self, gleich: bool):
        """Zeigt den Haken fuer alle Varianten; gleich: ob sie bisher uebereinstimmen."""
        self._form.setRowVisible(self.alle, True)
        self.alle.setChecked(gleich)

    def situation(self) -> Sprachsituation:
        stoerung = tuple(feld.value() for feld in self.oktaven)
        pegel = None if self._ort is OHNE_PEGEL else self.pegel.value() - self._abstand(self._ort)
        return Sprachsituation(None if self.stoerung.currentIndex() == KEINES else stoerung, pegel)

    def _abstand(self, ort: tuple) -> float:
        """ValueError, wenn dort keine Sprache ankommt."""
        if ort not in self._abstand_db:
            self._abstand_db[ort] = self._projekt.sprachpegel_gegen_1m_db(*ort)
        return self._abstand_db[ort]

    def _setze_oktaven(self, werte):
        for feld, wert in zip(self.oktaven, werte, strict=True):
            feld.setValue(wert)

    def _waehle_stoerung(self, zeile: int):
        if zeile == GRENZKURVE:
            self._setze_oktaven(nr_kurve(self.nr.value()))
        if zeile != KEINES and self._ort is OHNE_PEGEL:
            self._waehle_ort()  # Ohne Sprachpegel waere das Ergebnis meist falsch
        self._zeige()

    def _waehle_ort(self):
        """Das Mittel des ersten Ergebnisses, ohne Ergebnis 1 m vor der Box."""
        for nr in range(2, self.ort.count()):
            try:
                self._abstand(self.ort.itemData(nr))
            except ValueError:
                continue
            break
        else:
            nr = 1
        self.ort.setCurrentIndex(nr)
        self._wechsle_ort()

    def _wechsle_ort(self, *_):
        """Rechnet den Pegel auf den neuen Ort um, die Sprache bleibt gleich laut."""
        neu, alt = self.ort.currentData(), self._ort
        neu = neu if neu is None else tuple(neu)
        if neu == alt:
            return
        try:
            if neu is not OHNE_PEGEL and alt is not OHNE_PEGEL:
                self.pegel.setValue(self.pegel.value() - self._abstand(alt) + self._abstand(neu))
            elif neu is not OHNE_PEGEL:
                self._abstand(neu)
                self.pegel.setValue(IN_1M_DBA if neu == IN_1M else AM_PLATZ_DBA)
        except ValueError:
            self.ort.setCurrentIndex(
                next(i for i in range(self.ort.count()) if self._daten(i) == alt)
            )
            self.hinweis.setText(_t("Dort kommt keine Sprache an, der Ort bleibt wie vorher."))
            return
        self._ort = neu
        self._zeige()

    def _daten(self, zeile: int) -> tuple | None:
        daten = self.ort.itemData(zeile)
        return daten if daten is None else tuple(daten)

    def _zeige(self, *_):
        art = self.stoerung.currentIndex()
        self.nr.setEnabled(art == GRENZKURVE)
        for feld in self.oktaven:
            feld.setEnabled(art == EIGENE)
        werte = Sprachsituation([feld.value() for feld in self.oktaven])
        summe = zahlentext(f"{np.round(werte.stoerpegel_dba(), 1):.1f}")
        self.summe.setText("–" if art == KEINES else f"{summe} dB(A)")
        ohne_pegel = self._ort is OHNE_PEGEL
        self.pegel.setEnabled(not ohne_pegel)
        if art == KEINES and ohne_pegel:
            text = _t(
                "Der STI enthält dann nur Hall und Echos und fällt im besetzten Saal zu gut aus."
            )
        elif ohne_pegel:
            text = _t(
                "Achtung: Ohne Sprachpegel zählt der gerechnete Pegel der Lautsprecher. Das passt "
                "nur, wenn sie schon Pegel und Spektrum der Sprache haben."
            )
        elif self.ort.count() == 2:
            text = _t(
                "Der Pegel lässt sich auch an den Plätzen vorgeben, sobald „Nachhall und "
                "Kennwerte“ gerechnet ist."
            )
        else:
            text = _t(
                "Alle Lautsprecher werden dafür gemeinsam lauter oder leiser gerechnet, nur für "
                "die Sprache. Pegelkarten ändern sich nicht."
            )
        self.hinweis.setText(text)
