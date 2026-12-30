// SPDX-License-Identifier: GPL-3.0-or-later
// Python-Anbindung des Kerns als Modul akufora._kern. Punkte sind Felder der Form (N, 3).
#include <pybind11/complex.h>
#include <pybind11/functional.h>
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <functional>
#include <optional>
#include <utility>

#include "akufora/auswertung.hpp"
#include "akufora/beugung.hpp"
#include "akufora/beugungsformel.hpp"
#include "akufora/fdtd.hpp"
#include "akufora/geometrie.hpp"
#include "akufora/gitter.hpp"
#include "akufora/raytracing.hpp"
#include "akufora/spiegelquellen.hpp"

namespace py = pybind11;
using akufora::Polygon;
using akufora::Raum;
using akufora::Vektor;

namespace {
using Punkte = py::array_t<double, py::array::c_style | py::array::forcecast>;
using Nummern = py::array_t<std::int64_t, py::array::c_style | py::array::forcecast>;
static_assert(sizeof(Vektor) == 3 * sizeof(double));

std::span<const Vektor> punkte(const Punkte& feld) {
    if (feld.ndim() != 2 || feld.shape(1) != 3) {
        throw py::value_error("Punkte brauchen die Form (N, 3)");
    }
    return {reinterpret_cast<const Vektor*>(feld.data()), static_cast<std::size_t>(feld.shape(0))};
}

using Felder = py::array_t<double, py::array::c_style | py::array::forcecast>;
using Arten = py::array_t<std::int16_t, py::array::c_style | py::array::forcecast>;
using Ziel = py::array_t<double, py::array::c_style>;  // nie umwandeln, sonst ginge es verloren

template <class T, int Flags>
std::span<const T> feld(const py::array_t<T, Flags>& f) {
    return {f.data(), static_cast<std::size_t>(f.size())};
}

std::span<double> ziel(Ziel& f) {
    return {f.mutable_data(), static_cast<std::size_t>(f.size())};
}

// numpy speichert bool als ein Byte
std::span<std::uint8_t> bytes(py::array_t<bool>& feld) {
    static_assert(sizeof(bool) == 1);
    return {reinterpret_cast<std::uint8_t*>(feld.mutable_data()),
            static_cast<std::size_t>(feld.size())};
}
using Komplexe = py::array_t<std::complex<double>, py::array::c_style | py::array::forcecast>;
using Wahrheit = py::array_t<bool, py::array::c_style | py::array::forcecast>;

/// Feld der Form (n, spalten...), Zeile i fuellt schreibe(i, Zeiger auf ihren Anfang).
template <class T, class Aufgabe>
py::array_t<T> tabelle(std::size_t n, py::ssize_t spalten, const Aufgabe& schreibe) {
    py::array_t<T> f({static_cast<py::ssize_t>(n), spalten});
    T* ziel = f.mutable_data();
    for (std::size_t i = 0; i < n; ++i, ziel += spalten) {
        schreibe(i, ziel);
    }
    return f;
}

/// Filterbank aus den Feldern (Teilfilter, Band, 5) und (Teilfilter, Band, 2).
akufora::Filterbank filterbank(const Felder& koeffizienten, const Felder& anfang,
                               std::size_t rand) {
    if (koeffizienten.ndim() != 3 || koeffizienten.shape(2) != 5) {
        throw py::value_error("koeffizienten brauchen die Form (Teilfilter, Band, 5)");
    }
    return {static_cast<std::size_t>(koeffizienten.shape(0)),
            static_cast<std::size_t>(koeffizienten.shape(1)), feld(koeffizienten), feld(anfang),
            rand};
}

void binde_auswertung(py::module_& m) {
    m.def(
        "bandenergie_je_schritt",
        [](const Felder& druck, const Felder& koeffizienten, const Felder& anfang,
           std::size_t rand, const Nummern& grenzen) {
            const auto bank = filterbank(koeffizienten, anfang, rand);
            if (druck.ndim() != 2 || grenzen.size() < 1) {
                throw py::value_error("druck braucht die Form (P, T), grenzen mindestens einen");
            }
            Ziel energie({druck.shape(0), grenzen.size() - 1, koeffizienten.shape(1)});
            const auto aus = ziel(energie);
            {
                py::gil_scoped_release frei;
                akufora::bandenergie_je_schritt(
                    feld(druck), static_cast<std::size_t>(druck.shape(0)), bank, feld(grenzen), aus);
            }
            return energie;
        },
        py::arg("druck"), py::arg("koeffizienten"), py::arg("anfang"), py::arg("rand"),
        py::arg("grenzen"));
    m.def(
        "filtere",
        [](const Felder& druck, const Felder& koeffizienten, const Felder& anfang,
           std::size_t rand) {
            const auto bank = filterbank(koeffizienten, anfang, rand);
            if (druck.ndim() != 2) {
                throw py::value_error("druck braucht die Form (P, T)");
            }
            Ziel ergebnis({druck.shape(0), druck.shape(1)});
            const auto aus = ziel(ergebnis);
            {
                py::gil_scoped_release frei;
                akufora::filtere(feld(druck), static_cast<std::size_t>(druck.shape(0)), bank, aus);
            }
            return ergebnis;
        },
        py::arg("druck"), py::arg("koeffizienten"), py::arg("anfang"), py::arg("rand"));
    m.def(
        "echo_kriterium",
        [](const Felder& druck, const Felder& beginn, const Felder& koeffizienten,
           const Felder& anfang, std::size_t rand, double abtastrate, double exponent,
           double dauer, double vorlauf) {
            const auto bank = filterbank(koeffizienten, anfang, rand);
            if (druck.ndim() != 2 || beginn.size() != druck.shape(0)) {
                throw py::value_error("druck braucht die Form (P, T), beginn (P,)");
            }
            Ziel wert(beginn.size()), zeit(beginn.size());
            const auto aus_wert = ziel(wert), aus_zeit = ziel(zeit);
            {
                py::gil_scoped_release frei;
                akufora::echo_kriterium(feld(druck), feld(beginn), bank, abtastrate, exponent,
                                        dauer, vorlauf, aus_wert, aus_zeit);
            }
            return py::make_tuple(wert, zeit);
        },
        py::arg("druck"), py::arg("beginn_s"), py::arg("koeffizienten"), py::arg("anfang"),
        py::arg("rand"), py::arg("abtastrate_hz"), py::arg("exponent"), py::arg("dauer_s"),
        py::arg("vorlauf_s"));
    m.def(
        "kennwerte",
        [](const Felder& energie, const Felder& beginn, double aufloesung) {
            if (energie.ndim() != 3 || beginn.size() != energie.shape(0)) {
                throw py::value_error("energie braucht die Form (P, T, B), beginn (P,)");
            }
            Ziel werte({py::ssize_t{7}, energie.shape(0), energie.shape(2)});
            const auto aus = ziel(werte);
            {
                py::gil_scoped_release frei;
                akufora::kennwerte(feld(energie), feld(beginn),
                                   static_cast<std::size_t>(energie.shape(2)), aufloesung, aus);
            }
            return werte;
        },
        py::arg("energie"), py::arg("beginn_s"), py::arg("aufloesung_s"));
}

void binde_beugung(py::module_& m, py::class_<Raum>& raum) {
    m.def(
        "finde_kantenpaare",
        [](const Punkte& anfang, const Punkte& ende, const Punkte& normale) {
            std::vector<akufora::Kantenpaar> k;
            {
                const auto a = punkte(anfang), b = punkte(ende), n = punkte(normale);
                py::gil_scoped_release frei;
                k = akufora::finde_kantenpaare(a, b, n);
            }
            return py::make_tuple(
                tabelle<std::int64_t>(k.size(), 2,
                                      [&](std::size_t i, std::int64_t* z) {
                                          z[0] = k[i].erste;
                                          z[1] = k[i].zweite;
                                      }),
                tabelle<double>(k.size(), 3, [&](std::size_t i, double* z) {
                    z[0] = k[i].von_m;
                    z[1] = k[i].laenge_m;
                    z[2] = k[i].oeffnung;
                }));
        },
        "Nummern (N, 2); Anfang, Laenge und Oeffnung (N, 3)", py::arg("anfang_m"),
        py::arg("ende_m"), py::arg("normale"));
    m.def(
        "bandenergie_kohaerent",
        [](const Komplexe& druck, const Felder& zeit, const Nummern& filter, const Komplexe& gang,
           const Felder& teilmitte, const Felder& teilbreite) {
            if (druck.ndim() != 3 || gang.ndim() != 3) {
                throw py::value_error("druck und gang brauchen drei Achsen");
            }
            Ziel energie({druck.shape(1), druck.shape(2)});
            const auto aus = ziel(energie);
            const akufora::Schallanteile a{feld(druck), feld(zeit), feld(filter),
                                               feld(gang), feld(teilmitte), feld(teilbreite)};
            {
                py::gil_scoped_release frei;
                std::fill(aus.begin(), aus.end(), 0.0);
                akufora::bandenergie_kohaerent(a, aus);
            }
            return energie;
        },
        py::arg("druck"), py::arg("zeit_s"), py::arg("filter"), py::arg("gang"),
        py::arg("teilmitte_hz"), py::arg("teilbreite_hz"));
    m.def(
        "spektrum_kohaerent",
        [](const Komplexe& druck, const Felder& zeit, const Nummern& filter, const Komplexe& gang,
           const Nummern& band, const Felder& gewicht, double beginn, double abstand) {
            if (druck.ndim() != 3) {
                throw py::value_error("druck braucht drei Achsen");
            }
            Komplexe summe({druck.shape(1), band.size()});
            const std::span aus(summe.mutable_data(), static_cast<std::size_t>(summe.size()));
            const akufora::Spektrumanteile a{feld(druck), feld(zeit),    feld(filter), feld(gang),
                                             feld(band),  feld(gewicht), beginn,       abstand};
            {
                py::gil_scoped_release frei;
                std::fill(aus.begin(), aus.end(), 0.0);
                akufora::spektrum_kohaerent(a, aus);
            }
            return summe;
        },
        py::arg("druck"), py::arg("zeit_s"), py::arg("filter"), py::arg("gang"), py::arg("band"),
        py::arg("gewicht"), py::arg("beginn_hz"), py::arg("abstand_hz"));
    m.def(
        "beugungsfaktoren",
        [](const Felder& werte, const Wahrheit& zweifach, const Wahrheit& hell, const Felder& k) {
            if (werte.ndim() != 2 || werte.shape(1) != 13 || zweifach.size() != werte.shape(0) ||
                hell.size() != werte.shape(0)) {
                throw py::value_error("werte braucht die Form (N, 13), zweifach und hell (N,)");
            }
            std::vector<akufora::Beugungslage> wege(static_cast<std::size_t>(werte.shape(0)));
            for (std::size_t i = 0; i < wege.size(); ++i) {
                const double* w = werte.data() + 13 * i;
                wege[i] = {w[0], w[1], w[2], w[3],  w[4],  w[5],  w[6],
                           w[7], w[8], w[9], w[10], w[11], w[12], zweifach.data()[i],
                           hell.data()[i]};
            }
            Komplexe faktor({werte.shape(0), k.size()});
            const std::span aus(faktor.mutable_data(), static_cast<std::size_t>(faktor.size()));
            {
                const auto wellenzahlen = feld(k);
                py::gil_scoped_release frei;
                akufora::beugungsfaktoren(wege, wellenzahlen, aus);
            }
            return faktor;
        },
        "Spalten von werte wie die Felder von Beugungslage; Ergebnis (N, F)", py::arg("werte"),
        py::arg("zweifach"), py::arg("hell"), py::arg("k"));
    raum.def(
        "spiegelbilder",
        [](const Raum& r, const Punkte& quelle, const Punkte& punkte_m, int ordnung) {
            const auto q = punkte(quelle), p = punkte(punkte_m);
            if (q.size() != 1) {
                throw py::value_error("Genau eine Quelle angeben");
            }
            std::vector<akufora::Spiegelbild> bilder;
            {
                py::gil_scoped_release frei;
                bilder = akufora::spiegelbilder(r, q[0], p, ordnung);
            }
            py::list ergebnis;
            for (const auto& b : bilder) {
                py::array_t<double> ort(3);
                for (int a = 0; a < 3; ++a) {
                    ort.mutable_data()[a] = b.ort_m[a];
                }
                ergebnis.append(py::make_tuple(
                    py::tuple(py::cast(b.folge)), ort,
                    py::array_t<std::int64_t>(static_cast<py::ssize_t>(b.punkte.size()),
                                              b.punkte.data())));
            }
            return ergebnis;
        },
        "Je hoerbarem Bild: Folge der Flaechen, Ort, Nummern der Punkte", py::arg("quelle_m"),
        py::arg("punkte_m"), py::arg("ordnung"));
    raum.def(
        "beugungswege",
        [](const Raum& r, const Punkte& anfang, const Punkte& richtung, const Felder& laenge,
           const Punkte& flaeche, const Punkte& normale, const Felder& oeffnung,
           const Nummern& ebenen, const Nummern& ebene_je_flaeche, const Nummern& paare,
           const Punkte& quelle, const Punkte& punkte_m, const Nummern& zellen,
           const Nummern& zellgroesse, const Nummern& sicht_ebenen, const Wahrheit& hell,
           int ordnung, bool nur_schatten) {
            const auto q = punkte(quelle), p = punkte(punkte_m);
            if (q.size() != 1) {
                throw py::value_error("Genau eine Quelle angeben");
            }
            const akufora::Beugungskanten kanten{
                punkte(anfang), punkte(richtung), feld(laenge), punkte(flaeche),
                punkte(normale), feld(oeffnung), feld(ebenen), feld(ebene_je_flaeche)};
            const akufora::Sicht sicht{
                feld(sicht_ebenen), {reinterpret_cast<const std::uint8_t*>(hell.data()),
                                     static_cast<std::size_t>(hell.size())}};
            std::vector<akufora::Beugungsweg> w;
            {
                const auto n = feld(paare), z = feld(zellen), g = feld(zellgroesse);
                py::gil_scoped_release frei;
                w = akufora::beugungswege(r, kanten, n, q[0], p, z, g, sicht, ordnung,
                                              nur_schatten);
            }
            return py::make_tuple(
                tabelle<std::int64_t>(w.size(), 6,
                                      [&](std::size_t i, std::int64_t* z) {
                                          std::copy_n(std::array{w[i].erste, w[i].zweite, w[i].vor,
                                                                 w[i].nach, w[i].punkt, w[i].hell}
                                                          .data(),
                                                      6, z);
                                      }),
                tabelle<double>(w.size(), 17, [&](std::size_t i, double* z) {
                    const auto& b = w[i];
                    std::copy_n(std::array{b.ort_1.x, b.ort_1.y, b.ort_1.z, b.ort_2.x, b.ort_2.y,
                                           b.ort_2.z, b.quer_1_m, b.quer_2_m, b.quer_3_m,
                                           b.laengs_m, b.umweg_m, b.ein_1, b.aus_1, b.ein_2,
                                           b.aus_2, b.ein_hinten, b.aus_vorn}
                                    .data(),
                                17, z);
                }));
        },
        "Nummern (N, 6) und Laengen (N, 17), siehe _FreieWege in beugung.py", py::kw_only(),
        py::arg("anfang_m"), py::arg("richtung"), py::arg("laenge_m"), py::arg("flaeche"),
        py::arg("normale"), py::arg("oeffnung"), py::arg("ebenen"), py::arg("ebene_je_flaeche"),
        py::arg("paare"), py::arg("quelle_m"), py::arg("punkte_m"), py::arg("zellen"),
        py::arg("zellgroesse"), py::arg("sicht_ebenen"), py::arg("hell"), py::arg("ordnung"),
        py::arg("nur_schatten"));
}

template <class Zahl>
void binde_wellenrechnung(py::module_& m, const char* name) {
    using akufora::Wellenrechnung;
    using Zahlen = py::array_t<Zahl, py::array::c_style | py::array::forcecast>;
    py::class_<Wellenrechnung<Zahl>>(m, name)
        .def(py::init([](const std::array<std::int64_t, 3>& form,
                         const std::array<Zahl, 3>& quadrat, const Zahlen& k, const Zahlen& wand,
                         const Nummern& geschnitten, const Zahlen& nachbarn, const Zahlen& zeit,
                         const std::vector<std::tuple<Nummern, Zahlen, Zahlen, Zahlen, Zahlen,
                                                      Zahlen>>& kreise,
                         const std::vector<std::tuple<Nummern, Felder, Felder, Felder, Felder>>&
                             schwinger,
                         const Nummern& quellzellen, const Nummern& empfangszellen) {
                 akufora::Wellenaufbau<Zahl> a;
                 a.form = form;
                 a.quadrat = quadrat;
                 a.k = feld(k);
                 a.wand = feld(wand);
                 a.geschnitten = feld(geschnitten);
                 a.nachbarn = feld(nachbarn);
                 a.zeit = feld(zeit);
                 for (const auto& [zellen, faktor, a1, a2, b1, b2] : kreise) {
                     a.kreise.push_back({feld(zellen), feld(faktor), feld(a1), feld(a2), feld(b1),
                                         feld(b2)});
                 }
                 for (const auto& [zellen, faktor, k_alt, k_druck, feder] : schwinger) {
                     a.schwinger.push_back(
                         {feld(zellen), feld(faktor), feld(k_alt), feld(k_druck), feld(feder)});
                 }
                 a.quellzellen = feld(quellzellen);
                 a.empfangszellen = feld(empfangszellen);
                 py::gil_scoped_release frei;
                 return std::make_unique<Wellenrechnung<Zahl>>(a);
             }),
             py::kw_only(), py::arg("form"), py::arg("quadrat"), py::arg("k"), py::arg("wand"),
             py::arg("geschnitten"), py::arg("nachbarn"), py::arg("zeit"), py::arg("kreise"),
             py::arg("schwinger"), py::arg("quellzellen"), py::arg("empfangszellen"))
        .def(
            "rechne",
            [](Wellenrechnung<Zahl>& w, const Felder& anregung, py::ssize_t empfaenger,
               std::int64_t jeder, int threads) {
                if (anregung.ndim() != 2 || jeder < 1) {
                    throw py::value_error("anregung braucht die Form (Schritte, Quellzellen)");
                }
                const py::ssize_t schritte = anregung.shape(0);
                // std::int64_t und py::ssize_t sind unter macOS verschiedene Typen
                const auto zeilen = static_cast<py::ssize_t>((schritte + jeder - 1) / jeder);
                py::array_t<Zahl> druck({zeilen, empfaenger});
                const std::span<Zahl> aus(druck.mutable_data(),
                                          static_cast<std::size_t>(druck.size()));
                {
                    py::gil_scoped_release frei;
                    w.rechne(schritte, feld(anregung), aus, jeder, threads);
                }
                return druck;
            },
            "Rechnet weiter; Rueckgabe: Druck der Empfangszellen vor jedem jeder-ten Schritt",
            py::arg("anregung"), py::arg("empfaenger"), py::arg("jeder") = 1,
            py::arg("threads") = 0);
}
}  // namespace

