# SPDX-License-Identifier: GPL-3.0-or-later
import ast
import re
import string
from pathlib import Path

import numpy as np
import pytest

import akufora
from akufora import (
    Glocke,
    Hochpass,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    Tiefpass,
    Toleranzband,
    niere,
    quader,
    report,
    texte,
    textsprache,
)
from akufora.groessen import GROESSEN
from akufora.projekt import _DIAGRAMME, _FLAECHENBILDER, _KURZNAMEN
from akufora.texte import ENGLISCH, uebersetze, zahlentext

UMSCHLIESSEND = ("uebersetze", "_t")


def platzhalter(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def texte_im_code():
    """Alle festen Texte, die im Paket durch `uebersetze` gehen."""
    for datei in Path(akufora.__file__).parent.glob("*.py"):
        for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
            if isinstance(knoten, ast.Call) and getattr(knoten.func, "id", "") in UMSCHLIESSEND:
                if isinstance(knoten.args[0], ast.Constant):
                    yield knoten.args[0].value


def test_jeder_text_ist_uebersetzt():
    fest = set(texte_im_code())
    veraenderlich = [
        *_DIAGRAMME.values(),
        *_FLAECHENBILDER.values(),
        *_KURZNAMEN.values(),
        *(g.name for g in GROESSEN.values()),
        *report._VERFAHREN.values(),
        *(text for text, _ in report._ANGABEN.values()),
        *(text for liste in report._GRENZEN.values() for text in liste),
        *report._ALLGEMEIN,
        *("Pegel dB(A)", "Pegel unbewertet"),
        *("Direktschall", "1. Ordnung", "2. Ordnung", "ab 3. Ordnung"),
        *("Kugel (ideal)", "Niere (ideal)", "eigene Richtcharakteristik"),
    ]
    assert len(fest) > 80
    assert fest | set(veraenderlich) == set(ENGLISCH)  # keiner fehlt, keiner ist ueberfluessig
    for deutsch, englisch in ENGLISCH.items():
        assert platzhalter(deutsch) == platzhalter(englisch), deutsch
        assert not re.search("[äöüÄÖÜß„]", englisch), englisch


def test_zahlen_und_umschalten():
    assert (zahlentext("-1.5"), zahlentext("20,000")) == ("−1,5", "20.000")
    assert zahlentext("Platz 0 (22.5; -1.5 m)") == "Platz 0 (22,5; −1,5 m)"
    with textsprache("en"):
        assert (zahlentext("-1.5"), zahlentext("20,000")) == ("−1.5", "20,000")
        assert uebersetze("Publikumsfläche {name}", name="A {b}") == "Audience area A {b}"
        with textsprache("de"):
            assert uebersetze("Karten") == "Karten"
        assert uebersetze("Karten") == "Maps"
    with pytest.raises(RuntimeError), textsprache("en"):
        raise RuntimeError
    assert uebersetze("Karten") == "Karten"
    with pytest.raises(ValueError, match="Sprache 'fr'"), textsprache("fr"):
        pass


@pytest.fixture
def projekt():
    p = Projekt("Hall", raum=quader(12, 8, 5, Material("Plaster", 0.1)))
    p.quellen["Left"] = Quelle(
        (1, 2, 3), 94, richtcharakteristik=niere, rollen_grad=5, verzoegerung_s=0.0125,
        filter=[Hochpass(80), Glocke(2500, -1.5)],
    )  # fmt: skip
    p.quellen["Sub"] = Quelle((1, 4, 0.5), 94, filter=[Tiefpass(80)], invertiert=True)
    p.quellen["Off"] = Quelle((1, 6, 3), 94)
    p.schalte_stumm("Off")
    p.punkte_m.update({"Row 1": (6, 4, 1.2), "Row 2": (9, 4, 1.2)})
    p.publikum["Stalls"] = Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)])
    p.schnitte["Oblique"] = Schnittebene(von_m=(0.5, 0), bis_m=(12, 8), raster_m=1)
    return p


@pytest.fixture
def geschrieben(monkeypatch):
    """Alle Texte in allen gespeicherten Bildern und Seiten; fehlende Uebersetzungen brechen ab."""
    pytest.importorskip("matplotlib")
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    from matplotlib.text import Text

    alle = []

    def sammle(bild):
        bild.canvas.draw()
        alle.extend(t.get_text() for t in bild.findobj(Text) if t.get_visible())

    speichere, seite = Figure.savefig, PdfPages.savefig
    monkeypatch.setattr(
        Figure, "savefig", lambda bild, *a, **k: (sammle(bild), speichere(bild, *a, **k))[1]
    )
    monkeypatch.setattr(
        PdfPages, "savefig", lambda pdf, bild, **k: (sammle(bild), seite(pdf, bild, **k))[1]
    )

    class Streng(dict):
        def get(self, text, ersatz=None):
            return self[text]

    monkeypatch.setattr(texte, "ENGLISCH", Streng(ENGLISCH))
    return alle


