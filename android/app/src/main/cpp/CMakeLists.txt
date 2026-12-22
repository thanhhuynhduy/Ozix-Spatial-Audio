cmake_minimum_required(VERSION 3.16)
project(ozix_android LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(oboe REQUIRED CONFIG)

set(OZIX_DSP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../../../../native/ozix-dsp")
add_subdirectory("${OZIX_DSP_DIR}" "${CMAKE_BINARY_DIR}/ozix-dsp")

add_library(ozix_jni SHARED
    oboe_engine.cpp
    jni_bridge.cpp
)

target_include_directories(ozix_jni PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${OZIX_DSP_DIR}/include
)

target_link_libraries(ozix_jni PRIVATE
    ozix_dsp
    oboe::oboe
    android
    log
)
