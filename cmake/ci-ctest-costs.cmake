# Scheduling hints only, from full integration #295 (51376627834).
# Round up measured durations. Leave existing explicit project costs untouched.
set(_darling_ci_cost_names
    guest_resource_metadata guest_metadata_declarations guest_runtime_support_metadata
    guest_certificate_archive classic_gen installed_library_metadata
    darlingserver_readonly_filesystem_protocol darlingserver_startup_filesystem
    texturecodec_fuzz coverage_mutants direct_uninstall
    darlingserver_startup_composefs_coordinator darlingserver_image_generation_authority
    cfm_callbacks_fresh framework_install_ownership xnu_readonly_open_wrappers
    guest_install guest_command_manual_metadata darlingserver_executable_preparation
    framework_resource_metadata darlingserver_guest_metadata guest_lzma_archive
    guest_metadata_payloads guest_hostcerts_metadata darlingserver_exec_attempts)
set(_darling_ci_cost_seconds
    76 60 52 47 41 39 38 35 34 24 24 24 23 19 18 18 15 14 14 14 14 14 13 12 12)

function(darling_ci_apply_ctest_costs directory)
    get_property(tests DIRECTORY "${directory}" PROPERTY TESTS)
    foreach(test IN LISTS tests)
        list(FIND _darling_ci_cost_names "${test}" index)
        if (index GREATER_EQUAL 0)
            get_test_property("${test}" COST DIRECTORY "${directory}" existing)
            if (existing STREQUAL "NOTFOUND")
                list(GET _darling_ci_cost_seconds ${index} cost)
                set_tests_properties("${test}" DIRECTORY "${directory}" PROPERTIES COST "${cost}")
                message(STATUS "CI_CTEST_COST name=${test} seconds=${cost}")
            endif()
        endif()
    endforeach()
    get_property(subdirectories DIRECTORY "${directory}" PROPERTY SUBDIRECTORIES)
    foreach(child IN LISTS subdirectories)
        darling_ci_apply_ctest_costs("${child}")
    endforeach()
endfunction()
