# SPDX-License-Identifier: GPL-3.0-or-later
# One producer selection supplies the compatibility catalog and a libarchive
# payload. Native installation modes are independent of the guest policy.
include_guard(GLOBAL)
include(darling_guest_metadata)
set_property(GLOBAL PROPERTY _DARLING_GUEST_INSTALL_MODULE_DIRECTORY "${CMAKE_CURRENT_LIST_DIR}")

function(_darling_guest_install_required prefix)
    if(${prefix}_UNPARSED_ARGUMENTS OR ${prefix}_KEYWORDS_MISSING_VALUES)
        message(FATAL_ERROR "Guest archive: unknown arguments or missing values")
    endif()
    foreach(name IN LISTS ARGN)
        if(NOT DEFINED ${prefix}_${name} OR "${${prefix}_${name}}" STREQUAL "")
            message(FATAL_ERROR "Guest archive: explicit ${name} is required")
        endif()
    endforeach()
endfunction()

function(_darling_guest_install_record archive path kind uid gid mode component source target native_mode)
    string(LENGTH "${archive}" archive_length)
    if(NOT archive MATCHES "^[A-Za-z0-9][A-Za-z0-9_.+-]*$" OR archive_length GREATER 64)
        message(FATAL_ERROR "Guest archive: invalid ARCHIVE name")
    endif()
    # CMake serializes its conventional install manifest by replacing every
    # semicolon with a newline, including escaped semicolons. Do not install a
    # pathname that its own bookkeeping would misidentify. Link text is data.
    string(FIND "${path}" ";" semicolon)
    if(NOT semicolon EQUAL -1)
        message(FATAL_ERROR "Guest archive: installed path cannot contain a semicolon because CMake's install manifest cannot represent it")
    endif()
    if(NOT native_mode MATCHES "^0[0-7][0-7][0-7]$")
        message(FATAL_ERROR "Guest archive: native mode must have four octal digits without special bits")
    endif()
    get_property(finalized GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_FINALIZED")
    get_property(previous_component GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_COMPONENT")
    if(finalized)
        message(FATAL_ERROR "Guest archive: entries cannot follow archive finalization")
    endif()
    if(NOT "${previous_component}" STREQUAL "" AND NOT "${previous_component}" STREQUAL "${component}")
        message(FATAL_ERROR "Guest archive: every entry must use the same install component")
    endif()
    if(kind STREQUAL "symlink")
        darling_declare_guest_metadata(PATH "${path}" TYPE "${kind}" UID "${uid}" GID "${gid}"
            MODE "${mode}" COMPONENT "${component}" TARGET "${target}")
    else()
        darling_declare_guest_metadata(PATH "${path}" TYPE "${kind}" UID "${uid}" GID "${gid}"
            MODE "${mode}" COMPONENT "${component}")
    endif()
    _darling_guest_metadata_json("${path}" path_json)
    set(record "{\"path\":${path_json},\"type\":\"${kind}\",\"uid\":${uid},\"gid\":${gid},\"mode\":\"${mode}\",\"native_mode\":\"${native_mode}\"")
    if(kind STREQUAL "file")
        _darling_guest_metadata_json("${source}" source_json)
        string(APPEND record ",\"source\":${source_json}")
        set_property(GLOBAL APPEND PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_SOURCES" "${source}")
    elseif(kind STREQUAL "symlink")
        _darling_guest_metadata_json("${target}" target_json)
        string(APPEND record ",\"target\":${target_json}")
    endif()
    string(APPEND record "}")
    string(SHA256 key "${path}")
    set_property(GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_${key}" "${record}")
    set_property(GLOBAL APPEND PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_KEYS" "${key}")
    set_property(GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${archive}_COMPONENT" "${component}")
endfunction()

# These helpers select exact payload entries. They never discover installed
# children or derive guest policy from native stat, file suffixes or umask.
function(darling_install_guest_files)
    cmake_parse_arguments(PARSE_ARGV 0 arg "" "ARCHIVE;DESTINATION;RENAME;GUEST_UID;GUEST_GID;GUEST_MODE;COMPONENT;NATIVE_MODE" "FILES")
    _darling_guest_install_required(arg ARCHIVE DESTINATION GUEST_UID GUEST_GID GUEST_MODE COMPONENT FILES)
    if(NOT DEFINED arg_NATIVE_MODE)
        set(arg_NATIVE_MODE 0644)
    endif()
    list(LENGTH arg_FILES count)
    if(DEFINED arg_RENAME AND NOT count EQUAL 1)
        message(FATAL_ERROR "Guest archive: RENAME requires exactly one source file")
    endif()
    foreach(input IN LISTS arg_FILES)
        get_filename_component(source "${input}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        # CMake's Makefile generator cannot quote a semicolon prerequisite, and
        # DEPENDS interprets generator expressions. Refuse these source names
        # instead of silently losing a build dependency. Guest data is separate.
        string(FIND "${source}" ";" semicolon)
        string(FIND "${source}" "$<" generator_expression)
        if(NOT semicolon EQUAL -1 OR NOT generator_expression EQUAL -1)
            message(FATAL_ERROR "Guest archive: source path cannot be represented as a literal CMake dependency (semicolon or generator expression)")
        endif()
        if(DEFINED arg_RENAME)
            set(name "${arg_RENAME}")
        else()
            get_filename_component(name "${source}" NAME)
        endif()
        if(name MATCHES "/" OR name STREQUAL "" OR name STREQUAL "." OR name STREQUAL "..")
            message(FATAL_ERROR "Guest archive: installed filename must be a basename")
        endif()
        _darling_guest_install_record("${arg_ARCHIVE}" "${arg_DESTINATION}/${name}" file
            "${arg_GUEST_UID}" "${arg_GUEST_GID}" "${arg_GUEST_MODE}" "${arg_COMPONENT}" "${source}" "" "${arg_NATIVE_MODE}")
    endforeach()
endfunction()

function(darling_install_guest_directory)
    cmake_parse_arguments(PARSE_ARGV 0 arg "" "ARCHIVE;PATH;GUEST_UID;GUEST_GID;GUEST_MODE;COMPONENT;NATIVE_MODE" "")
    _darling_guest_install_required(arg ARCHIVE PATH GUEST_UID GUEST_GID GUEST_MODE COMPONENT)
    if(NOT DEFINED arg_NATIVE_MODE)
        set(arg_NATIVE_MODE 0755)
    endif()
    _darling_guest_install_record("${arg_ARCHIVE}" "${arg_PATH}" directory
        "${arg_GUEST_UID}" "${arg_GUEST_GID}" "${arg_GUEST_MODE}" "${arg_COMPONENT}" "" "" "${arg_NATIVE_MODE}")
endfunction()

function(darling_install_guest_symlink)
    cmake_parse_arguments(PARSE_ARGV 0 arg "" "ARCHIVE;PATH;TARGET;GUEST_UID;GUEST_GID;GUEST_MODE;COMPONENT" "")
    _darling_guest_install_required(arg ARCHIVE PATH TARGET GUEST_UID GUEST_GID GUEST_MODE COMPONENT)
    _darling_guest_install_record("${arg_ARCHIVE}" "${arg_PATH}" symlink
        "${arg_GUEST_UID}" "${arg_GUEST_GID}" "${arg_GUEST_MODE}" "${arg_COMPONENT}" "" "${arg_TARGET}" 0777)
endfunction()

# Finalize after a producer's entries. DEPENDS accepts its existing generation
# targets; every selected source is also a file dependency. Installation uses
# the completed archive snapshot and never rescans a source or build directory.
function(darling_install_guest_archive)
    cmake_parse_arguments(PARSE_ARGV 0 arg "" "ARCHIVE" "DEPENDS")
    _darling_guest_install_required(arg ARCHIVE)
    get_property(keys GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_KEYS")
    get_property(component GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_COMPONENT")
    get_property(finalized GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_FINALIZED")
    if(NOT keys OR finalized)
        message(FATAL_ERROR "Guest archive: finalize a nonempty archive exactly once")
    endif()
    get_property(module_directory GLOBAL PROPERTY _DARLING_GUEST_INSTALL_MODULE_DIRECTORY)
    set(adapter "${module_directory}/guest-install-archive.py")
    find_package(Python3 3.7 REQUIRED COMPONENTS Interpreter)
    get_property(checked GLOBAL PROPERTY _DARLING_GUEST_ARCHIVE_LIBRARY_CHECKED)
    if(NOT checked)
        execute_process(COMMAND "${Python3_EXECUTABLE}" -I -B "${adapter}" check
            RESULT_VARIABLE status OUTPUT_VARIABLE output ERROR_VARIABLE error)
        if(NOT status STREQUAL "0")
            message(FATAL_ERROR "Guest archive: native libarchive is required: ${output}${error}")
        endif()
        set_property(GLOBAL PROPERTY _DARLING_GUEST_ARCHIVE_LIBRARY_CHECKED TRUE)
    endif()
    list(SORT keys)
    set(content "{\"format\":1,\"component\":\"${component}\",\"entries\":[\n")
    set(separator "")
    foreach(key IN LISTS keys)
        get_property(record GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_${key}")
        string(APPEND content "${separator}${record}")
        set(separator ",\n")
    endforeach()
    string(APPEND content "\n]}\n")
    string(SHA256 plan_digest "${content}")
    set(directory "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/guest-archives/${arg_ARCHIVE}")
    file(MAKE_DIRECTORY "${directory}")
    set(plan "${directory}/plan.json")
    file(WRITE "${directory}/plan.in" "${content}")
    configure_file("${directory}/plan.in" "${plan}" COPYONLY)
    # A changed selection cannot accidentally install an earlier archive with
    # the same name. Source byte changes are handled by ordinary build deps.
    set(archive "${directory}/${arg_ARCHIVE}-${plan_digest}.tar")
    get_property(sources GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_SOURCES")
    add_custom_command(OUTPUT "${archive}" "${archive}.sha256"
        COMMAND "${Python3_EXECUTABLE}" -I -B "${adapter}" build --plan "${plan}" --archive "${archive}"
        DEPENDS "${plan}" "${adapter}" "${module_directory}/guest-metadata-payloads.py" ${sources} ${arg_DEPENDS}
        COMMENT "Building guest resource archive ${arg_ARCHIVE}" VERBATIM)
    add_custom_target("guest-archive-${arg_ARCHIVE}" ALL DEPENDS "${archive}" "${archive}.sha256")
    set_property(GLOBAL PROPERTY "_DARLING_GUEST_ARCHIVE_${arg_ARCHIVE}_FINALIZED" TRUE)

    set(manifest "${directory}/installed.txt")
    foreach(input Python3_EXECUTABLE adapter plan archive manifest)
        _darling_guest_metadata_literal("${${input}}" ${input}_literal)
    endforeach()
    set(script [=[
execute_process(COMMAND @Python3_EXECUTABLE_literal@ -I -B @adapter_literal@ install
    --plan @plan_literal@ --archive @archive_literal@
    --destination "$ENV{DESTDIR}${CMAKE_INSTALL_PREFIX}/libexec/darling"
    --manifest @manifest_literal@
    RESULT_VARIABLE _darling_archive_status OUTPUT_VARIABLE _darling_archive_output ERROR_VARIABLE _darling_archive_error)
if(NOT _darling_archive_status STREQUAL "0")
    message(FATAL_ERROR "Guest archive installation failed: ${_darling_archive_output}${_darling_archive_error}")
endif()
# Keep pathname records as text while removing the staging prefix. Iterating
# a CMake list would combine records at unmatched brackets or a final backslash.
# The standard install-manifest writer only replaces semicolons with newlines,
# so append the converted text without interpreting its entries as a list.
file(READ @manifest_literal@ _darling_archive_installed)
string(REPLACE "\n$ENV{DESTDIR}" "\n" _darling_archive_installed "\n${_darling_archive_installed}")
string(REGEX REPLACE "^\n|\n$" "" _darling_archive_installed "${_darling_archive_installed}")
string(REPLACE "\n" ";" _darling_archive_installed "${_darling_archive_installed}")
if(NOT _darling_archive_installed STREQUAL "")
    list(APPEND CMAKE_INSTALL_MANIFEST_FILES "${_darling_archive_installed}")
endif()
unset(_darling_archive_status)
unset(_darling_archive_output)
unset(_darling_archive_error)
unset(_darling_archive_installed)
]=])
    string(CONFIGURE "${script}" script @ONLY)
    file(WRITE "${directory}/install.cmake" "${script}")
    install(SCRIPT "${directory}/install.cmake" COMPONENT "${component}")
endfunction()
