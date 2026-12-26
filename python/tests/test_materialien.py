# SPDX-License-Identifier: GPL-3.0-or-later
import json
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from akufora import Eintrag, lade_materialien, lade_materialien_csv, nachhallzeit_sabine, quader
from akufora.baender import TERZ_MITTENFREQUENZEN, exakte_mittenfrequenzen
from akufora.materialien import KATEGORIE_PUBLIKUM, Materialdatenbank, aus_oktaven

HERSTELLERDATEN = Path(__file__).parents[2] / "daten/hersteller/materialien.json"


def eintrag(kennung="a", **angaben):
    angaben = {"name": "Putz", "kategorie": "Test", "herkunft": "Messung", **angaben}
    angaben.setdefault("absorptionsgrad", {125.0: 0.1, 250.0: 0.2, 1000.0: 0.6})
    return Eintrag(kennung, **angaben)


def test_umrechnung_auf_terzen():
    alpha = eintrag().material().absorptionsgrad
    werte = dict(zip(TERZ_MITTENFREQUENZEN, alpha, strict=True))
    # Messwerte bleiben, dazwischen linear ueber log(f), ausserhalb Randwert
    for f, soll in ((125, 0.1), (250, 0.2), (1000, 0.6), (20, 0.1), (10000, 0.6), (500, 0.4)):
        assert werte[f] == pytest.approx(soll)
    # Jeder Oktavwert gilt fuer seine drei Terzen, 500 Hz fehlt und liegt dazwischen
    assert alpha[7:19] == pytest.approx([0.1] * 3 + [0.2] * 3 + [0.4] * 3 + [0.6] * 3)
    # Mit einem Terzwert dazwischen linear ueber log(f)
    e = eintrag(absorptionsgrad={125.0: 0.1, 250.0: 0.2, 400.0: 0.2})
    assert e.material().absorptionsgrad[9] == pytest.approx(0.1 + 0.1 / 3)
    assert not e.aus_oktaven and not aus_oktaven(e.material())
    # Terzwerte kommen unveraendert zurueck, Werte ueber 1 begrenzt
    terzen = np.linspace(0.1, 1.2, 28)
    e = eintrag(absorptionsgrad=dict(zip(TERZ_MITTENFREQUENZEN, terzen, strict=True)))
    np.testing.assert_allclose(e.material().absorptionsgrad, np.minimum(terzen, 1), atol=1e-12)
    assert e.bereich_hz == (20, 10000)


def test_vermerk_aus_oktaven():
    m = eintrag().material()
    assert eintrag().aus_oktaven and aus_oktaven(m)
    # Aeltere Projekte rechnen noch mit Zwischenwerten, kalibrierte Werte sind andere
    assert not aus_oktaven(replace(m, absorptionsgrad=np.linspace(0.1, 0.6, 28)))
    assert not aus_oktaven(replace(m, eintrag=None))


def test_streugrad():
    assert eintrag().material().streugrad == 0.05
    assert eintrag().material(streugrad=0.3).streugrad == 0.3
    publikum = eintrag(kategorie=KATEGORIE_PUBLIKUM).material().streugrad
    assert (publikum[8], publikum[17], publikum[-1]) == pytest.approx((0.3, 0.6, 0.7))
    gemessen = eintrag(kategorie=KATEGORIE_PUBLIKUM, streugrad={1000.0: 0.2}).material()
    np.testing.assert_allclose(gemessen.streugrad, 0.2)


def test_pflichtangaben():
    for angaben in (
        {"herkunft": " "},
        {"name": ""},
        {"absorptionsgrad": {}},
        {"absorptionsgrad": {130.0: 0.1}},
        {"absorptionsgrad": {125.0: 2.1}},
        {"absorptionsgrad": {125.0: float("nan")}},
        {"streugrad": {125.0: 1.1}},
        {"importdatum": "24.12.2026"},
    ):
        with pytest.raises(ValueError):
            eintrag(**angaben)
    with pytest.raises(ValueError, match="mehrfach"):
        Materialdatenbank([eintrag(), eintrag()])


IMPORT = {
    "hersteller": "Musterfirma",
    "originaldatei": "platte.pdf",
    "version": "2.1",
    "importdatum": "2026-12-24",
}


