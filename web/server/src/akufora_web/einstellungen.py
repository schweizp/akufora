# SPDX-License-Identifier: GPL-3.0-or-later
"""Einstellungen aus Umgebungsvariablen AKUFORA_WEB_…"""

import os
from dataclasses import dataclass
from pathlib import Path

GB = 1024**3


@dataclass(frozen=True)
class Einstellungen:
    datenbank: str  # Adresse fuer SQLAlchemy
    ablage: Path  # Ordner der hochgeladenen Dateien
    adresse: str  # wie im Browser, z. B. https://akufora.example.org
    datei_max_byte: int = 1 * GB
    ablage_max_byte: int = 20 * GB  # alle Projekte zusammen
    frei_min_byte: int = 5 * GB  # so viel bleibt auf der Platte frei, auch fuer andere Dienste
    sitzung_tage: int = 14
    seiten: Path | None = None  # gebaute Browserseiten (web/seiten/dist)

    @property
    def sicher(self) -> bool:
        return self.adresse.startswith("https://")


def aus_umgebung() -> Einstellungen:
    def gb(name: str, vorgabe: float) -> int:
        return int(float(os.environ.get(f"AKUFORA_WEB_{name}", vorgabe)) * GB)

    return Einstellungen(
        datenbank=os.environ["AKUFORA_WEB_DATENBANK"],
        ablage=Path(os.environ["AKUFORA_WEB_ABLAGE"]),
        adresse=os.environ["AKUFORA_WEB_ADRESSE"].rstrip("/"),
        datei_max_byte=gb("DATEI_MAX_GB", 1),
        ablage_max_byte=gb("ABLAGE_MAX_GB", 20),
        frei_min_byte=gb("FREI_MIN_GB", 5),
        seiten=Path(s) if (s := os.environ.get("AKUFORA_WEB_SEITEN")) else None,
    )