def pruefe_englisch(alle):
    deutsch = re.compile(
        r"[äöüÄÖÜß„]|\b(und|bis|der|die|das|über|unter|ohne|mit|von|Pegel|Platz|Raum|Terz|Zeit|"
        r"Nachhall\w*|Mittel|Seite|Karte\w*|Fl[aä]che|Quelle\w*|Ergebnis)\b|\d,\d(?!\d\d)"
    )
    assert [t for t in alle if deutsch.search(t)] == []


def test_report_auf_englisch(projekt, geschrieben, tmp_path):
    projekt.berechne("Seats", strahlen=2000)
    projekt.berechne("Direct", "direktschall", flaeche="Stalls")
    projekt.berechne("Section", "direktschall", schnitt="Oblique")
    projekt.berechne("Early", "reflexionen", flaeche="Stalls", ordnung=1)
    projekt.berechne("Audience", strahlen=2000, flaeche="Stalls", radius_m=0.5)
    projekt.berechne("Bass", "wellen", f_max_hz=50, dauer_s=0.2)
    karten = {"Direct": {"ziel": (80, 90), "toleranzband": Toleranzband(85, 0.5, 0.5)}}
    projekt.erstelle_report(tmp_path / "r.pdf", karten=karten, sprache="en")
    pruefe_englisch(geschrieben)
    for text in ("Loudspeakers", "Off (muted)", "Assumptions and limitations", "480 m³", "12.50",
                 "Frequency response: Seats"):  # fmt: skip
        assert text in geschrieben, text
    assert any(t.startswith("Overall level dB(A), 20 Hz to 10 kHz. T30") for t in geschrieben)
    assert any("2,000" in t for t in geschrieben)  # Strahlen mit englischem Tausenderzeichen
    assert "Lautsprecher" == uebersetze("Lautsprecher")  # danach wieder deutsch


def nach_oben(richtung, frequenz_hz):
    return np.repeat(0.5 * (1 + richtung[:, 2:]), len(frequenz_hz), axis=1).astype(complex)


def test_diagramme_und_ansicht_auf_englisch(projekt, geschrieben, tmp_path):
    projekt.berechne("Seats", strahlen=2000)
    andere = projekt.variante("Other")
    for p in (projekt, andere):
        p.berechne("Direct", "direktschall", flaeche="Stalls")
    ziel = tmp_path / "x.png"
    with textsprache("en"):
        projekt.zeichne_reflektogramm("Row 1", ziel, band_hz=1000, bis_ms=20)
        projekt.zeichne_reflektogramm("Row 1", ziel)
        for art in ("nachhallzeit", "energie_zeit_kurve", "frequenzgang"):
            projekt.zeichne_diagramm("Seats", ziel, art, plaetze="Row 1")
        projekt.zeichne_diagramm("Seats", ziel, "energie_zeit_kurve", plaetze="Row 2",
                                 band_hz=None)  # fmt: skip
        projekt.zeichne_diagramm("Direct", ziel, plaetze=[0, 3])
        projekt.zeichne_differenz("Direct", andere, ziel)
        projekt.zeichne_ansicht(ziel, "Direct", von_platz="Row 2")
        projekt.zeichne_ansicht(ziel, "Direct", ballon_hz=1000)
        for grenzen in ((80, np.inf), (-np.inf, 90)):
            projekt.zeichne_karte("Direct", ziel, ziel=grenzen)
        projekt.zeichne_karte("Direct", ziel, band_hz=1000)
        projekt.zeichne_karte("Direct", ziel, band_hz=(63, 125), histogramm=True)
        projekt.zeichne_ankunftszeit(ziel, "Stalls")
        projekt.zeichne_ankunftszeit(ziel, schnitt="Oblique", quellen="Sub", bezug="Left")
        projekt.solo("Left")
        projekt.berechne("Decay", flaeche="Stalls", strahlen=2000, radius_m=0.5)
        for groesse in ("g", "ts", "sti", "echo_sprache"):
            projekt.zeichne_karte("Decay", ziel, groesse=groesse)
        projekt.zeichne_ansicht(ziel, "Decay", "g", band_hz=1000)
        projekt.zeichne_karte("Decay", ziel, groesse="c80", band_hz=(500, 2000))
        projekt.quellen["Turned"] = Quelle((1, 4, 3), richtcharakteristik=nach_oben)
        projekt.zeichne_ballon("Turned", ziel)
        projekt.zeichne_polar("Turned", ziel)
        projekt.zeichne_richtdiagramm("Turned", ziel)
    pruefe_englisch(geschrieben)
    for text in ("Hall: view from Row 2", "Direct sound", "Time after first arrival in ms",
                 "Stalls, position 3", "Decay curve"):  # fmt: skip
        assert text in geschrieben, text
