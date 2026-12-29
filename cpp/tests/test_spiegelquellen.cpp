// SPDX-License-Identifier: GPL-3.0-or-later
// Spiegelquellen, phasenrichtige Summe und Wege um Kanten.
#include "akufora/spiegelquellen.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <vector>

#include "pruefung.hpp"
#include "raeume.hpp"
#include "akufora/beugung.hpp"

using akufora::bandenergie_kohaerent;
using akufora::Beugungskanten;
using akufora::Polygon;
using akufora::Raum;
using akufora::Vektor;
using Index = std::int64_t;

namespace {
constexpr double kPi = std::numbers::pi;
const std::vector<Vektor> kQuader{{0, 0, 0}, {10, 0, 0}, {10, 8, 0}, {0, 8, 0}};

void bilder_im_quader() {
    const Raum raum(extrusion(kQuader, 4));
    const Vektor quelle{2, 3, 1};
    const std::vector<Vektor> punkte{{7.1, 5.3, 1.7}};
    const auto bilder = spiegelbilder(raum, quelle, punkte, 3);
    // Im Quader gibt es 1, 6, 18 und 38 verschiedene Bilder je Ordnung
    std::vector<int> zahl(4);
    bool richtig = true;
    for (const auto& b : bilder) {
        ++zahl[b.folge.size()];
        // Bildorte liegen bei +-x + 2 n Lx usw.
        for (int a = 0; a < 3; ++a) {
            const double laenge = std::array{10.0, 8.0, 4.0}[static_cast<std::size_t>(a)];
            const double plus = (b.ort_m[a] - quelle[a]) / (2 * laenge);
            const double minus = (b.ort_m[a] + quelle[a]) / (2 * laenge);
            richtig &= std::min(std::fabs(plus - std::round(plus)),
                                std::fabs(minus - std::round(minus))) < 1e-9;
        }
    }
    pruefung::wahr(zahl == std::vector<int>{1, 6, 18, 38}, "Quader: Zahl der Bilder je Ordnung");
    pruefung::wahr(richtig, "Quader: Bildorte");
}

void verdeckt() {
    const Raum raum(extrusion({{0, 0, 0}, {10, 0, 0}, {10, 4, 0}, {4, 4, 0}, {4, 10, 0}, {0, 10, 0}},
                              5));
    const std::vector<Vektor> punkte{{2, 9, 1}, {8, 1, 2}};
    const auto bilder = spiegelbilder(raum, {9, 2, 1}, punkte, 0);
    pruefung::wahr(bilder.size() == 1 && bilder[0].punkte == std::vector<Index>{1},
                   "L-Raum: Direktschall nur mit Sicht");
}

void summe() {
    // Zwei Anteile: |a|^2 + |b|^2 + 2 a b cos(2 pi f dt) sinc(B dt)
    const std::vector<std::complex<double>> druck{2.0, 2.0, 3.0, 0.0}, gang{1.0};
    const std::vector<double> zeit{0.01, 0.0, 0.0123, 0.0}, mitte{100.0}, breite{23.0};
    const std::vector<Index> filter{0, 0};
    std::vector<double> energie(2);
    bandenergie_kohaerent({druck, zeit, filter, gang, mitte, breite}, energie);
    const double x = kPi * 23 * 0.0023;
    pruefung::nahe(energie[0], 13 + 12 * std::cos(2 * kPi * 100 * 0.0023) * std::sin(x) / x, 1e-12,
                   "Summe: Interferenz im Band");
    pruefung::nahe(energie[1], 4, 1e-12, "Summe: ein Anteil");
    // Dasselbe Band in vier gleichen Teilen, mit einem Filter, der die Phase dreht
    const std::vector<std::complex<double>> dreht{1.0, 1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0};
    const std::vector<double> mitten{100 - 23 * 0.375, 100 - 23 * 0.125, 100 + 23 * 0.125,
                                     100 + 23 * 0.375};
    const std::vector<double> viertel{23.0 / 4};
    const std::vector<Index> filter2{0, 1};
    std::vector<double> energie2(2);
    bandenergie_kohaerent({druck, zeit, filter2, dreht, mitten, viertel}, energie2);
    pruefung::nahe(energie[0] + energie2[0], 26, 1e-10, "Summe: Filter kehrt die Phase um");
    pruefung::wirft<std::invalid_argument>(
        [&] { bandenergie_kohaerent({druck, zeit, filter2, gang, mitte, breite}, energie); },
        "Summe: Filter fehlt");
}

void beugung() {
    // Freier Quader 1 x 4 x 2 m im Raum; Quelle und Platz auf beiden Seiten
    auto flaechen = extrusion(kQuader, 4);
    for (const Polygon& f :
         extrusion({{4, 2, 0}, {5, 2, 0}, {5, 6, 0}, {4, 6, 0}}, 2, Vektor{0, 0, 0.5})) {
        flaechen.emplace_back(std::vector<Vektor>(f.ecken_m().rbegin(), f.ecken_m().rend()));
    }
    const Raum raum(std::move(flaechen));
    std::vector<Vektor> anfang, ende, normale;
    std::vector<Index> nummer;
    for (std::size_t i = 0; i < raum.flaechen().size(); ++i) {
        const Polygon& f = raum.flaechen()[i];
        for (std::size_t e = 0; e < f.ecken_m().size(); ++e) {
            anfang.push_back(f.ecken_m()[e]);
            ende.push_back(f.ecken_m()[(e + 1) % f.ecken_m().size()]);
            normale.push_back(f.normale());
            nummer.push_back(static_cast<Index>(i));
        }
    }
    const auto paare = finde_kantenpaare(anfang, ende, normale);
    bool rechtwinklig = paare.size() == 12;
    std::vector<Vektor> start, richtung, flaeche, quer;
    std::vector<double> laenge, oeffnung;
    std::vector<Index> ebenen, je_flaeche, einzeln;
    for (const auto& p : paare) {
        rechtwinklig &= std::fabs(p.oeffnung - 1.5 * kPi) < 1e-9;
        const auto i = static_cast<std::size_t>(p.erste), k = static_cast<std::size_t>(p.zweite);
        const Vektor t = (1 / betrag(ende[i] - anfang[i])) * (ende[i] - anfang[i]);
        start.push_back(anfang[i] + p.von_m * t);
        richtung.push_back(t);
        laenge.push_back(p.laenge_m);
        flaeche.push_back(kreuz(normale[i], t));
        quer.push_back(normale[i]);
        oeffnung.push_back(p.oeffnung);
        ebenen.push_back(nummer[i]);
        ebenen.push_back(nummer[k]);
    }
    pruefung::wahr(rechtwinklig, "Quader hat 12 Kanten mit 270 Grad");
    for (std::size_t i = 0; i < raum.flaechen().size(); ++i) {
        je_flaeche.push_back(static_cast<Index>(i));
    }
    for (Index i = 0; i < static_cast<Index>(paare.size()); ++i) {
        for (Index j = 0; j < static_cast<Index>(paare.size()); ++j) {
            const auto a = static_cast<std::size_t>(i), b = static_cast<std::size_t>(j);
            const bool gemeinsam = ebenen[2 * a] == ebenen[2 * b] || ebenen[2 * a] == ebenen[2 * b + 1] ||
                                   ebenen[2 * a + 1] == ebenen[2 * b] ||
                                   ebenen[2 * a + 1] == ebenen[2 * b + 1];
            if (i == j || (gemeinsam && std::fabs(skalar(richtung[a], richtung[b])) > 0.999)) {
                einzeln.push_back(i);
                einzeln.push_back(j);
            }
        }
    }
    const Beugungskanten kanten{start, richtung, laenge, flaeche, quer, oeffnung, ebenen, je_flaeche};
    const Vektor quelle{2, 4, 1.5};
    const std::vector<Vektor> punkte{{7, 4, 1.5}};
    const std::vector<Index> zellen{0}, groesse{1};
    // Ueber die Oberseite: 2 m bis zur Kante, 1 m hoch; 1 m Tiefe; dahinter wie davor. Unten
    // ebenso, an den Seiten 2 m quer
    const auto wege = beugungswege(raum, kanten, einzeln, quelle, punkte, zellen, groesse, {}, 0, false);
    std::vector<double> laengen;
    for (const auto& w : wege) {
        const double weg = betrag(w.ort_1 - quelle) + betrag(w.ort_2 - w.ort_1) +
                           betrag(punkte[0] - w.ort_2);
        pruefung::nahe(weg, 5 + w.umweg_m, 1e-12, "Beugung: Umweg");
        laengen.push_back(weg);
    }
    std::sort(laengen.begin(), laengen.end());
    pruefung::wahr(laengen.size() == 4, "Beugung: Wege um alle vier Seiten");
    pruefung::nahe(laengen.front(), 1 + 2 * std::sqrt(5.0), 1e-12, "Beugung: oben");
    pruefung::nahe(laengen.back(), 1 + 2 * std::sqrt(8.0), 1e-12, "Beugung: seitlich");
    const auto mehr = beugungswege(raum, kanten, einzeln, quelle, punkte, zellen, groesse, {}, 2, false);
    bool ueber_boden = false;
    for (const auto& w : mehr) {
        ueber_boden |= w.vor == 4 && w.nach == 4;
    }
    pruefung::wahr(ueber_boden, "Beugung: Boden davor und danach");
}

/// Zwei Anteile mit linearem Verlauf und eigenem Filter gegen die direkt berechnete Summe.
void spektrum() {
    const std::size_t n = 2500;
    const double beginn = 100, abstand = 0.25;
    const std::vector<std::complex<double>> druck{{1, 0.5}, {2, 0}, {0, 1}, {0.3, 0}, {0, 0}, {1, 1}};
    const std::vector<double> zeit{0.0123, 0.456};
    const std::vector<Index> filter{0, 1};
    std::vector<std::complex<double>> gang(2 * n, 1.0), summe(n);
    std::fill(gang.begin() + n, gang.end(), std::complex<double>(0, 2));
    std::vector<Index> band(n);
    std::vector<double> gewicht(n);
    for (std::size_t k = 0; k < n; ++k) {
        band[k] = k < 1003 ? 0 : 1;
        gewicht[k] = static_cast<double>(k % 1003) / 1003;
    }
    akufora::spektrum_kohaerent({druck, zeit, filter, gang, band, gewicht, beginn, abstand}, summe);
    double fehler = 0;
    for (std::size_t k = 0; k < n; ++k) {
        std::complex<double> soll = 0;
        for (std::size_t a = 0; a < 2; ++a) {
            const auto b = static_cast<std::size_t>(band[k]);
            const auto d = (1 - gewicht[k]) * druck[3 * a + b] + gewicht[k] * druck[3 * a + b + 1];
            const double f = beginn + static_cast<double>(k) * abstand;
            soll += d * gang[a * n + k] * std::polar(1.0, -2 * kPi * f * zeit[a]);
        }
        fehler = std::max(fehler, std::abs(summe[k] - soll));
    }
    pruefung::nahe(fehler, 0, 1e-11, "Spektrum der Summe");
}
}  // namespace

int main() {
    spektrum();
    bilder_im_quader();
    verdeckt();
    summe();
    beugung();
    return pruefung::fehler == 0 ? 0 : 1;
}
