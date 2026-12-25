// SPDX-License-Identifier: GPL-3.0-or-later
#include "raumakustik/fdtd.hpp"

#include <oneapi/tbb/info.h>
#include <oneapi/tbb/task_arena.h>
#include <oneapi/tbb/task_group.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <functional>
#include <numeric>
#include <stdexcept>

namespace raumakustik {

namespace {

// Aufteilung der Zeitschritte, siehe Inneres::rechne. Gemessen auf einem i5-13500 (24 MB L3-Cache)
constexpr std::int64_t kFensterBytes = 12'000'000;  // Daten aller offenen Ebenen
constexpr std::int64_t kZeitbloecke = 8;            // gleichzeitig offen
constexpr std::int64_t kTiefeMax = 16;              // Schritte und Ebenen einer Kachel
constexpr double kZellenJeKachel = 20'000;          // mindestens, sonst kostet das Verteilen mehr

void verlange(bool ok, const char* was) {
    if (!ok) {
        throw std::invalid_argument(was);
    }
}

/// Zellen nach Ebenen geordnet; innerhalb einer Ebene bleibt die Reihenfolge.
struct Ebenenliste {
    std::vector<std::size_t> beginn;   // (Ebenen + 1)
    std::vector<std::size_t> folge;    // alte Nummer je Platz
    std::vector<std::int64_t> zellen;  // geordnet

    Ebenenliste(std::span<const std::int64_t> alle, const std::array<std::int64_t, 3>& form)
        : beginn(static_cast<std::size_t>(form[0]) + 1, 0), folge(alle.size()) {
        verlange(form[0] > 2 && form[1] > 2 && form[2] > 2, "Gitter ist zu klein");
        const std::int64_t ebene = form[1] * form[2];
        for (const std::int64_t z : alle) {
            const bool innen = z >= 0 && z < form[0] * ebene && z / ebene > 0 &&
                               z / ebene < form[0] - 1 && z / form[2] % form[1] > 0 &&
                               z / form[2] % form[1] < form[1] - 1 && z % form[2] > 0 &&
                               z % form[2] < form[2] - 1;
            verlange(innen, "Zelle liegt nicht im Gitter");
            ++beginn[static_cast<std::size_t>(z / ebene) + 1];
        }
        std::partial_sum(beginn.begin(), beginn.end(), beginn.begin());
        std::iota(folge.begin(), folge.end(), std::size_t{0});
        std::stable_sort(folge.begin(), folge.end(), [&](std::size_t a, std::size_t b) {
            return alle[a] / ebene < alle[b] / ebene;
        });
        zellen = ordne(alle);
    }

    template <class T>
    std::vector<T> ordne(std::span<const T> werte) const {
        verlange(werte.size() == folge.size(), "Feld passt nicht zur Zahl der Zellen");
        std::vector<T> ergebnis;
        ergebnis.reserve(folge.size());
        for (const std::size_t nr : folge) {
            ergebnis.push_back(werte[nr]);
        }
        return ergebnis;
    }
};

/// Benachbarte Zellen einer z-Linie mit gleichen Koeffizienten.
template <class Zahl>
struct Lauf {
    std::int64_t zelle;
    std::int64_t laenge;
    Zahl k, wand;
};

/// p(n+1) = p(n-1) + k * (Summe(q * (p_nb - 2 p)) + wand * p + 2 * (p - p(n-1)))
/// Reihenfolge der Rechnung wie in Python.
template <class Zahl>
void rechne_lauf(const Lauf<Zahl>& lauf, const Zahl* p_feld, Zahl* ziel_feld, std::int64_t sx,
                 std::int64_t sy, const std::array<Zahl, 3>& q) {
    const Zahl* __restrict p = p_feld + lauf.zelle;
    Zahl* __restrict ziel = ziel_feld + lauf.zelle;
    const Zahl k = lauf.k, wand = lauf.wand, qx = q[0], qy = q[1], qz = q[2];
    const std::int64_t laenge = lauf.laenge;  // sonst vektorisiert MSVC nicht
    for (std::int64_t i = 0; i < laenge; ++i) {
        const Zahl doppelt = p[i] + p[i];
        Zahl s = p[i] * wand;
        s += (p[i - sx] + p[i + sx] - doppelt) * qx;
        s += (p[i - sy] + p[i + sy] - doppelt) * qy;
        s += (p[i - 1] + p[i + 1] - doppelt) * qz;
        const Zahl t = p[i] - ziel[i];
        s += t;
        s += t;
        ziel[i] += s * k;
    }
}

template <class Zahl>
struct Kreisgruppe {
    Ebenenliste liste;
    std::vector<Zahl> faktor, a1, a2, b1, b2;
    // Abwechselnd der letzte und vorletzte Stand: je Ebene zusammenhaengend, darin (K, Wandseiten)
    std::array<std::vector<Zahl>, 2> w;
    std::vector<Zahl> h, aenderung;      // (W)

