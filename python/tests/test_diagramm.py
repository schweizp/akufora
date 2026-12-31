# SPDX-License-Identifier: GPL-3.0-or-later
import numpy as np
import pytest

from akufora import (
    EnergieZeitKurve,
    Impulsantwort,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    kennwerte,
    lade_projekt,
    quader,
    zeichne_energie_zeit_kurve,
    zeichne_frequenzgang,
    zeichne_impulsantwort,
    zeichne_reflektogramm,
)
from akufora.baender import exakte_mittenfrequenzen, oktavenergie, oktavmitten
from akufora.diagramm import bildgroesse
from akufora.direktschall import P_BEZUG_PA
from akufora.spiegelquellen import Ankunft

FS = 24_000


@pytest.fixture
def achse(monkeypatch):
    """Liefert die Achse des zuletzt gespeicherten Diagramms."""
    figure = pytest.importorskip("matplotlib.figure")
    bilder = []
    speichere = figure.Figure.savefig

    def merke(bild, *args, **kwargs):
        bilder.append(bild)
        speichere(bild, *args, **kwargs)

    monkeypatch.setattr(figure.Figure, "savefig", merke)
    return lambda: bilder[-1].axes[0]


def linien(achse):
    return {zeile.get_label(): zeile.get_data() for zeile in achse.get_lines()}


def texte(achse):
    return [t.get_text() for t in achse.texts]


def stoesse(*zeiten_ms, druck_pa=0.1):
    h = np.zeros((1, FS))
    h[0, [round(t * FS / 1000) for t in zeiten_ms]] = druck_pa
    return Impulsantwort(h, FS, 250.0)


def abklingendes_rauschen(nachhallzeit_s, dauer_s=2.0):
    t = np.arange(int(dauer_s * FS)) / FS
    rauschen = np.random.default_rng(1).normal(size=(16, len(t)))
    return Impulsantwort(rauschen * 10 ** (-3 * t / nachhallzeit_s), FS, 250.0)


def test_oktaven():
    energie = np.zeros((2, 28))
    energie[0, 16:19] = 1, 2, 4  # Terzen 800 Hz, 1 kHz, 1,25 kHz
    energie[1, 0] = 5  # 20 Hz gehoert zu keiner vollstaendigen Oktave
    oktaven = oktavenergie(energie)
    assert oktaven[0].tolist() == [0, 0, 0, 0, 0, 7, 0, 0, 0]
    assert not oktaven[1].any()
    np.testing.assert_allclose(oktavmitten()[5], 1000)
    np.testing.assert_allclose(oktavmitten()[[0, -1]], [31.6, 7943], rtol=1e-3)


def test_pegel_eines_einzelnen_stosses():
    # Das Spektrum eines Stosses ist bei jeder Frequenz gleich seinem Druckwert
    antwort = stoesse(10)
    soll = 20 * np.log10(0.1 / P_BEZUG_PA)
    np.testing.assert_allclose(antwort.terzpegel_db()[0], soll, atol=1e-9)
    f, pegel = antwort.pegel_db()
    np.testing.assert_allclose(pegel, soll, atol=1e-9)
    np.testing.assert_allclose(f[[0, -1]], [20, 10_000])


def test_baender_ueber_der_halben_abtastrate():
    antwort = Impulsantwort(np.eye(1, 4000), 4000, 250.0)
    pegel = antwort.terzpegel_db()[0]
    oben = exakte_mittenfrequenzen() * 10**0.05
    assert np.isfinite(pegel[oben <= 2000]).all() and np.isneginf(pegel[oben > 2000]).all()
    f, fein = antwort.pegel_db()
    assert np.isfinite(fein).all() and f[-1] < 2000


