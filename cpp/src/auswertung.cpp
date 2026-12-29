// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/auswertung.hpp"

#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <vector>

namespace akufora {

namespace {

constexpr double kNan = std::numeric_limits<double>::quiet_NaN();
constexpr double kInf = std::numeric_limits<double>::infinity();
constexpr std::size_t kGruppe = 8;  // so viele Baender laufen zusammen durch die Vektoreinheit

void verlange(bool ok, const char* was) {
    if (!ok) {
        throw std::invalid_argument(was);
    }
}

using Reihe = std::array<double, kGruppe>;

/// Bis zu kGruppe Baender einer Filterbank; ueberzaehlige haben nur Nullen.
class Bandgruppe {
public:
    Bandgruppe(const Filterbank& bank, std::size_t erstes) : stufen_(bank.teilfilter) {
        const std::size_t anzahl = std::min(kGruppe, bank.baender - erstes);
        for (std::size_t s = 0; s < bank.teilfilter; ++s) {
            for (std::size_t i = 0; i < anzahl; ++i) {
                const std::size_t wo = s * bank.baender + erstes + i;
                for (std::size_t k = 0; k < 5; ++k) {
                    stufen_[s].k[k][i] = bank.koeffizienten[5 * wo + k];
                }
                stufen_[s].anfang[0][i] = bank.anfang[2 * wo];
                stufen_[s].anfang[1][i] = bank.anfang[2 * wo + 1];
            }
        }
    }

    /// Stellt den Zustand auf eine lange gleichbleibende Eingabe.
    void beginne(const Reihe& wert) {
        for (Stufe& s : stufen_) {
            for (std::size_t i = 0; i < kGruppe; ++i) {
                s.z0[i] = s.anfang[0][i] * wert[i];
                s.z1[i] = s.anfang[1][i] * wert[i];
            }
        }
    }

