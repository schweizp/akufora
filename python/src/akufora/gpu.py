# SPDX-License-Identifier: GPL-3.0-or-later
"""Ray Tracing auf der Grafikkarte, wahlweise und ohne Bindung an einen Hersteller.

wgpu spricht die Karte unter Windows und Linux ueber Vulkan an, unter macOS ueber Metal. Fehlt es,
gibt es keine passende Karte oder geht etwas schief, rechnet der Prozessor.

AKUFORA_GPU=aus schaltet die Karte ab, AKUFORA_GPU=an nutzt sie auch fuer kleine Rechnungen und fuer
eingebaute Grafik. Sonst entscheidet `lohnt_sich`.
"""

import os
import time
import warnings
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np

SCHATTIERER = Path(__file__).with_name("daten") / "strahlen.wgsl"
MINDESTENS_PLAETZE = 300  # darunter ist der Prozessor gleich schnell
MINDESTENS_AUFWAND = 1e7  # Plaetze mal Strahlen
SPEICHER_BYTES = 1 << 30  # so viel belegen die Kurven hoechstens auf der Karte
STRAHLEN_JE_AUFRUF = 51_200
RUNDEN = 4  # Reflexionen je Aufruf, zu Beginn
# Kuerzere Aufrufe bekommen mehr Reflexionen, laengere weniger: Sie bremsen das Bild, und nach 2 s
# bricht Windows sie ab
AUFRUF_S = 0.05, 0.2
ZELLE_M = 0.5  # Kante der Zellen, in denen die Plaetze liegen
BLATT = 4  # Dreiecke je Blatt des Baums
GLEICH_GENAU = 0.01  # so weit darf die Karte bei der Probe vom Prozessor abweichen


class Fehlt(RuntimeError):
    """Die Karte ist nicht nutzbar; der Text nennt den Grund."""


def wahl() -> str:
    """Einstellung des Nutzers: "auto", "an" oder "aus"."""
    wert = os.environ.get("AKUFORA_GPU", "auto").strip().lower() or "auto"
    if wert not in ("auto", "an", "aus"):
        raise ValueError("AKUFORA_GPU muss auto, an oder aus sein")
    return wert


def lohnt_sich(plaetze: int, strahlen: int) -> bool:
    """Ob die Karte fuer diese Rechnung vorgesehen ist; ob es eine gibt, zeigt erst `karte`."""
    if wahl() != "auto":
        return wahl() == "an"
    return plaetze >= MINDESTENS_PLAETZE and plaetze * strahlen >= MINDESTENS_AUFWAND


@lru_cache
def _adapter(auch_eingebaute: bool):
    try:
        import wgpu
    except ImportError as fehler:
        raise Fehlt("Das Paket wgpu fehlt") from fehler
    alle = [(a, a.info["backend_type"], a.info["adapter_type"])
            for a in wgpu.gpu.enumerate_adapters_sync()]  # fmt: skip
    alle = [eintrag for eintrag in alle if eintrag[1] in ("Vulkan", "Metal")]
    eigene = [a for a, weg, art in alle if art == "DiscreteGPU" or weg == "Metal"]
    eingebaut = [a for a, _, art in alle if art == "IntegratedGPU"]
    if auch_eingebaute:
        eigene += eingebaut
    elif eingebaut and not eigene:
        raise Fehlt("Es gibt nur eingebaute Grafik")
    if not eigene:
        raise Fehlt("Keine passende Grafikkarte gefunden")
    return eigene[0]


def karte() -> str:
    """Name der Grafikkarte, mit der gerechnet wuerde; `Fehlt` mit dem Grund, wenn keine da ist."""
    try:
        return _adapter(wahl() == "an").info["device"]
    except Fehlt:
        raise
    except Exception as fehler:  # Treiber koennen auf jede Art scheitern
        raise Fehlt(str(fehler)) from fehler


def rechnet_mit(plaetze: int, strahlen: int) -> bool:
    """Ob die Karte fuer diese Rechnung vorgesehen und da ist; ausfallen kann sie trotzdem noch."""
    return lohnt_sich(plaetze, strahlen) and _hat_adapter()


