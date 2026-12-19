# Keep the SDK and installed libarchive dylib unchanged.
include(darling_exe)
find_package(Git REQUIRED)
find_program(XAR_TAR_EXECUTABLE tar)
if(DARLING_NO_EXECUTABLES OR NOT TARGET expat OR NOT TARGET archive)
    message(FATAL_ERROR "The XAR probe needs guest executables, system and the cli or python component for Expat")
endif()

# Export only committed sources. Local edits in the upstream checkout cannot
# accidentally change the candidate that is being qualified.
set(revision 03036ffa409a2aa1c5bbad35be2202641a040fda) # v3.8.11
set(snapshot "${CMAKE_CURRENT_BINARY_DIR}/${revision}")
set(reader "${snapshot}/libarchive")
file(MAKE_DIRECTORY "${snapshot}")
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${DARLING_XAR_SOURCE}" archive
    --format=tar "${revision}" libarchive COPYING
    COMMAND "${XAR_TAR_EXECUTABLE}" xf -
    WORKING_DIRECTORY "${snapshot}" RESULTS_VARIABLE results)
if(NOT "${results}" STREQUAL "0;0")
    message(FATAL_ERROR "Cannot export libarchive ${revision} from DARLING_XAR_SOURCE")
endif()

# Keep the mode-presence bit available after the XAR header is consumed.
set(mode_patch "${CMAKE_CURRENT_SOURCE_DIR}/mode.patch")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${mode_patch}")
execute_process(COMMAND patch --batch --forward --fuzz=0 -p1 -i "${mode_patch}"
    WORKING_DIRECTORY "${snapshot}" RESULT_VARIABLE patch_status)
if(NOT "${patch_status}" STREQUAL "0")
    message(FATAL_ERROR "Cannot apply XAR mode-presence patch")
endif()

# Read the release's common source list without running host feature checks.
file(READ "${reader}/CMakeLists.txt" manifest)
string(REGEX MATCH "SET\\(libarchive_SOURCES[^)]*\\)" common "${manifest}")
string(REGEX MATCHALL "[a-zA-Z0-9_]+\\.c" sources "${common}")
list(LENGTH sources count)
if(NOT count EQUAL 123 OR NOT "archive_read_support_format_xar.c" IN_LIST sources)
    message(FATAL_ERROR "Unexpected upstream libarchive source list")
endif()
# The common RAR5 reader references the upstream portable BLAKE2 implementation.
list(APPEND sources archive_disk_acl_darwin.c archive_blake2sp_ref.c archive_blake2s_ref.c)
list(TRANSFORM sources PREPEND "${reader}/")

# Keep the guest ABI and libSystem feature choices from the existing port.
set(config "${CMAKE_CURRENT_SOURCE_DIR}/../external/libarchive/config.h")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${config}")
file(READ "${config}" features)
string(REPLACE "3.3.2" "3.8.11" features "${features}")
string(REPLACE "3003002" "3008011" features "${features}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/config.h" "${features}\n#define HAVE_EXPAT_H 1\n")

add_darling_executable(guest-xar-probe probe.c nested.c ${sources})
target_include_directories(guest-xar-probe BEFORE PRIVATE "${reader}"
    "${CMAKE_SOURCE_DIR}/src/external/icu/icuSources/common")
target_compile_options(guest-xar-probe PRIVATE -nostdinc)
target_compile_definitions(guest-xar-probe PRIVATE EXPECTED_ARCHIVE_VERSION=3008011
    PLATFORM_CONFIG_H="${CMAKE_CURRENT_BINARY_DIR}/config.h")
target_link_libraries(guest-xar-probe expat lzma z bz2 iconv)

# Keep the existing installer target, install rules, receipt path and aliases.
# Both front ends compile the same engine in separate targets.
if(DARLING_INSTALLER_LIBARCHIVE AND NOT TARGET installer)
    message(FATAL_ERROR "The libarchive installer requires the CLI component")
endif()
if(TARGET installer)
    get_target_property(port installer SOURCE_DIR)
    add_darling_executable(guest-xar-reader reader-test.cpp "${port}/src/archive/FileReader.cpp")
    target_compile_options(guest-xar-reader PRIVATE -nostdinc
        "$<$<COMPILE_LANGUAGE:CXX>:-nostdinc++>" "$<$<COMPILE_LANGUAGE:CXX>:-std=c++11>")
    target_compile_definitions(guest-xar-reader PRIVATE _FILE_OFFSET_BITS=64)
    target_link_libraries(guest-xar-reader lzma z bz2 xml2 cxx)
    set(consumers guest-xar-reader)
    if(DARLING_INSTALLER_LIBARCHIVE)
        cmake_policy(SET CMP0079 NEW)
        foreach(frontend IN ITEMS installer InstallerApp)
            if(NOT TARGET ${frontend})
                continue()
            endif()
            get_target_property(engine ${frontend} SOURCES)
            get_target_property(imported ${frontend} IMPORTED)
            if(imported OR NOT "src/archive/XARArchive.cpp" IN_LIST engine)
                message(FATAL_ERROR "Expected a source build of ${frontend}")
            endif()
            list(REMOVE_ITEM engine src/archive/XARArchive.cpp)
            set_property(TARGET ${frontend} PROPERTY SOURCES "${engine}")
            list(APPEND consumers ${frontend})
        endforeach()
    endif()
    foreach(candidate IN LISTS consumers)
        target_sources(${candidate} PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/adapter.cpp" ${sources})
        target_include_directories(${candidate} BEFORE PRIVATE "${reader}"
            "${port}/src" "${port}/src/archive" "${CMAKE_SOURCE_DIR}/src/external/icu/icuSources/common")
        target_compile_options(${candidate} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-nostdinc>")
        target_compile_definitions(${candidate} PRIVATE PLATFORM_CONFIG_H="${CMAKE_CURRENT_BINARY_DIR}/config.h")
        target_link_libraries(${candidate} expat iconv)
    endforeach()
endif()