    void schritt(Reihe& x) {
        for (Stufe& s : stufen_) {
            for (std::size_t i = 0; i < kGruppe; ++i) {
                const double y = s.k[0][i] * x[i] + s.z0[i];
                s.z0[i] = s.k[1][i] * x[i] - s.k[3][i] * y + s.z1[i];
                s.z1[i] = s.k[2][i] * x[i] - s.k[4][i] * y;
                x[i] = y;
            }
        }
    }

private:
    struct Stufe {
        std::array<Reihe, 5> k{};  // b0, b1, b2, a1, a2
        std::array<Reihe, 2> anfang{};
        Reihe z0{}, z1{};
    };
    std::vector<Stufe> stufen_;
};

/// Filtert eine Folge vor und zurueck; nimm(t, Werte der Gruppe) laeuft von hinten nach vorn.
template <class Abnehmer>
void vor_und_zurueck(std::span<const double> x, std::size_t rand, Bandgruppe& filter,
                     std::vector<Reihe>& zwischen, const Abnehmer& nimm) {
    const std::size_t n = x.size();
    zwischen.resize(n + 2 * rand);
    // Beide Enden punktgespiegelt verlaengert
    const auto wert = [&](std::size_t i) {
        if (i < rand) {
            return 2 * x[0] - x[rand - i];
        }
        i -= rand;
        return i < n ? x[i] : 2 * x[n - 1] - x[2 * n - 2 - i];
    };
    Reihe w;
    w.fill(wert(0));
    filter.beginne(w);
    for (std::size_t i = 0; i < zwischen.size(); ++i) {
        zwischen[i].fill(wert(i));
        filter.schritt(zwischen[i]);
    }
    filter.beginne(zwischen.back());
    for (std::size_t i = zwischen.size(); i-- > rand;) {
        w = zwischen[i];
        filter.schritt(w);
        if (i < n + rand) {
            nimm(i - rand, w);
        }
    }
}

std::size_t pruefe(std::span<const double> druck, std::size_t plaetze, const Filterbank& bank) {
    const std::size_t stellen = bank.teilfilter * bank.baender;
    verlange(stellen > 0 && bank.koeffizienten.size() == 5 * stellen &&
                 bank.anfang.size() == 2 * stellen,
             "Filterbank hat falsche Groessen");
    verlange(plaetze > 0 && druck.size() % plaetze == 0, "druck hat eine falsche Groesse");
    const std::size_t n = druck.size() / plaetze;
    verlange(n > bank.rand, "Impulsantwort ist zu kurz zum Filtern");
    return n;
}

double restenergie(std::span<const double> e) {
    const std::size_t viertel = e.size() / 4;
    if (viertel == 0) {
        return kInf;
    }
    double letztes = 0, vorletztes = 0;
    for (std::size_t i = 0; i < viertel; ++i) {
        letztes += e[e.size() - viertel + i];
        vorletztes += e[e.size() - 2 * viertel + i];
    }
    if (letztes <= 0) {
        return 0;
    }
    return letztes < vorletztes ? letztes * letztes / (vorletztes - letztes) : kInf;
}

/// Nachhallzeit aus der Regressionsgeraden der Abklingkurve zwischen zwei Pegeln.
double nachhallzeit(std::span<const double> pegel, double rest_anteil, double dt, double oben,
                    double unten) {
    if (!(rest_anteil <= std::pow(10.0, (unten - 10) / 10))) {
        return kNan;
    }
    // Die Kurve faellt, der Bereich haengt also zusammen
    const auto ende = std::find_if(pegel.begin(), pegel.end(), [&](double p) { return p < unten; });
    const auto von = std::find_if(pegel.begin(), ende, [&](double p) { return p <= oben; });
    const auto n = static_cast<std::size_t>(ende - von);
    if (n < 3) {
        return kNan;
    }
    double summe = 0;
    for (auto p = von; p != ende; ++p) {
        summe += *p;
    }
    const double mitte = (static_cast<double>(n) - 1) / 2, mittel = summe / static_cast<double>(n);
    double kovarianz = 0, varianz = 0;
    for (std::size_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(i) - mitte;
        kovarianz += t * (von[static_cast<std::ptrdiff_t>(i)] - mittel);
        varianz += t * t;
    }
    const double steigung = kovarianz / varianz / dt;
    return steigung < 0 ? -60 / steigung : kNan;
}

/// Energie bis zu einem Zeitpunkt, innerhalb eines Zeitschritts linear aufgeteilt.
double bis(std::span<const double> kumuliert, double zeit_s, double dt) {
    const double lage = zeit_s / dt;
    const auto i = static_cast<std::size_t>(lage);
    if (i >= kumuliert.size()) {
        return kumuliert.back();
    }
    const double davor = i ? kumuliert[i - 1] : 0.0;
    return davor + (lage - static_cast<double>(i)) * (kumuliert[i] - davor);
}

}  // namespace

void bandenergie_je_schritt(std::span<const double> druck, std::size_t plaetze,
                            const Filterbank& bank, std::span<const std::int64_t> grenzen,
                            std::span<double> energie) {
    const std::size_t n = pruefe(druck, plaetze, bank);
    verlange(!grenzen.empty() && std::is_sorted(grenzen.begin(), grenzen.end()) &&
                 grenzen.front() >= 0 && static_cast<std::size_t>(grenzen.back()) <= n,
             "grenzen muessen aufsteigen und in der Impulsantwort liegen");
    const std::size_t schritte = grenzen.size() - 1, baender = bank.baender;
    verlange(energie.size() == plaetze * schritte * baender, "energie hat eine falsche Groesse");
    const std::size_t gruppen = (baender + kGruppe - 1) / kGruppe;
    oneapi::tbb::parallel_for(std::size_t{0}, plaetze * gruppen, [&](std::size_t auftrag) {
        thread_local std::vector<Reihe> zwischen;
        const std::size_t p = auftrag / gruppen, erstes = auftrag % gruppen * kGruppe;
        const std::size_t anzahl = std::min(kGruppe, baender - erstes);
        Bandgruppe filter(bank, erstes);
        double* ziel = energie.data() + p * schritte * baender + erstes;
        for (std::size_t s = 0; s < schritte; ++s) {
            std::fill_n(ziel + s * baender, anzahl, 0.0);
        }
        std::size_t s = schritte;  // Schritt, in dem die Werte gerade liegen, plus 1
        Reihe summe{};
        const auto lege_ab = [&] {
            for (std::size_t i = 0; s > 0 && i < anzahl; ++i) {
                ziel[(s - 1) * baender + i] = summe[i];
            }
            summe.fill(0);
        };
        vor_und_zurueck(druck.subspan(p * n, n), bank.rand, filter, zwischen,
                        [&](std::size_t t, const Reihe& w) {
                            const auto lage = static_cast<std::int64_t>(t);
                            if (lage >= grenzen.back()) {
                                return;
                            }
                            while (s > 0 && lage < grenzen[s - 1]) {
                                lege_ab();
                                --s;
                            }
                            for (std::size_t i = 0; i < kGruppe; ++i) {
                                summe[i] += w[i] * w[i];
                            }
                        });
        lege_ab();
    });
}

void filtere(std::span<const double> druck, std::size_t plaetze, const Filterbank& bank,
             std::span<double> ergebnis) {
    const std::size_t n = pruefe(druck, plaetze, bank);
    verlange(ergebnis.size() == druck.size(), "ergebnis hat eine falsche Groesse");
    oneapi::tbb::parallel_for(std::size_t{0}, plaetze, [&](std::size_t p) {
        thread_local std::vector<Reihe> zwischen;
        Bandgruppe filter(bank, 0);
        double* ziel = ergebnis.data() + p * n;
        vor_und_zurueck(druck.subspan(p * n, n), bank.rand, filter, zwischen,
                        [&](std::size_t t, const Reihe& w) { ziel[t] = w[0]; });
    });
}

void kennwerte(std::span<const double> energie, std::span<const double> beginn_s,
               std::size_t baender, double aufloesung_s, std::span<double> werte) {
    const std::size_t plaetze = beginn_s.size();
    verlange(aufloesung_s > 0, "aufloesung_s muss groesser 0 sein");
    verlange(werte.size() == 7 * plaetze * baender, "werte hat eine falsche Groesse");
    std::fill(werte.begin(), werte.end(), kNan);
    if (plaetze * baender == 0) {
        return;
    }
    verlange(energie.size() % (plaetze * baender) == 0, "energie hat eine falsche Groesse");
    const std::size_t schritte = energie.size() / (plaetze * baender);
    const double dt = aufloesung_s;
    oneapi::tbb::parallel_for(std::size_t{0}, plaetze, [&](std::size_t p) {
        const double beginn = beginn_s[p];
        if (!std::isfinite(beginn) || beginn >= static_cast<double>(schritte) * dt) {
            return;
        }
        thread_local std::vector<double> e, kumuliert, pegel;
        e.resize(schritte);
        kumuliert.resize(schritte);
        for (std::size_t b = 0; b < baender; ++b) {
            const double* quelle = energie.data() + p * schritte * baender + b;
            double gesamt = 0, moment = 0;
            for (std::size_t t = 0; t < schritte; ++t) {
                e[t] = quelle[t * baender];
                gesamt += e[t];
                moment += e[t] * (static_cast<double>(t) + 0.5) * dt;
                kumuliert[t] = gesamt;
            }
            if (!(gesamt > 0)) {
                continue;
            }
            const auto setze = [&](std::size_t was, double wert) {
                werte[(was * plaetze + p) * baender + b] = wert;
            };
            const std::span<const double> ab =
                std::span<const double>(e).subspan(static_cast<std::size_t>(beginn / dt));
            pegel.resize(ab.size());
            double rest = 0;
            for (std::size_t t = ab.size(); t-- > 0;) {
                rest += ab[t];
                pegel[t] = rest;
            }
            if (rest > 0) {
                const double anteil = restenergie(ab) / rest;
                for (double& w : pegel) {
                    w = 10 * std::log10(w / rest);
                }
                setze(0, nachhallzeit(pegel, anteil, dt, -5, -25));
                setze(1, nachhallzeit(pegel, anteil, dt, -5, -35));
                setze(2, nachhallzeit(pegel, anteil, dt, 0, -10));
            }
            const double frueh50 = bis(kumuliert, beginn + 0.05, dt);
            const double frueh80 = bis(kumuliert, beginn + 0.08, dt);
            setze(3, 10 * std::log10(frueh50 / std::max(gesamt - frueh50, 0.0)));
            setze(4, 10 * std::log10(frueh80 / std::max(gesamt - frueh80, 0.0)));
            setze(5, frueh50 / gesamt);
            setze(6, std::max(moment / gesamt - beginn, 0.0));
        }
    });
}

}  // namespace akufora
