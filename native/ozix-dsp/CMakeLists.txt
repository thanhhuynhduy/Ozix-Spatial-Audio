cmake_minimum_required(VERSION 3.16)
project(ozix_dsp LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

option(OZIX_DSP_BUILD_TESTS "Build ozix-dsp standalone unit tests" ON)
option(OZIX_DSP_ENABLE_NEON "Enable ARM64 NEON SIMD fast paths when available" ON)

set(OZIX_LIMITER_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../teknik/source"
    CACHE PATH "Path to teknik/source containing ozix_limiter.c and ozix_music_limiter.c")

add_library(ozix_dsp STATIC
    src/config.cpp
    src/biquad.cpp
    src/fft_convolver.cpp
    src/classic_limiter_shim.c
    src/music_limiter_shim.c
    src/limiter.cpp
    src/engine.cpp
    src/wav_loader.cpp
)

target_include_directories(ozix_dsp
    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/include
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/src
        ${OZIX_LIMITER_SOURCE_DIR}
)

if(CMAKE_SYSTEM_PROCESSOR MATCHES "aarch64|arm64" AND OZIX_DSP_ENABLE_NEON)
    target_compile_definitions(ozix_dsp PUBLIC OZIX_DSP_USE_NEON=1)
endif()

if(UNIX AND NOT APPLE)
    target_link_libraries(ozix_dsp PUBLIC m)
endif()

if(OZIX_DSP_BUILD_TESTS)
    enable_testing()
    add_executable(ozix_dsp_tests tests/test_dsp.cpp)
    target_link_libraries(ozix_dsp_tests PRIVATE ozix_dsp)
    target_compile_definitions(ozix_dsp_tests PRIVATE
        OZIX_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
    )
    add_test(NAME ozix_dsp_tests COMMAND ozix_dsp_tests)
endif()
