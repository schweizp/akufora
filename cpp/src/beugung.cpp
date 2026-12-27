// SPDX-License-Identifier: GPL-3.0-or-later
#include "akufora/beugung.hpp"

#include <oneapi/tbb/parallel_for.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <numbers>
#include <numeric>
#include <optional>
#include <stdexcept>

namespace akufora {

namespace {

using Index = std::int64_t;
constexpr double kPi = std::numbers::pi;
constexpr double kUnendlich = std::numeric_limits<double>::infinity();
constexpr double kLageM = 1e-3;     // so weit duerfen Kanten auseinander liegen, die gleich gelten
constexpr double kKnickMin = kPi / 180;  // flachere Kanten zaehlen als eben
constexpr double kAbstandM = 1e-4;  // so weit vor der Kante wird die Sicht geprueft
constexpr double kStuetzenM = 0.25;     // Raster auf den Kanten fuer die Vorauswahl
constexpr double kAusblendenM = 1.0;    // groesster Umweg bei freier Sicht
constexpr std::size_t kJeBlock = 16;  // so viele Enden bzw. Bloecke werden gemeinsam ausgeschlossen

void verlange(bool ok, const char* was) {
    if (!ok) {
        throw std::invalid_argument(was);
    }
}

std::size_t zu(Index i) { return static_cast<std::size_t>(i); }

struct Quader {
    std::array<double, 3> unten{kUnendlich, kUnendlich, kUnendlich};
    std::array<double, 3> oben{-kUnendlich, -kUnendlich, -kUnendlich};

    void nimm(const Vektor& p) {
        for (int a = 0; a < 3; ++a) {
            unten[zu(a)] = std::min(unten[zu(a)], p[a]);
            oben[zu(a)] = std::max(oben[zu(a)], p[a]);
        }
    }
    void erweitere(double um) {
        for (std::size_t a = 0; a < 3; ++a) {
            unten[a] -= um;
            oben[a] += um;
        }
    }
    bool enthaelt(const Vektor& p) const {
        return p.x >= unten[0] && p.x <= oben[0] && p.y >= unten[1] && p.y <= oben[1] &&
               p.z >= unten[2] && p.z <= oben[2];
    }
    bool beruehrt(const Quader& q) const {
        for (std::size_t a = 0; a < 3; ++a) {
            if (unten[a] > q.oben[a] || oben[a] < q.unten[a]) {
                return false;
            }
        }
        return true;
    }
    Vektor ecke(int nr) const {
        return {nr & 4 ? oben[0] : unten[0], nr & 2 ? oben[1] : unten[1],
                nr & 1 ? oben[2] : unten[2]};
    }
};

class Wegsuche {
public:
    Wegsuche(const Raum& raum, const Beugungskanten& kanten, std::span<const Index> paare,
             const Vektor& quelle, std::span<const Vektor> punkte, std::span<const Index> zellen,
             std::span<const Index> zellgroesse, const Sicht& sicht, int ordnung, bool nur_schatten)
        : raum_(raum), k_(kanten), quelle_(quelle), punkte_(punkte), zellen_(zellen),
          sicht_(sicht), ordnung_(ordnung), nur_schatten_(nur_schatten) {
        pruefe(paare, zellgroesse);
        for (const Polygon& f : raum.flaechen()) {
            Quader q;
            for (const Vektor& e : f.ecken_m()) {
                q.nimm(e);
            }
            q.erweitere(2 * kEbenheitM);
            huellen_.push_back(q);
        }
        for (std::size_t i = 0; i < k_.laenge_m.size(); ++i) {
            const double halb = k_.oeffnung[i] / 2;
            aussen_.push_back(std::cos(halb) * k_.flaeche[i] + std::sin(halb) * k_.normale[i]);
        }
        folgekanten_.resize(k_.laenge_m.size());
        for (std::size_t i = 0; i < paare.size(); i += 2) {
            folgekanten_[zu(paare[i])].push_back(paare[i + 1]);
        }
        flaechen_je_ebene_.resize(raum.flaechen().size());
        for (std::size_t i = 0; i < k_.ebene_je_flaeche.size(); ++i) {
            flaechen_je_ebene_[zu(k_.ebene_je_flaeche[i])].push_back(i);
        }
        for (std::size_t z = 0; 2 * z < sicht.ebenen.size(); ++z) {
            zeile_.emplace(std::pair{sicht.ebenen[2 * z], sicht.ebenen[2 * z + 1]}, z);
        }
        std::size_t erste = 0;
        for (const Index n : zellgroesse) {
            Zelle z{erste, erste + zu(n), {}};
            for (std::size_t i = z.von; i < z.bis; ++i) {
                z.huelle.nimm(punkte_[zu(zellen_[i])]);
            }
            erste = z.bis;
            if (n > 0) {
                gruppen_.push_back(z);
            }
        }
    }

