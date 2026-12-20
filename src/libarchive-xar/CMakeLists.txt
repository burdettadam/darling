# The shared CLI and GUI component owns this private library. The public SDK,
# libarchive.2 and bsdtar/cpio still belong to the system component.
include(darling_lib)
include(darling_exe)
get_filename_component(upstream "${CMAKE_CURRENT_SOURCE_DIR}/../external/libarchive-upstream" ABSOLUTE)
set(reader "${upstream}/libarchive")
if(NOT EXISTS "${reader}/archive.h")
    message(FATAL_ERROR "Initialize the pinned src/external/libarchive-upstream submodule")
endif()
file(STRINGS "${reader}/archive.h" version REGEX "^#define[ \t]+ARCHIVE_VERSION_NUMBER[ \t]+3008011$")
if(NOT version)
    message(FATAL_ERROR "Expected the libarchive 3.8.11 release")
endif()

# Patch only a build-tree copy. A source package needs neither a .git
# directory nor network access, and reconfiguration starts from clean input.
set(formats archive_read_support_format_xar.c archive_write_set_format_xar.c)
set(stage "${CMAKE_CURRENT_BINARY_DIR}/patch-input")
foreach(format IN LISTS formats)
    configure_file("${reader}/${format}" "${stage}/libarchive/${format}" COPYONLY)
endforeach()
foreach(delta mode metadata)
    set(patch "${CMAKE_CURRENT_SOURCE_DIR}/${delta}.patch")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${patch}")
    execute_process(COMMAND patch --batch --forward --fuzz=0 -p1 -i "${patch}"
        WORKING_DIRECTORY "${stage}" RESULT_VARIABLE patch_status)
    if(NOT "${patch_status}" STREQUAL "0")
        message(FATAL_ERROR "Cannot apply XAR ${delta} patch (requires patch)")
    endif()
endforeach()
foreach(format IN LISTS formats)
    configure_file("${stage}/libarchive/${format}" "${format}" COPYONLY)
endforeach()

# Opt-in until the guest payload suite and installer cutover pass.
option(DARLING_ARCHIVE_CONSOLIDATION "Enable experimental PBZX guest backend" OFF)
set(manifest_path "${reader}/CMakeLists.txt")
set(consolidation_sources)
set(consolidation_include)
set(expected_sources 123)
if(DARLING_ARCHIVE_CONSOLIDATION)
    include("${CMAKE_CURRENT_SOURCE_DIR}/pbzx-qualification/StagePBZX.cmake")
    darling_stage_pbzx("${upstream}" "${CMAKE_CURRENT_BINARY_DIR}/pbzx-stage"
        "${CMAKE_CURRENT_SOURCE_DIR}/pbzx-qualification/pbzx-chunk-decoding.patch"
        consolidation_sources consolidation_include manifest_path)
    set(expected_sources 124)
else()
    # With PBZX enabled configure_file already tracks these normalized inputs.
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${reader}/CMakeLists.txt" "${reader}/archive.h")
endif()

# Read the release's common source list without running host feature checks.
file(READ "${manifest_path}" manifest)
string(REGEX MATCH "SET\\(libarchive_SOURCES[^)]*\\)" common "${manifest}")
string(REGEX MATCHALL "[a-zA-Z0-9_]+\\.c" sources "${common}")
list(LENGTH sources count)
if(NOT count EQUAL expected_sources OR NOT "archive_read_support_format_xar.c" IN_LIST sources)
    message(FATAL_ERROR "Unexpected upstream libarchive source list")
endif()
# The common RAR5 reader references the upstream portable BLAKE2 implementation.
list(APPEND sources archive_disk_acl_darwin.c archive_blake2sp_ref.c archive_blake2s_ref.c)
list(REMOVE_ITEM sources ${formats} ${consolidation_sources})
list(TRANSFORM consolidation_sources PREPEND "${consolidation_include}/")
list(TRANSFORM formats PREPEND "${CMAKE_CURRENT_BINARY_DIR}/")
list(TRANSFORM sources PREPEND "${reader}/")

# Keep the guest ABI and libSystem feature choices from the existing port.
get_filename_component(config "${CMAKE_CURRENT_SOURCE_DIR}/../external/libarchive/config.h" ABSOLUTE)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${config}")
file(READ "${config}" features)
string(REPLACE "3.3.2" "3.8.11" features "${features}")
string(REPLACE "3003002" "3008011" features "${features}")
if(DARLING_ARCHIVE_CONSOLIDATION)
    foreach(feature HAVE_LZMA_H HAVE_LIBLZMA)
        if(NOT features MATCHES "#define[ \t]+${feature}[ \t]+1")
            message(FATAL_ERROR "PBZX guest backend requires ${feature}")
        endif()
    endforeach()
