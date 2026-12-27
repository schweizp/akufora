// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/beugungsformel.hpp"

#include <oneapi/tbb/blocked_range.h>
#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <vector>

namespace akufora {

namespace {

using Komplex = std::complex<double>;
constexpr double kPi = std::numbers::pi;
constexpr double kDick = 1.0;  // Kantenabstand mal Wellenzahl, ab dem zwei Kanten getrennt wirken
constexpr std::array kAusblenden{0.5, 2.0};   // Umweg in halben Wellenlaengen
constexpr std::array kAusblendenM{0.5, 1.0};  // Umweg in m

// F(x) = j sqrt(pi x) exp(-j pi/4) w(sqrt(x) exp(3j pi/4)) mit der Faddeeva-Funktion w. Diese als
// Reihe nach J. A. C. Weideman, SIAM J. Numer. Anal. 31 (1994), 1497-1518
constexpr std::size_t kGlieder = 32;

struct Reihe {
    double weite = std::sqrt(static_cast<double>(kGlieder) / std::numbers::sqrt2);
    std::array<double, kGlieder> glied{};

    Reihe() {
        const int stellen = 2 * static_cast<int>(kGlieder);
        for (int m = -stellen + 1; m < stellen; ++m) {
            const double winkel = m * kPi / stellen, t = weite * std::tan(winkel / 2);
            const double wert = std::exp(-t * t) * (weite * weite + t * t) / (2 * stellen);
            for (std::size_t n = 0; n < kGlieder; ++n) {
                glied[n] += wert * std::cos(static_cast<double>(n + 1) * winkel);
            }
        }
    }
};

/// Rechnet fuer alle Wellenzahlen zugleich, damit der Compiler die Schleifen vektorisiert.
class Formel {
public:
    explicit Formel(std::span<const double> k)
        : k_(k), n_(k.size()), z_re_(n_), z_im_(n_), p_re_(n_), p_im_(n_), nenner_(n_),
          summe_re_(n_), summe_im_(n_), teil_(n_), teil2_(n_) {
        for (const double wert : k) {
            wurzel_.push_back(std::sqrt(wert));
            // Minus davor: Einen negativen Betrag erlaubt std::polar nicht, unter macOS gibt es nan
            vorfaktor_.push_back(-std::polar(1 / (2 * std::sqrt(2 * kPi * wert)), -kPi / 4));
        }
    }

    /// summe += gewicht * F(laenge_m * k)
    void addiere_uebergang(double laenge_m, double gewicht) {
        static const Reihe reihe;
        // s = sqrt(x / 2); Z = (L - s - js) / (L + s + js)
        const double faktor = std::sqrt(laenge_m / 2), weite = reihe.weite;
        for (std::size_t i = 0; i < n_; ++i) {
            const double s = faktor * wurzel_[i], a = weite + s;
            nenner_[i] = 1 / (a * a + s * s);
            z_re_[i] = ((weite - s) * a - s * s) * nenner_[i];
            z_im_[i] = -2 * weite * s * nenner_[i];
            p_re_[i] = reihe.glied[kGlieder - 1];
            p_im_[i] = 0;
        }
        for (std::size_t g = kGlieder - 1; g-- > 0;) {
            const double glied = reihe.glied[g];
            double *re = p_re_.data(), *im = p_im_.data();
            const double *zr = z_re_.data(), *zi = z_im_.data();
            for (std::size_t i = 0; i < n_; ++i) {
                const double neu = re[i] * zr[i] - im[i] * zi[i] + glied;
                im[i] = re[i] * zi[i] + im[i] * zr[i];
                re[i] = neu;
            }
        }
        const double wurzel_pi = std::sqrt(kPi);
        for (std::size_t i = 0; i < n_; ++i) {
            const double s = faktor * wurzel_[i];
            // q = 1 / (L + s + js); w = q (1 / sqrt(pi) + 2 p q)
            const double q_re = (weite + s) * nenner_[i], q_im = -s * nenner_[i];
            const double u_re = 1 / wurzel_pi + 2 * (p_re_[i] * q_re - p_im_[i] * q_im);
            const double u_im = 2 * (p_re_[i] * q_im + p_im_[i] * q_re);
            const double w_re = q_re * u_re - q_im * u_im, w_im = q_re * u_im + q_im * u_re;
            // j exp(-j pi/4) sqrt(x) = (1 + j) s
            summe_re_[i] += gewicht * wurzel_pi * s * (w_re - w_im);
            summe_im_[i] += gewicht * wurzel_pi * s * (w_re + w_im);
        }
    }

