# Akufora Web-Plattform

Projekte im Team austauschen und im Browser ansehen. Der Server rechnet nicht.

**Stand:** Im Browser (deutsch und englisch) gehen Anmelden, Konten verwalten, Projekte anlegen, freigeben, hoch- und
herunterladen. Dazu kommt die 3D-Ansicht mit Karten, wenn die Projektdatei sie enthält:
in Akufora *Datei → Kopie zum Weitergeben → Mit 3D-Ansicht für den Browser*. Hochladen geht
im Browser oder direkt aus Akufora: *Datei → Auf die Web-Plattform hochladen*. Auf einem Server läuft die Plattform noch nicht.

## Wer sieht was

- Ohne Konto ist nichts zu sehen. Konten legt nur die Verwaltung an, eine Selbstanmeldung gibt es nicht.
- **Projektdateien können Daten von Herstellern enthalten.** Herunterladen lassen sie sich erst ab dem Recht `lesen`.
- Auch die Verwaltung sieht fremde Projekte nur, wenn sie freigegeben sind. Wer den Server selbst betreut, kommt an alle Dateien.

| Recht | erlaubt |
| --- | --- |
| `ansehen` | nur die 3D-Ansicht. Sie enthält keine Messdaten von Lautsprechern, aber geladene 3D-Modelle von Gehäusen. Gedacht für Personen außerhalb des Teams |
| `lesen` | dazu die Projektdatei herunterladen |
| `bearbeiten` | dazu neue Fassungen hochladen, Name und Beschreibung ändern |
| `besitzen` | dazu Rechte vergeben, Fassungen und Projekt löschen |

Jedes Hochladen legt eine neue Fassung an, frühere bleiben erhalten.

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

1. **DNS:** Eintrag für die neue Adresse auf den Server.
2. **Gemeinsames Netz:** `docker network create akufora`
3. **Einstellungen:** `cp .env.example .env`, ausfüllen, `chmod 600 .env` (alles in `web/betrieb`).
4. **Starten:** `docker compose up -d --build`, dann `docker compose ps`: `web` und `db` müssen `healthy` sein.
5. **Erstes Konto:** `docker compose exec web akufora-web konto <name> --verwaltung` fragt nach dem Passwort. Derselbe
   Befehl setzt ein vergessenes Passwort neu.
6. **Caddy:** In dessen `docker-compose.yml` beim Dienst `caddy` das Netz ergänzen und den Block aus
   `akufora.caddy` in das `Caddyfile` übernehmen:

   ```yaml
   services:
     caddy:
       networks: [default, akufora]
   networks:
     akufora:
       external: true
   ```

   Vor dem Neustart prüfen: `docker compose run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile`.
   Beim Übernehmen startet der Caddy-Container neu, die anderen Seiten sind dabei einige Sekunden nicht erreichbar.

## Sicherung

- **Datenbank:** `sicherung.sh` täglich per cron, behält 14 Tage.
- **Projektdateien** ändern sich nach dem Hochladen nie. Sie gehören auf einen anderen Rechner, denn eine Kopie auf derselben
  Platte hilft bei einem Ausfall nicht: `docker compose exec -T web tar -C /ablage -c . > ablage.tar` über SSH.
- **Zurückspielen:** `docker compose stop web`, dann
  `docker compose exec -T db pg_restore -U akufora -d akufora --clean --if-exists < akufora-<Datum>.dump`, Dateien mit
  `docker compose run --rm -T web tar -C /ablage -x < ablage.tar`, zuletzt `docker compose start web`.

## Lizenzen der Bausteine

FastAPI, SQLAlchemy, Alembic, argon2-cffi: MIT. React, three.js, Vite: MIT. Uvicorn, Starlette: BSD-3-Clause. psycopg: LGPL-3.0. PostgreSQL:
PostgreSQL-Lizenz. Alle verträglich mit GPL-3.0-or-later.
