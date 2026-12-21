cmake_minimum_required(VERSION 3.13)
project(darling_sudo_command_contracts NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving launcher and guest status")
set(SUDO_GUEST_BINARY "" CACHE STRING "Absolute guest path to unchanged upstream sudo")
set(COMMAND_CONTRACT_GUEST_BINARY "" CACHE STRING "Absolute guest path to the signed command driver")
set(COMMAND_PROBE_GUEST_BINARY "" CACHE STRING "Absolute guest path to the signed command probe")
set(COMMAND_TARGET_UID "0" CACHE STRING "Requested guest runas UID")
set(COMMAND_TARGET_GID "0" CACHE STRING "Requested guest runas GID")
foreach(required GUEST_RUNNER SUDO_GUEST_BINARY COMMAND_CONTRACT_GUEST_BINARY COMMAND_PROBE_GUEST_BINARY)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
foreach(path SUDO_GUEST_BINARY COMMAND_CONTRACT_GUEST_BINARY COMMAND_PROBE_GUEST_BINARY)
    if(NOT "${${path}}" MATCHES "^/")
        message(FATAL_ERROR "${path} must be an absolute guest path")
    endif()
endforeach()
foreach(id COMMAND_TARGET_UID COMMAND_TARGET_GID)
    if(NOT "${${id}}" MATCHES "^[0-9]+$")
        message(FATAL_ERROR "${id} must be a decimal identity")
    endif()
endforeach()
if(BUILD_TESTING)
    foreach(case argv environment pipe pty exit signal signal-pty)
        add_test(NAME "guest-sudo-command.${case}" COMMAND ${GUEST_RUNNER}
            "${COMMAND_CONTRACT_GUEST_BINARY}" "${SUDO_GUEST_BINARY}" "${COMMAND_PROBE_GUEST_BINARY}"
            "${case}" "${COMMAND_TARGET_UID}" "${COMMAND_TARGET_GID}")
        set_tests_properties("guest-sudo-command.${case}" PROPERTIES
            LABELS "guest;sudo;commands"
            RUN_SERIAL TRUE TIMEOUT 30
            ENVIRONMENT "GUEST_TEST_TIMEOUT=20"
            PASS_REGULAR_EXPRESSION "COMMAND_CONTRACT_RESULT case=${case} checks=[1-9][0-9]* failures=0"
            FAIL_REGULAR_EXPRESSION "FAIL:")
    endforeach()
endif()
