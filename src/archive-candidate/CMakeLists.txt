# Build the upstream source inside a test executable so the installed ABI stays unchanged.
include(darling_exe)
find_package(Git REQUIRED)
set(upstream "${DARLING_LIBARCHIVE_CANDIDATE}")
set(pin "03036ffa409a2aa1c5bbad35be2202641a040fda")
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${upstream}" rev-parse HEAD
    RESULT_VARIABLE result OUTPUT_VARIABLE revision OUTPUT_STRIP_TRAILING_WHITESPACE)
if(NOT result EQUAL 0 OR NOT revision STREQUAL pin)
    message(FATAL_ERROR "Expected a libarchive checkout at ${pin}")
endif()
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${upstream}" status --porcelain --untracked-files=normal
    RESULT_VARIABLE result OUTPUT_VARIABLE changes)
if(NOT result EQUAL 0 OR changes)
    message(FATAL_ERROR "Use a clean libarchive candidate checkout")
endif()

# Use the pinned release's common source list without running host feature detection.
set(libdir "${upstream}/libarchive")
file(READ "${libdir}/CMakeLists.txt" manifest)
string(REGEX MATCH "SET[(]libarchive_SOURCES[^)]*[)]" common "${manifest}")
string(REGEX MATCHALL "[a-zA-Z0-9_]+[.]c" sources "${common}")
list(LENGTH sources count)
if(NOT count EQUAL 123)
    message(FATAL_ERROR "Unexpected libarchive source manifest")
endif()
# The Darwin configuration uses upstream's bundled BLAKE2 for RAR5.
list(APPEND sources archive_disk_acl_darwin.c archive_blake2sp_ref.c archive_blake2s_ref.c)
list(TRANSFORM sources PREPEND "${libdir}/")
add_darling_executable(archive-xar-roundtrip xar-roundtrip.c ${sources})
target_include_directories(archive-xar-roundtrip BEFORE PRIVATE
    "${libdir}" "${CMAKE_SOURCE_DIR}/src/external/libarchive"
    "${CMAKE_SOURCE_DIR}/src/external/icu/icuSources/common")
target_compile_options(archive-xar-roundtrip PRIVATE -nostdinc -fPIC)
target_compile_definitions(archive-xar-roundtrip PRIVATE
    DARLING_ARCHIVE_CANDIDATE=1
    PLATFORM_CONFIG_H="${CMAKE_CURRENT_SOURCE_DIR}/darwin-config.h")
target_link_libraries(archive-xar-roundtrip xml2 lzma z bz2 iconv)
