# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import (
    Glocke,
    Luft,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    ankunftszeiten_s,
    kennwerte,
    niere,
    quader,
    staerkemass_db,
    terzpegel,
)
from akufora.abstrahlung import freifeldpegel_10m_db
from akufora.geometrie import Polygon, Raum
from akufora.laufzeit import erste_ankunft_s
from akufora.raytracing import EnergieZeitKurve
from akufora.sprache import einzahlwerte
from akufora.statistik import nachhallzeit_eyring

TERZ_1K = 17


def test_freifeldpegel():
    # Kugel: 20 dB weniger als in 1 m; Niere: Mittel von ((1 + cos) / 2)^2 ist 1/3
    np.testing.assert_allclose(freifeldpegel_10m_db(Quelle((0, 0, 0), 100)), 80, atol=1e-9)
    box = Quelle((0, 0, 0), 100, azimut_grad=50, verstaerkung_db=-3, richtcharakteristik=niere)
    np.testing.assert_allclose(freifeldpegel_10m_db(box), 77 - 10 * np.log10(3), atol=2e-3)
    entzerrt = freifeldpegel_10m_db(Quelle((0, 0, 0), 100, filter=[Glocke(1000, 6, 0.3)]))
    assert entzerrt[TERZ_1K] == pytest.approx(86, abs=0.1)


def test_staerkemass_im_freifeld():
    """In 10 m Abstand von einer Kugel ist G = 0, bei halbem Abstand 6 dB mehr."""
    quelle = Quelle((0, 0, 0), 93)
    luft = Luft()
    pegel = terzpegel([quelle], [(10, 0, 0), (0, 5, 0)], luft)
    from akufora.baender import exakte_mittenfrequenzen

    daempfung = luft.daempfung_db_m(exakte_mittenfrequenzen())
    g = staerkemass_db(pegel, quelle)
    np.testing.assert_allclose(g[0], -10 * daempfung, atol=1e-6)
    np.testing.assert_allclose(g[1], 20 * np.log10(2) - 5 * daempfung, atol=1e-6)


@pytest.fixture(scope="module")
def saal():
    """Diffus reflektierender Raum mit einem Ergebnis je Platz und auf einer Flaeche."""
    p = Projekt("Saal", raum=quader(15, 11, 8, Material("Putz", 0.15, 0.7)))
    p.quellen["Q"] = Quelle((3, 4, 2), 90, richtcharakteristik=niere, azimut_grad=180)
    p.punkte_m["A"] = (11, 7, 3)
    p.publikum["Parkett"] = Publikumsflaeche(
        [(6, 2, 0), (13, 2, 0), (13, 9, 0), (6, 9, 0)], raster_m=1.5
    )
    p.berechne("Platz", strahlen=20000, radius_m=1.0, seed=1)
    p.berechne("Hall", flaeche="Parkett", strahlen=4000, radius_m=0.9, seed=1)
    return p


def test_staerkemass_im_hallfeld(saal):
    """G = 10 lg(31200 T / V) im diffusen Feld, unabhaengig vom Pegel."""
    flaeche, volumen = 2 * (15 * 11 + 15 * 8 + 11 * 8), 15 * 11 * 8
    t = nachhallzeit_eyring(volumen, [flaeche], [0.15])
    abstand = np.linalg.norm(np.subtract((11, 7, 3), (3, 4, 2)))
    # Barron: Der Nachhall beginnt erst mit dem Direktschall; die Niere zeigt vom Platz weg
    c = saal.luft.schallgeschwindigkeit_m_s
    soll = 10 * np.log10(31200 * t / volumen * np.exp(-6 * np.log(10) * abstand / c / t))
    assert saal.kartenwerte("Platz", "g", 1000)[0] == pytest.approx(soll, abs=0.7)
    assert saal.kartenwerte("Platz", "g")[0] == pytest.approx(soll, abs=0.7)

    leiser = saal.variante("Leiser")
    leiser.quellen["Q"] = Quelle((3, 4, 2), 70, richtcharakteristik=niere, azimut_grad=180)
    leiser.berechne("Platz", strahlen=20000, radius_m=1.0, seed=1)
    np.testing.assert_allclose(leiser.kartenwerte("Platz", "g"), saal.kartenwerte("Platz", "g"))


