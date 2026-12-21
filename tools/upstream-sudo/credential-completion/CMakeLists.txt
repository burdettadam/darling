cmake_minimum_required(VERSION 3.13)
project(darling_credential_completion NONE)
include(CTest)

set(GUEST_RUNNER "${CMAKE_CURRENT_LIST_DIR}/../contracts/run-contract.sh;darling" CACHE STRING "Guest command prefix")
set(GUEST_CREDENTIAL_DIR "" CACHE STRING "Directory with ordinary, privileged and invalid images")
set(GUEST_REAL_UID "" CACHE STRING "Ordinary real UID")
set(GUEST_REAL_GID "" CACHE STRING "Ordinary real GID")
foreach(required GUEST_RUNNER GUEST_CREDENTIAL_DIR GUEST_REAL_UID GUEST_REAL_GID)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required")
    endif()
endforeach()
foreach(id GUEST_REAL_UID GUEST_REAL_GID)
    if(NOT "${${id}}" MATCHES "^[1-9][0-9]*$")
        message(FATAL_ERROR "${id} must be a nonzero decimal identity")
    endif()
endforeach()
foreach(case concurrent fork-activation exec-transitions)
    add_test(NAME "guest-credentials.${case}"
        COMMAND ${GUEST_RUNNER} "${GUEST_CREDENTIAL_DIR}/privileged" "${case}"
            "${GUEST_REAL_UID}" "${GUEST_REAL_GID}"
            "${GUEST_CREDENTIAL_DIR}/ordinary" "${GUEST_CREDENTIAL_DIR}/privileged"
            "${GUEST_CREDENTIAL_DIR}/invalid")
    set_tests_properties("guest-credentials.${case}" PROPERTIES
        LABELS "guest;credentials;privileges"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "CREDENTIAL_COMPLETION_RESULT case=${case} checks=[1-9][0-9]* failures=0"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endforeach()