    std::vector<Beugungsweg> suche() const {
        // Anfang der Wege: beschallte Kante, Flaeche davor, zweite Kante; danach geordnet nach ihr
        struct Anfang {
            Index a, vor, nr;
        };
        std::vector<std::vector<Anfang>> je_kante(k_.laenge_m.size());
        Index anzahl = 0;
        for (const auto& [kante, vor] : beschallt()) {
            for (const Index b : folgekanten_[zu(kante)]) {
                je_kante[zu(b)].push_back({kante, vor, anzahl++});
            }
        }
        struct Fund {
            Index nr;
            Beugungsweg weg;
        };
        std::vector<std::vector<Fund>> teile(je_kante.size());
        oneapi::tbb::parallel_for(std::size_t{0}, je_kante.size(), [&](std::size_t b) {
            if (je_kante[b].empty()) {
                return;
            }
            const std::vector<Ende> ziele = enden(static_cast<Index>(b));
            const Endenbloecke bloecke = gruppiere(ziele);
            for (const Anfang& anfang : je_kante[b]) {
                // Bei Ordnung 1 liegt die Flaeche entweder davor oder danach
                const bool nur_ohne = ordnung_ == 1 && anfang.vor >= 0;
                verbinde(anfang.a, static_cast<Index>(b), anfang.vor, ziele, bloecke, nur_ohne,
                         [&](const Beugungsweg& weg) { teile[b].push_back({anfang.nr, weg}); });
            }
        });
        std::vector<Fund> alle;
        for (const auto& teil : teile) {
            alle.insert(alle.end(), teil.begin(), teil.end());
        }
        std::stable_sort(alle.begin(), alle.end(),
                         [](const Fund& x, const Fund& y) { return x.nr < y.nr; });
        std::vector<Beugungsweg> ergebnis;
        ergebnis.reserve(alle.size());
        for (const Fund& f : alle) {
            ergebnis.push_back(f.weg);
        }
        return ergebnis;
    }

private:
    struct Zelle {
        std::size_t von, bis;
        Quader huelle;
    };
    /// Ende eines Wegs: Flaeche nach der letzten Kante, Platz, abgewickelt laengs und quer zu ihr.
    struct Ende {
        Index nach, punkt;
        Vektor bild;
        double laengs, quer;
    };
    /// Aufeinander folgende Enden (oder Bloecke davon) und die Grenzen ihrer Lage.
    struct Endenblock {
        std::size_t von, bis;
        double laengs_min, laengs_max, quer_min, quer_max;

        void nimm(const Endenblock& b) {
            bis = b.bis;
            laengs_min = std::min(laengs_min, b.laengs_min);
            laengs_max = std::max(laengs_max, b.laengs_max);
            quer_min = std::min(quer_min, b.quer_min);
            quer_max = std::max(quer_max, b.quer_max);
        }
    };
    /// grob zaehlt Bloecke in fein, fein zaehlt Enden.
    struct Endenbloecke {
        std::vector<Endenblock> fein, grob;
    };

