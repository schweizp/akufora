# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.25)

project(raumakustik
  VERSION 0.1.0
  DESCRIPTION "Akustik-Simulation fuer Veranstaltungssaele"
  LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

option(RAUMAKUSTIK_BUILD_TESTS "Tests bauen" ON)
option(RAUMAKUSTIK_PYTHON "Python-Modul raumakustik._kern bauen" OFF)

if(MSVC)
  add_compile_options(/W4 /permissive- /utf-8)
else()
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

include(cmake/Abhaengigkeiten.cmake)
add_subdirectory(cpp)

if(RAUMAKUSTIK_BUILD_TESTS)
  enable_testing()
  add_subdirectory(cpp/tests)
endif()
