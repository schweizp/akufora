# SPDX-License-Identifier: GPL-3.0-or-later
"""Report eines Projekts als PDF (Pflichtenheft F15), auf Deutsch oder Englisch.

A4-Seiten mit Raumdaten, Lautsprecher- und Materialliste, Karten, Kennwerten je Hoerplatz,
Diagrammen sowie Annahmen und Grenzen. Tabellen und Texte sind durchsuchbar, Karten, Ansicht und
Diagramme sind Bilder. Braucht matplotlib, Extra "karte".
"""

import io
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from functools import cache
from pathlib import Path

import numpy as np

from akufora import fortschritt
from akufora.benutzerdatenbank import _ersetze
from akufora.darstellung import Darstellung
from akufora.diagramm import KURVEN_MAX, _hertz
from akufora.direktschall import Quelle, kugel, niere, summenpegel
from akufora.farbskala import STANDARD, Farbskala
from akufora.fdtd import Wellenfeld
from akufora.filter import Glocke, Hochpass, TerzEQ, bandenergie
from akufora.flaechenvergleich import rechenart
from akufora.geometrie import Material, Raum
from akufora.groessen import beschrifte_sti
from akufora.gruppe import LineArray
from akufora.impulsantwort import Impulsantwort
from akufora.karte import (
    _LINIE,
    _NEBENTEXT,
    _TEXT,
    MAX_STUFEN,
    _dezimal,
    _grenzen,
    automatische_grenzen,
)
from akufora.kennung import kennung
from akufora.kennwerte import kennwerte
from akufora.materialien import aus_oktaven
from akufora.projekt import (
    Ergebnis,
    Projekt,
    _auswertung,
    _programmversion,
    _summenpegel,
    _terzpegel,
)
from akufora.raytracing import EnergieZeitKurve
from akufora.texte import textsprache, zahlentext
from akufora.texte import uebersetze as _t

BREITE_PT, HOEHE_PT = 595.3, 841.9  # A4
RAND_PT = 45.0
NUTZBREITE_PT = BREITE_PT - 2 * RAND_PT
BILDERANTEIL = 0.85  # an der Rechenzeit; der Rest ist das Schreiben der Seiten
BILD_DPI = 200  # bezogen auf die Originalgroesse; im Report rund 280
MAX_FLATTERECHOS = 10  # im Report; alle liefert Projekt.flatterechos
OKTAVEN = {125: 8, 250: 11, 500: 14, 1000: 17, 2000: 20, 4000: 23}  # Nummer der mittleren Terz

#: Angaben zur 3D-Ansicht, mit denen sie eine andere Skala braucht als die Karten
_EIGENE_SKALA = {
    "ergebnisse", "groesse", "band_hz", "bewertung", "farbskala", "stufe", "grenzen",
    "automatisch", "stufenzahl", "toleranzband",
}  # fmt: skip

_VERFAHREN = {
    "direktschall": "Direktschall, Quellen phasenrichtig summiert, ohne Verdeckung",
    "reflexionen": "Direktschall und Spiegelquellen, phasenrichtig summiert",
    "wellen": "Wellenrechnung (FDTD), nur Bassbereich",
    "energie_zeit_kurve": "Spiegelquellen und Ray Tracing",
    "impulsantwort": "Breitband-Impulsantwort: Wellenrechnung im Bass, darüber geometrisch",
}
_ANGABEN = {  # Parameter der Rechnung: Text und Einheit
    "ordnung": ("Reflexionen bis Ordnung", ""),
    "spiegelordnung": ("Spiegelquellen bis Ordnung", ""),
    "strahlen": ("Strahlen je Quelle", ""),
    "radius_m": ("Radius der Empfangskugeln", " m"),
    "f_max_hz": ("Grenze der Wellenrechnung", " Hz"),
    "dauer_s": ("Dauer", " s"),
}
_GRENZEN = {
    "direktschall": [
        "Der reine Direktschall enthält weder Reflexionen noch Nachhall und beachtet keine "
        "Hindernisse. Im Raum ist es lauter, hinter Säulen oder unter Rängen leiser."
    ],
    "reflexionen": [
        "Direktschall und frühe Reflexionen ohne Nachhall: In halligen Räumen ist der "
        "Gesamtpegel vor allem auf den hinteren Plätzen höher. Gebeugter Schall ersetzt "
        "verdeckten Direktschall und verdeckte Reflexionen; hinter runden Säulen fehlt er."
    ],
    "wellen": [
        "Die Wellenrechnung gilt nur bis zur angegebenen Grenzfrequenz. Einzelne Raummoden "
        "bestimmen dort Pegel und Nachhall; wenige Zentimeter oder Prozent bei den Raummaßen "
        "verschieben sie."
    ],
    "energie_zeit_kurve": [
        "Spiegelquellen und Ray Tracing addieren Energien ohne Phase, nur Elemente "
        "eines Line-Arrays oder einer Gruppe wirken phasenrichtig zusammen. Unterhalb der "
        "Schröder-Frequenz des Raums gilt das nur eingeschränkt. Beugung um Kanten ist für "
        "Direktschall und frühe Reflexionen enthalten, nicht für den Nachhall.",
        "Ray Tracing ist ein Zufallsverfahren. Je weniger Strahlen und je kleiner die "
        "Empfangskugeln, desto stärker streuen die Werte, am meisten Nachhallzeit und C80. Große "
        "Unterschiede zwischen Nachbarplätzen sind dann kein Merkmal des Raums.",
    ],
    "impulsantwort": [
        "Die Impulsantwort setzt sich aus Wellenrechnung und geometrischer Rechnung zusammen. "
        "Oberhalb der Grenzfrequenz ist ihr Nachhall statistisch nachgebildet, einzelne "
        "Ausschläge darin haben keine Entsprechung im Raum."
    ],
}
_ALLGEMEIN = [
    "Die Ergebnisse sind Vorhersagen, keine Messwerte. Sie sind höchstens so genau wie "
    "Raummodell, Materialdaten und Lautsprecherdaten.",
    "Lautsprecher sind Punktquellen mit Richtcharakteristik. Nahfeld, Verzerrungen und "
    "Leistungsgrenzen (Limiter) sind nicht berücksichtigt; alle Lautsprecher bekommen dasselbe "
    "Signal.",
    "Genauigkeit im Vergleich mit Messungen in drei Räumen (BRAS, 500 Hz bis 8 kHz, "
    "Spiegelquellen und Ray Tracing): Nachhallzeit T20 im Mittel 5 bis 17 % Abweichung, C80 0,4 "
    "bis 2,2 dB. Im Bass war T20 in einem Raum je nach Materialdaten 20 % zu lang bis rund doppelt "
    "so lang wie gemessen.",
]


