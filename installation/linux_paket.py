# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux-Teil von bauen.py: Startmenue, Lizenzen der Systembibliotheken, tar.gz und deb."""

import re
import shutil
import subprocess
from pathlib import Path

HIER = Path(__file__).resolve().parent
BILDGROESSEN = (16, 32, 48, 64, 128, 256)
# Bibliotheken, die zu Grafiktreiber, Schriften und Diensten des Zielrechners passen muessen. Eine
# mitgelieferte aeltere Fassung laesst etwa neuere Treiber nicht laden. Jede Arbeitsumgebung hat sie
# (Auswahl angelehnt an die "excludelist" des Projekts AppImage).
VOM_SYSTEM = (
    "libstdc++.so.", "libgcc_s.so.", "libX11.so.", "libX11-xcb.so.", "libxcb.so.",
    "libdrm.so.", "libgbm.so.", "libwayland-client.so.", "libfontconfig.so.", "libfreetype.so.",
    "libexpat.so.", "libz.so.", "libglib-2.0.so.", "libgthread-2.0.so.", "libgobject-2.0.so.",
    "libgio-2.0.so.", "libgmodule-2.0.so.", "libdbus-1.so.", "libsystemd.so.",
)  # fmt: skip
OHNE = ("libqgtk3.so",)  # Aussehen wie GTK; braechte rund 30 Bibliotheken aus dem System mit
# Ohne sie startet das Programm nicht; geladen erst zur Laufzeit, deshalb findet ldd sie nicht
ZUR_LAUFZEIT = ("libegl1", "libgl1", "libxcursor1")
GLIBCXX_MAX = (3, 4, 30)  # libstdc++ aus GCC 12, so alt darf das Zielsystem sein


def _aus(*befehl) -> str:
    lauf = subprocess.run([str(b) for b in befehl], capture_output=True, text=True, check=False)
    return lauf.stdout


def _elf(ordner: Path) -> list[Path]:
    dateien = [d for d in ordner.rglob("*") if d.is_file() and not d.is_symlink()]
    ergebnis = []
    for datei in dateien:
        with datei.open("rb") as f:
            if f.read(4) == b"\x7fELF":
                ergebnis.append(datei)
    return ergebnis


def _verlangt(datei: str | Path) -> list[str]:
    """Namen der Bibliotheken, die eine Datei selbst verlangt."""
    return re.findall(r"NEEDED\s+(\S+)", _aus("objdump", "-p", datei))


def ohne_ueberfluessige(binaries: list, eigen: tuple[str, ...]) -> list:
    """Eintraege von PyInstaller ohne Systembibliotheken, die keine andere Datei verlangt.

    eigen: Anfaenge der Pfade, die nicht zum Betriebssystem gehoeren.
    """
    binaries = [b for b in binaries if Path(b[0]).name not in OHNE]
    binaries = [b for b in binaries if not Path(b[0]).name.startswith(VOM_SYSTEM)]
    system = {Path(ziel).name: q for ziel, q, _ in binaries if not q.startswith(eigen)}
    offen = [q for _, q, _ in binaries if q.startswith(eigen)]
    noetig = set()
    while offen:
        for name in _verlangt(offen.pop()):
            if name in system and name not in noetig:
                noetig.add(name)
                offen.append(system[name])
    return [b for b in binaries if b[1].startswith(eigen) or Path(b[0]).name in noetig]


def _debianpaket(datei: Path) -> str | None:
    """Name des installierten Pakets, aus dem eine Systembibliothek stammt."""
    pfade = dict.fromkeys(str(p) for p in (datei, datei.resolve()))
    # /lib ist ein Verweis auf /usr/lib; dpkg kennt je Datei nur eine der beiden Schreibweisen
    for pfad in [*pfade, *(p.removeprefix("/usr") for p in pfade), *(f"/usr{p}" for p in pfade)]:
        if treffer := _aus("dpkg", "-S", pfad):
            return treffer.split(":")[0]
    return None


def _entpackt(datei: Path) -> Path | None:
    """Lizenztext, wenn die Bibliothek aus einem nur entpackten Paket stammt (dpkg -x)."""
    for ordner in datei.parents:
        if ordner.name == "usr" and ordner != Path("/usr"):
            return next(ordner.glob("share/doc/*/copyright"), None)
    return None


def lege_systemlizenzen_an(bibliotheken: list[str], ziel: Path) -> str:
    """Lizenztexte der Bibliotheken aus dem Betriebssystem; Rueckgabe: Text fuer die Uebersicht."""
    pakete: dict[str, list[str]] = {}
    texte = {}
    for quelle in map(Path, bibliotheken):
        if paket := _debianpaket(quelle):
            text = Path("/usr/share/doc", paket, "copyright")
        elif text := _entpackt(quelle):
            paket = text.parent.name
        else:
            raise SystemExit(f"Herkunft unbekannt, kein Lizenztext: {quelle}")
        texte[paket] = text
        pakete.setdefault(paket, []).append(quelle.name)
    zeilen = []
    for paket, dateien in sorted(pakete.items()):
        ordner = ziel / "Betriebssystem" / paket
        ordner.mkdir(parents=True)
        shutil.copyfile(texte[paket], ordner / "copyright")
        fassung = _aus("dpkg-query", "-W", "-f=${Version}", paket)
        zeilen.append(f"{paket} {fassung}\n    {', '.join(sorted(dateien))}")
    return "\n".join(zeilen)


