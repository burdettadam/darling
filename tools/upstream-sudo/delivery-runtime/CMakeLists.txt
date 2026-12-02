cmake_minimum_required(VERSION 3.13)
project(darling_sudo_delivery_runtime NONE)
include(CTest)

# Lifecycle ownership stays with the root runner. Register the same contracts
# against normal paths; never manufacture a delivery pass from their discovery.
set(DELIVERY_SCENARIO "" CACHE STRING "fresh, existing or restarted prefix owned by the caller")
if(NOT DELIVERY_SCENARIO MATCHES "^(fresh|existing|restarted)$")
    message(FATAL_ERROR "DELIVERY_SCENARIO must identify the caller's actual prefix lifecycle case")
endif()
if(NOT DEFINED PAM_SERVICE OR "${PAM_SERVICE}" STREQUAL "")
    message(FATAL_ERROR "PAM_SERVICE must explicitly select the reviewed service supplied by the fixture owner")
endif()

function(require_delivery_value name expected)
    if(DEFINED ${name} AND NOT "${${name}}" STREQUAL "${expected}")
        message(FATAL_ERROR "${name} must be ${expected} for normal-path delivery acceptance")
    endif()
    set(${name} "${expected}" CACHE STRING "Normal-path delivery contract" FORCE)
endfunction()

require_delivery_value(GUEST_SUDO "/usr/bin/sudo")
require_delivery_value(SUDO_GUEST_BINARY "/usr/bin/sudo")
require_delivery_value(GUEST_VISUDO "/usr/sbin/visudo")
require_delivery_value(GUEST_ACTIVE_POLICY "/etc/sudoers")
require_delivery_value(POLICY_PROFILE "valid")
require_delivery_value(PAM_FIXTURE_ACCOUNTS "ON")
require_delivery_value(PAM_UTMPX_SESSION "ON")

add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../policy" "${CMAKE_CURRENT_BINARY_DIR}/policy")
add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../command-contracts" "${CMAKE_CURRENT_BINARY_DIR}/commands")
add_subdirectory("${CMAKE_CURRENT_LIST_DIR}/../pam-contracts" "${CMAKE_CURRENT_BINARY_DIR}/pam")
