// SPDX-License-Identifier: GPL-3.0-or-later
#include <cmath>
#include <vector>

#include "pruefung.hpp"
#include "raumakustik/statistik.hpp"

int main() {
    using raumakustik::Flaeche;

    // Quaderraum 10 x 8 x 4 m, alle Flaechen alpha = 0.2
    const double v = 10.0 * 8.0 * 4.0;                       // 320 m^3
    const double s = 2 * (10 * 8 + 10 * 4 + 8 * 4);          // 304 m^2
    const std::vector<Flaeche> raum{{s, 0.2}};

    pruefung::nahe(raumakustik::absorptionsflaeche(raum), 60.8, 1e-9, "Absorptionsflaeche");
    pruefung::nahe(raumakustik::nachhallzeit_sabine(v, raum), 0.161 * 320 / 60.8, 1e-9, "Sabine");
    pruefung::nahe(raumakustik::nachhallzeit_eyring(v, raum),
                0.161 * 320 / (-304 * std::log(0.8)), 1e-9, "Eyring");
    pruefung::nahe(raumakustik::schroeder_frequenz(2.0, 12000.0), 25.82, 0.01,
                "Schroeder-Frequenz groesster Saal");

    return pruefung::fehler == 0 ? 0 : 1;
}