    void pruefe(std::span<const Index> paare, std::span<const Index> zellgroesse) const {
        const std::size_t n = k_.laenge_m.size(), f = raum_.flaechen().size();
        const auto innerhalb = [](std::span<const Index> werte, std::size_t grenze) {
            return std::all_of(werte.begin(), werte.end(),
                               [&](Index x) { return x >= 0 && x < static_cast<Index>(grenze); });
        };
        verlange(k_.anfang_m.size() == n && k_.richtung.size() == n && k_.flaeche.size() == n &&
                     k_.normale.size() == n && k_.oeffnung.size() == n && k_.ebenen.size() == 2 * n,
                 "Felder der Kanten passen nicht zusammen");
        verlange(k_.ebene_je_flaeche.size() == f && innerhalb(k_.ebene_je_flaeche, f) &&
                     innerhalb(k_.ebenen, f),
                 "Ebenen passen nicht zum Raum");
        verlange(paare.size() % 2 == 0 && innerhalb(paare, n), "Kante gibt es nicht");
        verlange(zellen_.size() == punkte_.size() && innerhalb(zellen_, punkte_.size()) &&
                     std::accumulate(zellgroesse.begin(), zellgroesse.end(), Index{0}) ==
                         static_cast<Index>(zellen_.size()) &&
                     std::all_of(zellgroesse.begin(), zellgroesse.end(),
                                 [](Index x) { return x >= 0; }),
                 "Gruppen passen nicht zu den Punkten");
        verlange(sicht_.ebenen.size() % 2 == 0 &&
                     sicht_.hell.size() == sicht_.ebenen.size() / 2 * punkte_.size(),
                 "Sicht passt nicht zu den Punkten");
        verlange(ordnung_ >= 0, "Ordnung darf nicht negativ sein");
    }

    const Polygon& flaeche(Index nr) const { return raum_.flaechen()[zu(nr)]; }

    Vektor spiegle(Index nr, const Vektor& ort) const {
        if (nr < 0) {
            return ort;
        }
        return ort - (2 * flaeche(nr).abstand_m(ort)) * flaeche(nr).normale();
    }

    /// Wo der Weg von a nach b die Ebene der Flaeche beruehrt.
    Vektor reflexionspunkt(Index nr, const Vektor& a, const Vektor& b) const {
        const Polygon& f = flaeche(nr);
        const double ha = f.abstand_m(a), hb = f.abstand_m(b);
        return a + (ha / std::max(ha + hb, 1e-30)) * (b - a - (2 * hb) * f.normale());
    }

    bool reflexion_moeglich(Index nr, const Vektor& von, const Vektor& nach) const {
        const Polygon& f = flaeche(nr);
        if (!(f.abstand_m(von) > kLageM) || !(f.abstand_m(nach) > kLageM)) {
            return false;
        }
        const Vektor ort = reflexionspunkt(nr, von, nach);
        return huellen_[zu(nr)].enthaelt(ort) && f.enthaelt(ort);
    }

    bool strecke_frei(Index nr, const Vektor& von, const Vektor& nach) const {
        if (nr < 0) {
            return raum_.freie_sicht(von, nach);
        }
        const Vektor ort = reflexionspunkt(nr, von, nach);
        return raum_.freie_sicht(von, ort) && raum_.freie_sicht(ort, nach);
    }

    /// Winkel um eine Kante, 0 bis 2 pi.
    double winkel(Index kante, const Vektor& v) const {
        const double w =
            std::atan2(skalar(v, k_.normale[zu(kante)]), skalar(v, k_.flaeche[zu(kante)]));
        return w < -1e-9 ? w + 2 * kPi : std::max(w, 0.0);
    }

