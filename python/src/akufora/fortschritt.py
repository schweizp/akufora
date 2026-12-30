# SPDX-License-Identifier: GPL-3.0-or-later
"""Fortschritt langer Rechnungen, je Rechenschritt.

Die Verfahren rufen `melde`; ohne Empfaenger geschieht nichts. Es gibt einen Empfaenger je Prozess,
deshalb setzt ihn nur, wer in einem eigenen Prozess rechnet.
"""

import time
from collections.abc import Callable
from contextlib import contextmanager

TAKT_S = 0.1  # oefter braucht es keine Meldung

_empfaenger: Callable[[str, float | None], None] | None = None
_zuletzt: tuple[str | None, float] = (None, 0.0)
_abschnitt = ""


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
    global _zuletzt
    if _empfaenger is None:
        return
    schritt = _abschnitt + schritt
    jetzt = time.monotonic()
    if schritt == _zuletzt[0] and jetzt - _zuletzt[1] < TAKT_S:
        return
    _zuletzt = schritt, jetzt
    _empfaenger(schritt, anteil)
