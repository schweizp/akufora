# SPDX-License-Identifier: GPL-3.0-or-later
import warnings
from dataclasses import replace

import numpy as np
import pytest

from akufora import (
    EnergieZeitKurve,
    Hochpass,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    lade_materialien,
    niere,
    quader,
    summenpegel,
    terzpegel,
)
from akufora import report as modul
from akufora.geometrie import Raum
from akufora.projekt import Ergebnis
from akufora.report import NUTZBREITE_PT, umbruch
from akufora.sprache import MODULATIONSFREQUENZEN_HZ, einzahlwerte, sti_aus_modulation

pytest.importorskip("matplotlib")


@pytest.fixture
def seiten(monkeypatch):
    """Alle fertigen Seiten als matplotlib-Bilder."""
    gesammelt = []
    fertige = modul._Seiten.fertige

    def merke(self):
        gesammelt.extend(fertige(self))
        return gesammelt

    monkeypatch.setattr(modul._Seiten, "fertige", merke)
    return gesammelt


def texte(bilder):
    return [t.get_text() for bild in bilder for t in bild.texts]


def exponentiell(nachhallzeit_s, baender=slice(None)):
    zeit = np.arange(4000) * 1e-3
    energie = np.zeros((1, 4000, 28))
    energie[0, :, baender] = 10 ** (-6 * zeit[:, None] / nachhallzeit_s)
    return EnergieZeitKurve(energie, 1e-3, np.array([0.0]), 0.0)


@pytest.fixture
def projekt():
    teppich = next(iter(lade_materialien().values()))
    raum = quader(12, 8, 5, Material("Putz", 0.1))
    boden = min(raum.flaechen, key=lambda f: f.ecken_m[:, 2].max())
    flaechen = [
        type(f)(f.ecken_m, teppich.material(), f.name) if f is boden else f for f in raum.flaechen
    ]
    p = Projekt("Saal $1 & $2", raum=Raum(flaechen), beschreibung="Probe")
    p.quellen["Links"] = Quelle(
        (1, 2, 3), 94, azimut_grad=10, richtcharakteristik=niere, verzoegerung_s=0.0125
    )
    p.quellen["Rechts"] = Quelle((1, 6, 3), 94, filter=[Hochpass(80)], invertiert=True)
    p.punkte_m["Reihe 1"] = (6, 4, 1.2)
    p.punkte_m["Reihe 2"] = (9, 4, 1.2)
    p.publikum["Parkett"] = Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)])
    return p


def test_einzahlwerte_bei_exponentiellem_abklingen():
    w = einzahlwerte(exponentiell(2.0))
    k = 6 * np.log(10) / 2.0
    assert w["T30"][0] == pytest.approx(2.0, rel=1e-3)
    assert w["EDT"][0] == pytest.approx(2.0, rel=1e-3)
    assert w["C80"][0] == pytest.approx(10 * np.log10(np.exp(k * 0.08) - 1), abs=0.03)
    assert w["D50"][0] == pytest.approx(1 - np.exp(-k * 0.05), abs=2e-3)
    # Modulationsuebertragung nach Schroeder
    m = 1 / np.sqrt(1 + (2 * np.pi * np.asarray(MODULATIONSFREQUENZEN_HZ) / k) ** 2)
    soll = sti_aus_modulation(np.tile(m, (7, 1)), np.full(7, 60), np.full(7, -np.inf), False)[0]
    assert w["STI"][0] == pytest.approx(soll, abs=1e-3)


def test_einzahlwerte_nur_mit_allen_terzen():
    assert all(np.isnan(w[0]) for w in einzahlwerte(exponentiell(2.0, slice(17, 18))).values())
    mitten = einzahlwerte(exponentiell(2.0, slice(13, 19)))  # 400 Hz bis 1,25 kHz
    assert mitten["T30"][0] == pytest.approx(2.0, rel=1e-3) and np.isnan(mitten["STI"][0])


