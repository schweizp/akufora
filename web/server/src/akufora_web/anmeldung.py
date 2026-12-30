# SPDX-License-Identifier: GPL-3.0-or-later
"""Passwoerter, Sitzungen und Bremse gegen Durchprobieren."""

import hashlib
import secrets
import threading
import time
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from akufora_web.datenbank import Benutzer, Sitzung, jetzt

PASSWORT_MIN = 12
PASSWORT_MAX = 200
_argon = PasswordHasher()
# Unbekannte Namen brauchen gleich lang wie falsche Passwoerter, sonst waeren Namen zu erraten
_ERSATZ = _argon.hash(secrets.token_urlsafe())


def verschluessle(passwort: str) -> str:
    if not PASSWORT_MIN <= len(passwort) <= PASSWORT_MAX:
        raise ValueError(f"Das Passwort braucht {PASSWORT_MIN} bis {PASSWORT_MAX} Zeichen.")
    return _argon.hash(passwort)


def stimmt(verschluesselt: str, passwort: str) -> bool:
    try:
        return _argon.verify(verschluesselt, passwort)
    except (VerificationError, InvalidHashError):
        return False


def pruefe(db: Session, name: str, passwort: str) -> Benutzer | None:
    benutzer = db.scalar(select(Benutzer).where(Benutzer.name == name.strip().lower()))
    gut = stimmt(benutzer.passwort if benutzer else _ERSATZ, passwort)
    return benutzer if benutzer and gut and benutzer.aktiv else None


def _streuwert(schluessel: str) -> str:
    return hashlib.sha256(schluessel.encode()).hexdigest()


def beginne(db: Session, benutzer: Benutzer, tage: int) -> str:
    """Neue Sitzung; in der Datenbank steht nur der Streuwert, nie der Schluessel selbst."""
    db.execute(delete(Sitzung).where(Sitzung.gueltig_bis < jetzt()))
    schluessel = secrets.token_urlsafe(32)
    db.add(
        Sitzung(
            schluessel=_streuwert(schluessel),
            benutzer_id=benutzer.id,
            gueltig_bis=jetzt() + timedelta(days=tage),
        )
    )
    return schluessel


def finde(db: Session, schluessel: str) -> Benutzer | None:
    sitzung = db.get(Sitzung, _streuwert(schluessel))
    if sitzung is None or sitzung.gueltig_bis < jetzt() or not sitzung.benutzer.aktiv:
        return None
    return sitzung.benutzer


def beende(db: Session, schluessel: str):
    db.execute(delete(Sitzung).where(Sitzung.schluessel == _streuwert(schluessel)))


def beende_alle(db: Session, benutzer_id: int, ausser: str = ""):
    db.execute(
        delete(Sitzung).where(
            Sitzung.benutzer_id == benutzer_id, Sitzung.schluessel != _streuwert(ausser)
        )
    )


class Bremse:
    """Hoechstens so viele Fehlversuche je Schluessel in einem Zeitraum (nur im Speicher)."""

    def __init__(self, versuche: int, zeitraum_s: float = 900.0):
        self.versuche, self.zeitraum_s = versuche, zeitraum_s
        self._fehler: dict[str, list[float]] = {}
        self._sperre = threading.Lock()

    def zu_viele(self, schluessel: str) -> bool:
        with self._sperre:
            return len(self._frische(schluessel)) >= self.versuche

    def fehlversuch(self, schluessel: str):
        with self._sperre:
            if len(self._fehler) > 10_000:
                self._fehler = {k: f for k in list(self._fehler) if (f := self._frische(k))}
            self._fehler[schluessel] = [*self._frische(schluessel), time.monotonic()]

    def _frische(self, schluessel: str) -> list[float]:
        ab = time.monotonic() - self.zeitraum_s
        return [t for t in self._fehler.get(schluessel, []) if t > ab]