def test_kammfilter_im_feinen_frequenzgang():
    # Zwei gleiche Stoesse im Abstand 5 ms: Nullstellen bei 100, 300, ... Hz, Maxima bei 200, 400
    f, pegel = stoesse(10, 15).pegel_db(1 / 48)
    einzeln = 20 * np.log10(0.1 / P_BEZUG_PA)
    p = np.interp([100, 200, 300, 400], f, pegel[0]) - einzeln
    np.testing.assert_allclose(p[[1, 3]], 20 * np.log10(2), atol=0.05)
    assert (p[[0, 2]] < -20).all()
    # Exakt gemittelt ueber den ganzen Bereich bleibt die doppelte Energie
    _, breit = stoesse(10, 15).pegel_db(3)
    assert breit[0, -1] - einzeln == pytest.approx(10 * np.log10(2), abs=0.05)


def test_energie_zeit_kurve_aus_impulsantwort():
    antwort = abklingendes_rauschen(0.8)
    kurve = antwort.energie_zeit_kurve()
    np.testing.assert_allclose(kurve.terzpegel_db(), antwort.terzpegel_db(), atol=1e-9)
    t30 = kennwerte(kurve).t30_s[:, 14:].mean(axis=0)
    np.testing.assert_allclose(t30, 0.8, rtol=0.05)


def test_schnelles_abklingen_bleibt_auswertbar():
    # Weit unter dem Nutzschall liegender Restschall darf die Nachhallzeit nicht verhindern
    antwort = abklingendes_rauschen(0.3)
    rest = 1e-6 * np.random.default_rng(2).normal(size=antwort.druck_pa.shape)
    antwort = Impulsantwort(antwort.druck_pa + rest, FS, 250.0)
    t30 = kennwerte(antwort.energie_zeit_kurve()).t30_s[:, 17:].mean(axis=0)
    np.testing.assert_allclose(t30, 0.3, rtol=0.05)


def test_frequenzgang(achse, tmp_path):
    pegel = np.linspace(90, 70, 28)
    pegel[3] = -np.inf
    zeichne_frequenzgang({"A": pegel, "B": pegel - 5}, tmp_path / "f.png", "Titel", "Unterzeile")
    bild = achse()
    f, werte = linien(bild)["B"]
    np.testing.assert_allclose(f, exakte_mittenfrequenzen())
    np.testing.assert_allclose(np.delete(werte, 3), np.delete(pegel, 3) - 5)
    assert np.isnan(werte[3])
    assert bild.get_ylim() == (60, 100)
    assert texte(bild) == ["Titel", "Unterzeile"]
    assert [t.get_text() for t in bild.get_legend().get_texts()] == ["A", "B"]


def test_impulsantwort(achse, tmp_path):
    zeichne_impulsantwort(stoesse(10, 40), tmp_path / "h.svg", "T", bis_ms=50)
    zeit, druck = achse().get_lines()[1].get_data()
    np.testing.assert_allclose(zeit[druck > 0], [0, 30], atol=1e-9)
    assert "Erste Ankunft nach 10,0 ms" in texte(achse())[1]


def test_energie_zeit_kurve(achse, tmp_path):
    # Exponentielles Abklingen mit T = 1 s ab 20 ms: 60 dB je Sekunde
    energie = np.zeros((1, 2000, 28))
    energie[0, 20:] = 10 ** (-6 * np.arange(1980) / 1000)[:, None]
    energie[0, :, 0] = 0
    kurve = EnergieZeitKurve(energie, 1e-3, np.array([0.02]), 0.0)
    zeichne_energie_zeit_kurve(kurve, tmp_path / "e.png", "T")
    zeit, abklingen = linien(achse())["Abklingkurve"]
    np.testing.assert_allclose(np.interp([0, 100, 500], zeit, abklingen), [0, -6, -30], atol=1e-3)
    assert achse().get_xlim()[1] == pytest.approx(70 / 60 * 1000, abs=1.1)
    unterzeile = texte(achse())[1]
    assert "T30 1,00 s; EDT 1,00 s" in unterzeile and "1 kHz" in unterzeile
    zeichne_energie_zeit_kurve(kurve, tmp_path / "e.png", "T", band_hz=None, bis_ms=300)
    assert achse().get_xlim()[1] == 300
    with pytest.raises(ValueError, match="leer"):
        zeichne_energie_zeit_kurve(kurve, tmp_path / "e.png", "T", band_hz=20)
    with pytest.raises(ValueError, match="Nennfrequenz"):
        zeichne_energie_zeit_kurve(kurve, tmp_path / "e.png", "T", band_hz=1010)