def erstelle_report(
    projekt: Projekt,
    pfad: str | Path,
    ergebnisse: Sequence[str] | None = None,
    titel: str | None = None,
    bearbeiter: str = "",
    karten: Mapping[str, Mapping] | None = None,
    ansicht: Mapping | None = None,
    weitere_bilder: Mapping[str, str | Path] | None = None,
    sprache: str = "de",
    flatterechos: bool = False,
):
    """Schreibt den Report als PDF; bei einem Fehler bleibt eine vorhandene Datei unversehrt.

    ergebnisse: Namen der Ergebnisse in der gewuenschten Reihenfolge; ohne Angabe alle, die noch
        zum Modell passen. Veraltete fehlen dann mit einer Warnung, ausdruecklich genannte sind
        ein Fehler.
    karten: je Ergebnis Angaben fuer dessen Pegelkarte, etwa {"Parkett": {"stufe": 1}}, siehe
        `Projekt.zeichne_karte`.
    ansicht: Angaben fuer die 3D-Ansicht, etwa {"ohne": ["Decke"]}, siehe
        `Projekt.zeichne_ansicht`.
    weitere_bilder: Bildunterschrift und Bilddatei (PNG, JPEG), etwa Differenzkarten.
    flatterechos: Abschnitt mit parallelen Flaechen, siehe `Projekt.flatterechos`; rechnet je nach
        Raum bis zu einer Minute.
    sprache: "de" oder "en"; Namen aus dem Projekt und Quellenangaben bleiben unveraendert.
    """
    try:
        from matplotlib import rc_context
        from matplotlib.backends.backend_pdf import PdfPages
    except ImportError as fehler:
        raise ImportError('Der Report braucht matplotlib: pip install "akufora[karte]"') from fehler

    wahl = _waehle(projekt, ergebnisse)
    karten = dict(karten or {})
    if fehlt := [n for n in karten if n not in wahl or not _auf_flaeche(wahl[n])]:
        raise ValueError(f"Keine Karte im Report zu: {', '.join(fehlt)}")
    if any("werte" in angaben for angaben in karten.values()):
        raise ValueError("Pegelkarten im Report nehmen keine eigenen Werte, siehe weitere_bilder")
    titel = titel or projekt.name
    # Namen mit $ sind keine Formeln; Schrift als TrueType einbetten, damit der Text suchbar ist
    schrift = {"text.parse_math": False, "pdf.fonttype": 42, "savefig.dpi": BILD_DPI}
    with textsprache(sprache), rc_context(schrift):
        seiten = _Ablauf()
        _deckblatt(seiten, projekt, titel, bearbeiter, wahl, dict(ansicht or {}))
        _lautsprecher(seiten, projekt)
        if projekt.raum:
            _materialien(seiten, projekt.rechenraum)
        if flatterechos:
            _flatterechos(seiten, projekt)
        _flaechen(seiten, projekt, wahl, karten)
        _flaechenvergleich(seiten, projekt, wahl)
        _hoerplaetze(seiten, projekt, wahl)
        if weitere_bilder:
            seiten.ueberschrift(_t("Weitere Bilder"))
            for text, datei in weitere_bilder.items():
                seiten.bild(datei, text)
        _materialeinfluss(seiten, projekt)
        _annahmen(seiten, projekt, wahl)
        with fortschritt.anteilig(0.0, BILDERANTEIL):
            fertige = seiten.fuehre_aus(_Seiten(titel)).fertige()

        def schreibe(ziel):
            angaben = {"Title": titel, "Creator": f"Akufora {_programmversion()}".strip()}
            if bearbeiter:
                angaben["Author"] = bearbeiter
            with PdfPages(ziel, metadata=angaben) as pdf:
                for nr, bild in enumerate(fertige):
                    with fortschritt.anteilig(BILDERANTEIL, 1.0):
                        fortschritt.melde("Seiten", nr / len(fertige))
                    pdf.savefig(bild)

        _ersetze(Path(pfad), schreibe)


def _waehle(projekt: Projekt, namen: Sequence[str] | None) -> dict[str, Ergebnis]:
    if namen is None:
        namen = [n for n in projekt.ergebnisse if projekt.ist_aktuell(n)]
        if alt := [n for n in projekt.ergebnisse if n not in namen]:
            warnings.warn(f"Veraltet und nicht im Report: {', '.join(alt)}", stacklevel=4)
    else:
        namen = [namen] if isinstance(namen, str) else namen
        for name in namen:
            if name not in projekt.ergebnisse:
                raise ValueError(f"Ergebnis '{name}' gibt es nicht")
            projekt._pruefe_aktuell(name)
    return {n: projekt.ergebnisse[n] for n in namen}


def _auf_flaeche(e: Ergebnis) -> bool:
    return bool(e.flaeche or e.schnitt)


def _vergleichbar(a: Ergebnis, b: Ergebnis) -> bool:
    return rechenart(a) == rechenart(b)


def _pegelart(e: Ergebnis) -> str:
    """Beschriftung des Pegels; nur gleich beschriftete Karten teilen eine Skala.

    Mit Reflexionen und Nachhall ist der Pegel viel gleichmaessiger: In einer Skala mit dem reinen
    Direktschall waeren seine Karten fast einfarbig.
    """
    if e.verfahren == "direktschall":
        return _t("Direktschall dB(A), 20 Hz bis 10 kHz")
    return _summenpegel(e)[1]


def _gemeinsame_grenzen(wahl, werte: dict[str, np.ndarray], angaben: dict) -> np.ndarray:
    """Stufengrenzen fuer alle Karten einer Groesse im Report.

    angaben: stufe und die Vorgaben des Projekts. Auf Schnittebenen zaehlen wie in `zeichne_karte`
    die lautesten 2 % dicht an den Lautsprechern nicht.
    """
    werte = {n: w[np.isfinite(w)] for n, w in werte.items()}
    werte = {n: w for n, w in werte.items() if len(w)}
    oben = max(np.percentile(w, 98 if wahl[n].schnitt else 100) for n, w in werte.items())
    alle, zahl = np.concatenate([*werte.values()]), angaben.get("stufenzahl", MAX_STUFEN)
    if not angaben.get("automatisch"):
        return _grenzen(alle, angaben["stufe"], oben, zahl)
    band = angaben.get("toleranzband")
    band = () if band is None or band.bezug else band.grenzen  # sonst je Karte ein anderes
    return automatische_grenzen(alle, angaben["stufe"], oben, zahl, band)