    /// Kanten, die Schall der Quelle direkt (-1) oder ueber eine Flaeche erreicht.
    std::vector<std::pair<Index, Index>> beschallt() const {
        std::vector<std::vector<Vektor>> stuetzen(k_.laenge_m.size());
        for (std::size_t i = 0; i < stuetzen.size(); ++i) {
            const double laenge = k_.laenge_m[i];
            const auto teile = std::max(static_cast<Index>(std::ceil(laenge / kStuetzenM)), Index{1});
            for (Index n = 0; n <= teile; ++n) {
                double lage = static_cast<double>(n) / static_cast<double>(teile);
                lage = 0.5 + (lage - 0.5) * (1 - 2 * kLageM / laenge);
                stuetzen[i].push_back(k_.anfang_m[i] + (lage * laenge) * k_.richtung[i] +
                                      kAbstandM * aussen_[i]);
            }
        }
        const std::size_t flaechen = ordnung_ > 0 ? raum_.flaechen().size() : 0;
        std::vector<std::vector<std::pair<Index, Index>>> teile(flaechen + 1);
        oneapi::tbb::parallel_for(std::size_t{0}, teile.size(), [&](std::size_t i) {
            const Index nr = static_cast<Index>(i) - 1;
            if (nr >= 0 && flaeche(nr).abstand_m(quelle_) < kLageM) {
                return;
            }
            const Vektor bild = spiegle(nr, quelle_);
            for (std::size_t kante = 0; kante < stuetzen.size(); ++kante) {
                const auto k = static_cast<Index>(kante);
                if (!(winkel(k, bild - k_.anfang_m[kante]) < k_.oeffnung[kante] + 1e-6)) {
                    continue;
                }
                const bool trifft = std::any_of(
                    stuetzen[kante].begin(), stuetzen[kante].end(), [&](const Vektor& ort) {
                        return (nr < 0 || reflexion_moeglich(nr, quelle_, ort)) &&
                               strecke_frei(nr, quelle_, ort);
                    });
                if (trifft) {
                    teile[i].emplace_back(k, nr);
                }
            }
        });
        std::vector<std::pair<Index, Index>> ergebnis;
        for (const auto& teil : teile) {
            ergebnis.insert(ergebnis.end(), teil.begin(), teil.end());
        }
        return ergebnis;
    }

    /// Ob ein Reflexionspunkt zwischen der Kante und den Orten auf der Flaeche liegen kann. Zu jeder
    /// Stelle zwischen zwei Orten liegt er im Quader um die Reflexionspunkte beider.
    template <class Orte>
    bool trifft(Index nr, const std::array<Vektor, 2>& kante, const std::array<double, 2>& h_kante,
                const Orte& orte) const {
        if (h_kante[0] < 0 || h_kante[1] < 0) {
            return true;  // Reicht etwas hinter die Flaeche, bleibt sie im Spiel
        }
        Quader q;
        for (const Vektor& ort : orte) {
            const double h = flaeche(nr).abstand_m(ort);
            if (h < 0) {
                return true;
            }
            const Vektor bild = ort - (2 * h) * flaeche(nr).normale();
            for (std::size_t e = 0; e < 2; ++e) {
                const double lage = h_kante[e] / std::max(h_kante[e] + h, 1e-30);
                q.nimm(kante[e] + lage * (bild - kante[e]));
            }
        }
        return q.beruehrt(huellen_[zu(nr)]);
    }

