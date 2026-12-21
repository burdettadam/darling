# SPDX-License-Identifier: GPL-3.0-or-later
# Shared by the host tests and guest builds. Only the library uses the
# astcenc_ prefix, the command-line sources use astcenccli_.
set(arm_dir "${CMAKE_CURRENT_LIST_DIR}/../external/astcenc/Source")
if(NOT EXISTS "${arm_dir}/astcenc.h")
	message(FATAL_ERROR "Initialize the src/external/astcenc submodule before building Darling")
endif()
file(GLOB arm_sources CONFIGURE_DEPENDS "${arm_dir}/astcenc_*.cpp")
set(codec_sources "${CMAKE_CURRENT_LIST_DIR}/src/astc_file.c"
	"${CMAKE_CURRENT_LIST_DIR}/src/astc_arm.cpp" ${arm_sources})
