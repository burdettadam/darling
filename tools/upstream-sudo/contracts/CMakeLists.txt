cmake_minimum_required(VERSION 3.13)
project(darling_guest_privilege_contracts NONE)
include(CTest)

# Sources are cross-compiled and staged before configuring this test-only project.
# The explicit runner and fixture paths make the same matrix usable in fork CI
# and an existing developer installation without changing either installation.
set(GUEST_RUNNER "${CMAKE_CURRENT_LIST_DIR}/run-contract.sh;darling" CACHE STRING "Command prefix for guest execution")
set(GUEST_PROBE_DIR "" CACHE STRING "Guest directory containing normal, setuid, setgid and setid probes")
set(GUEST_PRIVATE_FILE "" CACHE STRING "Guest-owned root:root regular file with mode 0400")
set(HOST_PRIVATE_FILE "" CACHE STRING "Guest path to a separate native host-root file with mode 0400")
set(NATIVE_CREDENTIAL_HELPER "" CACHE STRING "Guest path to the non-set-ID native Linux helper")
set(GUEST_REAL_UID "" CACHE STRING "Ordinary guest real UID")
set(GUEST_REAL_GID "" CACHE STRING "Ordinary guest real GID")
set(HOST_UID "" CACHE STRING "Invoking native Linux UID")
set(HOST_GID "" CACHE STRING "Invoking native Linux GID")

foreach(required GUEST_RUNNER GUEST_PROBE_DIR GUEST_PRIVATE_FILE HOST_PRIVATE_FILE
        NATIVE_CREDENTIAL_HELPER GUEST_REAL_UID GUEST_REAL_GID HOST_UID HOST_GID)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md for fixture setup")
    endif()
endforeach()
foreach(id GUEST_REAL_UID GUEST_REAL_GID HOST_UID HOST_GID)
    if(NOT "${${id}}" MATCHES "^[0-9]+$")
        message(FATAL_ERROR "${id} must be a decimal identity")
    endif()
endforeach()
if(GUEST_REAL_UID STREQUAL "0" OR GUEST_REAL_GID STREQUAL "0")
    message(FATAL_ERROR "The set-ID matrix must begin with non-root real IDs")
endif()

function(privilege_case name euid egid tainted)
    add_test(NAME "guest-privileges.${name}"
        COMMAND ${GUEST_RUNNER} "${GUEST_PROBE_DIR}/${name}"
            "${GUEST_REAL_UID}" "${euid}" "${GUEST_REAL_GID}" "${egid}" "${tainted}"
            "${GUEST_PRIVATE_FILE}" "${HOST_PRIVATE_FILE}"
            "${NATIVE_CREDENTIAL_HELPER}" "${HOST_UID}" "${HOST_GID}")
    set_tests_properties("guest-privileges.${name}" PROPERTIES
        LABELS "guest;privileges;diagnostic"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "PRIVILEGE_CONTRACT_RESULT checks=[1-9][0-9]* failures=0"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endfunction()

privilege_case(normal "${GUEST_REAL_UID}" "${GUEST_REAL_GID}" 0)
privilege_case(setuid 0 "${GUEST_REAL_GID}" 1)
privilege_case(setgid "${GUEST_REAL_UID}" 0 1)
privilege_case(setid 0 0 1)
