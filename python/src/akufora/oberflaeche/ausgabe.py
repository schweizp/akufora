# SPDX-License-Identifier: GPL-3.0-or-later
"""Welche Bilder es zu einem Projekt gibt und wie sie entstehen, ohne Qt."""

import warnings
from collections.abc import Collection, Mapping, Sequence
from typing import NamedTuple

from akufora.ausschnitt import Ausschnitt, zeige_ausschnitt
from akufora.diagramm import KURVEN_MAX
from akufora.groessen import Frequenzwahl
from akufora.impulsantwort import Impulsantwort
from akufora.oberflaeche.karte import OHNE_BAND, hat_kurve, pruefe_vergleich, zugehoerige
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.texte import zahlentext


class Bildart(NamedTuple):
    """ort: "platz" eines Ergebnisses, "hoerplatz" des Projekts, "quelle", "variante" oder leer.

    Dazu "flaeche", eine Publikumsflaeche oder Schnittebene des Projekts.
    einzeln: nur ein Platz je Bild. band: ob sich eine Terz waehlen laesst; ohne: was dann gilt.
    box: ob sich ein einzelner Lautsprecher waehlen laesst; bezug: auch einer zum Vergleichen.
    """

    name: str
    ort: str = ""
    einzeln: bool = False
    band: bool = False
    ohne: str = _t("Alle")
    box: bool = False
    bezug: bool = False


BILDARTEN = {
    "frequenzgang": Bildart(_t("Frequenzgang"), "platz"),
    "nachhallzeit": Bildart(_t("Nachhallzeit je Terz"), "platz"),
    "energie_zeit_kurve": Bildart(_t("Energie-Zeit-Kurve"), "platz", einzeln=True, band=True),
    "impulsantwort": Bildart(_t("Impulsantwort"), "platz", einzeln=True),
    "karte": Bildart(_t("Karte"), band=True),
    "ansicht": Bildart(_t("3D-Ansicht mit Karte"), band=True),
    "flaechengang": Bildart(_t("Frequenzgang je Fläche")),
    "flaechennachhall": Bildart(_t("Nachhallzeit je Fläche")),
    "verteilung": Bildart(_t("Verteilung je Fläche"), band=True),
    "vergleich": Bildart(_t("Varianten nebeneinander"), band=True),
    "differenz": Bildart(_t("Differenz zu einer Variante"), "variante", band=True),
    "reflektogramm": Bildart(_t("Reflektogramm"), "hoerplatz", True, band=True, ohne="A-bewertet"),
    "wege": Bildart(_t("Reflexionswege im Saal"), "hoerplatz", True, True, "A-bewertet", box=True),
    "ankunftszeit": Bildart(_t("Ankunftszeit (Delays)"), "flaeche", box=True, bezug=True),
    "polar": Bildart(_t("Polardiagramm"), "quelle"),
    "richtdiagramm": Bildart(_t("Richtdiagramm"), "quelle"),
    "ballon": Bildart(_t("Abstrahlballon"), "quelle"),
}
KARTEN = {"karte", "ansicht", "vergleich", "differenz", "verteilung"}  # mit waehlbarer Groesse
#: Mehrere Publikumsflaechen gemeinsam -> `art` von `Projekt.zeichne_flaechen`
FLAECHENBILDER = {
    "flaechengang": "frequenzgang",
    "flaechennachhall": "nachhallzeit",
    "verteilung": "verteilung",
}
#: Diagramme mit einer Kurve je Hoerplatz, bis zu `KURVEN_MAX`
MEHRERE_PLAETZE = {"frequenzgang", "nachhallzeit"}
OHNE_ERGEBNIS = {"reflektogramm", "wege", "ankunftszeit", "polar", "richtdiagramm", "ballon"}
#: Bilder der Abstrahlung mit waehlbarem Schnitt
MIT_RICHTUNG = {"polar", "richtdiagramm"}
#: Hier haengen die Achsen am Ort; bei den uebrigen bleibt ein Ausschnitt beim Wechsel des Platzes
ORTSBILDER = {"karte", "ansicht", "vergleich", "differenz", "wege", "ankunftszeit"}
RICHTUNGSNAMEN = {
    _t("Horizontal und vertikal"): "beide",
    _t("Horizontal"): "horizontal",
    _t("Vertikal"): "vertikal",
}


