# SPDX-License-Identifier: GPL-3.0-or-later
project(libtexturecodec)

set(DARLING_ASTCENC_SOURCE_DIR "" CACHE PATH "Arm astcenc 5.7.1 Source directory (experimental)")
set(codec_sources src/astc_file.c)
if(DARLING_ASTCENC_SOURCE_DIR)
	if(NOT EXISTS "${DARLING_ASTCENC_SOURCE_DIR}/astcenc.h")
		message(FATAL_ERROR "DARLING_ASTCENC_SOURCE_DIR must contain astcenc.h")
	endif()
	# Compile the library for the guest architectures. The host library cannot
	# be linked into ImageIO. The CLI uses a separate astcenccli_ prefix.
	file(GLOB arm_sources CONFIGURE_DEPENDS "${DARLING_ASTCENC_SOURCE_DIR}/astcenc_*.cpp")
	list(APPEND codec_sources src/astc_arm.cpp ${arm_sources})
else()
	list(APPEND codec_sources
		src/astc_block.c
		src/astc_decode.c
		src/astc_endpoint.c
		src/astc_ise.c
		src/astc_partition.c)
endif()

add_darling_static_library(darling_texturecodec FAT SOURCES ${codec_sources})
if(DARLING_ASTCENC_SOURCE_DIR)
	# This unit precedes the global libc++ include added after libstdc++.
	target_include_directories(darling_texturecodec BEFORE PRIVATE
		"$<$<COMPILE_LANGUAGE:CXX>:${CMAKE_SOURCE_DIR}/src/external/libcxx/include>")
	target_compile_definitions(darling_texturecodec PRIVATE
		"$<$<COMPILE_LANGUAGE:CXX>:_LIBC_NO_FEATURE_VERIFICATION>")
	target_include_directories(darling_texturecodec PRIVATE "${DARLING_ASTCENC_SOURCE_DIR}")
	# Use the compiler's baseline ISA. ASTCENC_DECOMPRESS_ONLY disables
	# the block metadata API required by ImageIO.
	target_compile_options(darling_texturecodec PRIVATE
		$<$<COMPILE_LANGUAGE:CXX>:-std=c++14>
		$<$<COMPILE_LANGUAGE:CXX>:-fexceptions>
		$<$<COMPILE_LANGUAGE:CXX>:-ffp-contract=off>)
endif()
target_include_directories(darling_texturecodec PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_definitions(darling_texturecodec PUBLIC DTC_API=)
target_compile_options(darling_texturecodec PRIVATE -fvisibility=hidden)


# The ppc slice of ImageIO links the same decoder (opt-in, see cmake/darling_ppc.cmake)
if (DARLING_PPC)
	darling_ppc_static_library(darling_texturecodec
		SOURCES
			src/astc_block.c
			src/astc_decode.c
			src/astc_endpoint.c
			src/astc_file.c
			src/astc_ise.c
			src/astc_partition.c
		DEFINITIONS -DDTC_API=
		INCLUDE_DIRECTORIES "${CMAKE_CURRENT_SOURCE_DIR}/include"
		COMPILE_OPTIONS -fvisibility=hidden)
endif ()