def saal():
    projekt = Projekt("Saal", raum=quader(10, 8, 4, Material("Putz", 0.2, 0.0)))
    projekt.quellen["Links"] = Quelle((1, 2, 2), 90)
    projekt.quellen["Rechts"] = Quelle((1, 6, 2), 90)
    projekt.punkte_m = {"Mitte": (6, 4, 2), "Seite": (6, 2, 2)}
    return projekt


def test_reflektogramm(achse, tmp_path):
    projekt = saal()
    projekt.zeichne_reflektogramm("Seite", tmp_path / "r.png", ordnung=1, band_hz=100)
    kurven = linien(achse())
    c = projekt.luft.schallgeschwindigkeit_m_s
    zeit, pegel = kurven["Direktschall"]
    wege = np.array([5, np.hypot(5, 4)])
    np.testing.assert_allclose(zeit, (wege - 5) / c * 1000, atol=1e-6)
    np.testing.assert_allclose(pegel, 90 - 20 * np.log10(wege), atol=0.02)
    # Je Quelle vier Waende, Boden und Decke; die Decke liegt 2 m hoeher
    assert len(kurven["1. Ordnung"][0]) == 12
    decke = np.hypot(5, 4)
    assert np.isclose(kurven["1. Ordnung"][0], (decke - 5) / c * 1000).any()
    liste = texte(achse())[-1]
    assert liste.startswith("1  Links\n    0,0 ms, 76,0 dB\n2  ")
    assert "  Rechts\n" in liste and "Boden (Links)" in liste

    # Am symmetrischen Platz teilen sich beide Boxen eine Marke, stumme fehlen
    projekt.zeichne_reflektogramm("Mitte", tmp_path / "r.png")
    assert texte(achse())[-1].startswith("1  Links, Rechts\n")
    projekt.solo("Rechts")
    projekt.zeichne_reflektogramm("Mitte", tmp_path / "r.png")
    assert texte(achse())[-1].startswith("1  Rechts\n    0,0 ms, 87,0 dB(A)\n2  Boden, Decke\n")


def test_reflektogramm_ohne_direktschall(achse, tmp_path):
    zeichne_reflektogramm(
        {"Q": [Ankunft(0.01, np.full(28, 60.0), (0,)), Ankunft(0.02, np.full(28, 0.0), (0, 1))]},
        tmp_path / "r.png", "T", band_hz=1000,
    )  # fmt: skip
    assert "kein Direktschall; 1 Ankünfte außerhalb" in texte(achse())[1]
    with pytest.raises(ValueError, match="weder"):
        zeichne_reflektogramm({"Q": []}, tmp_path / "r.png", "T")


