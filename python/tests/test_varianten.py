# SPDX-License-Identifier: GPL-3.0-or-later
from dataclasses import replace

import numpy as np
import pytest

from akufora import (
    Darstellung,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    Sprachsituation,
    Toleranzband,
    flaechenstatistik,
    kennwerte,
    lade_projekt,
    quader,
    terzpegel,
    zeichne_differenz,
    zeichne_karte,
)
from akufora.farbskala import differenzskala

PARKETT = [(2, 1, 0), (12, 1, 0), (12, 7, 0), (2, 7, 0)]


def saal():
    quellen = {n: Quelle((1, y, 4), 100) for n, y in (("L", 2), ("M", 4), ("R", 6))}
    return Projekt(
        "Leer",
        quader(14, 8, 6, Material("Putz", 0.1, 0.2)),
        quellen,
        publikum={"Parkett": Publikumsflaeche(PARKETT)},
    )


def test_stumm_und_solo(tmp_path):
    projekt = saal()
    punkte = projekt.publikum["Parkett"].punkte_m
    alle = projekt.berechne("Alle", "direktschall", "Parkett").daten.pegel_db
    projekt.schalte_stumm("M")
    assert not projekt.ist_aktuell("Alle")
    seiten = projekt.berechne("Seiten", "direktschall", "Parkett").daten.pegel_db
    soll = terzpegel([projekt.quellen["L"], projekt.quellen["R"]], punkte)
    np.testing.assert_array_equal(seiten, soll)
    projekt.solo("M")
    mitte = projekt.berechne("Mitte", "direktschall", "Parkett").daten.pegel_db
    np.testing.assert_array_equal(mitte, terzpegel([projekt.quellen["M"]], punkte))

    # Der Zustand gehoert zum Projekt, stumme Quellen bleiben darin
    projekt.speichere(tmp_path / "p.akufora")
    zurueck = lade_projekt(tmp_path / "p.akufora")
    assert zurueck.stumm == {"L", "R"} and list(zurueck.quellen) == ["L", "M", "R"]
    assert zurueck.ist_aktuell("Mitte") and not zurueck.ist_aktuell("Alle")
    # Wieder eingeschaltet: Das alte Ergebnis gilt ohne neue Rechnung
    zurueck.schalte_stumm()
    assert zurueck.ist_aktuell("Alle") and not zurueck.ist_aktuell("Mitte")
    np.testing.assert_allclose(zurueck.ergebnisse["Alle"].daten.pegel_db, alle, rtol=1e-6)

    zurueck.schalte_stumm("L")
    zurueck.schalte_stumm("M", "R")
    with pytest.raises(ValueError, match="aktive Quellen"):
        zurueck.berechne("Still", "direktschall", "Parkett")
    zurueck.solo()
    assert zurueck.stumm == set()
    for funktion in (zurueck.solo, zurueck.schalte_stumm):
        with pytest.raises(ValueError, match="gibt es nicht: X"):
            funktion("L", "X")
    assert zurueck.stumm == set()


def test_variante_ist_unabhaengig():
    projekt = saal()
    projekt.berechne("D", "direktschall", "Parkett")
    projekt.stumm = {"M"}
    leiser = projekt.variante("Leiser")
    assert leiser.ergebnisse == {} and "D" in projekt.ergebnisse and leiser.stumm == {"M"}
    leiser.quellen["L"] = replace(leiser.quellen["L"], verstaerkung_db=-6)
    leiser.schalte_stumm("R")
    leiser.publikum["Rang"] = Publikumsflaeche(PARKETT)
    assert projekt.quellen["L"].verstaerkung_db == 0 and projekt.stumm == {"M"}
    assert list(projekt.publikum) == ["Parkett"]
    gross = quader(20, 8, 6, Material("Putz", 0.1))
    assert projekt.variante("Gross", raum=gross).raum is gross


