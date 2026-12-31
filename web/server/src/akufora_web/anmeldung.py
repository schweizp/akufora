# SPDX-License-Identifier: GPL-3.0-or-later
"""Passwoerter, Sitzungen und Bremse gegen Durchprobieren."""

import base64
import hashlib
import hmac
import ipaddress
import secrets
import threading
import time
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from akufora_web.datenbank import Benutzer, Notfallcode, Sitzung, jetzt

PASSWORT_MIN = 12
PASSWORT_MAX = 200
_argon = PasswordHasher()
# Jede Pruefung belegt 64 MB. Ohne Grenze legten viele Anmeldungen zugleich den Server lahm
_plaetze = threading.BoundedSemaphore(2)
# Unbekannte Namen brauchen gleich lang wie falsche Passwoerter, sonst waeren Namen zu erraten
_ERSATZ = _argon.hash(secrets.token_urlsafe())


def verschluessle(passwort: str) -> str:
    if not PASSWORT_MIN <= len(passwort) <= PASSWORT_MAX:
        raise ValueError(f"Das Passwort braucht {PASSWORT_MIN} bis {PASSWORT_MAX} Zeichen.")
    with _plaetze:
        return _argon.hash(passwort)


def stimmt(verschluesselt: str, passwort: str) -> bool:
    try:
        with _plaetze:
            return _argon.verify(verschluesselt, passwort)
    except (VerificationError, InvalidHashError):
        return False


def pruefe(db: Session, name: str, passwort: str) -> Benutzer | None:
    benutzer = db.scalar(select(Benutzer).where(Benutzer.name == name.strip().lower()))
    gut = stimmt(benutzer.passwort if benutzer else _ERSATZ, passwort)
    return benutzer if benutzer and gut and benutzer.aktiv else None


def _streuwert(schluessel: str) -> str:
    return hashlib.sha256(schluessel.encode()).hexdigest()


def beginne(db: Session, benutzer: Benutzer, tage: int, notfall: bool = False) -> str:
    """Neue Sitzung; in der Datenbank steht nur der Streuwert, nie der Schluessel selbst.

    notfall: mit einem Notfallcode statt mit dem Handy angemeldet.
    """
    db.execute(delete(Sitzung).where(Sitzung.gueltig_bis < jetzt()))
    schluessel = secrets.token_urlsafe(32)
    db.add(
        Sitzung(
            schluessel=_streuwert(schluessel),
            benutzer_id=benutzer.id,
            gueltig_bis=jetzt() + timedelta(days=tage),
            notfall_bis=jetzt() + timedelta(seconds=NOTFALL_S) if notfall else None,
        )
    )
    return schluessel


def besteht(db: Session, schluessel: str) -> bool:
    return (
        db.scalar(select(Sitzung.gueltig_bis).where(Sitzung.schluessel == _streuwert(schluessel)))
        is not None
    )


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


def anschluss(adresse: str) -> str:
    """Bei IPv6 das Netz /64: So viele Adressen hat ein einzelner Anschluss."""
    try:
        ip = ipaddress.ip_address(adresse)
    except ValueError:
        return adresse
    if ip.version == 4:
        return str(ip)
    return str(ip.ipv4_mapped or ipaddress.ip_network((ip, 64), strict=False))


CODE_S = 30  # so lange gilt ein Einmalcode, wie in allen gaengigen Apps


def neues_geheimnis() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def einmalcode(geheimnis: str, schritt: int) -> str:
    """Sechsstelliger Code nach RFC 6238 (TOTP mit SHA-1, das verstehen alle Apps)."""
    wert = hmac.digest(base64.b32decode(geheimnis), schritt.to_bytes(8), "sha1")
    ab = wert[-1] & 15
    return f"{(int.from_bytes(wert[ab : ab + 4]) & 0x7FFFFFFF) % 1_000_000:06}"


