# SPDX-License-Identifier: GPL-3.0-or-later
"""Vom Umriss in einem 2D-Plan zum freien Grundriss eines Saals.

Umrisse sind Ecken (E, 2) in m, von oben gegen den Uhrzeigersinn. Wand i geht von Ecke i zu Ecke
i + 1, gezaehlt ab 0. Im Plan liegt der Saal irgendwo und in irgendeiner Richtung; `saalplan_aus`
dreht ihn so, wie `Saalplan` ihn braucht.
"""

from collections.abc import Iterable

import numpy as np

from akufora.saalplan import Saalplan
from akufora.texte import zahlentext

GROESSE_M = (1.0, 200.0)  # so gross darf ein Saal in jeder Richtung sein
UEBLICH_M2 = (30.0, 20_000.0)  # Grundflaeche von Saelen, um Einheit und Umriss zu raten
_EINHEITEN_M = (0.001, 1.0, 0.01, 0.0254, 0.3048)  # die haeufigste zuerst


def flaeche(ecken: np.ndarray) -> float:
    """Inhalt, positiv gegen den Uhrzeigersinn."""
    x, y = (ecken - ecken[0]).T
    return float(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2


def vereinfache(ecken: np.ndarray, abweichung_m: float) -> np.ndarray:
    """Laesst Ecken weg, die hoechstens abweichung_m neben den uebrigen Waenden liegen."""
    ecken = np.asarray(ecken, dtype=float)
    # Die beiden entferntesten sind sicher echte Ecken
    a = int(np.argmax(np.linalg.norm(ecken - ecken.mean(axis=0), axis=1)))
    ecken = np.roll(ecken, -a, axis=0)
    b = int(np.argmax(np.linalg.norm(ecken - ecken[0], axis=1)))
    ring = np.concatenate([ecken, ecken[:1]])
    bleibt, offen = {0, b}, [(0, b), (b, len(ecken))]
    while offen:
        von, bis = offen.pop()
        if bis - von < 2:
            continue
        weg = ring[bis] - ring[von]
        zu = ring[von + 1 : bis] - ring[von]
        anteil = np.clip(zu @ weg / max(weg @ weg, 1e-12), 0, 1)
        abstand = np.linalg.norm(zu - anteil[:, None] * weg, axis=1)
        if abstand.max() > max(abweichung_m, 1e-6):
            mitte = von + 1 + int(np.argmax(abstand))
            bleibt.add(mitte)
            offen += [(von, mitte), (mitte, bis)]
    return ecken[sorted(bleibt)]


def stirnwaende(ecken: np.ndarray) -> list[int]:
    """Waende, hinter denen der ganze Umriss liegt; nur sie koennen die Stirnwand sein."""
    moegliche = []
    for nr in range(len(ecken)):
        quer = _innen(ecken, nr) @ (ecken - ecken[nr]).T
        if quer.min() > -1e-3:
            moegliche.append(nr)
    return moegliche


def rate_stirnwand(ecken: np.ndarray) -> int | None:
    """Die laengste moegliche Wand, vor der es weiter nach hinten geht, als sie breit ist."""
    moegliche = stirnwaende(ecken)
    laengen = np.linalg.norm(np.roll(ecken, -1, axis=0) - ecken, axis=1)
    schmal = [
        nr
        for nr in moegliche
        if (_innen(ecken, nr) @ (ecken - ecken[nr]).T).max() >= 0.99 * laengen[nr]
    ]
    return max(schmal or moegliche, key=lambda nr: laengen[nr], default=None)


def rate_umriss(umrisse: Iterable[np.ndarray]) -> int | None:
    """Nummer des groessten Umrisses, der ein Saal sein kann."""
    inhalte = {nr: abs(flaeche(e)) for nr, e in enumerate(umrisse)}
    passend = {nr: a for nr, a in inhalte.items() if UEBLICH_M2[0] <= a <= UEBLICH_M2[1]}
    auswahl = passend or inhalte
    return max(auswahl, key=auswahl.get) if auswahl else None


def rate_einheit_m(weite: float) -> float:
    """Einheit einer Zeichnung, die keine nennt: So wird weite am ehesten zu einem Gebaeude."""
    passt = [e for e in _EINHEITEN_M if 8 <= weite * e <= 150]
    return passt[0] if passt else 1.0


def saalplan_aus(ecken: np.ndarray, stirnwand: int, hoehe_m: float) -> Saalplan:
    """Freier Grundriss mit dieser Wand als Stirnwand und dem Nullpunkt in ihrer Mitte.

    ValueError nennt, was nicht passt.
    """
    ecken = np.asarray(ecken, dtype=float)
    if np.ptp(ecken, axis=0).max() > GROESSE_M[1] or np.ptp(ecken, axis=0).min() < GROESSE_M[0]:
        weiten = np.ptp(ecken, axis=0)
        b, t = (zahlentext(f"{w:,.0f}" if w >= 10 else f"{w:.2f}") for w in weiten)
        raise ValueError(
            f"Der Umriss wäre {b} × {t} m groß. Möglich sind 1 bis 200 m, vielleicht stimmt "
            "die Einheit nicht"
        )
    if _kreuzt_sich(ecken):
        raise ValueError("Der Umriss überschneidet sich selbst")
    if stirnwand not in stirnwaende(ecken):
        raise ValueError("Die Stirnwand muss außen liegen, der ganze Saal dahinter")
    a, b = ecken[stirnwand], ecken[(stirnwand + 1) % len(ecken)]
    hinten = _innen(ecken, stirnwand)
    rechts = (a - b) / np.linalg.norm(b - a)  # vom Publikum aus mit Blick nach vorn
    lage = np.roll(ecken, -stirnwand - 1, axis=0) - (a + b) / 2
    lage = np.round(np.column_stack([lage @ hinten, lage @ rechts]), 4)
    lage[[0, -1], 0] = 0.0
    lage[:, 0] = np.maximum(lage[:, 0], 0.0)
    return Saalplan(hoehe_m=hoehe_m, ecken_m=tuple(map(tuple, lage)))


def _innen(ecken: np.ndarray, wand: int) -> np.ndarray:
    x, y = ecken[(wand + 1) % len(ecken)] - ecken[wand]
    return np.array([-y, x]) / np.hypot(x, y)


def _kreuzt_sich(ecken: np.ndarray) -> bool:
    a, b = ecken, np.roll(ecken, -1, axis=0)

    def seite(p, q, r):
        """Auf welcher Seite der Strecken p-q die Punkte r liegen, (Strecke, Punkt)."""
        w, z = (q - p)[:, None], r[None] - p[:, None]
        return w[..., 0] * z[..., 1] - w[..., 1] * z[..., 0]

    trennt = seite(a, b, a) * seite(a, b, b) < -1e-12
    return bool(np.any(trennt & trennt.T))