def test_umbruch_haelt_die_breite_ein():
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    adresse = "https://example.org/" + "sehr-langer-pfad/" * 12
    text = f"Erste Zeile\nÄußere Wände nach DIN {adresse} und danach noch einige kurze Wörter"
    for fett in (False, True):
        zeilen = umbruch(text, 200, 9, fett)
        assert zeilen[0] == "Erste Zeile"
        assert "".join(zeilen).replace(" ", "") == "".join(text.split())
        schrift = FontProperties(weight="bold" if fett else "normal")
        breiten = [TextPath((0, 0), z, size=9, prop=schrift).get_extents().width for z in zeilen]
        assert max(breiten) <= 200 and max(breiten) > 170
    assert umbruch("", 200, 9) == [""]


def test_achspegel_gegen_direktschall(projekt):
    q = Quelle((0, 0, 0), 94, verstaerkung_db=-3, filter=[Hochpass(1000)], azimut_grad=30)
    vorne = [(np.cos(np.pi / 6), 0.5, 0)]
    soll = summenpegel(terzpegel([q], vorne), "A")[0]
    assert modul._achspegel_dba(q) == pytest.approx(soll, abs=0.05)  # Luft daempft auf 1 m kaum


def test_inhalt(projekt, seiten, tmp_path):
    projekt.berechne("Direkt", "direktschall", flaeche="Parkett")
    projekt.berechne("Plätze", strahlen=300)
    projekt.erstelle_report(tmp_path / "r.pdf", bearbeiter="Team")
    inhalt = (tmp_path / "r.pdf").read_bytes()
    assert inhalt.startswith(b"%PDF") and inhalt.count(b"/Type /Page ") == len(seiten)
    alle = texte(seiten)
    assert alle[0] == "Saal $1 & $2"
    for text in ("480 m³", "12,00 × 8,00 × 5,00 m", "12,50", "10° / 0°", "Polarität gedreht",
                 "Niere (ideal)", "Kugel (ideal)", "Annahmen und Grenzen", "Reihe 2"):  # fmt: skip
        assert text in alle, text
    # Kennwerte in der Tabelle sind die der Rechnung
    kurve = projekt.ergebnisse["Plätze"].daten
    zeile = alle.index("Reihe 1", alle.index("Hörplätze"))
    w = {k: v[0] for k, v in einzahlwerte(kurve).items()}
    pegel = summenpegel(kurve.terzpegel_db(), "A")[0]
    soll = [f"{pegel:.1f}", f"{w['T30']:.2f}", f"{w['EDT']:.2f}", f"{w['C80']:.1f}"]
    soll = [s.replace(".", ",").replace("-", "−") for s in soll]
    assert alle[zeile + 2 : zeile + 6] == soll
    # Material mit Quelle, das andere ohne; Flaechen von 12 x 8 x 5 m
    assert "eigene Angabe, ohne Quelle" in alle and {"96,0", "296,0"} <= set(alle)
    assert alle[-1] == f"Seite {len(seiten)} von {len(seiten)}"
    # Deckblatt, Karte, zwei Diagramme
    assert sum(len(b.axes) for b in seiten) == 4


def test_nichts_ragt_ueber_den_rand(projekt, seiten, tmp_path):
    for i in range(70):
        projekt.punkte_m[f"Platz {i} mit einem recht langen Namen am Rand"] = (6, 4, 1.2)
        projekt.quellen[f"Box {i}"] = Quelle((1, 1, 3), 80, filter=[Hochpass(80)])
    projekt.berechne("Direkt", "direktschall")
    projekt.erstelle_report(tmp_path / "r.pdf", titel="Sehr langer Titel " * 12)
    for bild in seiten:
        bild.canvas.draw()
        breite, hoehe = bild.bbox.width, bild.bbox.height
        orte = [t.get_window_extent() for t in bild.texts] + [a.bbox for a in bild.axes]
        assert min(o.x0 for o in orte) > 0.07 * breite and max(o.x1 for o in orte) < 0.93 * breite
        assert min(o.y0 for o in orte) > 0.02 * hoehe and max(o.y1 for o in orte) < 0.96 * hoehe
        # Zeilen einer Spalte liegen nicht aufeinander
        links = sorted((round(t.get_position()[0], 3), t.get_position()[1]) for t in bild.texts)
        for (x, y), (x2, y2) in zip(links, links[1:], strict=False):
            assert x != x2 or (y2 - y) * hoehe * 72 / bild.dpi > 7
    alle = texte(seiten)
    assert all(alle.count(f"Box {i}") == 1 for i in range(70))
    assert alle.count("EQ und Weichen") > 1  # Kopf auf jeder Seite


