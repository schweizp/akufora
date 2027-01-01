# SPDX-License-Identifier: GPL-3.0-or-later
"""Werte eines Ergebnisses fuer die Anzeige: Karte im Raum und Tabelle der Hoerplaetze."""

from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass

import numpy as np

from akufora.darstellung import MAX_FESTE_STUFEN
from akufora.farbskala import differenzskala
from akufora.flaechenvergleich import gewichte_m2
from akufora.groessen import GROESSEN, Frequenzwahl, beschrifte_sti
from akufora.karte import (
    MAX_ISOLINIEN,
    MAX_STUFEN,
    Einfaerbung,
    _dezimal,
    _grenzen,
    _stellen,
    _unterschied,
    _zieltext,
    bezugstext,
    isolinien_m,
    passende_stufe,
    runde_grenzen,
)
from akufora.oberflaeche.bearbeiten import ortstext
from akufora.oberflaeche.sprache import groessenname
from akufora.oberflaeche.sprache import uebersetze as _t
from akufora.projekt import Projekt
from akufora.publikum import flaechenstatistik, haeufigkeit
from akufora.texte import zahlentext
from akufora.vergleich import _STELLEN, _kennwerte, _namen
from akufora.webansicht import zugehoerige

OHNE_BAND = {"sti", "sprachpegel", "echo_sprache", "echo_musik"}
#: Spalten der Tabelle: Groesse und Nachkommastellen
SPALTEN = {"pegel": 1, "t30": 2, "edt": 2, "c50": 1, "c80": 1, "d50": 2, "sti": 2}


@dataclass(frozen=True, eq=False)
class Karte:
    """zellen_m (P, 4, 3) und farben (P, 3); stufen: (Farbe, Text) von oben nach unten.

    einfarbig: so viele der letzten stufen gehoeren zum Toleranzband.
    anteile: zu jeder Stufe der Anteil der Flaeche (0..1), der ihre Farbe hat.
    verfehlt (P,): Plaetze ausserhalb des Zielbereichs, None ohne einen.
    linien: Isolinien als (Text, Strecken (K, 2, 3)).
    hoehen_m (P,) und linienhoehen_m je Isolinie: so weit ueber zellen_m und linien gelten sie.
    werte (P,) gelten an den Orten punkte_m (P, 3); wertetext macht daraus Zahl und Einheit.
    """

    zellen_m: np.ndarray
    farben: np.ndarray
    stufen: list[tuple[str, str]]
    anteile: list[float]
    beschriftung: str
    statistik: str
    werte: np.ndarray
    punkte_m: np.ndarray
    wertetext: Callable[[float], str]
    verfehlt: np.ndarray | None
    linien: list[tuple[str, np.ndarray]]
    einfarbig: int
    hoehen_m: np.ndarray
    linienhoehen_m: list[float]

    def ablesung(self, nr: int) -> str:
        """Wert und Ort eines Platzes, in zwei Zeilen."""
        wert = self.werte[nr]
        text = self.wertetext(wert) if np.isfinite(wert) else _t("nicht auswertbar")
        return f"{text}\n{ortstext(self.punkte_m[nr])}"


def hat_kurve(projekt: Projekt, ergebnis: str) -> bool:
    """Ob es ausser dem Pegel weitere Groessen gibt."""
    return projekt.ergebnisse[ergebnis].verfahren in {"energie_zeit_kurve", "impulsantwort"}


def pruefe_vergleich(projekt: Projekt, gegen: Projekt, ergebnis: str, gleiche_plaetze=True):
    """ValueError mit dem Grund, wenn sich beide Ergebnisse nicht vergleichen lassen.

    gleiche_plaetze: ob auch die Orte der Plaetze gleich sein muessen, nicht nur ihr Name.
    """
    if ergebnis not in gegen.ergebnisse:
        raise ValueError(
            _t(
                "„{ergebnis}“ ist in „{name}“ noch nicht gerechnet.",
                ergebnis=ergebnis,
                name=gegen.name,
            )
        )
    e, anderes = projekt.ergebnisse[ergebnis], gegen.ergebnisse[ergebnis]
    for p in (projekt, gegen):
        if not p.ist_aktuell(ergebnis):
            raise ValueError(
                _t(
                    "„{ergebnis}“ ist in „{name}“ veraltet, bitte neu rechnen.",
                    ergebnis=ergebnis,
                    name=p.name,
                )
            )
    if any(getattr(e, f) != getattr(anderes, f) for f in ("verfahren", "flaeche", "schnitt")):
        raise ValueError(
            _t(
                "„{ergebnis}“ ist in „{name}“ mit anderem Verfahren gerechnet.",
                ergebnis=ergebnis,
                name=gegen.name,
            )
        )
    if e.punkte != anderes.punkte or (
        gleiche_plaetze and not np.array_equal(_punkte_m(projekt, e), _punkte_m(gegen, anderes))
    ):
        raise ValueError(
            _t("„{name}“ hat andere Plätze, deshalb gibt es keinen Unterschied.", name=gegen.name)
        )


