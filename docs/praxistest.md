# Praxistest für das Technikerteam

Ihr prüft, ob Akufora im Alltag taugt: Läuft es auf euren Rechnern, kommt ihr ohne Hilfe zurecht, und passen die
Ergebnisse zu Sälen, die ihr kennt? Teil 1 und 2 brauchen zusammen etwa eine Dreiviertelstunde, Teil 3 je nach Saal
mehr. Auch ein abgebrochener Test hilft, wenn wir erfahren, woran es lag.

**Schon 0.1.0 getestet?** Dann reichen aus Teil 2 die Schritte 17 bis 21, die sind neu. Vorher 0.1.1 einfach darüber
installieren. Projekte und importierte Daten bleiben erhalten. Was sich sonst geändert hat, steht im
[Änderungsprotokoll](../CHANGELOG.md).

**Auf dem Mac bitte auf 0.1.1 wechseln:** 0.1.0 kann dort beim Importieren eines Raummodells und bei *Diagramme und Bilder*
abstürzen.

**Noch nicht für Entscheidungen verwenden:** Akufora ist ein Prototyp. Plant damit keine Anlage, ohne die Ergebnisse
anders zu prüfen. Lasten und Statik rechnet das Programm nicht.

## 1. Installieren

| Rechner | Paket |
| --- | --- |
| Windows | `Akufora-0.1.1-Windows.msi` |
| Mac mit M1 oder neuer, ab macOS 15 | `Akufora-0.1.1-macOS-Apple-Silicon.dmg` |
| Mac mit Intel-Prozessor, ab macOS 15 | `Akufora-0.1.1-macOS-Intel.dmg` |
| Ubuntu ab 22.04, Debian ab 12, Linux Mint | `Akufora-0.1.1-Linux.deb` |
| Anderes Linux | `Akufora-0.1.1-Linux.tar.gz` |

Windows und macOS warnen beim ersten Start, weil die Pakete nicht signiert sind. Was dann zu tun ist, steht unter
[Installation](installation.md).