def test_gemeinsame_skala_der_flaechen(projekt, tmp_path, monkeypatch):
    projekt.publikum["Rang"] = Publikumsflaeche([(8, 1, 3), (11, 1, 3), (11, 7, 3), (8, 7, 3)])
    projekt.schnitte["Mitte"] = Schnittebene(hoehe_m=1.2, raster_m=1)
    projekt.berechne("Parkett", "direktschall", flaeche="Parkett")
    projekt.berechne("Rang", "direktschall", flaeche="Rang")
    projekt.berechne("Schnitt", "direktschall", schnitt="Mitte")
    aufrufe = {}
    zeichne = Projekt.zeichne_karte

    def merke(self, name, pfad, **angaben):
        aufrufe[name if isinstance(name, str) else tuple(name)] = angaben
        zeichne(self, name, pfad, **angaben)

    def merke_ansicht(self, pfad, **angaben):
        aufrufe["Titelseite"] = angaben
        ansicht(self, pfad, **angaben)

    ansicht = Projekt.zeichne_ansicht
    monkeypatch.setattr(Projekt, "zeichne_karte", merke)
    monkeypatch.setattr(Projekt, "zeichne_ansicht", merke_ansicht)
    projekt.erstelle_report(tmp_path / "r.pdf")
    np.testing.assert_array_equal(aufrufe["Parkett"]["grenzen"], aufrufe["Rang"]["grenzen"])
    assert aufrufe["Parkett"]["titel"].startswith("Parkett, Direktschall dB(A)")
    zusammen = aufrufe["Parkett", "Rang"]  # die gemeinsame Karte beim Vergleich der Flaechen
    np.testing.assert_array_equal(zusammen["grenzen"], aufrufe["Rang"]["grenzen"])
    # Auch Schnittebene und Titelseite zeigen Direktschall
    for name in ("Schnitt", "Titelseite"):
        np.testing.assert_array_equal(aufrufe[name]["grenzen"], aufrufe["Rang"]["grenzen"])
    projekt.erstelle_report(tmp_path / "r.pdf", ansicht={"stufe": 2})
    assert "grenzen" not in aufrufe["Titelseite"]
    projekt.erstelle_report(tmp_path / "r.pdf", karten={"Rang": {"stufe": 1}})
    assert aufrufe["Rang"]["stufe"] == 1 and "grenzen" not in aufrufe["Rang"]


def test_direktschall_und_gesamtpegel_haben_eigene_skalen(projekt, tmp_path, monkeypatch):
    projekt.publikum["Rang"] = Publikumsflaeche([(8, 1, 3), (11, 1, 3), (11, 7, 3), (8, 7, 3)])
    for ort in ("Parkett", "Rang"):
        projekt.berechne(f"{ort} direkt", "direktschall", flaeche=ort)
        direkt = projekt.ergebnisse[f"{ort} direkt"]
        # Bekannte Werte: gesamt 20 dB lauter als der Direktschall
        daten = replace(direkt.daten, pegel_db=direkt.daten.pegel_db + 20)
        projekt.ergebnisse[f"{ort} gesamt"] = replace(direkt, verfahren="reflexionen", daten=daten)
    aufrufe = {}
    monkeypatch.setattr(
        Projekt, "zeichne_karte", lambda self, name, pfad, **a: aufrufe.update({"".join(name): a})
    )
    monkeypatch.setattr(
        Projekt, "zeichne_ansicht", lambda self, pfad, **a: aufrufe.update(Titelseite=a)
    )
    monkeypatch.setattr(Projekt, "zeichne_flaechen", lambda self, *a, **k: None)
    monkeypatch.setattr(modul._Seiten, "zeichne", lambda self, f, *a, **k: f(*a, None, **k))
    projekt.erstelle_report(tmp_path / "r.pdf")
    grenzen = {n: a["grenzen"] for n, a in aufrufe.items()}
    np.testing.assert_array_equal(grenzen["Parkett direkt"], grenzen["Rang direkt"])
    np.testing.assert_array_equal(grenzen["Parkett gesamt"], grenzen["Rang gesamt"])
    np.testing.assert_array_equal(grenzen["Titelseite"], grenzen["Parkett direkt"])
    np.testing.assert_allclose(grenzen["Parkett gesamt"], grenzen["Parkett direkt"] + 20)
    assert "Direktschall dB(A)" in aufrufe["Rang direkt"]["titel"]
    assert aufrufe["Titelseite"]["unterzeile"].startswith("Parkett direkt, Rang direkt: Direkt")
    assert "Summenpegel dB(A)" in aufrufe["Rang gesamt"]["titel"]


