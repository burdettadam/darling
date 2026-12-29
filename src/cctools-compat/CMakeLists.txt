# SPDX-License-Identifier: GPL-3.0-or-later
# cctools 1035 retired these guest tools. Build the retained Apple sources
# from the pinned port with the guest headers and libstuff, never host binaries.
set(port "${CMAKE_CURRENT_SOURCE_DIR}/../external/cctools-port/cctools")
include_directories(BEFORE "${CMAKE_CURRENT_SOURCE_DIR}/../external/cctools/include")
foreach(tool IN ITEMS checksyms indr cmpdylib pagestuff redo_prebinding
                      seg_addr_table check_dylib seg_hack)
    set(target "${tool}_cctools_misc")
    add_darling_executable(${target} "${port}/misc/${tool}.c")
    if(tool MATCHES "^(indr|redo_prebinding|seg_hack)$")
        target_include_directories(${target} BEFORE PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/include")
    endif()
    target_link_libraries(${target} libstuff)
    set_target_properties(${target} PROPERTIES OUTPUT_NAME "${tool}")
    install(TARGETS ${target} DESTINATION "${CCTOOLS_INSTALL_DEST}")
    if(NOT tool STREQUAL "seg_hack")
        install(FILES "${port}/man/${tool}.1" DESTINATION libexec/darling/usr/share/man/man1)
    endif()
endforeach()