    /// Zuerst alle Plaetze ohne Flaeche danach, dann nach Flaechen geordnet.
    std::vector<Ende> enden(Index kante) const {
        const Vektor& anfang = k_.anfang_m[zu(kante)];
        const Vektor& t = k_.richtung[zu(kante)];
        std::vector<Ende> ergebnis;
        const auto nimm = [&](Index nach, Index punkt) {
            const Vektor bild = spiegle(nach, punkte_[zu(punkt)]);
            const Vektor v = bild - anfang;
            const double laengs = skalar(v, t), quer = betrag(v - laengs * t);
            ergebnis.push_back({nach, punkt, bild, laengs, quer});
        };
        for (std::size_t p = 0; p < punkte_.size(); ++p) {
            nimm(-1, static_cast<Index>(p));
        }
        if (ordnung_ == 0) {
            return ergebnis;
        }
        const std::array<Vektor, 2> stelle{anfang, anfang + k_.laenge_m[zu(kante)] * t};
        for (std::size_t i = 0; i < raum_.flaechen().size(); ++i) {
            const auto nr = static_cast<Index>(i);
            const std::array<double, 2> h{flaeche(nr).abstand_m(stelle[0]),
                                          flaeche(nr).abstand_m(stelle[1])};
            if (!(std::max(h[0], h[1]) > kLageM)) {
                continue;
            }
            for (const Zelle& zelle : gruppen_) {
                std::array<Vektor, 8> ecken;
                for (int e = 0; e < 8; ++e) {
                    ecken[zu(e)] = zelle.huelle.ecke(e);
                }
                if (!trifft(nr, stelle, h, ecken)) {
                    continue;
                }
                for (std::size_t p = zelle.von; p < zelle.bis; ++p) {
                    const Vektor& ort = punkte_[zu(zellen_[p])];
                    if (flaeche(nr).abstand_m(ort) > kLageM &&
                        trifft(nr, stelle, h, std::array<Vektor, 1>{ort})) {
                        nimm(nr, zellen_[p]);
                    }
                }
            }
        }
        return ergebnis;
    }

    static Endenbloecke gruppiere(const std::vector<Ende>& ziele) {
        Endenbloecke b;
        for (std::size_t i = 0; i < ziele.size(); ++i) {
            const Ende& e = ziele[i];
            const Endenblock eins{i, i + 1, e.laengs, e.laengs, e.quer, e.quer};
            // Eine andere Flaeche spiegelt die Plaetze an einen anderen Ort
            if (i == 0 || ziele[i - 1].nach != e.nach || i - b.fein.back().von == kJeBlock) {
                b.fein.push_back(eins);
            } else {
                b.fein.back().nimm(eins);
            }
        }
        for (std::size_t i = 0; i < b.fein.size(); ++i) {
            Endenblock eins = b.fein[i];
            eins.von = i;
            eins.bis = i + 1;
            if (i % kJeBlock == 0) {
                b.grob.push_back(eins);
            } else {
                b.grob.back().nimm(eins);
            }
        }
        return b;
    }

    bool hell(Index vor, Index nach, Index punkt) const {
        std::array<Index, 2> ebenen{-1, -1};
        std::size_t zahl = 0;
        for (const Index nr : {vor, nach}) {
            if (nr >= 0) {
                ebenen[zahl++] = k_.ebene_je_flaeche[zu(nr)];
            }
        }
        const auto zeile = zeile_.find({ebenen[0], ebenen[1]});
        return zeile != zeile_.end() &&
               sicht_.hell[zeile->second * punkte_.size() + zu(punkt)] != 0;
    }

