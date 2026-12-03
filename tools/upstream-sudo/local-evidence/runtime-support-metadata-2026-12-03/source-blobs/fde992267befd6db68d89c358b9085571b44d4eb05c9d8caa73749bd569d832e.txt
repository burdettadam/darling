# SPDX-License-Identifier: GPL-3.0-or-later
# Policy for the selected pinned ncurses producer's committed data subtree.
include_guard(GLOBAL)
include(darling_guest_metadata)
set(_DARLING_TERMINFO_MODULE_DIR "${CMAKE_CURRENT_LIST_DIR}")

function(_darling_terminfo_literal value output)
    set(equals "")
    while(TRUE)
        string(FIND "${value}]${equals}" "]${equals}]" found)
        if(found EQUAL -1)
            break()
        endif()
        string(APPEND equals "=")
    endwhile()
    set(${output} "[${equals}[${value}]${equals}]" PARENT_SCOPE)
endfunction()

# Called immediately before add_subdirectory(external/ncurses), under its
# existing core selection. It adds metadata and verification, never a second
# installer or a policy inferred from arbitrary staged/source files.
function(darling_declare_guest_terminfo_metadata)
    if(NOT ARGC EQUAL 0)
        message(FATAL_ERROR "Terminfo source inventory: no arguments are supported")
    endif()
    if(NOT DARLING_BUILD_MACHO)
        return()
    endif()
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    set(inventory "${_DARLING_TERMINFO_MODULE_DIR}/terminfo-source-inventory.json")
    set(verifier "${_DARLING_TERMINFO_MODULE_DIR}/verify-terminfo-source.py")
    set(source "${CMAKE_SOURCE_DIR}/src/external/ncurses")
    set(directory "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/guest-terminfo-source")
    file(MAKE_DIRECTORY "${directory}")
    execute_process(COMMAND "${Python3_EXECUTABLE}" -I -B "${verifier}"
        --inventory "${inventory}" --source-root "${source}"
        --emit-cmake "${directory}/declarations.cmake"
        RESULT_VARIABLE status OUTPUT_VARIABLE output ERROR_VARIABLE error)
    if(NOT status STREQUAL "0")
        message(FATAL_ERROR "Terminfo source inventory: ${output}${error}")
    endif()
    include("${directory}/declarations.cmake")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${inventory}" "${verifier}")

    # Recheck the same bounded producer before its actual DIRECTORY install.
    # This is not an atomic source/install transaction or backing protection.
    set(script "")
    foreach(input inventory verifier)
        file(SHA256 "${${input}}" expected)
        _darling_terminfo_literal("${${input}}" input_literal)
        string(APPEND script "file(SHA256 ${input_literal} observed)\n")
        string(APPEND script "if(NOT observed STREQUAL \"${expected}\")\n  message(FATAL_ERROR \"Terminfo source inventory: configured ${input} changed\")\nendif()\n")
    endforeach()
    foreach(input inventory verifier source)
        _darling_terminfo_literal("${${input}}" ${input}_literal)
    endforeach()
    _darling_terminfo_literal("${Python3_EXECUTABLE}" python_literal)
    string(APPEND script "execute_process(COMMAND ${python_literal} -I -B ${verifier_literal} --inventory ${inventory_literal} --source-root ${source_literal} RESULT_VARIABLE status OUTPUT_VARIABLE output ERROR_VARIABLE error)\n")
    string(APPEND script "if(NOT status STREQUAL \"0\")\n  message(FATAL_ERROR \"Terminfo source inventory: \${output}\${error}\")\nendif()\n")
    file(WRITE "${directory}/install-verify.cmake" "${script}")
    install(SCRIPT "${directory}/install-verify.cmake" COMPONENT core)
endfunction()
