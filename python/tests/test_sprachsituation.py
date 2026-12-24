# SPDX-License-Identifier: GPL-3.0-or-later
import csv

import numpy as np
import pytest

from raumakustik import (
    EnergieZeitKurve,
    Glocke,
    Luft,
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Sprachsituation,
    lade_projekt,
    nr_kurve,
    quader,
    sprachpegel_terz_db,
    textsprache,
)
from raumakustik.direktschall import P_BEZUG_PA
from raumakustik.groessen import beschrifte_sti
from raumakustik.sprache import SPRACHSPEKTRUM_DB, sprachpegel_dba, sti, sti_am_platz

LAUTSPRECHER = Quelle((0, 0, 0), 90)


def im_freifeld(quelle, pegelabfall_db=(0.0,)):
    """Nur Direktschall: je Platz ein Impuls, um pegelabfall_db leiser als in 1 m."""
    terzen = np.broadcast_to(quelle.pegel_1m_db, 28) + quelle.verstaerkung_db
    energie = np.zeros((len(pegelabfall_db), 100, 28))
    energie[:, 0] = P_BEZUG_PA**2 * 10 ** (np.subtract.outer(terzen, pegelabfall_db).T / 10)
    return EnergieZeitKurve(energie, 1e-3, np.zeros(len(energie)), 0.0)


def test_nr_kurve():
    # Stoergeraeusch im AIJ-Beispiel zu IEC 60268-16 (test_sprache) ist NR 30, auf ganze dB gerundet
    np.testing.assert_allclose(nr_kurve(30), [48, 40, 34, 30, 27, 25, 23], atol=0.5)
    assert nr_kurve(0) == (22, 12, 4.8, 0, -3.5, -6.1, -8)
    # A-Pegel von Hand: Oktavpegel mit A-Bewertung der Oktavmitten summiert
    a = np.array([-16.1, -8.6, -3.2, 0, 1.2, 1.0, -1.1])
    soll = 10 * np.log10(np.sum(10 ** ((np.array(nr_kurve(30)) + a) / 10)))
    assert Sprachsituation(nr_kurve(30)).stoerpegel_dba() == pytest.approx(soll, abs=0.2)


def test_sprachpegel_im_freifeld():
    """Unabhaengig von Pegel und Gain der Box kommt der verlangte Pegel in 1 m heraus."""
    situation = Sprachsituation(sprachpegel_1m_dba=70)
    for quelle in (LAUTSPRECHER, Quelle((0, 0, 0), 103, verstaerkung_db=-8)):
        pegel = sprachpegel_dba(im_freifeld(quelle, (0, 20)), situation, [quelle])
        np.testing.assert_allclose(pegel, [70, 50], atol=1e-9)
    # Bezug ist die lauteste Quelle; die Verhaeltnisse der Boxen bleiben
    leise = Quelle((0, 0, 0), 84)
    pegel = sprachpegel_dba(im_freifeld(leise), situation, [LAUTSPRECHER, leise])
    assert pegel[0] == pytest.approx(64)
    # Quelle mit eigenem Sprachspektrum, ohne Angabe wie gerechnet
    sprecher = Quelle((0, 0, 0), sprachpegel_terz_db(60))
    assert sprachpegel_dba(im_freifeld(sprecher), Sprachsituation(), [sprecher])[0] == (
        pytest.approx(60, abs=0.1)
    )


@pytest.mark.parametrize(("abstand_db", "soll"), [(15, 1), (0, 0.5), (-7.5, 0.25)])
def test_sti_nur_mit_stoergeraeusch(abstand_db, soll):
    """Ohne Hall: STI = (Stoerabstand + 15) / 30; Verdeckung und Hoerschwelle senken ihn leicht."""
    stoerung = 65 + SPRACHSPEKTRUM_DB - abstand_db
    situation = Sprachsituation(stoerung, 65)
    kurve = im_freifeld(LAUTSPRECHER)
    ist = sti_am_platz(kurve, situation, [LAUTSPRECHER])[0]
    assert soll - 0.06 < ist <= soll + 0.005
    # Dasselbe wie eine Rechnung, deren Quelle schon das Sprachspektrum hat
    sprecher = Quelle((0, 0, 0), sprachpegel_terz_db(65))
    direkt = sti(im_freifeld(sprecher), stoerung)[0][0]
    assert ist == pytest.approx(direkt, abs=0.005)


def test_filter_zaehlt_zum_pegel_in_1_m():
    lauter = Quelle((0, 0, 0), 90, filter=[Glocke(500, 12, 0.3)])
    situation = Sprachsituation(sprachpegel_1m_dba=70)
    unterschied = situation.anhebung_db([lauter]) - situation.anhebung_db([LAUTSPRECHER])
    np.testing.assert_allclose(unterschied[8:], unterschied[8])  # nur der Pegel, kein Entzerren
    assert -12 < unterschied[8] < -6


def test_ungueltige_angaben():
    with pytest.raises(ValueError, match="7 Oktavwerte"):
        Sprachsituation([40, 30])
    with pytest.raises(ValueError, match="7 Oktavwerte"):
        Sprachsituation([40] * 6 + [np.nan])
    with pytest.raises(ValueError, match="muss eine Zahl"):
        Sprachsituation(sprachpegel_1m_dba=np.inf)
    with pytest.raises(ValueError, match="mindestens eine aktive"):
        sti_am_platz(im_freifeld(LAUTSPRECHER), Sprachsituation(sprachpegel_1m_dba=60))


