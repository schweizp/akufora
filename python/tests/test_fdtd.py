# SPDX-License-Identifier: GPL-3.0-or-later
import tracemalloc
from dataclasses import replace
from itertools import product

import numpy as np
import pytest

from akufora import fdtd
from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.direktschall import P_BEZUG_PA, Quelle, niere
from akufora.fdtd import (
    Gitter,
    _gemeinsame_filter,
    _multipole,
    _naechste_flaeche,
    absorption_diffus,
    admittanz_aus_absorption,
    multipolanteile,
    restadmittanz,
    schalldruck_wellen,
    terzpegel_wellen,
    wandadmittanz,
    wellenantwort,
)
from akufora.filter import Glocke, Hochpass, TerzEQ, Tiefpass
from akufora.geometrie import Material, Polygon, Raum, Schwinger, extrusion, quader
from akufora.luft import Luft

C = Luft().schallgeschwindigkeit_m_s
HART = Material("hart", 0.0)
L_FORM = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]


def keule(richtung, frequenz_hz):
    return np.repeat(np.maximum(richtung[:, :1], 0) ** 8, len(frequenz_hz), axis=1)


def gedreht(laenge, breite, winkel_grad):
    w = np.radians(winkel_grad)
    ecken = np.array([(0, 0), (laenge, 0), (laenge, breite), (0, breite)])
    return ecken @ np.array([[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]])


def test_admittanz():
    assert admittanz_aus_absorption(0) == 0
    # Kleine Admittanz: alpha = 8 * y; Maximum 0,951 bei Impedanz 1,567
    assert admittanz_aus_absorption(1e-4) == pytest.approx(1e-4 / 8, rel=1e-3)
    assert admittanz_aus_absorption(1.0) == pytest.approx(1 / 1.567)
    # Paris-Formel numerisch: Integral von alpha(theta) * sin(2*theta)
    y = admittanz_aus_absorption(0.4)
    theta = (np.arange(20000) + 0.5) * np.pi / 2 / 20000
    alpha = 1 - ((np.cos(theta) - y) / (np.cos(theta) + y)) ** 2
    assert np.mean(alpha * np.sin(2 * theta)) * np.pi / 2 == pytest.approx(0.4, abs=1e-6)


def test_gitter_volumen_und_wandflaeche():
    for raum, toleranz in (
        (quader(5, 4, 3, HART), 1e-9),
        (extrusion(L_FORM, 5, HART), 1e-9),
        (extrusion(gedreht(10, 8, 30), 5, HART), 0.003),
        (extrusion(gedreht(10, 8, 7), 5, HART), 0.003),
    ):
        gitter = Gitter(raum, 0.2, 250)
        assert gitter.volumen_m3 == pytest.approx(raum.volumen_m3, rel=toleranz)
        # Treppenflaeche = Summe von A * (|nx| + |ny| + |nz|)
        h = gitter.h_m
        ist = sum(a.sum() * np.prod(h) / h[achse] for achse, _, _, a in gitter.waende)
        soll = sum(f.flaeche_m2 * np.abs(f.normale).sum() for f in raum.flaechen)
        assert ist == pytest.approx(soll, rel=max(toleranz, 1e-9) * 3)


def test_gitter_ordnet_materialien_zu():
    # Reihenfolge der Quaderflaechen: y=0, x=L, y=B, x=0, Boden, Decke
    alpha = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    gitter = Gitter(quader(5, 4, 3, [Material("", a) for a in alpha]), 0.5, 100)
    # Wandseiten in der Reihenfolge x=0, x=L, y=0, y=B, Boden, Decke
    for (_, _, wert, _), a in zip(gitter.waende, [0.4, 0.2, 0.1, 0.3, 0.5, 0.6], strict=True):
        np.testing.assert_allclose(wert, admittanz_aus_absorption(a))


def test_zeitverlauf_gegen_spiegelquellen():
    # Harter Quader: exakte Loesung ist die Summe S(t - r/c) / r aller Spiegelquellen
    masse = np.array([10.0, 8.0, 6.0])
    q, punkte = np.array([3.1, 2.7, 2.2]), np.array([[6.3, 5.1, 3.9], [1.2, 6.6, 0.7]])
    f_max, dauer = 100.0, 0.09
    ist = wellenantwort(q, punkte, quader(*masse, HART), dauer, f_max, 20)
    zeit = np.arange(len(ist.anregung)) * ist.zeitschritt_s

    def puls(t):
        a = (np.pi * f_max / 2 * (t - 3 / f_max)) ** 2
        return (1 - 2 * a) * np.exp(-a)

    for p, verlauf in zip(punkte, ist.druck, strict=True):
        soll = np.zeros_like(zeit)
        for n in product(range(-3, 4), repeat=3):
            for s in product((1, -1), repeat=3):
                r = np.linalg.norm(np.array(s) * q + 2 * np.array(n) * masse - p)
                soll += puls(zeit - r / C) / r
        assert np.max(np.abs(verlauf - soll)) < 0.03 * np.max(np.abs(soll))


