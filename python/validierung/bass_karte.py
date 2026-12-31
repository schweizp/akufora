# SPDX-License-Identifier: GPL-3.0-or-later
"""Bassrechnung (FDTD) auf der Grafikkarte messen und mit dem Rechenkern vergleichen.

Aufruf: python validierung/bass_karte.py [Volumen in m3 ...] (ohne Angabe 3000 und 12000)

Ein Versuch: Akufora selbst rechnet den Bass auf dem Prozessor, siehe docs/rechenkern.md. Ausgegeben
werden Karte, Millisekunden je Zeitschritt und die groesste Abweichung vom Kern, bezogen auf den
hoechsten Druck. Dauert je nach Rechner 10 s bis 2 min; andere Programme vorher schliessen.
Eine Datei ohne Zubehoer; sie braucht nur Akufora mit wgpu und fuer den Vergleich den Kern.
"""

import platform
import sys
import time

import numpy as np

from akufora import fdtd, gpu, kern
from akufora.baukasten import Dach, Saal
from akufora.geometrie import Material

SCHRITTE = 512  # je Messung
MESSUNGEN = 5  # der Median zaehlt; eine weitere davor waermt auf
AUFRUF_S = 0.05, 0.2  # so lange soll ein Aufruf dauern, siehe gpu.AUFRUF_S