def test_projekt(achse, tmp_path):
    projekt = saal()
    projekt.publikum["Parkett"] = Publikumsflaeche([(4, 1, 0), (8, 1, 0), (8, 7, 0), (4, 7, 0)])
    # 1,2 s genuegen fuer T30: der Raum hat nach Sabine 0,85 s
    kurve = projekt.berechne("Nachhall", strahlen=1000, dauer_s=1.2, radius_m=0.5).daten
    projekt.berechne("Direkt", "direktschall", flaeche="Parkett")
    projekt.speichere(tmp_path / "p.akufora")
    projekt = lade_projekt(tmp_path / "p.akufora")
    ziel = tmp_path / "d.png"

    projekt.zeichne_diagramm("Nachhall", ziel)
    # Die Datei enthaelt gerundete Kurven: hoechstens 2**-11 je Wert, also 0,0021 dB
    np.testing.assert_allclose(linien(achse())["Seite"][1], kurve.terzpegel_db()[1], atol=0.0022)
    projekt.zeichne_diagramm("Nachhall", ziel, aufloesung="oktave", plaetze="Seite")
    assert len(achse().get_lines()[0].get_xdata()) == 9
    assert "Summenpegel dB(A)" in texte(achse())[1]
    projekt.zeichne_diagramm("Nachhall", ziel, "nachhallzeit", plaetze="Seite")
    werte = linien(achse())
    assert list(werte) == ["T30", "T20", "EDT"]
    np.testing.assert_allclose(werte["T30"][1], kennwerte(kurve).t30_s[1], rtol=2e-3)
    projekt.zeichne_diagramm("Nachhall", ziel, "nachhallzeit", aufloesung="oktave")
    assert list(linien(achse())) == ["Mitte", "Seite"]
    projekt.zeichne_diagramm("Nachhall", ziel, "energie_zeit_kurve", plaetze="Mitte", band_hz=500)
    assert "500 Hz" in texte(achse())[1]
    projekt.zeichne_diagramm("Direkt", ziel, plaetze=[0, 7])
    assert list(linien(achse())) == ["Parkett, Platz 0", "Parkett, Platz 7"]

    for angaben, meldung in (
        (dict(ergebnis="Direkt"), "1 bis 16 Kurven"),
        (dict(ergebnis="Direkt", plaetze=-1), "gibt es in diesem Ergebnis nicht"),
        (dict(ergebnis="Direkt", art="nachhallzeit", plaetze=0), "energie_zeit_kurve"),
        (dict(ergebnis="Nachhall", plaetze="Balkon"), "Balkon"),
        (dict(ergebnis="Nachhall", art="energie_zeit_kurve"), "genau einen Platz"),
        (dict(ergebnis="Nachhall", art="impulsantwort", plaetze="Mitte"), "keine Impulsantwort"),
        (dict(ergebnis="Nachhall", art="torte"), "torte"),
        (dict(ergebnis="Nachhall", aufloesung="fein"), "fein"),
    ):
        with pytest.raises(ValueError, match=meldung):
            projekt.zeichne_diagramm(pfad=ziel, **angaben)
    projekt.punkte_m["Mitte"] = (5, 4, 2)
    with pytest.raises(ValueError, match="veraltet"):
        projekt.zeichne_diagramm("Nachhall", ziel)


def test_projekt_mit_impulsantwort(achse, tmp_path):
    projekt = saal()
    projekt.berechne(
        "IR", "impulsantwort", strahlen=300, dauer_s=0.3, f_max_hz=63, abtastrate_hz=8000
    )  # fmt: skip
    ziel = tmp_path / "d.png"
    projekt.zeichne_diagramm("IR", ziel)
    assert len(linien(achse())["Mitte"][0]) > 300  # fein aufgeloest
    projekt.zeichne_diagramm("IR", ziel, aufloesung="terz")
    assert len(linien(achse())["Mitte"][0]) == 28
    for art in ("impulsantwort", "energie_zeit_kurve"):
        projekt.zeichne_diagramm("IR", ziel, art, plaetze="Seite")
        assert "Seite" in texte(achse())[0]


def test_bildgroesse_gilt_nur_im_block(tmp_path):
    pytest.importorskip("matplotlib")

    def breite(name):
        zeichne_frequenzgang({"A": np.full(28, 80.0)}, tmp_path / name, "T")
        return int.from_bytes((tmp_path / name).read_bytes()[16:20], "big")

    vorher = breite("a.png")
    with bildgroesse(5, 2.5):
        assert breite("b.png") < 0.8 * vorher
    assert breite("c.png") == vorher