def test_differenzskala():
    # Mitte grau, Grenzen symmetrisch, gleiche Unterschiede immer in derselben Farbe
    for groesste, stufen in ((0, 1), (1.4, 1), (1.6, 2), (3.2, 3), (4.5, 4), (30, 4)):
        s = differenzskala([-groesste, 0.1, np.nan])
        np.testing.assert_allclose(s.werte, np.arange(-stufen - 0.5, stufen + 1))
        assert s.farben[stufen] == "#efefef" and len(s.farben) == 2 * stufen + 1
        assert s.farben[stufen + 1] == "#f8c3c3" and s.farben[stufen - 1] == "#b6d5f8"
    np.testing.assert_allclose(differenzskala([4], stufe=2).werte, [-5, -3, -1, 1, 3, 5])
    with pytest.raises(ValueError):
        differenzskala([1], 0)


def aufruf(monkeypatch):
    """Faengt die Angaben an `zeichne_karte` ab, gezeichnet wird trotzdem."""
    aufrufe = []

    def merke(flaeche, werte, pfad, titel, **angaben):
        aufrufe.append((werte, titel, angaben))
        zeichne_karte(flaeche, werte, pfad, titel, **angaben)

    monkeypatch.setattr("akufora.karte.zeichne_karte", merke)
    return aufrufe


