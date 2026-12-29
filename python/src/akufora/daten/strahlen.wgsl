// SPDX-License-Identifier: GPL-3.0-or-later
// Ray Tracing wie in cpp/src/raytracing.cpp, mit einfacher Genauigkeit. gpu.py setzt vor diesen Text
// die Konstanten B (Terzen des Auftrags), F (Flaechen), P (Pendelpaare), BK (Terzen der Kurven),
// SEITLICH und die Funktion addiere.
const EPS = 1e-3; const RAND = vec2f(1e-5, 2e-3);
struct Werte {
  schritte: u32, strahlen: u32, knoten: u32, spiegelordnung: i32,
  pendel_ab: i32, plaetze: u32, runden: u32, zellen_x: u32,
  zellen_y: u32, zelle_m: f32, radius: f32, volumen: f32,
  max_weg: f32, start_s: f32, je_schritt: f32, zeit_je_m: f32,
  unten: vec4f, oben: vec4f,
};
@group(0) @binding(0) var<uniform> w: Werte;
@group(0) @binding(1) var<storage, read> dreieck: array<vec4f>;     // Ecke+Nummer, Kante 1, Kante 2, Normale
@group(0) @binding(2) var<storage, read> stoff: array<f32>;         // je Flaeche: Streugrad, B spiegelnd, B diffus
@group(0) @binding(3) var<storage, read> pendel: array<i32>;        // P * F
@group(0) @binding(4) var<storage, read> punkt: array<vec4f>;       // nach Zellen geordnet, w: Nummer
@group(0) @binding(5) var<storage, read> zelle: array<u32>;         // Anfang je Zelle
@group(0) @binding(6) var<storage, read> abnahme: array<f32>;
@group(0) @binding(7) var<storage, read> anfang: array<f32>;        // Energie am Start, N * B
@group(0) @binding(8) var<storage, read_write> strahl: array<Strahl>;
@group(0) @binding(9) var<storage, read_write> kurve: array<atomic<WERT>>;
@group(0) @binding(10) var<storage, read_write> zaehler: array<atomic<u32>, 2>;  // laufend, verloren
@group(0) @binding(11) var<storage, read> knoten: array<vec4f>;    // je zwei: unten + naechster, oben + Blatt
@group(0) @binding(12) var<storage, read> band: array<u32>;        // Stelle in den Kurven
@group(0) @binding(13) var<storage, read> querachse: array<vec4f>;  // nur mit SEITLICH

struct Strahl { ort: vec3f, weg: f32, richtung: vec3f, spiegel: i32, zufall: u32, zahl: u32, lebt: u32, fuell: u32,
  ausser: array<i32, max(P, 1u)>, energie: array<f32, B> };

var<private> s: Strahl;

fn wuerfle() -> f32 {   // PCG
  s.zufall = s.zufall * 747796405u + 2891336453u;
  let x = ((s.zufall >> ((s.zufall >> 28u) + 4u)) ^ s.zufall) * 277803737u;
  return f32(((x >> 22u) ^ x) >> 8u) * 0x1p-24;
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id: vec3u) {
  if (id.x >= w.strahlen) { return; }
  s = strahl[id.x];
  if (s.lebt == 0u) { return; }
  let erster = id.x * B;
  for (var runde = 0u; runde < w.runden; runde++) {
    var weite = 1e30; var nr = 0u; var normale = vec3f(0); var vorne = false;
    let kehr = 1 / select(s.richtung, vec3f(1e-12), abs(s.richtung) < vec3f(1e-12));
    // Streift ein Strahl eine Flaeche an ihrer Kante, verfehlt er wegen der Rundung manchmal alle;
    // dann zaehlt im zweiten Versuch auch ein Treffer knapp daneben
    for (var versuch = 0; versuch < 2 && !vorne; versuch++) {
    let rand = RAND[versuch]; weite = 1e30;
    var k = 0u;
    while (k < w.knoten) {
      let unten = knoten[2 * k]; let oben = knoten[2 * k + 1];
      let t0 = (unten.xyz - s.ort) * kehr; let t1 = (oben.xyz - s.ort) * kehr;
      let nah = min(t0, t1); let fern = max(t0, t1);
      if (max(max(nah.x, nah.y), max(nah.z, 0)) > min(min(fern.x, fern.y), min(fern.z, weite))) {
        k = bitcast<u32>(unten.w); continue;
      }
      let blatt = bitcast<u32>(oben.w);  // erstes Dreieck * 8 + Zahl, 0 bei einer Verzweigung
      for (var d = blatt / 8; d < blatt / 8 + blatt % 8; d++) {
        let n = dreieck[4 * d + 3].xyz; let steigung = dot(s.richtung, n);
        let a = dreieck[4 * d]; let zu = s.ort - a.xyz; let abstand = dot(zu, n);
        // Rueckseiten zaehlen erst mit Abstand: Der Strahl startet auf einer Flaeche
        let vorn = steigung < 0 && abstand > -EPS;
        if (!vorn && !(steigung > 0 && abstand < -EPS)) { continue; }
        let t = select(-abstand / steigung + EPS, max(abstand, 0) / -steigung, vorn);
        if (t >= weite) { continue; }
        let q = zu + t * s.richtung;
        let u = dot(q, dreieck[4 * d + 1].xyz); let v = dot(q, dreieck[4 * d + 2].xyz);
        if (u >= -rand && v >= -rand && u + v <= 1 + rand) {
          weite = t; nr = bitcast<u32>(a.w); normale = n; vorne = vorn;
        }
      }
      k++;
    }
    }
    var zaehlt = s.spiegel < 0 || s.spiegel > w.spiegelordnung;
    if (zaehlt && P > 0u && s.spiegel >= w.pendel_ab) {
      var kleinst = 1000;
      for (var p = 0u; p < P; p++) { kleinst = min(kleinst, s.ausser[p]); }
      zaehlt = kleinst > 1;
    }
    if (zaehlt) { empfange(min(weite, 1e6)); }
    if (!vorne) { atomicAdd(&zaehler[1], 1u); s.lebt = 0u; break; }

    s.ort += weite * s.richtung; s.weg += weite;
    let basis = nr * (1 + 2 * B);
    let diffus = wuerfle() < stoff[basis];
    let versatz = basis + 1 + select(0u, B, diffus);
    for (var b = 0u; b < B; b++) { s.energie[b] *= stoff[versatz + b]; }
    if (diffus) {
      let z = 2 * wuerfle() - 1; let phi = 6.283185307 * wuerfle();
      let r = sqrt(max(0, 1 - z * z));
      let neu = normale + vec3f(r * cos(phi), r * sin(phi), z);
      s.richtung = select(normale, normalize(neu), dot(neu, neu) > 1e-12);
      s.spiegel = -1;
    } else {
      s.richtung = normalize(s.richtung - 2 * dot(s.richtung, normale) * normale);
      if (s.spiegel >= 0) { s.spiegel++; }
    }
    for (var p = 0u; p < P; p++) { s.ausser[p] = min(s.ausser[p] + pendel[p * F + nr], 1000); }
    s.zahl++;
    if (s.weg >= w.max_weg) { s.lebt = 0u; break; }
    if (s.zahl % 8 == 0) {
      var leise = true;
      for (var b = 0u; b < B; b++) {
        if (s.energie[b] * exp(abnahme[b] * s.weg) > anfang[erster + b] * 1e-8) { leise = false; break; }
      }
      if (leise) { s.lebt = 0u; break; }
    }
  }
  if (s.lebt != 0u) { atomicAdd(&zaehler[0], 1u); }
  strahl[id.x] = s;
}

