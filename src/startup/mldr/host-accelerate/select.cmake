# SPDX-License-Identifier: GPL-3.0-or-later
# Match the normalized Linux target, not the spelling of uname or a guest slice.
# CMakeLists.txt defaults to "x86-64", while toolchains may use "x86_64".
darling_arch_from_processor("${CMAKE_SYSTEM_PROCESSOR}" accelerate_native_arch)
if (DARLING_ACCELERATE_BACKENDS AND accelerate_native_arch STREQUAL "x86_64")
    add_subdirectory("${CMAKE_CURRENT_LIST_DIR}" host-accelerate)
endif()