    void koeffizient(double oeffnung, double ein, double aus, double laenge_m, double sinus,
                     double spiegel, std::span<Komplex> ergebnis) {
        std::fill(summe_re_.begin(), summe_re_.end(), 0.0);
        std::fill(summe_im_.begin(), summe_im_.end(), 0.0);
        const double n = oeffnung / kPi;
        for (const auto& [beta, gewicht] : {std::pair{aus - ein, 1.0}, {aus + ein, spiegel}}) {
            for (const double vorzeichen : {1.0, -1.0}) {
                const double umlauf = std::nearbyint((beta + vorzeichen * kPi) / (2 * kPi * n));
                const double c = std::cos((2 * kPi * n * umlauf - beta) / 2);
                double a = 2 * c * c, winkel = (kPi + vorzeichen * beta) / (2 * n);
                // Genau auf der Schattengrenze zaehlt der Grenzwert von der Schattenseite
                if (std::abs(std::sin(winkel)) < 1e-6) {
                    winkel -= 1e-6;
                    a = 2 * (n * 1e-6) * (n * 1e-6);
                }
                addiere_uebergang(laenge_m * a, gewicht / std::tan(winkel));
            }
        }
        for (std::size_t i = 0; i < n_; ++i) {
            ergebnis[i] = vorfaktor_[i] / (n * sinus) * Komplex(summe_re_[i], summe_im_[i]);
        }
    }

    /// Schalldruck hinter einer Kante durch Schalldruck an der Kante, siehe `_einfach` in Python.
    void einfach(double oeffnung, double ein, double aus, double s1, double s2, double sinus,
                 bool hell, std::span<Komplex> ergebnis) {
        double spiegel = 1.0;
        if (hell) {
            // Streifend zu einer Flaeche fallen beide Anteile zusammen, dort bleibt er ganz
            const double streifend = std::min({ein, oeffnung - ein, aus, oeffnung - aus});
            const double schatten =
                std::min(std::abs(std::abs(aus - ein) - kPi), std::max(streifend, 0.0));
            const double reflexion =
                std::min(std::abs(aus + ein - kPi), std::abs(2 * oeffnung - kPi - aus - ein));
            spiegel = reflexion / std::max(reflexion + schatten, 1e-9);
        }
        koeffizient(oeffnung, ein, aus, s1 * s2 / (s1 + s2) * sinus * sinus, sinus, spiegel,
                    ergebnis);
        const double ausbreitung = std::sqrt(s1 / (s2 * (s1 + s2)));
        for (Komplex& wert : ergebnis) {
            wert *= ausbreitung;
        }
    }

    /// Wie `einfach` fuer zwei Kanten im Abstand s2, siehe `_doppelt` in Python.
    void doppelt(const Beugungslage& w, double s1, double s2, double s3, double sinus, bool hell,
                 std::span<Komplex> ergebnis) {
        const double weit = s1 + s2 + s3;
        // Dick nach Pierce: Die Kante, die staerker beugt, sieht den ganzen Weg
        const double ganz1 = s1 * (s2 + s3) / weit, ganz2 = (s1 + s2) * s3 / weit;
        const double c1 = std::cos((w.aus_1 - w.ein_1) / 2), c2 = std::cos((w.aus_2 - w.ein_2) / 2);
        const bool erste = ganz1 * c1 * c1 > ganz2 * c2 * c2;
        const double l1 = (erste ? ganz1 : s1 * s2 / (s1 + s2)) * sinus * sinus;
        const double l2 = (erste ? s2 * s3 / (s2 + s3) : ganz2) * sinus * sinus;
        koeffizient(w.oeffnung_1, w.ein_1, w.aus_1, l1, sinus, 1.0, ergebnis);
        koeffizient(w.oeffnung_2, w.ein_2, w.aus_2, l2, sinus, 1.0, teil_);
        // Laengs der Ebene laeuft Schall mit seiner Spiegelung: einfallend ist die Haelfte
        const double ausbreitung = std::sqrt(s1 / (s2 * s3 * weit)) / 2;
        for (std::size_t i = 0; i < n_; ++i) {
            ergebnis[i] *= ausbreitung * teil_[i];
        }

        const double vorn = w.oeffnung_1 - std::abs(w.aus_1 - w.ein_1);
        const double hinten = w.oeffnung_2 - std::abs(w.aus_2 - w.ein_2);
        const double oeffnung = w.oeffnung_1 + w.oeffnung_2 - kPi;
        // Laeuft Schall nur an einer sichtbaren Flaeche hin und zurueck, gibt es keinen duennen Fall
        if (!hell && vorn + hinten >= oeffnung - kPi + 0.35) {
            return;
        }
        // Duenn: beide Kanten wirken wie eine einzige, bei einem Quader wie eine Halbebene. Ohne
        // Sicht nie ueber die Schattengrenze hinaus, mit Sicht nie dahinter
        const double halb = s2 / 2;
        const double aus = hell ? std::min(oeffnung - hinten, vorn + kPi - 1e-5)
                                : std::max(oeffnung - hinten, vorn + kPi + 1e-5);
        einfach(oeffnung, vorn, aus, s1 + halb, s3 + halb, sinus, hell, teil_);
        // Bezug ist der Schalldruck an der ersten Kante, nicht in der Mitte oder an der zweiten
        for (Komplex& wert : teil_) {
            wert *= s1 / (s1 + halb);
        }
        // Sieht die Quelle oder der Platz beide Kanten, zaehlt eine davon auch als einzelne Kante
        if (std::abs(w.aus_1 - w.ein_1) <= kPi) {
            einfach(w.oeffnung_2, w.ein_hinten, w.aus_2, s1 + s2, s3, sinus, hell, teil2_);
            for (std::size_t i = 0; i < n_; ++i) {
                teil_[i] -= teil2_[i] * (s1 / (s1 + s2));
            }
        }
        if (std::abs(w.aus_2 - w.ein_2) <= kPi) {
            einfach(w.oeffnung_1, w.ein_1, w.aus_vorn, s1, s2 + s3, sinus, hell, teil2_);
            for (std::size_t i = 0; i < n_; ++i) {
                teil_[i] -= teil2_[i];
            }
        }
        for (std::size_t i = 0; i < n_; ++i) {
            const double x = s2 * sinus * k_[i] / kDick, anteil = x * x / (1 + x * x);
            ergebnis[i] = anteil * ergebnis[i] + (1 - anteil) * teil_[i];
        }
    }

