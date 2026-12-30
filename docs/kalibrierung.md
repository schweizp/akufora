# Materialien an eine gemessene Nachhallzeit anpassen

[English version](en/kalibrierung.md)

Absorptionsgrade aus Tabellen sind vor allem im Bass unsicher. Liegt für einen Saal eine gemessene
Nachhallzeit vor, passt die Kalibrierung die Absorptionsgrade so an, dass die Simulation sie trifft.
Danach lassen sich Umbauten und andere Lautsprecher auf dieser Grundlage beurteilen.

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
  bis zu sechsmal wiederholt; ein großer Saal braucht entsprechend lange.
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

Gleich benannte Materialien gelten in allen Zuständen als dasselbe. Mit `pool=ProcessPoolExecutor()`
rechnen die Zustände gleichzeitig.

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