def _mit_nachhall(e: Ergebnis) -> bool:
    return e.mit_nachhall


def _kurve(e: Ergebnis) -> EnergieZeitKurve | None:
    if isinstance(e.daten, Impulsantwort):
        return e.daten.energie_zeit_kurve()
    return e.daten if isinstance(e.daten, EnergieZeitKurve) else None


# Inhalt


def _deckblatt(seiten, projekt, titel, bearbeiter, wahl, ansicht):
    seiten.text(titel, groesse=20, fett=True, abstand=4)
    zeile = _t("Raumakustik-Simulation mit Akufora, {tag:%d.%m.%Y}", tag=date.today())
    seiten.text(zeile + (f", {bearbeiter}" if bearbeiter else ""), farbe=_NEBENTEXT, abstand=10)
    if projekt.beschreibung:
        seiten.text(projekt.beschreibung, abstand=10)
    if projekt.raum:
        # Ein Bild zeigt nur Karten desselben Verfahrens, ihre Skala gilt im ganzen Report
        flaechen: dict[str, str] = {}
        for name, e in wahl.items():
            erste = next(iter(flaechen.values()), name)
            if e.flaeche and _vergleichbar(e, wahl[erste]):
                flaechen.setdefault(e.flaeche, name)
        skala = {"stufe": 3.0, **projekt._darstellung("pegel")}
        art = _pegelart(wahl[next(iter(flaechen.values()))]) if flaechen else ""
        unterzeile = {}
        if flaechen and not ansicht.keys() & {"ergebnisse", "groesse", "band_hz", "bewertung",
                                              "ballon_hz"}:  # fmt: skip
            unterzeile = {"unterzeile": f"{', '.join(flaechen.values())}: {art}"}
        if flaechen and "grenzen" not in skala and not ansicht.keys() & _EIGENE_SKALA:
            pegel = {
                n: _summenpegel(e)[0]
                for n, e in wahl.items()
                if _auf_flaeche(e) and _pegelart(e) == art
            }
            skala = {"grenzen": _gemeinsame_grenzen(wahl, pegel, skala)}
        else:
            skala = {}
        seiten.zeichne(
            projekt.zeichne_ansicht,
            **{
                **skala,
                **unterzeile,
                "ergebnisse": list(flaechen.values()),
                "plaetze": True,
                "titel": _t("Raum"),
                **ansicht,
            },
        )
    seiten.ueberschrift(_t("Projekt und Raum"))
    zeilen = [*_raumdaten(projekt.raum)] if projekt.raum else []
    luft = projekt.luft
    zeilen.append(
        (
            _t("Luft"),
            _t(
                "{temperatur} °C, {feuchte} % relative Feuchte, {druck} kPa",
                temperatur=_kurz(luft.temperatur_c),
                feuchte=_kurz(luft.feuchte_prozent),
                druck=_kurz(luft.druck_kpa),
            ),
        )
    )
    for name, p in projekt.publikum.items():
        zeilen.append(
            (
                _t("Publikumsfläche {name}", name=name),
                _t(
                    "{flaeche} m², Ohrhöhe {hoehe} m über dem Boden",
                    flaeche=_dezimal(p.flaeche_m2, 0),
                    hoehe=_kurz(p.hoehe_m),
                ),
            )
        )
    seiten.tabelle(None, zeilen, [150, NUTZBREITE_PT - 150])
    if wahl:
        seiten.ueberschrift(_t("Berechnungen"))
        zeilen = []
        for name, e in wahl.items():
            was = [_t(_VERFAHREN[e.verfahren])]
            for angabe, (text, einheit) in _ANGABEN.items():
                if (wert := e.angaben.get(angabe)) is not None:
                    zahl = zahlentext(f"{wert:,}") if isinstance(wert, int) else _kurz(wert)
                    was.append(f"{_t(text)} {zahl}{einheit}")
            if e.raster_m is not None:
                was.append(_t("Raster {raster} m", raster=_kurz(e.raster_m)))
            ort = e.flaeche or e.schnitt or _t("{anzahl} Hörplätze", anzahl=len(e.punkte))
            stand = _t(
                "{tag:%d.%m.%Y}, {version}",
                tag=date.fromisoformat(e.datum),
                version=e.programmversion,
            )
            zeilen.append((name, ort, "; ".join(was), stand))
        seiten.tabelle(
            [_t("Ergebnis"), _t("Plätze"), _t("Verfahren"), _t("Datum, Version")],
            zeilen,
            [100, 85, 225, 95],
        )


def _raumdaten(raum: Raum):
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    masse = " × ".join(_dezimal(m, 2) for m in np.ptp(ecken, axis=0))
    yield _t("Äußere Maße (x, y, z)"), f"{masse} m"
    if raum.pruefe():
        yield _t("Volumen"), _t("nicht bestimmbar, das Raummodell ist nicht geschlossen")
    else:
        yield _t("Volumen"), f"{_dezimal(raum.volumen_m3, 0)} m³"
    yield _t("Oberfläche"), f"{_dezimal(sum(f.flaeche_m2 for f in raum.flaechen), 0)} m²"


