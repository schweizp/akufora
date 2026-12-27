// SPDX-License-Identifier: GPL-3.0-or-later
// Dieselben Faelle und Sollwerte wie python/tests/test_raytracing.py: Wuerfel mit 10 m Kante.
#include "akufora/raytracing.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"
#include "raeume.hpp"
#include "akufora/statistik.hpp"

using akufora::Kurven;
using akufora::Raum;
using akufora::Strahlauftrag;
using akufora::Vektor;

namespace {
const std::vector<Vektor> kWuerfel{{0, 0, 0}, {10, 0, 0}, {10, 10, 0}, {0, 10, 0}};
const Vektor kQuelle{3, 4, 5};
constexpr double kC = 343.2;

/// Kugelquelle mit 1 Pa in 1 m Abstand; haelt die Felder eines Auftrags.
struct Fall {
    Raum raum{extrusion(kWuerfel, 10)};
    std::vector<Vektor> ort, richtung, punkte{{7, 6, 5}, {2, 8, 3}, {8, 2, 7}, {5, 5, 2}};
    std::vector<double> energie, absorption, streugrad, gewichte, daempfung;
    std::vector<std::int64_t> baender;
    std::vector<Vektor> querachse;
    std::vector<std::int16_t> pendel;
    std::vector<double> kurve, seitlich;
    std::int64_t verloren = 0;
    Strahlauftrag auftrag;

    Fall(std::size_t strahlen, std::vector<double> alpha, double streu)
        : ort(strahlen, kQuelle), daempfung(alpha.size(), 0.0) {
        const std::size_t b = alpha.size();
        for (std::size_t i = 0; i < strahlen; ++i) {  // gleichmaessig verteilt (Fibonacci-Gitter)
            const double z = 1 - (2 * static_cast<double>(i) + 1) / static_cast<double>(strahlen);
            const double winkel = std::numbers::pi * (3 - std::sqrt(5.0)) * static_cast<double>(i);
            const double r = std::sqrt(1 - z * z);
            richtung.push_back({r * std::cos(winkel), r * std::sin(winkel), z});
        }
        energie.assign(strahlen * b, 4 * std::numbers::pi / static_cast<double>(strahlen));
        streugrad.assign(raum.flaechen().size(), streu);
        for (std::size_t f = 0; f < raum.flaechen().size(); ++f) {
            absorption.insert(absorption.end(), alpha.begin(), alpha.end());
        }
        for (std::size_t i = 0; i < b; ++i) {
            baender.push_back(static_cast<std::int64_t>(i));
        }
        auftrag.schallgeschwindigkeit_m_s = kC;
        auftrag.spiegelordnung = -1;
    }

    void rechne(double dauer_s) {
        auftrag.ort_m = ort;
        auftrag.richtung = richtung;
        auftrag.energie = energie;
        auftrag.absorption = absorption;
        auftrag.streugrad = streugrad;
        auftrag.gewichte = gewichte;
        auftrag.daempfung_db_m = daempfung;
        auftrag.baender = baender;
        auftrag.punkte_m = punkte;
        auftrag.querachse = querachse;
        auftrag.pendel = pendel;
        Kurven ziel;
        ziel.schritte = std::llround(dauer_s / auftrag.aufloesung_s);
        ziel.baender_gesamt = static_cast<std::int64_t>(baender.size());
        kurve.assign(punkte.size() * static_cast<std::size_t>(ziel.schritte * ziel.baender_gesamt),
                     0.0);
        seitlich.assign(querachse.empty() ? 0 : kurve.size(), 0.0);
        ziel.energie = kurve;
        ziel.seitlich = seitlich;
        verloren = verfolge(raum, auftrag, ziel);
    }

    /// Energie eines Hoerplatzes in einem Band, alle Zeitschritte.
    double summe(const std::vector<double>& werte, std::size_t punkt, std::size_t band) const {
        const std::size_t je_punkt = werte.size() / punkte.size();
        double ergebnis = 0;
        for (std::size_t i = band; i < je_punkt; i += baender.size()) {
            ergebnis += werte[punkt * je_punkt + i];
        }
        return ergebnis;
    }

