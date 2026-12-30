# SPDX-License-Identifier: GPL-3.0-or-later
# Native-only adapter for the actual production Server and its host fixture.
# No replacement Server, Process, Thread, duct-tape or generated RPC definitions.
cmake_minimum_required(VERSION 3.20)
project(darling_server_startup_native C CXX ASM)
include(CTest)
option(DARLING_INITIAL_MACHO_FIXTURE "Build the selected first-launch Mach-O fixture" OFF)
option(DARLING_INITIAL_MACHO_PAIRED_MEMORY "Use independently held read/write owners in the Mach-O fixture" OFF)
option(DARLING_INITIAL_MACHO_NATIVE_SESSION "Use the native session worker for the Mach-O fixture" OFF)
if(DARLING_INITIAL_MACHO_NATIVE_SESSION AND NOT DARLING_INITIAL_MACHO_PAIRED_MEMORY)
    message(FATAL_ERROR "Native session fixture requires paired memory")
endif()
if(DARLING_INITIAL_MACHO_PAIRED_MEMORY AND NOT DARLING_INITIAL_MACHO_FIXTURE)
    message(FATAL_ERROR "Paired fixture memory requires the initial Mach-O fixture")
endif()

if(NOT DEFINED DARLING_CHECKOUT OR NOT IS_ABSOLUTE "${DARLING_CHECKOUT}")
    message(FATAL_ERROR "DARLING_CHECKOUT must be the absolute pinned root checkout")
endif()
if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux" OR
   NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86[-_]64|amd64|AMD64)$" OR
   NOT CMAKE_C_COMPILER_ID STREQUAL "Clang" OR
   NOT CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
    message(FATAL_ERROR "This qualification adapter requires native x86-64 Linux Clang")
endif()
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_SKIP_RPATH TRUE)
set(CMAKE_BUILD_TYPE Release CACHE STRING "Native fixture configuration" FORCE)
set(CMAKE_INSTALL_PREFIX /usr CACHE PATH "Production compiled install prefix" FORCE)
set(CMAKE_INSTALL_LIBDIR lib)
set(DARLING TRUE)
set(DARLING_BUILD_MACHO OFF)
set(DARLING_CROSS_BUILD OFF)
set(APPLE_ARCH_PRIMARY x86_64)
set(APPLE_TARGET_TRIPLET_PRIMARY x86_64-apple-darwin20)
set(CMAKE_MODULE_PATH "${DARLING_CHECKOUT}/cmake")
include(mig)
include(compiler_include)
enable_testing()

# Match the normal root build's native C compatibility and assertion policy.
foreach(language C CXX ASM)
    string(REPLACE "-DNDEBUG" "" CMAKE_${language}_FLAGS_RELEASE "${CMAKE_${language}_FLAGS_RELEASE}")
endforeach()
add_compile_options(-Wno-expansion-to-defined -Wno-elaborated-enum-base -Wno-undef-prefix)
if(CMAKE_C_COMPILER_VERSION VERSION_GREATER_EQUAL 16)
    add_compile_options(-Wno-error=implicit-function-declaration -Wno-error=implicit-int
        -Wno-error=int-conversion -Wno-error=incompatible-function-pointer-types)
endif()
if(CMAKE_C_COMPILER_VERSION VERSION_GREATER_EQUAL 22)
    add_compile_options(-Wno-error=incompatible-pointer-types)
