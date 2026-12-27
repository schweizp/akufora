# Praxistest für das Technikerteam

Ihr prüft, ob Akufora im Alltag taugt: Läuft es auf euren Rechnern, kommt ihr ohne Hilfe zurecht, und passen die
Ergebnisse zu Sälen, die ihr kennt? Teil 1 und 2 brauchen zusammen etwa eine halbe Stunde, Teil 3 je nach Saal
mehr. Auch ein abgebrochener Test hilft, wenn wir erfahren, woran es lag.

**Noch nicht für Entscheidungen verwenden:** Akufora ist ein Prototyp. Plant damit keine Anlage, ohne die Ergebnisse
anders zu prüfen. Lasten und Statik rechnet das Programm nicht.

## 1. Installieren

| Rechner | Paket |
| --- | --- |
| Windows | `Akufora-0.1.0-Windows.msi` |
| Mac mit M1 oder neuer, ab macOS 15 | `Akufora-0.1.0-macOS-Apple-Silicon.dmg` |
| Mac mit Intel-Prozessor, ab macOS 15 | `Akufora-0.1.0-macOS-Intel.dmg` |
| Ubuntu ab 22.04, Debian ab 12, Linux Mint | `Akufora-0.1.0-Linux.deb` |
| Anderes Linux | `Akufora-0.1.0-Linux.tar.gz` |

Windows und macOS warnen beim ersten Start, weil die Pakete nicht signiert sind. Was dann zu tun ist, steht unter
[Installation](installation.md).

**Zusätzliche Daten:** Zum Paket bekommt ihr zwei ZIP-Dateien. Für den Beispielsaal braucht ihr sie nicht, erst für
Teil 3. Entpacken und wie beschrieben importieren, einmal je Rechner:

| Datei | Inhalt | Import |
| --- | --- | --- |
| `Akufora-Herstellermaterialien.zip` | Absorptionsgrade von 1.798 Produkten, Stand bis 2012 | Schicht unter *Materialien* anklicken, *Material zuweisen → Eigene Materialien importieren*, dann `herstellermaterialien.json` wählen |
| `Akufora-Lautsprecherdaten.zip` | Messdaten eines Studiomonitors und mehrerer PA-Lautsprecher, siehe `Zuerst lesen.txt` | Lautsprecher anklicken, unter *Eigenschaften* *Lautsprecherdaten importieren*, dann die gewünschte Datei wählen (`.h5` oder `.csv`) |

Die Herstellermaterialien und die Daten der PA-Lautsprecher sind nur für diesen Test gedacht. Bitte nicht weitergeben oder veröffentlichen.

## 2. Beispielsaal

Auf dem Mac gilt Cmd statt Strg.

**Rechnen**

1. *Datei → Beispielsaal laden*. In der Mitte erscheint ein Saal mit Bühne, Rang und zwei Lautsprechern.
2. Rechts *Verfahren: Nachhall und Kennwerte*, *Orte: Hörplätze* und *Genauigkeit: Standard* wählen, dann *Rechnen*.
3. Die Tabelle unten mit diesen Werten vergleichen:

| Hörplatz | Pegel | T30 | C80 | STI |
| --- | --- | --- | --- | --- |
| Reihe 3 | 100,6 dB(A) | 1,88 s | 2,0 dB | 0,58 |
| Mitte | 100,3 dB(A) | 2,06 s | 2,1 dB | 0,56 |
| Unter dem Rang | 99,6 dB(A) | 2,15 s | 1,9 dB | 0,56 |

Kleine Abweichungen sind in Ordnung. Meldet euch bei mehr als 0,5 dB, 0,2 s oder 0,02 beim STI. Die Werte gelten
für *Standard (100.000 Strahlen)*. Steht dort eine andere Zahl, fehlt dem Paket der schnelle Rechenkern: bitte melden.

**Karte und 3D-Bild**

4. *Verfahren: Direktschall* und *Orte: Alle Publikumsflächen* rechnen. Der Pegel soll im Mittel 92,1 dB betragen.
5. Den Saal mit der linken Maustaste drehen und mit dem Mausrad heranholen. **Läuft das flüssig?**
6. Mit der Maus über die Karte fahren: Daneben erscheinen Wert und Ort.
7. Einen Lautsprecher anklicken, dann ziehen. Die Karte soll sofort folgen. Danach *Bearbeiten → Rückgängig*.

