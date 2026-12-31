# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabellen: Benutzer, Sitzungen, Projekte, Rechte und hochgeladene Fassungen."""

import enum
import uuid
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import (
    BigInteger,
    DateTime,
    Engine,
    Enum,
    ForeignKey,
    MetaData,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    create_engine,
    event,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def jetzt() -> datetime:
    return datetime.now(UTC)


def neue_kennung() -> str:
    return str(uuid.uuid4())


class Zeitpunkt(TypeDecorator):
    """Immer UTC mit Zeitzone; SQLite (Tests) merkt sich die Zeitzone nicht."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value


class Rolle(enum.StrEnum):
    ANSEHEN = "ansehen"  # nur die 3D-Ansicht, ohne Messdaten von Herstellern
    LESEN = "lesen"  # dazu Projektdatei und Report herunterladen
    BEARBEITEN = "bearbeiten"  # dazu neue Fassungen hochladen
    BESITZEN = "besitzen"  # dazu Rechte vergeben und loeschen

    def reicht_fuer(self, noetig: "Rolle") -> bool:
        stufen = list(Rolle)
        return stufen.index(self) >= stufen.index(noetig)


class Basis(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Benutzer(Basis):
    __tablename__ = "benutzer"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)  # zum Anmelden, klein geschrieben
    anzeigename: Mapped[str] = mapped_column(String(100))
    passwort: Mapped[str] = mapped_column(String(200))  # Argon2
    verwaltung: Mapped[bool] = mapped_column(default=False)  # darf Konten anlegen und sperren
    anlegen: Mapped[bool] = mapped_column(default=False, server_default=false())  # neue Projekte
    aktiv: Mapped[bool] = mapped_column(default=True)
    totp: Mapped[str | None] = mapped_column(String(32))  # Geheimnis der App, Base32
    totp_zuletzt: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    erstellt: Mapped[datetime] = mapped_column(Zeitpunkt, default=jetzt)

    @property
    def zweiter_faktor(self) -> bool:
        return self.totp is not None


class Sitzung(Basis):
    __tablename__ = "sitzung"
    schluessel: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256 des Cookies
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"), index=True)
    gueltig_bis: Mapped[datetime] = mapped_column(Zeitpunkt)
    # Mit Notfallcode angemeldet: So lange laesst sich das alte Handy ohne Code entfernen
    notfall_bis: Mapped[datetime | None] = mapped_column(Zeitpunkt)
    benutzer: Mapped[Benutzer] = relationship()


class Notfallcode(Basis):
    """Ersatz fuer das Handy; gilt einmal, danach ist der Eintrag weg."""

    __tablename__ = "notfallcode"
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"), primary_key=True)
    streuwert: Mapped[str] = mapped_column(String(64), primary_key=True)  # SHA-256


class Projekt(Basis):
    __tablename__ = "projekt"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=neue_kennung)
    name: Mapped[str] = mapped_column(String(200))
    beschreibung: Mapped[str] = mapped_column(Text, default="")
    erstellt: Mapped[datetime] = mapped_column(Zeitpunkt, default=jetzt)
    rechte: Mapped[list["Recht"]] = relationship(cascade="all, delete-orphan")
    fassungen: Mapped[list["Fassung"]] = relationship(
        cascade="all, delete-orphan", order_by="Fassung.nummer.desc()"
    )
    ausleihe: Mapped["Ausleihe | None"] = relationship(cascade="all, delete-orphan")
    anfragen: Mapped[list["Anfrage"]] = relationship(
        cascade="all, delete-orphan", order_by="Anfrage.gestellt"
    )


class Recht(Basis):
    __tablename__ = "recht"
    projekt_id: Mapped[str] = mapped_column(ForeignKey("projekt.id"), primary_key=True)
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"), primary_key=True)
    rolle: Mapped[Rolle] = mapped_column(
        Enum(Rolle, native_enum=False, length=16, values_callable=lambda e: [r.value for r in e])
    )
    benutzer: Mapped[Benutzer] = relationship()


class Ausleihe(Basis):
    """Bei wem ein Projekt in Arbeit ist; ohne Eintrag ist es frei."""

    __tablename__ = "ausleihe"
    projekt_id: Mapped[str] = mapped_column(ForeignKey("projekt.id"), primary_key=True)
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"))
    seit: Mapped[datetime] = mapped_column(Zeitpunkt, default=jetzt)
    benutzer: Mapped[Benutzer] = relationship()


class Anfrage(Basis):
    """Jemand wartet auf ein ausgeliehenes Projekt."""

    __tablename__ = "anfrage"
    projekt_id: Mapped[str] = mapped_column(ForeignKey("projekt.id"), primary_key=True)
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"), primary_key=True)
    nachricht: Mapped[str] = mapped_column(Text, default="")
    gestellt: Mapped[datetime] = mapped_column(Zeitpunkt, default=jetzt)
    benutzer: Mapped[Benutzer] = relationship()


class Fassung(Basis):
    """Eine hochgeladene Projektdatei. Fruehere Fassungen bleiben, nichts wird ueberschrieben."""

    __tablename__ = "fassung"
    __table_args__ = (UniqueConstraint("projekt_id", "nummer"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=neue_kennung)
    projekt_id: Mapped[str] = mapped_column(ForeignKey("projekt.id"))
    nummer: Mapped[int]
    benutzer_id: Mapped[int] = mapped_column(ForeignKey("benutzer.id"))
    hochgeladen: Mapped[datetime] = mapped_column(Zeitpunkt, default=jetzt)
    kommentar: Mapped[str] = mapped_column(Text, default="")
    dateiname: Mapped[str] = mapped_column(String(200))
    groesse_byte: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    kennung: Mapped[str] = mapped_column(String(36), default="", server_default="")  # der Datei
    programmversion: Mapped[str] = mapped_column(String(40), default="")
    ansicht: Mapped[bool] = mapped_column(default=False, server_default=false())  # 3D-Ansicht dabei
    benutzer: Mapped[Benutzer] = relationship()


def verbinde(adresse: str) -> Engine:
    maschine = create_engine(adresse, pool_pre_ping=True)
    if maschine.dialect.name == "sqlite":  # nur fuer Tests

        @event.listens_for(maschine, "connect")
        def _fremdschluessel(verbindung, _):
            verbindung.execute("PRAGMA foreign_keys=ON")

    return maschine


def stelle_um(maschine: Engine):
    """Bringt die Tabellen auf den Stand des Programms, auch in einer leeren Datenbank."""
    angaben = Config()
    angaben.set_main_option("script_location", str(Path(__file__).parent / "umstellungen"))
    with maschine.begin() as verbindung:
        angaben.attributes["connection"] = verbindung
        command.upgrade(angaben, "head")
