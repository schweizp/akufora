# SPDX-License-Identifier: GPL-3.0-or-later
"""macOS-Teil von bauen.py: Akufora.app pruefen, signieren und als DMG verpacken."""

import plistlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
MACOS_MAX = (15, 0)  # hoechste Fassung, die das Programm verlangen darf; netCDF4 braucht sie
# Anfaenge erlaubter Bibliothekspfade; alles andere fehlt auf fremden Rechnern
VORHANDEN = ("@", "/System/", "/usr/lib/")
# Installationsfenster: Flaeche wie das Hintergrundbild, Mitte jedes Symbols
FENSTER = (660, 480)
TITELLEISTE = 32
LUFT = 16  # sonst zeigt der Finder Rollbalken
SYMBOLE = {"Akufora.app": (170, 165), "Applications": (490, 165), "Zuerst lesen.txt": (560, 345)}
MAGIE = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"}  # Mach-O mit 64 Bit, mehrere Architekturen


def _aus(*befehl) -> str:
    return subprocess.run(
        [str(b) for b in befehl], capture_output=True, text=True, check=True
    ).stdout


def _programmdateien(app: Path) -> list[Path]:
    ergebnis = []
    for datei in app.rglob("*"):
        if datei.is_file() and not datei.is_symlink():
            with datei.open("rb") as f:
                if f.read(4) in MAGIE:
                    ergebnis.append(datei)
    return ergebnis


def noetige_fassung(app: Path) -> str:
    """Aelteste Fassung von macOS, auf der alle Bibliotheken laufen; prueft auch deren Pfade."""
    hoechste, zu_neu, fremd = (0, 0), [], []
    for datei in _programmdateien(app):
        laden = _aus("otool", "-l", datei)
        muster = r"(?:minos|cmd LC_VERSION_MIN_MACOSX\s+cmdsize \d+\s+version) (\d+)\.(\d+)"
        for a, b in re.findall(muster, laden):
            fassung = (int(a), int(b))
            hoechste = max(hoechste, fassung)
            if fassung > MACOS_MAX:
                zu_neu.append(f"{datei.relative_to(app)}: macOS {a}.{b}")
        for pfad in re.findall(r"cmd LC_LOAD\w*_DYLIB\s+cmdsize \d+\s+name (\S+)", laden):
            if not pfad.startswith(VORHANDEN):
                fremd.append(f"{datei.relative_to(app)}: {pfad}")
    for titel, liste in (("Verlangt ein neueres macOS", zu_neu), ("Fremde Bibliothek", fremd)):
        if liste:
            raise SystemExit(f"{titel}:\n  " + "\n  ".join(sorted(set(liste))))
    return ".".join(map(str, hoechste))


def ergaenze_suchpfad(ordner: Path):
    """Laesst Bibliotheken eines Ordners einander dort finden.

    PyInstaller verweist auf den Ordner darueber. IfcOpenShell sucht seine Teile aber neben der
    Datei, aus der es geladen wurde, und muss deshalb aus seinem eigenen Ordner kommen.
    """
    dateien = _programmdateien(ordner)
    if not dateien:
        raise SystemExit(f"Keine Bibliotheken in {ordner}")
    for datei in dateien:
        if not re.search(r"\bpath @loader_path(/\.)?/? \(", _aus("otool", "-l", datei)):
            _aus("install_name_tool", "-add_rpath", "@loader_path", datei)
            _aus("codesign", "--force", "--sign", "-", datei)


def signiere(app: Path):
    """Traegt die Mindestfassung ein und signiert ohne Zertifikat (ad hoc).

    Die beigelegten Lizenzen haben die Signatur von PyInstaller ungueltig gemacht; macOS nennt das
    Programm sonst "beschaedigt". Fuer Apple Silicon ist eine Signatur in jedem Fall Pflicht.
    """
    ergaenze_suchpfad(app / "Contents/Frameworks/ifcopenshell")
    info = app / "Contents/Info.plist"
    angaben = plistlib.loads(info.read_bytes())
    angaben["LSMinimumSystemVersion"] = noetige_fassung(app)
    info.write_bytes(plistlib.dumps(angaben))
    print(f"Laeuft ab macOS {angaben['LSMinimumSystemVersion']}")
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)


