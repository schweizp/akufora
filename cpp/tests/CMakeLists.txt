# SPDX-License-Identifier: GPL-3.0-or-later
# Minimaler Test ohne externe Abhaengigkeit; spaeter z. B. durch Catch2 oder GoogleTest ersetzen.
add_executable(kern_tests test_statistik.cpp)
target_link_libraries(kern_tests PRIVATE raumakustik_kern)
add_test(NAME kern_tests COMMAND kern_tests)
