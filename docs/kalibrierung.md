# Materialien an eine gemessene Nachhallzeit anpassen

[English version](en/kalibrierung.md)

Absorptionsgrade aus Tabellen sind vor allem im Bass unsicher. Liegt für einen Saal eine gemessene
Nachhallzeit vor, passt die Kalibrierung die Absorptionsgrade so an, dass die Simulation sie trifft.
Danach lassen sich Umbauten und andere Lautsprecher auf dieser Grundlage beurteilen.

## Im Programm

Ab Version 0.2.0: *Varianten → An gemessene Nachhallzeit anpassen*.

1. **Saal wie bei der Messung:** Bestuhlung, Vorhänge und Personen im Modell so einstellen, wie es damals war. Je einen
   Lautsprecher und die Hörplätze etwa dorthin setzen, wo Schallquelle und Mikrofone standen.
2. **Messwerte eintragen,** je Oktave oder Terz, T20 oder T30. Was nicht gemessen ist, bleibt leer. Oder mit *Aus Aufnahme
   (WAV)* aus Impulsantworten oder einem [platzenden Luftballon](messung.md#nachhall-ohne-messausrüstung) auslesen.
3. **Materialien wählen:** Wo die Werte sicher stimmen, den Haken entfernen.
4. **Rechnen.** Der Bass bis 200 Hz geht genau mit der Wellenrechnung oder schneller mit Strahlen. Der Lauf steht rechts oben,
   mit Durchgang und Fortschritt, und lässt sich dort abbrechen.
5. **Ergebnis ansehen:** gemessene, bisherige und neue Nachhallzeit, dazu die Absorptionsgrade vorher und nachher. Akufora
   nennt Bänder, die nicht erreicht sind, und Materialien, die sich auffällig stark geändert haben. *Als Variante
   übernehmen* legt eine neue Variante an, der bisherige Stand bleibt.

Die Messwerte bleiben im Projekt und stehen beim nächsten Mal wieder da. Als Messquelle rechnet Akufora mit einer Quelle, die
rundum gleich laut strahlt, nicht mit dem gewählten Lautsprecher; von ihm zählt nur der Ort.

## Mit Python

```python
neu, stand = projekt.kalibriert("Stadthalle kalibriert", {
    63: 2.4, 125: 1.9, 250: 1.6, 500: 1.5, 1000: 1.4, 2000: 1.3, 4000: 1.1,
})
print(stand.abweichung_prozent())             # Rest je Terz
print(stand.materialien["Holz"].absorptionsgrad)
neu.speichere("stadthalle-kalibriert.akufora")
```

- **Messwerte:** T20 oder T30 in s je Terzmittenfrequenz. Fehlende Terzen übernehmen den Faktor der
  nächsten gemessenen. Quellen und Hörplätze des Projekts sollten etwa dort liegen, wo gemessen wurde.
- **Rechenweg:** Terzen bis 200 Hz rechnet die Wellenrechnung (FDTD), darüber das Ray Tracing. Beides wird
  bis zu sechsmal wiederholt (`runden=6`, im Fenster zehnmal); ein großer Saal braucht entsprechend lange. Der Beispielsaal
  mit 3.000 m³ dauert mit Wellenrechnung rund anderthalb Minuten, nur mit Strahlen wenige Sekunden.
- **Flatterechos:** Zwischen harten, parallelen Wänden kann mehr Absorption an der Decke die Nachhallzeit sogar verlängern. Kommt
  die Anpassung nicht voran, rechnet sie deshalb jedes Material einmal einzeln durch (*Einfluss der Materialien*).
- **`anpassen=["Vorhang", "Holz"]`** beschränkt die Anpassung auf unsichere Materialien. Gut bekannte,
  etwa Beton, sollten fest bleiben.
- **`spielraum=1.5`:** Faktor, um den die Startwerte typisch falsch sein können. Je größer er ist, desto
  weiter dürfen sich die Werte entfernen.
- Die Quellenangabe eines Materials aus der Datenbank bleibt und bekommt den Zusatz „an Messung angepasst“.

## Absorptionsgrade, die schon aus einer Messung stammen

Mit Sabine oder Eyring zurückgerechnete Absorptionsgrade nicht unverändert für den Bass übernehmen: Die
Wellenrechnung hallt damit zu lang nach, im Seminarraum CR2 im Mittel um 20 %. Besser die gemessene
Nachhallzeit selbst eingeben und hier anpassen lassen
([Validierung](validierung.md#lassen-sich-absorptionsgrade-aus-der-nachhallzeit-für-den-bass-umrechnen)).

## Mehrere Zustände

Eine Messung legt nur die Absorption des ganzen Saals fest, nicht, welche Fläche wie viel schluckt. Bei
einer einzelnen Messung ändern sich deshalb alle Materialien ein wenig. Für Umbauten ist das unsicher.
Mit mehreren Zuständen desselben Saals, etwa Vorhang auf und zu, lassen sich Materialien trennen:

```python
from akufora import kalibriere

stand = kalibriere([(raum_offen, t_offen), (raum_zu, t_zu)], quellen, punkte)   # t: 28 Terzen, nan = fehlt
umbau = stand.auf(raum_mit_halbem_vorhang)
```

Gleich benannte Materialien gelten in allen Zuständen als dasselbe. Je zwei Rechnungen
laufen von selbst gleichzeitig, mit `pool=ProcessPoolExecutor()` so viele Zustände, wie der Pool Prozesse hat.

## Grenzen

- Die Nachhallzeit, auf die angepasst wurde, ist kein Beleg mehr für die Genauigkeit der Simulation.
- Die Anpassung gleicht auch Fehler aus, die nichts mit dem Material zu tun haben: falsche Maße, fehlende
  Einbauten, falscher Streugrad. Werte, die für das Material unglaubwürdig sind, weisen darauf hin.
- In Räumen mit Flatterecho schwankt die gerechnete Nachhallzeit noch von Lauf zu Lauf (`seed`), im
  Beispielsaal mit harten Längswänden um rund 10 %. Mehr `strahlen` helfen.
- Absorptionsgrade bleiben zwischen 0,005 und 0,95. Ist die Messung damit nicht erreichbar, zeigt
  `abweichung_prozent()` den Rest.
- Die Vorhersage für andere Zustände ist am Messraum Arni geprüft, siehe
  [Validierung](validierung.md#kalibrierung-und-vorhersage-messraum-arni).
