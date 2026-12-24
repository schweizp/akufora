# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeinsames Lesen von CSV-Tabellen aus Excel oder LibreOffice."""

from pathlib import Path


def lies_csv(pfad: str | Path) -> tuple[str, str]:
    """Text und Trennzeichen (Semikolon oder Komma, nach der ersten Zeile).

    UTF-8, sonst Windows-1252: So speichert Excel unter Windows, wenn man nicht "CSV UTF-8" waehlt.
    """
    daten = Path(pfad).read_bytes()
    try:
        text = daten.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = daten.decode("cp1252")
    return text, ";" if ";" in text.split("\n", 1)[0] else ","
