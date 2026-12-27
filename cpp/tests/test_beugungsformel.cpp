// SPDX-License-Identifier: GPL-3.0-or-later
// Beugung gegen die exakte Loesung der Halbebene, wie python/tests/test_beugung.py.
#include <array>
#include <cmath>
#include <numbers>

#include "akufora/beugungsformel.hpp"
#include "pruefung.hpp"

using Komplex = std::complex<double>;
constexpr double kPi = std::numbers::pi;

/// Sommerfeld: Gesamtfeld einer ebenen Welle an der schallharten Halbebene.
Komplex halbebene(double k, double r, double ein, double aus) {
    Komplex summe = 0;
    for (const double beta : {aus - ein, aus + ein}) {
        // Integral von exp(-j t^2) ab -sqrt(2 k r) cos(beta / 2), mit der Simpson-Regel ab 0
        const double ende = -std::sqrt(2 * k * r) * std::cos(beta / 2);
        const int schritte = 20000;
        const double h = ende / schritte;
        Komplex von_null = 0;
        for (int i = 0; i <= schritte; ++i) {
            const double t = i * h, gewicht = i == 0 || i == schritte ? 1 : i % 2 ? 4 : 2;
            von_null += gewicht * h / 3 * std::polar(1.0, -t * t);
        }
        const Komplex integral = std::sqrt(kPi) / 2 * std::polar(1.0, -kPi / 4) - von_null;
        summe += std::polar(1 / std::sqrt(kPi), kPi / 4) * std::polar(1.0, k * r * std::cos(beta)) *
                 integral;
    }
    return summe;
}

int main() {
    using namespace akufora;
    using pruefung::nahe;
    // Kleine x: sqrt(pi x) exp(j (pi/4 + x)) minus 2j x; grosse x: 1 + j / (2 x) - 3 / (4 x^2)
    nahe(std::abs(uebergangsfunktion(0)), 0, 1e-15, "F(0)");
    const double klein = 1e-8;
    const Komplex reihe =
        std::polar(std::sqrt(kPi * klein), kPi / 4 + klein) - Komplex(0, 2 * klein);
    nahe(std::abs(uebergangsfunktion(klein) - reihe), 0, 1e-13, "F fuer kleine x");
    const Komplex fern(1 - 0.75e-6, 0.5e-3);
    nahe(std::abs(uebergangsfunktion(1000) - fern), 0, 3e-9, "F fuer grosse x");
    nahe(std::abs(uebergangsfunktion(1e12) - 1.0), 0, 1e-10, "F fuer sehr grosse x");

    // Einfall unter 60 Grad, Schattengrenze bei 240 Grad
    const double r = 3, ein = kPi / 3;
    const std::array k{5.0};
    for (const double grad : {10.0, 100.0, 200.0, 239.0, 241.0, 300.0, 359.0}) {
        const double aus = grad * kPi / 180;
        Komplex d;
        beugungskoeffizient(2 * kPi, ein, aus, r, 1, k, 1, {&d, 1});
        Komplex ist = d * std::polar(1 / std::sqrt(r), -k[0] * r);
        for (const double beta : {aus - ein, aus + ein}) {
            ist += beta < kPi ? std::polar(1.0, k[0] * r * std::cos(beta)) : 0.0;
        }
        nahe(std::abs(ist - halbebene(k[0], r, ein, aus)), 0, 1e-8, "Halbebene");
    }

    // Genau auf der Schattengrenze halbiert die Kante den Schall der Quelle (ohne Spiegelanteil)
    const Beugungslage weg{2, 0, 2, 0, 0, kPi / 2, 1.5 * kPi, kPi / 2, 1.5 * kPi, 0, 0,
                           2 * kPi, 2 * kPi, false, false};
    const std::array hoch{1e6};
    Komplex faktor;
    beugungsfaktoren({&weg, 1}, hoch, {&faktor, 1});
    nahe(std::abs(faktor), 0.25, 1e-3, "Schattengrenze: -6 dB");  // frei: s1 / (s1 + s2) = 0,5

    pruefung::wirft<std::invalid_argument>([&] { beugungsfaktoren({&weg, 1}, hoch, {}); },
                                           "Groesse des Ergebnisses");
    return pruefung::fehler != 0;
}
