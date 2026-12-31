# SPDX-License-Identifier: GPL-3.0-or-later
"""Mehrere Publikumsflaechen gemeinsam: Gewichtung nach Quadratmetern, Bilder und Report."""

import io

import numpy as np
import pytest

from akufora import Material, Projekt, Publikumsflaeche, Quelle, quader
from akufora.flaechenvergleich import quantile, terzkurve, verteilungen
from akufora.publikum import flaechenstatistik, haeufigkeit


def rechteck(x, y, breite, tiefe, raster_m=1.0):
    ecken = [(x, y, 0), (x + breite, y, 0), (x + breite, y + tiefe, 0), (x, y + tiefe, 0)]
    return Publikumsflaeche(ecken, raster_m=raster_m)


@pytest.fixture
def projekt():
    p = Projekt(
        "Probe", raum=quader(12, 8, 4, Material("Putz", 0.2)), quellen={"Box": Quelle((1, 4, 3))}
    )
    p.publikum = {"Parkett": rechteck(3, 1, 4, 6, 0.5), "Rang": rechteck(8, 1, 2, 6)}
    p.berechne("P", "direktschall", flaeche="Parkett")
    p.berechne("R", "direktschall", flaeche="Rang")
    return p


def test_quantile_mit_gleichen_gewichten():
    werte = np.array([5.0, 1.0, np.nan, 3.0, 8.0, -np.inf, 2.0])
    soll = np.percentile([5, 1, 3, 8, 2], [10, 50, 90], method="hazen")
    assert quantile(werte, (0.1, 0.5, 0.9)) == pytest.approx(soll)
    assert np.isnan(quantile([np.nan], (0.5,))).all()


def test_statistik_mit_gewichten():
    """Ein Wert mit Gewicht 3 zaehlt wie drei gleiche Werte."""
    s = flaechenstatistik([90, 94], (89, 91), gewichte=[3, 1])
    einzeln = flaechenstatistik([90, 90, 90, 94], (89, 91))
    assert (s.mittel, s.standardabweichung) == pytest.approx((91.0, np.sqrt(3)))
    assert (s.mittel, s.standardabweichung) == pytest.approx(
        (einzeln.mittel, einzeln.standardabweichung)
    )
    assert s.anteil_im_ziel == einzeln.anteil_im_ziel == 0.75
    assert haeufigkeit([90, 94], [89, 92, 95], [3, 1]) == pytest.approx([0, 0.75, 0.25, 0])
    with pytest.raises(ValueError, match="Gewicht"):
        flaechenstatistik([90, 94], gewichte=[1])


def test_raster_aendert_das_gesamtmittel_nicht():
    """24 m² mit 90 dB und 12 m² mit 84 dB geben 88 dB, wie fein das Raster auch ist."""
    rang = rechteck(8, 1, 2, 6)
    for raster_m in (2.0, 1.0, 0.25):
        parkett = rechteck(3, 1, 4, 6, raster_m)
        teile = [
            ("Parkett", parkett, np.full(len(parkett.punkte_m), 90.0)),
            ("Rang", rang, np.full(len(rang.punkte_m), 84.0)),
        ]
        eins, zwei, alle = verteilungen(teile)
        assert (eins.statistik.mittel, zwei.statistik.mittel) == pytest.approx((90, 84))
        assert alle.name == "" and alle.flaeche_m2 == pytest.approx(36)
        assert alle.statistik.mittel == pytest.approx(88)
        assert alle.statistik.standardabweichung == pytest.approx(np.sqrt(8))
    assert len(verteilungen(teile[:1])) == 1


def test_terzkurve():
    werte = np.tile(np.arange(101.0)[:, None], (1, 28))
    werte[:, 0] = np.nan
    median, band = terzkurve(werte)
    assert np.isnan(median[0]) and median[1:] == pytest.approx(50)
    assert band[:, 5] == pytest.approx(quantile(np.arange(101), (0.1, 0.9)))


def test_projekt(projekt):
    eins, zwei, alle = projekt.flaechenverteilungen(["P", "R"])
    assert (eins.name, zwei.name) == ("Parkett", "Rang")
    mittel = [projekt.kartenwerte(n).mean() for n in ("P", "R")]
    assert alle.statistik.mittel == pytest.approx((24 * mittel[0] + 12 * mittel[1]) / 36)
    projekt.berechne("P2", "reflexionen", flaeche="Parkett")
    projekt.punkte_m["A"] = (5, 4, 1.2)
    projekt.berechne("Platz", "direktschall")
    for namen, grund in (
        ([], "mindestens ein"), (["P", "P2"], "je Publikumsfläche"),
        (["P2", "R"], "verschiedenen Verfahren"), (["P", "Platz"], "gilt nicht"),
    ):  # fmt: skip
        with pytest.raises(ValueError, match=grund):
            projekt.flaechenverteilungen(namen)
    projekt.quellen["Box"] = Quelle((2, 4, 3))
    with pytest.raises(ValueError):
        projekt.flaechenverteilungen(["P", "R"])


