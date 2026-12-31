# Akufora Web-Plattform

Projekte im Team austauschen und im Browser ansehen. Der Server rechnet nicht.

**Stand:** Im Browser (deutsch und englisch) gehen Anmelden, Konten verwalten, Projekte anlegen, freigeben, hoch- und
herunterladen. Dazu kommen die 3D-Ansicht mit Karten und der Report als PDF, wenn die Projektdatei sie enthält:
in Akufora *Datei → Kopie zum Weitergeben → Mit 3D-Ansicht für den Browser*. Hochladen geht
im Browser oder direkt aus Akufora: *Datei → Auf die Web-Plattform hochladen*. Von dort öffnen lassen sich Projekte
mit *Datei → Von der Web-Plattform öffnen*. Auf einem Server läuft die Plattform noch nicht.

## Wer sieht was

- Ohne Konto ist nichts zu sehen. Konten legt nur die Verwaltung an, eine Selbstanmeldung gibt es nicht.
- **Projektdateien können Daten von Herstellern enthalten.** Herunterladen lassen sie sich erst ab dem Recht `lesen`.
- Auch die Verwaltung sieht fremde Projekte nur, wenn sie freigegeben sind. **Sie kann aber jedem Konto ein neues Passwort geben und
  sich dann damit anmelden.** Dieses Recht bekommen daher nur wenige. Wer den Server selbst betreut, kommt an alle Dateien.

- **Zweiter Faktor:** Einmalcodes aus einer Authenticator-App (TOTP), jeder richtet sie unter seinem Namen selbst ein. Ohne sie kommt
  auch die Verwaltung nicht an die Konten. Für alle anderen sind sie freiwillig.
- **Notfallcodes:** Beim Einrichten gibt es zehn dazu, zum Ausdrucken. Ist das Handy weg, meldet man sich mit Passwort und einem davon
  an, im Browser oder in Akufora, und richtet im Browser unter dem eigenen Namen das neue Handy ein. Sind auch die Codes weg, entfernt die Verwaltung unter
  *Konten* den zweiten Faktor. Für das letzte Konto mit Verwaltung bleibt der Befehl auf dem Server, siehe unten.
- **Projekte anlegen** darf ein Konto nur mit eigenem Recht, vergeben unter *Konten*. Personen außerhalb des Teams bekommen es nicht und
  sehen nur, was ihnen freigegeben ist.

| Recht | erlaubt |
| --- | --- |
| `ansehen` | nur die 3D-Ansicht, ohne Kommentare, Dateinamen und die Namen der anderen. Sie enthält keine Messdaten von Lautsprechern, aber geladene 3D-Modelle von Gehäusen. Gedacht für Personen außerhalb des Teams |
| `lesen` | dazu die Projektdatei und den Report (PDF) herunterladen. Er nennt Absorptionsgrade, die von Herstellern stammen können |
| `bearbeiten` | dazu neue Fassungen hochladen, Name und Beschreibung ändern |
| `besitzen` | dazu Rechte vergeben, Fassungen und Projekt löschen |

Jedes Hochladen legt eine neue Fassung an, frühere bleiben erhalten.

## Immer nur eine Person

- **Zum Bearbeiten holen** reserviert ein Projekt, im Browser oder beim Öffnen in Akufora. Bis zum nächsten Hochladen oder *Zurückgeben*
  nimmt der Server nur von dieser Person Fassungen an. Alle ab `lesen` sehen, bei wem es seit wann liegt, und können es weiter herunterladen.
- **Anfragen**, mit Nachricht: steht bei der Person, die daran arbeitet, auf der Projektseite und als Zahl neben *Projekte*. Ist das
  Projekt wieder frei, sieht es ebenso, wer angefragt hat. Der Browser fragt dazu jede Minute nach; E-Mails gibt es nicht.
- Eine Reservierung läuft nicht ab. Vergessene beendet, wer das Projekt besitzt. Verliert die Person ihr Recht, endet sie von selbst.
- **Herkunft:** Jede Projektdatei nennt die Fassungen, aus denen sie entstanden ist. Fehlt darin eine neuere Fassung von jemand anderem,
  lehnt der Server sie ab. Das gilt auch ohne Reservierung. Dateien aus Akufora bis 0.1.2 nennen keine Herkunft und kommen nur an, wenn
  die neueste Fassung ebenfalls keine hat oder von derselben Person ist.

## Entwickeln

