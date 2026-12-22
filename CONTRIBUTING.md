# Mitarbeit

## Lizenz und Herkunft der Beiträge

Das Projekt steht unter GPL-3.0-or-later. Jede Quelldatei beginnt mit

```
SPDX-License-Identifier: GPL-3.0-or-later
```

(als Kommentar in der jeweiligen Sprache).

Beiträge werden über das [Developer Certificate of Origin](https://developercertificate.org/)
angenommen: Jeder Commit trägt eine Zeile `Signed-off-by: Name <E-Mail>`, die `git commit -s`
automatisch anhängt. Damit bestätigt der Autor, dass er den Beitrag unter der Projektlizenz
einbringen darf.

## Daten

Material- und Lautsprecherdaten nur mit Quellenangabe je Eintrag aufnehmen. Herstellerdaten
nur mit Zustimmung des Herstellers. GLL-Dateien werden nicht verwendet.

## Arbeitsweise

- Jede Änderung über einen Branch und einen Pull Request; die CI muss auf allen drei Systemen
  grün sein.
- Neue Berechnungen bekommen einen Test mit einem analytisch bekannten Ergebnis.
- Python-Prototyp und C++-Kern werden gegen dieselben Testwerte geprüft.