def test_mittel_ist_oktavweise():
    """Verschiedene Terzpegel: Verhaeltnis je Oktave, dann Mittel in dB."""
    from akufora.auswertung import kurvenwerte

    terzen = np.zeros(28)
    terzen[13:19] = [0, 3, 6, 10, 0, 0]
    energie = 20e-6**2 * 10 ** (terzen / 10)
    kurve = EnergieZeitKurve(np.tile(energie, (1, 4, 1)) / 4, 1e-3, np.zeros(1), 0.0)
    quelle = Quelle((0, 0, 0), 20)  # 0 dB in 10 m
    oktaven = [np.mean(10 ** (terzen[i : i + 3] / 10)) for i in (13, 16)]
    soll = np.mean(10 * np.log10(oktaven))
    np.testing.assert_allclose(kurvenwerte(kurve, "g", None, [quelle]), soll, atol=1e-9)


def test_groessen_wie_kennwerte(saal):
    daten = saal.ergebnisse["Hall"].daten
    k = kennwerte(daten)
    for name, feld in (("t30", k.t30_s), ("c80", k.c80_db), ("d50", k.d50), ("ts", 1e3 * k.ts_s)):
        np.testing.assert_allclose(saal.kartenwerte("Hall", name, 1000), feld[:, TERZ_1K])
    e = einzahlwerte(daten)
    for name in ("t30", "edt", "c80", "d50", "sti"):
        np.testing.assert_allclose(saal.kartenwerte("Hall", name), e[name.upper()])
    pegel = saal.kartenwerte("Hall", "pegel", 1000)
    np.testing.assert_allclose(pegel, daten.terzpegel_db()[:, TERZ_1K])


@pytest.fixture
def bilder(monkeypatch):
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure

    gesammelt = []

    def sammle(bild, *a, **k):
        texte = [t.get_text() for a in bild.axes for t in a.texts]
        legende = [a.get_title(loc="left") for a in bild.axes[0].child_axes]
        gesammelt.append((bild, texte, legende))

    monkeypatch.setattr(Figure, "savefig", sammle)
    return gesammelt


def test_karten(saal, bilder):
    saal.zeichne_karte("Hall", "k.png", groesse="g")
    saal.zeichne_karte("Hall", "k.png", groesse="ts", band_hz=500)
    saal.zeichne_ansicht("k.png", "Hall", "c80", band_hz=2000)
    saal.zeichne_differenz("Hall", saal, "k.png", "t30")
    texte = [t for _, t, _ in bilder]
    assert "Parkett: Hall, Stärkemaß G, Mittel 500 Hz und 1 kHz" in texte[0]
    assert "Parkett: Hall, Schwerpunktzeit Ts, Terz 500 Hz" in texte[1]
    assert "Hall: C80, Terz 2 kHz" in texte[2]
    assert "Parkett: Hall, T30, Mittel 500 Hz und 1 kHz, „Saal“ minus „Saal“" in texte[3]
    assert [einheit for _, _, (einheit,) in bilder] == ["dB", "ms", "dB", "s"]


def test_fehler(saal):
    with pytest.raises(ValueError, match="Größe 'X' gibt es nicht"):
        saal.kartenwerte("Hall", "X")
    with pytest.raises(ValueError, match="'sti' gilt für alle"):
        saal.kartenwerte("Hall", "sti", 1000)
    with pytest.raises(ValueError, match="Entweder werte"):
        saal.zeichne_karte("Hall", "k.png", np.zeros(3), groesse="g")
    zwei = saal.variante("Zwei")
    zwei.quellen["R"] = Quelle((3, 7, 2), 90)
    zwei.berechne("Platz", strahlen=500, radius_m=1.0)
    with pytest.raises(ValueError, match="einzelnen Lautsprecher"):
        zwei.kartenwerte("Platz", "g")
    zwei.solo("Q")
    with pytest.raises(ValueError, match="veraltet"):
        zwei.kartenwerte("Platz", "g")
    zwei.berechne("Direkt", "direktschall")
    with pytest.raises(ValueError, match="energie_zeit_kurve"):
        zwei.kartenwerte("Direkt", "g")


def test_ankunftszeiten():
    luft = Luft()
    c = luft.schallgeschwindigkeit_m_s
    quellen = [Quelle((0, 0, 0)), Quelle((10, 0, 0), verzoegerung_s=0.02)]
    zeiten = ankunftszeiten_s(quellen, [(3, 4, 0), (10, 6, 0)], luft=luft)
    soll = [[5 / c, np.hypot(7, 4) / c + 0.02], [np.hypot(10, 6) / c, 6 / c + 0.02]]
    np.testing.assert_allclose(zeiten, soll)
    erste = erste_ankunft_s(np.array([[np.nan, 2.0], [np.nan, np.nan], [3.0, 1.0]]))
    np.testing.assert_array_equal(erste, [2, np.nan, 1])


