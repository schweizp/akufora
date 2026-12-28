# SPDX-License-Identifier: GPL-3.0-or-later
"""Nimmt viele Lautsprecher und Materialien auf einmal in die Benutzerdatenbank auf.

Quelle ist eine ZIP-Datei, eine einzelne Datei oder ein Ordner mit Unterordnern, in dem auch
ZIP-Dateien liegen duerfen. Welche Datei was enthaelt, entscheidet der Inhalt: Lautsprecher (SOFA,
CSV, HDF5), Materialien (CSV, JSON) und Beilagen wie Listen und Hinweise duerfen gemischt sein. Eine
fehlerhafte Datei haelt die uebrigen nicht auf.
"""

import json
import shutil
import tempfile
import warnings
import zipfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from akufora import fortschritt
from akufora.benutzerdatenbank import _LESER, Benutzerdatenbank, kennung_fuer
from akufora.materialien import lade_materialien, lade_materialien_csv
from akufora.tabelle import lies_csv

GROESSTE_DATEI = 1 << 30  # Bytes je Datei; mehr hat kein Lautsprecher, wohl aber eine ZIP-Bombe
RESERVE = 500 << 20  # Bytes, die auf dem Laufwerk frei bleiben
KOPFZEILEN = 60  # so weit oben muss die Kopfzeile einer Lautsprechertabelle stehen


@dataclass
class Sammelergebnis:
    """lautsprecher, materialien: Kennungen der aufgenommenen Eintraege.

    vorhanden: schon in der Datenbank und nicht veraendert. beilagen: Dateien ohne Lautsprecher-
    oder Materialdaten. fehler: Datei -> Grund. hinweise: Datei -> Warnungen beim Lesen.
    """

    lautsprecher: list[str] = field(default_factory=list)
    materialien: list[str] = field(default_factory=list)
    vorhanden: list[str] = field(default_factory=list)
    beilagen: list[str] = field(default_factory=list)
    fehler: dict[str, str] = field(default_factory=dict)
    hinweise: dict[str, list[str]] = field(default_factory=dict)


def importiere_sammlung(
    quelle: str | Path | Sequence[str | Path],
    datenbank: Benutzerdatenbank | None = None,
    ersetzen: bool = False,
    ablage: str | Path | None = None,
) -> Sammelergebnis:
    """Uebernimmt alles aus einer ZIP-Datei, einem Ordner, einer Datei oder einer Liste davon.

    ersetzen: Vorhandene Eintraege ueberschreiben, sonst bleiben sie. Zwei verschiedene Dateien
    mit demselben Hersteller und Namen, etwa zwei Ausfuehrungen einer Box, bleiben beide; die
    zweite bekommt eine Nummer an die Kennung. ablage: Ordner, in dem der voruebergehende Ordner
    fuer entpackte Dateien entsteht, sonst der des Systems. ValueError, wenn sich die Quelle nicht
    lesen laesst.
    """
    datenbank = datenbank or Benutzerdatenbank()
    quellen = [Path(q) for q in ([quelle] if isinstance(quelle, str | Path) else quelle)]
    ergebnis = Sammelergebnis()
    originale = {k: a["originaldatei"] for k, a in datenbank.lautsprecher().items()}
    beruehrt: set[str] = set()
    with tempfile.TemporaryDirectory(
        prefix="akufora-", dir=ablage, ignore_cleanup_errors=True
    ) as entpackt:
        for name, pfad, anteil in _dateien(quellen, Path(entpackt), ergebnis):
            fortschritt.melde(PurePosixPath(name).name, anteil)
            try:
                with warnings.catch_warnings(record=True) as hinweise:
                    warnings.simplefilter("always")
                    _nimm_auf(name, pfad, datenbank, ersetzen, originale, beruehrt, ergebnis)
            except OSError as fehler:
                if _voll(datenbank.ordner):
                    raise ValueError(
                        "Der Speicherplatz für die Datenbank ist fast aufgebraucht. Schon "
                        "aufgenommene Einträge bleiben erhalten."
                    ) from fehler
                ergebnis.fehler[name] = _grund(fehler)
            except Exception as fehler:  # fremde Dateien koennen auf jede Art kaputt sein
                ergebnis.fehler[name] = _grund(fehler)
            else:
                if hinweise:
                    texte = dict.fromkeys(str(h.message) for h in hinweise)
                    ergebnis.hinweise[name] = list(texte)
    return ergebnis


def _grund(fehler: Exception) -> str:
    return str(fehler) or type(fehler).__name__


def _nimm_auf(name, pfad, datenbank, ersetzen, originale, beruehrt, ergebnis):
    leser = _leser(pfad)
    if leser is None:
        ergebnis.beilagen.append(name)
        return
    if leser in (lade_materialien, lade_materialien_csv):
        neu, vorhanden = datenbank.ergaenze_materialien(leser(pfad), pfad.name, ersetzen)
        ergebnis.materialien += neu
        ergebnis.vorhanden += vorhanden
        return
    if _voll(datenbank.ordner):
        raise OSError("Speicherplatz")
    box = leser(pfad)
    if not box.hersteller:
        warnings.warn("Kein Hersteller angegeben", stacklevel=2)
    stamm, nr = kennung_fuer(box), 1
    kennung = stamm
    # Dieselbe Box erkennt man an der Datei, aus der sie stammt
    while kennung in originale and originale[kennung].casefold() != box.originaldatei.casefold():
        nr += 1
        kennung = f"{stamm}-{nr}"
    if kennung in originale and (not ersetzen or kennung in beruehrt):
        ergebnis.vorhanden.append(kennung)
        return
    datenbank.nimm_lautsprecher(box, kennung, ersetzen=True)
    originale[kennung] = box.originaldatei
    beruehrt.add(kennung)
    ergebnis.lautsprecher.append(kennung)