def loese_ein(geheimnis: str, code: str, zuletzt: int = 0) -> int | None:
    """Zeitschritt des Codes, None wenn er nicht stimmt. Jeder gilt nur einmal.

    zuletzt: Zeitschritt des letzten benutzten Codes. Die Uhren duerfen 30 s auseinander sein.
    """
    code = "".join(code.split()).encode()
    jetziger = int(time.time()) // CODE_S
    for schritt in (jetziger - 1, jetziger, jetziger + 1):
        passt = hmac.compare_digest(einmalcode(geheimnis, schritt).encode(), code)
        if passt and schritt > zuletzt:
            return schritt
    return None


NOTFALLCODES = 10
NOTFALL_S = 3600.0
# Ohne 0, 1, 8 und 9; Base32 wie die Geheimnisse der App
_ZEICHEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
_VERTIPPT = str.maketrans("018", "OIB")


def neue_notfallcodes(db: Session, benutzer: Benutzer) -> list[str]:
    """Zehn neue, etwa ABCD-EFGH-IJKL; die alten gelten nicht mehr.

    Mit 60 bit Zufall sind sie auch aus der Datenbank nicht zu erraten, SHA-256 genuegt.
    """
    codes = ["".join(secrets.choice(_ZEICHEN) for _ in range(12)) for _ in range(NOTFALLCODES)]
    db.execute(delete(Notfallcode).where(Notfallcode.benutzer_id == benutzer.id))
    db.add_all(Notfallcode(benutzer_id=benutzer.id, streuwert=_streuwert(c)) for c in codes)
    return ["-".join((c[:4], c[4:8], c[8:])) for c in codes]


def loese_notfallcode_ein(db: Session, benutzer: Benutzer, code: str) -> bool:
    """Ob er stimmt; danach gilt er nicht mehr. Schreibweise und Striche sind egal."""
    code = "".join(z for z in code.upper() if z.isalnum()).translate(_VERTIPPT)
    treffer = db.execute(
        delete(Notfallcode).where(
            Notfallcode.benutzer_id == benutzer.id, Notfallcode.streuwert == _streuwert(code)
        )
    )
    return treffer.rowcount == 1


def zahl_notfallcodes(db: Session, benutzer: Benutzer) -> int:
    return db.scalar(select(func.count()).where(Notfallcode.benutzer_id == benutzer.id))


def ist_notfall(db: Session, schluessel: str) -> bool:
    """Ob diese Sitzung vor kurzem mit einem Notfallcode begonnen hat."""
    bis = db.scalar(select(Sitzung.notfall_bis).where(Sitzung.schluessel == _streuwert(schluessel)))
    return bis is not None and bis > jetzt()


def entferne_faktor(db: Session, benutzer: Benutzer):
    benutzer.totp = None
    db.execute(delete(Notfallcode).where(Notfallcode.benutzer_id == benutzer.id))


class Bremse:
    """Hoechstens so viele Fehlversuche je Schluessel in einem Zeitraum (nur im Speicher).

    Ein Versuch zaehlt ab seinem Beginn, sonst kaemen viele zugleich an der Grenze vorbei.
    """

    def __init__(self, versuche: int, zeitraum_s: float = 900.0):
        self.versuche, self.zeitraum_s = versuche, zeitraum_s
        self._fehler: dict[str, list[float]] = {}
        self._sperre = threading.Lock()

    def beginne(self, schluessel: str) -> bool:
        """False, wenn es schon zu viele waren; sonst nach dem Gelingen `gelungen` aufrufen."""
        with self._sperre:
            if len(self._frische(schluessel)) >= self.versuche:
                return False
            if len(self._fehler) > 10_000:
                self._fehler = {k: f for k in list(self._fehler) if (f := self._frische(k))}
            self._fehler[schluessel] = [*self._frische(schluessel), time.monotonic()]
            return True

    def gelungen(self, schluessel: str):
        with self._sperre:
            self._fehler[schluessel] = self._frische(schluessel)[:-1]

    def _frische(self, schluessel: str) -> list[float]:
        ab = time.monotonic() - self.zeitraum_s
        return [t for t in self._fehler.get(schluessel, []) if t > ab]
