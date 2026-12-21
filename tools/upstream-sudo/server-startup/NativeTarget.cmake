# SPDX-License-Identifier: GPL-3.0-or-later
# Copy the actual native target's effective settings across directory scopes.
function(inherit_native_target destination production)
    get_target_property(production_directory "${production}" SOURCE_DIR)
    foreach(property INCLUDE_DIRECTORIES COMPILE_OPTIONS LINK_LIBRARIES LINK_OPTIONS)
        get_target_property(value "${production}" "${property}")
        if(value STREQUAL "value-NOTFOUND")
            set(value "")
        endif()
        # In particular, COMPILE_OPTIONS already contains the directory options
        # captured when the production target was created. Appending the final
        # directory property would incorrectly apply later options to it.
        set_property(TARGET "${destination}" PROPERTY "${property}" "${value}")
    endforeach()

    # Unlike COMPILE_OPTIONS, directory COMPILE_DEFINITIONS are evaluated with
    # the target at generation time and are absent from its target property.
    get_directory_property(directory_definitions DIRECTORY "${production_directory}"
        COMPILE_DEFINITIONS)
    get_target_property(target_definitions "${production}" COMPILE_DEFINITIONS)
    if(target_definitions STREQUAL "target_definitions-NOTFOUND")
        set(target_definitions "")
    endif()
    set_property(TARGET "${destination}" PROPERTY COMPILE_DEFINITIONS
        "${directory_definitions};${target_definitions}")
endfunction()

# Only this standalone adapter shares objects. Leave the production checkout
# and each executable's entry point, link options and observers independent.
function(share_native_sources production entry)
    get_target_property(source_root "${production}" SOURCE_DIR)
    add_library(server_common OBJECT ${ARGN})
    inherit_native_target(server_common "${production}")
    set_property(TARGET "${production}" PROPERTY SOURCES
        "${source_root}/${entry}" "$<TARGET_OBJECTS:server_common>")
endfunction()

# Give Unix Makefiles one dependency graph and a single parallel job budget.
# Keep unrelated subdirectory targets out of this standalone build.
function(add_server_startup_binaries)
    add_custom_target(server-startup-binaries)
    add_dependencies(server-startup-binaries darlingserver server-startup-test)
    if(DARLING_INITIAL_MACHO_FIXTURE)
        add_dependencies(server-startup-binaries initial-macho-test)
    endif()
endfunction()
