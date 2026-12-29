# SPDX-License-Identifier: GPL-3.0-or-later
"""Ray Tracing auf der Grafikkarte gegen den C++-Kern; ohne Karte nur, was ohne sie geht."""

import numpy as np
import pytest

from akufora import Material, Quelle, energie_zeit_kurve, extrusion, gpu, kern
from akufora.raytracing import _naechste_flaeche, _startrichtungen

GRUNDRISS = [(0, 0), (14, 0), (14, 6), (9, 6), (9, 10), (0, 10)]  # L-foermig


def _hat_karte() -> bool:
    try:
        return bool(kern.modul and gpu.karte())
    except gpu.Fehlt:
        return False


mit_karte = pytest.mark.skipif(not _hat_karte(), reason="Grafikkarte oder C++-Kern fehlt")


def _raum(streugrad=0.0, versatz=0.0):
    stoffe = [Material(f"S{i}", 0.08 + 0.03 * i, streugrad) for i in range(8)]
    return extrusion(np.array(GRUNDRISS) + versatz, 5, stoffe)


def _punkte(anzahl=(5, 4)):
    x, y = np.meshgrid(np.linspace(2, 7, anzahl[0]), np.linspace(2, 8, anzahl[1]))
    return np.column_stack([x.ravel(), y.ravel(), np.full(x.size, 1.6)])


def _saal(raum, punkte, quer=False, pendel=None, spiegelordnung=-1):
    achsen = np.tile([0.6, 0.8, 0.0], (len(punkte), 1)) if quer else None
    pendel = np.empty((0, len(raum.flaechen)), np.int16) if pendel is None else pendel
    return gpu.Saal.aus(
        raum, punkte_m=punkte, querachse=achsen, pendel=pendel, radius_m=1.0,
        schallgeschwindigkeit_m_s=343.0, aufloesung_s=0.01, spiegelordnung=spiegelordnung,
        pendel_ab_ordnung=3,
    )  # fmt: skip


def _auftrag(raum, baender=(0, 2, 3), streugrad=0.0, gewichte=None, startwert=1, strahlen=4000):
    f, b = len(raum.flaechen), len(baender)
    alpha = np.array([np.mean(fl.material.absorptionsgrad) for fl in raum.flaechen])
    ort = raum.flaechen[0].ecken_m.min(axis=0) + [4.1, 3.3, 1.9]
    return gpu.Auftrag(
        ort_m=np.tile(ort, (strahlen, 1)),
        richtung=_startrichtungen(strahlen, np.random.default_rng(startwert)),
        energie=np.tile(1.0 + np.arange(b), (strahlen, 1)) / strahlen,
        absorption=alpha[:, None] * np.linspace(0.5, 1, b), streugrad=np.full(f, streugrad),
        gewichte=gewichte, daempfung_db_m=np.linspace(0, 0.03, b), baender=np.array(baender),
        start_s=0.004, startwert=startwert,
    )  # fmt: skip


def _im_kern(raum, saal, auftraege, form):
    ziele = [np.zeros(form) for _ in range(1 if saal.querachse is None else 2)] + [None]
    felder = ("punkte_m", "querachse", "pendel", "radius_m", "schallgeschwindigkeit_m_s",
              "aufloesung_s", "spiegelordnung", "pendel_ab_ordnung")  # fmt: skip
    for a in auftraege:
        raum._kern.verfolge(
            **{n: getattr(saal, n) for n in felder}, **vars(a), kurve=ziele[0], seitlich=ziele[1],
            threads=0, fortschritt=lambda fertig: None,
        )  # fmt: skip
    return ziele[:2]


# Ohne Karte


def test_wahl(monkeypatch):
    monkeypatch.setenv("AKUFORA_GPU", "aus")
    assert not gpu.lohnt_sich(10**6, 10**6)
    monkeypatch.setenv("AKUFORA_GPU", "an")
    assert gpu.lohnt_sich(1, 1)
    monkeypatch.delenv("AKUFORA_GPU")
    assert gpu.lohnt_sich(2576, 100_000)
    assert not gpu.lohnt_sich(100, 100_000) and not gpu.lohnt_sich(1000, 5000)
    monkeypatch.setenv("AKUFORA_GPU", "vielleicht")
    with pytest.raises(ValueError, match="AKUFORA_GPU"):
        gpu.lohnt_sich(1, 1)