```
python -m venv <Ordner>
<Ordner>/bin/python -m pip install -e "web/server[dev]"      # Windows: Scripts\python
cd web/server
pytest && ruff check .
```

Die Browserseiten liegen in `web/seiten` (TypeScript, React, Vite; Node ab 22):

```
cd web/seiten
npm ci
npm run dev                  # Seiten, /api geht an einen Server auf Port 8000
npm test && npm run build    # Übersetzung prüfen, bauen nach dist/
```

Der Server liefert sie aus, wenn `AKUFORA_WEB_SEITEN` auf `dist` zeigt; im Container ist das eingerichtet.

Die Tests des Servers laufen mit SQLite. Mit `AKUFORA_WEB_TESTDATENBANK=postgresql+psycopg://…` laufen sie wie im Betrieb gegen
PostgreSQL. **Diese Datenbank wird dabei geleert.** Neue Tabellen oder Spalten brauchen eine Datei in
`src/akufora_web/umstellungen/versions`; ein Test meldet, wenn sie fehlt.

## Einrichten auf einem Server mit vorhandenem Caddy

Voraussetzung: Docker mit Compose, und ein Caddy in einem Container, der schon andere Seiten bedient. Akufora
veröffentlicht selbst keine Ports, die anderen Dienste laufen weiter.

1. **DNS:** A-Eintrag für die neue Adresse auf den Server. Einen AAAA-Eintrag (IPv6) nur, wenn auch die Docker-Netze IPv6 können: Sonst
   sieht Akufora alle diese Besucher unter derselben Adresse, und die Bremse gegen Durchprobieren trifft alle zugleich.
2. **Gemeinsames Netz:** `docker network create akufora`
3. **Einstellungen:** `cp .env.example .env`, ausfüllen, `chmod 600 .env` (alles in `web/betrieb`).
4. **Starten:** `docker compose up -d --build`, dann `docker compose ps`: `akufora-web` und `db` müssen `healthy` sein.
5. **Erstes Konto:** `docker compose exec akufora-web akufora-web konto <name> --verwaltung` fragt nach dem Passwort. Derselbe
   Befehl setzt ein vergessenes Passwort neu, mit `--ohne-zweiten-faktor` hilft er, wenn Handy und Notfallcodes weg sind.
6. **Caddy:** In dessen `docker-compose.yml` beim Dienst `caddy` das Netz ergänzen und den Block aus
   `akufora.caddy` in das `Caddyfile` übernehmen:

   ```yaml
   services:
     caddy:
       networks: [default, akufora]   # vorhandene Netze behalten, "akufora" nur ergänzen
   networks:
     akufora:
       external: true
   ```

   Vor dem Neustart prüfen: `docker compose run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile`.
   Beim Übernehmen startet der Caddy-Container neu, die anderen Seiten sind dabei einige Sekunden nicht erreichbar.

7. **Zweiter Faktor:** Sofort anmelden und unter dem eigenen Namen einrichten. Bis dahin schützt nur das Passwort, und die Seite
   *Konten* bleibt gesperrt. Die Notfallcodes ausdrucken und sicher aufheben, nicht am Handy. Die Uhr des Servers muss auf 30
   Sekunden genau gehen (`timedatectl`).
8. **Prüfen:** Nach der ersten Anmeldung muss in `docker compose logs akufora-web` die echte Adresse des Besuchers stehen, nicht die von
   Caddy. Steht im Caddyfile `trusted_proxies`, vorher klären, ob sich die Adresse damit vortäuschen lässt.

## Sicherung

Alles gehört auf einen **anderen Rechner**, auch die Datenbank: Fällt die Platte des Servers aus, sind Kopien auf ihr mit verloren, und
ohne Datenbank weiß niemand mehr, welche Datei zu welchem Projekt gehört. `sicherung.sh`, `aktualisieren.sh` und alle
anderen Befehle führt derselbe Benutzer aus, dem der Ordner gehört. Immer zuerst die Datenbank, dann die Projektdateien: So fehlt
zu keinem Eintrag die Datei.

1. **Datenbank:** `sicherung.sh` täglich per cron, behält 14 Tage in `~/backups/akufora`.
2. **Von dort abholen,** auf dem anderen Rechner (Linux, macOS oder Git Bash). Die vorige Kopie bleibt, bis die neue vollständig ist:

   ```
   scp -r <Server>:backups/akufora .
   datei=ablage-$(date +%F).tar
   ssh <Server> "cd akufora/web/betrieb && docker compose exec -T akufora-web tar -C /ablage --exclude='*.teil' -c ." > $datei.neu && mv $datei.neu $datei
   ```

