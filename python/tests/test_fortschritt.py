# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeldeter Fortschritt der langen Rechnungen."""

import pytest

from akufora import Material, Quelle, fortschritt, kern, quader
from akufora.fdtd import schalldruck_wellen
from akufora.raytracing import energie_zeit_kurve

RAUM = quader(6, 5, 3, Material("Wand", 0.3))
QUELLEN = [Quelle((1, 1, 1.5)), Quelle((5, 1, 1.5), verzoegerung_s=0.001)]


@pytest.fixture
def meldungen(monkeypatch):
    monkeypatch.setattr(fortschritt, "TAKT_S", 0)
    liste = []
    fortschritt.empfange(lambda schritt, anteil: liste.append((schritt, anteil)))
    yield liste
    fortschritt.empfange(None)


def steigt_bis(meldungen, schritt):
    anteile = [a for s, a in meldungen if s == schritt]
    assert anteile == sorted(anteile) and len(anteile) > 2 and anteile[0] >= 0
    return anteile[-1]


@pytest.mark.parametrize("mit_kern", [False, True])
def test_strahlen(meldungen, monkeypatch, mit_kern):
    if not mit_kern:
        monkeypatch.setattr(kern, "modul", None)
    elif kern.modul is None:
        pytest.skip("C++-Kern nicht gebaut")
    raum = quader(6, 5, 3, Material("Wand", 0.3))  # merkt sich den Kern
    energie_zeit_kurve(QUELLEN, [(3, 3, 1.2)], raum, strahlen=6000, dauer_s=0.2)
    assert steigt_bis(meldungen, "Strahlen") == pytest.approx(1)
    assert meldungen[-1] == ("Reflexionen", None)


def test_wellen(meldungen):
    schalldruck_wellen(QUELLEN, [(3, 3, 1.2)], [50, 60], RAUM, dauer_s=1.0, f_max_hz=120)
    assert meldungen[0] == ("Raumgitter", None)
    assert 0.5 < steigt_bis(meldungen, "Wellen") < 1


def test_takt(monkeypatch):
    """Haeufige Meldungen fallen weg, der Wechsel des Schritts nie."""
    liste = []
    monkeypatch.setattr(fortschritt, "TAKT_S", 60)
    fortschritt.empfange(lambda *was: liste.append(was))
    for schritt, anteil in (("a", 0.1), ("a", 0.2), ("b", None), ("b", 0.1), ("a", 0.3)):
        fortschritt.melde(schritt, anteil)
    fortschritt.empfange(None)
    fortschritt.melde("a", 1.0)
    assert liste == [("a", 0.1), ("b", None), ("a", 0.3)]
