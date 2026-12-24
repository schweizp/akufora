# SPDX-License-Identifier: GPL-3.0-or-later
import sys

import h5py
import numpy as np
import pytest

from raumakustik import Impulsantwort, Material, Projekt, Publikumsflaeche, Quelle, quader
from raumakustik.geometrie import Raum
from raumakustik.projekt import Ergebnis

sofar = pytest.importorskip("sofar")
RATE = 16_000


def mit_antwort(projekt, orte, flaeche=""):
    h = np.random.default_rng(1).standard_normal((len(orte), 400)) * 0.02
    projekt.ergebnisse["Antwort"] = Ergebnis(
        Impulsantwort(h, RATE, 250.0), "impulsantwort", {}, () if flaeche else tuple(orte),
        projekt.pruefsumme(flaeche or None), "2026-12-24", "0", flaeche=flaeche,
    )  # fmt: skip
    return h


@pytest.fixture
def projekt():
    p = Projekt("Großer Saal", raum=quader(12, 8, 5, Material("Putz", 0.1)))
    p.quellen["Links"] = Quelle((1, 2, 3), 94, azimut_grad=30, elevation_grad=-10)
    p.punkte_m.update({"Reihe 1": (6, 4, 1.2), "Balkon außen": (9.25, 4, 3)})
    return p


def test_eine_quelle(projekt, tmp_path):
    h = mit_antwort(projekt, projekt.punkte_m)
    projekt.exportiere_sofa("Antwort", tmp_path / "a.sofa", lizenz="CC0", organisation="Team")
    sofa = sofar.read_sofa(str(tmp_path / "a.sofa"), verify=True, verbose=False)
    assert sofa.GLOBAL_SOFAConventions == "SingleRoomSRIR" and sofa.GLOBAL_License == "CC0"
    assert sofa.GLOBAL_Title == "Großer Saal: Antwort" and sofa.GLOBAL_Organization == "Team"
    np.testing.assert_allclose(np.asarray(sofa.Data_IR).reshape(2, -1), h)  # Schalldruck in Pa
    assert float(np.squeeze(sofa.Data_SamplingRate)) == RATE
    np.testing.assert_allclose(sofa.ListenerPosition, [(6, 4, 1.2), (9.25, 4, 3)])
    np.testing.assert_allclose(sofa.SourcePosition, [(1, 2, 3)] * 2)
    # 30 Grad nach links, 10 Grad nach unten
    a, e = np.radians([30, -10])
    vorne = [np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]
    np.testing.assert_allclose(np.ravel(sofa.SourceView), vorne, atol=1e-12)
    assert np.dot(np.ravel(sofa.SourceUp), vorne) == pytest.approx(0, abs=1e-12)
    np.testing.assert_allclose(np.ravel(sofa.EmitterPosition), 0)
    assert np.ravel(sofa.ListenerDescriptions).tolist() == ["Reihe 1", "Balkon außen"]
    assert float(np.squeeze(sofa.RoomVolume)) == pytest.approx(480)
    assert float(np.squeeze(sofa.RoomTemperature)) == pytest.approx(293.15)


def test_mehrere_quellen_sind_strahler(projekt, tmp_path):
    projekt.quellen["Rechts"] = Quelle((1, 6, 3), 94, azimut_grad=-90)
    projekt.quellen["Stumm"] = Quelle((5, 5, 1), 94)
    projekt.schalte_stumm("Stumm")
    mit_antwort(projekt, projekt.punkte_m)
    projekt.exportiere_sofa("Antwort", tmp_path / "a.sofa", plaetze="Balkon außen")
    sofa = sofar.read_sofa(str(tmp_path / "a.sofa"), verify=True, verbose=False)
    assert np.asarray(sofa.Data_IR).size == 400  # nur ein Platz
    strahler = np.asarray(sofa.EmitterPosition).reshape(2, 3)
    np.testing.assert_allclose(strahler + sofa.SourcePosition, [(1, 2, 3), (1, 6, 3)])
    np.testing.assert_allclose(np.ravel(sofa.SourceView), (1, 0, 0))  # Raumachsen
    vorne = np.asarray(sofa.EmitterView).reshape(2, 3)
    np.testing.assert_allclose(vorne[1], (0, -1, 0), atol=1e-12)
    assert np.ravel(sofa.EmitterDescriptions).tolist() == ["Links", "Rechts"]


def test_lesbar_ohne_sofar(projekt, tmp_path):
    """SOFA ist HDF5: Andere Programme lesen Felder und Einheiten direkt."""
    h = mit_antwort(projekt, projekt.punkte_m)
    projekt.exportiere_sofa("Antwort", tmp_path / "a.sofa")
    with h5py.File(tmp_path / "a.sofa") as datei:
        assert datei["Data.IR"].shape == (2, 1, 400)
        np.testing.assert_allclose(datei["Data.IR"][:, 0], h)
        assert datei["ListenerPosition"].attrs["Units"] in (b"metre", "metre")
        assert datei["EmitterPosition"].attrs["Type"] in (b"cartesian", "cartesian")


def test_flaeche_und_offener_raum(projekt, tmp_path):
    projekt.raum = Raum(projekt.raum.flaechen[:-1])
    parkett = Publikumsflaeche([(4, 1, 0), (11, 1, 0), (11, 7, 0), (4, 7, 0)], raster_m=3)
    projekt.publikum["Parkett"] = parkett
    mit_antwort(projekt, parkett.punkte_m, "Parkett")
    projekt.exportiere_sofa("Antwort", tmp_path / "a.sofa")
    sofa = sofar.read_sofa(str(tmp_path / "a.sofa"), verify=True, verbose=False)
    np.testing.assert_allclose(sofa.ListenerPosition, parkett.punkte_m)
    assert not hasattr(sofa, "RoomVolume")


def test_fehler(projekt, tmp_path, monkeypatch):
    mit_antwort(projekt, projekt.punkte_m)
    projekt.berechne("Direkt", "direktschall")
    with pytest.raises(ValueError, match="Endung .sofa"):
        projekt.exportiere_sofa("Antwort", tmp_path / "a.wav")
    with pytest.raises(ValueError, match="keine Impulsantwort"):
        projekt.exportiere_sofa("Direkt", tmp_path / "a.sofa")
    monkeypatch.setitem(sys.modules, "sofar", None)
    with pytest.raises(ImportError, match="raumakustik\\[sofa\\]"):
        projekt.exportiere_sofa("Antwort", tmp_path / "a.sofa")
    assert not list(tmp_path.glob("*.sofa"))
