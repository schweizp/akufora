# SPDX-License-Identifier: GPL-3.0-or-later
"""Schnittstelle der Web-Plattform unter /api. Ohne Anmeldung ist nichts zu sehen."""

import asyncio
import hashlib
import logging
import re
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote

import segno
from fastapi import Cookie, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload, sessionmaker
from starlette.requests import ClientDisconnect

from akufora_web import ablage, anmeldung
from akufora_web.datenbank import (
    Anfrage,
    Ausleihe,
    Benutzer,
    Fassung,
    Projekt,
    Recht,
    Rolle,
    stelle_um,
    verbinde,
)
from akufora_web.einstellungen import Einstellungen, aus_umgebung

RUMPF_MAX_BYTE = 64 * 1024  # alles ausser dem Hochladen
HOCHLADEN = re.compile(r"/api/projekte/[^/]+/fassungen")
RUMPF_S = 20.0  # so lange darf eine gewoehnliche Anfrage unterwegs sein
ZUGLEICH = 10  # Anfragen in Arbeit; weniger als Verbindungen zur Datenbank (15) und Faeden (40)
STILLE_S = 60.0  # so lange darf beim Hochladen nichts ankommen
LANGSAMSTE_BYTE_S = 50_000  # im Mittel, nach einer Schonfrist von STILLE_S
PROJEKTE_MAX = 200  # eigene je Konto


def _sauber(text: str) -> str:
    """Ohne Steuerzeichen, mit denen die Datenbank oder die Anzeige nicht umgehen kann."""
    if any(not (z.isprintable() or z in "\n\r\t") for z in text):
        raise ValueError("Der Text enthält unerlaubte Zeichen.")
    return text


Sauber = AfterValidator(_sauber)
Text200 = Annotated[str, Field(min_length=1, max_length=200), Sauber]
Text5000 = Annotated[str, Field(max_length=5000), Sauber]
Text100 = Annotated[str, Field(min_length=1, max_length=100), Sauber]
Code = Annotated[str, Field(max_length=20)]
Anmeldename = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{1,63}$")]

# Der Browser laedt und startet nur, was von der Plattform selbst kommt
INHALTSREGELN = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; "
    "connect-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


class Anmeldedaten(BaseModel):
    name: Annotated[str, Field(max_length=64)]
    passwort: Annotated[str, Field(max_length=anmeldung.PASSWORT_MAX)]
    code: Code = ""


class FaktorNeu(BaseModel):
    """Vorschlag; gilt erst, wenn ein Code daraus bestaetigt ist."""

    geheimnis: str
    adresse: str  # otpauth://, zum Antippen auf dem Handy
    bild: str  # QR-Code als data:-Adresse


class FaktorEin(BaseModel):
    passwort: Annotated[str, Field(max_length=anmeldung.PASSWORT_MAX)]
    geheimnis: Annotated[str, Field(pattern=r"^[A-Z2-7]{32}$")]
    code: Code


class Bestaetigung(BaseModel):
    """Code vom Handy oder Notfallcode; kurz nach der Anmeldung mit einem Notfallcode keiner."""

    passwort: Annotated[str, Field(max_length=anmeldung.PASSWORT_MAX)]
    code: Code = ""


class Passwortwechsel(BaseModel):
    bisher: Annotated[str, Field(max_length=anmeldung.PASSWORT_MAX)]
    neu: str


class NeuerBenutzer(BaseModel):
    name: Anmeldename
    anzeigename: Text100
    passwort: str
    verwaltung: bool = False
    anlegen: bool = False


class Benutzeraenderung(BaseModel):
    anzeigename: Text100 | None = None
    passwort: str | None = None
    verwaltung: bool | None = None
    anlegen: bool | None = None
    aktiv: bool | None = None
    zweiter_faktor: Literal[False] | None = None  # einrichten kann ihn nur jeder selbst


class Projektangaben(BaseModel):
    name: Text200
    beschreibung: Text5000 = ""


class Projektaenderung(BaseModel):
    name: Text200 | None = None
    beschreibung: Text5000 | None = None


class Rechtangabe(BaseModel):
    rolle: Rolle


class Anfragetext(BaseModel):
    nachricht: Annotated[str, Field(max_length=500), Sauber] = ""


