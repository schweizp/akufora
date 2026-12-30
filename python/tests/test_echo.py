# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import (
    Impulsantwort,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    echo_kriterium,
    kern,
    quader,
)
from akufora.echo import noetige_strahlen
from akufora.geometrie import Polygon, Raum
from akufora.raytracing import EnergieZeitKurve

FS = 48_000


def antwort(*stoesse, dauer_s=0.5):
    """Direktschall nach 20 ms und Wiederholungen: (Abstand in ms, Pegel in dB)."""
    h = np.zeros((1, int(dauer_s * FS)))
    for ms, db in ((0, 0), *stoesse):
        h[0, round((0.02 + ms / 1e3) * FS)] = 10 ** (db / 20)
    return Impulsantwort(h, FS, 250.0)


def kurve(*stoesse, dauer_s=0.5):
    e = np.zeros((1, int(dauer_s * 1e3), 28))
    for ms, db in ((0, 0), *stoesse):
        e[0, 20 + ms] = 10 ** (db / 10)
    return EnergieZeitKurve(e, 1e-3, np.array([0.02]), 0.0)


@pytest.mark.parametrize("bau", [antwort, kurve])
@pytest.mark.parametrize(("art", "n", "dauer"), [("sprache", 2 / 3, 9), ("musik", 1, 14)])
@pytest.mark.parametrize(("ms", "db"), [(60, 0), (60, -10), (120, -15)])
def test_einzelnes_echo(bau, art, n, dauer, ms, db):
    """Zwei gleich lange Stoesse: ts springt um T r / (1 + r), r = Verhaeltnis der |p|^n."""
    r = 10 ** (db / 20 * n)
    wert, zeit = echo_kriterium(bau((ms, db)), art)
    assert wert[0] == pytest.approx(ms * r / (1 + r) / dauer, rel=0.04)
    assert zeit[0] * 1e3 == pytest.approx(ms, abs=1.1)


def test_grenze_haengt_von_abstand_und_pegel_ab():
    """Gleicher Pegel: spaeter stoert mehr; dicht am Direktschall stoert auch laut nicht."""
    werte = [echo_kriterium(antwort((ms, -12)))[0][0] for ms in (10, 30, 60, 100)]
    assert np.all(np.diff(werte) > 0)
    assert werte[0] < 1 < werte[2]
    assert echo_kriterium(antwort((8, 0)))[0][0] < 1


def test_gleichmaessiger_nachhall_ist_kein_echo():
    rng = np.random.default_rng(0)
    t = np.arange(FS) / FS
    h = rng.normal(size=(5, FS)) * 10 ** (-3 * t / 1.5)
    h[:, 0] = 60
    for art in ("sprache", "musik"):
        assert np.all(echo_kriterium(Impulsantwort(h, FS, 250.0), art)[0] < 0.9)
        # Nachhall dazwischen verdeckt eine Reflexion, die fuer sich hoerbar waere
    allein = antwort((80, -15), dauer_s=1)
    assert echo_kriterium(allein)[0][0] > 1
    verdeckt = h.copy()
    verdeckt[:, round(0.08 * FS)] += 60 * 10 ** (-15 / 20)
    assert np.all(echo_kriterium(Impulsantwort(verdeckt, FS, 250.0))[0] < 1)