def _lautsprecher(seiten, projekt):
    alle, aktive = projekt.alle_quellen(), projekt.aktive_quellen()
    if not alle:
        return
    seiten.ueberschrift(_t("Lautsprecher"))
    arrays = {n: g for n, g in projekt.gruppen.items() if isinstance(g, LineArray)}
    if arrays:
        _line_arrays(seiten, projekt, arrays, aktive)
    in_arrays = {e for name in arrays for e in projekt._elemente(name)}
    symbole = projekt._symbole()
    zeilen = []
    for name, q in alle.items():
        if name in in_arrays:
            continue
        ausrichtung = f"{_kurz(q.azimut_grad)}° / {_kurz(q.elevation_grad)}°"
        if q.rollen_grad:
            ausrichtung += _t(", gerollt {winkel}°", winkel=_kurz(q.rollen_grad))
        eq = [_filtertext(f) for f in q.filter] + (
            [_t("Polarität gedreht")] if q.invertiert else []
        )
        zeilen.append(
            (
                str(symbole[name].nummer),
                _t("{name} (stumm)", name=name) if name not in aktive else name,
                _typ(q),
                " / ".join(_dezimal(x, 2) for x in q.position_m),
                ausrichtung,
                _dezimal(_achspegel_dba(q), 1),
                _dezimal(q.verstaerkung_db, 1),
                _dezimal(q.verzoegerung_s * 1e3, 2),
                "\n".join(eq) or "–",
            )
        )
    if zeilen:
        seiten.tabelle(
            [_t("Nr."), _t("Name"), _t("Typ"), _t("x / y / z in m"), _t("Azimut / Neigung"),
             _t("dB(A) in 1 m"), _t("Gain in dB"), _t("Delay in ms"), _t("EQ und Weichen")],
            zeilen, [20, 68, 68, 86, 60, 38, 35, 38, 92], rechts={5, 6, 7},
        )  # fmt: skip
    seiten.text(
        _t(
            "Azimut ab der x-Achse gegen den Uhrzeigersinn, Neigung positiv nach oben. Der Pegel "
            "gilt auf Achse im Freifeld einschließlich Gain und EQ. Mit Nr. stehen die "
            "Lautsprecher in den Karten."
        )
        + (_t(" Stumme Lautsprecher sind in keinem Ergebnis enthalten.") if projekt.stumm else ""),
        groesse=7.5, farbe=_NEBENTEXT,
    )  # fmt: skip


def _line_arrays(seiten, projekt, arrays, aktive):
    zeilen, nummern = [], projekt.lautsprechernummern()
    for name, a in arrays.items():
        elemente = projekt._elemente(name)
        stumme = [e.removeprefix(f"{name} ") for e in elemente if e not in aktive]
        text = _t("{name} (stumm)", name=name) if len(stumme) == len(elemente) else name
        if 0 < len(stumme) < len(elemente):
            text = _t("{name} (stumm: {elemente})", name=name, elemente=", ".join(stumme))
        eq = [_filtertext(f) for f in (*a.element.filter, *a.filter)]
        eq += [_t("Polarität gedreht")] if a.invertiert != a.element.invertiert else []
        if any(a.gain_je_element_db):
            gains = ", ".join(_kurz(g) for g in a.gain_je_element_db)
            eq.append(_t("Gain je Element: {gains} dB", gains=gains))
        for nr, kette in enumerate(a.filter_je_element, 1):
            eq += [_t("Element {nr}: {filter}", nr=nr, filter=_filtertext(f)) for f in kette]
        zeilen.append(
            (
                str(nummern[name]),
                text,
                _t("{anzahl} × {typ}", anzahl=a.anzahl, typ=_typ(a.element)),
                " / ".join(_dezimal(x, 2) for x in a.position_m)
                + "\n" + _t("Unterkante {z} m", z=_dezimal(a.unterkante_m, 2)),
                f"{_kurz(a.azimut_grad)}° / {_kurz(a.neigung_grad)}°",
                " / ".join(_kurz(w) for w in a.splay_grad) or "–",
                _dezimal(a.verstaerkung_db + a.element.verstaerkung_db, 1),
                _dezimal((a.verzoegerung_s + a.element.verzoegerung_s) * 1e3, 2),
                "\n".join(eq) or "–",
            )
        )  # fmt: skip
    seiten.tabelle(
        [_t("Nr."), _t("Line-Array"), _t("Elemente"), _t("x / y / z in m"), _t("Azimut / Neigung"),
         _t("Splay in °"), _t("Gain in dB"), _t("Delay in ms"), _t("EQ und Weichen")],
        zeilen, [20, 68, 68, 86, 50, 70, 35, 38, 70], rechts={6, 7},
    )  # fmt: skip
    seiten.text(
        _t(
            "Ort: vordere Oberkante des obersten Elements, dessen Neigung ist angegeben. "
            "Splay-Winkel von oben nach unten."
        ),
        groesse=7.5, farbe=_NEBENTEXT,
    )  # fmt: skip


def _achspegel_dba(q: Quelle) -> float:
    with np.errstate(divide="ignore"):
        eq = 10 * np.log10(bandenergie(q.filter))
    pegel = np.broadcast_to(np.asarray(q.pegel_1m_db, dtype=float), len(eq))
    return float(summenpegel(pegel + q.verstaerkung_db + eq, "A"))


def _typ(q: Quelle) -> str:
    box = q.lautsprecher
    if box is not None and q.richtcharakteristik is box.richtcharakteristik:
        return box.name + (f" ({box.hersteller})" if box.hersteller else "")
    ideal = {kugel: "Kugel (ideal)", niere: "Niere (ideal)"}
    return _t(ideal.get(q.richtcharakteristik, "eigene Richtcharakteristik"))


def _filtertext(f) -> str:
    if isinstance(f, Glocke):
        db = ("+" if f.verstaerkung_db > 0 else "") + _dezimal(f.verstaerkung_db, 1)
        return _t(
            "Glocke {f}Hz, {db} dB, Q {guete}",
            f=_hertz(f.frequenz_hz), db=db, guete=_kurz(f.guete),
        )  # fmt: skip
    if isinstance(f, TerzEQ):
        von, bis = (_dezimal(w, 1) for w in (min(f.pegel_db), max(f.pegel_db)))
        return _t("Terz-EQ, {von} bis {bis} dB", von=von, bis=bis)
    bauart = {"linkwitz-riley": "Linkwitz-Riley", "butterworth": "Butterworth"}[f.bauart]
    werte = {"f": _hertz(f.frequenz_hz), "bauart": bauart, "db": 6 * f.ordnung}
    if isinstance(f, Hochpass):
        return _t("Hochpass {f}Hz, {bauart} {db} dB/Okt.", **werte)
    return _t("Tiefpass {f}Hz, {bauart} {db} dB/Okt.", **werte)


