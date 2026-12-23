cmake_minimum_required(VERSION 3.13)
project(darling_pam_contracts NONE)
include(CTest)

# Explicit guest runner: never discover or execute the host's PAM stack.
set(GUEST_RUNNER "" CACHE STRING "Command prefix preserving guest and launcher exit status")
set(PAM_GUEST_BINARY "" CACHE STRING "Absolute guest path to the signed pam-contract program")
set(PAM_SERVICE "sudo" CACHE STRING "Installed guest service under test")
set(PAM_FIXTURE_USER "" CACHE STRING "Disposable guest account named darling-sudo-test-NAME")
set(PAM_CORRECT_PASSWORD_FILE "" CACHE STRING "Guest path to a private correct-password fixture")
set(PAM_WRONG_PASSWORD_FILE "" CACHE STRING "Guest path to a private wrong-password fixture")
option(PAM_FIXTURE_ACCOUNTS "Check the staged locked, unknown and denied-shell accounts" OFF)
option(PAM_UTMPX_SESSION "Check real PTY session accounting through pam_uwtmp" OFF)

foreach(required GUEST_RUNNER PAM_GUEST_BINARY PAM_SERVICE PAM_FIXTURE_USER
        PAM_CORRECT_PASSWORD_FILE PAM_WRONG_PASSWORD_FILE)
    if("${${required}}" STREQUAL "")
        message(FATAL_ERROR "${required} is required; see ../AUTHENTICATION.md")
    endif()
endforeach()
if(NOT PAM_FIXTURE_USER MATCHES "^darling-sudo-test-.+$")
    message(FATAL_ERROR "PAM_FIXTURE_USER must name a disposable darling-sudo-test-NAME account")
endif()
foreach(path PAM_GUEST_BINARY PAM_CORRECT_PASSWORD_FILE PAM_WRONG_PASSWORD_FILE)
    if(NOT "${${path}}" MATCHES "^/")
        message(FATAL_ERROR "${path} must be an absolute guest path")
    endif()
endforeach()

set(pam_options "")
set(pam_account_marker "unrequested")
set(pam_session_marker "unrequested")
if(PAM_FIXTURE_ACCOUNTS)
    list(APPEND pam_options --fixture-accounts)
    set(pam_account_marker "requested")
endif()
if(PAM_UTMPX_SESSION)
    list(APPEND pam_options --utmpx-session)
    set(pam_session_marker "utmpx")
endif()

option(PAM_DIRECT_DIAGNOSTICS "Run separate entry and password checks in the direct profile" OFF)
if(BUILD_TESTING AND PAM_DIRECT_DIAGNOSTICS)
    add_test(NAME guest-pam.entry
        COMMAND ${GUEST_RUNNER} "${PAM_GUEST_BINARY}" "${PAM_SERVICE}" "${PAM_FIXTURE_USER}" --entry-only)
    add_test(NAME guest-pam.password-pair
        COMMAND ${GUEST_RUNNER} "${PAM_GUEST_BINARY}" "${PAM_SERVICE}" "${PAM_FIXTURE_USER}"
            "${PAM_CORRECT_PASSWORD_FILE}" "${PAM_WRONG_PASSWORD_FILE}" --password-only)
    set_tests_properties(guest-pam.entry guest-pam.password-pair PROPERTIES
        LABELS "guest;pam;diagnostic" RUN_SERIAL TRUE TIMEOUT 60 FAIL_REGULAR_EXPRESSION "FAIL:")
    set_tests_properties(guest-pam.entry PROPERTIES FIXTURES_SETUP pam_entry
        PASS_REGULAR_EXPRESSION "PAM_ENTRY_RESULT failures=0")
    set_tests_properties(guest-pam.password-pair PROPERTIES
        PASS_REGULAR_EXPRESSION "PAM_PASSWORD_PAIR_RESULT checks=[1-9][0-9]* failures=0")
endif()
if(BUILD_TESTING)
    add_test(NAME guest-pam.password-lifecycle
        COMMAND ${GUEST_RUNNER} "${PAM_GUEST_BINARY}" "${PAM_SERVICE}" "${PAM_FIXTURE_USER}"
            "${PAM_CORRECT_PASSWORD_FILE}" "${PAM_WRONG_PASSWORD_FILE}" ${pam_options})
    if(PAM_DIRECT_DIAGNOSTICS)
        # Report both transactions as unrun on entry failure. Each invocation
        # still validates its own identity before accessing fixture data.
        set_tests_properties(guest-pam.password-pair guest-pam.password-lifecycle
            PROPERTIES FIXTURES_REQUIRED pam_entry)
    endif()
    set_tests_properties(guest-pam.password-lifecycle PROPERTIES
        LABELS "guest;pam;diagnostic"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "PAM_CONTRACT_RESULT checks=[1-9][0-9]* failures=0 account_matrix=${pam_account_marker} session_accounting=${pam_session_marker}"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endif()
