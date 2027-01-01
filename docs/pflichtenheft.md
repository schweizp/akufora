# Pflichtenheft: Akufora – Raumakustik-Simulation für Veranstaltungssäle

Stand: 31.12.2026 · Original (Claude Doc): https://claude.ai/artifact/NUaqZjJ2Dhc5PJK1GEQkDQ

**Inhalt**

- [Zielsetzung und Abgrenzung](#zielsetzung-und-abgrenzung)
- [Nutzergruppen und Anwendungsfälle](#nutzergruppen-und-anwendungsfälle)
- [Funktionale Anforderungen](#funktionale-anforderungen)
- [Berechnungsverfahren](#berechnungsverfahren)
- [Inputdaten: Raumgeometrie](#inputdaten-raumgeometrie)
- [Inputdaten: Lautsprecher](#inputdaten-lautsprecher)
- [Inputdaten: Materialien](#inputdaten-materialien)
  - [Umgang mit Herstellerdaten](#umgang-mit-herstellerdaten)
- [Ergebnisse und Kennwerte](#ergebnisse-und-kennwerte)
  - [Darstellungsformen](#darstellungsformen)
  - [Mappings im Detail](#mappings-im-detail)
  - [Bedienung der 3D-Ansicht](#bedienung-der-3d-ansicht)
  - [Report, Bild- und 3D-Export](#report-bild--und-3d-export)
- [Bedienung und Zugänglichkeit](#bedienung-und-zugänglichkeit)
  - [Einstieg und Hilfe](#einstieg-und-hilfe)
  - [Eingaben und Import](#eingaben-und-import)
  - [Rechnen und Meldungen](#rechnen-und-meldungen)
  - [Speichern und Sicherung](#speichern-und-sicherung)
  - [Zugänglichkeit](#zugänglichkeit)
- [Nichtfunktionale Anforderungen](#nichtfunktionale-anforderungen)
- [Technologie und Architektur](#technologie-und-architektur)
  - [Plattformen](#plattformen)
  - [Lizenz des Projekts](#lizenz-des-projekts)
- [Validierung und Referenzdaten](#validierung-und-referenzdaten)
- [Abkürzungen, Formelzeichen und Kennwerte](#abkürzungen-formelzeichen-und-kennwerte)
  - [Raumakustische Kennwerte](#raumakustische-kennwerte)
  - [Formelzeichen](#formelzeichen)
  - [Abkürzungen](#abkürzungen)
- [Quellen](#quellen)

## Zielsetzung und Abgrenzung

Die Applikation **Akufora** berechnet, wie Lautsprecher in einem gegebenen Veranstaltungssaal klingen: Direktschallpegel, Reflexionen, Nachhall und Sprachverständlichkeit auf den Publikumsflächen. Sie soll Planung und Einmessung von Beschallungsanlagen in Sälen von etwa 200 bis 20.000 m³ unterstützen; der größte derzeit betreute Saal hat rund 12.000 m³, der Rest ist Reserve.

**Im Umfang (Vorschlag):**

- Import und einfache Bearbeitung von 3D-Raummodellen
- Platzierung und Ausrichtung von Lautsprechern aus einer Datenbank
- Zuweisung von Oberflächenmaterialien mit frequenzabhängiger Absorption und Streuung
- Berechnung von Direktschall-Mappings, Raumimpulsantworten und raumakustischen Kennwerten
- Ergebnisdarstellung als Mapping, Diagramm und Report

**Nicht im Umfang (vorerst):**

- Bauphysik und Schallschutz zwischen Räumen
- Freifeld- und Open-Air-Beschallung mit Wettereinfluss
- Export von Delay und EQ in die Formate der DSP-Hersteller (spätere Ausbaustufe). Vorschläge für Delay, Pegel und Ausrichtung gibt es in der Applikation (F19)
- Zertifizierte Nachweise nach Norm (die Ergebnisse sind Planungshilfen)

Dieses Dokument ist ein Arbeitsentwurf. Getroffene Entscheidungen sind in den jeweiligen Abschnitten als „festgelegt“ markiert.

## Nutzergruppen und Anwendungsfälle

Primäre Nutzer sind Beschallungsplaner und Veranstaltungstechniker, sekundär Raumakustiker und Saalbetreiber. Die Gruppen unterscheiden sich vor allem darin, wie viel Physik sie sehen wollen.

| Nutzergruppe | Typische Frage | Benötigte Tiefe |
| --- | --- | --- |
| Beschallungsplaner | Welche Lautsprecher, wo, wie ausgerichtet? Reicht die Sprachverständlichkeit? | SPL-Mapping, STI, Frequenzgang je Platz |
| Veranstaltungstechniker | Wie decke ich diesen Saal mit meinem vorhandenen Material ab? | Schnelle Direktschall-Mappings, Delays |
| Raumakustiker | Wie wirken Absorber und Diffusoren auf Nachhall und Klarheit? | Impulsantworten, Kennwerte nach ISO 3382-1 |
| Saalbetreiber | Was bringt eine Umbaumaßnahme oder ein Vorhang? | Vorher-Nachher-Vergleich, einfache Reports |

**Kern-Anwendungsfälle:**

1. Bestehenden Saal aus einem 3D-Modell oder Grundriss aufbauen und Materialien zuweisen.
2. Lautsprechersystem aus der Datenbank platzieren, ausrichten, Pegel und Delays einstellen.
3. Direktschall-Mapping auf Publikumsflächen in Echtzeit bzw. in Sekunden berechnen.
4. Vollständige raumakustische Simulation (Reflexionen, Nachhall) für gewählte Hörplätze und Flächen rechnen.
5. Varianten vergleichen (Lautsprecher, Material, Bestuhlung, Besetzungsgrad).
6. Ergebnisse als Report exportieren; optional Auralisation zum Anhören.

## Funktionale Anforderungen

Die Priorisierung folgt MoSCoW: **Muss** = Version 1, **Soll** = Version 1 wenn machbar, **Kann** = spätere Ausbaustufe. Alle Prioritäten sind Vorschläge zur Abstimmung.

| ID | Anforderung | Priorität |
| --- | --- | --- |
| F01 | Import von Raumgeometrie (siehe Abschnitt Raumgeometrie) | Muss |
| F02 | Prüfung der Geometrie: geschlossene Hülle, Normalen, Lücken, doppelte Flächen | Muss |
| F03 | Gruppieren von Flächen zu Materialschichten (Layer), auch nachträglich im Programm | Muss |
| F04 | Materialdatenbank mit Absorption und Streuung in Terzbändern (Oktavwerte daraus abgeleitet) | Muss |
| F05 | Lautsprecherdatenbank, Import aus SOFA (AES69) und eigenen Messdaten (CSV). Optional CLF, sobald die Formatbeschreibung verfügbar ist | Muss |
| F06 | Platzieren und Ausrichten von Lautsprechern, Pegel, Delay, Polarität, einfacher EQ | Muss |
| F07 | Definition von Publikumsflächen und Einzel-Hörplätzen. Publikumsflächen auch als Rechteck mit der Maus zeichnen und danach mit Maus oder Zahlen ändern, für Säle mit verwinkeltem Grundriss. Je Fläche ist die Besetzung wählbar (besetzte oder leere Stuhlreihen, anderes Material, wie der Boden); bei blankem Boden warnt das Programm vor dem Rechnen | Muss |
| F08 | Direktschall-Mapping (SPL, Frequenzgang) mit komplexer Summation | Muss |
| F09 | Raumimpulsantworten und Energie-Zeit-Kurven per Hybridverfahren | Muss |
| F10 | Kennwerte T20/T30, EDT, C50, C80, D50, STI | Muss |
| F11 | Statistische Nachhallzeit nach Sabine/Eyring als Plausibilitätscheck | Muss |
| F12 | Projektdatei speichern und laden (offenes, versioniertes Format) | Muss |
| F13 | Line-Arrays und gruppierte Systeme mit Splay-Winkeln | Soll |
| F14 | Wellenbasierte Berechnung des Bassbereichs bis 250 Hz (Raummoden, Beugung, Subwoofer-Arrays) | Muss |
| F15 | Report-Export als PDF | Soll |
| F16 | Variantenvergleich nebeneinander | Soll |
| F17 | Import von Lautsprecher-Konfigurationen im XLD-Format | Kann |
| F18 | Binaurale Auralisation mit HRTF (SOFA) | Kann |
| F19 | Optimierung von Ausrichtung und Delays per Algorithmus | Kann |
| F20 | Web-Plattform: Projekte hochladen, austauschen und im Browser betrachten | Soll |
| F21 | Automatische Sicherung ungespeicherter Änderungen, Wiederherstellung nach einem Absturz | Muss |
| F22 | Rückgängig und Wiederholen für Änderungen an Raum, Materialien, Lautsprechern und Hörplätzen | Muss |
| F23 | Prüfung vor dem Rechnen: fehlende Angaben nennen, vor Objekten außerhalb des Raums warnen | Muss |
| F24 | Fortschrittsanzeige und Abbruch für lange Rechnungen | Muss |
| F25 | Startseite mit Beispielsaal und zuletzt geöffneten Projekten, Menü Hilfe | Soll |
| F26 | Bedienung nur mit der Tastatur, Unterstützung von Bildschirmlesern, dunklem Farbschema und großer Schrift | Soll |
| F27 | Lautsprecher und Materialien gesammelt importieren (ZIP-Datei, Ordner) und in einer durchsuchbaren Datenbank verwalten | Soll |
| F28 | Kenngrößen und Verfahren direkt im Programm erklären, mit Richtwerten | Soll |
| F29 | Materialien im Programm an gemessene Nachhallzeiten anpassen: Werte je Oktave oder Terz eingeben oder aus einer Aufnahme lesen (Impulsantwort, Luftballon), veränderliche Materialien wählen, Ergebnis als Variante | Soll |

### Vorgemerkte Verbesserungen

Aus der Durchsicht eines Textes von B.-I. Dalenbäck (CATT-Acoustic) zu Sälen mit ungleichmäßigem Nachhall, geprüft am 31.12.2026. Testfall war ein Quader von 25 × 16 × 8 m, in dem nur die Decke dämpft (α 0,9, sonst 0,05), mit je fünf Startwerten und 30.000 Strahlen: Bei Streugrad 0,1 ergibt die Simulation bei 500 Hz und 1 kHz rund 3 s, Eyring 1,1 s. Bei Streugrad 0,3 sind es nur noch 1,4 bis 2 s. Schon der Startwert allein ändert T30 an einem Platz um bis zu 0,8 s. Mit gleichmäßig verteilter Dämpfung sind es höchstens 0,07 s.

| Verbesserung | Nutzen | Priorität |
| --- | --- | --- |
| **Warnung bei ungleichmäßigem Nachhall (umgesetzt ab 0.2.1):** Hinweis mit Grund, etwa „es dämpft vor allem die Decke“, vor dem Rechnen, beim Ergebnis und im Report. Kennzeichen sind T30 im Vergleich zu Eyring und die Ebene, in der der Schall am langsamsten abklingt. Die Grenzen sind an den validierten Räumen festgelegt | Der Nutzer erkennt, dass T30 stark vom geschätzten Streugrad abhängt | Soll |
| **Einfluss geschätzter Materialwerte (umgesetzt ab 0.2.1):** T30 auf Wunsch mit mehreren Startwerten, halbem und doppeltem Streugrad und Absorptionsgraden ±20 % rechnen, Ausgabe als Bereich in Tabelle und Report. Der Absorptionsgrad gehört seit dem 31.12.2026 dazu: Ohne ihn lag die Messung nur in 2 von 18 Fällen im Bereich, mit ihm in 7. Der Bereich gilt deshalb nicht als Genauigkeit | Kein scheinbar genauer Einzelwert; braucht 13 Rechnungen statt einer, aber nur für zwei Oktaven an den Hörplätzen | Soll |
| **Strahlen aufteilen (gemessen und verworfen am 31.12.2026):** bei den ersten Reflexionen einen gespiegelten und mehrere gestreute Strahlen verfolgen, statt zu würfeln | Bringt nichts: Bei gleichem Aufwand streuen T30 und C80 meist stärker als mit entsprechend mehr gewürfelten Strahlen | entfällt |
| **Bauteile und Maße behalten:** Im Fenster gebaute Säle speichern sie bereits und bleiben änderbar. Offen ist das für Säle aus dem Baukasten in Python | Maße später ändern und Varianten vergleichen, ohne das Skript aufzuheben | Kann |

## Berechnungsverfahren

Festgelegt: ein vierstufiges Hybridverfahren. Die Stufen werden bei Bedarf einzeln gerechnet, damit der Nutzer schnell erste Ergebnisse sieht.

| Stufe | Verfahren | Frequenzbereich | Liefert | Rechenzeit (Größenordnung) |
| --- | --- | --- | --- | --- |
| 1 Direktschall | Analytisch: Abstand, Richtcharakteristik, komplexe Summation aller Quellen | gesamt | SPL-Mapping, Interferenz, Abdeckung | Echtzeit bis Sekunden |
| 2 Frühe Reflexionen | Spiegelschallquellen-Methode bis Ordnung 2–3, mit Sichtbarkeitsprüfung | ab ca. Schröder-Frequenz | Reflexionsmuster, Echos, C50/C80 | Sekunden bis Minuten |
| 3 Nachhall | Ray- oder Cone-Tracing mit diffuser Streuung (Lambert) bzw. Radiosity | ab ca. Schröder-Frequenz | Energie-Zeit-Kurven, T30, EDT, STI | Minuten |
| 4 Bassbereich (Muss) | Wellenbasiert: FDTD im Zeitbereich (festgelegt) | bis 250 Hz (festgelegt) | Raummoden, Bassverteilung | Minuten bis Stunden |

Der Übergang zwischen wellenbasiertem und geometrischem Teil liegt fest bei 250 Hz; darunter werden beide über eine Terz (200 bis 250 Hz) ineinander überblendet. Ab welcher Frequenz die geometrische Rechnung überhaupt trägt, schätzt die Schröder-Frequenz ab:

```latex
f_S \approx 2000 \sqrt{\frac{T}{V}}
```

T ist die Nachhallzeit in s, V das Raumvolumen in m³. Für einen Saal mit 12.000 m³ und 2 s liegt sie bei rund 26 Hz. Stufe 4 bleibt trotzdem nötig: Unter etwa 250 Hz sind die Wellenlängen (1,4 m und mehr) so groß wie Balkone, Bühnenöffnungen und Subwoofer-Abstände, sodass Beugung und die Interferenz von Subwoofer-Arrays geometrisch nicht richtig erfasst werden.

Rechenaufwand für den größten Saal: Bei rund 10 Gitterpunkten pro Wellenlänge braucht ein FDTD-Gitter für 12.000 m³ bis 250 Hz etwa 0,14 m Maschenweite, also rund 5 Mio. Zellen; das ist auf einem aktuellen PC machbar. Bis 500 Hz wären es rund 37 Mio. Zellen, dafür ist eine GPU sinnvoll.

**Festzulegende Details:**

- Frequenzauflösung: Terzbänder (festgelegt), Anzeige wahlweise in Terz oder Oktaven; der wellenbasierte Teil rechnet breitbandig im Zeitbereich.
- Luftdämpfung nach ISO 9613-1 (Temperatur, Feuchte) als Pflicht ab 2 kHz.
- Beugung an Kanten (z. B. Balkonbrüstungen): per UTD für Direktschall und frühe Reflexionen, über eine Kante oder zwei parallele Kanten; runde Hindernisse und Beugung im Nachhall werden vorerst vernachlässigt.
- Phasenrichtige Summation nur für Direktschall und frühe Reflexionen; der Nachhall wird energetisch addiert.

## Inputdaten: Raumgeometrie

Akustische Modelle sind bewusst grob: einige hundert bis wenige tausend ebene Flächen. Details kleiner als etwa 0,5 m werden nicht modelliert, sondern über den Streugrad der Fläche abgebildet. Architekturmodelle müssen deshalb fast immer vereinfacht werden.

**Anforderungen an ein rechenfähiges Modell:**

- Geschlossene Hülle (wasserdicht), keine Lücken oder überlappenden Flächen
- Ebene Polygone mit konsistent nach innen zeigenden Normalen
- Jede Fläche einer Materialschicht zugeordnet
- Einheit Meter, Ursprung und Achsen dokumentiert
- Publikumsflächen als eigene Flächen, ca. 1,2 m (sitzend) bzw. 1,7 m (stehend) über dem Boden

| Format | Offenheit | Typische Quelle | Vorschlag |
| --- | --- | --- | --- |
| IFC (ISO 16739) | offen | BIM-Modelle von Architekten | Muss: Import über IfcOpenShell, mit Vereinfachung |
| OBJ | offen | fast jedes 3D-Programm | Muss: einfachster Austauschweg, Layer über Gruppen/Materialnamen |
| DXF (3DFACE, Polyface) | dokumentiert | AutoCAD, CAD-Pläne | Soll |
| glTF 2.0 | offen | moderne 3D-Werkzeuge | Soll: auch für die Darstellung nützlich |
| SketchUp (SKP) | proprietär, SDK frei | Veranstaltungstechnik, Planer | Soll: in der Branche sehr verbreitet; optional direkt über openskp, sonst über OBJ/glTF |
| Rhino (3DM) | openNURBS frei | Akustikberater | Kann |
| Punktwolke (E57, LAS) | offen | Laserscan, Photogrammetrie | Kann: nur als Referenz zum Nachmodellieren |

**Datenquellen für Bestandssäle:** BIM- oder CAD-Pläne vom Betreiber oder Architekten, Grundriss plus Schnitt mit manueller Extrusion, Laserscan bzw. Smartphone-LiDAR als Vorlage. Ein einfacher integrierter Modellierer (Quader, Extrusion von freien Grundrissen mit einzeln verschiebbaren Ecken, Rang/Balkon als Vorlage) ist deshalb sinnvoll, auch wenn er kein vollwertiges CAD ersetzt. Der Grundriss lässt sich aus einem 2D-Plan im Format DXF übernehmen oder darin nachzeichnen. Die Fläche, auf die ein Teil kommt, lässt sich im Grundriss, im Längsschnitt oder im 3D-Bild anklicken und ist dort hervorgehoben. Der Nullpunkt liegt auf der Mittellinie des Hauptsaals an der Stirnwand, im Normalfall also in Bühnenmitte, und lässt sich mit der Maus und in den Eigenschaften verschieben.

## Inputdaten: Lautsprecher

Die EASE-Focus-Datenbank ist für eine eigene Applikation nicht direkt nutzbar. GLL ist ein proprietäres AFMG-Format: EASE Focus ist für Endnutzer gratis, weil die Hersteller Lizenzgebühren zahlen und ihre GLLs per Autorisierungsdatei freischalten lassen ([AFMG](https://afmg.eu/en/node/390)). Eine offene Spezifikation für fremde Leseprogramme gibt es nicht; ein Zugang wäre nur über eine Kooperation mit AFMG denkbar.

**Benötigte Daten je Lautsprecher:**

- Richtcharakteristik als Ballon (Azimut × Elevation), idealerweise komplex (Betrag und Phase), Messdaten mit 5° oder feiner; intern auf 2,5° und Terzbänder von 20 Hz bis 10 kHz umgerechnet
- Bezugspunkt der Messung (akustisches Zentrum) und Gehäusegeometrie
- Empfindlichkeit (dB SPL bei 1 W/1 m bzw. 2,83 V), maximaler Pegel, Frequenzgang auf Achse
- Bei Line-Arrays: Elementgeometrie, zulässige Splay-Winkel, Rigging-Grenzen
- Optional: Impedanz, Gewicht, Filter/Presets

| Format | Offenheit | Inhalt | Vorschlag |
| --- | --- | --- | --- |
| [CLF](http://www.clfgroup.org/index.htm) (CF1/CF2) | offen, herstellerunabhängig | Ballon in Betrag, Empfindlichkeit, Spezifikationen; auch in ODEON und CATT nutzbar | Kann: sobald die Formatbeschreibung verfügbar ist. Nach Auskunft der CLF-Gruppe (Dezember 2026) ist das nicht absehbar |
| [SOFA / AES69](https://www.mathworks.com/help/audio/ref/audio.sofa.freefielddirectivitytf.html), Konventionen FreeFieldDirectivityTF und GeneralFIR | offener AES-Standard | komplexe Übertragungsfunktionen oder Impulsantworten je Richtung; nötig ist eine volle Kugel | Muss: bestes offenes Format für phasenrichtige Simulation |
| [XLD](https://www.afmg.eu/sites/default/files/2024-03/Loudspeaker%20Data%20Format%20XLD_0.pdf) | dokumentiertes Textformat | Positionen, Ausrichtung, Delay, Terz-EQ einer ganzen Anlage, exportierbar aus EASE Focus | Kann: Anlagen aus EASE Focus übernehmen |
| GLL / XGLC | proprietär, lizenziert | vollständige Systembeschreibung | nicht vorgesehen (festgelegt: nur offene Formate) |
| Eigenes Messformat (CSV) | eigen | Pegel und wahlweise Phase je Terzband aus eigenen Messungen oder Datenblättern, als zwei Messrunden (horizontal und vertikal) oder volle Kugel. Bei zwei Runden werden die Richtungen dazwischen geschätzt: beim Genelec 8030B bis 60° neben der Achse meist unter 1 dB Abweichung, bei 2,5 kHz bis 3 dB | Soll: Import für eigene Messungen und Datenblätter |

**Datenquellen:** Messdaten von Herstellern als SOFA oder CSV, später eventuell CLF-Dateien; Rohdaten auf Anfrage bei Herstellern (viele messen ohnehin komplex für GLL); eigene Messungen mit Drehteller und Messsoftware; Richtcharakteristiken natürlicher Quellen (Sprecher, Instrumente) aus offenen Datenbanken im SOFA-Format, z. B. von der TU Berlin ([arXiv](https://arxiv.org/html/2307.02110v1)).

Rechtlicher Hinweis: GLL-Dateien nicht entschlüsseln oder nachbauen. Herstellerdaten in offenen Formaten werden genutzt, aber nicht mit der Software verteilt (siehe Umgang mit Herstellerdaten).

## Inputdaten: Materialien

Die Materialdaten bestimmen die Genauigkeit stärker als der Algorithmus. Jedes Material braucht daher neben den Zahlen auch eine Herkunftsangabe, damit Nutzer die Verlässlichkeit einschätzen können.

**Datenfelder je Material:**

- Absorptionsgrad α je Terzband, gemessen nach ISO 354; liegen nur Oktavwerte vor (meist 63 Hz–8 kHz), gilt jeder Wert für die drei Terzen seines Oktavbands, und die Herkunft wird als „aus Oktaven übertragen“ vermerkt
- Streugrad s je Terzband nach ISO 17497-1 (Oktavwerte wie beim Absorptionsgrad übertragen); fehlt er, Default nach Oberflächentyp (z. B. 0,05 glatt, 0,3–0,7 Publikum)
- Optional Einzahlwerte αw und Absorberklasse nach ISO 11654, nur zur Anzeige
- Zustand: besetzt/unbesetzt (Publikum, Gestühl), im Projekt je Publikumsfläche wählbar und damit als Variante vergleichbar
- Herkunft: Quelle, Messnorm, Montageart (z. B. Wandabstand), Datum

| Quelle | Inhalt | Lizenz / Zugang | Eignung |
| --- | --- | --- | --- |
| [PTB-Absorptionsgrad-Datenbank](https://www.ptb.de/cms/ptb/fachabteilungen/abt1/fb-16/ag-163/absorption-coefficient-database.html) | große Sammlung α und teils s in Oktaven, Excel | frei nutzbar, nicht mehr gepflegt | Grundstock der Startdatenbank |
| [pyroomacoustics Materials](https://pyroomacoustics.readthedocs.io/en/stable/pyroomacoustics.materials.database.html) | typische Baustoffe, Publikum, Bestuhlung | Open Source (MIT) | Ergänzung, maschinenlesbar |
| Herstellerdatenblätter (Akustikplatten, Vorhänge, Gestühl) | geprüfte Werte nach ISO 354 | je Produkt vom Hersteller; Import durch den Nutzer | für konkrete Planungen |
| Fachliteratur (z. B. Vorländer, Beranek, Fasold/Veres) | Tabellenwerte, Publikum je Sitzart | Buch, Zahlen abtippen erlaubt, Quelle angeben | Publikum und Konzertsäle |
| [openMat](https://infoscience.epfl.ch/record/188603/files/Schroder_et_al_openMat_DAGA2013.pdf) | Vorschlag für ein offenes Materialformat mit Metadaten | offen | Vorlage für das eigene Datenschema |
| Kommerzielle Bibliotheken (ODEON, EASE, CATT) | umfangreich, gepflegt | an Lizenz gebunden | nicht übernehmen |

Vorschlag: eigenes JSON-Schema angelehnt an openMat, Import aus CSV/Excel, Startdatenbank aus PTB plus pyroomacoustics mit sauberem Quellenvermerk je Eintrag.

### Umgang mit Herstellerdaten

Lautsprecher- und Materialdaten von Herstellern werden in der Software ausdrücklich genutzt. Sie sind aber nicht Teil des Quellcodes, werden nicht ins Repository eingecheckt und nicht mit der Software verteilt. Der Nutzer importiert sie selbst.

- **Import:** Importfunktionen für Lautsprecher (SOFA, XLD, eigene Messdaten und Datenblätter als CSV) und Materialien (CSV/Excel nach dem eigenen Datenschema). Der Nutzer bezieht die Dateien selbst beim Hersteller. Viele Datensätze lassen sich in einem Schritt aus ZIP-Dateien oder Ordnern übernehmen. In der Datenbank sind sie als Baum geordnet, durchsuchbar und löschbar.
- **Speicherort:** eine Benutzerdatenbank je Benutzer außerhalb des Programmordners, getrennt von der mitgelieferten offenen Startdatenbank (PTB, pyroomacoustics, eigene Messungen).
- **Herkunft:** jeder importierte Datensatz speichert Hersteller, Originaldatei, Version und Importdatum.
- **Projektdateien:** enthalten eine Kopie der verwendeten Daten, damit Ergebnisse reproduzierbar bleiben. Wer ein Projekt weitergibt oder auf die Web-Plattform lädt, gibt diese Daten mit; die Applikation weist beim Export darauf hin. Auf der Web-Plattform gibt es dafür ein eigenes Recht „ansehen“: Es zeigt nur die 3D-Ansicht und erlaubt kein Herunterladen der Projektdatei.
- **Entwicklung:** Herstellerdaten dürfen während der Entwicklung verwendet und lokal gespeichert werden, z. B. für Tests. Sie liegen in einem Ordner, den `.gitignore` ausschließt. Tests, die solche Daten brauchen, werden übersprungen, wenn die Daten fehlen; Repository und automatische Builds nutzen nur offene oder selbst erzeugte Testdaten.
- **GLL:** bleibt ausgenommen, weil das Format verschlüsselt und nicht offen spezifiziert ist. Messdaten lassen sich beim Hersteller anfragen und als SOFA oder CSV importieren.

## Ergebnisse und Kennwerte

Die Applikation liefert Mappings über Publikumsflächen, Detailauswertungen je Hörplatz und einen Report. Die Kennwerte folgen den einschlägigen Normen, damit sie mit Messungen vergleichbar sind.

| Kennwert | Norm | Darstellung | Priorität |
| --- | --- | --- | --- |
| SPL direkt und gesamt, A/Z-bewertet, je Band | – | Mapping, Frequenzgang je Platz | Muss |
| Nachhallzeit T20, T30, EDT | ISO 3382-1/-2 | Diagramm je Band, Mapping | Muss |
| Klarheitsmaß C50, C80, Deutlichkeit D50 | ISO 3382-1 | Mapping | Muss |
| Sprachübertragungsindex STI | IEC 60268-16 | Mapping, inkl. Störgeräusch und Maskierung. Eingabe von Sprachpegel und Störgeräusch, dieses als Grenzkurve (NR) oder je Oktave | Muss |
| Impulsantwort, Energie-Zeit-Kurve, Reflektogramm | – | Diagramm je Platz | Muss |
| Schwerpunktzeit Ts, Stärkemaß G | ISO 3382-1 | Mapping | Soll |
| Seitenschallgrad LF, IACC | ISO 3382-1 | je Platz | Kann |
| Echo-Kriterium, Flatterechos, Ankunftszeitdifferenzen | – | Warnung im Mapping | Soll |
| Auralisation (Mono, binaural) | – | WAV-Export, Abhören | Kann |

**Exporte:** PDF-Report, Mappings als PNG, Rohdaten als CSV, Impulsantworten als WAV oder SOFA (Konvention SingleRoomSRIR). SimpleFreeFieldHRIR ist das Importformat für Außenohrdaten (HRTF) beim Anhören.

### Darstellungsformen

Ergebnisse werden in 3D und 2D gezeigt: 3D zum Verstehen von Raum und Anlage, 2D zum genauen Ablesen und für Reports. Alle Ansichten greifen auf dieselben Ergebnisdaten zu und bleiben synchron (Auswahl eines Hörplatzes markiert ihn überall).

| Darstellung | Inhalt | Wofür | Priorität |
| --- | --- | --- | --- |
| 3D-Raummodell mit überlagertem Mapping | Kennwert als Farbe direkt auf den Publikumsflächen im Raummodell, dazu Lautsprecher mit Ausrichtung. Die Karte liegt wahlweise auf dem Boden (Vorgabe) oder in Ohrhöhe mit einstellbarer Deckkraft | Überblick, Abstimmung mit Technikern und Betreibern | Muss |
| 2D-Mapping je Publikumsfläche | Draufsicht bzw. abgewickelte Ansicht von Parkett, Rängen und Balkonen, maßstäblich mit Raster und Bemaßung. Lautsprecher stehen als Nummern darin, die Namen in einer Legende; Hörplätze tragen Buchstaben, überall dieselben | Genaues Ablesen, Report | Muss |
| Diagramme je Hörplatz | Frequenzgang, Impulsantwort, Energie-Zeit-Kurve, Reflektogramm, Nachhallzeit über Terzband. Sie erscheinen beim Anklicken unter dem 3D-Bild und laufen bei Änderungen mit. Heranholen, verschieben und Achsen einstellen gehen in Diagrammen und Karten direkt im Bild. Das Reflektogramm zeigt Pegel wahlweise relativ zum Direktschall. Mehrere Plätze stehen gemeinsam in einem Diagramm, höchstens 16 und wählbar | Detailanalyse einzelner Plätze | Muss |
| Publikumsflächen im Vergleich | Frequenzgang und Nachhallzeit je Fläche (Median und Streubereich der Plätze), Verteilung einer Größe je Fläche und für alle zusammen, nach Quadratmetern gewichtet. Dazu eine gemeinsame Karte mit einer Farbskala. Einzelne Flächen abwählbar, ohne gespeicherte Gruppen | Gleichmäßige Versorgung von Parkett, Rang und Balkonen beurteilen | Soll |
| Schnittebene durch das Raumvolumen | Frei verschiebbare horizontale oder vertikale Ebene mit Schalldruckpegel, besonders für den Bassbereich (Raummoden, Subwoofer-Interferenz). Schon beim Anlegen ist im 3D-Bild zu sehen, wo sie den Raum schneidet. Sie hält einen einstellbaren Abstand zu allen Flächen, voreingestellt so viel, wie Nachhall und Kennwerte brauchen | Bassplanung, Moden sichtbar machen | Muss |
| Reflexionspfade in 3D | Spiegelquellen-Pfade von einem Lautsprecher zu einem Hörplatz, filterbar nach Ordnung, Laufzeit und Pegel. Für einen oder alle Hörplätze zugleich; ein Klick im Reflektogramm hebt den Weg im Saal hervor | Ursachen von Echos und Klangverfärbung finden | Soll |
| Lautsprecher-Richtcharakteristik | 3D-Ballon am Lautsprecher und Polardiagramme je Terzband, der Ballon mit der Maus drehbar; Richtdiagramm (Pegel über Frequenz und Winkel) horizontal, vertikal oder beides | Auswahl und Ausrichtung prüfen | Soll |
| Animation der Wellenausbreitung | Schalldruck des wellenbasierten Teils über die Zeit in einer Schnittebene, als Video exportierbar (animiertes GIF) | Erklären und Präsentieren | Kann |

### Mappings im Detail

- **Größe:** wählbar aus SPL (Direkt- oder Gesamtschall), STI, C50, C80, D50, T20, T30, EDT, Ts, G, LF, Sprachpegel, Echo-Kriterium und Ankunftszeit des Direktschalls (für Delay-Abgleich).
- **Frequenz:** einzelnes Terzband, frei gewählter Bandbereich oder breitbandig, A- oder Z-bewertet.
- **Auflösung:** Rasterweite in Stufen wählbar: 2 m, 1 m, 0,5 m, 0,25 m und 0,1 m als feinste Stufe. Grobe Stufen dienen als schnelle Vorschau beim Verschieben von Lautsprechern (dafür gilt die 1-s-Vorgabe), feine Stufen für Detailbereiche und den Report. Bei feinen Stufen rechnen Reflexionen und Nachhall entsprechend länger; der Fortschritt wird angezeigt. Die Auswahl steht beim Rechnen und nennt die Zahl der Plätze. Vor Rechnungen, deren Ergebnisse den Arbeitsspeicher füllen könnten, fragt die Applikation nach.
- **Farbskala:** automatisch skaliert (Vorgabe) oder fest, stufig (z. B. 3-dB-Stufen) oder stufenlos; Legende immer mit Einheit und Frequenzangabe.
- **Autoskalierung:** Bereich und Stufenbreite richten sich nach den Werten der Karte, damit kleine wie große Unterschiede gleich gut erkennbar sind. Vorgabe sind höchstens 20 Farbstufen mit runden Grenzen, einstellbar bis 40. Unterschiede unterhalb der Rechengenauigkeit werden nicht aufgespreizt, einzelne Ausreißer dehnen die Skala nicht: Werte außerhalb zeigt die Legende mit offenen Enden („< x“, „> y“), Minimum und Maximum in der Statistik bleiben die echten Werte. Karten derselben Größe, die nebeneinander oder im selben Report stehen, erhalten automatisch eine gemeinsame Skala. Reiner Direktschall und Gesamtpegel (mit Reflexionen und Nachhall) gelten dabei als zwei Größen, damit beide Karten lesbar bleiben. Je Größe abschaltbar, z. B. für feste Grenzen über mehrere Projekte hinweg.
- **Farbschemata:** vordefinierte Skalen zur Auswahl, darunter kontrastreiche Regenbogenskalen (z. B. Jet, Turbo), die feine Pegelunterschiede gut trennen, und Skalen, die auch bei Farbsehschwäche lesbar sind (z. B. Viridis, Cividis). Eigene Skalen lassen sich definieren, als Farben an frei wählbaren Werten oder Stufen; sie werden je Benutzer gespeichert und im Projekt mitgespeichert, damit Reports gleich aussehen. Standard ist Turbo; in den Einstellungen lässt sich eine andere Standardskala wählen.
- **Isolinien und Zielbereiche:** Isolinien zuschaltbar; Zielwerte markieren, z. B. Abdeckung innerhalb ±3 dB vom Ziel-SPL oder STI unter 0,5 schraffiert.
- **Toleranzband:** ein Bereich um einen Zielwert wird einheitlich in einer wählbaren Farbe dargestellt, z. B. Ziel-SPL ±3 dB. Das Ziel ist ein fester Wert oder folgt dem Mittel oder Median der Karte. Obere und untere Grenze sind getrennt einstellbar (z. B. −3/+1 dB). Werte außerhalb behalten die Farbskala oder werden wahlweise je in einer eigenen Farbe für „zu leise“ und „zu laut“ gezeigt. Das funktioniert für jeden Kennwert, die Legende zeigt das Band mit seinen Grenzen, und der Anteil der Fläche im Band erscheint in der Statistik. Bei automatischer Skalierung werden die Grenzen des Bands zu Stufengrenzen.
- **Statistik je Fläche:** Minimum, Maximum, Mittelwert, Standardabweichung, Anteil der Fläche im Zielbereich und Histogramm. Über mehrere Flächen zählt jeder Platz mit seinen Quadratmetern, damit verschiedene Raster das Ergebnis nicht verschieben.
- **Abfrage:** Wert an jedem Punkt per Mausklick bzw. Hover, mit Koordinaten, im Saal ebenso wie in Karten und Diagrammen.
- **Varianten:** Differenz-Mapping zwischen zwei Varianten (z. B. mit und ohne Vorhang) mit eigener, symmetrischer Farbskala. Mehrere Varianten stehen auf Wunsch nebeneinander, welche, ist wählbar.
- **Anteile:** einzelne Lautsprecher oder Gruppen ein- und ausschalten (Solo/Stumm), um ihren Beitrag zu sehen. Im Projektbaum lassen sie sich in Ordner legen und gemeinsam schalten; an der Rechnung ändern Ordner nichts.

### Bedienung der 3D-Ansicht

- **Navigation:** Drehen, Verschieben und Zoomen zum Mauszeiger, auch ohne mittlere Maustaste; Belegung der mittleren Taste und Richtung des Mausrads einstellbar, mit der Umschalttaste zoomt es in kleinen Schritten; Standardansichten (oben, vorne, seitlich); Blick von einem gewählten Hörplatz aus.
- **Sichtbarkeit:** Materialschichten einzeln ausblenden oder transparent schalten, z. B. Decke und Seitenwände, um ins Innere zu sehen. Zusätzlich lässt sich der ganze Raum ab einer einstellbaren Höhe durchsichtig schalten, damit Dachkonstruktionen die Sicht nicht verdecken.
- **Lautsprecher:** Abstrahlkegel (−6-dB-Grenze) und Zielpunkt einblendbar; Verschieben und Ausrichten direkt im Modell, das Direktschall-Mapping folgt in unter 1 s.
- **Gehäuse:** Lautsprecher stehen mit ihren Außenmaßen oder als importiertes 3D-Modell (GLB, glTF, OBJ, DXF, SKP) maßstäblich im Bild; ohne Angaben steht ein Symbol. Das Gehäuse dient nur der Darstellung und ändert keine Ergebnisse.
- **Abfrage:** Klick auf eine Fläche zeigt Material und Kennwerte; Abstände im Modell messen.
- **Aktualität:** Direktschall wird sofort neu gerechnet; Reflexionen, Nachhall und Bassbereich nur auf Anforderung. Ergebnisse, die nach einer Änderung nicht mehr zum Modell passen, werden sichtbar als veraltet gekennzeichnet. Raster und Genauigkeit zählen nicht dazu, sie stehen beim Ergebnis.

### Report, Bild- und 3D-Export

- **Report:** Vorlage mit Projekt- und Raumdaten, Lautsprecherliste (Typ, Position, Ausrichtung, Pegel, Delay, EQ), Materialliste mit Quellen, Mappings mit Legende, Kennwerte-Tabelle je Hörplatz, Vergleich der Publikumsflächen, sobald mindestens zwei gleich gerechnet sind, sowie den Annahmen und Grenzen der Simulation; Deutsch oder Englisch.
- **Bilder:** Mappings, Diagramme und 3D-Ansichten als PNG in wählbarer Auflösung (150, 300 oder 600 dpi), als SVG oder PDF.
- **3D-Modell:** Export als glTF mit dem Mapping als Farbtextur; dieses Format nutzt auch die Web-Plattform.
- **Web-Plattform:** zeigt 3D-Modell mit Mappings, 2D-Mappings, Diagramme und Reports hochgeladener Projekte an, ohne neu zu rechnen. Für 2D-Mappings, Diagramme und Detailauswertungen reicht vorerst der Report als PDF (entschieden am 31.12.2026). Die Desktop-Applikation legt ihn je Variante der hochgeladenen Datei bei; herunterladen darf ihn, wer auch die Projektdatei herunterladen darf, denn er nennt Absorptionsgrade.

## Bedienung und Zugänglichkeit

Die Vorgaben gelten für die Desktop-Applikation, sinngemäß auch für die Web-Plattform. Leitgedanke: Kein Bedienfehler darf unbemerkt zu einem falschen Ergebnis führen, und keine Arbeit darf unbemerkt verloren gehen. Die Prioritäten sind Vorschläge.

### Einstieg und Hilfe

| Vorgabe | Priorität |
| --- | --- |
| Ein leeres Projekt zeigt die ersten Schritte: Beispielsaal öffnen, Modell importieren, einfachen Saal anlegen, zuletzt geöffnete Projekte | Soll |
| Ist „Rechnen“ gesperrt, steht daneben, was noch fehlt | Muss |
| Neue Lautsprecher und Hörplätze liegen nebeneinander, nicht übereinander | Soll |
| Menü Hilfe mit Anleitung, Fehlerbericht und Versionsangabe | Soll |
| Beim gewählten Verfahren steht, was sein Ergebnis aussagt und wann es sich eignet; bei der gewählten Kenngröße, was sie bedeutet und welche Werte üblich sind. Zielgruppe sind Techniker, die nicht täglich mit Raumakustik zu tun haben | Soll |
| Kurzerklärungen gibt es auch an Tabellenköpfen und Auswahllisten per Maus, alle zusammen im Menü Hilfe, damit sie ohne Maus erreichbar sind. Dort zeigen Bilder, welche Töne und welcher Teil des Schalls in jedem Verfahren stecken | Soll |
| Bauen und Rechnen sind getrennte Modi im Hauptfenster, umschaltbar in einer Werkzeugleiste. Dort steht auch, welche Variante gezeigt wird. Jeder zeigt nur seine Bereiche und Befehle; was zum anderen Modus gehört, bleibt im Projektbaum ausgegraut sichtbar. Weitere Modi sind möglich. Beim Rechnen sind die Maße des Raums einsehbar, mit Verweis auf den Baumodus | Soll |
| Die Fensteraufteilung bleibt bis zum nächsten Start erhalten und lässt sich zurücksetzen | Soll |

### Eingaben und Import

| Vorgabe | Priorität |
| --- | --- |
| Jede Pegelangabe nennt Bezug und Bewertung. Der Pegel eines Lautsprechers mit einfachem Muster wird als Summenpegel in dB(A) in 1 m eingegeben, nicht als Pegel je Terz | Muss |
| Zahlenfelder nehmen Komma und Punkt als Dezimalzeichen an, unabhängig von der Systemsprache | Muss |
| Das Mausrad ändert nur Felder, die der Nutzer vorher angeklickt hat | Muss |
| Nennt eine Modelldatei keine Längeneinheit, fragt der Import danach. Nach jedem Import stehen die Maße des Saals da, damit eine falsche Einheit auffällt | Muss |
| Einfache Säle lassen sich ohne 3D-Modell aus Maßen und Teilen bauen, mit Zahlen oder mit der Maus. Dabei rasten die Maße auf einem abschaltbaren Raster mit einstellbarer Weite ein, voreingestellt 0,1 m | Soll |
| Beim erneuten Import eines Modells lassen sich die Materialien gleichnamiger Schichten übernehmen | Soll |
| Material- und Lautsprecherlisten sind durchsuchbar, nach Hersteller oder Kategorie geordnet und bleiben mit über 1.000 Einträgen übersichtlich. Findet die Suche nichts, steht das da | Soll |
| Ein Sammelimport zeigt den Fortschritt, lässt sich abbrechen und nennt am Ende, was aufgenommen, übergangen oder fehlerhaft war | Soll |
| Gehäusedaten für viele Lautsprecher lassen sich in einem Zug importieren und werden den Lautsprechern der Datenbank zugeordnet. Nur eindeutige Treffer zählen, der Rest wird genannt | Soll |
| Ein Rechtsklick auf eine Überschrift im Projektbaum bietet an, dort ein neues Element einzufügen, ein Rechtsklick auf ein Element die Befehle, die dort sinnvoll sind: ausschneiden, kopieren, einfügen, verdoppeln, umbenennen und löschen, bei Temperatur und Feuchte das Ändern der Werte. Kopiertes lässt sich auch in andere Varianten und Projekte einfügen. Die üblichen Befehle stehen auch im Menü Bearbeiten | Soll |

### Rechnen und Meldungen

| Vorgabe | Priorität |
| --- | --- |
| Lautsprecher, Hörplätze und Flächen, die nicht ganz im Raum liegen, sind markiert; vor dem Rechnen fragt die Applikation nach | Muss |
| Lange Rechnungen laufen im Hintergrund, lassen sich abbrechen und zeigen den laufenden Schritt, bei Strahlen und Wellen mit Prozentangabe | Muss |
| Alle Orte und alle Verfahren lassen sich auf einmal rechnen, etwa über Nacht. Fragen kommen vor dem Start, ein Fehler hält die übrigen Rechnungen nicht auf und steht am Ende, der Rechner bleibt solange wach | Soll |
| Fehlermeldungen sagen in der Sprache des Nutzers, was los ist, welches Objekt betroffen ist und wie es weitergeht. Was eine Rechnung oder Karte unmöglich macht, etwa das Stärkemaß G bei mehreren Lautsprechern, melden sie vor deren Beginn | Muss |
| Jede Eingabe zeigt sofort eine Wirkung. Dauert die Arbeit länger, etwa beim Wechsel der Karte, beim Import, beim Öffnen oder beim Programmstart, steht da, was gerade geschieht | Muss |
| Beim Wechsel zwischen Kenngrößen und Terzen einer schon gerechneten Karte bleibt das Warten kurz: unter 0,2 s, denn alle Kenngrößen entstehen gleich bei der Rechnung | Soll |
| Bei veralteten Ergebnissen steht, wie sie sich erneuern lassen. Ein Ergebnis, alle veralteten oder alle lassen sich mit ihren bisherigen Einstellungen direkt neu berechnen | Soll |

### Speichern und Sicherung

| Vorgabe | Priorität |
| --- | --- |
| Ungespeicherte Änderungen werden mindestens alle 2 Minuten und nach jeder fertigen Rechnung gesichert, ohne die Arbeit zu unterbrechen | Muss |
| Nach einem Absturz bietet der nächste Start die Sicherung an. Die Projektdatei bleibt unverändert, bis der Nutzer selbst speichert | Muss |
| Ist keine Sicherung möglich, bleibt eine Warnung sichtbar | Muss |
| Wurde die Projektdatei inzwischen anderswo geändert, fragt das Speichern nach, statt sie zu überschreiben | Muss |
| Das Speichern wird mit dem Speicherort bestätigt. Dauert Öffnen oder Speichern länger, stehen Größe und Verlauf da | Soll |
| Zum Weitergeben lässt sich ein Projekt auch ohne Rechenergebnisse speichern, damit die Datei klein bleibt. Sie enthält eine Liste der Rechnungen mit ihren Einstellungen, der Empfänger startet sie mit einem Klick. Das geöffnete Projekt behält seine Ergebnisse | Soll |
| Kopie zum Weitergeben und Hochladen wahlweise mit Karten und Kennwerten, aber ohne die Rohdaten (Impulsantworten, Kurven) der Publikumsflächen und Schnittebenen. Beim Hochladen ist das die Vorgabe. Hörplätze bleiben vollständig | Soll |
| Rechenzeit und Speicherbedarf sind je Ergebnis und für das ganze Projekt samt Varianten zu sehen | Soll |
| Vor endgültigem Löschen und vor dem Verwerfen ungespeicherter Änderungen fragt die Applikation nach | Muss |

### Zugänglichkeit

Maßstab sind die Web Content Accessibility Guidelines (WCAG) 2.2, Stufe AA, soweit sie sich auf eine Desktop-Applikation übertragen lassen.

| Vorgabe | Priorität |
| --- | --- |
| **Tastatur:** Jede Funktion ist ohne Maus erreichbar. Die Tab-Taste folgt der Leserichtung, bleibt nirgends hängen, und das aktive Feld ist sichtbar hervorgehoben. Ausrichten per Maus hat immer auch eine Zahleneingabe | Soll |
| **Tastenkürzel:** Kurzbuchstaben sind je Menü eindeutig. Tasten ohne sichtbare Beschriftung oder Dokumentation lösen nichts aus | Soll |
| **Kontrast:** Text mindestens 4,5:1, große Schrift und Bedienelemente mindestens 3:1, im hellen wie im dunklen Farbschema | Soll |
| **Farbe:** Warnungen und Zustände sind nie nur an der Farbe erkennbar, sondern auch am Text oder Symbol. Für Karten gibt es Farbskalen für Farbsehschwäche (siehe Mappings im Detail) | Muss |
| **Farbschema und Schriftgröße** folgen dem Betriebssystem, auch bei einem Wechsel im Betrieb. 3D-Ansicht und Diagramme bleiben hell, damit sie wie im Report aussehen | Soll |
| **Große Schrift:** Bei 1,5-facher Schriftgröße ist nichts abgeschnitten und alles bedienbar | Soll |
| **Bildschirmleser:** Jedes Eingabefeld und jede Schaltfläche hat einen aussagekräftigen Namen | Soll |

## Nichtfunktionale Anforderungen

| Bereich | Anforderung (Vorschlag) |
| --- | --- |
| Rechenzeit | Direktschall-Mapping bei Änderung eines Lautsprechers < 1 s; volle Hybridsimulation eines Saals mit 2.000 Flächen < 10 min auf einem aktuellen Desktop-PC |
| Genauigkeit | Abweichung zu BRAS-Referenzszenen bzw. Messungen: T30 innerhalb 1 JND (5 %), C80 innerhalb 1 dB, STI innerhalb 0,03 – als Zielwerte, nicht als Garantie |
| Plattform | Desktop: Windows, macOS (inkl. Apple Silicon) und Linux als Muss; Web-Plattform: aktuelle Browser |
| Hardware | Läuft ohne GPU; GPU-Beschleunigung optional und herstellerunabhängig (NVIDIA, AMD, Intel, Apple). Prozessor und Grafikkarte rechnen gleichzeitig, wo sich Aufgaben trennen lassen |
| Reproduzierbarkeit | Gleicher Startwert und gleiche Eingabe liefern auf demselben Rechenweg gleiche Ergebnisse; Prozessor, Grafikkarte und Python-Prototyp würfeln verschieden und stimmen im Rahmen der Streuung überein; Projektdatei enthält alle Eingaben inkl. Datenbank-Snapshot |
| Datenformate | Projekt- und Datenbankformate offen dokumentiert (JSON/HDF5), versioniert, mit Migrationspfad |
| Bedienung | Deutsch und Englisch, auch für die Anleitungen; Einheiten metrisch; Sprache, Farbschema, Maus und Nutzung der Grafikkarte gesammelt in einem Dialog Einstellungen; Vorgaben siehe Bedienung und Zugänglichkeit |
| Lizenz | Open-Source-Projekt; Lizenzwahl siehe Lizenz des Projekts |
| Betrieb Web-Plattform | Eigener Server; Docker-Container, HTTPS, Benutzerkonten mit Rechten je Projekt, zweiter Faktor (Einmalcodes) als Pflicht für die Verwaltung, dazu Notfallcodes bei verlorenem Handy, Projekte anlegen nur mit eigenem Recht, regelmäßige Backups der Projektdateien und Datenbank |

## Technologie und Architektur

Festgelegt: ein eigener Rechenkern in C++ mit Python-Anbindung, getrennt von der Oberfläche. Bestehende Open-Source-Werkzeuge dienen nur als Referenz beim Validieren. So ließ sich der Kern zuerst in Python prototypisch entwickeln und gegen BRAS validieren.

```text
Raumgeometrie (IFC, OBJ, DXF, glTF)   Lautsprecher (SOFA, CSV, XLD)   Materialien (alpha, s je Terzband)
                 \                            |                            /
                  +---------------- Projektmodell (JSON + HDF5) -----------+
                                              |
                     Eigener Rechenkern (C++20, Python-Anbindung)
        1 Direktschall | 2 Spiegelquellen | 3 Ray Tracing | 4 Wellenbasiert (FDTD, bis 250 Hz)
                                              |
                Auswertung (ISO 3382-1, STI nach IEC 60268-16, Mappings, Impulsantworten)
                                              |
        Desktop-Applikation (Qt; Windows, macOS, Linux)  --Upload-->  Web-Plattform (nur Anzeige)
```

Alle Eingaben landen in einem offenen Projektmodell. Die Desktop-Applikation rechnet alle vier Stufen mit dem eigenen Kern, auch den Bassbereich; die Web-Plattform zeigt hochgeladene Projekte nur an.

| Schicht | Empfehlung | Alternativen | Lizenz der Kernbausteine |
| --- | --- | --- | --- |
| Prototyp und Tests | Python mit NumPy/SciPy, pyroomacoustics als Vergleich | Julia, MATLAB | BSD, MIT |
| Rechenkern geometrisch (eigen) | C++20 mit Intel Embree (Strahl-Geometrie-Schnitte), oneTBB für Parallelisierung; Anbindung per pybind11; alle Bausteine laufen auf x86 und ARM (auch Apple Silicon) | pyroomacoustics, Pachyderm, I-Simpa nur als Vergleich | Apache 2.0 (Embree, oneTBB), BSD (pybind11) |
| Geometrie-Import | IfcOpenShell (IFC), ezdxf (DXF), eigene Leser für OBJ und glTF; SketchUp über OBJ- oder glTF-Export, optional direkt über openskp | Open CASCADE, Assimp | LGPL, MIT |
| Lautsprecher-/IR-Daten | netCDF/HDF5 für SOFA, sofar in Python; eigener CLF-Parser, falls das Format verfügbar wird | libmysofa (nur HRTF-Konventionen) | BSD, MIT |
| Rechenkern wellenbasiert (eigen) | Eigenes FDTD im Zeitbereich in C++ (CPU, oneTBB); GPU später auf demselben Weg wie beim Ray Tracing (siehe Plattformen); kein CUDA | PFFDTD, openCFS, edg-acoustics nur als Vergleich | eigener Code |
| Oberfläche Desktop | Qt 6 mit VTK über PySide6 (festgelegt) | Tauri + Three.js | LGPL, BSD |
| Web-Plattform (Austausch, Betrachter) | TypeScript, React, Three.js; Backend in Python (z. B. FastAPI) mit PostgreSQL; rechnet selbst nicht (Vorschlag); Betrieb auf eigenem Server als Docker-Container | CHORAS (TU Eindhoven) als Vorbild oder Basis | MIT |
| Projektformat | JSON für Struktur, HDF5 für Ergebnisse und Impulsantworten, gepackt und auf 10 Bit Nachkommastellen gerundet, damit große Projekte klein bleiben | SQLite | offen |

Festgelegt: Desktop-Applikation für Modellierung und Berechnung, verbunden mit einer Web-Plattform zum Austausch und Betrachten der Projekte. Die Desktop-Applikation lädt Projektdateien hoch und öffnet sie von dort; die Web-Plattform zeigt 3D-Modell, Mappings und Reports im Browser. An einem Projekt arbeitet immer nur eine Person: Sie reserviert es, andere können es ansehen und anfragen. Fehlen in einer Datei Änderungen aus einer neueren Fassung, nimmt der Server sie nicht an. Frühere Fassungen eines Projekts bleiben auf der Plattform erhalten und abrufbar.

**Vorgeschlagene Ausbaustufen:**

1. Prototyp in Python mit NumPy: Direktschall, Spiegelquellen, Ray Tracing, FDTD für den Bassbereich und Kennwerte; Validierung an analytischen Fällen, BRAS und im Vergleich mit pyroomacoustics und PFFDTD.
2. Portierung des Kerns nach C++20 (Embree, oneTBB); die Python-API bleibt. Kombination von wellenbasiertem und geometrischem Teil zu einer Breitband-Impulsantwort.
3. Datenbanken für Lautsprecher (SOFA, CSV; CLF optional) und Materialien in Terzbändern, mit Importern.
4. Desktop-Oberfläche (Qt) mit 3D-Ansicht, Lautsprecherplatzierung, Mappings und Report-Export; automatische Builds für Windows, macOS und Linux von Anfang an.
5. Web-Plattform zum Austausch und Betrachten von Projekten.
6. Ausbau: GPU-Beschleunigung, Line-Arrays, Auralisation.

### Plattformen

Windows, macOS und Linux sind realistisch, weil alle vorgesehenen Bausteine (Qt 6, VTK, Embree, oneTBB, IfcOpenShell) auf allen drei Systemen und auf Apple Silicon laufen. Drei Punkte erfordern Aufmerksamkeit:

- **Parallelisierung:** oneTBB statt OpenMP, weil der Standard-Compiler auf macOS OpenMP nicht mitliefert.
- **GPU:** kein CUDA, da es auf macOS nicht verfügbar ist. Im Team gibt es NVIDIA-, AMD- und Apple-GPUs, deshalb nutzt die GPU-Stufe wgpu: Es spricht die Karte unter Windows und Linux über Vulkan an, unter macOS über Metal. Auf der Karte läuft das Ray Tracing bei vielen Hörplätzen; vor jeder Rechnung vergleicht eine kurze Probe sie mit dem Prozessor. Die Nutzung ist abschaltbar, und ohne passende Karte rechnet der Prozessor. Als spätere Option vorgemerkt ist eine eigene Vulkan-Anbindung in C++ (macOS über MoltenVK), falls wgpu bei Tempo, Verteilung oder Pflege nicht genügt. Bis 250 Hz reicht die CPU-Variante (rund 5 Mio. Zellen im größten Saal); die GPU ist reine Beschleunigung.
- **Verteilung:** Installationspakete je System (Windows: MSI und ZIP; macOS: DMG; Linux: `.deb` und `.tar.gz`); für macOS ist eine Signierung über ein Apple-Entwicklerkonto nötig, sonst warnt das System beim Start.
- **Entwicklung und Tests:** Hauptentwicklung unter Windows und Linux mit NVIDIA-GPU. Automatische Builds prüfen alle drei Systeme ohne GPU; die GPU-Stufe auf AMD und Apple testen Team-Mitglieder mit diesen Rechnern vor jeder Ausbaustufe.

Automatische Builds und Tests auf allen drei Systemen (GitHub Actions) verhindern, dass ein System unbemerkt zurückfällt. Die Installationspakete für macOS entstehen ebenfalls dort, die für Windows und Linux auf dem Entwicklungsrechner.

### Lizenz des Projekts

Alle Bausteine, die mit der Applikation ausgeliefert werden, stehen unter freizügigen Lizenzen oder unter LGPL. Festgelegt ist GPL-3.0-or-later (SPDX: GPL-3.0-or-later); alle ausgelieferten Bausteine sind damit kompatibel.

| Baustein | Lizenz | Folge für das Projekt |
| --- | --- | --- |
| Intel Embree, oneTBB | Apache 2.0 | mit GPL-3.0 kompatibel, nicht mit GPL-2.0-only |
| pybind11, VTK, wgpu (Grafikkarte, optional; darin wgpu-native unter MIT oder Apache 2.0) | BSD | keine Einschränkung |
| Qt 6 mit PySide6, IfcOpenShell | LGPL-3.0 | dynamisch linken; Änderungen an diesen Bibliotheken offenlegen |
| NumPy, SciPy, h5py | BSD | keine Einschränkung |
| Web-Plattform: React, Three.js, FastAPI, SQLAlchemy | MIT | keine Einschränkung |
| Web-Plattform: PostgreSQL mit psycopg | PostgreSQL-Lizenz, LGPL-3.0 | eigener Container bzw. unverändert genutzt |
| Matplotlib | PSF-ähnlich | keine Einschränkung; optional für Karten, Diagramme und Report |
| sofar, ezdxf | MIT | keine Einschränkung; optional für SOFA bzw. DXF |
| manifold3d | Apache 2.0 | mit GPL-3.0 kompatibel, nicht mit GPL-2.0-only; optional für Baukasten und IFC-Import |
| SketchUp SDK | proprietär | nicht vorgesehen; Import über OBJ/glTF oder openskp |
| openskp | MIT | optional für SKP-Dateien, feste Version. Junges Projekt, Format per Reverse Engineering erschlossen: Rechtslage für das Projekt geklärt (31.12.2026) |
| Vergleichswerkzeuge (pyroomacoustics, PFFDTD, edg-acoustics) | MIT bzw. GPL-3.0 | nur in Tests genutzt, nicht ausgeliefert: keine Auswirkung |

Folgen der GPL-3.0-or-later: Weiterentwicklungen und abgeleitete Programme müssen ebenfalls unter der GPL offen bleiben; künftige GPL-Versionen können ohne Zustimmung aller Beitragenden übernommen werden; kommerzielle Nutzung bleibt erlaubt. Bausteine, die nur unter GPL-2.0-only stehen, dürfen nicht eingebunden werden. Jede Quelldatei bekommt einen Lizenzkopf (SPDX-Kennung), Beiträge Dritter werden über ein Developer Certificate of Origin (DCO) angenommen.

Datenbanken (Materialien, Lautsprecher) getrennt lizenzieren, z. B. unter CC BY 4.0 mit Quellenangabe je Eintrag. Herstellerdaten gehören nicht zu diesen Datenbanken und werden nicht mitverteilt (siehe Umgang mit Herstellerdaten). Diese Übersicht ersetzt keine Rechtsberatung.

## Validierung und Referenzdaten

Die Rechenkerne werden gegen öffentliche Referenzdaten getestet. Jede Stufe bekommt automatisierte Regressionstests.

| Referenz | Inhalt | Zweck | Lizenz und Ablage |
| --- | --- | --- | --- |
| Analytische Fälle | Quaderraum mit Spiegelquellen, Sabine/Eyring, einzelne Reflexion an unendlicher Platte | Unit-Tests der Kernalgorithmen | eigener Code, im Repository |
| [BRAS](https://depositonce.tu-berlin.de/items/38410727-febb-4769-8002-9c710ba393c4) (TU Berlin, RWTH Aachen) | Referenzszenen für Reflexion, Streuung und Beugung; Kleiner Saal Konzerthaus Berlin (2.350 m³) und Audimax TU Berlin (8.650 m³) mit Messung, 3D-Modell und Materialien (Absorption und Streugrad in Terzen 20 Hz–20 kHz); Quellen Dodekaeder, Genelec 8020 und QSC K8 | Hauptvalidierung der geometrischen Verfahren, alle Kennwerte nach ISO 3382-1 | CC BY-SA 4.0: darf ins Repository, geänderte Daten wieder unter CC BY-SA |
| [Nikolauskapelle Aachener Dom](https://zenodo.org/records/23312556) (FH Aachen) | Rund 3.050 m³, T ≈ 4,6 s; 46 Impulsantworten, Kennwerte in 29 Terzen, Sprachverständlichkeit, Positionen, kalibrierter Materialsatz inkl. besetztem Publikum, Vergleichsrechnungen mit ODEON und TREBLE; ohne 3D-Modell | Vergleich Messung – kommerzielle Simulation – eigene Simulation; STI; Abklingen im Bass (63–500 Hz) | CC BY 4.0: Repository |
| [TH Köln SRIR-Datenbank](https://zenodo.org/records/5031335) | Audiolab, Classroom, Audimax; Lautsprecher als Quelle; 3D-Modelle, keine Materialien | Direktschall und frühe Reflexionen einer Lautsprecherquelle | CC BY 4.0: Repository (Auswahl, Gesamtumfang 24 GB) |
| [ISOBEL Sound Field Dataset](https://zenodo.org/record/4501339) | 4 kleine Rechteckräume, Raster 32 × 32 auf 4 Höhen, 23.174 Impulsantworten, tieffrequente Quellen | Wellenbasierter Teil bis 250 Hz: Modenmuster und Pegelverteilung | CC BY 4.0: Download-Skript (39 GB) |
| Ergänzende Raum-Messungen | [Arvedi-Auditorium Cremona](https://zenodo.org/records/20098848), [Konzerthaus Detmold](https://zenodo.org/records/4007388), [BUT ReverbDB](https://speech.fit.vut.cz/software/but-speech-fit-reverb-database) (Hörsäle, nur bis 8 kHz), [Arni](https://zenodo.org/records/6985104) (variable Absorption), [dEchorate](https://zenodo.org/records/6576203) (annotierte Echos) | Ortsverteilung der Kennwerte, Wirkung von Absorptionsänderungen, Spiegelquellen | CC BY 4.0: Repository oder Download-Skript |
| [C4DM Octagon und Great Hall](https://isophonics.net/content/room-impulse-response-data-set.html) (Queen Mary London) | Octagon rund 9.500 m³; je 169 Impulsantworten auf einem Raster | Stichprobe nahe dem größten betreuten Saal | CC BY-NC-SA: nur lokal |
| [GRAP](https://depositonce.tu-berlin.de/items/version/155) | 35 virtuelle Raummodelle mit Impulsantworten und Hörtestdaten | Plausibilität und Wahrnehmung | CC BY-NC-SA: nur lokal |
| Lautsprecher-Richtcharakteristiken | [Aalto-Datensatz](https://zenodo.org/records/10255555) (Genelec 8030B, 8331A, Kugelstrahler), [Genelec 8030C](https://zenodo.org/records/21486919), QSC K8 aus BRAS | SOFA-Import, Interpolation, Direktschall einer PA-nahen Box | CC BY 4.0 bzw. CC BY-SA 4.0: Repository |
| Herstellerdaten | Messdaten und Datenblätter von PA-Lautsprechern, Line-Array-Elementen und Subwoofern; Materialdaten von Herstellern | Importe, PA-typische Richtcharakteristiken, realistische Materialien | nur lokal in `daten/hersteller/`, nie im Repository |
| Vergleichsrechnung | dieselben Modelle in pyroomacoustics und PFFDTD; dazu veröffentlichte Rechnungen mit ODEON und TREBLE (Nikolauskapelle) | Kreuzvergleich mit anderen Programmen | Ergebnisse lokal |
| Praxistest | Team von Veranstaltungstechnikern prüft jede Ausbaustufe an realen Sälen und Projekten | Bedienbarkeit, Plausibilität, Abnahme | – |

Eigene Messungen sind aus Budgetgründen vorerst nicht vorgesehen; die Validierung stützt sich auf veröffentlichte Messdaten.

- **Ablage:** Große Datensätze werden nicht eingecheckt, sondern per Download-Skript in einen lokalen Datenordner geladen (`$AKUFORA_DATEN/referenzdaten/`). Kleine Auszüge unter CC BY, CC BY-SA oder MIT dürfen mit Quellenangabe ins Repository. Daten mit Lizenz „nicht kommerziell“ und Herstellerdaten bleiben ausschließlich lokal.
- **Tests:** Tests mit nur lokal verfügbaren Daten (Herstellerdaten, nicht-kommerzielle Datensätze) überspringen sich, wenn die Daten fehlen. Die automatischen Builds laufen nur mit Daten, die mitverteilt werden dürfen.
- **Erfolgskriterium:** Abweichungen im Bereich der hörbaren Unterschiede (JND) bzw. im Streubereich des BRAS-Round-Robins, nicht exakte Gleichheit. Die Autoren von BRAS empfehlen die realen Räume wegen höherer Messunsicherheit nicht als direkte Referenz.
- **Kalibrierte Materialien:** Bei BRAS und der Nikolauskapelle sind die Materialwerte an die Messung angepasst. Sie prüfen das Rechenverfahren, nicht die Materialvorhersage; ein Kennwert, auf den kalibriert wurde, ist keine unabhängige Prüfung.
- **Lücke:** Für Säle über 10.000 m³ gibt es keinen offenen Datensatz mit Messung, Geometrie und Materialien. Dort wird mit Kennwertvergleichen an Messungen ohne Modell gearbeitet, das Modell entsteht aus Plänen oder Abmessungen.

## Abkürzungen, Formelzeichen und Kennwerte

### Raumakustische Kennwerte

| Kennwert | Bedeutung | Einheit | Norm |
| --- | --- | --- | --- |
| C50 | Klarheitsmaß für Sprache: Verhältnis der Schallenergie in den ersten 50 ms zur später eintreffenden Energie | dB | ISO 3382-1 |
| C80 | Klarheitsmaß für Musik: wie C50, Grenze bei 80 ms | dB | ISO 3382-1 |
| D50 | Deutlichkeit: Anteil der Schallenergie in den ersten 50 ms an der gesamten Energie | % bzw. 0–1 | ISO 3382-1 |
| EDT | Early Decay Time, Anfangsnachhallzeit: aus dem Abfall der ersten 10 dB auf 60 dB hochgerechnet | s | ISO 3382-1 |
| G | Stärkemaß: Pegel im Raum bezogen auf den Pegel derselben Quelle im Freifeld in 10 m Abstand | dB | ISO 3382-1 |
| IACC | Interaural Cross Correlation: Ähnlichkeit der Signale an beiden Ohren, Maß für Räumlichkeit | 0–1 | ISO 3382-1 |
| JND | Just Noticeable Difference: kleinster hörbarer Unterschied eines Kennwerts (z. B. 5 % bei T30, 1 dB bei C80) | – | ISO 3382-1 |
| LF | Seitenschallgrad: Anteil der früh seitlich eintreffenden Schallenergie | 0–1 | ISO 3382-1 |
| SPL | Sound Pressure Level, Schalldruckpegel; bezogen auf 20 µPa, A- oder Z-bewertet (dB(A), dB(Z)) | dB | – |
| STI | Speech Transmission Index, Sprachübertragungsindex: Sprachverständlichkeit von 0 (unverständlich) bis 1 (ideal) | 0–1 | IEC 60268-16 |
| T20, T30 | Nachhallzeit: Zeit für 60 dB Pegelabfall, hochgerechnet aus dem Abfall von −5 bis −25 dB (T20) bzw. −5 bis −35 dB (T30) | s | ISO 3382-1/-2 |
| Ts | Schwerpunktzeit: zeitlicher Schwerpunkt der Energie der Impulsantwort | ms | ISO 3382-1 |

### Formelzeichen

| Zeichen | Bedeutung | Einheit |
| --- | --- | --- |
| A | äquivalente Absorptionsfläche, Summe aus Fläche mal Absorptionsgrad | m² |
| α | Absorptionsgrad einer Fläche, je Frequenzband | 0–1 |
| α<sub>w</sub> | bewerteter Absorptionsgrad, Einzahlwert nach ISO 11654 | 0–1 |
| f | Frequenz; Terz- bzw. Oktavbänder nach IEC 61260 | Hz |
| f<sub>S</sub> | Schröder-Frequenz: Darüber überlagern sich so viele Raummoden, dass die geometrische Berechnung trägt | Hz |
| λ | Wellenlänge | m |
| s | Streugrad einer Fläche nach ISO 17497-1 | 0–1 |
| S | Fläche | m² |
| T | Nachhallzeit | s |
| V | Raumvolumen | m³ |

### Abkürzungen

| Abkürzung | Bedeutung |
| --- | --- |
| AES, AES69 | Audio Engineering Society; AES69 ist der Standard für das SOFA-Format |
| AFMG | Ahnert Feistel Media Group, Hersteller von EASE und EASE Focus |
| BEM | Boundary Element Method, Randelementmethode |
| BIM | Building Information Modeling, digitales Gebäudemodell |
| BRAS | Benchmark for Room Acoustical Simulation (TU Berlin, RWTH Aachen) |
| CF1, CF2 | Dateiformate des Common Loudspeaker Format |
| CLF | Common Loudspeaker Format, offenes Lautsprecher-Datenformat |
| CPU, GPU | Prozessor bzw. Grafikprozessor |
| CSV | Comma-Separated Values, Tabellen als Text |
| CUDA | Programmierschnittstelle für NVIDIA-GPUs (nicht verwendet) |
| DCO | Developer Certificate of Origin, Herkunftsbestätigung für Beiträge |
| DG | Discontinuous Galerkin, wellenbasiertes Rechenverfahren |
| DSP | Digital Signal Processor, Lautsprecher-Controller |
| DXF | Drawing Exchange Format, CAD-Austauschformat |
| E57, LAS | Dateiformate für Punktwolken aus Laserscans |
| EASE | Simulationssoftware von AFMG; EASE Focus ist die kostenlose Variante |
| EQ | Equalizer, Frequenzgangkorrektur |
| FDTD | Finite-Difference Time-Domain, wellenbasiertes Verfahren im Zeitbereich |
| FEM | Finite-Elemente-Methode |
| GLL, XGLC | proprietäre Lautsprecher-Datenformate von AFMG |
| glTF | GL Transmission Format, offenes 3D-Austauschformat |
| GPL, LGPL | GNU General Public License bzw. Lesser GPL |
| GRAP | Ground Truth on Room Acoustical Analysis and Perception (TU Berlin) |
| HDF5 | Hierarchical Data Format, Dateiformat für große Datenmengen |
| HRTF | Head-Related Transfer Function, Übertragungsfunktion des Kopfes für binaurales Hören |
| IEC | International Electrotechnical Commission |
| IFC | Industry Foundation Classes, offenes BIM-Format (ISO 16739) |
| ISO | International Organization for Standardization |
| JSON | JavaScript Object Notation, strukturiertes Textformat |
| MIT, BSD, MPL, Apache 2.0 | freizügige Open-Source-Lizenzen |
| MoSCoW | Priorisierung nach Muss, Soll, Kann |
| OBJ | Wavefront OBJ, einfaches 3D-Austauschformat |
| PTB | Physikalisch-Technische Bundesanstalt |
| SDK | Software Development Kit |
| SKP | Dateiformat von SketchUp |
| SOFA | Spatially Oriented Format for Acoustics (AES69) |
| SPDX | Software Package Data Exchange; SPDX-Kennungen bezeichnen Lizenzen in Quelldateien |
| UTD | Uniform Theory of Diffraction, Verfahren zur Berechnung von Kantenbeugung |
| WCAG | Web Content Accessibility Guidelines, Richtlinien des W3C für barrierefreie Bedienung |
| XLD | dokumentiertes Textformat von AFMG für Lautsprecher-Konfigurationen |

## Quellen

- [AFMG: Lautsprecherdaten in EASE Focus aufnehmen (Lizenzmodell für Hersteller)](https://afmg.eu/en/node/390)
- [AFMG: EASE Focus 3, Software und Datenbank](https://afmg.eu/node/32)
- [AFMG: Loudspeaker Data Format XLD (Dokumentation)](https://www.afmg.eu/sites/default/files/2024-03/Loudspeaker%20Data%20Format%20XLD_0.pdf)
- [AFMG: GLL Loudspeaker File Format](https://www.afmg.eu/en/gll-loudspeaker-file-format)
- [The National Archives (PRONOM): Common Loudspeaker Format v2](https://www.nationalarchives.gov.uk/PRONOM/fmt/1945)
- [ODEON: Nutzung von CLF-Dateien](https://odeon.dk/?p=6899)
- [MathWorks: SOFA-Konvention FreeFieldDirectivityTF](https://www.mathworks.com/help/audio/ref/audio.sofa.freefielddirectivitytf.html)
- [Ackermann et al.: Datenbank mit Richtcharakteristiken von Musikinstrumenten (SOFA)](https://arxiv.org/html/2307.02110v1)
- [PTB: Room Acoustics Absorption Coefficient Database](https://www.ptb.de/cms/ptb/fachabteilungen/abt1/fb-16/ag-163/absorption-coefficient-database.html)
- [pyroomacoustics: Materials Database](https://pyroomacoustics.readthedocs.io/en/stable/pyroomacoustics.materials.database.html)
- [Schröder et al.: openMat (DAGA 2013)](https://infoscience.epfl.ch/record/188603/files/Schroder_et_al_openMat_DAGA2013.pdf)
- [TU Berlin: BRAS – Benchmark for Room Acoustical Simulation](https://depositonce.tu-berlin.de/items/38410727-febb-4769-8002-9c710ba393c4)
- [TU Berlin: GRAP – Ground Truth on Room Acoustical Analysis and Perception](https://depositonce.tu-berlin.de/items/version/155)
- [Pachyderm Acoustic Simulation (Open Source, Rhino)](https://www.food4rhino.com/en/app/pachyderm-acoustical-simulation)
- [PFFDTD: FDTD-Simulation für Raumakustik (GitHub, MIT)](https://github.com/bsxfun/pffdtd)
- [openCFS: Lizenz und FAQ](https://opencfs.org/)
- [edg-acoustics: DG-Raumakustik (GitHub, GPL-3.0)](https://github.com/EDG-Acoustics/edg-acoustics)
- [W3C: Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
- [Willemsen et al.: CHORAS, Community Hub for Open-source Room Acoustics Software (2025)](https://dael.euracoustics.org/confs/fa2025/data/articles/000900.pdf)