def _materialien(seiten, raum: Raum):
    gruppen: dict[tuple, list] = {}
    for f in raum.flaechen:
        m = f.material
        alpha = np.broadcast_to(np.asarray(m.absorptionsgrad, dtype=float), 28)
        herkunft = _herkunft(m)
        gruppen.setdefault((m.name, tuple(alpha), herkunft), []).append(f.flaeche_m2)
    zeilen = []
    for (name, alpha, herkunft), groessen in sorted(gruppen.items(), key=lambda g: -sum(g[1])):
        alpha = [_dezimal(np.mean(alpha[t - 1 : t + 2]), 2) for t in OKTAVEN.values()]
        zeilen.append((name, _dezimal(sum(groessen), 1), *alpha, herkunft))
    seiten.ueberschrift(_t("Materialien"))
    seiten.tabelle(
        [_t("Material"), _t("Fläche in m²"), *(_hertz(f).strip() for f in OKTAVEN),
         _t("Quelle der Daten")],
        zeilen, [110, 45, *[29] * 6, 176], rechts=set(range(1, 8)),
    )  # fmt: skip
    seiten.text(
        _t(
            "Absorptionsgrad je Oktave in Hz, Mittel der drei Terzen. Gerechnet wird mit "
            "Terzwerten."
        ),
        groesse=7.5, farbe=_NEBENTEXT,
    )  # fmt: skip


def _flatterechos(seiten, projekt):
    funde = projekt.flatterechos()
    seiten.ueberschrift(_t("Flatterechos"))
    if not funde:
        seiten.text(_t("Keine parallelen Flächen mit Flatterecho gefunden."))
        return
    zeilen = [
        (
            " – ".join(f.namen),
            _dezimal(f.abstand_m, 1),
            _dezimal(f.periode_ms, 0),
            _dezimal(f.flaeche_m2, 0),
            _hertz(f.frequenz_hz).strip(),
            _dezimal(f.nachhallzeit_s, 1),
            _dezimal(f.raum_nachhallzeit_s, 1),
            _dezimal(f.hervortreten_db, 0),
        )
        for f in funde[:MAX_FLATTERECHOS]
    ]
    seiten.tabelle(
        [_t("Flächen"), _t("Abstand in m"), _t("Periode in ms"), _t("Fläche in m²"),
         _t("Terz in Hz"), _t("Abklingen in s"), _t("Raum in s"), _t("Über Nachhall in dB")],
        zeilen, [165, 45, 45, 45, 45, 50, 40, 65], rechts=set(range(1, 8)),
    )  # fmt: skip
    if len(funde) > MAX_FLATTERECHOS:
        rest = len(funde) - MAX_FLATTERECHOS
        seiten.text(_t("{anzahl} weitere, schwächere Paare.", anzahl=rest), groesse=7.5)
    seiten.text(
        _t(
            "Abschätzung für ein kurzes Geräusch mitten zwischen den Flächen, ungünstigste Terz "
            "von 500 Hz bis 4 kHz. Raum: übriger Nachhall an dieser Stelle. Kein genormtes "
            "Kriterium; gewölbte Flächen sind nicht erfasst."
        ),
        groesse=7.5, farbe=_NEBENTEXT,
    )  # fmt: skip


def _herkunft(m: Material) -> str:
    if m.eintrag is None:
        return _t("eigene Angabe, ohne Quelle")
    oktaven = _t("aus Oktaven übertragen") if aus_oktaven(m) else ""
    return ", ".join(filter(None, [m.eintrag.hersteller, m.eintrag.herkunft, oktaven]))


def _flaechen(seiten, projekt, wahl, karten):
    wahl = {n: e for n, e in wahl.items() if _auf_flaeche(e)}
    if not wahl:
        return
    seiten.ueberschrift(_t("Karten"))
    skala = projekt._farbskala(None)
    if isinstance(skala, Farbskala) and skala.werte is not None:
        skala = STANDARD  # feste Werte der eigenen Skala meinen Pegel
    pegel = {n: _summenpegel(e)[0] for n, e in wahl.items()}
    sprache = projekt.sprache, list(projekt.aktive_quellen().values())
    werte = {
        n: _auswertung(e).einzahlwerte(*sprache) if _mit_nachhall(e) else {}
        for n, e in wahl.items()
    }
    # Gleiche Farbe heisst gleicher Wert: gemeinsame Grenzen je Groesse. Reiner Direktschall,
    # Gesamtpegel und unbewertete Pegel sind verschiedene Groessen.
    pegelart = {n: _pegelart(e) for n, e in wahl.items()}
    zeilen = []
    for name, e in wahl.items():
        ort = e.flaeche or e.schnitt
        wo = ort if ort == name else f"{ort}: {name}"
        for groesse, text, angaben in (
            ("Pegel", pegelart[name], {"stufe": 3.0}),
            ("C80", _t("C80, Mittel 500 Hz und 1 kHz"), {"stufe": 1.0}),
            ("STI", beschrifte_sti(projekt.sprache), {"stufe": 0.05, "einheit": "", "stellen": 2}),
        ):
            je_ergebnis = (
                pegel if groesse == "Pegel" else {n: w.get(groesse) for n, w in werte.items()}
            )
            if je_ergebnis[name] is None or not np.isfinite(je_ergebnis[name]).any():
                continue
            kennung = groesse.lower()
            eigene = karten.get(name, {}) if groesse == "Pegel" else {"farbskala": skala}
            if groesse != "Pegel" and projekt.darstellung.get(kennung, Darstellung()).farbskala:
                eigene = {"farbskala": projekt._farbskala(None, kennung)}
            angaben |= projekt._darstellung(kennung, eigene) | projekt._auflagen(kennung)
            angaben = {"titel": f"{wo}, {text}", "werte": je_ergebnis[name], **angaben}
            if "stufe" not in eigene and "grenzen" not in angaben:
                gleiche = {
                    n: w
                    for n, w in je_ergebnis.items()
                    if w is not None and (groesse != "Pegel" or pegelart[n] == pegelart[name])
                }
                angaben["grenzen"] = _gemeinsame_grenzen(wahl, gleiche, angaben)
            seiten.zeichne(projekt.zeichne_karte, name, **{**angaben, **eigene})
        zeile = [name, ort, _spanne(pegel[name], 1)]
        for groesse, stellen in (("T30", 2), ("C80", 1), ("STI", 2)):
            da = groesse in werte[name]
            zeile.append(_spanne(werte[name][groesse], stellen) if da else "–")
        zeilen.append(zeile)
    seiten.tabelle(
        [_t("Ergebnis"), _t("Ort"), _t("Pegel in dB"), _t("T30 in s"), _t("C80 in dB"), "STI"],
        zeilen, [85, 70, 94, 88, 84, 84],
    )  # fmt: skip
    text = _t("Mittel über die Fläche, in Klammern kleinster und größter Wert.")
    if any(isinstance(e.daten, Wellenfeld) for e in wahl.values()):
        text += _t(" Pegel in dB(A), bei Wellenrechnungen unbewertet und nur für den Bassbereich.")
    else:
        text += _t(" Pegel in dB(A).")
    seiten.text(text, groesse=7.5, farbe=_NEBENTEXT)