def test_raummoden_harter_quader():
    masse = np.array([5.0, 4.0, 3.0])
    antwort = wellenantwort([0.1] * 3, [[4.9, 3.9, 2.9]], quader(*masse, HART), 3.0, 125)
    moden = sorted(
        C / 2 * np.linalg.norm(np.array(n) / masse) for n in product(range(4), repeat=3) if any(n)
    )
    for i, soll in enumerate(moden[:8]):
        # Suchbereich bis zur halben Entfernung der Nachbarmoden
        links = (moden[i - 1] + soll) / 2 if i else soll - 5
        f = np.linspace(links, (soll + moden[i + 1]) / 2, 400)
        ist = f[np.argmax(np.abs(antwort.uebertragung(f)[0]))]
        assert ist == pytest.approx(soll, rel=0.004)


@pytest.mark.parametrize(("alpha", "dauer"), [(0.5, 3.0), (0.9, 1.0)])
def test_rohr_mit_absorbierendem_ende(alpha, dauer):
    # Unterhalb der ersten Quermode nur ebene Wellen: G'' + k^2 G = -4*pi/A * delta(x - x0),
    # G'(0) = 0, G'(L) = -j*k*y*G(L)
    laenge, breite, x0 = 20.0, 0.6, 6.0
    raum = quader(laenge, breite, breite, [HART, Material("", alpha), HART, HART, HART, HART])
    x = np.array([1.5, 12.0, 17.0])
    punkte = np.column_stack([x, np.full((3, 2), breite / 2)])
    f = np.linspace(25, 180, 60)
    antwort = wellenantwort([x0, breite / 2, breite / 2], punkte, raum, dauer, 200, 12)

    # Wellenzahl des Gitters laengs x: sin(omega*dt/2) = c*dt/h * sin(k*h/2)
    dt, h = antwort.zeitschritt_s, Gitter(raum, C / 2400, 200).h_m[0]
    k = 2 / h * np.arcsin(h / (C * dt) * np.sin(np.pi * f * dt))
    np.testing.assert_allclose(k, 2 * np.pi * f / C, rtol=0.01)  # Dispersion unter 1 %
    y = admittanz_aus_absorption(alpha)
    r = (1 - y) / (1 + y)
    links, rechts = np.minimum(x, x0)[:, None], np.maximum(x, x0)[:, None]
    v = np.exp(-1j * k * (rechts - laenge)) + r * np.exp(1j * k * (rechts - laenge))
    wronski = -1j * k * (np.exp(1j * k * laenge) - r * np.exp(-1j * k * laenge))
    soll = -4 * np.pi / breite**2 * np.cos(k * links) * v / wronski
    assert np.max(np.abs(antwort.uebertragung(f) - soll)) < 0.03 * np.max(np.abs(soll))


def test_gedrehter_raum_gleicht_achsparallelem():
    # Geschnittene Randzellen: Pegel und Daempfung der Mode bleiben gleich, die Frequenz sinkt
    # wenig; diese Abweichung halbiert sich mit der Maschenweite.
    f = np.linspace(26, 31, 500)

    def mode(winkel, aufloesung):
        ecken = gedreht(6, 4, winkel)
        achsen = (ecken[1] / 6, ecken[3] / 4)
        punkte = [[*(a * achsen[0] + b * achsen[1]), 1.5] for a, b in ((0.5, 2), (5.5, 2))]
        raum = extrusion(ecken, 3, Material("", 0.1))
        antwort = wellenantwort(punkte[0], punkte[1:], raum, 1.5, 150, aufloesung)
        betrag = np.abs(antwort.uebertragung(f)[0])
        breite = np.count_nonzero(betrag > betrag.max() / np.sqrt(2)) * (f[1] - f[0])
        return f[betrag.argmax()], betrag.max(), breite

    gerade, grob, fein = mode(0, 10), mode(30, 10), mode(30, 20)
    assert gerade[0] == pytest.approx(C / 12, rel=0.003)
    for ist in (grob, fein):
        np.testing.assert_allclose(ist[1:], gerade[1:], rtol=0.05)
    abweichung = [1 - ist[0] / gerade[0] for ist in (grob, fein)]
    assert 0 < abweichung[0] < 0.006
    assert abweichung[1] < 0.6 * abweichung[0]


def test_reziprozitaet_und_threads():
    raum = extrusion(L_FORM, 5, Material("", 0.2))
    a, b = [8.1, 2.3, 1.4], [2.2, 7.9, 3.1]
    f = np.linspace(20, 100, 30)
    hin = wellenantwort(a, b, raum, 0.5, 100, kerne=1, doppelt=True)
    zurueck = wellenantwort(b, a, raum, 0.5, 100, kerne=4, doppelt=True)
    np.testing.assert_allclose(hin.uebertragung(f), zurueck.uebertragung(f), rtol=1e-6)
    einer, vier = (wellenantwort(a, b, raum, 0.5, kerne=k, doppelt=False).druck for k in (1, 4))
    assert np.array_equal(einer, vier)