    /// Prueft alle Wege von der Quelle ueber die Kanten a und b zu den Enden. In die Ebene
    /// abgewickelt ist der kuerzeste Weg gerade. nur_ohne: nur Enden ohne Flaeche danach.
    template <class Aufnahme>
    void verbinde(Index a, Index b, Index vor, const std::vector<Ende>& ziele,
                  const Endenbloecke& bloecke, bool nur_ohne,
                  const Aufnahme& nimm) const {
        const Vektor& t = k_.richtung[zu(a)];
        const Vektor bild = spiegle(vor, quelle_);
        const Vektor zur_quelle = bild - k_.anfang_m[zu(a)];
        const Vektor zur_kante = k_.anfang_m[zu(b)] - k_.anfang_m[zu(a)];
        const double z_s = skalar(zur_quelle, t), z_2 = skalar(zur_kante, t);
        const Vektor quer_s = zur_quelle - z_s * t, quer_2 = zur_kante - z_2 * t;
        const double r1 = betrag(quer_s), r2 = betrag(quer_2);
        const double sinn = skalar(t, k_.richtung[zu(b)]);
        const double laenge_a = k_.laenge_m[zu(a)], laenge_b = k_.laenge_m[zu(b)];
        if (!(r1 > kLageM)) {
            return;
        }
        // Beide Beugungspunkte haengen nur von der Steigung ab, laengs durch quer. Zwischen diesen
        // Grenzen liegen sie auf ihren Kanten, mit etwas Spielraum
        const double bis_b = r1 + r2, versatz = z_s - z_2;
        const double b_von = sinn > 0 ? 0 : -laenge_b, b_bis = sinn > 0 ? laenge_b : 0;
        const double flach =
            std::max((-z_s - kLageM) / r1, (b_von - versatz - kLageM) / bis_b);
        const double steil =
            std::min((laenge_a - z_s + kLageM) / r1, (b_bis - versatz + kLageM) / bis_b);
        if (flach > steil) {
            return;
        }
        const auto daneben = [&](const Endenblock& b) {
            const double klein = std::min(sinn * b.laengs_min, sinn * b.laengs_max) - versatz;
            const double gross = std::max(sinn * b.laengs_min, sinn * b.laengs_max) - versatz;
            return gross < flach * (bis_b + (flach < 0 ? b.quer_max : b.quer_min)) ||
                   klein > steil * (bis_b + (steil < 0 ? b.quer_min : b.quer_max));
        };
        std::optional<Winkel> fest;
        const auto pruefe = [&](const Ende& ende) {
            if (!(ende.quer > kLageM)) {
                return;
            }
            const double weite = z_2 + sinn * ende.laengs - z_s;
            const double je_m = weite / (r1 + r2 + ende.quer);
            const double auf_1 = z_s + r1 * je_m;
            const double auf_2 = (z_s + (r1 + r2) * je_m - z_2) * sinn;
            if (!(auf_1 >= 0 && auf_1 < laenge_a && auf_2 >= 0 && auf_2 < laenge_b)) {
                return;
            }
            const bool ist_hell = hell(vor, ende.nach, ende.punkt);
            if (ist_hell && nur_schatten_) {
                return;
            }
            if (!fest) {  // Winkel, die nicht vom Ende abhaengen
                fest = Winkel{winkel(a, quer_s), winkel(b, -1.0 * quer_2), winkel(a, quer_2),
                              winkel(b, quer_s - quer_2)};
            }
            Beugungsweg weg{};
            weg.erste = a;
            weg.zweite = b;
            weg.vor = vor;
            weg.nach = ende.nach;
            weg.punkt = ende.punkt;
            weg.hell = ist_hell;
            weg.quer_1_m = r1;
            weg.quer_2_m = r2;
            if (rechne(weg, ende, *fest, bild, t, quer_2, z_s, z_2)) {
                nimm(weg);
            }
        };
        for (const Endenblock& grob : bloecke.grob) {
            if (daneben(grob)) {
                continue;
            }
            for (std::size_t n = grob.von; n < grob.bis; ++n) {
                const Endenblock& fein = bloecke.fein[n];
                if (nur_ohne && ziele[fein.von].nach >= 0) {
                    return;  // Enden ohne Flaeche stehen vorn
                }
                if (daneben(fein)) {
                    continue;
                }
                for (std::size_t i = fein.von; i < fein.bis; ++i) {
                    pruefe(ziele[i]);
                }
            }
        }
    }

    struct Winkel {
        double ein_1, ein_2, aus_1, ein_hinten;
    };