SCHATTIERER = """
struct Werte {
  form: vec3u, empfaenger: u32,
  quadrat: vec3f, geschnittene: u32,
  seiten: u32, wandzellen: u32, quellen: u32,
};
struct Stoff { zahl: u32, filter_ab: u32, zustand_ab: u32, abstand: u32 };
struct Seite { zelle: u32, faktor: f32, lage: u32 };  // lage: Stoff in den oberen 8 Bit, Rang darin

@group(0) @binding(0) var<uniform> w: Werte;
@group(0) @binding(1) var<storage, read_write> p: array<f32>;  // p(n)
@group(0) @binding(2) var<storage, read_write> ziel: array<f32>;  // erst p(n-1), dann p(n+1)
@group(0) @binding(3) var<storage, read_write> schritt: array<u32>;
@group(0) @binding(4) var<storage, read> stoffnummer: array<u32>;  // BITS je Zelle; 0: leer
@group(0) @binding(5) var<storage, read> paare: array<vec2f>;  // k und wand je Nummer
@group(0) @binding(6) var<storage, read> empfangszellen: array<u32>;
@group(0) @binding(7) var<storage, read_write> druck: array<f32>;
@group(0) @binding(8) var<storage, read> geschnitten: array<u32>;
@group(0) @binding(9) var<storage, read> gewichte: array<f32>;  // je Zelle 6 Nachbarn und zeit
@group(0) @binding(10) var<storage, read> stoffe: array<Stoff>;
@group(0) @binding(11) var<storage, read> filter_: array<vec4f>;  // a1, a2, b1, b2
@group(0) @binding(12) var<storage, read> seiten: array<Seite>;
@group(0) @binding(13) var<storage, read_write> w1: array<f32>;
@group(0) @binding(14) var<storage, read_write> w2: array<f32>;
@group(0) @binding(15) var<storage, read_write> bremse_: array<f32>;
@group(0) @binding(16) var<storage, read> seiten_ab: array<u32>;  // je Wandzelle, eine mehr
@group(0) @binding(17) var<storage, read> wandzellen: array<u32>;
@group(0) @binding(18) var<storage, read> quellzellen: array<u32>;
@group(0) @binding(19) var<storage, read> anregung: array<f32>;

fn nummer(g: vec3u) -> u32 { return g.x + g.y * 65536u; }

@compute @workgroup_size(256)
fn empfange(@builtin(global_invocation_id) g: vec3u) {
  let i = nummer(g);
  if (i < w.empfaenger) { druck[schritt[0] * w.empfaenger + i] = p[empfangszellen[i]]; }
}

// Resonanzkreise auf den Stand zwischen p(n-1) und p(n). Gebraucht wird nur die Aenderung ihrer
// Summe h; sie folgt aus den Zustaenden, h selbst muss niemand speichern
@compute @workgroup_size(256)
fn schwinge(@builtin(global_invocation_id) g: vec3u) {
  let i = nummer(g);
  if (i >= w.seiten) { return; }
  let s = seiten[i];
  let q = (p[s.zelle] + ziel[s.zelle]) * 0.5;
  let stoff = stoffe[s.lage >> 24u];
  var j = stoff.zustand_ab + (s.lage & 0xffffffu);
  var summe = 0.0;
  for (var k = stoff.filter_ab; k < stoff.filter_ab + stoff.zahl; k++) {
    let f = filter_[k];
    let v1 = w1[j];
    let v2 = w2[j];
    let wert = q - f.y * v2 - f.x * v1;
    w2[j] = wert;
    summe += f.z * (wert - v1) + f.w * (v1 - v2);
    j += stoff.abstand;
  }
  bremse_[i] = s.faktor * summe;
}

@compute @workgroup_size(64, 4, 1)
fn rechne_luft(@builtin(global_invocation_id) g: vec3u) {
  // x, y und z des Aufrufs sind z, y und x im Raum: z liegt im Speicher nebeneinander
  let ort = g + vec3u(1u);
  if (ort.x >= w.form.z - 1u || ort.y >= w.form.y - 1u || ort.z >= w.form.x - 1u) { return; }
  let sy = w.form.z;
  let sx = w.form.y * w.form.z;
  let i = ort.z * sx + ort.y * sy + ort.x;
  let nr = extractBits(stoffnummer[i / (32u / BITS)], BITS * (i % (32u / BITS)), BITS);
  if (nr == 0u) { return; }
  let stoff = paare[nr];
  let mitte = p[i];
  let doppelt = mitte + mitte;
  let alt = ziel[i];
  var s = mitte * stoff.y;
  s += (p[i - sx] + p[i + sx] - doppelt) * w.quadrat.x;
  s += (p[i - sy] + p[i + sy] - doppelt) * w.quadrat.y;
  s += (p[i - 1u] + p[i + 1u] - doppelt) * w.quadrat.z;
  let t = mitte - alt;
  s += t;
  s += t;
  ziel[i] = alt + s * stoff.x;
}

@compute @workgroup_size(256)
fn rechne_geschnittene(@builtin(global_invocation_id) g: vec3u) {
  let nr = nummer(g);
  if (nr >= w.geschnittene) { return; }
  let sy = w.form.z;
  let sx = w.form.y * w.form.z;
  let i = geschnitten[nr];
  let j = nr * 7u;
  let mitte = p[i];
  let alt = ziel[i];
  var wert = (mitte - alt) * gewichte[j + 6u];
  wert += (p[i - sx] - mitte) * gewichte[j] + (p[i + sx] - mitte) * gewichte[j + 1u];
  wert += (p[i - sy] - mitte) * gewichte[j + 2u] + (p[i + sy] - mitte) * gewichte[j + 3u];
  wert += (p[i - 1u] - mitte) * gewichte[j + 4u] + (p[i + 1u] - mitte) * gewichte[j + 5u];
  ziel[i] = alt + wert;
}

// Zellen in Ecken haben mehrere Seiten; seiten ist deshalb nach Zellen geordnet
@compute @workgroup_size(256)
fn bremse(@builtin(global_invocation_id) g: vec3u) {
  let nr = nummer(g);
  if (nr >= w.wandzellen) { return; }
  var summe = 0.0;
  for (var i = seiten_ab[nr]; i < seiten_ab[nr + 1u]; i++) { summe += bremse_[i]; }
  ziel[wandzellen[nr]] -= summe;
}

@compute @workgroup_size(256)
fn rege_an(@builtin(global_invocation_id) g: vec3u) {
  let i = nummer(g);
  if (i < w.quellen) { ziel[quellzellen[i]] += anregung[schritt[0] * w.quellen + i]; }
}

@compute @workgroup_size(1)
fn zaehle() { schritt[0] += 1u; }
"""
# Programme in der Folge eines Zeitschritts und die Puffer, die sie brauchen
PROGRAMME = {
    "empfange": (0, 1, 3, 6, 7),
    "schwinge": (0, 1, 2, 10, 11, 12, 13, 14, 15),
    "rechne_luft": (0, 1, 2, 4, 5),
    "rechne_geschnittene": (0, 1, 2, 8, 9),
    "bremse": (0, 2, 15, 16, 17),
    "rege_an": (0, 2, 3, 18, 19),
    "zaehle": (3,),
}
WERTE = np.dtype(
    [("form", "u4", 3), ("empfaenger", "u4"), ("quadrat", "f4", 3)]
    + [(n, "u4") for n in ("geschnittene", "seiten", "wandzellen", "quellen", "leer")]
)
SEITE = np.dtype([("zelle", "u4"), ("faktor", "f4"), ("lage", "u4")])


