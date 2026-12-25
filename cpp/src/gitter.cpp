// SPDX-License-Identifier: GPL-3.0-or-later
#include "raumakustik/gitter.hpp"

#include <oneapi/tbb/blocked_range.h>
#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <utility>

namespace raumakustik {

namespace {

using Index = std::int64_t;

void verlange(bool ok, const char* was) {
    if (!ok) {
        throw std::invalid_argument(was);
    }
}

double komponente(const Vektor& v, int achse) { return v[achse]; }

/// Kleinster und groesster Wert der Ecken auf einer Achse.
std::pair<double, double> ausdehnung(const Polygon& f, int achse) {
    double unten = std::numeric_limits<double>::infinity(), oben = -unten;
    for (const Vektor& e : f.ecken_m()) {
        unten = std::min(unten, komponente(e, achse));
        oben = std::max(oben, komponente(e, achse));
    }
    return {unten, oben};
}

/// Flaeche mit den Linien, die ihr Huellquader enthaelt: Nummern [von, bis) in x und y.
struct Kandidat {
    const Polygon* flaeche;
    Index x_von, x_bis, y_von, y_bis;
};

std::vector<Kandidat> kandidaten(const Raum& raum, const Linienschar& l) {
    const int a = l.achse == 0 ? 1 : 0, b = l.achse == 2 ? 1 : 2;
    const auto bereich = [](std::span<const double> w, std::pair<double, double> grenzen) {
        return std::pair<Index, Index>(
            std::lower_bound(w.begin(), w.end(), grenzen.first) - w.begin(),
            std::upper_bound(w.begin(), w.end(), grenzen.second) - w.begin());
    };
    std::vector<Kandidat> ergebnis;
    for (const Polygon& f : raum.flaechen()) {
        if (std::abs(komponente(f.normale(), l.achse)) < 1e-9) {
            continue;
        }
        const auto [x_von, x_bis] = bereich(l.x_m, ausdehnung(f, a));
        const auto [y_von, y_bis] = bereich(l.y_m, ausdehnung(f, b));
        if (x_von < x_bis && y_von < y_bis) {
            ergebnis.push_back({&f, x_von, x_bis, y_von, y_bis});
        }
    }
    return ergebnis;
}

/// Schnittpunkte der Linien mit x-Nummern [von, bis), geordnet nach Linie und Ort.
void sammle(const std::vector<Kandidat>& flaechen, const Linienschar& l, Index von, Index bis,
            std::vector<Schnittpunkt>& ergebnis) {
    const int a = l.achse == 0 ? 1 : 0, b = l.achse == 2 ? 1 : 2;
    const auto ny = static_cast<Index>(l.y_m.size());
    ergebnis.clear();
    for (const Kandidat& k : flaechen) {
        const Vektor& n = k.flaeche->normale();
        const Vektor& ecke = k.flaeche->ecken_m()[0];
        const double laengs = komponente(n, l.achse);
        for (Index i = std::max(von, k.x_von); i < std::min(bis, k.x_bis); ++i) {
            const double x = l.x_m[static_cast<std::size_t>(i)];
            const double teil = (x - komponente(ecke, a)) * komponente(n, a);
            for (Index j = k.y_von; j < k.y_bis; ++j) {
                const double y = l.y_m[static_cast<std::size_t>(j)];
                const double ort = komponente(ecke, l.achse) -
                                   (teil + (y - komponente(ecke, b)) * komponente(n, b)) / laengs;
                const Vektor punkt = l.achse == 0   ? Vektor{ort, x, y}
                                     : l.achse == 1 ? Vektor{x, ort, y}
                                                    : Vektor{x, y, ort};
                if (k.flaeche->enthaelt(punkt)) {
                    ergebnis.push_back({i * ny + j, ort, std::abs(laengs)});
                }
            }
        }
    }
    std::stable_sort(ergebnis.begin(), ergebnis.end(),
                     [](const Schnittpunkt& p, const Schnittpunkt& q) {
                         return p.linie != q.linie ? p.linie < q.linie : p.ort_m < q.ort_m;
                     });
}

void pruefe(const Linienschar& l) {
    verlange(l.achse >= 0 && l.achse < 3, "Achse muss 0, 1 oder 2 sein");
    verlange(std::is_sorted(l.x_m.begin(), l.x_m.end()) &&
                 std::is_sorted(l.y_m.begin(), l.y_m.end()),
             "Linien muessen aufsteigend geordnet sein");
}

}  // namespace

std::vector<Schnittpunkt> schnitte(const Raum& raum, const Linienschar& linien) {
    pruefe(linien);
    const auto flaechen = kandidaten(raum, linien);
    std::vector<std::vector<Schnittpunkt>> teile(linien.x_m.size());
    oneapi::tbb::parallel_for(std::size_t{0}, teile.size(), [&](std::size_t i) {
        sammle(flaechen, linien, static_cast<Index>(i), static_cast<Index>(i) + 1, teile[i]);
    });
    std::vector<Schnittpunkt> ergebnis;
    for (const auto& teil : teile) {
        ergebnis.insert(ergebnis.end(), teil.begin(), teil.end());
    }
    return ergebnis;
}

void linienanteile(const Raum& raum, std::span<const double> x_m, std::span<const double> y_m,
                   std::int64_t je_x, std::int64_t je_y, double unten_m, double zelle_m,
                   std::int64_t zellen_z, std::span<double> anteil, std::span<double> unterseite) {
    const Linienschar linien{2, x_m, y_m};
    pruefe(linien);
    const auto lx = static_cast<Index>(x_m.size()), ly = static_cast<Index>(y_m.size());
    verlange(je_x > 0 && je_y > 0 && lx % je_x == 0 && ly % je_y == 0 && zellen_z > 0 &&
                 zelle_m > 0,
             "Linien verteilen sich nicht gleichmaessig auf die Zellen");
    const Index nx = lx / je_x, ny = ly / je_y;
    const auto groesse = static_cast<std::size_t>(nx * ny * zellen_z);
    verlange(anteil.size() == groesse && unterseite.size() == groesse,
             "Zielfelder passen nicht zu den Zellen");
    const auto flaechen = kandidaten(raum, linien);
    const double gewicht = 1.0 / static_cast<double>(je_x * je_y);
    oneapi::tbb::parallel_for(Index{0}, nx, [&](Index i) {
        const auto scheibe = static_cast<std::size_t>(ny * zellen_z);
        double* stueck = anteil.data() + static_cast<std::size_t>(i) * scheibe;
        double* kante = unterseite.data() + static_cast<std::size_t>(i) * scheibe;
        std::fill_n(stueck, scheibe, 0.0);
        std::fill_n(kante, scheibe, 0.0);
        std::vector<Schnittpunkt> punkte;
        sammle(flaechen, linien, i * je_x, (i + 1) * je_x, punkte);
        // Von oben gezaehlt beginnt mit jedem ungeraden Schnittpunkt der Raum und endet mit jedem
        // geraden: Laenge im Raum = Summe von +- (Stueck der Zelle unterhalb des Schnittpunkts)
        Index linie = -1;
        double zeichen = gewicht;
        for (auto p = punkte.rbegin(); p != punkte.rend(); ++p) {
            zeichen = p->linie == linie ? -zeichen : gewicht;
            linie = p->linie;
            const double hoehe = (p->ort_m - unten_m) / zelle_m;
            const double boden =
                std::clamp(std::floor(hoehe), 0.0, static_cast<double>(zellen_z - 1));
            const auto z = static_cast<std::size_t>(p->linie % ly / je_y * zellen_z) +
                           static_cast<std::size_t>(boden);
            stueck[z] += zeichen * (hoehe - boden);
            kante[z] += zeichen;
        }
        // Alle Zellen unter dem Schnittpunkt zaehlen ganz
        for (Index y = 0; y < ny; ++y) {
            double summe = 0;
            for (Index z = (y + 1) * zellen_z - 1; z >= y * zellen_z; --z) {
                const double hier = kante[z];
                summe += hier;
                stueck[z] = stueck[z] + summe - hier;
                kante[z] = summe;
            }
        }
    });
}

void naechste_zum_punkt(const Raum& raum, std::span<const Vektor> punkte,
                        std::span<const std::int64_t> nummern, double nah_m,
                        std::span<std::int64_t> ergebnis) {
    verlange(ergebnis.size() == punkte.size(), "Ergebnis passt nicht zu den Punkten");
    struct Quader {
        const Polygon* flaeche;
        std::array<double, 3> unten, oben;
    };
    std::vector<Quader> quader;
    for (const Index nr : nummern) {
        if (nr < 0 || nr >= static_cast<Index>(raum.flaechen().size())) {
            throw std::out_of_range("Flaeche gibt es nicht");
        }
        Quader q{&raum.flaechen()[static_cast<std::size_t>(nr)], {}, {}};
        for (int achse = 0; achse < 3; ++achse) {
            const auto grenzen = ausdehnung(*q.flaeche, achse);
            q.unten[static_cast<std::size_t>(achse)] = grenzen.first;
            q.oben[static_cast<std::size_t>(achse)] = grenzen.second;
        }
        quader.push_back(q);
    }
    oneapi::tbb::parallel_for(
        oneapi::tbb::blocked_range<std::size_t>(0, punkte.size(), 256), [&](const auto& teil) {
            for (std::size_t i = teil.begin(); i < teil.end(); ++i) {
                const Vektor& p = punkte[i];
                const std::array<double, 3> ort{p.x, p.y, p.z};
                double bester = std::numeric_limits<double>::infinity();
                std::ptrdiff_t wahl = -1;
                // Erst nur Flaechen, deren Huellquader hoechstens nah_m entfernt ist. Liegt dort
                // keine naeher als nah_m, zaehlen danach alle.
                for (const bool alle : {false, true}) {
                    if (alle && bester <= nah_m) {
                        break;
                    }
                    for (std::size_t q = 0; q < quader.size(); ++q) {
                        double abstand = 0;  // zum Huellquader, groesste Achse
                        for (std::size_t a = 0; a < 3; ++a) {
                            abstand = std::max({abstand, quader[q].unten[a] - ort[a],
                                                ort[a] - quader[q].oben[a]});
                        }
                        // Weiter weg als die bisher beste kann sie nicht gewinnen
                        if ((!alle && abstand > nah_m) || abstand > bester) {
                            continue;
                        }
                        const double entfernung = quader[q].flaeche->entfernung_m(p);
                        if (entfernung < bester - 1e-9) {  // sonst gilt die erste
                            bester = entfernung;
                            wahl = static_cast<std::ptrdiff_t>(q);
                        }
                    }
                }
                ergebnis[i] = wahl < 0 ? -1 : nummern[static_cast<std::size_t>(wahl)];
            }
        });
}

}  // namespace raumakustik
