# SPDX-License-Identifier: GPL-3.0-or-later
"""Publikumsflaechen mit der Maus: als Rechteck zeichnen und an Griffen ziehen."""

from dataclasses import replace

import numpy as np
from PySide6.QtCore import Qt

from akufora.oberflaeche import bearbeiten, publikumsbau
from akufora.oberflaeche.besetzung import frage_besetzung
from akufora.oberflaeche.felder import setze_zeiger
from akufora.oberflaeche.meldungen import fehlertext
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.publikum import Publikumsflaeche
from akufora.texte import zahlentext

ERSTE_ECKE = _t("Publikumsfläche: die erste Ecke auf dem Boden anklicken. Esc bricht ab.")
ZWEITE_ECKE = _t("Publikumsfläche: die gegenüberliegende Ecke anklicken. Esc bricht ab.")


class Publikumsmodus:
    """Erwartet, was `Fenster` hat."""

    def _baue_publikumsmodus(self):
        self._zeichnet_rechteck = False
        self._zugflaeche: Publikumsflaeche | None = None  # zu Beginn des Ziehens
        if self._ansicht is not None:
            self._ansicht.stelle_gezeigt.connect(self._zeige_rechteck)
            self._ansicht.stelle_gewaehlt.connect(self._nimm_ecke)

    def _beginne_rechteck(self):
        if self._ansicht is None or not bearbeiten.bodenflaechen(self.projekt.raum):
            self._melde(_t("Dafür braucht das Projekt einen Raum mit einem Boden."))
            return
        self.eigenschaften.uebernimm_eingabe()
        self._beende_wahl()
        self.messen.setChecked(False)  # Klicks koennen nur eines bedeuten
        if self.flaechenwahl is not None:
            self.flaechenwahl.close()
        self._zeichnet_rechteck = True
        self._ansicht.platziert = "publikum"
        setze_zeiger(self._ansicht, Qt.CursorShape.CrossCursor)
        self._esc.setEnabled(True)
        self.statusBar().showMessage(ERSTE_ECKE)

    def _beende_rechteck(self):
        if not self._zeichnet_rechteck:
            return
        self._zeichnet_rechteck = False
        self._ansicht.platziert = None
        setze_zeiger(self._ansicht, None)
        self._esc.setEnabled(False)
        self.statusBar().clearMessage()
        self._ansicht.szene.anfang = None
        self._zeige_umriss(None)

    def _zeige_umriss(self, ecken_m: np.ndarray | None):
        self._ansicht.szene.umriss_m = ecken_m
        self._ansicht.szene.zeichne_wahl()
        self._ansicht.aktualisiere()

    def _zeige_rechteck(self, stelle):
        """Zeigt bei Bewegung der Maus, wie gross die Flaeche beim naechsten Klick wird."""
        if not self._zeichnet_rechteck or self._ansicht.szene.anfang is None:
            return
        ecken = None
        if stelle is not None:
            ecken = publikumsbau.spanne_auf(self._ansicht.szene.anfang, stelle)
        masse = "" if ecken is None else f" {_groesse(ecken)}."
        self.statusBar().showMessage(ZWEITE_ECKE + masse)
        self._zeige_umriss(ecken)

    def _nimm_ecke(self, stelle):
        if not self._zeichnet_rechteck:
            return
        szene = self._ansicht.szene
        if szene.anfang is None:
            szene.anfang = stelle and publikumsbau.beginne(self.projekt.raum, *stelle)
            text = (
                ZWEITE_ECKE
                if szene.anfang
                else _t("Dort ist kein Boden. {erste_ecke}", erste_ecke=ERSTE_ECKE)
            )
            self.statusBar().showMessage(text)
            self._zeige_umriss(None)
            return
        ecken = None if stelle is None else publikumsbau.spanne_auf(szene.anfang, stelle)
        if ecken is None:
            self.statusBar().showMessage(
                _t("Mindestens 0,5 × 0,5 m. {zweite_ecke}", zweite_ecke=ZWEITE_ECKE)
            )
            return
        try:
            flaeche = Publikumsflaeche(ecken)
        except ValueError as fehler:
            self.statusBar().showMessage(f"{fehlertext(fehler)}. {ZWEITE_ECKE}")
            return
        self._beende_rechteck()
        ja, material = frage_besetzung(self.projekt.raum, flaeche, self)
        if not ja:
            return
        flaeche = replace(flaeche, material=material)
        self._fuege_ein("flaeche", _t("Publikum"), flaeche)
        self.statusBar().showMessage(
            _t(
                "{auswahl}: {ecken}. An den Würfeln ziehen oder unter Eigenschaften eingeben",
                auswahl=self.auswahl[1],
                ecken=_groesse(ecken),
            ),
            15_000,
        )

    def _ziehe_publikum(self, griff: str, weg_m):
        """Ein Schritt mit gedrueckter Maustaste; gerechnet wird immer ab dem Beginn des Zugs."""
        name = self.auswahl[1]
        alt = self.projekt.publikum[name]
        if self._zugflaeche is None:
            self._zugflaeche = alt
        ecken = publikumsbau.ziehe(self._zugflaeche, griff, weg_m)
        if np.allclose(ecken, alt.ecken_m):
            return  # noch im selben 10-cm-Schritt
        try:
            neu = replace(alt, ecken_m=ecken)
        except ValueError as fehler:  # so geht es nicht, der letzte gueltige Stand bleibt
            self.statusBar().showMessage(fehlertext(fehler))
            return
        mitte = bearbeiten.ortstext(ecken.mean(axis=0))
        groesse = _groesse(ecken, neu.flaeche_m2)
        text = (
            _t("{name}: Mitte {mitte}", name=name, mitte=mitte)
            if griff == "mitte"
            else f"{name}: {groesse}"
        )
        with self._zug(("ziehen", "flaeche", name), text, "flaeche"):
            self.projekt.publikum[name] = neu


def _groesse(ecken_m, flaeche_m2: float = 0.0) -> str:
    if r := publikumsbau.Rechteck.aus(ecken_m):
        return " × ".join(zahlentext(f"{m:.1f}") for m in (r.laenge_m, r.breite_m)) + " m"
    return f"{zahlentext(f'{flaeche_m2:.0f}')} m²"
