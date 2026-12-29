# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprache der Oberflaeche: im Programm steht der deutsche Text, `englisch` enthaelt den anderen.

Sie gilt ab dem Start: Viele Texte entstehen schon beim Laden der Module, und Rechnungen laufen in
eigenen Prozessen, die sie ueber die Umgebungsvariable erben.
"""

import os
import re
from functools import lru_cache

from PySide6.QtCore import QLocale

from akufora import texte
from akufora.groessen import GROESSEN
from akufora.oberflaeche import merkliste
from akufora.oberflaeche.englisch import ENGLISCH
from akufora.oberflaeche.englisch_kern import MELDUNGEN


def uebersetze(text: str, /, **werte) -> str:
    """Text in der Sprache der Oberflaeche; werte ersetzen wie bei `str.format` die Platzhalter."""
    if texte.grundsprache() == "en":
        text = ENGLISCH.get(text, text)
    return text.format(**werte) if werte else text


def schreibweisen(text: str) -> list[str]:
    """Ein Text der Oberflaeche in allen Sprachen, zuerst wie angegeben."""
    andere = [e for d, e in ENGLISCH.items() if d == text]
    andere += [d for d, e in ENGLISCH.items() if e == text]
    return list(dict.fromkeys([text, *andere]))


@lru_cache
def _muster() -> list[tuple[re.Pattern, str]]:
    """Meldungen des Rechenkerns als Suchmuster, die mit dem meisten festen Text zuerst."""
    paare = sorted(MELDUNGEN.items(), key=lambda m: -len(m[0]))
    return [
        (re.compile("(.+?)".join(map(re.escape, deutsch.split("{}"))), re.DOTALL), englisch)
        for deutsch, englisch in paare
    ]


def kerntext(text: str) -> str:
    """Meldung des Rechenkerns, der nur Deutsch kann, in der Sprache der Oberflaeche.

    Auch Zusammengesetztes: Was eingesetzt ist oder hinter "…: " folgt, wird ebenso uebersetzt.
    Unbekanntes bleibt, wie es ist.
    """
    if texte.grundsprache() == "de" or not text:
        return text
    for muster, englisch in _muster():
        if treffer := muster.fullmatch(text):
            return englisch.format(*map(kerntext, treffer.groups()))
    for trenner in ("\n", "; "):
        if trenner in text:
            return trenner.join(map(kerntext, text.split(trenner)))
    for muster, englisch in _muster():
        if englisch.endswith(": ") and (treffer := muster.match(text)):
            anfang = englisch.format(*map(kerntext, treffer.groups()))
            return anfang + kerntext(text[treffer.end() :])
    return text


def groessenname(groesse: str) -> str:
    """Name einer Kenngroesse wie in Karten und Report."""
    return texte.uebersetze(GROESSEN[groesse].name)


_FLAECHE = re.compile(r"(?:(.+) )?(Wand|Seite|Boden|Decke|Oberseite|Unterseite)( \d+)?")
_BAUTEIL = {"Wand": "wall", "Seite": "side", "Boden": "floor", "Decke": "ceiling",
            "Oberseite": "top", "Unterseite": "bottom"}  # fmt: skip


def flaechenname(name: str) -> str:
    """Name einer Raumflaeche; die aus dem Baukasten, etwa "Saal Wand 1", auch auf Englisch."""
    treffer = _FLAECHE.fullmatch(name)
    if texte.grundsprache() == "de" or not treffer:
        return name
    teil, art, nummer = treffer.groups("")
    text = f"{'Hall' if teil == 'Saal' else teil} {_BAUTEIL[art]}{nummer}".strip()
    return text[0].upper() + text[1:]


def gewaehlte() -> str:
    """Sprache laut Einstellungen; ohne Wahl die des Betriebssystems, falls es sie hier gibt."""
    wahl = merkliste.einstellungen().get("sprache")
    if wahl in texte.SPRACHEN:
        return wahl
    system = QLocale.system().uiLanguages() or ["de"]
    return "de" if system[0].casefold().startswith("de") else "en"


def stelle_ein():
    """Vor dem Laden aller Module mit Texten aufzurufen. Eine gesetzte Variable gilt weiter."""
    if os.environ.get(texte.UMGEBUNG) not in texte.SPRACHEN:
        os.environ[texte.UMGEBUNG] = gewaehlte()