def test_marken_liegen_im_bild_wo_sie_gemeldet_sind(tmp_path):
    from matplotlib.image import imread

    projekt = Projekt(
        "P", raum=quader(10, 8, 4, Material("Putz", 0.1)), quellen={"Q": Quelle((2, 3, 2))},
        punkte_m={"A": (8, 5, 1.2)},
    )  # fmt: skip
    marken = projekt.zeichne_reflektogramm("A", tmp_path / "ohne.png")
    direkt = next(m for m in marken if m[0].ordnung == 0)
    mit = projekt.zeichne_reflektogramm("A", tmp_path / "mit.png", gewaehlt=[direkt[0].schluessel])
    bild = imread(tmp_path / "mit.png")[..., :3]
    rot = np.abs(bild - [0xD1 / 255, 0x39 / 255, 0x5A / 255]).max(axis=2) < 0.02
    x, y = next((x, y) for w, x, y in mit if w.schluessel == direkt[0].schluessel)
    hoehe, breite = rot.shape
    # Der rote Ring liegt rundum: rechts und links der Marke gleich weit
    zeile = np.flatnonzero(rot[round(y * hoehe)])
    assert (zeile.min() + zeile.max()) / 2 == pytest.approx(x * breite, abs=2)
    assert len(zeile) and not rot[: round(y * hoehe) - 40, zeile].all()


def test_reflektogramm_mit_relativen_pegeln(achse, tmp_path):
    projekt = saal()
    projekt.zeichne_reflektogramm("Seite", tmp_path / "r.png", ordnung=1, relativ=True)
    kurven = linien(achse())
    # Direktschall aus 5 m ist 0 dB; Boden und Decke liegen als Umweg bei sqrt(5² + 4²) m
    wege = np.array([5, np.hypot(5, 4)])
    np.testing.assert_allclose(kurven["Direktschall"][1], -20 * np.log10(wege / 5), atol=0.1)
    assert achse().get_ylabel() == "Pegel relativ zum Direktschall in dB"
    assert "; 0 dB = Links, 87,6 dB(A)" in texte(achse())[1]
    liste = texte(achse())[-1]
    assert liste.startswith("1  Links\n    0,0 ms, 0,0 dB\n2  ") and "ms, −2,2 dB" in liste
    # Nummern wie ohne die Angabe, und die Unterschiede passen zu den angezeigten Pegeln
    ohne, mit = (projekt.reflexionswege("Seite", relativ=r) for r in (False, True))
    assert [(w.schluessel, w.nummer) for w in ohne] == [(w.schluessel, w.nummer) for w in mit]
    for a, b in zip(ohne, mit, strict=True):
        assert b.pegel_db == pytest.approx(round(a.pegel_db, 1) - 87.6)


def test_relativer_pegel_ueber_dem_direktschall_und_ohne_ihn(achse, tmp_path):
    def ankunft(zeit_s, pegel_db, folge):
        return Ankunft(zeit_s, np.full(28, pegel_db), folge)

    ankuenfte = {"Q": [ankunft(0.01, 60.0, ()), ankunft(0.02, 66.0, (0,))]}
    marken = zeichne_reflektogramm(ankuenfte, tmp_path / "r.png", "T", band_hz=1000, relativ=True)
    assert [w.pegel_db for w, _, _ in marken] == [0, 6]
    assert achse().get_ylabel() == "Pegel relativ zum Direktschall in dB, Terz 1 kHz"
    ankuenfte = {"Q": [ankunft(0.01, 60.0, (0,)), ankunft(0.02, 55.0, (1,))]}
    marken = zeichne_reflektogramm(ankuenfte, tmp_path / "r.png", "T", band_hz=1000, relativ=True)
    assert [w.pegel_db for w, _, _ in marken] == [0, -5]
    assert achse().get_ylabel().startswith("Pegel relativ zur ersten Ankunft")