def test_quellenparameter():
    raum, punkt = quader(5, 4, 3, Material("", 0.3)), [4, 3, 1]
    option = {"f_max_hz": 100, "dauer_s": 0.5}
    f = np.array([30.0, 60.0, 90.0])
    ort = (1.0, 1.0, 1.0)
    p = schalldruck_wellen([Quelle(ort)], punkt, f, raum, **option)
    q = Quelle(ort, verstaerkung_db=-6, verzoegerung_s=5e-3, invertiert=True)
    faktor = -(10 ** (-6 / 20)) * np.exp(-2j * np.pi * f * 5e-3)
    np.testing.assert_allclose(schalldruck_wellen([q], punkt, f, raum, **option), p * faktor)
    aus = schalldruck_wellen([Quelle(ort), Quelle(ort, invertiert=True)], punkt, f, raum, **option)
    assert np.all(np.abs(aus) < 1e-12)

    pegel = terzpegel_wellen([Quelle(ort)], punkt, raum, **option)
    assert np.isfinite(pegel[0, :8]).all() and np.isnan(pegel[0, 8:]).all()
    fein = np.linspace(89.125, 112.2, 2000)
    soll = np.mean(np.abs(schalldruck_wellen([Quelle(ort)], punkt, fein, raum, **option)) ** 2)
    assert pegel[0, 7] == pytest.approx(10 * np.log10(soll / P_BEZUG_PA**2), abs=0.05)


def test_ungueltige_eingaben():
    raum = extrusion(L_FORM, 5, HART)
    with pytest.raises(ValueError, match="nicht im Raum"):
        wellenantwort([8, 8, 1], [1, 1, 1], raum, 0.1, 100)
    with pytest.raises(ValueError):
        schalldruck_wellen([Quelle((1, 1, 1))], [2, 2, 2], [500], raum)
    with pytest.warns(UserWarning, match="zu fein"):
        schalldruck_wellen(
            [Quelle((1, 1, 1), richtcharakteristik=keule)], [2, 2, 2], [50], raum,
            f_max_hz=100, dauer_s=0.05,
        )  # fmt: skip


def test_restadmittanz_erhaelt_absorptionsgrad():
    np.testing.assert_allclose(absorption_diffus(admittanz_aus_absorption(0.3)), 0.3, atol=1e-6)
    luft, f = Luft(), np.array([50.0, 63.0, 80.0, 100.0])
    platte = Schwinger(12.0, 40.0, 200.0)
    rest = restadmittanz(Material("", 0.3, schwinger=platte), f, luft)
    y = rest + luft.kennimpedanz_pa_s_m / platte.impedanz_pa_s_m(f)
    assert 0 < rest < admittanz_aus_absorption(0.3)
    assert np.mean(absorption_diffus(y)) == pytest.approx(0.3, abs=1e-6)
    with pytest.warns(UserWarning, match="absorbiert mehr"):
        assert restadmittanz(Material("", 0.0, schwinger=platte), f, luft) == 0


@pytest.mark.parametrize(
    "platte", [Schwinger(5.0), Schwinger(10.0, 60.0, 100.0), Schwinger(20.0, 200.0, 50.0)]
)
def test_moden_mit_schwingender_wand(platte):
    # Rohr mit schwingendem Ende: Reflexionsfaktor aus der komplexen Admittanz, sonst wie oben
    laenge, breite, x0 = 10.0, 0.6, 3.0
    ende = Material("", 0.3, schwinger=platte)
    raum = quader(laenge, breite, breite, [HART, ende, HART, HART, HART, HART])
    x = np.array([1.5, 6.0, 8.5])
    punkte = np.column_stack([x, np.full((3, 2), breite / 2)])
    f = np.linspace(25, 180, 200)
    antwort = wellenantwort([x0, breite / 2, breite / 2], punkte, raum, 4.0, 200, 16,
                            mittelung_hz=(0, 200))  # fmt: skip

    luft, dt, h = Luft(), antwort.zeitschritt_s, Gitter(raum, C / 3200, 200).h_m[0]
    mitten = TERZ_MITTENFREQUENZEN[:11]
    k = 2 / h * np.arcsin(h / (C * dt) * np.sin(np.pi * f * dt))
    y = restadmittanz(ende, mitten, luft) + luft.kennimpedanz_pa_s_m / platte.impedanz_pa_s_m(f)
    r = (1 - y) / (1 + y)
    links, rechts = np.minimum(x, x0)[:, None], np.maximum(x, x0)[:, None]
    v = np.exp(-1j * k * (rechts - laenge)) + r * np.exp(1j * k * (rechts - laenge))
    wronski = -1j * k * (np.exp(1j * k * laenge) - r * np.exp(-1j * k * laenge))
    soll = -4 * np.pi / breite**2 * np.cos(k * links) * v / wronski
    assert np.max(np.abs(antwort.uebertragung(f) - soll)) < 0.03 * np.max(np.abs(soll))


