# SPDX-License-Identifier: GPL-3.0-or-later
"""Konten auf dem Server anlegen: `akufora-web konto philemon --verwaltung`."""

import argparse
import getpass
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from akufora_web import anmeldung
from akufora_web.datenbank import Benutzer, stelle_um, verbinde
from akufora_web.einstellungen import aus_umgebung


def konto(db: Session, name: str, anzeigename: str | None, verwaltung: bool, passwort: str) -> str:
    """Legt ein Konto an oder setzt sein Passwort neu; sagt, was geschehen ist."""
    name = name.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,63}", name):
        raise ValueError("Der Name braucht 2 bis 64 Zeichen: Buchstaben a-z, Ziffern, Punkt, _ -")
    verschluesselt = anmeldung.verschluessle(passwort)
    benutzer = db.scalar(select(Benutzer).where(Benutzer.name == name).with_for_update())
    neu = benutzer is None
    if neu:
        benutzer = Benutzer(name=name, anzeigename=anzeigename or name, verwaltung=False)
        db.add(benutzer)
    elif anzeigename:
        benutzer.anzeigename = anzeigename
    benutzer.passwort, benutzer.aktiv = verschluesselt, True
    benutzer.verwaltung = benutzer.verwaltung or verwaltung
    db.flush()
    anmeldung.beende_alle(db, benutzer.id)
    db.commit()
    return f"Konto {name} angelegt" if neu else f"Neues Passwort für {name} gesetzt"


def main():
    p = argparse.ArgumentParser(prog="akufora-web", description="Verwaltung der Web-Plattform")
    befehl = p.add_subparsers(dest="befehl", required=True)
    k = befehl.add_parser("konto", help="Konto anlegen oder Passwort neu setzen")
    k.add_argument("name")
    k.add_argument("--anzeigename")
    k.add_argument("--verwaltung", action="store_true", help="darf Konten anlegen und sperren")
    a = p.parse_args()
    passwort = getpass.getpass("Passwort (mindestens 12 Zeichen): ")
    if passwort != getpass.getpass("Noch einmal: "):
        p.error("Die Passwörter sind verschieden")
    maschine = verbinde(aus_umgebung().datenbank)
    stelle_um(maschine)
    with Session(maschine) as db:
        try:
            print(konto(db, a.name, a.anzeigename, a.verwaltung, passwort))
        except ValueError as fehler:
            p.error(str(fehler))


if __name__ == "__main__":
    main()