    Kreisgruppe(const Wandkreise<Zahl>& g, const std::array<std::int64_t, 3>& form)
        : liste(g.zellen, form), faktor(liste.ordne(g.faktor)), a1(g.a1.begin(), g.a1.end()),
          a2(g.a2.begin(), g.a2.end()), b1(g.b1.begin(), g.b1.end()), b2(g.b2.begin(), g.b2.end()),
          h(faktor.size(), Zahl{0}), aenderung(faktor.size(), Zahl{0}) {
        verlange(a2.size() == a1.size() && b1.size() == a1.size() && b2.size() == a1.size(),
                 "Filter der Resonanzkreise passen nicht zusammen");
        for (auto& feld : w) {
            feld.assign(a1.size() * faktor.size(), Zahl{0});
        }
    }

    /// Bringt die Kreise einer Ebene auf den Stand zwischen p_alt und p.
    void vor_schritt(std::size_t ebene, std::int64_t schritt, const Zahl* p, const Zahl* p_alt,
                     std::vector<Zahl>& puffer) {
        const std::size_t von = liste.beginn[ebene], anzahl = liste.beginn[ebene + 1] - von;
        if (anzahl == 0) {
            return;
        }
        puffer.assign(3 * anzahl, Zahl{0});
        Zahl* __restrict q = puffer.data();
        Zahl* __restrict neu = q + anzahl;
        Zahl* __restrict alt = neu + anzahl;
        for (std::size_t i = 0; i < anzahl; ++i) {
            const std::int64_t zelle = liste.zellen[von + i];
            q[i] = (p[zelle] + p_alt[zelle]) * Zahl{0.5};
        }
        const std::size_t gerade = static_cast<std::size_t>(schritt & 1);
        for (std::size_t k = 0; k < a1.size(); ++k) {
            const Zahl* __restrict w1 = w[gerade].data() + a1.size() * von + k * anzahl;
            Zahl* __restrict w2 = w[1 - gerade].data() + a1.size() * von + k * anzahl;
            const Zahl f1 = a1[k], f2 = -a2[k], g1 = b1[k], g2 = b2[k];
            for (std::size_t i = 0; i < anzahl; ++i) {
                const Zahl wert = w2[i] * f2 + q[i] - f1 * w1[i];
                w2[i] = wert;
                neu[i] += g1 * wert;
                alt[i] += g2 * w1[i];
            }
        }
        for (std::size_t i = 0; i < anzahl; ++i) {
            const Zahl wert = neu[i] + alt[i];
            aenderung[von + i] = wert - h[von + i];
            h[von + i] = wert;
        }
    }

    void nach_schritt(std::size_t ebene, Zahl* ziel) const {
        for (std::size_t i = liste.beginn[ebene]; i < liste.beginn[ebene + 1]; ++i) {
            ziel[liste.zellen[i]] -= faktor[i] * aenderung[i];
        }
    }
};

struct Schwingergruppe {
    Ebenenliste liste;
    std::vector<double> faktor, k_alt, k_druck, feder, schnelle, auslenkung;