def pruefe_karte(
    projekt: Projekt, ergebnis: str, groesse: str, band_hz: Frequenzwahl | None,
    gegen: Projekt | None = None,
):  # fmt: skip
    """ValueError mit dem Grund, wenn es die Karte nicht geben kann; rechnet nichts."""
    projekt.pruefe_groesse(ergebnis, groesse, band_hz)
    if gegen is not None:
        pruefe_vergleich(projekt, gegen, ergebnis)
        gegen.pruefe_groesse(ergebnis, groesse, band_hz)


def ohne_auswertung(
    projekt: Projekt, ergebnisse: Sequence[str], groesse: str, gegen: Projekt | None = None
) -> list[tuple[Projekt, str]]:
    """Ergebnisse aus aelteren Projektdateien, deren Groessen fuer die Karte noch fehlen."""
    if groesse == "pegel":
        return []
    return [
        (p, name)
        for p in filter(None, (projekt, gegen))
        for name in ergebnisse
        if name in p.ergebnisse and hat_kurve(p, name) and p.ergebnisse[name].auswertung is None
    ]


def _punkte_m(projekt: Projekt, e) -> np.ndarray:
    if e.punkte:
        return np.array([projekt.punkte_m[name] for name in e.punkte], dtype=float)
    return projekt.ergebnisort(e).punkte_m


def _mit_vorzeichen(wert: float, stellen: int) -> str:
    wert = round(float(wert), stellen) + 0.0
    return ("+" if wert > 0 else "±" if wert == 0 else "") + _dezimal(wert, stellen)