Die [Pakete](https://github.com/schweizp/akufora/releases/tag/v0.1.1) stehen auf GitHub. Welche Version läuft, zeigt
*Hilfe → Über Akufora*.

**Zusätzliche Daten:** Zum Paket bekommt ihr drei ZIP-Dateien, nicht über GitHub, sondern direkt. Für den Beispielsaal braucht
ihr sie nicht, erst für Teil 3. **Entpacken ist nicht mehr nötig:** *Datenbank → Lautsprecher und/oder Materialien aus ZIP-Dateien
importieren*, einmal je Rechner. Danach stehen sie in jedem Projekt zur Wahl.

| Datei | Inhalt |
| --- | --- |
| `Akufora-Herstellermaterialien.zip` | Absorptionsgrade von 1.798 Produkten, Stand bis 2012 |
| `Akufora-Lautsprecherdaten.zip` | Messdaten eines Studiomonitors und mehrerer PA-Lautsprecher |
| `Akufora-Lautsprechersammlung.zip` | PA-Lautsprecher nach Herstellern geordnet, rund 1.500 Dateien. Der Import dauert einige Minuten und braucht rund 2 GB |

- **Welche der beiden Lautsprecherdateien?** Die kleine reicht zum Ausprobieren. Die Sammlung lohnt sich, wenn ihr in
  Teil 3 mit euren eigenen Boxen rechnen wollt.
- **Vor dem Rechnen** `Zuerst lesen.txt` in der ZIP-Datei ansehen: Der Pegel gilt für 2,83 V und nicht für den Maximalpegel, und die
  Filter des Herstellers sind meist schon enthalten.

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

**Speichern und Sicherung**

11. Projekt speichern. Unten im Fenster steht, wohin. Akufora beenden und die Datei mit einem Doppelklick wieder öffnen.
12. Einen Lautsprecher verschieben, **nicht speichern**, gut zwei Minuten warten und Akufora dann gewaltsam beenden: unter
    Windows im Task-Manager, auf dem Mac mit Cmd+Alt+Esc, unter Linux mit `pkill -9 -i akufora`. Beim nächsten Start
    *Wiederherstellen* wählen. **Steht der Lautsprecher am neuen Ort?** Bitte nur mit dem Beispielsaal ausprobieren.

**Eingaben und Anzeige**

13. Bei einem Lautsprecher die Höhe `z` einmal als `5,5` und einmal als `5.5` eintragen. Beides soll 5,50 m ergeben.
14. *Nachhall und Kennwerte* noch einmal rechnen: Der Balken zeigt für *Strahlen* den Anteil in Prozent.
15. Ohne Maus: Mit der Tabulatortaste vom Projektbaum über *Eigenschaften* bis zum Knopf *Rechnen* gehen. **Seht ihr
    immer, wo ihr gerade seid?**
16. Wer ein **dunkles Farbschema** oder eine **vergrößerte Schrift** benutzt: Ist alles lesbar und nichts abgeschnitten?
    Achtet besonders auf den Haken bei *Bei Änderungen sofort neu rechnen*, er erscheint rechts nach dem Direktschall.

**Neu in 0.1.1**

17. Einen Lautsprecher links mit der **rechten Maustaste** anklicken, *Kopieren*, dann auf der Überschrift *Lautsprecher*
    *Einfügen*. Der neue steht 1 m daneben. Danach *Bearbeiten → Rückgängig*.
18. Links unter *Raum* die Zeile *Luft* doppelklicken und 30 °C eintragen. Vorhandene Ergebnisse gelten danach als „veraltet“,
    F5 rechnet sie neu.
19. *Einfügen → Schnittebene, waagrecht*. Sie ist im Saal zu sehen und lässt sich am Griff mit der Maus verschieben.
20. *Orte: Alle Orte* mit *Verfahren: Direktschall* rechnen. Alles wird nacheinander gerechnet.
21. Unter *Größe* und *Verfahren* die Erklärungen lesen. **Versteht sie auch jemand, der nicht jeden Tag mit Akustik zu tun hat?**

## 3. Ein Saal, den ihr kennt

Am meisten bringt ein Saal, zu dem es Messwerte gibt, etwa eine Nachhallzeit oder Pegel vom letzten Einmessen. Sonst
zählt eure Erfahrung.

1. **Erwartung zuerst aufschreiben,** bevor ihr rechnet: Wie hallig ist der Saal, wo ist es zu leise, wo schwer
   verständlich? Sonst passt man die Erinnerung leicht ans Ergebnis an.
2. **Raum:** 3D-Modell importieren oder *Datei → Saal bauen* (bis 0.1.1 *Rechtecksaal anlegen*). Links muss *Hülle geschlossen* stehen.
3. **Materialien:** Jeder Schicht eines zuweisen. Sie entscheiden am stärksten über die Nachhallzeit. Notiert, wo ihr
   raten musstet. Nach dem Import der Herstellermaterialien (siehe Teil 1) findet die Suche auch Hersteller und Produktnamen.
4. **Lautsprecher:** Nach dem Import unter *Eigenschaften* mit *Aus der Datenbank wählen* nach eurer Box suchen. Eigene Daten gehen
   als SOFA oder CSV, Anlagen aus EASE Focus als XLD. GLL-Dateien kann Akufora nicht lesen, CLF noch nicht. Ohne
   Messdaten ein einfaches Muster nehmen und das in der Rückmeldung angeben.
   - **Line-Arrays:** *Einfügen → Line-Array* und die Daten des einzelnen Elements verwenden.
   - **Pegel:** Ihn über die *Verstärkung* an euren Betrieb anpassen. Nachhallzeit, C80 und die Unterschiede zwischen den
     Plätzen hängen nicht davon ab, der absolute Pegel schon.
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
Grafikkarte prüfen meldet (ab 0.1.2, Datei -> Einstellungen):
Paket (Dateiname):

INSTALLATION UND BEISPIELSAAL
Installation ohne Hilfe geschafft?        ja / nein, weil:
Tabelle wie in der Anleitung?             ja / nein, Werte:
Drehen und Zoomen                         flüssig / ruckelt / unbrauchbar
Karte folgt beim Ziehen                   sofort / verzögert / gar nicht
Doppelklick öffnet das Projekt?           ja / nein
Sicherung nach dem Abbruch                vollständig / unvollständig / keine
Komma und Punkt gehen beide?              ja / nein
Tabulatortaste: Position erkennbar?       ja / nein, unklar bei:
Farbschema hell / dunkel, Schriftgröße:
Haken und Warnungen gut lesbar?           ja / nein, schlecht bei:
Report brauchbar für Kunden?              ja / nein, es fehlt:
Kopieren und Einfügen                     wie erwartet / nein, weil:
Schnittebene mit der Maus verschieben     gut / umständlich / geht nicht
Erklärungen verständlich?                 ja / nein, unklar bei:
Import der ZIP-Dateien                    ging / Fehler, Dauer:

EIGENER SAAL
Saal, ungefähres Volumen:
Vergleich mit                             Messung / Erfahrung
Nachhallzeit erwartet / Akufora:
Pegel erwartet / Akufora:
Sprachverständlichkeit plausibel?
Benutzte Lautsprecherdaten (Dateiname):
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