    Schwingergruppe(const Wandschwinger& g, const std::array<std::int64_t, 3>& form)
        : liste(g.zellen, form), faktor(liste.ordne(g.faktor)), k_alt(liste.ordne(g.k_alt)),
          k_druck(liste.ordne(g.k_druck)), feder(liste.ordne(g.feder)),
          schnelle(faktor.size(), 0.0), auslenkung(faktor.size(), 0.0) {}

    template <class Zahl>
    void schritt(std::size_t ebene, const Zahl* p, Zahl* ziel) {
        for (std::size_t i = liste.beginn[ebene]; i < liste.beginn[ebene + 1]; ++i) {
            const std::int64_t zelle = liste.zellen[i];
            const double neu = k_alt[i] * schnelle[i] +
                               k_druck[i] * (static_cast<double>(p[zelle]) - feder[i] * auslenkung[i]);
            ziel[zelle] = static_cast<Zahl>(ziel[zelle] - faktor[i] * (neu - schnelle[i]));
            auslenkung[i] += neu;
            schnelle[i] = neu;
        }
    }
};

}  // namespace

template <class Zahl>
struct Wellenrechnung<Zahl>::Inneres {
    std::array<std::int64_t, 3> form;
    std::array<Zahl, 3> quadrat;
    std::vector<std::size_t> laeufe_beginn;  // je Ebene
    std::vector<Lauf<Zahl>> laeufe;
    Ebenenliste geschnitten;
    std::vector<std::array<Zahl, 6>> nachbarn;
    std::vector<Zahl> zeit;
    std::vector<Kreisgruppe<Zahl>> kreise;
    std::vector<Schwingergruppe> schwinger;
    Ebenenliste quellen, empfaenger;
    std::array<std::vector<Zahl>, 2> feld;  // feld[n % 2] enthaelt p(n), das andere p(n-1)
    std::int64_t stand = 0;                 // Zahl der gerechneten Schritte

    explicit Inneres(const Wellenaufbau<Zahl>& a)
        : form(a.form), quadrat(a.quadrat), geschnitten(a.geschnitten, a.form),
          zeit(geschnitten.ordne(a.zeit)), quellen(a.quellzellen, a.form),
          empfaenger(a.empfangszellen, a.form) {
        const auto alle = static_cast<std::size_t>(form[0] * form[1] * form[2]);
        verlange(a.k.size() == alle && a.wand.size() == alle, "Felder passen nicht zum Gitter");
        const std::size_t g = a.geschnitten.size();
        verlange(a.nachbarn.size() == 6 * g, "Gewichte der Nachbarn passen nicht");
        for (const std::size_t nr : geschnitten.folge) {
            std::array<Zahl, 6> gewichte;
            for (std::size_t s = 0; s < 6; ++s) {
                gewichte[s] = a.nachbarn[s * g + nr];
            }
            nachbarn.push_back(gewichte);
        }
        for (const auto& gruppe : a.kreise) {
            kreise.emplace_back(gruppe, form);
        }
        for (const auto& gruppe : a.schwinger) {
            schwinger.emplace_back(gruppe, form);
        }
        finde_laeufe(a);
        for (auto& f : feld) {
            f.assign(alle, Zahl{0});
        }
    }

    void finde_laeufe(const Wellenaufbau<Zahl>& a) {
        laeufe_beginn.assign(1, 0);
        for (std::int64_t x = 0; x < form[0]; ++x) {
            for (std::int64_t y = 0; y < form[1]; ++y) {
                const std::int64_t linie = (x * form[1] + y) * form[2];
                bool offen = false;  // setzt der letzte Lauf sich fort?
                for (std::int64_t z = linie; z < linie + form[2]; ++z) {
                    const auto nr = static_cast<std::size_t>(z);
                    const Zahl k = a.k[nr], wand = a.wand[nr];
                    if (k == Zahl{0}) {
                        offen = false;
                        continue;
                    }
                    verlange(x > 0 && x < form[0] - 1 && y > 0 && y < form[1] - 1 && z > linie &&
                                 z < linie + form[2] - 1,
                             "Randzellen muessen leer sein");
                    if (offen && laeufe.back().k == k && laeufe.back().wand == wand) {
                        ++laeufe.back().laenge;
                    } else {
                        laeufe.push_back({z, 1, k, wand});
                        offen = true;
                    }
                }
            }
            laeufe_beginn.push_back(laeufe.size());
        }
    }

