# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from raumakustik import Material, ifc_materialien, ifc_raeume, lade_ifc

ifcopenshell = pytest.importorskip("ifcopenshell")

NAMEN = ("Putz", "Beton", "Parkett", "Estrich", "Glas", "Stahl", "IfcDoor", "")
STOFFE = {n: Material(n or "offen", 0.1) for n in NAMEN}
MODELLE = Path(os.environ.get("RAUMAKUSTIK_DATEN", "daten")) / "ifc"
# Ecken eines Quaders (0/1 je Achse) und seine Seiten, Normalen nach aussen
ECKEN = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)], dtype=float)
SEITEN = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]


class Bau:
    """Kleine IFC-Datei aus Quadern; Masse in m, in der Datei Millimeter."""

    def __init__(self, drehung_grad=0.0, versatz_m=(0, 0, 0)):
        self.d = ifcopenshell.file(schema="IFC4")
        n = self.d.create_entity
        self.neu = n
        self.drehung, self.versatz = np.radians(drehung_grad), versatz_m
        achsen = n("IfcAxis2Placement3D", n("IfcCartesianPoint", (0.0, 0.0, 0.0)))
        self.kontext = n("IfcGeometricRepresentationContext", None, "Model", 3, 1e-5, achsen)
        einheit = n("IfcSIUnit", None, "LENGTHUNIT", "MILLI", "METRE")
        n(
            "IfcProject", ifcopenshell.guid.new(), RepresentationContexts=[self.kontext],
            UnitsInContext=n("IfcUnitAssignment", [einheit]),
        )  # fmt: skip

    def quader(self, klasse, von, bis, name=None, versatz=(0, 0, 0), gedreht=(), **angaben):
        """versatz: Nullpunkt des Bauteils. gedreht: Seiten mit falschem Umlaufsinn."""
        n = self.neu
        c, s = np.cos(self.drehung), np.sin(self.drehung)
        von, bis, versatz = (np.array(p, dtype=float) for p in (von, bis, versatz))
        ecken = (von - versatz + ECKEN * (bis - von)) * 1000
        flaechen = [
            [i + 1 for i in (f[::-1] if nr in gedreht else f)] for nr, f in enumerate(SEITEN)
        ]
        netz = n(
            "IfcPolygonalFaceSet", n("IfcCartesianPointList3D", ecken.tolist()), None,
            [n("IfcIndexedPolygonalFace", f) for f in flaechen],
        )  # fmt: skip
        ort = np.array([c * versatz[0] - s * versatz[1], s * versatz[0] + c * versatz[1],
                        versatz[2]]) + self.versatz  # fmt: skip
        lage = n(
            "IfcAxis2Placement3D", n("IfcCartesianPoint", (ort * 1000).tolist()),
            n("IfcDirection", (0.0, 0.0, 1.0)), n("IfcDirection", (float(c), float(s), 0.0)),
        )  # fmt: skip
        form = n("IfcShapeRepresentation", self.kontext, "Body", "Tessellation", [netz])
        return n(
            klasse, ifcopenshell.guid.new(), Name=name,
            ObjectPlacement=n("IfcLocalPlacement", None, lage),
            Representation=n("IfcProductDefinitionShape", None, None, [form]), **angaben,
        )  # fmt: skip

    def stoff(self, element, *namen, achse="AXIS2", sinn="POSITIVE", versatz=0.0):
        """Ein Name: einfaches Material, mehrere: Schichten von je 100 mm."""
        n = self.neu
        stoffe = [n("IfcMaterial", name) for name in namen]
        wahl = stoffe[0]
        if len(stoffe) > 1:
            satz = n("IfcMaterialLayerSet", [n("IfcMaterialLayer", m, 100.0) for m in stoffe])
            wahl = n("IfcMaterialLayerSetUsage", satz, achse, sinn, versatz)
        n("IfcRelAssociatesMaterial", ifcopenshell.guid.new(), RelatedObjects=[element],
          RelatingMaterial=wahl)  # fmt: skip

    def speichere(self, pfad):
        self.d.write(str(pfad))
        return pfad


