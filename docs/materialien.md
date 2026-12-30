# Materialdatenbank

[English version](en/materialien.md)

```python
from akufora import lade_materialien, lade_obj

daten = lade_materialien()
for e in daten.suche("gypsum"):
    print(e.kennung, e.name, e.absorptionsgrad, e.herkunft)

raum = lade_obj("saal.obj", {"Wand": daten["ptb-280"].material(),
                             "Decke": daten["ptb-275"].material()})
```

Die Namen stehen in der Sprache der Quelle, deutsch oder englisch. Für gängige Begriffe kennt die
Suche beide: „Vorhang“ findet auch „curtain“, „Beton“ auch „concrete“ (Liste `ENGLISCH` in
[`materialien.py`](../python/src/akufora/materialien.py)). `suche(kategorie="Holz")` zeigt eine ganze Gruppe.

## Herkunft

422 allgemeine Baustoffe, jeder mit Quellenangabe:

| Quelle | Einträge | Bedingungen |
| --- | --- | --- |
| [Absorptionsgradtabelle der PTB](https://www.ptb.de/cms/ptb/fachabteilungen/abt1/fb-16/ag-163/absorption-coefficient-database.html), Stand 2012, nicht mehr gepflegt | 334 | „can be downloaded and used as you like“ |
| M. Vorländer, *Auralization*, Springer 2008, Anhang, über pyroomacoustics | 88 | Paket unter MIT |

Aus der PTB-Tabelle (2.575 Zeilen) nicht mitgeliefert werden:

- 1.825 Zeilen mit Firma, Handels- oder Markenname: Das sind Herstellerdaten, siehe unten.
- 405 Zeilen aus kommerzieller Software (CATT, ODEON, RAMSETE).
- 3 falsch beschriftete Zeilen: Nr. 466 bis 468 („seats fully occupied“) tragen die Werte unbesetzter
  Sitze. 5 weitere sind unvollständig, 3 kommen doppelt vor.

## Herstellerdaten

Produkte von Herstellern werden genutzt, aber nicht mitgeliefert und nicht eingecheckt
(Pflichtenheft, „Umgang mit Herstellerdaten“). Für die Entwicklung lassen sie sich lokal erzeugen:

1. `abstab_wf.xls` von der oben verlinkten Seite der PTB nach `daten/hersteller/ptb_absorption/` legen.
2. Im Ordner `python`: `python werkzeuge/baue_materialdatenbank.py`

Das erzeugt die mitgelieferte Datei neu und schreibt dazu `daten/hersteller/materialien.json` mit
1.798 Produkten von 94 Herstellern.

```python
daten = lade_materialien() | lade_materialien("daten/hersteller/materialien.json")
for e in daten.suche("rigips schlitzplatte"):
    print(e.kennung, e.hersteller, e.name, e.bemerkung)
```

- Jeder Eintrag nennt Hersteller, Originaldatei, Version und Importdatum. Bei 38 Einträgen steht in
  der Quelle nur ein Markenname, der Hersteller ist dann „unbekannt“.
- **Alter:** Die Angaben stammen aus den Jahren bis 2012. Viele Produkte gibt es so nicht mehr. Für eine
  Planung das aktuelle Datenblatt des Herstellers verwenden (Import als CSV, siehe unten).
- 27 Messungen bei senkrechtem Schalleinfall fehlen, weil sie nicht mit Hallraumwerten vergleichbar
  sind. Nr. 2083 fehlt wegen eines Tippfehlers (86 statt vermutlich 0,86), eine Zeile ist leer.

## Was beim Rechnen zu beachten ist

- **Bereich:** Die meisten Quellen nennen Oktaven von 125 Hz bis 4 kHz. Jeder Oktavwert gilt
  für die drei Terzen seines Bands; Report und Oberfläche nennen das bei der Quelle „aus Oktaven übertragen“.
  Zwischen Terzwerten und für fehlende Oktaven wird über log(f) interpoliert, außerhalb gilt der Randwert. Unter 100 Hz sind die Werte daher meist
  geschätzt, `bereich_hz` zeigt den gemessenen Bereich.
- **Streugrad:** Keine der beiden Quellen nennt ihn für diese Stoffe. Angenommen werden 0,05, für
  Publikum und Bestuhlung 0,3 bis 0,7. Mit `material(streugrad=...)` lässt er sich vorgeben.
- **Werte über 1** sind im Hallraum möglich (ISO 354). Sie bleiben in der Datenbank erhalten und
  werden für die Rechnung auf 1 begrenzt. Frei hängende Platten kommen bis knapp 2, weil beide
  Seiten absorbieren. Im Modell absorbiert eine einzelne Fläche ebenfalls beidseitig, deshalb dort
  den halben Wert einsetzen.
- Quellen widersprechen sich zum Teil: „Putz auf Lattung“ hat bei 125 Hz 0,14 (Harris) oder 0,02
  (Davis). Für eine Planung immer mehrere Einträge vergleichen.

## Eigene Materialien und Datenblätter

Als Tabelle aus Excel oder LibreOffice, gespeichert als CSV (UTF-8). Ohne Herkunft wird ein Eintrag
abgelehnt.

```
kennung;name;kategorie;herkunft;hersteller;version;125;250;500;1000;2000;4000;s1000
molton-1;Bühnenmolton 300 g/m²;Vorhang;eigene Messung 2026;;;0,05;0,12;0,35;0,48;0,60;0,62;0,2
```

```python
from akufora import lade_materialien_csv

daten = lade_materialien() | lade_materialien_csv("eigene.csv")
daten.speichere("projekt.json")  # später mit lade_materialien("projekt.json") öffnen
```

Spalten mit „s“ vor der Frequenz enthalten den Streugrad. Dateiname und Importdatum werden je Eintrag
gespeichert. Eine gespeicherte Projektdatei enthält die Daten selbst, auch die von Herstellern.
