# SPDX-License-Identifier: GPL-3.0-or-later
# Host-only libblkid adapter. Its directory must not inherit the later guest
# compiler flags, includes, or Apple preprocessor definitions.
set(dmg_source "${CMAKE_CURRENT_SOURCE_DIR}/../external/darling-dmg/src")
find_package(PkgConfig REQUIRED)
pkg_check_modules(DMG_BLKID REQUIRED IMPORTED_TARGET blkid)
add_library(darling-dmg-probe-elf SHARED
    "${dmg_source}/PartitionSnapshot.cpp"
    "${dmg_source}/native-partitions.cpp")
set_target_properties(darling-dmg-probe-elf PROPERTIES OUTPUT_NAME darling-dmg-probe
    CXX_VISIBILITY_PRESET hidden VISIBILITY_INLINES_HIDDEN ON)
target_compile_features(darling-dmg-probe-elf PRIVATE cxx_std_17)
target_link_libraries(darling-dmg-probe-elf PRIVATE PkgConfig::DMG_BLKID)
# blkid.pc advertises <blkid.h>, while the adapter includes <blkid/blkid.h>.
# A staged host prefix may be outside the compiler's default search path.
if(IS_ABSOLUTE "${DMG_BLKID_INCLUDEDIR}" AND EXISTS "${DMG_BLKID_INCLUDEDIR}/blkid/blkid.h")
    target_include_directories(darling-dmg-probe-elf SYSTEM PRIVATE "${DMG_BLKID_INCLUDEDIR}")
endif()
set(snapshot_map "${dmg_source}/PartitionSnapshot.map")
set_property(TARGET darling-dmg-probe-elf APPEND PROPERTY LINK_DEPENDS "${snapshot_map}")
target_link_options(darling-dmg-probe-elf PRIVATE -Wl,--no-undefined "-Wl,--version-script=${snapshot_map}")
# Native ELF adapters are mapped by the Linux loader, not guest executable
# entry points. Author the same read-only-for-nonowners data mode explicitly.
# Standalone backend qualification builds do not generate guest catalogs.
if(COMMAND darling_declare_guest_metadata)
    darling_declare_guest_metadata(PATH lib/libdarling-dmg-probe.so TYPE file
        UID 0 GID 0 MODE 0644 COMPONENT core_native)
endif()
install(TARGETS darling-dmg-probe-elf LIBRARY DESTINATION libexec/darling/lib
    PERMISSIONS OWNER_READ OWNER_WRITE GROUP_READ WORLD_READ
    COMPONENT core_native)
