# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeldeter Fortschritt der langen Rechnungen."""

import threading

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


def test_gleichzeitig_meldet_den_langsameren(meldungen):
    halb = threading.Event()

    def eine():
        fortschritt.melde("a", 0.5)
        fortschritt.melde("b")  # ohne Anteil: nichts geht zurueck
        fremd = fortschritt.melder()  # so melden Threads des Kerns
        threading.Thread(target=fremd, args=("a", 0.8)).start()
        halb.set()
        return 1

    def andere():
        assert halb.wait(10)
        fortschritt.melde("c", 0.2)
        fortschritt.melde("c", 1.0)
        return threading.get_ident()

    hier, dort = fortschritt.gleichzeitig("Beides", eine, andere)
    assert hier == 1 and dort != threading.get_ident()
    assert {s for s, _ in meldungen} == {"Beides"}
    anteile = [a for _, a in meldungen]
    assert anteile[0] == 0 and 0.2 in anteile and max(anteile) >= 0.5
    fortschritt.melde("danach", 0.1)
    assert meldungen[-1] == ("danach", 0.1)


@pytest.mark.parametrize("tausche", [False, True])
def test_gleichzeitig_endet_beim_ersten_fehler(tausche):
    """Die andere Aufgabe rechnet nicht zu Ende, und ihr Abbruch verdeckt den Fehler nicht."""

    def scheitert():
        raise ValueError("Eingabe falsch")

    def laeuft():
        for _ in range(2000):
            fortschritt.melde("x", 0.1)  # auch ohne Empfaenger
            threading.Event().wait(0.005)
        pytest.fail("nicht abgebrochen")

    aufgaben = (laeuft, scheitert) if tausche else (scheitert, laeuft)
    with pytest.raises(ValueError, match="Eingabe falsch"):
        fortschritt.gleichzeitig("Beides", *aufgaben)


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


def test_zu_zweit_behaelt_die_reihenfolge():
    treffen = threading.Barrier(2, timeout=20)  # bricht, wenn die beiden nacheinander rechnen

    def aufgabe(nr, allein=False):
        return lambda: (nr, allein or treffen.wait() >= 0)

    aufgaben = [aufgabe(i) for i in range(4)] + [aufgabe(4, allein=True)]
    assert fortschritt.zu_zweit("beide", aufgaben) == [(i, True) for i in range(5)]
    assert fortschritt.zu_zweit("beide", []) == []