def test_ankunft_hinter_hindernis_fehlt():
    putz = Material("Putz", 0.1)
    kasten = quader(1, 4, 5.9, putz)
    wand = [Polygon((f.ecken_m + [6, 1, 0.01])[::-1], putz, "Wand") for f in kasten.flaechen]
    p = Projekt("S", raum=Raum([*quader(14, 6, 6, putz).flaechen, *wand]))
    p.quellen["Q"] = Quelle((2, 3, 2))
    p.punkte_m.update({"davor": (5, 3, 2), "dahinter": (9, 3, 2)})
    zeiten = p.ankunftszeiten_ms()
    assert zeiten[0] == pytest.approx(3e3 / p.luft.schallgeschwindigkeit_m_s)
    assert np.isnan(zeiten[1])


@pytest.fixture
def anlage():
    p = Projekt("Halle", raum=quader(40, 12, 8, Material("Putz", 0.1)))
    p.quellen["L"] = Quelle((1, 3, 4))
    p.quellen["R"] = Quelle((1, 9, 4))
    p.quellen["Delay"] = Quelle((21, 6, 4))
    p.punkte_m.update({"Mitte": (30, 6, 1.2), "Vorne": (10, 6, 1.2)})
    p.publikum["Parkett"] = Publikumsflaeche([(5, 1, 0), (39, 1, 0), (39, 11, 0), (5, 11, 0)])
    p.schnitte["Laengs"] = Schnittebene(von_m=(0, 6), bis_m=(40, 6), raster_m=1)
    return p


def test_delay_abgleich(anlage):
    """Die Differenz nennt genau das Delay, das beide gleichzeitig ankommen laesst."""
    c = anlage.luft.schallgeschwindigkeit_m_s
    diff = anlage.ankunftszeiten_ms("Delay", ["L", "R"])
    haupt, delay = np.linalg.norm([29, 3, 2.8]), np.linalg.norm([9, 0, 2.8])
    assert diff[0] == pytest.approx((delay - haupt) / c * 1e3)
    anlage.quellen["Delay"] = Quelle((21, 6, 4), verzoegerung_s=-diff[0] / 1e3)
    assert anlage.ankunftszeiten_ms("Delay", ["L", "R"])[0] == pytest.approx(0, abs=1e-9)
    assert anlage.ankunftszeiten_ms("Delay", ["L", "R"])[1] > 0
    assert len(anlage.ankunftszeiten_ms(flaeche="Parkett")) == 34 * 10


def test_karte_ankunftszeit(anlage, bilder):
    anlage.zeichne_ankunftszeit("a.png", "Parkett")
    anlage.zeichne_ankunftszeit("a.png", schnitt="Laengs", quellen="Delay", bezug=["L", "R"])
    assert "Parkett: Ankunftszeit des Direktschalls (L, R, Delay)" in bilder[0][1]
    assert "Laengs: Direktschall von Delay nach L, R" in bilder[1][1]
    assert bilder[0][2] == ["ms"]
    assert "0" in bilder[1][1]  # beschriftete Linie, an der beide gleichzeitig ankommen
    with pytest.raises(ValueError, match="Quellen gibt es nicht"):
        anlage.zeichne_ankunftszeit("a.png", "Parkett", quellen="X")
    anlage.schalte_stumm("L")
    with pytest.raises(ValueError, match="stumm: L"):
        anlage.ankunftszeiten_ms("Delay", "L")


def test_groessen_kommen_mit_der_rechnung_und_kosten_dann_nichts_mehr(saal, monkeypatch):
    """`berechne` bestimmt alle Groessen; die Karte liest sie nur noch, auch nach dem Speichern."""
    from akufora import auswertung, projekt

    def verboten(*_, **__):
        raise AssertionError("noch einmal gerechnet")

    monkeypatch.setattr(projekt, "werte_aus", verboten)
    monkeypatch.setattr(auswertung, "kennwerte", verboten)
    monkeypatch.setattr(EnergieZeitKurve, "terzpegel_db", verboten)
    for name in ("t30", "c80", "sti", "sprachpegel", "g", "echo_sprache", "pegel"):
        assert np.isfinite(saal.kartenwerte("Hall", name)).any(), name


