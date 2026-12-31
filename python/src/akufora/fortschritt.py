# SPDX-License-Identifier: GPL-3.0-or-later
"""Fortschritt langer Rechnungen, je Rechenschritt.

Die Verfahren rufen `melde`; ohne Empfaenger geschieht nichts. Es gibt einen Empfaenger je Prozess,
deshalb setzt ihn nur, wer in einem eigenen Prozess rechnet.
"""

import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from typing import TypeVar

TAKT_S = 0.1  # oefter braucht es keine Meldung

_empfaenger: Callable[[str, float | None], None] | None = None
_zuletzt: tuple[str | None, float] = (None, 0.0)
_abschnitt = ""
_schloss = threading.Lock()  # Meldungen gehen auch bei zwei Aufgaben nacheinander durchs Rohr
_faden = threading.local()  # .ebene: wozu die Meldungen dieses Threads gehoeren

A, B = TypeVar("A"), TypeVar("B")


class _Abgebrochen(BaseException):
    """Beendet eine Aufgabe, weil die andere gescheitert ist.

    Keine `Exception`, sonst hielte `gpu.verfolge` sie fuer einen Ausfall der Karte.
    """


class _Verbund:
    """Gemeinsamer Stand gleichzeitiger Aufgaben."""

    def __init__(self, schritt: str):
        self.schritt, self.gescheitert = schritt, False
        self.anteile = [0.0, 0.0]

    def nimm(self, nr: int, anteil: float | None) -> tuple[str, float]:
        if self.gescheitert:
            raise _Abgebrochen
        self.anteile[nr] = max(self.anteile[nr], anteil or 0.0)
        return self.schritt, min(self.anteile)  # die langsamere bestimmt das Ende


class _Teil:
    """Eine von zwei gleichzeitigen Aufgaben."""

    def __init__(self, verbund: _Verbund, nr: int, darueber):
        self.verbund, self.nr, self.darueber = verbund, nr, darueber

    def nimm(self, _, anteil: float | None) -> tuple[str, float]:
        return self.verbund.nimm(self.nr, anteil)


class _Spanne:
    """Meldungen von 0 bis 1 werden zu von bis bis; zurueck geht es nicht."""

    def __init__(self, von: float, bis: float, darueber):
        self.von, self.bis, self.stand, self.darueber = von, bis, von, darueber

    def nimm(self, schritt: str, anteil: float | None) -> tuple[str, float]:
        self.stand = max(self.stand, self.von + (self.bis - self.von) * (anteil or 0.0))
        return schritt, self.stand


@contextmanager
def anteilig(von: float, bis: float):
    """Was darin rechnet, ist nur der Teil von bis bis (0 bis 1) der ganzen Aufgabe.

    Mehrere Schritte nacheinander ergeben so einen durchgehenden Anteil. Beginnt ein Schritt von
    vorn oder meldet er keinen Anteil, bleibt der Stand stehen.
    """
    darueber = getattr(_faden, "ebene", None)
    _faden.ebene = _Spanne(von, bis, darueber)
    try:
        yield
    finally:
        _faden.ebene = darueber


def gleichzeitig(schritt: str, eine: Callable[[], A], andere: Callable[[], B]) -> tuple[A, B]:
    """Rueckgabe beider Aufgaben; eine rechnet hier, andere daneben in einem eigenen Thread.

    Ihre Meldungen erscheinen gemeinsam als schritt. Scheitert eine Aufgabe, endet die andere bei
    ihrer naechsten Meldung, und der Fehler geht an den Aufrufer.
    """
    verbund, darueber = _Verbund(schritt), getattr(_faden, "ebene", None)

    def rechne(nr: int, aufgabe):
        vorher = getattr(_faden, "ebene", None)
        _faden.ebene = _Teil(verbund, nr, darueber)
        try:
            ergebnis = aufgabe()
            verbund.anteile[nr] = 1.0
            return ergebnis
        except BaseException:
            verbund.gescheitert = True
            raise
        finally:
            _faden.ebene = vorher

    with ThreadPoolExecutor(1) as nebenher:
        zweite = nebenher.submit(rechne, 1, andere)
        try:
            erste = rechne(0, eine)
        except _Abgebrochen:
            zweite.result()  # wirft den eigentlichen Fehler
            raise
        return erste, zweite.result()


def zu_zweit(schritt: str, aufgaben: Sequence[Callable[[], A]]) -> list[A]:
    """Ergebnisse aller Aufgaben in ihrer Reihenfolge, je zwei rechnen gleichzeitig.

    Der gemeldete Anteil gilt fuer alle zusammen.
    """
    ergebnisse, anzahl = [], len(aufgaben)
    for i in range(0, anzahl, 2):
        with anteilig(i / anzahl, min(i + 2, anzahl) / anzahl):
            if i + 1 < anzahl:
                ergebnisse += gleichzeitig(schritt, *aufgaben[i : i + 2])
            else:
                ergebnisse.append(aufgaben[i]())
    return ergebnisse


def melder() -> Callable[[str, float | None], None]:
    """`melde` fuer die Aufgabe dieses Threads, auch wenn andere Threads sie aufrufen."""
    ebene = getattr(_faden, "ebene", None)
    return lambda schritt, anteil=None: _melde(schritt, anteil, ebene)


def empfange(empfaenger: Callable[[str, float | None], None] | None):
    """empfaenger(schritt, anteil) bekommt ab jetzt die Meldungen; None schaltet sie ab."""
    global _empfaenger, _zuletzt
    _empfaenger, _zuletzt = empfaenger, (None, 0.0)


@contextmanager
def abschnitt(name: str):
    """Stellt allen Meldungen darin name voran, etwa "Raum 2: "."""
    global _abschnitt
    vorher, _abschnitt = _abschnitt, _abschnitt + name
    try:
        yield
    finally:
        _abschnitt = vorher


def melde(schritt: str, anteil: float | None = None):
    """schritt: was gerade laeuft; anteil: 0 bis 1 davon erledigt, None, wenn unbekannt."""
    _melde(schritt, anteil, getattr(_faden, "ebene", None))


def _melde(schritt: str, anteil: float | None, ebene: _Teil | _Spanne | None):
    global _zuletzt
    while ebene is not None:
        schritt, anteil = ebene.nimm(schritt, anteil)
        ebene = ebene.darueber
    if _empfaenger is None:
        return
    schritt = _abschnitt + schritt
    with _schloss:
        jetzt = time.monotonic()
        if schritt == _zuletzt[0] and jetzt - _zuletzt[1] < TAKT_S:
            return
        _zuletzt = schritt, jetzt
        _empfaenger(schritt, anteil)
