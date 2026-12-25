# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechnet im eigenen Prozess: Das Fenster bleibt bedienbar, Abbrechen wirkt sofort."""

import multiprocessing
from dataclasses import replace

import numpy as np

from raumakustik.projekt import Ergebnis, Projekt
from raumakustik.texte import zahlentext

RADIUS_M, KLEINSTER_RADIUS_M = 1.0, 0.2  # Empfangskugeln beim Ray Tracing
ENDE_S = 5.0  # so lange darf der Prozess nach seinem Ergebnis noch aufraeumen


def empfangsradius_m(projekt: Projekt, flaeche: str | None = None, schnitt: str | None = None):
    """Radius, mit dem keine Empfangskugel eine Raumflaeche schneidet, hoechstens 1 m.

    ValueError, wenn ein Platz naeher als 0,2 m an einer Flaeche liegt.
    """
    if projekt.raum is None:
        raise ValueError("Diese Rechnung braucht einen Raum.")
    if flaeche or schnitt:
        punkte = projekt._ort(flaeche, schnitt).punkte_m
    else:
        punkte = np.array(list(projekt.punkte_m.values()), dtype=float)
    abstand = min(f.entfernung_m(punkte).min() for f in projekt.raum.flaechen)
    if abstand < KLEINSTER_RADIUS_M:
        text = zahlentext(f"{abstand:.2f}")
        raise ValueError(
            f"Ein Hörplatz liegt nur {text} m von einer Wand, dem Boden oder einem Einbau "
            "entfernt. Für dieses Verfahren braucht es mindestens 0,2 m."
        )
    return min(RADIUS_M, 0.99 * float(abstand))


def _rechne(rohr, projekt: Projekt, name: str, angaben: dict):
    try:
        rohr.send(("fertig", projekt.berechne(name, **angaben)))
    except MemoryError:
        rohr.send(("fehler", "Der Arbeitsspeicher reicht für diese Rechnung nicht aus."))
    except Exception as fehler:
        rohr.send(("fehler", str(fehler) or type(fehler).__name__))


class Rechnung:
    """Laufende Rechnung `Projekt.berechne(name, **angaben)`.

    Es gilt der Stand des Projekts beim Start. Aendert es sich danach, ist das Ergebnis veraltet.
    """

    def __init__(self, projekt: Projekt, name: str, **angaben):
        self.projekt, self.name = projekt, name
        # Schon hier: Nach dem Kopieren ergaeben Boxdaten eine andere Pruefsumme
        self._eingabe = projekt.pruefsumme(angaben.get("flaeche"), angaben.get("schnitt"))
        umgebung = multiprocessing.get_context("spawn")  # auf allen Systemen gleich
        self._rohr, anderes = umgebung.Pipe(duplex=False)
        self._prozess = umgebung.Process(
            target=_rechne, args=(anderes, replace(projekt, ergebnisse={}), name, angaben),
            daemon=True,
        )  # fmt: skip
        self._prozess.start()
        anderes.close()

    def abfrage(self) -> Ergebnis | None:
        """None, solange gerechnet wird; legt sonst das Ergebnis im Projekt ab.

        Scheitert die Rechnung, folgt ein RuntimeError mit dem Grund.
        """
        lebt = self._prozess.is_alive()  # vor dem Blick ins Rohr, sonst ginge ein Ergebnis verloren
        try:
            if self._rohr.poll():
                art, inhalt = self._rohr.recv()
            elif lebt:
                return None
            else:
                raise EOFError
        except (EOFError, OSError):
            self._prozess.join(ENDE_S)
            code = self._prozess.exitcode
            self._rohr.close()
            raise RuntimeError(f"Die Rechnung ist abgestürzt (Code {code}).") from None
        self._prozess.join(ENDE_S)
        self._rohr.close()
        if art == "fehler":
            raise RuntimeError(inhalt)
        self.projekt.ergebnisse[self.name] = replace(inhalt, eingabe=self._eingabe)
        return self.projekt.ergebnisse[self.name]

    def brich_ab(self):
        self._prozess.terminate()
        self._prozess.join(ENDE_S)
        self._rohr.close()
