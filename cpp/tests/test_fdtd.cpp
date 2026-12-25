// SPDX-License-Identifier: GPL-3.0-or-later
// Quader mit harten Waenden und Wuerfelzellen. Seine Moden schwingen im Gitter mit genau bekannter
// Frequenz: sin^2(omega dt / 2) = Summe(courant^2 * sin^2(k h / 2)).
#include "raumakustik/fdtd.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"

using raumakustik::Wandschwinger;
using raumakustik::Wellenaufbau;
using raumakustik::Wellenrechnung;

namespace {
constexpr double kQuadrat = 0.3;  // courant^2, stabil unter 1/3

/// Felder eines Quaders mit nx * ny * nz Zellen; geschnitten: jede dritte Zelle ueber die
/// allgemeinen Gewichte statt ueber k und wand.
template <class Zahl>
struct Quader {
    std::int64_t nx, ny, nz;
    std::vector<Zahl> k, wand, nachbarn, zeit;
    std::vector<std::int64_t> alle, geschnitten;
    Wellenaufbau<Zahl> aufbau;

    Quader(std::int64_t x, std::int64_t y, std::int64_t z, bool mit_geschnittenen = false)
        : nx(x), ny(y), nz(z) {
        const auto groesse = static_cast<std::size_t>((nx + 2) * (ny + 2) * (nz + 2));
        k.assign(groesse, 0);
        wand.assign(groesse, 0);
        std::vector<std::array<Zahl, 6>> gewichte;
        for (std::int64_t i = 0; i < nx * ny * nz; ++i) {
            const std::int64_t a = i / (ny * nz), b = i / nz % ny, c = i % nz;
            const std::int64_t nr = zelle(a, b, c);
            const std::array<bool, 6> offen{a > 0, a < nx - 1, b > 0, b < ny - 1, c > 0, c < nz - 1};
            alle.push_back(nr);
            std::array<Zahl, 6> g{};
            for (std::size_t s = 0; s < 6; ++s) {
                g[s] = static_cast<Zahl>(offen[s] ? kQuadrat : 0);
            }
            if (mit_geschnittenen && i % 3 == 0) {
                geschnitten.push_back(nr);
                gewichte.push_back(g);
            } else {
                k[static_cast<std::size_t>(nr)] = 1;
                wand[static_cast<std::size_t>(nr)] = static_cast<Zahl>(
                    kQuadrat * static_cast<double>(std::count(offen.begin(), offen.end(), false)));
            }
        }
        for (std::size_t s = 0; s < 6; ++s) {
            for (const auto& g : gewichte) {
                nachbarn.push_back(g[s]);
            }
        }
        zeit.assign(geschnitten.size(), 2);
        aufbau.form = {nx + 2, ny + 2, nz + 2};
        aufbau.quadrat.fill(static_cast<Zahl>(kQuadrat));
        aufbau.k = k;
        aufbau.wand = wand;
        aufbau.geschnitten = geschnitten;
        aufbau.nachbarn = nachbarn;
        aufbau.zeit = zeit;
        aufbau.quellzellen = alle;
        aufbau.empfangszellen = alle;
    }

