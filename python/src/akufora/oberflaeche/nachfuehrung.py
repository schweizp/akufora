# SPDX-License-Identifier: GPL-3.0-or-later
"""Direktschall laufend neu rechnen, waehrend sich die Anlage aendert, ohne Qt.

Gerechnet wird im Prozess des Fensters, in kurzen Abschnitten: Ein eigener Prozess braucht laenger
zum Starten als der Direktschall zum Rechnen.
"""

import time
from collections.abc import Mapping
from dataclasses import replace
from datetime import date

import numpy as np

from akufora.direktschall import PLAETZE_JE_BLOCK, terzpegel
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Ergebnis, Projekt, Terzpegel, _programmversion, jetzt_iso

VERFAHREN = "direktschall"


class Direktschalllauf:
    """Rechnet ein Ergebnis mit dem jetzigen Stand des Projekts, an denselben Orten wie `vorlage`.

    ValueError, wenn es die Orte nicht mehr gibt oder kein Lautsprecher aktiv ist.
    """

    def __init__(self, projekt: Projekt, name: str, vorlage: Ergebnis):
        self.projekt, self.name, self._vorlage = projekt, name, vorlage
        self._quellen = list(projekt.aktive_quellen().values())
        if vorlage.punkte:
            self._namen = tuple(projekt.punkte_m)
            punkte = list(projekt.punkte_m.values())
        else:
            self._namen = ()
            punkte = projekt._ort(vorlage.flaeche or None, vorlage.schnitt or None).punkte_m
        if not self._quellen or not len(punkte):
            raise ValueError(_t("Es gibt keine aktiven Lautsprecher oder keine Plätze."))
        self._punkte, self._luft = np.asarray(punkte, dtype=float), projekt.luft
        self._eingabe = projekt.pruefsumme(vorlage.flaeche or None, vorlage.schnitt or None)
        self._raster_m = projekt.raster_m(vorlage.flaeche, vorlage.schnitt)
        self._teile, self._fertig, self._dauer_s = [], 0, 0.0

    @property
    def platzzahl(self) -> int:
        return len(self._punkte)

    @property
    def fertig(self) -> bool:
        return self._fertig == self.platzzahl

    @property
    def je_platz_s(self) -> float:
        """Gemessene Rechenzeit je Platz; 0 vor dem ersten Abschnitt."""
        return self._dauer_s / self._fertig if self._fertig else 0.0

    def rechne(self, frist_s: float) -> bool:
        """Rechnet weiter, bis die Frist verstrichen ist; Rueckgabe: ob alles fertig ist."""
        beginn = time.perf_counter()
        while self._fertig < self.platzzahl:
            teil = self._punkte[self._fertig : self._fertig + PLAETZE_JE_BLOCK]
            self._teile.append(terzpegel(self._quellen, teil, self._luft))
            self._fertig += len(teil)
            if time.perf_counter() - beginn > frist_s:
                break
        self._dauer_s += time.perf_counter() - beginn
        return self.fertig

    def lege_ab(self):
        """Legt das fertige Ergebnis im Projekt ab, wie `Projekt.berechne`."""
        self.projekt.ergebnisse[self.name] = replace(
            self._vorlage,
            daten=Terzpegel(np.concatenate(self._teile)),
            punkte=self._namen,
            eingabe=self._eingabe,
            datum=date.today().isoformat(),
            programmversion=_programmversion(),
            rechenzeit_s=self._dauer_s,
            raster_m=self._raster_m,
            fertig_um=jetzt_iso(),
        )


def vorschau(projekt: Projekt, vorlagen: Mapping[str, Ergebnis], vielfaches: int) -> Projekt:
    """Kopie des Projekts, die nur diese Ergebnisse in einem groeberen Raster enthaelt."""
    grob = replace(projekt, ergebnisse={}, varianten=[])
    grob.schnitte, grob.publikum = dict(projekt.schnitte), dict(projekt.publikum)
    if not any(v.schnitt for v in vorlagen.values()):
        grob.raum = None  # spart die Pruefsumme ueber alle Raumflaechen
    for name, vorlage in vorlagen.items():
        _rechne_grob(grob, name, vorlage, vielfaches)
    return grob


def _rechne_grob(grob: Projekt, name: str, vorlage: Ergebnis, vielfaches: int):
    orte = grob.schnitte if vorlage.schnitt else grob.publikum
    ort = vorlage.schnitt or vorlage.flaeche
    fein = orte[ort]
    while True:
        try:
            orte[ort] = replace(fein, raster_m=fein.raster_m * vielfaches)
            grob.berechne(name, VERFAHREN, vorlage.flaeche or None, vorlage.schnitt or None)
            return
        except ValueError:  # so grob, dass keine Zellmitte mehr in der Flaeche liegt
            if vielfaches == 1:
                raise
            vielfaches //= 2


def vielfaches_fuer(platzzahl: int, je_platz_s: float, frist_s: float) -> int:
    """Um wie viel das Raster groeber sein muss, damit die Rechnung in die Frist passt."""
    erlaubt = max(frist_s / je_platz_s, 50) if je_platz_s > 0 else platzzahl
    return max(1, int(np.ceil(np.sqrt(platzzahl / erlaubt) - 1e-9)))