def karte(
    projekt: Projekt, ergebnis: str, groesse: str, band_hz: Frequenzwahl | None,
    gegen: Projekt | None = None, mit: Sequence[str] = (), bewertung: str | None = None,
) -> Karte:  # fmt: skip
    """Karte eines Ergebnisses auf Publikumsflaeche oder Schnittebene.

    mit: Ergebnisse auf weiteren Flaechen in derselben Karte und Farbskala, siehe `zugehoerige`.
        Was sich nicht auswerten oder vergleichen laesst, fehlt.
    gegen: Variante, deren Werte abgezogen werden.
    bewertung: "A" oder "Z" fuer den Pegel, siehe `Projekt.kartenwerte`.
    ValueError, wenn ein Ergebnis fehlt, veraltet oder an keinem Platz auswertbar ist.
    """
    pruefe_karte(projekt, ergebnis, groesse, band_hz, gegen)
    e = projekt._kartenergebnis(ergebnis)
    zahl = _dezimal

    def hole(name):
        if gegen is None:
            return projekt._werte(projekt._kartenergebnis(name), groesse, band_hz, bewertung)
        pruefe_vergleich(projekt, gegen, name)
        werte, andere, text, vorgaben = projekt._gegenueber(
            gegen, name, groesse, band_hz, bewertung
        )
        return _unterschied(werte, andere), text, vorgaben

    werte, text, vorgaben = hole(ergebnis)
    teile = [(e, werte)]
    for name in mit:
        try:
            teile.append((projekt._kartenergebnis(name), hole(name)[0]))
        except ValueError:
            continue
    werte = np.concatenate([w for _, w in teile])
    orte = [projekt.ergebnisort(teil) for teil, _ in teile]
    # Verschiedene Raster: Jeder Platz zaehlt mit den Quadratmetern, fuer die er steht
    gewichte = np.concatenate([gewichte_m2(o) for o in orte]) if len(teile) > 1 else None
    if gegen is None:
        vorgaben = {**vorgaben, **projekt._darstellung(groesse)}
        skala_, auflagen = projekt._farbskala(None, groesse), projekt._auflagen(groesse)
        if "ziel" not in auflagen and GROESSEN[groesse].hoechstens is not None:
            auflagen["ziel"] = (-np.inf, GROESSEN[groesse].hoechstens)  # wie `zeichne_karte`
    else:
        zahl = _mit_vorzeichen
        text = _t(
            "{text}, „{name}“ minus „{name2}“", text=text, name=projekt.name, name2=gegen.name
        )
        vorgaben = {"stufe": 1.0, **vorgaben}
        skala_, auflagen = differenzskala(werte, vorgaben["stufe"]), {}
    if not np.isfinite(werte).any():
        raise ValueError(_t("{text}: an keinem Platz auswertbar", text=text))
    oben = 98 if e.schnitt else 100  # wie in `zeichne_karte`
    skala = Einfaerbung(werte, farbskala=skala_, oben_prozent=oben, gewichte=gewichte, **vorgaben)
    grenzen, einheit = skala.grenzen, f" {skala.einheit}".rstrip()
    zahlen = [_dezimal(g, _stellen(grenzen)) for g in grenzen]
    mitten = (grenzen[1:] + grenzen[:-1]) / 2
    # Plaetze mit der Farbe des Toleranzbands zaehlen nur dort
    ohne_band = werte.copy()
    for wahl, _, _ in skala.einfarbig:
        ohne_band[wahl] = np.nan
    unter, *je_stufe, ueber = haeufigkeit(ohne_band, grenzen, gewichte)
    # Stufen, die ganz unter einer eigenen Farbe des Toleranzbands liegen, kommen nicht vor
    frei = [not _verdeckt(skala, a, b) for a, b in zip(grenzen[:-1], grenzen[1:], strict=True)]
    stufen = [
        (mitte, _t("{von} bis {bis}{einheit}", von=von, bis=bis, einheit=einheit), anteil)
        for mitte, von, bis, da, anteil in zip(
            mitten, zahlen[:-1], zahlen[1:], frei, je_stufe, strict=True
        )
        if da
    ]
    if skala.pfeile in {"min", "both"}:
        stufen.insert(
            0, (-1e300, _t("unter {zahlen}{einheit}", zahlen=zahlen[0], einheit=einheit), unter)
        )
    if skala.pfeile in {"max", "both"}:
        stufen.append(
            (1e300, _t("über {zahlen}{einheit}", zahlen=zahlen[-1], einheit=einheit), ueber)
        )
    farben = skala.tabelle(skala.norm(np.array([w for w, _, _ in stufen])))[:, :3]
    legende = [
        ("#" + "".join(f"{round(255 * x):02x}" for x in farbe), text_)
        for farbe, (_, text_, _) in zip(farben, stufen, strict=True)
    ][::-1]
    anteile = [float(a) for _, _, a in stufen][::-1]
    legende += [(farbe, text_) for _, farbe, text_ in skala.einfarbig]
    anteile += [float(np.average(wahl, weights=gewichte)) for wahl, _, _ in skala.einfarbig]
    ziel = auflagen.get("ziel")
    s, n = flaechenstatistik(werte, ziel, gewichte), max(1, _stellen(grenzen))
    statistik = _t(
        "{plaetze}: Mittel {mittel}{einheit}, {minimum} bis {maximum}{einheit}, "
        "Standardabweichung {standardabweichung}{einheit}",
        plaetze=_t("{anzahl} Plätze", anzahl=len(werte))
        if gewichte is None
        else _t("{anzahl} Plätze, nach m² gewichtet", anzahl=len(werte)),
        mittel=zahl(s.mittel, n),
        einheit=einheit,
        minimum=zahl(s.minimum, n),
        maximum=zahl(s.maximum, n),
        standardabweichung=_dezimal(s.standardabweichung, max(SPALTEN.get(groesse, 1), n)),
    )
    if ziel is not None:
        anteil = zahlentext(f"{100 * s.anteil_im_ziel:.0f}")
        statistik += _t(
            "\n{anteil} % im Ziel ({ziel}{einheit}), übrige schraffiert",
            anteil=anteil,
            ziel=_zieltext(ziel),
            einheit=einheit,
        )
    if skala.toleranzband is not None:
        da = np.isfinite(werte)
        anteil = np.average(skala.im_band[da], weights=None if gewichte is None else gewichte[da])
        statistik += _t(", {wert} % im Toleranzband", wert=zahlentext(f"{100 * anteil:.0f}"))
        statistik += bezugstext(skala)
    if s.ohne_wert:
        statistik += _t(", {ohne_wert} ohne Wert", ohne_wert=s.ohne_wert)
    for teil, w in teile if len(teile) > 1 else ():
        if np.isfinite(w).any():
            t = flaechenstatistik(w)
            statistik += _t(
                "\n{flaeche}: Mittel {mittel}{einheit}, {minimum} bis {maximum}{einheit}",
                flaeche=teil.flaeche,
                mittel=zahl(t.mittel, n),
                einheit=einheit,
                minimum=zahl(t.minimum, n),
                maximum=zahl(t.maximum, n),
            )
    if gegen is not None:
        strahlen = {p.ergebnisse[ergebnis].angaben.get("strahlen") for p in (projekt, gegen)}
        if len(strahlen) > 1:
            statistik += _t("\nAchtung: mit verschiedener Genauigkeit gerechnet")
    linien = auflagen.get("isolinien") or ()
    if linien is True:
        linien = runde_grenzen(grenzen, MAX_ISOLINIEN)
    hoehen = [(ort.punkte_m - ort.zellen_m.mean(axis=1))[:, 2].round(6) for ort in orte]
    linien = [
        (linie, float(hoehe[0]))
        for ort, hoehe, (_, w) in zip(orte, hoehen, teile, strict=True)
        if len(linien)
        for linie in isolinien_m(ort, w, linien).items()
    ]
    stellen = max(SPALTEN.get(groesse, 1), n)
    return Karte(
        zellen_m=np.concatenate([ort.zellen_m for ort in orte]),
        farben=skala.farben(),
        stufen=legende,
        anteile=anteile,
        beschriftung=text,
        statistik=statistik,
        werte=werte,
        punkte_m=np.concatenate([ort.punkte_m for ort in orte]),
        wertetext=lambda wert: f"{zahl(wert, stellen)}{einheit}",
        verfehlt=None if ziel is None else (werte < ziel[0]) | (werte > ziel[1]),
        linien=[(_dezimal(w, _stellen(np.array([w]))), strecken) for (w, strecken), _ in linien],
        einfarbig=len(skala.einfarbig),
        hoehen_m=np.concatenate(hoehen),
        linienhoehen_m=[hoehe for _, hoehe in linien],
    )