PYBIND11_MODULE(_kern, m) {
    m.doc() = "Rechenkern in C++: Geometrie, Strahl-Schnitte, Spiegelquellen, Beugung, Ray Tracing und FDTD";
    binde_wellenrechnung<float>(m, "Wellenrechnung32");
    binde_wellenrechnung<double>(m, "Wellenrechnung64");
    py::class_<Raum> raum(m, "Raum");
    binde_beugung(m, raum);
    binde_auswertung(m);
    raum        .def(py::init([](const std::vector<Punkte>& ecken) {
                 std::vector<Polygon> flaechen;
                 for (const Punkte& e : ecken) {
                     const auto p = punkte(e);
                     flaechen.emplace_back(std::vector<Vektor>(p.begin(), p.end()));
                 }
                 return Raum(std::move(flaechen));
             }),
             py::arg("ecken_m"))
        .def_property_readonly("volumen_m3", &Raum::volumen_m3)
        .def_property_readonly("flaechen_m2",
                               [](const Raum& r) {
                                   std::vector<double> werte;
                                   for (const Polygon& f : r.flaechen()) {
                                       werte.push_back(f.flaeche_m2());
                                   }
                                   return py::array_t<double>(py::cast(werte));
                               })
        .def_property_readonly("normalen",
                               [](const Raum& r) {
                                   py::array_t<double> werte(
                                       {static_cast<py::ssize_t>(r.flaechen().size()),
                                        py::ssize_t{3}});
                                   auto* ziel = reinterpret_cast<Vektor*>(werte.mutable_data());
                                   for (const Polygon& f : r.flaechen()) {
                                       *ziel++ = f.normale();
                                   }
                                   return werte;
                               })
        .def(
            "freie_sicht",
            [](const Raum& r, const Punkte& von, const Punkte& nach) {
                const auto a = punkte(von), b = punkte(nach);
                py::array_t<bool> ergebnis(static_cast<py::ssize_t>(a.size()));
                const auto ziel = bytes(ergebnis);
                {
                    py::gil_scoped_release frei;
                    r.freie_sicht(a, b, ziel);
                }
                return ergebnis;
            },
            py::arg("von_m"), py::arg("nach_m"))
        .def(
            "naechste_flaeche",
            [](const Raum& r, const Punkte& ort, const Punkte& richtung) {
                const auto a = punkte(ort), b = punkte(richtung);
                const auto anzahl = static_cast<py::ssize_t>(a.size());
                py::array_t<std::int64_t> flaeche(anzahl);
                py::array_t<double> weite(anzahl);
                {
                    const std::span<std::int64_t> f(flaeche.mutable_data(), a.size());
                    const std::span<double> w(weite.mutable_data(), a.size());
                    py::gil_scoped_release frei;
                    r.naechste_flaeche(a, b, f, w);
                }
                return py::make_tuple(flaeche, weite);
            },
            py::arg("ort_m"), py::arg("richtung"))
        .def(
            "enthaelt",
            [](const Raum& r, const Nummern& nummer, const Punkte& punkte_m) {
                const auto p = punkte(punkte_m);
                const std::span<const std::int64_t> nr(nummer.data(),
                                                       static_cast<std::size_t>(nummer.size()));
                py::array_t<bool> ergebnis(static_cast<py::ssize_t>(p.size()));
                const auto ziel = bytes(ergebnis);
                {
                    py::gil_scoped_release frei;
                    r.enthaelt(nr, p, ziel);
                }
                return ergebnis;
            },
            py::arg("nummer"), py::arg("punkte_m"))
        .def(
            "schnitte",
            [](const Raum& r, int achse, const Felder& x, const Felder& y) {
                std::vector<akufora::Schnittpunkt> punkte_;
                {
                    py::gil_scoped_release frei;
                    punkte_ = akufora::schnitte(r, {achse, feld(x), feld(y)});
                }
                const auto anzahl = static_cast<py::ssize_t>(punkte_.size());
                py::array_t<std::int64_t> linie(anzahl);
                py::array_t<double> ort(anzahl), normale(anzahl);
                for (std::size_t i = 0; i < punkte_.size(); ++i) {
                    linie.mutable_data()[i] = punkte_[i].linie;
                    ort.mutable_data()[i] = punkte_[i].ort_m;
                    normale.mutable_data()[i] = punkte_[i].normale;
                }
                return py::make_tuple(linie, ort, normale);
            },
            py::arg("achse"), py::arg("x_m"), py::arg("y_m"))
        .def(
            "linienanteile",
            [](const Raum& r, const Felder& x, const Felder& y, std::int64_t je_x,
               std::int64_t je_y, double unten, double zelle, std::int64_t zellen_z) {
                if (je_x < 1 || je_y < 1) {
                    throw py::value_error("Je Zelle ist mindestens eine Linie noetig");
                }
                const std::array<py::ssize_t, 3> form{static_cast<py::ssize_t>(x.size() / je_x),
                                                      static_cast<py::ssize_t>(y.size() / je_y),
                                                      static_cast<py::ssize_t>(zellen_z)};
                Ziel anteil(form), unterseite(form);
                {
                    const auto a = ziel(anteil), u = ziel(unterseite);
                    py::gil_scoped_release frei;
                    akufora::linienanteile(r, feld(x), feld(y), je_x, je_y, unten, zelle,
                                               zellen_z, a, u);
                }
                return py::make_tuple(anteil, unterseite);
            },
            py::arg("x_m"), py::arg("y_m"), py::arg("je_x"), py::arg("je_y"), py::arg("unten_m"),
            py::arg("zelle_m"), py::arg("zellen_z"))
        .def(
            "naechste_zum_punkt",
            [](const Raum& r, const Punkte& punkte_m, const Nummern& nummern, double nah) {
                const auto p = punkte(punkte_m);
                py::array_t<std::int64_t> ergebnis(static_cast<py::ssize_t>(p.size()));
                {
                    const std::span<std::int64_t> aus(ergebnis.mutable_data(), p.size());
                    py::gil_scoped_release frei;
                    akufora::naechste_zum_punkt(r, p, feld(nummern), nah, aus);
                }
                return ergebnis;
            },
            py::arg("punkte_m"), py::arg("nummern"), py::arg("nah_m"))
        .def(
            "verfolge",
            [](const Raum& r, const Punkte& ort, const Punkte& richtung, const Felder& energie,
               const Felder& absorption, const Felder& streugrad,
               const std::optional<Felder>& gewichte, const Felder& daempfung,
               const Nummern& baender, const Punkte& punkte_m, Ziel kurve,
               std::optional<Ziel> seitlich, const std::optional<Punkte>& querachse,
               const Arten& pendel, double radius, double c, double start, double aufloesung,
               int spiegelordnung, int pendel_ab_ordnung, std::uint64_t startwert, int threads,
               std::function<void(std::int64_t)> fortschritt) {
                if (kurve.ndim() != 3 || kurve.shape(0) != punkte_m.shape(0)) {
                    throw py::value_error("kurve braucht die Form (Punkte, Schritte, Baender)");
                }
                akufora::Strahlauftrag a;
                a.ort_m = punkte(ort);
                a.richtung = punkte(richtung);
                a.energie = feld(energie);
                a.absorption = feld(absorption);
                a.streugrad = feld(streugrad);
                if (gewichte) {
                    a.gewichte = feld(*gewichte);
                }
                a.daempfung_db_m = feld(daempfung);
                a.baender = feld(baender);
                a.punkte_m = punkte(punkte_m);
                if (querachse) {
                    a.querachse = punkte(*querachse);
                }
                a.pendel = feld(pendel);
                a.radius_m = radius;
                a.schallgeschwindigkeit_m_s = c;
                a.start_s = start;
                a.aufloesung_s = aufloesung;
                a.spiegelordnung = spiegelordnung;
                a.pendel_ab_ordnung = pendel_ab_ordnung;
                a.startwert = startwert;
                a.threads = threads;
                a.fortschritt = std::move(fortschritt);
                akufora::Kurven k;
                k.energie = ziel(kurve);
                if (seitlich) {
                    k.seitlich = ziel(*seitlich);
                }
                k.schritte = kurve.shape(1);
                k.baender_gesamt = kurve.shape(2);
                py::gil_scoped_release frei;
                return akufora::verfolge(r, a, k);
            },
            "Addiert die Energie der Strahlen in kurve und seitlich; Rueckgabe: Zahl der verlorenen",
            py::kw_only(), py::arg("ort_m"), py::arg("richtung"), py::arg("energie"),
            py::arg("absorption"), py::arg("streugrad"), py::arg("gewichte"),
            py::arg("daempfung_db_m"), py::arg("baender"), py::arg("punkte_m"),
            py::arg("kurve").noconvert(), py::arg("seitlich").noconvert(), py::arg("querachse"),
            py::arg("pendel"), py::arg("radius_m"), py::arg("schallgeschwindigkeit_m_s"),
            py::arg("start_s"), py::arg("aufloesung_s"), py::arg("spiegelordnung"),
            py::arg("pendel_ab_ordnung"), py::arg("startwert"), py::arg("threads"),
            py::arg("fortschritt") = py::none());
}