def saal(**lage):
    """10 x 8 x 4 m; Waende aussen Beton, innen Putz; oben offen."""
    b = Bau(**lage)
    b.quader("IfcSpace", (0, 0, 0), (10, 8, 4), "1", LongName="Saal")
    # Laengswaende: y waechst bei der einen in den Raum hinein, bei der anderen hinaus
    b.stoff(b.quader("IfcWall", (0, -0.2, 0), (10, 0, 4), versatz=(0, -0.2, 0)), "Beton", "Putz")
    b.stoff(b.quader("IfcWall", (0, 8, 0), (10, 8.2, 4), versatz=(0, 8, 0)), "Putz", "Beton")
    # Querwaende: Nullpunkt aussen, die zweite mit Schichten gegen die Achse
    for von, bis, null in ((-0.2, 0, -0.2), (10, 10.2, 10.2)):
        wand = b.quader("IfcWall", (von, 0, 0), (bis, 8, 4), versatz=(null, 0, 0))
        sinn = "POSITIVE" if null < 0 else "NEGATIVE"
        b.stoff(wand, "Beton", "Putz", achse="AXIS1", sinn=sinn)
    boden = b.quader("IfcSlab", (-0.2, -0.2, -0.2), (10.2, 8.2, 0), versatz=(0, 0, 0))
    b.stoff(boden, "Parkett", "Estrich", achse="AXIS3", sinn="NEGATIVE")
    return b


def test_materialien_und_masse(tmp_path):
    b = saal()
    b.quader("IfcDoor", (4, -0.03, 0), (6, 0.03, 2.5))  # ragt 3 cm in den Raum
    b.stoff(b.quader("IfcWindow", (2, 8.1 - 0.12, 1.5), (5, 8.2, 2.5)), "Glas")
    datei = b.speichere(tmp_path / "saal.ifc")

    raeume = ifc_raeume(datei)
    assert [r.name for r in raeume] == ["1 Saal"]
    assert raeume[0].volumen_m3 == pytest.approx(320)
    assert raeume[0].unten_m == pytest.approx((0, 0, 0))
    assert raeume[0].oben_m == pytest.approx((10, 8, 4))

    soll = {"Putz": 2 * 72 - 5 - 3, "Parkett": 80, "": 80, "IfcDoor": 5, "Glas": 3}
    assert ifc_materialien(datei) == pytest.approx(soll)
    raum = lade_ifc(datei, STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320)
    for name, flaeche in soll.items():
        ist = sum(f.flaeche_m2 for f in raum.flaechen if f.material is STOFFE[name])
        assert ist == pytest.approx(flaeche)
    assert len(raum.flaechen) == 8  # Waende bleiben trotz Tuer und Fenster je eine Flaeche


def test_fenster_tief_in_der_leibung(tmp_path):
    b = Bau()
    b.quader("IfcSpace", (0, 0, 0), (10, 8, 4))
    b.stoff(b.quader("IfcWindow", (2, 8.3, 1), (5, 8.35, 2)), "Glas")
    datei = b.speichere(tmp_path / "s.ifc")
    assert ifc_materialien(datei) == pytest.approx({"": 304 - 3, "Glas": 3})
    assert ifc_materialien(datei, tiefe_m=0.2) == pytest.approx({"": 304})


def test_gedrehtes_gebaeude_mit_landeskoordinaten(tmp_path):
    ort = (2_600_000.0, 1_200_000.0, 400.0)
    b = saal(drehung_grad=30, versatz_m=ort)
    b.quader("IfcDoor", (4, -0.03, 0), (6, 0.03, 2.5))
    datei = b.speichere(tmp_path / "s.ifc")
    raum = lade_ifc(datei, STOFFE, ursprung_m=ort)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320, rel=1e-6)
    ecken = np.concatenate([f.ecken_m for f in raum.flaechen])
    assert np.linalg.norm(ecken, axis=1).min() < 1e-4
    putz = sum(f.flaeche_m2 for f in raum.flaechen if f.material is STOFFE["Putz"])
    assert putz == pytest.approx(144 - 5, rel=1e-5)


def test_falsche_normalen_im_raumkoerper(tmp_path):
    b = saal()
    b.d.remove(b.d.by_type("IfcSpace")[0])
    b.quader("IfcSpace", (0, 0, 0), (10, 8, 4), gedreht=(1, 4))
    datei = b.speichere(tmp_path / "s.ifc")
    assert ifc_raeume(datei)[0].volumen_m3 == pytest.approx(320)
    assert ifc_materialien(datei) == pytest.approx({"Putz": 144, "Parkett": 80, "": 80})


def test_versatz_neben_dem_bauteil(tmp_path):
    """Wie bei Decken aus Revit: Nullpunkt am Boden, dann zaehlt die angegebene Richtung."""
    b = Bau()
    b.quader("IfcSpace", (0, 0, 0), (10, 8, 4))
    decke = b.quader("IfcCovering", (0, 0, 4), (10, 8, 4.2), versatz=(0, 0, 0))
    b.stoff(decke, "Stahl", "Putz", achse="AXIS3", sinn="NEGATIVE")
    assert ifc_materialien(b.speichere(tmp_path / "s.ifc")) == pytest.approx({"Putz": 80, "": 224})


def flaeche(raum, name):
    return sum(f.flaeche_m2 for f in raum.flaechen if f.material is STOFFE[name])


