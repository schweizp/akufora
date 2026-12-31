# SPDX-License-Identifier: GPL-3.0-or-later
"""Kurze Kennungen fuer Bilder: Zahlen fuer Lautsprecher, Buchstaben fuer Hoerplaetze."""

import re
from collections.abc import Mapping, Sequence
from itertools import pairwise

ZUSAMMEN_AB = 3  # so viele aehnliche Namen hintereinander teilen sich eine Zeile


def buchstaben(nummer: int) -> str:
    """1 -> A, 26 -> Z, 27 -> AA."""
    text = ""
    while nummer > 0:
        nummer, rest = divmod(nummer - 1, 26)
        text = chr(65 + rest) + text
    return text


def kennung(nummer: int, platz: bool = False) -> str:
    return buchstaben(nummer) if platz else str(nummer)


def bereich(nummern: Sequence[int], platz: bool = False, hoechstens: int | None = None) -> str:
    """Kurzform wie "1, 3–8"; hoechstens so viele Teile, danach steht "…"."""
    laeufe: list[list[int]] = []
    for nr in sorted(set(nummern)):
        if laeufe and nr == laeufe[-1][-1] + 1:
            laeufe[-1].append(nr)
        else:
            laeufe.append([nr])
    teile = []
    for lauf in laeufe:
        if len(lauf) < 3:
            teile += [kennung(nr, platz) for nr in lauf]
        else:
            teile.append(f"{kennung(lauf[0], platz)}–{kennung(lauf[-1], platz)}")
    if hoechstens is not None and len(teile) > hoechstens:
        teile = [*teile[:hoechstens], "…"]
    return ", ".join(teile)


def zeilen(eintraege: Mapping[int, str], platz: bool = False) -> list[tuple[str, str]]:
    """Kennung und Name je Zeile einer Legende.

    Drei und mehr Nummern hintereinander, deren Namen sich nur in einer hochzaehlenden Zahl
    unterscheiden, stehen zusammen: "3–8" und "Subwoofer 1–6 (BS30)".
    """
    if not eintraege:
        return []
    folge = sorted(eintraege.items())
    teile = {nr: re.split(r"(\d+)", name) for nr, name in folge}

    def stelle(a: int, b: int) -> int | None:
        """Wo b um eins weiter zaehlt als a; None, wenn sich mehr unterscheidet."""
        if b != a + 1 or len(teile[a]) != len(teile[b]):
            return None
        anders = [i for i, (x, y) in enumerate(zip(teile[a], teile[b], strict=True)) if x != y]
        if len(anders) != 1 or anders[0] % 2 == 0:
            return None
        zaehlt = int(teile[b][anders[0]]) == int(teile[a][anders[0]]) + 1
        return anders[0] if zaehlt else None

    laeufe: list[tuple[list[int], int | None]] = []
    schritte = [None, *(stelle(a, b) for (a, _), (b, _) in pairwise(folge))]
    for (nr, _), schritt in zip(folge, schritte, strict=True):
        if schritt is not None and laeufe[-1][1] in (None, schritt):
            laeufe[-1] = [*laeufe[-1][0], nr], schritt
        else:
            laeufe.append(([nr], None))
    ergebnis = []
    for nummern, wo in laeufe:
        if len(nummern) < ZUSAMMEN_AB:
            ergebnis += [(kennung(nr, platz), eintraege[nr]) for nr in nummern]
            continue
        erste, letzte = teile[nummern[0]], teile[nummern[-1]]
        name = "".join(erste[:wo]) + f"{erste[wo]}–{letzte[wo]}" + "".join(erste[wo + 1 :])
        ergebnis.append((bereich(nummern, platz), name))
    return ergebnis