def pruefe(auch_eingebaute: bool = False) -> str:
    """Name der Grafikkarte, nachdem sie wie vor jeder Rechnung geprueft ist; sonst `Fehlt`."""
    from akufora import kern

    try:
        adapter = _adapter(auch_eingebaute)
        if not kern.modul:
            raise Fehlt("Zum Vergleich fehlt der Rechenkern in C++")
        _probe(_Geraet(adapter=adapter))
        return adapter.info["device"]
    except Fehlt:
        raise
    except Exception as fehler:  # Treiber koennen auf jede Art scheitern
        raise Fehlt(f"{type(fehler).__name__}: {fehler}") from fehler


@dataclass(frozen=True, eq=False)
class Auftrag:
    """Strahlen eines Verbunds mit einer Gruppe von Terzen; Felder wie bei `Raum.verfolge` im Kern.

    ort_m und richtung (N, 3), energie (N, B), absorption (F, B), streugrad (F,), gewichte
    (2, F, B) oder None, daempfung_db_m (B,), baender (B,): Stellen in den Kurven.
    """

    ort_m: np.ndarray
    richtung: np.ndarray
    energie: np.ndarray
    absorption: np.ndarray
    streugrad: np.ndarray
    gewichte: np.ndarray | None
    daempfung_db_m: np.ndarray
    baender: np.ndarray
    start_s: float
    startwert: int


@dataclass(frozen=True, eq=False)
class Saal:
    """Was fuer alle Auftraege gleich ist. dreiecke_m (D, 3, 3), flaeche (D,): ihre Nummer."""

    dreiecke_m: np.ndarray
    flaeche: np.ndarray
    normalen: np.ndarray
    punkte_m: np.ndarray
    querachse: np.ndarray | None
    pendel: np.ndarray
    radius_m: float
    schallgeschwindigkeit_m_s: float
    aufloesung_s: float
    spiegelordnung: int
    pendel_ab_ordnung: int

    @classmethod
    def aus(cls, raum, **angaben) -> "Saal":
        from akufora.export_gltf import dreiecke

        netze = [f.ecken_m[dreiecke(f)] for f in raum.flaechen]
        nummern = np.repeat(np.arange(len(netze)), [len(n) for n in netze])
        return cls(np.concatenate(netze), nummern, raum._normalen, **angaben)

    @cached_property
    def mitte_m(self) -> np.ndarray:
        """Ab hier zaehlen die Orte auf der Karte; einfache Genauigkeit braucht kleine Zahlen."""
        return (self.dreiecke_m.min(axis=(0, 1)) + self.dreiecke_m.max(axis=(0, 1))) / 2


