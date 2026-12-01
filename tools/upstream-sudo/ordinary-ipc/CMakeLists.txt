cmake_minimum_required(VERSION 3.13)
project(darling_ordinary_mach_ipc NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving guest and launcher exit status")
set(GUEST_IPC_DIR "" CACHE STRING "Absolute guest directory containing signed IPC fixtures")
foreach(required GUEST_RUNNER GUEST_IPC_DIR)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
if(NOT "${GUEST_IPC_DIR}" MATCHES "^/")
    message(FATAL_ERROR "GUEST_IPC_DIR must be an absolute guest path")
endif()

function(ipc_case name binary marker)
    add_test(NAME "guest-ipc.${name}"
        COMMAND ${GUEST_RUNNER} "${GUEST_IPC_DIR}/${binary}" ${ARGN})
    set_tests_properties("guest-ipc.${name}" PROPERTIES
        LABELS "guest;ipc;diagnostic"
        RUN_SERIAL TRUE
        ENVIRONMENT "GUEST_TEST_TIMEOUT=30"
        TIMEOUT 45
        PASS_REGULAR_EXPRESSION "${marker}"
        FAIL_REGULAR_EXPRESSION "FAIL")
endfunction()

if(BUILD_TESTING)
    ipc_case(payload-trailers-timeouts mach-ipc-contract
        "PASS: Mach IPC payload, trailers and timeouts" payload)
    ipc_case(cross-process mach-ipc-contract
        "PASS: Mach IPC cross-process payload and trailers" fork)
    ipc_case(port-sets mach-portsets "PASS")
    ipc_case(out-of-line mach-ool-descriptors "PASS: mach out-of-line descriptors")
endif()
