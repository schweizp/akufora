// SPDX-License-Identifier: GPL-3.0-or-later
#include "raumakustik/gitter.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <random>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"
#include "raeume.hpp"

using raumakustik::Polygon;
using raumakustik::Raum;
using raumakustik::Vektor;

namespace {
const std::vector<Vektor> kLForm{{0, 0, 0}, {10, 0, 0}, {10, 4, 0},
                                 {4, 4, 0}, {4, 10, 0}, {0, 10, 0}};  // 64 m^2

/// Mitten gleich breiter Abschnitte.
std::vector<double> mitten(double laenge, int anzahl) {
    std::vector<double> x;
    for (int i = 0; i < anzahl; ++i) {
        x.push_back((i + 0.5) * laenge / anzahl);
    }
    return x;
}

void schnittpunkte() {
    const Raum raum(extrusion(kLForm, 5));
    // Bei x = 2 reicht der Raum in y bis 10, bei x = 7 bis 4; bei z = 6 liegt nichts
    const std::vector<double> x{2, 7}, z{1, 6};
    const auto p = schnitte(raum, {1, x, z});
    pruefung::wahr(p.size() == 4 && p[0].linie == 0 && p[1].linie == 0 && p[2].linie == 2 &&
                       p[3].linie == 2,
                   "Schnitte: Linien");
    pruefung::nahe(p[0].ort_m + p[2].ort_m, 0, 1e-12, "Schnitte: Eintritt");
    pruefung::nahe(p[1].ort_m, 10, 1e-12, "Schnitte: hinten");
    pruefung::nahe(p[3].ort_m, 4, 1e-12, "Schnitte: Ruecksprung");
    pruefung::nahe(p[3].normale, 1, 1e-12, "Schnitte: Normale");
}

void anteile() {
    // 5 x 5 x 4 Zellen zu 2 x 2 x 1,5 m ueber dem 5 m hohen Raum, 1 m unter dem Boden beginnend
    const Raum raum(extrusion(kLForm, 5));
    const auto x = mitten(10, 20), y = mitten(10, 10);
    std::vector<double> anteil(100), unterseite(100);
    linienanteile(raum, x, y, 4, 2, -1, 1.5, 4, anteil, unterseite);
    pruefung::nahe(std::accumulate(anteil.begin(), anteil.end(), 0.0) * 6, 320, 1e-9,
                   "Anteile: Volumen");
    const std::vector<double> soll{1 / 3.0, 1, 1, 1}, unten{0, 1, 1, 1};
    double fehler = 0;
    for (std::size_t i = 0; i < 100; ++i) {
        const bool innen = i / 20 < 2 || i / 4 % 5 < 2;
        fehler = std::max({fehler, std::fabs(anteil[i] - (innen ? soll[i % 4] : 0)),
                           std::fabs(unterseite[i] - (innen ? unten[i % 4] : 0))});
    }
    pruefung::nahe(fehler, 0, 1e-12, "Anteile je Zelle");
    pruefung::wirft<std::invalid_argument>(
        [&] { linienanteile(raum, x, y, 3, 2, -1, 1.5, 4, anteil, unterseite); },
        "Linien passen nicht zu den Zellen");
}

void naechste() {
    const Raum raum(extrusion(kLForm, 5));
    std::mt19937_64 zufall(1);
    std::uniform_real_distribution<double> ort(-1, 11);
    std::vector<Vektor> punkte(2000);
    for (Vektor& p : punkte) {
        p = {ort(zufall), ort(zufall), ort(zufall)};
    }
    const std::vector<std::int64_t> nummern{0, 2, 3, 5, 6};
    std::vector<std::int64_t> ergebnis(punkte.size());
    naechste_zum_punkt(raum, punkte, nummern, 0.5, ergebnis);
    bool richtig = true;
    for (std::size_t i = 0; i < punkte.size(); ++i) {
        double kleinste = 1e9;
        for (const auto nr : nummern) {
            kleinste = std::min(
                kleinste, raum.flaechen()[static_cast<std::size_t>(nr)].entfernung_m(punkte[i]));
        }
        richtig &= raum.flaechen()[static_cast<std::size_t>(ergebnis[i])].entfernung_m(punkte[i]) <=
                   kleinste + 1e-8;
    }
    pruefung::wahr(richtig, "Naechste Flaeche");
    // Gleich weit von beiden Waenden der Ecke im Ursprung: Es gilt die erste
    const std::vector<Vektor> ecke{{1, 1, 2.5}};
    const std::vector<std::int64_t> vorwaerts{0, 5}, rueckwaerts{5, 0};
    std::vector<std::int64_t> eins(1);
    naechste_zum_punkt(raum, ecke, vorwaerts, 2, eins);
    const bool erste = eins[0] == 0;
    naechste_zum_punkt(raum, ecke, rueckwaerts, 2, eins);
    pruefung::wahr(erste && eins[0] == 5, "Bei gleichem Abstand gilt die erste");
    naechste_zum_punkt(raum, ecke, {}, 2, eins);
    pruefung::wahr(eins[0] == -1, "Ohne Flaechen -1");
    // Vor der Flaeche, neben der Kante (3-4-5) und in der Ebene
    const Polygon& boden = raum.flaechen()[6];
    pruefung::nahe(boden.entfernung_m({1, 1, 3}), 3, 1e-12, "Entfernung ueber dem Boden");
    pruefung::nahe(boden.entfernung_m({14, 2, 3}), 5, 1e-12, "Entfernung neben dem Boden");
    pruefung::nahe(boden.entfernung_m({7, 6, 0}), 2, 1e-12, "Entfernung im Ausschnitt");
}
}  // namespace

int main() {
    schnittpunkte();
    anteile();
    naechste();
    return pruefung::fehler == 0 ? 0 : 1;
}
