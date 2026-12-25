// SPDX-License-Identifier: GPL-3.0-or-later
// Kleine Hilfen fuer Tests ohne externe Abhaengigkeit.
#pragma once

#include <cmath>
#include <cstdio>

namespace pruefung {

inline int fehler = 0;

inline void wahr(bool ok, const char* name) {
    std::printf(ok ? "ok     %s\n" : "FEHLER %s\n", name);
    fehler += ok ? 0 : 1;
}

inline void nahe(double ist, double soll, double toleranz, const char* name) {
    const bool ok = std::fabs(ist - soll) <= toleranz;
    if (!ok) {
        std::printf("       ist %.9g, soll %.9g\n", ist, soll);
    }
    wahr(ok, name);
}

template <class Fehler, class Aufgabe>
void wirft(const Aufgabe& aufgabe, const char* name) {
    bool ok = false;
    try {
        aufgabe();
    } catch (const Fehler&) {
        ok = true;
    }
    wahr(ok, name);
}

}  // namespace pruefung
