# SPDX-License-Identifier: GPL-3.0-or-later
"""3D-Ansicht in der Projektdatei: was darin steht und was nicht."""

import io
import json
import struct
import zipfile

import numpy as np
import pytest
from PIL import Image

from akufora import webansicht
from akufora.oberflaeche.beispiel import beispielprojekt
from akufora.projekt import lade_projekt


def glb(inhalt: bytes) -> dict:
    assert inhalt[:4] == b"glTF" and struct.unpack("<I", inhalt[8:12])[0] == len(inhalt)
    return json.loads(inhalt[20 : 20 + struct.unpack("<I", inhalt[12:16])[0]])


def grenzen(modell: dict, name: str) -> np.ndarray:
    """Kleinste und groesste Koordinate eines Objekts, y nach oben."""
    netz = next(m for m in modell["meshes"] if m["name"] == name)
    felder = [modell["accessors"][t["attributes"]["POSITION"]] for t in netz["primitives"]]
    return np.array(
        [np.min([f["min"] for f in felder], axis=0), np.max([f["max"] for f in felder], axis=0)]
    )


@pytest.fixture(scope="module")
def projekt():
    p = beispielprojekt()
    for flaeche in ("Parkett", "Rang"):
        p.berechne(f"Direkt: {flaeche}", "direktschall", flaeche=flaeche)
    p.berechne("Nachhall", flaeche="Parkett", strahlen=2000, seed=1)
    p.varianten.append(p.variante("Zwei"))
    p.varianten[0].berechne("Direkt", "direktschall", flaeche="Rang")
    return p


def test_moegliche_karten(projekt):
    karten = webansicht.moegliche_karten(projekt)
    assert [(k.stand, k.groesse) for k in karten] == [
        (0, "pegel"), (0, "pegel"), (0, "t30"), (0, "c80"), (0, "sti"), (1, "pegel"),
    ]  # fmt: skip
    assert karten[0].ergebnisse == ("Direkt: Parkett", "Direkt: Rang")  # eine Karte, eine Skala


def test_veraltete_ergebnisse_fehlen():
    p = beispielprojekt()
    p.berechne("Direkt", "direktschall", flaeche="Rang")
    p.quellen.pop("Links")
    assert webansicht.moegliche_karten(p) == []


def test_ansicht_in_der_kopie(projekt, tmp_path):
    pfad = tmp_path / "kopie.akufora"
    projekt.exportiere(pfad, mit_ergebnissen=False, mit_webansicht=True)
    with zipfile.ZipFile(pfad) as archiv:
        dateien = {n: archiv.read(n) for n in archiv.namelist() if n.startswith("web/")}
        assert "ergebnisse.h5" not in archiv.namelist()
        assert json.loads(archiv.read("projekt.json"))["version"] == 3  # wie ohne Ansicht
    kopf = json.loads(dateien["web/ansicht.json"])
    assert (kopf["format"], kopf["version"]) == ("akufora-ansicht", 1)
    assert [(s["name"], len(s["karten"])) for s in kopf["staende"]] == [
        ("Beispielsaal", 5), ("Zwei", 1),
    ]  # fmt: skip
    genannt = {s["saal"] for s in kopf["staende"]}
    genannt |= {k[f] for s in kopf["staende"] for k in s["karten"] for f in ("modell", "legende")}
    assert {f"web/{n}" for n in genannt} == dateien.keys() - {"web/ansicht.json"}

    saal = glb(dateien["web/saal_0.glb"])
    assert {"Links", "Rechts", "Mitte"} <= {n["name"] for n in saal["nodes"]}
    karte = kopf["staende"][0]["karten"][0]
    modell = glb(dateien[f"web/{karte['modell']}"])
    assert {n["name"] for n in modell["nodes"]} == {"Parkett", "Rang"}
    # Parkett von (7, -6) bis (21, 6) auf dem Boden: Modell in Metern, y nach oben
    np.testing.assert_allclose(grenzen(modell, "Parkett")[:, [0, 2]], [[7, -6], [21, 6]], atol=0.51)
    assert 0 < grenzen(modell, "Parkett")[1, 1] < 0.1
    assert Image.open(io.BytesIO(dateien[f"web/{karte['legende']}"])).height > 300

    zurueck = lade_projekt(pfad)  # Akufora uebergeht die Ansicht und nimmt sie nicht mit
    assert zurueck.name == "Beispielsaal" and zurueck.noch_zu_rechnen()
    zurueck.speichere(pfad)
    with zipfile.ZipFile(pfad) as archiv:
        assert not [n for n in archiv.namelist() if n.startswith("web/")]


def test_report_je_stand(tmp_path):
    p = beispielprojekt()
    p.berechne("Direkt", "direktschall", flaeche="Rang")
    p.varianten = [p.variante("Leer"), p.variante("Zwei")]
    p.varianten[1].berechne("Direkt", "direktschall", flaeche="Rang")
    pfad = tmp_path / "kopie.akufora"
    p.exportiere(pfad, mit_ergebnissen=False, mit_webansicht=True, mit_report=True)
    with zipfile.ZipFile(pfad) as archiv:
        staende = json.loads(archiv.read("web/ansicht.json"))["staende"]
        assert [s.get("report") for s in staende] == ["report_0.pdf", None, "report_2.pdf"]
        for nr in (0, 2):
            assert archiv.read(f"web/report_{nr}.pdf").startswith(b"%PDF-")
    assert webansicht.reporttitel(p, 2) == "Beispielsaal, Zwei"
    p.quellen.pop("Links")  # veraltet
    assert webansicht.mit_report(p) == [2]


def test_auch_ohne_karten_und_ohne_raum(tmp_path):
    p = beispielprojekt()
    assert set(webansicht.erstelle(p, [])) == {"web/saal_0.glb", "web/ansicht.json"}
    p.raum = None
    assert webansicht.erstelle(p, []) == {}
