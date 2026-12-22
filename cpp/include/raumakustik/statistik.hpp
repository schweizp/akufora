// SPDX-License-Identifier: GPL-3.0-or-later
// Statistische Raumakustik: Nachhallzeit nach Sabine und Eyring, Schroeder-Frequenz.
// Dient als Plausibilitaetscheck fuer die spaeteren Simulationsstufen (Pflichtenheft F11).
#pragma once

#include <span>

namespace raumakustik {

/// Eine Raumflaeche mit Flaecheninhalt in m^2 und Absorptionsgrad (0..1) in einem Band.
struct Flaeche {
    double flaeche_m2;
    double alpha;
};

/// Aequivalente Absorptionsflaeche A = Summe(S_i * alpha_i) in m^2.
double absorptionsflaeche(std::span<const Flaeche> flaechen);

/// Nachhallzeit nach Sabine in s: T = 0.161 * V / A (ohne Luftdaempfung).
double nachhallzeit_sabine(double volumen_m3, std::span<const Flaeche> flaechen);

/// Nachhallzeit nach Eyring in s: T = 0.161 * V / (-S * ln(1 - alpha_mittel)).
double nachhallzeit_eyring(double volumen_m3, std::span<const Flaeche> flaechen);

/// Schroeder-Frequenz in Hz: f_S = 2000 * sqrt(T / V).
double schroeder_frequenz(double nachhallzeit_s, double volumen_m3);

}  // namespace raumakustik