def test_stuetzen_und_rang(tmp_path):
    b = saal()
    # Stuetze von Boden bis Decke, eine Stange, ein Rang an der Rueckwand und ein Deckensegel
    b.stoff(b.quader("IfcColumn", (3, 4, 0), (3.3, 4.3, 4)), "Beton")
    b.stoff(b.quader("IfcMember", (6, 4, 0), (6.05, 4.05, 4)), "Beton")
    b.stoff(b.quader("IfcSlab", (8, 0, 2), (10.1, 8, 2.3)), "Beton")
    b.stoff(b.quader("IfcCovering", (4, 2, 3), (6, 6, 3.02)), "Stahl")
    datei = b.speichere(tmp_path / "s.ifc")
    raum = lade_ifc(datei, STOFFE)
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320 - 0.36 - 2 * 8 * 0.3 - 8 * 0.02)
    assert flaeche(raum, "Beton") == pytest.approx(1.2 * 4 + 2 * 16 + 8 * 0.3)
    assert flaeche(raum, "Stahl") == pytest.approx(2 * 8 + 12 * 0.02)
    assert flaeche(raum, "Parkett") == pytest.approx(80 - 0.09)
    assert not raum.enthaelt(np.array([[3.15, 4.15, 1], [9, 1, 2.1]])).any()

    leer = lade_ifc(datei, STOFFE, einbauten=False)
    assert leer.volumen_m3 == pytest.approx(320)
    assert flaeche(leer, "Beton") == 0
    nur = lade_ifc(datei, STOFFE, einbauten=["IfcColumn"])
    assert nur.volumen_m3 == pytest.approx(320 - 0.36)


def test_belag_vor_der_wand_ist_kein_einbau(tmp_path):
    b = Bau()
    b.quader("IfcSpace", (0, 0, 0), (10, 8, 4))
    b.stoff(b.quader("IfcCovering", (0, 7.98, 0), (10, 8.02, 4)), "Stahl")
    raum = lade_ifc(b.speichere(tmp_path / "s.ifc"), STOFFE)
    assert raum.volumen_m3 == pytest.approx(320)
    assert flaeche(raum, "Stahl") == pytest.approx(40)


def test_offene_koerper_und_zwischendecke(tmp_path):
    b = saal()
    b.quader("IfcColumn", (3, 4, 0), (3.3, 4.3, 3))
    netz = b.d.by_type("IfcPolygonalFaceSet")[-1]
    netz.Faces = netz.Faces[:5]
    with pytest.warns(UserWarning, match="nicht geschlossen ist: 1 x IfcColumn"):
        raum = lade_ifc(b.speichere(tmp_path / "s.ifc"), STOFFE)
    assert raum.volumen_m3 == pytest.approx(320)

    b = saal()
    b.stoff(b.quader("IfcCovering", (0, 0, 3), (10, 8, 3.1)), "Stahl")
    with pytest.warns(UserWarning, match="trennen 72.0 m3 vom Raum ab"):
        raum = lade_ifc(b.speichere(tmp_path / "z.ifc"), STOFFE)
    assert raum.volumen_m3 == pytest.approx(240)
    assert flaeche(raum, "Stahl") == pytest.approx(80)


def test_raeume_verbinden(tmp_path):
    """Saal, Buehne hinter einem Portal in der 20-cm-Wand, Nische ohne Wand dazwischen."""
    b = saal()
    b.quader("IfcSpace", (10.2, -1, 0), (15, 9, 8), "2", LongName="Buehne")
    b.quader("IfcSpace", (2, 0, 4), (5, 8, 5), "3", LongName="Nische")
    b.quader("IfcSpace", (0, 20, 0), (5, 25, 3), "4", LongName="Foyer")
    datei = b.speichere(tmp_path / "zu.ifc")
    with pytest.raises(ValueError, match="keine offene Verbindung: '1 Saal'; '2 Buehne'"):
        lade_ifc(datei, STOFFE, ["Saal", "Buehne"])

    portal = b.quader("IfcOpeningElement", (10, 1, 0), (10.2, 7, 3))
    b.neu("IfcRelVoidsElement", ifcopenshell.guid.new(), RelatedOpeningElement=portal,
          RelatingBuildingElement=b.d.by_type("IfcWall")[-1])  # fmt: skip
    b.quader("IfcOpeningElement", (-0.2, 1, 0), (0, 2, 2))  # fuehrt in keinen der Raeume
    datei = b.speichere(tmp_path / "s.ifc")
    raum = lade_ifc(datei, STOFFE, ["Saal", "Buehne", "Nische"])
    assert raum.pruefe() == []
    assert raum.volumen_m3 == pytest.approx(320 + 4.8 * 10 * 8 + 24 + 6 * 3 * 0.2)
    assert raum.enthaelt(np.array([[10.1, 4, 1], [10.1, 4, 3.5], [3, 4, 4.5]])).tolist() == [
        True, False, True,
    ]  # fmt: skip
    with pytest.raises(ValueError, match="'1 Saal' [+] '2 Buehne'; '4 Foyer'"):
        lade_ifc(datei, STOFFE, ["Saal", "Buehne", "Foyer"])
    assert lade_ifc(datei, STOFFE, ["Saal", "1 Saal"]).volumen_m3 == pytest.approx(320)
    with pytest.raises(ValueError, match="Mindestens einen Raum"):
        lade_ifc(datei, STOFFE, [])

    # Mit Tuer ist der Durchbruch zu
    b.neu("IfcRelFillsElement", ifcopenshell.guid.new(), RelatingOpeningElement=portal,
          RelatedBuildingElement=b.quader("IfcDoor", (10.08, 1, 0), (10.12, 7, 3)))  # fmt: skip
    with pytest.raises(ValueError, match="keine offene Verbindung"):
        lade_ifc(b.speichere(tmp_path / "t.ifc"), STOFFE, ["Saal", "Buehne"])


