// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/auswertung.hpp"

#include <cmath>
#include <numbers>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"

int main() {
    // Exponentielles Abklingen mit T = 2 s: T20, T30 und EDT sind 2 s, C80 und Ts folgen daraus
    const double t60 = 2.0, dt = 1e-3, k = 6 * std::numbers::ln10 / t60;
    const std::size_t schritte = 4000;
    std::vector<double> energie(2 * schritte);  // zweites Band ohne Schall
    for (std::size_t t = 0; t < schritte; ++t) {
        energie[2 * t] = std::exp(-k * static_cast<double>(t) * dt);
    }
    const std::vector<double> beginn{0.0};
    std::vector<double> werte(7 * 2);
    akufora::kennwerte(energie, beginn, 2, dt, werte);
    pruefung::nahe(werte[0], t60, 1e-4, "T20");
    pruefung::nahe(werte[2], t60, 1e-3, "T30");
    pruefung::nahe(werte[4], t60, 1e-6, "EDT");
    pruefung::nahe(werte[8], 10 * std::log10(std::exp(k * 0.08) - 1), 1e-3, "C80");
    pruefung::nahe(werte[10], 1 - std::exp(-k * 0.05), 1e-4, "D50");
    pruefung::nahe(werte[12], 1 / k, 1e-5, "Schwerpunktzeit");
    pruefung::wahr(std::isnan(werte[1]) && std::isnan(werte[9]), "Band ohne Schall");

    // Einfacher Mittelwertbildner y = (x + x_vorher) / 2: 9 Baender, also zwei Gruppen
    akufora::Filterbank bank;
    bank.teilfilter = 1;
    bank.baender = 9;
    std::vector<double> koeffizienten, anfang;
    for (int b = 0; b < 9; ++b) {
        koeffizienten.insert(koeffizienten.end(), {0.5, 0.5, 0, 0, 0});
        anfang.insert(anfang.end(), {0.5, 0});
    }
    bank.koeffizienten = koeffizienten;
    bank.anfang = anfang;
    bank.rand = 2;
    std::vector<double> druck(20);
    druck[10] = 4;  // vor und zurueck: 1, 2, 1
    std::vector<double> gefiltert(20);
    akufora::filtere(druck, 1, bank, gefiltert);
    pruefung::nahe(gefiltert[9], 1, 1e-12, "davor");
    pruefung::nahe(gefiltert[10], 2, 1e-12, "Mitte, ohne Laufzeit");
    pruefung::nahe(gefiltert[11], 1, 1e-12, "danach");
    const std::vector<std::int64_t> grenzen{0, 10, 10, 11, 18};
    std::vector<double> je_schritt(4 * 9);
    akufora::bandenergie_je_schritt(druck, 1, bank, grenzen, je_schritt);
    pruefung::nahe(je_schritt[8], 1, 1e-12, "Energie davor");
    pruefung::nahe(je_schritt[9 + 8], 0, 1e-12, "leerer Schritt");
    pruefung::nahe(je_schritt[18 + 8], 4, 1e-12, "Energie in der Mitte");
    pruefung::nahe(je_schritt[27], 1, 1e-12, "Energie danach");
    pruefung::wirft<std::invalid_argument>(
        [&] { akufora::filtere(std::span(druck).first(2), 1, bank, gefiltert); }, "zu kurz");
    return pruefung::fehler == 0 ? 0 : 1;
}