class Karte:
    """Zeitschritte wie `kern.modul.Wellenrechnung32`, ohne Schwinger. Angaben wie dort."""

    def __init__(self, adapter, aufbau, kreise, quellzellen, empfangszellen):
        import wgpu

        self.nutzung = wgpu.BufferUsage
        namen = ("max-buffer-size", "max-storage-buffer-binding-size",
                 "max-storage-buffers-per-shader-stage")  # fmt: skip
        self.geraet = adapter.request_device_sync(
            required_limits={n: adapter.limits[n] for n in namen}
        )
        nummern, paare = _paare(aufbau.k, aufbau.wand)
        seiten, stoffe, filter_, self.zustaende_zahl = _seiten(kreise)
        wandzellen, anfang = np.unique(seiten["zelle"], return_index=True)
        werte = np.zeros(1, WERTE)
        werte["form"], werte["quadrat"] = aufbau.form, aufbau.quadrat
        zahl = {
            "empfaenger": len(empfangszellen), "geschnittene": len(aufbau.geschnitten),
            "seiten": len(seiten), "wandzellen": len(wandzellen), "quellen": len(quellzellen),
        }  # fmt: skip
        for name, n in zahl.items():
            werte[name] = n
        self.zahl, self.bits = zahl, 8 * nummern.itemsize
        self.zellen = len(aufbau.k)
        self.luftzellen = np.count_nonzero(aufbau.k)
        gewichte = np.concatenate([aufbau.nachbarn, aufbau.zeit[None]]).T
        felder = [np.zeros(self.zellen, np.float32)] * 2
        zustaende = [np.zeros(self.zustaende_zahl, np.float32)] * 2
        self.felder = [self.puffer(f) for f in felder]
        self.zustaende = [self.puffer(z) for z in zustaende]
        self.fest = {
            0: self.puffer(werte, self.nutzung.UNIFORM), 3: self.puffer(np.zeros(1, np.uint32)),
            4: self.puffer(nummern), 5: self.puffer(paare),
            6: self.puffer(np.asarray(empfangszellen, np.uint32)),
            8: self.puffer(aufbau.geschnitten.astype(np.uint32)),
            9: self.puffer(gewichte.astype(np.float32)), 10: self.puffer(stoffe),
            11: self.puffer(filter_), 12: self.puffer(seiten),
            15: self.puffer(np.zeros(len(seiten), np.float32)),
            16: self.puffer(np.append(anfang, len(seiten)).astype(np.uint32)),
            17: self.puffer(wandzellen),
            18: self.puffer(np.asarray(quellzellen, np.uint32)),
        }  # fmt: skip
        modul = self.geraet.create_shader_module(code=f"const BITS = {self.bits}u;\n" + SCHATTIERER)
        z, y, x = (int(n) - 2 for n in reversed(aufbau.form))
        je_programm = dict(
            empfange=zahl["empfaenger"], schwinge=zahl["seiten"],
            rechne_geschnittene=zahl["geschnittene"], bremse=zahl["wandzellen"],
            rege_an=zahl["quellen"], zaehle=1,
        )  # fmt: skip
        self.folge = []
        for name in PROGRAMME:
            gruppen = (-(-z // 64), -(-y // 4), x)
            if name != "rechne_luft":
                n = -(-je_programm[name] // 256)
                gruppen = (min(n, 256), -(-n // 256), 1)
            if min(gruppen) > 0:
                programm = self.geraet.create_compute_pipeline(
                    layout="auto", compute={"module": modul, "entry_point": name}
                )
                self.folge.append((name, programm, gruppen))
        self.stand, self.je_aufruf = 0, 4

    def puffer(self, werte: np.ndarray, art: int = 0):
        rest = -werte.nbytes % 4 or (0 if werte.nbytes else 48)
        daten = werte.tobytes() + bytes(rest)  # ein leerer Puffer ist nicht erlaubt
        n = self.nutzung
        return self.geraet.create_buffer_with_data(
            data=daten, usage=art or n.STORAGE | n.COPY_DST | n.COPY_SRC
        )

    def rechne(self, anregung: np.ndarray) -> np.ndarray:
        """anregung (Schritte, Quellzellen); Druck der Empfangszellen vor jedem Schritt."""
        schritte, form = len(anregung), (len(anregung), self.zahl["empfaenger"])
        reihe, zaehler = self.geraet.queue, self.fest[3]
        druck = self.puffer(np.zeros(form, np.float32))
        fest = {**self.fest, 7: druck, 19: self.puffer(anregung.astype(np.float32))}
        reihe.write_buffer(zaehler, 0, np.zeros(1, np.uint32))
        bindungen = []
        for r in range(2):
            alle = {**fest, 1: self.felder[r], 2: self.felder[1 - r],
                    13: self.zustaende[r], 14: self.zustaende[1 - r]}  # fmt: skip
            bindungen.append([
                self.geraet.create_bind_group(
                    layout=programm.get_bind_group_layout(0),
                    entries=[{"binding": b, "resource": {"buffer": alle[b]}}
                             for b in PROGRAMME[name]],
                )
                for name, programm, _ in self.folge
            ])  # fmt: skip
        fertig = 0
        while fertig < schritte:
            jetzt = min(self.je_aufruf, schritte - fertig)
            beginn = time.perf_counter()
            befehle = self.geraet.create_command_encoder()
            lauf = befehle.begin_compute_pass()
            for _ in range(jetzt):
                for (_, programm, gruppen), bindung in zip(
                    self.folge, bindungen[self.stand % 2], strict=True
                ):
                    lauf.set_pipeline(programm)
                    lauf.set_bind_group(0, bindung)
                    lauf.dispatch_workgroups(*gruppen)
                self.stand += 1
            lauf.end()
            reihe.submit([befehle.finish()])
            reihe.read_buffer(zaehler)  # wartet auf die Karte
            fertig += jetzt
            dauer = time.perf_counter() - beginn
            if dauer < AUFRUF_S[0] and jetzt == self.je_aufruf:
                self.je_aufruf *= 2
            elif dauer > AUFRUF_S[1]:
                self.je_aufruf = max(1, self.je_aufruf // 2)
        return np.frombuffer(reihe.read_buffer(druck), np.float32).reshape(form)

    def byte_je_schritt(self) -> dict[str, float]:
        """Gelesene und geschriebene Byte je Teil; jeder Wert zaehlt je Programm einmal.

        Nachbarzellen kommen im besten Fall aus dem Cache der Karte und zaehlen nicht mit.
        """
        z = self.zahl
        return {
            "Luft": self.zellen * self.bits / 8 + self.luftzellen * 12,
            "geschnittene Zellen": z["geschnittene"] * (4 + 28 + 12),
            "Resonanzkreise der Waende": z["seiten"] * (12 + 8 + 4) + self.zustaende_zahl * 12,
            "Bremsen an den Waenden": z["wandzellen"] * (8 + 8) + z["seiten"] * 4,
        }


def _paare(k: np.ndarray, wand: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nummer je Zelle und dazu k und wand; Nummer 0 sind Zellen, die nicht dazugehoeren."""
    beide = np.stack([k, np.where(k == 0, 0, wand)], axis=1).astype(np.float32)
    einzeln, nummern = np.unique(beide.view(np.uint64).ravel(), return_inverse=True)
    if einzeln[0] != 0:
        einzeln, nummern = np.append(np.uint64(0), einzeln), nummern + 1
    art = np.min_scalar_type(len(einzeln) - 1)
    return nummern.astype(art), einzeln.view(np.float32).reshape(-1, 2)


def _seiten(kreise) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """Wandseiten nach Zellen geordnet, Stoffe, ihre Filter und die Zahl der Zustaende.

    Die Zustaende eines Stoffs liegen je Kreis nebeneinander, in der Folge der Seiten.
    """
    if len(kreise) > 256 or any(len(k[0]) >= 1 << 24 for k in kreise):
        raise ValueError("Zu viele Materialien oder Wandseiten")
    seiten, stoffe, filter_, zustand, kreis = [], [], [], 0, 0
    for nr, (zellen, faktor, *koeffizienten) in enumerate(kreise):
        folge = np.argsort(zellen, kind="stable")
        teil = np.zeros(len(zellen), SEITE)
        teil["zelle"], teil["faktor"] = zellen[folge], faktor[folge]
        teil["lage"] = (nr << 24) + np.arange(len(zellen))
        zahl = len(koeffizienten[0])
        seiten.append(teil)
        stoffe.append((zahl, kreis, zustand, len(zellen)))
        filter_.append(np.stack(koeffizienten, axis=1).astype(np.float32))
        zustand, kreis = zustand + zahl * len(zellen), kreis + zahl
    if not seiten:
        return np.zeros(0, SEITE), np.zeros(0, np.uint32), np.zeros(0, np.float32), 0
    alle = np.concatenate(seiten)
    alle = alle[np.argsort(alle["zelle"], kind="stable")]
    return alle, np.array(stoffe, np.uint32), np.concatenate(filter_), zustand


def saal(volumen_m3: float):
    """Faecherfoermiger Saal mit Satteldach, Buehne und Rang wie in fdtd_aufwand.py."""

    def verlauf(tief, hoch):
        return tuple(np.linspace(tief, hoch, 28))

    putz = Material("Putz", verlauf(0.02, 0.05), 0.1)
    holz = Material("Holz", verlauf(0.25, 0.08), 0.1)
    teppich = Material("Teppich", verlauf(0.03, 0.4), 0.1)
    s = (volumen_m3 / 12000) ** (1 / 3)
    umriss = np.array([(0, 6), (40, 0), (40, 34), (0, 28)]) * s
    bau = Saal(umriss, Dach(9 * s, 13 * s), teppich, putz, holz)
    bau.buehne(np.array([(0.5, 8), (8, 8), (8, 26), (0.5, 26)]) * s, 1.0, holz)
    rang = np.array([(32, 2), (39, 2), (39, 32), (32, 32)]) * s
    bau.rang("Rang", rang, (4 * s, 5 * s), 0.3, putz, teppich)
    return bau.raum()


def aufgabe(volumen_m3: float):
    """Raum, die Angaben fuer `fdtd._im_kern` und die Anregung (SCHRITTE, Quellzellen)."""
    raum, halt = saal(volumen_m3), {}
    mitte = np.mean([f.ecken_m.mean(axis=0) for f in raum.flaechen], axis=0)

    def merke(*angaben):
        def rechne(anregung):
            halt["anregung"] = anregung
            return np.zeros((len(anregung), len(angaben[4])), np.float32)

        halt["angaben"] = angaben
        return rechne

    vorher = fdtd._im_kern, fdtd._in_python
    fdtd._im_kern = fdtd._in_python = merke
    try:
        rechnung = fdtd._Wellenrechnung(
            raum, mitte + [[1, 1, 0], [-1, 2, 0.5], [3, -2, 0]], 1.0, doppelt=False
        )
        rechnung.schritte = SCHRITTE
        rechnung.antwort(mitte)
    finally:
        fdtd._im_kern, fdtd._in_python = vorher
    return raum, halt["angaben"], halt["anregung"]


def miss(rechne, anregung) -> tuple[float, np.ndarray]:
    """Median in ms je Schritt und der Druck aller Durchgaenge."""
    zeiten, druck = [], []
    for _ in range(1 + MESSUNGEN):
        beginn = time.perf_counter()
        druck.append(rechne(anregung))
        zeiten.append(time.perf_counter() - beginn)
    return 1000 * float(np.median(zeiten[1:])) / len(anregung), np.concatenate(druck)


def main(volumen: list[float]):
    print(f"Rechner: {platform.system()} {platform.release()}, {platform.processor()}")
    adapter = None
    try:
        adapter = gpu._adapter(True)
        i = adapter.info
        print(f"Karte: {i['device']} ({i['adapter_type']}, {i['backend_type']}, "
              f"Treiber {i['description'] or 'unbekannt'})")  # fmt: skip
    except gpu.Fehlt as fehler:
        print(f"Karte: keine ({fehler})")
    print("Kern:", "vorhanden" if kern.modul else "fehlt, deshalb kein Vergleich", flush=True)
    for v in volumen:
        raum, angaben, anregung = aufgabe(v)
        aufbau, kreise, schwinger, quellen, empfaenger = angaben[:5]
        assert not schwinger
        print(f"\n{raum.volumen_m3:.0f} m3, {len(aufbau.k) / 1e6:.2f} Mio. Zellen", flush=True)
        soll = ist = None
        if kern.modul:
            zeit, soll = miss(fdtd._im_kern(*angaben[:8]), anregung)  # alle Prozessorkerne
            print(f"  Kern:  {zeit:.3f} ms je Schritt", flush=True)
        if adapter:
            try:
                karte = Karte(adapter, aufbau, kreise.stoffe, quellen, empfaenger)
                zeit, ist = miss(karte.rechne, anregung)
            except Exception as fehler:  # Treiber koennen auf jede Art scheitern
                print(f"  Karte: gescheitert, {type(fehler).__name__}: {fehler}", flush=True)
                continue
            summe = sum(karte.byte_je_schritt().values())
            print(f"  Karte: {zeit:.3f} ms je Schritt, {summe / karte.zellen:.1f} Byte je Zelle "
                  f"und Schritt, {summe / zeit / 1e6:.0f} GB/s")  # fmt: skip
        if soll is not None and ist is not None:
            fehler = np.abs(ist - soll).max() / np.abs(soll).max()
            print(f"  Groesste Abweichung vom Kern: {fehler:.1e} des hoechsten Drucks", flush=True)


if __name__ == "__main__":
    main([float(v) for v in sys.argv[1:]] or [3000.0, 12000.0])
    if getattr(sys, "frozen", False):
        input("\nBitte alles kopieren und zurueckschicken. Eingabetaste schliesst das Fenster.")
