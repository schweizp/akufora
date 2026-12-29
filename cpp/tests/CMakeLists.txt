# SPDX-License-Identifier: GPL-3.0-or-later
# Tests ohne externe Abhaengigkeit; ein Programm je Datei, Rueckgabe 0 heisst bestanden.
foreach(name statistik geometrie raytracing fdtd gitter spiegelquellen beugungsformel auswertung)
  add_executable(test_${name} test_${name}.cpp)
  target_link_libraries(test_${name} PRIVATE akufora_kern)
  akufora_bibliotheken_daneben(test_${name})
  add_test(NAME ${name} COMMAND test_${name})
endforeach()
