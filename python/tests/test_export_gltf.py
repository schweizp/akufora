# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
import struct

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from raumakustik import (
    Material,
    Projekt,
    Publikumsflaeche,
    Quelle,
    Schnittebene,
    quader,
    speichere_gltf,
    summenpegel,
)
from raumakustik.abstrahlung import ballonkoerper
from raumakustik.export_gltf import dreiecke
from raumakustik.geometrie import Polygon, Raum

pytest.importorskip("matplotlib")
PUTZ, HOLZ = Material("Putz", 0.1), Material("Holz", 0.1)


class Modell:
    """Unabhaengiger Leser fuer .glb, soweit die Tests ihn brauchen."""

    def __init__(self, pfad):
        inhalt = pfad.read_bytes()
        kennung, version, laenge = struct.unpack_from("<4sII", inhalt)
        assert (kennung, version, laenge) == (b"glTF", 2, len(inhalt))
        n, art = struct.unpack_from("<I4s", inhalt, 12)
        assert art == b"JSON" and n % 4 == 0
        self.json = json.loads(inhalt[20 : 20 + n])
        m, art = struct.unpack_from("<I4s", inhalt, 20 + n)
        assert art == b"BIN\0" and 28 + n + m == laenge
        self.daten = inhalt[28 + n :]
        self.objekte = {k["name"]: k for k in self.json["nodes"]}

    def ablage(self, nummer):
        a = self.json["bufferViews"][nummer]
        return self.daten[a["byteOffset"] : a["byteOffset"] + a["byteLength"]]

    def feld(self, nummer):
        a = self.json["accessors"][nummer]
        spalten = {"VEC2": 2, "VEC3": 3}[a["type"]]
        werte = np.frombuffer(self.ablage(a["bufferView"]), "<f4").reshape(-1, spalten)
        assert len(werte) == a["count"]
        return werte

    def teile(self, name):
        return self.json["meshes"][self.objekte[name]["mesh"]]["primitives"]

    def punkte(self, name, teil=0, feld="POSITION"):
        """In Raumkoordinaten: glTF hat y oben, x bleibt, unser y ist -z."""
        x, y, z = self.feld(self.teile(name)[teil]["attributes"][feld]).T
        return np.column_stack([x, -z, y])

    def bild(self, name):
        from PIL import Image

        stoff = self.json["materials"][self.teile(name)[0]["material"]]
        textur = self.json["textures"][stoff["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
        ablage = self.json["images"][textur["source"]]["bufferView"]
        return np.asarray(Image.open(io.BytesIO(self.ablage(ablage))))

    def farbe(self, name, punkt):
        """Farbe der Textur (RGBA) am Raumpunkt, ueber das Dreieck, das ihn enthaelt."""
        ecken = self.punkte(name).reshape(-1, 3, 3)
        uv = self.feld(self.teile(name)[0]["attributes"]["TEXCOORD_0"]).reshape(-1, 3, 2)
        for drei, t in zip(ecken.astype(float), uv, strict=True):
            gewicht = np.linalg.lstsq(
                np.vstack([drei.T, np.ones(3)]), np.append(punkt, 1), rcond=None
            )[0]
            if (gewicht > -1e-6).all():
                bild = self.bild(name)
                x, y = (gewicht @ t * bild.shape[1::-1]).astype(int)
                return bild[min(y, bild.shape[0] - 1), min(x, bild.shape[1] - 1)]
        raise AssertionError("Punkt liegt neben der Karte")


def flaechen_m2(ecken):
    """Vorzeichenbehaftete Flaechenvektoren je Dreieck."""
    a, b, c = np.moveaxis(ecken.reshape(-1, 3, 3), 1, 0)
    return np.cross(b - a, c - a) / 2


@pytest.mark.parametrize(
    "umriss",
    [
        [(0, 0), (4, 0), (4, 3), (0, 3)],
        [(0, 0), (6, 0), (6, 2), (2, 2), (2, 5), (0, 5)],  # L
        [(0, 0), (2, 0), (4, 0), (4, 3), (2, 0.5), (0, 3)],  # gestreckte Ecke, tiefe Kerbe
        # Treppe aus Loechern, Naht an Naht (aus einem importierten Saal)
        [
            (0, 0),
            (0, 0.531),
            (2.569, 0.531),
            (2.569, 1.642),
            (-1, 1.642),
            (-1, -7.983),
            (-0.03, -7.983),
            (-0.03, 0),
            (-0.2, 0),
            (-0.24, 0),
            (-0.24, 0.28),
            (-0.4, 0.24),
            (-0.44, 0.24),
            (-0.44, 0.56),
            (-0.6, 0.52),
            (-0.64, 0.52),
            (-0.64, 0.84),
            (-0.8, 0.8),
            (-0.84, 0.8),
            (-0.84, 1.12),
            (-0.8, 1.12),
            (-0.8, 0.8),
            (-0.64, 0.84),
            (-0.6, 0.84),
            (-0.6, 0.52),
            (-0.44, 0.56),
            (-0.4, 0.56),
            (-0.4, 0.24),
            (-0.24, 0.28),
            (-0.2, 0.28),
            (-0.2, 0),
            (-0.03, 0),
        ],
        # Zwei Loecher, deren Naehte in derselben Ecke beginnen
        [
            (0, 0),
            (1, 1),
            (1, 2),
            (2, 2),
            (2, 1),
            (1, 1),
            (0, 0),
            (4, 1),
            (4, 2),
            (5, 2),
            (5, 1),
            (4, 1),
            (0, 0),
            (6, 0),
            (6, 6),
            (0, 6),
        ],
        # Quadrat mit Loch, ueber eine Naht verbunden
        [(0, 0), (6, 0), (6, 6), (0, 6), (0, 0), (2, 2), (2, 4), (4, 4), (4, 2), (2, 2)],
    ],
)
def test_dreiecke(umriss):
    drehung = Rotation.from_euler("xyz", [20, 35, 50], degrees=True).as_matrix()
    ecken = np.column_stack([umriss, np.zeros(len(umriss))]) @ drehung.T + [3, -2, 1]
    for folge in (ecken, ecken[::-1]):
        polygon = Polygon(folge, PUTZ)
        teile = flaechen_m2(polygon.ecken_m[dreiecke(polygon)]) @ polygon.normale
        # Alle gleich herum und in der Summe die ganze Flaeche: nichts ueberlappt oder fehlt
        assert (teile > 0).all()
        assert teile.sum() == pytest.approx(polygon.flaeche_m2)


def test_zufaellige_sternpolygone():
    rng = np.random.default_rng(1)
    for n in range(5, 60, 6):
        winkel = np.sort(rng.uniform(0, 2 * np.pi, n))
        radius = rng.uniform(0.3, 5, n)[:, None]
        ecken = np.column_stack([radius * np.column_stack([np.cos(winkel), np.sin(winkel)]),
                                 np.zeros(n)])  # fmt: skip
        polygon = Polygon(ecken, PUTZ)
        teile = flaechen_m2(ecken[dreiecke(polygon)]) @ polygon.normale
        assert (teile > 0).all() and teile.sum() == pytest.approx(polygon.flaeche_m2)


def test_raum(tmp_path):
    raum = quader(8, 6, 3, [PUTZ, PUTZ, PUTZ, PUTZ, HOLZ, PUTZ])
    speichere_gltf(raum, tmp_path / "r.glb", "Größter Saal")
    m = Modell(tmp_path / "r.glb")
    assert m.json["scenes"][0]["name"] == "Größter Saal"
    # Je Material ein Objekt, Umlauf und Normalen zeigen nach innen
    assert set(m.objekte) == {"Putz", "Holz", "Raumkanten"}
    for name, soll in (("Holz", 48), ("Putz", 48 + 2 * 3 * (8 + 6))):
        ecken, normalen = m.punkte(name), m.punkte(name, feld="NORMAL")
        vektoren = flaechen_m2(ecken)
        assert np.linalg.norm(vektoren, axis=1).sum() == pytest.approx(soll)
        assert (np.sum(vektoren * normalen[::3], axis=1) > 0).all()
        nach_innen = np.sum(normalen * (np.array([4, 3, 1.5]) - ecken), axis=1)
        assert (nach_innen > 0).all()
        stoff = m.json["materials"][m.teile(name)[0]["material"]]
        assert stoff["name"] == name and not stoff["doubleSided"]
    assert len(m.punkte("Raumkanten")) == 24
    for a in m.json["accessors"]:
        if a["type"] == "VEC3":
            assert np.all(np.array(a["min"]) <= a["max"])

    speichere_gltf(raum, tmp_path / "r.glb", "T", ohne=["Holz"])
    assert "Holz" not in Modell(tmp_path / "r.glb").objekte


def saal():
    projekt = Projekt("Saal", raum=quader(12, 8, 5, PUTZ))
    projekt.quellen["Links"] = Quelle((1, 2, 3), 90, azimut_grad=30, elevation_grad=-20)
    projekt.quellen["Rechts"] = Quelle((1, 6, 3), 90)
    projekt.punkte_m["Mitte"] = (8, 4, 1.2)
    # L-foermig, gedreht und ansteigend: Raster und Textur muessen trotzdem passen
    projekt.publikum["Rang"] = Publikumsflaeche(
        [(3, 1, 0), (9, 3, 0), (8, 6, 1), (6, 16 / 3, 1), (6.5, 23 / 6, 0.5), (2.5, 2.5, 0.5)],
        raster_m=0.6,
    )
    projekt.publikum["Leer"] = Publikumsflaeche([(9.5, 1, 0), (11, 1, 0), (11, 7, 0)])
    projekt.schnitte["Quer"] = Schnittebene(von_m=(6, 0), bis_m=(6, 8), raster_m=0.5)
    return projekt


@pytest.mark.parametrize("ort", ["Rang", "Quer"])
def test_karte(tmp_path, ort):
    from raumakustik.karte import Einfaerbung

    projekt = saal()
    wo = {"flaeche": ort} if ort == "Rang" else {"schnitt": ort}
    e = projekt.berechne("Direkt", "direktschall", **wo)
    projekt.exportiere_gltf(tmp_path / "k.glb", "Direkt", farbskala="turbo")
    m = Modell(tmp_path / "k.glb")
    flaeche = projekt._ort(e.flaeche, e.schnitt)
    skala = Einfaerbung(
        summenpegel(e.daten.terzpegel_db(), "A"), farbskala="turbo",
        oben_prozent=100 if ort == "Rang" else 98, automatisch=True,
    )  # fmt: skip
    for zelle, farbe in zip(flaeche.zellen_m, np.round(skala.farben() * 255), strict=True):
        mitte = zelle.mean(axis=0)
        abweichung = np.abs(m.farbe(ort, mitte)[:3].astype(int) - farbe).max()
        assert abweichung <= 1
        assert m.farbe(ort, mitte)[3] == 255
    angaben = m.json["scenes"][0]["extras"]
    assert angaben["einheit"] == "dB" and angaben["grenzen"] == skala.grenzen.tolist()
    assert angaben["unterzeile"] == "Direkt: Summenpegel dB(A), 20 Hz bis 10 kHz"
    assert "Legende" in m.objekte and m.json["extensionsUsed"] == ["KHR_materials_unlit"]
    # Ohne Ergebnis nur ein Umriss aus Linien
    assert m.teile("Leer")[0]["mode"] == 1


def test_lautsprecher_und_plaetze(tmp_path):
    projekt = saal()
    projekt.exportiere_gltf(tmp_path / "l.glb", ziellinien=True)
    m = Modell(tmp_path / "l.glb")
    assert "Legende" not in m.objekte
    for name, quelle in projekt.quellen.items():
        knoten = m.objekte[name]
        x, y, z = knoten["translation"]
        np.testing.assert_allclose([x, -z, y], quelle.position_m)
        # Die Pfeilspitze (letztes Netzteil) zeigt gedreht in Abstrahlrichtung
        spitze = m.feld(m.teile(name)[3]["attributes"]["POSITION"])
        spitze = spitze[np.argmax(np.linalg.norm(spitze, axis=1))]
        x, y, z = Rotation.from_quat(knoten["rotation"]).apply(spitze)
        richtung = np.array([x, -z, y]) / np.linalg.norm(spitze)
        np.testing.assert_allclose(richtung, quelle.drehmatrix()[:, 0], atol=1e-6)
    linie = m.punkte("Ziellinie Rechts")
    np.testing.assert_allclose(linie, [(1, 6, 3), (12, 6, 3)], atol=1e-6)
    x, y, z = m.objekte["Mitte"]["translation"]
    np.testing.assert_allclose([x, -z, y], (8, 4, 1.2))

    projekt.solo("Rechts")
    projekt.exportiere_gltf(tmp_path / "l.glb", plaetze=False)
    m = Modell(tmp_path / "l.glb")
    assert "Links" not in m.objekte and "Mitte" not in m.objekte


def test_fehler(tmp_path):
    projekt = saal()
    with pytest.raises(ValueError, match="nur .glb"):
        projekt.exportiere_gltf(tmp_path / "x.gltf")
    with pytest.raises(ValueError, match="Vorhang"):
        projekt.exportiere_gltf(tmp_path / "x.glb", ohne=["Vorhang"])
    projekt.berechne("Direkt", "direktschall", flaeche="Rang")
    projekt.quellen["Links"] = Quelle((2, 2, 3), 90)
    with pytest.raises(ValueError, match="veraltet"):
        projekt.exportiere_gltf(tmp_path / "x.glb", "Direkt")
    projekt.raum = None
    with pytest.raises(ValueError, match="Raum"):
        projekt.exportiere_gltf(tmp_path / "x.glb")
    assert not list(tmp_path.iterdir())


def test_offener_raum_mit_ziellinie(tmp_path):
    platte = Polygon([(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)], PUTZ)
    speichere_gltf(
        Raum([platte]), tmp_path / "o.glb", "T", quellen={"Q": Quelle((2, 1, 2), 90)},
        ziellinien=True,
    )  # fmt: skip
    assert "Ziellinie Q" not in Modell(tmp_path / "o.glb").objekte


def test_schallwege(tmp_path):
    projekt = saal()
    platz = next(iter(projekt.punkte_m))
    wege = projekt.reflexionswege(platz, ordnung=1, anzahl=2)
    projekt.exportiere_gltf(tmp_path / "w.glb", plaetze=[platz], wege=wege)
    modell = Modell(tmp_path / "w.glb")
    objekte = {n: k for n, k in modell.objekte.items() if n.startswith("Weg ")}
    nummern = {w.nummer for w in wege if w.nummer}
    assert len(objekte) == len(nummern) >= 3
    for nr in nummern:
        (name,) = [n for n in objekte if n.startswith(f"Weg {nr}: ")]
        punkte = modell.punkte(name)
        for w in wege:
            if w.nummer == nr:  # an jedem Wegpunkt liegen Ecken der Staebe
                abstand = np.linalg.norm(punkte[:, None] - w.punkte_m, axis=2).min(axis=0)
                assert abstand.max() < 0.03


def test_ballon(tmp_path):
    projekt = saal()
    projekt.exportiere_gltf(tmp_path / "b.glb", ballon_hz=1000)
    modell = Modell(tmp_path / "b.glb")
    namen = [n for n in modell.objekte if n.startswith("Ballon ")]
    assert namen == [f"Ballon {n}" for n in projekt.aktive_quellen()]
    name = namen[0]
    quelle = projekt.quellen[name.removeprefix("Ballon ")]
    k = modell.objekte[name]
    soll = ballonkoerper(quelle, 1000, schritt_grad=5)
    groesse = np.ptp(np.concatenate([f.ecken_m for f in projekt.raum.flaechen]), axis=0).max()
    ecken = soll.vierecke.max(axis=(0, 1)) * 0.1 * groesse
    np.testing.assert_allclose(modell.punkte(name).max(axis=0), ecken, atol=1e-5)
    assert k["rotation"] == modell.objekte[name.removeprefix("Ballon ")]["rotation"]
    normalen = modell.punkte(name, feld="NORMAL")
    np.testing.assert_allclose(np.linalg.norm(normalen, axis=1), 1, atol=1e-5)
