cmake_minimum_required(VERSION 3.13)
project(darling_guest_saved_ids NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Guest command prefix preserving launcher and guest exit status")
set(GUEST_SAVED_ID_FIXTURE "" CACHE STRING "Absolute guest path to the verified root-owned mode-6755 fixture")
set(GUEST_REAL_UID "" CACHE STRING "Nonzero ordinary guest real UID")
set(GUEST_REAL_GID "" CACHE STRING "Nonzero ordinary guest real GID")
if(GUEST_RUNNER STREQUAL "" OR NOT GUEST_SAVED_ID_FIXTURE MATCHES "^/[^;\r\n]+$")
    message(FATAL_ERROR "An explicit guest runner and absolute saved-ID fixture are required")
endif()
foreach(identity GUEST_REAL_UID GUEST_REAL_GID)
    string(LENGTH "${${identity}}" length)
    if(NOT "${${identity}}" MATCHES "^[1-9][0-9]*$" OR length GREATER 10)
        message(FATAL_ERROR "${identity} must be a nonzero decimal uint32 identity")
    endif()
    if("${${identity}}" GREATER 4294967294 OR "${${identity}}" STREQUAL "61001" OR "${${identity}}" STREQUAL "61002")
        message(FATAL_ERROR "${identity} must exclude the sentinel and reserved challenge identities")
    endif()
endforeach()

add_test(NAME guest-credentials.saved-ids
    COMMAND ${GUEST_RUNNER} "${GUEST_SAVED_ID_FIXTURE}" "${GUEST_REAL_UID}" "${GUEST_REAL_GID}")
set_tests_properties(guest-credentials.saved-ids PROPERTIES
    LABELS "guest;credentials;saved-ids"
    RUN_SERIAL TRUE
    TIMEOUT 100
    ENVIRONMENT "GUEST_TEST_TIMEOUT=95"
    PASS_REGULAR_EXPRESSION "CREDENTIAL_SAVED_IDS_RESULT cases=18 checks=[1-9][0-9]* failures=0 preconditions=verified"
    FAIL_REGULAR_EXPRESSION "FAIL:|SAVED_IDS_SYNTHETIC")