def test_auswertung_in_der_projektdatei(saal, tmp_path):
    import h5py

    from akufora import lade_projekt

    pfad = tmp_path / "p.akufora"
    saal.speichere(pfad)
    neu = lade_projekt(pfad)
    alt, gelesen = saal.ergebnisse["Hall"].auswertung, neu.ergebnisse["Hall"].auswertung
    np.testing.assert_allclose(gelesen.spektrum, alt.spektrum, rtol=1e-6)
    assert gelesen.seitlich is None
    for name in ("t30", "c80", "sti", "g", "echo_musik"):
        soll = saal.kartenwerte("Hall", name)
        np.testing.assert_allclose(neu.kartenwerte("Hall", name), soll, rtol=1e-4, atol=1e-4)

    # Datei einer aelteren Version: ohne die Gruppen, beim ersten Bedarf nachgeholt
    import zipfile

    aelter = tmp_path / "alt.akufora"
    with zipfile.ZipFile(pfad) as quelle, zipfile.ZipFile(aelter, "w") as ziel:
        for teil in quelle.namelist():
            inhalt = quelle.read(teil)
            if teil.endswith(".h5"):
                (tmp_path / "e.h5").write_bytes(inhalt)
                with h5py.File(tmp_path / "e.h5", "a") as datei:
                    gruppen = [g for g in datei if g.startswith("auswertung ")]
                    assert len(gruppen) == 2
                    for g in gruppen:
                        del datei[g]
                inhalt = (tmp_path / "e.h5").read_bytes()
            ziel.writestr(teil, inhalt)
    p = lade_projekt(aelter)
    assert p.ergebnisse["Hall"].auswertung is None
    soll = saal.kartenwerte("Hall", "c80")  # aus den beim Speichern gerundeten Kurven
    np.testing.assert_allclose(p.kartenwerte("Hall", "c80"), soll, rtol=0, atol=0.01)
    assert p.ergebnisse["Hall"].auswertung is not None


def test_fehler_kommen_vor_der_rechnung(saal, monkeypatch):
    from dataclasses import replace

    from akufora import projekt

    p = saal.variante("Zwei")
    p.quellen["R"] = Quelle((3, 7, 2), 90)
    p.berechne("Platz", strahlen=500, radius_m=1.0)
    p.ergebnisse["Platz"] = replace(p.ergebnisse["Platz"], auswertung=None)

    def verboten(*_):
        raise AssertionError("vor der Pruefung gerechnet")

    monkeypatch.setattr(projekt, "werte_aus", verboten)
    for name, band, grund in (
        ("g", None, "eingeschaltet sind 2"),
        ("lf", None, "blick_m"),
        ("sti", 1000, "alle Oktaven"),
        ("echo_musik", 1000, "festes Frequenzband"),
    ):
        with pytest.raises(ValueError, match=grund):
            p.kartenwerte("Platz", name, band)
        with pytest.raises(ValueError, match=grund):
            p._pruefe_groesse(p.ergebnisse["Platz"], name, band)


def test_auswertung_in_teilen(monkeypatch):
    """Viele Teile ergeben dasselbe wie die Funktionen je Groesse, auch bei Impulsantworten."""
    from akufora import auswertung
    from akufora.echo import echo_kriterium
    from akufora.impulsantwort import Impulsantwort
    from akufora.sprache import Sprachsituation, sti_am_platz

    fs, rng = 24000, np.random.default_rng(1)
    t = np.arange(int(0.6 * fs)) / fs
    druck = rng.normal(size=(5, len(t))) * 10 ** (-3 * t / np.array([[0.3, 0.5, 0.7, 0.9, 1.1]]).T)
    ir = Impulsantwort(druck, fs, 250.0)
    monkeypatch.setattr(auswertung, "TEILWERTE", 1)
    a = auswertung.werte_aus(ir)
    kurve = ir.energie_zeit_kurve()
    k = kennwerte(kurve)
    np.testing.assert_allclose(a.kennwerte[:, 4], k.c80_db, equal_nan=True)
    np.testing.assert_allclose(a.kennwerte[:, 1], k.t30_s, equal_nan=True)
    np.testing.assert_allclose(a.terzpegel_db, ir.terzpegel_db())
    laut = Sprachsituation(sprachpegel_1m_dba=65.0, stoerpegel_db=(45.0,) * 7)
    for situation in (None, laut):
        soll = sti_am_platz(kurve, situation, [Quelle((0, 0, 0))])
        ist = a.groesse("sti", None, [Quelle((0, 0, 0))], situation)
        np.testing.assert_allclose(ist, soll, atol=1e-9)
    for nr, art in enumerate(("sprache", "musik")):
        np.testing.assert_allclose(a.echos[:, nr].T, echo_kriterium(ir, art))