**Vergleichen und ausgeben**

8. *Varianten → Neue Variante*. Links unter *Materialien* den *Vorhang* anklicken und ihm ein anderes Material zuweisen.
9. *Nachhall und Kennwerte* für die *Hörplätze* rechnen, dabei *Alle Varianten rechnen* ankreuzen. Unter *Karte* bei
   *Differenz zu* den anderen Stand wählen: In der Tabelle steht der Unterschied in Klammern.
10. *Ausgabe → Report erstellen (PDF)*. Könntet ihr den Report so einem Kunden geben?
11. Projekt speichern, Akufora beenden und die Datei mit einem Doppelklick wieder öffnen.

## 3. Ein Saal, den ihr kennt

Am meisten bringt ein Saal, zu dem es Messwerte gibt, etwa eine Nachhallzeit oder Pegel vom letzten Einmessen. Sonst
zählt eure Erfahrung.

1. **Erwartung zuerst aufschreiben,** bevor ihr rechnet: Wie hallig ist der Saal, wo ist es zu leise, wo schwer
   verständlich? Sonst passt man die Erinnerung leicht ans Ergebnis an.
2. **Raum:** 3D-Modell importieren oder *Datei → Rechtecksaal anlegen*. Links muss *Hülle geschlossen* stehen.
3. **Materialien:** Jeder Schicht eines zuweisen. Sie entscheiden am stärksten über die Nachhallzeit. Notiert, wo ihr
   raten musstet. Nach dem Import der Herstellermaterialien findet die Suche auch Hersteller und Produktnamen.
4. **Lautsprecher:** Eigene Daten gehen als SOFA oder CSV, Anlagen aus EASE Focus als XLD. GLL-Dateien kann Akufora
   nicht lesen, CLF noch nicht. Ohne Messdaten ein einfaches Muster nehmen und das in der Rückmeldung angeben.
5. **Rechnen** und mit Erwartung oder Messung vergleichen.

**So genau ist Akufora bisher:** Beim Vergleich mit drei gemessenen Räumen lag die Nachhallzeit ab 500 Hz im Mittel
rund 15 % daneben, wenn die Materialien nicht an die Messung angepasst waren. Unter 250 Hz sind die Fehler größer.
Mehr dazu unter [Validierung](validierung.md). Einzelne Schritte erklärt die
[Anleitung zur Oberfläche](oberflaeche.md).

## 4. Rückmeldung

Kopieren, ausfüllen und an die Person schicken, von der ihr das Paket habt. Lücken sind kein Problem.

```
Name, Datum:
Betriebssystem und Version:
Prozessor, Grafikkarte:
Paket (Dateiname):

INSTALLATION UND BEISPIELSAAL
Installation ohne Hilfe geschafft?        ja / nein, weil:
Tabelle wie in der Anleitung?             ja / nein, Werte:
Drehen und Zoomen                         flüssig / ruckelt / unbrauchbar
Karte folgt beim Ziehen                   sofort / verzögert / gar nicht
Doppelklick öffnet das Projekt?           ja / nein
Report brauchbar für Kunden?              ja / nein, es fehlt:

EIGENER SAAL
Saal, ungefähres Volumen:
Vergleich mit                             Messung / Erfahrung
Nachhallzeit erwartet / Akufora:
Pegel erwartet / Akufora:
Sprachverständlichkeit plausibel?
Wo musstet ihr raten (Material, Lautsprecher)?
Zeit für das Anlegen:

GESAMT
Wo seid ihr hängen geblieben?
Was fehlt, damit ihr es im Alltag nutzt?
Was macht euer bisheriges Programm besser?
```

**Bei einem Fehler** bitte dazu: was ihr zuletzt getan habt, ein Bildschirmfoto und, falls vorhanden, die Datei
`fehlerbericht.txt`:

- **Windows:** `%LOCALAPPDATA%\akufora`
- **macOS:** `~/Library/Application Support/akufora`
- **Linux:** `~/.local/share/akufora`

**Vertrauliches:** Das Projekt ist auf GitHub öffentlich. Saalpläne, Projektdateien von Kunden und Lautsprecherdaten der
Hersteller deshalb nicht dort einstellen, sondern nur direkt schicken.