def test_schwinger_bleibt_stabil():
    # Alle Flaechen leicht und ohne Verlust: die Energie darf auch nach langer Zeit nicht wachsen
    masse = 2.001 * 1.21 * C / (200 * 5)
    raum = extrusion(gedreht(5, 4, 30), 3, Material("", 0.0, schwinger=Schwinger(masse, 50)))
    druck = wellenantwort([1, 2.5, 1], [0.5, 3, 2], raum, 20.0, 200, 5).druck[0]
    viertel = len(druck) // 4
    assert np.std(druck[-viertel:]) < 1.5 * np.std(druck[viertel : 2 * viertel])
    with pytest.raises(ValueError, match="zu leicht"):
        zu_leicht = Material("", 0.5, schwinger=Schwinger(0.01))
        wellenantwort([1, 1, 1], [2, 2, 2], quader(5, 4, 3, zu_leicht), 0.1, 200)


def verlauf(werte):
    """Absorptionsgrad je Terz: die ersten Werte wie angegeben, danach konstant."""
    return np.concatenate([werte, np.full(28 - len(werte), werte[-1])])


STEIGEND = verlauf(np.geomspace(0.12, 0.6, 12))
FALLEND = verlauf(np.geomspace(0.6, 0.12, 12))
HOECKER = verlauf([0.12, 0.12, 0.13, 0.15, 0.25, 0.4, 0.45, 0.35, 0.25, 0.18, 0.15, 0.12])


@pytest.mark.parametrize(
    ("alpha", "schwinger"),
    [(STEIGEND, None), (FALLEND, None), (HOECKER, None), (FALLEND, Schwinger(60.0, 25.0, 6000.0))],
)
def test_wandadmittanz_trifft_jede_terz(alpha, schwinger):
    luft, f = Luft(), exakte_mittenfrequenzen()[:12]
    material = Material("", alpha, schwinger=schwinger)
    y = wandadmittanz(material, 250, luft)
    assert y.leitwert >= 0 and np.all(y.staerke >= 0)
    gesamt = y(f)
    if schwinger is not None:
        gesamt = gesamt + luft.kennimpedanz_pa_s_m / schwinger.impedanz_pa_s_m(f)
    np.testing.assert_allclose(absorption_diffus(gesamt), alpha[:12], rtol=0.05)


def test_wandadmittanz_bei_festem_absorptionsgrad():
    y = wandadmittanz(Material("", 0.3), 250, Luft())
    assert y.leitwert == admittanz_aus_absorption(0.3) and not y.staerke.any()


@pytest.mark.parametrize("alpha", [STEIGEND, FALLEND, HOECKER])
def test_rohr_mit_frequenzabhaengigem_ende(alpha):
    # Wie test_rohr_mit_absorbierendem_ende, mit komplexer Admittanz je Frequenz; kuerzer, damit
    # der Schall auch bei kleinem Absorptionsgrad innerhalb der Rechendauer abklingt.
    # Der Reflexionsfaktor gilt fuer das Gitter, sonst verdeckt dessen Fehler (6 % an den schmalen
    # Resonanzen, 1,7 % bei halber Maschenweite) die Wirkung der Kreise.
    laenge, breite, x0 = 10.0, 0.6, 3.0
    ende = Material("", alpha)
    raum = quader(laenge, breite, breite, [HART, ende, HART, HART, HART, HART])
    x = np.array([1.5, 7.0, 8.5])
    punkte = np.column_stack([x, np.full((3, 2), breite / 2)])
    f = np.linspace(25, 180, 200)
    antwort = wellenantwort([x0, breite / 2, breite / 2], punkte, raum, 12.0, 200, 12)

    dt, h = antwort.zeitschritt_s, Gitter(raum, C / 2400, 200).h_m[0]
    k = 2 / h * np.arcsin(h / (C * dt) * np.sin(np.pi * f * dt))
    y = wandadmittanz(ende, 200, Luft())
    # Die bilineare Transformation ersetzt jede Frequenz f durch tan(pi*f*dt) / (pi*dt)
    y = replace(y, resonanz_hz=np.tan(np.pi * y.resonanz_hz * dt))(np.tan(np.pi * f * dt))
    # Druck hinter der Wand (Zelle, die das Schema ersetzt) durch Druck in der Randzelle
    g = 1 - 1j * y * np.sin(2 * np.pi * f * dt) * h / (C * dt)
    w = np.exp(0.5j * k * h)
    r = (g * w - 1 / w) / (w - g / w)
    links, rechts = np.minimum(x, x0)[:, None], np.maximum(x, x0)[:, None]
    v = np.exp(-1j * k * (rechts - laenge)) + r * np.exp(1j * k * (rechts - laenge))
    wronski = -1j * k * (np.exp(1j * k * laenge) - r * np.exp(-1j * k * laenge))
    v = v * k * h / np.sin(k * h)  # Punktquelle im Gitter
    soll = -4 * np.pi / breite**2 * np.cos(k * links) * v / wronski
    assert np.max(np.abs(antwort.uebertragung(f) - soll)) < 0.01 * np.max(np.abs(soll))