    bool rechne(Beugungsweg& weg, const Ende& ende, const Winkel& fest, const Vektor& bild,
                const Vektor& t, const Vektor& quer_2, double z_s, double z_2) const {
        const Index a = weg.erste, b = weg.zweite;
        const bool zweifach = a != b, ist_hell = weg.hell != 0;
        const Vektor zum_platz = ende.bild - k_.anfang_m[zu(b)];
        const double laengs = skalar(zum_platz, t);
        const Vektor quer_r = zum_platz - laengs * t;
        const double r3 = betrag(quer_r), gesamt = weg.quer_1_m + weg.quer_2_m + r3;
        weg.quer_3_m = r3;
        weg.laengs_m = laengs + z_2 - z_s;
        const double q1 = z_s + weg.laengs_m * weg.quer_1_m / gesamt;
        const double q2 = z_s + weg.laengs_m * (weg.quer_1_m + weg.quer_2_m) / gesamt;
        const Vektor gerade = ende.bild - bild;
        weg.umweg_m = std::hypot(gesamt, weg.laengs_m) - betrag(gerade);
        // Bei freier Sicht laeuft kein Schall gegen die Luftlinie zurueck
        if (ist_hell && (!(weg.umweg_m < kAusblendenM) ||
                         (zweifach && !(skalar(quer_2, gerade) > 0)))) {
            return false;
        }
        weg.ein_1 = fest.ein_1;
        weg.ein_2 = fest.ein_2;
        weg.ein_hinten = fest.ein_hinten;
        weg.aus_2 = winkel(b, quer_r);
        // Liegt die Kante genau auf der Luftlinie, zaehlt bei freier Sicht die helle Seite
        if (ist_hell && !zweifach && std::abs(std::abs(weg.aus_2 - weg.ein_1) - kPi) < 1e-5) {
            weg.aus_2 = weg.ein_1 + std::copysign(kPi - 1e-5, weg.aus_2 - weg.ein_1);
        }
        weg.aus_1 = zweifach ? fest.aus_1 : weg.aus_2;
        // Quelle und Platz im freien Winkel, ohne Sicht wirft mindestens eine Kante Schatten
        const double ein_b = zweifach ? weg.ein_2 : weg.ein_1;
        const bool schatten = ist_hell || std::abs(weg.aus_1 - weg.ein_1) > kPi - 1e-7 ||
                              std::abs(weg.aus_2 - ein_b) > kPi - 1e-7;
        if (!schatten || !(std::max(weg.ein_1, weg.aus_1) < k_.oeffnung[zu(a)] + 1e-6) ||
            !(std::max(ein_b, weg.aus_2) < k_.oeffnung[zu(b)] + 1e-6)) {
            return false;
        }
        weg.ort_1 = k_.anfang_m[zu(a)] + q1 * t;
        weg.ort_2 = k_.anfang_m[zu(b)] + (q2 - z_2) * t;
        const Vektor vorn = weg.ort_1 + kAbstandM * aussen_[zu(a)];
        const Vektor hinten = weg.ort_2 + kAbstandM * aussen_[zu(b)];
        const Vektor& platz = punkte_[zu(weg.punkt)];
        // Reflexionspunkte vor der Sicht pruefen, das ist billiger
        if ((weg.vor >= 0 && !reflexion_moeglich(weg.vor, quelle_, vorn)) ||
            (weg.nach >= 0 && !reflexion_moeglich(weg.nach, hinten, platz)) ||
            !strecke_frei(weg.vor, quelle_, vorn) || !strecke_frei(weg.nach, hinten, platz)) {
            return false;
        }
        if (zweifach && (!raum_.freie_sicht(vorn, hinten) ||
                         !auf_flaeche(a, b, 0.5 * (weg.ort_1 + weg.ort_2)))) {
            return false;
        }
        weg.aus_vorn = winkel(a, quer_2 + quer_r);
        return true;
    }

    /// Ob der Ort auf einer Flaeche der Ebene liegt, die beide Kanten gemeinsam haben.
    bool auf_flaeche(Index a, Index b, const Vektor& ort) const {
        const Index a1 = k_.ebenen[2 * zu(a)], a2 = k_.ebenen[2 * zu(a) + 1];
        const Index b1 = k_.ebenen[2 * zu(b)], b2 = k_.ebenen[2 * zu(b) + 1];
        const auto& nummern = flaechen_je_ebene_[zu(a1 == b1 || a1 == b2 ? a1 : a2)];
        return std::any_of(nummern.begin(), nummern.end(),
                           [&](std::size_t nr) { return raum_.flaechen()[nr].enthaelt(ort); });
    }