def lege_menue_an(ordner: Path):
    """Eintrag im Startmenue, Dateityp und Symbole unter share/, dazu das Skript zum Eintragen."""
    from PIL import Image

    share = ordner / "share"
    for quelle, ziel in (
        ("akufora.desktop", share / "applications"),
        ("akufora.xml", share / "mime/packages"),
        ("menueeintrag.sh", ordner),
    ):
        ziel.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HIER / "linux" / quelle, ziel / quelle)
    (ordner / "menueeintrag.sh").chmod(0o755)
    with Image.open(HIER / "akufora.ico") as symbol:
        symbol.size = max(symbol.info["sizes"])
        gross = symbol.convert("RGBA")
    for n in BILDGROESSEN:
        ziel = share / f"icons/hicolor/{n}x{n}/apps/akufora.png"
        ziel.parent.mkdir(parents=True)
        gross.resize((n, n), Image.Resampling.LANCZOS).save(ziel)


def voraussetzungen(ordner: Path) -> list[str]:
    """Abhaengigkeiten fuer das deb: nur direkt verlangte Bibliotheken, die nicht beiliegen."""
    innen = {d.name for d in ordner.rglob("*.so*")}
    fassung = {"GLIBC": (0,), "GLIBCXX": (0,)}
    pakete, fehlen = set(ZUR_LAUFZEIT), set()
    for datei in _elf(ordner):
        for art, zahl in re.findall(r"\b(GLIBC|GLIBCXX)_([\d.]+\d)", _aus("objdump", "-T", datei)):
            fassung[art] = max(fassung[art], tuple(map(int, zahl.split("."))))
        gefunden = dict(re.findall(r"(?m)^\s*(\S+) => (not found|\S+)", _aus("ldd", datei)))
        fehlen |= {f"{n} ({datei.name})" for n, p in gefunden.items() if p == "not found"}
        for name in set(_verlangt(datei)) - innen:
            if gefunden.get(name, "").startswith("/"):
                pakete.add(_debianpaket(Path(gefunden[name])) or name)
    if fehlen:
        raise SystemExit("Bibliotheken fehlen auf dem Baurechner:\n  " + "\n  ".join(sorted(fehlen)))
    if fassung["GLIBCXX"] > GLIBCXX_MAX:
        raise SystemExit("Zu neuer Compiler: Das Paket liefe auf Ubuntu 22.04 und Debian 12 nicht")
    glibc = ".".join(map(str, fassung["GLIBC"]))
    fest = [f"libc6 (>= {glibc})", "libstdc++6 (>= 12)"]
    return fest + sorted(pakete - {"libc6", "libstdc++6"})


def baue_tar(ordner: Path, ziel: Path):
    subprocess.run(
        ["tar", "--owner=0", "--group=0", "-czf", str(ziel), "-C", str(ordner.parent), ordner.name],
        check=True,
    )


def baue_deb(ordner: Path, fassung: str, ziel: Path):
    """Programm nach /usr/lib/akufora, Eintraege fuer das Startmenue nach /usr/share."""
    abhaengig = ", ".join(voraussetzungen(ordner))
    wurzel = ziel.parent / "zwischenstand" / "deb"
    shutil.rmtree(wurzel, ignore_errors=True)
    programm = wurzel / "usr/lib/akufora"
    shutil.copytree(ordner, programm, symlinks=True)
    (programm / "menueeintrag.sh").unlink()  # uebernimmt hier das Paket
    (wurzel / "usr/bin").mkdir(parents=True)
    shutil.move(programm / "share", wurzel / "usr/share")
    (wurzel / "usr/bin/akufora").symlink_to("/usr/lib/akufora/Akufora")
    doku = wurzel / "usr/share/doc/akufora"
    doku.mkdir(parents=True)
    (doku / "copyright").write_text(
        "Akufora ist freie Software unter der GNU General Public License, Version 3 oder neuer.\n"
        "Text: /usr/lib/akufora/LICENSE.txt, Bibliotheken: /usr/lib/akufora/Lizenzen,\n"
        "Quelltext: /usr/lib/akufora/Quelltext.zip\n",
        encoding="utf-8",
    )
    groesse = sum(d.lstat().st_size for d in wurzel.rglob("*") if d.is_file()) // 1024
    (wurzel / "DEBIAN").mkdir()
    (wurzel / "DEBIAN/control").write_text(
        "Package: akufora\n"
        f"Version: {fassung}\n"
        "Architecture: amd64\n"
        "Section: science\n"
        "Priority: optional\n"
        "Maintainer: Akufora-Projekt <akufora@localhost>\n"
        "Homepage: https://github.com/schweizp/akufora\n"
        f"Installed-Size: {groesse}\n"
        f"Depends: {abhaengig}\n"
        "Description: Raumakustik-Simulation fuer Veranstaltungssaele\n"
        " Simuliert Lautsprecher in Saelen (Direktschall, Reflexionen, Nachhall, Bass) und\n"
        " berechnet Kennwerte wie T30, C80 und STI.\n",
        encoding="utf-8",
    )
    subprocess.run(
        ["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(wurzel), str(ziel)], check=True
    )
    shutil.rmtree(wurzel)