def verfolge(
    saal: Saal,
    auftraege: Sequence[Auftrag],
    kurve: np.ndarray,
    seitlich: np.ndarray | None,
    fortschritt: Callable[[float], None] = lambda anteil: None,
    speicher_bytes: int = SPEICHER_BYTES,
) -> int:
    """Addiert die Energie aller Auftraege in kurve (P, T, B) und seitlich; Zahl der Verluste.

    `Fehlt`, wenn die Karte nicht mitspielt; die Kurven sind dann unveraendert.
    """
    from akufora import kern

    try:
        geraet = _Geraet()
        if kern.modul:
            _probe(geraet)
        baender = np.unique(np.concatenate([a.baender for a in auftraege]))
        je_platz = kurve.shape[1] * len(baender) * 4 * (1 if seitlich is None else 2)
        platz = min(speicher_bytes, geraet.groesste_bindung)
        je_teil = max(1, platz // je_platz)
        neu, verloren = [], 0
        plaetze = len(saal.punkte_m)
        teile = [slice(i, min(i + je_teil, plaetze)) for i in range(0, plaetze, je_teil)]
        for nr, teil in enumerate(teile):
            werte, verloren = geraet.rechne(
                saal, teil, auftraege, baender, kurve.shape[1],
                lambda anteil, nr=nr: fortschritt((nr + anteil) / len(teile)),
            )  # fmt: skip
            neu.append(werte)
    except Fehlt:
        raise
    except Exception as fehler:  # Speicher voll, Treiber abgestuerzt, Text nicht uebersetzbar
        raise Fehlt(f"{type(fehler).__name__}: {fehler}") from fehler

    def trage_ein(paar):
        teil, werte = paar
        for i in range(teil.start, teil.stop, 64):
            j = min(i + 64, teil.stop)
            for nr, ziel in enumerate((kurve, seitlich)[: len(werte)]):
                ziel[i:j, :, baender] += werte[nr, i - teil.start : j - teil.start]

    def stuecke():
        for teil, werte in zip(teile, neu, strict=True):
            for i in range(teil.start, teil.stop, 256):
                j = min(i + 256, teil.stop)
                yield slice(i, j), werte[:, i - teil.start : j - teil.start]

    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        list(pool.map(trage_ein, stuecke()))
    return verloren


def melde_ausfall(fehler: Fehlt):
    """Nur wenn die Karte ausdruecklich verlangt war oder beim Rechnen ausfiel."""
    if wahl() == "an" or _hat_adapter():
        warnings.warn(f"Die Grafikkarte rechnet nicht mit, der Prozessor übernimmt ({fehler})",
                      stacklevel=3)  # fmt: skip


def _hat_adapter() -> bool:
    try:
        karte()
    except Fehlt:
        return False
    return True


class _Geraet:
    """Verbindung zur Karte und die uebersetzten Programme."""

    def __init__(self, ohne_kommazahlen: bool = False, adapter=None):
        """ohne_kommazahlen: Ersatzweg fuer Karten, die nur ganze Zahlen unteilbar addieren."""
        import wgpu

        adapter = adapter or _adapter(wahl() == "an")
        self.wgpu, eigenschaft = wgpu, "shader-float32-atomic"
        self.direkt = eigenschaft in adapter.features and not ohne_kommazahlen
        grenzen = ("max-buffer-size", "max-storage-buffer-binding-size",
                   "max-storage-buffers-per-shader-stage")  # fmt: skip
        grenzen = {g: adapter.limits[g] for g in grenzen}
        self.geraet = adapter.request_device_sync(
            required_features=[eigenschaft] if self.direkt else [], required_limits=grenzen
        )
        self.groesste_bindung = min(grenzen["max-buffer-size"],
                                    grenzen["max-storage-buffer-binding-size"])  # fmt: skip
        self.runden = RUNDEN
        self._programme = {}

    def puffer(self, werte: np.ndarray, art: int = 0):
        nutzung = self.wgpu.BufferUsage
        return self.geraet.create_buffer_with_data(
            data=np.ascontiguousarray(werte), usage=art or nutzung.STORAGE | nutzung.COPY_DST
        )

    def programm(self, b: int, f: int, p: int, bk: int, seitlich: bool):
        if (b, f, p, bk, seitlich) not in self._programme:
            art = "f32" if self.direkt else "u32"
            text = (
                f"const B = {b}u; const F = {f}u; const P = {p}u; const BK = {bk}u;\n"
                f"const SEITLICH = {str(seitlich).lower()};\n"
                + (_DIREKT if self.direkt else _ERSATZ)
                + SCHATTIERER.read_text(encoding="utf-8").replace("WERT", art)
            )
            modul = self.geraet.create_shader_module(code=text)
            self._programme[b, f, p, bk, seitlich] = self.geraet.create_compute_pipeline(
                layout="auto", compute={"module": modul, "entry_point": "main"}
            )
        return self._programme[b, f, p, bk, seitlich]

    def rechne(self, saal: Saal, teil: slice, auftraege, baender, schritte: int, fortschritt):
        """Kurven (1 oder 2, P, T, B) der Plaetze in teil und die Zahl verlorener Strahlen."""
        nutzung = self.wgpu.BufferUsage
        quer = saal.querachse is not None
        punkte, r = saal.punkte_m[teil] - saal.mitte_m, saal.radius_m
        form = (2 if quer else 1, len(punkte), schritte, len(baender))
        kurven = self.geraet.create_buffer(
            size=int(np.prod(form)) * 4, usage=nutzung.STORAGE | nutzung.COPY_SRC
        )
        knoten, dreiecke = _baum(saal)
        geordnet, zellen, (zx, zy) = _raster(punkte, r)
        pendel = saal.pendel.astype(np.int32) if len(saal.pendel) else np.zeros(1, np.int32)
        achsen = np.zeros((len(punkte), 4), np.float32)
        if quer:
            achsen[:, :3] = saal.querachse[teil]
        fest = {1: dreiecke, 3: pendel, 4: geordnet, 5: zellen, 11: knoten, 13: achsen}
        fest = {nr: self.puffer(werte) for nr, werte in fest.items()}
        zaehler = self.puffer(
            np.zeros(2, np.uint32), nutzung.STORAGE | nutzung.COPY_DST | nutzung.COPY_SRC
        )
        c, dt = saal.schallgeschwindigkeit_m_s, saal.aufloesung_s
        verloren, erledigt = 0, 0
        gesamt = sum(len(a.ort_m) for a in auftraege)
        for a in auftraege:
            b, f = len(a.baender), len(a.streugrad)
            programm = self.programm(b, f, len(saal.pendel), len(baender), quer)
            gewichte = np.ones((2, f, b)) if a.gewichte is None else a.gewichte
            stoff = [a.streugrad[:, None], *((1 - a.absorption) * gewichte)]
            je_auftrag = {
                2: np.concatenate(stoff, axis=1).astype(np.float32),
                6: (-a.daempfung_db_m * np.log(10) / 10).astype(np.float32),
                12: np.searchsorted(baender, a.baender).astype(np.uint32),
            }
            je_auftrag = {nr: self.puffer(werte) for nr, werte in je_auftrag.items()}
            strahlen = _strahlen(a, saal, len(saal.pendel))
            werte = np.zeros(1, _WERTE)
            werte["schritte"], werte["knoten"], werte["plaetze"] = (
                schritte,
                len(knoten),
                len(punkte),
            )
            werte["spiegelordnung"], werte["pendel_ab"] = (
                saal.spiegelordnung, saal.pendel_ab_ordnung,
            )  # fmt: skip
            werte["zellen_x"], werte["zellen_y"], werte["zelle_m"] = zx, zy, ZELLE_M
            werte["radius"], werte["volumen"] = r, 4 / 3 * np.pi * r**3
            werte["max_weg"], werte["start_s"] = (schritte * dt - a.start_s) * c, a.start_s
            werte["je_schritt"], werte["zeit_je_m"] = 1 / dt, 1 / c
            werte["unten"][0, :3] = punkte.min(axis=0) - r
            werte["oben"][0, :3] = punkte.max(axis=0) + r
            for i in range(0, len(strahlen), STRAHLEN_JE_AUFRUF):
                teilstrahlen = strahlen[i : i + STRAHLEN_JE_AUFRUF]
                werte["strahlen"] = len(teilstrahlen)
                anfang = a.energie[i : i + STRAHLEN_JE_AUFRUF].astype(np.float32)
                eigen = {7: self.puffer(anfang), 8: self.puffer(teilstrahlen)}
                alle = {**fest, **je_auftrag, **eigen, 9: kurven, 10: zaehler}
                verloren += self._bis_zum_ende(programm, alle, werte, zaehler)
                erledigt += len(teilstrahlen)
                fortschritt(erledigt / gesamt)
        ergebnis = np.frombuffer(self.geraet.queue.read_buffer(kurven), np.float32).reshape(form)
        kurven.destroy()
        if not np.isfinite(ergebnis.sum(dtype=float)):
            raise Fehlt("Die Karte liefert ungültige Zahlen")
        return ergebnis, verloren

    def _bis_zum_ende(self, programm, puffer: dict, werte: np.ndarray, zaehler) -> int:
        """Ruft das Programm, bis alle Strahlen fertig sind, je Aufruf `runden` Reflexionen weit."""
        verloren, laufend, reihe = 0, 1, self.geraet.queue
        runden, erster = self.runden, True
        while laufend:
            werte["runden"] = runden
            angaben = self.puffer(werte, self.wgpu.BufferUsage.UNIFORM)
            gruppe = self.geraet.create_bind_group(
                layout=programm.get_bind_group_layout(0),
                entries=[{"binding": nr, "resource": {"buffer": p}}
                         for nr, p in sorted({**puffer, 0: angaben}.items())],
            )  # fmt: skip
            beginn = time.perf_counter()
            reihe.write_buffer(zaehler, 0, np.zeros(2, np.uint32))
            befehle = self.geraet.create_command_encoder()
            lauf = befehle.begin_compute_pass()
            lauf.set_pipeline(programm)
            lauf.set_bind_group(0, gruppe)
            lauf.dispatch_workgroups(-(-int(werte["strahlen"][0]) // 64))
            lauf.end()
            reihe.submit([befehle.finish()])
            laufend, weg = map(int, np.frombuffer(reihe.read_buffer(zaehler), np.uint32))
            verloren += weg
            dauer = time.perf_counter() - beginn
            if dauer < AUFRUF_S[0]:  # gegen Ende laufen nur noch wenige Strahlen
                runden *= 2
            elif dauer > AUFRUF_S[1]:
                runden = max(1, runden // 2)
            if erster:  # so viele vertraegt der naechste Block mit lauter frischen Strahlen
                self.runden, erster = runden, False
        return verloren


_DIREKT = "fn addiere(i: u32, wert: f32) { atomicAdd(&kurve[i], wert); }\n"
_ERSATZ = """fn addiere(i: u32, wert: f32) {
  var alt = atomicLoad(&kurve[i]);
  loop {
    let r = atomicCompareExchangeWeak(&kurve[i], alt, bitcast<u32>(bitcast<f32>(alt) + wert));
    if (r.exchanged) { break; }
    alt = r.old_value;
  }
}
"""
# Wie `Werte` in strahlen.wgsl
_WERTE = np.dtype(
    [(n, "u4") for n in ("schritte", "strahlen", "knoten")]
    + [("spiegelordnung", "i4"), ("pendel_ab", "i4")]
    + [(n, "u4") for n in ("plaetze", "runden", "zellen_x", "zellen_y")]
    + [(n, "f4") for n in ("zelle_m", "radius", "volumen", "max_weg", "start_s", "je_schritt",
                           "zeit_je_m")]
    + [("unten", "f4", 4), ("oben", "f4", 4)]
)  # fmt: skip


def _strahlen(a: Auftrag, saal: Saal, paare: int) -> np.ndarray:
    """Zustand der Strahlen am Start, wie `Strahl` in strahlen.wgsl."""
    felder = [("ort", "f4", 3), ("weg", "f4"), ("richtung", "f4", 3), ("spiegel", "i4"),
              ("zufall", "u4"), ("zahl", "u4"), ("lebt", "u4"), ("fuell", "u4"),
              ("ausser", "i4", max(paare, 1)), ("energie", "f4", len(a.baender))]  # fmt: skip
    if rest := -np.dtype(felder).itemsize % 16:
        felder.append(("ende", f"V{rest}"))
    strahlen = np.zeros(len(a.ort_m), felder)
    strahlen["ort"], strahlen["richtung"] = a.ort_m - saal.mitte_m, a.richtung
    strahlen["energie"], strahlen["lebt"] = a.energie, 1
    zufall = np.random.default_rng(a.startwert)
    strahlen["zufall"] = zufall.integers(2**32, size=len(strahlen), dtype=np.uint32)
    return strahlen


def _als_f32(nummern) -> np.ndarray:
    """Ganze Zahlen, deren Bits in einem Feld aus Kommazahlen stehen."""
    return np.asarray(nummern, dtype=np.uint32).view(np.float32)


def _baum(saal: Saal) -> tuple[np.ndarray, np.ndarray]:
    """Huellquader (K, 2, 4) in der Folge des Durchlaufs und Dreiecke (D, 4, 4) dazu.

    Jeder Knoten nennt den, mit dem es weitergeht, wenn der Strahl ihn verfehlt; so kommt die Karte
    ohne Stapel aus. Zu einem Dreieck gehoeren Ecke und Nummer der Flaeche, zwei Richtungen, mit
    denen das Skalarprodukt gleich die Lage im Dreieck ergibt, und die Normale.
    """
    ecken = saal.dreiecke_m - saal.mitte_m
    a = ecken[:, 0]
    u, v = ecken[:, 1] - a, ecken[:, 2] - a
    kreuz = np.cross(u, v)
    ok = np.linalg.norm(kreuz, axis=1) > 1e-9
    ecken, a, u, v, kreuz, nummer = (x[ok] for x in (ecken, a, u, v, kreuz, saal.flaeche))
    quadrat = np.sum(kreuz**2, axis=1, keepdims=True)
    netz = np.zeros((len(a), 4, 4), np.float32)
    netz[:, 0, :3], netz[:, 0, 3] = a, _als_f32(nummer)
    netz[:, 1, :3], netz[:, 2, :3] = np.cross(v, kreuz) / quadrat, np.cross(kreuz, u) / quadrat
    netz[:, 3, :3] = saal.normalen[nummer]
    unten, oben = ecken.min(axis=1) - 2e-3, ecken.max(axis=1) + 2e-3
    mitten, folge, knoten = (unten + oben) / 2, [], []

    offen = [np.arange(len(a))]  # hinten der naechste; Zahlen schliessen einen Knoten ab
    while offen:
        eintrag = offen.pop()
        if isinstance(eintrag, int):
            knoten[eintrag][2] = len(knoten)
            continue
        kasten = unten[eintrag].min(axis=0), oben[eintrag].max(axis=0)
        offen.append(len(knoten))
        if len(eintrag) <= BLATT:
            knoten.append([*kasten, 0, len(folge) * 8 + len(eintrag)])
            folge.extend(eintrag)
            continue
        knoten.append([*kasten, 0, 0])
        achse = np.argmax(np.ptp(mitten[eintrag], axis=0))
        geordnet = eintrag[np.argsort(mitten[eintrag, achse], kind="stable")]
        offen += [geordnet[len(geordnet) // 2 :], geordnet[: len(geordnet) // 2]]
    baum = np.zeros((len(knoten), 2, 4), np.float32)
    baum[:, 0, :3], baum[:, 1, :3] = (np.array([k[i] for k in knoten]) for i in (0, 1))
    baum[:, 0, 3], baum[:, 1, 3] = (_als_f32([k[i] for k in knoten]) for i in (2, 3))
    return baum, netz[folge]


def _raster(punkte: np.ndarray, radius: float):
    """Plaetze (P, 4) nach waagrechten Zellen geordnet mit ihrer Nummer, Anfang je Zelle, Zellen."""
    unten = punkte.min(axis=0) - radius
    zahl = np.floor((np.ptp(punkte, axis=0)[:2] + 2 * radius) / ZELLE_M).astype(int) + 1
    ort = ((punkte - unten)[:, :2] / ZELLE_M).astype(int)
    zelle = ort[:, 1] * zahl[0] + ort[:, 0]
    folge = np.argsort(zelle, kind="stable")
    geordnet = np.zeros((len(punkte), 4), np.float32)
    geordnet[:, :3], geordnet[:, 3] = punkte[folge], _als_f32(folge)
    anfang = np.searchsorted(zelle[folge], np.arange(zahl.prod() + 1)).astype(np.uint32)
    return geordnet, anfang, zahl


def _probe(geraet: _Geraet):
    """Vergleicht die Karte an einem kleinen Raum mit dem Prozessor.

    Ein fehlerhafter Treiber soll auffallen und keine falschen Kennwerte liefern. Die Flaechen
    streuen nicht, beide Wege rechnen also dasselbe.
    """
    from akufora.geometrie import Material, quader

    raum = quader(7, 5, 3, Material("Probe", 0.2))
    n = 512
    z = 1 - (2 * np.arange(n) + 1) / n
    winkel, r = np.pi * (3 - np.sqrt(5)) * np.arange(n), np.sqrt(1 - z**2)
    richtung = np.stack([r * np.cos(winkel), r * np.sin(winkel), z], axis=1)
    punkte = np.array([[2.0, 2.0, 1.5], [5.0, 3.0, 1.2]])
    gemeinsam = dict(punkte_m=punkte, querachse=None, pendel=np.empty((0, 6), np.int16),
                     radius_m=1.0, schallgeschwindigkeit_m_s=343.0, aufloesung_s=0.01,
                     spiegelordnung=-1, pendel_ab_ordnung=0)  # fmt: skip
    eigen = dict(ort_m=np.tile([3.1, 1.7, 1.3], (n, 1)), richtung=richtung, energie=np.ones((n, 2)),
                 absorption=np.tile([0.1, 0.4], (6, 1)), streugrad=np.zeros(6), gewichte=None,
                 daempfung_db_m=np.array([0.0, 0.02]), baender=np.arange(2), start_s=0.0,
                 startwert=1)  # fmt: skip
    soll = np.zeros((2, 10, 2))
    raum._kern.verfolge(**gemeinsam, **eigen, kurve=soll, seitlich=None, threads=1,
                        fortschritt=lambda fertig: None)  # fmt: skip
    saal = Saal.aus(raum, **gemeinsam)
    auftrag = Auftrag(**eigen)
    ist, _ = geraet.rechne(saal, slice(0, 2), [auftrag], np.arange(2), 10, lambda anteil: None)
    if np.abs(ist[0].sum(axis=1) / soll.sum(axis=1) - 1).max() > GLEICH_GENAU:
        raise Fehlt("Die Probe ergibt auf der Karte andere Werte als auf dem Prozessor")