    /// Schritt n in einer Ebene. Zeile: Nummer des Schritts in anregung.
    void rechne_ebene(std::size_t x, std::int64_t n, std::int64_t zeile,
                      std::span<const double> anregung, std::span<Zahl> druck, std::int64_t jeder,
                      std::vector<Zahl>& puffer) {
        const Zahl* p = feld[static_cast<std::size_t>(n & 1)].data();
        Zahl* ziel = feld[static_cast<std::size_t>(1 - (n & 1))].data();
        if (zeile % jeder == 0) {
            Zahl* aus = druck.data() + static_cast<std::size_t>(zeile / jeder) * empfaenger.zellen.size();
            for (std::size_t i = empfaenger.beginn[x]; i < empfaenger.beginn[x + 1]; ++i) {
                aus[empfaenger.folge[i]] = p[empfaenger.zellen[i]];
            }
        }
        for (auto& gruppe : kreise) {
            gruppe.vor_schritt(x, n, p, ziel, puffer);
        }
        const std::int64_t sx = form[1] * form[2], sy = form[2];
        for (std::size_t i = laeufe_beginn[x]; i < laeufe_beginn[x + 1]; ++i) {
            rechne_lauf(laeufe[i], p, ziel, sx, sy, quadrat);
        }
        const std::array<std::int64_t, 6> versatz{-sx, sx, -sy, sy, -1, 1};
        for (std::size_t i = geschnitten.beginn[x]; i < geschnitten.beginn[x + 1]; ++i) {
            const std::int64_t zelle = geschnitten.zellen[i];
            const Zahl mitte = p[zelle], alt = ziel[zelle];
            Zahl wert = (mitte - alt) * zeit[i];
            for (std::size_t s = 0; s < 6; ++s) {
                wert += (p[zelle + versatz[s]] - mitte) * nachbarn[i][s];
            }
            ziel[zelle] = alt + wert;
        }
        for (const auto& gruppe : kreise) {
            gruppe.nach_schritt(x, ziel);
        }
        for (auto& gruppe : schwinger) {
            gruppe.schritt(x, p, ziel);
        }
        const double* ein = anregung.data() + static_cast<std::size_t>(zeile) * quellen.zellen.size();
        for (std::size_t i = quellen.beginn[x]; i < quellen.beginn[x + 1]; ++i) {
            Zahl& wert = ziel[quellen.zellen[i]];
            wert = static_cast<Zahl>(wert + ein[quellen.folge[i]]);
        }
    }