def test_baum_findet_dieselbe_flaeche():
    """Durchlauf wie auf der Karte, in Python nachgebaut; der Raum liegt weit weg vom Ursprung."""
    raum = _raum(versatz=5e5)
    saal = _saal(raum, _punkte() + [5e5, 5e5, 0])
    baum, netz = gpu._baum(saal)
    sprung, blatt = (baum[:, i, 3].copy().view(np.uint32) for i in (0, 1))
    assert sorted(np.unique(netz[:, 0, 3].copy().view(np.uint32))) == list(range(8))
    richtungen = _startrichtungen(300, np.random.default_rng(3))
    ort = np.array([5e5 + 4.1, 5e5 + 3.3, 1.9])
    nummern, weiten = _naechste_flaeche(np.tile(ort, (300, 1)), richtungen, raum)
    o = ort - saal.mitte_m
    for r, nr, weite in zip(richtungen, nummern, weiten, strict=True):
        beste, k = (np.inf, -1), 0
        while k < len(baum):
            grenzen = np.sort((baum[k, :, :3] - o) / r, axis=0)
            if max(grenzen[0].max(), 0) > min(grenzen[1].min(), beste[0]):
                k = sprung[k]
                continue
            for d in netz[blatt[k] // 8 : blatt[k] // 8 + blatt[k] % 8]:
                steigung = r @ d[3, :3]
                if steigung < 0:
                    t = (d[0, :3] - o) @ d[3, :3] / steigung
                    u, v = d[1:3, :3] @ (o + t * r - d[0, :3])
                    if min(u, v) > -1e-5 and u + v < 1 + 1e-5:
                        beste = min(beste, (t, int(d[0, 3:4].copy().view(np.uint32)[0])))
            k += 1
        assert beste[1] == nr and beste[0] == pytest.approx(weite, abs=1e-4)


def test_raster_enthaelt_jeden_platz_einmal():
    punkte = np.random.default_rng(0).uniform([-9, 3, 0], [20, 12, 4], (500, 3))
    geordnet, anfang, zahl = gpu._raster(punkte, 1.0)
    nummern = geordnet[:, 3].copy().view(np.uint32)
    assert sorted(nummern) == list(range(500)) and anfang[-1] == 500
    assert geordnet[:, :3] == pytest.approx(punkte[nummern], abs=1e-5)
    for z in range(len(anfang) - 1):
        ort = (geordnet[anfang[z] : anfang[z + 1], :2] - punkte.min(axis=0)[:2] + 1) / gpu.ZELLE_M
        ecke = np.array([z % zahl[0], z // zahl[0]])
        assert ((ort > ecke - 1e-4) & (ort < ecke + 1 + 1e-4)).all()


def _kurve(**angaben):
    quelle = Quelle((4.1, 3.3, 1.9), pegel_1m_db=94.0)
    return energie_zeit_kurve([quelle], _punkte(), _raum(0.3), 4000, dauer_s=0.4, **angaben)


def test_ausfall_faellt_auf_den_prozessor_zurueck(monkeypatch):
    monkeypatch.setenv("AKUFORA_GPU", "aus")
    soll = _kurve()
    monkeypatch.setenv("AKUFORA_GPU", "an")
    monkeypatch.setattr(gpu, "karte", lambda: "Attrappe")

    def kaputt():
        raise RuntimeError("Speicher voll")

    monkeypatch.setattr(gpu, "_Geraet", kaputt)
    with pytest.warns(UserWarning, match="Prozessor übernimmt.*Speicher voll"):
        ist = _kurve()
    assert np.array_equal(ist.energie_pa2, soll.energie_pa2)


# Mit Karte


@mit_karte
@pytest.mark.parametrize("ohne_kommazahlen", [False, True])
def test_probe(ohne_kommazahlen):
    gpu._probe(gpu._Geraet(ohne_kommazahlen))


@mit_karte
@pytest.mark.parametrize("versatz", [0, 5e5])
def test_ohne_streuung_gleich_wie_im_kern(versatz):
    """Zwei Auftraege mit verschiedenen Terzen, seitlicher Anteil, Pendelpaar, Spiegelordnung."""
    raum, punkte = _raum(versatz=versatz), _punkte() + [versatz, versatz, 0]
    pendel = np.full((1, 8), 1, np.int16)
    pendel[0, [0, 4]] = 0
    saal = _saal(raum, punkte, quer=True, pendel=pendel, spiegelordnung=1)
    gewichte = np.random.default_rng(1).uniform(0.8, 1.2, (2, 8, 3))
    auftraege = [_auftrag(raum, gewichte=gewichte), _auftrag(raum, (1, 3), startwert=2)]
    form = (len(punkte), 60, 5)
    soll = _im_kern(raum, saal, auftraege, form)
    # Einmal am Stueck, einmal in Teilen zu 7 Plaetzen
    for speicher in (gpu.SPEICHER_BYTES, 7 * 60 * 4 * 4 * 2):
        ist = np.ones((2, *form))  # wird addiert
        assert gpu.verfolge(saal, auftraege, *ist, speicher_bytes=speicher) <= 2
        for k, s in zip(ist - 1, soll, strict=True):
            assert (k[:, :, 4] == 0).all()
            # An Kanten biegen einzelne Strahlen anders ab, und Treffer am Rand einer Kugel oder
            # eines Zeitschritts wechseln. 0,5 % sind 0,02 dB
            assert k.sum(axis=1) == pytest.approx(s.sum(axis=1), rel=5e-3, abs=1e-9)
            assert np.abs(k - s).sum() < 5e-3 * s.sum()


@mit_karte
def test_mit_streuung_im_mittel_gleich():
    raum, punkte = _raum(), _punkte()
    saal, form = _saal(raum, punkte), (len(punkte), 40, 1)
    gewichte = np.stack([np.full((8, 1), 1.2), np.full((8, 1), 0.7)])
    karte, prozessor = [], []
    for i in range(12):
        auftrag = [_auftrag(raum, (0,), 0.4, gewichte, startwert=i, strahlen=20_000)]
        kurve = np.zeros(form)
        gpu.verfolge(saal, auftrag, kurve, None)
        karte.append(kurve.sum(axis=(0, 2)))
        prozessor.append(_im_kern(raum, saal, auftrag, form)[0].sum(axis=(0, 2)))
    a, b = (np.add.reduceat(np.array(k), range(0, 40, 10), axis=1) for k in (karte, prozessor))
    streuung = np.sqrt((a.var(axis=0, ddof=1) + b.var(axis=0, ddof=1)) / 12)
    assert (np.abs(a.mean(axis=0) - b.mean(axis=0)) < 4 * streuung + 1e-6 * b.mean(axis=0)).all()


@mit_karte
def test_offener_raum_verliert_dieselben_strahlen():
    ganz = _raum()
    raum = type(ganz)(ganz.flaechen[1:])
    saal, form = _saal(raum, _punkte()), (20, 60, 4)
    auftrag = [_auftrag(raum)]
    kurve = np.zeros(form)
    verloren = gpu.verfolge(saal, auftrag, kurve, None)
    felder = _im_kern(raum, saal, auftrag, form)[0]
    assert verloren > 100 and kurve.sum() == pytest.approx(felder.sum(), rel=2e-3)


@mit_karte
def test_ganze_rechnung(monkeypatch):
    monkeypatch.setenv("AKUFORA_GPU", "aus")
    soll = _kurve(blick_m=(0, 5, 1))
    monkeypatch.setenv("AKUFORA_GPU", "an")
    ist = _kurve(blick_m=(0, 5, 1))
    assert not np.array_equal(ist.energie_pa2, soll.energie_pa2)  # wirklich die Karte
    assert ist.terzpegel_db() == pytest.approx(soll.terzpegel_db(), abs=0.5)
    assert ist.seitlich_pa2.sum() == pytest.approx(soll.seitlich_pa2.sum(), rel=0.05)
    assert ist.beginn_s == pytest.approx(soll.beginn_s)
