# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.17)
project(DarlingLoaderChecks LANGUAGES C)
enable_testing()

get_filename_component(src "${CMAKE_CURRENT_SOURCE_DIR}/../../../src" ABSOLUTE)
set(loader "${src}/startup/mldr")
set(server "${src}/external/darlingserver")
if(NOT EXISTS "${server}/include/darlingserver/exec-transition.h")
    message(FATAL_ERROR "Run git submodule update --init src/external/darlingserver")
endif()

# Reuse only the translation units with identical flags. The mapping
# fixture includes loader.c with its own definitions and signing stub.
add_compile_options(-UNDEBUG)
configure_file("${src}/include/darling-config.h.in" darling-config.h)
include_directories("${loader}" "${server}/include" "${CMAKE_CURRENT_BINARY_DIR}")
set(single_tests exec_policy image_protection initial_image exec_target interpreter_path)
foreach(unit IN ITEMS ${single_tests} dylinker_path tsd_rewrite)
    add_library(host_${unit} OBJECT "${loader}/${unit}.c")
endforeach()

# Both of these fixtures include the actual mldr.c. Generate the RPC
# declarations from the pinned server without building the service.
set(rpc "${CMAKE_CURRENT_BINARY_DIR}/rpc")
set(generator "${server}/scripts/generate-rpc-wrappers.py")
add_custom_command(
    OUTPUT "${rpc}/include/darlingserver/rpc.h"
    BYPRODUCTS "${rpc}/internal-include/darlingserver/rpc.internal.h" "${rpc}/src/rpc.c"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${rpc}/include/darlingserver"
        "${rpc}/internal-include/darlingserver" "${rpc}/src"
    COMMAND "${generator}" "${rpc}/include/darlingserver/rpc.h"
        "${rpc}/internal-include/darlingserver/rpc.internal.h" "${rpc}/src/rpc.c"
        "\"../include/darlingserver/rpc.h\""
    DEPENDS "${generator}" VERBATIM)
add_custom_target(host_rpc DEPENDS "${rpc}/include/darlingserver/rpc.h")
set(main_tests layout_retry special_env)

function(loader_check topic suffix)
    set(name mldr_${topic}${suffix})
    add_executable(${name}_test "../${topic}.c")
    target_link_libraries(${name}_test PRIVATE ${ARGN})
    if(suffix STREQUAL "_rust")
        mldr_enable_rust_macho(${name}_test)
    endif()
    if(topic STREQUAL "segment_mapping" AND CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
        # Subpage fixtures on large-page ARM hosts use synthetic 4 KiB
        # Intel images. No CPU backend is needed to check their mappings.
        target_compile_definitions(${name}_test PRIVATE DARLING_EMU_GUEST_X86_64=1)
    endif()
    if(topic IN_LIST main_tests)
        add_dependencies(${name}_test host_rpc)
        target_include_directories(${name}_test SYSTEM PRIVATE "${rpc}/include")
        target_compile_definitions(${name}_test PRIVATE _GNU_SOURCE)
        target_compile_options(${name}_test PRIVATE -ffunction-sections -fdata-sections
            -idirafter "${server}/duct-tape/xnu/osfmk")
        target_link_options(${name}_test PRIVATE -Wl,--gc-sections)
    endif()
    add_test(NAME ${name} COMMAND ${name}_test)
    set_tests_properties(${name} PROPERTIES TIMEOUT 15)
endfunction()

foreach(topic IN LISTS single_tests)
    loader_check(${topic} "" host_${topic})
endforeach()

function(reader_checks suffix)
    set(fat host_fat_slice${suffix})
    add_library(${fat} OBJECT "${loader}/fat_slice.c")
    if(suffix STREQUAL "_rust")
        mldr_enable_rust_macho(${fat})
    endif()
    loader_check(fat_slice "${suffix}" ${fat})
    loader_check(dylinker_path "${suffix}" ${fat} host_dylinker_path)
    loader_check(segment_mapping "${suffix}" ${fat} host_dylinker_path host_exec_policy host_tsd_rewrite)
    loader_check(layout_retry "${suffix}" ${fat})
    loader_check(special_env "${suffix}" ${fat} host_dylinker_path host_initial_image)
endfunction()

reader_checks("")
option(DARLING_MLDR_RUST_MACHO "Also run the experimental Rust reader on the same fixtures" OFF)
if(DARLING_MLDR_RUST_MACHO)
    include("${loader}/rust_macho.cmake")
    reader_checks(_rust)
endif()