    const Raum& raum_;
    const Beugungskanten& k_;
    Vektor quelle_;
    std::span<const Vektor> punkte_;
    std::span<const Index> zellen_;
    const Sicht& sicht_;
    int ordnung_;
    bool nur_schatten_;
    std::vector<Quader> huellen_;                         // je Flaeche
    std::vector<Vektor> aussen_;                          // je Kante mitten in den freien Raum
    std::vector<std::vector<Index>> folgekanten_;         // je Kante
    std::vector<std::vector<std::size_t>> flaechen_je_ebene_;
    std::vector<Zelle> gruppen_;
    std::map<std::pair<Index, Index>, std::size_t> zeile_;  // in sicht_, je Folge von Ebenen
};

}  // namespace

std::vector<Kantenpaar> finde_kantenpaare(std::span<const Vektor> anfang,
                                          std::span<const Vektor> ende,
                                          std::span<const Vektor> normale) {
    const std::size_t n = anfang.size();
    verlange(ende.size() == n && normale.size() == n, "Felder sind verschieden lang");
    std::vector<double> laenge(n);
    std::vector<Vektor> t(n), einwaerts(n);
    for (std::size_t i = 0; i < n; ++i) {
        laenge[i] = betrag(ende[i] - anfang[i]);
        verlange(laenge[i] > 0, "Kante ohne Laenge");
        t[i] = (1 / laenge[i]) * (ende[i] - anfang[i]);
        einwaerts[i] = kreuz(normale[i], t[i]);
    }
    std::vector<std::vector<Kantenpaar>> teile(n);
    oneapi::tbb::parallel_for(std::size_t{0}, n, [&](std::size_t i) {
        // Kanten auf derselben Geraden in Gegenrichtung
        std::vector<Kantenpaar> nachbarn;
        for (std::size_t j = 0; j < n; ++j) {
            const Vektor rel_a = anfang[j] - anfang[i], rel_b = ende[j] - anfang[i];
            const double x_a = skalar(rel_a, t[i]), x_b = skalar(rel_b, t[i]);
            const double von = std::max(x_b, 0.0), bis = std::min(x_a, laenge[i]);
            if (!(x_a > x_b) || !(bis - von > 10 * kLageM) ||
                !(betrag(rel_a - x_a * t[i]) < kLageM) || !(betrag(rel_b - x_b * t[i]) < kLageM)) {
                continue;
            }
            double w = std::atan2(skalar(einwaerts[j], normale[i]),
                                  skalar(einwaerts[j], einwaerts[i]));
            if (w <= kKnickMin) {
                w += 2 * kPi;
            }
            nachbarn.push_back(
                {static_cast<Index>(i), static_cast<Index>(j), von, bis - von, w});
        }
        for (const Kantenpaar& k : nachbarn) {
            // Beruehren sich Koerper laengs der Kante, zaehlt der naechste Nachbar
            double kleinster = kUnendlich;
            for (const Kantenpaar& j : nachbarn) {
                if (j.von_m < k.von_m + k.laenge_m - kLageM &&
                    j.von_m + j.laenge_m > k.von_m + kLageM) {
                    kleinster = std::min(kleinster, j.oeffnung);
                }
            }
            if (k.erste < k.zweite && k.oeffnung > kPi + kKnickMin &&
                k.oeffnung <= kleinster + 1e-9) {
                teile[i].push_back(k);
            }
        }
    });
    std::vector<Kantenpaar> ergebnis;
    for (const auto& teil : teile) {
        ergebnis.insert(ergebnis.end(), teil.begin(), teil.end());
    }
    return ergebnis;
}

std::vector<Beugungsweg> beugungswege(const Raum& raum, const Beugungskanten& kanten,
                                      std::span<const std::int64_t> paare, const Vektor& quelle,
                                      std::span<const Vektor> punkte,
                                      std::span<const std::int64_t> zellen,
                                      std::span<const std::int64_t> zellgroesse,
                                      const Sicht& sicht, int ordnung, bool nur_schatten) {
    return Wegsuche(raum, kanten, paare, quelle, punkte, zellen, zellgroesse, sicht, ordnung,
                    nur_schatten)
        .suche();
}

}  // namespace akufora