endif()
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/config.h" "${features}\n#define HAVE_EXPAT_H 1\n#define HAVE_LIBXML_XMLWRITER_H 1\n")

set(DYLIB_INSTALL_NAME "/usr/lib/libdarling_xar_archive.dylib")
add_darling_library(darling_xar_archive SHARED ${sources} ${formats} ${consolidation_sources})
target_include_directories(darling_xar_archive BEFORE PUBLIC ${consolidation_include} "${reader}" "${CMAKE_CURRENT_SOURCE_DIR}"
    PRIVATE "${CMAKE_SOURCE_DIR}/src/external/icu/icuSources/common")
target_compile_options(darling_xar_archive PRIVATE -nostdinc)
target_compile_definitions(darling_xar_archive PRIVATE PLATFORM_CONFIG_H="${CMAKE_CURRENT_BINARY_DIR}/config.h")
target_link_libraries(darling_xar_archive PRIVATE system expat xml2 lzma z bz2 iconv)
make_fat(darling_xar_archive)
install(TARGETS darling_xar_archive DESTINATION libexec/darling/usr/lib)
install(FILES "${upstream}/COPYING" DESTINATION share/doc/darling-cli-gui-common/libarchive)

option(DARLING_XAR_TESTS "Build guest XAR interoperability tests" OFF)
if(DARLING_XAR_TESTS AND COMPONENT_cli AND NOT DARLING_NO_EXECUTABLES)
    add_darling_executable(guest-xar-probe probe.c nested.c)
    target_compile_options(guest-xar-probe PRIVATE -nostdinc)
    target_compile_definitions(guest-xar-probe PRIVATE EXPECTED_ARCHIVE_VERSION=3008011)
    target_link_libraries(guest-xar-probe darling_xar_archive z)

    add_darling_executable(guest-xar-writer writer-test.c)
    target_compile_options(guest-xar-writer PRIVATE -nostdinc)
    target_link_libraries(guest-xar-writer darling_xar_archive)

    add_darling_executable(guest-libxar-test libxar-test.c)
    target_compile_options(guest-libxar-test PRIVATE -nostdinc)
    target_link_libraries(guest-libxar-test xar)

    if(COMPONENT_dev_gui_stubs_common)
        add_darling_executable(guest-xar-packagekit "${CMAKE_SOURCE_DIR}/tests/src/packagekit-flat-component.m")
        target_include_directories(guest-xar-packagekit PRIVATE "${CMAKE_SOURCE_DIR}/src/private-frameworks/PackageKit/include")
        target_compile_options(guest-xar-packagekit PRIVATE -nostdinc -fblocks)
        target_link_libraries(guest-xar-packagekit PackageKit Foundation objc xar system)
        set_target_properties(guest-xar-packagekit PROPERTIES EXCLUDE_FROM_ALL TRUE)
    endif()

    set(port "${CMAKE_CURRENT_SOURCE_DIR}/../external/installer/src/archive")
    add_darling_executable(guest-xar-reader reader-test.cpp "${port}/FileReader.cpp" "${port}/XARArchive.cpp")
    target_include_directories(guest-xar-reader PRIVATE "${port}")
    target_compile_options(guest-xar-reader PRIVATE -nostdinc -nostdinc++ -std=c++11)
    target_compile_definitions(guest-xar-reader PRIVATE _FILE_OFFSET_BITS=64)
    target_link_libraries(guest-xar-reader darling_xar_archive cxx)
    # Reuse the same qualification executable on the actual Mach-O backend.
    set(payload "${CMAKE_CURRENT_SOURCE_DIR}/payload-candidate")
    add_darling_executable(guest-payload-probe "${payload}/tests/payload-probe.cpp"
        "${payload}/src/archive/LibarchivePayload.cpp")
    target_include_directories(guest-payload-probe PRIVATE "${payload}/src/archive" "${port}")
    target_compile_options(guest-payload-probe PRIVATE -nostdinc -nostdinc++ -std=c++11)
    target_compile_definitions(guest-payload-probe PRIVATE _FILE_OFFSET_BITS=64)
    target_link_libraries(guest-payload-probe darling_xar_archive cxx)

    set_target_properties(guest-xar-probe guest-xar-reader guest-xar-writer guest-libxar-test
        guest-payload-probe PROPERTIES EXCLUDE_FROM_ALL TRUE)
endif()