def _verdeckt(skala: Einfaerbung, von: float, bis: float) -> bool:
    band = skala.toleranzband
    if band is None:
        return False
    unten, oben = band.grenzen
    bereiche = [(unten, oben)]
    bereiche += [(-np.inf, unten)] if band.farbe_unter else []
    bereiche += [(oben, np.inf)] if band.farbe_ueber else []
    return any(a - 1e-9 <= von and bis <= b + 1e-9 for a, b in bereiche)


def gemeinsame_grenzen(
    staende: Sequence[Projekt], ergebnis: str, groesse: str, band_hz: Frequenzwahl | None,
    stufe: float, bewertung: str | None = None,
) -> tuple[float, float] | None:  # fmt: skip
    """Enden einer Skala, die fuer dieses Ergebnis in allen Staenden passt; None ohne Werte."""
    werte, hoechster = _werte_aller(staende, ergebnis, groesse, band_hz, bewertung)
    if len(werte) == 0:
        return None
    grenzen = np.round(_grenzen(werte, stufe, hoechster, MAX_FESTE_STUFEN), 9)
    return float(grenzen[0]), float(grenzen[-1])


def gemeinsame_stufe(
    staende: Sequence[Projekt],
    ergebnis: str,
    groesse: str,
    band_hz: Frequenzwahl | None,
    stufenzahl: int = MAX_STUFEN,
    bewertung: str | None = None,
) -> float:
    """Automatische Stufe fuer dieses Ergebnis in allen Staenden, ohne Werte die uebliche."""
    werte, hoechster = _werte_aller(staende, ergebnis, groesse, band_hz, bewertung)
    ueblich = GROESSEN[groesse].stufe
    return passende_stufe(werte, ueblich, hoechster, stufenzahl) if len(werte) else ueblich


def _werte_aller(staende, ergebnis, groesse, band_hz, bewertung) -> tuple[np.ndarray, float]:
    """Endliche Werte aller Staende und das obere Ende der Skala wie in `zeichne_karte`."""
    alle, oben = [], 100
    for p in staende:
        try:
            for name in zugehoerige(p, ergebnis):
                alle.append(p.kartenwerte(name, groesse, band_hz, bewertung))
        except (KeyError, ValueError):  # nicht gerechnet, veraltet oder nicht auswertbar
            continue
        oben = 98 if p.ergebnisse[ergebnis].schnitt else 100
    werte = np.concatenate([w[np.isfinite(w)] for w in alle]) if alle else np.empty(0)
    return werte, float(np.percentile(werte, oben)) if len(werte) else np.nan


