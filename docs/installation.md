# Installation

## Windows

1. `Raumakustik-<Fassung>-Windows.msi` doppelklicken und den Schritten folgen. Administratorrechte sind nicht
   nötig, Python auch nicht.
2. Das Programm steht danach im Startmenü als *Raumakustik*. Ein Doppelklick auf eine `.raumakustik`-Datei
   öffnet das Projekt.

**Warnung beim ersten Start:** Das Paket ist nicht signiert. Windows meldet deshalb „Der Computer wurde durch
Windows geschützt“. *Weitere Informationen → Trotzdem ausführen* startet die Installation. Nur bei Paketen
bestätigen, die direkt aus dem Projekt kommen.

- **Ohne Installation:** die ZIP-Datei entpacken und darin `Raumakustik.exe` starten.
- **Neue Fassung:** einfach darüber installieren. Projekte und importierte Daten bleiben erhalten.
- **Entfernen:** *Einstellungen → Apps*. Importierte Lautsprecher und Materialien bleiben in
  `%LOCALAPPDATA%\raumakustik` liegen ([Benutzerdatenbank](benutzerdatenbank.md)).
- **Für alle Benutzer,** als Administrator: `msiexec /i Raumakustik-….msi ALLUSERS=1 MSIINSTALLPERUSER=""`

**Bei Problemen:** Unerwartete Fehler stehen in `%LOCALAPPDATA%\raumakustik\fehlerbericht.txt`. Ob das Paket
vollständig ist, zeigt `Raumakustik.exe --selbsttest bericht.txt`. Beide Dateien helfen bei einer Rückmeldung.

macOS und Linux: Pakete gibt es noch nicht, die Installation geht mit [Python](oberflaeche.md).

## Paket bauen

Unter Windows, aus dem Wurzelordner. Der [Rechenkern](rechenkern.md) muss mit dem Preset `python-msvc` gebaut
sein, für dieselbe Python-Version wie die Umgebung.

```
py -3.13 -m venv paket\umgebung
paket\umgebung\Scripts\pip install -r installation\windows\anforderungen.txt
paket\umgebung\Scripts\pip install --no-deps -e python
dotnet tool install wix --version 5.0.2 --tool-path paket\wix
paket\umgebung\Scripts\python installation\bauen.py paket\bau --wix paket\wix\wix.exe
```

Das Skript bündelt das Programm mit PyInstaller, legt Lizenztexte und Quelltext bei, führt den Selbsttest aus
und schreibt ZIP und MSI. Schlägt der Selbsttest fehl, bricht es ab.

| Datei in `installation/` | Aufgabe |
| --- | --- |
| `bauen.py`, `raumakustik.spec`, `start.py` | Bauskript, Inhalt und Einstieg des Programms |
| `windows/raumakustik.wxs` | Beschreibung des MSI |
| `windows/anforderungen.txt` | feste Versionen aller Bibliotheken |
| `lizenzen/`, `lizenzhinweis.txt` | Lizenztexte, die in den Python-Paketen fehlen |

- **Vor dem Weitergeben committen:** Der beigelegte Quelltext stammt aus dem letzten Commit.
- **WiX 5.0.2** (MS-RL) ist Absicht: Neuere Fassungen verlangen von manchen Nutzern eine Gebühr.
- **Neue Bibliothek oder Version:** in der Entwicklungsumgebung testen, dann `anforderungen.txt` anpassen.
