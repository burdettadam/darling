# Stage the qualified fork delta without modifying the release checkout.
# Once the fork can be pinned directly, this helper can be removed.
function(darling_stage_pbzx upstream stage patch output_sources output_include output_manifest)
    # Ninja canonicalizes paths; avoid duplicate configure dependencies spelled with ../.
    get_filename_component(upstream "${upstream}" ABSOLUTE)
    get_filename_component(stage "${stage}" ABSOLUTE)
    get_filename_component(patch "${patch}" ABSOLUTE)
    set(inputs
        Makefile.am
        contrib/android/Android.mk
        libarchive/CMakeLists.txt
        libarchive/archive.h
        libarchive/archive_read_append_filter.c
        libarchive/archive_read_support_filter_all.c
        libarchive/archive_read_support_filter_by_code.c)
    # Reset the one new file on reconfigure. configure_file resets all existing inputs.
    file(REMOVE "${stage}/libarchive/archive_read_support_filter_pbzx.c")
    foreach(input IN LISTS inputs)
        configure_file("${upstream}/${input}" "${stage}/${input}" COPYONLY)
    endforeach()
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${patch}")
    execute_process(COMMAND patch --batch --forward --fuzz=0 -p1 -i "${patch}"
        WORKING_DIRECTORY "${stage}" RESULT_VARIABLE status)
    if(NOT "${status}" STREQUAL "0")
        message(FATAL_ERROR "Cannot stage qualified PBZX patch")
    endif()
    set(replacements
        archive_read_append_filter.c
        archive_read_support_filter_all.c
        archive_read_support_filter_by_code.c
        archive_read_support_filter_pbzx.c)
    set(${output_sources} "${replacements}" PARENT_SCOPE)
    set(${output_include} "${stage}/libarchive" PARENT_SCOPE)
    set(${output_manifest} "${stage}/libarchive/CMakeLists.txt" PARENT_SCOPE)
endfunction()