@pytest.mark.skipif(kern.modul is None, reason="Rechenkern ist nicht gebaut")
@pytest.mark.parametrize("art", ["sprache", "musik"])
def test_kern_wie_python(art, monkeypatch):
    rng = np.random.default_rng(1)
    h = rng.normal(size=(4, FS // 2)) * 10 ** (-3 * np.arange(FS // 2) / FS / 0.8)
    h[:, :600] = 0
    h[1, 7000] = h[2, 15000] = 8
    h[3] = 0
    antworten = Impulsantwort(h.astype(np.float32), FS, 250.0)
    ergebnis = echo_kriterium(antworten, art)
    monkeypatch.setattr(kern, "modul", None)
    np.testing.assert_allclose(ergebnis, echo_kriterium(antworten, art), rtol=1e-9)
    assert np.isnan(ergebnis[0][3])


def test_ohne_schall_und_fehler():
    leer = EnergieZeitKurve(np.zeros((1, 100, 28)), 1e-3, np.array([np.inf]), 0.0)
    assert np.isnan(echo_kriterium(leer)).all()
    with pytest.raises(ValueError, match="sprache und musik"):
        echo_kriterium(leer, "X")
    grob = EnergieZeitKurve(np.zeros((1, 100, 28)), 5e-3, np.zeros(1), 0.0)
    with pytest.raises(ValueError, match="2 ms"):
        echo_kriterium(grob)
    with pytest.raises(ValueError, match="Abtastrate"):
        echo_kriterium(Impulsantwort(np.ones((1, 100)), 2000, 250.0))


@pytest.fixture(scope="module")
def halle():
    """Lange, stark gedaempfte Halle mit harter Rueckwand: Echo in den vorderen Reihen."""
    weich, beton = Material("Weich", 0.95, 0.1), Material("Beton", 0.02, 0.0)
    flaechen = quader(40, 16, 10, weich).flaechen
    raum = Raum(
        [
            Polygon(f.ecken_m, beton if f.ecken_m[:, 0].min() > 39 else weich, f.name)
            for f in flaechen
        ]
    )
    p = Projekt("Halle", raum=raum, quellen={"Q": Quelle((2, 8, 3))})
    p.punkte_m.update({"Reihe 1": (6, 8, 1.5), "Letzte Reihe": (38, 8, 1.5)})
    p.publikum["Parkett"] = Publikumsflaeche([(4, 4, 0), (38, 4, 0), (38, 12, 0), (4, 12, 0)],
                                             raster_m=4)  # fmt: skip
    p.berechne("Hall", strahlen=18000, radius_m=1.0, dauer_s=0.8)
    p.berechne("Karte", flaeche="Parkett", strahlen=18000, radius_m=1.0, dauer_s=0.8)
    p.berechne("Direkt", "direktschall")
    return p


def test_projekt_findet_das_echo_und_seinen_weg(halle):
    funde = halle.echos("Hall")
    werte = [f.wert for f in funde.values()]
    assert werte == sorted(werte, reverse=True)
    echo = funde["Reihe 1"]
    c = halle.luft.schallgeschwindigkeit_m_s
    umweg = np.hypot(38 + 34, 1.5) - np.hypot(4, 1.5)  # ueber die Rueckwand bei x = 40
    assert echo.wert > 1 and echo.ort_m == (6, 8, 1.5)
    assert echo.zeit_ms == pytest.approx(umweg / c * 1e3, abs=4)
    wege = halle.reflexionswege("Reihe 1", ab_ms=echo.zeit_ms - 5, bis_ms=echo.zeit_ms + 5)
    staerkster = max((w for w in wege if w.nummer and w.ordnung), key=lambda w: w.pegel_db)
    assert staerkster.punkte_m[1][0] == pytest.approx(40)
    with pytest.raises(ValueError, match="energie_zeit_kurve"):
        halle.echos("Direkt")


def test_karte(halle, monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    texte = []
    monkeypatch.setattr(
        Figure,
        "savefig",
        lambda bild, *a, **k: texte.extend(t.get_text() for t in bild.axes[0].texts),
    )
    halle.zeichne_karte("Karte", "k.png", groesse="echo_sprache")
    assert "Parkett: Karte, Echo-Kriterium Sprache, hörbar über 1,0" in texte
    werte = halle.kartenwerte("Karte", "echo_sprache")
    anteil = round(100 * np.mean(werte <= 1))
    assert 0 < anteil < 100
    assert any(f"{anteil} %" in t for t in texte)
    assert len(halle.echos("Karte")) == np.sum(werte > 1)
    with pytest.raises(ValueError, match="festes Frequenzband"):
        halle.kartenwerte("Karte", "echo_musik", 1000)


def test_warnung_bei_zu_wenigen_strahlen(halle):
    # 6400 m3 bei 1 m Radius: 3 / (pi * 0,343 / 6400) = 17818
    assert noetige_strahlen(6400, 1.0) == 18000
    assert noetige_strahlen(6400, 0.5) == 72000
    wenige = halle.variante("Wenige")
    wenige.berechne("Hall", strahlen=1000, radius_m=1.0, dauer_s=0.5)
    with pytest.warns(UserWarning, match="mindestens 18000 Strahlen"):
        wenige.echos("Hall")