def test_kreise_bleiben_stabil():
    # Schraege Waende, grobes Gitter, Absorption nur in einer Terz: die Energie muss sinken
    alpha = np.zeros(28)
    alpha[8] = 1.0
    raum = extrusion(gedreht(5, 4, 30), 3, Material("", alpha))
    druck = wellenantwort([1, 2.5, 1], [0.5, 3, 2], raum, 20.0, 200, 5).druck[0]
    viertel = len(druck) // 4
    assert np.std(druck[-viertel:]) < np.std(druck[viertel : 2 * viertel])


@pytest.mark.parametrize("winkel", [3, 10, 45])
def test_geschnittene_zellen_bleiben_stabil(winkel):
    # Harte Waende, kein Verlust: Energie bleibt erhalten
    raum = extrusion(gedreht(5, 4, winkel), 3, HART)
    druck = wellenantwort([1, 2.5, 1], [0.5, 3, 2], raum, 20.0, 200, 5).druck[0]
    viertel = len(druck) // 4
    assert np.std(druck[-viertel:]) == pytest.approx(np.std(druck[viertel : 2 * viertel]), rel=0.1)


def test_wand_zwischen_gitterebenen():
    # L-Form, deren innere Waende mitten durch Zellen gehen; abgetastet mit 1/8 Zelle
    ecken = [(0, 0), (10, 0), (10, 4.13), (4.27, 4.13), (4.27, 10), (0, 10)]
    raum = extrusion(ecken, 5, HART)
    assert Gitter(raum, 0.5, 100).volumen_m3 == pytest.approx(raum.volumen_m3, rel=5e-3)


def verschoben(raum, tausch=0, drehung=None, versatz=(0, 0, 0)):
    """Raum mit zyklisch getauschten Achsen (Normalen bleiben richtig), gedreht, verschoben."""
    drehung = np.eye(3) if drehung is None else drehung
    return [
        Polygon(np.roll(f.ecken_m, tausch, axis=1) @ drehung.T + versatz, f.material)
        for f in raum.flaechen
    ]


@pytest.mark.parametrize("tausch", [0, 1, 2])
@pytest.mark.parametrize(("dicke", "winkel"), [(0.002, 0), (0.05, 0), (0.002, 20), (0.1, 35)])
def test_duenne_trennwand_ist_dicht(tausch, dicke, winkel):
    # Zwei Kammern mit einer Wand dazwischen, duenner als eine Zelle (0,17 m)
    schraeg = 3 * np.tan(np.radians(winkel))
    a, b = 2.03, 2.03 + dicke / np.cos(np.radians(winkel))
    links = extrusion([(0, 0), (a, 0), (a + schraeg, 3), (0, 3)], 2.5, HART)
    rechts = extrusion([(b, 0), (6, 0), (6, 3), (b + schraeg, 3)], 2.5, HART)
    flaechen = verschoben(links, tausch) + verschoben(rechts, tausch)
    orte = [[0.5, 1, 1], [1.95, 0.05, 1], [b + 0.1, 0.05, 1], [5, 1, 1]]
    quelle, *punkte = np.roll(orte, tausch, axis=1)
    raum = Raum(flaechen)
    druck = wellenantwort(quelle, punkte, raum, 0.3, 200).druck
    assert np.max(np.abs(druck[0])) > 0.1
    assert not druck[1:].any()

    gitter = Gitter(raum, C / 2000, 200)
    assert gitter.volumen_m3 == pytest.approx(raum.volumen_m3, rel=3e-3)
    ist = sum(w.sum() * np.prod(gitter.h_m) / gitter.h_m[achse] for achse, _, _, w in gitter.waende)
    soll = sum(f.flaeche_m2 * np.abs(f.normale).sum() for f in flaechen)
    assert ist == pytest.approx(soll, rel=0.02)


