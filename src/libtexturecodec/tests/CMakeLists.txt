# SPDX-License-Identifier: GPL-3.0-or-later
project(texturecodec-tests C CXX)
set(DTC_DIR ${CMAKE_CURRENT_SOURCE_DIR}/..)
include(../sources.cmake)
find_package(Threads REQUIRED)
add_library(dtc_host STATIC ${codec_sources})
target_include_directories(dtc_host PUBLIC ${DTC_DIR}/include PRIVATE ${arm_dir})
target_compile_features(dtc_host PRIVATE cxx_std_14)
target_compile_options(dtc_host PRIVATE -ffp-contract=off)
target_link_libraries(dtc_host PUBLIC Threads::Threads)

foreach(name astc_decode astc_file astc_image fuzz vectors)
	add_executable(test_${name} ${CMAKE_CURRENT_SOURCE_DIR}/test_${name}.c)
	target_include_directories(test_${name} PRIVATE ${DTC_DIR}/src ${CMAKE_CURRENT_SOURCE_DIR})
	target_compile_options(test_${name} PRIVATE -std=c99 -Wall -Wextra -Wpedantic -Wconversion -Wno-sign-conversion)
	target_link_libraries(test_${name} PRIVATE dtc_host)
	# test_vectors finds its files relative to the library directory
	add_test(NAME texturecodec_${name} COMMAND test_${name} WORKING_DIRECTORY ${DTC_DIR})
endforeach()
