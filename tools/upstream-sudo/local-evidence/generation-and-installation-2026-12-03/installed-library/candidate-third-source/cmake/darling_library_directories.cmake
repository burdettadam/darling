# SPDX-License-Identifier: GPL-3.0-or-later
# One explicit owner for the normal build's shared library directories.
include_guard(GLOBAL)
include(darling_guest_metadata)

function(darling_install_guest_library_directories)
    if(NOT ARGC EQUAL 0)
        message(FATAL_ERROR "Guest library directories: no arguments are supported")
    endif()
    if(NOT DARLING_BUILD_MACHO)
        return()
    endif()

    # Core MIG producers also install under usr/lib/darling/xtrace-mig, even
    # when the CLI xtrace library is not selected. Core therefore owns its
    # shared parent. The generated MIG children remain a separate authoring gap.
    foreach(path usr/lib usr/lib/system usr/lib/darling)
        darling_declare_guest_metadata(PATH "${path}" TYPE directory
            UID 0 GID 0 MODE 0755 COMPONENT core)
        install(DIRECTORY DESTINATION "libexec/darling/${path}"
            DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
            COMPONENT core)
    endforeach()

    # This is the same selection as the dbus wrapper in src/native. It also
    # supplies the shared parent for the GUI wrappers when their components
    # are selected through the normal component dependency parser.
    if(COMPONENT_cli OR COMPONENT_dev_gui_common OR COMPONENT_iokitd)
        darling_declare_guest_metadata(PATH usr/lib/native TYPE directory
            UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
        install(DIRECTORY DESTINATION libexec/darling/usr/lib/native
            DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
            COMPONENT cli_gui_common)
    endif()
endfunction()