class _Aus(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Person(_Aus):
    id: int
    name: str
    anzeigename: str


class Konto(Person):
    verwaltung: bool
    anlegen: bool
    aktiv: bool
    zweiter_faktor: bool


class Selbst(Konto):
    """Das eigene Konto; wie viele Notfallcodes es hat, erfaehrt sonst niemand."""

    notfallcodes: int
    notfall: bool  # damit angemeldet: Das Handy laesst sich ohne Code entfernen


class SelbstMitCodes(BaseModel):
    """Die Codes gibt es nur dieses eine Mal zu lesen."""

    ich: Selbst
    codes: list[str]


class RechtAus(_Aus):
    benutzer: Person
    rolle: Rolle


class FassungAus(_Aus):
    id: str
    nummer: int
    hochgeladen: datetime
    # Leer fuer alle, die nur ansehen duerfen
    benutzer: Person | None
    kommentar: str
    dateiname: str
    groesse_byte: int
    sha256: str
    kennung: str
    programmversion: str
    ansicht: bool


class AusleiheAus(_Aus):
    benutzer: Person
    seit: datetime


class AnfrageAus(_Aus):
    benutzer: Person
    nachricht: str
    gestellt: datetime


class ProjektKurz(BaseModel):
    id: str
    name: str
    beschreibung: str
    rolle: Rolle
    besitzer: list[str]  # Anzeigenamen; leer fuer alle, die nur ansehen duerfen
    fassungen: int
    geaendert: datetime
    # Leer fuer alle, die nur ansehen duerfen; anfragen nur fuer alle, die bearbeiten duerfen
    kennung: str  # der neuesten Fassung
    ausleihe: AusleiheAus | None
    anfragen: list[AnfrageAus]


class ProjektAus(_Aus):
    id: str
    name: str
    beschreibung: str
    erstellt: datetime
    rolle: Rolle
    rechte: list[RechtAus]
    fassungen: list[FassungAus]
    ausleihe: AusleiheAus | None
    anfragen: list[AnfrageAus]


def erstelle_app(e: Einstellungen | None = None) -> FastAPI:
    e = e or aus_umgebung()
    e.ablage.mkdir(parents=True, exist_ok=True)
    for rest in e.ablage.glob("*.teil"):  # abgebrochene Uebertragungen vor einem Neustart
        rest.unlink()
    maschine = verbinde(e.datenbank)
    stelle_um(maschine)
    sitzungen = sessionmaker(maschine, expire_on_commit=False)
    # Je Rechner und je Konto; die zweite Grenze ist hoeher, damit Fremde niemanden aussperren
    je_rechner, je_konto = anmeldung.Bremse(20), anmeldung.Bremse(100)
    je_ich = anmeldung.Bremse(30)  # Fehlversuche Angemeldeter: Passwort wechseln, Namen raten
    # So weit kommt nur, wer das Passwort kennt. Zehn von einer Million Codes je Stunde
    je_code = anmeldung.Bremse(10, 3600)
    # Von hier hat sich das Konto schon angemeldet: Dafuer gilt die Grenze je Konto nicht, sonst
    # koennten Fremde es mit falschen Passwoertern aussperren
    vertraut: dict[tuple[str, str], None] = {}
    # Nur eine Uebertragung auf einmal: So zaehlt der Platz richtig, und der Server bleibt frei
    uebertragung = asyncio.Lock()
    # Sonst warten Faeden auf Verbindungen und deren Besitzer auf Faeden
    in_arbeit = asyncio.Semaphore(ZUGLEICH)
    cookie = "__Host-akufora" if e.sicher else "akufora"

    app = FastAPI(title="Akufora Web", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sitzungen = sitzungen

    @app.middleware("http")
    async def schutz(anfrage: Request, weiter):
        # Andere Dienste derselben Domain gelten als "same-site", daher zusaetzlich die Herkunft
        herkunft = anfrage.headers.get("origin")
        if anfrage.method not in {"GET", "HEAD"} and herkunft not in {None, e.adresse}:
            return JSONResponse({"detail": "Anfrage von fremder Seite."}, 403)
        if anfrage.method == "POST" and HOCHLADEN.fullmatch(anfrage.scope["path"]):
            antwort = await weiter(anfrage)  # hat eigene Grenzen und dauert lange
        else:
            laenge = anfrage.headers.get("content-length", "0")
            if "transfer-encoding" in anfrage.headers or not laenge.isdigit():
                return JSONResponse({"detail": "Die Länge der Anfrage fehlt."}, 411)
            if int(laenge) > RUMPF_MAX_BYTE:
                return JSONResponse({"detail": "Die Anfrage ist zu groß."}, 413)
            try:  # ganz lesen, bevor sie einen Platz belegt
                async with asyncio.timeout(RUMPF_S):
                    await anfrage.body()
            except (TimeoutError, ClientDisconnect):
                return JSONResponse({"detail": "Die Übertragung ist unvollständig."}, 408)
            async with in_arbeit:  # bis die Antwort beginnt, nicht bis sie uebertragen ist
                antwort = await weiter(anfrage)
        antwort.headers["X-Content-Type-Options"] = "nosniff"
        antwort.headers["Referrer-Policy"] = "same-origin"
        antwort.headers["X-Frame-Options"] = "DENY"
        antwort.headers["Content-Security-Policy"] = INHALTSREGELN
        fest = anfrage.url.path.startswith("/assets/") and antwort.status_code == 200
        antwort.headers["Cache-Control"] = "max-age=31536000, immutable" if fest else "no-store"
        return antwort

    def _db():
        with sitzungen() as db:
            yield db

    # "function": Verbindung vor dem Senden zurueckgeben, sonst halten langsame Empfaenger sie fest
    Db = Annotated[Session, Depends(_db, scope="function")]
    Schluessel = Annotated[str | None, Cookie(alias=cookie)]

    def _ich(db: Db, schluessel: Schluessel = None) -> Benutzer:
        benutzer = anmeldung.finde(db, schluessel) if schluessel else None
        db.commit()  # die Verbindung nicht bis zum naechsten Schritt behalten
        if benutzer is None:
            raise HTTPException(401, "Bitte anmelden.")
        return benutzer

    Ich = Annotated[Benutzer, Depends(_ich)]

    def gesperrt_lesen(db: Session, *benutzer: int) -> list[Benutzer]:
        """Neuester Stand der Konten; bis zum Speichern kann ihn niemand aendern."""
        frage = select(Benutzer).where(Benutzer.id.in_(benutzer)).order_by(Benutzer.id)
        return db.scalars(frage.with_for_update().execution_options(populate_existing=True)).all()

    def noch_verwaltung(db: Session, ich: Benutzer, *andere: int):
        """Sperrt die Konten und prueft das eigene erneut: Es kann inzwischen herabgestuft sein."""
        gesperrt_lesen(db, ich.id, *andere)
        if not ich.aktiv:
            raise HTTPException(401, "Bitte anmelden.")
        _verwalter(ich)

    def _verwalter(ich: Ich) -> Benutzer:
        if not ich.verwaltung:
            raise HTTPException(403, "Das darf nur die Verwaltung.")
        if not ich.zweiter_faktor:
            raise HTTPException(403, "Dafür zuerst den zweiten Faktor einrichten.")
        return ich

    Verwalter = Annotated[Benutzer, Depends(_verwalter)]

    def projekt_mit(db: Session, ich: Benutzer, projekt_id: str, noetig: Rolle, sperre=False):
        """Projekt und eigene Rolle. Fremde Projekte verraten nicht, dass es sie gibt."""
        # Erst sperren, dann das Recht lesen: Es kann waehrend des Wartens entzogen worden sein
        projekt = db.get(Projekt, projekt_id, with_for_update=sperre, populate_existing=sperre)
        recht = db.get(Recht, (projekt_id, ich.id), populate_existing=True)
        if projekt is None or recht is None:
            raise HTTPException(404, "Dieses Projekt gibt es nicht, oder es fehlt das Recht dazu.")
        if not recht.rolle.reicht_fuer(noetig):
            raise HTTPException(403, f"Dafür ist das Recht „{noetig.value}“ nötig.")
        return projekt, recht.rolle

    def verschluesselt(passwort: str) -> str:
        try:
            return anmeldung.verschluessle(passwort)
        except ValueError as fehler:
            raise HTTPException(422, str(fehler)) from fehler

    def pruefe_code(db: Session, benutzer: Benutzer, code: str) -> bool:
        """Fuer gesperrt gelesene Konten, sonst gaelte ein Code zweimal zugleich.

        Rueckgabe: ob es ein Notfallcode war. Beide Arten teilen sich die Bremse.
        """
        if not je_code.beginne(benutzer.name):
            raise HTTPException(429, "Zu viele falsche Codes. Bitte in einer Stunde noch einmal.")
        schritt = anmeldung.loese_ein(benutzer.totp, code, benutzer.totp_zuletzt)
        notfall = schritt is None and anmeldung.loese_notfallcode_ein(db, benutzer, code)
        if schritt is None and not notfall:
            raise HTTPException(428, "Der Code stimmt nicht oder wurde schon benutzt.")
        je_code.gelungen(benutzer.name)
        benutzer.totp_zuletzt = schritt or benutzer.totp_zuletzt
        return notfall

    def als_selbst(db: Session, ich: Benutzer, schluessel: str) -> Selbst:
        angaben = Konto.model_validate(ich).model_dump()
        return Selbst(
            **angaben,
            notfallcodes=anmeldung.zahl_notfallcodes(db, ich),
            notfall=ich.zweiter_faktor and anmeldung.ist_notfall(db, schluessel),
        )

    def bestaetige(db: Session, ich: Benutzer, daten: Bestaetigung, schluessel: str):
        """Passwort und Code noch einmal: Ein offener Browser allein genuegt nicht."""
        noch_ich(db, ich, pruefe_eigenes(ich, daten.passwort), schluessel)
        if ich.zweiter_faktor and not anmeldung.ist_notfall(db, schluessel):
            pruefe_code(db, ich, daten.code)

    def pruefe_eigenes(ich: Benutzer, passwort: str) -> str:
        """Eigenes Passwort noch einmal; gibt den geprueften Stand fuer `noch_ich` zurueck."""
        if not je_ich.beginne(ich.name):
            raise HTTPException(429, "Zu viele Versuche. Bitte in 15 Minuten noch einmal.")
        if not anmeldung.stimmt(ich.passwort, passwort):
            raise HTTPException(403, "Dein jetziges Passwort stimmt nicht.")
        je_ich.gelungen(ich.name)
        return ich.passwort

    def noch_ich(db: Session, ich: Benutzer, geprueft: str, schluessel: str):
        """Sperrt das eigene Konto. Hat die Verwaltung es inzwischen geaendert, gilt das."""
        gesperrt_lesen(db, ich.id)
        if ich.passwort != geprueft or not ich.aktiv or not anmeldung.besteht(db, schluessel):
            raise HTTPException(401, "Bitte anmelden.")

    @app.get("/api/zustand")
    def zustand(db: Db):
        db.execute(select(1))
        return {"bereit": True}

    # --- Anmeldung ---

    @app.post("/api/anmeldung")
    def melde_an(daten: Anmeldedaten, anfrage: Request, antwort: Response, db: Db) -> Selbst:
        rechner = anmeldung.anschluss(anfrage.client.host if anfrage.client else "")
        konto = daten.name.strip().lower()
        bekannt = (konto, rechner) in vertraut
        if not je_rechner.beginne(rechner) or not (bekannt or je_konto.beginne(konto)):
            raise HTTPException(429, "Zu viele Versuche. Bitte in 15 Minuten noch einmal.")
        benutzer = anmeldung.pruefe(db, konto, daten.passwort)
        if benutzer is not None:  # nicht mit einem Passwort, das gerade ersetzt worden ist
            geprueft = benutzer.passwort
            gesperrt_lesen(db, benutzer.id)
        if benutzer is None or benutzer.passwort != geprueft or not benutzer.aktiv:
            raise HTTPException(401, "Name oder Passwort stimmt nicht.")
        je_rechner.gelungen(rechner)
        if not bekannt:
            je_konto.gelungen(konto)
        notfall = False
        if benutzer.zweiter_faktor:
            if not daten.code.strip():
                raise HTTPException(428, "Bitte den Code aus der Authenticator-App eingeben.")
            notfall = pruefe_code(db, benutzer, daten.code)
        if not bekannt:
            vertraut[konto, rechner] = None
            if len(vertraut) > 10_000:
                del vertraut[next(iter(vertraut))]
        schluessel = anmeldung.beginne(db, benutzer, e.sitzung_tage, notfall)
        db.commit()
        antwort.set_cookie(
            cookie,
            schluessel,
            max_age=e.sitzung_tage * 86400,
            secure=e.sicher,
            httponly=True,
            samesite="strict",
            path="/",
        )
        return als_selbst(db, benutzer, schluessel)

    @app.delete("/api/anmeldung", status_code=204)
    def melde_ab(antwort: Response, db: Db, schluessel: Schluessel = None):
        if schluessel:
            anmeldung.beende(db, schluessel)
            db.commit()
        antwort.delete_cookie(cookie, path="/", secure=e.sicher, httponly=True, samesite="strict")

    @app.get("/api/ich")
    def wer_bin_ich(ich: Ich, db: Db, schluessel: Schluessel = None) -> Selbst:
        return als_selbst(db, ich, schluessel)

    @app.put("/api/ich/passwort", status_code=204)
    def aendere_passwort(daten: Passwortwechsel, ich: Ich, db: Db, schluessel: Schluessel = None):
        geprueft, neu = pruefe_eigenes(ich, daten.bisher), verschluesselt(daten.neu)
        noch_ich(db, ich, geprueft, schluessel)
        ich.passwort = neu
        anmeldung.beende_alle(db, ich.id, ausser=schluessel)
        db.commit()

    @app.get("/api/ich/zweiter-faktor")
    def schlage_faktor_vor(ich: Ich) -> FaktorNeu:
        geheimnis = anmeldung.neues_geheimnis()
        wo = f"Akufora ({e.adresse.split('://')[-1]})"
        adresse = f"otpauth://totp/{quote(wo)}:{ich.name}?secret={geheimnis}&issuer={quote(wo)}"
        bild = segno.make(adresse, micro=False).svg_data_uri(scale=5, border=4, light="#fff")
        return FaktorNeu(geheimnis=geheimnis, adresse=adresse, bild=bild)

    @app.put("/api/ich/zweiter-faktor")
    def richte_faktor_ein(
        daten: FaktorEin, ich: Ich, db: Db, schluessel: Schluessel = None
    ) -> SelbstMitCodes:
        noch_ich(db, ich, pruefe_eigenes(ich, daten.passwort), schluessel)
        if ich.zweiter_faktor:
            raise HTTPException(409, "Der zweite Faktor ist schon eingerichtet.")
        ich.totp, ich.totp_zuletzt = daten.geheimnis, 0
        pruefe_code(db, ich, daten.code)
        codes = anmeldung.neue_notfallcodes(db, ich)
        anmeldung.beende_alle(db, ich.id, ausser=schluessel)
        db.commit()
        return SelbstMitCodes(ich=als_selbst(db, ich, schluessel), codes=codes)

    @app.post("/api/ich/notfallcodes")
    def erneuere_notfallcodes(
        daten: Bestaetigung, ich: Ich, db: Db, schluessel: Schluessel = None
    ) -> SelbstMitCodes:
        bestaetige(db, ich, daten, schluessel)
        if not ich.zweiter_faktor:
            raise HTTPException(409, "Dafür zuerst den zweiten Faktor einrichten.")
        codes = anmeldung.neue_notfallcodes(db, ich)
        db.commit()
        return SelbstMitCodes(ich=als_selbst(db, ich, schluessel), codes=codes)

    @app.post("/api/ich/zweiter-faktor/entfernen")
    def entferne_faktor(
        daten: Bestaetigung, ich: Ich, db: Db, schluessel: Schluessel = None
    ) -> Selbst:
        bestaetige(db, ich, daten, schluessel)
        if ich.zweiter_faktor:
            anmeldung.entferne_faktor(db, ich)
            anmeldung.beende_alle(db, ich.id, ausser=schluessel)
            db.commit()
        return als_selbst(db, ich, schluessel)

    # --- Konten ---

    @app.get("/api/benutzer")
    def liste_benutzer(_: Verwalter, db: Db) -> list[Konto]:
        return db.scalars(select(Benutzer).order_by(Benutzer.name)).all()

    @app.post("/api/benutzer", status_code=201)
    def neuer_benutzer(daten: NeuerBenutzer, ich: Verwalter, db: Db) -> Konto:
        angaben = daten.model_dump() | {"passwort": verschluesselt(daten.passwort)}
        noch_verwaltung(db, ich)
        benutzer = Benutzer(**angaben)
        db.add(benutzer)
        try:
            db.commit()
        except IntegrityError as fehler:
            raise HTTPException(409, "Diesen Anmeldenamen gibt es schon.") from fehler
        return benutzer

    @app.patch("/api/benutzer/{benutzer_id}")
    def aendere_benutzer(
        benutzer_id: int, daten: Benutzeraenderung, ich: Verwalter, db: Db
    ) -> Konto:
        angaben = daten.model_dump(exclude_none=True)
        if "passwort" in angaben:
            angaben["passwort"] = verschluesselt(angaben["passwort"])
        noch_verwaltung(db, ich, benutzer_id)
        benutzer = db.get(Benutzer, benutzer_id)
        if benutzer is None:
            raise HTTPException(404, "Dieses Konto gibt es nicht.")
        # Sich selbst nicht: So bleibt immer jemand mit Verwaltung uebrig
        if benutzer.id == ich.id and (daten.verwaltung is False or daten.aktiv is False):
            raise HTTPException(409, "Das eigene Konto lässt sich nicht sperren oder herabstufen.")
        if angaben.pop("zweiter_faktor", None) is False:
            if benutzer.id == ich.id:  # sonst ginge es ohne Passwort und Code
                raise HTTPException(
                    409, "Den eigenen zweiten Faktor bitte im eigenen Konto entfernen."
                )
            anmeldung.entferne_faktor(db, benutzer)
            anmeldung.beende_alle(db, benutzer.id)
        for feld, wert in angaben.items():
            setattr(benutzer, feld, wert)
        if daten.passwort is not None or daten.aktiv is False:
            anmeldung.beende_alle(db, benutzer.id)
        db.commit()
        return benutzer

    # --- Projekte ---

    def als_fassung(fassung: Fassung, rolle: Rolle) -> FassungAus:
        aus = FassungAus.model_validate(fassung)
        if rolle == Rolle.ANSEHEN:
            leer = {"benutzer": None, "kommentar": "", "dateiname": "", "sha256": "", "kennung": ""}
            return aus.model_copy(update=leer)
        return aus

    def arbeitsstand(projekt: Projekt, rolle: Rolle) -> dict:
        sieht, darf = rolle != Rolle.ANSEHEN, rolle.reicht_fuer(Rolle.BEARBEITEN)
        return {
            "ausleihe": projekt.ausleihe if sieht else None,
            "anfragen": projekt.anfragen if darf else [],
        }

    def als_projekt(ich: Benutzer, projekt: Projekt, rolle: Rolle) -> ProjektAus:
        return ProjektAus(
            id=projekt.id,
            name=projekt.name,
            beschreibung=projekt.beschreibung,
            erstellt=projekt.erstellt,
            rolle=rolle,
            # Wer nur ansieht, etwa ein Veranstalter, erfaehrt nicht, wer daran arbeitet
            rechte=[r for r in projekt.rechte if rolle != Rolle.ANSEHEN or r.benutzer == ich],
            fassungen=[als_fassung(f, rolle) for f in projekt.fassungen],
            **arbeitsstand(projekt, rolle),
        )

    @app.get("/api/projekte")
    def liste_projekte(ich: Ich, db: Db) -> list[ProjektKurz]:
        zahl, zuletzt = func.count(Fassung.id), func.max(Fassung.hochgeladen)
        zeilen = db.execute(
            select(Projekt, Recht.rolle, zahl, zuletzt)
            .options(selectinload(Projekt.ausleihe), selectinload(Projekt.anfragen))
            .join(Recht, Recht.projekt_id == Projekt.id)
            .outerjoin(Fassung, Fassung.projekt_id == Projekt.id)
            .where(Recht.benutzer_id == ich.id)
            .group_by(Projekt.id, Recht.rolle)
        ).all()
        sichtbar = [p.id for p, r, *_ in zeilen if r != Rolle.ANSEHEN]
        kennungen: dict[str, str] = {}
        for projekt_id, kennung in db.execute(
            select(Fassung.projekt_id, Fassung.kennung)
            .where(Fassung.projekt_id.in_(sichtbar))
            .order_by(Fassung.nummer)
        ):
            kennungen[projekt_id] = kennung  # die neueste bleibt stehen
        besitzer: dict[str, list[str]] = {}
        for kennung, name in db.execute(
            select(Recht.projekt_id, Benutzer.anzeigename)
            .join(Benutzer, Benutzer.id == Recht.benutzer_id)
            .where(Recht.rolle == Rolle.BESITZEN)
            .where(Recht.projekt_id.in_(sichtbar))
            .order_by(Benutzer.anzeigename)
        ):
            besitzer.setdefault(kennung, []).append(name)
        liste = [
            ProjektKurz(
                id=p.id,
                name=p.name,
                beschreibung=p.beschreibung,
                rolle=rolle,
                besitzer=besitzer.get(p.id, []),
                fassungen=n,
                geaendert=zeit or p.erstellt,
                kennung=kennungen.get(p.id, ""),
                **arbeitsstand(p, rolle),
            )
            for p, rolle, n, zeit in zeilen
        ]
        return sorted(liste, key=lambda p: p.geaendert, reverse=True)

    @app.post("/api/projekte", status_code=201)
    def neues_projekt(daten: Projektangaben, ich: Ich, db: Db) -> ProjektAus:
        gesperrt_lesen(db, ich.id)
        if not ich.anlegen:
            raise HTTPException(403, "Dieses Konto darf keine Projekte anlegen.")
        eigene = select(func.count()).where(
            Recht.benutzer_id == ich.id, Recht.rolle == Rolle.BESITZEN
        )
        if db.scalar(eigene) >= PROJEKTE_MAX:
            raise HTTPException(409, "Mehr eigene Projekte sind je Konto nicht möglich.")
        projekt = Projekt(name=daten.name, beschreibung=daten.beschreibung)
        projekt.rechte.append(Recht(benutzer=ich, rolle=Rolle.BESITZEN))
        db.add(projekt)
        db.commit()
        return als_projekt(ich, projekt, Rolle.BESITZEN)

    @app.get("/api/projekte/{projekt_id}")
    def zeige_projekt(projekt_id: str, ich: Ich, db: Db) -> ProjektAus:
        return als_projekt(ich, *projekt_mit(db, ich, projekt_id, Rolle.ANSEHEN))

    @app.patch("/api/projekte/{projekt_id}")
    def aendere_projekt(projekt_id: str, daten: Projektaenderung, ich: Ich, db: Db) -> ProjektAus:
        projekt, rolle = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN)
        for feld, wert in daten.model_dump(exclude_none=True).items():
            setattr(projekt, feld, wert)
        db.commit()
        return als_projekt(ich, projekt, rolle)

    @app.delete("/api/projekte/{projekt_id}", status_code=204)
    def loesche_projekt(projekt_id: str, ich: Ich, db: Db):
        projekt, _ = projekt_mit(db, ich, projekt_id, Rolle.BESITZEN, sperre=True)
        db.delete(projekt)
        db.commit()
        ablage.loesche_projekt(e.ablage, projekt_id)

    @app.put("/api/projekte/{projekt_id}/rechte/{name}")
    def vergib_recht(
        projekt_id: str, name: str, daten: Rechtangabe, ich: Ich, db: Db
    ) -> list[RechtAus]:
        projekt, _ = projekt_mit(db, ich, projekt_id, Rolle.BESITZEN, sperre=True)
        if not je_ich.beginne(ich.name):
            raise HTTPException(429, "Zu viele Versuche. Bitte in 15 Minuten noch einmal.")
        benutzer = db.scalar(select(Benutzer).where(Benutzer.name == name.lower()))
        if benutzer is not None:
            je_ich.gelungen(ich.name)
        else:
            raise HTTPException(404, "Diesen Anmeldenamen gibt es nicht.")
        recht = db.get(Recht, (projekt_id, benutzer.id))
        if recht is None:
            projekt.rechte.append(Recht(benutzer=benutzer, rolle=daten.rolle))
        else:
            recht.rolle = daten.rolle
        if not daten.rolle.reicht_fuer(Rolle.BEARBEITEN):
            _vergiss(projekt, benutzer.id)
        _pruefe_besitz(projekt)
        db.commit()
        return projekt.rechte

    @app.delete("/api/projekte/{projekt_id}/rechte/{name}", status_code=204)
    def nimm_recht(projekt_id: str, name: str, ich: Ich, db: Db):
        selbst = name.lower() == ich.name  # austreten darf jeder
        noetig = Rolle.ANSEHEN if selbst else Rolle.BESITZEN
        projekt, _ = projekt_mit(db, ich, projekt_id, noetig, sperre=True)
        for recht in projekt.rechte:
            if recht.benutzer.name == name.lower():
                _vergiss(projekt, recht.benutzer_id)
        projekt.rechte = [r for r in projekt.rechte if r.benutzer.name != name.lower()]
        _pruefe_besitz(projekt)
        db.commit()

    def _pruefe_besitz(projekt: Projekt):
        if not any(r.rolle == Rolle.BESITZEN for r in projekt.rechte):
            raise HTTPException(409, "Mindestens eine Person muss das Projekt besitzen.")

    # --- Ausleihen: Immer nur eine Person arbeitet an einem Projekt ---

    def _vergiss(projekt: Projekt, benutzer_id: int):
        """Wer nicht mehr bearbeiten darf, soll das Projekt nicht weiter belegen."""
        if projekt.ausleihe and projekt.ausleihe.benutzer_id == benutzer_id:
            projekt.ausleihe = None
        projekt.anfragen = [a for a in projekt.anfragen if a.benutzer_id != benutzer_id]

    def _pruefe_frei(projekt: Projekt, ich: Benutzer):
        if projekt.ausleihe and projekt.ausleihe.benutzer_id != ich.id:
            raise HTTPException(409, "Das Projekt ist gerade bei jemand anderem in Arbeit.")

    @app.put("/api/projekte/{projekt_id}/ausleihe")
    def leihe_aus(projekt_id: str, ich: Ich, db: Db) -> ProjektAus:
        projekt, rolle = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN, sperre=True)
        _pruefe_frei(projekt, ich)
        if projekt.ausleihe is None:
            _vergiss(projekt, ich.id)  # die eigene Anfrage ist damit erledigt
            projekt.ausleihe = Ausleihe(benutzer=ich)
        try:
            db.commit()
        except IntegrityError as fehler:  # je Projekt gibt es hoechstens einen Eintrag
            raise HTTPException(
                409, "Das Projekt ist gerade bei jemand anderem in Arbeit."
            ) from fehler
        return als_projekt(ich, projekt, rolle)

    @app.delete("/api/projekte/{projekt_id}/ausleihe", status_code=204)
    def gib_zurueck(projekt_id: str, ich: Ich, db: Db):
        projekt, rolle = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN, sperre=True)
        if rolle != Rolle.BESITZEN:  # Besitzer duerfen auch eine vergessene Ausleihe beenden
            _pruefe_frei(projekt, ich)
        projekt.ausleihe = None
        db.commit()

    @app.put("/api/projekte/{projekt_id}/anfrage", status_code=204)
    def frage_an(projekt_id: str, daten: Anfragetext, ich: Ich, db: Db):
        projekt, _ = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN, sperre=True)
        if projekt.ausleihe is None or projekt.ausleihe.benutzer_id == ich.id:
            raise HTTPException(409, "Das Projekt ist frei, eine Anfrage ist nicht nötig.")
        _vergiss(projekt, ich.id)
        db.flush()
        projekt.anfragen.append(Anfrage(benutzer=ich, nachricht=daten.nachricht.strip()))
        db.commit()

    @app.delete("/api/projekte/{projekt_id}/anfrage", status_code=204)
    def nimm_anfrage_zurueck(projekt_id: str, ich: Ich, db: Db):
        projekt, _ = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN, sperre=True)
        projekt.anfragen = [a for a in projekt.anfragen if a.benutzer_id != ich.id]
        db.commit()

    # --- Fassungen ---

    def _pruefe_herkunft(projekt: Projekt, ich: Benutzer, herkunft: list[str]):
        """Lehnt eine Datei ab, in der eine neuere Fassung von jemand anderem fehlt."""
        for fassung in projekt.fassungen:  # die neueste zuerst
            # Ohne Kennung (Akufora bis 0.1.2) laesst es sich nicht pruefen
            if not fassung.kennung or fassung.kennung in herkunft:
                return
            if fassung.benutzer_id != ich.id:
                raise HTTPException(
                    409, "In dieser Datei fehlen Änderungen aus einer neueren Fassung."
                )

    def _pruefe_platz(menge: int):
        if menge > e.datei_max_byte:
            grenze = e.datei_max_byte / 1024**2
            raise HTTPException(
                413,
                f"Die Datei ist zu groß, erlaubt sind {grenze:.0f} MB. "
                "Eine Kopie ohne Ergebnisse ist meist viel kleiner.",
            )
        frei = shutil.disk_usage(e.ablage).free - menge
        belegt = ablage.belegt_byte(e.ablage) + menge
        if frei < e.frei_min_byte or belegt > e.ablage_max_byte:
            raise HTTPException(507, "Auf dem Server ist nicht genug Platz.")

    @app.get("/api/platz", status_code=204)
    def pruefe_platz(_: Ich, groesse_byte: Annotated[int, Query(ge=0)]):
        """Vor dem Hochladen, denn mittendrin abgelehnt, sieht mancher nur einen Abriss."""
        _pruefe_platz(groesse_byte)

    @app.post("/api/projekte/{projekt_id}/fassungen", status_code=201)
    async def lade_hoch(
        projekt_id: str,
        anfrage: Request,
        ich: Ich,
        db: Db,
        dateiname: Annotated[str, Query(max_length=200), Sauber],
        kommentar: Annotated[str, Query(max_length=1000), Sauber] = "",
        behalten: bool = False,
    ) -> FassungAus:
        """Der Inhalt der Anfrage ist die Projektdatei selbst.

        behalten: Das Projekt bleibt danach ausgeliehen, sonst ist es wieder frei.
        """
        # Nur diese Endungen: Sonst liesse sich ein Programm als Projekt verteilen
        if not re.fullmatch(r"(?i)[^/\\]+\.(akufora|raumakustik)", dateiname):
            raise HTTPException(422, "Das ist keine lesbare Akufora-Projektdatei.")

        def pruefe_recht():
            try:
                _pruefe_frei(projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN)[0], ich)
            finally:
                db.rollback()  # keine offene Transaktion waehrend der Uebertragung

        await run_in_threadpool(pruefe_recht)
        laenge = anfrage.headers.get("content-length", "")
        if not laenge.isdigit():
            raise HTTPException(411, "Die Länge der Datei fehlt.")
        if uebertragung.locked():
            raise HTTPException(503, "Gerade lädt jemand anderes hoch. Bitte gleich noch einmal.")
        async with uebertragung:
            await run_in_threadpool(_pruefe_platz, int(laenge))
            teil = e.ablage / f"{uuid.uuid4()}.teil"
            try:
                pruefsumme, groesse = hashlib.sha256(), 0
                with teil.open("wb") as ziel:
                    strom, beginn = anfrage.stream(), time.monotonic()
                    while True:
                        # Sonst hielte ein zugeklapptes Notebook alle anderen auf
                        async with asyncio.timeout(STILLE_S):
                            stueck = await anext(strom, None)
                        if stueck is None:
                            break
                        groesse += len(stueck)
                        # Auch wer nur ganz langsam sendet, hielte alle anderen auf
                        dauer = time.monotonic() - beginn - STILLE_S
                        if groesse < dauer * LANGSAMSTE_BYTE_S:
                            raise TimeoutError
                        if groesse > int(laenge):
                            raise HTTPException(400, "Die Übertragung ist unvollständig.")
                        pruefsumme.update(stueck)
                        await run_in_threadpool(ziel.write, stueck)
                if groesse != int(laenge):
                    raise HTTPException(400, "Die Übertragung ist unvollständig.")
                return await run_in_threadpool(
                    _lege_ab,
                    db,
                    ich.id,
                    projekt_id,
                    teil,
                    dateiname,
                    kommentar,
                    pruefsumme.hexdigest(),
                    behalten,
                )
            except (ClientDisconnect, TimeoutError) as abbruch:
                raise HTTPException(400, "Die Übertragung ist unvollständig.") from abbruch
            finally:
                teil.unlink(missing_ok=True)

    def _lege_ab(
        db: Session,
        ich_id: int,
        projekt_id: str,
        teil,
        dateiname: str,
        kommentar: str,
        summe: str,
        behalten: bool,
    ) -> FassungAus:
        try:
            version, herkunft = ablage.lies_kopf(teil)
            ansicht = ablage.lies_ansicht(teil, pruefe=True)
        except ablage.Abgelehnt as fehler:
            raise HTTPException(422, str(fehler)) from fehler
        # Noch einmal: Konto oder Recht koennen waehrend der Uebertragung gesperrt worden sein
        ich = db.get(Benutzer, ich_id, populate_existing=True)
        if not ich.aktiv:
            raise HTTPException(401, "Bitte anmelden.")
        projekt, _ = projekt_mit(db, ich, projekt_id, Rolle.BEARBEITEN, sperre=True)
        _pruefe_frei(projekt, ich)
        _pruefe_herkunft(projekt, ich, herkunft)
        fassung = Fassung(
            id=str(uuid.uuid4()),
            nummer=max((f.nummer for f in projekt.fassungen), default=0) + 1,
            benutzer=ich,
            kommentar=kommentar,
            dateiname=dateiname,
            groesse_byte=teil.stat().st_size,
            sha256=summe,
            kennung=herkunft[-1] if herkunft else "",
            programmversion=version,
            ansicht=ansicht is not None,
        )
        ziel = ablage.pfad(e.ablage, projekt.id, fassung.id)
        ziel.parent.mkdir(exist_ok=True)
        teil.replace(ziel)
        try:
            projekt.fassungen.insert(0, fassung)
            bisher = projekt.ausleihe if behalten else None
            projekt.anfragen = [a for a in projekt.anfragen if a.benutzer_id != ich.id]
            projekt.ausleihe = bisher or (Ausleihe(benutzer=ich) if behalten else None)
            db.commit()
        except BaseException:
            ziel.unlink(missing_ok=True)
            raise
        return FassungAus.model_validate(fassung)

    def _fassung(db: Session, projekt_id: str, fassung_id: str) -> Fassung:
        fassung = db.get(Fassung, fassung_id)
        if fassung is None or fassung.projekt_id != projekt_id:
            raise HTTPException(404, "Diese Fassung gibt es nicht.")
        return fassung

    @app.get("/api/projekte/{projekt_id}/fassungen/{fassung_id}/datei")
    def lade_herunter(projekt_id: str, fassung_id: str, ich: Ich, db: Db) -> FileResponse:
        projekt_mit(db, ich, projekt_id, Rolle.LESEN)
        fassung = _fassung(db, projekt_id, fassung_id)
        return FileResponse(
            ablage.pfad(e.ablage, projekt_id, fassung.id),
            media_type="application/octet-stream",
            filename=fassung.dateiname,
        )

    def _mit_ansicht(
        db: Session, ich: Benutzer, projekt_id: str, fassung_id: str, noetig=Rolle.ANSEHEN
    ) -> tuple[Path, Rolle]:
        _, rolle = projekt_mit(db, ich, projekt_id, noetig)
        fassung = _fassung(db, projekt_id, fassung_id)
        if not fassung.ansicht:
            raise HTTPException(404, "Diese Fassung hat keine 3D-Ansicht.")
        return ablage.pfad(e.ablage, projekt_id, fassung.id), rolle

    @app.get("/api/projekte/{projekt_id}/fassungen/{fassung_id}/ansicht")
    def zeige_ansicht(projekt_id: str, fassung_id: str, ich: Ich, db: Db) -> dict:
        datei, rolle = _mit_ansicht(db, ich, projekt_id, fassung_id)
        ansicht = ablage.lies_ansicht(datei)
        if not rolle.reicht_fuer(Rolle.LESEN):  # Reports nennen Materialdaten von Herstellern
            for stand in ansicht["staende"]:
                stand.pop("report", None)
        return ansicht

    @app.get("/api/projekte/{projekt_id}/fassungen/{fassung_id}/ansicht/{name}")
    def ansichtsdatei(
        projekt_id: str, fassung_id: str, name: str, ich: Ich, db: Db
    ) -> StreamingResponse:
        report = name.endswith(".pdf")
        noetig = Rolle.LESEN if report else Rolle.ANSEHEN
        datei, _ = _mit_ansicht(db, ich, projekt_id, fassung_id, noetig)
        if not ablage.ANSICHT_DATEI.fullmatch(name) or not ablage.enthaelt(datei, name):
            raise HTTPException(404, "Diese Datei gibt es nicht.")
        if report:  # nie im Fenster der Plattform oeffnen, den Inhalt hat jemand hochgeladen
            kopf = {"Content-Disposition": "attachment"}
            inhalt = ablage.stuecke(datei, name)
            return StreamingResponse(inhalt, media_type="application/pdf", headers=kopf)
        art = "image/png" if name.endswith(".png") else "model/gltf-binary"
        return StreamingResponse(ablage.stuecke(datei, name), media_type=art)

    @app.delete("/api/projekte/{projekt_id}/fassungen/{fassung_id}", status_code=204)
    def loesche_fassung(projekt_id: str, fassung_id: str, ich: Ich, db: Db):
        projekt_mit(db, ich, projekt_id, Rolle.BESITZEN)
        db.delete(_fassung(db, projekt_id, fassung_id))
        db.commit()
        ablage.pfad(e.ablage, projekt_id, fassung_id).unlink(missing_ok=True)

    if e.seiten is not None:  # zuletzt, sonst verdecken die Seiten die Schnittstelle
        app.mount("/", StaticFiles(directory=e.seiten, html=True))
    return app


def _ohne_angaben(zeile: logging.LogRecord) -> bool:
    """Dateinamen und Kommentare stehen hinter dem ? und gehoeren nicht ins Protokoll."""
    if isinstance(zeile.args, tuple):
        zeile.args = tuple(
            a.split("?", 1)[0] if isinstance(a, str) and a.startswith("/") else a
            for a in zeile.args
        )
    return True


def aus_der_umgebung() -> FastAPI:  # fuer uvicorn --factory
    logging.getLogger("uvicorn.access").addFilter(_ohne_angaben)
    return erstelle_app()
