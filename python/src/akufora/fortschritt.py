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
_faden = threading.local()  # .teil: welche der gleichzeitigen Aufgaben hier rechnet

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

    def melde(self, nr: int, anteil: float | None) -> tuple[str, float]:
        if self.gescheitert:
            raise _Abgebrochen
        self.anteile[nr] = max(self.anteile[nr], anteil or 0.0)
        return self.schritt, min(self.anteile)  # die langsamere bestimmt das Ende


def gleichzeitig(schritt: str, eine: Callable[[], A], andere: Callable[[], B]) -> tuple[A, B]:
    """Rueckgabe beider Aufgaben; eine rechnet hier, andere daneben in einem eigenen Thread.

    Ihre Meldungen erscheinen gemeinsam als schritt. Scheitert eine Aufgabe, endet die andere bei
    ihrer naechsten Meldung, und der Fehler geht an den Aufrufer.
    """
    verbund = _Verbund(schritt)

    def rechne(nr: int, aufgabe):
        _faden.teil = verbund, nr
        try:
            ergebnis = aufgabe()
            verbund.anteile[nr] = 1.0
            return ergebnis
        except BaseException:
            verbund.gescheitert = True
            raise
        finally:
            del _faden.teil

    with ThreadPoolExecutor(1) as nebenher:
        zweite = nebenher.submit(rechne, 1, andere)
        try:
            erste = rechne(0, eine)
        except _Abgebrochen:
            zweite.result()  # wirft den eigentlichen Fehler
            raise
        return erste, zweite.result()


def zu_zweit(schritt: str, aufgaben: Sequence[Callable[[], A]]) -> list[A]:
    """Ergebnisse aller Aufgaben in ihrer Reihenfolge, je zwei rechnen gleichzeitig."""
    ergebnisse = []
    for i in range(0, len(aufgaben) - 1, 2):
        ergebnisse += gleichzeitig(schritt, *aufgaben[i : i + 2])
    if len(aufgaben) % 2:
        ergebnisse.append(aufgaben[-1]())
    return ergebnisse


def melder() -> Callable[[str, float | None], None]:
    """`melde` fuer die Aufgabe dieses Threads, auch wenn andere Threads sie aufrufen."""
    teil = getattr(_faden, "teil", None)
    return lambda schritt, anteil=None: _melde(schritt, anteil, teil)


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
    _melde(schritt, anteil, getattr(_faden, "teil", None))


def _melde(schritt: str, anteil: float | None, teil: tuple[_Verbund, int] | None):
    global _zuletzt
    if teil is not None:
        verbund, nr = teil
        schritt, anteil = verbund.melde(nr, anteil)
    if _empfaenger is None:
        return
    schritt = _abschnitt + schritt
    with _schloss:
        jetzt = time.monotonic()
        if schritt == _zuletzt[0] and jetzt - _zuletzt[1] < TAKT_S:
            return
        _zuletzt = schritt, jetzt
        _empfaenger(schritt, anteil)
