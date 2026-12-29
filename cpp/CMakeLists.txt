# SPDX-License-Identifier: GPL-3.0-or-later
add_library(akufora_kern STATIC
  src/auswertung.cpp
  src/beugung.cpp
  src/beugungsformel.cpp
  src/fdtd.cpp
  src/geometrie.cpp
  src/gitter.cpp
  src/raytracing.cpp
  src/spiegelquellen.cpp
  src/statistik.cpp)

target_include_directories(akufora_kern PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)

target_compile_features(akufora_kern PUBLIC cxx_std_20)
target_link_libraries(akufora_kern PRIVATE embree TBB::tbb)
set_target_properties(akufora_kern PROPERTIES POSITION_INDEPENDENT_CODE ON)

# Windows findet Bibliotheken nur neben dem Programm; TBB aus dem eigenen Paket, nicht das aus Embree
function(akufora_bibliotheken_daneben ziel)
  if(WIN32)
    add_custom_command(TARGET ${ziel} POST_BUILD
      COMMAND ${CMAKE_COMMAND} -E copy_if_different
        $<TARGET_FILE:embree> $<TARGET_FILE:TBB::tbb> $<TARGET_FILE_DIR:${ziel}>
      COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "$<PATH:REMOVE_FILENAME,$<TARGET_PROPERTY:TBB::tbb,IMPORTED_LOCATION_RELEASE>>tbb12.dll"
        $<TARGET_FILE_DIR:${ziel}>)
  endif()
endfunction()

if(AKUFORA_PYTHON)
  # Landet direkt im Paket, damit die editierbare Installation es findet
  pybind11_add_module(_kern python/modul.cpp)
  target_link_libraries(_kern PRIVATE akufora_kern)
  set(paket "${PROJECT_SOURCE_DIR}/python/src/akufora")
  set_target_properties(_kern PROPERTIES
    LIBRARY_OUTPUT_DIRECTORY "${paket}" RUNTIME_OUTPUT_DIRECTORY "${paket}")
  akufora_bibliotheken_daneben(_kern)
endif()