def _flaechenvergleich(seiten, projekt, wahl):
    """Je Verfahren die Publikumsflaechen nebeneinander, sobald es davon mindestens zwei gibt."""
    gruppen: list[dict[str, str]] = []  # Flaeche -> Ergebnis
    for name, e in wahl.items():
        if not e.flaeche:
            continue
        passend = [g for g in gruppen if _vergleichbar(e, wahl[next(iter(g.values()))])]
        if not passend:
            gruppen.append({e.flaeche: name})
        else:  # ein zweites Ergebnis derselben Flaeche bliebe ohne Gegenueber
            passend[0].setdefault(e.flaeche, name)
    gruppen = [g for g in gruppen if len(g) > 1]
    if not gruppen:
        return
    seiten.ueberschrift(_t("Publikumsflächen im Vergleich"))
    for gruppe in gruppen:
        namen = list(gruppe.values())
        mit_nachhall = _mit_nachhall(wahl[namen[0]])
        if any(np.isfinite(_summenpegel(wahl[n])[0]).any() for n in namen):
            art = _pegelart(wahl[namen[0]])  # dieselbe Skala wie bei den einzelnen Karten
            pegel = {
                n: _summenpegel(e)[0]
                for n, e in wahl.items()
                if _auf_flaeche(e) and _pegelart(e) == art
            }
            angaben = {"stufe": 3.0} | projekt._darstellung("pegel", {})
            if "grenzen" not in angaben:
                angaben["grenzen"] = _gemeinsame_grenzen(wahl, pegel, angaben)
            seiten.zeichne(projekt.zeichne_karte, namen, **angaben)
        for i in range(0, len(namen), KURVEN_MAX):
            teil = namen[i : i + KURVEN_MAX]
            if any(np.isfinite(_terzpegel(wahl[n])).any() for n in teil):
                seiten.zeichne(projekt.zeichne_flaechen, teil)
            zeiten = [_auswertung(wahl[n]).je_terz("t30_s") for n in teil if mit_nachhall]
            if any(np.isfinite(z).any() for z in zeiten):
                seiten.zeichne(projekt.zeichne_flaechen, teil, art="nachhallzeit")
        spalten = {}
        for groesse, stellen in (("pegel", 1), ("t30", 2), ("c80", 1), ("sti", 2)):
            if groesse != "pegel" and not mit_nachhall:
                continue
            try:
                werte = projekt.flaechenverteilungen(namen, groesse)
            except ValueError:  # an keinem Platz auswertbar
                continue
            # Bei nur einer auswertbaren Flaeche gibt es kein "alle zusammen"
            spalten[groesse] = {v.name: _streuung(v.statistik, stellen) for v in werte}
            if groesse in {"pegel", "sti"}:
                seiten.zeichne(projekt.zeichne_flaechen, namen, art="verteilung", groesse=groesse)
        kopf = {"pegel": _t("Pegel in dB"), "t30": _t("T30 in s"), "c80": _t("C80 in dB")}
        summe = sum(projekt.publikum[f].flaeche_m2 for f in gruppe)
        zeilen = [
            [
                flaeche or _t("Alle zusammen"),
                _dezimal(projekt.publikum[flaeche].flaeche_m2 if flaeche else summe, 0),
                *(s.get(flaeche, "–") for s in spalten.values()),
            ]
            for flaeche in (*gruppe, "")
        ]
        breite = 340 / max(len(spalten), 1)
        seiten.tabelle(
            [_t("Fläche"), "m²", *(kopf.get(g, "STI") for g in spalten)],
            zeilen, [125, 40, *[min(breite, 90)] * len(spalten)],
            rechts=set(range(1, 2 + len(spalten))),
        )  # fmt: skip
    seiten.text(
        _t(
            "Mittel ± Standardabweichung. „Alle zusammen“ ist nach Quadratmetern gewichtet, das "
            "Raster der Flächen spielt dafür keine Rolle."
        ),
        groesse=7.5, farbe=_NEBENTEXT,
    )  # fmt: skip


def _streuung(s, stellen: int) -> str:
    return f"{_dezimal(s.mittel, stellen)} ± {_dezimal(s.standardabweichung, stellen)}"


def _spanne(werte: np.ndarray, stellen: int) -> str:
    werte = werte[np.isfinite(werte)]
    if not len(werte):
        return "–"
    mittel, unten, oben = (_dezimal(w, stellen) for w in (werte.mean(), werte.min(), werte.max()))
    return _t("{mittel} ({unten} bis {oben})", mittel=mittel, unten=unten, oben=oben)