def test_mode_neben_duenner_trennwand():
    # Die Kammer endet an der Wand, nicht an der naechsten Gitterebene: c / (2 * L)
    for laenge in (3.0, 3.03, 3.06, 3.09):
        rechts = verschoben(quader(4, 1, 1, HART), versatz=(laenge + 0.02, 0, 0))
        raum = Raum(quader(laenge, 1, 1, HART).flaechen + tuple(rechts))
        f = np.linspace(50, 64, 1000)
        antwort = wellenantwort([0.1] * 3, [laenge - 0.15, 0.1, 0.1], raum, 2.0, 200)
        ist = f[np.argmax(np.abs(antwort.uebertragung(f)))]
        assert ist == pytest.approx(C / 2 / laenge, rel=0.01)


def test_reflektor_bleibt_stabil():
    # Frei haengende, schraege Platte: Energie bleibt erhalten
    w = np.radians(25)
    drehung = np.array([[np.cos(w), 0, np.sin(w)], [0, 1, 0], [-np.sin(w), 0, np.cos(w)]])
    platte = verschoben(quader(2, 1.5, 0.03, HART), 0, drehung, (1.5, 1.2, 2.2))
    platte = [Polygon(f.ecken_m[::-1], HART) for f in platte]  # Normalen zeigen in den Raum
    raum = Raum(quader(5, 4, 3, HART).flaechen + tuple(platte))
    druck = wellenantwort([1, 2.5, 1], [0.5, 3, 2], raum, 20.0, 200, 5).druck[0]
    viertel = len(druck) // 4
    assert np.std(druck[-viertel:]) == pytest.approx(np.std(druck[viertel : 2 * viertel]), rel=0.1)


def test_multipolanteile():
    f = np.array([50.0, 100.0])
    q = Quelle((0, 0, 0), azimut_grad=30, elevation_grad=20, richtcharakteristik=niere)
    anteile, rest = multipolanteile(q, f)
    achse = q.drehmatrix()[:, 0]
    np.testing.assert_allclose(anteile[0], 0.5)
    np.testing.assert_allclose(anteile[1][:, 0], achse / 2 / np.sqrt(3))
    assert np.all(np.abs(anteile[2]) < 1e-12) and np.all(rest < 1e-12)
    # Komplexes, frequenzabhaengiges Muster vom Grad 2 kommt unveraendert zurueck
    muster = Quelle(
        (0, 0, 0), richtcharakteristik=lambda n, f: 1 + 1j * n[:, :1] * n[:, 1:2] * f / 50
    )
    anteile, rest = multipolanteile(muster, f)
    n = np.array([[0.6, 0.8, 0.0], [0.0, 0.6, 0.8], [-0.48, 0.6, 0.64]])
    ist = sum(b @ a for b, a in zip(_multipole(n), anteile, strict=True))
    np.testing.assert_allclose(ist, muster.richtcharakteristik(n, f), atol=1e-12)
    assert np.all(rest < 1e-12)


@pytest.mark.parametrize(
    ("grad", "hoehe"), [(1, 2.0), (1, 0.3), (1, 0.05), (2, 2.0), (2, 0.3), (2, 0.15)]
)
def test_multipolquelle_ueber_hartem_boden(grad, hoehe):
    # Exakt: Kugelwelle vom Grad l, dazu die am Boden gespiegelte Quelle. Die Rechnung endet, wenn
    # der Puls (30 ms) ganz angekommen ist, aber noch nichts von den anderen Flaechen.
    multipol = np.array([0.5, -0.3, 0.8] if grad == 1 else [0.4, 0.5, -0.3, 0.6, 0.7])
    q = np.array([8.03, 8.11, hoehe])
    punkte = q * [1, 1, 0] + [[1.5, 0.4, 1.2], [-0.8, 1.3, 1.0], [0.3, -0.2, 3.2], [0.9, 1.2, 0.2]]
    antwort = wellenantwort(q, punkte, quader(16, 16, 9, HART), 0.04, 200, 14, multipol=multipol)
    f = np.linspace(30, 200, 35)
    k = 2 * np.pi * f / C
    soll = np.zeros((len(punkte), len(f)), dtype=complex)
    for spiegel in (1, -1):
        v = punkte - q * [1, 1, spiegel]
        r = np.linalg.norm(v, axis=1)
        winkel = _multipole(v / r[:, None] * [1, 1, spiegel])[grad] @ multipol
        x = 1j * np.outer(r, k)
        nah = 1 + 1 / x if grad == 1 else 1 + 3 / x + 3 / x**2
        soll += (winkel / r)[:, None] * (-1j * k) ** grad * nah * np.exp(-x)
    fehler = np.abs(antwort.uebertragung(f) - soll)
    assert np.all(fehler < 0.06 * np.abs(soll).max(axis=0))