def aktuelle(projekt: Projekt) -> list[str]:
    """Ergebnisse, die noch zum Projekt passen."""
    return [name for name in projekt.ergebnisse if projekt.ist_aktuell(name)]


def vergleichbare(
    projekt: Projekt, ergebnis: str, staende: Sequence[Projekt], gleiche_plaetze: bool = False
) -> list[Projekt]:
    """Andere Staende mit demselben, noch aktuellen Ergebnis."""
    andere = []
    for p in staende:
        if p is not projekt:
            try:
                pruefe_vergleich(projekt, p, ergebnis, gleiche_plaetze)
            except ValueError:
                continue
            andere.append(p)
    return andere


def bildarten(projekt: Projekt, ergebnis: str | None, staende: Sequence[Projekt] = ()) -> list[str]:
    """Kennungen der moeglichen Bilder, siehe `BILDARTEN`. staende: Projekt und Varianten."""
    arten = []
    if ergebnis is not None:
        e = projekt.ergebnisse[ergebnis]
        arten.append("frequenzgang")
        if hat_kurve(projekt, ergebnis):
            arten += ["nachhallzeit", "energie_zeit_kurve"] if e.mit_rohdaten else ["nachhallzeit"]
        if isinstance(e.daten, Impulsantwort):
            arten.append("impulsantwort")
        if e.flaeche or e.schnitt:
            arten += ["karte", "ansicht"] if projekt.raum else ["karte"]
            if len(zugehoerige(projekt, ergebnis)) > 1:
                arten.append("flaechengang")
                arten += ["flaechennachhall"] if hat_kurve(projekt, ergebnis) else []
                arten.append("verteilung")
            if vergleichbare(projekt, ergebnis, staende):
                arten.append("vergleich")
            if vergleichbare(projekt, ergebnis, staende, gleiche_plaetze=True):
                arten.append("differenz")
    if projekt.punkte_m and projekt.aktive_quellen():
        arten.append("reflektogramm")
        arten += ["wege"] if projekt.raum else []
    if (projekt.publikum or projekt.schnitte) and projekt.aktive_quellen():
        arten.append("ankunftszeit")
    if projekt.alle_quellen():
        arten += ["polar", "richtdiagramm", "ballon"]
    return arten


def orte(
    projekt: Projekt, ergebnis: str | None, art: str, staende: Sequence[Projekt] = ()
) -> dict[str, object]:
    """Beschriftung und Wert der waehlbaren Plaetze, Lautsprecher oder Varianten.

    None sind alle Plaetze oder, bei mehr als `KURVEN_MAX`, die gewaehlten Hoerplaetze.
    """
    was = BILDARTEN[art]
    if was.ort == "variante":
        return {p.name: p.name for p in vergleichbare(projekt, ergebnis, staende, True)}
    if was.ort == "quelle":
        return {name: name for name in [*projekt.quellen, *projekt.gruppen]}
    if was.ort == "hoerplatz":
        return {name: name for name in projekt.punkte_m}
    if was.ort == "flaeche":
        flaechen = {name: f"flaeche:{name}" for name in projekt.publikum}
        return flaechen | {
            _t("Schnittebene {name}", name=name): f"schnitt:{name}" for name in projekt.schnitte
        }
    if was.ort != "platz":
        return {}
    e = projekt.ergebnisse[ergebnis]
    if e.punkte:
        plaetze = {name: name for name in e.punkte}
    else:
        punkte = projekt.ergebnisort(e).punkte_m
        plaetze = {
            zahlentext(_t("Platz {i} ({x:.1f}; {y:.1f}; {z:.1f} m)", i=i, x=x, y=y, z=z)): i
            for i, (x, y, z) in enumerate(punkte)
        }
    if not was.einzeln and 1 < len(plaetze) and (e.punkte or len(plaetze) <= KURVEN_MAX):
        return {_t("Mehrere Hörplätze") if e.punkte else _t("Alle Plätze"): None, **plaetze}
    return plaetze


