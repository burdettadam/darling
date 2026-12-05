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
