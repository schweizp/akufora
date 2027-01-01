# Installation

[English version](en/installation.md)

## Windows

1. `Akufora-<Fassung>-Windows.msi` doppelklicken und den Schritten folgen. Administratorrechte sind nicht
   nötig, Python auch nicht.
2. Das Programm steht danach im Startmenü als *Akufora*. Ein Doppelklick auf eine `.akufora`-Datei
   öffnet das Projekt.

**Warnung beim ersten Start:** Das Paket ist nicht signiert. Windows meldet deshalb „Der Computer wurde durch
Windows geschützt“. *Weitere Informationen → Trotzdem ausführen* startet die Installation. Nur bei Paketen
bestätigen, die direkt aus dem Projekt kommen.

- **Ohne Installation:** die ZIP-Datei entpacken und darin `Akufora.exe` starten.
- **Neue Fassung:** einfach darüber installieren. Projekte und importierte Daten bleiben erhalten.
- **Entfernen:** *Einstellungen → Apps*. Importierte Lautsprecher und Materialien bleiben in
  `%LOCALAPPDATA%\akufora` liegen ([Benutzerdatenbank](benutzerdatenbank.md)).
- **Für alle Benutzer,** als Administrator: `msiexec /i Akufora-….msi ALLUSERS=1 MSIINSTALLPERUSER=""`

**Bei Problemen:** Unerwartete Fehler stehen in `%LOCALAPPDATA%\akufora\fehlerbericht.txt`. Ob das Paket
vollständig ist, zeigt `Akufora.exe --selbsttest bericht.txt`. Beide Dateien helfen bei einer Rückmeldung.

## Linux

Für 64-Bit-PCs (x86-64) ab Ubuntu 22.04, Debian 12 oder vergleichbar neu (glibc 2.35). Python ist nicht nötig.

**Ubuntu, Debian, Linux Mint:** `Akufora-<Fassung>-Linux.deb` installieren, dann steht *Akufora* im Startmenü und
ein Doppelklick auf eine `.akufora`-Datei öffnet das Projekt.

```
sudo apt install ./Akufora-<Fassung>-Linux.deb      # entfernen: sudo apt remove akufora
```

**Andere Distributionen, oder ohne Administratorrechte:** `Akufora-<Fassung>-Linux.tar.gz` entpacken und darin
`./Akufora` starten. `./menueeintrag.sh` trägt das Programm ins Startmenü ein, `./menueeintrag.sh --entfernen`
wieder aus.

- **Importierte Daten** liegen in `~/.local/share/akufora` und bleiben beim Entfernen erhalten.
- **Bei Problemen:** Fehler stehen in `~/.local/share/akufora/fehlerbericht.txt`, den Selbsttest startet
  `akufora --selbsttest bericht.txt` bzw. `./Akufora --selbsttest bericht.txt`.
- **Wayland:** Das Programm läuft dort über XWayland, das die üblichen Arbeitsumgebungen mitbringen.

## macOS

Ab macOS 15, je ein Paket für Apple Silicon (M1 und neuer) und Intel. Welcher Prozessor eingebaut ist, steht unter
*Apfelmenü → Über diesen Mac*.

1. `Akufora-<Fassung>-macOS-….dmg` öffnen und *Akufora* in den Ordner *Applications* (Programme) ziehen. Ein Pfeil im Fenster
   zeigt, wohin.
2. Akufora dort öffnen. macOS meldet, dass es das Programm nicht überprüfen konnte. Mit *Fertig* schließen.
3. *Systemeinstellungen → Datenschutz & Sicherheit* öffnen, nach unten blättern und bei Akufora *Dennoch öffnen*
   wählen, dann das Anmeldepasswort eingeben. Das ist nur einmal je Fassung nötig. Fehlt der Knopf, Akufora noch einmal öffnen:
   Er bleibt nur etwa eine Stunde.

**Warum die Meldung kommt:** Das Paket ist nicht bei Apple registriert. Nur bei Paketen bestätigen, die direkt aus
dem Projekt kommen.

