cmake_minimum_required(VERSION 3.13)
project(darling_sudo_authentication NONE)
include(CTest)

set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving launcher and guest status")
set(SUDO_GUEST_BINARY "" CACHE STRING "Unchanged upstream sudo inside the guest")
set(SUDO_AUTH_GUEST_BINARY "" CACHE STRING "Signed set-ID fixture entry for sudo authentication")
set(SUDO_AUTH_PROBE_GUEST_BINARY "" CACHE STRING "Ordinary command that observes the real PAM session")
set(PAM_FIXTURE_USER "" CACHE STRING "Staged disposable valid account")
set(PAM_FIXTURE_UID "" CACHE STRING "First staged disposable user ID")
set(PAM_FIXTURE_GID "" CACHE STRING "Staged disposable group ID")
set(PAM_UNKNOWN_UID "" CACHE STRING "Reserved absent invoking user ID")
set(PAM_CORRECT_PASSWORD_FILE "" CACHE STRING "Private correct-password fixture in the guest")
set(PAM_WRONG_PASSWORD_FILE "" CACHE STRING "Private wrong-password fixture in the guest")

foreach(required GUEST_RUNNER SUDO_GUEST_BINARY SUDO_AUTH_GUEST_BINARY SUDO_AUTH_PROBE_GUEST_BINARY
        PAM_FIXTURE_USER PAM_FIXTURE_UID PAM_FIXTURE_GID PAM_UNKNOWN_UID
        PAM_CORRECT_PASSWORD_FILE PAM_WRONG_PASSWORD_FILE)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see README.md")
    endif()
endforeach()
foreach(path SUDO_GUEST_BINARY SUDO_AUTH_GUEST_BINARY SUDO_AUTH_PROBE_GUEST_BINARY
        PAM_CORRECT_PASSWORD_FILE PAM_WRONG_PASSWORD_FILE)
    if(NOT "${${path}}" MATCHES "^/")
        message(FATAL_ERROR "${path} must be an absolute guest path")
    endif()
endforeach()
if(NOT PAM_FIXTURE_USER MATCHES "^darling-sudo-test-[a-z0-9-]+$")
    message(FATAL_ERROR "PAM_FIXTURE_USER must name the disposable staged account")
endif()
foreach(id PAM_FIXTURE_UID PAM_FIXTURE_GID PAM_UNKNOWN_UID)
    if(NOT "${${id}}" MATCHES "^[0-9]+$")
        message(FATAL_ERROR "${id} must be a decimal guest identity")
    endif()
endforeach()

if(BUILD_TESTING)
    foreach(case correct-password wrong-password unknown-account locked-account session-close)
        add_test(NAME "guest-sudo-auth.${case}" COMMAND ${GUEST_RUNNER}
            "${SUDO_AUTH_GUEST_BINARY}" "${SUDO_GUEST_BINARY}" "${SUDO_AUTH_PROBE_GUEST_BINARY}"
            "${case}" "${PAM_FIXTURE_USER}" "${PAM_FIXTURE_UID}" "${PAM_FIXTURE_GID}" "${PAM_UNKNOWN_UID}"
            "${PAM_CORRECT_PASSWORD_FILE}" "${PAM_WRONG_PASSWORD_FILE}")
        set_tests_properties("guest-sudo-auth.${case}" PROPERTIES
            LABELS "guest;sudo;pam;authentication"
            RUN_SERIAL TRUE TIMEOUT 90
            ENVIRONMENT "GUEST_TEST_TIMEOUT=60"
            PASS_REGULAR_EXPRESSION "SUDO_AUTH_CONTRACT_RESULT case=${case} checks=[1-9][0-9]* failures=0"
            FAIL_REGULAR_EXPRESSION "FAIL:")
    endforeach()
endif()
