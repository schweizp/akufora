// SPDX-License-Identifier: GPL-3.0-or-later
#include "raumakustik/statistik.hpp"

#include <cmath>
#include <stdexcept>

namespace raumakustik {

namespace {
constexpr double kSabineKonstante = 0.161;  // s/m, bei ca. 20 Grad C

double gesamtflaeche(std::span<const Flaeche> flaechen) {
    double s = 0.0;
    for (const auto& f : flaechen) {
        s += f.flaeche_m2;
    }
    return s;
}
}  // namespace

double absorptionsflaeche(std::span<const Flaeche> flaechen) {
    double a = 0.0;
    for (const auto& f : flaechen) {
        if (f.alpha < 0.0 || f.alpha > 1.0) {
            throw std::invalid_argument("Absorptionsgrad muss zwischen 0 und 1 liegen");
        }
        a += f.flaeche_m2 * f.alpha;
    }
    return a;
}

double nachhallzeit_sabine(double volumen_m3, std::span<const Flaeche> flaechen) {
    const double a = absorptionsflaeche(flaechen);
    if (a <= 0.0) {
        throw std::invalid_argument("Absorptionsflaeche muss groesser 0 sein");
    }
    return kSabineKonstante * volumen_m3 / a;
}

double nachhallzeit_eyring(double volumen_m3, std::span<const Flaeche> flaechen) {
    const double s = gesamtflaeche(flaechen);
    const double alpha_mittel = absorptionsflaeche(flaechen) / s;
    if (alpha_mittel <= 0.0 || alpha_mittel >= 1.0) {
        throw std::invalid_argument("Mittlerer Absorptionsgrad muss zwischen 0 und 1 liegen");
    }
    return kSabineKonstante * volumen_m3 / (-s * std::log(1.0 - alpha_mittel));
}

double schroeder_frequenz(double nachhallzeit_s, double volumen_m3) {
    return 2000.0 * std::sqrt(nachhallzeit_s / volumen_m3);
}

}  // namespace raumakustik
