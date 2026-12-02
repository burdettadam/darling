cmake_minimum_required(VERSION 3.13)
project(darling_ownership_persistence NONE)
include(CTest)
foreach(input GUEST_RUNNER GUEST_OWNERSHIP_BINARY GUEST_PERSISTENT_ROOT GUEST_COPY_UP_FILE GUEST_COPY_UP_LINK_DIRECTORY GUEST_REAL_UID GUEST_REAL_GID)
    set(${input} "" CACHE STRING "Required ownership persistence input")
    if("${${input}}" STREQUAL "")
        message(FATAL_ERROR "${input} is required")
    endif()
endforeach()
foreach(path GUEST_OWNERSHIP_BINARY GUEST_PERSISTENT_ROOT GUEST_COPY_UP_FILE GUEST_COPY_UP_LINK_DIRECTORY)
    if(NOT "${${path}}" MATCHES "^/")
        message(FATAL_ERROR "${path} must be an absolute guest path")
    endif()
endforeach()
foreach(id GUEST_REAL_UID GUEST_REAL_GID)
    if(NOT "${${id}}" MATCHES "^[1-9][0-9]*$")
        message(FATAL_ERROR "${id} must be a nonzero decimal identity")
    endif()
endforeach()
foreach(case persistence copy-up copy-up-links)
    set(lower "${GUEST_COPY_UP_FILE}")
    if(case STREQUAL "copy-up-links")
        set(lower "${GUEST_COPY_UP_LINK_DIRECTORY}")
    endif()
    add_test(NAME "guest-files.${case}"
        COMMAND ${GUEST_RUNNER} "${GUEST_OWNERSHIP_BINARY}" verify "${case}"
            "${GUEST_PERSISTENT_ROOT}" "${lower}"
            "${GUEST_REAL_UID}" "${GUEST_REAL_GID}" 0 0)
    set_tests_properties("guest-files.${case}" PROPERTIES
        LABELS "guest;filesystem;persistence"
        RUN_SERIAL TRUE TIMEOUT 90
        PASS_REGULAR_EXPRESSION "OWNERSHIP_PERSISTENCE_RESULT case=${case} phase=verify checks=[1-9][0-9]* failures=0"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endforeach()
