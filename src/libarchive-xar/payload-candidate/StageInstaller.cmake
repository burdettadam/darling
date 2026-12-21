# Temporary build-tree source overlay for the qualified installer patch.
# This is removed once the installer fork can be advanced and pinned.
function(darling_stage_archive_installer upstream stage candidate)
    get_filename_component(upstream "${upstream}" ABSOLUTE)
    get_filename_component(stage "${stage}" ABSOLUTE)
    get_filename_component(candidate "${candidate}" ABSOLUTE)
    # Copy the complete installer source/include/resource graph, not .git or
    # unrelated build output. configure_file tracks each original as a dependency.
    file(GLOB_RECURSE inputs LIST_DIRECTORIES false CONFIGURE_DEPENDS RELATIVE "${upstream}"
        "${upstream}/src/*" "${upstream}/cmake_modules/*")
    list(APPEND inputs CMakeLists.txt installer.8)
    foreach(input IN LISTS inputs)
        configure_file("${upstream}/${input}" "${stage}/${input}" COPYONLY)
    endforeach()
    set(patch "${candidate}/installer-cutover.patch")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${patch}")
    execute_process(COMMAND patch --batch --forward --fuzz=0 -p1 -i "${patch}"
        WORKING_DIRECTORY "${stage}" RESULT_VARIABLE status)
    if(NOT "${status}" STREQUAL "0")
        message(FATAL_ERROR "Cannot apply the staged installer reader cutover")
    endif()
    foreach(source LibarchivePayload PayloadHardlinks)
        foreach(ext cpp h)
            configure_file("${candidate}/src/archive/${source}.${ext}"
                "${stage}/src/archive/${source}.${ext}" COPYONLY)
        endforeach()
    endforeach()
endfunction()
