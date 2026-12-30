# SPDX-License-Identifier: GPL-3.0-or-later
"""Welche Detailauswertung es zum gewaehlten Objekt gibt und warum gerade keine, ohne Qt."""

from collections.abc import Sequence
from typing import NamedTuple

from akufora.oberflaeche.karte import hat_kurve
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt

JE_PLATZ = ("frequenzgang", "nachhallzeit", "energie_zeit_kurve", "impulsantwort", "reflektogramm")
#: Art des Objekts -> Bilder aus `ausgabe.BILDARTEN`; "plaetze" sind alle Hoerplaetze zusammen
BILDER = {
    "platz": JE_PLATZ,
    "plaetze": JE_PLATZ,
    "flaeche": ("karte", "ankunftszeit"),
    "schnitt": ("karte", "ankunftszeit"),
    "quelle": ("polar", "ballon"),
    "gruppe": ("polar", "ballon"),
}
MIT_KURVE = {"nachhallzeit", "energie_zeit_kurve"}  # brauchen den Nachhall
AUS_ERGEBNIS = {"frequenzgang", "impulsantwort", "karte", *MIT_KURVE}
NUR_EIN_PLATZ = {"energie_zeit_kurve", "impulsantwort", "reflektogramm"}


class Gegenstand(NamedTuple):
    """Wozu die Auswertung gehoert: Art wie in `BILDER` und Name."""

    art: str
    name: str = ""

    def ort(self, bild: str):
        """Angabe `ort` fuer `ausgabe.zeichne`."""
        if bild == "ankunftszeit":
            return f"{self.art}:{self.name}"
        return self.name or None


def gegenstand(
    projekt: Projekt, auswahl: tuple[str, str] | None, gezeigt: str | None
) -> Gegenstand | None:
    """Das gewaehlte Objekt, sonst der Ort des gezeigten Ergebnisses."""
    if auswahl is not None:
        return Gegenstand(*auswahl)
    e = projekt.ergebnisse.get(gezeigt)
    if e is None:
        return None
    if e.punkte:
        return Gegenstand("plaetze")
    return Gegenstand("flaeche", e.flaeche) if e.flaeche else Gegenstand("schnitt", e.schnitt)


def ohne_bilder(was: Gegenstand | None) -> str:
    """Text, wenn es zu diesem Objekt gar keine Auswertung gibt."""
    if was is not None and was.art == "schicht":
        return _t(
            "Zu Materialien gibt es keine Detailauswertung. Ihre Absorptionsgrade stehen unter "
            "„Eigenschaften“."
        )
    return _t(
        "Wähle im Projekt oder im 3D-Bild einen Hörplatz, einen Lautsprecher, eine Publikumsfläche "
        "oder eine Schnittebene. Dann erscheint hier die Auswertung dazu."
    )


class Auswertungen:
    """Ergebnisse und Hinderungsgruende zu einem Objekt, fuer alle seine Bilder."""

    def __init__(self, projekt: Projekt, was: Gegenstand, gezeigt: Sequence[str | None] = ()):
        """gezeigt: diese Ergebnisse stehen in der Auswahl vorn, danach die neuesten."""
        self.projekt, self.was = projekt, was
        art, name = was
        if art in {"platz", "plaetze"}:
            hier, ort = [n for n, e in projekt.ergebnisse.items() if e.punkte], ()
        elif art in {"flaeche", "schnitt"}:
            hier = [n for n, e in projekt.ergebnisse.items() if getattr(e, art) == name]
            ort = (name, None) if art == "flaeche" else (None, name)
        else:
            hier, ort = [], ()
        vorn = [n for n in dict.fromkeys(gezeigt) if n in hier]
        self._hier = [*vorn, *(n for n in reversed(hier) if n not in vorn)]
        # Alle gelten am selben Ort, also genuegt eine Pruefsumme
        eingabe = projekt.pruefsumme(*ort) if hier else ""
        self._aktuell = {n for n in hier if projekt.ergebnisse[n].eingabe == eingabe}

    def ergebnisse(self, bild: str) -> list[str]:
        """Woraus sich das Bild zeichnen laesst."""
        return [n for n in self._geeignete(bild) if n in self._aktuell]

    def _geeignete(self, bild: str) -> list[str]:
        if bild in MIT_KURVE:
            return [n for n in self._hier if hat_kurve(self.projekt, n)]
        if bild == "impulsantwort":
            return [n for n in self._hier if self.projekt.ergebnisse[n].verfahren == bild]
        return self._hier if bild in AUS_ERGEBNIS else []

    def hindernis(self, bild: str) -> str:
        """Warum es das Bild gerade nicht gibt und was hilft; leer, wenn es geht."""
        p, art = self.projekt, self.was.art
        if art not in {"quelle", "gruppe"}:
            if not p.alle_quellen():
                return _t("Es gibt noch keinen Lautsprecher: „Einfügen → Lautsprecher“.")
            if not p.aktive_quellen():
                return _t("Alle Lautsprecher sind stumm. Schalte links mindestens einen ein.")
        if bild == "reflektogramm" and p.raum is None:
            return _t("Reflexionen brauchen einen Saal. Importiere ein Raummodell oder baue einen.")
        if bild in AUS_ERGEBNIS and not self.ergebnisse(bild):
            return self._ohne_ergebnis(bild)
        if art == "plaetze" and bild in NUR_EIN_PLATZ:
            return _t("Dieses Diagramm zeigt immer nur einen Hörplatz. Wähle einen aus.")
        return ""

    def _ohne_ergebnis(self, bild: str) -> str:
        if self._geeignete(bild):
            return _t(
                "Das Ergebnis ist veraltet: Seit der Rechnung haben sich Saal, Lautsprecher, "
                "Plätze oder Luft geändert. F5 rechnet veraltete Ergebnisse neu."
            )
        verfahren = {
            "impulsantwort": _t("„Breitband-Impulsantwort“"),
            **dict.fromkeys(
                MIT_KURVE, _t("„Nachhall und Kennwerte“ oder „Breitband-Impulsantwort“")
            ),
        }.get(bild, _t("ein beliebiges, am schnellsten „Direktschall“"))
        ort = _t("Hörplätze") if self.was.art in {"platz", "plaetze"} else self.was.name
        anfang = (
            _t("Die vorhandenen Ergebnisse enthalten das nicht.")
            if self._hier
            else _t("Hier ist noch nichts gerechnet.")
        )
        return anfang + _t(
            " Wähle unter „Rechnen“ bei „Orte“ {ort} und als Verfahren {verfahren}.",
            ort=ort if self.was.art in {"platz", "plaetze"} else f"„{ort}“",
            verfahren=verfahren,
        )
