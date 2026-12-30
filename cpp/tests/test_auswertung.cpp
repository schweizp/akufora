// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/auswertung.hpp"

#include <algorithm>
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

    // Danach nur noch Rundungsreste: auswertbar bei -200 dB, aber nicht mit Grundrauschen bei -50 dB
    for (const double boden : {1e-20, 1e-5}) {
        std::vector<double> kurve(schritte);
        for (std::size_t t = 0; t < schritte; ++t) {
            kurve[t] = std::exp(-5 * k * static_cast<double>(t) * dt) + boden;
        }
        kurve.back() += boden;  // das Bandfilter hebt das Ende etwas an
        std::vector<double> kurz(7);
        akufora::kennwerte(kurve, beginn, 1, dt, kurz);
        if (boden < 1e-10) {
            pruefung::nahe(kurz[0], t60 / 5, 1e-4, "T20 vor Rundungsresten");
        } else {
            pruefung::wahr(std::isnan(kurz[0]), "T20 mit Grundrauschen");
        }
    }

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

    // Lange Folge: Der Filter rechnet in Stuecken, an ihren Grenzen darf nichts fehlen
    std::vector<double> lang(3000), glatt(3000);
    for (std::size_t i = 0; i < lang.size(); ++i) {
        lang[i] = std::sin(0.01 * static_cast<double>(i * i % 997));
    }
    akufora::filtere(lang, 1, bank, glatt);
    double abweichung = 0;
    for (std::size_t i = 1; i + 1 < lang.size(); ++i) {
        const double soll = (lang[i - 1] + 2 * lang[i] + lang[i + 1]) / 4;
        abweichung = std::max(abweichung, std::abs(glatt[i] - soll));
    }
    pruefung::nahe(abweichung, 0, 1e-14, "Filter ueber mehrere Stuecke");

    // Zwei gleiche Stoesse im Abstand von 60 ms: ts springt um die Haelfte davon, EK = 30 / 9
    std::vector<double> stoesse(2 * 500);  // zweiter Platz ohne Schall
    stoesse[20] = stoesse[80] = 1;
    const std::vector<double> ankunft{0.02, 0.02};
    std::vector<double> kriterium(2), zeit_s(2);
    akufora::Filterbank durchlass;
    const std::vector<double> eins{1, 0, 0, 0, 0}, ruhe{0, 0};
    durchlass.teilfilter = durchlass.baender = 1;
    durchlass.koeffizienten = eins;
    durchlass.anfang = ruhe;
    akufora::echo_kriterium(stoesse, ankunft, durchlass, 1000, 1, 9e-3, 2e-3, kriterium, zeit_s);
    pruefung::nahe(kriterium[0], 30.0 / 9, 1e-12, "Echo-Kriterium");
    pruefung::nahe(zeit_s[0], 0.0605, 1e-12, "Zeit des Echos");
    pruefung::wahr(std::isnan(kriterium[1]) && std::isnan(zeit_s[1]), "kein Schall, kein Echo");

    pruefung::wirft<std::invalid_argument>(
        [&] { akufora::filtere(std::span(druck).first(2), 1, bank, gefiltert); }, "zu kurz");
    return pruefung::fehler == 0 ? 0 : 1;
}
