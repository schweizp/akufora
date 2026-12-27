#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Traegt Akufora fuer den angemeldeten Benutzer ins Startmenue ein und verknuepft Projektdateien.
#
#   ./menueeintrag.sh               eintragen (nach dem Verschieben des Ordners erneut)
#   ./menueeintrag.sh --entfernen   wieder austragen
set -e
ordner=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
daten=${XDG_DATA_HOME:-$HOME/.local/share}
eintrag=$daten/applications/akufora.desktop
typ=$daten/mime/packages/akufora.xml

if [ "${1:-}" = "--entfernen" ]; then
    rm -f "$eintrag" "$typ"
    for bild in "$daten"/icons/hicolor/*/apps/akufora.png; do rm -f "$bild"; done
    meldung="Akufora ist ausgetragen. Der Programmordner bleibt: $ordner"
else
    mkdir -p "$daten/applications" "$daten/mime/packages"
    cp "$ordner/share/mime/packages/akufora.xml" "$typ"
    for bild in "$ordner"/share/icons/hicolor/*/apps/akufora.png; do
        ziel=$daten/${bild#"$ordner/share/"}
        mkdir -p "$(dirname -- "$ziel")"
        cp "$bild" "$ziel"
    done
    # In Exec stehen Pfade in Anfuehrungszeichen; Sonderzeichen darin braucht es zweimal maskiert
    pfad=$(printf '%s' "$ordner/Akufora" | sed 's/[\\"`$]/\\\\&/g; s/%/%%/g')
    while IFS= read -r zeile; do
        case $zeile in
            Exec=*) printf 'Exec="%s" %%f\n' "$pfad" ;;
            *) printf '%s\n' "$zeile" ;;
        esac
    done < "$ordner/share/applications/akufora.desktop" > "$eintrag"
    meldung="Akufora steht jetzt im Startmenue."
fi
# Fehlen diese Programme, liest die Arbeitsumgebung die Eintraege spaetestens nach dem Anmelden
if command -v update-mime-database >/dev/null; then update-mime-database "$daten/mime"; fi
if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$daten/applications"
fi
echo "$meldung"
