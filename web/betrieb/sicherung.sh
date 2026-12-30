#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Sichert die Datenbank (14 Tage). Projektdateien und Kopie auf einen anderen Rechner: siehe README.
set -eu
umask 077
cd "$(dirname "$0")"
ziel="${ZIEL:-$HOME/backups/akufora}"
mkdir -p "$ziel"
datei="$ziel/akufora-$(date +%Y-%m-%d_%H%M).dump"
docker compose exec -T db pg_dump -U akufora --format=custom akufora > "$datei.teil"
mv "$datei.teil" "$datei"
find "$ziel" -name 'akufora-*.dump' -mtime +"${TAGE:-14}" -delete
echo "$(date '+%F %T') gesichert: $datei"