- **Importierte Daten** und `fehlerbericht.txt` liegen in `~/Library/Application Support/akufora`.
- **Entfernen:** Akufora aus dem Ordner Programme in den Papierkorb ziehen.
- **Selbsttest:** `/Applications/Akufora.app/Contents/MacOS/Akufora --selbsttest bericht.txt`
- **Älteres macOS:** Die Installation geht mit [Python](oberflaeche.md).

## Paket bauen

### Windows

Aus dem Wurzelordner. Der [Rechenkern](rechenkern.md) muss mit dem Preset `python-msvc` gebaut
sein, für dieselbe Python-Version wie die Umgebung.

```
py -3.13 -m venv paket\umgebung
paket\umgebung\Scripts\pip install -r installation\anforderungen.txt
paket\umgebung\Scripts\pip install --no-deps -e python
dotnet tool install wix --version 5.0.2 --tool-path paket\wix
paket\umgebung\Scripts\python installation\bauen.py paket\bau --wix paket\wix\wix.exe
```

Das Skript bündelt das Programm mit PyInstaller, legt Lizenztexte und Quelltext bei, führt den Selbsttest aus
und schreibt ZIP und MSI. Schlägt der Selbsttest fehl, bricht es ab.

### Linux

Auf dem ältesten System bauen, das unterstützt werden soll (Debian 12 mit GCC 12): Auf einem neueren gebaut,
läuft das Programm auf älteren nicht. Nötig sind Git, ein C++-Compiler, `libxcb-cursor0` und
[uv](https://docs.astral.sh/uv/) für Python 3.13; der Selbsttest braucht eine grafische Oberfläche.

```
uv venv --python 3.13 --managed-python paket/umgebung
uv pip install --python paket/umgebung/bin/python -r installation/anforderungen.txt cmake ninja
uv pip install --python paket/umgebung/bin/python --no-deps -e python
export PATH="$PWD/paket/umgebung/bin:$PATH"
cmake --preset python -DPython_EXECUTABLE="$PWD/paket/umgebung/bin/python" && cmake --build --preset python
python installation/bauen.py paket/bau
```

Das Ergebnis sind `.deb` und `.tar.gz`. Bibliotheken für Grafiktreiber, Schriften und Systemdienste kommen vom
Zielrechner (`VOM_SYSTEM` in `linux_paket.py`), damit sie zu seinen Treibern passen.

### macOS

Das baut die CI, ein eigener Mac ist nicht nötig: auf GitHub unter *Actions → Paket macOS → Run workflow*. Die
fertigen Pakete hängen danach am Lauf (*Artifacts*, 90 Tage). Die CI installiert jedes Paket auf einem zweiten
Rechner, führt den Selbsttest aus und öffnet eine Projektdatei. Von Hand geht es mit denselben Befehlen wie unter
Linux, vorher `export MACOSX_DEPLOYMENT_TARGET=15.0`.

### Dateien

| Datei in `installation/` | Aufgabe |
| --- | --- |
| `bauen.py`, `akufora.spec`, `start.py` | Bauskript, Inhalt und Einstieg des Programms |
| `windows/akufora.wxs` | Beschreibung des MSI |
| `anforderungen.txt` | feste Versionen aller Bibliotheken |
| `mac_paket.py`, `macos/` | `.dmg` mit Installationsfenster, Mindestfassung von macOS, Signatur, Hinweis zum ersten Start |
| `linux_paket.py`, `linux/` | `.deb` und `.tar.gz`, Startmenü, Dateityp |
| `lizenzen/`, `lizenzhinweis.txt` | Lizenztexte, die in den Python-Paketen fehlen |

- **Vor dem Weitergeben committen:** Der beigelegte Quelltext stammt aus dem letzten Commit.
- **Änderungen:** Vor einem Release in `CHANGELOG.md` hinter der Version *in Arbeit* durch das Datum ersetzen, ebenso *in progress* in
  `CHANGELOG.en.md`. Das Bauskript legt beide als `CHANGELOG.txt` und `CHANGELOG.en.txt` bei, ihr Abschnitt gehört auch in den Text des Releases auf GitHub.
- **WiX 5.0.2** (MS-RL) ist Absicht: Neuere Fassungen verlangen von manchen Nutzern eine Gebühr.
- **Neue Bibliothek oder Version:** in der Entwicklungsumgebung testen, dann `anforderungen.txt` anpassen.