endif()
add_compile_definitions(DARLING)
GetCompilerInclude(COMPILER_INC_PATH)
include_directories(SYSTEM "${COMPILER_INC_PATH}")
execute_process(COMMAND git rev-parse --abbrev-ref HEAD WORKING_DIRECTORY "${DARLING_CHECKOUT}"
    OUTPUT_VARIABLE GIT_BRANCH OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
execute_process(COMMAND git rev-parse --short HEAD WORKING_DIRECTORY "${DARLING_CHECKOUT}"
    OUTPUT_VARIABLE GIT_COMMIT_HASH OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
configure_file("${DARLING_CHECKOUT}/src/include/darling-config.h.in" src/include/darling-config.h)
include_directories("${DARLING_CHECKOUT}/src/include" "${CMAKE_BINARY_DIR}/src/include")

file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/src/startup")
add_executable(rtsig "${DARLING_CHECKOUT}/src/startup/rtsig.c")
add_custom_command(OUTPUT "${CMAKE_BINARY_DIR}/src/startup/rtsig.h"
    COMMAND rtsig "${CMAKE_BINARY_DIR}/src/startup/rtsig.h" DEPENDS rtsig VERBATIM)
add_custom_target(rtsig_h DEPENDS "${CMAKE_BINARY_DIR}/src/startup/rtsig.h")

add_subdirectory("${DARLING_CHECKOUT}/src/libsimple" src/libsimple-linux EXCLUDE_FROM_ALL)
set(server_source "${DARLING_CHECKOUT}/src/external/darlingserver")
set(server_binary "${CMAKE_BINARY_DIR}/src/external/darlingserver")
add_subdirectory("${server_source}" "${server_binary}" EXCLUDE_FROM_ALL)

# Bootstrap's basic headers must not pollute the server's native TUs. Match
# src/CMakeLists.txt's ordering in the complete Darling build.
include_directories("${DARLING_CHECKOUT}/basic-headers")
add_subdirectory("${DARLING_CHECKOUT}/src/external/bootstrap_cmds" src/external/bootstrap_cmds EXCLUDE_FROM_ALL)

get_target_property(production_sources darlingserver SOURCES)
list(LENGTH production_sources production_source_count)
set(fixture_sources)
set(excluded_main 0)
foreach(source IN LISTS production_sources)
    if(source STREQUAL "src/darlingserver.cpp")
        math(EXPR excluded_main "${excluded_main} + 1")
    else()
        get_filename_component(source "${source}" ABSOLUTE BASE_DIR "${server_source}")
        list(APPEND fixture_sources "${source}")
    endif()
endforeach()
if(NOT excluded_main EQUAL 1)
    message(FATAL_ERROR "Production main source was not uniquely identified")
endif()
include("${CMAKE_CURRENT_SOURCE_DIR}/NativeTarget.cmake")
share_native_sources(darlingserver src/darlingserver.cpp ${fixture_sources})
add_dependencies(server_common generate_dserver_rpc_wrappers rtsig_h)
add_executable(server-startup-test $<TARGET_OBJECTS:server_common>
    "${server_source}/tests/host/server_startup_test.cpp")
inherit_native_target(server-startup-test darlingserver)
add_dependencies(server-startup-test generate_dserver_rpc_wrappers rtsig_h)

add_library(server_startup_native_rpc STATIC "${server_binary}/src/rpc.c")
set_source_files_properties("${server_binary}/src/rpc.c" PROPERTIES GENERATED TRUE)
set_target_properties(server_startup_native_rpc PROPERTIES INCLUDE_DIRECTORIES
    "${server_source}/include;${server_binary}/include;${server_binary}/internal-include")
target_compile_options(server_startup_native_rpc PRIVATE
    -include "${server_source}/tests/host/server_startup_rpc_hooks.h")
add_dependencies(server_startup_native_rpc generate_dserver_rpc_wrappers)
target_link_libraries(server-startup-test PRIVATE server_startup_native_rpc)

# Compile the dormant guest-side adapter unchanged as native C and exercise it
# against the same generated transport and actual Server. Only the fixture's
# entry point receives these additional includes; shared Server translation
# units must retain identical production compiler settings.
set(emulation_source "${DARLING_CHECKOUT}/src/external/xnu/darling/src/libsystem_kernel/emulation")
set(adapter_include "${CMAKE_BINARY_DIR}/readonly-adapter-include")
file(MAKE_DIRECTORY "${adapter_include}/darling")
file(CREATE_LINK "${emulation_source}/include" "${adapter_include}/darling/emulation" SYMBOLIC)
add_library(server_startup_readonly_adapter STATIC
    "${emulation_source}/src/xnu_syscall/bsd/helper/misc/readonly_descriptor.c"
    "${emulation_source}/src/common/user_memory.c")
set_target_properties(server_startup_readonly_adapter PROPERTIES
    C_STANDARD 11 C_EXTENSIONS ON
    INCLUDE_DIRECTORIES "${adapter_include}")
target_include_directories(server_startup_readonly_adapter SYSTEM PRIVATE
    "${server_source}/include" "${server_binary}/include")
add_dependencies(server_startup_readonly_adapter generate_dserver_rpc_wrappers)
target_link_libraries(server_startup_readonly_adapter PRIVATE server_startup_native_rpc)
set_property(SOURCE "${server_source}/tests/host/server_startup_test.cpp"
    APPEND PROPERTY INCLUDE_DIRECTORIES "${adapter_include}")
target_link_libraries(server-startup-test PRIVATE server_startup_readonly_adapter)

set(initial_fixture_json "")
if(DARLING_INITIAL_MACHO_FIXTURE)
    set(initial_entry "${DARLING_CHECKOUT}/tools/upstream-sudo/initial-macho/initial_macho_test.cpp")
    set(mldr_source "${DARLING_CHECKOUT}/src/startup/mldr")
    add_executable(initial-macho-test $<TARGET_OBJECTS:server_common> "${initial_entry}")
    inherit_native_target(initial-macho-test darlingserver)
    if(DARLING_INITIAL_MACHO_PAIRED_MEMORY)
        target_compile_definitions(initial-macho-test PRIVATE DARLING_INITIAL_MACHO_PAIRED_MEMORY=1)
    endif()
    if(DARLING_INITIAL_MACHO_NATIVE_SESSION)
        target_compile_definitions(initial-macho-test PRIVATE DARLING_INITIAL_MACHO_NATIVE_SESSION=1)
    endif()
    add_dependencies(initial-macho-test generate_dserver_rpc_wrappers rtsig_h)
    # Share the loader's sealed snapshot and descriptor checks without linking
    # a native RPC client. The real loader provides guest RPC.
    add_library(initial_macho_source STATIC "${mldr_source}/initial_image.c"
        "${mldr_source}/image_protection.c")
    set_target_properties(initial_macho_source PROPERTIES C_STANDARD 11 C_EXTENSIONS ON)
    add_executable(supervisor-initial-image-test
        "${DARLING_CHECKOUT}/tests/mldr/supervisor_initial_image.cpp"
        "${server_source}/src/utility.cpp")
    target_include_directories(supervisor-initial-image-test PRIVATE
        "${server_source}/internal-include" "${server_source}/include")
    target_compile_features(supervisor-initial-image-test PRIVATE cxx_std_17)
    target_compile_options(supervisor-initial-image-test PRIVATE -UNDEBUG)
    if(NOT OPENSSL_INCLUDE_DIR STREQUAL "/usr/include")
        target_include_directories(supervisor-initial-image-test PRIVATE "${OPENSSL_INCLUDE_DIR}")
    endif()
    target_link_libraries(supervisor-initial-image-test PRIVATE initial_macho_source "${OPENSSL_CRYPTO_LIBRARY}")
    add_executable(native-memory-session-test
        "${DARLING_CHECKOUT}/tools/upstream-sudo/native-memory-session/test.cpp"
        "${server_source}/src/retained-image-memory.cpp")
    # The pthread task container is confined to this native fixture.
    target_sources(native-memory-session-test PRIVATE "${server_source}/duct-tape/src/task-credentials.c")
    target_include_directories(native-memory-session-test BEFORE PRIVATE
        "${server_source}/tests/host/credentials-stubs" "${server_source}/tests/host"
        "${DARLING_CHECKOUT}/src/startup")
    target_include_directories(native-memory-session-test SYSTEM PRIVATE "${server_source}/duct-tape/include")
    if(TARGET darling-exec-supervisor)
        target_compile_definitions(native-memory-session-test PRIVATE DSERVER_TEST_SUPERVISOR_EVENT=1)
        target_include_directories(native-memory-session-test PRIVATE ${DSERVER_SYSTEMD_INCLUDE_DIR})
        target_link_libraries(native-memory-session-test PRIVATE ${DSERVER_SYSTEMD_LIBRARY})
    endif()
    target_compile_options(native-memory-session-test PRIVATE -Wall -Wextra -Werror -UNDEBUG -pthread)
    target_link_options(native-memory-session-test PRIVATE -pthread -Wl,--wrap=sendmsg,--wrap=ptrace)
    if(NOT OPENSSL_INCLUDE_DIR STREQUAL "/usr/include")
        target_include_directories(native-memory-session-test PRIVATE "${OPENSSL_INCLUDE_DIR}")
    endif()
    target_link_libraries(native-memory-session-test PRIVATE dserver_external_supervisor
        initial_macho_source "${OPENSSL_CRYPTO_LIBRARY}")
    if(BUILD_TESTING)
        # This protocol target retains but never executes the selected bytes.
        set(native_control_source "${DARLING_CHECKOUT}/tools/upstream-sudo/native-memory-session/test.cpp")
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${native_control_source}")
        file(SHA256 "${native_control_source}" native_control_sha256)
        foreach(case standards repair repair-wrong-null repair-missing repair-wrong-binding repair-cancel)
            add_test(NAME native_supervisor_memory_${case}
                COMMAND native-memory-session-test "${native_control_source}" "${native_control_sha256}" "${case}")
            set_tests_properties(native_supervisor_memory_${case} PROPERTIES
                RESOURCE_LOCK darling_native_endpoint
                LABELS "native-supervisor;exec-native" SKIP_RETURN_CODE 77 TIMEOUT 60)
        endforeach()
    endif()
    if(DARLING_INITIAL_MACHO_NATIVE_SESSION)
        set_target_properties(dserver_external_supervisor initial_macho_source PROPERTIES POSITION_INDEPENDENT_CODE ON)
        add_library(native-memory-guest-worker SHARED
            "${DARLING_CHECKOUT}/tools/upstream-sudo/native-memory-session/guest-worker.cpp")
        target_include_directories(native-memory-guest-worker PRIVATE "${DARLING_CHECKOUT}/src/startup")
        target_compile_options(native-memory-guest-worker PRIVATE -Wall -Wextra -Werror -UNDEBUG -pthread)
        target_link_options(native-memory-guest-worker PRIVATE -pthread -Wl,--wrap=sendmsg)
        if(NOT OPENSSL_INCLUDE_DIR STREQUAL "/usr/include")
            target_include_directories(native-memory-guest-worker PRIVATE "${OPENSSL_INCLUDE_DIR}")
        endif()
        target_link_libraries(native-memory-guest-worker PRIVATE dserver_external_supervisor
            initial_macho_source "${OPENSSL_CRYPTO_LIBRARY}")
    endif()
    # Observe only this test executable's completed native deallocations. The
    # production executable and shared Server translation units are unchanged.
    add_library(initial_macho_native_observer STATIC
        "${DARLING_CHECKOUT}/tools/upstream-sudo/initial-macho/native-deallocation-observer.cpp")
    set_target_properties(initial_macho_native_observer PROPERTIES
        CXX_STANDARD 17 CXX_STANDARD_REQUIRED ON CXX_EXTENSIONS OFF
        INCLUDE_DIRECTORIES "")
    # One-shot submission/RPC observation is another fixture-only object.
    # Shared Process/Thread/Call/Message sources keep their exact production
    # settings; the builder verifies the actual linked routes separately.
    add_library(initial_macho_submission_observer STATIC
        "${DARLING_CHECKOUT}/tools/upstream-sudo/initial-macho/native-submission-observer.cpp")
    inherit_native_target(initial_macho_submission_observer darlingserver)
    target_include_directories(initial_macho_submission_observer PRIVATE
        "${server_source}/tests/host" "${server_source}/duct-tape/internal-include")
    add_dependencies(initial_macho_submission_observer generate_dserver_rpc_wrappers rtsig_h)
    set_property(SOURCE "${initial_entry}" APPEND PROPERTY INCLUDE_DIRECTORIES
        "${mldr_source}" "${server_source}/tests/host"
        "${server_source}/duct-tape/internal-include")
    target_link_libraries(initial-macho-test PRIVATE initial_macho_source initial_macho_native_observer
        initial_macho_submission_observer)
    target_link_options(initial-macho-test PRIVATE "-Wl,--wrap=free"
        "-Wl,--wrap=_ZN13DarlingServer6Thread14submitBlockingENS_19BlockingWorkOptionsESt8functionIFvRKNS_20BlockingCancellationEEE"
        "-Wl,--wrap=_ZN13DarlingServer4Call15callFromMessageEONS_7MessageE"
        "-Wl,--wrap=sendmmsg"
        "-Wl,--wrap=_ZN13DarlingServer6Thread13pushCallReplyESt10shared_ptrINS_4CallEEONS_7MessageE")
    set(initial_fixture_json ",\"initial_fixture\":\"$<TARGET_FILE:initial-macho-test>\"")
endif()

add_server_startup_binaries()
file(GENERATE OUTPUT "${CMAKE_BINARY_DIR}/server-startup-targets.json" CONTENT
    "{\"production\":\"$<TARGET_FILE:darlingserver>\",\"fixture\":\"$<TARGET_FILE:server-startup-test>\",\"production_source_count\":${production_source_count}${initial_fixture_json}}\n")

# The fresh standalone build still links and verifies its own binaries.
if (BURDETTIE_CI_CORE_CACHE)
    if (NOT EXISTS "${BURDETTIE_CI_CORE_CACHE}" OR NOT EXISTS "/usr/bin/ccache")
        message(FATAL_ERROR "Private compiler cache missing")
    endif()
    foreach(ci_target IN ITEMS darlingserver server_common darlingserver_duct_tape)
        set_target_properties("${ci_target}" PROPERTIES
            C_COMPILER_LAUNCHER "${CMAKE_COMMAND};-E;env;CCACHE_CONFIGPATH=${BURDETTIE_CI_CORE_CACHE};/usr/bin/ccache"
            CXX_COMPILER_LAUNCHER "${CMAKE_COMMAND};-E;env;CCACHE_CONFIGPATH=${BURDETTIE_CI_CORE_CACHE};/usr/bin/ccache")
    endforeach()
endif()