def test_differenz_zwischen_varianten(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    aufrufe = aufruf(monkeypatch)
    leer = saal()
    leiser = leer.variante("Leiser")
    leiser.quellen = {n: replace(q, verstaerkung_db=-3) for n, q in leer.quellen.items()}
    for p in (leer, leiser):
        p.berechne("Direkt", "direktschall", "Parkett")
    leiser.zeichne_differenz("Direkt", leer, tmp_path / "d.png")
    werte, titel, _ = aufrufe[-1]
    np.testing.assert_allclose(werte, -3, atol=1e-9)
    assert titel == "Parkett: Direkt, Summenpegel dB(A), „Leiser“ minus „Leer“"

    # Mehr Absorption: hoeheres C80
    vorhang = leer.variante("Vorhang", raum=quader(14, 8, 6, Material("Vorhang", 0.5, 0.2)))
    angaben = dict(strahlen=2000, radius_m=0.4, dauer_s=0.8, baender=[17])
    for p in (leer, vorhang):
        p.berechne("Hall", flaeche="Parkett", **angaben)
    vorhang.zeichne_differenz(
        "Hall", leer, tmp_path / "c.svg", lambda d: kennwerte(d).c80_db[:, 17], isolinien=True
    )
    assert aufrufe[-1][0].mean() > 3
    assert (tmp_path / "d.png").exists() and (tmp_path / "c.svg").exists()

    feiner = leer.variante("Fein", publikum={"Parkett": Publikumsflaeche(PARKETT, raster_m=0.5)})
    feiner.berechne("Direkt", "direktschall", "Parkett")
    with pytest.raises(ValueError, match="verschiedene Plätze"):
        feiner.zeichne_differenz("Direkt", leer, tmp_path / "x.png")
    leer.schalte_stumm("M")
    with pytest.raises(ValueError, match="'Leer' ist veraltet"):
        leiser.zeichne_differenz("Direkt", leer, tmp_path / "x.png")


def test_differenz_mit_fehlenden_werten(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    aufrufe, f = aufruf(monkeypatch), Publikumsflaeche(PARKETT)
    a, b = np.full(60, 5.0), np.full(60, 4.0)
    a[0], b[1], a[2], b[2] = np.nan, -np.inf, -np.inf, -np.inf
    zeichne_differenz(f, a, b, tmp_path / "d.png", "Test")
    assert np.isnan(aufrufe[-1][0][:3]).all() and np.all(aufrufe[-1][0][3:] == 1)
    with pytest.raises(ValueError, match="gleich viele"):
        zeichne_differenz(f, a, b[:5], tmp_path / "x.png", "Test")


def linien(monkeypatch, tmp_path, flaeche, werte, isolinien, **angaben):
    """Punkte aller Isolinien je Wert."""
    from matplotlib.axes import Axes

    gefunden = {}
    original = Axes.tricontour

    def merke(self, *args, **kwargs):
        kurven = original(self, *args, **kwargs)
        for wert, pfad in zip(kurven.levels, kurven.get_paths(), strict=True):
            gefunden[float(wert)] = pfad.vertices.copy()
        return kurven

    monkeypatch.setattr(Axes, "tricontour", merke)
    ziel = tmp_path / "i.svg"
    zeichne_karte(flaeche, werte, ziel, "Test", isolinien=isolinien, **angaben)
    return gefunden


def test_isolinien(monkeypatch, tmp_path):
    pytest.importorskip("matplotlib")
    # Pegel einer Kugelquelle ueber der Mitte: Isolinien sind Kreise
    f = Publikumsflaeche([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], raster_m=0.25)
    abstand = np.linalg.norm(f.punkte_m - [0, 0, 3.2], axis=1)
    kreise = linien(monkeypatch, tmp_path, f, 94 - 20 * np.log10(abstand), [82, 78, 200])
    assert list(kreise) == [78, 82]
    for wert, punkte in kreise.items():
        soll = np.sqrt(10 ** ((94 - wert) / 10) - 4)
        np.testing.assert_allclose(np.linalg.norm(punkte, axis=1), soll, atol=0.02)


def test_isolinien_ueberspringen_einbuchtung(monkeypatch, tmp_path):
    pytest.importorskip("matplotlib")
    # U-Form: keine Linie im freien Hof zwischen x = 2 und 6, y > 2
    u = [(0, 0, 0), (8, 0, 0), (8, 6, 0), (6, 6, 0), (6, 2, 0), (2, 2, 0), (2, 6, 0), (0, 6, 0)]
    f = Publikumsflaeche(u, raster_m=0.5)
    y = f.punkte_m[:, 1]
    punkte = linien(monkeypatch, tmp_path, f, y, [1.1, 4.1])
    assert set(punkte) == {1.1, 4.1}
    x = punkte[4.1][:, 0]
    assert not np.any((x > 2) & (x < 6)) and x.min() < 1 and x.max() > 7
    # Zu wenig fuer Linien: eine Reihe, ein konstanter Wert, kaum gueltige Plaetze
    reihe = Publikumsflaeche([(0, 0, 0), (9, 0, 0), (9, 1, 0), (0, 1, 0)])
    assert linien(monkeypatch, tmp_path, reihe, np.arange(9.0), True) == {}
    zeichne_karte(f, np.full(len(y), 3.0), tmp_path / "k.svg", "Test", isolinien=True)
    fast_leer = np.full(len(y), np.nan)
    fast_leer[[0, 40, 90]] = 1, 5, 9
    zeichne_karte(f, fast_leer, tmp_path / "k.svg", "Test", isolinien=True)


def test_zielbereich(tmp_path):
    pytest.importorskip("matplotlib")
    f, werte = Publikumsflaeche(PARKETT), np.linspace(80, 100, 60)
    for ziel, text in (
        ((90, 101), "50 % im Ziel (90 bis 101 dB)"),
        ((-np.inf, 85.5), "28 % im Ziel (bis 85,5 dB)"),
        ((95, np.inf), "25 % im Ziel (ab 95 dB)"),
    ):
        import matplotlib

        with matplotlib.rc_context({"svg.fonttype": "none"}):
            zeichne_karte(f, werte, tmp_path / "z.svg", "Test", ziel=ziel)
        assert text in (tmp_path / "z.svg").read_text(encoding="utf-8")
    for ziel in ((5,), (5, 5), (np.nan, 3)):
        with pytest.raises(ValueError, match="Zielbereich"):
            zeichne_karte(f, werte, tmp_path / "x.svg", "Test", ziel=ziel)


def test_toleranzband_um_mittel_und_median(tmp_path):
    werte = np.array([80.0, 81, 82, 90, np.nan])
    mittel, median = (Toleranzband(unter=3, ueber=3, bezug=b) for b in ("mittel", "median"))
    assert mittel.fuer(werte).ziel == 83.2 and median.fuer(werte).ziel == 81.5  # 83,25 und 81,5
    assert median.fuer(werte).grenzen == (78.5, 84.5)
    # Nach Flaeche: Die vierte Stelle steht fuer so viel wie die uebrigen zusammen und mehr
    gewichte = [1, 1, 1, 4, 9]
    assert median.fuer(werte, gewichte).ziel == 90
    assert mittel.fuer(werte, gewichte).ziel == round(603 / 7, 1)
    assert Toleranzband(85).fuer(werte).ziel == 85
    with pytest.raises(ValueError, match="bezug"):
        Toleranzband(bezug="modus")
    with pytest.raises(ValueError, match="Ziel"):
        Toleranzband()
    p = Projekt(
        "P",
        quellen={"A": Quelle((0, 0, 1))},
        darstellung={"pegel": Darstellung(toleranzband=median)},
    )
    p.speichere(tmp_path / "p.akufora")
    assert lade_projekt(tmp_path / "p.akufora").darstellung["pegel"].toleranzband == median
    fest = Darstellung(toleranzband=Toleranzband(85)).als_json()
    assert "bezug" not in fest["toleranzband"]  # so oeffnen auch aeltere Versionen die Datei


def test_toleranzband(tmp_path):
    matplotlib = pytest.importorskip("matplotlib")
    bildlesen = pytest.importorskip("matplotlib.image").imread
    band = Toleranzband(92, unter=3, ueber=1)
    assert band.grenzen == (89, 93) and Toleranzband(90).grenzen == (88, 92)
    f = Publikumsflaeche(PARKETT)
    # Je 12 Plaetze: genau auf beiden Grenzen, in der Mitte, darunter, darueber
    werte = np.repeat([89.0, 93.0, 91.0, 88.9, 93.1], 12)
    assert flaechenstatistik(werte, band.grenzen).anteil_im_ziel == pytest.approx(0.6)

    def zaehle(farbe):
        bild = bildlesen(tmp_path / "t.png")[:, :, :3]
        soll = [int(farbe[i : i + 2], 16) for i in (1, 3, 5)]
        return np.count_nonzero(np.abs((bild * 255).round() - soll).max(axis=2) <= 1)

    # Ausserhalb bleibt die Farbskala
    zeichne_karte(f, werte, tmp_path / "t.png", "T", toleranzband=band)
    eine = zaehle("#0aac23") / 3
    assert eine > 10_000 and zaehle("#257de0") == 0
    # Drei Farben: 36 zu 12 zu 12 Plaetze, dazu kleine Flaechen in der Legende
    eigene = replace(band, farbe="#00AA00", farbe_unter="#0000ff", farbe_ueber="#ff0000")
    zeichne_karte(f, werte, tmp_path / "t.png", "T", toleranzband=eigene)
    assert zaehle("#00aa00") / 3 == pytest.approx(eine, rel=0.05)
    assert zaehle("#0000ff") == pytest.approx(eine, rel=0.2)
    assert zaehle("#ff0000") == pytest.approx(eine, rel=0.2)
    # Skala endet bei 90: Von ihr bleibt nichts sichtbar, auch kein Pfeil in ihrer Farbe
    zeichne_karte(f, werte, tmp_path / "t.png", "T", toleranzband=eigene, grenzen=[88.95, 90, 92])
    assert zaehle("#cce3fd") == 0 and zaehle("#0e3d7e") == 0

    werte[0], werte[30] = -np.inf, np.nan
    with matplotlib.rc_context({"svg.fonttype": "none"}):
        zeichne_karte(f, werte, tmp_path / "t.svg", "T", toleranzband=eigene, ziel=(80, 100))
    text = (tmp_path / "t.svg").read_text(encoding="utf-8")
    for teil in ("89 bis 93 dB", "unter 89 dB", "über 93 dB", "57 % im Toleranzband"):
        assert teil in text
    # Band ganz ausserhalb der Farbskala
    zeichne_karte(f, werte, tmp_path / "t.svg", "T", toleranzband=Toleranzband(120), stufenlos=True)

    for angaben in ((90, -1, 1), (90, 0, 0), (np.nan,), (90, 1, 1, "rot")):
        with pytest.raises(ValueError):
            Toleranzband(*angaben)


def drei_varianten():
    """Direktschall; "Leiser" 3 dB unter "Leer", "Feiner" mit anderem Raster und Raum."""
    leer = saal()
    leiser = leer.variante("Leiser")
    leiser.quellen = {n: replace(q, verstaerkung_db=-3) for n, q in leer.quellen.items()}
    feiner = leer.variante(
        "Feiner",
        raum=quader(18, 8, 6, Material("Putz", 0.1, 0.2)),
        publikum={"Parkett": Publikumsflaeche(PARKETT, raster_m=0.5)},
    )
    for p in (leer, leiser, feiner):
        p.berechne("Direkt", "direktschall", "Parkett")
    return leer, leiser, feiner


def test_vergleich_mit_gemeinsamer_skala(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from akufora import vergleich

    gemalt = []
    echt = vergleich._male_karte

    def merke(achse, teile, farben, mitte, spanne, *rest):
        ((_, werte),) = teile
        gemalt.append((werte, farben, spanne, farben.farben()))
        return echt(achse, teile, farben, mitte, spanne, *rest)

    monkeypatch.setattr(vergleich, "_male_karte", merke)
    leer, leiser, feiner = drei_varianten()
    leer.zeichne_vergleich("Direkt", [leiser, feiner], tmp_path / "v.png", stufe=2.0)
    assert (tmp_path / "v.png").stat().st_size > 10_000
    assert len(gemalt) == 3
    alle = np.concatenate([g[0] for g in gemalt])
    for werte, farben, spanne, bunt in gemalt:
        np.testing.assert_array_equal(farben.grenzen, gemalt[0][1].grenzen)
        np.testing.assert_array_equal(spanne, gemalt[0][2])  # gleicher Massstab
        np.testing.assert_array_equal(farben.werte, werte)
        assert len(bunt) == len(werte)
    assert gemalt[0][1].grenzen[-1] >= alle.max()
    # Gleicher Wert, gleiche Farbe: Plaetze derselben Stufe in verschiedenen Karten
    stufen = [np.digitize(g[0], g[1].grenzen) for g in gemalt]
    for s in set(stufen[0]) & set(stufen[2]):
        np.testing.assert_allclose(
            np.asarray(gemalt[0][3])[stufen[0] == s][0], np.asarray(gemalt[2][3])[stufen[2] == s][0]
        )


def test_vergleichswerte_und_tabelle(tmp_path):
    leer, leiser, feiner = drei_varianten()
    werte = leer.vergleichswerte("Direkt", [leiser, feiner])
    assert list(werte) == ["Leer", "Leiser", "Feiner"]
    assert list(werte["Leer"]) == ["Pegel"]  # Direktschall hat keinen Nachhall
    assert werte["Leer"]["Pegel"] == pytest.approx(leer.kartenwerte("Direkt").mean())
    assert werte["Leiser"]["Pegel"] == pytest.approx(werte["Leer"]["Pegel"] - 3)

    leer.exportiere_vergleich("Direkt", leiser, tmp_path / "v.csv")
    kopf, erste, zweite = (tmp_path / "v.csv").read_text(encoding="utf-8-sig").splitlines()
    assert kopf.split(";")[0] == '"Variante"' and kopf.endswith('Unterschied zu „Leer“"')
    assert erste.startswith('"Leer";"Summenpegel dB(A)";') and erste.endswith(";0,00")
    assert zweite.startswith('"Leiser";') and zweite.endswith(";-3,00")


def test_vergleich_mit_nachhall_und_schnitt(tmp_path):
    pytest.importorskip("matplotlib")
    leer = saal()
    leer.schnitte = {"Mitte": Schnittebene(von_m=(0, 4), bis_m=(14, 4), raster_m=1.0)}
    laut = leer.variante("Mit Lüftung")
    laut.sprache = Sprachsituation([40.0] * 7)
    angaben = dict(strahlen=1000, radius_m=0.5, dauer_s=0.5)
    for p in (leer, laut):
        p.berechne("Hall", flaeche="Parkett", **angaben)
        p.berechne("Schnitt", "direktschall", schnitt="Mitte")
    werte = leer.vergleichswerte("Hall", laut)
    assert list(werte["Leer"]) == ["Pegel", "T30", "EDT", "C80", "D50", "STI"]
    assert werte["Leer"]["C80"] == pytest.approx(werte["Mit Lüftung"]["C80"])
    leer.zeichne_vergleich("Hall", laut, tmp_path / "s.svg", groesse="sti", spalten=1)
    text = (tmp_path / "s.svg").read_text(encoding="utf-8")
    assert "je Variante mit ihrem Sprachpegel" in text
    leer.zeichne_vergleich("Schnitt", [laut], tmp_path / "q.png", tabelle=False)

    anders = leer.variante("Kurz")
    anders.berechne("Hall", flaeche="Parkett", **{**angaben, "strahlen": 500})
    with pytest.warns(UserWarning, match="anderen Angaben.*strahlen"):
        leer.vergleichswerte("Hall", anders)


def test_vergleich_lehnt_unpassendes_ab(tmp_path):
    leer, leiser, _ = drei_varianten()
    with pytest.raises(ValueError, match="mindestens eine Variante"):
        leer.vergleichswerte("Direkt", [])
    with pytest.raises(ValueError, match="verschiedene Namen"):
        leer.vergleichswerte("Direkt", leer)
    with pytest.raises(ValueError, match="in 'Neu' nicht"):
        leer.vergleichswerte("Direkt", leer.variante("Neu"))
    spiegel = leer.variante("Spiegel")
    spiegel.berechne("Direkt", flaeche="Parkett", strahlen=200, radius_m=0.5, dauer_s=0.1)
    with pytest.raises(ValueError, match="anderem Verfahren"):
        leer.vergleichswerte("Direkt", spiegel)
    leiser.schalte_stumm("M")
    with pytest.raises(ValueError, match="'Leiser' ist veraltet"):
        leer.vergleichswerte("Direkt", leiser)


def test_varianten_in_der_projektdatei(tmp_path):
    projekt = saal()
    projekt.berechne("D", "direktschall", "Parkett")
    leiser = projekt.variante("Leiser")
    leiser.quellen["L"] = replace(leiser.quellen["L"], verstaerkung_db=-6)
    leiser.berechne("D", "direktschall", "Parkett")
    projekt.varianten.append(leiser)
    assert leiser.varianten == [] and projekt.variante("Dritte").varianten == []
    pfad = tmp_path / "p.akufora"
    projekt.speichere(pfad)
    zurueck = lade_projekt(pfad)
    (v,) = zurueck.varianten
    assert (zurueck.name, v.name) == ("Leer", "Leiser")
    assert v.quellen["L"].verstaerkung_db == -6 and zurueck.quellen["L"].verstaerkung_db == 0
    for alt, neu in ((projekt, zurueck), (leiser, v)):
        assert neu.ist_aktuell("D")
        np.testing.assert_allclose(
            neu.ergebnisse["D"].daten.pegel_db, alt.ergebnisse["D"].daten.pegel_db, rtol=1e-6
        )

    # Bei einem Fehler bleibt die vorhandene Datei, wie sie war
    inhalt = pfad.read_bytes()
    leiser.name = "Leer"
    with pytest.raises(ValueError, match="verschiedene Namen"):
        projekt.speichere(pfad)
    leiser.name, leiser.varianten = "Leiser", [saal()]
    with pytest.raises(ValueError, match="keine eigenen"):
        projekt.speichere(pfad)
    assert pfad.read_bytes() == inhalt


def test_vergleich_uebernimmt_isolinien_und_ziel(monkeypatch, tmp_path):
    from akufora import Darstellung, Projekt, vergleich

    a = Projekt("A", quellen={"PA": Quelle((0, 4, 4), 100)})
    a.publikum["Parkett"] = Publikumsflaeche([(4, 0, 0), (12, 0, 0), (12, 8, 0), (4, 8, 0)])
    a.darstellung["pegel"] = Darstellung(isolinien=(85,), ziel_bis=90)
    b = a.variante("B")
    for p in (a, b):
        p.berechne("K", "direktschall", "Parkett")
    gesehen, male = [], vergleich._male_karte
    monkeypatch.setattr(vergleich, "_male_karte", lambda *w: gesehen.append(w[8:10]) or male(*w))
    a.zeichne_vergleich("K", b, tmp_path / "v.png")
    assert gesehen == 2 * [((85.0,), (-np.inf, 90))]
    gesehen.clear()
    a.zeichne_vergleich("K", b, tmp_path / "v.png", isolinien=False, ziel=(80, 95))
    assert gesehen == 2 * [(False, (80, 95))]