    std::int64_t zelle(std::int64_t a, std::int64_t b, std::int64_t c) const {
        return ((a + 1) * (ny + 2) + b + 1) * (nz + 2) + c + 1;
    }
};

double form(std::int64_t i, std::int64_t n, int ordnung) {
    return std::cos(std::numbers::pi * ordnung * (static_cast<double>(i) + 0.5) /
                    static_cast<double>(n));
}

template <class Zahl>
void mode(std::int64_t nx, bool geschnitten, double toleranz, const char* name) {
    // Ein Stoss in Form der Mode (2, 1, 1): danach p(n) = sin(n w) / sin(w) mal Form
    const Quader<Zahl> q(nx, 7, 5, geschnitten);
    Wellenrechnung<Zahl> rechnung(q.aufbau);
    const std::int64_t schritte = 700;
    const std::size_t zellen = q.alle.size();
    std::vector<double> anregung(static_cast<std::size_t>(schritte) * zellen, 0.0);
    std::vector<double> muster;
    for (std::int64_t i = 0; i < nx * 35; ++i) {
        muster.push_back(form(i / 35, nx, 2) * form(i / 5 % 7, 7, 1) * form(i % 5, 5, 1));
    }
    std::copy(muster.begin(), muster.end(), anregung.begin());
    std::vector<Zahl> druck(static_cast<std::size_t>(schritte) * zellen);
    rechnung.rechne(schritte, anregung, druck);
    double summe = 0;
    for (const double winkel : {2 / static_cast<double>(nx), 1 / 7.0, 1 / 5.0}) {
        summe += kQuadrat * std::pow(std::sin(std::numbers::pi * winkel / 2), 2);
    }
    const double w = 2 * std::asin(std::sqrt(summe));
    double fehler = 0;
    for (std::int64_t n = 0; n < schritte; ++n) {
        const double soll = std::sin(static_cast<double>(n) * w) / std::sin(w);
        for (std::size_t i = 0; i < zellen; ++i) {
            const double ist = druck[static_cast<std::size_t>(n) * zellen + i];
            fehler = std::max(fehler, std::fabs(ist - soll * muster[i]) * std::sin(w));
        }
    }
    pruefung::nahe(fehler, 0, toleranz, name);
}

void aufteilung() {
    // Threads, Abschnitte und seltenes Speichern aendern keine Stelle
    const Quader<float> q(60, 40, 30, true);
    auto aufbau = q.aufbau;
    const std::vector<std::int64_t> quelle{q.zelle(11, 5, 6)};
    const std::vector<std::int64_t> empfang{q.zelle(50, 30, 20), q.zelle(2, 2, 2), q.zelle(11, 6, 6)};
    // Wand x = 0 mit einem Resonanzkreis, Wand x = 59 mit einem Schwinger
    std::vector<std::int64_t> links, rechts;
    for (std::int64_t i = 0; i < 1200; ++i) {
        links.push_back(q.zelle(0, i / 30, i % 30));
        rechts.push_back(q.zelle(59, i / 30, i % 30));
    }
    const std::vector<float> faktor(1200, 0.5f), a1{-1.8f}, a2{0.9f}, b1{0.018f}, b2{-0.019f};
    const std::vector<double> s_faktor(1200, 0.5), k_alt(1200, 0.98), k_druck(1200, 0.05),
        feder(1200, 0.01);
    aufbau.kreise.push_back({links, faktor, a1, a2, b1, b2});
    aufbau.schwinger.push_back(Wandschwinger{rechts, s_faktor, k_alt, k_druck, feder});
    aufbau.quellzellen = quelle;
    aufbau.empfangszellen = empfang;
    std::vector<double> anregung;
    for (int n = 0; n < 300; ++n) {
        anregung.push_back(n < 40 ? std::sin(0.3 * n) : 0.0);
    }
    const auto rechne = [&](int threads, std::int64_t abschnitt, std::int64_t jeder) {
        Wellenrechnung<float> rechnung(aufbau);
        std::vector<float> druck;
        for (std::int64_t von = 0; von < 300; von += abschnitt) {
            const auto n = static_cast<std::size_t>(std::min<std::int64_t>(abschnitt, 300 - von));
            const std::span<const double> teil(anregung.data() + von, n);
            std::vector<float> stueck((n + static_cast<std::size_t>(jeder) - 1) /
                                      static_cast<std::size_t>(jeder) * 3);
            rechnung.rechne(static_cast<std::int64_t>(n), teil, stueck, jeder, threads);
            druck.insert(druck.end(), stueck.begin(), stueck.end());
        }
        return druck;
    };
    const auto soll = rechne(1, 1, 1);  // ein Schritt je Aufruf
    pruefung::wahr(*std::max_element(soll.begin(), soll.end()) > 1e-3f, "Schall kommt an");
    pruefung::wahr(rechne(1, 300, 1) == soll, "Mehrere Schritte je Kachel aendern nichts");
    pruefung::wahr(rechne(8, 300, 1) == soll, "Threads aendern nichts");
    pruefung::wahr(rechne(5, 77, 1) == soll, "Abschnitte aendern nichts");
    const auto selten = rechne(8, 300, 4);
    bool gleich = selten.size() == 75 * 3;
    for (std::size_t i = 0; gleich && i < selten.size(); ++i) {
        gleich = selten[i] == soll[i / 3 * 12 + i % 3];
    }
    pruefung::wahr(gleich, "Jeder vierte Schritt gespeichert");
}

void ungueltig() {
    Quader<double> q(4, 4, 4);
    const auto baue = [&] { Wellenrechnung<double> r(q.aufbau); };
    const std::vector<std::int64_t> rand{0};
    q.aufbau.quellzellen = rand;
    pruefung::wirft<std::invalid_argument>(baue, "Quelle in einer Randzelle");
    q.aufbau.quellzellen = q.alle;
    q.k[0] = 1;
    pruefung::wirft<std::invalid_argument>(baue, "Randzelle ist belegt");
    q.k[0] = 0;
    q.aufbau.form[0] = 0;
    pruefung::wirft<std::invalid_argument>(baue, "Gitter ist zu klein");
    q.aufbau.form[0] = 6;
    Wellenrechnung<double> r(q.aufbau);
    std::vector<double> zu_kurz(3);
    pruefung::wirft<std::invalid_argument>([&] { r.rechne(1, zu_kurz, zu_kurz); },
                                           "Anregung passt nicht");
}
}  // namespace

int main() {
    mode<double>(9, false, 1e-10, "Raummode im Quader");
    mode<double>(9, true, 1e-10, "Raummode mit geschnittenen Zellen");
    mode<double>(1, false, 1e-10, "Gitter mit einer Ebene");
    mode<float>(40, true, 1e-3, "Raummode mit 32 Bit");
    aufteilung();
    ungueltig();
    return pruefung::fehler == 0 ? 0 : 1;
}