def test_bilder(projekt):
    pytest.importorskip("matplotlib")
    for namen, fehlt in ((["P", "R"], False), (["R"], True)):
        for art in ("frequenzgang", "verteilung"):
            puffer = io.BytesIO()
            from matplotlib import rc_context

            with rc_context({"svg.fonttype": "none"}):
                projekt.zeichne_flaechen(namen, _als_svg(puffer), art)
            text = puffer.getvalue().decode()
            assert "Rang" in text and "Direktschall" in text
            assert ("; ohne Parkett" in text) == fehlt
            assert ("Alle zusammen" in text) == (art == "verteilung" and not fehlt)
    with pytest.raises(ValueError, match="Nachhall"):
        projekt.zeichne_flaechen(["P"], io.BytesIO(), "nachhallzeit")
    with pytest.raises(ValueError, match="gibt es nicht"):
        projekt.zeichne_flaechen(["P"], io.BytesIO(), "torte")


def _als_svg(puffer):
    """savefig erkennt das Format an der Endung; im Speicher gibt es keine."""
    from matplotlib import rcParams

    rcParams["savefig.format"] = "svg"  # gilt nur im rc_context des Aufrufers
    return puffer


def test_report(projekt, monkeypatch, tmp_path):
    pytest.importorskip("matplotlib")
    from akufora import report

    def texte(namen=None):
        seiten = []
        fertige = report._Seiten.fertige
        with monkeypatch.context() as m:
            m.setattr(report._Seiten, "fertige", lambda s: seiten.extend(fertige(s)) or seiten)
            report.erstelle_report(projekt, tmp_path / "r.pdf", namen)
        return [t.get_text() for bild in seiten for t in bild.texts]

    beide = texte()
    assert "Publikumsflächen im Vergleich" in beide and "Alle zusammen" in beide
    alle = projekt.flaechenverteilungen(["P", "R"])[-1].statistik
    soll = f"{alle.mittel:.1f} ± {alle.standardabweichung:.1f}".replace(".", ",")
    assert soll in beide
    assert "Publikumsflächen im Vergleich" not in texte(["P"])


def test_karte_mehrerer_flaechen(monkeypatch, tmp_path):
    from akufora import karte

    p = Projekt("Probe")
    p.quellen["Box"] = Quelle((0, 2, 2))
    ecken = np.array([(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)], dtype=float)
    p.publikum["Parkett"] = Publikumsflaeche(ecken + (2, 0, 0), raster_m=0.5)
    p.publikum["Rang"] = Publikumsflaeche((ecken + (4, 0, 3)) * (1, 0.5, 1), raster_m=1.0)
    p.publikum["Foyer"] = Publikumsflaeche(ecken + (20, 0, 0), raster_m=1.0)
    for name in ("Parkett", "Rang"):
        p.berechne(name, "direktschall", flaeche=name)
    gemalt, echt = [], karte._male_karte

    def male(achse, teile, *rest):
        text, fertig = echt(achse, teile, *rest)
        gemalt.append((achse, teile, text))
        return text, fertig

    monkeypatch.setattr(karte, "_male_karte", male)
    p.zeichne_karte(["Rang", "Parkett"], tmp_path / "k.png")
    achse, teile, text = gemalt[0]
    werte = [p.kartenwerte(n) for n in ("Rang", "Parkett")]
    assert [len(w) for _, w in teile] == [len(w) for w in werte]
    soll = (8 * werte[0].mean() + 16 * werte[1].mean()) / 24
    assert text.startswith(f"Mittel {soll:.1f}".replace(".", ","))
    titel = {t.get_text() for t in achse.texts}
    assert any(t.startswith("Rang, Parkett: Direktschall, Summenpegel") for t in titel)
    assert any(t.endswith("; ohne Foyer") for t in titel)
    # Der Rang liegt hoeher und verdeckt, was darunter ist
    ebenen = {len(c.get_array()): c.zorder for c in achse.collections if c.get_array() is not None}
    assert ebenen[len(werte[0])] > ebenen[len(werte[1])]
    p.zeichne_karte(["Rang"], tmp_path / "k.png")
    p.zeichne_karte("Rang", tmp_path / "k.png")
    assert gemalt[1][2] == gemalt[2][2]
    with pytest.raises(ValueError, match="einzelnen Ergebnis"):
        p.zeichne_karte(["Rang", "Parkett"], tmp_path / "k.png", werte=werte[0])
    with pytest.raises(ValueError, match="genau eine Schnittebene"):
        karte.zeichne_karten([], tmp_path / "k.png", "leer")
