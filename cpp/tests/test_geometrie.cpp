// SPDX-License-Identifier: GPL-3.0-or-later
// Dieselben Raeume und Sollwerte wie python/tests/test_geometrie.py, dazu Strahlen.
#include "raumakustik/geometrie.hpp"

#include <algorithm>
#include <limits>
#include <numbers>
#include <random>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"

using raumakustik::Polygon;
using raumakustik::Raum;
using raumakustik::Vektor;

namespace {
constexpr double kFrei = std::numeric_limits<double>::infinity();

/// Je Grundrisskante eine Wand, dann Boden und Decke; Grundriss gegen den Uhrzeigersinn.
std::vector<Polygon> extrusion(const std::vector<Vektor>& grundriss, double hoehe, Vektor ort = {}) {
    std::vector<Vektor> unten, oben;
    for (const Vektor& p : grundriss) {
        unten.push_back(p + ort);
        oben.push_back(p + ort + Vektor{0, 0, hoehe});
    }
    std::vector<Polygon> flaechen;
    for (std::size_t i = 0; i < unten.size(); ++i) {
        const std::size_t j = (i + 1) % unten.size();
        flaechen.emplace_back(std::vector<Vektor>{unten[j], unten[i], oben[i], oben[j]});
    }
    flaechen.emplace_back(unten);
    flaechen.emplace_back(std::vector<Vektor>(oben.rbegin(), oben.rend()));
    return flaechen;
}

const std::vector<Vektor> kQuader{{0, 0, 0}, {10, 0, 0}, {10, 8, 0}, {0, 8, 0}};
const std::vector<Vektor> kLForm{{0, 0, 0}, {10, 0, 0}, {10, 4, 0},
                                 {4, 4, 0}, {4, 10, 0}, {0, 10, 0}};  // 64 m^2

void quader() {
    const Raum raum(extrusion(kQuader, 4));
    pruefung::nahe(raum.volumen_m3(), 320, 1e-9, "Quader: Volumen");
    double summe = 0;
    bool innen = true;
    for (const Polygon& f : raum.flaechen()) {
        summe += f.flaeche_m2();
        innen &= f.abstand_m({5, 4, 2}) > 0;
    }
    pruefung::nahe(summe, 304, 1e-9, "Quader: Oberflaeche");
    pruefung::wahr(innen, "Quader: Normalen zeigen nach innen");
}

void konkav() {
    const Raum raum(extrusion(kLForm, 5));
    pruefung::nahe(raum.volumen_m3(), 320, 1e-9, "L-Form: Volumen");
    const Polygon& boden = raum.flaechen()[6];
    pruefung::wahr(boden.enthaelt({2, 2, 0}) && boden.enthaelt({8, 2, 0}) &&
                       boden.enthaelt({2, 8, 0}) && !boden.enthaelt({8, 8, 0}) &&
                       boden.enthaelt({4, 7, 0}) && boden.enthaelt({4, 4, 0}) &&
                       !boden.enthaelt({12, 4, 0}),
                   "L-Form: Punkte im Boden, auf dem Rand und aussen");
}

void ungueltig() {
    using Fehler = std::invalid_argument;
    pruefung::wirft<Fehler>(
        [] { Polygon({{0, 0, 0}, {1, 0, 0}, {1, 1, 0.5}, {0, 1, 0}}); }, "uneben");
    pruefung::wirft<Fehler>([] { Polygon({{0, 0, 0}, {1, 0, 0}, {2, 0, 0}}); }, "ohne Flaeche");
    pruefung::wirft<Fehler>([] { Polygon({{0, 0, 0}, {1, 0, 0}}); }, "zwei Ecken");
    pruefung::wirft<Fehler>([] { Raum({}); }, "Raum ohne Flaechen");
}

void sicht() {
    const Raum raum(extrusion(kLForm, 5));
    const Vektor von{8, 2, 1};
    const std::vector<Vektor> nach{{3, 6, 1}, {1, 2, 1}, {0, 2, 1}, {-1, 2, 1}};
    const std::vector<bool> soll{false, true, true, false};
    bool ok = true;
    for (std::size_t i = 0; i < nach.size(); ++i) {
        ok &= raum.freie_sicht(von, nach[i]) == soll[i];
        ok &= raum.freie_sicht(nach[i], von) == soll[i];
    }
    pruefung::wahr(ok, "Sicht: Nische, Schenkel, Punkt auf und hinter der Wand");
    pruefung::wahr(raum.freie_sicht(von, von), "Sicht: derselbe Punkt");
}

void strahlen(const Vektor& ort, const char* name) {
    const Raum raum(extrusion(kQuader, 4, ort));
    const double w = std::sqrt(0.5);
    const auto boden = raum.naechste_flaeche(ort + Vektor{5, 4, 1.5}, {0, 0, -1});
    const auto schraeg = raum.naechste_flaeche(ort + Vektor{5, 4, 1.5}, {w, 0, -w});
    const auto wand = raum.naechste_flaeche(ort + Vektor{5, 4, 3.5}, {w, 0, -w});
    pruefung::wahr(boden.flaeche == 4 && schraeg.flaeche == 4 && wand.flaeche == 4, name);
    pruefung::nahe(boden.weite_m, 1.5, 1e-9, "Strahl: Entfernung senkrecht");
    pruefung::nahe(schraeg.weite_m, 1.5 / w, 1e-9, "Strahl: Entfernung schraeg");
    // Start auf dem Boden trifft ihn beim Weg nach oben nicht noch einmal
    const auto decke = raum.naechste_flaeche(ort + Vektor{5, 4, 0}, {0, 0, 1});
    pruefung::wahr(decke.flaeche == 5, "Strahl: vom Boden zur Decke");
    // Von aussen zaehlt die Rueckseite als verloren, die Entfernung bleibt bekannt
    const auto aussen = raum.naechste_flaeche(ort + Vektor{-3, 4, 2}, {1, 0, 0});
    pruefung::wahr(aussen.flaeche == -1, "Strahl: Rueckseite");
    pruefung::nahe(aussen.weite_m, 3, 2e-6, "Strahl: Entfernung der Rueckseite");
    const auto weg = raum.naechste_flaeche(ort + Vektor{-3, 4, 2}, {-1, 0, 0});
    pruefung::wahr(weg.flaeche == -1 && weg.weite_m == kFrei, "Strahl: ins Freie");
}

void deckungsgleich() {
    // Zwei gleiche Platten Ruecken an Ruecken und eine doppelte
    const std::vector<Vektor> oben{{0, 0, 1}, {1, 0, 1}, {1, 1, 1}, {0, 1, 1}};
    const std::vector<Vektor> unten(oben.rbegin(), oben.rend());
    const Raum raum({Polygon(unten), Polygon(oben), Polygon(oben)});
    pruefung::wahr(raum.naechste_flaeche({0.5, 0.5, 2}, {0, 0, -1}).flaeche == 1,
                   "Deckungsgleich: Vorderseite, dann kleinere Nummer");
    pruefung::wahr(raum.naechste_flaeche({0.5, 0.5, 0}, {0, 0, 1}).flaeche == 0,
                   "Deckungsgleich: von unten");
}

/// Viele Bloecke im Raum: Der Suchbaum findet dasselbe wie die Pruefung aller Flaechen.
void suchbaum() {
    std::mt19937 zufall(1);
    std::uniform_real_distribution<double> u(0, 1);
    std::vector<Polygon> flaechen = extrusion({{0, 0, 0}, {40, 0, 0}, {40, 30, 0}, {0, 30, 0}}, 12);
    for (int i = 0; i < 200; ++i) {
        const Vektor ort{38 * u(zufall), 28 * u(zufall), 10 * u(zufall)};
        const double b = 0.2 + u(zufall), t = 0.2 + u(zufall);
        for (const Polygon& f : extrusion({{0, 0, 0}, {b, 0, 0}, {b, t, 0}, {0, t, 0}}, 1, ort)) {
            flaechen.emplace_back(std::vector<Vektor>(f.ecken_m().rbegin(), f.ecken_m().rend()));
        }
    }
    const Raum raum(flaechen);
    const std::size_t anzahl = 20'000;
    std::vector<Vektor> von, nach, richtung;
    for (std::size_t i = 0; i < anzahl; ++i) {
        von.push_back({40 * u(zufall), 30 * u(zufall), 12 * u(zufall)});
        nach.push_back({40 * u(zufall), 30 * u(zufall), 12 * u(zufall)});
        const Vektor weg = nach.back() - von.back();
        richtung.push_back((1 / raumakustik::betrag(weg)) * weg);
    }
    std::vector<std::uint8_t> frei(anzahl);
    std::vector<std::int64_t> nummer(anzahl);
    std::vector<double> weite(anzahl);
    raum.freie_sicht(von, nach, frei);
    raum.naechste_flaeche(von, richtung, nummer, weite);
    std::size_t falsch = 0, verdeckt = 0;
    for (std::size_t i = 0; i < anzahl; i += 10) {
        double t_min = kFrei;
        bool offen = true;
        for (const Polygon& f : flaechen) {
            const double a = f.abstand_m(von[i]), b = f.abstand_m(nach[i]);
            const double s = skalar(richtung[i], f.normale());
            if (a * b < 0 && f.enthaelt(von[i] + (a / (a - b)) * (nach[i] - von[i]))) {
                offen = false;
            }
            if (-a / s > 0 && f.enthaelt(von[i] + (-a / s) * richtung[i])) {
                t_min = std::min(t_min, -a / s);
            }
        }
        falsch += (offen != (frei[i] != 0)) || std::abs(t_min - weite[i]) > 1e-5;
        verdeckt += offen ? 0 : 1;
    }
    pruefung::wahr(falsch == 0, "Suchbaum wie Pruefung aller Flaechen");
    pruefung::wahr(verdeckt > 200 && verdeckt < 1800, "Suchbaum: beide Faelle kommen vor");
}
}  // namespace

int main() {
    quader();
    konkav();
    ungueltig();
    sicht();
    strahlen({0, 0, 0}, "Strahl: Boden");
    // Einfache Genauigkeit reicht auch bei Modellen in Landeskoordinaten
    strahlen({2'600'000, 1'200'000, 400}, "Strahl: Boden weit weg vom Ursprung");
    deckungsgleich();
    suchbaum();
    return pruefung::fehler == 0 ? 0 : 1;
}
