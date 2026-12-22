# SPDX-License-Identifier: GPL-3.0-or-later
add_library(raumakustik_kern
  src/statistik.cpp)

target_include_directories(raumakustik_kern PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)

target_compile_features(raumakustik_kern PUBLIC cxx_std_20)