def test_beschriftung():
    ruhig, laut = Sprachsituation(), Sprachsituation(nr_kurve(40), 70)
    assert beschrifte_sti(ruhig) == "STI ohne Störgeräusch"
    assert beschrifte_sti(laut) == (
        f"STI, Sprache 70 dB(A) in 1 m, Störgeräusch {laut.stoerpegel_dba():.0f} dB(A)"
    )
    with textsprache("en"):
        assert beschrifte_sti(Sprachsituation(sprachpegel_1m_dba=70)) == (
            "STI, speech 70 dB(A) at 1 m, without background noise"
        )


@pytest.fixture(scope="module")
def saal():
    p = Projekt("Saal", raum=quader(15, 11, 8, Material("Putz", 0.3, 0.5)), luft=Luft())
    p.quellen["Links"] = Quelle((2, 3, 4), 95)
    p.quellen["Rechts"] = Quelle((2, 8, 4), 95, verstaerkung_db=-6)
    p.punkte_m.update({"Vorne": (5, 5, 1.5), "Hinten": (13, 6, 1.5)})
    p.publikum["Parkett"] = Publikumsflaeche(
        [(4, 2, 0), (13, 2, 0), (13, 9, 0), (4, 9, 0)], raster_m=2
    )
    p.berechne("Plätze", strahlen=3000, radius_m=0.9, seed=1)
    p.berechne("Hall", flaeche="Parkett", strahlen=3000, radius_m=0.9, seed=1)
    p.berechne("Direkt", "direktschall", flaeche="Parkett")
    return p


def test_projekt(saal, tmp_path):
    p = saal.variante("Kopie")
    p.ergebnisse.update(saal.ergebnisse)
    ohne, summe = p.kartenwerte("Hall", "sti"), p.pruefsumme()
    p.speichere(tmp_path / "ohne.raumakustik")
    assert lade_projekt(tmp_path / "ohne.raumakustik").sprache == Sprachsituation()

    p.sprache = Sprachsituation(nr_kurve(45))
    p.stelle_sprachpegel_ein("Plätze", 62, platz="Hinten")
    assert p.kartenwerte("Plätze", "sprachpegel")[1] == pytest.approx(62)
    assert p.sprache.stoerpegel_db == nr_kurve(45)
    p.stelle_sprachpegel_ein("Hall", 60)
    pegel = p.kartenwerte("Hall", "sprachpegel")
    assert 10 * np.log10(np.mean(10 ** (pegel / 10))) == pytest.approx(60)
    gestoert = p.kartenwerte("Hall", "sti")
    assert (gestoert < ohne - 0.02).all()
    assert p.pruefsumme() == summe and p.ist_aktuell("Hall")  # nur Auswertung

    p.speichere(tmp_path / "mit.raumakustik")
    gelesen = lade_projekt(tmp_path / "mit.raumakustik")
    assert gelesen.sprache == p.sprache == p.variante("B").sprache
    np.testing.assert_allclose(gelesen.kartenwerte("Hall", "sti"), gestoert, atol=1e-5)

    p.exportiere_csv("Plätze", tmp_path / "u.csv")
    text = (tmp_path / "u.csv").read_text(encoding="utf-8-sig")
    kopf, erste, _ = csv.reader(text.splitlines(), delimiter=";")
    assert kopf[-1] == beschrifte_sti(p.sprache)
    soll = p.kartenwerte("Plätze", "sti")[0]
    assert float(erste[-1].replace(",", ".")) == pytest.approx(soll, abs=6e-4)

    with pytest.raises(ValueError, match="Energie|energie"):
        p.stelle_sprachpegel_ein("Direkt", 60)
    with pytest.raises(ValueError, match="gilt fuer alle Oktaven"):
        p.kartenwerte("Hall", "sprachpegel", 1000)


def test_report_nennt_die_bedingungen(saal, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from raumakustik import report

    texte = []
    fertige = report._Seiten.fertige

    def merke(self):
        bilder = fertige(self)
        texte.extend(t.get_text() for b in bilder for t in b.texts)
        return bilder

    monkeypatch.setattr(report._Seiten, "fertige", merke)
    p = saal.variante("Laut", sprache=Sprachsituation(nr_kurve(40), 70))
    p.ergebnisse["Plätze"] = saal.ergebnisse["Plätze"]
    p.erstelle_report(tmp_path / "r.pdf")
    zusammen = " ".join(texte)
    assert beschrifte_sti(p.sprache) in zusammen and "ohne Störgeräusch" not in zusammen


def test_karte_nennt_zwei_stellen(saal, tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from raumakustik import projekt

    gemerkt = []
    for name in ("zeichne_karte", "zeichne_differenz"):
        monkeypatch.setattr(projekt, name, lambda *a, **k: gemerkt.append((a[-1], k["stellen"])))
    andere = saal.variante("B", sprache=Sprachsituation(nr_kurve(50), 65))
    andere.ergebnisse.update(saal.ergebnisse)
    andere.zeichne_karte("Hall", tmp_path / "a.png", groesse="sti")
    andere.zeichne_differenz("Hall", saal, tmp_path / "b.png", groesse="sti")
    assert gemerkt == [
        (f"Parkett: Hall, {beschrifte_sti(andere.sprache)}", 2),
        ("Parkett: Hall, STI, „B“ minus „Saal“", 2),  # verschiedene Bedingungen
    ]
    monkeypatch.undo()
    andere.zeichne_differenz("Hall", saal, tmp_path / "b.png", groesse="sti")
    assert (tmp_path / "b.png").stat().st_size > 10_000