def test_niere_gegen_monopolpaar():
    # Niere = halber Monopol + halber Dipol; der Dipol entsteht auch aus der Ableitung nach dem
    # Quellenort, hier aus zwei nahen Monopolen
    raum = extrusion(L_FORM, 5, Material("", 0.3))
    ort, punkte = np.array([2.1, 2.3, 1.2]), [[8.1, 2.3, 1.4], [2.2, 7.9, 3.1]]
    option = {"f_max_hz": 120, "dauer_s": 0.6, "punkte_je_wellenlaenge": 14}
    f = np.linspace(25, 120, 60)
    q = Quelle(ort, azimut_grad=40, richtcharakteristik=niere)
    ist = schalldruck_wellen([q], punkte, f, raum, **option)
    achse, d = q.drehmatrix()[:, 0], 0.15
    vorn, mitte, hinten = (
        schalldruck_wellen([Quelle(ort + s * d * achse)], punkte, f, raum, **option)
        for s in (1, 0, -1)
    )
    dipol = 1j * C / (2 * np.pi * f) * (hinten - vorn) / (2 * d)
    soll = (mitte + dipol) / 2
    assert np.max(np.abs(ist - soll)) < 0.03 * np.max(np.abs(soll))


ZACKIG = tuple(90 + 6 * np.sin(np.arange(28) * 1.7))
BASS = tuple(np.interp(np.arange(28), [0, 2, 8, 12, 27], [70, 92, 94, 80, 20]))
ENTZERRUNG = TerzEQ(tuple(3 * np.sin(np.arange(28) * 0.9)))
WEICHE = (Hochpass(30, 4), Tiefpass(90, 4))
ANLAGEN = {
    "gleiche Nieren": (
        [
            Quelle((1, 1, 2), ZACKIG, 30, richtcharakteristik=niere),
            Quelle((1, 4, 2), ZACKIG, -30, richtcharakteristik=niere, verzoegerung_s=0.02),
        ],
        1e-3,
    ),
    "Gradient": (
        [Quelle((1, 2, 1), BASS, invertiert=True), Quelle((2, 2, 1), BASS, verzoegerung_s=0.003)],
        1e-3,
    ),
    "Weiche": (
        [
            Quelle((1, 3, 1), BASS, filter=WEICHE),
            Quelle((1, 1, 2), ZACKIG, filter=(Hochpass(90, 4), Glocke(125, -6, 4))),
            Quelle((1, 4, 2), ZACKIG, filter=(Hochpass(90, 4),)),
        ],
        0.02,
    ),
    "Terz-EQ": ([Quelle((1, 1, 2), filter=ENTZERRUNG), Quelle((1, 4, 2))], 0.02),
}


@pytest.mark.parametrize("name", ANLAGEN)
def test_gemeinsamer_lauf_gleicht_einzelnen(monkeypatch, name):
    quellen, grenze = ANLAGEN[name]
    raum = quader(7, 5, 3, Material("", 0.4))
    punkte = [[5.2, 1.3, 1.2], [4.1, 3.9, 1.6], [6.3, 2.2, 0.8]]
    f = np.arange(20, 141, 1.0)
    # Laenger als die Nachhallzeit: Wo ein Lauf endet, darf keine Rolle spielen
    option = {"f_max_hz": 125, "dauer_s": 1.5}
    laeufe = []
    antwort = fdtd._Wellenrechnung.antwort_gemeinsam
    monkeypatch.setattr(
        fdtd._Wellenrechnung,
        "antwort_gemeinsam",
        lambda self, strahler, *r: laeufe.append(len(strahler)) or antwort(self, strahler, *r),
    )
    gemeinsam = schalldruck_wellen(quellen, punkte, f, raum, **option)
    assert len(laeufe) == 1 and laeufe[0] >= len(quellen)
    monkeypatch.setattr(fdtd, "SIGNALFEHLER_MAX", -1)
    einzeln = schalldruck_wellen(quellen, punkte, f, raum, **option)
    assert len(laeufe) == 1 + laeufe[0]
    fehler = np.linalg.norm(gemeinsam - einzeln, axis=0) / np.linalg.norm(einzeln, axis=0)
    assert fehler.max() < grenze


def test_zu_lange_signale_rechnen_einzeln():
    # Richtwirkung mit Sprung ueber der Frequenz: Das Signal klingt nur mit 1/t ab
    def sprung(richtung, frequenz_hz):
        return np.where(frequenz_hz < 80, 1.0, 0.1) * np.ones((len(richtung), 1))

    quellen = [Quelle((1, 1, 1), richtcharakteristik=sprung), Quelle((2, 3, 1))]
    raum = quader(5, 4, 3, Material("", 0.5))
    rechnung = fdtd._Wellenrechnung(raum, [[3, 2, 1]], 3.0, 125)
    strahler = [(q.position_m, 0, np.ones(1)) for q in quellen]
    f = np.arange(20, 125, 1.0)
    assert fdtd._gemeinsame_signale(quellen, strahler, rechnung, f) is None
    glatt = [replace(q, richtcharakteristik=niere) for q in quellen]
    assert fdtd._gemeinsame_signale(glatt, strahler, rechnung, f) is not None
    # Lohnt sich nicht: Verzoegerung laenger als ein zweiter Lauf
    spaet = [glatt[0], replace(glatt[1], verzoegerung_s=3.0)]
    assert fdtd._gemeinsame_signale(spaet, strahler, rechnung, f) is None