def _voll(ordner: Path) -> bool:
    while not ordner.exists():
        ordner = ordner.parent
    return shutil.disk_usage(ordner).free < RESERVE


def _leser(pfad: Path) -> Callable | None:
    """Womit sich eine Datei lesen laesst; None bei Beilagen."""
    endung = pfad.suffix.lower()
    if endung == ".json":
        try:
            daten = json.loads(pfad.read_text(encoding="utf-8"))
        except UnicodeDecodeError as fehler:
            raise ValueError("Die Datei ist nicht in UTF-8 gespeichert") from fehler
        except ValueError as fehler:
            raise ValueError("Die Datei ist kein gültiges JSON") from fehler
        return lade_materialien if isinstance(daten, dict) and "materialien" in daten else None
    if endung == ".zip":  # lesbare sind hier schon ausgepackt
        raise ValueError("Das ist keine lesbare ZIP-Datei")
    if endung != ".csv":
        return _LESER.get(endung)
    text, trenner = lies_csv(pfad)
    anfaenge = [z.split(trenner) for z in text[:20_000].splitlines()[:KOPFZEILEN] if z.strip()]
    erste = {z[0].strip().strip('"').lower() for z in anfaenge}
    if erste & {"azimut", "meridian_deg"}:
        return _LESER[".csv"]
    kopf = {z.strip().strip('"').lower() for z in anfaenge[0]} if anfaenge else set()
    return lade_materialien_csv if {"kennung", "name"} <= kopf else None


def _dateien(
    quellen: list[Path], ablage: Path, ergebnis: Sammelergebnis
) -> Iterator[tuple[str, Path, float]]:
    """Name in der Quelle, lesbare Datei und Anteil der davor erledigten Bytes."""
    pfade: dict[str, Path] = {}
    for quelle in quellen:
        if quelle.is_dir():
            vorne = f"{quelle.name}/" if len(quellen) > 1 else ""
            pfade |= {f"{vorne}{p.relative_to(quelle).as_posix()}": p
                      for p in sorted(quelle.rglob("*")) if p.is_file()}  # fmt: skip
        elif not quelle.is_file():
            raise ValueError(f"{quelle} gibt es nicht")
        elif quelle.suffix.lower() == ".zip" and not zipfile.is_zipfile(quelle):
            raise ValueError(f"{quelle.name} ist keine lesbare ZIP-Datei")
        else:
            pfade[quelle.name] = quelle
    pfade = {n: p for n, p in pfade.items() if not _verborgen(n)}
    gesamt, fertig = sum(p.stat().st_size for p in pfade.values()) or 1, 0
    for name, pfad in pfade.items():
        groesse = pfad.stat().st_size
        if zipfile.is_zipfile(pfad):
            for innen, datei, anteil in _aus_zip(pfad, ablage, ergebnis):
                innen = innen if len(pfade) == 1 else f"{name}/{innen}"
                yield innen, datei, (fertig + anteil * groesse) / gesamt
        else:
            yield name, pfad, fertig / gesamt
        fertig += groesse


def _aus_zip(
    quelle: Path, ablage: Path, ergebnis: Sammelergebnis
) -> Iterator[tuple[str, Path, float]]:
    """Entpackt immer nur eine Datei, unter eigenem Namen: Pfade aus dem Archiv gelten nie."""
    with zipfile.ZipFile(quelle) as archiv:
        teile = [i for i in archiv.infolist() if not i.is_dir() and not _verborgen(i.filename)]
        gesamt, fertig = sum(i.file_size for i in teile) or 1, 0
        for teil in teile:
            name, anteil = teil.filename, fertig / gesamt
            fertig += teil.file_size
            if PurePosixPath(name).suffix.lower() not in {*_LESER, ".json"}:
                ergebnis.beilagen.append(name)
                continue
            ziel = ablage / _dateiname(name)
            try:
                _entpacke(archiv, teil, ziel)
            except Exception as fehler:  # beschaedigt, zu gross oder unbekannt gepackt
                ergebnis.fehler[name] = (
                    "Die Datei ist mit einem Passwort geschützt"
                    if teil.flag_bits & 1
                    else f"Die Datei lässt sich nicht entpacken: {_grund(fehler)}"
                )
            else:
                yield name, ziel, anteil
            with suppress(OSError):
                ziel.unlink(missing_ok=True)


def _entpacke(archiv: zipfile.ZipFile, teil: zipfile.ZipInfo, ziel: Path):
    # Die Angabe im Archiv kann falsch sein, deshalb zaehlt, was wirklich herauskommt
    zu_gross = ValueError(f"Die Datei ist größer als {GROESSTE_DATEI >> 20} MB")
    if teil.file_size > GROESSTE_DATEI:
        raise zu_gross
    laenge = 0
    with archiv.open(teil) as ein, open(ziel, "wb") as aus:
        while block := ein.read(1 << 20):
            laenge += len(block)
            if laenge > GROESSTE_DATEI:
                raise zu_gross
            aus.write(block)


def _dateiname(name: str) -> str:
    """Letzter Teil des Namens ohne verbotene Zeichen; er bleibt als Herkunft stehen."""
    kurz = name.replace("\\", "/").rsplit("/", 1)[-1]
    kurz = "".join("_" if z in '<>:"|?*' or ord(z) < 32 else z for z in kurz)
    endung = PurePosixPath(kurz).suffix
    return f"{kurz[: len(kurz) - len(endung)][:150].strip(' .') or 'datei'}{endung}"


def _verborgen(name: str) -> bool:
    """Beiwerk von macOS und versteckte Dateien."""
    teile = PurePosixPath(name).parts
    return "__MACOSX" in teile or any(t.startswith(".") and t != ".." for t in teile)