def test_raumwahl_und_fehler(tmp_path):
    b = saal()
    b.quader("IfcSpace", (20, 0, 0), (25, 4, 3), "2", LongName="Foyer")
    datei = b.speichere(tmp_path / "s.ifc")
    raeume = ifc_raeume(datei)
    assert [r.name for r in raeume] == ["1 Saal", "2 Foyer"]
    with pytest.raises(ValueError, match="Bitte einen Raum waehlen.*'1 Saal'.*'2 Foyer'"):
        lade_ifc(datei, STOFFE)
    for name in ("2", "Foyer", "2 Foyer", raeume[1].kennung):
        assert lade_ifc(datei, STOFFE, name).volumen_m3 == pytest.approx(60)
    with pytest.raises(ValueError, match="'Buehne' gibt es nicht"):
        lade_ifc(datei, STOFFE, "Buehne")
    with pytest.raises(ValueError, match="ohne Zuordnung: '', 'Parkett', 'Putz'"):
        lade_ifc(datei, {}, "Saal")
    with pytest.raises(ValueError, match="keine Raeume"):
        ifc_materialien(Bau().speichere(tmp_path / "leer.ifc"))
    with pytest.raises(FileNotFoundError):
        ifc_raeume(tmp_path / "fehlt.ifc")
    (tmp_path / "kaputt.ifc").write_text("kein IFC", encoding="utf-8")
    with pytest.raises(ValueError, match="kaputt.ifc ist nicht lesbar"):
        ifc_raeume(tmp_path / "kaputt.ifc")


def test_ohne_ifcopenshell(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "ifcopenshell", None)
    with pytest.raises(ImportError, match=r"raumakustik\[ifc\]"):
        ifc_raeume(tmp_path / "s.ifc")


@pytest.mark.skipif(not (MODELLE / "Duplex_A.ifc").exists(), reason="Modell fehlt")
def test_echtes_modell():
    """Doppelhaus von buildingSMART (CC BY 4.0): geschlossene Huellen, Volumen wie in Revit."""
    from ifcopenshell.util.element import get_psets

    pfad = MODELLE / "Duplex_A.ifc"
    datei = ifcopenshell.open(str(pfad))
    raeume = ifc_raeume(pfad)
    assert len(raeume) == 21
    for r in raeume:
        stoffe = {n: Material(n or "offen", 0.1) for n in ifc_materialien(pfad, r.kennung)}
        raum = lade_ifc(pfad, stoffe | {'IfcSlab': STOFFE['Beton']}, r.kennung, einbauten=False)
        assert raum.pruefe() == [], r.name
        revit = get_psets(datei.by_guid(r.kennung))["PSet_Revit_Dimensions"].get("Volume")
        if revit:
            assert raum.volumen_m3 == pytest.approx(revit, rel=1e-4)
    # Fenster 4,835 x 2,42 m laut Typenname
    assert ifc_materialien(pfad, "A102")["IfcWindow"] == pytest.approx(4.835 * 2.42, rel=0.01)
    # Offenes Erdgeschoss: gemeinsame Flaechen verschwinden, die Volumen addieren sich
    teile = ["A101", "A102", "A103"]
    stoffe = {n: Material(n or "offen", 0.1) for n in ifc_materialien(pfad, teile)}
    raum = lade_ifc(pfad, stoffe, teile)
    assert raum.pruefe() == []
    einzeln = [r.volumen_m3 for r in raeume if r.name.split()[0] in teile]
    assert raum.volumen_m3 == pytest.approx(sum(einzeln), rel=1e-4)
