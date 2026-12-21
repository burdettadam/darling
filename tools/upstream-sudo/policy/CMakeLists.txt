cmake_minimum_required(VERSION 3.13)
project(darling_sudo_policy_contracts NONE)
include(CTest)

set(GUEST_RUNNER "${CMAKE_CURRENT_LIST_DIR}/../contracts/run-contract.sh;darling" CACHE STRING "Command prefix for guest execution")
set(GUEST_SUDO "/opt/sudo-upstream/bin/sudo" CACHE STRING "Unchanged upstream guest sudo")
set(GUEST_VISUDO "/opt/sudo-upstream/sbin/visudo" CACHE STRING "Matching unchanged upstream visudo")
set(GUEST_POLICY_DIR "/opt/darling-sudo-policy" CACHE STRING "Installed disposable policy fixtures")
set(GUEST_ACTIVE_POLICY "/opt/sudo-upstream/etc/sudoers" CACHE STRING "Active policy path for isolated negative profiles")
set(POLICY_PROFILE "valid" CACHE STRING "valid or one separately reseeded active-policy case")
set(GUEST_REAL_UID "" CACHE STRING "Recorded ordinary guest UID")
set(GUEST_REAL_GID "" CACHE STRING "Recorded ordinary guest GID")
foreach(id GUEST_REAL_UID GUEST_REAL_GID)
    if(NOT "${${id}}" MATCHES "^[1-9][0-9]*$")
        message(FATAL_ERROR "${id} must be a nonzero decimal identity")
    endif()
endforeach()
foreach(path GUEST_SUDO GUEST_VISUDO GUEST_POLICY_DIR GUEST_ACTIVE_POLICY)
    if(NOT "${${path}}" MATCHES "^/" OR "${${path}}" MATCHES ";")
        message(FATAL_ERROR "${path} must be one absolute guest path")
    endif()
endforeach()
if("${GUEST_RUNNER}" STREQUAL "")
    message(FATAL_ERROR "GUEST_RUNNER is required")
endif()

if(POLICY_PROFILE STREQUAL "valid")
    set(policy_cases direct-root valid-policy invalid-policy wrong-owner wrong-mode
        deny-command deny-argument deny-runas-user deny-runas-group list-allowed list-denied)
elseif(POLICY_PROFILE MATCHES "^active-(invalid-policy|wrong-owner|wrong-mode)$")
    set(policy_cases "${POLICY_PROFILE}")
else()
    message(FATAL_ERROR "POLICY_PROFILE must be valid or an explicit active-policy case")
endif()
foreach(case ${policy_cases})
    add_test(NAME "guest-sudo-policy.${case}"
        COMMAND ${GUEST_RUNNER} /bin/sh "${GUEST_POLICY_DIR}/check-policy.sh"
            "${case}" "${GUEST_SUDO}" "${GUEST_VISUDO}" "${GUEST_POLICY_DIR}"
            "${GUEST_REAL_UID}" "${GUEST_REAL_GID}" "${GUEST_ACTIVE_POLICY}")
    if(case MATCHES "^active-")
        set(result "SUDO_ACTIVE_POLICY_RESULT case=${case} failures=0 positive_control=required authentication=unqualified")
    else()
        set(result "SUDO_POLICY_RESULT case=${case} failures=0 authentication=unqualified")
    endif()
    set_tests_properties("guest-sudo-policy.${case}" PROPERTIES
        LABELS "guest;sudo;policy"
        RUN_SERIAL TRUE
        TIMEOUT 90
        PASS_REGULAR_EXPRESSION "${result}"
        FAIL_REGULAR_EXPRESSION "FAIL:")
endforeach()