def test_gemeinsame_filter():
    a, b, c = Hochpass(30), Tiefpass(90), Glocke(60, 3)
    quellen = [Quelle((0, 0, 0), filter=f) for f in ((a, b, a), (a, c, a), (c, a))]
    assert _gemeinsame_filter(quellen[:2]) == [a, a]
    assert _gemeinsame_filter(quellen) == [a]


@pytest.mark.parametrize(
    "alpha, grenze", [(0.0, 3e-5), (np.repeat([0, 0.3], (6, 22)), 3e-5), (FALLEND, 1e-5)]
)
def test_einfache_genauigkeit(alpha, grenze):
    # Ohne Verluste bei tiefsten Frequenzen summiert sich die Rundung am staerksten
    raum = quader(8, 7, 5, Material("", tuple(np.broadcast_to(alpha, 28))))
    einfach, doppelt = (
        wellenantwort([1.2, 1.7, 1.1], [3.4, 5.2, 1.5], raum, 1.0, doppelt=d).druck[0]
        for d in (False, True)
    )
    assert einfach.dtype == np.float32 and doppelt.dtype == np.float64
    assert np.max(np.abs(einfach - doppelt)) < grenze * np.max(np.abs(doppelt))


def test_genauigkeit_wird_gewaehlt():
    # Kleiner, tieffrequent verlustfreier Raum: Schaetzung zu gross, also doppelte Genauigkeit
    ort, punkt = [1, 1, 1], [2, 2, 1]
    klein = wellenantwort(ort, punkt, quader(3, 2.5, 2, HART), 1.0)
    gross = wellenantwort(ort, punkt, quader(12, 10, 5, Material("", 0.2)), 0.1)
    assert klein.druck.dtype == np.float64 and gross.druck.dtype == np.float32


def test_speicher_bei_vielen_ecken():
    # Boden mit 400 Ecken: Punkte mal Kanten auf einmal waeren rund 7 GB
    winkel = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    radius = 6 + 0.3 * np.cos(40 * winkel)
    umriss = np.column_stack([radius * np.cos(winkel), radius * np.sin(winkel)])
    raum = extrusion(umriss, 3, HART)
    tracemalloc.start()
    gitter = Gitter(raum, 0.14, 250)
    spitze = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert spitze < 150e6
    assert gitter.volumen_m3 == pytest.approx(raum.volumen_m3, rel=1e-3)


def test_naechste_flaeche():
    raum = extrusion(L_FORM, 5, HART)
    punkte = np.random.default_rng(1).uniform(-1, 11, (500, 3))
    nummern = [0, 2, 3, 5, 6]
    abstand = np.array([raum.flaechen[n].entfernung_m(punkte) for n in nummern])
    nummer = _naechste_flaeche(punkte, raum, nummern, 0.5)
    ist = abstand[[nummern.index(n) for n in nummer], np.arange(500)]
    np.testing.assert_allclose(ist, abstand.min(axis=0), atol=1e-8)
    assert np.all(_naechste_flaeche(punkte, raum, [], 0.5) == -1)


def test_threadwahl_findet_die_schnellste():
    dauer = {4: 1.5, 6: 1.1, 8: 1.2, 12: 1.3, 16: 1.35, 0: 1.4}
    wahl, probiert = fdtd._Threadwahl(20), []
    for nr in range(12):
        probiert.append(wahl.naechste())
        # Der erste Abschnitt ist langsam und zaehlt nicht, der dritte (6 Threads) ein Ausreisser
        wahl.merke(9.0 if nr == 0 else 1.29 if nr == 2 else dauer[probiert[-1]])
    assert probiert[:7] == [0, 4, 6, 8, 12, 16, 0] and set(probiert[7:10]) == {8, 6, 12}
    assert probiert[10:] == [6, 6]
    # Wenige Prozessorkerne: nichts zu probieren ausser kleineren Zahlen
    assert list(fdtd._Threadwahl(4).zeiten) == [0]
    assert list(fdtd._Threadwahl(8).zeiten) == [4, 6, 0]


def test_threadwahl_aendert_das_ergebnis_nicht():
    raum = quader(6, 5, 3, Material("Putz", 0.1))
    if raum._kern is None:
        pytest.skip("C++-Kern nicht gebaut")
    a, b = [1.2, 1.7, 1.1], [3.4, 4.2, 1.5]
    fest, gesucht = (wellenantwort(a, b, raum, 1.5, kerne=k).druck for k in (2, None))
    assert fest.shape[1] > 9 * fdtd.SCHRITTE_JE_AUFRUF
    np.testing.assert_array_equal(fest, gesucht)
