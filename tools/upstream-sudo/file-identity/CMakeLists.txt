cmake_minimum_required(VERSION 3.13)
project(darling_file_identity_contract NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving guest and launcher exit status")
set(GUEST_FILE_IDENTITY_BINARY "" CACHE STRING "Absolute guest path to the signed file-identity program")
set(GUEST_WORK_ROOT "/tmp" CACHE STRING "Absolute guest directory writable by the ordinary test user")
foreach(required GUEST_RUNNER GUEST_FILE_IDENTITY_BINARY GUEST_WORK_ROOT)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
foreach(path GUEST_FILE_IDENTITY_BINARY GUEST_WORK_ROOT)
    if(NOT "${${path}}" MATCHES "^/")
        message(FATAL_ERROR "${path} must be an absolute guest path")
    endif()
endforeach()
if(BUILD_TESTING)
    add_test(NAME guest-files.object-lifecycle
        COMMAND ${GUEST_RUNNER} "${GUEST_FILE_IDENTITY_BINARY}" "${GUEST_WORK_ROOT}")
    set_tests_properties(guest-files.object-lifecycle PROPERTIES
        LABELS "guest;filesystem;diagnostic"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "FILE_IDENTITY_RESULT checks=[1-9][0-9]* failures=0"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endif()