    void rechne(std::int64_t schritte, std::span<const double> anregung, std::span<Zahl> druck,
                std::int64_t jeder, int threads) {
        // Kachel (b, t): Schritte t * tiefe + s mit s < tiefe, je Schritt die Ebenen
        // b * tiefe - s bis (b + 1) * tiefe - s. Sie braucht nur (b - 1, t) und (b + 1, t - 1), die letzte statt
        // dessen (b, t - 1).
        // Damit die offenen Ebenen im Cache bleiben, wartet Zeitblock t ausserdem auf das Ende von
        // t - offen
        const std::int64_t ebenen = form[0] - 2;
        const std::int64_t offen = std::min<std::int64_t>(threads, kZeitbloecke);
        const std::int64_t zellen = form[1] * form[2];
        std::int64_t bytes = 2 * zellen * ebenen * static_cast<std::int64_t>(sizeof(Zahl));
        for (const auto& gruppe : kreise) {
            bytes += static_cast<std::int64_t>(2 * gruppe.w[0].size() * sizeof(Zahl));
        }
        const auto mindestens = static_cast<std::int64_t>(
            std::ceil(std::sqrt(kZellenJeKachel / static_cast<double>(zellen))));
        const std::int64_t tiefe = std::min(
            std::max(kFensterBytes * ebenen / (2 * offen * bytes), mindestens), kTiefeMax);
        const std::int64_t breite = (ebenen + tiefe - 1 + tiefe - 1) / tiefe;
        const std::int64_t zeiten = (schritte + tiefe - 1) / tiefe;
        std::vector<std::atomic<int>> wartet(static_cast<std::size_t>(breite * zeiten));
        const auto zaehler = [&](std::int64_t b, std::int64_t t) -> std::atomic<int>& {
            return wartet[static_cast<std::size_t>(t * breite + b)];
        };
        for (std::int64_t t = 0; t < zeiten; ++t) {
            for (std::int64_t b = 0; b < breite; ++b) {
                zaehler(b, t) = (b > 0) + (t > 0) + (b == 0 && t >= offen);
            }
        }
        oneapi::tbb::task_group gruppe;
        std::function<void(std::int64_t, std::int64_t)> kachel;
        const auto erledigt = [&](std::int64_t b, std::int64_t t) {
            if (t < zeiten && --zaehler(b, t) == 0) {
                gruppe.run([&kachel, b, t] { kachel(b, t); });
            }
        };
        kachel = [&](std::int64_t b, std::int64_t t) {
            std::vector<Zahl> puffer;
            for (std::int64_t s = 0; s < std::min(tiefe, schritte - t * tiefe); ++s) {
                const std::int64_t von = std::max<std::int64_t>(b * tiefe - s, 0);
                const std::int64_t bis = std::min((b + 1) * tiefe - s, ebenen);
                const std::int64_t zeile = t * tiefe + s;
                for (std::int64_t x = von; x < bis; ++x) {
                    rechne_ebene(static_cast<std::size_t>(x + 1), stand + zeile, zeile, anregung,
                                 druck, jeder, puffer);
                }
            }
            if (b > 0) {
                erledigt(b - 1, t + 1);
            }
            if (b + 1 < breite) {
                erledigt(b + 1, t);
            } else {
                erledigt(b, t + 1);  // rechts daneben gibt es nichts mehr
                erledigt(0, t + offen);
            }
        };
        gruppe.run_and_wait([&] { kachel(0, 0); });
        stand += schritte;
    }
};

template <class Zahl>
Wellenrechnung<Zahl>::Wellenrechnung(const Wellenaufbau<Zahl>& aufbau)
    : inneres_(std::make_unique<Inneres>(aufbau)) {}

template <class Zahl>
Wellenrechnung<Zahl>::~Wellenrechnung() = default;

template <class Zahl>
void Wellenrechnung<Zahl>::rechne(std::int64_t schritte, std::span<const double> anregung,
                                  std::span<Zahl> druck, std::int64_t jeder, int threads) {
    verlange(schritte >= 0 && jeder > 0 && threads >= 0, "Zahl der Schritte oder Threads ungueltig");
    const auto n = static_cast<std::size_t>(schritte);
    const auto zeilen = static_cast<std::size_t>((schritte + jeder - 1) / jeder);
    verlange(anregung.size() == n * inneres_->quellen.zellen.size(), "Anregung passt nicht");
    verlange(druck.size() == zeilen * inneres_->empfaenger.zellen.size(), "Druckfeld passt nicht");
    if (schritte == 0) {
        return;
    }
    if (threads == 0) {
        threads = oneapi::tbb::info::default_concurrency();
    }
    oneapi::tbb::task_arena(threads).execute(
        [&] { inneres_->rechne(schritte, anregung, druck, jeder, threads); });
}

template class Wellenrechnung<float>;
template class Wellenrechnung<double>;

}  // namespace raumakustik
