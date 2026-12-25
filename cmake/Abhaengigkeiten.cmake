# SPDX-License-Identifier: GPL-3.0-or-later
# Laedt die offiziellen Pakete mit Pruefsumme, einmal fuer alle Presets:
#   Intel Embree 4.5.0 (Apache-2.0), oneTBB 2023.3.0 (Apache-2.0), pybind11 3.1.0 (BSD-3-Clause)
# oneTBB fuer Apple Silicon entsteht aus dem Quelltext, dafuer gibt es kein Paket.
include(FetchContent)
if(NOT DEFINED FETCHCONTENT_BASE_DIR OR FETCHCONTENT_BASE_DIR STREQUAL "${CMAKE_BINARY_DIR}/_deps")
  set(FETCHCONTENT_BASE_DIR "${CMAKE_SOURCE_DIR}/build/_pakete" CACHE PATH "Ordner der Pakete" FORCE)
endif()

if(WIN32 AND CMAKE_SIZEOF_VOID_P EQUAL 8 AND NOT CMAKE_CXX_COMPILER_ARCHITECTURE_ID MATCHES "ARM")
  set(embree_datei "embree-4.5.0.x64.windows.zip")
  set(embree_summe 06771c1463008e2fac2c9ae165902de302946f70b1b0fd21f91c55a4c88683f6)
  set(tbb_datei "oneapi-tbb-2023.3.0-win.zip")
  set(tbb_summe 32e7058375b7aaec78c4720d161a707e29148545137c9b1972602690bbc3d4d2)
elseif(APPLE)
  if(CMAKE_SYSTEM_PROCESSOR STREQUAL "arm64")
    set(embree_datei "embree-4.5.0.arm64.macosx.zip")
    set(embree_summe 3517a6a1bf643dad5539bf53a5eda3670083c33fa9766233f059f8e597d09353)
  else()
    set(embree_datei "embree-4.5.0.x86_64.macosx.zip")
    set(embree_summe 23cc087bc744a7d3919e8a1b4be0343bc0adea283d7ce27c3d6ad86b9633bc07)
  endif()
  set(tbb_datei "oneapi-tbb-2023.3.0-mac.tgz")
  set(tbb_summe 7c80a75aa08b78b27690f3046340ad5f1248d8fcfbfdee3e00f45db792568aaf)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_SYSTEM_PROCESSOR STREQUAL "x86_64")
  set(embree_datei "embree-4.5.0.x86_64.linux.tar.gz")
  set(embree_summe b21b8062f30cef8d568225a5bda97119702d68fe4c458b8b0f517bda8c6bcf64)
  set(tbb_datei "oneapi-tbb-2023.3.0-lin.tgz")
  set(tbb_summe 1a85f2debbf02021d786bbdb5ecc0b242751306fe27780c09155fea0df02ee69)
endif()

# Das Paket von oneTBB fuer macOS enthaelt nur Programme fuer Intel-Prozessoren
set(tbb_aus_quelltext OFF)
if(APPLE AND CMAKE_SYSTEM_PROCESSOR STREQUAL "arm64")
  set(tbb_aus_quelltext ON)
endif()
option(RAUMAKUSTIK_TBB_QUELLTEXT "oneTBB aus dem Quelltext bauen" ${tbb_aus_quelltext})

if(embree_datei)
  FetchContent_Declare(embree
    URL "https://github.com/RenderKit/embree/releases/download/v4.5.0/${embree_datei}"
    URL_HASH SHA256=${embree_summe} DOWNLOAD_EXTRACT_TIMESTAMP ON
    SOURCE_SUBDIR kein_cmake)
  FetchContent_MakeAvailable(embree)
  # Unter Linux liegen die CMake-Dateien in lib64, dort sucht CMake unter Debian und Ubuntu nicht
  file(GLOB embree_DIR "${embree_SOURCE_DIR}/lib*/cmake/embree-4.5.0")
  if(NOT WIN32)
    # Embree bringt ein aelteres oneTBB mit; es soll dasselbe laden wie der Rechenkern
    file(GLOB embree_tbb "${embree_SOURCE_DIR}/lib*/libtbb*")
    if(embree_tbb)
      file(REMOVE ${embree_tbb})
    endif()
  endif()
  if(RAUMAKUSTIK_TBB_QUELLTEXT)
    set(TBB_TEST OFF CACHE BOOL "" FORCE)
    set(TBB_STRICT OFF CACHE BOOL "" FORCE)
    set(TBB_INSTALL OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(tbb_quelltext
      URL "https://github.com/uxlfoundation/oneTBB/archive/refs/tags/v2023.3.0.tar.gz"
      URL_HASH SHA256=f2d7d19d8ae965723bf28d39325c29b1eee4c2f7529adbd8a5853017014e0c20
      DOWNLOAD_EXTRACT_TIMESTAMP ON SYSTEM)
    FetchContent_MakeAvailable(tbb_quelltext)
  else()
    FetchContent_Declare(tbb
      URL "https://github.com/uxlfoundation/oneTBB/releases/download/v2023.3.0/${tbb_datei}"
      URL_HASH SHA256=${tbb_summe} DOWNLOAD_EXTRACT_TIMESTAMP ON
      SOURCE_SUBDIR kein_cmake)
    FetchContent_MakeAvailable(tbb)
    list(PREPEND CMAKE_PREFIX_PATH "${tbb_SOURCE_DIR}")
  endif()
endif()
# Ohne Paket fuer das System (z. B. Linux auf ARM) sucht CMake installierte Bibliotheken
if(NOT TARGET TBB::tbb)
  find_package(TBB REQUIRED COMPONENTS tbb)
endif()
find_package(embree 4 REQUIRED)

if(RAUMAKUSTIK_PYTHON)
  # Umgebung des Projekts bevorzugen
  foreach(python Scripts/python.exe bin/python)
    if(NOT DEFINED Python_EXECUTABLE AND EXISTS "${CMAKE_SOURCE_DIR}/.venv/${python}")
      set(Python_EXECUTABLE "${CMAKE_SOURCE_DIR}/.venv/${python}")
    endif()
  endforeach()
  if(DEFINED Python_EXECUTABLE)  # auch mit Rueckstrichen, wie sie Windows liefert
    file(TO_CMAKE_PATH "${Python_EXECUTABLE}" Python_EXECUTABLE)
  endif()
  set(PYBIND11_FINDPYTHON ON)
  FetchContent_Declare(pybind11
    URL "https://github.com/pybind/pybind11/archive/refs/tags/v3.1.0.tar.gz"
    URL_HASH SHA256=ef712655692a2e9bf7bb7874c022564a45f91d847ddee987e720cd9e28849665
    DOWNLOAD_EXTRACT_TIMESTAMP ON SYSTEM)
  FetchContent_MakeAvailable(pybind11)
endif()
