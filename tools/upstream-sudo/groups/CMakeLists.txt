cmake_minimum_required(VERSION 3.13)
project(darling_guest_group_contracts NONE)
include(CTest)

set(GUEST_RUNNER "${CMAKE_CURRENT_LIST_DIR}/../contracts/run-contract.sh;darling" CACHE STRING "Command prefix for guest execution")
set(GUEST_GROUP_PROBE_DIR "" CACHE STRING "Guest directory with normal/setuid/setgid/setid group images")
set(GUEST_REAL_UID "" CACHE STRING "Ordinary guest real UID")
set(GUEST_REAL_GID "" CACHE STRING "Ordinary guest real GID")
set(NATIVE_CREDENTIAL_HELPER "" CACHE STRING "Guest path to the ordinary native credential helper")
set(HOST_UID "" CACHE STRING "Invoking native UID")
set(HOST_GID "" CACHE STRING "Invoking native GID")
set(HOST_GROUPS "" CACHE STRING "Comma-separated native getgroups list, or none for an empty list")

foreach(required GUEST_RUNNER GUEST_GROUP_PROBE_DIR GUEST_REAL_UID GUEST_REAL_GID
        NATIVE_CREDENTIAL_HELPER HOST_UID HOST_GID HOST_GROUPS)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
foreach(id GUEST_REAL_UID GUEST_REAL_GID HOST_UID HOST_GID)
    if(NOT "${${id}}" MATCHES "^[0-9]+$")
        message(FATAL_ERROR "${id} must be a decimal identity")
    endif()
endforeach()
if(GUEST_REAL_UID STREQUAL "0" OR GUEST_REAL_GID STREQUAL "0")
    message(FATAL_ERROR "The group matrix must start with non-root real IDs")
endif()
if(NOT HOST_GROUPS STREQUAL "none" AND NOT HOST_GROUPS MATCHES "^[0-9]+(,[0-9]+)*$")
    message(FATAL_ERROR "HOST_GROUPS must be comma-separated decimal IDs or none")
endif()

function(group_case name euid egid)
    add_test(NAME "guest-groups.${name}"
        COMMAND ${GUEST_RUNNER} "${GUEST_GROUP_PROBE_DIR}/${name}"
            "${GUEST_REAL_UID}" "${euid}" "${GUEST_REAL_GID}" "${egid}"
            "${NATIVE_CREDENTIAL_HELPER}" "${HOST_UID}" "${HOST_GID}" "${HOST_GROUPS}")
    set_tests_properties("guest-groups.${name}" PROPERTIES
        LABELS "guest;groups;privileges"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "GROUP_CONTRACT_RESULT checks=[1-9][0-9]* failures=0"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endfunction()

group_case(normal "${GUEST_REAL_UID}" "${GUEST_REAL_GID}")
group_case(setuid 0 "${GUEST_REAL_GID}")
group_case(setgid "${GUEST_REAL_UID}" 0)
group_case(setid 0 0)
