# SPDX-License-Identifier: GPL-3.0-or-later
# Explicit policy for one installed, unversioned Darling shared-library file.
# Building a target (including a circular-link first pass) does not declare it.
include_guard(GLOBAL)
include(darling_guest_metadata)

# Several library subdirectories use a 3.13 policy baseline. Capture the 3.14
# install(CODE) generator-expression policy in this function's definition.
cmake_policy(PUSH)
cmake_policy(SET CMP0087 NEW)

# darling_install_guest_dylib(TARGET <target> NAME <literal filename>
#     DESTINATION <physical guest directory> COMPONENT <component>)
#
# This producer explicitly chooses guest 0:0/0755 and the same install mode.
# It does not infer a filename, component, identity, or mode from native files.
# Parents and literal aliases have separate, explicit producers. Versioned
# output chains, bundles, attached resources/headers and imported targets are
# outside this deliberately narrow interface.
function(darling_install_guest_dylib)
    set(keys TARGET NAME DESTINATION COMPONENT)
    set(seen)
    set(index 0)
    while(index LESS ARGC)
        set(key "${ARGV${index}}")
        list(FIND keys "${key}" allowed)
        list(FIND seen "${key}" repeated)
        if(allowed EQUAL -1 OR NOT repeated EQUAL -1)
            message(FATAL_ERROR "Guest library installation: unknown or repeated argument ${key}")
        endif()
        math(EXPR value_index "${index} + 1")
        if(value_index GREATER_EQUAL ARGC)
            message(FATAL_ERROR "Guest library installation: missing value for ${key}")
        endif()
        set(field_${key} "${ARGV${value_index}}")
        list(APPEND seen "${key}")
        math(EXPR index "${index} + 2")
    endwhile()
    foreach(required IN LISTS keys)
        list(FIND seen "${required}" supplied)
        if(supplied EQUAL -1 OR "${field_${required}}" STREQUAL "")
            message(FATAL_ERROR "Guest library installation: explicit ${required} is required")
        endif()
    endforeach()

    # Keep install-script interpolation and generator-expression arguments
    # literal. The shared metadata parser below checks canonical physical paths
    # and components, including duplicates and non-directory ancestors.
    if(NOT "${field_TARGET}" MATCHES "^[A-Za-z0-9_][A-Za-z0-9_.+-]*$" OR
       NOT "${field_NAME}" MATCHES "^[A-Za-z0-9_][A-Za-z0-9_.+-]*\\.dylib$" OR
       NOT "${field_DESTINATION}" MATCHES "^[A-Za-z0-9_][A-Za-z0-9_./+-]*$")
        message(FATAL_ERROR "Guest library installation: TARGET, NAME and DESTINATION must be literal library names and paths")
    endif()
    if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
        message(FATAL_ERROR "Guest library installation: only the Darling Linux target-install model is supported")
    endif()
    if(NOT TARGET "${field_TARGET}")
        message(FATAL_ERROR "Guest library installation: TARGET must already exist")
    endif()
    get_target_property(target_type "${field_TARGET}" TYPE)
    get_target_property(imported "${field_TARGET}" IMPORTED)
    get_target_property(alias "${field_TARGET}" ALIASED_TARGET)
    if(NOT target_type STREQUAL "SHARED_LIBRARY" OR imported OR alias)
        message(FATAL_ERROR "Guest library installation: TARGET must be a real, non-imported SHARED library")
    endif()

    set(empty_properties VERSION SOVERSION PUBLIC_HEADER PRIVATE_HEADER RESOURCE HEADER_SETS)
    foreach(property IN LISTS empty_properties)
        get_property(is_set TARGET "${field_TARGET}" PROPERTY "${property}" SET)
        if(is_set)
            get_property(value TARGET "${field_TARGET}" PROPERTY "${property}")
            if(NOT "${value}" STREQUAL "")
                message(FATAL_ERROR "Guest library installation: ${property} needs a separately authored installation")
            endif()
        endif()
    endforeach()
    foreach(property FRAMEWORK BUNDLE EXCLUDE_FROM_ALL)
        get_property(value TARGET "${field_TARGET}" PROPERTY "${property}")
        if(value)
            message(FATAL_ERROR "Guest library installation: ${property} needs a separately authored installation")
        endif()
    endforeach()

    darling_declare_guest_metadata(
        PATH "${field_DESTINATION}/${field_NAME}" TYPE file
        UID 0 GID 0 MODE 0755 COMPONENT "${field_COMPONENT}")

    # Evaluate final target properties for the configuration being installed.
    # A caller may change them after this function returns; checking only the
    # configure-time values could install an unlisted filename or extra entry.
    set(guard "if(NOT \"$<STREQUAL:$<TARGET_FILE_NAME:${field_TARGET}>,${field_NAME}>\")\n")
    string(APPEND guard "    message(FATAL_ERROR \"Guest library installation: final filename differs from explicit NAME for ${field_TARGET}\")\nendif()\n")
    foreach(property IN LISTS empty_properties)
        string(APPEND guard "if(NOT \"$<STREQUAL:$<TARGET_PROPERTY:${field_TARGET},${property}>,>\")\n")
        string(APPEND guard "    message(FATAL_ERROR \"Guest library installation: final ${property} needs a separately authored installation for ${field_TARGET}\")\nendif()\n")
    endforeach()
    foreach(property FRAMEWORK BUNDLE EXCLUDE_FROM_ALL)
        string(APPEND guard "if(\"$<BOOL:$<TARGET_PROPERTY:${field_TARGET},${property}>>\")\n")
        string(APPEND guard "    message(FATAL_ERROR \"Guest library installation: final ${property} needs a separately authored installation for ${field_TARGET}\")\nendif()\n")
    endforeach()
    install(CODE "${guard}" COMPONENT "${field_COMPONENT}")
    install(TARGETS "${field_TARGET}"
        LIBRARY DESTINATION "libexec/darling/${field_DESTINATION}"
        PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE
        COMPONENT "${field_COMPONENT}")
endfunction()

cmake_policy(POP)
