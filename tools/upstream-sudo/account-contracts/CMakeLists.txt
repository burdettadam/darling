cmake_minimum_required(VERSION 3.13)
project(darling_ordinary_accounts NONE)
include(CTest)
foreach(input GUEST_RUNNER ACCOUNT_GUEST_BINARY ACCOUNT_CALLER_UID ACCOUNT_CALLER_GID
        ACCOUNT_FIXTURE_USER ACCOUNT_FIXTURE_UID ACCOUNT_FIXTURE_GID ACCOUNT_UNKNOWN_UID PAM_SERVICE)
    set(${input} "" CACHE STRING "Required ordinary account contract input")
    if("${${input}}" STREQUAL "")
        message(FATAL_ERROR "${input} is required; see README.md")
    endif()
endforeach()
if(NOT ACCOUNT_GUEST_BINARY MATCHES "^/")
    message(FATAL_ERROR "ACCOUNT_GUEST_BINARY must be an absolute guest path")
endif()
if(NOT ACCOUNT_FIXTURE_USER MATCHES "^darling-sudo-test-[a-z0-9-]+$")
    message(FATAL_ERROR "ACCOUNT_FIXTURE_USER must name the staged disposable account")
endif()
if(NOT PAM_SERVICE MATCHES "^[a-z0-9-]+$")
    message(FATAL_ERROR "PAM_SERVICE must be the explicit installed service name")
endif()
foreach(id ACCOUNT_CALLER_UID ACCOUNT_CALLER_GID ACCOUNT_FIXTURE_UID ACCOUNT_FIXTURE_GID ACCOUNT_UNKNOWN_UID)
    if(NOT "${${id}}" MATCHES "^[1-9][0-9]*$")
        message(FATAL_ERROR "${id} must be a nonzero decimal identity")
    endif()
endforeach()
if(BUILD_TESTING)
    foreach(case lookup groups opendirectory pam-same-user pam-denied-shell pam-unknown
            reentrant-concurrent reentrant-buffers)
        add_test(NAME "guest-accounts.${case}" COMMAND ${GUEST_RUNNER} "${ACCOUNT_GUEST_BINARY}"
            "${case}" "${PAM_SERVICE}" "${ACCOUNT_FIXTURE_USER}" "${ACCOUNT_FIXTURE_UID}"
            "${ACCOUNT_FIXTURE_GID}" "${ACCOUNT_UNKNOWN_UID}" "${ACCOUNT_CALLER_UID}" "${ACCOUNT_CALLER_GID}")
        set_tests_properties("guest-accounts.${case}" PROPERTIES
            RUN_SERIAL TRUE TIMEOUT 90 LABELS "guest;accounts;directory;pam"
            ENVIRONMENT "GUEST_TEST_TIMEOUT=60"
            PASS_REGULAR_EXPRESSION "ACCOUNT_CONTRACT_RESULT case=${case} checks=[1-9][0-9]* failures=0"
            FAIL_REGULAR_EXPRESSION "FAIL:")
    endforeach()
endif()
