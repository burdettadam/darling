# SPDX-License-Identifier: GPL-3.0-or-later
# Core owns the physical parents shared by cctools and the optional CLI tools.
include_guard(GLOBAL)
include(darling_guest_metadata)

function(darling_install_guest_clt_directories)
    if(NOT ARGC EQUAL 0)
        message(FATAL_ERROR "Guest CLT directories: no arguments are supported")
    endif()
    if(NOT DARLING_BUILD_MACHO)
        return()
    endif()

    # cctools is selected with core even without cli. Library itself belongs
    # to the existing base layout; no child producer redeclares these parents.
    foreach(path IN ITEMS Library/Developer Library/Developer/DarlingCLT
            Library/Developer/DarlingCLT/usr Library/Developer/DarlingCLT/usr/bin)
        darling_declare_guest_metadata(PATH "${path}" TYPE directory
            UID 0 GID 0 MODE 0755 COMPONENT core)
        install(DIRECTORY DESTINATION "libexec/darling/${path}"
            DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
                GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
            COMPONENT core)
    endforeach()
endfunction()
