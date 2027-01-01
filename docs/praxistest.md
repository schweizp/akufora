# Praxistest für das Technikerteam

[English version](en/praxistest.md)

Ihr prüft, ob Akufora im Alltag taugt: Läuft es auf euren Rechnern, kommt ihr ohne Hilfe zurecht, und passen die
Ergebnisse zu Sälen, die ihr kennt? Teil 1 und 2 brauchen zusammen etwa eine Dreiviertelstunde, Teil 3 je nach Saal
mehr. Auch ein abgebrochener Test hilft, wenn wir erfahren, woran es lag.

**Schon eine frühere Version getestet?** Dann reichen aus Teil 2 die Schritte 36 bis 43, die sind neu in 0.2.1. Wer 0.2.0
ausgelassen hat, nimmt 29 bis 35 dazu, für 0.1.2 auch 22 bis 28 und für 0.1.1 auch 17 bis 21. Vorher 0.2.1 einfach darüber installieren.
Projekte und importierte Daten bleiben erhalten. Was sich sonst geändert hat, steht im [Änderungsprotokoll](../CHANGELOG.md).

**Auf dem Mac 0.1.2 bitte nicht mehr verwenden:** Diese Version kann dort abstürzen, neuere nicht mehr.

**Projekte nicht zwischen den Versionen hin und her geben:** 0.2.1 öffnet Projekte aus allen früheren Versionen. Umgekehrt geht es
nicht immer. Testet ihr zu mehreren, sollten alle 0.2.1 haben.

**Das Programm erscheint auf Englisch?** Es richtet sich nach der Sprache des Rechners. Umstellen: *File → Settings*, bei *User
interface* *Deutsch* wählen, Akufora neu starten. Diese Anleitung nennt die deutschen Bezeichnungen.

**Noch nicht für Entscheidungen verwenden:** Akufora ist ein Prototyp. Plant damit keine Anlage, ohne die Ergebnisse
anders zu prüfen. Lasten und Statik rechnet das Programm nicht.

## 1. Installieren

| Rechner | Paket |
| --- | --- |
| Windows | `Akufora-0.2.1-Windows.msi` |
| Mac mit M1 oder neuer, ab macOS 15 | `Akufora-0.2.1-macOS-Apple-Silicon.dmg` |
| Mac mit Intel-Prozessor, ab macOS 15 | `Akufora-0.2.1-macOS-Intel.dmg` |
| Ubuntu ab 22.04, Debian ab 12, Linux Mint | `Akufora-0.2.1-Linux.deb` |
| Anderes Linux | `Akufora-0.2.1-Linux.tar.gz` |

Windows und macOS warnen beim ersten Start, weil die Pakete nicht signiert sind. Was dann zu tun ist, steht unter
[Installation](installation.md).

