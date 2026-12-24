# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatterechos zwischen parallelen Flaechen finden.

Laeuft Schall zwischen zwei harten, glatten und parallelen Flaechen im Abstand d hin und her, kommt
er alle 2 d / c wieder. Hoerbar wird das, wenn der uebrige Nachhall schneller abklingt. Verglichen
wird fuer einen Knall mitten zwischen den Flaechen (unguenstigster Fall):

- Impuls nach n Umlaeufen: zwei Spiegelquellen in 2 n d, je (R_a R_b)^n / (4 pi (2 n d)^2) mit dem
  spiegelnd zurueckgeworfenen Anteil R = (1 - Absorptionsgrad) (1 - Streugrad).
- Uebriger Nachhall in FENSTER_S, aus dem Ray Tracing in den Pausen zwischen den Impulsen. Eyring
  reicht nicht: Parallele harte Waende verlaengern auch den Nachhall, im Vergleich um bis zu 14 dB.

Bei schraeg stehenden Flaechen endet das Flattern, sobald der Schall seitlich hinausgewandert ist.

Eine genormte Hoerschwelle gibt es nicht. Der Abstand zwischen periodischen und uebrigen
Reflexionen und 5 ms als Zeitfenster folgen A. Esselun, Bachelorarbeit HAW Hamburg 2015; HOERBAR_DB
ist an deren Hoerversuch (15 Personen, ein Raum) angepasst, siehe docs/validierung.md.
"""

from dataclasses import dataclass

import numpy as np

from raumakustik.baender import TERZ_MITTENFREQUENZEN
from raumakustik.direktschall import P_BEZUG_PA, Quelle
from raumakustik.geometrie import EPS_EBENE_M, Material, Polygon, Raum
from raumakustik.luft import Luft
from raumakustik.raytracing import energie_zeit_kurve
from raumakustik.statistik import nachhallzeit_eyring

FENSTER_S = 5e-3
HOERBAR_DB = 0.0
ABKLINGEN_DB = 35.0  # nur solange der Nachhall noch nicht weiter abgeklungen ist (wie bei T30)
UMLAEUFE = 3  # vorher ist es ein einzelnes Echo, kein Flattern
PARALLEL_GRAD = 5.0
MINDESTFLAECHE_M2 = 1.0
BAENDER = (14, 17, 20, 23)  # Terzen um 500 Hz, 1, 2 und 4 kHz
RADIUS_M = 1.5  # groesster Radius der Empfangskugel
TREFFER = 1500  # angestrebte Treffer in den Pausen eines Umlaufs, ohne Absorption
STRAHLEN = 30_000  # hoechstens
VORAUSWAHL = 4_000
RESERVE_DB = 3.0  # so viel leiser als nach Eyring darf der Nachhall sein


@dataclass(frozen=True)
class Flatterecho:
    """Flaechenpaar mit Flatterecho.

    hervortreten_db: so weit ragen die Impulse hoechstens aus dem Nachhall heraus, in der
        unguenstigsten Terz (frequenz_hz) um 500 Hz, 1, 2 oder 4 kHz.
    nachhallzeit_s: Abklingzeit des Flatterns durch die Verluste an beiden Flaechen und in der Luft.
    raum_nachhallzeit_s: zum Vergleich der uebrige Nachhall an dieser Stelle, beide in frequenz_hz.
    mitte_m: Punkt mitten zwischen den Flaechen.
    flaeche_m2: so gross stehen sie sich frei gegenueber.
    """

    namen: tuple[str, str]
    materialien: tuple[str, str]
    abstand_m: float
    periode_ms: float
    flaeche_m2: float
    mitte_m: tuple[float, float, float]
    frequenz_hz: float
    nachhallzeit_s: float
    raum_nachhallzeit_s: float
    hervortreten_db: float


def flatterechos(
    raum: Raum, luft: Luft | None = None, ab_db: float = HOERBAR_DB, seed: int = 0
) -> list[Flatterecho]:
    """Flaechenpaare, deren Flattern mindestens ab_db aus dem Nachhall ragt, das staerkste zuerst.

    Paare duerfen bis PARALLEL_GRAD gegeneinander geneigt sein. Nicht erfasst: gewoelbte Flaechen
    und Umlaeufe ueber mehr als zwei Flaechen. Dauert je verdaechtigem Paar einige Sekunden.
    """
    if fehler := raum.pruefe():
        raise ValueError("Flatterechos brauchen eine geschlossene Huelle: " + "; ".join(fehler))
    luft = luft or Luft()
    c = luft.schallgeschwindigkeit_m_s
    verlust_je_s = luft.daempfung_db_m(np.array(TERZ_MITTENFREQUENZEN)) * c  # dB/s
    eyring = 1 / (1 / _nachhall_waende(raum) + verlust_je_s / 60)
    ergebnis = []
    for i, j, flaeche, mitte, abstand in _zusammengefasst(raum, _paare(raum)):
        a, b = raum.flaechen[i], raum.flaechen[j]
        periode = 2 * abstand / c
        spiegelnd = _spiegelnd(a.material) * _spiegelnd(b.material)
        neigung = np.arccos(np.clip(-a.normale @ b.normale, -1, 1))
        # In n Umlaeufen wandert der Schall um 2 d Neigung n^2, erst hinein, dann hinaus
        weit = 2 * np.sqrt(np.sqrt(flaeche) / (2 * abstand * max(neigung, 1e-9)))
        # Der wirkliche Nachhall ist hier meist laenger als nach Eyring
        ende = int(min(1.5 * max(eyring[k] for k in BAENDER) * ABKLINGEN_DB / 60 / periode, weit))
        if ende < UMLAEUFE:
            continue
        n = np.arange(1, ende + 1)
        # Unguenstigste Terz nach Eyring; nur dafuer, und nur wenn es sich lohnt, Ray Tracing
        grob = {}
        for k in BAENDER:
            if spiegelnd[k] > 0:
                impuls = _impuls_db(n, abstand, spiegelnd[k], verlust_je_s[k] / c)
                diffus = _nachhall_db(n, periode, eyring[k], raum.volumen_m3, c)
                hoerbar = n * periode <= eyring[k] * ABKLINGEN_DB / 60
                hoerbar[:UMLAEUFE] = True
                grob[k] = float(np.max((impuls - diffus)[hoerbar]))
        if not grob or max(grob.values()) < ab_db - RESERVE_DB:
            continue
        terz = max(grob, key=grob.get)
        impuls = _impuls_db(n, abstand, spiegelnd[terz], verlust_je_s[terz] / c)
        # Erst mit wenigen Strahlen, genau nur bei Aussicht auf einen Fund
        for strahlen, grenze in ((VORAUSWAHL, ab_db - RESERVE_DB), (STRAHLEN, ab_db)):
            pausen = _pausen_db(raum, luft, mitte, abstand, ende, terz, strahlen, seed)
            wert, abklingen = _auswertung(impuls, pausen, periode)
            if wert < grenze:
                break
        if wert < ab_db:
            continue
        abnahme = -10 * np.log10(spiegelnd[terz]) / periode + verlust_je_s[terz]
        ergebnis.append(
            Flatterecho(
                (a.name, b.name),
                (a.material.name, b.material.name),
                abstand,
                periode * 1e3,
                flaeche,
                tuple(mitte.tolist()),
                float(TERZ_MITTENFREQUENZEN[terz]),
                float(60 / max(abnahme, 1e-9)),
                float(60 / max(abklingen, 1e-9)),
                wert,
            )
        )
    return sorted(ergebnis, key=lambda f: -f.hervortreten_db)


def _auswertung(impuls: np.ndarray, pausen: np.ndarray, periode: float) -> tuple[float, float]:
    """Groesster Abstand in dB und Abklingen des Nachhalls in dB/s; -inf, wenn er zu kurz ist."""
    noch = np.isfinite(pausen) & (pausen >= pausen[0] - ABKLINGEN_DB)
    letzter = len(noch) if noch.all() else int(np.argmin(noch))
    if letzter < UMLAEUFE:
        return -np.inf, 0.0
    n, pegel = np.arange(1, letzter + 1), pausen[:letzter]
    if letzter > 4:  # Zufallsschwankungen des Ray Tracings glaetten
        pegel = np.polyval(np.polyfit(n, pegel, 2), n)
    abklingen = -float(np.polyfit(n * periode, pegel, 1)[0])
    return float(np.max((impuls[:letzter] - pegel)[UMLAEUFE - 1 :])), abklingen


# Alle Pegel bezogen auf die Energie des Knalls in 1 m Abstand


def _impuls_db(n, abstand_m, spiegelnd, luft_db_m) -> np.ndarray:
    """Beide Spiegelquellen nach n Umlaeufen."""
    weg = 2 * n * abstand_m
    return 10 * np.log10(2 / weg**2) + 10 * n * np.log10(spiegelnd) - weg * luft_db_m


def _nachhall_db(n, periode_s, nachhall_s, volumen_m3, c) -> np.ndarray:
    """Diffuser Nachhall in FENSTER_S nach n Umlaeufen."""
    anfang = 10 * np.log10(4 * np.pi * c * FENSTER_S / volumen_m3)
    return anfang - 60 * n * periode_s / nachhall_s


def _pausen_db(raum, luft, mitte, abstand, umlaeufe, terz, hoechstens, seed) -> np.ndarray:
    """Nachhall in FENSTER_S zwischen den Impulsen nach 1 bis umlaeufe Umlaeufen.

    Impulse kommen mitten zwischen den Flaechen auch nach halben Umlaeufen; gemittelt wird je ein
    Viertel der Periode davor und danach. Die Kugel verschmiert die Impulse um radius / c.
    """
    c = luft.schallgeschwindigkeit_m_s
    periode = 2 * abstand / c
    nah = min(f.entfernung_m(mitte[None])[0] for f in raum.flaechen)
    radius = min(RADIUS_M, abstand / 4, 0.9 * nah)
    treffer_je_strahl = np.pi * radius**2 * c * (periode / 2) / raum.volumen_m3
    strahlen = int(np.clip(TREFFER / treffer_je_strahl, VORAUSWAHL, hoechstens))
    schritt = min(1e-3, periode / 32)
    pegel_1m_db = -20 * np.log10(P_BEZUG_PA)  # 1 Pa^2 in 1 m
    kurve = energie_zeit_kurve(
        [Quelle(tuple(mitte + [0, 0, 0.01]), pegel_1m_db)],
        [mitte],
        raum,
        strahlen=strahlen,
        spiegelordnung=0,
        radius_m=radius,
        dauer_s=(umlaeufe + 1) * periode,
        aufloesung_s=schritt,
        luft=luft,
        seed=seed,
        baender=[terz],
    )
    energie = kurve.energie_pa2[0, :, terz]
    lage = (np.arange(len(energie)) + 0.5) * schritt / periode
    umlauf = np.round(lage).astype(int)
    abseits = np.abs(lage - umlauf)
    pause = (abseits > 1 / 8) & (abseits < 3 / 8)
    mittel = np.array([energie[pause & (umlauf == n)].mean() for n in range(1, umlaeufe + 1)])
    with np.errstate(divide="ignore"):
        return 10 * np.log10(mittel * FENSTER_S / schritt)


def _je_terz(wert) -> np.ndarray:
    return np.broadcast_to(np.asarray(wert, dtype=float), (len(TERZ_MITTENFREQUENZEN),))


def _spiegelnd(m: Material) -> np.ndarray:
    return (1 - _je_terz(m.absorptionsgrad)) * (1 - _je_terz(m.streugrad))


def _nachhall_waende(raum: Raum) -> np.ndarray:
    """Nachhallzeit je Terz nach Eyring, ohne Luftdaempfung."""
    flaechen = [f.flaeche_m2 for f in raum.flaechen]
    alpha = np.array([_je_terz(f.material.absorptionsgrad) for f in raum.flaechen])
    alpha = np.clip(alpha, 1e-6, 1 - 1e-6)
    return np.array([nachhallzeit_eyring(raum.volumen_m3, flaechen, a) for a in alpha.T])


def _paare(raum: Raum):
    """Zugewandte Flaechen: Nummern, freie Flaeche in m^2, Punkte dazwischen, Abstand in m."""
    grenze = np.cos(np.radians(PARALLEL_GRAD))
    normalen = np.array([f.normale for f in raum.flaechen])
    gross = np.array([f.flaeche_m2 >= MINDESTFLAECHE_M2 for f in raum.flaechen])
    gegen = (normalen @ normalen.T < -grenze) & gross & gross[:, None]
    for i, a in enumerate(raum.flaechen):
        partner = [j for j in np.flatnonzero(gegen[i]) if j > i]
        # Mindestens eine Ecke der einen Flaeche muss vor der anderen liegen
        partner = [j for j in partner if a.abstand_m(raum.flaechen[j].ecken_m).max() > EPS_EBENE_M]
        if not partner:
            continue
        punkte, zelle = _raster(a)
        if not len(punkte):
            continue
        weite, wer = _erster_treffer(raum, punkte, a.normale)
        for j in partner:
            treffer = wer == j
            flaeche = float(np.count_nonzero(treffer) * zelle)
            if flaeche < MINDESTFLAECHE_M2:
                continue
            abstand = float(weite[treffer].mean())
            yield i, j, flaeche, punkte[treffer] + a.normale * abstand / 2, abstand


def _zusammengefasst(raum: Raum, paare):
    """Teile gleichnamiger Flaechen in denselben Ebenen als ein Paar, mit einem Ort in der Mitte."""
    gruppen: dict[tuple, list] = {}
    for paar in paare:
        a, b = raum.flaechen[paar[0]], raum.flaechen[paar[1]]
        if (b.name, b.material.name) < (a.name, a.material.name):
            a, b = b, a
        ebenen = (*np.round(a.normale, 2) + 0.0, *np.round(b.normale, 2) + 0.0)
        lage = round(float(a.ecken_m[0] @ a.normale), 2)
        merkmal = (a.name, b.name, id(a.material), id(b.material), ebenen, lage, round(paar[4], 1))
        gruppen.setdefault(merkmal, []).append(paar)
    for teile in gruppen.values():
        i, j, _, _, abstand = max(teile, key=lambda p: p[2])
        # Der Punkt, der der Mitte aller Teile am naechsten liegt, ist sicher zwischen den Flaechen
        orte = np.concatenate([p[3] for p in teile])
        naechster = np.argmin(np.linalg.norm(orte - orte.mean(axis=0), axis=1))
        yield i, j, sum(p[2] for p in teile), orte[naechster], abstand


def _raster(f: Polygon) -> tuple[np.ndarray, float]:
    """Punkte auf einer Flaeche und die Flaeche in m^2, fuer die jeder steht."""
    eben = (f.ecken_m - f.ecken_m[0]) @ f._achsen
    unten, spanne = eben.min(axis=0), np.ptp(eben, axis=0)
    weite = float(np.clip(np.sqrt(f.flaeche_m2) / 30, 0.1, 1.0))
    anzahl = np.maximum(np.ceil(spanne / weite).astype(int), 1)
    u, v = (unten[k] + (np.arange(anzahl[k]) + 0.5) * spanne[k] / anzahl[k] for k in (0, 1))
    gitter = np.stack(np.meshgrid(u, v, indexing="ij"), axis=-1).reshape(-1, 2)
    punkte = f.ecken_m[0] + gitter @ f._achsen.T
    punkte = punkte[f.enthaelt(punkte)]
    return punkte, f.flaeche_m2 / max(len(punkte), 1)


def _erster_treffer(raum: Raum, punkte: np.ndarray, richtung: np.ndarray):
    """Weite und Nummer der ersten Flaeche in einer Richtung; -1, wo nichts getroffen wird."""
    weite, wer = np.full(len(punkte), np.inf), np.full(len(punkte), -1)
    for nr, f in enumerate(raum.flaechen):
        steigung = f.normale @ richtung
        if abs(steigung) < 1e-9:
            continue
        t = -f.abstand_m(punkte) / steigung
        nah = np.flatnonzero((t > EPS_EBENE_M) & (t < weite))
        if len(nah):
            nah = nah[f.enthaelt(punkte[nah] + t[nah, None] * richtung)]
            weite[nah], wer[nah] = t[nah], nr
    return weite, wer
