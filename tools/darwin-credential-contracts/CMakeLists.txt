cmake_minimum_required(VERSION 3.13)
project(darwin_credential_contracts C)
include(CTest)

if(NOT CMAKE_SYSTEM_NAME STREQUAL "Darwin")
    message(FATAL_ERROR "This public-API observation suite requires a disposable macOS host")
endif()

set(PAIR_FIXTURE "" CACHE FILEPATH "Absolute path to the separately installed root-owned 6755 probe")
set(PAIR_REAL_UID "" CACHE STRING "Ordinary invoking user's UID")
set(PAIR_REAL_GID "" CACHE STRING "Ordinary invoking user's primary GID")
if(NOT IS_ABSOLUTE "${PAIR_FIXTURE}" OR
        NOT PAIR_REAL_UID MATCHES "^[1-9][0-9]*$" OR
        NOT PAIR_REAL_GID MATCHES "^[1-9][0-9]*$")
    message(FATAL_ERROR "PAIR_FIXTURE, PAIR_REAL_UID and PAIR_REAL_GID are required; see README.md")
endif()

add_executable(credential-pairs credential-pairs.c)
target_compile_features(credential-pairs PRIVATE c_std_11)
target_compile_definitions(credential-pairs PRIVATE _DARWIN_C_SOURCE)
target_compile_options(credential-pairs PRIVATE -Wall -Wextra -Werror)

if(BUILD_TESTING)
    add_test(NAME darwin_credential_pairs
        COMMAND "${PAIR_FIXTURE}" "${PAIR_REAL_UID}" "${PAIR_REAL_GID}")
    set_tests_properties(darwin_credential_pairs PROPERTIES
        RUN_SERIAL TRUE TIMEOUT 180
        LABELS "darwin;credentials;observation"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endif()