def test_speichern_und_laden(tmp_path):
    daten = Materialdatenbank(
        [
            eintrag(bemerkung="größer", streugrad={31.5: 0.1}),
            eintrag("b", kategorie="Holz", **IMPORT),
        ]
    )
    daten.speichere(tmp_path / "m.json")
    zurueck = lade_materialien(tmp_path / "m.json")
    assert list(zurueck.values()) == list(daten.values())
    assert [e.kennung for e in zurueck.suche("GRÖSSER putz")] == ["a"]
    assert [e.kennung for e in zurueck.suche(kategorie="Holz")] == ["b"]
    assert [e.kennung for e in zurueck.suche("musterfirma")] == ["b"]
    assert len(zurueck | Materialdatenbank([eintrag("c")])) == 3

    inhalt = json.loads((tmp_path / "m.json").read_text(encoding="utf-8"))
    (tmp_path / "neu.json").write_text(json.dumps({**inhalt, "version": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="neuer"):
        lade_materialien(tmp_path / "neu.json")
    (tmp_path / "fremd.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="keine Materialdatenbank"):
        lade_materialien(tmp_path / "fremd.json")


def test_csv(tmp_path):
    pfad = tmp_path / "eigene.csv"
    pfad.write_text(
        "Kennung;Name;Kategorie;Herkunft;Hersteller;Version;125;1000;s1000\n"
        "v1;Molton;Vorhang;Datenblatt;Musterfirma;2.1;0,1;0,75;0,2\n"
        "v2;Samt;Vorhang;eigene;;;;0,5;\n;;;;;;;;\n",
        encoding="utf-8-sig",
    )
    daten = lade_materialien_csv(pfad)
    assert daten["v1"].absorptionsgrad == {125: 0.1, 1000: 0.75}
    assert daten["v1"].streugrad == {1000: 0.2}
    v1 = daten["v1"]
    assert (v1.hersteller, v1.version, v1.originaldatei) == ("Musterfirma", "2.1", "eigene.csv")
    assert v1.importdatum == date.today().isoformat()
    assert daten["v2"].absorptionsgrad == {1000: 0.5} and len(daten) == 2
    pfad.write_text("kennung,name,kategorie,herkunft,125\nv1,Molton,Vorhang,,0.1\n", "utf-8")
    with pytest.raises(ValueError, match="herkunft fehlt"):
        lade_materialien_csv(pfad)
    pfad.write_text("kennung,name,kategorie,herkunft,125\nv1,Molton,Vorhang,x,viel\n", "utf-8")
    with pytest.raises(ValueError, match="Zeile 2"):
        lade_materialien_csv(pfad)


def test_mitgelieferte_datenbank():
    daten = lade_materialien()
    assert len(daten) > 400
    # Stichproben gegen die Quellen
    putz = daten["ptb-280"].absorptionsgrad
    assert putz == {125: 0.013, 250: 0.015, 500: 0.02, 1000: 0.03, 2000: 0.04, 4000: 0.05}
    assert daten["vorlaender-chairs_heavy_upholstered"].absorptionsgrad[1000] == 0.84
    # Projektregel: keine Produkte, keine Daten aus kommerzieller Software
    verboten = re.compile(r"catt|odeon|ramsete|gmbh|sonex|sillan|rpg|®", re.IGNORECASE)
    for e in daten.values():
        assert not verboten.search(f"{e.name} {e.bemerkung} {e.herkunft}"), e.kennung
        assert not e.hersteller, e.kennung
        material = e.material()
        assert np.shape(material.absorptionsgrad) == exakte_mittenfrequenzen().shape


@pytest.mark.skipif(not HERSTELLERDATEN.exists(), reason="Herstellerdaten fehlen")
def test_herstellerdaten():
    daten = lade_materialien(HERSTELLERDATEN)
    # Stichprobe gegen die Tabelle der PTB
    platte = daten["ptb-1080"]
    assert (platte.name, platte.hersteller) == ("Herakustik G", "Deutsche Heraklith GmbH")
    werte = {125: 0.67, 250: 0.85, 500: 0.6, 1000: 0.67, 2000: 0.72, 4000: 0.83}
    assert platte.absorptionsgrad == werte
    for e in daten.values():
        assert e.hersteller and e.originaldatei and e.version and e.importdatum, e.kennung
        assert not re.search(r"catt|odeon|ramsete", e.herkunft, re.IGNORECASE), e.kennung
        assert np.max(e.material().absorptionsgrad) <= 1
    # Keine Kennung kommt auch in der mitgelieferten Datenbank vor
    assert len(daten | lade_materialien()) == len(daten) + len(lade_materialien())


def test_im_raum():
    # Ueberall derselbe Putz: Nachhallzeit nach Sabine von Hand
    putz = lade_materialien()["ptb-280"].material()
    raum = quader(10, 8, 5, putz)
    flaeche = sum(f.flaeche_m2 for f in raum.flaechen)
    alpha = np.asarray(putz.absorptionsgrad)
    assert flaeche == pytest.approx(340)
    ist = nachhallzeit_sabine(raum.volumen_m3, [flaeche], [alpha[17]])
    assert ist == pytest.approx(55.3 / 343.2 * 400 / (340 * 0.03), rel=0.01)


@pytest.mark.parametrize(
    ("deutsch", "gesucht"),
    [("Parkett", "parquet"), ("beton glatt", None), ("Betonboden", "concrete"),
     ("Vorhänge", "curtain"), ("Sperrholz", "plywood"), ("Holz Bühne", "stage floor")],
)  # fmt: skip
def test_deutsche_suche_findet_englische_namen(deutsch, gesucht):
    namen = [e.name.casefold() for e in lade_materialien().suche(deutsch)]
    assert any(gesucht in n for n in namen) if gesucht else not namen
