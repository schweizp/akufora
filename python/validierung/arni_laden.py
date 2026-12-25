# SPDX-License-Identifier: GPL-3.0-or-later
"""Auswahl aus dem Arni-Datensatz laden: rund 90 MB statt 51 GB.

Aufruf: RAUMAKUSTIK_DATEN=<Ordner> python validierung/arni_laden.py (rund 5 Minuten)

Quelle: Prawda, Schlecht, Vaelimaeki, "Dataset of impulse responses from variable acoustics room
Arni at Aalto Acoustic Labs", https://zenodo.org/records/6985104, CC BY 4.0. Ziel ist der Ordner
referenzdaten/arni. Aus den Archiven werden nur die gewaehlten Dateien abgerufen, vorhandene nicht
noch einmal.
"""

import csv
import io
import os
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ADRESSE = "https://zenodo.org/records/6985104/files/{}?download=1"
ARCHIVE = ((0, 5), (6, 15), (16, 25), (26, 35), (36, 45), (46, 55))  # Zahl geschlossener Elemente
BEILAGEN = ("combinations_setup.csv", "Arni_panels_numbers.pdf", "Arni_layout.jpg")
PAUSE_S = 1.0  # zwischen zwei Abrufen, sonst sperrt Zenodo voruebergehend (Fehler 429)
ELEMENTE = 55
MIKROFONE = range(1, 6)
GRUPPEN = range(32)  # Zustaende, in denen fast nur ganze Waende oder die Decke umgeschaltet sind
GEMISCHT = (
    5,
    10,
    15,
    20,
    25,
    30,
    35,
    40,
    45,
    50,
)  # dazu je ein Zustand mit so vielen geschlossenen


def ordner() -> Path | None:
    wurzel = os.environ.get("RAUMAKUSTIK_DATEN")
    return Path(wurzel, "referenzdaten", "arni") if wurzel else None


def zustaende(pfad: Path) -> dict[int, tuple[bool, ...]]:
    """Je Zustand, ob die Elemente 1 bis 55 offen (schluckend) sind."""
    with open(pfad / "combinations_setup.csv", encoding="utf-8-sig", newline="") as datei:
        zeilen = [z for z in csv.reader(datei, delimiter=";") if len(z) == ELEMENTE + 1]
    return {
        int(z[0]): tuple(float(x) == 1 for x in z[1:]) for z in zeilen if z[0].strip().isdigit()
    }


def auswahl(alle: dict[int, tuple[bool, ...]]) -> list[int]:
    gemischt = [
        next(k for k, offen in alle.items() if k not in GRUPPEN and ELEMENTE - sum(offen) == n)
        for n in GEMISCHT
    ]
    return [*GRUPPEN, *gemischt]


def dateiname(zustand: int, offen: tuple[bool, ...], mikrofon: int, durchlauf: int = 1) -> str:
    zu = ELEMENTE - sum(offen)
    return f"IR_numClosed_{zu}_numComb_{zustand}_mic_{mikrofon}_sweep_{durchlauf}.wav"


class _Fern(io.RawIOBase):
    """Datei im Netz, von der nur die gelesenen Teile abgerufen werden."""

    def __init__(self, adresse: str):
        self.adresse, self.stelle = adresse, 0
        self.laenge = int(self._hole(0, 0)[1].split("/")[1])

    def _hole(self, von: int, bis: int) -> tuple[bytes, str]:
        anfrage = urllib.request.Request(self.adresse, headers={"Range": f"bytes={von}-{bis}"})
        time.sleep(PAUSE_S)
        for versuch in range(4):
            try:
                with urllib.request.urlopen(anfrage, timeout=60) as antwort:
                    if antwort.status != 206:
                        raise RuntimeError("Der Server liefert keine Teile von Dateien")
                    return antwort.read(), antwort.headers["Content-Range"]
            except OSError as fehler:
                if versuch == 3:
                    raise
                warten = getattr(fehler, "headers", None) and fehler.headers.get("Retry-After")
                time.sleep(int(warten) if warten and warten.isdigit() else 20 * 2**versuch)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.stelle

    def seek(self, versatz, bezug=0):
        self.stelle = {0: 0, 1: self.stelle, 2: self.laenge}[bezug] + versatz
        return self.stelle

    def readinto(self, puffer):
        if self.stelle >= self.laenge:
            return 0
        daten, _ = self._hole(self.stelle, min(self.stelle + len(puffer), self.laenge) - 1)
        puffer[: len(daten)] = daten
        self.stelle += len(daten)
        return len(daten)


def _lade_archiv(ziel: Path, unten: int, oben: int, gesucht: list[str]) -> list[str]:
    """Laedt je Aufnahme den ersten vorhandenen Durchlauf; gibt die fehlenden zurueck."""
    if not gesucht:
        return []
    name = f"IR_Arni_upload_numClosed_{unten}-{oben}.zip"
    fehlt = []
    with zipfile.ZipFile(io.BufferedReader(_Fern(ADRESSE.format(name)), 1 << 19)) as archiv:
        inhalt = {Path(i.filename).name: i for i in archiv.infolist()}
        for erster in gesucht:
            stamm = erster.removesuffix("1.wav")
            passend = next(
                (f"{stamm}{n}.wav" for n in range(1, 6) if f"{stamm}{n}.wav" in inhalt), ""
            )
            if not passend:
                fehlt.append(erster)
                continue
            # Unter dem Namen des ersten Durchlaufs, auch wenn der Datensatz ihn verworfen hat
            (ziel / f"{erster}.teil").write_bytes(archiv.read(inhalt[passend]))
            (ziel / f"{erster}.teil").replace(ziel / erster)
    return fehlt


def main():
    ziel = ordner()
    if ziel is None:
        sys.exit("Umgebungsvariable RAUMAKUSTIK_DATEN fehlt")
    ziel.mkdir(parents=True, exist_ok=True)
    for name in BEILAGEN:
        if not (ziel / name).exists():
            with urllib.request.urlopen(ADRESSE.format(name), timeout=60) as antwort:
                (ziel / name).write_bytes(antwort.read())
    alle = zustaende(ziel)
    offen = []
    for unten, oben in ARCHIVE:
        namen = [
            dateiname(k, alle[k], m)
            for k in auswahl(alle)
            if unten <= ELEMENTE - sum(alle[k]) <= oben
            for m in MIKROFONE
        ]
        offen.append((ziel, unten, oben, [n for n in namen if not (ziel / n).exists()]))
    fehlt = [name for teil in offen for name in _lade_archiv(*teil)]
    print(f"{len(list(ziel.glob('IR_*.wav')))} Impulsantworten in {ziel}")
    if fehlt:
        print("Nicht im Datensatz: " + ", ".join(fehlt))


if __name__ == "__main__":
    main()