Die [Pakete](https://github.com/schweizp/akufora/releases/tag/v0.2.1) stehen auf GitHub. Welche Version läuft, zeigt
*Hilfe → Über Akufora*.

**Zusätzliche Daten:** Zum Paket bekommt ihr vier ZIP-Dateien, nicht über GitHub, sondern direkt. Wer sie für 0.2.0 schon
importiert hat, braucht sie nicht noch einmal. Für den Beispielsaal braucht
ihr sie nicht, erst für Teil 3. **Entpacken ist nicht mehr nötig:** *Datenbank → Lautsprecher und/oder Materialien aus ZIP-Dateien
importieren*, einmal je Rechner. Danach stehen sie in jedem Projekt zur Wahl.

| Datei | Inhalt |
| --- | --- |
| `Akufora-Herstellermaterialien.zip` | Absorptionsgrade von 1.798 Produkten, Stand bis 2012 |
| `Akufora-Lautsprecherdaten.zip` | Messdaten eines Studiomonitors und mehrerer PA-Lautsprecher |
| `Akufora-Lautsprechersammlung.zip` | PA-Lautsprecher nach Herstellern geordnet, rund 1.500 Dateien. Der Import dauert einige Minuten und braucht rund 2 GB |
| `Akufora-Lautsprechergehaeuse.zip` | Maße und 3D-Modelle von rund 1.680 Boxen für das 3D-Bild. Erst nach den Lautsprechern importieren |

- **Welche der beiden Lautsprecherdateien?** Die kleine reicht zum Ausprobieren. Die Sammlung lohnt sich, wenn ihr in
  Teil 3 mit euren eigenen Boxen rechnen wollt.
- **Vor dem Rechnen** `Zuerst lesen.txt` in der ZIP-Datei ansehen: Der Pegel gilt für 2,83 V und nicht für den Maximalpegel, und die
  Filter des Herstellers sind meist schon enthalten.

Die Herstellermaterialien, die Daten der PA-Lautsprecher und die Gehäuse sind nur für diesen Test gedacht. Bitte nicht weitergeben oder veröffentlichen.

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
5. Den Saal mit der linken Maustaste drehen und mit dem Mausrad heranholen (geht ab 0.2.1). Mit der rechten
   Maustaste verschieben. **Läuft das flüssig?**
6. Mit der Maus über die Karte fahren: Daneben erscheinen Wert und Ort.
7. Einen Lautsprecher anklicken, dann ziehen. Die Karte soll sofort folgen. Danach *Bearbeiten → Rückgängig*.

**Vergleichen und ausgeben**

8. *Varianten → Neue Variante*. Links unter *Materialien* den *Vorhang* anklicken und ihm ein anderes Material zuweisen.
9. *Nachhall und Kennwerte* für die *Hörplätze* rechnen, dabei unter *Variante* den Eintrag *Alle Varianten* wählen. Unter *Karte* bei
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

**Neu in 0.1.2: Saal bauen**

22. *Datei → Neu*, dann oben in der Werkzeugleiste *Saal bauen*. Den Saal links anklicken und unter *Eigenschaften* Länge, Breite
    und Höhe eintragen.
23. *Teil hinzufügen → Rang* und die Rückwand anklicken, danach eine *Bühne*. Beide mit der Maus an den Würfeln größer und
    kleiner ziehen. **Kommt ihr ohne Anleitung zurecht?**
24. Den Saal anklicken und *frei, mit einzelnen Ecken* ankreuzen. Rechts im *Grundriss* fügt ein Doppelklick auf
    eine Wand eine Ecke ein. Mit zwei neuen Ecken und etwas Ziehen wird aus dem Rechteck ein L.
    Wer einen 2D-Plan als DXF hat, probiert auch *Datei → Grundriss aus DXF-Plan*.
25. Oben *Akustik rechnen*, dann *Einfügen → Publikumsfläche als Rechteck* und zwei Ecken auf dem Boden anklicken. Die Fläche danach
    mit der Maus verschieben und vergrößern.

**Neu in 0.1.2: Einstellungen, Grafikkarte, Anhören**

26. *Datei → Einstellungen → Grafikkarte prüfen* (auf dem Mac im Programmmenü). **Bitte die Meldung wörtlich in die Rückmeldung
    übernehmen,** auch wenn keine Karte gefunden wird. Bisher ist nur eine Karte von NVIDIA unter Windows erprobt; AMD, Apple und
    Linux sind deshalb besonders wichtig.
27. Den Beispielsaal laden, *Verfahren: Nachhall und Kennwerte*, *Orte: Parkett* und *Raster: 0,5 m* wählen und rechnen. Die Dauer
    steht danach unten im Fenster. Dann unter *Einstellungen* bei *Beim Rechnen* *nicht zum Rechnen nutzen* wählen und noch einmal
    rechnen. **Beide Zeiten notieren.** Mit einer GTX 1060 sind es rund 8 statt 22 Sekunden. Danach wieder auf *automatisch* stellen.
28. *Verfahren: Breitband-Impulsantwort* für die *Hörplätze* rechnen, dann *Ausgabe → Am Hörplatz anhören*. Kopfhörer aufsetzen und
    **leise beginnen**. Klingt es nach so einem Saal?

**Neu in 0.2.0**

29. Im Beispielsaal *Verfahren: Breitband-Impulsantwort* für die *Hörplätze* rechnen, falls noch nicht geschehen, dann einen
    Hörplatz anklicken. Unter dem 3D-Bild erscheint die *Detailauswertung*. Dort *Reflektogramm* wählen, *Wege im Saal* einschalten
    und im Diagramm einen Punkt anklicken. **Ist zu erkennen, über welche Wand der Schall kommt?**
30. Einen Lautsprecher anklicken, in der Detailauswertung *Abstrahlballon* wählen und ihn mit der Maus drehen.
31. In der Werkzeugleiste *Ohrhöhe* und *Dach* einschalten und die Felder daneben verstellen. **Was gefällt euch besser: Karten am
    Boden oder in Ohrhöhe?** Danach richten wir die Vorgabe.
32. Eine Publikumsfläche anklicken und unter *Eigenschaften* die *Besetzung* auf *Leere Stuhlreihen* stellen. *Nachhall und Kennwerte* neu
    rechnen und mit der Tabelle oben vergleichen. Danach *Bearbeiten → Rückgängig*.
33. *Varianten → An gemessene Nachhallzeit anpassen*. Zum Ausprobieren von 125 Hz bis 4 kHz überall 1,8 s eintragen. Das dauert rund
    eine Minute. Es entsteht eine neue Variante, der bisherige Stand bleibt. Wer eine Aufnahme aus einem Saal hat, etwa von einem
    platzenden Luftballon, probiert *Aus Aufnahme (WAV)*.
34. *Datei → Kopie zum Weitergeben*, dabei *Ohne Rechenergebnisse* wählen. Die Kopie öffnen und im Projektbaum *Offene Rechnungen
    starten*.
35. Wer Lautsprecher und Gehäuse importiert hat: *Einfügen → Lautsprecher*, unter *Eigenschaften* eine eurer Boxen *Aus der Datenbank
    wählen*. **Steht sie in richtiger Größe und Richtung im Saal?**

**Neu in 0.2.1**

36. Im 3D-Bild mit dem Mausrad nah an einen Lautsprecher heranholen, mit der rechten Maustaste verschieben, dann nah an eine Wand
    gehen. Mit gedrückter Umschalttaste geht es feiner. **Kommt ihr überall hin, auch mit einem Trackpad?**
37. Die Grenze zwischen *Projekt* und dem 3D-Bild mit der Maus verschieben, auch die unter *Projekt*. **Auf dem Mac besonders wichtig:** Das
    ging in früheren Versionen schlecht.
38. Einen Hörplatz anklicken und mit der Maus über das Diagramm der Detailauswertung fahren: Daneben stehen die Werte. Mit dem Mausrad
    heranholen, ein Doppelklick zeigt wieder alles.
39. Unter *Einfügen → Neuer Ordner für Lautsprecher* einen Ordner anlegen und ihn mit
    dem Häkchen aus- und einschalten.
40. Oben in der Werkzeugleiste *Varianten*: die aktuelle Variante mit Ergebnissen kopieren und zwischen beiden wechseln.
    **Ist immer klar, welche Variante ihr gerade seht?**
41. Die Überschrift *Publikumsflächen* links anklicken. Sind die Flächen direkt berechnet, stehen sie unten gemeinsam im Diagramm und in
    einer Karte.
42. *Ausgabe → Wellenausbreitung als Animation* für eine Ebene rechnen und abspielen.
43. Einen Lautsprecher anklicken und in der Detailauswertung das *Richtdiagramm* wählen. **Ist es verständlich?**

Die Menüpunkte zur Web-Plattform unter *Datei* noch nicht testen, der Server dafür ist noch nicht in Betrieb.

## 3. Ein Saal, den ihr kennt

Am meisten bringt ein Saal, zu dem es Messwerte gibt, etwa eine Nachhallzeit oder Pegel vom letzten Einmessen. Sonst
zählt eure Erfahrung.

1. **Erwartung zuerst aufschreiben,** bevor ihr rechnet: Wie hallig ist der Saal, wo ist es zu leise, wo schwer
   verständlich? Sonst passt man die Erinnerung leicht ans Ergebnis an.
2. **Raum:** 3D-Modell importieren oder *Datei → Saal bauen*, auch mit einem Grundriss aus einem DXF-Plan. Links muss *Hülle geschlossen* stehen.
3. **Materialien:** Jeder Schicht eines zuweisen. Sie entscheiden am stärksten über die Nachhallzeit. Notiert, wo ihr
   raten musstet. Nach dem Import der Herstellermaterialien (siehe Teil 1) findet die Suche auch Hersteller und Produktnamen.
4. **Lautsprecher:** Nach dem Import unter *Eigenschaften* mit *Aus der Datenbank wählen* nach eurer Box suchen. Eigene Daten gehen
   als SOFA oder CSV, Anlagen aus EASE Focus als XLD. GLL- und CLF-Dateien kann Akufora nicht lesen. Ohne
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

NEU IN 0.1.2
Saal bauen ohne Anleitung geschafft?      ja / nein, hängen geblieben bei:
Freier Grundriss, DXF-Plan                gut / umständlich / geht nicht
Publikumsfläche als Rechteck              gut / umständlich / geht nicht
Grafikkarte prüfen meldet:
Dauer Parkett 0,5 m                       mit Karte:        ohne Karte:
Anhören am Hörplatz                       plausibel / nein, weil:
Sprache der Oberfläche                    deutsch / englisch, unklare Wörter:

NEU IN 0.2.0
Detailauswertung und Wege im Saal         hilfreich / unklar, weil:
Abstrahlballon drehen                     flüssig / ruckelt / geht nicht
Karten lieber                             am Boden / in Ohrhöhe
Dach durchsichtig                         hilfreich / nein, weil:
Besetzung verständlich?                   ja / nein, unklar bei:
Anpassen an Messwerte                     ging / Fehler, Werte aus:
Kopie ohne Ergebnisse, Nachrechnen        ging / Fehler:
Boxen in echter Größe                     richtig / falsch bei:

NEU IN 0.2.1
Heranholen und Verschieben                gut / hakt bei:
Bereiche des Fensters verbreitern         geht / geht nicht
Installationsfenster auf dem Mac          Bild mit Pfeil zu sehen / nicht
Werte unter der Maus                      hilfreich / stören bei:
Ordner für Lautsprecher                   hilfreich / unklar bei:
Varianten in der Werkzeugleiste           klar / verwechselt bei:
Animation der Wellen                      flüssig / ruckelt / Fehler
Richtdiagramm verständlich?               ja / nein, unklar bei:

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