    /// Nachhallzeit aus dem Abfall von -5 auf -35 dB, alle Hoerplaetze zusammen.
    double nachhallzeit_s(std::size_t band) const {
        const std::size_t b = baender.size(), schritte = kurve.size() / punkte.size() / b;
        std::vector<double> rest(schritte + 1, 0.0);
        for (std::size_t t = schritte; t-- > 0;) {
            rest[t] = rest[t + 1];
            for (std::size_t p = 0; p < punkte.size(); ++p) {
                rest[t] += kurve[(p * schritte + t) * b + band];
            }
        }
        const auto zeit = [&](double db) {
            const double grenze = rest[0] * std::pow(10, db / 10);
            const auto i = std::find_if(rest.begin(), rest.end(),
                                        [&](double x) { return x < grenze; });
            return static_cast<double>(i - rest.begin()) * auftrag.aufloesung_s;
        };
        return 2 * (zeit(-35) - zeit(-5));
    }
};

void nachhall() {
    // Voll diffuse Waende: Eyring mit Kuttruffs Korrektur (gamma^2 rund 0,34 im Wuerfel); in Band 1
    // dazu Luft: 1/T addiert sich
    Fall fall(20000, {0.2, 0.2}, 1.0);
    fall.daempfung[1] = 0.02;
    fall.rechne(3.0);
    const double exponent = -std::log(1 - 0.2);
    const std::vector<akufora::Flaeche> waende{{600, 0.2}};
    const double eyring = akufora::nachhallzeit_eyring(1000, waende);
    const double soll = eyring / (1 - 0.34 / 2 * exponent);
    pruefung::nahe(fall.nachhallzeit_s(0) / soll, 1, 0.03, "Diffuser Wuerfel: Nachhallzeit");
    const double mit_luft = 1 / (1 / soll + 0.02 * kC / 60);
    pruefung::nahe(fall.nachhallzeit_s(1) / mit_luft, 1, 0.03, "Nachhallzeit mit Luftdaempfung");
    pruefung::wahr(fall.verloren == 0, "Geschlossener Raum verliert keine Strahlen");
    double abweichung = 0;
    for (std::size_t p = 0; p < fall.punkte.size(); ++p) {
        const double r = betrag(fall.punkte[p] - kQuelle);
        const double pegel = 1 / (r * r) + 16 * std::numbers::pi * 0.8 / (600 * 0.2);
        abweichung += 10 * std::log10(fall.summe(fall.kurve, p, 0) / pegel) / 4;
    }
    pruefung::nahe(abweichung, 0, 0.3, "Pegel im Diffusfeld in dB");
}

void direktschall() {
    Fall fall(400000, {1.0}, 0.0);
    fall.auftrag.radius_m = 0.3;
    fall.querachse.assign(4, {0, 0, 1});
    fall.rechne(0.1);
    double groesste = 0, quer = 0;
    for (std::size_t p = 0; p < 4; ++p) {
        const Vektor weg = fall.punkte[p] - kQuelle;
        const double soll = 1 / skalar(weg, weg);
        const double summe = fall.summe(fall.kurve, p, 0);
        groesste = std::max(groesste, std::fabs(10 * std::log10(summe / soll)));
        const double anteil = weg.z * weg.z / skalar(weg, weg);
        quer = std::max(quer, std::fabs(fall.summe(fall.seitlich, p, 0) / summe - anteil));
    }
    pruefung::nahe(groesste, 0, 0.15, "Direktschall: Abstandsgesetz in dB");
    pruefung::nahe(quer, 0, 0.01, "Direktschall: seitlicher Anteil cos^2");
    fall.auftrag.spiegelordnung = 0;
    fall.rechne(0.1);
    pruefung::wahr(fall.summe(fall.kurve, 0, 0) == 0, "Bis zur Spiegelordnung zaehlt nichts");
}

void gewichte() {
    // Band 1 streut immer, die Wege werden aber mit q = 0,5 gewuerfelt
    Fall fall(40000, {0.3, 0.3}, 0.5);
    for (const double diffus : {0.0, 1.0}) {
        for (std::size_t f = 0; f < 6; ++f) {
            fall.gewichte.push_back(1.0);
            fall.gewichte.push_back(2 * diffus);
        }
    }
    fall.rechne(0.5);
    Fall soll(40000, {0.3}, 1.0);
    soll.rechne(0.5);
    double ist = 0, ganz = 0;
    for (std::size_t p = 0; p < 4; ++p) {
        ist += fall.summe(fall.kurve, p, 1);
        ganz += soll.summe(soll.kurve, p, 0);
    }
    pruefung::nahe(10 * std::log10(ist / ganz), 0, 0.2, "Gewichte sind erwartungstreu, dB");
}

void pendelwege() {
    // Sind alle Flaechen Teil des Paars, kommt ab Ordnung 3 alles aus den Pendelwegen
    Fall fall(5000, {0.3}, 0.0);
    fall.rechne(0.5);
    const double alles = fall.summe(fall.kurve, 0, 0);
    fall.pendel.assign(6, 0);
    fall.auftrag.pendel_ab_ordnung = 3;
    fall.rechne(0.5);
    const double frueh = fall.summe(fall.kurve, 0, 0);
    pruefung::wahr(frueh > 0 && frueh < alles, "Pendelwege zaehlen nicht mit");
    fall.pendel.assign(6, 100);
    fall.rechne(0.5);
    pruefung::nahe(fall.summe(fall.kurve, 0, 0), alles, 1e-12, "Wege ausserhalb zaehlen");
}

void threads() {
    Fall fall(5000, {0.1, 0.5}, 0.4);
    fall.querachse.assign(4, {1, 0, 0});
    fall.auftrag.threads = 1;
    fall.rechne(0.5);
    const auto eine = fall.kurve, seitlich = fall.seitlich;
    fall.auftrag.threads = 7;
    fall.rechne(0.5);
    pruefung::wahr(eine == fall.kurve && seitlich == fall.seitlich, "Threads aendern nichts");
    fall.auftrag.startwert = 5;
    fall.rechne(0.5);
    pruefung::wahr(eine != fall.kurve, "Startwert aendert den Zufall");
}

void fortschritt() {
    Fall fall(5000, {0.2}, 0.3);
    std::vector<std::int64_t> meldungen;
    fall.auftrag.fortschritt = [&](std::int64_t fertig) { meldungen.push_back(fertig); };
    fall.rechne(0.1);
    pruefung::wahr(!meldungen.empty() && meldungen.back() == 5000, "Am Ende sind alle fertig");
    pruefung::wahr(std::is_sorted(meldungen.begin(), meldungen.end()), "Fortschritt steigt");
}

void viele_punkte() {
    // Ab neun Hoerplaetzen sucht Embree die Kugeln, darunter werden alle geprueft
    Fall fall(3000, {0.2}, 0.3);
    fall.rechne(0.3);
    const auto wenige = fall.kurve;
    for (int i = 0; i < 40; ++i) {
        fall.punkte.push_back({1.5 + 0.17 * i, 1.5 + 0.1 * i, 2.0 + 0.05 * i});
    }
    fall.rechne(0.3);
    pruefung::wahr(std::equal(wenige.begin(), wenige.end(), fall.kurve.begin()),
                   "Weitere Hoerplaetze aendern nichts");
}

void offen_und_ungueltig() {
    Fall fall(20000, {0.0}, 0.0);
    auto flaechen = extrusion(kWuerfel, 10);
    flaechen.pop_back();  // ohne Decke entkommt jeder Strahl nach oben
    fall.raum = Raum(std::move(flaechen));
    fall.absorption.pop_back();
    fall.streugrad.pop_back();
    fall.rechne(20.0);
    pruefung::wahr(fall.verloren > 19900, "Offener Raum verliert die Strahlen");
    fall.streugrad.pop_back();
    pruefung::wirft<std::invalid_argument>([&] { fall.rechne(0.1); }, "Felder passen nicht");
    fall.streugrad.push_back(0);
    fall.baender[0] = 1;
    pruefung::wirft<std::invalid_argument>([&] { fall.rechne(0.1); }, "Band gibt es nicht");
}
}  // namespace

int main() {
    nachhall();
    direktschall();
    gewichte();
    pendelwege();
    threads();
    fortschritt();
    viele_punkte();
    offen_und_ungueltig();
    return pruefung::fehler == 0 ? 0 : 1;
}