fn empfange(weite: f32) {
  let o = s.ort - w.unten.xyz; let r = s.richtung; let groesse = w.oben.xyz - w.unten.xyz;
  // Stueck des Strahls im Quader um alle Kugeln
  let kehr = 1 / select(r, vec3f(1e-12), abs(r) < vec3f(1e-12));
  let a = -o * kehr; let b = (groesse - o) * kehr;
  let nah = min(a, b); let fern = max(a, b);
  let t0 = max(max(nah.x, nah.y), max(nah.z, 0)); let t1 = min(min(fern.x, fern.y), min(fern.z, weite));
  if (t0 >= t1) { return; }
  let e0 = o.xy + t0 * r.xy; let e1 = o.xy + t1 * r.xy;
  let laengs_x = abs(r.x) >= abs(r.y);
  // Spalten quer zur Hauptrichtung; je Spalte nur die Zellen in Reichweite
  var h0 = e0; var h1 = e1; var zahl = vec2u(w.zellen_x, w.zellen_y);
  if (!laengs_x) { h0 = e0.yx; h1 = e1.yx; zahl = zahl.yx; }
  if (h0.x > h1.x) { let h = h0; h0 = h1; h1 = h; }
  let steil = select(0.0, (h1.y - h0.y) / (h1.x - h0.x), h1.x - h0.x > 1e-6);
  let R = w.radius; let breit = R * sqrt(1 + steil * steil);
  let i0 = u32(clamp((h0.x - R) / w.zelle_m, 0, f32(zahl.x - 1)));
  let i1 = u32(clamp((h1.x + R) / w.zelle_m, 0, f32(zahl.x - 1)));
  for (var i = i0; i <= i1; i++) {
    let xa = clamp(f32(i) * w.zelle_m, h0.x, h1.x) - h0.x; let xb = clamp(f32(i + 1) * w.zelle_m, h0.x, h1.x) - h0.x;
    let ya = h0.y + steil * xa; let yb = h0.y + steil * xb;
    let j0 = u32(clamp((min(ya, yb) - breit) / w.zelle_m, 0, f32(zahl.y - 1)));
    let j1 = u32(clamp((max(ya, yb) + breit) / w.zelle_m, 0, f32(zahl.y - 1)));
    for (var j = j0; j <= j1; j++) {
      let z = select(i * w.zellen_x + j, j * w.zellen_x + i, laengs_x);
      for (var k = zelle[z]; k < zelle[z + 1]; k++) {
        let p = punkt[k]; let her = p.xyz - s.ort;
        let mitte = dot(her, r); let quer = her - mitte * r;
        let halb2 = R * R - dot(quer, quer);
        if (halb2 <= 0) { continue; }
        let halb = sqrt(halb2);
        let von = max(mitte - halb, 0); let bis = min(mitte + halb, weite);
        let gesamt = s.weg + (von + bis) / 2;
        if (bis <= von || gesamt >= w.max_weg) { continue; }
        let schritt = min(u32((w.start_s + gesamt * w.zeit_je_m) * w.je_schritt), w.schritte - 1);
        let platz = bitcast<u32>(p.w);
        let ziel = (platz * w.schritte + schritt) * BK;
        let anteil = (bis - von) / w.volumen;
        var seite = 0.0;
        if (SEITLICH) { seite = dot(r, querachse[platz].xyz); seite *= seite; }
        for (var c = 0u; c < B; c++) {
          let wert = s.energie[c] * anteil * exp(abnahme[c] * gesamt);
          addiere(ziel + band[c], wert);
          if (SEITLICH) { addiere(w.plaetze * w.schritte * BK + ziel + band[c], wert * seite); }
        }
      }
    }
  }
}
