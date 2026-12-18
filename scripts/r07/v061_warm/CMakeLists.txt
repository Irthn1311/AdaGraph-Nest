cmake_minimum_required(VERSION 3.28)
project(V061Warm LANGUAGES CXX)

find_package(Git REQUIRED)
set(PACKINGSOLVER_SOURCE "" CACHE PATH "Clean checkout of the pinned PackingSolver")
execute_process(
    COMMAND "${GIT_EXECUTABLE}" -C "${PACKINGSOLVER_SOURCE}" rev-parse HEAD
    OUTPUT_VARIABLE source_commit OUTPUT_STRIP_TRAILING_WHITESPACE
    COMMAND_ERROR_IS_FATAL ANY)
execute_process(
    COMMAND "${GIT_EXECUTABLE}" -C "${PACKINGSOLVER_SOURCE}" status --porcelain
    OUTPUT_VARIABLE source_status OUTPUT_STRIP_TRAILING_WHITESPACE
    COMMAND_ERROR_IS_FATAL ANY)
if(NOT source_commit STREQUAL "43062ab1acda30b605fb406e0318a6a2eee1dbb0" OR source_status)
    message(FATAL_ERROR "Supply a clean PackingSolver checkout at the release pin")
endif()

# Upstream still configures its unconditional dependencies.
set(PACKINGSOLVER_BUILD_MAIN OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_BUILD_TEST OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_BUILD_PYTHON OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_BUILD_WASM OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_USE_CLP OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_USE_HIGHS OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_USE_KNITRO OFF CACHE BOOL "" FORCE)
set(PACKINGSOLVER_USE_SCIP OFF CACHE BOOL "" FORCE)
add_subdirectory("${PACKINGSOLVER_SOURCE}" upstream EXCLUDE_FROM_ALL)

add_executable(v061_warm_probe v061_warm_probe.cpp)
target_compile_features(v061_warm_probe PRIVATE cxx_std_14)
set_property(TARGET v061_warm_probe PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
target_include_directories(v061_warm_probe PRIVATE "${PACKINGSOLVER_SOURCE}/src")
target_link_libraries(v061_warm_probe PRIVATE PackingSolver::irregular)