def flaechennamen(projekt: Projekt, ergebnis: str, ohne: Collection[str] = ()) -> list[str]:
    """Dieses Ergebnis und die gleich gerechneten der uebrigen Flaechen, wie im Projekt geordnet.

    ohne: abgewaehlte Publikumsflaechen.
    """
    je_flaeche = {projekt.ergebnisse[n].flaeche: n for n in zugehoerige(projekt, ergebnis)}
    return [je_flaeche[f] for f in projekt.publikum if f in je_flaeche and f not in ohne]


GROSSE_MARKEN = 1.8  # Faktor fuer Nummern in kleinen Karten


def gezeigte_plaetze(namen: Sequence[str], ohne: Collection[str]) -> tuple[str, ...]:
    """Hoerplaetze, die sich ein Diagramm teilen: die nicht abgewaehlten, soweit sie passen."""
    return tuple([name for name in namen if name not in ohne][:KURVEN_MAX])


def boxen(projekt: Projekt) -> list[str]:
    """Eingeschaltete Lautsprecher und Gruppen, deren Elemente alle eingeschaltet sind."""
    an = set(projekt.aktive_quellen())
    gruppen = [name for name in projekt.gruppen if an.issuperset(projekt._elemente(name))]
    return [*(name for name in projekt.quellen if name in an), *gruppen]


def gleiche_achsen(angaben: Mapping) -> tuple:
    """Solange das gleich bleibt, gilt ein Ausschnitt weiter. angaben: wie bei `zeichne`."""
    art = angaben["art"]
    wonach = [art, angaben.get("relativ"), angaben.get("richtung") if art in MIT_RICHTUNG else None]
    if art in KARTEN:
        wonach.append(angaben.get("groesse"))
    if art in ORTSBILDER:
        wonach += [angaben.get("ergebnis"), angaben.get("ort"), angaben.get("ohne_flaechen")]
        wonach.append(angaben.get("ohne_varianten"))
    return tuple(wonach)


