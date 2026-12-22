// SPDX-License-Identifier: GPL-3.0-or-later
#include <cmath>
#include <cstdio>
#include <vector>

#include "raumakustik/statistik.hpp"

namespace {
int fehler = 0;

void pruefe_nahe(double ist, double soll, double toleranz, const char* name) {
    if (std::fabs(ist - soll) > toleranz) {
        std::printf("FEHLER %s: ist %.6f, soll %.6f\n", name, ist, soll);
        ++fehler;
    } else {
        std::printf("ok     %s\n", name);
    }
}
}  // namespace

int main() {
    using raumakustik::Flaeche;

    // Quaderraum 10 x 8 x 4 m, alle Flaechen alpha = 0.2
    const double v = 10.0 * 8.0 * 4.0;                       // 320 m^3
    const double s = 2 * (10 * 8 + 10 * 4 + 8 * 4);          // 304 m^2
    const std::vector<Flaeche> raum{{s, 0.2}};

    pruefe_nahe(raumakustik::absorptionsflaeche(raum), 60.8, 1e-9, "Absorptionsflaeche");
    pruefe_nahe(raumakustik::nachhallzeit_sabine(v, raum), 0.161 * 320 / 60.8, 1e-9, "Sabine");
    pruefe_nahe(raumakustik::nachhallzeit_eyring(v, raum),
                0.161 * 320 / (-304 * std::log(0.8)), 1e-9, "Eyring");
    pruefe_nahe(raumakustik::schroeder_frequenz(2.0, 12000.0), 25.82, 0.01,
                "Schroeder-Frequenz groesster Saal");

    return fehler == 0 ? 0 : 1;
}