def _hoerplaetze(seiten, projekt, wahl):
    wahl = {n: e for n, e in wahl.items() if not _auf_flaeche(e)}
    if not wahl:
        return
    seiten.ueberschrift(_t("Hörplätze"))
    nummern = projekt.platznummern()
    for name, e in wahl.items():
        seiten.ueberschrift(name, ebene=2)
        kurve = _kurve(e)
        sprache = projekt.sprache, list(projekt.aktive_quellen().values())
        werte = _auswertung(e).einzahlwerte(*sprache) if kurve is not None else {}
        pegel, was = _summenpegel(e)
        zeilen = [
            [
                kennung(nummern[platz], platz=True),
                platz,
                " / ".join(_dezimal(x, 2) for x in projekt.punkte_m[platz]),
                _zahl(pegel[i], 1),
                *(_zahl(w[i], 1 if g == "C80" else 2) for g, w in werte.items()),
                *([] if e.iacc is None else (_zahl(w, 2) for w in e.iacc_mittel[:, i])),
            ]
            for i, platz in enumerate(e.punkte)
        ]
        kopf = [_t("Nr."), _t("Platz"), _t("x / y / z in m"), _t("Pegel in dB")]
        breiten = [24, 118, 98, 45]
        if werte:
            kopf += [_t("T30 in s"), _t("EDT in s"), _t("C80 in dB"), "D50", "STI"]
            breiten += [44] * 5
        if e.iacc is not None:
            kopf += [_t("IACC früh"), _t("IACC spät")]
            breiten = [24, 80, 92, 45, *[38] * 5, 38, 38]
        seiten.tabelle(kopf, zeilen, breiten, rechts=set(range(3, len(kopf))))
        text = f"{was}."
        if werte:
            text += _t(" T30, EDT, C80 und D50: Mittel der Oktaven 500 Hz und 1 kHz.")
            text += f" {beschrifte_sti(projekt.sprache)}."
        if e.iacc is not None:
            text += _t(
                " IACC: Ähnlichkeit an beiden Ohren, Mittel der Oktaven 500 Hz bis 2 kHz, bis "
                "80 ms und danach; Kugelkopf mit Blick zur Mitte der Lautsprecher."
            )
        seiten.text(text, groesse=7.5, farbe=_NEBENTEXT)
        alle = range(len(e.punkte))
        gruppen = [alle[i : i + KURVEN_MAX] for i in range(0, len(alle), KURVEN_MAX)]
        for gruppe in gruppen:
            plaetze = [e.punkte[i] for i in gruppe]
            if np.isfinite(e.daten.terzpegel_db()[list(gruppe)]).any():
                seiten.zeichne(projekt.zeichne_diagramm, name, plaetze=plaetze)
            if kurve is None:
                continue
            teil = replace(
                kurve,
                energie_pa2=kurve.energie_pa2[list(gruppe)],
                beginn_s=kurve.beginn_s[list(gruppe)],
            )
            if np.isfinite(kennwerte(teil).t30_s).any():
                seiten.zeichne(projekt.zeichne_diagramm, name, art="nachhallzeit", plaetze=plaetze)


def _materialeinfluss(seiten, projekt):
    e = projekt.aktueller_materialeinfluss()
    if e is None:
        return
    seiten.ueberschrift(_t("Einfluss geschätzter Materialwerte auf T30"))
    nummern = projekt.platznummern()
    zeilen = [
        [kennung(nummern[platz], platz=True), platz, *(_zahl(w, 2) for w in werte)]
        for platz, werte in zip(
            e.punkte, np.concatenate([e.grenzen_s(nur_zufall=True), e.grenzen_s()]).T, strict=True
        )
    ]
    kopf = [_t("Nr."), _t("Platz"), _t("Eingestellt von"), _t("bis")]
    kopf += [_t("Abweichend von"), _t("bis")]
    seiten.tabelle(kopf, zeilen, [24, 158, 80, 55, 90, 55], rechts={2, 3, 4, 5})
    text = _t(
        "T30 in s, Mittel der Oktaven 500 Hz und 1 kHz. Eingestellt: mehrere Rechnungen mit den "
        "Materialwerten des Projekts; schon sie fallen etwas verschieden aus, weil die Strahlen "
        "zufällig starten. Abweichend: dazu Rechnungen mit kleineren und größeren Materialwerten."
    )
    seiten.text(f"{text} {e.text}", groesse=7.5, farbe=_NEBENTEXT)


def _annahmen(seiten, projekt, wahl):
    seiten.ueberschrift(_t("Annahmen und Grenzen"))
    nachhall = {n: projekt.nachhallhinweis(n) for n, e in wahl.items() if _mit_nachhall(e)}
    for name, hinweis in nachhall.items():
        if hinweis is not None:
            seiten.text(f"{name}: {hinweis.text}", einzug=10, zeichen="•", abstand=4)
    verfahren = dict.fromkeys(e.verfahren for e in wahl.values())
    for text in [*_ALLGEMEIN, *(t for v in verfahren for t in _GRENZEN[v])]:
        seiten.text(_t(text), einzug=10, zeichen="•", abstand=4)


def _zahl(wert: float, stellen: int) -> str:
    return _dezimal(wert, stellen) if np.isfinite(wert) else "–"


def _kurz(wert: float) -> str:
    """Hoechstens zwei Nachkommastellen, ohne ueberfluessige Nullen."""
    text = _dezimal(round(float(wert), 2) + 0.0, 2)
    return text.rstrip("0").rstrip(",.")


# Seitenaufbau


class _Ablauf:
    """Nimmt Aufrufe fuer `_Seiten` entgegen und fuehrt sie spaeter aus.

    So steht vor dem ersten Bild fest, wie viele es werden; sie brauchen die meiste Zeit.
    """

    def __init__(self):
        self.aufrufe = []

    def __getattr__(self, name: str):
        return lambda *werte, **angaben: self.aufrufe.append((name, werte, angaben))

    def fuehre_aus(self, seiten: "_Seiten") -> "_Seiten":
        anzahl = sum(name == "zeichne" for name, _, _ in self.aufrufe)
        fertig = 0
        for name, werte, angaben in self.aufrufe:
            if name == "zeichne":
                fortschritt.melde("Bilder", fertig / anzahl)
                fertig += 1
            getattr(seiten, name)(*werte, **angaben)
        return seiten


