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
set(snapshot_map "${dmg_source}/PartitionSnapshot.map")
set_property(TARGET darling-dmg-probe-elf APPEND PROPERTY LINK_DEPENDS "${snapshot_map}")
target_link_options(darling-dmg-probe-elf PRIVATE -Wl,--no-undefined "-Wl,--version-script=${snapshot_map}")
install(TARGETS darling-dmg-probe-elf DESTINATION libexec/darling/lib)
