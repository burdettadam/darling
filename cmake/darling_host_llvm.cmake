# Build-machine command adapters. Keep Darling's existing tool names and paths
# (including Clang's -B search), but invoke the LLVM tools under their real names:
# llvm-ranlib and llvm-install-name-tool are multicall executables.
function(darling_add_llvm_host_commands ar_dir misc_dir)
    cmake_parse_arguments(HOST "THIN_ARCHIVES" "" "" ${ARGN})
    if (DARLING_HOST_LLVM_DIR)
        set(LLVM_DIR "${DARLING_HOST_LLVM_DIR}")
    endif()
    find_package(LLVM REQUIRED CONFIG HINTS "${DARLING_HOST_LLVM_DIR}")
    if (LLVM_VERSION_MAJOR LESS 16)
        message(FATAL_ERROR "Darling host commands require LLVM 16 or newer")
    endif()
    file(MAKE_DIRECTORY "${ar_dir}" "${misc_dir}")
    set(tools llvm-lipo llvm-install-name-tool llvm-otool)
    # LLVM ar/ranlib do not partition fat object members into universal
    # archives. Only use them for the explicit thin-archive qualification path.
    if (HOST_THIN_ARCHIVES)
        list(APPEND tools llvm-ar llvm-ranlib)
    endif()
    foreach(tool IN LISTS tools)
        set(program "${LLVM_TOOLS_BINARY_DIR}/${tool}")
        if (NOT EXISTS "${program}")
            message(FATAL_ERROR "Missing host tool ${program}; install the LLVM tools matching LLVM ${LLVM_PACKAGE_VERSION}")
        endif()
        # Do not resolve symlinks: LLVM dispatches based on argv[0].
        string(REPLACE "'" "'\"'\"'" program "${program}")
        set(arguments "")
        if (tool STREQUAL "llvm-ar")
            set(path "${ar_dir}/${APPLE_TARGET_TRIPLET_PRIMARY}-ar")
            # Always generate Darwin archive symbol tables on a Linux host.
            set(arguments " --format=darwin")
        elseif (tool STREQUAL "llvm-ranlib")
            set(path "${ar_dir}/${APPLE_TARGET_TRIPLET_PRIMARY}-ranlib")
        elseif (tool STREQUAL "llvm-lipo")
            set(path "${misc_dir}/lipo")
        elseif (tool STREQUAL "llvm-install-name-tool")
            set(path "${misc_dir}/${APPLE_TARGET_TRIPLET_PRIMARY}-install_name_tool")
        else()
            set(path "${misc_dir}/${APPLE_TARGET_TRIPLET_PRIMARY}-otool")
        endif()
        # Remove a former compiled executable or symlink before writing the
        # adapter; otherwise reconfiguring can overwrite the symlink target.
        file(REMOVE "${path}")
        file(WRITE "${path}" "#!/bin/sh\nexec '${program}'${arguments} \"$@\"\n")
        execute_process(COMMAND chmod +x "${path}" RESULT_VARIABLE status)
        if (NOT status EQUAL 0)
            message(FATAL_ERROR "Unable to create executable host adapter ${path}")
        endif()
    endforeach()
    if (HOST_THIN_ARCHIVES)
        foreach(tool ar ranlib)
            file(REMOVE "${ar_dir}/${tool}")
            execute_process(COMMAND ${CMAKE_COMMAND} -E create_symlink
                "${APPLE_TARGET_TRIPLET_PRIMARY}-${tool}" "${ar_dir}/${tool}"
                RESULT_VARIABLE status)
            if (NOT status EQUAL 0)
                message(FATAL_ERROR "Unable to create host ${tool} link")
            endif()
        endforeach()
    endif()
    # Existing build dependencies continue to refer to these names. The tools
    # are provided at configure time rather than compiled in the build graph.
    add_custom_target(lipo)
    add_executable(install_name_tool_host IMPORTED GLOBAL)
    set_target_properties(install_name_tool_host PROPERTIES
        IMPORTED_LOCATION "${misc_dir}/${APPLE_TARGET_TRIPLET_PRIMARY}-install_name_tool")
endfunction()