def baue_dmg(app: Path, ziel: Path):
    """Abbild mit Programm, Verweis auf den Ordner Programme und Hinweis zum ersten Start.

    Beim Oeffnen zeigt es ein Bild, wohin das Programm gehoert. Geht das nicht, kommt dasselbe ohne
    Bild heraus; `pruefe_dmg` faellt dann in der CI auf.
    """
    try:
        _baue_mit_bild(app, ziel)
    except Exception as fehler:  # noqa: BLE001  dmgbuild meldet je nach Schritt Verschiedenes
        print(f"::warning::DMG ohne Hintergrundbild: {fehler!r}", flush=True)
        ziel.unlink(missing_ok=True)
        _baue_ohne_bild(app, ziel)


def _baue_mit_bild(app: Path, ziel: Path):
    import dmgbuild  # schreibt die Anordnung selbst, ohne den Finder fernzusteuern

    angaben = {
        "format": "UDZO",
        "filesystem": "HFS+",
        "files": [str(app), str(HIER / "macos/Zuerst lesen.txt")],
        "symlinks": {"Applications": "/Applications"},
        # nimmt hintergrund@2x.png fuer scharfe Bildschirme von selbst dazu
        "background": str(HIER / "macos/hintergrund.png"),
        "window_rect": ((120, 120), (FENSTER[0] + LUFT, FENSTER[1] + TITELLEISTE + LUFT)),
        "default_view": "icon-view",
        "icon_size": 112,
        "text_size": 13,
        "icon_locations": SYMBOLE,
    }
    dmgbuild.build_dmg(str(ziel), "Akufora", settings=angaben)


def pruefe_dmg(ordner: Path):
    """Ob im eingehaengten Abbild alles fuer das Installationsfenster da ist."""
    from ds_store import DSStore

    assert (ordner / "Akufora.app/Contents/MacOS/Akufora").is_file(), "Programm fehlt"
    assert (ordner / "Applications").readlink() == Path("/Applications"), "Verweis fehlt"
    assert (ordner / ".background.tiff").stat().st_size > 0, "Hintergrundbild fehlt"
    with DSStore.open(str(ordner / ".DS_Store"), "r") as anordnung:
        assert anordnung["."]["icvp"]["backgroundType"] == 2, "Hintergrundbild nicht eingetragen"
        for name, ort in SYMBOLE.items():
            assert tuple(anordnung[name]["Iloc"][:2]) == ort, f"{name} liegt falsch"
    print("Installationsfenster vollstaendig")


def _baue_ohne_bild(app: Path, ziel: Path):
    inhalt = ziel.parent / "zwischenstand" / "dmg"
    shutil.rmtree(inhalt, ignore_errors=True)
    inhalt.mkdir(parents=True)
    subprocess.run(["ditto", str(app), str(inhalt / app.name)], check=True)
    (inhalt / "Applications").symlink_to("/Applications")
    shutil.copyfile(HIER / "macos/Zuerst lesen.txt", inhalt / "Zuerst lesen.txt")
    befehl = ["hdiutil", "create", "-volname", "Akufora", "-srcfolder", str(inhalt)]
    befehl += ["-format", "UDZO", "-ov", str(ziel)]
    for versuch in range(4):  # hdiutil meldet gelegentlich "Resource busy"
        if subprocess.run(befehl, check=False).returncode == 0:
            break
        if versuch == 3:
            raise SystemExit("hdiutil konnte das DMG nicht anlegen")
        time.sleep(5)
    shutil.rmtree(inhalt)


if __name__ == "__main__":  # python installation/mac_paket.py EINGEHAENGTES_ABBILD
    pruefe_dmg(Path(sys.argv[1]))
