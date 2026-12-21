# SPDX-License-Identifier: GPL-3.0-or-later
# The native ELF bridge and its Mach-O caller must come from one matched build.
include(architecture)
darling_arch_from_processor("${CMAKE_SYSTEM_PROCESSOR}" dmg_target_arch)
darling_arch_from_processor("${CMAKE_HOST_SYSTEM_PROCESSOR}" dmg_host_arch)
set(dmg_snapshot_supported OFF)
if (CMAKE_SYSTEM_NAME STREQUAL "Linux" AND CMAKE_HOST_SYSTEM_NAME STREQUAL "Linux"
    AND dmg_target_arch STREQUAL "x86_64" AND dmg_host_arch STREQUAL "x86_64"
    AND NOT DARLING_CROSS_BUILD AND DARLING_ARCHS STREQUAL "x86_64"
    AND COMPONENT_cli AND DARLING_BUILD_MACHO AND NOT DEBIAN_PACKAGING
    AND NOT "darling-dmg" IN_LIST DARLING_SKIP_UNITS
    AND NOT "darling-dmg" IN_LIST DARLING_PREBUILT_UNITS)
    set(dmg_snapshot_supported ON)
endif ()
option(WITH_GUEST_BLKID_SNAPSHOT "Use libblkid for bounded raw guest disk images" ${dmg_snapshot_supported})
if (WITH_GUEST_BLKID_SNAPSHOT AND NOT dmg_snapshot_supported)
    message(FATAL_ERROR "WITH_GUEST_BLKID_SNAPSHOT requires a matched, native x86_64 Linux single-slice CLI source build")
endif ()