**Zurückspielen** ersetzt die ganze Datenbank:

```
docker compose stop akufora-web
docker compose exec -T db pg_restore -U akufora -d postgres --clean --if-exists --create --exit-on-error < akufora-<Datum>.dump
docker compose run --rm -T akufora-web tar -C /ablage -x < ablage-<Datum>.tar
docker compose start akufora-web
```

Die CI probt beides bei jeder Änderung: sichern, löschen, zurückspielen.

## Aktualisieren

`sh aktualisieren.sh` in `web/betrieb` sichert die Datenbank, holt die neue Fassung, baut mit den neuesten Grundbildern und startet
neu; die Plattform ist dabei kurz nicht erreichbar, andere Dienste laufen weiter. Mindestens einmal im Monat ausführen, auch ohne neue
Fassung von Akufora: Nur so kommen Sicherheitsaktualisierungen von Python, PostgreSQL und den
Python-Bibliotheken in die Container, die automatischen Aktualisierungen des Betriebssystems erreichen sie nicht. PostgreSQL bleibt dabei
in der Hauptversion 17. Die Bibliotheken der Browserseiten stehen fest in `package-lock.json` und kommen mit neuen Fassungen von Akufora.

Startet die neue Fassung nicht, zeigt `docker compose logs akufora-web` den Grund. Zurück zur alten, in dieser Reihenfolge:

1. `docker compose stop akufora-web`
2. Hat die neue Fassung die Tabellen geändert: Datenbank zurückspielen wie oben, aber **ohne** `start`. Sonst stellt die neue Fassung sie
   sofort wieder um.
3. `git switch --detach <alter Stand>`, dann `OHNE_GIT=1 sh aktualisieren.sh`
4. Vor der nächsten Aktualisierung: `git switch main`

## Schutz

- Codes des zweiten Faktors: jeder gilt nur einmal, höchstens 10 falsche je Konto und Stunde. Ihre Geheimnisse stehen in der Datenbank
  und damit auch in den Sicherungen. Diese daher so hüten wie Passwörter.
- Notfallcodes: jeder gilt einmal, gespeichert sind nur Streuwerte. Sie ersetzen nie das Passwort, und für Fehlversuche gilt dieselbe
  Grenze wie bei den Codes vom Handy. Nach einer Anmeldung damit lässt sich das alte Handy eine Stunde lang nur mit dem Passwort entfernen.
- Wer nur `ansehen` darf, bekommt vom Server weder die Projektdatei noch den Report noch Namen, Kommentare oder Dateinamen.
- Bremse gegen Durchprobieren von Passwörtern: 20 Versuche je Anschluss und 100 je Konto in 15 Minuten. Von einem
  Anschluss, an dem das Konto schon angemeldet war, gilt nur die erste Grenze: So sperren Fremde niemanden aus.
- Grenzen für Speicher, Rechenzeit, Dateigröße und Platz, damit andere Dienste desselben Servers weiterlaufen.
- Hochgeladene Dateien werden nie ausgeführt und nur geprüft weitergegeben. Wer nach einer Minute im Schnitt unter 50 kB/s
  sendet, wird getrennt, denn es lädt immer nur einer hoch. Aus der 3D-Ansicht gibt der Server nur Modelle, Bilder
  und Reports mit festen Namen heraus, Reports nur zum Herunterladen.
- Verdacht auf ein fremdes Konto: unter *Konten* sperren. Das beendet alle seine Anmeldungen sofort, und auch ein laufendes
  Hochladen kommt nicht mehr an.

**Noch nicht begrenzt:** Wer Projekte anlegen oder in einem fremden *bearbeiten* darf, kann den gemeinsamen Platz (`ABLAGE_MAX_GB`) allein
füllen. Beides deshalb nur an bekannte Personen vergeben.

## Lizenzen der Bausteine

FastAPI, SQLAlchemy, Alembic, argon2-cffi: MIT. React, three.js, Vite: MIT. Uvicorn, Starlette: BSD-3-Clause. segno: BSD-3-Clause. psycopg: LGPL-3.0. PostgreSQL:
PostgreSQL-Lizenz. Alle verträglich mit GPL-3.0-or-later.
