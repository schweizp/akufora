# SPDX-License-Identifier: GPL-3.0-or-later
"""Animation der Wellenausbreitung: Freifeld bis zur ersten Reflexion, Polung, Delay, GIF."""

import io

import numpy as np
import pytest

from akufora import Material, Projekt, Quelle, Schnittebene, niere, quader
from akufora.wellenfilm import (
    GIF_S,
    Filmbild,
    bildnummern,
    speichere_gif,
    uebliche_dauer_s,
    uebliche_ebenen,
    wellenfilm,
)

C = 343.2
RAUM = quader(12, 12, 12, Material("Wand", 0.3))
MITTE = (6.0, 6.0, 6.0)
EBENE = Schnittebene(hoehe_m=6.0)
F_MAX = 250.0


def film(*quellen, **angaben):
    angaben = {"dauer_s": 0.05, "f_max_hz": F_MAX, **angaben}
    return wellenfilm({f"Q{i}": q for i, q in enumerate(quellen)}, RAUM, EBENE, **angaben)


def ricker(zeit_s):
    a = (np.pi * F_MAX / 2 * zeit_s) ** 2
    return (1 - 2 * a) * np.exp(-a)


def verlauf(f, versatz):
    """Druck am naechsten Rasterpunkt und sein Abstand zur Mitte des Raums."""
    nr = np.linalg.norm(f.raster.punkte_m - (np.array(MITTE) + versatz), axis=1).argmin()
    return f.druck_pa[:, nr], np.linalg.norm(f.raster.punkte_m[nr] - MITTE)


@pytest.mark.parametrize("verzoegerung_s", [0.0, 0.01])
def test_kugelwelle(verzoegerung_s):
    """Bis zur ersten Reflexion: Puls nach r / c, Hoehe 1 / r, 94 dB in 1 m sind 1 Pa."""
    f = film(Quelle(MITTE, 94.0, verzoegerung_s=verzoegerung_s))
    for versatz in ((2.5, 0, 0), (0, -3, 0), (1.5, 1.5, 0)):
        druck, r = verlauf(f, versatz)
        vorher = f.zeit_s < verzoegerung_s + (12 - r) / C - 2.2 / F_MAX
        assert f.zeit_s[vorher][-1] > verzoegerung_s + r / C  # der Puls ist schon da
        soll = ricker(f.zeit_s - verzoegerung_s - r / C) / r
        np.testing.assert_allclose(druck[vorher], soll[vorher], atol=0.05 / r)
    assert -0.002 < f.zeit_s[0] <= 0 and f.zeit_s[-1] > 0.045


def test_gegenphasig_hebt_sich_auf():
    laut = film(Quelle(MITTE, 94.0))
    still = film(Quelle(MITTE, 94.0), Quelle(MITTE, 94.0, invertiert=True))
    assert np.nanmax(np.abs(still.druck_pa)) < 1e-4 * np.nanmax(np.abs(laut.druck_pa))


def test_niere_strahlt_nach_vorn():
    f = film(Quelle(MITTE, 94.0, richtcharakteristik=niere))
    vorn, hinten = (np.abs(verlauf(f, (x, 0, 0))[0][f.zeit_s < 0.02]).max() for x in (4, -4))
    assert vorn == pytest.approx(1 / 4, rel=0.1)
    assert hinten < 0.25 * vorn


def test_uebliche_angaben():
    ebenen = uebliche_ebenen(quader(8, 20, 5, Material("Wand", 0.3)))
    assert ebenen["waagrecht"].hoehe_m == pytest.approx(1.2)
    assert ebenen["laengs"].von_m == (4, 0) and ebenen["laengs"].bis_m == (4, 20)
    assert ebenen["quer"].von_m == (0, 10)
    assert uebliche_dauer_s(RAUM) == pytest.approx(1.5 * 12 * np.sqrt(3) / C, abs=0.005)
    with pytest.raises(ValueError, match="Dauer"):
        film(Quelle(MITTE), dauer_s=2.0)


def test_bilder_und_gif():
    from PIL import Image

    p = Projekt("Saal", RAUM, {"L": Quelle(MITTE, 94.0)}, schnitte={"Mitte": EBENE})
    f = p.berechne_wellenfilm("Mitte", dauer_s=0.05, f_max_hz=63.0)
    assert f.titel == "Mitte"
    zeichner = Filmbild(f, breite_px=480, dpi=80)
    erstes, spaeter = zeichner.rgba(0), zeichner.rgba(len(zeichner) - 1)
    assert erstes.shape == spaeter.shape and erstes.shape[1] == 480
    assert not np.array_equal(erstes, spaeter)
    np.testing.assert_array_equal(zeichner.rgba(0), erstes)  # nichts bleibt vom Bild davor stehen
    nummern = bildnummern(f, 20)
    assert len(nummern) == pytest.approx((f.zeit_s[-1] - f.zeit_s[0]) * 20 / GIF_S, abs=1)
    ziel = io.BytesIO()
    speichere_gif(f, ziel, 20, breite_px=360)
    bild = Image.open(ziel)
    assert bild.format == "GIF" and bild.width == 360 and bild.info["loop"] == 0
    dauer_ms = 0
    for nr in range(bild.n_frames):  # gleiche Bilder nacheinander fasst Pillow zusammen
        bild.seek(nr)
        dauer_ms += bild.info["duration"]
    assert dauer_ms == round(1000 * GIF_S) * len(nummern)
    with pytest.raises(ValueError, match="gibt es nicht"):
        p.berechne_wellenfilm("Fehlt")
    p.stumm.add("L")
    with pytest.raises(ValueError, match="aktive Quellen"):
        p.berechne_wellenfilm("Mitte")