    Komplex summe(std::size_t i) const { return {summe_re_[i], summe_im_[i]}; }

private:
    std::span<const double> k_;
    std::size_t n_;
    std::vector<double> wurzel_;
    std::vector<Komplex> vorfaktor_;
    std::vector<double> z_re_, z_im_, p_re_, p_im_, nenner_, summe_re_, summe_im_;
    std::vector<Komplex> teil_, teil2_;
};

/// 1 bis zur unteren Grenze, 0 ab der oberen, dazwischen ein weicher Uebergang.
double blende(double x, const std::array<double, 2>& grenzen) {
    const double lage = std::clamp((x - grenzen[0]) / (grenzen[1] - grenzen[0]), 0.0, 1.0);
    const double c = std::cos(kPi / 2 * lage);
    return c * c;
}

/// Siehe `_faktoren` in Python.
void rechne(Formel& formel, const Beugungslage& w, std::span<const double> k,
            std::span<Komplex> faktor) {
    // Je Teilstueck dieselbe Neigung gegen die Kante
    const double sinus =
        1 / std::hypot(1.0, w.laengs_m / (w.quer_1_m + w.quer_2_m + w.quer_3_m));
    const double s1 = w.quer_1_m / sinus, s2 = w.quer_2_m / sinus, s3 = w.quer_3_m / sinus;
    // Die Luftlinie kann auf einer anderen Seite am Koerper vorbeifuehren als dieser Weg. Fuer seine
    // Kanten liegt der Platz dann trotz freier Sicht im Schatten
    bool neben = w.hell && !w.zweifach, davor = true;
    if (w.zweifach) {
        const auto pruefe = [&](double ein, double aus, double oeffnung) {
            if (std::max(ein, aus) < oeffnung + 1e-6) {
                const bool schatten = std::abs(aus - ein) > kPi;
                neben = neben || (w.hell && !schatten);
                davor = davor && !schatten;
            }
        };
        pruefe(w.ein_1, w.aus_vorn, w.oeffnung_1);
        pruefe(w.ein_hinten, w.aus_2, w.oeffnung_2);
    }
    neben = neben && davor && (w.zweifach || std::abs(w.aus_2 - w.ein_1) <= kPi);
    if (w.zweifach) {
        formel.doppelt(w, s1, s2, s3, sinus, neben, faktor);
    } else {
        formel.einfach(w.oeffnung_1, w.ein_1, w.aus_1, s1, s3, sinus, neben, faktor);
    }
    const double nah = w.hell ? blende(w.umweg_m, kAusblendenM) : 1.0;
    for (std::size_t i = 0; i < k.size(); ++i) {
        faktor[i] *= neben ? nah * blende(w.umweg_m * k[i] / kPi, kAusblenden) : nah;
    }
}

}  // namespace

std::complex<double> uebergangsfunktion(double x) {
    const std::array k{1.0};
    Formel formel(k);
    formel.addiere_uebergang(x, 1.0);
    return formel.summe(0);
}

void beugungskoeffizient(double oeffnung, double ein, double aus, double laenge_m, double sinus,
                         std::span<const double> k, double spiegel, std::span<Komplex> ergebnis) {
    if (ergebnis.size() != k.size()) {
        throw std::invalid_argument("Ergebnis passt nicht zu den Wellenzahlen");
    }
    Formel(k).koeffizient(oeffnung, ein, aus, laenge_m, sinus, spiegel, ergebnis);
}

void beugungsfaktoren(std::span<const Beugungslage> wege, std::span<const double> k,
                      std::span<Komplex> faktor) {
    if (faktor.size() != wege.size() * k.size()) {
        throw std::invalid_argument("Ergebnis passt nicht zu Wegen und Wellenzahlen");
    }
    oneapi::tbb::parallel_for(
        oneapi::tbb::blocked_range<std::size_t>(0, wege.size(), 64), [&](const auto& bereich) {
            Formel formel(k);
            for (std::size_t i = bereich.begin(); i < bereich.end(); ++i) {
                rechne(formel, wege[i], k, faktor.subspan(i * k.size(), k.size()));
            }
        });
}

}  // namespace akufora
