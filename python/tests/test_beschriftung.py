# SPDX-License-Identifier: GPL-3.0-or-later
"""Namen neben Lautsprechern und Plaetzen ueberdecken sich nicht."""

import numpy as np
import pytest

pytest.importorskip("matplotlib")

from matplotlib.figure import Figure  # noqa: E402
from matplotlib.text import Annotation  # noqa: E402

from akufora.beschriftung import beschrifte  # noqa: E402


@pytest.fixture
def achse():
    bild = Figure(figsize=(8, 6), dpi=100)
    achse = bild.add_axes((0.05, 0.05, 0.9, 0.9))
    achse.set_xlim(0, 50)
    achse.set_ylim(0, 38)
    achse.set_aspect("equal")
    return achse


def schilder(achse):
    texte = [t for t in achse.texts if isinstance(t, Annotation) and t.get_text()]
    return {t.get_text(): t.get_window_extent() for t in texte}


def linien(achse):
    return [t for t in achse.texts if not t.get_text()]


def ueberdeckt(a, b):
    return min(a.x1, b.x1) > max(a.x0, b.x0) and min(a.y1, b.y1) > max(a.y0, b.y0)


def test_einzelner_name_steht_ueber_dem_punkt(achse):
    beschrifte(achse, [("PA", (20, 20))])
    x, y = achse.transData.transform((20, 20))
    kasten = schilder(achse)["PA"]
    assert (kasten.x0 + kasten.x1) / 2 == pytest.approx(x, abs=1)
    assert 5 < kasten.y0 - y < 20
    assert not linien(achse)


def test_dicht_stehende_lautsprecher(achse):
    namen = [(f"Sub {i} mit langem Namen (BS30)", (38 + 0.1 * i, 19 + 0.4 * i)) for i in range(8)]
    namen += [("Center (Achat 206, Ersatzdaten)", (36.8, 19.5)), ("PA", (36.8, 26.8))]
    beschrifte(achse, namen)
    kaesten = schilder(achse)
    assert len(kaesten) == len(namen)
    alle = list(kaesten.values())
    assert not any(ueberdeckt(a, b) for i, a in enumerate(alle) for b in alle[i + 1 :])
    rahmen = achse.get_window_extent()
    for kasten in alle:
        assert kasten.x0 >= rahmen.x0 - 2 and kasten.x1 <= rahmen.x1 + 2
    assert linien(achse)  # was weiter weg steht, ist verbunden
    punkte = achse.transData.transform(np.array([ort for _, ort in namen]))
    for kasten in alle:  # kein Name liegt auf einem Lautsprecher
        assert not np.any(
            (punkte[:, 0] > kasten.x0) & (punkte[:, 0] < kasten.x1)
            & (punkte[:, 1] > kasten.y0) & (punkte[:, 1] < kasten.y1)
        )  # fmt: skip


def test_ausserhalb_und_leer(achse):
    beschrifte(achse, [])
    beschrifte(achse, [("weg", (80, 20))])
    assert not schilder(achse)