def test_auswahl_und_veraltete_ergebnisse(projekt, seiten, tmp_path):
    projekt.berechne("Alt", "direktschall")
    projekt.schalte_stumm("Rechts")
    projekt.berechne("Neu", "direktschall")
    with pytest.warns(UserWarning, match="Veraltet und nicht im Report: Alt"):
        projekt.erstelle_report(tmp_path / "r.pdf")
    alle = texte(seiten)
    assert "Neu" in alle and "Alt" not in alle and "Rechts (stumm)" in alle
    with pytest.raises(ValueError, match="veraltet"):
        projekt.erstelle_report(tmp_path / "r.pdf", ["Alt"])
    with pytest.raises(ValueError, match="gibt es nicht"):
        projekt.erstelle_report(tmp_path / "r.pdf", ["Fehlt"])
    with pytest.raises(ValueError, match="Keine Karte"):
        projekt.erstelle_report(tmp_path / "r.pdf", karten={"Neu": {}})


def test_fehler_laesst_alte_datei_unversehrt(projekt, tmp_path):
    pfad = tmp_path / "r.pdf"
    pfad.write_bytes(b"alt")
    with pytest.raises(FileNotFoundError):
        projekt.erstelle_report(pfad, weitere_bilder={"Fehlt": tmp_path / "fehlt.png"})
    assert pfad.read_bytes() == b"alt"


def test_weitere_bilder(projekt, seiten, tmp_path):
    projekt.zeichne_ansicht(tmp_path / "a.png")
    projekt.erstelle_report(tmp_path / "r.pdf", weitere_bilder={"Von oben": tmp_path / "a.png"})
    assert "Von oben" in texte(seiten)


def test_ohne_raum_und_offener_raum(projekt, seiten, tmp_path):
    ohne = Projekt("Freifeld", quellen=projekt.quellen, punkte_m=projekt.punkte_m)
    ohne.berechne("Direkt", "direktschall")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ohne.erstelle_report(tmp_path / "r.pdf")
    assert "Volumen" not in texte(seiten) and "Materialien" not in texte(seiten)
    offen = projekt.variante("Offen", raum=Raum(projekt.raum.flaechen[:-1]))
    offen.erstelle_report(tmp_path / "r.pdf")
    assert "nicht bestimmbar, das Raummodell ist nicht geschlossen" in texte(seiten)


def test_breiten_passen_auf_die_seite(projekt, tmp_path, monkeypatch):
    tabelle = modul._Seiten.tabelle
    breiten = []

    def merke(self, kopf, zeilen, b, **angaben):
        breiten.append(sum(b))
        tabelle(self, kopf, zeilen, b, **angaben)

    monkeypatch.setattr(modul._Seiten, "tabelle", merke)
    projekt.berechne("Fläche", strahlen=100, flaeche="Parkett", radius_m=0.5)
    projekt.berechne("Plätze", strahlen=100)
    projekt.erstelle_report(tmp_path / "r.pdf")
    assert len(breiten) == 6 and max(breiten) <= NUTZBREITE_PT + 1
    assert isinstance(projekt.ergebnisse["Fläche"], Ergebnis)