def zeichne(
    projekt: Projekt, art: str, ziel, ergebnis: str | None = None, ort=None,
    groesse: str = "pegel", band_hz: Frequenzwahl | None = None, staende: Sequence[Projekt] = (),
    box: str | None = None, bezug: str | None = None, gewaehlt: Collection[tuple] = (),
    relativ: bool = False, bewertung: str | None = None, dpi: int | None = None,
    wegefilter: Mapping[str, float] | None = None, ohne_flaechen: Collection[str] | None = None,
    klein: bool = False, richtung: str = "beide", ausschnitt: Ausschnitt | None = None,
    ohne_varianten: Collection[str] = (),
):  # fmt: skip
    """Zeichnet ein Bild in eine Datei oder einen Puffer.

    ort: wie in `orte`; fuer `MEHRERE_PLAETZE` auch ein Tupel mit Namen.
    box: nur dieser Lautsprecher, bezug: die Ankunftszeit gegenueber diesem.
    gewaehlt: hervorgehobene Wege im Reflektogramm. Dieses gibt zurueck, wo sie im Bild liegen.
    relativ: dessen Pegel gegenueber dem Direktschall.
    bewertung: "A" oder "Z" fuer Karten des Pegels, siehe `Projekt.kartenwerte`.
    dpi: Aufloesung von Pixelbildern, sonst die fuer den Bildschirm.
    wegefilter: ordnung, bis_ms und leiser_db fuer Reflektogramm und Wege, wie bei
        `Projekt.reflexionswege`.
    ohne_flaechen: abgewaehlte Publikumsflaechen fuer die Bilder aus `FLAECHENBILDER` und die Karte.
        Ohne Angabe zeigt die Karte nur die Flaeche des Ergebnisses.
    ohne_varianten: Namen der Staende, die in "vergleich" fehlen sollen.
    klein: fuer ein Feld im Fenster, Karten dann mit grossen Nummern und ohne deren Legende.
    ausschnitt: gezeigter Teil; danach steht darin, wo die Achsen im Bild liegen.
    richtung: Schnitt der Bilder in `MIT_RICHTUNG`, wie bei `richtbild.zeichne_polar`.
    ValueError, wenn es dazu keine auswertbaren Werte gibt.
    """
    from matplotlib import rc_context

    if groesse in OHNE_BAND and art in KARTEN:
        band_hz = None
    wahl = {"groesse": groesse, "band_hz": band_hz}
    wahl["bewertung"] = bewertung if groesse == "pegel" else None
    form = {"marken": GROSSE_MARKEN, "namen": False} if klein else {}
    wegewahl = {"quellen": box, "band_hz": band_hz, "relativ": relativ, **(wegefilter or {})}
    # Namen mit $ sind keine Formeln, Schrift in SVG und PDF bleibt Text
    schrift = {"text.parse_math": False, "pdf.fonttype": 42, "svg.fonttype": "none"}
    schrift |= {} if dpi is None else {"savefig.dpi": dpi}
    with rc_context(schrift), zeige_ausschnitt(ausschnitt):
        if art == "karte" and (ohne_flaechen is None or not projekt.ergebnisse[ergebnis].flaeche):
            projekt.zeichne_karte(ergebnis, ziel, **wahl, **form)
        elif art == "ansicht":
            namen = zugehoerige(projekt, ergebnis)
            projekt.zeichne_ansicht(ziel, namen, **wahl)
        elif art == "karte" or art in FLAECHENBILDER:
            namen = flaechennamen(projekt, ergebnis, ohne_flaechen or ())
            if not namen:
                raise ValueError(
                    _t("Keine Publikumsfläche ausgewählt. Hake unter „Flächen“ mindestens eine an.")
                )
            if art == "karte":
                projekt.zeichne_karte(namen, ziel, **wahl, **form)
            elif art == "verteilung":
                projekt.zeichne_flaechen(namen, ziel, FLAECHENBILDER[art], **wahl)
            else:  # mehr Kurven waeren nicht zu unterscheiden, unter dem Titel steht, wer fehlt
                projekt.zeichne_flaechen(namen[:KURVEN_MAX], ziel, FLAECHENBILDER[art])
        elif art == "vergleich":
            andere = vergleichbare(projekt, ergebnis, staende)
            gewollt = [p for p in staende if p.name not in ohne_varianten]
            gewollt = [p for p in gewollt if p is projekt or p in andere]
            if len(gewollt) < 2:
                raise ValueError(
                    _t("Ein Vergleich braucht zwei Varianten. Hake unter „Varianten“ mehr an.")
                )
            erster, *weitere = gewollt
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # der Empfangsradius darf sich unterscheiden
                erster.zeichne_vergleich(ergebnis, weitere, ziel, **wahl)
        elif art == "differenz":
            (gegen,) = [p for p in staende if p.name == ort]
            projekt.zeichne_differenz(ergebnis, gegen, ziel, **wahl)
        elif art == "reflektogramm":
            return projekt.zeichne_reflektogramm(ort, ziel, gewaehlt=gewaehlt, **wegewahl)
        elif art == "wege":
            wege = projekt.reflexionswege(ort, **wegewahl)
            projekt.zeichne_ansicht(ziel, plaetze=[ort], wege=wege)
        elif art == "ankunftszeit":
            wo, _, name = ort.partition(":")
            projekt.zeichne_ankunftszeit(ziel, **{wo: name}, quellen=box, bezug=bezug, **form)
        elif art == "polar":
            projekt.zeichne_polar(ort, ziel, richtung=richtung)
        elif art == "richtdiagramm":
            projekt.zeichne_richtdiagramm(ort, ziel, richtung=richtung)
        elif art == "ballon":
            projekt.zeichne_ballon(ort, ziel)
        else:
            if ort == ():
                raise ValueError(
                    _t("Kein Hörplatz ausgewählt. Hake unter „Hörplätze“ mindestens einen an.")
                )
            angaben = {"band_hz": band_hz} if art == "energie_zeit_kurve" else {}
            projekt.zeichne_diagramm(ergebnis, ziel, art, ort, **angaben)
    return None