class _Seiten:
    """Fuellt A4-Seiten von oben nach unten; Masse in Punkt."""

    def __init__(self, titel: str):
        self.titel = titel
        self.bilder = []
        self._wartend = []  # Ueberschriften, bis der Inhalt darunter feststeht
        self.neue_seite()

    def neue_seite(self):
        from matplotlib.figure import Figure

        self.bilder.append(Figure(figsize=(BREITE_PT / 72, HOEHE_PT / 72), facecolor="white"))
        self.y = HOEHE_PT - RAND_PT

    def fertige(self):
        """Alle Seiten, mit Fusszeile."""
        for nr, bild in enumerate(self.bilder, 1):
            fuss = dict(fontsize=7.5, color=_NEBENTEXT, va="baseline")
            nummer = _t("Seite {nr} von {anzahl}", nr=nr, anzahl=len(self.bilder))
            platz = NUTZBREITE_PT - 80
            titel = umbruch(self.titel, platz, 7.5)
            text = titel[0] + (" …" if len(titel) > 1 else "")
            bild.text(RAND_PT / BREITE_PT, 24 / HOEHE_PT, text, **fuss)
            bild.text(1 - RAND_PT / BREITE_PT, 24 / HOEHE_PT, nummer, ha="right", **fuss)
        return self.bilder

    def brauche(self, hoehe: float):
        """Neue Seite, wenn hoehe samt wartenden Ueberschriften nicht mehr passt."""
        wartend, self._wartend = self._wartend, []
        hoehe += sum(1.35 * groesse + 14 for _, groesse in wartend)
        if self.y - hoehe < RAND_PT and self.y < HOEHE_PT - RAND_PT:
            self.neue_seite()
        for text, groesse in wartend:
            if self.y < HOEHE_PT - RAND_PT:
                self.y -= 8
            self.text(text, groesse, fett=True, abstand=5)

    def _schreibe(self, x, y, text, groesse, fett=False, farbe=_TEXT, ha="left"):
        self.bilder[-1].text(
            x / BREITE_PT, y / HOEHE_PT, text, fontsize=groesse, color=farbe, ha=ha,
            va="baseline", fontweight="bold" if fett else "normal",
        )  # fmt: skip

    def _linie(self, y, farbe=_LINIE, dicke=0.5):
        from matplotlib.lines import Line2D

        x = np.array([RAND_PT, BREITE_PT - RAND_PT]) / BREITE_PT
        self.bilder[-1].add_artist(Line2D(x, [y / HOEHE_PT] * 2, color=farbe, linewidth=dicke))

    def text(
        self, text, groesse=9.0, fett=False, farbe=_TEXT, abstand=8.0, einzug=0.0, zeichen=""
    ):  # fmt: skip
        zeilen = umbruch(text, NUTZBREITE_PT - einzug, groesse, fett)
        for nr, zeile in enumerate(zeilen):
            self.brauche(1.35 * groesse)
            if zeichen and nr == 0:
                self._schreibe(RAND_PT, self.y - groesse, zeichen, groesse, farbe=farbe)
            self._schreibe(RAND_PT + einzug, self.y - groesse, zeile, groesse, fett, farbe)
            self.y -= 1.35 * groesse
        self.y -= abstand

    def ueberschrift(self, text, ebene=1):
        self._wartend.append((text, {1: 13, 2: 10}[ebene]))

    def tabelle(self, kopf, zeilen, breiten, rechts=(), groesse=7.5):
        """kopf wiederholt sich auf jeder Seite; None statt kopf: erste Spalte ist grau."""
        schritt, luft = 1.3 * groesse, 3.0

        def zeichne(zeile, fett=False, farbe=_TEXT):
            felder = [
                umbruch(text, b - 6, groesse, fett) for text, b in zip(zeile, breiten, strict=True)
            ]
            x = RAND_PT
            for nr, (feld, b) in enumerate(zip(felder, breiten, strict=True)):
                blass = kopf is None and nr == 0
                for i, text in enumerate(feld):
                    self._schreibe(
                        x + b - 6 if nr in rechts else x, self.y - luft - groesse - i * schritt,
                        text, groesse, fett, _NEBENTEXT if blass else farbe,
                        "right" if nr in rechts else "left",
                    )  # fmt: skip
                x += b
            self.y -= max(map(len, felder)) * schritt + 2 * luft
            self._linie(self.y)

        def hoehe(zeile, fett=False):
            hoechste = max(
                len(umbruch(t, b - 6, groesse, fett)) for t, b in zip(zeile, breiten, strict=True)
            )
            return hoechste * schritt + 2 * luft

        kopfhoehe = hoehe(kopf, fett=True) if kopf else 0
        for nr, zeile in enumerate(zeilen):
            seiten = len(self.bilder)
            self.brauche(hoehe(zeile) + (kopfhoehe if nr == 0 else 0))
            if kopf and (nr == 0 or len(self.bilder) > seiten):
                zeichne(kopf, fett=True)
            zeichne(zeile)
        self.y -= 8

    def zeichne(self, funktion, *ergebnis, **angaben):
        """Bild einer Zeichenfunktion von `Projekt`; der Pfad folgt dort auf das Ergebnis."""
        puffer = io.BytesIO()
        funktion(*ergebnis, puffer, **angaben)
        puffer.seek(0)
        self.bild(puffer)

    def bild(self, datei, unterschrift=""):
        from matplotlib.image import imread

        pixel = imread(datei)
        text = umbruch(unterschrift, NUTZBREITE_PT, 9.0) if unterschrift else []
        platz = HOEHE_PT - 2 * RAND_PT - 40 - 12.2 * len(text)
        faktor = min(NUTZBREITE_PT / pixel.shape[1], platz / pixel.shape[0], 72 / 96)
        breite, hoehe = pixel.shape[1] * faktor, pixel.shape[0] * faktor
        self.brauche(hoehe + 12.2 * len(text))
        achse = self.bilder[-1].add_axes(
            [RAND_PT / BREITE_PT, (self.y - hoehe) / HOEHE_PT, breite / BREITE_PT, hoehe / HOEHE_PT]
        )
        achse.imshow(pixel, aspect="auto", interpolation="none", cmap="gray")
        achse.set_axis_off()
        self.y -= hoehe + 4
        if text:
            self.text(unterschrift, abstand=0)
        self.y -= 10


def umbruch(text: str, breite_pt: float, groesse: float, fett: bool = False) -> list[str]:
    """Zeilen, die in die Breite passen; zu lange Woerter (Adressen) werden getrennt."""
    zeilen = []
    for absatz in str(text).split("\n"):
        zeile = ""
        for wort in absatz.split():
            versuch = f"{zeile} {wort}".strip()
            if _textbreite(versuch, fett) * groesse <= breite_pt:
                zeile = versuch
                continue
            if zeile:
                zeilen.append(zeile)
            while _textbreite(wort, fett) * groesse > breite_pt and len(wort) > 1:
                n = len(wort) - 1
                while n > 1 and _textbreite(wort[:n], fett) * groesse > breite_pt:
                    n -= 1
                zeilen.append(wort[:n])
                wort = wort[n:]
            zeile = wort
        zeilen.append(zeile)
    return zeilen


def _textbreite(text: str, fett: bool) -> float:
    """Breite in Vielfachen der Schriftgroesse."""
    return sum(_zeichenbreite(z, fett) for z in text)


@cache
def _zeichenbreite(zeichen: str, fett: bool) -> float:
    from matplotlib.font_manager import FontProperties, findfont, get_font

    schrift = get_font(findfont(FontProperties(weight="bold" if fett else "normal")))
    schrift.set_size(100, 72)
    schrift.set_text(zeichen, 0.0)
    return schrift.load_char(ord(zeichen)).linearHoriAdvance / 65536 / 100
