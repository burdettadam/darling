# SPDX-License-Identifier: GPL-3.0-or-later
# Explicit core policy for the selected external cctools producer. Its own
# target, manual and library installation rules remain responsible for bytes.
include_guard(GLOBAL)
include(darling_guest_metadata)

function(darling_declare_guest_cctools_metadata)
    if(NOT ARGC EQUAL 0)
        message(FATAL_ERROR "Guest cctools metadata: no arguments are supported")
    endif()
    if(NOT DARLING_BUILD_MACHO)
        return()
    endif()

    # The selected producer names these outputs explicitly. This list is an
    # authored policy, not a scan of native installation ownership or modes.
    foreach(name IN ITEMS lipo strings size checksyms indr strip segedit
            cmpdylib pagestuff redo_prebinding seg_addr_table check_dylib
            seg_hack install_name_tool codesign_allocate ctf_insert
            bitcode_strip nm libtool vtool)
        if(NOT TARGET ${name}_cctools_misc)
            message(FATAL_ERROR "Guest cctools metadata: missing selected target ${name}_cctools_misc")
        endif()
        darling_declare_guest_metadata(
            PATH "Library/Developer/DarlingCLT/usr/bin/${name}" TYPE file
            UID 0 GID 0 MODE 0755 COMPONENT core)
    endforeach()
    if(NOT TARGET otool OR NOT TARGET macho)
        message(FATAL_ERROR "Guest cctools metadata: selected otool and macho targets are required")
    endif()
    darling_declare_guest_metadata(PATH Library/Developer/DarlingCLT/usr/bin/otool
        TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)
    darling_declare_guest_metadata(PATH usr/lib/system/libmacho.dylib
        TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)

    # segedit.1 is installed twice by the unchanged producer. One physical
    # pathname has one declaration; no content or native alias is inferred.
    foreach(name IN ITEMS otool nm segedit size strip cmpdylib pagestuff
            redo_prebinding install_name_tool codesign_allocate ctf_insert
            bitcode_strip lipo strings checksyms indr seg_addr_table check_dylib)
        darling_declare_guest_metadata(PATH "usr/share/man/man1/${name}.1"
            TYPE file UID 0 GID 0 MODE 0644 COMPONENT core)
    endforeach()
endfunction()
