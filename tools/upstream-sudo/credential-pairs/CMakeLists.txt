cmake_minimum_required(VERSION 3.13)
project(darling_guest_credential_pairs NONE)
include(CTest)

# Reuse the independently recorded native fixture without changing its public
# assertions or adopting its explicitly unreviewed saved-ID observations.
set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving guest and launcher status")
set(GUEST_PAIR_FIXTURE "" CACHE STRING "Guest path to the root-owned mode-6755 fixture")
set(GUEST_REAL_UID "" CACHE STRING "Ordinary guest real UID")
set(GUEST_REAL_GID "" CACHE STRING "Ordinary guest real GID")
if(GUEST_RUNNER STREQUAL "" OR NOT GUEST_PAIR_FIXTURE MATCHES "^/" OR
        NOT GUEST_REAL_UID MATCHES "^[1-9][0-9]*$" OR
        NOT GUEST_REAL_GID MATCHES "^[1-9][0-9]*$")
    message(FATAL_ERROR "Explicit guest runner, fixture and nonzero real IDs are required")
endif()
foreach(identity GUEST_REAL_UID GUEST_REAL_GID)
    if(${identity} STREQUAL "61001" OR ${identity} STREQUAL "61002")
        message(FATAL_ERROR "Guest IDs must not use the fixture's reserved identities")
    endif()
endforeach()

add_test(NAME guest-credentials.pairs
    COMMAND ${GUEST_RUNNER} ${GUEST_PAIR_FIXTURE} ${GUEST_REAL_UID} ${GUEST_REAL_GID})
set_tests_properties(guest-credentials.pairs PROPERTIES
    LABELS "guest;credentials;paired-ids"
    RUN_SERIAL TRUE TIMEOUT 240
    ENVIRONMENT "GUEST_TEST_TIMEOUT=210"
    PASS_REGULAR_EXPRESSION "CREDENTIAL_PAIR_RESULT cases=30 failures=0 saved_id_observations=unreviewed"
    FAIL_REGULAR_EXPRESSION "FAIL:")