def tabelle(
    projekt: Projekt, ergebnis: str, gegen: Projekt | None = None
) -> tuple[list[str], list[list[str]]]:
    """Ueberschriften und je Hoerplatz eine Zeile; ein Strich, wo es keinen Wert gibt.

    gegen: Variante; der Unterschied zu ihr steht in Klammern, sofern sie dasselbe Ergebnis hat.
    """
    if gegen is not None:
        try:
            pruefe_vergleich(projekt, gegen, ergebnis)
        except ValueError:
            gegen = None
    e = projekt.ergebnisse[ergebnis]
    koepfe, spalten = [_t("Hörplatz")], [list(e.punkte)]
    for groesse in SPALTEN if hat_kurve(projekt, ergebnis) else ["pegel"]:
        art, stellen = GROESSEN[groesse], SPALTEN[groesse]
        name = groessenname(groesse)
        werte = _platzwerte(projekt, ergebnis, groesse)
        einheit = art.einheit
        if groesse == "pegel":
            einheit = "dB" if e.verfahren == "wellen" else "dB(A)"
        koepfe.append(_t("{name} in {einheit}", name=name, einheit=einheit) if einheit else name)
        texte = [_dezimal(w, stellen) if np.isfinite(w) else "–" for w in werte]
        if gegen is not None:
            # Unterschied der gerundeten Zahlen, damit die Zeile in sich stimmt
            andere = np.round(_platzwerte(gegen, ergebnis, groesse), stellen)
            texte = [
                f"{t} ({_mit_vorzeichen(d, stellen)})" if np.isfinite(d) else t
                for t, d in zip(texte, _unterschied(np.round(werte, stellen), andere), strict=True)
            ]
        spalten.append(texte)
    if e.iacc_mittel is not None:
        frueher = None if gegen is None else gegen.ergebnisse[ergebnis].iacc_mittel
        for i, kopf in enumerate((_t("IACC früh"), _t("IACC spät"))):
            werte = np.round(e.iacc_mittel[i], 2)
            texte = [_dezimal(w, 2) if np.isfinite(w) else "–" for w in werte]
            if frueher is not None:
                abstand = werte - np.round(frueher[i], 2)
                texte = [
                    f"{t} ({_mit_vorzeichen(d, 2)})" if np.isfinite(d) else t
                    for t, d in zip(texte, abstand, strict=True)
                ]
            koepfe.append(kopf)
            spalten.append(texte)
    return koepfe, [list(zeile) for zeile in zip(*spalten, strict=True)]


def flaechenwerte(
    projekt: Projekt, flaeche: str, gegen: Projekt | None = None
) -> dict[str, list[tuple[str, str, str]] | None]:
    """Je Ergebnis auf dieser Publikumsflaeche Groesse, Mittel und Bereich; None, wenn veraltet.

    gegen: Variante; der Unterschied der Mittel zu ihr steht in Klammern, sofern sie dasselbe
    Ergebnis hat.
    """
    alle = {}
    for name, e in projekt.ergebnisse.items():
        if e.flaeche != flaeche:
            continue
        if not projekt.ist_aktuell(name):
            alle[name] = None
            continue
        werte, andere = _kennwerte(projekt, e), {}
        if gegen is not None:
            with suppress(ValueError):
                pruefe_vergleich(projekt, gegen, name)
                andere = _kennwerte(gegen, gegen.ergebnisse[name])
        texte = {**_namen(e), "STI": beschrifte_sti(projekt.sprache)}
        zeilen = []
        for groesse, w in werte.items():
            stellen, mittel, bereich = _STELLEN[groesse], "–", _t("nicht auswertbar")
            if np.isfinite(w).any():
                s = flaechenstatistik(w)
                mittel = _dezimal(s.mittel, stellen)
                bereich = _t(
                    "{minimum} bis {maximum}",
                    minimum=_dezimal(s.minimum, stellen),
                    maximum=_dezimal(s.maximum, stellen),
                )
                if np.isfinite(andere.get(groesse, np.nan)).any():
                    # Unterschied der gerundeten Zahlen wie in der Tabelle der Hoerplaetze
                    anderes = flaechenstatistik(andere[groesse]).mittel
                    unterschied = round(s.mittel, stellen) - round(anderes, stellen)
                    mittel += f" ({_mit_vorzeichen(unterschied, stellen)})"
            zeilen.append((texte[groesse], mittel, bereich))
        alle[name] = zeilen
    return alle


def _platzwerte(projekt: Projekt, ergebnis: str, groesse: str) -> np.ndarray:
    """Wie `Projekt.kartenwerte`, aber nan statt eines Fehlers, wenn kein Platz auswertbar ist."""
    try:
        return projekt.kartenwerte(ergebnis, groesse)
    except ValueError:
        if not projekt.ist_aktuell(ergebnis):
            raise
        return np.full(len(projekt.ergebnisse[ergebnis].punkte), np.nan)
