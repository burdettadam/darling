cmake_minimum_required(VERSION 3.13)
project(darling_file_attribute_contract NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving guest and launcher exit status")
set(GUEST_GETATTRLIST_BINARY "" CACHE STRING "Absolute guest path to the signed getattrlist program")
foreach(required GUEST_RUNNER GUEST_GETATTRLIST_BINARY)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
if(NOT "${GUEST_GETATTRLIST_BINARY}" MATCHES "^/")
    message(FATAL_ERROR "GUEST_GETATTRLIST_BINARY must be an absolute guest path")
endif()

if(BUILD_TESTING)
    add_test(NAME guest-attributes.basic-metadata
        COMMAND ${GUEST_RUNNER} "${GUEST_GETATTRLIST_BINARY}")
    set_tests_properties(guest-attributes.basic-metadata PROPERTIES
        LABELS "guest;filesystem;diagnostic"
        RUN_SERIAL TRUE
        ENVIRONMENT "GUEST_TEST_TIMEOUT=30"
        TIMEOUT 45
        PASS_REGULAR_EXPRESSION "PASS: getattrlist basic metadata"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endif()
