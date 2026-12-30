#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Sichert, holt die neue Fassung und die neuesten Grundbilder, baut und startet neu.
# Andere Dienste des Servers bleiben unberuehrt. Ohne neue Fassung: OHNE_GIT=1 sh aktualisieren.sh
set -eu
cd "$(dirname "$0")"
sh sicherung.sh
[ -n "${OHNE_GIT:-}" ] || git pull --ff-only
docker compose build --pull --no-cache akufora-web
docker compose pull db
# Wartet, bis beide laufen; sonst endet der Befehl mit einem Fehler
docker compose up -d --wait --wait-timeout 180
docker compose ps
# Alte Abbilder belegten sonst mit der Zeit die gemeinsame Platte; nur eigene
docker image prune -f --filter label=com.docker.compose.project=akufora
